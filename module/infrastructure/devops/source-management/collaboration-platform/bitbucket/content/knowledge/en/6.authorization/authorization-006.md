# Designing Permissions for External Collaborators

## Lesson Objectives

In the **Authorization** chapter of the **COLLABORATION_BITBUCKET** module, an organization may need to invite consultants, contractors, testing agencies, integration teams, or development partners to work together on Bitbucket. They may need to view source code, edit a few repositories, or participate in pull requests, without needing administrative rights over the entire workspace.

This lesson guides designing and managing **Bitbucket Cloud access permissions for external collaborators** within a team workflow involving Git repositories, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and releases. The focus is on **least privilege, resource boundaries, approval evidence, and revocability**.

After this lesson, learners can:

1. Distinguish **workspace membership**, **project permissions**, **repository permissions**, **groups**, and **branch/merge permissions**.
2. Translate collaboration needs into a **Read, Write, Admin** permission matrix and decide whether project-level **Create** permission is needed.
3. Design groups or direct grants to expose only authorized repositories, avoiding over-granting via project/default groups.
4. Establish procedures for inviting, verifying identities, testing permissions, monitoring, and revoking collaborators.
5. Analyze risks from Git clones/forks, CI/CD, Pipelines secrets, tokens, and inherited permissions, then apply appropriate branch restrictions and code reviews.

> **Scope:** Examples use **Bitbucket Cloud** (https://bitbucket.org). Bitbucket Data Center has a different management model. All company names, accounts, emails, and repositories are fictional. Button labels may vary by UI or how the workspace is managed in Atlassian Administration; match the corresponding function. Never grant live permissions to outsiders without confirmation from data owners and administrators.

## 1. Who Are External Collaborators?

**External collaborators** are individuals outside the organization's core operations staff who are invited to work on a specific source code scope, for example:

- **Implementation contractor:** edits `frontend-portal` and submits pull requests for 8 weeks.
- **Security specialist:** reads `auth-service` and reviews PRs for 5 days.
- **Outsourced QA team:** reads code or test results across two repositories during an acceptance phase.
- **Integration partner:** needs to view SDKs and sample examples, with no reason to access internal backend repos.
- **Vendor CI system:** needs to clone one repository using a dedicated machine identity, rather than sharing human accounts.

In Bitbucket Cloud, **“external collaborator” is not automatically a separate built-in role** equivalent to Guest/Visitor. When granted access, they use an individual **Atlassian account** and receive permissions via Bitbucket's user/group/project/repository mechanisms. Identifying who is “external” is the responsibility of the organization's authorization workflow.

Separate three questions:

1. **Who is logging in?** The collaborator's personal Atlassian account, an SSO flow if enforced by the organization, or an automation identity.
2. **Which resources are they permitted to access?** Specific projects/repositories, granted either directly or via groups.
3. **What operations can they perform?** Read, Write, Admin, repo creation, branch push/merge rights, and API operations if using tokens.

Someone can log into Bitbucket successfully without seeing a private repository. Conversely, receiving **Read** on a private repository means being able to read or clone its contents: this policy must be treated as **granting actual source code access**, not merely partial UI viewing.

## 2. Understanding Permission Layers in Bitbucket Cloud

### 2.1. Repository-Level Permissions

According to Atlassian, a private repository can grant a **user** or **group** one of three levels:

| Level | What It Allows | What Should Not Be Inferred |
| --- | --- | --- |
| **Read** | View and clone code; fork if policy permits; view permitted contents | Cannot push code to the upstream repository; **does not** mean data cannot be copied |
| **Write** | Read plus contribute/push code within limits allowed by branch policies | Does not automatically grant permission to edit repository settings, branch restrictions, or bypass merge policies |
| **Admin** | Manage repository settings, permissions, configurations, and administrative actions, including deleting the repository | Should not be granted just to help a collaborator create a branch or open a PR |

**Appropriate default pattern:** **Read** for collaborators who only evaluate code; consider **Write** if code edits are needed, while restricting integration branches; **Admin** must be an explicitly approved exception.

**Public** repositories allow anyone to read public code, including uninvited users. Assigning Read to a collaborator has no effect on keeping code confidential if the repository remains public. For internal projects, verify **Private** status before granting access.

### 2.2. Project-Level Permissions Have Broader Scope

Bitbucket Cloud supports granting **project** permissions; these apply to **all current and future repositories in the project**. The four project permission levels in ascending order:

| Project Level | Meaning |
| --- | --- |
| **Read** | Read repositories in the project |
| **Write** | Read and write repositories in the project |
| **Create** | Write permission plus creating new repositories in the project |
| **Admin** | Full administration of the project and its repositories |

For example, project `BACKEND` has `orders-api`, `billing-api`, and `identity-service`. If a contractor is only allowed to edit `orders-api` yet an admin grants **Project Write**, that contractor can write to all three repositories. In this case, **Repository Write solely on `orders-api`** is the accurate choice.

Key points to remember:

- **Project permissions inherit** down to repositories; a repository admin can **view but not edit** inherited project permissions from the Repository permissions page.
- **Removing a project permission does not automatically remove all other permissions** if the user still receives access from a workspace group or direct repository grant.
- **Project Create** is not a shortcut for “allowing branch creation”; it permits creating **new repositories** and entails Write access across the project.

### 2.3. Workspace Groups and Default Access

Workspaces have user groups (*User groups*). Groups help grant or revoke multiple people with the same role, but can also cause permission leakage if administrators fail to check **default repository access**.

| Group Configuration | Consequence to Check |
| --- | --- |
| **Default repository access = Read/Write/Admin** | Can apply the corresponding permission to new repositories or selected repositories per admin actions |
| **Default repository access = None / No access** | Does not automatically grant source code access through this group; permissions can be added on target repositories |
| **Workspace: Administer workspace** | Very broad workspace and repository administration rights; unsuitable by default for collaborators |
| **Project permissions** | Group granted at project propagates across all repositories of the project |
| **Repository permissions** | Grants strictly to the needed repository, convenient for scoped revocation |

**Implementation recommendation:** If multiple collaborators from the same partner share the same scope, create a group like `ext-vendor-alpha-orders` with **default repository access = None** and grant that group permission solely on `orders-api`. If only one person has a short task, granting directly at the repository is also reasonable provided expiration is tracked and other permission sources are checked.

Note that the Group UI may distinguish **default permissions for newly created repositories** from **permissions for existing repositories**. A change on the group page does not necessarily overwrite exceptions configured at repositories. After any change, inspect **effective permissions on target and out-of-scope repositories**.

### 2.4. Branch Restrictions and Merge Checks Are a Separate Layer

**Write** permission enables code contribution, yet can be constrained by **Branch restrictions**: who can push, who can merge via pull request, and which branches are locked. **Merge checks** add requirements for reviews, build statuses, tasks, and approval counts.

~~~mermaid
flowchart TD
    A["Collaborator's Atlassian Identity"] --> B["Workspace membership / group"]
    B --> C["Project permissions (if granted)"]
    B --> D["Repository permissions (direct / via group)"]
    C --> E["Effective permission at target repository"]
    D --> E
    E --> F{"Required operation?"}
    F -->|Read / clone| G["Requires Read"]
    F -->|Push / merge| H["Requires Write and passing branch restrictions"]
    H --> I["Appropriate PR, review, merge checks"]
~~~

The diagram shows the **permission sources to inventory**, not Bitbucket's complete internal calculation algorithm. For users in multiple groups or with inherited access, do not guess by looking at a single row; verify in practice on the permissions pages and with a test account.

## 3. Designing Permissions from Job Requirements

Before opening the permissions UI, draft a clear request form.

| Required Information | Questions to Answer |
| --- | --- |
| **Identity** | Full name, which Atlassian email will be used? Who confirms the invitee truly represents the partner? |
| **Vendor and internal owner** | Which supplier does the collaborator belong to? Who approves and conducts periodic reviews? |
| **Duration** | Start date, end date, re-review date; how are renewals handled? |
| **Resources** | Workspace, project, and exact **list of specific repositories**? |
| **Tasks** | Read-only, PR review, branch/commit creation, opening PRs, or merging? |
| **Code classification** | Does it contain customer data, secrets, internal models, licenses, or contractual obligations? |
| **Integrations** | Does it require Pipelines, runners, webhooks, packages, deploy environments, bots, or API tokens? |
| **Approvals** | Have code owners, administrators, and security/legal (if needed) approved the scope? |

Then choose the **lowest** permission level matching that exact scope.

### 3.1. Sample Permission Matrix

Suppose private workspace `team-platform` has four repositories:

- `web-portal`: customer UI;
- `orders-api`: order processing service;
- `identity-service`: internal authentication, high sensitivity;
- `infra-deploy`: release/infrastructure configs.

| Role | web-portal | orders-api | identity-service | infra-deploy | Working Method |
| --- | --- | --- | --- | --- | --- |
| **Vendor UI developer** | **Write** | No access | No access | No access | Branch `vendor/*` → PR, internal merge |
| **External API reviewer** | No access | **Read** | No access | No access | Read and comment on relevant PRs |
| **External QA** | **Read** | **Read** if testing needs code | No access | No access | View source/tests; no push |
| **Internal maintainer** | **Admin/Write** per duty | **Admin/Write** | Per ownership | Per ownership | Review, configure branch protection, merge |
| **Build automation** | Token scoped strictly to repo and needed scopes | Separate token if needed | No access | No access | Checkout/test with centrally managed secrets |

**Do not** grant Project Write if the project also contains `identity-service` or `infra-deploy` that collaborators must not view. **Do not** add collaborators to an internal `developers` group with broad default permissions merely as a quick invitation shortcut.

### 3.2. Deciding Between Group or Direct Grant

| Situation | Appropriate Management Option |
| --- | --- |
| One specialist evaluating one repository for 3 days | Direct **User-level Read** on the target repo, logging expiration in the access ticket |
| Five contractors editing one repo for 2 months | **Dedicated group** with default None, granting **Write** only on that repo |
| External team must read **all repos** in an approved project | **Project Read** after verifying even newly created repos in the project fall within contract scope |
| Team needs to edit two repos across two projects | Two **repository-level Write** grants or a group attached solely to those two repos; avoid overly broad Project Write |
| Partner only needs REST API read access to one repo's status | Consider a **repository access token** with required scopes, managed separately from user permissions |

**Never treat service tokens as shared human accounts.** Automation tokens/SSH keys must have an operational owner, scope, expiration date, and dedicated secret storage. Contractors must use their own Atlassian accounts so actions remain traceable.

## 4. Controlled Permission Granting Process

### 4.1. Step 1 — Verify Identity and Request

1. Receive request from the **internal owner**; confirm the repo list and concrete objectives.
2. Verify the invitee's Atlassian email through an approved internal/partner channel. Do not rely on display names or unverified incoming email addresses.
3. Determine start and end dates; record the person responsible for revocation.
4. Check **NDAs/security terms** and data restrictions if required by the organization.
5. Verify the repo is **Private** and no secrets/keys were carelessly committed to Git. Because Read allows cloning, grant it only when the repo owner accepts that the external party can hold a copy of the code.

If the outsider only needs to know API behavior, consider sharing **sanitized documentation, public SDKs, or test fixtures** instead of read access to an entire sensitive repository.

### 4.2. Step 2 — Check Workspace Invitation Policies

In Bitbucket Cloud:

1. Workspace admin opens **Settings → Workspace settings → Access management → Access controls**.
2. Under **Invite permissions**, select the appropriate option, e.g., **Admins only** so administrators are responsible for inviting members.
3. Select **Update** to save and re-verify the setting.

Do not confuse **Invite permissions** with **repository permissions**: permission to invite someone into a workspace does not mean that person can read all repositories.

**Notable detail about domains:** Atlassian notes that email domain restrictions apply to invitations by **All members**, whereas when **Admins only** is selected, workspace admins can still invite users from other domains. Thus, **UI domain allowlists do not replace the admin's partner approval process**. If corporate policy requires domain allowlisting as a security control, add an identity approval and review process.

### 4.3. Step 3 — Create a Narrow Group or Prepare Direct Permissions

**Option A — Group for multiple people sharing scope:**

1. Workspace admin opens **Workspace settings → User groups**.
2. Select **Create group**; suggested name `ext-vendor-alpha-ui`.
3. Select **default repository access = None/No access** if the UI prompts for default access.
4. Do not enable **Administer workspace** or repository creation permissions on the group.
5. On repository `web-portal`, open **More actions (…) → Settings → Repository permissions**.
6. Add group `ext-vendor-alpha-ui` with **Write** solely for that repo.
7. Open an out-of-scope repository, e.g., `identity-service`, and confirm the group **has no permissions** there.

**Option B — One collaborator for one repository:**

1. Go to **Repository settings → Repository permissions** and locate the add user/group section if the UI permits.
2. Select the verified Atlassian account or email; grant **Read** or **Write** per the request ticket.
3. If the active flow requires adding the user at the workspace first, go to **Workspace settings → User groups → Add members**, invite the exact email, and then **assign target repository permissions**.
4. Verify the newly added person does not receive extra out-of-scope permissions from default groups or project-level access.

Atlassian documentation describes both **User groups** and repository permission flows. Button names/locations may vary between legacy workspaces and workspaces managed by Atlassian Administration; the guiding rule remains **checking specific resources after inviting**.

### 4.4. Step 4 — Use Project Permissions Only When Truly Needed

If the contract requires accessing an **entire project**, the project administrator can:

1. Open the project in the right workspace.
2. Select **More actions (…) → Settings → Project permissions**.
3. Select **Add users or groups**.
4. Choose the verified user/group and **Read** or **Write**.
5. Save and inspect the project's repository list, including repositories planned for future creation.

**Scope warning:** Project Read/Write applies to **all repos in the project, old and new**. To modify those inherited permissions, return to **Project permissions**; changing a repository entry does not necessarily nullify project permissions.

### 4.5. Step 5 — Check Invitation Status

If the invitee lacks a suitable Atlassian account, Bitbucket may send an email requiring account creation/sign-in before access works. Verify they **accepted the invitation with the exact account**. When the workspace uses Atlassian Administration or SSO, check how the organization manages users before considering access active.

Never share passwords, API tokens, SSH private keys, or internal personal accounts “for convenience.” External users should use organization-approved sign-in methods and enable MFA/2SV per policy.

## 5. Protecting Contribution Workflows: Write Does Not Mean Merge

Even when a collaborator has Write on `web-portal`, team workflows usually require **all changes to `main` to go through a PR**:

~~~text
Collaborator (Repo Write)
       │
       ├── git clone / create branch vendor/feature-123
       │
       ├── commit and push to permitted branch
       │
       └── open pull request → internal review
                                      │
                              run build / tests
                                      │
                                 merge checks
                                      │
                           maintainer with merge rights
                                      │
                                   main
~~~

### 5.1. Configuring Branch Restrictions

Repository admin goes to **More actions (…) → Settings → Branch restrictions**, chooses **Add a branch restriction**, and selects branches/patterns to protect, such as `main` and `release/*`.

Example design:

| Action | Branch `vendor/*` | Branch `main` |
| --- | --- | --- |
| Collaborator Write | Can push if rules allow | **No direct push allowed** |
| Internal maintainer | Can review, assist | Can merge per granted rights |
| PR into `main` | Created from valid branch | Only designated users/groups have merge access |
| Builds and code review | Per team policy | Verified before merging |

Set **users/groups with write access** and **users/groups allowed to merge via pull request** by role. After saving rules, **test with a collaborator account** rather than solely an admin account (admins may hold different rights).

### 5.2. Merge Checks and Service Plans

Useful checks include:

- Required number of **approvals**;
- **No unresolved PR tasks**;
- Passing build/test on the latest commit;
- Review state conditions, such as requiring re-approval when the diff changes.

**Distinguishing reminders from merge blocking:** In Bitbucket Cloud, recommended checks are available on many plans; the **Prevent a merge with unresolved merge checks** feature to enforce blocking belongs to **Premium**. Without Premium, merge check warnings **are not guaranteed to act as a merge gate**. Therefore, combine **Branch restrictions limiting who can merge** with internal approval workflows.

### 5.3. Reviewers, CODEOWNERS, and Merge Accountability

A collaborator can write code and open a PR, yet the team may require internal reviewers from the directory-owning squad. When using default reviewers, CODEOWNERS, or custom checks, confirm **these mechanisms are genuinely active** on the current repo/plan and do not treat “reviewer assigned” as proof the code was approved.

Internal rules should specify:

- Who can **request changes and approve content**;
- Who can **merge**;
- When a **green pipeline** is mandatory;
- Who owns **rollback** if a release causes defects.

## 6. Forks, Clones, and Data Control Limits

Read permission is sufficient to download code via `git clone`. Once a user holds a copy, **revoking Bitbucket access does not delete copies on their devices**.

If the workflow needs forks:

- Private repos can choose **Allow only private forks** or **No forks** per policy.
- Starting **July 1, 2026**, Bitbucket Cloud no longer supports creating **new forks into a different workspace**; new forks stay within the parent repository's workspace.
- Avoid assuming “invite outsiders with Read and they'll fork to their personal workspace”: the cross-workspace fork model has changed.
- If forking is disabled yet contributions are needed, use **branches in the upstream repo** when collaborators have Write and proper branch restrictions, or coordinate patch submissions through an approved workflow.

**No forks** does not stop cloning/downloading by someone who already has Read permission. For code too sensitive to allow copying, the solution may be **granting zero source access**, substituting a controlled test environment or approved API interfaces/test data.

## 7. Pipelines, Runners, Webhooks, and Secrets

Designing external access does not stop at Git. Push/PR actions can trigger builds, tests, artifact generation, or deployment flows in Bitbucket Pipelines and external systems.

### 7.1. Separating Code Access from Operational Privileges

| Component | Risk When Over-Permissioned | Controls |
| --- | --- | --- |
| **Pipelines** | Contractor-pushed code can affect build jobs and secret handling | Audit triggers, branch restrictions, sensitive variables, deployment rights |
| **Deployment environments** | Outsiders trigger deployment steps to live environments | Separate permissions and deploy approvals per environment; only accountable staff execute |
| **Self-hosted runners** | Jobs may run on team network/compute resources | Isolate runners, restrict secrets and infra access, audit which jobs run |
| **Webhooks** | Payloads or integration receivers propagate changes to other tools | Verify endpoints, authentication, repo/branch filters, and receiving bot permissions |
| **Tokens/SSH keys** | Employee or bot secrets shared with contractors | Issue distinct identities, repo/job-scoped minimal tokens, rotate and revoke on completion |
| **Packages / artifacts / registry** | Publish/release rights broader than code-editing rights | Separate publish, review, and release rights from feature-branch editing |

Do not assume granting **Repository Write** automatically gives visibility into all secrets or runner administration: permissions and access paths must be **verified per feature**. However, externally contributed code can **be executed by pipelines**, so evaluate the entire path from **PR → build → secret → deployment**.

### 7.2. A Minimal Workflow for Safe Testing

1. Collaborators push only to `vendor/*` branches.
2. PRs from these branches run unit tests/linters in a restricted environment without production secrets.
3. Internal maintainers review diffs, inspecting sensitive pipeline/infra files closely.
4. Builds pass and reviewers approve before internal staff merge into `main`.
5. Production deployments use separate steps controlled by release personnel/teams.

This is a **recommended design workflow**, not the default configuration of every repository. Check the project's actual Pipelines policies and deployment permissions.

## 8. Verifying Permissions with Explicit Tests

After sending invitations, admins should test from **a collaborator account** and from **an unprivileged account**.

### 8.1. Acceptance Matrix

| Case | How to Test | Expected |
| --- | --- | --- |
| Authorized repo | Outsider logs in and opens Source of Read/Write repo | Viewable |
| Out-of-scope repo | Same account tries opening `identity-service` | Private code inaccessible |
| Clone with Read | Copy URL from Clone button, `git ls-remote` or clone using real identity | Remote readable |
| Push with Read | On **test** repo, try pushing a separate branch | Denied |
| Push with Write | On **test** repo, push branch `vendor/test-123` | Succeeds if branch permits |
| Direct push `main` | On **test** repo with branch restriction | Denied per policy |
| Create PR | Open PR from test branch | PR created; internal reviewers notified |
| Merge PR | Outsider tests action per granted permissions | Restricted if not in permitted merge group |
| Pipeline | Test PR runs safe build, check status | Operates as designed, zero production secrets |
| Inherited group/project | Inspect Repository permissions, Project permissions, and groups | No hidden permissions outside approved list |

**Write tests** must run in a **sandbox repository** or owner-authorized test branch; avoid test-pushing directly to production `main`. Do not embed passwords/tokens in commands or screenshots.

### 8.2. Read-Only Git Commands to Test Remotes

In a terminal using the authorized account and appropriate HTTPS/SSH method:

~~~bash
# Replace mock URL with the actual Clone URL from Bitbucket.
git ls-remote https://bitbucket.org/team-platform/web-portal.git HEAD
~~~

If the repository is already cloned:

~~~bash
git remote -v
git branch --show-current
git status
~~~

`git ls-remote` is a read operation; it creates no commits or pushes. For private repos, Git may prompt for credentials. Errors like `401`, `403`, `Permission denied`, or `Repository not found` can stem from **wrong identity/token**, **missing permissions**, **wrong URL**, or **workspace policies**—diagnose the exact cause.

### 8.3. Reading Effective Permissions in the UI

- Go to **Workspace settings → User directory** to view members and use **View access** if present.
- Atlassian notes that some **View access** views show group memberships and direct permissions, **without listing every repository accessible through groups**. Therefore, also check **User groups → Repositories**.
- Under **Project settings → Project permissions**, check users/groups with inherited Read/Write/Create/Admin.
- Under **Repository settings → Repository permissions**, check repo-specific user/group rights, including exceptions.

Do not conclude “access is removed” simply because someone no longer appears in one table; they may still have access via another group or project.

## 9. Revoking Access and Concluding Contracts

A complete authorization design must include an **offboarding process**, documented right at onboarding.

### 9.1. Revocation Procedure

1. Internal owner confirms the **end date** and list of repos/groups/resources used by the collaborator.
2. Remove the user from corresponding **external groups**; check whether they belong to any internal or other groups.
3. Remove **direct repository** permissions; check project permissions and all other grant paths.
4. If no tasks remain, remove **workspace** permissions/membership per admin workflow.
5. Audit **API tokens**, **SSH keys**, bot credentials, and integration secrets the partner managed; revoke or rotate as needed.
6. Review webhooks, runners, Pipelines variables, deployment access, and accounts in linked tools **if the partner was granted access**.
7. Test that the account can no longer access private repositories; record evidence, timestamp, and verifier.
8. Complete contractual requirements regarding **handling clones, data, devices, and code copies** because Bitbucket does not automatically delete externally downloaded data.

### 9.2. Easily Overlooked Cases

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Removing from a group while leaving direct grant | Person still views some repos | Check repository + project + group together |
| Downgrading repo access when Project Write exists | Inherited permission persists | Edit at **Project permissions** |
| Forgetting a second account of the outsider | Alternate identity keeps access | Verify identity and list of approved accounts |
| Revoking only personal token, missing automation credentials | Bot keeps accessing | Inventory tokens by resource and secret store |
| Thinking revoking access deletes all clones | Downloaded code remains on external devices | Enforce handover, data return/deletion, and contract controls |
| Not reviewing permissions on schedule | Access lingers indefinitely after project | Set review milestones and accountable owners at grant time |

Bitbucket Cloud does not by default provide an **automatic expiration date for every user/group repository permission**. If the organization needs time-bound permissions, implement them via re-review workflows or thoroughly tested automation; **do not assume** writing an end date in a ticket makes Bitbucket auto-revoke access.

### 9.3. Sample Access Tracking Log

~~~text
Request ID: EXT-2026-017 (illustrative)
Invitee: contractor.one@vendor.example
Vendor: Vendor Alpha
Internal owner: Platform Team Lead
Start: 2026-12-15
Expiration: 2027-01-15

Workspace: team-platform
Repository: web-portal
Approved permission: Write (this repository only)
Grant method: group ext-vendor-alpha-ui
Project permissions: None
Workspace admin: No
Branch: vendor/*; no direct push/merge to main
PR reviewer: internal maintainer
Pipelines/deployment: No admin rights or production secrets

Approver: [Repo Owner]
Provisioner: [Workspace/repo admin]
Permission check date: [Date, result]
Planned revocation date: 2027-01-15
Revocation owner: [Name]
Closure evidence: [Result confirming access removed]
~~~

The email address in the template uses the `.example` domain, not a real user. Tracking logs should store only fields needed for governance; never store tokens or passwords.

## 10. Scenario Practice

### Scenario A — 5-Day Penetration Tester

A security specialist needs to read `orders-api` to report bugs. Project `BACKEND` also contains `billing-api` and `identity-service`. They do not edit code.

**Question:** Should Project Read or Repository Read be granted? Is Admin needed?

**Approach:** Grant **Repository Read on `orders-api`**, not Project Read because it is too broad. Do not grant Admin. Record the 5-day expiration and revocation process, verifying inability to read the other two repos. If only technical specs are needed instead of live source, prepare a secret-free spec/fixture.

### Scenario B — Two-Month UI Development Contractors

Three Vendor Alpha developers co-edit `web-portal`. They need to create commits, push branches, and open PRs; internal staff retain merge and deploy rights.

**Approach:** Create group `ext-vendor-alpha-ui`, default repository access **None**, grant **Write** on `web-portal`. Add branch restrictions blocking outsiders from pushing/merging `main`. Use PRs with internal reviewers and appropriate builds; consider Premium if **mandatory** check enforcement is required. Do not grant the internal `developers` group if that group has access to other repos.

### Scenario C — Contractor Requests Project Write “for Convenience”

External team wants to edit two repos `ui-widget` and `ui-assets`; the project also contains `core-auth`. An admin suggests Project Write since it takes only one action.

**Analysis:** Project Write applies to **`core-auth` as well**, violating the approved scope. Grant **Repository Write solely on the two repos**, or separate permitted repos into an appropriate project following an architectural decision. Never grant broad permissions to compensate for slightly more administrative steps.

### Scenario D — Contract Ended Yet Still Able to Clone Code

Someone was removed from the partner group yet still runs `git clone` successfully on a private repository.

**Investigation direction:** Check whether the account still has **Project Read**, direct repository access, another group, or another credential/identity. If the repo is public, anonymous cloning remains valid. After fixing grant paths, retest with the exact identity; handle downloaded code copies per contract commitments.

### Self-Check Questions

1. Why is **Read** a significant permission on private source code, even though the user cannot push?
2. A contractor only needs to edit one repo in a 10-repo project. Why is **Project Write** a risky choice?
3. To block outsiders from merging `main`, is granting **Write** alone enough? What else must be configured?
4. Why must **default groups**, **project-level rights**, and **direct repository rights** all be checked when onboarding or revoking outsiders?
5. If merge checks show as warnings yet the organization needs actual merge blocking, which plan capability must be checked?
6. Why does disabling forking not guarantee someone with Read cannot copy code?
7. Does removing a collaborator from a workspace automatically make Git clones on their laptop vanish?

### Completion Checklist

- [ ] Verified identity, internal owner, purpose, duration, and repository scope.
- [ ] Selected minimal **Read/Write**; avoided Admin/Create unless an approved justification exists.
- [ ] Checked **Private/Public** visibility and ensured default group/project rights do not over-grant out of scope.
- [ ] Verified **Repository permissions**, **Project permissions**, and related groups.
- [ ] Configured branch restrictions and allowed mergers; distinguished warning merge checks from Premium enforcement.
- [ ] Assessed fork/clone workflows and Pipelines, runner, webhook, and deployment secret risks.
- [ ] Tested both granted and non-granted repos using an appropriate identity.
- [ ] Scheduled re-review/revocation and saved evidence without storing secrets.

## Official References

- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): Read/Write/Admin levels and repository configuration.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Read/Write/Create/Admin permissions, inherited scope, removing permissions.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): members, groups, invitations, and invite/domain restrictions.
- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): groups, default repository access, and workspace permissions.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): controlling who pushes/merges per branch.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): review/build conditions and Premium enforcement.
- [Atlassian — Fork a repository](https://support.atlassian.com/bitbucket-cloud/docs/fork-a-repository/): same-workspace fork restriction starting July 1, 2026.
- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): workspace-level policies protecting private content.
- [Atlassian — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): member count and service plan impacts; check billing when inviting outsiders.

> **Key Takeaway:** Designing permissions for external collaborators is a **lifecycle of approval → narrow grant → testing → monitoring → revocation**. A permission with the right name yet **wrong scope** can still expose more source code than the job requires.
