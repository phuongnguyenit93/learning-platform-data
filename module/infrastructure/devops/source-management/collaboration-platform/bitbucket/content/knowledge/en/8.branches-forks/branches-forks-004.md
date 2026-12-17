# Pushing Branches, Tracking Remotes, and Syncing Changes on Bitbucket

## Learning Objectives

After this lesson, learners can:

1. Distinguish **local branch**, **branch on Bitbucket**, **remote-tracking branch**, and **upstream/tracking configuration** in Git.
2. Create a feature branch, commit, **push the branch for the first time** with `git push -u`, and verify the result on Bitbucket.
3. Use `git fetch`, `git pull --ff-only`, and `git push` to exchange changes with a remote without confusing read and write operations.
4. Sync a feature branch with the main branch using controlled **merge** or **rebase**, resolving conflicts and `non-fast-forward` errors.
5. Configure and sync two remotes, **`origin`** and **`upstream`**, when contributing via a fork.
6. Connect the sync workflow with pull requests, code reviews, branch restrictions, merge checks, and Bitbucket Pipelines to protect shared history.

This lesson belongs to the **Branches and Forks** chapter of the **COLLABORATION_BITBUCKET** module. In Bitbucket, workspaces and Git repositories provide the collaboration environment; pushing and tracking branches properly forms the foundation for PRs, reviews, automated checks, and safe team releases.

> **Scope:** Examples use **Bitbucket Cloud** and Git CLI on an authorized test repository. Addresses, workspace names, repositories, and commit SHAs in this lesson are illustrative only. Bitbucket UI, fork creation permissions, branch restrictions, and merge checks may vary by configuration/service plan. Never force-push or delete shared branches without permission.

## 1. Four Concepts to Distinguish

When a developer says "my branch is up to date," they may be referring to four different states:

| Component | Example | Where it lives | Meaning |
| --- | --- | --- | --- |
| **Local branch** | `feature/cart-validation` | Git repository on your machine | Branch you check out, commit to, and edit. |
| **Remote branch** | `feature/cart-validation` on Bitbucket | Repository on the server | Branch teammates and CI/CD can see when permitted. |
| **Remote-tracking branch** | `origin/feature/cart-validation` | Reference stored **locally** | Git's local record of the remote's state as of the latest fetch/push; does not always reflect real-time server state. |
| **Upstream/tracking branch** | Local `feature/cart-validation` tracking `origin/feature/cart-validation` | Local Git config | Default branch that commands such as `git status`, `git pull`, and `git push` can rely on, depending on config. |

**`origin` does not mean "main branch."** It is the remote name `git clone` typically assigns to the cloned repository. A remote name can be `origin`, `upstream`, or another name chosen by the team.

### 1.1. Illustrating the Local and Remote Relationship

```mermaid
flowchart LR
    subgraph LOCAL["Personal machine — local repository"]
        L["Local branch<br/>feature/cart-validation"]
        T["Remote-tracking ref<br/>origin/feature/cart-validation"]
    end
    subgraph REMOTE["Bitbucket — remote origin"]
        R["Remote branch<br/>feature/cart-validation"]
        M["Main branch<br/>main"]
    end
    L -- "git push -u origin ..." --> R
    R -- "git fetch origin" --> T
    T -. "upstream tracking" .-> L
    M -- "fetch: origin/main" --> LOCAL
```

The diagram is conceptual: when fetching, Git updates the **remote-tracking ref**; it does not automatically modify the contents of your checked-out local branch. When pushing succeeds, Git updates the remote and may update related local refs. Integrating new commits into your working branch still requires an appropriate merge, rebase, or pull.

### 1.2. Three Meanings of "Upstream" Often Confused

The term *upstream* has at least three contexts:

1. **Upstream branch:** A local branch tracks `origin/feature/cart-validation`; inspect with `git branch -vv`.
2. **Remote named `upstream`:** In a fork workflow, this is usually the team's original repository, while `origin` is the fork you own.
3. **Main integration line:** Teams refer to `main` as where a feature branch must stay updated before a PR/merge.

They are related, yet **not the same configuration object**. Running `git push -u origin feature/cart-validation` sets an **upstream branch**, not a remote named `upstream`.

## 2. Preparing the Repository and Pre-Push Checks

Suppose Bitbucket has a private repository:

```text
Workspace: acme-engineering
Repository: checkout-api
Default branch: main
SSH Clone URL: git@bitbucket.org:acme-engineering/checkout-api.git
```

Learners need:

- Git installed, with appropriate `user.name` and `user.email` configured for commits.
- Valid SSH key or HTTPS credentials to read the repo; pushing also requires **write access** to permitted branches.
- A clone from a **real** Bitbucket URL and a terminal opened in the project directory.
- A clean working tree or a plan to safely preserve unfinished work before syncing.

Clone the repo (illustrative only):

```bash
git clone git@bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api
```

If using HTTPS, copy the URL from the repo's **Clone** button and authenticate using a Bitbucket/organization-supported method; do not embed tokens in URLs or commits.

Verify:

```bash
git status -sb
git remote -v
git branch --show-current
git branch -a
git branch -vv
git remote show origin
```

Interpreting the output:

| Command | What to observe |
| --- | --- |
| `git status -sb` | Checked-out branch, whether the working tree has uncommitted edits, and ahead/behind status if an upstream exists. |
| `git remote -v` | Whether fetch/push URLs point to the right workspace and repository. |
| `git branch --show-current` | Name of the currently checked-out local branch. |
| `git branch -a` | Currently known local branches and remote-tracking refs. |
| `git branch -vv` | Upstream of each local branch and commit divergence state. |
| `git remote show origin` | Remote details, HEAD branch, tracked branches, and push/pull configuration. |

**Do not confuse accounts:** SSH authentication may succeed while the remote points to the wrong workspace or an account with only Read access. Before the first push, verify both the URL and repository/branch permissions. In shared repositories, do not work directly on `main` if policy requires PRs.

## 3. Creating a Feature Branch, Committing, and Pushing for the First Time

### Step 1 — Update the local main branch

In a clean clone assuming the repo's default branch is `main`:

```bash
git switch main
git fetch origin
git pull --ff-only origin main
git status -sb
```

`git fetch origin` reads changes from the remote, whereas `git pull --ff-only origin main` updates the local branch only if it can **fast-forward** without creating a merge commit. If the command reports it cannot fast-forward, inspect history before proceeding; do not force Git to overwrite.

If local `main` does not exist yet, verify `origin/main` exists on the remote and create a tracking local branch:

```bash
git fetch origin
git switch --track origin/main
```

Git normally names the new local branch `main` after the remote-tracking branch. If the repo uses a different main branch name, substitute the actual name throughout all examples.

### Step 2 — Create the feature branch

```bash
git switch -c feature/cart-validation
git branch --show-current
```

This creates a new branch from the current `main` commit. It **does not yet create a remote branch** on Bitbucket.

### Step 3 — Add changes and commit

Create `cart-validation-note.md` at the repository root in an editor:

```markdown
# Cart validation

Testing notes for the cart validation workflow.

- Verify quantities must be greater than zero.
- Write unit tests before creating a pull request.
```

Then:

```bash
git status
git add cart-validation-note.md
git diff --cached
git commit -m "docs: describe cart validation checks"
git log -1 --oneline
```

The new commit exists only locally until pushed. **`git commit` does not mean `git push`.** Inspect the staged diff before committing to avoid introducing secrets, personal data, `.env` files, or build artifacts into the repository.

### Step 4 — First push and setting up tracking

```bash
git push -u origin feature/cart-validation
```

Where:

- `push` sends commits and updates the branch on the remote per granted permissions.
- `origin` is the target remote; when cloning a shared repo, this is typically the team's Bitbucket repository.
- `feature/cart-validation` is the specific branch to push.
- `-u` (or `--set-upstream`) configures tracking between the local branch and `origin/feature/cart-validation` once the push succeeds.

Verify:

```bash
git status -sb
git branch -vv
git remote -v
git ls-remote --heads origin feature/cart-validation
```

`git ls-remote --heads` queries **the server** for the branch and current SHA; this is useful to verify a push landed on the right repository rather than relying only on local remote-tracking refs.

Once tracking is configured and push settings permit, future pushes from that branch usually only need:

```bash
git push
```

In Bitbucket, open the **Branches** page, select `feature/cart-validation`, and verify the new commit. You can create a pull request from the feature branch to `main` per the team's review and merge check policies.

## 4. Inspecting and Changing Upstream Tracking

### 4.1. Reading Tracking Status

```bash
git branch -vv
git status -sb
```

Illustrative output:

```text
* feature/cart-validation  a3f91d2 [origin/feature/cart-validation] docs: ...
  main                     91ae7b0 [origin/main] chore: ...
```

The `*` marks the currently checked-out local branch. `[origin/feature/cart-validation]` shows which remote branch is tracked.

To inspect the upstream of the **current branch**:

```bash
git rev-parse --abbrev-ref --symbolic-full-name '@{upstream}'
```

Expected output:

```text
origin/feature/cart-validation
```

Single quotes preserve `@{upstream}` across shells, especially PowerShell; this works in Git Bash too. If Git reports "no upstream configured," the local branch does not have tracking set yet.

### 4.2. Setting Tracking After the Remote Branch Already Exists

If you pushed without `-u`:

```bash
git branch --set-upstream-to=origin/feature/cart-validation feature/cart-validation
```

Prerequisite: ref `origin/feature/cart-validation` must exist locally, which may require `git fetch origin` first. This command neither pushes commits nor modifies branch contents.

If a teammate already pushed that branch and your machine lacks the corresponding local branch:

```bash
git fetch origin
git switch --track origin/feature/cart-validation
```

Git creates a local branch tracking the remote-tracking branch. If a local branch already exists, avoid running `git switch -c` with the same name.

### 4.3. Removing Incorrect Tracking

If a local branch tracks the wrong branch, inspect remote URLs and history first. Then you can run:

```bash
git branch --unset-upstream feature/cart-validation
git branch --set-upstream-to=origin/feature/cart-validation feature/cart-validation
```

Run the second command only when the right ref genuinely exists. Unsetting upstream does not delete the local branch, does not delete the remote branch, and does not lose commits.

### 4.4. What Do Ahead, Behind, and Diverged Mean?

Suppose `git status -sb` shows:

```text
## feature/cart-validation...origin/feature/cart-validation [ahead 2, behind 1]
```

This compares **commits reachable from the local branch and from the local upstream-tracking ref**:

- **ahead 2:** local has two commits not yet present in the remote-tracking branch.
- **behind 1:** the remote-tracking branch has one commit local does not yet contain.
- **both ahead and behind:** the two branches have **diverged**.

To compare against the latest server state, run `git fetch origin` first. These counts **do not represent differing file or line counts**, and do not update instantaneously when a teammate pushes.

## 5. Distinguishing fetch, pull, merge, rebase, and push

| Command | Function | Modifies working branch? | Writes to remote? |
| --- | --- | --- | --- |
| `git fetch origin` | Downloads new commits/refs from remote to local repo | Does not auto-integrate into checked-out branch | No |
| `git pull --ff-only` | Fetches then updates current branch **only if fast-forward** | Yes, when successful | No |
| `git merge origin/main` | Integrates commits from referenced branch into checked-out branch | Yes, may create a merge commit | No |
| `git rebase origin/main` | Moves local commits onto a new base by replaying commits | Yes, rewrites commit SHAs of rebased branch | No |
| `git push origin <branch>` | Sends commits and updates remote ref | Does not directly alter working tree | Yes |

### 5.1. Fetching to Preview Before Integrating

```bash
git fetch origin
git log --oneline --graph --decorate --all -12
git diff --stat main..origin/main
```

`git log` reveals the history structure; `git diff --stat` shows content differences between the two commit tips. While on a feature branch, `git fetch` does not pull `main` commits into that branch.

### 5.2. Fast-Forward Pull When Tracking the Same-Name Remote

When local `main` tracks `origin/main` and has no local-only commits:

```bash
git switch main
git pull --ff-only
```

A bare `git pull` relies on the local branch's upstream. If the branch has no upstream, Git may ask you to specify remote/branch. You can run:

```bash
git pull --ff-only origin main
```

**Note:** When checked out on `feature/cart-validation` tracking `origin/feature/cart-validation`, `git pull --ff-only` updates **the feature branch from the remote feature branch**; it does **not** mean updating the feature branch from `origin/main`.

### 5.3. Why Specify a Pull Strategy?

When two branches diverge, `git pull` may be configured for merge or rebase, and newer Git versions may require specifying a strategy. To avoid unintended merge commits, use `--ff-only` when you only want fast-forward sync from the same upstream.

If `--ff-only` fails, identify which commits came from where and choose how to integrate. **Never use `git reset --hard origin/main` to "sync quickly"** when the branch has unique commits, as it can drop references to unsaved local work.

## 6. Syncing a Feature Branch with main: Merge or Rebase

While a PR is unmerged, teammates may land new commits on `main`. Evaluate whether the feature branch should update against the new base for testing and conflict reduction.

### 6.1. Check Status First

```bash
git status
git fetch origin
git log --oneline --left-right --graph origin/main...feature/cart-validation
```

Three dots `...` express **symmetric difference** history comparison in `git log`: commits reachable from only one side. Do not assume every difference is a conflict.

Before merging/rebasing, keep a clean working tree; commit or safely stash unfinished edits. On a shared branch, coordinate with teammates before rewriting history.

### 6.2. Option A — Merge `main` into the Feature Branch

On the feature branch:

```bash
git switch feature/cart-validation
git fetch origin
git merge origin/main
```

Git integrates changes from `origin/main`. If both histories have distinct commits, Git may create a **merge commit**; if conflicts arise, the merge pauses for resolution.

After merging cleanly:

```bash
git status
git log --oneline --graph --decorate -10
git push
```

**Advantages:** Preserves SHAs of previously pushed feature commits, easy when multiple people work on the branch. **Trade-off:** Can introduce extra merge commits, making the history graph busier.

### 6.3. Option B — Rebase the Feature Branch onto `main`

If the feature branch is solely yours and the team prefers linear history:

```bash
git switch feature/cart-validation
git fetch origin
git rebase origin/main
```

Git replays the feature branch's unique commits onto the new base. This **changes the SHAs** of replayed commits. On conflicts, rebase pauses at the relevant commit.

**Important risk:** If the feature branch was already pushed and teammates built on old SHAs, rebasing can cause divergence. Rebase a published branch only when the team agrees and knows how to coordinate. If updating the remote after rebase is needed, regular push will likely be rejected as non-fast-forward; **do not** rush to `--force`.

```bash
# Only when confirmed the branch is under your control,
# nobody relies on old history, and policy permits:
git push --force-with-lease origin feature/cart-validation
```

`--force-with-lease` checks certain conditions about the remote state against local tracking info before overwriting; it **reduces** the risk of overwriting others' changes but **does not eliminate it entirely** (for example, if a background fetch updated the remote-tracking ref). Never use it on protected or shared branches without explicit agreement. When unsure, choose **merge**.

### 6.4. Comparing Both Options

| Criterion | Merge | Rebase |
| --- | --- | --- |
| How commits are handled | Joins two histories, may create a merge commit | Replays commits on top of new base |
| Existing feature commit SHAs | Usually preserved | Changed for replayed commits |
| Fit for multi-person branches | Usually safer | Requires careful coordination |
| History graph | May contain branches and merge commits | Often more linear |
| Push after syncing | Usually fast-forwards if remote has no new commits | May require updating remote history per policy |
| Default choice for beginners | **Merge** unless team specifies otherwise | Use only after understanding history and team rules |

No single choice fits every team. Prefer the strategy published by your team and enforced by active merge checks/branch restrictions.

## 7. Resolving Conflicts During Sync

Conflicts occur when the feature branch and `main` edit the same code region, or when one side deletes/renames a file the other side modifies.

### 7.1. Recognizing Conflicts

For example, after `git merge origin/main`:

```text
CONFLICT (content): Merge conflict in src/cart/validator.ts
Automatic merge failed; fix conflicts and then commit the result.
```

Run:

```bash
git status
git diff --name-only --diff-filter=U
```

Git may insert markers into the file:

```text
<<<<<<< HEAD
return quantity >= 0;
=======
return quantity > 0;
>>>>>>> origin/main
```

This is **illustrative content** for a conflict. The resolver must understand business requirements and decide the final code: e.g., whether quantity must be greater than 0 or zero is allowed. Never resolve conflicts simply by deleting markers without testing logic.

### 7.2. Continuing Merge

After editing the file to the right content:

```bash
git add src/cart/validator.ts
git status
git merge --continue
```

Git completes the merge and creates the commit when required. Run appropriate tests before pushing. If unable to resolve safely, run `git merge --abort` to return to pre-merge state (provided Git can recover; unsaved edits must be protected).

### 7.3. Continuing Rebase

When rebase pauses on a conflict:

```bash
git status
# Edit conflicted file content, then:
git add src/cart/validator.ts
git rebase --continue
```

To stop and attempt restoring pre-rebase state:

```bash
git rebase --abort
```

**Do not mix commands:** After a `merge` conflict, use `git merge --continue`; after a `rebase` conflict, use `git rebase --continue`. Do not continue while markers remain or tests fail. If a file has multiple conflicted hunks, resolve all of them.

## 8. Non-Fast-Forward Errors and Rejected Pushes

When a teammate has already pushed a new commit to the same remote branch, you may see:

```text
! [rejected] feature/cart-validation -> feature/cart-validation (non-fast-forward)
error: failed to push some refs
```

This typically means the remote has commits absent from your local history, so Git refuses to update to avoid discarding existing work.

### 8.1. Safe Resolution Workflow

1. Check remote URLs and the checked-out branch; make sure you are not targeting the wrong repo.
2. Fetch new data and inspect which commits differ on each side.
3. If the branch is shared, coordinate with teammates about the new commits.
4. Integrate changes, resolve conflicts, and re-run tests.
5. Push normally once history allows.

```bash
git status -sb
git remote -v
git fetch origin
git log --oneline --left-right --graph \
  origin/feature/cart-validation...feature/cart-validation

git switch feature/cart-validation
git merge origin/feature/cart-validation
# Resolve conflicts if any; run tests, then:
git push
```

The command above illustrates shells supporting `\` line continuation (Git Bash/macOS/Linux). In PowerShell, write the `git log` command on **one line** without `\`.

If you only need to update the local branch and have **no local-only commits**, `git pull --ff-only` is usually enough. If diverged, intentionally pick a strategy instead of forcing a push.

### 8.2. What Not to Do

- Do not run `git push --force` to "clear the error" without knowing what commits exist on the remote.
- Do not run `git reset --hard origin/feature/cart-validation` if unpreserved local commits or edits exist.
- Do not modify branch restrictions or grant broad Admin access just to make a push succeed.
- Do not assume bare `git pull` handles divergence per team strategy; check configuration or use explicit flags.

If the error is **permission denied** or a protected branch rejection, it is not non-fast-forward: verify SSH/HTTPS credentials, repo permissions, and branch restrictions.

## 9. Syncing When Contributing via a Fork: `origin` and `upstream`

In a fork workflow, you do not necessarily have direct push permissions to the original repository. You can create a **fork** per workspace permissions and policy, push branches to your fork, and open PRs to the original repo.

Example:

```text
Original repository: acme-engineering/checkout-api
Mai's fork:          mai-labs/checkout-api
```

### 9.1. Two-Remote Structure

```mermaid
flowchart LR
    A["Mai's machine<br/>local checkout-api"] -- "push" --> B["origin<br/>mai-labs/checkout-api<br/>fork"]
    C["upstream<br/>acme-engineering/checkout-api<br/>original repo"] -- "fetch" --> A
    B -- "Pull request" --> C
    C -. "main updates" .-> A
```

In the diagram, **`origin` is the fork**, **`upstream` is the original repository**. This is a **remote naming convention**, not a special Git property; verify with `git remote -v`.

### 9.2. Clone the Fork and Add `upstream`

After the fork is created in Bitbucket:

```bash
git clone git@bitbucket.org:mai-labs/checkout-api.git
cd checkout-api
git remote add upstream git@bitbucket.org:acme-engineering/checkout-api.git
git remote -v
git fetch upstream
```

URLs must come from the **Clone** button of the two actual repositories. Reading the original repository requires Read permission; lacking push access to the original repo still allows contributing via PR if features and policy allow.

If `upstream` already exists, **do not add it again**. Check with `git remote -v` and only if the URL is wrong run:

```bash
git remote set-url upstream git@bitbucket.org:acme-engineering/checkout-api.git
```

### 9.3. Sync the Fork's Main Branch with the Original Repo

Assume the main branch in both repos is `main`, the fork's `main` has no unique commits, and you have permission to push to the fork:

```bash
git fetch upstream
git switch main
git merge --ff-only upstream/main
git push origin main
```

Explanation:

1. `git fetch upstream` downloads commits and refs from the **original repository**.
2. `git switch main` switches the local main branch into position.
3. `git merge --ff-only upstream/main` advances local `main` to the original's latest commit **only if not diverged**.
4. `git push origin main` pushes the updated state to the **fork**.

If the fork's `main` has unique commits or diverged, `merge --ff-only` fails. Stop to compare history and decide how to integrate per policy without indiscriminate resets or force-pushes. Some Bitbucket interfaces offer fork syncing; exact behavior and prerequisites still need verification.

### 9.4. Create a Feature Branch from Latest `upstream`

After local `main` is synced:

```bash
git switch main
git switch -c feature/cart-validation
```

Commit your changes, then push to the **fork**:

```bash
git push -u origin feature/cart-validation
```

The PR will have **source** as the fork's feature branch and **destination** as the appropriate branch in the original repo, e.g., `acme-engineering/checkout-api:main`. Verify the repo/branch pair in the UI before submitting. Users lacking push access to the original **should not change remotes to try pushing to `upstream`** just because a PR is not merged yet.

### 9.5. Sync the Feature Branch with `upstream` While the PR Is Open

If `upstream/main` advances, from the feature branch:

```bash
git switch feature/cart-validation
git fetch upstream
git merge upstream/main
git push origin feature/cart-validation
```

This **merges from the original repo's main branch** into the fork's feature branch. If the team chooses rebase and the branch is yours alone, review section 6 warnings first. Updating the fork's `origin/main` **does not automatically update** open feature branches.

### 9.6. When Bitbucket Disallows Forks or Fork PRs

Some workspaces/repos restrict forks or cross-repository PRs. In that case, per organizational guidance, you can:

- Request permission to create a feature branch in the original repository and push per policy.
- Ask a maintainer to create an experimental branch or provide an approved contribution path.
- Use an approved sandbox repository to practice the workflow before working on company code.

Do not create forks in personal or public workspaces if internal data policy forbids it. A fork is **a separate repository** capable of storing a copy of the codebase, not just a branch.

## 10. Pull Requests, Branch Restrictions, and CI/CD After Pushing

A successful push does not mean changes are merged or deployed. In Bitbucket, the typical workflow is:

1. Developer creates a branch and commits locally.
2. Pushes the feature branch to a permitted remote (team repo or fork).
3. Creates a **pull request** from the right source branch to the right destination branch.
4. Teammates perform **code review**; pipeline runs lint/test/build per configuration.
5. **Merge checks** and branch restrictions govern who can merge and required conditions, depending on plan/settings.
6. After merging, the destination branch on the remote has a new commit; other clones must fetch/pull to receive it.

### 10.1. What to Check When Creating a PR?

| Item | Check |
| --- | --- |
| **Source/destination repository** | Correct repositories, especially for PRs from a fork. |
| **Source/destination branch** | Not opening a PR into the wrong `develop`, `main`, or release branch. |
| **Commits and diff** | Intended commits are in the PR; no unrelated changes mixed in. |
| **Build status** | Pipeline for the PR commit finished with an appropriate status. |
| **Reviewers** | Appropriate reviewers assigned, satisfying team approval policy. |
| **Branch restrictions** | Not direct-pushing/merging to bypass rules. |
| **Security** | No secrets, credentials, personal data, or sensitive artifacts in the diff. |

**Syncing branches contributes to PR quality**, yet does not replace testing and review. If `main` changes after the pipeline ran, the team may need to re-run tests against the new commit/merge result per process.

### 10.2. How Pipelines, Webhooks, and Runners Relate

- **Bitbucket Pipelines:** Pushing to a branch can trigger jobs if `bitbucket-pipelines.yml` matches that branch/PR. Branch names in YAML must match actual branches.
- **Webhooks:** Pushes/PRs can emit events to external applications. Syncing multiple commits may re-trigger automations; do not use test branches to trigger production environments by mistake.
- **Runners:** If pipelines use self-hosted runners, network access, labels, secrets, and repo/workspace scopes remain system-managed; pushing does not grant new permissions to runners.
- **Branch protection:** Write access on a repository does not allow pushing directly to `main` or bypassing merge checks.

Illustrative Pipelines configuration for a Node.js project with appropriate scripts:

```yaml
image: node:22

pipelines:
  branches:
    'feature/*':
      - step:
          name: Test feature branch
          script:
            - npm ci
            - npm test
```

This configuration does not deploy on its own and runs only when Pipelines is enabled, configuration is valid, and events/branches match Bitbucket rules. Do not assume every `feature/*` branch is protected merely because tests can run.

## 11. Cleaning Up Branches and Remote-Tracking Refs After Merge

Once a PR is merged and the branch is no longer needed, the team can clean up branches per policy:

### 11.1. Delete the Local Feature Branch Once Confirmed Safe

```bash
git switch main
git fetch origin
git pull --ff-only
git branch -d feature/cart-validation
```

`git branch -d` checks that the branch is merged per Git safety rules; if not recognized as merged by ancestry (e.g., squash merge), it may refuse. **Verify the PR is merged and needed commits exist on the destination branch** before deleting the local branch. Do not use `-D` without understanding the risks.

### 11.2. Delete the Remote Branch When Permitted

```bash
git push origin --delete feature/cart-validation
```

This requests **deleting the branch on the remote**, affects teammates using it, and may be blocked by branch restrictions. Run only after merging/closing the PR per permissions and team retention rules; never delete release or main branches.

### 11.3. Prune Differs from Deleting a Remote Branch

```bash
git fetch --prune origin
git branch -a
```

`git fetch --prune origin` cleans up **local remote-tracking refs** for branches already deleted on the remote. It **does not delete branches on Bitbucket** and does not delete local feature branches.

If a local branch still tracks a deleted remote branch, `git branch -vv` may show `[gone]`. Check the PR/history before cleaning up the local branch or assigning a new upstream.

## 12. Common Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `fatal: The current branch ... has no upstream branch` | Pushed a new branch without tracking | Run `git push -u origin <branch-name>` after verifying remote and branch. |
| `git pull` asks for remote/branch | Branch has no upstream or ambiguous config | Run `git branch -vv`; use `git pull --ff-only origin <branch>` when appropriate. |
| `non-fast-forward` on push | Remote has commits missing from local history | Fetch, compare commits, perform approved merge/rebase, test, then push again. |
| `git pull --ff-only` fails | Diverged history | Stop, read the log, and choose a valid strategy; do not reset/force to hide errors. |
| `Permission denied (publickey)` | Wrong SSH key, missing account/permissions | Check URL, SSH config/credentials, and Bitbucket permissions. |
| `403` or `repository not found` | Wrong workspace/slug or unauthorized account | Cross-check Clone button and repo permissions; do not guess URLs. |
| Push to `main` blocked | Branch restrictions/merge checks or missing permissions | Push to a feature branch and open a PR. |
| `remote origin already exists` | Repo already has remote `origin` | Check `git remote -v`; edit URL only intentionally. |
| `fatal: couldn't find remote ref main` | Remote uses a different main branch name or lacks the branch | Run `git remote show origin` and `git branch -a`. |
| `branch ... already exists` | Local branch name collision | `git switch <branch>` or choose another name; do not delete branches just to recreate them. |
| `upstream/main` does not exist | Upstream remote not added/fetched or different branch name | Check `git remote -v`, fetch, and confirm original repo's default branch. |
| `git push` updates wrong repo | Local remote URL points to fork or another repo | Check `git remote -v` before pushing, especially in fork workflows. |
| `[gone]` in `git branch -vv` | Tracked remote branch was deleted | Inspect PR and remote branches; clean up local or re-track deliberately. |
| Merge/rebase conflicts | Both sides edited the same code region | Inspect `git status`, resolve, test, and use matching continue/abort commands. |

### 12.1. Safe Diagnostic Command Set

```bash
git status -sb
git remote -v
git branch -vv
git fetch origin
git remote show origin
git log --oneline --graph --decorate --all -15
```

In fork workflows, also verify `git remote -v` and run `git fetch upstream` if that remote is configured. `status`, `remote`, `branch`, and `log` are read-only observations; `fetch` updates remote-tracking data without auto-merging code.

### 12.2. Avoiding Mistakes with Uncommitted Changes

If `git status` shows modified files, **do not switch branches/merge/rebase mechanically**. Either finish the current commit or temporarily stash if you understand how to restore it:

```bash
git status
git stash push -m "wip before sync"
# After syncing completes:
git stash list
git stash apply
```

By default, `git stash push` may **exclude untracked files**; check beforehand. `git stash apply` keeps the stash entry so you can verify restoration, which may still raise conflicts; do not run `git stash drop` until restoration is verified. Stashes do not replace backups of critical work.

## 13. Case Study: Two Developers Editing `checkout-api` Together

### Context

The Commerce team manages private Bitbucket repository `acme-engineering/checkout-api`. `main` is protected; every change needs a PR and a green pipeline. An and Bình work together on feature branch `feature/cart-validation` to implement item quantity validation.

**Initial state:**

1. An creates the local feature branch and pushes via `git push -u origin feature/cart-validation`.
2. Bình fetches and checks out a branch tracking `origin/feature/cart-validation`.
3. Bình commits a unit test and pushes; the remote branch now has a commit An lacks locally.
4. An creates another commit fixing validation locally and tries `git push`.

Git rejects with **non-fast-forward** because Bình pushed changes to the remote.

### Recommended Resolution

An runs:

```bash
git status -sb
git fetch origin
git log --oneline --left-right --graph \
  origin/feature/cart-validation...feature/cart-validation

git switch feature/cart-validation
git merge origin/feature/cart-validation
```

If conflicts arise, An resolves the logic properly, runs unit tests, completes the merge, then:

```bash
git push
```

Next, the team creates/updates the PR into `main`, reviews the diff, and checks Bitbucket Pipelines status. If `main` also gained commits, An considers merging `origin/main` into the feature branch and re-testing per workflow.

**Lesson:** A rejected push can be **a history protection mechanism**. Use fetch to see new commits, integrate your teammate's work, and then push; never force-push to "win" against the remote. Tracking branches and PR permissions let teams collaborate on one change without losing commits.

## 14. Practice Exercise

**Context:** You have an authorized Bitbucket sandbox repository `git-sync-lab` in your workspace. The repository has `main`, a README, and permission to create feature branches. This exercise does not require admin rights.

### Part A — Create, Push, and Track a Branch

1. Clone the repo, check `git remote -v` and `git branch -vv`.
2. Fetch and update local `main` via `git pull --ff-only`.
3. Create branch `feature/sync-practice` and file `sync-practice.md` describing its purpose.
4. Stage, inspect diff, commit, and push via `git push -u origin feature/sync-practice`.
5. Run `git branch -vv` and `git ls-remote --heads origin feature/sync-practice`.
6. Open the Branches page on Bitbucket; verify the commit SHA.

### Part B — Sync Changes from Remote

1. Have an authorized instructor/teammate add a commit to the **test branch** (or use a second clone of your own in the sandbox).
2. In the first clone, run `git fetch origin` and compare the local branch with the remote-tracking branch.
3. If local has no unique commits, run `git pull --ff-only` to sync.
4. If both sides have commits, map the commits and perform a **merge** per lab policy; check for conflicts and run appropriate tests.
5. Push again and verify commits from both sides appear on Bitbucket.

### Part C — Simulate a Fork (if Workspace Allows)

1. Create a demo fork from the original repo in an authorized sandbox workspace.
2. Clone the fork as `origin` and add the original repo as `upstream`.
3. Run `git remote -v`, `git fetch upstream`, and verify `upstream/main`.
4. Sync local `main` via `git merge --ff-only upstream/main`, then push to `origin/main` if permissions allow.
5. Create a feature branch, push to the fork, and specify **source/destination repo + branch** when opening a PR.

If your organization prohibits forking code, simulate the two remotes via a diagram and describe the commands you would execute on authorized resources. Never create public repos containing internal code for exercises.

### Part D — Analyze an Error

Suppose after pushing, Git reports:

```text
! [rejected] feature/sync-practice -> feature/sync-practice (non-fast-forward)
```

Write a resolution procedure covering: verifying URL and branch, fetching, inspecting new commits, choosing appropriate merge/rebase, resolving conflicts, running tests, and pushing again. Explain why force-pushing must not be the default.

### Acceptance Criteria

| Criterion | Evidence of completion |
| --- | --- |
| Right repository | `git remote -v` matches workspace and sandbox repo. |
| Push and tracking | Feature branch exists on Bitbucket; `git branch -vv` shows the right upstream branch. |
| Fetch/pull understanding | Distinguishes fetch updating refs only vs. pull integrating into the current branch. |
| History sync | Explains ahead/behind and resolves non-fast-forward without losing commits. |
| Fork sync | Distinguishes `origin` (fork) vs. `upstream` (original repo) and pushes to the right place. |
| PR workflow | Picks right source/destination, checks reviewers and CI per policy. |
| Security | No pushed tokens/secrets, no bypassing branch restrictions, no unauthorized force-push. |

## 15. Self-Check Questions

**1. How does `git push -u origin feature/x` differ from `git push origin feature/x`?**  
Both attempt to push the branch to the remote; `-u` also configures upstream tracking for the local branch upon success.

**2. Does `origin/feature/x` reside on the Bitbucket server?**  
The name `origin/feature/x` is a **locally stored remote-tracking ref**, reflecting the `feature/x` branch on remote `origin` as of the last update.

**3. After `git fetch origin`, does your working branch already contain new commits from `origin/main`?**  
Not necessarily. Fetch downloads info and updates remote-tracking refs without auto-merging into the checked-out branch.

**4. Does running `git pull --ff-only` while on `feature/x` update from `main`?**  
No. When an upstream is configured, it updates the current branch from its own **upstream branch**, not `main` by default.

**5. Why might `git status -sb` show `ahead 2, behind 1`?**  
Because local and upstream-tracking branches diverged; each side holds commits the other lacks. Fetch first to ensure the remote-tracking ref is current before comparing.

**6. When should merge be used instead of rebase?**  
When the branch is shared by multiple people or when shared commit SHAs must be preserved; merge is usually safer for public/shared history.

**7. Why does `--force-with-lease` still require caution?**  
Because it still rewrites remote history. Its checks reduce risk but do not guarantee teammates are unaffected, especially if remote-tracking info was updated unexpectedly.

**8. In a fork workflow, should pushes go to `origin` or `upstream`?**  
Normally to **`origin` (your fork)**, followed by a PR to `upstream` (original repo); verify actual URLs and permissions.

**9. Does `git fetch --prune origin` delete branches on Bitbucket?**  
No. It cleans up local remote-tracking refs that no longer exist on the remote.

**10. Does a successful push mean the PR is merged and code is deployed?**  
No. Pushing only updates the remote branch; PRs, reviews, merge checks, pipelines, and deployments are separate steps requiring their own conditions.

**11. Should a non-fast-forward error be resolved with `git push --force`?**  
No. First fetch, compare commits, and integrate changes in a controlled way; force-pushing risks overwriting teammates' history.

**12. Why check `git remote -v` before pushing in a forked repo?**  
Because remote names are local config only; `origin` could point to a fork or a different repo. Pushing to the wrong target can expose code or violate review workflows.

## Summary

**Pushing branches** sends local commits to Bitbucket, while **tracking** tells Git which remote branch pairs with a local branch for syncing. `git fetch` updates remote-tracking data, `git pull --ff-only` fast-forwards along the upstream only, and merge/rebase integrates changes per team strategy. When facing divergence or non-fast-forward errors, read history before acting and prioritize preserving teammates' commits. In a **fork** workflow, clearly distinguish `origin` (fork) and `upstream` (original repository), sync from the original while pushing where you have permission, and open PRs to the right target. These operations underpin safe Git collaboration with branch restrictions, code reviews, Bitbucket Pipelines, and DevOps releases.
