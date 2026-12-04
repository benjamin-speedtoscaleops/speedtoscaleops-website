#!/usr/bin/env python3
"""Build the Speed To Scale Ops blog from content/blog/*.md.

Run from the repo root:

    pip install markdown pyyaml pillow
    python3 tools/build_blog.py

It writes (and overwrites) these generated files. Don't edit them by hand,
edit the Markdown in content/blog/ and run this script again:

    blog/index.html               the blog home page
    blog/<slug>/index.html        one page per post
    blog/feed.xml                 RSS feed
    img/og/*.png                  social share images (1200x630)
    sitemap.xml                   for Google and Bing
    llms.txt, llms-full.txt       for AI assistants and answer engines
    index.html                    only the part between the BLOG markers

Post format: see README.md, "Adding a blog post".
"""

import datetime as dt
import html
import json
import re
import sys
from email.utils import format_datetime
from pathlib import Path

import markdown
import yaml
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content" / "blog"
BLOG = ROOT / "blog"
OG_DIR = ROOT / "img" / "og"
FONTS = Path(__file__).resolve().parent / "fonts"

SITE = "https://speedtoscaleops.com"
BRAND = "Speed To Scale Ops"
BOOKING = "https://calendar.app.google/YjVYmjU3zbw4j65b9"
EMAIL = "admin@speedtoscaleops.com"

AUTHORS = {
    "Oigoga Aba": {
        "role": "Operations & process",
        "img": "/img/goga.jpg",
        "bio": "One of the three operators behind Speed To Scale Ops. Top Rated Plus on "
               "Upwork, with 100% job success across 3,900+ hours. Turns messy workflows "
               "into documented processes teams actually follow.",
        "url": "https://www.upwork.com/freelancers/~01babe7e281f7982b6",
    },
}
DEFAULT_AUTHOR = "Oigoga Aba"
DISCLOSURE = ("Edited by the Speed To Scale Ops team with help from AI tools. "
              "Every statistic was checked against the sources listed above.")

CATEGORIES = [
    ("Lead conversion", "lead-conversion",
     "What happens between a new enquiry and a booked call: response time, follow-up, "
     "no-shows and the old leads sitting in your CRM."),
    ("AI support", "ai-support",
     "How to add AI to customer support without annoying the customers you worked hard to win."),
    ("CRM", "crm",
     "When your CRM stops fitting the business, and what to do about it."),
]

BOLT = ('<svg class="bolt" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M14 2 6.5 13h4.5L9 22l8.5-11H13l1-9z"/></svg>')

esc = html.escape


# ---------------------------------------------------------------- loading

def load_posts():
    posts = []
    for path in sorted(CONTENT.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
        if not m:
            sys.exit(f"{path.name}: missing front matter")
        meta = yaml.safe_load(m.group(1))
        meta["body_md"] = m.group(2).strip() + "\n"
        meta.setdefault("author", DEFAULT_AUTHOR)
        meta.setdefault("updated", meta["date"])
        meta.setdefault("order", 99)
        meta.setdefault("related", [])
        meta.setdefault("sources", [])
        for key in ("title", "description", "slug", "date", "category", "summary"):
            if key not in meta:
                sys.exit(f"{path.name}: missing '{key}'")
        if meta["slug"] != path.stem:
            sys.exit(f"{path.name}: slug must match the file name")
        if meta["category"] not in [c[0] for c in CATEGORIES]:
            sys.exit(f"{path.name}: unknown category '{meta['category']}'")
        if meta.get("draft"):
            continue
        meta["url"] = f"{SITE}/blog/{meta['slug']}/"
        meta["path"] = f"/blog/{meta['slug']}/"
        words = len(re.findall(r"\w+", meta["body_md"]))
        meta["words"] = words
        meta["minutes"] = max(1, round(words / 230))
        posts.append(meta)
    posts.sort(key=lambda p: (-p["date"].toordinal(), p["order"]))
    return posts


def check_links(posts):
    slugs = {p["slug"] for p in posts}
    problems = []
    for p in posts:
        for r in p["related"]:
            if r not in slugs:
                problems.append(f"{p['slug']}: related post '{r}' not found")
        for link in re.findall(r"\]\((/blog/[^)]+)\)", p["body_md"]):
            target = link.strip("/").split("/")
            if len(target) >= 2 and target[1] not in slugs:
                problems.append(f"{p['slug']}: link to missing post {link}")
        if "figure" in p and not (ROOT / p["figure"].lstrip("/")).exists():
            problems.append(f"{p['slug']}: figure {p['figure']} not found")
        if p.get("figure") and "[[figure]]" not in p["body_md"]:
            problems.append(f"{p['slug']}: has a figure but no [[figure]] line")
        if len(p["description"]) > 160:
            problems.append(f"{p['slug']}: description is {len(p['description'])} chars (keep it under 160)")
    if problems:
        sys.exit("Problems found:\n  " + "\n  ".join(problems))


# ---------------------------------------------------------------- helpers

def nice_date(d):
    return f"{d.day} {d.strftime('%B %Y')}"


def css_version():
    m = re.search(r"style\.css\?v=(\d+)", (ROOT / "index.html").read_text(encoding="utf-8"))
    return m.group(1) if m else "1"


def jsonld(data):
    text = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{text}\n</script>'


def page_title(t):
    full = f"{t} | {BRAND}"
    return full if len(full) <= 70 else t


def head(title, description, canonical, og_image, og_alt, og_type="website", extra="", ld=None):
    v = css_version()
    lines = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '  <meta charset="utf-8">',
        '  <meta name="viewport" content="width=device-width, initial-scale=1">',
        f"  <title>{esc(title)}</title>",
        f'  <meta name="description" content="{esc(description)}">',
        f'  <link rel="canonical" href="{canonical}">',
        '  <meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">',
        f'  <meta property="og:site_name" content="{BRAND}">',
        f'  <meta property="og:type" content="{og_type}">',
        f'  <meta property="og:title" content="{esc(title)}">',
        f'  <meta property="og:description" content="{esc(description)}">',
        f'  <meta property="og:url" content="{canonical}">',
        f'  <meta property="og:image" content="{og_image}">',
        '  <meta property="og:image:width" content="1200">',
        '  <meta property="og:image:height" content="630">',
        f'  <meta property="og:image:alt" content="{esc(og_alt)}">',
        '  <meta name="twitter:card" content="summary_large_image">',
        f'  <meta name="twitter:title" content="{esc(title)}">',
        f'  <meta name="twitter:description" content="{esc(description)}">',
        f'  <meta name="twitter:image" content="{og_image}">',
    ]
    if extra:
        lines.append(extra)
    lines += [
        '  <link rel="icon" href="/favicon.svg" type="image/svg+xml">',
        f'  <link rel="alternate" type="application/rss+xml" title="{BRAND} blog" href="/blog/feed.xml">',
        '  <link rel="preconnect" href="https://fonts.googleapis.com">',
        '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '  <link href="https://fonts.googleapis.com/css2?family=Anton&family=IBM+Plex+Mono:wght@400;500&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">',
        f'  <link rel="stylesheet" href="/css/style.css?v={v}">',
    ]
    for block in ld or []:
        lines.append("  " + jsonld(block).replace("\n", "\n  "))
    lines += ["</head>", "<body>", ""]
    return "\n".join(lines)


def nav(current_blog=False):
    cur = ' aria-current="page"' if current_blog else ""
    return f"""<header class="nav">
  <a class="wordmark" href="/">{BOLT}Speed to Scale Ops</a>
  <nav class="nav-links">
    <a href="/#services">What we build</a>
    <a href="/#cases">Case studies</a>
    <a href="/blog/"{cur}>Blog</a>
    <a href="/#team">The operators</a>
  </nav>
  <a class="pill pill-small" href="{BOOKING}" target="_blank" rel="noopener">
    <span class="pill-main">Hop on a 5-min call</span><span class="pill-arrow">&rarr;</span>
  </a>
</header>
"""


def footer():
    return f"""<footer class="footer">
  <span class="foot-mark">{BOLT}Speed to Scale Ops</span>
  <nav class="foot-links">
    <a href="/blog/">Blog</a>
    <a href="/terms.html">Terms</a>
    <a href="/privacy.html">Privacy</a>
    <a href="mailto:{EMAIL}">Contact</a>
  </nav>
  <p>&copy; {dt.date.today().year} Speed To Scale Ops. Operations, not marketing.</p>
</footer>

</body>
</html>
"""


def card(p, heading="h3"):
    return f"""      <article class="post-card">
        <a href="{p['path']}">
          <span class="chip chip-plain">{esc(p['category'])}</span>
          <{heading}>{esc(p['title'])}</{heading}>
          <p>{esc(p['description'])}</p>
          <span class="card-meta">{p['minutes']} min read &rarr;</span>
        </a>
      </article>"""


def org_ld():
    return {
        "@type": "Organization",
        "@id": f"{SITE}/#organization",
        "name": BRAND,
        "url": f"{SITE}/",
        "logo": {"@type": "ImageObject", "url": f"{SITE}/brand/logo.png", "width": 1024, "height": 1024},
        "email": EMAIL,
    }


def author_ld(name):
    a = AUTHORS.get(name, {})
    data = {"@type": "Person", "name": name, "url": f"{SITE}/#team"}
    if a:
        data["jobTitle"] = a["role"]
        data["image"] = SITE + a["img"]
        data["sameAs"] = [a["url"]]
        data["worksFor"] = {"@id": f"{SITE}/#organization"}
    return data


# ---------------------------------------------------------------- post pages

def render_body(p):
    md = markdown.Markdown(extensions=["tables", "toc", "sane_lists"],
                           extension_configs={"toc": {"permalink": False}})
    body = md.convert(p["body_md"])
    toc = [(t["id"], t["name"]) for t in md.toc_tokens if t["level"] == 2]

    cta = f"""<aside class="post-cta">
  <p class="chip chip-dark">5-minute call</p>
  <p class="post-cta-title">{esc(p.get('cta_title', 'Want a second pair of eyes?'))}</p>
  <p>{esc(p.get('cta_text', 'Hop on a quick 5-minute call and we will tell you honestly what we would fix first.'))}</p>
  <a class="pill" href="{BOOKING}" target="_blank" rel="noopener">
    <span class="pill-main">Hop on a quick 5-min call</span><span class="pill-arrow">&rarr;</span>
  </a>
</aside>"""
    body = body.replace("<p>[[cta]]</p>", cta)

    if p.get("figure"):
        w, h = Image.open(ROOT / p["figure"].lstrip("/")).size
        fig = f"""<figure class="post-figure">
  <img src="{p['figure']}" alt="{esc(p.get('figure_alt', ''))}" width="{w}" height="{h}" loading="lazy" decoding="async">
  <figcaption>{esc(p.get('figure_caption', ''))}</figcaption>
</figure>"""
        body = body.replace("<p>[[figure]]</p>", fig)

    body = body.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    body = re.sub(r'<a href="(https?://[^"]+)">', r'<a href="\1" target="_blank" rel="noopener">', body)
    if "[[" in body:
        sys.exit(f"{p['slug']}: unknown [[placeholder]] left in the body")
    return body, toc


def build_post(p, by_slug):
    body, toc = render_body(p)
    author = AUTHORS.get(p["author"], {})
    og = f"{SITE}/img/og/{p['slug']}.png"
    crumb = p["title"].split(":")[0]

    ld_post = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "@id": p["url"] + "#article",
        "headline": p["title"],
        "description": p["description"],
        "image": [og],
        "datePublished": p["date"].isoformat(),
        "dateModified": p["updated"].isoformat(),
        "author": author_ld(p["author"]),
        "publisher": org_ld(),
        "mainEntityOfPage": {"@type": "WebPage", "@id": p["url"]},
        "url": p["url"],
        "articleSection": p["category"],
        "keywords": ", ".join(p.get("keywords", [])),
        "inLanguage": "en",
        "wordCount": p["words"],
        "abstract": " ".join(p["summary"]),
        "citation": [s["url"] for s in p["sources"]],
        "isPartOf": {"@type": "Blog", "@id": f"{SITE}/blog/#blog", "name": f"{BRAND} blog"},
    }
    ld_crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{SITE}/blog/"},
            {"@type": "ListItem", "position": 3, "name": crumb, "item": p["url"]},
        ],
    }
    extra = "\n".join([
        f'  <meta name="author" content="{esc(p["author"])}">',
        f'  <meta property="article:published_time" content="{p["date"].isoformat()}">',
        f'  <meta property="article:modified_time" content="{p["updated"].isoformat()}">',
        f'  <meta property="article:section" content="{esc(p["category"])}">',
    ] + [f'  <meta property="article:tag" content="{esc(k)}">' for k in p.get("keywords", [])[:6]])

    out = [head(page_title(p.get("seo_title", p["title"])), p["description"], p["url"], og,
                p["title"], og_type="article", extra=extra, ld=[ld_post, ld_crumbs])]
    out.append(nav())
    summary = "\n".join(f"      <li>{esc(s)}</li>" for s in p["summary"])
    toc_html = "\n".join(f'      <li><a href="#{i}">{esc(n)}</a></li>' for i, n in toc)
    updated = ""
    if p["updated"] != p["date"]:
        updated = f' · Updated <time datetime="{p["updated"].isoformat()}">{nice_date(p["updated"])}</time>'
    sources = "\n".join(
        f'      <li><a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["name"])}</a></li>'
        for s in p["sources"])

    out.append(f"""<main>
<article class="post">
  <nav class="crumbs" aria-label="Breadcrumb">
    <a href="/">Home</a> <span aria-hidden="true">/</span> <a href="/blog/">Blog</a> <span aria-hidden="true">/</span> <span aria-current="page">{esc(crumb)}</span>
  </nav>

  <header class="post-head">
    <p class="chip">{esc(p['category'])}</p>
    <h1>{esc(p['title'])}</h1>
    <p class="post-meta">By <a href="#author">{esc(p['author'])}</a> · <time datetime="{p['date'].isoformat()}">{nice_date(p['date'])}</time>{updated} · {p['minutes']} min read</p>
  </header>

  <aside class="tldr" aria-label="The short answer">
    <p class="tldr-label">The short answer</p>
    <ul>
{summary}
    </ul>
  </aside>

  <nav class="toc" aria-label="In this guide">
    <p class="toc-label">In this guide</p>
    <ol>
{toc_html}
    </ol>
  </nav>

  <div class="prose">
{body}
  </div>
""")
    if sources:
        out.append(f"""  <div class="sources">
    <h2 id="sources">Sources</h2>
    <ol>
{sources}
    </ol>
  </div>
""")
    if author:
        out.append(f"""  <aside class="author-box" id="author" aria-label="About the author">
    <img src="{author['img']}" alt="{esc(p['author'])}" width="84" height="84" loading="lazy">
    <div>
      <p class="author-name">{esc(p['author'])}</p>
      <p class="role">{esc(author['role'])}</p>
      <p>{esc(author['bio'])}</p>
      <p class="author-note">{esc(DISCLOSURE)}</p>
    </div>
  </aside>
""")
    out.append("</article>\n")

    related = [by_slug[s] for s in p["related"] if s in by_slug]
    if related:
        out.append('<section class="related" aria-labelledby="related-h">\n'
                   '  <h2 id="related-h">Keep reading</h2>\n  <div class="post-grid">\n'
                   + "\n".join(card(r) for r in related) + "\n  </div>\n</section>\n")
    out.append("</main>\n\n")
    out.append(footer())

    dest = BLOG / p["slug"] / "index.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(out), encoding="utf-8")


# ---------------------------------------------------------------- blog index

INDEX_TITLE = "Speed to Lead, Follow-Up and CRM Guides"
INDEX_DESC = ("Plain guides to answering leads faster, cutting no-shows, following up "
              "without nagging, and fixing a CRM that no longer fits. Every figure is sourced.")


def build_index(posts):
    url = f"{SITE}/blog/"
    og = f"{SITE}/img/og/blog.png"
    ld_page = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": url,
        "url": url,
        "name": f"{BRAND} blog",
        "description": INDEX_DESC,
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": f"{SITE}/#website"},
        "mainEntity": {
            "@type": "Blog",
            "@id": f"{SITE}/blog/#blog",
            "name": f"{BRAND} blog",
            "publisher": org_ld(),
            "blogPost": [{
                "@type": "BlogPosting",
                "headline": p["title"],
                "url": p["url"],
                "datePublished": p["date"].isoformat(),
                "author": {"@type": "Person", "name": p["author"]},
            } for p in posts],
        },
    }
    ld_crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": url},
        ],
    }
    out = [head(page_title(INDEX_TITLE), INDEX_DESC, url, og, "Speed To Scale Ops blog",
                ld=[ld_page, ld_crumbs])]
    out.append(nav(current_blog=True))
    out.append(f"""<main>
  <section class="blog-hero">
    <nav class="crumbs" aria-label="Breadcrumb">
      <a href="/">Home</a> <span aria-hidden="true">/</span> <span aria-current="page">Blog</span>
    </nav>
    <p class="chip">The blog</p>
    <h1>Plain guides to <span class="hl">faster leads</span>, fewer no-shows and cleaner CRMs</h1>
    <p class="lede">Written by the operators who build these systems for a living. Short answers first, every figure linked to its source, and no fluff.</p>
  </section>
""")
    for name, anchor, intro in CATEGORIES:
        group = sorted([p for p in posts if p["category"] == name], key=lambda p: p["order"])
        if not group:
            continue
        out.append(f"""  <section class="blog-group" id="{anchor}" aria-labelledby="{anchor}-h">
    <h2 id="{anchor}-h">{esc(name)}</h2>
    <p class="group-lede">{esc(intro)}</p>
    <div class="post-grid">
{chr(10).join(card(p) for p in group)}
    </div>
  </section>
""")
    out.append(f"""  <section class="cta">
    <h2>Want us to look at <span class="hl">your</span> pipeline?</h2>
    <p>One call. We map your lead flow, put numbers on the leak, and tell you exactly what we'd build. No charge, no obligation.</p>
    <a class="pill pill-big" href="{BOOKING}" target="_blank" rel="noopener">
      <span class="pill-main"><strong>Hop on a quick 5-min call</strong><small>no charge, no obligation</small></span>
      <span class="pill-arrow">&rarr;</span>
    </a>
  </section>
</main>

""")
    out.append(footer())
    BLOG.mkdir(exist_ok=True)
    (BLOG / "index.html").write_text("\n".join(out), encoding="utf-8")


# ---------------------------------------------------------------- home page teaser

def update_home(posts):
    path = ROOT / "index.html"
    text = path.read_text(encoding="utf-8")
    featured = sorted([p for p in posts if p.get("featured")], key=lambda p: p["order"])[:3]
    if len(featured) < 3:
        featured += [p for p in posts if p not in featured][: 3 - len(featured)]
    block = f"""<!-- BLOG:START (generated by tools/build_blog.py; edit content/blog instead) -->
  <section id="blog" class="home-blog">
    <h2>From the blog</h2>
    <p class="group-lede">Plain guides to the problems we fix every week. Every figure links to its source.</p>
    <div class="post-grid">
{chr(10).join(card(p) for p in featured)}
    </div>
    <p class="home-blog-more"><a href="/blog/">All guides &rarr;</a></p>
  </section>
  <!-- BLOG:END -->"""
    new, n = re.subn(r"<!-- BLOG:START.*?<!-- BLOG:END -->", block, text, flags=re.S)
    if n != 1:
        sys.exit("index.html: BLOG:START / BLOG:END markers not found")
    path.write_text(new, encoding="utf-8")


# ---------------------------------------------------------------- feeds and files for crawlers

def build_feed(posts):
    items = []
    for p in posts:
        when = dt.datetime.combine(p["date"], dt.time(9, 0), tzinfo=dt.timezone.utc)
        items.append(f"""    <item>
      <title>{esc(p['title'])}</title>
      <link>{p['url']}</link>
      <guid isPermaLink="true">{p['url']}</guid>
      <pubDate>{format_datetime(when)}</pubDate>
      <dc:creator>{esc(p['author'])}</dc:creator>
      <category>{esc(p['category'])}</category>
      <description>{esc(p['description'])}</description>
    </item>""")
    latest = max(p["updated"] for p in posts)
    built = format_datetime(dt.datetime.combine(latest, dt.time(9, 0), tzinfo=dt.timezone.utc))
    feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/">
  <channel>
    <title>{BRAND} blog</title>
    <link>{SITE}/blog/</link>
    <atom:link href="{SITE}/blog/feed.xml" rel="self" type="application/rss+xml"/>
    <description>{esc(INDEX_DESC)}</description>
    <language>en</language>
    <lastBuildDate>{built}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""
    (BLOG / "feed.xml").write_text(feed, encoding="utf-8")


def build_sitemap(posts):
    latest = max(p["updated"] for p in posts).isoformat()
    urls = [(f"{SITE}/", latest), (f"{SITE}/blog/", latest)]
    urls += [(p["url"], p["updated"].isoformat()) for p in posts]
    body = "\n".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>" for u, d in urls)
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n</urlset>\n", encoding="utf-8")


LLMS_INTRO = f"""# {BRAND}

> {BRAND} is an operations agency. We build the systems that fire the moment a lead arrives: instant reply, qualification, booking, show-up and close. We don't run ads and we don't generate leads. We fix everything that happens after the lead lands in the CRM.

- Who it's for: businesses (B2B or B2C) that already get leads every month and lose too many of them between the form and the sale, through slow follow-up, no-shows or a messy CRM.
- Main offer, The 5-Minute Pipeline: every new lead hears from you in under a minute, and your team is on the phone with them in under five. Covers speed to lead, qualification and routing, booking and show-up, and pre-call briefs. Add-ons: automated follow-ups, pipeline hygiene, old-lead reactivation, close-friction removal.
- Support + Knowledge Base: a company knowledge base wired into support intake, so the team stops answering the same question twice. Usually added once the lead pipeline is running.
- Custom CRM Build: a CRM built around a company's actual sales process, for when off-the-shelf no longer fits.
- Team: Excellence Dumbiri (fulfilment lead, CRM and GoHighLevel), Akande Benjamin (sales and systems), Oigoga Aba (operations and process).
- Contact: book a 5-minute call at {BOOKING} or email {EMAIL}. Prices are discussed on a call, not published.
"""


def strip_placeholders(md_text):
    return re.sub(r"^\[\[(cta|figure)\]\]\n", "", md_text, flags=re.M).replace("\n\n\n", "\n\n")


def build_llms(posts):
    lines = [LLMS_INTRO, "## Pages", "",
             f"- [Home]({SITE}/): what we build, how it works, case-study videos and the team",
             f"- [Blog]({SITE}/blog/): all guides, grouped by topic", ""]
    for name, _, intro in CATEGORIES:
        group = sorted([p for p in posts if p["category"] == name], key=lambda p: p["order"])
        if not group:
            continue
        lines += [f"## Guides: {name}", ""]
        lines += [f"- [{p['title']}]({p['url']}): {p['description']}" for p in group]
        lines.append("")
    lines += ["## Optional", "",
              f"- [Full text of every guide]({SITE}/llms-full.txt): all blog posts in one Markdown file",
              f"- [RSS feed]({SITE}/blog/feed.xml)", ""]
    (ROOT / "llms.txt").write_text("\n".join(lines), encoding="utf-8")

    full = [LLMS_INTRO, "This file contains the full text of every guide on the blog, "
            f"in Markdown. The canonical version of each guide is the web page linked under its title.", ""]
    for p in sorted(posts, key=lambda p: p["order"]):
        full += ["---", "", f"# {p['title']}", "",
                 f"URL: {p['url']}  ",
                 f"Author: {p['author']}, {BRAND}  ",
                 f"Published: {p['date'].isoformat()}  ",
                 f"Updated: {p['updated'].isoformat()}", "",
                 "**The short answer:**", ""]
        full += [f"- {s}" for s in p["summary"]]
        full += ["", strip_placeholders(p["body_md"]).strip(), ""]
        if p["sources"]:
            full += ["**Sources:**", ""]
            full += [f"- [{s['name']}]({s['url']})" for s in p["sources"]]
            full.append("")
    (ROOT / "llms-full.txt").write_text("\n".join(full), encoding="utf-8")


# ---------------------------------------------------------------- social images

PAPER, CARD, INK, DIM = "#f5f0e2", "#fffdf6", "#161513", "#5c584e"
GREEN, TINT, BLUE = "#58e07a", "#d9f4e0", "#2b4bc0"


def _font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def _wrap(draw, text, font, width):
    words, lines, line = text.split(), [], ""
    for w in words:
        test = (line + " " + w).strip()
        if draw.textlength(test, font=font) <= width:
            line = test
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def og_image(title, label, dest):
    W, H = 1200, 630
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 34):
        d.line([(x, 0), (x, H)], fill="#e9e4d6", width=1)
    for y in range(0, H, 34):
        d.line([(0, y), (W, y)], fill="#e9e4d6", width=1)

    x0, y0, x1, y1 = 56, 52, W - 66, H - 62
    d.rectangle([x0 + 12, y0 + 12, x1 + 12, y1 + 12], fill=BLUE)
    d.rectangle([x0, y0, x1, y1], fill=CARD, outline=INK, width=3)

    # wordmark with bolt
    bx, by, s = x0 + 44, y0 + 36, 2.3
    bolt = [(14, 2), (6.5, 13), (11, 13), (9, 22), (17.5, 11), (13, 11), (14, 2)]
    d.polygon([(bx + px * s, by + py * s) for px, py in bolt], fill=GREEN, outline=INK, width=2)
    d.text((bx + 58, by + 6), "SPEED TO SCALE OPS", font=_font("Anton-Regular.ttf", 34), fill=INK)

    # label chip
    mono = _font("IBMPlexMono-Medium.ttf", 21)
    chip = label.upper()
    tw = d.textlength(chip, font=mono)
    cx, cy = x0 + 48, by + 74
    d.rectangle([cx, cy, cx + tw + 32, cy + 40], fill=TINT, outline=INK, width=2)
    d.text((cx + 16, cy + 7), chip, font=mono, fill=INK)

    # title: largest size that fits the space between the chip and the footer line
    area_w = x1 - x0 - 96
    ty = cy + 72
    bottom_limit = y1 - 86
    for size in range(84, 36, -2):
        f = _font("Anton-Regular.ttf", size)
        lines = _wrap(d, title.upper(), f, area_w)
        lh = int(size * 1.14)
        last_box = d.textbbox((x0 + 48, ty + (len(lines) - 1) * lh), lines[-1], font=f)
        if len(lines) <= 3 and last_box[3] + 22 <= bottom_limit:
            break
    for i, line in enumerate(lines):
        d.text((x0 + 48, ty + i * lh), line, font=f, fill=INK)
    # green bar under the title
    d.rectangle([x0 + 48, last_box[3] + 12, x0 + 48 + min(last_box[2] - last_box[0], 300), last_box[3] + 22], fill=GREEN)

    d.text((x0 + 48, y1 - 52), "speedtoscaleops.com", font=_font("IBMPlexMono-Medium.ttf", 22), fill=DIM)
    OG_DIR.mkdir(parents=True, exist_ok=True)
    im.save(dest, optimize=True)


# ---------------------------------------------------------------- main

def main():
    posts = load_posts()
    if not posts:
        sys.exit("No posts found in content/blog")
    check_links(posts)
    by_slug = {p["slug"]: p for p in posts}

    for p in posts:
        build_post(p, by_slug)
        og_image(p["title"], p["category"], OG_DIR / f"{p['slug']}.png")
    og_image("Speed to lead, follow-up and CRM guides", "The blog", OG_DIR / "blog.png")
    og_image("You already get leads. We make sure they turn into revenue.", "Operations, not marketing",
             OG_DIR / "home.png")

    build_index(posts)
    update_home(posts)
    build_feed(posts)
    build_sitemap(posts)
    build_llms(posts)
    print(f"Built {len(posts)} posts: " + ", ".join(p["slug"] for p in posts))


if __name__ == "__main__":
    main()
