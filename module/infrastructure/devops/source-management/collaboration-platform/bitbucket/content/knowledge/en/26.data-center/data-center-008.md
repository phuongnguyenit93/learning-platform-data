# Configuring Branch Permissions and Merge Checks by Version

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, teams use workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to govern code changes. With **Bitbucket Data Center**, administrators can control branch operation rights at the project/repository level and enforce mandatory conditions before merging PRs.

These two configuration sets are closely related yet answer two different questions:

- **Branch permissions:** Who may push, delete, rewrite history, or create a branch matching a protected pattern?
- **Merge checks:** Which conditions must a PR satisfy before merging, such as approvals, passing builds, completed tasks, or passing Code Insights reports?

A safe PR workflow normally needs both. Enforcing merge checks while still permitting direct pushes lets writers bypass PRs. Blocking direct pushes without merge checks still lets PRs merge without reviews or green CI.

After this lesson, you will be able to:

1. Distinguish global permissions, project/repository permissions, branch permissions, and merge checks.
2. Configure branch permissions at the project level for multiple repositories or at the repository level for narrow exceptions.
3. Choose branch names, branch patterns, or branching models as targets.
4. Understand the restrictions: Prevent all changes, Prevent branch creation, Prevent deletion, Prevent rewriting history, and Prevent changes without a pull request.
5. Design exemptions for users, groups, and SSH access keys without undermining policy intent.
6. Configure the five default merge checks, Code Insights checks, required builds, and custom merge checks.
7. Distinguish project inheritance from repository overrides; understand key changes in Bitbucket 8.10, 9.4, and 10.2.
8. Test effective behavior with PR/Git operations in a sandbox and use REST APIs for inventory.
9. Build baselines, exception approval workflows, audits, and rollbacks matched to the installed version.

> **Scope and documentation baseline:** This lesson applies to **Bitbucket Data Center**, not Bitbucket Cloud. As of **December 15, 2026**, this lesson uses Bitbucket Data Center **11.0** documentation as the current reference baseline while explicitly noting features introduced in earlier releases. Exact UI and capabilities must be verified on your running version. Project names, repositories, branches, and groups are simulated examples. Never test force pushes, branch deletions, merge policy edits, or upgrades on production just to complete this lesson.

## 1. Distinguishing Branch Permissions and Merge Checks

### 1.1. Branch Permissions Control Git Operations on Refs

A branch permission is a **restriction** applied after Bitbucket determines a user holds project/repository access. It limits operations on a matching branch, branch type, pattern, or ref.

When a repository lacks branch permissions, anyone with commit access can push to branches under their write rights. When restrictions exist, Bitbucket checks whether the actor is permitted to update that ref and rejects the Git operation if not.

Example:

~~~text
Repository: orders-api

Project permission:
  group backend-dev = Write

Branch permission:
  main = Prevent changes without a pull request
  release/** = Prevent rewriting history + Prevent deletion

Expected outcome:
  backend-dev can still push feature branches
  backend-dev cannot push directly to main
  backend-dev cannot force push or delete release/*
  changes to main flow through PRs and merge checks
~~~

Branch permissions do not replace project/repository permissions. Users still need appropriate read/write permissions before branch restrictions take effect.

### 1.2. Merge Checks Control PR Merge Operations

A merge check is a condition Bitbucket evaluates when merging a PR. Conditions can evaluate reviewer approval counts, whether all reviewers approved, whether any reviewer marked Changes requested, whether PR tasks are resolved, whether enough successful builds exist, whether Code Insights reports pass, or results from an organization-installed merge check plugin.

Example:

~~~text
PR: feature/order-export -> main

Review:
  2 approvals required
  no reviewer has selected Changes requested

Tasks:
  all tasks resolved

CI:
  orders-api-unit = SUCCESSFUL
  orders-api-security = SUCCESSFUL

Merge:
  allowed only when all required checks pass
~~~

Merge checks do not stop someone from pushing directly to `main`. To mandate changes flow through PRs, configure the appropriate branch permission.

### 1.3. Comparison Table

| Question | Branch permissions | Merge checks |
| --- | --- | --- |
| Block direct push to `main` | Yes, via Prevent changes without a pull request | No |
| Block force push/history rewrite | Yes, via Prevent rewriting history | Not directly |
| Block deleting branch/tag | Yes, via Prevent deletion | No |
| Block creating new branch matching pattern | Yes since 9.4 via dedicated Prevent branch creation | No |
| Require 2 approvals | No | Yes |
| Require default reviewers to approve | No | Can combine default reviewers and approval checks |
| Require specific build to pass | No | Yes, via Required builds |
| Require Code Insights report to pass | No | Yes |
| Configuration scope | Project or repository | Project or repository; some checks have dedicated settings |
| Effect on Git push | Checks ref update permission | Not a direct-push enforcement mechanism |
| Effect on PR merge | Restrictions can limit branch updates | Evaluates PR merge eligibility |

**Design rule:** Branch permissions guard the write path onto branches; merge checks guard change quality and sign-off before merging.

## 2. Permission Scopes in Bitbucket Data Center

### 2.1. Global, Project, and Repository Permissions

Bitbucket layers multiple permission tiers:

| Layer | Scope | Example |
| --- | --- | --- |
| **Global permissions** | Entire Bitbucket instance | Licensed user, project creator, admin, system admin |
| **Project permissions** | All repositories in a project | Read, Write, Admin |
| **Repository permissions** | Single repository | Read, Write, Admin |
| **Branch permissions** | Branch, pattern, or branch type in project/repo | Block direct push to `main` |
| **Merge checks** | PR merge conditions in project/repo | Minimum 2 approvals |

Global permissions are not an instance-wide branch rule set. Branch permissions live at the **project** or **repository** level; global permissions govern account-level privileges.

### 2.2. Branch Permissions Are Restrictions Evaluated After Write Rights

Suppose a user holds Repository Write yet a branch permission blocks updating `main`:

~~~text
User: developer-a
Repository: orders-api
Repository permission: Write

Branch restrictions:
  main:
    Prevent changes without a pull request

Test:
  git push origin HEAD:main

Result:
  Bitbucket rejects the update to main
  User can still push feature branches unless blocked by other rules
~~~

Never grant Repository Admin solely so a developer can bypass a branch restriction. Exemptions must target specific users/groups/access keys with documented justification, owner, and review date.

### 2.3. Project and Repository Scopes Are Cumulative

- **Project branch permissions** apply across all repositories in the project.
- **Repository branch permissions** add restrictions for a specific repository.
- Creating a repository rule does not delete project rules.
- An exemption in a repository rule applies only to that rule; it does not automatically exempt the user from a project rule.
- When multiple rules match one ref, all matching rules and their exemptions must be evaluated.

Example:

~~~text
Project CORE:
  main -> Prevent changes without a pull request
  main -> Prevent deletion

Repository payments-api:
  main -> Prevent rewriting history

Effective policy on payments-api/main:
  direct push blocked
  branch deletion blocked
  history rewrite blocked
~~~

This is why you must verify **effective behavior**, rather than inspecting only repository-level rules.

## 3. Identifying Branches to Protect

### 3.1. Three Ways to Select Scope

When creating a branch permission, Bitbucket offers Branch name, Branch pattern, or Branching model:

1. **Branch name:** a specific branch such as `main`.
2. **Branch pattern:** multiple branches matching a pattern such as `release/**`.
3. **Branching model:** a branch type defined in the branching model, such as Release or Development.

| Option | When to use | What to verify |
| --- | --- | --- |
| Branch name | Protect `main` or fixed production branches | Does the repository use that exact branch name? |
| Branch pattern | Protect all release/hotfix branches | Does the pattern unexpectedly match nested branches or tags? |
| Branching model | Team standardized Feature/Release/Hotfix | Is the branching model configured consistently across repos? |

### 3.2. Understanding Pattern Syntax

Bitbucket uses Apache Ant-style patterns:

| Wildcard | Meaning |
| --- | --- |
| `?` | Single character, excluding path separator |
| `*` | Zero or more characters without crossing path separators |
| `**` | Zero or more path segments |

Examples:

| Pattern | Example matches |
| --- | --- |
| `main` | `main` branch |
| `release/*` | `release/2.1`, `release/3.0` |
| `release/**` | `release/2.1`, `release/2026/q4`, `release/customer/a` |
| `hotfix/**` | Multi-level hotfix branches |
| `*` | Broad pattern—test carefully before using |
| `tags/**` | Can match refs inside the tags namespace or matching names |

**Important note:** Branch permission patterns can match both branch and tag refs. Never assume a rule affects branches alone. When protecting `release/**`, verify whether tags or nested refs match the pattern.

Patterns match against the suffix of fully qualified refs. A Git branch named `main` is represented as `refs/heads/main`; tags take the form `refs/tags/{tag-name}`.

### 3.3. Testing Patterns Before Enforcement

Use a test table:

| Ref to test | Should it match `release/**`? |
| --- | --- |
| `refs/heads/release/2.1` | Yes |
| `refs/heads/release/2026/q4` | Yes |
| `refs/heads/feature/release-note` | No |
| `refs/heads/main` | No |
| `refs/tags/release/2.1` | May match depending on namespace/pattern; must verify |

Never deploy an overly broad pattern straight to production. Create a sandbox with similar branch/tag names, check rules in the UI, and test pushes with differently privileged accounts.

## 4. Types of Branch Permissions

### 4.1. Prevent All Changes

Blocks pushes to selected branch/branches and restricts creating new branches matching that branch or pattern.

Use when a ref must remain completely immutable in a workflow, such as archived snapshot branches or tightly controlled refs.

Do not select Prevent all changes on `main` if teams still merge PRs normally without verifying merge behavior. To mandate changes flow through PRs, consider **Prevent changes without a pull request**.

### 4.2. Prevent Branch Creation — Since Bitbucket 9.4

This restriction blocks creating new branches matching the specified branch name or pattern.

Example:

~~~text
release/**:
  Prevent branch creation
  Exemption: release-managers

hotfix/**:
  Prevent branch creation
  Exemption: incident-commanders
~~~

Use cases: only release managers create release branches; only incident coordinators create hotfix branches; prevents ad-hoc release branch creation outside process.

**Version boundary:** Bitbucket Data Center **9.4** introduced a dedicated permission to restrict branch creation by branch pattern or branching model. On earlier versions, do not assume ordinary branch permissions block branch creation; older documentation describes restrictions primarily applying to updates on existing branches/tags.

### 4.3. Prevent Deletion

Blocks deleting selected branches or tags. Use for `main`, production branches, maintenance release branches, and release tags needed for audit/rollback.

Avoid protecting every feature branch indefinitely. Merged feature branches should be cleaned up per retention policies, while key release tags stay protected.

### 4.4. Prevent Rewriting History

Blocks history rewrites on selected branches, such as force pushes or rebases rewriting published history.

Use for `main`, production/release branches, multi-team shared branches, and refs consumed by CI/CD or deployment systems.

Never grant broad force-push exemptions to developer groups. If history repair is required, schedule a change window, back up, notify contributors, and act via an authorized owner.

### 4.5. Prevent Changes Without a Pull Request

Blocks direct pushes to the selected branch; changes must flow through a PR.

This is typically the foundational restriction for integration or production branches:

~~~text
main:
  Prevent changes without a pull request

release/**:
  Prevent changes without a pull request
  Prevent rewriting history
  Prevent deletion
~~~

Developers can still push source feature branches if they hold Write access, then open PRs, complete reviews, run CI, and merge when checks pass.

### 4.6. Exemptions for Users, Groups, and Access Keys

When creating a rule, administrators can exempt specific users, groups, or SSH access keys.

An exemption means that rule does not apply to the chosen identity/credential. Without an exemption, the restriction applies to everyone matching the scope.

Example:

~~~text
Rule:
  Branch: main
  Restriction: Prevent changes without a pull request
  Exemptions:
    - group: release-automation

Reason:
  Release bot needs to commit version metadata via a controlled workflow.

Conditions:
  dedicated credential, clear owner, least scope,
  audit logs, rotation, and pipeline tests.
~~~

Never add an exemption simply because a pipeline is failing. Identify the source branch, credential, job, and push need before changing policy.

## 5. Configuring Branch Permissions at the Project Level

### 5.1. When to Use Project-Level Rules?

Use project-level branch permissions when multiple repositories share a baseline—e.g., every repo in CORE protects `main`, every repo in PLAT protects release branches, or a team shares one branching workflow.

Project rules eliminate repetitive setup and prevent newly created repositories from being left unprotected.

### 5.2. Configuration Steps

Requires **Project Admin**:

1. Open the project in Bitbucket Data Center.
2. Select **Project settings**.
3. Select **Branch permissions**.
4. Select **Add permission**.
5. Choose scope via Branch name, Branch pattern, or Branching model.
6. Select the desired Restriction.
7. Add exemptions for users/groups/access keys only if justified.
8. Double-check scope and exemptions.
9. Select Create.
10. Record change ticket, approver, project, and review date.

### 5.3. Project Baseline Example

~~~text
Project: CORE

Rule 1
  Matcher: main
  Restriction: Prevent changes without a pull request
  Exemptions: none

Rule 2
  Matcher: main
  Restriction: Prevent rewriting history
  Exemptions: none

Rule 3
  Matcher: main
  Restriction: Prevent deletion
  Exemptions: none

Rule 4
  Matcher: release/**
  Restriction: Prevent rewriting history
  Exemptions: release-managers (if required by policy)

Rule 5
  Matcher: release/**
  Restriction: Prevent deletion
  Exemptions: none
~~~

This is an illustrative template, not an automatic default generated by Bitbucket. Verify each repo's workflow before applying.

### 5.4. Permissions and Scope of Impact

- Project Admin can create branch permissions covering all repositories in the project.
- Repository Admin can add repository-specific branch permissions.
- Project rules affect new repositories added to the project.
- Project rule changes should be communicated to all repository-owning teams in the project.
- Branch permissions do not replace repository/project access control.

## 6. Configuring Branch Permissions at the Repository Level

### 6.1. When Are Repository-Level Rules Needed?

Use repository-level rules for justified exceptions—for example, a repo needing extra protection on `production`, unique release branch naming conventions, protected `stable` branches, or an approved special automation identity.

Repository rules are **additive** to project-level branch permissions. Never add a repository-level exemption assuming it removes a project restriction.

### 6.2. Configuration Steps

Requires **Repository Admin**:

1. Open the repository.
2. Select **Repository settings**.
3. Select **Branch permissions**.
4. Select **Add permission**.
5. Select branch name/pattern/branching model.
6. Select restriction.
7. Add approved exemptions if needed.
8. Select Create.
9. Verify project rules remain active.
10. Test operations on a sandbox or test branch.

### 6.3. Project + Repository Rules Example

~~~text
Project CORE:
  main:
    Prevent changes without a pull request
    Prevent deletion

Repository payments-api:
  production:
    Prevent rewriting history
    Prevent deletion

Repository orders-api:
  release/**:
    Prevent branch creation (if supported by version)
~~~

If `payments-api` has both `main` and `production` branches, each branch enforces its matching rules. Always verify effective access rather than judging by repository name.

## 7. Version Boundaries for Branch Permissions

### 7.1. Bitbucket Prior to 9.4

Documentation for older versions describes branch permissions as restrictions evaluated after project/repository permissions, blocking unauthorized pushes or deletions by branch name, pattern, or branching model.

However, docs predating the dedicated branch-creation restriction note that branch permissions do not inherently prevent creating new branches; they are evaluated when updating existing branches/tags.

When administering older instances:

- Do not assume Prevent changes without a pull request blocks branch creation.
- Do not assume Prevent deletion stops all ref creation.
- Use project/repository permissions to govern who can create branches per version capabilities.
- If pattern-based branch creation restriction is mandatory, verify version support and plan an upgrade if required.

### 7.2. From Bitbucket Data Center 9.4

Atlassian added the **Prevent branch creation** restriction.

It applies by branch name, branch pattern, or branching model. This restriction helps cascading merge workflows or release workflows requiring tight control over who creates branches.

**Do not confuse:** Prevent all changes blocks pushes and restricts creating branches matching the pattern; Prevent branch creation is the dedicated restriction specifically blocking new branch creation by matcher.

### 7.3. From Bitbucket Data Center 8.10: Configuration Change Controls

Bitbucket 8.10 added stricter governance controls over several project-level settings:

- Merge checks.
- Merge strategies.
- Branch settings (such as branching model).
- Hooks.

For supported settings, project admins can choose **Don't allow changes** at the repository level. When enabled, existing custom repository settings for that setting can be wiped and the repository inherits project settings.

**Clear distinction:** This locks customization for Atlassian-listed setting categories; do not treat it as a universal lock button for all branch permission ACLs. Project/repository branch permissions must still be inspected per rule.

### 7.4. From Bitbucket Data Center 10.2: Merge Queues

Merge queues arrived in Bitbucket Data Center **10.2**.

They do not replace branch permissions or merge checks. A merge queue adds a step queueing PRs, generating a merge result commit, and running required builds/checks against the combined code destined for the target branch.

### 7.5. Bitbucket Data Center 11.0 — Current Documentation Baseline

Documentation for 11.0 continues covering project and repository branch permissions, five default merge checks, project inheritance and repository overrides, restricting repository-level merge check customization from 8.10, Code Insights merge checks, required builds, and merge queues.

When checking an instance, always verify the **exact running version/build number** and matching docs. Features in newer docs are not guaranteed on older instances.

## 8. Branch Permissions by Workflow

### 8.1. Baseline for `main`

Common baseline:

| Restriction | Goal |
| --- | --- |
| Prevent changes without a pull request | Block direct pushes to `main` |
| Prevent rewriting history | Block force pushes/rebases rewriting `main` |
| Prevent deletion | Block deleting `main` |
| Merge checks | Require approvals, CI, and resolved tasks |

Test how branch permissions interact with server-side merges. Use sandbox PRs and varied accounts to confirm review/release teams can still merge cleanly.

### 8.2. Baseline for Release Branches

~~~text
Matcher: release/**

Restrictions:
  Prevent rewriting history
  Prevent deletion

Optional:
  Prevent changes without a pull request
  Prevent branch creation (9.4+)
~~~

Some organizations create release branches via automation; others leave it to release managers. Pick restrictions matching the release model rather than applying every option simply because a branch is named `release`.

### 8.3. Baseline for Feature Branches

Feature branches usually require frequent developer pushes. Allow Write users to push to feature branches while using PRs to integrate into `main`.

Avoid putting Prevent all changes across feature branches if developers must push updates regularly.

### 8.4. Baseline for Hotfixes

~~~text
hotfix/**:
  Prevent rewriting history
  Prevent deletion
  Optional: Prevent branch creation
  Exemptions: incident-commanders / release-managers
~~~

Hotfixes require speed yet still need governance over branch creation, reviewers, builds, and mergers. Emergency workflows require auditing and post-incident review.

### 8.5. Suggested Matrix by Branch Type

| Branch type | Direct push | Force push | Delete | PR/merge checks |
| --- | --- | --- | --- | --- |
| `main` | Blocked | Blocked | Blocked | Mandatory |
| `release/**` | Per policy; typically via PR | Blocked | Blocked | Mandatory |
| `hotfix/**` | Can restrict to incident owners | Blocked once shared | Blocked during release window | Mandatory or emergency workflow |
| `feature/**` | Allowed for Write | Per policy | Allowed for post-merge cleanup | PR upon integration |
| `experiment/**` | Per sandbox policy | May allow | Allowed | Never used for production |

These are suggested baselines; tailor to data classification and release workflows.

## 9. Five Default Merge Checks

### 9.1. All Reviewers Approve

Requires every reviewer on the PR to approve before merging.

Use when reviewer lists are deliberately curated. If PRs attach large reviewer lists, this check can create bottlenecks because every single reviewer must approve.

### 9.2. Minimum Approvals

Requires a minimum number of approvals.

Example:

~~~text
Minimum approvals: 2

PR reviewers:
  reviewer-a: Approved
  reviewer-b: Approved
  reviewer-c: Unapproved

Approval count check:
  PASS (2 approvals)
~~~

Minimum approvals alone does not guarantee review by a specific specialist team. To require security or platform sign-off, combine default reviewers, reviewer groups, or CODEOWNERS workflows.

### 9.3. Minimum Successful Builds

Requires a minimum count of passing builds before merging.

Example:

~~~text
Minimum successful builds: 2

Build statuses on PR:
  unit-tests: SUCCESSFUL
  integration-tests: SUCCESSFUL
  security-scan: FAILED

If only counting successful builds:
  2 passing builds satisfy the count check.

If policy mandates security-scan must pass:
  use Required builds or a dedicated merge check by build key.
~~~

Key takeaway: **Minimum successful builds** counts passing builds; it does not verify which exact jobs passed. To enforce specific jobs, use Required builds.

### 9.4. No Changes Requested

Blocks merge if any reviewer marked the PR **Changes requested**.

In older versions, this status label was called **Needs work**. Bitbucket 8.10 renamed it to **Changes requested**.

Do not confuse this status with an ordinary comment. It is an explicit review state that fails the merge check.

### 9.5. No Incomplete Tasks

Requires all PR tasks to be resolved before merging.

Use tasks for actionable review items: bug fixes, missing tests, doc updates, migration checks, or permission/secret checks.

Never mark tasks complete solely to unblock merging. Reviewers should confirm the work is actually addressed.

### 9.6. Combining Default Reviewers with Approvals

Atlassian states that if both default reviewers and minimum approvals are configured, **both conditions must pass**.

Example:

~~~text
Default reviewers:
  platform-reviewers

Minimum approvals:
  2

PR:
  reviewer-a (default reviewer) = Approved
  reviewer-b = Approved
  reviewer-c = Unapproved

If default reviewers only requires reviewer-a:
  default reviewer requirement = PASS
  minimum approvals = PASS
~~~

If a required default reviewer has not approved, the PR can remain blocked even after hitting the minimum approval count.

## 10. Required Builds: Enforcing Specific Builds

### 10.1. How Does It Differ from Minimum Successful Builds?

| Minimum successful builds | Required builds |
| --- | --- |
| Requires a count of passing builds | Requires specific build keys to pass |
| Can pass with any N passing jobs without specifying which | Enforces exact named build jobs |
| Suits basic CI checks | Suits critical branches and multi-job pipelines |
| Requires CI build statuses | Requires build statuses plus exact matching keys |

Example:

~~~text
Required builds for main:
  CORE-UNIT
  CORE-INTEGRATION
  SECURITY-SCAN

Merge allowed only if all required build keys pass.
~~~

Do not replace specialized checks with an uncontrolled catch-all job if policy demands each test category individually.

### 10.2. Usage Conditions per Atlassian Documentation

Required builds merge check:

- Available in Bitbucket Data Center with an eligible license.
- Documentation specifies Bamboo 7.1+ or Bitbucket Server Integration Plugin 2.0.0+ for documented CI integrations.
- CI must publish build statuses against the matching commit.
- Build keys must match those configured in Required builds.

Documentation gives examples for Bamboo and Jenkins build keys. For Jenkins or other CI tools, verify your plugin/integration and how it publishes build statuses; never assume installing CI makes Bitbucket automatically recognize builds.

### 10.3. Configuring Required Builds

Per UI documentation:

1. Open the repository.
2. Select **Repository settings**.
3. Select **Required builds** or the matching item under Pull requests depending on version.
4. Select **Add required builds**.
5. Enter required passing build keys.
6. Select branch/ref matchers or target branches.
7. Configure exemptions only if workflow justifies it.
8. Save and test with a PR.
9. Verify build statuses arrive on commits.
10. Verify merges are rejected when a required build is missing.

Required builds can be scoped by target branch/pattern. Never use a CI display name if the build key sent to Bitbucket differs.

## 11. Code Insights Merge Checks

### 11.1. Code Insights Delivers Commit Reports

CI or analysis tools can publish Code Insights reports and annotations onto commits. Example reports: unit test summaries, security scans, dependency vulnerability scans, code quality/linting, coverage, and license/compliance scans.

Merge checks can require a specific report key to exist, require a passing status, or block annotations above a severity threshold.

### 11.2. Annotations Block Only on the Diff

Atlassian notes annotations block merges only when the annotation falls **on the PR diff**. Annotations elsewhere in modified files or on unmodified files may not block merging under this rule.

When configuring Code Insights merge checks:

1. Identify the exact report key.
2. Choose the required report status.
3. Choose the blocking annotation severity level.
4. Create a PR with an annotation on modified lines to test.
5. Create a PR with an annotation outside the diff to observe the difference.
6. Document version-specific behavior.

### 11.3. Project/Repository Configuration

Project admins configure Code Insights merge checks under **Project settings → Code Insights**. Repository admins configure them under **Repository settings → Code Insights**.

When sharing report keys across multiple repos, standardize naming and ensure CI sends reports to the right repository/commit.

## 12. Custom Merge Checks

### 12.1. Marketplace Merge Checks

System admins can install merge checks from Atlassian Marketplace. Once installed, project/repository admins can enable or disable checks within supported scopes.

Procedure:

1. System admin evaluates app/plugin, permissions, and version compatibility.
2. Install plugin per change management.
3. Open Project settings → Merge checks.
4. Select Add merge check.
5. Find and install/select the desired merge check.
6. Enable at project or repository level.
7. Test PRs both passing and failing the condition.
8. Verify behavior after upgrades.

Never install merge check plugins straight into production without verifying compatibility with your Bitbucket Data Center version and other plugins.

### 12.2. Developing Custom Merge Check Plugins

Bitbucket Data Center supports custom merge check plugins via its API/plugin framework.

A custom merge check can validate linked tickets, commit messages, sensitive paths, security scan reports, owners, or team/repository-specific policies.

Plugin developers must understand `RepositoryMergeCheck`, lifecycle hooks, performance impact, and failure handling on merge. Merge checks execute along the PR merge path; do not rely on them to replace Git push enforcement in branch permissions.

## 13. Project Merge Check Inheritance and Repository Overrides

### 13.1. Default Behavior

Project merge check settings are **inherited by repositories** by default.

Repository admins can leave a check Inherited from project, override by Enabling, or override by Disabling.

When a project admin updates a merge check, only inheriting repositories update automatically. Repositories with explicit overrides keep their local values.

Example:

~~~text
Project CORE:
  Minimum approvals = 2

Repo orders-api:
  Inherited = 2

Repo payments-api:
  Override = 1

Repo ledger-service:
  Inherited = 2

Project admin changes CORE minimum approvals = 3

Result:
  orders-api = 3
  payments-api = 1 (retains override)
  ledger-service = 3
~~~

### 13.2. Checking Inherited Status

On a repository:

1. Open **Repository settings → Merge checks**.
2. Inspect each check's status.
3. If overridden, verify owner and justification.
4. To revert to project baseline, choose **More actions → Inherit from project**.
5. Verify values after inheriting.
6. Save evidence.

Never assume a project-enabled check applies uniformly across every repo without checking overrides.

### 13.3. Locking Repository-Level Customization Since 8.10

Since Bitbucket Data Center 8.10, project admins can prevent repository admins from customizing a merge check:

1. Open **Project settings → Merge checks**.
2. Select More actions on the merge check.
3. Set Enable/Disable per baseline.
4. Select **Don't allow** to block repository-level customization.

Once enabled, existing repository-level custom settings for that merge check are deleted and repositories inherit the project configuration.

**Change warning:** This does not merely lock future edits; existing overrides can be wiped upon enforcement. Before enabling, export/inventory repo-level settings, identify valid exceptions, notify team owners, isolate exceptions into separate projects/policies if needed, obtain approval, test in sandbox, and check open PRs.

### 13.4. Distinguishing Merge Check Locks from Branch Settings

Bitbucket 8.10 also introduced controls for hooks, merge strategies, and branch settings to standardize project configuration.

Do not treat **Don't allow** as a lock over all branch permissions. Identify the exact setting category in the UI:

| Setting | Mechanism |
| --- | --- |
| Merge checks | Inherit/override; repo customization lockable since 8.10 |
| Branching model/project branch settings | Inherit/custom and version-specific restrictions |
| Branch permissions | Project and repository rules; repo rules supplement project rules |
| Merge strategies | Project settings inheritable/overridable; 8.10 added customization lock |
| Hooks | Project/repository configuration; stricter controls since 8.10 |

## 14. Merge Queues Since Bitbucket Data Center 10.2

### 14.1. What Problem Do Merge Queues Solve?

When multiple PRs target `main` concurrently, each PR may pass CI against its own source/target snapshot without including other PRs merged moments earlier. Two individually green PRs can still cause integration failures when combined.

Merge queues validate the **merge result commit** before updating the target branch.

~~~mermaid
flowchart TD
    A["PR reviewed and ready"] --> B["Add to merge queue"]
    B --> C["Bitbucket creates merge result commit"]
    C --> D["Required builds and checks run"]
    D --> E{"All checks pass?"}
    E -->|Yes| F["Update target branch and merge PR"]
    E -->|No| G["PR removed from queue, not merged"]
~~~

### 14.2. Merge Result Commit

A merge result commit is a temporary commit representing the PR combined with the latest target branch state plus any preceding PRs in the queue. CI runs on this commit to verify the actual integrated state destined for `main`.

### 14.3. Configuring a Merge Queue

Configurable at project and repository levels:

1. Project settings → Pull requests → Merge queue.
2. Add merge queue setting.
3. Choose target branch: Any branch, Default branch, Branch name, or Branch pattern.
4. Set merge timeout.
5. Set concurrent build limit.
6. Define repo inheritance or override.
7. Configure required builds for PR/merge queue execution types.
8. Review bypass permissions and emergency procedures.

### 14.4. Required Build Execution Types

Merge queue docs describe three options:

| Execution type | Requirement |
| --- | --- |
| Pull request and merge queue | Build must pass on latest PR commit and merge result commit |
| Pull request | Requires build pass only on latest PR commit |
| Merge queue | Requires build pass on merge result commit |

When using merge queues on `main`/production, consider validating the merge result commit so combined changes cannot break the target branch.

### 14.5. Bypass and Operations

Merge queues may allow repository admin bypass depending on configuration. System admins can set `mergequeue.bypass=false` in `bitbucket.properties` to disable bypass capability per documentation.

Never treat bypass as a routine fix for failing CI. Any emergency exception requires an incident/ticket record, approver, commit record, and post-merge verification.

## 15. Version Matrix: Notable Features and Changes

| Version | Change | Administrative implication |
| --- | --- | --- |
| Pre-8.10 | Project merge checks can be overridden by repos; `Needs work` label | Audit repo-level overrides and legacy status labels |
| **8.10** | Restrict repository-level customization for merge checks; stricter controls for hooks, merge strategies, and branch settings; `Needs work` renamed to `Changes requested` | Inventory before locking overrides; update runbooks/UI labels |
| **9.4** | Added `Prevent branch creation` permission | Can restrict creating new branches by pattern/branching model |
| **10.2** | Introduced merge queues; 10.2 is an LTS release | Validate merge result commits and required-build execution types |
| **11.0** | Current documentation baseline at Dec 15, 2026 | Reference 11.0 docs for new UI/API verification |

### 15.1. Pre-8.10: Manual Override Audits

If running pre-8.10:

- Repository admins can override merge checks at the repository level.
- Project admins lack the `Don't allow` lock available in newer releases.
- Changing a project-level check leaves overridden repos on their custom settings.
- Reviewer status may display `Needs work`.

Do not apply 11.0 UI instructions blindly to older instances without verifying menus.

### 15.2. 8.10: Standardization and Data Impact

When upgrading to 8.10+:

- Stricter controls arrive for merge checks, merge strategies, hooks, and branch settings.
- Project admins can select `Don't allow` on merge checks.
- Custom repo settings on locked checks can be deleted and reset to inherited.
- `Needs work` is renamed to `Changes requested`.

Generate before/after reports per repository and avoid locking an entire project at once before reviewing exceptions.

### 15.3. 9.4: Branch Creation Restrictions

On 9.4+:

- Dedicated `Prevent branch creation` restriction exists.
- Can protect patterns such as `release/**`.
- Can apply by branch type/branching model.
- Older instances lack this dedicated restriction per release notes.

If this feature is mandatory, confirm version support and upgrade plans before designing workflows around it.

### 15.4. 10.2+: Merge Queues

Merge queues handle high PR traffic by testing the actual merged result. Required builds must select the right execution type. Enable queues only when CI can handle concurrency and merge result commits.

### 15.5. Version Docs and Support Lifecycle

Documentation for older versions remains accessible even after EoS. Before enforcing policy:

1. Check instance version/build number.
2. Check Atlassian end-of-support policy.
3. Verify license and plugin compatibility.
4. Confirm feature boundaries.
5. Test on staging/sandbox.
6. Plan upgrades if required features are absent on current version.

## 16. Designing Baselines by Criticality Tier

### 16.1. Critical Tier

Examples: payments, identity, production infrastructure, customer data.

| Control | Suggested baseline |
| --- | --- |
| `main` direct push | Prevent changes without a pull request |
| `main` history rewrite | Prevent rewriting history |
| `main` deletion | Prevent deletion |
| Release branches | Protect deletion/history rewrite |
| Branch creation | Restrict release/hotfix branch creation on 9.4+ |
| Approvals | At least 2 reviewers per policy |
| Default reviewers | Code owner + service/platform owner |
| Changes requested | Require zero `Changes requested` statuses |
| Tasks | Zero incomplete tasks |
| Required builds | Unit, integration, security, policy checks |
| Code Insights | Mandatory report keys and passing status |
| Merge queue | Consider for `main` with high PR throughput |
| Exceptions | Expiry, owner, approval, and audit required |

### 16.2. Standard Tier

Examples: internal services, apps without critical data.

| Control | Suggested baseline |
| --- | --- |
| `main` direct push | Prevent changes without a pull request |
| History rewrite | Blocked on `main` |
| Deletion | Blocked on `main` |
| Approvals | 1 or risk-based |
| Builds | Minimum successful builds or Required builds per CI |
| Tasks | No incomplete tasks |
| Reviewer | At least one appropriate reviewer |
| Exceptions | Approved by team owner |

### 16.3. Sandbox/Lab

- Allow flexible branching for experimentation.
- Never put production secrets into sandboxes.
- Never release production artifacts from sandboxes.
- Assign an owner and cleanup deadline for repos.
- Never give sandbox groups write access to critical projects.

## 17. End-to-End Configuration Procedure

### 17.1. Phase 1 — Inventory

List Bitbucket Data Center version/build, projects and repositories, each repo's default branch, project/repository permissions, project/repository branch permissions, branch patterns and branching models, exemptions, project/repository merge checks, inherited/override states, default reviewers, CI build keys and integrations, Code Insights report keys, required builds, and merge queue settings if supported.

### 17.2. Phase 2 — Desired State

Example desired state for project CORE:

~~~yaml
# Example policy for documentation/audit only.
# Not a Bitbucket Data Center configuration file.
project: CORE
version_baseline: "2026-12"

branches:
  main:
    - prevent_changes_without_pull_request
    - prevent_rewriting_history
    - prevent_deletion
  release:
    pattern: "release/**"
    restrictions:
      - prevent_rewriting_history
      - prevent_deletion

merge_checks:
  all_reviewers_approve: false
  minimum_approvals: 2
  minimum_successful_builds: 0
  no_changes_requested: true
  no_incomplete_tasks: true
  required_builds:
    - CORE-UNIT
    - CORE-INTEGRATION
    - CORE-SECURITY

exceptions:
  approval_required: true
  owner_required: true
  expiry_days: 30
~~~

This file is an **internal policy specification**, not a YAML file Bitbucket auto-loads. To enforce it, admins must configure it via UI/API and verify behavior.

### 17.3. Phase 3 — Sandbox Testing

1. Create a test project/repo.
2. Create groups with varying permissions.
3. Test branch name, branch pattern, and branch type matchers.
4. Test direct push to a protected branch.
5. Test force push and deletion on sandbox branches.
6. Test creating new branches with/without Prevent branch creation.
7. Create PR lacking enough approvals.
8. Create PR with Changes requested.
9. Create PR with incomplete tasks.
10. Create PR missing build status.
11. Test Required builds with matching/mismatched build keys.
12. Test Code Insights reports and annotations on diff.
13. If using merge queues, test merge result commit and fail path.

### 17.4. Phase 4 — Controlled Rollout

- Pick a low-risk canary project.
- Notify team owners and release managers.
- Roll out one group of restrictions/checks at a time.
- Monitor Git push failures, blocked PRs, and CI integrations.
- Refine policies or docs upon false positives.
- Expand to other projects after validation.
- For Critical tier, require Security/Platform sign-off.

### 17.5. Phase 5 — Periodic Auditing

| Cadence | Tasks |
| --- | --- |
| Weekly | Review blocked PRs, merge exceptions, and build statuses |
| Monthly | Audit branch permissions, exemptions, and stale branches |
| Quarterly | Audit project/repo merge check inheritance and required builds |
| Pre-upgrade | Compare features/versions, plugins, branch settings, and APIs |
| Post-incident | Audit bypasses, force pushes, branch deletions, and audit logs |

## 18. REST API for Inventory and Verification

### 18.1. When to Use the REST API?

Across many projects/repositories, manual UI checks miss drift. Bitbucket Data Center 11.0 REST API supports reading branch restrictions, required builds, build statuses, and Code Insights.

Use APIs to inventory project restrictions, repository restrictions, required builds, commit build statuses, Code Insights reports/annotations, and PR mergeability.

**Start with GET/read-only calls.** Do not run POST/PUT/DELETE automation on restrictions during practice labs.

### 18.2. Reading Project Branch Restrictions

Sample endpoint:

~~~http
GET https://bitbucket.example.internal/rest/branch-permissions/latest/projects/CORE/restrictions
Accept: application/json
~~~

API docs require **PROJECT_ADMIN or higher global permission** to query project restrictions.

### 18.3. Reading Repository Branch Restrictions

~~~http
GET https://bitbucket.example.internal/rest/branch-permissions/latest/projects/CORE/repos/orders-api/restrictions
Accept: application/json
~~~

API docs require **REPO_ADMIN or higher** for repository restriction resources.

### 18.4. Reading Required Builds

~~~http
GET https://bitbucket.example.internal/rest/required-builds/latest/projects/CORE/repos/orders-api/conditions
Accept: application/json
~~~

11.0 docs state this endpoint returns required-build conditions; required permission is `REPO_READ`. Results paginate via `start` and `limit`.

### 18.5. Reading Commit Build Statuses

~~~http
GET https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api/commits/<commitId>/builds
Accept: application/json
~~~

Check build key, state (`SUCCESSFUL`, `FAILED`, `INPROGRESS`, `CANCELLED`, or `UNKNOWN`), CI result URL, and build `parent` key if using required builds.

Build status must tie to the exact commit/ref. If CI passed on an older commit while the PR gained a new commit, the required check can still fail.

### 18.6. Checking PR Mergeability

~~~http
GET https://bitbucket.example.internal/rest/api/latest/projects/CORE/repos/orders-api/pull-requests/123/merge
Accept: application/json
~~~

The mergeability endpoint reports whether a PR is blocked by conflicts or merge check vetoes. Docs require `REPO_READ` on the target repository.

Do not replace UI testing with this endpoint; treat it as supplemental audit evidence.

### 18.7. Authentication and API Version Notes

- Use HTTPS.
- Use an account/service identity with exact required permissions.
- Never hardcode access tokens in scripts/repos/logs.
- Check endpoints against the exact instance version, not solely latest docs.
- Handle 401, 403, 404, and rate limiting.
- Iterate through all pagination pages.
- Never run POST/PUT/DELETE when only inventorying.
- Never assume identical scopes/permissions across all major versions.

## 19. RACI and Operational Responsibilities

Legend: **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed.

| Task | System admin | Project admin | Repository admin | Security | CI/Platform |
| --- | --- | --- | --- | --- | --- |
| Publish baseline branch policy | A | R | C | A/C | C |
| Create project branch permissions | I | A/R | C | C | C |
| Create repo-specific branch restrictions | I | C | A/R | C | C |
| Configure project merge checks | I | A/R | C | C | C |
| Configure repo overrides | I | C | A/R | C | C |
| Install Marketplace/custom merge checks | A/R | C | I | C | C |
| Publish build statuses | I | I | C | C | A/R |
| Configure required builds | I | C | A/R | C | R |
| Configure merge queues | C | A/R | R | C | R |
| Approve exceptions | I | A | R | A/C | C |
| Audit restrictions/checks | C | A/R | R | C | R |
| Roll back policy incidents | A/C | R | R | C | R |

Organizations must designate clear final approvers per policy type. RACI is a governance model; it does not create technical permissions in Bitbucket.

## 20. Common Error Scenarios

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Developer push to `main` rejected | `Prevent changes without a PR` active | Open a PR per workflow |
| Developer cannot create release branch | `Prevent branch creation` or project/repo permissions | Check version, matcher, and exemptions |
| Repo admin cannot delete project restriction | Branch permission set at project level | Ask Project Admin to review |
| Repo-specific rule does not override project rule | Repository rules are additive restrictions | Inspect combined project + repo rules |
| Force push rejected | `Prevent rewriting history` | Use PRs and proper repair process |
| Tag deletion rejected | `Prevent deletion` matcher covers tags | Check whether pattern matches `refs/tags` |
| PR blocked despite 2 approvals | Default reviewer missing approval or another check failed | Inspect every merge check |
| PR blocked by `Changes requested` | Reviewer set `Changes requested` status | Address review feedback and update status |
| PR blocked by tasks | Incomplete tasks remain | Actually resolve tasks |
| Green CI yet required build fails | Wrong build key, commit, or `parent` key | Inspect build integration/status |
| Minimum builds passes yet security job fails | Check only counts passing builds | Use Required builds for specific jobs |
| Code Insights check fails to block annotation | Annotation lies outside diff | Check annotation line location on PR diff |
| Project admin edits check yet repo stays unchanged | Repo has an override | Switch back to Inherit or resolve exception |
| After picking `Don't allow`, repo settings change | Repo override wiped and inherited | Restore via approval if needed; check changelog |
| 8.9 instance lacks `Don't allow` | Feature added in 8.10 | Check version/upgrade path |
| `Prevent branch creation` missing | Instance older than 9.4 | Verify version; plan upgrade if needed |
| Merge queue fails to merge passing PR | Merge result commit build failed or queue conflict/timeout | Inspect build on merge result commit |
| Unintended merge queue bypass | Bypass allowed for repo admins | Evaluate `mergequeue.bypass` and policy |
| API returns 403 | User lacks `PROJECT_ADMIN`/`REPO_ADMIN` or scope | Grant proper role or report Unknown |
| API inventory misses rules | Pagination skipped or wrong endpoint | Read all pages and verify resource path |
| Branch pattern unintentionally protects tags | Pattern matches branch and tag refs | Narrow pattern and test in sandbox |
| Pipeline fails to publish build status | CI integration/plugin/token issue | Check integration and commit association |

## 21. Lab A — Designing Project Branch Permissions

**Perform on paper or authorized sandboxes only.**

### Context

~~~text
Project: CORE
Repositories:
  orders-api
  payments-api
  customer-profile

Groups:
  core-dev
  core-reviewers
  release-managers
  platform-admins

Branches:
  main
  feature/*
  release/*
  hotfix/*
~~~

### Tasks

1. Identify which branches allow direct developer pushes.
2. Select branch permissions for `main`.
3. Select restrictions for release branches.
4. Is `Prevent branch creation` needed? Which versions support it?
5. Select exemptions for release managers if workflow requires them.
6. Explain why a repo-level rule does not erase a project-level rule.
7. Write a test matrix for push, force push, delete, and branch creation.
8. Identify who approves exceptions.
9. Propose an exemption review schedule.
10. Draft a runbook when a developer's push is accidentally blocked.

### Hints

| Branch | Suggested restriction |
| --- | --- |
| `main` | Prevent changes without a pull request; Prevent rewriting history; Prevent deletion |
| `release/**` | Prevent rewriting history; Prevent deletion; Prevent branch creation per policy/version |
| `hotfix/**` | Restrict creation; limit who can push/merge |
| `feature/**` | Allow Write developers to push per project/repo policy |

**Completion criteria:** Distinguish repository write permissions from branch restrictions; never use `Prevent all changes` when the goal is requiring PRs.

## 22. Lab B — Designing Version-Aware Merge Checks

### Context

An organization is upgrading Bitbucket Data Center:

~~~text
Current: Bitbucket Data Center 8.9
Target: Bitbucket Data Center 11.0

Project: PAYMENTS
Repositories:
  payments-api
  settlement-worker
  ledger-service

Current:
  project minimum approvals = 1
  payments-api override = 0
  settlement-worker override = 1
  ledger-service inherited = 1
  CI builds = unit, integration, security
~~~

### Tasks

1. Explain merge-check customization differences between 8.9 and 11.0.
2. List items to inventory before selecting `Don't allow`.
3. Identify which repositories currently override.
4. Design a 2-approval project baseline.
5. Select Required builds for unit/integration/security.
6. Explain the difference between Minimum successful builds and Required builds.
7. Note the impact of renaming `Needs work` to `Changes requested`.
8. Design a canary plan before locking repository overrides.
9. Propose governance if a repo still needs an exception after locking.
10. List post-upgrade evidence.

### Sample Table

| Repository | Before | After target | Action |
| --- | --- | --- | --- |
| `payments-api` | Override 0 | Inherit 2 | Review exception before locking |
| `settlement-worker` | Override 1 | Inherit 2 | Verify owner |
| `ledger-service` | Inherited 1 | Inherit 2 | Expected to auto-update |

**Completion criteria:** Never enable `Don't allow` before inventorying overrides; understand older repo settings can be wiped.

## 23. Lab C — Required Builds and Merge Queues

### Context

~~~text
Bitbucket Data Center: 10.2+
Project: PLATFORM
Target branch: main
PR volume: 40 PRs/day

Builds:
  PLATFORM-UNIT
  PLATFORM-INTEGRATION
  PLATFORM-SECURITY
~~~

### Tasks

1. Design branch permissions so `main` accepts changes only via PRs.
2. Design approvals and no incomplete tasks.
3. Configure Required builds for all three build keys.
4. Design a merge queue for `main`.
5. Choose execution type `Pull request and merge queue`.
6. Explain the merge result commit.
7. Propose appropriate concurrency/timeout values.
8. Verify behavior when a build fails.
9. Define who can bypass and how it is audited.
10. Write a runbook for queue stalls.

### Hints

- Branch permissions: Prevent changes without a pull request, Prevent rewriting history, and Prevent deletion on `main`.
- Merge checks: minimum approvals, no Changes requested, no incomplete tasks.
- Required builds: each required build key.
- Merge queue: validates the merge result commit before updating `main`.
- Bypass: emergency process only with approval and auditing.

**Completion criteria:** Never confuse source commit build statuses with merge result commit build statuses.

## 24. Self-Check Questions

1. What operations do branch permissions control?
2. What operations do merge checks control?
3. Why are both branch permissions and merge checks needed?
4. Are branch permissions checked before or after project/repository permissions?
5. What scope do project branch permissions cover?
6. Do repository branch permissions replace project rules?
7. What ways exist to choose a branch matcher?
8. How do `*` and `**` differ?
9. Can branch permission patterns match tag refs?
10. What does Prevent changes without a pull request do?
11. What operations does Prevent rewriting history block?
12. Which refs does Prevent deletion protect?
13. Which restriction was introduced in Bitbucket 9.4 to block branch creation?
14. Why must you not assume branch permissions prior to 9.4 block branch creation?
15. What are the default merge checks?
16. How does All reviewers approve differ from minimum approvals?
17. Why might both default reviewers and minimum approvals be needed together?
18. When does No Changes requested block a PR?
19. What does No incomplete tasks verify?
20. How does Minimum successful builds differ from Required builds?
21. What must CI publish for Required builds?
22. Which reports and annotations can Code Insights merge checks evaluate?
23. Why might an annotation outside the diff not block a merge?
24. Can repositories override project merge checks?
25. From which version can project admins select Don't allow repository-level merge check customization?
26. When Don't allow is selected, what happens to old repository overrides?
27. Which version renamed Needs work to Changes requested?
28. In which version were merge queues introduced?
29. What is a merge result commit?
30. Which commits does Required builds execution type Pull request and merge queue check?
31. Who has authority to configure project-level branch permissions?
32. Who has authority to configure repository-level branch permissions?
33. Which REST endpoint reads project branch restrictions?
34. Which REST endpoint reads required builds conditions?
35. If the API returns 403, can you conclude no branch rules exist?
36. Why test in a sandbox before locking merge checks?
37. When should an exemption be created for an access key?
38. How should emergency bypasses be handled?
39. Why does version documentation existing not mean the version is still supported?
40. What evidence must be retained after policy changes?

### Key Answer Hints

- **Q1:** Push, delete, history rewrite, and branch creation depending on restriction and matcher.
- **Q2:** PR merge conditions.
- **Q3:** One blocks direct ref updates; the other enforces PR quality.
- **Q4:** After project/repository permissions.
- **Q6:** No; repository rules supplement project rules.
- **Q8:** `*` does not cross path separators; `**` matches multiple path segments.
- **Q9:** Yes.
- **Q13:** Prevent branch creation.
- **Q14:** The feature was added in 9.4.
- **Q16:** All reviewers requires every reviewer to approve; minimum approvals requires only a minimum count.
- **Q20:** One counts passing builds; Required builds enforces specific build keys.
- **Q25:** 8.10.
- **Q26:** They can be deleted and the repository inherits the project setting.
- **Q27:** 8.10.
- **Q28:** 10.2.
- **Q29:** Temporary commit representing the PR combined with the latest target branch state.
- **Q30:** Latest PR commit and merge result commit.
- **Q31:** Project Admin.
- **Q32:** Repository Admin.
- **Q35:** No; you may lack permissions or use the wrong endpoint.
- **Q39:** Always check the end-of-support policy.
- **Q40:** Version/build, desired/actual state, approvals, exemptions, test PRs, build statuses, and change tickets.

## 25. Pre-Production Policy Deployment Checklist

- [ ] Verified exact Bitbucket Data Center version/build.
- [ ] Distinguished global/project/repository permissions.
- [ ] Inventoried project branch permissions and repository branch permissions.
- [ ] Checked branch matchers by name, pattern, or branching model.
- [ ] Checked whether patterns unintentionally match tags.
- [ ] Protected `main` from direct pushes if workflow mandates PRs.
- [ ] Protected `main` from history rewrites and deletion.
- [ ] Evaluated Prevent branch creation per version.
- [ ] Exemptions have owners, justifications, scopes, and review dates.
- [ ] Distinguished branch permissions from merge checks.
- [ ] Selected default merge checks matching risk level.
- [ ] Configured minimum approvals/all reviewers/default reviewers per need.
- [ ] Enabled no Changes requested and no incomplete tasks where required by policy.
- [ ] Distinguished Minimum successful builds from Required builds.
- [ ] CI publishes build statuses on exact commits/refs.
- [ ] Required build keys match CI integration.
- [ ] Code Insights report keys/statuses/annotations verified.
- [ ] Marketplace/custom merge checks are version-compatible.
- [ ] Inventoried project/repository merge-check inheritance.
- [ ] Reviewed repo overrides before enabling Don't allow.
- [ ] Accounted for Needs work/Changes requested rename since 8.10.
- [ ] If using merge queues (10.2+), tested merge result commits.
- [ ] Bypass controlled and audited.
- [ ] REST API audits use proper permissions, pagination, and endpoints.
- [ ] Sandbox/canary, approval, change window, and rollback ready.
- [ ] Review schedule set for branch rules, exemptions, and merge checks.

## Official Atlassian References

- [Bitbucket Data Center 10.5 — Using branch permissions](https://confluence.atlassian.com/bitbucketserver105/using-branch-permissions-1904480508.html): branch permissions, project/repository scope, restriction types, and exemptions.
- [Bitbucket Data Center — Branch permission patterns](https://confluence.atlassian.com/bitbucketserver076/branch-permission-patterns-1026534831.html): `?`, `*`, and `**` syntax, refs, and tag matching.
- [Bitbucket Data Center 9.4 — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-9-4-release-notes-1455890554.html): introduces Prevent branch creation.
- [Bitbucket Data Center 11.0 — Checks for merging pull requests](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html): default merge checks, project inheritance, repository overrides, Code Insights, and Required builds.
- [Bitbucket Data Center 8.10 — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-and-server-8-10-release-notes-1188781991.html): stricter settings, renaming Needs work to Changes requested.
- [Bitbucket Data Center 10.2 — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-10-2-release-notes-1738146526.html): merge queues and LTS features.
- [Bitbucket Data Center 10.4 — Manage pull requests with merge queues](https://confluence.atlassian.com/bitbucketserver104/manage-pull-requests-with-merge-queues-1822591199.html): merge result commit, project/repository queue settings, required-build execution types.
- [Bitbucket Data Center — Enhancements to your code review workflow](https://confluence.atlassian.com/bitbucketserver/enhancements-to-your-code-review-workflow-1014275076.html): PR feature history by version.
- [Atlassian Developer — Repository Hooks and Merge Checks Guide](https://developer.atlassian.com/server/bitbucket/how-tos/hooks-merge-checks-guide/): custom merge check plugins.
- [Bitbucket Data Center REST API 11.0 — Project](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-project/): project branch restrictions and project permissions.
- [Bitbucket Data Center REST API 11.0 — Repository](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/): repository branch restrictions and repository settings.
- [Bitbucket Data Center REST API 11.0 — Builds and Deployments](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-builds-and-deployments/): build status, Code Insights, and Required builds endpoints.
- [Bitbucket Data Center REST API 11.0 — Pull Requests](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-pull-requests/): checking PR mergeability and merge operations.
- [Bitbucket Data Center — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html): current releases and release history.

> **Remember:** Branch permissions decide who may update branches/refs; merge checks decide whether a PR qualifies for merge. Project rules provide a baseline across repositories, while repository rules add specific restrictions. When reading versioned docs, watch three milestones: **8.10** for stricter configuration controls and the `Changes requested` rename, **9.4** for `Prevent branch creation`, and **10.2** for merge queues. Always inventory before locking overrides, test with PR/Git operations in a sandbox, and save evidence before production rollout.