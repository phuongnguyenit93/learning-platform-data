# Checking Inherited and Direct Permissions in Bitbucket

## Learning Objectives

After this lesson, learners can:

1. Distinguish between **inherited permissions** from a broader scope and **direct permissions** granted to a user or group at a specific scope.
2. Trace an account's permission sources across **workspace, project, and repository** in Bitbucket Cloud.
3. Explain why **effective permission** can be higher than the permission displayed on a single configuration row.
4. Perform evidence-backed checks for **Read, Write, Create, and Admin** permissions, as well as specific constraints on branches, pull requests, and CI/CD workflows.
5. Propose fixes for over-privileged access, verify revocation, and avoid disrupting Git collaboration, code review, Bitbucket Pipelines, webhooks, and runners.

This lesson belongs to the **Authorization** chapter of the **COLLABORATION_BITBUCKET** module. When organizing team development on Bitbucket, merely knowing who appears in the member list is insufficient: administrators must trace **every permission path** leading to a repository and verify which actions the user is genuinely allowed to perform.

> **Scope:** Examples use **Bitbucket Cloud**, private repositories, and user/group configurations. Bitbucket Data Center, organizations with custom identity management, and different product plans may differ in UI, roles, or enforcement capabilities. This lesson demonstrates verifiable permission investigation; do not assume all accounts have permission to view/edit settings. Test only on authorized resources using authorized identities.

## 1. Nature of Inherited and Direct Permissions

A repository in Bitbucket Cloud belongs to a **workspace** and sits inside a **project**. A user can be granted permissions through multiple paths:

- Being a member of one or more **groups** granted permissions.
- Being granted permissions at the **project**, which then apply to repositories in that project.
- Being granted permissions **directly at the repository** for their account.
- Holding permissions from **workspace** configuration or administrative roles applied at the relevant scope.
- Using an **automated identity** (token, SSH access key, integrated app) with its own permission scope, which must be evaluated independently of user accounts.

### 1.1. Two Ways Permissions Are Granted

**Inherited permission** is a parent-level permission applied to child resources through Bitbucket's supported mechanisms. For example, the `commerce-dev` group is granted **Write** on project `COMMERCE`; group members may have Write permission on repositories in that project even without an individual permission row at each repository.

**Direct/explicit permission** is a permission record granted to a user or group right at the scope being inspected. For example, account `lan.dev` is granted **Admin** directly on repository `checkout-api`.

**Effective permission** is the result after Bitbucket evaluates the relevant permission sources. In Bitbucket Cloud's user repository permission model, the key principle is that **the highest permission level granted across applicable sources determines effective permission**, rather than “more specific scope always wins.”

Specifically:

> If a user has **Write** from a project yet is assigned **Read** directly on a repository in that project, they may still have **Write** on the repository. A separate Read entry is **not** a deny command against inherited Write permission.

The reference for this rule is the Atlassian staff explanation on project/repository inheritance and the project permissions management documentation at the end of this lesson.

### 1.2. Visual Example

```mermaid
flowchart TB
    W["Workspace: acme-engineering"] --> P["Project: COMMERCE<br/>commerce-dev = Write"]
    P --> R1["Repository: checkout-api"]
    P --> R2["Repository: catalog-api"]
    U["Account: lan.dev<br/>in commerce-dev"] --> G["Group commerce-dev"]
    G --> P
    U -. "Direct Read" .-> R1
    R1 --> E1["Effective permission: Write"]
    R2 --> E2["Effective permission: Write"]
```

On `checkout-api`, there are two permission paths for `lan.dev`:

1. `lan.dev` → group `commerce-dev` → project `COMMERCE` (Write) → repository `checkout-api`.
2. `lan.dev` → repository `checkout-api` (direct Read).

When evaluating repository permissions, **Write** remains the higher applicable level. If the goal is for the account to have Read-only access in `checkout-api`, you must modify the **Write grant source** and assess the impact on other repositories.

## 2. Permission Levels and Scopes to Cross-Check

Do not lump every permission type into one generic table. Permissions for **projects**, **repositories**, **branches**, and **API tokens** serve different purposes.

### 2.1. Project Permissions

According to Bitbucket Cloud documentation on project permissions, a project has four levels ordered from lowest to highest:

| Project Level | Primary Capability | Effect on Repositories in the Project |
| --- | --- | --- |
| **Read** | Read contents within the granted project scope | Grants read access to repositories in the project. |
| **Write** | Read and contribute contents | Grants write access to repositories in the project, subject to branch restrictions. |
| **Create** | Create new repositories in the project | Includes Write and Read for repositories in the project. |
| **Admin** | Administer the project and its repositories | Includes lower levels and corresponding administrative capabilities. |

Project permissions apply to existing and new repositories in that project. Someone who is solely a **repository admin** can see inherited permissions from the project in the UI but cannot arbitrarily modify project permissions: changes must be made by someone with permissions at the **project** level.

**Note:** `Create` is a distinct level in **project** management; do not assume a standalone repository has an identical `Create` permission button. Also do not confuse repo creation permission with Git branch creation capability.

### 2.2. Repository Permissions

| Repository Level | Typical Operations | Things to Keep in Mind |
| --- | --- | --- |
| **Read** | View/clone/fetch contents of private repositories when granted | Does not inherently allow pushing; does not mean access to every linked system. |
| **Write** | Contribute code, push to permitted branches | May still be prevented by branch restrictions from pushing/merging to `main`. |
| **Admin** | Administer repository settings and access within supported scope | High privilege; can impact security configuration and repository lifecycle. |

For example, `checkout-api` belongs to project `COMMERCE`. The project may grant **Read** to group `commerce-observers`; the repository may grant **Write** directly to an engineer who needs to fix a bug specifically in this repo. In that case, the engineer has Write on `checkout-api` and only Read on other repos in the project, assuming no higher permission source exists.

### 2.3. Workspace Groups and Managed Identities

**User groups** provide centralized membership management. A person can belong to multiple groups, such as `commerce-developers`, `oncall-maintainers`, and `security-auditors`. Each group can be granted different permissions at projects/repositories.

Distinguish clearly:

- **Workspace member:** an identity managed by the organization/administrator; cannot automatically be assumed to have Write on every private repo.
- **Group member:** receives permissions assigned to the group at relevant scopes.
- **Group's default repository access:** some group settings specify default repository permissions; repository-specific overrides can exist independently of later default changes.
- **Inherited project permissions:** applied at project scope to repos in the project; must not be treated as repository permission rows that can be arbitrarily downgraded.
- **Directly granted users:** accounts with explicit entries at the project or repository, not necessarily belonging to a maintainer group.

If the organization manages groups via Atlassian Administration or an enterprise identity system, identify the **actual source of membership authority**. Removing someone from a group in the wrong management plane may fail to change permissions as intended.

### 2.4. Branch Restrictions, Merge Checks, and Deployment Permissions

Read/Write/Admin levels describe **baseline repository** permissions. A specific change is also governed by additional control layers:

| Control Layer | Verification Question |
| --- | --- |
| **Branch restrictions** | Can someone with Write push/merge on `main` or that branch pattern? |
| **Merge checks** | Must the PR meet review, task, and build result conditions before merging? Is it truly blocked or only warned? |
| **Default reviewers / code review** | Who is suggested for review? Is there an independent approval mechanism? |
| **Pipelines/deployment permissions** | Who can edit the pipeline, use secrets, or trigger deployments to sensitive environments? |
| **Webhook / runner / external CI** | Which automated identities can read code, run commands, or receive events? |

Having Write does not mean being able to push directly to every branch, merge PRs regardless of policy, or deploy to production. Conversely, an access path via a token/runner may persist even after a user account's repository permissions are removed.

## 3. Computing Effective Permissions: Multi-Source Examples

In the table below, assume each person has only the listed permission sources and we are checking **baseline permissions on private repositories**, before applying branch restrictions.

| User | Project/Group Permissions | Direct Repository Permissions | Effective Permission on Repo |
| --- | --- | --- | --- |
| **An** | Group `commerce-readers`: Project Read | None | **Read** |
| **Binh** | Group `commerce-dev`: Project Write | Repo Read | **Write** |
| **Chi** | Group `commerce-readers`: Project Read | Repo Admin | **Admin** |
| **Dung** | Project Read | Repo Write for `checkout-api` | **Write** on `checkout-api`; potentially Read-only on other repos |
| **Ha** | Two groups: Project Read and Project Write | None | **Write** |
| **Minh** | No identified permission source | None | **No evidence of private repo access** |

### 3.1. Scenario A — Repo Read Does Not Downgrade Project Write

`Binh` has Write inherited from the project. An administrator adds an individual Read entry on `checkout-api` intending to restrict Binh to read-only on this repo.

**Outcome:** The permission reduction goal **fails**, because Write from the project remains effective. To achieve Read, modify the Project Write permission of Binh or the group Binh belongs to, or adjust the repo/project boundary so the broader grant no longer applies. Then reassess other affected repos.

### 3.2. Scenario B — Local Escalation Is Valid

`Dung` has Project Read; he needs to fix `checkout-api` during a rollout. A maintainer grants Dung Repo Write on this repo.

**Outcome:** Dung can work in the additionally granted repo while his permission on other repos remains Read unless another Write source exists. This follows the **low level at project, elevated where needed** pattern.

### 3.3. Scenario C — Removing One Permission Does Not Mean Zero Access

`Chi` belongs to a group with Project Read and has direct Repo Admin. An administrator deletes Chi's Repo Admin grant.

**Outcome:** Chi can still read the repository via Project Read. If the goal is **complete revocation**, inspect groups, projects, workspace, and any other direct entries.

### 3.4. Scenario D — Elevated Access Can Come from an Overlooked Group

`Ha` belongs to `commerce-readers` (Read) and `release-operators` (Write). An investigator checks only the readers group and concludes Ha cannot push.

**Outcome:** Incorrect conclusion. You must list **every group** Ha belongs to and every scope where each group holds permissions.

## 4. Permission Tracing Diagram

When investigating permissions, draw or tabulate the edges:

```mermaid
flowchart TB
    U["User: ha.dev"] --> G1["Group: commerce-readers"]
    U --> G2["Group: release-operators"]
    U --> X["Direct grant at repository"]
    G1 --> P1["COMMERCE project<br/>Read"]
    G2 --> P2["COMMERCE project<br/>Write"]
    P1 --> R["checkout-api"]
    P2 --> R
    X --> R
    R --> E["Effective repo permission:<br/>highest applicable level"]
    E --> B["Branch restrictions / merge checks<br/>determine specific operations"]
```

Elements to record for each permission path:

- **Subject:** account, group, or integration identity.
- **Source:** Workspace User groups / Project permissions / Repository permissions or other scope.
- **Permission level:** Read, Write, Create, or Admin, accurate to the scope inspected.
- **Target:** which project, repository, branch, or environment.
- **Source administrator:** who has authority to modify that permission level.
- **Evidence and timestamp:** current configuration, authorized screenshots, test operation results.

**Do not apply a “take the permission at the nearest level” formula.** In Bitbucket Cloud, a user can hold multiple simultaneous grants; a lower permission does not automatically override a higher permission from another source.

## 5. Checking Permission Sources in the Bitbucket Cloud UI

Suppose you want to verify why account `binh.dev` can write to private repository `acme-engineering/checkout-api` in project `COMMERCE`.

### Step 1 — Confirm Resource and Identity

1. Log in with an account authorized to view relevant settings and open the **correct workspace**.
2. Confirm the project name, repository name, URL, and **Private** visibility.
3. Identify the target account via its organization-managed identifier rather than inferring from matching display names.
4. Record the timestamp of inspection; permissions may change during an investigation.

If the auditing account lacks permission to view required levels, coordinate with the corresponding administrator. Do not use someone else's credentials to gain extra visibility.

### Step 2 — Check Workspace Membership and Groups

In **Workspace settings**, locate **User directory**, **User groups**, or the equivalent member management section:

1. Search for `binh.dev`.
2. List **all groups** the account belongs to, without stopping at the first match.
3. For each group, record its workspace role and default repository permission settings if present.
4. If the UI offers **View access** or an equivalent feature, use it to cross-check groups and active permission sources.
5. Check whether the account belongs to an admin group or an operational task group.

Note: Repository access assigned to existing repositories by default group settings may be managed independently per repository. Editing a group's default today **does not prove** all older repositories changed permissions.

### Step 3 — Check Project Permissions

In project `COMMERCE`, open **Project settings → Project permissions** (menu names may vary):

1. Look for direct grants to account `binh.dev`, if any.
2. Look for each of Binh's groups in the project permissions list.
3. Note the **Read, Write, Create, or Admin** level and the grant source (user/group).
4. Mark this as a **project-level permission applied to repositories in the project**.
5. If changes are needed, perform them using an account with **project** administration permissions; a repo admin cannot directly edit these inherited entries.

Project permissions enable managing multiple repos under one policy; hence, a change at the project level can affect **every repository in the project**, including repos created later.

### Step 4 — Check Repository Permissions

Open `checkout-api` → **Repository settings → Repository permissions** or **User and group access** depending on the UI:

1. Inspect user entries granted directly to Binh.
2. Inspect Binh's groups assigned directly to the repository.
3. Identify permissions **inherited from project** shown separately; those entries must be modified at the project source.
4. Cross-check all existing sources, not just rows containing Binh's name.
5. Record the varying permission levels and determine the effective repo permission.

If an inherited row is uneditable in the repository screen, that is expected parent-level authorization behavior. **Do not create an extra Read row at the repo to “override” inherited Write**.

### Step 5 — Check Branches and Change Workflows

In branch protection, default reviewers, and merge checks settings (if available and viewable by the account):

- Check patterns matching `main` or the target branch.
- Identify push permissions, merge permissions, and the approval workflow.
- Cross-check required CI results; distinguish **blocking** conditions from **warning-only** conditions under the current plan/configuration.
- Check exceptions/bypass paths per organizational policy.

Having **Write** on a repo while being blocked from pushing to `main` is normal when using feature branches and PRs. Do not conclude the system miscalculated permissions simply because an action on a protected branch was denied.

### Step 6 — Conclude and Retain Evidence

Example audit record:

| Field | Illustrative Result |
| --- | --- |
| User | `binh.dev` |
| Repo | `acme-engineering / COMMERCE / checkout-api` |
| Granted via group | `commerce-dev` → Project Write |
| Direct grant | `binh.dev` → Repo Read |
| Effective repo permission | **Write** |
| Branch `main` rules | Merge only via PR after review and CI per policy |
| Conclusion | Direct Read **does not reduce** inherited Write |
| Authorized handler | Project admin of `COMMERCE` |

Do not store tokens, session cookies, SSH keys, or sensitive internal details in evidence; restrict access to audit records.

## 6. Using Practical Operations to Verify Permissions

The UI is a source of configuration evidence, but verification **in the right context** is required when analyzing an authorization bug or incident.

### 6.1. Checking Git Read Access

On the **target user's machine** or using an authorized test identity, target the exact repo remote:

```bash
git remote -v
git ls-remote origin
```

A successful `git ls-remote origin` shows the current credential can read remote refs. However, confirm:

- The `origin` URL matches the workspace/repository being checked.
- The SSH key, HTTPS credential, or token belongs to the **exact identity** under evaluation.
- If the repository is Public, read ability does not prove Read was granted for a private repo.

If the command fails, check network, URL, identity, and permissions in turn; an authentication error alone does not prove missing authorization.

### 6.2. Non-Destructive Write Verification

Only on a **sandbox repository** and a team-permitted test branch, the user can run:

```bash
git switch -c test/permission-audit
```

Create a `permission-audit.md` file with a harmless note using a text editor, then:

```bash
git add permission-audit.md
git diff --cached
git commit -m "docs: verify permitted write access"
git push -u origin test/permission-audit
```

The illustrative commands assume the file was created and Git identity is configured properly. Inspect the branch and commit on Bitbucket using the target account itself. Do not push to `main` when protected; do not use `--force` to bypass errors.

If branch creation is not permitted or the repo holds production data, **do not expand permissions just to test**. Use evidence from the permission screens combined with read verification, and document that write access was not empirically tested.

### 6.3. Independent Review/Merge Verification

If the objective is evaluating PR merge permissions, create a test PR in a sandbox and observe:

1. Whether the user can create a PR from an authorized branch.
2. Whether merge checks require reviewers, test statuses, or unresolved tasks.
3. Whether the merge button is blocked or only shows a warning, per repo plan/config.
4. Whether any valid bypass path is granted to the account.

**Do not perform an actual merge** if the test only aims to check permission visibility and merging is not authorized. For branch restrictions and merge checks, avoid inferring simply from repository role names.

### 6.4. Pipeline Read Access Is Not Deployment Permission

A developer with Write may trigger a pipeline when pushing an appropriate branch; permission to read logs, edit secured variables, and deploy to staging/production also depends on Pipelines settings, environments, and execution identities. When auditing CI/CD permissions, run a separate checklist for repository, pipeline, secrets, runners, and deployment permissions rather than assuming repo permissions explain everything.

## 7. Incident Investigation Procedure: “I Removed Permissions Yet the User Still Has Access”

Suppose an administrator removes account `chi.dev` from the **direct users** list of `checkout-api`. Chi still clones the repo successfully.

### Common Causes

| Possibility | Evidence to Check | Appropriate Action |
| --- | --- | --- |
| Chi still belongs to a group granted at project level | Membership list and Project permissions | Remove the grant source at project or adjust group per approved scope. |
| Chi belongs to a second group with higher privileges | List of all groups for the account | Audit operational/admin groups too, not just development groups. |
| Repository has another direct permission record | User/group Repository permissions | Remove or adjust the redundant record. |
| Chi holds an administrative role at a broader scope | Workspace/project permissions and identity admin policies | Coordinate with higher-level authorized administrators. |
| Local clone still holds previously fetched code | New remote permissions and usage history | Distinguish **code already on disk** from ability to fetch updates post-revocation. |
| Repo is Public | Repository visibility | Re-evaluate privacy level and policy approval. |
| An integration key/token has independent permissions | Inventory of access keys, tokens, and integration logs | Revoke/rotate credentials within authorized scope. |
| Tester is using a different credential | SSH agent, HTTPS credential manager, Git remote | Verify the actual authenticating identity. |

### Handling Steps

1. **Confirm the symptom:** which repo, which operation, which account/credential, and at what timestamp did access still succeed?
2. **Separate previously copied data from new access:** Revoking Git permissions cannot delete local clones or artifacts downloaded earlier.
3. **List all grant sources** across workspace, groups, projects, repositories, and related automated identities.
4. **Eliminate the cause at the source**, not just by deleting a lower-privileged row.
5. **Re-verify using the target credential**, not by substituting an admin token.
6. **Document the change** and notify service owners and CI/CD owners if permissions were used by automated tasks.

> **Key point:** Removing a member from a project does not automatically remove them from the workspace or remove permissions granted independently at repositories. To revoke all permissions, check every layer.

## 8. Fixing Over-Privileged Access Under Least Privilege

### 8.1. Start from the Desired Permission Model

For example, the team needs:

| Subject | Project COMMERCE | Repo checkout-api | Repo catalog-api |
| --- | --- | --- | --- |
| `commerce-observers` | Read | Inherited Read | Inherited Read |
| `checkout-devs` | Read | Additional Write granted | Inherited Read |
| `catalog-devs` | Read | Inherited Read | Additional Write granted |
| `commerce-project-admins` | Admin | Inherited Admin | Inherited Admin |

This model restricts **Write** permission strictly to the repo each team contributes to. If `checkout-devs` is given **Project Write**, that group may get Write on `catalog-api` too; adding Repo Read on `catalog-api` **does not reduce** that permission.

### 8.2. Controlled Remediation Plan

1. Identify current permissions and desired permissions for each group/person.
2. Identify the **source** level creating excessive permissions.
3. Assess impact scope: changing Project Write to Read can reduce permissions across all repos in the project.
4. List groups/users needing **supplemental per-repo permissions** before or simultaneously with downgrading project permissions, avoiding disruption to legitimate work.
5. Have an authorized administrator apply changes at the appropriate level.
6. Re-verify effective permissions and key operations (read, push feature branch, review/merge, CI/CD where relevant).
7. Record the approver, justification, before/after changes, and next review date.

Do not assign broad Admin simply because of a push or pipeline failure. Determine whether the error stems from authentication, repository permissions, branch restrictions, or automated credentials before altering policy.

### 8.3. Adjust in Groups/Projects or at Repositories?

| Need | Preferred Scope |
| --- | --- |
| All repos in project require the same access level | **Project permissions** for the appropriate group. |
| One repo needs elevated access for a dedicated team | Supplemental **Repository permissions**. |
| Need to reduce access on one repo while project grants higher | **Adjust project/group permissions or scope structure**, instead of relying on Repo Read to downgrade. |
| Someone joins or leaves a team | **Membership** at the group authority, then audit direct grants. |
| Restrict push/merge on `main` | **Branch restrictions/merge checks**, not merely repository Read/Write. |
| Automated CI needs to read code | **Integration identity/token/SSH key**, granted minimal scope and managed lifecycle. |

## 9. Misconceptions to Avoid

**“Granting direct Read on a repo always overrides Project Write.”** False for the repository permission inheritance principle described in Bitbucket Cloud docs; effective permission can be the highest among granted levels.

**“I removed direct access so the user lost all permissions.”** Not necessarily; the member may still have grants via groups, projects, or other admin scopes.

**“Someone not in the direct users list has no permissions.”** False; groups and inherited permissions are two sources that must be checked.

**“Workspace members have write access to all repos.”** Cannot be inferred; actual permissions on private repos must be checked.

**“Someone with Write can definitely push to `main`.”** Not necessarily; branch restrictions can block pushes/merges on that branch.

**“The API reports Write permission so I know exactly where Write was granted.”** No. Some APIs return **effective permissions** without fully distinguishing explicit and inherited sources; finding the cause requires reading grant configurations at each source.

**“Removing a user guarantees CI tokens using that account stop working.”** Inspect credential type and actual owner, as access keys/tokens/apps have independent scopes and lifecycles; do not infer from personal UI permissions.

**“Adding Deny or None to a group blocks every other permission source.”** Must not be assumed. “None” in default group settings has scope-specific semantics, not a universal deny rule across all levels. Verify the behavior of the active permissions and revoke at the **grant source**.

## 10. Case Study: Discovering Out-of-Scope Write Permissions

### Context

Workspace `acme-engineering` contains project `COMMERCE` with two private repositories:

- `checkout-api`: owned by the Checkout team.
- `catalog-api`: owned by the Catalog team.

Account `lan.dev` belongs to `checkout-devs`. The company wants Lan to have Write on `checkout-api` and Read-only on `catalog-api`. However, `checkout-devs` currently has **Project Write** on `COMMERCE`. A repo admin added `lan.dev = Read` on `catalog-api` thinking access was now restricted.

### Permission Analysis

| Source | Value | Applies to `catalog-api`? |
| --- | --- | --- |
| Group `checkout-devs` on Project COMMERCE | Write | Yes |
| User `lan.dev` on repo catalog-api | Read | Yes |
| Effective repo permission | **Write** | Lan still has write capability unless constrained by branch rules |

### Remediation

1. Service owners confirm the target is Checkout Write, Catalog Read.
2. Project admin downgrades `checkout-devs` from Project Write to Project Read after assessing impact on all repos in the project.
3. Repo admin grants **Write** to `checkout-devs` **on repo `checkout-api`**.
4. Remove the individual Read record on `catalog-api` if unneeded and already covered by the group.
5. Verify Lan can read both repos, has Write only on `checkout-api` (within permitted branches), and cannot push to a test branch of `catalog-api`. On real repos, perform approved non-destructive checks.
6. Audit open PRs and CI/CD jobs impacted by changing Project Write → Read.
7. Update the permission matrix and change log.

**Desired outcome:** No broad Write grant remains for the Checkout team at the project level; Checkout code contribution needs continue to be satisfied by repo-specific permissions.

## 11. Practical Exercise

**Lab context:** Test workspace `devops-lab` has project `PAYMENTS` and two private repositories `payment-api`, `payment-docs`. Groups `payments-developers` and `payments-auditors` are test identities authorized for management within the lab scope.

### Part A — Build the Permission Matrix

Assume the initial configuration:

| Grant Source | Permission |
| --- | --- |
| `payments-developers` on Project PAYMENTS | Write |
| `payments-auditors` on Project PAYMENTS | Read |
| `user-a` in payments-developers | Group member |
| `user-b` in payments-auditors | Group member |
| `user-b` granted directly on payment-api | Admin |
| `user-a` granted directly on payment-docs | Read |

Tasks:

1. Determine effective permissions of `user-a` and `user-b` on **both repositories**.
2. Explain why `user-a` is not automatically downgraded from Write to Read on `payment-docs`.
3. Point out the grant source giving `user-b` Admin on `payment-api`.
4. Propose a model so developers have **Write on payment-api but only Read on payment-docs**.

### Part B — Gather UI Evidence (If Authorized)

1. Record the workspace, project, and repositories under review.
2. Under Workspace settings, list memberships of `user-a` and `user-b`.
3. Under Project permissions, record the grants for both groups.
4. Under Repository permissions, record direct grants and permissions shown as inherited.
5. Cross-check conclusions from Part A and save screenshots or config records with sensitive information redacted.
6. Inspect branch restrictions on `main` to explain why Write permission does not guarantee pushing to the main branch.

If lacking configuration permissions, simulate only via the matrix and describe the steps you would ask an authorized administrator to perform. Do not create or modify organizational resources without authorization.

### Part C — Post-Adjustment Verification

In the sandbox and as approved:

1. Downgrade `payments-developers` at the project from Write to Read.
2. Grant Write to that group specifically on repo `payment-api`.
3. Recalculate before/after effective permissions.
4. Verify remote read capability via `git ls-remote origin` for the exact identity and exact URL.
5. If permitted, create/push a test branch on `payment-api`; do not perform destructive actions to test loss of access on `payment-docs`.
6. Document relevant branch restrictions, merge checks, and pipeline results.

### Completion Criteria

| Criterion | Met When |
| --- | --- |
| Identifying permission sources | Table covers memberships, project, repo direct grants, and related permissions. |
| Computing effective permissions | Does not confuse direct Read with a command downgrading Project Write. |
| Distinguishing scopes | Knows Project Create differs from Repo Write; knows branches/deployments have separate policies. |
| Proposing permission fixes | Follows principle of low grant at project and supplemental grants per needed repo. |
| Verification | UI evidence / Git checks run with exact identity, with test boundaries clearly documented. |
| Security | No admin tokens in logs, no shared credentials, no force-pushing or disabling controls. |

## 12. Self-Check Questions

**1. How do inherited permissions differ from direct permissions?**  
Inherited permissions come from a broader scope like a project or a granted group; direct permissions are recorded specifically for a target at the scope being inspected. Both can jointly impact effective permissions.

**2. If a project grants Write and a repo grants Read to the same person, what is the effective repo permission?**  
Typically **Write** under the Bitbucket Cloud permission model discussed, because the higher permission remains granted from the project. Repo Read does not automatically downgrade it.

**3. Why might removing a person's Repo Admin still allow them to clone?**  
Because they may still have Project Read or permissions from another group; all grant paths must be checked.

**4. What can someone with Project Create do beyond Project Write?**  
They have permission to create repositories in the project within supported scope, alongside the included Write/Read permissions.

**5. Why should you not check only the row with the username in Repository permissions?**  
Because permissions can originate from groups, projects, or broader administrative roles; a single row does not reflect total effective permissions.

**6. Does Write permission guarantee merging into `main`?**  
No. Branch restrictions, merge checks, and PR policies can restrict pushing/merging on the main branch.

**7. If an API returns effective permissions, is inspecting grant lists still necessary?**  
Yes. An effective-permission API may not identify the **grant source**; to reduce or revoke access, you must locate the exact grant record.

**8. When revoking permissions, why must tokens, access keys, and runners be checked?**  
Because automated identities may continue accessing code or triggering CI/CD per their own configurations and are not necessarily affected the same way as user permissions.

**9. Why can existing Git clones not be revoked by removing Read?**  
Removing permissions only blocks or alters new access; previously downloaded copies of the data may still remain on machines or in artifacts.

## Official References

The following pages help verify terminology and configuration paths for your Bitbucket Cloud version:

1. [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Project Read, Write, Create, Admin permissions and inherited permissions.
2. [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/) — Read, Write, Admin permissions and repo-level access management.
3. [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — User groups and group repository access.
4. [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/) — Rules restricting operations on branches.
5. [Bitbucket Cloud REST API — Repository permissions](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/) — Effective permissions API, not guaranteed to fully distinguish explicit/inherited sources.
6. [Atlassian Community: Project permissions versus repository permissions](https://community.atlassian.com/forums/Bitbucket-questions/Is-one-able-to-override-project-permissions-at-the-repo-level/qaq-p/2845838) — Explanation from Atlassian staff confirming **higher permission levels remain in effect**, even when a repo is assigned a lower level.

## Summary

Checking Bitbucket permissions must progress from **identities and groups**, through **workspace/project**, to **repository**, and then evaluate **branch restrictions, merge checks, and DevOps integration permissions**. Repo permissions can come from multiple sources, and a lower direct grant does not automatically negate a higher inherited grant. To reduce permissions accurately, find the source creating the elevated access, change it at the right level, check impacts on other repos, and verify with the actual identity. A satisfactory check must answer three questions: **who has access, where does the permission come from, and which operations are actually permitted?**
