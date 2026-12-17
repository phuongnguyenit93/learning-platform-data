# Creating a Workspace and Choosing a Team Management Structure

When a team starts putting source code on Bitbucket, the first decision is not just naming a repository. The team must determine **which workspace owns the repositories, which project groups related repositories, and who is allowed to manage each scope**. A sound structure helps members find the right code, enables administrators to apply consistent permissions, and lets the team scale without frequently moving resources.

This lesson focuses on **Bitbucket Cloud**, where the workspace is the top-level resource organization tier in Bitbucket. Bitbucket Data Center uses a different model: administrators work with projects and repositories within an instance; Cloud workspace creation steps do not apply.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the role of workspace, project, repository, and branch in the Bitbucket Cloud structure.
2. Determine when to create a separate workspace and when to use a project within an existing workspace.
3. Create a new workspace through Atlassian Administration under the current governance model, or recognize when an organization admin must grant access.
4. Design naming conventions, repository groupings, and role-based permissions for the team.
5. Verify structure, access permissions, and scalability before putting repositories into production use.

## 2. Understanding the Structure Before Creating

In Bitbucket Cloud, a workspace houses the projects and repositories that a team owns, collaborates on, and manages. A project groups repositories by product, business domain, or workflow. A repository holds the Git history, files, and branches of a single codebase.

```mermaid
flowchart TD
    O["Atlassian Administration<br/>Organization, identity, app access"]
    W["Bitbucket Cloud workspace<br/>Ownership and governance scope"]
    P1["Project: PAYMENTS"]
    P2["Project: IDENTITY"]
    R1["Repository: checkout-api"]
    R2["Repository: billing-worker"]
    R3["Repository: identity-service"]
    B1["Branch: main / feature/*"]
    O --> W
    W --> P1
    W --> P2
    P1 --> R1
    P1 --> R2
    P2 --> R3
    R1 --> B1
```

These levels answer different questions:

| Level | Role | Example |
| --- | --- | --- |
| **Atlassian organization** | Manages the organization, users, groups, and app access according to organizational policy. | `Sao Mai Engineering` |
| **Workspace** | Bitbucket Cloud scope containing projects/repositories, workspace settings, and corresponding administrative permissions. | `saomai-eng` |
| **Project** | Groups related repositories and applies permissions across multiple repositories. | `PAYMENTS` |
| **Repository** | Holds one codebase and that codebase's Git history. | `checkout-api` |
| **Branch** | Line of development inside a repository for making changes. | `main`, `feat/validate-cart` |

**An Atlassian organization and a Bitbucket workspace are not the same object.** The organization is the Atlassian identity and app governance scope; the workspace is Bitbucket Cloud's resource scope. An organization can manage Bitbucket app access for employees, while projects and repositories inside the workspace still have their own content permission configurations.

A repository URL on Bitbucket Cloud has the form:

```text
https://bitbucket.org/<workspace-id>/<repository-slug>
```

Example: `https://bitbucket.org/saomai-eng/checkout-api`. `workspace-id` is the slug identifier appearing in the URL; `repository-slug` identifies the repository. These two values affect the address members use to access or clone code.

## 3. Deciding Workspace Boundaries

Do not create a new workspace simply because a team has its own name or is starting a new project. A workspace is a relatively broad governance and ownership boundary. Consider these criteria:

| Criterion | Consider a separate workspace when... | Usually only a project is needed when... |
| --- | --- | --- |
| **Identity and organization** | An operating unit requires a separate user or app governance scope, such as a subsidiary with independent administrative processes. | Teams belong to the same organization, sharing an identity system and member policies. |
| **Security and access** | There is a data or partner boundary requiring clear isolation at the workspace level. | Teams can share a workspace while only viewing projects/repositories they are granted access to. |
| **Governance and responsibility** | There are separate admin groups, owners, and operational processes. | A shared admin group can manage multiple products via project permissions. |
| **Work organization** | Resources must belong to a different owning entity or be governed under independent policies. | You only need to separate products, business domains, development teams, or environments via projects/repositories. |
| **Scaling** | Governance independence and resource lifecycles must stay separate as engineering units diverge. | Repository count grows, while rules and admin groups remain similar. |

A good rule of thumb is to **use as few workspaces as possible while still meeting ownership, governance, and security boundaries**. For example, a company whose Payments, Identity, and Platform teams share an identity policy can create one workspace `saomai-eng`, then create three corresponding projects. There is no need to create three workspaces just because there are three teams.

Conversely, if a partner unit needs to own repositories, manage members, and enforce separate policies, a separate workspace may be more appropriate. Splitting workspaces does not guarantee security on its own: you must still configure member permissions, project/repository permissions, public content policies, and credentials.

### 3.1. When Is a Structure Too Granular or Too Broad?

- **One workspace per repository:** creates excessive administration points, forces members to switch workspaces frequently, and makes shared conventions difficult to enforce. Only consider when the repository truly belongs to a separate ownership/governance boundary.
- **One workspace for all external parties:** can blur boundaries between internal code, partner code, and restricted data. Review access requirements before combining them.
- **One project for all repositories:** works for small teams with identical permissions and goals; becomes hard to manage when products, owners, and access needs diverge.
- **One project per branch or per environment:** wrong organizational level. Branches are change streams within a repository; deployment environments should be managed with CI/CD configurations and appropriate deployment environments.
- **Splitting projects by team name when permissions aren't team-based:** makes the structure confusing. Projects should reflect product/business boundaries or groups of repositories with genuinely shared policies.

## 4. Creating a Bitbucket Cloud Workspace

### 4.1. Pre-Creation Checks

Before requesting a workspace, confirm:

1. Does the company already have an Atlassian organization, and who is the organization admin or user access admin?
2. Does a suitable workspace already exist that the team can join? If a company workspace exists, consider creating a new project inside it.
3. Do the proposed display name and workspace ID follow organizational naming conventions?
4. Who will be responsible for administering the workspace, members, groups, and content?
5. What specific policies does the workspace need regarding public content, access permissions, forks, and tokens?

Do not create a test workspace with a personal account and put company code into it without agreeing on ownership and governance processes. Application and data management should belong to the organization responsible for operating the source code.

### 4.2. Current Flow for Creating a New Workspace

For a new Bitbucket Cloud workspace belonging to an Atlassian organization, provisioning is performed in **Atlassian Administration**:

1. Open `https://admin.atlassian.com` and sign in with an account that has appropriate administrative permissions.
2. Select **Atlassian apps** in the navigation bar.
3. Select **Add app**, then select **Bitbucket**.
4. Enter the workspace name. Atlassian generates a workspace ID based on this name.
5. Review the information and select **Agree and add** to create the workspace.
6. Access Bitbucket Cloud and verify that the workspace appears in the account's workspace list.

If the organization restricts workspace creation or app access grants, the requester may need to submit a request for organization admin approval. Once granted access, the user receives an invitation notification and must accept it to access the workspace.

**Note on product changes:** Bitbucket Cloud is transitioning new workspace administration into Atlassian Administration. Current Atlassian documentation clearly states that new workspaces are no longer created directly from the Bitbucket Cloud UI. Legacy workspaces administered directly in Bitbucket may still exist under the old model; Atlassian currently does not support converting such a legacy workspace into an organization-managed workspace in Atlassian Administration. Therefore, identify the governance model of the workspace you are using before following UI instructions.

### 4.3. Choosing a Name and Workspace ID

Choose a display name that is clear to members, such as `Sao Mai Engineering`. The workspace ID should be short, stable, free of personal names, and URL-friendly, such as `saomai-eng`.

Distinguish the two fields:

| Field | Purpose | Impact of changing |
| --- | --- | --- |
| **Workspace name** | Display name in the UI for members to recognize the workspace. | Can be changed without changing repository URLs. |
| **Workspace ID** | Slug identifier appearing in URLs for repositories, snippets, and static websites in the workspace. | Changing the ID changes those URLs; members and integrations may have to update addresses. |

Therefore, finalize the workspace ID around a stable organization or unit name, not a short-term project. Before changing an ID, inventory documentation links, remote URLs in local clones, webhooks, pipelines, scripts, and external integrations.

### 4.4. Post-Creation Workspace Verification

After creation, administrators should verify:

- The workspace has the right owner/organization and the agreed ID.
- The admin group has an accountable owner and a backup when the primary admin is absent.
- Members can access the workspace according to their role; unprivileged users cannot infer access merely from the URL.
- Public content and fork policies match organizational requirements.
- Processes for inviting members, revoking permissions, and handling departing accounts are clear.

## 5. Designing Projects and Repositories

### 5.1. Using Projects to Group Related Repositories

In Bitbucket Cloud, a project is the repository-grouping tier inside a workspace. Projects are suited for grouping repositories that share a product, business domain, owner, or access policy. Project permissions can apply to all repositories in the project, sparing administrators from granting permissions repository by repository.

Example structure for a company building an e-commerce platform:

```text
Workspace: saomai-eng
│
├── Project: PAYMENTS
│   ├── checkout-api
│   ├── billing-worker
│   └── payment-webhooks
│
├── Project: IDENTITY
│   ├── identity-service
│   └── account-portal
│
└── Project: PLATFORM
    ├── deployment-config
    └── observability-tools
```

This example helps learners locate repositories by functional domain. If a repository requires a lifecycle, owner, or access permissions markedly different from the rest, consider moving it to an appropriate project rather than maintaining complex permission exceptions.

### 5.2. Naming Projects and Choosing Project Keys

When creating a project, select **Create → Project**, enter the name, project key, and a short description, then create the project. Only workspace administrators can create projects under current Bitbucket Cloud documentation.

- **Project name:** human-readable name, e.g., `Payments`.
- **Project key:** short code, unique within the workspace and used in project URLs, e.g., `PAY`.
- **Description:** states purpose, codebase scope, and responsible team.
- **Visibility:** select private or public project according to policy.

Suggested conventions:

| Element | Convention | Example |
| --- | --- | --- |
| Workspace name | Organization or unit name | `Sao Mai Engineering` |
| Workspace ID | Lowercase, short, stable | `saomai-eng` |
| Project name | Product/business domain name | `Payments` |
| Project key | Uppercase, short, memorable | `PAY` |
| Repository | Service or feature name, hyphen-separated | `checkout-api` |
| Branch | Change type and short description | `feat/validate-cart` |

Avoid putting version numbers, employee names, or sprint names into workspace IDs/project keys if they can change rapidly. Project descriptions should list the owner, goal, and internal contact channel per organizational convention.

### 5.3. Choosing Repository Boundaries

A project does not replace a repository. Create repositories around codebases with clear lifecycles and development responsibilities:

- A service that can be built, tested, and released independently usually fits its own repository.
- An application with tightly coupled components that change and release together may fit a monorepo.
- A shared library can be a separate repository if it requires independent versioning, permissions, or releases.
- Do not create a separate repository merely to hold a branch, a pull request, or a deployment environment.

When creating a repository in Bitbucket Cloud, select the owning workspace, project, repository name, privacy setting, and version control system. For this module, choose Git unless the team has other requirements. Keep repositories **Private** unless there is an explicit reason and approval to make code public.

An existing repository in the workspace can be assigned to a project via repository settings or the project's add existing repositories feature. According to Bitbucket Cloud documentation, you cannot move a public repository into a private project; check public status before reorganizing.

## 6. Designing Tiered Access Permissions

A workspace may have many members, but **being a workspace member does not mean having permission to read or write every repository**. You must distinguish app/workspace access from content access.

### 6.1. Model for Workspaces in an Atlassian Organization

For new workspaces provisioned in Atlassian Administration:

- **Organization admin or user access admin** manages users and grants Bitbucket app access within the organization.
- **Workspace admin** is designated in Atlassian Administration to administer the workspace.
- Permissions for Bitbucket content such as projects and repositories continue to be configured in Bitbucket Cloud.

Therefore, when an employee can sign in to Atlassian but does not see a repository, check both Bitbucket/workspace access in Atlassian Administration and content permissions at the project/repository level in Bitbucket.

### 6.2. Project Permissions in Bitbucket Cloud

Bitbucket Cloud provides four hierarchical project permission levels:

| Permission | Primary capabilities | When to use |
| --- | --- | --- |
| **Read** | View repository contents in the project. | People who need to read code, inspect, or reference it. |
| **Write** | Read and modify contents of repositories in the project. | Developers contributing code. |
| **Create** | Create repositories in the project and have Write access on repositories in the project. | People designated to create repositories under an approved process. |
| **Admin** | Administer the project and repositories in the project, including settings and permissions. | Technical owners or delegated administrators. |

Permission levels are cumulative: Admin includes Create, Write, and Read; Create includes Write and Read. Because Create grants the ability to create repositories and write to repositories in the project, do not grant this level to all members merely because they need to contribute code.

Project permissions apply to repositories in the project. If a repository has its own permission exceptions, administrators must also check repository settings. Removing a user from a project does not automatically remove them from the workspace or revoke direct permissions granted elsewhere.

### 6.3. Member Groups and Legacy Workspaces

Groups help assign permissions by role rather than adding individuals one by one. Groups can be organized by responsibility such as:

| Example group | Responsibility | Suggested permission |
| --- | --- | --- |
| `workspace-admins` | Administer workspace and shared policies | Workspace admin, limited membership |
| `payments-maintainers` | Accountable for the Payments project | Project Admin or role-appropriate permission |
| `payments-developers` | Develop Payments services | Project Write |
| `payments-readers` | Read code and support reviews | Project Read |
| `security-auditors` | Audit within assigned scope | Read on projects requiring audit |

In legacy workspaces administered directly in Bitbucket, user groups may contain both **default repository access** and **workspace member permissions**. A group's default permissions can apply to newly created repositories; existing repositories must be reviewed and updated individually. Do not assume changing default permissions automatically updates every existing repository.

For workspaces managed in Atlassian Administration, follow the organization's user/group management model; do not copy legacy workspace invitation steps verbatim. In both models, use clearly named groups, limit the number of workspace admins, and review membership periodically.

## 7. Practical Example: Designing a Workspace for Sao Mai Company

Suppose Sao Mai has three teams: Payments, Identity, and Platform. The teams share an employee account system, the same administration unit, and the same source-code protection policies. Payments has three repositories, Identity has two repositories, and Platform has two repositories.

**Step 1 — Choose boundaries.** One workspace `saomai-eng` is appropriate because all three teams belong to one organization and can share governance processes. Do not create a separate workspace for each team merely to group work.

**Step 2 — Create the workspace via the organization.** The organization admin adds Bitbucket in Atlassian Administration, sets the name `Sao Mai Engineering`, and confirms workspace ID `saomai-eng`. A workspace admin is designated to manage workspace settings.

**Step 3 — Create projects.** Create `Payments` with key `PAY`, `Identity` with key `ID`, and `Platform` with key `PLAT`. Each project description clearly states its goal and responsible team.

**Step 4 — Create repositories.** Place `checkout-api`, `billing-worker`, and `payment-webhooks` in PAY; `identity-service` and `account-portal` in ID; `deployment-config` and `observability-tools` in PLAT. Keep repositories private per internal policy.

**Step 5 — Grant permissions.** Grant Project Write to the respective development groups, Project Read to the audit team when needed, and Project Admin to a few delegated maintainers. Only workspace admins may manage workspace settings; the number of people with this permission should be limited.

**Step 6 — Verify effective access.** Use test accounts or ask representative role members to confirm: a Payments developer can access Payments repositories, does not automatically access Identity unless granted; a Read-only user cannot push code; an unauthorized user cannot see private content.

Resulting diagram:

```mermaid
flowchart TD
    W["Workspace: saomai-eng"]
    P["PAY · Payments"]
    I["ID · Identity"]
    L["PLAT · Platform"]
    W --> P
    W --> I
    W --> L
    P --> A["checkout-api"]
    P --> B["billing-worker"]
    P --> C["payment-webhooks"]
    I --> D["identity-service"]
    I --> E["account-portal"]
    L --> F["deployment-config"]
    L --> G["observability-tools"]
```

## 8. Pre-Production Checklist

Use this checklist after setting up the structure:

- [ ] The workspace belongs to the right Atlassian organization and has a clear owner.
- [ ] The workspace ID is short, follows conventions, and was verified before sharing URLs.
- [ ] A new workspace is only created when there is a need for an independent ownership, security, or governance boundary.
- [ ] Projects reflect products/business domains or groups of repositories with shared policies.
- [ ] Every repository has a clear purpose, owner, and codebase scope.
- [ ] Project visibility and repository privacy are verified separately; do not assume a repository is private solely from the project name.
- [ ] Project permissions are granted via groups and follow the principle of least privilege.
- [ ] Repository-specific permissions are reviewed to detect exceptions outside project permissions.
- [ ] New members, departing members, and partner accounts have clear grant/revoke procedures.
- [ ] There is a backup person responsible for administering the workspace and projects.

### 8.1. Understanding Public/Private Status Properly

Projects and repositories can have different visibility settings. In Bitbucket Cloud, a private project only contains private repositories; a public project can display project details to everyone while repositories inside can still be private. Therefore, verify **both project visibility and each repository's privacy** before sharing links externally.

If a workspace requires prohibiting public content, a workspace admin can enforce a policy blocking public content in the workspace and address existing public projects/repositories before enabling the policy. Do not rely on having a company-named workspace or an obscure repository name to assume source code is protected.

### 8.2. Common Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Creating a new workspace for every team without a separate governance boundary. | Fragments members, configurations, and resources. | Prefer projects within a shared workspace. |
| Using one project for repositories with completely different owners and permissions. | Requires maintaining many permission exceptions; hard to audit. | Split projects along permission or ownership boundaries. |
| Granting Project Admin/Create to all developers. | Unnecessarily expands ability to create repositories or alter settings. | Use Write for developers; designate maintainers/admins intentionally. |
| Assuming workspace members can read every repository by default. | Misdiagnoses access errors and over-provisions permissions. | Verify app, project, and repository permissions at each level. |
| Changing workspace ID after broad integration. | Repository URLs and related links break. | Finalize ID early; plan URL updates when a change is unavoidable. |
| Moving a public repository into a private project. | Bitbucket Cloud disallows this move. | Check visibility before organizing repositories into projects. |

## 9. Bitbucket Cloud vs. Bitbucket Data Center

Workspace is a resource-organization concept of **Bitbucket Cloud**. In **Bitbucket Data Center**, the typical management structure is instance → project → repository; administrators manage users/groups and project permissions according to their self-hosted system configuration. Therefore:

- Instructions for creating a workspace via `admin.atlassian.com` apply only to Bitbucket Cloud.
- Do not look for a workspace in Data Center as a required tier; identify projects and repositories within the instance.
- Data Center projects also group repositories and support group-based permissions at the project level.
- Authentication workflows, permission provisioning, and admin UI depend on the organization's Data Center configuration.

Before following instructions, verify the service URL and product the team uses. Do not use Cloud screenshots or menu names to infer equivalent actions in Data Center.

## 10. Self-Check

**Q1.** A company has four development teams sharing one identity system and one admin team. Each team owns one product. Should they start with four workspaces or one workspace with four projects?  
**Answer:** One workspace with four projects is usually better. Only split workspaces when there is an independent ownership, security, or governance boundary.

**Q2.** Workspace ID is `saomai-eng`. If the workspace display name is changed, do repository URLs change? What if the workspace ID is changed?  
**Answer:** Changing the display name does not change repository URLs. Changing the workspace ID changes URLs for repositories, snippets, and static websites in the workspace.

**Q3.** A developer needs to push code to a repository in the Payments project. Which project permission level usually meets code contribution needs without granting administrative rights?  
**Answer:** Project Write. Create and Admin carry broader permissions; do not grant them if the user does not need to create repositories or administer the project.

**Q4.** Someone was granted Bitbucket app access in Atlassian Administration but cannot read a private repository. What should be checked?  
**Answer:** Check whether that user was granted access to the right workspace, then check project permissions and repository permissions in Bitbucket Cloud. App access does not automatically grant read access to every repository.

**Q5.** A team wants to group three existing repositories into a private project. One repository is currently public. Can all three be moved directly into the private project?  
**Answer:** No, a public repository cannot be moved into a private project in Bitbucket Cloud. Address the repository's visibility per policy before reorganizing.

**Q6.** A team uses self-managed Bitbucket Data Center. Should they go to `admin.atlassian.com` to create a workspace according to this lesson?  
**Answer:** No. Data Center uses the instance → project → repository model; the workspace creation workflow in Atlassian Administration is for Bitbucket Cloud.

## 11. Key Takeaways

Choose **workspaces based on ownership, governance, and security boundaries**; choose **projects based on groups of repositories sharing a purpose or policy**; choose **repositories based on codebases and development lifecycles**. Grant role-based permissions at the right level and verify effective access before putting source code into active use. For new Bitbucket Cloud workspaces, workspaces are created and app access is managed through Atlassian Administration, while project/repository content permissions are still configured in Bitbucket.

### References

- [Atlassian — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/): workflow for creating a new Cloud workspace in Atlassian Administration.
- [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): role of workspaces, the new governance model, and impact of changing workspace ID.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): creating a project, project key, and visibility.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): Read, Write, Create, and Admin permission levels.
- [Atlassian — Grant access to a workspace](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/): granting workspace access, user groups, and repository permissions.
- [Atlassian — Add repositories to a project](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/): adding existing repositories to a project and visibility restrictions.
- [Atlassian — Creating projects in Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver101/creating-projects-1721010589.html): project model in Bitbucket Data Center.
