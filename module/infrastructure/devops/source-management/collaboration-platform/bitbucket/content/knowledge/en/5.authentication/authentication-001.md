# Distinguishing Browser Login, Git over SSH, and Git over HTTPS in Bitbucket Cloud

When working with **Bitbucket Cloud**, you can access the same repository via a **web browser** or through Git commands such as `clone`, `fetch`, `pull`, and `push`. The three common approaches are **browser login with an Atlassian account**, **Git over SSH using an SSH key**, and **Git over HTTPS using credentials provided by Git Credential Manager or an API token**. All three can represent the same person, but they **do not share a single authentication mechanism**.

This lesson belongs to the **Authentication** chapter of the **COLLABORATION_BITBUCKET** module. Understanding authentication clearly is the foundation for collaborating in workspaces and repositories, working with branches, pull requests, and code reviews, configuring merge checks, Bitbucket Pipelines, webhooks, runners, and managing access permissions in a team development and release workflow.

> **Scope:** This lesson describes **Bitbucket Cloud** and hands-on workflows on the Git CLI. Bitbucket Data Center has its own login configuration and token mechanisms. Menu or item labels in the Cloud UI may change with updates; cross-check the Atlassian documentation when performing actual operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why signing in successfully at `bitbucket.org` does not automatically guarantee `git push` will succeed.
- Distinguish between a **browser session**, an **SSH key pair**, and **HTTPS credentials**.
- Recognize SSH and HTTPS clone URLs; choose the right protocol based on the environment and requirements.
- Generate, register, and test a personal SSH key; or use Git Credential Manager/an API token to access Git over HTTPS.
- Distinguish between **authentication** errors (who you are) and **authorization** errors (what you are allowed to do).
- Inspect and troubleshoot common errors without exposing tokens or private keys.

## 2. Nature of the Three Mechanisms

### Authentication vs. Authorization

- **Authentication:** Bitbucket or the related service verifies that you are using a valid identity/credential.
- **Authorization:** Once it knows who you are, Bitbucket determines whether you are allowed to read a repository, push to a branch, or merge a pull request.

For example, An uses a valid SSH key, and the system recognizes An's account; however, An still **cannot** clone a private repository to which An has not been granted read access. Similarly, a developer with Write permission can be blocked by **branch restrictions** and **merge checks** from pushing directly or merging into the main branch.

### Access Flow Diagram

```mermaid
flowchart TD
    U["User / development machine"] --> B["Browser: bitbucket.org"]
    U --> S["Git remote SSH"]
    U --> H["Git remote HTTPS"]
    B --> A["Atlassian login, SSO/MFA if applicable"]
    S --> K["Machine holds private key; Bitbucket checks public key"]
    H --> C["Git Credential Manager or API token"]
    A --> P["Web session identity"]
    K --> P2["Git/SSH identity"]
    C --> P3["Git/HTTPS identity"]
    P --> Q["Check workspace / project / repository permissions"]
    P2 --> Q
    P3 --> Q
    Q --> R["Browse code / clone / push / open PR per effective permissions"]
```

**Key takeaway:** Web login creates a session for the browser. The Git CLI connects to the remote using **SSH or HTTPS** depending on the URL and Git's credential configuration. Using the same Atlassian account does not cause these connection sessions to automatically share cookies or keys.

### Quick Comparison Table

| Criterion | Web Browser | Git over SSH | Git over HTTPS |
| --- | --- | --- | --- |
| Typical tasks | Open the Bitbucket UI, browse repositories, manage permissions, review PRs, Pipelines. | Clone/fetch/pull/push from the Git CLI or Git clients. | Clone/fetch/pull/push from the Git CLI or Git clients. |
| Endpoint | `https://bitbucket.org` | Remote `git@bitbucket.org:workspace/repo.git` | Remote `https://bitbucket.org/workspace/repo.git` |
| Proof of identity | Atlassian account login; optionally via SSO, MFA. | Proof of possessing the **private SSH key** matching a registered public key. | Git Credential Manager (authorization/login flow) or an **API token with scopes**. |
| Where is state stored? | Browser and login system cookies/sessions. | Private key, optionally an SSH agent holding the unlocked key. | Credential manager or a secure credential/token store. |
| Encryption in transit | HTTPS/TLS. | SSH channel. | HTTPS/TLS. |
| Need to enter Atlassian password directly into Git? | Not applicable. | No. | No; when Git asks for a "password" to use an API token, **enter the token**, not your Atlassian password. |
| Common pitfalls | SSO/MFA, expired sessions. | Key mismatch, key not loaded in agent, blocked SSH port. | Wrong/expired/missing-scope token, stale credential cache, proxy/TLS issues. |

**Public repositories:** In some cases, Git over HTTPS allows cloning/reading without authentication. That **does not** allow arbitrary users to push to the upstream repository; write operations still require an appropriate identity and permissions.

## 3. Method 1 — Signing In to Bitbucket via a Browser

### Workflow

1. Open **[https://bitbucket.org](https://bitbucket.org/)**.
2. Sign in with your **Atlassian** account: email/password or a supported identity provider (such as SSO/Google/Microsoft depending on your account and organization policy).
3. Complete multi-factor authentication (**MFA/2SV**) if prompted by the system.
4. Select workspace → project → repository to work in the UI.
5. Check effective permissions: you can view Source, create pull requests, approve reviews, or administer settings according to your assigned role.

The browser keeps the login session using cookies and web session mechanisms. When the session expires or policy requires re-authentication, you may need to sign in again.

### Scope of Web Login

- **What it enables:** viewing the UI, finding repositories, reading pull requests, commenting on reviews, and configuring permissions/settings within your granted scope.
- **What it does not imply:** that `git clone` over SSH on your machine already has the right key; that HTTPS `git push` already has an API token; or that the main branch allows direct pushes.
- **Important exception to understand correctly:** Git Credential Manager may open **a browser window** for you to sign in and authorize Git over HTTPS. In that case, the credential manager receives access through its own flow; **it is not Git extracting cookies from your open Bitbucket tab**.

**Real-world example:** Binh can view a private repository in the browser, yet `git clone git@bitbucket.org:...` reports `Permission denied (publickey)`. This is usually a local **SSH key configuration** issue on the machine, not evidence that web permissions were lost.

## 4. Method 2 — Git over SSH

SSH uses a **key pair** generated on your machine:

- **Private key:** kept secret on the device; used to prove ownership of the key when connecting. A passphrase can be added to protect the key.
- **Public key (`.pub`):** permitted to be registered under **SSH keys** in your Bitbucket account; possessing only the public part cannot log in as you.

When using an SSH URL, Git invokes the SSH client to connect to the Bitbucket server. The server verifies that the client possesses the private key corresponding to a registered public key. Afterward, Bitbucket still checks repository permissions.

### 4.1. Generating and Registering a Personal SSH Key

The following commands illustrate usage in **Git Bash (Windows), Linux, or macOS**, assuming Git/OpenSSH is installed:

```bash
# Check OpenSSH
ssh -V

# Generate an Ed25519 key pair. Choose a strong passphrase when prompted.
ssh-keygen -t ed25519 -C "bitbucket-work-laptop"
```

If using the default location, the command typically creates:

```text
~/.ssh/id_ed25519       # private key: DO NOT share
~/.ssh/id_ed25519.pub   # public key: register in Bitbucket
```

If a key already exists at the default path, **do not overwrite it**. Specify a new filename, for example `~/.ssh/id_ed25519_bitbucket`, and use that exact path in subsequent commands.

Start the SSH agent if needed and load the **private key**:

```bash
# Example in Git Bash/macOS/Linux when ssh-agent is not running yet
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
```

On Windows using the built-in OS OpenSSH, enabling the **ssh-agent** service differs from Git Bash; refer to the official guide for the exact SSH client you are using.

Register the **public key**:

1. Open Bitbucket in a browser and go to **Personal Bitbucket settings → SSH keys** (usually under Security).
2. Select **Add key** and enter a label describing the device.
3. Open `~/.ssh/id_ed25519.pub` and copy the **entire public key content** into the form.
4. Select an expiration period if the UI provides one, and save. **Never** paste the `id_ed25519` file without the `.pub` extension.

### 4.2. Testing the SSH Connection and Cloning

```bash
# Check whether Bitbucket recognizes the SSH key
ssh -T git@bitbucket.org

# Example clone (illustrative URL)
git clone git@bitbucket.org:acme-engineering/portal-api.git
```

If authentication succeeds, you will typically see a message stating that you are **authenticated via ssh key** and **shell access is disabled**. This is **normal**: Bitbucket supports Git over SSH rather than opening an interactive shell on the server.

Some Atlassian docs also use `ssh -T git@ssh.bitbucket.org` for testing. When cloning, copy the **official SSH URL from the Clone button** of the repository.

The first SSH connection may prompt you to verify the host key. Accept only after comparing Bitbucket's fingerprint against an official source or your system administration team; do not ignore a host-key mismatch warning.

### 4.3. Reading the SSH URL and Username Correctly

```text
git@bitbucket.org:acme-engineering/portal-api.git
│   │             │                └─ repository slug
│   │             └─ workspace ID
│   └─ Bitbucket SSH server
└─ technical account used in the SSH protocol
```

In an SSH URL, **`git` is not An's or Binh's Atlassian username**. The actual user is identified by the **registered SSH key**. Therefore, changing `git@` to a personal account name is not the way to fix SSH errors.

### 4.4. Distinguishing Personal SSH Keys and Access Keys

A **Personal SSH key** is linked to a user account and is suitable for everyday Git operations. A **Repository/Project access key** is a separate type of key for applications or build machines that need to **read/clone** a repository within a granted scope; this type of access key may only support **read-only** access. If a runner needs to push or create tags, a different credential mechanism with appropriate permissions is required.

Do not place a developer's personal private SSH key into shared runners or shared containers. For CI/CD workflows, prefer Bitbucket Pipelines' built-in mechanisms and least-privilege service credentials.

## 5. Method 3 — Git over HTTPS

When a remote URL starts with `https://`, Git transfers data over **HTTPS/TLS**. Git-over-HTTPS authentication is handled by the Git client and a credential helper; signing in to Bitbucket in a browser does not automatically grant access to the Git CLI.

### 5.1. Option A: Git Credential Manager (GCM)

**Git Credential Manager** handles the login/authorization flow and stores credentials in an OS-supported store. On many **Git for Windows** installations, GCM is bundled by default.

1. In the repository, select **Clone → HTTPS** and copy the URL.
2. Run an example command:

```bash
git clone https://bitbucket.org/acme-engineering/portal-api.git
```

3. If GCM is configured, it may open a browser window to sign in to Bitbucket and approve Git authorization.
4. Complete the login and return to the terminal; the credential helper assists with subsequent `fetch`, `pull`, and `push` calls.

Check the currently configured credential helper:

```bash
git config --show-origin --get credential.helper
```

If the command returns no configuration, the machine may not have a helper installed/enabled yet. Follow the GCM instructions for your OS, and do not choose plaintext credential storage just to avoid re-entering credentials.

### 5.2. Option B: Scoped API Token

When GCM is not used or when a tool requires explicit credentials, you can use an **API token** created in your Atlassian account. An API token is **not a web login password**, nor can it be used to sign in directly at `bitbucket.org`.

In the Atlassian account UI, go to **Account settings → Security → Create and manage API tokens → Create API token with scopes**, select **Bitbucket**, set a name/expiration date, and grant the required scopes. UI labels may change, but tokens for Git/API **must have scopes**.

| Git HTTPS Task | Minimum API Token Scopes Typically Required |
| --- | --- |
| Clone/fetch/pull | `read:repository:bitbucket` |
| Clone and push | `read:repository:bitbucket` **and** `write:repository:bitbucket` |

Scopes only restrict **what the token can do**; they do not automatically grant extra repository permissions to the account. To push to a private repository, the user still needs Write permission and must comply with branch restrictions.

Example HTTPS command using a **Bitbucket username** (Bitbucket username, which is not the Atlassian email by default):

```bash
git clone https://BITBUCKET_USERNAME@bitbucket.org/acme-engineering/portal-api.git
```

When Git prompts for **Password**, enter the **API token** at the secure prompt. Do not paste your Atlassian password, and do not print the token in documentation, screenshots, or logs. The Bitbucket username used with an API token for Git is case-sensitive; verify the exact spelling in Bitbucket Account settings.

Besides a personal username, Atlassian also supports the fixed username `x-bitbucket-api-token-auth` in HTTPS URLs, for example:

```bash
git clone https://x-bitbucket-api-token-auth@bitbucket.org/acme-engineering/portal-api.git
```

The command above **does not contain the token value**; if needed, Git will prompt for the token at the authentication step. Copy the token from the token creation page only into an appropriate secret store; tokens are usually displayed **only once**.

**Do not** use URLs of the form `https://username:TOKEN@bitbucket.org/...` on personal machines: the token may appear in `git remote -v`, `.git/config`, shell history, logs, or monitoring tools. For CI/CD, use the system's secret store and the credential injection method recommended by security documentation.

### 5.3. Historical Change in App Password Support in Bitbucket Cloud

Some older guides use **app passwords** for Git HTTPS. According to Atlassian's announcement, Bitbucket Cloud **stopped creating new app passwords on 2025-09-09** and **disabled legacy app passwords on 2026-06-09**. As of this lesson, use **scoped API tokens** or **GCM**; if an older tool cannot connect, check whether it still stores an app password.

Do not confuse an **Atlassian/Bitbucket API token** with a **repository/project/workspace access token**: these token types have distinct scopes and usage patterns. For automated integrations, choose the appropriate supported credential type and grant the least scope needed for the job.

## 6. How Are SSH and HTTPS Used for the Same Repository?

The two remotes below both point to the **same hypothetical repository**, but use two different authentication methods:

```text
SSH:   git@bitbucket.org:acme-engineering/portal-api.git
HTTPS: https://bitbucket.org/acme-engineering/portal-api.git
```

Check the current remote in your local Git directory:

```bash
git remote -v
git remote get-url origin
```

Once you have confirmed the exact target repository, you can switch the remote from HTTPS to SSH:

```bash
git remote set-url origin git@bitbucket.org:acme-engineering/portal-api.git
git remote -v
```

Or from SSH to HTTPS:

```bash
git remote set-url origin https://bitbucket.org/acme-engineering/portal-api.git
git remote -v
```

`git remote set-url` **only changes the connection address** in the local Git configuration. It does not change source code, commits, branches, or permissions on Bitbucket, nor does it automatically convert credentials. After switching, you must configure authentication matching the new protocol.

### When to Choose Which Method?

| Scenario | Typically Suitable Method | Reason |
| --- | --- | --- |
| Only need web operations, reading and reviewing PRs | Browser login | No local Git setup required. |
| Developer working with Git daily on a trusted personal device | Personal SSH **or** HTTPS + GCM | Both support Git securely when credentials are managed properly. |
| Corporate machine blocks standard SSH connections | HTTPS + GCM/API token, per company policy | HTTPS passes through proxies/firewalls more easily; SSH may have alternative network configurations. |
| Automation tool only needs to read Git from one repo | Read-only repository access key or appropriate service credential | Restricts permissions by purpose and reduces reliance on personal accounts. |
| CI/CD needs to push tags/commits | Token or service credential with write permission, managed in a secret store | A read-only key lacks push permission. |
| Lost laptop or employee offboarding | Revoke affected SSH keys/tokens and review permissions | Fast credential revocation without re-sharing old credentials. |

## 7. Common Misconceptions

**Misconception 1 — "I am logged into the web UI, so Git SSH will work."**  
False. Git SSH requires a matching SSH key on the device and the public key registered to the appropriate account or access scope.

**Misconception 2 — "SSH authenticated successfully, so I have permission to push to any repository."**  
False. SSH authenticates identity; Git permissions still depend on the repository and branch.

**Misconception 3 — "HTTPS means using my Atlassian account password."**  
False in current Cloud Git workflows: Git HTTPS uses GCM/authorization or an API token with appropriate scopes.

**Misconception 4 — "Git over SSH and HTTPS have two different commit histories."**  
False. The protocol is only the transport path to the same repository; Git data and pull requests still belong to that repository.

**Misconception 5 — "I can register my private SSH key on Bitbucket because it also has the word 'key' in its name."**  
Very dangerous. Register only the **public key** (`.pub`). The private key must stay private and should be protected with a passphrase.

**Misconception 6 — "Setting Git commit name/email to match the account authenticates me."**  
False. `git config user.name` and `git config user.email` only set **commit author metadata**; they do not replace an SSH key, HTTPS credential, or repository permissions.

## 8. Layer-by-Layer Troubleshooting

Before replacing a token or SSH key, identify which URL Git is using:

```bash
git remote -v
# Test remote read access without modifying local code:
git ls-remote origin
```

If the remote starts with `git@...`, check **SSH**; if it starts with `https://...`, check **HTTPS credentials**.

| Symptom | Common Causes | Safe Verification |
| --- | --- | --- |
| Web login succeeds, SSH `git clone` reports `Permission denied (publickey)` | Machine has no key, agent has not loaded key, key mismatch or registered to wrong account. | Run `ssh -T git@bitbucket.org`, check public keys in Account settings; verify agent and key path. |
| `ssh -T` reports authenticated, but Git cannot clone a private repo | Authentication succeeded, but account/key lacks repo permission, or URL is wrong. | Check workspace/repository slug and Read permission in Bitbucket. |
| `ssh -T` times out | SSH port or network/proxy is blocked. | Check network policy; consider organization-supported HTTPS. |
| SSH warns `REMOTE HOST IDENTIFICATION HAS CHANGED` | Host key differs from the recorded value; could be a legitimate change or a security incident. | Stop connecting, verify the fingerprint from Atlassian/IT team; do not disable host key checking. |
| HTTPS returns `401` or repeatedly prompts for username/password | Wrong/expired token, wrong case in username, stale cached credential. | Check Bitbucket username; create/rotate token and update credential helper safely. |
| HTTPS `403` or "access denied" | Missing token scope, user lacks repo permission, restrictive policy. | Check Read/Write scopes and effective permissions; do not grant Admin just for a quick fix. |
| `git push` blocked on main branch even though `git fetch` works | Read suffices for fetch, but Write/branch restrictions/merge checks block push. | Check Write permission, push to a feature branch, and create a PR per team workflow. |
| GCM opens a browser, but authentication does not complete | Wrong account signed in, authorization session expired, or GCM/proxy setup issue. | Check credential helper, selected account, and OS-specific GCM docs. |

### Practical Checklist When Unable to Push

1. **Is the remote correct?** Check `git remote -v` and the repository address on Bitbucket.
2. **Which channel is authenticating?** SSH key or HTTPS credential/GCM?
3. **Is the credential still valid?** Is the SSH key still registered, and is the API token unexpired with minimum scopes?
4. **Does the account/key have permissions?** Private repos require Read to clone and Write to push.
5. **Does the branch have restrictions?** If direct pushes to main are disallowed, create a feature branch and pull request.

Do not test by pasting a token into a command with a secret-embedded URL or by disabling SSH host key verification.

## 9. Information Security for Team Bitbucket Usage

1. **Do not share private keys or API tokens.** Users use their own accounts and credentials; automated machines use appropriately scoped service credentials.
2. **Protect SSH keys:** use a passphrase whenever feasible, store private key files in a protected location, register only the public key, and revoke keys of lost devices.
3. **Restrict tokens:** create separate tokens per purpose, with minimum scopes, an expiration date, and a rotation schedule; rotate or revoke immediately if exposure is suspected.
4. **Use MFA/SSO** for web accounts per organization policy. MFA protects Atlassian web logins, but it does not make a stolen Git credential safe.
5. **Store credentials safely:** use GCM or a CI/CD secret store; avoid storing plaintext tokens in `.git/config`, scripts, Git history, logs, or environment variables printed to console.
6. **Check permissions independently from authentication:** private repository status, Read/Write/Admin permissions, branch restrictions, reviewers, and merge checks jointly determine which changes are accepted.
7. **Do not conflate webhooks, runners, and Git credentials:** webhooks use their own configured message verification mechanisms; runners/Pipelines need permissions matching the resources they access.

### Lost Device or Suspected Key/Token Exposure: What to Do?

Notify administrators, **revoke affected SSH keys or tokens**, audit access sessions and related permissions, and issue replacement credentials. If a secret was ever committed, revoke the original secret and handle history remediation/exposure assessment per security procedures; simply deleting the file in the latest commit is not enough.

## 10. Hands-On Exercise and Self-Check Questions

**Scenario:** You have Read/Write permission on the private repository `acme-engineering/portal-api`; example values are hypothetical. You do not need to access any repository outside your assigned scope.

### Part A — Identifying the Three Authentication Flows

1. Open Bitbucket in a browser, identify the signed-in account, and view the granted repository.
2. On a machine with Git installed, open a valid local repository and run `git remote -v`. Record whether the remote is **SSH** or **HTTPS**.
3. If using SSH, test publicly with `ssh -T git@bitbucket.org` and verify the public key in your account; do not print or send the private key.
4. If using HTTPS, check `git config --show-origin --get credential.helper`; determine whether GCM or an API token is used without displaying the token value.
5. Explain why Bitbucket Read/Write permissions are an **additional** requirement after the credential is authenticated.

### Part B — Troubleshooting Scenarios

| Scenario | What You Need to Answer |
| --- | --- |
| An can sign in to the web UI, but SSH `git push` reports `Permission denied (publickey)`. | What should be checked first? |
| Binh can clone over HTTPS using a token, but cannot push. | Which scope/permission might be missing or what restriction might apply? |
| Chi uses `git@bitbucket.org:workspace/repo.git` and gets prompted for an Atlassian password. | Should Git prompt for an account password over SSH? |
| Minh changes `origin` from SSH to HTTPS. | Does changing the URL automatically provision HTTPS credentials or rewrite commits? |
| A project uses an app password documented in a 2024 guide. | In 2026, which mechanism should it be updated to? |

**Suggested answers:** (1) SSH key, agent, registered public key, and matching account; (2) `write:repository:bitbucket`, Write permission, or branch restrictions; (3) no, check SSH key/passphrase; (4) no, it only changes the connection protocol; (5) scoped API token or Git Credential Manager.

## 11. Official Reference Documentation

- [Atlassian — Log into or connect to Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/log-into-or-connect-to-bitbucket-cloud/): distinguishing web login, SSH, and token types.
- [Atlassian — Clone a Git repository](https://support.atlassian.com/bitbucket-cloud/docs/clone-a-git-repository/): choosing SSH/HTTPS and the Git Credential Manager flow.
- [Atlassian — Set up personal SSH keys on Windows](https://support.atlassian.com/bitbucket-cloud/docs/set-up-personal-ssh-keys-on-windows/): generating, registering, and testing SSH keys.
- [Atlassian — Configure SSH and two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/): SSH URLs and checking host keys.
- [Atlassian — Create an API token](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token): creating scoped Bitbucket tokens.
- [Atlassian — Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/): usernames and `read:repository:bitbucket`, `write:repository:bitbucket` scopes for Git HTTPS.
- [Atlassian — Revoke an App password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/): deprecation timeline for legacy app passwords.

## Conclusion

**Browser login** creates a session for using the Bitbucket Cloud web UI; **Git over SSH** proves identity with a private SSH key matching a registered public key; **Git over HTTPS** uses Git Credential Manager or an API token with appropriate scopes. These methods can all access the same repository, yet they differ in how credentials are configured, stored, and revoked. Once connected, **repository permissions and branch/merge rules still govern which operations are allowed**, from cloning code to pushing, pull requests, and team releases.
