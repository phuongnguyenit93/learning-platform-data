# Pushing existing local source code to Bitbucket

## 1. Objectives and scope

A project often starts on a personal machine: it already has source code, documentation, and local test configurations, but lacks a shared location for teammates to collaborate. Pushing code to **Bitbucket Cloud** enables the team to use a Git repository within a workspace, manage member permissions, develop using branches, open pull requests (PRs), conduct code reviews, and later integrate Bitbucket Pipelines, webhooks, or runners for controlled testing and delivery.

This lesson belongs to the **Repositories** chapter and focuses on **pushing a project located on your machine to a Bitbucket Cloud repository**. After completing it, you will be able to:

- Determine whether a project is already managed by Git or is simply a directory of files.
- Create an empty Bitbucket Cloud repository in the right workspace, project, and privacy mode.
- Prepare files to track, `.gitignore`, commit identity, and Git authentication methods.
- Push code to the remote using `git init`/`git add`/`git commit`/`git remote`/`git push` according to each scenario.
- Preserve existing Git history, handle remotes other than `origin`, and avoid overwriting existing content.
- Verify results on Bitbucket, outline next collaboration steps, and resolve common errors.

> **Version scope:** These instructions apply to **Bitbucket Cloud** at `https://bitbucket.org`, using the Git CLI. Bitbucket Data Center differs in UI and authentication management. Buttons in Cloud may change names or locations across versions.

## 2. Choosing the right workflow before starting

From the root directory of your project, run:

```bash
git --version
git status
```

If `git status` returns `fatal: not a git repository`, the directory is not yet managed by Git; choose **Case A**. If Git displays a branch and file statuses, the project is already a Git repository; choose **Case B**.

| Situation | Appropriate approach | What to protect |
| --- | --- | --- |
| **A. Only source files exist, no `.git` yet** | Create an **empty** repo on Bitbucket; initialize Git locally, inspect files, create the first commit, and push. | Do not put secrets, build outputs, or personal data into the first commit. |
| **B. Local project is already a Git repository** | Create an **empty** repo on Bitbucket; preserve existing history, add a new remote or configure the appropriate remote, and push branches. | Do not erase history or unintentionally overwrite an old remote. |
| **C. Bitbucket repo already has commits/README** | Inspect and coordinate integration with remote history; you can clone the remote and add files on a working branch to open a PR. | Avoid force-pushing or forcing a merge of two unrelated histories. |

Decision diagram:

```mermaid
flowchart TD
    A["Project on local machine"] --> B{"Does git status recognize a repo?"}
    B -- "No" --> C["A: Check .gitignore, git init, commit"]
    B -- "Yes" --> D["B: Check branches, commits, remotes"]
    C --> E{"Does Bitbucket repository already have commits?"}
    D --> E
    E -- "No: empty repo" --> F["Connect remote and push"]
    E -- "Yes: repo has history" --> G["Inspect history, choose safe integration method"]
    F --> H["Verify Source / Commits / Branches"]
    G --> H
```

**Note:** `git init` does not upload code to the Internet; `git commit` only records history locally; `git push` is what sends commits to Bitbucket. `git clone` is appropriate when you want to fetch an existing repo from Bitbucket to your machine, whereas this lesson starts from **code already on your machine**.

## 3. Preparing access permissions and the Bitbucket Cloud repository

### 3.1. Minimum prerequisites

You need a working Git CLI, an Atlassian account with access to Bitbucket Cloud, and permission to **create a repository** in the selected workspace—or an empty repository pre-created by an administrator. To push, the account needs appropriate write permission and must not be blocked by branch restrictions. If you lack permissions, ask a workspace/repository administrator for assistance.

In addition, you should identify:

- The team's **Workspace ID** and **repository slug**.
- Whether the repository will be **Private** or **Public**; company source code normally requires Private unless approved for public release.
- The **Project** the repository will belong to (projects in Bitbucket are used to organize repositories).
- The intended main branch name, e.g., `main`; do not assume every project uses `main`.
- Whether branch restrictions, review policies, or CI/CD rules apply to the initial code import.

### 3.2. Creating an **empty** repository

1. Log in to [Bitbucket Cloud](https://bitbucket.org/) and select **Create → Repository**.
2. Choose the right **Workspace** and **Project** per team requirements.
3. Enter the **Repository name**; Bitbucket uses the corresponding name/slug in the repo URL.
4. Select **Git** if the UI offers a version control system choice.
5. Keep the repository **Private**, unless the team has agreed to publish the code.
6. Under **Include a README?**, select **No** because the project already has files locally and the goal is to push local history to an **empty remote**.
7. Click **Create**. Verify that the new repository's Source page has no commits yet.

> **Why choose No for README?** Creating a README directly on Bitbucket gives the remote an initial commit. Pushing an independent local history may then be rejected because the two sides share no common ancestor. For a new repo meant to import local code, creating an empty remote is simpler and safer.

### 3.3. Obtaining the exact remote URL

From the newly created repository, select **Clone** to view the SSH or HTTPS address. Hypothetical example:

```text
SSH:   git@bitbucket.org:team-example/sample-app.git
HTTPS: https://bitbucket.org/team-example/sample-app.git
```

In this example, `team-example` is the **workspace ID**, and `sample-app` is the **repository slug**. Replace these with your actual Bitbucket values; do not copy the example URL verbatim.

### 3.4. Git authentication: SSH or HTTPS

| Method | Preparation | Notes |
| --- | --- | --- |
| **SSH** | Create/have a personal SSH key, add the **public key** to your Bitbucket account or use another configuration permitted by your organization. | Use the SSH URL from the Clone button; never share your private key. |
| **HTTPS** | Use Git Credential Manager or a Bitbucket API token with appropriate permission scopes. | Let the credential manager store the token securely; avoid putting the token in the URL. |

For **API tokens** used with Git over HTTPS, Atlassian specifies the **`read:repository:bitbucket`** scope to read/clone and adding **`write:repository:bitbucket`** to push. When Git prompts for an HTTPS password, enter the **API token**, using your case-sensitive Bitbucket username when prompted. Legacy Bitbucket **app passwords** are deprecated as of **June 9, 2026**; do not build new workflows around them.

For a URL containing a Bitbucket username, a safer format than embedding a token is:

```text
https://<bitbucket-username>@bitbucket.org/<workspace-id>/<repository-slug>.git
```

Use only your account's exact username and enter the API token via prompt or credential manager when that method applies. **Do not write** `https://username:token@...` into commands, notes, configuration files, or screenshots.

References: [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/), [Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/), and [Change the remote URL](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/).

## 4. Inspecting the project and filtering files before the first push

This is the most important security step when pushing code to a new repository. Before running `git add`, review the project root directory, environment configurations, and sensitive files.

| Should be tracked in Git | Usually should NOT be tracked in Git |
| --- | --- |
| Source code, template config files without secrets | `.env` containing real API keys or passwords |
| `README.md`, setup guides, architecture docs | Private keys, certificate keys, access tokens |
| Lockfiles required for reproducible builds (per project standards) | `node_modules/`, `dist/`, caches, logs, compiled binaries |
| Tests, lint configs, and CI configs without secrets | Sensitive database dumps, client data, personal files |

### 4.1. Preparing `.gitignore`

In the project directory, open or create `.gitignore` if it does not exist. Example for a Node.js project (template only; adjust to your actual tech stack):

```gitignore
# Installed or auto-generated assets
node_modules/
dist/
coverage/
*.log

# Environment secrets; commit only the template
.env
.env.*
!.env.example

# Machine-specific files
.DS_Store
Thumbs.db
```

`.gitignore` tells Git to ignore **untracked** files; it **does not automatically remove** files already present in previous commit history. If you suspect secrets were already committed, rotate/revoke the credentials and clean the history following your team's security procedure before pushing.

### 4.2. Reviewing before committing

Useful commands:

```bash
git status --short
git diff --stat
git diff --check
```

For a project **not yet initialized with Git**, run these commands **after** `git init`; note that `git diff` alone does not display the contents of *untracked* files. After staging, use `git diff --cached` to inspect what is about to enter the commit. The goal is not to upload every file in the directory to Git, but to upload **the right documentation, source code, and non-sensitive configurations**.

If there are images, videos, datasets, or large binaries that need version control, consider **Git LFS** in accordance with Bitbucket's storage limits; do not treat Git LFS as a way to protect confidential data. [Learn about Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/use-git-lfs-with-bitbucket/).

## 5. Case A — Source code exists only locally, no Git yet

Suppose the project resides in the `sample-app` folder and you have created the **empty repository** `team-example/sample-app` on Bitbucket.

### Step 1: Open a terminal in the root directory

```bash
cd sample-app
git init
git status
```

The `git init` command creates the hidden `.git` directory where Git manages metadata and version history. Your current application files **are not automatically committed yet**.

### Step 2: Configure commit author identity

Check:

```bash
git config user.name
git config user.email
```

If not set properly, set the team-approved name/email for the **current repo**:

```bash
git config user.name "Nguyen Van An"
git config user.email "an@example.com"
```

This is Git commit author metadata; it is not your Bitbucket login username or password. You do not have to pass `--global` if you only want it to apply to this project.

### Step 3: Stage files after removing inappropriate data

Create/verify `.gitignore`, then run:

```bash
git add .
git status
git diff --cached --stat
git diff --cached --check
git diff --cached
```

**Stop if** the staged list contains a real `.env`, credentials, oversized binaries, or unrelated changes. Unstage those files and adjust `.gitignore` before continuing. `git add .` is only appropriate once you have inspected all content.

### Step 4: Create the first commit and standardize on the `main` branch

```bash
git commit -m "chore: import existing project"
git branch -M main
git log -1 --oneline
git status
```

In this workflow, `git branch -M main` names the current local branch `main` after the first commit exists. Only do this when **no one else depends on the branch yet**; for a newly `git init`'d local repo, this branch rename is appropriate. If your team uses `master` or another name, use that name consistently.

### Step 5: Connect the Bitbucket repository

```bash
git remote add origin git@bitbucket.org:team-example/sample-app.git
git remote -v
```

If using HTTPS, replace the SSH address with the HTTPS URL from Bitbucket without embedding a token in the URL. The output of `git remote -v` must point to the **exact workspace and repository** you intend to import into.

### Step 6: Push the first commit

```bash
git push -u origin main
```

`-u` sets the upstream for the local branch: in future sessions, while on that branch, you can normally run `git push` and `git pull` against the linked remote. If Bitbucket's default branch is named differently, coordinate with an administrator to set the target branch consistently after pushing.

### Step 7: Verify on Bitbucket

Go to the `team-example/sample-app` repo, open **Source** to inspect `README.md`, source code, and pushed directories. Open **Commits** to find the `chore: import existing project` commit; open **Branches** to confirm the `main` branch is present. Double-check that secret files, build folders, or personal data **do not** appear.

Note: A successful push creates a stored copy on the remote; it does not mean the files have been built, deployed, or run successfully. Quality checks and delivery pipelines must be configured separately.

## 6. Case B — Local project already has Git and commit history

This case is common when a project was developed independently, already has many commits, or uses a Git remote on another platform. **The goal is to preserve history**—do not re-run `git init` or delete the `.git` directory.

### Step 1: Determine current state

```bash
cd sample-app
git status
git branch --show-current
git log -5 --oneline
git remote -v
```

Inspect the output before choosing the remote configuration:

- If `git remote -v` **shows no** remotes, you can set Bitbucket as `origin`.
- If `origin` already points elsewhere (e.g., GitHub, GitLab, or an internal server), do not overwrite it automatically. Use a remote named `bitbucket` to preserve the existing remote.
- If `origin` already points to the intended Bitbucket repo, simply verify permissions and push.
- If there are uncommitted files, resolve and review them before importing; **pushing only sends commits**, not uncommitted changes.

### Step 2: Add only the appropriate remote

**If the repo has no remote yet:**

```bash
git remote add origin git@bitbucket.org:team-example/sample-app.git
git remote -v
```

**If the repo already has another `origin` and you want to keep the old remote:**

```bash
git remote add bitbucket git@bitbucket.org:team-example/sample-app.git
git remote -v
```

The second example creates two independent targets: `origin` still serves the old system, while `bitbucket` serves Bitbucket Cloud. When the team later decides to switch completely to Bitbucket as the primary source, agree on the cutover timing and update upstream configuration accordingly; do not silently swap remotes mid-stream.

### Step 3: Verify branches to push

```bash
git branch --show-current
git branch --list
git status
```

Suppose the current branch is `main`, it is clean, and the commits are ready to share. If your active branch is `master` or another name, **use the actual branch name** when pushing; do not rename a branch that teammates are already tracking without agreement.

### Step 4: Push while preserving commit history

If Bitbucket is configured as `origin`:

```bash
git push -u origin main
```

If you added a new remote named `bitbucket`, you can push without **changing the current upstream**:

```bash
git push bitbucket main
```

For repositories with multiple branches or tags, determine which ones are approved for migration. For example, push only specific required branches and tags:

```bash
git push bitbucket feature/onboarding
git push bitbucket v1.0.0
```

Run those commands only if the `feature/onboarding` branch or `v1.0.0` tag **actually exists** in the local repo. When performing a **full repository migration**, you might need `git push <remote> --all` and `git push <remote> --tags`; this sends substantial history to Bitbucket, so audit old branches/tags and check for secrets in history beforehand. Do not use `git push --mirror` against a target repository that already contains data without an approved migration plan: `--mirror` can overwrite/delete refs on the remote.

### Step 5: Verify history and branches

Check on Bitbucket:

- Application files appear under the **Source** tab on the branch you just pushed.
- The **Commits** tab contains the old commit chain, not just the latest commit.
- The **Branches** tab lists the intended shared branches.
- Important tags, if pushed, appear in the tag management view.

If you want the newly pushed branch to become the repo's **default branch**, someone with permission to edit repo settings must update the branch in Bitbucket. Do not assume `git push -u ... main` always changes the default branch on a remote that already has history.

## 7. Case C — Bitbucket already has a README or prior commits

During repo creation, you may have opted to initialize `README.md`, `.gitignore`, or a teammate may have pushed a commit. Local and remote can then have **two independent histories**, causing `git push` to fail with `non-fast-forward`.

### 7.1. Investigate the cause instead of force-pushing

For example, when local already has remote `origin`:

```bash
git remote -v
git ls-remote --heads origin
git fetch origin
git branch -a
```

`git ls-remote --heads origin` lists the branches advertised by the remote. If `refs/heads/main` or another branch appears, the repo is not empty. `git fetch origin` downloads history metadata from the remote without **automatically merging** it into your local branch.

**Do not** solve this with `git push --force`. That command can replace teammates' branch pointers, making commits on the remote hard to reach.

### 7.2. Safe approach for a project without Git yet: start from the remote

If the remote already has history and local code is **not yet** managed by Git, you can:

1. Clone the Bitbucket repo into **a separate new directory**, keeping the original source directory untouched.
2. From the original source directory, copy the files you want to upload into the clone; **do not copy any `.git` directory**, secrets, or build outputs.
3. Create a dedicated branch in the clone (if the repo has a default branch and permissions allow).
4. Stage, commit, push the branch, and open a PR to bring the code into the main branch following team workflow.

Example:

```bash
git clone git@bitbucket.org:team-example/sample-app.git sample-app-bitbucket
cd sample-app-bitbucket
git switch -c import/existing-code
# Copy reviewed files from the old project folder here using your file manager
git status
git add .
git diff --cached --stat
git commit -m "chore: import existing local project"
git push -u origin import/existing-code
```

Then open a PR from `import/existing-code` to the default branch, inspect the diff, and request review. If the remote only had an initial README, this approach preserves the README history and builds new commits on top of the remote history. Handle colliding filenames (such as `README.md`) intentionally before committing.

### 7.3. Local project already has Git and remote has a different history

Never copy the local repo's `.git` folder into the clone. If you need to preserve both local history **and** remote history, this is a problem of combining two histories that may not share a common ancestor; confirm the approach with the repository manager. You can choose an empty target repo to transfer the full history intact, or design a reviewed integration workflow (using Git merge/rebase/cherry-pick where truly appropriate).

Avoid using `--allow-unrelated-histories`, `reset --hard`, or `push --force` as automatic error fixes. They are no substitute for deciding which history is the source of truth.

## 8. Common errors when pushing code to Bitbucket

| Symptom | Possible cause | Safe resolution |
| --- | --- | --- |
| `fatal: not a git repository` | In the wrong directory or `git init` hasn't been run. | Verify the root directory; only run `git init` for Case A. |
| `remote origin already exists` | Local repo already has a remote named `origin`. | Run `git remote -v`; keep the old remote and add `bitbucket`, or change the URL once agreed. |
| `Permission denied (publickey)` | Wrong SSH key or account rejects the key. | Verify registered public key, SSH agent, and repo permissions; never share private keys. |
| `Authentication failed` over HTTPS | Wrong username/token, expired token, or missing scope. | Use an API token with appropriate repo read/write scopes and a credential manager per org guidelines. |
| `Repository not found` | Wrong slug/workspace in URL or account lacks view permissions. | Copy the URL from **Clone**, verify workspace, repo name, and access rights. |
| `src refspec main does not match any` | No initial commit yet or actual branch is not `main`. | Check `git log -1` and `git branch --show-current`; create a commit or use the actual branch name. |
| `non-fast-forward` or `fetch first` | Remote already has commits not present locally. | Run `git fetch`, compare histories, and choose the right integration path; do not force-push. |
| Push rejected by branch restriction | Missing permissions, protected branch, or mandatory review policy. | Request permissions or push a separate branch and open a PR if possible. |
| `nothing to commit` | Files unchanged, excluded by `.gitignore`, or already committed. | Check `git status`, `git check-ignore -v <file>`, and confirm your working directory. |
| Push too large or fails due to size | Repo/commit contains binaries, build outputs, or huge history. | Audit files, consider Git LFS and history remediation per team workflow. |
| Files do not appear in the UI even though push succeeded | Viewing a different branch or pushed to another remote. | Check `git remote -v`, `git branch --show-current`, and the branch selector in Source. |

### If you discover a secret was already committed

Do not assume adding `.env` to `.gitignore` afterward solves the problem: sensitive content may still exist in older commits. Stop sharing, report via internal security procedures, **revoke or rotate exposed keys/tokens**, and coordinate with administrators to rewrite Git history and update remote copies. For Public repositories, assume anything ever pushed may already have been accessed.

## 9. Verifying the final result

After pushing, run read-only status commands in the local repo:

```bash
git status
git log -1 --oneline
git remote -v
git branch -vv
```

With `origin` and branch `main` configured as in Case A, you can verify the remote:

```bash
git ls-remote --heads origin main
```

The expected result is that the remote displays the `main` branch with the matching commit hash, and Bitbucket shows the source code/commits. `git status` should be clean if no modified files remain. When tracking upstreams, `git branch -vv` shows which remote each local branch tracks; if you only ran `git push bitbucket main` without setting an upstream, tracking info may still point to the old remote, which is a valid intentional state.

In the Bitbucket UI, also verify:

1. The repo is in the **right workspace and project**; name/slug are accurate.
2. **Private/Public** access aligns with policy and only needed members are invited.
3. The **Source** tab shows required files and no data that should not be shared.
4. The **Commits** tab shows the intended history; **Branches** shows the pushed branches.
5. The default branch is properly set by an administrator; PR/merge checks, Pipelines, or webhooks can be added afterward according to team workflow.

## 10. After importing code: moving to controlled collaboration

Having your first repository appear on Bitbucket is just the starting point for teamwork. Instead of pushing directly to the default branch for every change, adopt the basic cycle:

```mermaid
flowchart LR
    A["main has code"] --> B["Create feature branch"]
    B --> C["Edit + test + commit"]
    C --> D["Push branch"]
    D --> E["Open pull request"]
    E --> F["Review + merge checks + Pipelines if configured"]
    F --> G["Merge into main"]
```

Example after syncing the `main` branch:

```bash
git switch main
git pull --ff-only origin main
git switch -c docs/add-setup-guide
# Edit file in editor
git add README.md
git commit -m "docs: add setup guide"
git push -u origin docs/add-setup-guide
```

Use this example only when `origin` already points to Bitbucket and `README.md` is genuinely the file you need to edit. On Bitbucket, open a PR into `main`, invite reviewers, and satisfy the repo's merge conditions. Branch restriction policies may require every change, even initial imports, to be approved by an administrator.

## 11. Hands-on lab

**Context:** You have a small application `sample-app` locally, containing source code, `README.md`, and a `.env` file with values used when running locally. The team asks you to upload the code to Bitbucket Cloud in a shared workspace to prepare for branch- and PR-based development.

**Requirements:**

1. Determine whether the directory already has Git using `git status` and state whether you choose Case A or B.
2. Identify files to track and create/verify `.gitignore` so `.env` and build outputs are not committed.
3. In an authorized workspace, create a **Private** Git repository, **without creating a README from the UI** so you start with an empty remote.
4. Choose SSH or properly authenticated HTTPS; record the remote name and URL type (**do not record tokens/keys**).
5. If Git is not initialized yet, initialize it and create the first commit. If Git already exists, preserve history and configure the right remote.
6. Push a branch with content to Bitbucket, then check the Source, Commits, and Branches tabs as well as repo permissions.
7. If the target repo already has commits, describe a safe handling plan instead of force-pushing.

**Lab report template:**

```text
Workspace / repository: ...
Initial local Git state: No Git / Existing Git
Branch pushed: ...
Remote name and protocol: ...
Verification commit (short hash): ...
Checked .gitignore and sensitive data: Yes/No
Source and Commits visible on Bitbucket: Yes/No
Repository access mode: Private/Public
Blockers, permissions, or merge checks needing support: ...
```

### Completion criteria

| Item | Passed when |
| --- | --- |
| Workflow choice | Correctly identified whether local repo already had Git, without losing history. |
| Security | No passwords, tokens, private keys, or unnecessary generated files committed/pushed. |
| Remote | `git remote -v` points to the right Bitbucket repository; no unintended overwrite of old remotes. |
| Code upload | Successfully pushed an allowed branch with commits and source code visible on Bitbucket. |
| Verification | Confirmed workspace, project, branch, history, and repository access mode. |
| Teamwork | Knows how to proceed via feature branches, PRs, reviewers, and policy-compliant merge checks. |

## 12. Summary

- There are two main paths: **directories without Git** use `git init → git add → git commit → git remote add → git push`; **repos that already have Git** preserve history and only configure the remote and push appropriately.
- When importing a local project into Bitbucket for the first time, **creating an empty repository** avoids conflicts between two independent histories.
- Protect source code using `.gitignore`, reviewing staged files, keeping the repo Private, and using proper SSH or API token authentication; `.gitignore` does not remove secrets from existing commits.
- A **remote** is the Git address for syncing; **workspace/project** is Bitbucket's organizational structure; **branch/PR/review/merge checks** bring code into a collaborative workflow.
- After pushing, you must verify **history, files, branches, and access permissions** on Bitbucket before handing off to the team.

## Official references

- [Atlassian — Set up your repositories](https://support.atlassian.com/bitbucket-cloud/docs/set-up-your-repositories/)
- [Atlassian — Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/)
- [Atlassian — Add unversioned code to a repository](https://support.atlassian.com/bitbucket-cloud/docs/add-unversioned-code-to-a-repository/)
- [Atlassian — Push updates to a repository](https://support.atlassian.com/bitbucket-cloud/docs/push-updates-to-a-repository/)
- [Atlassian — Change the remote URL to your repository](https://support.atlassian.com/bitbucket-cloud/docs/change-the-remote-url-to-your-repository/)
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Atlassian — Manage large files with Git LFS](https://support.atlassian.com/bitbucket-cloud/docs/manage-large-files-with-git-large-file-storage-lfs/)
