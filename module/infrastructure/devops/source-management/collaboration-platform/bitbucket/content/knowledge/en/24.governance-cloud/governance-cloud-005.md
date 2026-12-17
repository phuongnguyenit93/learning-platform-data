# Standardizing Project and Repository Configurations Across Multiple Teams

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, learners organize software development collaboration on Bitbucket Cloud using workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls. When a workspace spans multiple teams and dozens or hundreds of repositories, letting every team configure settings independently causes **configuration drift**: repository A requires reviews while B allows direct merges; service C runs CI while D has no branch protection; a new team creates a repo inside the wrong project and inherits broader access than intended.

This lesson belongs to the **Cloud Governance** chapter and answers the question: **How do you design, apply, audit, and maintain a unified baseline of project/repository standards while still allowing justified team-level exceptions?**

After completing this lesson, you will be able to:

1. Distinguish **workspace, project, and repository** and Bitbucket Cloud's configuration layers.
2. Create a **baseline** covering permissions, branch naming, pull requests, reviewers, merge checks, CI, secrets, webhooks, runners, and security.
3. Understand what is **applied directly from a project**, what has **specific inheritance/override behavior**, and what can only be configured at the **repository or workspace** level.
4. Recognize that **project branch restrictions cannot be relaxed solely via repository rules**, whereas project default reviewers or merge strategies behave differently depending on the configuration type.
5. Establish a workflow for creating/moving repositories between projects and checking permission and settings impacts.
6. Measure configuration drift, build a testing matrix, and establish an exception-approval and recovery process.
7. Use the UI and REST API **in a read-only/inventory capacity**, avoiding bulk automated writes without approval.
8. Practice classifying configurations, remediating drifted repositories, and planning a multi-team rollout.

> **Scope:** Uses **Bitbucket Cloud** (not Bitbucket Data Center), per Atlassian documentation checked on **15/12/2026**. Workspace name `team-platform`, projects, groups, and repositories are all fictional examples. Permissions, plan pricing, UI paths, modules, and REST scopes may change; verify official documentation before applying. Do not alter permissions, disable branch protections, or bulk-update live repositories on a real workspace to test this lesson.

## 1. Why Standardization Matters in a Multi-Team Workspace

### 1.1. Every Repository Is a Change Boundary

A workspace may look like:

~~~text
Workspace: team-platform
│
├── Project: CORE
│   ├── orders-api
│   ├── payment-api
│   └── shared-contracts
│
├── Project: MOBILE
│   ├── mobile-ios
│   └── mobile-android
│
└── Project: PLATFORM
    ├── infrastructure-live
    ├── ci-templates
    └── internal-tools
~~~

Suppose each team configures independently:

| Topic | `orders-api` | `mobile-ios` | `infrastructure-live` |
| --- | --- | --- | --- |
| Main branch | `main` | `master` | `main` |
| Direct push | Blocked on main | Allowed for many users | Platform team only |
| Review | 2 approvals | Not required | 2 approvals + platform |
| CI | Build/test | Run manually | Validate IaC |
| Secrets | Deployment-scoped | Repository-scoped | Long-lived workspace-scoped |
| Merge strategy | Squash | Merge commit | Merge commit |
| Webhook | Inventoried | Unclear owner | Old URL with no maintainer |
| Fork | Private with restrictions | Unchecked | Allowed by default |

Some differences are **legitimate for the project type**; others are **governance failures**. The goal is not forcing every repo to look identical, but establishing a **mandatory minimum baseline** alongside **approved variations**.

### 1.2. Risks of Configuration Drift

- New repos accidentally left **Public** or with unintended forking enabled.
- Branch `main` lacks branch restrictions, allowing Write users to force-push or delete the branch.
- Reviewers are not added to PRs or nobody owns code accountability.
- Merge checks only display warnings under the current plan rather than actually blocking merges.
- CI tests run against stale commits rather than the PR's **last commit**.
- Shared workspace Pipelines variables leak across too many repositories.
- Webhooks, access tokens, or self-hosted runners lack owners and expiration dates.
- A repository is moved to another project without re-evaluating project permissions and branch restrictions.
- Project merge strategy changes, yet existing repositories retain local overrides.
- Without an inventory, proving security compliance across the entire workspace is nearly impossible.

### 1.3. Standardization Is a Continuous Cycle

~~~mermaid
flowchart TD
    A["Define baseline and owners"] --> B["Classify projects / repositories"]
    B --> C["Create config and policy templates"]
    C --> D["Test in sandbox + impact check"]
    D --> E["Roll out by small cohorts"]
    E --> F["Measure effective state / drift"]
    F --> G{"Meets baseline?"}
    G -->|"Yes"| H["Periodic review / new repo onboarding"]
    G -->|"No"| I["Investigate and fix or approve exception"]
    I --> F
    H --> F
~~~

**Key point:** Writing a standards document does not automatically change Bitbucket settings. You need owners, enforcement mechanisms, verification, and drift reporting.

## 2. Three Organizational Layers: Workspace → Project → Repository

### 2.1. Workspace Is the Organizational Boundary

A workspace aggregates projects, repositories, users, and shared settings such as:

- Workspace membership/groups and administrative privileges.
- Workspace access controls (some capabilities require Premium).
- Workspace Pipelines variables and workspace runners.
- Workspace-level integrations/tokens per supported capabilities.
- Extended governance settings like workspace-level **custom Forge merge checks** when supported by feature/plan.

**Do not assume every repository setting has a workspace-level default.** Several settings (such as webhook URLs, deployment environments, forking, and Pipelines YAML) must still be managed individually.

### 2.2. Projects Group Repositories Sharing a Governance Boundary

Projects group repositories serving a product, function, or access boundary. Per Atlassian, project settings cover:

- **Project permissions** for users and groups.
- **Project branch restrictions** and merge checks by branch/pattern.
- **Project branching model**.
- **Project default reviewers**.
- **Project merge strategy**.
- Project details, access keys, and metadata.

Use projects to govern **shared requirements across multiple repositories**, not merely as visual folders.

### 2.3. Repositories Hold Code and Many Local Settings

A repository typically holds:

- **Private/Public** visibility, forking policy, and assigned project.
- **Default branch**, granular branch restrictions, and overrides of project settings where supported.
- Pull request settings, reviewers, merge strategies, default PR descriptions.
- Git files `.bitbucket/CODEOWNERS` and `.bitbucket/teams.yaml`.
- `bitbucket-pipelines.yml`, caches, deployment environments/variables, and runner labels.
- Repository variables, access tokens/keys, webhooks, repository links, and connected apps.
- Signed commits (when supported by feature/plan), merge checks, and CI statuses.

Moving a repository into a project **does not** cause Bitbucket to rewrite Git contents from a template. Files such as `README.md`, `CODEOWNERS`, and `bitbucket-pipelines.yml` remain **code inside the repository** managed via commits/PRs.

### 2.4. Which Layer Is the Source of Truth?

| Item | Appropriate Configuration Layer | Notes When Applying Across Many Repos |
| --- | --- | --- |
| Identities and groups | Workspace / Atlassian Administration | User access and seat counts are separate from repo ACLs |
| Read/Write/Create/Admin across a set of repos | **Project permissions** | Applies to **both existing and newly created repositories** |
| Shared project branch restrictions | **Project branch restrictions** | Enforced across every repo in the project |
| Branch type naming conventions | Project branching model | Check each repository's **inheritance state** |
| Shared default reviewers | Project default reviewers | Repository settings may specify otherwise |
| Default merge strategy | Project merge strategies | New repos inherit from project; moved/existing repos require checking/enabling inherit |
| Private/Public and fork policy | Repository; project privacy imposes constraints | There is no “project private” setting replacing per-repo checks |
| CODEOWNERS, README, PR template, Pipelines YAML | Files inside Git repository | Use templates + PRs; **not automatically inherited from project** |
| Shared CI variables | Workspace/repository/deployment | Scopes and precedence differ |
| Deployment permissions/secrets | Repository deployment environments | Do not replace merge checks |
| Webhook integrations | Repo/workspace per capability | Owners, endpoints, and secrets require inventory |
| Self-hosted runners | Repository/workspace | Labels are not an authorization boundary |
| Custom Forge merge checks | Workspace/project/repo when supported by plan | Higher-level Required checks cannot be disabled below |

**Summary:** There is no “single button to standardize every repository”. Pick the right mechanism for each setting category.

## 3. Designing Tiers and a Multi-Team Baseline

### 3.1. Classifying Repositories by Criticality

An internal policy may define three tiers:

| Tier | Examples | Minimum Requirements |
| --- | --- | --- |
| **Tier A — Critical** | Payment, identity, production IaC | Private, tight Write/Admin limits, strict PR review, build checks, deployment approvals |
| **Tier B — Service** | Internal APIs/workers | Private, reviews, CI, branch restrictions, designated owner and scoped secrets |
| **Tier C — Sandbox** | Demos, training, experiments | Dedicated accounts/repos, zero production secrets, clear owner and lifecycle |

This is an **organization-defined model**, not built-in Bitbucket Cloud tiers. You may name them `critical`, `standard`, `experimental`, or similar.

### 3.2. Essential Baseline Components

Twelve recommended requirement areas:

1. **Ownership:** every repository has a team owner, technical owner, and backup.
2. **Metadata:** name, description, project, visibility, domain/department.
3. **Permissions:** appropriate groups granted access, minimal Admins.
4. **Branch policy:** protect `main`/`release/*`, block force-pushes/deletes and unauthorized direct pushes.
5. **PR policy:** reviewers, CODEOWNERS, required approvals, and resolved tasks.
6. **Merge checks:** successful builds on last commit, no unresolved checks, enforced where supported by plan.
7. **Merge strategy:** squash/merge commit suited to repo type.
8. **CI:** `bitbucket-pipelines.yml`, mandatory code/test/security checks.
9. **Secrets:** scoped appropriately to repository/deployment, never hardcoded.
10. **Integrations:** webhooks, access tokens, runners have owners, scopes, and rotation.
11. **Release:** tags, artifact provenance, and deployment permissions.
12. **Audit:** policy changes backed by tickets/approvals, periodic drift checks.

The same owner does not have to execute all 12 items. Security sets the baseline; Platform provides templates/automation; product teams own code quality and justified exceptions.

### 3.3. Conceptual Policy Template

Example of an **internal standards file**, **not** syntax read natively by Bitbucket:

~~~yaml
# example-governance-policy.yml
# CONVENTION ONLY - not an official Bitbucket settings file.
policy_version: "2026.12"
workspace: team-platform

tiers:
  critical:
    repository_private: true
    main_branch: main
    prohibit_force_push: true
    require_pull_request: true
    required_approvals: 2
    require_successful_builds_last_commit: true
    require_all_tasks_resolved: true
    deployment_approval: true

  standard:
    repository_private: true
    main_branch: main
    prohibit_force_push: true
    require_pull_request: true
    required_approvals: 1
    require_successful_builds_last_commit: true

exceptions:
  approval_required: true
  expires_after_days: 90
  owner_required: true
~~~

**Warning:** This describes desired state for internal audits/automation and has no effect if merely committed. Enforcement requires configuring the **actual settings in Bitbucket Cloud** and verifying plan support.

### 3.4. Balancing Shared Standards with Flexibility

| Mandatory Across All Teams | Customizable Per Repository |
| --- | --- |
| Main/release branches protected from deletion/unapproved force-push | `feature/` or `topic/` branch prefixes per convention |
| Reviewers with actual permission to read the code | CODEOWNERS list by file/directory |
| Mandatory CI checks suited to code type | Language/framework and test commands |
| Secrets never exposed in Git/logs | Deployment variable names or cloud identities |
| Designated owner, backup, and review schedule | Merge strategy when repo needs specialized history |
| Security requirements cannot be turned off via repo override | Security-approved specialized extensions |

The goal is **standardizing principles**, not forcing a mobile team to run Maven tests or a backend team to use Xcode.

## 4. Creating Projects Properly to Standardize from Day One

### 4.1. Defining Project Boundaries

Before creating a project, ask:

- Do these repositories share an owner, sensitivity level, and access audience?
- Does a single set of branch/merge rules fit sensibly?
- Do teams share review cadences and release structures?
- Do external groups or contractors need access to only a subset of code?
- If someone gets `Project Write`, **should they be able to write to every repo in the project?**
- Should the project be public or private? Are any repos currently Public?

If permission answers diverge widely, **splitting into separate projects** is safer than lumping everything into one huge project and wrestling with repository exceptions.

### 4.2. Creating a Project on Cloud

Per Atlassian:

1. Workspace admin selects **Create → Project**.
2. Set a concise `Name` reflecting the team/product.
3. Confirm `Key` as the project identifier, e.g., `CORE`; follow a naming convention and avoid unnecessary changes.
4. Fill in `Description`: owner, purpose, security tier, team.
5. Select **This is a private project** if appropriate.
6. After creating the project, configure **Project permissions, Branch restrictions, Default reviewers, Branching model, and Merge strategies**.
7. Only after verifying the baseline, create or move repositories into the project.
8. Record project owner/backup and next review date.

**Privacy note:** Per Atlassian, **a private project can only contain private repositories**. A public project can still contain private repositories; a public project's name/metadata does not mean all source code inside is public.

### 4.3. Limits and Constraints to Check

Project creation documentation lists example limits:

- **30 project default reviewers**.
- **70 project branch restrictions**.
- Each branch restriction supports up to **20 users** and **10 groups**.

These numbers may vary by product/plan. When policies require scale, avoid duplicating dozens of individual rules; use **groups**, split projects, and keep patterns concise. Do not script automation to create hundreds of branch restrictions without checking quotas/limits.

### 4.4. Using Systematic Project Keys

Suggested convention:

~~~text
CORE     Core business platform services
MOBILE   Mobile applications
PLAT     Infrastructure & developer tooling
SEC      Security tooling
LAB      Learning/sandbox repositories
~~~

A project key should be unambiguous, free of confidential strings, and stable. In the REST API, projects are typically addressed via `{project_key}`; ensure you target the right workspace so identical keys across workspaces are never confused.

## 5. Project Permissions: Standardizing Access Across All Repositories

### 5.1. Four Hierarchical Permission Levels

Bitbucket Cloud project permissions include **Read, Write, Create, Admin**. Per Atlassian, higher levels include lower levels:

| Project Permission | Main Rights | Key Point |
| --- | --- | --- |
| **Read** | Read contents of all repositories in the project | Does not allow pushing |
| **Write** | Read and write contents of all repositories in the project | Does not bypass branch restrictions |
| **Create** | Create repositories in the project, plus Write/Read on all repos | **Not** just “can create repo”; scope is much broader |
| **Admin** | Administer the project and its repositories, settings, and permissions | Very sensitive; keep to minimal owners |
| **None / ungranted** | No permissions granted via project | Access may still exist via repo/other groups |

**Important:** `Create` includes `Write` and `Read`; do not grant Create to provisioning staff if they should not hold Write across all code in the project. Consider isolating a service/provisioning identity or using a separate project.

### 5.2. Project Permissions Apply to Existing and New Repositories

Atlassian confirms **project permissions apply to all repositories belonging to the project, both existing and new**. A Repo Admin can **view** applied project permissions, but **cannot edit** inherited permissions at the repository level.

Example:

~~~text
Project CORE
  group core-dev:   Project Write
  group core-audit: Project Read
  group core-admin: Project Admin

Repos:
  orders-api (existing)
  payments-api (existing)
  billing-api (newly created)

core-dev receives Write across all three repos via Project Write.
~~~

However, this **does not remove** existing direct repository permissions. When revoking access, inspect project, group, workspace, and repository permissions together.

### 5.3. How to Configure Project Permissions

1. Workspace → **Projects → View all projects**.
2. Select the target project.
3. Click **More actions (…) → Settings** next to the project name.
4. Under **General**, open **Project permissions**.
5. Select **Add users or groups**.
6. Choose a group, such as `core-dev` or `core-audit`.
7. Choose Read/Write/Create/Admin per baseline.
8. Save, verify the permissions list, and spot-check 2 representative repositories.
9. Record the approved ticket/owner.
10. Periodically audit **direct** repository permissions to catch leftover grants.

For bulk changes across groups/users, the UI supports bulk edit/remove **within a project**. **Do not** run bulk edits workspace-wide without carefully checking the selected list.

### 5.4. Sample Multi-Team Permission Matrix

| Group | CORE | MOBILE | PLAT | Justification |
| --- | --- | --- | --- | --- |
| `core-dev` | Write | None | Read if needed | Develops CORE services |
| `mobile-dev` | Read | Write | None | Consumes only CORE public APIs |
| `platform-ci` | Read | Read | Write | Manages templates/tooling, does not self-deploy prod |
| `security-audit` | Read | Read | Read | Independent review |
| `core-owners` | Admin | None | None | Administers CORE |
| `workspace-admins` | Elevated role | Elevated role | Elevated role | Strictly personnel managing workspace |

**Warning:** This is a recommended design, not permissions auto-created by Bitbucket. For highly sensitive code, grant narrow repository Read or isolate into a separate project instead of broad project Read.

### 5.5. Signs of Misconfigured Permissions

- A QA developer unexpectedly has Write to a sensitive backend repo because they were added to `Project Write`.
- A “provision repositories” group has `Create` and therefore holds Write across the entire project.
- You remove a user's Repo Write, yet they can still push because of **Project Write**.
- A repo is moved to a project with a broader Admin group without reviewing permissions.
- A user cannot see a project in the UI due to missing membership or permissions.

Never “fix” these by making repos public or disabling restrictions. Trace permissions from the **highest layer** down and remediate with approval.

## 6. Project Branch Restrictions: Controlling Branches Across Every Repository

### 6.1. Why Not Configure Repo by Repo?

In a project with 25 repositories, maintaining 25 separate rule sets invites drift. **Project branch restrictions** let you define write/merge rules at the project level, and Bitbucket enforces them across **every repository in the project**.

Example baseline for `main`:

- Prohibit force-pushing or deleting the branch where required by policy.
- Restrict direct pushes.
- Allow only release maintainers to merge via PR.
- Set minimum merge checks for code reviews and build results.
- Add restrictions for `release/*`, `hotfix/*`, or branch types.

### 6.2. Configuration Path

1. Open **Projects → project → More actions (…) → Settings**.
2. Select **Branch restrictions**.
3. Select **Add a branch restriction**.
4. Choose branch name, pattern, or branch type.
5. Configure write access, merge access, and merge checks.
6. Save.
7. Test at least one repo with `main` and one repo with a `release/*` branch.
8. Log a change ticket with justification, scope, and test evidence.

Project branch restrictions are enforced just like repository restrictions and **are not mere text suggestions**. However, merge check enforcement still depends on plan and enforcement settings.

### 6.3. Project Rules Cannot Be Weakened by a Repository

Atlassian publishes the KB: **Cannot override project level merge check at repository level**. If a project enforces stricter rules, a repository cannot simply create an “Everyone can merge” rule to bypass the project restriction.

Example:

~~~text
Project CORE:
  main allows only core-release group to merge via PR.
  main requires 2 approvals.

Repo orders-api:
  local rule: Everyone with repository access can merge.
  local check: 0 approvals.

Outcome:
  Do not assume the repo relaxed project policy.
  Effective behavior must satisfy restrictions applied at the project level.
~~~

**Do not mechanically apply “repo overrides project” math to branch restrictions.** For overlapping rules, Atlassian uses specific precedence rules; verify effective behavior rather than relying on UI display order.

### 6.4. Branch Globs and Overlap Zones

Example:

~~~text
main
release/*
hotfix/*
feature/*
*
~~~

- Rule `main` protects the integration branch.
- Rule `release/*` protects release branches.
- Rule `*` matches broad branches and **overlaps** with specific rules.
- A single branch can be governed by **multiple restrictions**.

An overly broad policy can lock out an entire team. For instance, denying writes on `*` without clear exceptions for `main` can block even repository bootstrapping.

**Do not test production rules via trial and error.** Spin up a sandbox project and verify with test accounts holding different permission levels.

### 6.5. Relationship to Pipelines Write Access

Atlassian supports branch restrictions allowing **Pipelines from specific source branches** to push updates to protected branches, requiring `read:git:bitbucket` and `write:git:bitbucket` step scopes.

Use cases:

- Versioning jobs committing changelog updates.
- Release automation bumping version files.
- Dependency-management bots following a review workflow.

However, this is a **sensitive exception**. Allow only trusted source branches, protect the pipeline YAML/branch, and ensure unreviewed PRs cannot alter scripts to push directly. Never allow all branches simply because “CI needs to run”.

## 7. Merge Checks: Advisory Warnings vs. Enforcement

### 7.1. What Are Merge Checks?

Merge checks evaluate PR conditions prior to merging:

- Minimum number of approvals.
- Default reviewer approvals.
- No `Changes requested`.
- No unresolved PR tasks.
- Passing builds on the **last commit** and no failed builds, per selection.
- Maximum commits the source branch may be behind the destination branch.
- Resetting approvals when source changes.
- Custom Forge merge checks when supported.

### 7.2. Premium Determines Built-in Merge Check Enforcement

Per Atlassian:

- Plans without enforcement **warn** when merge checks are unmet, yet authorized users can still merge.
- **Bitbucket Cloud Premium** includes **Prevent a merge with unresolved merge checks** to genuinely block merges when required checks fail.
- Several advanced merge checks are also Premium-only.
- Never label a policy “enforced” if the UI only displays warnings.

This marks the critical gap between **documented desired state** and **effective enforcement**.

### 7.3. Sample Merge Check Baseline

| Condition | Standard Services | Critical Services |
| --- | --- | --- |
| Approvals | 1 | 2 or more per policy |
| Default reviewer approvals | Per requirement | Independent owner if required by policy |
| Unresolved tasks | None remaining | None remaining |
| Successful builds | At least 1 on last commit | Full controlled build/test/security checks |
| Failed builds | Disallowed per selected check | Disallowed |
| Reset approvals after code change | Consider | Recommended on eligible plan |
| Enforcement | Check plan; warnings alone insufficient | Premium with `Prevent a merge...` |
| Exceptions | Approval + expiry | Additional Security/Platform approval |

Never use a dummy `echo ok` CI job just to satisfy “1 passing build”. Merge checks evaluate build status, while **actual check quality** depends on YAML and script contents. Protect `bitbucket-pipelines.yml` with proper PR reviews.

### 7.4. Multi-Level Custom Forge Merge Checks

Bitbucket Cloud supports **custom merge checks** provided by Forge apps. Per documentation:

- Configurable at **workspace, project, and repository** levels when supported by feature/plan.
- A **Required** check at a higher level is inherited; lower levels cannot turn off that Required check.
- Lower levels can add extra checks, and the same check type can appear at multiple levels independently.
- Workspace/project-level settings and required custom checks are **Premium** capabilities.

Thus, custom checks suit organizations seeking strict multi-team policies, but require an **app owner**, scope governance, lifecycle management, and availability tracking. Without a Forge app, you do not automatically have custom checks.

## 8. Project Branching Model: Standardizing Branch Names While Checking Inheritance

### 8.1. Typical Branch Conventions

Per Atlassian:

| Branch Type | Suggested Prefix | Purpose |
| --- | --- | --- |
| Development | `main` or `develop` | Integration branch |
| Production | Workflow-specific name | Source branch for production releases |
| Feature | `feature/` | Feature development |
| Release | `release/` | Release preparation |
| Bugfix | `bugfix/` | Bug fixes |
| Hotfix | `hotfix/` | Urgent fixes |

A project branching model helps Bitbucket suggest branch creation and PR targets. It **does not create branches, enforce Git naming conventions, or protect branches** by itself. Pair it with branch restrictions to limit pushes/merges.

### 8.2. Configuring at the Project Level

1. Workspace → Projects → select project.
2. More actions (…) → Settings.
3. Under **Workflow**, select **Branching model**.
4. Set development/production branches and branch type prefixes.
5. Save with appropriate permissions; docs state **workspace admin** is required for project-level branching model configuration.
6. Verify repositories inherit the setting and check actual branches.
7. Re-verify branch restrictions tied to branch types after changes.

### 8.3. Inheritance Must Not Be Assumed for Every Repo

Repositories can **inherit** the project branching model when inheritance is enabled. However, a repo may use custom settings; updating project settings does not prove every repo adopted the new model.

Atlassian provides REST endpoints:

~~~http
GET https://api.bitbucket.org/2.0/workspaces/{workspace}/projects/{project_key}/branching-model
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/branching-model
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/effective-branching-model
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/override-settings
~~~

These are **read-only path templates**, excluding authentication. Use appropriate permissions/scopes; notably, `override-settings` requires repository admin scope per docs. Never assume every GET endpoint requires zero admin privileges.

### 8.4. Default Delete-Source-Branch Is a Separate Setting

Projects can set **Delete source branch by default** on PR merge; docs note it defaults to Off and toggling it sets the default only for **PRs created after the change**. Mergers can uncheck it depending on permissions/branch restrictions.

**Do not treat “delete branch after merge” as a mandatory archival policy** just by checking the default box. For critical repos, protect release/hotfix branches before enabling automatic branch cleanup defaults.

## 9. Project Merge Strategy: Newly Created vs. Moved Repositories Differ

### 9.1. Why Unify Merge Strategies?

Common conventions:

| Strategy | History Impact | When Used |
| --- | --- | --- |
| **Squash** | Combines PR changes into one commit | Clean feature history |
| **Merge commit** | Preserves PR branch graph and commits | Tracing complex branches/releases |
| **Fast-forward** | Linear history when Git conditions permit | Teams requiring linear history |

Exact names and available strategies depend on UI/repository settings. Do not assume all plans/PRs expose identical choices.

### 9.2. Project Level Supports a Default Strategy

A project admin can open **Project settings → Workflow → Merge strategies**, choose a **Default merge strategy**, and Save.

Per Atlassian:

- **Newly created** repos in the project receive the project's default merge strategy.
- For **existing repositories added/moved into the project**, you must open the repository and **enable inheriting project settings** for it to apply.
- A repository may have a custom strategy/override; always check.

### 9.3. Testing to Spot Drift

~~~text
Project CORE:
  Default merge strategy: Squash

Repo A newly created in CORE:
  Actual strategy: Squash (verified)

Repo B previously in LAB and moved to CORE:
  Actual strategy: Merge commit
  Inheritance: project inheritance not enabled

Conclusion:
  Cannot claim all CORE repos are compliant just because project=Squash.
  Must audit Repo B and explicitly enable inheritance per plan.
~~~

**Do not change merge strategies across the board mid-release** if doing so disrupts commit conventions, tooling, or audit workflows. Roll out in cohorts with a rollback plan.

## 10. Project Default Reviewers and CODEOWNERS

### 10.1. Project Default Reviewers

A project admin can select **Project settings → Pull Requests → Default reviewers → Add reviewers**.

- Project default reviewers are automatically added to PRs across repositories in the project, **unless repository settings specify otherwise**.
- Selected users must be **workspace members** with at least **Read project permission**, per Atlassian.
- Default reviewer counts have project limits.
- Only add reviewers actually able to review; do not turn every PR into a 30-person list where nobody takes ownership.

### 10.2. Repository Default Reviewers vs. Project Settings

Example:

~~~text
Project CORE:
  Default reviewers: core-architecture-team

Repo payments-api:
  Repo-specific default reviewers: payments-maintainers

Policy:
  Check UI and an actual PR to see which reviewer set the repo uses.
  Do not assume it is always union or always override in every scenario.
~~~

Project default reviewers behave “unless otherwise specified in repository settings” per documentation. Therefore, **test** a new draft PR in the specific repo after changes to verify the resulting reviewer list.

### 10.3. Path-Based CODEOWNERS

To assign reviewers based on modified code, each repo can include `.bitbucket/CODEOWNERS`:

~~~text
# .bitbucket/CODEOWNERS - sandbox example
* @team-platform/core-reviewers
services/payments/** @team-platform/payment-owners
infra/** @team-platform/platform-reviewers
~~~

- File lives at **`.bitbucket/CODEOWNERS`** from repo root.
- Rules follow `.gitignore`-like syntax.
- **The last matching rule wins** when multiple rules match a file.
- Bitbucket reads CODEOWNERS from the PR's **destination branch**.
- Group ownership supports selection strategies such as `random`, `all`, and `least_busy` when configured.
- Default reviewers and CODEOWNERS reviewers are documented as **additive**, though you should verify live PR lists and reviewer types.

Never assume a PR adding CODEOWNERS on a feature branch will apply those reviewers to itself when **targeting `main`** if `main` does not yet contain the new file.

### 10.4. Reviewer Assignment Is Not Merge Enforcement

| Mechanism | Adds Reviewers? | Automatically Blocks Merge If Unapproved? |
| --- | --- | --- |
| Project default reviewers | Yes, per settings | No |
| Repository default reviewers | Yes, per settings | No |
| CODEOWNERS | Yes, per file/path | No |
| Minimum approvals merge check | Does not alter reviewer list | Warns or enforces per plan/policy |
| Custom Forge required merge check | Per app logic | Can enforce on Premium when configured |

Thus, a policy stating **“every PR needs two approvals”** requires **both a sound reviewer-assignment mechanism and an enforced merge check**, not merely a CODEOWNERS file.

## 11. Repository Privacy, Fork Policy, and Signed Commits

### 11.1. Private Projects Do Not Eliminate Repo Privacy Checks

Atlassian states:

- A **Private project** can only contain **private repositories**.
- A **Public project** can contain private repositories.
- A **Public** repository can be viewed/forked by anyone.
- A **Private** repository is visible only to authorized users and supports custom fork policies.

Your baseline should specify all of:

~~~text
Project visibility: Private / Public
Repository is_private: true / false
Fork policy: per collaboration/partner needs
Owner of privacy changes: Security + Repo admin
~~~

Never flip a repository containing secrets or sensitive history to Public for “easy access”. Once public, switching back to Private does not recall clones/forks already taken.

### 11.2. Fork Rules by Need

Scenarios:

- Internal teams collaborating via branches in the same repo: forks usually unnecessary.
- External partners using forks: evaluate permissions, private data exposure, and PR workflows.
- Public repos: public forks can occur; do not assume private fork settings apply identically.
- Infrastructure/source containing secrets/hardcoded credentials: remediate secrets before ever considering forks.

To inspect: **Repository settings → Repository details → Access level / Forking** per UI.

### 11.3. Signed Commits

Bitbucket Cloud supports requiring **signed commits** depending on plan/feature eligibility, configured at the repository level per Atlassian docs. If your Critical baseline mandates commit signing:

1. Check plan and feature availability.
2. Verify both humans and automation support commit signing.
3. Enable on a sandbox repo first.
4. Test signed/unsigned pushes, PRs, merge commits, and CI bots.
5. Roll out by cohort with advance notice.

**Do not enable mandatory signed commits across all repos** before release automation can sign; doing so can block legitimate workflows.

## 12. Pipelines: Standardizing Configuration Files and Variables

### 12.1. `bitbucket-pipelines.yml` Is Code Inside the Repository

Projects do not automatically inject a single `bitbucket-pipelines.yml` into every repository. Instead, use:

- Platform-maintained starter repositories/templates.
- Template PRs adding standard files upon repo creation.
- Shared Pipelines or Bitbucket-supported shared config features where compatible with plan and workflow.
- Automated checks verifying repositories include mandatory jobs.
- Merge checks requiring build statuses on the last commit.

Do not place a template file in `ci-templates` and assume other repos automatically inherit it.

### 12.2. Safe Sample Pipeline

Example for a repository containing `README.md`:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate repository metadata
        script:
          - test -s README.md
          - echo "Metadata present"

  pull-requests:
    '**':
      - step:
          name: PR baseline checks
          script:
            - test -s README.md
            - echo "Run real unit and security checks in production CI"
~~~

This illustrates structure only, **not strong security checks**. In real repos, replace with language-specific tests, linting, SAST/dependency scans, and artifact checks. Never let a bare `echo` job serve as the sole proof for merge checks.

### 12.3. Precedence of Pipelines Variables

Atlassian documents the precedence order:

~~~text
Pipeline variable
  > Deployment variable
    > Repository variable
      > Workspace variable
~~~

Explanation:

- **Workspace variables:** shared across multiple repos; require workspace admin.
- **Repository variables:** override values for a specific repository; managed by repo admin.
- **Deployment variables:** isolated by test/staging/production; can override repo/workspace.
- **Pipeline variables:** per-run/defined variables with top precedence per documented mechanics.

### 12.4. Designing Secret Scopes to Avoid Drift

| Value | Scope to Consider | Reason |
| --- | --- | --- |
| Non-secret environment/log format | Workspace or YAML | Easy reuse |
| Service-specific API URL | Repository/deployment | Values differ per environment |
| Cloud production credentials | Deployment, secured/OIDC if available | Limits access and blast radius |
| Single-repo package publish token | Repository or native scoped credentials | Avoid sharing across every repo |
| Shared read-only registry token | Workspace if truly needed and approved | Assess multi-repo blast radius |
| Release version | Pipeline artifact/version input | Never hardcode as a secret |

**Secured variables do not guarantee absolute safety** if pipeline scripts are untrusted or print transformed values. Never store broad workspace credentials when only one repo needs them.

### 12.5. Runners and Self-Hosted Boundaries

- Workspace runners can serve multiple repos; repository runners are narrower.
- `runs-on` labels guide the scheduler to pick a runner, **not as a security permission**.
- Teams permitted to edit Pipelines YAML can alter scripts executed on granted runners.
- If a runner has network access to production, inspect deployment permissions, secret scopes, and PR branch behavior.
- Every runner must have an owner, version, type, labels, and maintenance runbook.
- Never set `on-fail: ignore` on mandatory quality/security checks just to keep pipelines green.

## 13. Webhooks, Tokens, and Integrations Need Owners

### 13.1. An Unowned Webhook Is Configuration Drift

Example:

~~~text
Repo orders-api
  webhook: https://ci-old.example.invalid/bitbucket
  event: repo:push
  owner: unknown
  auth/secret: unknown
  created: years ago
~~~

The issue isn't just a stale URL: webhooks transmit code metadata and commit/PR details and trigger external workflows on events. You must:

1. Inventory endpoints, events, owners, and purposes.
2. Confirm receiving systems are still maintained.
3. Verify HTTPS, authentication, and event verification per webhook type.
4. Design retries/idempotency on the receiver side.
5. Disable/delete via change control without breaking critical CI.
6. Audit periodically or during team/repo handovers.

### 13.2. Access Tokens and Keys

Suggested inventory table:

| Credential | Scope | Owner | Expiry / Rotation | Usage |
| --- | --- | --- | --- | --- |
| Repository access token | Repo `orders-api` | CI owner | Per policy | Git/API inside repo |
| Project access token | Project `CORE` | Platform | Per policy | Narrow shared automation |
| Workspace access token | Workspace `team-platform` | Workspace admin | Per policy | Approved governance/CI |
| SSH deploy key | Single repo or supported scope | Bot/CI owner | Per policy | Git clone |
| Runner registration credential | Single runner UUID | Platform | Per lifecycle | Agent connecting to Bitbucket |

**Never store token values in the inventory.** Record only secret-manager names/references, owners, scopes, permissions, expirations, and statuses.

### 13.3. Avoid Unnecessary Bot Accounts

When automation needs Git/API read/write access, check Bitbucket's token capabilities to grant **resource-scoped** credentials. Avoid creating a shared “robot-admin” workspace member when scoped tokens with expiry, rotation, and auditing exist.

However, some administrative APIs restrict which token types may call them; never assume any access token substitutes for a user API token. Check exact endpoint scopes.

## 14. Creating New Repositories to Standard (Golden Path)

### 14.1. Never Open Permissions and CI Simultaneously Without Verification

Sample workflow:

~~~text
Repository creation request
        ↓
Select project + tier + owner
        ↓
Verify project permissions and restrictions
        ↓
Create Private repo in the target project
        ↓
Confirm default branch / branching model / merge strategy
        ↓
Add README, CODEOWNERS, Pipelines YAML via PR
        ↓
Verify reviewers, build statuses, secrets/runners
        ↓
Test Read/Write/Merge permissions in sandbox
        ↓
Record in inventory + hand over
~~~

### 14.2. Provisioning Checklist

1. **Request:** purpose, owning team, approver, data classification.
2. **Placement:** select the project matching sensitivity and shared permissions.
3. **Naming:** e.g., `orders-api`, `orders-worker`; avoid sensitive internal terms in names.
4. **Privacy:** Private by default unless Public is explicitly approved.
5. **Admin:** at least two accountable individuals or an administrative group.
6. **Project ACL:** check groups inheriting Read/Write/Create/Admin from the project.
7. **Branch:** create `main`; check whether project branch restrictions block bootstrapping.
8. **Inheritance:** verify branching model and merge strategy rather than assuming project baseline suffices.
9. **Reviewers:** project default reviewers, repo overrides, CODEOWNERS.
10. **CI:** real checks enabled; merge checks reflect the last commit.
11. **Secrets:** narrow scopes; never expose production variables to unreviewed PRs.
12. **Integrations:** webhooks, tokens, runners have owners.
13. **Audit:** record creation date, template version, and evidence.
14. **Release:** define tag/release/deployment policies if applicable.

### 14.3. Warning When Bootstrapping Initial Branches

Atlassian publishes KB: **No default branch generated when creating a repository**. If a project branch restriction blocks Write on the target development branch name, the repo creator may fail to initialize the initial branch.

Example:

~~~text
Project branching model: develop
Project restriction: nobody can push directly to develop
New repo: no branches exist yet

Possible result:
  repository creates successfully, yet lacks an initial default branch.

Remediation:
  adjust bootstrap permissions per change plan
  or have an authorized admin initialize the branch via valid flow;
  then restore protections.
~~~

**Do not leave project branch restrictions disabled indefinitely** just to create repos. Design bootstrapping upfront with authorized operators and audit trails.

### 14.4. Repo Templates Are Not Auto-Enforced Policies

A starter repository may contain:

~~~text
starter-service/
├── README.md
├── .editorconfig
├── .gitignore
├── .bitbucket/
│   ├── CODEOWNERS
│   └── teams.yaml
├── bitbucket-pipelines.yml
├── docs/
│   ├── ownership.md
│   └── release-process.md
└── src/
    └── ...
~~~

Files must be **copied/initialized** into the new repo and reviewed. Later, when the template evolves, already-created repositories **do not auto-update**. You need policy versioning and a rollout tool or campaign.

## 15. Moving Repositories Between Projects

### 15.1. When Is a Move Needed?

- A team/asset is reassigned to another team.
- A monorepo splits or services consolidate.
- A sandbox repo graduates to production.
- A repo holds sensitive data needing a different project ACL.
- The original project was misclassified at creation.

Changing a project **is not cosmetic**, because it can immediately alter **effective project permissions** and **branch restrictions**.

### 15.2. Project Privacy Constraints

Per Atlassian:

- The repo must reside in the **same workspace** to be assigned to a new project via the Project field.
- You cannot move a **public repository into a private project**.
- Moving a repo to a different workspace is a **repository ownership transfer**, not merely picking a project.

Never flip repo private/public status casually to bypass constraints. Cross-workspace ownership transfers are a distinct workflow affecting URLs, tokens, integrations, and billing.

### 15.3. Safe Move Runbook

1. Capture the repo's **current state**: project, privacy, permissions, branch restrictions, merge checks, default reviewers, branching model/merge strategy, Pipelines, webhooks/tokens.
2. Map the **target state** of the destination project: Read/Write/Create/Admin groups, protected branches, and default reviewers.
3. Obtain approval from both **source owner** and **destination owner**.
4. Check automations referencing the project key, URL, or repo metadata.
5. Pick a low-release window and pause concurrent governance changes if needed.
6. Under **Repository settings → Project**, select the destination project and **Save repository details**.
7. Verify effective permissions from the new project, especially newly granted Write/Admin groups.
8. Compare project branch restrictions and merge checks; repo rules cannot weaken new project policies.
9. Verify inherit/override states for branching model, merge strategy, and default reviewers.
10. Run a sandbox PR and CI smoke test.
11. Check webhooks, tokens/runner labels, and integrations.
12. Record the change log, owners, evidence links, and rollback plan.

**Do not execute directly on a production repo** without assessing permission impacts and scheduling a change window.

## 16. Checking Effective State: Desired State vs. Actual State

### 16.1. Four Audit Outcomes

| Outcome | Meaning | Action |
| --- | --- | --- |
| **Compliant** | Actual matches baseline and behavior is tested | Record evidence |
| **Drift** | Actual differs from baseline without an exception | Open investigation/remediation ticket |
| **Approved exception** | Time-bound deviation approved by owner/Security | Track expiration |
| **Unknown / Not verified** | Insufficient permissions, incomplete API data, or enforcement untested | Do not mark PASS; gather evidence |

Never lump **Unknown** into **Compliant**. An API `403` proves neither compliance nor non-compliance.

### 16.2. Sample Baseline-vs-Actual Table

| Control ID | Desired | Actual | Outcome |
| --- | --- | --- | --- |
| GOV-001 | Repo Private | Private | Compliant |
| GOV-002 | Project Write only `core-dev` | `core-dev` + `all-contractors` | Drift — critical |
| GOV-003 | Main protected | Project restriction exists | Needs effective-behavior test |
| GOV-004 | 2 approvals + enforced | 2 approvals, advisory only | Drift — not enforced |
| GOV-005 | CODEOWNERS on `main` | Only on feature branch | Drift |
| GOV-006 | Merge strategy Squash | Repo override Merge commit | Exception or Drift |
| GOV-007 | Passing CI on last commit | Only tests prior commit | Drift |
| GOV-008 | Token has owner/expiry | Missing owner | Drift |
| GOV-009 | Repo not public | Public, approved | Approved exception |
| GOV-010 | Production deployment protected | Not checked yet | Unknown |

### 16.3. Verification Evidence

A control counts as verified only with **one or more appropriate forms of evidence**:

- Bitbucket UI/setting screenshots **free of sensitive data**.
- GET API responses for the exact workspace/project/repo, noting timestamp and verifier.
- Test PR demonstrating failing checks block merge (when policy requires enforcement).
- Test Git clone/push using a sandbox account with designed permissions.
- Pipeline run on the last commit showing expected statuses.
- Sandbox deployment proving unauthorized users are blocked.
- CODEOWNERS on the destination branch assigning expected reviewers.

**Never verify production protection by attempting a real force-push or deleting live main.** Test against a matching sandbox configuration and verify production settings/evidence.

## 17. REST API Support for Inventory and Drift Detection

### 17.1. When to Use the REST API

Checking hundreds of settings manually in a large workspace does not scale. Bitbucket Cloud REST API 2.0 helps:

- List projects and repositories.
- Read project permissions.
- Read project default reviewers.
- Read project/repo branching models.
- Read repository inheritance state.
- List repository branch restrictions.
- Inspect repo metadata such as `is_private`, `fork_policy`, `project`, `mainbranch`.
- Export secret-free compliance reports.

The REST API **does not replace all UI and effective-behavior testing**. Some endpoints require elevated scopes even for GET requests.

### 17.2. Sample Inventory GETs (Placeholders Only)

~~~http
# List projects in workspace
GET https://api.bitbucket.org/2.0/workspaces/team-platform/projects
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# Read details of a single project
GET https://api.bitbucket.org/2.0/workspaces/team-platform/projects/CORE
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# List repositories in workspace (paginated)
GET https://api.bitbucket.org/2.0/repositories/team-platform
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# Inspect branch restrictions on a repository
GET https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/branch-restrictions
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json

# Inspect repository settings inheritance state
GET https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/override-settings
Authorization: Bearer <REDACTED_ACCESS_TOKEN>
Accept: application/json
~~~

**Never copy real tokens** into Markdown files, shell history, Jira tickets, or Git repositories. These are illustrative HTTP requests; endpoints like `override-settings` and branch restrictions may require an **admin-scoped token** per docs, even for GET. Use appropriate accounts/permissions; never ask a team for a full admin token just to run reports unless genuinely required.

### 17.3. Key Governance Endpoints

| Resource | Endpoint or REST Group |
| --- | --- |
| Projects | `GET /workspaces/{workspace}/projects` |
| Project detail | `GET /workspaces/{workspace}/projects/{project_key}` |
| Project default reviewers | `GET /workspaces/{workspace}/projects/{project_key}/default-reviewers` |
| Project group permissions | `GET /workspaces/{workspace}/projects/{project_key}/permissions-config/groups` |
| Repositories | `GET /repositories/{workspace}` |
| Repo detail | `GET /repositories/{workspace}/{repo_slug}` |
| Repository branch restrictions | `GET /repositories/{workspace}/{repo_slug}/branch-restrictions` |
| Project branching model | `GET /workspaces/{workspace}/projects/{project_key}/branching-model` |
| Effective repo branching model | `GET /repositories/{workspace}/{repo_slug}/effective-branching-model` |
| Repo inheritance state | `GET /repositories/{workspace}/{repo_slug}/override-settings` |

**Do not invent project branch-restriction CRUD endpoints** just because repos expose `/branch-restrictions`. Read the REST reference resource by resource; sometimes the UI exposes capabilities without an identical public API.

### 17.4. Pagination and Partial Failures

Many endpoints return:

~~~json
{
  "pagelen": 10,
  "values": [
    {"type": "repository", "name": "orders-api"}
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform?page=2"
}
~~~

- Follow all `next` pages before assuming inventory completeness.
- Never paste raw responses containing personal info/secrets into public channels.
- Handle `401/403` (auth/permission), `404` (wrong slug/missing resource/no read access), and `429` (rate limiting).
- Implement proper backoff/retries instead of hammering the workspace with thousands of rapid requests.
- Report unreadable repos as **Unknown**; never silently skip them.
- Watch for repos moved between projects mid-audit to avoid stale conclusions.

### 17.5. Caution with Token Types and Scopes

Bitbucket REST API documentation distinguishes:

- Legacy OAuth/Connect scopes.
- Forge app scopes and Atlassian API token scopes.
- Repository/project/workspace access tokens carrying **endpoint restrictions**, especially for permissions APIs.
- Project/repository metadata that may require resource admin rights even for GET.

When designing audit automation:

1. Select a valid service identity and approver.
2. Grant exact scopes for **each endpoint**.
3. Use GET only during the inventory phase.
4. Never mint a broad DELETE/WRITE token for routine reporting.
5. Store tokens in a secret manager with expiry and owner.
6. Require approvals and dry-runs before any PUT/POST/DELETE.
7. Respect API limits and store evidence per data policy.

## 18. Automating Standardization Without Causing Widespread Outages

### 18.1. Three Automation Tiers

| Tier | Actions | Risk |
| --- | --- | --- |
| **Inventory-only** | GET, report, desired/actual diff | Low, though output must still be protected |
| **Propose changes** | Generate issues/PRs/change plans; humans approve | Medium, verify scopes |
| **Enforce / apply** | Bulk POST/PUT/DELETE settings | High; can block Git pushes/merges or open permissions |

Start with **inventory-only** to establish baselines and spot drift rather than immediately unleashing a “fix all” script.

### 18.2. Safe Rollout: Canary Project

Workflow:

1. Finalize `policy_version` and accountable owners.
2. Choose a **sandbox project** with test repos.
3. Run inventory and identify existing drift.
4. Apply settings in small approved batches.
5. Test Read/Write access, PR merges, and CI in the sandbox.
6. Roll out to one low-sensitivity project.
7. Watch support tickets, blocked merges, and pipelines.
8. Schedule cohorts across Critical/Standard projects and tiers.
9. Expand only once unexpected failures clear.
10. Document a specific rollback plan; never use “turn off all restrictions” as the default recovery.

### 18.3. Avoiding Conflicts When Applying Across Multi-Team Projects

For instance, Platform edits project branch restrictions while a Product team edits a repo override. This can cause:

- Unexpected merge blocks.
- Admins believing a local repo config relaxed the rule.
- Open PRs experiencing shifting reviewers/checks.
- Automation rerunning with mismatched policy versions.

Prevention:

- Enforce **change windows** and owners for project-level policy changes.
- Notify team leads in advance.
- Avoid changing multiple critical setting categories simultaneously.
- Track affected repositories in a change ticket.
- Capture before/after state and evidence.
- Test **old repos + new repos + moved repos**.
- Designate an incident contact if releases are blocked.

### 18.4. Policy Drift Is Not Always an Error

Valid exception example:

~~~text
Control: GOV-MERGE-01
Baseline: squash default
Repository: infrastructure-live
Exception: preserve merge commits for audit/release graph
Approver: Platform owner + Security
Expiration/review date: 2027-03-31
Compensating control: 2 approvals, signed tags, reproducible builds
Evidence: ticket + PR test
~~~

An **exception** requires an owner, justification, expiration date, and compensating controls. Without an expiry, temporary exceptions become permanent drift.

## 19. Change Governance and Responsibility Assignment

### 19.1. Suggested RACI Model

Convention: **R** = Responsible (executes), **A** = Accountable (final approver), **C** = Consulted, **I** = Informed.

| Task | Workspace Owner | Project Owner | Repo / Team Owner | Security | Platform |
| --- | --- | --- | --- | --- | --- |
| Publish baseline | A | C | C | R | R |
| Create project | A/R | C | I | C | C |
| Grant Project Admin | A | R | I | C | C |
| Configure project branch restrictions | A or delegated project owner | R | C | C | R |
| Configure repo CODEOWNERS | I | C | A/R | C | C |
| Modify Critical merge checks | A | R | C | A/C | R |
| Edit CI templates | I | C | A/C | C | R |
| Update secrets/runners/webhooks | I | C | A | C | R |
| Approve exception | I | A | R | A/C | C |
| Drift audit | A | R | R | C | R |
| Move repository between projects | A if needed | A | R | C | R |
| Policy incident response | I | A | R | C | R |

This is a **governance template**, not Bitbucket permissions automatically enforced. Where two roles show A/C, select **one clear final approver** per change type before rollout.

### 19.2. Workflow for Modifying Critical Settings

1. Document **desired state** and why change is needed.
2. List affected projects/repos/branches/users.
3. Distinguish project-level vs. repo-level impacts.
4. Safely capture/export before-state.
5. Analyze impact on permissions, CI, PRs, Pipelines, and integrations.
6. Obtain tier-appropriate approval and schedule a change window.
7. Test in an equivalent sandbox.
8. Apply under change control, recording operator/role and timestamp.
9. Verify expected behavior against a test matrix.
10. Capture after-state and update inventory/exception registers.
11. Monitor for CI/merge/push incidents post-change.
12. Roll back **only the specific changed rule** if needed, rather than relaxing the whole project.

## 20. Exercise A — Designing a Three-Project Baseline

**Perform only on paper or an authorized sandbox workspace.** Data:

~~~text
Workspace: team-platform

CORE:
  orders-api
  payments-api
  contracts-sdk

MOBILE:
  mobile-ios
  mobile-android

PLAT:
  terraform-production
  pipeline-helpers

Groups:
  core-dev
  mobile-dev
  platform-dev
  security-reviewers
  project-admins
~~~

### Tasks

1. Assign Critical/Standard tiers to each repo with justification.
2. Propose Project permissions (Read/Write/Create/Admin) for the groups.
3. Identify who can create repos in `PLAT` and the implications of Create permission.
4. Propose project branch restrictions for `main` and `release/*`.
5. Identify the plan required to enforce merge checks.
6. Choose project default reviewers and repo CODEOWNERS.
7. Propose merge strategies for CORE and PLAT.
8. Define visibility/fork policies for Critical repos.
9. Define secret scopes for CI/production deploys.
10. Draft a RACI and mandatory inventory fields.

### Condensed Sample Answer

| Project | Project Write | Project Admin | Primary Baseline |
| --- | --- | --- | --- |
| CORE | `core-dev` | `core-owners` | Reviews + CI + protected main |
| MOBILE | `mobile-dev` | `mobile-owners` | Mobile builds/reviews + protected main |
| PLAT | Selective `platform-dev` | `platform-owners` | Critical approvals, IaC scans, deployment controls |

If `contracts-sdk` must be read by multiple teams, consider Project Read for authorized groups or a dedicated shared-libraries project. **Never grant full CORE Write just so someone can read an SDK.**

### Passing Criteria

- You do not mistake `Create` as merely creation rights while forgetting it includes Write.
- Broad project permissions are bounded by trust boundaries.
- CI and merge checks are genuinely enforced per plan/setting.
- CODEOWNERS and reviewer settings are not confused with merge permissions.

## 21. Exercise B — Detecting Drift When a Repo Moves Projects

### Scenario

~~~text
Repo: orders-api

Before:
  Project LAB
  Project group lab-dev: Write
  Repo merge strategy: Merge commit (local override)
  No branch restriction on main
  PR review: 1 default reviewer
  Pipelines: no required security check

Moved to:
  Project CORE
  Project group core-dev: Write
  Project branch restriction: main protected + 2 approvals
  Project merge strategy: Squash
  Project default reviewers: core-reviewers
  Premium enforcement: enabled
~~~

### Tasks

1. Upon moving the repo to CORE, which permissions can change immediately?
2. Is CORE's `main` branch restriction enforced on `orders-api`?
3. Does the repo automatically switch to Squash solely because the project default is Squash? What must you check?
4. Can repo default reviewers differ from project defaults?
5. From which branch is the repo's CODEOWNERS read when opening a PR to `main`?
6. Do missing CI security checks automatically appear upon moving projects?
7. If the repo creates an “Everyone can merge” rule, can it bypass CORE's restriction?
8. With Premium enforcement enabled, what happens if a PR lacks enough approvals?
9. Build a Desired/Actual/Drift/Owner/Remediation table for 6 controls.
10. Draft a rollback plan if the project move disrupts CI/PRs.

### Sample Table

| Control | Desired CORE | Actual Post-Move | Result |
| --- | --- | --- | --- |
| Project Write | `core-dev` | Inherited from CORE | Audit resulting permissions |
| Main restriction | Protected | CORE rule enforced | Test effective merge |
| Merge strategy | Squash | May retain local Merge commit | Must enable/verify inherit |
| Reviewer | `core-reviewers` | Repo settings may differ | Check on new PR |
| CI security | Required jobs | Not auto-added to YAML | Drift; open PR to fix CI |
| Privacy | Private | Preserved on repo | Confirm not Public |

### Lesson

**Project placement immediately changes certain permissions/rules, yet does not overwrite repository files or local overrides.** A successful rollout compares actual state after the move rather than trusting the project name alone.

## 22. Exercise C — Auditing 8 Repositories Without Modifying Live Configs

### Fictional Data

~~~csv
repo,project,is_private,project_write_group,main_protected,approvals,merge_enforced,ci_present,merge_strategy_inherited,owner
orders-api,CORE,true,core-dev,true,2,true,true,true,team-core
payments-api,CORE,true,core-dev,true,2,true,true,true,team-payments
contracts-sdk,CORE,true,core-dev,true,1,true,true,false,team-core
mobile-ios,MOBILE,true,mobile-dev,true,1,true,true,true,team-mobile
mobile-android,MOBILE,true,mobile-dev,false,1,true,true,true,team-mobile
terraform-production,PLAT,true,platform-dev,true,2,true,true,true,platform
pipeline-helpers,PLAT,true,platform-dev,true,1,true,true,false,platform
public-demo,LAB,false,lab-dev,false,0,false,false,false,education
~~~

Assume baseline:

~~~text
CORE:
  private, main protected, 2 approvals, enforced, CI present.

MOBILE:
  private, main protected, 1 approval, enforced, CI present.

PLAT:
  private, main protected, 2 approvals for critical repos,
  CI present, merge strategy reviewed.

LAB:
  public allowed with approval; no production secrets.
~~~

### Tasks

1. Classify repositories as **Compliant**, **Drift**, or **Need verification**.
2. Why might `contracts-sdk` having 1 approval deviate from the CORE baseline?
3. Why does `mobile-android` fail due to `main_protected=false`?
4. Does `pipeline-helpers` having `merge_strategy_inherited=false` guarantee an error?
5. Why can't `public-demo` be automatically marked Fail solely from `is_private=false`?
6. Does the CSV prove CI includes security scans, or only that YAML exists?
7. Which fields require admin-scoped GET API calls to read?
8. If an audit gets `403` on a repo, which status should be recorded?
9. Propose a risk-based remediation order.
10. Draft an issue template containing owner, desired, actual, risk, approval, and deadline.
11. Explain why you should not run a script fixing all rows simultaneously.
12. Explain how to verify post-remediation using PR/branch tests.

### Suggested Conclusions

- `orders-api`, `payments-api`, and `mobile-ios` appear **Compliant on the displayed fields**, yet still require live verification.
- `contracts-sdk` needs review of its approval baseline and merge strategy inheritance.
- `mobile-android` has **Drift** because main is unprotected.
- `terraform-production` needs verification of owner/approvals and confirmation that CI runs real IaC checks.
- `pipeline-helpers` requires checking actual merge strategy; `false` inheritance alone does not prove a wrong strategy if a valid exception exists.
- `public-demo` may be an approved LAB exception, provided it contains zero secrets.
- The CSV does not capture all effective settings, so you cannot certify everything safe from the table alone.

## 23. Common Operational Pitfalls

| Symptom | Common Cause | Check / Remediation |
| --- | --- | --- |
| New repo lacks a default branch | Project restriction blocks bootstrap branch | Check project branching model and bootstrap rights |
| User removed from Repo Write can still push | Holds Project Write/Create/Admin or another group | Check effective project/group permissions |
| Repo Admin cannot edit project ACL | Project permissions are inherited; only project admin edits | Edit in Project settings via authorized role |
| Newly created repo lands in wrong project | Automation omits project key or picks wrong default | Verify project during provisioning; check REST create behavior |
| Repo moved project yet CI fails | Git YAML, variables, runners, webhooks don't auto-update | Check Pipeline logs and repo configs |
| Project sets 2 approvals yet PR merges without them | Merge checks advisory only, Premium not enforced, or pattern mismatch | Check plan, Prevent a merge, and branch patterns |
| Repo tries to relax project restriction | Project rule remains enforced | Use formal exception or project redesign, not fake overrides |
| Project merge strategy is Squash yet repo uses Merge commit | Repo override or inheritance not enabled on move | Enable inheritance with approval; check actual |
| Wrong default reviewers after project move | Repo settings specify other reviewers | Check Project/Repo Default reviewers and test new PR |
| CODEOWNERS doesn't add reviewers | File only on source branch, bad path/glob, missing permissions | Check destination branch, users/groups, and PR diff |
| Green CI yet security checks didn't run | Job skipped/ignored; last-commit build doesn't reflect full suite | Inspect YAML, runs, merge checks |
| Runners don't pick up jobs | `runs-on` doesn't match labels/scope | Inspect runner inventory and Online status |
| Repo gets overly broad workspace secret | Workspace variables shared by too many users/repos | Narrow scope, rotate credentials |
| Unowned webhook | Team changed, stale endpoint | Inventory, confirm owner, retire via change plan |
| Signed commit enforcement blocks bot | Bot doesn't sign commits or uses wrong key | Prepare signing/rollout beforehand |
| API audit returns `403` | Token lacks scope or access | Check endpoint scopes; report Unknown |
| Drift report incomplete (only first page) | Ignored `next` link | Paginate completely, reconcile item counts |
| Cannot create public repo in private project | Private projects allow private repos only | Adjust classification; never relax confidentiality casually |
| Project settings changed yet older repos unchanged | Certain settings require explicit inheritance | Check `override-settings`/repo UI |
| Too many reviewers added to PR | Overly broad default reviewers/CODEOWNERS groups | Redesign reviewer selection and approvals |
| Projects too fragmented or too huge | Grouped along wrong trust boundaries | Review taxonomy based on permissions/ownership |
| Lost release rights after standardization | New rule blocks CI pushes/deploys | Check bot scopes and source branch exemptions |
| Confusing overlapping rules | `*`, `main`, and branch types all apply | Test effective branch permissions in sandbox |

## 24. Self-Check Questions

1. Why do multi-team workspaces face configuration drift risks?
2. How do workspaces, projects, and repositories differ in governance scope?
3. Does every repository setting automatically inherit from the project?
4. Do project permissions apply to existing repositories?
5. Does `Project Create` include Write and Read?
6. Can a Repo Admin edit inherited Project Write permissions?
7. Why can granting Project Read be overly broad for sensitive repos?
8. Do project branch restrictions apply to every repo in the project?
9. Can a repo create an “Everyone can merge” rule to override a project-level restriction?
10. Can `*` and `main` branch restrictions overlap?
11. Does a “2 approvals” merge check on a non-enforcing plan guarantee blocking merges?
12. Which Premium setting blocks merges when checks fail?
13. Which commit in a PR should build checks evaluate?
14. Does a project branching model automatically create or block all branch names?
15. Why must repos moved into a project have merge strategy inheritance checked?
16. Can project default reviewers and repo default reviewers differ?
17. Is CODEOWNERS read from a PR's source or destination branch?
18. Does CODEOWNERS automatically block merges if assigned reviewers don't approve?
19. How do private projects and private repositories differ?
20. Can a public repo be moved directly into a private project?
21. Does `bitbucket-pipelines.yml` automatically copy to every repo via project settings?
22. What is the precedence order among Pipeline, Deployment, Repository, and Workspace variables?
23. Why do shared workspace secrets pose risks across multiple repositories?
24. Are runner labels a security boundary?
25. When moving a repo to a new project, what is the most critical permission check?
26. Does a repo having a basic CI YAML prove security controls are met?
27. What kind of scope may `GET /override-settings` require?
28. If the API returns 403, can you mark the repo Compliant?
29. What attributes distinguish an “approved exception” from “drift”?
30. Why shouldn't you bulk-apply settings before canary testing?
31. Can project-level branch protection block default branch creation on a new repo?
32. Does an auto-added reviewer mean a PR has satisfied approval requirements?
33. When should you use custom Forge merge checks at the workspace/project level?
34. Is a Public repo inside a Public project safe for storing internal source code?
35. Why is a template repo a code-creation aid rather than an enforcement policy?
36. What evidence should be saved after project standardization?

### Key Answer Hints

- **Q3:** No; depends on the setting. Project permissions/restrictions differ from branching model/merge strategy inheritance.
- **Q4:** Yes, project permissions apply to existing and new repos.
- **Q5:** Yes; Create includes Write/Read.
- **Q9:** No; repository rules cannot weaken project-level restrictions.
- **Q11:** No; if advisory only, authorized users can still merge.
- **Q12:** Premium and `Prevent a merge with unresolved merge checks`.
- **Q13:** The PR's last commit for applicable build checks.
- **Q15:** Moved repos may retain local merge strategy overrides and require enabling inherit.
- **Q17:** Destination branch.
- **Q18:** No; requires separate merge checks, enforced depending on plan.
- **Q20:** No.
- **Q21:** No; must be copied/deployed via Git/PR.
- **Q22:** Pipeline > Deployment > Repository > Workspace.
- **Q24:** No; runner labels only select workers.
- **Q28:** No; Unknown/Not verified.
- **Q29:** Has an owner, approval, expiration, and compensating control.
- **Q30:** Can accidentally block pushes/merges, open permissions, or break CI at scale.
- **Q31:** Yes; Atlassian publishes a dedicated KB for this case.

## 25. Checklist for Multi-Team Standardization Rollout

- [ ] Project taxonomy aligns with trust boundaries, ownership, and permission needs.
- [ ] Versioned baseline/policy exists, classifying Critical/Standard/Sandbox tiers if needed.
- [ ] Every project has an owner/backup and description.
- [ ] Project permissions (Read/Write/Create/Admin) reviewed; Create is not over-granted.
- [ ] Project branch restrictions configured and verified for main and release branches.
- [ ] No plans rely on fake repo overrides to “relax” project restrictions.
- [ ] Merge checks genuinely enforce on Premium if policy requires blocking merges.
- [ ] CI build statuses reflect real checks and the last commit.
- [ ] Branching models and merge strategies verified at both project settings and repo inheritance.
- [ ] New repos and moved repos checked for branch bootstrap behavior.
- [ ] Default reviewers hold appropriate rights; CODEOWNERS sits on the destination branch.
- [ ] Reviewer assignment is not confused with merge approval enforcement.
- [ ] Repo privacy, fork policy, and signed commits checked per tier.
- [ ] `bitbucket-pipelines.yml`, README, and CODEOWNERS delivered to repos via PRs.
- [ ] Secrets properly scoped; credentials never printed in logs.
- [ ] Runners, webhooks, access tokens, and deployment settings have owners.
- [ ] Desired/actual inventory tracks Compliant/Drift/Exception/Unknown states.
- [ ] Audit REST API calls use proper scopes and handle pagination, 403, and 429.
- [ ] Change plans list affected repos, approvals, before/after state, and rollback.
- [ ] Sandbox/canary tested prior to broad rollout.
- [ ] Every exception has an owner, justification, expiry, and compensating controls.
- [ ] Periodic drift checks and owner recertification scheduled.
- [ ] Never performed bulk production edits merely to complete an exercise.

## Official References

- [Atlassian — Configure project settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/): Bitbucket Cloud project settings overview.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): project keys, private projects, repositories, and configuration limits.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Read, Write, Create, Admin; applies across all repos in project.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): project-level branch permissions/merge checks enforced on repositories.
- [Atlassian KB — Cannot override project level merge check at repository level](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/): why repos cannot relax project restrictions.
- [Atlassian — Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/): development/production branches, types/prefixes, and default branch deletion.
- [Atlassian — Set up a merge strategy for a project](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/): merge strategies and inheritance for existing repos.
- [Atlassian — Add default reviewers to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/): project reviewers and Read project permission requirement.
- [Atlassian — Set up and use code owners](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-code-owners/): `.bitbucket/CODEOWNERS`, destination branch, group strategies.
- [Atlassian — Use pull requests for code review](https://support.atlassian.com/bitbucket-cloud/docs/use-pull-requests-for-code-review/): additive behavior of default reviewers and CODEOWNERS.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): checks, last commit, warning vs. Premium enforcement.
- [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): workspace/project/repo Forge checks and required check inheritance.
- [Atlassian — Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/): moving repos within the same workspace and public/private constraints.
- [Atlassian KB — No default branch generated when creating repository](https://support.atlassian.com/bitbucket-cloud/kb/no-default-branch-is-generated-when-creating-a-repository-in-bitbucket-cloud/): branch restrictions blocking bootstrap.
- [Atlassian — Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): Public/Private, fork policies.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): scopes and Pipelines variable precedence.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): deploy permissions and environment restrictions.
- [Atlassian Developer — Bitbucket Cloud REST API: Projects](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-projects/): project/default reviewers/permissions endpoints.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): repo metadata, override settings, and inheritance state.
- [Atlassian Developer — Bitbucket Cloud REST API: Branch restrictions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branch-restrictions/): GET branch rules, API scopes, and overlap.
- [Atlassian Developer — Bitbucket Cloud REST API: Branching model](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-branching-model/): project/repo/effective branching model endpoints.
- [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/): audit events when policies and repository settings change.

> **Remember:** Standardizing Bitbucket Cloud across multiple teams is not “copying every setting into every repo”. Place **shared permissions and restrictions at the project level**, verify **inheritance/override behavior** per setting type, manage **CODEOWNERS and Pipelines YAML in Git**, protect secrets and integrations, and measure **effective configuration** through audits and testing. Every multi-project change needs an owner, a cohort rollout plan, time-bound exceptions, and proof that PR/CI/CD workflows remain uncompromised.
