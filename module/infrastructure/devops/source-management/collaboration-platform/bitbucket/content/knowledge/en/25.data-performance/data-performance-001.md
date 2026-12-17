# Choosing Git LFS for Large Files and Configuring Tracking Rules

In a Bitbucket repository, Git is well suited for storing **source code and text files** because changes can be compressed, compared, and merged. However, Git generally does not handle multiple versions of **large binary files** efficiently: even a single design image, audio file, test data package, or video modified multiple times can cause Git history to grow significantly. Beginners often solve this by pushing everything to Git or deleting the file in the current commit and believing the repository is now lightweight; neither approach solves long-term storage issues.

**Git Large File Storage (Git LFS)** moves **large file content** out of the Git object store and stores it on an **LFS storage server**; Git history only records a **small text pointer** referencing that content by SHA-256 and size. With Bitbucket Cloud, LFS integrates with repository access permissions and has a **separate storage quota per plan**. As a result, source code, branches, and pull requests (PRs) continue to be managed by Git, while downloading large bytes can be controlled separately.

This lesson belongs to the **Data and Performance** chapter of the **COLLABORATION_BITBUCKET** module: learners manage Bitbucket collaboration across workspaces, Git repositories, permissions, branches, PRs/code reviews, and apply merge checks, Bitbucket Pipelines, webhooks, runners, and security when handling large assets for testing and release.

> **Principle:** Choose Git LFS only when **a file genuinely needs to be versioned alongside source code** and retrieving older versions is important. Start with **`git lfs track` and commit `.gitattributes`**; verify the file is stored as an LFS pointer rather than a Git blob. Files already in Git history **do not disappear automatically** merely by adding a tracking pattern. If you want to shrink historical Git history, a **separate migration project** is required—with backups, a push freeze, PR/fork impact assessment, and approval to rewrite history.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the difference between a **Git blob**, **LFS pointer**, **LFS object**, and the actual working-tree file.
2. Classify files that belong in regular Git, Git LFS, `.gitignore`, or a separate artifact/object storage repository.
3. Identify decision factors: **size, change frequency, diff/merge capability, versioning needs, and storage limits**.
4. Install/verify the Git LFS client and configure `git lfs install`.
5. Configure `git lfs track` using proper patterns, understand, and commit `.gitattributes`.
6. Verify using `git check-attr`, `git lfs ls-files`, and pointer contents in Git history.
7. Choose how to convert files already managed by Git using `git add --renormalize` **without rewriting past history**.
8. Know when `git lfs migrate import`/BFG is needed, and why **history rewrite + force push** requires a team-wide change plan.
9. Configure **Bitbucket Pipelines `clone: lfs: true`** when CI actually needs LFS bytes, and perform selective downloads when wanting to reduce time/network usage.
10. Forecast **Git LFS quota**; understand Bitbucket Cloud's current limitations regarding **forks, transfers, archives, and LFS file locking**.
11. Debug missing/404 LFS objects, credential errors, quota exhaustion, missing client, pointer-only checkouts, and CI failing to download assets.
12. Build operational policies and safe hands-on exercises in a sandbox repository.

## 2. How Git Stores Files and Why Binary Files Cause Problems?

Git stores snapshots of files via **Git objects** and uses history to describe changes. For source code, text edits are usually packed/compressed efficiently by Git; diffing and merging are also easy to inspect.

For binary files:

- A 150 MB `demo.mp4` video edited 10 times can create multiple large data versions in history.
- A Photoshop `design.psd` file generally cannot be merged line-by-line like code.
- Deleting `design.psd` in a new commit **does not delete** older copies from existing commits.
- Every regular Git clone/fetch must handle the corresponding object history, including bytes that developers do not need in their working version.
- The PR browser diff cannot provide meaningful code review for all binary formats.

**Do not apply a fixed number such as "every file over 5 MB must go into LFS" to every project.** Size is one variable; rate of change, consumers, and storage cost also matter. A 4 MB CSV may need regular diff/merge; a 3 MB binary model changed 100 times may warrant LFS.

### History Growth Example

Suppose a training video is modified eight times, each copy around 125 MB, and Git cannot deduplicate/compress it effectively:

~~~text
Version 1 : 125 MB
Version 2 : 125 MB
...
Version 8 : 125 MB
Total raw data across 8 versions ≈ 1,000 MB
~~~

This is an approximate example, **not an exact formula for calculating Git repository size or an LFS bill**: the system may compress/deduplicate, retain various refs, and meter quota in its own way. However, it illustrates the core issue: **history still preserves versions**, not just the file at HEAD.

## 3. How Does Git LFS Work?

### 3.1. Two Storage Locations, Two Objects

~~~mermaid
flowchart LR
    W["Working tree: assets/hero.psd (actual 80 MB file)"] --> ADD["git add via LFS clean filter"]
    ADD --> P["Git repository: tiny pointer text"]
    ADD --> O["LFS storage: 80 MB file bytes, SHA-256 object"]
    P --> BB["Bitbucket Cloud Git repository/commits"]
    O --> L["Bitbucket Cloud Git LFS store"]
    BB --> CL["git clone / git checkout"]
    L --> SM["Git LFS smudge / pull: download actual file"]
    CL --> SM
    SM --> LOCAL["Working tree checkout: assets/hero.psd (80 MB)"]
~~~

When adding a file matching an LFS tracking pattern:

1. **`git add`** passes the file content through the **LFS clean filter**.
2. The Git index/commit receives a **pointer** containing the SHA-256 (`oid`) and `size`.
3. Git LFS holds/stores the actual content as an object that can be uploaded to remote LFS storage.
4. During `git push`, Git and LFS upload their respective data parts via Git LFS mechanisms/hooks.
5. During `clone/checkout/pull` on a machine with the Git LFS client and permissions, LFS can **smudge/download** the real content into the working tree.

### 3.2. Example Pointer Structure

~~~text
version https://git-lfs.github.com/spec/v1
oid sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
size 83886080
~~~

The sample pointer above represents an **80 MiB** file and uses a placeholder SHA-256. In a real repository, `oid sha256` has **64 hex characters computed from the exact file bytes**. Git LFS does not store the entire 80 MiB file as a new Git blob for that commit; Git only holds a few lines of text.

**Must distinguish:**

| Where Observed | Content When LFS Works Properly |
| --- | --- |
| File open in the working tree | Actual bytes of the binary file |
| `git show HEAD:assets/hero.psd` | Pointer text, not the actual PSD |
| Bitbucket Git commit | Pointer of the revision |
| Git LFS remote object store | Actual file by OID/digest |
| CI without downloading LFS | May only see the pointer; build/test will produce wrong results or fail |

A pointer **is not encrypted data**. It reveals that an LFS object exists, its hash, and its size; anyone with Git and LFS read access under the effective configuration can retrieve the bytes.

### 3.3. What Is Git LFS Not?

- **Not a Git branch** or a Git submodule.
- **Not `.gitignore`**: files are still versioned, only changing where bytes are stored.
- **Not a compression tool** guaranteeing size reduction for individual files: binary data still exists in LFS.
- **Not an independent backup**: losing LFS objects can render old pointers unusable.
- **Not a secret vault or end-to-end encryption**; repository access and secret handling still require separate policies.
- **Not an artifact repository** suitable for all builds, images, or npm/NuGet/PyPI packages.
- **Not a binary locking system on Bitbucket Cloud**: Atlassian documentation states **LFS file locking is currently not supported**.

## 4. Deciding Between Regular Git, Git LFS, Ignore, or a Registry

| Data Type | Typically Suitable Storage | Reason |
| --- | --- | --- |
| `src/index.ts`, `pom.xml`, `Dockerfile`, YAML | **Regular Git** | Small, diffs/merges well |
| `README.md`, text/Markdown docs | **Regular Git** | Line-by-line change review |
| Binary PSD/AI/CAD drawings needed with releases | **Git LFS** | Needs per-commit versioning, large binary |
| Source video/audio/media updated with the project | **Git LFS** if within quota | Binary and needs history |
| Fixed 30 MB test dataset used in CI | **Consider LFS** | Needs commit-specific fixture |
| Multi-TB datasets, frequently changing ML training datasets | **Object storage/data versioning** | LFS quota/network/clone is suboptimal |
| `dist/`, `node_modules/`, `target/`, `bin/`, cache | **`.gitignore`** | Generated outputs, rebuildable |
| `app.jar` built by CI for deployment | **Artifact/Packages registry** | Needs build provenance, retention, and independent versioning |
| OCI/Docker image | **Container registry** | Pull/publish images by digest |
| Production database dump | **Protected backup store** | Contains sensitive data, separate retention/DR |
| `.env`, API tokens, private keys | **Secret manager** | Do not commit to Git/LFS |
| Large file sent once to a client | **Approved object storage or file sharing** | Does not need Git history |

### 4.1. Quick Decision Matrix

~~~mermaid
flowchart TD
    A["Have a large file to manage?"] --> B{"Is it a secret, PII, or DB dump?"}
    B -->|"Yes"| SEC["Security/backup store, NOT Git/LFS"]
    B -->|"No"| C{"Is it a rebuildable generated output?"}
    C -->|"Yes"| I["Ignore + artifact/Packages registry when needed"]
    C -->|"No"| D{"Needs versioning tightly coupled to Git commits?"}
    D -->|"No"| O["Object storage/data/artifact registry"]
    D -->|"Yes"| E{"Text that diffs/merges well?"}
    E -->|"Yes"| G["Regular Git"]
    E -->|"No, binary or very large"| L["Evaluate Git LFS quota, forks, CI, backup"]
~~~

### 4.2. Setting Project-Specific Thresholds

Example of an **internal** policy, not an Atlassian limit:

~~~text
Text files:
  Allow regular Git if review/diff is appropriate.
Binary files < 10 MB:
  Can use regular Git depending on edit frequency.
Binary files 10–100 MB:
  Review Git LFS if per-commit versioning is needed.
Binary files > 100 MB:
  Require owner decision between LFS or object store.
Generated artifacts:
  Do not commit regardless of size.
Secrets/production data:
  Prohibited in Git and LFS.
~~~

The `10 MB` and `100 MB` marks are **illustrative evaluation thresholds**. For teams with many members on mobile networks or external workspace forks, thresholds may be lower; for separately managed datasets, even a 2 MB file may belong in a data registry for compliance reasons.

## 5. Prerequisites Before Configuration

### 5.1. Permissions and Repository

1. An existing **Bitbucket Cloud repository**.
2. Learner has **Read/Write** access per the hands-on lab on the sandbox repository.
3. Local machine has **Git** and **Git LFS client** installed.
4. Clone/push permissions via SSH or current HTTPS/API token; do not use an SAML web password as a Git CLI password.
5. Sufficient workspace Git LFS storage quota or a plan to purchase/migrate data.
6. Reasonable `.gitignore` in place and no secrets in assets about to be uploaded.
7. For team repositories, `.gitattributes` changes are reviewed via PR.

**A developer having Write permission does not mean they can force-push or edit a protected `main`.** Test workflows should be run on a feature branch followed by a PR.

### 5.2. Checking Git and Git LFS Versions

~~~bash
git --version
git lfs version
git status --short --branch
git remote -v
~~~

If `git lfs version` returns “git: 'lfs' is not a git command”, Git LFS is not installed or `PATH` is misconfigured. Download Git LFS from the official source/trusted package manager:

- **Windows:** Git for Windows often bundles it, or install Git LFS separately via an appropriate installer.
- **macOS:** organization-approved package manager, e.g., `brew install git-lfs` when Homebrew is available.
- **Linux:** distro package manager, e.g., `apt install git-lfs` in Ubuntu/Debian environments with appropriate admin privileges.

After installation:

~~~bash
git lfs install
git lfs version
~~~

`git lfs install` configures filters/hooks for the machine's Git user. If you do not want to alter global user configuration, inside a specific repository you can use:

~~~bash
git lfs install --local
~~~

**Do not run both just to "be sure."** Choose the installation scope according to machine management and team needs. For CI containers or other runners, **Git LFS must be installed separately in that environment** when scripts must invoke the client.

### 5.3. Checking the Repository Root

~~~bash
git rev-parse --show-toplevel
git status --short
git branch --show-current
~~~

Running `git lfs track` at the **repository root** is the easiest way to manage a unified `.gitattributes`. If the repository already has `.gitattributes` with other rules (line endings, linguist, export-ignore, merge driver, etc.), **review and append rules** rather than deleting existing contents.

## 6. Configuring `git lfs track` for Specific Formats

### 6.1. Basic Syntax

~~~bash
# Inside the root of the sandbox repository.
git lfs track "*.psd"
git lfs track "*.mp4"
git lfs track "*.wav"

# Inspect tracked patterns.
git lfs track
~~~

**Quotes around wildcards are critical.** If you write `git lfs track *.psd`, the shell may expand `*.psd` into files currently present in the working directory, making the tracking rule differ from your intent or fail to track future files.

### 6.2. `.gitattributes` Created/Modified

~~~gitattributes
*.psd filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
*.wav filter=lfs diff=lfs merge=lfs -text
~~~

Meaning:

- `*.psd`: file pattern to manage via LFS.
- `filter=lfs`: clean/smudge filter converting between the real file and pointer.
- `diff=lfs`: diff driver for LFS.
- `merge=lfs`: merge driver for LFS.
- `-text`: do not perform text normalization on binaries as if the content were source code.

Do not manually edit the attributes string without understanding it; `git lfs track` produces consistent syntax. Some other Git attributes may override rules by location/precedence; verify **each actual file** after adding.

### 6.3. Tracking a Specific Filename or Directory

~~~bash
# Specific filename, not tracking all *.bin files.
git lfs track "assets/brand/logo-original.psd"

# wav files directly inside the recordings directory.
git lfs track "assets/recordings/*.wav"

# If the filename contains glob characters such as [ or ], use:
git lfs track --filename "assets/design/project [final].psd"
~~~

For directories with multiple nested levels, **do not assume a `*` wildcard matches every level**. Git attributes/Git LFS documentation has specific pattern rules; after configuring, always run `git check-attr` on **actual paths at each depth** to confirm.

**Avoid `git lfs track "*.*"` or tracking the entire repository indiscriminately.** Doing so can push `.js`, `.md`, `.yml` into LFS, breaking diff/review and unnecessarily increasing storage.

### 6.4. Committing `.gitattributes`

~~~bash
git status --short
git diff -- .gitattributes
git add .gitattributes
git diff --cached -- .gitattributes
git commit -m "Configure Git LFS for versioned design and media files"
~~~

In a collaborative codebase, push to a **feature branch**, open a PR, and review before merging. If asset files are added in the same branch, `.gitattributes` and new files can be committed in the same PR, but the rules must be in effect before running `git add` on large files.

**A `.gitattributes` sitting only on Person A's machine without being committed/pushed will not automatically reach Person B**, easily causing Person B to commit binaries as regular Git blobs.

## 7. Adding a New File with LFS Rules

Suppose the repo has an authorized file `assets/design/hero.psd`. Once `.gitattributes` contains `*.psd filter=lfs ...`:

~~~bash
git check-attr filter diff merge -- assets/design/hero.psd
git add assets/design/hero.psd
git status --short
git lfs status
git commit -m "Add versioned hero design asset via Git LFS"
git lfs ls-files
~~~

Expected output of `git check-attr`:

~~~text
assets/design/hero.psd: filter: lfs
assets/design/hero.psd: diff: lfs
assets/design/hero.psd: merge: lfs
~~~

`git lfs ls-files` lists files currently managed via LFS in the index/history; it **does not need to re-download all objects** just to display the list.

Pushing the branch:

~~~bash
git push -u origin feature/lfs-design
~~~

Only run when the branch actually exists and the user has push permissions. In a real workflow, observe the LFS upload status in the output and then open a PR; do not push binary files directly to a protected branch just to test Git LFS.

### 7.1. Verifying Bytes and Pointers

~~~bash
# View file in working tree without printing binary to terminal.
ls -lh assets/design/hero.psd

# View the pointer stored by Git (this command does NOT print the full PSD file).
git show HEAD:assets/design/hero.psd

# View info about LFS files in the commit.
git lfs ls-files
~~~

For a proper LFS file, `git show HEAD:...` prints **three pointer lines**. In the working tree, `ls -lh` reports the real file size if LFS downloaded/checked out successfully. **Do not use `cat assets/design/hero.psd` to test**, because the file may be a large binary.

### 7.2. Not Every File with the Extension Is LFS

`git check-attr filter -- assets/design/hero.psd` returning `lfs` means **the rule applies to that path**, but **does not by itself prove the committed revision is an LFS pointer**. To conclude with certainty, combine:

1. `git check-attr` is correct.
2. `git lfs ls-files` includes the path after indexing/committing.
3. `git show HEAD:<path>` shows a pointer once the commit exists.
4. A test clone/checkout retrieves the real bytes.

Especially when changing rules on an older repository, (1) passing while (2)/(3) fail is a common configuration mistake.

## 8. `.gitattributes`, `.gitignore`, and `.lfsconfig`: Distinguishing Them

| File | Controls | Committed? | Stores Secrets? |
| --- | --- | --- | --- |
| `.gitattributes` | Git filters, diff/merge/text attributes, LFS patterns | **Yes**, so the whole team uses it | No |
| `.gitignore` | Which untracked files Git ignores when adding | **Yes** | No |
| `.lfsconfig` | Repo-level versioned LFS endpoint/config when needed | **Only with clear reason and review** | **Must not contain credentials** |
| `.git/config` | Local repository/remote configuration | Normally **no** | Avoid embedding tokens |
| Git credential manager/SSH agent | Remote access credentials | No | Stored per security policy |

### 8.1. Both Rules Can Coexist

~~~gitignore
# Generated outputs not placed into Git or LFS.
dist/
build/
node_modules/
.env
*.log
~~~

~~~gitattributes
# Versioned binary assets placed into Git LFS.
*.psd filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
~~~

If `build/render.mp4` is ignored, it **should not be committed**, even though the `*.mp4` extension is tracked by LFS. `.gitignore` prevents untracked files from entering the index; `.gitattributes` determines **how a file is stored once added**.

### 8.2. Tracked Files Are Not Automatically Ignored

If `build/app.zip` is already in Git history, adding `build/` to `.gitignore` **does not automatically delete the file from Git**. Stopping tracking of generated files requires an intentional index/commit change; removing old copies from history is a **separate history rewrite problem** from simply adding an ignore rule.

## 9. Moving Existing Files at HEAD to LFS Without Changing Past History

### 9.1. Common Issue

A repository contains a 120 MB `assets/archive/scene.psd` file already committed with regular Git. The team adds:

~~~bash
git lfs track "*.psd"
git add .gitattributes
git commit -m "Add LFS rule for PSD"
~~~

**This does not automatically convert the old 120 MB Git blob into a pointer.** The existing file may remain in Git storage; Git LFS/Git attributes on the working tree may even report unexpected modifications.

### 9.2. Converting Content in a New Commit via Renormalize

The Git LFS FAQ explains, on Git versions supporting `--renormalize`:

~~~bash
# Must be on a clean working tree with the LFS client installed.
git status --short
git lfs track "*.psd"
git add .gitattributes

# Target only intended paths, avoiding staging unrelated files.
git add --renormalize assets/archive/scene.psd
git diff --cached --stat
git diff --cached -- .gitattributes
git status --short

# After reviewing staged files:
git commit -m "Convert current design asset to Git LFS"
git lfs ls-files
git show HEAD:assets/archive/scene.psd
~~~

**This operation creates a new commit**; it is not read-only. Perform it only on an approved sandbox/feature branch; verify staged files before `git commit`. If there are many extensions, one option mentioned in documentation is `git add --renormalize .`, though it may stage more files than expected due to line endings/other attributes; review the entire diff.

### 9.3. What Does It Solve and What Does It Not Solve?

| Outcome | Yes? |
| --- | --- |
| New revision of `scene.psd` is an LFS pointer | **Yes**, if attributes/filters run properly |
| Subsequent commits use LFS when editing this file | **Yes**, per current rules |
| SHAs of all older commits remain unchanged | **Yes**, no history rewrite |
| 120 MB Git blob in older commits is deleted | **No** |
| Git repository history immediately shrinks by gigabytes | **Cannot be expected** |
| Force push to `main` needed | **No**, if only creating a new commit/PR |

This is a safe choice if the goal is **stopping new growth** without accepting the risk of changing historical hashes. If the repository is already near the Cloud Git storage limit and **binary blobs must be removed from the entire history**, migration in Sections 10–11 is needed.

## 10. Migrating History to LFS: Distinction from Adding Tracking

### 10.1. When to Consider?

- The repository has **many versions of large binaries** committed before Git LFS was introduced.
- The Bitbucket Git repo grows too fast, clone/fetch is slow; older Git objects need reduction.
- The Git repo size is near Cloud's default limit, not just LFS quota.
- The organization wants a new policy and accepts **rebuilding the entire ref history**.

**Do not rewrite production Git history if you only need to put a new asset into LFS.** The method in Sections 6–7 is sufficient.

### 10.2. Two Tools and Their Impact

| Approach | What Changes? | Impact |
| --- | --- | --- |
| `git add --renormalize` in a new commit | Converts only the current snapshot to LFS | Preserves old commit SHAs; old Git blobs remain |
| `git lfs migrate import --everything` | Converts matching blobs in reachable history | **Rewrites Git commit SHAs**, requires coordinated push |
| **BFG Repo-Cleaner** | Migrates/cleans history per function | Rewrites Git history; must verify BFG version/rules |
| Deleting file from HEAD | Creates commit removing current file | **Does not delete** old Git blobs |
| Deleting LFS object from Bitbucket UI | Removes bytes on remote LFS | Can **break checkout of older commits** |

### 10.3. Why Is Rewriting History Dangerous?

Example:

~~~text
BEFORE:
  A -- B -- C -- D (main)
         \
          E -- F  (feature)

AFTER migrate:
  A'-- B'-- C'-- D' (main)
         \
          E'-- F' (feature)
~~~

After migrating:

- Commit SHAs may change, even for many commits that do not directly contain binaries.
- Open PRs based on old SHAs/refs may conflict, lose context, or need recreation.
- Tags and CI statuses attached to old commits may no longer map as before.
- Old clones/forks can push stale history back, reintroducing large Git blobs to the repo.
- Branch restrictions may block force pushes; never bypass them using unapproved admin tokens.
- Old references may still exist on the server/internal refs/PR metadata; cleaning Git objects after a rewrite may require **Atlassian Support**, and carries a risk of losing PR metadata.

### 10.4. Pre-Migration Checklist

1. Identify **repo owner, security owner, change approver**, and compelling reason.
2. Inventory **branches, tags, forks, open PRs, bots, pipelines, webhooks**, and release references.
3. Determine the exact patterns to convert; avoid `*.js`/`*.py` or unintended assets.
4. Forecast **Git LFS storage for all historical versions**, not only the current working tree.
5. **Freeze pushes** and notify all contributors to push/back up unpushed changes.
6. Create a **Git mirror backup** and store all existing LFS objects per runbook.
7. Run a **trial migration in a new sandbox repository**; measure size, commits/tags, and check out representative revisions.
8. Finalize branch protection/force push window and who executes the change.
9. Prepare a re-clone plan and instructions for restoring the team's local branches.
10. Have a viable rollback plan from backup before modifying the real remote.

## 11. `git lfs migrate` and BFG: Reference Examples, Do Not Run on Production Immediately

### 11.1. Surveying First with `git lfs migrate info`

In a **backed-up test clone**:

~~~bash
# View file-type statistics across all reachable refs.
git lfs migrate info --everything
~~~

The `info` command is an **inspection** option before transforming; it can be CPU/disk intensive on large repos. Verify the clone actually has all refs the organization wants to evaluate.

### 11.2. Import Command for Syntax Reference Only

~~~bash
# DO NOT RUN ON PRODUCTION REPOSITORIES WITHOUT APPROVAL.
# This command rewrites history in the working copy / migration clone.
git lfs migrate import --include="*.psd,*.mp4" --everything
~~~

- `import`: converts Git blobs matching patterns into LFS pointers.
- `--include`: list of patterns to convert, **not every file**.
- `--everything`: examines all refs visible to the tool within documentation scope; verify fetched branches/tags and which refs are actually updated.
- Running the command **does not automatically modify the remote**; bringing the new history to Bitbucket usually requires force-pushing approved refs.

**Do not present a bare `git push --force --all` command as a "next step" in exercises.** Any remote modification requires a change window, scoped refs/tags, backup, testing, branch restriction handling, and approver sign-off. Do not force-push a real project's `main` just to "clean files up to make it lighter."

### 11.3. Atlassian Guidance on BFG

Atlassian provides documentation **Use BFG to migrate a repo to Git LFS**. The guide covers converting file blobs in history, declaring new tracking rules, and **having all collaborators replace local clones with the new history**.

BFG and `git lfs migrate` are not scripts to copy-paste into any repo without review. For large repos where BFG hits memory limits, Atlassian also has a KB illustrating `git lfs migrate` as an alternative.

### 11.4. After a Successful Migration

~~~text
1. Verify main/tags refs point to the migrated history.
2. Verify LFS pointers and downloadable bytes at HEAD and older tags.
3. Compare source code (outside converted assets) against backup.
4. Check actual LFS quota and Git repo size.
5. Require collaborators to install Git LFS and re-clone per runbook.
6. Verify CI clone, PR review, merges, forks, and release/build references.
7. Confirm no bot pushes old refs back.
8. Save old SHA → new SHA mapping when traceability is needed.
9. Retain backups until the end of the rollback/audit window.
~~~

## 12. Git Repository Quota Differs from Git LFS Quota

### 12.1. Two Storage Areas

On Bitbucket Cloud, measure **Git repository storage** and **Git LFS storage** separately:

| Component | What It Contains? | Example Calculation and Limits |
| --- | --- | --- |
| **Git repository** | Commits, trees, Git blobs/pointers, refs/history | Bitbucket recommends keeping repos under **2 GB** and docs state a **4 GB** repository limit on supported plans |
| **Git LFS storage** | Actual content of LFS objects | Quotas of **1/5/10 GB** for Free/Standard/Premium |
| **Pipelines artifacts** | Build/report files passed between CI steps | Separate retention/capacity, **not LFS** |
| **Packages Storage/Network** | OCI images, npm/NuGet/PyPI packages | Separate meters, **not counted into LFS quota as the same data type** |
| **External object storage** | Datasets, releases, backups | Pricing/retention/permissions determined by the separate provider |

### 12.2. Regular Git Repository Limits

Atlassian's **Reduce repository size** documentation states:

- Recommends keeping repositories **under 2 GB** for stable clone/fetch and server operations.
- Around **2 GB**, Bitbucket may display a warning.
- A **4 GB Git repository** limit is described in Cloud docs for Standard/Premium plans; when exceeded, further history pushes may be rejected until size is reduced.
- For a **Free workspace**, updated documentation specifies a separate **1 GB total repository storage across the workspace**.

**Do not interpret the 4 GB Git repo limit as "each LFS file can only be 4 GB."** Git history stores a **few-line pointer**, while LFS binaries reside under a different quota/endpoint.

### 12.3. Single LFS File Limit: Inconsistency in Atlassian Documentation

Two Atlassian Cloud pages currently coexist:

- **Storage policy for Git LFS** and **Current limitations for Git LFS** state there is no size limit on a single pushed LFS file.
- **Manage large files with Git LFS** warns that **media uploads have a 5 GB limit**, and larger files may fail.

Because these guides are **not consistent**, do not promise that a **6 GB, 10 GB, or 20 GB** file is guaranteed to upload. For assets near or above 5 GB:

1. Verify the workspace's actual API, plan, and endpoint conditions.
2. Test uploading non-sensitive data in a sandbox repository.
3. Contact Atlassian Support to confirm the limit applicable to that case.
4. Consider object storage/data registries for very large files.

**Total GB quota and single-file size limit are two different issues.**

## 13. LFS Quota by Plan, Viewing Usage, and Overage Fees

### 13.1. Reference Allowances

According to **Storage policy for Git LFS with Bitbucket**:

| Cloud Plan | Reference LFS Storage Included |
| --- | ---: |
| **Free** | **1 GB** |
| **Standard** | **5 GB** |
| **Premium** | **10 GB** |
| **Academic** (if separate entitlement applies) | **5 GB**, check applicable terms |

This is **LFS storage**, not file count, commit count, CI minutes, or regular Git repository size. Multiple versions of the same asset **can all consume storage**.

### 13.2. Viewing Usage in Bitbucket

With appropriate admin permissions:

~~~text
Bitbucket Cloud
  → select workspace
  → Workspace settings
  → Git LFS (if menu appears under the workspace model)
  → view storage used/available and repository LFS files
~~~

In the new organization billing model:

~~~text
https://admin.atlassian.com
  → select organization
  → Billing and subscriptions / Usage
  → Meters → Git LFS Storage
~~~

Because Atlassian is evolving how usage is managed/metered, **displayed scopes and menus may vary**. Cross-check both workspace metrics and the organization invoice; do not assume every workspace receives the exact same independent quota.

### 13.3. Additional Storage Fees

According to current storage policy/management pages, a reference rate is **USD 10/month per additional 100 GB LFS block** on supported plans/purchasing mechanisms. **Do not prorate 0.1 GB as USD 0.01** if the billing mechanism uses **100 GB blocks**.

Example:

~~~text
Standard workspace has 5 GB LFS allowance.
Currently using 5.4 GB, 0.4 GB over.
Actual cost depends on the billing cycle and how additional 100 GB blocks are provisioned.
Do not take 0.4 / 100 × 10 USD as a guaranteed invoice amount.
~~~

All fee figures are **reference values from Atlassian sources checked as of December 2026**, and may change by contract, plan, billing engine, promotions, or taxes.

### 13.4. What Happens When LFS Quota Runs Out?

Atlassian troubleshooting notes that Bitbucket Cloud may **reject pushing LFS objects** if doing so exceeds workspace quota. Proper actions:

1. Inspect the repo/workspace and actual LFS storage usage.
2. Verify whether new files truly need versioning via LFS.
3. Adjust policy to reduce version churn from future commits.
4. Purchase additional capacity if the plan/contract permits.
5. Migrate to an appropriate store if long-term large data is needed.
6. Do not delete historical objects without backups just to let pushes continue.

## 14. Managing LFS Versions and Growth Cost

### 14.1. What Does Editing One File Many Times Mean?

Suppose the design file `assets/main.psd` (200 MB) is saved across 12 revisions:

~~~text
Current file size                    : 200 MB
Assuming 12 independent revision bytes: 12 × 200 MB = 2,400 MB
Long-term storage cost               : depends on unique/deduped objects and quota
~~~

Each revision's LFS pointer in Git is only a few lines, but **the actual media objects must still be stored** if historical checkout is required. Git LFS does not magically turn 12 revisions into 200 MB.

### 14.2. Policies to Curb Growth

- Put only **source assets needing collaboration and versioning** into LFS.
- Avoid committing rendered exports after every experiment; store them in an artifact/object store.
- Use an asset release process with an owner and rules on when revisions are created.
- Review if an LFS file is changing repeatedly solely due to unnecessary metadata/timestamps.
- Do not duplicate the same heavy video across multiple paths due to lack of a reuse strategy.
- Monitor workspace/organization quota and forecast monthly.
- Use hashes to determine whether a file actually changed bytes or was merely renamed/moved.
- Plan off-Bitbucket long-term storage for critical disaster-recovery assets.

### 14.3. Should Old LFS Files Be Cleaned Up to Reduce Quota?

**Exercise extreme caution.** Deleting a current file from Git does not remove all old versions; deleting an **LFS object on Bitbucket** is an action that can render **every branch/tag/commit containing that pointer uncheckoutable**.

Atlassian emphasizes that remote LFS object deletion **has no recovery mechanism like `git rm`**. You must identify all dependent refs, back up the bytes, verify retention policies, obtain legal/compliance confirmation, and get approval before deleting remotely.

## 15. Bitbucket Pipelines: Must Enable LFS Download When a Step Uses Binaries

### 15.1. Pipelines Does Not Download LFS by Default

According to **Git clone behavior**, in Bitbucket Pipelines:

~~~yaml
clone:
  lfs: false
~~~

is the default unless declared otherwise. Therefore, a step may see a pointer for `assets/fixture.bin` instead of the real binary content.

**This is a very common error:** local developers have LFS so tests pass, whereas Pipelines only clones the pointer so tests fail with invalid archive, image decoder failure, or missing data.

### 15.2. Enabling for a Specific Step

~~~yaml
image: atlassian/default-image:4

pipelines:
  pull-requests:
    '**':
      - step:
          name: Verify versioned media fixture
          clone:
            lfs: true
          script:
            - git check-attr filter -- assets/test-data/fixture.bin
            - test -f assets/test-data/fixture.bin
            - sha256sum assets/test-data/fixture.bin
            - echo "Compare computed digest to an approved fixture checksum"
~~~

The example requires the repository to have **`assets/test-data/fixture.bin`** already tracked by LFS. It **does not automatically compare the hash against a trusted value**; in a real pipeline, add a check with an expected checksum and fixture processing tests. Do not expose sensitive binaries or tokens in logs/artifacts.

**Enable `clone.lfs: true` at the step level**, rather than globally, when only some steps need assets. This avoids downloading heavy media in every lint/unit test step.

### 15.3. Enabling Globally When Every Step Needs It

~~~yaml
clone:
  lfs: true

pipelines:
  default:
    - step:
        name: Test with LFS data
        script:
          - echo "All steps using inherited clone option can download LFS"
~~~

The advantage is simplicity; the downside is **every step may download LFS**, increasing time/network/cost. Atlassian documentation **recommends enabling it only on steps that need it** or pulling selectively.

### 15.4. Working Directory vs. Artifacts Differ

| Moment | File Source |
| --- | --- |
| Clone with LFS enabled | Git pointer + downloading bytes from remote LFS |
| Step running tests | Working tree has actual files when download succeeds |
| Step producing build output | New files in working tree/build container |
| `artifacts` upload | Stores listed build/report files per Pipelines rules |
| Another step downloading artifacts | Retrieves outputs from Pipelines artifact storage, **not LFS storage** |

If a file is a **CI build artifact**, do not put it into Git LFS just so a later step can read it. Use **Pipelines artifacts** or an appropriate registry.

## 16. Selective LFS Downloads in Pipelines and Locally

### 16.1. Why Is Selective Download Needed?

Suppose a repo has:

~~~text
assets/design/hero.psd       80 MB
assets/videos/tutorial.mp4  900 MB
test/fixtures/sample.zip     30 MB
src/                         source code a few MB
~~~

A step running only integration tests on `sample.zip` **does not need to download `tutorial.mp4`**. Always enabling full LFS clone can waste significant time and bandwidth on unrelated data.

### 16.2. Using `git lfs pull --include`

Atlassian documentation describes cloning without downloading all LFS objects, then pulling only the needed paths:

~~~bash
# Requires host/container to already have git-lfs and remote LFS read permission.
git lfs version
git lfs pull --include="test/fixtures/sample.zip" --exclude=""

# Then run the real test against the downloaded bytes.
ls -lh test/fixtures/sample.zip
~~~

`--include` selects paths, while `--exclude=""` clears existing exclude filters in config when you want to allow specified paths. Only **one actual file** is requested in the example, without fetching full history by default.

### 16.3. Example Selective Pull Pipeline

~~~yaml
image: atlassian/default-image:4

pipelines:
  custom:
    fixture-smoke-test:
      - step:
          name: Fetch one fixture and validate
          clone:
            lfs: false
          script:
            - git lfs version
            - git lfs pull --include="test/fixtures/sample.zip" --exclude=""
            - test -f test/fixtures/sample.zip
            - sha256sum test/fixtures/sample.zip
            - echo "Compare against trusted checksum, then run tests"
~~~

**Prerequisite:** the image must include the Git LFS CLI. If `git lfs version` fails, use an **approved build image with Git LFS pre-installed** or install it via the image's package manager per policy. Do not assume every CI image includes the Git LFS CLI, and do not run `curl | bash` from random sources in a release pipeline.

### 16.4. Minimal Clone Locally

On a machine with the Git LFS client, when wanting a fast clone without immediately fetching binaries:

~~~bash
# Example environment variable disabling automatic LFS download during clone.
GIT_LFS_SKIP_SMUDGE=1 git clone git@bitbucket.org:commerce/checkout-api.git
cd checkout-api

# When fixtures are actually needed:
git lfs pull --include="test/fixtures/*.bin" --exclude=""
~~~

Paths and workspace are illustrative. **`GIT_LFS_SKIP_SMUDGE=1` does not remove LFS files from Git** — the working tree may hold pointers for undownloaded files. Do not use this as a blanket configuration for jobs that must process binary contents while forgetting the pull step.

## 17. Code Review, PRs, and Merge Checks with LFS Files

### 17.1. What Should Reviewers Look For?

In a PR modifying binaries:

- Does `.gitattributes` have the right pattern? Did it accidentally track source code?
- Does the commit actually contain a **pointer** rather than a large Git blob?
- Does the large file have licensing issues, provenance concerns, sensitive data, or malware?
- Is someone responsible for **binary validation** using dedicated tools?
- Does the asset scale fit quota and impact on clone/CI consumers?
- If file locking is needed but Bitbucket Cloud **does not support it**, how does the team handle conflicts?

**Pointer diffs only show that OID/size changed; they are insufficient for reviewers to understand image, audio, 3D, or model content.** Supplement with previews/validation, tests, signatures, or binary verification tailored to the data type and policy.

### 17.2. PR Workflow for Rule Changes

~~~text
Feature branch: feature/lfs-rules
  1. Developer adds LFS patterns.
  2. Commit .gitattributes and only intended assets.
  3. Run git check-attr + git lfs ls-files + git show HEAD:path.
  4. Pipeline enables clone.lfs true in steps needing binaries.
  5. Reviewer approves .gitattributes, file types, quota, security.
  6. Merge per workspace permissions and merge checks.
~~~

If Bitbucket Cloud Free/Standard only **warns on built-in merge checks**, users with merge permissions may still bypass checks depending on configuration; Premium can enforce when admins enable **Prevent a merge with unresolved merge checks**. **LFS tracking does not automatically alter merge permissions or quality gates.**

### 17.3. Binary Conflicts and Concurrent Edits

~~~text
Developer A edits assets/brand.psd on branch A.
Developer B edits the same file on branch B.
Both branches push valid LFS objects.
On merge, Git may encounter a conflict on the pointer/file.
Git LFS DOES NOT automatically merge Photoshop/CAD contents.
~~~

The solution is a **file ownership/edit scheduling process**, creating variants, or manually resolving conflicts using specialized tools. Do not advertise `git lfs lock` as a default fix on Bitbucket Cloud because **server locking is not supported** per current documentation.

## 18. Bitbucket Cloud Limitations: Fork, Repo Transfer, Archive, and Locking

The **Current limitations for Git LFS with Bitbucket** documentation describes limitations worth weighing **before adopting LFS**:

| Scenario | Documented Cloud Limitation | Consequence |
| --- | --- | --- |
| **Transferring a repository** with LFS | Standard transfer may be blocked | Requires managed migration/repo replacement |
| **Forking a repository** with LFS | LFS objects **are not automatically copied** to the fork | Fork clones may miss bytes/404 |
| **Downloading an archive** from branch/tag/repo | ZIP/archive contains **LFS pointers**, not real LFS files | Archives cannot serve as full backups |
| **LFS file locking** | **Not supported** on Bitbucket Cloud | Do not rely on `git lfs lock` for edit coordination |
| **Deleting an LFS object** | Deletion is not like `git rm`, may be unrecoverable | Checkouts of older revisions may break |

**These limitations may change** as Atlassian improves features; review current documentation and your tenant before major migrations/forks/transfers.

### 18.1. If the Workflow Uses Fork + PR

A fork can contain **pointers** referencing LFS bytes in upstream that the fork does not yet hold. According to Atlassian, the documented workaround is:

1. Clone the repository fork.
2. Add an upstream remote the user has read access to.
3. `git lfs fetch` objects from upstream.
4. Push needed objects into the fork's LFS store per permissions/quota.
5. `git lfs pull` to verify the working tree has real files.

**Do not run `git lfs push --all` indiscriminately on a public fork**: it may upload large amounts of bytes, require permissions/quota, and violate data rules. If open-source collaboration via forks is the primary workflow, **evaluate fork-LFS friction before adoption**.

### 18.2. Why Is an Archive URL Not Enough for Backup?

~~~text
Download ZIP of main branch
  ├── src/main.py                  (actual source text)
  ├── README.md                    (actual text)
  └── assets/hero.psd              (3-line pointer, NO 80 MB PSD)
~~~

If a release archival process relies on UI ZIP downloads, it can **miss critical assets**. You must clone the right ref + download LFS objects, verify SHA/size, and build the archive **from a hydrated working tree** (without accidentally bundling secrets).

### 18.3. Data Center and Cloud Are Not Identical

Bitbucket Data Center has its own Git LFS version/plugins/integrations and separate storage/permission policies. **Do not apply Cloud Free/Standard/Premium limits, Cloud forks, Cloud locking, or Cloud UI** directly to a Data Center instance. When migrating DC → Cloud, **both Git refs and LFS bytes** must be moved; Atlassian KBs note that **Migration Assistant does not automatically transfer all LFS objects** in certain workflows, requiring separate LFS fetch/push steps.

## 19. Properly Backing Up a Git Repository with LFS

### 19.1. Two Parts to Preserve

~~~mermaid
flowchart TD
    G["Git refs, commits, trees, .gitattributes/pointers"] --> B["Complete backup"]
    L["LFS objects holding actual bytes"] --> B
    B --> V["Verify restore: check out representative commit/tag"]
    V --> R["Compare LFS SHA-256 and file sizes"]
    R --> O["Recovery runbook + retention"]
~~~

Running only `git clone --mirror` for Git refs/objects **does not by default include all LFS media objects**. Running only `git lfs fetch --all` for LFS **does not replace Git history/refs backup**. Both must be combined and restore capability tested.

### 19.2. Conceptual Backup Runbook

~~~text
1. Approve backup timing and define repository/branches/tags scope.
2. Create a mirror of Git refs/objects using valid Read credentials.
3. Fetch LFS objects for all refs to preserve (git lfs fetch --all when appropriate).
4. Store data in a secure backup repository with sufficient capacity/retention.
5. Record metadata: repo UUID, source timestamp, refs, Git object hashes.
6. Verify LFS counts, SHA-256/sizes for sample assets and all assets if policy requires.
7. Test restore into a sandbox repository without overwriting origin.
8. Retain evidence/restore instructions and test periodically.
~~~

Do not treat this as instructions to run `git clone --mirror` and immediately delete the original repo: **clones with LFS may miss data if all refs were not fetched or LFS permissions differ**.

### 19.3. Distinguishing Backup from Migration

| Activity | Modifies Origin? | Purpose |
| --- | --- | --- |
| `git clone --mirror` | No | Back up Git objects/refs |
| `git lfs fetch --all` | Does not modify remote; downloads large bytes | Collect LFS objects visible to the tool |
| Restore test to a new sandbox | Writes to **sandbox** | Verify recoverability |
| `git lfs migrate import` | Rewrites local Git history | Convert storage format in refs |
| Force push new history to origin | **Yes, high risk** | Apply approved migration |
| Delete remote LFS objects | **Can break history** | Perform only under very strict cleanup policy |

## 20. Security and Confidentiality When Using LFS

### 20.1. Git LFS Must Not Be Used for Secrets

Do not commit:

- `.env` files containing API keys.
- RSA/SSH private keys, TLS private keys, production kubeconfigs.
- Database dumps containing PII/customer data.
- Sensitive licensing/license key files, tokens inside ZIP archives.
- Personal data/datasets without sharing authorization.

LFS **does not encrypt or hide data merely because Git stores a pointer**. Anyone with LFS object read access under the security model can download the real file, and a forked/downloaded asset can be copied outside Bitbucket.

### 20.2. Access Permissions

- Repository **Read** under Bitbucket's model governs clone/download access to associated assets.
- **Write** is required to push LFS objects/refs and is subject to branch restrictions.
- Admin groups should not use broad privileges to bypass scanning or rewrite history.
- Git over SSH/HTTPS and LFS transfers may use distinct Git LFS client auth/credential mechanisms; verify token scope/expiry and effective permissions.
- **Bitbucket Cloud App passwords were disabled in 2026** under the transition policy to scoped API tokens; stop using legacy app passwords in automation.
- If the workspace uses a Premium IP allowlist, runners/hosts must have appropriate egress for Git/LFS operations.

### 20.3. Security Scanning of Binary Data

Code review and scanners running on Git diffs may only see the **LFS pointer**. If the organization requires malware/license/secret scanning on binary content:

1. Enable downloading the right LFS objects in the CI job.
2. Scan the **actual bytes** with a tool suited to the file type.
3. Match the scanned object's SHA-256 against the commit/manifest.
4. Do not print binaries or secrets in CI logs.
5. Target checks accurately at the PR's latest commit SHA.
6. Block merge/release when scanning cannot run per organizational policy.

**A scanner reporting "No findings" on a 130-byte pointer does not prove a 900 MB ZIP file is safe.**

## 21. Performance: When Does LFS Actually Make Things Faster?

### 21.1. Areas That Commonly Improve

- **Git clone/fetch** no longer pulls the entire binary history into Git packs as before.
- Developers checking out a revision only need the LFS objects for that snapshot when properly configured.
- Git operations across many versions of binary files avoid storing new full binary blobs in the Git object store.
- CI can pull only needed fixtures when selective pull is configured.

### 21.2. What LFS Does Not Solve by Itself

- The repo remains slow if old Git history still contains unmigrated binary blobs.
- Default clones with LFS smudge can **still download many GB** for the snapshot.
- Slow networks will make `git lfs pull` slow, even when the Git pack is small.
- Multiple CI steps downloading the same objects can multiply bandwidth usage.
- LFS server quota/auth/404 errors can cause checkouts/tests to fail.
- Binary merge conflicts still need handling.

### 21.3. Before/After Measurement Table

| Metric | Before LFS | After LFS | How to Measure |
| --- | --- | --- | --- |
| Git repository size | Many binary blobs | Can drop **after history migration** | Bitbucket repo details, git tools |
| Git history clone | Potentially long | Often drops if old blobs migrated | Measure time on the same network |
| LFS download | No separate transfer yet | Present, depends on snapshot and selective pull | Git LFS logs, bytes/time |
| Working tree disk | Real files always | **Still contains real files** when hydrated | `du -sh assets` |
| CI pipeline time | Depends on download + test | Can drop if not downloading everything | Pipelines per-step durations |
| LFS storage quota | 0 or small | Increases with objects | Workspace/org meters |
| PR review | Git text diff | Limited binary pointer/diff | PR Files changed |

**A valid benchmark** must use the same commit/content, network, cache policy, runner, and enough representative runs; do not compare a fast new machine to an old weak one and attribute every gain to LFS.

## 22. Monitoring LFS Usage, Cache, and Local Cleanup

### 22.1. Inspection Commands on Dev Machines

~~~bash
git lfs version
git lfs env
git lfs track
git lfs ls-files
git lfs status
git status --short --branch
~~~

**Security note:** `git lfs env` and `git remote -v` may display sensitive endpoint/config details if a remote URL contains credentials due to misconfiguration. **Redact tokens and internal paths before pasting logs into PRs/tickets**.

### 22.2. `git lfs prune` Is Local Cleanup

~~~bash
# Check version/help before cleaning local cache.
git lfs prune --dry-run
~~~

After reviewing output and ensuring local objects are not needed for offline work/backup, `git lfs prune` can clean the **local cache** per Git LFS rules. **This command is not a way to free Bitbucket Cloud remote LFS quota.**

Do not run `git lfs prune` on a machine holding **the only backup copy of an unuploaded LFS object**; verify refs/remote and recoverability first.

### 22.3. Checking Unintended File Modifications

If a binary file has timestamps/metadata automatically updated by a tool when opened, Git LFS may show the file as modified:

~~~bash
git status --short
git lfs status
~~~

Review the file/tool before `git add`. Do not run `git checkout -- <file>` carelessly because it can wipe unbacked-up local changes; check with the file owner and save your working copy if needed.

## 23. Troubleshooting: 25 Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `git: 'lfs' is not a git command` | Git LFS not installed/wrong PATH | Install client from approved source, `git lfs version` |
| Ran `git lfs track "*.psd"` but file is still a Git blob | File was committed previously | `git add --renormalize` for HEAD or separate history migration |
| `git check-attr filter` does not return `lfs` | Pattern mismatch/wrong attributes | Verify exact path/pattern and `.gitattributes` |
| `.gitattributes` missing on another clone | Forgot to commit/push file | Commit change on branch and merge |
| Cannot clone LFS files | Missing client, auth, network, or quota | Verify `git lfs version/env/pull` |
| Opening file after clone shows 3 pointer lines | LFS smudge/pull did not run | Install client, `git lfs pull`, check permissions |
| CI opens ZIP file and reports invalid | Pipeline `clone.lfs` defaults to false | Enable on the right step or use selective pull |
| CI `git lfs pull` reports command not found | Build image lacks git-lfs | Use an image with the Git LFS client |
| CI push reports Git LFS not found | Pre-push hook needs Git LFS CLI | Install Git LFS in job/runner image |
| `git push` LFS returns 403 | Token/remote/repo permissions | Check auth/scope, do not print secrets |
| `git lfs pull` returns 404 missing object | Pointer exists but LFS bytes missing on server | Check upload/backup, contact repo owner/Support |
| Push fails due to quota | Workspace LFS allowance exhausted | Check usage, plan, purchase more/change architecture |
| Repo size did not drop despite adding LFS | Old history still holds Git blobs | Evaluate controlled migration |
| Repo >4GB and pushes rejected | Git repository size limit | Follow reduce repo size docs/Support, do not force-push recklessly |
| Free workspace exceeds repository storage | Separate Free total repo quota | Check workspace storage/plan |
| Fork missing LFS bytes | LFS objects not auto-copied on fork | Follow Atlassian guide to fetch/push appropriate refs |
| Branch ZIP download contains only pointers | Archives exclude LFS media | Clone + hydrate then create verified archive |
| Repo transfer with LFS unavailable | Bitbucket Cloud limitation | Plan migration to a new repo, check metadata |
| `git lfs lock` does not work | Cloud does not support file locking | Alternative ownership/coordination process |
| LFS binary scanned but finishes suspiciously fast | Scanner only sees pointer | Enable download and verify file size/digest |
| Git LFS used for `dist/` and repo fills up | Generated outputs being versioned | Use `.gitignore` and artifact registry |
| History migration breaks PRs | SHAs were rewritten | Use backup/mapping/reclone and coordinate with PR owners |
| Old file checkout fails after "quota cleanup" | Remote LFS object deleted | Restore bytes from backup if available, check Support |
| LFS download slower than expected | Network and too many snapshot assets | Selective pull, measure bandwidth/CI steps |
| LFS local cache consumes disk | Many downloaded objects | `git lfs prune --dry-run` and controlled cleanup |

### 23.1. Diagnostic Order

1. **Path/version:** Which file, which branch/commit, which Git/LFS version?
2. **Attributes:** Does `git check-attr filter -- path` return `lfs`?
3. **Pointer:** Is `git show HEAD:path` a 3-line pointer?
4. **Client:** Do `git lfs version` and `git lfs env` work?
5. **LFS objects:** Do `git lfs ls-files` and `git lfs pull` report missing objects?
6. **Access:** Repository permissions, Git token/SSH, HTTPS, proxy, and IP allowlist?
7. **Quota:** Is workspace/organization LFS storage sufficient?
8. **CI:** `clone.lfs` true/false, does image have client, which files does the step need?
9. **History:** Was the asset committed before tracking? Were refs rewritten?
10. **Platform limits:** Is fork/transfer/archive/locking on the limitations list?
11. **Backups:** Are trusted original bytes still available for recovery?
12. **Audit:** Record issue, root cause, and impact on collaborators/PRs without exposing secrets.

## 24. Lab Exercise 1: Track a New File in a Sandbox Repository

**Objective:** Configure LFS and verify a new commit stores a pointer in Git while the working tree holds actual bytes. Practice on a **sandbox repository** with non-sensitive files.

### Preparation

- A new sandbox Git repository with Read/Write permissions.
- Working Git and Git LFS client.
- Directory `assets/design/` containing **one sample file you are authorized to use**, e.g., `demo.psd` or `demo.bin`.
- Sufficient LFS quota.
- Feature branch for the exercise, making no production changes.

### Execution Steps

~~~bash
git --version
git lfs version
git lfs install
git switch -c feature/lfs-lab

# Choose pattern matching the actual sample file; here *.psd.
git lfs track "*.psd"
git add .gitattributes
git diff --cached -- .gitattributes

# If assets/design/demo.psd is already in the working tree:
git check-attr filter -- assets/design/demo.psd
git add assets/design/demo.psd
git status --short
git lfs status

# Commit, then inspect pointer.
git commit -m "Lab: track versioned PSD with Git LFS"
git lfs ls-files
git show HEAD:assets/design/demo.psd
~~~

**You do not need to create a heavy binary file just to learn syntax.** A small valid sample file is enough to verify pointers; using a small dummy file with a `.psd` extension is strictly a technical LFS check, **do not treat it as proof of a valid PSD**.

### Expected Results

~~~text
.gitattributes:
  *.psd filter=lfs diff=lfs merge=lfs -text

git check-attr filter -- assets/design/demo.psd:
  assets/design/demo.psd: filter: lfs

git show HEAD:assets/design/demo.psd:
  version https://git-lfs.github.com/spec/v1
  oid sha256:<64 hex>
  size <byte count>
~~~

When pushing the branch and creating a PR, reviewers can verify `.gitattributes`, the file path, and the pointer's presence; CI needs an added byte-download test if you want to confirm the real file.

## 25. Lab Exercise 2: Asset Committed Before Adding LFS

**Objective:** Distinguish converting the current snapshot from converting history.

1. Create a sandbox repository with `assets/design/old.psd` committed **before** enabling LFS.
2. Run `git lfs track "*.psd"` and commit `.gitattributes`.
3. Inspect `git show HEAD:assets/design/old.psd`: if not yet renormalized, it may still be a regular blob.
4. On a feature branch, run:

~~~bash
git add --renormalize assets/design/old.psd
git diff --cached --stat
git status --short
git commit -m "Lab: migrate current PSD file without rewriting history"
git show HEAD:assets/design/old.psd
git lfs ls-files
~~~

5. Compare the commit SHA before conversion with the new commit SHA.
6. Explain why Git blobs in **older commits still exist**, even though HEAD is now a pointer.
7. **Do not run `git lfs migrate import --everything` in this exercise** unless performing a separate sandbox migration lab with backups.

**Passing conclusion:** understand that `.gitattributes` and renormalize can curb future growth without deleting prior history.

## 26. Lab Exercise 3: Pipeline Using an LFS Fixture

**Objective:** Clearly see the impact of `clone.lfs` and avoid false-green CI.

Suppose the sandbox repo has a valid `test/fixtures/sample.zip` tracked by LFS.

### Option A — Download on Clone

~~~yaml
pipelines:
  custom:
    lfs-full-test:
      - step:
          name: Download LFS fixture on clone
          clone:
            lfs: true
          script:
            - test -f test/fixtures/sample.zip
            - sha256sum test/fixtures/sample.zip
            - echo "Add real archive checksum and integration test"
~~~

### Option B — Download Only the Needed File

~~~yaml
pipelines:
  custom:
    lfs-selective-test:
      - step:
          name: Fetch selective LFS fixture
          clone:
            lfs: false
          script:
            - git lfs version
            - git lfs pull --include="test/fixtures/sample.zip" --exclude=""
            - test -f test/fixtures/sample.zip
            - sha256sum test/fixtures/sample.zip
            - echo "Compare hash against trusted fixture record"
~~~

**Conditions for Option B:** the build image/runner must have Git LFS installed; both options still require **the fixture to exist, valid permissions, and the job to actually verify against a trusted checksum**. The `echo` lines are illustrations without business tests; a green pipeline with this example **does not prove the software is correct**.

### Results Report

| Metric | Full LFS Clone | Selective Pull |
| --- | --- | --- |
| Which files are downloaded? | All LFS per clone policy | Only requested file/pattern |
| Wall-clock download | Actual measurement | Actual measurement |
| Bytes downloaded | Actual measurement | Actual measurement |
| Git LFS CLI in image | Not strictly needed for clone hook, but needed if script uses client | **Mandatory** |
| SHA result | Compare expected trusted checksum | Compare expected trusted checksum |
| CI test result | Real PASS/FAIL | Real PASS/FAIL |

Do not claim selective is always faster if the repo has only a single LFS file. Effectiveness depends on snapshot, cache, network, and runtime.

## 27. Team Technology Selection Scenarios

### 27.1. Frontend Team Has 15 PSDs, 80 MB Each

~~~text
Repository       : commerce/design-system
Assets           : 15 PSD × 80 MB, updated per release
CI               : mostly web lint/build, occasionally renders previews
Collaborators    : Design + Frontend teams
Fork workflow    : rarely used
Need history     : Yes
~~~

**Recommendation:** Git LFS for `*.psd` if quota fits; do not enable `clone.lfs:true` on every lint step. Use binary owner review, preview/render validation, and LFS object backups because Cloud does not support file locking.

### 27.2. Backend Service Needs a 25 MB Fixture

~~~text
Repository       : commerce/checkout-api
Fixture          : test/fixtures/transactions.bin, 25 MB
Use              : integration tests on CI
Need Git linkage : Yes, each revision has a separate contract
CI frequency     : hundreds of PR runs/month
~~~

**Recommendation:** consider LFS for `test/fixtures/*.bin`. To reduce load, enable `clone.lfs:true` only on the integration step, or use selective pull. Keep the fixture free of PII with a verified checksum; eliminate generated data that can be created by test code.

### 27.3. ML Team Has a 400 GB Dataset

~~~text
Repository         : commerce/fraud-research
Dataset            : 400 GB, changing weekly
Model source code  : Python, a few MB
Collaborators      : many people across regions
Need old snapshots : Yes, for compliance
~~~

**Recommendation:** **do not put the entire dataset into Git LFS by default**. Use object storage + a data version manifest/digest index, bucket/retention policies, and data permissions; let Git keep scripts/manifests/metadata. LFS can serve **small representative fixtures** but does not replace a data lake or dataset management system.

### 27.4. CI Builds a 600 MB ZIP After Every Build

~~~text
Repository     : commerce/mobile-app
Output         : dist/release.zip
Frequency      : 10 times/day
Purpose        : release/TestFlight/download
Need Git ref   : Need to trace back to source SHA
~~~

**Recommendation:** **do not commit build ZIPs to Git LFS**. Use an artifact/Packages/release registry with a manifest recording source SHA and checksum; Git stores source, CI stores build provenance. LFS is only appropriate for source binary assets requiring in-repo versioning.

### 27.5. Open-Source Repo Receiving PRs Primarily via Forks

~~~text
Repository     : open-design-assets
Contributors   : many external users outside workspace
Workflows      : Fork → PR
Asset type     : PNG/PSD
~~~

**Recommendation:** evaluate very carefully because **fork LFS objects are not copied automatically** under Cloud limitations. If fork workflows are critical, consider a public asset registry, a different layout, or explicit LFS fetch/push procedures. Do not move all images to LFS solely for size without testing a fork PR from an external account.

## 28. Technical and Permission Test Matrix

| Scenario | Expected Result |
| --- | --- |
| New file `hero.psd` matches `*.psd` | Commit holds pointer, local holds real bytes |
| File `app.ts` does not match rule | Stays a Git text blob and diff works |
| File `dist/demo.mp4` is ignored | Not staged merely because of LFS pattern |
| User B clones once `.gitattributes` is committed | Tracking rules are already present |
| User B lacks Git LFS installed | Reports missing client or lacks bytes automatically; install guide |
| `git check-attr filter` reports lfs but Git object is binary | Detects pre-existing unrenormalized file |
| Renormalize at HEAD | New snapshot has pointer, old SHAs preserved |
| Migration `--everything` on sandbox | Git history changes SHAs, verify all refs/bytes |
| LFS storage quota exhausted | Push rejected, safe quota/cleanup plan in place |
| Pointer SHA exists but remote object missing | LFS 404, do not treat checkout as successful |
| Pipelines `clone.lfs:false` | Do not expect bytes to download by default |
| Pipelines `clone.lfs:true` | Step needing binaries can download actual objects |
| Pipeline checks only pointer and reports scan pass | **FAIL test design**, must scan real bytes |
| LFS binary modified in PR | Reviewer sees pointer/metadata and runs binary validation |
| Forking repo with LFS | Confirmed LFS data must be handled per guidance |
| Downloading Bitbucket archive | Do not treat pointer-only ZIP as a backup |
| Deleting remote LFS object | Blocked while refs still need it, backup/review first |
| Free workspace has 1.5 GB total Git repo | Check separate storage policy, do not confuse with LFS |
| Standard Git repo at 3 GB | Warn/optimize before 4 GB threshold |
| 6 GB media file | Do not guarantee upload; verify docs conflict/Support |
| CI runner missing Git LFS CLI | Install proper image/tool, do not disable hook carelessly |
| Token leaked in LFS URL/log | Revoke/rotate, redaction/audit |
| Data fixture contains PII | Do not put in LFS; use synthetic/authorized data |
| Git LFS lock unavailable | Alternative ownership/concurrent edit process |

## 29. Self-Check Questions

1. **What does Git LFS change when committing a large binary?** Git stores a pointer; real bytes live in the LFS store.
2. **What information does an LFS pointer contain?** Spec version, SHA-256 OID, and size.
3. **Should `src/main.py` be put into Git LFS?** Usually no, because text diff/merge is needed.
4. **Why not put `dist/app.zip` into LFS?** It is a generated artifact; store in an artifact registry or ignore.
5. **What is `git lfs install` used for?** Sets up Git LFS filters/hooks for the user/repo per scope.
6. **Where does `git lfs track "*.psd"` write configuration?** `.gitattributes`.
7. **Why are quotes needed around `*.psd`?** To prevent the shell from expanding the wildcard before Git LFS processes it.
8. **Why must `.gitattributes` be committed?** So collaborators share the same rules.
9. **Is `git check-attr filter -- file.psd` returning `lfs` enough to conclude the file is converted?** No; inspect the pointer in Git and `git lfs ls-files`.
10. **What does `git show HEAD:file.psd` show when LFS is properly configured?** Pointer text, not PSD bytes.
11. **Does `git lfs track` automatically convert all files in Git history?** No.
12. **Want to convert the current snapshot while keeping history?** Run `git add --renormalize` on the target paths and commit.
13. **Does `git add --renormalize` make old Git blobs disappear?** No.
14. **What does `git lfs migrate import --everything` affect?** Rewrites commits/SHAs; requires backup/coordinated force push.
15. **Why not force-push production immediately after migrating?** It can break PRs, tags, CI, and clones.
16. **Free/Standard/Premium LFS quotas?** 1/5/10 GB per Atlassian reference documentation.
17. **Is the Git repo limit the same as the LFS quota?** No, they are two separate storage areas.
18. **Why not guarantee a 6 GB LFS file can be uploaded?** Current docs state unlimited in one place and a 5 GB media upload cap in another.
19. **Default `clone.lfs` in Pipelines?** `false`.
20. **When to use `clone.lfs:true`?** Only in steps that actually need LFS object bytes.
21. **How to download one file?** `git lfs pull --include="path" --exclude=""` with client/permissions.
22. **Does `git lfs prune` free remote quota?** No, it mainly cleans local cache.
23. **Do repository archives include real LFS files?** Per Cloud limitations, no; typically pointers only.
24. **Are Git LFS objects automatically copied when forking on Bitbucket Cloud?** No, per current documentation.
25. **Does Bitbucket Cloud support LFS file locking?** No, per current documentation.
26. **What happens if remote LFS bytes are deleted while keeping pointers?** Checking out old revisions can fail.
27. **Does LFS encrypt secrets to make commits safe?** No; do not use LFS to store secrets.
28. **Why is scanning a 130-byte pointer insufficient?** It has not inspected the actual binary content.
29. **Does Git LFS shrink an 80 MB working-tree file into a pointer?** When hydrated, the working tree still holds the real 80 MB file.
30. **What should be measured to evaluate performance?** Git repo size, clone/download time, bytes/step, quota, and CI results.

## 30. Safe Git LFS Adoption Checklist

**Technology Selection**

- [ ] File is truly versioned per Git commit, not generated/ephemeral output.
- [ ] Contains no secrets, PII, or production database dumps.
- [ ] Clear binary/text classification, keeping source code in regular Git.
- [ ] Estimated edit frequency/versions and LFS storage cost.
- [ ] Compared LFS against object storage, artifact registry, and data registry.
- [ ] Fork/transfer/archive/locking limitations do not break team workflows.

**Preparation and Tracking**

- [ ] Git and Git LFS clients installed on contributor hosts.
- [ ] `git lfs install` at approved scope; `git lfs version` works.
- [ ] `git lfs track` uses quoted, sufficiently narrow patterns.
- [ ] `.gitattributes` committed/reviewed without deleting existing attributes.
- [ ] `.gitignore` still excludes generated/cache/secrets properly.
- [ ] `git check-attr` verified for every critical path.
- [ ] `git lfs ls-files` and `git show HEAD:path` confirm proper pointers.
- [ ] Test clone downloads actual bytes and the file works.

**If Repository Already Contains Large Files**

- [ ] Distinguish renormalize at current HEAD from rewriting history.
- [ ] Do not assume `git lfs track` cleans history automatically.
- [ ] Do not run `git lfs migrate import --everything` on production without approval.
- [ ] Have Git mirror + LFS backup and a restore plan.
- [ ] Freeze pushes and check contributors, tags, PRs, CI bots before rewriting.
- [ ] Tested migration in sandbox and prepared re-clone plan.
- [ ] Have old/new SHA mapping, re-verified Git/LFS objects and permissions.

**Pipelines, Resources, and Security**

- [ ] Only CI steps needing assets enable `clone.lfs:true`.
- [ ] If using selective pull, image/runner already has Git LFS CLI.
- [ ] Scanners/validators operate on real binary bytes, not just pointers.
- [ ] Do not print tokens, remote credentials, or sensitive data into logs.
- [ ] Monitor LFS quota per workspace/organization and file limits when needed.
- [ ] Have a plan to upgrade quota/change storage as forecasts grow.
- [ ] Do not delete remote LFS objects without backup/impact review.
- [ ] PR checks, branch restrictions, and reviewer ownership still apply.
- [ ] Backup and restore-test procedures include **both Git history and LFS data**.

## 31. Summary and References

**Git LFS is the right choice when managing multiple versions of large binary files alongside source commits**, but it requires designing **tracking rules, storage quota, clone/CI behavior, collaboration, and backup**:

1. Select the right file types and run `git lfs track "<pattern>"` to write `.gitattributes`.
2. Commit `.gitattributes` so all members share the same rules; verify with `git check-attr`, `git lfs ls-files`, and the Git pointer.
3. Previously committed files require **renormalize** if converting only the new snapshot, or an approved history migration when older Git objects must be shrunk.
4. Bitbucket Pipelines **`clone.lfs` defaults to false**; download the right LFS bytes only in steps that need them.
5. LFS storage is **1/5/10 GB for Free/Standard/Premium**, separate from Git repo size, build artifacts, and Packages.
6. Check **fork, transfer, archive, and locking restrictions** on Bitbucket Cloud before rolling out.
7. Do not use LFS as a secret vault, CI artifact registry, or sole backup.
8. Always back up **Git refs + LFS objects**, test restore capability, and monitor storage usage.

### Official Sources Referenced

1. [Atlassian — Use Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — introduction to pointers, client setup, `git lfs track`, committing `.gitattributes`.
2. [Atlassian — Use Git LFS with existing Bitbucket repositories](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/) — difference between tracking and history migration; warnings on deleting LFS objects.
3. [Atlassian — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/) — storage options and 5 GB media upload limit warning.
4. [Atlassian — Storage policy for Git LFS with Bitbucket](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) — 1/5/10 GB quotas, additional purchases, limit details differing from the page above.
5. [Atlassian — Current limitations for Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — repo transfer, fork copy, repository archives, unsupported locking.
6. [Atlassian — Troubleshoot Git LFS in Bitbucket](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-git-lfs-in-bitbucket/) — missing objects, quota, client, and attributes.
7. [Atlassian — Use BFG to migrate a repo to Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/) — history rewrite, requirements, and contributor coordination.
8. [Atlassian — Moving Git Large Files to Git LFS in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/moving-git-large-files-to-git-lfs-in-bitbucket-cloud/) — `git lfs migrate`, mirror backup, freeze/rewrite history.
9. [Atlassian — Reduce repository size](https://support.atlassian.com/bitbucket-cloud/docs/reduce-repository-size/) — when to choose LFS/Packages/object store, repository size limits.
10. [Atlassian — Git clone behavior](https://support.atlassian.com/bitbucket-cloud/docs/git-clone-behavior/) — Pipelines `clone.lfs`, default `false`, and selective downloads.
11. [Atlassian — Pipelines git-lfs client missing](https://support.atlassian.com/bitbucket-cloud/kb/pipelines-failing-with-this-repository-is-configured-for-git-lfs-but-git-lfs-was-not-found-on-your-path/) — handling images missing the Git LFS CLI when pushing.
12. [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — organization usage meters, Git LFS billing.
13. [Atlassian — Limits for viewing content and diffs](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/) — PR diff limits and impact of large files.
14. [Atlassian — Data Center to Bitbucket Cloud LFS migration](https://support.atlassian.com/bitbucket-cloud/kb/guide-to-migrating-repositories-containing-lfs-from-bitbucket-server-data-center-to-bitbucket-cloud/) — need to migrate LFS objects separately from Git refs.
15. [Git LFS official project](https://git-lfs.com/) — overview and install/track workflow.
16. [Git LFS official git-lfs-track manpage](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-track.adoc) — pattern syntax, `--filename`, and behaviors.
17. [Git LFS official git-lfs-migrate manpage](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-migrate.adoc) — info/import, `--everything`, `--include`, `--renormalize`.
18. [Git LFS official FAQ](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-faq.adoc) — pre-existing files, renormalize, and history not auto-converted.
19. [Git reference — gitattributes](https://git-scm.com/docs/gitattributes) — matching rules and filter/diff/merge attributes.
20. [Git reference — gitignore](https://git-scm.com/docs/gitignore) — ignore patterns and already-tracked files.

*Timing, risk, and version note:* This content is based on Bitbucket Cloud/Git LFS documentation checked as of **December 2026**. Atlassian currently has **inconsistent documentation on the single LFS file size limit** (unlimited vs. 5 GB media upload cap); before committing to support for extremely large files, test the actual service or ask Support. Other rules such as fork/transfer/archive/locking, pricing/quotas, and UI may change. **Do not perform history rewrites, force pushes, LFS object deletions, or production repository policy changes just to complete lab exercises**; all exercises should be done in a sandbox with authorized data and full backups.
