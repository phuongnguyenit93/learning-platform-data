# Comparing Commits, Branches, and File Contents

When a team collaborates in Bitbucket, reading the repository's latest content is not enough to understand **who changed what, where the change came from, and how it affects the baseline version**. Developers need to know which commit introduced a bug into the system; reviewers need to know which lines a feature branch modified relative to the destination branch; operators need to compare the code of two releases. Bitbucket provides interfaces for browsing code, commit history, and comparing changes; the Git CLI enables precise verification when the UI does not display enough detail.

This lesson belongs to the **Code Browsing and Editing** chapter of the **COLLABORATION_BITBUCKET** module, focusing on collaboration via workspaces, Git repositories, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and release security workflows. Examples prioritize **Bitbucket Cloud**, while also presenting the corresponding workflow paths in **Bitbucket Data Center**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the differences between a **commit**, a **branch**, a **commit SHA**, **file content at a revision**, and a **diff**.
2. Use the Bitbucket Cloud UI to view commits, compare branches/tags, browse file contents, and inspect file history.
3. Use Data Center's **Compare** page to choose a branch, tag, or commit as source/destination.
4. Apply the Git CLI to compare **two snapshots**, **changes specific to a branch**, and **a file at two revisions**, without confusing `git diff` with `git log`.
5. Read diff output during PR reviews: added/removed lines, renames, binary files, file modes, conflicts, and display limits.
6. Verify change scope before merging or deploying, while checking related builds, reviewers, and merge checks.

## 2. Core Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| Repository | Git store holding the project's objects, refs, and history | `checkout-api` |
| Commit | A code state snapshot with an identifier and parent commit links | `a1b2c3d` |
| Commit SHA | Commit identifier; use the full SHA when exact traceability is needed | `a1b2c3d…` |
| Branch | Named ref pointing to a commit; moves to new commits as the branch advances | `main`, `feature/coupon` |
| Tag | Ref used to mark a commit, typically for releases | `v1.4.0` |
| File revision | Content of a file path in the Git tree at the selected commit/tag/branch | `src/cart.ts` at `main` |
| Diff | Differences between two code contents or states | An added function or a deleted line |
| Merge base | A best common ancestor of two commits in the history graph | The point where `feature` branched off `main` |
| Source / destination | Origin of changes and the target branch/version to compare against | `feature/coupon` → `main` |

**Three different questions require three different views:**

- **What did a commit do?** View that commit's diff against the appropriate parent: `git show COMMIT`.
- **Where do two code states currently differ?** Compare snapshots directly: `git diff A B`.
- **What has the feature branch changed since diverging from main?** Compare the merge base with the tip of feature: `git diff main...feature`.

Diff output **is not identical to a commit list**. Two histories can differ while ending up with identical final content (e.g., squash merge, cherry-pick, or reverted changes). Conversely, one commit SHA can exist on multiple branches because those branches share that commit.

## 3. Setting Up the Environment and Running Example

Suppose a team has private repository `team-commerce/checkout-api` in Bitbucket Cloud. The `main` branch holds the version undergoing integration testing; the `feature/coupon` branch contains coupon calculation changes. The team wants to know:

- Which files did the feature branch add, modify, or delete?
- What did each commit on the feature branch change?
- If `main` also moved forward, is the difference between **the two branch tips** the same as the PR's changes?
- What does `src/coupon.ts` look like before and after a commit?

Illustrative history model:

~~~text
                  C  (main)
                 /
A ----- B ------+
         \
          D ----- E  (feature/coupon)

The merge base of main and feature/coupon is B.
The main branch has commit C after B.
The feature/coupon branch has commits D and E after B.
~~~

In this example:

| Query | What Is Compared | Interpretation |
| --- | --- | --- |
| `git diff main feature/coupon` | Content at **C** vs. **E** | Current difference between the two branch tips |
| `git diff main...feature/coupon` | Content at **B** vs. **E** | Changes specific to feature since the common ancestor |
| `git log main..feature/coupon` | Commits reachable from E but not from C | Commit list D, E |
| `git log feature/coupon..main` | Commits reachable from C but not from E | Commit list C |
| `git log main...feature/coupon` | Commits belonging exclusively to one side or the other | Commits C, D, and E |

*Note:* the diagram assumes a simple history with a single merge base. Git supports more complex histories with merges/rebases; therefore, inspect commit SHAs and graph structure rather than looking only at commit counts.

### Required Permissions and Data

To browse a private repository in Bitbucket, learners need at least **Read** permission on the repository under the active permission model. Opening PRs, commenting, or merging may require additional permissions/approvals. Merely viewing diffs and running `git diff` does not require Write permission; do not elevate account permissions just to perform read-only code inspection exercises.

## 4. Browsing Commits in Bitbucket Cloud

### 4.1. Viewing Commit History

1. Open the right **workspace → repository** in Bitbucket Cloud.
2. Select **Commits** in the repository navigation bar.
3. Choose the branch or tag to follow in the revision filter if provided by the UI.
4. Read the **commit message, author, timestamp, and SHA**; open a commit to view changed files and diff content.
5. Cross-reference the commit SHA with PRs or build results if linked information is available.

If you need to trace a bug, start near the commit around when the bug appeared, inspect commits affecting relevant files, and examine the diff. Do not conclude a commit caused a bug solely because its timestamp is close to the failure; tests or behavioral evidence are required.

### 4.2. Seeing What a Commit Changed

When opening a commit, read in order:

1. **Commit metadata:** SHA, message, author, and parent(s).
2. **File list:** added, deleted, modified, moved/renamed, or mode-changed files.
3. **Per-file diff:** added/removed lines and context lines.
4. **PR/build links:** the PR containing the commit, and Pipelines or CI status if present.

A commit with multiple parents is a **merge commit**; diffs when viewing a merge commit may follow different presentation rules than regular commits. When you need to know what content a merge brought into the destination branch, identify the **first parent** and verify with the Git CLI (see section 8).

## 5. Comparing Branches and Tags in Bitbucket Cloud

Atlassian documentation explains how to compare branches directly from the **Branches** page:

1. Open the repository containing the branches to compare.
2. Select **Branches** in the sidebar.
3. Select a branch, e.g., **feature/coupon**, to open the branch details page.
4. In the **Compare** section, open the branch dropdown to pick the comparison branch, e.g., **main**.
5. Inspect the **Diff** and **Commits** displayed by Bitbucket.
6. Confirm the **comparison direction**: which branch is source and which is destination. Swapping direction or choosing another target branch changes the result.

When comparing branches/tags, Bitbucket Cloud displays code changes and the corresponding commit list; if there are no differences, the UI may display **No commits to display**. This is a signal to re-check the **selected revisions and comparison operation**, not definitive proof that two branches never had differing histories.

**Practical example:** when reviewing PR `feature/coupon → main`, select **feature/coupon** as source and **main** as destination. If `main` received new commits while feature was under development, also check how far ahead/behind the branch is; do not assume a tip-to-tip diff yields the same result as the PR diff.

### When to Use the UI vs. the Git CLI

| Need to Know | Where to Start |
| --- | --- |
| Which files is the feature branch changing before a PR? | **Branches → select branch → Compare** |
| Which lines did a specific commit edit? | **Commits → open commit** |
| Which changes need review and comments? | **Pull requests → Files changed** |
| How do two arbitrary commit SHAs differ in content? | **Git CLI** with `git diff SHA_A SHA_B`; Data Center has Compare with commit selectors |
| History of a file that was previously renamed? | **Git CLI** with `git log --follow` |
| Diff is too large or truncated in the UI? | **Git CLI** on a full clone or split the PR |

## 6. Comparing in Bitbucket Data Center

For **Bitbucket Data Center**, Atlassian provides a **Compare** page to compare **branches, tags, and commits**, including when source/destination reside in forks if supported by configuration/version.

1. Open the right **instance → project → repository**.
2. Select **Compare** from the sidebar.
3. Choose **Source** and **Destination** from the revision selectors; you can pick a branch, tag, or SHA.
4. Inspect the results under the **Diff** and **Commits** tabs.
5. If the results are unexpected, verify the source/destination direction and exact revisions.

Data Center documentation describes a **three-dot diff** based on the common ancestor compared against the source tip, and a **two-dot diff** directly comparing two revisions. In Cloud, navigation paths and revision selector capabilities may differ; do not apply Data Center menus verbatim to Cloud.

**Release example:** in Data Center, select tags `v1.4.0` and `v1.5.0` to see which files differ between two releases. If you need to isolate commits introduced in the new release, also read the **Commits** tab and merge history; looking only at the final snapshot diff does not fully reflect changes that were made and later reverted.

## 7. Browsing and Comparing a Single File's Content

### 7.1. Viewing a File and File History in Cloud

1. Go to the repository's **Source**.
2. Select the branch/tag/revision to inspect and open the file path.
3. Inspect the file content at the selected revision. Verify the path and branch name in the UI before drawing conclusions.
4. Use the **Diff** or **History** options on the file page (button names may vary by UI) to inspect related differences/history.
5. Open commits in history to identify changed lines, committers/authors, and reasons via messages/PRs.

Reading **a file at a revision** inspects a content snapshot; viewing **History** finds commits that touched the file; viewing **Diff** finds differences between revisions. These are three distinct goals.

Note: file history in Bitbucket Cloud may **not connect completely across file renames**. Atlassian recommends running `git log --follow -- path` locally when tracing across renames. This does not mean older commits were deleted from Git.

### 7.2. Example of a File Modified Across Two Revisions

Suppose `src/coupon.ts` originally contains:

~~~ts
export function discount(total: number): number {
  return 0;
}
~~~

The `feature/coupon` branch changes it to:

~~~ts
export function discount(total: number, code?: string): number {
  if (code === "SAVE10") return Math.round(total * 0.1);
  return 0;
}
~~~

A unified diff snippet might display:

~~~diff
 export function discount(total: number, code?: string): number {
+  if (code === "SAVE10") return Math.round(total * 0.1);
   return 0;
 }
~~~

The snippet above illustrates only **a portion of a diff after the function signature had already changed**; when comparing fully against the first version, the function declaration line is also marked removed/added. To know the exact change, always read the full hunk and context.

### 7.3. Understanding Unified Diff Notation

~~~diff
diff --git a/src/coupon.ts b/src/coupon.ts
--- a/src/coupon.ts
+++ b/src/coupon.ts
@@ -1,3 +1,4 @@
-export function discount(total: number): number {
+export function discount(total: number, code?: string): number {
+  if (code === "SAVE10") return Math.round(total * 0.1);
   return 0;
 }
~~~

| Symbol | Meaning |
| --- | --- |
| `--- a/file` | **Old** content side |
| `+++ b/file` | **New** content side |
| `@@ -1,3 +1,4 @@` | Hunk with 3 lines starting at line 1 in the old version and 4 lines from line 1 in the new version |
| `-line` | Line present in the old version but no longer identical in the new version |
| `+line` | Line appearing in the new version |
| ` line` | Unchanged context line |

**Additions/deletions in a diff do not necessarily correspond to exact typing/deletion events at that moment.** A diff describes the difference between two snapshots, while Git commit history describes recorded change history.

## 8. Comparing Commits and Branches Accurately with the Git CLI

### 8.1. Refresh Data Before Comparing

On an authorized clone with read access:

~~~bash
git status --short --branch
git remote -v
git fetch origin
git branch -a
git log --oneline --graph --decorate --all -n 20
~~~

`git fetch origin` downloads necessary refs/objects from the remote and updates remote-tracking refs; it **does not automatically merge** into the checked-out branch. In the examples below, `origin/main` and `origin/feature/coupon` are used to compare remote branch states after fetching. Do not switch branches or discard local changes just to run comparisons.

If the repository has a remote name other than `origin`, use the actual name from `git remote -v`. A branch not yet pushed to Bitbucket will **not have** an `origin/branch` ref to compare.

### 8.2. Comparing Two Snapshots Directly

~~~bash
# Compare the tips of two branches (two snapshots)
git diff origin/main origin/feature/coupon

# Two-dot syntax of git diff is equivalent to the comparison above
git diff origin/main..origin/feature/coupon

# View only changed file/line counts
git diff --stat origin/main origin/feature/coupon

# View only file names and A/M/D/R status
git diff --name-status origin/main origin/feature/coupon
~~~

With the diagram in section 3, comparing branch tips computes the diff from **C to E**. If commit C modified files different from D/E, this diff will also include the effect of `main` advancing ahead of the branch-off point.

### 8.3. Comparing Only Feature Changes from the Merge Base

~~~bash
# Comparison that usually matches "what did feature change?"
git diff origin/main...origin/feature/coupon

# Show the merge base Git uses as the reference point
git merge-base origin/main origin/feature/coupon

# Equivalent comparison against a single merge base
git diff "$(git merge-base origin/main origin/feature/coupon)" origin/feature/coupon
~~~

In the example, the reference point is **B** and the source tip is **E**. `git diff main...feature` **is not symmetric**:

- `git diff main...feature` is the diff from the merge base to **feature**.
- `git diff feature...main` is the diff from the merge base to **main**.

**Order matters.** Swapping source and destination flips which side is presented. If you want to see **the actual resulting content when integrating feature into main**, besides the feature diff you also need to inspect new changes on `main`, potential conflicts, and CI results. A three-dot diff does not guarantee a conflict-free merge.

### 8.4. A Commit List Is Not a Content Diff

~~~bash
# Commits on feature that are not in main's history
git log --oneline origin/main..origin/feature/coupon

# Commits exclusive to either side, with direction markers
git log --oneline --left-right origin/main...origin/feature/coupon

# Branching history illustrated as a graph
git log --oneline --graph --decorate origin/main origin/feature/coupon
~~~

For `git log`:

- `A..B` is **the set of commits reachable from B but not from A**.
- `A...B` is the **symmetric difference** of the commit graph: commits reachable from either side exclusively.

For `git diff`:

- `A..B` and `A B` both compare two snapshots.
- `A...B` uses **the merge base of A/B** as the old side, compared against **B**.

**This is the most common distinction in reviews:** the same three-dot syntax has different semantics in `git log` versus `git diff`.

### 8.5. Comparing a Commit Against Its Parent

~~~bash
# Information and patch for a selected commit
git show --stat --oneline a1b2c3d
git show --format=fuller a1b2c3d

# List changed file names in the commit relative to its first parent
git diff-tree --no-commit-id --name-status -r a1b2c3d^ a1b2c3d

# Compare a specific file between a commit and its parent
git diff a1b2c3d^ a1b2c3d -- src/coupon.ts
~~~

SHAs shown here are **illustrative** and must be replaced with real SHAs from `git log`. For a **merge commit**, `^` denotes the first parent; to compare against the second parent, use `^2`. For a **root commit** with no parent, `COMMIT^` does not exist; use `git show COMMIT` or an appropriate root-commit option instead.

### 8.6. Comparing a File Across Two Revisions

~~~bash
# How did the file change from the release tag to main?
git diff v1.4.0 origin/main -- src/coupon.ts

# View only the commits touching the selected path
git log --oneline origin/main -- src/coupon.ts

# Trace file history across renames (subject to Git heuristics)
git log --follow --oneline -- src/coupon.ts

# Print the full file content at each revision without checking out
git show v1.4.0:src/coupon.ts
git show origin/main:src/coupon.ts
~~~

The path after `--` is a **pathspec** restricting comparison or history to that file. When a path contains spaces, wrap it in quotes. If the file did not exist or had a different name at an older revision, `git show REV:path` can fail; you must use the file's exact path **at that revision**.

### 8.7. Comparing Uncommitted Local Edits

~~~bash
# Working file compared to the staging/index area
git diff -- src/coupon.ts

# Changes already added via git add, compared to HEAD
git diff --cached -- src/coupon.ts

# Summary of changed paths
git status --short
~~~

These commands are **local comparisons**, different from comparing commits/branches already pushed to Bitbucket. If teammates cannot see changes in Bitbucket, the changes may be **uncommitted or unpushed** to the remote.

## 9. Comparing Through Pull Requests and Code Review

When a feature is ready for review:

1. Create a PR with **Source = feature/coupon**, **Destination = main**.
2. Open the PR under **Pull requests**.
3. Select **Files changed** to browse the per-file diff, file tree, and line changes.
4. Select **Commits** to inspect commits belonging to the PR; you can view a single commit or a commit range if supported by the UI.
5. Mark items needing fixes using **inline comments** or tasks per team workflow.
6. Check reviewers, **build status/Pipelines**, branch restrictions, and **merge checks** before considering a merge.

Bitbucket Cloud documentation describes **Files changed** as allowing filtering for all changes, changes since the last review, or selecting specific commits/commit ranges from a list. Therefore, when two reviewers see different diffs, check the **diff filter** and selected revision before assuming Git history differs.

**Comparing branches before a PR** helps the author self-check; **comparing inside a PR** also ties into review comments, approval states, and merge conditions. A reasonable-looking diff alone is not sufficient to conclude a PR is allowed to merge.

### When main Advances After Feature Creation

Suppose a new commit C is pushed to `main` after feature branched off at B. The PR diff typically describes changes **from merge base B to feature tip E**. If `main` already received similar code via cherry-pick or squash, the PR might still display changes that appear already merged because commit ancestry does not record them as sharing history. Check actual commits/reviews and merge results rather than inferring from diff line counts.

Operations such as **merge, rebase, and force push** alter history or update branches, so follow your team's Git/PR policies. Simply viewing diffs does not require performing them.

## 10. Limitations and Common Misreading Cases

### 10.1. Diffs Too Large or Not Displayed

Bitbucket Cloud enforces limits when rendering diffs in a PR; current Atlassian documentation lists illustrative thresholds such as:

- A single file diff up to **2,000 changed lines** or around **100 KB of raw diff data**.
- Total diff up to **8,000 changed lines**.
- Up to **200 files** in a single diff.

When limits are reached, the UI may switch to **loading files individually**, hide parts, or omit content. You can use **Files changed → Settings → Load files → Individually** in the active UI, or inspect the diff using a full Git clone. These are **display limits**, not an indication that Git lost commits or files.

### 10.2. Binary, LFS, and Generated Files

- Images or binary files usually have no useful text line diff. Verify size, name, hash, or follow the corresponding artifact review process.
- With Git LFS, the Git tree holds a **pointer file**; ensure actual LFS objects are fetched when inspecting real content.
- Auto-generated or vendored code can make diffs very long. Split PRs by purpose, use display filters/exclusions if permitted by administrators, and do not skip relevant security reviews.
- A file with only a **file mode** change (e.g., from `100644` to `100755`) can appear in a diff even when line contents are unchanged. Run `git show SHA` to inspect metadata changes.

### 10.3. Renames and File History

Git does not store a "rename" as an independent object in a commit; viewers typically **infer** renames from content and path similarity. When a diff does not show a rename or file history appears broken:

~~~bash
git log --follow --oneline -- path/to/new-name.ts
git diff --find-renames OLD_COMMIT NEW_COMMIT -- path/to/
~~~

`--follow` tracks renames of **a single file** in history, but is not guaranteed to detect every rename when content changes heavily. **Bitbucket Cloud** has documented limitations on file history across renames; use the Git CLI for fuller history inspection when needed.

### 10.4. Whitespace, Encoding, and Line Endings

A diff can make every line appear changed when a file switches between CRLF and LF, alters indentation, or changes encoding. Inspect with:

~~~bash
# Ignore whitespace changes when analyzing root cause
git diff -w origin/main origin/feature/coupon -- src/coupon.ts

# View word-level changes, useful for docs/text
git diff --word-diff=plain origin/main origin/feature/coupon -- README.md

# Warn on whitespace errors in the diff
git diff --check origin/main origin/feature/coupon
~~~

`-w` is only a **viewing option**; it does not alter file contents or bypass logic errors. When code is whitespace-sensitive (e.g., YAML, Python), do not treat a whitespace-hidden diff as proof that two versions are equivalent.

### 10.5. Squashed PRs and Unexpected Comparison Results

A squash merge can create **a single new commit** on the destination branch rather than preserving the SHAs of source commits. When comparing by ancestry, some commits on the feature branch may still appear "not yet in main" even though corresponding changes are already in `main`'s content. To verify:

1. Compare **actual snapshots**: `git diff main feature`.
2. Compare the feature's **topic diff**: `git diff main...feature`.
3. Inspect the commit graph and squash/merge history in the PR.
4. Run tests rather than concluding solely from SHAs or ahead/behind commit counts.

## 11. Team Workflow Before Merging and Releasing

| Stage | Comparison to Perform | Expected Outcome |
| --- | --- | --- |
| Starting a feature | Compare source with `main`, verify branch-off point | Establish baseline |
| Before opening a PR | `git diff main...feature`, `git log main..feature` | Only in-scope files/commits included |
| Reviewing a PR | Files changed + Commits + comments/tasks | Changes explained, reviewers understand impact |
| Before merging | Current diff, branch status, Pipelines/CI, merge checks | No missed conflicts or failing tests |
| Before releasing | Compare previous release tag and target tag/revision | Identify code being released and sensitive changes |
| Investigating a bug | Compare good and failing commits/tags, file history | Narrow down commits or changes to inspect |

**Security review:** Diffs may expose secrets that were once committed and later removed. Do not share patches from private repositories with unauthorized public tools; if credentials are discovered in a commit, follow secret revocation/rotation procedures. Git history may still retain content even if lines were deleted in a newer commit.

## 12. Step-by-Step Practice: Inspecting a checkout-api PR

**Scenario:** A development team has `main` and `feature/coupon`. The first commit on feature creates `src/coupon.ts`, the second commit adds tests, while `main` receives a commit updating CI configuration. The team wants to review before merging into `main`.

### Step A — Inspect in Bitbucket Cloud

1. Open the `checkout-api` repository in an authorized workspace with read access.
2. Select **Branches → feature/coupon → Compare**, and select **main**.
3. Note the number of feature-specific commits, changed files, change types, and diff scope.
4. Open individual commits to distinguish the commit introducing coupon logic from the commit adding tests.
5. Open PR `feature/coupon → main`. In **Files changed**, inspect code, tests, and affected files; in **Commits**, check the history.
6. Verify Pipelines build status and merge checks; do not merge if required checks fail per policy.

### Step B — Verify with Git

~~~bash
git fetch origin

# View history of both branches
git log --oneline --graph --decorate origin/main origin/feature/coupon

# Find common ancestor
git merge-base origin/main origin/feature/coupon

# Commits exclusive to feature
git log --oneline origin/main..origin/feature/coupon

# Files modified by feature since branching off
git diff --name-status origin/main...origin/feature/coupon

# Specific content of coupon file on feature vs. merge base
git diff origin/main...origin/feature/coupon -- src/coupon.ts

# Direct comparison of the two branch tips
git diff --stat origin/main origin/feature/coupon
~~~

### Step C — Record Review Findings

Short review report template:

~~~text
Repository: checkout-api
Source: feature/coupon
Destination: main
Merge base: <actual SHA>
Feature-only commits: <SHA list>
Changed files: <list and status>
Risks: coupon validation, currency rounding, CI configuration
Testing: unit tests + integration tests / Pipelines status
Review conclusion: approve / request changes / insufficient information
~~~

Reviewers should approve only when they understand the diff, business impact, and test status. **SHAs, line counts, or the Compare button do not replace code quality assessment.**

## 13. Applied Exercise

Given the history:

~~~text
P --- Q --- R --- S     (main)
       \
        T --- U         (feature/invoice)
~~~

Commit `R` edits CI config; `S` edits README; `T` modifies `src/invoice.ts`; `U` adds `tests/invoice.test.ts`.

**Tasks:**

1. Identify the merge base of the two branches.
2. With `git diff main feature/invoice`, can changes from `R` and `S` contribute to differences between the two snapshots?
3. What changes does `git diff main...feature/invoice` show?
4. Which commits does `git log main..feature/invoice` list?
5. Which commits does `git log main...feature/invoice` list?
6. Which command views the content of `src/invoice.ts` at commit `T`?
7. If a PR shows "no changes" while the log shows exclusive commits, state two possibilities to check.

**Suggested Answers:**

1. **Q**.
2. **Yes.** Tip-to-tip diff compares snapshot S with U; changes present only on `main` create differences between the two branch tips.
3. Compares snapshot **Q with U**, focusing on feature content since the common ancestor.
4. **T, U**.
5. **R, S, T, U** (symmetric difference).
6. `git show T:src/invoice.ts` if the path exists at T.
7. The commits made changes and later reverted them, or were already integrated under a different commit SHA (cherry-pick/squash); additionally, check the UI's **filter/revision** settings.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | Troubleshooting Direction |
| --- | --- | --- |
| Feature branch not visible in Bitbucket | Branch not pushed, wrong repository/fork selected, or insufficient permissions | `git branch -a`, `git remote -v`; verify correct remote |
| `unknown revision` when using `origin/feature` | Haven't fetched, wrong branch name, or remote ref does not exist | `git fetch origin` and check `git branch -r` |
| Diff differs from PR | Comparing **two branch tips** instead of merge-base diff, flipped A/B direction, or different PR filter | Use `git diff main...feature` and verify source/destination |
| Empty diff but non-empty commit list | Patch was reverted, squashed/cherry-picked, or branch tips have identical content | Inspect `git log --graph` and `git diff A B` |
| File missing older history | File was renamed or viewing an inappropriate branch/revision | `git log --follow -- path` and check old path |
| Diff too large, content hidden | Cloud display limits or binary/LFS file | Load files individually, compare with Git CLI, consider splitting PR |
| File shown as changed with no line differences | File mode change or hidden whitespace | `git show SHA`, `git diff --summary`, check whitespace options |
| `fatal: bad revision` when comparing with `COMMIT^` | Commit has no parent or wrong SHA | Inspect commit with `git show`, avoid referencing parent of a root commit |
| Diff missing for renamed file | File path differed at old revision or rename detection did not match | Use old path at the right revision, `--find-renames`, `git log --follow` |
| Reviewer cannot approve/merge | Missing permissions, merge checks, or failing CI | Check PR permissions, reviewers, branch permissions, and build status |

## 15. Key Takeaways and References

- **Commit diff** answers "what did this commit change"; **snapshot diff** answers "how do two code states differ"; **three-dot diff** answers "what did source change since the common ancestor."
- For `git diff`, **`A..B`** compares two snapshots, while **`A...B`** compares **merge base → B**.
- For `git log`, **`A..B`** means commits only on B's side; **`A...B`** means commits exclusive to either side.
- Bitbucket Cloud provides **Branches → Compare**, **Commits**, **Source**, and PR **Files changed/Commits**; Data Center provides a **Compare** page with branch/tag/commit selectors.
- When UI limits or renames make file history hard to follow, use the Git CLI to verify; never alter Git history just to view a diff.
- Diffs are one part of review. Permissions, reviewers, build status, branch restrictions, and merge checks must still be enforced before merging.

Official sources for reference during practice:

1. [Atlassian Bitbucket Cloud — Create a pull request](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/) — guide for **Branches → Compare**, Diff/Commits, and comparison direction.
2. [Atlassian Bitbucket Cloud — Add, edit, and commit to source files](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/) — browsing **Source**, file Diff/History, and committing.
3. [Atlassian Bitbucket Cloud — Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — **Files changed**, diff filters, and code review comments.
4. [Atlassian Bitbucket Cloud — Limits for viewing content and diffs](https://support.atlassian.com/bitbucket-cloud/docs/limits-for-viewing-content-and-diffs/) — diff/PR display limits.
5. [Atlassian Bitbucket Cloud — File history after migration or renames](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-commits-full-history-does-not-appear-after-migration-to-cloud/) — why file history may be incomplete across renames.
6. [Atlassian Bitbucket Cloud — Why PR diff shows files already merged](https://support.atlassian.com/bitbucket-cloud/kb/why-pull-request-diff-shows-files-that-were-already-merged-in-destination-branch/) — topic diffs and squash merges.
7. [Atlassian Bitbucket Data Center — Compare branches, tags, and commits](https://confluence.atlassian.com/bitbucketserver104/compare-branches-tags-and-commits-1822591296.html) — Source/Destination, two-dot, and three-dot diffs.
8. [Git — git-diff](https://git-scm.com/docs/git-diff), [git-log](https://git-scm.com/docs/git-log), [git-show](https://git-scm.com/docs/git-show), [git-merge-base](https://git-scm.com/docs/git-merge-base) — Git command semantics.

*Note:* UI and limits may vary across Bitbucket Cloud/Data Center versions, service plans, and repository settings. Content was compiled based on Atlassian/Git documentation consulted in **December 2026**; when applying in practice, confirm menu names and behavior on your live system.
