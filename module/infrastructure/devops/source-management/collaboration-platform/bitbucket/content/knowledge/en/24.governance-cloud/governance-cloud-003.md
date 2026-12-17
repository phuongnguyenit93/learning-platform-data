# Managing Members, Seats, and Billing Responsibilities

## Objectives and Context

In the **COLLABORATION_BITBUCKET** module, learners organize development collaboration using workspaces, Git repositories, access permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security controls. As the number of teams and repositories grows, administering Bitbucket Cloud is no longer just inviting someone to view code. Every access grant can simultaneously impact **source code security, billable user count, release accountability, and the CI/CD budget**.

This lesson belongs to the **Cloud Governance** chapter and focuses on three tasks that must be coordinated:

1. **Members:** Who belongs to the workspace, which repositories do they need to access, are permissions inherited from a group or granted directly, and who is responsible for approving them?
2. **Seats:** Who counts toward the user seats of a Bitbucket Cloud plan, why removing repository access does not necessarily free a seat, and when should the plan be reviewed or adjusted?
3. **Billing:** Who can view invoices, update payment methods, manage subscriptions, handle overage costs from Pipelines/LFS/Packages, and ensure uninterrupted service?

After this lesson, you will be able to:

- Distinguish between an **Atlassian account**, **workspace membership**, **repository/project permissions**, **group membership**, **billable user/seat**, and **billing account**.
- Read member lists, verify effective permissions across multiple sources, and organize controlled onboarding/offboarding.
- Understand Bitbucket Cloud's rule: **a workspace member counts toward the plan's user seats even if they no longer hold access to any specific repository**.
- Distinguish two user management interfaces: **Bitbucket.org legacy User directory** and **Atlassian Administration (centralized management)**.
- Identify the differences between **workspace admin**, **organization admin**, **user access admin**, and **billing admin**.
- Investigate non-seat costs: **Pipelines build minutes, Git LFS, Packages Storage, and Packages Network**.
- Design workflows for permission approval, budget tracking, cost alerts, billing owner handoffs, and incident response.
- Complete three exercises using fictional data without touching real accounts, payment cards, or subscriptions.

> **Scope:** Applies to **Bitbucket Cloud**, not Bitbucket Data Center. Reference material follows Atlassian guidance as of **15/12/2026**. Atlassian is transitioning portions of user management and billing into Atlassian Administration; therefore, different workspaces may see different UIs and roles. Organization names, email addresses, users, and cost figures in examples are all fictional. **Do not invite/remove members, change subscriptions, or alter payment methods in a real environment without owner authorization.**

## 1. Six Foundational Concepts to Keep Separate

### 1.1. Terminology Table

| Concept | Governance Meaning | Must Not Be Confused With |
| --- | --- | --- |
| **Atlassian account** | Personal identity used to sign in to Atlassian services | Permissions to a workspace or repository |
| **Workspace** | Space organizing projects, repositories, members, and certain Bitbucket Cloud settings | Atlassian organization or Git repository |
| **Workspace member** | Person added to the workspace or granted corresponding product access | Someone necessarily having Write access to every repo |
| **Billable user/seat** | Member counted toward the Bitbucket workspace plan's total users | Login count, Git commits, or PR count |
| **Repository/project permissions** | Read, Write, Admin, or project-level permissions per model | Whether a seat is billed or not |
| **Billing account/subscription** | Unit managing plans, payment methods, invoices, and usage | Source code or PR administration rights |

**Key point:** Two people with the same Read permission on a repository do not necessarily share the same workspace admin role. Likewise, someone with **billing admin** rights does not automatically become authorized to edit branch restrictions.

### 1.2. Relationship Diagram

~~~mermaid
flowchart TD
    O["Atlassian organization"] --> W["Bitbucket workspace"]
    W --> M["Workspace members / product access"]
    W --> G["Groups"]
    W --> P["Projects"]
    P --> R["Repositories"]
    G --> R
    M --> G
    M --> R
    W --> S["Bitbucket subscription / seat count"]
    O --> B["Billing account / billing admins"]
    B --> S
    W --> U["CI/CD usage meters"]
    U --> B
    R --> Q["Branches, PRs, Pipelines, runners"]
~~~

The link to subscription indicates a **billing relationship**, not that org admins/billing admins automatically gain access to repository contents.

### 1.3. Two Independent Questions About Any Member

Before granting or revoking access, always ask:

- **Security:** “Which repositories is this account still permitted to view or modify?”
- **Billing:** “Is this account still a workspace member and still counted toward the plan?”

If you only answer the first question, you may **reduce permissions without reducing seats**. If you only remove someone from the workspace without evaluating their permissions and responsibilities, you may orphan ownership of critical integrations, releases, or repositories.

## 2. How Bitbucket Cloud Counts Seats

### 2.1. Who Counts Toward the Plan?

According to Atlassian's **Manage your plan and billing** documentation and knowledge base articles:

> **A billable user is someone who is currently a member of the Bitbucket workspace.**

Consequences:

- Anyone added to the workspace generally counts toward the plan's user count, **regardless of which projects/repositories they currently have access to**.
- A user with only Read, Write, or Admin still counts as **one member identity**, not a separate seat tier per Git permission level.
- A user belonging to multiple groups in the **same workspace** is not counted multiple times as multiple users.
- Removing direct permissions on a repository **does not** automatically remove workspace membership.
- A group with no repository permissions can still contain **billable members**.
- Lack of recent logins **does not automatically free a seat**.
- Do not use commit counts, PR counts, or “active today” status as a substitute for the plan's user list.

**Inspect the “Users on plan/See these users” list or corresponding product access directly.** For pending invitations, billing status and timing may depend on the account workflow; do not assume a seat is or isn't counted until confirmed by the UI/subscription.

### 2.2. Free Plan and the Five-User Limit

Atlassian documents Bitbucket Cloud **Free** for workspaces with **up to 5 users**; Free supports creating multiple public/private repositories subject to plan terms. For public repositories, Bitbucket allows **many public collaborators**, yet **only those who are actual workspace members** are evaluated under the corresponding billable user definition.

| Scenario | Correct Interpretation |
| --- | --- |
| Free workspace has 4 members | Within the 5-user threshold |
| Inviting a 5th member | Requires permission approval; typically still within Free limit |
| Adding a 6th member | Risks exceeding Free limit; must reduce users or change plan |
| Public repo has many unauthenticated readers | Does not mean they are all workspace members |
| Former Write user has no repo access left, still in workspace | **May still occupy a user slot** |
| Same person belongs to three groups in the workspace | Not counted as three paid individuals |
| A CI bot added as an Atlassian account/member | Check how that account was granted membership and whether it is billed |
| Repository access key/token is not a user account | Do not assume each key equals a seat; verify credential type and actual membership |

When the Free threshold is exceeded, Atlassian notes that private repositories may **be restricted to read-only**, subject to certain admin exceptions and product policies. Do not attempt to bypass this by switching repositories to public or granting overly broad access. **Do not assume all workspaces behave identically after a billing issue**, as legacy and new billing systems differ.

### 2.3. Avoid Confusing a “Seat” with Devices or Git Credentials

Example:

~~~text
Workspace: team-platform
Plan: Standard
Members:
  dev-a@example.invalid
  dev-b@example.invalid
  reviewer@example.invalid
  contractor@example.invalid

Git credentials:
  dev-a uses an SSH key on a laptop and a workstation
  dev-b uses an API token and an SSH key
  reviewer only opens PRs via browser

Reference user count = 4 workspace member identities.
Do not count laptops, tokens, SSH keys, or Git clones.
~~~

However, if an organization creates a **dedicated bot account** and adds it as a workspace member, that becomes a member that must be inventoried. Preferably, use **repository/project/workspace access tokens, deployment keys, or service identities** with proper scopes per supported documentation, rather than sharing personal accounts without controls.

### 2.4. Seat Count Example Including Users Without Repo Access

~~~text
Workspace team-platform

An      Workspace member; Group Developers; repo orders-api = Write
Binh    Workspace member; Group Reviewers; repo orders-api = Read
Chi     Workspace member; Group Admins; workspace admin
Dung    Workspace member; Group Onboarding; no repo access
Em      Workspace member; direct repo mobile-app = Read
Phuc    Workspace member; no groups with repository access

Repository-access users observed: 4
Workspace members on plan:       6
Seats by membership:             6
Free-plan threshold:             5
~~~

Conclusion: **You cannot drop back to 5 simply by removing a repository permission**. You must identify who genuinely no longer needs workspace membership and revoke it **in the right workspace/product access management place**, after approval.

## 3. Distinguishing Permission Scopes

### 3.1. Workspace, Project, and Repository

| Layer | Decisions | Typical Roles |
| --- | --- | --- |
| **Atlassian organization** | Directory/organization policies, authentication, and product access in centralized model | Organization admin, user access admin |
| **Bitbucket workspace** | Members, groups, workspace settings | Workspace admin |
| **Project** | Shared permissions across a set of repositories, project policies | Project admin or delegate |
| **Repository** | Read/Write/Admin, branches, PRs, pipelines, webhooks | Repository admin/maintainer |
| **Billing account** | Payment methods, invoices, billing contacts, spending | Billing admin |
| **Release/deployment** | Who can deploy to environments, mandatory checks | Release owner / deployment permissions |

**There is no single “Admin” permission covering all layers.** A “repository admin” cannot automatically change payment cards, and a “billing admin” cannot automatically delete repositories.

### 3.2. Repository Read/Write/Admin Permissions

In Bitbucket Cloud:

- **Read:** view/clone authorized repositories and perform valid read operations.
- **Write:** can push changes to the repository, though still bound by branch restrictions or merge checks.
- **Admin:** administer the repository, configure permissions/settings, and hold elevated rights including actions that can delete the repository.

Project permissions can include **Read, Write, Create, Admin**, where **Create** relates to creating repositories within the project. Do not equate project Create permission with a universal repository permission level.

Use groups as the default administrative pattern, granting direct individual permissions only with approved justification.

### 3.3. Group Membership Is More Than Visual Organization

Legacy-managed workspaces use `User groups`:

- Workspaces typically include **Administrators** and **Developers** groups.
- A group holds **workspace permissions** (e.g., allowing repository creation or workspace administration) and **default repository access**.
- Default access for **newly created** repositories does not automatically mean the same permission has been applied to all existing repositories.
- Permissions on existing repositories may require separate adjustments.
- A user can receive permissions through **multiple groups and direct grants**.

Never remove a user from one group and claim they have lost all access: they may still belong to another group, hold a direct grant, or inherit project permissions.

### 3.4. Default Groups Must Be Configured Carefully

Atlassian documents default groups for new members. In some new workspaces, **Developers** serves as the initial default group.

**Risk:** If the default group is granted Write on new repositories, inviting someone to the workspace simultaneously grants code-modification access on repositories governed by that rule.

Safe design:

1. Create/set an onboarding default group with **minimal default repository permissions**, e.g., None if appropriate.
2. Invite the user to the workspace.
3. Review permission requests per project/repository.
4. Add the user to the exact target group only after approval.
5. Verify that admin groups are **not** set as the default group per Atlassian restrictions.
6. Record the permission request, owner, duration, and review date.

**Workspace membership can still be billable** even if the default group grants zero repo permissions. Reducing permissions is a security control; revoking membership is what affects seats.

## 4. Two User Management Models Currently Coexist

### 4.1. Why Are There Two Different Paths?

Atlassian has gradually migrated Bitbucket Cloud into **Atlassian Administration**. Some legacy workspaces still use **Bitbucket.org User directory/User groups**, while newer workspaces manage users centrally at **admin.atlassian.com**.

Do not use a runbook containing only a single menu path for all workspaces.

### 4.2. How to Identify the Model

For someone with appropriate permissions:

1. Open the target Bitbucket workspace.
2. Select **Settings → Workspace settings**.
3. Locate the **Access management** section.
4. If **User groups** is present, the workspace uses the **bitbucket.org** user management model.
5. If **User groups** is absent and the UI shows **User management** linking to Atlassian Administration, the workspace belongs to the centralized model; a **User access admin** or equivalent role is required.
6. Document the **navigation path** in the internal runbook, without sharing personal info or tokens in public channels.

Atlassian publishes an official knowledge base explaining how to tell the two models apart when revoking access. Do not assume the UI is broken simply because User groups is missing.

### 4.3. Comparing the Two Models

| Task | Bitbucket.org Workspace User Management | Atlassian Administration / Centralized |
| --- | --- | --- |
| Member list | Workspace settings → User directory | User management/Directory or product access of the Bitbucket workspace |
| Groups | Workspace settings → User groups | Groups administered in Atlassian Administration depending on setup |
| Grant workspace access | Add member/group in Bitbucket | Grant product access via Atlassian Administration and policies |
| Revoke member | User directory → Remove | User details → Product access → Remove product access for workspace |
| Who manages | Workspace admin | User access admin or delegated admin |
| Check repo permissions | Repository/Project settings, View access | Product access and repo/project settings |
| Billing | Plan details and billing view per subscription | Atlassian Billing account in the new billing model |

**Note:** “New user management” and “new billing engine” are **two separate migration axes**. A workspace with the new user management UI has not necessarily migrated all usage billing, and vice versa. Check both before acting.

## 5. Inviting Members Safely: The Joiner Process

### 5.1. Before Sending the Invite

Every access request should specify:

- The invitee and their verified work identity.
- Collaboration purpose: developer, reviewer, DevOps, auditor, contractor.
- Specific workspace, project, and repositories required.
- Proposed permission: Read/Write/Admin, following **least privilege**.
- Owning team and approver.
- Start date, duration/review cadence.
- Seat and workspace budget impact.
- 2SV/MFA, SSO, or other security requirements enforced by the organization.

**Do not invite first and ask why they need access later.** A member invitation can immediately grant permissions via the default group and increase the plan's user roster.

### 5.2. Inviting in the Legacy Bitbucket.org Model

Per **Grant access to a workspace** documentation:

1. Workspace admin opens **Settings → Workspace settings**.
2. Selects **User groups** under Access management.
3. Checks the default group and its default permissions.
4. Selects **Add members**.
5. Enters emails matching the approved request.
6. Verifies recipients, groups, and appropriate permissions before confirming.
7. Users without an account receive an invitation to register a Bitbucket/Atlassian account.
8. Once the account joins, verify exact membership, groups, and repository permissions.
9. Record the inviter, seat count, and internal ticket/approval.

### 5.3. Inviting in the Atlassian Administration Model

For workspaces with centralized user management:

1. An authorized admin opens **admin.atlassian.com** from User management.
2. Selects the **correct organization** and **Bitbucket workspace/product access**.
3. Invites or grants product access to the verified identity per the current UI.
4. Selects required groups/roles; do not grant organization admin just to read a repository.
5. Verifies access is granted to the **correct workspace**, avoiding confusion between similarly named workspaces.
6. Returns to Bitbucket repository/project settings and verifies effective permissions.
7. Confirms the plan's user roster reflects the new grant.

Menu locations such as **Directory / Users / Atlassian apps** may differ between original and centralized user management. When menus do not match screenshots, follow the **Product access** breadcrumb for the target workspace rather than guessing.

### 5.4. Granting Repository Permissions After Onboarding

In Bitbucket:

1. Open the target repository.
2. Select **More actions (…) → Settings**.
3. Go to **User and group access / Repository permissions** per UI.
4. Select the group or user to grant access to.
5. Choose Read, Write, or Admin based on the request.
6. Check branch restrictions, PR requirements, and default reviewers before granting Write.
7. Verify using a test account or controlled permission report; never log in as someone else.
8. Record the scheduled permission review date.

**Write does not mean merging directly into main.** Someone with Write must still obey branch restrictions, reviews, and merge checks.

### 5.5. Sample Permission Matrix

| Role | Suggested Group | Service Repo | Infra Repo | Should Be Workspace Admin? |
| --- | --- | --- | --- | --- |
| Backend developer | `backend-dev` | Write | Read or None | No |
| Independent code reviewer | `reviewers` | Read or Write per workflow | None | No |
| CI/CD maintainer | `platform-ci` | Write | Approved Write/Admin | Only if strictly necessary |
| Auditor | `audit-readonly` | Time-bound Read | Time-bound Read | No |
| Short-term contractor | `contractors-limited` | Read/Write on narrow repo | None | No |
| Workspace owner | `workspace-admins` | Admin per responsibility | Admin per responsibility | Yes, with approval |

This is a **policy example**, not defaults auto-created by Bitbucket. Each organization must tailor it to data sensitivity, contracts, and release responsibilities.

## 6. Changing Roles and Projects: The Mover Process

When someone moves from Backend to QA while remaining an employee:

1. Inventory current permissions across groups, projects, and direct repository grants.
2. Document the new permissions required for the QA role.
3. Remove unneeded Backend permissions to avoid retaining indefinite Write access.
4. Add them to the appropriate QA group without creating an extra account for the team transfer.
5. Verify effective permissions after the change, especially across other groups.
6. Update PR ownership, code owners, webhooks, and pipeline/service integrations they previously maintained.
7. Confirm **workspace membership remains valid**; no need to free the seat if they still need the workspace.
8. Log the audit trail and schedule a follow-up review date.

**Do not confuse Mover with Leaver:** Mover changes groups/permissions; Leaver typically requires revoking product access, tokens, and external permissions as well.

## 7. Revoking Members and Freeing Seats: The Leaver Process

### 7.1. Preparation Before Removing

When a member leaves the company, a contract expires, or workspace access is no longer needed:

- Obtain verified HR/owner notification or an official request.
- Check if this person is the sole **workspace admin**, repo admin, default PR reviewer, code owner, or project owner.
- Transfer ownership of integrations, automations, deploy credentials, and contacts.
- Check associated access tokens, SSH keys, app passwords/legacy credentials, OAuth consumers, or bot access.
- Review Pipelines scripts, runners, webhooks, and repository/project/workspace tokens managed by them.
- Explicitly note that **revoking repository access** and **revoking workspace membership** are two separate steps.
- Do not delete a person's entire Atlassian account solely to save a Bitbucket seat if the account is still used for Jira/Confluence or other services.

### 7.2. Bitbucket.org Model: Remove from User Directory

Per Atlassian's knowledge base:

1. Workspace admin opens **Workspace settings → User directory**.
2. Locates the exact person by identity/email and plan status.
3. Selects **Actions (…) → Remove**.
4. Confirms removing the user from the workspace after approval.
5. The user loses access to workspace repositories via removed membership.
6. Re-check **See these users / Users on plan**.
7. Also check any remaining repository/project access and authentication methods.

**Do not simply open one repository, remove Read/Write, and conclude a seat was freed.** That user may still sit in a group with no repo permissions and remain on the billable roster.

### 7.3. Atlassian Administration Model: Remove Product Access

Per Atlassian's knowledge base on unified user management:

1. Go to Bitbucket workspace → **Settings → User management**.
2. If the menu is unavailable, ask someone with the appropriate **User access admin** role rather than requesting overly broad Organization admin rights.
3. In Atlassian Administration, select the target user.
4. Under **Product access**, find the target Bitbucket workspace.
5. Select **More (…) → Remove product access**.
6. Verify the user lost product access on the **exact target workspace**.
7. Return to the billing/user roster to confirm the seat count updates according to subscription mechanics.

**Removing product access does not necessarily delete the identity from the entire organization** and does not automatically revoke every peripheral credential. Run separate cleanup procedures for remaining resources.

### 7.4. Scenario: Removing Repository Access Leaves User on Plan

~~~text
Before:
  contractor@example.invalid
  Workspace member: YES
  Group: temporary-contractors
  Repo access: Read orders-api
  Users on plan: YES

Admin removes Read on orders-api:

After:
  Workspace member: YES
  Group: temporary-contractors
  Repo access: None
  Users on plan: YES    <-- seat NOT freed

After approved removal of workspace/product access:
  Workspace member: NO
  Users on plan: verify decrease on subscription roster
~~~

This is the scenario Atlassian documents in KB **Removing users from Project or Repository Settings still shows under Users on Plan**. The solution is auditing **workspace membership**, not just repository ACLs.

### 7.5. Legacy Personal Workspace Exception

Certain personal workspaces auto-created before 2023 are bound to the account owner. Atlassian notes **you cannot remove the owner from that personal workspace** through normal means. Deleting the account can impact the entire workspace and its repositories.

In this case, **do not attempt to delete the Atlassian account or workspace** just to adjust seats. Have an admin/owner evaluate transferring repositories to an organizational workspace and contact Support when needed; ensure backups and verify URLs/permissions prior to changes.

## 8. Periodic User and Seat Audits

### 8.1. Where to View “Users on plan”

For Bitbucket Cloud workspaces with traditional menus:

1. Open **Settings → Workspace settings**.
2. Select **Plans and Billing → Plan details**.
3. Select **See these users**.
4. In **User directory**, filter or search for users.
5. Use **View access** to inspect groups and direct permissions.
6. Use **Remove** only after approval and confirmation that the user is no longer needed.

**UI reading warning:** **Grant access to a workspace** documentation notes that the **View access** dialog lists groups and direct permissions, yet may **not display all repositories a user can access via groups**. Therefore, always combine checks of **group membership and repository/project permissions**; never rely on “Direct access = none” alone to conclude a user can no longer view code.

### 8.2. Exporting the Member List

Atlassian provides **User directory → Export** for workspace admins in applicable models. The CSV includes fields such as:

- Public name.
- Email linked to the Bitbucket account.
- Last login date/time.
- 2SV status.
- Flag indicating whether the user is on the plan.

This data contains **personal information**. Store the CSV in a controlled audit folder/system, restrict viewers, set a retention period, and delete temporary exports per policy. Never commit CSVs to a Git repo or attach them to public issues.

For workspaces with centralized management, pull user/product access lists via Atlassian Administration and its corresponding export format; **do not assume the same CSV path** as the legacy UI.

### 8.3. Minimum Monthly Audit Checks

| Check | Significance | Owner |
| --- | --- | --- |
| Users on plan count | Reconcile against budget and contracts | Workspace admin + FinOps |
| Users with no recent login | Put on a **review** list; do not auto-delete | Team owner + IT |
| Groups with no repo access | Detect redundant billable memberships | Workspace admin |
| Expired contractors | Revoke per contract to avoid lingering access | Team owner + IT |
| Admins and Write users | Reduce high-risk privileges | Security + Workspace owner |
| Multiple groups / direct grants | Detect unintended privilege accumulation | Repo/project admin |
| Service / bot accounts | Verify owners, credentials, and memberships | Platform/IT |
| 2SV/SSO status | Ensure authentication requirements are met | Security/IAM |
| Subscription / next billing date | Anticipate user count changes and billing cycles | Billing admin |
| Usage meters | Spot abnormal build/storage/network trends | DevOps + FinOps |

**An old last-login timestamp is only a signal to verify.** A reviewer who rarely signs in may still have seasonal or backup access needs. Never auto-remove users solely based on days of inactivity.

### 8.4. Sample Inventory Without Real Data

~~~csv
user_alias,team,workspace_member,groups,repository_access,billable,access_owner,review_due
dev-01,backend,true,backend-dev,orders-api:Write,true,backend-lead,2027-01-15
reviewer-02,qa,true,reviewers,orders-api:Read,true,qa-lead,2027-01-15
contractor-03,external,true,none,none,true,platform-owner,2026-12-31
former-04,former,false,none,none,false,hr-iam,closed
~~~

This CSV is an illustrative example. For real data, handle IDs and emails under data protection rules; do not create a shadow inventory table in Git and leave it exposed without cleanup controls.

### 8.5. Seat Calculation in a Reconciliation Sheet

Conceptual formula:

~~~text
Billable users in workspace
  = number of identities belonging to the workspace/plan per Atlassian

Do NOT count:
  = number of logins
  = sum of a person's memberships across multiple groups
  = sum of Read/Write grants across repositories
  = number of SSH keys or tokens

Reference seat headroom
  = allowed user cap - current billable users
~~~

**Only apply the “user cap” subtraction when the plan has an explicit cap.** For paid per-user subscriptions, tier levels/contract cycles and end-of-period billing rules can differ from Free's cap. Never forecast invoices solely from simple subtraction; check the billing engine's estimate.

## 9. Who Is Responsible for Billing? Clear Separation of Duties

### 9.1. Administrative Roles Do Not Substitute for One Another

| Role | Primary Responsibility | Does Not Automatically Grant |
| --- | --- | --- |
| **Workspace admin** | Workspace configuration, members/groups, some plan/UI items, and repositories | Not automatically authorized to view/edit all billing accounts and payment methods |
| **Organization admin** | Administer organization, users, security, products, some subscription aspects | Does not automatically hold full invoices/payment rights without billing admin |
| **User access admin** | Grant/revoke product access within delegated scope | Not automatically a billing admin or repo admin |
| **Billing admin** | Payment methods, invoices, billing accounts, subscriptions, usage/spend controls | Cannot automatically edit code, merge PRs, or manage repositories |
| **Repository/project admin** | Source permissions, branch/merge/CI settings | Cannot automatically change payment cards |
| **Team owner / Cost center owner** | Approve team seat needs and resource consumption | Does not automatically have admin UI privileges |
| **Finance / Procurement** | Budgets, invoice reconciliation, contracts, payments | May need billing admin delegation to operate directly |

An individual may hold multiple roles, but **each role must be explicitly granted**. Never use shared accounts or shared email aliases for high-risk admin operations.

### 9.2. Billing Admin in the New Experience

**Understand billing administration** documentation specifies that a **billing admin** can:

- Access billing accounts.
- View and manage payment methods.
- View/download/pay invoices.
- Manage billing admins and business/customer contacts per UI.
- Monitor metered usage, pay-as-you-go, and spending limits.
- Upgrade/downgrade plans or manage subscriptions per policy and permissions.
- Receive billing/usage notifications.

Documentation also **recommends at least two billing admins** to avoid single-person dependency.

In the improved billing experience, organization/site admins have some plan-change capabilities but **cannot manage payment methods or invoices** without the billing-admin role. A billing admin also **cannot automatically view all organization admin pages** unless granted the corresponding role.

### 9.3. Billing Contact and Customer Contact

In the legacy billing model, **billing contact** and **technical contact** received notifications/handled contract administration depending on rules. When moving to improved billing, Atlassian transitions to **billing admin** instead of the old contact roles.

Some **customer/business contacts** only receive subscription information and cannot edit payment methods. Do not call someone “CC'd on invoices” a “billing admin” without verifying their account permissions.

### 9.4. RACI Responsibility Matrix

Convention: **R** = Responsible (executes), **A** = Accountable (final approver), **C** = Consulted, **I** = Informed.

| Task | Workspace Owner | IAM / User Access Admin | Billing Admin / Finance | Repo / Platform Owner |
| --- | --- | --- | --- | --- |
| Approve adding workspace member | **A** | R | C (seat/budget) | C |
| Grant group/repo Write access | A | R (if centralized model) | I | **R/C** |
| Offboard departing employee | A | **R** | I | R for credentials/owners |
| Monthly seat reconciliation | **R** | C | **A** | C |
| Update payment method | I | I | **A/R** | I |
| Investigate build-minute spike | I | I | A (budget) | **R** |
| Change subscription tier | C | I | **A/R** | C |
| Remediate costly webhook/runner | I | I | C | **A/R** |
| Recover lost admin/billing access | C | R per role | A for billing | I |

This RACI is an **internal governance template**, not permissions automatically enforced by Bitbucket. Adjust A/R roles to match company reality; technical operations still require valid Atlassian roles.

## 10. Accessing Subscription and Invoice Information

### 10.1. Billing Paths in Atlassian Administration

Per current Bitbucket documentation:

1. Open **https://admin.atlassian.com**.
2. Select the appropriate organization/billing account.
3. Go to **Billing and subscriptions**.
4. If using improved billing, you can visit **https://admin.atlassian.com/billing**.
5. Select the right billing account if the organization has multiple accounts.
6. Inspect **Subscriptions**, payment methods, billing profiles, invoices, and usage if permitted by your role.
7. Reconcile the Bitbucket workspace subscription against the billing profile/cost center.
8. Do not modify card details when you only need to read reports.

**Only a billing admin has full access to invoices and payment details** in improved billing. If a menu is missing, do not conclude the subscription doesn't exist; you may lack the role or be looking at a different billing account.

### 10.2. Billing Account, Profile, and Subscription

| Object | Meaning | Governance Example |
| --- | --- | --- |
| **Organization** | Unit managing users/products/policies | `Company Engineering` |
| **Billing account** | Groups subscriptions/billing activities; has billing admins | `Engineering Billing Account` |
| **Billing profile** | Payment method and sold-to address used by subscriptions | `Engineering - Vietnam` |
| **Subscription** | A Bitbucket/Atlassian app subscription, billing cycle, and plan | Bitbucket Standard for platform team workspace |
| **Cost center** | Internal enterprise cost allocation | `CC-DEVOPS` |
| **Invoice** | Billing document from Atlassian | Invoice per billing cycle |
| **Usage meter** | Measures consumption beyond user seats | Build minutes, LFS GB, Packages |

In the improved billing experience, a single billing account can contain multiple subscriptions linked to billing profiles. A **cost center** is an organizational accounting structure, not a Git/Bitbucket feature auto-generated from group names.

### 10.3. Payment Methods and Billing Addresses

Authorized billing admins can:

1. Go to `admin.atlassian.com/billing`.
2. Select the billing account and **Payment method** or **Billing profiles** per UI.
3. Verify payment method/sold-to address details with Finance.
4. Update following a two-person verification workflow if required by the company.
5. Record a change log and review which subscriptions are affected by the billing profile.
6. Verify the result via UI; never post full card numbers/CVVs in tickets.

**Never place sensitive card details or billing addresses in repos, group chats, public Jira tickets, or Pipelines logs.** If documentation is needed, record the billing account reference/owner instead of card numbers.

### 10.4. Subscriptions Still Using the Legacy UI

Some workspaces/subscriptions in transition may still show:

- **Workspace settings → Plans and Billing → Plan details**.
- **Update credit card/Add credit card** on the legacy page.
- Legacy billing contacts or UI components.

If a user has workspace admin permissions but cannot see the new billing account, verify which system the subscription is on and ask a billing admin or Atlassian Support. **Do not enter payment details in two places simply because two UIs appear.**

## 11. Essential 2026–2027 Transition Milestones

### 11.1. Migration Underway at Time of Writing

**Manage your plan and billing** documentation announces:

- Starting **26/10/2026**: rollout migrating **pay-as-you-go billing for monthly Bitbucket plans** from Bitbucket billing pages to **Atlassian Administration**.
- Expected completion by **late March 2027**.
- Allowances and spending management are gradually centralizing at the organization level; not every workspace transitions on the same day.

This lesson was compiled on **15/12/2026**, so assume **both experiences can coexist**. Roadmap dates come from Atlassian; when making real changes, verify the subscription's current UI/notification emails rather than assuming migration has already occurred.

### 11.2. Observable Changes

| Aspect | Legacy Experience | New / Migrating Experience |
| --- | --- | --- |
| Subscription interface | Sections within Bitbucket Workspace Plan details | Atlassian Administration / Billing accounts |
| Billing roles | Workspace admin/billing contacts per model | Billing admin on the billing account |
| Usage tracking | Workspace Pipelines billing panel | Organization → Usage → Meters and workspace breakdown |
| Usage billing allowances | Per plan/legacy admin boundary | Centralized allowance at organization per migration docs |
| Spending limits | System/plan dependent | Organization/billing admins manage pay-as-you-go/spend controls |
| Payment methods | Legacy workspace page or legacy billing | Billing account/profile |
| Missed payment | Documentation mentions downgrading to Free | New engine may **deactivate the workspace** after the payment retry cycle |

**Never equate “downgraded to Free” with “deactivated”.** The consequences of non-payment depend on the billing engine currently managing the subscription.

### 11.3. Billing Migration Runbook

1. Record the current billing owner and backup owner.
2. Verify the subscription belongs to the right organization/billing account.
3. Read official migration notices, not unverified forwarded messages.
4. Verify billing admins post-migration.
5. Check payment methods, invoice address, billing profile, tax information, and notification emails.
6. Reconcile users on plan and forecast usage meters.
7. Verify spending limits remain appropriate and are applied in the right place.
8. Update internal runbooks with **both legacy and new paths** during the transition window.
9. Perform **read-only** permission checks for two owners; do not trigger fake payments.
10. Schedule a review of the first post-migration invoice.

## 12. Beyond Seats: Four Usage Meters That Can Generate Costs

### 12.1. Currently Documented Bitbucket Cloud Meters

Per current plan management guidance, Bitbucket Cloud tracks:

| Meter | Unit | What Increases Consumption |
| --- | --- | --- |
| **Pipelines Build Minutes** | Build minutes | CI/CD execution time weighted by runner size |
| **Git LFS Storage** | GB stored | Binary assets stored via Git LFS |
| **Packages Storage** | GB stored | Container images and language packages stored in Bitbucket Packages |
| **Packages Network** | GB transferred | Downloading/pulling packages from the registry |

**Billable users** and **metered usage** are two distinct components. A team with few seats can still consume huge build minutes or package network bandwidth, whereas a large team primarily reviewing code may consume very little metered usage.

### 12.2. Build Minutes Example with Runner Multiplier

Per Atlassian's example, billed duration is affected by the **runner size multiplier**:

~~~text
Step A runs 5 minutes on a 2x size runner
Billed build minutes = 5 × 2 = 10 minutes

Step B runs 12 minutes on a 1x size runner
Billed build minutes = 12 × 1 = 12 minutes

Reference total = 22 build minutes
~~~

This example **is not a monetary invoice**. To calculate actual billing, obtain allowances, rates, and billing cycles from the billing engine. Atlassian notes builds running on **self-hosted runners** do not count toward the build-minute meter under current descriptions, though the organization still pays for hosts, VMs, networking, operations, and runner maintenance.

### 12.3. Why Does Packages Network Grow Easily?

~~~text
A package has size 1 GB.
A CI job downloads the package 10 times during the period.
Reference network transfer = 1 GB × 10 = 10 GB.
~~~

In practice, caching, layers, and registry metering apply; do not use an illustrative formula to determine exact billing. Check actual Atlassian metered usage.

### 12.4. Activities That Do Not Consume Usage Meters

Atlassian lists many standard Git/PR activities that **do not incur charges on these four meters**, such as:

- Storing repositories, branches, and pull requests per plan terms.
- Reviewing, commenting on, or approving PRs.
- Browsing code or viewing diffs in the UI.
- Normal Git push/pull operations.
- Merge checks, deployment permissions, and access controls.

However, **the user performing them may still be a billable workspace member**. “Does not increase metered usage” does not mean the user is free.

### 12.5. How to Check Consumption

**For the new model:**

1. Open Atlassian Administration.
2. Select organization → **Usage → Meters**.
3. Select the Bitbucket meter to inspect.
4. Review allowance, current usage, billing period, and trends.
5. Identify contributing workspaces/repos if the dashboard supports it.
6. Correlate against release schedules, runner size changes, and Pipelines runs.

**For the Bitbucket workspace:**

1. Open Workspace settings.
2. Locate **Plans and Billing** or **Pipelines usage** per the current experience.
3. Inspect build minutes by repository and run when supported by the UI.
4. Isolate anomalous jobs and open pipeline details to diagnose.
5. If usage spikes occur, consult Platform/DevOps before altering critical CI steps.

Never edit `bitbucket-pipelines.yml` or disable security scanning just to cut costs without owner review.

## 13. Cost Control Accountability: Avoiding Surprise Bills

### 13.1. Costs Have Two Axes

~~~text
Bitbucket Cloud cost governance
├── User-based:
│   ├── workspace members on plan
│   ├── seat counts/tiers and billing term
│   └── changes during onboarding/offboarding
└── Usage-based:
    ├── Pipelines Build Minutes
    ├── Git LFS Storage
    ├── Packages Storage
    └── Packages Network
~~~

Additionally, an organization may spend money on self-hosted runners, external cloud registries, or integrated app licenses. Do not lump everything into a single “Bitbucket seats” bucket and ignore related expenses.

### 13.2. Recommended Seat Policies

1. Every member addition request must include a team owner and cost center.
2. Reconcile **users on plan** monthly, not only users with repo permissions.
3. Update groups/roles via the Mover workflow.
4. Departing personnel must have **workspace/product access** removed after ownership handoff.
5. Contractors have explicit access expiry dates and periodic owner checks.
6. Review bot/service identities and avoid creating paid user seats unnecessarily when proper access tokens exist.
7. Every subscription has a primary billing owner and a backup owner.
8. Every plan change must be approved for both security and cost.

### 13.3. Recommended Pipelines/Packages Policies

- Reduce duplicate triggers: branch, PR, and custom triggers can overlap to produce multiple runs.
- Use `changesets`/run conditions when sound for test quality, without skipping mandatory security steps.
- Use caching properly, pin dependencies, and trim unnecessary build images.
- Do not repeatedly rerun deterministic failing tests without investigating.
- Review runner sizes and durations; avoid defaulting to oversized configs.
- Enforce appropriate retention policies for packages and Git LFS objects without deleting artifacts used in production.
- Limit repeated package downloads using controlled caches.
- Tie usage spike monitoring to repository owners rather than waiting for the end-of-cycle invoice.

### 13.4. Spend Controls and Alerts

In the new billing experience, Atlassian documents:

- **Organization/billing admins** can manage pay-as-you-go usage and spending limits per permissions.
- Usage notifications fire when approaching allowances/limits.
- Allowances for certain meters are tracked **at the organization level** across linked workspaces per the migration model.
- Workspace admins can view repository-level consumption details in the corresponding UI.

**Spend caps can disrupt service if they block exceeding a threshold:** for instance, critical pipelines may stop running when quota/allowance runs out depending on settings. Design thresholds/alerts with DevOps and Finance rather than setting abrupt caps without an outage plan.

## 14. Security Responsibilities Tied to Member Management

### 14.1. 2SV and IP Allowlisting

Bitbucket Cloud Premium includes **Access controls** features such as:

- Requiring two-step verification (2SV) for users accessing private workspace content.
- Restricting access via IP allowlisting.
- Depending on Premium policies, restricting public content in the workspace.

Check under **Workspace settings → Access controls** if supported by plan/permissions. Do not confuse a 2SV requirement protecting private content with an organization-wide IAM/SSO policy.

If someone fails to satisfy 2SV/IP requirements, they may be unable to clone/push to a private repository despite holding membership. **Do not conclude from this that they do not occupy a seat.**

### 14.2. Service Identities and CI/CD Integrations

When creating a webhook, runner, OAuth consumer, or access token:

1. Identify an operational owner.
2. Select credentials with minimum scope.
3. Store in a secret manager and configure expiry/rotation.
4. Never make an employee's personal account the sole owner of a departing integration.
5. Check whether that identity is currently a billable workspace member.
6. During offboarding, revoke tokens that can continue accessing outside the UI.
7. Never assume removing a seat automatically stops all webhooks/runners.
8. Document links to repositories, projects, pipelines, and consuming services.

**There is no “one token = one seat” formula.** An access token is a credential, whereas a billable user depends on workspace membership of the relevant identity. Rely on the actual roster in Atlassian.

### 14.3. External Collaborators and Public Repositories

- Public repositories can be viewed by outsiders without becoming workspace members.
- If a contractor is added as a workspace member to access a private repository, account for the seat/budget and permission scope.
- Never turn private source public just to reduce seats.
- An external user invited directly to a repository may become a workspace member depending on the flow; **verify the roster after inviting**.
- For contractors, specify expiration dates and personal data/contractual responsibilities.

## 15. What Happens If Payment Is Not Made on Time?

Atlassian describes **different behaviors depending on the billing system**:

| Model / Alert | Possible Consequence |
| --- | --- |
| **Legacy billing** | Subscription may downgrade to Free with the 5-user limit, losing certain Premium settings; private repositories may become read-only if over threshold |
| **New / migrated billing engine** | Workspace may be **deactivated** once the payment retry cycle completes without payment |
| **Exceeding Free user cap** | Users may be unable to push to private repositories; must reduce users or upgrade |
| **Usage meter hits configured limit** | Related runs/extensions may be restricted per billing controls |

**Do not guess whether it will merely go read-only or be deactivated.** The billing admin must check notifications, the subscription engine, and current policies; if needed, contact Atlassian Support to resolve.

### 15.1. Payment Incident Prevention Runbook

1. Designate primary and backup billing admins, at least two per Atlassian recommendation.
2. Verify payment methods are unexpired, along with billing addresses and invoice recipients.
3. Monitor email/payment notifications, payment retries, and subscription deadlines.
4. Audit billable users before renewal or tier changes.
5. Monitor usage meters and overages to prevent unexpected fluctuations.
6. If a payment fails, alert Finance and billing admins immediately without waiting for repository restrictions.
7. Never allow developers to enter personal cards or spin up new paid workspaces as unapproved “rescues”.
8. If service has already been restricted, coordinate via billing admin/Support and assess impact on CI, deployments, and collaboration.
9. After recovery, verify subscription status, repository write access, branch protections, pipelines, and billing contacts.

## 16. Periodic Governance Workflows in the Organization

### 16.1. Recommended Schedule

| Cadence | Task | Owner |
| --- | --- | --- |
| **Upon Joiner/Mover/Leaver** | Grant or revoke workspace/product/repository permissions | IAM + Team owner |
| **Weekly** | Review pending invites, contractors, ad-hoc admin grants | Workspace owner |
| **Monthly** | Export roster, reconcile seats, inspect usage/overages | Workspace admin + FinOps |
| **Before billing cycle** | Verify payment/plan/allowance/contacts | Billing admin |
| **Quarterly** | Access recertification, admin roles, bot credentials, repo group defaults | Security + Project owners |
| **Before migration / plan change** | Assess feature/budget impact, check billing engine | Finance + Platform |
| **Post-incident** | Revoke temporary privileges, audit secrets, update runbook | Incident owner |

This is a sample schedule, not a mandatory Atlassian cycle. Organizations may enforce tighter cadences based on data sensitivity and audit requirements.

### 16.2. Documentation to Maintain (Secret-Free)

- Workspace → subscription/billing account reference mapping.
- Workspace owner + backup owner.
- Billing admin(s) + backup contacts.
- RACI across IAM/Finance/Platform.
- List of groups and default permission definitions.
- Joiner/Mover/Leaver workflows with approvals.
- Periodic seat and usage meter reports.
- Logs of plan/payment/permission changes.
- Token/service identity inventory **recording only ID, owner, scope, expiry — never the secret**.
- Evidence of successful onboarding/offboarding.

### 16.3. When One Person Holds Both Repo Admin and Billing Admin

This does not have to be strictly forbidden, especially in small organizations. However, you should:

1. Ensure at least two people can handle billing if one leaves.
2. Never allow a single individual to self-approve and execute critical changes.
3. Maintain audit logs of plan changes and permission grants.
4. Perform quarterly access reviews.
5. Enforce MFA/2SV appropriately and protect privileged accounts.
6. Verify ownership transitions hand off both technical and financial duties.

## 17. Exercise A — Auditing Seats When Members Lack Repo Access

**Do not operate directly on your company workspace.** Use the following fictional data:

~~~csv
alias,workspace_member,group,repo_permission,last_login_days_ago
an,true,backend-dev,orders-api:Write,1
binh,true,reviewers,orders-api:Read,8
chi,true,admins,orders-api:Admin,3
dung,true,onboarding,None,92
em,true,mobile-dev,mobile-app:Write,12
phuc,true,legacy-group,None,150
~~~

### Requirements

1. Count total **workspace members**.
2. Count how many users have direct/known repository access per the table.
3. If the workspace is on the Free plan, has it exceeded the 5-user threshold?
4. Dung and Phuc have no repo access: are they still counted as seats?
5. If an admin only deletes the `legacy-group` group, is Phuc's seat guaranteed to be freed?
6. What must the owner verify before removing Dung/Phuc?
7. If either owns a CI token or webhook, what must be handed over?
8. After an approved Remove workspace/product access action, which screen/report will you check?
9. Write a brief summary for Finance in the format “current seats – risk – recommended action”.
10. Explain why this report contains no real user data.

### Suggested Solution

~~~text
Workspace members = 6
Users with repo permissions in table = 4
Free plan threshold = 5
Conclusion = Exceeds by 1 user under the seat definition.

Dung and Phuc still belong to the workspace ⇒ still in the billable set.
Removing only groups/permissions does not guarantee reducing seats.
Must get owner confirmation of need, transfer ownership, then Remove
workspace membership/product access if no longer needed.
~~~

**Passing criterion:** The learner distinguishes **a repo's ACL** from **workspace membership**, and does not delete users solely due to an old last login.

## 18. Exercise B — Designing Permissions and RACI for a New Team

### Scenario

A company creates workspace `team-platform` with:

- 1 Platform owner.
- 3 Backend developers.
- 2 QA reviewers.
- 1 contractor supporting PR reviews for `orders-api` for one month.
- 1 Finance representative handling invoices who **does not need to read source code**.

### Tasks

1. Identify who **needs to be a workspace member** to do Bitbucket work; do not invite Finance to the workspace just to view invoices if the billing-admin role suffices.
2. Create groups for Developer, Reviewer, Contractor, and Admin with minimum privileges.
3. Configure the default group so it does not auto-grant Write to all repositories.
4. Design `orders-api` permissions (Read/Write/Admin).
5. Designate an owner approving contractor access and an expiration date.
6. Identify an independent **workspace admin** and **billing admin**.
7. Outline the workflow when the contractor's contract ends.
8. State the implications if Finance holds billing admin without being a workspace member.
9. Build a RACI for adding seats, changing plans, and handling failed payments.
10. Design post-onboarding verification checks: User directory/product access and Repository permissions.

### Sample Answer

| Role | Workspace Membership | Repository Access | Billing Role |
| --- | --- | --- | --- |
| Platform owner | Yes | Admin when needed | Not mandatory |
| Backend developer | Yes | Write `orders-api` | No |
| QA reviewer | Yes | Read or Write per policy | No |
| Contractor | Yes for contract duration | Narrow Read on `orders-api` | No |
| Finance rep | **Not required** if not using Bitbucket | None | Billing admin in Atlassian Billing |

**Governance value:** Someone with billing responsibilities does not need to consume a Bitbucket seat just to receive invoices. However, verify Atlassian/account policies and corresponding organization permissions.

## 19. Exercise C — Reconciling Seats and Usage When Costs Rise

### Fictional Scenario

Workspace `team-platform` is on a paid plan. During the reporting period:

~~~text
Last month: 12 workspace members
This month: 15 workspace members

Pipelines:
  Test A: 15 minutes on a 2x runner, 6 runs
  Test B: 10 minutes on a 1x runner, 8 runs
  Self-hosted job: 25 minutes, 4 runs

Packages:
  6 GB package storage
  20 GB registry transfer
Git LFS:
  30 GB stored
~~~

### Requirements

1. By how many did workspace members increase?
2. Calculate reference **build minutes** for Test A and Test B.
3. Why is the self-hosted job duration not automatically added to the Pipelines build-minute meter per Atlassian's description?
4. Why must infrastructure still be budgeted for the self-hosted runner?
5. Which meters record the 6 GB storage and 20 GB registry transfer?
6. If build minute usage jumped because PR and branch workflows ran redundantly, which team should investigate?
7. Why can't you calculate the final invoice without knowing allowances, cycles, rates, and tiers?
8. Who has permission to inspect invoices/payment methods, and who should inspect repository pipeline runs?
9. When should alerts fire instead of waiting for failed payment retries?
10. Propose two cost optimizations **without sacrificing mandatory security checks**.

### Calculation Guide

~~~text
Member increase = 15 - 12 = 3 users.

Test A:
  15 minutes × runner size 2 × 6 runs = 180 build minutes.

Test B:
  10 minutes × runner size 1 × 8 runs = 80 build minutes.

Total across both cloud steps = 260 build minutes.

Self-hosted:
  25 minutes × 4 runs = 100 host execution minutes,
  not automatically added to cloud build minutes meter per current docs,
  yet still incurs machine and operational costs.

Other metered values:
  Packages Storage = 6 GB
  Packages Network = 20 GB
  Git LFS Storage = 30 GB
~~~

**Note:** These are learning numbers, excluding included allowances, subscription tiers, other runs, caching, shared allowances, currency/taxes, or actual invoices.

## 20. Common Troubleshooting Scenarios

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| User removed from repo permissions still shows in Users on plan | Still has workspace membership/group | Check User directory/product access, not just repo ACL |
| Free plan exceeds 5 users, push fails | Over user cap | Inventory members, remove unneeded memberships or approve upgrade |
| User groups missing in Bitbucket | Workspace uses centralized user management | Open User management in Atlassian Admin |
| No Remove user button | Missing workspace/user access admin or workspace quirk | Ask admin with right role; check personal workspace |
| New invitee sees too many repos | Default group has broad permissions | Fix default, revoke excess rights, review repo/project groups |
| User removed from group still views code | Access via another group/project/direct grant | Check all effective permissions |
| Read user still cannot clone private repo | Premium 2SV/IP allowlist requirements unmet | Verify controls and guide user |
| Workspace admin cannot see invoices | Lacks billing-admin role on improved engine | Ask org admin/billing admin |
| Finance has billing admin yet cannot view repositories | Billing role is not repo access | Do not grant source access just to process invoices |
| Org admin cannot update payment card | Missing billing-admin role | Grant appropriate role after approval |
| Billing moved to a different page | Subscription undergoing migration | Check billing account and Atlassian notices |
| High bill despite no new seats | Build minutes/LFS/Packages overage | Check Usage → Meters and workspace breakdown |
| Abnormal build minute spike | Rerun loops, duplicate PR/branch triggers, oversized runners | Open repository pipeline history, optimize with review |
| Cannot see usage at workspace level | Meter managed at organization level or missing permissions | Check new billing UI and roles |
| Payment failed | Unresolved payment method/credit line/invoice | Billing admin/Finance resolves before deadline |
| Workspace read-only/deactivated | Free cap or payment failure varying by billing engine | Verify subscription, contact Support |
| Old login date yet user still needs access | Seasonal/on-call user | Confirm with owner before removing |
| Former employee's token still used in CI | Offboarding only removed UI access | Rotate/revoke per credential inventory |
| Cannot remove personal workspace owner | Legacy personal workspace constraint | Evaluate repo transfer; do not arbitrarily delete account |
| CSV export with emails shared broadly | Export workflow lacks data protection | Restrict access, delete copies, handle incident per policy |

### Diagnostic Decision Tree

~~~text
Is the issue about members or costs?
│
├── Incorrect member permissions
│   ├── Is the person still a workspace member?
│   ├── Which groups, project/repository permissions do they hold?
│   ├── Legacy User directory or Atlassian Administration?
│   └── Need Mover, Leaver, or a single permission reduction?
│
├── Seat count overage
│   ├── Check Users on plan / product access.
│   ├── Are there people who no longer need the workspace?
│   ├── Any bots/contractors or groups with empty repo rights holding membership?
│   └── Is there approval to Remove or upgrade the plan?
│
└── Abnormal invoice / usage
    ├── Legacy or new billing engine?
    ├── Is there an authorized billing admin?
    ├── Did user count/tier/cycle change?
    ├── Meters: Pipelines, LFS, Packages Storage/Network?
    └── Are spend limits, alerts, and a payment failure runbook in place?
~~~

## 21. Self-Check Questions

1. Are workspace member and repository Read user the same or different concepts?
2. Does Bitbucket Cloud define a billable user by Git activity or workspace membership?
3. Does removing Write permission from a repo necessarily reduce the plan's user count?
4. Does someone in two groups within the same workspace count as two seats?
5. Does someone with zero repository permissions who remains in the workspace still count toward the plan?
6. What is the Free plan user threshold per current documentation?
7. Why does a public repository having many visitors not mean they are all workspace members?
8. How do Read/Write/Admin permissions differ for a repository?
9. What risk can a default group pose when inviting new members?
10. Do group permissions on new and existing repositories always change simultaneously?
11. When do you use Bitbucket.org User directory versus Atlassian Administration?
12. Which role can revoke product access in centralized user management?
13. Why is removing repo permissions insufficient to offboard a departing employee?
14. What must you transfer before removing a workspace admin?
15. Why must CSV exports be protected as personal data?
16. Can a workspace admin automatically view and pay all invoices in improved billing?
17. Can a billing admin automatically read all repository code?
18. Why should you have at least two billing admins?
19. What change do the dates 26/10/2026 and late March 2027 relate to?
20. Why must “new user management” and “new billing engine” be checked independently?
21. What are the four Bitbucket usage meters?
22. How many build minutes does a 5-minute step on a 2x runner consume?
23. Does a self-hosted runner not consuming build minutes per docs mean zero cost?
24. What consequences can missed payments trigger on the new billing engine?
25. Why must you never auto-delete users based solely on last login?
26. When a contractor's contract ends, how must groups, tokens, and owners be checked?
27. Must Finance staff reading invoices be workspace members?
28. Can a user failing 2SV requirements still occupy a seat?
29. Why must you never cut costs by disabling mandatory security tests?
30. Who should own actioning a Packages Network spike?

### Key Answer Hints

- **Q2:** Workspace membership per the Bitbucket plan user list.
- **Q3:** No. Must check whether workspace membership/product access remains.
- **Q4:** Do not double-count identities across multiple groups.
- **Q5:** Can still be billable while remaining a member.
- **Q6:** 5 users.
- **Q9:** New members may inherit overly broad repo access.
- **Q12:** User access admin or an appropriately delegated role.
- **Q13:** The person still holds workspace membership and other credentials/permissions.
- **Q17:** No; billing permissions and repo permissions are distinct.
- **Q18:** Avoid losing billing access if one person is absent.
- **Q19:** Rollout of pay-as-you-go billing for monthly Bitbucket subscriptions.
- **Q21:** Pipelines Build Minutes, Git LFS Storage, Packages Storage, Packages Network.
- **Q22:** 10 build minutes.
- **Q23:** No; hosts, cloud VMs, operations, and maintenance still incur costs.
- **Q24:** The workspace may be deactivated after the retry cycle.
- **Q27:** Not required if the billing-admin role suffices for their needs.

## 22. Pre-Close Checklist for Cloud Governance Period

- [ ] Identified whether the workspace uses legacy or centralized user management.
- [ ] Obtained the list of members on the plan, not just users with repo access.
- [ ] Did not confuse group/repository ACLs with billable seats.
- [ ] Identified which users are contractors, seasonal accounts, bots, or no longer needed.
- [ ] Every new invite has a team owner, purpose, level, duration, and budget approval.
- [ ] Default group does not unintentionally grant broad Admin/Write permissions.
- [ ] Repository/project groups and direct grants are thoroughly reviewed.
- [ ] No unapproved Write/Admin grants remain.
- [ ] For leavers, revoked **workspace/product access**, not merely repo permissions.
- [ ] Handed over or revoked credentials/runners/webhooks/service integrations of leavers.
- [ ] User directory/export access is restricted with clear retention.
- [ ] Organization has a workspace admin and backup owner.
- [ ] Organization has billing admins and backups (preferably at least two).
- [ ] Identified the exact billing account/profile/subscription and cost center.
- [ ] Verified user counts, plan/tier, billing cycle, and forecast.
- [ ] Identified whether the subscription uses the legacy or improved billing engine.
- [ ] Reviewed all four usage meters and trends across repo/workspace/organization.
- [ ] Understood spending controls/alerts and impact if limits are hit.
- [ ] Payment method, sold-to address, and invoice recipients confirmed with Finance.
- [ ] Payment failure runbook exists before the workspace faces restrictions.
- [ ] No billing data/PII placed in repositories, PR comments, or CI logs.
- [ ] Premium Access controls enabled and verified if required by policy.
- [ ] Seat/plan/permission changes carry audit trails and approvals.
- [ ] Never altered plans, payment cards, or removed users on a real workspace just to test this lesson.

## Official Atlassian Documentation

- [Bitbucket Cloud — Manage your plan and billing](https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/): definition of billable workspace members, Free 5-user limit, user directory, usage meters, and 2026–2027 billing migration.
- [Bitbucket Cloud — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): adding members, default groups, project/repository permissions, and View access.
- [Bitbucket Cloud — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): group permissions, default group, and impact on existing/new repositories.
- [Bitbucket Cloud — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): Read/Write/Admin permissions and direct grants.
- [Bitbucket Cloud — Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): project Read/Write/Create/Admin permissions.
- [Bitbucket KB — Removing users from a workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-bitbucket-cloud-users-from-the-plan/): two ways to remove users across legacy and Atlassian Administration.
- [Bitbucket KB — User removed from repo still listed on plan](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-removing-users-from-project-or-repository-settings-still-shows-under-users-on-plan/): why a workspace member stays billable.
- [Bitbucket KB — Push failed due to user limit](https://support.atlassian.com/bitbucket-cloud/kb/fix-error-your-push-failed-because-the-account-has-exceeded-its-user-limit/): symptoms and recovery steps when exceeding the user limit.
- [Bitbucket Cloud — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/): workspaces, Atlassian Administration, and admin delegation.
- [Bitbucket Cloud — Control access to private content](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): 2SV, IP allowlisting, and Premium policies.
- [Atlassian — Understand billing administration](https://support.atlassian.com/subscriptions-and-billing/docs/understand-billing-administration/): billing admin, billing account, contacts, and backup owner requirements.
- [Atlassian — Billing permissions by role](https://support.atlassian.com/subscriptions-and-billing/docs/billing-permissions-by-role/): permission table for invoices, methods, plans, organization/site admins.
- [Atlassian — Understand billing accounts](https://support.atlassian.com/subscriptions-and-billing/docs/understand-billing-accounts/): billing account mechanics in the new experience.
- [Atlassian — Manage billing profiles](https://support.atlassian.com/subscriptions-and-billing/docs/understand-billing-profiles/): payment methods and sold-to addresses.
- [Atlassian — Manage payment methods](https://support.atlassian.com/subscriptions-and-billing/docs/manage-payment-methods/): billing admin rights and updating cards.
- [Atlassian — Unable to make payments](https://support.atlassian.com/subscriptions-and-billing/docs/unable-to-make-payments/): payment failure impacts differing by billing engine.

> **Remember:** Effective Cloud governance must reconcile simultaneously **“who is a workspace member?”**, **“what permissions do they actually have?”**, and **“who is accountable for paying for that access and consumed resources?”**. Removing repository access does not automatically free a seat; a billing admin is not automatically a repo admin; and a small workspace can still generate substantial CI/CD expenses. Maintain Joiner/Mover/Leaver workflows, least privilege, backup billing ownership, and regular audits of users alongside usage meters to keep collaboration safe, stable, and accountable.
