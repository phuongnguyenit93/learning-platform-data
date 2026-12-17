# Syncing a Fork Before Submitting Changes to the Original Repository in Bitbucket Cloud

> **Chapter:** Branches and Forks  
> **Module:** `COLLABORATION_BITBUCKET` — learning collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security.  
> **Scope:** Bitbucket **Cloud**, Git repositories, and the workflow for updating a **fork** against the original repository (**upstream/parent**) before opening or updating a pull request (PR). Workspace, repository, and branch names in examples are hypothetical.

A developer creates a fork of `payment-api` to build a feature without needing direct write access to the original repository. While the developer works, maintainers continue merging other PRs into `main`. After a few days, the fork falls **behind** the original repository. Submitting a PR without updating can cause conflicts, builds that do not reflect the latest code, or reviewers asking for a re-sync.

**Syncing a fork** means pulling the original repository's new changes into the fork. **Syncing a feature branch** means integrating the destination branch's new changes into the branch used for the PR. These are two related yet **not identical** tasks; this lesson covers executing both in a safe order.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Distinguish **original repository**, **fork**, **local clone**, **feature branch**, and **pull request**.
2. Identify the two Git remotes `origin` (your fork) and `upstream` (original repository), avoiding pushing commits to the wrong destination.
3. Check whether the fork's `main` branch is **ahead**, **behind**, or **diverged** relative to `upstream/main`.
4. Sync a fork via the **Sync** button in the Bitbucket Cloud UI when conditions permit.
5. Sync via Git CLI using `fetch`, `merge --ff-only`, `merge`, or `rebase` with clear selection criteria.
6. Resolve merge conflicts, verify tests/commits, and open a PR with the right source/destination.
7. Recognize the cross-workspace fork restriction effective **01/07/2026**, access permissions, branch restrictions, and Pipelines characteristics for forks.

**Practice prerequisites:** Git installed, Read permission on the original repository, and Write permission on your fork/branches. With Read-only access, you can still perform inspection steps without pushing. Practice in a **sandbox** repository; never force-push to a production repository.

## 2. Five Objects in the Fork Workflow

Example of a team developing a payment system:

```text
Workspace: commerce-team
│
├── Original repository (parent/upstream): payment-api
│   └── main ── A ── B ── C ── D
│
└── Developer's fork: payment-api-mai
    ├── main ── A ── B                (behind by 2 commits: C, D)
    └── feature/receipt ── A ── B ── X ── Y
                                  (feature commits)
```

On the developer's machine, Git calls remote repository addresses **remotes**. We intentionally name them:

- `origin` → fork `commerce-team/payment-api-mai`, where the developer is **allowed to push**.
- `upstream` → original repository `commerce-team/payment-api`, where the developer typically only needs to **fetch/read**.
- `main` → default branch; in real projects this may be `master`, `develop`, or another name.
- `feature/receipt` → branch holding changes to submit via PR.
- The PR has **source** `payment-api-mai:feature/receipt` and **destination** `payment-api:main`.

After updating the fork and integrating `main` into the feature branch, the relationship may look like:

```text
Original repo, upstream/main:   A ── B ── C ── D
                                               │
Fork, origin/main:              A ── B ── C ── D
                                    \           \
Feature branch:                       X ── Y ──── M
                                                 │
                                    Merge commit containing updates from D
```

This is an illustrative model; Git builds the exact graph depending on whether merge or rebase is chosen. Most importantly, the PR must contain **feature changes X/Y** while being tested against the current state of `upstream/main`.

### 2.1. How Does a Fork Differ from a Branch and a Local Clone?

| Concept | Definition | Primary working location |
| --- | --- | --- |
| **Original repository** | Codebase managed by maintainers; receives PRs after review | `upstream` |
| **Fork** | Separate Git repository linked by Bitbucket to the original repository | Developer's `origin` |
| **Local clone** | Copy on your machine; holds local branches and remote configs | Terminal/IDE |
| **Feature branch** | Independent branch in Git holding commits under development | `feature/...` |
| **Pull request** | Request for maintainers to review and merge changes from a branch/fork into a target branch | Bitbucket UI |

A fork is not "a special branch" inside the original repository. You can create multiple branches inside a fork. And syncing the fork's `main` **does not automatically update** every existing feature branch.

### 2.2. Cross-Workspace Fork Rule Starting July 2026

**Current Bitbucket Cloud note:** Effective **01/07/2026**, Atlassian limits **new forks** to the **same workspace** as the original repository. Legacy **cross-workspace fork relationships** were automatically detached from their parent; Atlassian did not migrate those forks into the parent workspace.

Consequences per documentation:

- New forks cannot be created in a workspace different from the original repository using the standard fork relationship.
- For legacy forks already **detached**, cross-workspace PRs created earlier can still be viewed and merged, but **new PRs cannot be opened from a detached fork to the parent** through the fork-to-parent flow.
- Within the same workspace, repositories retaining a parent/fork relationship can continue using child-to-parent PR flows.

Before setting up a new workflow, verify the fork resides in the **right workspace** and remains linked to the parent. If using a legacy fork in another workspace, coordinate with the repository/workspace admin on a new model (such as a same-workspace fork or branch with appropriate permissions). Never assume a Git repository manually created via `git clone` and push will be treated by Bitbucket as a **parent-linked fork**.

Reference: [Fork a repository — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/).

## 3. Prerequisite Checks Before Syncing

### 3.1. Identify Correct URLs and Permissions

Identifiers used throughout this lesson:

| Component | Hypothetical value |
| --- | --- |
| Workspace | `commerce-team` |
| Project | `PAYMENTS` |
| Parent repository | `payment-api` |
| Fork repository | `payment-api-mai` |
| PR destination branch | parent's `main` |
| Branch with changes | fork's `feature/receipt` |
| Parent Git URL | `git@bitbucket.org:commerce-team/payment-api.git` |
| Fork Git URL | `git@bitbucket.org:commerce-team/payment-api-mai.git` |

**The project key `PAYMENTS` does not necessarily appear in the Git Clone URL.** Copy the real URL from each repository's **Clone** button rather than constructing it from the project name.

You need **Read** on parent to `fetch`, **Write** on fork to `push`, and PR creation permissions per policy. You do not need push access to the parent's `main` to propose changes via pull request.

### 3.2. Check Default Branch and Working History

Before syncing:

1. Open parent repository → **Branches**, verify whether the destination branch is `main` or another name.
2. Open fork → **Branches**, confirm the matching branch exists.
3. Check any open PRs and verify whether there are unpushed local commits.
4. Check branch restriction policies and reviewer/merge check rules.
5. Ensure no incomplete merge/rebase is in progress locally.

Run in the **fork** clone directory:

```bash
git status
git branch -vv
git remote -v
```

If `git status` shows **uncommitted changes**, make a valid commit or save changes to a temporary branch/copy per workflow before switching branches. Never use `git reset --hard` to "clean up quickly": it can destroy unsaved edits.

### 3.3. Fork Permissions and Security

A fork has its own **privacy** and **permissions** settings. Bitbucket offers **Allow forks**, **Allow only private forks**, and **No forks**; workspace policies may impose further limits. When creating a fork, inspect who has access rather than assuming the fork is private or inherits no permissions.

For internal code, never make a fork public unless authorized. Never put API tokens/PATs, SSH private keys, or deployment secrets inside repositories or Git URLs committed to documentation.

## 4. Method A — Syncing a Fork in the Bitbucket Cloud UI

Bitbucket Cloud supports **manual fork syncing**. Per Atlassian guidance, when the parent has new commits and the fork is behind, the fork UI may show a notice on the right like **Sync (N commits behind)**.

### 4.1. Steps

1. Sign in to Bitbucket Cloud and open the **fork repository** (`payment-api-mai`), not the parent by mistake.
2. Verify the path/breadcrumb and **parent/original repository** link.
3. Under the fork update notice, look for **Sync (N commits behind)** if present.
4. Open Sync, inspect the branch and expected incoming changes.
5. Confirm syncing if the UI and permissions allow.
6. Open **Branches → main** or **Commits** of the fork and verify the new commits from parent arrived.
7. If you also work in a local clone, run `git fetch origin` and update your local branch appropriately; UI syncing **does not update files on your machine**.

**Not every fork always shows a Sync button.** For example, the parent has no new commits, the fork was detached, you lack permission, or the branch/relationship is ineligible. When the button is absent or errors occur, use Git CLI to inspect why before changing admin permissions.

### 4.2. Do Not Confuse This with "Sync now" on the PR Page

In Bitbucket, **Sync now** may appear on a **pull request's Commits/Branches view** when the **source branch** falls behind the **destination branch**. That workflow **integrates the destination branch into the source branch**, can create a merge commit, and requires write access to the source branch.

Comparison:

| UI action | Purpose | Typically modified object |
| --- | --- | --- |
| **Fork Sync (N commits behind)** | Updates the fork from its parent | Corresponding branch in the fork |
| **PR/Branch Sync now** | Brings new destination commits into the PR source branch | PR source branch |
| **Merge pull request** | Integrates source changes into destination after review | Parent's PR destination branch |

If you click **Sync now** inside a PR, do not conclude that the fork's `main` is synced. Check each ref explicitly. When conflicts or branch restrictions exist, UI syncing may fail; resolve in your local clone and push to the fork as permissions permit.

## 5. Method B — Configuring Two Remotes to Sync via Git CLI

Use the CLI when you want exact visibility into history, control over merge/rebase, or conflict resolution.

### 5.1. Clone the Fork and Add `upstream`

If no local copy exists yet:

```bash
# Clone the fork where you have write access; directory name below is illustrative.
git clone git@bitbucket.org:commerce-team/payment-api-mai.git
cd payment-api-mai

# Verify origin points to the fork.
git remote -v

# Add the original repository address to fetch updates.
git remote add upstream git@bitbucket.org:commerce-team/payment-api.git

# Verify both fetch/push URLs.
git remote -v
```

Expected output:

```text
origin    git@bitbucket.org:commerce-team/payment-api-mai.git (fetch)
origin    git@bitbucket.org:commerce-team/payment-api-mai.git (push)
upstream  git@bitbucket.org:commerce-team/payment-api.git (fetch)
upstream  git@bitbucket.org:commerce-team/payment-api.git (push)
```

Even though Git shows a `(push)` address for upstream, **that does not mean you are allowed to push** to the parent. Avoid running `git push upstream ...` in a fork workflow. To reduce accidental pushes, organizations can apply safe push-remote settings and branch restrictions; server permissions remain the final enforcement.

If `upstream` already exists, **do not invoke** `git remote add upstream` again. Check URLs first:

```bash
git remote get-url origin
git remote get-url upstream
```

Only if you have verified a remote is misconfigured and have permission to fix it, run `git remote set-url upstream <CORRECT_PARENT_URL>`. Never run `git remote remove origin` or carelessly alter `origin`, to avoid pushing commits to the wrong repository.

### 5.2. Fetch Is Not Merge

```bash
# Update commit list / remote-tracking refs from fork.
git fetch origin

# Fetch commits/refs from original repository.
git fetch upstream

# List remote-tracking branches.
git branch -r

# Check working tree and active branch status.
git status
```

After both fetch commands:

- `origin/main` is the newly downloaded state of the **fork**.
- `upstream/main` is the newly downloaded state of the **original repository**.
- `main` remains the **local branch**; fetch does not merge into it.
- `feature/receipt` remains the local branch under development; fetch does not update it either.

This lets you **inspect before changing anything**. Avoid bare `git pull` without naming remote/branch when a repo has two remotes: its target depends on the branch's tracking config.

## 6. Assessing Whether the Fork Is Behind, Ahead, or Diverged

### 6.1. Counting Commit Differences

After `git fetch origin` and `git fetch upstream`:

```bash
# Get commit counts unique to each side.
git rev-list --left-right --count origin/main...upstream/main

# View commits in upstream missing from fork.
git log --oneline origin/main..upstream/main

# View commits in fork missing from upstream.
git log --oneline upstream/main..origin/main

# View two-sided graph.
git log --oneline --graph --decorate origin/main upstream/main
```

With `git rev-list --left-right --count A...B`, the first column is commits **only in A**, and the second column is commits **only in B**. Thus when `A=origin/main` and `B=upstream/main`:

| Example output | Meaning | Action |
| --- | --- | --- |
| `0 0` | Both refs point to matching history/commits; synced | Can proceed to handling feature branches |
| `0 3` | Fork `main` is behind parent by 3 commits, no unique commits | Can fast-forward |
| `2 0` | Fork has 2 unique commits; parent has no newer commits vs. fork | Investigate why fork `main` holds unique commits |
| `2 3` | Both sides **diverged** | Choose merge/rebase/recovery per policy |

Ref counting is **not** a code quality check. Two branches can hold identical file contents with different commit SHAs due to rebasing; still review diffs, tests, and PRs.

### 6.2. Why Keep Fork's `main` Close to `upstream/main`?

An easy-to-operate convention is:

- Fork `main` primarily mirrors `upstream/main`.
- Every new change lives on a dedicated **feature branch**.
- PRs go from the fork's feature branch to the parent's `main`.

If a developer commits directly to the fork's `main`, later syncs may diverge. That is not always invalid Git, yet it complicates reviews. For team-facing repositories, avoid using the fork's `main` for feature development.

## 7. Syncing Fork `main` via Fast-Forward (Default Recommendation)

This method applies when the fork's `main` has **no unique commits** outside `upstream/main` history and local `main` holds no unhandled commits.

```bash
# Ensure no unsaved changes exist.
git status

# Fetch latest refs from both remotes.
git fetch origin
git fetch upstream

# Switch to local main.
git switch main

# If local main is behind origin/main, fast-forward it.
git merge --ff-only origin/main

# Bring parent updates into local main without creating a merge commit.
git merge --ff-only upstream/main

# Push updated local main to fork, NOT to parent.
git push origin main
```

**Explanation:** `--ff-only` succeeds only when Git can advance the branch pointer along **a single line of history** without a merge commit. If you see `fatal: Not possible to fast-forward, aborting`, Git **stopped safely**; never use `--force` or `reset --hard` to brute-force past the error.

After pushing, re-check:

```bash
git fetch origin
git fetch upstream

# Expect: 0 0 if fork main now matches parent main.
git rev-list --left-right --count origin/main...upstream/main

git log -1 --oneline origin/main
git log -1 --oneline upstream/main
```

Parent state may advance concurrently after fetch. Thus `0 0` proves alignment **as of the fetched remote-tracking refs**, not that the original repository won't receive another commit afterward.

### 7.1. If Local `main` Does Not Exist Yet

Some clones only have remote-tracking branches, or the actual repo uses `master` as default. Do not create `main` arbitrarily if upstream uses a different name. Inspect:

```bash
git branch -a
git remote show origin
git remote show upstream
```

Then choose the **project's actual branch**. For instance, if `origin/main` exists without local `main`, you can run `git switch -c main --track origin/main` in a sandbox repository after confirming the right branch name.

### 7.2. If Fork's `main` Has Diverged

When `rev-list` returns `2 3`, **inspect the two fork-side commits** to see what they contain:

```bash
git log --oneline upstream/main..origin/main
git log --oneline origin/main..upstream/main
```

If fork `main` has commits worth keeping, one option is to **merge** `upstream/main` into `main` (creating a merge commit) rather than rewriting history:

```bash
# Run only after understanding fork-unique commits and with a clean local tree.
git switch main
git merge upstream/main

# If merge completes, run tests, then push to fork.
git push origin main
```

However, this leaves fork `main` **no longer a clean fast-forward mirror** of the parent; verify whether the team wants unique commits on `main`. To move unique commits onto a feature branch and restore `main`, back up refs, get review, and plan separately. **Never run `git push --force` or `git reset --hard` on shared branches** without approval and proof of commit preservation.

## 8. Syncing a Feature Branch with Parent's Latest `main`

Even when fork `main` is updated, the PR for `feature/receipt` may still be behind the parent. Choose how to bring parent's new commits into the **feature branch**.

### 8.1. Choose Merge When Branch Is Shared or PR Is Under Review

```bash
# Fetch latest upstream/main.
git fetch upstream

# Switch to feature branch (already exists locally).
git switch feature/receipt

# Integrate upstream commits into feature branch.
git merge upstream/main

# Check status and run project build/tests.
git status
git log --oneline -5

# Push updates to fork's feature branch.
git push origin feature/receipt
```

If both sides have no conflicts, Git completes the merge and may create a merge commit. The benefit is **preserving SHAs of published feature commits**, well-suited for branches with active PRs, comments, and reviews. The trade-off is an extra merge commit in history.

If the feature branch has no unique commits yet and points to older parent history, the merge may fast-forward. Exact results depend on the Git graph.

### 8.2. Choose Rebase When Branch Is Private, Unshared, or Agreed Upon

`rebase` replays feature commits onto the tip of `upstream/main` and **creates new commits with new SHAs**:

```bash
git fetch upstream
git switch feature/receipt

# Use only when you understand rewrite-history consequences.
git rebase upstream/main

# Run tests and inspect new history.
git log --oneline --graph -8
```

If the feature branch was previously pushed to `origin`, pushing after rebase will likely be rejected as non-fast-forward. **Never automatically force-push a shared branch or one under active review.** If the team permits rewriting a single-owner branch, notify reviewers, ensure nobody else is building on old SHAs, and use `--force-with-lease` only per approved workflow.

| Criterion | Merge `upstream/main` | Rebase `upstream/main` |
| --- | --- | --- |
| Existing feature commit SHAs | Usually preserved | Changes SHAs of replayed commits |
| History shape | May add a merge commit | More linear |
| Branch used by multiple people | Usually less disruptive | Requires coordination due to history rewrite |
| PR with reviews/comments | Less impact on old commit identifiers | Can affect commit-anchored comments/diffs |
| When to choose | Shared feature branch needing safety | Private feature branch with team agreement |

**Not every PR has to be rebased.** What matters is testing the feature branch against the latest destination branch, following team policy, and not losing commits.

## 9. Handling Conflicts During Sync

Conflicts arise when both sides change lines Git cannot auto-merge. For example, upstream changes tax calculation while the feature branch modifies the same code block.

### 9.1. Recognizing and Resolving During Merge

After `git merge upstream/main`, Git may report:

```text
Auto-merging src/payment/calculate.ts
CONFLICT (content): Merge conflict in src/payment/calculate.ts
Automatic merge failed; fix conflicts and then commit the result.
```

Markers may appear inside the file:

```typescript
<<<<<<< HEAD
const taxRate = config.legacyRate;
=======
const taxRate = config.standardRate;
>>>>>>> upstream/main
```

This is an illustration, **not** the correct code fix. Read both changes, consult the owner, and select logic meeting requirements; remove markers once content is resolved.

Workflow:

```bash
# List conflicted files.
git status

# Edit conflicted files in IDE/editor, then stage resolved changes.
git add src/payment/calculate.ts

# Complete merge once all conflicts are resolved.
git commit

# Run repository tests before pushing to fork.
git push origin feature/receipt
```

If you decide to abort the merge before committing:

```bash
git merge --abort
```

`git merge --abort` attempts to return the working tree to its pre-merge state; if unsaved local changes existed prior to merging, recovery can be messy. Always start with a **clean working tree**.

### 9.2. Resolving During Rebase

When `git rebase upstream/main` stops on a conflict:

```bash
git status

# After editing the file and removing conflict markers:
git add src/payment/calculate.ts
git rebase --continue
```

If unable to proceed or choosing another strategy:

```bash
git rebase --abort
```

**Do not reflexively run `git commit` instead of `git rebase --continue`** mid-rebase. Always read `git status` and current rebase state.

### 9.3. Pre-Push Checklist

- No stray `<<<<<<<`, `=======`, `>>>>>>>` markers remain in files.
- Tests and linters ran per repository standards.
- No credentials or `.env` files with secrets in the diff.
- Merge/rebase commit holds the intended changes without accidentally dropping new parent logic.
- `git status` shows no in-progress merge/rebase.
- Push target is **`origin` (fork)**, not `upstream` (parent).

## 10. Submitting a Pull Request from Fork to Original Repository

Once the fork is synced, feature branch updated, and tests pass, open a PR for maintainer review.

### 10.1. Pushing the Feature Branch to the Fork

For a new branch without a remote-tracking branch yet:

```bash
git status
git branch --show-current

# Push feature branch to FORK and configure tracking.
git push -u origin feature/receipt
```

Do not run `git push upstream feature/receipt`: standard fork-to-parent workflows **do not require pushing directly** to the parent. Protecting the parent with permissions and branch restrictions is intentional.

### 10.2. Creating a PR in Bitbucket Cloud

1. Open the fork or repository with your changes, select **Create → Pull request** (labels may vary by UI version).
2. Confirm **Source repository** is `payment-api-mai` and source branch is `feature/receipt`.
3. Select **Destination repository** as **parent** `payment-api` and destination branch as `main`.
4. Inspect the commit comparison and diff; ensure the PR **does not accidentally include unrelated commits**.
5. Add a title and description: change purpose, verification steps, migration/deployment impact, and linked issue/Jira key.
6. Select reviewers per repository/project rules; create the PR.
7. Monitor comments, tasks, approvals, build status, and merge checks; address feedback before merging.

**Key takeaway:** Syncing a fork **does not mean** code has been submitted to the original repository. Commits in the fork enter the parent only when maintainers accept and merge the PR, or via another authorized integration path.

### 10.3. If the Parent Gains New Commits After Opening the PR

During review, the parent may merge other PRs. In that case:

- Check whether Bitbucket shows the source branch is behind the destination.
- If **Sync now** appears with no conflicts, an authorized user can run it per instructions, then verify commits/PR.
- Or sync locally: `git fetch upstream`, `git switch feature/receipt`, `git merge upstream/main`, run tests, then `git push origin feature/receipt`.
- On conflicts, resolve as in section 9 and request re-review for affected code.
- Never delete branches, disable merge checks, or force-push just to turn a PR mergeable.

### 10.4. After the PR Is Merged

1. Confirm the PR status is **Merged** and expected commits exist in the parent.
2. Fetch `upstream/main` and update `fork/main` per section 7.
3. If the feature branch is no longer needed, delete it on the fork/locally per policy and only after ensuring no unsaved work remains.
4. Never delete the entire fork or branches used by other PRs just because one PR merged.
5. Verify Pipelines/Deployments results on the parent if the team requires it.

## 11. Pipelines, Merge Checks, and Security Boundaries

### 11.1. Pipelines for Pull Requests from Forks

Bitbucket Pipelines has an important note in **Pipeline start conditions**: **pull-request pipelines are not automatically triggered by pull requests whose source is a forked repository**.

Therefore, if a PR from a fork to parent does not run the same PR pipeline as an in-repo branch PR, **do not assume CI is broken**. Identify your team's approved testing strategy, for example:

- Run tests on the fork's feature branch if the fork has Pipelines enabled and appropriately configured.
- Have maintainers run builds/tests per organizational workflow.
- Use an external CI with appropriate permissions and safe handling for fork PRs.

Never skip **merge checks**, review requirements, or testing due to the missing automatic pipeline. Never grant write access to the parent or share production secrets with a fork just to make CI run.

### 11.2. Restricting Secrets in CI

A fork can contain code modified by contributors. Running fork code in a CI environment holding sensitive variables (cloud credentials, repo write tokens, deploy keys) could allow that code to read and exfiltrate secrets.

Teams must evaluate **contributor trust level**, token scope, runner execution location, and secret access. For PRs from untrusted forks, prefer builds without sensitive secrets or use organization-approved isolation controls.

### 11.3. Repository Permissions and Branch Restrictions

Common observations:

- Having **Read on parent** without push access: normal in a fork model.
- Having **Write on fork** yet unable to sync `main`: may be blocked by the fork's **branch restrictions**.
- **Sync now** fails: Atlassian notes branch restrictions can block merge actions into the source branch.
- PR has approvals yet won't merge: required approval count, task/build checks, or merge permissions may be unmet.

Instead of disabling policies, contact a maintainer, update the fork/feature branch where allowed, and follow the PR process.

## 12. Troubleshooting Common Issues

| Symptom | Likely cause | How to check | Safe resolution |
| --- | --- | --- | --- |
| `fatal: remote upstream already exists` | `upstream` already configured | `git remote -v` | Check URL; do not add a duplicate |
| `Repository not found` on fetch | Wrong URL or missing Read permission | Clone URL, Git/SSH credentials | Use exact URL; request needed access |
| Fork lacks **Sync** button | Parent isn't ahead, fork detached, or UI/permissions inapplicable | Parent link, branch, workspace | Use CLI to inspect refs; ask admin if needed |
| Legacy cross-workspace fork cannot open new PR to parent | Cross-workspace fork relationship detached on 01/07/2026 | Workspace ID and fork details page | Switch to same-workspace fork or branch model |
| `fatal: Not possible to fast-forward` | Fork `main` or local `main` has unique commits | `git rev-list`, `git log` on both sides | Inspect divergence, merge/move unique commits; no blind reset |
| `CONFLICT (content)` | Both sides edited the same region | `git status` | Fix conflicts, test, finish merge/rebase |
| `non-fast-forward` pushing feature | Remote branch changed, or you just rebased | `git fetch origin`, `git log --graph` | Integrate properly; never force-push shared branches |
| `Permission denied (publickey)` | Wrong/unregistered SSH key or missing access | `git remote -v`, SSH config/keys | Register right key, apply least privilege |
| `Sync now` errors | Missing push permission to source branch due to restriction | Branch restrictions, UI message | Resolve locally or involve admin per process |
| PR diff shows parent commits or stray commits | Wrong source/destination selected, or feature branched from wrong base | Repo/branch in PR and `git log` | Fix branch/PR properly; do not merge prematurely |
| PR Pipelines do not run on fork PR | Bitbucket Pipelines trigger limitation | `bitbucket-pipelines.yml`, PR type | Use team-approved CI workflow for forks |
| Local clone still stale after web Sync | Web updated server refs; local hasn't fetched/merged | `git fetch origin`, `git status` | Update local per workflow; do not hand-edit `main` |
| `git rebase` hits repeated conflicts | Feature branch diverges heavily from `main` | Inspect commits and conflict zones | Consider merge, coordinate with reviewer/owner |
| Code pushed to fork yet absent from parent | PR not created/merged yet | PR list and destination | Open PR in right direction, await review/merge |

Never fix every error by swapping `upstream` into `origin`, deleting `.git`, enabling Admin, or force-pushing. Those actions mask root causes and risk data loss.

## 13. Complete Scenario: Syncing a Fork 3 Commits Behind

The Payment team maintains `commerce-team/payment-api`. Mai has fork `commerce-team/payment-api-mai` and feature branch `feature/receipt`. After a week, `upstream/main` has three new commits, while `origin/main` is unchanged.

### 13.1. Pre-Fix Inspection

```bash
cd payment-api-mai
git status
git remote -v

git fetch origin
git fetch upstream

git rev-list --left-right --count origin/main...upstream/main
```

Expected output:

```text
0 3
```

This means fork `main` **has no unique commits** and is behind parent by 3 commits. Mai can fast-forward without rewriting history:

```bash
git switch main
git merge --ff-only origin/main
git merge --ff-only upstream/main
git push origin main
```

### 13.2. Syncing the Feature Branch

Because `feature/receipt` is already pushed with reviewers looking at it, Mai chooses **merge** over rebase:

```bash
git switch feature/receipt
git merge upstream/main

# After resolving conflicts (if any) and running tests:
git status
git push origin feature/receipt
```

If a conflict occurs in tax calculation, Mai coordinates with the owner to verify the right logic, adds regression tests, commits the merge result, and pushes to the **fork**.

### 13.3. Checking the PR

Mai opens a PR:

```text
Source:      commerce-team/payment-api-mai : feature/receipt
Destination: commerce-team/payment-api     : main
Title:       Add receipt validation
Checks:      Code review, unit tests, security and branch policies
```

Reviewers verify the diff contains only the feature changes and expected `main` integration. If PR Pipelines do not auto-run because the source is a fork, the team follows its approved build process rather than treating missing builds as passed tests.

**Result achieved:** Fork `main` is updated, the feature branch is compatible with `upstream/main`, the PR points in the right direction, no commit history is lost, and review/CI conditions are addressed.

## 14. Practice Exercises

### Exercise A — Inventory Remotes (Read-Only)

In a cloned sandbox fork:

1. Run `git remote -v` and record where **`origin`** points.
2. Add **`upstream`** if missing, copying the URL from the parent's Clone button.
3. Run `git fetch origin` and `git fetch upstream`.
4. Run `git rev-list --left-right --count origin/main...upstream/main` and explain both numbers; substitute the real branch name if the project does not use `main`.
5. Run `git log --oneline origin/main..upstream/main` to list commits the fork is missing.
6. **Do not push or reset** in this exercise.

### Exercise B — Sync Fork and Feature Branch

On an authorized **test** repository:

1. Create a same-workspace fork, clone locally, and configure `upstream`.
2. Have the parent receive a new commit; fetch and verify the fork is behind.
3. Sync fork `main` with `merge --ff-only`; push to `origin`.
4. On a feature branch, make a small change and integrate `upstream/main` via merge.
5. Run tests, push the branch, and open a PR from fork to parent.
6. Record **source/destination**, evidence the new commit reached the fork, and PR status; you do not have to merge in the exercise if no reviewer is available.

### Exercise C — Choosing the Right Option

| Scenario | Recommended decision |
| --- | --- |
| Fork `main` behind 5 commits, no unique commits | `fetch` → `merge --ff-only` → `push origin main` |
| Fork `main` has commits absent from parent | Inspect divergence and protect unique commits; no blind reset/force |
| Feature branch already shared, PR under review | Prefer merging `upstream/main` and pushing normally |
| Feature branch exists only on developer's machine, unshared | Can consider rebasing onto `upstream/main` |
| PR reports conflicts | Resolve locally, run tests, push to fork |
| Legacy cross-workspace fork lost parent link | Coordinate with admin on same-workspace fork or new branch |
| PR from fork lacks automatic PR Pipelines | Check trigger limits and apply approved CI process |
| Public fork contains company code | Check policies and privacy immediately; notify owner/security |

### Self-Check Questions

1. Where should `origin` and `upstream` point when cloning a **fork**?
2. Does `git fetch upstream` automatically place commits into your local `main` branch?
3. What does `0 4` in `rev-list --left-right --count origin/main...upstream/main` mean?
4. How does `Sync (N commits behind)` on a fork differ from **Sync now** on a PR?
5. When `merge --ff-only` fails, why shouldn't you run `reset --hard` right away?
6. When should you pick merge vs. consider rebase for a feature branch?
7. Why push a feature branch to the **fork** rather than directly to the parent?
8. Does a PR from a fork automatically trigger a Bitbucket Pipelines pull-request pipeline?
9. For cross-workspace forks detached after 01/07/2026, how is creating new PRs to the parent affected?
10. Why must a PR still undergo review and testing even after the fork synced cleanly?

**Completion criteria:** You clearly distinguish parent/fork/feature, inspect ahead/behind counts, update a fork without breaking history, integrate feature branches, resolve conflicts with testing, and open properly directed PRs under current Bitbucket Cloud policy.

## 15. References

Sources for **Bitbucket Cloud** and Git:

- [Fork a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/)
- [Branch or fork your repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/)
- [How to auto sync forked repositories in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-auto-sync-forked-repositories-in-bitbucket-cloud/)
- [Create a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request-in-bitbucket-cloud/)
- [Resolve merge conflicts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/resolve-merge-conflicts/)
- [Set repository privacy and forking options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Bitbucket Cloud PR “Unable to sync branch” — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-unable-to-sync-branch/)
- [Git upstreams and forks — Atlassian Git Tutorials](https://www.atlassian.com/git/tutorials/git-forks-and-upstreams/)
- [What does git fetch do? — Atlassian Git Tutorials](https://www.atlassian.com/git/tutorials/syncing/git-fetch)
- [Merging vs. rebasing — Atlassian Git Tutorials](https://www.atlassian.com/git/tutorials/merging-vs-rebasing/)
- [Git remote — Git documentation](https://git-scm.com/docs/git-remote)
- [Git merge — Git documentation](https://git-scm.com/docs/git-merge)
- [Git rebase — Git documentation](https://git-scm.com/docs/git-rebase)

**Summary:** *Fetch first to inspect; update fork `main` safely; integrate `upstream/main` into your feature branch; run tests; push to the fork; open a PR to the parent; let reviews and merge checks govern merging.* Syncing a fork is a **preparation** step for collaboration, not a substitute for reviews or governance permissions.
