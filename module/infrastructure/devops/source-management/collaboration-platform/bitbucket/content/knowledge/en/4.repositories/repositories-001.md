# Creating a public or private repository in Bitbucket Cloud

A **repository** (source code repository) is where Bitbucket Cloud stores Git code, commit history, branches, pull requests, and collaboration settings. When creating a repository, you must choose a **workspace**, a **project**, a repository name, and especially its **public or private visibility**. This decision directly affects who can view, clone, fork, and participate in code development.

This lesson belongs to the **Repositories** topic of the **COLLABORATION_BITBUCKET** module. The context is a team using Bitbucket to manage Git repositories, permissions, branches, pull requests, code reviews, merge checks, and later potentially integrate Bitbucket Pipelines, webhooks, or runners for software delivery. This lesson focuses on **initializing a repository in Bitbucket Cloud**, connecting source code, and verifying initial access permissions.

> **Scope:** The steps describe the Bitbucket **Cloud** interface and do not apply verbatim to Bitbucket Data Center. Button names or menu locations may vary depending on the UI; rely on the corresponding functional labels if the layout differs.

## 1. What will you be able to do after this lesson?

- Choose **public** or **private** appropriately based on sharing and security needs.
- Create a repository in the appropriate workspace and project, and name it so it is easy to find and identify.
- Know when to initialize with a `README` and when to create an empty repository to push existing local Git history.
- Clone a new repository or connect an existing local Git repository to Bitbucket using `origin`.
- Verify the clone URL, visibility level, and **Read / Write / Admin** permissions.
- Identify common errors caused by missing repository creation permissions, incorrect credentials, or accidentally making source code public.

## 2. How do public and private differ?

| Criterion | **Private** repository | **Public** repository |
| --- | --- | --- |
| Who can view the code? | Users/groups with appropriate access permissions. | Anyone who can access the public repository, including unauthenticated users. |
| Who can clone? | Users granted Read permission or higher with proper authentication. | Anyone can clone the public code. |
| Who can push or modify content? | Users with appropriate Write permission, subject to branch restrictions. | Still requires appropriate Write permission; **public does not mean anyone can push**. |
| Forking | Can be restricted via settings for private repositories. | Others can fork a public repository. |
| Common use cases | Internal product code, client projects, deployment configurations, unreleased code. | Open-source libraries, approved learning examples, public technical documentation. |
| Notable risks | Misconfigured permissions or accidentally switching to public exposes content. | Files and history may already be copied/forked, making it hard to revoke even if switched back to private later. |

**Selection rule:** Until it is confirmed that the code may be made public, create the repository as **private**. Only choose public if the content, Git history, license, and organizational policy all allow sharing.

### Differences in privacy across workspace, project, and repository

- A **Workspace** is where you manage groups of people and projects/repositories. You should not infer whether a repository is public or private solely from the workspace's visibility.
- A **Project** groups multiple repositories. In Bitbucket Cloud, a **private project can only contain private repositories**; a public project can contain both public and private repositories.
- A **Repository** has its own visibility setting, but it must still comply with project and workspace restrictions. For example, if a workspace enables a policy enforcing private content, members cannot arbitrarily create public repositories; some controls like this depend on the service plan.

Example: The `CUSTOMER` project is set to **private** to keep client project code confidential. Even if you want to create `customer-api` as public, you must first resolve the policy conflict with an administrator; you should **not** try to bypass the restriction by moving the code to a personal workspace.

## 3. Preparation before creation

**You will need:**

1. An **Atlassian account** that can log in to Bitbucket Cloud at [bitbucket.org](https://bitbucket.org/).
2. A **target workspace** managed by the team and a **project** to place the repository in. If no project exists yet, someone with appropriate permissions can create a new project from the UI.
3. **Permission to create repositories in the project**. In Bitbucket Cloud's permission model, `Create` or `Admin` permission at the project level allows creating repositories; having only `Read` or `Write` does not guarantee creation permission. If you do not see the create button or are denied, ask an administrator to check project permissions.
4. A **visibility decision**: public or private, based on the purpose and code-sharing approval.
5. If working from the command line: **Git** installed and an appropriate authentication method prepared for HTTPS or SSH.

Running example (illustrative names only, not real resources):

| Attribute | Example |
| --- | --- |
| Workspace | `acme-engineering` |
| Project | `PORTAL` – Service Portal |
| Private repository | `portal-api` |
| Public repository | `portal-examples` |
| URL format | `https://bitbucket.org/acme-engineering/portal-api` |

Cloud repository URLs typically follow the format `https://bitbucket.org/<workspace-id>/<repository-slug>`; **the project is not part of the clone path**. The repository display name and the `repository-slug` in the URL may not be completely identical: Bitbucket normalizes certain characters, such as converting uppercase letters in the URL to lowercase. Use short, clear, consistent names; verify the generated URL before sharing it with teammates.

## 4. Creating a repository via the Bitbucket Cloud UI

You can use the same workflow for both public and private; the main difference is in the **Access level** selection step.

### Step 1 — Open the create repository form

1. Log in to Bitbucket Cloud.
2. Select **Create → Repository**. If the UI places this action on the project page or repository list, select the corresponding create repository option.
3. Verify that the current account is accessing the right organization to avoid creating a company project repo in a personal workspace.

### Step 2 — Select the workspace and project

1. In the **Workspace** field, select `acme-engineering` (or your assigned workspace).
2. In the **Project** field, select `PORTAL`.
3. If no project exists yet, select **Create new project** when that option is available and you have permission; otherwise, ask an administrator to create it or grant access.

**Why does this matter?** The workspace defines the resource management boundary. The project helps members find the right repository for a product and can serve as the scope for applying shared permissions.

### Step 3 — Name the repository

Enter the **Repository name**, for example:

- `portal-api` for an internal API;
- `portal-examples` for an example suite approved for public release.

Avoid names containing confidential data or unnecessary client information. The repository name is typically converted into a `slug` in the URL; do not assume spaces, special characters, or uppercase letters will be preserved in the URL.

### Step 4 — Choose private or public

In the **Access level / Repository access** section (wording may vary by UI):

- **Create private:** Keep the **Private** / **This is a private repository** option enabled or checked. Appropriate for `portal-api`.
- **Create public:** Select **Public** or uncheck **This is a private repository**. Only do this after confirming that the code and history may be shared publicly; appropriate for `portal-examples` if the content is approved.

If you cannot select public, check whether the project is private or whether the workspace enforces a policy prohibiting public content. Do not treat a locked option as a UI bug.

### Step 5 — Decide whether to create an initial README

The **Include a README?** field lets Bitbucket initialize content in the repository:

| Starting point | What to choose? | Reason |
| --- | --- | --- |
| Starting a new project from scratch with no local Git yet | **Yes / Include README** (if desired) | The repository is initialized with a README; easy to clone and add code. |
| Already have a local Git repository with commits | **No / Do not create a README** | Keeps the remote empty, making it easy to push existing history without resolving two separate initial histories. |
| Have a source code folder without `git init` yet | Usually choose **No** if you will initialize Git in that folder | Avoids creating an initial commit on the remote before pushing local commits. |

You can add `README.md` later using Git; choosing **No** does not mean the repository will permanently lack a README. If a version control system selector appears, use **Git** for this practice exercise.

### Step 6 — Create and verify

1. Review **Workspace**, **Project**, **Repository name**, **Access level**, and **README**.
2. Click **Create** or **Create repository**.
3. Open the newly created repository page and check the **Source** section and the **Clone** button.
4. Confirm that the repository is in the expected project and private/public mode. You can go to **… → Settings → Repository details** to verify **Access level**.
5. Copy the **Clone URL** from the **Clone** button to use with Git; do not manually assemble the URL if you are unsure of the `slug`.

### Quick decision diagram

```mermaid
flowchart TD
    A["Preparing to create repository"] --> B{"Are code and history approved for public sharing?"}
    B -->|"Not yet / No"| C["Choose PRIVATE"]
    B -->|"Yes, approved"| D{"Do project/workspace allow public?"}
    D -->|"No"| C
    D -->|"Yes"| E["Choose PUBLIC"]
    C --> F{"Already have local Git code?"}
    E --> F
    F -->|"Yes"| G["Do not create README on remote"]
    F -->|"No"| H["May create initial README"]
    G --> I["Create → verify → connect Git"]
    H --> I
```

## 5. After creation: adding source code to the repository

A repository created on Bitbucket is a **remote repository**. To edit files and save Git history from your machine, you need to **clone** it or connect a local Git directory to that remote.

### Case A — New project with a README already created on Bitbucket

Open the repository, select **Clone**, and copy the HTTPS or SSH command provided by Bitbucket. Example using HTTPS:

```bash
git clone https://bitbucket.org/acme-engineering/portal-examples.git
cd portal-examples

# After creating/editing project files:
git status
git add .
git commit -m "docs: add first example"
git push
```

`git clone` creates a working directory and sets up the `origin` remote. If a default branch with an upstream is cloned, `git push` pushes commits to the tracked branch. Push permissions are still governed by Bitbucket and branch protection rules. In a team project, it is usually better to create a **feature branch** and a pull request instead of editing the main branch directly:

```bash
git switch -c docs/add-first-example
# Add or edit files; then:
git add .
git commit -m "docs: add first example"
git push -u origin docs/add-first-example
```

After pushing, you can open a pull request on Bitbucket for teammates to review according to team policy.

### Case B — Existing local Git repository, keeping history intact

When creating the repository in the UI, choose **not to create a README** so the remote remains empty. From the local Git directory that already has at least one commit:

```bash
cd portal-api
git status
git branch --show-current
git remote -v
```

If there is no remote named `origin` yet, add the actual clone URL provided by Bitbucket:

```bash
git remote add origin https://bitbucket.org/acme-engineering/portal-api.git
```

Assuming the local branch is named `main`:

```bash
git push -u origin main
```

**Condition:** `main` must be the actual local branch name. If `git branch --show-current` returns another name, replace `main` with that name. If `origin` already exists, **do not add a duplicate**; check `git remote -v` and only update the URL with `git remote set-url origin <clone-url>` after confirming it is the right remote to change.

If you want a `main` branch while local is using another name and has not been pushed yet, you can rename the branch with `git branch -M main` before pushing, after checking team conventions.

### Case C — Existing source code folder not yet using Git

Create an **empty** repository on Bitbucket without initializing a README on the remote. Inside the source code folder:

```bash
cd portal-api
git init -b main
# Create and review .gitignore before adding files
git add .
git status
git commit -m "chore: initial commit"
git remote add origin https://bitbucket.org/acme-engineering/portal-api.git
git push -u origin main
```

`git init -b main` requires a Git version that supports the `-b` option. On older Git versions, run `git init` and then `git branch -M main` after creating a commit. All URLs and paths in the examples are illustrative; use your actual repository and directory.

**Before running `git add .`:** carefully check `.gitignore`, files containing secrets, personal data, build directories, and unapproved code. Never commit API keys, passwords, private SSH keys, real `.env` files, or tokens into a repository — even a private one.

### Notes on Git authentication

To clone/push a private repository, or to push to a public repository, proper authentication is required:

- **HTTPS:** you can use Git Credential Manager or an **API token** with the required permission scopes. For Git over HTTPS, an account typically needs a token with Git/repository read permission; pushing requires the corresponding write permission.
- **SSH:** add your **public** SSH key to Bitbucket and use the clone URL in the format `git@bitbucket.org:workspace/repository.git` as instructed in the UI.
- **Never** embed a token in a Git URL and then commit it, screenshot it, paste it into an issue, or send it to teammates. Do not use your Atlassian account password as a Git HTTPS password.

Bitbucket Cloud has transitioned to API tokens for Git HTTPS authentication; do not build new workflows on legacy **app passwords**. Authentication mechanisms can change, so refer to current Atlassian documentation if you encounter errors.

## 6. Granting permissions for collaboration after creation

Visibility is one part; **action permissions** are the other. In Bitbucket Cloud, repository permissions typically have three basic levels:

| Permission | Main capabilities | Typical assignment |
| --- | --- | --- |
| **Read** | View and clone private repositories when permitted; cannot push code. | People who need to reference or inspect code. |
| **Write** | Read and contribute code by pushing, within branch rule limits. | Developers directly implementing features. |
| **Admin** | Administer repository configuration and permissions; can perform sensitive administrative actions. | People responsible for managing the repository. |

Permissions at the **project** level can be inherited by repositories (for example Read, Write, Create, Admin); effective permissions must be verified against user groups and current configuration.

Example for a **private** `portal-api`:

1. The `backend-dev` group needs appropriate permissions to clone and push feature branches.
2. The `qa-review` group may only need Read permission to inspect code and comment as permitted.
3. Administrators configure branch restrictions and **merge checks** so pull requests are reviewed/verified before merging.

For a **public** `portal-examples`, anyone can read and clone the public code, but **does not automatically have permission to push** to the origin repository. External contributors can fork and propose changes through the pull request workflow if configuration and collaboration policy allow.

**Where to check?** Go to the repository's **… → Settings**, look for access permissions or user/group management sections; if permissions are granted at the project level, also check **Project settings → Project permissions**. Exact locations depend on the UI and the logged-in user's permissions.

## 7. Can you switch between public and private after creation?

Bitbucket Cloud allows changing repository visibility **when administrative permissions and higher-level policies permit**:

1. Open the repository to adjust.
2. Select **More actions (…) → Settings**.
3. Under **Repository details**, find **Access level / This is a private repository**.
4. Enable the private option to restrict viewers or disable it to make it public, if the action is allowed.
5. Select **Save repository details** and verify.

**Warning about public:** Switching a repository from private to public can expose content present in **Git history**, not just the current versions of files. Switching back to private afterward **does not revoke** clones/forks others have already created and does not guarantee deletion of downloaded copies. If an exposed secret is discovered, you must **revoke/rotate the secret**, investigate the scope of exposure, and remediate Git history following security procedures; merely switching back to private is not enough.

If the project is **private**, you cannot simply switch a repository inside that project to public. Ask an administrator to review the request and policy; avoid changing projects or workspaces just to bypass security controls.

## 8. Post-creation repository verification checklist

After completion, verify in the following order:

- [ ] **Workspace:** The repo belongs to the right team/organization workspace, not accidentally created in a personal workspace.
- [ ] **Project:** The repo is in the appropriate project so the team can easily find it and manage permissions.
- [ ] **Name and URL:** The slug is accurate, not duplicated or easily confused with another repository.
- [ ] **Public/private:** Set correctly; if public, the content, history, accompanying assets, and publication rights have been reviewed.
- [ ] **README:** Initialization choice matches whether local Git already exists.
- [ ] **Git remote:** `git remote -v` points to the expected repository; cloning or pushing works according to permissions.
- [ ] **Permissions:** People who need access have appropriate Read/Write permissions; Admin access is reasonably limited.
- [ ] **Change protection:** The main branch has branch/review/merge check policies aligned with team workflow.
- [ ] **Secrets:** No passwords, tokens, private keys, client data, or sensitive configuration files in commits.
- [ ] **Next development steps:** The team agrees on the default branch, pull requests, and reviews, and can set up Bitbucket Pipelines, webhooks, and runners once the repo structure is stable.

## 9. Common errors and troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cannot see **Create repository** or cannot select project | Missing permission to create repos in the project or in the wrong workspace. | Verify the target project and **Create/Admin** permissions with an administrator. |
| **Public** option is locked | Private project or workspace policy prohibiting public repos. | Check policy with an administrator; keep private if publication is not approved. |
| Repository name looks different from URL | Bitbucket normalizes the name into a repository slug. | Use the URL from the **Clone** button; avoid typing it manually. |
| `remote origin already exists` | Local repo already has a remote named `origin`. | Run `git remote -v` and verify before using `git remote set-url`. |
| Push fails with `non-fast-forward`, unrelated histories | Remote already has an initial commit (e.g., README), local has a separate Git history. | If creating a new repo, choose **No README**. If already created, inspect commits and plan how to integrate histories; do not blindly use `--force`. |
| Cloning/pushing private repo fails with `403`, `401`, or auth error | Wrong account, missing permissions, SSH key not configured, or API token lacks scopes. | Check URL, workspace membership, Read/Write permissions, credentials, or SSH key/token. |
| Push to main branch is rejected while pushing other branches succeeds | Branch restrictions or review/merge requirements. | Work on a feature branch and open a pull request; check branch policies. |
| External users can view a repo intended to be private | Repository is actually public or permissions changed unexpectedly. | Immediately check Access level, administrators, and exposure scope; rotate secrets if any. |

## 10. Hands-on lab: create one private repo and one public repo

**Scenario:** Your team develops an internal application while also wanting to share a set of Git examples containing no production code.

### Part A — Private repository

1. Go to an authorized practice workspace and project.
2. Create a repository named `practice-internal-api` in **private** mode.
3. If you do not have local code yet, initialize with a README; clone it and edit the README on a feature branch.
4. Commit, push the branch, and create a test pull request according to your current permissions.
5. Confirm that an **unauthorized** user cannot view the private code (verify using a legitimate test account permitted by your organization; never ask anyone else for their login credentials).

### Part B — Public repository

1. Perform this part only if your organization/instructor permits creating public content.
2. Create `practice-public-examples` in a **project that allows public repositories**.
3. Add only a README, Git examples, or dummy data; do not include any unapproved real files, images, or data.
4. Verify that the repository page can be viewed publicly when logged out, while confirming that public viewers **cannot push** code directly to the origin repository.
5. Check **Settings → Repository details** to confirm its status.

If the learning environment prohibits public repositories, use **a private repo** and document on paper the steps and impact of switching to public. Do not change permissions outside policy.

### Self-check questions

1. Why should a repository default to private for a project not yet approved for sharing?
2. If source code already has local Git with its own commits, why should you usually choose **No README** when creating the remote?
3. When a repository is public, can a stranger push code directly to the main branch?
4. Why can a repository inside a **private project** not arbitrarily be switched to public?
5. When `git push` reports an authentication error, which components should you check?
6. Does switching a repo from public back to private guarantee revocation of all downloaded copies? Why or why not?

**Answer hints:** (1) Reduces the risk of code exposure; (2) avoids separate initial commits/histories on remote and local; (3) no, write permission is still required and branch rules still apply; (4) due to project-level restriction policies; (5) remote URL, identity, repository permissions, token/SSH/Git Credential Manager; (6) no, existing clones/forks exist outside the repository's control.

## 11. Official references

- [Atlassian — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/): fields on the create repository form.
- [Atlassian — Create a project](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/): relationship between private/public projects and repositories.
- [Atlassian — Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/): project-level Read, Write, Create, Admin permissions.
- [Atlassian — Set repository privacy and forking options](https://support.atlassian.com/bitbucket-cloud/docs/set-repository-privacy-and-forking-options/): changing visibility and forking restrictions.
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): obtaining HTTPS/SSH clone commands.
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): Git authentication using API tokens and required scopes.

## Summary

Creating a repository in Bitbucket Cloud is the foundational step for a team to develop on Git under proper control. You select the right **workspace**, **project**, **name**, **public/private level**, **README**, and **method for importing code into the repository**. After creation, you also need to verify **access permissions** and branch protection; these settings determine how the team executes pull requests, code reviews, merge checks, and CI/CD integrations in upcoming lessons. **Public is a decision to publish source code; private is a decision to restrict viewers.** Both require proper permission governance and security practices.
