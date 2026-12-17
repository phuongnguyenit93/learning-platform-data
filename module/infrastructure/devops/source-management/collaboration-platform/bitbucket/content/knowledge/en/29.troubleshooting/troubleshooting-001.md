# Diagnosing SSH Permission Denied and Wrong-Account Key Selection

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between SSH authentication errors, repository permission errors, host-key verification errors, and local file write permission errors.
2. Read a Bitbucket Data Center SSH clone URL and accurately identify the hostname, SSH port, project key, repository slug, and SSH user.
3. Inspect SSH keys on the local machine, fingerprints, file permissions, and `ssh-agent` status.
4. Determine which private key is actually being sent by the SSH client to Bitbucket using verbose logging.
5. Attach the right public key to the right Bitbucket account; understand why personal keys and system access keys have different scopes.
6. Configure multiple SSH identities on the same machine using `~/.ssh/config` and host aliases.
7. Distinguish SSH authentication from Git commit author (`user.name`, `user.email`) and repository read/write permissions.
8. Diagnose SSH configurations across Windows, Git Bash, macOS, Linux, Sourcetree, and CI runners.
9. Build a safe runbook, collect required logs, and re-verify using actual Git commands.

This lesson belongs to the **Troubleshooting** chapter of the **COLLABORATION_BITBUCKET** module. Bitbucket allows developers to use SSH keys to clone, fetch, and push Git repositories. The `Permission denied (publickey)` error usually appears when the SSH server rejects the key offered by the client. An easily overlooked root cause is that the machine is selecting a key belonging to a different Bitbucket account, especially when a developer uses both a corporate account and a personal account concurrently.

> **Primary scope:** This lesson focuses on Bitbucket Data Center. The URL, hostname, and port must be copied from the **Clone → SSH** button of the specific repository. Examples using port `7999` represent a common default, not a mandatory value. Bitbucket Cloud uses a different hostname; do not copy a Cloud URL into a Data Center configuration or vice versa.

## 1. Understanding Error Messages Correctly

### 1.1. `Permission denied (publickey)`

Example:

```text
git pull
git@bitbucket.example.com: Permission denied (publickey).
fatal: Could not read from remote repository.
Please make sure you have the correct access rights
and the repository exists.
```

The SSH client connected to the SSH service but could not complete public-key authentication. One of the following situations may have occurred:

- The client cannot find the private key.
- The client has not loaded the private key into `ssh-agent`.
- The client is offering a key belonging to another account.
- The corresponding public key has not been added to the right Bitbucket account.
- The key has expired, been revoked, or is no longer accepted by administrator policy.
- The SSH server rejects the key due to an incompatible algorithm/signature.
- The SSH agent holds the key but fails to sign with the private key.
- The remote URL points to the wrong host, port, or SSH endpoint.

This error **does not prove** that the repository does not exist. First, determine whether a key is being offered and whether Bitbucket accepts that key.

### 1.2. Distinguishing Authentication and Authorization

These two stages are often confused:

| Stage | Question | Error examples |
| --- | --- | --- |
| **Authentication** | Which account are you connecting as? | `Permission denied (publickey)` |
| **Authorization** | Does that account have permission to perform the operation on the repository? | No read permission, push rejected, branch permission denied |

A personal SSH key is attached to a Bitbucket account. When the key is accepted, Bitbucket identifies the corresponding account and enforces that account's permissions. If a personal account's key is used on a corporate repository, the connection may authenticate successfully, yet the personal account lacks permission to read the repository.

### 1.3. Similar-Looking Errors That Require Different Handling

| Message | Error layer to check first |
| --- | --- |
| `Permission denied (publickey)` | SSH identity, agent, key registration, SSH endpoint |
| `Connection refused` | Host/port, SSH service, load balancer, or port forwarding |
| `Connection timed out` | DNS, firewall, route, network policy |
| `Host key verification failed` | Server host key in `known_hosts` |
| `Repository not found` or inability to access repository after authentication | URL/project/repository path and permissions |
| Push rejected due to branch restriction | Branch permissions, merge policy, or hook |
| `Permission denied` when creating local directory/file | Write permissions on the developer machine's filesystem |

Do not modify SSH keys when the actual error is a local folder permission, host-key mismatch, or branch restriction.

### 1.4. Authentication Flow Diagram

```mermaid
flowchart TD
    A["Git runs clone/fetch/push"] --> B["Read remote URL"]
    B --> C["SSH selects host, port, user, and IdentityFile"]
    C --> D["SSH agent / private key signs challenge"]
    D --> E["Bitbucket SSH service verifies public key"]
    E --> F{"Key accepted?"}
    F -- "No" --> G["Permission denied (publickey)<br/>Check key, agent, account, endpoint"]
    F -- "Yes" --> H["Bitbucket maps key to user/access key"]
    H --> I{"Has permission for operation?"}
    I -- "No" --> J["Authorization / repository permission denied"]
    I -- "Yes" --> K["Git operation proceeds"]
```

## 2. Identifying the Correct Bitbucket Instance and SSH Endpoint

### 2.1. Getting the URL from the Repository

In Bitbucket Data Center:

1. Open the correct project.
2. Open the correct repository.
3. Click **Clone**.
4. Select the **SSH** tab.
5. Copy the URL provided by Bitbucket.

Example Data Center URL:

```text
ssh://git@bitbucket.example.com:7999/PLATFORM/service-api.git
```

Reading the URL:

| Component | Example value | Meaning |
| --- | --- | --- |
| Scheme | `ssh://` | Use SSH |
| SSH user | `git` | Fixed user of the SSH Git endpoint, not a personal username |
| Host | `bitbucket.example.com` | SSH base URL of the instance |
| Port | `7999` | SSH port configured by the administrator |
| Project key | `PLATFORM` | Project containing the repository |
| Repository slug | `service-api.git` | Target repository to access |

In Bitbucket Data Center, clone URLs typically use `git` as the SSH user. **Do not replace `git` with your Bitbucket login username.** Bitbucket identifies the account through the offered public key, not by putting the user's account name in the SSH user field.

### 2.2. Default Port and Port Forwarding

Port `7999` is commonly used in Data Center examples. Administrators may:

- Configure a different SSH port.
- Expose SSH through a load balancer.
- Forward external port `22` to internal SSH port `7999`.
- Set a separate SSH base URL, different from the Bitbucket web UI hostname.

If external port `22` is forwarded to Bitbucket, the URL may omit `:7999`. Always use the exact URL from **Clone → SSH**; do not guess the port.

### 2.3. Bitbucket's SSH Server Is Not OpenSSH on the Linux Host

Bitbucket Data Center uses an embedded SSH server based on Apache Mina SSHD for Git hosting. This SSH server does not authenticate against operating system user accounts on the host running Bitbucket and does not grant a standard interactive shell. It only permits a supported set of Git commands.

Therefore:

- `git` in the URL is not a Linux account that needs to be created on the server.
- Do not edit `/etc/passwd` or `authorized_keys` on the Linux host to troubleshoot Bitbucket user SSH keys.
- Do not run `ssh bitbucket-host` expecting to receive a shell.
- Enabling SSH access and configuring the SSH port/base URL are administrator settings inside Bitbucket.

### 2.4. Bitbucket Cloud Differs from Data Center

| Platform | Common SSH endpoint | Notes |
| --- | --- | --- |
| Bitbucket Data Center | Hostname/port published by the instance, e.g. `bitbucket.example.com:7999` | Copy URL from Clone → SSH |
| Bitbucket Cloud | `bitbucket.org` or the Cloud SSH endpoint documented by Atlassian | Do not use Data Center ports/hosts |

If you are troubleshooting Bitbucket Cloud, refer to Cloud-specific documentation. Key inventory, agent, and host alias steps remain similar, but do not use the Data Center URL examples in this lesson.

## 3. Gathering Information Before Making Changes

Do not start by generating a new key or deleting all SSH keys. First, record the current state.

### 3.1. Check the Remote URL

Inside the repository directory:

```bash
git remote -v
git remote get-url origin
git config --show-origin --get core.sshCommand
```

Check:

- Does `origin` point to the right Bitbucket instance?
- Does the URL use SSH or HTTPS?
- Do the hostname and port match the URL from Clone → SSH?
- Are the project key and repository slug accurate?
- Does `core.sshCommand` override the SSH client or IdentityFile?

If the remote URL is `https://...`, SSH key commands will not affect that Git connection.

### 3.2. Check the SSH Client

Linux/macOS/Git Bash:

```bash
ssh -V
which ssh
which git
```

Windows PowerShell:

```powershell
ssh -V
where.exe ssh
where.exe git
```

If multiple OpenSSH builds, Git for Windows, PuTTY/Plink, or an IDE-bundled SSH client exist, note exactly which tool Git is invoking. Terminal and Sourcetree may use two different SSH clients.

### 3.3. Check SSH/Git Environment Variables

Linux/macOS/Git Bash:

```bash
printf '%s\n' "$GIT_SSH"
printf '%s\n' "$GIT_SSH_COMMAND"
printf '%s\n' "$SSH_AUTH_SOCK"
```

Windows PowerShell:

```powershell
$env:GIT_SSH
$env:GIT_SSH_COMMAND
$env:SSH_AUTH_SOCK
```

These variables can cause Git to use a different SSH client or agent than expected. Record their values before changing anything. Do not set `GIT_SSH` to the path of a key file; this variable points to an SSH executable/wrapper, whereas the private key is selected via SSH config or `-i`.

### 3.4. Check Key Files and Fingerprints

Linux/macOS/Git Bash:

```bash
ls -la ~/.ssh
ssh-keygen -lf ~/.ssh/id_ed25519_work.pub
```

Windows PowerShell:

```powershell
Get-ChildItem "$env:USERPROFILE\.ssh"
ssh-keygen -lf "$env:USERPROFILE\.ssh\id_ed25519_work.pub"
```

The SHA-256 fingerprint helps identify a key without sharing the private key contents. Compare the `.pub` file's fingerprint with the fingerprint displayed in the Bitbucket profile or access keys list.

### 3.5. Never Share Private Keys with Anyone

In a key pair:

- `id_ed25519_work` is the **private key**: keep it secret on your machine/secret store.
- `id_ed25519_work.pub` is the **public key**: safe to register in Bitbucket.

Only copy the contents of the `.pub` file into Bitbucket. Never send a private key via email, chat, tickets, repositories, wikis, or logs. When sharing SSH logs for support, review and redact internal hostnames, usernames, personal paths, IPs, and sensitive information per organizational policy.

## 4. Checking the SSH Agent and Loaded Keys

### 4.1. List Identities in the Agent

Linux/macOS/Git Bash:

```bash
ssh-add -l
ssh-add -L
```

Windows PowerShell:

```powershell
Get-Service ssh-agent
ssh-add -l
ssh-add -L
```

- `ssh-add -l` lists fingerprints of loaded keys.
- `ssh-add -L` displays the public keys the agent can offer.
- If no keys are loaded, the SSH client may try default files in `~/.ssh` or those declared in config.
- If `Could not open a connection to your authentication agent` appears, the agent is not running or the shell is not connected to that agent.

It is not necessary to load all private keys into the agent. When a machine has multiple identities, load only the needed keys and configure SSH to select the exact key.

### 4.2. Load the Correct Private Key

Linux/macOS/Git Bash:

```bash
ssh-add ~/.ssh/id_ed25519_work
ssh-add -l
```

Windows PowerShell:

```powershell
ssh-add "$env:USERPROFILE\.ssh\id_ed25519_work"
ssh-add -l
```

Replace the path with the actual private key. If the key has a passphrase, enter it at the agent prompt.

On Windows, OpenSSH Authentication Agent may need to be enabled by an administrator or per organizational endpoint policy. If using Pageant/Plink, ensure Git is actually using that PuTTY toolchain; loading a key into the OpenSSH agent does not automatically make Pageant aware of it.

### 4.3. Verify the Agent Can Sign with the Key

A verbose line such as:

```text
Offering public key: /home/developer/.ssh/id_ed25519_work
Server accepts key: ...
Agent admitted failure to sign using the key.
```

indicates the server recognized the public key, but the client/agent failed to complete the signing step. Check:

- Does the private key still exist and remain readable?
- Does the agent hold the corresponding identity or only a public key?
- Does the key require a passphrase or hardware confirmation?
- Is an old agent, agent forwarding, or another key manager interfering?
- Are the terminal and IDE using the same `SSH_AUTH_SOCK`/agent?

For keys based on a hardware authenticator, confirm the touch/presence prompt required by the key. Some hardware key types require compatible Bitbucket and OpenSSH versions.

### 4.4. Check Private Key File Permissions

On Linux/macOS, private keys typically must be readable only by the owner:

```bash
chmod 600 ~/.ssh/id_ed25519_work
```

If OpenSSH reports that private key permissions are too open, the client may refuse to use the key. Do not run `chmod` on the public key file to resolve an authentication error.

On Windows, open Properties → Security for the private key and ensure only the appropriate user, SYSTEM, and Administrators have required access. Do not grant read permissions to Everyone/Users.

### 4.5. Multiple Keys in the Agent Can Cause Wrong Identity Selection

When the agent holds multiple identities, SSH may try several keys in order. Bitbucket might accept a valid key that belongs to an account without access to the repository.

Read the logs to find:

```text
Offering public key: ...
Offering public key: ...
Offering public key: ...
```

Do not only check that "a key is loaded." Identify the **fingerprint of the key actually offered** and match it against the expected account.

## 5. Registering the Public Key to the Right Bitbucket Account

### 5.1. Personal SSH Keys Are Bound to One Account

In Bitbucket Data Center, a personal SSH key is attached to a Bitbucket account and uses that account's permissions. An administrator must enable SSH access for Git repositories before users can use SSH.

Procedure:

1. Create or choose a dedicated key pair for the corporate account.
2. Obtain the fingerprint of the public key.
3. Log in to Bitbucket with the exact corporate account.
4. Open profile/account settings.
5. Select **SSH keys → Add key**.
6. Paste the entire contents of the public key (`.pub`) file.
7. Set a clear label, e.g., `Work laptop - Windows`.
8. Check expiry per administrator policy.
9. Compare the fingerprint after saving.

If you added the key but SSH still authenticates as another account, check the fingerprint of the offered key and the key list on the right profile.

### 5.2. Personal Keys and System Access Keys Are Not Interchangeable

Bitbucket Data Center has two distinct key purposes:

| Key type | Attached to | Scope/permission |
| --- | --- | --- |
| **Personal SSH key** | A user account | Inherits that user's project/repository permissions |
| **Project access key** | A project | Permissions granted to a system across repositories in the project |
| **Repository access key** | A repository | Permissions granted to a system on that repository |

Project/repository access keys can be configured as **Read** or **Read/Write**. These are keys for systems such as build/deploy servers, not personal identities. A key already used as a personal key cannot simultaneously be reused as a project/repository access key, and vice versa.

### 5.3. Choosing the Right Key Type for the Scenario

- Developers working interactively day-to-day: use a personal SSH key.
- CI jobs that only need clone/fetch: consider a system access key with Read permission.
- CI/deployment needing push/tag: grant Read/Write only when genuinely required.
- Do not use an employee's personal private key as a long-term credential for a build server.
- Do not grant Read/Write just to "test getting it working"; start with least privilege.

### 5.4. Check If the Key Is Already Registered Elsewhere

Bitbucket may reject a public key already assigned to another account or access key. If you encounter a message stating the key is already registered:

1. Do not attempt to share the same private key across multiple identities.
2. Identify the current owner using the fingerprint and administrator.
3. If a separate identity is needed, generate a new key pair for the new account/system.
4. Do not delete the old key before verifying whether another pipeline, deploy job, or machine relies on it.

### 5.5. Check Repository Permissions After Authentication

Once the SSH key is accepted by Bitbucket:

- Verify the mapped account is correct.
- Check repository membership/project permissions.
- For clone/fetch, verify Read permission.
- For push, verify Write permission and branch permissions.
- If using a system access key, check whether Read or Read/Write is granted.
- Check whether the project/repository key is restricted by administrator management or expired.

Do not grant admin permissions to fix an SSH error. Grant only the minimum permissions required for the needed operation.

## 6. Configuring Multiple Accounts with SSH Host Aliases

### 6.1. Common Scenario

A developer uses the same machine for:

- Corporate Bitbucket account: `developer@company.example`.
- Personal Bitbucket account: `developer@personal.example`.

If both keys are loaded without key selection rules, SSH may offer the wrong identity. The Git commit author may still show the corporate email while SSH authentication uses the personal key.

### 6.2. Generate Separate Keys for Each Account

Linux/macOS/Git Bash:

```bash
ssh-keygen -t ed25519 -C "developer@company.example" \
  -f ~/.ssh/id_ed25519_bitbucket_work

ssh-keygen -t ed25519 -C "developer@personal.example" \
  -f ~/.ssh/id_ed25519_bitbucket_personal
```

Windows PowerShell can run the same `ssh-keygen` with Windows paths:

```powershell
ssh-keygen -t ed25519 -C "developer@company.example" -f "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_work"
ssh-keygen -t ed25519 -C "developer@personal.example" -f "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_personal"
```

Register each corresponding `.pub` file in the appropriate Bitbucket account. Keep private keys on the machine and set a passphrase according to security policy.

### 6.3. Configure `~/.ssh/config`

Example for one Bitbucket Data Center host, SSH port `7999`:

```sshconfig
Host bitbucket-work
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_bitbucket_work
    IdentitiesOnly yes

Host bitbucket-personal
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_bitbucket_personal
    IdentitiesOnly yes
```

Meaning:

- `Host`: nickname chosen by the developer.
- `HostName`: actual SSH hostname of Bitbucket.
- `User git`: user of the Git SSH endpoint.
- `Port`: actual SSH port published by the administrator.
- `IdentityFile`: private key dedicated to that identity.
- `IdentitiesOnly yes`: instructs SSH to prioritize declared identities rather than trying every key held by the agent.

On Windows, the file is typically located at `C:\Users\<username>\.ssh\config`. The `IdentityFile` path can use `C:/Users/<username>/.ssh/id_ed25519_bitbucket_work`.

### 6.4. Use the Alias in Git Remotes

For the corporate account:

```bash
git clone ssh://git@bitbucket-work:7999/PLATFORM/service-api.git
```

For the personal account:

```bash
git clone ssh://git@bitbucket-personal:7999/PERSONAL/demo.git
```

If the repository is already cloned, update the remote with the corresponding URL:

```bash
git remote set-url origin \
  ssh://git@bitbucket-work:7999/PLATFORM/service-api.git
git remote -v
```

In this example, `bitbucket-work` is an alias from SSH config; Bitbucket still receives the real hostname `bitbucket.example.com`.

### 6.5. Verify Applied SSH Config

```bash
ssh -G bitbucket-work
```

Inspect the resolved values:

- `hostname`
- `user`
- `port`
- `identityfile`
- `identitiesonly`

If the values differ from expectations, check the ordering of `Host` blocks, wildcard `Host *`, `Include` directives, and which config file the SSH client is actually reading.

### 6.6. `git config user.name` Does Not Select the SSH Account

Example:

```bash
git config user.name "Developer Company"
git config user.email "developer@company.example"
```

These two values set the commit's author/committer metadata. They **do not select a private key**, do not change the SSH identity, and do not log in to Bitbucket using the account matching that email.

To choose an SSH identity, use SSH config, `IdentityFile`, `IdentitiesOnly`, or per-repository `core.sshCommand`.

## 7. Testing Connection with a Specific Key

### 7.1. Direct SSH Test

For Bitbucket Data Center port `7999`:

```bash
ssh -vvv -T \
  -p 7999 \
  -i ~/.ssh/id_ed25519_bitbucket_work \
  -o IdentitiesOnly=yes \
  git@bitbucket.example.com
```

Replace the host, port, and private key path according to the repository's SSH URL. This command:

- Bypasses Git's remote selection in the current repository.
- Specifies a concrete private key via `-i`.
- Restricts SSH to the specified identity via `IdentitiesOnly=yes`.
- Enables verbose logging via `-vvv`.
- Disables interactive terminal allocation via `-T`.

If using a host alias:

```bash
ssh -vvv -T bitbucket-work
```

Bitbucket Data Center does not provide a standard Linux shell. Do not treat the absence of a shell prompt as an error; the goal is to verify whether the SSH handshake and public-key authentication succeed.

### 7.2. Verify with an Actual Git Operation

After the SSH test authenticates, test the repository:

```bash
git ls-remote origin
```

This command reads refs from the remote without modifying the repository. If you need to test push permissions, use a sandbox repository and a test branch per team procedure; never test-push to a protected or production branch.

### 7.3. Enable Logging for the Exact Git Command

SSH does not use HTTP transport; `GIT_CURL_VERBOSE` will not help explain SSH public-key authentication. Use Git trace and SSH verbose logging.

Linux/macOS/Git Bash:

```bash
GIT_TRACE=1 GIT_SSH_COMMAND="ssh -vvv" git ls-remote origin
```

Windows PowerShell:

```powershell
$env:GIT_TRACE = '1'
$env:GIT_SSH_COMMAND = 'ssh -vvv'
git ls-remote origin
Remove-Item Env:GIT_TRACE
Remove-Item Env:GIT_SSH_COMMAND
```

The variables above are set only temporarily in the current terminal. Remove them after collecting logs to avoid affecting subsequent Git operations.

### 7.4. Force Git to Use One Private Key to Confirm a Hypothesis

In Git Bash/Linux/macOS, you can run a test command without altering repository configuration:

```bash
GIT_SSH_COMMAND="ssh -vvv -i ~/.ssh/id_ed25519_bitbucket_work -o IdentitiesOnly=yes" \
  git ls-remote origin
```

In PowerShell:

```powershell
$env:GIT_SSH_COMMAND = 'ssh -vvv -i C:/Users/DEV/.ssh/id_ed25519_bitbucket_work -o IdentitiesOnly=yes'
git ls-remote origin
Remove-Item Env:GIT_SSH_COMMAND
```

Replace `DEV` and the path with the actual path. If the forced-key command succeeds while the normal command fails, the root cause usually lies in SSH config, the agent, the IDE, or a Git SSH override.

## 8. Reading Verbose SSH Logs to Find the Root Cause

### 8.1. Key Log Lines

| Log line | Interpretation |
| --- | --- |
| `Connecting to host ... port ...` | Confirms the hostname/port the client is calling |
| `Connection established` | TCP connection has been established |
| `identity file ... type -1` | SSH does not recognize a key at that path or the file does not exist |
| `no such identity: ...` | The key path in config does not exist |
| `Offering public key: ... SHA256:...` | Client is offering this key; compare the fingerprint |
| `Server accepts key` | Server recognizes the public key; signing step still must complete |
| `Agent admitted failure to sign using the key` | Agent/private key failed to sign the challenge |
| `Authentications that can continue: publickey` | Server still requires public-key auth; offered key did not complete/was not accepted |
| `Authentication succeeded (publickey)` | SSH authentication succeeded |
| `Host key verification failed` | Client could not verify the SSH server's identity |
| `Connection timed out` | Failed to complete TCP connection to the endpoint |

### 8.2. No `Offering public key` Line Appears

Check:

1. Does `IdentityFile` point to the correct private key path?
2. Does the file exist and is it readable?
3. Does SSH config apply the right `Host` alias?
4. Is `IdentitiesOnly yes` unexpectedly restricting keys?
5. Is the agent running and holding the key?
6. Is the IDE using a different SSH client than the terminal?

If the log reports `no such identity`, fix the path to point to the **private key**. Never point `IdentityFile` to the `.pub` file.

### 8.3. `Offering public key` Appears with the Wrong Fingerprint

Compare the fingerprint in the log against the fingerprint from:

```bash
ssh-keygen -lf ~/.ssh/id_ed25519_bitbucket_work.pub
```

If the fingerprints differ:

- Check which `IdentityFile` is being applied.
- Check whether the agent is offering multiple keys.
- Add `IdentitiesOnly yes` to the host block.
- Use separate aliases for corporate and personal accounts.
- Verify the Git remote uses the right alias.

### 8.4. Server Accepts Key but Agent Cannot Sign

This differs from an unregistered public key. The server recognized the public key, but the client could not prove possession of the corresponding private key.

Check:

- Does the agent hold the corresponding private key?
- Does the key have an unlocked passphrase?
- Was the private key moved/deleted after being loaded into the agent?
- Is the agent encountering an error with a key manager/hardware authenticator?
- Try specifying the private key directly using `-i` and `IdentitiesOnly=yes`.

Do not re-register the same public key multiple times; fix the client's signing capability first.

### 8.5. Authentication Succeeds but the Git Operation Still Fails

When the log shows `Authentication succeeded (publickey)`, shift focus to authorization checks:

1. Does the key fingerprint belong to the right corporate account?
2. Does that account have Read/Write permissions on the repository?
3. Does the repository URL have the correct project key and slug?
4. For clone/fetch, does the account/access key have Read permission?
5. For push, does it have Write permission without being blocked by branch permissions/hooks?
6. If using an access key, is it scoped to the right project/repository?

Do not keep rotating keys if SSH authentication already succeeded and the error occurs at Git authorization.

## 9. Quick Diagnosis Table by Symptom

| Symptom | Common cause | Action |
| --- | --- | --- |
| `no such identity` | Wrong `IdentityFile` or moved key | Verify file and fix SSH config |
| `Offering public key` is personal key | Agent/config selected the wrong account | Use host alias and corporate key |
| No key offered | No matching key, agent/config not loaded | Check `ssh-add -l`, `IdentityFile` |
| `Agent admitted failure to sign` | Agent cannot sign with private key | Unlock/reload key, inspect agent and key manager |
| `Permission denied (publickey)` right after offering key | Public key not registered, wrong account, incompatible policy/algorithm | Compare fingerprint and SSH key policy |
| `Connection refused` | SSH port not listening or wrong port forwarding | Verify port/base URL with admin |
| `Connection timed out` | Firewall, route, or DNS | Check network connectivity to endpoint and port |
| `Host key verification failed` | Host key changed or wrong host | Verify server fingerprint before modifying `known_hosts` |
| SSH auth succeeds, `git ls-remote` rejected | Wrong repo path or missing Read permission | Check remote URL and repository permissions |
| Clone works but push rejected | Read-only access, branch restriction, or hook | Check Write permission and branch policy |
| Terminal works, Sourcetree fails | Sourcetree uses a different SSH client/agent | Align SSH client and identity configuration |

## 10. Resolving Common Causes

### 10.1. Public Key Not Added to the Right Profile

Symptoms:

- SSH offered the right fingerprint.
- Bitbucket continues returning `Permission denied (publickey)`.
- The public key does not appear in the SSH keys of the desired account.

Resolution:

1. Obtain the fingerprint from the local private/public key pair.
2. Log in to Bitbucket with the right account.
3. Open **Manage account → SSH keys**.
4. Check fingerprint, label, and expiry.
5. If missing, add the contents of `.pub`.
6. Re-run the SSH test using the exact private key.

If the key is already attached to another account, generate a separate key pair for the new account rather than trying to re-register the same key.

### 10.2. Key Expired or Blocked by Policy

A Bitbucket administrator can enforce restrictions on key type, key length, and expiry. Check:

- Has the key's expiry date passed?
- Has the administrator restricted allowed key algorithms?
- Does the SSH client support an algorithm permitted by Bitbucket?
- Is a hardware-backed key supported by the Bitbucket and SSH client versions?

Bitbucket Data Center supports key types such as ED25519, RSA2, ECDSA, and certain security-key types; administrators can restrict allowed key types. DSA is legacy and should not be chosen for new keys.

If an older key uses RSA/SHA-1 signatures and the client/server no longer accepts this algorithm, generate a new key under current policy, preferring ED25519 when supported. Do not re-enable weak algorithms just to bypass the error.

### 10.3. SSH Config Points to a Moved Private Key

Symptoms:

```text
debug1: Trying private key: /home/dev/.ssh/id_ed25519_work
debug3: no such identity: /home/dev/.ssh/id_ed25519_work: No such file or directory
```

Actions:

1. Check if the private key file exists.
2. Check the path in `IdentityFile`.
3. Use an absolute path if the shell/IDE has different `HOME` values.
4. Check symbolic links, mounted home directories, and file read permissions.
5. Reload the key into the agent after fixing.

### 10.4. Mixing OpenSSH and PuTTY on Windows

Windows may have multiple SSH toolchains:

- Windows OpenSSH (`ssh.exe`, `ssh-agent`).
- Git for Windows OpenSSH.
- PuTTY (`plink.exe`) and Pageant.
- SSH client bundled in Sourcetree or an IDE.

Inspect:

```powershell
where.exe ssh
where.exe plink
where.exe git
git config --show-origin --get core.sshCommand
```

Rules:

- If Git uses OpenSSH, load keys into the OpenSSH agent and configure `~/.ssh/config`.
- If Git uses Plink, load keys into Pageant and ensure `GIT_SSH`/Git SSH configuration points to the Plink executable.
- Do not set `GIT_SSH` to Pageant; Pageant is an agent, not an SSH client.
- Do not assume keys loaded into Pageant will appear in OpenSSH's `ssh-add -l`.
- After changing environment variables, reopen the terminal/IDE to pick up the new configuration.

In Sourcetree, check the SSH client selected in Tools/Options and ensure it uses the right key manager. If command line works while Sourcetree fails, compare the SSH executable, agent, and remote URL between the two environments.

### 10.5. SSH Agent Not Running or Not Connected to Terminal

Linux/macOS:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519_bitbucket_work
ssh-add -l
```

Windows:

```powershell
Get-Service ssh-agent
ssh-add "$env:USERPROFILE\.ssh\id_ed25519_bitbucket_work"
ssh-add -l
```

If the service is stopped or cannot start, follow device/endpoint policy or contact an administrator. Do not disable endpoint security to run the SSH agent.

### 10.6. Network or Wrong Port

PowerShell:

```powershell
Test-NetConnection bitbucket.example.com -Port 7999
```

Linux/macOS:

```bash
nc -vz bitbucket.example.com 7999
getent hosts bitbucket.example.com
```

Replace the port with the value in the SSH clone URL. If TCP fails to connect:

- Verify the hostname resolves properly.
- Check VPN, firewall, proxy, and outbound rules.
- Confirm the SSH port is published by the load balancer.
- Check port forwarding from the external port to Bitbucket's SSH listener.
- Confirm the SSH service/app has been enabled by the administrator.

If the TCP connection establishes but fails with `Permission denied (publickey)`, focus on identity and key registration instead of opening further firewall rules.

### 10.7. Server Host Key Changed

SSH maintains a list of trusted host keys in the `known_hosts` file. If the server host key changes, the client may report:

```text
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
Host key verification failed.
```

This checks **server identity**, which differs from the personal public key used for user authentication. Causes include Bitbucket migration, an SSH endpoint host change, or risk of connecting to a spoofed host.

Safe procedure:

1. Stop connecting and do not disable host-key checking.
2. Contact the Bitbucket administrator via a trusted channel to verify the new host key fingerprint.
3. Compare the observed fingerprint against the fingerprint from the independent administrative channel.
4. Only after verification, remove the corresponding old entry.

Example finding an entry on a non-default SSH port:

```bash
ssh-keygen -F '[bitbucket.example.com]:7999'
```

After the administrator confirms the new fingerprint, you can remove the old entry:

```bash
ssh-keygen -R '[bitbucket.example.com]:7999'
```

On the next connection, verify the displayed fingerprint before accepting it. Do not use `StrictHostKeyChecking=no` as a default workaround.

### 10.8. Wrong Remote Path or Confusing SSH/HTTPS

Run:

```bash
git remote -v
```

Compare against the Clone → SSH URL. Common mistakes:

- Using the web UI hostname when the SSH base URL is a different hostname.
- Using an internal port instead of the public port behind a load balancer.
- Wrong project key due to incorrect casing.
- Wrong repository slug.
- Copying an HTTPS URL while troubleshooting an SSH key.
- Using an alias not declared in SSH config.

Retrieve the URL again from the Bitbucket UI and update with `git remote set-url origin <SSH_URL>`.

### 10.9. Local Folder Write Permissions

If SSH authentication succeeded but Git reports it cannot create directories, lock files, or write objects to the local repository, check:

- Are you inside the right repository directory?
- Does the current user have write permission on the directory?
- Is antivirus, backup agent, or file sync locking files?
- Does the repository belong to another user or was it cloned with elevated privileges?

Do not run all Git commands as Administrator/root to bypass permission errors. Keep the same user identity for cloning and daily operations.

## 11. Checking Configuration on the Bitbucket Data Center Side

### 11.1. Administrators Must Verify the SSH Service

If multiple developers hit the error simultaneously, or no one can SSH to the instance, an administrator must check:

1. Is SSH access enabled in **Server settings**?
2. Is the **Bitbucket Server - SSH** app enabled?
3. Are the SSH port and SSH base URL accurate?
4. Does the load balancer have a listener and TCP forwarding for SSH?
5. Is the external port forwarded to Bitbucket's SSH listener?
6. Does the firewall permit the developer/runner source network?
7. Does the hostname in the Clone → SSH URL resolve to the right load balancer/endpoint?

Bitbucket Data Center requires load balancer configuration for SSH access. An HTTP reverse proxy serving the web UI does not automatically mean SSH is proxied properly.

### 11.2. Checking Account Mapping

When the SSH client offers the right fingerprint but Bitbucket maps it to an unexpected account:

- Search for the fingerprint in the desired account's profile SSH keys.
- Check whether the key is registered on another account.
- Check key expiry and key policy.
- Verify the user account is still active and has access to the project/repository.
- If using an access key, verify the key sits on the right project/repository and has the right Read or Read/Write permission.

Do not rely on the email comment inside the `.pub` file to deduce the Bitbucket account. The comment is a label set by whoever generated the key; the fingerprint and key list inside Bitbucket determine where the key is registered.

### 11.3. Checking SSH URL and Load Balancer

Administrators should compare:

| Setting | Question |
| --- | --- |
| Bitbucket base URL | Which hostname does the web UI use? |
| SSH base URL | Which hostname does the Git SSH URL publish? |
| SSH port | Which port does the listener use? |
| Port forwarding | Is there forwarding from an external port to an internal port? |
| Load balancer | Is there a TCP listener/backend for SSH? |
| Firewall | Is the path from developer/runner to the SSH endpoint open? |

If the HTTP proxy runs on a different host than Bitbucket, the SSH base URL may need to point to the host actually serving SSH or the port-forwarded host/port. Do not arbitrarily set the hostname to match the web URL.

### 11.4. Server SSH Host Key

Administrators should publish the host key fingerprint via a trusted internal channel, especially when:

- Migrating Bitbucket to a new host.
- Changing the SSH service or load balancer endpoint.
- Rotating the host key.
- Changing port forwarding.

Developers compare the fingerprint they observe against the administrator's announcement before updating `known_hosts`.

## 12. Integrating SSH Keys in CI and Automated Systems

### 12.1. Use System Access Keys for Build/Deploy

Bitbucket Data Center supports project/repository access keys for external systems such as build servers or deployment services. This avoids storing a developer's personal credentials on job runners.

Choose permissions:

| Job requirement | Appropriate permission |
| --- | --- |
| Clone/fetch source code | Read |
| Push branches/tags or perform Git write operations | Read/Write if truly required |

Access keys are attached to a project or repository. A project key applies to all repositories in the project; a repository key applies only to that repository.

### 12.2. Protecting Private Keys in CI

- Store private keys in the CI secret store/credential manager.
- Never commit keys into repositories or pipeline YAML.
- Never print private keys or passphrases to build logs.
- Restrict secret read access to the appropriate project/pipeline.
- Prefer dedicated keys per system/job or narrow scopes.
- Set expiry/rotation and assign a responsible owner.
- Revoke keys when a runner/service is retired or suspected of exposure.

### 12.3. `known_hosts` on Runners

CI runners must also verify Bitbucket's host key. Do not automatically accept any host key by disabling strict checking.

Procedure:

1. Obtain the host key fingerprint from the administrator via a trusted channel.
2. Create a `known_hosts` entry from a trusted source.
3. Store the entry in a managed CI variable/secret or governed image.
4. Check that the hostname and port match the SSH URL.
5. Rotate the entry per procedure when the SSH endpoint changes.

### 12.4. Do Not Accidentally Use Personal Keys in Pipelines

If pipeline logs show SSH offering a developer's fingerprint:

- Check the job's secret variables/SSH agent.
- Check `IdentityFile` and `GIT_SSH_COMMAND`.
- Verify whether the key is a system access key.
- Replace it with a dedicated access key carrying appropriate scope/permissions.

Do not fix this by granting broader repository permissions to a personal account just to keep a pipeline running.

## 13. Ordered Troubleshooting Runbook

### 13.1. 8-Step Procedure

```mermaid
flowchart TD
    A["1. Collect error + git remote"] --> B["2. Verify host/port/SSH URL"]
    B --> C{"TCP connects?"}
    C -- "No" --> D["Check DNS, VPN, firewall, LB, port"]
    C -- "Yes" --> E["3. Check SSH client, config, and agent"]
    E --> F["4. Run ssh -vvv with specific key"]
    F --> G{"Correct fingerprint offered?"}
    G -- "No" --> H["Fix IdentityFile, agent, host alias"]
    G -- "Yes" --> I["5. Match key in Bitbucket"]
    I --> J{"SSH authentication succeeds?"}
    J -- "No" --> K["Check key registration, expiry, algorithm"]
    J -- "Yes" --> L["6. Check account and repository permissions"]
    L --> M["7. Run git ls-remote / Git test"]
    M --> N["8. Document result and update runbook"]
```

### 13.2. Information to Record in an Incident

| Field | Example |
| --- | --- |
| Platform | Bitbucket Data Center 11.0 |
| SSH endpoint | `bitbucket.example.com:7999` |
| Repository | `PLATFORM/service-api` |
| Remote URL | SSH URL with internal info redacted per policy |
| Failed command | `git fetch origin` |
| Error | `Permission denied (publickey)` |
| SSH client | OpenSSH version |
| Expected account | Corporate account |
| Offered fingerprint | SHA256 fingerprint, never private key |
| Agent | OpenSSH agent/Pageant/IDE agent |
| Result of direct SSH test | Success/Failure |
| Result of `git ls-remote` | Success/Failure |

### 13.3. Collecting Logs Safely

Verbose SSH logs can contain:

- Internal usernames and hostnames.
- Home directory paths.
- Public key fingerprints.
- System IP/ports.
- Proxy/agent details.

Never send private keys, passphrases, tokens, or secrets in tickets. Share only reviewed logs permitted by organizational security guidelines.

### 13.4. When to Escalate to a Bitbucket Administrator

Escalate when:

- SSH access is disabled or the SSH app is not running.
- Multiple users hit the same error on one endpoint.
- Load balancer/firewall/port forwarding are outside developer control.
- The key fingerprint is right, yet Bitbucket rejects the key.
- A key is registered on the wrong account or blocked by policy/expiry.
- Server host key verification is needed after migration/rotation.
- Authentication succeeds, yet repository permissions are incorrect.

Attach the timestamp, SSH endpoint, repository path, offered fingerprint, SSH client version, and sanitized logs.

## 14. Case Study: Developer Machine Uses Personal Key by Mistake

### 14.1. Context

A developer has two accounts:

- Corporate account: `dev@company.example`, with Read/Write permissions on project `PLATFORM`.
- Personal account: `dev@personal.example`, with access only to personal projects.

The machine has two private keys:

```text
~/.ssh/id_ed25519_work
~/.ssh/id_ed25519_personal
```

The corporate repository has SSH URL:

```text
ssh://git@bitbucket.example.com:7999/PLATFORM/payments.git
```

When running `git fetch origin`, the developer receives:

```text
git@bitbucket.example.com: Permission denied (publickey).
fatal: Could not read from remote repository.
```

### 14.2. Diagnosis

1. `git remote -v` confirms the URL has the correct project/repository and port.
2. `ssh-add -l` shows both keys are loaded.
3. `ssh -vvv -T -p 7999 git@bitbucket.example.com` shows SSH offering the personal key fingerprint first.
4. That fingerprint belongs to the personal account, not the corporate account.
5. Bitbucket does not authenticate the key to an account with permissions on the corporate repository.

The root cause is not an incorrect `git config user.email`. The SSH client selected the wrong private key.

### 14.3. Remediation

Add two host aliases to `~/.ssh/config`:

```sshconfig
Host bitbucket-work
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_work
    IdentitiesOnly yes

Host bitbucket-personal
    HostName bitbucket.example.com
    User git
    Port 7999
    IdentityFile ~/.ssh/id_ed25519_personal
    IdentitiesOnly yes
```

Register the `id_ed25519_work` public key in the corporate account. Then update the remote:

```bash
git remote set-url origin \
  ssh://git@bitbucket-work:7999/PLATFORM/payments.git
git ls-remote origin
```

Expected result: SSH offers the work key fingerprint, Bitbucket authenticates the corporate account, and `git ls-remote` reads refs.

### 14.4. Final Verification

- `ssh -G bitbucket-work` shows the correct HostName, User, Port, and IdentityFile.
- `ssh -vvv -T bitbucket-work` offers the right fingerprint.
- `git remote -v` shows host alias `bitbucket-work`.
- `git ls-remote origin` succeeds.
- `git config user.name` and `user.email` remain set per the company's commit author policy.
- The personal key still works on personal repositories via alias `bitbucket-personal`.

## 15. Hands-On Lab: Finding the Wrong Key and Configuring the Right Account

**Environment:** A Bitbucket Data Center test instance or sandbox provided by the instructor. Use test accounts and newly generated key pairs. Do not use production private keys or personal private keys used for real work.

### Part A — Inventory

1. Check the SSH client version.
2. List files in `.ssh`.
3. List fingerprints of public keys.
4. Run `ssh-add -l` and record current identities.
5. Run `git remote -v` in the sandbox repository.
6. Confirm the URL matches Clone → SSH.

### Part B — Test a Specific Key

1. Choose a test private key.
2. Run `ssh -vvv -T -p <SSH_PORT> -i <PRIVATE_KEY> -o IdentitiesOnly=yes git@<SSH_HOST>`.
3. Record the fingerprint on the `Offering public key` line.
4. Compare against the fingerprint in the test Bitbucket account.
5. If authentication fails, classify by log: missing key, agent failed to sign, unregistered key, key policy, or endpoint.

Do not include private keys in the report. Record only SHA-256 fingerprints and masked filenames if needed.

### Part C — Create Two Identities and Host Aliases

1. Generate two separate test key pairs for account A and account B.
2. Register public key A in account A, public key B in account B.
3. Add two host blocks to SSH config.
4. Run `ssh -G <ALIAS_A>` and `ssh -G <ALIAS_B>`.
5. Verify IdentityFile, HostName, User, and Port for each alias.
6. Clone two sandbox repositories via their respective aliases.
7. Run `git remote -v` to verify remote URLs.

### Part D — Distinguish Authentication and Authorization

Run tests on the sandbox repository:

- Account A has Read: `git ls-remote` must succeed.
- Account A lacks Write: test push only on a sandbox branch and record the rejection result.
- Grant Write to account B per instructor guidance: test push on a sandbox branch.
- Revoke permissions after the lab.

Do not alter branch protection or grant broad permissions on shared repositories to complete the lab.

### Part E — Simulate Agent Selecting the Wrong Key

1. Load both test keys into the agent.
2. Run verbose SSH and determine the order identities are offered.
3. Add `IdentitiesOnly yes` and IdentityFile to the host aliases.
4. Re-run verbose SSH.
5. Compare fingerprints before and after configuration.

### Part F — Check Git Trace

Git Bash/Linux/macOS:

```bash
GIT_TRACE=1 GIT_SSH_COMMAND="ssh -vvv" git ls-remote origin
```

PowerShell:

```powershell
$env:GIT_TRACE = '1'
$env:GIT_SSH_COMMAND = 'ssh -vvv'
git ls-remote origin
Remove-Item Env:GIT_TRACE
Remove-Item Env:GIT_SSH_COMMAND
```

Review output and redact usernames, hostnames, home paths, IPs, or sensitive details before submitting.

### Part G — Lab Report

```text
LAB: Bitbucket SSH identity troubleshooting
BITBUCKET_PLATFORM: <DATA_CENTER_OR_CLOUD>
BITBUCKET_VERSION: <VERSION_OR_NA>
SSH_HOST: <REDACTED_HOST>
SSH_PORT: <PORT>
REPOSITORY: <PROJECT_AND_REPO>
REMOTE_URL_TYPE: <SSH_OR_HTTPS>
SSH_CLIENT: <CLIENT_AND_VERSION>
EXPECTED_ACCOUNT: <TEST_ACCOUNT_A_OR_B>
OFFERED_KEY_FINGERPRINT: <SHA256_FINGERPRINT>
KEY_REGISTERED_TO: <TEST_ACCOUNT_OR_ACCESS_KEY>
AGENT: <OPENSSH_PAGEANT_OTHER>
SSH_CONFIG_ALIAS: <ALIAS>
DIRECT_SSH_TEST: <PASS_FAIL>
GIT_LS_REMOTE: <PASS_FAIL>
READ_PERMISSION: <PASS_FAIL>
WRITE_PERMISSION: <PASS_FAIL_OR_NOT_TESTED>
ROOT_CAUSE: <CLASSIFICATION>
FIX_APPLIED: <DESCRIPTION>
PRIVATE_KEY_SHARED: NO
```

### Acceptance Criteria

| Criterion | Passing evidence |
| --- | --- |
| **Inventory** | Correctly lists SSH client, key fingerprints, agent, and remote URL |
| **Identity** | Accurately identifies offered key and owning account |
| **Configuration** | Two host aliases select the right key/host/port |
| **Authentication** | Direct SSH test succeeds with the right identity |
| **Authorization** | Distinguishes Read, Write, and branch restrictions |
| **Git** | `git ls-remote` succeeds with the configured remote |
| **Security** | No private key shared; logs sanitized |
| **Cleanup** | Test permissions revoked and secrets removed from lab environment per instructions |

## 16. Diagnostic and Preventive Checklists

### 16.1. Starting Troubleshooting

- [ ] Confirmed Bitbucket Cloud vs Data Center?
- [ ] Obtained exact SSH URL from Clone → SSH?
- [ ] Checked `git remote -v` and SSH port?
- [ ] Identified the SSH client Git actually uses?
- [ ] Checked `GIT_SSH`, `GIT_SSH_COMMAND`, and `core.sshCommand`?
- [ ] Checked identities in the SSH agent?
- [ ] Identified the fingerprint of the offered key?
- [ ] Matched the fingerprint against the right Bitbucket account?
- [ ] Checked SSH config and `IdentityFile`?
- [ ] Distinguished authentication, authorization, and host-key verification?

### 16.2. Before Changing Keys/Config

- [ ] Backed up current SSH config?
- [ ] Identified which machines/CI jobs use the key?
- [ ] Checked key expiry and algorithm policy?
- [ ] Verified owner of the old key?
- [ ] Generated a separate key if a new account/system identity is needed?
- [ ] Registered only the `.pub` public key in Bitbucket?
- [ ] Protected private key with appropriate passphrase/ACL/secret store?
- [ ] Scoped access key permission to Read or Read/Write as needed?

### 16.3. Before Closing the Incident

- [ ] SSH offers the correct fingerprint?
- [ ] Bitbucket maps the key to the right account/access key?
- [ ] `git ls-remote` works?
- [ ] Push tested safely in sandbox if needed?
- [ ] Sourcetree/IDE/CI use the expected identity configuration?
- [ ] Host key verified if changed?
- [ ] Logs sanitized before sharing?
- [ ] No private key/passphrase/token in tickets or reports?
- [ ] Runbook and root cause updated?

## 17. Self-Check Questions

**1. What does `Permission denied (publickey)` usually indicate?**  
The SSH client did not complete public-key authentication with Bitbucket; determine which key is offered and why the server rejects it.

**2. How do authentication and authorization differ?**  
Authentication establishes identity; authorization determines whether that identity has permission to read/write the repository.

**3. What user does a Data Center SSH URL typically use?**  
Usually `git`; the actual Bitbucket account is determined from the registered public key.

**4. Should `git@host` be replaced with the Bitbucket username?**  
No. Use the SSH URL provided by Clone → SSH; `git` is the SSH user of the Git endpoint.

**5. Does `git config user.name` determine the SSH account?**  
No. It sets the commit's author metadata; the SSH account is determined by the key sent by the SSH client.

**6. Where is a personal SSH key attached?**  
To a Bitbucket user account, using that account's permissions.

**7. Who are project/repository access keys for?**  
For systems such as build/deploy servers that need repository access without using personal credentials.

**8. Can a personal key be reused as a repository access key?**  
No. Bitbucket separates keys for user accounts from keys for system/project/repository access.

**9. What is `ssh-add -l` used for?**  
Listing fingerprints of identities currently loaded in the SSH agent.

**10. How does `ssh-add -L` differ from `ssh-add -l`?**  
`-L` prints the public keys of identities in the agent; `-l` prints fingerprints.

**11. Which file must `IdentityFile` point to?**  
The private key, not the public key ending in `.pub`.

**12. What does `IdentitiesOnly yes` do?**  
Restricts SSH to using identities configured for the host, avoiding trying multiple other keys in the agent.

**13. Why are host aliases needed when using two Bitbucket accounts?**  
Each alias can specify its own private key, ensuring corporate and personal repositories use the right identity.

**14. Can the same key pair be used for corporate and personal accounts?**  
It should not be. Generate separate key pairs so each fingerprint binds to the right account and can be revoked independently.

**15. What does the `Offering public key` line in verbose logs indicate?**  
The key the client is attempting to send; compare its fingerprint to see whether SSH is using the right account key.

**16. What does `no such identity` usually mean?**  
SSH could not find the private key file at the configured path.

**17. What does `Agent admitted failure to sign using the key` suggest?**  
The agent recognized the key but failed to sign the challenge; check the private key, passphrase, agent, and hardware authenticator.

**18. If the server accepts the key but publickey is still denied, what should be checked?**  
Check the agent and client signing step; server recognition of the public key does not mean authentication completed.

**19. If the log shows `Authentication succeeded (publickey)` but clone is rejected, what should be checked?**  
Account mapping, repository path, and Read permission.

**20. If clone succeeds but push is rejected, what should be checked?**  
Write permission, access key type, branch permissions, and repository hooks.

**21. Is the Data Center SSH port always 7999?**  
No. 7999 is a common example; administrators may configure another port or port forwarding.

**22. Does Bitbucket Data Center use the Linux host's OpenSSH to authenticate users?**  
No. Bitbucket has an embedded SSH server for Git hosting; it does not use Linux user accounts on the host.

**23. Does `ssh -T` mean no shell prompt is requested?**  
Yes. `-T` does not request a pseudo-terminal; Bitbucket Data Center does not grant a standard interactive shell.

**24. Should `GIT_CURL_VERBOSE` be used to diagnose SSH?**  
No. SSH does not use HTTP/cURL transport; use `GIT_TRACE` and `GIT_SSH_COMMAND="ssh -vvv"`.

**25. What if terminal works while Sourcetree fails?**  
Compare the SSH client, agent, Pageant/Plink/OpenSSH, environment variables, and remote URL used by Sourcetree.

**26. Is `Host key verification failed` the same as `Permission denied (publickey)`?**  
No. Host-key verification verifies the server; public-key authentication verifies the client's user/key.

**27. Should `known_hosts` be cleared or StrictHostKeyChecking disabled when a host key changes?**  
No. Verify the host key fingerprint with the administrator first, then update only the specific entry.

**28. Which key type should be chosen for new keys?**  
Prefer ED25519 if supported by Bitbucket and SSH client/admin policy; follow key type and length rules defined by the administrator.

**29. Why should CI use system access keys instead of personal keys?**  
So credentials do not depend on an employee's account and can have scoped permissions and independent lifecycles for the job.

**30. Which permission should be granted if CI only needs to clone a repository?**  
Read. Grant Read/Write only when the job genuinely needs to push or perform write operations.

**31. Why shouldn't a private key be shared in a support ticket?**  
A private key allows anyone possessing it to impersonate the identity; only public keys and fingerprints are shared per procedure.

**32. What if a public key is already registered to another account?**  
Identify the owner and generate a new key pair for the new account; do not reuse private keys across identities.

**33. Does `git ls-remote origin` modify the repository?**  
No. It reads refs from the remote and is useful for testing connectivity and read authorization.

**34. When should firewall/load balancer be checked?**  
When TCP connections time out or are refused, or when multiple users hit errors on one SSH endpoint; publickey denied after TCP connect usually points to identity checks first.

**35. When should a Bitbucket administrator be contacted?**  
When SSH access/service, SSH base URL/port, load balancer, key policy, account mapping, or repository permissions are beyond developer control.

## References

1. [Git Operations Fail - Permission denied - publickey — Atlassian Support, Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/git-operations-fail-permission-denied-publickey/) — Verbose SSH, identifying selected key, `IdentityFile`, agent, and key registration.
2. [SSH user keys for personal use — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-user-keys-for-personal-use-776639793.html) — Account-bound personal keys, supported key types, expiry, and adding SSH keys.
3. [SSH access keys for system use — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-access-keys-for-system-use-776639781.html) — Project/repository access keys, Read/Read/Write permissions, and CI use cases.
4. [Enable SSH access to Git repositories — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/ssh-access-776640358.html) — Enabling SSH, SSH base URL, port, load balancer, and clone URL.
5. [Creating SSH keys — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/creating-ssh-keys-776639788.html) — Creating ED25519/RSA keys on Windows, Linux, and macOS.
6. [Troubleshooting SSH issues — Atlassian Support](https://confluence.atlassian.com/bbkb/troubleshooting-ssh-issues-302811847.html) — Analyzing verbose SSH logs and key/host issues.
7. [Git remote — Atlassian Git tutorials](https://www.atlassian.com/git/tutorials/syncing) — Managing remote URLs and Git synchronization operations.
8. [OpenSSH ssh_config manual](https://man.openbsd.org/ssh_config) — `Host`, `HostName`, `User`, `Port`, `IdentityFile`, and `IdentitiesOnly`.
9. [OpenSSH ssh-agent manual](https://man.openbsd.org/ssh-agent) — SSH agent and managing private keys during a session.
10. [OpenSSH ssh-add manual](https://man.openbsd.org/ssh-add) — Listing, adding, and removing identities from the agent.

## Summary

**`Permission denied (publickey)` is an SSH authentication error until logs prove otherwise.** Start with the SSH URL copied from Clone → SSH, verify the hostname/port, inspect the offered key fingerprint, and check the agent/`IdentityFile`. In Bitbucket Data Center, SSH URLs typically use the `git` user; public keys are attached to personal accounts or system access keys so Bitbucket can determine identity. If a machine has multiple accounts, create separate key pairs and use `~/.ssh/config` with `Host` aliases and `IdentitiesOnly yes`. Once SSH authentication succeeds, verify Read/Write permissions, repository path, and branch policies. Distinguish host-key verification from user-key authentication; verify the server fingerprint before updating `known_hosts`. In CI, use least-privilege system access keys, protect private keys, and enforce host-key checking. Close the incident with `git ls-remote` or a sandbox Git test, record the fingerprint/root cause, and never share private keys.
