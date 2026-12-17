# Moving Existing Files to LFS and Coordinating History Rewrites

## Learning Objectives

After this lesson, learners can:

1. Explain where **Git LFS** stores binary content, how the Git repository holds pointers, and why clone/fetch can become lighter when a project has many large files.
2. Distinguish **tracking files for future commits**, converting the current commit's content to LFS, and **migrating the entire existing history** to LFS.
3. Inventory file types, sizes, branches, tags, PRs, forks, LFS objects, and required storage before migration.
4. Use `git lfs install`, `git lfs track`, `.gitattributes`, `git lfs migrate info`, and approved migration tools.
5. Understand the **BFG Repo-Cleaner** workflow described by Atlassian for Bitbucket Cloud, the risks of `--no-blob-protection`, and the impact of force-pushing.
6. Plan **freezing changes, backing up, trial migration, rewriting refs, re-pushing, and verifying** with full team participation.
7. Coordinate developers with old clones, unpushed branches, tags/releases, open PRs, forks, and CI so old history is not pushed back to the remote.
8. Verify LFS pointers, objects, checksums, storage, checkouts, builds, and copies before reopening push permissions.
9. Identify **Bitbucket Cloud** Git LFS limitations regarding forks, archives, repository transfers, and file locking.
10. Complete a migration drill on a sandbox repository with backups, Go/No-go criteria, and a recovery plan.

This lesson belongs to the **Data and Performance** chapter of the **COLLABORATION_BITBUCKET** module. When collaborating on Bitbucket, a Git repository contains source code, commit history, branches, tags, pull requests, and Pipelines configuration. Large binary files such as design images, videos, 3D models, or test data can cause Git history to bloat, increasing clone/fetch times and storage costs. **Git LFS (Large File Storage)** moves selected file contents to an LFS store while Git keeps pointers for versioning.

> **Important warning:** Moving files that already exist in Git history to LFS can **rewrite the entire repository history**. Commit SHAs change; old clones, branches, tags, PRs, commit signatures, CI, webhooks, and release workflows can all be affected. Do not run a migration on a production repository without an assigned owner, full backups, a freeze window, and a coordination plan. Examples in this lesson are hypothetical; do not blindly apply force-push commands to an active repository.

## 1. Why Use Git LFS?

### 1.1. How Regular Git Stores Files?

When a large file is committed with regular Git, Git creates a blob object containing the file content. When the file changes repeatedly, history may retain many blob versions. For example, an 800 MB video file updated 6 times can produce multiple large blobs in history, even when the current branch only holds the latest version.

Common consequences:

- `git clone` and `git fetch` must download more Git objects.
- Repository packfiles grow in size and processing time.
- New developers must download history containing files unnecessary for their current work.
- CI runners must clone/fetch more data, prolonging pipeline times.
- Backups/mirrors and Git storage consume significant space.
- A large file deleted from HEAD can still remain in older commits.

**Deleting a file in a new commit does not make historical blobs vanish.** To remove old blobs from Git history, history must be rewritten and all copies updated in coordination.

### 1.2. Git LFS Changes the Storage Model

Git LFS keeps **small pointer files** in the Git repository and stores real content in LFS object storage:

```mermaid
flowchart TD
    A["Developer runs git add / commits large file"] --> B["Git LFS filter"]
    B --> C["Git commit contains small pointer"]
    B --> D["LFS object contains actual content"]
    C --> E["Bitbucket Git repository"]
    D --> F["Bitbucket LFS storage"]
    E --> G["Clone / fetch Git refs"]
    F --> H["Git LFS download when needed"]
    G --> I["Working tree"]
    H --> I
```

A pointer file typically looks like:

```text
version https://git-lfs.github.com/spec/v1
oid sha256:<CONTENT_SHA256>
size <FILE_SIZE_IN_BYTES>
```

In Git history, the pointer has an `oid` identifying the LFS content and size. The real file is downloaded from LFS storage when the Git LFS smudge/filter or appropriate LFS command runs. Thus Git does not have to retain large binary blobs in every commit.

### 1.3. Git LFS Does Not Make Everything Automatically Lightweight

| Component | What Does LFS Help With? | What Still Needs Management? |
| --- | --- | --- |
| **Git history** | Replaces selected blobs with pointers | Unmigrated files stay in Git; history shrinks only after rewriting and cleaning appropriate references. |
| **Clone/fetch** | Downloads pointers instead of full binary history | Checkout requires downloading LFS objects for that branch/commit. |
| **CI** | Smaller Git packs, can fetch only needed LFS objects | Runner must have Git LFS and network/auth access to LFS. |
| **Storage** | Separates Git objects from LFS objects | LFS has quotas and may incur storage fees. |
| **Code review** | Keeps version pointers in Git | Binary diffs still cannot be read like source code; need a separate asset review workflow. |
| **Backup** | Allows managing Git refs and LFS objects separately | Simply downloading an archive from Bitbucket is not a complete LFS backup. |

LFS suits **large binary files that need versioning alongside source**. It is not a default dumping ground for all auto-generated artifacts, frequently changing database dumps, massive datasets, or assets already served by dedicated package/object storage.

### 1.4. When Should LFS Be Chosen?

| File Type | Typically Suitable Choice |
| --- | --- |
| PSD, AI, Blender, CAD, source images/video | Git LFS if the team needs versioning alongside the repository. |
| Game assets, binary models, audio samples | Git LFS if sharing versions via Git is required. |
| Small test fixtures, JSON/YAML/SQL text | Regular Git; LFS is unnecessary just because a file is called data. |
| Build outputs, release packages | Package registry or artifact storage; avoid committing build outputs to Git. |
| Multi-TB datasets, continuously changing data | Object store/data lake/versioned dataset store; Git holds only manifests or metadata. |
| Sensitive configuration files/secrets | Secret manager; do not use Git LFS to hide secrets. |

Before choosing, consider **size, edit frequency, historical checkout needs, LFS capacity, CI usage, and how the team works with the files**.

## 2. Distinguishing Three Commonly Confused Tasks

### 2.1. Tracking New Files for Future Commits

`git lfs track` updates `.gitattributes` so Git LFS handles files matching the pattern **from subsequent add/commit operations**. This command **does not automatically move old blobs in history** to LFS.

Example:

```bash
git lfs install
git lfs track "*.psd" "*.mp4"
git add .gitattributes
git commit -m "Track design and video assets with Git LFS"
```

Afterward, newly added files matching the pattern are processed through LFS.

### 2.2. Moving Working-Tree Tracked Files to LFS from the Current Commit

If files are already in the repository and the team only wants **the new commit onward** to store pointers, you can run:

```bash
git lfs track "*.psd"
git add .gitattributes
git add --renormalize .
git status --short
git diff --cached --stat
git commit -m "Store current design assets through Git LFS"
```

`git add --renormalize .` reapplies attributes to files already tracked in the index; the new commit can hold pointers instead of blobs at the new snapshot. **Previous commits still retain binary blobs in Git history.** Therefore, this method does not fully solve a repository already bloated by old history.

### 2.3. Migrating the Entire Existing History to LFS

If the goal is to eliminate large Git blobs already present across many commits, **history migration** is required:

- Identify file types/paths to convert.
- Convert corresponding blobs in selected commits into LFS objects and pointer files.
- Create a new commit history.
- Update branches/tags/refs on the remote according to plan.
- Require members to switch to the new history.

**Every rewritten commit will receive a new SHA.** Pull requests, links, signatures, CI caches, and local branches may need rework.

### 2.4. Method Selection Table

| Goal | Method | Rewrites Old History? |
| --- | --- | --- |
| Large files to be added in the future | `git lfs track` then commit `.gitattributes` | No |
| Files at current snapshot, want LFS from now on | `git lfs track` + `git add --renormalize` | No |
| Large files across many commits, want blobs out of Git history | BFG `--convert-to-git-lfs` or `git lfs migrate import --everything` | Yes |
| Only want to remove file from HEAD | `git rm`/commit deletion | No; old blobs remain |
| Want Bitbucket reported size to drop after rewrite | Must inspect hidden refs, PR history, and Support | Not guaranteed by local GC alone |

## 3. Inventorying Before Selecting Files

### 3.1. Do Not Migrate All Large Files Blindly

First answer:

1. Which file types consume the most space?
2. Which files are source binaries needing versioning, and which are rebuildable outputs?
3. Do any files contain secrets, personal data, licenses, or content not permitted for long-term retention?
4. Which files are present in branches, tags, release history, and PRs?
5. Does the team frequently need to check out older revisions?
6. Do any tools/CI assume the files are always normal Git blobs?
7. Do downstream applications rely on commit SHAs, tags, or archive URLs?
8. How much LFS storage remains, and how much do all historical versions require?

### 3.2. Inspecting Large Files in Git History

On a **working clone with all refs**, Git LFS has an analysis command:

```bash
git lfs migrate info --everything
```

The command displays statistics on file types eligible for conversion, helping the team select patterns. On repositories already using LFS, existing pointers can also be checked depending on Git LFS version options; read `git lfs migrate info --help` before use.

Useful Git inventory commands:

```bash
git count-objects -vH
git branch -a
git tag --list
git log --all --oneline --decorate -20
git lfs ls-files --all
```

Meaning:

- `git count-objects -vH`: local Git objects/pack size stats, not LFS usage on Bitbucket.
- `git branch -a`: view fetched local and remote-tracking branches.
- `git tag --list`: inventory existing tags.
- `git log --all`: inspect commits reachable via local refs.
- `git lfs ls-files --all`: view files already managed by Git LFS across known refs.

**Do not infer remote repo size solely from `git count-objects`**: Bitbucket Cloud may store internal refs for PR diffs and other data not visible in a clone.

### 3.3. Defining File Scope

Example inventory:

| Path/pattern | Size/Characteristics | Recommendation |
| --- | --- | --- |
| `design/**/*.psd` | Multiple large design files | LFS |
| `media/**/*.mp4` | Binary demo videos | LFS or media storage depending on retention |
| `assets/**/*.blend` | Blender source | LFS |
| `reports/*.csv` | Small CSV text | Regular Git |
| `build/**/*.zip` | Rebuildable artifact | Package/artifact storage |
| `config/*.env` | May contain secrets | Do not commit; secret manager |

The `--include` pattern of `git lfs migrate` uses matching rules similar to `.gitattributes` and is case-sensitive per Git. Check extensions like `.PNG` vs. `.png`, paths with spaces, nested folders, and unusual filenames before migrating.

### 3.4. Estimating LFS Storage

LFS must hold **all versions kept in history**, not just the current file. For instance, a 300 MB PSD edited 10 times may require multiple LFS objects corresponding to distinct content versions. Renames/moves without content changes can reuse content-addressed objects, but you should never estimate by summing only HEAD file sizes.

Before migrating:

- Check the account/workspace Git LFS quota for the active plan.
- Estimate total object size after migration.
- Add headroom for old history, release branches, and actively changing files.
- Check storage policy and billing/overage rules on the current plan.
- Leave buffer room for uploads and extra work.
- Verify required historical LFS objects can be downloaded to the backup copy.

Atlassian publishes LFS quotas per plan and allows purchasing extra storage; allocations/pricing can change. **Do not confuse "no single LFS file size limit" with "unlimited total LFS storage."**

## 4. Preparing the Environment and Migration Plan

### 4.1. Requirements on the Migration Machine

The machine or runner performing the migration needs:

- An organization-supported Git version.
- **Git LFS** installed with `git lfs version` working.
- Read access to all repository refs and necessary write permissions to update the remote once approved.
- Disk space sufficient for the mirror clone, backup, LFS objects, packfiles, and intermediate copies.
- Connectivity to Bitbucket Cloud Git endpoints and LFS endpoints.
- Vetted migration tool: **BFG Repo-Cleaner** or `git lfs migrate`.
- Designated migration owner and someone authorized to make stop/rollback decisions.

Check versions:

```bash
git --version
git lfs version
git lfs env
```

`git lfs install` installs hooks/filters for the current user. You can use `git lfs install --local` to configure only a specific repository. Every team member will need the Git LFS client to check out LFS content after migration.

### 4.2. Finalizing Scope and Owners

Before running:

| Item | Owner | Required Outcome |
| --- | --- | --- |
| Repository, workspace, URL | Repository owner | Confirmed exact remote and access permissions. |
| File patterns | Developer/asset owner | Approved list of paths/extensions. |
| Branches/tags/releases | Maintainer/release owner | Complete inventory of refs and dependencies. |
| PRs/open reviews | PR owners | Plan to handle open PRs and reviews. |
| Local unpushed work | Each contributor | Pushed or separately exported/backed up. |
| CI/Pipelines/webhooks | Platform/DevOps | Plan to pause ref-writing automation and verify afterward. |
| LFS quota/storage | Workspace admin | Sufficient capacity for all versions to migrate. |
| Backup/restore | Repository owner | Copy of Git + LFS objects and appointed verifier. |
| Communication | Project lead | Freeze schedule, reopen time, and fresh-clone instructions. |

### 4.3. Change Freeze Window

History-rewriting migration must occur within a **maintenance window**:

1. Announce start/end times, operator, and incident channel.
2. Require all developers to push completed work to the remote **before the freeze**.
3. Unpushable work must be exported/backed up per procedure; record owner and recovery steps.
4. Pause merges, pushes, bot updates, scheduled jobs, and automation capable of writing refs.
5. Use branch/repository permissions to block pushes during migration, granting write access only to the migration owner.
6. Record open PRs, reviewers, and CI statuses; agree on closing/holding and updating post-rewrite.
7. Prohibit developers from continuing to commit/push from old clones once the freeze begins.
8. Reopen the repository only after verifying remote refs, LFS objects, and a fresh clone.

Atlassian emphasizes that all members must push their work before migration; unpushed changes may **not merge cleanly** after history is rewritten.

### 4.4. Creating a Complete Copy

For Bitbucket Cloud, Atlassian instructs using a **mirror clone** to capture all accessible branches and tags:

```bash
git clone --mirror git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog.git
```

A mirror clone is a bare repository without a normal working tree. If the repository **already had LFS objects beforehand**, fetch all LFS content across refs:

```bash
cd asset-catalog.git
git lfs fetch --all origin
```

**A Git mirror clone does not automatically guarantee all LFS objects are downloaded.** The separate LFS fetch step is critical if existing objects must be fully backed up.

Back up the mirror folder to an independent, access-controlled location:

```powershell
# Windows PowerShell; run from the parent directory containing asset-catalog.git.
Copy-Item -LiteralPath .\asset-catalog.git -Destination .\asset-catalog.git.backup -Recurse
```

Or on Linux/macOS:

```bash
cp -a asset-catalog.git asset-catalog.git.backup
```

Verify the backup can be opened/read and resides on separate storage or a protected snapshot. **Do not** keep the backup solely on the same disk that could fill up or fail alongside the working copy. If the repository already used LFS, ensure the backup includes the fetched objects.

### 4.5. Checking Refs and Copies Before Rewriting

Inside the mirror clone:

```bash
git show-ref
git for-each-ref --format="%(refname) %(objectname)"
git count-objects -vH
```

Save the inventory **in the migration management location**:

- Ref names and old SHAs.
- List of critical branches/tags.
- Open PRs and relevant merged PRs.
- Commit SHAs referenced by pipelines/deployments/release systems.
- Downstream clones/forks or mirrors.
- Files/paths selected to move to LFS.
- Backup timestamp and verifier.

Do not publicly post internal repository/branch lists if that metadata is sensitive.

### 4.6. Testing on a Copy First

Before production:

1. Create a sandbox repository or isolated copy from backup.
2. Run the exact planned patterns and migration tool.
3. Compare before/after ref/commit counts, LFS file counts, and Git/LFS sizes.
4. Check out historical branches/tags and open actual files.
5. Run builds/tests that consume large assets.
6. Confirm commit SHAs change as expected and identify PR/test references needing updates.
7. Measure execution duration and upload volume.
8. Log errors and refine the plan before the production window.

**Never test migration for the first time against the production remote.**

## 5. Setting Up LFS Tracking for New Commits

### 5.1. Installing Git LFS

On each developer machine:

```bash
git lfs install
git lfs version
```

`git lfs install` normally only needs to be run once per user. If an environment has specific policies, use official installation commands per OS and the organization-approved Git LFS distribution.

### 5.2. Adding Team-Approved Patterns

Design asset team example:

```bash
git lfs track "*.psd" "*.blend" "*.mp4"
git lfs track
git diff -- .gitattributes
```

The command updates `.gitattributes`. Lines may look like:

```gitattributes
*.psd filter=lfs diff=lfs merge=lfs -text
*.blend filter=lfs diff=lfs merge=lfs -text
*.mp4 filter=lfs diff=lfs merge=lfs -text
```

`-text` is appropriate for the binary formats in the example. Do not apply the same pattern to all text files just to try saving space; patterns must reflect file types and workflows.

### 5.3. Committing `.gitattributes`

```bash
git add .gitattributes
git diff --cached -- .gitattributes
git commit -m "Track binary assets with Git LFS"
git push origin main
```

Committing `.gitattributes` early ensures new clones know how to handle files. In multi-team repositories, pass this change through PR/code review, align on patterns, and update onboarding docs.

### 5.4. Adding New Files to LFS

After tracking is committed:

```bash
git add assets/hero.psd
git status --short
git diff --cached --stat
git commit -m "Add hero artwork through Git LFS"
git push origin feature/add-hero-artwork
```

The Git LFS hook uploads the object upon push. If the Git LFS client is missing or the hook does not run, pointers/objects may fail to upload properly; verify before merging.

### 5.5. Verifying Files Are Managed by LFS

```bash
git check-attr filter diff merge -- assets/hero.psd
git lfs ls-files
git lfs status
```

Output should show `filter: lfs` and list the file under LFS. After committing, inspect the pointer in Git:

```bash
git show HEAD:assets/hero.psd
```

This displays the pointer content, not the full binary file. Do not use it to print large or sensitive data into public logs.

### 5.6. Converting Current Snapshot While Keeping Old History

If the team **does not yet want to rewrite all history**, you can run:

```bash
git lfs track "*.psd"
git add .gitattributes
git add --renormalize .
git diff --cached --stat
git commit -m "Move current PSD files to Git LFS"
git push origin main
```

Result: the new snapshot stores pointers for matching files; **old blobs remain in prior commits**. Choose this only when the goal is avoiding new blobs and the team accepts leaving old history bloat unresolved.

## 6. Rewriting History with BFG Repo-Cleaner

### 6.1. When to Use BFG?

Atlassian provides a guide **Use BFG to migrate a repo to Git LFS** for existing Bitbucket Cloud repositories. BFG is a third-party tool that converts matching files to Git LFS and rewrites history. However:

- BFG is **not an Atlassian-supported tool**; Atlassian's guide notes the content is for educational purposes only.
- BFG rewrites the repository's Git history.
- The process takes time; all members must stop working on the old repository.
- Atlassian requires backups and sufficient LFS storage for files at **all points in history**, not just the current version.
- `--no-blob-protection` bypasses BFG's default protection of the latest blobs; understand it thoroughly before use.

If the team chooses BFG, an experienced Git operator must own it and review commands, patterns, refs, and sandbox results beforehand.

### 6.2. Step 1 — Mirror Clone and Backup

Execute only after freezing the repository:

```bash
git clone --mirror git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog.git
```

Create an independent backup as in Section 4. If the repository already has LFS objects, fetch them using `git lfs fetch --all origin` in the mirror clone before backing up.

A mirror clone retrieves branches/tags and refs the account can read. It **does not copy all hidden refs managed by Bitbucket** or member copies; PR/clone/fork inventory still must be handled separately.

### 6.3. Step 2 — Run BFG with Approved Patterns

Illustrative example converting all PNG and MP4 files in history:

```bash
java -jar /tools/bfg/bfg.jar \
  --convert-to-git-lfs "*.{png,mp4}" \
  --no-blob-protection \
  asset-catalog.git
```

In this example:

- `--convert-to-git-lfs` tells BFG to replace matching files with LFS pointers.
- `*.{png,mp4}` is an example pattern; convert only file types the team inventoried.
- `--no-blob-protection` lets BFG convert even the newest blobs that default protection might retain.
- `asset-catalog.git` is the backed-up bare mirror clone.

**Do not copy example patterns verbatim** if the repository contains PNG/MP4 files that should not go into LFS. Verify file types/paths, case-sensitive extensions, and total capacity first.

### 6.4. Step 3 — Install Git LFS Hooks in the Mirror Repository

After BFG completes:

```bash
cd asset-catalog.git
git lfs install
```

In a bare repository, this installs required config/hooks, including the pre-push hook to transfer LFS objects when pushing. Inspect the tool's output and `.gitattributes` post-migration; do not assume every pattern for new files is configured properly just because history converted.

### 6.5. Step 4 — Verify Results Before Pushing

Before updating the remote:

- Check `git show-ref` and compare against the ref inventory.
- Identify old/new commit SHAs, rewritten tags, and branches.
- Inspect pointer files and `.gitattributes` across important branches.
- Check which file types the tool reported as migrated.
- Run checkout/tests on a separate verification clone.
- Ensure LFS objects are downloaded/read properly and quota is sufficient.
- Check signed commits/tags and release systems relying on SHAs.

Do not push if important branches/tags are missing, migration patterns were too broad/narrow, or LFS objects were not properly generated.

### 6.6. Step 5 — Controlled Force-Push

Atlassian's BFG guide uses:

```bash
git push --force
```

In a bare mirror clone, mirror push config can update many refs. Therefore:

1. Confirm the remote is the right repository and no pushes occurred during the freeze window.
2. Compare local/remote refs against inventory; identify exactly which refs will be updated.
3. The owner confirms backup and tests passed.
4. Execute **one planned push** to upload LFS objects and replace remote history.
5. Monitor output, LFS upload errors, and ref results.
6. If errors occur, stop; do not repeat force-pushes or try random refspecs.

For workflows not using mirror push, push **each inventoried ref individually** using exact refspecs and `--force-with-lease` with the recorded expected SHA. Example:

```bash
OLD_MAIN_SHA=REPLACE_WITH_FULL_OLD_SHA
git push --force-with-lease="refs/heads/main:$OLD_MAIN_SHA" \
  origin refs/heads/main:refs/heads/main
```

Replace `REPLACE_WITH_FULL_OLD_SHA` with the remote SHA verified before the freeze; the local ref must be the rewritten commit. Repeat for each branch/tag per plan. `--force-with-lease` rejects overwriting if the remote changed unexpectedly, though it **does not replace backups, freezes, or ref-list review**.

**Do not** use `git push --mirror` or `--force --all` mechanically: depending on configuration, they may update/delete more refs than intended. Do not attempt to overwrite internal PR refs managed by Bitbucket.

### 6.7. BFG May Not Shrink Remote Storage as Expected

Atlassian warns that Bitbucket Cloud retains **additional references** for commits/PRs to preserve diffs of merged pull requests. These refs may not appear in ordinary clones. Therefore:

- Local Git history may be smaller after BFG.
- Bitbucket Cloud reported repository size **does not necessarily drop proportionally**.
- Identifying/removing hidden refs requires contacting Atlassian Support.
- Deleting internal refs can cause loss of **historical pull request data**.

Do not ask Support to purge refs solely to lower storage numbers without assessing the impact on PR audit/history.

## 7. Alternative: Git LFS Native Migrate

### 7.1. When to Consider `git lfs migrate import`?

Git LFS provides the native `migrate import` command to convert blobs in Git history into LFS pointers. This suits teams wanting to use the Git LFS tool rather than BFG. Both rewrite commit IDs when converting past history; **do not run both BFG and native migrate concurrently on the same copy and push mixed results**.

### 7.2. Pre-Checks

On a **separate working clone** with all refs fetched:

```bash
git fetch --all --tags
git lfs migrate info --everything
```

Choose exact file patterns. Example:

```bash
git lfs migrate info --everything --include="*.psd,*.mp4,assets/models/*"
```

`--include` in `git lfs migrate` uses matching rules similar to `.gitattributes`, comma-separating multiple patterns. Path patterns use `/`, not Windows backslashes. Check uppercase/lowercase file extensions because matching can be case-sensitive.

### 7.3. Running Migration on a Backed-Up Clone

Example:

```bash
git lfs migrate import \
  --everything \
  --include="*.psd,*.mp4,assets/models/*" \
  --object-map=../asset-catalog-commit-map.csv
```

Explanation:

- `import` converts matching file blobs in Git history to LFS.
- `--everything` instructs processing all local refs recognized by the tool; remote refs on Bitbucket **are not updated automatically**.
- `--include` restricts patterns to migrate.
- `--object-map` records old SHA → new SHA mappings to help reconcile commits, PRs, builds, and release records.

This command rewrites the local clone's history. Run only after backup, freeze, and sandbox testing. Check the help of the **installed Git LFS version** before using specific flags.

### 7.4. Pushing Rewritten Refs

`git lfs migrate import --everything` does not automatically push the new history to Bitbucket. After verifying the commit map and refs, push per the approved list. From a working clone, example for one branch:

```bash
OLD_MAIN_SHA=REPLACE_WITH_FULL_OLD_SHA
git push --force-with-lease="refs/heads/main:$OLD_MAIN_SHA" \
  origin refs/heads/main:refs/heads/main
```

For tags or multiple branches, craft explicit refspecs and verify old/new SHAs. If tags are signed, rewriting can invalidate old signatures; tags must be recreated/re-signed per release policy.

### 7.5. Choosing BFG vs. Native Migrate?

| Criterion | BFG | `git lfs migrate import` |
| --- | --- | --- |
| Bitbucket Cloud guide | Atlassian has a dedicated guide | Git LFS has official documentation |
| Approach | Third-party tool, typically uses mirror clone | Built-in Git LFS command on a clone |
| Scope | Per BFG-supported patterns; Atlassian guide rewrites full history | Can scope via include/exclude and refs |
| Commit mapping | Requires tool-specific tracking/reconciliation | Has `--object-map` option |
| Atlassian support | BFG is not supported by Atlassian; docs are educational only | Git LFS is a client tool; team manages migration itself |
| Main risks | History rewrite, no-blob-protection, force-push | Ref rewrite, wrong include scope, missing branches/tags on push |

Pick **one method**, test on a copy, and record tool versions/commands. Never mix outputs from multiple tools in the same migration.

## 8. Post-Migration Verification

### 8.1. Checking `.gitattributes` and Pointers

In the rewritten clone:

```bash
git status --short
git check-attr filter diff merge -- assets/hero.psd
git lfs ls-files --all
git lfs status
git show HEAD:assets/hero.psd
```

Expected:

- Working tree has no unexpected changes.
- Selected files show `filter: lfs` per `.gitattributes`.
- `git lfs ls-files --all` lists LFS files across checked refs.
- `git show HEAD:path` returns a **pointer** with `oid sha256` and `size`, not the original binary.
- Working-tree files after checkout contain complete content once LFS objects download successfully.

### 8.2. Checking LFS Objects

```bash
git lfs fetch --all origin
git lfs fsck
git lfs ls-files --all
```

`git lfs fetch --all origin` fetches LFS objects across refs from the remote first; `git lfs fsck` then verifies consistency of objects already present in the clone. Order and scope of checks must match local/remote state.

To verify actual files:

1. Check out a critical commit/tag.
2. Run `git lfs pull` or let Git LFS smudge download content per configuration.
3. Open the file with an appropriate application.
4. Compare checksums against backup or trusted source.
5. Verify builds/tests that use the file.

On Windows PowerShell, compute SHA-256 of the checked-out file:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\assets\hero.psd
```

On Linux/macOS:

```bash
sha256sum assets/hero.psd
```

Compare with the pre-migration backup checksum if available. The LFS pointer's `oid sha256` corresponds to the object content; checking the checked-out file's checksum validates real data.

### 8.3. Checking Branches, Tags, and Commit Maps

Compare:

| Before Migration | After Migration |
| --- | --- |
| Old branch refs/SHAs | New branch refs/SHAs per mapping |
| Old tag names/SHAs | New tag targets and signature status |
| PR source/destination SHAs | PRs must be updated/recreated per policy |
| Release manifests | New commit IDs, artifact provenance, and source references |
| CI cache keys | Caches must refresh if keyed on old SHAs/refs |
| Webhook consumers | Integrations no longer assume old SHAs |

If `--object-map` was used, store the mapping in an access-controlled location for audit and downstream updates. Do not delete the commit map before PR/release/deployment owners confirm updates are complete.

### 8.4. Fresh Clone to Verify Remote

After pushing succeeds, make a **fresh clone** in a test directory:

```bash
git clone git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog-verify
cd asset-catalog-verify
git lfs version
git lfs pull
git lfs fsck
git lfs ls-files
```

A fresh clone tests exactly what a new developer receives from the remote. Open several large files and run builds/tests using assets. **Do not use the local migration clone with cached LFS objects** as sole proof that the remote received everything.

### 8.5. Distinguishing Intentional Pointers from Object Download Failures

A pointer file appearing in the working tree can be:

- **Intentional** when LFS smudge is disabled or the clone fetches pointers only.
- **An error sign** when Git LFS fails to download the object due to credentials/network/permissions or an unuploaded object.

If scripts/builds run without real file content, do not let the system continue with pointer text. Check:

- `git lfs version` on the machine/runner.
- LFS endpoint and authentication.
- `GIT_LFS_SKIP_SMUDGE` or skip-download-errors configuration.
- `git lfs pull` and error logs.
- Whether the LFS object was uploaded and granted access by the remote.

Atlassian documents skip-download-errors options; **do not enable this by default in CI** because Git commands may report success while actual files failed to download.

## 9. Team-Wide Coordination During History Rewrites

### 9.1. Why Simply Announcing "Force-Push Done" Is Not Enough?

Git is distributed. Every developer has their own clone with old branches and commit IDs. If an old clone continues pushing after migration, it can:

- Reintroduce old commits into remote history.
- Create diverged branches or hard-to-resolve conflicts.
- Undo rewrite effort or re-expose large blobs.
- Open PRs based on old base SHAs.
- Trigger CI/deployments on commits no longer part of the canonical history.

Therefore, **team synchronization** is part of migration, not an afterthought once tools finish.

### 9.2. Sample Coordination Timeline

```mermaid
flowchart TD
    A["Announce migration<br/>owner + window + scope"] --> B["Contributors push all work<br/>or back up separately"]
    B --> C["Freeze pushes, merges,<br/>bots, and scheduled writers"]
    C --> D["Mirror clone + LFS fetch<br/>+ backup"]
    D --> E["Dry run on sandbox<br/>review refs/patterns"]
    E --> F{"Go / No-go"}
    F -- "No-go" --> R["Restore from backup<br/>investigate and reschedule"]
    F -- "Go" --> G["Rewrite history<br/>BFG or native migrate"]
    G --> H["Upload LFS objects<br/>and update refs"]
    H --> I["Fresh clone + fsck<br/>build/test/checksum"]
    I --> J["Announce new SHAs/refs<br/>everyone re-clones"]
    J --> K["Update PRs/CI/tags<br/>and verify downstream"]
    K --> L["Reopen pushes/merges<br/>under normal permissions"]
```

Specific durations are set by the project owner; do not allocate the same window for a small repository and one with many branches/PRs.

### 9.3. Before the Freeze: Handling Unpushed Work

Each contributor must:

1. Check `git status`, local branches, and unpushed commits.
2. Push reviewed and permitted branches/commits.
3. For incomplete work, consult the owner to choose a backup approach.
4. For unpushed code, create patches/bundles per team Git process.
5. For unpushed large binaries, save original files outside the clone with checksums; re-add via LFS post-migration.
6. Record owner, old branch, commit SHA, and how changes will be applied to a new branch.

Never leave a developer working on an old clone while migration is underway.

### 9.4. After Rewrite: Do Not Keep Using Old Clones Normally

Atlassian advises members to **delete old clones and re-clone the LFS-migrated repository**. In practice, to avoid losing local work:

1. Close IDEs/terminals using the old clone.
2. Rename or move the old clone into temporary backed-up storage labeled **READ-ONLY / DO NOT PUSH**.
3. Clone the new repository into a fresh directory.
4. Install Git LFS and verify LFS files check out.
5. Run builds/tests and verify remote/branches.
6. Move unpushed changes to the new clone via checked patches/cherry-picks.
7. Delete the old clone only after the owner confirms no needed data remains.

**Do not simply run `git pull` in an old clone** assuming history was replaced. Local branches, reflogs, tags, and old refs may remain; accidental pushes can reintroduce old history.

### 9.5. Transferring Unpushed Changes to the New History

For pure source-code changes, the team can:

- Export patches from unpushed commits and apply them to a new branch after review.
- Cherry-pick commits to keep if content and parents match cleanly.
- Create a new branch on the new base and re-apply edits manually.

Illustrative example for code commits:

```bash
# Replace with full SHA of identified unpushed commit
OLD_COMMIT_SHA=REPLACE_WITH_FULL_COMMIT_SHA
git format-patch -1 "$OLD_COMMIT_SHA" --stdout > ../local-work.patch

# In the new clone: apply patch after inspecting contents
git am ../local-work.patch
```

Patching is not ideal for all binaries. For large LFS files, copy the actual file from backup, verify checksum, place into the new clone, and add per `.gitattributes`. Never put old pointers into the working tree if the new remote does not serve those objects.

### 9.6. PRs, Reviewers, and Merge Checks

History rewrites can leave open PRs pointing to old source/base SHAs. The team needs to:

- Record PR IDs, source/destination refs, and reviewer statuses before the freeze.
- Decide whether to close, recreate, or update PRs within Bitbucket capabilities.
- Re-read diffs on the new history; do not assume prior approvals remain valid.
- Re-run Pipelines and merge checks on the new commits.
- Verify whether merged PRs must preserve diff/audit history.
- Never try to push hidden PR refs or manually alter Bitbucket-managed refs.

For merged PRs, Bitbucket Cloud may store extra refs to retain diffs. If those refs need handling, work with Atlassian Support and evaluate PR data loss first.

### 9.7. Tags, Releases, and Signatures

Commit rewrites change SHAs, therefore:

- Annotated tags may point to new objects or require recreation.
- Old commit/tag signatures fail verification for new commit SHAs.
- Release notes, manifests, artifact provenance, and deployment records need mapping.
- CI cache keys referencing old commit SHAs may become invalid.
- Webhook/deployment systems may store old SHAs; update or mark historically.
- Downstream repositories/submodules pinning old commits must move to new SHAs.

Do not delete old tags or bulk re-sign without release owner confirmation. Keep the commit map for traceability.

## 10. Key Git LFS Limitations on Bitbucket Cloud

### 10.1. Storage by Plan

Bitbucket Cloud Git LFS storage depends on the plan. Atlassian's Storage policy page currently lists tier allocations:

| Documented Plan | LFS Storage |
| --- | ---: |
| Free (up to 5 users) | 1 GB |
| Academic | 5 GB |
| Standard (5+ users) | 5 GB |
| Premium (5+ users) | 10 GB |

Rates and commercial policies are subject to change. Before migrating, verify actual quota in **Bitbucket account settings → Git LFS** and current pricing policies. Atlassian currently states no size limit on a **single pushed LFS file**, though total LFS storage remains capped by plan and add-ons.

### 10.2. Forks Do Not Automatically Copy LFS Objects

Per current Atlassian limitations docs, when forking a repository with Git LFS:

- Git pointer files are copied to the fork.
- LFS objects are not copied to the fork's new remote storage.
- Pointers may still reference the original storage, which the fork may lack permission to access.
- Cross-fork pull requests are also impacted if LFS objects have not been transferred.

To create an independent fork, follow Bitbucket's instructions:

```bash
# Inside the fork clone:
git remote add old-origin git@bitbucket.org:acme-lab/asset-catalog.git
git lfs fetch --all old-origin
git lfs push --all origin
git lfs pull
```

These steps require read access to LFS objects in the original repository and push access to LFS objects in the fork. Verify permissions/objects after transfer; do not assume a fork contains all files simply because Git pointer files appear.

### 10.3. Repository Archives Do Not Contain LFS Objects

Archives downloaded from Bitbucket for a repository/branch/tag with LFS contain only **pointer references**, not actual LFS file contents. Thus UI-downloaded archives are **not full backups** of an LFS-enabled repository.

To back up manually:

```bash
git clone git@bitbucket.org:acme-lab/asset-catalog.git asset-catalog-backup
cd asset-catalog-backup
git fetch --all --tags
git lfs fetch --all origin
```

After downloading all Git refs and LFS objects, archive the clone folder using an approved backup tool. If only `main` was cloned without fetching full LFS history, the archive represents only fetched data; do not claim all historical objects are backed up.

### 10.4. Repositories with LFS Cannot Be Transferred Normally

Atlassian currently notes **repository transfer is disabled** for repos already containing LFS files, because the new owner may not receive permissions to LFS objects and certain PR/issue metadata does not transfer properly.

If workspace/owner migration is needed, do not click Transfer under normal flows expecting LFS to work. The documented approach is:

1. Clone the old repository.
2. Fetch all LFS objects via `git lfs fetch --all origin`.
3. Create a new repository in the target workspace.
4. Add the new remote.
5. Push Git branches/tags per plan.
6. Push LFS objects via `git lfs push --all new-origin`.
7. Update remotes on fresh clones.
8. Reconfigure users/permissions and accept that metadata like issues/PRs is not automatically copied.

This is a **separate repository migration**, not just changing a remote URL. Assign an owner responsible for metadata, access controls, webhooks, and CI.

### 10.5. Git LFS Locking Is Not Supported on Bitbucket Cloud

Git LFS provides file locking in some hosting providers, but Atlassian currently documents that **Bitbucket Cloud does not support Git LFS lock functionality**.

For hard-to-merge binaries:

- Designate an asset owner/team.
- Use dedicated branches for asset edits and PR reviews.
- Use external file/asset management tools if true locking is required.
- Avoid two people editing the same binary concurrently without coordination.
- If locking is required, evaluate organization-approved solutions rather than assuming `git lfs lock` works on Cloud.

### 10.6. Deleting LFS Objects Is Destructive

Atlassian warns that deleting LFS files from remote storage is **destructive**:

- Git pointer files remain in the repository.
- Branches/tags/revisions referencing the pointer may fail to check out.
- Deleted LFS files may be unrecoverable without backups.
- Using BFG to delete pointers in the core repo does not delete remote LFS objects.

**Do not delete LFS objects to try reducing quota** during migration. Before reclaiming storage, ensure full backups, identify all referencing refs, understand retention, and get repository owner approval.

### 10.7. Hidden Refs and PR History

After rewriting, local Git size may shrink while Bitbucket Cloud still reports high repository size because the service keeps extra references for merged PR diffs. Atlassian Support can help identify/remove these refs, but deletion may lose **historic pull request data**.

Separate the two goals:

- **Git LFS migration**: convert blobs in rewritten refs to LFS pointers.
- **Remote repository storage cleanup**: address references/objects still retained by Bitbucket per service policy.

Do not promise the team that BFG will immediately shrink Bitbucket's reported repository size.

## 11. Integrating Git LFS with Bitbucket Pipelines and Runners

### 11.1. CI Must Fetch Actual Content

Post-migration, Git checkout may require Git LFS to download actual files. Build scripts cannot use pointer text instead of assets. Verify inside the runner:

```bash
git lfs version
git lfs ls-files
git lfs pull
```

If the runner image lacks Git LFS, choose a maintained/updated image with Git LFS or install it per security policy. Do not install packages from untrusted sources in every build just as a "quick fix."

### 11.2. Example Pipeline Using an LFS Asset

The example below assumes the runner image has Git LFS installed and the repository tracks `assets/hero.psd`:

```yaml
image: atlassian/default-image:4

pipelines:
  default:
    - step:
        name: Verify LFS assets before build
        script:
          - git lfs version
          - git lfs pull
          - test -s assets/hero.psd
          - ./scripts/build.sh
```

This is an illustrative configuration. Verify whether the actual image version includes Git LFS, the asset path is correct, and `build.sh` is reviewed. `test -s` only checks file existence/non-emptiness; add checksums or application tests to verify content.

### 11.3. LFS and Self-Hosted Runners

For self-hosted runners:

- Require network/DNS/TLS access to Bitbucket Git and LFS endpoints.
- Runner identity needs read permissions on repository and LFS content.
- Ensure Git LFS client version and hooks/filters function.
- Do not leave LFS objects/caches holding sensitive data on shared hosts without retention/permissions.
- Monitor disk space and cache as LFS objects can consume considerable local storage.
- On ephemeral runners, confirm every job downloads all needed objects.
- Do not enable skip-download-errors to get "false-green" builds when assets are missing.

### 11.4. Pipelines PRs and Forks

Bitbucket Cloud has the limitation that LFS objects are not automatically copied to forks. Consequently:

- Fork PRs may expose pointers while runners cannot fetch LFS objects.
- Do not grant sensitive secrets/runners to forks just to resolve download errors.
- Confirm forks hold LFS objects or use internal-branch workflows per policy.
- Document affected cross-fork PRs prior to migration and how to handle them.
- Merging a fork PR does not automatically guarantee LFS objects transferred to the destination remote store.

### 11.5. Webhooks and Automation

History rewrites change commit SHAs. Webhook consumers, deployment scripts, commit statuses, bots, and external systems may retain old SHAs:

- Check whether automation pins specific commit SHAs or refs.
- Confirm builds/deployments trigger on new commits.
- Handle duplicate/outdated webhook deliveries if systems store state.
- Prevent bots from pushing old branches/tags during the freeze.
- After reopening, check event payloads and audit logs for new PRs/branches.

## 12. Troubleshooting Git LFS After Migration

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Opened file shows `version https://git-lfs.github.com/spec/v1` | Working tree holds pointer because smudge/checkout did not fetch object | Install Git LFS, check network/auth, run `git lfs pull`. |
| `git push` reports LFS upload failed | Pre-push hook not running, quota/permission/network error | `git lfs version`, `git lfs env`, check quota and endpoint. |
| `git lfs ls-files` missing expected files | `.gitattributes` pattern mismatch or file unmigrated | `git check-attr`, check case/paths and migration include patterns. |
| Current file is pointer but Git history still large | Only tracked/renormalized snapshot, history unrewritten | Check `git lfs migrate info --everything`; plan rewrite if required. |
| Fresh clone fails on an older branch | LFS object unuploaded, missing permissions, or bad pointer | `git lfs fetch --all origin`, `git lfs fsck`, check refs/object access. |
| CI fails while local works | Runner lacks Git LFS, credentials, or differs in network | Check image, runner permissions, and `git lfs pull` in step. |
| LFS storage grows unexpectedly | Migration too broad or many historical versions | Review inventory/object usage; do not delete objects without checking refs. |
| Repository size on Bitbucket did not drop | Hidden refs for PR history or object service retention | Compare local/remote, contact Atlassian Support if needed, weigh PR history. |
| Fork cannot download LFS files | Fork only has pointers, LFS objects uncopied | Transfer LFS objects via `git lfs fetch --all` from source and `git lfs push --all` to fork. |
| PR diff/approval changed post-migration | New commit SHAs alter PR revisions | Update/recreate PR and re-review per policy. |
| Developer accidentally pushes old clone | Old local refs/history still present | Stop pushes, re-freeze, assess refs, restore from new baseline. |
| Signed tag no longer validates | Rewritten commit target invalidates signature | Recreate/re-sign tag per release policy, keep old/new mapping. |

### 12.1. Checking LFS Endpoint and Environment

Diagnostic commands:

```bash
git lfs version
git lfs env
git remote -v
git config --show-origin --get-regexp '^lfs\.'
git lfs logs last
```

`git lfs env` and logs can expose endpoint/path details; before sharing, redact usernames, internal URLs, headers, and credentials. Avoid full debug logging if tokens risk being recorded.

### 12.2. Checking Pointers and Attributes

```bash
git check-attr -a -- assets/hero.psd
git lfs ls-files --all
git show HEAD:assets/hero.psd
git lfs fsck
```

If pointers are well-formed but objects are absent remotely, inspect upload logs and refs; never manually edit pointers by guessing OIDs. Git LFS objects are identified by content SHA-256, so any byte modification yields a different OID.

### 12.3. Do Not Mask Download Errors with skip-download-errors

Bitbucket Support describes `lfs.skipdownloaderrors` or `GIT_LFS_SKIP_DOWNLOAD_ERRORS` to skip smudge errors and allow checkout to proceed with pointers. This can help special investigative workflows, but carries risks:

- Git commands may report success even though real files failed to download.
- Builds/tests may run against pointer text and produce wrong outputs.
- CI/deployments may publish artifacts missing content.

Do not enable by default in Pipelines/runners. If used for a one-off investigation, document scope, ensure outputs are not released, and revert config afterward.

## 13. Runbook for Handling Issues During Migration

### 13.1. Before Starting: Go/No-go

Proceed with remote rewrite only when **all** criteria pass:

- [ ] Repository/workspace/remote verified.
- [ ] Owner and migration operator assigned.
- [ ] File patterns, branch/tag scope, and tool reviewed.
- [ ] Contributors pushed or backed up all changes to preserve.
- [ ] Pushes/merges/bots frozen per plan.
- [ ] Mirror clone and backup readable/restorable.
- [ ] Existing LFS objects fetched if repo already used LFS.
- [ ] LFS quota sufficient for all historical versions.
- [ ] Sandbox dry run passed: pointers, objects, checkout, build/test.
- [ ] Plan for refs, PRs, tags, signatures, CI, and downstream approved.
- [ ] Stop authority and recovery plan in place.

If any critical item is missing, **NO-GO**. Never use force-push to discover whether the remote has the right refs.

### 13.2. Step 1 — If Migration Fails Before Pushing

If BFG/native migrate fails on the local clone:

1. Keep the remote repository frozen.
2. Save logs/exit codes and tool version.
3. Do not push the broken clone.
4. Check disk space, backups, and local ref status.
5. Create a fresh working copy from backup or clean mirror clone.
6. Fix patterns/tool version in sandbox and retry.

The remote has not changed if nothing was pushed; **no force-push is needed to "undo" a purely local migration**.

### 13.3. Step 2 — If Push Started But Failed Mid-Way

When LFS upload or Git ref push is interrupted:

1. Maintain the freeze; prevent contributor pushes.
2. Record which refs updated, which did not, and which LFS objects uploaded.
3. Verify object availability remotely via a controlled fresh clone/checkout.
4. If migration can complete, proceed only after verifying objects, refs, and quota.
5. If rolling back, use the backup mirror and ref inventory to restore **old refs** per approved plan.
6. Re-verify a fresh clone and LFS/Git contents before reopening access.

Uploaded but unreferenced LFS objects may consume storage; do not manually delete them without confirming no other refs use them.

### 13.4. Step 3 — If Files Fail to Download Post-Migration

Do not reopen merges when required files fail checkout:

- Identify pointer OID and size.
- Check whether the object was uploaded.
- Verify LFS permissions, quota, and endpoint.
- Check which branch/tag references the pointer.
- If the object exists in backup, follow an approved upload procedure.
- Run fresh clone, `git lfs pull`, `git lfs fsck`, and verify checksums.

Never manually alter a pointer's OID to point at another file. The OID must match the exact SHA-256 of the file content.

### 13.5. Step 4 — If a Developer Pushes Old History Post-Migration

1. Halt further pushes to the repository.
2. Identify the contributor, clone, and pushed ref.
3. Compare commit SHA/branch against the new baseline and backup.
4. Do not reflexively force-push back; assess which refs had old history reintroduced.
5. Create a clean clone from the current remote once the plan is set.
6. Reapply valid changes onto the new baseline via patch/cherry-pick.
7. Owner updates refs and verifies LFS objects.
8. Notify the entire team and reiterate not to use old clones.

### 13.6. Step 5 — Maintenance Window Exit Criteria

Reopen pushes/merges only when:

- Critical branches/tags point to correct new refs.
- Required LFS objects are uploaded and downloadable.
- Fresh clone succeeds.
- Builds/tests with large assets pass.
- PRs/reviewers/merge checks are handled.
- Team knows old clones must be retired from workflows.
- CI/webhooks/downstream updated with new SHAs/refs.
- Owner confirms backup and mapping are stored.

If anything remains incomplete, hold the freeze or reopen narrowly per the incident/migration owner's decision.

## 14. Case Study: Moving a 2.4 GB Asset Catalog to LFS

### 14.1. Hypothetical Context

The Product Design team has a repository:

```text
Workspace:        acme-lab
Repository:       asset-catalog
Local Git size:   2.4 GB
Contributors:     8
Branches:         main, develop, release/2.x, 3 feature branches
Tags:             v2.0.0, v2.1.0, v2.2.0
Large files:      PSD, MP4, Blender assets
Bitbucket Cloud:  Git LFS not configured for historical blobs
```

Large design files were committed repeatedly. The team wants to shrink Git history for faster clones and manage binary assets via LFS.

### 14.2. Inventory

After running `git lfs migrate info --everything` on a working clone and reviewing the inventory, the team chooses:

| Pattern | Reason | Decision |
| --- | --- | --- |
| `*.psd` | Source design files needing versioning with project | LFS |
| `*.mp4` | Preview videos used in demos | LFS |
| `*.blend` | Blender project files | LFS |
| `*.json` | Text manifests/configs | Regular Git |
| `build/*.zip` | Rebuildable artifacts | Move to artifact storage, not LFS |
| `.env` | May contain secrets | Do not commit; handle via security policy |

The team checks LFS quota across all historical versions and confirms capacity. They also verify no files to keep fall outside selected patterns.

### 14.3. Coordination Plan

- Project lead announces the freeze window.
- Eight contributors push branches and note incomplete commits.
- PR owners handle open PRs per team decision.
- CI owner pauses scheduled pipelines and ref-updating bots.
- Repository admin restricts pushes temporarily to the migration operator only.
- Migration operator takes a mirror clone, fetches existing LFS objects if any, and creates backups.
- BFG/native migration is tested on a sandbox first.

### 14.4. Execution and Verification

Suppose the team selects BFG per Atlassian docs:

1. Mirror clone and back up.
2. Run BFG with approved patterns.
3. Verify commit SHAs, branches, tags, and pointers.
4. Install Git LFS hooks in the mirror repository.
5. Perform planned force-push during the freeze window.
6. Create a fresh clone from Bitbucket.
7. Run `git lfs pull`, `git lfs fsck`, open PSD/MP4/Blend files, and run builds.
8. Compare checksums of selected files against backup.
9. Update commit references for CI/releases.

### 14.5. Returning the Team to Work

- Each contributor keeps the old clone read-only during transition.
- Creates a new clone, confirms Git LFS is installed and files download.
- Moves unpushed local work to a new branch.
- Recreates/updates PRs per workflow and re-reviews diffs.
- CI owner confirms build runners fetch all LFS objects.
- Project lead reopens pushes/merges once owner approves.

### 14.6. Outcome and Limitations

Suppose Git history in the new clone drops substantially, yet Bitbucket Cloud still reports a high repository size. The team does not immediately declare the migration failed: Atlassian may retain hidden refs for merged PR diffs. The owner contacts Support to investigate while weighing PR history impact before requesting ref deletion.

**Lesson:** Migration success is measured by accurate pointers/objects, working clones/builds, updated refs, and team synchronization; reported repository size is a separate metric influenced by internal references.

## 15. Lab Exercise: Migrating a Sandbox Repository

**Lab conditions:** Create a dedicated Bitbucket Cloud repository, e.g., `devops-lab/lfs-migration-practice`. Use dummy binary files provided by the instructor containing no customer data, unlicensed copyrighted assets, or secrets. **Never practice history rewrites on a real project repository.**

### Part A — Creating History with Binary Files

The instructor provides a sample file `assets/sample-design.bin`. Learners:

1. Create and clone the sandbox repository.
2. Create the `main` branch.
3. Add the binary file and make an initial commit.
4. Modify the sample file with a second dummy version and commit again.
5. Create a feature branch and tag `v0.1.0`.
6. Push branches/tags to Bitbucket.
7. Record Git size, branch list, tags, and commit SHAs.

Goal: establish history with multiple versions of the same file to observe the difference between current tracking and history migration.

### Part B — Testing Tracking-Only Behavior

1. Install Git LFS.
2. Run `git lfs track "*.bin"`.
3. Commit `.gitattributes`.
4. Run `git add --renormalize .` and inspect the staged diff.
5. Commit the current snapshot.
6. Run `git lfs ls-files` and view the pointer at HEAD.
7. Run `git lfs migrate info --everything` to observe remaining historical blobs.

Learners explain why the current file is an LFS pointer while older commits still retain blobs.

### Part C — Preparing Migration

1. Ensure all lab users have pushed changes.
2. Freeze pushes and record refs/SHAs.
3. Mirror clone the sandbox.
4. Back up the mirror folder.
5. Run `git lfs migrate info --everything` on a working clone.
6. Select exact pattern `*.bin`.
7. Verify LFS quota and permissions.
8. Confirm instructor approval before rewriting the sandbox remote.

Without approval or backup, stop at the simulation step and do not force-push.

### Part D — Running Native Migration on a Dedicated Clone

In the backed-up sandbox clone:

```bash
git lfs migrate import --everything --include="*.bin" \
  --object-map=../lfs-lab-commit-map.csv
```

After completion:

- Save the commit map.
- Verify local branches/tags.
- Verify `.gitattributes` and pointers.
- Run `git lfs fsck` on local objects.
- Do not push if patterns are wrong or refs are incomplete.

### Part E — Push and Fresh Clone

Only upon instructor confirmation:

1. Push rewritten sandbox refs using approved refspecs.
2. Confirm LFS object upload finishes.
3. Create a fresh clone from Bitbucket.
4. Run `git lfs pull`, `git lfs ls-files`, and `git lfs fsck`.
5. Check out important tags/branches.
6. Open the binary file and compare its checksum against the fixture.
7. Record new source SHAs and refs.

Never use force-push on any repository outside the designated sandbox.

### Part F — Team Coordination Drill

Suppose there are three developers:

- Developer A has unpushed commits on an old clone.
- Developer B has an open PR.
- Developer C clones the repository only after migration.

Learners write instructions for each person:

1. A must back up unpushed code/binaries and reapply on a new branch; do not push from the old clone.
2. B must check the new PR source SHA, recreate/update the PR per policy, and re-run checks.
3. C must install Git LFS, fresh clone, fetch/pull, and verify assets.
4. The migration owner must store the commit map, old/new refs, freeze timestamp, and confirm everyone is synced.

### Part G — Comparing Bitbucket Cloud Limitations

Learners answer:

- Does forking a repository automatically copy LFS objects?
- Do archives downloaded from Bitbucket contain LFS binaries?
- Can a repo with LFS be transferred directly to another workspace?
- Does Bitbucket Cloud support Git LFS file locks?
- If remote repo size does not shrink after BFG, what should be checked?

Answer using Atlassian documentation and explain impacts on team workflows.

### Part H — Lab Report

Report template:

```text
LAB: Bitbucket Git LFS migration
WORKSPACE/REPO: <SANDBOX_REPO>
MIGRATION_TOOL: <BFG_OR_GIT_LFS_MIGRATE>
GIT_LFS_VERSION: <VERSION>
PATTERNS: <APPROVED_PATTERNS>
OLD_REFS: <INVENTORY_LINK>
NEW_REFS: <INVENTORY_LINK>
BACKUP: <LOCATION_AND_VERIFIED_STATUS>
LFS_OBJECTS: <COUNT_OR_OBSERVED_RESULT>
FRESH_CLONE: <PASS/FAIL>
CHECKSUMS: <PASS/FAIL/NOT_TESTED>
PR_AND_CI: <UPDATED_OR_NOT_APPLICABLE>
TEAM_SYNC: <CONFIRMED/PENDING>
LIMITATIONS: <KNOWN_ISSUES>
NO_PRODUCTION_REPO_USED: YES
```

Do not fill in `PASS` without observing it. If simulated only, write **SIMULATED**.

### Acceptance Criteria

| Criterion | Passing Evidence |
| --- | --- |
| **Understand LFS** | Explains pointers and remote LFS object storage. |
| **Right Method** | Distinguishes track, renormalize, and history rewrite. |
| **Inventory** | Includes file patterns, refs, tags, PRs, and quota. |
| **Backup** | Verified copies of mirror clone and LFS objects. |
| **Migration** | Runs one tool cleanly on sandbox with commit map/ref list. |
| **Verification** | Fresh clone downloads LFS objects and checksums match. |
| **Coordination** | Includes freeze, fresh-clone instructions, and unpushed work handling. |
| **Bitbucket Cloud** | Accurately states fork/archive/transfer/locking/hidden refs limits. |
| **Safety** | No production rewrites and no sensitive data used. |

## 16. Migration and Post-Rewrite Coordination Checklist

### 16.1. Before Migration

- [ ] Confirmed correct Bitbucket Cloud repository/workspace/remote?
- [ ] Assigned owner, migration operator, approver, and freeze schedule?
- [ ] Identified file types/paths needing LFS and excluded files that should not be versioned in Git?
- [ ] Inspected refs, branches, tags, PRs, forks, and downstream clones?
- [ ] Calculated LFS storage for **all historical versions**?
- [ ] All contributors pushed or backed up unpushed work?
- [ ] Planned pause for CI, bots, scheduled jobs, and webhook writers?
- [ ] Created mirror clone and independent backup?
- [ ] If repo already used LFS, fetched all LFS objects into backup?
- [ ] Dry-ran migration on sandbox?
- [ ] Verified BFG/native tool version, patterns, and rewrite options?
- [ ] Prepared refspec/force-push and recovery plan?

### 16.2. During Migration

- [ ] Freeze remains intact; no unplanned pushes/merges?
- [ ] Only the migration operator holds needed write access?
- [ ] Tool is running on backed-up clone, not accidentally on a working repo?
- [ ] Patterns accurate, not converting secrets/text/build artifacts?
- [ ] Old/new SHA mapping or corresponding ref inventory generated?
- [ ] `.gitattributes` holds proper rules for new files?
- [ ] LFS objects created and fully uploaded?
- [ ] No upload, quota, permission, or missing-object errors?
- [ ] Only reviewed and approved refs pushed?
- [ ] No attempt to overwrite Bitbucket-managed hidden PR refs?

### 16.3. After Migration

- [ ] Fresh clone from Bitbucket works?
- [ ] Git LFS client present on developer machines and CI runners?
- [ ] Files download via LFS checkout/pull?
- [ ] LFS fsck and checksum checks pass?
- [ ] Branches/tags and commit map reconciled?
- [ ] PRs/reviews/merge checks handled?
- [ ] Commit/tag signatures and release references evaluated?
- [ ] CI/webhooks/deployment integrations updated with new SHAs/refs?
- [ ] All developers instructed to re-clone and not push old clones?
- [ ] Fork/archive/transfer/locking limitations communicated?
- [ ] Owner confirms backup, maintenance window, and audit record?
- [ ] Pushes/merges reopened only after all checks pass?

### 16.4. Error Handling Rules

- [ ] Stop pushes whenever remote status is unclear.
- [ ] Never force-push repeatedly to experiment.
- [ ] Do not delete backups/mappings/logs before post-verification ends.
- [ ] Do not delete LFS objects to reclaim quota without checking refs.
- [ ] Do not ask Support to purge hidden refs without evaluating PR history.
- [ ] Never allow developers to push old clones after publishing new history.
- [ ] Document cause, affected refs, decision maker, and next steps.

## 17. Self-Check Questions

**1. Where does Git LFS store the actual file?**  
In LFS object storage; the Git repository holds a pointer file referencing the actual content by OID and size.

**2. Does the pointer file contain the full binary?**  
No. It is a small text file containing version, SHA-256 OID, and size.

**3. Does `git lfs track` convert old blobs in history?**  
No. It updates `.gitattributes` for files added/committed afterward.

**4. What does `git add --renormalize .` solve?**  
Reapplies attributes to files already tracked in the index so the new snapshot stores proper pointers; old commits still retain blobs.

**5. When must history be rewritten?**  
When the goal is converting large blobs already in previous commits to LFS, not merely handling the current snapshot.

**6. Why do commit SHAs change after migration?**  
Commits get new trees/parents when blobs become pointers; commit hashes depend on content and metadata, so reachable commits can receive new SHAs.

**7. Why is a mirror clone needed?**  
To back up/capture a broader ref scope than a normal branch clone, including branches/tags readable by the account.

**8. Does a mirror clone automatically download all LFS objects?**  
Do not assume so. If the repo already has LFS, run `git lfs fetch --all origin` to pull object data across refs.

**9. Why must pushes and merges be frozen?**  
So no new commits or ref changes occur mid-rewrite, avoiding lost changes and unintended state overwrites.

**10. Why back up before running BFG?**  
BFG rewrites history and can alter many refs; backups enable recovery if patterns or migration fail.

**11. Is BFG supported by Atlassian?**  
No. Atlassian provides educational guides but explicitly states BFG is a third-party tool unsupported by Atlassian.

**12. What does `--no-blob-protection` mean in the BFG example?**  
It disables BFG's protection of latest blobs so even the newest version converts; review carefully since it removes a safeguard.

**13. Why not force-push right after BFG finishes?**  
Because refs, pointers, LFS objects, backups, quota, and sandbox results must be checked before updating the remote.

**14. Does `git lfs migrate import --everything` automatically update remote refs?**  
No. It rewrites recognized local refs; the operator must push approved refs.

**15. Why keep an old/new SHA commit map?**  
To update PRs, tags, release records, CI, webhooks, and downstream systems still referencing old SHAs.

**16. After rewrite, can developers just `git pull` their old clone?**  
Not recommended. Old clones retain old local branches/tags/refs; a fresh clone starts cleanly from the new baseline and avoids re-pushing old history.

**17. How should unpushed developer code be transferred?**  
Back up patches/bundles or commits, then cherry-pick/reapply on a new branch after verification; for large binaries, copy real files and add via LFS.

**18. Why fetch LFS objects before backup if the repo already uses LFS?**  
Git mirrors only protect Git refs/objects; LFS content is a separate store requiring separate fetch/backup.

**19. How to verify a file is tracked by LFS?**  
Use `git check-attr`, `git lfs ls-files`, `git lfs status`, and inspect the pointer in the commit.

**20. How to verify LFS objects are not missing?**  
Fresh clone, `git lfs pull`, `git lfs fsck`, open files, and compare checksums against known-good copies.

**21. Why might Bitbucket repository size not drop after BFG?**  
Bitbucket Cloud may hold hidden refs for merged PR diffs; handling them requires Atlassian Support and can impact PR history.

**22. Does forking a repository automatically copy LFS objects?**  
Under current Bitbucket Cloud limits, forking copies pointers but does not copy LFS objects to the fork's remote store.

**23. Do Bitbucket UI archives include full LFS binaries?**  
No. Archives may contain only pointer references; complete backups require cloning and fetching LFS objects.

**24. Can an LFS-enabled repository be transferred directly to another owner/workspace?**  
Bitbucket Cloud currently restricts transferring repositories with LFS; use the workflow of creating a new repo, pushing Git refs and LFS objects, and reconfiguring metadata/permissions.

**25. Does Bitbucket Cloud support Git LFS file locking?**  
Per current documentation, no. Teams need branch/ownership workflows or external locking tools.

**26. Why not use LFS for every file?**  
Because LFS has quotas, requires object downloads, binary diffs are hard to review, and large artifacts/datasets often fit package/object storage better.

**27. What does `git lfs fsck` check?**  
Checks consistency/integrity of LFS objects present in the clone; combine with fetch/fresh clone to verify the remote holds all objects.

**28. Why not enable skip-download-errors for CI?**  
Git checkout may report success even when real files fail to download, causing builds to run on pointer text or ship missing assets.

**29. What should be done if a developer pushes an old clone post-migration?**  
Stop pushes, re-freeze, identify affected refs, compare with baseline/backup, and reapply valid edits on the new history.

**30. When can the repository be reopened after migration?**  
When refs, LFS objects, fresh clone, build/test, PRs, CI, tags, downstream references, and team instructions are verified by the owner.

## References

1. [Use Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/) — Installing Git LFS, `git lfs install`, tracking patterns, and pushing new LFS files.
2. [Use Git LFS with existing Bitbucket repositories — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-existing-bitbucket-repositories/) — Why tracking alone does not convert past history and how to begin migrating existing repositories.
3. [Use BFG to migrate a repo to Git LFS — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bfg-to-migrate-a-repo-to-git-lfs/) — Mirror clone, backup, BFG conversion, force-push, team freeze, and hidden PR refs limitation; docs also state BFG is an unsupported third-party tool.
4. [Current limitations for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/current-limitations-for-git-lfs-with-bitbucket/) — Forks do not copy LFS objects, archives hold pointers only, repo transfer and file locking limits.
5. [Storage policy for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) — Git LFS quotas per plan, checking usage, and purchasing policies.
6. [Manage large files with Git Large File Storage (LFS) — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/) — Overview of using Git LFS on Bitbucket Cloud.
7. [git-lfs-migrate — Git LFS documentation](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-migrate.adoc) — Import/export modes, include/exclude, `--everything`, object map, and ref scope.
8. [Git LFS FAQ — Git LFS documentation](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-faq.adoc) — Tracking existing files, `git add --renormalize`, pointers, and old history.
9. [Git attributes — Git documentation](https://git-scm.com/docs/gitattributes) — How `.gitattributes` applies filters and patterns.
10. [Git push — Git documentation](https://git-scm.com/docs/git-push) — Refspecs, force push, and `--force-with-lease`.
11. [BFG Repo-Cleaner](https://rtyley.github.io/bfg-repo-cleaner/) — Documentation for the third-party Git history rewriting tool.

## Summary

**Git LFS** stores binary content in LFS object storage and keeps pointers in the Git repository. `git lfs track` only configures rules for future commits; `git add --renormalize` can convert the current snapshot but **does not remove blobs from older commits**. Moving existing historical files to LFS requires **rewriting history** with a proven tool such as BFG or `git lfs migrate import --everything`. This changes commit SHAs and demands **freezing pushes/merges, inventorying refs/PRs/tags, mirror backups including LFS objects, dry runs, controlled force-pushes, and fresh clones for all members**. Post-migration, verify pointers, LFS objects, checksums, builds/tests, CI, and SHA-dependent systems. Bitbucket Cloud imposes key limits: forks do not automatically copy LFS objects, archives omit LFS binaries, repository transfers are restricted, and Git LFS locking is unsupported. **Never consider migration done simply because BFG or migrate finished running**; reopen workflows only once remote refs, LFS objects, and the whole team are verified on the new history.
