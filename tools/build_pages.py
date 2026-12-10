#!/usr/bin/env python3
"""Build one static page per project: /<slug>/index.html, plus sitemap.xml.

Each page is a copy of index.html with its own title, description and share image,
so donquiles.eu/<slug>/ opens the site straight on that project and link previews
show the project. Run from the repo root after every change to index.html:

    python3 tools/build_pages.py

Needs Playwright + Chrome (reads the project list from the page itself).
"""
import html, json, os, re, shutil, subprocess, sys, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://donquiles.eu'
os.chdir(ROOT)

srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8799'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        d = b.new_page()
        d.goto('http://127.0.0.1:8799/index.html')
        d.wait_for_timeout(800)
        data = d.evaluate("""P.map(p=>({t:p.t,slug:slugOf(p),c:p.c,cov:p.cov,short:(EX[p.t]||{}).short||p.l||''}))""")
        b.close()
finally:
    srv.terminate()

src = open('index.html', encoding='utf-8').read()
old = set(json.load(open('tools/pages.json'))) if os.path.exists('tools/pages.json') else set()

def meta(s, prop, val, attr='property'):
    pat = re.compile(r'(<meta %s="%s" content=")[^"]*(")' % (attr, re.escape(prop)))
    assert pat.search(s), prop
    return pat.sub(lambda m: m.group(1) + val + m.group(2), s, count=1)

slugs = []
for x in data:
    slug = x['slug']; slugs.append(slug)
    title = html.escape(f"{x['t']} — Donquiles")
    desc = html.escape(re.sub(r'\s+', ' ', x['short']).strip()[:300] or f"{x['t']} by Álvaro Donquiles.")
    img = f"{SITE}/media/{x['cov']}"
    url = f"{SITE}/{slug}/"
    s = src.replace('<title>Donquiles</title>', f'<title>{title}</title>\n<link rel="canonical" href="{url}">', 1)
    s = meta(s, 'description', desc, 'name')
    for k, v in [('og:url', url), ('og:title', title), ('og:description', desc), ('og:image', img)]:
        s = meta(s, k, v)
    s = re.sub(r'<meta property="og:image:(width|height)" content="[^"]*">', '', s)
    s = meta(s, 'twitter:title', title, 'name')
    s = meta(s, 'twitter:description', desc, 'name')
    s = re.sub(r'(<meta name="twitter:image" content=")[^"]*(")', lambda m: m.group(1) + img + m.group(2), s)
    os.makedirs(slug, exist_ok=True)
    open(f'{slug}/index.html', 'w', encoding='utf-8').write(s)

for gone in old - set(slugs):
    if os.path.isdir(gone) and os.path.exists(f'{gone}/index.html'):
        shutil.rmtree(gone)
json.dump(slugs, open('tools/pages.json', 'w'), indent=1)

today = time.strftime('%Y-%m-%d')
urls = [SITE + '/'] + [f'{SITE}/{s}/' for s in slugs]
open('sitemap.xml', 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + ''.join(f'  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n' for u in urls) + '</urlset>\n')
open('robots.txt', 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
print(f'{len(slugs)} project pages + sitemap.xml + robots.txt')
