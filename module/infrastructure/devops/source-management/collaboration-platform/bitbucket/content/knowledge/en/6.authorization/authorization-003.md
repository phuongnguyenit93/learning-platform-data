# Managing Permissions via Groups Instead of Individual Grants

> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket across workspaces, Git repositories, authorization, branches, pull requests, and code reviews; applying merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Chapter:** Authorization  
> **Scope:** Bitbucket **Cloud**. UI steps and member management models may differ between workspaces self-managed in Bitbucket and workspaces managed via Atlassian Administration.

## Learning Objectives

After this lesson, you can:

1. Explain why managing permissions via **user groups** is easier to control and audit than granting permissions per individual account.
2. Distinguish workspace membership, project-level permissions, and repository-specific permissions.
3. Design groups by job role and choose the right Read, Write, Create, or Admin level.
4. Add groups to projects to apply consistent permissions across multiple repositories.
5. Handle repository exceptions, direct individual grants, and groups with members spanning multiple roles.
6. Review and revoke permissions when personnel change and verify actual access permissions.

## 1. Why Grant Permissions via Groups?

A workspace can contain many projects, and each project can contain many repositories. If an administrator had to add each employee individually to each repository, the number of permission entries would grow rapidly and become difficult to maintain when people switch teams, leave the company, or join short-term projects.

For example, the Commerce team has 12 developers and 5 QA engineers working across 8 repositories. If each person receives individual permissions, the administrator must remember to update numerous entries whenever staffing changes. When using groups:

- Add new developers to the `commerce-developers` group.
- Assign that group Write permission on the Commerce project.
- Repositories in the project receive project-level permissions per configuration.
- When a developer switches teams, update group membership; then inspect any direct permissions or permissions from other groups.

**Organizational principle:** define roles and access scopes first, then assign permissions to the corresponding groups. Members inherit permissions through the groups to which they belong.

```mermaid
flowchart TD
    U1["Developer A"] --> G1["commerce-developers"]
    U2["Developer B"] --> G1
    U3["Developer C"] --> G1
    U4["QA A"] --> G2["commerce-qa"]
    U5["QA B"] --> G2
    G1 --> P["Project: Commerce"]
    G2 --> P
    P --> R1["checkout-api"]
    P --> R2["payment-adapter"]
    P --> R3["order-worker"]
```

In the diagram, each person can belong to one or more groups based on actual responsibilities. Groups are assigned permissions at the project; those permissions apply to repositories within the project according to Bitbucket Cloud's project permissions mechanism.

### Key Benefits

| Benefit | Individual Grants | Group-Based Grants |
| --- | --- | --- |
| Onboarding | Add permissions across multiple projects/repositories | Add member to an already configured group |
| Team Transfer | Find and edit numerous permission entries | Update membership and review exceptions |
| Offboarding | Must hunt for direct permissions in many places | Remove member from groups, then check remaining permissions |
| Auditing | Hard to explain why each person has access | Easy to cross-check role, group, scope, and owner |
| Consistency | Easy to misassign Read/Write/Admin across repos | Apply a unified policy for the same role |

Group-based management does not mean never granting direct permissions. An exception for a support specialist or auditor for a short period may be necessary; exceptions must have a justification, approver, scope, and review/revocation date.

## 2. Understanding Three Layers: Membership, Project, and Repository

A common misconception is that **being added to a workspace** equates to **being able to read all repositories**. Three questions must be separated:

1. Is the person a workspace member and which groups do they belong to?
2. Which permissions are those groups granted on which projects?
3. Does a specific repository have any additional permissions or exceptions?

```mermaid
flowchart TB
    W["Workspace membership"] --> G["User groups / membership"]
    G --> P["Project permissions"]
    P --> R["Repositories in project"]
    G --> D["Default access for new repositories (if configured)"]
    D --> R2["New repositories"]
    I["Direct grants / repository exceptions"] --> R
```

| Layer | What Does It Manage? | Example |
| --- | --- | --- |
| **Workspace membership** | Who is a member of the workspace, invited, and in which groups | Developer A is a member of workspace `acme-engineering` |
| **User group** | Collection of people with similar roles/access needs | `commerce-developers` |
| **Project permissions** | Permissions of a user/group across all repositories in a project, existing and new | `commerce-developers` has Write in project Commerce |
| **Repository permissions** | Permissions specific to a particular repository or repo-level exceptions | `security-auditors` has Read on `payment-adapter` |
| **Branch restrictions / merge checks** | Conditions to push/merge into branches | Only allow merging PRs after passing review and build checks |

Bitbucket Cloud supports **project permissions** so administrators can grant permissions to all repositories in a project without configuring each repo individually. Project permissions are inherited down to repositories; repository administrators can view inherited permissions but cannot edit them in repository settings. See [Atlassian — Configure project permissions](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/).

**Note:** Project-level permissions do not replace workspace membership. A person must belong to the workspace or hold a valid invitation; only then can the group or account be granted appropriate project/repository permissions. Inviting someone to a workspace without granting project/repository permissions may only create membership without granting read access to private source code.

## 3. Designing Groups by Role and Scope

Group names should indicate **who belongs to the group** and **the scope of work**. Prefer stable groups aligned with functions or products, avoiding creating new groups for individuals or short-lived tickets.

### Example Groups for ACME Workspace

| Group Name | Typical Members | Purpose |
| --- | --- | --- |
| `workspace-admins` | Workspace administrators | Administer workspace, groups, and workspace-level settings |
| `platform-engineers` | Platform Engineering | Maintain infrastructure, CI/CD tooling, and platform repositories |
| `commerce-developers` | Commerce Developers | Develop Commerce product source code |
| `commerce-qa` | QA/automation testers | Read code, test, and coordinate change verification |
| `security-auditors` | Approved audit/security staff | Read repositories within audit scope |
| `external-partners-commerce` | Approved partners | Limited access to designated projects/repositories |

The names above are illustrative conventions. Groups should consistently use lowercase, hyphens, and prefixes per internal standards. Do not put sensitive information or personal names into group names.

### Avoiding Overly Broad Groups

An `all-developers` group with Write across every project gives members who only need to view code push access to places they do not need. Split by product domain or function when permissions differ.

Conversely, do not create `developer-A` and `developer-B` groups if they share the same role and scope. Groups are designed around **needed permissions**, not headcount.

### Multi-Group Membership

A person can belong to multiple groups: e.g., a developer is both in `commerce-developers` and `security-champions`. When auditing that person's permissions, check all groups, direct grants, and project/repository permissions. **Removing one membership does not guarantee they lose all permissions** if other groups or direct grants remain.

## 4. Choosing the Right Permission Level

Bitbucket Cloud uses different permission levels at projects and repositories. Do not confuse **Create** at the project level with **Write** at the repository level.

### 4.1. Project Permissions

| Permission Level | Meaning | Who Usually Needs It? |
| --- | --- | --- |
| **Read** | Read-only access to repositories in the project | QA needing only to view code, auditors, integrators needing read access |
| **Write** | Access, edit, and create content on repositories in the project | Developers, automation maintainers when appropriate user rights are needed |
| **Create** | Create repositories in the project and have Write on the project's repositories | Leads responsible for creating new repositories in the project |
| **Admin** | Full administrative rights over the project and its repositories, including changing settings and permissions | Project owners / designated admin groups |

These levels are hierarchical: Admin includes Create, Write, and Read; Create includes Write and Read. Therefore, do not grant Create to developers just because they need to push code. Most developers need Write; only those who actually create repositories in the project need Create.

### 4.2. Repository Permissions

| Permission Level | Meaning | Who Usually Needs It? |
| --- | --- | --- |
| **Read** | View, clone, and fork code; cannot push changes | Read-only users |
| **Write** | Contribute by pushing changes to the repository, within limits of other rules | Developers |
| **Admin** | Change repository settings, manage permissions, and delete the repository | Designated repository owners/maintainers |

**Create is not a repository permission level.** It is a project-level permission. Atlassian documentation describes repository levels as Admin, Write, and Read. See [Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/).

### 4.3. Permissions Do Not Replace Branch Controls

Write allows users to contribute to a repository, but it does not mean every branch allows direct pushes. Branch restrictions can limit who can push/merge; merge checks can require approvals, successful builds, and zero open tasks. Code review and CI/CD are separate control gates.

For example, the `commerce-developers` group has Write on project Commerce; the `main` branch can still be protected so changes are only merged via pull requests and configured conditions.

### 4.4. Distinguishing Workspace Permissions

Workspace admin permissions affect workspace-level settings and scope. Permission to create repositories in a project and project admin permissions should be granted intentionally at the proper layer. Someone with workspace Admin typically has far broader impact than someone who only needs Write on a project. Keep the number of workspace admins to a minimum.

## 5. Process for Designing a Permission Matrix

Before creating groups, draft a matrix for each project. Example:

| Group | Project Commerce | Project Platform | Rationale |
| --- | --- | --- | --- |
| `workspace-admins` | Per workspace admin role | Per workspace admin role | Workspace-level administration, limited count |
| `commerce-developers` | Write | Not granted by default | Needed for Commerce code development |
| `commerce-qa` | Read | Not granted | Needed to read and verify Commerce changes |
| `platform-engineers` | Not granted by default | Write | Maintain platform tools and infrastructure |
| `security-auditors` | Read per audit cycle | Read per audit cycle | Approved audit scope |
| `external-partners-commerce` | Read or Write limited by contract | Not granted | Access only to assigned deliverables |

This matrix is an example; final permissions must be based on job function, data classification, partner agreements, and corporate policy.

**Decision process for each cell:**

1. Does the user need to view code or modify code?
2. Do they need to manage settings, member permissions, or repositories?
3. Do they need to create new repositories in the project?
4. Which repositories contain sensitive data or fall outside the role's scope?
5. Does the permission need an expiration date or re-approval?

If the answer is merely “need to read code,” start with Read. If pushing changes is needed, consider Write. Create/Admin must have a specific administrative justification.

## 6. Creating Groups and Managing Membership in Bitbucket Cloud

The group management UI depends on the workspace administration model.

### 6.1. Workspaces Self-Managing User Groups in Bitbucket

For workspaces with **User groups** in Bitbucket Cloud:

1. Select the workspace from the avatar or the **All workspaces** list.
2. Open **Settings → Workspace settings**.
3. Under **Access management**, select **User groups**.
4. Select **Create group**.
5. Name the group by role/scope, e.g., `commerce-developers`.
6. Add members by username or email as permitted.
7. Review workspace permission settings and **Default repository access** if displayed by the UI.
8. Select **Confirm/Submit** to save and verify the member list.

A group can be selected as the **default group** so new members are added to it when workspace invitations are accepted. However, membership in the default group **does not automatically grant permissions on all projects/repositories** unless the group has been granted corresponding permissions. Use the default group to onboard/screen new members before assigning necessary permissions.

Some workspaces have default permission settings for new repositories. Understand the scope clearly before choosing Read/Write/Admin; a group with broad default permissions can be added to newly created repositories per configuration. Existing repositories may require separate grants via project/repository settings.

### 6.2. Workspaces Managed via Atlassian Administration

If the workspace belongs to an organization in **Atlassian Administration**, member/group management may reside in `admin.atlassian.com` with organization-level default groups. Bitbucket documentation directs workspaces within an organization to use the corresponding **Default groups and permissions** documentation.

In this model, perform two parts:

- Manage groups and members following the organization/Atlassian Administration process.
- In Bitbucket, grant that group permissions on the appropriate project or repository.

Do not assume a group created in Atlassian Administration automatically has read permissions on all Bitbucket repositories. Check project permissions after the group exists.

## 7. Assigning a Group to a Project to Apply Permissions Across Multiple Repositories

This is the right approach when multiple repositories within the same project share a user group and permission level.

**Steps in Bitbucket Cloud:**

1. Open the workspace and select **Projects**.
2. Open the project to authorize, e.g., `Commerce`.
3. Select **More actions (…)** next to the project name → **Settings**.
4. Under **General**, select **Project permissions**.
5. Select **Add users or groups**.
6. Enter the created group name and select the exact match.
7. Select the appropriate permission: **Read**, **Write**, **Create**, or **Admin**.
8. Select **Confirm** to save.
9. Verify the group appears in the list with the selected permission.

Project permissions apply to **existing and new repositories** belonging to the project. If you are a repository admin, you can see inherited permissions from the project but cannot edit those inherited permissions in repository settings. This helps reduce repetitive per-repo permission grants.

### Authorization Example

Suppose project `Commerce` has:

- `checkout-api`
- `payment-adapter`
- `order-worker`

Granting `commerce-developers` Write on project Commerce gives the group Write access to repositories in the project via inheritance. When a new repository is added to the same project, project permissions continue to apply.

| Group | Project Commerce Permission Level | Expected Outcome |
| --- | --- | --- |
| `commerce-developers` | Write | Can contribute to Commerce repositories |
| `commerce-qa` | Read | Can view code within Commerce scope |
| `security-auditors` | Read | Can read repositories during the audit cycle |
| `workspace-admins` | Admin per assigned role | Administer the project and its repositories |

There is no need to add the same group to individual repositories if project permissions already satisfy the requirement.

## 8. Using Repository-Level Permissions for Controlled Exceptions

Not every repository in a project has the same sensitivity or owners. When a repository needs an exception, use **Repository permissions** on that repo.

Example: project Commerce has 8 repositories; the `external-partners-commerce` group is not granted project-level permissions, but the partner needs Read solely on `checkout-sdk`. You can grant repo-level permission on just that repository if aligned with policy, while verifying the partner does not hold permissions through another group or direct grant.

**Steps:**

1. Open the repository to modify.
2. Select **More actions (…) → Settings**.
3. Select **Repository permissions** or **User and group access** depending on the workspace UI.
4. Select **Add users or groups** if available, find the group, and assign the appropriate Read/Write/Admin level.
5. Check the permission list after saving.

Repository-level permissions suit per-repository exceptions. Avoid creating too many exceptions because they make permissions hard to audit and easy to forget when teams change.

**Notes on inherited vs. direct permissions:**

- Project permissions apply to repositories belonging to the project.
- Permissions granted directly to a user or group on a repository form a separate permission path.
- Changing a permission in one place does not necessarily remove permissions granted elsewhere.
- When removing a group from a project, a person may still retain permissions through another group membership or a direct repository grant.
- When editing a group's permission from a repository, that change can become repository-specific configuration; do not assume it updates the group's membership or permissions workspace-wide.

Therefore, before removing or downgrading permissions, check **all permission paths** for that group/user.

## 9. Onboarding, Role Transfers, and Offboarding Workflows

### 9.1. Onboarding a New Employee

1. Verify the target account and workspace.
2. Identify the role, projects, and repositories requiring access.
3. Add the employee to the appropriate group(s).
4. Verify the group is assigned the proper project permissions.
5. Check exceptional repository permissions if the job requires them.
6. Confirm the user can access the exact scope; do not grant Admin simply to fix a missing permission error.

**Example:** A new Commerce developer is added to `commerce-developers`. The group already has Write on project Commerce, so the developer receives appropriate permissions on the project's repositories. There is no need to add the account to each repository.

### 9.2. Transferring Teams or Changing Roles

When a developer moves from Commerce to Platform:

1. Confirm the transition timing with both team owners.
2. Remove the person from `commerce-developers` if they no longer have Commerce tasks.
3. Add them to `platform-engineers` if the new role requires it.
4. Check direct grants on old projects/repositories and other groups.
5. Confirm the user no longer accesses data beyond the new job scope.

Do not just add them to the new group and ignore the old group; doing so allows old permissions to persist.

### 9.3. Offboarding

When an employee leaves the organization or a partner contract ends:

1. Revoke or disable the account per identity/organization procedures.
2. Remove from corresponding Bitbucket/Atlassian groups.
3. Check direct grants at projects/repositories.
4. Check admin permissions, SSH/access keys, tokens, app passwords, or related automation credentials per security procedure.
5. Confirm remaining pull requests, webhooks, runners, and operations have replacement owners.
6. Record evidence of revocation and completion timestamp.

Removing a member from one group only removes permissions flowing through that group. If the user remains in other groups or holds direct grants, they can continue accessing resources.

## 10. Reviewing and Auditing Permissions

Configuring permissions accurately once does not guarantee they stay accurate. Teams need periodic review schedules and event-driven reviews: team transfers, project changes, contract endings, security incidents, creating new projects/repositories, or changes in data classification.

### 10.1. Checking Members and Permissions

In workspaces with **User groups/User directory**:

- Open **Workspace settings → User groups** to inspect groups, members, and group permissions.
- Use **User directory** to look up members; the **View access** feature can display groups they belong to and repositories with direct grants.
- Inspect group-based permissions and direct permissions separately; some direct-access views do not list all repositories a user can access via groups.
- Open **Project settings → Project permissions** to check which groups are granted Read/Write/Create/Admin.
- Open **Repository settings → Repository permissions** to spot exceptions.

If the workspace manages members through Atlassian Administration, inspect group membership there and cross-check project/repository permissions in Bitbucket.

### 10.2. Audit Checklist

| Question | Required Evidence | Action When Non-Compliant |
| --- | --- | --- |
| Does every group have an accountable owner? | Owner/contact name in internal catalog | Assign an owner and backup |
| Do members still hold the right role? | Member and group lists | Remove members no longer on the task |
| Are project permissions minimal as needed? | Project permissions list | Downgrade Read/Write/Create/Admin to appropriate level |
| Are users granted directly outside groups? | Repository permissions / User directory | Document reason, owner, and review date; revoke if unneeded |
| Is a high-privilege group overly broad? | Admin/Create list and members | Narrow membership, separate admin group |
| Is a new group granted access to existing repositories? | Project permissions or repo permissions | Add group to appropriate project or repo |
| Do new repositories receive proper default permissions? | Default access and project check | Fix config or assign project permissions |
| Are critical branches protected? | Branch restrictions, merge checks | Configure rules based on risk |
| Have departing staff had all access paths revoked? | Offboarding results and permission check | Handle remaining direct/group/credential access |

### 10.3. Recommended Review Cadence

- **On onboarding/offboarding:** update immediately per HR workflows.
- **On team or project transfer:** check both new and old permissions.
- **Quarterly or per policy:** audit Admin, Create, partner permissions, and access to sensitive repositories.
- **Post-incident:** inspect accounts, groups, direct grants, and credentials linked to the incident scope.

Specific cadence depends on data classification and organizational policy; repositories holding sensitive source code may require more frequent reviews.

## 11. Real-World Scenarios and How to Handle Them

| Scenario | Possible Cause | Resolution |
| --- | --- | --- |
| New employee is in workspace but cannot read repo | Lacks project/repo permissions; default group lacks grants | Check membership and Project permissions; assign appropriate group |
| New group cannot access old repositories | Group is not automatically added to existing repos/projects | Add group to Project permissions or required repos |
| Group has permissions on new repositories but not old ones | Default access config for new repos differs from existing grants | Audit existing repos and update via project/repo permissions |
| Removed employee from group but still accesses repo | Still belongs to another group or has direct permission | Inspect all group memberships and direct grants |
| Developer needs to push but only has Read | Wrong permission level assigned or group lacks Write | Verify exact project/repo and grant Write to appropriate group |
| Developer can push but cannot merge to main | Blocked by branch restrictions or merge checks | Check pull request, approvals, builds, and merge permissions |
| User granted Create even though only editing code | Confused Create with Write at project | Downgrade to Write if creating repositories is unneeded |
| Repository admin cannot edit project permission | That permission is inherited from the project | Make changes in Project settings |
| Partner sees more repositories than contracted scope | Overly broad Write/Read granted at project or via another group | Narrow group/project scope; use repo-level access if needed |
| Changed default access but existing repo permissions unchanged | Default access does not update old repos in the active model/config | Inspect and update existing repos individually; do not assume auto-sync |

## 12. Comprehensive Practical Exercise

**Context:** Workspace `acme-engineering` has two projects:

- `Commerce`: contains `checkout-api`, `payment-adapter`, and `order-worker`.
- `Platform`: contains `ci-templates` and `deploy-tools`.

The organization has 4 Commerce developers, 2 QA engineers, 3 platform engineers, 1 auditor, and 2 integration partners. Administrators want to manage permissions through groups and avoid individual grants.

### Tasks

1. Propose groups and each group's role.
2. Create a Read/Write/Create/Admin matrix for the two projects.
3. Explain why regular developers do not need Create or Admin.
4. Assign groups to projects using Project permissions.
5. Create a scoped repository exception for the partners if the scenario requires it.
6. Simulate transferring one developer from Commerce to Platform and outline steps to revoke old permissions.
7. Verify direct permissions and group-based permissions before concluding.

### Suggested Solution

| Group | Commerce | Platform | Rationale |
| --- | --- | --- | --- |
| `workspace-admins` | Admin per workspace admin role | Admin per workspace admin role | Workspace-level administration, limited count |
| `commerce-developers` | Write | Not granted | Commerce product development |
| `commerce-qa` | Read | Not granted | Read code and test Commerce |
| `platform-engineers` | Not granted by default | Write | Maintain platform tools |
| `security-auditors` | Read per audit cycle | Read per audit cycle | Read-only, scoped and time-bounded |
| `external-partners` | Read or specific repo permission | Not granted | Access strictly per contract |

Do not grant Create to developer groups if they have no responsibility for creating repositories in the project. Partners who only need to view one repository should be considered for Read on that exact repo or a separate project containing only the code they are allowed to view; do not expand permissions across the whole project unnecessarily.

### Completion Criteria

- Groups are designed by role and access scope.
- Project permissions are properly assigned and applied to repositories in the project.
- Can distinguish project permission, repository permission, and workspace membership.
- Create/Admin are not over-granted.
- Can describe how to check and revoke leftover permissions when personnel change roles or leave the organization.

### Self-Check Questions

1. Why does adding someone to a workspace not necessarily allow them to clone private repositories?
2. How does Project permission Write differ from Create?
3. If a new group is created, why must its permissions on existing repositories be checked?
4. Does removing a user from one group guarantee they lose all repository permissions? Why?
5. When should Project permissions be used, and when are Repository permissions needed?
6. Why are branch restrictions and merge checks still needed even if developers have Write?
7. Why should Admin groups have few members and be reviewed regularly?
8. For workspaces managed via Atlassian Administration, what needs to be checked in Atlassian Admin and what in Bitbucket?

## 13. Official References

The documents below describe **Bitbucket Cloud**; workspaces managed via Atlassian Administration may have different group management flows.

- [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/): creating groups, members, workspace permissions, and default repository access.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): inviting members, default group, and granting permissions to groups on projects/repositories.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Read/Write/Create/Admin levels, inherited permissions, adding/removing groups, and checking permissions.
- [Atlassian — Grant repository access to users and groups](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/): repository Read/Write/Admin permissions and group permissions.
- [Atlassian — User is unable to create Bitbucket Cloud repositories](https://support.atlassian.com/bitbucket-cloud/kb/user-is-unable-to-create-bitbucket-cloud-repositories/): repository creation permission is managed in project permissions; distinguishing Create and Admin.
- [Atlassian — Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/): considerations for group and permission settings after migrating a workspace.

> **Key Takeaway:** Group-based management keeps permissions aligned with roles and easy to update when personnel rotate. Manage membership in the right place, assign project permissions for shared scope, use repository permissions only for justified exceptions, and always inspect both group permissions and direct grants.
