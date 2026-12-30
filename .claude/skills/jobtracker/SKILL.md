---
name: jobtracker
description: Set up, run, schedule and review JobTracker, the resume-based job scan in this repository. Use when the user says "jobtracker", "/jobtracker", "set up job tracker", "add my resume", "find jobs for me", "scan jobs now", "change the schedule", "change locations", "show my job matches", or gives a resume (file path, attached file or pasted text) to search jobs with. Handles making the user's own PRIVATE copy, adding the resume, configuring settings.json, triggering a scan, changing the schedule, and reviewing results. Never applies to jobs on the user's behalf.
---

# JobTracker assistant

JobTracker scans company job boards for roles that match the user's resume:
- It runs as a GitHub Actions workflow, `.github/workflows/jobtracker.yml`.
- The scanner is `tracker/jobtracker.py`.
- Each scan writes `reports/latest.md`, and opens a GitHub issue (label `job-scan`) when it finds new roles. GitHub emails that issue to the user.

Work from the repository root, which is the folder containing `tracker/` and `settings.json`. Ask one short question at a time, and accept sensible defaults.

## Hard rules
1. **Their resume goes only in a PRIVATE repository the user owns.** Before adding a resume or pushing anything, run Step 1. Never commit a resume while `origin` points to the template `harshongh4t/jobtracker`, or to any repository that isn't private.
2. **Never apply to jobs**, fill application forms, or log in to job sites for the user, even if asked. Give the employer link and help them prepare instead.
3. **Ask before every outward action:** creating a repository, changing visibility, pushing, or triggering a workflow. Name the exact action and target.
4. Don't put resume content in issues, commit messages, pull requests or chat with anyone else. Don't print the full resume back.
5. Don't edit `tracker/jobtracker.py` unless the user asks for a code change.

## Step 0: tools
Check these tools, and tell the user how to install anything that's missing:
- `git --version` (required).
- `gh --version` and `gh auth status`. The GitHub CLI is strongly recommended: https://cli.github.com. If it isn't logged in, ask the user to run `gh auth login` themselves, because it's interactive.
- `python --version` or `python3 --version`. Optional: only needed for local previews and local scans.

## Step 1: make sure this is the user's own private copy
Run `git remote get-url origin`, then `gh repo view --json nameWithOwner,visibility,isTemplate`.

- **origin is the template `harshongh4t/jobtracker`.** The user cloned the template directly. Offer to create their own private repository from this folder. With approval:
  ```
  git remote rename origin upstream
  gh repo create <their-name-for-it> --private --source . --remote origin --push
  ```
  Then re-check its visibility.
- **visibility is PUBLIC.** Stop. Explain that anyone could see the resume. With approval, run `gh repo edit --visibility private --accept-visibility-change-consequences`. Otherwise, tell them how to do it in Settings > General > Danger Zone.
- **visibility is PRIVATE.** Continue.

If `gh` isn't available, ask the user to confirm on github.com that the repository is under their own account and is Private before continuing.

## Step 2: get the resume
Accept any of these:
- **A file path or an attached file** (PDF, DOCX, TXT or MD). Copy it into `resume/`, keeping its extension, for example `resume/resume.pdf`.
- **Pasted text.** Write it to `resume/resume.md` exactly as given.

Then make sure `resume/` holds only one resume besides `README.md`. Ask before deleting an older resume.

For a scanned (image-only) PDF, the scan can't read text. Ask for a DOCX, a text-based PDF, or pasted text instead.

## Step 3: configure settings.json
Ask, offering the defaults in brackets:
1. **Where to look** [India, Remote]. Options: India, Europe, UK, USA, Canada, Middle East, APAC, Remote. Write them to `wanted_regions`.
2. **Optional preview.** If Python is available, run:
   ```
   python tracker/jobtracker.py --profile-only
   ```
   For a PDF on a machine without `pdftotext`, write the resume text to a temporary `.txt` file **outside the repository** and pass `--resume <that file>`. Delete the temporary file afterwards.

   Show the detected role families, years and top skills, and ask if they look right. If not, set `role_families` (sdet, backend, frontend, devops, data, ml, security, mobile), `years_experience`, `extra_keywords` or `ignore_keywords`.

   If there's no Python, skip the preview. The first report starts with the same "Profile built from your resume" section.
3. **Noise level.** Leave `min_score` at 5 unless they ask.

Keep `settings.json` valid JSON, and keep the `_help` key.

## Step 4: trigger a scan
Show a short summary of what will be committed: the resume file name and the settings changes. Then, with approval:
```
git add resume settings.json
git commit -m "Update resume and settings"
git push
```
Pushing `resume/` or `settings.json` starts a scan automatically.
- To start a scan without changes, use `gh workflow run jobtracker` (with approval).
- Follow the run with `gh run list --workflow jobtracker --limit 1`, then `gh run watch <id>`.
- If the run fails, show the failing step with `gh run view <id> --log-failed`. The most common cause is the public-repository guard; see Step 1.
- Actions must be enabled once: on github.com, open the repository's **Actions** tab and confirm. If `gh workflow run` says workflows are disabled, tell them to do this.

## Step 5: schedule (optional)
The default is Monday, Wednesday and Friday at 09:00 India time: `cron: "30 3 * * 1,3,5"`. To change it:
1. Ask for the days and the local time, plus the timezone if it isn't clear.
2. Convert to UTC. GitHub cron always uses UTC. Remember half-hour offsets (India is UTC+5:30) and daylight saving changes for Europe and the US.
3. Edit the `cron:` line in `.github/workflows/jobtracker.yml`, and show the before and after with the local-time meaning. Commit and push with approval.

Examples:
- Daily at 08:00 IST: `30 2 * * *`
- Weekdays at 09:00 CET (winter): `0 8 * * 1-5`
- Twice a week, Tue/Thu 07:00 US Eastern (winter): `0 12 * * 2,4`

Scheduled runs may start a few minutes late, which is normal on GitHub. To stop scheduled scans, comment out the `schedule:` block (with approval), or disable the workflow in the Actions tab.

**Local runs, without GitHub notifications:** `python tracker/jobtracker.py` scans from this computer and writes `reports/latest.md`. If the user wants it scheduled locally, help them set up Windows Task Scheduler, cron or launchd themselves. Explain that local runs create no issue or email.

## Step 6: review results
1. Run `git pull`, then read `reports/latest.md`. If `gh` is available, `gh issue list --label job-scan --state open` lists the scans not yet reviewed.
2. Check the "Profile built from your resume" section first. Offer settings fixes if it's off.
3. For the top 5 to 8 roles, open each posting link. Confirm the role is still open, and note the years required, the location or visa terms, and the must-have skills.
4. Rate each role against the resume as Strong, Good, Stretch or Skip, with a one-line reason. Show a table with the employer apply links.
5. Offer to draft a short cover note and resume tweaks for the roles they pick, using only true facts from their resume. Save them to a folder of their choice **outside** this repository.

## Quick commands the user may ask for
| Ask | Do |
|---|---|
| "scan now" | `gh workflow run jobtracker`, then watch the run (with approval) |
| "show matches" | Step 6 |
| "change locations" | Edit `wanted_regions`, then commit and push |
| "new resume" | Step 2, then Step 4 |
| "change schedule" | Step 5 |
| "add company X" | Find its job-board URL (Greenhouse, Lever, Ashby, SmartRecruiters or Workday) and add it to `companies.json` as described in the README, then commit and push |
| "stop / delete everything" | Disable the workflow, or delete the repository with `gh repo delete` (after explicit confirmation) |
