"""The last 12 months of GitHub contributions, 3D-printed as a vase.
One layer band per week, bottom (Dec 2025) to top (this week). The wider the layer, the more
contributions that week. Printed in spiral-vase style: a nozzle sweeps each layer, fresh plastic glows
orange and cools to the text colour as the print climbs, the top layer (this week) stays warm.
Writes ../year-dark.svg and ../year-light.svg (pure SVG + CSS + SMIL, no fonts embedded).

Usage: GITHUB_TOKEN=... python3 year.py            (fetches the calendar for LOGIN, default MexBuilds)
       python3 year.py contrib.json                (uses a saved GraphQL response instead)
Only the standard library, so the daily GitHub Action needs no installs.
"""
import json, math, os, sys, urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent
LOGIN = os.environ.get("LOGIN", "MexBuilds")
QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}"""
W, H = 1200, 460
CX = 600
FONT = "-apple-system,'Segoe UI',Noto Sans,Helvetica,Arial,sans-serif"
HOT = (240, 127, 45)
THEMES = {
    # pla colour, text, muted, page bg, plate, line colour
    "dark": dict(pla=(226, 231, 238), fg="#e6edf3", muted="#8b949e", bg="#0d1117", plate=(38, 44, 53), amb=.30),
    "light": dict(pla=(52, 57, 64), fg="#1f2328", muted="#59636e", bg="#ffffff", plate=(214, 219, 225), amb=.42),
}
LOBE, LOBE_W = .2, 6        # day bumps: how far a busy day pushes the wall out, how narrow the bump is
KEYS, TURN = 36, 16.0       # spin: key poses per turn (SMIL interpolates between them), seconds for the one turn
SUB = 4                     # sub-layers per week: real-looking layer lines, smooth profile between weeks
TILT = math.radians(11)     # camera looks down on the vase this much
R0, RMAX = 22.0, 150.0
BLUR = 1.7                  # weeks; softens the profile into a turned shape (callouts keep exact numbers)      # neck radius for a week with nothing, radius for the busiest week
Y_BASE, Y_TOP = 382.0, 52.0
LIGHT = (-0.55, 0.42, 0.72)


@__import__("functools").cache
def load():
    if len(sys.argv) > 1:
        data = json.load(open(sys.argv[1]))
    else:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not token:
            sys.exit("set GITHUB_TOKEN, or pass a saved contrib.json")
        req = urllib.request.Request("https://api.github.com/graphql",
                                     data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
                                     headers={"Authorization": f"bearer {token}", "User-Agent": "year-vase"})
        data = json.load(urllib.request.urlopen(req, timeout=30))
        if "errors" in data:
            sys.exit(f"GitHub API error: {data['errors']}")
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = [(w["contributionDays"][0]["date"], sum(d["contributionCount"] for d in w["contributionDays"]))
             for w in cal["weeks"]]
    daily = [[0] * 7 for _ in cal["weeks"]]
    for i, w in enumerate(cal["weeks"]):
        for d in w["contributionDays"]:
            daily[i][d["weekday"]] = d["contributionCount"]
    return cal["totalContributions"], weeks, daily


def norm(v):
    l = math.sqrt(sum(x * x for x in v)); return tuple(x / l for x in v)


L = norm(LIGHT)
HV = norm((L[0], L[1], L[2] + 1))


def lit(rgb, n, amb, spec=.42, shin=24):
    d = max(0.0, sum(a * b for a, b in zip(n, L)))
    s = spec * max(0.0, sum(a * b for a, b in zip(n, HV))) ** shin
    k = amb + (1 - amb) * d
    return "#%02x%02x%02x" % tuple(min(255, int(c * k + 255 * s)) for c in rgb)


def cyl_stops(rgb, amb):
    """Horizontal gradient stops for a vertical cylinder seen from the front."""
    out = []
    for i in range(25):
        u = i / 24
        x = 2 * u - 1
        n = (x, 0.0, math.sqrt(max(0.0, 1 - x * x)))
        out.append(f'<stop offset="{u:.3f}" stop-color="{lit(rgb, n, amb)}"/>')
    return "".join(out)


def pchip(ys):
    """Fritsch-Carlson monotone slopes, so the profile never dips below a quiet week."""
    n = len(ys)
    d = [ys[i + 1] - ys[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        m[i] = 0.0 if d[i - 1] * d[i] <= 0 else 2 / (1 / d[i - 1] + 1 / d[i])
    def f(t):
        i = min(int(t), n - 2); u = t - i
        h00, h10 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u
        h01, h11 = -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
        return h00 * ys[i] + h10 * m[i] + h01 * ys[i + 1] + h11 * m[i + 1]
    return f


def f1(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def band(r, yb, yt, k):
    ry = r * k
    a, b = f1(CX - r), f1(CX + r)
    return (f'M{a} {f1(yt)}V{f1(yb)}A{f1(r)} {f1(ry)} 0 0 0 {b} {f1(yb)}'
            f'V{f1(yt)}A{f1(r)} {f1(ry)} 0 0 1 {a} {f1(yt)}z')


def ellipse(r, y, k):
    return f'<ellipse cx="{CX}" cy="{f1(y)}" rx="{f1(r)}" ry="{f1(r * k)}"/>'


def build(theme):
    T = THEMES[theme]
    total, weeks, daily = load()
    nw = len(weeks)
    peak = max(t for _, t in weeks)
    raw = [math.sqrt(t / peak) for _, t in weeks]
    sm = []
    for i in range(nw):
        ws = [(math.exp(-((j - i) / BLUR) ** 2 / 2), raw[j]) for j in range(nw) if abs(j - i) <= 4]
        sm.append(max(raw[i] * .85, sum(a * b for a, b in ws) / sum(a for a, _ in ws)))
    top = max(sm)
    radii = [R0 + (RMAX - R0) * v / top for v in sm]
    prof = pchip(radii)
    k = math.sin(TILT)
    nl = nw * SUB
    lh = (Y_BASE - Y_TOP) / nl
    # radius of each sub-layer, sampled across its week (week centres hit the real value)
    rs = [max(R0, prof(min(nw - 1, max(0.0, (i + .5) / SUB - .5)))) for i in range(nl)]

    up = norm((0, math.cos(TILT), math.sin(TILT)))
    top_col = lit(T["pla"], up, T["amb"], spec=.1)
    hot_top = lit(HOT, up, .55, spec=.1)

    # each layer's outline: the week's base radius plus a bump at every day that had contributions
    def lobes(w):
        mx = max(daily[w]) or 1
        return [(2 * math.pi * d / 7, (c / mx) ** .5) for d, c in enumerate(daily[w]) if c]
    TH = [2 * math.pi * j / 144 for j in range(144)]
    def extent(i, yaw):
        lb = lobes(i // SUB)
        xs = [rs[i] * (1 + LOBE * sum(wt * max(0.0, math.cos(t - a)) ** LOBE_W for a, wt in lb)) * math.cos(t + yaw) for t in TH]
        return (min(xs) + max(xs)) / 2, (max(xs) - min(xs)) / 2       # centre offset, half width
    spin0 = None   # set below, once the print timing is known

    def rib_svg(w):
        """A shaded rib on each busy day's bump; it slides across the front as the vase turns."""
        out = []
        rw = sum(rs[w * SUB:(w + 1) * SUB]) / SUB
        yc, hh = Y_BASE - (w + .5) * SUB * lh, SUB * lh
        for a, wt in lobes(w):
            R = rw * .9
            wd = max(4.0, 2 * R * math.sin(.5))
            P = []
            for q in range(KEYS + 1):
                t = a + 2 * math.pi * (q % KEYS) / KEYS
                v = max(0.0, math.sin(t))
                P.append((R * math.cos(t), rw * k * math.sin(t), max(.02, v), min(1.0, v * v * 2.2) * (.45 + .55 * wt)))
            j = lambda f: ";".join(f(p) for p in P)
            x0, y0, s0, o0 = P[0]
            out.append(
                f'<g class="rib" transform="translate({f1(CX + x0)} {f1(yc + y0)})" opacity="{o0:.2f}">'
                f'<animateTransform attributeName="transform" type="translate" values="{j(lambda p: f1(CX + p[0]) + " " + f1(yc + p[1]))}" begin="@B@" dur="{TURN:g}s"/>'
                f'<animate attributeName="opacity" values="{j(lambda p: f"{p[3]:.2f}")}" begin="@B@" dur="{TURN:g}s"/>'
                f'<rect fill="url(#rb)" x="{f1(-wd / 2)}" y="{f1(-hh / 2)}" width="{f1(wd)}" height="{f1(hh)}" transform="scale({s0:.2f} 1)">'
                f'<animateTransform attributeName="transform" type="scale" values="{j(lambda p: f"{p[2]:.2f} 1")}" begin="@B@" dur="{TURN:g}s"/></rect></g>')
        return out

    body, ext0, ribs = [], [], []
    for i in range(nl):
        yb, yt = Y_BASE - i * lh, Y_BASE - (i + 1) * lh
        c0, h0 = extent(i, 0.0)
        ext0.append((c0, h0))
        ry = rs[i] * k
        a, b = f1(CX + c0 - h0), f1(CX + c0 + h0)
        d = (f'M{a} {f1(yt + .15)}V{f1(yb)}A{f1(h0)} {f1(ry)} 0 0 0 {b} {f1(yb)}'
             f'V{f1(yt + .15)}A{f1(h0)} {f1(ry)} 0 0 1 {a} {f1(yt + .15)}z')
        warm = i >= nl - SUB
        inner = f'<path{" class=\"wb\"" if warm else ""} d="{d}"/>'
        nxt = rs[i + 1] if i + 1 < nl else 0
        if rs[i] - nxt > .4:            # a ledge: the top of this layer shows around the next one
            inner += f'<ellipse class="cap" cx="{f1(CX + c0)}" cy="{f1(yt)}" rx="{f1(h0)}" ry="{f1(ry)}"/>'
        if i == nl - 1:                 # the open top of the vase: inner wall in shadow
            inner += (f'<ellipse class="cap" cx="{f1(CX + c0)}" cy="{f1(yt)}" rx="{f1(h0)}" ry="{f1(ry)}"/>'
                      f'<ellipse fill="#000" opacity=".55" cx="{f1(CX + c0)}" cy="{f1(yt + .4)}" rx="{f1(h0 - 2.2)}" ry="{f1((rs[i] - 2.2) * k)}"/>')
        if i % SUB == SUB - 1:
            ribs.extend(rib_svg(i // SUB))
        if not any(daily[i // SUB]):
            body.append(inner); body.extend(ribs); ribs.clear(); continue
        # spin: x' = centre_now + (x - centre_0) * (half_now / half_0)  ->  translate(tx) scale(s 1)
        tx, sc = [], []
        for q in range(KEYS + 1):
            c, h = extent(i, 2 * math.pi * (q % KEYS) / KEYS)
            s_ = h / h0
            tx.append(f1((CX + c) - (CX + c0) * s_)); sc.append(f"{s_:.3f}".rstrip("0").rstrip("."))
        body.append(f'<g class="sp"><animateTransform attributeName="transform" type="translate" values="{";".join(tx)}" begin="@B@" dur="{TURN:g}s"/>'
                    f'<g class="sp"><animateTransform attributeName="transform" type="scale" values="{";".join(s_ + " 1" for s_ in sc)}" begin="@B@" dur="{TURN:g}s"/>{inner}</g></g>')
        body.extend(ribs); ribs.clear()
    r_last, y_last = rs[-1], Y_BASE - nl * lh
    opening = ""

    # silhouette (for the hot glow): left edge up, right edge down
    pts = [(CX - rs[0], Y_BASE)] + [(CX + c - h, Y_BASE - (i + 1) * lh) for i, (c, h) in enumerate(ext0)]
    pts += [(CX + c + h, Y_BASE - (i + 1) * lh) for i, (c, h) in reversed(list(enumerate(ext0)))] + [(CX + rs[0], Y_BASE)]
    sil = "M" + " ".join(f"{f1(x)} {f1(y)}" for x, y in pts) + f"A{f1(rs[0])} {f1(rs[0] * k)} 0 0 1 {f1(CX - rs[0])} {f1(Y_BASE)}z"

    # build plate, a slab under the vase, perspective rectangle
    pw, pd = 215, 130
    plate_top = lit(T["plate"], up, .55, spec=0)
    plate_front = lit(T["plate"], (0, 0, 1), .45, spec=0)
    py = Y_BASE + 2
    pk = pd * k
    plate = (f'<path fill="{plate_top}" d="M{CX - pw} {f1(py)}L{CX - pw + 70} {f1(py - pk)}H{CX + pw - 70}L{CX + pw} {f1(py)}'
             f'L{CX + pw - 40} {f1(py + pk)}H{CX - pw + 40}z"/>'
             f'<path fill="{plate_front}" d="M{CX - pw + 40} {f1(py + pk)}H{CX + pw - 40}v9H{CX - pw + 40}z"/>')
    grid = "".join(f'<path d="M{CX + x} {f1(py - pk + 2)}L{CX + x * 1.12:.0f} {f1(py + pk - 2)}"/>' for x in range(-150, 151, 50))
    shadow = (f'<ellipse cx="{CX + 34}" cy="{f1(py + 6)}" rx="{f1(RMAX * .95)}" ry="{f1(RMAX * k * 1.2)}" fill="url(#sh)"/>')

    # ---- timing ----
    start, pdur = .5, 6.2
    done = start + pdur
    step = pdur / nl
    span = Y_BASE - y_last + 4

    # nozzle sweeps each week's layer once, side to side, as wide as that layer
    kf = []
    for w in range(nw):
        r = max(abs(c) + h for c, h in ext0[w * SUB:(w + 1) * SUB])
        x = (-r if w % 2 == 0 else r)
        kf.append(f"{w / nw * 100:.2f}%{{transform:translateX({f1(x)}px)}}")
    kf.append(f"100%{{transform:translateX({f1(-rs[-1] if nw % 2 == 0 else rs[-1])}px)}}")
    orbit = "@keyframes orbit{" + "".join(kf) + "}"

    # callouts: busiest week, and this week
    pk_w = max(range(nw), key=lambda i: weeks[i][1])
    yk = Y_BASE - (pk_w + .5) * SUB * lh
    t_this = weeks[-1][1]
    import datetime as dt
    month = lambda s: dt.date.fromisoformat(s).strftime("%b %Y")
    first, last = month(weeks[0][0]), month(weeks[-1][0])
    hot = "rgb(%d,%d,%d)" % HOT

    # a copy without any motion, swapped in for reduced motion: WebKit does not let CSS stop SMIL
    import re
    still = re.sub(r'<g class="rib".*?</rect></g>', "", "".join(body))
    still = re.sub(r'<animate(Transform)? [^>]*/>', "", still).replace('<g class="sp">', "<g>")
    css = f"""
.v path{{fill:url(#cy);stroke:{T['bg']};stroke-opacity:.12;stroke-width:.45}}
.cap{{fill:{top_col}}}
.grid{{stroke:{T['bg']};stroke-opacity:.35;stroke-width:1}}
.print{{transform:translateY({f1(span)}px);animation:up {pdur}s steps({nl},end) {start}s forwards}}
.glow{{transform:translateY({f1(span)}px);animation:up {pdur}s steps({nl},end) {start}s forwards,settle 2.6s ease-out {done:.2f}s forwards}}
.noz{{transform:translateY({f1(span)}px);animation:up {pdur}s steps({nl},end) {start}s forwards,gone .5s {done + .15:.2f}s forwards}}
.orb{{animation:orbit {pdur}s linear {start}s both}}
{orbit}
.late{{opacity:0;animation:in .8s ease {done + .4:.2f}s forwards}}
.v .wb{{fill:url(#cyh);animation:pulse 2.8s ease-in-out {done + .6:.2f}s infinite}}
@keyframes up{{to{{transform:none}}}}@keyframes gone{{to{{opacity:0}}}}@keyframes in{{to{{opacity:1}}}}
@keyframes settle{{to{{opacity:0}}}}@keyframes pulse{{50%{{filter:brightness(1.25)}}}}
text{{font:500 19px {FONT};fill:{T['muted']}}}.b{{fill:{T['fg']};font-weight:600}}.s{{font-size:16px}}
.ld{{stroke:{T['muted']};stroke-width:1;fill:none;stroke-dasharray:2 4}}
.still{{display:none}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.noz,.glow{{display:none}}.print{{transform:none}}.late{{opacity:1}}.spin{{display:none}}.still{{display:inline}}}}"""

    stops = cyl_stops(T["pla"], T["amb"])
    hx = CX + RMAX + 48
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{total} contributions in the last 12 months, shown as a 3D-printed vase: one layer per week, wider layers are busier weeks.">
<style>{css}</style>
<defs>
<linearGradient id="cy">{stops}</linearGradient><linearGradient id="rb"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".3" stop-color="#fff" stop-opacity="{.42 if theme == 'dark' else .3}"/><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset=".85" stop-color="#000" stop-opacity="{.34 if theme == 'dark' else .4}"/><stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient><linearGradient id="cyh">{cyl_stops(HOT, .5)}</linearGradient>
<radialGradient id="sh"><stop offset="0" stop-color="#000" stop-opacity="{.55 if theme == 'dark' else .22}"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<linearGradient id="hg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{hot}" stop-opacity=".95"/><stop offset=".25" stop-color="{hot}" stop-opacity=".55"/><stop offset="1" stop-color="{hot}" stop-opacity="0"/></linearGradient>
<clipPath id="pc"><rect class="print" x="0" y="{f1(y_last - 2)}" width="{W}" height="{f1(span + 2)}"/></clipPath>
<clipPath id="sil"><path d="{sil}"/></clipPath>
</defs>
{shadow}{plate}<g class="grid">{grid}</g>
<g clip-path="url(#pc)"><g class="v spin">{''.join(body)}</g><g class="v still">{still}</g>{opening}
<g clip-path="url(#sil)"><rect class="glow" fill="url(#hg)" x="{CX - RMAX - 5}" y="{f1(y_last - 2)}" width="{2 * RMAX + 10}" height="110"/></g></g>
<g transform="translate({CX - 20} {f1(y_last - 30)})"><g class="noz"><g class="orb"><path d="M8 0h24v14l-6 10h-12l-6-10z" fill="#8b949e"/><rect x="17" y="24" width="6" height="5" fill="{hot}"/></g></g></g>
<g class="late">
<path class="ld" d="M{f1(CX + rs[pk_w * SUB] + 10)} {f1(yk)}H{hx - 12}"/>
<text x="{hx}" y="{f1(yk + 6)}"><tspan class="b">{weeks[pk_w][1]}</tspan> in one week · {dt.date.fromisoformat(weeks[pk_w][0]).strftime('%b %-d')}</text>
<path class="ld" d="M{f1(CX + rs[-1] + 12)} {f1(y_last)}H{hx - 12}"/>
<text x="{hx}" y="{f1(y_last + 6)}"><tspan fill="{hot}" font-weight="600">this week</tspan> · still warm</text>
<text class="s" x="{CX - 262}" y="{f1(Y_BASE + 5)}" text-anchor="end">{first}</text>
<text class="s" x="{CX - 262}" y="{f1(y_last + 5)}" text-anchor="end">{last}</text>
<path class="ld" d="M{CX - 250} {f1(Y_BASE)}V{f1(y_last)}"/>
</g>
<text x="{CX}" y="{H - 18}" text-anchor="middle"><tspan class="b">{total} contributions</tspan> in 12 months · printed one week per layer, wider = busier</text>
</svg>"""
    svg = svg.replace("@B@", f"{done + 1:.2f}s")
    (OUT / f"year-{theme}.svg").write_text(svg)
    return len(svg)


if __name__ == "__main__":
    for t in THEMES:
        print(f"year-{t}.svg", f"{build(t) / 1024:.1f} KB")
