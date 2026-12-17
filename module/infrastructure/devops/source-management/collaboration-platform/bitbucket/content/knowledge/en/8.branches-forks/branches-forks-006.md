# Creating a Fork and Defining the `origin` vs. `upstream` Relationship

## Objectives and Context

In the **Branches and Forks** chapter of the **COLLABORATION_BITBUCKET** module, a team can organize development collaboration using branches inside the same repository or using **forks**. Forks are useful when you want a separate repository to experiment, prepare changes, and submit a **pull request (PR)** to the original repository. Fork usage must align with the team's workspace, access permissions, security policies, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and release workflows.

After this lesson, you will be able to:

1. Distinguish **fork on Bitbucket**, **local clone**, **branch**, and **Git remote**.
2. Create a fork in Bitbucket Cloud, checking workspace, project, privacy, inherited permissions, and forking policy.
3. Correctly identify `origin` (the cloned repository, usually the **fork**) and `upstream` (the **original** repository you add manually in Git).
4. Use `fetch`, `merge --ff-only`, and `push` to update a fork safely without accidentally writing to the original repository.
5. Create change branches on the fork and open PRs from **fork/feature** to **original repository/destination branch**.
6. Explain the difference between a remote named `upstream` and an **upstream tracking branch** in Git, and troubleshoot common errors.

> **Scope:** Instructions illustrate **Bitbucket Cloud** at https://bitbucket.org. Bitbucket Data Center has its own policies and UI. Workspace/repository names in this lesson are hypothetical. Only create forks or push commits on resources where you are authorized.

> **Service change to know:** Effective **01/07/2026**, Bitbucket Cloud no longer supports **creating new forks into another workspace**. New forks must be created **within the same workspace as the parent repository**. Parent–child links of legacy cross-workspace forks have been severed; previously created cross-workspace PRs can still be viewed and merged, but new cross-workspace PRs cannot be created after the link is severed. This product rule must be evaluated alongside repository creation permissions and forking policy. Source: [Atlassian – Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/).

## 1. Understanding Fork, Clone, Branch, and Remote

### 1.1. Four Distinct Concepts

| Concept | Where it lives | Primary purpose | Impact on original repository |
| --- | --- | --- | --- |
| **Branch** | Inside one Git repository | Develop a separate line of changes | Affects the original branch only when merged or written to directly |
| **Fork** | A separate repository on Bitbucket Cloud linked to a parent repository | Separate storage for branches/commits, manage permissions and PRs | Does not auto-update parent; requires PR and merge |
| **Clone** | Local Git copy on a laptop/build machine | Edit, test, and commit locally | Does not send changes automatically; requires push |
| **Git remote** | Configuration in `.git/config` of **one local clone** | Short alias for a remote repository address | Does not create forks, grant permissions, or alter parent–child links |

**Common confusion:** Selecting **Fork this repository** creates a new Bitbucket repository. Running `git clone` creates a repository **on your local machine**. Running `git remote add upstream ...` merely adds a **local remote address**, without registering any new fork relationship with Bitbucket.

In many workflows, Bitbucket stores the **parent → fork** link on the website to support PRs; meanwhile, the developer names **`origin` and `upstream` in local Git**. These two layers serve related purposes yet **are not the same configuration object**.

### 1.2. Running Example

Suppose the team has an original repository:

~~~text
Workspace:   team-platform
Project:     BACKEND
Repository:  orders-api
HTTPS URL:   https://bitbucket.org/team-platform/orders-api.git
Main branch: main
~~~

Minh wants to experiment with improving retry handling but does not yet have write permission on the original repository. Provided administrators allow it, Minh creates a fork **in the same workspace**:

~~~text
Workspace:  team-platform
Project:    EXPERIMENTS
Fork name:  orders-api-minh-fork
HTTPS URL:  https://bitbucket.org/team-platform/orders-api-minh-fork.git
~~~

Minh then clones the fork locally. Two-layer relationship diagram:

~~~mermaid
flowchart TB
  A["Bitbucket: parent repository<br/>team-platform/orders-api"] -->|"Fork relationship managed by Bitbucket"| B["Bitbucket: fork repository<br/>team-platform/orders-api-minh-fork"]
  A -->|"PR target when contributing back"| E["Pull request into parent/main"]
  B -->|"PR source: feature branch"| E
  C["Local Git clone of fork"] -->|"remote origin: fetch/push"| B
  C -->|"remote upstream: fetch"| A
~~~

Read the diagram in two sentences:

- **On Bitbucket:** `orders-api-minh-fork` is a fork with parent `orders-api`.
- **On Minh's machine:** `origin` points to the **fork**; `upstream` is a remote name Minh **intentionally created** to read updates from the **parent**.

## 2. Prerequisites for Creating a Fork on Bitbucket Cloud

Before opening the Fork dialog, verify all permissions and policies.

### 2.1. Read Access and Repository Creation Permissions

- For a **private parent repository**, you must have valid read access to view contents; Read permission alone does not guarantee permission to fork.
- You need permission to **create repositories/forks in the parent's workspace** per current roles and policies.
- If the parent sets **No forks**, forking via Bitbucket is disallowed. If set to **Allow only private forks**, the fork must be private.
- If the workspace/project has privacy or forking restrictions, higher-level rules still apply.
- **Starting 01/07/2026**, choosing a workspace different from the parent is no longer a supported path for new forks.

### 2.2. Distinguishing the Three Forking Options

| Repository option | Meaning | Remember when creating a fork |
| --- | --- | --- |
| **Allow forks** | Permits forks; within policy scope, forks may be public | Currently, new forks must still reside in the **same workspace** as the parent |
| **Allow only private forks** | Permits forks, private only | Cannot change fork to public against parent policy |
| **No forks** | Disallows using the Fork feature | Can choose a branch workflow if granted Write |

Per [Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/), the forking dropdown applies to **private** repositories; for public repositories, anyone can read public code, so never treat the Fork button as an information-protection control. Source read access, fork permission, repository creation permission, and write access are distinct constraints.

### 2.3. Forks Have Independent Access Rights and May Inherit Permissions

In the Fork dialog, Bitbucket provides **Access level** and **Permissions** options. Per Atlassian documentation, a fork may default to the original repository's public/private level and user/group permission list; the fork creator must **verify these** before confirming.

For internal code:

1. Prefer **Private** for the fork if the parent is private or data is not approved for public release.
2. Audit inherited user/group permissions, keeping only those who need to collaborate.
3. Never assume "your own" fork is visible only to you if permission inheritance is enabled.
4. Forks may require appropriate project permissions and count toward plan user/repository limits.
5. Never use forks to circumvent company branch, security, or code-approval policies.

> **Caution:** `No forks` does not stop someone who already has Read access from downloading code with `git clone`. For sensitive data, the primary boundary is source read permissions and data-handling rules.

## 3. Creating a Fork from the Bitbucket UI

Example in this lesson: fork `orders-api` as `orders-api-minh-fork` in workspace `team-platform`.

1. Sign in to Bitbucket Cloud with an authorized Atlassian account.
2. Open **Source** or the main page of the **original repository** `team-platform/orders-api`.
3. Select **More options (…)** in the repository corner and choose **Fork this repository**.
4. In the Fork dialog, verify **Workspace**: it must be `team-platform`—the parent's workspace.
5. Choose an authorized **Project** to hold the fork, e.g., `EXPERIMENTS`. If the project is private, ensure the fork is also private.
6. Enter a **Name** for the fork, e.g., `orders-api-minh-fork`; Bitbucket will generate a valid name/slug in the URL.
7. Inspect **Access level** and inherited **Permissions**; adjust per goal and policy.
8. Check Advanced/Forking options if shown; avoid accidentally opening forking to others or making contents public.
9. Select **Fork repository** and check the **Source** page of the newly created repository.
10. Confirm it is the **fork**, not the original repository, by checking the name and parent link shown on Bitbucket.

Expected result:

~~~text
Parent: team-platform/orders-api
   |
   +-- Fork: team-platform/orders-api-minh-fork

The fork repository holds history/branches as of the fork moment.
New commits on the parent will not auto-sync into the fork.
~~~

Note: button labels and **More options** placement can vary across UI updates. If **Fork this repository** is missing, check **No forks**, repo creation permissions, workspace rules, or repository type; do not create a standalone repo assuming Bitbucket will treat it as a linked fork.

### 3.1. Why Not Fork into a Personal Workspace?

Previously, many workflows kept each developer's fork in a personal workspace. Per official announcement, Bitbucket Cloud **ended new cross-workspace forks on 01/07/2026** and severed parent–fork links for legacy cross-workspace forks. Organizations using that model must transition to supported approaches:

- **Branches in the original repository** when developers have Write access and policy allows.
- **Private forks in the same workspace** as the original repository, if authorized to create forks.
- Another admin-approved contribution workflow, such as sending patches via controlled channels for maintainers to apply.

Do not assume legacy forks in other workspaces can still submit **new PRs** to the parent once links are severed. Cross-workspace PRs created earlier can still be viewed and merged per Atlassian documentation.

## 4. Cloning the Fork and Understanding Remote `origin`

On the newly created **fork page**, select **Clone** and copy the right HTTPS or SSH URL. The example below uses HTTPS; Git must be installed and your account authorized.

~~~bash
# Run in your working directory; never put tokens in the URL.
git clone https://bitbucket.org/team-platform/orders-api-minh-fork.git
cd orders-api-minh-fork

# List remotes after cloning.
git remote -v
~~~

Illustrative output:

~~~text
origin  https://bitbucket.org/team-platform/orders-api-minh-fork.git (fetch)
origin  https://bitbucket.org/team-platform/orders-api-minh-fork.git (push)
~~~

**Why is `origin` the fork?** When running `git clone URL`, Git automatically names the remote of **the cloned URL** `origin` (unless overridden with a flag like `--origin`). Since the URL passed above belongs to the fork, `origin` points to the fork.

`origin` **is not a reserved name for the original repository**. If you clone `orders-api` directly, `origin` points to the parent. Always inspect the address before pushing:

~~~bash
git remote get-url origin
git remote get-url --push origin
git branch --show-current
git status
~~~

If a repo or branch is renamed, copy the new URL from the **Clone** button instead of guessing. Example using SSH for the same fork:

~~~bash
git clone git@bitbucket.org:team-platform/orders-api-minh-fork.git
~~~

Git HTTPS can use Git Credential Manager or scoped API tokens. Git SSH requires a registered SSH key. **Do not use legacy Bitbucket Cloud app passwords**, which were discontinued on 09/06/2026; never store tokens in URLs or shell history.

## 5. Adding `upstream` Pointing to the Original Repository

After cloning a fork, there is normally **no remote named `upstream` yet**. Add this remote manually to read new commits from the parent:

~~~bash
# Inside the local clone of the fork.
git remote add upstream https://bitbucket.org/team-platform/orders-api.git

# Verify both remotes.
git remote -v
~~~

Expected output:

~~~text
origin    https://bitbucket.org/team-platform/orders-api-minh-fork.git (fetch)
origin    https://bitbucket.org/team-platform/orders-api-minh-fork.git (push)
upstream  https://bitbucket.org/team-platform/orders-api.git (fetch)
upstream  https://bitbucket.org/team-platform/orders-api.git (push)
~~~

Although `git remote -v` displays `(push)` for `upstream`, **that does not mean you have push permission** or should push to the parent. Those lines reflect configured URLs only. The recommended collaboration pattern is:

- `git fetch upstream`: read updates from the **parent**.
- `git push origin <branch>`: send your commits to the **fork**.
- Create a PR on Bitbucket: source is the fork, destination is the parent.

### 5.1. Checking Configuration Explicitly

~~~bash
git remote
git remote get-url origin
git remote get-url upstream
git remote show origin
git remote show upstream
~~~

`git remote show` commands contact the server to inspect state, requiring network connectivity and valid read access. To check only the URLs saved in local config, the two `git remote get-url` commands suffice.

Example adding the remote via SSH:

~~~bash
git remote add upstream git@bitbucket.org:team-platform/orders-api.git
~~~

Run **only one** of the `upstream` add commands (HTTPS or SSH). If the remote already exists, Git reports `remote upstream already exists`; in that case, **check the current URL** and, only if genuinely wrong, run:

~~~bash
git remote set-url upstream https://bitbucket.org/team-platform/orders-api.git
~~~

Do not run `git remote add upstream` a second time, and do not run `git remote rename origin upstream` to "swap parents": that removes the remote name pointing to your fork and misdirects pushes.

### 5.2. Comparing Three Easily Confused Addresses

| Name / relationship | Example | Where it is created |
| --- | --- | --- |
| **Fork's parent on Bitbucket** | `team-platform/orders-api` | Managed by Bitbucket when clicking Fork |
| **Local remote `origin`** | `team-platform/orders-api-minh-fork` | Created by `git clone` when cloning the **fork** |
| **Local remote `upstream`** | `team-platform/orders-api` | Created by `git remote add upstream ...` locally |

If you open the repository on a **second machine**, `upstream` does not follow automatically: it lives in each clone's `.git/config`. Likewise, deleting the `upstream` remote locally **does not sever the parent–fork relationship** managed by Bitbucket.

## 6. Syncing New Commits from Parent to Fork

After a few days, the parent repository may have new commits on `main`. Your fork does not necessarily update automatically. Atlassian documents manual syncing and sometimes shows a **Sync** notice in the fork UI; you can also update via Git CLI to inspect exact data.

### 6.1. Step 1 — Fetch from `upstream`

~~~bash
git fetch upstream
git branch -r
~~~

Example output:

~~~text
origin/HEAD -> origin/main
origin/main
upstream/main
~~~

`git fetch upstream` downloads refs and Git objects from the parent, updating remote-tracking refs like `upstream/main`. **It does not merge into your active branch** and pushes nothing to your fork. Do not assume the default branch is always `main`: if the parent uses `master`, `develop`, or another name, substitute accordingly.

### 6.2. Step 2 — Update Local `main` When Fast-Forward Is Possible

First ensure you have **no uncommitted changes** to avoid confusing states, then:

~~~bash
git status
git switch main
git merge --ff-only upstream/main
~~~

`--ff-only` allows advancing `main` along parent history only if no merge commit or history rewrite is required. If Git reports `Not possible to fast-forward, aborting`, **the command stopped safely**: fork `main` has diverged or holds unique commits. Investigate why before picking merge/rebase per team rules; never use `reset --hard` to "force a match," which can discard unpushed commits.

If the update succeeds and you have write permission on the fork, push the updated `main` to the fork:

~~~bash
git push origin main
~~~

This command **pushes to the fork**. It creates no PR, alters nothing on `upstream/main`, and writes nothing to the original repository.

> **Common situation:** If `main` in the fork has unique commits, inspect the diff and decide whether to merge/rebase via team process. For code under review, coordinate with the branch owner before rebasing because commit hashes can change. Never force-push shared branches without agreement.

### 6.3. Step 3 — Sync a Feature Branch When Needed

Suppose you created branch `docs/add-retry-note` and want to pull in new changes from the parent:

~~~bash
git switch docs/add-retry-note
git merge upstream/main
git status
~~~

If conflicts occur, Git asks you to resolve them; inspect conflicted files, fix content, run tests, and finish the merge per Git status. This applies new parent commits onto the **local feature branch**; it neither auto-updates the fork nor creates a PR.

Once resolved and verified:

~~~bash
git push origin docs/add-retry-note
~~~

This is a **merge** example. A team may choose `git rebase upstream/main` for linear history; understand that rebase rewrites feature branch commits and affects PRs before applying it. For beginners, merge is usually easier to manage when a branch is already shared.

### 6.4. Explaining Sync in the Bitbucket UI

Per Atlassian documentation, when a fork falls behind its parent, Bitbucket Cloud may display a notice like `Sync (1 commit behind)`. The Sync action updates **the fork on Bitbucket**. The local Git workflow reveals the three independent steps:

1. `fetch upstream`: retrieve parent data locally.
2. `merge`: update the local branch.
3. `push origin`: push the updated local branch to the fork.

There is no need to run **both UI Sync and manual merge/push** for the same update without reason; duplicating operations can make history confusing. Use the method prescribed by your team and check status before and after.

## 7. Creating a Branch on the Fork and Sending a Pull Request to Parent

Once fork `main` is synced, Minh works on new documentation in a feature branch of the fork.

### 7.1. Working in the Local Clone

~~~bash
git switch main
git status

# Create a new branch from updated main.
git switch -c docs/add-retry-note

# Example local edit (Git Bash/macOS/Linux).
echo "Note: describes the API retry policy." > RETRY_NOTES.md
git add RETRY_NOTES.md
git commit -m "docs: add API retry note"

# Send the new branch to the fork and set tracking branch.
git push -u origin docs/add-retry-note
~~~

Prerequisites: write permission on the **fork** and valid HTTPS/SSH credentials. `git push -u origin ...` configures the local branch to track **`origin/docs/add-retry-note`** so future `git push`/`git pull` commands can use that tracking config.

### 7.2. Creating a PR to the Original Repository

1. Open the **fork** repository in Bitbucket or use **Create → Pull request**.
2. Set **Source repository**: `team-platform/orders-api-minh-fork`.
3. Set **Source branch**: `docs/add-retry-note`.
4. Set **Destination repository**: the **original repository** `team-platform/orders-api`.
5. Set **Destination branch** per policy, e.g., `main`.
6. Write the title, reason for change, testing approach, and risks; select authorized reviewers.
7. Check **Diff** and **Commits** to ensure only intended changes are present.
8. Select **Create pull request** and await code review, merge checks, Pipelines, and someone with merge permission.

~~~text
SOURCE                                      DESTINATION
team-platform/orders-api-minh-fork          team-platform/orders-api
└── docs/add-retry-note                     └── main
                \                           /
                 \____ Pull Request ______/
                        review + checks
                              |
                            merge
~~~

**A PR is not a push to the parent.** You push changes to the fork and propose that the parent's owning team review them. Someone authorized to merge on the parent integrates them once conditions pass.

### 7.3. Possible Outcomes After Opening the PR

- Reviewer requests edits: commit more changes on `docs/add-retry-note` and push again to `origin`; the existing PR picks up updates from the source branch.
- Parent gains new commits: fetch `upstream`, update the feature branch per team strategy, verify build, and push back to the fork.
- PR is merged: the parent's destination branch updates; the fork and local clone **do not necessarily sync automatically**, so fetch/sync again before further work.
- PR cannot be created: check the fork–parent relationship, permissions, workspace match, source/destination, and the 01/07/2026 cross-workspace change.

## 8. Two Different Meanings of "upstream" in Git

This is the easiest point to confuse when learning Git remotes.

### 8.1. `upstream` Is a **Remote Name** Chosen by the User

~~~bash
git remote add upstream https://bitbucket.org/team-platform/orders-api.git
git fetch upstream
~~~

In these two commands, `upstream` is just a **label** for the parent URL. You could label it `parent` or `central`:

~~~bash
git remote add parent https://bitbucket.org/team-platform/orders-api.git
git fetch parent
~~~

The name `upstream` became a **clear convention** in fork workflows, yet **Git does not require** that exact name. If `upstream` already exists, do not add another `parent` remote for the same URL without a clear purpose.

### 8.2. An *Upstream Tracking Branch* Is the Remote Branch Tracked by a Local Branch

When running:

~~~bash
git push -u origin docs/add-retry-note
git branch -vv
~~~

Git may display:

~~~text
* docs/add-retry-note a1b2c3d [origin/docs/add-retry-note] docs: add API retry note
  main                d4e5f6a [origin/main] initial project version
~~~

Here `origin/docs/add-retry-note` is the local branch's **upstream tracking branch**. It is **not** a remote named `upstream`. `-u` stands for `--set-upstream` (configure tracking), not renaming the remote to `upstream`.

| Question | Answer |
| --- | --- |
| Where does `git fetch upstream` read from? | From the URL of the remote **named `upstream`**, typically the parent |
| Where does `git push origin docs/add-retry-note` write? | The remote **named `origin`**, typically the fork |
| What does `[origin/docs/add-retry-note]` in `git branch -vv` mean? | The local branch tracks a **remote-tracking branch** on `origin` |
| Does `git remote add upstream ...` automatically set a tracking branch? | **No** |
| Does `git push -u origin ...` create a fork on Bitbucket? | **No**; it only pushes the branch and configures tracking |

To inspect the current branch's upstream tracking branch:

~~~bash
git branch -vv
git rev-parse --abbrev-ref --symbolic-full-name "@{upstream}"
~~~

`@{upstream}` is Git syntax for the tracking branch; a remote named `upstream` does not need to exist. If tracking is not configured, Git may report `no upstream configured`. Run `git push -u origin BRANCH_NAME` when you explicitly want the branch to track its counterpart on the fork.

## 9. Troubleshooting Common Issues

| Scenario | Possible cause | How to check / fix |
| --- | --- | --- |
| **Fork this repository** not visible | Parent sets `No forks`, missing permission, or different UI | Check Repository settings → Forking; contact admin |
| Cannot choose a personal workspace when forking | Policy effective **01/07/2026** | Fork into the parent's workspace or use a branch workflow |
| Fork visible to more users than expected | Inherited user/group permissions from parent | Audit Access level and Permissions immediately upon creation |
| `git remote -v` shows only `origin` | `git clone` creates `origin`; `upstream` not added yet | Run `git remote add upstream PARENT_URL` after verifying target |
| `remote upstream already exists` | Remote with same name already exists | `git remote get-url upstream`; if needed, use `git remote set-url upstream PARENT_URL` |
| `origin` points to parent instead of fork | Cloned the parent rather than the fork | Check URL; if fork workflow is intended, clone the right fork or update `origin` per agreed process |
| `git fetch upstream` reports `Repository not found` | Wrong parent URL, private parent, or lacking Read permission | Copy exact Clone URL, check account and Read permission |
| `git push upstream main` rejected | Lacking write permission on parent or branch restrictions | Do not push parent; use `git push origin BRANCH_NAME` and PRs |
| `git merge --ff-only upstream/main` fails | Local branch diverged from parent | Inspect unique commits; choose intentional merge/rebase, no hard reset |
| `git branch -vv` shows `origin/...` even though remote `upstream` exists | Two distinct meanings of upstream | Inspect `git remote -v` and tracking branches separately |
| Cannot create PR from fork to parent | Wrong repo/branch selected, fork–parent severed, missing access | Verify Source/Destination and same-workspace fork policy |
| PR diff includes parent commits or stray commits | Feature branch created from stale fork state or contains extra commits | Fetch/sync parent, compare logs, and branch cleanly |
| Git prompts for password / 401 | Wrong credential/token or legacy app password | Use GCM/API token or SSH per policy; never put secrets in URLs |
| Pipeline on fork poses risk | Pipeline could run unreviewed code with separate secrets/integrations | Audit triggers, deployment/runner permissions, and secrets before running |

Never use `git push --force`, `git reset --hard`, or **Detach fork** to fix routine configuration mistakes. **Detach fork** in Bitbucket is one-way and irreversible; perform it only upon administrative decision with full understanding of PR impacts.

## 10. Verification and Practice

### Exercise A — Read a Relationship Diagram

Given the scenario:

~~~text
Parent repository: team-platform/payment-api
Fork repository:   team-platform/payment-api-qa-fork

Local git remote -v:
origin    https://bitbucket.org/team-platform/payment-api-qa-fork.git (fetch)
origin    https://bitbucket.org/team-platform/payment-api-qa-fork.git (push)
upstream  https://bitbucket.org/team-platform/payment-api.git (fetch)
upstream  https://bitbucket.org/team-platform/payment-api.git (push)
~~~

Explain:

1. If you run `git fetch upstream`, which repository does data come from?
2. If you run `git push origin feature/add-test`, which repository receives the data?
3. Can you conclude the user has permission for `git push upstream main` just from the `(push)` line?
4. Does deleting remote `upstream` locally remove the fork relationship on Bitbucket?
5. To create a valid PR to the original repository, what must source and destination be?

**Expected answers:** (1) Parent `payment-api`; (2) fork `payment-api-qa-fork`; (3) no; (4) no; (5) source is a branch of the fork, destination is the chosen branch on the parent.

### Exercise B — Configure Two Remotes on a Sandbox Repository

**Prerequisites:** A **sandbox** parent repository and a **same-workspace** fork containing no sensitive info; read access on parent, write access on fork, and valid Git/credentials. If lacking those permissions, only read/explain commands without writing to company resources.

~~~bash
# Copy fork URL from Clone button, e.g.:
git clone https://bitbucket.org/team-platform/orders-api-minh-fork.git
cd orders-api-minh-fork

# Immediately after clone, verify origin.
git remote -v

# Add fork's parent as upstream.
git remote add upstream https://bitbucket.org/team-platform/orders-api.git

# Confirm local relationships.
git remote get-url origin
git remote get-url upstream

# Fetch branches/commits from parent without changing working tree.
git fetch upstream
git branch -r
~~~

**Expected output:** `origin` points to the **fork**, `upstream` points to the **parent**, with matching remote-tracking branches. Depending on the default branch, results may show `upstream/main` or `upstream/master`.

### Exercise C — Simulate the Contribution Workflow

On a permission-verified sandbox:

1. Sync the fork's main branch with the parent per section 6 if no divergence exists.
2. Create branch `docs/fork-guide` on the fork; add a small Markdown file.
3. Commit with message `docs: add fork workflow note`.
4. Run `git push -u origin docs/fork-guide`; **do not push to upstream**.
5. Create a PR from fork/`docs/fork-guide` to parent/`main`.
6. Check reviewers, Diff, Commits, and build status; do not merge if the exercise only asks to create a PR.

If your team forbids forks, substitute a **branch/PR in a sandbox repository where Write is granted**; do not look for ways to bypass `No forks`.

### Completion Checklist

- [ ] I distinguish **fork** (repository on Bitbucket), **clone** (local copy), **branch**, and **remote**.
- [ ] I know new Bitbucket Cloud forks must be in the **same workspace as the parent** effective 01/07/2026.
- [ ] I know to check privacy, fork creation permission, and inherited permissions before creating.
- [ ] I know to use the fork's **Clone** URL and verify `origin` via `git remote -v`.
- [ ] I know how to add `upstream` pointing to the parent and verify via `git remote get-url upstream`.
- [ ] I understand how `git fetch upstream` differs from `git push origin BRANCH_NAME`.
- [ ] I know how to safely sync the main branch via `merge --ff-only` when conditions allow.
- [ ] I distinguish a remote named `upstream` from an **upstream tracking branch**.
- [ ] I know how to configure a PR from **fork/feature** to **parent/destination branch**.
- [ ] I do not confuse having a push URL with having permission to push; I always respect permissions and code reviews.

### Self-Check Questions

1. Why does `origin` normally point to the fork rather than the original repository after running `git clone` on a fork?
2. Does `git remote add upstream PARENT_URL` create a new fork on Bitbucket?
3. When `git fetch upstream` succeeds, do changes appear in the working tree yet?
4. After `git push -u origin docs/add-retry-note`, which branch is typically the upstream tracking branch?
5. When `fork/main` has diverged from `parent/main`, why might `git merge --ff-only upstream/main` fail?
6. Why must inherited permissions and public/private level of a fork be inspected?
7. When the parent branch has merge checks and a Pipeline, what conditions must a PR from a fork satisfy?
8. What changed for cross-workspace fork workflows starting 01/07/2026?

## Official References

- [Atlassian – Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): Creating forks, inherited permissions, policy, and cross-workspace fork restriction effective 01/07/2026.
- [Atlassian – Branch or fork your repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-or-fork-your-repository/): When to use a branch or fork.
- [Atlassian – Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): Allow forks, Allow only private forks, No forks, and workspace constraints.
- [Atlassian – How to auto sync forked repositories in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/how-to-auto-sync-forked-repositories-in-bitbucket-cloud/): Syncing a fork from parent via upstream remote or Sync feature.
- [Atlassian – Create a pull request for review](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/): Selecting source/destination and reviewing PRs.
- [Atlassian – Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/): Checking HTTPS/SSH URLs and updating remotes when URLs change.
- [Git – Working with Remotes](https://git-scm.com/book/en/v2/Git-Basics-Working-with-Remotes): Meaning of `origin`, `git remote`, `git fetch`, and `git push`.
- [Git – git-branch Documentation](https://git-scm.com/docs/git-branch): Meaning of upstream tracking branches and `--set-upstream-to`.

> **Remember:** Bitbucket manages the **fork → parent relationship**, while local Git manages **remote `origin` → fork** and **remote `upstream` → parent** as you configure them. **Fetch from `upstream`, commit/push to `origin`, then open a PR to `parent`**; finally, respect permissions, reviews, and team build checks.
