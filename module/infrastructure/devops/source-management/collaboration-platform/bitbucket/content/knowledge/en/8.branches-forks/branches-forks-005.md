# Distinguishing In-Repository Branches and Independent Forks

## 1. Lesson Objectives

In Bitbucket Cloud, development teams collaborate through workspaces, Git repositories, branches, pull requests (PRs), and code reviews. When you need to work on a feature, you can create a **branch inside the active repository** or create a **fork**, a new repository based on the original repository. Both enable isolated development before submitting a PR, yet they differ in where code lives, access permissions, synchronization methods, and security responsibilities.

After completing this lesson in the **Branches and Forks** chapter, you will:

- Distinguish **branch**, **fork**, and **clone** by Git structure and repository address.
- Choose between a branch and a fork based on granted permissions, collaboration rules, and workspace policy.
- Create branches and forks in Bitbucket Cloud; recognize the **same-workspace restriction for new forks starting in 2026**.
- Use `origin` and `upstream` to work with a fork and sync updates from the original repository.
- Create PRs with the right **source repository/branch** and **destination repository/branch**.
- Understand impacts on branch restrictions, merge checks, Bitbucket Pipelines, webhooks, runners, and security.
- Diagnose common errors involving push permissions, fork synchronization, and PR creation.

> **Scope and timing:** This lesson uses **Bitbucket Cloud**, updated for **December 2026**. Effective **01/07/2026**, Bitbucket Cloud restricts **new forks to the same workspace as the parent repository**. Older documentation showing how to fork into another personal workspace may be outdated. Bitbucket Data Center has its own policies and interface.

## 2. What Are Branch, Fork, and Clone Really?

### 2.1. Branch: A Branch Within the Same Repository

A **branch** is a Git reference pointing to a commit inside **the same repository**. Branches share the Git object store and related history, yet can evolve along separate chains of commits.

For example, repository `nhom-san-pham/api-service` has three branches:

```text
Repository: nhom-san-pham/api-service

        A---B---C  main
             \
              D---E  feature/login
               \
                F  feature/login-tests   (illustrating branched paths)

All branches belong to the SAME repository:
  bitbucket.org/nhom-san-pham/api-service
```

A `feature/login` branch can start from commit B and hold commits D and E that `main` does not have. When you push `feature/login`, Git updates that branch reference **inside the original repository**. Therefore, pushing depends on **Write** permission on the repository and applicable **branch restrictions**.

Creating a local branch with `git switch -c feature/login` does not require Write permission on Bitbucket. However, for the branch to appear on the server, you need `git push` and appropriate permissions.

### 2.2. Fork: Another Repository Created from the Original Repository

A **fork** is a **separate repository on Bitbucket**, created from a parent/upstream repository at a point in time. Initially, the fork carries the Git data and history of the parent repository, including the branches copied by the fork, after which each repository can receive independent commits, branches, and settings. Bitbucket Cloud maintains the **fork–parent relationship** to support PRs and management.

```text
Original repository (parent):
  nhom-san-pham/api-service
      main            A---B---C
      release/2.0          \---R

                  Fork in the SAME workspace
                             |
                             v
Fork repository:
  nhom-san-pham/api-service-lab
      main            A---B---C
                             \
      feature/cache           D---E

Two DIFFERENT Git repositories, able to evolve independently.
```

Illustrative URLs:

- Parent: `https://bitbucket.org/nhom-san-pham/api-service`
- Fork: `https://bitbucket.org/nhom-san-pham/api-service-lab`

A fork has its own name, URL, access settings, branches, Git activity, and governance workflow. **Deleting the parent repository does not automatically delete all data in the fork.** However, the fork–parent relationship and ability to create PRs can change if a repository is moved, detached, or deleted.

### 2.3. Clone Is Not Forking on Bitbucket

`git clone` copies a repository to your **local machine** for you to work on. The clone has a Git remote pointing to the repository you cloned, but **does not create a new repository on Bitbucket Cloud**. Conversely, **Fork this repository** creates a new repository **on the Bitbucket server**; afterward, you normally `git clone` the fork to your machine.

| Action | New object | Where it lives |
| --- | --- | --- |
| `git switch -c feature/login` | New local branch | Git repository on your machine |
| `git push origin feature/login` | Remote branch (or updates existing branch) | Repository pointed to by remote `origin` |
| **Fork this repository** | New Bitbucket repository linked to parent | Bitbucket Cloud, in the parent's workspace |
| `git clone <url>` | Local Git copy | User's machine / CI |

**Quick check:** Same repository URL with two branch names → **branch workflow**. Two distinct repository URLs/slugs with a parent–fork relationship → **fork workflow**.

## 3. Comparison Table: Branch vs. Fork

| Criterion | Branch in original repository | Independent fork |
| --- | --- | --- |
| Code containment | Same repository as `main` and other branches | Separate repository copied from parent |
| Bitbucket address | Same repository URL; different branch name | New repository URL/slug |
| Permission to view code | Read access on private repo | Access to parent to fork when permitted, and access to fork to read |
| Permission to push work | Write on original repository, plus branch restrictions | Write on the **fork**; does not automatically require Write on parent to push to fork |
| Permissions and config | Uses permissions, hooks, webhooks, Pipelines, and settings of original repo | Has its own repository config; some user/group permissions may be **inherited at creation** |
| Updating from parent's `main` | Fetch/pull/merge/rebase directly within the same repo | Needs syncing from parent to fork when parent changes |
| Typical PR | Source and destination are **two branches in the same repo** | Source is a branch of the **fork**; destination is a branch of the **parent** |
| Branch restrictions and merge checks on merge | Applied on destination branch per config | **Parent/destination** rules still apply to the PR when creation is permitted |
| Long-term independence | Branch is part of the original repository | Fork can continue evolving separately |
| Management overhead | Light: mainly creating/deleting branches | Requires managing an extra repository, access, CI, secrets, and syncing |
| When to prefer | Internal team with Write access and unified PR workflow | Independent experimentation, large changes, or needing separate repository boundaries |

**Isolating code does not necessarily require a fork.** Branches isolate development by commit while retaining the shared repository's reviews, branch restrictions, merge checks, and Bitbucket Pipelines.

## 4. Choosing Branch or Fork in Practice

Answer four questions: **Who owns the repository? Where do you have Write permission? What review process does the team require? What does the forking policy allow?**

| Scenario | Suitable approach | Reason |
| --- | --- | --- |
| Backend team member has Write on `api-service`, needs a small bugfix | **Branch** `bugfix/...` in original repo | Shared PR and CI; no second repository to manage |
| Whole team develops a feature with `feature/*` naming and mandatory review | **Branch** in original repo | Easier collaboration, branch permissions, and merge control |
| Team wants to test a major refactor in a separate experimental repository | **Fork** if policy allows | Separate repository boundary; requires auditing permissions and syncing |
| Member has only Read on parent but is permitted to create a same-workspace fork | **Fork** (if authorized to create repos in workspace and policy permits) | Has Write on fork without needing Write on parent |
| External contributor lacks permission to create repos in parent workspace | **Discuss permitted workflow** | Bitbucket Cloud no longer allows creating forks into another workspace; can use patches or admin-approved access grants |
| Need to get code into protected `main` | **PR** from valid branch or fork | Merging still follows branch restrictions, reviews, and merge checks on destination |

Never fork a repository containing secrets, customer data, or sensitive code merely because the action is easy. Read access lets you retrieve code, yet **internal policy** and forking policy govern creating server-side repository copies.

## 5. Workflow A: Developing on an In-Repository Branch

### 5.1. Creating a Branch via UI

1. Open repository `nhom-san-pham/api-service`.
2. Select **Create → Branch**.
3. Select branch type (if the repository uses a branching model) and enter a name, e.g., `feature/login`.
4. Choose the right base branch or commit; confirm branch creation.
5. Work locally and push to the new branch.

A branching model can define conventions like `feature/`, `bugfix/`, `release/`, and `hotfix/`. Naming conventions clarify management, **they do not replace branch restrictions**.

### 5.2. Creating a Branch via Git CLI

Assume you cloned the repository, have Write permission, and are allowed to push to `feature/*`:

```bash
# Inside the clone directory of the original repository:
git fetch origin
git switch main
git pull --ff-only origin main

# Create feature branch from current main:
git switch -c feature/login

# Edit code in editor, then inspect change scope:
git status
git diff

# Commit verified changes:
git add src
git commit -m "feat: add login validation"

# Push feature branch to original repository:
git push -u origin feature/login
```

If `git pull --ff-only` fails, the local branch diverged; inspect history before merging/rebasing. Never run `git reset --hard` over unsaved code to bypass errors.

### 5.3. Opening a Pull Request in the Same Repository

In Bitbucket, select **Create → Pull request**, and verify:

- **Source repository:** `nhom-san-pham/api-service`; **source branch:** `feature/login`.
- **Destination repository:** `nhom-san-pham/api-service`; **destination branch:** `main` or the team's integration branch.

Add a description, work item link, and reviewers; wait for code review and Bitbucket Pipelines. Users with merge rights must still satisfy mandatory merge checks per config. After merging, the team can delete the remote branch if appropriate; this does not automatically delete members' local branches.

### 5.4. Permission Checkpoints

You can clone with Read permission yet be **unable to push branches** to the original repository; creating a local branch grants no Write permission on the server. Even with Write access, branch restrictions can still block direct pushes to `main` or require merging via PR.

## 6. Workflow B: Creating an Independent Fork and Submitting a PR to Parent

### 6.1. Check Fork Policy Before Creating

In Bitbucket Cloud today, new forks **can only be created within the workspace containing the parent repository**. Users need repository access and permission to create repositories in the allowed location. Parent admins can select:

- **Allow forks:** Allows forks within platform and workspace limits.
- **Allow only private forks:** New forks must be private.
- **No forks:** Disallows creating forks from this repository.

**Workspace policy takes precedence** over repository settings. Do not infer that a "public repo" can be forked into another workspace: the same-workspace limit took effect in 2026.

Forks typically **default to the same public/private level** as the parent and can **inherit user/group permissions** at creation; read **Access level** and **Permissions** carefully in the dialog. Never assume a fork is automatically visible only to you. For internal source code, unless public release is authorized, keep forks private and audit inherited permission groups.

### 6.2. Creating a Fork in Bitbucket

1. Open the original repository and select **More options (…) → Fork this repository**.
2. Select the right **workspace**: in current Bitbucket Cloud, it must be the parent's workspace.
3. Choose an authorized project to hold the repo and give the fork a meaningful name, e.g., `api-service-lab`.
4. Check **Access level**, **Permissions**, description, and forking options for the new fork.
5. Select **Fork repository**. Bitbucket opens the Source page of the **fork repository**.

If **Fork this repository** is missing, check permissions, forking policy, and workspace limits; do not try to work around policy using another workspace.

### 6.3. Cloning the Fork and Configuring Parent as `upstream`

In this example:

- `origin` points to the **fork** where you can push.
- `upstream` points to the **parent** to fetch official updates.

```bash
# Clone valid HTTPS/SSH URL from the fork page:
git clone git@bitbucket.org:nhom-san-pham/api-service-lab.git
cd api-service-lab

# Verify 'origin' points to the fork:
git remote -v

# Add parent as 'upstream'; this edits local config only:
git remote add upstream git@bitbucket.org:nhom-san-pham/api-service.git
git remote -v

# Fetch commits/branches from parent locally, do not push:
git fetch upstream
```

The name `upstream` is merely a **Git convention**, not a permission automatically granted by Bitbucket. When a fork is created on Bitbucket, the parent–fork relationship is tracked separately by the service; running `git remote add upstream` makes CLI workflows convenient.

### 6.4. Creating a Branch in the Fork and Pushing

```bash
# Create feature branch from newly fetched parent's main:
git switch -c feature/cache upstream/main

# Edit appropriate files, then inspect and commit.
git status
git diff
git add src
git commit -m "feat: improve cache behavior"

# Push to the fork, NOT to the parent:
git push -u origin feature/cache
```

In this command, only `origin` receives the new branch. Parent `nhom-san-pham/api-service` remains untouched when you push to the fork.

### 6.5. Creating a Pull Request from Fork to Parent

In the fork, choose to create a pull request (or visit the PR page Bitbucket provides). Verify **all four fields**:

| Field | Illustrative value |
| --- | --- |
| Source repository | `nhom-san-pham/api-service-lab` (**fork**) |
| Source branch | `feature/cache` |
| Destination repository | `nhom-san-pham/api-service` (**parent**) |
| Destination branch | `main` or target branch per team process |

Reviewers and merge-authorized members on the **parent** evaluate the changes; pushing to the fork does not put code in the parent. The PR must satisfy merge permissions, branch restrictions, and merge checks of the destination branch.

**Note on cross-workspace changes from 2026:** Older forks in other workspaces may have been **detached** from their parent starting 01/07/2026. Cross-workspace PRs **created beforehand** can still be viewed/merged, but **new cross-workspace PRs cannot be created from fork to parent once the relationship is detached**. Forks and parents in the **same workspace** continue to support PRs under current policy.

## 7. Syncing Changes from Parent to Fork

After creating a fork, new commits on the parent **do not automatically sync into every branch of the fork**. Bitbucket Cloud may display that the fork is behind and show a **Sync** button in the UI, or you can sync via Git CLI.

### 7.1. Fast-Forward Sync of the Fork's `main` Branch

Run inside the fork clone:

```bash
# Confirm right remotes:
git remote -v

# Fetch latest parent commits:
git fetch upstream

# Switch to local main:
git switch main

# Accept update only if local main has not diverged:
git merge --ff-only upstream/main

# Push updated main to the fork:
git push origin main
```

This workflow applies when the fork's `main` has no unique commits causing divergence. If `--ff-only` fails, **stop and compare history**; never force-push to overwrite others' changes.

### 7.2. When Branches Have Diverged

If the fork has unique commits on `main` or a feature branch based on an older base, two options are:

- **Merge:** `git merge upstream/main` into the active branch, creating a merge commit if needed; preserves published commit history.
- **Rebase:** `git rebase upstream/main` to rewrite the commit chain onto the new base; changes commit hashes and requires caution if others already use the branch.

Example with a feature branch still in development:

```bash
git fetch upstream
git switch feature/cache
git merge upstream/main

# Resolve conflicts if any, run tests, then push to fork:
git status
git push origin feature/cache
```

Run `git push` only after merges/conflicts are resolved and appropriately tested. With rebase, **never force-push a shared branch** without agreement from teammates; rewriting history can break review threads and cause conflicts.

## 8. Permissions, Security, and CI: Key Differences to Remember

### 8.1. A Fork Is a Separate Repository, Not Automatically Private

A fork can receive **user/group permissions** inherited at creation depending on dialog selections. Therefore:

- Check access permissions **on the fork** immediately after creation.
- Check the **public/private** level and visibility-change permissions allowed by the parent.
- Check branch restrictions and merge checks **on the fork repo** if others also work in the fork.
- For merging into the parent, **parent/destination** rules decide who can merge and which checks must pass.
- Review ownership of webhooks, Pipelines, runners, and secret variables for **each repository**—do not assume these configurations copy over verbatim on fork.

Branches in the same repository share the security settings, permissions, and policies of the shared repository. A fork is governed as an independent repository and must be audited before running automations or sharing code.

### 8.2. Branch and Fork Pipelines Are Not Identical

In a shared repository, pushing a branch or opening a PR can trigger `branches`, `default`, or `pull-requests` configurations in `bitbucket-pipelines.yml` per configured triggers.

**Bitbucket Cloud does not automatically trigger pull-request pipelines for PRs whose source is a forked repository** according to *Pipeline start conditions* documentation. Therefore, when using a fork, do not assume every check behaves identically to an internal branch PR. Check the build status on the destination PR, test execution paths per team workflow, and required merge checks. Never grant unverified fork code access to the parent's secured variables or runners.

### 8.3. Separate Repository Does Not Bypass Controls

Having Write on a fork **does not grant push or merge permission on the parent**. The parent still enforces repository permissions, branch restrictions, and merge checks. If an account only has Read on the parent, pushing successfully to a fork **grants no Write access on the parent**.

For private repos, organizational rules on forking, code storage, and data residency remain in force; never create public copies. Conversely, public repos can be cloned for reading, yet fork contributions still face Bitbucket Cloud's current same-workspace limitation.

## 9. Common Errors and Resolutions

| Symptom | What to check | Resolution |
| --- | --- | --- |
| Can create local branch but push to original repo fails | Missing Write, wrong credentials, or branch restrictions | Check `git remote -v`, repository permissions, and branch rules. |
| **Fork this repository** is missing | Parent set **No forks**, workspace policy, or missing repo-creation permission | Ask admin about forking policy and permissions; use permitted branch/patch workflow. |
| Want to fork into another personal workspace but no option | Effective 01/07/2026, Bitbucket Cloud limits **new forks to the same workspace** | Pick parent's workspace if authorized or arrange another contribution path. |
| New fork is visible to others even though you thought it was private | Fork inherited user/group permissions or was created public | Check **Permissions** and **Access level**; adjust per approved policy. |
| Pushed code yet parent did not change | Pushed to fork's `origin` | Create PR with destination set to parent; await approved merge. |
| PR created backwards targeting the fork | Wrong source/destination repository or branch selected | Verify all four PR fields before creating; edit or recreate PR in right direction. |
| Fork lacks latest parent commits | Not synced or local hasn't fetched `upstream` | Check `git remote -v`, fetch upstream, and merge/sync properly. |
| `fatal: 'upstream' does not appear to be a git repository` | Remote not declared, wrong parent URL, or missing Read permission | Check `git remote -v` and URL/permission; add/fix remote per your access. |
| `git merge --ff-only` fails | Local branch diverged | Run `git log --oneline --graph --all`, consider controlled merge/rebase. |
| Cannot open cross-workspace PR from old fork | Fork–parent relationship detached in the 2026 change | Do not assume it's an account bug; check Atlassian notices and switch to same-workspace/patch workflow. |
| PR from fork doesn't run PR pipeline as expected | Fork-origin PRs do not auto-trigger `pull-requests` pipelines | Check pipeline start conditions and team-supported CI workflow; do not bypass merge checks. |
| Pull request blocked from merging despite branch/fork | Missing merge permission, reviews, or failed build | Inspect **destination** branch restrictions and merge checks; complete review/CI. |

When reporting issues, include the workspace and slug of **parent** and fork (if applicable), source/destination branches, PR path, remote names (never include tokens), redacted error messages, and steps tried. Never paste SSH private keys, API tokens, passwords, or secured variables into logs or tickets.

## 10. Practice Exercise: Two Ways to Contribute to the Same Project

**Context:** Workspace `nhom-san-pham` has private repo `api-service` with `main` protected. Linh has Write on the repo; Quân only has Read on the repo, yet has permission to create repositories in the workspace and the parent allows private forks.

### Part A — Linh Uses a Branch

1. Linh clones the original repo, fetches `main`, and creates `feature/logging`.
2. Linh makes a small change, commits, and pushes to the original repo (only where branch restrictions allow).
3. Linh opens PR `api-service:feature/logging` → `api-service:main`.
4. Reviewers inspect the diff, Bitbucket Pipelines runs per config, and someone with merge permission resolves merge checks.

**Expected outcome:** Only one Bitbucket repository, with one added branch and one PR inside the same repo.

### Part B — Quân Uses a Fork

1. Quân confirms parent allows forking and repo creation in the **same workspace**.
2. Quân creates private fork `api-service-lab` and reviews Permissions to avoid over-sharing.
3. Quân clones the fork and adds `upstream` pointing to `api-service`.
4. Quân creates `feature/cache`, edits code, and pushes to the **fork**.
5. Quân creates PR `api-service-lab:feature/cache` → `api-service:main`, if system and permissions permit.
6. When parent changes, Quân runs `git fetch upstream` and syncs the relevant branch; note CI for fork PRs may differ from branch PRs.

**Expected outcome:** Two repositories with different URLs; changes stay in the fork until the PR merges into the parent.

### Post-Practice Self-Fill Table

| Question | Branch | Fork |
| --- | --- | --- |
| Was an additional Bitbucket repository created? | ... | ... |
| Where does the clone's `origin` point? | ... | ... |
| Pushing a feature requires Write on which repository? | ... | ... |
| What are the PR source and destination? | ... | ... |
| When parent updates, do you need to sync into your workspace? | ... | ... |
| Which repository enforces merge checks when merging to parent's `main`? | ... | ... |

**Guided answer:** Branch creates no new repo, `origin` points to the original repo, and Write is needed on the original repo; fork creates a new repo, `origin` points to the fork, and Write is needed on the fork. Both may need base updates; specifically, a fork requires syncing data from parent to fork repository. Merge checks for destination `main` are enforced on the **parent**.

### Self-Check Questions

1. Is a branch a separate repository on Bitbucket?
2. Does a local `git clone` automatically create a fork on the server?
3. Starting July 2026, in which workspaces does Bitbucket Cloud allow creating new forks?
4. Why can someone with only Read on the parent still push to their own fork if validly forked?
5. When using a fork, which two repositories should `origin` and `upstream` point to?
6. Why doesn't pushing to a fork change the parent's `main`?
7. Do PRs from forks always trigger identically to internal PR `pull-requests` pipelines?
8. When a PR is blocked from merging, which repo's branch restrictions and merge checks must be inspected?

## 11. Completion Checklist

- [ ] I distinguish branch, fork, and clone by repository address and storage scope.
- [ ] I understand a branch uses the shared repository, while a fork is a different repository with a parent relationship.
- [ ] I know when to choose a branch for internal workflows with Write, vs. a fork when a separate repository is needed and policy permits.
- [ ] I know the **same-workspace limit for new forks effective 01/07/2026** in Bitbucket Cloud.
- [ ] I know to check forking policy, Access level, and Permissions before creating a fork.
- [ ] I can create branches and understand push permissions to the original repo.
- [ ] I know how to configure `origin` as fork, `upstream` as parent, and sync via `fetch/merge`.
- [ ] I verify all four fields—source/destination repository and branch—when creating a PR.
- [ ] I know PRs from forks have Pipelines limitations and still require destination reviews and merge checks.
- [ ] I do not force-push, expose private code publicly, or bypass permissions/CI for experiments.

Both branches and forks support team development. Choosing the right model reduces admin overhead, ensures permissions are granted in the right place, and keeps code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners within agreed security boundaries.

## Official References

- [Branch or fork your repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/)
- [Fork a repository — Atlassian Support, 2026 policy update](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/)
- [Create and push a branch — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Branch a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/)
- [Set repository privacy and forking options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/)
- [Create a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/)
- [How to auto sync forked repositories in Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-auto-sync-forked-repositories-in-bitbucket-cloud/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Deprecation of Forked Repositories Outside the Parent Workspace — Atlassian Community](https://community.atlassian.com/forums/discussion/3155743/deprecation-of-forked-repositories-outside-the-parent-workspace)
