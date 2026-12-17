# Monitoring Repository Size and Diff Display Limits

## 1. Lesson Objectives

Bitbucket Cloud stores Git repositories so teams can collaborate across workspaces, branches, pull requests (PRs), code reviews, merge checks, and Bitbucket Pipelines. When a repository accumulates binaries, build files, dependencies, or auto-generated data, its size can grow rapidly. When a PR contains too many changes, the review UI may not display the entire diff at once.

This lesson belongs to the **Data and Performance** chapter of the `COLLABORATION_BITBUCKET` module. It focuses on two related yet independent topics: **repository size** and **diff display limits**.

After this lesson, you can:
- Distinguish the working tree, Git object store, server-side repository, Git LFS, pipeline artifacts, and package registry.
- Understand the **under 2 GB** recommendation, the **4 GB** default repository limit, and the **1 GB total Free workspace repository storage** quota per Atlassian documentation.
- Understand the **100 MB** large-file push block setting and why it differs from the total repository limit.
- Use `git count-objects`, `git ls-tree`, and Git object history to investigate why a repository is growing.
- Understand why deleting a file in a new commit does not remove binaries from historical commits.
- Choose `.gitignore`, Git LFS, Packages, artifact repositories, or object storage for each data type.
- Understand history rewrites, mirror backups, BFG, and risks affecting commit SHAs, tags, PRs, and teammates' clones.
- Know Bitbucket Cloud's PR diff limits: **2,000 changed lines or 102,400 bytes per file; 8,000 changed lines across the entire diff; up to 200 files**.
- Distinguish rendering limits from push, merge, or access-permission limits.
- Configure **Excluded files** to hide diff contents of auto-generated files without confusing this with deleting files.
- Organize small, contextual PRs, verify locally with Git, and combine CI/merge checks.

> **Scope:** Bitbucket **Cloud**; do not mechanically apply Bitbucket Data Center limits. Quotas and UI may change by plan/time. History rewrites and force pushes can break shared history; perform them only inside an approved maintenance window with backups and a synchronization plan.

## 2. Distinguishing Types of Storage

### 2.1. A Git Repository Contains History, Not Only Current Files

When opening a repository on Bitbucket, the file tree usually displays the state of the current commit. Git also retains **multiple versions of files across history**. If you commit a 300 MB JAR file and delete it in a later commit, the file still exists in object history and can be checked out from the older commit.

```text
Commit A: source code
    |
Commit B: add build/app.jar (300 MB)
    |
Commit C: delete build/app.jar from working tree
    |
Commit D: edit README

Current working tree: app.jar is gone
Git history:          still contains app.jar blob in Commit B
Repository storage:   may still contain that blob
```

Therefore, **deleting a file in Explorer or committing a deletion is not enough to shrink repository size**. To eliminate old blobs, they must be removed from the necessary revisions via history rewrite, followed by garbage collection of unreferenced objects.

### 2.2. Storage Areas That Must Not Be Conflated

| Data Type | Storage Location | Characteristics |
| --- | --- | --- |
| Git repository objects | Git repository on Bitbucket | Commits, trees, blobs, tags, and history; old blobs may persist even after deletion from HEAD |
| Working tree | Project directory on developer machine | Current files after checkout; does not reflect full history |
| Local `.git` object store | Local clone | Cloned/cached objects/packs/refs; size can differ from server |
| Git LFS objects | Bitbucket LFS storage | Large binaries referenced by pointer files in Git |
| Pipeline artifacts | Bitbucket Pipelines | CI step outputs; retained short-term per artifact policy |
| Bitbucket Packages | Package registry | Maven/npm/NuGet/PyPI/OCI packages and versions |
| Downloads/object storage | Repository Downloads or external services | Release files, media, or archives under separate policies |

**Do not optimize the wrong target:** moving build files from Git to Packages/artifacts can shrink Git repository size; moving media needing source-coupled versioning to Git LFS may fit; merely enabling `.gitignore` does not automatically delete historical objects.

## 3. Bitbucket Cloud Repository Size Thresholds

### 3.1. Recommended Thresholds and Limits

Per current Atlassian documentation:

| Threshold | Meaning | Governance Action |
| --- | --- | --- |
| Under **2 GB** | Level recommended by Atlassian to improve performance and download speed | Monitor trends, keep binaries out of Git |
| From **2 GB** | Repository details shows a warning that half the 4 GB limit is exceeded | Find large objects and plan size reduction |
| **4 GB** | Default repository limit | Further data pushes may be blocked; requires proper recovery workflow |
| Free workspace: **1 GB total** | Total repository storage quota in a Free workspace per Free plan docs | Monitor the entire workspace, not just a single repo |

Notes:
- **2 GB is a recommendation/warning**, not when Git immediately switches to read-only.
- **4 GB is the default per-repository limit** described by Atlassian. Once exceeded, Bitbucket rejects further data pushes. Recovery flows may allow pushing a change undoing the latest commit to bring the repo below the limit and perform cleanup.
- Free workspaces also have a **1 GB total repository storage limit**; do not confuse it with the 4 GB per-repository limit.
- Premium customers needing repositories larger than the default limit can contact Atlassian Support for case-by-case review; limit increases are not granted by default.

### 3.2. The 100 MB Single-File Limit Is a Different Setting

Bitbucket Cloud has a repository setting to block pushing files **100 MB or larger**. Atlassian docs state this setting is **enabled by default** and repository/workspace admins can view/adjust it at:

**Repository → More actions (…) → Settings → Repository details → Advanced → Block pushes with files over 100 MB.**

| Limit | What It Measures? | Example |
| --- | --- | --- |
| 100 MB file push setting | Size of a new file introduced in a Git push | A 150 MB ZIP inside a commit |
| 2 GB warning/recommendation | Total repository size | Many accumulated commits and blobs |
| 4 GB repository limit | Total repository size on Bitbucket | Huge Git history even if current working tree is small |
| Git LFS allowance | Size of LFS objects | PSD/MP4 files managed outside Git objects |

If a file needs to be stored with the repository, evaluate **Git LFS** instead of disabling the 100 MB block. Disabling the setting can allow huge files into Git history and bloat the repository.

## 4. Viewing Repository Size on Bitbucket Cloud

### 4.1. Checking from the UI

1. Open the exact repository.
2. Select **More actions (…) → Settings**.
3. Open **Repository details**.
4. View size and warnings in the repository details area; if needed, open **Advanced** to check the file-size push setting.
5. Record the repository slug, timestamp of measurement, size, and workspace/plan for comparison.

The UI may change across versions. Do not look only at the local clone folder size on disk and conclude that is the exact figure Bitbucket reports.

### 4.2. Measuring the Local Object Store with Git

Inside the clone directory:

```bash
# Loose objects, pack files, and object store size:
git count-objects -vH

# Without -H, size-pack is displayed in KiB:
git count-objects -v

# Size of .git on Linux/macOS/Git Bash:
du -sh .git
```

Sample output:

```text
count: 0
size: 0 bytes
in-pack: 478
packs: 1
size-pack: 92.00 KiB
prune-packable: 0
garbage: 0
size-garbage: 0 bytes
```

Meaning:
- `count`/`size`: unpacked loose objects.
- `in-pack`/`packs`: number of objects and pack files.
- `size-pack`: size of packed objects.
- `garbage`: objects no longer referenced in the current clone.

**Limitation:** metrics describe the **local clone's** object store, not exact figures on Bitbucket. The server may retain references unpublished to clones to preserve diffs of merged/declined PRs. A full mirror clone yields a closer estimate, yet still may exclude server-side references.

### 4.3. Measuring File Sizes in HEAD

The following command lists files in the **current HEAD commit** along with blob sizes:

```bash
git ls-tree -r --long HEAD
```

Filter the largest files on Linux/macOS/Git Bash:

```bash
git ls-tree -r --long HEAD | sort -k 4 -n -r | head -20
```

This command **cannot find files deleted from HEAD that remain in history**. It is suited for spotting build/media files currently sitting in the tree.

### 4.4. Finding Large Blobs Across Local Refs History

To scan blobs reachable from branches/tags present in the clone:

```bash
git rev-list --objects --all |
  git cat-file --batch-check='%(objecttype) %(objectname) %(objectsize) %(rest)' |
  awk '$1 == "blob" {print $3 "\t" $2 "\t" substr($0, index($0, $4))}' |
  sort -nr |
  head -20
```

Columns are byte size, blob SHA, and path returned by Git. This is an investigative tool, not an official billing meter:
- Reflects only objects reachable from cloned refs.
- Does not necessarily include all objects the server retains for PR history.
- Filenames with spaces or special characters require careful inspection before using output in deletion scripts.

To estimate the remote more closely, create a **mirror clone**:

```bash
git clone --mirror <repository-clone-url> api-service.git
cd api-service.git
git count-objects -vH
```

A mirror clone contains more refs than a regular working clone, yet **is not guaranteed to include hidden server-side refs**. Never put tokens/passwords directly into clone URLs.

## 5. Finding Why a Repository Is Growing

Repositories can grow due to:
- JAR/WAR/EXE, binaries, or build files committed repeatedly.
- Dependency directories like `node_modules`, `.venv`, `.gradle`, or Maven local caches.
- IDE folders, logs, coverage, test reports, and generated code.
- Large media, videos, datasets, or design assets versioned in Git instead of LFS.
- Archives/backups or exports containing copies of the repository.
- Git history imported from another repository retaining old objects.
- Sensitive files deleted from HEAD yet still present in history.
- A single file changing continuously, each version creating a new blob.

### 5.1. Distinguishing Current Large Files from Historical Large Files

| Investigation Finding | Interpretation | Action |
| --- | --- | --- |
| Large file appears in HEAD | File is currently tracked | Evaluate moving to LFS/registry/storage |
| File gone from HEAD yet present in object history | Blob persists in local ref history | Evaluate history rewrite or keep if needed for audit |
| File listed in `.gitignore` yet still appears | Was tracked/committed before ignore rule | Untrack at current commit; history remains |
| Local `size-pack` shrinks yet Bitbucket size does not | Server may retain extra refs/objects or GC not yet complete | Read maintenance docs and contact Support if needed |
| Repo large due to many small files | Accumulated history/commits/metadata | Audit structure, binaries, dependencies, and history |

### 5.2. Assessing Before Deleting

Before cleaning up, record:
- Blob SHA, path, size, and commits containing the blob.
- Which branches/tags/releases still reference those commits.
- Whether the file is a dependency needed for reproducible builds, test fixtures, or audit records.
- Whether teammates use it in unmerged branches, forks, or pipelines.
- Whether legal/security/retention requirements apply.

**Do not delete solely because a file is no longer in the current folder.** Git history may be needed for incident investigation, release restoration, or inspecting old PRs.

## 6. Preventing Inappropriate Files from Entering Git

### 6.1. Using Ignore Files for Auto-Generated Files

Example for a Java/Node project:

```gitignore
# Java / build outputs
target/
build/
*.class
*.jar
*.war

# Node.js dependencies and build outputs
node_modules/
dist/
coverage/

# IDE and local environment
.idea/
.vscode/
.env
*.log
.DS_Store
```

Add patterns only when files are **truly not source needing versioning**. A `dist/` folder might be build output, though some projects store reviewed distribution files; decide per repository architecture.

**Ignore files do not untrack already-committed files.** If a file is already tracked by Git, adding a pattern does not remove it from the index/history.

To stop tracking an existing file/folder while keeping it locally:

```bash
git rm --cached path/to/generated-file.zip
git rm -r --cached path/to/generated-directory/
git status
```

Committing this change removes the file only from future trees; **old blobs remain in history** until an appropriate history rewrite/GC occurs.

### 6.2. Enabling the 100 MB File Push Limit

Repository admins verify:
1. Repository → Settings.
2. **Repository details → Advanced**.
3. Confirm **Block pushes with files over 100 MB** is enabled.
4. Change it only with a business reason, impact review, and owner approval.

This setting prevents new oversized files from entering Git. It **does not shrink existing repository size** and does not replace Git LFS quotas.

### 6.3. Additional Pre-Commit Check

Teams can add a local pre-commit hook or CI check to warn about oversized files before pushing. Example Bash check on staged files:

```bash
#!/usr/bin/env bash
set -euo pipefail

MAX_BYTES=$((50 * 1024 * 1024))

git diff --cached --name-only -z |
while IFS= read -r -d '' path; do
  if [ -f "$path" ]; then
    bytes=$(wc -c < "$path")
    if [ "$bytes" -gt "$MAX_BYTES" ]; then
      printf 'File too large for Git review: %s (%s bytes)\n' "$path" "$bytes"
      exit 1
    fi
  fi
done
```

This example inspects **staged files in the clone**, not replacing server-side push limits; check paths/OS and install hooks properly. Local hooks can be bypassed or absent on new clones, so key policies must be enforced via server settings or CI.

## 7. Choosing the Right Storage for Large Files

| Data Type | Appropriate Location | Reason |
| --- | --- | --- |
| Source code, configs, migration scripts | Git repository | Diff, merge, and review |
| Large design assets/media needing source-coupled versioning | **Git LFS** | Git stores pointers, binaries in LFS storage |
| JAR/WAR, executable builds | **Package registry / artifact repository** | Versioned distribution without bloating Git history |
| Docker/OCI images | Container registry | Pull by version/digest |
| Test reports/temporary build outputs | Pipelines artifacts | Tied to pipeline runs, short-term retention |
| Large videos, datasets, or backups | Object storage like S3 or organization-approved service | Separates file sharing/retention from Git |
| Dependency caches | Pipeline cache or package manager cache | No need to commit to repository |

**Do not automatically push every large file into Git LFS.** If binaries are build outputs, package registries usually fit better. If assets must be versioned in lockstep with source commits, LFS can be a good fit. If files are large backups/media not needing Git diffs, object storage is usually better.

### 7.1. Setting Up LFS for New Files

```bash
git lfs install
git lfs track "*.psd"
git lfs track "*.mp4"

# Inspect created/modified .gitattributes:
git status
git diff -- .gitattributes
git lfs track
```

Commit `.gitattributes` so all members receive the same rules. When properly tracked, Git trees contain pointer files instead of large binaries; binaries are transferred to LFS storage. LFS capacity has a separate allowance that must be monitored independently.

### 7.2. LFS Does Not Auto-Convert Already-Committed Historical Files

If a 500 MB file already exists across 30 historical commits, running `git lfs track "*.zip"` today applies only to new changes; **it does not convert old blobs**. Reducing Git object history requires a history-rewriting migration while ensuring LFS storage can hold all converted versions.

## 8. History Rewrite: A Controlled Workflow

### 8.1. Why Be Cautious?

History rewrites alter commit objects. Because every commit references its parent commits, modifying one commit usually changes the SHAs of descendant commits. That impacts:
- Branches, tags, and release refs.
- Pull requests, comments, and commit links.
- Every developer's local clone.
- Pipeline history, release provenance, and deployment records.
- Forks, mirrors, and automation relying on old SHAs.

Atlassian warns this operation is destructive and disruptive. BFG is a **third-party utility unsupported by Atlassian**; Atlassian docs provide reference guidance only.

### 8.2. Pre-Maintenance Checklist

1. Identify owner and cleanup target: which blobs, how much space, reason for removal.
2. Assess branches/tags/forks/PRs and data to preserve.
3. Notify all repository users; require pushing/committing work to keep.
4. Schedule a maintenance window and pause write operations per governance workflow.
5. Create a **mirror clone** to capture advertised refs: `git clone --mirror <repository-url>`.
6. Back up the entire mirror clone; verify the backup is readable/restorable.
7. Confirm Git/LFS storage sufficiency if migrating to LFS.
8. Select tool/version and operator; review commands before running.
9. Prepare a force-push plan, fresh-clone sync, and fork/bot handling.
10. Know how to contact Atlassian Support if server size does not drop due to hidden references.

### 8.3. Illustrating BFG Migration to Git LFS

Atlassian provides a guide using BFG to convert existing file history to LFS. This is a **reference example**—do not run verbatim on production repositories:

```bash
# Mirror clone to capture advertised refs:
git clone --mirror <repository-url> api-service.git

# Back up api-service.git directory before rewriting.
# Ensure everyone has pushed and the repository is frozen.

# Example converting PNG/MP4 files in history to LFS:
java -jar bfg-x.x.x.jar \
  --convert-to-git-lfs "*.{png,mp4}" \
  --no-blob-protection api-service.git

# Initialize LFS hooks inside the mirror:
cd api-service.git
git lfs install

# Push rewritten history ONLY during the maintenance window
# and after repository owner/admin approval:
git push --force
```

BFG will **rewrite the entire history** per chosen patterns. Carefully check file types, conversion results, LFS allowance, and references before pushing. Do not run on a personal working clone with unbacked-up changes.

### 8.4. Post-History Rewrite

- Notify all members that commit SHAs have changed.
- Require discarding old clones per runbook and freshly cloning the repository.
- Verify branches/tags/PRs, pipelines, webhooks, bots, mirrors, and forks.
- Verify LFS pointers and actual object downloads.
- Run builds/tests on a fresh clone.
- Compare local size and Bitbucket repository size.
- Save commit mappings if the organization requires auditability.

**Server-side risk:** Bitbucket Cloud keeps extra references to commits to preserve diffs of merged PRs. These refs may not show up in clones, even mirror clones. Thus history rewrites can shrink local size yet **fail to immediately shrink the size shown on Bitbucket**. Atlassian Support may need to handle server-side refs; deleting them can lose historical PR data. Do not request Support to remove refs without evaluating the impact first.

## 9. Garbage Collection: Why Local `git gc` Is Not Enough?

Git garbage collection cleans objects no longer referenced by refs/reflogs and optimizes pack files. However:
- `git gc` run in a local clone affects only the **local clone**.
- Bitbucket servers manage object storage and GC under their own mechanisms.
- If a blob is still retained by a branch/tag/ref or reflog, GC cannot eliminate it.
- If Bitbucket keeps hidden references for PR diffs, local clones cannot see or delete them.
- When undoing a recent large commit to restore pushes after exceeding 4 GB, Bitbucket may run GC automatically per Atlassian's documented procedure.

Local commands are solely for maintaining a clone:

```bash
git reflog expire --expire=now --all
git gc --prune=now
git count-objects -vH
```

**Warning:** These commands can eliminate the ability to recover unreachable objects from local reflogs. Use only when you understand refs and have backups; they cannot be used to force Bitbucket servers to shrink storage.

## 10. Bitbucket Cloud PR Diff Display Limits

### 10.1. Three Official Limits

Bitbucket Cloud enforces limits on **pull request diffs** to process requests in a reasonable time:

| Scope | Limit |
| --- | ---: |
| Diff of **each file** | Must not exceed **2,000 changed lines** or **102,400 bytes (100 KB) of raw diff data** |
| Entire PR diff | Must not exceed **8,000 changed lines** |
| File count in one diff | Maximum **200 files** |

These are **diff display/rendering limits**, not:
- Total repository storage limits.
- Size limits on files stored in Git.
- Maximum files that can be committed/pushed.
- Maximum files that can be merged.
- Line count limits in current source files.

When thresholds are hit, the PR switches to **load files individually** so reviewers navigate file-by-file via the file tree or navigation buttons. A file whose own diff exceeds its per-file threshold may still fail to render as expected; reviewers must then use local Git or split the PR into smaller pieces.

### 10.2. Examples of Reading the Limits

| PR | Scenario | Likely Outcome |
| --- | --- | --- |
| A | 40 files, 1,500 changed lines total, each file small | Within total/per-file thresholds |
| B | One file has 2,200 changed lines | Exceeds per-file diff limit |
| C | 10 files, 9,000 changed lines total | Exceeds total PR limit |
| D | 240 files, only 5 changed lines each | Exceeds file count limit |
| E | One file produces 150 KB raw diff with only 300 changed lines | Exceeds 100 KB raw diff threshold |
| F | 210 files and 8,500 changed lines | Exceeds multiple thresholds simultaneously |

Do not count only newly added source lines: Bitbucket measures **changed lines/raw diff data**, so minified, generated, or heavy whitespace edits can create bulky diffs despite minimal logic changes.

### 10.3. Does Exceeding Thresholds Block Merging?

These are **diff rendering limits**, not default merge checks. PRs can still exist and be managed; reviewers must open files individually, use local Git, or request splitting changes for thorough review.

**Never use diff limits as an excuse to skip review.** If the UI cannot render content, the team must inspect via local Git/IDE, run tests, and record review evidence.

## 11. Setting PRs to Load Files Individually

When a PR hits limits, Bitbucket switches automatically to loading files individually. You can also set this mode as your default:

1. Open a PR and go to the **Files changed** tab.
2. Click **Settings** in the top-right corner of the diff area.
3. Under **Load files**, select **Individually**.
4. Click **Save**.

When comparing:
- Pick files from the sidebar file tree.
- Use header navigation buttons to move between files.
- Choose unified or side-by-side diff view.
- Filter **All changes**, **changes since last review**, or a specific commit to reduce noise.

This option improves diff loading/browsing; **it does not shrink repository size, delete files, alter Git commits, or reduce the PR's changed-line count**.

## 12. Excluded Files: Hiding Diff Content of Auto-Generated Files

### 12.1. When Should It Be Used?

Repository admins can declare **Excluded files** so matching files do not render diff contents in PRs. Examples:
- Minified JS/CSS bundles built from source.
- Generated code regenerated from schemas.
- Vendor bundles originating from dependencies.
- Huge lockfiles when dependency review workflows use separate tools/evidence.

Path:
**Repository → More actions (…) → Settings → Pull Requests → Excluded files.**

Example patterns:

```text
# Minified bundles
*.min.js
*.min.css

# Vendor libraries
/vendor/**

# Generated files
/generated/**
/dist/*.map
```

Patterns support filenames, repository-root-relative paths, and wildcards. Matching is **case-insensitive**, paths use `/`, and UTF-8 supports non-ASCII characters.

### 12.2. Excluded Files Does Not Remove Files from the PR

When a file matches a pattern:
- The file still appears in the **file tree** and **files changed** list.
- The file's diff content does not appear in the diff view.
- Patterns affect **the diff UI only**; they do not remove files from Git, block commits/pushes, or reduce storage.
- Users with access can still check out the repository and read the file in Git/IDE.

**Excluded files is not a security control** and must not be used to hide secrets. If a secret is discovered in a file, handle the credential/secret incident—do not simply add a pattern to hide its diff.

### 12.3. Pattern Format and Limitations

- Each line contains **one pattern or one comment**; do not append inline comments after a pattern.
- Blank lines and comments starting with `#` are allowed.
- **Trailing spaces are not allowed**.
- **There is no way to negate a pattern** to exempt a file from a matched pattern.
- Pattern matching is **case-insensitive**.
- Use `/` for directory separators; `\` to escape special characters.

Examples:
- `/package-lock.json`: file at repository root.
- `package-lock.json`: any file with that name in any directory.
- `/minified/`: all files inside `minified` at root.
- `minified/`: directories named `minified` anywhere.
- `*.min.js`: minified files matching the name.
- `my/path/**`: all files inside that directory tree.

**Do not add `/src/**` or `*.java` just to make PRs "lighter."** Overly broad patterns blind reviewers to critical code while files are still committed and merged.

### 12.4. Excluded Files Governance Policy

Only **repository administrators** can add patterns. Before saving:
1. List which files will match.
2. Prove the files are reproducible or reviewed via another source.
3. Ensure CI validates generated content/diff hashes if applicable.
4. Notify reviewers that contents will not display in PRs.
5. Periodically audit patterns and remove obsolete rules.

Lockfiles require careful thought: though diffs are long, they can hold dependency changes impacting security. If hiding contents, the team needs alternative dependency/lockfile review tooling and clear evidence.

## 13. Splitting PRs to Preserve Review Context

A good PR should be small enough to review yet large enough to convey intent. Atlassian suggests one PR per concern, such as a feature, bug fix, dependency upgrade, or API change.

Suppose a large PR has 80 source files, 150 generated files, 3 dependency upgrades, 2 API changes, and 1,500 lines of test fixtures. It can be split into:
1. PR 1: schema/API contract.
2. PR 2: backend implementation.
3. PR 3: UI integration.
4. PR 4: generated artifacts if genuinely required to be versioned.
5. PR 5: standalone dependency update.

Do not split in ways that leave early PRs unbuildable or in an invalid source state. Use stacked/dependent branches or feature flags so every PR remains reviewable/testable in clear context.

### 13.1. Checking Diffs with Local Git

If the Bitbucket UI cannot load the full diff, clone the repository and run:

```bash
# Compare source branch against target branch from merge base:
git diff <target-branch>...<source-branch>

# Summarize changed files/lines:
git diff --shortstat <target-branch>...<source-branch>

# List changed files:
git diff --name-status <target-branch>...<source-branch>

# View one specific file:
git diff <target-branch>...<source-branch> -- path/to/file
```

Use exact PR branch names/SHAs. Three dots `...` compare from the merge base, ideal for viewing source branch changes since divergence; do not confuse with `..`, which compares two endpoints directly.

For PRs merged via merge commit, you can compare the two parent commits of the merge commit via `git diff <parent1>...<parent2> --shortstat` per Atlassian troubleshooting guidance. If suspecting a browser extension causes rendering issues, try a private window or another browser after confirming the diff does not exceed thresholds.

## 14. Combining Diff Limits with Code Review and CI

A file excluded from diff display or failing to render **does not exempt it from verification**. Teams can:
- Run formatters/linters/compilers and unit tests.
- Generate checksums or build reports for generated outputs.
- Use dependency scanning/SBOM/license checks for lockfiles and dependency bundles.
- Require code owners/specialized reviewers for schemas, migrations, and generated code.
- Verify binary/image digests in pipelines.
- Attach build statuses/Code Insights reports to PRs to give reviewers additional evidence.

Example checking that generated files match current source:

```yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Verify generated files are up to date
          script:
            - ./scripts/generate-client.sh
            - git diff --exit-code -- generated/
```

The example assumes the repository has `generate-client.sh` and a `generated/` directory. If regenerating yields differences against the committed version, `git diff --exit-code` fails the step. This catches stale generated outputs; it **does not replace reviewing source schemas/generators** and does not prove generated files are safe if the generator is untrusted.

### 14.1. Merge Checks Do Not Automatically Fix Oversized PRs

Merge checks can require approvals, build statuses, or task resolution per policy. However:
- A green build does not prove reviewers inspected every file.
- Approvals do not prove the diff rendered completely.
- Excluded files do not automatically mark files safe.
- Diff limits do not automatically add extra reviewers or block merges.

When PRs exceed thresholds, coordinate review: split PRs, load files individually, inspect local diffs, and require reviewers to confirm reviewed scope.

## 15. Operational Procedure When a Repository Approaches Limits

### 15.1. Internal Monitoring Thresholds

Thresholds below are **example internal policies**, not default Bitbucket alerts:

| Repository Size | Monitoring Level | Action |
| --- | --- | --- |
| Under 1 GB | Normal | Periodic monitoring, maintain proper ignore rules |
| 1–1.5 GB | Watch | Measure growth rate, audit binaries/dependencies |
| 1.5–2 GB | Internal alert | Plan LFS/Packages/storage, owner, and deadline |
| From 2 GB | Atlassian warning threshold | Audit large objects, avoid adding binaries to history |
| Near 4 GB | Urgent | Freeze non-essential pushes, prepare recovery with admin |

The 2 GB/4 GB marks reflect Atlassian's recommendation and limit; the 1 GB/1.5 GB thresholds are internal examples adjustable by growth rate.

### 15.2. Runbook for Rapidly Growing Repositories

1. Confirm repository size on Bitbucket and timestamp.
2. Measure local/mirror clone with `git count-objects -vH`.
3. List large blobs at HEAD and across history.
4. Identify commits/branches/tags containing those blobs.
5. Classify source, LFS candidates, generated outputs, build artifacts, dependencies, media, and sensitive data.
6. Recommend appropriate ignore files, LFS, Packages, or object storage.
7. If rewrite is needed, create a mirror backup, freeze activity, and approve maintenance.
8. Post-rewrite, inspect local and remote sizes; if remote remains large, contact Atlassian Support due to hidden refs/GC.
9. Require all developers to re-clone and verify branches/PRs/pipelines.
10. Record before/after metrics, commit mappings, keep/delete decisions, and owners.

### 15.3. Runbook for PR Diffs Exceeding Limits

1. Determine whether per-file, total changed lines, or file count was exceeded.
2. Open **Files changed** and select **Individually** to load file-by-file.
3. Use the file tree to navigate each area.
4. If one file remains too large, inspect via local `git diff`.
5. Split the PR by concern if scope allows.
6. For generated/minified files, evaluate Excluded files and add compensating CI checks.
7. Reviewers record verification of source, generators, tests, and diff-hidden files.
8. Never merge solely on a green build without sufficient review evidence.

## 16. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Repository warns starting at 2 GB | Crossed warning/recommendation mark | Find large blobs, inspect history, choose storage |
| Push rejected due to 4 GB | Repository hit/exceeded default limit | Follow undo-last-commit/maintenance flow; do not spam pushes |
| 120 MB file push blocked | 100 MB setting enabled | Move file to LFS/registry/storage; do not disable limit arbitrarily |
| Deleted file from HEAD yet repo did not shrink | Blob persists in history | Evaluate history rewrite and GC |
| Ignore rule added yet file still shows up | File already tracked by Git | Use `git rm --cached` and commit; history remains |
| Local `.git` small yet Bitbucket size large | Server holds hidden PR references or other objects | Compare mirror clone and ask Support if needed |
| `git gc` ran yet remote did not shrink | GC ran locally only or server refs still hold objects | Do not confuse local GC with server-side GC |
| PR says too large to display | Exceeded one of the diff thresholds | Load files individually, split PR, use local Git |
| One file fails to render | Per-file changed lines/raw diff exceeded | Use local `git diff` and have reviewer inspect full file |
| PR has over 200 files | Exceeded file count limit in a diff | Split PR by concern or load individually |
| Excluded file still appears in file list | By design | Diff content is hidden, while file stays in tree/list |
| Excluded files did not shrink repo size | Pattern only changes diff UI | Address Git history/storage separately |
| Reviewer missed lockfile changes | Diff hidden or overly long | Dependency scan/SBOM, controlled lockfile checks |
| PR generates many minified files | Build/generated outputs committed | Remove outputs from Git or use controlled Excluded files |
| BFG moved to LFS yet remote size did not drop | Hidden PR history refs | Contact Support; note potential loss of historical PR data if refs removed |
| Post-rewrite teammate push rejected | Local clone still has old SHA history | Require fresh clone; do not merge old branches carelessly |
| Pipeline build fails after LFS switch | Runner/clone lacks LFS payloads or Git LFS missing | Install Git LFS, verify auth, fetch LFS objects |
| Git repo under 2 GB yet LFS out of quota | Git size and LFS storage are two meters | Monitor LFS usage and retention separately |
| UI reports diff error while local diff works | Possible browser extension or cache | Try another browser after verifying thresholds |

## 17. Lab Exercise: Analyzing Repository Size and PR Diffs

### 17.1. Context

A hypothetical team has repository `nhom-san-pham/api-service-lab` containing Java source, `target/` folder, dependency outputs, large media files, and a generated API client. There is a PR changing many files.

**Safety condition:** Use a lab repository or personal clone; never rewrite history or force-push a shared active repository. Metrics below are solely for analysis practice.

### 17.2. Part A — Measuring Repository Size

1. Open **Repository settings → Repository details** and record current size.
2. Run `git count-objects -vH` in a local clone.
3. Run `git ls-tree -r --long HEAD` to inspect large files in the current snapshot.
4. Run `git rev-list --objects --all` and inspect large blobs in history.
5. Note differences between local size, server size, and working tree size.
6. Classify which files are source, binaries, artifacts, dependencies, or media.

Recording template:

```text
Repository: api-service-lab
Bitbucket size: [GB / timestamp]
Local size-pack: [MiB]
Working tree: [MiB]
Top blobs:
  1. [path, bytes, blob SHA, commit]
  2. [path, bytes, blob SHA, commit]
  3. [path, bytes, blob SHA, commit]
Refs containing commits: [branches/tags]
Conclusion: [HEAD file or historical blob]
```

### 17.3. Part B — Choosing an Approach per File

| File | Size | Type | Suggested Decision |
| --- | ---: | --- | --- |
| `src/main/java/Api.java` | 12 KB | Source code | Keep in Git |
| `target/api-service.jar` | 85 MB | Build artifact | Ignore file, Pipelines artifact/Packages |
| `assets/demo.psd` | 180 MB | Design asset needing versioning | Evaluate Git LFS |
| `node_modules/` | 650 MB | Dependency output | Ignore file, package manager |
| `generated/client.ts` | 2 MB | Generated source | Keep if policy requires; verify generator |
| `logs/build.log` | 40 MB | Temporary log | Do not commit; store per CI |

Explain why `target/api-service.jar` and `assets/demo.psd` should not automatically both be moved to LFS: JAR is a build output suited for artifact/package registries; PSD is an asset needing source-history versioning that may fit LFS.

### 17.4. Part C — Reading Diff Limits

Given four hypothetical PRs:

| PR | Changed Lines | Raw Diff/File | File Count | Result |
| --- | ---: | ---: | ---: | --- |
| PR-A | 3,500 | Max 40 KB | 80 | Within total/per-file thresholds |
| PR-B | 8,300 | Max 20 KB | 60 | Exceeds 8,000 total changed lines |
| PR-C | 2,000 | One file 110 KB | 25 | That file exceeds 100 KB raw diff |
| PR-D | 1,000 | Max 10 KB | 230 | Exceeds 200 files |

For each PR:
1. Identify the exceeded threshold.
2. Choose loading individually or splitting the PR.
3. If files are minified/generated, decide whether Excluded files may be added.
4. State alternative review evidence needed if diff content is hidden.
5. Specify local Git commands to inspect files.

### 17.5. Part D — Simulating Excluded Files Governance

On the lab repository, propose patterns:

```text
# Minified bundles
*.min.js
*.min.css

# Generated maps
/dist/*.map

# Vendor
/vendor/**
```

Before saving, verify:
- Do patterns accidentally match source files?
- Do lockfiles require separate dependency review?
- Do files still appear in the file tree/list after exclusion?
- Is there a CI check verifying generated outputs?
- Do reviewers know diff content is hidden and can fetch/read files locally with Git?

### 17.6. Part E — Evaluation Record

```text
Repository / workspace: [lab]
Bitbucket repository size: [value]
Local count-objects size-pack: [value]
Top historical blobs: [path, SHA, size]
Current HEAD large files: [list]
Repository plan/limit: [Free/Standard/Premium; verify]
100 MB push setting: [enabled/disabled]
Git LFS candidates: [list + reason]
Packages/artifacts/object-storage candidates: [list + reason]

Pull request:
  PR ID: [id]
  Changed files: [count]
  Changed lines: [count]
  Per-file raw diff: [max bytes]
  Threshold exceeded: [yes/no, which]
  Display mode: [all/individual]
  Excluded patterns: [if any]
  Review evidence: [local diff, tests, generated checks]

Maintenance decision:
  [no rewrite / LFS migration / history rewrite]
Backup: [mirror location + verification]
Freeze window: [start/end]
Approver/owner: [role]
Post-change validation: [clone, LFS fetch, PR, pipeline]
```

## 18. Self-Check Questions

1. Why does deleting a file from HEAD not make historical blobs disappear automatically?
2. What do Bitbucket Cloud's 2 GB and 4 GB thresholds mean?
3. What total repository storage allowance does a Free workspace have per documentation?
4. How does the 100 MB file-block setting differ from total repository limits?
5. What does `git count-objects -vH` measure, and why does it differ from remote size?
6. Does `git ls-tree -r --long HEAD` detect files deleted from HEAD that remain in history?
7. Why might a mirror clone still exclude certain server-side references?
8. Does a Git ignore file automatically untrack already-committed files?
9. When should Git LFS be chosen over Packages/artifact repositories?
10. Why does a BFG migration require freezing the repository and backing up a mirror?
11. Which objects does a history rewrite alter?
12. Why might remote repository size not drop after a BFG migration?
13. Which data could be affected if server-side hidden PR refs are deleted?
14. What is the per-file diff limit in changed lines/raw bytes?
15. What are the total changed lines and maximum file count for a PR diff?
16. When a PR exceeds diff thresholds, does Bitbucket automatically block merging?
17. How does loading files individually differ from hiding diff content with Excluded files?
18. Does Excluded files remove files from Git or stop authorized users from reading them?
19. Why be cautious when excluding lockfiles/minified/generated files?
20. If the PR UI does not display a diff, which Git commands can reviewers use?
21. Why does running `git gc` on a developer machine not shrink server repository size?
22. After a history rewrite, why must all members re-clone the repository?

## 19. Completion Checklist

- [ ] I distinguish Git repository size, working tree, local `.git`, LFS, artifacts, and Packages.
- [ ] I understand the under-2 GB recommendation, 4 GB repository limit, and 1 GB total Free workspace storage.
- [ ] I know the setting blocking file pushes over 100 MB and how to inspect Advanced settings.
- [ ] I know how to measure the local object store with `git count-objects -vH`.
- [ ] I know how to find large files in HEAD and large blobs in history.
- [ ] I understand files deleted from HEAD can persist in older commits.
- [ ] I know ignore files only prevent untracked files from being added, not deleting history.
- [ ] I select Git LFS, Packages, Pipeline artifacts, or object storage according to data type.
- [ ] I know BFG rewrites history and requires mirror backups, freezes, and fresh-clone synchronization.
- [ ] I understand hidden server references can keep remote size from dropping and require Support.
- [ ] I know the per-file diff limit: 2,000 changed lines or 100 KB raw diff.
- [ ] I know the whole-PR limits: 8,000 changed lines and up to 200 files.
- [ ] I distinguish diff display limits from push/merge/repository size limits.
- [ ] I know how to enable loading files individually in PR settings.
- [ ] I understand Excluded files hides diff contents only; files remain in the file tree/list.
- [ ] I do not treat Excluded files as a security control or storage reduction.
- [ ] I split PRs by concern and maintain review evidence when diffs do not render.
- [ ] I combine PR reviews with tests, merge checks, generated-file checks, and Code Insights.
- [ ] I know cleanup requires backups, approvals, freezes, and post-change verification.
- [ ] I completed the lab using hypothetical metrics without rewriting real repositories.

**Conclusion:** Managing Bitbucket Cloud performance requires monitoring **both Git data accumulated over history and diff volume in PRs**. Keep repositories below recommended thresholds, block large build files, move binaries to LFS/Packages/appropriate storage, and rewrite history only with backups and synchronization plans. For PRs, knowing the 2,000 lines/100 KB per-file, 8,000 total lines, and 200-file limits helps teams organize effective reviews. **Excluded files changes presentation only**, while review quality must still be upheld via source inspection, CI, and accountable reviewers.

## Official References

- [Reduce repository size — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/)
- [What are the repository and file size limits? — Atlassian Documentation](https://confluence.atlassian.com/bbkb/what-are-the-repository-and-file-size-limits-1167700604.html)
- [Check repository size and identify large files — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-check-your-repositorys-size-and-identify-large-files/)
- [Maintain a Git repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/maintain-a-git-repository/)
- [Use BFG to migrate a repo to Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/)
- [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/)
- [Storage policy for Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/)
- [Limits for viewing content and diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/)
- [Exclude files from pull request diffs — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/exclude-files-from-pull-request-diffs/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Set up and use Packages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-packages/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Git count-objects — Git Documentation](https://git-scm.com/docs/git-count-objects)
- [Git rev-list — Git Documentation](https://git-scm.com/docs/git-rev-list)
- [Git cat-file — Git Documentation](https://git-scm.com/docs/git-cat-file)
- [Git diff — Git Documentation](https://git-scm.com/docs/git-diff)
