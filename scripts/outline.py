"""Turns every <text> into outlined <path>s, so the panels need no fonts and look the same in every browser."""
import pathlib, re, xml.etree.ElementTree as ET
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
FONTS = pathlib.Path(__file__).parent / "fonts"
_fonts = {}

def _font(cls):
    if cls not in _fonts:
        f = TTFont(FONTS / {"d": "display.woff2", "b": "bold.woff2", "t": "body.woff2", "m": "mono.woff2"}[cls])
        _fonts[cls] = (f.getGlyphSet(), f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm)
    return _fonts[cls]

def measure(text, cls, size, ls=0):
    gs, cmap, hmtx, upm = _font(cls)
    return sum(hmtx[cmap[ord(ch)]][0] * size / upm if ord(ch) in cmap else size * .5 for ch in text) + ls * (len(text) - 1)

def drawable(text, cls):
    """Drops characters the font can't draw, such as emoji."""
    cmap = _font(cls)[1]
    return " ".join("".join(ch for ch in text if ord(ch) in cmap).split())

def _run(text, cls, size, x, y, ls, anchor):
    gs, cmap, hmtx, upm = _font(cls)
    k = size / upm
    glyphs = [cmap.get(ord(ch)) for ch in text]
    width = sum(hmtx[g][0] * k if g else size * .5 for g in glyphs) + ls * (len(text) - 1)
    x -= {"middle": width / 2, "end": width}.get(anchor, 0)
    d = []
    for g in glyphs:
        if g:
            pen = SVGPathPen(gs)
            gs[g].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            d.append(re.sub(r"(\d+\.\d)\d+", r"\1", pen.getCommands()))
        x += (hmtx[g][0] * k if g else size * .5) + ls
    return " ".join(d)

def outline(svg):
    root = ET.fromstring(svg)
    for parent in list(root.iter()):
        for i, el in enumerate(list(parent)):
            if el.tag != f"{{{NS}}}text":
                continue
            a = el.attrib
            cls, size = a["class"], float(a["font-size"])
            ls, anchor = float(a.get("letter-spacing", 0)), a.get("text-anchor", "start")
            runs = [(t.text or "", t.get("x", a.get("x", 0)), t.get("y", a.get("y", 0))) for t in el if t.tag == f"{{{NS}}}tspan"] or [(el.text or "", a.get("x", 0), a.get("y", 0))]
            d = " ".join(_run(t.replace("\n", ""), cls, size, float(x), float(y), ls, anchor) for t, x, y in runs)
            g = ET.Element(f"{{{NS}}}path", {"d": d, "fill": a.get("fill", "#000")})
            for key in ("transform", "opacity", "stroke", "stroke-width", "stroke-linejoin", "paint-order", "style"):
                if key in a: g.set(key, a[key])
            for child in el:
                if child.tag == f"{{{NS}}}animate": g.append(child)
            parent.remove(el); parent.insert(i, g)
    return ET.tostring(root, encoding="unicode")
