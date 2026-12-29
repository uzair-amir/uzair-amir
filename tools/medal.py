"""Redraws assets/medal.svg from my weekly GitHub contributions. One turn = 1 July 2024 to today.

Run from the repo root by .github/workflows/medal.yml. Needs gh, fontTools and the URW C059 fonts."""
import json, math, os, subprocess, sys, datetime as dt
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
START, END = dt.date(2024, 7, 1), dt.date.fromisoformat(os.environ.get("MEDAL_DATE") or dt.date.today().isoformat())
W, H, CX, CY = 1200, 640, 334, 322
GREEN, GOLD, PALE = "#0c3127", "#dcb65f", "#f3e9cf"
def font(name): return TTFont(subprocess.check_output(["fc-list"], text=True).split(name)[0].split("\n")[-1] + name)
F = {k: font(v) for k, v in {"b": "C059-Bold.otf", "r": "C059-Roman.otf", "i": "C059-Italic.otf"}.items()}
def glyphs(f, text, size, track=0):
    f = F[f]; s = size / f["head"].unitsPerEm; cm, gs = f.getBestCmap(), f.getGlyphSet(); x = 0
    for ch in text:
        g = gs[cm[ord(ch)]]; yield g, gs, x, g.width * s, s; x += g.width * s + track
def width(*a): 
    l = list(glyphs(*a)); return l[-1][2] + l[-1][3]
def line(f, text, size, x, y, track=0, fill=PALE):
    d = ""
    for g, gs, gx, _, s in glyphs(f, text, size, track):
        p = SVGPathPen(gs, lambda v: f"{v:.1f}"); g.draw(TransformPen(p, (s, 0, 0, -s, x + gx, y))); d += p.getCommands()
    return f'<path fill="{fill}" d="{d}"/>'
def arc(f, text, size, r, mid, track=0, fill=GOLD, inward=False):
    """Text on a circle, centred at angle mid (0 = top, clockwise). inward: reads along the bottom."""
    w = width(f, text, size, track); d = ""; sg = -1 if inward else 1
    for g, gs, gx, gw, s in glyphs(f, text, size, track):
        a = mid + sg * (gx + gw / 2 - w / 2) / r; rot = a + (math.pi if inward else 0)
        px, py = CX + r * math.sin(a), CY - r * math.cos(a); c, n = math.cos(rot), math.sin(rot)
        p = SVGPathPen(gs, lambda v: f"{v:.1f}")
        g.draw(TransformPen(p, (s * c, s * n, s * n, -s * c, px - gw / 2 * c, py - gw / 2 * n))); d += p.getCommands()
    return f'<path fill="{fill}" d="{d}"/>'
query = " ".join(f'y{y}: contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z")'
                 "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}" for y in range(START.year, END.year + 1))
data = subprocess.check_output(["gh", "api", "graphql", "-f", 'query={user(login:"uzair-amir"){%s}}' % query], text=True)
days = {}
for y in json.loads(data)["data"]["user"].values():
    for w in y["contributionCalendar"]["weeks"]:
        for d in w["contributionDays"]: days[dt.date.fromisoformat(d["date"])] = d["contributionCount"]
n = (END - START).days // 7
weeks = [sum(days.get(START + dt.timedelta(7 * i + j), 0) for j in range(7)) for i in range(n)]
total = sum(c for d, c in days.items() if START <= d <= END)
# 7,705 on 2026-12-29 and it only grows. Less means private counts got hidden: keep the old medal.
if total < 7000:
    sys.exit(f"only {total} contributions visible, is 'Include private contributions' still on in the profile settings?")
peak = sorted(weeks)[int(.94 * n)]  # the few busiest weeks (one bulk week of 1,000+) are capped, or they flatten the rest
def env(t):
    """Smoothed weekly count at t in 0..1 -> 0..1 (square root, so quiet weeks still show)."""
    x = t * n - .5; tot = wt = 0
    for i in range(int(x) - 3, int(x) + 5):
        if 0 <= i < n: k = math.exp(-((x - i) / .8) ** 2); tot += k * min(weeks[i], peak); wt += k
    return math.sqrt(tot / wt / peak) if wt else 0
GAP = .10  # radians left open at the top, between "now" and the start
def ang(t): return GAP / 2 + t * (2 * math.pi - GAP)
def curve(fn, pts, close=False):
    out = []
    for i in range(pts + (0 if close else 1)):
        a, r = fn(i / pts); out.append(f"{CX + r * math.sin(a):.1f} {CY - r * math.cos(a):.1f}")
    return "M" + "L".join(out) + ("Z" if close else "")
R0, R1 = 178, 274
E = [env(i / 1600) for i in range(1601)]
K = 18
weave = "".join(curve(lambda t, k=k: (ang(t), R0 + (6 + (R1 - R0 - 6) * E[round(t * 1600)]) *
        (.5 + .5 * math.sin(2 * math.pi * (34 * t + k / K)))), 1600) for k in range(K))
edge = curve(lambda t: (ang(t), R0 + 9 + (R1 - R0 - 6) * E[round(t * 1600)]), 1000)
def rosette(r, amp, lobes, K, pts=720):
    return "".join(curve(lambda t, k=k: (2 * math.pi * t, r + amp * math.sin(lobes * 2 * math.pi * t + 2 * math.pi * k / K)), pts, True) for k in range(K))
bg = "".join(f'M{-20} {y}' + "".join(f"L{x} {y + 9 * math.sin(x / 61 + y / 47) + 6 * math.sin(x / 23 - y / 90):.1f}" for x in range(0, W + 21, 12)) for y in range(-10, H + 20, 13))
ticks = lab = ""
for d, name in [(START, "JUL 2024")] + [(dt.date(y, 1, 1), str(y)) for y in range(2025, END.year + 1) if (END - dt.date(y, 1, 1)).days > 35]:
    t = (d - START).days / (END - START).days; a = ang(t)
    i0 = round(t * 1600); top = R0 + 9 + (R1 - R0 - 6) * max(E[max(0, i0 - 45):i0 + (110 if d == START else 45)]); p = lambda r: f"{CX + r * math.sin(a):.1f} {CY - r * math.cos(a):.1f}"
    ticks += f"M{p(R0 - 5)}L{p(top + 16)}"
    low = math.pi / 2 < a < 3 * math.pi / 2
    lab += arc("b", name, 15, top + (32 if low else 21), a + (.2 if d == START else 0), 1.5, PALE, inward=low)
X = 668
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">
<title id="t">Uzair Amir, Software Engineer</title>
<desc id="d">An engraved gold medal. Its outer ring is drawn from weekly GitHub contributions between 1 July 2024 and today; it swells where more was shipped.</desc>
<style>
.turn{{transform-origin:{CX}px {CY}px;animation:t 240s linear infinite}}.back{{animation-direction:reverse}}
#sweep{{stroke-dasharray:1;stroke-dashoffset:0;animation:s 3.2s cubic-bezier(.4,0,.1,1)}}
@keyframes t{{to{{transform:rotate(360deg)}}}}@keyframes s{{from{{stroke-dashoffset:1}}}}
@media (prefers-reduced-motion:reduce){{.turn,#sweep{{animation:none}}}}
</style>
<defs><clipPath id="c"><rect width="{W}" height="{H}" rx="14"/></clipPath>
<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}"><path id="sweep" pathLength="1" fill="none" stroke="#fff" stroke-width="150" d="M{CX} {CY - 235}A235 235 0 1 1 {CX - .1} {CY - 235}"/></mask></defs>
<g clip-path="url(#c)" fill="none"><rect width="{W}" height="{H}" fill="{GREEN}"/>
<path d="{bg}" stroke="#2c6a55" stroke-width=".8" opacity=".55"/>
<circle cx="{CX}" cy="{CY}" r="{R0 - 5}" fill="{GREEN}" stroke="{GOLD}" stroke-width="1.6"/>
<g mask="url(#m)"><path d="{weave}" stroke="{GOLD}" stroke-width=".75" opacity=".9"/><path d="{edge}" stroke="{GOLD}" stroke-width="1.8"/></g>
<path d="{ticks}" stroke="{PALE}" stroke-width="1.4"/>
<circle cx="{CX}" cy="{CY}" r="126" stroke="{GOLD}" stroke-width="1.2"/>
<g class="turn"><path d="{rosette(98, 19, 12, 10)}" stroke="{GOLD}" stroke-width=".7"/></g>
<g class="turn back"><path d="{rosette(77, 7, 24, 4)}" stroke="{GOLD}" stroke-width=".7" opacity=".8"/></g>
<circle cx="{CX}" cy="{CY}" r="66" fill="{GOLD}"/><circle cx="{CX}" cy="{CY}" r="61" stroke="{GREEN}" stroke-width="1.2"/>
{line("b", "UA", 58, CX - width("b", "UA", 58, -1) / 2, CY + 21, -1, GREEN)}
{arc("b", "GOLD MEDALIST", 23, 141, 0, 4)}
{arc("b", "COMSATS UNIVERSITY ISLAMABAD", 15.5, 153.5, math.pi, 2, inward=True)}
{lab}
{line("r", "Uzair", 148, X - 6, 268, -3)}{line("r", "Amir", 148, X - 6, 402, -3)}
{line("i", "Software engineer", 45, X, 482, 0, GOLD)}
</g></svg>'''
open("assets/medal.svg", "w").write(svg)
print(f"{n} weeks, {total} contributions")
