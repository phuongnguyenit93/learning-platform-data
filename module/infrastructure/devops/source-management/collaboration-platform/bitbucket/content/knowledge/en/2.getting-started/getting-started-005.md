# Creating a Test Repository and Connecting Your Local Machine to Bitbucket

## Lesson Objectives

After this lesson, you will be able to:

1. Create a **test Git repository on Bitbucket Cloud** in an appropriate workspace and determine its repository URL.
2. Install and verify Git on your local machine and configure your commit identity.
3. Configure **SSH** or **HTTPS** authentication so your machine can work with authorized repositories.
4. **Clone**, create a branch, commit, and **push** changes; verify the contents appear on Bitbucket.
5. Distinguish the workflow for **cloning an existing repository** from **pushing a local project to an empty repository**, while troubleshooting common connection errors.

This is a hands-on lesson in the **Getting Started** chapter of the **COLLABORATION_BITBUCKET** module. These setup steps build the foundation for collaborating via branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and source code security in DevOps workflows.

> **Scope:** This lesson uses **Bitbucket Cloud** at `bitbucket.org` and the Git CLI. UI or permissions may differ by workspace, service plan, and product updates. If your company uses Bitbucket Data Center, follow your operations team's server URL and authentication guide instead of applying Cloud paths directly.

## 1. Understanding the Connection Model Before Starting

A Git repository can exist on your personal machine (**local repository**) and on the Bitbucket server (**remote repository**). Git stores change history as commits; Bitbucket manages centralized repositories so all authorized members can collaborate.

```mermaid
flowchart LR
    A["Local machine<br/>Directory + local Git"] -- "git push" --> B["Bitbucket Cloud<br/>Remote repository"]
    B -- "git clone / git fetch / git pull" --> A
    B --> C["Pull request<br/>review and checks"]
    C --> D["Main branch<br/>main or another name"]
```

Key concepts used in this lesson:

| Term | Practical Meaning |
| --- | --- |
| **Workspace** | Team or organizational workspace containing repositories. |
| **Project** | A way to group repositories by product or goal within a workspace. |
| **Repository** | Git store containing commit history, branches, tags, and tracked files. |
| **Local** | Copy of the repository residing on your machine. |
| **Remote** | Copy of the repository accessed over the network—in this lesson, Bitbucket Cloud. |
| **`origin`** | Default remote name typically created by `git clone`; this name can differ. |
| **`main`** | Common name for the main branch; always verify the actual branch name of the repo. |
| **`push` / `fetch` / `pull`** | Upload commits to remote / download remote info / download and integrate changes into the local branch. |

**Distinguishing configuration from synchronization:** Running `git remote -v` only displays the configured remote URL; it does not prove you are properly authenticated or have push access. To verify actual access, test reading the remote (such as `git ls-remote origin`) and push a commit to a branch you are authorized to update.

## 2. Prerequisites

Before starting, you need:

- A logged-in **Atlassian/Bitbucket account** with permission to create repositories in the target workspace, or an administrator-provisioned test repository with write access.
- **Git** installed on Windows, macOS, or Linux and a terminal (Git Bash, PowerShell, Terminal, etc.).
- A text editor or IDE and network connectivity to Bitbucket Cloud.
- **Illustrative repository name:** `bitbucket-lab`; **illustrative workspace:** `devops-lab-team`. Replace these names with your own workspace/repository; do not treat example URLs as real addresses.
- A working directory **that does not already contain another Git repository**. Avoid nesting a repo inside an active repo.

Use a **Private** repository for testing unless there is a reason to make code public. Only work with code and data you are authorized to use; do not put secrets or internal source code into public accounts/directories.

### 2.1. Checking Git

Open your terminal and run:

```bash
git --version
git config --global user.name
git config --global user.email
```

If Git is not installed, install an OS-appropriate version from an official source or an organization-approved installer; reopen the terminal and verify. The two `git config` commands may return empty output on a fresh machine. In that case, set the information used to record commit authors:

```bash
git config --global user.name "Nguyen Van A"
git config --global user.email "you@example.com"
```

Replace with the identity/email you want displayed in commits per team policy. These are **not Bitbucket login credentials** and do not grant repository access permissions. `--global` applies across repositories for the current OS account; if you want different values per project, run `git config user.name "..."` and `git config user.email "..."` inside the repo without `--global`.

> **Command version note:** Examples use `git switch` (relatively modern Git). On older versions, you can substitute `git checkout -b <branch>` for `git switch -c <branch>`.

## 3. Creating a Test Repository on Bitbucket Cloud

Log in to `https://bitbucket.org/`, select the right **workspace**; in the Repositories section or create menu, select **Create repository** (labels may vary by UI). Fill in:

| Field | Suggested Setting | Reason |
| --- | --- | --- |
| **Workspace** | Test workspace where you have permissions | Determines the organization managing the repo and member permissions. |
| **Project** | Existing test project or a project you are allowed to create | Groups related repositories; creating a new project is not mandatory. |
| **Repository name** | `bitbucket-lab` | Easily recognizable name containing no sensitive data. |
| **Access level** | **Private** | Restricts outsiders from viewing code. |
| **Version control** | **Git** | The exercise uses the Git version control system. |
| **README** | **Yes / Include a README** if supported by the UI | Pre-creates an initial commit on the remote, convenient for the `clone` workflow. |

Select **Create**. After the repo is created, open the repository page and verify:

1. Workspace and repo names display properly.
2. **Source** (or equivalent) displays `README.md` and an initial commit.
3. The repository has the desired private access level.
4. The **Clone** button provides SSH or HTTPS URLs.

Illustrative URL formats:

```text
SSH:   git@bitbucket.org:devops-lab-team/bitbucket-lab.git
HTTPS: https://bitbucket.org/devops-lab-team/bitbucket-lab.git
```

**Copy the URL directly from the Clone button** of the repository you just created. The display name may differ from the URL *slug* (for example, spaces converted to hyphens), so do not guess the path.

If your organization only allows administrators to create repositories, use an authorized practice repo and continue from the connection section. There is no need to alter workspace permissions for this lesson.

## 4. Choosing an Authentication Method to Connect Your Local Machine

Git needs authentication to read private repositories and push commits. Bitbucket Cloud supports connection methods depending on current policy; the two methods learners commonly encounter are **SSH** and **HTTPS**.

| Method | URL Format | Suitable When | Notes |
| --- | --- | --- | --- |
| **SSH** | `git@bitbucket.org:workspace/repo.git` | Developing regularly on a personal machine and preferring SSH key pairs. | Requires generating/adding a public key to Bitbucket and keeping the private key secure. |
| **HTTPS** | `https://bitbucket.org/workspace/repo.git` | Corporate networks favor HTTPS or using a credential manager. | May require tokens/API tokens per mechanisms supported by Bitbucket Cloud; do not use account passwords if the platform does not accept them. |

**You only need to choose one method** to complete this lesson. You can change the remote URL later without losing local commit history.

### 4.1. Option A — Setting Up SSH

**Step 1. Check existing keys.** Open your OS account's `~/.ssh` directory. If you already have an SSH key pair used for Bitbucket, you can reuse it per security policy or generate a dedicated key. **Do not overwrite existing keys** when unsure which applications rely on them.

**Step 2. Generate a new key if needed.** In Git Bash, macOS Terminal, or Linux Terminal:

```bash
ssh-keygen -t ed25519 -C "you@example.com"
```

Choose an appropriate filename when prompted and set a **passphrase** for the private key. Default examples are typically `~/.ssh/id_ed25519` (private key) and `~/.ssh/id_ed25519.pub` (public key). If files with that name already exist, pick a different name to avoid losing active keys. Using a custom key name may require SSH configuration to select the right key.

**Step 3. Add the public key to Bitbucket.** Open the `.pub` file in a text editor and copy the **entire single-line public key**. In Bitbucket, open personal account settings related to **SSH keys**, choose to add a new key, give the machine a label, and save the key. Menu locations may vary by UI.

Example of reading the public key in Git Bash/macOS/Linux if using the default name:

```bash
cat ~/.ssh/id_ed25519.pub
```

In Windows PowerShell:

```powershell
Get-Content $HOME\.ssh\id_ed25519.pub
```

Copy only the contents of the `.pub` file. **Never upload or share `id_ed25519`, your passphrase, or any private key.** Never put private keys into a repository.

**Step 4. Verify SSH authentication.** After adding the public key:

```bash
ssh -T git@bitbucket.org
```

On first connection, SSH may ask whether to trust the host key. Before accepting, **verify the server fingerprint against official Bitbucket documentation** or details provided by a trusted administrator. Then inspect the response message: recognizing your account indicates SSH authentication succeeded; Bitbucket does not necessarily provide an interactive shell.

If using custom key names or multiple keys, the SSH client might not pick the right key. Use an SSH agent or configure `~/.ssh/config` appropriately for your machine. Avoid disabling host key checking just to make the command pass.

### 4.2. Option B — Setting Up HTTPS

Select the **HTTPS** tab in the Clone dialog to get the URL. When Git requires authentication, use credentials/tokens supported by **current Bitbucket Cloud** and organizational policy. For tokens, grant only the minimum scope needed for the repository (read to clone, write when pushing is needed), and set an expiration date if possible.

Some environments use Git Credential Manager or the OS password manager to authenticate and store credentials securely. If the authenticator opens a login page, follow the supported flow. Do not put tokens into Git commands, URLs containing username/password, `.gitconfig`, terminal logs, screenshots, or commits.

> **Note:** How tokens are issued, token type names, and permissions supported by Bitbucket Cloud may change. Rely on the latest Bitbucket authentication guidance and your workspace administrator rather than outdated app password guides.

## 5. Cloning the Repository from Bitbucket to Your Local Machine

**This is the primary flow of the lesson:** The repository on Bitbucket already has a README and initial commit.

**Step 1.** Open a terminal in the **parent directory** where you want to store the project, not inside another Git repository.

**Step 2.** Clone using the URL copied from the Clone button. For example, if using SSH:

```bash
git clone git@bitbucket.org:devops-lab-team/bitbucket-lab.git
cd bitbucket-lab
```

Or if using HTTPS:

```bash
git clone https://bitbucket.org/devops-lab-team/bitbucket-lab.git
cd bitbucket-lab
```

Run **one** of the two `git clone` commands—do not clone twice into the same folder. Cloning downloads commit history, creates the project directory, and typically sets up a remote named `origin`.

**Step 3.** Verify the local repo points to the right location:

```bash
git status
git remote -v
git branch --show-current
git log --oneline -3
git ls-remote origin
```

Interpreting the output:

- `git status` confirms you are inside a repository and shows the current branch and file status. Immediately after cloning, there are typically no local edits.
- `git remote -v` displays the fetch/push URLs of `origin`. Cross-check workspace and repository to avoid pushing to the wrong target.
- `git branch --show-current` shows the checked-out branch; it may be `main` or another name.
- `git log --oneline -3` displays the initial commit already present on the remote.
- `git ls-remote origin` tells Git to contact the remote and list references; success confirms **read** capability, though it does not prove **write** permissions.

If `ls-remote` fails, resolve authentication/permissions before editing code. You do not need to delete and re-clone simply because the authentication method was misconfigured.

## 6. Making Your First Change and Pushing to Bitbucket

To keep main branch history clean and prepare for code review, practice on a **feature branch**.

### Step 1 — Create a New Branch

Inside the newly cloned `bitbucket-lab` directory:

```bash
git switch -c feature/first-note
git branch --show-current
```

The first command creates and switches to `feature/first-note` from the current commit. If the branch already exists, choose a different name or run `git switch feature/first-note` to switch to it.

### Step 2 — Add Content with an Editor

Create `practice.md` at the **repository root**, with example content:

```markdown
# Bitbucket lab

This is the first change from my local machine.

- The repo was cloned from Bitbucket Cloud.
- The change is on the feature/first-note branch.
- Goal: verify the local Git -> Bitbucket remote workflow.
```

Save the file in UTF-8 encoding. You could also edit a section in `README.md`, though adding `practice.md` makes changes easier to observe.

### Step 3 — Inspect Diff and Commit

```bash
git status
git add practice.md
git diff --cached
git commit -m "docs: add first Bitbucket practice note"
git log --oneline -2
```

- `git status` identifies new/untracked or staged files.
- `git add` places the exact selected file into the staging area.
- `git diff --cached` shows the exact content about to be recorded in the commit.
- `git commit` creates a commit **on your local machine**; commits do not automatically appear on Bitbucket.

Do not mechanically run `git add .` when the directory contains secret config files, personal data, or build output folders. Review the file list before committing.

### Step 4 — Push the Branch to the Remote

```bash
git push -u origin feature/first-note
```

The `-u` flag establishes a tracking (*upstream*) relationship between the local branch and the corresponding remote branch. Subsequent pushes while on that branch usually only need `git push`. Once the command reports success, open Bitbucket, view the **Branches** list, and verify `feature/first-note` appears.

Verify further:

```bash
git status -sb
git branch -vv
git rev-parse HEAD
```

`git status -sb` shows concise status and tracking info. `git branch -vv` shows which remote branch each local branch tracks. `git rev-parse HEAD` outputs the checked-out commit SHA, which you can match against the new commit on Bitbucket.

### Step 5 — Create a Pull Request (Depending on Permissions and Team Workflow)

In Bitbucket, create a PR from **source** `feature/first-note` into **destination** set to the repo's real main branch (usually `main`). Write a brief description of the change, add reviewers if applicable, and comply with workspace merge checks.

If the test repo has reviewers, use the PR to practice receiving feedback before merging. If you lack merge permissions or do not yet meet approval/CI requirements, **leave the PR open** and record its status rather than trying to bypass branch protections. The core goal of this lesson is verifying clone and push; merging bridges into the collaborative workflow.

## 7. Alternative Case: Already Have a Local Project and Want to Push to Bitbucket

Section 5 assumed the remote already had a README. If you **already have a local project directory** and want to push it to Bitbucket, create an **empty remote repository** (do not create a README, `.gitignore`, or license on Bitbucket) to avoid two independent commit histories.

In the project's root directory, first check whether it is already a Git repository:

```bash
git status
git remote -v
```

If `git status` reports “not a git repository” and you are sure you are in the right project folder, initialize it:

```bash
git init
```

**Before the first commit**, create an appropriate `.gitignore` for the project. Example for Node.js:

```gitignore
node_modules/
dist/
.env
.env.*
!.env.example
*.log
```

`.gitignore` only prevents files **not yet tracked by Git** from being added automatically; it does not remove secrets already in Git history. Never add tokens, passwords, SSH keys, or sensitive data to the repository.

Check and commit:

```bash
git status
git add README.md .gitignore
git diff --cached
git commit -m "chore: initialize repository"
git branch -M main
```

This example assumes the project has `README.md` and `.gitignore`; substitute your actual files. If the project already has commits, do not re-run `git init` or create another initial commit; align on branch naming policies with your team before renaming branches.

Then add the **empty remote** URL:

```bash
git remote add origin git@bitbucket.org:devops-lab-team/bitbucket-lab.git
git remote -v
git push -u origin main
```

Replace the URL and verify it belongs to the intended repository. If remote `origin` already exists, check `git remote -v` first; **only when certain of the correct URL** should you run:

```bash
git remote set-url origin git@bitbucket.org:devops-lab-team/bitbucket-lab.git
```

If the remote already has its own README/commits, do not force local history over it with `git push --force`. The simple, safe approach for beginners is to **clone the existing remote repo**, copy the needed source files into the clone, review contents, commit, and push a feature branch/PR. For shared repos, coordinate with the team to avoid overwriting teammates' work.

| Initial Situation | Appropriate Workflow |
| --- | --- |
| Bitbucket repo already has commits/README | **Clone** repo locally → edit → commit → push branch. |
| Local project has no Git; Bitbucket remote is empty | **git init** → create commit → **git remote add origin** → push. |
| Local project already has Git; Bitbucket remote is empty | Check branch/remote → deliberately add or update remote → push. |
| Both local and remote have separate commit histories | Plan history integration carefully; for labs, prefer cloning remote and copying code in. |

## 8. Troubleshooting Common Errors

| Symptom | Common Cause | How to Fix |
| --- | --- | --- |
| `git: command not found` or Git not recognized | Git not installed or terminal hasn't refreshed PATH | Install/verify Git, reopen terminal, run `git --version`. |
| `Permission denied (publickey)` | Public key not added, SSH agent lacks key, or wrong account used | Check `.pub` key in Bitbucket account, SSH config, and test `ssh -T git@bitbucket.org`. |
| HTTPS returns `401` or prompts repeatedly | Old/invalid credentials or wrong token mechanism | Use a currently supported authentication method; update credentials safely via the credential manager. |
| `403` or `repository not found` | Wrong workspace/slug, missing permissions, or wrong URL | Match URL from the Clone button; verify account and read/write permissions with workspace owner. |
| `fatal: not a git repository` | Terminal is in the wrong directory | Navigate into the cloned repo folder; verify with `git status`. |
| `remote origin already exists` | Repo already defines `origin` | Run `git remote -v`; update URL only if sure the current setting is wrong. |
| `src refspec main does not match any` | Branch is not named `main` or has no commits yet | Check `git branch --show-current` and `git status`; create a commit and use the exact branch name. |
| `non-fast-forward` / `rejected` | Remote has commits not yet integrated locally | Check remote branches and commits; fetch/pull or make an appropriate PR—never force push as a “quick fix.” |
| Push to `main` blocked | Branch restriction or missing permissions | Push to a feature branch and create a PR per approved workflow. |
| SSH reports changed host key | Server key cached locally does not match current connection | Stop, verify the fingerprint via a trusted channel, and consult an admin before editing `known_hosts`. |

### Short Diagnostic Workflow

When encountering connection errors, check in order:

```bash
git --version
git status
git remote -v
git branch --show-current
git ls-remote origin
```

1. **Does Git run?** If not, fix your Git installation.
2. **Are you in the right local repository?** Verify the folder and branch name.
3. **Does the remote point to the right workspace/repo?** Compare the URL with Bitbucket.
4. **Can you read the remote?** If not, check network, SSH/HTTPS, and access permissions.
5. **Is push rejected?** If so, read the message regarding branch permissions, tracking, or commit history.

Avoid using `sudo`, disabling TLS/SSH verification, or `--force` to mask authentication errors. Those workarounds create security risks or overwrite teammates' history.

## 9. Safe Repository Habits

Even with a test repository, practice the principles required in real DevOps deployments:

1. **Choose the right workspace and privacy level.** Never assume a demo repo inherently contains nothing worth protecting.
2. **Least privilege.** Grant write access only to contributors; never share private keys or tokens across a team.
3. **Protect the main branch.** For multi-person projects, use feature branches, pull requests, reviews, and appropriate merge checks instead of pushing straight to release branches.
4. **Separate code and secrets.** Store `.env.example` templates when needed, never real `.env` files; use secret management mechanisms later when configuring Pipelines.
5. **Inspect before pushing.** Review `git status` and `git diff --cached` to avoid accidentally committing personal data, large binaries, or build artifacts.
6. **Verify via commit SHA.** Once pipelines and release workflows are added, SHAs tie each build/deploy to the exact code revision.
7. **Revoke unused access.** Remove old SSH keys, unneeded tokens, and invalid member permissions.

**Bitbucket Pipelines, webhooks, and runners** do not need to be configured to complete this lesson. Nevertheless, a repository with secure access is the starting point for future CI/CD: every push/PR can be automatically tested, merge-checked, and released per policy.

## 10. Hands-On Exercise and Acceptance Criteria

**Context:** You recently joined a DevOps team, are permitted to create the `bitbucket-lab` repo in a test workspace, and must demonstrate that your local machine can submit changes via Git.

Proceed in order:

1. Check `git --version` and configure `user.name`/`user.email` for commits.
2. Create a **Private** repo on Bitbucket Cloud with an initial README; note the workspace and Clone URL.
3. Choose **SSH** or **HTTPS** and configure authentication for your authorized account.
4. Clone the repo, then run `git remote -v`, `git branch --show-current`, and `git ls-remote origin`.
5. Create branch `feature/first-note`, add `practice.md`, review the staged diff, and commit.
6. Push with `git push -u origin feature/first-note`; match the local SHA with the commit shown on Bitbucket.
7. Create a PR to the main branch if permitted by your team; record review/merge check status rather than bypassing them.
8. Write 3–5 sentences describing your chosen connection method, how you verified read/write access, and one error you know how to resolve.

**Evidence to submit:** Test repo URL (without tokens), branch name, commit SHA, push output, and PR screenshot/link if applicable. Do not attach private keys, passphrases, API tokens, or logs containing credentials.

**Acceptance criteria:**

- Repository belongs to the right workspace with the intended access settings.
- `git remote -v` points to the right repo, and `git ls-remote origin` reads the remote.
- Branch `feature/first-note` and the new commit appear on Bitbucket after pushing.
- You can explain the difference between a **local commit**, **remote push**, and **PR merge**.
- No secrets were pushed to the repository.

## 11. Self-Check Questions

**1. How does `git clone` differ from `git init`?**  
`git clone` creates a local copy from an existing repository; `git init` initializes a Git repository in the current local directory. After `git init`, connecting to Bitbucket requires adding a remote.

**2. Does `origin` mean Bitbucket?**  
No. `origin` is simply the default remote name Git assigns when cloning; its URL can point to Bitbucket or any other Git server.

**3. Why did `git commit` succeed, yet the file is not visible on Bitbucket?**  
Because commits initially reside only in local history. You must push the right branch to the remote for Bitbucket to receive the commit.

**4. Does a successful `git ls-remote origin` guarantee push access?**  
No. That command verifies remote read access; write permissions may still be restricted or the branch may have protection rules.

**5. Should you embed a token in the HTTPS URL to avoid password prompts?**  
No. Tokens in URLs can leak via command history, configuration files, or logs. Use a supported authentication method or credential manager.

**6. What should you do when the remote has a README while local already has an independent initial commit?**  
Evaluate history on both sides; for labs, the safest path is to clone the remote, place needed files into the clone, commit, and push a branch instead of force pushing.

## Summary

To start working with Bitbucket from your local machine, create a **test repository** in an authorized workspace, configure Git and authentication, use **clone** to bring an existing repo locally, make changes on a dedicated branch, and then **commit and push**. Commands like `git remote -v`, `git ls-remote origin`, `git status`, and `git rev-parse HEAD` provide clear proof that you are working on the right repo and code revision. This forms the foundation for safely managing pull requests, code reviews, merge checks, and CI/CD integration next.
