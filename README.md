# Speed To Scale Ops — website

Marketing site for **Speed To Scale Ops** (speedtoscaleops.com): a static site in plain HTML + CSS. The home page is hand-written. The blog is generated from Markdown by one small script.

- `index.html` — the home page (the "From the blog" section between the `BLOG` markers is generated)
- `privacy.html`, `terms.html` — legal pages (noindex)
- `css/style.css` — all styles (the blog styles are at the bottom)
- `content/blog/*.md` — **blog posts: edit these**
- `tools/build_blog.py` — turns the posts into pages
- `blog/` — generated blog pages, images and RSS feed (don't edit by hand)
- `img/og/` — generated social share images
- `sitemap.xml`, `robots.txt`, `llms.txt`, `llms-full.txt` — for Google, Bing and AI assistants (the sitemap and llms files are generated)
- `.nojekyll` — tells GitHub Pages to serve the files as they are

## Local preview

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000 and http://localhost:8000/blog/.

## Adding a blog post

1. Copy an existing file in `content/blog/` and rename it. The file name is the web address: `content/blog/my-post.md` becomes `speedtoscaleops.com/blog/my-post/`. Use lowercase words and hyphens.
2. Fill in the front matter at the top:

   | Field | What it's for |
   | --- | --- |
   | `title` | The headline on the page |
   | `seo_title` | The title Google shows (optional, under 60 characters) |
   | `description` | The line under the title in Google results. 140 to 160 characters, includes the keyword |
   | `slug` | Same as the file name, without `.md` |
   | `date` | Publish date, `YYYY-MM-DD`. Add `updated:` when you change a post later |
   | `category` | `Lead conversion`, `AI support` or `CRM` |
   | `order` | Position inside its category on the blog page |
   | `featured` | `true` to show it on the home page (three posts at most) |
   | `keyword`, `keywords` | The main search phrase, plus related ones |
   | `summary` | Three bullet points for "The short answer" box. Write them as full, quotable answers: Google and AI assistants often lift these |
   | `figure`, `figure_alt`, `figure_caption` | Optional image (put the file in `blog/img/`) |
   | `cta_title`, `cta_text` | The dark "5-minute call" box |
   | `related` | Slugs of 2 or 3 posts to show under "Keep reading" |
   | `sources` | Every source the post cites, with `name` and `url` |
   | `draft` | `true` to keep a post off the site |

3. Write the post in Markdown under the front matter. Put `[[cta]]` on its own line where the call box should go (about halfway down), and `[[figure]]` where the image goes.
4. Build and check it:

   ```bash
   pip install markdown pyyaml pillow   # first time only
   python3 tools/build_blog.py
   python3 -m http.server 8000
   ```

   The script stops with a clear message if a related post, link or image is missing, or a description is too long.
5. Commit the Markdown **and** the generated files, then open a pull request.

### Blog rules

- Open with a two-sentence answer to the question in the title. Use question-style H2 headings where they fit.
- Every number needs a source link to the original study or report, and the year it was published.
- Never name or link a competing agency or vendor. Link the research itself instead.
- Offer names and claims must match `SOURCE-OF-TRUTH.md` in the brain repo. No prices. The 21× figure means "reach and qualify", never "convert".
- Calls to action go to the booking link (a 5-minute call).

## Deploying

GitHub Pages serves the site as-is, with the custom domain in `CNAME` (DNS at Namecheap). After a new post goes live, submit `https://speedtoscaleops.com/sitemap.xml` in Google Search Console and Bing Webmaster Tools if it isn't there already.

Copy decisions trace back to [`SOURCE-OF-TRUTH.md`](https://github.com/benjamin-speedtoscaleops/SpeedToScaleOps-Brain) in the brain repo: no prices published, no lead-gen/marketing claims, contact via admin@speedtoscaleops.com.
