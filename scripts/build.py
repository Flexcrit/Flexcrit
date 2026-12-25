"""Builds the animated SVGs used in the profile README.

    python scripts/build.py

Two of them follow real GitHub activity: the contribution waveform, and the wave
in the header, which swings wider after a busy month. A workflow runs this daily.
The drawings on the project cards are illustrations and do not change.

Standard library only. Text is drawn as outlines from glyphs.json (Geist) and
name_fonts.json (the fonts the name cycles through), because an SVG shown
through <img> cannot load fonts. Font licence: OFL.txt.
"""
import html
import json
import math
import os
import random
import re
import urllib.request
from datetime import date
from pathlib import Path

USER = "Flexcrit"
NAME = "Sameer Abrar"
HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
GLYPHS = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
NAME_FONTS = json.loads((HERE / "name_fonts.json").read_text(encoding="utf-8"))  # shown in this order
WIDTH = 846  # content width of a GitHub profile README on desktop
TAU = 2 * math.pi

THEMES = {
    "dark": {"ink": "#f2efe8", "dim": "#8b929c", "line": "#2a3038", "accent": "#ffb000", "label": "#ffb000"},
    "light": {"ink": "#14171c", "dim": "#59616c", "line": "#d5dae0", "accent": "#b86e00", "label": "#9a5b00"},
}


# ---------- drawing helpers ----------

def num(v):
    s = f"{v:.1f}"
    s = s[:-2] if s.endswith(".0") else s
    return "0" if s == "-0" else s


def text_width(s, size, face, track=0):
    return sum(GLYPHS[face][c][0] * size / 1000 + track for c in s) - track


def outline(s, x, y, size, face, track=0):
    glyphs = GLYPHS[face] if isinstance(face, str) else face
    k = size / 1000
    out = []
    for c in s:
        advance, segments = glyphs[c]
        for op, *p in segments:
            out.append(op + " ".join(num(x + v * k if i % 2 == 0 else y - v * k) for i, v in enumerate(p)))
        x += advance * k + track
    return "".join(out)


def text(s, x, y, size, fill, face="regular", track=0):
    return f'<path fill="{fill}" d="{outline(s, x, y, size, face, track)}"/>'


def line(points):
    """Polyline with relative steps; same structure for every animation frame."""
    q = [(round(x * 10), round(y * 10)) for x, y in points]
    steps = " ".join(f"{num((b[0] - a[0]) / 10)} {num((b[1] - a[1]) / 10)}" for a, b in zip(q, q[1:]))
    return f"M{num(q[0][0] / 10)} {num(q[0][1] / 10)}l{steps}"


def svg(w, h, body, css, label):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'fill="none" role="img" aria-label="{html.escape(label)}"><style>{css}</style>{body}</svg>\n'
    )


# ---------- header ----------

def fit_name(glyphs, middle, max_height=122):
    """Outline of NAME with its ink exactly as wide as the image, centred on y=middle.

    Wide fonts are limited by width, narrow ones by height and then letterspaced.
    """
    def ys(c):
        return [v for seg in glyphs[c][1] for v in seg[2::2]]

    def xs(c):
        return [v for seg in glyphs[c][1] for v in seg[1::2]]
    low, high = min(min(ys(c)) for c in NAME if c != " "), max(max(ys(c)) for c in NAME if c != " ")
    left, right = min(xs(NAME[0])), glyphs[NAME[-1]][0] - max(xs(NAME[-1]))
    ink = sum(glyphs[c][0] for c in NAME) - left - right
    target, gaps = WIDTH - 2, len(NAME) - 1
    k = min(target / (ink - 25 * gaps), max_height / (high - low))
    track = (target - ink * k) / gaps
    return outline(NAME, 1 - left * k, middle + (high + low) / 2 * k, k * 1000, glyphs, track)


def energy(days):
    """Contributions in the last 30 days as a share of the year's busiest 30 days.

    Rounded to tenths so the header is only rewritten when the change is visible.
    """
    counts = [c for _, c in days]
    busiest = max(sum(counts[i:i + 30]) for i in range(len(counts) - 29))
    return round(sum(counts[-30:]) / max(busiest, 1), 1)


def hero(t, level):
    height, top, bottom, rows = 290, 18, 158, 14
    period, fonts = 2.8, len(NAME_FONTS)  # seconds per font
    cycle = period * fonts
    rnd = random.Random(11)

    # The name in every font, each spanning the full width and centred on y=88.
    names = "".join(f'<path id="n{i}" d="{fit_name(glyphs, 88)}"/>' for i, glyphs in enumerate(NAME_FONTS.values()))

    # Between fonts the name breaks into scan lines that slide apart, swap font a
    # few at a time, and lock back together. While it is locked, a solid copy
    # replaces the slices, which would otherwise show hairline seams.
    # The clock starts mid-hold, so the very first frame is the name in Geist.
    start, spread = 0.45 * period, 0.2
    step = (bottom - top) / rows
    clips = slices = ""
    for j in range(rows):
        late = rnd.uniform(0, spread)
        clips += f'<clipPath id="c{j}"><path d="M-400 {top + j * step:g}h1700v{step + 0.1:g}h-1700z"/></clipPath>'
        uses = "".join(
            f'<use class="f" href="#n{i}" clip-path="url(#c{j})" '
            f'style="animation-delay:{(i - fonts) * period - start + late:.2f}s"/>' for i in range(fonts))
        slices += (f'<g class="k" style="--x:{rnd.choice([-1, 1]) * rnd.randint(25, 190)}px;'
                   f'animation-delay:{late - start:.2f}s">{uses}</g>')
    solid = "".join(f'<use class="h{" first" if i == 0 else ""}" href="#n{i}" '
                    f'style="animation-delay:{(i - fonts) * period - start:.2f}s"/>' for i in range(fonts))
    lock, leave = 0.24 + spread / period + 0.01, 0.9  # share of each period

    # Noise on the left resolves into a clean wave on the right. Every component
    # completes whole cycles per loop, so the loop has no visible seam.
    wave_rnd = random.Random(7)
    swing = 32 + 24 * level  # level runs from 0 (quiet month) to 1 (busiest month)
    parts = [(wave_rnd.uniform(0.07, 0.4), wave_rnd.choice([1, 2, 3, -1, -2]), wave_rnd.uniform(0, TAU),
              wave_rnd.uniform(0.4, 1)) for _ in range(10)]

    def frame(p):
        pts = []
        for x in range(0, WIDTH + 1, 2):
            u = x / WIDTH
            noise = sum(a * math.sin(k * x + TAU * c * p + o) for k, c, o, a in parts) / 3
            fade = (1 - u) ** 2.4 * min(1, u * 14)
            clean = 9 * math.sin(x * 0.042 - 2 * TAU * p) * min(1, max(0, (u - 0.3) / 0.4)) * min(1, (1 - u) * 9)
            pts.append((x, 228 + noise * fade * swing + clean))
        return line(pts)
    frames = [frame(i / 24) for i in range(24)]

    a, ink = t["accent"], t["ink"]
    body = (
        f'<defs>{names}{clips}'
        f'<linearGradient id="g" x2="{WIDTH}" gradientUnits="userSpaceOnUse"><stop stop-color="{a}" stop-opacity=".3"/>'
        f'<stop offset=".22" stop-color="{a}"/></linearGradient>'
        # A glint of the accent colour that keeps crossing the letters.
        f'<linearGradient id="ink" x1="-300" x2="0" y1="0" y2="60" gradientUnits="userSpaceOnUse">'
        f'<stop stop-color="{ink}"/><stop offset=".5" stop-color="{a}"/><stop offset="1" stop-color="{ink}"/>'
        f'<animateTransform attributeName="gradientTransform" type="translate" from="0" to="{WIDTH + 340}" '
        f'dur="4.2s" repeatCount="indefinite"/></linearGradient></defs>'
        f'<g class="moving"><g class="slices">{slices}</g>{solid}</g><use class="still" fill="{ink}" href="#n0"/>'
        f'<path class="wave moving" d="{frames[0]}"><animate attributeName="d" dur="9s" repeatCount="indefinite" '
        f'values="{";".join(frames + frames[:1])}"/></path><path class="wave still" d="{frames[0]}"/>'
    )
    css = (
        ".wave{stroke:url(#g);stroke-width:1.6;stroke-linejoin:round}.still{display:none}"
        ".slices,.h{fill:url(#ink)}.slices{opacity:0}.f,.h{visibility:hidden}.first{visibility:visible}"
        f".k{{animation:k {period}s infinite}}@keyframes k{{"
        "0%{transform:translateX(var(--x));animation-timing-function:cubic-bezier(.16,1,.3,1)}"
        "24%{transform:none}90%{transform:none;animation-timing-function:cubic-bezier(.7,0,.84,0)}"
        "to{transform:translateX(var(--x))}}"
        f".f{{animation:f {cycle:g}s step-end infinite}}"
        f"@keyframes f{{0%{{visibility:visible}}{100 / fonts:.4f}%,to{{visibility:hidden}}}}"
        f".h{{animation:h {cycle:g}s step-end infinite}}@keyframes h{{0%{{visibility:hidden}}"
        f"{100 * lock / fonts:.4f}%{{visibility:visible}}{100 * leave / fonts:.4f}%,to{{visibility:hidden}}}}"
        f".slices{{animation:s {period}s {-start:.2f}s step-end infinite}}"
        f"@keyframes s{{0%{{opacity:1}}{100 * lock:.2f}%{{opacity:0}}{100 * leave:.2f}%,to{{opacity:1}}}}"
        "@media(max-width:600px){.wave{stroke-width:2.8}}"
        "@media(prefers-reduced-motion:reduce){.moving{display:none}.still{display:inline}}"
    )
    return svg(WIDTH, height, body, css, NAME)


# ---------- project cards ----------

def art_pulse(t):
    d = line([(0, 60), (34, 60), (42, 50), (50, 60), (60, 60), (66, 68), (76, 14), (86, 96), (93, 60),
              (108, 60), (119, 46), (130, 60), (170, 60)])
    return (
        f'<path stroke="{t["line"]}" stroke-width="2" stroke-linejoin="round" d="{d}"/>'
        f'<path class="e" pathLength="100" stroke="{t["accent"]}" stroke-width="2.2" stroke-linejoin="round" d="{d}"/>',
        ".e{stroke-dasharray:46 200;animation:e 3.2s linear infinite}"
        "@keyframes e{from{stroke-dashoffset:46}to{stroke-dashoffset:-100}}"
        "@media(prefers-reduced-motion:reduce){.e{animation:none;stroke-dasharray:none}}",
    )


def art_speakers(t):
    out = ""
    for x, y in [(32, 84), (85, 26), (138, 84)]:
        for j in range(3):
            out += (f'<circle class="w" style="animation-delay:{-1.2 * j:.1f}s" cx="{x}" cy="{y}" r="40" '
                    f'stroke="{t["accent"]}" stroke-width="1.5"/>')
        out += f'<rect x="{x - 6}" y="{y - 10}" width="12" height="20" rx="2.6" stroke="{t["ink"]}" stroke-width="1.8"/>'
    return out, (
        ".w{transform-box:fill-box;transform-origin:center;animation:w 3.6s linear infinite}"
        "@keyframes w{from{transform:scale(.36);opacity:1}to{transform:scale(1);opacity:0}}"
        "@media(prefers-reduced-motion:reduce){.w{animation:none;opacity:.4}}"
    )


def art_load(t):
    out, rnd = "", random.Random(3)
    for i in range(29):
        h = 8 + 88 / (1 + math.exp(-(i - 13) / 3.2)) * rnd.uniform(0.78, 1)
        hot = i > 20
        out += (f'<path class="b" style="animation-delay:{-rnd.uniform(0, 4):.2f}s" stroke="{t["accent"] if hot else t["ink"]}" '
                f'stroke-opacity="{1 if hot else 0.3 + i * 0.022:.2f}" stroke-width="2.2" d="M{1 + i * 6} 108v{-h:.1f}"/>')
    return out, (
        ".b{transform-origin:0 108px;animation:b 2s ease-in-out infinite alternate}"
        "@keyframes b{from{transform:scaleY(.72)}}@media(prefers-reduced-motion:reduce){.b{animation:none}}"
    )


def art_hand(t):
    # The 21 hand landmarks that MediaPipe tracks, and the bones between them.
    p = [(84, 114), (62, 102), (46, 86), (35, 72), (25, 60), (66, 62), (61, 40), (58, 25), (56, 11), (82, 58), (82, 33),
         (82, 17), (82, 3), (97, 61), (101, 38), (103, 23), (105, 10), (110, 69), (119, 52), (124, 41), (129, 30)]
    bones = [(0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (0, 17, 18, 19, 20), (5, 9, 13, 17)]
    out = "".join(f'<path stroke="{t["ink"]}" stroke-opacity=".45" stroke-width="1.6" d="{line([p[i] for i in b])}"/>'
                  for b in bones)
    out += "".join(f'<circle class="h" style="animation-delay:{0.09 * i:.2f}s" cx="{x}" cy="{y}" r="3.4" fill="{t["accent"]}"/>'
                   for i, (x, y) in enumerate(p))
    return out, (
        ".h{animation:h 2.6s ease-in-out infinite}@keyframes h{0%,60%,100%{opacity:.5}20%{opacity:1}}"
        "@media(prefers-reduced-motion:reduce){.h{animation:none}}"
    )


CARDS = {
    "medagent": ("MedAgent", ["Offline clinical triage on a", "deterministic logic engine."],
                 "TypeScript, Next.js, PostgreSQL", art_pulse),
    "spacialsync": ("SpacialSync Audio", ["Turns a room of phones into", "one synced spatial speaker."],
                    "React, WebSockets, Web Audio", art_speakers),
    "load-testing": ("Load Testing Engine", ["1,000 concurrent workers", "with a live dashboard."],
                     "TypeScript, Next.js", art_load),
    "asl-translator": ("ASL Translator", ["Reads sign language from a", "webcam and turns it to text."],
                       "Python, MediaPipe, TensorFlow", art_hand),
}


def card(t, title, description, stack, art, gutter):
    w, h = 415, 190
    full = w + gutter
    drawing, css = art(t)
    body = f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" stroke="{t["line"]}"/>'
    body += text(title, 24, 46, 22, t["ink"], "bold", -0.4)
    for i, row in enumerate(description):
        body += text(row, 24, 80 + i * 22, 15.5, t["dim"])
    body += text(stack, 24, 164, 13, t["ink"], "mono")
    body += f'<g transform="translate(262 24) scale(.76)">{drawing}</g>'
    # Left-hand cards carry the column gap as empty space on their right. When a
    # phone shrinks the image, the card grows to fill that space instead.
    if gutter:
        body = f'<g class="card">{body}</g>'
        css += f"@media(max-width:{full - 1}px){{.card{{transform:scale({full / w:.4f})}}}}"
    return svg(full, h + 8, body, css, title)


# ---------- contribution waveform ----------

def fetch_days():
    """Returns [(iso date, contributions)] for the last year, oldest first."""
    token = os.environ.get("GITHUB_TOKEN")
    agent = {"User-Agent": "profile-readme"}
    if token:
        query = ("query($u:String!){user(login:$u){contributionsCollection{contributionCalendar"
                 "{weeks{contributionDays{date contributionCount}}}}}}")
        req = urllib.request.Request(
            "https://api.github.com/graphql", json.dumps({"query": query, "variables": {"u": USER}}).encode(),
            {**agent, "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            reply = json.load(r)
        if reply.get("errors"):
            raise RuntimeError(reply["errors"])
        weeks = reply["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        days = [(d["date"], d["contributionCount"]) for w in weeks for d in w["contributionDays"]]
    else:  # local runs without a token read the public calendar instead
        req = urllib.request.Request(f"https://github.com/users/{USER}/contributions", headers=agent)
        with urllib.request.urlopen(req, timeout=30) as r:
            page = r.read().decode()
        dates = {i: d for d, i in re.findall(r'data-date="([^"]+)" id="([^"]+)"', page)}
        tips = dict(re.findall(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)<', page))
        days = []
        for i, d in dates.items():
            tip = re.match(r"([\d,]+|No) contribution", tips[i])
            days.append((d, 0 if tip[1] == "No" else int(tip[1].replace(",", ""))))
    if len(days) < 300:
        raise RuntimeError(f"expected a year of contributions, got {len(days)} days")
    return sorted(days)


def activity(t, days):
    height, mid, amp, space = 280, 162, 72, 18  # space: breathing room above the heading
    n, total, peak = len(days), sum(c for _, c in days), max(c for _, c in days)
    dates = [date.fromisoformat(d) for d, _ in days]
    at = lambda i: 1 + i * (WIDTH - 2) / (n - 1)
    # One continuous line: each day swings it up or down by that day's count.
    wave = line([(at(i), mid + (-1 if i % 2 else 1) * amp * c / max(peak, 1)) for i, (_, c) in enumerate(days)])

    def heading(size, label_size, y):
        s = f"{total:,}"
        w = text_width(s, size, "medium", -size * 0.03)
        return (text(s, 0, y, size, t["ink"], "medium", -size * 0.03)
                + text("contributions in the last year", w + size * 0.3, y, label_size, t["dim"]))

    def months(size, every, y):
        out = ""
        for i, d in enumerate(dates):
            label = d.strftime("%b")
            if d.day == 1 and d.month % every == 1 and at(i) + text_width(label, size, "mono") < WIDTH:
                out += text(label, at(i), y, size, t["dim"], "mono")
        return out

    wide, narrow = heading(44, 17, 42) + months(13.5, 2, 268), heading(76, 34, 62) + months(30, 4, 276)
    if peak:
        i = max(range(n), key=lambda j: days[j][1])
        label = f"{peak:,} on {dates[i].strftime('%b')} {dates[i].day}"
        w = text_width(label, 14, "mono")
        wide += text(label, min(max(at(i) - w / 2, 0), WIDTH - w), 78, 14, t["label"], "mono")

    body = (
        f'<g transform="translate(0 {space})"><g class="wide">{wide}</g><g class="narrow">{narrow}</g>'
        f'<path stroke="{t["line"]}" d="M0 {mid}h{WIDTH}"/>'
        f'<g class="draw"><path class="wave" d="{wave}"/></g>'
        f'<path class="head" stroke="{t["ink"]}" d="M0 {mid - amp - 2}v{2 * amp + 4}"/></g>'
    )
    css = (
        f'.wave{{stroke:{t["accent"]};stroke-width:1.3;stroke-linejoin:round}}.narrow{{display:none}}'
        ".draw{animation:draw 3s cubic-bezier(.3,0,.2,1) both}"
        "@keyframes draw{from{clip-path:inset(-9px 100% -9px 0)}to{clip-path:inset(-9px 0 -9px 0)}}"
        ".head{opacity:0;animation:head 12s linear 3s infinite}"
        f"@keyframes head{{0%{{opacity:0}}4%,96%{{opacity:.55}}to{{transform:translateX({WIDTH}px);opacity:0}}}}"
        "@media(max-width:600px){.wide{display:none}.narrow{display:inline}.wave{stroke-width:1.8}}"
        "@media(prefers-reduced-motion:reduce){.draw,.head{animation:none}}"
    )
    return svg(WIDTH, height + space, body, css, f"{total:,} contributions in the last year")


def main():
    days = fetch_days()  # fetched first, so a failure leaves every file as it was
    level = energy(days)
    files = {}
    for theme, t in THEMES.items():
        files[f"hero-{theme}"] = hero(t, level)
        files[f"activity-{theme}"] = activity(t, days)
        for i, (slug, spec) in enumerate(CARDS.items()):
            files[f"{slug}-{theme}"] = card(t, *spec, gutter=0 if i % 2 else 9)
    ASSETS.mkdir(exist_ok=True)
    for name, content in files.items():
        (ASSETS / f"{name}.svg").write_text(content, encoding="utf-8")
    print(f"{len(files)} files, {sum(c for _, c in days):,} contributions up to {days[-1][0]}, header level {level}")


if __name__ == "__main__":
    main()
