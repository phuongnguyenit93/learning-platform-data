# Relationship Between Account, Workspace, Project, and Repository in Bitbucket

When getting started with Bitbucket, you may encounter four terms: **account**, **workspace**, **project**, and **repository**. They are closely related but serve different purposes: the account identifies *who* is acting; the workspace defines the *team or management scope*; the project groups related work; and the repository stores Git source code and serves as the place where the team implements changes.

This lesson uses **Bitbucket Cloud** as its primary context. The interface, permission names, and URLs of **Bitbucket Data Center** may differ; when applying to Data Center, consult the documentation for the version in use.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the four concepts and accurately describe the relationships among them.
- Locate a repository from its workspace and project, and read Git URLs correctly.
- Understand why having an account or being a workspace member does not automatically grant permission to operate on every repository.
- Choose an appropriate project and repository organization when a team develops, reviews, and releases software together.

## 1. Four Levels, Four Responsibilities

| Concept | Question It Answers | Primary Responsibility | Illustrative Example |
| --- | --- | --- | --- |
| **Atlassian account** | *Who is logged in?* | Individual identity, authentication, joining workspaces, and performing actions according to granted permissions. | An's or Binh's account |
| **Workspace** | *Which management scope does the code belong to?* | Collaboration space for an individual/team/organization; manages members, user groups, projects, repositories, and workspace-level settings. | `atlas-dev` |
| **Project** | *Which product/domain do these repositories serve?* | Groups related repositories for easier discovery, organization, and governance. | `WEB` – Web platform |
| **Repository** | *Where do source code and Git history live?* | Stores commits, branches, tags, and change history; associated with pull requests, reviews, checks, and repository-level configurations. | `portal-api` |

A way to remember: **account is access identity; workspace is ownership scope; project is organizational grouping; repository is the actual Git store**.

### Relationship Diagram

```mermaid
flowchart TB
    A["An's Account"] -. "is a member of" .-> W["Workspace: atlas-dev"]
    B["Binh's Account"] -. "is a member of" .-> W
    A -. "may also join" .-> W2["Workspace: lab-team"]

    W --> P1["Project: WEB"]
    W --> P2["Project: MOBILE"]
    P1 --> R1["Repository: portal-api"]
    P1 --> R2["Repository: portal-ui"]
    P2 --> R3["Repository: mobile-app"]
```

Reading the diagram from both sides:

- **Membership relationship:** An and Binh use separate accounts to enter the same workspace. One account can join multiple workspaces, with different permissions in each.
- **Resource organization relationship:** One workspace can have multiple projects; each project groups related repositories. One repository belongs to the scope of one workspace at a time.

The diagram depicts a structure commonly seen in Bitbucket Cloud. A project is an organizational layer for repositories, **not a parent Git repository**; `portal-api` and `portal-ui` still have separate Git histories, branches, and pull requests.

## 2. Account: Identity for Collaboration

In Bitbucket Cloud, learners typically sign in with an **Atlassian account**. The account enables the system to identify who created a pull request, posted a review comment, or administered resources. Commits carry author metadata recorded by Git and can be linked by Bitbucket to a user when the identity matches. When a team works together, each member should use an individual account so action history stays clear and permissions can be granted or revoked per person.

For example, An may be an administrator in workspace `atlas-dev` while having only read access to certain repositories in workspace `lab-team`. **Permissions are tied to resource scope and how access is granted**, not inferred from An using the same login account.

It is important to distinguish **user identity** from **resource ownership**. The creator of a repository is not necessarily the only person who can manage that repository. Repositories belong to the workspace, while administrative and collaboration permissions are determined by workspace/project/repository settings.

## 3. Workspace: Boundary of Management and Collaboration

A workspace is a working space containing a team's projects and repositories. It is also where the team organizes members, permission groups, and many workspace-level settings.

For example, the company Atlas has an application development team and creates workspace `atlas-dev`. When new employees join, administrators add them to the workspace or grant necessary permissions according to the active mechanism. Company project repositories should be placed in a team-managed workspace so they can continue to be maintained if an individual leaves.

A workspace has its own **identifier (workspace ID/slug)**. In Bitbucket Cloud, this identifier appears in the repository address:

```text
https://bitbucket.org/<workspace-id>/<repository-slug>
```

Using the example above:

```text
https://bitbucket.org/atlas-dev/portal-api
```

Do not confuse a workspace with the logged-in account: one person can belong to multiple workspaces, and one workspace can have multiple members. Being added as a workspace member also **does not mean** having full read, write, merge, or admin permissions on all private repositories inside; actual permissions depend on team configuration and policy.

## 4. Project: Grouping Repositories by Purpose

Projects help organize repositories serving the same product, system, or department. Example:

| Project in `atlas-dev` | Repository | Purpose |
| --- | --- | --- |
| `WEB` | `portal-ui`, `portal-api` | Frontend and API of the web portal |
| `MOBILE` | `mobile-app`, `mobile-sdk` | Mobile app and SDK libraries |
| `PLATFORM` | `infra-config`, `shared-ci` | Infrastructure configuration and shared CI resources |

Depending on Bitbucket Cloud configuration, a project can have a name, a key identifier, and associated settings or permissions. When project-level permissioning is needed, verify what is supported by the active plan and workspace, and confirm effective permissions on each repository.

**A project does not contain its own commits or branches.** For instance, you cannot check out a branch of `WEB`; you must choose a specific repository such as `portal-api`.

A project also does not necessarily create a directory level in Bitbucket Cloud clone URLs. Even though `portal-api` is placed in project `WEB`, the Git URL still has the form `workspace/repository`, not `workspace/project/repository`.

## 5. Repository: Where Git and Pull Request Work Happens

A repository is the unit that holds source code and Git history. This is where team members carry out the typical change lifecycle:

1. Clone the repository locally and create a branch for a feature or bug fix.
2. Commit and push the branch to Bitbucket.
3. Create a **pull request** in the repository to propose merging changes into the target branch.
4. Request teammates to review, applying configured check/merge rules.
5. Merge once conditions are met; CI/CD workflows can run via **Bitbucket Pipelines** or another integration mechanism.

Example with repository `portal-api`:

```bash
git clone https://bitbucket.org/atlas-dev/portal-api.git
cd portal-api
git switch -c feature/add-search
# Edit source code and commit changes
git push -u origin feature/add-search
```

The illustrative commands assume the user has access permissions and appropriate Git authentication configured. The example repository is a hypothetical name, not a confirmed existing URL. Once pushed, the member opens Bitbucket to create a pull request from `feature/add-search` to the destination branch specified by the team.

Rules for branches, reviewers, merge checks, webhooks, and Pipelines configurations are typically attached to the repository or influenced by higher-level management policies. Therefore, when receiving a task, you must know the exact **repository** that needs changes, in addition to the project and workspace names.

## 6. Relationship Between Resource Location and Access Permissions

**Resource containment structure** and **access permissions** are two different concepts. Knowing the URL of a repository does not mean having permission to read or modify that repository.

| Situation | What to Check | Proper Understanding |
| --- | --- | --- |
| An has an Atlassian account | Which workspace has An been invited/granted access to? | Having an account is a condition to log in, not enough to work on private repositories. |
| Binh is added to a workspace | Which permission groups and rights apply to which project/repository? | Membership does not automatically guarantee write or admin permissions. |
| An can read `portal-api` | Does An have permission to push branches and create PRs? | Viewing code, writing, and merging can be controlled separately. |
| Binh is allowed to push | What branch restrictions and merge checks apply to the target branch? | Having write permission does not mean being allowed to push directly or merge into every branch. |
| Public repo | Who has permission to modify the repository? | Public visibility primarily relates to viewing/cloning; write operations still require appropriate permissions. |

Permission levels and inheritance mechanisms depend on the product, service plan, and current configuration. When encountering permission errors, check in order: **correct account → correct workspace → correct repository → effective permissions → branch/merge rules**. Do not infer permissions merely from seeing a project name.

### Illustrating Team Permissions

Suppose workspace `atlas-dev` has three groups of people:

- **Workspace administrators:** manage members and workspace-level settings per assigned authority.
- **Backend team:** granted development access on `portal-api` and possibly read-only access on `portal-ui`.
- **Reviewer group:** assigned to review pull requests, though merge conditions remain governed by configured permissions and rules.

This is an **illustrative permission design**, not default role names applicable to every workspace. In real organizations, grant least-privilege access and verify each group's permissions on the target resource.

## 7. End-to-End Example: Organizing Source Code for a Product

Suppose a team developing a customer portal includes frontend, backend, mobile, and DevOps engineers. The team creates workspace `atlas-dev` to manage shared code assets.

```text
Atlassian accounts: an@..., binh@..., chi@...
    │  (granted collaboration access)
    ▼
Workspace: atlas-dev
    ├── Project: WEB
    │   ├── Repository: portal-ui
    │   └── Repository: portal-api
    ├── Project: MOBILE
    │   └── Repository: mobile-app
    └── Project: PLATFORM
        └── Repository: infra-config
```

The workflow for an API change might unfold as follows:

1. The team lead assigns a task: "add search to the portal API". Sufficiently clear details require **workspace `atlas-dev`**, **project `WEB`**, and **repository `portal-api`**.
2. An uses their account to access the repository; if permissions are missing, an administrator checks permissions at the exact scope.
3. An creates a branch from the base branch of `portal-api`, pushes commits, and opens a pull request.
4. Binh reviews the changes in the pull request belonging to `portal-api`; having another repository `portal-ui` in the team does not merge their two Git histories into one.
5. The repository's merge rules and Pipelines apply according to actual configuration. Change history is stored in the repository for the team to audit when needed.

In this example, the **workspace** helps the team keep code shared and manage members; the **project** helps locate the right product scope; the **repository** is where Git activities actually take place; and the **account** ties each individual's accountability to actions.

## 8. When to Create a New Project vs. a New Repository?

As the system grows, distinguish between two needs:

| Practical Need | Usually Appropriate Organization | Reason |
| --- | --- | --- |
| A new group of repositories serving another product | Create a new **project** in the existing workspace | Groups and navigates repositories by purpose. |
| Need an independent Git history, branches, and change lifecycle | Create a new **repository** | Each repo has its own source code and change management. |
| Multiple components share one history and are managed as one codebase | Consider a **monorepo**-style repository | Choose based on build workflow, access permissions, and team structure; a project does not dictate Git architecture. |
| Another team/organization needs separate administrative boundaries | Consider a separate **workspace** | Separates membership and governance scope, at additional collaboration, permission, and operational cost. |

For example, `portal-ui` and `portal-api` can be two repositories under the same `WEB` project. If the team decides to combine them into a monorepo, that is a **Git structure decision**, not a "merge projects" operation.

Do not create a separate workspace just because of one new repository; nor should you put every component into a single repository just because they belong to the same project. Consider access boundaries, release cadence, maintenance ownership, and degree of code sharing.

## 9. Common Confusions

**Confusion 1: "I already have a Bitbucket account, so I can view all company repos."**  
False. Users must be granted appropriate permissions for private repositories; accounts and permissions are two separate things.

**Confusion 2: "One workspace is only for one person."**  
False. A workspace can be used by an entire team; users can also be members of multiple workspaces.

**Confusion 3: "A project is a large Git repo containing sub-repos."**  
False. A project is a way to organize repositories. Commits, branches, tags, and pull requests belong to a specific repository.

**Confusion 4: "To clone a repo, you have to insert the project key into the URL."**  
With Bitbucket Cloud, URLs typically take the form `bitbucket.org/workspace-id/repository-slug`. Copy the clone URL directly from the repository to avoid confusing it with Bitbucket Data Center paths.

**Confusion 5: "If you can push, you can definitely merge into the main branch."**  
False. Write permissions, branch restrictions, review requirements, and merge checks can prevent merging even if a user can push to their own branch.

**Confusion 6: "The repo lives under the creator's account, so if they leave the job, the whole repo is lost."**  
In a team model, repositories are managed within a workspace. Use an organization-managed workspace, assign permissions to multiple responsible individuals, and avoid relying on a single personal account.

## 10. Self-Check Practice

Without creating real resources, inspect a Bitbucket Cloud repository you are authorized to access and answer:

1. Which account is currently logged in? Which relevant workspaces does that account belong to?
2. In the URL `https://bitbucket.org/atlas-dev/portal-api`, which part is the workspace ID and which is the repository slug? Is there a project key in the URL?
3. Which project does the repository belong to? Find another repository in the same project and explain why they still have separate Git histories.
4. If you cannot push to the main branch, which permissions and rules do you need to check?
5. If you want to add a mobile app with its own release lifecycle, how would you propose structuring the project/repository? Explain based on organizational scope and Git history.

**Hint for question 2:** `atlas-dev` is the workspace ID; `portal-api` is the repository slug; no project key appears in the illustrative URL.

## Conclusion

The four concepts combine into a clear collaboration model: **users sign in with an Atlassian account and join workspaces per granted permissions; workspaces organize projects; projects group related repositories; each repository stores Git source code and development activities such as branches, pull requests, reviews, and CI/CD integrations**. When taking on a task, verify the exact account, workspace, project, repository, and effective permissions before acting.
