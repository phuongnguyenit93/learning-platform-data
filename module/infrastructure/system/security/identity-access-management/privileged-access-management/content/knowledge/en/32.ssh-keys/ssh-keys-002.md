# Private key protection — Protecting SSH private keys

## Context and objectives

In the **SSH and keys** chapter of the Privileged Access Management (PAM) module, a private key is an asset capable of opening access to administrative accounts, service accounts, and sensitive servers. A key reused across multiple hosts also creates trust relationships extending far beyond the laptop storing it.

Protecting a private key therefore covers where the key is stored, how authentication signing is permitted, the scope of privileges the key unlocks, and the ability to revoke it across all targets. File permission settings are one part of that design.

After this lesson, learners can:

- Distinguish key secrets, passphrases, and server-side granted privileges.
- Select protections for individual keys, workload keys, and keys used within PAM systems.
- Use key files together with an SSH agent under appropriate scope and lifetime limits.
- Establish workflows for inventory, rotation, recovery, and suspected key compromise handling.
- Retain operational evidence without placing private keys or passphrases into audit records.

The commands in this lesson are practical examples for a lab environment. Hostnames in the `example.net` domain are illustrative; replace them with authorized resources. Bash and PowerShell commands are separated; do not mix them between environments.

## 1. Understanding the asset to protect

### 1.1. Private key, public key, and access privileges

An SSH key pair consists of two cryptographically related parts:

| Component | Role | Management approach |
|---|---|---|
| User private key | Generates signatures to prove authorization to use the key | Keep secret; restrict where it is stored and where signing can be requested |
| Corresponding public key | Allows verifiers to validate signatures | Distribute in a controlled manner to authorization systems |
| Fingerprint | Key identifier for comparison, inventory, and tracing | Can be stored in a registry; still treat infrastructure metadata as internal information |
| Passphrase | Protects the encrypted private key stored on a device | Keep separate from the key file and operational documentation |
| Authorization rules | Map keys or certificates to accounts and access scope | Managed by target hosts, identity systems, and PAM |

A public key is not a secret equivalent to a private key, yet **permission to modify the list of trusted public keys** is sensitive. Anyone who can add their own public key to an administrative account can create an additional login path for themselves.

Three questions must also be separated:

1. Who can use the private key to sign?
2. Which servers accept that signature for which accounts?
3. After logging in, what can the account do?

For example, `linh-admin`'s key may log in successfully while the account is only permitted to read logs. If the account is granted broad `sudo`, the same key becomes a path to full host administrative privileges. Key protection must go hand in hand with least privilege and privilege escalation controls.

### 1.2. Authentication keys are not the entirety of SSH session security

SSH should not be described as sending the private key to the server to decrypt data. In public key authentication, the party using the key proves possession via a signature. Server authentication, session key negotiation, and transport channel protection are other parts of the protocol.

Having a well-protected private key does not solve connecting to the wrong server, granting overly broad permissions, or using a compromised endpoint. In PAM, the entire chain from the administrative device to the target account must be examined.

Further distinguish key types:

- **User key:** authenticates people or workloads logging in.
- **Host key:** identifies an SSH server.
- **CA key:** signs SSH certificates so servers trust those certificates.

This lesson focuses on private keys used for access. Do not use a private host key as a personal key; do not use a private CA key as a daily login key.

### 1.3. A passphrase protects the stored copy, not automatic revocation

A passphrase helps protect a private key when the file is copied. Once the key is unlocked or signing capability is granted to a process, other controls are needed to govern its use.

Changing a passphrase does not replace the key pair and does not make old copies disappear. A previously exfiltrated copy remains subject to the protection applied to that copy. When key compromise is suspected, both the key and all places trusting it must be addressed.

Do not assume “a private key with a passphrase” constitutes MFA enforced by the server or PAM. A typical server does not know whether the user just entered a passphrase, is using an already-unlocked agent, or is using another key storage mechanism. If the organization requires additional authentication at approval or access time, that requirement must be designed and verified separately.

## 2. Threat model: how can a key be obtained or misused?

Consider a scenario where an administrator stores a production key on a laptop. The key stays loaded in an agent all day and was previously copied to a jump host for troubleshooting convenience.

| Scenario | Primary risk | Appropriate control | Limitation to remember |
|---|---|---|---|
| Laptop lost while powered off | Stored key file copied | Disk encryption, strong passphrase, device management | Does not fully protect when the machine is unlocked and controlled |
| Another user can read the directory | Key file exposed or config altered | File permissions, ACLs, separate individual accounts | OS administrative privilege remains a critical boundary |
| Malware running under the same account | Reads data, waits for unlock, or calls agent | Endpoint protection, reduce untrusted software, limit key active duration | File permissions alone do not separate two processes of the same user |
| Agent forwarded to an untrusted host | Actor controlling the remote host can abuse signing | Restrict forwarding, use proper access paths | Does not require stealing the key file to cause harm |
| Key stored in a repository or artifact | Copies spread across many places | Prevent secrets in source code, scan pipelines, revoke on exposure | Deleting the current copy does not remove history or forks |
| CI runner shared across projects | Other jobs use loaded credentials | Isolate runners, scope by workload and environment | Masking secrets in logs does not stop a permitted job from reading them |
| Multiple people share one key | Hard to attribute accountability and revoke per person | Dedicated keys, individual identities, PAM audit | Public key comments do not prove who used the key |

What needs monitoring is **key usability**. A design that only checks “the file hasn't been downloaded” misses an attacker using an open agent or directly controlling an administrator's session.

## 3. Inventory before choosing protective controls

You cannot reliably revoke a key without knowing where it is trusted. Each privileged key needs an accountable owner, a specific purpose, and an access map.

A management record can have an illustrative structure like the following. This is metadata, not a place to store secrets:

```yaml
key_id: ssh-human-prod-017
owner: linh-admin
identity_type: human
environment: production
purpose: maintenance-through-pam
public_key_fingerprint: "<verified SHA256 fingerprint>"
custody: managed-workstation
approved_targets:
  - account: linh-admin
    host_group: payments-linux
approval_reference: CHG-LAB-017
review_due: "<date per internal policy>"
revocation_owner: identity-operations
```

Fields must be maintained whenever access scope changes. For instance, an owner changing teams does not mean the public key automatically disappears from hosts previously granted access.

Do not place private keys, passphrases, recovery codes, or session contents in notes fields. The registry should point to a vault object identifier if needed, rather than copying secrets into the registry.

Separate keys by person, purpose, and environment when doing so narrows the blast radius. A development key reused for production links two risk zones that should be controlled differently.

## 4. Protecting private keys stored on devices

### 4.1. File permissions on Linux and Unix-like systems

For a single user's software key, a private directory and tight file permissions are the standard baseline. The example below assumes a lab key exists and paths belong to the acting user:

```bash
ls -ld "$HOME/.ssh"
ls -l "$HOME/.ssh/id_ed25519_pam_lab"

chmod 700 "$HOME/.ssh"
chmod 600 "$HOME/.ssh/id_ed25519_pam_lab"

ls -ld "$HOME/.ssh"
ls -l "$HOME/.ssh/id_ed25519_pam_lab"
```

Mode `700` on the directory restricts access to the owner; `600` on the private key restricts read and write access to the owner. Check the actual owner, extended ACLs if present, and where the path points. Do not recursively modify the entire home directory to fix a single key permission error.

If a key resides on a shared filesystem or synced folder, you must also understand storage service permissions, snapshots, and administrative privileges. A single file's `ls` output does not describe all existing copies.

Never use `chmod 777` to “fix SSH refusing to read the key”. When denied, verify the executing user, owner, parent directory permissions, and file type, then fix the exact object.

### 4.2. ACLs on Windows

On Windows, access control relies on ACLs; do not translate Unix permission-bit reasoning directly. Read-only inspection example:

```powershell
$pamLabKeyPath = Join-Path $env:USERPROFILE '.ssh\id_ed25519_pam_lab'

Get-Item -LiteralPath $pamLabKeyPath |
    Select-Object FullName, Length, Attributes

Get-Acl -LiteralPath $pamLabKeyPath |
    Format-List Owner, AccessToString
```

Check the owner, explicitly granted permissions, and inherited permissions. Permissions must fit the identity using the key and device management policy; broad user groups should not be able to read the private key. Distinguish user key ACLs from host key ACLs managed by the SSH service. Key management on Windows is described in [Microsoft's OpenSSH documentation](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement).

Do not apply a blanket ACL change across the whole folder simply because one client reports an error. If a key is used by a service account, evaluate the exact identity running the service rather than granting read access to all users.

### 4.3. Disk encryption and endpoint management

Disk encryption reduces the risk of reading data from a lost device, but does not replace passphrases or process controls while the operating system is running.

Privileged administrative devices should have update controls, screen locking, allowed software controls, and lost-device handling procedures. Also determine whether the SSH directory is automatically backed up or synced to a personal account.

A well-passphrased key sitting in a public backup is still an incident requiring remediation. Passphrase guessing cost is only one barrier, not a reason to retain a credential that has been exposed.

## 5. Generating and protecting software keys

### 5.1. Generate dedicated keys for a defined purpose

The following Bash example uses a dedicated lab key name. Before running, check both the private key name and the corresponding `.pub` file; if the name already exists, choose a new name and never allow overwriting:

```bash
umask 077
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

ls -l "$HOME/.ssh/id_ed25519_pam_lab" \
      "$HOME/.ssh/id_ed25519_pam_lab.pub"

# Proceed only if neither path exists yet.
ssh-keygen -t ed25519 -a 64 \
  -C "pam-lab-individual-access" \
  -f "$HOME/.ssh/id_ed25519_pam_lab"

chmod 600 "$HOME/.ssh/id_ed25519_pam_lab"

ssh-keygen -lf "$HOME/.ssh/id_ed25519_pam_lab.pub"
```

`ls` may report file not found when the name is unused; that is an observation step, not an automatic overwrite prevention mechanism. You must still verify before creating.

Enter the passphrase interactively when prompted. `-a` adjusts the number of KDF rounds; `64` is a lab example whose latency should be measured on the device, not a mandatory standard. Algorithms and formats must comply with the environment's cryptographic policy. See the official descriptions of `-a`, `-f`, and `-p` in [ssh-keygen(1)](https://man.openbsd.org/ssh-keygen).

Do not put real passphrases in command lines, scripts, tickets, or shared configuration variables. Choose a sufficiently unpredictable secret with an appropriate management plan; avoid reusing corporate login passwords for keys.

The public key is distributed via an authorization workflow. An administrator's private key does not need to be copied to target hosts for SSH public key authentication to work.

### 5.2. Changing the passphrase vs. rotation

For a lab key you own, you can change the passphrase interactively:

```bash
ssh-keygen -p -f "$HOME/.ssh/id_ed25519_pam_lab"
ssh-keygen -lf "$HOME/.ssh/id_ed25519_pam_lab.pub"
```

Keep a record of the fingerprint before and after to illustrate the difference between **changing stored file protection** and **replacing a key pair**. Properly changing a passphrase does not turn the public key into a new key.

If the key is currently loaded in an agent, do not assume modifying the file on disk automatically updates or invalidates the loaded identity. Manage agent state and organizationally permitted copies separately.

When a passphrase is forgotten, operational workflows should use an approved recovery method or issue a new key. Do not pre-create an unprotected copy of the private key just as a backup for forgetting the secret.

## 6. Protection during use: SSH agent and access paths

### 6.1. An agent is an active signing capability

`ssh-agent` provides authentication using loaded keys. For software keys, using an agent reduces how often the file must be unlocked with a passphrase, but introduces access to the agent itself.

On Unix systems, processes running as the same user or with administrative privileges can pose a risk to the agent socket. Forwarding also extends signing request capability to another host. See the agent model and socket notes in [ssh-agent(1)](https://man.openbsd.org/ssh-agent).

Accordingly, manage three separate states:

| State | Control question |
|---|---|
| Private key file on disk | Who can read it? Is it encrypted with a passphrase? Are there copies? |
| Identity loaded in the agent | Who can call the agent? How long is it retained? |
| Authenticated SSH session | Who controls the session? What privileges remain active? When does it end? |

Removing an identity from the agent does not delete the key file; key lifetime expiring in the agent does not automatically terminate open SSH sessions.

### 6.2. Load the right key with a bounded lifetime

The example below is for a dedicated lab shell. Only start a new agent if the lab does not already have a suitable agent; avoid accidentally overriding the agent environment used by your desktop session.

```bash
# Use this line only when a dedicated agent is needed for the lab shell.
eval "$(ssh-agent -s)"

# Load the specific key for at most 900 seconds.
ssh-add -t 900 "$HOME/.ssh/id_ed25519_pam_lab"

# Inspect fingerprints of identities currently in the agent.
ssh-add -l

# When done with the lab, remove this specific identity.
ssh-add -d "$HOME/.ssh/id_ed25519_pam_lab.pub"

ssh-add -l
```

`ssh-add -t` sets identity retention time; `-l` lists fingerprints; `-d` removes the specified identity. `-c` can require confirmation on use if the environment supports the required confirmation prompt mechanism. Verify the confirmation UI before adopting it in workflows. Refer to [ssh-add(1)](https://man.openbsd.org/ssh-add.1).

The `900`-second duration only bounds the identity inside that agent. The key can still be reloaded if the user still has the key and passphrase. This is neither a server-side JIT mechanism nor an absolute credential expiration.

### 6.3. Reduce the need for agent forwarding

A lab access design through a jump host can use the following configuration. Two distinct key files must be created and registered separately; the example does not implicitly create them:

```sshconfig
Host pam-jump-lab
    HostName jump.lab.example.net
    User linh-admin
    IdentityFile ~/.ssh/id_ed25519_pam_jump_lab
    IdentitiesOnly yes
    ForwardAgent no
    AddKeysToAgent no
    StrictHostKeyChecking yes

Host pam-target-lab
    HostName target.lab.example.net
    User linh-admin
    IdentityFile ~/.ssh/id_ed25519_pam_lab
    IdentitiesOnly yes
    ProxyJump pam-jump-lab
    ForwardAgent no
    AddKeysToAgent no
    StrictHostKeyChecking yes
```

`ProxyJump` creates a tunnel through the jump host; the key used to authenticate to the target host can remain on the client. `IdentitiesOnly` restricts offered identities to the configuration. It does not replace agent protection or server-side permissions. These directives are described in [ssh_config(5)](https://man.openbsd.org/ssh_config.5).

With `StrictHostKeyChecking yes`, server trust information must be prepared through an appropriate verification workflow. Do not resolve host key errors by disabling verification across all hosts.

You can inspect the effective configuration before connecting:

```bash
ssh -G pam-target-lab
```

Read both the target and jump host configurations. Another `Host` entry, included files, or multiple `IdentityFile` directives can affect the result. Printing the configuration helps understand what the client will do; it does not prove the server enforces PAM policy.

ProxyJump also does not inherently provide session recording or access approval. If session content auditing is needed, you must choose a broker architecture or a recording mechanism designed for that requirement.

## 7. Choosing where to hold keys: device, hardware, or PAM?

No single storage model fits every identity. Choose based on who uses the key, privilege level, and revocation capability.

| Model | Strengths | Operational prerequisites |
|---|---|---|
| Encrypted file on admin device | Simple, easy client integration | Managed endpoint, passphrase, few copies, clear lifecycle |
| Hardware-backed key | Reduces ability to extract key material to a plain file | Client compatibility, device enrollment, lost-device handling and replacement |
| Vault dispensing keys to processes | Centralized read permissions and issuance audit | Restrict export, control receiving endpoints, revoke at targets |
| PAM broker establishing connections | Can keep credentials off user devices | Access route control, user mapping, availability, and logs |
| Key combined with short-lived SSH certificates | Limits validity window and authorized identity | CA protection, certificate issuance controls, and how servers validate |

### 7.1. Hardware keys mitigate a specific group of risks

One example is FIDO-based SSH keys. `ecdsa-sk` and `ed25519-sk` types rely on hardware and OpenSSH suite support. The file on disk may hold a key handle, so copying the file is not equivalent to copying the entire hardware key. This mechanism is explained in [OpenSSH FIDO support release notes](https://www.openssh.org/txt/release-8.2).

What must be verified in real deployments includes user presence requirements, PIN or user verification, device policies, and behavior when a device is lost. Do not assume every device supports every algorithm or every mode.

Hardware does not automatically fix overly broad permissions. If a user approves a bogus signing request while the endpoint is controlled, the impact still depends on the target server and account privileges. Evaluate both the confirmation prompt UI and the operational context.

Do not design recovery assuming an unexportable private key can be exported. Backup devices can be enrolled through a separate process, or replacement credentials issued after identity verification.

### 7.2. A vault does not prevent copying after export

If a vault returns a private key to a laptop as a file, the laptop becomes a secret storage point. Auditing “who retrieved the key” is useful, but does not show where subsequent copies end up.

In a PAM design, clearly specify:

- Does the user receive the raw private key or only a connection session?
- Which processes are permitted to request key usage or export?
- Which accounts and host groups is the credential used for?
- When approval expires, what is actually disabled?
- If the broker or vault is unavailable, is the recovery path equivalently controlled?

If a raw key has been exported and remains trusted by the server, vault checkout expiration is not enough to invalidate that key on the server. Likewise, PAM session expiration does not prove direct SSH paths outside PAM have been blocked.

### 7.3. Short-lived certificates still require private key protection

An SSH certificate binds a public key to CA-verified information. A certificate having an expiration does not mean the accompanying private key disappears when it expires.

The design must eliminate unintended parallel authorization paths. For example, the same public key both issued a short-lived certificate and installed as a long-lived raw key creates two different authentication paths. The raw key path can operationally bypass the time-bounding goal.

CA keys must be managed with rigor proportional to their signing capability. Do not distribute private CA keys to administrators so they can self-sign certificates whenever they need access.

## 8. Keys for service accounts and pipelines

A workload's key must belong to that workload, have an operational owner, and be scoped to the job. Never copy an engineer's personal key into a service or pipeline.

A common problem is that automated tasks have no human to type a passphrase. Three design directions should be evaluated:

1. Use an authenticated workload identity to obtain short-lived credentials or request connections via a broker.
2. Keep the key in a managed signing mechanism if the application and platform support it.
3. If a static key file must be used, tightly restrict where the key is received, target privileges, and rotation capability.

Storing the passphrase right next to the key in the same configuration readable by the same job generally fails to create an independent security boundary. It may satisfy software format requirements, but its limitations must be accurately explained.

An issuance flow for a pipeline can be described as follows:

```text
Authenticate workload and enforce project/environment constraints
    -> Evaluate policy for issuing secret or certificate
    -> Provision to an isolated runner for the required duration
    -> Execute only authorized tasks on the target
    -> End job and dispose of temporary credential
    -> Reconcile issuance logs with usage logs
```

This is a target design, not a built-in feature of every secret store. In particular, check whether jobs from untrusted branches, pull requests, or projects can access production credentials.

For single-task keys, server-side constraints can be added. Illustrative example in `authorized_keys`:

```text
restrict,from="192.0.2.0/24",command="/usr/local/libexec/approved-backup" ssh-ed25519 <PUBLIC_KEY_BASE64> backup-lab
```

`<PUBLIC_KEY_BASE64>` is a placeholder and must be replaced with a valid public key. The `192.0.2.0/24` network is an illustrative address.

`restrict` limits forwarding and several session features; it does not inherently prohibit all commands. `command=` forces running the selected program, while `from=` restricts sources per configured conditions. Option details are in [sshd(8) authorized_keys format](https://man.openbsd.org/sshd).

The `approved-backup` program must still have controlled ownership, write permissions, and input handling. A wrapper allowing arbitrary execution via arguments defeats the task restriction goal. These restrictions supplement private key protection; they do not replace it.

## 9. Backups, recovery, and backup keys

Having a backup means having another secret storage location. Before backing up a private key, answer whether that key needs to be restored verbatim or can be reissued through an identity workflow.

For individual keys, issuing a new key may be more appropriate than the organization retaining copies of every private key. For service credentials requiring emergency recovery, controlled retention may be necessary. Decisions must stem from concrete operational requirements.

If backups are permitted, the minimum design should define:

- How backups are encrypted and who can decrypt them.
- Who can request recovery, who approves it, and who executes it.
- Retention duration, storage locations, and management accountability.
- How recovery is tested in an isolated environment.
- How backups are handled when a key is revoked or suspected compromised.

Do not send private keys to team emails, tickets, or shared repositories as a “backup”. Do not use one shared backup key for all administrators without accountability mechanisms.

Recovery test evidence can include the backup identifier, verified public key fingerprint, test timestamp, authorized operator, and outcome. Private keys do not need to be stored in the record to prove a successful test.

## 10. Rotation and revocation: changing trust in the right places

### 10.1. Distinguish operations commonly lumped together as “changing a key”

| Operation | What changes | What remains unresolved |
|---|---|---|
| Changing passphrase | Encryption on the specific private key file being edited | Old copies, trusted public keys, and open sessions |
| Removing identity from agent | Ability to use the identity in that agent | Key file, other agents, and server-side privileges |
| Generating a new key pair | A new cryptographic identity exists to grant access | Old key still works if still accepted |
| Removing public key from one account | One authorization path on that account | Other hosts, other accounts, and dynamic key sources |
| Revoking certificate or key via server mechanism | Blocks new authentication within deployed mechanism scope | Previously authenticated sessions |
| Closing SSH session | Terminates the handled session | Ability to open another session if credential remains valid |

This table helps avoid a common mistake: completing a client-side action and concluding the key is revoked across the entire infrastructure.

### 10.2. Planned rotation

In a planned rotation, the workflow can include:

1. Finalize the list of hosts, accounts, and authorization sources accepting the old key.
2. Generate a new key pair in an approved custody location; register owner and fingerprint.
3. Grant access for the new public key with appropriate scope.
4. Test authentication with the new key in an independent session.
5. Remove trust paths for the old key and update authoritative configuration sources.
6. Test that the old key is rejected, then verify the status of hosts where changes could not yet be applied.
7. Handle old stored copies, update the registry, and retain evidence.

Any overlap period where both keys are trusted needs a defined purpose and end time. Do not let a transition window become permanent access for both keys.

A controlled independent administrative path is needed to avoid locking yourself out. Do not use the same session currently swapping the key as the sole proof that the new login path works.

### 10.3. Negative testing must actually use the old key

A single failed SSH attempt is not enough to prove successful revocation: the server might simply be offline. Conversely, a successful login does not prove the old key is still valid if the client used a different identity.

When designing tests, control:

- The offered identity and accompanying certificate.
- Whether the agent can supply another key.
- Fallback authentication methods.
- Authenticated connections reused via multiplexing.
- Account, target host, path, and test timestamp.

Good results include both a positive test with the new credential and a negative test with the old credential, backed by server evidence distinguishing the two cases. If a host could not be tested, explicitly mark it unconfirmed rather than assuming revoked.

### 10.4. Centralized revocation must actually be deployed on servers

OpenSSH provides `RevokedKeys` to reject listed public keys, using either a list or a KRL. Configuration and file readability must be right; an unreadable revocation file can cause broader public key authentication denial than intended. See [sshd_config(5), RevokedKeys](https://man.openbsd.org/sshd_config.5).

Creating a KRL file on an administrative workstation has no effect on servers that do not reference it or have not received the update. Rollout coverage must be tracked, including offline machines and machines rebuilt from old images.

Authoritative configuration sources must also be fixed. If automation continues syncing the old public key onto servers, manual deletion in one place only creates a temporary state.

## 11. Handling suspected private key compromise

### 11.1. Triggers to initiate the workflow

Several situations are sufficient to open an investigation:

- Private key content appears in commits, artifacts, logs, or messaging channels.
- A device holding the key is lost or shows signs of compromise.
- A key is found in a location outside the approved list.
- A login occurs using the relevant fingerprint that the owner cannot explain.
- An agent was forwarded to a host confirmed to be compromised.

Do not wait for proof that an attacker has decrypted the key before controlling access. Urgency depends on privilege scope, device state, and remaining trustworthy layers.

### 11.2. Response steps

**Contain and scope.** Use fingerprints, registries, grant history, and logs to identify affected keys. Preserve evidence through controlled channels; avoid spreading the key file further by attaching it to tickets.

**Block abuse paths.** Within defined response authority, revoke trust paths or restrict related access. Consider accounts, issued certificates, certificate issuance rights, agents, and endpoints. If suspicious active sessions exist, handle those sessions separately.

**Reissue in a trusted environment.** Create replacement keys from a verified endpoint or through an appropriate key management system. If the old machine remains compromised, generating a new key there can immediately expose the replacement key.

**Verify revocation.** Check target hosts, configuration sources, and centralized authorization mechanisms. Distinguish between “change pushed”, “applied”, and “rejection tested”.

**Investigate and recover.** Examine the potential exposure window, authentication events, privileged activities, and other secrets that may have been accessed. Rotating an SSH key does not automatically undo changes an attacker made.

Step order and parallelism depend on the situation. During an actively exploited incident, prioritize containment; do not wait to finish all planned rotation tasks before revoking a suspected compromised key.

### 11.3. Operational example

Suppose a team discovers a service key was included in a pipeline artifact. The artifact was downloaded, and the key has access to three backup hosts.

Deleting the artifact and changing the passphrase on the file in the vault is not enough. The team must identify the three hosts and accounts accepting the key; revoke the old key's access; issue a new credential to the workload via a trusted path; test that the new job works and the old key is rejected.

If one of the three hosts is offline, the incident record must explicitly document that state along with measures preventing the host from returning to service with the old configuration. That is an incomplete part of the revocation scope, not a minor paperwork issue.

## 12. Lab exercise

### 12.1. Preparation

Use a dedicated lab account, a controlled client, and a recoverable SSH target host. If practicing jump hosts, add an authorized jump host. Prepare an independent administrative path before changing login permissions.

Do not use production keys or copy existing private keys into the lab. All fingerprints, logs, and tickets in the exercise must tie to lab identities.

### 12.2. Execution

**Step 1 — Create and register the key.** Verify a new filename, generate a passphrase-protected key following the example in section 5, then record fingerprint, owner, purpose, and target host. Provision the public key only to the required lab account.

**Step 2 — Inspect stored copy.** Check file permissions or ACLs, owner, and storage location. Confirm the directory is not shared or synced outside the chosen scope. Save permission check results; do not print private key contents.

**Step 3 — Test the agent.** In a dedicated lab agent environment, load the identity with a short lifetime. Run `ssh-add -l` before and after loading, and after removing or lifetime expiration. Record fingerprints to avoid confusion with other identities.

If the client still logs in after the identity lifetime expires, check whether the client is reading the key file directly or using another credential. That is not automatically a bug in agent lifetime.

**Step 4 — Check access path.** Inspect `ssh -G`, verify the host key per lab workflow, and connect to the authorized account. If using a jump host, confirm the target host's private key is not copied to the jump host and agent forwarding matches policy.

**Step 5 — Change passphrase.** Record the public key fingerprint, change the passphrase interactively on the lab key, and re-verify the fingerprint. Explain why this is not a key pair replacement.

**Step 6 — Controlled rotation.** Generate a second lab key pair under a new name. Test the new key via an independent connection, revoke the first key's access, and retest using that exact old identity with fallback methods controlled.

**Step 7 — Compile evidence.** Record owner, old and new fingerprints, target scope, change timestamp, positive/negative test results, and anything unverified. When finished, clean up lab accounts and credentials according to the environment's workflow.

### 12.3. Completion criteria

| Requirement to prove | Acceptable evidence |
|---|---|
| Stored copy is protected | Correct owner and permissions/ACLs on the lab key file itself |
| Credential has clear identity | Registry contains fingerprint, owner, scope, and purpose |
| Agent is bounded | Identity appears then is removed/expires in the selected agent |
| Grant is narrowed | Key accesses only the intended lab account and scope |
| Rotation complete | New key works; old key is rejected in controlled testing |
| Records contain no secrets | No private keys or passphrases in logs or records |

Agent lifetime expiration and server rejection of the old key are two distinct outcomes and must be demonstrated by two appropriate observations.

## 13. Common mistakes and reasoning patterns

| Symptom | What to check | Action aligned with key protection goals |
|---|---|---|
| Client reports private key permissions too open | Owner, file permissions, ACLs, user running client | Fix the exact object; do not open permissions to all users |
| SSH asks for passphrase repeatedly | Whether the right agent/socket and identity are used | Identify which process uses which agent before reloading |
| SSH does not ask for passphrase | Agent already holds key, other credential, or reused session | Check identity and auth path; do not infer the key is unencrypted |
| Key removed from agent yet SSH still works | Key file still exists, another agent, or another auth method | Distinguish stopping client-side use from server-side revocation |
| Old key works after rotation | Remaining scope, auto-syncing config, raw key alongside certificate | Fix authorization sources and verify every trust path |
| Unclear who logged in | Shared key, shared account, missing correlation logs | Issue individual identities and link PAM audit with target accounts |
| Key appeared in logs already masked on UI | Raw logs, artifacts, log collectors, or downloads | Investigate raw sources and exposure scope; masking does not mean unexposed |
| Hardware key fails on a new machine | Client, token, middleware, and credential enrollment | Check compatibility; do not switch to a shared key as a temporary fix |

SSH debug logs can be useful for identifying offered identities and authentication methods. Although they do not usually print private keys, logs can still expose hostnames, accounts, paths, or infrastructure layout. Share logs over appropriate internal channels and minimize unnecessary data.

Do not inspect a file by pasting the private key into web tools or sending the entire file to support personnel. Diagnosis can normally start from error messages, key type, public key fingerprint, and file permissions.

## 14. PAM evidence and operational accountability

A useful operational record must be able to answer:

- Who owns the key, who approves access, and who can export or use the key?
- For which accounts, hosts, and tasks is the key currently accepted?
- Where are device, time, and privilege restrictions enforced?
- When an owner leaves the team, loses a device, or an incident occurs, who revokes it and how long does verification take?
- Which states are merely declared, and which states have been observed or tested?

You can retain fingerprints, change IDs, file permission snapshots, configuration rollout results, and authentication test outcomes. For a PAM broker, include session IDs and links to protected logs. There is no need to collect private keys as compliance evidence.

Distinguish **not observed in use** from **unusable**. Logs showing no logins over a period only reflect observed activity; revocation evidence must describe the mechanism and rejection test results.

Control maturity is shown by handling the full lifecycle: creating proper identities, protecting them in the right places, bounding privileges accurately, observing activity properly, and disabling all trust paths when required. For SSH private keys, the ultimate goal is controlling who can use a key to perform privileged actions, within what scope, and with what evidence.
