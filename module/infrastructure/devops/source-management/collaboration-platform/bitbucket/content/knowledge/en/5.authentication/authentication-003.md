# Verifying the SSH Host Key and Testing a Secure Connection

In Bitbucket, developers commonly use SSH to clone, fetch, and push Git repositories. When running `git clone git@bitbucket.org:<workspace>/<repository>.git`, your machine must answer **two distinct security questions**: *Is the SSH server in front of me really the Bitbucket server I intend to connect to?* and *Is the user allowed to access the repository?* The first question is answered by the **SSH host key** and fingerprint verification; the second involves the **user's SSH key**, the Bitbucket account, and repository permissions.

This lesson belongs to the **Authentication** chapter of the **`COLLABORATION_BITBUCKET`** module. After studying it, you will be able to verify server identity before trusting it, understand the `known_hosts` file, safely test SSH connectivity, handle host key change warnings, and distinguish network or authentication failures from authorization errors. These practices form the foundation for collaborating across workspaces, repositories, branches, and pull requests as well as operating Pipelines and runners without bypassing security warnings.

> **Scope:** Examples use **Bitbucket Cloud**, the SSH server `bitbucket.org`, and the SSH account `git`. For Bitbucket Data Center or internal Git servers, replace `bitbucket.org` with the **actual hostname** and obtain the fingerprint from an administrator or trusted internal documentation. Fingerprints, key policies, and connectivity may change over time, so this lesson does not hardcode a single fingerprint as permanently valid.

## 1. How Does SSH Protect a Git Connection?

When an SSH client connects to a Git server, the protocol performs key exchange, verifies the server's identity, and only then proceeds to authenticate the user and establish a secure session. If server verification is untrusted, a spoofed server could sit in the middle and cause users to send data or Git operations to the wrong destination.

| Concept | Owned By | Purpose | Typical Location or Representation |
| --- | --- | --- | --- |
| **SSH host public key** | Bitbucket's SSH server. | Helps the client verify the server's identity upon connecting. | Server key published through a trusted source; recorded in `known_hosts`. |
| **SSH host private key** | The SSH server. | Proves the server possesses the corresponding public key. | Protected server-side; must **never** be requested from the server. |
| **Host key fingerprint** | A digest of the host public key. | Allows humans to compare the key shown by the client against the key published by a trusted party. | Format `SHA256:...`, tied to a key algorithm such as ED25519/RSA/ECDSA. |
| **SSH user private key** | User's machine or runner identity. | Authenticates the user/job with the Git server. | e.g., `~/.ssh/id_ed25519`; must be kept secret. |
| **SSH user public key** | Paired with the user's private key. | Registered on the account, access key, or equivalent mechanism to allow access. | e.g., `~/.ssh/id_ed25519.pub`. |
| **`known_hosts`** | The SSH client machine. | Stores trusted host keys for the corresponding hostname and port. | `~/.ssh/known_hosts` or equivalent path on Windows. |

**Do not confuse the host key with the SSH key used to log in.** Running `ssh-keygen -lf ~/.ssh/id_ed25519.pub` displays the fingerprint of the **user's personal key**; that fingerprint does not prove the connection is reaching the real Bitbucket. To verify the server, you must compare the SSH server's **host public key/fingerprint**.

### 1.1. Risks of Skipping Host Key Verification

Suppose you are working over untrusted Wi-Fi. An attacker redirects the name `bitbucket.org` to a spoofed SSH server. If the client has not saved the host key yet, it may display a prompt along these lines:

```text
The authenticity of host 'bitbucket.org (...)' can't be established.
ED25519 key fingerprint is SHA256:<fingerprint-presented-by-server>.
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

This is a **server identity verification prompt**, not a harmless formality. Typing `yes` without checking an independent source follows the *trust on first use* (TOFU) model: the user trusts whichever key appears first. TOFU may fit controlled environments, but it **does not inherently protect** against spoofing on the very first connection.

When server identity has not been verified, do not enter `yes`, do not type passwords/secrets at unfamiliar prompts, and do not run sensitive Git operations. Look up and compare the fingerprint first.

## 2. Obtaining the Fingerprint from a Trusted Source

### 2.1. Sources for Verification

For Bitbucket Cloud, look up **Atlassian's** official support documentation on *Bitbucket Cloud SSH host keys / SSH host key fingerprints*. When accessing the documentation, make sure you are opening the official domain over valid HTTPS and reading up-to-date details for the exact server/endpoint. If your organization uses SSH configurations managed by infrastructure teams, you can verify against host key records distributed through an authenticated administrative channel.

For Bitbucket Data Center, the SSH server may use a custom hostname and port such as `git.example.internal:7999`; the fingerprint must be obtained from **the administrator of that exact server** over a trusted channel separate from the SSH session under test.

A thorough verification checks all of the following:

1. **Hostname and port:** e.g., `bitbucket.org:22`; connecting to another port or hostname may present a different host key.
2. **Key type:** e.g., ED25519; do not compare a published ED25519 fingerprint against an RSA key being displayed.
3. **Entire fingerprint:** compare every character of the `SHA256:...` value, not just the first or last few characters.
4. **Source and currency:** confirm the published record is still valid, especially after host key rotation notices or infrastructure changes.

**No fixed fingerprint is hardcoded in this lesson:** the exact value must be retrieved from an official source **at the time you configure it**, avoiding stale numbers.

### 2.2. `ssh-keyscan` Only Collects Keys; It Does Not Verify Them

The following command can retrieve the host public key returned by the server at the current network address:

```bash
ssh-keyscan -t ed25519 bitbucket.org
```

However, **`ssh-keyscan` does not authenticate the destination's identity**. During a DNS or man-in-the-middle attack, it could also collect a spoofed server's key. Therefore:

- Treat `ssh-keyscan` output as a **candidate key** to compare against an independently obtained fingerprint.
- Do not automatically append `ssh-keyscan` output to `known_hosts` and treat it as trustworthy without another verification mechanism.
- Avoid scripts that fetch a host key over the network and accept it immediately without checking its provenance.

For CI/CD systems, you can distribute an administrator-verified, version-controlled `known_hosts` file; when a host key changes, update it through the proper process rather than disabling verification.

## 3. Verifying the Host Key for the First Time on a Personal Machine

### 3.1. Preparing the SSH Client

Verify the machine has an OpenSSH client installed:

```bash
ssh -V
```

On macOS/Linux, `known_hosts` is typically at `~/.ssh/known_hosts`. On Windows with OpenSSH, it is usually at `%USERPROFILE%\.ssh\known_hosts` (in PowerShell you can use `$HOME\.ssh\known_hosts`). A machine may have custom configs, Git Bash, WSL, or another SSH client; verify **which client Git is actually invoking** so you do not inspect a file belonging to a different environment.

Once you have the official fingerprint information, open a terminal and run:

```bash
ssh -T git@bitbucket.org
```

If this is the first connection from the active SSH client and `known_hosts` has no matching entry yet, the client may display the key type and fingerprint and ask whether to trust the server. **Read the displayed fingerprint and compare it against your verified source** before confirming. If it matches completely across hostname, port, and algorithm, you may type `yes` to save the host key. If it differs or you lack a reference source, stop and re-verify.

Once the host key is saved, subsequent connections compare the server's key against the trusted record. SSH will warn whenever the server returns a mismatched key; this mechanism helps detect unexpected changes.

### 3.2. Reading Entries in `known_hosts`

To inspect which keys SSH has saved for Bitbucket:

```bash
ssh-keygen -F bitbucket.org
```

This command finds entries by hostname, even if hostnames in `known_hosts` are *hashed*. When using a non-default port, query using the exact host-and-port format, for example:

```bash
ssh-keygen -F '[git.example.internal]:7999'
```

With many SSH clients, the `-f` option lets you specify another `known_hosts` file:

```bash
ssh-keygen -F bitbucket.org -f ~/.ssh/known_hosts
```

On Windows PowerShell, specify the corresponding path if needed:

```powershell
ssh-keygen -F bitbucket.org -f "$HOME\.ssh\known_hosts"
```

Lines in `known_hosts` may take the form:

```text
bitbucket.org ssh-ed25519 AAAA...<host-public-key-data>
```

The `AAAA...` part is only a formatting example, **not a real host key**. If you have a host public key line whose fingerprint you need to inspect, you can save **only that key line** to a temporary text file and run `ssh-keygen -lf <path-to-key-file>`; delete the temporary file afterward per machine policy. When a host uses multiple key algorithms, inspect the line matching the algorithm used by the server. Never substitute the fingerprint of a user's private key for this step.

> **Note:** `known_hosts` proves the machine has stored a key, but the record is only trustworthy if the initial key addition was verified. An existing entry in the file does not prove it is the right key if the file's provenance is unknown.

### 3.3. Enforcing Trusted Host Keys Only

After saving and verifying the host key, you can test the connection in a mode that rejects unknown or mismatched hosts:

```bash
ssh -o StrictHostKeyChecking=yes -T git@bitbucket.org
```

`StrictHostKeyChecking=yes` requires the host key to match a trusted record; if no record exists or the record mismatches, SSH refuses the connection. This is a useful option in pipelines or automated checks when the host key record has been provisioned **from a trusted source**.

## 4. Verifying Both Server Identity and Git Permissions

A successful SSH check is a **multi-layer** process. Reading messages and causes at the right layer prevents fixing the wrong thing:

```mermaid
flowchart TD
    A["Connect to hostname:port"] --> B{"Network reachable?"}
    B -->|"No"| X["Check DNS, firewall, proxy, and port"]
    B -->|"Yes"| C{"Host key matches trusted source?"}
    C -->|"Unknown/mismatch"| Y["Stop connection, verify via independent channel"]
    C -->|"Match"| D{"User SSH auth succeeds?"}
    D -->|"No"| Z["Check user key, SSH agent, account"]
    D -->|"Yes"| E{"Repository allows operation?"}
    E -->|"No"| K["Check repo URL, membership, and permissions"]
    E -->|"Yes"| F["Can perform appropriate Git operation"]
```

### 4.1. SSH Connection Test

```bash
ssh -T git@bitbucket.org
```

With Bitbucket Cloud, a successful connection typically reports authentication via SSH key and notes that Git access is available; **no interactive shell is provided**. Therefore, a message about shell access being disabled is not necessarily a connection error. Read the authentication message and logs rather than relying solely on the exit code of `ssh -T`.

To view details of the authentication chain and host key:

```bash
ssh -vT git@bitbucket.org
```

Verbose mode `-v` prints the host key algorithm, fingerprint, list of identities tried, or reasons authentication failed. `-vv` or `-vvv` provide additional logs if truly needed. Before sharing logs with a support team, review and redact internal hostnames, sensitive paths, account identifiers, and private data.

### 4.2. Testing Against a Specific Repository

Once the host key is verified and SSH authentication succeeds, test a **read-only** Git operation against a repository you have permission to access:

```bash
git ls-remote git@bitbucket.org:<workspace>/<repository>.git HEAD
```

Replace `<workspace>` and `<repository>` with the actual Bitbucket identifiers. `ls-remote` queries references from the server without cloning or modifying the repository. If the SSH server is valid and authentication succeeds, yet it reports that the repository does not exist or you lack access, check **the path and permissions** rather than concluding the host key is wrong.

To enforce strict host key checking in Git as well, you can configure the SSH client per corporate policy or set `GIT_SSH_COMMAND` for a **single test command** in Bash:

```bash
GIT_SSH_COMMAND='ssh -o StrictHostKeyChecking=yes' \
  git ls-remote git@bitbucket.org:<workspace>/<repository>.git HEAD
```

In PowerShell, setting environment variables uses different syntax than Bash:

```powershell
$env:GIT_SSH_COMMAND = "ssh -o StrictHostKeyChecking=yes"
git ls-remote git@bitbucket.org:<workspace>/<repository>.git HEAD
Remove-Item Env:GIT_SSH_COMMAND
```

This command **does not** create new trust: if no valid host key exists in the trusted file, it stops. That is the desired behavior in controlled automation.

## 5. Handling Common Error Messages

| Message or Symptom | Possible Meaning | Safe Resolution |
| --- | --- | --- |
| `The authenticity of host ... can't be established` | No trusted host key record exists yet for this host/port. | Compare the fingerprint against an independent source; confirm only if it matches. |
| `REMOTE HOST IDENTIFICATION HAS CHANGED!` | Received host key differs from the old record; could be a legitimate change or spoofing risk. | **Stop connecting**; check hostname/port, key rotation notices, admins, and new fingerprint; do not delete the entry right away. |
| `Host key verification failed` | SSH cannot verify the server's key under current policy. | Check `known_hosts`, client path, algorithm, and compare against official keys. |
| `Permission denied (publickey)` | User SSH authentication failed **after** the server handshake. | Check user key, agent, registered public key, account, and SSH config. |
| `Connection timed out`, `Connection refused` | DNS/network/firewall error or service/port unavailable. | Verify reachability of the right hostname/port with the network team; do not disable host verification. |
| SSH authenticates but `git ls-remote` fails | Possible wrong URL or missing repository permissions; or repository moved. | Verify workspace, slug, and repository permissions. |
| Fails only on runner/CI | Runner uses a different `known_hosts`, SSH client, or identity than a personal machine. | Inspect auth configuration **inside the runner environment** and the provisioned key source. |

### 5.1. If the Host Key Changes Unexpectedly

A host key change warning is a critical security signal. **Do not** handle it by deleting `known_hosts` and immediately accepting the new key. Follow this sequence:

1. Stop the Git operation and record the hostname, port, key type, old/new fingerprints, and timestamp of the warning; avoid exposing sensitive details publicly.
2. Check the actual host being connected to; SSH config, proxies, aliases, or internal Git services may route to a different machine than expected.
3. Check official notices from Bitbucket/administrators regarding **host key rotation** through a trusted channel; confirm the new fingerprint matches the right server and algorithm.
4. If no trusted confirmation exists, report to the administration/security team and **leave the connection rejected**.
5. Only after the change is verified, update the specific entry in `known_hosts`, re-verify the fingerprint, and test SSH/Git.

OpenSSH provides a command to remove **the old record for a specific hostname** once verification is complete:

```bash
ssh-keygen -R bitbucket.org
```

If the host uses a non-standard port, specify both host and port:

```bash
ssh-keygen -R '[git.example.internal]:7999'
```

`ssh-keygen -R` removes matching lines, including hashed hostname entries, and sometimes creates a backup file. Confirm the exact file and scope before running it. This command **does not verify** the new host key; never use it to blindly bypass warnings. In centrally managed environments, follow your organization's `known_hosts` update process.

### 5.2. If User Authentication Fails

`Permission denied (publickey)` usually points to the user login key:

- Check that Git invokes the right SSH client and uses the `git` account, hostname, and port.
- Inspect `~/.ssh/config` and the keys offered by the SSH agent, e.g., `ssh-add -l`.
- Verify the **public key** matching the active private key is registered to the right account or supported access key mechanism and has not been revoked.
- Verify the account has read/write access on the repository and, when pushing, is not blocked by branch restrictions.
- Never send private keys or SSH agent dumps to others for troubleshooting.

Generating a new user key pair or registering a public key can resolve account authentication, but **does not resolve** a host key change warning. Troubleshoot each layer according to its actual cause.

## 6. Using SSH over an Alternative Port and on Corporate Networks

Some corporate networks block outbound connections to default SSH port `22`. Bitbucket Cloud provides an SSH endpoint over port `443` at hostname `altssh.bitbucket.org` in supported configurations. You can test connecting directly:

```bash
ssh -T -p 443 git@altssh.bitbucket.org
```

This is a **different hostname/port** from `bitbucket.org:22`. Therefore, verify the published host key/fingerprint **for this specific endpoint** and inspect `known_hosts` using the host-plus-port format:

```bash
ssh-keygen -F '[altssh.bitbucket.org]:443'
```

Do not assume `altssh.bitbucket.org:443` shares the same fingerprint as `bitbucket.org:22`; check the official documentation. If your organization uses a proxy or internal SSH gateway, coordinate with the network team to determine the right endpoint and verification channel.

When using aliases in `~/.ssh/config`, remember that `HostName`, `Port`, `HostKeyAlias` (if set), or `UserKnownHostsFile` can alter **the identifier used for lookup**. Inspect the effective SSH config:

```bash
ssh -G bitbucket.org
```

Read lines such as `hostname`, `port`, `user`, `identityfile`, and `userknownhostsfile` to see where SSH will actually connect and look for keys. Confirm with team conventions before modifying config.

## 7. Integrating Host Key Verification into Team Workflows and Pipelines

A personal machine can perform manual verification the first time, but runners/CI usually operate non-interactively. If a runner hits an interactive prompt asking whether to trust a server, the pipeline may hang or fail. **The solution is to provision trusted keys beforehand**, not to disable checking.

Example of a standard setup flow:

1. Administrators identify the Git hostname/port that the runner needs to reach.
2. Retrieve the host public key/fingerprint from a trusted source and independently verify it against the target server.
3. Distribute the verified `known_hosts` record through the runner's secure configuration mechanism or an organization-approved secret/config management system.
4. Set appropriate file permissions and use `StrictHostKeyChecking=yes` when running Git/SSH.
5. Run a read test such as `git ls-remote` against an authorized repository.
6. When the server rotates keys, follow a documented rotation process, update the record, and re-test before rollout.

Do not confuse three types of data in a pipeline:

| Data | Is It a Secret? | What Needs Protection? |
| --- | --- | --- |
| **Host public key/`known_hosts`** | The public key itself is not a secret. | **Integrity and trusted provenance**: disallow arbitrary key replacement. |
| **User public key** | Not a secret. | Registered in the right account/access scope. |
| **User private key, tokens, credential variables** | **Yes, a secret.** | Grant only to jobs that need it, restrict read access, and never print to logs. |

Strictly avoid shortcuts such as:

```text
StrictHostKeyChecking=no
UserKnownHostsFile=/dev/null
Blindly accepting any host key fetched from ssh-keyscan
```

Those settings weaken or eliminate the ability to detect a spoofed server. `StrictHostKeyChecking=accept-new` automatically accepts previously unseen hosts, yet still relies on TOFU; it **does not replace** independent fingerprint verification when high assurance is required by the organization.

Beyond Git on personal machines, apply the same checks to SSH connections made by Pipelines, runners, deployment scripts, or integration tools. A runner working fine on a test project may still fail to connect securely in production if it uses a different trust file.

## 8. Hands-On Scenario: Detecting a Spoofed Host Key

The `Payments` team in workspace `acme-engineering` is preparing to clone repository `payments-api`. A new member is working from a public network.

**Step 1 — Identify the target.** The member copies the SSH clone URL from the official Bitbucket repository page and confirms the host is `bitbucket.org` on the default SSH port.

**Step 2 — Obtain a trusted reference.** They open Atlassian's official documentation over a valid HTTPS connection, locate the published host key/fingerprint list for Bitbucket Cloud, and note the algorithm to compare.

**Step 3 — Test the connection.** The member runs `ssh -T git@bitbucket.org`. The client displays an ED25519 fingerprint for the first time, but it **differs** from the verified documentation.

**Step 4 — Stop at the right moment.** The member does not type `yes`, does not write `ssh-keyscan` output into `known_hosts`, and does not rerun with `StrictHostKeyChecking=no`. They record the warning message, check proxy settings, and report to the security/administration team.

**Step 5 — Resolve the root cause.** The network team confirms traffic was being redirected through an unauthorized test setup. After remediation, the member retries over a verified network path and compares the new fingerprint against the independent source.

**Step 6 — End-to-end verification.** Once the host key matches, the new member accepts it, authenticates the user key, and tests `git ls-remote git@bitbucket.org:acme-engineering/payments-api.git HEAD`. If a repository access error occurs, the team checks permissions separately rather than skipping server verification.

This scenario shows that an unusual host key warning **cannot** simply be dismissed as a minor Git glitch. Stopping to verify protects the entire team's source code and release pipeline.

## 9. Checklist Before Connecting Git over SSH

**On a developer machine**

- [ ] Identify the exact Git URL, hostname, port, and workspace/repository.
- [ ] Obtain the host key fingerprint from official docs or administrators over an independent channel.
- [ ] Compare **both the key type and the full fingerprint** before trusting the server.
- [ ] Check existing `known_hosts` entries with `ssh-keygen -F` if a key is already saved.
- [ ] Run `ssh -T` and read the message; use `-vT` only when diagnosing issues.
- [ ] Run `git ls-remote` on an authorized repository before any write operations.
- [ ] If the key changes, stop and verify; never automatically disable protection.

**On runners/CI**

- [ ] Verified `known_hosts` records are provisioned from a managed source.
- [ ] Host key checking is enabled, with no unconditional verification bypass.
- [ ] User private keys, tokens, and credentials follow least privilege and are stored in secret stores.
- [ ] Hostname/port/alias settings match the actual Git endpoint.
- [ ] A process exists to monitor and update host keys upon server key rotation.
- [ ] Connection and Git permission tests run after infrastructure or runner changes.

## 10. Key Takeaways

The **SSH host key** lets the client verify the **Git server's** identity; the **SSH user key** authenticates the **user or job**. Before trusting a host key for the first time, compare its fingerprint against an independent trusted source for the exact hostname, port, and algorithm. `known_hosts` stores trusted records, whereas `ssh-keyscan` only gathers data and does not authenticate the server. When facing a host key change warning, stop connecting and verify the cause before modifying any record. Apply these same rules across personal machines, Bitbucket Pipelines, and runners to keep Git collaboration secure from cloning code through integration and release.
