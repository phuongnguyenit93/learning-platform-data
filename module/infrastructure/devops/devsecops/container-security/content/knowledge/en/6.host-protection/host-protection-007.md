# Restricting Administrative Access, SSH, and Privileged Accounts

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Building a container security mindset across building, distributing, and running workloads, from image design, vulnerability scanning, and SBOMs to registry protection. Learners practice restricting Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Host Protection.  
> **Focus:** Designing and operating administrative access to Linux hosts/nodes, securing SSH, restricting privileged accounts, and establishing auditability across all high-privilege activity.

## 1. Context: One Admin Account Can Impact Every Container on a Node

A Kubernetes worker node runs multiple workloads: a payments API, a report worker, and a monitoring agent. Operations needs SSH access to check the kernel, container runtime, and disk usage. An automation account also performs system updates. Meanwhile, developers want convenient access to debug containers.

If those needs are met with a single shared root account, one private key copied across laptops, and SSH open to all networks, boundaries between operators, applications, and infrastructure erode quickly. Once one workstation or credential is compromised, an adversary can reuse that identity across many nodes.

**Host administrative access is a high-leverage privilege path.** Anyone holding root or equivalent privileges on a node can typically influence the container runtime, host filesystem, kubelet configs, node-attached volumes, and workload processes. Host protection therefore starts by defining who may access, how they authenticate, what actions they may take, and how every operation is traced.

### Learning Objectives

After this lesson, learners can:

1. Distinguish host administrative access, container access, Kubernetes API access, and cloud control-plane access.
2. Design models for human, service, and emergency accounts; eliminate shared admin identities.
3. Architect SSH with strong authentication, MFA or short-lived certificates, restricted network sources, and hardened daemon settings.
4. Manage SSH user keys, host keys, `authorized_keys`, agent forwarding, and client/server trust.
5. Grant `sudo` privileges scoped by task, command/arguments, and duration; verify effective permissions with appropriate tools.
6. Read SSH, PAM, `sudo`, audit, and system journal logs to investigate logins and privilege escalations.
7. Organize bastions/access gateways, management networks, and break-glass procedures.
8. Apply SSH/`sudo` changes safely with syntax checks, backup sessions, rollbacks, and acceptance evidence.
9. Connect node admin privileges to container, Kubernetes, secrets, registry, and incident response security.

## 2. Host Administrative Access Protection Model

An administrative access model should answer six independent questions:

- **Who?** Individual user, group, service account, automation identity, or emergency account?
- **Where?** Which host/node, environment, cluster, and through which intermediary?
- **Authenticated how?** SSH key, MFA, SSH certificate, identity provider, or other mechanism?
- **Authorized to do what?** Read-only status, read logs, restart one service, manage packages, or full root?
- **For how long?** Standing access, on-demand grant, short-lived certificate, or time-bound emergency access?
- **With what evidence?** Auth logs, `sudo` command logs, audit trails, session recordings, and change tickets?

```mermaid
flowchart TB
    PERSON["Operator / automation"]
    IDP["Identity provider<br/>MFA / SSH CA"]
    GATE["VPN / bastion / access gateway"]
    SSH["sshd on host or node"]
    AUTH["Authentication + PAM + account policy"]
    AUTHZ["Allowed groups + sudo policy"]
    HOST["Linux host / Kubernetes node"]
    AUDIT["Auth logs / sudo logs / audit / SIEM"]
    PERSON --> IDP --> GATE --> SSH
    SSH --> AUTH --> AUTHZ --> HOST
    SSH -. "authentication/session events" .-> AUDIT
    AUTHZ -. "privileged command events" .-> AUDIT
    HOST -. "host audit and system events" .-> AUDIT
```

This diagram is a reference architecture. Not every environment uses the same identity provider, bastion, or SSH CA. What matters is that **access paths have clear subjects, active enforcement, and auditability**.

### 2.1. Distinguishing Four Access Planes

| Plane | Example | Privileges to Govern |
|---|---|---|
| **Linux host/node** | SSH into worker node to inspect kernel/runtime | Linux users/groups, `sudo`, PAM, SSH, host policies |
| **Container/workload** | `kubectl exec`, `docker exec`, runtime debugging | Kubernetes RBAC, runtime API, in-container privileges |
| **Kubernetes control plane** | API calls creating Deployments, reading Secrets, editing policies | Kubernetes authn, RBAC, admission, auditing |
| **Cloud control plane** | Managing VMs, IAM, storage, networking, KMS | Cloud IAM, MFA, roles/sessions, cloud audits |

Someone authorized for `kubectl get pods` does not automatically get SSH access to nodes. Conversely, someone holding root on a node can manipulate container data or node credentials in ways Kubernetes RBAC cannot block directly. Design and review each plane separately.

## 3. Threat Model: How Administrative Access Gets Abused

Admin accounts are high-value targets because their rights span multiple application boundaries.

Scenarios to evaluate:

- Private key stolen from a laptop, CI runner, or backup directory.
- Admin password reused across sites or stolen via phishing.
- Departed employee's account left inside SSH/`sudo` groups.
- A service account permitted interactive SSH and broad root privileges.
- `authorized_keys` holds unowned keys or keys of unknown origin.
- SSH agent forwarding lets a compromised intermediary use the client's agent unexpectedly.
- A bastion is compromised and becomes a pivot point to many nodes.
- Someone with write access to `sudoers` or privileged `authorized_keys` establishes persistence.
- Logs are wiped or lack fields linking `sudo` actions to login sessions.
- Break-glass accounts go untested, or are used routinely for convenience.

```mermaid
flowchart LR
    KEY["Stolen private key / password"]
    LOGIN["SSH login to bastion or node"]
    SUDO["Use sudo/root privileges"]
    HOST["Modify host, runtime, kubelet"]
    DATA["Impact containers, volumes, secrets"]
    PERSIST["Plant keys/accounts/persistent access"]
    KEY --> LOGIN --> SUDO --> HOST --> DATA
    HOST --> PERSIST
```

This is an illustrative risk path. Each arrow requires preconditions: valid credentials, permitted login account, open network path, matching `sudo` rights, and absence of blocking controls.

### 3.1. Assets to Protect

- Private keys, SSH certificates, MFA authenticators, and recovery codes.
- Root account, `sudoers`, admin groups, PAM/SSSD, and `sshd` configs.
- Host keys used by clients to verify servers.
- Bastions, VPNs, access proxies, and admin workstations.
- Kubernetes nodes, kubelet, container runtime, kernel, and host filesystem.
- Authentication, `sudo`, audit, systemd, and cloud control-plane logs.
- Secrets, volume data, registry credentials, and service identities residing on nodes.

## 4. Account Classification: Human, Service, and Emergency

Never lump every identity into a single "admin" bucket. Each account type requires distinct purpose and rules.

| Account Type | Purpose | Rules to Apply |
|---|---|---|
| **Individual human account** | Operators logging in to perform duties | One identity per person, MFA, audit, group/role-scoped rights |
| **Dedicated admin account** | Tasks needing `sudo` or elevated host rights | Separate from daily-use accounts where fitting; task-scoped rights |
| **Service account** | Automated daemons/agents | No interactive SSH login; restricted shell; dedicated credentials and clear lifecycle |
| **Automation identity** | CI/CD or config management executing commands | Prefer short-lived certs/tokens, command scoping, environment separation |
| **Break-glass account** | Recovery when IdP/bastion/MFA fails | Vaulted storage, approved use, instant alerts, post-use review |
| **Root account** | System superuser identity | No daily SSH login; restrict and audit all transitions to root |

### 4.1. Never Share Administrative Accounts

Shared accounts destroy accountability:

- Who ran the command?
- Who approved the privilege?
- Which credential leaked?
- Whose access must be revoked when someone leaves?
- Which session or change ticket covers this command?

Using personal accounts followed by `sudo` preserves individual identity in audit trails. When tooling requires a service identity, assign an owner, purpose, scoped rights, and dedicated logs; never share a single private key among team members.

### 4.2. Service Accounts Are Not Employee Accounts

Suppose `container-monitor` reads select host metrics. It needs no interactive shell or SSH login. Configure:

- Dedicated UID/GID; never UID 0 unless verified as a system requirement.
- Non-login shell such as `/usr/sbin/nologin` or distro equivalent.
- Excluded from `sudo`, `wheel`, or SSH admin groups.
- Least-privilege file/device permissions needed by the agent.
- Dedicated credentials stored in a secret manager where appropriate.
- Monitored processes, service units, and access rights.

**Note:** `nologin` restricts interactive shells, not service configs, credentials, systemd units, sockets, or file permissions. A service account with read access to sensitive data can still be abused through that service itself.

### 4.3. Break-Glass Accounts

Break-glass accounts cover emergencies when normal access paths (IdP, access gateway) fail. Good design includes:

- Very few emergency accounts/credentials.
- Designated custodians and approvers.
- Credentials sealed in a vault or tightly controlled storage.
- Immediate alerts whenever used.
- Verification of requester identity, justification, timing, and target host.
- Credential rotation or reassessment immediately after use.
- Periodic drills confirming recovery actually works.

Never use break-glass to bypass MFA or skip routine change controls.

## 5. Identity and Access Lifecycle

Administrative privileges must be governed from provisioning through revocation.

```mermaid
flowchart LR
    REQ["Access request<br/>owner + reason + expiry"]
    APPROVE["Approval<br/>manager + system owner"]
    PROVISION["Provision account / group / key / MFA"]
    VERIFY["Verify effective rights"]
    USE["Use and audit"]
    REVIEW["Periodic review / expiration"]
    REVOKE["Revoke keys, groups, sessions, credentials"]
    REQ --> APPROVE --> PROVISION --> VERIFY --> USE --> REVIEW
    REVIEW -->|"Still needed"| USE
    REVIEW -->|"No longer needed"| REVOKE
```

### 5.1. When Provisioning Access

A request should document:

- Receiving human or automation identity.
- Permitted hosts, node pools, clusters, and environments.
- Required SSH groups and `sudo` commands.
- Business justification, system owner, and approver.
- MFA/key/certificate method.
- Start date, expiration date, or review cadence.
- Logs confirming rights were applied.

### 5.2. On Role Changes

Job transfers often leave unnecessary legacy rights behind. Review:

- SSH/admin groups and `sudo` groups.
- Personal `authorized_keys` files and any shared accounts.
- SSH certificate principals and IdP entitlements.
- `sudoers` drop-ins, automation roles, and cloud IAM.
- Bastion/access gateway permissions.
- Independent Kubernetes and node rights.

### 5.3. When Personnel or Automation Offboards

Revoke in an order aligned with your architecture:

1. Disable identity at the central identity source.
2. Revoke SSH certificates, user keys, tokens, and bastion access.
3. Remove memberships from admin/SSH/`sudo` groups.
4. Remove directly installed keys from hosts where present.
5. Terminate or expire active sessions per procedure.
6. Review recent activity around revocation time and shared credentials that might have been exposed.
7. Archive evidence and update inventories.

Deleting an account from an IdP does not automatically scrub public keys copied into local `authorized_keys` on standalone hosts. Check both **central sources and host state**.

## 6. What Is SSH and What Does It Protect?

**Secure Shell (SSH)** provides an authenticated, encrypted channel between client and server. On Linux hosts, the server daemon is typically `sshd`.

SSH can provide:

- Server authentication via host keys.
- User authentication via public keys, passwords, keyboard-interactive/PAM, or certificates.
- Session encryption and integrity protection.
- Port, agent, or X11 forwarding when enabled.
- Remote administration and command execution channels.

SSH **does not decide** what a user may do once logged in. That is governed by Linux accounts, groups, PAM, `sudoers`, file permissions, and host policies.

### 6.1. Two Key Types Often Confused

| Type | Location | Purpose |
|---|---|---|
| **User key** | Private key on client; public key/CA trust on server | Proves user/automation owns a valid credential |
| **Host key** | Private host key on SSH server; public host key trusted by client | Lets client verify it is connecting to the intended server |

Private keys are not transmitted in plaintext during standard public-key authentication. Users must protect private keys, passphrases, SSH agents, and endpoint devices.

### 6.2. Server Authentication Matters as Much as User Authentication

If clients blindly accept new host keys, they can connect to spoofed servers. `known_hosts`, SSH host certificates, or a trusted host-key distribution workflow detect unexpected key changes.

Never dismiss "REMOTE HOST IDENTIFICATION HAS CHANGED" by immediately wiping `known_hosts`. First confirm whether the host underwent an approved rebuild/rotation or whether DNS/routing/MITM tampering occurred.

## 7. Access Path Design: Direct or via Bastion?

In container/Kubernetes environments, nodes typically reside on private management networks. Never expose SSH across all nodes to the Internet without exceptional justification and controls.

### 7.1. Bastion / Access Gateway Model

```mermaid
flowchart TB
    OP["Operator workstation"]
    MFA["SSO / MFA / device posture"]
    BASTION["Bastion / access gateway"]
    N1["Kubernetes node A"]
    N2["Kubernetes node B"]
    LOG["Central audit / SIEM"]
    OP --> MFA --> BASTION
    BASTION --> N1
    BASTION --> N2
    MFA -. "identity + approval" .-> LOG
    BASTION -. "session/auth logs" .-> LOG
    N1 -. "sshd/sudo/audit" .-> LOG
    N2 -. "sshd/sudo/audit" .-> LOG
```

Bastions centralize ingress, authentication, and session recording, yet become high-value targets themselves. If compromised, access to many nodes is threatened. Therefore:

- Harden, patch, and monitor bastions as tier-0 management hosts.
- Separate accounts and credentials; never reuse one key across all nodes.
- Restrict destination hosts/ports reachable from the bastion.
- Protect audit logs from alteration/deletion by monitored accounts.
- Maintain HA and controlled break-glass so the bastion is not a single point of failure.

### 7.2. Management Networks

Restrict SSH via one or more layers:

- Private network/VPN or access gateway.
- Firewalls/security groups permitting only required management sources.
- Host firewalls with aligned policies.
- Segmentation separating management plane from workload ingress.
- Egress controls on bastions and nodes.

IP allowlisting is a useful layer, yet **never replaces identity/MFA**: an allowed IP can belong to an already-compromised host.

### 7.3. Do Not Treat Changing the SSH Port as a Primary Security Control

Moving off port 22 may cut noisy automated scans, yet never replaces MFA, key management, firewalls, patching, or account controls. If you change the port, synchronize firewalls, monitoring, bastions, and inventories to avoid breaking valid access.

## 8. SSH Authentication: Choosing Appropriate Methods

### 8.1. Public-Key Authentication

Public-key authentication generally fits server administration well. Users hold private keys while servers verify public keys or trusted certificates.

Good practices:

- Protect private keys with passphrases and store in agents/hardware-backed authenticators where fitting.
- Assign individual credentials per human/automation identity.
- Record key owner, purpose, issue date, and expiry/review date.
- Never send private keys via chat, email, or repositories.
- Never share a single private key across people or environments.
- Revoke public keys/CA principals on offboarding or suspected exposure.

### 8.2. MFA

MFA adds an independent factor beyond keys or passwords. For infrastructure access, prefer phishing-resistant methods like hardware security keys/FIDO2 where supported.

MFA can operate via PAM/keyboard-interactive, short-lived SSH certificates issued after SSO/MFA, or access gateways. Inspect the entire login flow to avoid accidentally leaving a weaker fallback open, such as password auth remaining enabled unintentionally.

**MFA does not replace** `sudo` scoping, host-key checks, endpoint protection, or auditing.

### 8.3. SSH Certificates and CAs

In larger node/user fleets, SSH certificates centralize management:

- An SSH CA signs certificates for specific principals.
- Certificates carry short lifetimes.
- Servers trust the CA instead of syncing individual long-lived public keys.
- Principals map to groups/rights per policy.
- CAs or specific certificates can be retired/revoked per workflow.

Guard the CA signing private key stringently—if compromised, blast radius far exceeds a single user key.

### 8.4. Password Authentication

When unneeded, disable password authentication in favor of public-key/certificate + MFA per architecture. If passwords/PAM form part of an MFA flow, configure consistently and monitor tightly.

Do not toggle `KbdInteractiveAuthentication` casually: in some setups it drives PAM/MFA. Disabling it can break MFA; enabling it misconfigured can expose unintended auth paths.

## 9. Managing User Keys and `authorized_keys`

Public keys commonly reside in `~/.ssh/authorized_keys`, which effectively acts as a **login authorization point**. Anyone able to edit that file can add a new login identity.

### 9.1. Filesystem Permissions

On Linux, user SSH directories and files require strict permissions; common check:

```bash
# Observe permissions and ownership without modifying:
stat -c '%A %a %U:%G %n' ~/.ssh ~/.ssh/authorized_keys
```

OpenSSH may reject key files if ownership or permissions are unsafe, governed by `StrictModes`. Exact modes must fit owner/group and system policies; never run sweeping `chmod`/`chown` commands without verifying file ownership first.

### 9.2. Restricting Keys by Function

An `authorized_keys` line can carry options, e.g.:

```text
from="192.0.2.10",no-agent-forwarding,no-port-forwarding,no-X11-forwarding,no-pty ssh-ed25519 AAAA... automation-report
```

This is a **structural example**, not a usable public key. `from=` restricts source addresses as supported by OpenSSH; forwarding/PTY options constrain key capabilities.

For automation keys, consider `command="..."` or `restrict` per OpenSSH version and requirements. Test command wrappers thoroughly to ensure arbitrary arguments or shell escapes cannot widen execution beyond design.

### 9.3. Eliminating Unattributed Keys

Review periodically:

- Fingerprint and comment of each key.
- Owner, approval ticket, and installation source.
- Stale, duplicate, or departed-staff keys.
- Restriction options on automation keys.
- Local `authorized_keys` files alongside central CA/IdP configs.

Key comments are arbitrary labels written by the generator, **not identity proof**. Verify via fingerprints and provisioning records.

## 10. Protecting SSH Clients: Private Keys, Agents, and Host Verification

### 10.1. Private Keys

- Store private keys in user directories with strict permissions.
- Use passphrases; consider hardware-backed keys.
- Never sync private keys into source repos or uncontrolled backups.
- Never copy private keys onto bastions just to hop to downstream nodes.
- Maintain revocation/rotation workflows and inventories.

### 10.2. SSH Agent Forwarding

Agent forwarding lets an intermediate server ask your local SSH agent to sign auth challenges for downstream hops. Convenient, yet risky: if the bastion/hop is compromised, processes there can invoke your agent while forwarding remains active, depending on config and agent confirmation settings.

Default to **disabling agent forwarding** unless needed. Prefer access proxies, SSH certificates, or ProxyJump (`-J`) over multi-hop unbounded agent forwarding.

### 10.3. Host Keys and `known_hosts`

Clients should verify host keys via trusted channels: inventories, verified cloud metadata, SSH CAs, or provisioning pipelines. When a host key changes:

1. Confirm whether the node underwent an approved rebuild/rotation.
2. Obtain the new fingerprint from a trusted management source.
3. Update trust stores per workflow.
4. Investigate if no valid reason exists.

Never use `StrictHostKeyChecking no` permanently; it cripples detection of spoofed servers.

## 11. Hardening `sshd` Configuration

Configuration typically lives in `/etc/ssh/sshd_config` plus drop-ins under `sshd_config.d/`. Paths and systemd unit names vary by distro.

Example baseline for a **key-only** environment without PAM keyboard-interactive MFA inside `sshd` itself:

```text
# Illustrative example. Verify OpenSSH version and policy before applying.
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no

AllowGroups ssh-admins
MaxAuthTries 3
LoginGraceTime 30

X11Forwarding no
AllowAgentForwarding no
AllowTcpForwarding no
PermitTunnel no
GatewayPorts no

PermitUserEnvironment no
PermitUserRC no
UsePAM yes
```

This is not a "copy and apply blindly" template for all distros. If MFA runs via PAM/keyboard-interactive, configure `AuthenticationMethods` and `KbdInteractiveAuthentication` accordingly and test with a dedicated test account.

### 11.1. Meaning of Key Directives

| Directive | Purpose | Notes |
|---|---|---|
| `PermitRootLogin no` | Blocks direct root SSH logins | Admin remains available via individual accounts + `sudo` |
| `PubkeyAuthentication yes` | Enables public-key auth | Requires managed keys/CA trust |
| `PasswordAuthentication no` | Disables password auth | Does not override keyboard-interactive MFA configs |
| `KbdInteractiveAuthentication no` | Disables keyboard-interactive channel | May disable PAM-based MFA if active |
| `PermitEmptyPasswords no` | Rejects blank passwords | Keep enabled |
| `AllowGroups ssh-admins` | Allows only listed groups to log in | Verify group membership and effective resolution |
| `MaxAuthTries 3` | Caps auth attempts per connection | Balance usability and policy |
| `LoginGraceTime 30` | Caps time to complete authentication | Tune for client/gateway flows |
| `X11Forwarding no` | Disables X11 forwarding when unneeded | Reduces unused attack surface |
| `AllowAgentForwarding no` | Disables agent forwarding | Use alternatives for approved multi-hop needs |
| `AllowTcpForwarding no` | Disables TCP forwarding when unneeded | May break legitimate SSH tunnels |
| `PermitTunnel no` | Disables tun device forwarding | Enable selectively only for valid use cases |
| `PermitUserEnvironment no` | Blocks arbitrary user env vars via SSH | Closes environment-injection vectors |
| `PermitUserRC no` | Skips user `~/.ssh/rc` execution | Assess compatibility |
| `UsePAM yes` | Integrates PAM on supported systems | PAM stack may enforce MFA/account/session rules |

### 11.2. Restricting Users and Groups

`AllowGroups ssh-admins` restricts logins to a specific group. Before enabling, verify a valid fallback admin account belongs to that group and group membership is actively governed.

`AllowUsers` and `AllowGroups` can pair with `DenyUsers`/`DenyGroups` per policy. Watch out for `Match` blocks or `Include` files overriding settings; inspect **effective configuration** for specific users, hosts, and source addresses.

### 11.3. When Using MFA via PAM

A conceptual setup requiring both public key and PAM keyboard-interactive:

```text
PubkeyAuthentication yes
KbdInteractiveAuthentication yes
PasswordAuthentication no
UsePAM yes
AuthenticationMethods publickey,keyboard-interactive:pam
```

This is a conceptual pattern; PAM and OpenSSH must support that exact method chain. Test live login flows including MFA provider outages and break-glass access. Never paste both key-only and MFA blocks into the same file without understanding directive precedence.

### 11.4. Do Not Hardcode Legacy Algorithms

Modern OpenSSH and OS releases curate safe cryptographic defaults per version. Do not re-add deprecated algorithms to support an old client without formal review. Upgrade clients/servers first; tune `KexAlgorithms`, `Ciphers`, `MACs`, or `HostKeyAlgorithms` only per organizational standards and version-specific docs.

## 12. Validating SSH Config Before Applying

Syntax errors in `sshd_config` can prevent daemon reloads or lock out administration. Safe workflow:

```bash
# Validate config syntax:
sudo sshd -t

# View overall effective configuration:
sudo sshd -T

# View effective configuration for a specific context (substitute real values):
sudo sshd -T -C user=operator,addr=192.0.2.10,host=node01.example.internal
```

`sshd -t` checks syntax; `sshd -T` dumps effective values under active rules. `-C` evaluates specific `Match` contexts using realistic parameters.

### 12.1. Safe Change Sequence

1. Confirm working console/cloud serial or break-glass access.
2. Keep your current admin SSH session open.
3. Back up configs per approved change workflow.
4. Edit main file or drop-in with clear owner and change ticket.
5. Run `sshd -t`; abort reload on any error.
6. Run `sshd -T -C ...` to confirm effective settings.
7. Reload the exact distro unit (`sshd` or `ssh`).
8. Open **a brand-new SSH session** with a test account and verify MFA/`sudo`.
9. Close the old session only after the new session works and audits record cleanly.
10. On failure, use the surviving session or console to roll back per runbook.

Never reload/restart SSH remotely "just to see" without a recovery channel. A minor typo can lock teams out of the node.

## 13. `sudo`: Controlled Privilege Escalation

`sudo` allows an approved principal to run designated commands as another user, commonly root. It avoids direct root logins and attributes actions to individuals.

### 13.1. Authorization Principles

- Every human uses an individual identity.
- Grant rights via managed groups/roles.
- Allow only required commands and arguments.
- Prefer read/observation commands over mutating ones.
- Avoid unrestricted root shells and `NOPASSWD`.
- Log command, caller, timestamp, TTY/session, and outcome where supported.
- Review and revoke on role change or expiration.

### 13.2. Inspecting Current Privileges

```bash
# Inspect your own sudo privileges:
sudo -l

# Admins with sudoers read rights can inspect another user's privileges:
sudo -l -U operator
```

Output depends on `sudoers`, group memberships, LDAP/SSSD, and host policies. Rights can combine across multiple files/groups; evaluate **cumulative effective privileges**, not just one line in `/etc/sudoers`.

### 13.3. Creating Drop-Ins with `visudo`

Instead of editing files with arbitrary editors, use syntax-checking tools:

```bash
sudo visudo -f /etc/sudoers.d/platform-ops
```

Conceptual policy example:

```text
# User/group names and binary paths must match the live host.
%platform-ops ALL=(root) /usr/bin/systemctl status containerd, /usr/bin/journalctl -u containerd
```

This allows only the two listed commands at exact paths. Still check command and argument behavior: tools like `journalctl` or programs spawning pagers/editors/plugins can offer shell escapes if environment and options are unconstrained.

Never grant `ALL=(ALL) ALL` to a broad group merely to read logs or restart a service.

### 13.4. `NOPASSWD` Should Not Be the Default

Automation may need non-interactive commands. When using `NOPASSWD`, tightly constrain commands, arguments, target users, hosts, and lifetimes; prefer reviewed fixed wrapper scripts. Any rule permitting editors, shells, package managers, or shell-spawning utilities generally equates to full root.

### 13.5. Handle Wildcards in `sudoers` with Extreme Care

Wildcards in command arguments easily allow unintended flags or paths. Never allow "anything under directory X" if users can modify files inside X or if the tool accepts arbitrary scripts/commands.

For automation, write a wrapper that:

- Uses hardcoded paths.
- Validates inputs against strict allowlists.
- Avoids arbitrary shell string concatenation.
- Prevents users from swapping executables or configs.
- Logs calls and is tested with valid/invalid inputs.

### 13.6. Useful `Defaults` Options

Depending on `sudo` version and policy, consider:

```text
Defaults use_pty
Defaults env_reset
Defaults logfile="/var/log/sudo.log"
```

- `use_pty` forces command execution inside a pseudo-terminal where supported.
- `env_reset` sanitizes inherited environment variables.
- `logfile` writes `sudo` events to a dedicated file where filesystem permissions align.

Advanced I/O logging varies by `sudo` version, plugins, and config; test disk impact, sensitive-data exposure, and retention before enabling. `sudo` logs can record secrets if operators pass credentials via CLI arguments—avoid secrets on command lines.

## 14. Managing the `root` Account

### 14.1. Restricting Direct Root SSH Logins

`PermitRootLogin no` is a standard baseline alongside individual accounts + `sudo` or access gateways, ensuring every admin action carries personal attribution.

If the platform needs root on console/break-glass, preserve recovery paths per policy. Never lock root or swap its shell/password arbitrarily without knowing distro/cloud image recovery mechanics.

### 14.2. Locking the Root Password Does Not Close Every Root Path

On Linux, password lock status is separate from `sudo`, SSH public keys, PAM, and console access. Locking the password hash blocks password logins per config, yet never replaces reviewing `authorized_keys`, `sudoers`, PAM, and access providers.

### 14.3. Never Use Root for Applications

Containerized applications should not need host root. If host-level tasks are genuinely needed, split them into a dedicated admin component with a narrow API, owner, audit, and policy—never embed SSH private keys or `sudo` rights inside app images/workloads.

## 15. Governing Admin Groups and Membership

Groups like `ssh-admins`, `platform-ops`, and `container-runtime-operators` manage role-based access, yet larger groups carry larger blast radii.

### 15.1. Auditing Membership

```bash
getent group ssh-admins
getent group sudo
getent group wheel
id operator
getent passwd operator
```

Group names vary across distros and directory services (`sudo` vs. `wheel`), and rights can arrive via SSSD/LDAP/IdP. Use `getent` to inspect configured NSS sources rather than reading `/etc/group` alone.

### 15.2. Long-Standing Membership Does Not Replace Approval

Periodic access reviews should verify:

- Active staff / on-call rosters.
- Current role and owned systems.
- Approval ticket / approver.
- Expiration date.
- Recent usage and ongoing business need.
- Indirect rights from nested groups or directory mappings.

### 15.3. Avoid Unneeded Global Admin Groups

A staging node admin should not automatically hold SSH/`sudo` on production. Separate by environment, node pool, or host group, adopting just-in-time access where supported.

## 16. PAM, SSSD, and Identity Providers

**PAM (Pluggable Authentication Modules)** integrates authentication and account/session policies across Linux services; SSH uses it when `UsePAM` applies.

**SSSD** integrates hosts with LDAP/Active Directory or compatible IdPs for centralized identities and groups.

### 16.1. Layers to Distinguish

- **Authentication:** user proves identity.
- **Account authorization:** account is currently permitted on this host.
- **Session:** sets up session environment and limits.
- **Password/MFA policy:** enforces factors and auth conditions.
- **`sudo` authorization:** decides which elevated commands are permitted.

Passing MFA does not automatically grant `sudo`. Someone allowed to SSH in may still hold zero elevated host rights.

### 16.2. Review PAM Stacks in Order

A PAM stack chains multiple modules and control flags. A small edit can lock everyone out or silently bypass MFA. Before modifying:

- Identify which services consume that PAM file (e.g., `sshd`, `sudo`).
- Check identity sources and fallback behavior.
- Verify working console/break-glass access.
- Test with a test user for both successful and failed logins.
- Inspect PAM/SSSD logs and IdP latency.
- Never copy a PAM stack from another distro without understanding module ordering.

### 16.3. Fail-Closed vs. Availability

For production admin rights when the IdP goes down, decide behavior explicitly. Fail-closed prevents unauthenticated access yet risks locking out operations; controlled break-glass solves emergency recovery. Never enable fail-open casually, as it can allow logins whenever central policy fails.

## 17. MFA and Administrative Session Management

MFA strengthens authentication assurance, especially for root/`sudo` accounts.

### 17.1. Methods and Protection Levels

- Hardware security keys/FIDO2: strong phishing resistance when deployed properly.
- TOTP: easy to roll out widely, yet vulnerable to phishing/relay.
- Push approval: requires fatigue/prompt-bombing defenses and context display.
- SSH certificates: issued after SSO/MFA with short lifetimes and scoped principals.

Do not treat all MFA methods as equal. Govern recovery codes, backup devices, and device replacement workflows.

### 17.2. Timeouts and Sessions

SSH keepalives detect dead connections or unresponsive clients, **not idle user inactivity** for auto-logout. When idle timeouts are required, use dedicated session-management controls and verify exact behavior.

For admin sessions:

- Log start/end timestamps and actors.
- Use `sudo` for commands instead of long-lived root shells where feasible.
- Disable unnecessary forwarding and tunnels.
- Enforce timeouts/reauthentication aligned with sensitivity.
- Prevent terminals holding secrets/sensitive data from spilling into unredacted session logs outside policy.
- Enable session recording where required, protecting recorded transcripts tightly.

## 18. SSH Host Keys and Server Lifecycle

Host keys authenticate servers. Rebuilding a node rotates host keys; clients need a reliable way to distinguish valid changes from spoofing.

### 18.1. Host Key Inventory

Record:

- Hostname / instance ID / node identity.
- Fingerprint of each host key.
- Algorithm and creation/rotation date.
- Provisioning source or SSH CA.
- Trust status and lifecycle expiry.
- Host/node pool owner contact.

### 18.2. When Seeing a Host Key Change Warning

Never clear warnings blindly. Check:

1. Was the node just replaced or rebuilt?
2. Is there a matching change record or autoscaling event?
3. Does DNS/IP resolve to a different machine?
4. Does the new fingerprint match trusted cloud console/provisioning records?
5. Are there signs of unplanned tampering or connection hijacking?

Once verified, update `known_hosts`/CA trust through centralized management.

### 18.3. Host Certificates

Across large fleets, CA-signed SSH host certificates let clients verify servers by principal/hostname. Protect the CA signing key, manage validity windows, and govern revocation/rotation. Expired or wrong-principal host certs break logins; monitor before expiry.

## 19. Securing SSH on Kubernetes Nodes

Kubernetes nodes carry special privilege because they run kubelet and container runtimes.

### 19.1. Node SSH Is Not `kubectl exec`

- `kubectl exec` flows through the Kubernetes API and RBAC.
- Node SSH accesses the Linux host via `sshd`/PAM/SSH keys.
- Runtime sockets or node root can affect running workloads.
- Kubernetes API audits and Linux SSH audits are distinct log sources.

Never grant `pods/exec` as a substitute for SSH when kernel tasks are needed; never grant node root SSH to developers merely to debug a container.

### 19.2. Restricting Node Access

- Prefer private management networks and bastions/access gateways.
- Scope SSH groups by node pool/environment.
- Never place node SSH private keys inside workloads.
- Restrict `sudo` over kubelet, runtime, and sensitive configs.
- Monitor access to `/var/lib/kubelet`, runtime sockets, host logs, and network configs.
- Separate node system workloads from low-trust workloads if required by the threat model.
- Use platform-approved cloud/OS management mechanisms rather than manual SSH where supported.

### 19.3. Do Not Install SSH Servers Inside Every Container

Normal app containers should run their primary service process and be managed via orchestration/observability. Baking `sshd` into images adds daemons, ports, accounts, keys, and attack surface while blurring host vs. workload administration.

If a specific legacy use case genuinely requires SSH in a container, document justification, separate identities, network boundaries, key rotation, and explicit policy—never make it default.

## 20. Do Not Let CI/CD Become a Shared Root Account

Pipelines may need to deploy or update hosts, yet should not hold long-lived root private keys in runner environment variables.

Prefer:

- Identity federation or short-lived credentials.
- SSH certificates with explicit principals and short lifetimes.
- Fixed command wrappers.
- Dedicated runners for sensitive environments, isolated from untrusted jobs.
- Scoping per host group/environment.
- Never reusing credentials between staging and production.
- Secret managers with auditing and rotation.
- Correlating admin commands with artifact/release/job IDs.

If a pipeline must restart a container runtime, check whether a dedicated controller or narrow management API can replace raw SSH/`sudo`. When `sudo` is required, lock down exact commands and arguments—never grant a pipeline an unrestricted root shell.

## 21. SSH Logs: Authentication and Login Sessions

Log sources vary by distro and config:

- `systemd` journal: unit is commonly `sshd` or `ssh`.
- Debian/Ubuntu often use `/var/log/auth.log`.
- Some RHEL-family systems use `/var/log/secure`.
- Audit subsystem records authentication/session event types.
- Identity providers and bastions keep separate logs.

### 21.1. Read-Only Log Inspection Commands

```bash
# Unit name varies by distro:
sudo journalctl -u sshd --since "1 hour ago" --no-pager
sudo journalctl -u ssh --since "1 hour ago" --no-pager

# If system writes auth logs to files:
sudo grep -Ei 'sshd|sudo|pam' /var/log/auth.log
sudo grep -Ei 'sshd|sudo|pam' /var/log/secure
```

Not every file exists; pick the source matching your distro. When reading production logs, avoid pasting unrelated data or secrets into public tickets.

### 21.2. Sample SSH Log Records

```text
Dec 14 08:15:02 node-01 sshd[2841]: Accepted publickey for operator from 192.0.2.25 port 53122 ssh2: ED25519 SHA256:...
Dec 14 08:15:03 node-01 sshd[2841]: pam_unix(sshd:session): session opened for user operator
Dec 14 08:41:18 node-01 sshd[2841]: pam_unix(sshd:session): session closed for user operator
```

How to read:

- `Accepted publickey`: public-key authentication succeeded.
- `operator`: login account.
- IP/port: client source observed by server.
- Fingerprint: public key fingerprint; match against inventory.
- Session opened/closed: session lifecycle markers if PAM session logging is enabled.

An `Accepted` line **does not prove** which admin actions occurred; correlate with `sudo`/audit/session logs.

### 21.3. Sample Failed Login

```text
Dec 14 08:18:44 node-01 sshd[2910]: Failed publickey for invalid user deploy from 198.51.100.44 port 42010 ssh2
```

Illustrative example. Check whether the source is a known scanner, bastion NAT IP, admin workstation, or unwanted origin. Repeated failures can signal scanning, whereas one failed attempt does not prove intrusion.

### 21.4. Fields to Correlate During Investigation

- Hostname / instance ID / node.
- Timestamp, timezone, and clock sync offset.
- Username, source IP/port, auth method.
- Key fingerprint or certificate principal/serial when logged.
- PID / session ID / TTY when recorded.
- PAM outcome, account status, and MFA provider event.
- `sudo` command, working directory, and exit code if logged.
- Change ticket, on-call log, or automation job ID.

## 22. `sudo` Logs and Privileged Activity

A successful SSH login opens a session; elevated actions typically follow via `sudo`.

### 22.1. Sample `sudo` Log

```text
Dec 14 08:22:10 node-01 sudo[3012]: operator : TTY=pts/2 ; PWD=/home/operator ; USER=root ; COMMAND=/usr/bin/systemctl status containerd
```

Common fields:

- Invoker: `operator`.
- TTY and working directory.
- Target user: `root`.
- Command executed.

Exact format varies by `sudo` version, syslog/`journald`, and config. Command logs do not automatically capture full output or child process behavior.

### 22.2. Session History Commands

```bash
last -ai
who
w
sudo -l
```

`last` reads login accounting if enabled; `who`/`w` show active sessions. Empty output does not prove zero prior logins if accounting was disabled, rotated, or expired.

### 22.3. `auditd` and `sudo`

If Linux Audit is active, query configured event types:

```bash
sudo ausearch -m USER_AUTH,USER_LOGIN,USER_START,USER_END,USER_CMD,EXECVE -ts recent -i
```

Records belonging to one audit event may span multiple lines sharing timestamp/serial IDs—correlate by event ID rather than reading single lines in isolation. Available record types depend on audit rules, PAM, `sudo` plugins, kernel, and distro.

**Missing `EXECVE` events do not prove no commands ran** if audit rules omitted `EXECVE`. Reliable command auditing requires rule design, testing, and pipeline protection.

## 23. Monitoring Accounts and Privileged Groups

Periodic inventories catch lingering privileges and unowned accounts.

### 23.1. Observation Commands

```bash
# Accounts and shells via NSS:
getent passwd

# Groups to inspect; names vary by distro:
getent group sudo
getent group wheel
getent group ssh-admins

# Details for one user:
id operator
getent passwd operator

# Current user's sudo rights:
sudo -l
```

Full user lists can be large and expose internal details. Export only required scopes to controlled storage.

### 23.2. Finding UID 0 Accounts

Linux permits multiple entries with UID 0 beyond `root`. Check for UID 0 accounts during reviews:

```bash
getent passwd | awk -F: '$3 == 0 {print $1 ":" $3 ":" $7}'
```

Do not immediately delete extra entries on sight. First verify management source, system function, and owner. Non-`root` UID 0 entries may be misconfigurations or legacy exceptions needing investigation.

### 23.3. Non-Interactive Accounts

Classify service accounts by shell, owner, process/service unit, and login requirements. `nologin`/`false` is helpful yet insufficient; also inspect SSH authorized keys, `sudoers`, group memberships, PAM, and file permissions.

### 23.4. Dormant Accounts

An account with no recent logins may be a service account or stale user. Never delete based solely on "last login." Check inventories, owners, dependencies, automation, and change processes; revoke cleanly with rollback.

## 24. Network Restrictions and SSH Brute-Force Defenses

SSH should listen only on required interfaces and be firewalled to management sources.

### 24.1. Inspecting Listeners

```bash
ss -tlnp
```

Shows listening TCP sockets within observer permissions and network namespace. Verify which addresses `sshd` binds and whether extra instances/ports exist.

### 24.2. Firewalls and Security Groups

Controls may include:

- Cloud security groups/NSGs permitting only management sources.
- Host firewalls (`nftables`/`iptables`/`firewalld`/`ufw`).
- VPNs or zero-trust access gateways.
- Bastions allowing connections only to target nodes.
- Segmentation between workload networks and management plane.

Inspect using system-native tools; never flush firewall rules or add broad allow rules while connected remotely.

### 24.3. Rate Limiting and Anti-Brute-Force Tools

Tools like Fail2ban read logs and temporarily block failing sources per rules. This is a **supplemental layer**—never a replacement for MFA, key management, firewalls, or patching. Shared NAT/egress IPs can cause IP blocks to hit valid users; account lockouts can also be abused for denial of service.

## 25. Protecting SSH Configs and High-Privilege Files

Sensitive files typically include:

- `/etc/ssh/sshd_config` and included files.
- `/etc/sudoers` and `/etc/sudoers.d/*`.
- `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/gshadow`.
- PAM stacks under `/etc/pam.d/`.
- SSH host private keys under `/etc/ssh/`.
- `authorized_keys`, user SSH configs, and CA trust files.
- SSSD/identity agent and secret provider configs.

Ensure:

- Owner/group/mode match distro and service design.
- Only approved admins may edit.
- Changes tracked via config management and audits.
- Private keys, password hashes, and recovery secrets never committed to repos.
- Backups enforce strict access; backups of sensitive files are encrypted with limited owners.
- Diffs reviewed pre-deploy with rollback plans.

### 25.1. Read-Only File Permission Check

```bash
stat -c '%A %a %U:%G %n' \
  /etc/ssh/sshd_config \
  /etc/sudoers \
  /etc/passwd \
  /etc/shadow
```

Expected paths and modes vary by distro; `/etc/shadow` must be far tighter than public account files. Never alter modes solely to match an arbitrary internet example.

## 26. Host Access vs. Kubernetes/Container Access: Avoid Confusion

Kubernetes provides multiple ways to interact with workloads. Use the right path:

| Need | Tool / Access Path | Control |
|---|---|---|
| View Pods, Deployments, Events | Kubernetes API / `kubectl get`, `describe` | Kubernetes RBAC |
| View container stdout/stderr | `kubectl logs` | `pods/log` RBAC, central logging |
| Run commands inside a container | `kubectl exec` | `pods/exec` RBAC, auditing |
| Manage kernel, kubelet, runtime | Host management/SSH or cloud/OS access | SSH, IAM, `sudo`, host audits |
| Manage VM/node lifecycle | Cloud console/API | Cloud IAM, MFA, auditing |
| Manage images/registries | Registry API/CI identity | Registry IAM, token scope, provenance |

Never put node SSH private keys inside Pods so developers can "SSH into containers." Never grant host root just to run an app command. When node debugging is needed, use platform-approved workflows scoped by node/namespace with auditing.

### 26.1. Node Root Can Affect Workloads

Host root can generally read or alter files, runtime configs, volume mounts, or processes per system controls. Thus node SSH/`sudo` policies form part of the **container security boundary**, not just generic Linux sysadmin.

### 26.2. `kubectl exec` Is Not SSH and Does Not Grant Host Root

`kubectl exec` spawns a command inside a container per runtime config and API permissions. The in-container UID may be non-root or root inside a user namespace. Those privileges do not automatically become node SSH/`sudo` rights.

## 27. Protecting Automation and Administrative Secrets

Admin credentials commonly sit inside CI/CD, config management, backups, and ops scripts—a major risk if long-lived.

### 27.1. Avoid Long-Lived Static Private Keys

Prefer:

- Identity federation or short-lived credentials.
- SSH certificates with explicit principals and expiry.
- Hardware-backed credentials for human operators.
- Secret managers with auditing and rotation.
- Dedicated automation accounts scoped by host group.
- Isolated runners/jobs receiving credentials only when needed.

### 27.2. Never Pass Secrets on Command Lines

Command lines appear in process listings, audit logs, and CI logs. Avoid passing passwords/tokens as CLI arguments. Use secret managers, file descriptors, or protected tool-native credential mechanisms.

### 27.3. Secret Hygiene for `sudo` and SSH

- Never share admin private keys.
- Never store passphrases in plaintext files.
- Never put tokens into `authorized_keys` comments or shell history.
- Never place private keys inside Docker build contexts or images.
- Rotate credentials if logs/artifacts risk containing sensitive values.
- Check backups, caches, runner workspaces, and artifact retention.

## 28. Break-Glass: Controlled Emergency Recovery

When IdPs, bastions, or MFA providers go down, ops may need direct access to recover. Design emergency mechanisms **before incidents occur**.

### 28.1. Sample Workflow

1. Requester opens an emergency incident/change specifying target host/scope.
2. Approver verifies business need and requester identity.
3. Credential is retrieved from a vault or controlled custody mechanism.
4. Access proceeds via console/serial or restricted SSH per playbook.
5. All privileged commands are captured via audit/session logging where feasible.
6. Upon completion, end the session, rotate credentials as required, and revoke temporary grants.
7. Security/platform reviews logs, host edits, and emergency actions afterward.

### 28.2. Testing Break-Glass

Rehearse periodically:

- IdP outage.
- Bastion unreachable.
- Off-hours node recovery.
- Compromised SSH key.
- Primary emergency custodian unavailable.

Never lock the sole emergency credential inside a vault that has no backup custodian or offline access path if the vault itself fails.

## 29. Monitoring and Detecting Anomalous Admin Access

Good systems log not just successful logins, but also **privilege changes and post-login actions**.

| Signal | Why Worth Investigating | Verification Source |
|---|---|---|
| Login from new source/device | Valid travel/setup or abused credential | IdP/MFA, VPN, SSH logs, asset inventory |
| Direct root login | Violates baseline if root SSH disabled | Effective `sshd` config, auth logs |
| Repeated auth failures | Scanning, client misconfig, or brute force | SSH logs, firewall, access gateway |
| New public key in `authorized_keys` | Valid grant or persistence planting | File integrity/audit, change ticket, fingerprint |
| New member in `sudo`/`wheel`/`ssh-admins` | Expanded admin blast radius | Directory audit, config management |
| Unusual `sudo` command | Host/runtime policy or data tampering | `sudo` logs, audit `EXECVE`, session logs |
| Edits to `sshd_config`, PAM, or `sudoers` | Altered auth/privilege paths | File integrity, audit, config diffs |
| Audit/log agent stopped | Potential blinding of visibility | `systemd`, host telemetry, SIEM health |
| Off-hours / no-ticket node SSH | Check against on-call and automation | Bastion, IdP, change system, node auth |
| Login after employee departure | Unrevoked residual access | HR/IdP lifecycle, host key inventory |

### 29.1. Role-Based Baselines

Not every off-hours SSH login is an attack; on-call engineers respond to pages. Correlate on-call schedules, host groups, identities, and change context to cut noise. Exceptions still need owners and expirations—never unbounded allowlists.

### 29.2. Protecting Logs

- Ship auth/`sudo`/audit logs centrally.
- Host admin accounts should not be able to edit/delete centralized log copies.
- Synchronize clocks via trusted time sources.
- Alert when log pipelines stop receiving events.
- Restrict log read access since logs contain IPs, usernames, commands, and sensitive data.
- Maintain retention and forensic evidence preservation workflows.

## 30. Incident Response When an Admin Account Is Suspected Compromised

### Step 1 — Identify Identity and Scope

- Username, UID, groups, `sudoers`, and IdP origin.
- SSH key fingerprint or certificate serial/principal.
- Bastion/client/source IP and target hosts.
- Session ID/PID/TTY and login timestamps.
- `sudo` commands, shell/session logs, and file/service edits.

### Step 2 — Restrict Ongoing Usage

Per severity and playbook:

- Disable or suspend identity at the central source.
- Revoke SSH certificates/keys and bastion entitlements.
- Remove unauthorized keys from hosts after preserving evidence.
- Trim group/`sudo` memberships.
- Terminate active sessions per approved procedure.
- Rotate any credentials potentially exposed.

Never stop at a password reset if SSH private keys, certificates, or live sessions remain valid.

### Step 3 — Preserve Evidence

Collect:

- SSH auth logs, PAM/SSSD, IdP/MFA, bastion logs.
- `sudo` logs, Linux Audit, journal, and file integrity events.
- `authorized_keys`, host key fingerprints, `sshd_config`, `sudoers` diffs.
- `systemd` service/process/network changes.
- Kubernetes audits, kubelet/runtime events, cloud IAM, secrets/registry logs.
- Image digests/releases/job IDs if CI/CD was involved.

Never paste raw private keys, tokens, or secrets into incident tickets.

### Step 4 — Determine Executed Actions

Correlate `sudo` commands, shell/session logs, audits, and file/service changes. Look for:

- Newly created accounts or added SSH keys.
- Edits to `sudoers`/PAM/`sshd`.
- Changes to container runtime or kubelet.
- Access to secrets/volumes or registry credentials.
- Edits to firewalls/networking, audit agents, or log pipelines.
- Unauthorized persistent services or cron jobs.

### Step 5 — Restore Trusted Host

If host compromise is evidenced, prefer rebuilding/reprovisioning from trusted images/baselines rather than deleting one suspicious file. Rotate related credentials, inspect co-located node workloads, verify kernel/runtime, and redeploy per standard workflow.

### Step 6 — Post-Incident Review

Document timeline, root cause, exposure window, accessed assets, revoked rights, logging gaps, and recurrence controls.

## 31. Safe Lab A — Inventorying Live SSH Configuration

> **Environment:** A Linux host/lab you are authorized to manage. Commands below are for observation only. Never edit production node configs during practice.

### 31.1. Inspect Effective Configuration

```bash
sudo sshd -t
sudo sshd -T
sudo sshd -T -C user=operator,addr=192.0.2.25,host=node01.example.internal
```

Record relevant effective values:

- `permitrootlogin`
- `pubkeyauthentication`
- `passwordauthentication`
- `kbdinteractiveauthentication`
- `authenticationmethods`
- `allowgroups`/`allowusers`
- `allowagentforwarding`
- `allowtcpforwarding`
- `x11forwarding`
- `permituserenvironment`
- `usepam`

If `sshd -t` fails, do not reload/restart. `sshd -T` reflects parsed daemon config; supply realistic `-C` context when `Match` blocks exist.

### 31.2. Check Ports/Listeners and Service

```bash
ss -tlnp
systemctl status sshd
systemctl status ssh
```

One unit name may not exist depending on distro. Never conclude SSH is stopped simply because you queried the wrong unit name.

## 32. Safe Lab B — Inventorying Accounts and `sudo` Rights

```bash
getent passwd operator
id operator
getent group ssh-admins
getent group sudo
getent group wheel

sudo -l -U operator
```

Record:

- Whether the account holds a login shell.
- Which groups grant SSH/`sudo`.
- Permitted commands and target users.
- Any `NOPASSWD`, wildcards, or unrestricted shell rights.
- Whether rights come from local files or directory services if visible.

Do not modify groups or `sudoers` during this lab. If excess privileges appear, open a ticket with owner/approver and revocation scope.

## 33. Safe Lab C — Reading SSH and `sudo` Logs

```bash
# Journal; pick the unit present on your system:
sudo journalctl -u sshd --since "30 minutes ago" --no-pager
sudo journalctl -u ssh --since "30 minutes ago" --no-pager

# Audit if subsystem and record types are configured:
sudo ausearch -m USER_AUTH,USER_LOGIN,USER_START,USER_END,USER_CMD,EXECVE -ts recent -i
```

Pick one successful login event and one `sudo` event, correlating timestamp, username, and TTY/session/PID where available. Explicitly mark missing log fields rather than guessing.

### 33.1. Lab Results Table

| Question | Evidence | Outcome |
|---|---|---|
| Does SSH allow root login? | `sshd -T` in matching context | … |
| Is password auth enabled? | Effective config | … |
| Where is MFA enforced in the flow? | PAM/IdP/access gateway | … |
| Who belongs to SSH groups? | `getent group`/IdP | … |
| Who has `sudo`? | `sudo -l`, `sudoers`/group policy | … |
| What source did latest login use? | SSH/auth logs | … |
| Which `sudo` commands ran? | `sudo`/audit logs | … |
| Are logs centralized and protected? | SIEM/agent health | … |
| Has break-glass been drilled? | Runbook/test record | … |

## 34. Safe Lab D — Controlled SSH Change Workflow in Staging

This exercise simulates a **controlled change process**, without touching production.

1. Prepare a staging host with working console/serial access.
2. Record current config and authorized SSH users.
3. Prepare a test account with key/MFA and minimal `sudo`.
4. Draft a drop-in SSH config matching org policy.
5. Run `sshd -t` and `sshd -T -C ...`.
6. Keep existing SSH session open; open a new session with the test account.
7. Verify MFA, source limits, forwarding policy, and `sudo`.
8. Verify server logs and IdP logs.
9. Rehearse console rollback in case the new session fails.
10. Document evidence and owner before submitting through change control.

Never disable root or passwords on a standalone machine before confirming new admin accounts and break-glass access work.

## 35. Scenario Analysis Table

| Scenario | Initial Assessment | What to Verify |
|---|---|---|
| Root SSH login rejected | `PermitRootLogin no` may be active | `sshd -T`, auth logs, valid `sudo` path |
| Public key rejected | Key untrusted or unsafe file permissions | Fingerprint, `authorized_keys`, `StrictModes`, account/PAM |
| Login succeeds, `sudo` denied | Authentication succeeded; `sudo` authorization absent | `sudo -l`, groups, `sudoers`, directory policy |
| Automation login fails after MFA update | Auth flow or method mismatch | `AuthenticationMethods`, PAM, certificates, expiry |
| Bastion login works, node rejects | Different network/host authz/host key | Bastion logs, node logs, `AllowGroups`, firewall |
| Host key changed | Valid rebuild or spoofing risk | Cloud instance ID, provisioning record, fingerprint |
| Service account holds an SSH key | Undesigned interactive login path may exist | Owner, purpose, shell, `sudo`, key origin, processes |
| Login succeeded, no `sudo` logs | No `sudo` executed or log pipeline gap | Session records, audit config, retention |

## 36. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Disabling root SSH removes all root privileges." | Users may still hold `sudo` or alternate admin paths; govern every privilege path. |
| "Any SSH key is safer than any password." | Keys must be protected and can be stolen; MFA/certs/endpoint security remain essential. |
| "Changing the SSH port is enough hardening." | Only cuts basic port-scan noise; never replaces MFA, firewalls, patching, or authz. |
| "One shared admin account is easier to manage." | Destroys attribution, complicates individual revocation, and expands blast radius. |
| "A bastion makes every node secure." | Bastions centralize access and are high-value assets requiring hardening and auditing too. |
| "MFA automatically means `sudo` access." | MFA authenticates; `sudoers` governs permitted commands. |
| "A service account with `nologin` carries zero risk." | Keys, groups, `sudo`, file rights, service APIs, and credentials still apply. |
| "No SSH logs means nobody logged in." | May be reading the wrong node, logging disabled, rotated out, or pipeline broken. |
| "A successful SSH login proves the user altered the host." | Requires `sudo`/audit/session evidence to show post-login actions. |
| "Locking root's password revokes all root paths." | SSH keys, `sudo`, PAM, console, and break-glass can remain open. |
| "`kubectl exec` equals node SSH." | One uses Kubernetes API access to a container; the other grants Linux host access. |
| "`NOPASSWD: ALL` is just handy for automation." | Grants broad root equivalent; restrict commands and identities tightly. |

## 37. Administrative Access Protection Acceptance Checklist

### Identity and Lifecycle

- [ ] Every operator uses an individual identity; no shared admin accounts.
- [ ] Service accounts cannot use interactive SSH without an approved use case.
- [ ] SSH/`sudo` groups are centrally managed with assigned owners.
- [ ] Grants document justification, approver, host/environment scope, and review expiration.
- [ ] Revocation procedures cover accounts, keys, certificates, groups, and active sessions.
- [ ] Break-glass credentials are vaulted, alerted on use, and periodically drilled.

### SSH and Host Trust

- [ ] SSH listens only on required management interfaces/networks.
- [ ] Root SSH logins are restricted per policy.
- [ ] Strong auth, MFA, or short-lived certificates are enforced appropriately.
- [ ] Password/keyboard-interactive settings match MFA design with no weak accidental fallbacks.
- [ ] User keys record fingerprints, owners, purposes, and rotation/revocation.
- [ ] Host keys/certificates are verified against trusted sources.
- [ ] Agent forwarding, TCP forwarding, X11, and tunnels are disabled unless needed.
- [ ] OpenSSH/PAM remain patched.

### `sudo` and Elevated Rights

- [ ] `sudoers` edited solely via `visudo` / syntax-checking tools.
- [ ] Rights scoped to least-privilege commands, arguments, and target users.
- [ ] No `NOPASSWD: ALL` or broad wildcards outside approved exceptions.
- [ ] Root account not used for routine operations.
- [ ] Any non-root UID 0 accounts inventoried and justified.
- [ ] Group memberships and `sudo` rights periodically reviewed.
- [ ] Privileged commands audited and logs protected centrally.

### Node / Container / Kubernetes

- [ ] Node SSH separated from Kubernetes API and container exec permissions.
- [ ] Developers do not need host root for routine application debugging.
- [ ] Runtime sockets, kubelet configs, `hostPath`, and secrets protected.
- [ ] CI/CD holds no long-lived static root private keys.
- [ ] Node management networks segmented.
- [ ] Telemetry detects new keys, `sudoers`/PAM/`sshd` edits, and anomalous logins.
- [ ] Playbooks cover host compromise investigation and co-located workload impact.

## 38. Sample Administrative Access Request Form

```text
ACCESS-REQUEST-ID:
Requester / identity:
Type: human / automation / break-glass
Business justification:
Target host / node pool / cluster / environment:
Start date:
Expiration or review date:
Required SSH groups:
Authentication method: MFA / SSH certificate / key
Required sudo commands:
Root shell needed? Why?
Access source: bastion / VPN / access gateway
Required logs: auth / sudo / audit / session
System owner:
Approver:
Revocation plan:
Acceptance evidence:
```

Never enter private keys, passphrases, MFA seeds, or recovery codes into request forms.

## 39. Key Terminology

- **SSH:** encrypted, authenticated remote shell protocol.
- **`sshd`:** SSH server daemon running on a host.
- **User key:** public/private key pair authenticating a user.
- **Host key:** key allowing clients to verify the SSH server.
- **`authorized_keys`:** per-account list of accepted public keys and restrictions.
- **SSH certificate:** CA-signed credential carrying principals and validity bounds.
- **SSH CA:** authority/mechanism signing user or host SSH certificates.
- **MFA:** multi-factor authentication combining independent verification factors.
- **PAM:** Linux framework integrating authentication, account, and session policies.
- **SSSD:** daemon integrating identities/groups from directory services.
- **Bastion:** intermediary host/gateway mediating administrative access.
- **`sudo`:** mechanism to run commands as another user per policy.
- **`sudoers`:** policy defining who may run which commands as which target users.
- **Break-glass:** controlled emergency access path for operational recovery.
- **Agent forwarding:** forwarding access to a client's SSH agent across remote hops.
- **Host key verification:** verifying server identity before trusting an SSH session.
- **Just-in-time access:** granting access right when needed and revoking/expiring afterward.
- **Privileged account:** elevated account such as root or `sudo`/admin.
- **Audit trail:** event sequence enabling tracing who did what, when, and where.
- **Least privilege:** granting only minimal rights, scope, and duration needed for a task.
- **Blast radius:** scope of systems/data affected if an identity is compromised.

## 40. Conclusion: Host Administration Needs Identity, Limits, and Evidence

Host protection in container environments starts by **reducing high-privilege entry points and tightly governing each remaining path**. SSH must authenticate both users and servers; accounts need owners and lifecycles; `sudo` must be scoped by task; root and break-glass paths must be guarded; and logs must tie logins to elevated actions.

Apply five core principles:

1. **Individual, unshared identities:** separate credentials per human and automation for easy revocation and auditing.
2. **Strong auth and host trust:** proper MFA/certificates, protected private keys, verified host keys.
3. **Scoped escalation:** `sudo` restricted by command, argument, target user, and time; avoid standing root shells.
4. **Controlled paths:** management networks, bastions/access gateways, firewalls, and forwarding restrictions.
5. **Verifiable and recoverable:** centralized auth/`sudo`/audit logs, drilled break-glass, credential revocation, and host rebuilds when needed.

**Core Message:** SSH opens an authenticated session; it must never equate to unconditional root access. By governing identities, keys, `sudo`, host trust, management networks, and audits as one unified control chain, DevSecOps teams protect container hosts, contain credential blast radii, and preserve safe operations during incidents.