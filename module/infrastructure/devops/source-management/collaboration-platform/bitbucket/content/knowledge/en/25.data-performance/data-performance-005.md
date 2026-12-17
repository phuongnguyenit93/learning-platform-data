# Reducing Auto-Generated Files and Binary Data in Git History

> **Module:** `COLLABORATION_BITBUCKET` — managing development collaboration on Bitbucket via workspaces, Git repositories, permissions, branches, pull requests/code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls for team code and release management.  
> **Chapter:** Data and Performance.  
> **Platform:** **Bitbucket Cloud** and Git. Do not mechanically apply Bitbucket Data Center garbage collection administration. Workspace names, repos, files, measurements, and commit SHAs are **hypothetical** examples, not operations on real repositories.  
> **Warning:** Rewriting Git history is a **disruptive** change: it alters commit SHAs and affects PRs, tags, signatures, clones/forks, and CI. Rewrite/force-push commands are strictly for **lab copies or owner-approved, backed-up procedures**—never experiment casually on production.  
> **Reference baseline:** December 2026. Storage limits, Git LFS quotas, and plan features may change; verify **Repository settings**, plan/billing, and current Atlassian docs before acting.

## Learning Objectives

After completing this lesson, learners can:

1. Explain why build outputs, dependency caches, and heavy binaries **bloat repositories, fetches/clones, CI, and costs**, even after removal from the main branch.
2. Distinguish **working tree**, **index (staging)**, **commit history**, **Git objects/packs**, **refs**, **remote Bitbucket storage**, and **Git LFS storage**.
3. Identify targets to untrack (e.g., `dist/`, `target/`, `node_modules/`, `*.log`) vs. exceptions to keep (lockfiles, source, test fixtures, certain wrapper binaries).
4. Write and test `.gitignore` tailored per stack; understand that `.gitignore` **does not delete tracked files** and **does not erase history**.
5. Use `git ls-files`, `git status`, `git check-ignore`, and `git rm --cached` to **stop tracking** files in future commits without deleting them from the current working tree.
6. Measure size via `git count-objects -vH`, `git ls-tree -r --long HEAD`, analyze large blobs across **full history** with `git filter-repo --analyze`, and avoid confusing local size with remote size.
7. Choose accurately among **untracking**, **amending unpushed commits**, **rewriting history**, **Git LFS**, **Pipelines artifacts**, **Bitbucket Packages**, registries/container stores, or external object storage.
8. Prepare a rewrite plan with **freeze, owner approval, mirror backup, lab dry-run, branch/tag inventory, verification, and teammate re-clone coordination**.
9. Understand how `git filter-repo`, BFG Repo-Cleaner, or `git lfs migrate` handle historical blobs, and what each tool requires verifying.
10. Explain why Bitbucket Cloud keeps **internal PR refs**, may require Atlassian Support for **server-side garbage collection**, and why immediate remote size drops cannot be guaranteed.
11. Optimize Pipelines without turning generated files into source or losing artifacts needed for releases, audits, and rollbacks.
12. Design prevention gates, monitoring checklists, troubleshooting, recovery runbooks, lab exercises, and verifiable acceptance criteria.

## 1. The Problem: Small Current Files Yet a Huge Git Repository

Git is a **version control system**. It records file versions via **objects** (blobs, trees, commits, tags) and relationships among them. Deleting a binary from the latest commit does not mean Git automatically removes it from **previous commits' history**.

Suppose repo `checkout-api-training` has this history:

```text
Commit A: source code 3 MB
    |
Commit B: accidentally commit target/service.jar (250 MB)
    |
Commit C: modify service.jar, commit new version (260 MB)
    |
Commit D: delete target/service.jar, add .gitignore

At D's HEAD:
    target/service.jar is gone from the current tree.

Yet in history:
    B and C still reference the old JAR blobs.
    A full clone can still download those objects.
```

Even with a clean `git status` and no JAR in the current tree, a repository can stay bloated due to **existing commits**.

### 1.1. Common Sources of Growth

| Category | Examples | Why Not Commit Arbitrarily |
| --- | --- | --- |
| Build outputs | `dist/`, `build/`, `target/`, `out/`, `*.class`, `*.o` | Reproducible from source and toolchain; every build may create a new blob |
| Dependency installs/caches | `node_modules/`, `.venv/`, `__pycache__/`, `.gradle/caches/`, `.m2/repository/` | Many files, shifting versions, bloats clones/PRs |
| IDE/local state | `.idea/workspace.xml`, `.vscode/settings.local`, `*.iml`, `.DS_Store` | Differs per workstation; diffs add no review value |
| Temporary logs/reports | `*.log`, `coverage/`, `test-results/`, `*.tmp` | Regenerated on every CI run; store under artifact retention |
| Release packages | `*.jar` (built artifacts), `*.whl`, `*.nupkg`, `*.tgz` | Belong in a versioned, permissioned package registry |
| Docker images/archives | `app-image.tar`, `*.oci` | Belong in a container registry, not Git history |
| Large datasets/media | `training-video.mp4`, `full-dataset.csv`, `*.psd` | LFS or object storage based on versioning/privacy needs |
| Database dumps/backups | `db-backup.sql.gz`, `dump.bak` | Sensitive data; backup store with encryption, retention, IAM |
| Secrets/local config | `.env`, `service-account.json`, key files | **Security issue**; must revoke if ever committed, not just clean up |

**Do not delete blindly by file extension.** `gradle/wrapper/gradle-wrapper.jar` may be a required Gradle Wrapper component; `fixtures/reference-image.png` may need to live in Git/LFS; `package-lock.json`, `pnpm-lock.yaml`, and `poetry.lock` usually **should be tracked** for reproducible builds.

### 1.2. Three Ways Performance Suffers

- **Developers:** slow clones/fetches, high disk usage, sluggish checkouts/rebases, and noisy reviews over generated files.
- **CI/CD:** Pipelines fetch excessive data, wasting time/bandwidth; scanners waste time on meaningless outputs and caches.
- **Governance:** Bitbucket Cloud repos near limits; push failures; difficult transfers/forks/backups; duplicated storage across clones and forks.

Binary data itself is not "bad"; the issue is **wrong storage placement and lifecycle**. LFS/artifact/package registries solve distinct needs.

## 2. Four Storage Layers to Distinguish

```mermaid
flowchart TD
    WORK["Working tree: files on developer machine"] --> INDEX["Git index: staged files"]
    INDEX --> HEAD["Git commits/trees: version snapshots"]
    HEAD --> OBJECT["Git objects/packs: historical blobs"]
    OBJECT --> BB["Bitbucket Cloud Git storage"]
    HEAD --> PTR["Git LFS pointer (small text)"]
    PTR --> LFS["Separate Git LFS object store"]
    CI["Pipelines build + test"] --> ART["Pipelines artifacts/CI reports"]
    CI --> PKG["Packages / container registry"]
    CI --> OBJ["External object storage/backups"]
```

| Layer | Contains | Affecting Commands/Policies |
| --- | --- | --- |
| Working tree | Files currently in local folder | Deleting files, rebuilding, checking out |
| Index | What goes into the next commit | `git add`, `git rm --cached` |
| HEAD/current tree | File state at latest commit | Committing file deletion from current tree |
| Historical Git objects | Blobs of **all still-reachable commits** | Rewriting refs/history, GC once unreferenced |
| Git LFS | Binary objects and text pointers in Git | `git lfs track`, `git lfs migrate`, LFS quota |
| CI artifacts | Files from a Pipeline run, with retention | `artifacts`, storage/TTL policy |
| Package registry | Library/image versions for consumers to pull | Publishing/retention/auth/permissions |
| External object store | Datasets, backups, media, or model assets | Versioning, encryption, IAM/retention |

### 2.1. Ignored Files Differ from Tracked Files

- `.gitignore` specifies **which untracked files Git should ignore**.
- If a file is already in the index/commits, `.gitignore` **does not untrack it**.
- `git rm --cached` removes from the **index**, keeping the file on disk.
- Committing this removal removes the file **from the latest commit tree**, while **old commits still retain the blob**.
- Removing a blob from **all relevant commits** requires considering **rewriting Git history** and updating all refs.

### 2.2. "Reducing Size" Requires Specifying Which Size

```text
Working directory          800 MB   (node_modules + build output)
Local .git directory       1.6 GB   (objects, packs, refs, reflogs)
Bitbucket reported repo    2.4 GB   (Git refs + hidden PR refs)
Git LFS storage            3.0 GB   (separate capacity meter)
Pipelines artifacts        per run/retention policy
```

All figures are **examples**; never add them together or assume they are equal.

- `git count-objects` measures the local object database, **not** total LFS or all remote refs.
- `git ls-tree` measures the HEAD snapshot, **not** history.
- Bitbucket Cloud holds internal refs for PR diffs invisible to local clones.
- LFS storage/cost has separate quotas and cleanup rules; shrinking Git objects does not shrink LFS usage.

## 3. Inventorying Before Cleanup

Divide data into four groups by **reproducibility** and **audit requirements**:

| Decision | Data Type | Suitable Storage |
| --- | --- | --- |
| **Ignore / rebuild** | Transpiled outputs, caches, temporary coverage | Local working tree/Pipelines cache |
| **Artifact per run** | JUnit XML, coverage HTML, release candidate ZIPs for builds | Pipelines artifacts with retention/permissions |
| **Package / image release** | JAR/WHL/npm/NuGet, Docker OCI images | Bitbucket Packages or approved registry |
| **Binaries needing source-coupled versioning** | Image/media fixtures for reproducible testing | Git LFS (if quota/compatibility fits) |
| **Large independent data / backups** | Large videos, datasets, DB backups | Approved S3/Blob/Nexus/Artifactory/object store |

### 3.1. Questions for Every File

1. Is the file human-authored or **tool-generated**? Can it be regenerated from source and lockfiles?
2. Does it need **diff code review**?
3. If removed from Git history, does unique data or release evidence get lost?
4. Does the binary need **per-commit versioning** or just per-build artifacts?
5. Does it contain secrets, customer data, or restricted IP?
6. Which consumers rely on the current URL/path?
7. What are storage, bandwidth, retention, and backup costs of alternatives?
8. Must offline builds or 5-year reproducibility be supported?
9. Do any branches/forks/tags still hold the binary?
10. Must releases/artifacts meet signing, SBOM, vulnerability scan, or immutable digest policies?

**Do not treat "files larger than 100 MB get deleted from Git" as an absolute rule**; a file could be a unique input with compliance retention. Clarify ownership and alternative storage first.

## 4. Measuring: Where Does Repository Growth Come From?

### 4.1. Checking Bitbucket Cloud UI and Limits

Under **Repository settings / Repository details** (UI labels may vary), inspect repository size, warnings, and push file limits.

Per [Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/):

| Published Atlassian Condition | Meaning |
| --- | --- |
| Recommended keeping each repository **under 2 GB** | Performance recommendation, not a hard cap |
| Bitbucket Cloud repository **4 GB limit** | When reached/exceeded, pushes are restricted/blocked |
| Warnings starting around **2 GB** | Repo reached half the hard limit |
| **Block pushes with files over 100 MB** | Repository Advanced setting, **enabled by default** per Atlassian |
| Workspace **Free 1 GB total repository storage** | Workspace-level limit distinct from per-repo; check plan |

These figures reflect current documented facts verified at writing, not eternal guarantees. **Do not disable the 100 MB file limit to bypass policy** without evaluating whether LFS/artifact storage is the right solution.

Over **4 GB**, certain data-adding commands are rejected; Atlassian documents cases requiring **undoing the last push** to drop back below the limit before cleanup. Never blindly apply `git reset --hard`/force-push to production branches without scoping commits and coordinating teammates.

### 4.2. Read-Only Measurement Commands

Run inside an **authorized working clone**, needing no admin tokens:

```bash
# Check if repo is clean (especially before maintenance):
git status --short
git branch --show-current

# Local object database size on this machine, NOT remote size:
git count-objects -vH

# List tracked files and spot accidental build outputs:
git ls-files
git ls-files -- 'dist/' 'build/' 'target/' 'node_modules/'

# Files and blob sizes (bytes) in current HEAD, NOT all history:
git ls-tree -r --long HEAD

# Check .gitignore rules (modifies nothing):
git check-ignore -v --no-index 'build/app.jar'
```

**Notes:**

- With `git check-ignore -v`, if a `!` negation rule exists, a match does not necessarily mean the file is ignored; read the rule.
- `--no-index` tests ignore patterns **even when the file is currently tracked**, which default `check-ignore` otherwise hides.
- `git ls-tree -r --long HEAD` shows current tree files; it will not reveal a 250 MB JAR from a two-year-old commit.
- `git count-objects -vH` on a normal clone excludes remote-only/hidden PR refs; when comparing, a mirror clone fetches additional branch/tag refs.
- Avoid printing sensitive file contents with `git show` or pasting full object paths into public tickets.

### 4.3. Analyzing History for Potentially Large Blobs

The community tool [git-filter-repo](https://github.com/newren/git-filter-repo) has a **read-only analysis mode**:

```bash
# Only inside a research/lab clone authorized to store metadata locally.
# Requires installing git-filter-repo per project guidelines first.
git filter-repo --analyze
```

This generates reports under `.git/filter-repo/analysis/` inside the clone, detailing historical paths, renames, and sizes by path/extension/blob ID. **It does not rewrite history** when using `--analyze` alone. Later, if rewriting is chosen, perform it on **a completely separate backed-up clone**, not on a feature-work clone.

### 4.4. Metrics to Record and Report

| Pre-Cleanup Metric | Values to Record | Purpose |
| --- | --- | --- |
| Repository size from Bitbucket UI | MiB/GiB, timestamp, plan | Compare remote reported size post-cleanup |
| `git count-objects -vH` on mirror/clone | size-pack, count, in-pack | Compare local object DB |
| Total tracked files currently | Path count, top build dirs | Noise in repo |
| Largest historical blobs | Path, blob ID, raw size, repo refs | Choose real targets |
| Git LFS usage | Current storage/quota | Forecast migration |
| Number of branches/tags | Ref inventory | Avoid missing referenced history |
| Active PRs and release tags | IDs and owners | Assess rewrite blast radius |
| Clone/CI duration | Baseline and measurement environment | Evaluate post-change performance |
| Dependencies on generated files | Build/release consumers | Avoid cleanup causing outages |

**Do not** quote metrics like "size dropped 80%" from `du -sh .git` on a shallow clone: shallow clones omit full history, making comparisons invalid.

## 5. Preventing New Commits with .gitignore

`.gitignore` is the **lowest-risk** way to stop newly generated data from entering history. Submit via PR, explain exceptions, and run checks before merging.

### 5.1. Multi-Language .gitignore Example

```gitignore
# JS/TS dependency installs and build outputs
/node_modules/
/dist/
/build/
/coverage/
*.tsbuildinfo

# Java/Maven/Gradle outputs and caches
/target/
.gradle/
/out/
*.class

# Python caches and virtual environments
__pycache__/
*.py[cod]
.venv/
.pytest_cache/
.mypy_cache/

# Logs, temporary files, local IDE state
*.log
*.tmp
.DS_Store
.idea/workspace.xml
.vscode/*.local.json

# Sensitive local overrides (do not rely on ignore as secret protection)
.env
.env.*
!.env.example

# Do NOT ignore lockfiles just because they are generated:
# package-lock.json, pnpm-lock.yaml, poetry.lock, Cargo.lock policy-specific.
```

**Important:** a leading slash `/dist/` matches only the directory at the **root level** of that `.gitignore`, not `packages/web/dist/` in a monorepo. To ignore across subpackages, craft patterns based on the real tree (e.g., `dist/` without a leading slash, then test) while avoiding accidentally ignoring intentionally versioned `docs/dist/`.

### 5.2. Avoid Overly Broad Patterns

| Risky Pattern | Risk | Replacement |
| --- | --- | --- |
| `*.jar` | Could ignore required `gradle-wrapper.jar` | Specifically ignore `target/`, `build/libs/`; reviewed exceptions |
| `*.json` | Ignores `package.json`, lockfiles, configs | Exclude only generated JSON by folder |
| `*.png` | Ignores test fixtures, documentation | Target output folders; versioned assets use LFS |
| `**/*.yaml` | Drops IaC/configs needing code review | Ignore only build-generated manifests by path |
| `.env*` without exception | Ignores template `.env.example` | Use reviewed `!.env.example` |
| `/build/` | Misses `packages/a/build/` | Design for monorepo layout |
| `*.bin` | Could drop binary fixtures/firmware source | Separate owned folders or LFS |

**Never use `.gitignore` as "secret protection"**: it ignores untracked files only, cannot stop `git add -f`, and never replaces secret scanning, branch restrictions, or token governance.

### 5.3. Verifying Before Committing

```bash
# Are files still tracked by Git despite adding ignore rules?
git ls-files -- 'dist/' 'target/' 'node_modules/'

# See which rule matches a path, even if tracked:
git check-ignore -v --no-index -- 'dist/app.bundle.js'

# See files Git is currently ignoring (output may be large):
git status --ignored --short

# Inspect changes before opening a PR:
git diff -- .gitignore
```

If `git ls-files` still lists binaries, **the files are tracked**; proceed to untracking them with `git rm --cached`.

## 6. Untracking Committed Files While Keeping Local Copies

For build files no longer needing versioning, remove them from the index **in a new commit** without rewriting history.

### 6.1. Controlled Example

Assume `dist/` and `target/` are **100% generated outputs** confirmed by the owner to contain no unique data.

```bash
# First edit .gitignore and review affected files.
git ls-files -- 'dist/' 'target/'
git status --short

# ONLY in a lab branch and after confirming paths:
git rm -r --cached -- dist/ target/

# Inspect staged deletions; local files remain in the current working directory.
git diff --cached --stat
git diff --cached --name-status
git status --short

# Stage ignore file and commit on working branch:
git add .gitignore
git commit -m "Stop tracking generated build outputs"
```

**Do not blindly copy `git rm -r --cached -- dist/ target/` if those folders still contain files worth keeping.** Check `git ls-files` and owners first; if no paths are tracked, `git rm` may report an unmatched pathspec.

### 6.2. Why `--cached` Matters?

- `git rm --cached path`: removes `path` from the **index**, keeping the local working-tree copy.
- `git rm path`: deletes from **both the index and working tree**, risking loss of unbacked-up data.
- Once committed, pushed, and merged via PR, **new clones** will not check out untracked files; other developers pulling may see tracked files removed and need to rebuild.
- `.gitignore` keeps generated files out of subsequent commits **unless someone intentionally force-adds or alters rules**.
- **Historical blobs remain.** This mainly cleans the **current tree/future noise** and does not guarantee remote Git storage decreases.

### 6.3. Distinguishing Three Situations

| Situation | `.gitignore` | `git rm --cached` + commit | Rewrite history |
| --- | --- | --- | --- |
| File never committed | **Sufficient** to ignore | Unnecessary | No |
| Tracked file, want to stop from now on | Insufficient alone | **Right choice** | Not mandatory |
| Large file in long-pushed commits, want gone from all history | Prevents recurrence | Removes current copy only | **Worth evaluating** |
| Secret exposed in Git history | Does not fix leak | Does not revoke secret | Potentially needed after **revoking at issuer** |
| File must be versioned alongside code | Do not ignore | Do not remove | Consider Git LFS via planned migration |

## 7. When Not to Rewrite Git History?

Not every large repo needs a rewrite. Rewriting carries high collaboration costs.

**Prefer not rewriting** when:

- The repo remains within limits and clone times/costs are acceptable.
- Generated files only recently appeared and can be halted via ignore rules and reviews.
- Many open PRs, forks, signed release tags, or CI/reports/artifacts depend on old SHAs.
- Sufficient permissions/ability to freeze development and back up/roll back are lacking.
- Compliance/supply-chain provenance prohibits altering commit IDs arbitrarily.
- Exact offending blobs or referencing refs are still unknown.
- The goal is purely faster CI clones: shallow clones/caching can achieve this **without modifying remote history**.

### 7.1. Choosing the Smallest Intervention

```mermaid
flowchart TD
   A["Repo slow or oversized"] --> B{"Caused only by current untracked outputs?"}
   B -- "Yes" --> IGNORE[".gitignore + valid local cleanup"]
   B -- "No" --> C{"Are generated files currently tracked?"}
   C -- "Yes" --> UNTRACK["git rm --cached + PR"]
   C -- "No/fixed" --> D{"Does history hold large blobs?"}
   D -- "No" --> OTHER["Review clone depth, caches, CI/network"]
   D -- "Yes" --> E{"Is history rewrite necessary and approved?"}
   E -- "No" --> ALT["Keep history; place new artifacts in external storage"]
   E -- "Yes" --> BACKUP["Freeze + mirror backup + trial clone"]
   BACKUP --> CHOOSE{"Keep binary in version control?"}
   CHOOSE -- "Yes" --> LFS["Planned LFS migration"]
   CHOOSE -- "No" --> REWRITE["filter-repo / BFG history cleanup"]
   LFS --> VERIFY["Verify refs, clones, LFS, Bitbucket remote"]
   REWRITE --> VERIFY
```

**A cleaner fix for current performance issues** does not equal scrubbing sensitive history. For **exposed secret** incidents, revoking/rotating credentials is the primary security task; history cleanup is secondary.

## 8. Preparing a Safe History Cleanup

**History rewrite** is not routine housekeeping. It is a **migration** needing an owner, change window, rollback plan, and PR/CI assessment.

### 8.1. Prerequisites That Must PASS Before Rewriting

| Item | Requirement | Evidence |
| --- | --- | --- |
| Owner/approval | Repo owner, release/DevOps owner approve scope | Change ticket and approver |
| Baseline | Remote size, local object size, largest blobs measured | Timestamped metrics |
| Scope | Paths/file types to delete and preserve known | Reviewed list |
| Freeze | Devs and CI bots paused from pushing to relevant refs | Change-window notice / permissions |
| Backup | Independent **mirror backup**, verified refs, stored securely | Hash, backup path, access controls |
| Git LFS | LFS objects also backed up if LFS is used | LFS object inventory/fetch backup |
| Open PRs | PR owners understand impact and have recreation plan | PR IDs / source branch owners |
| Forks/clones | List of clones/automation capable of pushing old history | Communication plan |
| Tags/releases | Refs, signed tags, and downstream SHA dependencies | Release/artifact mapping |
| CI/deploy | Which SHAs jobs run on, pause and restore plan | Run ID, last trusted SHA |
| Policy | Branch restrictions and force-push permissions known | Admin/approver plan |
| Trial | Rewrite **tested on lab clone/repo**, untouched production origin | Before/after metrics & tests |
| Rollback | Abort triggers, rollback owner, restore source known | Written recovery runbook |
| Support | Know when Atlassian Support GC/hidden PR refs are needed | Ticket/escalation owner |

**STOP** if backups are unverified, contributors still hold unpushed work to keep, PR refs/tags are uninventoried, or protected branch rights are missing. Never run `git push --force` just to "see if it works."

### 8.2. Backing Up Git Refs via Mirror Clone

In exercises, **do not and never copy a production repository** into an unapproved environment. On an authorized lab repo:

```bash
# LAB URL; NEVER embed tokens in URLs.
git clone --mirror \
  https://bitbucket.org/acme-lab/checkout-api-training.git \
  checkout-api-training-backup.git

# Mirror is a bare repo. Verify ref inventory, object health, and size.
cd checkout-api-training-backup.git
git show-ref
git count-objects -vH
git fsck --full
```

Then **copy the entire mirror folder to another location** with versioning/backup manifest, restricted access, hashes, and protection policies. **Never run `filter-repo` or BFG directly on your sole backup.** Create a **separate working clone** for testing.

**Crucial:** if the repository already uses Git LFS, a Git mirror **does not automatically carry all LFS object payloads** simply because Git refs are complete. The migration lead must verify backing up the **LFS object store** separately—for example via an LFS-aware client and `git lfs fetch --all` in an authorized environment—and test restoring; never mistake Git pointers for actual image/dataset backups.

### 8.3. Recording Before and After State

```text
Change ID: GIT-SIZE-LAB-142
Workspace / repository:
Source URL (without credentials):
Last stable branch HEAD SHA:
Branch refs count / tag refs count:
Open PRs / release tags / fork owners:
Mirror backup location (restricted):
LFS object backup verified? Yes/No/Not applicable
Before size (Bitbucket UI, time UTC):
Before objects (git count-objects -vH):
Largest historical paths / sizes:
Excluded paths:
Required preserved paths:
Tool/version:
Dry-run clone location:
Lab test verdict:
Planned maintenance window:
Approver / rollback owner:
```

Back up **CI/build/release metadata** as policy requires: SHAs may change post-rewrite, making old commit URLs inaccessible as before.

### 8.4. Why Notify Everyone to Pause Pushes?

While someone rewrites history:

- Another developer may push commits onto the old graph.
- Version-bump bots may write new tags/files.
- Forks may merge old history into new branches.
- Open PRs have bases shifted and diffs break.
- CI webhook triggers may run on invalidated SHAs.

**Do not just send a chat message:** **temporarily restrict push permissions and automated jobs** during the change window per procedure, and plan reopening only after fresh clones pass verification.

## 9. `git-filter-repo`: Removing Unneeded Paths or Blobs from History

**`git-filter-repo`** is a community tool for rewriting Git history; Atlassian has a KB recommending it when identically named files exist across multiple folders or when deleting **a specific path**. Rewriting breaks SHAs, tags, refs, and branches. Use backups, sandboxes, and vetted tool versions.

### 9.1. Scoping Deletions by Path, Not Guesswork

Suppose the lab repo has:

```text
checkout-api-training/
├── src/
├── docs/
│   └── build-notes.md          (keep)
├── target/
│   └── checkout.jar            (generated)
├── dist/
│   └── bundle.js               (generated)
├── fixtures/
│   └── reference-image.png     (keep)
└── .gitignore
```

Requirement: **remove history of `target/` and `dist/` at repo root**, keeping `docs/` and `fixtures/`. Do not run `--strip-blobs-bigger-than 10M` if valid test fixtures >10 MB must stay; size thresholds affect legitimate files too.

### 9.2. Example Run Only on a LAB Rewrite Clone

```bash
# BEFORE USE: clean lab clone, separate backup, understand repo structure.
# Run inside a clone dedicated ONLY to REWRITE, never on the backup.
# THIS COMMAND DESTROYS GIT HISTORY OF THE CURRENT CLONE:
git filter-repo \
  --path target/ \
  --path dist/ \
  --invert-paths
```

- `--path target/` and `--path dist/` specify paths to remove.
- `--invert-paths` means **keep everything except these paths**.
- Accidentally omitting `--invert-paths` leaves **only** the listed paths in history—an extreme hazard.
- Paths are evaluated **from repo root**; check historical renamed paths (`target-old/`, `out/`).
- All affected commits are rewritten, changing SHAs; tags/signatures may break.
- `git-filter-repo` includes a **fresh-clone safety check** and may **remove remote `origin`** by default post-rewrite to prevent accidental pushes. Do not pass `--force` to bypass safety checks without understanding why it stopped.

### 9.3. Inspecting Results in the Rewrite Clone

```bash
# Read-only post-rewrite checks inside the LAB CLONE:
git show-ref
git count-objects -vH
git fsck --full

# Check whether history still mentions removed paths:
git log --all --name-only --format= -- target/ dist/

# Does HEAD still retain required source?
git ls-tree -r --name-only HEAD
```

Expect `git log ... -- target/ dist/` to show none of those files in **rewritten refs**. Yet **do not** treat one empty command output as sole proof: check all branches/tags, renamed paths, commit/author identities, git notes, trees, and tests.

### 9.4. If Deleting Only by Size Threshold

`git-filter-repo` supports **stripping large blobs** (see tool manual), though caution is required:

- Filtering by size can delete legitimate data of matching size.
- If any branch still references a large blob, inspect full history.
- Do not set the threshold right at Bitbucket's 100 MB push limit without auditing what those files do.
- Use `--analyze` reports to pick exact paths/IDs, then test rewriting in a lab.

**Recommended approach for generated directories:** path-based rewrite using a reviewed list, rather than blanket blob-size deletion.

### 9.5. Choosing `git-filter-repo` When Filenames Collide

Example:

```text
generated/preview.png      (remove from history)
tests/fixtures/preview.png (keep)
docs/preview.png           (keep)
```

Basename-oriented tools like BFG `--delete-files preview.png` can delete outside intended scope. With `git-filter-repo --path generated/preview.png --invert-paths`, targeting is exact. Always inspect rename history and sibling folders before rewriting.

Sources: [How to remove a file from history when multiple files share a name](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-a-file-from-the-repository-history-when-there-are-multiple-files-with-the-same-name/), [git-filter-repo manual](https://github.com/newren/git-filter-repo/blob/main/Documentation/git-filter-repo.txt).

## 10. BFG Repo-Cleaner: Removing Large Files or Basename Groups

Atlassian provides **BFG Repo-Cleaner** instructions for shrinking repositories and LFS migration. BFG is a **third-party tool**, and Atlassian explicitly states **it does not directly support** this tool; operators bear responsibility for backups and rewrite impacts.

### 10.1. Example on a Dedicated Lab Clone

```bash
# Java + approved BFG installed; DO NOT run on production.
# Run from the parent directory of a MIRROR CLONE DEDICATED TO REWRITE:
java -jar bfg.jar --strip-blobs-bigger-than 100M \
  checkout-api-training-rewrite.git
```

This illustrates a **100 MB** blob size threshold. With BFG, **the latest commit/HEAD may be protected** by default; if heavy binaries remain in the tip tree, remove them from the current tree via normal workflow first rather than assuming BFG will delete them.

BFG also supports basename deletion (`--delete-files`). Exercise extreme care with identically named files across folders. Use `git-filter-repo` when targeting exact paths/path groups.

### 10.2. Why Reflogs/GC Need Attention After BFG?

Rewriting commits can leave old objects uncollected due to local refs/reflogs. Once **backups and lab rewrites are verified**, Atlassian docs describe cleanup commands:

```bash
# ONLY FOR LAB REWRITE COPY AFTER BACKUP; this prunes old objects.
git reflog expire --expire=now --all
git gc --prune=now
```

**Never run `git gc --prune=now` on your only backup** or a checkout holding historical evidence. Local `git gc` **does not run GC on Bitbucket Cloud remotes**. Avoid `--aggressive` by default unless needed; it incurs heavy CPU/disk cost.

### 10.3. Comparing BFG vs. `filter-repo`

| Criterion | BFG Repo-Cleaner | `git-filter-repo` |
| --- | --- | --- |
| Best suited for | Removing large blobs by size/basename, LFS migration workflow | Filtering paths/globs/regex, renames, history analysis |
| Environment needs | Java + BFG JAR | Git + `git-filter-repo` tool (installed per docs) |
| Pre-analysis | Combine external Git commands/scripts | Built-in `git filter-repo --analyze` |
| Latest commit | May be protected; clean current tree first | Depends on filter options; verify tip tree |
| History impact | Rewrites, changes SHAs | Rewrites, changes SHAs |
| Remote outcome | Still needs Bitbucket refs/GC handling | Still needs Bitbucket refs/GC handling |
| Support scope | Third-party; Atlassian docs include disclaimer | Third-party; Atlassian has usage KB |
| Advice | Lab + backup + scope review | Lab + backup + scope review |

**Do not run both tools sequentially on one clone** and guess which caused changes; create separate lab clones and log exact commands/versions per test.

## 11. Git LFS: Moving Essential Binaries Out of Git Object History

**Git Large File Storage** keeps **text pointers** in Git and stores binary contents in a **separate LFS object store**. LFS suits cases requiring **per-commit binary versioning** without placing every heavy binary revision inside Git packfiles.

### 11.1. LFS Tracking Example for New Files

```bash
# In a LAB REPOSITORY with Git LFS client:
git lfs install --local

# Select EXACT file types needing versioning:
git lfs track "*.psd"
git lfs track "tests/fixtures/*.mp4"

# Rules are written into .gitattributes.
git diff -- .gitattributes
git lfs track
git add .gitattributes
git commit -m "Track selected large binary assets with Git LFS"
```

When a **new** matching file is subsequently added/committed, the Git LFS clean filter replaces the binary with a pointer in Git:

```text
version https://git-lfs.github.com/spec/v1
oid sha256:0123456789abcdef...    (abbreviated example, not a real hash)
size 34567890
```

`oid` is the hash of the LFS object content and `size` is the content size, distinct from the pointer text size. Developer/CI clones generally need Git LFS installed and able to download LFS objects; receiving only pointers without payloads causes tests/builds to fail.

### 11.2. What `git lfs track` Does NOT Do

`git lfs track "*.psd"` **only configures handling for new files or files properly re-added**, without converting **all prior commits** to LFS. If a 1 GB PSD was committed in 2024, full clones can still fetch old Git blobs.

Per [Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/), converting large files **already in history** requires a **history-rewriting** tool.

### 11.3. `git lfs migrate import` for History (LAB ONLY)

Atlassian provides a KB using `git lfs migrate import` instead of BFG, particularly when BFG hits memory/buffer errors on large repositories.

```bash
# DEDICATED LAB REWRITE CLONE + VERIFIED BACKUP:
# WARNING: WILL REWRITE HISTORY and change commit SHAs.
git lfs migrate info --everything
git lfs migrate import \
  --include="*.psd,*.mp4" \
  --everything
```

- `--include` is an **owner-approved pattern list**; never use `*` to convert source code.
- `--everything` processes a broad ref scope (branches/tags visible to the client); understand impact and pause writes.
- Rewriting **does not delete previously uploaded external LFS objects**; storage accounting is separate.
- Test with another clone: `git lfs ls-files`, download LFS contents, build/test, and verify Git packfiles shrank.
- Before pushing rewritten Git refs, ensure LFS objects upload properly via appropriate client/permissions, otherwise fresh clones have pointers that fail to download payloads.
- Never run on the **sole** mirror backup or on a production repo without a maintenance window.

Source: [Moving Git Large Files to Git LFS in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/).

### 11.4. Git LFS Is Not Unlimited Free Storage

Atlassian enforces **separate Git LFS storage allowances per plan**. [Storage policy for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) lists reference levels of **Free 1 GB, Standard 5 GB, Premium 10 GB** for Git LFS with capacity add-ons. **Do not add the Git LFS allowance into the 4 GB Git repository hard limit.**

Operational notes:

- Account for **historical binary versions** when estimating LFS migrations.
- Check LFS quota in workspace/repository UI and active billing plan, **not only checked-out binary sizes**.
- Git LFS requires permitted endpoints/network/tokens; runners/cloud CI may need proxies/custom CAs.
- Remote LFS object cleanup must follow official docs: **deleting an LFS object remotely can render old Git pointers unfetchable**, breaking history recovery.
- LFS has limits/client compatibility constraints; do not replace object stores for arbitrary datasets/backups.

### 11.5. Comparing Git LFS vs. Artifact/Registry Storage

| Need | Choose | Why |
| --- | --- | --- |
| Image fixture changing alongside source commits | **Git LFS** | Commit pointers link versions |
| JAR built by CI per commit | **Pipelines artifacts or package registry** | Reproducible/release versions, no Git history needed |
| Deployable Docker image | **Container registry** | Digests/tags, pull/deploy, registry policies |
| Huge dataset independent of source | **Object storage** | IAM, lifecycle, capacity, and cost controlled separately |
| Standard JavaScript/Java/Python source | **Regular Git** | Valuable text diffs/reviews |
| `node_modules` dependency cache | **Ignore + CI cache** | Needs no versioning |
| DB backup containing real data | **Dedicated backup/object store** | Encryption, retention, restore testing |
| Product release needing reproducibility | Package registry + SHA/digest/SBOM metadata | Controlled artifact distribution |

**Packages** differ from **Git LFS**: Packages manage versioned artifacts via registry protocols rather than replacing Git pointer semantics for binary fixtures. For Bitbucket Cloud Packages, verify Standard/Premium plan eligibility, organization linking, and separate quotas per documentation.

## 12. Pushing Post-Rewrite: No Safe One-Liner for Every Repo

**Why not present `git push --mirror --force` as a "default final step"?** Because it can overwrite/delete remote refs per mirror state; hosted providers keep special refs; branch restrictions/CI/deployments/PRs can be disrupted. Authorized personnel must design the procedure per repo.

### 12.1. Before Pushing

1. **Confirm the freeze remains active** and no user/bot pushed old refs.
2. Compare before/after branch/tag lists; verify **kept content** and removed object history.
3. Build/test on a **checked-out copy of the new history**, not solely inside a bare clone.
4. If using LFS, verify **all needed LFS payloads** are backed up and the remote can receive them.
5. Check signed tags/commits, branch rules, merge checks, open PRs, webhook triggers, CI status mappings, and release SHAs.
6. Confirm permissions and an **approved change-window exception** if protected branches block force pushes.
7. Have an independent approver and rollback owner ready.
8. For repos with hidden PR refs or near 4 GB, **contact Atlassian Support first** to understand GC/storage accounting.
9. Prepare user communications for fresh clones and old SHA mappings.
10. **Do not** push using overly broad Admin credentials beyond needed scope.

### 12.2. Described Order, Not Blind Execution

```text
THE STEPS BELOW ARE CHANGE-DESIGN ORDERING ONLY:
- Push rewritten branches confirmed in the change plan.
- Push updated tags in a controlled manner.
- Do not mirror-delete unassessed refs.
- If remote policy blocks force updates, stop and involve repo admins
  per approved exception; never silently disable safeguards.
- Test a fresh clone from Bitbucket after pushing.
- Verify CI statuses, PR diffs, release tags, and LFS payloads.
- Only then reopen team push permissions.
```

Atlassian KBs show `git push --force` after BFG as an **illustration of a backed-up, frozen workflow**, not a universally safe command. Real multi-ref repos must follow a specific change plan.

### 12.3. Why Fresh Clones Are Usually Mandatory?

Every commit after the rewrite point has a **new SHA**. Developers' old clones still retain:

- Local branches built on the old graph.
- Reflogs and old unreachable objects.
- Old pull request refs, local tags, or commit SHAs.
- Scripts/CI caches referencing old history.

If developers pull/merge/push from old clones, **old history can be pushed back to the remote**. You must:

1. Announce "do not merge old branches directly."
2. Close/recreate open PRs on new source SHAs and re-review diffs.
3. **Fresh clone** once migration completes and LFS downloads work.
4. Cherry-pick/rebase **still-needed changes** per verified plan without bringing back removed blobs.
5. Update CI/bot clones, release references, signed tags, and deployment manifests.
6. Reconcile old→new SHA mappings for audit when permitted.

### 12.4. Signatures and Provenance Are Affected

Rewriting Git commits changes hashes because commit contents/parents differ. Consequences:

- Prior commit/tag signatures fail verification.
- Build statuses/Code Insights attached to **old SHAs** do not auto-transfer to new SHAs.
- Release notes linking old commits may break.
- Built artifacts have provenance pointing to old SHAs; decide whether to rebuild/re-sign or archive audit mappings.
- PR merge checks, code owner approvals, and protected branch policies must be re-validated on new refs.

**Never rewrite sensitive history and silently treat all prior approvals as carried over to the new graph.** Re-verification needs owners and evidence.

## 13. Bitbucket Cloud: Why Clean Git History Might Not Shrink Remote Size?

This is the **single biggest difference** between cleaning a local Git clone and cleaning a repository **with pull requests on Bitbucket Cloud**.

### 13.1. Hidden Refs Retain Merged Pull Request History

Per [Maintain a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/) and [Use BFG to migrate to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/):

- Bitbucket Cloud may retain **references to old commits** invisible in normal local clones.
- These internal refs preserve **diffs of merged pull requests**.
- After developers rewrite visible branches/tags, the server can still hold **old objects reachable** via hidden PR refs.
- Consequently, **local `.git` size can drop** markedly while **Bitbucket UI remote size does not drop proportionally**.
- Atlassian Support may need to identify and clean **server-side references/garbage collection**.
- Deleting refs preserving PR history can **lose historical PR diff data**. Confirm acceptable data loss and approvers before asking Support.

**Never equate "local Git history rewrite succeeded" with "all remote Git objects were purged from Bitbucket Cloud."**

### 13.2. Local ↔ Remote Reconciliation Process

| Step | What to Verify | Owner |
| --- | --- | --- |
| 1 | Branch/tag refs in rewrite clone match scope | Git maintainer |
| 2 | Large blobs no longer reachable in rewritten refs | Git maintainer |
| 3 | LFS payloads (if migrated) pull cleanly via fresh client | CI/LFS owner |
| 4 | Rewritten branches/tags pushed per change plan | Repo Admin/maintainer |
| 5 | Fresh clone from Bitbucket receives updated history | Independent developer |
| 6 | CI builds/scans and PR reviews work | CI/reviewer owner |
| 7 | Repo size in Bitbucket UI over time | Workspace/Repo Admin |
| 8 | If remote size stays high, inspect hidden refs/GC | Atlassian Support with Admin |
| 9 | Impact on historical PR diffs approved | Governance/release owner |
| 10 | Logs/tickets confirm outcomes and final metrics | Incident/change owner |

### 13.3. Local Git Garbage Collection vs. Server GC

```text
Local rewrite clone:
  git filter-repo / BFG / git lfs migrate
  -> remove old refs/reflogs
  -> git gc (LOCAL)
  -> git count-objects size-pack decreases

Bitbucket Cloud remote:
  rewritten branches/tags pushed
  -> server may still hold hidden PR refs
  -> old objects stay reachable from hidden refs
  -> remote reported size may barely change
  -> needs Support to assess GC/refs, risking historic PR diffs
```

Atlassian notes some **automatic garbage collection** cases after undoing over-limit pushes or when repositories remain at high usage post-rewrite. Still, this mechanism **does not guarantee** all targeted hidden references are purged; some cases require **Support to run GC**. Never run `git gc` on a developer machine and assume server-side cleanup occurred.

### 13.4. When to Contact Atlassian Support?

- Rewrote properly and **fresh clone measures small**, yet Bitbucket reported size remains high.
- Server rejects pushes due to the **4 GB repository limit** despite local blob removal.
- Old PR diffs, hidden refs, or recovery questions need verification.
- Need to evaluate which PR history would be lost if internal refs are removed.
- Storage/LFS accounting discrepancies post-migration.
- Branch policies/protected refs block transition despite an approved change window.

Submit a ticket with **complete info and zero secrets**:

```text
Workspace/repository URL:
Bitbucket plan:
Repo size BEFORE and AFTER (UI + UTC timestamps):
Local mirror size before/after via git count-objects -vH:
History rewrite method and tool version:
Paths/blob size categories removed (redact sensitive filenames):
Whether LFS migrate was performed:
Branch/tag count, existing PR history:
Outcome of fresh clone and git fsck:
Exact push/GC errors (sanitized):
Business constraints regarding loss of historical PR diffs:
Approval and maintenance window:
```

Atlassian Support **cannot guarantee** recovering all PR metadata if the organization elects to delete refs; understand the trade-off beforehand.

### 13.5. Old Data Can Still Exist Off-Server

Even once Bitbucket Cloud cleans Git objects:

- Developers may hold **old clones**.
- Forks, mirrors, CI caches, or backup services may keep old history.
- Partners who fetched source may retain copies.
- Artifacts, package registries, or deployment images may contain binaries.
- For exposed secrets, attackers may have already copied values.

Therefore, **rewrite + remote GC is not a recall technology for all copies**, and never replaces revoking secrets at the issuer. Hard deletions require data-retention/privacy review per policy.

## 14. Optimizing Bitbucket Pipelines Without Stuffing Build Outputs into Git

The right goal is a **lean** source repository while CI retains sufficient outputs for testing, releases, and incident debugging.

### 14.1. Roles of Git, Cache, Artifacts, and Registries

| Data | Where It Belongs? | Retention/Conditions |
| --- | --- | --- |
| `package.json`, lockfiles, `pom.xml`, source/tests | Git | Reviewed source history |
| `node_modules/`, dependency downloads | CI cache/local build | Cache is expendable, must be rebuildable |
| `dist/` after `npm run build` | Per-run Pipelines artifact | Shared across steps, limited retention |
| JUnit XML, coverage | Test-report artifacts / Code Insights | Retained per review/audit policy |
| Release ZIP/JAR/Wheel/NPM | Packages/artifact registry | Versioning, permissions, retention |
| Container images | Container registry | Immutable digests, policy scans |
| Large binary fixtures needing code-coupled versioning | Git LFS | Separate quota and LFS client availability |
| Database dumps/prod backups | Backup/object store | Encryption, IAM, immutable backups, retention |

**Pipelines artifacts are not Git storage.** Uploading artifacts lets subsequent steps or authorized users fetch build outputs; do not turn artifacts into Git-versioned files. Conversely, Git LFS pointers do not replace package manager protocols or release registries.

### 14.2. Node.js Pipeline Example Without Committing Build Folders

Assume a lab repo has `package-lock.json` and npm scripts `test` and `build`; apply the template only after confirming the Node version and inspecting `bitbucket-pipelines.yml`:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Test source without tracking dist
          caches:
            - node
          script:
            - npm ci
            - npm test
            - npm run build
            # Verify generated output is NOT tracked by Git.
            - |
              if [ -n "$(git ls-files -- 'dist/' 'node_modules/')" ]; then
                echo "Generated files are tracked; fix .gitignore/index" >&2
                exit 1
              fi
          artifacts:
            upload:
              - name: build-output
                type: shared
                paths:
                  - dist/**

  branches:
    main:
      - step:
          name: Build release candidate
          caches:
            - node
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            upload:
              - name: build-output
                type: shared
                paths:
                  - dist/**
```

**Condition notes:**

- `npm ci` requires a lockfile; substitute appropriate commands for Java/Python repos.
- `git ls-files` checks **tracking at current HEAD/index**, **not historical JARs removed earlier**.
- `dist/**` is an illustrative artifact path; real files must exist, and patterns/artifact permissions need verification.
- Dependency caches **do not replace lockfiles** and are not trusted release sources.
- On Pipelines, steps start from a Git checkout; never commit build folders into the repo just so the next step can read them—use artifacts/shared mechanisms.
- Never place production secrets/configs, token files, or private keys into artifacts.
- One green build does not prove remote repository size shrank; the two metrics are independent.

### 14.3. Why Not Commit Coverage or Compiled Code?

- Tests/coverage regenerate from commits and tool versions; committing outputs adds diff noise to every code edit.
- Generated outputs can vary by OS, timestamp, and tool version, causing unreadable merge conflicts.
- Binaries diff poorly and compress poorly across versions in Git.
- Security scanners waste time processing generated code, producing duplicate findings.
- Reviewers lose focus on real source.
- Committing JAR/ZIPs risks **source-artifact mismatch**; artifact registries should hold SHAs/build metadata.

Still, **exceptions exist**: static-site repositories or SDKs requiring committed generated client code. If outputs are intentionally versioned for consumers, document rationale, owner, regeneration script, and size policy; never untrack mechanically.

### 14.4. When Pipelines or Runners Need Faster Clones

Sometimes the bottleneck is **clone strategy**, not repo history:

- Use an appropriate **shallow clone depth** when jobs only need HEAD, after confirming tools do not need full history (Sonar analysis, release versioning, and changelogs may need older commits).
- For submodules, inspect `submodules`/auth/clone depth/paths separately.
- Cache dependencies or Docker layers per runner type while avoiding caching secrets.
- Avoid downloading huge data in every job when trusted artifacts/caches exist.
- Git LFS downloads payloads on checkout/smudge; jobs not needing binaries can use selective LFS strategies, **while jobs needing real files must fetch them fully**.
- Measure performance on the **same runner/network/Git version** before and after for fair comparison.

**Shallow clones reduce what one client downloads; they do not shrink repository storage on Bitbucket Cloud.**

## 15. Preventing Generated Files from Returning: Policies and Automation

### 15.1. Three Layers of Defense

1. **Developer side:** `.gitignore`, code review, and pre-commit hooks or IDE hygiene.
2. **Pull request side:** CI checks catching tracked generated files and reviewers verifying exceptions.
3. **Bitbucket settings side:** **Block pushes with files over 100 MB** (enabled by default per docs), branch restrictions, merge checks, and code owners per plan.

Hooks in `.git/hooks` are **local** and are not distributed automatically on clone; every contributor must install them via scripts/hook managers if adopted. Never treat local pre-commit hooks as unbypassable controls. **CI + branch restrictions/required merge checks** provide centralized enforcement.

### 15.2. Read-Only CI Check for Tracked Outputs

```bash
#!/usr/bin/env bash
set -eu

# Run on LAB checkout; deletes nothing.
tracked="$(git ls-files -- 'dist/' 'target/' 'node_modules/' 'coverage/')"
if [ -n "$tracked" ]; then
  echo "Generated build/cache output is tracked in Git:" >&2
  printf '%s\n' "$tracked" >&2
  echo "Review .gitignore and git rm --cached on a feature branch." >&2
  exit 1
fi

echo "Tracked-output policy passed."
```

This suits **repos with clearly defined generated directories**. In monorepos, adjust pathspecs for subprojects and avoid false positives on intentionally versioned outputs.

**Never auto-run `git rm -r` inside CI** upon finding tracked files: CI should **fail with feedback** so developers/owners evaluate and fix via PR.

### 15.3. Commit-Stage Size Checks

A pre-commit policy can block large non-LFS blobs. Design considerations:

- Check only files **added/modified in the commit**, avoiding scanning untracked `node_modules`.
- Use **Git index blob size** (e.g., `git cat-file -s :<path>`) to measure actual staged content.
- Pick thresholds per repository and file type: 10 MB, 20 MB, etc., are **illustrative internal conventions**, distinct from Bitbucket's 100 MB limit.
- Maintain an owner-reviewed allowlist for test fixtures/legitimate binaries.
- If large files need versioning, guide toward Git LFS and LFS quotas.
- Block high-risk filenames/extensions by policy, without relying **solely on extensions**.
- For secrets, use **dedicated secret scanning**; size gates are not security scanners.

### 15.4. Example Staged File Size Check for Local Hooks

**Reference code for review**, not auto-installed and not run on real repositories in W2. Requires Python 3 and Git, executed at repo root; sends no output externally.

```python
#!/usr/bin/env python3
"""Reject added/modified staged Git blobs larger than a training limit."""
import subprocess
import sys

LIMIT_MIB = 20  # Example policy; NOT Bitbucket's 100 MB push block.
LIMIT = LIMIT_MIB * 1024 * 1024

paths = subprocess.check_output(
    ["git", "diff", "--cached", "--name-only", "-z",
     "--diff-filter=ACMR"]
).split(b"\0")

violations = []
for raw in paths:
    if not raw:
        continue
    path = raw.decode("utf-8", errors="surrogateescape")

    # Prefer staged blob over working-tree file; handles renamed paths.
    result = subprocess.run(
        ["git", "cat-file", "-s", ":" + path],
        text=True, capture_output=True
    )
    if result.returncode != 0:
        # Never silently pass unreadable or unexpectedly missing blobs.
        print("Cannot inspect staged file:", repr(path), file=sys.stderr)
        sys.exit(2)

    size = int(result.stdout.strip())
    if size > LIMIT:
        violations.append((path, size))

for path, size in violations:
    print(
        f"File exceeds {LIMIT_MIB} MiB: {path!r} ({size} bytes)",
        file=sys.stderr,
    )
if violations:
    print("Use LFS or artifact storage after team review.", file=sys.stderr)
    sys.exit(1)

print("Staged file size check passed.")
```

**Limitations:**

- Sample code needing extra tests for **Git submodules, unusual filenames, and index entries**. Do not assume it handles every Git edge case.
- Once converted to LFS, the staged Git blob is just a **pointer**; LFS object sizes require separate LFS policy controls.
- Avoid hard-coding one threshold for every repository in the company.
- Local hooks can be skipped by users, requiring CI/server enforcement commensurate with risk.
- Never print tokens to stdout or read file contents unnecessarily.

### 15.5. Code Review and Ownership

Teams should ask reviewers to watch for these changes:

| PR Signal | Questions for the Author |
| --- | --- |
| Thousands of new files | Are these caches/dependencies/generated outputs? |
| Large binary blob | Source asset or artifact? Does it belong in LFS? |
| Huge `package-lock.json` diff | Valid dependency update, did scanners run? |
| `dist/` committed | Is there a deliberate versioned-dist goal? |
| `*.jar` in `target/` | CI artifact or genuine Gradle wrapper? |
| `.gitignore` loosened | Could it allow secrets/caches into source? |
| `.gitattributes` changing LFS tracking | Do others have Git LFS? Quota and client support? |
| New `git-lfs pointer` | Do LFS object uploads and actual downloads work? |
| `*.sql.gz` or data dump | Sensitive data? Backup policy and remediation? |
| Any `.env` file | Was a secret exposed? Needs revocation? |

Use code owners for `.gitignore`, `.gitattributes`, `bitbucket-pipelines.yml`, and release scripts per Bitbucket Cloud capabilities. Never treat `.gitignore` as a substitute for permissions or retention.

## 16. Case Study: Java/Node.js Repository Bloated by Committed Outputs

### 16.1. Hypothetical Context

The Commerce team uses Bitbucket Cloud repository `checkout-api-training`, containing:

- Java backend producing `target/checkout-api.jar`.
- Node.js frontend producing `dist/app.js` and `node_modules/`.
- Two binary test fixtures `tests/fixtures/sample-video.mp4` requiring source-coupled versioning.
- Git tags `v1.0.0` to `v1.5.0`, merged PRs, several forks, and Jenkins clones.
- Source code is around **30 MB**; Bitbucket UI reports repository size **3.2 GB**.
- Pre-cleanup CI clone takes ~110 seconds on a controlled lab runner.

**All figures and resources here are simulated data, not real measurements.**

### 16.2. Investigation

```text
Repo size reported by Bitbucket UI: 3.2 GB
Local mirror size-pack: 2.9 GiB
Largest historical objects:
  target/checkout-api.jar versions ~ 1.3 GB total
  dist/*.js generated snapshots ~ 0.8 GB
  node_modules/ historical files ~ 0.7 GB
  tests/fixtures/*.mp4 valid fixtures ~ 0.3 GB
  Misc Git history ~ 0.1 GB

Business requirement:
  - JAR and dist are rebuilt/released via Packages/CI artifacts.
  - node_modules must never enter Git again.
  - MP4 fixture must remain versioned -> Git LFS candidate.
  - Existing release tags and PR history require owner approval.
```

**Totals merely illustrate breakdown.** Git pack compression/deduplication, LFS pointers, and Bitbucket hidden refs mean individual category estimates do not sum directly to reported size.

### 16.3. Choosing Actions per Data Type

| Data | Decision | Reason |
| --- | --- | --- |
| `target/` | `.gitignore` + `git rm --cached`; consider full history rewrite | Generated JAR, distributed via registry |
| `dist/` | `.gitignore`, untrack; CI artifact | Frontend output is rebuildable |
| `node_modules/` | Ignore/untrack, CI cache | Dependency copies should regenerate from lockfile |
| `tests/fixtures/*.mp4` | Planned LFS tracking/migration | Valuable commit-linked test binary |
| Source and lockfiles | Keep in regular Git | Reviewable, reproducible builds |
| Release JAR artifact | Packages/artifact registry | Versioned, permissioned, with retention |

### 16.4. Implementation Plan

**Phase 1 — Prevention, no rewrite:**

1. Developer opens a PR updating `.gitignore` and untracking confirmed outputs via `git rm --cached`.
2. Reviewer inspects staged deletions, ensuring no source/fixtures are deleted.
3. CI builds/tests and confirms zero generated files in `git ls-files`.
4. Merge per branch restrictions and checks; measure noise and CI performance.
5. Evaluate whether this already meets operational needs.

**Phase 2 — History migration if genuinely needed:**

1. Repository owner and governance approve downtime/rewrite, verify PRs/tags/consumers.
2. Freeze pushes, create mirror backup and LFS object backup.
3. Test `git-filter-repo` removing `target/`, `dist/`, `node_modules/` on a **lab clone**.
4. For fixtures needing versioning, test `git lfs migrate import` on a **separate lab clone** or integrate into **one tested rewrite plan**; never run unverified command chains directly on origin.
5. Verify source remains, branches/tags match, LFS downloads, Git fsck passes, builds/tests pass.
6. Review old→new commit mappings and PR/CI/release impacts.
7. Push rewritten refs **per authorized plan with rollback**, no blind mirror push.
8. Fresh clone; check binary/CI/PR/release integrity.
9. Compare remote reported size; if still high, contact Support on server GC/hidden PR refs and approve PR history impact.
10. Developers/Jenkins/automation **fresh clone**, never merging old history back.

### 16.5. Before and After Metrics (Simulated)

| Metric | Before | After (Simulated) | Interpretation |
| --- | ---: | ---: | --- |
| Git objects on mirror | 2.9 GiB | 0.6 GiB | **Local refs/objects only** |
| Bitbucket Cloud reported size | 3.2 GB | 3.0 GB right after push | Hidden refs/GC pending; do not treat as definite failure |
| Bitbucket Cloud reported size post Support/GC | 3.0 GB | 0.9 GB | **Simulated**, depends on refs and server |
| Git LFS storage | 0 GB | 0.5 GB | Separate quota/billing |
| Pipelines clone on same runner | 110 s | 45 s | Example result; measure across multiple real runs |
| Tracked generated outputs | Thousands of files | 0 | Verified by CI check |
| Unit/integration tests | PASS | PASS | Mandatory before/after |
| Artifact digest/version | Recorded | Reconciled | Prevents release drift |

This is **not a guaranteed benchmark**; real figures vary by network, remote GC, runner, Git pack compression, and LFS choices.

### 16.6. Abort Criteria

- Mirror backup lacks complete LFS payloads or fails restore.
- BFG/filter-repo accidentally deleted fixtures, wrappers, or configs.
- LFS quota is insufficient for all historical versions.
- An active PR has unrecoverable review state lacking owner sign-off.
- Signed release tags/certifications forbid changing SHAs.
- Fresh clones fail to download LFS content or tests fail.
- Workers/bots keep pushing old graph during the maintenance window.
- Bitbucket remote blocks pushes/branch rules; work with admin/Support rather than bypassing.
- Business requires retaining PR history that Support cleanup might delete.

**Case study conclusion:** Measure **the right data layer**, keep generated outputs out of Git going forward, and rewrite only when benefits justify history-change risks.

## 17. Common Troubleshooting Matrix

| Symptom | Possible Cause | Inspection/Fix |
| --- | --- | --- |
| Edited `.gitignore` yet `dist/` still appears in `git status` as tracked modifications | File already tracked | `git ls-files`, after review run `git rm --cached` |
| `git check-ignore` prints no path | Path is tracked so skipped by default | Add `--no-index`; inspect rules/negations |
| `.gitignore` ignores lockfiles too | Overly broad pattern | Remove ignore, scope to generated paths only |
| Repo still huge after `git rm --cached` | Historical blobs remain reachable | Evaluate history rewrite; never promise instant size drop |
| Ran local `git gc` yet Bitbucket size stays high | Local GC is not remote GC | Check hidden PR refs/Support |
| `git count-objects` differs from Bitbucket UI | Refs/packs/LFS/hidden PR refs differ | Compare mirror, UI, and measurement scope |
| Build files in `packages/a/dist` stay tracked | `/dist/` ignores root only | Adjust path patterns for monorepo |
| CI re-commits `target/*.jar` | Tool/script uses `git add -f` or wrong pattern | Audit YAML/scripts and CI gate |
| `git rm --cached` removes outputs from new clones | Commit deleted path from tree | CI rebuilds or pulls artifacts |
| `git rm` deleted files locally | Forgot `--cached` | Restore from backup/commit if valid; stop before further loss |
| Test binary lost | Cleaned by extension instead of classification | Restore fixture, use LFS if appropriate |
| Git LFS tracking enabled yet Git size stays high | Old history unmigrated | Approved `git lfs migrate`/BFG history rewrite |
| LFS checkout leaves pointer text only | Missing LFS client/network/token/objects | `git lfs env`, `git lfs ls-files`, fetch/pull with valid client |
| LFS remote storage full | Plan quota or migrating historical versions | Check allowance/billing, narrow scope |
| 5 GB binary upload fails | Current LFS upload limit or transport | Check docs/client/version; consider object store |
| BFG skips large blob in HEAD | Latest commit protection | Remove from current tree pre-rewrite, check tool output |
| BFG deletes multiple identically named files | Basename filtering | Use path-specific `filter-repo` |
| `filter-repo` refuses: not a fresh clone | Safety check | Create fresh clone from backup; do not force blindly |
| `filter-repo` drops remote `origin` | Default removal of origin | Safety behavior; verify remote config per plan first |
| `filter-repo` deleted all source, kept outputs only | Forgot `--invert-paths` | **Stop**, discard test clone; restore backup, fix command |
| `git push` rejected non-fast-forward | Rewrite changed SHAs | Only authorized admins force-update per plan; never push recklessly |
| Branch restriction blocks force push | Protected branch | Halt, use approved change window |
| Bitbucket errors over 4 GB | Server repository cap | Follow undo latest push or Support docs; do not retry blindly |
| `fatal: pack exceeds maximum allowed size` | Push pack too big | Split unrelated large edits, use LFS/artifacts; check docs |
| PR diffs/history gone after cleanup | Hidden PR refs removed | Reconcile with governance plan/Support and backup |
| Signed tag/commit verification fails | SHAs/tags rewritten | Re-sign/re-release per policy; keep mapping |
| Build status missing on commits | Old SHAs differ from new SHAs | Trigger new CI on exact commits/refs |
| Old clone re-bloats repo | Old history merged/pushed back | Fresh-clone all consumers, never merge old graph |
| Migrated to LFS, container size unchanged | CI still builds/downloads binaries elsewhere | Measure Git vs. LFS vs. Docker/CI separately |
| Local `git fsck` passes yet remote size high | Integrity differs from garbage collection | Separate verification from accounting |
| Post-cleanup `git lfs fetch` errors 403 | Credentials/repo LFS policy | Check scopes, permissions, LFS endpoint |
| Remote LFS object deleted while pointer stays | Remote LFS deletion leaves Git pointer intact | Restore LFS backup if available; never delete casually |
| Generated outputs still in PR diffs | Tracked outputs not removed on right branch | Reviewer checks staging and HEAD |
| Binary release dropped from Git, deploy fails | Consumers rely on old path | Move artifact to registry and update pipeline/release manifest |
| Shallow clone shrinks download yet remote size unchanged | Shallow optimizes clients only | Use storage migration if needed |
| Once-committed secret still accessible in fork | Rewrite does not revoke external copies | Revoke at issuer, handle forks/remotes/Support per policy |
| Huge repo without obvious large binaries | Git refs, caches, imported history, other branches | Analyze full history/remote refs before modifying |

### 17.1. Isolating the Layer Before Picking Commands

```mermaid
flowchart TD
    FAIL["Repo/CI slow or push error"] --> SIZE{"Is Bitbucket reported Git size high?"}
    SIZE -- "No" --> CI["Optimize clone depth, cache, network"]
    SIZE -- "Yes" --> NOW{"Tracked outputs in current HEAD?"}
    NOW -- "Yes" --> CUR["Fix ignore/index via PR"]
    NOW -- "No/fixed" --> HIST{"Historical large blobs?"}
    HIST -- "No" --> REFS["Compare refs, hidden PR refs, GC/Support"]
    HIST -- "Yes" --> PLAN["Backup, freeze, review rewrite necessity"]
    PLAN --> TEST["Test on lab clone/repo"]
    TEST --> VALID{"History, refs, tests, LFS all right?"}
    VALID -- "No" --> BACK["Discard test clone; revise plan"]
    VALID -- "Yes" --> APPROVE["Approved migration/Support plan"]
```

## 18. Recovery Runbook When Cleanup Fails

### 18.1. If Only `.gitignore` or `git rm --cached` Was Wrong on a Feature Branch

1. **Do not force-push** or rewrite history unnecessarily.
2. Check `git status` and `git diff --cached --stat` to see what changed.
3. If uncommitted, restore index/working tree safely from repository or backup per Git version and policy; avoid `git reset --hard` when unsaved edits exist.
4. Fix `.gitignore` with exact patterns.
5. Make a new commit on the lab/feature branch, test, and open a PR.
6. If already pushed and non-sensitive, usually **revert or add a corrective commit** rather than rewriting full history.
7. If a secret was exposed, **revoke at the issuer** even after reverting.

### 18.2. If the Rewrite Clone Contains Errors

- **Stop before pushing.**
- Compare branch/tag inventory, deleted paths, and preserved files.
- Never try manually fixing individual SHAs in a mis-filtered clone.
- Discard the test clone, **restore from mirror backup**, fix filter arguments, and re-run the trial.
- Run Git integrity checks, builds/tests, and LFS verification.
- If LFS payloads were missing from backup, do not proceed; recover LFS object backups first.

### 18.3. If Faulty Rewritten History Was Already Pushed to Bitbucket

1. Pause pushes and deployments per change/incident policy.
2. Record exact changed branches/tags and timestamps.
3. Assess impact across CI, PRs, forks, LFS, releases, and existing clones.
4. Using the **verified mirror backup**, plan restoring permitted refs.
5. Coordinate Repo Admins/Atlassian Support if branch rules, server GC, or hidden refs are involved.
6. **Do not** reflexively force-push backup onto origin while people/bots may still write refs; doing so could overwrite valid work.
7. Re-verify PR/CI/release SHAs, artifact digests, branch protections, and permissions.
8. Send fresh-clone/sync guidance to all consumers and close the incident once evidence is collected.

### 18.4. When to Stop Optimizing and Accept a New Repository?

Consider creating a new repository with clean source history **after approval** if:

- The old repository has too many signed tags, PR refs, and retention obligations to rewrite safely.
- Cleaning hidden refs risks deleting audit-required history.
- Old Git history holds legal archival value yet is unnecessary for new builds.
- Splitting a huge monorepo into repos with independent owners/security boundaries is needed.
- CI/consumers can cut over to a new URL cleanly without disrupting releases.

**This is not "delete the old repo to make it lighter."** Establish archive location, retention, access controls, mappings, Git tags, and handling of sensitive historical data. Never use a new repo to evade audit/data privacy responsibilities.

## 19. Lab Exercise: Safely Reducing Build Outputs in a Lab Repo

### 19.1. Conditions and Boundaries

**Use only a repo created for this lab**, never copy organizational source elsewhere, and never push to production remotes. `git filter-repo`, BFG, or `git lfs migrate` **do not have to be executed**; you may complete by designing the plan and observing on a private clone.

Ideal environment:

- Git CLI, Git Bash/macOS/Linux shell (Bash examples below use `printf`, `mkdir -p`).
- A **new** local directory containing no real data.
- If trying optional history analysis: `git-filter-repo` installed from a trusted source.
- If trying LFS: Git LFS client, requiring no cloud or paid account.
- Two people can role-play developer and reviewer to inspect before/after states.
- Lab timings and figures remain independent of real repos.

### 19.2. Lab A — Creating a Repo with Accidentally Committed Generated Files

Run only in a confirmed empty **lab path**; commands create files and Git history in a new lab folder:

```bash
# Separate lab, NEVER run inside a real working repository directory.
mkdir git-size-training-lab
cd git-size-training-lab
git init

# Identity used only inside the local lab Git repository.
git config user.name "Training User"
git config user.email "training@example.invalid"

mkdir -p src target tests/fixtures
printf 'System.out.println("hello");\n' > src/Main.java

# Dummy file acting as generated output, not an actual JAR.
printf 'generated demo version 1\n' > target/demo.jar
printf 'fixture belongs to tests\n' > tests/fixtures/demo.dat

git add src/Main.java target/demo.jar tests/fixtures/demo.dat
git commit -m "Lab: accidentally track generated output"

# Update generated output to create an extra historical blob.
printf 'generated demo version 2\n' > target/demo.jar
git add target/demo.jar
git commit -m "Lab: generated file changes"
```

Tasks:

1. Run `git ls-files -- 'target/'` and confirm `target/demo.jar` is tracked.
2. Run `git log --oneline --all` and confirm two commits exist.
3. Run `git count-objects -vH` and `git ls-tree -r --long HEAD`.
4. Note valid file `tests/fixtures/demo.dat` that must be preserved.
5. Explain why `target/demo.jar` is tiny in the lab, whereas the same situation with a 250 MB JAR would bloat clones.

### 19.3. Lab B — `.gitignore` and Untracking

```bash
# Still inside git-size-training-lab, no real remote.
printf '/target/\n' > .gitignore

# Does the ignore rule apply while the file is tracked?
git check-ignore -v --no-index -- target/demo.jar
git ls-files -- 'target/'

# REVIEW PATH FIRST: target/demo.jar is dummy lab output.
git rm --cached -- target/demo.jar
git add .gitignore

# Inspect staged deletion before committing.
git diff --cached --stat
git status --short

git commit -m "Lab: stop tracking generated output"
```

Checks:

- `target/demo.jar` **still exists in the current working tree**, yet is gone from `git ls-files`.
- `git check-ignore -v` shows why Git will not automatically re-add it.
- `git ls-tree -r --name-only HEAD` no longer lists `target/demo.jar`.
- `git log --all -- 'target/demo.jar'` still shows past commit info.

**Takeaway:** `git rm --cached` + `.gitignore` solves **future** tracking, without removing binaries from all Git history.

### 19.4. Lab C — Analyzing History Without Rewriting

1. Contrast `git ls-tree -r --long HEAD` vs. `git log --all --name-only`.
2. Create a **separate clone** to run `git-filter-repo --analyze` (if installed).
3. Read reports on paths and sizes for `target/demo.jar`.
4. Identify which commits/refs hold old copies.
5. Design a backup mirror and separate rewrite clone without altering the backup.
6. Answer: the lab repo has two generated-file commits but one current file; why is deleting the current file insufficient to erase history?

Example **creating an observation-only clone** from the **parent** directory of the lab:

```bash
# A new local clone, not the sole backup.
git clone --no-local --mirror \
  git-size-training-lab \
  git-size-training-analysis.git

cd git-size-training-analysis.git
git count-objects -vH

# Run only if git-filter-repo is installed; analyze does NOT rewrite.
git filter-repo --analyze
```

### 19.5. Lab D — Designing a Rewrite Without Pushing

Choose one of two options:

**Option 1 — Paper design:**

1. Write `git filter-repo --path target/ --invert-paths` and analyze its exact scope.
2. Explain why `--invert-paths` is critical.
3. Note that all rewritten commits change SHAs, requiring tag, CI, and PR review.
4. Explain why local GC does not necessarily reduce remote Cloud size.
5. List freeze, backup, and recovery preconditions.

**Option 2 — Hands-on in a third lab clone:**

1. Create a **dedicated** rewrite clone from `git-size-training-lab` using `git clone --no-local --mirror`.
2. Leave the backup mirror/trial analysis clone untouched.
3. Run `git filter-repo --path target/ --invert-paths` **strictly inside the lab rewrite clone**.
4. Compare using `git fsck --full`, `git log --all -- target/`, and `git count-objects -vH`.
5. Confirm `src/Main.java` and `tests/fixtures/demo.dat` remain in the new graph.
6. **Do not configure a real Bitbucket origin, and do not push any refs remotely.**
7. Report old/new SHAs and team coordination tasks if this were a shared repo.

If `git-filter-repo` warns about the fresh-clone check, **stop and resolve the clone condition**; never mechanically add `--force` to bypass the warning.

### 19.6. Lab E — Classifying Binary Storage

Given six files:

```text
A. target/checkout-api.jar
B. tests/fixtures/reference-4k.png
C. node_modules/some-package/index.js
D. .env.production
E. dist/app.js
F. model-training-dataset.zip
```

For each file, note:

- Should it be committed?
- If yes, Git text or Git LFS?
- If no, `.gitignore` or artifact/registry/object store?
- If already committed in history, does it require rewriting or just untracking?
- If it contains secrets/PII, what is the first safe action?
- Who is the owner/consumer to coordinate with?

Never answer "put all binaries in LFS": released JARs and dataset backups have different lifecycles from versioned fixtures.

### 19.7. Lab F — Quality Gates and Bitbucket Cloud

1. Draft a `bitbucket-pipelines.yml` snippet failing when `git ls-files -- 'dist/' 'target/'` returns files.
2. Explain why local pre-commit hooks cannot replace branch restrictions/CI gates.
3. Identify where in repository settings **Block pushes with files over 100 MB** is enabled.
4. Describe actions when a repo exceeds **4 GB**: do not force-push blindly; consult docs/Support.
5. Contrast Git LFS quota with Git repository size without adding them together.
6. List at least three reasons Bitbucket reported size can differ from a local mirror.
7. State the risk regarding hidden PR refs if asking Support to prune.
8. Explain why all developers/CI bots must **fresh clone** after a rewrite.
9. Set size monitoring thresholds and tie rule changes to pull requests.
10. Draft a maintenance ticket template with rollback/owner.

### 19.8. Submission Template

```text
Lab repository:
Git version:
Optional git-filter-repo / Git LFS version:
Date UTC:
File types classified:
.gitignore rules chosen:
Tracked generated paths BEFORE:
Tracked generated paths AFTER:
Current HEAD tree BEFORE/AFTER:
Old historical blobs still reachable after untrack?:
Mirror clone or analysis readback:
Rewrite performed? (No / LAB ONLY)
If rewritten: scope and old/new SHA count:
Source/test fixtures preservation:
Local object size measurements:
Bitbucket Cloud remote GC caveat:
PR/branch/tag/CI migration plan:
Artifact/LFS/registry decision:
Negative tests: generated output blocked?:
Owner, reviewer, approval:
Rollback plan:
```

### 19.9. Grading Rubric

| Criterion | Passing Evidence |
| --- | --- |
| Git model | Distinguishes working tree, index, history, objects, remote |
| Data decisions | Handles generated files properly; keeps lockfiles/wrappers/fixtures |
| `.gitignore` | Accurate patterns, not overly broad |
| Untracking | Knows `--cached`, staged diffs, and impact on new clones |
| Reading history | Does not confuse HEAD files with old objects |
| Size baseline | Measures local/remote/LFS across proper layers and timestamps |
| Rewrite safety | Freeze, backup, lab trial, approvals, rollback |
| Filter selection | Understands `--invert-paths` and BFG basename caveats |
| LFS | Pointers/history migration/quotas/payload testing |
| Bitbucket Cloud | Hidden PR refs, GC/Support, and PR data risk |
| CI | Artifacts/caches replace Git generated files; size gates |
| Governance | PRs, signed tags, releases, fresh clones considered |
| Security | Does not confuse scrubbing Git history with revoking secrets |
| Evaluation | Metrics and positive/negative checks backed by evidence |

## 20. Self-Check Questions

1. Why does a Git clone still download binaries deleted from HEAD?
2. Does `.gitignore` affect **tracked** or **untracked** files?
3. How does `git rm --cached` differ from `git rm`?
4. After untracking a JAR, does history automatically lose the JAR?
5. Does `git count-objects -vH` measure local or remote storage?
6. Does `git ls-tree -r --long HEAD` inspect current files or entire history?
7. Which `git-filter-repo` flag generates a report without rewriting?
8. Why is a mirror clone convenient for backups, and does it already include LFS payloads?
9. Are Git LFS usage and Git repository size counted under one combined limit?
10. Where should CI-built JARs be stored instead of committing alongside source?
11. Should all `*.jar` files be ignored when a project uses Gradle Wrapper?
12. Should package-manager-generated lockfiles be ignored by default?
13. Where should binary test fixtures needing per-commit versioning live?
14. Does `git lfs track "*.mp4"` migrate MP4 files in older commits?
15. Why does `git lfs migrate import --everything` change SHAs?
16. What does `--invert-paths` do in `git-filter-repo`?
17. What risk does BFG `--delete-files preview.png` carry when multiple files share that basename?
18. Why might BFG skip blobs in the latest commit?
19. Once a repo exceeds 4 GB, should you keep pushing more commits?
20. Under what threshold does Bitbucket Cloud recommend keeping repositories?
21. What is the documented Bitbucket Cloud hard limit?
22. At what file size does the default repository setting block pushes?
23. Why does local `git gc` not guarantee remote reported size shrinks?
24. What purpose do Bitbucket Cloud's hidden pull request refs serve?
25. What risk arises if Support deletes hidden PR refs to reduce storage?
26. What happens if a remote LFS object is deleted while the Git pointer remains?
27. Why can old clones/forks bring removed data back?
28. Why must CI bots be freshly cloned after a history rewrite?
29. How are signed tags, Code Insights, commit statuses, and PR reviews affected by new SHAs?
30. What do shallow clones help with, and what do they not help with?
31. Why do tracked generated outputs hurt code reviews?
32. Why should code reviews protect `.gitignore` and `.gitattributes`?
33. Should you install a pre-commit hook and skip CI size gates?
34. What makes a before/after measurement a fair comparison?
35. When a secret existed in Git history, is the first step scrubbing Git or revoking the secret?
36. When should you **not rewrite** history even if a repo is large?
37. When a rewrite clone fails, why recreate from backup instead of guessing fix commands?
38. When remote size stays high post-migration, what information should be sent to Atlassian Support?
39. Why avoid running `git push --mirror --force` recklessly on repos with PRs/tags?
40. When is creating a new repo with archived retention better than rewriting the old repo?

## 21. Official References and Tools

### Bitbucket Cloud — Repository Size, Cleanup, and Remote GC

- [Atlassian — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/): 2 GB recommendation, 4 GB limit, 100 MB file-push block, undo push, `.gitignore`, Git LFS, Packages, and server-side GC.
- [Atlassian — Maintain a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/): mirror backups, BFG/filter-branch, history rewrites, reflogs, Git GC, hidden PR refs, and risk of losing historical PR diffs.
- [Atlassian — Check repository size and identify large files](https://support.atlassian.com/bitbucket-cloud/kb/how-to-check-your-repositorys-size-and-identify-large-files/): `git count-objects`, `git ls-tree`, and large blob investigation.
- [Atlassian — How to remove files from commit history](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-files-from-the-commit-history-in-bitbucket-cloud/): BFG workflow on Bitbucket Cloud, backups, and Support GC.
- [Atlassian — Remove a file by path when multiple same-name files exist](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-a-file-from-the-repository-history-when-there-are-multiple-files-with-the-same-name/): `git filter-repo` path-based cleanup, third-party tool caveat.
- [Atlassian — Understanding changes in repository size after LFS conversion](https://support.atlassian.com/bitbucket-cloud/kb/understanding-the-changes-in-a-git-repository-size-after-converting-files-to-lfs-and-deleting-files/): remote size discrepancies and cleanup/GC timing.

### Git LFS and Other Binary Storage Options

- [Atlassian — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/): LFS storage and getting started.
- [Atlassian — Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/): `git lfs install`, tracking, and `.gitattributes`.
- [Atlassian — Use Git LFS with existing repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/): history migration and **destructive LFS remote deletion caveat**.
- [Atlassian — BFG to migrate repo to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/): quotas, freezes, backups, cleanup, and PR refs.
- [Atlassian — Moving large files to LFS using git lfs migrate](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/): `git lfs migrate import --everything` workflow and rewrite warnings.
- [Atlassian — Storage policy for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/): LFS quotas per plan and additional storage fees.
- [Atlassian — Set up and use Packages](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/): native package registries and conditions.
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/): `artifacts.upload`, reports/build outputs.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): protected branches and write limits.

### Git and Community Tools

- [Git — gitignore](https://git-scm.com/docs/gitignore): ignore rules affect untracked files only.
- [Git — git-check-ignore](https://git-scm.com/docs/git-check-ignore): `--no-index` and `-v` for testing rules.
- [Git — git-rm](https://git-scm.com/docs/git-rm): `--cached` removes index entries while keeping the working tree.
- [Git — git-count-objects](https://git-scm.com/docs/git-count-objects): local object store and pack size.
- [Git — git-rev-list](https://git-scm.com/docs/git-rev-list): reachable commits/objects.
- [Git — git-gc](https://git-scm.com/docs/git-gc): local garbage collection and prune warnings.
- [Git — git-clone](https://git-scm.com/docs/git-clone): mirror, shallow, and clone strategies.
- [git-filter-repo — Official project & manual](https://github.com/newren/git-filter-repo): `--analyze`, `--path`, `--invert-paths`, fresh-clone safety.
- [BFG Repo-Cleaner](https://rtyley.github.io/bfg-repo-cleaner/): third-party tool requiring backups and review.
- [Git LFS — Official project](https://git-lfs.com/): pointer-based binary versioning and client.

> **Key takeaway:** To reduce generated files and binaries in Git history on Bitbucket Cloud, start with **data classification + accurate local/remote/LFS measurement**. Use **`.gitignore`** to prevent recurrence, **`git rm --cached`** to untrack from the current commit, **Pipelines artifacts/Packages** for rebuildable outputs, and **Git LFS** for binaries needing versioning. Use **history rewrites** only with strong justification, **freeze + backup + lab clone testing + full branch/tag/PR checks**. Bitbucket Cloud may hold **hidden PR refs**, so remote size does not always drop immediately and may require **Atlassian Support** to assess garbage collection alongside historical PR diff loss risks. Never force-push recklessly, never let old clones reintroduce old history, and never treat history cleanup as a substitute for revoking exposed secrets.
