"""Builds the profile README as a stack of drawn SVG panels, light and dark.

Edit the content below, then run:  python3 scripts/build.py
It pulls live pull-request numbers and my newest repos from the GitHub search API (falls back to scripts/data.json),
and writes assets/light/*.svg, assets/dark/*.svg and README.md.
A GitHub Action (.github/workflows/update.yml) runs it every day.
"""
import json, math, os, pathlib, random, re, textwrap, urllib.error, urllib.request
from outline import outline, measure, drawable

ROOT = pathlib.Path(__file__).resolve().parent.parent
USER = "Aryan7098"
SITE = "https://www.aryang.me"

# ── content ────────────────────────────────────────────────────────────
# Repos not written up here are added automatically (see auto_missions). Their GitHub description is the text.
MISSIONS = [  # (file, title, one-liner, detail, stack, link label, link)
    ("upgrade-night-crew", "Upgrade Night Crew", "Broken upgrades, fixed overnight.",
     "AI agents repair failing Dependabot PRs, prove each fix, and leave a report by morning.",
     "Node.js · Omega · Tirion · SonarQube", "Watch demo", "https://youtu.be/UWnpmSXrvqU"),
    ("aura", "AURA", "A payments firewall for AI agents.",
     "Rules, an anomaly model and an LLM judge check every UPI payment first.",
     "Python · FastAPI · React · PostgreSQL", "Watch demo", "https://youtu.be/i0GGKH7kg-w"),
    ("codemem", "CodeMem", "Memory for coding agents.",
     "Root causes and decisions survive from one agent session to the next.",
     "Python · FalkorDB · FastMCP", "Watch demo", "https://youtu.be/Bajey850O08"),
    ("koro", "Koro", "One truth from a noisy crowd.",
     "Fuses stadium reports in any language into one trusted live picture.",
     "FastAPI · Next.js · Redis · Claude API", "View source", "https://github.com/Aryan7098/Koro"),
    ("autoreadme", "Auto-README", "Docs for every side project.",
     "Reads a repo through the GitHub API and writes its README with Gemini.",
     "JavaScript · Python · Gemini API", "View source", "https://github.com/Aryan7098/Auto-README-Generator"),
    ("terrastreak", "TerraStreak", "A carbon tracker that grows.",
     "Your daily footprint becomes a sunflower that blooms under budget and wilts over it.",
     "JavaScript · HTML · CSS · Chart.js", "View source", "https://github.com/Aryan7098/TerraStreak"),
]
WRITTEN = {"agent-upi-risk-authorizer": "aura", "codemem": "codemem", "koro": "koro", "auto-readme-generator": "autoreadme",
           "upgrade-night-crew": "upgrade-night-crew", "terrastreak": "terrastreak"}  # repo: its file in MISSIONS
SKIP = {USER.lower(), f"{USER.lower()}.github.io", "portfolio"}  # profile and website repos
MAX_AUTO = 3  # newest automatic missions shown
STACK = [
    ("Languages", "Python · TypeScript · C++ · SQL"),
    ("AI / ML", "PyTorch · scikit-learn · Hugging Face · LLM agents"),
    ("Backend", "FastAPI · Next.js · React"),
    ("Data", "PostgreSQL · Redis · Pandas"),
    ("Tools", "Docker · Git · Linux"),
]
COMMS = [  # (file, label, sub, link)
    ("portfolio", "Portfolio", "aryang.me", SITE),
    ("resume", "Résumé", "aryang.me/resume", SITE + "/resume.pdf"),
    ("linkedin", "LinkedIn", "linkedin.com/in/aryan", "https://www.linkedin.com/in/aryan-gopinathan-160674253"),
    ("x", "X", "@Aryan_7098_", "https://x.com/Aryan_7098_"),
    ("call", "Book a call", "30 min · cal.com", "https://cal.com/aryan7098/30min"),
]
OSS_ORDER = ["kubescape/kubescape", "google/osv-scanner", "aquasecurity/trivy", "hiero-ledger/hiero-sdk-js", "OWASP/cve-lite-cli"]
PRS_URL = f"https://github.com/search?q=author%3A{USER}+-user%3A{USER}+is%3Apr&type=pullrequests"

THEMES = {
    "light": dict(paper="#EFE7D6", paper2="#E3D8C1", ink="#17171B", plate="#1D1E24", on="#EFE7D6",
                  orange="#EE5A24", tint="#F6B48A", muted="#6E6656", grain=.13),
    "dark": dict(paper="#111216", paper2="#1B1D23", ink="#EFE7D6", plate="#23262E", on="#EFE7D6",
                 orange="#FF6B35", tint="#7A3A1E", muted="#9C9484", grain=.2),
}

# ── live data ──────────────────────────────────────────────────────────
def github(path, accept="application/vnd.github+json"):
    req = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={"Accept": accept, **({"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {})})
    return urllib.request.urlopen(req, timeout=20).read().decode("utf-8")

def search(kind, query):
    return json.loads(github(f"search/{kind}?q={query}&per_page=100"))["items"]

YOUTUBE = re.compile(r"https?://(?:www\.)?(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|shorts/))[\w-]{11}")

def find_demo(name):
    """The first YouTube link in a repo's README, on a line that calls it a demo or video."""
    try:
        readme = github(f"repos/{USER}/{name}/readme", "application/vnd.github.raw+json")
    except urllib.error.HTTPError as e:
        if e.code == 404: return ""  # no README
        raise
    for line in readme.splitlines():
        if (m := YOUTUBE.search(line)) and re.search("demo|video|watch", YOUTUBE.sub("", line), re.I):
            return m[0]
    return ""

def cached(key, fetch):
    """Live data, or the last saved copy when GitHub is offline or rate-limited."""
    cache = ROOT / "scripts" / "data.json"
    saved = json.loads(cache.read_text(encoding="utf-8"))
    try:
        saved[key] = fetch()
        cache.write_text(json.dumps(saved, indent=1), encoding="utf-8")
    except Exception as e:
        print(f"using cached {key}:", e)
    return saved.get(key, {})

def fetch_oss():
    """Pull requests Aryan opened in other people's repos."""
    repos = {}
    for it in search("issues", f"author:{USER}+is:pr+-user:{USER}"):
        r = it["repository_url"].split("/repos/")[1]
        o, m = repos.get(r, (0, 0))
        repos[r] = (o + 1, m + (1 if it.get("pull_request", {}).get("merged_at") else 0))
    return repos

def fetch_projects():
    """Aryan's own public repos (no forks), newest first."""
    mine = [r for r in search("repositories", f"user:{USER}")
            if not r["fork"] and not r["private"] and r["name"].lower() not in SKIP]
    return [{"name": r["name"], "url": r["html_url"], "description": r["description"] or "",
             "demo": "" if r["name"].lower() in WRITTEN else find_demo(r["name"]),
             "stack": " · ".join([r["language"] or "Code", *r["topics"]][:5])}
            for r in sorted(mine, key=lambda r: r["created_at"], reverse=True)]

def auto_missions(projects):
    """Repos not in MISSIONS. One shows up once it has a description on GitHub: that text is what gets published."""
    return [(p["name"].lower(), " ".join(w if w != w.lower() else w.capitalize() for w in p["name"].replace("_", "-").split("-")), "", drawable(p["description"], "t"),
             p["stack"], *(("Watch demo", p["demo"]) if p.get("demo") else ("View source", p["url"])))
            for p in projects if p["description"] and p["name"].lower() not in WRITTEN]

# ── drawing helpers ────────────────────────────────────────────────────
CSS = """
.a{transform-box:fill-box;transform-origin:center}
.blink{animation:blink 1.4s steps(1) infinite}@keyframes blink{50%{opacity:.15}}
.twinkle{animation:tw 2.6s ease-in-out infinite}@keyframes tw{50%{opacity:.15;transform:scale(.5)}}
.hover{animation:hover 3s ease-in-out infinite}@keyframes hover{50%{transform:translateY(-8px)}}
.flame{transform-box:fill-box;transform-origin:50% 0;animation:flame .14s ease-in-out infinite alternate}
@keyframes flame{to{transform:scaleY(1.25) scaleX(.9)}}
.puff{animation:puff 2.4s ease-out infinite}@keyframes puff{0%{transform:scale(.6);opacity:0}25%{opacity:1}100%{transform:scale(1.25) translateX(var(--dx,0));opacity:0}}
.flow{animation:flow 1s linear infinite}@keyframes flow{to{stroke-dashoffset:-24}}
.flowS{animation:flowS 3s linear infinite}@keyframes flowS{to{stroke-dashoffset:-120}}
.rise{animation:rise .8s cubic-bezier(.2,.9,.2,1) both}@keyframes rise{from{transform:translateY(24px);opacity:0}}
.fill{transform-box:fill-box;transform-origin:0 50%;animation:fill 1.6s cubic-bezier(.3,.9,.3,1) both .3s}@keyframes fill{from{transform:scaleX(0)}}
.spin{animation:spin 30s linear infinite}@keyframes spin{to{transform:rotate(360deg)}}
.sway{animation:sway 6s ease-in-out infinite}@keyframes sway{50%{transform:rotate(8deg) translateY(-6px)}}
.flip{transform-box:fill-box;transform-origin:center;animation:flip .5s cubic-bezier(.3,1.6,.5,1) both}@keyframes flip{from{transform:translateX(-14px)}}
.scan{animation:scan 2.8s ease-in-out infinite}@keyframes scan{0%,100%{transform:translateX(0)}50%{transform:translateX(var(--dx))}}
"""

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def svg(w, h, body, c, css=""):
    defs = f"""<filter id="g" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" stitchTiles="stitch"/>
<feColorMatrix values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1.7 -.65"/></filter>
<pattern id="ht" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="3" cy="3" r="1.5" fill="{c['ink']}"/></pattern>
<pattern id="htP" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="3" cy="3" r="1.3" fill="{c['on']}"/></pattern>
<pattern id="htO" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="3" cy="3" r="1.6" fill="{c['orange']}"/></pattern>
<linearGradient id="lr" x2="1"><stop offset=".35" stop-color="#000"/><stop offset="1" stop-color="#fff"/></linearGradient>
<linearGradient id="tb" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>
<radialGradient id="rad" cx=".3" cy=".3" r=".9"><stop offset=".35" stop-color="#000"/><stop offset="1" stop-color="#fff"/></radialGradient>"""
    return outline(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<defs><style>{CSS}{css}</style>{defs}</defs>
<rect width="{w}" height="{h}" fill="{c['paper']}"/>
{body}
<rect width="{w}" height="{h}" filter="url(#g)" opacity="{c['grain']}"/>
</svg>""")

def shade(id, shape, grad, pattern="ht", opacity=.55):
    """Riso-style halftone shading: dots that fade in along a gradient, clipped to a shape."""
    return (f'<mask id="{id}"><g fill="url(#{grad})">{shape}</g></mask>'
            f'<g mask="url(#{id})" opacity="{opacity}"><rect x="-1000" y="-1000" width="3000" height="3000" fill="url(#{pattern})"/></g>')

def arrow(x, y, s, color, w=2.4):
    """A ↗ arrow drawn as a path (the fonts have no arrow glyph)."""
    return f'<path d="M{x},{y+s} L{x+s},{y} M{x+s*.3},{y} H{x+s} V{y+s*.7}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'

def fit(text, cls, width, ls=0):
    return width / measure(text, cls, 100, ls * 1) * 100

def sparkle(x, y, r, color, delay):
    return (f'<g transform="translate({x} {y})"><g class="a twinkle" style="animation-delay:{delay:.2f}s">'
            f'<path d="M0,{-r} Q0,0 {r},0 Q0,0 0,{r} Q0,0 {-r},0 Q0,0 0,{-r}Z" fill="{color}"/></g></g>')

def screw(x, y, c):
    return f'<circle cx="{x}" cy="{y}" r="5" fill="{c["paper2"]}" stroke="{c["ink"]}" stroke-width="1.2"/><path d="M{x-3},{y-3} L{x+3},{y+3}" stroke="{c["ink"]}" stroke-width="1.4"/>'

# ── panels ─────────────────────────────────────────────────────────────
def hero(c):
    W, H = 1000, 500
    rnd = random.Random(3)
    stars = "".join(sparkle(rnd.randint(560, 980), rnd.randint(20, 300), rnd.choice([4, 5, 7]), c["ink"], rnd.uniform(0, 2.5)) for _ in range(14))
    size1, size2 = fit("ARYAN", "d", 440), fit("GOPINATHAN", "d", 440)
    b1 = 112 + size1 * .7          # cap height of Archivo is about .7 em
    b2 = b1 + 18 + size2 * .7
    name = (f'<text x="56" y="{b1:.0f}" class="d" font-size="{size1:.1f}" fill="{{f}}">ARYAN</text>'
            f'<text x="56" y="{b2:.0f}" class="d" font-size="{size2:.1f}" fill="{{f}}">GOPINATHAN</text>')
    y_tag = b2 + 52
    # rocket, drawn around x=0 (centre line), nozzle at y=0
    rx, ry = 790, 372
    rocket = f"""<g transform="translate({rx} {ry})"><g class="hover">
<g class="flame"><path d="M-17,0 Q-24,46 0,92 Q24,46 17,0Z" fill="{c['orange']}"/><path d="M-9,0 Q-12,30 0,58 Q12,30 9,0Z" fill="{c['tint']}"/></g>
<path d="M-20,-8 L-24,4 H24 L20,-8Z" fill="{c['ink']}"/>
<path d="M-34,-200 Q0,-300 34,-200 V-8 H-34Z" fill="{c['paper']}" stroke="{c['ink']}" stroke-width="3.5" stroke-linejoin="round"/>
{shade("rk", '<path d="M-34,-200 Q0,-300 34,-200 V-8 H-34Z"/>', "lr", "ht", .55)}
<path d="M-31,-196 Q0,-288 31,-196Z" fill="{c['orange']}"/>
<rect x="-34" y="-92" width="68" height="12" fill="{c['orange']}"/>
<circle cy="-140" r="19" fill="{c['ink']}"/><circle cy="-140" r="12" fill="{c['tint']}"/><path d="M-6,-146 a8,8 0 0 1 9,-3" stroke="{c['paper']}" stroke-width="3" fill="none" stroke-linecap="round"/>
<path d="M-34,-70 L-66,-26 V0 L-34,-12Z" fill="{c['orange']}" stroke="{c['ink']}" stroke-width="3.5" stroke-linejoin="round"/>
<path d="M34,-70 L66,-26 V0 L34,-12Z" fill="{c['orange']}" stroke="{c['ink']}" stroke-width="3.5" stroke-linejoin="round"/>
</g></g>"""
    tower = "".join(f'<path d="M640,{y} L668,{y+30} M668,{y} L640,{y+30}" stroke="{c["ink"]}" stroke-width="1.6"/>' for y in range(150, 400, 30))
    puffs = "".join(f'<g transform="translate({x} {y})"><circle class="a puff" r="{r}" fill="{c["paper"]}" stroke="{c["ink"]}" stroke-width="2.5" style="animation-delay:{d}s;--dx:{dx}px"/></g>'
                    for x, y, r, d, dx in [(740, 448, 26, 0, -20), (842, 450, 24, .6, 20), (708, 462, 18, 1.2, -30), (872, 464, 18, 1.8, 30), (790, 458, 30, .3, 0)])
    body = f"""
<circle cx="800" cy="230" r="170" fill="{c['orange']}"/>
{shade("pl", '<circle cx="800" cy="230" r="170"/>', "rad", "ht", .7)}
<g transform="rotate(-14 800 230)"><ellipse cx="800" cy="230" rx="215" ry="58" fill="none" stroke="{c['ink']}" stroke-width="2" stroke-dasharray="3 7"/>
<circle r="7" fill="{c['ink']}"><animateMotion dur="9s" repeatCount="indefinite" path="M1015,230 A215,58 0 1 1 585,230 A215,58 0 1 1 1015,230"/></circle></g>
{stars}
<rect x="636" y="140" width="36" height="300" fill="none" stroke="{c['ink']}" stroke-width="3"/>{tower}
<path d="M672,200 H720 M672,300 H730" stroke="{c['ink']}" stroke-width="5"/>
{rocket}
<rect x="560" y="440" width="440" height="60" fill="{c['paper']}"/>
{shade("gr", '<rect x="560" y="440" width="440" height="60"/>', "tb", "ht", .35)}
<line x1="560" y1="440" x2="1000" y2="440" stroke="{c['ink']}" stroke-width="3"/>
{puffs}
<g transform="translate(870 40)"><rect width="110" height="44" rx="6" fill="{c['plate']}"/>
<text x="14" y="28" class="m" font-size="17" fill="{c['on']}">T−00:07</text><circle cx="96" cy="22" r="5" fill="{c['orange']}" class="blink"/></g>
<g class="rise"><text x="56" y="82" class="m" font-size="14" fill="{c['muted']}" letter-spacing="2">MISSION CONTROL · CALLSIGN {USER.upper()}</text>
<circle cx="44" cy="77" r="5" fill="{c['orange']}" class="blink"/></g>
<g class="rise" style="animation-delay:.1s"><g transform="translate(4 4)">{name.format(f=c['orange'])}</g>{name.format(f=c['ink'])}</g>
<g class="rise" style="animation-delay:.25s"><text class="t" font-size="21" fill="{c['ink']}"><tspan x="56" y="{y_tag:.0f}">I build AI agents you can trust</tspan><tspan x="56" y="{y_tag+28:.0f}">with real actions: payments, code, crowds.</tspan></text></g>
<g class="rise" style="animation-delay:.4s"><rect x="56" y="{y_tag+56:.0f}" width="214" height="48" rx="8" fill="{c['ink']}"/>
<text x="78" y="{y_tag+87:.0f}" class="b" font-size="18" fill="{c['paper']}">Launch portfolio</text>{arrow(238, y_tag + 72, 12, c['paper'])}
<text x="290" y="{y_tag+87:.0f}" class="m" font-size="14" fill="{c['muted']}">aryang.me</text></g>"""
    return svg(W, H, body, c)

def metric(label, value, sub, frac, c, i):
    W, H = 250, 140
    body = f"""<g class="rise" style="animation-delay:{i*.12:.2f}s">
<text x="14" y="34" class="m" font-size="13" fill="{c['muted']}" letter-spacing="1.5">{esc(label.upper())}</text>
<text x="12" y="92" class="d" font-size="52" fill="{c['ink']}">{esc(value)}</text>
<path d="M{20+measure(value, 'd', 52)},62 l10,-14 l10,14z" fill="{c['orange']}"/>
<rect x="14" y="104" width="222" height="4" fill="{c['paper2']}"/>
<rect class="fill" x="14" y="104" width="{222*frac:.0f}" height="4" fill="{c['orange']}" style="animation-delay:{.3+i*.15:.2f}s"/>
<text x="14" y="128" class="t" font-size="14" fill="{c['muted']}">{esc(sub)}</text></g>"""
    return svg(W, H, body, c)

GLYPHS = {
    "missions": "M0,-11 Q7,-4 5,8 H-5 Q-7,-4 0,-11Z M-5,4 L-9,10 H-5 M5,4 L9,10 H5",
    "oss": "M-9,0 A9,9 0 1 1 9,0 M0,0 L6,-6 M-9,0 H-6 M9,0 H6 M0,-9 V-6",
    "stack": "M-9,-7 H9 V9 H-9Z M-9,-1 H9 M-3,-7 V-1",
    "comms": "M-2,10 L0,-2 L2,10 M-6,-6 A8,8 0 0 1 6,-6 M-9,-10 A13,13 0 0 1 9,-10",
}

def title(text, sub, glyph, c):
    W, H = 1000, 96
    body = f"""<g transform="translate(76 52)"><rect x="-20" y="-20" width="40" height="40" rx="8" fill="{c['orange']}"/>
<path d="{GLYPHS[glyph]}" fill="none" stroke="{c['ink']}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></g>
<text x="112" y="63" class="b" font-size="30" fill="{c['ink']}">{esc(text)}</text>
<text x="944" y="60" text-anchor="end" class="m" font-size="13" fill="{c['muted']}" letter-spacing="2">{esc(sub.upper())}</text>
<line class="flow" x1="112" y1="80" x2="944" y2="80" stroke="{c['ink']}" stroke-width="1.6" stroke-dasharray="2 6" stroke-linecap="round"/>"""
    return svg(W, H, body, c)

def mission(n, title_, line, detail, stack, label, c):
    W, H = 1000, 200
    rnd = random.Random(n)
    pts = " ".join(f"{i*8},{rnd.randint(-14, 14)}" for i in range(31))
    # detail wraps at ~54 characters: two lines under the one-liner, or three without one
    top, room = (118, 2) if line else (94, 3)
    lines = textwrap.wrap(detail, 54, max_lines=room, placeholder="...")
    detail_svg = "".join(f'<tspan x="226" y="{top + i*20}">{esc(l)}</tspan>' for i, l in enumerate(lines))
    body = f"""<rect x="40" y="10" width="920" height="180" rx="10" fill="{c['plate']}"/>
<rect x="40" y="10" width="920" height="180" rx="10" fill="url(#htP)" opacity=".06"/>
{screw(54, 24, c)}{screw(54, 176, c)}{screw(946, 24, c)}{screw(946, 176, c)}
<line class="flowS" x1="986" y1="0" x2="986" y2="{H}" stroke="{c['orange']}" stroke-width="6" stroke-dasharray="40 8"/>
<line x1="960" y1="100" x2="986" y2="100" stroke="{c['orange']}" stroke-width="6"/>
<g transform="translate(130 100)"><circle r="56" fill="{c['paper']}" stroke="{c['orange']}" stroke-width="6"/>
<circle r="46" fill="none" stroke="{c['ink']}" stroke-width="1.2" stroke-dasharray="2 4"/>
<g class="a spin"><path d="M0,-56 V-46 M0,56 V46 M-56,0 H-46 M56,0 H46" stroke="{c['ink']}" stroke-width="2.5"/></g>
<text y="-18" text-anchor="middle" class="m" font-size="10" fill="{c['muted']}" letter-spacing="2">MISSION</text>
<text y="22" text-anchor="middle" class="d" font-size="36" fill="{c['ink']}">{n:02d}</text></g>
<rect x="206" y="26" width="510" height="148" rx="6" fill="{c['paper']}"/>
{shade(f"scr{n}", '<rect x="206" y="26" width="510" height="148" rx="6"/>', "lr", "ht", .12)}
<text x="226" y="66" class="d" font-size="{min(30, fit(title_, 'd', 470)):.4g}" fill="{c['ink']}">{esc(title_)}</text>
<text x="226" y="92" class="b" font-size="17" fill="{c['orange']}">{esc(line)}</text>
<text class="t" font-size="16" fill="{c['ink']}">{detail_svg}</text>
<text x="226" y="162" class="m" font-size="12" fill="{c['muted']}">{esc(stack)}</text>
<circle cx="748" cy="48" r="5" fill="{c['orange']}" class="blink" style="animation-delay:{n*.3:.1f}s"/>
<text x="762" y="53" class="m" font-size="13" fill="{c['on']}" letter-spacing="2">LAUNCHED</text>
<clipPath id="tel{n}"><rect x="742" y="74" width="196" height="40"/></clipPath>
<g clip-path="url(#tel{n})"><g transform="translate(742 94)"><g class="scan" style="--dx:-48px">
<polyline points="{pts}" fill="none" stroke="{c['orange']}" stroke-width="2" stroke-linejoin="round"/></g></g></g>
<line x1="742" y1="118" x2="938" y2="118" stroke="{c['on']}" stroke-width="1" opacity=".3"/>
<text x="742" y="160" class="b" font-size="18" fill="{c['on']}">{esc(label)}</text>{arrow(748 + measure(label, 'b', 18), 146, 12, c['on'])}"""
    return svg(W, H, body, c)

def docking(repos, c):
    W, H = 1000, 330
    keyframes, gauges = "", ""
    for i, r in enumerate(OSS_ORDER):
        opened, merged = repos.get(r, (0, 0))
        frac = merged / opened if opened else 0
        x, y = 140 + i * 180, 150
        a0, a1 = -120, -120 + 240 * frac
        keyframes += f"@keyframes n{i}{{0%{{transform:rotate({a0}deg)}}70%{{transform:rotate({a1+4:.0f}deg)}}85%{{transform:rotate({a1-2:.0f}deg)}}100%{{transform:rotate({a1:.0f}deg)}}}}"
        ticks = "".join(f'<line x1="0" y1="-58" x2="0" y2="{-50 if k % 2 else -46}" transform="rotate({-120+k*24})" stroke="{c["on"]}" stroke-width="{2 if k % 5 == 0 else 1.2}"/>' for k in range(11))
        arc = f'M{58*math.sin(math.radians(-120)):.1f},{-58*math.cos(math.radians(-120)):.1f} A58,58 0 {1 if 240*frac > 180 else 0} 1 {58*math.sin(math.radians(a1)):.1f},{-58*math.cos(math.radians(a1)):.1f}'
        repo = r.split("/")[1]
        gauges += f"""<g transform="translate({x} {y})">
<circle r="70" fill="#2A2C34" stroke="{c['on']}" stroke-width="2"/>
<circle r="64" fill="none" stroke="{c['on']}" stroke-width=".8" opacity=".4"/>{ticks}
{'' if frac == 0 else f'<path d="{arc}" fill="none" stroke="{c["orange"]}" stroke-width="6"/>'}
<g style="animation:n{i} 1.6s cubic-bezier(.3,.8,.3,1) both {.3+i*.15:.2f}s"><path d="M-3,8 L0,-52 L3,8Z" fill="{c['orange']}"/></g>
<circle r="8" fill="{c['on']}"/>
<text y="34" text-anchor="middle" class="d" font-size="24" fill="{c['on']}">{merged}/{opened}</text>
<text y="52" text-anchor="middle" class="m" font-size="9" fill="{c['on']}" letter-spacing="2" opacity=".7">MERGED</text>
<text y="-84" text-anchor="middle" class="b" font-size="{16 if len(repo) < 12 else 14}" fill="{c['on']}">{esc(repo)}</text></g>"""
    total_o = sum(o for o, _ in repos.values()); total_m = sum(m for _, m in repos.values())
    body = f"""<rect x="40" y="16" width="920" height="270" rx="12" fill="{c['plate']}"/>
<rect x="40" y="16" width="920" height="270" rx="12" fill="url(#htP)" opacity=".06"/>
{screw(56, 32, c)}{screw(944, 32, c)}{screw(56, 270, c)}{screw(944, 270, c)}
{gauges}
<rect x="60" y="250" width="880" height="1" fill="{c['on']}" opacity=".2"/>
<text x="70" y="275" class="m" font-size="12" fill="{c['on']}" letter-spacing="1.5" opacity=".8">{total_m} MERGED · {total_o} PULL REQUESTS · UPDATED DAILY FROM GITHUB</text>
<circle cx="770" cy="270" r="4" fill="{c['orange']}" class="blink"/>
<text x="896" y="275" text-anchor="end" class="b" font-size="15" fill="{c['on']}">All PRs</text>{arrow(904, 264, 11, c['on'], 2)}
<text x="500" y="318" text-anchor="middle" class="t" font-size="14" fill="{c['muted']}">Security and cloud-native tools I contribute to.</text>"""
    return svg(W, H, body, c, css=keyframes)

def payload(c):
    W, H = 1000, 300
    rows = ""
    for i, (k, v) in enumerate(STACK):
        y = 58 + i * 44
        rows += f"""<g class="rise" style="animation-delay:{.1+i*.1:.2f}s">
<rect x="350" y="{y-17}" width="40" height="22" rx="11" fill="{c['orange']}"/>
<g class="flip" style="animation-delay:{.4+i*.15:.2f}s"><circle cx="379" cy="{y-6}" r="8" fill="{c['on']}"/></g>
<text x="410" y="{y}" class="b" font-size="17" fill="{c['orange']}">{esc(k)}</text>
<text x="530" y="{y}" class="t" font-size="17" fill="{c['on']}">{esc(v)}</text>
<line x1="350" y1="{y+16}" x2="930" y2="{y+16}" stroke="{c['on']}" stroke-width=".8" opacity=".15"/></g>"""
    sat = f"""<g transform="translate(190 150)"><g class="sway">
<g stroke="{c['on']}" stroke-width="2">{''.join(f'<rect x="{x}" y="-24" width="48" height="48" fill="{c["orange"]}" fill-opacity=".85"/>' for x in (-124, -72))}
{''.join(f'<rect x="{x}" y="-24" width="48" height="48" fill="{c["orange"]}" fill-opacity=".85"/>' for x in (24, 76))}
{''.join(f'<line x1="{x}" y1="-24" x2="{x}" y2="24"/><line x1="{x-24}" y1="0" x2="{x+24}" y2="0"/>' for x in (-100, -48, 48, 100))}</g>
<line x1="-24" y1="0" x2="24" y2="0" stroke="{c['on']}" stroke-width="4"/>
<rect x="-26" y="-34" width="52" height="68" rx="4" fill="{c['paper']}" stroke="{c['on']}" stroke-width="2.5"/>
{shade("satS", '<rect x="-26" y="-34" width="52" height="68" rx="4"/>', "lr", "ht", .5)}
<rect x="-14" y="-20" width="28" height="12" fill="{c['ink']}"/><circle cy="14" r="7" fill="{c['orange']}" class="blink"/>
<path d="M0,-34 V-52 M-12,-64 A14,14 0 0 0 12,-64" fill="none" stroke="{c['on']}" stroke-width="2.5"/>
</g></g>"""
    body = f"""<rect x="40" y="10" width="920" height="270" rx="12" fill="{c['plate']}"/>
<rect x="40" y="10" width="920" height="270" rx="12" fill="url(#htP)" opacity=".06"/>
{screw(56, 26, c)}{screw(944, 26, c)}{screw(56, 264, c)}{screw(944, 264, c)}
{''.join(sparkle(x, y, 4, c['on'], d) for x, y, d in [(70, 60, 0), (300, 70, .8), (90, 240, 1.6), (310, 230, 2.2), (200, 40, 1.1)])}
{sat}
<line x1="330" y1="36" x2="330" y2="254" stroke="{c['on']}" stroke-width="1" opacity=".25"/>
{rows}"""
    return svg(W, H, body, c)

def comm(label, sub, c, i):
    W, H = 200, 120
    body = f"""<rect x="16" y="22" width="174" height="86" rx="10" fill="{c['ink']}"/>
<rect x="10" y="14" width="174" height="86" rx="10" fill="{c['paper']}" stroke="{c['ink']}" stroke-width="2.5"/>
{shade(f"k{i}", '<rect x="10" y="14" width="174" height="86" rx="10"/>', "tb", "ht", .14)}
<circle cx="166" cy="32" r="5" fill="{c['orange']}" class="blink" style="animation-delay:{i*.28:.2f}s"/>
<text x="26" y="62" class="b" font-size="21" fill="{c['ink']}">{esc(label)}</text>
<text x="26" y="86" class="m" font-size="11" fill="{c['muted']}">{esc(sub)}</text>
{arrow(154, 72, 14, c['ink'], 2.6)}"""
    return svg(W, H, body, c)

def footer(c):
    W, H = 1000, 200
    body = f"""<circle cx="500" cy="820" r="700" fill="{c['orange']}"/>
{shade("hz", '<circle cx="500" cy="820" r="700"/>', "tb", "ht", .5)}
<path id="orb" d="M60,150 Q500,40 940,150" fill="none" stroke="{c['ink']}" stroke-width="1.6" stroke-dasharray="3 7"/>
<g><animateMotion dur="7s" repeatCount="indefinite" rotate="auto" path="M60,150 Q500,40 940,150"/>
<path d="M-14,-5 L10,0 L-14,5 L-10,0Z" fill="{c['ink']}"/><path d="M-14,-2 L-26,0 L-14,2Z" fill="{c['orange']}"/></g>
{''.join(sparkle(x, y, r, c['ink'], d) for x, y, r, d in [(120, 50, 5, 0), (380, 30, 4, .7), (640, 46, 6, 1.4), (880, 40, 4, 2.1)])}
<text x="500" y="176" text-anchor="middle" class="m" font-size="13" fill="{c['paper']}" letter-spacing="3">SIGNING OFF · ARYANG.ME</text>"""
    return svg(W, H, body, c)

# ── build ──────────────────────────────────────────────────────────────
def pic(name, alt, width, link=None):
    img = (f'<picture><source media="(prefers-color-scheme: dark)" srcset="./assets/dark/{name}.svg" />'
           f'<img src="./assets/light/{name}.svg" width="{width}" align="top" alt="{esc(alt)}" /></picture>')
    return f'<a href="{link}">{img}</a>' if link else img

def main():
    repos = cached("repos", fetch_oss)
    projects = cached("projects", fetch_projects)
    auto = auto_missions(projects)
    newest = [WRITTEN.get(p["name"].lower(), p["name"].lower()) for p in projects]
    missions = sorted(auto[:MAX_AUTO] + MISSIONS, key=lambda m: newest.index(m[0]) if m[0] in newest else len(newest))
    opened = sum(o for o, _ in repos.values()); merged = sum(m for _, m in repos.values())
    upstream = len([r for r, (_, m) in repos.items() if m])
    metrics = [  # (file, label, value, sub, bar fill)
        ("m-merged", "Merged PRs", str(merged), "Upstream in open source", min(1, merged / 20)),
        ("m-opened", "Pull requests", str(opened), "Opened outside my repos", min(1, opened / 30)),
        ("m-projects", "Projects shipped", str(len(auto) + len(MISSIONS) + 1), "AI agents, ML and tools", .5),  # +1: the sentiment analysis project has no repo
        ("m-orgs", "Orgs merged into", str(upstream), "Including kubescape", min(1, upstream / 5)),
    ]
    for theme, c in THEMES.items():
        out = ROOT / "assets" / theme
        out.mkdir(parents=True, exist_ok=True)
        files = {"hero": hero(c), "docking": docking(repos, c), "payload": payload(c), "footer": footer(c),
                 "t-missions": title("Missions", f"{len(missions)} launched", "missions", c),
                 "t-oss": title("Docking log", "Open source", "oss", c),
                 "t-stack": title("Payload", "Tech stack", "stack", c),
                 "t-comms": title("Comms", "Get in touch", "comms", c)}
        files |= {f: metric(l, v, s, fr, c, i) for i, (f, l, v, s, fr) in enumerate(metrics)}
        files |= {f"mission-{f}": mission(i + 1, t, l, d, st, lb, c) for i, (f, t, l, d, st, lb, _) in enumerate(missions)}
        files |= {f"comm-{f}": comm(l, s, c, i) for i, (f, l, s, _) in enumerate(COMMS)}
        for old in out.glob("mission-*.svg"): old.unlink()  # renamed or deleted repos
        for name, text in files.items():
            (out / f"{name}.svg").write_text(text, encoding="utf-8")

    parts = [pic("hero", "Aryan Gopinathan. I build AI agents you can trust with real actions: payments, code, crowds. Open my portfolio.", "100%", SITE)]
    parts += [pic(f, f"{l}: {v}. {s}.", "25%", PRS_URL if f != "m-projects" else SITE) for f, l, v, s, _ in metrics]
    parts.append(pic("t-missions", "Missions", "100%"))
    parts += [pic(f"mission-{f}", f"{t}: {l} {d} {lb}.", "100%", u) for f, t, l, d, _, lb, u in missions]
    parts.append(pic("t-oss", "Open source", "100%"))
    parts.append(pic("docking", "Open-source pull requests: " + ", ".join(f"{r} {repos.get(r, (0, 0))[1]} of {repos.get(r, (0, 0))[0]} merged" for r in OSS_ORDER) + ".", "100%", PRS_URL))
    parts.append(pic("t-stack", "Tech stack", "100%"))
    parts.append(pic("payload", "Tech stack: " + "; ".join(f"{k}: {v}" for k, v in STACK) + ".", "100%"))
    parts.append(pic("t-comms", "Contact", "100%"))
    parts += [pic(f"comm-{f}", f"{l}: {s}", "20%", u) for f, l, s, u in COMMS]
    parts.append(pic("footer", "Signing off.", "100%"))
    readme = ("<!-- Generated by scripts/build.py. Edit the content there, then run: python3 scripts/build.py -->\n"
              f'<p align="center">{"".join(parts)}</p>\n')
    (ROOT / "README.md").write_text(readme, encoding="utf-8")

if __name__ == "__main__":
    main()
