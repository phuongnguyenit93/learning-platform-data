# Updating a Pull Request with New Commits and Changing the Destination Branch in Bitbucket Cloud

> **Chapter:** Pull request  
> **Module:** `COLLABORATION_BITBUCKET` — learning team development collaboration on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** Managing an **open pull request (PR)** on **Bitbucket Cloud** when adding commits, addressing reviewer feedback, or changing the **destination branch**. Workspace, repository, branch, and PR number examples are hypothetical data.

A developer opens a PR from `feature/payment-timeout` into `develop`. A reviewer requests additional tests and edge-case timeout handling. After adding commits, the developer needs to update **that exact PR** so reviewers see the new edits rather than creating another PR for the same branch. Later, the team lead decides the feature must go into `release/2.1` instead of `develop`. **Changing the destination branch** alters the code comparison scope, mergeability, and approval rules; it cannot be treated as merely changing a display label.

This lesson walks through two distinct yet frequently paired workflows: **(A) pushing new commits to the source branch** and **(B) changing the PR's destination branch**. Both must be re-verified via diff, commits, CI, and merge checks before merging.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain PR structure consisting of **source repository/branch** and **destination repository/branch**, understanding what changes on source updates vs. retargeting.
2. Add commits to an already-open PR using Git without creating a duplicate PR or pushing mistakenly to the destination branch.
3. Use the **Overview, Diff, Commits, and Activity** tabs to verify new content and address review feedback.
4. Change the destination branch directly in the Bitbucket Cloud UI for an open PR while checking permissions and operational limits.
5. Compare diffs/commits before and after retargeting; spot cases where the diff "bloats" due to differing base branches.
6. Handle behind source branches, conflicts, rebases, and force-pushes without losing teammates' work.
7. Evaluate impacts on reviewers, approvals, tasks, build statuses, merge checks, Pipelines, and branch restrictions.
8. Apply checklists and hands-on exercises to update PRs safely within a team collaboration workflow.

**Prerequisites:** A Bitbucket Cloud account with repository read access; **Write** access on the source branch or fork to push new commits; PR update permissions per resource settings. Actions on protected branches may be restricted even with Write access.

## 2. Distinguishing Source Updates from Destination Changes

A pull request proposes bringing changes from a **source branch** to a **destination branch**:

```text
Workspace: commerce-team
Repository: payment-api

develop               A ── B ── C ── D             (initial destination branch)
                           \
feature/payment-timeout     X ── Y                  (source branch)
                                  │
                                  └── PR #42: feature/payment-timeout → develop

Reviewer requests adding tests:
feature/payment-timeout     X ── Y ── Z              (push Z → PR #42 updates)

Later retargeted:
release/2.1           A ── B ── R                  (new destination branch)
                           \
feature/payment-timeout     X ── Y ── Z              (source does not change automatically)

PR #42: feature/payment-timeout → release/2.1
```

| Action | What Actually Changes | What Does Not Automatically Change |
| --- | --- | --- |
| **Push new commits** to source | Source branch tip (SHA), commit list, diff, corresponding tests | PR identifier and destination branch |
| **Change destination branch** | Target branch PR proposes merging into, comparison/diff base, merge rules of new target | Commits on source branch; Git URL of source |
| **Sync source with destination** | Source integrates new destination commits, often adding a merge commit | PR's destination branch remains unchanged |
| **Edit title/description/reviewers** | Discussion metadata, participants | Git history of source/destination |
| **Merge PR** | Destination branch receives changes per allowed merge strategy | Not an operation for adding commits to an open PR |

**Key point:** A PR tracks the **source branch reference**, not a static snapshot of commits frozen at PR creation time. Thus, a new `git push` to the right source branch updates the open PR. Changing the target updates the **PR object**, not a Git branch-renaming command.

### 2.1. Terms Often Confused

- **Update PR:** may refer to adding commits, editing description/reviewers, or syncing branches; clarify the exact goal.
- **Retarget PR / change destination:** pick a **new destination** branch, e.g., `develop` → `release/2.1`.
- **Source branch:** branch holding proposed changes; may reside in the same repo or a fork repository.
- **Default branch:** repository's primary branch such as `main`; changing default branch in **Repository settings** does not retarget PR #42.
- **Merge base:** common ancestor of two branches; used to understand diff scope, especially after retargeting.

## 3. Preparing Before Editing an Open PR

Before making edits, open the repository → **Pull requests** → select the **Open PR**, and record:

| Detail | Example | Reason to Verify |
| --- | --- | --- |
| PR ID and URL | `#42`, `.../pull-requests/42` | Avoid updating the wrong PR |
| Source repository | `commerce-team/payment-api` | Know where to push |
| Source branch | `feature/payment-timeout` | Push to the exact ref |
| Source HEAD SHA | `SHA_SOURCE_BEFORE` | Cross-check new commits |
| Destination repository | `commerce-team/payment-api` | Confirm target scope |
| Destination branch | `develop` | Confirm current rules |
| Destination HEAD SHA | `SHA_DEST_BEFORE` | Cross-check changes from other teams |
| Review state | 1 approval, 2 open tasks | Know impact of new commits |
| Builds / checks | Green build on old commit | Must check on new commit |
| Repo/branch restrictions | Direct push to `develop` blocked | Preserve PR workflow |

**Before editing**, re-check the PR's **Diff** and **Commits**. If the PR is already **Merged** or **Declined**, operations like retargeting an Open PR no longer apply; for new change requests, create a new branch/PR per policy. Never edit or force-push already-merged history trying to turn an old PR into a new one.

### 3.1. Required Permissions

- **Pushing new commits:** write access on the **source repository/branch**; branch restrictions may block direct pushes.
- **Changing destination:** PR update permission and read/view permission on the destination branch per Bitbucket policy. If the selector is missing or errors appear, check PR state, permissions, and repository settings.
- **Merging to destination:** requires appropriate Write/Admin rights on the destination repository, branch restrictions, and merge checks. Permission to open or edit a PR **does not grant merge rights**.

If the source resides on a fork, `origin` locally usually points to the **fork**, while the parent is another remote (`upstream`). Never push commits directly to the parent just to update a fork-to-parent PR.

### 3.2. Clean Working Tree, Verify Remotes

In the local clone holding the source branch:

```bash
# Inspect state before switching branches or creating commits.
git status
git branch -vv
git remote -v
git branch --show-current
```

If uncommitted edits exist, commit valid changes or stash them per team workflow. Never use `git reset --hard` to clean the working tree as it can destroy unsaved work.

The following examples assume `origin` points to `commerce-team/payment-api` (or an authorized fork), branch `feature/payment-timeout` exists, and permissions have been verified.

## 4. Method A — Adding New Commits to an Existing Pull Request

### 4.1. Creating a Commit Addressing Code Review Feedback

The developer receives feedback: "Need to add tests for zero timeout." After modifying code and tests locally:

```bash
# Step 1: Fetch latest refs.
git fetch origin

# Step 2: Switch to the EXACT source branch of the PR.
git switch feature/payment-timeout

# Step 3: Verify current branch and uncommitted edits.
git status
git branch --show-current
git diff --stat
git diff --check
```

After editing the actual repository files (paths below are illustrative):

```bash
# Step 4: Stage verified files.
git add src/payment/timeout.ts tests/payment/timeout.spec.ts

# Step 5: Inspect changes staged for commit.
git diff --cached --stat
git diff --cached --check

# Step 6: Create a new commit on the same source branch.
git commit -m "test: cover zero-timeout payment requests"

# Step 7: Inspect the newly created commit.
git log -1 --oneline
git status
```

**Explanation:** Git creates the commit on the **current branch**. If you are on `develop`, you commit to the wrong branch; if in the wrong repo/remote, you may push code to the wrong place. Always check `git branch --show-current` and `git remote -v` before pushing.

Paths `src/payment/timeout.ts` and `tests/payment/timeout.spec.ts` are illustrative; use the actual modified files in your practice repository. Run build, unit tests, lint, and secret checks before pushing.

### 4.2. Pushing Commits to the Right Source Branch

```bash
# Confirm remote origin matches the PR's source repo URL.
git remote get-url origin

# Push ONLY the selected source branch, never destination.
git push origin feature/payment-timeout

# Verify remote ref after pushing.
git fetch origin
git log -1 --oneline origin/feature/payment-timeout
```

If the branch does not yet have upstream tracking configured:

```bash
git push -u origin feature/payment-timeout
```

**Expected outcome:** Bitbucket updates PR **#42** because the PR's source branch now has a new HEAD. Reopen the same PR URL, check **Commits** to see the newly added commit, and check **Diff** to confirm the comparison. You do not need to click "Create pull request" again.

### 4.3. Monitoring Updates in the UI

On **Pull requests → PR #42**:

1. **Overview / Activity:** view reviewer feedback, open tasks, and push activity.
2. **Commits:** locate the newly pushed commit SHA/message; confirm the commit belongs to the right source.
3. **Diff:** inspect newly added/edited/deleted lines and the overall proposed PR merge scope.
4. **Builds/Checks:** track builds tied to the **latest HEAD**, not just green builds from earlier commits.
5. **Reviewers:** notify reviewers about fixes addressing feedback, and resolve tasks only once genuinely complete.

According to Atlassian guidance, when a new commit modifies a file a reviewer had marked **Viewed**, Bitbucket may reset that file's Viewed status so the reviewer knows to re-read it. A single push containing multiple commits may appear as **one activity entry** in some UI panels; always use the **Commits** tab to verify all commits rather than counting notifications instead of Git history.

### 4.4. Why You Should Not Open a Second PR for the Same Source

If an Open PR already exists for the same source/destination, opening a second PR fragments review discussions, duplicates checks, and complicates decision traceability. The proper approach is to **push more commits to the existing PR's source branch**. Open a new PR only when splitting scope, targeting a different repository, or when the team explicitly closes the prior PR and reopens work per policy.

## 5. Method B — Changing the Destination Branch of a PR in Bitbucket Cloud

Suppose PR #42 initially targeted `develop`, but product plans require merging the fix into `release/2.1`. You need to **retarget** the PR—not rename the source branch, and definitely not `git push` into `release/2.1`.

### 5.1. Steps in the Current UI

1. Open **Pull requests → PR #42** and confirm the PR is still **Open**.
2. In the header/branch info bar at the top of the PR, locate the current **destination branch** label (`develop`), typically displayed alongside the source branch.
3. **Click directly on the destination branch name** to open the list of selectable branches.
4. Select `release/2.1` within the **same destination repository**.
5. Review the confirmation prompt for the new destination and confirm the change.
6. Wait for the PR to refresh and re-read the destination label at the top. Inspect **Diff, Commits, reviewers, and merge checks** against the new branch.

Atlassian moved the retarget action onto the **destination label at the top of the PR** rather than requiring a separate **Edit PR** page. Therefore, if you do not see `... → Edit` in Cloud UI, click the destination branch name directly. Button labels may change with UI updates.

**Important limitation:** This action changes the **destination branch** of a PR within the destination repository; it is **not a tool to switch to a completely different destination repository**. If you need to target another repository or the fork relationship no longer applies, evaluate creating a new PR with the right source/destination.

### 5.2. What Changes After Retargeting?

| Component | Before: `develop` | After: `release/2.1` |
| --- | --- | --- |
| PR ID and URL | `#42` | Remains `#42` once retarget succeeds |
| Source branch | `feature/payment-timeout` | Unchanged |
| Source commit SHA | `S` | Unchanged unless commits were pushed/rewritten |
| Destination | `develop` | `release/2.1` |
| Merge base | Common ancestor with `develop` | May be a different ancestor with `release/2.1` |
| Comparison Diff / Commits | Compared against `develop` | **Recalculated** against new target |
| Merge conflicts | Evaluated against `develop` | Evaluated against `release/2.1` |
| Build/merge checks | Rules under old target context | Must re-verify under new target context |
| Reviewers / approvals | Prior review state | **Must be re-checked**; never assume prior approvals remain sufficient |

**Retargeting does not automatically merge `release/2.1` into the source branch**, nor does it alter files or commits on the source. Only the comparison baseline and merge destination change.

### 5.3. Changing Destination Branch Is Not Changing Default Branch

Do not go into **Repository settings → Main branch** by mistake. That changes the **default branch of the entire repository**, affecting other workflows; it does not retarget PR #42 individually.

### 5.4. When to Keep the PR vs. Open a New PR?

**Keep and retarget the PR** when:

- Only changing the destination branch within the same repository.
- Source commits genuinely belong in the new destination.
- Existing review and discussion history remains relevant and reviewers can re-inspect.
- No governance rule requires opening a separate PR.

**Consider opening a new PR** when:

- Targeting a **different destination repository**.
- The source branch carries extra commits from `develop` unsuitable for a release branch.
- You need to cherry-pick a subset of commits onto a tighter branch.
- The prior PR is already merged/declined or governance requires separating changes.
- Retargeting makes the diff unsafe to review; branch restructuring and fresh team approval are needed.

If creating a new PR, link back to the old PR, explain why the target shifted, and handle the old PR via **Decline** or appropriate status per workflow. Never quietly leave both PRs open for the same change waiting to merge independently.

## 6. Understanding Diff and Commit Lists After Changing Destination

### 6.1. Inspecting with Git Before Retargeting

Assume `origin` is the same repository holding `develop`, `release/2.1`, and source. Before making changes:

```bash
git fetch origin

# Refs currently known locally.
git branch -r

# Source commits missing from develop.
git log --oneline origin/develop..origin/feature/payment-timeout

# Compare source changes since merge-base with develop.
git diff --stat origin/develop...origin/feature/payment-timeout
git diff --name-status origin/develop...origin/feature/payment-timeout
```

`git diff A...B` means Git compares the **merge base of A/B** against B; this shows source-branch changes rather than `git diff A B`, which compares branch tips directly. In many scenarios this explains what Bitbucket renders. UI rendering and complex history edge cases can differ, so cross-check on the live PR.

### 6.2. Predicting the Diff Against the New Target

Before confirming retarget, compare against `release/2.1`:

```bash
git fetch origin

git merge-base origin/release/2.1 origin/feature/payment-timeout

git log --oneline origin/release/2.1..origin/feature/payment-timeout

git diff --stat origin/release/2.1...origin/feature/payment-timeout
git diff --name-status origin/release/2.1...origin/feature/payment-timeout
```

If the PR should only edit 2 files yet retargeting reveals 37 files or unrelated `develop` commits, **stop and investigate**. The release branch may have branched off an older commit while the feature branch sits atop unreleased work.

```text
main/develop:  A ── B ── C ── D ── E
                        \
feature:                X ── Y ── Z
              \
release/2.1:   R1 ── R2

Comparing against develop vs. release yields different merge-bases and commit sets.
Retargeting only changes target; it does not strip out-of-scope release commits.
```

The diagram is illustrative; run SHA and Git commands on the real repository to confirm exact branch relationships.

### 6.3. When the Diff Shows Changes Already on the Destination

Occasionally—especially after a previous **squash merge**—Bitbucket Cloud may show files that were already merged due to how **merge base** and topic diffs are computed. Do not automatically assume commits were duplicated or Bitbucket recorded corrupt data.

Check:

- Whether the source branch is based on an **appropriate base commit** for the new destination.
- Whether the new destination already received equivalent changes via a squash commit with a different SHA.
- What `git merge-base` and `git diff <base>...<source>` show.
- Whether reviewers can clearly distinguish **new changes to merge** from changes already present on the destination.

If the diff is too noisy or there is no solid basis to guarantee the release only receives intended edits, choose **branching anew and controlled cherry-picking** rather than clicking merge solely because the PR says "No conflicts."

## 7. Handling a Behind Source Branch or Merge Conflicts

When the destination gains new commits, the source branch can fall behind. This is a **Git history integration** issue, distinct from retargeting the destination.

### 7.1. Syncing in the PR UI

Per Bitbucket Cloud documentation, from the PR's source/Commits tab you can choose **Sync now → Sync** when available to pull new destination commits into the source branch.

Before clicking, confirm:

- Destination is already set to the intended branch if you just retargeted.
- You have write permission on the source branch; branch restrictions may block Sync.
- No local uncommitted/unpushed work needs to be reconciled first.
- You have time to inspect the new merge commit and CI build after syncing.

**Sync now does not change the destination branch.** If you retargeted from `develop` to `release/2.1` and then clicked Sync, the goal is bringing **release/2.1** updates into source—not reverting the PR back to `develop`.

### 7.2. Syncing with Local Git (Preferred When Conflicts Exist)

Example where PR source `feature/payment-timeout` targets `release/2.1` in the same repo:

```bash
git status
git fetch origin

# Checkout source branch.
git switch feature/payment-timeout

# Confirm right branch and clean working tree.
git status
git log --oneline -5

# Merge current destination branch into source branch.
git merge origin/release/2.1

# If successful: run project tests, then push source.
git push origin feature/payment-timeout
```

Merging preserves existing source commit SHAs and may add a merge commit. For shared branches or branches already under review, this is generally less disruptive than rebasing.

### 7.3. If Merge Conflicts Occur

Example:

```text
Auto-merging src/payment/timeout.ts
CONFLICT (content): Merge conflict in src/payment/timeout.ts
Automatic merge failed; fix conflicts and then commit the result.
```

Next steps:

```bash
git status

# Open conflicted files, pick right logic, remove conflict markers.
# After editing and testing:
git add src/payment/timeout.ts

# Complete merge once no conflicts remain.
git commit

# Re-run tests, then push.
git push origin feature/payment-timeout
```

Never blindly pick "ours" or "theirs"; verify business requirements of both the release branch and the feature source. If unable to resolve, **abort the in-progress merge** with:

```bash
git merge --abort
```

Only perform merges on a clean working tree to protect uncommitted edits.

### 7.4. Rebasing and the Risk of Rewriting History

`git rebase origin/release/2.1` replays source commits onto the new target, generating brand-new SHAs for replayed commits. This is not the default choice once reviewers are already reviewing the PR.

| Option | Benefit | Risk |
| --- | --- | --- |
| **Merge destination into source** | Preserves old commits; safe for shared source branches | Adds merge commit; still requires conflict resolution |
| **Rebase source onto destination** | Cleaner linear history | Alters SHAs; requires coordination if already pushed, may disrupt review |
| **Cherry-pick specific commits onto fresh branch from destination** | Very tight control over release changes | New commits get new SHAs; typically requires a new PR |
| **Force-push source** | Updates remote with rewritten history | Can overwrite remote commits and break others' reviews |

If team policy allows rebasing pushed personal branches, understand the impact and **coordinate with reviewers** before using `--force-with-lease`. Never use `git push --force` on shared or protected branches just to push a PR update quickly.

## 8. When Retargeting Brings Unrelated Commits: Split Safely

Scenario: source `feature/payment-timeout` branched from `develop` already holds several other features, yet the team only wants **one small bugfix** in `release/2.1`. Retargeting directly drags in unwanted commits.

The clean solution is creating a **new branch from the release target** and cherry-picking only the needed commit:

```bash
# Step 1: Fetch latest refs from server.
git fetch origin

# Step 2: Create a new branch directly from the release branch.
git switch -c hotfix/payment-timeout-release origin/release/2.1

# Step 3: Apply the verified bugfix commit to the new branch.
# Replace <FIX_SHA> with actual commit SHA; cherry-pick only required commits.
git cherry-pick <FIX_SHA>

# Step 4: Run release tests and inspect diff against release branch.
git diff --stat origin/release/2.1...HEAD
git log --oneline origin/release/2.1..HEAD

# Step 5: Push new branch to open a dedicated PR.
git push -u origin hotfix/payment-timeout-release
```

If cherry-pick hits a conflict, edit the file, stage it, and run `git cherry-pick --continue`; or cancel via `git cherry-pick --abort` to try another approach.

### 8.1. Why Open a New PR in This Case?

- The old PR's source branch is `feature/payment-timeout`, whereas the desired source branch is now `hotfix/payment-timeout-release`.
- The new PR presents a clean diff containing only changes approved for the release.
- The old PR can continue targeting `develop` for broader edits, or be Declined with an explanation if no longer needed.
- CI and reviewers evaluate changes against the exact target branch and release policy.

**Do not cherry-pick the entire `develop` history into a release.** Pick only verified commits; if a commit depends on code missing from the release, analyze and adapt separately rather than loosening merge checks to force past build errors.

## 9. Impact on Reviewers, Approvals, Tasks, and Comments

A PR records **collaborative decisions**, not merely a static diff.

### 9.1. When Pushing New Commits

Depending on repository/project merge check settings:

- Files marked **Viewed** by reviewers that change again may be reset to unviewed so reviewers re-check them.
- **Approvals** may reset whenever the source branch changes if that policy is enabled (varies by plan/feature).
- Some configurations preserve approvals if the actual diff does not change, per policy.
- **Changes requested** status may reset depending on settings when the source branch updates.
- Open **Tasks** are never automatically resolved merely because you pushed a commit.
- Comments attached to old code lines may lose context as the diff shifts; review Activity and explain changes to reviewers.

**Never assume** "an old approval is still good enough" after pushing new commits. Before merging, inspect current approvals, comments, and tasks under the target repo's policies.

### 9.2. When Changing the Destination Branch

Retargeting can alter the effective diff into a completely different change even without new commits. A reviewer who approved a PR targeting `develop` might not accept the same risk for `release/2.1`.

Safe workflow:

1. Document why the target changed in the **Description** or an Activity comment.
2. Re-inspect the entire Diff/Commits against the new destination.
3. Verify reviewers are appropriate for the release; add release owners if needed.
4. Request **re-review** on affected changes even if the UI still shows prior approvals.
5. Resolve open tasks without deleting discussion history.
6. Merge only once all merge checks for the new target pass.

### 9.3. Focus on Evidence, Not Surface Icons

| Signal on PR | What You Can Conclude | What You Cannot Conclude Yet |
| --- | --- | --- |
| New commit visible in Commits | Source branch tracked by PR updated | Unit tests/build for new commit definitely passed |
| Reviewer viewed some files | Reviewer read an earlier revision of those files | They read the new diff after latest push |
| Approval present | Someone approved at some point | Approval still applies to the new destination |
| No merge conflicts | Git can automatically merge trees | Business logic is sound or deployment is safe |
| Green build prior to retarget | An earlier build succeeded | Build ran against the new destination |
| Merge button clickable | UI permits merge action/permission | Business risks and release conditions are satisfied |

## 10. Checking Pipelines, Merge Checks, and Branch Restrictions

### 10.1. Pipelines After Adding Commits

Bitbucket Pipelines can trigger by **branch**, **default**, and `pull-requests` configurations. After adding commits to source, check the build **tied to the new HEAD commit**.

Illustrative `bitbucket-pipelines.yml` example:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test the proposed change
          script:
            - npm ci
            - npm test
```

This is only an example for a Node.js project. For PR pipelines, Bitbucket Cloud merges the destination branch into source during test execution; if it cannot merge cleanly, the pipeline may halt. **PRs from forks do not automatically trigger pull-request pipelines** per Atlassian docs, so maintain a separate CI plan for forks rather than mistaking an absent pipeline for passing checks.

When **retargeting** to `release/2.1`, do not assume a green PR build prior to retargeting proves safety. Verify pipelines/tests against the **current target**; rerun via a team-approved method if needed.

### 10.2. Context-Dependent Merge Checks

Depending on service plan and repository/project configuration, checks may include:

- Minimum number of **approvals**.
- **Zero unresolved tasks**.
- **Zero open Changes requested** statuses.
- Minimum **successful builds** on the **last commit** with zero failed builds.
- Limit on how many commits the source branch is **behind** destination.
- Approval reset rules when source changes.
- Premium: block merge when merge checks remain unmet, or custom configured checks.

After retargeting, verify permissions and policies **on the new destination**, as `release/*` often enforces stricter branch restrictions than `develop`.

### 10.3. Never Bypass Policies Just to Retarget

If `Sync now` fails to sync, the cause may be branch restrictions blocking writes to the source branch. Instead:

1. Verify destination/source and which branch is restricted.
2. Sync via local Git on a branch you **are permitted** to push to.
3. If an exception is genuinely required, request approval via governance workflow.
4. Never disable branch restrictions/merge checks or grant broad Admin access just to get past an error.

## 11. Automating via REST API (When Genuinely Needed)

For approved workflows handling many PRs, the Bitbucket Cloud REST API supports **Update a pull request**, including updating branches of an **Open PR**.

Endpoint per Bitbucket Cloud documentation:

```http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
Content-Type: application/json
```

**Illustrative JSON** example retargeting destination to `release/2.1`:

```json
{
  "destination": {
    "branch": {
      "name": "release/2.1"
    }
  }
}
```

Current REST documentation notes updating PRs requires appropriate scopes, e.g., `read:pullrequest:bitbucket` and `write:pullrequest:bitbucket` when using scoped API tokens. Only authorized accounts/apps may perform this.

**Operational notes:**

- This is **not** required in basic labs; never call live APIs from unauthorized environments.
- Never place API tokens in URLs, source code, logs, screenshots, or tickets; use organization-approved credential storage.
- For update requests, adhere to the current official request body contract; avoid accidentally clearing title, description, reviewers, or overwriting branches if the API version requires specific fields.
- Inspect the response and **GET the PR again** to verify the destination actually changed; handle permission/validation errors instead of retrying blindly.
- This endpoint belongs to **Bitbucket Cloud 2.0**; do not confuse it with `/rest/api/latest` used by Bitbucket Data Center.

For a single PR, using the UI destination branch selector is simpler and more transparent to reviewers.

## 12. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check | Safe Fix |
| --- | --- | --- | --- |
| Push succeeds, yet PR lacks new commit | Pushed to wrong branch/repo or PR tracks a fork | PR source repo/branch, `git remote -v`, SHA | Push to right source or open new PR per process |
| Committed locally, Bitbucket unchanged | Commit exists locally only, not pushed | `git status`, `git log -1`, `git ls-remote` | Push to right remote/source branch |
| `non-fast-forward` on push | Remote has unpulled commits or rebase changed SHAs | `git fetch`, log/graph on both sides | Integrate changes; never force-push recklessly |
| `permission denied` / `pre-receive hook declined` | Missing Write or branch restriction | User/group permissions, branch restrictions | Request right access, use PR per policy |
| Cannot find **Edit PR** menu | Cloud UI now edits directly on PR header | Click **destination branch** name at top of PR | Pick new branch and confirm |
| New branch missing from destination dropdown | Branch does not exist, lacking view rights, or wrong repo | Branches in destination repo | Confirm branch and permissions; do not edit default branch |
| Need to switch to another destination repo | Branch retargeting cannot switch repositories | Check owner/repo on PR | Create proper PR in new destination repo |
| After retarget, diff shows many unfamiliar files | Different merge-base; feature based on develop missing from release | `merge-base`, three-dot diff | Consider fresh branch from release + cherry-pick |
| PR unmergeable despite previously being mergeable | Conflicts with new destination or different merge checks | Diff, Commits, Checks, branch rules | Resolve conflicts, re-test, re-review |
| `Sync now` fails | No write rights on source or branch restriction | UI error, branch rule | Sync via Git where allowed or ask admin |
| Green build, yet review reset | Rule resets approvals when source changes | Merge checks and Activity | Request re-approval; never skip checks |
| No pipeline runs after fork push | Fork PRs do not trigger pull-request pipelines | Source repo type, Pipelines config | Use approved CI workflow for forks |
| Activity shows one commit despite pushing three | Activity side panel may summarize per push | **Commits** tab, Git log | Verify SHAs in Commits rather than notifications |
| Review comment points to old line | Diff/source changed, comment line shifted | Activity and current Diff | Re-discuss; do not delete comments to hide edits |
| Merged/declined PR cannot retarget | PR status is no longer Open | Check PR status | Create a new PR from appropriate branch |
| PR retargeted, yet source lacks release commits | Retargeting only switches target, does not merge branches | `git log`, ahead/behind | Sync or merge destination into source if needed |

## 13. End-to-End Scenario: Updating PR #42 and Switching From develop to release

The Payment team owns `commerce-team/payment-api`, PR #42:

```text
Title:       Fix timeout retry for payment capture
Source:      commerce-team/payment-api : feature/payment-timeout
Destination: commerce-team/payment-api : develop
Reviewers:   Backend maintainer, QA
Status:      Open
Tests:       Unit tests
```

**New requirements:** (1) add unit tests per reviewer comment; (2) deliver this fix into `release/2.1` instead of `develop`.

### Step 1 — Add New Commits

```bash
git fetch origin
git switch feature/payment-timeout

# Edit code and tests locally, then:
git add src/payment/timeout.ts tests/payment/timeout.spec.ts
git diff --cached --check
git commit -m "test: cover zero-timeout retries"
git push origin feature/payment-timeout
```

Verify PR #42 remains **Open**, **Commits** shows the new commit, CI passes on the new source HEAD, and the corresponding task is handled.

### Step 2 — Evaluate Scope Before Retargeting

```bash
git fetch origin

# Current diff against develop.
git diff --stat origin/develop...origin/feature/payment-timeout

# Projected diff after switching to release.
git diff --stat origin/release/2.1...origin/feature/payment-timeout

# Source commits missing from release.
git log --oneline origin/release/2.1..origin/feature/payment-timeout
```

If the release diff contains only the timeout fix and valid dependencies, proceed to retarget. If unrelated `develop` features appear, switch to a new hotfix branch off release to keep scope clean.

### Step 3 — Change Destination Directly on the PR

1. Open PR #42 and click the `develop` label at the top of the PR.
2. Select `release/2.1` and confirm.
3. Verify the path displays `feature/payment-timeout` → `release/2.1`.
4. Read **Diff, Commits, Checks**; confirm no out-of-scope edits exist.
5. Leave a comment: "Retargeted destination to release/2.1 per bugfix plan; compared diff and ran release checks."

### Step 4 — Handle Branch Updates and Review

If source lags behind release, run `git merge origin/release/2.1` on source after fetching, resolve any conflicts, test, and push again. Invite the release maintainer to review, verify approvals/tasks/build status, and satisfy `release/*` merge rules.

### Step 5 — Conclusion

**Consider the PR update complete only when:**

- New source commit reached PR #42.
- Destination shows `release/2.1`.
- Diff against release matches expected scope.
- Build/CI and reviewers inspected the updated context.
- No unresolved conflicts or failing merge checks remain.
- Never merged without authorization or approvals.

## 14. Practice Exercises

### Exercise A — Adding Commits to a Sandbox PR

1. Create two branches in a sandbox repository: `main` and `feature/readme-update`.
2. Open a PR from feature into `main`, recording PR ID and initial source SHA.
3. Reviewer asks for an extra clarifying line in README.
4. On the **source branch**, edit the file, `git add`, `git commit`, `git push origin feature/readme-update`.
5. Open the **same PR**, confirm the new Commit and updated Diff appear; check Activity and build/review statuses.
6. Explain why **a second PR is unnecessary**.

### Exercise B — Retargeting Destination and Comparing Diffs

1. In sandbox, create branch `release/training` from a suitable commit and ensure you have view access.
2. Record `source`, `destination=main`, changed file count, and merge checks.
3. Run `git fetch origin` and compare three-dot diffs against `main` and `release/training`.
4. Open the PR, **click the destination branch name**, choose `release/training`, and confirm.
5. Record diff/commits/checks post-retarget; discuss why results can differ.
6. Request re-review if scope changed; **merging is not required** to complete the exercise.

### Exercise C — Handling an Inappropriate Base Branch

Suppose `feature/payment-timeout` is based on `develop`, but the PR must go into `release/2.1`. After retargeting, the diff shows 40 files from an unreleased feature.

Propose a plan that preserves history:

- Identify the exact **timeout fix** commits required in the release.
- Create a fresh branch from `origin/release/2.1`.
- Cherry-pick only needed commits and handle dependencies/conflicts.
- Test specifically on the release branch; open a new tightly scoped PR.
- Link and settle the status of the old PR; never force-push to wipe review history.

### Self-Evaluation Questions

1. Why does `git push origin feature/...` update the existing PR without creating a new one?
2. If you commit on `develop` instead of the source branch, will the PR pick up that commit as a proposed change?
3. Does retargeting `develop` → `release/2.1` alter the source HEAD automatically?
4. Why can retargeting cause Diff to show many extra files even though source did not change?
5. What is the difference between **retargeting destination** and **Sync now**?
6. Is an approval granted before pushing a new commit guaranteed to stay valid under repository rules?
7. Why must you re-test after retargeting a PR to a release branch?
8. When `merge --ff-only`/`git push` fails, why should you avoid force-pushing?
9. When should you open a new PR with a cherry-picked branch instead of keeping a retargeted PR?
10. Do PRs from forks automatically trigger Bitbucket Pipelines `pull-requests` runs?
11. Do you need to change a repository's main/default branch to retarget a single PR?
12. How can you verify source commits were pushed to the right repository/branch?

**Pass criteria:** Learners can push new commits to an **open PR**, retarget the destination branch accurately, analyze diffs/merge-bases, avoid destructive history rewrites, and re-verify reviewers, tasks, CI, and merge checks before requesting a merge.

## 15. References

Official **Bitbucket Cloud** and Git sources:

- [Create a pull request for review — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Create a pull request — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Create and push a branch — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Review code in a pull request — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Merge a pull request in Bitbucket Cloud — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Pull request and merge settings — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Suggest or require checks before a merge — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Resolve merge conflicts — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/)
- [Pipeline start conditions — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Bitbucket Cloud REST API: Pull requests — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Why PR diff shows previously merged files — Atlassian](https://support.atlassian.com/bitbucket-cloud/kb/why-pull-request-diff-shows-files-that-were-already-merged-in-destination-branch/)
- [Commits missing from activity side panel — Atlassian](https://support.atlassian.com/bitbucket-cloud/kb/commits-missing-from-the-activity-side-panel-of-the-pull-request-page/)
- [Bitbucket Cloud PR “Unable to sync branch” — Atlassian](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-unable-to-sync-branch/)
- [Change PR destination branch — Atlassian product update](https://www.atlassian.com/blog/bitbucket/bitbucket-cloud-product-updates-august-2022)
- [Git diff — Git documentation](https://git-scm.com/docs/git-diff)
- [Git merge-base — Git documentation](https://git-scm.com/docs/git-merge-base)
- [Git cherry-pick — Git documentation](https://git-scm.com/docs/git-cherry-pick)

**Takeaway:** Adding commits **updates the source**; changing destination switches the **comparison and merge context**. Merge only after inspecting diff, tests, reviews, permissions, and merge checks against the **current destination**. Bitbucket Cloud UI, plans, and conditions may evolve; verify Atlassian documentation at implementation time.
