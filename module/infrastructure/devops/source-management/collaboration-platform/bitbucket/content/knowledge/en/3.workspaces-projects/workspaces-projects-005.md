# Inviting Members, Managing Groups, and Canceling Invitations

In Bitbucket, adding someone to a development team is more than sending an invitation email. Administrators must also determine which **workspace** the person can join, which **group** they belong to, which **projects/repositories** they can access, and which permissions to revoke when collaboration is no longer needed. If misconfigured, a new member might see source code outside their job scope; conversely, someone who accepted an invitation might still fail to open a repository due to missing permissions.

This lesson belongs to the **Workspaces and projects** chapter of the **COLLABORATION_BITBUCKET** module, focusing on collaboration operations and access control on **Bitbucket Cloud**. The content connects inviting users with Git workflows, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, and integrated systems in team development. At the end of the lesson, there is a section distinguishing Bitbucket Data Center.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **pending invitations**, **joined members**, **workspace access**, and **repository access**.
2. Identify whether a workspace manages users directly in Bitbucket Cloud or via **Atlassian Administration**.
3. Invite members by email, grant permissions through groups, verify project/repository permissions, and handle unaccepted invitations.
4. Cancel incorrect or unneeded invitations; distinguish canceling an invitation from removing a member/revoking granted permissions.
5. Apply the **principle of least privilege** and re-verify permissions after every operation.

## 2. Understanding Administrative Entities Properly

| Entity | Role | Things to remember |
| --- | --- | --- |
| Atlassian account | Individual identity signing in to Atlassian services | The email address must match the invited account; two emails may belong to two different accounts. |
| Workspace | Collaboration space containing Bitbucket Cloud projects, repositories, and configurations | Having workspace access **does not mean** having write access to every repository. |
| Project | Group of repositories sharing a product/work unit | Can grant permissions to users or groups across **all repositories** in the project. |
| Repository | Git repository and source-code-related settings | Commonly uses **Read**, **Write**, **Admin** permissions; project or group permissions may already grant access here. |
| User group | Set of users sharing a role, e.g., developers, reviewers, contractors | Allows granting, changing, and revoking permissions by group instead of configuring individuals one by one. |
| Invitation | Request sent to an email for the recipient to join a service/workspace or group | **Pending** status differs from an account that has been granted access and is actively using the service. |
| App/product access | Right to use Bitbucket Cloud in a centrally administered organization | For workspaces managed via Atlassian Administration, this step differs from granting content permissions in projects/repositories. |

Access to a repository can come from multiple paths: a user granted access directly, belonging to a group with access, inheriting permissions from a project, or holding a higher administrative role. When adjusting or revoking permissions, **check all active permission grant paths**, as well as branch restrictions and other policies.

Example:

~~~text
Workspace: software-company
|
+-- Project: SALES
|   +-- repository: sales-api
|   +-- repository: sales-web
|
+-- Project: PLATFORM
    +-- repository: shared-infra

Administrative groups (illustrative):
  sales-developers  -> Write project SALES
  sales-reviewers   -> Read project SALES
  platform-team     -> Write project PLATFORM
  external-auditors -> Read repository sales-api (time-bound)
~~~

If a member is added to the **sales-developers** group, they can gain write access to repositories in the SALES project. Whether to invite that person to the workspace before or after granting permissions must follow the specific workspace's governance model.

## 3. Identifying Where Members Are Managed: Two Bitbucket Cloud Models

Atlassian currently uses **two governance models** for Cloud workspaces. This is the point to check **before** following UI instructions.

| Criterion | Workspace administered in Bitbucket (earlier model) | Workspace created/administered in Atlassian Administration |
| --- | --- | --- |
| User management and invitations | Under **Workspace settings → User groups / User directory** in Bitbucket | At **admin.atlassian.com**, by organization and admin roles |
| Who manages invitations? | Per workspace invite permissions; workspace admins and sometimes permitted members | **Organization admin** or **User access admin** with appropriate Bitbucket scope |
| Group management | Workspace groups in Bitbucket | Groups/app access in Atlassian Administration; content permissions are still applied in Bitbucket |
| Granting project/repository permissions | In Bitbucket | Still in Bitbucket, after the user has appropriate app access |
| Quick way to identify | Workspace settings has **User groups** under **Access management** | Newer workspaces have **User management** leading to Atlassian Administration; legacy User groups may not appear |

**How to determine:**

1. Open the Bitbucket Cloud workspace to administer.
2. Go to **Settings → Workspace settings**.
3. Look for **Access management** and **User groups**. If the legacy workspace group UI is present, use the workflow in **Section 4**.
4. If members are managed via **User management** leading to Atlassian Administration, use the workflow in **Section 5**.
5. If those sections do not appear, check your account's **administrative role**; regular users may not see these options.

Note: **linking** a legacy workspace to an Atlassian organization does not necessarily automatically switch the old user management model to the new model. Always check the actual UI and configuration rather than inferring from the organization name.

## 4. Inviting Members in a Workspace Administered Directly in Bitbucket Cloud

### 4.1. Preparation Before Sending Invitations

Verify:

- Recipient's email is accurate and belongs to an authorized organization/partner.
- Collaboration purpose: view code (**Read**), push changes (**Write**), or administer (**Admin**).
- Which **project/repository** they need to access, for how long, and who approved it.
- How the workspace's **Default group** is configured. People invited via certain flows are added to the default group; this group should not be granted overly broad permissions.
- User limits/service plan and policies for inviting external users.

**Important:** the *default group* is the group newcomers are placed into during the invitation flow. **Default repository access** is the group permission automatically assigned to newly created repositories; these are **two different configurations** and can lead to unintended access scope.

### 4.2. Inviting via a Workspace Group

With an account holding appropriate permissions:

1. Select the workspace to manage from **All workspaces** or the profile menu.
2. Go to **Settings → Workspace settings → User groups**.
3. Select **Add members**.
4. Enter the member's exact email (the UI may allow entering multiple emails at once).
5. Select the **User groups** matching the role to grant. If needed, create a group first using **Create group**, then configure permissions.
6. Double-check the email, group, and access scope; select **Confirm**.
7. Verify membership or invitation status. If the account is not ready, Bitbucket may send an email guiding account creation/joining.
8. After the user joins, test opening a repository matching their granted permissions and check a repository outside their scope.

Example: invite **lan@example.com** to the **sales-developers** group. If the group already has **Write** permission on project SALES, once the invitation is completed, Lan can push branches to SALES repositories per branch policies. If project SALES has not yet granted permissions to the group, grant them at the project before testing Git access.

### 4.3. Restricting Who Can Send Invitations

In the legacy workspace model, a workspace admin can go to **Workspace settings → Access controls** to view/update **Invite permissions**:

- **Admins only:** only workspace admins can invite new members.
- **All members:** eligible members can invite; an **email domain** restriction policy can be applied for inviters who are not workspace admins.

Invitation permission does not mean **Admin** permission for the invitee. Atlassian notes that workspace admins can still invite across domains per admin authority even when domain rules apply to members. When a company needs strict control over participants, prefer allowing only administrators to send invitations and review default group members before granting content permissions.

### 4.4. Inviting Directly to a Project or Repository

Sometimes collaboration is only needed at a narrow scope:

1. Open **project → Settings → Project permissions** or **repository → Settings → Repository permissions / User and group access**.
2. Select **Add users or groups / Add members**, depending on the screen.
3. Choose the user or group; choose the appropriate permission.
4. Save and verify whether the user has sufficient workspace access per the invitation flow.

**Prefer granting permissions via groups at the project level** when multiple people share the same role. For an external person needing to view exactly one repository, granting access at the repository scope is more appropriate. Do not grant workspace-wide access if only one repository needs to be read.

## 5. Inviting Members in a Workspace Using Atlassian Administration

For workspaces **administered in Atlassian Administration**, identity, invitations, and app access are managed centrally. Typically, an **Organization admin** or **User access admin** overseeing Bitbucket is required. Administrators who only have project or repository permissions do not automatically have permission to invite people to a Bitbucket workspace under this model.

### 5.1. Invitation Workflow

1. Sign in to [Atlassian Administration](https://admin.atlassian.com/) and select the right **organization**.
2. Go to **Directory → Users → Invite users** (if the organization uses centralized user management).
3. Enter the individual email to invite; avoid inviting the wrong email/another Atlassian account belonging to the same person.
4. Select the **role/app access** for the appropriate Bitbucket workspace; related default groups may be assigned by role.
5. If needed, also select **groups** for the user or complete group assignment after the user joins.
6. Review the email list, workspace/app, role, and groups; click **Invite users**.
7. Check status under **Directory → Users**, then go into Bitbucket to grant or confirm **project permissions / repository permissions**.

The organization UI may differ depending on **centralized** or **original** user management modes. If you see a different menu set, use the equivalent Invite/Users section per current documentation. Users provisioned by an identity system (SCIM/Google Workspace) may **not receive manual invitation emails**; in that case, check the provisioning mechanism and app access.

### 5.2. App Access and Source-Code Access Are Two Steps

~~~mermaid
flowchart TD
    A["Check user and email"] --> B{"Where is the workspace managed?"}
    B -->|Bitbucket| C["Invite to User groups in workspace"]
    B -->|Atlassian Admin| D["Invite/grant Bitbucket app access in org"]
    C --> E["Verify joined member or accepted invitation"]
    D --> E
    E --> F["Grant group + project/repository permissions"]
    F --> G["Verify Git, PR, and repository scope"]
    G --> H{"Still needs access?"}
    H -->|Yes| I["Periodic review"]
    H -->|No| J["Revoke access per governance model"]
~~~

Example: a new employee is invited to Bitbucket Cloud via Atlassian Administration and appears in the Directory, yet still gets an error when cloning **sales-api**. The cause may be that the account has **app access** but **has not yet been granted Read permission** on the repository or project SALES. Check at the right permission layer instead of sending duplicate invitations.

## 6. Organizing and Managing Role-Based Groups

### 6.1. Why Use Groups?

Managing individuals becomes hard to maintain as the number of repositories grows. With 20 developers and 12 repositories, granting individual permissions easily introduces errors. Role-based groups help apply uniform policies to many people, onboard new members, and revoke access when members switch teams.

Example group design:

| Illustrative group | Desired permission scope | Members |
| --- | --- | --- |
| checkout-developers | **Write** on project CHECKOUT | Engineers building checkout features |
| checkout-reviewers | **Read** on project CHECKOUT; review PRs per settings | Reviewers who don't need to push code |
| release-maintainers | Necessary permissions for release actions within limited scope | Engineers responsible for releases |
| audit-readonly | **Read** on approved repositories during audit period | Internal/partner auditors |
| workspace-admins | Workspace or app administration rights when genuinely needed | Small number of delegated admins |

These names are examples only. **Users with Read permission cannot merge PRs by default**; action permissions depend on repository policies, branch restrictions, merge checks, and enabled plan/features.

### 6.2. Project and Repository Permission Levels

In Bitbucket Cloud, **Project permissions** have four common hierarchical levels:

| Project level | Meaning |
| --- | --- |
| Read | View and clone source code belonging to the project |
| Write | Read access plus ability to update code in project repositories (within branch policy limits) |
| Create | Write access plus ability to create repositories in the project |
| Admin | Administer settings, permissions, and repositories belonging to the project |

At the **Repository permissions** level, common levels are **Read**, **Write**, and **Admin**. Repository creation should be managed at the project level via Create/Admin permissions per current product documentation, rather than relying on a legacy repo-creation setting on groups.

**Do not grant Admin just to view pull requests or push code.** Someone with repository admin rights can change settings, modify permissions, and delete the repository, so it must be separately approved.

### 6.3. Creating and Updating Groups

**For workspaces administered in Bitbucket:**

1. Go to **Workspace settings → User groups → Create group**.
2. Name it by team/role, e.g., **payments-developers**.
3. Configure **workspace permissions** and **default repository access** as required (usually not Admin by default).
4. Add necessary members and assign permissions to the group under **Project permissions** or **Repository permissions**.
5. Check whether the group has permissions on **existing** repositories; creating a new group does not guarantee automatic access to all existing repos.
6. When changing default permissions for **new repositories**, review permissions on **existing repositories** because they may not change accordingly.

**For workspaces administered via Atlassian Administration:**

1. Manage **user groups and app access** in the organization per granted admin permissions.
2. In Bitbucket Cloud, open **Project permissions** or **Repository permissions** to assign the group content permissions.
3. Verify default groups and groups with admin roles; do not assume every organization group automatically has Git permissions.

One person can belong to multiple groups, e.g., **payments-developers** and **oncall-maintainers**. Therefore, removing them from one group may **not revoke all permissions** if another group or direct grant still permits access.

### 6.4. Group Permissions and Git Policies Must Work Together

Suppose the developers group has **Write** on a repository. This permission may allow pushing regular branches, yet the enterprise should still place **branch restrictions** on **main** and require PR reviews and passing builds before merging. **Group permissions** decide who can participate in the resource; **branch restrictions and merge checks** decide the workflow by which code changes are made.

When enabling Bitbucket Pipelines or webhooks, do not grant Admin to all members just to view build status. Grant scoped permissions for those configuring pipelines, runners, secrets, and webhooks; keep integration accounts or tokens separate from human members.

## 7. Canceling Pending Invitations and Resending Invitations

**Canceling an invitation** applies when an invitation **has not yet been accepted or completed**. This is not the way to remove access from an active member.

| Situation | Proper action |
| --- | --- |
| Typo in email or invited wrong person | Cancel pending invitation, verify status, then re-invite the right email |
| Expired or no longer needed invitation | Cancel pending invitation, verify it is no longer pending in related groups |
| Recipient hasn't seen the email | Check email address, Spam/Junk folder, mail filters; can **Resend invitation** |
| Recipient already accepted and has code access | Use the **revoke member/app access** workflow, not just canceling invitation |
| User invited to multiple groups | Check pending invitations in **all** invited groups |

### 7.1. Canceling in a Bitbucket-Administered Workspace

1. Go to **Workspace settings → User groups**.
2. Open each group the email was invited to join.
3. Open the **Invitations pending / Pending invitations** list.
4. Locate the exact email address and select **Cancel invitation**.
5. Check other groups to ensure the email has no remaining pending invitations. If the email was mistyped, only re-invite after handling the old invitation.

Bitbucket support documentation emphasizes removing pending invitations across **all related groups** to completely clear a user's invited status. Menu labels may vary across UI versions.

### 7.2. Canceling in a Workspace Managed by Atlassian Administration

1. Sign in to **admin.atlassian.com** with an appropriate admin role; select the right organization.
2. Go to **Directory → Users**, locate the invited email, and inspect its status.
3. If a **Cancel invitation** action is available, run it on the pending user. If the UI does not provide this action, use the corresponding user/app access management workflow and **verify the invitation is no longer valid**; do not assume legacy Bitbucket menus apply to this workspace.
4. Check Bitbucket app access, related groups, and user lists; if re-inviting is needed, ensure the old invitation has been handled.

Some accounts provisioned via **SCIM or Google Workspace** have their state synced from the IdP. In such cases, changes in Atlassian Admin may need to occur at the identity source or sync policy; sending a standalone invitation email may not resolve the root cause.

### 7.3. Resending Invitations

For Bitbucket-administered workspaces:

- Open **Workspace settings → User groups → [group] → Invitations pending**, select **Resend invitation**.
- If invited from a repository, go to **Settings → User and group access**, find the pending invitation, and select resend.

For Atlassian Administration:

- Under **Directory → Users**, appropriately privileged admins can locate the user and use **Resend invitation** if the option is displayed.
- Not every user access admin role is permitted to resend invitations at the **organization level**; the action may require an organization admin.

Before resending, ask the recipient to check Spam/Junk, corporate filters, email address, **Product Invitations** notification preferences, and whether an organizational mail security tool modified or blocked the email link.

## 8. Revoking Access of Joined Members

When an employee switches teams, a contractor's contract ends, or an account was over-provisioned, **deleting an old invitation does not cut off existing access**.

### 8.1. Revoking at the Minimum Necessary Scope

If a user still works at the company but is no longer involved in project CHECKOUT:

1. Remove that person from the CHECKOUT group (or remove the group permission on the project if changing for the whole group).
2. Remove **direct** permissions at the project/repository if any exist.
3. Check whether they still receive access through another group, the default group, or workspace-level grants.
4. Test permissions with a test account/approved process; verify they cannot read or push to out-of-scope private repositories.

**Note:** removing a user from **Project permissions** does not automatically remove them from the workspace and does not remove permissions granted at the repository level or from another grant path. Do not declare all access revoked after a single removal at the project level.

### 8.2. Removing a Member from a Legacy Workspace

For workspaces still managing users inside Bitbucket:

1. Open **Workspace settings → User directory**.
2. Search for the user.
3. Select **More actions (…) → Remove**.
4. Confirm and verify the user no longer has access to private repositories in the workspace.

This action revokes access to that workspace; it does not delete the user's entire **Atlassian account** across other organizations/services.

### 8.3. Revoking App Access in Atlassian Administration

For workspaces governed by Atlassian Administration:

1. Open **User management** from the workspace or sign in to **admin.atlassian.com**.
2. Select the organization, go to **Directory → Users**, and open the user profile.
3. Locate **Product access / App access** for the relevant Bitbucket workspace.
4. Use **Remove product access** or the corresponding action per UI and admin role.
5. Re-check permissions in Bitbucket, groups, projects/repositories, and integrations managed by that user.

Revoking **Bitbucket app access** only affects the selected app/workspace scope; **Remove user** from the entire organization has broader consequences and is not the default choice if you only want to remove access to one repository.

### 8.4. Safety Checks During Offboarding

When handling departures or compromised accounts, check alongside security governance procedures:

- Whether **SSH keys, API tokens, app passwords/credentials**, or dedicated integration accounts were issued and need revocation/rotation.
- Whether that person had admin access to **Bitbucket Pipelines, deployment variables, runners, or webhooks**.
- Whether any repo is **public**; removing workspace access cannot prevent reading a public repository.
- Whether handover of ownership, PR approvers, pipelines, or deployment keys is required.
- Whether there are non-Bitbucket permissions, e.g., Jira, CI/CD systems, cloud providers, IdP, that the offboarding process must handle separately.

After revocation, save an internal operational record: approver, timestamp, workspace, verified permissions, and outcome. Do not store tokens or secrets in the record.

## 9. Complete Scenario Example

**Context:** A payments engineering team has workspace **payments-team**, project **PAY**, and two repositories **payment-api** and **payment-ui**. New employee **minh@example.com** needs to develop features, while partner **audit@example.com** only needs to read **payment-api** for two weeks.

**Permission design:**

| Person | Group/scope | Permission | Reason |
| --- | --- | --- | --- |
| Minh | **pay-developers** on project PAY | Write | Develop on both repositories |
| Partner | Direct permission on **payment-api** | Read | View only one repository, for the approved duration |
| Project owner | Approved project admin group | Admin on project PAY | Administer permissions and related repositories |

**Execution:**

1. Identify which governance model the workspace uses.
2. Invite Minh using the accurate email; add to **pay-developers** and grant the group **Write** on PAY.
3. Invite the partner with the right scope; avoid accidentally adding them to a default group with **Write** on all repositories.
4. Verify Minh can clone and push a **feature/** branch in payment-api, but cannot push directly to **main** if a branch restriction blocks it.
5. Verify the partner can clone payment-api, **cannot** clone payment-ui, and **cannot** push code.
6. If the partner's email was mistyped as **aduit@example.com**, cancel the pending invitation to the wrong address; confirm no invitations remain across groups, then send again to **audit@example.com**.
7. After two weeks, revoke the partner's **Read** access and verify they can no longer access private repositories; if they were granted app access solely for this purpose, consider revoking app access per the governance model.

**Proof required:** having the right member list **is not enough**. You must verify actual behavior (view/clone/push, opening PRs, repository scope) and remaining effective permission paths.

## 10. Common Issues and Troubleshooting

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Cannot find **Add members** button | Workspace managed by Atlassian Admin or operator lacks permissions | Identify the model in Section 3; check admin role |
| Invitee did not receive email | Typo in email, spam filtering, invitations disabled, mail system block | Verify email, email preferences, filters, and Resend invitation |
| Invitee signed in but sees no repositories | Has workspace/app access only; lacks project/repository permissions | Verify groups and Project/Repository permissions |
| Invitee sees more repositories than expected | Default group/project permissions or another group is too broad | Review default group and inherited/direct grants |
| Canceled invitation once but still shows pending | Email has invitations in other groups | Check and cancel across all related groups |
| Removed project permission but user can still clone repo | Repo-specific permission or another group still exists | Check other permission grant paths and repo public/private status |
| New member can push branches but not **main** | Branch restriction is active | This may be intended policy; use PRs per workflow |
| Deleting default group is blocked | Workspace requires a valid default group | Choose another default group first; check permissions of the new group |
| Invitation status unchanged despite user sync | Identity provisioned from IdP/SCIM or operating in the wrong system | Check provisioning source and app role/group mapping |
| User has app access but Bitbucket returns 403 | Missing content permissions or resource restriction policy | Check repo/project, tokens, and organization policies separately |

## 11. Recommended Governance Workflow

A simple yet controllable process:

1. **Access request:** requester states email, workspace, project/repository, permission level, reason, and expiration date (if any).
2. **Approval:** project owner or accountable lead confirms scope; Admin permissions require separate approval.
3. **Invite:** right administrative system, exact email, and safe default group.
4. **Grant access:** prefer groups at the project level; use repository permissions when narrow scope is needed.
5. **Verify:** run actual tests and record who verified.
6. **Monitor:** review pending invitations periodically; cancel unused invitations or resend after verifying details.
7. **Review/revoke:** when switching teams, ending collaboration, or reaching expiration, remove all necessary permission paths.

**Quick operations checklist:**

~~~text
[ ] Email verified
[ ] Right workspace / right organization
[ ] Identified Bitbucket vs. Atlassian Administration management model
[ ] Approver and clear permission scope documented
[ ] Default group does not expand permissions unexpectedly
[ ] Project/repository permissions granted via appropriate groups
[ ] Tested clone / push / PR according to role
[ ] Pending invitations tracked and handled
[ ] Permission revocation verified across all grant sources
[ ] Checked secrets/tokens and integration permissions during offboarding
~~~

## 12. Relation to Bitbucket Data Center

The **workspace invitation** steps above are for **Bitbucket Cloud**. **Bitbucket Data Center** typically uses the **instance → project → repository** structure, managing users/groups through an internal identity system, directory (e.g., LDAP/AD), or app configuration, and granting permissions at the project/repository level. Menus like **Workspace settings → User groups → Invitations pending** cannot be applied directly to a Data Center instance.

In Data Center, onboarding a new member requires following the workflow of **creating/syncing identity, assigning groups, granting project/repository permissions**, then verifying Git/PR operations. When someone leaves the team, disabling or deleting the account at the identity source and checking related permissions must be coordinated with infrastructure administrators.

## 13. Practice Exercise

You administer workspace **commerce** containing two projects **STORE** and **FINANCE**. Group **store-dev** has Write permission on project STORE; group **finance-admin** has Admin on project FINANCE.

**Requirements:**

1. Invite **tester@example.com** to view STORE code without editing and without viewing FINANCE.
2. An administrator accidentally sent an invitation to **tseter@example.com**. Describe how to cancel that invitation.
3. Partner **partner@example.com** accepted an invitation, was granted direct Read on a STORE repository, and also belongs to **store-dev**. Is it sufficient to remove only the direct Read permission when the partner's contract ends?
4. If the workspace is in Atlassian Administration, who can invite new users, where is app access granted, and where are content permissions granted?
5. If the tester has Read permission but cannot merge a PR, should Admin be granted to fix it?

**Suggested answers:**

1. Create/select a group with **Read** on STORE, or Read permission on the appropriate repository; verify the tester has no FINANCE access and is not in a default group with broad permissions.
2. Check pending invitations under the appropriate governance model; cancel on the exact mistyped email and across all related groups before re-inviting.
3. **Not sufficient.** The partner still has **Write** permission from the store-dev group; group permissions and all other grant paths must be removed, then verified.
4. An appropriate **Organization admin/User access admin** grants user/app access in Atlassian Administration; **Project/Repository permissions** are managed in Bitbucket.
5. **No.** Check PR policies/branch restrictions/merge checks and intended role; never elevate to Admin just to bypass checks.

## 14. Summary and Reference Resources

- Inviting someone to a workspace is the **identity onboarding step**; actual Git capabilities depend on groups, projects, repositories, and branch protection policies.
- Cloud workspaces may manage users in **Bitbucket** or **Atlassian Administration**; identify the right model before acting.
- Grant permissions via groups aligned with job functions and use **Read/Write/Create/Admin** matching the required scope.
- **Cancel invitation** is for pending invitations; joined members require **removing access** at the right permission layers.
- Revoking access must examine **all permission sources**: direct, group, project, workspace/app access, tokens, and integrated systems.

Atlassian documentation for operational reference and UI updates:

1. [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — distinguishing legacy workspaces and workspaces in Atlassian Administration.
2. [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — inviting members, default groups, and controlling invite permissions in Bitbucket.
3. [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — groups, default permissions, changing group permissions, and deleting groups.
4. [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Read/Write/Create/Admin, granting and revoking project permissions.
5. [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/) — repository permissions.
6. [Invite a user — Atlassian Administration](https://support.atlassian.com/user-management/docs/invite-a-user/) — centralized identity management and invitations.
7. [How to remove users from a Bitbucket Cloud workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/) — removing access in both workspace models.
8. [Email notifications not working in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/email-notifications-not-working/) — handling pending invitations and resending emails.
9. [What are default groups in Atlassian?](https://support.atlassian.com/platform-experiences/docs/what-are-default-groups-in-atlassian/) — default groups in Atlassian Administration.

*Version note:* The Bitbucket Cloud and Atlassian Administration UIs continue to evolve. This lesson outlines the two governance flows per Atlassian documentation consulted in **December 2026**; before acting on a live workspace, verify menus, roles, and policies applicable to your organization.
