#!/usr/bin/env python3
"""Génère les images SVG du profil à partir des données GitHub (bibliothèque standard uniquement)."""
import base64, datetime as dt, json, os, sys, textwrap, urllib.request
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

LOGIN = os.environ.get("PROFILE_LOGIN", "rim-taouab")
OUT = Path(__file__).resolve().parent.parent / "assets"

# Outils ajoutés à la main (GitHub ne les détecte pas) : modifiez cette liste librement
EXTRA_SKILLS = ["SQL", "dbt", "Snowflake"]

INK, SOFT, CARD, LINE, DARK = "#f4f0ff", "#bdb5dc", "#221f3b", "#443d6b", "#17162a"
PINK, LAV, MINT, BUTTER = "#ffc2dd", "#d4c2ff", "#b5ecdc", "#ffe3a8"
SANS = "'Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

QUERY = """query($login:String!,$after:String){user(login:$login){
 name bio avatarUrl(size:280) followers{totalCount}
 repositories(first:100,after:$after,ownerAffiliations:OWNER,privacy:PUBLIC){
  totalCount pageInfo{hasNextPage endCursor} nodes{stargazerCount primaryLanguage{name}}}
 contributionsCollection{contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount weekday}}}}}}"""

def fetch():
    token = os.environ["GITHUB_TOKEN"]
    nodes, after = [], None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"login": LOGIN, "after": after}}).encode()
        req = urllib.request.Request("https://api.github.com/graphql", body,
                                     {"Authorization": "bearer " + token, "User-Agent": LOGIN})
        res = json.load(urllib.request.urlopen(req, timeout=30))
        if res.get("errors"):
            sys.exit("Erreur de l'API GitHub : %s" % res["errors"])
        u = res["data"]["user"]
        nodes += u["repositories"]["nodes"]
        page = u["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        after = page["endCursor"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    langs = Counter(n["primaryLanguage"]["name"] for n in nodes if n["primaryLanguage"])
    with urllib.request.urlopen(u["avatarUrl"], timeout=30) as r:
        avatar = "data:%s;base64,%s" % (r.headers.get_content_type(), base64.b64encode(r.read()).decode())
    return dict(name=u["name"] or LOGIN, bio=u["bio"] or "", avatar=avatar,
                followers=u["followers"]["totalCount"], repos=u["repositories"]["totalCount"],
                stars=sum(n["stargazerCount"] for n in nodes),
                languages=[l for l, _ in langs.most_common(4)], total=cal["totalContributions"],
                weeks=[[(d["weekday"], d["contributionCount"]) for d in w["contributionDays"]] for w in cal["weeks"]],
                updated=dt.date.today().isoformat())

def text(x, y, s, size=15, fill=INK, weight=400, font=SANS, extra=""):
    return '<text x="%s" y="%s" font-family="%s" font-size="%s" font-weight="%s" fill="%s" %s>%s</text>' % (
        x, y, font, size, weight, fill, extra, escape(str(s)))

def para(x, y, s, width, size=14, fill=INK, lh=22):
    return "".join(text(x, y + i * lh, l, size, fill) for i, l in enumerate(textwrap.wrap(s, width)))

def box(x, y, w, h, fill=CARD, stroke=LINE, r=20):
    return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s"/>' % (x, y, w, h, r, fill, stroke)

def save(name, w, h, body, label):
    (OUT / name).write_text('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="%s">%s</svg>\n'
                            % (w, h, w, h, escape(label, {'"': "&quot;"}), body), encoding="utf-8")

def section(name, title, h, inner, label=None):
    save(name, 900, h, box(1, 1, 898, h - 2, DARK) + text(30, 46, title, 26, LAV, 700) + inner, label or title)

def hero(d):
    b = ('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2d2650"/>'
         '<stop offset=".55" stop-color="#3a2a4e"/><stop offset="1" stop-color="#243a52"/></linearGradient>'
         '<clipPath id="c"><circle cx="102" cy="100" r="66"/></clipPath></defs>') + box(1, 1, 898, 268, "url(#g)")
    if d["avatar"]:
        b += '<image href="%s" x="36" y="34" width="132" height="132" clip-path="url(#c)" preserveAspectRatio="xMidYMid slice"/>' % d["avatar"]
    b += '<circle cx="102" cy="100" r="68" fill="none" stroke="%s" stroke-width="5"/>' % LAV
    b += text(200, 66, "@" + LOGIN, 15, SOFT, 400, MONO, 'letter-spacing="3"') + text(198, 126, d["name"], 56, INK, 700)
    b += para(200, 160, d["bio"], 72, 17)
    x, y = 36, 206
    skills = d["languages"] + [s for s in EXTRA_SKILLS if s not in d["languages"]]
    for i, lang in enumerate(skills):
        c = [PINK, LAV, MINT, BUTTER][i % 4]
        w = len(lang) * 8.5 + 36
        if x + w > 864:  # passe à la ligne
            x, y = 36, y + 42
        b += box(x, y, w, 34, c, c, 17) + text(x + w / 2, y + 22, lang, 14, CARD, 700, extra='text-anchor="middle"')
        x += w + 12
    h = y + 64
    b = b.replace('height="268"', 'height="%d"' % (h - 2), 1)
    save("hero.svg", 900, h, b, "%s : %s" % (d["name"], d["bio"]))

def city(d):
    counts = [c for w in d["weeks"] for _, c in w]
    active, busiest, n = sum(c > 0 for c in counts), max(counts, default=0), len(d["weeks"])
    tx, ty = 12, 5.6
    ox, oy = 158, 200
    def pt(c, r, z=0): return (ox + (c - r) * tx * 53 / n, oy + (c + r) * ty * 53 / n - z)
    def poly(p, fill, stroke):
        return '<polygon points="%s" fill="%s" stroke="%s" stroke-width=".8"/>' % (" ".join("%.1f,%.1f" % q for q in p), fill, stroke)
    val = {(i, wd): c for i, w in enumerate(d["weeks"]) for wd, c in w}
    cols = [(PINK, "#d995b5", "#b97b9b"), (LAV, "#a995da", "#8e7bbd"), (MINT, "#86c4b2", "#6ca796")]
    tiles = ""
    for c, r in sorted(val, key=lambda k: k[0] + k[1]):
        v = val[(c, r)]
        h = 6 + 57 * v / busiest if v else 3
        top = [pt(c, r, h), pt(c + 1, r, h), pt(c + 1, r + 1, h), pt(c, r + 1, h)]
        col = cols[(v + c) % 3] if v else ("#312d52", "#25223f", "#25223f")
        tiles += poly([top[3], top[2], pt(c + 1, r + 1), pt(c, r + 1)], col[1], col[1])
        tiles += poly([top[1], top[2], pt(c + 1, r + 1), pt(c + 1, r)], col[2], col[2])
        tiles += poly(top, col[0], col[0] if v else "#25223f")
    b = text(30, 82, "CONTRIBUTION CITY", 13, SOFT, 400, MONO, 'letter-spacing="3"')
    b += text(30, 136, d["total"], 52, INK, 700) + text(30, 162, "contributions in the last year", 15, SOFT)
    end = 'text-anchor="end"'
    b += text(870, 100, "%d active days" % active, 15, INK, extra=end) + text(870, 126, "Busiest day: %d" % busiest, 15, INK, extra=end)
    b += tiles + text(30, 556, "Every building is a day; taller means more contributions.", 13, SOFT)
    b += text(870, 556, "updated " + d["updated"], 12, SOFT, font=MONO, extra=end)
    section("city.svg", "The city I built this year", 580, b, "%d contributions in the last year, %d active days" % (d["total"], active))

def stats(d):
    items = [("Stars", d["stars"], PINK), ("Contributions", d["total"], LAV), ("Repos", d["repos"], MINT), ("Followers", d["followers"], BUTTER)]
    b = ""
    for i, (label, v, c) in enumerate(items):
        x = 30 + i * 213
        b += box(x, 70, 201, 104, c, c) + text(x + 20, 102, label, 14, CARD, 700) + text(x + 20, 152, v, 40, CARD, 700)
    section("stats.svg", "Population", 200, b, ", ".join("%s: %s" % (l, v) for l, v, _ in items))

def static():
    b = box(30, 68, 840, 132)
    b += para(54, 102, "I build data pipelines and machine learning projects, with a particular interest in finance.", 100, 15)
    for y, k, c, v in [(140, "Currently", MINT, "Data engineer in banking, with a focus on finance, AI and data."),
                       (172, "Areas I enjoy", PINK, "Finance & fraud detection · Statistics · Machine learning · Language processing")]:
        b += '<text x="54" y="%d" font-family="%s" font-size="15" fill="%s"><tspan font-weight="700" fill="%s">%s</tspan> · %s</text>' % (y, SANS, INK, c, k, escape(v))
    section("about.svg", "About me", 226, b, "About me: data engineer in banking, focused on finance, AI and data")
    save("projects-title.svg", 900, 72, box(1, 1, 898, 70, DARK) + text(30, 46, "Selected projects", 26, LAV, 700), "Selected projects")
    for slug, title, desc, stack, c in [
        ("cryptoclimate", "CryptoClimate", "Does Bitcoin care about the weather? From ingestion to dashboard.", "Python · PostgreSQL · Streamlit", PINK),
        ("airline", "Airline Pipeline", "Bronze, silver and gold layers with flight history tracking.", "Python · DuckDB · Dagster", LAV),
        ("fraud", "Fraud-Monitor", "Card fraud detection on synthetic data, with a cost-optimal threshold.", "Python · XGBoost · SHAP", MINT),
        ("alpha", "alpha-lab", "Rigorous backtests of momentum, composite and ML strategies.", "Python · Jupyter", BUTTER)]:
        save("project-%s.svg" % slug, 441, 164, box(1, 1, 439, 162) + text(24, 40, title, 20, c, 700) + para(24, 74, desc, 52)
             + text(24, 138, stack, 12, SOFT, font=MONO), "%s: %s" % (title, desc))
    def card(x, w, title, sub, meta, c, wrap):
        lines = textwrap.wrap(sub, wrap)
        return box(x, 68, w, 136) + para(x + 20, 98, title, wrap - 3, 15, c, 20) + para(x + 20, 146, sub, wrap, 13, INK, 19) + text(x + 20, 190, meta, 12, SOFT, font=MONO)
    b = "".join(card(30 + i * 284, 272, t, s, "2025", c, 32) for i, (t, s, c) in enumerate([
        ("Supervised Machine Learning", "Stanford", PINK), ("Advanced Learning Algorithms", "Stanford", LAV), ("Data Analysis with Copilot in Excel", "Microsoft", MINT)]))
    section("certificates.svg", "Certificates", 230, b, "Certificates: Stanford (2 in 2025), Microsoft (2025)")
    b = card(30, 414, "Polytech Lille", "Engineering degree · Computer Science, Statistics & AI", "2025 – 2027", MINT, 52)
    b += card(456, 414, "ENSA Kénitra", "State engineering degree · Software Engineering & Mobile Development", "2021 – 2026", BUTTER, 52)
    section("education.svg", "Education", 230, b, "Education: Polytech Lille 2025-2027, ENSA Kénitra 2021-2026")

if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 else fetch()
    OUT.mkdir(exist_ok=True)
    hero(data); city(data); stats(data); static()
