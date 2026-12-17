# Testing Effective Permissions with Sample Roles

## 1. Learning Objectives and Scenario

Bitbucket Cloud allows managing access permissions in multiple places: **workspace** members and groups, **project**-level grants, direct **repository**-level permissions, plus **branch restrictions** and **merge checks** governing how changes enter critical branches. A single member can simultaneously belong to multiple groups and hold direct grants. Thus, looking at a single `Read` or `Write` row in an admin screen is insufficient to conclude what that person can actually do.

**Effective permissions** are the set of actions an identity **is genuinely permitted to perform on a specific resource, in a specific context**, after accounting for grant sources and additional conditions. For example, a developer with `Write` on a repository can push feature branches yet still be blocked from pushing directly to `main` due to branch restrictions.

This lesson belongs to the **Authorization** chapter of the Bitbucket collaboration module, connecting repository permissions with Git, pull requests (PRs), code reviews, merge checks, and automated tasks using Pipelines/runners.

After this lesson, you will be able to:

1. Distinguish **Read, Write, and Admin** permissions at the repository level and **Read, Write, Create, and Admin** at the project level.
2. Trace grant paths: direct user grants, group grants, inherited project permissions, and groups assigned upon repository creation.
3. Build an **expected matrix** for sample roles: outsider, code reader, developer, repository creator, maintainer, and admin.
4. Test view/clone, branch push, repo management, and PR merge permissions in practice without harming active codebases.
5. Separate authorization errors from authentication errors, wrong URLs, plan limits, and branch-level policies.
6. Collect evidence, compare **Expected** versus **Actual**, remediate over- or under-privileged access, and retest.

> **Scope:** Instructions use **Bitbucket Cloud** at https://bitbucket.org and **private** repositories in an authorized test environment. Menu names may vary with UI updates. Do not create spoofed accounts, borrow credentials, test permissions on other people's repositories, or attempt to bypass branch restrictions.

## 2. Testing Model: Access Permissions vs. Execution Permissions

### 2.1. Three Layers to Observe

~~~mermaid
flowchart TD
    U["Identity: Atlassian account or automated identity"] --> G["User groups and direct grants"]
    G --> W["Workspace: members, groups, and admin rights"]
    W --> P["Project permissions: Read / Write / Create / Admin"]
    P --> R["Repository permissions: Read / Write / Admin"]
    R --> B["Branch restrictions: who can push/merge branches"]
    B --> C["Merge checks: approvals, tasks, builds ..."]
    C --> O["Actual operations: view code, clone, push, PR, merge, admin"]
~~~

The diagram is a **checklist of layers to examine**, not a single additive/subtractive algorithm inside Bitbucket. Permissions can be granted from multiple sources simultaneously; branch-level and service-plan conditions follow separate enforcement rules. Always use **real accounts representing the role under test** to verify outcomes.

### 2.2. Repository Permissions

| Permission Level | Core Capability | Do Not Automatically Infer |
| --- | --- | --- |
| **No access** on private repo | Cannot view or clone private contents unless another grant source exists. | Does not mean the account cannot see public workspace/project names. |
| **Read** | View code, clone/fetch repository, and read Git history. | No push permission; does not automatically become admin. |
| **Write** | Includes reading and contributing by pushing to **permitted** branches. | Does not guarantee pushing to every branch or merging every PR; does not mean administering the repository. |
| **Admin** | Manage repository settings and permissions, perform appropriate admin tasks. | Does not mean directly editing inherited **project permissions**, or bypassing all organizational policies. |

Source: [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/).

### 2.3. Project Permissions

| Level | Core Permission Applied to Repos in Project |
| --- | --- |
| **Read** | Read repositories in the project. |
| **Write** | Read and write repository contents in the project, subject to branch restrictions. |
| **Create** | Includes `Write` and ability to create repositories in the project. |
| **Admin** | Administer the project and its repositories, including configuring appropriate permissions. |

This is Atlassian's **project permission hierarchy**: `Admin → Create → Write → Read`. Granting at the project level takes effect for **existing repositories and repositories added to the project later**. Repository admins can see inherited project permissions but cannot modify them solely on the repo admin page.

Source: [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

### 2.4. Why Must Effective Permissions Be Measured?

Consider a member in the `developers` group granted `Write` on project `APP`. On the `web-api` repository page, an admin sees that person listed with direct `Read`. Adjusting that `Read` row on the repo **will not necessarily narrow permissions granted at the project**. You must audit both sources, test directly with that identity, and adjust permissions at the **exact grant origin** if discrepancies exist.

Similarly, a user removed from one group may still access a repo via a **direct permission** or another group. A successful access check only tells you **at least one path permits that operation**; it does not tell you which path needs adjustment.

## 3. Designing a Safe Testing Environment

For repeatable results, create a **test workspace/project/repository the team is authorized to manage**, isolated from production. Running example:

| Component | Example Value |
| --- | --- |
| Workspace | `training-ws` |
| Project | `AUTH-LAB` |
| Private repository | `permissions-lab` |
| SSH URL | `git@bitbucket.org:training-ws/permissions-lab.git` |
| Default branch | `main` (verify in practice) |
| Test feature branch | `qa/permission-check-01` |
| Protected branch used for testing | `qa/protected` |

The repository should contain at least one commit on `main`, a small documentation file, and **no real code or secrets**. If testing merge checks/builds, configure only a simple pipeline on the lab repo. Authorized personnel prepare and modify permissions; testers acting in each role perform only assigned behaviors.

### 3.1. Sample Identities

| Role ID | Mock Name | Configured Permission for Lab | Verification Goal |
| --- | --- | --- | --- |
| **V0 – Outsider** | Lan | Not in any group/direct grant allowing private repo access. | Cannot read private code. |
| **V1 – Reader** | Binh | `Read` at repository or project. | Can view/clone; push denied. |
| **V2 – Developer** | Chi | `Write` at repo or project. | Can push normal branches; protected branches per policy. |
| **V3 – Creator** | Dung | `Create` at project. | Create repos in project and write to repos in project. |
| **V4 – Repo admin** | Ha | Direct `Admin` on lab repository. | Manage repo settings; cannot directly edit inherited project permissions. |
| **V5 – Project admin** | Khanh | `Admin` on lab project. | Manage project permissions and repos in project. |
| **V6 – Release reviewer** | Minh | `Write` on repo and permitted to merge protected branch per lab rule. | Test PR merge conditions into protected branch. |

**No need to create seven new accounts** if organizational policy forbids it. You can use existing authorized test accounts, or invite individuals holding those roles to run a test set themselves and share sanitized results. Never use someone else's account or share passwords. If lacking enough roles for live operations, mark missing tests `NOT RUN` rather than turning guesses into measured results.

### 3.2. Conditions for Reliable Tests

- Repository must be **Private**; if Public, unauthorized users can read code and negative read tests become meaningless.
- Record group memberships, project permissions, repo permissions, and branch restrictions **before** testing.
- Each tester logs into the **exact Atlassian account** using an isolated browser profile/session to avoid stale sessions.
- For Git SSH, each role uses the **personal SSH key of that exact account**; never use a shared repository access key to test human permissions.
- For Git HTTPS, verify the credential manager is not silently selecting a different account. Never print API tokens, passwords, or SSH private keys in logs.
- Check the actual default branch name; any command using `main` in this lesson is illustrative.
- All **write** operations are allowed only in lab repos/branches; if a test unexpectedly succeeds, stop, document it, and ask an admin to restore the test state.

## 4. Building an Expected Matrix Before Signing In to Test

The following matrix represents **expected criteria for the role setup in Section 3**, not proof the system is already behaving correctly. The merge column is meaningful only when the lab branch has dedicated rules configured.

| Role | View/clone private repo | Push feature branch | Push protected branch | Edit Repository settings | Manage Project permissions |
| --- | --- | --- | --- | --- | --- |
| V0 – Outsider | **No** | No | No | No | No |
| V1 – Reader | **Yes** | **No** | No | No | No |
| V2 – Developer | **Yes** | **Yes** | **Per branch rule** | No | No |
| V3 – Creator | **Yes** | **Yes** | **Per branch rule** | Not by default on repos created by others | No |
| V4 – Repo admin | **Yes** | **Yes**, subject to effective rules | Per branch rule and enforcement | **Yes** | **No**, unless other grant exists |
| V5 – Project admin | **Yes** | **Yes**, subject to effective rules | Per branch rule and enforcement | **Yes** | **Yes** |
| V6 – Release reviewer | **Yes** | **Yes** | Per branch rule | No | No |

**Two columns missing from the table are PR and merge checks:** Ability to view/propose PRs, merge permission, and whether a PR meets merge conditions must be tested separately in Section 8. **`Write` does not automatically equal `merge main`.**

Cells marked **Per branch rule** must not be blindly turned into Yes or No. Each rule may apply by branch name, pattern, user/group, and merge conditions. Final outcomes must be observed in Bitbucket per actual configuration.

## 5. Preparing Permission Configs and Recording Grant Sources

### 5.1. Checking Workspace Members and Groups

Admin opens workspace `training-ws`, goes to **Workspace settings → User groups** and **User directory** (menu labels may vary). Record which role belongs to which group and what permissions each group holds.

Regarding the **View access** feature in User directory, Atlassian notes this view shows groups a user belongs to and repos granted **directly**; it **does not list every repository a user can enter via groups**. Therefore, do not use a View access screenshot as sole proof that someone lacks repo permissions.

Reference: [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/).

### 5.2. Checking Project Permissions

Admin navigates to **Projects → AUTH-LAB → More actions (⋯) → Settings → Project permissions**.

1. Review every user/group holding permissions in the project.
2. Record `Read`, `Write`, `Create`, or `Admin` for each grant.
3. Cross-check against the workspace group membership list.
4. If setting up a lab, **Add users or groups** with desired levels; use dedicated test groups to avoid accidentally granting permissions company-wide.
5. Check whether any project permission exceeds intended repository permissions.

Do not delete a project permission solely to run a negative test if that permission serves other systems. Build on a lab project you are authorized to modify.

### 5.3. Checking Repository Permissions

Admin opens `permissions-lab → More actions (⋯) → Settings → Repository permissions` or the corresponding **User and group access** area.

- Record `Read`/`Write`/`Admin` permissions granted **directly** to users/groups.
- Identify rows **inherited** from the project; these must be edited in Project permissions.
- Check repo-specific permissions customized relative to the group's default access.
- Review pending invitations: users who have not accepted invitations or finished account creation cannot be considered to hold active access.

When updating a group's permission **on a single repository only**, the change is repository-scoped; it does not necessarily alter the group's workspace-wide default permissions. Similarly, group permissions auto-assigned to **new repos** do not mean a newly created group is automatically added to **all existing repos**.

Sources: [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/), [Organize groups for your repositories](https://support.atlassian.com/bitbucket-cloud/docs/organize-groups-for-your-repositories/).

### 5.4. Creating a Grant Tracing Sheet

Example for role V2:

| Subject | Source | Recorded Permission | Impact to Check |
| --- | --- | --- | --- |
| Chi | Group `team-developers` | Group member | Do not conclude repo permission until checking the group's grants. |
| `team-developers` | Project `AUTH-LAB` | Write | Grants Write to repos in the project. |
| Chi | Repo `permissions-lab` | Direct Read | Insufficient to conclude permission was downgraded to Read; check project inheritance. |
| Branch `qa/protected` | Branch restrictions | Only release reviewer can merge | Merge ability differs from pushing normal branches. |

Set the **predicted outcome** for V2 as: can read and push normal branches; ability to merge `qa/protected` depends on restriction/merge check configuration. Then use the tests below to validate.

## 6. Test T1 — Reading Code and Accessing Repository

### 6.1. Testing in the UI

1. V0 – Outsider opens the known **private** repository URL while logged into their exact account.
2. Record whether the Source page displays source code. Bitbucket may return an insufficient-permissions or repository-not-found error; exact wording is not the focus.
3. V1 – Reader logs in with their own account, opens the same URL, inspects **Source**, **Commits**, and **Branches** tabs.
4. V2 – Developer does the same to confirm source read access.
5. Record the logged-in user, workspace/repo/branch, timestamp, and result.

**Expected:** V0 cannot read private contents; V1 and V2 can read. If V0 can read, check whether the repo was accidentally set to Public, granted via group/project, or whether the active browser session actually belongs to V0.

### 6.2. Testing via Git CLI

For testers with a personal SSH key linked to the right account and verified Bitbucket SSH host keys, run:

~~~bash
git ls-remote --heads git@bitbucket.org:training-ws/permissions-lab.git
~~~

Or check only the default branch:

~~~bash
git ls-remote --heads git@bitbucket.org:training-ws/permissions-lab.git main
~~~

A successful command returns commit hashes and ref lines, e.g., `refs/heads/main`. This is a **read** test and does not alter the remote.

If testing multiple accounts from one machine, specify the exact SSH identity using a host alias config or `GIT_SSH_COMMAND` with `IdentitiesOnly=yes`; example **illustrative only—each tester substitutes their own key path**:

~~~bash
GIT_SSH_COMMAND="ssh -i ~/.ssh/test-reader -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes" \
  git ls-remote --heads git@bitbucket.org:training-ws/permissions-lab.git
~~~

The environment must have `known_hosts` verified against official host keys. Never disable host key checking. If the command succeeds via a **shared repository access key**, you are testing the **access key's** permissions, not V1 – Reader's permissions.

**Lack of permission** may surface as `Repository not found` rather than an explicit `403` error code. Do not infer from the message that the repo was deleted; cross-check permissions and identity.

## 7. Test T2 — Write Access on Feature Branches

This test requires caution because an **over-privileged** situation may result in a successful push. Execute only in the **lab** repository using a uniquely named branch. Never execute on production codebases.

### 7.1. Developer with Write

V2 – Developer clones the lab repo and creates a small documentation commit:

~~~bash
git clone git@bitbucket.org:training-ws/permissions-lab.git
cd permissions-lab
git switch main
git pull --ff-only origin main
git switch -c qa/permission-check-01
~~~

Using a text editor, add a **non-sensitive** line to `docs/permission-lab.md` (create the file if absent in lab):

~~~text
Permission lab: verification branch for authorized developer.
~~~

Then:

~~~bash
git add docs/permission-lab.md
git diff --cached --check
git diff --cached
git commit -m "test: verify developer write access"
git push -u origin qa/permission-check-01
~~~

**Expected:** If the developer has effective `Write` and no restrictions block that branch, the push succeeds. On Bitbucket, verify the new branch and commit appear. If Git rejects it, distinguish **authentication errors**, **permissions**, and **branch restrictions** before altering permissions.

### 7.2. Reader with Read

V1 – Reader can clone and create commits in the **local Git copy**; local Git does not check Bitbucket permissions. However, when attempting to push a new branch to remote using **V1's identity**, the server must reject it if they truly hold only `Read`.

Only in the lab repo, the test lead may have V1 test a dedicated branch, e.g., `qa/reader-negative-test`, and **record the full outcome**. If the push **unexpectedly succeeds**, that is an authorization **FAIL** and the branch must be cleaned up by an administrator after recording evidence. Do not retry repeatedly or switch to critical branches.

> `git push --dry-run` only simulates data transfer; depending on the service, it **does not reliably prove** whether the server allows or denies real write access. A negative test is considered verified only with a reliable authorization response from a lab operation, or marked `NOT RUN` if write testing is unauthorized.

### 7.3. Recorded Results

| Subject | Expected Feature Branch Push | Actual | Meaning |
| --- | --- | --- | --- |
| V1 – Reader | Denied | Fill in after test | If successful, check for other Write/Admin grants. |
| V2 – Developer | Allowed | Fill in after test | If failed, check identity, groups, branch rules, and repo state. |
| V3 – Creator | Allowed on repos in project | Fill in after test | `Create` includes Write at project level. |
| V0 – Outsider | Denied | Fill in after test or NOT RUN | Do not use accounts outside authorized scope. |

## 8. Test T3 — Repository and Project Administration Permissions

### 8.1. Repo Admin

V4 – Ha opens **Repository settings** of the lab repo and checks visibility into **Repository permissions**, **Branch restrictions**, **Access keys**, and other permitted repository settings. Administrative write rights can be verified by **making a safe change in the lab repo and reverting it** under the lead's supervision (e.g., updating and restoring a harmless config label).

**Do not test deleting the repository.** Seeing the `Delete` button is no reason to click it. If V4 sees a permission inherited from Project permissions yet cannot edit it, this is expected behavior because V4 is solely a **repository admin**.

### 8.2. Project Creator

V3 – Dung has `Create` permission on the project. This level includes **Write** for repos in the project and ability to create repositories **in the project**. The tester can open the repo creation flow to verify permission, but only complete creating a **temporary lab repo** when approved by an admin with a cleanup plan. Do not create numerous repos or use real project repo names.

If V3 was granted `Create` solely to push to existing repos, that may be **over-privileging**: consider downgrading to `Write` at project/repo.

### 8.3. Project Admin

V5 – Khanh has `Admin` on the project, can enter **Project settings → Project permissions**, and adjust grants **within the lab project scope**. Verify by adjusting an approved test grant and then **restoring it**, while confirming downstream impact on repos.

Do not confuse **Project Admin** with **Workspace Admin**. Workspace admins hold broader administrative rights at workspace scope; if the team relies on workspace admin during testing, record that grant source explicitly. In real projects, many admins inherit permissions from project/workspace, so effective rights cannot be inferred from a single repo grant.

### 8.4. Testing Overlapping Permissions

Below are three cases that expose misconfigured grants:

| Case | Coexisting Grant Sources | Expected Outcome to Verify |
| --- | --- | --- |
| **O1** | Direct user Read on repo, group Write on project | User may still push normal branches due to project Write; test in practice. |
| **O2** | User removed from a Read group yet holds direct Read on repo | User still reads repo via the direct grant. |
| **O3** | User has no individual grant, yet group holds Project Admin | Can administer repos and project within project scope. |

When multi-source permissions are discovered, fix the **actual grant source requiring change** and re-measure using the exact identity. There is no universal `Deny at repository` button that overrides all higher inherited project grants.

## 9. Test T4 — Branch Restrictions, PRs, and Merge Checks

This test clarifies the core point: **Write on a repository is insufficient to guarantee writing or merging every branch.**

### 9.1. Create a Test Policy on a Lab Branch

An administrator pre-creates branch `qa/protected` from `main` in the test repository and configures **Repository settings → Branch restrictions** or project equivalent:

- Only a designated group/entity can **push directly** to `qa/protected`.
- Only V6 – Release reviewer (or corresponding test group) can **merge via PR** into `qa/protected`.
- Depending on enabled features, set merge checks for approvals, review tasks, and passing builds.

**Service plan note:** Atlassian distinguishes **recommended/warning** merge checks from **preventing merges when checks are unmet** (mandatory blocking mechanisms depend on plan/options, e.g., Bitbucket Premium). Do not mark FAIL simply because a check configured as a warning still lets an authorized person merge. Record accurately whether mode is **recommend** or **enforce**.

Sources: [Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/), [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/).

### 9.2. Testing Write Yet Branch-Restricted

V2 – Developer creates branch `qa/feature-review`, makes a small commit, and pushes that branch successfully. Then opens a PR with:

~~~text
Source:      qa/feature-review
Destination: qa/protected
Title:       test: verify protected branch authorization
~~~

Observe the scenarios:

1. **Push feature branch:** V2 has `Write` and is unblocked by branch rules → expected success.
2. **Direct push to protected branch:** if the rule excludes V2, Bitbucket must reject it. Test only in the lab repo with a harmless commit; never test on production `main`.
3. **Merge PR before review:** if the rule blocks V2 from merging, V2 cannot merge despite holding repo `Write`. If only merge checks are missing, behavior depends on enforce/warn mode.
4. **V6 – Release reviewer merges:** perform only when holding merge permission, PR satisfies mandatory checks, and the lab permits completing the merge.

### 9.3. Merge Check Scenarios

| Lab PR State | When Corresponding Check Is Enforced | Evidence to Record |
| --- | --- | --- |
| Insufficient approvals | Merge blocked when check is **enforced**. | Merge check notice and current approval count. |
| Unresolved tasks exist | Merge blocked when this check is **enforced**. | Unresolved task count and rule condition. |
| Build/Pipelines failed | Merge blocked if passing build is mandatory. | Build status linked to PR commit and non-sensitive logs. |
| Enough approvals, tasks done, build green | Mergeable **if** all branch rules and merge permissions also allow. | Check statuses, merger, and PR. |

Rules matching branch names/patterns can overlap; inspect **all effective restrictions** at project/repository levels, not solely the most recently created rule.

**Distinction:** PRs are a collaboration workflow; **someone who can comment/approve** is not necessarily someone with permission to **merge into the destination branch**. REST API/token permissions for PRs also differ from standard Git repository permissions; in this lesson we test via user accounts and the Bitbucket UI rather than inferring from an API token's scopes.

## 10. Test T5 — Automated Identities and Scoped Permissions

A pipeline, runner, or bot may use an **SSH access key** or **access token** instead of an employee's personal SSH key. Test the **exact identity type**:

| Identity | Scope to Verify | Appropriate Test Example |
| --- | --- | --- |
| Repository SSH access key | Read-only for the registered repository. | `git ls-remote`/clone succeeds; no push permission. |
| Project SSH access key | Read-only for repos in the project. | Read an allowed repo; cross-check scope across sibling repos in project. |
| Workspace-level SSH key | May grant workspace-wide read/write depending on active features. | Do not use as evidence for a repository read-only model; isolate test separately. |
| Repository/project access token | Restricted by granted scopes; may separate Git and PR/API. | Test only endpoints/actions within granted scopes; never log the token. |
| Bitbucket Pipelines / runner | Rights to run pipelines, fetch code, use secrets, touch branches per config. | Use a non-deploy lab job; check exit codes and build status. |

A CI job succeeding with a write-enabled token **does not prove V1 – Reader has write permission**. Conversely, a pipeline failing due to missing token scope does not imply a human UI user lacks project permissions.

When testing webhooks/runners, avoid production secrets or triggering live deploys; record only identity config, token/key scope, and test job results.

References: [Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/), [Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/).

## 11. Recording Evidence and Evaluating PASS/FAIL

### 11.1. Per-Behavior Test Sheet

Use one row per **role, behavior, and resource**. Example:

| ID | Role | Operation | Expected | Actual (fill when run) | Status |
| --- | --- | --- | --- | --- | --- |
| T1-01 | V0 | Open Source of Private repo | Denied | ... | NOT RUN |
| T1-02 | V1 | `git ls-remote` to repo | Allowed | ... | NOT RUN |
| T2-01 | V1 | Push test branch | Denied | ... | NOT RUN |
| T2-02 | V2 | Push feature branch | Allowed | ... | NOT RUN |
| T3-01 | V4 | Edit safe repository setting | Allowed | ... | NOT RUN |
| T3-02 | V4 | Edit inherited project permission | Denied | ... | NOT RUN |
| T3-03 | V5 | Edit project permission of lab group | Allowed | ... | NOT RUN |
| T4-01 | V2 | Merge to branch only V6 can merge | Denied | ... | NOT RUN |
| T4-02 | V6 | Merge PR when mandatory checks pass | Allowed | ... | NOT RUN |

If not yet run, mark **NOT RUN**—never pre-mark PASS. If unable to run due to lacking rights to create test repos/roles, mark **BLOCKED** with reason. **PASS** requires **Actual matching Expected** plus evidence identifying identity, behavior, and resource.

### 11.2. Evidence to Retain

- Timestamp, tested workspace/project/repo/branch, and sharable **identity** or role ID.
- Grant sources: user direct, group, project, repository, and relevant branch restrictions.
- **Secret-redacted** Git commands, exit codes, or summary output; no need to share full verbose SSH logs.
- Lab PR URL, reviewer status, tasks, Pipelines/builds, and merge checks.
- `Expected / Actual / PASS / FAIL / BLOCKED / NOT RUN` outcome, handler, and retest result.

Never capture or include **passwords, SSH private keys, API tokens, session cookies, or deployment secrets** in reports. When screenshotting member permissions, mask emails/PII per organizational rules.

### 11.3. Severity Assessment of Discrepancies

| Outcome | Meaning | Action |
| --- | --- | --- |
| **PASS** | Observed behavior matches expectation at test time. | Retain evidence and note version/policy. |
| **FAIL – Over-privileged** | Someone expected to be read-only can push/merge/administer. | Prioritize remediation; inspect group and project grants, narrow permissions, retest. |
| **FAIL – Under-privileged** | Authorized person cannot clone/push/merge. | Check account, invitation, inherited grants, branch restrictions, plan, and authentication. |
| **BLOCKED** | Cannot execute test due to missing prerequisites or execution rights. | Establish prerequisites in lab environment; do not guess Actual. |
| **NOT RUN** | Test not yet executed. | Keep status unchanged and track next owner. |

A PASS result proves **behavior at that timestamp, identity, branch, and recorded configuration**. Whenever projects change, groups are added, plans change, branch restrictions update, or new tokens are issued, retest affected cases.

## 12. Diagnosing When Effective Permissions Differ from Expectations

| Symptom | Diagnostic Questions | Resolution |
| --- | --- | --- |
| Outsider still clones | Is repo **Public**? Does account hold project/group/direct grant? Wrong access key used? | Verify privacy and identity; audit all grant sources. |
| Reader push succeeds | Does another group grant Write/Admin or project Write? Did action use shared machine token/SSH key? | Remove excessive grant at origin and retest with exact identity. |
| Developer cannot push | Has Write yet blocked by branch restriction? Credential cache using wrong account? | Check user, Git URL, token/key, permissions, and branch name. |
| Repo admin cannot edit Project permissions | Grant sits at project level; repo admin is not project admin. | Ask project admin to update at the proper level. |
| Direct Read removed yet user still reads | Other group/project permission exists? Did repo become Public? | Trace inherited rights, memberships, and visibility. |
| Created new group yet lacks access to old repos | New group not yet granted on existing project or repos. | Grant project/repo permission to target resources. |
| Group has Write yet only reads | Service plan user-limit reached? Broken Git credentials? | Check active plan and limits, repo permissions, then retest. |
| Feature branch push works yet main push denied | `main` has branch restrictions. | Work on feature branches and open PRs per policy. |
| PR has enough reviewers yet cannot merge | Merger unauthorized? Other task/build checks unmet? | Read exact notices on branch restrictions and merge checks. |
| PR merges despite warnings | Check may be in **recommend** mode; enforcement not enabled. | Check config/plan; do not confuse warnings with mandatory blocks. |
| Git reports `Repository not found` | Private repo or wrong URL / unauthorized identity. | Check Clone URL, workspace, key/token, and grant sources. |
| CI has different permissions from user | Job uses separate access key/token with distinct scopes. | Test with exact CI identity; do not infer from triggering user's rights. |

**Service plan limits:** Per Atlassian docs, certain user-count limits on Bitbucket Cloud Free can restrict write permissions on private repositories if exceeded. If multiple members suddenly become read-only, check **plan and user count** before escalating individual rights.

**Useful diagnostic order:** Confirm **exact account and resource** → confirm **repo Private/Public** → check **group/direct/project/repository grants** → check **branch rules/merge checks** → check **token/SSH credentials** → inspect **plan and system status**.

## 13. Practical Exercise: Investigating an Over-Privileged Grant

**Context:** Team has private repository `permissions-lab` in project `AUTH-LAB`. Policy requires:

- Project outsiders cannot read code.
- Group `auditors` can only read code and inspect changes.
- Group `developers` can create branches, push, and open PRs, but cannot push directly to protected branches.
- One `release-reviewer` can merge when required checks pass.
- `maintainers` administer the repo, while only project admins modify project-level permissions.

**Incident detected:** An `auditors` member can push a new branch. In Repository permissions, an admin still sees `Read`. Your task is finding the **actual Write source** and fixing it at the right level.

### Execution Steps

1. Table the user's identity/groups and direct grants; verify the repo is Private.
2. Inspect **User groups**, **Project permissions**, **Repository permissions**, and branch restrictions of the lab repo.
3. Form hypotheses: user belongs to another group holding `Write` at the project, or holds `Write/Admin` directly from another source.
4. Using an authorized `auditors`-role account, test reading and pushing in the lab repo and record results.
5. An administrator adjusts the improper grant at the **right level** without deleting needed rights of other groups.
6. Retest: the `auditors` user can still read code yet cannot push; developers can still push normal branches.
7. Also test PRs to the protected branch: developers without merge permission cannot merge; release personnel can merge once checks pass.
8. Save the root-cause report, changes made, and before/after results.

### Result Report Template

~~~text
Workspace / Project / Repository: ...
Repository visibility: Private
Tested role: V0 / V1 / V2 / V3 / V4 / V5 / V6
Tester's groups: ...
Direct repository permission: ...
Project/group permission: ...
Relevant branch restrictions / merge checks: ...
Tested operation: ...
Expected: Allowed / Denied
Actual: Allowed / Denied / NOT RUN / BLOCKED
Status: PASS / FAIL / NOT RUN / BLOCKED
Secret-redacted evidence: ...
Root cause of discrepancy: ...
Adjusted at level: Workspace / Project / Repository / Branch
Retest result: ...
Verifier and timestamp: ...
~~~

### Completion Criteria

| Criterion | Met When |
| --- | --- |
| **Permission map** | Identified at least one direct permission, one group/project permission, and distinguished the two sources. |
| **Role matrix** | Recorded expected/actual for access, push, admin, and merge; never substituted guesses for evidence. |
| **Negative tests** | Tested denied actions in lab repo without attempting writes on live systems. |
| **Branch & PR** | Distinguished Write from protected-branch push/merge rights; recorded merge check mode. |
| **Diagnostics** | Identified root cause of over- or under-privileging rather than randomly toggling dropdowns. |
| **Post-check** | Recorded retest results after changes and identified who holds authority to remediate. |
| **Safety** | Never shared credentials or altered production project/repo permissions. |

## 14. Key Takeaways

- Effective permissions must be **observed using the exact identity, repository, branch, and operation under test**.
- **Repository Read/Write/Admin** differs from **Project Read/Write/Create/Admin**; project permissions can apply broadly across every repo in the project.
- A member may receive permissions **via groups, directly, or inherited from a project**. Removing one grant does not guarantee closing every access path.
- **Write** permits pushing to valid branches; **branch restrictions** and **merge checks** govern additional conditions for pushing/merging PRs.
- **Personal SSH keys**, **repository access keys**, **API/access tokens**, and user account rights represent distinct identities/scopes when measuring permissions.
- An **Expected → Actual → PASS/FAIL** matrix with secret-redacted evidence helps teams catch over-privileging, enforce least privilege, and maintain safe code review workflows.

## Official References

- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/)
- [Atlassian — Organize groups for your repositories](https://support.atlassian.com/bitbucket-cloud/docs/organize-groups-for-your-repositories/)
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Atlassian — Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian — Pull request and merge settings](https://support.atlassian.com/bitbucket-cloud/docs/pull-request-and-merge-settings/)
- [Atlassian — Difference between Repository, Project and Workspace Access keys](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-repository-project-and-workspace-access-keys/)
- [Atlassian — Repository-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/repository-access-token-permissions/)
