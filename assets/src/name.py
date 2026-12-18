"""Draw "Mohammed Mehad" as an SVG that 3D-prints itself once:
a nozzle sweeps across and lays the name down layer by layer from the bottom up,
fresh layers glow orange and cool to the text color, then the layer lines clear.
Writes ../name-dark.svg and ../name-light.svg (pure SVG + CSS, no fonts embedded).

Usage: python3 name.py path/to/BricolageGrotesque[opsz,wdth,wght].ttf   (needs fonttools)
"""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

NAME = "Mohammed Mehad"
AXES = {"wght": 800, "wdth": 100, "opsz": 96}
W, H, PAD = 1200, 260, 24
HOT, NOZZLE = "#F07F2D", "#8b949e"
LAYERS, PRINT_S, START_S = 26, 2.6, 0.3      # layer count, print duration, delay before start
# text color + page background (layer lines are drawn in the background color)
THEMES = {"dark": ("#e6edf3", "#0d1117"), "light": ("#1f2328", "#ffffff")}


def outlines():
    f = instantiateVariableFont(TTFont(sys.argv[1]), AXES)
    upm, cmap, gs, hmtx = f["head"].unitsPerEm, f.getBestCmap(), f.getGlyphSet(), f["hmtx"]
    names = [cmap[ord(c)] for c in NAME]
    s = (W - 2 * PAD) / sum(hmtx[n][0] for n in names)
    cap = f["OS/2"].sCapHeight * s
    base = H / 2 + cap / 2
    x, d = PAD, ""
    for n in names:
        pen = SVGPathPen(gs)
        gs[n].draw(TransformPen(pen, (s, 0, 0, -s, x, base)))
        d += pen.getCommands()
        x += hmtx[n][0] * s
    return d, base, base - cap


def svg(d, base, cap, fg, bg):
    top, bot = cap - 6, base + 46
    span, lh = bot - top, (bot - top) / LAYERS
    done = START_S + PRINT_S
    css = f"""
.print{{transform:translateY({span:.1f}px);animation:up {PRINT_S}s steps({LAYERS},end) {START_S}s forwards}}
.noz{{transform:translateY({span:.1f}px);animation:up {PRINT_S}s steps({LAYERS},end) {START_S}s forwards,gone .4s {done + .1:.1f}s forwards}}
.sweep{{animation:sweep .2s linear infinite alternate}}
.cool{{fill:{fg};opacity:0;animation:fadein .9s ease forwards}}
.lines{{stroke:{bg};stroke-width:1.1;opacity:.55;animation:gone .8s {done + .5:.1f}s forwards}}
.final{{opacity:0;animation:fadein .1s {done + 1.3:.1f}s forwards}}
@keyframes up{{to{{transform:none}}}}
@keyframes sweep{{from{{transform:translateX({PAD - 20}px)}}to{{transform:translateX({W - PAD - 20}px)}}}}
@keyframes fadein{{to{{opacity:1}}}}
@keyframes gone{{to{{opacity:0}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.noz{{display:none}}.final{{opacity:1}}}}"""
    # each band cools a moment after the nozzle lays it down
    cools = "".join(
        f'<rect class="cool" x="0" y="{bot - (i + 1) * lh:.1f}" width="{W}" height="{lh + .6:.1f}" '
        f'style="animation-delay:{START_S + (i + 1) * PRINT_S / LAYERS + .35:.2f}s"/>' for i in range(LAYERS))
    lines = "".join(f'<path d="M0 {bot - i * lh:.1f}H{W}"/>' for i in range(1, LAYERS))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t">
<title id="t">Mohammed Mehad</title>
<style>{css}
</style>
<defs><clipPath id="name"><path d="{d}"/></clipPath>
<clipPath id="built"><rect class="print" x="0" y="{top:.1f}" width="{W}" height="{span:.1f}"/></clipPath></defs>
<g clip-path="url(#built)"><g clip-path="url(#name)"><rect fill="{HOT}" width="{W}" height="{H}"/>{cools}<g class="lines">{lines}</g></g></g>
<g transform="translate(0 {top - 30:.1f})"><g class="noz"><g class="sweep"><path d="M8 0h24v14l-6 10h-12l-6-10z" fill="{NOZZLE}"/><rect x="17" y="24" width="6" height="5" fill="{HOT}"/></g></g></g>
<path class="final" fill="{fg}" d="{d}"/>
</svg>
"""


if __name__ == "__main__":
    d, base, cap = outlines()
    out = Path(__file__).resolve().parent.parent
    for theme, (fg, bg) in THEMES.items():
        (out / f"name-{theme}.svg").write_text(svg(d, base, cap, fg, bg))
    print("wrote name-dark.svg, name-light.svg")
