# Navigating Source Code, Pull Requests, and Settings Areas in Bitbucket

> **Scope:** Bitbucket Cloud, in the **Getting Started** chapter of the **COLLABORATION_BITBUCKET** learning path. This lesson focuses on how to locate and read the UI before modifying code or settings. Button labels and positions may vary depending on UI version, access permissions, and service plan.

Bitbucket is a Git-based collaborative development platform. A team typically uses a **workspace** to group members and projects, a **repository** to store code and Git history, **branches** to develop changes, **pull requests (PRs)** to discuss and review before merging code, and **Settings/Pipelines** areas to govern workflows. Knowing what question each area answers helps you inspect changes without confusing source code, the version being viewed, access permissions, and deployment status.

## Learning Outcomes

After this lesson, you will be able to:

1. Navigate from a workspace to a project, repository, branch, and specific source file.
2. Distinguish between **Source**, **Commits**, **Branches**, and **Pull requests**; explain the data displayed in each area.
3. Open a PR and identify source/destination branches, code diffs, discussions, reviewers, and check statuses.
4. Identify where to find configurations at the workspace, project, repository, and Git file levels, avoiding changes in the wrong scope.
5. Locate where to monitor Pipelines, webhooks, and runners when investigating CI/CD workflows.

**Prerequisites:** Have a Bitbucket Cloud account and view access to a sample repository. UI read operations do not require administrative permissions; creating branches, opening PRs, editing settings, or merging depends on granted permissions.

## 1. Navigation Map: From Team to Source File

Imagine a team developing the `payment-api` service:

```text
Bitbucket Cloud
└── Workspace: acme-platform
    ├── Project: BACKEND
    │   ├── Repository: payment-api
    │   │   ├── Source
    │   │   │   ├── branch: main
    │   │   │   └── src/, tests/, README.md, bitbucket-pipelines.yml
    │   │   ├── Commits
    │   │   ├── Branches
    │   │   ├── Pull requests
    │   │   ├── Pipelines / Deployments (if enabled)
    │   │   └── Repository settings
    │   └── Repository: invoice-worker
    └── Workspace settings
```

This is an **illustrative example**, not a pre-existing workspace or repository for learners. A project groups related repositories; a repository is an independent Git store containing its own files, branches, commits, and PRs. A single account can belong to multiple workspaces, so always verify the current workspace before taking action.

A Bitbucket Cloud repository URL typically has the structure:

```text
https://bitbucket.org/<workspace-id>/<repo-slug>/
```

For example, when reporting a bug, send the URL of the **exact repository/PR/commit** so teammates open the same location; a filename alone is insufficient because multiple branches may contain the same file.

| Level/Area | Managed or Displayed Objects | Practical Question |
| --- | --- | --- |
| **Workspace** | Members, groups, projects, and repositories in the workspace | Which workspace am I in? Who manages the shared scope? |
| **Project** | Collection of repositories and optional project-level permissions | Which project group does this service's repository belong to? |
| **Repository** | Git source code, history, and settings of one code store | Did I open the right code repository to work in? |
| **Source** | Directory/file tree at the selected branch or commit | Which version of the file is currently being displayed? |
| **Commits / Branches** | Change history / development branches | Has the change been committed, and which branch is it on? |
| **Pull requests** | Merge proposals, reviews, comments, checks | What is the team proposing to merge into which branch? |
| **Settings** | Permissions, branch policies, automation, integrations | Which rule needs adjustment, and at what level? |

**How to orient yourself:** from your avatar or workspace list, choose the appropriate workspace; open **Projects** or **Repositories**, select the repository; then use the repository navigation bar to open **Source**, **Commits**, **Branches**, or **Pull requests**. Depending on layout, items may appear in a sidebar or another menu.

## 2. Identifying the Source Code Area (Source)

Open the repository and select **Source**. This is where you view the **contents of a Git revision** in the browser.

Observe four elements:

- **Branch/commit selector:** usually above the file tree. If `main` is selected, you see the file state of the `main` branch; switching to `feature/validate-payment` may show different contents.
- **Directory tree and path (breadcrumb):** shows the file location, such as `src/api/payment.ts`. Click a folder to drill down, or click the breadcrumb to move back up.
- **File content pane:** displays code or preview, possibly with options to view history or edit when you have sufficient permissions.
- **Commit info:** links to the associated commit, useful for verifying whether a change has been recorded in Git.

For example, a service repository might contain:

```text
payment-api/
├── README.md                 # Project guide
├── src/                      # Application code
│   └── api/payment.ts
├── tests/                    # Tests
│   └── payment.test.ts
├── .gitignore                # File patterns ignored by Git
└── bitbucket-pipelines.yml   # CI/CD workflow definition if Pipelines is used
```

Folder names like `src/` and `tests/` are only conventions of the example project, **not** a mandatory Bitbucket structure.

### One File, Two Versions

Suppose `main` contains:

```typescript
export const isValidAmount = (amount: number) => amount > 0;
```

Whereas `feature/validate-payment` contains:

```typescript
export const isValidAmount = (amount: number) =>
  Number.isFinite(amount) && amount > 0;
```

In **Source**, you select each branch to view the **entire state of the file** on that branch. To clearly see which lines are added, removed, or modified in a proposed change, open **Pull requests → Files changed**, or select a commit to view the commit diff.

> **Important distinction:** Bitbucket's Source view does not show uncommitted local changes on your machine. Locally edited files that have not been `git commit`-ed and `git push`-ed will not appear on the remote repository yet.

## 3. Reading Commits and Branches

**Commits** is the history of change snapshots recorded in Git. The list typically helps identify the short commit hash, message, author, timestamp, and related branch. Open a commit to inspect the diff introduced by that commit.

**Branches** lists the branches; here you find branch names and can inspect a feature's development branch. A branch is actually a reference to a commit in Git, not a second repository.

| Section | Shows | When to Open |
| --- | --- | --- |
| **Source** | File state at the selected branch/commit | Reading code or locating config files |
| **Commits** | Individual commits and their diffs | Finding which change was recorded and by whom |
| **Branches** | List of branches in the repository | Identifying feature branches, target branches, and existing branches |
| **Pull requests** | Set of changes proposed to merge from source into destination | Reviewing all changes and discussing before merging |

Example local Git workflow on a developer workstation:

```bash
git switch main
git pull
git switch -c feature/validate-payment
# Edit files and run tests locally
git add src/api/payment.ts tests/payment.test.ts
git commit -m "Validate payment amount"
git push -u origin feature/validate-payment
```

After pushing, check **Branches** to find `feature/validate-payment`, **Commits** to find the new commit, and then create a PR proposing to merge into `main`. The actual target branch name depends on repository convention; many projects do not use `main`.

## 4. Identifying the Pull Requests and Code Review Area

A **pull request (PR)** proposes merging changes from a **source branch** into a **destination branch**. A PR is neither a repository copy nor does it automatically mean the code has been merged or deployed.

Example:

```text
Repository: payment-api
Source:      feature/validate-payment
             │
             └── Pull request #42: "Validate payment amount"
                                      │
Destination: main  ◄──────────────────┘
```

### 4.1. PR List

From the repository, open **Pull requests**. Depending on the UI, you can search or filter open or completed PRs. On the list page or detail page, read at minimum:

- **Title / Description:** rationale for the change, context, and verification steps.
- **Source → Destination:** the branch supplying code and the branch receiving code; this must be verified before merging.
- **Author / Reviewers:** who created the proposal and who is asked to review it.
- **State:** commonly `Open`, `Merged`, `Declined`; `Open` may still need revisions or be waiting on conditions.
- **Build status / Merge checks:** indicators of automated checks or merge conditions, if configured on the repository.

Do not assume “ready to release” merely because a PR is approved. Releasing also depends on testing, deployment workflows, and team policies.

### 4.2. Three Key Areas Inside a PR

Bitbucket Cloud PRs currently feature **Overview**, **Files changed**, and **Commits** areas; exact placement may vary with UI updates.

| PR Area | Content to Inspect | Verification Question |
| --- | --- | --- |
| **Overview** | Description, Activity, discussions, review status, and tasks | Why make the change? Which issues remain unresolved? |
| **Files changed** | File diffs, file tree, line/file comments | Which lines changed and what logic is affected? |
| **Commits** | Commits belonging to the PR | What additions or revisions were made? |

When reviewing **Files changed**:

1. Verify source/destination first to avoid reviewing against the wrong branch.
2. Use the file tree to review all affected files, including tests and configurations.
3. In diffs, `+` typically marks added lines and `-` marks removed lines; you can switch between *unified* and *side-by-side* views.
4. Read changes in context and open the full file if the diff snippet is insufficient.
5. Comment on the exact line or entire file; for required fixes, create a **task** if your team uses them.
6. When the author pushes follow-up commits, inspect the new diff and open discussions before concluding.

**Approve** expresses a reviewer's sign-off. **Merge** is the action of integrating changes into the target branch. **Decline** closes the current proposal without merging. Whether approval is mandatory before merging is governed by merge checks and repository permissions; the Merge button may be restricted by permissions, conflicts, or failing checks.

### 4.3. Example: Reading a PR with Failing Checks

Suppose PR #42 displays:

```text
Title: Validate payment amount
Source: feature/validate-payment  → Destination: main
Files changed: 2
Review: 1 reviewer approved
Pipeline: failed
Outstanding tasks: 1
```

You can conclude that **one person approved**, yet the PR **should not yet be considered compliant with team requirements** because the pipeline is failing and an outstanding task remains. If merge checks are enforced, Bitbucket may block merging. The author needs to open **Pipelines** to inspect logs, resolve the task, push a fix commit, and re-verify.

A common mistake is looking only at the approval badge while overlooking the target branch or config files at the bottom of the diff list.

## 5. Finding the Right Settings Area

In Bitbucket, **Settings** can refer to multiple levels. Before making changes, determine the blast radius:

| Scope | Typical Path in Bitbucket Cloud | Configuration Examples |
| --- | --- | --- |
| **Workspace settings** | Select workspace, open **Settings** / gear icon, then **Workspace settings** | User groups, workspace administration, shared variables for Pipelines |
| **Project settings** | Open **Projects**, select project, **… → Settings** | **Project permissions** for repositories within the project |
| **Repository settings** | Open repository, select **…** next to the repository name in the sidebar, then **Settings** | Repo permissions, branch permissions, merge checks, webhooks, Pipelines settings |
| **Files in Source** | Open the file on the right branch in the repository | `.gitignore`, `README.md`, `bitbucket-pipelines.yml`, application code or config files |

**Navigation rule:** to adjust policies for a **repository**, start in Repository settings; for permissions spanning an **entire project**, check Project settings; to manage **member groups/shared variables**, check Workspace settings. Configurations stored in Git are reviewed and modified via commits like regular code.

### 5.1. Access Permissions and Branch Rules

In **Repository settings**, users with administrative permissions may see:

- **Repository permissions:** view (`Read`), contribute (`Write`), and administer (`Admin`) permissions for users/groups. Project-level permissions may apply across multiple repositories.
- **Branch restrictions:** restrict who can push to or merge into branches or branch patterns such as `main` or `release/*`.
- **Merge checks:** recommend or enforce pre-merge conditions such as approvals, resolved tasks, or passing build status, depending on configuration/plan.
- **Default reviewers / Pull request settings:** help organize reviewers and how the team reviews changes.
- **Merge strategies:** how history is created upon merging, such as merge commit or other repository-allowed strategies.

Specifically, `Write` permission does not guarantee pushing directly to `main`: branch restrictions may limit that action. If you cannot find a Settings menu or cannot edit it, check your permissions and role first; do not try to circumvent branch policies.

### 5.2. Distinguishing Pipeline Config in Git from Bitbucket Settings

**Bitbucket Pipelines** runs CI/CD steps; pipelines are usually defined in `bitbucket-pipelines.yml` in the repository. There are two places to check:

| Question | Where to Open? |
| --- | --- |
| Which build/test commands should the pipeline run? | **Source → `bitbucket-pipelines.yml`** on the relevant branch |
| Did the latest run succeed or fail? | Repository **Pipelines**, select the run, and inspect each step and log |
| Where are repo environment variables or deployment configs stored? | **Repository settings → Pipelines → Repository variables / Deployments** |
| Are there variables shared across multiple repositories? | **Workspace settings → Pipelines → Workspace variables** |
| Does the job run on a team-managed runner? | The **Runners** area in the appropriate Pipelines settings, if enabled |

Simple example Pipeline file to recognize in Source:

```yaml
image: node:22

pipelines:
  default:
    - step:
        name: Test
        script:
          - npm ci
          - npm test
```

This is an **illustrative example**, suitable only for repositories with a Node.js project and an `npm test` command. Editing `bitbucket-pipelines.yml` is a code change that may require a PR and review; updating **Repository variables** values is a UI configuration action requiring appropriate permissions and separate access controls.

**Security:** never place tokens, passwords, or secret keys directly in YAML files or commits. Use secured variable mechanisms and limit administrative access; never copy secret values into PR descriptions or logs.

### 5.3. Where Are Webhooks, Runners, and Deployments Located?

- **Webhooks:** typically under **Repository settings → Webhooks** (possibly under *Workflow*). Webhooks send events such as pushes or PRs to a receiving URL; inspect subscribed triggers, endpoint, and secret if the integration requires authentication. Only repository administrators can create webhooks.
- **Runners:** execution agents that run Pipelines jobs on team-managed infrastructure. View **Pipelines → Runners** in repository or workspace settings depending on runner type and permissions; do not confuse runners with code in Source.
- **Deployments:** view deployment environments/activity in the repository's **Deployments** section. Environment settings and deployment variables live in Pipelines/Deployments settings; deployment restrictions may depend on service plan.

Distinguish three concepts: a **Pipeline run** is the execution of jobs; a **webhook** is an event notification sent to another service; a **runner** is where certain jobs execute. A successful Pipeline run alone does not prove that the version running in production has been updated.

## 6. An End-to-End UI Inspection Walkthrough

Scenario: a teammate asks you to check the “validate payment amount” change before merging.

1. **Confirm scope:** switch to workspace `acme-platform`, project `BACKEND`, repository `payment-api`; check the repository title to confirm you are in the right repo.
2. **Read current code:** open **Source**, select target branch `main`, find `src/api/payment.ts`; note how the application currently handles amounts.
3. **Find feature branch:** go to **Branches**, locate `feature/validate-payment`; confirm it belongs to the current repository.
4. **Inspect commits:** go to **Commits** or open the branch/PR commit list; observe messages and follow-up commits.
5. **Open the PR:** go to **Pull requests**, find the PR with source `feature/validate-payment` and destination `main`; read the title, description, and reviewers.
6. **Read the diff:** open **Files changed**, inspect changes in both source code and test files; add comments if `NaN` handling or edge-case inputs need clarification.
7. **Check review state:** read **Overview**, unresolved tasks, approval status, and discussion threads.
8. **Check CI:** if build status is present, open **Pipelines** to confirm test results; if the pipeline failed, inspect the failed step's log.
9. **Find merge rules:** if permitted, view **Repository settings → Branch restrictions / Merge checks**; if not permitted, ask a repository admin about applicable policies.
10. **Conclude review:** clearly state source/destination, key files, test results, and open issues; approve only after reading and verifying compliance with team criteria.

A good review note might be:

> PR #42 `feature/validate-payment` → `main`: reviewed 2 changed files. Validation handles `NaN`; needs a test case for `Infinity`. Pipeline currently fails on the test step, so it must be fixed and re-run before requesting merge.

This note links directly to **location** (repo/PR), **evidence** (diff/test), and **next action**, avoiding vague remarks like “needs another check.”

## 7. Quick Lookup When Lost in the UI

| You want to know… | Look in… | Key reminder |
| --- | --- | --- |
| What does `README.md` on `main` say? | **Source**, select `main` | Check the branch selector before reading |
| Who introduced a specific change? | **Commits**, open the corresponding commit | Commit author and PR author may differ |
| Which branches currently exist? | **Branches** | Branch existence does not imply a PR exists |
| Which exact lines is a PR changing? | **Pull requests → Files changed** | Diff shows changes relative to the destination branch |
| What did reviewers discuss and what tasks remain? | **Pull requests → Overview** | Reviews/comments/approvals are distinct signals |
| Why can't this be merged? | **PR checks/status** and **Repository settings → Merge checks/Branch restrictions** | Could be permissions, conflicts, tasks, approvals, or build |
| Who has push access to the repository? | **Repository settings → Repository permissions**, also check project | Repo permissions may combine with project/branch policies |
| Why did the CI tests fail? | **Pipelines**, select the run and step | CI logs differ from Source contents |
| Which file defines the CI commands? | **Source → `bitbucket-pipelines.yml`** | File must exist on the active branch |
| Which system receives push events? | **Repository settings → Webhooks** | Check triggers and endpoint |
| Which environment secrets does the pipeline use? | **Repository/Workspace settings → Pipelines variables** | Do not and need not copy secret values just to verify locations |
| Why can't I see a menu item? | Check workspace/repo, **…** menu, permissions, and enabled features | UI varies by role or service plan |

## 8. Self-Check Practice Exercises

**Exercise A — Read-only, no repository modifications**

Using a repository you have view access to, perform and record:

1. Workspace name, project, repository, and default branch.
2. Path to one source code file and one test file (if present).
3. Short hash and message of the latest commit on the active branch.
4. Names of two existing branches, or explain if the repository only has one branch.
5. One open PR (if available): source, destination, state, number of files changed, and where to view comments. If none exist, describe where you would open the PR list.
6. Navigation path to **Repository settings**, **Pipelines**, and **Webhooks** if your permissions allow viewing them.

**Exercise B — Practice on a team sandbox repository (if permitted)**

Create branch `feature/readme-navigation`, edit one line in `README.md`, commit/push, and open a PR against the default branch. In the PR, point out the differences between **Source**, **Files changed**, and **Commits**. Ask someone to review and check the Pipeline status if enabled. Do not merge or alter branch protection settings unless assigned to do so.

### Completion Criteria

You have completed this lesson when you can answer without guessing:

- “Which repository and branch am I viewing?”
- “Is this the current file content, a single commit diff, or a PR diff?”
- “From where to where does this PR propose to merge, who is reviewing, and what conditions remain?”
- “Is the target configuration in Git, repository settings, project settings, or workspace settings?”
- “Which page must I open to inspect a CI run and webhook events?”

## Official References

- [Configure repository settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-repository-settings/)
- [Add, edit, and commit to source files — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/add-edit-and-commit-to-source-files/)
- [List branches in a repository — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/list-branches-in-a-repository/)
- [Create a pull request for review — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request-for-review/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Manage webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
