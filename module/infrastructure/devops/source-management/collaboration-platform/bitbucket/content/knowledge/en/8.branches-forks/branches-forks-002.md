# Configuring the Branching Model and Branch Naming Conventions

## 1. Lesson Objectives

When multiple people develop a Git repository on **Bitbucket Cloud**, if each member creates branches in their own style, the team will struggle to identify which branches are for feature development, bug fixes, release preparation, or urgent production fixes. A consistent **branching model** helps Bitbucket suggest branch types, naming prefixes, and appropriate source/destination branches when creating a branch or pull request (PR). Branch naming conventions make it easier for teammates, reviewers, Bitbucket Pipelines, and integrated tools like Jira to identify changes.

This lesson belongs to the **Branches and Forks** chapter of the Bitbucket collaboration module. After completing it, you will be able to:

- Distinguish **branch**, **branching model**, **default branch**, **branch restrictions**, and **merge checks**.
- Choose an appropriate model between a single integration branch and a model with `develop`, `release`, and `hotfix`.
- Set up a branching model at the **repository** or **project** level in Bitbucket Cloud with proper admin permissions.
- Define short, consistent branch naming conventions that can include a **Jira issue key**.
- Create branches via the Bitbucket UI or Git CLI, validate branch names, and open PRs to the correct target.
- Verify compatibility between branch conventions and branch restrictions, merge checks, Pipelines, and automation systems.

> **Scope:** UI instructions apply to **Bitbucket Cloud** at https://bitbucket.org and do not transfer verbatim to Bitbucket Data Center. Button labels may change as Atlassian updates the UI. Repository, project, workspace, Jira issue, and version names in examples are hypothetical.

## 2. Understanding the Role of the Branching Model

### 2.1. Git Branches and Branching Models

A **branch** is a named reference to a chain of commits in Git. For example, `main` holds the primary integration line and `feature/APP-123-search` holds commits developing a search capability. Branches live inside the same repository; a **fork** is an independent repository copy that may belong to another user or workspace. A repo's branching model does not turn forks into branches.

A **branching model** in Bitbucket is a configuration describing **branch roles and prefix patterns**, giving the UI options like `Feature`, `Release`, and `Hotfix` when creating branches, as well as suggesting source/destination branches in the PR creation workflow. It does not create new Git history by itself or force everyone into exact syntax when typing Git CLI commands.

| Concept | Purpose | Example |
| --- | --- | --- |
| **Default branch** | Default branch when opening Source or cloning per Git and repository settings. | `main` |
| **Development branch** in the branching model | Primary integration branch for features and default PR target in the workflow. | `main` or `develop` |
| **Production branch** | Branch representing released code per team process. | `main` in the Gitflow model |
| **Branch type/prefix** | Categorizes and suggests naming when creating branches. | `feature/`, `release/` |
| **Branch restriction/permission** | Controls who can write, merge, delete, or rewrite history on branches/patterns. | Block direct pushes to `main` |
| **Merge checks** | Verifies approvals, tasks, builds, and other conditions before merge. | Require passing build |
| **Pipelines branch rule** | Selects CI/CD jobs to run based on branch/PR names. | Pipeline for `release/*` |

**Core point:** Selecting `feature/` in the branching model helps users create consistent branches. To **enforce** push/merge limits, you must configure corresponding **branch restrictions**. To require testing before merge, you must configure **merge checks** and separate pipelines; enabling the branching model alone does not create those protections.

### 2.2. Two Common Git Flows

**Flow A — developing on one main branch with short-lived PRs (simple trunk-based/feature branching):**

~~~mermaid
flowchart LR
  M["main: integration branch"] --> F1["feature/APP-123-search"]
  M --> F2["fix/APP-124-typo"]
  F1 -->|"PR + review + CI"| M
  F2 -->|"PR + review + CI"| M
  M -->|"Tag + deploy"| P["Release"]
~~~

Suitable when the team integrates and releases frequently; `main` stays stable and feature branches are short-lived. With this approach, set the **development branch** appropriately to `main`; releasing can rely on separate tags/deployments and should align with how the production branch is configured in Bitbucket.

**Flow B — streamlined Gitflow with integration and release branches:**

~~~mermaid
flowchart TD
  MAIN["main: production"] --> DEV["develop: development"]
  DEV --> FEAT["feature/APP-123-search"]
  FEAT -->|"PR"| DEV
  DEV --> REL["release/2.4.0"]
  REL -->|"Release testing PR"| MAIN
  REL -->|"Sync release adjustments"| DEV
  MAIN --> HOT["hotfix/OPS-45-timeout"]
  HOT -->|"Emergency PR"| MAIN
  HOT -->|"Bring fix back"| DEV
~~~

Suitable for teams with clear release cycles needing separation between code under development and deployed code. The team must define how fixes from `release`/`hotfix` return to `develop` so changes are not lost. Arrows show intended policy; Git does not automatically merge just because a branching model is chosen.

| Criterion | Single integration branch flow | `main` + `develop` flow |
| --- | --- | --- |
| Long-lived branches | Typically `main` | `main` and `develop` |
| Feature PR target | `main` | `develop` |
| Release mechanism | From commit/tag on `main` via pipeline | From `release` to `main`, then synced back |
| Complexity | Low, fewer extra merge operations | Higher, requires managing release/hotfix branches |
| Best suited for | Continuous deployment, short feature branches | Scheduled releases, dedicated stabilization phase |

The team should choose **one primary flow** before configuring, avoiding setting `develop` in the UI while habits keep opening PRs directly into `main`.

## 3. Branch Types Supported by Bitbucket Cloud

In Bitbucket Cloud's branching model, Atlassian describes common branch types as follows:

| Branch type | Purpose | Suggested prefix | Example |
| --- | --- | --- | --- |
| **Development** | Integrates feature work, typically the PR target. | Specific branch name, often `main` or `develop` | `develop` |
| **Production** | Represents the released codebase line. | Specific branch name per team | `main` |
| **Feature** | Regular features or enhancements. | `feature/` | `feature/APP-123-search` |
| **Release** | Preparing a version or maintenance branch. | `release/` | `release/2.4.0` |
| **Bugfix** | Fixing bugs in the release/stabilization flow. | `bugfix/` | `bugfix/APP-124-fix-login` |
| **Hotfix** | Urgent fixes for production issues. | `hotfix/` | `hotfix/OPS-45-timeout` |

According to Atlassian documentation, **prefixes for Feature, Release, Bugfix, and Hotfix can be customized**, whereas Development/Production are selected by specific branch names rather than prefix patterns. Do not assume every `bugfix/...` branch automatically carries different privileges than `feature/...`: permission policies must be configured separately.

**Distinguishing Bugfix and Hotfix:** Teams can standardize `bugfix/` for defects found before release and `hotfix/` for issues already impacting a running environment. If the team releases continuously from `main`, `release/` or `bugfix/` may be unnecessary; do not enable extra types just because Bitbucket offers them.

## 4. Designing Your Team's Branch Naming Convention

### 4.1. Recommended Pattern

A pattern that is readable, searchable, and linked to work items:

~~~text
<branch-type>/<JIRA-KEY>-<short-description>
~~~

Valid examples following this convention:

~~~text
feature/APP-123-add-search-filter
bugfix/APP-124-fix-validation
hotfix/OPS-45-retry-timeout
release/2.4.0
feature/add-search-filter
~~~

Where:

- **Branch type** indicates the intent of the change, using the prefix configured in the team's branching model.
- **Jira issue key** such as `APP-123` should preserve exact characters and a real issue key if connected to Jira; do not invent keys or borrow from another project. Without Jira, use `feature/add-search-filter` or the ID from your actual work-tracking system.
- **Short description** should be 2–6 ASCII words without diacritics, separated by hyphens `-`, describing one clear goal.
- **Release version** should follow the team's release convention, e.g., `release/2.4.0`; avoid ambiguous release branch names like `release/new`.

Simple patterns without Jira can also be used:

~~~text
feature/add-search-filter
fix/timeout-on-checkout
docs/update-onboarding
chore/refresh-dependencies
~~~

**Note:** `fix/`, `docs/`, and `chore/` are **custom conventions defined by the team**. They are not necessarily default branch types in Bitbucket's branching model. To have the Bitbucket UI recognize a type, check which branch types the UI actually supports and their configured prefixes; supplemental conventions can be documented in CONTRIBUTING/README or enforced via CI lint.

### 4.2. Criteria for Good Branch Names

| Principle | Do | Avoid |
| --- | --- | --- |
| Clarity | `feature/APP-123-search-filter` | `feature/update`, `test1` |
| Focused scope | One branch per task or related change set | Bundling unrelated features under one name |
| Consistency | Stick to `feature/` or `hotfix/` | Mixing `feat/` and `feature/` without agreement |
| Git compatibility | Letters, digits, `-`, `/`, `.` in valid positions | Spaces, shell meta-characters, or invalid ref sequences |
| Automation-friendly | Predictable names for CI and review | Constantly shifting names or colliding with protection patterns |
| No data leakage | Issue keys/generic descriptions | Passwords, tokens, sensitive customer names in branch names |

Branch names can appear in PRs, build logs, URLs, webhook payloads, and team notifications. Avoid putting sensitive information in names because **deleting a branch does not guarantee erasing traces from all integrations and logs that already received events**.

### 4.3. Git Rules and How to Verify Before Creation

A branch name must be a **valid Git ref**. Git rejects several characters/patterns such as spaces, `~`, `^`, `:`, `?`, `*`, `[`, sequences `..` or `@{`, or path components ending in `.lock`. Do not start names with `-` or place `/` at the start/end. Avoid creating two branches with colliding prefixes such as `feature` and `feature/APP-123` in the same ref namespace.

Verify locally:

~~~bash
git check-ref-format --branch "feature/APP-123-add-search-filter"
git check-ref-format --branch "feature/APP-123 add search"
~~~

The first command must succeed; the second is rejected due to spaces. If a script generates branch names from Jira titles, sanitize unsafe characters and **validate the final string** instead of interpolating raw titles into shell commands.

**Git permits** many names that violate team conventions; for example, `experiment-x` may be syntactically valid. `git check-ref-format` checks only **Git validity**, not compliance with the team's branching model.

### 4.4. Jira Integration and Traceability

When Bitbucket Cloud is connected to Jira, creating a branch directly from a Jira work item/issue can take users to Bitbucket's branch creation screen with type/name suggested from the configured model. Including the exact Jira key in the branch name helps reviewers trace branches, commits, and PRs back to the corresponding work. Actual integration and matching behavior depend on how Jira/Bitbucket are configured; do not assume naming alone establishes links if the two systems are not integrated.

## 5. Configuring the Branching Model at the Repository Level

The operator needs **Repository admin** permissions. For example, workspace `acme-dev`, project `APP`, and private repository `checkout-api`. The team selects a model with development branch `develop` and production branch `main`.

### Step 1: Inspect Existing Data

1. Open the target repository in Bitbucket Cloud.
2. Go to **Branches** to confirm which branches actually exist, especially `develop` and `main`.
3. Check **Repository settings** and the current default branch. If the project does not yet have `develop`, create the actual branch via Git workflow before selecting it in the branching model.
4. Decide beforehand which model to use, which branch types to enable, and the exact prefix for each.
5. Check admin permissions and existing branch restriction/Pipelines rules to avoid conflicting with the new configuration.

### Step 2: Open and Save Configuration

1. From the repository name in the sidebar, select **More actions (⋯) → Settings**.
2. Under **Workflow**, select **Branching model**.
3. Choose the **development branch** and **production branch** per the team's plan, e.g., `develop` and `main`.
4. Enable the desired branch types, such as **Feature, Release, Bugfix, Hotfix**.
5. Review or adjust prefixes, e.g., `feature/`, `release/`, `bugfix/`, and `hotfix/`, then select **Save**.
6. Reload the settings page to confirm selections saved properly.

Official documentation: [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/).

### Step 3: Test Creating a Branch via UI

1. Return to the repository and select **Create → Branch**.
2. Select **Type: Feature** if the model is enabled.
3. Choose the right starting branch per workflow, e.g., `develop`.
4. Enter the descriptive name per convention (the UI may prepend the prefix automatically), such as `APP-123-add-search-filter`.
5. Check the **full** name the UI is about to create: `feature/APP-123-add-search-filter`; select **Create**.
6. Open **Branches** to confirm the branch exists with the exact name.

If Bitbucket reports the name already exists or is invalid, pick another appropriate name and check for prefix ref collisions. Bitbucket may normalize unsupported characters when creating from the UI/Jira; **read back the created branch name** instead of relying on what you typed.

### Step 4: Verify What the Configuration Means

On the PR creation page, verify that Bitbucket suggests source/destination per workflow; **still visually verify the destination branch**. In the Gitflow example, a PR from `feature/APP-123-add-search-filter` normally targets `develop`, not `main`. Suggestions do not mean PRs will be created or merged automatically.

If the team uses a single main branch, the development branch can be `main`; set the production target in the model and deployment approach consistently with the team's deployment guidelines.

## 6. Configuring the Branching Model at the Project Level

If multiple repositories in the same project share one workflow, configure it at the project level so the team shares a single standard.

### 6.1. Permissions and Process

Per current Atlassian documentation, **only a Workspace admin** has permission to configure a **project's branching model**. Do not assume having Repo admin permission lets you change conventions for all repos in the project.

1. Go to the workspace's **Projects** and open the target project, e.g., `APP`.
2. Next to the project name in the sidebar, select **More actions (⋯) → Settings**.
3. Under **Workflow**, select **Branching model**.
4. Select the development/production branches, branch types, and prefixes matching the shared workflow.
5. Select **Save** and review the configuration.

Documentation: [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/).

### 6.2. Project or Repository Level?

| Scenario | Configuration level to consider | What to verify |
| --- | --- | --- |
| Five services releasing together under Gitflow | **Project** | Matching `develop`/`main` branches across repos and uniform policy. |
| One experimental repo deploying continuously, unlike other repos | **Repository** | Actual options and project model inheritance; repo admin permissions. |
| Organization with dozens of projects using different workflows | **Project per product group** | Avoid forcing one workflow onto an unsuitable repo. |
| Team only wants to prevent pushes to `main` | **Branch restrictions** | A branching model alone is not an enforcement tool. |

If a repository shows a model inherited from the project, check the UI to see whether it uses the project configuration or a custom override; agree on overrides with the project owner. Do not customize away from the standard just for one convenient PR and forget to restore it.

### 6.3. Default Merge Behavior: Deleting the Source Branch

Bitbucket Cloud lets admins set **Delete source branch by default** in the project/repository branching model:

- **Off:** the delete-source-branch-after-merge checkbox is unchecked by default; Atlassian documents this as the default state.
- **On:** the checkbox is checked by default for **newly created PRs** after enabling, though the merger can toggle it if permitted.

This setting does not apply retroactively to existing PRs, nor does it apply if branch permissions forbid deleting the branch. Deleting the **remote** branch after merging does not delete **local** branches on teammates' machines and does not replace verifying that the changes are on the destination branch.

For short-lived `feature/` branches, On can be enabled if the team agrees. For `release/`, `main`, `develop`, or long-lived maintenance branches, protect them against accidental deletion.

## 7. Creating and Using Branches per Model via Git CLI

### 7.1. Creating a Feature Branch Locally

Assume the repo is cloned locally, Git/SSH or HTTPS is authenticated, and the integration branch is `develop`:

~~~bash
git switch develop
git pull --ff-only origin develop
git switch -c feature/APP-123-add-search-filter
git branch --show-current
~~~

If `develop` does not exist locally yet but exists on the remote, run `git fetch origin` and checkout/switch from it; do not create a brand-new `develop` from the wrong branch. For example:

~~~bash
git fetch origin
git switch --track origin/develop
~~~

After editing, testing, and checking diffs:

~~~bash
git status
git diff
git diff --check
git add src/search-filter.js
git diff --cached
git commit -m "feat: add search filter (APP-123)"
git push -u origin feature/APP-123-add-search-filter
~~~

**Files and commit messages are examples only.** Stage only files genuinely assigned to you; if the repo has no `src/search-filter.js`, substitute the real file. Never include secrets, customer data, or out-of-scope files in commits.

### 7.2. When the Branch Was Already Created on Bitbucket/Jira

When a teammate or learner already used **Create → Branch** on the web, the branch exists on the remote; **fetch and switch to that branch** instead of creating another branch with the same name from a different base.

~~~bash
git fetch origin
git switch --track origin/feature/APP-123-add-search-filter
git branch -vv
~~~

After checking out successfully, you can commit and `git push` using the upstream. If the local branch already exists, switch with `git switch feature/APP-123-add-search-filter`; do not run `--track` again.

### 7.3. Opening a PR and Verifying the Destination Branch

In Bitbucket Cloud:

1. Select **Create → Pull request** or open **Pull requests** and create a PR via the UI.
2. Set **source** to `feature/APP-123-add-search-filter` and **destination** to `develop` for the Gitflow example, or `main` for a single-branch model.
3. Document the purpose, Jira key if applicable, list of changes, tests run, and reviewers.
4. Inspect the **Diff/Commits** tab to ensure no out-of-scope changes are included.
5. Wait for code review, merge checks, and Pipelines per policy before merging.

**Branch type does not substitute for PR target:** Even when Bitbucket suggests values from the branching model, the PR author must verify final source/destination to avoid merging a feature directly into the production branch in a multi-branch workflow.

## 8. Using Branch Restrictions to Protect the Workflow

### 8.1. Branching Model Only Classifies; Branch Restrictions Enforce Permissions

Under **Repository settings → Workflow → Branch restrictions**, admins can set rules by **branch name**, **name pattern**, or configured **branch type**. Project level also offers **Branch restrictions** to apply uniformly across repositories in the project.

Example team policy set:

| Branch or pattern | Desired rule | Implementation |
| --- | --- | --- |
| `main` | Only the release group can merge; restrict direct pushes. | Branch restriction for `main`. |
| `develop` | Developers open PRs here; restrict direct pushes if team requires. | Branch restriction for `develop`. |
| `release/*` | Only maintainers/release managers can edit and merge. | Rule by branch type or name pattern, per UI capability. |
| `feature/*` | Developers can push their own branches; PRs require review. | Repo Write permission plus review/merge checks. |
| `hotfix/*` | Only personnel assigned to handle production hotfixes. | Team hotfix permissions and approval process. |

In the Cloud UI, the general steps are to select **Add a branch restriction**, specify the branch or pattern, and configure **Write access**, **Merge access via pull requests**, and related conditions. Inspect all overlapping rules; a `*` pattern can interact with a `main` rule, so do not guess that the newest rule overrides all older rules.

Sources: [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/), [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/).

### 8.2. Merge Checks Differ from Branch Restrictions

**Branch restrictions** limit who can push/merge/modify branches; **merge checks** set conditions on PRs (such as required approvals, no unresolved tasks, or passing builds). Some checks can be **advisory**, while **preventing merges when checks fail** depends on features/service plan, such as Bitbucket Premium.

For example, `main` requires:

1. The merger belongs to an authorized group.
2. The PR has been reviewed by the required number of reviewers.
3. The test pipeline for the latest commit passes.
4. Critical review tasks are resolved.

Check on the PR page whether the system is **suggesting** or **enforcing** conditions. Do not claim a branch is fully protected just because a warning check appears.

### 8.3. How to Test Effectiveness on a Lab Repo

1. Prepare a **private test repo** with `main` or `develop` and two authorized accounts: developer and maintainer.
2. Confirm the developer has Write on the repository, while a branch restriction blocks direct pushes to the protected branch.
3. Developer creates `feature/APP-123-add-search-filter` and pushes a non-sensitive test commit.
4. Open a PR to the right target; verify restrictions/merge checks are displayed.
5. Maintainer reviews and merges when conditions permit; verify the commit appears on the destination.
6. Record actual results with identities, branches, and specific rules; clean up the test branch per team process.

Never run a test push to production `main` or use `git push --force` to prove a rule rejects it. If lacking permissions to test, record **NOT RUN** rather than making a certain claim.

## 9. Connecting Naming Conventions with Bitbucket Pipelines

The branching model helps humans classify branches. **Bitbucket Pipelines** reads `bitbucket-pipelines.yml` in the repository and can trigger by branch/PR name or other conditions. The two systems **do not automatically synchronize rules** just because they share prefixes.

Minimal pipeline example **that only prints messages** to illustrate matched branches; teams must replace commands with real builds/tests and verify configuration per project tech stack:

~~~yaml
pipelines:
  branches:
    main:
      - step:
          name: Test main
          script:
            - echo "Run checks for main"
    "release/*":
      - step:
          name: Test release branches
          script:
            - echo "Run checks for release"
  pull-requests:
    "**":
      - step:
          name: Check pull requests
          script:
            - echo "Validate PR changes"
~~~

**Example only:** Running pipelines requires Bitbucket Pipelines to be enabled, valid repository configuration, and suitable runners/execution capacity. A PR's build status matters to merge checks only if the rule evaluates the intended build/status.

When changing prefix `release/` to `rel/` in the branching model, audit:

- Patterns under `pipelines: branches:`, external CI/CD jobs, and deployment rules.
- Branch restrictions, reviewers, and merge checks applied by branch type or pattern.
- Webhook receivers, automations, release scripts, and dashboards depending on branch names.
- Branch creation workflows from Jira or IDEs and onboarding documentation.

Do not assume editing a prefix in the UI automatically **renames existing Git branches** or updates all pipelines. Renaming branches is a separate change that can impact PRs, teammates' clones, and integration paths; coordinate before making it.

## 10. Common Errors and Diagnostics

| Scenario | Cause to inspect | Resolution |
| --- | --- | --- |
| **Branching model** is not visible | Account lacks admin permission or is on the wrong repository/project level page. | Check permissions, open **Settings → Workflow → Branching model**. |
| Project admin cannot save project-level model | Current Cloud documentation requires **Workspace admin** for this action. | Ask a workspace admin to configure the project; repo admins can manage at repo level per permissions. |
| UI does not suggest expected prefix | Type disabled, settings unsaved, or repo overrides project config. | Confirm active type/prefix on effective model, test creating a branch via UI. |
| Branch from Jira appears with unexpected name | Incomplete Jira/Bitbucket integration or characters normalized in name. | Check integration, Jira key, and actual created branch name. |
| `fatal: ... is not a valid branch name` | Name violates Git ref rules. | Run `git check-ref-format --branch` and fix the name. |
| `cannot lock ref ... 'feature' exists` | Existing `feature` branch collides with `feature/...` namespace. | Check existing refs on repo; rename according to plan—do not carelessly delete active branches. |
| Git CLI creates names without prefixes | Branching model assists conventions/suggestions; CLI still creates any valid Git ref. | Train team, add convention checks in CI/process if enforcement is needed. |
| Can push feature but cannot push `main` | Branch restriction protects the destination branch. | Submit changes via PR per policy; do not attempt to bypass rules. |
| PR auto-selects wrong destination | Development branch in model differs from expectations or user picked another branch. | Manually verify source/destination before creating PR. |
| PR warns of missing approvals yet still merges | Check may be in recommend mode, not enforced. | Check plan/features and merge checks configuration. |
| Release pipeline does not run | Prefix changed, branch name misses pattern, or pipeline disabled. | Compare actual branch with `bitbucket-pipelines.yml` and pipeline status. |
| Branch deletion after merge behaves unexpectedly | Delete-by-default off, applies only to new PRs, or blocked by branch permissions. | Inspect model, when PR was created, and branch deletion rules. |
| Source branch deleted on remote but still exists locally | Deleting branch on Bitbucket does not delete local. | After confirming merge, safely clean up local and prune remote-tracking refs. |

## 11. Practice Exercise: Standardizing Branches for a Development Team

**Context:** A retail application team has workspace `acme-dev`, project `APP`, and private repository `checkout-api`. The team uses two long-lived branches: `main` holds released code and `develop` is the integration branch. New members often create branches like `task1`, `bugfix-login`, or `new-feature`. Those names hinder traceability and release pipelines are inconsistent.

**Tasks:**

1. Record the actual default branch, existing branch list, and long-lived branches needing protection.
2. Select the **streamlined Gitflow** model: development is `develop`, production is `main`; enable Feature, Release, Bugfix, and Hotfix.
3. Propose prefixes `feature/`, `release/`, `bugfix/`, `hotfix/` and the rule `<type>/<JIRA-KEY>-<description>` when Jira is used.
4. With an admin account, configure the model on a **lab repository** and test **Create → Branch** of type Feature named `APP-123-add-discount` from `develop`. If tasked with standardizing project-wide, ask a **Workspace admin** to configure at the project level.
5. Locally, validate the name with `git check-ref-format --branch`, fetch the created branch (or create a dedicated branch if not yet created), then push a sample commit.
6. Open a PR with source `feature/APP-123-add-discount` and destination `develop`. Record UI suggestions and verify the exact destination.
7. Review/design branch restrictions for `main`, `develop`, `release/*`; distinguish permission rules from merge checks.
8. Check Pipelines configuration has patterns for `release/*` and PRs per team requirements (do not run production deployment in the lab).
9. After review and merge in the lab repo, verify whether the source branch is pre-selected for deletion per configuration.

**Report Template (no secrets):**

~~~text
Workspace / Project / Repository: ...
Team model selected: Single branch / main + develop
Actual default branch: ...
Development branch: ...
Production branch: ...
Enabled branch types: ...
Saved prefixes: ...
Test branch name: ...
git check-ref-format: PASS / FAIL
Branch created via: UI / Jira / Git CLI
PR source → destination: ...
Branch restrictions verified: ...
Merge checks: Recommend / Enforce / N/A
Pipelines rule matches branch name: Yes / No / N/A
Delete source branch by default: On / Off
Verified source branch after merge: Yes / No / Not yet merged
Issues requiring admin resolution: ...
~~~

### Evaluation Criteria

| Criterion | Passing when |
| --- | --- |
| **Appropriate model** | Distinguishes development/production and explains rationale for single-branch vs. `main` + `develop`. |
| **Consistent convention** | Includes prefix, Jira key if used, short description; name is a valid Git ref. |
| **Right configuration level** | Knows who can edit repository vs. project models; selections saved accurately. |
| **Git/PR flow** | Creates branch from right base and targets right destination when opening PR. |
| **Change control** | Distinguishes branching model from restrictions and checks; no direct push to protected branches. |
| **CI/CD alignment** | Identifies Pipelines/webhook/automation patterns needing updates when changing prefixes. |
| **Branch lifecycle** | Checks and cleans up short-lived branches post-merge per policy without deleting long-lived branches. |

## 12. Key Takeaways

- **Branching model** tells Bitbucket which branch types the team uses, suggested prefixes, and development/production branches to assist branch and PR creation.
- **Default branch** is a separate setting; selecting a development branch in the model does not automatically create `develop`, alter history, or replace access permissions.
- Use meaningful names such as `feature/APP-123-add-search-filter`; validate Git names with `git check-ref-format --branch` and use actual work Jira keys.
- **Project branching model** standardizes multiple repositories and requires **Workspace admin** permissions per Atlassian docs; **repository branching model** requires **Repository admin**.
- To protect `main`, `develop`, or `release/*`, combine **branch restrictions**, **merge checks**, and build statuses; the branching model alone does not enforce the workflow.
- When changing prefixes or PR targets, check **Bitbucket Pipelines, webhooks, runners, CI/CD scripts, and Jira integrations** so collaboration and release pipelines do not drift out of sync.

## Official References

- [Atlassian — Branch a repository](https://support.atlassian.com/bitbucket-cloud/docs/branch-a-repository/)
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/)
- [Atlassian — Create and push a branch](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Atlassian — Workflow for Git feature branching](https://support.atlassian.com/bitbucket-cloud/docs/workflow-for-git-feature-branching/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Create and push a branch from Jira](https://support.atlassian.com/bitbucket-cloud/docs/create-and-push-a-branch/)
- [Atlassian — Pipelines start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
