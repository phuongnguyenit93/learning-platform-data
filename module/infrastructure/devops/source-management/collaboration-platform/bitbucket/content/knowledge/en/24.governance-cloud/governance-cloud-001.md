# Distinguishing Atlassian Organization Administration from Workspace Administration

In **Bitbucket Cloud**, not everyone with “admin” in their title has permission to manage everything. An **Atlassian Organization admin** controls the Atlassian organization at the identity, app, and security level; a **Bitbucket workspace admin** focuses on the Git collaboration space, projects/repositories, groups, and development settings. In addition, there are **user access admin**, **app admin**, **project admin**, **repository admin**, and **billing admin**, each with its own scope.

This distinction is especially important since Bitbucket Cloud joined **Atlassian Administration**: there are now **workspaces created directly in Atlassian Administration** and **legacy Bitbucket workspaces linked to an organization**. Both can appear in `admin.atlassian.com`, but **their member and role management workflows are not uniform**. Confusion easily leads to missing access permissions, source code exposure from overly broad Admin grants, or weakened controls over branches, pull requests, code reviews, merge checks, Pipelines, webhooks, and runners.

This lesson belongs to the **Cloud Governance** chapter of the **`COLLABORATION_BITBUCKET`** module: organizing development collaboration on Bitbucket through workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.

> **Scope:** Bitbucket **Cloud** and Atlassian **Cloud**, not directly applicable as-is to Bitbucket Data Center. Workflows and menu names are based on Atlassian documentation reviewed as of December 2026. Setting locations, permissions, and features depend on the **workspace type, user management model, Bitbucket plan, Atlassian Guard plan, and billing experience**. All organization, workspace, and user names in the examples are fictional.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an Atlassian organization, managed accounts, a Bitbucket workspace, a project, and a repository.
2. Explain the scope of an **Organization admin** versus a **workspace/app admin**.
3. Identify **User access admin**, **Unit admin**, **Site admin**, **project admin**, **repository admin**, and **billing admin**.
4. Distinguish between a workspace **provisioned in Atlassian Administration** and a **legacy/linked** workspace.
5. Determine where app access, workspace membership, and Git Read/Write/Admin permissions are granted.
6. Understand why organization admin privileges **do not automatically grant read access to every private repository**.
7. Structure onboarding/offboarding using the principle of least privilege.
8. Distinguish SSO, SCIM, managed account, and Atlassian Guard policies from Bitbucket branch restrictions/merge checks.
9. Separate administrative responsibilities and review audit logs at the appropriate layer.
10. Plan a legacy workspace linking scenario, permission testing, and troubleshooting without making arbitrary changes in production.

## 2. Governance Layers in the Bitbucket Cloud Ecosystem

~~~mermaid
flowchart TD
    A["Atlassian organization"]
    I["Managed accounts / app access / security"]
    W["Bitbucket Cloud workspace"]
    P["Bitbucket project"]
    R["Git repository"]
    C["Branches / PR / Pipelines / deployments"]
    A --> I
    A --> W
    W --> P
    P --> R
    R --> C
    I -. "Identity and app access permissions" .-> W
~~~

| Layer | Managed Assets | Common Operations |
| --- | --- | --- |
| **Organization** | Atlassian accounts, apps, domains, security policies, admin roles | Verify domain, manage accounts, app access, authentication policy |
| **Workspace** | Bitbucket collaboration space and shared configuration | Organize projects, workspace settings, groups or app roles depending on workspace type |
| **Project** | Collection of repositories sharing workflows | Project permissions, default reviewers, branching model |
| **Repository** | Git code, branches, PRs, webhooks, pipelines | Read/Write/Admin permissions, branch restrictions, merge checks |
| **CI/deployment** | Runners, environments, release credentials | Protect secrets, deployment access, workload isolation |

**Rule:** A role at an upper layer **does not automatically equate to all content permissions at a lower layer**. You must verify the **specific role and the actual authorization system**.

## 3. What Does an Atlassian Organization Admin Manage?

**Organization admin** is the highest administrative role within the scope of an **Atlassian organization**. According to Atlassian documentation, they can:

- Manage users, groups, and access to Atlassian apps according to the user management model.
- Verify company domains and claim **managed Atlassian accounts**.
- Manage the lifecycle of managed accounts, such as updating, deactivating, or deleting them when eligible.
- Designate and manage other organization admins.
- Configure authentication/security policies, SAML SSO, and provisioning via IdP/SCIM where features are available.
- Add apps to the organization and view linked workspaces.
- View audits and administer organization configurations according to plan and permission scope.
- Coordinate with billing and app owners; specific billing permissions depend on the billing experience.

**What must not be inferred:** The Organization admin role title **does not automatically grant Git Read/Write access to every private repository**. Atlassian may grant additional app roles to organization admins in certain products, but you must distinguish the **organization role** from the **app/content permissions actually held**.

### 3.1. Managed Accounts and External Users

- **Managed account:** The organization verifies an email domain and **claims** the account. Org admins have management authority according to permitted policies.
- **External/unmanaged account:** An account not managed by the organization; the organization can grant or revoke app access, but **cannot unilaterally delete a partner's entire personal account**.
- **Domain verification** alone is not enough if an account has not been claimed.
- For SSO/SCIM features and Atlassian Guard authentication policies, check the plan and account scope before applying them.

For example, if a contractor `partner@example.net` participates in PR reviews, an org admin can manage their app access but does not have the authority to edit their profile or delete a personal Atlassian account owned by another party.

Sources: [What are managed accounts?](https://support.atlassian.com/user-management/docs/what-are-managed-accounts/); [What are the different types of admin roles?](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/).

## 4. What Does a Bitbucket Workspace Admin Manage?

A workspace is where development teams organize repositories and projects. Depending on the workspace generation and specific role, an administrator can:
- Configure workspace details and settings.
- Manage workspace groups/permissions in the legacy Bitbucket model.
- Delegate project and repository administration.
- Manage Bitbucket settings related to private content, access controls, or plans when holding sufficient permissions.
- Coordinate administration of branch permissions, merge checks, repository webhooks, Pipelines, access tokens, and runners.
- View workspace audit/activity if supported by the feature set.

**A workspace admin does not automatically become an Organization admin.** Workspace administrative privileges do not allow verifying company domains, managing all managed accounts in the organization, or changing authentication policies across other Atlassian apps.

### 4.1. Do Not Confuse Workspace Admin with Repository Admin

A **Repository Admin** on `payments-api` has strong permissions over that repository, such as editing settings, managing access, and deleting the repo. However, this role does not grant permissions to administer other workspaces or SAML SSO.

A **Project Admin** administers a project and its repositories according to Bitbucket's permission model; they are not an org admin.

### 4.2. Comparison Table

| Activity | Organization Admin | Bitbucket Workspace/App Admin |
| --- | --- | --- |
| Verify domain and claim managed accounts | Yes, per organization permissions | Not solely from a workspace role |
| Configure SAML/SSO/SCIM | Yes, when supported by the plan | Not solely from a workspace role |
| Grant access to the Bitbucket app | Yes, per org model | Depends on whether workspace is new or legacy |
| Grant Read/Write access to a private repository | Not automatically inferred from org role | Via Bitbucket content permissions per existing rights |
| Manage projects and repositories | Does not automatically have access to all Git repos | Can manage or delegate per workspace/project role |
| Modify branch restrictions/merge checks | Does not automatically have repo permissions | Requires corresponding project/repository permissions |
| Manage workspace settings | Not automatically a legacy workspace admin | Yes, when permitted by role |
| Change managed-account MFA/SSO policies | Yes, per organization policies | No |
| Manage Bitbucket Premium private-content controls | Not solely due to org role | Requires Bitbucket permissions and an eligible plan |
| View organization audit | Yes, per plan/role | Does not automatically have organization audit access |
| Billing | Limited, depends on billing experience | Depends on role and workspace model |

## 5. Two Types of Workspaces: The Most Important Difference

This is the area that most commonly causes confusion in Bitbucket Cloud today.

### 5.1. Workspaces Created in Atlassian Administration

For an **org-provisioned** workspace:
- Created from `admin.atlassian.com`, typically via **Apps → Atlassian apps → Add app → Bitbucket**.
- **User management and user invitations** for the workspace are managed through **Atlassian Administration**.
- Permission to grant **Bitbucket app access** and assign workspace/app admin roles belongs to authorized admin roles in Atlassian Administration, such as org admin or user access admin depending on function.
- **Project/repository content permissions are still configured in Bitbucket**.
- Non-admins cannot send member invitations on their own as in the old Bitbucket UI.
- According to Atlassian documentation, built-in Bitbucket issues/wikis are not supported in this workspace type; use Jira/Confluence when needed.

Someone added to the Bitbucket app is not guaranteed to be able to read a private repository. These are **two separate permission-granting steps**.

### 5.2. Legacy Workspaces Linked to an Atlassian Organization

For a **Bitbucket-administered legacy** workspace:
- Originally created with members, user groups, and admin roles managed within Bitbucket.
- Can be **linked** to an Atlassian organization to appear in Atlassian Administration and support certain governance/audit capabilities.
- Upon linking, **existing users, groups, repository permissions, and Bitbucket admin roles remain intact**.
- Linking **does not automatically convert** the workspace into the org-provisioned type.
- Pipelines, integrations, service accounts, and API tokens **do not automatically change** due to linking.
- Existing billing/invoicing models **do not automatically merge** with other products immediately after linking.

Atlassian documentation announced a requirement for legacy workspaces to link to an organization before **15/03/2026**. This milestone has **already passed** as of December 2026; when reviewing an older workspace, you must verify its actual link status.

### 5.3. Matrix of the Two Models

| Criterion | Org-provisioned Workspace | Linked Legacy Workspace |
| --- | --- | --- |
| Where created | Atlassian Administration | Bitbucket Cloud previously |
| Can appear under Atlassian apps? | Yes | Yes |
| App user management/invitations | Atlassian Administration | Legacy group/membership permissions remain in Bitbucket per linking docs |
| Workspace admin role assignment | Via Atlassian Administration per new model | Legacy roles are preserved |
| Project/repository permissions | Bitbucket | Bitbucket |
| Does linking change users/groups/roles? | Not applicable | **No** |
| Does linking automatically change Pipelines/tokens? | Not applicable | **No** |
| Does linking automatically consolidate billing? | Not applicable | **No** |
| Does linking convert the governance model? | Not applicable | **No** |

**Warning:** Seeing a workspace listed in `admin.atlassian.com` is **not sufficient** to conclude it was provisioned in Atlassian Administration. It may simply be **linked**.

Sources: [What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/); [Add a new Atlassian app or collection](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/).

## 6. How to Identify the Workspace Type in Use

Before changing permissions:

1. Verify the workspace ID and owning organization.
2. Ask the owner whether the workspace was **created via Atlassian Administration** or created directly in Bitbucket previously.
3. Open `https://admin.atlassian.com` and check the workspace under **Apps → Atlassian apps**; note the status, but do not stop there.
4. Check **User management**: does the ability to invite users/assign admins reside in Atlassian Administration or legacy Bitbucket settings?
5. For a legacy workspace, check **Workspace settings → User groups** and the roles still managed within Bitbucket.
6. For an org-provisioned workspace, check app roles/default groups in Atlassian Administration; content permissions are still checked in Bitbucket.
7. Explicitly record the workspace type in the runbook/inventory to avoid following tutorials meant for the other type.

If the type has not yet been determined, **do not delete groups or switch admin roles** just to test the UI. Verify with the organization/workspace owner.

## 7. Other Atlassian Administration Roles

In addition to Organization admin, Atlassian provides other roles (which may vary depending on the user management experience):

| Role | Typical Scope | Limitations |
| --- | --- | --- |
| **Organization admin** | Organization-wide users/apps/security | Does not automatically get Git content access |
| **Unit admin** | Users and apps within a delegated **unit** | Does not manage org-wide security |
| **Site admin** | Administer sites/apps within assigned scope | Not automatically a Bitbucket workspace admin |
| **User access admin** | Grant/revoke app access within scope | Cannot automatically use or edit app content |
| **App admin** | Administer settings of a specific app | Does not automatically manage domain/organization security |
| **Billing admin** | Invoices/subscriptions per billing experience | Cannot automatically edit repositories |
| **Project admin** | Bitbucket project and associated repositories | Cannot automatically administer org/other workspaces |
| **Repository admin** | A single Bitbucket repository | Cannot automatically administer the entire organization |

An individual can hold **multiple roles**, but each granted role and its justification must be documented. For org-provisioned Bitbucket, app/admin roles can be managed in Atlassian Administration; for legacy linked workspaces, legacy roles remain part of the Bitbucket model.

### 7.1. A Role Is Not Content Permission

Atlassian documentation emphasizes:
- The Organization admin role **by itself does not grant app content access**. The platform may attach additional app roles depending on the governance mechanism, so you must verify actual effective access.
- A User access admin can manage who uses an app, **without automatically being able to view source code**.
- App/admin roles and project/repository permissions are distinct scopes.

**Do not grant Organization admin to a developer just so they can edit a repository.** Grant repo Write or Admin strictly as needed.

Source: [What are the different types of admin roles?](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/).

## 8. Where Administrative Tasks Are Performed

### 8.1. Atlassian Administration

~~~text
https://admin.atlassian.com
~~~

Depending on the specific role and organization:
- **Directory / Users:** view accounts, app access, and roles.
- **Directory / Domains:** verify domains, claim accounts.
- **Security:** authentication policies, SSO, SCIM/provisioning per subscription.
- **Apps → Atlassian apps:** add a new Bitbucket workspace or check/link a legacy workspace with sufficient permissions.
- **Admin roles / Billing / Audit:** depending on permissions and the organization's interface.

Menu names may vary because Atlassian has **centralized/original user management** and **units** mechanisms. If a button is missing, check your role and management model before concluding there is a software bug.

### 8.2. Bitbucket Cloud

In Bitbucket:
- Open the target workspace → **Settings → Workspace settings**.
- For legacy workspaces, check **User groups**, default access, and workspace settings.
- Open **Project settings** to manage project-level permissions, branching model, and other rules.
- Open **Repository settings** to check user/group access, branch restrictions, merge checks, webhooks, and Pipelines.
- Check **Access controls** for private content if supported by the workspace/plan.

### 8.3. Ask the Right Person, Change in the Right Place

| Request | Governance Location / Layer |
| --- | --- |
| Verify company email domain | Atlassian Organization admin |
| Request SSO/SCIM | Org admin + security team, per Guard plan |
| Invite user to an org-provisioned workspace | Atlassian Administration admin with user/app access permissions |
| Add user to a legacy workspace | Bitbucket legacy workspace admin per current UI |
| Grant Read/Write to a private repository | Bitbucket project/repository content permissions |
| Change default repository access in a legacy group | Bitbucket Workspace settings → User groups |
| Protect `main` and require reviews/CI | Bitbucket project/repository branch/merge settings |
| View organization audit | Atlassian Administration, per role/plan |
| View workspace audit | Bitbucket workspace audit, per permission/plan |
| Change plan/billing | Billing/workspace owner per model |

## 9. Project and Repository Permissions Are Not Organization Admin Rights

### 9.1. Repository Permissions

Bitbucket Cloud commonly uses:
- **Read:** view and clone granted private repositories, subject to policies.
- **Write:** can contribute/push code but remains subject to branch restrictions.
- **Admin:** edit repository settings and permissions; can delete the repository.

Do not grant repo Admin when a user only needs to create PRs or push feature branches.

### 9.2. Project Permissions

Project permissions are hierarchical:
- **Read**: access repositories belonging to the project per policy.
- **Write**: contribute to repositories belonging to the project.
- **Create**: can create repositories within the project.
- **Admin**: administer the project and corresponding repositories.

Granting **Project Admin** can impact many repositories, so it requires clear ownership and strict review. Each project should have an accountable owner and well-defined access groups.

### 9.3. Default Groups Are Not Repository-Specific Permissions

For legacy workspaces:
- User groups can have **workspace permissions** and **default repository access**.
- Default access can affect **newly created** repositories.
- Changing a group or default access does not automatically imply modifying all individual permissions on older repositories.
- Do not set a group with **workspace admin** privileges as the default group for new users.
- For org-provisioned workspaces, check default app roles/groups in Atlassian Administration; still verify repository permissions in Bitbucket.

Sources: [Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/); [Grant repository access](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/); [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/).

## 10. At Which Layer Are Branches, PRs, Pipelines, and Runners Protected?

An Organization admin can manage user identities, but cannot automatically replace repository-level **quality gates**:
- **Branch restrictions:** restrict who can push/merge, protecting `main` and release branches.
- **Merge checks:** require passing builds, approvals, and resolved tasks per policy/plan.
- **Review policy:** code authors cannot self-approve high-risk changes.
- **Pipelines:** protect YAML/scripts/secured variables; prevent unapproved PRs from reading production secrets.
- **Runners:** restrict repo/workspace scope and isolate execution environments.
- **Webhooks/OAuth:** scopes and secrets, owners, rotation, revocation mechanisms.
- **Deployment:** environment permissions, approvals, and short-lived credentials.

### 10.1. Payments Example

The Payments team wants:
1. Developers to push `feature/*`.
2. Nobody outside the release group to push directly to `main`.
3. PRs to have appropriate reviews and tests.
4. Only jobs on the release branch after approval to publish artifacts.

**Where to implement:** repo/project permissions, branch restrictions, merge checks, Pipelines/deployment settings. **Do not solve this by adding Organization admins**.

### 10.2. Service Plan Note

Some merge checks can only be **suggested** on lower plans, while the ability to **enforce all checks** requires the Bitbucket Premium plan. Do not write internal policies stating “every PR is guaranteed to be blocked” without verifying the actual plan and settings.

## 11. Organization Security and Bitbucket Are Two Layers

### 11.1. Organization Level: Identity and Authentication

Organization admins coordinate:
- Managed accounts and external users.
- Authentication policies, SSO/MFA, and app access grants.
- User provisioning/deprovisioning via IdP if available.
- Security configuration and organizational audits.

**Atlassian Guard** may be required for SAML SSO, identity/security governance mechanisms, or advanced auditing. Do not assume every workspace has Guard simply because it is on Atlassian Cloud.

### 11.2. Bitbucket Premium: Protecting Private Content

Atlassian documentation states that **Bitbucket Cloud Premium** can require:
- Users accessing private content to have two-step verification enabled.
- Private content access only from **allowlisted IPs**.
- Restricting public content in the workspace if needed.

These rules protect **private source and Git data**; some metadata such as PR titles/comments **may not be protected under the same scope**. Verify the UI and plan details.

**Do not confuse them:** Org-level SSO does not automatically protect `main`; workspace IP allowlisting does not automatically manage managed accounts; merge checks do not replace MFA.

Sources: [Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/); [Verify a domain to manage accounts](https://support.atlassian.com/user-management/docs/verify-a-domain-to-manage-accounts).

## 12. Linking a Legacy Workspace to an Organization: Both Permissions Required

### 12.1. Prerequisites

To **link a Bitbucket workspace to an Atlassian organization**, documentation requires the operator to hold **both simultaneously**:
- **Organization admin** of the target organization.
- **Workspace admin** of the Bitbucket workspace to be linked.

If each person only holds one role, the two administrators must coordinate. Temporarily granting the second role must have explicit approval and a clear expiration window.

### 12.2. General Steps

1. Verify the organization/workspace IDs and owners.
2. Select an account holding both org admin and workspace admin per policy.
3. Go to `https://admin.atlassian.com` and select the target organization.
4. Open **Apps → Atlassian apps**.
5. Select **More actions → Link Bitbucket** (UI labels may vary).
6. Select the correct workspace, verify details, and confirm.
7. Refresh the apps list and verify the link status.
8. Record audit details: operator, timestamp, owner, ticket.
9. Re-verify groups, repository access, pipelines, integrations, and billing.
10. Revoke temporary admin privileges if no longer needed.

**What linking does NOT do:** It does not automatically convert a legacy workspace to org-provisioned user management; does not automatically alter Bitbucket members/groups/roles; does not automatically consolidate billing; and does not automatically modify API tokens/Pipelines/integrations.

Sources: [Add a new Atlassian app or collection](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/); [Linking Bitbucket Cloud workspace to an Atlassian Organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/).

## 13. Creating a New Workspace vs. Linking a Legacy Workspace

### 13.1. Creating a New Workspace

Per current documentation:
1. An Organization admin or authorized user opens `admin.atlassian.com`.
2. Selects the appropriate organization.
3. Opens **Atlassian apps → Add app → Bitbucket**.
4. Names the workspace and notes the generated workspace ID.
5. Completes workspace creation or submits an approval request if policy restricts workspace creation.
6. Assigns workspace app access/admin roles per the new model.
7. Configures project/repository content permissions and security settings in Bitbucket.

### 13.2. Do Not Treat Linking as Migration/Conversion

If a legacy workspace has been linked, that **does not** create a new workspace and does not automatically change the model. Atlassian currently describes **conversion between Bitbucket-administered and org-provisioned workspaces** as a separate capability not supported as a routine operation per the “What is a workspace?” page. Do not delete and recreate a workspace to “convert” it without a formal migration plan.

## 14. User Lifecycle: Onboard, Move, Offboard

### 14.1. Onboarding a Developer

Suppose developer `dev@acme.example` needs to work on repo `payments-api`:
1. IAM identifies the managed/external account and authentication policy.
2. An authorized admin grants **Bitbucket app/workspace access** according to the workspace model.
3. The repo/project owner grants sufficient **Write** access; do not grant Admin.
4. Branch `main` is protected; the developer works on `feature/*`.
5. Test permissions: cloning, pushing a branch, and opening a PR succeed.
6. Negative test: cannot edit repo settings, bypass branch restrictions, or merge bypassing checks if enforcement is enabled.
7. Record owner/review date.

**Two separate steps:** having app access and having repo permission.

### 14.2. Moving Teams or Switching Projects

- Revoke old repo/project permissions if no longer needed.
- Grant new permissions via project groups instead of scattered individual grants.
- Audit any existing Workspace Admin, Project Admin, and Repository Admin privileges.
- Audit related tokens/SSH keys/service credentials.
- Check Pipelines/deployment permissions and reviewer lists.

### 14.3. Offboarding a Managed Account

Simply disabling an account at the Identity Provider is **not enough** if bot tokens or resource credentials remain.

| Layer | Tasks |
| --- | --- |
| Identity | Deactivate the managed account or remove app access appropriate to the account type. |
| Organization | Remove admin roles, app memberships, group/SCIM allocations. |
| Workspace | Remove membership/roles in the correct control plane for the workspace type. |
| Project/repository | Remove individual permissions and unneeded groups. |
| Credentials | Check personal API tokens, SSH keys, workspace/project/repo tokens, OAuth grants, deploy keys. |
| Pipelines/runner | Rotate secrets owned by the user; audit runner ownership/deployment permissions. |
| Audit | Document revoked permissions and any retained permissions with justification. |

### 14.4. Contractor / Unmanaged Account

An org admin can **remove app access** for a contractor, but cannot unilaterally delete their personal Atlassian account. Contractor access should be scoped to **a specific repo**, have an expiry date, and be audited. Do not add them to a default group with Read access to all private repositories just for onboarding convenience.

## 15. Dividing Responsibilities via a RACI Matrix

Notation: **A** Accountable, **R** Responsible, **C** Consulted, **I** Informed. This is a **recommended** organizational matrix, not an automated Atlassian permission schema.

| Task | IAM / Org Admin | Workspace / Platform Admin | Repo / Project Owner | Security / Finance |
| --- | --- | --- | --- | --- |
| Claim domain, manage SSO/SCIM | **A/R** | I | I | C |
| Grant app access for org-provisioned workspace | **A/R** or User Access admin | C | C | I |
| Manage legacy Bitbucket workspace groups | C | **A/R** | C | I |
| Grant repo Read/Write | I | C | **A/R** | I |
| Branch restrictions/merge checks | I | C | **A/R** | C |
| Workspace Premium access controls | C | **A/R** | C | C |
| Link legacy workspace to org | **R simultaneously** | **R simultaneously** | I | C |
| Manage Guard and org audit | **A/R** | C | I | C |
| Change CI runners/secrets | I | **A/R** | C | C |
| Billing/subscription | C | C | I | Finance/billing owner **A/R** |

One person may hold both roles to link a workspace, but that is **controlled delegation**, not a reason for every team lead to keep org admin permanently.

## 16. Billing and Plans Differ from Source Access Permissions

- **Organization/billing admins** are responsible for invoices depending on the billing experience.
- **Bitbucket workspace owners/admins** may be responsible for the plan and payment of a legacy workspace.
- **Bitbucket Free/Standard/Premium** determines branch/merge check features, access controls, and service limits.
- **Atlassian Guard Standard/Premium** governs identity security, SSO, and provisioning/auditing under applicable conditions.
- **Linking a legacy workspace** does not automatically change the billing method, consolidate invoices, or start a trial.

**Do not grant workspace/repo Admin** to finance personnel just because they need to track costs; similarly, do not grant org admin to an engineer just to increase Pipelines minutes.

## 17. Two Types of Audit Logs and Their Limitations

### 17.1. Organization Audit

Atlassian Administration records activities such as managed account changes, app access, admin roles, and organization policies. A linked Bitbucket workspace may contribute **certain events** to the org audit log when supported by the plan/feature.

Per documentation updated in late 2026, org audit retention periods **vary depending on the Guard subscription and policy milestones**. Do not hard-code outdated retention figures if compliance requirements apply.

### 17.2. Bitbucket Workspace Audit

Bitbucket workspace audit tracks configuration events:
- Workspace name/privacy/settings, groups, and permissions.
- Project/repository settings.
- Certain security events such as 2SV/IP allowlisting, tokens/keys depending on rollout.
- Available events vary by rollout and plan.

**Do not confuse admin audit logs with full Git commit history.** To analyze who modified code, inspect Git commits, PR activity, Pipelines logs, and other retention sources. During an incident investigation, correlate both audit log types and ensure logs do not expose secrets.

Sources: [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/); [What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities).

## 18. Common Misconceptions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Org admin cannot clone a private repo | Org role does not automatically grant Git Read | Check app access and repository/project Read |
| Workspace admin cannot invite users in a new workspace | User management is in Atlassian Administration | Ask the org/user access admin with the right scope |
| Legacy workspace is linked, but groups are still in Bitbucket | Linking does not perform conversion | Manage legacy groups via the legacy UI |
| Repo Admin cannot enable SSO | SSO is org security | Ask org admin and verify Guard |
| User has app access, yet Git returns 403 | Missing repo Read, or token/2SV/IP rules | Inspect each layer |
| User has Write but cannot push to `main` | Branch restrictions | Use a feature branch and PR |
| Bitbucket events missing from org audit | Linking/Guard/rollout/retention differences | Check org link and entitled features |
| Billing did not change after linking workspace | Expected behavior per docs | Handle billing separately |
| Two org admins exist, yet neither can link workspace | Neither also holds workspace admin | Assign a dual-role with approval |
| Managed account removed, yet bot still runs | Access tokens/resource tokens are independent | Revoke/rotate credentials and audit |
| Developer needs to edit repo settings, gets granted org admin | Wrong layer granted | Replace with scoped repo/project Admin |
| Cannot find Bitbucket IP allowlist feature | Missing Premium plan or role | Check subscription/permissions |

## 19. Hands-on Exercise: Two Workspaces in One Organization

### 19.1. Scenario

The fictional organization **Acme** has:
- **`acme-platform`**: an **org-provisioned** workspace.
- **`acme-legacy`**: a legacy workspace already **linked** to the organization.
- Project `PAY` and repository `payments-api` inside `acme-platform`.
- Project `OPS` and repository `ops-scripts` inside `acme-legacy`.

Characters:
- **Lan**: Atlassian Organization admin.
- **Minh**: Bitbucket workspace/app admin of `acme-platform`.
- **Ha**: legacy workspace admin of `acme-legacy`.
- **Khoa**: repo admin of `payments-api`.
- **Binh**: new developer, only needs Write on `payments-api`.
- **An**: external contractor, only needs Read on a single repo.

### 19.2. Exercise Requirements

1. Diagram organization → two workspaces → projects → repositories.
2. Fill in the differences between org-provisioned and legacy-linked per section 5.
3. Document who manages domains/SSO, who manages user app access, and who grants Git content permissions.
4. Design Binh's onboarding workflow: who grants app access, and who grants repo Write?
5. Verify Binh can clone/push a feature branch/open a PR, but cannot modify repo settings.
6. Document why Organization admin is not granted to Binh.
7. Onboard An as an external account, grant Read to the exact repo, and set a revocation date.
8. Explain why Minh cannot independently verify a domain and Lan cannot independently clone a private repo solely from her org role.
9. Verify Ha still manages legacy workspace groups after linking.
10. Describe how to create a third workspace via **Add app → Bitbucket**, distinguishing it from Link Bitbucket.
11. Define a policy for `payments-api/main`: branch restrictions, reviewers, CI, and merge checks.
12. Create an inventory of admin roles, API tokens, SSH keys, OAuth consumers, and deployment secrets.
13. Build an offboarding plan for An/Binh without missing resource tokens or bots.
14. Compare organization audit and Bitbucket audit, explaining why Git history is a separate source.
15. Draft a sample change ticket for **temporarily granting a dual role** to link a legacy workspace.
16. Submit a permission test results table using test accounts along with a rollback plan.

### 19.3. Evaluation Criteria

| Criterion | Required Outcome |
| --- | --- |
| Correct workspace model | Do not treat linked = converted |
| Correct admin scope | Organization vs. workspace vs. project/repo clearly separated |
| App access | Granted in the right place and does not auto-grant repo Read |
| Least privilege | Developers do not hold broad admin rights |
| Security | Org SSO/Guard distinguished from Bitbucket Premium access controls |
| Code protection | Branch restrictions/merge checks verified |
| Offboarding | Revoke groups, app access, tokens, and runner secrets |
| Audit | Do not confuse org/workspace logs with Git history |
| Dual-role linking | Both org admin + workspace admin present |
| Evidence | Redacted screenshots/logs from a test environment |

## 20. Permission Testing Matrix

Test only within an **authorized test organization/workspace/repository**.

| Case | Identity | Action | Expected Result |
| --- | --- | --- | --- |
| **T1** | Organization admin without repo Read | Clone private repo | Not automatically granted Git content access |
| **T2** | Org admin | View organization managed accounts | Allowed if right org and role |
| **T3** | Org-provisioned workspace admin without user access admin | Invite new user to app | Cannot invite solely via workspace role |
| **T4** | User access admin | Grant Bitbucket app access within scope | Allowed, but does not grant repo Write |
| **T5** | Bitbucket app user without repo Read | Clone private repo | Denied |
| **T6** | Repo Write | Push feature branch | Allowed if branch rules permit |
| **T7** | Repo Write without Admin | Delete repository | Denied |
| **T8** | Repo Admin without org role | Claim email domain | Denied |
| **T9** | Legacy workspace admin | Manage legacy groups | Per legacy UI/role |
| **T10** | Org admin only | Link legacy workspace | Missing workspace admin, cannot complete |
| **T11** | Org admin + workspace admin | Link test workspace | Allowed per workflow |
| **T12** | Linked legacy workspace | Compare groups/roles | Preserved after linking |
| **T13** | Developer missing approval/CI | Merge into protected `main` | Blocked if checks are configured to enforce |
| **T14** | External contractor | Read out-of-scope repo | Denied |
| **T15** | Finance/billing user without Git permission | Push code | Not automatically permitted |
| **T16** | Org admin who lost app access | Read private code | No access solely from org role |

**T13 passes only if the organization has configured the appropriate merge check enforcement level.** State-changing admin actions must be tested in a test environment, not production, to prove permissions.

## 21. Pre-Operations Permission Control Checklist

**Atlassian Organization**
- [ ] Appropriate primary and backup admins are designated.
- [ ] Managed vs. external accounts are distinguished.
- [ ] Domains are properly verified/claimed; SSO/SCIM configured per features and plan.
- [ ] Org admins, user access admins, and app admins are inventoried.
- [ ] Org admin is never granted merely to edit a single repo.
- [ ] App access and org audit logs are reviewed periodically.

**Bitbucket Workspace**
- [ ] Every workspace records its model as org-provisioned or legacy/linked.
- [ ] Link status is reconciled against the correct organization.
- [ ] Linking is not confused with conversion.
- [ ] User groups/default access do not expose private repos.
- [ ] Workspace admin and project/repo admins have designated owners.
- [ ] App access and content permissions are checked separately.

**Git, CI/CD, and Security**
- [ ] Repo Read/Write/Admin match actual needs.
- [ ] Branch restrictions and merge checks have accountable owners.
- [ ] Pipelines secrets, webhooks, runners, access tokens, and SSH keys are inventoried.
- [ ] PRs from untrusted sources are not granted production secrets.
- [ ] Guard/organization policies are not confused with Bitbucket Premium controls.
- [ ] Org/workspace audits are combined with Git/PR/Pipelines logs.

**Operations and Offboarding**
- [ ] RACI, review dates, and emergency access procedures exist.
- [ ] Contractors have narrow scope and expiration dates.
- [ ] On team transfer/departure, revoke groups, app access, repo rights, and credentials.
- [ ] Workspace linking has approval and proper dual-role assignment.
- [ ] Rollback plan exists and no credentials appear in logs/tickets.

## 22. Official Atlassian Documentation

1. [What are the different types of admin roles?](https://support.atlassian.com/user-management/docs/what-are-the-different-types-of-admin-roles/) — Organization/Unit/Site/User access/App admins and permission boundaries.
2. [Organization admin abilities for cloud apps](https://support.atlassian.com/organization-administration/docs/organization-admin-abilities-for-cloud-products/) — Atlassian product permission matrix and Guard requirements.
3. [Navigate Atlassian Administration](https://support.atlassian.com/organization-administration/docs/explore-an-atlassian-organization/) — `admin.atlassian.com` interface.
4. [What is a Bitbucket workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — org-provisioned vs. legacy workspaces.
5. [Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/) — creating a new workspace via Atlassian Administration.
6. [Add a new Atlassian app or collection](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/) — linking a legacy workspace, changes, and linking limits.
7. [Linking a Bitbucket Cloud workspace to Atlassian organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) — requirement to hold both org and workspace admin.
8. [Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — legacy group/default permissions.
9. [Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — group roles and default repo access.
10. [Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Admin/Create/Write/Read.
11. [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/) — repo Read/Write/Admin.
12. [Control access to private content](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/) — Bitbucket Premium 2SV/IP.
13. [What are managed accounts?](https://support.atlassian.com/user-management/docs/what-are-managed-accounts/) — managed vs. external.
14. [Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/) — workspace audit and event scope.
15. [What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities) — org audit per plan.
16. [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — PR quality gates.

## 23. Key Takeaways

**Organization admin governs organization-level identity, apps, and security; Bitbucket workspace/app admin governs the Git collaboration space; project/repository admins govern content within their granted scope.** App access **does not automatically grant** Read/Write on a private repository.

You must distinguish **workspaces created in Atlassian Administration**, where app users and admin roles are managed via Atlassian Administration while content permissions remain in Bitbucket, from **linked legacy workspaces**, where Bitbucket users, groups, admin roles, Pipelines, and billing **do not automatically change** solely due to linking. Linking a legacy workspace requires **both org admin and workspace admin simultaneously**; linking **is not conversion**.

To collaborate and release safely, grant permissions at the right layer, keep **branch restrictions, code review, merge checks, and Pipelines/runner security** independent from SSO/managed account policies, review logs at both the organization and workspace levels, and **fully revoke app/repo/token permissions** when a user leaves a team. Least privilege, clear ownership, and practical testing are always better than granting broad Admin rights just to resolve a request quickly.
