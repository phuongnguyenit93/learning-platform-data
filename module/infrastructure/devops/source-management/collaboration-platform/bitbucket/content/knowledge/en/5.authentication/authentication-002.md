# Creating and Registering a Personal SSH Key

> **Module:** `COLLABORATION_BITBUCKET` — organizing development collaboration on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, and code reviews; using merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases.  
> **Chapter:** Authentication  
> **Scope:** Bitbucket **Cloud** and Git over SSH from Windows, macOS, or Linux. This lesson covers **personal SSH keys** for developers and does not replace guides for Pipelines, repository/project access keys, or commit signing.

## Learning Objectives

Upon completing this lesson, you will be able to:

1. Explain the differences between a **private key**, **public key**, **passphrase**, **ssh-agent**, and **SSH host key**.
2. Generate an Ed25519 key pair for a personal machine and register the **correct public key** in your Bitbucket Cloud account.
3. Verify SSH authentication, copy an SSH clone URL, and use Git with a repository to which you have been granted access.
4. Select the right key when a machine holds multiple accounts or multiple Git services.
5. Troubleshoot common errors and revoke/rotate keys when needed.

## 1. How Does a Personal SSH Key Work?

Git can connect to Bitbucket over HTTPS or SSH. With SSH, the developer's machine holds the **private key**, while the Bitbucket account stores the corresponding **public key**. When connecting, the SSH client proves it possesses the private key **without sending the private key's contents** to Bitbucket.

```mermaid
flowchart LR
    DEV["Developer's machine"] --> AG["SSH client / ssh-agent"]
    AG -->|Uses local private key| SSH["Bitbucket SSH server"]
    PUB["Public key (.pub)"] -->|Registered in account| ACCOUNT["Personal Bitbucket SSH keys"]
    ACCOUNT --> SSH
    SSH --> WHO{"Identity authenticated?"}
    WHO -- "No" --> DENY["Permission denied (publickey)"]
    WHO -- "Yes" --> AUTH{"Permitted for repository/branch?"}
    AUTH -- "Yes" --> OK["Clone, fetch, or push per permissions"]
    AUTH -- "No" --> R["Git operation rejected"]
```

| Concept | Storage Location and Role | Rule |
| --- | --- | --- |
| **Private key** | File on the user's machine, e.g., `id_ed25519_bitbucket_work`; used to prove identity | **Keep strictly secret**; never paste into web forms, chat, PRs, tickets, pipelines, or repositories |
| **Public key** | Same-named file with `.pub` extension; added to the Bitbucket account | Safe to register/share publicly for its intended purpose |
| **Passphrase** | Secret phrase protecting the private key at rest on disk | Use a strong passphrase and keep it secret; it is not your Atlassian password |
| **ssh-agent** | Process managing loaded private keys during a session | Reduces passphrase prompts, but does not grant Bitbucket permissions |
| **Host key** | Public key of the Bitbucket SSH server | Compare its fingerprint with Atlassian sources to avoid connecting to the wrong server |
| **`known_hosts`** | List of verified SSH servers on the personal machine | Completely different from the user's public key |
| **Repository permissions** | Permissions determined by workspace/project/repository settings in Bitbucket | Successful SSH auth does not automatically allow pushing or merging |

For example, suppose a developer has Read access to `checkout-api` but no Write access: `ssh -T` can authenticate successfully and `git clone` works, while `git push` is rejected. Merging a pull request is also governed by branch restrictions, approvals, and merge checks. SSH only handles the **identity authentication** layer and does not replace those control layers.

### Distinguishing Personal Keys from Other Key Types

- **Personal SSH key:** placed in **Personal Bitbucket settings → SSH keys**, used by the Git CLI under the identity of the signed-in **person**.
- **Repository/Project access key:** typically a **read-only SSH key** for machines, jobs, or integrations cloning/fetching code.
- **Repository/Project/Workspace access token:** scoped access tokens for Git/API and automation; a different mechanism from SSH keys.
- **Pipelines SSH key:** key used by CI/CD jobs when communicating with external servers; should not be an employee's personal private key.
- **SSH signing key:** used for signing commits/tags; not automatically enabled just because an SSH key is registered for Git authentication.
- **Web login and MFA:** continue to follow Atlassian account policy; SSH does not replace multi-factor authentication in the web UI.

## 2. Preparing the Device and Checking Existing Keys

Prerequisites: the machine has a Git/OpenSSH client, you can sign in to Bitbucket Cloud with your own account, and you have been granted access to the target repository. If your organization mandates specific key algorithms, lifetimes, device provisioning, or credential storage, follow that policy.

Check your tools:

```bash
# macOS / Linux / Git Bash
git --version
ssh -V
command -v ssh-keygen
ls -la ~/.ssh/
```

```powershell
# Windows PowerShell
git --version
ssh -V
Get-Command ssh-keygen
Get-ChildItem -Force "$HOME\.ssh" -ErrorAction SilentlyContinue
```

The `.ssh` directory may already contain `id_rsa`, `id_ed25519`, `known_hosts`, or `config` used for other services. **Do not overwrite** any existing key file. The examples throughout use a new key pair named `id_ed25519_bitbucket_work` for easy device identification and revocation.

**Recommended algorithm:** Ed25519 via `ssh-keygen -t ed25519`. This is the standard choice for modern OpenSSH; `-b 4096` is not needed with Ed25519. If your device or corporate policy does not support it, choose another algorithm per security guidance; avoid DSA or deprecated algorithms.

## 3. Generating a Key Pair on macOS and Linux

Run this on **your own personal machine**, not on a Bitbucket server or CI/CD runner.

```bash
# Create the directory if needed and restrict access permissions
mkdir -p ~/.ssh
chmod 700 ~/.ssh

# Replace the example email with the email you use to identify the key
ssh-keygen -t ed25519 -C "developer@example.com" \
  -f ~/.ssh/id_ed25519_bitbucket_work
```

When prompted for a passphrase, enter a long password and confirm it. The tool creates:

```text
~/.ssh/id_ed25519_bitbucket_work       ← private key: keep strictly secret
~/.ssh/id_ed25519_bitbucket_work.pub   ← public key: register in Bitbucket
```

The email after `-C` is merely a **comment** to help tell keys apart; it is not proof of account ownership and does not have to match an SSH username field. If the tool asks whether to overwrite an existing key, **stop and choose a new name** rather than deleting the old key.

### Starting `ssh-agent` and Loading the Private Key

```bash
# Only start a new agent if the current shell session lacks a usable agent
eval "$(ssh-agent -s)"

chmod 600 ~/.ssh/id_ed25519_bitbucket_work
ssh-add ~/.ssh/id_ed25519_bitbucket_work

# Verify the agent holds the fingerprint of the newly loaded key
ssh-add -l
```

On macOS, an agent may already be managed by the OS; if `ssh-add` works, there is no need to start a new agent. `ssh-add -l` lists fingerprints without printing private keys.

## 4. Generating a Key Pair on Windows

Use **PowerShell** and the Windows OpenSSH client:

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.ssh" | Out-Null

ssh-keygen -t ed25519 -C "developer@example.com" -f "$HOME\.ssh\id_ed25519_bitbucket_work"
```

After entering a passphrase, the two files are saved in `C:\Users\<username>\.ssh`. On Windows, PowerShell supports the `$HOME\.ssh` path as shown. Do not open or share the private key file just to "inspect its contents."

### Loading the Key into OpenSSH Authentication Agent

```powershell
Get-Service ssh-agent

# If the service is permitted to run and you have sufficient privileges
Start-Service ssh-agent

ssh-add "$HOME\.ssh\id_ed25519_bitbucket_work"
ssh-add -l
```

If `ssh-agent` is disabled or `Start-Service` reports insufficient permissions, contact your device administrator to configure the Windows **OpenSSH Authentication Agent**. Do not override corporate machine policies on your own. Do not confuse `ssh-agent` with `sshd`: `sshd` is the SSH server and does not need to be enabled just to clone/push to Bitbucket.

If you use Git Bash instead of PowerShell, you can start an agent in Git Bash with `eval "$(ssh-agent -s)"` and load the key with `ssh-add ~/.ssh/id_ed25519_bitbucket_work`. When multiple OpenSSH/agent binaries exist (Windows OpenSSH, Git Bash, PuTTY/Pageant), check which one Git uses; Agent A does not always share keys with Agent B.

## 5. Copying the Right Public Key

On macOS/Linux/Git Bash:

```bash
cat ~/.ssh/id_ed25519_bitbucket_work.pub
ssh-keygen -lf ~/.ssh/id_ed25519_bitbucket_work.pub
```

On Windows PowerShell:

```powershell
Get-Content "$HOME\.ssh\id_ed25519_bitbucket_work.pub"
Get-Content "$HOME\.ssh\id_ed25519_bitbucket_work.pub" | Set-Clipboard
ssh-keygen -lf "$HOME\.ssh\id_ed25519_bitbucket_work.pub"
```

An OpenSSH public key has a **single-line** format:

```text
ssh-ed25519 <base64-string-of-public-key> developer@example.com
```

This is only an **illustrative format**, not a key that can be used for authentication. When registering, copy the **entire actual line** from the `.pub` file. The fingerprint from `ssh-keygen -lf` helps identify the right key among multiple keys.

**Rule to avoid mistakes:** `id_ed25519_bitbucket_work` is the **private key**, while `id_ed25519_bitbucket_work.pub` is the **public key**. You only put the second file into Bitbucket's SSH key field.

## 6. Registering a Personal SSH Key in Bitbucket Cloud

According to Atlassian's Bitbucket Cloud guide:

1. Sign in to your personal account at [bitbucket.org](https://bitbucket.org/).
2. Select the **Settings** (gear) icon → **Personal Bitbucket settings**.
3. Under **Security**, open **SSH keys**. You can also go directly to the [personal SSH keys page](https://bitbucket.org/account/settings/ssh-keys/) while signed in to the right account.
4. Select **Add key**.
5. Enter a meaningful **Label**, such as `Company Laptop – Windows – 2026` or `Work MacBook – Dev`.
6. Paste the **public key** from `id_ed25519_bitbucket_work.pub` into the **Key** field.
7. Choose **Expiry** per policy: a specific expiration date or `No expiry` if policy permits. Bitbucket Cloud's UI supports setting an expiration date for personal SSH keys.
8. Select **Add key**, and confirm the key appears in the list with the expected Label and Expiry.

**Do not paste this public key into `Repository settings → Access keys`** if your goal is to use Git under your **personal identity**. Repository/project access keys have a different scope and are typically read-only.

### If Bitbucket Rejects the Key

| Message | Resolution |
| --- | --- |
| `That SSH key is invalid` | Reopen the `.pub` file; copy the complete line in `ssh-ed25519 ...` format without pasting the private key or truncated text |
| `Someone has already registered that SSH key` | The key is already registered on another account/entity; check where it is registered and prefer generating a **new key pair** |
| `SSH keys must be unique` | Bitbucket Cloud enforces uniqueness across incompatible key registration scopes; do not share one personal key across two accounts |
| **Add key** is missing | Verify you are signed in to the right account and are in **Personal Bitbucket settings**, not project/repository settings |

Generating **a separate key pair per device** makes it easy to revoke a specific machine if it is lost or replaced. Never share a single private key across multiple employees.

## 7. Configuring the SSH Client to Select the Right Key

When a machine holds multiple private keys, OpenSSH may try an unintended key. To pin the key used with Bitbucket Cloud, add the following to `~/.ssh/config` (macOS/Linux/Git Bash) or `$HOME\.ssh\config` (Windows OpenSSH):

```sshconfig
Host ssh.bitbucket.org
    HostName ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes
    AddKeysToAgent yes
```

**Meaning:**

- `HostName ssh.bitbucket.org`: the SSH server currently used in Bitbucket Cloud documentation.
- `User git`: the SSH connection account used for Git, **not** your Atlassian UI login username.
- `IdentityFile`: path to the **private key**, without `.pub`.
- `IdentitiesOnly yes`: restricts offered keys, useful when the agent holds many keys.
- `AddKeysToAgent yes`: allows the client to load the key into the agent if supported.

**Do not overwrite an existing `config` file.** Merge the new block, check for duplicate `Host` entries, and avoid breaking GitHub or other server configs. On macOS/Linux, you can run `chmod 600 ~/.ssh/config` to protect the config file.

### Two Bitbucket Accounts on the Same Machine

Use **two different key pairs** and separate aliases:

```sshconfig
Host bitbucket-work
    HostName ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes

Host bitbucket-personal
    HostName ssh.bitbucket.org
    User git
    IdentityFile ~/.ssh/id_ed25519_bitbucket_personal
    IdentitiesOnly yes
```

Example cloning via your local alias:

```bash
git clone git@bitbucket-work:acme-engineering/checkout-api.git
```

`bitbucket-work` is an alias in `~/.ssh/config` on your **local machine**, not a host provided by Atlassian. The work public key must be registered on the **work account** and the personal public key on the **personal account**; do not share one key.

## 8. Verifying the Host Key and SSH Authentication

SSH has two layers of trust: your machine must know it is connecting to the real **Bitbucket SSH host**, and then Bitbucket verifies the registered **personal public key**.

### 8.1. Verifying the Host Key on First Connection

On the first SSH run, your machine may ask to accept the host key/fingerprint of `ssh.bitbucket.org`. **Before agreeing**, compare the fingerprint against [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/), or an approved host-key source from your organization's administrators.

Do not blindly accept a mismatched fingerprint, do not work around it with `StrictHostKeyChecking=no`, and do not pipe `ssh-keyscan` output into `known_hosts` without verification. If you see `REMOTE HOST IDENTIFICATION HAS CHANGED`, stop and investigate the cause before editing `known_hosts`.

### 8.2. Testing SSH Login

After registering the public key and loading the private key:

```bash
ssh -T git@ssh.bitbucket.org
```

A successful message typically looks like:

```text
authenticated via ssh key.
You can use git to connect to Bitbucket.
Shell access is disabled
```

The line **"Shell access is disabled" is normal**: Bitbucket supports Git over SSH and does not provide an interactive shell to developers. If a non-zero exit code occurs due to no shell, read the authentication message itself rather than relying solely on the exit code.

To diagnose errors:

```bash
ssh-add -l
ssh -vT git@ssh.bitbucket.org
```

The `-vT` option shows which keys the client tries and which step fails. Before sending diagnostic logs, redact internal paths or sensitive information if needed; **never send the private key or passphrase**.

### 8.3. Using Git on a Real Repository

On the repository page, choose **Clone → SSH** to get the exact URL. An illustrative URL:

```bash
git clone git@ssh.bitbucket.org:acme-engineering/checkout-api.git
cd checkout-api
git remote -v
git fetch origin
```

If an existing repo already uses **HTTPS**, configuring an SSH key **does not automatically switch the remote**. After verifying the URL from Bitbucket, you can run:

```bash
git remote -v
git remote set-url origin git@ssh.bitbucket.org:acme-engineering/checkout-api.git
git remote -v
git fetch origin
```

`git remote set-url` only changes the remote URL; it does not alter Git history and does not grant new permissions. Only test `git push` on an **allowed branch**, after being granted Write access and following branch restrictions; never push directly to `main` just to "test" authentication.

## 9. When Corporate Networks Block SSH Port 22

If `ssh -T` returns `Connection timed out` before the authentication step, the network may be blocking **TCP port 22**. Atlassian supports the alternative endpoint **`altssh.bitbucket.org` on port `443`**.

Test the connection:

```bash
ssh -T -p 443 git@altssh.bitbucket.org
```

Clone using a URL with an explicit port:

```bash
git clone ssh://git@altssh.bitbucket.org:443/acme-engineering/checkout-api.git
```

Or configure an alias:

```sshconfig
Host bitbucket-work-443
    HostName altssh.bitbucket.org
    User git
    Port 443
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes
```

Then:

```bash
ssh -T bitbucket-work-443
git clone git@bitbucket-work-443:acme-engineering/checkout-api.git
```

Note: having port 443 open for HTTPS **does not guarantee SSH over port 443 is permitted**. If a proxy or firewall inspects protocols, contact your network administrator. Also verify the host-key fingerprint for the alternative endpoint before trusting the connection.

## 10. Troubleshooting Common Errors

| Symptom | Likely Cause | Check Step |
| --- | --- | --- |
| `Permission denied (publickey)` | Public key not registered, wrong private key selected, expired key | `ssh-add -l`, `ssh -vT git@ssh.bitbucket.org`; check SSH keys in your personal account |
| `The agent has no identities` | Private key not loaded into agent | `ssh-add` with the exact file path without `.pub` |
| `Could not open a connection to your authentication agent` | Agent not running or shell points to a different agent | Start the right agent for your OS; check Git Bash/Windows OpenSSH |
| `That SSH key is invalid` | Incomplete line copied, wrong format, or private key pasted | Open the right `.pub` file and copy the full OpenSSH line |
| `SSH key already registered / must be unique` | Key belongs to another account or access key | Generate a new key pair and register it on the intended account |
| `Connection timed out` | Port 22 blocked by firewall/proxy or network issue | Check network; try `altssh.bitbucket.org:443` if permitted |
| `Host key verification failed` | Host key not yet trusted or fingerprint mismatch | Compare with Atlassian docs; stop if it does not match |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Server/endpoint presents a different host key than before | Do not disable verification; ask an admin to verify against official sources |
| `Too many authentication failures` | Client tries too many keys from the agent | Set `IdentityFile` and `IdentitiesOnly yes` |
| `No such identity` | Config points to wrong key path or key was moved/deleted | Verify private key filename and location |
| `UNPROTECTED PRIVATE KEY FILE` | Private key file permissions are too open | macOS/Linux: `chmod 600`; Windows: inspect ACL per admin guidance |
| SSH test succeeds but `Repository not found` | Wrong clone URL, repo does not exist, or missing Read access | Copy **Clone → SSH** and ask repo owner to check permissions |
| SSH test succeeds but push is rejected | You lack Write permission or branch is protected | Check permissions, branch restrictions, PR workflow |
| Git still prompts for HTTPS password | `origin` is currently an HTTPS URL | Check `git remote -v` and switch to the SSH URL if needed |

### Layered Troubleshooting Workflow

```mermaid
flowchart TD
    A["Git clone/fetch/push fails"] --> B{"Can reach SSH server?"}
    B -- "No" --> NET["Check DNS, proxy, firewall, and port 22/443"]
    B -- "Yes" --> C{"Does ssh -T report auth success?"}
    C -- "No" --> KEY["Check agent, private key, public key, expiry, SSH config"]
    C -- "Yes" --> D{"Are repo URL and permissions right?"}
    D -- "No" --> PERM["Check Clone SSH URL, repo permissions, branch restrictions"]
    D -- "Yes" --> GIT["Inspect specific Git/CI error message"]
```

Do not generate multiple new keys if the actual problem is that the remote uses HTTPS or the user lacks Read permission on the repository. Conversely, granting Write permission will not fix `Permission denied (publickey)` at the authentication layer.

## 11. Key Lifecycle and Security Management

**Safe operating principles:**

1. Use one dedicated key pair per person/device when appropriate; set a label showing which machine owns the key.
2. Protect the private key with a passphrase, proper file permissions, disk encryption, and corporate device policies.
3. Never put a private key into a repository, shared CI variable, document, email, chat, screenshot, or error log.
4. Register the public key only in the **user account** matching the identity; do not use personal keys as deployment credentials for runners/Pipelines.
5. Set expiration dates per policy, review unused keys, and revoke keys when an employee or machine no longer needs access.
6. Verify SSH host keys against trusted sources; do not disable host-key verification to bypass warnings.
7. Continue enforcing least privilege, branch restrictions, code reviews, merge checks, and separate pipelines for merging/releasing.
8. Do not assume Git authentication signs commits: commit signing requires separate configuration and verification.

### Rotating a Key or Revoking an Old Key

For routine key rotation:

1. Generate a new key pair with a **different name** and its own passphrase; do not overwrite the old key.
2. Register the **new public key** in Personal Bitbucket settings with an appropriate Label/Expiry.
3. Update `ssh-agent` and `~/.ssh/config` to use the new key.
4. Verify `ssh -T` and `git fetch` work with the new key.
5. **Delete/revoke the old public key** in your personal SSH keys list; verify the old access path no longer works.
6. Update device inventory and key management records if required by your organization.

**If a device is lost or private key exposure is suspected:** **revoke the old key immediately** first, notify the security team, and follow incident response procedures. Do not wait until a new key is generated. Revoking SSH access cannot undo data accessed earlier.

## 12. Comprehensive Hands-On Exercise

**Scenario:** You join a development team in workspace `acme-engineering` and are granted Read access to repository `checkout-api`. The goal is to connect Git over SSH using a personal key and prove you can fetch code without sharing the private key.

### Exercise Steps

1. Check `git --version` and `ssh -V`, noting your OS and terminal.
2. Check **filenames** in `~/.ssh` to pick a non-conflicting new key name.
3. Generate an Ed25519 key `id_ed25519_bitbucket_work` with a passphrase.
4. Load the private key into `ssh-agent` and verify with `ssh-add -l`.
5. Copy the contents of the **`.pub` file** and register it under **Personal Bitbucket settings → SSH keys**. Set a Label identifying the machine and choose an Expiry.
6. Verify the SSH host-key fingerprint against Atlassian docs. Run `ssh -T git@ssh.bitbucket.org`.
7. Copy the actual **Clone → SSH** URL and run `git clone` / `git fetch` with your granted permissions.
8. Document how to revoke a personal key and which situations require immediate revocation.

### Evidence to Submit

| Item | Allowed to Record | Do Not Submit |
| --- | --- | --- |
| Tools | Git/OpenSSH versions | Account password |
| Generated key | Key name and **public key** fingerprint | Entire private key and passphrase |
| Bitbucket registration | Label and Expiry (redact unnecessary details) | Sensitive credentials |
| SSH test | Successful authentication message | Logs containing sensitive data |
| Repo test | Successful `git fetch` command and SSH remote | Private source code contents if unauthorized |
| Lifecycle | Revoke/rotate steps | Backing up private key to a repository |

**Pass criteria:** The learner registers the right public key, protects the private key, uses the correct SSH URL, distinguishes SSH authentication from repository permissions, and explains how to revoke keys.

### Self-Check Questions

1. Why is only the `.pub` file added to Bitbucket SSH keys?
2. How does a passphrase differ from an Atlassian password and an SSH public key?
3. Why can `ssh -T` succeed while `git push origin main` is still rejected?
4. If you cloned using HTTPS, does registering an SSH key automatically switch the `origin` URL to SSH?
5. Why should you verify the host-key fingerprint on first connection?
6. When should you use a repository access key instead of a personal SSH key?
7. What configuration should two Bitbucket accounts on the same machine use?
8. If a laptop with a private key is lost, when should the key be revoked?
9. When the network blocks port 22, which endpoint can you try?
10. Does an SSH key automatically allow a pull request to bypass approvals and merge checks?

## 13. Official References

Atlassian documentation for **Bitbucket Cloud** (UI, hosts, and rules may change over time; verify the current version when operating):

- [Atlassian — Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/)
- [Atlassian — Set up personal SSH keys on macOS](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-macos/)
- [Atlassian — Set up personal SSH keys on Linux](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-linux/)
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/)
- [Atlassian — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/)
- [Atlassian — Permission denied (publickey)](https://support.atlassian.com/bitbucket-cloud/kb/permission-denied-publickey/)
- [Atlassian — SSH key must be unique](https://support.atlassian.com/bitbucket-cloud/kb/why-am-i-not-able-to-add-an-ssh-key-in-bitbucket-cloud/)
- [Atlassian — Port 22 is blocked on local network](https://support.atlassian.com/bitbucket-cloud/kb/port-22-is-blocked-on-local-network/)
- [OpenSSH — ssh-keygen](https://man.openbsd.org/ssh-keygen)
- [OpenSSH — ssh_config](https://man.openbsd.org/ssh_config)

> **Remember:** Register only the **public key** in your Bitbucket account's SSH keys; keep the **private key and passphrase** on a secure machine. Use `ssh-agent`/`ssh_config` to select the right key, verify the host key, and check both **authentication** and **repository permissions** before working with Git.
