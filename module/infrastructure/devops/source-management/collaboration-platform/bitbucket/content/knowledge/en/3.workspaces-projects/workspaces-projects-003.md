# Creating a Project, Setting Its Key, and Describing Its Scope

> **Module:** `COLLABORATION_BITBUCKET`  
> **Chapter:** Workspaces and projects  
> **Illustrated platform:** Bitbucket **Cloud**. Button names and menu locations may vary depending on UI updates or workspace management models. Bitbucket Data Center has a different organization and governance structure.

## Learning Objectives

After this lesson, you can:

1. Explain the position and purpose of a **project** within Bitbucket's workspace → project → Git repository structure.
2. Create a project in the right workspace using the Bitbucket Cloud UI.
3. Set **Name**, **Key**, **Description**, and **Privacy** so the project is easy to search, easy to administer, and well suited for the team.
4. Define which repositories belong in the project, who is responsible, and what falls outside its scope.
5. Verify a project after creation, know how to edit metadata, and recognize common errors.

## 1. What Is a Project Used for in Bitbucket?

A company may maintain many Git repositories: backend services, frontend interfaces, shared libraries, infrastructure configurations, and deployment automation tools. Putting all of them in an unstructured list makes it hard for the team to find code, assign permissions consistently, and know who owns each piece.

A **Project** in Bitbucket Cloud is the unit that **groups related repositories** within **one workspace**. Projects help teams name a work domain and serve as the place to apply shared administrative configurations, such as project permissions, default reviewers, branch restrictions, and merge strategies if the organization uses them.

```mermaid
flowchart TB
  W["Workspace: acme-engineering"]
  P1["Project: DevOps Platform (DEVOPS)"]
  P2["Project: Payment Services (PAY)"]
  R1["Repository: ci-templates"]
  R2["Repository: deploy-tools"]
  R3["Repository: infrastructure"]
  R4["Repository: checkout-api"]
  R5["Repository: payment-adapter"]
  W --> P1
  W --> P2
  P1 --> R1
  P1 --> R2
  P1 --> R3
  P2 --> R4
  P2 --> R5
```

| Concept | Primary responsibility | Example |
| --- | --- | --- |
| **Workspace** | Shared workspace for the organization/team containing projects and repositories | `acme-engineering` |
| **Project** | Groups repositories by product, business domain, department, or shared goal | `DevOps Platform` |
| **Repository** | Contains Git history, branches, pull requests, code, and pipeline configuration for each codebase | `ci-templates` |
| **Branch** | Development line of changes inside a repository | `feature/OPS-204-runner` |

**Important distinction:** a *Bitbucket project* groups repositories; a *Jira project* organizes issues or tasks in Jira. Having the same name or the same key **does not automatically** create a Jira–Bitbucket link. A project key is also not the workspace name, a repository URL slug, or a Git branch name.

For example, project `DEVOPS` may contain three repositories: `ci-templates`, `deploy-tools`, and `infrastructure`. A change to `deploy-tools` still happens in its own Git repository, through its own branches, pull requests, code reviews, and Bitbucket Pipelines.

## 2. Preparing Before Creating a Project

A project should have a **clear enough boundary** so team members know when to place a repository in this project and when a different project is needed.

Before opening the Bitbucket UI, determine:

- **Target workspace:** the exact team workspace that will own the source code. One person can be a member of multiple workspaces; creating in the wrong workspace leads to the wrong governance scope.
- **Shared goal:** which product, business domain, or technical capability does the project serve?
- **Planned repositories:** initial list and criteria for adding repositories later.
- **Accountable owner:** the team/point of contact for maintaining, reviewing changes, and handling access requests.
- **Privacy level:** is project information and source code allowed to be public?
- **Naming convention:** must align with workspace conventions and be unlikely to be confused with other projects.

### When to Create a New Project?

| Situation | Suggested organization | Reason |
| --- | --- | --- |
| Multiple repositories serving the same product or work domain | One project containing those repositories | Easy to search and maintain shared policies |
| Two teams with clearly distinct owners, access permissions, and lifecycles | Consider splitting projects | Reduces confusion over ownership and permissions |
| A small new repo belonging to an existing product | Add to the current project | No need to add a project just to hold one repo |
| Wanting to isolate a small experiment within the same repo | Use branches/PRs where appropriate | A project does not replace a branch or repository |
| An external partner requires a completely independent management space | Evaluate a separate project or workspace as needed | Security boundaries and admin rights require case-by-case review |

**There is no rule of "one repository per project"**. If a project only exists so each repo has its own label, it creates extra administrative overhead and makes enforcing shared policies harder.

## 3. Designing Name, Key, and Description

Bitbucket Cloud lets you set **Name** (display name), **Key** (identifier key), and **Description**. These three fields serve different purposes.

| Field | Role | Suggested example | Pitfalls to avoid |
| --- | --- | --- | --- |
| **Name** | Human-readable name displayed in lists, menus, and dashboards | `DevOps Platform` | Overly generic names like "Project 1", semantically overlapping names |
| **Key** | Short, unique identifier within the workspace; appears in project-related paths and APIs | `DEVOPS` | Hard-to-read, confusing, or arbitrarily changed keys |
| **Description** | Describes what the project does, what types of repositories it contains, and where its boundaries lie | "Repositories for shared CI/CD, deployment, and infrastructure…" | Merely repeating the name, being vague, or omitting scope |
| **Privacy** | Controls project visibility and repository-related constraints | **Private** for internal infrastructure | Misconception that a public project automatically makes all repos public |

### 3.1. Setting the Display Name (Name)

The name should be short, clear, and outlast a single sprint. Prefer **product scope or responsibility** over an individual's name or a temporary task name.

Examples:

- Good: `DevOps Platform`, `Payments`, `Customer Applications`.
- Unclear: `Team A`, `This Month Experiment`, `Misc`, `New Repositories`.

When team staffing changes, the project should still make sense. If a project serves multiple products, use a name describing the shared capability, such as "CI/CD Platform".

### 3.2. Setting the Identifier Key (Key)

In the project creation form, Bitbucket may pre-suggest a `Key` from the name. You should **review and deliberately finalize** the value before creating.

Suggested internal conventions:

1. Use a short, memorable, unaccented uppercase key, e.g., `DEVOPS`, `PAY`, `MOBILE`.
2. Pick a term with long-term meaning; avoid sprint numbers, years, or personal names unless necessary.
3. Check for **duplicate keys within the workspace** and avoid overly similar keys in meaning, such as `PAY` and `PAYMENT` without clear rules.
4. Avoid special characters in internal conventions for easier URL sharing and integrations; **valid character constraints are enforced by Bitbucket in the form/API**, so do not infer technical limits from this convention.
5. Document the key in the project catalog or team onboarding docs so colleagues use it consistently.

**Distinction example:**

```text
Workspace ID:  acme-engineering
Project Name:  DevOps Platform
Project Key:   DEVOPS
Repository:    ci-templates
Branch:        feature/OPS-204-runner
Jira issue:    OPS-204
```

The key `DEVOPS` identifies the **Bitbucket project**; `OPS-204` is an example Jira issue key, which has its own `OPS` key. The two values do not have to match.

The project key is used in some URLs and REST APIs, for illustration:

```text
https://bitbucket.org/acme-engineering/workspace/projects/DEVOPS
https://api.bitbucket.org/2.0/workspaces/acme-engineering/projects/DEVOPS
```

UI URLs may vary by version, so when sharing, **copy the actual link** from Bitbucket. For the API, the project key is the `{project_key}` parameter in the endpoint. Do not guess Git clone URLs from the project key: clone paths are tied to the workspace and repository.

**Changing the key after creation:** Bitbucket Cloud supports editing the key under Project settings. Because the key is used in navigation links and API integrations, document the change and check related links/bookmarks/scripts. Do not assume changing the key changes the repository's Git remote; verify actual links in your systems.

### 3.3. Writing the Scope Description (Description)

The Description should not merely say "DevOps team's project". A description should help newcomers answer three questions: "**What is it for?**", "**Which repos belong here?**", and "**Which repos do not belong here?**".

Short template to use directly in the Description field:

```text
Purpose: Develop and maintain shared infrastructure, CI/CD tooling, and
deployment workflows for product teams.

Included: ci-templates, deploy-tools, infrastructure, and repositories
for pipelines, runners, IaC, or release automation.

Out of scope: payment business logic source code, user interfaces,
and product repositories directly owned by product teams.

Owner: Platform Engineering. Contact: internal technical support channel.
```

If the Description must be concise per organizational standards, it can be shortened:

> Shared infrastructure, CI/CD, and deployment tooling owned by Platform Engineering; does not contain product-specific business repositories.

**Suggested writing structure:**

| Component | Verification question | Example |
| --- | --- | --- |
| Purpose | What value does the project provide? | Standardizing multi-team CI/CD |
| Included | Which repos go here? | Pipeline templates, runner configs, deployment scripts |
| Excluded | What belongs to other teams? | Checkout API, mobile app |
| Ownership | Who maintains or approves changes? | Platform Engineering |
| Contact | Who handles repo/permission requests? | Internal technical support channel |

The Description is **orientation metadata**, not a replacement for READMEs, architecture docs, or access control policies. Avoid putting passwords, tokens, sensitive endpoints, or internal details inappropriate for the project's visibility level into the description.

## 4. Choosing Project Privacy

When creating a project, Bitbucket Cloud provides the **"This is a private project"** option.

| Option | Behavior per Bitbucket Cloud | When appropriate |
| --- | --- | --- |
| **Private project** | Project information is only visible to authorized users; a private project can only contain private repositories. | Internal apps, infrastructure, unreleased product source code |
| **Public project** | Project information is public; the project can still contain private repositories, and those repositories remain subject to individual access permissions. | Organizations with open-source projects or public catalogs |

**Key takeaway:** seeing the project name **does not equate** to having read access to all source code inside it. Conversely, making a project private is not the only way to enforce access control: you must check permissions at the workspace/project/repository levels and current governance rules.

For the `DevOps Platform` example, select **Private**, as repositories may contain internal operational configurations. Even when private, do not store credentials directly in repositories or the Description. When needed, use secret/secured variable mechanisms and grant appropriate permissions for Bitbucket Pipelines.

## 5. Steps to Create a Project in Bitbucket Cloud

**Prerequisites:** you are signed in to Bitbucket Cloud, are in the right workspace, and have workspace administrative permissions allowing project creation. According to current Atlassian project creation documentation, **workspace administrators** are permitted to create projects. If you do not see the option or encounter a permission error, ask a workspace admin to perform or grant access per organizational workflow.

### Performing in the UI

1. **Confirm workspace:** select the target workspace and verify the workspace name/ID, e.g., `acme-engineering`. Do not accidentally create the project in a personal or test workspace.
2. **Open project creation:** select **Create** → **Project** in Bitbucket Cloud. If the UI layout differs, go to the workspace's **Projects** area and locate the create project action.
3. **Enter Name:** `DevOps Platform`.
4. **Verify and edit Key:** choose `DEVOPS` if unused and accepted by the form.
5. **Enter Description:** use the template from Section 3.3, adjusting points of contact and repo names for your organization.
6. **Choose Privacy:** check **This is a private project** for the internal example.
7. **Choose an avatar** if the team has branding or wants easier visual distinction in lists; this step is optional.
8. **Select Create project** to save. Observe the confirmation and the newly created project page.

Before clicking create, a checklist might look like:

| Property | Practice exercise value |
| --- | --- |
| Workspace | `acme-engineering` |
| Name | `DevOps Platform` |
| Key | `DEVOPS` |
| Description | Purpose + included + out of scope + owner |
| Privacy | Private |
| Avatar | Optional |

**Expected result:** the new project has the right Name, Key, and Description; it appears in the workspace list and can begin receiving repositories.

### Creating a New Repository or Adding an Existing Repository

After creation, Bitbucket Cloud allows **Create repository** or **Add existing repositories** to the project. Placing repositories in the project must follow the defined boundaries.

Initial example:

| Repository | Belongs in `DEVOPS`? | Explanation |
| --- | --- | --- |
| `ci-templates` | Yes | Shared pipeline templates |
| `deploy-tools` | Yes | Deployment and release tools |
| `infrastructure` | Yes | IaC and platform resources |
| `checkout-api` | No | Payment/order logic belongs to the product project |
| `customer-mobile` | No | Product app owned by the mobile team |

When moving an existing repository between projects, review inherited permissions/applicable policies and coordinate with the owner, because the new organization may alter who has access or merge controls. Do not move a repository merely to match a naming chart without reviewing administrative permissions.

## 6. Creating a Project via API (Optional Advanced)

Bitbucket Cloud provides a REST API for projects. The API is useful when an organization needs to automate project creation with consistent conventions, though first-time learners should practice in the UI to see the fields first.

Endpoint:

```http
POST https://api.bitbucket.org/2.0/workspaces/{workspace}/projects
Content-Type: application/json
Authorization: Bearer <token-with-appropriate-permissions>
```

Example **illustrative JSON body**:

```json
{
  "key": "DEVOPS",
  "name": "DevOps Platform",
  "description": "Shared infrastructure, CI/CD, and deployment repositories owned by Platform Engineering; excludes product business logic code.",
  "is_private": true
}
```

The API token must have appropriate permission scopes, such as `admin:project:bitbucket` for new API tokens, and the account/app must be allowed by the organization to create projects. Never put real tokens into documentation, repositories, committed commands, or screenshots. Do not run live creation requests while doing theoretical exercises: this JSON illustrates how UI fields map to API data.

A successful REST API creation returns HTTP `201 Created` and project details. `400`/`403` errors usually require checking input data and permissions. The project key is also used in endpoints to look up/update projects, such as:

```http
GET https://api.bitbucket.org/2.0/workspaces/{workspace}/projects/{project_key}
```

Official API reference: [Bitbucket Cloud REST API — Projects](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-projects/).

## 7. Post-Creation Verification

After creating a project, perform a brief verification pass:

1. **Right workspace:** from the project list, confirm the project is not in the wrong workspace.
2. **Right Name/Key:** view the details page and copy the URL to verify identifiers.
3. **Clear Description:** someone uninvolved in creation can read it and decide whether a sample repository is in or out of scope.
4. **Right Privacy:** inspect using an account with appropriate permissions or ask an admin to confirm permission and visibility settings.
5. **Right repository list:** only add in-scope repos; avoid moving active repos without evaluation.
6. **Clear owner:** update the internal catalog and identify who approves repo-addition requests.

### Editing Name, Key, and Description

In Bitbucket Cloud, navigate to the project → **More actions (…)** menu next to the project name → **Settings** → **Project details**. There you can edit Name, Key, Description, Privacy, and avatar; save changes using the corresponding UI button.

Metadata changes can affect internal documentation and links, especially **Key**. Before changing it, document the reason, notify the team, check API/integration links, and update lookup guides. **Avoid changing the key frequently** just because a sprint name or manager changes.

### Where Do Project Settings Lead Next?

A newly created project only provides an **organizational structure**. To enable safe team collaboration, the team must continue configuring the areas needed:

- **Project permissions:** assign user/group permissions and review permissions applied to repositories.
- **Default reviewers:** suggest or configure PR reviewers per policy.
- **Branch restrictions and merge checks:** protect critical branches and control merges.
- **Branching model/merge strategy:** standardize branch names and merge methods.
- **Bitbucket Pipelines and runners:** configure CI/CD at the repository level and link release requirements.
- **Webhooks and secrets:** integrate external tools and protect sensitive data.

These steps **do not complete automatically simply because the project was created**. This connects directly to the module's lessons on permissions, branches, pull requests, Pipelines, and security.

## 8. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| Create Project option not visible | Insufficient permissions or wrong workspace | Verify workspace, contact workspace admin |
| Key rejected | Duplicate key, invalid format, or system constraint | Check existing keys; choose another key following conventions and form feedback |
| Project created but not visible where expected | Wrong workspace selected, list filter, or missing view permissions | Check workspace, URL, and permissions |
| Newcomers don't know which repos to add | Vague Description lacking boundaries | Add purpose, included, excluded, and owner |
| Project unexpectedly public | Wrong Privacy selected | Check Privacy and permissions immediately; adjust per organizational process |
| A repository is hidden or user cannot access it | Repository/project access permissions not properly configured | Review permissions and private/public status; do not make it public as a workaround |
| After changing Key, old doc/API links fail | Links or integration configs still use the previous key | Update links, automation, bookmarks, and notify the team |
| New project expected to auto-apply CI/CD | Projects do not automatically create pipelines or deployments | Configure repositories and pipelines individually; review project settings |

## 9. Practice Exercise with Suggested Answer

**Context:** ACME company has workspace `acme-engineering`. Three codebases are under development:

- `ci-templates`: shared CI/CD templates.
- `deploy-tools`: automated deployment tools.
- `order-api`: order processing service.

The Platform Engineering team wants to manage the first two repositories and plans to add `runner-config`. The system is internal, not public.

### Tasks

1. Choose an appropriate **Name**, **Key**, **Description**, and **Privacy**.
2. Explain why `order-api` should or should not belong in that project.
3. Create the project on a practice workspace if authorized; otherwise, describe the step-by-step actions and expected record.
4. Verify the created project: list evidence for Name, Key, Privacy, repository list, and owner.
5. Name two risks of choosing a key arbitrarily and two steps to take before changing a key.

### Suggested Answer

| Item | A reasonable option |
| --- | --- |
| Workspace | `acme-engineering` |
| Name | `DevOps Platform` |
| Key | `DEVOPS` (if available) |
| Description | "Manages shared CI/CD, deployment automation, and runner repositories; owned by Platform Engineering; excludes product business logic source code." |
| Privacy | Private |
| In-scope repos | `ci-templates`, `deploy-tools`, and `runner-config` when added |
| Out-of-scope repo | `order-api` because the product team owns that business logic |

**Risks of an unstandardized key:** members pick the wrong project due to overly similar keys; docs/automation reference inconsistently when keys change. **Before changing a key:** assess systems/URLs/APIs referencing it and agree on communication with the admin team, then re-verify after editing.

### Passing Criteria

- Accurately perform or describe creating a project in Bitbucket Cloud.
- Distinguish Name, Key, Description, and Privacy.
- Write a Description containing purpose, in-scope items, out-of-scope items, and owner.
- Select the right repositories according to stated responsibilities/boundaries.
- Explain why access permissions must be verified separately and the significance of the project key for integrations.

## 10. Self-Check Questions

1. If a company has 15 repositories across only three work domains, why is it not necessary to create 15 projects?
2. Can two projects share the same display name while having different keys? Why should confusing names still be avoided?
3. How does a project key differ from a repository slug and a Jira issue key?
4. How do "private project" and "private repository" relate in Bitbucket Cloud?
5. Why should a Description also include an "out of scope" section?
6. Does creating a project mean that the `main` branch of every repository is already protected and has Pipelines?
7. Before editing a project key currently used in scripts, what must the team check?

## 11. Official References

- [Atlassian Support — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): project creation permissions, Name/Key/Description fields, Privacy, adding repositories.
- [Atlassian Support — Manage and edit existing projects](https://support.atlassian.com/bitbucket-cloud/docs/manage-and-edit-existing-projects/): updating Name, Key, Description, Privacy, avatar.
- [Atlassian Support — Configure project settings](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/): overview of project-level permissions and workflow rules.
- [Atlassian Support — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): choosing workspace and project when creating a repository.
- [Atlassian Developer — Bitbucket Cloud REST API: Projects](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-projects/): endpoints and data fields for projects.

> **Key takeaway:** A project is a repository organization boundary. Choosing the right workspace, setting a stable key, and writing a clear scope description from the start makes subsequent permissioning, reviews, branch protection, and deployments much easier to manage.
