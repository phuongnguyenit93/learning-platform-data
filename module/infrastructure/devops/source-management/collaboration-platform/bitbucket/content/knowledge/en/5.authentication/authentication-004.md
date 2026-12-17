# Managing Multiple Bitbucket Accounts with SSH Config and `ssh-agent`

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain how Git over SSH authenticates with Bitbucket and the distinct roles of **SSH keys**, **`~/.ssh/config`**, and **`ssh-agent`**.
2. Generate and manage separate SSH key pairs for personal and work Bitbucket accounts on the same machine.
3. Define **Host aliases** in SSH config to select the right key during `clone`, `fetch`, `pull`, and `push`.
4. Check which key SSH will use, verify repository permissions, and configure commit author identity at the appropriate scope.
5. Diagnose authentication failures, wrong-account issues, incorrect remote URLs, or mismatched SSH clients on Windows; apply key protection and access revocation practices.

This lesson belongs to the **Authentication** chapter of the **COLLABORATION_BITBUCKET** module. Organizing SSH properly lets a developer collaborate across workspaces, repositories, branches, and pull requests on Bitbucket while protecting code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and team releases from accidental identity or permission mix-ups.

> **Scope:** Examples use **Bitbucket Cloud** at `bitbucket.org` and OpenSSH. Bitbucket Data Center uses its own domain/host, so replace `HostName` and confirm key policies accordingly. Menu labels, key types, and limits may vary by product, version, OS, and administrator settings. You do not need to create real accounts or upload secret keys to any service to follow this lesson.

## 1. Why Manage Multiple Accounts?

An engineer may work across:

- **A work account**: accessing workspace `acme-engineering`, repositories `checkout-api` and `infra-modules`.
- **A personal account**: accessing workspace `mai-labs`, repository `git-practice`.
- **Client projects**: each requiring separate permission boundaries, accounts, and handover processes.

These repositories may all reside on **the same domain `bitbucket.org`**, yet require different **keys and accounts**. If a single default key is configured for everything, Git might authenticate using an account that lacks permission on the target workspace. An even riskier case occurs when a developer mixes up target remotes and accidentally pushes company code to a personal repository where that account has write access.

The local-machine solution is to pair each account group with an **SSH Host alias** and a **dedicated key pair**, then use that alias in Git remote URLs.

```mermaid
flowchart LR
    A["Git on personal machine"] --> B{"Remote SSH URL"}
    B -->|"git@bb-work:..."| C["Host bb-work<br/>IdentityFile: work key"]
    B -->|"git@bb-personal:..."| D["Host bb-personal<br/>IdentityFile: personal key"]
    C --> E["SSH / ssh-agent<br/>signs challenge with private key"]
    D --> E
    E --> F["bitbucket.org<br/>verifies public key"]
    F --> G["Check permissions<br/>workspace / repository"]
```

**Two separate verification layers:**

1. **Authentication:** The server identifies which account a registered public key belongs to. The local private key signs a challenge to prove key ownership; the private key is never sent to Bitbucket.
2. **Authorization:** Whether the identified account has permission to **read** or **write** that repository. Successful SSH authentication does not mean you can push to every repository or bypass branch restrictions.

## 2. Three Components to Distinguish

| Component | What Is It? | Responsibility | Does It Store Private Keys? |
| --- | --- | --- | --- |
| **SSH key pair** | A pair of **private key** and **public key** | Cryptographically proves identity ownership | Private key is stored securely on the machine/secret vault; public key is registered in Bitbucket. |
| **`~/.ssh/config`** | SSH client configuration file | Selects hostname, user, key, and connection options by alias | Contains key **paths**, and should not contain secrets. |
| **`ssh-agent`** | Process/service managing SSH keys | Holds loaded keys in memory and performs signing, reducing passphrase prompts | Manages unlocked keys during a session/service; the session must be protected. |
| **Git remote** | Remote repository URL | Specifies the host, workspace, and repo Git connects to | Should never contain tokens/passwords. |
| **Git `user.name` and `user.email`** | Commit author metadata | Records identity inside commits | Not used for SSH login; does not determine repo permissions. |

Example URL:

```text
git@bb-work:acme-engineering/checkout-api.git
│   │        └─ workspace/repository on Bitbucket
│   └────────── alias name defined in ~/.ssh/config
└────────────── Bitbucket SSH user (typically git)
```

**`bb-work` is not a new Internet server name.** SSH config translates this alias to `bitbucket.org` and selects the corresponding private key. Writing `git@bitbucket.org:...` directly can bypass the work alias and cause SSH to try a different key.

## 3. Prerequisites and Inventorying Existing Configuration

Before modifying your machine:

1. Have two authorized Bitbucket Cloud accounts (work and personal in this example), each with access to its own repository.
2. Have Git and an OpenSSH client. Git Bash on Windows usually bundles OpenSSH; macOS/Linux typically include `ssh` out of the box.
3. Have permission to update SSH keys in **your own Bitbucket account** settings or through an organization-managed workflow.
4. Confirm each repository's remote URL from the **Clone** button in Bitbucket.
5. Ensure your personal machine is permitted to store company access keys per corporate device and security policies.

Check your tools:

```bash
git --version
ssh -V
ssh-add -l
```

- `git --version` confirms Git is installed.
- `ssh -V` shows which SSH client version is running.
- `ssh-add -l` lists identities currently held by the agent; a *no identities* message or agent connection error does not mean the machine lacks key files.

Inspect the OS user's `~/.ssh` directory before creating new keys. In Git Bash/macOS/Linux:

```bash
ls -la ~/.ssh
```

In PowerShell:

```powershell
Get-ChildItem -Force $HOME\.ssh
```

**Do not delete, move, overwrite, or print existing private keys.** Those keys may already serve other repositories or applications. If `config` already exists, read and edit only the relevant sections while keeping functional configurations intact.

> **Exercise rule:** Names like `bb-work`, `bb-personal`, `acme-engineering`, and `mai-labs` are examples only. Replace them with accounts, workspaces, and repos you are authorized to access.

## 4. Generating Dedicated SSH Key Pairs for Each Account

### 4.1. Choosing Clear Filenames

Example using **Ed25519** for two identities:

| Account | Local Private Key | Public Key Registered on Bitbucket |
| --- | --- | --- |
| Work | `~/.ssh/id_ed25519_bb_work` | `~/.ssh/id_ed25519_bb_work.pub` |
| Personal | `~/.ssh/id_ed25519_bb_personal` | `~/.ssh/id_ed25519_bb_personal.pub` |

Each public key should be registered to **exactly one intended account**. If Bitbucket reports a key is already registered/in use, inspect which account holds it and generate a new appropriate key instead of trying to share one key across two identities.

### 4.2. Generating Keys on Git Bash, macOS, or Linux

```bash
ssh-keygen -t ed25519 -C "work@example.com" -f ~/.ssh/id_ed25519_bb_work
ssh-keygen -t ed25519 -C "personal@example.com" -f ~/.ssh/id_ed25519_bb_personal
```

In these commands, the email after `-C` is only a **key label/comment**; it does not automatically link or log in to a Bitbucket account. You may use labels like `"laptop-work-2026"` if organization rules permit.

SSH will prompt for a **passphrase** for the private key. Set a strong passphrase to protect the key if the file is copied, and use `ssh-agent` to minimize repeated typing. If SSH warns that the target file already exists and asks to overwrite, **choose no**, check filenames, and pick another name.

On Windows PowerShell, you can use the same OpenSSH tool if installed:

```powershell
ssh-keygen -t ed25519 -C "work@example.com" -f "$HOME\.ssh\id_ed25519_bb_work"
ssh-keygen -t ed25519 -C "personal@example.com" -f "$HOME\.ssh\id_ed25519_bb_personal"
```

If you run Git Bash with Git's bundled SSH alongside PowerShell with Windows OpenSSH, the two programs may talk to **different agents**. A later section covers verifying this; stick to one consistent environment for the exercises.

**Keep private keys safe:** Files **without `.pub`** are private keys; never upload them to Git, Bitbucket, wikis, chat, CI logs, or attachments. Only the **public key** is sent to Bitbucket.

### 4.3. Registering Public Keys on the Right Accounts

In Git Bash/macOS/Linux, view the work public key:

```bash
cat ~/.ssh/id_ed25519_bb_work.pub
```

Similarly for the personal account:

```bash
cat ~/.ssh/id_ed25519_bb_personal.pub
```

In Bitbucket Cloud:

1. Sign in to the **work account**.
2. Open personal account settings and locate **SSH keys**; menu names/locations may vary with UI updates.
3. Add the public key from `id_ed25519_bb_work.pub`, set a machine-identifying label, and save.
4. Sign out or switch sessions to ensure you are in the **personal account**, then add the public key from `id_ed25519_bb_personal.pub` to the personal account.
5. Verify both entries reside in their respective accounts. Never submit private keys at any step.

**Distinguishing account SSH keys from repository access keys:** Keys registered in a user account authenticate a user identity. Keys added at the repository/project level (where supported) have different scopes and permissions, typically for automated access; do not use them instead of personal keys when the goal is managing two user accounts. Always check the exact permissions of each key type in your Bitbucket version's docs.

## 5. Writing `~/.ssh/config` to Select the Right Account

This is the core mechanism: **two aliases pointing to the same hostname while selecting two different private keys**.

### 5.1. Sample Configuration

Open or create `~/.ssh/config` in a text editor, save as UTF-8, and ensure no `.txt` extension is added. Example:

```sshconfig
# Bitbucket Cloud - work account
Host bb-work
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bb_work
    IdentitiesOnly yes

# Bitbucket Cloud - personal account
Host bb-personal
    HostName bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bb_personal
    IdentitiesOnly yes
```

| Directive | Effect |
| --- | --- |
| `Host bb-work` | Defines a local alias used in Git/SSH commands. |
| `HostName bitbucket.org` | Actual server to establish the connection with. |
| `User git` | SSH user for Git on Bitbucket Cloud, **not your Atlassian account username**. |
| `IdentityFile ...` | Specifies the private key corresponding to the alias. |
| `IdentitiesOnly yes` | Prevents SSH from offering other identities loaded in the agent; helps avoid picking the wrong account when the agent holds multiple keys. |

**Pick clear, meaningful alias names**, such as `bb-customer-a` and `bb-company`. Aliases exist only in this machine's config file; teammates do not need identical aliases if they manage SSH differently.

If the file already contains `Host *` blocks or rules for `bitbucket.org`, check block ordering and effective values: OpenSSH applies options from matching `Host` blocks, and for most options the first value encountered wins. Place specific rules before generic ones to prevent unintended overrides.

### 5.2. Verifying SSH Reads the Configuration Properly

```bash
ssh -G bb-work
ssh -G bb-personal
```

`ssh -G` prints the resolved SSH configuration; inspect `hostname`, `user`, `identityfile`, and `identitiesonly`. For instance, `bb-work` should show `hostname bitbucket.org` and the path to `id_ed25519_bb_work`.

This command verifies **local configuration**; it does not contact the server for authentication and does not prove the account has repository access.

**File permissions:** On macOS/Linux/compatible OpenSSH setups, protect the directory and files:

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/config
chmod 600 ~/.ssh/id_ed25519_bb_work
chmod 600 ~/.ssh/id_ed25519_bb_personal
```

Private key permissions must not be readable by other users. On Windows, file ACLs depend on how OpenSSH is installed and the filesystem; Git Bash's `chmod` **does not necessarily fix Windows ACLs**, so follow OpenSSH/IT guidance if the client complains about overly permissive key access.

### 5.3. Checking the Host Key Before First Connection

The first time SSH connects to `bitbucket.org`, the client may ask whether to trust the server's **host key**. This key verifies **the server**, unlike the personal SSH keys you just generated.

Compare the host key fingerprint against **official Atlassian documentation** or a trusted source provided by your administrators before accepting. If SSH warns that the host key changed unexpectedly, stop and investigate the reason. **Never set `StrictHostKeyChecking no` to bypass warnings**.

Do not rely solely on `ssh-keyscan` output as proof that a server is trustworthy: the tool only fetches whatever key the endpoint returns without verifying that the endpoint is the intended server.

## 6. Loading Keys into `ssh-agent`

For passphrase-protected keys, `ssh-agent` lets you authenticate multiple times without re-entering the passphrase on every connection within a managed session. **The agent does not replace SSH config**: config selects which key to use for a host; the agent facilitates using that key.

### 6.1. On Git Bash/macOS/Linux

If an agent is not yet running in the current terminal environment, you can start an agent session:

```bash
eval "$(ssh-agent -s)"
```

Load both keys:

```bash
ssh-add ~/.ssh/id_ed25519_bb_work
ssh-add ~/.ssh/id_ed25519_bb_personal
ssh-add -l
```

`ssh-add` may prompt for passphrases. `ssh-add -l` lists fingerprints of loaded keys without printing private keys. On some OSes, a desktop/keychain or system service already manages an agent; **do not start a second agent** if the existing one works.

If you want to unload **one** key from the agent:

```bash
ssh-add -d ~/.ssh/id_ed25519_bb_personal
```

This removes only that identity from the agent; it does not delete files from disk and does not revoke the public key registered on Bitbucket. Avoid running `ssh-add -D` indiscriminately on machines holding keys used by other applications, as it removes all identities from the active agent.

### 6.2. On Windows

There are two common approaches, and you should **pick one consistently**:

**Method 1 – Git Bash and the agent inside a Git Bash session**

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_bb_work
ssh-add ~/.ssh/id_ed25519_bb_personal
ssh-add -l
```

**Method 2 – Windows OpenSSH Authentication Agent service**

In PowerShell, check:

```powershell
Get-Service ssh-agent
```

If the service is not running, a system administrator or user with appropriate privileges can enable/start it per machine policy; then use OpenSSH `ssh-add` from the same toolset to load keys. Example on a machine where the service is configured:

```powershell
ssh-add "$HOME\.ssh\id_ed25519_bb_work"
ssh-add "$HOME\.ssh\id_ed25519_bb_personal"
ssh-add -l
```

If PowerShell cannot connect to the agent, check the service status. If Git Bash does not see keys loaded from PowerShell or vice versa, the two programs are likely using **different SSH clients/agents**, not wrong keys. Determine which SSH binary Git invokes and align the client across your IDE and terminal before debugging further.

**Agent session security:** An agent retains signing capability while keys are loaded; passphrase-protected keys and screen locks remain essential. Sign out or lock your machine when stepping away, and unload keys from the agent when ending shared sessions.

## 7. Using Host Aliases in Git Remotes

After generating keys, registering public keys, writing the config, and preparing the agent, ensure **Git URLs use the right alias**. SSH does not infer your work account simply because a repository lives in a work workspace.

### 7.1. Cloning Each Repository

Suppose two authorized repos exist:

```text
Work:     acme-engineering/checkout-api
Personal: mai-labs/git-practice
```

Replace the `bitbucket.org` hostname in the standard SSH URL with the `bb-work` or `bb-personal` alias:

```bash
# Clone work repository
git clone git@bb-work:acme-engineering/checkout-api.git

# Clone personal repository
git clone git@bb-personal:mai-labs/git-practice.git
```

Git invokes SSH for the alias; SSH config maps the alias to `bitbucket.org` along with the designated key. Everything after the colon remains the **real workspace/repo** on Bitbucket. Do not copy placeholder URLs verbatim into corporate systems.

### 7.2. Updating the Remote URL of an Already Cloned Repository

If a repo was cloned with the default address:

```text
git@bitbucket.org:acme-engineering/checkout-api.git
```

Inside the **work repo** to update, inspect first:

```bash
git status
git remote -v
```

After confirming the URL matches the right workspace and repo, update remote `origin`:

```bash
git remote set-url origin git@bb-work:acme-engineering/checkout-api.git
git remote -v
git ls-remote origin
```

For the personal repo, do the same using `git@bb-personal:mai-labs/git-practice.git`. `git remote set-url` only modifies the **connection address**; it does not alter commits, branches, upstream tracking, or server-side permissions.

If multiple remotes exist (e.g., `origin` and `upstream`), check each URL; do not assume all remotes in the same repo share one account.

### 7.3. Setting Commit Author Identity Per Repository

SSH keys handle **connection authentication**, whereas commit metadata is controlled by `git config`. Inside the work repo:

```bash
git config --local user.name "Work Developer"
git config --local user.email "work@example.com"
git config --local user.name
git config --local user.email
```

Inside the personal repo:

```bash
git config --local user.name "Personal Developer"
git config --local user.email "personal@example.com"
```

Replace with valid names/emails per policy. `--local` settings live inside that specific repo and override `--global` settings. Commit email addresses should match an identity approved by the team, though **changing `user.email` does not change which SSH account** the server authenticates.

To check which Git config file supplies a value:

```bash
git config --show-origin --get user.email
git config --show-origin --get user.name
```

## 8. Verifying Account, Read Access, and Write Access

Verify across three layers: **configuration → authentication → repository authorization**.

### 8.1. Verifying the SSH Alias

```bash
ssh -G bb-work
ssh -G bb-personal
```

Check each `identityfile` and `hostname`; if wrong, fix `~/.ssh/config` before continuing.

### 8.2. Verifying SSH to Bitbucket

```bash
ssh -T git@bb-work
ssh -T git@bb-personal
```

Bitbucket Cloud may return a message confirming you authenticated with an SSH key and noting that **interactive shell access is disabled**. Read **the message text**, rather than judging solely by exit code; because the Git server does not provide a shell, a non-zero exit code in some cases does not mean the key is wrong.

A successful `ssh -T` message also **may not clearly display the account name** or confirm repository permissions. To verify it maps to the intended account, cross-check the public key on each account's SSH keys page and test access to a private repository that only the intended account can access.

### 8.3. Verifying Repository Read Permission

Inside the work clone:

```bash
git remote -v
git ls-remote origin
```

If `git ls-remote origin` returns a list of refs/commits, you can read the remote via the current configuration. If it succeeds while the URL points to a different repo, that is **not** valid verification for the intended repository; compare the remote against Bitbucket's Clone URL.

To catch cases where the wrong work/personal account is selected, you can test:

```bash
git ls-remote git@bb-work:acme-engineering/checkout-api.git
git ls-remote git@bb-personal:mai-labs/git-practice.git
```

Use only repositories you are permitted to access. If both accounts have access to the same repo, a successful read alone does not distinguish identities; verify registered keys per account and debug SSH per Section 10.

### 8.4. Safely Verifying Write Permission

Read success **does not prove push permission**. In a demo repo where you are permitted to create branches:

```bash
git switch -c test/ssh-account-check
```

Add a harmless note file using an editor, then:

```bash
git add ssh-account-check.md
git diff --cached
git commit -m "docs: verify SSH account routing"
git push -u origin test/ssh-account-check
```

This example assumes you created `ssh-account-check.md` before `git add` and already configured Git identity. Inspect the branch on Bitbucket; verify the workspace, repository name, and commit SHA. If you lack push permission, **do not** test against a protected `main` branch and do not attempt to bypass branch restrictions; ask a maintainer for valid permissions or use a sandbox repo.

### 8.5. Verification Summary Table

| Check | What It Proves | What It Cannot Conclude |
| --- | --- | --- |
| `ssh -G bb-work` | Alias resolves to the right hostname/key | Whether key is registered or has repo permissions. |
| `ssh-add -l` | Agent holds loaded keys | Whether Git actually uses the right key or which account it maps to. |
| `ssh -T git@bb-work` | Server accepts the SSH mechanism | Permission to push to any repository. |
| `git ls-remote origin` | Read permission on the remote if URL is verified | Branch write permission. |
| `git push` to an allowed test branch | Write permission on that branch at test time | Permission to bypass reviews/merge checks or deploy. |

## 9. SSH Key Security and Lifecycle

Every key carries real access. In DevOps workflows, impact goes beyond reading code: pushing to certain branches can trigger CI, webhooks, or release pipelines. Keys therefore require lifecycle management.

### 9.1. Core Principles

- **One key per clear identity/purpose:** Separate work accounts, personal accounts, and where policy requires, separate devices. Never share a single private key across a team.
- **Passphrases and file permissions:** Protect private keys on disk; register only public keys in Bitbucket.
- **Least-privilege accounts:** SSH authenticates identity, while workspace/repository/branch permissions must be granted according to actual roles.
- **Never store keys in Git:** Never commit `~/.ssh`, private key files, tokens, CI/CD secrets, or unencrypted backups.
- **Verify remotes before pushing:** Especially when switching between corporate repos, personal repos, or multiple client projects.
- **Device hygiene:** Lock screens, keep SSH clients and OS updated, and use organization-approved key managers where available.
- **Do not conflate account keys with deploy keys:** Automation should use dedicated, managed authentication methods with appropriate permissions rather than relying on an employee's personal key.

### 9.2. Rotating Keys When Replacing a Device or Suspecting Exposure

Proactive rotation workflow:

1. Identify all accounts, repos, and integrations using the old key.
2. Generate a new key pair with a distinct filename, protected by a passphrase.
3. Register the **new public key** on the right Bitbucket account.
4. Update `IdentityFile` in `~/.ssh/config` and load the new key into the agent.
5. Verify `ssh -T`, `git ls-remote`, and permitted Git operations.
6. Remove the **old public key** from the Bitbucket account; unload it from the agent, remove old private key copies per security policy, and confirm no connections still rely on it.
7. Update device/ownership records and log the rotation date per organization rules.

If a private key is suspected of exposure, **revoke the affected key immediately** per incident response procedures, then issue a new key and inspect relevant logs/events; never delay revocation for convenience. Unloading a key from `ssh-agent` **does not revoke Bitbucket access** as long as the corresponding public key remains registered.

### 9.3. When Leaving a Project or Company

Workspace or account administrators must revoke repository permissions and disable keys/accounts no longer authorized. For projects relying on a personal key in CI/CD, **replace the pipeline's authentication method** before or during an approved handover, re-test runners/webhooks/deployments, and revoke the old key.

Never transfer access by sending a private key to a successor. Each recipient should have their own auditable identity and key.

## 10. Troubleshooting Common Errors

### 10.1. Diagnostic Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Permission denied (publickey)` | Wrong alias/key, public key not registered, agent lacks needed key, or different SSH client config | Check `ssh -G`, keys in Bitbucket, `ssh-add -l`, `ssh -T`; verify which client is active. |
| `Too many authentication failures` | SSH offers too many keys before finding the right one | Set `IdentityFile` and `IdentitiesOnly yes` per alias; check config order. |
| `Could not open a connection to your authentication agent` | Agent not running or terminal points to the wrong agent | Start/inspect the agent matching your OS and SSH client. |
| `No such identity` | `IdentityFile` path is wrong or file does not exist | Check private key filename and path; never point `IdentityFile` to a `.pub` file. |
| `Repository not found` or `403` | SSH may authenticate, but the account lacks access or workspace/slug is wrong | Check Clone URL, verify which account owns the key, repo permissions, and private status. |
| `Host key verification failed` | Missing `known_hosts` entry, untrusted fingerprint, or changed key | Verify fingerprint via a trusted source and handle valid changes properly; do not disable host key checks. |
| Pushing to an unintended account | Remote still uses `git@bitbucket.org` or the wrong alias | Run `git remote -v` and fix the URL before pushing. |
| Commits show personal email in a work repo | Incorrect local/global `user.email` | Set `git config --local user.email` in the repo; SSH authentication is separate. |
| SSH works from terminal but fails in IDE | IDE invokes a different SSH binary, config, or agent | Check which SSH client Git/IDE uses and its `~/.ssh/config` path. |
| Push rejected due to branch restriction | Repo access exists, but direct push to target branch is blocked | Create a feature branch and PR per policy; do not force-push to main branches. |
| Key already in use on another account | Reused public key when registering multiple identities | Keep key pairs independent and register each to its intended account. |

### 10.2. Systematic Diagnostics Without Exposing Information

Inside the failing repo:

```bash
git remote -v
git config --show-origin --get user.email
git branch --show-current
ssh -G bb-work
ssh-add -l
ssh -T git@bb-work
git ls-remote origin
```

If it still fails, use debug mode **in a trusted environment**:

```bash
ssh -vT git@bb-work
```

Look for lines showing which key files are tried and which auth methods are attempted. When asking for help, share only necessary log excerpts and **redact usernames, personal paths, repo names, internal IPs, tokens, or sensitive details**. Standard SSH debug output does not print private keys, yet logs may still expose infrastructure metadata that needs protection.

On Windows, check whether Git is configured to invoke a different SSH client:

```bash
git config --show-origin --get core.sshCommand
```

If Git Bash and PowerShell behave differently, check which `ssh` binary takes precedence in `PATH` and check the corresponding agent status. **Do not bulk-delete SSH configs or alter machine-wide environment variables** just to fix one repo; prefer fixing the alias/remote or scoping client settings appropriately.

### 10.3. Quick Decision Flow

```mermaid
flowchart TD
    A["Git push/fetch fails"] --> B{"Does origin URL use<br/>the right alias?"}
    B -- "No" --> C["Check Clone URL<br/>and intentionally fix remote"]
    C --> B
    B -- "Yes" --> D{"Does ssh -G point to<br/>the right IdentityFile?"}
    D -- "No" --> E["Fix ~/.ssh/config,<br/>check file permissions"]
    E --> D
    D -- "Yes" --> F{"Does ssh -T authenticate?"}
    F -- "No" --> G["Check key on<br/>account and ssh-agent"]
    G --> F
    F -- "Yes" --> H{"Does git ls-remote<br/>succeed on right repo?"}
    H -- "No" --> I["Check workspace,<br/>slug, and Read permission"]
    H -- "Yes" --> J["Check Write permission,<br/>branch restrictions, PR"]
```

## 11. Real-World Scenario: Separating Work and Personal Projects

### Context

Mai has a work account with private repo `acme-engineering/checkout-api` and a personal account with private repo `mai-labs/git-practice`. Both live on Bitbucket Cloud. Mai's machine currently has a default key `id_ed25519` registered with her personal account. When Mai clones the work repo using `git@bitbucket.org:acme-engineering/checkout-api.git`, SSH may pick the personal key and report no access.

### Solution

1. Mai keeps her existing personal key and generates a **new work key pair** `id_ed25519_bb_work`.
2. Mai registers the new public key on her work account following standard procedures.
3. Mai configures `bb-work` to use `id_ed25519_bb_work` and `bb-personal` to use her personal key in SSH config.
4. Mai updates the work repo's remote URL to `git@bb-work:acme-engineering/checkout-api.git`.
5. Mai runs `ssh -G bb-work`, `ssh -T git@bb-work`, and `git ls-remote origin`, and checks permissions in Bitbucket.
6. Mai sets `user.name` and `user.email` locally in the repo so work commits carry proper metadata.
7. When contributing code, Mai creates a feature branch and PR complying with workspace branch restrictions and merge checks.

The expected outcome is two repos using **two independent key pairs**, clearly separated remote URLs, and write permissions applied only where authorized. Using Bitbucket Pipelines in a repo does not change Git authentication requirements; pipelines have separately managed identities, permissions, and secrets.

## 12. Hands-On Exercise

**Scenario:** You are provided two demo Bitbucket accounts or two valid test environments, each owning a separate private repository. The objective is to clone and access each repo using the right key without altering main-branch permissions.

### Part A — Identity Setup

1. Check `git --version`, `ssh -V`, existing SSH config contents, and existing keys **without printing private keys**.
2. Generate two distinctly named Ed25519 key pairs with passphrases.
3. Register each public key on its intended Bitbucket account; record the label and public key fingerprint if needed for reference.
4. Write `~/.ssh/config` with aliases `bb-work` and `bb-personal`; use `ssh -G` to verify the `IdentityFile` paths.
5. Start or reuse the active agent, load both keys, and verify with `ssh-add -l`.

### Part B — Git Connectivity

1. Clone the work repository using the URL with `bb-work`.
2. Clone the personal repository using the URL with `bb-personal`.
3. In each repo, verify `git remote -v` and `git ls-remote origin`.
4. Set appropriate `git config --local user.name` and `user.email` for each repo.
5. If granted write access, create a test branch, add a harmless Markdown file, commit, and push; open a PR into the main branch only per policy.

### Part C — Simulated Error Handling

Suppose the work repo currently has the remote:

```text
origin  git@bitbucket.org:acme-engineering/checkout-api.git (fetch)
origin  git@bitbucket.org:acme-engineering/checkout-api.git (push)
```

Explain why this remote **does not guarantee** selecting the work key in a two-alias configuration. Provide the command to update the remote and the follow-up verification commands, without actually pushing to a company repo if unauthorized.

### Acceptance Criteria

| Criterion | Acceptable Evidence |
| --- | --- |
| Separated keys | Two public keys registered on the right accounts; private keys not shared. |
| Clear aliases | `ssh -G` for each alias shows the expected `HostName` and `IdentityFile`. |
| Working agent | `ssh-add -l` lists loaded key fingerprints (when an agent is used). |
| Correct remotes | `git remote -v` displays the intended alias and real workspace/repo. |
| Read access | `git ls-remote origin` succeeds on repos the learner is authorized to read. |
| Write access (if permitted) | Test branch and commit appear on the right repo without bypassing main-branch rules. |
| Commit metadata | `user.name`/`user.email` configured individually per repo. |
| Security | Submitted evidence contains no private keys, passphrases, or tokens. |

If you only have **one Bitbucket account**, you can still draft a sample `~/.ssh/config` and analyze the routing flow, though you cannot practically demonstrate authenticating with **two separate accounts**. Note that limitation in your exercise results, and do not create accounts in violation of organization policy.

## 13. Self-Check Questions

**1. Why are Host aliases still needed when two accounts both live on `bitbucket.org`?**  
Because the server domain name does not distinguish accounts. Aliases let SSH pick the right `IdentityFile` per remote URL.

**2. Which file must `IdentityFile` point to?**  
The local private key (e.g., `id_ed25519_bb_work`), **not** the `.pub` file. The `.pub` file is registered on Bitbucket.

**3. How does `IdentitiesOnly yes` help when the agent holds many keys?**  
It limits the SSH identities offered to the server to those specified in the config, reducing wrong-key attempts or hitting authentication failure limits.

**4. Can `ssh-add -l` prove which account Bitbucket will authenticate?**  
No. It only lists keys loaded in the agent. You must inspect the alias/`IdentityFile`, which account holds the registered public key, and repository permissions.

**5. Why can `git push` still be rejected after `ssh -T` succeeds?**  
SSH only authenticates identity; repository write permissions and branch restrictions/merge checks are separate control layers.

**6. Does setting `git config --local user.email` change the SSH account?**  
No. That setting only controls commit metadata. The SSH account depends on the key used and how the server maps the public key.

**7. When rotating a work key, should you delete the old key before testing the new key?**  
During a planned rotation, typically add and verify the new key first, then revoke the old key. If the old key is suspected of compromise, revoke it immediately per incident response procedures.

**8. Why should a personal SSH key not be used as a shared credential for Bitbucket Pipelines or runners?**  
Because automation access would depend on an individual, making governance and revocation difficult; use organization-approved, least-privilege integration authentication instead.

## Summary

When managing multiple Bitbucket accounts on the same machine, separate your **SSH key pairs**, define **Host aliases in `~/.ssh/config`**, manage key sessions with **`ssh-agent`**, and configure **Git remote URLs** with the matching alias. After authentication, verify access permissions at the workspace/repository/branch level and configure `user.name`/`user.email` separately for commit metadata. Performing these checks before pushing code prevents account mix-ups, preserves auditability, and protects your team's collaboration, code review, and CI/CD workflows.
