# JobTracker

Upload your resume. JobTracker works out which roles and skills fit you, checks company job boards every Monday, Wednesday and Friday, and emails you the new roles that match, with direct links to apply. It never applies on your behalf.

---

## Read this first: privacy and disclaimer

**Who this is for.** I'm sharing JobTracker personally with a small number of friends I invited. Please don't forward it, share access, or pass it to anyone else.

**Make your own PRIVATE copy before uploading anything.**
- Upload your resume **only** in your own copy, and only after setting that copy to **Private**.
- If your copy is public, anyone on the internet can see your resume. As a safety check, the scan refuses to run in a public repository, but that check runs only after you upload.
- **Never** upload your resume to this original repository, and never put it in an issue, pull request or comment here. Anyone with access to this repository can see those.

**Where your data goes.**
- Your resume and your results stay in your own copy, in your own GitHub account.
- The person who shared this template does not receive, see, store or process your resume, your results or any other personal data, and has no access to your copy.
- The scan runs on GitHub's servers (GitHub Actions) under GitHub's Terms of Service and Privacy Statement.
- Your resume text is read during the scan only to build a list of skills. The resume text itself is not written to any output file.
- The scan only *downloads* public job listings. It sends nothing from your resume to any job board or other website.
- If you use the Claude Code option, Claude reads your resume to help you. It is then processed by Anthropic under your own Claude account's terms and privacy settings. If you don't want that, use Option B.

**Your responsibility.** You decide what to upload, who can access your copy, and when to delete it. To remove everything, delete your copy: Settings > General > Danger Zone > Delete this repository.

**No warranty.** JobTracker is provided "as is", free of charge, without warranty of any kind. Job listings come from third-party public sources and may be incomplete, out of date or wrong. Always check a role on the employer's own site before applying. To the extent permitted by law, the person who shared this template accepts no liability for any loss or damage arising from its use, including any exposure of personal data caused by how you set up or share your copy.

By making a copy, you confirm that you have read and accepted the above.

---

## Choose how to set up

| | Option A: with Claude Code (easiest) | Option B: on github.com only |
|---|---|---|
| You need | [Claude Code](https://claude.com/claude-code), [Git](https://git-scm.com), [GitHub CLI](https://cli.github.com) | A web browser |
| Resume | File path, attached file, or pasted text | Upload a file |
| Setup | Claude asks a few questions and does the rest | 5 manual steps |
| Extras | Previews what it detected from your resume, changes the schedule in plain English, reviews matches with you | None |

## Option A: set up with Claude Code

1. **Get your own private copy on your computer.**
   - Easiest: on this page click **Use this template**, then **Create a new repository**, and choose **Private**. Then clone your copy:
     ```
     git clone https://github.com/<your-user>/<your-repo>.git
     cd <your-repo>
     ```
   - Or clone this template directly. The assistant will then offer to create your own private repository from it before you add a resume.
2. **Sign in to the GitHub CLI once:** run `gh auth login` and follow the prompts.
3. **Start Claude Code in the folder** (`claude`) and type:
   ```
   /jobtracker
   ```
   Or just say "set up job tracker with my resume". You can give your resume any of three ways:
   - a path: `my resume is at C:\Users\me\Documents\resume.pdf`
   - drag the file into the Claude Code window
   - paste the resume text
4. Answer the questions about locations and, optionally, schedule. The assistant:
   - checks that your copy is private;
   - adds your resume and configures `settings.json`;
   - asks before pushing, then starts the first scan.
5. **Turn on notifications:** click **Watch**, then **All Activity**, on your repository page.

Later, just ask things like:
- "scan now"
- "show my matches"
- "change locations to Europe and Remote"
- "run every weekday at 8am"
- "add company Acme"
- "I have a new resume"

The assistant never applies to jobs for you. It gives you the links and can draft cover notes.

The skill comes with this repository, in `.claude/skills/jobtracker/`. Claude Code picks it up automatically when you open the folder. To use it from any folder, copy that directory to `~/.claude/skills/jobtracker/`.

## Option B: set up on github.com (about 10 minutes)

1. **Make your private copy.** On this repository's page, click **Use this template**, then **Create a new repository**. Choose your account, give it a name, and select **Private**. Click **Create repository**.
2. **Choose your locations.** In your copy, open `settings.json`, click the pencil icon, and edit `wanted_regions`. Available regions: `India`, `Europe`, `UK`, `USA`, `Canada`, `Middle East`, `APAC`, `Remote`. Click **Commit changes**.
3. **Turn on Actions.** Open the **Actions** tab. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
4. **Upload your resume.** Open the `resume` folder, click **Add file**, then **Upload files**. Drop in your resume (a text-based PDF, DOCX, TXT or MD) and click **Commit changes**. This starts the first scan automatically.
5. **Get notified.** Click **Watch** at the top of your repository and choose **All Activity**. Check that email notifications are on at github.com/settings/notifications. For phone notifications, install the GitHub mobile app.

After a few minutes you'll get a GitHub issue (and an email) listing the matching roles. The first one is long. Later scans only show roles you haven't seen before.

## Reading your results

- **The issue** lists new roles by region, each with a match score, company, role (linked to the employer's page), location, years required, and the skills from your resume that matched.
- **`reports/latest.md`** always has the full current list.
- Both start with **"Profile built from your resume"**: the role types, years of experience and skills JobTracker detected. Check this first.

## Tuning (settings.json)

| Setting | Use it when |
|---|---|
| `wanted_regions` | You want to change where to look. |
| `role_families` | The detected role type is wrong. Options: `sdet`, `backend`, `frontend`, `devops`, `data`, `ml`, `security`, `mobile`. Example: `["sdet", "devops"]`. |
| `years_experience` | The detected years are wrong. Example: `7`. Under 3 years hides senior roles. |
| `extra_keywords` | A skill matters more than it seems. Example: `{"kubernetes": 4}`. |
| `ignore_keywords` | A detected skill is misleading. Example: `["java"]`. |
| `extra_titles` | A job title you want isn't being picked up. Example: `["release engineer"]`. |
| `extra_title_exclude` | Unwanted titles keep appearing. Example: `["mobile"]`. |
| `min_score` | Too many results (raise it) or too few (lower it). The default is 5. |
| `region_min_score` | One region needs a different threshold. Example: `{"Europe": 4}`. |

Saving `settings.json` starts a new scan automatically.

## Adding a company (companies.json)

Open a job posting on the company's careers site and look at its web address:

| Address contains | Add under | Value |
|---|---|---|
| `boards.greenhouse.io/acme` or `job-boards.greenhouse.io/acme` | `greenhouse` | `{"name": "Acme", "slug": "acme"}` |
| `jobs.lever.co/acme` | `lever` | `{"name": "Acme", "slug": "acme"}` |
| `jobs.ashbyhq.com/acme` | `ashby` | `{"name": "Acme", "slug": "acme"}` |
| `jobs.smartrecruiters.com/Acme` | `smartrecruiters` | `{"name": "Acme", "id": "Acme"}` |
| `acme.wd5.myworkdayjobs.com/AcmeCareers` | `workday` | `{"name": "Acme", "host": "acme.wd5.myworkdayjobs.com", "tenant": "acme", "site": "AcmeCareers"}` |

Companies with fully custom careers sites (Google, Microsoft, Amazon, Apple and others) can't be added.

## Running on your own computer (optional)

If you have Python 3, you can run the scanner locally. Local runs write `reports/latest.md` but send no email or issue.

```
python tracker/jobtracker.py --profile-only                      # show what it detects from your resume
python tracker/jobtracker.py                                     # full scan using the file in resume/
python tracker/jobtracker.py --resume path/to/resume.docx        # use a file kept outside the repo
```

PDFs need the `pdftotext` tool (poppler) on your computer. DOCX, TXT and MD files work everywhere. GitHub Actions installs `pdftotext` automatically.

## Schedule, cost, removal

- **Schedule:** Monday, Wednesday and Friday at 09:00 India time, set in `.github/workflows/jobtracker.yml`. With Claude Code, just say for example "run every weekday at 8am Berlin time". The time is in UTC, so `30 3` means 03:30 UTC. To run a scan right now, go to **Actions**, then **jobtracker**, then **Run workflow**.
- **Cost:** free. Each scan takes a few minutes of the 2,000 free Actions minutes per month that private repositories get.
- **Pauses:** GitHub pauses scheduled workflows in repositories with no activity for 60 days. Each scan's commit normally keeps the repository active. If scans stop, re-enable the workflow in the Actions tab.
- **Stop or remove:** to pause, go to Actions, then jobtracker, then the "..." menu, then **Disable workflow**. To remove everything, delete your repository.
