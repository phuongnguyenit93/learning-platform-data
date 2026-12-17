# Reviewing and Revoking Permissions on Team Transfer or Offboarding in Bitbucket Cloud

> **Chapter:** Authorization  
> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket across workspaces, Git repositories, authorization, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls.  
> **Scope:** Reviewing and adjusting **Bitbucket Cloud** access permissions when personnel transfer departments, change roles, end contracts, or leave the company. Some menus reside in Bitbucket Cloud while others reside in **Atlassian Administration** depending on how the workspace is managed.

A Payment team member transfers to the Frontend team. They need access to Frontend repositories, yet should no longer retain permission to push or merge payment code once responsibilities change. When someone leaves the company, the scope is even broader: the account might remain in workspace groups, hold direct repository grants, serve as a default reviewer, or know a shared CI/CD token.

**Proper permission revocation** means identifying *all grant paths*, removing the exact scope, handing over required responsibilities, handling related credentials, and **verifying final effective permissions**. Clicking Remove on a single screen is rarely enough.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **team transfers** from **offboarding**, selecting the appropriate revocation scope.
2. Inventory permissions obtained via workspaces, user groups, projects, and repositories, including direct grants.
3. Execute permission removal workflows across Bitbucket Cloud levels and recognize when Atlassian Administration must be used.
4. Hand over PRs, reviewers, admin rights, CI/CD jobs, and integrations dependent on the departing member.
5. Evaluate API tokens, access tokens, SSH keys, deploy keys, and shared secrets for proper revocation or rotation.
6. Verify the user no longer holds access to **private repositories** outside permitted scope and retain audit evidence.

**Lab prerequisites:** An account authorized to view a test workspace/project/repository. Live permission changes require corresponding administrative roles. Never test removing permissions on real employee accounts or production repositories.

## 2. Two Different Scenarios: Team Transfer vs. Offboarding

| Criterion | Internal Team Transfer | Offboarding / Contract End |
| --- | --- | --- |
| User's organizational access | Typically **continues to exist** | Typically must **terminate per policy** |
| Relevant workspace | May keep shared workspace, remove old project/repo access | Consider removing from all relevant company workspaces |
| Projects/repositories | Remove old permissions; grant new ones per task | Remove all unauthorized access paths |
| PR/review and operational duties | Transfer PRs, reviewers, maintainer roles to successor | Hand over and replace owners before cutting access |
| Personal tokens/SSH keys | Audit scopes and matching rights; revoke unneeded tokens | Revoke rights/account per IAM; evaluate related tokens and keys |
| Shared secrets, runners, bots | Rotate if transferee knew secrets the old team still must protect | Rotate/revoke shared secrets potentially known by departing staff |
| Outcome to prove | Only permissions matching the **new** role remain | Zero access to company resources beyond public access |

**Example:** Lan has `Write` on project `PAYMENTS` and is transferring to `STOREFRONT` with `Write` there. The goal is removing Lan's `PAYMENTS` permissions, retaining other approved permissions, and adding the new ones. Conversely, when Lan leaves the company, audit **all workspaces** managed by the company, related tokens/keys, and machine accounts Lan owned.

Avoid using a single “delete every permission” procedure for all cases. Team transfers must preserve legitimate access for the new role; offboarding must terminate access while preserving code, review history, and automated team workflows.

## 3. Understanding Permission Paths in Bitbucket Cloud

Bitbucket Cloud organizes code as:

```text
Workspace: commerce-team
├── Members / User groups / workspace admin permissions
├── Project: PAYMENTS
│   ├── Project permissions (by user and group)
│   ├── Repository: payment-api
│   │   ├── Repository permissions (by user and group)
│   │   ├── Branch restrictions / Merge checks
│   │   └── Pull requests / Pipelines / Webhooks
│   └── Repository: payment-worker
└── Project: STOREFRONT
    └── Repository: storefront-web
```

One person can simultaneously hold permissions via **multiple independent paths**:

- Being a member of a **user group** with repository access.
- Holding **project permissions** assigned directly or via a group, applying to repositories in the project.
- Holding **repository permissions** granted directly to the account.
- Holding workspace/project/repository administrative rights per assigned roles.
- Using **dedicated credentials** (personal API tokens, repository/project/workspace access tokens, SSH keys) for Git/API or automation.

**There is no “remove in one place = zero permissions” formula.** Specifically, Atlassian confirms **removing project permission does not automatically remove workspace membership or permissions granted at repositories**. Grants at each level and paths via groups must all be inspected. For public repositories, users without explicit grants can still view public contents; revocation verification must target **private** resources.

### 3.1. Common Permission Levels

| Scope | Typical Permission Levels | What Reviewers Should Know |
| --- | --- | --- |
| **Repository** | `Read`, `Write`, `Admin` | `Write` allows code contribution within branch restrictions; `Admin` manages repo and permissions |
| **Project** | `Read`, `Write`, `Create`, `Admin` | `Create` allows creating repositories in project; project permissions apply project-wide |
| **Workspace** | Membership, user groups, workspace admin, and appropriate admin rights | Can affect numerous repos/projects and global policies |
| **Branch/PR** | Branch restrictions, merge checks, default reviewers | Having `Write` does not guarantee pushing directly to `main` or merging |
| **Automation credentials** | API tokens/access tokens with scopes, SSH keys | Token/key rights and secret holders must be evaluated separately |

**Distinguishing permissions from review roles:** being assigned as a PR reviewer or listed in default reviewers does not automatically equal `Admin` permission. However, removing access without updating reviewers/owners can stall review or merge workflows.

### 3.2. Effective Permissions Can Come from Multiple Sources

For example, user Minh has:

```text
Minh
├── Group: payments-dev        → Project PAYMENTS: Write
├── Group: release-managers    → Repository payment-api: Admin
└── Direct permission          → Repository payment-worker: Read
```

If an admin removes only `payments-dev` from Minh, Minh **can still be Admin on `payment-api`** via `release-managers` and retain read access on `payment-worker` via the direct grant.

To genuinely reduce permissions, list each grant path and address **every path no longer authorized**. Never assume a narrower permission automatically “overrides” a broader one.

### 3.3. Changing Group Defaults vs. Existing Repositories

In Bitbucket Cloud, user groups can have default access permissions for **new repositories**, while each existing repository holds previously applied permissions. Editing a default setting for future repositories **does not guarantee** bulk updates across all existing repositories. For offboarding, inspect actual permissions on sensitive repositories and project permissions, not solely the group's default settings page.

## 4. Preparing a Review Ticket: Who, What Access, What to Keep?

Before changing permissions, draft a handover ticket detailed enough for someone else to verify and approve.

| Field | Mock Example | Purpose |
| --- | --- | --- |
| Target user | `minh@example.test` | Identify exact account (not just display name) |
| Change type | `INTERNAL_TRANSFER` / `OFFBOARDING` | Choose procedure |
| Effective time | `2027-01-15 17:00 +07:00` | Synchronize with HR/IAM |
| Workspace(s) | `commerce-team`, `shared-tools` | Avoid missing other workspaces |
| Old / new project | `PAYMENTS` → `STOREFRONT` | Define desired permission scope |
| Sensitive repos | `payment-api`, `payment-worker` | Prioritize verification |
| Current groups | `payments-dev`, `release-managers` | Trace group-based permissions |
| Direct grants | `payment-worker: Read` | Spot leftover grant paths |
| Roles to hand over | Reviewer, Admin, CI owner, incident contact | Ensure team continuity |
| Related credentials | Token IDs, SSH key types, shared secrets | Assess revocation/rotation |
| Approvers | Old team lead, new team lead, IAM | Enable decision traceability |
| Completion evidence | New permission state, access test, ticket | Auditing and verification |

Example emails are placeholders, not real accounts. Never record token values, private keys, passwords, or secret values in review tickets.

### 4.1. Recording Prior Permission State

For an account to be processed, gather:

1. **List of workspaces** managed by the company where the user is a member.
2. **Group memberships** of the user in each workspace or related Atlassian admin directory.
3. **Project permissions** granted by user and group, especially projects with `Admin`, `Create`, or `Write`.
4. **Repository permissions** granted directly and via groups; pay attention to repositories with sensitive data.
5. **Workspace admin permissions**, user access management rights, plus admin roles at repos/projects.
6. **Open PRs, default reviewers**, merge permissions, and groups owning branch protection.
7. **Automated integrations** owned by this user, tokens created, runners managed, or shared secrets held.
8. **Exceptions**: permissions kept for the new role, contractors continuing other work, or evidence retention needs.

If the UI does not display all inherited permissions clearly, mark **unverified** and inspect further at project/repo levels. Do not conclude “no permissions” merely because one list is empty.

### 4.2. Sample Before → After Matrix

| Resource | Current Grant Path | Before Permission | Desired After Transfer | Action |
| --- | --- | --- | --- | --- |
| Project `PAYMENTS` | Group `payments-dev` | Write | None | Remove user from old group |
| Repo `payment-api` | Group `release-managers` | Admin | None | Remove permission via group or appropriate membership |
| Repo `payment-worker` | Direct user | Read | None | Remove direct grant at repo |
| Project `STOREFRONT` | Group `frontend-dev` | None yet | Write | Grant access via new group |
| Workspace `commerce-team` | Member | Member | Keep | Do not delete workspace membership |
| PR #104 on `payment-api` | Assigned reviewer | Reviewer | Transfer to maintainer | Update PR/default reviewers |

For **offboarding**, the desired permission column for private resources is normally **None**. Tasks that must keep running must first be handed over to an appropriate human or service identity.

## 5. Two User Management Models: Bitbucket and Atlassian Administration

Bitbucket Cloud includes workspaces managing users directly on `bitbucket.org` and workspaces managed through **Atlassian Administration**. Menu locations differ; identify the model before starting.

### 5.1. Identifying the Workspace Model

1. Open the right workspace in Bitbucket Cloud.
2. Select **Settings → Workspace settings**.
3. Check the **Access Management** section:
   - If you see **User groups** and **User directory**, the workspace likely uses `bitbucket.org` management workflows.
   - If the UI directs to **User management / Atlassian Administration**, product access management lives in Atlassian Administration.
4. If the expected menu is absent, check your permissions. Do not assume the product is broken.

### 5.2. Revoking Membership in Bitbucket-Managed Workspaces

In workspaces managed directly within Bitbucket, a **workspace admin** can:

1. Open **Workspace settings → User directory**.
2. Locate the exact account.
3. Use **View access** to inspect groups and direct grants that may be shown.
4. Select **Actions → Remove** for the **exact account**.
5. Confirm in the dialog and verify the user is no longer in the workspace.

Per Atlassian guidance, **Remove from workspace** removes the person from the workspace and revokes access to workspace repositories. This is appropriate when zero workspace access should remain, and **inappropriate** if a transferee still needs permissions in another project within the same workspace.

**Limitation of View access:** this list may display groups and direct grants without explicitly listing every repository accessed **across all groups**. Inspect critical groups/projects/repositories separately.

### 5.3. Revoking Product Access via Atlassian Administration

In workspaces with unified administration, someone with the appropriate **User access admin** role will:

1. Open the workspace and select **User management** to go to Atlassian Administration, or access the organization admin console per authorized workflow.
2. Find the exact account to process.
3. In account details, open **Product access**.
4. Locate the exact **Bitbucket workspace** to revoke.
5. Select **More (…) → Remove product access** and confirm.
6. Verify the account's status in the workspace changed as expected.

For **managed accounts**, the IAM team can use account deactivation workflows or the organization's SCIM/IdP provisioning. **Removing product access from a workspace**, **deactivating a managed account**, and **deleting an account** are distinct actions. Do not use permanent account deletion as the default step to solve one repository's permissions; it can impact other resources and data retention obligations.

### 5.4. Exceptions to Check Before Disabling an Account

Some older workspaces may be tied to the creator's **personal workspace**. Atlassian notes cases where a subject cannot be removed from a personal workspace via standard steps; deactivating or deleting an account tied to such a workspace can disrupt repository access. If a corporate workspace relies on a personal account, transfer ownership and resources per support guidance before processing the account.

Never assume every workspace can revoke a user with the exact same action.

## 6. Step-by-Step Internal Team Transfer Workflow

Scenario: Minh moves from Payment to Frontend while continuing to work in workspace `commerce-team`.

### 6.1. Step 1 — Confirm New Permissions and Timing

Old and new team leads agree on:

- Which repos/projects Minh **no longer needs**.
- Which repos/projects Minh **is authorized to access** in the new role.
- Appropriate `Admin`, `Create`, `Write`, and `Read` levels.
- When the transfer takes effect and whether a time-bounded handover period is needed.

If temporary read access to an old repository is needed during handover, log **temporary Read permission, reason, and revocation date**. Never retain `Write` or `Admin` indefinitely “just in case.”

### 6.2. Step 2 — Hand Over Open Responsibilities

Before removing old permissions:

1. Audit open PRs where Minh is **author**, **reviewer**, or task assignee.
2. Inspect **default reviewers** at project/repository levels and replace Minh with a successor where appropriate.
3. Check whether Minh is the sole admin of a project/repository or the sole person knowing how to recover a pipeline/runner.
4. Transfer ownership of CI schedules, deployments, webhooks, access tokens, and runbooks managed by Minh.
5. Hand over incident contacts, branch protection exceptions, and merge/release permissions if granted.

Preserve **commit history, authorship, and PR comments** for traceability; never rewrite commits just to change the name of past contributors.

### 6.3. Step 3 — Remove Permissions in Old Groups

If access comes from a **group**, remove the account from the old group under **Workspace settings → User groups** or in Atlassian Administration depending on the model. If access comes from a **project**, open:

**Projects → select project → More actions (…) → Settings → Project permissions → Remove** on the relevant user or group entry.

**Note:** removing someone **from a project** does not automatically remove direct repo permissions, nor remove them from the workspace. Do not delete an entire multi-member group just to revoke one person's access.

### 6.4. Step 4 — Remove Direct Repository Permissions

For each repository in the revocation scope:

1. Open repository → **… → Settings**.
2. Go to **Repository permissions**.
3. Locate the exact user or group and check current permissions.
4. Remove **directly granted** permissions for that person if no longer needed.
5. Check other groups the person belongs to, especially groups holding Admin or Write.

If permissions are inherited from a project, edit them in **Project permissions** or adjust group membership accordingly; do not try editing inherited permissions at the wrong level.

### 6.5. Step 5 — Grant Permissions via New Group

At the new team's project or repositories:

1. Prefer adding Minh to the `frontend-dev` group with appropriate rights rather than scattering direct grants.
2. Verify the new group has `Write` on the right project/repository without automatically expanding to all projects.
3. Confirm branch restrictions remain enforced: `Write` does not mean pushing directly to protected branches.
4. Log any temporary permissions, approvers, and next review date.

### 6.6. Step 6 — Verify Both Sides

- **Old side:** Minh can no longer view or write to **private** repositories outside handover scope.
- **New side:** Minh can clone/read or open PRs per new rights, without excessive administrative permissions.
- **PR/review:** successors receive notifications/reviews; no mandatory default reviewer has left the team.
- **CI/CD:** essential jobs keep running using valid credentials.

If Minh can still access Payment repos after leaving old groups, inspect direct project grants, repo grants, other groups, or other credentials. Never report completion until every leftover grant path is found.

## 7. Offboarding or Contract End Workflow

For offboarding, the requirement is normally **terminating access across all company-owned resources**, while keeping necessary operations intact.

### 7.1. Before Offboarding Time

- Receive an approved request from HR/IAM; verify **exact identity**, effective time, and workspace scope.
- Inventory all relevant workspaces, groups, direct project/repo permissions, and admin roles.
- List PRs/issues, ownership in Pipelines, runners, webhooks, bot accounts, and related credentials.
- Appoint replacements for admin roles and critical release workflows.
- Schedule revocation on time; for urgent security cases, prioritize cutting access immediately and handle handover afterward per incident response.

### 7.2. At Offboarding Time

Depending on the governance model:

1. IAM disables the **managed account** or revokes **Bitbucket product/workspace access** per policy.
2. In Bitbucket-managed workspaces, the workspace admin uses **User directory → Remove**.
3. Check any other company-managed workspaces where the person still holds permissions.
4. Remove backup grants and direct permissions if identity management does not cover them.
5. Revoke personal API tokens/SSH keys within organizational admin capabilities, and handle automation tokens/keys the person knew or owned.
6. Reassign reviewers, repository managers, deployment owners, and essential contacts.
7. Record results and executors in the offboarding ticket, without recording secret values.

**Removing someone from one workspace does not delete their Atlassian account across all organizations.** Depending on objectives, coordinate with administrators at the organization and corresponding workspaces.

### 7.3. Do Not Delete Resources or History to “Clean Up an Account”

Actions typically **unnecessary** during offboarding:

- Deleting repositories created by that person.
- Rewriting commit history to replace the author.
- Deleting old PRs/comments/approvals merely because the author left the team.
- Deleting service accounts or runners used by multiple systems without handover.
- Deleting entire groups or relaxing branch protections just to let a repo merge.

Development history and review evidence may need retention for debugging, auditing, or legal compliance. Revoke **future permissions** while preserving **project data** per policy.

## 8. Credentials and Access Paths Outside User Permissions

Revoking user permissions does not automatically address every secret that person created, owned, or knew. In Bitbucket Cloud, evaluate two independent categories:

- **Personal credentials:** Atlassian API tokens, personal SSH keys, Git credential manager, Atlassian/Bitbucket access.
- **Resource/automation credentials:** repository/project/workspace access tokens, repository access keys, Pipelines SSH keys, webhook secrets, cloud provider deploy credentials, bot/service accounts.

### 8.1. Credential Handling Matrix

| Credential / Access Path | On Team Transfer | On Offboarding |
| --- | --- | --- |
| **Personal API token** | Revoke tokens no longer fitting the role; check dependent apps | IAM/owner revokes/disables; verify account rights post-offboarding |
| **Personal SSH key** | Check if still needed for new rights; delete keys from retired machines | Revoke keys/account per workflow, preventing old devices from keeping access |
| **Repository access token** | Assess which systems need the token and who knows its value; rotate if needed | Rotate/revoke if departing staff held the secret or admin rights |
| **Project/workspace access token** | Audit scope broader than new task | Prioritize rotate/revoke if exposure is possible; check multi-repo impact |
| **Repository access key / Pipelines SSH key** | Transfer owner and admin rights; replace if old user knew private key | Rotate keypair/remove old public key if needed; verify CI |
| **Webhook secret / cloud deploy credential** | Rotate if old user knew it or controlled settings | Revoke/replace at the **issuing/release system**, update consumers |
| **Bot/service account** | Transfer owner, retain required functionality and least privilege | Do not delete blindly; designate new manager and review permissions |

**Principle:** deleting a variable in Pipelines or a record in Vault only removes the **storage location**; to invalidate an active token/key, you must **revoke it at the issuing authority**. When issuing a new token before deleting an old one, ensure all dependent systems have switched over with verification evidence.

### 8.2. Where to Check in Bitbucket

- **Repository settings → Security → Access tokens:** repository-scoped tokens.
- **Project settings → Security → Access tokens:** project-scoped tokens, if supported by feature/plan.
- **Workspace settings → Security → Access tokens:** workspace-scoped tokens, if supported.
- **Repository settings → Pipelines / Deployments:** variables, SSH keys, and environments consuming secrets.
- **Workspace settings → Pipelines:** variables shared across multiple repositories.
- **Repository settings → Webhooks:** event receiver URLs and related secrets/integrations.
- **Atlassian Account → Security:** manage personal API tokens and linked keys per ownership.

Project/workspace access tokens are plan-dependent Bitbucket Cloud features; a missing menu may stem from permissions or service plan. You do not need to extract **values** of secured variables to inventory them: record only name, owner, scope, and rotation plan.

### 8.3. When to Revoke Immediately vs. Controlled Rotation?

| Situation | Priority Sequence |
| --- | --- |
| Planned team transfer, no signs of secret exposure | Create new credential → update systems → test → revoke old credential |
| Scheduled offboarding and shared secret serves production | Prepare replacement credential, schedule timely cutover, ensure departing person retains zero access past effective time |
| Suspected stolen or unauthorized credential use | **Revoke immediately**, assess logs/incident, issue new credential, and restore service |
| Bot still needed yet owner leaves | Appoint new owner, verify permissions and secrets; do not delete bot if disruptive |
| Unknown who uses a token | Mark `UNKNOWN`, find consumers/audit before deciding or treat as risk per policy |

Never embed tokens in shared Git URLs, shell commands saved in history, PR docs, or logs; use an appropriate credential manager or secret store.

## 9. Handing Over Pull Requests, Code Reviews, and Admin Rights

Offboarding can stall collaboration workflows even when user permissions were removed cleanly.

### 9.1. Pull Requests and Reviewers

On legacy repositories, inspect:

1. **Open** PRs authored by the departing member: who will follow up and address comments?
2. PRs where they are a **reviewer**: who will take over review duties?
3. **Default reviewers** at project/repo levels: remove or replace departing staff names.
4. Merge checks: are specific approval counts or specific reviewers required? Does the team still have enough eligible reviewers?
5. Unresolved tasks/review comments: reassign handlers and preserve decision history.

Past comments and commits remain intact even after an account is revoked. Do not erase audit data just to keep a PR table “clean.”

### 9.2. Last Admin and Branch Protection

Before removing an admin:

- Ensure **replacement administrators** exist at necessary workspaces/projects/repositories.
- Verify the replacement can view **Repository permissions**, **Branch restrictions**, **Merge checks**, and **Pipelines**.
- Check protection on `main`, `release/*`, and merge/push exception paths.
- If a pipeline or deployment lists the departing user as an approver, transfer that role to the right group ahead of deadline.

Never loosen branch restrictions or disable merge checks just because a reviewer/admin left. Replace owners and validate the workflow with a test PR.

### 9.3. CI/CD, Webhooks, and Runners

If the departing member managed runners or webhooks:

- Document runner names, hosting locations, service accounts, secret stores, and new operators.
- Verify Pipelines/external CI jobs do not use **personal** API tokens of departed staff.
- Rotate deploy keys, cloud credentials, and package registry tokens when needed.
- Test-run pipelines on a safe policy-compliant change, confirming build status still reports back to PRs.
- Inspect webhook receivers and deployments linked to the repository; update owners/on-call contacts.

The presence of `bitbucket-pipelines.yml` in Git does not prove runners, variables, or external tokens were handed over.

## 10. Post-Change Verification and Avoiding False Conclusions

**Verification goal:** Remaining permissions match requirements, unauthorized access paths are eliminated, and team workflows continue functioning.

### 10.1. Checking Effective Permissions After Changes

| Check | Team Transfer | Offboarding |
| --- | --- | --- |
| Workspace membership | Kept/removed per new role | No longer in in-scope company workspaces |
| Group membership | Out of old groups, in valid new group | Removed from all in-scope granting groups |
| Project permissions | No old permissions outside approved exceptions | No unauthorized project permissions |
| Direct repository permissions | No old permissions | No direct permissions |
| Private repos via other groups | Audited and remediated | Audited and remediated |
| Admin roles | Handed over | Zero admin permissions |
| API tokens/SSH keys & shared secrets | Only rights matching new role | Related credentials revoked/rotated |
| PR/review/CI | Successor assigned | Operating normally with new owners/credentials |

Verify via before/after permission screens combined with a **fresh authorized authentication session** if testing Git/API. If a Git test succeeds, confirm it genuinely uses the expected identity/credential rather than the admin's SSH agent or Git credential cache.

### 10.2. Do Not Use Public Repositories to Prove Revocation

Someone no longer in a workspace can still clone **public repositories** because code is public. `git ls-remote` succeeding on a public repo **does not prove offboarding failed**. Conversely, seeing a `404` alone is insufficient proof of full revocation, as the URL could be wrong or the repo deleted.

To verify, prioritize:

- Post-change user/group permission and product access lists.
- Attempted access to a **private repository** the person previously held access to, from an isolated authorized session.
- Verification results showing credentials/keys were revoked.
- Task logs or admin audit events if supported by system/plan and permissions.

**Irrevocable limits:** server-side revocation does not delete **already-downloaded code clones**, screenshots, exported files, or copied secrets. That falls under data and device policies requiring coordination with organizational device/document offboarding procedures.

### 10.3. Completion Evidence

Every change should include:

```text
Case ID: ACCESS-TRANSFER-2027-004
Account: minh@example.test
Action: INTERNAL_TRANSFER
Effective time: 2027-01-15 17:00 +07:00
Workspace: commerce-team

Old access checked:
- PAYMENTS group grants removed: PASS
- payment-api direct Admin removed: PASS
- payment-worker direct Read removed: PASS

New access checked:
- STOREFRONT project Write: PASS
- Workspace membership retained: YES

Handover:
- PR reviewer reassigned: PASS
- Pipeline owner reassigned: PASS
- Shared secrets assessed: PASS

Verification:
- Old private repo access: DENIED (controlled test)
- New repo workflow: PASS
Owner approval: RECORDED
Evidence location: organization-approved ticket
```

This is mock data for learning; real records must minimize PII per policy and **never attach secrets**.

## 11. Sample Scenario: Transfer from Payment to Frontend

The team has workspace `commerce-team` and projects `PAYMENTS` and `STOREFRONT`. Minh transfers teams, and the initial permission table shows:

| Grant Path | Current State |
| --- | --- |
| `payments-dev` group | Write to project `PAYMENTS` |
| `release-managers` group | Admin on repo `payment-api` |
| Direct grant | Read on repo `payment-worker` |
| `frontend-dev` group | Not yet a member |
| PR #104 | Minh is reviewer |
| Jenkins | Minh is operational owner yet job uses a dedicated bot |

**Action plan:**

1. Old and new team leads confirm Minh needs `Write` in `STOREFRONT` and zero permissions in `PAYMENTS`.
2. Hand over PR #104 to a replacement reviewer; update default reviewers if the list includes Minh.
3. Appoint a new Jenkins manager and verify the bot/secret already has an independent owner.
4. Remove Minh from `payments-dev` and `release-managers`, and remove direct Read on `payment-worker`.
5. Add Minh to `frontend-dev` with appropriate project permissions.
6. Retain `commerce-team` workspace membership because Minh still works in the workspace.
7. Verify Minh no longer has access to Payment private repositories and can submit valid PRs in Frontend.

**Mistake to avoid:** removing only the `payments-dev` group and marking complete. Doing so misses the **Admin** path via `release-managers` and the **direct Read** grant.

## 12. Sample Scenario: Offboarding and Active Jenkins Token

A developer leaves at the end of the week. They hold project `Admin`, previously configured Jenkins, and know the value of a repository access token that Jenkins uses for `payment-api`.

**Insufficient if you only:** remove them from `payments-dev`. Remaining risks:

- Directly granted project Admin permission remains unremoved.
- Workspace membership or Atlassian product access remains unhandled.
- The Jenkins repository access token is a **user-independent** credential and can keep working.
- Jenkins builds may break if the token is deleted without issuing a replacement.
- Default reviewers or PRs still reference the departing employee.
- They may have cloned private code earlier; device/data policies must be followed.

**Appropriate workflow:**

1. Inventory account, Admin roles, workspace(s), project/repo permissions, PRs/reviewers, tokens/keys, and dependent systems.
2. Transfer project management, Jenkins ownership, and release details to a successor.
3. Prior to departure date, issue a new least-privileged token for Jenkins and test CI with the new token if transition time allows.
4. At effective time, IAM/Bitbucket admin revokes product/workspace access and remaining permissions; revoke old token, evaluate SSH keys and shared secrets.
5. Verify the departed user lacks private repo access; Jenkins still checks out, tests, and reports build status.
6. Retain the ticket and handover/revocation evidence.

If a token is suspected exposed, **revoke urgently** instead of waiting for the departure date; prioritize protecting data, then restore Jenkins.

## 13. Practical Application Checklist

### Before Changing Permissions

- [ ] Identified exact Atlassian/Bitbucket account, change type, effective time, and workspace scope.
- [ ] Obtained approval from valid manager/owner and desired post-change permission list.
- [ ] Inventoried workspace memberships, groups, project permissions, and direct repository permissions.
- [ ] Audited `Admin`, `Create`, branch restrictions, and release exceptions.
- [ ] Audited open PRs, default reviewers, tasks, merge permissions, and release workflow owners.
- [ ] Audited API tokens, SSH keys, access tokens, Pipelines, webhooks, runners, and shared secrets.

### Execution

- [ ] Handed over admin/reviewer/service owners before cutting access unless urgent risk requires immediate cutoff.
- [ ] Removed old groups, project grants, and direct repository grants no longer authorized.
- [ ] For transfers, granted **sufficient** new permissions and time-boxed temporary permissions.
- [ ] For offboarding, handled all workspace/product access and managed accounts per the proper admin model.
- [ ] Rotated/revoked related credentials; confirmed services run on new credentials where needed.
- [ ] Preserved code review history and project data per policy.

### Verification and Closure

- [ ] No unauthorized grant paths remain via other groups, projects, or repositories.
- [ ] Access to old private repositories is denied in a fresh appropriate authentication session.
- [ ] Permissions in the new team work as required; branch restrictions remain intact.
- [ ] PRs, default reviewers, pipelines, webhooks, runners, and release workflows have new owners and function.
- [ ] Old credentials are revoked or have clear plans/conditions; no unowned secrets remain.
- [ ] Recorded evidence, timestamp, approver, and verifier; closed offboarding ticket once met.

**Completion criterion:** inventory covered **every relevant grant path**, permission changes have evidence, automation has no orphaned owners, and remaining permissions match the new role or offboarded state.

## 14. Practice and Self-Check Questions

### Exercise A — Read-Only: Tracing Effective Permissions

In a test workspace where you have view rights:

1. Pick a sample account and record which groups it belongs to.
2. In a test project, check which project permissions the user/group holds.
3. In a test private repository, check direct user grants and group/project grants (if viewable).
4. Diagram at least **two paths** that can grant permissions to the same repository.
5. Explain why removing one group does not guarantee the user loses all permissions.

Do not create or revoke permissions for real employees.

### Exercise B — Planning a Team Transfer

Suppose An has `PAYMENTS: Write` via group A, `payment-api: Admin` via group B, and direct `payment-worker: Read`. An transfers to Frontend and needs `STOREFRONT: Write`.

Build a **Before / Target / Action / Evidence** table for each grant path. Identify who must take over open PRs, default reviewers, and CI responsibilities.

**Suggested answer:** remove An from groups A and B if no old tasks remain, remove direct Read on `payment-worker`, grant Write on `STOREFRONT` via the appropriate group, retain workspace membership if still needed, verify Payment private repos are inaccessible, and hand over reviewer/CI duties.

### Exercise C — Analyzing an Offboarding Case

A departing employee was removed from project `PAYMENTS` yet still appears under **Users on Plan**, owns a Jenkins repository access token, and was a default reviewer.

Answer:

1. Why might the user still remain in the workspace or on the billing seat list?
2. When must **User directory** vs. **Atlassian Administration** be checked?
3. What should be done with the Jenkins token before/at revocation time?
4. How do you keep PR/merge checks working after the old reviewer leaves the company?
5. What evidence suffices to confirm access termination on **private** repos?

### Self-Check Questions

1. Does removing a project permission automatically remove direct repository permissions?
2. Should you Remove an entire workspace when a user only transfers between two projects in the same workspace?
3. Why do permissions granted via another group easily get missed during offboarding?
4. In a workspace managed by Atlassian Administration, who handles product access?
5. Does repository `Write` guarantee pushing directly to the `main` branch?
6. Why should reviewers/admins be transferred before scheduled permission cutoff?
7. Does deleting a Pipelines variable invalidate an external token?
8. Why does a successful `git clone` on a public repo not prove a departed person still holds permissions?
9. Does revoking Bitbucket access delete prior local clones?
10. If a private key is suspected exposed, should you wait until the departure date to revoke it?

## 15. Official References

Documentation on Bitbucket **Cloud**; UI and governance models may change by workspace/organization:

- [How to remove users from a Bitbucket Cloud workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/)
- [Grant access to a workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/)
- [Organize workspace members into groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
- [Configure project permissions for users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Grant repository access to users and groups — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Manage your plan and billing — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/)
- [Revoke repository access token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-repository-access-token/)
- [Revoke project access token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/revoke-a-project-access-token/)
- [Deactivate a managed account — Atlassian Support](https://support.atlassian.com/user-management/docs/deactivate-a-managed-account/)
- [Variables and secrets in Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Configure repository settings — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-repository-settings/)

When operating in production environments, verify the exact **user management model** and organizational IAM/HR policies; coordinate with repository owners and permission administrators before executing revocations.
