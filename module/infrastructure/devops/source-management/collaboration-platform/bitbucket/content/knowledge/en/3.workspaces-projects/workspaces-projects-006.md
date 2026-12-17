# Linking a Workspace to an Atlassian Organization

## Learning Objectives

After this lesson, learners can:

1. Explain what roles a Bitbucket Cloud workspace and an Atlassian organization play in the Atlassian Cloud ecosystem.
2. Distinguish linking a workspace to an organization, creating a workspace in an organization, centralized user management, and data migration.
3. Identify the two required roles: Bitbucket workspace admin and Atlassian organization admin.
4. Select the right Atlassian organization before linking, especially when an enterprise has multiple organizations.
5. Perform the **Link Bitbucket** workflow in Atlassian Administration and verify the outcome.
6. Understand the impact of linking on access permissions, user groups, billing, API tokens, Pipelines, integrations, and audit logs.
7. Recognize workspaces that were linked manually, created directly in Atlassian Administration, or automatically linked.
8. Handle cases where a workspace does not appear, admin permissions are missing, the workspace is linked to another organization, or it is a personal workspace.
9. Create an administrative checklist to complete linking in a controlled and auditable manner.

This lesson belongs to the **Workspaces and projects** chapter of the **COLLABORATION_BITBUCKET** module. It focuses on Bitbucket Cloud and how to attach an existing workspace to an Atlassian organization to manage products, access, and operations within the same Atlassian ecosystem.

> **Scope:** The workflow in this lesson is for **Bitbucket Cloud**. It does not apply to self-hosted Bitbucket Data Center or Bitbucket Server. If the enterprise uses Data Center, handle it under the Data Center governance model and a separate Cloud migration plan.

## 1. Understanding Workspaces and Atlassian Organizations

### 1.1. What Is a Workspace?

In Bitbucket Cloud, a workspace is the top-level space for teams to organize repositories, projects, members, and certain collaboration settings. Repositories belong to a workspace, and URLs typically have the form:

```text
https://bitbucket.org/<workspace-id>/<repository-slug>
```

A workspace helps teams:

- Gather repositories for a product, team, or unit.
- Organize repositories into projects.
- Manage members, groups, and access permissions.
- Configure workspace-level security and collaboration settings.
- Track development activity across commits, branches, pull requests, and Pipelines.

The workspace ID appears in repository URLs. Therefore, the workspace ID is a technical identifier that affects links and integrations; do not change it arbitrarily when you only want to change the display name.

### 1.2. What Is an Atlassian Organization?

An Atlassian organization is the administrative scope in Atlassian Cloud. An organization can manage Atlassian apps such as Jira, Confluence, and Bitbucket, along with administrative functions related to:

- App list and subscriptions.
- Organization administration and admin roles.
- Users, managed accounts, and access policies per capability/plan.
- Billing and subscriptions.
- Organization-wide audit logs.
- Integrations with identity providers (IdPs), domains, and Atlassian Guard when configured.

A company may have multiple Atlassian organizations. For example, one organization is used for primary Jira/Confluence products, while another was created during an evaluation or previously self-managed by a team.

### 1.3. What Does Linking a Workspace Mean?

Linking a workspace means attaching an existing Bitbucket Cloud workspace to an Atlassian organization. After linking:

- The workspace appears in the organization's **Atlassian apps** list.
- The organization can manage app relationships, billing, and access according to capabilities rolled out to the workspace.
- Workspace activity can appear in the organization audit log.
- The workspace can access capabilities available to linked workspaces, depending on plan and rollout.

Linking **does not mean moving repositories to a new workspace**, nor is it an operation to import data from Bitbucket Data Center. It is an administrative scope linkage operation.

### 1.4. Distinguishing Easily Confused Concepts

| Concept | Purpose | Is this the Link Bitbucket action? |
| --- | --- | --- |
| Link workspace to organization | Attach an existing workspace to an organization | Yes |
| Create workspace in Atlassian Administration | Create a new workspace directly inside an organization | No need to link that workspace after creation |
| Claim/verify email domain | Verify domain ownership and manage accounts per policy | No |
| Centralized user management | Administer users via Atlassian Administration/IdP per rollout status | Not automatically completed solely by linking |
| Transfer repositories | Move repositories from one workspace to another | No |
| Bitbucket Cloud Migration Assistant | Migrate data from Bitbucket Server/Data Center to Cloud | No |

Do not use the term "migration" to describe linking if no actual data transfer takes place.

## 2. Why Enterprises Need to Link Workspaces

### 2.1. Centralized App Administration

When a workspace appears in Atlassian Administration, the organization gets a single management point to view related Atlassian apps. This is helpful when the enterprise uses Bitbucket alongside Jira Cloud or Confluence Cloud.

### 2.2. Ecosystem-Wide Billing Management

Linking is the foundation for Bitbucket to join Atlassian's new billing experience. Organizations can view product relationships and subscriptions in Atlassian Administration according to the rolled-out billing state.

**Linking does not immediately merge invoices, change payment methods, or start a new trial.** According to Atlassian documentation, Bitbucket's billing remains unchanged immediately after linking; subsequent billing changes depend on Atlassian's transition rollout.

### 2.3. Audit and Control

Activity in a linked workspace can be viewed in the organization audit log. This helps administration teams:

- Track administrative activity across the organization.
- Support incident investigation and change reviews.
- Integrate monitoring/audit workflows with internal systems if APIs and permissions match.

The audit log does not replace all repository, Pipelines, or SIEM logs. Clearly identify which logs are recorded at the organization, workspace, repository, and pipeline levels.

### 2.4. Accessing New Capabilities

Atlassian highlights benefits for linked workspaces, including:

- More centralized user and app administration on Atlassian Cloud.
- Unified billing experience.
- Rovo Dev and Rovo Dev Agents capabilities subject to plan/rollout eligibility.
- Ability to install Forge apps; unlinked workspaces cannot install Forge apps.
- Bitbucket Packages and container registry capabilities announced by Atlassian as upcoming capabilities in current documentation.

Do not assume every feature is immediately available right after clicking Link. Verify plan, permissions, rollout region, and official Atlassian announcements.

## 3. Prerequisites and Required Permissions

### 3.1. Two Required Roles

The operator must simultaneously hold:

1. **Bitbucket workspace admin** on the workspace to be linked.
2. **Atlassian organization admin** on the target organization.

These two permissions belong to two different administrative scopes. A workspace admin is not automatically an organization admin; an organization admin is not automatically a workspace admin of every workspace.

### 3.2. Workspace Admin

A workspace admin has administrative permissions over the workspace, including workspace-level settings and user groups per granted permissions. In the Bitbucket UI, the administrative group is usually identified by the **Admin** badge under User groups.

To check:

1. Sign in to Bitbucket Cloud with the account intended to perform the link.
2. Open the workspace to link.
3. Open **Workspace settings**.
4. Select **User groups**.
5. Identify the group labeled **Admin**.
6. Verify whether your account is in this administrative group.

Menu names may vary slightly by UI and rollout. If Workspace settings or User groups are not visible, check your permissions and the active workspace.

### 3.3. Organization Admin

An organization admin administers the Atlassian organization in `admin.atlassian.com`. This role differs from:

- **Site admin:** administers a specific site.
- **Product admin:** administers a product within granted scope.
- **Billing admin:** manages billing/subscriptions per granted permissions.
- **User access admin:** manages app access permissions per organizational configuration.

Do not assume someone with Billing admin or Product admin permissions can run Link Bitbucket. Verify the exact **Organization admin** role per Atlassian guidance.

### 3.4. If You Only Hold One of the Two Roles

If you are a workspace admin but not yet an organization admin, there are two paths:

**Option A — Be granted Organization admin**

- Contact an existing organization admin.
- Request organization admin permissions if job role and internal policy permit.
- Once granted, sign in again and run the Link Bitbucket workflow.

**Option B — Invite the organization admin to the workspace admin group**

1. In Bitbucket, open **Workspace settings**.
2. Select **User groups**.
3. Select the group labeled **Admin**.
4. Select **Add members**.
5. Enter the organization admin's email.
6. Select **Confirm**.
7. The invitee must accept the email invitation.
8. Once they are a workspace admin, they sign in to Atlassian Administration and perform the link.

Choose the option aligned with your enterprise's least-privilege principle. Do not grant organization admin more broadly than necessary just for one action if you can invite the right organization admin into the workspace admin group.

## 4. Choosing the Right Organization Before Linking

### 4.1. Why Be Careful?

**This cannot be undone via current admin workflows.**

According to Atlassian documentation updated on December 10, 2026, a linked workspace cannot be unlinked or transferred to another Atlassian organization through standard admin actions. This is a current product limitation.

Therefore, picking the wrong organization can create long-term governance problems. Do not click Link without verifying the target organization owner.

### 4.2. Checking Existing Organizations

1. Open `https://admin.atlassian.com/`.
2. Sign in with the company Atlassian account.
3. Review the list of organizations the account has access to.
4. Record organization names and confirm with the internal administration team.
5. Check which organization manages the company's primary Jira Cloud, Confluence Cloud, and Jira–Bitbucket integrations.

If one or more organizations appear, do not default to selecting the first organization in the list.

### 4.3. Organization Selection Criteria

Atlassian recommends prioritizing the organization serving as the center of the enterprise ecosystem:

- Manages primary Jira Cloud and Confluence Cloud.
- Integrated with the company's Active Directory or IdP.
- Hosts Jira–Bitbucket integrations where commits, branches, and pull requests link to Jira issues.
- Has the appropriate admin team, audit procedures, and billing setup.
- Confirmed by product owners and the security team.

| Question | Required evidence |
| --- | --- |
| Is this the company's primary organization? | Confirmation from the Atlassian organization owner/admin |
| Are primary Jira/Confluence here? | App list in Atlassian Administration |
| Is IdP/AD integrated here? | Confirmation from the IAM/Identity team |
| Do Jira–Bitbucket integrations use this organization? | Check app links/integrations and a representative project |
| Do billing and security teams agree? | Confirmation from corresponding owners |

### 4.4. If the Company Does Not Have an Organization Yet

If `admin.atlassian.com` shows no organizations:

1. Confirm you are signed in with the right company Atlassian account.
2. Ask IT/Atlassian administrators whether an organization already exists under another account.
3. Only when the enterprise truly has no organization should an authorized person create one per Atlassian documentation.
4. Name the organization per enterprise convention.
5. Carefully review trial/app screens before confirming; Atlassian may require selecting an app to initialize an organization.
6. After the organization is created, return to the workspace linking workflow.

Do not create a personal test organization to link a company workspace. If the organization creation flow offers a trial for an unneeded app, read the terms and handle the subscription per Atlassian guidance; do not assume a trial creates no future billing obligations.

## 5. Workflow to Link an Existing Workspace

### 5.1. Pre-Action Preparation

Before opening the wizard, verify:

- Correct workspace to link.
- Workspace is an eligible shared/team workspace.
- Operating account is a workspace admin.
- Operating account is an organization admin of the target organization.
- Target organization has been confirmed by its owner.
- Workspace is not already linked to another organization.
- No pending administrative notices or changes are in flight.

If the workspace already appears under **Atlassian apps** of the organization, skip the linking step; do not attempt to re-run the wizard.

### 5.2. Steps in Atlassian Administration

1. Open `https://admin.atlassian.com/`.
2. Select the right Atlassian organization. If the account has multiple organizations, double-check the organization name.
3. In the left menu, select **Apps** or **Atlassian apps** under Apps.
4. In the top-right corner, open the **More actions** (`...`) menu.
5. Select **Link Bitbucket**.
6. On the next screen, read the instructions and select **Next**.
7. Select the Bitbucket workspace to link from the list.
8. Verify that the selected workspace is the exact intended one.
9. Select **Link** to complete.
10. Return to the **Apps / Atlassian apps** page and refresh.
11. Confirm the workspace appears in the organization's app list.

Only link **one workspace at a time** in the current wizard. If you have multiple workspaces, complete and verify each workspace before proceeding to the next.

### 5.3. Process Flowchart

```mermaid
flowchart TD
    A["Verify workspace and organization"] --> B{"Already linked?"}
    B -- "Yes" --> C["Check workspace in Atlassian apps"]
    B -- "No" --> D["Verify both admin roles"]
    D --> E{"Workspace eligible?"}
    E -- "No / not listed" --> F["Check eligibility, workspace type, and Atlassian notices"]
    E -- "Yes" --> G["admin.atlassian.com"]
    G --> H["Select right organization"]
    H --> I["Apps / Atlassian apps"]
    I --> J["More actions > Link Bitbucket"]
    J --> K["Next > select workspace"]
    K --> L["Verify workspace and Link"]
    L --> M["Refresh Atlassian apps"]
    M --> N["Confirm workspace appears"]
```

### 5.4. Post-Linking Verification

The operator records:

- Target organization name.
- Workspace name and workspace ID.
- Date and time of execution.
- Operating account and admin roles.
- Workspace visibility in Atlassian apps.
- Any follow-up notices regarding billing/user management migration.

If required by governance procedures, save a screenshot of the Atlassian apps list and the ticket/change record. Do not include sensitive information or unnecessary user data in audit records.

## 6. What Changes and What Stays the Same?

### 6.1. Effects of Linking

| Item | After linking |
| --- | --- |
| Organization app list | Workspace appears in Atlassian apps |
| Organization audit log | Workspace activity can be viewed in the organization audit log |
| Product governance | Establishes a more centralized governance relationship between the workspace and Atlassian Cloud organization |
| Billing | Foundation for the new billing experience; does not merge invoices immediately at the moment of Link |
| Organization-level features | Workspace may become eligible for Forge apps, Rovo Dev, and new capabilities per plan/rollout |
| Existing user access | Does not automatically remove or reduce existing access permissions |

### 6.2. What Does Not Happen Automatically When Clicking Link

According to Atlassian documentation on workspace linking:

- No users, groups, or workspace data are automatically migrated solely because the March 15, 2026 deadline arrived.
- Linking does not immediately alter the current user list.
- Existing group permissions and admin roles in Bitbucket are not altered solely by the Link action.
- Billing methods do not immediately change, invoices do not automatically merge, and new trials are not automatically activated.
- Existing Pipelines, build processes, integrations, and service accounts continue to run.
- API tokens and service account access are not altered by linking.
- Security settings such as MFA and key/token access remain intact at the time of linking.
- Existing Bitbucket features are not removed and user access is not reduced solely because a workspace is linked.

**Linking is not a data migration or user permission conversion.** Atlassian may roll out the billing engine and centralized user management in phases after linking. Read workspace/organization-specific migration notices before making subsequent administrative changes.

### 6.3. Do Not Confuse Linking with Domain Claiming or Enabling SSO

Linking a workspace to an organization does not by itself:

- Prove enterprise ownership of an email domain.
- Claim/verify a domain in Atlassian Administration.
- Configure SAML SSO or authentication policies.
- Sync groups from an IdP.
- Automatically grant or revoke repository permissions.

These are separate identity/security configurations. If the organization wants domain claim, SSO, SCIM, or Atlassian Guard enabled, design and execute them under a separate IAM workflow.

## 7. Rollout Status and the 2026 Deadline

### 7.1. What Does the March 15, 2026 Deadline Mean?

Current Atlassian documentation updated on **December 10, 2026** states that Bitbucket Cloud workspaces needed to be linked to an Atlassian organization before **March 15, 2026** to continue transitioning to the new billing platform.

This is the deadline to complete the **linking step**, not a data migration date.

The documentation clearly states:

- Starting March 16, 2026, Atlassian automatically creates a new organization if needed and automatically links eligible paid team workspaces that had not been linked yet.
- This does not mean users, groups, or workspace data are migrated immediately on that date.
- There are no immediate functional changes for users solely because the deadline date arrived.

Because this lesson's current date is after the deadline, administrators must **check actual status** in Atlassian Administration rather than assuming a workspace is still waiting for manual linking.

### 7.2. Checking Whether a Workspace Was Automatically Linked

1. Open `admin.atlassian.com`.
2. Select the organization managed by the company.
3. Open **Apps / Atlassian apps**.
4. Search for the workspace by name and workspace ID.
5. If it already appears, record its linked status; there is no need to run Link again.
6. If it does not appear, check whether the workspace falls into an eligible category and read notifications/emails from Atlassian.

### 7.3. Eligibility

Only eligible workspaces appear in the wizard's **Select a workspace to link** list.

If a workspace does not appear:

- Do not immediately conclude the workspace was lost.
- Confirm the signed-in account holds the right admin roles.
- Check whether the workspace is a personal workspace.
- Check whether the workspace is already linked to another organization.
- Review eligibility/rollout notifications from Atlassian.
- Contact Atlassian Support if the workspace is in scope for linking yet still does not appear.

Published documentation states auto-linking applies to **eligible paid team workspaces**. Do not generalize this to every Free workspace, every personal workspace, or every ineligible workspace.

## 8. Personal Workspaces vs. Shared/Team Workspaces

### 8.1. What Is a Personal Workspace?

Personal workspaces are a legacy workspace type automatically created for users by Bitbucket in an earlier era. They have functional limitations and do not support certain organization-level features.

Atlassian confirms **personal Bitbucket workspaces cannot be linked directly to Atlassian organizations**.

### 8.2. Shared/Team Workspace

A shared workspace is one created manually by a user or created inside Atlassian Administration to serve a team/organization.

New workspaces created from Atlassian Administration belong to the organization from the start. They do not need to run Link Bitbucket again.

### 8.3. How to Identify a Personal Workspace

Per Atlassian guidance, one UI indicator to check is:

1. Open the workspace in Bitbucket.
2. Select **Settings** → **Workspace settings**.
3. Locate the **Security** group.
4. If **SSH keys** appears under Security, the workspace is a shared workspace.
5. If SSH keys does not appear in that location, the workspace may be a personal workspace; verify against Atlassian support guidance before concluding.

This is a documented UI indicator and does not replace confirmation from Atlassian Support if a workspace has a different configuration or rollout state.

### 8.4. If You Have a Personal Workspace

Do not try to force a personal workspace into the linking wizard. The proper workflow is:

1. Identify repositories and data to retain.
2. Create a shared/team workspace under the appropriate organization.
3. Plan the transfer of repositories and required content following the **Migrate a Bitbucket Cloud workspace to another workspace** guide.
4. Check members, groups, repository permissions, webhooks, Pipelines, access keys, and integrations after migration.
5. Test clone/fetch/push, pull requests, and automation.
6. Only after verification, retire the old workspace per owner decision.

Migrating a workspace may require manual steps and has data limitations. Do not treat it as equivalent to Link Bitbucket.

## 9. Troubleshooting

### 9.1. Workspace Not Visible in the Selection List

Check in order:

1. Did you select the right organization?
2. Is the current account a workspace admin of the workspace to link?
3. Is that account an organization admin of the target organization?
4. Are you signed in to the wrong personal/company Atlassian account?
5. Is the workspace already linked to another organization?
6. Is the workspace a personal workspace?
7. Is the workspace eligible to appear in the wizard?

Atlassian only displays eligible workspaces in the list. If a workspace is not yet eligible, monitor notifications from Atlassian.

### 9.2. Link Bitbucket Button Not Visible

Possible causes:

- The account lacks the organization admin role.
- The account lacks the workspace admin role.
- The workspace is already linked.
- You are in the wrong organization.
- The organization's UI or rollout does not yet show the action.

Resolution:

1. Confirm admin roles at both scopes.
2. Check Apps → Atlassian apps to see if the workspace is already listed.
3. Try refreshing Atlassian Administration.
4. If still missing, try another browser or a private/incognito window.
5. Ask an organization admin to confirm the linking status.
6. Contact Atlassian Support if permissions are correct yet the action still does not appear.

### 9.3. Workspace Already Exists in the Organization

Open the **Atlassian apps** list and search for the workspace:

- If the right workspace already appears, no further action is needed.
- If creating a new workspace, pick a unique name/ID per Bitbucket requirements.
- Do not create a duplicate workspace just to bypass an "already exists" message.

### 9.4. You Are a Workspace Admin but Not an Organization Admin

Choose one of two paths:

- Ask an organization admin to grant the appropriate role.
- Invite the organization admin to the workspace admin group, wait for them to accept the invitation, and let them perform the link.

Never share admin accounts or passwords so someone else can click Link on your behalf.

### 9.5. Workspace Is Already Linked to Another Organization

Atlassian currently does not support unlinking or transferring a workspace to another organization via standard admin actions.

Actions:

1. Stop and do not create a new organization to retry.
2. Record which organization currently owns the workspace.
3. Verify whether that was the organization intentionally chosen by the enterprise.
4. Contact Atlassian Support to confirm limitations and follow feature request BCLOUD-23320 if needed.
5. Do not delete the workspace or organization to attempt transferring the link; deletion can cause data loss and is not a supported workspace transfer procedure.

### 9.6. Organization Does Not Appear

Check:

- Are you signed in to the right company Atlassian account?
- Does the account hold the organization admin role?
- Did another admin already create an organization for the company?
- Are there multiple organizations with the same or very similar names?

Contact IT/Atlassian admins to verify the primary organization before creating a new one.

### 9.7. Managed Account Is Restricted

If the UI shows a message like "Your administrator now manages your account" or prevents using the account as expected:

- Check whether the current account is managed by another organization.
- Confirm the email/Atlassian account used matches the workspace admin account.
- Do not create a duplicate account to bypass policy.
- Contact the organization admin or Atlassian Support to resolve the managed account state.

### 9.8. Link Completed but Workspace Is Missing from the List

1. Refresh Apps / Atlassian apps.
2. Verify the selected organization.
3. Search by both workspace name and workspace ID.
4. Sign out and sign back in if the UI has not refreshed.
5. Record the timestamp, steps taken, and error message.
6. If it still does not appear, open an Atlassian Support ticket with sanitized details.

## 10. Pre- and Post-Linking Governance Checklist

### 10.1. Before Linking

- [ ] Confirmed this is a Bitbucket Cloud workspace.
- [ ] Verified the workspace is a shared/team workspace.
- [ ] Checked that the workspace is not already in the organization's Atlassian apps.
- [ ] Confirmed the operator is a Bitbucket workspace admin.
- [ ] Confirmed the operator is an Atlassian organization admin.
- [ ] Identified the enterprise's primary organization.
- [ ] Reviewed Jira, Confluence, IdP/AD, and Jira–Bitbucket integrations.
- [ ] Confirmed internal owners agree on the target organization.
- [ ] Understood that a workspace cannot be unlinked/transferred to another org under current limitations.
- [ ] Checked 2026 eligibility notices and auto-link status.

### 10.2. After Linking

- [ ] Workspace appears under Apps / Atlassian apps.
- [ ] Name and workspace ID are correct.
- [ ] Target organization is correct.
- [ ] Existing workspace users and groups remain verified.
- [ ] Repository permissions show no unexpected changes.
- [ ] Existing Pipelines and integrations continue working.
- [ ] API tokens/service accounts were not unexpectedly changed.
- [ ] MFA and key/token access remain configured as expected.
- [ ] Billing/subscription checked per rollout state, without assuming merged invoices.
- [ ] Organization audit log can be inspected if plan/permissions support it.
- [ ] Ticket or change record logs the outcome.

### 10.3. Suggested RACI Matrix

| Activity | Workspace admin | Organization admin | IAM/Security | Billing admin |
| --- | --- | --- | --- | --- |
| Verify workspace | R | C | I | I |
| Select organization | C | A/R | C | C |
| Grant workspace admin | A/R | C | I | I |
| Execute Link Bitbucket | R | A/R | I | I |
| Verify user/group access | R | A/C | C | I |
| Verify IdP/SSO policy | C | C | A/R | I |
| Verify billing | I | C | I | A/R |
| Retain evidence/audit | R | A | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Adjust according to internal structure and policy.

RACI is an organizational assignment model; the person directly running the **Link Bitbucket** wizard must still simultaneously hold both workspace admin and organization admin roles. If two different people hold those two roles, grant the appropriate permissions before executing; never share admin accounts.

## 11. Hands-On Exercise: Linking a Workspace in a Test Environment

**Objective:** Execute the workflow to link a Bitbucket Cloud sandbox shared/team workspace to an approved test Atlassian organization.

**Prerequisites:** Learners must be granted workspace admin and organization admin in the lab environment. Do not perform this on a company workspace or production organization without owner approval.

### Part A — Determine Scope

1. Sign in to Bitbucket Cloud.
2. Record the workspace name and workspace ID.
3. Check Workspace settings → User groups.
4. Confirm the lab account belongs to the Admin group.
5. Confirm the workspace is a shared/team workspace.
6. Open Atlassian Administration and record the target organization.
7. Confirm the account has the organization admin role.

### Part B — Select the Organization

1. Check which Atlassian apps are already in the organization.
2. Confirm the organization is the designated lab organization.
3. Document the reason for selecting this organization.
4. Confirm the instructor approved, since the action cannot be self-unlinked.

### Part C — Perform the Link

1. Go to `admin.atlassian.com`.
2. Select the lab organization.
3. Open Apps → Atlassian apps.
4. Select More actions (`...`) → Link Bitbucket.
5. Select Next.
6. Select the sandbox workspace.
7. Verify the workspace name/ID.
8. Select Link.
9. Refresh Apps / Atlassian apps.

### Part D — Verify

1. Confirm the workspace appears in the app list.
2. Re-check members and groups in Bitbucket.
3. Check repository access of the lab account.
4. Run a read-only Git operation such as cloning/fetching a test repository.
5. Check a sandbox pipeline if the repository has one configured.
6. Confirm no unexpected changes to integrations, service accounts, or API tokens.
7. Check the organization audit log if the lab plan/permissions support it.

### Part E — Lab Report

```text
LAB: Link Bitbucket workspace to Atlassian organization
BITBUCKET_PLATFORM: CLOUD
WORKSPACE_NAME: <LAB_WORKSPACE_NAME>
WORKSPACE_ID: <LAB_WORKSPACE_ID>
WORKSPACE_TYPE: <SHARED_TEAM_OR_PERSONAL>
WORKSPACE_ADMIN: <ACCOUNT_ALIAS>
ORGANIZATION_NAME: <LAB_ORG_NAME>
ORGANIZATION_ADMIN: <ACCOUNT_ALIAS>
ELIGIBILITY: <ELIGIBLE_NOT_ELIGIBLE_ALREADY_LINKED>
LINK_ACTION: <MANUAL_AUTO_LINK_ALREADY_LINKED>
LINKED_AT: <TIMESTAMP_AND_TIMEZONE>
WORKSPACE_VISIBLE_IN_ATLASSIAN_APPS: <YES_NO>
USER_ACCESS_CHECK: <PASS_FAIL>
GROUP_PERMISSION_CHECK: <PASS_FAIL>
REPOSITORY_ACCESS_CHECK: <PASS_FAIL>
PIPELINE_INTEGRATION_CHECK: <PASS_FAIL_NOT_AVAILABLE>
AUDIT_LOG_CHECK: <PASS_FAIL_NOT_AVAILABLE>
IRREVERSIBLE_LIMITATION_ACKNOWLEDGED: YES
ISSUES: <NONE_OR_DESCRIPTION>
```

### Acceptance Criteria

| Criterion | Passing evidence |
| --- | --- |
| Scope | Accurately identifies Bitbucket Cloud and workspace type |
| Roles | Holds both workspace admin and organization admin |
| Organization | Selects the right lab organization with confirmation |
| Linking | Completes wizard or proves already auto-linked |
| Verification | Workspace appears in Atlassian apps |
| Access | User/group/repository access verified |
| Operations | Pipelines/integrations verified where present |
| Governance | Acknowledges inability to unlink/transfer and saves report |

## 12. Self-Check Questions

**1. What is a workspace in Bitbucket Cloud?**  
It is the top-level space for organizing repositories, projects, members, and collaboration settings.

**2. What role does an Atlassian organization serve?**  
It is the administrative scope for Atlassian Cloud apps and governance capabilities such as users, apps, billing, and audit.

**3. Is linking a workspace the same as moving repositories to another workspace?**  
No. It is the operation of attaching an existing workspace to an organization.

**4. Who is allowed to execute Link Bitbucket?**  
A user who is simultaneously a Bitbucket workspace admin and an Atlassian organization admin.

**5. Is a workspace admin automatically an organization admin?**  
No. These are two roles at two different administrative scopes.

**6. Is an organization admin automatically a workspace admin?**  
No. They must be granted admin permissions on the specific workspace.

**7. Where is the Link Bitbucket button located?**  
In Atlassian Administration, select Apps/Atlassian apps, open More actions (`...`), then select Link Bitbucket.

**8. Why must you choose the right organization before linking?**  
Because a linked workspace cannot be unlinked or transferred to another organization via standard admin actions.

**9. Can multiple workspaces be linked at once?**  
The current wizard processes one workspace at a time.

**10. How do you know a workspace is linked?**  
Check whether the workspace appears in the organization's Atlassian apps list.

**11. What if a workspace does not appear in the wizard?**  
Check admin roles, signed-in account, workspace type, and eligibility; only eligible workspaces appear.

**12. Can a personal workspace be linked directly?**  
No. Atlassian confirms personal workspaces cannot be linked directly to an organization.

**13. What should be done for a personal workspace to use organization capabilities?**  
Create a shared/team workspace and plan to migrate repositories/content following Atlassian guidance.

**14. Does a workspace newly created in Atlassian Administration need Link Bitbucket?**  
No. The workspace was created inside the organization from the beginning.

**15. Is the March 15, 2026 deadline a data migration date?**  
No. It is the deadline to complete the linking step, not a user/group/data migration date.

**16. How does Atlassian handle unlinked eligible paid team workspaces starting March 16, 2026?**  
Atlassian may automatically create an organization if needed and automatically link unlinked eligible paid team workspaces.

**17. Does auto-linking mean all Free or personal workspaces are linked?**  
No. Documentation specifies eligible paid team workspaces; do not extrapolate to all workspace types.

**18. Does linking delete existing users or groups?**  
No. Linking by itself does not alter existing user access, group permissions, or admin roles.

**19. Does linking immediately change billing?**  
No. Billing methods do not immediately change, merge invoices, or activate a trial solely from the Link action.

**20. Does linking stop Pipelines?**  
No. Atlassian states existing Pipelines, build processes, and integrations continue working after linking.

**21. Are API tokens and service accounts reset?**  
Not by the linking action; existing API tokens and service account access remain intact.

**22. Does linking automatically enable SSO or claim a domain?**  
No. Domain verification, SSO, SCIM, and Atlassian Guard are separate identity/security configurations.

**23. What is the audit benefit of linking?**  
Workspace activity can appear in the organization audit log, assisting organization-wide governance and investigations.

**24. If a company has multiple organizations, which one should be chosen?**  
Prioritize the central organization managing primary Jira/Confluence, IdP/AD, and main Jira–Bitbucket integrations.

**25. What if I am a workspace admin but not an organization admin?**  
Ask an organization admin to grant the appropriate role, or invite them to the workspace admin group so they can perform the link.

**26. If a workspace was linked to the wrong organization, can you fix it yourself?**  
No. Unlinking/transferring via standard admin actions is currently unsupported; contact Atlassian Support to confirm limitations.

**27. Should you delete an organization to move a workspace to another organization?**  
No. Deleting an organization/workspace can cause data loss and is not a supported way to transfer a link.

**28. What should you check if the Link Bitbucket button is missing?**  
Check both admin roles, the currently selected organization, linked status, and try reloading the UI.

**29. Does linking reduce Bitbucket features or user access?**  
No. Atlassian documentation states linking does not remove Bitbucket features and does not reduce user access.

**30. What should be verified after linking?**  
Workspace presence in Atlassian apps, right organization, users/groups/repository permissions, Pipelines/integrations, and change record documentation.

## References

1. [Linking Your Bitbucket Cloud Workspace to an Atlassian Organization — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) — Link Bitbucket workflow, two admin roles, eligibility, 2026 deadline, and unlink/transfer limitations. Document updated December 10, 2026.
2. [Add a new Atlassian app or collection to your organization — Atlassian Support](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/) — Workspace linking, impact on users/groups, billing, integrations, security, and troubleshooting.
3. [What is a workspace? — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — Workspace concept and the workspace model administered in Atlassian Administration.
4. [Join or create a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/) — Creating a new workspace in an organization via Atlassian Administration.
5. [Difference between shared and personal workspaces — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/difference-between-shared-and-personal-workspaces/) — Differences between personal/shared workspaces and how to identify them.
6. [Migrate a Bitbucket Cloud workspace to another workspace — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — Personal workspace limitations and migrating content to a shared workspace.
7. [How to remove or unlink a Bitbucket workspace from an organization — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-or-unlink-already-linked-bitbucket-workspace-from-an-organization/) — Confirmation that unlinking or transferring a workspace to another organization is currently unsupported.
8. [Grant access to a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — Managing workspace and repository access permissions.
9. [Manage your plan and billing — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/) — Managing Bitbucket Cloud billing and subscriptions.

## Summary

**Linking a Bitbucket workspace to an Atlassian organization attaches an existing workspace to the Atlassian Cloud governance scope.** The operator must hold both Bitbucket workspace admin and Atlassian organization admin roles. Before opening **Apps → Atlassian apps → More actions → Link Bitbucket**, verify the right organization because a linked workspace currently cannot be unlinked or transferred to another organization through standard admin actions. After linking, the workspace appears in the app list and can send activity to the organization audit log; the action itself does not migrate users/groups, alter current permissions, reset API tokens, stop Pipelines, or immediately merge billing. Per documentation updated in December 2026, the March 15, 2026 deadline has passed and Atlassian automatically links eligible paid team workspaces starting March 16, 2026. Personal workspaces cannot be linked directly; content must be migrated to a shared/team workspace via a separate workflow. Always check eligibility, verify linked status, and retain administrative evidence after the operation.
