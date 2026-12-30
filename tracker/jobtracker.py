#!/usr/bin/env python3
"""JobTracker: read your resume, build a search profile from it, scan public job
boards, and report matching roles.

Runs in GitHub Actions inside YOUR OWN private copy of this repository.
Standard library only (PDF text extraction uses the `pdftotext` command).

Inputs:
  resume/<your file>.pdf|.docx|.txt|.md   your resume (only the first file is used)
  settings.json                           locations and optional overrides
  companies.json                          which job boards to scan
  tracker/skills.json                     role families and skills dictionary
  tracker/regions.json                    words that place a location in a region
Outputs:
  seen.json, reports/latest.md, reports/YYYY-MM-DD.md, issue_body.md, $GITHUB_OUTPUT
The resume text itself is never written to any output file.
"""
import datetime
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
UA = "Mozilla/5.0 (compatible; jobtracker/1.0; personal job search script)"
TODAY = datetime.date.today()

COUNTRY_CODES = {
    "de": "Germany", "ie": "Ireland", "nl": "Netherlands", "pl": "Poland", "ch": "Switzerland",
    "fr": "France", "in": "India", "us": "United States", "gb": "United Kingdom", "es": "Spain",
    "pt": "Portugal", "ro": "Romania", "cz": "Czechia", "at": "Austria", "be": "Belgium",
    "ca": "Canada", "au": "Australia", "sg": "Singapore", "ae": "United Arab Emirates",
}


# ================================================================ files

def load(path, default=None):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        return default
    with open(full, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        if isinstance(data, str):
            f.write(data)
        else:
            json.dump(data, f, indent=1, sort_keys=True)


def set_output(key, value):
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(f"{key}={value}\n")


# ================================================================ resume

def find_resume():
    folder = os.path.join(ROOT, "resume")
    if not os.path.isdir(folder):
        return None
    for name in sorted(os.listdir(folder)):
        low = name.lower()
        if low.startswith("readme") or low.startswith("."):
            continue
        if low.endswith((".pdf", ".docx", ".txt", ".md")):
            return os.path.join(folder, name)
    return None


def resume_text(path):
    low = path.lower()
    if low.endswith(".pdf"):
        res = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, timeout=60)
        return res.stdout.decode("utf-8", "replace")
    if low.endswith(".docx"):
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"</w:p>", "\n", xml)
        xml = re.sub(r"<w:tab/>", " ", xml)
        return html.unescape(re.sub(r"<[^>]+>", "", xml))
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def compile_patterns(words):
    pats = []
    for w in words:
        w = w.lower()
        esc = re.escape(w)
        if w[:1].isalnum():
            esc = r"\b" + esc
        if w[-1:].isalnum():
            esc = esc + r"\b"
        pats.append(re.compile(esc))
    return pats


def estimate_years(text):
    t = text.lower()
    stated = [int(n) for n in re.findall(r"(\d{1,2})\s*\+?\s*(?:years|yrs)", t[:2500])]
    stated = [n for n in stated if 1 <= n <= 40]
    if stated:
        return max(stated), "stated in resume"
    starts = [int(y) for y, _ in re.findall(
        r"\b((?:19|20)\d{2})\s*(?:-|–|—|to)\s*((?:19|20)\d{2}|present|current|now|till date|date)\b", t)]
    if starts:
        return max(0, min(40, TODAY.year - min(starts))), "estimated from date ranges"
    return None, "not found"


def build_profile(text, skills_cfg, regions_cfg, settings):
    t = text.lower()

    # role families
    fam_scores = {}
    for fam, cfg in skills_cfg["families"].items():
        fam_scores[fam] = sum(len(p.findall(t)) for p in compile_patterns(cfg["signals"]))
    ranked = sorted(fam_scores.items(), key=lambda kv: -kv[1])
    families = settings.get("role_families") or []
    if not families:
        top = ranked[0][1] if ranked else 0
        families = [f for f, s in ranked[:2] if s > 0 and s >= 0.6 * top] or ["backend"]

    title_include, searches = [], []
    for fam in families:
        cfg = skills_cfg["families"].get(fam, {})
        title_include += cfg.get("titles", [])
        searches += cfg.get("searches", [])
    title_include += settings.get("extra_titles", [])

    # skills found in the resume
    keywords = {}
    for skill, weight in skills_cfg["skills"].items():
        hits = len(compile_patterns([skill])[0].findall(t))
        if hits:
            keywords[skill] = weight + (1 if hits >= 3 else 0)
    keywords.update(settings.get("extra_keywords", {}))
    for k in settings.get("ignore_keywords", []):
        keywords.pop(k, None)

    # seniority
    years, years_src = estimate_years(text)
    if settings.get("years_experience"):
        years, years_src = int(settings["years_experience"]), "from settings.json"
    title_exclude = list(skills_cfg["title_exclude"]) + settings.get("extra_title_exclude", [])
    senior_words = ["senior", "sr", "sr.", "staff", "lead", "principal"]
    if years is None or years >= 5:
        bonus = 3
    elif years >= 3:
        bonus = 1
    else:
        bonus = 0
        title_exclude += ["senior", "sr", "sr.", "staff", "principal", "lead", "architect"]

    return {
        "families": families,
        "family_scores": dict(ranked),
        "years": years,
        "years_source": years_src,
        "title_include": title_include,
        "title_exclude": title_exclude,
        "keywords": keywords,
        "seniority_words": senior_words,
        "seniority_bonus": bonus,
        "min_score": settings.get("min_score", 5),
        "region_min_score": settings.get("region_min_score", {}),
        "wanted_regions": settings.get("wanted_regions", ["India", "Remote"]),
        "regions": regions_cfg,
        "searches": searches[:5] or ["Software Engineer"],
    }


# ================================================================ http

def http_json(url, payload=None, timeout=40, extra_headers=None, attempts=4):
    headers = {"User-Agent": UA, "Accept": "application/json", "Accept-Language": "en-US"}
    headers.update(extra_headers or {})
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    for attempt in range(attempts):
        req = urllib.request.Request(url, data=body, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
            ra = e.headers.get("Retry-After", "")
            time.sleep(min(int(ra) if ra.isdigit() else 10 * (attempt + 1) ** 2, 90))
        except (urllib.error.URLError, TimeoutError):
            if attempt == attempts - 1:
                raise
            time.sleep(5 * (attempt + 1))


def plain(text):
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def iso_from_epoch(seconds):
    if not seconds:
        return ""
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).date().isoformat()


def job(source, company, jid, title, location, url, updated, text):
    return {"key": f"{source}:{company}:{jid}", "company": company, "title": (title or "").strip(),
            "location": (location or "").strip(), "url": url, "updated": (updated or "")[:10],
            "text": text or ""}


# ================================================================ sources

def src_greenhouse(slug, name, ok):
    data = http_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    out = []
    for j in data.get("jobs", []):
        if not ok(j.get("title", "")):
            continue
        locs = [(j.get("location") or {}).get("name", "")] + [o.get("name", "") for o in j.get("offices", [])]
        out.append(job("gh", name, j.get("id"), j.get("title"), " | ".join(x for x in locs if x),
                       j.get("absolute_url"), j.get("updated_at"), plain(j.get("content"))))
    return out


def src_lever(slug, name, ok):
    out = []
    for j in http_json(f"https://api.lever.co/v0/postings/{slug}?mode=json"):
        if not ok(j.get("text", "")):
            continue
        cat = j.get("categories") or {}
        locs = list(cat.get("allLocations") or [cat.get("location", "")])
        if j.get("workplaceType") == "remote":
            locs.append("Remote")
        created = j.get("createdAt")
        text = " ".join([j.get("descriptionPlain", ""), j.get("additionalPlain", "")] +
                        [plain(l.get("content", "")) for l in j.get("lists", [])])
        out.append(job("lever", name, j.get("id"), j.get("text"), " | ".join(locs), j.get("hostedUrl"),
                       iso_from_epoch(created / 1000 if created else 0), text))
    return out


def src_ashby(slug, name, ok):
    out = []
    for j in http_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}").get("jobs", []):
        if not ok(j.get("title", "")):
            continue
        locs = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations", [])]
        if j.get("isRemote"):
            locs.append("Remote")
        out.append(job("ashby", name, j.get("id"), j.get("title"), " | ".join(x for x in locs if x),
                       j.get("jobUrl"), j.get("publishedAt"), j.get("descriptionPlain", "")))
    return out


def src_smartrecruiters(cid, name, ok, searches):
    out, seen = [], set()
    for q in searches:
        data = http_json(f"https://api.smartrecruiters.com/v1/companies/{cid}/postings"
                         f"?limit=100&q={urllib.parse.quote(q)}")
        for p in data.get("content", []):
            pid = p.get("id")
            if pid in seen or not ok(p.get("name", "")):
                continue
            seen.add(pid)
            loc = p.get("location") or {}
            country = COUNTRY_CODES.get((loc.get("country") or "").lower(), loc.get("country") or "")
            parts = [loc.get("city", ""), loc.get("region", ""), country] + (["Remote"] if loc.get("remote") else [])
            text = ""
            try:
                d = http_json(f"https://api.smartrecruiters.com/v1/companies/{cid}/postings/{pid}")
                text = plain(" ".join((s or {}).get("text", "") for s in ((d.get("jobAd") or {}).get("sections") or {}).values()))
            except Exception:
                pass
            out.append(job("sr", name, pid, p.get("name"), ", ".join(x for x in parts if x),
                           f"https://jobs.smartrecruiters.com/{cid}/{pid}", p.get("releasedDate"), text))
        time.sleep(1)
    return out


def src_workday(cfg, name, ok, searches):
    host, tenant, site = cfg["host"], cfg["tenant"], cfg["site"]
    api = f"https://{host}/wday/cxs/{tenant}/{site}"
    hdrs = {"Origin": f"https://{host}", "Referer": f"https://{host}/en-US/{site}"}
    seen, out = set(), []
    for q in searches:
        for offset in (0, 20):
            data = http_json(f"{api}/jobs", {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": q},
                             extra_headers=hdrs)
            posts = data.get("jobPostings", [])
            for p in posts:
                path = p.get("externalPath", "")
                if not path or path in seen or not ok(p.get("title", "")):
                    continue
                seen.add(path)
                time.sleep(1.5)
                try:
                    info = http_json(f"{api}{path}", extra_headers=hdrs).get("jobPostingInfo", {})
                except Exception:
                    info = {}
                locs = [info.get("location") or p.get("locationsText", "")] + list(info.get("additionalLocations") or [])
                out.append(job("wd", name, info.get("jobReqId") or path, p.get("title"), " | ".join(locs),
                               f"https://{host}/en-US/{site}{path}", info.get("startDate") or "",
                               plain(info.get("jobDescription", ""))))
            time.sleep(2)
            if len(posts) < 20:
                break
    return out


def src_arbeitnow(ok, max_pages=20):
    out, url, pages = [], "https://www.arbeitnow.com/api/job-board-api", 0
    while url and pages < max_pages:
        data = http_json(url)
        pages += 1
        for j in data.get("data", []):
            if not ok(j.get("title", "")):
                continue
            loc = j.get("location", "") or ""
            if "germany" not in loc.lower() and "deutschland" not in loc.lower():
                loc = f"{loc}, Germany" if loc else "Germany"
            if j.get("remote"):
                loc += " | Remote"
            out.append(job("arbeitnow", j.get("company_name", "?"), j.get("slug"), j.get("title"), loc,
                           j.get("url"), iso_from_epoch(j.get("created_at")), plain(j.get("description"))))
        url = (data.get("links") or {}).get("next")
        time.sleep(1)
    return out


def src_remotive(ok):
    out = []
    for j in http_json("https://remotive.com/api/remote-jobs").get("jobs", []):
        if not ok(j.get("title", "")):
            continue
        out.append(job("remotive", j.get("company_name", "?"), j.get("id"), j.get("title"),
                       "Remote - " + (j.get("candidate_required_location") or "Worldwide"),
                       j.get("url"), j.get("publication_date"), plain(j.get("description"))))
    return out


# ================================================================ matching + report

def any_match(pats, text):
    return any(p.search(text) for p in pats)


def primary_region(location, text, regions, order):
    loc = location.lower()
    hits = [r for r, pats in regions.items() if any_match(pats, loc)]
    if not hits and not loc:
        hits = [r for r, pats in regions.items() if any_match(pats, text[:600].lower())]
    specific = [r for r in order if r in hits and r != "Remote"]
    if specific:
        return specific[0]
    return "Remote" if "Remote" in hits and "Remote" in order else None


def years_required(text):
    nums = [int(n) for n in re.findall(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?years", text.lower())]
    nums = [n for n in nums if 1 <= n <= 25]
    return max(nums) if nums else None


def md_table(rows):
    if not rows:
        return "_None._\n"
    lines = ["| Score | Company | Role | Location | Yrs | Matched on | Updated |",
             "|---:|---|---|---|---:|---|---|"]
    for j in rows:
        loc = j["location"].replace("|", "/")
        loc = loc[:57] + "..." if len(loc) > 60 else loc
        lines.append(f"| {j['score']} | {j['company']} | [{j['title']}]({j['url']}) | {loc} "
                     f"| {j['years'] or ''} | {', '.join(j['hits'][:6])} | {j['updated']} |")
    return "\n".join(lines) + "\n"


def by_region(rows, order):
    return "".join(f"\n### {r} ({sum(1 for j in rows if j['region'] == r)})\n\n" +
                   md_table([j for j in rows if j["region"] == r]) for r in order)


def parse_args():
    import argparse
    ap = argparse.ArgumentParser(description="JobTracker: resume-based job scan")
    ap.add_argument("--resume", help="resume file to use instead of the one in resume/ "
                                     "(PDF needs the pdftotext tool; DOCX, TXT and MD work everywhere)")
    ap.add_argument("--profile-only", action="store_true",
                    help="only print the profile built from the resume; do not scan job boards")
    return ap.parse_args()


def main():
    args = parse_args()
    settings = load("settings.json", {})
    path = os.path.abspath(args.resume) if args.resume else find_resume()
    if path and not os.path.exists(path):
        sys.exit(f"Resume file not found: {path}")
    if not path:
        msg = ("No resume found. Upload your resume (PDF, DOCX, TXT or MD) into the `resume/` folder "
               "of YOUR PRIVATE copy of this repository, then run the workflow again.")
        print(msg)
        save("reports/latest.md", f"# JobTracker\n\n{msg}\n")
        set_output("new_count", 0)
        return

    try:
        text = resume_text(path)
    except FileNotFoundError:
        sys.exit("Reading a PDF needs the 'pdftotext' tool (poppler), which isn't installed here. "
                 "Use a DOCX/TXT/MD copy for local runs; GitHub Actions installs pdftotext automatically.")
    if len(text.strip()) < 200:
        msg = (f"Could not read enough text from `{os.path.basename(path)}`. If it is a scanned/image PDF, "
               "upload a DOCX or a text-based PDF instead.")
        print(msg)
        save("reports/latest.md", f"# JobTracker\n\n{msg}\n")
        set_output("new_count", 0)
        return

    profile = build_profile(text, load("tracker/skills.json"), load("tracker/regions.json"), settings)
    del text  # the resume text is not used or stored beyond this point

    if args.profile_only:
        top = sorted(profile["keywords"].items(), key=lambda kv: -kv[1])
        print(f"Role families : {', '.join(profile['families'])}")
        print(f"Family scores : {', '.join(f'{k} {v}' for k, v in profile['family_scores'].items() if v)}")
        print(f"Experience    : {profile['years']} years ({profile['years_source']})")
        print(f"Regions       : {', '.join(profile['wanted_regions'])}")
        print(f"Title filters : {', '.join(profile['title_include'])}")
        print(f"Skills ({len(top)}): {', '.join(f'{k}:{w}' for k, w in top)}")
        return

    inc = compile_patterns(profile["title_include"])
    exc = compile_patterns(profile["title_exclude"])

    def ok(title):
        t = (title or "").lower()
        return any_match(inc, t) and not any_match(exc, t)

    regions = {r: compile_patterns(w) for r, w in profile["regions"].items()}
    kw = [(compile_patterns([k])[0], k, w) for k, w in profile["keywords"].items()]
    senior = compile_patterns(profile["seniority_words"])
    order = profile["wanted_regions"]
    companies = load("companies.json", {})
    searches = profile["searches"]

    fast, slow = [], []
    for c in companies.get("greenhouse", []):
        fast.append((c["name"], lambda c=c: src_greenhouse(c["slug"], c["name"], ok)))
    for c in companies.get("lever", []):
        fast.append((c["name"], lambda c=c: src_lever(c["slug"], c["name"], ok)))
    for c in companies.get("ashby", []):
        fast.append((c["name"], lambda c=c: src_ashby(c["slug"], c["name"], ok)))
    for c in companies.get("smartrecruiters", []):
        slow.append((c["name"], lambda c=c: src_smartrecruiters(c["id"], c["name"], ok, searches)))
    for c in companies.get("workday", []):
        slow.append((c["name"], lambda c=c: src_workday(c, c["name"], ok, searches)))
    if "arbeitnow" in companies.get("aggregators", []):
        fast.append(("Arbeitnow (Germany feed)", lambda: src_arbeitnow(ok)))
    if "remotive" in companies.get("aggregators", []):
        fast.append(("Remotive (remote feed)", lambda: src_remotive(ok)))

    def run(task):
        name, fn = task
        try:
            return name, fn(), None
        except urllib.error.HTTPError as e:
            return name, [], f"HTTP {e.code}"
        except Exception as e:
            return name, [], f"{type(e).__name__}: {e}"[:200]

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(run, fast))
    results += [run(t) for t in slow]

    jobs, errors, counts = [], [], {}
    for name, found, err in results:
        counts[name] = len(found)
        if err:
            errors.append((name, err))
        jobs.extend(found)

    matches = []
    for j in jobs:
        region = primary_region(j["location"], j["text"], regions, order)
        if not region:
            continue
        title, body = j["title"].lower(), j["text"].lower()
        s, hits = 0, []
        for pat, label, w in kw:
            if pat.search(title):
                s, hits = s + 2 * w, hits + [label]
            elif pat.search(body):
                s, hits = s + w, hits + [label]
        if any_match(senior, title):
            s += profile["seniority_bonus"]
        if s < profile["region_min_score"].get(region, profile["min_score"]):
            continue
        j.update(score=s, hits=hits, region=region, years=years_required(j["text"]))
        matches.append(j)

    uniq = {}
    for j in matches:
        k = (j["company"].lower(), j["title"].lower(), j["location"].lower())
        if k not in uniq or j["score"] > uniq[k]["score"]:
            uniq[k] = j
    matches = sorted(uniq.values(), key=lambda j: (-j["score"], j["company"], j["title"]))

    seen = load("seen.json", {})
    new = [j for j in matches if j["key"] not in seen]
    for j in matches:
        seen.setdefault(j["key"], TODAY.isoformat())
    cutoff = (TODAY - datetime.timedelta(days=120)).isoformat()
    current = {j["key"] for j in matches}
    save("seen.json", {k: v for k, v in seen.items() if k in current or v >= cutoff})

    top_skills = sorted(profile["keywords"].items(), key=lambda kv: -kv[1])
    prof_md = (f"- Role families: **{', '.join(profile['families'])}** "
               f"(scores: {', '.join(f'{k} {v}' for k, v in profile['family_scores'].items() if v)})\n"
               f"- Experience: {profile['years'] if profile['years'] is not None else 'unknown'} years "
               f"({profile['years_source']})\n"
               f"- Regions: {', '.join(order)}\n"
               f"- Skills used for scoring ({len(top_skills)}): {', '.join(k for k, _ in top_skills)}\n\n"
               "Wrong? Fix it in `settings.json` (role_families, years_experience, extra_keywords, "
               "ignore_keywords, wanted_regions).\n")
    tally = ", ".join(f"{r}: {sum(1 for j in new if j['region'] == r)}" for r in order)
    err_md = "".join(f"- {n}: {e}\n" for n, e in sorted(errors)) or "_None._\n"
    src_md = "".join(f"- {n}: {c}\n" for n, c in sorted(counts.items()))
    header = (f"# JobTracker scan {TODAY.isoformat()}\n\nSources: {len(results)} | title matches: {len(jobs)} | "
              f"relevant: {len(matches)} | new: {len(new)} ({tally})\n")
    report = (header + "\n## Profile built from your resume\n\n" + prof_md +
              "\n## New since last scan\n" + by_region(new, order) +
              "\n## All current matches\n" + by_region(matches, order) +
              "\n## Source errors\n\n" + err_md + "\n## Title matches per source\n\n" + src_md)
    save(f"reports/{TODAY.isoformat()}.md", report)
    save("reports/latest.md", report)

    issue = [f"**{len(new)} new matching role(s)** on {TODAY.isoformat()} ({tally}). "
             "Review and apply yourself; nothing is submitted automatically.\n"]
    for r in order:
        group = [j for j in new if j["region"] == r]
        if group:
            issue.append(f"\n### {r} ({len(group)})\n\n" + md_table(group))
    issue.append("\n<details><summary>Profile built from your resume</summary>\n\n" + prof_md + "\n</details>\n")
    issue.append("\n<details><summary>Source errors</summary>\n\n" + err_md + "\n</details>\n")
    issue.append("\nFull list: `reports/latest.md`. Close this issue once reviewed.\n")
    save("issue_body.md", "".join(issue))

    set_output("new_count", len(new))
    print(header.strip())
    for n, e in errors:
        print(f"source error: {n}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
