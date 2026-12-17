# Creating a Branch from the Bitbucket UI or Local Git

In a multi-developer project, making changes directly on `main` easily lets incomplete code slip into the release stream. A **Git branch** lets an individual or team develop features, fix bugs, and test independently within the same repository; after being reviewed through a **pull request (PR)**, changes are integrated into the destination branch according to team rules.

This lesson belongs to the **Branches and Forks** chapter of the **COLLABORATION_BITBUCKET** module. Learners will practice two ways to create branches: **from the Bitbucket UI** and **from local Git**. The workflow connects to workspaces, repositories, permissions, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security so teams can organize code changes and releases in a controlled manner.

**Most important point:** creating a branch in the Bitbucket UI makes the branch appear on the **remote repository**; creating a branch with `git switch -c` or `git checkout -b` on your machine only creates a **local branch**. For teammates to see a local branch in Bitbucket, you must **push the branch to the remote**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish local branch, remote branch, remote-tracking branch, HEAD, and upstream tracking.
2. Choose the right starting point (base branch/tag/commit) and branch naming rules.
3. Create a branch from the **Bitbucket Cloud** UI and bring that branch to a local clone.
4. Create a branch via **Git CLI**, push to Bitbucket, and set upstream with `git push -u`.
5. Identify key differences when working with **Bitbucket Data Center**.
6. Verify push permissions, branch restrictions, PRs, Pipelines, and troubleshoot common issues.

## 2. What Is a Branch and Where Does It Live?

In Git, a branch is a **named ref pointing to a commit**. When committing on the branch, the ref advances to the new commit. A branch is not a full physical copy of the entire repository and does not automatically equate to a deployment environment.

Example:

~~~text
A --- B --- C        main
          \
           D --- E   feature/APP-142-coupon

Before D and E:
main and feature/APP-142-coupon can both point to C.
After commits D and E, only the feature ref moves forward to E.
~~~

| Term | Practical meaning | Example |
| --- | --- | --- |
| Local branch | Branch on the Git clone on your workstation | `feature/APP-142-coupon` |
| Remote | Connection name pointing to a remote repository | `origin` pointing to Bitbucket |
| Remote branch | Actual branch stored in the repository on Bitbucket | `feature/APP-142-coupon` on the server |
| Remote-tracking branch | Local ref remembering the remote branch's state as of last fetch | `origin/feature/APP-142-coupon` |
| HEAD | Git's currently checked-out position in the clone, usually attached to a local branch | `HEAD → feature/APP-142-coupon` |
| Upstream branch | Branch that a local branch tracks to determine ahead/behind and pull/push per config | `origin/feature/APP-142-coupon` |
| Default branch | Branch Bitbucket treats as default for the repository | Often `main`, though it can differ |
| Base / branch from | Commit or branch used as the origin for a new branch | `origin/main` or `origin/develop` |

**`origin/main` is not local `main`.** `origin/main` updates when fetching from the remote; local `main` may be stale or hold unpushed local commits. When creating a feature from the latest Bitbucket state, run `git fetch origin` and specify `origin/main` as the starting point.

### Creating a Branch vs. Creating a Fork

- **Branch:** a branch inside the **same repository**, typically used when members have permission to work on that repo.
- **Fork:** a separate repository created from a source repository; fits contribution flows needing separate ownership or lacking direct push access to the source repo.
- Both can submit changes back via pull requests, but **permissions, remote URLs, and PR sources** differ.

This lesson focuses on **creating branches within the same repository**. Do not create a fork if you only need a feature branch and already have appropriate permissions to push to the shared repository.

## 3. Checks Before Creating a Branch

### 3.1. Verify Repository and Permissions

For a **private** repository:

- **Read** permission is needed to clone/fetch/view code.
- Appropriate **Write** permission is needed to push branches to the remote; **branch restrictions** may limit creating, pushing, or modifying specific patterns.
- Matching permissions and policy compliance are required to open PRs, approve, or merge; **Write does not bypass merge checks**.
- Modifying the branching model or branch restrictions usually requires a **repository/project admin** role per Bitbucket settings.

Do not grant Admin just to help someone create a branch. If a user cannot push, inspect branch policies and repository permissions before expanding access.

### 3.2. Inspect the Current Clone

In a terminal inside the project directory:

~~~bash
git --version
git status --short --branch
git remote -v
git branch -a
git branch --show-current
~~~

- `git status` shows uncommitted files and the current branch. If uncommitted changes exist, decide whether they belong to the new task before switching branches.
- `git remote -v` shows the Bitbucket URLs for fetch/push; `origin` is merely the common default name.
- `git branch -a` lists local and remote-tracking branches; the list may be outdated if you have not fetched.
- `git branch --show-current` can be empty when HEAD is in a detached state.

To fetch updates from Bitbucket without **merging** into the current branch:

~~~bash
git fetch origin
git log -1 --oneline origin/main
~~~

Examples assume the repo has remote `origin` and default branch `main`. If the team uses `develop`, `master`, or another name, substitute the **actual target branch** of the repository. Do not run `git reset --hard` or `git clean` to prep exercises because they can discard local work.

### 3.3. Choose the Base Branch Before Creating

| Task | Common starting point | Intended new branch |
| --- | --- | --- |
| New feature on a simple integration flow | Latest `main` | `feature/APP-142-coupon` |
| Feature in a team using Gitflow | `develop` | `feature/APP-142-coupon` |
| Bug fix for an upcoming release | `release/2.4` | `bugfix/APP-183-tax` |
| Urgent production incident fix | Appropriate production branch/tag | `hotfix/APP-205-login` |
| Disposable experiment | Team-designated base | `experiment/cache-v2` |

**Both PR source and target must align.** Branching from `release/2.4` while opening a PR into `main` can bring unintended out-of-scope commits. Bitbucket's branching model helps suggest types and prefixes, but it does not replace checking for the right base.

## 4. Naming Branches Clearly and Validly

Use a prefix indicating intent, a ticket key, and a short description without spaces:

~~~text
feature/APP-142-coupon
bugfix/APP-183-tax-rounding
hotfix/APP-205-login
release/2.4.0
chore/update-dependencies
~~~

Bitbucket Cloud lets you configure a **branching model** to suggest branch types such as feature, bugfix, release, and hotfix, with matching prefixes. At the workspace/project/repository level, configuration can be inherited or managed by the appropriate admin role. Prefixes are **governance conventions**, not mandatory Git syntax for every repository.

### Rules to Remember

- Use letters, digits, hyphens, underscores, dots, and slashes where appropriate; prefer starting with a letter.
- Avoid spaces, `:`, `?`, `*`, `[`, tilde `~`, caret `^`, sequences `..`, or `@{`: they violate Git ref rules or complicate shell usage.
- Do not put sensitive data, secret keys, or personal information in branch names.
- Avoid duplicating existing remote names and avoid names differing only by letter case if the team works across multiple operating systems.
- A branch named `feature` can collide with the `feature/...` namespace per Git ref rules; watch for `cannot lock ref` errors.
- Bitbucket may **normalize characters** when creating branches via the UI/Jira. Check the actual created branch name and use **that exact name** in Git commands.

Quick check before creating in Git:

~~~bash
git check-ref-format --branch feature/APP-142-coupon
~~~

This checks Git ref syntax; it **does not verify** whether the branch already exists on Bitbucket, whether the user has push access, or whether organizational naming policies are met.

## 5. Method A — Creating a Branch from the Bitbucket Cloud UI

Ideal when the team wants to choose a **branch type** from project configuration, create a branch linked to a Jira issue, or avoid typing Git commands to create the server ref.

### 5.1. Create a Branch from the Repository

1. Sign in to Bitbucket Cloud at `bitbucket.org`, open the right **workspace → repository**.
2. Click the repository's **Create** button.
3. Select **Branch** under **This repository**.
4. If a **Branching model** is configured, select **Type** (e.g., **Feature**); if the UI allows selecting **Branch from**, pick the right base branch/tag per workflow. Verify the suggested base branch before saving.
5. Enter the name portion, e.g., `APP-142-coupon` to form the actual name with prefix `feature/`, or enter the full name as required by the UI.
6. Click **Create**. If the name conflicts or violates rules, adjust and retry.
7. Open **Branches** or **Source → branch selector**, verify the new branch appears and confirm its **starting commit** matches the intended base.

Atlassian's UI may provide an equivalent action from **Branches → Create branch** or from integrated Jira Software. Current Bitbucket Cloud docs describe the **Create → Branch** entry point; use the matching menu in your active workspace.

**After this step, the branch exists on Bitbucket**, but your machine does not automatically have the new local branch; check it out in section 6 to edit and commit code.

### 5.2. Example Selecting the Target Branch

Assume Bitbucket has `main` and `develop`. Team rules say features start from `develop`:

~~~text
Repository: checkout-api
Branch type: Feature
Branch from: develop
Branch name: APP-142-coupon
Created name: feature/APP-142-coupon
~~~

If no `Branch from` field appears in the current Cloud form, check the branching model rules and the development branch chosen by the UI. If you must branch from a specific commit/base not offered by the UI, use **Git CLI with an explicit start-point** in section 7.

### 5.3. Verify the Newly Created Branch on the Server

In a clone with the corresponding remote:

~~~bash
git ls-remote --heads origin feature/APP-142-coupon
~~~

If the command returns a SHA and ref `refs/heads/feature/APP-142-coupon`, the branch exists on the remote you are accessing. This is a **read** check only; it does not prove push permission.

## 6. Pulling a UI-Created Branch into Local Git

**Scenario:** branch `feature/APP-142-coupon` was created in Bitbucket Cloud, and a clone of `checkout-api` exists on your machine.

Before switching branches, check `git status` to avoid accidentally carrying uncommitted changes from other work onto this branch.

~~~bash
# Update refs from Bitbucket without auto-merging into current branch
git fetch origin

# Confirm the remote-tracking branch is present
git branch -r

# Create a new local branch tracking the UI-created remote branch
git switch --track origin/feature/APP-142-coupon

# Verify current branch and upstream
git status --short --branch
git branch -vv
~~~

`git switch --track origin/feature/APP-142-coupon` works only when **no local branch with that name exists yet**. It creates the local branch and sets the specified remote-tracking branch as its upstream. On older Git versions, use:

~~~bash
git fetch origin
git checkout -b feature/APP-142-coupon --track origin/feature/APP-142-coupon
~~~

If the local branch **already exists**, do not re-run `-b` or `--track` to create a duplicate. Use:

~~~bash
git switch feature/APP-142-coupon
git branch -vv
~~~

If the local branch exists without an upstream, after checking its origin and status:

~~~bash
git branch --set-upstream-to=origin/feature/APP-142-coupon feature/APP-142-coupon
~~~

**Note:** setting an upstream **does not merge two histories** and does not overwrite commits. If the local branch has commits differing from the remote, compare and handle via Git/PR per team policy.

### Editing and Pushing Code After Having the Local Branch

Example editing `src/coupon.ts` (assuming the file actually exists):

~~~bash
git status
git add src/coupon.ts
git diff --cached
git commit -m "feat: implement coupon validation"
git push
~~~

`git push` without arguments relies on Git's tracking/`push.default` settings; for a branch created in the UI and checked out with `--track`, the upstream is usually already right. To be explicit and independent of config, use:

~~~bash
git push origin feature/APP-142-coupon
~~~

After pushing, go back to **Bitbucket → Branches/Commits** to confirm the new commit actually appears on the feature branch, not on `main`.

## 7. Method B — Creating the Branch Directly in Local Git

Suitable when developers are in a terminal/IDE, want to pick an exact base commit, or want to start immediately in the clone. Works for **Bitbucket Cloud and Data Center**, because creating a local branch is a Git operation.

### 7.1. Create a Branch from the Latest Remote State

Assume the repository is cloned, remote is `origin`, and integration branch is `main`:

~~~bash
# 1. Check uncommitted changes and current remote
git status --short --branch
git remote -v

# 2. Fetch commit/branch updates from Bitbucket
git fetch origin

# 3. Create and switch to a new local branch at origin/main
git switch -c feature/APP-142-coupon origin/main

# 4. Verify branch name and tip commit
git branch --show-current
git log -1 --oneline
git status --short --branch
~~~

`git switch -c` creates the branch **and switches HEAD** to it. Specifying `origin/main` targets the **fetched remote-tracking ref**, avoiding stale local `main`. If your organization uses `develop` as the integration branch, replace with `origin/develop`.

**State at this point:** the branch exists **only on the working machine**. Atlassian does not see the new branch in Bitbucket yet; teammates cannot fetch it from the server.

### 7.2. Edit, Commit, and Publish the Branch

~~~bash
# Edit code in editor/IDE before running
git status

# Stage only files within task scope
git add src/coupon.ts tests/coupon.test.ts
git diff --cached

# Create local commit
git commit -m "feat: add coupon validation and tests"

# Publish new branch and set upstream
git push -u origin feature/APP-142-coupon
~~~

Those file paths are illustrative; `git add` fails if a file does not exist—choose real files in your repository. `git push -u origin <branch>` creates/updates the branch on Bitbucket per granted permissions and sets the **upstream** so subsequent `git push`/`git pull` calls work under current config.

**Common point of confusion:** because you branched from `origin/main`, Git may initially set `origin/main` as the upstream via `branch.autoSetupMerge`. Running **`git push -u origin feature/APP-142-coupon`** updates the upstream to **`origin/feature/APP-142-coupon`**, matching the newly published feature branch.

Verify:

~~~bash
git branch -vv
git status --short --branch
git ls-remote --heads origin feature/APP-142-coupon
~~~

Expected:

~~~text
* feature/APP-142-coupon <SHA> [origin/feature/APP-142-coupon] feat: ...
~~~

Actual output may have different formatting, ahead/behind counts, or commit messages. What to verify is that **the upstream points to that exact feature branch on origin** and the remote has the matching ref.

### 7.3. Publishing a Branch Without New Commits

For a branch created from `origin/main` with no unique commits yet, Git still lets you create the ref on the remote:

~~~bash
git push -u origin feature/APP-142-coupon
~~~

The remote branch will point to **the same base commit**. Consequently, a PR may show **no diff** until you create and push change commits. Not every workflow needs to publish an empty branch right away; teams can wait until the first commit is ready.

### 7.4. Equivalent for Older Git Versions

If Git does not support `switch`, use:

~~~bash
git fetch origin
git checkout -b feature/APP-142-coupon origin/main
git push -u origin feature/APP-142-coupon
~~~

**Do not carelessly use `git checkout -B` or `git switch -C`** to handle an existing branch name: they can reset the branch to the start-point and make local commits hard to recover. If Git reports the branch exists, inspect that branch first.

## 8. Comparing the Two Branch Creation Methods

| Criterion | Create in Bitbucket UI | Create in local Git |
| --- | --- | --- |
| Where the branch appears immediately | **Remote** repository on Bitbucket | Operator's **local** clone |
| Working with files locally | Must fetch and checkout/switch branch locally | Can edit files immediately on the local branch |
| Selecting starting point | Per branching model and UI options | Explicit via `origin/main`, tag, or commit SHA |
| Naming convention | UI can suggest prefix/normalize name | User types exact Git name and follows convention |
| Step for teammates to see branch | Already on server; teammates fetch | Must run `git push -u origin <branch>` |
| Local upstream | Set when checking out/tracking remote branch | Set with `git push -u` when publishing |
| Best suited for | GUI workflows, selecting branch types, or starting from Jira | CLI/IDE users needing exact start-point control |
| Typical risks | Branching from wrong base, stale local fetch, unexpected name normalization | Branching from stale local `main`, forgetting to push, wrong tracking |

Both create **ordinary Git branches**. A branch created via the GUI is fundamentally no different in Git from one created via terminal if they share the same starting commit, name, and remote repository.

## 9. Differences with Bitbucket Data Center

Bitbucket Data Center uses an **instance → project → repository** hierarchy and may be self-hosted on an internal network. The local Git workflow in section 7 still applies, while clone URLs, login, branch permissions, and admin UI depend on the Data Center version/setup.

To create a branch from the GUI on Data Center:

1. Open the target **project → repository** on the Bitbucket Data Center instance.
2. Select **Create branch** in the repository sidebar.
3. Choose **Branch type** if the branching model is enabled. **Custom** may be selected per configuration when another branch type is needed.
4. Specify **Branch from**: a branch or tag, e.g., `develop`.
5. Enter **Branch name**, checking the prefix generated by the branching model.
6. Select **Create branch** and confirm the Source page displays the new branch.
7. In your local clone, run `git fetch origin` then `git switch --track origin/<branch-name>` if the local branch does not exist yet.

The ability to pick **Branch from** is key in Data Center guidance; using the same branch name while picking a different release tag as base yields different PR histories. Additionally, Data Center may enforce project-inherited **branch permissions**, plugin hooks, or admin-defined branch name requirements.

The **Branching model** in Data Center can be configured under **Project settings → Branches** or **Repository settings → Branches** depending on scope. Users who only create branches normally do not need permission to edit the model.

## 10. Connecting Branches with Pull Requests, Code Review, and CI/CD

### 10.1. Flow from Branch to PR

~~~mermaid
flowchart TD
    A["Choose base branch and naming rule"] --> B{"Where to create branch?"}
    B -->|"Bitbucket UI"| C["Create remote branch then fetch/checkout locally"]
    B -->|"Local Git"| D["git switch -c from origin/main"]
    C --> E["Edit files, commit, and push"]
    D --> E
    E --> F["Branch has commits on Bitbucket"]
    F --> G["Open PR: feature → main/develop"]
    G --> H["Review + build/Pipelines + merge checks"]
    H --> I{"Meets policy?"}
    I -->|"No"| J["Fix on feature, push, and re-review"]
    J --> H
    I -->|"Yes"| K["Merge per permissions and policy"]
~~~

Recommended steps:

1. Identify the destination branch upfront, e.g., `main`.
2. Create the feature branch from the appropriate base.
3. Make changes and commit on the feature branch; push to Bitbucket.
4. Open a **Pull request** with **Source = feature/APP-142-coupon**, **Destination = main**.
5. Reviewers inspect the diff, comment, or request changes; CI runs tests.
6. Merge only once required approvals, build results, and configured conditions are met.

Bitbucket Cloud provides **branch restrictions** to limit pushes/merges on `main`, and **merge checks** for review/build conditions. Whether all merge checks are **enforced** depends on plan (notably Premium). Do not treat an advisory "insufficient approvals" warning as an enforced barrier if the plan does not support enforcement.

### 10.2. When Do Pipelines Run?

**Bitbucket Pipelines** is the built-in CI/CD on **Bitbucket Cloud**, configurable by branch, PR, and other triggers in `bitbucket-pipelines.yml`. Example for a Node.js project with `package-lock.json` and script `npm test`:

~~~yaml
image: node:22

pipelines:
  branches:
    'feature/*':
      - step:
          name: Test feature branch
          script:
            - npm ci
            - npm test
  pull-requests:
    '**':
      - step:
          name: Validate pull request
          script:
            - npm ci
            - npm test
~~~

The `feature/*` pattern matches a single-level convention like `feature/APP-142-coupon`; if the team uses multi-level branch structures, verify wildcard syntax against Pipelines docs. **Pipelines must be enabled** on the repo with proper permissions/config. Creating a branch **only in local Git** does not send a push event to Bitbucket; push-based pipelines evaluate only after the branch/commit reaches the server. Creating a branch in the GUI also does not guarantee a pipeline build runs if no matching trigger exists.

### 10.3. Webhooks, Runners, and Security Responsibilities

- **Webhooks** typically emit events from Bitbucket to CI/bots; verify the receiving server matches the right repository, branch, payload, and event filters.
- **Self-hosted runners** for Cloud execute Pipelines steps on private infrastructure; runners do not replace branches, grant Git permissions, or convert a Cloud repository into self-hosted storage.
- With **Jenkins/Bamboo**, jobs must be configured to detect new branches (multibranch scan, webhooks, or tool-specific triggers) and report build statuses back to the PR if workflow requires.
- Never put tokens, secrets, or sensitive data into **branch names, commit messages, or committed config files**. Branch permissions and merge checks cannot protect a secret once pushed to Git history.

## 11. How to Verify a Branch Was Created Correctly

| What to verify | Command / location | Expected |
| --- | --- | --- |
| Which branch is local currently on? | `git branch --show-current` | `feature/APP-142-coupon` |
| Any unexpected local changes? | `git status --short --branch` | Changes within task scope |
| Which commit did the branch start from? | `git merge-base origin/main HEAD` and `git log --graph` | Common ancestor matching chosen base |
| Does the remote have the branch yet? | `git ls-remote --heads origin feature/APP-142-coupon` | Ref `refs/heads/feature/APP-142-coupon` present |
| Is upstream correct? | `git branch -vv` | Points to `origin/feature/APP-142-coupon` |
| Does the branch show on Bitbucket? | **Branches** / **Source branch selector** | Exact name and commit |
| Branch contents vs. base? | `git diff --stat origin/main...HEAD` | Only expected files |
| Did CI run? | **Pipelines** or external CI job | Build for corresponding commit/push |
| Can PR open in the right direction? | **Pull requests → Create pull request** | Source feature, destination main/develop |
| Is `main` protected? | **Repository settings → Branch restrictions** | Cannot push violating policy |

Note: `git merge-base origin/main HEAD` identifies a common ancestor, **not proof** that the branch started from the right base initially if history was later merged/rebased. Combine commit inspection with workflow context. When checking diffs, `git diff origin/main...HEAD` compares from the merge base to the feature branch; this differs from `git diff origin/main HEAD`, which compares the two current snapshots.

## 12. Common Issues

| Error / symptom | Common cause | Resolution |
| --- | --- | --- |
| `fatal: not a git repository` | Terminal is in a folder without a Git checkout | `cd` into the cloned repo directory; verify repo |
| `fatal: invalid reference: origin/main` | Not fetched yet, wrong remote, or different default branch name | `git remote -v`, `git fetch origin`, `git branch -r` |
| `a branch named ... already exists` | Local branch already exists | Check `git branch` and `git switch <branch>`, do not force-create |
| `cannot lock ref ... exists` | Branch namespace collision such as `feature` vs. `feature/xxx` | Check existing refs; choose a new name per convention |
| `git switch` rejected due to local changes | Switching branches would overwrite uncommitted files | Run `git status`, commit within scope, or deliberately stash |
| Locally created branch missing from Bitbucket | Not pushed yet or pushed to wrong remote | `git remote -v`, `git push -u origin <branch>` |
| UI-created branch missing locally | Not fetched yet or checking wrong remote | `git fetch origin` then `git branch -r` |
| `Permission denied (publickey)` | Unauthenticated SSH key/account | Verify SSH key and repo access; verify host key safely |
| HTTPS reports authentication failed | Missing/expired token/credential or wrong credential helper | Use current Bitbucket auth mechanism; never paste tokens in logs |
| `pre-receive hook declined` / push rejected | Branch restrictions, hooks, or naming rules | Read server message and repo rules; do not bypass policy |
| `rejected (non-fast-forward)` | Remote branch advanced or reused name with different history | Fetch, compare commits, coordinate with teammates; do not force-push indiscriminately |
| `fatal: The current branch has no upstream branch` | Tracking not configured | `git push -u origin <branch>` to publish; or set existing upstream |
| Push succeeded but PR shows no changes | Branch has no unique commits or wrong source/destination selected | Check `git log`, `git diff`, and PR direction |
| Pipeline did not run | Branch exists only locally or trigger pattern does not match | Push to server; inspect `bitbucket-pipelines.yml` and Pipelines status |
| PR cannot be merged | Branch restrictions, reviewers, builds, or merge checks unmet | Inspect actual conditions; update code and complete workflow |

**Do not habitually use `git push --force`, `git switch -C`, or `git reset --hard` to fix branch creation errors.** These commands can overwrite refs or lose local state; diagnose the exact error first.

## 13. Finishing Work and Cleaning Up Branches Safely

After a PR is merged, if the repository/team permits, you can choose **Delete source branch** in the merge dialog or delete the branch on the **Branches** page. Deleting a branch on Bitbucket **does not automatically delete local branches** on developers' machines.

For a branch confirmed merged with no unpushed work remaining:

~~~bash
# Switch away from the branch to delete
git switch main

# Update remote info, prune tracking refs deleted on the server
git fetch --prune origin

# Safely delete merged local branch if Git confirms
git branch -d feature/APP-142-coupon
~~~

`git branch -d` deletes a local branch only if Git considers it merged per its checks; after a **squash merge**, Git may not recognize ancestry as merged even though changes are on the destination branch. In that case, **verify commits and the PR** before deciding on another deletion method. Do not use `-D` automatically.

If the branch remains on the server and you have permission to delete it:

~~~bash
# Run only after verifying the branch is merged and targeting the right repo
git push origin --delete feature/APP-142-coupon
~~~

This **deletes the remote branch**, completely distinct from `git branch -d`. Branch restrictions may block deleting certain branches; follow protection policies.

## 14. Practice Exercise: Same Goal, Two Approaches

**Context:** An order-management team has private repository `shop-team/order-api`, integration branch `main`, and requires every feature to go through a PR, one code review, and a passing build. Learners have Read/Write repo access without admin rights. The task is to create `feature/ORD-315-order-note` from the latest `main`, add tests, and open a PR into `main`.

### Option A — Create via UI

1. Open repo **order-api** in workspace **shop-team**.
2. Select **Create → Branch**; choose Feature and base `main` per settings.
3. Enter `ORD-315-order-note`, create the branch, and verify the full name.
4. Locally run:

~~~bash
git fetch origin
git switch --track origin/feature/ORD-315-order-note
git status --short --branch
~~~

5. Edit code and tests on the new branch, review staged diff, commit, push:

~~~bash
git add src/order.ts tests/order.test.ts
git diff --cached
git commit -m "feat: support order notes"
git push origin feature/ORD-315-order-note
~~~

### Option B — Create from Local Git

1. Ensure you are in the clone of the right repo with no pending changes:

~~~bash
git remote -v
git status --short --branch
git fetch origin
git switch -c feature/ORD-315-order-note origin/main
~~~

2. Edit and test in your editor; then:

~~~bash
git add src/order.ts tests/order.test.ts
git diff --cached
git commit -m "feat: support order notes"
git push -u origin feature/ORD-315-order-note
git branch -vv
~~~

3. Return to Bitbucket → **Branches**, confirm the branch appears. Open PR **feature/ORD-315-order-note → main** and check reviewers/build.

**Note:** file paths are examples; substitute real project files and run actual tests. Do not execute both options with the **same branch name** in the same repository at the same time: Option A already creates the remote branch, so Option B creating a new branch with the same name can cause conflicts or mispointed upstreams. Choose one option per practice run, or use two distinct branch names.

### Completion Criteria

- Branch is created from the intended `main` commit.
- Local clone is on the right feature branch with upstream `origin/feature/ORD-315-order-note`.
- New commits appear on Bitbucket, not pushed directly to `main`.
- PR sets correct source/destination; reviewers see the code diff and test results.
- Branch restrictions and merge checks remain intact; admin privileges are not used to bypass the workflow.

## 15. Self-Check Questions

1. You created `feature/search` using the Create button on Bitbucket. Why doesn't `git branch` on your machine list this name yet?
2. You ran `git switch -c feature/search origin/main` without pushing. Can another teammate fetch `feature/search` from Bitbucket?
3. What is the specific effect of `-u` in `git push -u origin feature/search`?
4. Why is branching a feature from `origin/main` after `git fetch` usually safer than from a long-unupdated local `main`?
5. A repo has branch protections on `main`. Is Write permission enough to push directly to `main`?
6. A PR shows "No changes." What are the possible reasons?
7. What is the main difference between a branch and a fork when a contributor lacks push access to the source repo?
8. Does deleting a branch on Bitbucket automatically delete the local branch?

**Suggested Answers:** (1) the new branch exists on the remote; local must fetch and switch/checkout; (2) no; (3) publishes the branch and sets upstream tracking to `origin/feature/search`; (4) local `main` may be stale while freshly fetched `origin/main` reflects the remote; (5) no if branch restrictions block it; (6) no commits beyond base, commits not pushed, or wrong source/destination selected; (7) a fork is a separate repository with different ownership, whereas a branch lives in the same repo; (8) no, clean up local branches separately when safe.

## 16. Checklist and References

**Checklist Before Opening a PR**

- [ ] Verified workspace, repository, remote, and Read/Write permissions.
- [ ] Checked `git status`; no uncommitted changes lost.
- [ ] Identified exact base branch and PR destination branch.
- [ ] Followed branching model / branch naming conventions.
- [ ] Created branch cleanly **via UI or local**, avoiding unintended duplicates.
- [ ] If created in UI, ran `fetch` and local checkout with correct upstream.
- [ ] If created locally, ran `push -u` and verified branch appears on Bitbucket.
- [ ] Inspected diff, commits, and upstream via Git CLI.
- [ ] Pipeline/CI ran on the right branch and build status is recorded.
- [ ] PR has correct source/destination, reviewers, and merge checks per policy.
- [ ] No tokens, passwords, or secrets committed to the branch.

**Official Sources for Operational Reference:**

1. [Atlassian — Create and push a branch (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/): UI creation flow, fetch/checkout, commit, and push.
2. [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/): creating branches via Bitbucket, terminal/Jira, naming rules, deleting branches.
3. [Atlassian — Clone and make a change on a new branch](https://support.atlassian.com/bitbucket-cloud/docs/clone-and-make-a-change-on-a-new-branch/): cloning, checking out, and pushing branches.
4. [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): branch types/prefixes and model administration.
5. [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/) and [Configure branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): branch protection/merge checks.
6. [Atlassian — Branches, Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/branches-1791787541.html): creating from Data Center UI with Branch from/type/name.
7. [Git — git-switch](https://git-scm.com/docs/git-switch), [git-branch](https://git-scm.com/docs/git-branch), [git-push](https://git-scm.com/docs/git-push), [git-fetch](https://git-scm.com/docs/git-fetch): syntax, start-point, tracking, and publishing branches.
8. [Atlassian — Deploy with pull requests](https://support.atlassian.com/bitbucket-cloud/docs/deploy-with-pull-requests/): examples triggering Pipelines by branch/PR.

*Timeliness note:* Compiled from Atlassian and Git documentation reviewed in **December 2026**. UI, permissions, and Pipelines behavior may change by product/version/plan; verify actual repository menus and policies before applying in production.
