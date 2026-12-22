#!/usr/bin/env python3
"""Generuje statyczny index.html z wpisów Blogspota (feed Atom, z paginacją)."""
import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

FEED_BASE = "https://adamtrojnar.blogspot.com/feeds/posts/default"
PAGE_SIZE = 50
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "os": "http://a9.com/-/spec/opensearchrss/1.0/",
}
MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
          "lipca", "sierpnia", "września", "października", "listopada", "grudnia"]


def clean(content):
    content = re.sub(r"<(script|iframe)\b[^>]*>.*?</\1\s*>", "", content, flags=re.I | re.S)
    content = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", content, flags=re.I)
    return content


def fetch_page(start_index):
    url = f"{FEED_BASE}?alt=atom&max-results={PAGE_SIZE}&start-index={start_index}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return ET.fromstring(resp.read())


def parse_entry(entry):
    title = (entry.findtext("atom:title", "", NS) or "").strip() or "(bez tytułu)"
    link = ""
    for el in entry.findall("atom:link", NS):
        if el.get("rel") == "alternate":
            link = el.get("href", "")
            break
    published = entry.findtext("atom:published", "", NS) or ""
    content = entry.findtext("atom:content", "", NS) or ""
    entry_id = (entry.findtext("atom:id", "", NS) or "").strip()
    return {"id": entry_id, "title": title, "link": link,
            "published": published, "content": clean(content)}


def fetch_all_posts():
    posts = []
    seen = set()
    total = None
    start_index = 1
    while True:
        root = fetch_page(start_index)
        if total is None:
            total_text = root.findtext("os:totalResults", "", NS)
            try:
                total = int(total_text) if total_text else None
            except ValueError:
                total = None
        entries = root.findall("atom:entry", NS)
        if not entries:
            break
        for entry in entries:
            post = parse_entry(entry)
            key = post["id"] or post["link"] or (post["published"], post["title"], post["content"][:200])
            if key in seen:
                continue
            seen.add(key)
            posts.append(post)
        if total is not None and len(posts) >= total:
            break
        if len(entries) < PAGE_SIZE:
            break
        start_index += PAGE_SIZE
        if start_index > 10000:
            break
    return posts, total


def fmt_date(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return f"{d.day} {MONTHS[d.month - 1]} {d.year}"
    except ValueError:
        return iso[:10]


CSS = """
*{box-sizing:border-box}body{margin:0;font-family:Lato,Arial,Helvetica,sans-serif;background-color:#062f1d;background-image:linear-gradient(rgba(255,255,255,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.05) 1px,transparent 1px),linear-gradient(rgba(57,211,83,.16) 1px,transparent 1px),linear-gradient(90deg,rgba(57,211,83,.16) 1px,transparent 1px);background-size:14px 14px,14px 14px,70px 70px,70px 70px;color:#222}
.wrap{max-width:780px;margin:0 auto;padding:0 16px}
header{padding:52px 0 30px;color:#fff}header h1{margin:0;font-family:Geo,Arial,sans-serif;font-weight:400;font-size:46px;letter-spacing:.5px}header p{margin:8px 0 0;color:#cdeeda;font-size:17px}
article{background:#fff;border-radius:8px;padding:26px 30px;margin:0 0 26px;box-shadow:0 2px 10px rgba(0,0,0,.35)}
article h2{margin:0 0 6px;font-family:Lato,Arial,Helvetica,sans-serif;font-size:28px;line-height:1.2}article h2 a{color:#0b6b3a;text-decoration:none}article h2 a:hover{text-decoration:underline}
.date{color:#777;font-size:13px;margin:0 0 16px}.content{font-size:15.5px;line-height:1.65;overflow-wrap:break-word}.content img{max-width:100%;height:auto}.content a{color:#0b6b3a}.content pre{overflow-x:auto;background:#f4f4f4;padding:12px;border-radius:6px;font-size:13.5px}.content code{font-family:Consolas,monospace}.content table{border-collapse:collapse;max-width:100%}.content td,.content th{border:1px solid #ccc;padding:6px 10px}
.more{margin:18px 0 0}.more a{color:#0b6b3a;font-weight:bold;text-decoration:none}.more a:hover{text-decoration:underline}
footer{padding:6px 0 42px;color:#fff;font-size:14px}
"""

ABOUT = """<article style="padding:0;overflow:hidden;color:#222"><div style="height:180px;background:url(assets/tlo.jpg) center/cover no-repeat"></div><div style="padding:0 30px 26px"><img src="assets/avatar.jpg" alt="Avatar" style="width:112px;height:112px;border-radius:50%;border:4px solid #fff;object-fit:cover;margin-top:-56px;display:block"><h2 style="margin-top:12px">O mnie</h2><div class="content"><p>Senior Software Developer i architekt IT z ponad 15-letnim doświadczeniem (Java/Spring, Angular, mikroserwisy, chmura). Obecnie skupiam się na agentach AI i systemach opartych o LLM: buduję agentów, integracje z modelami, RAG, LangChain/LangGraph, MCP i prompt engineering — łącząc solidne podstawy inżynierii oprogramowania z podejściem „AI-first”. Ten blog to mój webowy notatnik z programowania, narzędzi i AI.</p><p><a href="https://www.linkedin.com/feed/">LinkedIn</a></p></div></div></article>"""


def main():
    try:
        posts, total = fetch_all_posts()
    except Exception as exc:
        print(f"Błąd pobierania feedu: {exc}", file=sys.stderr)
        return 1
    if not posts:
        print("Feed nie zawiera wpisów — nie nadpisuję index.html.", file=sys.stderr)
        return 1
    posts.sort(key=lambda p: p["published"], reverse=True)
    cards = []
    for p in posts:
        title = html.escape(p["title"])
        if p["link"]:
            heading = f'<a href="{html.escape(p["link"], quote=True)}">{title}</a>'
            more = f'<p class="more"><a href="{html.escape(p["link"], quote=True)}">Czytaj na Blogspocie</a></p>'
        else:
            heading = title
            more = ""
        cards.append(
            f"<article><h2>{heading}</h2>"
            f'<p class="date">{fmt_date(p["published"])}</p>'
            f'<div class="content">{p["content"]}</div>{more}</article>'
        )
    per_page = 5
    pages = (len(cards) + per_page - 1) // per_page
    def page_name(n):
        return "index.html" if n == 1 else f"strona-{n}.html"
    for old in Path(".").glob("strona-*.html"):
        try:
            if int(old.stem.split("-")[1]) > pages:
                old.unlink()
        except (IndexError, ValueError):
            pass
    for page_no in range(1, pages + 1):
        links = []
        if page_no > 1:
            links.append(f'<a href="{page_name(page_no - 1)}">Poprzednia</a>')
        for n in range(1, pages + 1):
            if n == page_no:
                links.append(f'<span class="current">{n}</span>')
            else:
                links.append(f'<a href="{page_name(n)}">{n}</a>')
        if page_no < pages:
            links.append(f'<a href="{page_name(page_no + 1)}">Następna</a>')
        nav = '<nav class="pagination">' + "".join(links) + "</nav>"
        page_cards = cards[(page_no - 1) * per_page:page_no * per_page]
        page = f"""<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Etroya.pl</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Geo&family=Lato:ital,wght@0,400;0,700;1,400&display=swap" rel="stylesheet">
<style>{CSS}.pagination{{display:flex;flex-wrap:wrap;gap:8px;justify-content:center;margin:24px 0}} .pagination a,.pagination span{{background:#fff;color:#0d5c2e;padding:8px 14px;border-radius:8px;text-decoration:none;font-weight:700}} .pagination span.current{{background:#0d5c2e;color:#fff}} </style>
</head>
<body>
<div class="wrap">
<header><h1>Etroya.pl</h1><p>web notatnik technologiczny</p></header>
<main>

{chr(10).join(page_cards)}{nav}
</main>
<footer><div style="text-align:left">{ABOUT}</div><p>© 2026</p></footer>
</div>
</body>
</html>
"""
        out = Path(__file__).resolve().parent.parent / page_name(page_no)
        out.write_text(page, encoding="utf-8")
    print(f"Zapisano {pages} stron ({len(posts)} wpisów, feed deklaruje: {total}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
