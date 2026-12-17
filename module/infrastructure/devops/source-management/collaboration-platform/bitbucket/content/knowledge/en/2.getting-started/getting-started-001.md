# Preparing Your Atlassian Account and Git Environment

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, Bitbucket is used to organize collaborative software development: hosting Git repositories in workspaces, managing member permissions, working with branches and pull requests, reviewing source code, enforcing merge checks, Pipelines, webhooks, runners, and security controls. Before practicing those workflows, each member needs the **right identity**, the **right access permissions**, and a **working Git environment**.

After this lesson, you will be able to:

1. Log in to Bitbucket Cloud with an Atlassian account, verify your email, and access your team's workspace.
2. Distinguish between an Atlassian account, workspace, project, and repository; recognize your permission boundaries.
3. Install Git, check its version, and configure your commit author name and email.
4. Choose a Git authentication method via **HTTPS (Git Credential Manager or API token)** or **SSH key**.
5. Test connectivity to an authorized repository and complete a safe practice commit on your local machine.

> **Scope:** This lesson illustrates **Bitbucket Cloud** at https://bitbucket.org. Self-managed Bitbucket Data Center has its own URL, account policies, and authentication methods. Atlassian button/UI labels may change; rely on the equivalent functionality if your screen differs from the examples.

## 1. Understanding the Components Before You Begin

Git is a version control tool running on a developer's machine. Bitbucket Cloud is a platform for hosting remote repositories and collaborating around Git. Simply being able to log in to the Bitbucket website does not mean you have permission to view or push code to every repository.

| Component | Function | Example |
| --- | --- | --- |
| **Atlassian account** | Personal identity used to log in to Atlassian services; organizations may manage it via SSO | `an.nguyen@company.example` |
| **Bitbucket workspace** | A space belonging to a team/organization that manages members, groups, projects, and repositories | `team-platform` |
| **Project** | A group of repositories sharing the same product/scope | `BACKEND` |
| **Repository** | A Git code repository containing commit history, branches, permissions, and related settings | `order-api` |
| **Local repository** | A local Git copy on your machine for reading, editing, and committing | `~/work/order-api` |
| **Remote `origin`** | The commonly used name for the Bitbucket repository URL that local Git connects to | `git@bitbucket.org:team-platform/order-api.git` |

Simple workflow diagram:

~~~mermaid
flowchart LR
    A["Atlassian account<br/>+ workspace/repository permissions"] --> B["Bitbucket Cloud<br/>workspace / project / repository"]
    C["Local Git<br/>commit name + email"] --> D["HTTPS or SSH authentication"]
    D <-->|"clone / fetch / push"| B
~~~

Two types of information must be distinguished:

- **Commit author**: `user.name` and `user.email` in Git configuration, recorded in commit history. These two values are **not** the username/password used to authenticate with Bitbucket.
- **Access credentials**: a Git Credential Manager login session, a scoped API token, or an SSH key pair. These credentials prove access to the remote; actual permissions still depend on workspace/repository policies.

## 2. Preparing Your Atlassian Account and Bitbucket Access

### 2.1. Creating or Logging In to an Account

1. Open https://bitbucket.org and select **Log in**. If you do not have an Atlassian account yet, select the displayed **Sign up** or **Create account** option and follow the registration steps.
2. Use your **work email** if you are joining a company repository. For organizations using SSO, log in via the SSO/identity provider required by your administrator, and avoid creating a personal account that duplicates the invited account.
3. Complete the email confirmation or verification step sent to your inbox, if prompted by the system.
4. Check your login avatar/profile and **Bitbucket username** in your account settings. Note this username down because HTTPS authentication with an API token can require the exact case-sensitive username.
5. If you already have an Atlassian account from Jira or Confluence, you can use that same account to log in to Bitbucket; access to Bitbucket must still be granted separately per organizational policy.

Do not send passwords, verification codes, recovery links, or tokens in chat, tickets, group emails, or Git commits.

### 2.2. Joining Your Team's Workspace

For team-managed repositories, ask the workspace owner or administrator to provide the **workspace ID**, project/repository names, and required permissions.

1. Open the workspace invitation email and accept it using the **exact Atlassian account that was invited**. If you have not received an invitation, contact your administrator to be granted access.
2. Switch to the corresponding workspace in Bitbucket and locate the assigned project/repository.
3. Open the repository's **Source** page to verify you can view the code; locate the **Clone** button to identify the connection URL.
4. If you only have read access, you can clone/fetch, but you may not be able to push. Write access to a repository also does not mean you can push directly to a protected branch.

If you are self-studying and allowed to create your own workspace, Bitbucket provides a workspace creation flow from **Atlassian Administration** (`admin.atlassian.com` → **Atlassian apps** → **Add app** → **Bitbucket**). Some organizations restrict workspace creation, in which case administrator approval is required. **Do not create a new workspace for a company project** when a designated workspace already exists.

### 2.3. Securing Your Account Before Pushing Code to the Cloud

- Enable **two-step verification/MFA** per Atlassian and organizational policies; store recovery codes in a private, secure place.
- Verify your login details when the browser requests permissions, especially when multiple Atlassian accounts exist on the same machine.
- Grant only the minimum required permissions; personal accounts must not be shared with colleagues or automated processes.
- If a laptop is lost or you leave a project, notify your administrator to revoke related login sessions, tokens, and SSH keys.

## 3. Installing Git and Verifying Tools

You need a terminal, the Git CLI, and, if choosing SSH, an OpenSSH client. You can work through an IDE/GUI, but the Git CLI helps you understand errors and verify status accurately.

| Operating System | Common Installation Method | Terminal for Exercises |
| --- | --- | --- |
| **Windows** | Download **Git for Windows** from https://git-scm.com/download/win and install it; the standard installer includes **Git Credential Manager (GCM)**. You can use `winget install --id Git.Git -e --source winget` if winget is available. | **Git Bash** (shell commands in this lesson use this syntax) |
| **macOS** | `xcode-select --install` to install Command Line Tools, or `brew install git` if using Homebrew | Terminal / iTerm |
| **Ubuntu/Debian** | `sudo apt update`, then `sudo apt install git openssh-client` | Terminal |
| **Fedora** | `sudo dnf install git openssh-clients` | Terminal |

In your terminal, verify:

~~~bash
git --version
ssh -V
~~~

Example expected output:

~~~text
git version 2.x.y
OpenSSH_...
~~~

The ellipsis `...` represents the actual version. If your machine is governed by software installation policies, use the package manager and version approved by your IT team.

**Windows note:** You can run Git in PowerShell or Git Bash; examples such as `eval "$(ssh-agent -s)"` and `cat` in the SSH section are written for **Git Bash/macOS/Linux**. If running PowerShell, the way you start the `ssh-agent` service may differ. Avoid mixing two SSH/credential manager environments when you are unsure which keys they use.

## 4. Configuring Your Git Identity

Run the following commands, replacing the name/email with **your own** information:

~~~bash
git config --global user.name "Nguyen Van A"
git config --global user.email "an.nguyen@company.example"
git config --global init.defaultBranch main
~~~

- `--global` applies by default to repositories under your current OS user account. On shared machines or when working across multiple clients, set a separate email **inside each repository** using `git config user.email "secondary-email@company.example"` (without `--global`).
- `init.defaultBranch main` specifies the first branch name of a repository **newly created with `git init`**. It does not rename the default branch of an existing Bitbucket repository.
- Choose an email that you are authorized to use and want associated with commit history. Git does not automatically log you into Bitbucket when you run these configuration commands.

Read back the configuration:

~~~bash
git config --global --get user.name
git config --global --get user.email
git config --global --get init.defaultBranch
git config --list --show-origin
~~~

`--show-origin` shows which configuration file each value comes from, which is useful if a repository-level configuration overrides the global configuration. When joining a team project, follow the team's rules for line endings, editors, commit signing, and `.gitattributes`; do not arbitrarily force a single `core.autocrlf` setting across all projects.

## 5. Choosing a Git Authentication Method for Bitbucket Cloud

**HTTPS** and **SSH** both transmit data over an encrypted channel. Choose **one** method to get started; the URL copied from the **Clone** button in Bitbucket determines which method Git uses.

| Method | When Appropriate | What to Prepare |
| --- | --- | --- |
| **HTTPS + Git Credential Manager** | Beginners, especially on Windows; machine already has browser/SSO login flow | GCM, authorized Atlassian session, URL starting with `https://` |
| **HTTPS + scoped API token** | Git client without GCM, or tasks/apps requiring explicit authentication | API token with appropriate permissions, Bitbucket username, and a secure token storage method |
| **Personal SSH key** | Daily development on a personal/dedicated machine, preferring Git over SSH | Public/private key pair, SSH agent, public key added to your Bitbucket account |

**Important Bitbucket Cloud change:** Legacy app passwords were discontinued as of **2026-06-09**; do not build new workflows based on app passwords. A regular Atlassian account password also **cannot be used as a password for Git HTTPS**. Refer to [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) if token-based authentication is needed.

### 5.1. Option A — HTTPS with Git Credential Manager

Usually the simplest way to get started on Git for Windows:

1. Ensure Git/GCM is installed; if needed, verify Git has a credential helper configured with `git config --show-origin --get credential.helper`. Not every operating system has GCM pre-installed.
2. Go to an authorized repository on Bitbucket → **Clone** → select **HTTPS** → copy the URL.
3. In your terminal inside your source code directory, run `git clone` with the copied URL.

**Illustrative** example (replace `WORKSPACE_ID` and `REPO_SLUG` with real values):

~~~bash
git clone https://bitbucket.org/WORKSPACE_ID/REPO_SLUG.git
~~~

When GCM opens a browser window, sign in with your authorized Atlassian account and approve the authentication request. GCM stores credentials in the appropriate secret store for your operating system. If your machine does not have GCM, install/configure it according to the vendor's guide or use an API token when Git prompts for a password.

**Do not put tokens or passwords in the clone URL**, because the URL may be saved in Git config files, terminal history, or logs.

### 5.2. Using HTTPS with an API Token

In Atlassian account settings, go to **Security → Create and manage API tokens** to create a new API token for Bitbucket, selecting the scopes required for your task:

- Clone/fetch only: `read:repository:bitbucket`.
- Clone and push: both `read:repository:bitbucket` and `write:repository:bitbucket`.

When Git prompts for HTTPS credentials, enter your **Bitbucket username** (check in Bitbucket profile settings; case-sensitive) and enter the **API token in the password field**. You can use the fixed username `x-bitbucket-api-token-auth` per Atlassian documentation if required by your tooling. A token cannot bypass your account's permissions on a repository or branch.

The token is shown in full only at creation time: store it securely, set an appropriate scope/expiration, and revoke it when no longer needed. Do not put the token in a remote URL, `.gitconfig` file, source code, screenshots, or logged environment variables. Personal API tokens for Git/Bitbucket Cloud differ from repository/workspace access tokens meant for automation.

### 5.3. Option B — Personal SSH Key

The commands below run in **Git Bash (Windows), macOS, or Linux**. Do not overwrite an SSH key currently in use; before generating one, verify that the target filename does not already exist.

**Step 1. Generate an Ed25519 key with a passphrase.**

~~~bash
mkdir -p ~/.ssh
ssh-keygen -t ed25519 -C "an.nguyen@company.example" -f ~/.ssh/id_ed25519_bitbucket
~~~

When prompted, set a **strong passphrase** for the private key. Two files are created:

| File | Role |
| --- | --- |
| `~/.ssh/id_ed25519_bitbucket` | **Private key**: keep on your machine, never send to anyone |
| `~/.ssh/id_ed25519_bitbucket.pub` | **Public key**: can be registered with Bitbucket |

**Step 2. Add the private key to the SSH agent.**

~~~bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_bitbucket
~~~

If the SSH agent is already running on your machine, you can skip the start command. On machines using multiple keys, you can add a configuration entry for the hostname used by the clone URL to your existing `~/.ssh/config` file (without overwriting existing contents):

~~~sshconfig
Host bitbucket.org ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket
    IdentitiesOnly yes
~~~

**Step 3. Register the public key in Bitbucket.**

1. Run `cat ~/.ssh/id_ed25519_bitbucket.pub` and copy the **entire single-line public key**.
2. In Bitbucket, open **Settings → Personal Bitbucket settings → SSH keys → Add key**.
3. Give it a recognizable device label, such as `Work laptop - An`; paste the public key, set an expiration date if required by your organization, and save.

**Step 4. Test SSH and clone.**

~~~bash
ssh -T git@ssh.bitbucket.org
~~~

If authentication succeeds, the server may return output similar to:

~~~text
authenticated via ssh key.
You can use git to connect to Bitbucket. Shell access is disabled
~~~

The `Shell access is disabled` message in this case is **normal**: Bitbucket provides connectivity for Git, not interactive shell access. When prompted to confirm the host key for the first time, verify the fingerprint against Atlassian documentation or your team lead before accepting.

Next, copy the **exact SSH URL from the Clone button** of the repository. Common format:

~~~bash
git clone git@bitbucket.org:WORKSPACE_ID/REPO_SLUG.git
~~~

If you get `Permission denied (publickey)`, check whether the public key is registered on the right account, whether the private key is loaded in the SSH agent, and whether the hostname in `~/.ssh/config` matches the clone URL. Note that a **personal SSH key** differs from a **repository access key** typically used for automated systems; do not add private keys to Pipelines, README files, or repositories.

## 6. Hands-On Git Verification on Your Local Machine

This exercise **only creates a local repository**, so it can be completed before you are granted push permissions to any company repository. In Git Bash/macOS/Linux:

~~~bash
mkdir bitbucket-setup-lab
cd bitbucket-setup-lab
git init
echo "# Bitbucket setup lab" > README.md
git add README.md
git commit -m "docs: initialize git practice"
git status
git log -1 --oneline
~~~

Interpreting the output:

1. `git init` creates the `.git` metadata directory; this is a local repository, not yet connected to Bitbucket.
2. `git add` places changes into the staging area; `git commit` saves a revision to local history along with the configured author identity.
3. `git status` typically displays `nothing to commit, working tree clean`; `git log -1 --oneline` shows the abbreviated commit hash and commit message.
4. There is no need to run `git push` in this exercise. Only push when you know the exact remote, permissions, target branch, and team review workflow.

If you already have read access to a Bitbucket repository, open a **different working directory**, clone using your configured HTTPS or SSH method, and verify:

~~~bash
git clone URL_COPIED_FROM_CLONE_BUTTON
cd REPOSITORY_DIRECTORY_NAME
git remote -v
git status
git branch --show-current
~~~

**Replace** `URL_COPIED_FROM_CLONE_BUTTON` and `REPOSITORY_DIRECTORY_NAME` with the actual URL/directory name—do not type the placeholders literally. `git remote -v` must point to the expected workspace/repository; `git status` indicates whether there are local changes; `git branch --show-current` returns the current branch (do not assume it is always `main`). If the repository is empty, the branch may not have any commits yet; in that case, the output of some commands will differ.

### Team Development Example

Suppose An is invited to the `team-platform` workspace, granted read access to the `order-api` repository, and has configured Git with a company email:

- An logs in to Atlassian via SSO and confirms visibility of the **Source** page of `order-api`.
- An installs Git, sets name/email, and chooses either HTTPS + GCM or SSH with a personal public key.
- An uses **Clone** to copy the exact URL, clones the repository locally, and checks `git remote -v` and `git status`.
- If An does not yet have write access, cloning can still succeed, whereas `git push` may be rejected. An requests the appropriate permissions and learns the branch → pull request → code review workflow before proposing changes for integration.

Thus, **connectivity** and **permission to modify a repository** are two separate things.

## 7. Troubleshooting Common Setup Issues

| Symptom | Possible Cause | How to Check/Fix |
| --- | --- | --- |
| `git: command not found` or `git is not recognized` | Git is not installed or the terminal has not loaded the updated PATH | Install Git from the official source, reopen the terminal, and run `git --version` |
| Commit says `Please tell me who you are` | Missing `user.name` or `user.email` | Re-run `git config --global ...` and check `git config --list --show-origin` |
| HTTPS reports `Invalid username or password` / 401 | Using an Atlassian account password or legacy app password, wrong username, expired/under-scoped token, or bad credential cache | Use GCM or a new scoped API token; verify your Bitbucket username and remove stale credentials from the OS credential store |
| SSH reports `Permission denied (publickey)` | Private key not loaded, public key not added to account, or wrong host configuration | Check `ssh-add -l`, SSH keys in Bitbucket, and run `ssh -vT git@ssh.bitbucket.org` to inspect key selection |
| `Repository not found` / `You do not have access` | Wrong workspace ID/slug or missing repository permissions | Re-copy the URL via the **Clone** button, confirm you are logged into the right account, and ask an admin to verify permissions |
| Can clone but cannot push | Read-only access, branch restrictions, or pull request requirement | Verify permissions and team branch/merge rules; do not attempt to bypass branch protections |
| Git shows the wrong commit email | Global configuration overridden by local configuration | Inside the repository, run `git config --show-origin --get user.email` and update at the appropriate scope |
| SSH warns that the host key differs from before | Server host key changed, network/proxy configuration, or spoofing risk | Stop confirming, compare the fingerprint with official Atlassian sources, and consult IT before editing `known_hosts` |

To distinguish an **authentication** error from an **authorization** error, remember: valid SSH/GCM only proves identity; read/write permissions and branch policies determine which operations are allowed.

## 8. Completion Checklist

Check off after self-verification:

- [ ] Able to log in to Bitbucket Cloud with the right organizational Atlassian account, completed email/SSO verification, and configured MFA per policy.
- [ ] Can see the workspace and repository assigned by the team; understand whether you have read or write access.
- [ ] `git --version` works, `user.name` and `user.email` are accurate, and `init.defaultBranch` is configured.
- [ ] Have one working Git remote method: **HTTPS + GCM/API token** or **SSH key**.
- [ ] Created a local commit and verified `git status` and `git log -1 --oneline`.
- [ ] If granted access to a practice repository, successfully cloned it and verified `git remote -v` points to the right target.

**Self-Check Questions**

1. Why does setting `git config user.email` not replace authentication when running `git clone` on a private repository?
2. When cloning succeeds but pushing to `main` is rejected, which permissions/policies should you check?
3. When using an API token for read-only repository operations, what minimum scope should be selected? Why should tokens not be stored directly in the URL?
4. What is the difference between `id_ed25519_bitbucket` and `id_ed25519_bitbucket.pub`?

## Official References

- [Atlassian — Join or create a workspace](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/).
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/).
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/).
- [Atlassian — Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/), [macOS](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-macos/), [Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/).
- [Atlassian — Enable two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/enable-two-step-verification/).
- [Git — Installation](https://git-scm.com/downloads/) and [Git — First-Time Git Setup](https://git-scm.com/book/en/v2/Getting-Started-First-Time-Git-Setup).

> Commands and URLs containing `WORKSPACE_ID`, `REPO_SLUG`, or `.example` emails are examples only. Always replace them with your assigned details and follow your organization's policies.
