# Workspace and Project Management Scope in Bitbucket Cloud

> **Chapter:** Workspaces and projects  
> **Module:** `COLLABORATION_BITBUCKET` — learn collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and security.  
> **Lesson scope:** Bitbucket **Cloud**. The UI, available permissions, and certain features may vary depending on the service plan or how the organization manages Atlassian accounts.

When a team has multiple services and multiple contributors, source code cannot be managed simply as a loose list of repositories. Bitbucket Cloud uses a **workspace** to group resources and manage members at a shared scope; within a workspace, a **project** groups repositories that share a product or workflow and allows managing certain policies uniformly. Actual Git code, branches, commits, and pull requests still reside in each **repository**.

This lesson answers three practical questions: *Which configurations have workspace-wide scope? Which configurations apply to a project containing multiple repositories? When must you go into an individual repository?*

## 1. Learning Outcomes

After this lesson, you can:

1. Accurately diagram the relationship between **workspace → project → repository** in Bitbucket Cloud.
2. Identify which resources and administrative permissions typically reside at each level, distinguishing **workspace members**, **project permissions**, and **repository permissions**.
3. Choose the appropriate level to configure access permissions, default reviewers, branch restrictions, merge checks, and Pipelines configuration.
4. Explain how a project affects existing repositories and newly created repositories, as well as exceptions that need to be checked.
5. Troubleshoot scenarios where a user cannot see a repository, cannot create a repository, or cannot merge a PR without arbitrarily loosening permissions.

**Practice prerequisites:** Have a Bitbucket Cloud account and view access to at least one workspace, project, and repository. You can read the visible sections; creating a project or changing permissions requires the corresponding administrative role. Resource names in this lesson's examples are hypothetical.

## 2. The Three Management Levels and Their Boundaries

Consider the structure of a team building an e-commerce platform:

```text
Bitbucket Cloud
└── Workspace: commerce-team
    ├── Members / User groups / Workspace settings
    ├── Project: PAYMENTS
    │   ├── Project permissions
    │   ├── Project branch restrictions / Default reviewers
    │   ├── Repository: payment-api
    │   │   ├── Source / Branches / Commits / Pull requests
    │   │   ├── Pipelines / Deployments
    │   │   └── Repository settings
    │   └── Repository: payment-worker
    └── Project: STOREFRONT
        ├── Project permissions
        └── Repository: storefront-web
```

This is an **administrative structure**, not a Git directory tree. The three repositories are three independent Git repositories; there is no automatic mechanism to share commits, branches, or PRs simply because two repositories belong to the same project.

| Level | Primary scope | Typical responsibilities | Do not confuse with |
| --- | --- | --- | --- |
| **Workspace** | Collaboration space encompassing projects and repositories belonging to the workspace | Workspace identity, members/groups, workspace administration, shared CI variables, plan management | A single repository containing all code |
| **Project** | Group of repositories **within the same workspace** | Organizing repositories by product, configuring project permissions, branch restrictions, default reviewers, branching model, and certain merge strategies | A Jira project or a Git branch |
| **Repository** | A Git repository and its code change lifecycle | Files, history, branches, PRs, reviews, per-repo pipeline runs, webhooks, repo-specific variables and permissions | A subdirectory of a project |

A helpful way to remember:

- **Workspace** answers: *Which team/unit owns and administers this group of resources?*
- **Project** answers: *Which repositories belong to the same product scope, and what shared policies does the team need?*
- **Repository** answers: *What source code is changing, who is allowed to do what with this Git repository, and what are the build/PR results?*

**Spatial scope:** a project belongs to **one workspace**, and a repository belongs to **one project** within that workspace. A repository cannot belong to two projects simultaneously. Creating a repository or moving it into a project must target the right workspace; changing projects does not merge the Git histories of two repositories.

### 2.1. Two Easily Confused Identifier Types

- **Workspace ID/slug:** the identifier appearing in the Bitbucket Cloud repository URL, for example `https://bitbucket.org/commerce-team/payment-api/`.
- **Project key:** a short code such as `PAYMENTS`, used to identify the project in the UI and project URL; distinct from the repository slug `payment-api`.
- **Repository slug:** the repository's own identifier in the repository URL.

Illustrative example:

```text
Workspace ID:  commerce-team
Project name:  Payment Services
Project key:   PAYMENTS
Repository:    payment-api
Repository URL: https://bitbucket.org/commerce-team/payment-api/
```

Key point: **the project key is not, by default, a segment in the repository URL**. Do not infer a repository's clone URL from the project key; always retrieve the clone URL directly from the repository.

## 3. What Does a Workspace Manage?

A workspace establishes an administrative boundary for a collaborating team. In Bitbucket Cloud, members can belong to multiple workspaces and only see the resources their permissions allow. Therefore, **being signed in to the right account** does not equate to **being in the right workspace** or **having permission to view every repository in the workspace**.

### 3.1. Members, Groups, and Administrative Roles

A workspace typically includes capabilities such as:

- **Member management:** inviting users, checking who currently has access and their roles.
- **User groups:** grouping users by responsibility, such as `developers`, `reviewers`, `release-managers`, to make granting and auditing permissions easier.
- **Workspace administration:** configuring and administering shared resources. Workspace admin permissions are broader than having read or write access to a single repository.
- **Managing projects and repositories** belonging to the workspace, at the appropriate role level.
- **Plans/billing and related organization configurations** that administrators are permitted to view.

For example, an employee belonging to the `developers` group in a workspace may be granted **Write** on project `PAYMENTS` but only **Read** on project `STOREFRONT`. Workspace members do not automatically have push access to all repositories.

**Distinguishing administrators:** a workspace admin has administrative permissions at the workspace level; a project admin is assigned to administer a specific project; a repository admin administers a specific repository. An Atlassian organization admin role (if the company uses Atlassian Administration) is a separate administrative layer; do not automatically equate role names across layers.

### 3.2. Shared Configurations at the Workspace Level

An important example is **Workspace variables** for Bitbucket Pipelines. Variables defined at the workspace level can be used in builds across repositories in the workspace, reducing configuration duplication such as registry addresses or shared parameters.

```text
Workspace settings
└── Pipelines
    └── Workspace variables
        ├── CONTAINER_REGISTRY_HOST=registry.example.test
        └── COMPANY_ENV=training
```

The values above are for illustration only. Variables with the same name at a lower scope can override workspace values according to Pipelines precedence; do not treat a workspace variable as an immutable configuration for every repository. You should also restrict who can manage sensitive values and mark them as **secured** when appropriate.

Some authentication mechanisms or runners also have configuration options at the workspace level and lower levels. When working with them, always check the labels in the UI to verify the **actual scope** of the credential, runner, or resource.

### 3.3. Security Boundaries Between Workspaces

Separating workspaces can be useful when groups require different owners, members, or governance policies; however, creating additional workspaces does not automatically produce a good access-control design. You must review member lists, groups, project/repo permissions, tokens, and integrations on each workspace.

For example: an internal team and a partner team collaborate on a project without needing to view all source code. Before inviting a partner into an existing workspace, evaluate the required project/repository access scope and appropriate sharing mechanisms; grant the minimum required permissions. Never use workspace membership as proof that everyone is authorized to view sensitive code.

## 4. What Does a Project Manage?

A **Project** is the layer that groups repositories and applies governance across a **group of repositories**. In the example model, `PAYMENTS` can gather `payment-api`, `payment-worker`, and later `payment-gateway`. The project name, key, description, and visibility status help users locate the right scope.

In the Bitbucket Cloud UI, open **Projects → View all projects → select project → … → Settings** to find project-level settings, depending on your permissions and UI version.

### 4.1. Project Name, Key, Description, and Privacy

**Project details** typically include:

| Property | Purpose | Example |
| --- | --- | --- |
| **Name** | Display name for users | `Payment Services` |
| **Key** | Short identifier used in project paths/navigation | `PAYMENTS` |
| **Description** | Describes the purpose of the repository group | `APIs and jobs for payment processing` |
| **Privacy** | Defines whether the project is publicly or privately visible | `Private` |
| **Avatar** | Visual identifier for the project | Team icon |

Keep **project privacy** separate from **repository permissions**:

- A **Private project** can only contain **private repositories**.
- A **Public project** can contain both public and private repositories; a public project **does not** turn a private repository into a public one.
- Users still need appropriate permissions to read or write to a private repository.
- You cannot move a public repository into a private project while keeping it public.

If moving a repository between projects, re-check permissions and applicable project policies; do not just look at the new project's name.

### 4.2. Project Permissions: Granting Access to a Group of Repositories

This is the most important capability when multiple repositories belong to the same project. Permissions granted at the project level apply to **existing repositories and repositories created later** in that project.

| Project permission | Meaning |
| --- | --- |
| **Read** | Read repositories belonging to the project |
| **Write** | Includes Read; can contribute code changes to repositories in the project |
| **Create** | Includes Write and Read; can **create repositories in the project** |
| **Admin** | Administer the project and repositories in the project, including settings and permissions |

Permission hierarchy: `Read → Write → Create → Admin` (each higher level encompasses lower levels). **Create here means creating a repository in the project, not creating a new project itself**. According to Bitbucket Cloud documentation, creating a **project** belongs to workspace admin permissions.

Example of group-based permissions:

| Group | Project PAYMENTS | Project STOREFRONT | Explanation |
| --- | --- | --- | --- |
| `payments-dev` | Write | Not granted at project | Edit code in payment repositories |
| `qa-team` | Read | Read | Read code and review results; cannot push by default |
| `payments-maintainers` | Admin | Not granted at project | Administer payment project policies |
| `new-repo-creators` | Create | Not granted at project | Allowed to create new repos in `PAYMENTS` |

**Note on effective permissions:** a user's actual permissions can come from multiple sources such as project permissions, individually granted repository permissions, and other groups. If you remove a user's project permission, permissions granted at the workspace or directly at the repository **do not automatically disappear**. A repository admin can view permissions inherited from the project but cannot edit them at the repo level. To check why someone still has access, trace **all permission grant paths**, rather than looking at just one page.

### 4.3. Project-Level Branch Restrictions and Merge Checks

At the project level, administrators can configure **Branch restrictions** that apply to all repositories in the project, for example:

```text
Project PAYMENTS
└── Branch restrictions
    ├── main: restrict direct pushes
    ├── main: limit who can merge
    └── main: suggest/require approvals, successful builds, or resolved tasks
```

Project-level branch rules are **enforced on each repository belonging to the project**. This is useful when all payment services require a uniform PR and review workflow. A repository can still have its own rules; if multiple rules have overlapping scopes, you must verify the **effective rules** rather than assuming repository rules always win.

**Merge checks** can warn about approvals, tasks, and builds; **blocking a merge when conditions are not met** depends on configuration mode and feature/plan availability (e.g., Bitbucket Premium). Do not state in internal guidelines that every merge check always blocks merges on every plan.

Operational example:

1. Admin configures direct push restrictions on `main` and merge checks on project `PAYMENTS`.
2. A developer with Write access to repository `payment-api` pushes to a feature branch and opens a PR into `main`.
3. Reviewers inspect the diff and Pipeline; if any condition is unmet, the PR must be addressed according to policy.
4. When a new repository `payment-gateway` is added to `PAYMENTS`, the project branch restrictions also apply to that repository.

### 4.4. Default Reviewers, Branching Model, and Merge Strategy

Beyond access permissions, a project is also the place to standardize collaboration habits:

- **Default reviewers:** assigns default reviewers for PRs in repositories of the project. A repository can have its own settings that override the project's default behavior; check this when a PR does not automatically add the expected people.
- **Branching model:** suggests branch types such as `feature/`, `release/`, `hotfix/`, along with development/production branches matching how the team organizes Git.
- **Merge strategies:** defines how commit history is shaped when merging a PR. Project settings are reflected in **newly created** repositories in the project; for repositories **added to the project later**, you may need to go into the repository and choose to inherit project settings.

Common pitfall: **not all project settings are inherited by the same mechanism**. Project permissions and project branch restrictions apply across the project; merge strategies have an exception for repositories moved/added later. When designing team workflows, test both an existing repository and a new repository to confirm the behavior.

### 4.5. Security Features at Project Scope

Bitbucket Cloud supports project-scoped access mechanisms, such as **Project access keys** for project-scoped Git access. According to the documentation, a project access key is used to read/clone repositories belonging to the project and does not inherently grant push access. **Project access tokens** also exist, though token features and API scope depend on the plan (includes Premium features) and granted scopes.

Distinction:

| Mechanism | Illustrative scope | Notes |
| --- | --- | --- |
| **User + group + Project permissions** | Staff working with repos in the project | Apply least privilege by role |
| **Project access key** | Automated machine cloning/pulling one or more project repos | Do not treat as default write access |
| **Project access token** | Integration/API granted scope for the project | Check plan, permissions, and token lifecycle |
| **Repository access key/token** | A single repository | Narrower scope when only one repo is needed |
| **Workspace credential/resource** | Multiple projects/repositories | Only use if broad scope is genuinely required |

Do not embed tokens or private keys into repositories, PR documentation, or logs; store secrets in an appropriate secrets manager and rotate them as needed.

## 5. Repository as the Boundary of Source Code and Change Flow

A project manages a **collection** of repositories, while a repository holds most day-to-day Git operations:

- **Source / Branches / Commits:** files at a branch/commit, branches, and code history.
- **Pull requests:** changes between source/destination branches, reviewers, comments, tasks, merges.
- **Repository permissions:** repo-specific permissions for users/groups, alongside permissions granted from the project.
- **Repository settings:** repo permissions, repo-specific branch restrictions, webhooks, CI/CD-related settings, and other features.
- **Pipelines / Deployments:** CI runs, steps/logs, deployment environments of the repository.

For example, `payment-api` and `payment-worker` are both in project `PAYMENTS`, yet each repository has its own PR #12, its own `main` branch, and its own pipeline. Saying "the PR was merged in the project" is imprecise; always specify **which repository** the PR belongs to.

### 5.1. What Is Not Automatically Shared by a Project

Do not assume that a project will automatically:

- Merge the code of two repositories into one code tree or sync commits/branches between them.
- Trigger a pipeline in one repo when another repo is pushed to, unless an appropriate integration is designed.
- Make a private repository public because the project is public.
- Grant access to a repository in another workspace simply because the project has the same name.
- Share all repo variables, webhooks, and deployment settings merely by being in the same project.

For example, `bitbucket-pipelines.yml` is a file inside **each repository**. **Workspace variables** have workspace-wide shared scope; **repository variables** and **deployment variables** have narrower scope. Pipelines variables with the same name follow the documented precedence order: `Pipeline > Deployment > Repository > Workspace`.

### 5.2. Choosing the Right Configuration Level

| Team requirement | Level to check first | Why |
| --- | --- | --- |
| Invite members to the workspace or manage user groups | **Workspace settings** | Member identities and user groups belong to the workspace |
| Use a shared CI configuration value across multiple repos | **Workspace settings → Pipelines → Workspace variables** | Shared scope across multiple repositories |
| Grant Write to a team across **all repos** of a product | **Project settings → Project permissions** | Applies to both existing and new repos in the project |
| Allow someone to create a **repository in the project** | **Project permissions → Create** | Create differs from permission to create a project |
| Enforce `main` protection rules for all repos in a project | **Project settings → Branch restrictions** | Repository group policy |
| Auto-add reviewers for PRs across a group of repositories | **Project settings → Default reviewers** | Project-scoped default review |
| Configure a shared branching model | **Project settings → Branching model** | Standardizes branch conventions |
| Grant access only to one specific repo | **Repository settings → Repository permissions** | Specific repo scope required |
| Change test or build commands | **Repository → Source → bitbucket-pipelines.yml** | CI definition lives in the repo's Git |
| Investigate a failing pipeline | **Repository → Pipelines** | Each run is tied to a repo and commit |
| Configure a repo/deployment-specific secret | **Repository settings → Pipelines / Deployments** | Secrets should be isolated by purpose and environment |
| Create a webhook on repo push or PR | **Repository settings → Webhooks** | Hooks are tied to repository events |
| Check who can merge a specific PR | **Repository + Project branch restrictions, merge checks, and effective permissions** | Multi-level policies may apply together |

## 6. Navigation Guide in Bitbucket Cloud

The UI may evolve, but moving from broader to narrower scope remains the same.

### 6.1. Finding the Workspace

1. Sign in to Bitbucket Cloud.
2. Open your avatar/account menu and workspace list (there may be an **All workspaces** item).
3. Select the right workspace; verify the workspace name in the navigation area.
4. If you have administrative permissions, go to **Settings → Workspace settings** to view user groups, general settings, and Pipelines sections.

If you cannot find the expected workspace, check invitations, your signed-in account, and granted permissions. Do not assume a system outage simply because a workspace does not appear in the list.

### 6.2. Finding the Project and Project Permissions

1. In the selected workspace, open **Projects** then **View all projects**.
2. Open the project by name or key; view the description and repo list.
3. Select the **… → Settings** menu near the project name.
4. Under **Project permissions**, view users/groups and the Read/Write/Create/Admin levels.
5. Also inspect **Branch restrictions**, **Default reviewers**, **Branching model**, and **Merge strategies** if your role allows.

When communicating with administrators, provide the **exact project key**, an example repository, and the required action. For example: "In project PAYMENTS, group qa-team needs Read permission to review repository payment-api".

### 6.3. Finding the Repository and Repository Permissions

1. From the project, open the corresponding repository.
2. Verify the breadcrumb/workspace and repository slug; check the default branch.
3. Open **… → Settings** next to the repository name to find administration sections.
4. When auditing access, cross-check permissions at both the **project** and **repository** levels; a repo admin can see inherited permissions here but cannot directly edit project permissions from this view.

### 6.4. Placing a Repository into the Appropriate Project

With appropriate permissions, you can create a repository from within a project or change the **Project** field in **Repository settings** to move an existing repository to another project **within the same workspace**. Bitbucket requires selecting a project for new repositories under the Projects model.

Before moving, review:

- **Privacy:** do not place a public repo into a private project.
- **Access permissions:** users authorized on the old project may differ from the new project; repo-specific permissions must be checked.
- **Shared rules:** project-level branch restrictions and review/merge settings in the new project may alter workflows.
- **Links/integrations:** verify workflows, PRs, CI, and documentation that depend on project policies before and after the change.

Moving a repository to another project is a **classification/governance** change; it does not automatically equate to transferring **ownership to another workspace**.

## 7. Practical Scenario: Organizing a Payment Development Team

A team has three repositories: `payment-api`, `payment-worker`, and `storefront-web`; two engineering groups, Payment and Frontend, plus a QA team. The goal is for only the Payment team to modify payment services, while QA can read both domains.

### Proposed Design

```text
Workspace: commerce-team
  User groups:
    payments-dev
    frontend-dev
    qa-team

  Project: PAYMENTS (private)
    Repositories:
      payment-api (private)
      payment-worker (private)
    Permissions:
      payments-dev → Write
      qa-team      → Read
    Project branch restrictions:
      main → PR review, restrict direct pushes
    Project default reviewers:
      payments-maintainers

  Project: STOREFRONT (private)
    Repository:
      storefront-web (private)
    Permissions:
      frontend-dev → Write
      qa-team      → Read
```

**Administrative implementation steps** (on a test workspace, by an authorized person):

1. The workspace admin prepares user groups/member groups and creates the two projects.
2. Places repositories into the right projects, ensuring appropriate private status.
3. Under **Project permissions**, grants Read/Write/Create/Admin according to actual needs, avoiding granting Admin broadly.
4. Sets **project branch restrictions** and **default reviewers** for code review.
5. In each repository, inspects **repository-specific settings** and configures `bitbucket-pipelines.yml`, repo variables, webhooks, or runners as needed.
6. Opens a test PR in an allowed repository; verifies reviewers, builds, and merge checks; does not merge until the agreed workflow is complete.

**Expected outcome:** a Payment engineer can push a feature branch to `payment-api` if granted Write and no branch restriction forbids that action; they do not thereby gain write access to `storefront-web`. The QA team with Read access can inspect code within their granted scope, but cannot push by default.

From here, the team can expand project `PAYMENTS` by adding `payment-gateway` without having to grant **project permissions** individually for each new repository.

## 8. Diagnosing Common Misconceptions

| Symptom | What to check | Proper resolution |
| --- | --- | --- |
| "I am a workspace member but don't see repo X" | Current workspace, project permissions, repo permissions, privacy | Request minimum necessary permissions at the appropriate project/repo |
| "I have Write but can't create a new repo" | Does the project permission include **Create** or Admin? | Ask the project admin to grant the proper level; avoid granting Admin when only Create is needed |
| "I have Write but can't push directly to main" | Branch restrictions at project and repo | Use branch + PR per policy; do not remove restrictions on your own |
| "The PR has approvals but still can't be merged" | Merge checks, builds, tasks, destination branch, merge permissions | Resolve unmet conditions; check whether the merge check is enforcing |
| "Removed user from project but they still see the repo" | Repo-specific permissions or another group/source | Check all permission grant paths |
| "Default reviewers don't appear on the PR" | Project default reviewers and repository settings | Check whether the repo has an overriding configuration |
| "Moved repository to a project but merge strategy isn't as expected" | Merge strategies setting and inheritance on the moved repo | Check whether project settings inheritance needs to be enabled on the repo |
| "Used a workspace variable but CI receives a different value" | Repository/deployment/pipeline variable with the same name | Check precedence `Pipeline > Deployment > Repository > Workspace` |
| "The project is public, so anyone can view the code?" | **Repository** privacy | Verify repo public/private status; private repos still require permissions |
| "Can't create a new project despite having Create" | Is the user a workspace admin? | Distinguish creating a **project** from creating a **repository in a project** |

## 9. Hands-On Exercises and Self-Check Questions

### Exercise A: Observe Without Changing Configuration

Select a workspace and project you have permission to view. Record:

1. **Workspace ID**, project name, **project key**, and the name/slug of one repository.
2. A diagram of `workspace → project → repository` with at least one valid path.
3. One user group that has read/write permissions on the repository (if visible in the UI).
4. The **Project permissions**, **Branch restrictions**, and **Default reviewers** sections (if you have sufficient permissions to view them).
5. The areas containing **Repository settings**, **Source**, **Pull requests**, and **Pipelines**.

For menus you do not have permission to open, explicitly note "no access permission", do not guess configurations, and do not ask others for passwords or tokens.

### Exercise B: Design Permissions for a New Team

Suppose workspace `commerce-team` creates project `INVENTORY` with two repositories `inventory-api` and `inventory-sync`. Requirements:

- Group `inventory-dev` needs to edit code and create branches, without administering the project.
- One maintainer needs to **create new repositories** in the project.
- QA only needs to read and review.
- Every repository in `INVENTORY` needs direct push restrictions on `main` and a PR verification workflow.
- The two repositories have different build commands, but share the same internal registry name.

**Suggested answer:**

- Grant `inventory-dev → Write`, `QA → Read`; the maintainer can use **Create** if they only need to create repos and contribute code.
- Configure branch restrictions/merge checks in **Project settings** according to requirements and plan capabilities.
- Keep build command configurations in **each repository's `bitbucket-pipelines.yml`**; the registry value can use **Workspace variables** if shared across the entire workspace, or repo variables if narrower scoping is needed.
- Only grant Admin to people genuinely responsible for administration; do not elevate permissions as a temporary workaround for workflow issues.

### Self-Assessment

Try answering without looking at the tables:

1. Does a project maintain a shared commit history for all repositories?
2. Which permission level allows creating a **repository within a project**, and which permission level is required to create a **new project**?
3. Do project permissions apply to repositories created later?
4. When a user can still view a repo despite having their project permission removed, what do you check next?
5. Why does moving a repo to another project require checking branch restrictions and merge strategy?
6. Does a public project make all repositories inside it public?

**Passing criteria:** You choose the right configuration level, explain project permissions versus repo permissions, and predict impacts on existing/new repositories without claiming every setting is automatically inherited.

## 10. Official Documentation for Reference

The links below apply to **Bitbucket Cloud**; instructions for Bitbucket Data Center/Server do not apply by default.

- [Join or create a workspace — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/)
- [Organize workspace members into groups — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/)
- [Create a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/)
- [Configure project permissions for users and groups — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/)
- [Configure project settings — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-settings/)
- [Configure a project's branch restrictions — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/)
- [Add default reviewers to a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/add-default-reviewers-to-a-project/)
- [Set up a merge strategy for a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/set-up-a-merge-strategy-for-a-project/)
- [Add repositories to a project — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/add-repositories-to-a-project/)
- [Grant repository access to users and groups — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/grant-repository-access-to-users-and-groups/)
- [Variables and secrets — Atlassian](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
