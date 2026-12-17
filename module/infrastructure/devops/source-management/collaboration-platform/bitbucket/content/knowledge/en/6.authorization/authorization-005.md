# Distinguishing Repository Access Permissions and Branch Operation Permissions

## 1. Lesson Objectives

In Bitbucket Cloud, one member may **clone a repository** successfully yet fail to **push to `main`**; another may **push to `feature/login`** yet be unable to **merge a pull request (PR)** into `main`. These situations are usually not Git bugs: the system is enforcing distinct authorization layers.

This lesson belongs to the **Authorization** chapter of the Bitbucket collaboration platform. After learning, you will be able to:

- Distinguish **repository access permissions** from **branch permissions/branch restrictions** and **merge checks**.
- Understand **Read, Write, and Admin** permissions at the repository, permissions inherited from projects/groups, and restrictions applied to branches.
- Predict permissions for read operations, direct pushes, merging via PRs, branch deletion, and history rewrites.
- Identify where administrators configure repository permissions, project permissions, and branch restrictions.
- Analyze rejection errors, recommend least-privilege permissions, and inspect settings without pushing test changes to protected branches.

> **Scope:** Examples use **Bitbucket Cloud** at https://bitbucket.org, **private** Git repositories, and the current administrative UI. Bitbucket Data Center has different screens and permission models. Button labels may change with UI updates and service plans.

## 2. Two Different Authorization Questions

**Repository access permissions** answer: *“Is this account allowed to enter the repository and contribute source code?”* This is baseline authorization, typically granted directly to users, via groups, or inherited from projects.

**Branch operation permissions** answer: *“Once allowed to operate on the repository, can this account push directly, merge PRs, delete, or rewrite history on a specific branch?”* These rules are configured via **branch restrictions**, based on branch names, name patterns, or branch types.

**Merge checks** add a third question: *“Has the pull request satisfied review, build/Pipelines, and open task conditions to merge?”* Having merge permission does not guarantee completing a merge when mandatory conditions remain unmet.

```text
User / group / project
           |
           v
    Repository permissions
    Read / Write / Admin
           |
           v
    Branch restrictions
    - Write access (direct push)
    - Merge access via pull requests
    - Deletion / history rewrite restrictions
           |
           v
    Merge checks (when merging PR)
    - Code review approvals
    - Passing build/Pipelines
    - Zero unresolved PR tasks
           |
           v
   Permitted operations
```

The model above is a **decision diagram for learning**, not Bitbucket's exact internal algorithm. Specifically, branch operation permissions **do not create missing repository permissions**; multiple overlapping branch rules may combine in specific ways.

| Criterion | Repository Permissions | Branch Restrictions | Merge Checks |
| --- | --- | --- | --- |
| Target | Repository and accounts/groups | Branches, branch patterns, or branch types | PRs whose destination branch matches scope |
| Question | Can they read/write/administer the codebase? | Who can push/merge or alter history on this branch? | Has the PR met quality conditions before merging? |
| Typical permissions/options | Read, Write, Admin | Write access, Merge access via pull requests | Approval count, passing builds, PR tasks |
| Common config location | Repository settings → Repository permissions | Repository settings → Branch restrictions | Branch restrictions → Merge settings/checks |
| Scope | All branches in the repo at baseline level | Only branches matching the rule | PRs targeting matching branches |
| Grants read access to a new repo? | Possibly | No | No |

## 3. Repository Access Permissions

### 3.1. Read, Write, and Admin

Under Bitbucket Cloud's repository permission model:

| Permission | What It Allows | What Should Not Be Assumed |
| --- | --- | --- |
| **Read** | View, clone, read Git history, and fork when permitted. | No permission to push branches to the upstream repository. |
| **Write** | Contribute source code and push to branches allowed by rules. | Not inherently allowed to push to protected branches, merge all PRs, or edit repository settings. |
| **Admin** | Manage repository settings and access, perform administrative operations. | Should not assume all workflows/merge checks can be bypassed; check actual policy. |
| **None / No access** | Cannot read the corresponding **private** repository. | Being a workspace member does not guarantee visibility into every repo. |

**Public** repositories can be read without member permissions. Thus, viewing public code or cloning a public repo successfully **does not prove** an account has been granted Read on a private repo.

### 3.2. Where Do Permissions Come From?

A member can receive permissions from multiple places:

1. **Directly on the repository**: an individual account is added or a group is granted access.
2. **Workspace groups**: administrators maintain group membership and repository permissions.
3. **Project permissions**: permissions on a project apply to existing and new repositories in that project.
4. **Default settings when creating repositories**: can assign default permissions to groups for new repos, without guaranteeing existing repos receive the same.

**Project permissions** have levels **Read, Write, Create, and Admin** and are hierarchical: Create includes the ability to create repos and lower permissions; project-level permissions can be inherited down to repositories. Repository admins can view applied project permissions but cannot necessarily edit those inherited permissions from the repository page.

> **Do not guess permissions by adding them up:** If a user has multiple groups, project permissions, and repository-specific permissions, inspect the effective permissions Bitbucket applies and existing settings. Do not conclude solely from a group named “Developers” or a single box displaying Write.

### 3.3. Baseline Example

Private repository `nhom-san-pham/api-service` has two members:

- **Lan** has Read: can view code and clone; `git push` to the upstream repository will be rejected regardless of destination branch.
- **Minh** has Write: can contribute to branches **not blocked by restrictions**; pushing directly to `main` still depends on branch restrictions.

If an administrator upgrades Lan from Read to Write, that merely enables contribution at the **repository level**. Thereafter, branch rules still govern where Lan can push or merge.

## 4. Branch Operation Permissions: Branch Restrictions

### 4.1. When Are Branch Restrictions Needed?

Suppose every developer has Write on `api-service`. The team wants:

- Everyone to push code to `feature/*` branches for PRs.
- Nobody to push directly to `main`.
- Only the release maintainer group to merge PRs into `main`.
- Restrictions on deleting critical branches or rewriting history.

That is the job of **branch restrictions**, not a reason to downgrade all developers to Read. Downgrading to Read would prevent them from pushing even feature branches to the upstream repository.

### 4.2. Types of Restrictions

| Restriction | Practical Meaning |
| --- | --- |
| **Write access** | Who can **push directly** to matching branches (e.g., `main`). |
| **Merge access via pull requests** | Who can perform PR merges into matching destination branches. |
| **Branch deletion / history rewrite** | Restricts deleting branches, force-pushing, or rewriting history where configuration supports it. |
| **Branch name/pattern/type** | Identifies protected branches, such as `main`, `release/*`, or branch types in the branching model. |

Note on **Write and Merge**: In Bitbucket Cloud, someone granted **direct Write access** in a branch permission may simultaneously receive **merge via pull request** for that branch. Atlassian documentation illustrates that users permitted to write directly are also granted PR merge access. Therefore, when designing a “merge via PR only” policy, inspect **both** Write access and Merge access fields; do not assume they are always strictly independent.

For deletion or rewrite operations, never use force-push as a testing method. It is a destructive operation that can lose history, break branch synchronization, and disrupt pipelines or webhooks.

### 4.3. Branch Patterns and Overlapping Rules

Administrators can create restrictions by **exact name**, **pattern** using `*`, or **branch type** if the branching model is enabled:

| Pattern | Team Intent | Matching Examples |
| --- | --- | --- |
| `main` | Protect the main branch | `main` |
| `release/*` | Manage release preparation branches | `release/1.5`, `release/2.0` |
| `feature/*` | Identify feature branches by convention | `feature/login` |
| `*` | Broad scope; requires careful review | Can cover `main` and many other branches |

If both `main` and `*` restrictions apply, **both rules participate** in evaluating permissions. Never assume “an exact-name rule always overrides everything”: Atlassian documentation details how user/group permissions and Allow/Deny conflicts combine separately. When multiple restrictions overlap in scope, administrators must cross-check the **Branch permissions overlap** table in official docs and verify the effective outcome.

### 4.4. Project Branch Restrictions

Besides repository-level restrictions, administrators can set **project branch restrictions** to standardize rules across **all repositories in the project**. These restrictions are enforced similarly to repository restrictions. When a repo has clear rules yet an action is still blocked, check **both project settings** before altering rules in the repo.

## 5. Merge Checks: Having Merge Permission Is Not Enough

**Branch permissions** check **who** can merge into a branch; **merge checks** check **whether the PR meets required conditions**. Common conditions include:

- Minimum number of approvals; approvals from default reviewers.
- No **Changes requested** status or unresolved PR tasks.
- Minimum passing builds for the latest commit; no failed/in-progress builds per policy.
- Source branch is not behind the destination branch past a threshold.

Builds can come from **Bitbucket Pipelines**, an integrated CI system, or the commit status API. When CI checks fail, the team should fix errors in the feature branch and re-run checks rather than requesting Admin rights to bypass review.

**Distinguishing warnings from enforcement:** In Bitbucket Cloud, standard merge checks can be configured as **recommended**; on plans without the corresponding enforcement mode, a user with merge permission can still receive a warning and proceed to merge. To **block merges when checks are unmet**, a supported plan such as **Bitbucket Premium** must enable **Prevent a merge with unresolved merge checks**. Do not describe every enabled merge check as “blocking merges” without verifying enforcement status and service plan.

A repository may allow Minh to merge PRs under **branch permissions**, yet the PR remains unmergeable when two mandatory approvals are enabled and Pipelines is failing.

## 6. Operational Permission Matrix in Practice

Suppose private repository `api-service` has this illustrative configuration:

- Group **Developers** has **Write** on the repository.
- Branch `feature/*` allows Developers to push per team rules.
- Branch `main` allows only **Release Maintainers** to push directly and merge PRs (noting Write rights that auto-bundle merge where config allows).
- PRs into `main` must be reviewed and have a passing build; merge check enforcement is enabled on a supported plan.

| Operation | Lan: Repo Read | Minh: Write, Developers | Huy: Write, Release Maintainers |
| --- | --- | --- | --- |
| View or clone `api-service` | Allowed | Allowed | Allowed |
| Create branch `feature/x` **locally** | Allowed, if clone exists | Allowed | Allowed |
| Push `feature/x` to upstream repo | No | Allowed if not blocked by other rules | Allowed if not blocked by other rules |
| Push directly to `main` | No | No | Allowed if listed and not blocked by other rules |
| Submit PR from pushed branch | Cannot assume PR creation from all sources; depends on permissions and workflow | Standard PR workflow | Standard PR workflow |
| Merge PR into `main` | No | No without appropriate merge access | Only when having merge permission **and** mandatory checks pass |
| Edit branch restrictions | No | No | Only with **configuration admin rights**; Write alone is insufficient |

**Common point of confusion:** Creating a branch with `git switch -c feature/x` is a **local** operation and does not check server Write permissions. Permissions are evaluated only when pushing to the upstream repository or performing actions via UI/API.

## 7. Inspection and Configuration Procedures

### 7.1. Members: Checking Permissions Without Altering Code

1. Confirm login to the correct Atlassian account and correct **private** workspace/repository.
2. Open **Source** and **Branches** to check read capability.
3. Check the clone URL and run a **read-only** Git test if SSH auth is configured:

```bash
# Illustrative example; substitute workspace/repo with assigned resources.
# Read-only branch listing; does not push or create commits.
git ls-remote --heads git@bitbucket.org:nhom-san-pham/api-service.git
```

4. Ask an administrator to confirm active **Read/Write/Admin** permissions on the repo, inherited **project** permissions, and group memberships.
5. For the target branch, check matching restrictions at **repo and project** levels; when merging a PR, inspect both merge access and merge check statuses.

A successful `git ls-remote` only confirms ability to **read Git refs** on the target repository. It **does not prove** permission to push, force-push, merge, or modify settings.

### 7.2. Administrators: Checking Repository Permissions

1. Open the repository and select **More actions (…) → Settings**.
2. Go to **Repository permissions** (or equivalent user/group management section in the UI).
3. Locate the relevant account and groups; check **Read, Write, and Admin** permissions.
4. If **project permissions** exist, open the parent project → **More actions (…) → Settings → Project permissions** to inspect inherited rights.
5. Grant the **minimum permission level** for the need: reviewers only need read and review per workflow; developers need Write to push feature branches; configuration editors need delegated admin rights.

Do not grant Admin just because a user reports “cannot push to main”; the cause may be an intentional policy restriction requiring a PR.

### 7.3. Administrators: Checking Branch Restrictions

1. In the repository, select **More actions (…) → Settings**.
2. Under **Workflow**, open **Branch restrictions**.
3. Select **Add a branch restriction** or edit an existing rule.
4. Choose the target branch/pattern (e.g., `main`).
5. On the **Branch permissions** tab, configure **Write access** and **Merge access via pull requests**. Check deletion/rewrite permissions if present.
6. Under **Merge settings / Add merge checks**, configure appropriate approval/build/task conditions, checking **recommend** or **enforce** mode per plan.
7. Save changes. Inspect overlapping restrictions and **project**-level restrictions as well.

If setting at the project level: go to **Projects → View all projects**, select the project → **More actions (…) → Settings → Branch restrictions**. Project rules apply to repos in the project, so assess impact before saving.

> **Safe practice:** In a learning environment, configure restrictions only on an authorized test repository. Never run `git push --force`, delete real branches, or disable merge checks on production repos to “test permissions.”

## 8. Diagnosing Common Authorization Errors

| Symptom | Layer to Check First | Resolution |
| --- | --- | --- |
| Cannot view private repo; clone reports not found or 403 | Login identity, repository/project permissions | Verify workspace and repo slug, groups granted Read, token/SSH status. |
| Can view/clone yet cannot push to **any** branch | Repo Write permission; auth method and scopes | Verify account has Write and credential has write capability; if missing, request valid grant. |
| Can push `feature/login` yet cannot push `main` | **Branch restrictions → Write access** on `main` | Create a PR from feature branch instead of direct push; ask admin if rule is misconfigured. |
| Has Write yet merge PR into `main` is missing/blocked | **Merge access via pull requests**, repo rights, rights inherited from Write branch restriction | Check list of permitted users/groups for merge and overlapping rules. |
| Merge button visible yet PR reports missing approvals/builds | **Merge checks** and enforcement mode | Request reviews, resolve PR tasks, fix builds; check Premium/enforcement if merging still allowed with warnings. |
| Pushing `release/1.2` rejected despite no repo-specific rule | **Project branch restrictions** or overlapping pattern | Check project, `release/*`, and `*`; verify effective permissions. |
| Push reports `Permission denied (publickey)` or credential error | **Authentication** (SSH/HTTPS, key/token); insufficient evidence of branch error | Verify exact account and auth method before auditing permissions. |
| Push fails only on force-push or branch deletion | Rewrite/delete rules, branch protection | Stop history-altering actions; consult admin on approved recovery or history rewrite procedures. |

Do not assume 403/404 is always a branch restriction: Bitbucket may hide private repositories when unauthorized, and Git errors can originate from tokens, SSH keys, wrong URLs, branch restrictions, or repository permissions.

### Template for Reporting to Administrators

```text
Workspace: nhom-san-pham
Repository: api-service (private)
Account/group: [work account] / Developers
Expected permission: Write to feature/*; merge main only via PR per team workflow
Operation: push feature/login or merge PR #123 into main
Result: [error message excluding tokens/private keys]
Checked: correct repo; clone works; branch restriction/review/build need verification
Request: confirm active repository/project permissions and branch restrictions/merge checks.
```

Never share passwords, API tokens, SSH private keys, session cookies, or logs containing secrets when requesting support.

## 9. Scenario Practice

**Context:** Backend development team uses `api-service`. Administrators assign repo Write to **Developers**, restrict direct pushes on `main` to **Release Maintainers**, allow Developers to push `feature/*`, allow only Release Maintainers to merge PRs into `main`, and require PR reviews plus passing builds.

**Case-by-case analysis:**

1. **Lan has Read and clones successfully.** Lan creates `feature/login` locally and pushes to upstream → **denied**, due to missing Write at the repository. Creating a local branch does not elevate permissions.
2. **Minh has Write and pushes `feature/login` successfully.** Minh pushes directly to `main` → **blocked by restriction**, due to missing Write access on the target branch.
3. **Minh opens PR `feature/login` → `main`.** Minh can submit code for review but cannot self-merge unless belonging to a permitted merge group; must wait for someone with merge access.
4. **Huy belongs to Release Maintainers.** Huy may be allowed to merge the PR into `main`. If mandatory merge checks have not passed, Huy must still wait for approvals/builds.
5. **A release pipeline wants to push a version bump to `main`.** Do not rely solely on a bot's Write permission: administrators must examine mechanisms allowing **Pipelines write access** from trusted source branches, tokens/scopes, and appropriate branch restrictions. Specifically, policy must retain control against untrusted sources.

**Authorization exercise:** You are asked to “let all coders push feature branches, while `main` only merges via PR after review + green Pipelines.” Describe:

- Minimum repository permission for the Developers group.
- Branch restrictions needed for `main` and the impact of whitelisting users with direct Write.
- Group of users that should have Merge access via pull requests.
- Merge check conditions and enforcement status to verify.
- Why granting only **Read** to Developers or enabling only **merge checks** will not fully meet the goal.

**Suggested answer:** Developers need **Write** on the repo to push feature branches; restrict direct Write access on `main`, open merge access only to the responsible group, and enable review and CI checks. To prevent merging with unmet checks, configure enforcement per supported plan; inspect rules at both repository and project levels to avoid overlaps.

## 10. Completion Checklist

- [ ] I can distinguish **repository** permissions, **branch restrictions**, and **merge checks**.
- [ ] I know Read does not allow pushing, and Write does not mean pushing to every branch or merging every PR.
- [ ] I understand user/group/project permissions and how they apply across multiple repositories.
- [ ] I can identify source branch, destination branch, and operation type (direct push vs. PR merge).
- [ ] I know how to inspect Write access, Merge access via pull requests, and overlapping pattern rules.
- [ ] I understand that some Write access entries in branch restrictions can simultaneously allow PR merging.
- [ ] I distinguish merge check warnings from mandatory merge blocking on supported plans.
- [ ] I know the read-only verification workflow and what details to send an admin when lacking permissions.
- [ ] I do not use force-push, branch deletion, or production permission changes for testing.

Sound authorization on Bitbucket is the foundation for safe Git collaboration, code review, and releases. When properly combining repository permissions, branch restrictions, and merge checks, teams can develop on feature branches while protecting release branches and integrating Bitbucket Pipelines, webhooks, and runners with appropriate permissions.

## Official References

- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Configure a project's branch restrictions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pull request and merge settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
