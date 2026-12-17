# Distinguishing Branch Permissions, Branch Restrictions, and Merge Checks in Bitbucket Cloud

> **Chapter:** Merge Policies  
> **Module:** `COLLABORATION_BITBUCKET` — organizing collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** Bitbucket **Cloud**, primarily protecting `main`, `develop`, and `release/*` branches when teams collaborate via pull requests (PRs). The workspace, account, and repository names below are hypothetical examples.

A team set a rule that "PRs into `main` must have two approvals and a green build," yet a developer was still able to push directly to `main`. On another team, a PR had enough reviewers and CI passed, but the operator could not see the **Merge** button. Both situations show the need to distinguish **who has permission to write/merge** from **whether a PR meets the conditions to be merged**.

In Bitbucket Cloud, three terms commonly appear together:

1. **Branch permissions:** the set of rules restricting **who can write/push** and **who can merge via PR** into a branch or group of branches.
2. **Branch restrictions:** the **configuration area and rule object** encompassing branch permissions along with merge settings/merge checks. In Bitbucket Cloud, branch permissions are not a permission system completely separate from branch restrictions.
3. **Merge checks:** the conditions on **approvals, reviewers, tasks, builds, and branch status** evaluated during the PR merge process.

To understand this accurately, you also need to examine **repository/project permissions** that grant baseline access and **branch restrictions** that limit operations on sensitive branches. This lesson focuses on the boundaries between these mechanisms rather than merely clicking through buttons.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the relationship between **repository permission**, **branch permission**, **branch restriction**, **merge check**, **branching model**, and **merge strategy**.
2. Distinguish **direct write/push** permission from **merge via pull request** permission on a protected branch.
3. Configure a branch restriction for an exact branch name or branch pattern, at the repository or project level according to administrative permissions.
4. Set merge checks for approvals, tasks, build status, number of commits behind, and requiring re-review when the source changes.
5. Distinguish merge check **warnings** from **mandatory merge blocking** in Bitbucket Cloud Premium.
6. Explain why a **direct push can bypass PR merge checks** without appropriate branch permissions.
7. Investigate effective permissions when there are overlapping rules at the project level, repository level, or across multiple branch patterns.
8. Design and test policies for `main`, `develop`, and `release/*` without accidentally locking down the release workflow.

**Lab prerequisites:** An account with view access to a Bitbucket Cloud repository. Modifying branch restrictions/merge checks requires appropriate administrative permissions and, for certain options, the **Premium** plan. Use a **sandbox** repository; do not modify production branch protection rules for exercises.

## 2. The Big Picture: Four Layers of Control

```text
           Workspace / Project / Repository
                 users, groups, tokens
                           │
                           ▼
       [1] Baseline permissions: Read / Write / Admin, etc.
                           │
             ┌─────────────┴──────────────┐
             ▼                            ▼
      Direct Git push                Merge via PR
             │                            │
             ▼                            ▼
   [2] Branch permission            [2] Branch permission
       WRITE access                     MERGE via PR
             │                            │
             ▼                            ▼
     Allowed to push to branch?     Is that user allowed to merge?
             │                            │
             │                            ▼
             │                      [3] Merge checks
             │                    approval/task/build...
             │                            │
             ▼                            ▼
        Ref updated              [4] Merge strategy selected
                                       │
                                       ▼
                               Destination branch updated
```

This diagram is a conceptual model for learning; the actual process also considers account permissions, tokens, branch existence, Git compatibility, PR state, project rules, and the Bitbucket plan.

**Three non-interchangeable questions:**

- "Does this account have **Write** permission on the repository?" → *baseline repository/project permissions*.
- "Can this account **push directly** or **click Merge** into `main`?" → *branch permissions* applied to `main`.
- "Does this PR have **enough approvals, zero unresolved tasks, and a passing build**?" → *merge checks*.

A commit accepted by Git does not automatically prove the PR was reviewed. A PR with all green checks does not automatically grant merge permission to the person viewing it.

### 2.1. Quick Comparison Table

| Term | Primary Question | Scope of Application | Example |
| --- | --- | --- | --- |
| **Repository/project permissions** | Who has baseline access to the resource? | Repository or project, by user/group | `developers` has `Write` on the repo |
| **Branch permissions** | Who is allowed to write or merge into **this branch**? | Specific branch, branch type, or pattern | Only `release-managers` can merge into `main` |
| **Branch restrictions** | Which rule set protects the branch and sets merge conditions? | Configured at repository/project for a branch/pattern | `main` rule includes write restriction and merge checks |
| **Merge checks** | Does the PR satisfy the conditions to merge? | PRs matching the **destination branch** of the rule | Minimum 2 approvals and 1 successful build |
| **Merge strategy** | How will Git history be combined upon merge? | Option selected when merging a PR | Merge commit, squash, or fast-forward |
| **Branching model** | How are branches categorized/named? | Project/repository | Feature, release, hotfix, development |

**Terminology note:** Atlassian documentation titles its guide **Use branch permissions**, while the admin UI typically places this under **Repository settings → Branch restrictions**. Inside an **Add a branch restriction** modal, you can configure both **Branch permissions** and **Merge checks/Merge settings**. Therefore, you should not instruct learners to look for three completely separate admin pages named verbatim after those three terms.

## 3. Baseline Repository/Project Permissions: Necessary but Not Sufficient

Before evaluating branch-specific rules, an account must have appropriate permissions on the repository.

| Common Repository Permission | Typical Capability | Key Limitation |
| --- | --- | --- |
| **Read** | Clone/fetch code of a private repo when permitted; view PRs | Does not grant push or merge capability |
| **Write** | Push code, create/update branches, and participate in change workflows per permissions | Can be blocked by **branch restrictions** on protected branches |
| **Admin** | Manage many repository settings, including permission configurations | Still needs to understand active rules and audit activity |

Project permissions can grant access across repositories belonging to the project; direct repository permissions or permissions via **user groups** are other grant paths that must be examined simultaneously. Having `Write` permission on a repository **does not equal** having `Write` permission on a protected `main` branch.

### 3.1. An Easily Confused Example

Suppose:

```text
Workspace: commerce-team
Project: PAYMENTS
Repository: payment-api

Group developers:       Repository Write
Group release-managers: Repository Write
User Mai:               member of developers
User Linh:              member of release-managers
```

When the repository has no branch restrictions yet, Mai may be able to push to `main` via her Write permission. When an admin restricts **write access** on `main` to only specific individuals/groups, repository Write permission **does not override** that branch restriction.

Conversely, someone with only Read access to the repository **cannot gain effective push permission** merely by having their name listed in a branch restriction configuration. Permission layers must be evaluated together; do not treat a branch permission as a mechanism that grants new baseline Write access.

### 3.2. Automation Credentials Must Also Be Evaluated

A Pipeline or Jenkins job may use a **repository access token**, a project/workspace-scoped token, or an SSH key. Effective permissions depend on the credential type, scopes, and branch restrictions. Do not use a broadly privileged token and assume rules intended for human groups will protect every automated path.

In the release workflow, document separately:

- **Humans:** who can review/merge, and who has direct write access.
- **Automation:** which credentials are allowed to push tags or commits to target branches.
- **Governance:** who can modify rules, who approves rule changes, and who receives alerts.

Never store private tokens or SSH private keys in `bitbucket-pipelines.yml` or test documentation.

## 4. Branch Permissions: Write Access Differs from Merge via Pull Requests

In the **Branch restrictions** interface, the **Branch permissions** section controls two main axes:

1. **Write access:** who is allowed to **write directly** to the branch via Git or other operations classified as a write.
2. **Merge access via pull requests:** who is allowed to **perform a PR merge** whose destination is that branch.

Atlassian explicitly notes that configuring someone with **Write** access to a branch may simultaneously grant them permission to merge via PR. Therefore, you should not design a policy assuming you can allow an account to push directly while strictly denying them merge rights under every configuration. Always verify effective access when assigning roles.

### 4.1. Two-Group Example

| Scenario on `main` | Expected Outcome | Setting to Configure |
| --- | --- | --- |
| Mai (developer) pushes directly to `main` | **Denied** | Branch permission **Write access** |
| Mai pushes to `feature/payment-timeout` | **Allowed** per repo permissions and feature branch rules | Baseline permissions + rules matching `feature/*` |
| Mai opens a PR `feature/...` → `main` | **Allowed to create/review** when permitted | PR + appropriate read/write permissions |
| Linh (release manager) clicks Merge on PR into `main` | **Allowed if checks pass** | Branch permission **Merge via PR** + merge checks |
| Mai clicks Merge on PR into `main` | **Denied** if not in the merge-allowed group | Branch permission **Merge via PR** |
| Linh merges a PR without green CI | **Blocked if rule is enforced** | Enforced merge checks |

**Key takeaway:** `Write` and `Merge via PR` are not alternative labels for repository `Read` and `Write`. They control **operations on a specific branch** after baseline access has been established.

### 4.2. Restricting Direct Write Does Not Mean Blocking PR Creation

Blocking developers from pushing directly to `main` **does not prevent them** from creating feature branches or opening valid PRs into `main`. This is a standard collaboration model:

```text
feature/payment-timeout       main
      Developer                  ↑
          │                      │
          ├── push feature       │
          └── open PR ──► Review ──► CI ──► Release manager merges
```

Responsibilities are separated: developers contribute code on feature branches, reviewers evaluate changes, and release managers or maintainers with merge rights integrate into the protected branch once conditions are met.

## 5. Branch Restrictions: Where Branch Protection Rules Are Defined

A **Branch restriction** in Bitbucket Cloud is a configuration attached to a **branch name, branch type, or branch name pattern**. A single rule can include:

- Users/groups allowed to **write** to the branch.
- Users/groups allowed to **merge via PR** into the branch.
- Selected **merge checks** for PRs targeting that branch.
- Operational restrictions such as deleting the branch or rewriting history, depending on capabilities and UI fields.

### 5.1. Configuring at the Repository Level (Sandbox Practice)

For a user with **Repository Admin** permission:

1. Open Bitbucket Cloud → workspace → target repository.
2. Select **More actions (…) → Settings**.
3. Under **Workflow**, select **Branch restrictions**.
4. Select **Add a branch restriction**.
5. In **Branch or pattern / By name or pattern**, enter `main`.
6. Under **Branch permissions**, configure the appropriate **Write access** and **Merge access via pull requests** groups.
7. Open the **Merge checks** section or **Merge settings** tab, and set the requirements your team needs.
8. Select **Save**, then re-read the saved rule.

Tab names or button labels may vary across UI updates, but the foundation remains **Repository settings → Branch restrictions**. Do not use `Main branch` or `Default branch` in repository settings as a substitute: changing the default branch **does not** automatically apply protection rules.

### 5.2. Specific Branch, Branch Pattern, and Branch Type

| Selection Method | Example | When Useful |
| --- | --- | --- |
| **Exact name** | `main` | Protecting the primary branch |
| **Name pattern** | `release/*` | Applying rules to release branches following a naming convention |
| **Broad pattern** | `*` | Applies to many branches; requires careful attention to conflicts |
| **Branch type** | Release / Feature / Hotfix | When the repository/project has a **branching model** configured |

For patterns, verify how Bitbucket matches actual branch names and related **namespaces**. For example, `release/*` is intended to cover branches in the release family, which does not mean all team branch names actually adhere to that pattern. Do not assume Git glob syntax behaves identically to Bitbucket branch pattern syntax.

**Commonly missed example:** a team protects `release/*`, but someone names a release branch `releases/2.1`. The rule may not apply as expected. Before putting rules into production, list branch names that must match and must not match, then verify with test accounts.

### 5.3. Do Not Inspect Only the `main` Rule

A repository can simultaneously have:

```text
Rule 1: main       → only release-managers can merge
Rule 2: release/*  → only release-managers can merge
Rule 3: *          → restricts write per general policy
```

Because `*` can also match `main`, administrators must inspect **all restrictions matching the branch**, not just the rule sharing the branch's exact name. Overlapping rules should not be treated like a CSS-style "last rule overrides earlier rules" list.

## 6. Overlapping Rules at the Repository and Project Levels

Atlassian explains that branch restrictions can overlap, and how they apply depends on the **restriction type, specificity, and user/group permissions**. In particular, when rules exist at both the **project** and **repository** levels, restrictions are often evaluated toward the **more restrictive** side, rather than simply "repository always overrides project."

### 6.1. Where Do Project-Level Rules Apply?

To configure shared rules across repositories within the same project:

1. Navigate to the target **Project**.
2. Open **More actions (…) → Settings**.
3. Select **Branch restrictions** or the corresponding area under **Workflow**.
4. Add rules for `main`, `develop`, or a name pattern.
5. Verify the affected repositories and editability under your current plan and permissions.

**Benefit:** New or existing repositories in the project can be governed more consistently—for example, requiring all PRs into `main` to meet a minimum check baseline.

**Limitation:** One repository may need a different workflow; a repository admin cannot always relax requirements already set at the project level.

### 6.2. Example Where a Project Restriction Cannot Be Relaxed by a Repo

Suppose project `PAYMENTS` has a merge check:

```text
Project rule: PRs into main require at least 1 successful build.
```

Repository `payment-worker` does not use Pipelines, so the repo admin unchecks the build merge check in **Repository settings**. According to Atlassian's official explanation, this action **does not disable** the project condition: the more restrictive build requirement at the project level is still evaluated.

The proper administrative fix is to **review the policy design at the project level**—for example, keeping the shared rule flexible enough and adding stricter rules on repos with CI, or moving the exception repo to an appropriate governance structure if policy permits. Do not bypass it via direct push or by granting Admin rights to circumvent the checklist.

### 6.3. When Exact-Name and Pattern Rules Both Match

For example, `main` matches both the `main` rule and `*`. Effective restriction levels are not necessarily the intersection of two user lists derived by manual guesswork; Atlassian's **Use branch permissions** documentation also describes cases where users/groups permitted in two different rules are handled differently from a blanket "strictest wins" rule.

**Reliable practice:** keep configurations simple, build a clear table of allowed users/groups, verify **actual behavior** with the exact role and operation type; if overlapping rules are complex, consult the **Branch permissions overlap** documentation and adjust before applying to production. Do not assert a single precedence formula for every type of restriction.

## 7. Merge Checks: Conditions for Merging a PR

Merge checks evaluate the **quality and workflow status** of a PR before updating the **destination branch**. They do not determine whether a developer has Read/Write access to the repository, nor do they **replace a branch permission restricting direct pushes**.

### 7.1. Common Conditions

| Merge Check | What Does It Check? | When to Use |
| --- | --- | --- |
| **Minimum number of approvals** | The PR has the configured number of approvals | Requiring code review |
| **Minimum approvals from default reviewers** | Sufficient approvals from designated default reviewers | Requiring module owners to participate |
| **No changes are requested** | No active Changes requested status from a reviewer | Preventing merge while feedback remains unaddressed |
| **No unresolved PR tasks** | Tasks in the PR have been resolved | Ensuring review action items are tracked |
| **Minimum successful builds on last commit** | The latest commit has enough successful builds and no failed/in-progress builds per the condition | Linking CI to the code version actually being merged |
| **Maximum commits behind destination** | Source is not too far behind the destination branch | Reducing risk of integrating stale code |
| **Reset requested changes on source update** | Re-evaluates Changes requested status when source changes | Enabling the next review round |
| **Reset approvals on source update** | Requires reviewers to re-approve when source changes | Protecting against adding code after approval |
| **Keep approvals when diff unchanged** | Preserves approvals if source updates do not change the diff | Avoiding redundant re-reviews when valid |
| **Automatic merge when builds pass** | Allows queuing a merge when only waiting on builds and other conditions pass | Multi-step CI flows |

Some features, such as **reset approvals** or **enforcing merge checks**, depend on the **Premium** plan. Exact labels may vary by UI/license. Do not mark a feature as "enabled" if the actual Settings page does not support it.

### 7.2. Approval by the PR Author

Atlassian documentation notes that a PR author may have the ability to **approve** their own PR, but that approval **does not count** toward the minimum approvals required by a merge check. Thus, "author self-approves + one other reviewer" does not satisfy a rule requiring two approvals.

Similarly, assigning **two default reviewers** does not mean both have approved. Check the actual approval count and add the dedicated default reviewers check if the team requires their participation.

### 7.3. Merge Checks May Be Advisory Only

This is a very common point of confusion:

- On **non-Premium** plans, many merge checks in the UI act primarily as **recommendations/warnings**. Users with merge permission can still perform the merge even with unmet checklist items.
- With **Bitbucket Cloud Premium**, admins can select **Prevent a merge with unresolved merge checks** to **enforce merge blocking** when conditions are not met.
- Certain additional options such as **reset approvals after source changes** are also in the Premium tier.
- **Branch permissions** controlling write/merge access are a separate mechanism from enabling checklist **blocking** mode.

Do not present "I configured minimum 2 approvals" as technical proof that a PR **cannot be merged with 1 approval** unless you have verified the plan's enforcement mode and actual configuration.

### 7.4. Build Status Is Not Just a Log Line

CI merge checks typically evaluate the **status attached to the latest commit** of the PR. A successful Pipelines run on an older commit does not verify the newest commit.

For example, suppose a PR has:

```text
PR #42: feature/payment-timeout → main
Previous source HEAD: abc111 (2 builds passed)
New source HEAD:      def222 (no build status)
```

If the rule requires at least one successful build on the latest commit, a green `abc111` **does not substitute** for checking `def222`. Builds can come from Bitbucket Pipelines, another CI integration, or the commit status REST API, depending on configuration.

When using merge queues, automatic merge, or external CI, inspect the enforcement conditions and commit status sources; do not treat the status of another workflow as proof that the corresponding merge check passed.

## 8. Configuring Merge Checks for a Protected Branch

To set up on a sandbox repository:

1. Go to **Repository settings → Workflow → Branch restrictions**.
2. Select **Add a branch restriction** for `main`, or open an existing `main` rule.
3. Configure **Branch permissions** for direct write and merge access for the appropriate users/groups.
4. Under **Merge checks/Merge settings**, select:
   - **Minimum number of approvals:** e.g., 2.
   - **No unresolved pull request tasks**.
   - **Minimum number of successful builds:** e.g., 1.
   - **Maximum number of commits behind destination:** e.g., 0 if you want it completely up to date.
5. If using Premium and the team requires **enforcement**, enable **Prevent a merge with unresolved merge checks** along with appropriate approval reset options.
6. **Save**, create a test PR, and verify the checks appear on the PR.
7. Test at least one **failing** case and one **passing** case using sandbox accounts and branches.

**Do not enable a build requirement at the project level in production if any repository does not yet produce a build status.** Without a way to emit a successful status, the team can lock up its own merge flow. Identify the CI source and recovery path beforehand.

### 8.1. Example `bitbucket-pipelines.yml` to Demonstrate PR Testing

```yaml
# Node.js project example, for use in practice repositories only.
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Test PR
          script:
            - npm ci
            - npm test
```

`bitbucket-pipelines.yml` defines the **job that generates the CI signal**; it does not set branch permissions or enable merge checks on its own. An admin still has to configure the policy in **Branch restrictions**, and you must verify that the pipeline runs for the PR type in question.

For PRs sourced from a **fork**, Bitbucket Cloud does not automatically trigger pull-request Pipelines in the same way as PRs whose source branch resides in the same repository, per product trigger conditions. In such cases, an organization-approved fork testing mechanism is needed; do not expose production secrets to code from untrusted sources.

## 9. Blocking Direct Push: Why Merge Checks Alone Are Insufficient

Suppose a repo has checks requiring **2 approvals** and a **green build**, but a developer still has permission to push directly to `main`. That user can run Git:

```bash
# EXAMPLE ILLUSTRATING THE ACCESS PATH ONLY.
# DO NOT run push commands to production branches to test bypassing.
git push origin main
```

If permissions and branch restrictions allow writes, the Git server can accept the commit **without going through a PR merge operation**; in that case, PR merge checks are not evaluated for that push. Even if Bitbucket later marks a PR as merged because its contents already landed on the branch, that **does not prove** checks were enforced.

### 9.1. Coordinated Configuration to Close Bypass Paths

- Restrict direct **Write access** on `main` to the minimal scope required operationally (or disallow direct pushes for the developer group).
- Assign **Merge via pull requests** to the appropriate maintainer/release manager group.
- Enable **merge checks** governing approvals/tasks/builds, and **enforce** them on Premium when hard blocking is required.
- Audit automation tokens/bots that can push directly to `main`, as those paths also require dedicated controls.
- Monitor logs/audits and rule configuration changes; protect Admin access so no single person can relax rules unilaterally.

Do not respond to an incident merely by "raising required approvals to 3." If direct push remains open, raising merge checks does not protect that path.

### 9.2. One Rule Is Not the Entire Policy

Additional layers outside the scope of this lesson may be needed:

- Restrict branch deletion/history rewriting where the feature is provided.
- Require signed commits for push operations if aligned with plan/policy.
- Control repository/project administrators and token permissions.
- Code owners/default reviewers, dependency scanning, and release governance.
- Runner/Pipelines security and secrets management following the principle of least privilege.

**Commit signatures, CI, and approvals** address three different categories of risk; they cannot replace branch restrictions or baseline access controls.

## 10. Recommended Policy Matrix for `main`, `develop`, and `release`

Example repository `payment-api` in workspace `commerce-team`; groups include `developers`, `maintainers`, `release-managers`, and bot `release-bot`.

| Destination Branch | Who Writes Directly? | Who Merges via PR? | Recommended Merge Checks | Rationale |
| --- | --- | --- | --- | --- |
| `main` | Only controlled automation/essential exceptions; developers cannot direct push | `release-managers` and personnel genuinely needing access per policy | 2 approvals; ≥1 successful build; 0 tasks; no changes requested | Protect production code |
| `develop` | Only explicitly identified users, preferring PR over direct push | `maintainers` and designated groups | 1 approval; ≥1 build; 0 tasks | Frequent feature integration |
| `release/*` | Very restricted, per hotfix plan | `release-managers` | 2 approvals; release-appropriate build; behind check | Reduce risk of modifying release branches |
| `feature/*` | Developers allowed per repo permissions | PR merges are governed by the **destination branch** | No need to apply `main`-level checklists to all feature branches unless required | Encourage working on isolated branches |

**This is a recommended design, not a Bitbucket Cloud default policy.** In practice, verify branch limits, user groups, CI, and plan capabilities. If someone granted direct write access also receives merge access under Bitbucket's model, the policy must account for that.

### 10.1. Illustrative Scenario

```text
Account: Mai — developer, Repository Write
Account: Linh — maintainer, Repository Write and allowed to merge main
PR #42: feature/payment-timeout → main

Policy main:
  Direct write: developers disallowed
  Merge via PR: release-managers
  Checks: 2 approvals, 1 successful build, zero unresolved tasks
  Enforcement: Premium / prevent unresolved merge checks
```

| Event | Expected Result |
| --- | --- |
| Mai pushes to `feature/payment-timeout` | Succeeds if permitted and no feature rule blocks it |
| Mai pushes directly to `main` | Rejected due to write restriction |
| Mai opens a PR into `main` | Can open and participate in review per permissions |
| Mai clicks Merge on PR into `main` | Cannot merge if not in a group with merge access |
| Linh clicks Merge with only 1 approval | Blocked **if Premium enforcement is enabled** |
| Linh clicks Merge with 2 approvals and green build, but task still open | Blocked if rule requires zero unresolved tasks |
| Linh clicks Merge when all checks pass | Can merge if permissions are valid, no conflicts, and no other restrictions |

**Which component decides what?** Direct push errors belong to **branch write permission**; a missing Merge button belongs to **merge via PR access**; a red checklist belongs to **merge checks**; a Git conflict reflects code change compatibility and is not resolved by policy alone.

## 11. Identifying the Applicable Rule by Destination Branch

Merge checks are evaluated based on the PR's **destination branch**. For example:

```text
PR A: feature/add-receipt → develop
PR B: hotfix/null-tax     → release/2.1
PR C: release/2.1        → main
```

- PR A is governed by the `develop` policy.
- PR B is governed by the policy matching `release/*`.
- PR C is governed by the `main` policy.

When a user **retargets** a PR from `develop` to `release/2.1`, checks/merge permissions and conflict evaluation can change even if the source branch has no new commits. Reviewers should re-examine the diff and release workflow for the new branch.

### 11.1. Why Not Put All Merge Checks on the Source Branch?

Branch permissions can restrict writes on both source and destination; however, a rule such as "a PR must have two approvals before merging into main" attaches to **the branch receiving the code**. A feature branch may be pushed repeatedly before earning approvals because it is where developers iterate on review feedback. Forcing `main`'s policy onto every feature branch can cause unnecessary workflow friction.

### 11.2. Squash / Merge Commit / Fast-Forward Is Not a Merge Check

**Merge strategy** determines the shape of Git history after merging:

| Strategy | History Shape | What It Does Not Do |
| --- | --- | --- |
| **Merge commit** | Keeps source commits and creates a merge commit (per scenario) | Does not grant permission or substitute for approvals |
| **Squash** | Combines changes into a single commit on destination | Does not guarantee a fresh build or resolved tasks |
| **Fast-forward** | Advances ref without creating a merge commit under eligible conditions | Does not bypass valid branch restrictions |

When picking a strategy in the merge dialog, branch permissions and merge checks remain about **permissions and conditions**; strategy is about **Git history**. A team can set squash as default while also requiring 2 approvals; the two choices do not conflict.

## 12. Investigating Errors Layer by Layer Instead of Removing All Rules

| Symptom | Layer to Inspect First | What to Check | Safe Remediation |
| --- | --- | --- | --- |
| `git push origin main` rejected | Repo Write + branch **Write access** | User/group permissions, branch restriction for `main`, and overlapping rules | Push a feature branch and open a PR; grant exceptions only with approval |
| Current PR lacks a **Merge** button for this user | Branch **Merge via PR** | Destination rules, user groups, and repo permissions | Add the appropriate user/group if valid |
| PR shows merge checklist warnings but still merges | Merge check **enforcement** | Cloud plan and `Prevent a merge with unresolved merge checks` | Enable Premium enforcement if mandatory |
| Repo admin unchecks build check, yet PR still requires a build | **Project-level restriction** | Both project and repo rules matching | Adjust rule design at the appropriate level |
| PR has 2 approvals, yet check remains red | Merge check for **default reviewers** or reset approvals | Reviewer classification; counted approvals | Request approval from the right people; check Activity |
| Author self-approves, yet still short on approvals | **Minimum approvals** counting rule | Who has approved | Require an independent reviewer per rule |
| Old build is green, yet check reports missing build | **Last commit** build status | Source HEAD SHA and build statuses | Run CI on the new commit |
| Pushing to PR source causes approvals to vanish | Premium **Reset approvals on source change** | Rule and Activity | Ask reviewers to inspect the new commit |
| PR review exists, yet developer can still push to `main` | Unprotected **Direct Write access** | `main` rule and credential used to push | Restrict write access; audit bots/automation |
| Restriction for `release/*` does not apply to `releases/2.1` | **Name/pattern** mismatch | Compare actual branch name and pattern | Fix pattern per agreed convention |
| `main` blocked unexpectedly despite specific rule allowing it | Overlapping `*` or **project** rule | All rules matching destination | Audit precedence, clarify, and test in sandbox |
| PR CI from a fork has no build | **Pipelines** trigger and fork source | PR source repository and pipeline config | Design fork-safe CI strategy; do not drop checks |
| PR cannot Merge due to conflict | Git history, merge base | Commits, Diff, Git merge | Resolve conflict and test; do not relax permissions |
| User has repo Write but cannot see Settings | Missing **Admin** permission | Repo/project role | Contact admin; do not elevate permissions just to test |
| Merge happened despite failing checks | Possible **direct push** or enforcement disabled | Audit refs, branch rules, Premium status | Lock down direct push, enforce checks, and investigate event |
| CI token fails when pushing tags | Credential permissions/branch pattern | Scopes, remote, tag protections if any | Audit least privilege; do not use workspace-wide Admin tokens |

**Do not use Admin privileges as a cure-all for errors.** First identify the blocked operation type (direct push vs. PR merge), the destination branch, the actual identity, and the specific rule. Final decisions must be confirmed by the policy owner.

## 13. Testing Policies with a Role Matrix

An untested rule cannot be assumed to protect the intended branch. Use a sandbox with three accounts/roles:

- `developer-test`: Repository Write, no permission to merge `main`.
- `maintainer-test`: member of the group allowed to merge `main`.
- `automation-test`: dedicated CI credential, scoped strictly to its task.

### 13.1. Preparation Steps

1. Create a separate **private sandbox** repository with `main` and `feature/policy-test`.
2. Record baseline permissions for accounts and user groups.
3. Set the branch restriction on `main` (write/merge) and merge checks following the Section 10 example.
4. Verify **at least one other admin** can recover settings if the owner locks themselves out.
5. Set up a simple test pipeline if testing build conditions; do not use production secrets.
6. Build an expected-results table before running tests, ensuring nobody operates on a real repo.

### 13.2. Test Matrix

| ID | Role | Action | Expected | Evidence |
| --- | --- | --- | --- | --- |
| T1 | Developer | Push to `feature/policy-test` | Pass if not blocked by a feature rule | Branch commit SHA |
| T2 | Developer | Attempt to push to **sandbox** `main` | Denied | Git message / unchanged ref |
| T3 | Developer | Open PR feature → main | Pass | PR ID |
| T4 | Developer | Attempt to Merge PR | No permission if not in merge group | Merge button state |
| T5 | Maintainer | Merge PR with 0 approvals | **Blocked if Premium enforce is on**; otherwise may only warn | Checklist + UI |
| T6 | Maintainer | Merge PR with enough approvals but failing CI | Blocked when check is enforced | Build status/merge checklist |
| T7 | Maintainer | Merge PR with enough approvals, green CI, zero tasks | Allowed if no conflict and no missing permissions | PR Merged |
| T8 | Admin | Test overlapping `main` + `*` pattern rules | Matches approved permission table | Effective access per account |
| T9 | Admin | Open PR into `release/training` | Applies appropriate `release/*` rule | Corresponding merge checklist |

**Caution:** T2 should only be run on a sandbox, using a harmless test commit under authorized permissions. Never run "bypass tests" on production branches. If the sandbox does not permit testing write denial via push, inspect the UI rule only and mark behavior verification as **PENDING** rather than asserting Pass.

### 13.3. Safe Git Verification Command Example

```bash
# Run ONLY in an authorized SANDBOX repository.
git status
git remote -v
git fetch origin

# Create local feature branch if it does not exist yet.
git switch -c feature/policy-test origin/main

# After editing test content, commit and push to the feature branch.
git add README.md
git commit -m "docs: exercise branch protections"
git push -u origin feature/policy-test

# Verify remote branches and SHAs.
git ls-remote --heads origin main feature/policy-test
```

This example assumes `README.md` exists and you edited that file. The commands above **do not** push directly to `main`. Testing direct push restrictions in a sandbox requires owner approval and explicit acknowledgment that the action may be rejected.

`git push --dry-run` can help preview an intended command, but it **is not definitive proof** that the server will enforce all branch permissions during a real push. Actual testing against permissions and sandbox workflows is reliable.

## 14. Real-World Case: A `main` Branch That Appeared Protected

The Payment team owns repository `payment-api`. The admin configured:

```text
Repository:
  developers: Write
  release-managers: Write

Branch restriction for main:
  Merge checks:
    Minimum approvals: 2
    Minimum successful builds on last commit: 1
    No unresolved PR tasks
```

The team did not configure **Write access** on `main` and is on a plan without **Premium enforcement**.

### 14.1. Risk Indicators

A developer can push directly to `main` if no other restriction blocks that path. Furthermore, when a PR lacks an approval, the UI may display a **warning** without blocking someone who has merge permission. Therefore, saying "we configured three merge checks" **is not equivalent to** "all changes to main are technically gated."

### 14.2. Remediation Plan

1. Audit exactly which **users/groups and credentials** have repository Write access.
2. Configure **branch permissions** restricting direct writes to `main`; require PRs for developers.
3. Designate the group allowed to **merge via PR**, noting that users granted write access on a branch may obtain corresponding merge access.
4. Upgrade to **Premium and enable enforcement** if the organization requires merge checks to actually block.
5. Connect Pipelines or an appropriate CI system to report status for the latest commit.
6. Verify whether `*`, `main`, and project policies overlap.
7. Execute T1–T7 in a sandbox with the proper permissions; record results and approvers.
8. Re-audit whenever members leave the team, tokens rotate, or new release branches are introduced.

### 14.3. Conclusion

A complete configuration must answer each question separately:

- **Who can push to `main`?** → branch **Write access**.
- **Who can click Merge PR into `main`?** → branch **Merge via pull requests**.
- **What conditions must the PR meet?** → **merge checks**.
- **Are those checks advisory or mandatory?** → **enforcement and the Premium plan**.
- **Who can edit or disable the policy?** → repository/project administrators and organization permissions.

**Branch protection requires coordinating permissions, conditions, and verification**, not just toggling one checkbox.

## 15. Exercises and Self-Assessment Questions

### Exercise A — Classify Mechanisms

Given the following requirements:

| Requirement | Where Would You Configure It? |
| --- | --- |
| Devs can clone the repo but cannot push | Repository Read/Write permissions |
| Devs can push feature branches, not `main` | Branch restrictions → Branch permissions / Write access |
| Only release managers can merge PRs into `main` | Branch permissions → Merge access via pull requests |
| PRs into `main` must have 2 approvals | Merge checks |
| PR must have 1 green build at latest HEAD | Merge checks + CI/Pipelines providing build status |
| Create release branch names following a pattern | Branching model / naming convention |
| PR merges using squash | Merge strategy, not branch permission |
| Prevent direct pushes from bypassing PR checks | Branch Write restriction combined with PR workflow |

**Prompt:** Explain why no single mechanism can satisfy every row.

### Exercise B — Find the Flaw in the Configuration

An admin says: "I required 2 approvals on `main`, so developers cannot put commits directly onto `main`."

Answer:

1. Why might this statement be false even though merge checks are saved?
2. Which **branch permission** must be added?
3. How does Premium change the effect of merge checks?
4. Which account/credential types must be tested?
5. If a project rule requires 1 green build, is unchecking the check at the repo level enough to remove the requirement?

### Exercise C — Build a Policy for Two Branch Types

Design a permission table for:

- `main`: production branch, only release personnel have merge permission, 2 approvals, green build.
- `develop`: integration branch, maintainers can merge, 1 approval, green build.
- `feature/*`: developers work freely per repo permissions, cannot bypass `main` policy.

Create a matrix: **branch, write-allowed group, merge-allowed group, merge checks, enforce/warn, test evidence**. Note which conditions require Premium and which depend on CI.

### Self-Assessment Questions

1. Why should **branch permissions** and **branch restrictions** not be treated as two completely independent systems in Bitbucket Cloud?
2. Does repository `Write` guarantee direct push to `main` when a branch restriction applies?
3. Must the group with **merge via PR** permission and the group with **direct write** permission be the same?
4. How can a `*` rule affect the `main` rule?
5. What happens when a project requires at least one successful build, but a repository unchecks this check?
6. What is the difference between a **merge check warning** and an **enforced merge check**?
7. Why can someone with direct push access to `main` bypass PR conditions?
8. If a PR has 2 approvals, does it automatically pass a check requiring approvals from default reviewers?
9. After pushing another commit, why might a previous green build no longer suffice?
10. When a PR is retargeted from `develop` to `main`, which branch's policy must be re-examined?
11. Does choosing the `squash` merge strategy remove the need for approvals on a PR?
12. Why must token/runner permissions be inspected in addition to human user groups?
13. If the Merge button is missing, do you check branch permissions or Pipelines first?
14. Why should you not test push restrictions by attempting to push to a production branch?
15. Is a "PR Merged" status alone sufficient proof that branch restrictions and merge checks were properly enforced?

**Passing criteria:** The learner distinguishes baseline permissions, branch write/merge permissions, and PR merge checks; designs destination-based policies; understands warning vs. enforce limits; identifies direct push risks; and constructs safe tests.

## 16. Official References

The following documentation applies to **Bitbucket Cloud**—do not confuse with the UI and "Branch permissions" terminology of Bitbucket Data Center:

- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Configure a project's branch restrictions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Cannot override project level merge check at repository level — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/cannot-override-project-level-merge-check-at-repository-level/)
- [Merge a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/)
- [Merge button is not visible on Bitbucket Cloud pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/merge-button-is-not-visible-on-bitbucket-cloud-pull-request/)
- [Why a pull request is merged despite failing the merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/why-a-pull-request-is-merged-despite-failing-the-merge-checks/)
- [Set up and use custom merge checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Git push — Git documentation](https://git-scm.com/docs/git-push)
- [Git merge — Git documentation](https://git-scm.com/docs/git-merge)

**Remember:** **Branch restrictions** are where rules are placed; **branch permissions** determine **who can write/merge** to a branch; **merge checks** determine **whether a PR meets merge conditions**. Unenforced merge checks may only warn, and unrestricted direct pushes can bypass the entire PR workflow. To protect source code across a team, design **permissions, conditions, CI, and verification** together before applying rules to release branches.
