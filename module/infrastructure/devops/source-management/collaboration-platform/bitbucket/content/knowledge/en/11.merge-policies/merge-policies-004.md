# Separating Push Permissions and Pull Request Merge Permissions in Bitbucket Cloud

In a development team, developers need to **push commits to working branches** to share code and open pull requests (PRs). However, being able to push code to a repository **should not mean** everyone can update the `main` release branch directly or merge their own PRs into it. Bitbucket Cloud lets administrators separate these activities using **repository permissions**, **branch restrictions**, and **merge checks**.

This lesson belongs to the **Merge Policies** chapter of the **COLLABORATION_BITBUCKET** module. In collaborative workflows across workspaces, Git repositories, branches, PRs, and code reviews, controlling who can **push code to a source branch**, who can **push directly to a destination branch**, and who can **merge PRs** reduces the risk of unreviewed or untested changes reaching releases. Bitbucket Pipelines results, reviewers, and merge checks add quality gates prior to merging.

> **Scope:** This lesson covers **Bitbucket Cloud**. UI item names, enforcement modes, and plan-gated features may change over time. Bitbucket Data Center uses different permissions/settings in several areas. All workspace, repository, group, and branch names in this lesson are examples.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish repository Read access, repository **Write** access, permission to **push directly to a protected branch**, and **Merge via pull request** permission.
2. Explain why a developer can still push `feature/*` and open PRs without having permission to push to `main`.
3. Configure **Branch restrictions** at the repository or project level to separate direct write access from PR merge access.
4. Understand the practical constraint: in Bitbucket Cloud, someone granted direct **Write access on a branch** is also permitted to **merge via PR** on that branch.
5. Combine merge permissions with **approvals, unresolved tasks, build status**, and merge checks when appropriate.
6. Test policies using specific roles and scenarios rather than merely looking for the Merge button.
7. Recognize bot/Pipelines exceptions and the risks of overly broad permission grants.

## 2. Four Distinct Operations Within One Repository

Suppose repository `acme-dev/customer-api` has a `main` branch and a feature branch `feature/search`. Developer An writes code, reviewer Binh inspects PRs, and team lead Chi is responsible for releases.

| Operation | Meaning | Conditions to Check |
| --- | --- | --- |
| **Clone / fetch** | Read Git data from the remote. | User has appropriate Read access if the repository is private and authenticates successfully. |
| **Push feature branch** | Send local commits to `feature/search`. | Has repository Write access and is not blocked by branch restrictions on the source branch. |
| **Direct push to `main`** | Update `main` via Git without using the PR Merge UI action. | Requires repository Write **and** direct write permission on `main` per Branch restrictions. |
| **Merge PR into `main`** | Integrate changes from the source branch into `main` through the PR workflow. | Requires appropriate merge permission on the destination branch and passing enforced checks/restrictions. |

**Authentication** is also separate from these permissions: a valid SSH key or API token only proves identity and credential scope; it does not grant permission to push or merge into a specific branch.

### Change Flow Diagram

```mermaid
flowchart TD
    A["Developer: push feature/search"] --> B["Source branch: feature/search"]
    B --> C["Open pull request → main"]
    C --> D["Code review and Bitbucket Pipelines"]
    D --> E{"Merge checks and merge access satisfied?"}
    E -->|"Not yet"| F["Update code / add approvals / fix build"]
    F --> D
    E -->|"Satisfied"| G["Authorized merge operator"]
    G --> H["Destination branch: main"]
    I["Direct push main"] --> J{"Has Write access for main?"}
    J -->|"No"| K["Bitbucket rejects push"]
    J -->|"Yes"| H
```

This model lets authors contribute via PRs while keeping updates to the release branch separately controlled. **Branch restrictions** determine who is allowed to perform the action; **merge checks** determine which conditions a PR must satisfy when applied/enforced.

## 3. Three Permission Layers in Bitbucket Cloud

### 3.1. Repository Permissions: Baseline Access

At the repository level, baseline permissions work as follows:

| Repository Permission | Typical Effect |
| --- | --- |
| **Read** | View and clone code (requires explicit grant for private repositories). |
| **Write** | Read and push commits/branches when not blocked by branch policies. Can participate in PR workflows per effective permissions. |
| **Admin** | Administer repository, permissions, and settings such as branch restrictions. Limit how many users hold this role. |

Repository permissions can be granted directly or via groups/projects depending on Bitbucket Cloud settings. **Write is a baseline requirement to contribute code, not a blank check to update every branch.** Admin permission also does not replace designing branch protections and monitoring critical operations.

### 3.2. Branch Restrictions: Controlling by Destination Branch

Under **Branch restrictions**, Bitbucket Cloud distinguishes:

- **Write access:** Who can **push code directly to the selected branch** (by name, type, or pattern)?
- **Merge access via pull requests:** Who can **merge PRs into that branch**?

For example: `feature/*` is open to the `developers` group for development; `main` only permits release owners to push directly under exceptional circumstances, while the `release-managers` group holds permission to merge PRs into `main`.

**Important constraint to remember:** Per current Atlassian Branch permissions guidance, a user/group granted direct **Write access** on a branch automatically has the ability to **merge via pull request** on that branch. Thus, the two fields are **not two completely independent lists**. To enforce clear separation of duties, **tightly limit who can push directly** to protected branches, grant PR merge access only to appropriate roles/scopes, and verify actual effective permissions.

### 3.3. Merge Checks: Conditions Before Integrating Changes

After assigning merge access, the team still needs to define **which checks a PR must pass**:

- Minimum number of approvals and/or approvals from default reviewers.
- Zero active **Changes requested** statuses, if configured.
- Zero **unresolved PR tasks**, if the corresponding check is enabled.
- Minimum number of successful builds on the latest commit, with no failed/in-progress builds per selected policy.
- Source branch not too many commits behind the destination branch, or other supported conditions.

**Plan note:** Bitbucket Cloud allows configuring advisory checks; on plans without the corresponding enforcement mode, unmet checks may only trigger **warnings** while users with merge access can still proceed. Enabling **Prevent a merge with unresolved merge checks** and certain advanced controls require **Bitbucket Premium**. Therefore, **configured merge checks ≠ guaranteed system blocking**; verify the exact active mode. Branch permissions restricting who can push/merge are a separate layer that must be checked simultaneously.

## 4. Designing a Role-Based Permission Matrix

Consider an API development team with four roles:

- **Developer:** An, Binh, Dung; work on `feature/*`.
- **Reviewer:** engineers assigned to inspect code, comment, and approve PRs.
- **Release manager:** Chi, responsible for deciding when changes enter the release branch.
- **Repository admin:** person configuring permissions/branch restrictions; grant only to the few individuals needing admin control.

An illustrative policy:

| Role | Push `feature/*` | Direct Push `main` | Merge PR into `main` | Review / Approve |
| --- | --- | --- | --- | --- |
| Developer | Yes, with repository Write | No | No | Can review per assignment/permissions |
| Reviewer | If granted appropriate Write | No | No, unless also in a merge-authorized group | Yes |
| Release manager | If granted appropriate Write | Not needed by default | Yes | Can review, but should not replace independent approval requirements |
| User granted emergency direct-fix access | Per granted permissions | Yes, strictly within required scope | **Can automatically merge PRs per Write access rule** | Per permissions and process |
| Repository admin | Per permissions and effective branch restrictions | Should not use Admin as a daily dev account | Per effective permissions and policy | Per assignment |

This table illustrates **the team's target permission model**, not built-in Bitbucket roles. One person can belong to multiple groups; effective access is the result of baseline permissions, overlapping branch restrictions, and active policies.

**Best practice:** Do not add the entire `developers` group to direct **Write access** on `main` just so they can merge PRs. Use the **Merge access via pull requests** field for the exact group authorized to merge, because granting direct Write access opens an extra path to update `main` outside PRs.

## 5. Configuring in the Bitbucket Cloud UI

These steps are for users with appropriate administrative permissions. Learners can practice in an organization-approved test repository; avoid altering policies on production repositories on your own.

### 5.1. Selecting the Right Repository and Protected Branch

1. Sign in to Bitbucket Cloud with an authorized administrative account.
2. Open the target **workspace → project → repository**.
3. In the repository menu, select **More actions (…) → Settings**.
4. Under **Workflow**, open **Branch restrictions**.
5. Select **Add a branch restriction**.
6. In the branch/pattern field, choose `main` (or `release/*` per team workflow).

Bitbucket supports branch types via the branching model and `*` patterns. If you configure `main`, do not assume that rule also protects `release/1.8`; inspect the actual branch names/patterns.

### 5.2. Configuring Write Access and Merge via Pull Requests

In the **Branch permissions** section of the newly created restriction:

1. Under **Write access**, select the option restricting direct writes to **specific people or groups**. In the sample scenario, grant it only to a tiny operations account or group authorized for emergencies; if the UI and workflow support locking down direct writes completely, apply the appropriate setting and verify.
2. Under **Merge access via pull requests**, select only **people/groups permitted to merge**, e.g., `release-managers`.
3. Carefully check **who receives direct Write access**, as they may inherit PR merge access by default even if not listed in the separate Merge list.
4. Click **Save** and confirm the rule appears for the right branch/pattern.

Conceptual configuration example:

```text
Repository: acme-dev/customer-api
Protected branch: main

Write access (direct push):
  emergency-maintainers (restricted list)

Merge access via pull requests:
  release-managers

Effective merge access may include:
  release-managers + emergency-maintainers

Developers can still push feature/* via repository Write,
but cannot push directly to main.
```

If the organization requires **nobody to push directly to `main`**, use the corresponding restriction mode supported by the current UI and **verify with a test account**. Do not rely on leaving a list empty without verifying what that means. Also audit exception grants, administrators, and inherited permissions.

### 5.3. Adding Appropriate Merge Checks

In the `main` restriction, open the **Merge settings / Add merge checks** area per the UI:

| Check | Example Setting | Effect |
| --- | --- | --- |
| Minimum approvals | `2` | Encourages/enforces at least two valid approvals per configuration. |
| No changes requested | Enabled | Warns/blocks if any reviewer still has Changes requested active. |
| No unresolved pull request tasks | Enabled | Ensures tasks are resolved before merging if the check is enforced. |
| Successful builds | `1` or more per policy | Based on build status of the latest commit (Pipelines or CI integration). |
| Reset approvals on source change | When supported by plan/feature | Requires re-review after the source branch changes. |

If the workspace has **Premium** and requires hard enforcement, enable **Prevent a merge with unresolved merge checks**. On other plans, missing approval/build notices **may only be advisory reminders** and will not stop authorized users from merging; an actual human review process is required, and policies should not be advertised as technically enforced without verification.

### 5.4. Configuring at the Project Level When Multiple Repositories Share a Policy

If a project has multiple repositories governed by the same policy, administrators can configure **Project settings → Branch restrictions**. Project-level restrictions apply across repositories in the project. When a repository adds its own rules, inspect the **combined set of rules** and verify there are no unintended grants.

Rules can **overlap**—for instance, a `*` pattern alongside a specific `main` rule. Do not assume a newer rule completely overrides an older rule; per Atlassian documentation, users/groups permitted by overlapping rules can be combined in the effective outcome. Test with appropriate accounts on each actual branch.

## 6. Git Workflow When Developers Can Push Features but Cannot Merge

Developer An has Write access in `customer-api`, but is restricted from writing to and merging `main`.

```bash
git clone https://bitbucket.org/acme-dev/customer-api.git
cd customer-api

# Sync base branch per team convention
git switch main
git pull --ff-only origin main

# Create a dedicated branch for the task
git switch -c feature/validate-customer

# After editing code and checking .gitignore / secrets:
git add src/customers/validate.ts test/customers/validate.spec.ts
git commit -m "fix: validate customer input"
git push -u origin feature/validate-customer
```

These are illustrative commands—run only when the repository, files, and actual permissions exist; the default branch may not be `main`. If Git prompts for authentication, use the SSH key or HTTPS credential appropriate for the remote. A successful `git push` on a feature branch only means permission to update **the source branch**; **it does not prove permission to push to `main`**.

An opens a PR on Bitbucket:

```text
Source:      feature/validate-customer
Destination: main
Title:       fix: validate customer input
Reviewer:    backend / security team per policy
```

Reviewers inspect the diff, request changes if needed, and approve. The pipeline runs tests/scans per configuration. When conditions are met, someone with **Merge access via pull requests** (e.g., Chi) performs the merge. Commits land on `main` under the enabled merge strategy, even though An cannot push directly to `main`.

### Checking PR Scope Before Merging

```bash
git fetch origin

# Feature commits not yet on the destination branch
git log origin/main..origin/feature/validate-customer --oneline

# Diff from branch split point to source
git diff --stat origin/main...origin/feature/validate-customer
```

`git diff A...B` compares from `merge-base(A, B)` to `B`. Also inspect the PR's **Commits** and **Files changed** tabs to ensure no sensitive files, out-of-scope commits, or wrong destination branches exist.

## 7. Role-Based Permission Testing Without Touching Production Data

Never test permissions by attempting to push commits to `main` in a production repository. Create a **test repository/branch** or use an administrator-approved environment with valid test accounts.

### Sample Test Matrix

| Test Scenario | Expected Outcome if Configured per Section 5 |
| --- | --- |
| Developer pushes to `feature/test-permissions` | **Allowed** with repository Write and no blocking source branch rule. |
| Developer pushes directly to test `main` | **Denied** due to lacking Write access on the protected branch. |
| Developer opens PR `feature/test-permissions → main` | **Allowed** per PR permissions and policy. |
| Developer attempts to merge PR into `main` | **Denied** if lacking effective Merge access. |
| Release manager with Merge access merges PR | **Allowed once restrictions and enforced merge checks pass**. |
| User with only direct Write access on `main` attempts to merge PR | **May be allowed via merge access inherited from direct Write**; must be verified. |
| Release manager merges when build fails / approvals missing | **Warning or rejection** depending on plan, enforcement config, and other rules. |
| User with only Read opens PR / pushes feature | Do not assume push permission; verify effective permissions. |

For push tests, use **practice-only** commits and branches that can be cleaned up per policy afterward. When an attempt is blocked, record **test account name, branch, action, error message, and timestamp**; avoid including tokens or SSH keys in reports. If an account belongs to multiple permission groups, record group memberships before concluding whether a policy works or fails.

### Distinguishing Auth Errors, Repository Permissions, and Branch Restrictions

| Symptom | Likely Cause to Check |
| --- | --- |
| `Permission denied (publickey)` over SSH | SSH identity not proven; check key/agent and registered public key. |
| HTTPS returns `401` or repeatedly prompts for credentials | Invalid token / Git Credential Manager state. |
| Cannot push to any branch | Missing repository Write, missing token scope, or wrong remote. |
| Can push `feature/*` but `main` is rejected | Branch restrictions on `main` are enforcing Write access. |
| Can create PR but Merge button missing/disabled | Missing Merge access, unmet PR conditions, or conflicts. |
| Has merge access yet PR shows unmet build/approvals | Check merge checks and whether **enforcement mode** is on or advisory only. |
| A restricted user can still merge | May belong to another group/role, have direct Write, hit overlapping rules, or hold an exception; check effective permissions. |

## 8. Organizational Scenario: Release Manager Independent of Developers

**Scenario:** A payment service team has 6 developers, 2 reviewers, and 1 release manager. The payment API must prohibit direct changes on the release branch to reduce business-logic risk.

### Recommended Workflow

1. Developers hold repository Write to push their own feature branches and update PRs.
2. The `main` rule restricts **direct Write access** to a very small operations group or grants none to everyday developers.
3. The `main` rule grants **Merge access via pull requests** to the release manager or an authorized group per workflow.
4. PRs require at least **two approvals from qualified reviewers**, zero open mandatory tasks, and passing builds/tests; verify enforcement capabilities of the active Bitbucket plan.
5. When PR source changes after review, the team requires re-verification; configure approval reset if available.
6. The release manager confirms the destination branch, check results, and release schedule before merging.
7. Bitbucket Pipelines or deployment integrations run per team configuration; the person merging the PR **is not automatically the person clicking deploy** when release duties are separated.

### Why Block Developers from Pushing Directly to `main`?

If developers can push directly, they can update `main` **without going through the PR merge action**, undermining merge checks that evaluate on pull request merge. Requiring PRs produces a review record and shared control checkpoint. However, certain emergency paths or operations accounts may still receive exception permissions; exceptions must be scoped, monitored, and governed by clear approval procedures.

### What About Urgent Production Hotfixes?

Incident workflows can use `hotfix/*` branches and PRs into the release branch with designated reviewers/mergers. If the organization permits **emergency direct pushes**, that privilege must be governed explicitly: who grants it, when it is used, where it is logged, how post-incident review runs, and how it is revoked afterward. Avoid granting permanent special privileges to the entire team merely because an emergency might occur someday.

## 9. Can Bots, Runners, and Bitbucket Pipelines Push or Merge?

CI/CD integrations can create commits to bump versions, update changelogs, tag releases, or open automated PRs. However, **runner/Pipelines** credentials must be scoped strictly to their job:

- **Test/build-only pipeline:** usually needs no direct write permission to `main`; use access scoped to source code and required resources.
- **PR-creating pipeline:** needs write permission to source branches and appropriate PR/API permissions; afterward, changes still flow through review and merge checks.
- **Pipeline updating `main` for releases:** consider **Pipelines write access** supported by Atlassian for trusted source branches, with required Git scopes and policy controls. Do not allow every pipeline to push to protected branches by default.
- **Self-hosted runner:** is an execution environment, not a source of Git permissions; permission scope depends on credentials, Pipelines settings, and branch restrictions.
- **Webhook:** is an event notification to an external system; receiving a webhook does not mean that system can push or merge.

Do not share a developer's personal token as a bot credential when dedicated service credentials are available. Limit scopes, protect secrets in CI/CD, rotate/revoke credentials as needed, and monitor automated actions touching release branches.

## 10. Misconceptions That Break Policies

**Misconception 1 — "Having repository Write guarantees I can push to `main`."**  
False. Branch restrictions can block direct pushes to `main` while still allowing pushes to `feature/*`.

**Misconception 2 — "Being allowed to merge PRs means I can also push directly."**  
Not necessarily. Merge access via PR can be granted to someone excluded from the destination branch's direct Write access list.

**Misconception 3 — "Direct Write access and Merge via PR access are two completely independent lists."**  
Incorrect. In Bitbucket Cloud's mechanism as documented by Atlassian, anyone with direct Write access on a branch also has permission to merge via PR. Always verify **effective permissions**, especially when groups overlap.

**Misconception 4 — "Once two approvals are configured, Bitbucket definitely blocks merges if fewer exist."**  
Not on every plan or configuration. Merge checks may only warn; enforcement requires the appropriate tier/feature and enabling the check.

**Misconception 5 — "Banning direct pushes guarantees code gets reviewed."**  
You still need qualified reviewers, PR inspection, merge checks, rules handling post-approval changes, and auditability.

**Misconception 6 — "Admins or bots can always bypass every policy."**  
Never assume that. Verify exact permissions, overlapping rules, exception settings, and credential scopes; governance policies must be tested before claiming protection works.

**Misconception 7 — "A `main` rule automatically protects `release/1.8`."**  
False unless an appropriate rule or pattern covers it. Inspect the full list of branches/patterns a policy applies to, including new branches.

## 11. Policy Implementation and Verification Checklist

- [ ] Identified target **repository**, project, and branches to protect.
- [ ] List of users with **repository Write** is no broader than collaboration requires.
- [ ] Direct Write access **on `main`** is restricted to authorized users/groups, including emergency exceptions.
- [ ] Merge access via PR is granted to the exact group responsible for releases.
- [ ] Accounted for the fact that direct Write access can imply merge-via-PR permission.
- [ ] No unexpected overlapping repository/project branch restrictions.
- [ ] `main`, `develop`, and `release/*` each have policies matching their purpose.
- [ ] Merge checks for approvals, tasks, and builds are configured, and **enforced vs. advisory** mode is verified.
- [ ] Tested with developer, release manager, and Read-only accounts in a practice repo.
- [ ] Verified developers can push features but cannot push directly to protected branches.
- [ ] Verified only users with effective Merge access can merge PRs into protected branches.
- [ ] Audited cases where Pipelines/runners/bots have automated write access (if used).
- [ ] Defined incident handling, permission revocation, and periodic policy reviews.

## 12. Hands-On Exercise

**Hypothetical scenario:** Test repository `acme-dev/customer-api-sandbox`, group `developers` (An/Binh), and group `release-managers` (Chi). You hold admin permission in the practice environment; if you only have Read access, write out the configuration and trace expected outcomes on paper.

### Part A — Branch Permissions

1. Grant `developers` repository Write access so they can push `feature/*` branches.
2. Create a Branch restriction for `main`; do not add `developers` to `main`'s **direct Write access** list.
3. Grant **Merge access via pull requests** on `main` only to `release-managers` and confirmed exception accounts.
4. Configure recommended merge checks: minimum one or two approvals, zero unresolved tasks, successful build.
5. Record your active Bitbucket plan and whether merge checks are **enforced** or **advisory only**.

### Part B — Testing the Developer Flow

In the sandbox repo, An creates a branch and pushes a harmless test commit:

```bash
git switch main
git pull --ff-only origin main
git switch -c feature/check-permissions

# Create/edit a documentation file for the exercise, then:
git add README.md
git commit -m "docs: practice branch permissions"
git push -u origin feature/check-permissions
```

An opens PR `feature/check-permissions → main`. An authorized reviewer inspects the change. **Do not attempt real pushes to production `main`** to prove blocking works: test only in a sandbox repository using authorized content and accounts.

### Part C — Testing Merge Access and Quality Conditions

1. While the PR lacks approvals or a build run, record the Merge button state and check statuses for Chi; distinguish warning from enforcement.
2. Have a developer account **without** Merge access attempt the Merge action in the sandbox; record the result.
3. Once tasks/tests/approvals pass, Chi attempts to merge the PR (if permitted in the exercise) and verifies `main` receives the change.
4. Examine an account granted direct Write access on `main`: does that account have PR merge permission under the active policy?
5. Audit `*` or project restrictions to rule out unintended permissions.

### Self-Check Questions

1. How does repository Write permission differ from direct Write access on `main`?
2. Why can a developer open a PR into `main` yet be unable to merge it themselves?
3. Must a release manager with Merge access via PR also be allowed to push directly to `main`?
4. Why can granting direct Write access on `main` undermine mandatory review policies?
5. If a merge check requires two approvals yet the Merge button can still be clicked with one approval, what must you check?
6. Why should rules be tested with overlapping permission groups?
7. If a pipeline needs to push automated commits to a release branch, what permissions and risks must be evaluated?

**Suggested answers:** (1) Repository Write is baseline access, whereas branch rules limit operations on `main`; (2) a PR is a proposal, while Merge access on the destination branch is controlled separately; (3) no; (4) direct pushes can update the branch without passing PR checks; (5) service plan and enforcement mode; (6) permissions from groups/rules can accumulate; (7) appropriate Git/PR permissions, minimal credentials, branch restrictions, trusted pipeline sources, and release checks.

## 13. Official Documentation

- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): Write access, Merge access via pull requests, branch policy examples, and overlapping rules.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): configuring merge checks, approvals, builds, and Premium enforcement.
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/): applying project-level restrictions, branch patterns, and Pipelines write access.
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/): PR management and merge permission settings.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): Read/Write/Admin permissions.
- [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/): merge action and conditions in the PR UI.

## Summary

In Bitbucket Cloud, **repository Write** allows developers to contribute code, whereas **Branch restrictions** determine who can push directly to a protected branch and who can merge PRs into it. When designing policies, remember that anyone with direct Write access on a branch may also hold PR merge permission; therefore, keep direct write grants tightly restricted and verify effective access. Combine **reviews, tasks, Bitbucket Pipelines, and merge checks** with an appropriate enforcement mode so changes enter release branches only after verification. A sound policy must be verified using **concrete roles, branches, and test scenarios**, not merely by saving settings.
