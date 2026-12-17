# Distinguishing Projects, Repositories, and Global Permissions in Data Center

In Bitbucket Data Center, a development organization typically manages multiple **projects**, each containing multiple **Git repositories**. A user may be permitted to log in to the instance, granted permissions at the project level, granted extra permissions for a single repository, and still be restricted on specific branches. Without distinguishing these scopes, administrators can easily grant **Global Admin** just so a developer can create a repository, or grant **Project Write** to an entire group when they only need read access to one repo.

This lesson explains the **project–repository** structure and the three permission tiers—**global, project, and repository**—while placing **branch permissions** in their proper position within the access control model. Learners will understand who can log in, who can create projects, who can create repositories inside a project, who can push/merge, and who can modify instance configuration.

The content belongs to the **Data Center** chapter of the **COLLABORATION_BITBUCKET** module. The lesson connects Bitbucket Data Center administration to collaborative development across workspaces/instances, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and team source security. The focus here is **self-managed Bitbucket Data Center**; do not extrapolate Bitbucket Cloud's permission mechanics onto Data Center.

> **Rule to remember:** **Global permissions** control instance-wide permissions (especially login and system administration); **project permissions** grant shared permissions across repositories in a project; **repository permissions** grant additional permissions for a specific repo; **branch permissions** impose restrictions on branch/tag operations after a user already holds permissions at higher tiers. As of **Bitbucket Data Center 11.0** (released December 8, 2026), current documentation still clearly distinguishes these layers. [Atlassian — Release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html).

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **Bitbucket Data Center instance**, **project**, **repository**, **branch**, **tag**, and **pull request**.
2. Explain why a user present in a user directory might still be unable to log in to Bitbucket.
3. Distinguish the four **global permission** levels: Bitbucket User, Project Creator, Admin, and System Admin.
4. Distinguish the four **project permission** levels: Read, Write, Create repository, and Admin.
5. Distinguish the three **repository permission** levels: Read, Write, and Admin.
6. Understand that project permissions are inherited by existing and newly created repositories in the project.
7. Know that repository permissions grant additional permissions on a repository, not a way to downgrade permissions inherited from a project.
8. Distinguish **Global Project Creator** from **Project Create repository**.
9. Understand that Project Admins can restrict repository admins from changing certain repository settings starting from Bitbucket 8.8.
10. Understand that branch permissions act as an additional restriction layer, applicable at the project or repository level.
11. Use user groups for role-based grants and manage permissions more effectively than per-account grants.
12. Design a least-privilege permission matrix and verify it with hands-on operations in a sandbox environment.

## 2. Four Core Concepts: Instance, Project, Repository, and Branch

### 2.1. Bitbucket Data Center Instance

An **instance** is a Bitbucket Data Center system operated by an organization, typically accessed via an internal base URL, for example:

~~~text
https://bitbucket.company.example
~~~

The instance contains users/groups, global permissions, projects, repositories, application settings, integrations, audit logs, and administrative settings. **Global permissions** apply at this scope.

### 2.2. Project

A **project** is a logical container used to group multiple Git repositories sharing the same context or owner. Projects help:

- Organize related repositories into an easily searchable and manageable group.
- Grant **project permissions** once to users or groups, applying across all repositories in the project.
- Manage certain project-level settings such as branch permissions, merge checks, merge strategies, or inherited repository settings.
- Use a **project key** as an identifier in URLs and the UI.

A project in Bitbucket Data Center is **Bitbucket's unit for organizing repositories**, not inherently a Jira project. The two products can be linked, but Jira permissions do not automatically become Bitbucket repository permissions.

### 2.3. Repository

A **repository** is a specific Git repository containing:

- Git commits, branches, tags, and source code content.
- Pull requests, comments, tasks, and review activity.
- Repository settings, hooks, access keys/tokens, and branch settings.
- Dedicated permission entries at the repository level.

For example, project COM might contain:

~~~text
Project: COM — Commerce Platform
  ├── checkout-api
  ├── payment-service
  ├── order-worker
  └── shared-contracts
~~~

Each repository is an independent Git repository with its own clone URL, branches, and commit history.

### 2.4. Branch, Tag, and Pull Request

- A **branch** is a movable reference pointing to a commit in a repository, such as `main`, `develop`, or `feature/checkout`.
- A **tag** is a label referencing a commit, commonly used to mark releases.
- A **pull request (PR)** is a workflow to propose and review changes from a source branch into a destination branch.
- **Branch permissions** can block pushes, deletions, or history rewrites on branches/tags; they do not replace repository read/write permissions.

### 2.5. Structure Diagram

~~~mermaid
flowchart TD
    I["Bitbucket Data Center instance"] --> G["Global permissions / users / groups"]
    I --> P1["Project COM"]
    I --> P2["Project PLAT"]
    P1 --> R1["checkout-api"]
    P1 --> R2["payment-service"]
    P1 --> R3["shared-contracts"]
    P2 --> R4["runner-config"]
    R1 --> B1["main / develop / feature/*"]
    R1 --> T1["Tags / releases"]
    R1 --> PR["Pull requests / code review"]
    B1 --> BP["Branch permissions"]
~~~

A project is a **logical container** for repositories; the repository is where Git actually stores commits/branches/tags. A user with permissions on a project can receive permissions across multiple repositories simultaneously.

## 3. Multi-Layered Permission Model

Bitbucket Data Center combines multiple permission scopes:

~~~mermaid
flowchart TD
    A["User or group in user directory"] --> G["Global permission: allowed to log in?"]
    G --> P["Project permission: access repository group?"]
    P --> R["Repository permission: dedicated permission on one repo?"]
    R --> B["Branch permission: is this operation restricted?"]
    B --> X["Git / PR / settings operation"]
~~~

Read in order:

1. **Identity/directory:** Bitbucket knows which user or group exists.
2. **Global permission:** Does the user/group have login permission and what level of instance admin rights?
3. **Project permission:** Which projects' repositories does the user/group have permissions on?
4. **Repository permission:** Are there additional permissions on a specific repository?
5. **Branch permission:** Is the push/merge/delete/rewrite operation on the branch/tag restricted?

### 3.1. Permissions Are Grants; Branch Rules Are Restrictions

Global, project, and repository permissions are primarily **grants**. Project permissions are inherited down to repositories; repository permissions grant additional permissions on a specific repo. Branch permissions are **additional restrictions** checked after project/repository permissions.

Example:

~~~text
User Linh:
  Global: Bitbucket User
  Project COM: Write
  Repository payment-service: (no extra dedicated grant)
  Branch main: Prevent changes without a pull request

Result:
  - Linh can log in.
  - Linh has Write permission in payment-service via Project COM.
  - Linh can push feature branches.
  - Linh cannot push directly to main if the branch restriction blocks it.
~~~

**Do not treat repository-level Read as a command to downgrade Project Write.** Repository permissions are documented as permissions granted **in addition to what the project already grants**. If a group already has Write via the project, revoking permission on one repo requires reviewing membership/project grants or designing appropriate groups/projects, not merely adding a Read row at the repository level.

## 4. Global Permissions: Instance-Wide Permissions

### 4.1. Four Global Permission Levels

Bitbucket Data Center has four global account levels:

| Global permission | Log in / browse | Create project | Manage users/groups | Manage global permissions | Edit application settings | Edit infrastructure/server config |
| --- | --- | --- | --- | --- | --- | --- |
| **Bitbucket User** | Yes | No | No | No | No | No |
| **Project Creator** | Yes | Yes | No | No | No | No |
| **Admin** | Yes | Yes | Yes | Yes | Yes | No |
| **System Admin** | Yes | Yes | Yes | Yes | Yes | Yes |

Higher levels include permissions of lower levels. Therefore:

- **Bitbucket User** is the minimum level allowing a user to log in to Bitbucket.
- **Project Creator** adds the ability to create new projects.
- **Admin** manages users/groups, global permissions, and application settings; per Atlassian, Admin has full access to projects and repositories.
- **System Admin** has full system/infrastructure configuration permissions in addition to Admin permissions; it should be restricted to very few people.

**The name "Admin" at global scope differs from "Project Admin" and "Repository Admin."** Global Admin administers the entire instance; Project Admin administers one project; Repository Admin administers one repository. Do not assign the same risk level to all three just because they share the word Admin.

### 4.2. Why Can a User in a Directory Still Fail to Log In?

An account may exist in the internal directory, LDAP, Jira directory, or Crowd yet **lack global Bitbucket access permission**. In that case, the user cannot log in to Bitbucket.

~~~text
Account exists in LDAP                  : YES
Group membership = developers           : YES
Global Bitbucket User permission        : NO
Login to Bitbucket                      : DENIED
~~~

After granting global Bitbucket User directly or via a group:

~~~text
Account exists in LDAP                  : YES
Group membership = bitbucket-users      : YES
Group bitbucket-users has Bitbucket User: YES
Login to Bitbucket                      : ALLOWED
Project COM permission                  : still evaluated separately
~~~

**Bitbucket User does not automatically grant read access to every private repository.** The user still needs project/repository permissions or content configured as public.

### 4.3. Managing Global Permissions

General UI path:

~~~text
Administration
  → Accounts
  → Global permissions
  → Add Users / Add Groups
  → select Bitbucket User / Project Creator / Admin / System Admin
  → Save
~~~

To edit permissions for an existing user/group, open the Global permissions list and check or uncheck the appropriate checkboxes. Granting permissions via groups reduces per-account operations and simplifies auditing.

### 4.4. Global Project Creator vs. Project Create Repository

Two easily confused permissions:

| Permission | Scope | Capability |
| --- | --- | --- |
| **Project Creator** | Global | Create new projects on the instance |
| **Create repository** | Single project | Create repositories inside that project; the creator becomes Repository Admin of the repo they created |

For example, a developer with Project Creator but no permissions in project COM cannot automatically create repositories in that project. Conversely, a user with only project-level Create repository can create repositories in COM, but cannot create new projects across the instance.

### 4.5. Global Admin and System Admin Must Be Protected

Global Admin/System Admin have very broad scope. One mistaken action can:

- Change user/group access across the entire instance.
- Grant or revoke global permissions.
- Alter application settings affecting multiple projects.
- With System Admin, alter infrastructure/server configuration.

Principles:

1. Grant global Admin only to Bitbucket operations staff who truly need it.
2. Grant System Admin only to personnel responsible for infrastructure/instance configuration.
3. Never use Global Admin to solve a developer lacking permission to create one repository.
4. Use project/repository permissions for development teams.
5. Check group membership and license counts when granting Bitbucket User.

## 5. Project Permissions: Shared Permissions for Repositories in a Project

### 5.1. Four Project Permission Levels

Bitbucket Data Center has four project permission levels:

| Project permission | Browse | Clone / Pull | Create, view, comment PR | Merge PR | Push | Create repository | Edit project settings/permissions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Admin** | Yes | Yes | Yes | Yes | Yes | Yes | Yes |
| **Create repository** | Yes | Yes | Yes | Yes | Yes | Yes; becomes repo admin for self-created repos | No |
| **Write** | Yes | Yes | Yes | Yes if not blocked by other restrictions | Yes | No | No |
| **Read** | Yes | Yes | Yes | No | No | No | No |

### 5.2. Read

Project Read allows users/groups to:

- Browse repositories in the project.
- Clone/pull repositories.
- Browse and contribute to pull requests as supported by documented behavior.
- Cannot push commits to repositories.
- Cannot merge pull requests.
- Cannot create repositories.
- Cannot edit project settings or project permissions.

Suited for **auditors, stakeholders, and downstream teams** who need to read source code and follow PRs without modifying Git refs.

### 5.3. Write

Project Write allows:

- Cloning/pulling repositories.
- Pushing commits to repositories in the project.
- Creating and contributing to pull requests.
- Merging PRs if not prevented by branch restrictions or other conditions.
- Cannot create new repositories in the project.
- Cannot edit project settings/permissions.

Write is the standard permission for developers, but **does not mean being able to push to every branch**. Branch permissions can block `main`, `release/*`, or tags.

### 5.4. Create Repository

Project Create repository includes Write capabilities plus the ability to:

- Create new repositories in the project.
- Become **Repository Admin of the repositories they created**.
- Does not become Project Admin.
- Cannot edit project-level permissions/settings solely from creating a repository.

This is a useful option when teams need autonomy to create repos in a governed area without managing the entire project.

### 5.5. Admin

Project Admin has permissions to:

- Browse, clone/pull, push, and merge subject to remaining conditions.
- Create and administer repositories in the project.
- Edit project settings and project permissions.
- Manage supported project-level settings, including certain branch restrictions, merge settings, and project-managed repository settings.

Project Admin is not System Admin; do not infer that they can modify Bitbucket's infrastructure/server configuration.

### 5.6. When to Grant Project Permissions?

Grant at the project level when multiple repositories share owners and collaborating groups:

~~~text
Project COM:
  checkout-api
  payment-service
  order-worker
  shared-contracts

Group com-developers:
  Project Write

Group com-auditors:
  Project Read

Group com-platform-owners:
  Project Admin (only those administering the entire project)
~~~

Project permissions apply to **existing repositories and those created later in the project**. That is why project permissions are effective for repositories sharing the same security boundary.

## 6. Repository Permissions: Dedicated Permissions for One Git Repository

### 6.1. Three Repository Permission Levels

| Repository permission | Browse | Clone / fork / pull | Create/view/comment PR | Merge PR | Push | Delete PR, edit repository settings/permissions |
| --- | --- | --- | --- | --- | --- | --- |
| **Admin** | Yes | Yes | Yes | Yes | Yes | Yes |
| **Write** | Yes | Yes | Yes | Yes if not blocked by other restrictions | Yes | No |
| **Read** | Yes | Yes | Yes | No | No | No |

### 6.2. Read

Repository Read allows:

- Viewing the repository.
- Cloning/fetching/pulling.
- Browsing and contributing to PRs per supported behavior.
- Cannot push commits.
- Cannot merge PRs.
- Cannot edit repository settings or repository permissions.

### 6.3. Write

Repository Write allows:

- Pushing commits to the repository.
- Creating PRs, commenting, and contributing to reviews.
- Merging PRs unless blocked by branch permissions/merge restrictions.
- Cannot edit repository settings/permissions.
- Cannot perform Admin-level repository administration tasks.

### 6.4. Admin

Repository Admin manages a specific repository:

- Edit repository settings and repository permissions when not restricted by the project.
- Manage repo settings such as access keys, HTTP access tokens, hooks, or other enabled features.
- Includes Read and Write capabilities.
- Delete PRs and perform repository administrative actions per policy.

Repository Admin **does not automatically become Project Admin**. Someone can be Admin of `checkout-api` while having only Read in `payment-service`.

### 6.5. When to Grant Repository Permissions?

Use repo-level permissions when a group only needs an exception for one repository:

~~~text
Project COM:
  com-developers = Write (all repos in project)

Repository shared-contracts:
  shared-contracts-maintainers = Admin
  api-consumers = Read

Repository payment-service:
  payment-security-auditors = Read
~~~

Repository permissions are described by Atlassian as granting users/groups permissions **in addition to those already granted by project permissions**. Always inspect both project-level and repository-level entries when auditing effective access.

## 7. Permission Inheritance from Project to Repository

### 7.1. Project Permissions Apply to Repos

By default, permissions set on a project are inherited by repositories within that project. When a new repo is created, project permissions apply to it as well.

Example:

~~~text
Project: COM
  Group com-developers → Write
  Group com-auditors   → Read

Repositories:
  checkout-api
  payment-service
  order-worker

Result:
  com-developers has Write in all three repos.
  com-auditors has Read in all three repos.
~~~

If `fraud-checker` is created tomorrow in COM, the project permissions continue to apply. This makes project permissions useful for repositories sharing a security boundary.

### 7.2. Repository Permissions Are Additive

Repository permissions allow adding users/groups to a specific repo:

~~~text
Project COM:
  com-developers → Write

Repository checkout-api:
  checkout-external-reviewers → Read
  checkout-maintainers → Admin
~~~

These permissions expand who has access to the repo. **Do not use repository-level Read expecting to downgrade Project Write for a user who receives Write via a group.** If permissions need to be reduced:

1. Check whether the user belongs to a group granted project Write.
2. Check direct grants on the project.
3. Adjust group membership or project-level assignments at the right scope.
4. Check repository-level entries and branch restrictions.
5. Test using the actual user account.

### 7.3. Analyzing Cumulative Permission Examples

| User | Global | Project COM | Repository checkout-api | Baseline effective outcome on repo |
| --- | --- | --- | --- | --- |
| An | Bitbucket User | Write via com-devs | No dedicated entry | Write via project |
| Bình | Bitbucket User | Read via com-auditors | Direct Write | Additional Write granted on repo |
| Chi | Bitbucket User | No COM grant | Direct Read | Read on repo |
| Dũng | Project Creator | No COM grant | No entry | Can log in/create projects globally; no read access to COM repos |
| Hà | Global Admin | No project grant needed for full access | No repo grant needed | Broad administrative access across entire instance |

This table illustrates the model; actual results also depend on groups, user directories, global Admin/System Admin roles, and branch restrictions.

## 8. Project Admins Can Restrict Repository Admins

### 8.1. Feature Since Bitbucket Data Center 8.8

By default, repository settings inherited from a project can be modified by repository admins. Starting in **Bitbucket Data Center 8.8**, Project Admins can use **Restrict changes to repository settings** to control certain changes at the repository level.

Atlassian documentation lists related areas:

- Access keys.
- HTTP access tokens.
- Project permissions.
- Branches / branch settings.
- Merge checks.
- Merge strategies.
- Hooks.

Displayed items/behavior may depend on version. Check the UI of your running instance before putting details into a runbook.

### 8.2. Important Impact

When a Project Admin enables restrictions:

- Repository admins can be prevented from editing the project-controlled setting types.
- Project Admins retain centralized administrative control over those settings.
- **Existing repository-level permission entries are not automatically deleted or altered** just by enabling the restriction.
- Audit existing permissions before enabling; do not treat the restriction as an automatic cleanup tool for all existing access.

### 8.3. Example

~~~text
Project PAY:
  Project Admins: platform-security
  Project Write: payments-developers

Repository payment-api:
  Repository Admin: payment-maintainers

Policy:
  Project Admin restricts repository admins from changing
  selected repository settings (for example, project permissions
  and hooks) where supported by this Bitbucket version.
~~~

`payment-maintainers` can still administer allowed repository areas, but cannot arbitrarily change settings locked by the Project Admin at the project scope.

### 8.4. Checking in the UI

~~~text
Project
  → Settings
  → Project permissions / repository settings controls
  → Restrict changes to repository settings
  → select settings to manage centrally
  → Save
~~~

Exact menu names may vary by version. Test on a sandbox first; after enabling, test with a Repository Admin account and verify exactly which settings remain editable.

## 9. Branch Permissions: Restricting Operations After Project/Repository Permissions

### 9.1. Branch Permissions Are Not Repository Permissions

Project/Repository permissions answer:

> Is this person allowed to work with this repository?

Branch permissions answer:

> Is this person allowed to perform this specific action on this branch/tag?

For example, a user has Write in `checkout-api`, but the `main` branch has **Prevent changes without a pull request** configured. The user can push to `feature/checkout`, yet cannot push directly to `main`.

### 9.2. Branch Permissions Are Restrictions

Per Atlassian documentation, branch permissions:

- Are based on users/groups and can allow exemptions for specific users/groups/access keys.
- Are evaluated after project and repository permissions.
- Can block unauthorized pushes or branch/tag deletions.
- Can apply to a branch name, branch pattern, or branching model.
- Can be configured at the project level to apply across project repositories, or on an individual repository.

Without branch permissions, users with commit access to a repository can push to branches under normal repository permissions.

### 9.3. Common Restrictions

| Restriction | Effect |
| --- | --- |
| **Prevent all changes** | Blocks pushes to selected branches; can block creating branches matching the pattern per feature description |
| **Prevent branch creation** | Blocks creating new branches matching the configured branch/pattern (documented in 11.0) |
| **Prevent deletion** | Blocks deleting branches or tags |
| **Prevent rewriting history** | Blocks force pushes/rebases that rewrite history |
| **Prevent changes without a pull request** | Blocks direct pushes; changes must go through a PR |

A detail to read carefully in the UI: general documentation notes state branch permissions do not prevent branch creation overall and are checked when updating existing refs; however, Bitbucket Data Center 11.0 also provides a dedicated **Prevent branch creation** restriction. Therefore, distinguish **the selected restriction** and exact version behavior rather than inferring from a single general sentence.

### 9.4. Applying at the Project Level

To protect `main` across all repositories in a project:

~~~text
Project COM
  → Project settings
  → Branch permissions
  → Add permission
  → Branches: main
  → Restrictions: Prevent changes without a pull request
  → Exemptions: release-bot (if approved)
  → Create
~~~

This action requires Project Admin. Project-level branch permissions apply to repositories in the project.

### 9.5. Applying at the Repository Level

If only `payment-service` has special release branches:

~~~text
Repository payment-service
  → Repository settings
  → Branch permissions
  → Add permission
  → Branch pattern: release/*
  → Restrictions: Prevent rewriting history
  → Create
~~~

Repository-level branch permissions are **additive** to restrictions applied from the project.

### 9.6. Distinguishing Branch Restrictions and Merge Checks

- **Project/repository permissions** determine general access/push/merge rights.
- **Branch permissions** prevent specific actions on branches/tags, such as direct pushes.
- **Merge checks** validate PR conditions such as approvals, build statuses, or tasks.

A user with Write and merge rights can still be blocked from direct pushing by a branch restriction. Conversely, a branch permission requiring a PR does not automatically ensure the PR has enough approvals or green CI; corresponding merge checks must be configured.

## 10. User Groups and External Directories

### 10.1. Internal User Directory

Bitbucket Data Center includes an **internal user directory** enabled out of the box. Admins/System Admins can:

- Create users.
- Create groups.
- Add users to groups.
- Assign global/project/repository permissions to users or groups.
- Check license status and user activity.

### 10.2. External User Directories

Bitbucket Data Center can connect to external directories such as:

- LDAP / Microsoft Active Directory.
- Jira Data Center (per supported capabilities and versions).
- Atlassian Crowd.

External directories help centralize user/group management. However, distinguish four functions:

| Function | Question |
| --- | --- |
| Authentication | Who is making the request and how is identity verified? |
| Authorization | Which projects/repositories is the user allowed to access? |
| User management | Where are user profile attributes managed? |
| Group membership | Where are group memberships stored and updated? |

A directory may serve one or more functions. **Connecting LDAP/Jira/Crowd does not automatically grant login permission to Bitbucket**: you must still assign the global Bitbucket User permission or higher to the appropriate users/groups.

### 10.3. External Directories Are Usually Read-Only in Bitbucket

With an external directory connection in read-only mode, users and groups are pulled from the external system; membership or attribute changes must be made at the **source directory** rather than edited inside Bitbucket.

Example:

~~~text
LDAP group: grp-commerce-dev
  ├── An
  ├── Bình
  └── Chi

Bitbucket:
  grp-commerce-dev → Global Bitbucket User
  grp-commerce-dev → Project COM / Write
~~~

When an employee is added to the group in LDAP, Bitbucket receives the membership via directory synchronization; corresponding permissions derive from the group grants configured in Bitbucket.

### 10.4. Why Are Groups Better Than Per-User Grants?

- Onboarding: add users to role-based groups.
- Team transfers: change membership rather than auditing every repository.
- Offboarding: remove from source groups and check remaining direct grants.
- Auditing: permission entries clearly show which groups hold access.
- Consistency: the same group receives consistent permissions across multiple repos.

However, do not create overly broad groups like `all-employees` and grant Project Write on sensitive projects. Groups must map to a **business role** with an accountable owner.

## 11. Project and Repository Creation Permissions

### 11.1. Creating a Project

Prerequisite: the user holds **global Project Creator** or a higher global permission.

Steps:

1. Open Bitbucket Data Center.
2. Select **Projects → Create project**.
3. Enter the project name.
4. Choose a short, unique, recognizable project key used in URLs.
5. Add an avatar if desired.
6. Select **Create project**.
7. Open Project settings to configure project permissions.

Example project key:

~~~text
Project name: Commerce Platform
Project key : COM
URL example : https://bitbucket.company.example/projects/COM
~~~

### 11.2. Creating a Repository in a Project

Prerequisite: hold **Create repository** or **Admin** project permission in that project (or a higher permission).

Steps:

1. Open the target project.
2. Select **Create repository**.
3. Enter repository name and slug per organizational standards.
4. Choose appropriate initialization options.
5. Create the repository.
6. Verify project permissions applied to the new repo.
7. If exceptions are needed, open **Repository settings → Repository permissions** and grant additional access.

When a repository is created, project permissions apply to it. That means repositories in the same project share baseline permissions from the project.

### 11.3. Do Not Grant Permissions Beyond Need

| Need | Appropriate permission |
| --- | --- |
| Log in and view permitted content | Global Bitbucket User + project/repo Read |
| Create new projects | Global Project Creator |
| Create repos in an existing project | Project Create repository |
| Push/merge PRs in a project | Project Write (unless otherwise restricted) |
| Administer a single repository | Repository Admin |
| Administer an entire project | Project Admin |
| Manage users/global settings | Global Admin |
| Manage server/infrastructure configuration | System Admin |

**Never grant Global Admin just to create projects/repositories.** Project Creator or project-level Create repository are narrower, more appropriate scopes.

## 12. Permission Design Example for the Commerce Team

### 12.1. Project Structure

~~~text
Bitbucket Data Center instance
  Project COM — Commerce Platform
    checkout-api
    payment-service
    order-worker
    shared-contracts

  Project PLAT — Platform Engineering
    runner-config
    deployment-templates
~~~

### 12.2. Global Groups

| Group | Global permission | Purpose |
| --- | --- | --- |
| bb-users | Bitbucket User | Users eligible to log in |
| bb-project-creators | Project Creator | Group allowed to create new projects |
| bb-app-admins | Admin | Manage users and application settings |
| bb-sysadmins | System Admin | Manage infrastructure/server config |

### 12.3. Project COM Groups

| Group | Project COM permission | Outcome |
| --- | --- | --- |
| com-developers | Write | Push/PR/merge per restrictions on COM repos |
| com-auditors | Read | Browse/clone and follow PRs |
| com-repo-creators | Create repository | Create new repos in COM and Admin self-created repos |
| com-project-owners | Admin | Administer project and repos belonging to COM |

### 12.4. Per-Repository Exceptions

| Repository | Group | Repository permission | Reason |
| --- | --- | --- | --- |
| payment-service | payment-security-auditors | Read | Dedicated audit of payment code |
| checkout-api | checkout-maintainers | Admin | Administer specific repository |
| shared-contracts | mobile-consumers | Read | Read shared contracts |

### 12.5. Branch Policy

~~~text
Project COM:
  main:
    Prevent changes without a pull request
    Prevent rewriting history
  release/*:
    Prevent deletion
    Prevent rewriting history

Repository payment-service:
  hotfix/*:
    only the payment-release group is exempted from selected restrictions
~~~

These branch rules are an illustrative design; verify exact restriction names, exemptions, and applicability in your running Bitbucket Data Center version.

## 13. Checking Effective Permissions with Practical Questions

When a user reports being unable to perform an action, analyze layer by layer:

| Operation | Check first |
| --- | --- |
| Cannot log in | User directory + global Bitbucket User permission + license status |
| Can log in but cannot see project | Project permissions or Global Admin/System Admin rights |
| Sees project but cannot clone a repo | Project/repository Read, repo access, and Git authentication |
| Can clone but push is rejected | Project/repository Write, branch restrictions, authentication/token |
| Can push feature branch but push to main is rejected | Branch permission on main |
| Can create PR but cannot merge | Write/Merge permission, branch restrictions, merge checks, and PR state |
| Cannot create repository | Project Create repository/Admin or higher permission |
| Cannot create project | Global Project Creator or global Admin/System Admin |
| Repository Admin cannot edit settings | Project Admin enabled Restrict changes to repository settings |
| Cannot edit global permissions | Global Admin/System Admin |
| Cannot edit server config | System Admin required |

### 13.1. Do Not Infer from a Single UI Clue

A user not seeing a Create repository button does not prove they lack global permission; check project permissions. A user seeing a project but not a repository may lack access to that specific repo, or the repo may be archived/have different visibility. A rejected Git push could be caused by branch permissions, SSH/HTTP authentication, or hooks—not solely a project role.

### 13.2. Auditing via Export

Bitbucket Data Center can export user lists and user permissions from **Administration → Users → Export** depending on supported features and licensing. Atlassian also documents retrieving specific project/repository permissions via REST API for reporting.

When auditing:

1. Export users and global permissions.
2. List groups and memberships from the source directory.
3. Export project permissions for sensitive projects.
4. Inspect repository-level exceptions.
5. Review branch permissions and exemptions.
6. Compare against owner/project inventories and approval tickets.

Do not audit only direct user grants; check **group grants** because a single user can inherit permissions through multiple groups.

## 14. Global Policies for Deleting and Archiving Repositories

Global permissions include a **Policies** tab defining which permission level is allowed to:

- Delete repository.
- Archive/unarchive repository.

Per current documentation, by default users with **Repository Admin or higher** can delete and archive/unarchive repositories. Admins can choose a different permission threshold per organizational policy at:

~~~text
Administration
  → Accounts
  → Global permissions
  → Policies
  → Delete repository policy
  → Archive/unarchive policy
  → Save
~~~

This is an instance-wide policy. If the organization does not want Repository Admins deleting repos on their own, set a higher threshold and communicate the delete/archive request workflow. Before changing it, check integrations/automation relying on the prior behavior.

## 15. Safe Permission Design Principles

### 15.1. Least Privilege

- Grant global Bitbucket User only to people who truly need to log in.
- Do not grant Project Creator to all developers if project creation requires governance.
- Use Project Write instead of Project Admin for developers.
- Use Repository Admin for the owner accountable for a repo, not every maintainer.
- Use branch permissions to protect `main`, `release/*`, and tags.
- Separate code authors, reviewers, and policy administrators when segregation of duties is required.

### 15.2. Prefer Groups

Groups should reflect function:

~~~text
bitbucket-users
project-com-developers
project-com-auditors
repo-payment-maintainers
repo-payment-release
bitbucket-global-admins
bitbucket-system-admins
~~~

Avoid generic group names like `admins` across scopes; explicitly include global/project/repository to reduce confusion.

### 15.3. Managing External Directories

- Use an authoritative source directory.
- Clarify where user/group membership is managed.
- Ensure external directory groups have global Bitbucket access where required.
- Do not edit users/groups inside Bitbucket if the external directory source is read-only.
- Keep at least one internal admin/recovery path per operational guidance to avoid locking yourself out of the instance during directory changes.
- Check license counts when expanding group memberships.

### 15.4. Periodic Access Reviews

Periodically review:

- Global Admin/System Admin and Project Creator.
- Project Admin on sensitive projects.
- Repository Admin direct and group-based grants.
- User/group grants with no active owner.
- Expired contractor/external accounts.
- Branch permission exemptions and access keys.
- Repository delete/archive policies.

## 16. Practical Scenario: Why Granting Global Admin Is Wrong

A developer needs to create the `fraud-rules` repository in project COM. An administrator grants Global Admin so the developer sees the create-repository button.

**Consequence:** The developer gains authority to administer users/groups and change global permissions and application settings across the entire instance, whereas the actual need was only creating one repo in COM.

**Correct assignment:**

1. Ensure the developer has global Bitbucket User to log in.
2. Grant project-level Create repository on COM.
3. The developer creates `fraud-rules`.
4. The developer becomes Repository Admin of the repo they created.
5. The Project Admin reviews branch settings, hooks, access tokens, and review policies.
6. If the developer does not need to create other projects, do not grant Global Project Creator.

This reduces blast radius while still enabling the work.

## 17. Scenario: Project-Level Write Is Too Broad

Project PAY contains:

~~~text
payment-api
payment-reconciliation
payment-secrets-docs
payment-migration
~~~

The `payments-developers` group has Project Write, so it gets Write across all repositories, including the sensitive documentation repo.

If `payment-secrets-docs` should only be readable by the security team, `payments-developers` should not receive Write via the project. You should:

1. Review project boundaries; consider moving sensitive repos to a separate project.
2. If remaining in the same project, adjust group/project grants so Write is not granted too broadly.
3. Design groups by responsibility and data sensitivity.
4. Grant additive repository-level grants to groups needing access.
5. Verify effective permissions with test user accounts.

**Repository-level Read is not a deny override** for a group that already has Project Write. You must address the grant source providing Write.

## 18. Lab 1: Modeling a Project and Repositories

**Objective:** Define project/repository scopes before granting permissions.

### Context

A Commerce team needs to manage:

~~~text
Project COM
  checkout-api
  payment-service
  order-worker
~~~

Groups:

~~~text
com-developers
com-auditors
payment-maintainers
~~~

### Requirements

1. `com-developers` can push and create PRs across all three repositories.
2. `com-auditors` can only read repositories.
3. `payment-maintainers` administers only `payment-service`.
4. Only `com-project-owners` can edit project permissions.
5. Only `bb-sysadmins` can edit infrastructure/server configuration.

### Sample Solution

| Group | Global | Project COM | Specific repo |
| --- | --- | --- | --- |
| bb-users | Bitbucket User | — | — |
| com-developers | Bitbucket User via group | Write | — |
| com-auditors | Bitbucket User via group | Read | — |
| payment-maintainers | Bitbucket User via group | — | payment-service: Admin |
| com-project-owners | Bitbucket User via group | Admin | — |
| bb-sysadmins | System Admin | Full access per global scope | — |

**Discussion question:** If a user belongs to both `com-developers` and `com-auditors`, what effective permission outcome must be checked? Identify all grants and never assume Read downgrades Write.

## 19. Lab 2: Distinguishing Global Project Creator and Project Create Repository

Build a test matrix in a sandbox environment:

| Test user | Global permission | Project COM permission | Expected verification |
| --- | --- | --- | --- |
| User A | Bitbucket User | Read | Can log in; cannot create projects/repos |
| User B | Project Creator | No COM grant | Can create new projects; no default access to COM |
| User C | Bitbucket User | Create repository | Can create repos in COM; becomes repo admin of self-created repo |
| User D | Bitbucket User | Write | Can push/merge per restrictions; cannot create repos |
| User E | Bitbucket User | Admin | Administers project and repositories |

Never use real accounts with production rights to test create/delete operations. Create sandbox projects/repositories only with an owner and cleanup plan.

## 20. Lab 3: Verifying Branch Restrictions

**Objective:** Demonstrate that branch permissions are evaluated after project/repository permissions.

### Test Configuration

~~~text
Repository: checkout-api
Project COM: com-developers = Write

Project branch permissions:
  main:
    Prevent changes without a pull request
    Prevent rewriting history

Repository branch permissions:
  release/*:
    Prevent deletion
~~~

### Test Steps

1. Use a user in `com-developers`.
2. Push a commit to `feature/lab-branch` — expected to succeed.
3. Attempt a direct push to `main` — expected to be blocked if restrictions are configured properly.
4. Create a PR from the feature branch to `main` — verify PR/review/merge permissions.
5. Attempt a force push to `main` in sandbox — expected to be blocked by Prevent rewriting history.
6. Create a release branch and attempt deletion — verify repository/project branch restrictions.

### Results to Record

| Operation | Project/Repo permission | Branch restriction | Outcome |
| --- | --- | --- | --- |
| Push feature branch | Write | No blocking rule | Allowed |
| Direct push to main | Write | Prevent changes without PR | Denied |
| Force push main | Write | Prevent rewriting history | Denied |
| Push via PR merge | Write | PR path allowed; merge checks still evaluated | Per policy |

## 21. Troubleshooting: Common Permission Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| User exists in LDAP but cannot log in | Missing global Bitbucket User | Add user/group to Global permissions |
| User can log in but cannot see project | Missing project grant or project is not public | Check Project permissions |
| User sees project but cannot clone a repo | Repo access/visibility/authentication | Check project/repository permissions and Git credentials |
| User can clone but push is rejected | Read only or branch restriction | Check Write and branch rules |
| User has Write but cannot push main | Branch restriction active | Check branch pattern, exemptions, exact repository |
| Reviewer has Read yet can create PR | May be expected behavior | Read allows creating/contributing to PRs but not pushing/merging |
| User cannot merge PR | Missing Write/Merge or blocked by branch/merge checks | Check permissions and PR state |
| User cannot create project | Missing global Project Creator | Grant proper global permission if required by role |
| User cannot create repository in project | Missing Project Create repository/Admin | Grant project permission, not global Admin |
| Repo Admin cannot edit repository permissions | Project Admin enabled Restrict changes | Request Project Admin to handle it |
| Restriction enabled yet user retains old permissions | Existing repository-level permissions unaffected | Audit and edit existing entries |
| Project Write gives user access to new repo | Project grants are inherited | Check project boundaries before creating repos |
| Global Admin cannot edit infrastructure config | Holds Admin, not System Admin | Grant System Admin only if truly required |
| External group changed but Bitbucket did not update yet | Directory sync/cache/order/connector issue | Check source directory and synchronization |
| User group from LDAP cannot be edited in Bitbucket | External directory is read-only | Modify membership in LDAP/source directory |
| Repository Admin cannot delete repo | Global Policies restrict delete/archive | Check Administration → Global permissions → Policies |
| Unclear where user gets Write from | Multi-layer direct and group grants | Audit global/project/repo groups and memberships |
| Repo Read permission does not reduce project Write | Repo grant is not a deny override | Fix source Project Write/group membership |
| User can create repo but cannot edit project settings | Holds only Project Create repository | Needs Project Admin if the task genuinely requires it |
| Branch pattern does not match | Wrong pattern or different branch name | Check pattern and test in sandbox |
| Project branch permission does not apply to expected repo | Repo not in project or different rule/exemption | Check project membership and scope |

### Diagnostic Order

~~~text
1. Identify the exact Bitbucket Data Center instance and version.
2. Identify user/group and source user directory.
3. Check Global permissions: can the user log in?
4. Check Project permissions: what permissions are inherited?
5. Check Repository permissions: are there additional grants?
6. Check Branch permissions: is the operation blocked by a restriction?
7. Check merge checks, hooks, or repository settings restrictions.
8. Check Git SSH/HTTP authentication and access tokens.
9. Check Global Policies if performing delete/archive actions.
10. Document findings with test users and audit evidence.
~~~

## 22. Comprehensive Permission Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| User without global permission | Cannot log in |
| User with Bitbucket User, no project/repo grants | Can log in, no access to private projects/repos |
| User with Project Read | Browse/clone/pull and contribute to PRs; cannot push/merge |
| User with Project Write | Push/merge PRs unless blocked by another restriction |
| User with Project Create repository | Create repos in project and become repo admin of self-created repos |
| User with Project Admin | Administer project and repos in project |
| User with Repository Read | Read/clone/fork specific repo and contribute to PRs only |
| User with Repository Write | Push/merge PRs in specific repo unless restricted |
| User with Repository Admin | Administer repository settings/permissions per policy |
| User with Global Project Creator | Create new projects on the instance |
| User with Global Admin | Manage users/groups/global permissions/application settings |
| User with System Admin | Additionally edit infrastructure/server config |
| Project Write group applies to new repo | User receives Write on new repo via project |
| Repo Read entry while user has project Write | Do not treat Read as a downgrade; check Write source |
| Project Admin restricts settings | Repo Admin is restricted from editing selected settings |
| Existing repo-level permissions when enabling restriction | Not automatically deleted; must be audited separately |
| Branch Prevent changes without PR | Direct push blocked; PR path permitted |
| Branch Prevent rewriting history | Force push/rebase rewrite blocked |
| Branch Prevent deletion | Branch/tag deletion blocked within scope |
| Global policy blocks repository deletion | Repository Admin may be unable to delete repo |
| External user in LDAP without global permission | Cannot log in |

## 23. Self-Check Questions

1. **What is a project in Bitbucket Data Center?** A logical container grouping repositories and managing shared permissions.
2. **What is a repository?** A Git repository containing commits, branches, tags, PRs, and repository settings.
3. **What do global permissions control?** Login permissions and instance-wide administrative privileges.
4. **What is the minimum global level to log in?** Bitbucket User.
5. **What does Project Creator do?** Creates new projects on the instance.
6. **What does Create repository on a project do?** Creates repos in the project and makes the creator repo admin of self-created repos.
7. **How does Global Admin differ from System Admin?** System Admin adds permission to edit infrastructure/server configuration.
8. **Can Project Read push?** No.
9. **Can Project Write merge PRs?** Yes, unless blocked by other restrictions.
10. **Can Project Create repository edit project permissions?** No.
11. **Does Project Admin administer repositories in the project?** Yes.
12. **Are project permissions inherited down to repositories?** Yes, by default.
13. **Can repository permissions grant additional access for a specific repo?** Yes.
14. **Can Repository Read downgrade Project Write?** It should not be treated as a deny override.
15. **How does Repository Write differ from Admin?** Write cannot administer repository settings/permissions.
16. **When are branch permissions evaluated?** After project/repository permissions as an additional restriction layer.
17. **Can branch permissions be applied at the project level?** Yes, across repositories in the project.
18. **Can branch permissions be applied by pattern?** Yes.
19. **What does Prevent changes without PR do?** Blocks direct pushes; changes must go through PRs.
20. **What does Prevent rewriting history stop?** Force pushes/rebases that rewrite branch history.
21. **What can Project Admins do since Bitbucket 8.8?** Restrict repository admins from editing certain repository settings.
22. **Does enabling Restrict changes delete old repo-level permissions?** No.
23. **Can an LDAP user log in immediately after connecting the directory?** No, global Bitbucket access is required.
24. **If an external directory is read-only, where are group memberships edited?** In the source directory.
25. **What can Global Policies govern?** Who can delete and archive/unarchive repositories.
26. **Are Project Creator and Project Create repository the same?** No, one is instance-wide and one is within a project.
27. **Should Global Admin be granted to every repository maintainer?** No.
28. **When a user's push fails on main but succeeds on a feature branch, what should be checked first?** Branch permissions.
29. **If a user receives permissions through multiple groups, what must be audited?** All group memberships and grants across global/project/repository scopes.
30. **Are Bitbucket projects and Jira projects synonymous?** No, they are distinct objects in two products.

## 24. Permission Design and Audit Checklist

**Structure**

- [ ] Identify exact Bitbucket Data Center instance and version.
- [ ] Projects have clear project keys, owners, and purposes.
- [ ] Repositories are grouped by data boundary/owning team.
- [ ] Do not group purely by team name if repos have differing security requirements.

**Global permissions**

- [ ] Every user/group needing login holds Bitbucket User permission.
- [ ] Project Creator is granted only to those needing to create new projects.
- [ ] Global Admin and System Admin are tightly restricted.
- [ ] Global Admin is not confused with Project/Repository Admin.
- [ ] Global delete/archive policies are reviewed.

**Project/repository permissions**

- [ ] Project Read/Write/Create repository/Admin match actual duties.
- [ ] Project permissions do not grant overly broad Write across sensitive repos.
- [ ] Repository-level exceptions have owners and documented reasons.
- [ ] Repository Read is not relied upon to downgrade project Write.
- [ ] Repository Admin does not automatically become Project Admin.
- [ ] Check Restrict changes to repository settings if centralized project management is needed.
- [ ] Existing repository-level permission entries are audited after enabling restrictions.

**Branches and PRs**

- [ ] Branch restrictions protect `main` and `release/*`.
- [ ] Appropriate rules exist for direct push, deletion, history rewrite, and PR-only changes.
- [ ] Exemptions apply only to approved users/groups/access keys.
- [ ] Merge checks/hook policies are reviewed alongside branch permissions.
- [ ] Negative tests confirm unauthorized pushes/merges are properly blocked.

**Users/groups and directories**

- [ ] Internal/external directory source of truth is defined.
- [ ] External directory users/groups receive separate global access grants.
- [ ] Group memberships are managed at the authoritative source.
- [ ] License counts are monitored when adding users to global Bitbucket User.
- [ ] Offboarding checks both direct user grants and group grants.
- [ ] Backup internal admin exists per directory/lockout recovery guidance.

**Evidence**

- [ ] Export/report of global permissions exists.
- [ ] Project/repository permission inventory exists.
- [ ] Branch permission inventory and exemptions exist.
- [ ] Owners exist for every global admin, project admin, and repo admin.
- [ ] Next review date and change approval tickets are recorded.

## 25. Summary and References

To properly govern **projects, repositories, and global permissions** in Bitbucket Data Center, remember:

1. **Instance** holds global settings and all projects/repositories.
2. **Project** groups repositories and grants shared team permissions.
3. **Repository** holds Git history/branches/PRs and can have additional dedicated permissions.
4. **Global permissions** define who logs in, who creates projects, and who administers the instance.
5. **Project permissions** include Read, Write, Create repository, and Admin.
6. **Repository permissions** include Read, Write, and Admin.
7. **Branch permissions** are additional restrictions evaluated after project/repository permissions.
8. **External directories** manage identities/groups but do not automatically grant global Bitbucket access.
9. **Restrict changes to repository settings** helps Project Admins centralize selected settings, but does not delete existing permission entries.
10. Always verify effective access with test users/groups and audit grants across all layers.

### Official Atlassian References Reviewed

1. [Global permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/global-permissions-776640369.html) — four global levels and delete/archive Policies.
2. [Using project permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/using-project-permissions-776639801.html) — project permission inheritance, four project levels, and repository settings restrictions.
3. [Using repository permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/using-repository-permissions-776639771.html) — three repository levels, additive permissions beyond project, and PR task permissions.
4. [Using branch permissions — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/using-branch-permissions-776639807.html) — branch restrictions, patterns, exemptions, and blocked operations.
5. [Creating projects — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/creating-projects-776639848.html) — Project Creator, project keys, and Restrict changes to repository settings.
6. [Creating repositories — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/creating-repositories-776639815.html) — project permissions applied on repository creation.
7. [Users and groups — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/users-and-groups-1822591309.html) — internal directory, groups, global access, licensing, and exporting user permissions.
8. [External user directories — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/external-user-directories-1822591459.html) — LDAP/Jira/Crowd, authentication, authorization, user management, and group membership.
9. [4 Levels of Bitbucket Server Permissions — Atlassian Support](https://support.atlassian.com/bitbucket-data-center/kb/4-levels-of-bitbucket-server-permissions/) — explains the four permission scopes; KB article updated June 3, 2026.
10. [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html) — release date December 8, 2026 and version documentation.

*Version note:* This article is based on Atlassian documentation reviewed as of **December 2026**, using current Bitbucket Data Center 11.0 permission docs and selected 10.4 user/directory pages. Menu labels, features, and capabilities may differ in older versions or customized instances. Bitbucket Server has reached end of support; this lesson focuses on **Bitbucket Data Center**. Do not apply Bitbucket Cloud workspace roles or permissions to Data Center. When changing global permissions, project restrictions, repository permissions, or branch rules in production, ensure an owner, approval, testing with appropriate accounts, and retention of audit evidence.