# Assigning Repositories to Projects and Organizing the Repository Catalog

In Bitbucket, a **workspace** is the collaborative space containing members and collaboration resources; a **project** groups related Git repositories within a workspace; and a **repository** is where source code, commit history, branches, and tags are stored. Placing repositories into the right project helps teams find repositories by product or business domain, understand the purpose of each repository, and identify the accountable team.

This lesson belongs to the **`COLLABORATION_BITBUCKET`** module and focuses on organizing code repositories in Bitbucket. Examples and UI paths are primarily based on Bitbucket Cloud; menu names and permission capabilities may vary by version, service plan, or Bitbucket Data Center.

## 1. Understanding Workspace, Project, and Repository

These three concepts have different scopes:

| Component | Role | Example |
| --- | --- | --- |
| **Workspace** | High-level collaboration boundary managing members and containing projects/repositories of an organization or team. | `acme-engineering` |
| **Project** | Group of related repositories, typically organized by product, business domain, or technical program. | `Payments Platform` |
| **Repository** | Specific Git repository containing code, change history, branches, tags, and collaboration settings. | `payments-api` |

Example structure:

```mermaid
flowchart TD
    W["Workspace: acme-engineering"]
    W --> P1["Project: Payments Platform"]
    W --> P2["Project: Identity Platform"]
    W --> P3["Project: Developer Platform"]
    P1 --> R1["payments-api"]
    P1 --> R2["payments-web"]
    P1 --> R3["payments-infra"]
    P2 --> R4["identity-service"]
    P2 --> R5["identity-web"]
    P3 --> R6["build-tooling"]
    P3 --> R7["platform-templates"]
```

A project is a repository organization layer. It does not replace Git, does not have its own commit history, and is not a parent repository that can be cloned. Developers still clone, fetch, push, and create pull requests on individual repositories.

Points to remember:

- A project belongs to one workspace. When consolidating repositories scattered across multiple workspaces, first determine workspace boundaries and an appropriate repository transfer plan; selecting a project does not automatically move a repository to another workspace.
- Assigning a repository to a project is an organizational action in Bitbucket. It does not merge the Git histories of multiple repositories into one repository.
- A Bitbucket project differs from a Jira project. The two products can be linked via integrations, but creating or renaming a project in one product does not automatically create or rename a project in the other.
- Workspace, project, and repository access permissions can be configured at different scopes depending on plan and version. Always verify effective permissions on the repository and protected branches.

## 2. Choosing How to Split Projects Before Moving Repositories

A good repository catalog quickly answers four questions: **which product does this repo serve, what component does it contain, who owns it, and what is its lifecycle status?** If projects are split arbitrarily, users will have to search across many small groups or won't know where to create new repositories.

### 2.1. Common Grouping Approaches

| Grouping approach | When appropriate | Advantages | Risks to control |
| --- | --- | --- | --- |
| **By product/business domain** | A product has multiple services, UIs, and infrastructure serving one goal. | Shows all repositories forming a product; easy to determine change scope. | Large products may require clear naming conventions and owners to avoid overly broad projects. |
| **By technical platform** | Multiple teams share build tools, core libraries, CI templates, or developer infrastructure. | Centralizes shared components and maintainers. | Do not put every repository with the same programming language into one project if they have no real management relationship. |
| **By time-bound program/initiative** | Multiple repositories serve an initiative with clear start and end milestones. | Easy to track scope and handover. | Needs a plan to transition repos into long-term operational projects when the program ends. |
| **By owning unit/team** | Governance and operational responsibilities are primarily team-structured. | Easy to find the responsible party. | Org structure changes can cause the catalog to stop reflecting product architecture. |

For most product engineering teams, start with **product or business domain**, then use owners and metadata to represent the responsible team. Only choose a team-based split when those responsibility boundaries are stable and genuinely aid permission management. Avoid creating one project per repository; that eliminates the benefit of grouping.

### 2.2. Setting Boundaries and Naming Conventions

Before creating projects, agree on:

1. **Scope:** which repositories belong in the project and which types of repositories are out of scope.
2. **Owner:** team responsible for content, technical contact, and administrative rights.
3. **Project name:** short, meaningful to people outside the team; avoid temporary names like `misc`, `new-project`, or personal names.
4. **Project key:** if the workspace uses keys, choose a short, unique, recognizable string, e.g., `PAY`, `IDN`, `PLAT`. Check rules and uniqueness in the workspace before using.
5. **Repository convention:** use consistent, component-descriptive names, e.g., `payments-api`, `payments-web`, `payments-infra`.
6. **Lifecycle:** define how to handle experimental, deprecated, superseded, or archived repositories.

Do not encode too much information into names. A name like `team-a-prod-java-payments-api-v2` quickly becomes outdated when teams, environments, or technologies change. Let repository names describe primary function; changing attributes belong in descriptions or a technical catalog.

## 3. Designing an Easy-to-Find, Easy-to-Manage Catalog

### 3.1. Example Structure

Suppose workspace `acme-engineering` develops a payments platform. It can be organized as follows:

| Project | Repository | Purpose | Illustrative owner |
| --- | --- | --- | --- |
| `PAY` — Payments Platform | `payments-api` | API and rules for payment processing/refunds. | Payments Backend |
| `PAY` — Payments Platform | `payments-web` | Operator and customer UI. | Payments Experience |
| `PAY` — Payments Platform | `payments-infra` | Product infrastructure code and deployment configuration. | Payments Platform |
| `PAY` — Payments Platform | `payments-contracts` | Shared API/schema definitions. | Payments Architecture |
| `IDN` — Identity Platform | `identity-service` | Authentication and identity management. | Identity Team |
| `PLAT` — Developer Platform | `build-tooling` | Shared build tooling and automation. | Developer Productivity |

This is an illustrative example, not a mandatory structure. A repository should only reside in the project that accurately reflects its management relationship. If a library is shared across multiple products, decide its official owning home and link documentation from consuming products; avoid duplicating a repository just to make it appear in multiple catalogs.

### 3.2. Information Fields to Standardize

Projects and repositories may have different description fields depending on the Bitbucket UI. If the UI lacks dedicated fields, the team can maintain a technical catalog in a designated documentation system as the source of truth.

| Attribute | Example | Purpose |
| --- | --- | --- |
| Project name / key | Payments Platform / `PAY` | Identify repository group. |
| Repository name | `payments-api` | Identify Git repo and component. |
| Short description | API for payment processing and refunds. | Helps newcomers understand the repository before cloning. |
| Owner | Payments Backend | Know who receives questions and incidents. |
| Support channel/docs | Links to operational docs and team support channel. | Locate guides, runbooks, and contacts. |
| Data classification | Internal, restricted, or public per organizational policy. | Supports access control and data handling decisions. |
| Default branch | `main` | Standardizes starting point for cloning and opening PRs. |
| Lifecycle status | Active, maintenance, archived | Prevents accidental use of decommissioned repos. |
| CI/CD and integrations | Related pipelines, runners, webhooks | Identifies automated workflows depending on the repository. |

Example of a short description block for a repository:

```text
Repository: payments-api
Project: Payments Platform (PAY)
Purpose: API for payment processing, refunds, and reconciliation.
Owner: Payments Backend
Default branch: main
Lifecycle: Active
Documentation: Payments architecture docs and runbooks
Change process: pull requests and main branch merge checks
```

Do not put secrets, tokens, URLs containing credentials, or customer data into descriptions. A repository catalog must enable resource discovery without becoming a store for secrets.

### 3.3. Repository Naming Rules

A simple convention can follow the pattern:

```text
<domain>-<component>

payments-api
payments-web
payments-infra
identity-service
identity-contracts
```

Rules should be consistent regarding lowercase, hyphens, abbreviations, and component naming. Before creating a repository, search the workspace for similar names to avoid `payment-api`, `payments-api`, and `payments-backend` coexisting without reason. If a repository is a shared library or template, reflect that in its name and description.

## 4. Creating Projects and Placing Repositories into Projects

UI labels may vary by Bitbucket Cloud version. The operator must have permissions to create/manage projects or modify the corresponding repository details.

### 4.1. Creating a New Project

1. Open the right **workspace** containing the repositories to be organized.
2. Go to the **Projects** area of the workspace and select the create project action (*Create project* or equivalent).
3. Enter a meaningful name, e.g., `Payments Platform`; enter a project key if the UI requires or provides the field.
4. Add a description stating the product scope, expected repositories, and owning team if a suitable field exists.
5. Confirm project creation, then verify the displayed name and key in the workspace.

Do not create a project just because a new repository appears. First determine whether the repository belongs to an existing domain; if an appropriate project already exists, use it so the catalog does not become fragmented.

### 4.2. Assigning an Existing Repository to a Project

For a repository already in the same workspace, the common Bitbucket Cloud workflow is:

1. Open the repository to organize and confirm the right workspace, repo name, and owner.
2. Open **Repository settings**.
3. Locate the **Repository details** section.
4. In the **Project** field, select the approved target project.
5. Save changes if prompted by the UI.
6. Return to the project page or the project's repository list and confirm the repository appears in the right place.

If your UI does not show the Project field in that location, look for edit repository details in settings or consult the guide for your deployed version. Do not delete and recreate a repository just to change its project: that can lose or break history links, PRs, issues, and settings. If the repository is in another workspace, that is a separate workspace/ownership transfer task; selecting a project in the current workspace does not perform a workspace transfer.

### 4.3. Creating a New Repository in a Project

When creating a new repository, start from the right workspace, select the create repository action, and fill in name, description, privacy, and target project if the UI offers that selection. Before finishing, check:

- Repository name follows conventions and does not collide with an existing repo.
- Target project reflects the right product or owning domain.
- Visibility and access permissions match source code classification.
- Default branch and README/description help members understand the repo's purpose.
- Initial settings such as branch restrictions, PR workflow, Pipelines, and notifications are applied per team standards.

If the repository creation flow does not allow choosing a project during creation, you can finish creating the repo and then assign the project via repository settings using the workflow above.

## 5. Verification After Reorganizing

Placing a repository into the right project only completes the classification step. Before notifying the team, verify areas that could affect day-to-day work.

| Check item | How to verify | Expected result |
| --- | --- | --- |
| **Workspace and project** | Open the project page and inspect the repository list. | Right workspace, project, and repository. |
| **Access permissions** | Use representative accounts/groups or the permissions page to check read/write capability. | People who need to work have access; unrelated people are not over-privileged. |
| **Clone URL** | Check the clone URL on the repository page and cross-check existing docs/CI. | Members and automated systems still point to the right repository. |
| **Pull requests and branches** | Open existing PRs; inspect source/destination branches, branch restrictions, and merge checks. | Review and branch protection workflows remain appropriate. |
| **Pipelines/runners** | Check the latest build status and runners used. | Pipelines run within the expected permission scope. |
| **Webhooks/integrations** | Verify event-receiving endpoints and delivery history if available. | Related tools still receive necessary events. |
| **Docs and links** | Search onboarding docs, runbooks, CI badges, or external links pointing to the repo. | Links remain valid and descriptions point to the new project/repository. |
| **Owner and lifecycle** | Confirm responsible team and active/maintenance/archived status. | Clear owner and lifecycle status. |

Changing projects within the same workspace is normally a repository classification change, not a Git operation moving history to another repository. Even so, verify actual clone URLs and integrations after the change, especially if workspace, slug, permissions, or repository settings were changed simultaneously. Do not assume all external links update automatically.

## 6. Access Permissions and Management Boundaries

An easy-to-find catalog must be paired with proper permissions. A clearly named project does not mean every workspace member needs read or write access to every repository inside it.

Principles to apply:

- **Least privilege:** grant only the permissions needed for the job; separate code readers, contributors, administrators, and policy changers where appropriate.
- **Groups instead of ad-hoc accounts:** prefer centrally managed groups to grant and revoke access when members change roles.
- **Check inheritance and effective permissions:** if the plan/version supports workspace- or project-level permissions, verify how those combine with repository permissions. Do not assume a project always automatically grants the same permission level to every repo.
- **Protect critical repositories:** configure branch restrictions, pull request requirements, reviewers, and merge checks based on risk level.
- **Separate admin privileges:** someone managing workspace/project administration does not necessarily need code write access to every repository; developers do not by default need permission to modify access permissions.
- **Periodic reviews:** review members, groups, tokens, SSH keys, access permissions, and public/private repositories on the organization's schedule.

If a repository holds sensitive code or configurations, evaluate repository-level permissions and related integrations separately. Placing it into a project with many participants is no reason to broaden access unintentionally.

## 7. Managing Changes and Catalog Lifecycle

The repository catalog must be maintained as products, teams, and architectures evolve.

### 7.1. When Creating a New Repository

Before creating, search the workspace by name, functional keyword, and project. If a repository with the same purpose already exists, discuss with its owner whether to extend the existing repo or create a separate one. When creating a new one, fill in description and owner, choose the project, and apply standard permissions and PR/CI/CD workflows.

### 7.2. When a Repository Changes Owners

If a repository transfers from one team to another while remaining part of the same product, updating owner and permissions may suffice. If the product scope also changes, consider moving the repository to a project reflecting the new ownership. Before making changes, agree on who maintains pipelines, webhooks, secrets, branch restrictions, releases, and runbooks.

### 7.3. When a Product Ends or a Repository Is Retired

Mark the maintenance or archived status in the catalog and appropriate description. Announce the replacement repository if any, record the archive owner, retention policy, and how to request access. Only archive or delete per organizational process; do not delete a repository merely to tidy up a list. Deletion is an action with long-term impacts on history, links, and recoverability.

### 7.4. When a Repository Must Move to Another Workspace

This is an ownership and access scope change, different from assigning a repository to another project in the same workspace. Plan for member permissions, slug/URL, clone URL, open PRs, webhooks, Pipelines, environment variables, runners, SSH keys, tokens, integrations, and documentation. Follow the repository transfer procedure supported by your Bitbucket version, then re-verify each dependency. Do not assume projects, permissions, or settings carry over intact automatically.

## 8. Practice Scenario: Standardizing the Payments Project

A team has workspace `acme-engineering` with three repositories: `payments-api`, `payments-web`, and `payments-infra`. Previously, the repos were not consistently assigned to a project, so newcomers did not know which components belonged to the Payments product.

**Step 1 — Inventory.** The team records repo names, purposes, owners, visibility, default branches, access permissions, pipelines, and existing integrations. They discover all three repositories serve the same product but are maintained by three sub-teams.

**Step 2 — Choose boundaries.** The team agrees on project `Payments Platform`, key `PAY` if the workspace requires keys, and a clear description of payment scope. Each repository retains its own technical owner; the project helps locate repos belonging to the same product.

**Step 3 — Create project.** An authorized person creates the project in the right workspace, verifies the name and key, and notifies the owners.

**Step 4 — Assign each repository.** Owners or delegated users open each repository's settings, select the `Payments Platform` project, save, and confirm the repository appears in the project list.

**Step 5 — Verify operations.** The team checks permissions, open PRs, branch restrictions, merge checks, clone URLs, pipelines, runners, and webhooks. Where onboarding docs point to the old repo list, the team updates the links.

**Step 6 — Publish the catalog.** Each repository has a description and owner; the project page introduces main components and links to runbooks. The team establishes a process so new repositories serving Payments are placed into the project once ownership is defined.

Expected result: a newcomer can open the Payments project, recognize all repositories belonging to the product, understand each repo's purpose, and find the responsible team without asking multiple people.

## 9. Catalog Governance Checklist

**Before creating a project**

- [ ] Identified the workspace owning the repositories.
- [ ] Checked existing projects to avoid creating duplicate groupings.
- [ ] Project boundary aligns with a product, business domain, or stable responsibility.
- [ ] Name, key, and description are meaningful, not temporary names.
- [ ] There is an owner responsible for maintaining the catalog.

**When assigning a repository to a project**

- [ ] Correct repository, workspace, and target project.
- [ ] Owner agrees with the new classification.
- [ ] Saved changes and confirmed the repository appears in the project.
- [ ] Checked access permissions and visibility.
- [ ] Checked PRs, branch restrictions, merge checks, clone URLs, and related CI/CD/webhook integrations.
- [ ] Updated documentation and repository discovery links where needed.

**While maintaining the catalog**

- [ ] Repositories have descriptions, owners, and lifecycle statuses.
- [ ] Duplicate or unowned repositories are addressed.
- [ ] Decommissioned repositories are marked and archived per procedure.
- [ ] Members, groups, tokens, and access permissions are reviewed periodically.
- [ ] Separate processes exist for transferring workspaces or deleting repositories.

## 10. Key Takeaways

A workspace defines the collaboration space; a project groups related repositories; a repository holds source code and Git history. Design projects around stable products or business domains, use consistent naming, and record owners and descriptions for each repository. When assigning a repository to a project, verify the right workspace and project, then check access permissions, protected branches, PRs, Pipelines, runners, webhooks, and dependent documentation. Maintaining the catalog alongside the repository lifecycle helps teams locate the right code, know who is accountable, and manage changes safely as the organization grows.
