# Logging In with SSH Keys and Managing Secure Connectivity on Alibaba Cloud ECS

> **Chapter:** ECS Virtual Machines
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Learning Context:** Building and operating applications on Alibaba Cloud, from accounts, permissions, VPC, ECS, OSS, and databases to containers, serverless, and events; practicing secure, scalable, monitored, and cost-controlled infrastructure.

An engineer needs access to a Linux ECS server to inspect a Spring Boot application, read system logs, or troubleshoot incidents. Sometimes the simplest approach seems to be opening TCP/22 to the Internet and typing the `root` password, but that creates major risks: the server is constantly scanned, passwords can leak, individual accountability is lost, and operations are disrupted when accounts change.

An **SSH key pair** authenticates using public-key cryptography, avoiding transmitting or storing user login passwords across many servers. However, **an SSH key does not automatically make a connection secure**: you still need network controls, verification of the *server's* identity via host keys, Linux user authorization, key lifecycles, RAM permissions, and operational auditing. When port 22 does not need to be opened, Alibaba Cloud also provides **Session Manager/Workbench** to administer ECS without a public IP.

This article focuses on **Linux ECS**; Windows uses RDP by default and cannot directly apply console ECS key pair operations like Linux. Examples use hypothetical IPs and names, not live authentication credentials.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **SSH user key pair**, **SSH server host key**, **key passphrase**, **ECS key pair resource**, RAM role, and security group.
2. Create or import an SSH key pair for Linux ECS, safeguard the private key, and know when binding a key requires a restart.
3. Use OpenSSH on Windows/macOS/Linux to log in with the right user, right endpoint, and verify the fingerprint.
4. Design connections using **source-restricted direct SSH**, **SSH via VPN/bastion**, or **Workbench/Session Manager without opening public SSH**.
5. Configure and verify `authorized_keys`, file permissions, `sshd_config`, SSH client `config`, and `ssh-agent` within proper scope.
6. Troubleshoot `Permission denied (publickey)`, `Connection timed out`, `Connection refused`, `Host key verification failed`, and lost keys.
7. Apply least privilege, key lifecycle management, MFA, auditing, rollback, and cost control.

## 2. What Does SSH Actually Authenticate?

SSH protects administrative sessions with encryption and authentication. There are **two independent key groups** that are frequently confused:

| Object | Where Is the Key Stored? | Purpose | Risk If Confused |
|---|---|---|---|
| **User private key** | Personal machine or secure key storage device | Proves the client is allowed to log in | Leaking the private key allows someone else to impersonate the user |
| **User public key** | `~/.ssh/authorized_keys` of target Linux account, or managed by ECS key pair | Server verifies the signature when user logs in | Accidentally deleting the public key can lock out login |
| **Server host private key** | On ECS, typically under `/etc/ssh/ssh_host_*_key` | Proves the server is the exact machine the client intends to reach | If stolen, another machine can impersonate the server |
| **Server host public key/fingerprint** | Presented by ECS to client; fingerprint viewable from a verified source | Client verifies the server, preventing man-in-the-middle | Blindly accepting a new fingerprint can connect to a spoofed host |
| **Passphrase** | Known by private key owner, or handled by key management system | Encrypts the private key at rest | Does not replace MFA or access control |

Simplified flow:

```mermaid
sequenceDiagram
    actor Dev as Engineer using OpenSSH
    participant ECS as SSHD on Linux ECS
    participant Auth as authorized_keys
    Dev->>ECS: TCP/22 + SSH handshake
    ECS-->>Dev: Server host public key
    Dev->>Dev: Compare fingerprint against trusted source
    Dev->>ECS: Propose user + user public key
    ECS->>Auth: Check if public key is authorized for user?
    Auth-->>ECS: Yes or No
    ECS->>Dev: Challenge/data to sign in SSH protocol
    Dev->>Dev: Sign using local user private key
    Dev->>ECS: Verification signature
    ECS-->>Dev: Session allowed or denied
```

During this process, **the user's private key never needs to be copied onto the ECS**. The server stores the public key, while the private key stays on the client machine. When using an SSH agent, the client asks the agent to perform signing so the SSH binary does not re-prompt for the passphrase on every connection.

**Note:** `~/.ssh/known_hosts` on the client stores server **host keys**, not user public keys. `authorized_keys` on the ECS stores **user public keys** permitted to log in, not host key fingerprints for client verification.

## 3. Three Security Boundaries Before SSH Succeeds

For an SSH session to work properly and securely, you must simultaneously evaluate **network**, **identity**, and **in-OS permissions**:

| Control | Question to Answer | Examples |
|---|---|---|
| **Network reachability** | Does the client have a route to the ECS private/public IP and SSH TCP port? | VPN, EIP, security group, NACL, host firewall |
| **Server authenticity** | Is the client certain it is talking to the right ECS? | Verify SHA256 fingerprint of the SSH host key |
| **User authentication** | Does the server accept the user public key matching the private key? | `authorized_keys`, key pair binding, `PubkeyAuthentication` |
| **OS authorization** | What can the user do after logging in? | `ecs-user` account, restricted `sudo`, file permissions |
| **Cloud authorization** | Who can change key pairs, open security groups, or start Session Manager? | RAM policy, MFA, ActionTrail |
| **Session audit** | Who connected, when, and what did they do? | `sshd`/journald, Bastionhost, Session Manager records |

A RAM user with permissions to create ECS or bind key pairs **does not automatically** get a Linux login account, and a valid private SSH key **does not grant permissions** to modify RAM/VPC/OSS. These are two separate authorization domains.

### 3.1. Why Doesn't an SSH Key Replace Restricting TCP/22?

If a security group allows `0.0.0.0/0:22`, any IPv4 address on the Internet can attempt handshakes with the SSH daemon. Even with key-based user authentication, the host still faces continuous scanning, potential `sshd` vulnerabilities, and misconfiguration risks. Therefore, prefer **closing public SSH inbound** and using Session Manager, VPN, or Bastionhost; if a lab strictly requires public SSH, allow only the exact source IP.

For IPv6, restrict `::/0` similarly; blocking IPv4 does not block the entire Internet if the ECS has a public IPv6 address.

## 4. Choosing the Right ECS Connection Method

Alibaba Cloud offers multiple ways to access ECS. Feature names and RAM permissions may vary by console version, so verify in your specific Region/account.

| Method | Needs Public IP on ECS? | Needs Inbound TCP/22 on ECS? | When to Use |
|---|---|---|---|
| **Direct OpenSSH/Xshell from Internet** | Needs public IP/EIP and routing | Yes, only from authorized sources | Specific labs/contexts requiring direct SSH |
| **OpenSSH via VPN/Express Connect** | No | Yes, from private admin CIDR | Operations team already has private connectivity into the VPC |
| **OpenSSH via Bastionhost/jump host** | Target ECS needs no public IP | Only from bastion/appropriate private source | Multiple machines, multiple operators, centralized access control |
| **Workbench over SSH** | Possibly not | Yes, from Workbench sources per connection mode | Quick browser access; verify SG and RAM permissions |
| **Workbench password-free** | Not needed | Not needed if using Session Manager; fallback may use temporary SSH key | Admin tasks without managing long-lived passwords/keys |
| **Session Manager** | **No** | **No** | Preferred choice when Cloud Assistant Agent/permissions are ready |
| **VNC from ECS console** | No | Does not rely on `sshd`/port 22 | Recovery when SSH/config/network breaks; protect with RAM and MFA |

**Session Manager** relies on Cloud Assistant and WebSocket Secure, uses RAM authentication, and requires no inbound port 22. The ECS needs a healthy running Agent and outbound access to the Cloud Assistant service. Session Manager can record sessions when recording delivery is enabled; detailed command history is not guaranteed by default unless configured.

Workbench is a browser connection tool, **not a single authentication method**: it supports SSH key, password, and password-free modes; password-free generally prefers Session Manager, falling back to temporary keys depending on version capabilities.

### 4.1. Recommended Architecture for Spring Boot Applications

```mermaid
flowchart TD
    User["Internet Clients"] --> ALB["Internet-facing ALB :443"]
    ALB --> API["ECS Spring Boot in private vSwitch\nListening only on internal API port"]
    Admin["Ops Engineer + RAM/MFA"] --> SM["ECS Session Manager\nor Bastionhost/VPN"]
    SM --> API
    API --> RDS["RDS private endpoint"]
    API --> OSS["OSS via internal endpoint + RAM role"]
    InternetSSH["Arbitrary Internet :22"] -.->|"Blocked at SG"| API
```

In this architecture, Internet clients only reach the ALB entry point and **never SSH directly** into application ECS instances. The management plane is isolated from the user data plane. When inspecting Spring Boot logs, operators go through Session Manager or an organization-managed private path.

## 5. Preparing Keys: Generating, Downloading, and Protecting Private Keys

### 5.1. Keys Created by ECS Console

For Linux ECS:

1. Open **ECS console → Network & Security → Key Pairs** (or the **Key Pairs** page per current layout) and select the right Region.
2. Click **Create Key Pair → Auto-create** and give a clear name, such as `lab-ecs-ssh-2026`.
3. Once created, the browser downloads the private key file `lab-ecs-ssh-2026.pem` to the admin machine.
4. Move the file to a secure location and restrict read permissions to the owner only; never upload it to ECS/OSS/Git/chat/tickets.
5. Record key pair name, Region, owner, purpose, and rotation date in your organization's key inventory.

Private keys generated in the ECS console must be secured immediately. **Do not assume you can re-download the private key from Alibaba Cloud at any time.** If lost, recover using a new key or backup management path; you cannot derive the private key from the public key.

Alibaba Cloud auto-created ECS key pairs are typically **RSA 2048-bit**. Modern clients/sshd may support other algorithms in OpenSSH, but **ECS key pair import only accepts types on the official supported list**; do not assume ED25519 can always be imported into the ECS console just because client OpenSSH supports it.

### 5.2. Creating a Local Key and Importing the **Public Key**

If the organization prefers keeping private key generation on client machines or HSMs, generate an RSA key locally using OpenSSH:

```bash
# Run on the admin machine, NOT on the target ECS
ssh-keygen -t rsa -b 3072 -a 64 \
  -f ~/.ssh/lab-ecs-rsa \
  -C "lab-ecs-admin-2026"
```

Enter a **strong passphrase** when prompted by `ssh-keygen`. Output:

- `~/.ssh/lab-ecs-rsa`: **private key** — never send to servers or commit to source repositories.
- `~/.ssh/lab-ecs-rsa.pub`: **public key** — can be imported into the ECS console or appended to `authorized_keys`.
- `-a 64`: increases KDF rounds for the OpenSSH private key format, making passphrase brute-forcing more expensive.

If your OpenSSH client or organization's import flow does not support this format, use a key generation method verified in Alibaba Cloud documentation; never silently weaken private key protection.

To view the fingerprint of the user **public key** (distinct from host keys):

```bash
ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub -E sha256
```

Inspect the public key content (only the public key is shared under control):

```bash
cat ~/.ssh/lab-ecs-rsa.pub
```

Go to **Key Pairs → Create Key Pair → Import Existing Public Key** and paste the public key in a supported format; never paste anything beginning with `-----BEGIN OPENSSH PRIVATE KEY-----`.

### 5.3. Key Lifecycle Thinking

Each operator should have an individual key or centralized identity management. Never share one private key file across a team. A lifecycle process should cover:

- **Owner:** who holds the key and which environments it covers.
- **Lifecycle:** create → authorize → use → review → rotate → revoke.
- **Protection:** passphrase, encrypted disk, key store, or hardware-backed keys where appropriate.
- **Rotation:** create new key, verify new login works, then remove old public key; never do the reverse.
- **Revocation:** when staff leave or a key leaks, revoke server access, cloud access, and related admin paths.
- **Backup/recovery:** back up only per organizational policy; maintain independent emergency access to avoid permanent lockout.

**Never place private SSH keys in `user-data`, Docker images, general CI/CD environments, or broadly accessible secret stores.** For ECS workloads calling OSS/RDS APIs, use an **instance RAM role** and STS rather than using SSH keys as service credentials.

## 6. Binding Key Pairs to Linux ECS

### 6.1. Creating a New Instance with a Key Pair

1. Select Region/VPC/vSwitch, Linux image, and Security Group.
2. Select logon method **Key Pair** and pick the Region-matched key pair.
3. Prefer the non-root `ecs-user` account if supported by the image/creation flow.
4. Leave port 22 closed to the Internet if using Session Manager; if practicing direct SSH, restrict source CIDR.
5. Create the instance, wait for `Running`/healthy status, and record login username and private/public IP per planned access method.

**The key pair resource must reside in the same Region as the ECS.** Verify the key pair name, account, and Region before launching. Binding keys can affect password-based SSH authentication, so confirm fallback management access beforehand.

### 6.2. Binding or Replacing a Key on an Existing Instance

In **ECS console → Instances**, select the Linux instance → **Bind Key Pair** (or Attach/Replace per UI), and select the target key.

**Critical point:** binding/replacing a key pair via the ECS console/API on a running instance **requires a restart** to take effect. Restarting interrupts Spring Boot, database connections, and active traffic; schedule maintenance, check health, prepare rollback, and snapshot when appropriate. If the instance is `Stopped`, the new key takes effect upon the next start.

- The ECS console manages **at most one bound key pair per instance** via attach/bind.
- **Binding a new key replaces the previously bound key pair** via console/API; it does not accumulate multiple public keys by default.
- The `AttachKeyPair` API can target multiple instances and **partially succeed**; HTTP 200 does not guarantee every instance succeeded. Inspect `FailCount`/`Results` and per-instance status.
- Per API documentation, attaching a key pair may **disable password login** under ECS-managed settings; ensure safe fallback access first.

To grant access to **multiple users/keys** without restarting, append public keys to the target Linux user's `authorized_keys` over an active management session rather than repeatedly overwriting keys via console bind.

### 6.3. Manually Adding a Public Key for a Dedicated User

Once you have a valid admin session via Session Manager/Workbench or SSH, an administrator can provision a key for a separate Linux user, e.g., `deploy`. On the ECS:

```bash
# Run on ECS as an authorized admin, only in authorized labs
sudo useradd -m deploy

# Create .ssh directory with proper owner and mode
sudo install -d -m 700 -o deploy -g deploy /home/deploy/.ssh

# Create authorized_keys file; preserve proper ownership
sudo install -m 600 -o deploy -g deploy /dev/null \
  /home/deploy/.ssh/authorized_keys
```

Then open the file with an appropriate editor and append the **single public key line** provided by the authorized user. Never copy private keys onto the server. Verify:

```bash
sudo chown -R deploy:deploy /home/deploy/.ssh
sudo chmod 700 /home/deploy/.ssh
sudo chmod 600 /home/deploy/.ssh/authorized_keys
sudo ls -ld /home/deploy /home/deploy/.ssh
sudo ls -l /home/deploy/.ssh/authorized_keys
```

If user `deploy` already exists or `authorized_keys` already has content, **do not run `install ... /dev/null` over the existing file**; append lines carefully so active keys are not wiped. The snippet above is only for a **brand-new** lab user. Default group names may vary if an image does not create a matching group; check `id deploy` before running `chown`.

The `/home/deploy` directory itself must also not have excessive write permissions per `sshd` StrictModes checks. Before removing an old public key, open a new session with the new key and verify it works.

## 7. Designing Network Paths for Secure SSH

### 7.1. Lab: Direct SSH Connection with Public IP

To practice direct OpenSSH, the Linux ECS has an EIP/public IP, Internet routing, and SSH daemon listening on port 22. Security Group settings:

| Field | Example Value | Explanation |
|---|---|---|
| Direction | Inbound | Allow traffic from client to ECS |
| Action | Allow | Conditional permission |
| Protocol | TCP | SSH uses TCP |
| Port range | 22/22 | Or custom SSH port if changed |
| Source | `198.51.100.24/32` | **Admin workstation's public IPv4** (documentation placeholder) |
| Destination | ECS/ENI in security group | Applies only to instances bound to this SG |

**Never use `198.51.100.24/32` literally** when configuring: it is a documentation-reserved range. Determine your admin machine's real public IP via a trusted method and enter `<YOUR_PUBLIC_IP>/32`. Behind a VPN, the source is usually the VPN egress IP, not your pre-NAT Wi-Fi IP.

Do not use inbound `0.0.0.0/0` or `::/0` just for easy testing. A connection succeeds only when Security Group, NACL, network routing, public IP, and host firewall all permit it.

### 7.2. Production: Private ECS Without EIP

For Spring Boot applications in a private vSwitch:

1. Keep application ECS instances **without public IP/EIP**.
2. Use **Session Manager** if Cloud Assistant Agent and permissions fit.
3. Or use **VPN/Express Connect** to place admin workstations on the private network and allow TCP/22 only from admin CIDRs.
4. Or use a **Bastionhost**/jump host with dedicated authentication, limiting target ECS SSH exclusively to bastion SG/IP.
5. Never automatically grant development environments SSH access to production; separate RAM identities, SGs, VPCs, and audit trails.
6. Monitor NAT egress and private routes for package updates; do not attach an EIP solely for outbound traffic.

**Workbench note:** when Workbench uses SSH, the Security Group may need to allow Workbench server IP sources per public/private mode. Workbench IP ranges vary by documentation and Region; **never create a broad `0.0.0.0/0` rule**. When using Workbench password-free via Session Manager, inbound SSH is unnecessary, though Cloud Assistant needs outbound connectivity to its service.

## 8. SSH from Client Machines: Windows, macOS, and Linux

### 8.1. Securing Private Key Files

On Linux/macOS, store the key at `~/.ssh/lab-ecs-rsa` and set permissions:

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/lab-ecs-rsa
```

If using a `.pem` key downloaded from ECS console, use the real filename such as `~/.ssh/lab-ecs-ssh-2026.pem`. On Windows 10/11, OpenSSH is built into most installations; store the private key under `C:\Users\<username>\.ssh\` and restrict NTFS ACLs so other accounts cannot read it. Do not run `chmod` in PowerShell expecting it to enforce Windows NTFS ACLs.

### 8.2. SSH with Keys from the CLI

Example from Linux/macOS or Windows PowerShell with OpenSSH:

```bash
ssh -i ~/.ssh/lab-ecs-rsa \
  -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=ask \
  ecs-user@<ECS_PUBLIC_IP>
```

- `-i`: user private key associated with the ECS/user.
- `IdentitiesOnly=yes`: prevents the client from trying every key in the agent, avoiding `Too many authentication failures`.
- `StrictHostKeyChecking=ask`: prompts to verify new host keys (rather than disabling checks).
- `ecs-user`: valid only if the image uses `ecs-user`; some images default to `root` or another user. **Prefer non-root.**
- `<ECS_PUBLIC_IP>`: replace with the real IP, used directly from the Internet only when the instance has a public IP and SG allows it.

If connecting via VPN/bastion, substitute the private IP/hostname and appropriate route. Never treat placeholder public IP `203.0.113.10` as a live service address.

On first connection, SSH displays the **server host key** fingerprint. **Type `yes` only after verifying the fingerprint via an independent trusted source**, such as ECS Instance System Logs or an approved console channel.

### 8.3. Verifying the Host Key Fingerprint

Example OpenSSH prompt:

```text
The authenticity of host '203.0.113.10' can't be established.
ED25519 key fingerprint is SHA256:... (example only)
Are you sure you want to continue connecting (yes/no/[fingerprint])?
```

To verify:

1. Open **ECS console → Instances**, select the matching Region/ID.
2. Open **Obtain Instance System Logs** and find the `BEGIN SSH HOST KEY FINGERPRINTS` section if the image logs it at boot.
3. Match **both the exact algorithm and SHA256 fingerprint** shown by the SSH client.
4. If the system does not log fingerprints, ask an operator with an **independent trusted session** to run `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256` (or the matching host key algorithm).
5. If unable to verify, **do not accept blindly**; establish a trusted verification source first.

**Distinguish:** `ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub` shows the **user key** fingerprint; `/etc/ssh/ssh_host_*.pub` shows the **server host key** fingerprint. These two values should normally differ.

When the client warns `WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!`, the instance may have been rebuilt/reimaged or an IP reassigned, **but it could also indicate a MITM attack**. Do not disable `StrictHostKeyChecking` or delete the entire `known_hosts` file reflexively. Confirm legitimate changes via console/logs and administrators; only then remove the single stale entry, e.g.:

```bash
# Run ONLY AFTER verifying the new host key via a trusted channel
ssh-keygen -R <ECS_PUBLIC_IP>
```

Do not treat `ssh-keyscan` over the same unverified network path as independent identity proof.

### 8.4. SSH Client Config to Prevent Mistakes

Create `~/.ssh/config` on Linux/macOS, or `C:\Users\<username>\.ssh\config` on Windows:

```sshconfig
Host lab-ecs
    HostName 203.0.113.10
    User ecs-user
    Port 22
    IdentityFile ~/.ssh/lab-ecs-rsa
    IdentitiesOnly yes
    StrictHostKeyChecking ask
    ForwardAgent no
```

After replacing `HostName` with the real IP/hostname, connect with:

```bash
ssh lab-ecs
```

**Never** set `StrictHostKeyChecking no` or `UserKnownHostsFile /dev/null` in config to silence warnings. `ForwardAgent no` reduces agent-hijacking risk from the remote host; enable forwarding only with a clear need and full understanding that remote root/users can access the forwarded agent socket to sign requests while the session is open.

### 8.5. `ssh-agent` and Passphrases

To avoid retyping passphrases repeatedly, use the OS SSH agent:

```bash
ssh-add ~/.ssh/lab-ecs-rsa
ssh-add -l
```

The agent caches the unlocked key in a protected local session to fulfill signing requests; **it never sends your passphrase to ECS**. Do not confuse an agent with MFA. For production keys, set cache lifetimes (`-t`) or use hardware-backed keys where compatible.

## 9. Hardening OpenSSH Configuration on ECS

Perform this only when you have a **backup admin session** and Linux edit privileges. Depending on the Linux distribution, configuration resides in `/etc/ssh/sshd_config` or drop-in files under `/etc/ssh/sshd_config.d/*.conf`; know your OS's effective precedence order.

### 9.1. Options to Understand

| Option | Effect | Guidance |
|---|---|---|
| `PubkeyAuthentication yes` | Enables SSH key auth | Enable for key-based accounts |
| `PasswordAuthentication no` | Disables password-based SSH | Only after key login and recovery are verified |
| `PermitRootLogin no` | Blocks direct root SSH logins | Use non-root + controlled `sudo` |
| `AllowUsers` or `AllowGroups` | Restricts which users/groups may SSH | Apply after confirming required users aren't locked out |
| `X11Forwarding no` | Disables X11 forwarding | Disable if no GUI apps need X11 |
| `AllowTcpForwarding no` | Blocks SSH TCP port forwarding | Disable if workloads don't need tunneling |
| `AllowAgentForwarding no` | Blocks forwarding SSH agents to the host | Reduces agent exposure surface |
| `PermitEmptyPasswords no` | Forbids empty passwords | Always keep disabled |
| `ClientAliveInterval` / `ClientAliveCountMax` | Controls idle/unresponsive sessions | Tune per operational policy |

**Illustrative baseline example**—do not copy blindly onto live instances:

```text
PubkeyAuthentication yes
PasswordAuthentication no
PermitRootLogin no
PermitEmptyPasswords no
X11Forwarding no
AllowAgentForwarding no
# Disable port forwarding only if admin tunnels are not required:
# AllowTcpForwarding no
```

Before reloading SSH, validate the full effective configuration:

```bash
# Syntax check without applying changes
sudo sshd -t

# Inspect effective values for relevant directives
sudo sshd -T | grep -E '^(pubkeyauthentication|passwordauthentication|permitrootlogin|allowagentforwarding)'
```

Once `sshd -t` succeeds, verify the service name and reload in a controlled way (`sudo systemctl reload sshd` on some distros, `sudo systemctl reload ssh` on others). **Keep your current session open**, open a **second session** using the key to verify login works before closing the original session. If the service fails to restart, use Session Manager/VNC to fix it.

Never set `PasswordAuthentication no` before confirming at least one valid key works for the target user and the recovery path actually functions.

### 9.2. Avoid Using `root` as a Daily Operational Account

On Alibaba Cloud, default Linux images may use `root` or `ecs-user` depending on image and launch settings. Use individual/role-based operational accounts to limit blast radius. Scope `sudo` only to required commands; having an SSH key for `ecs-user` should not automatically turn that user into unrestricted permanent root.

Audit `sudo` usage and login logs; shared accounts obscure accountability even if individuals use separate private keys unless identities are bound to logs.

## 10. Workbench and Session Manager: No Public Inbound SSH Required

### 10.1. Session Manager for Private ECS

**Session Manager** (Cloud Assistant) connects to ECS without a public IP or inbound TCP/22. Clients authorize via RAM permissions; the Cloud Assistant Agent inside ECS initiates an outbound WebSocket Secure connection to the service. Requirements:

1. ECS is `Running` and Cloud Assistant Agent is installed/healthy.
2. Session Manager is enabled for the account/Region per policy.
3. The RAM identity has `ecs:StartTerminalSession` on the target instance; console access may also need `ecs:DescribeCloudAssistantStatus` and `ecs:DescribeUserBusinessBehavior`.
4. Outbound Security Group/routes allow the Agent to reach the Cloud Assistant service, typically TCP/443 to the Region's internal service endpoint. Advanced SGs that deny outbound by default must explicitly add this rule.
5. Operators satisfy RAM/MFA authentication, session quotas, and audit policies.

Usage: **ECS console → Instances → select instance → Connect → Session Manager → Secret-free login** (exact labels vary by UI).

**Why is no inbound needed?** The Agent establishes the outbound connection to the service, and administrative traffic rides over that authenticated channel. Yet **it still needs networking**: the Agent requires DNS, routing, and outbound port access; an SG blocking all egress will break Session Manager.

On Linux, Session Manager typically logs in as `ecs-assist-user` with standard user privileges. Use `sudo` per policy if tasks require it. Sessions are not fully recorded by default; to audit commands, enable **Session Operation Record Delivery** or equivalent logging.

### 10.2. Workbench and Temporary Keys

Workbench supports browser SSH, passwords, and **password-free login**. Per current documentation, password-free prefers **Session Manager** where available, or falls back to a **temporary SSH key pair**. This avoids distributing long-lived key files while still requiring Agent/network/RAM checks.

Standard Workbench SSH may prompt to add Workbench IP sources to the Security Group. Before accepting automated rule prompts, inspect the **exact CIDR/port** being added; never accept `0.0.0.0/0` just to make a test work.

### 10.3. VNC: Recovery Path When SSH Breaks

VNC in the ECS console provides console-level access when `sshd` is down or the Security Group blocks TCP/22. It requires RAM permissions and associated authentication steps. Because VNC opens a privileged recovery path, restrict it to emergency responders, log usage, and revoke post-incident.

VNC does not solve losing all cloud/RAM access. Emergency access design must include RAM/MFA recovery and appropriate ECS console permissions.

### 10.4. Bastionhost for Multi-ECS Operations Teams

For organizations managing access across many systems, **Alibaba Cloud Bastionhost** provides a centralized admin gateway with per-user/asset permissions, access control, and SSH/RDP session auditing. Use Bastionhost when you need to:

- Define exactly who can connect to each ECS or server group.
- Assign individual operator accounts instead of sharing a single `root` private key.
- Audit commands/sessions for internal governance or compliance requirements.
- Lock target ECS SGs to accept SSH only from Bastionhost/private paths.

Bastionhost is a separate service with its own costs and network/IAM setup; it is **not** mandatory for small labs. For small fleets where Session Manager meets requirements, you can reduce cost and public exposure by avoiding a jump server.

## 11. RAM Permissions vs. SSH Operations

**RAM policies** govern Alibaba Cloud API actions such as creating/binding key pairs, editing Security Groups, and opening sessions; **Linux permissions** govern behavior inside the ECS. An engineer who only inspects logs should not hold permissions to delete ECS instances, attach disks, open SG `0.0.0.0/0`, or bind keys to every machine.

Example policy limiting **Session Manager access** to a specific ECS (`Describe` actions may require `Resource: "*"` per current authorization reference):

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "ecs:StartTerminalSession",
      "Resource": "acs:ecs:*:1234567890123456:instance/i-example12345"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeCloudAssistantStatus",
        "ecs:DescribeUserBusinessBehavior"
      ],
      "Resource": "*"
    }
  ]
}
```

**Replace** the placeholder Account ID/instance ID and re-check the RAM authorization reference for your current Region/API. For Session Manager, grant `ecs:ModifyCloudAssistantSettings` only to admins responsible for enabling/disabling the feature; omit it from daily operator roles once enabled.

Separately review `ecs:AttachKeyPair`/`ecs:DetachKeyPair`, `ecs:AuthorizeSecurityGroup`, `ecs:RebootInstance`, `ecs:InvokeCommand`, and `ecs:RunCommand`. An operator with Cloud Assistant command execution permissions can modify the OS without SSH, so lock those down tightly.

Do not confuse an **instance RAM role** (issuing STS credentials to workloads calling OSS/APIs) with an **SSH user key pair** (authenticating Linux logins). These are two distinct identities/permissions even though both attach to ECS.

## 12. Hands-On Lab A — SSH Key to Linux ECS with Public IP

**Objective:** Create/import a key pair, SSH from one client, prove connections from other sources are denied, and verify the host key. Practice only on lab ECS instances you are authorized to manage; never modify production SSH or Security Groups.

### 12.1. Preparation

- A running Linux ECS with a temporary lab public IP/EIP; if your environment forbids public IPs, **skip Part A and use Lab B**.
- A RAM identity with permissions to create/bind key pairs and view instances/Security Groups scoped strictly to the lab.
- OpenSSH client on your workstation; on Windows, use PowerShell/Windows Terminal.
- Security Group allowing inbound TCP/22 only from `<YOUR_PUBLIC_IP>/32`.
- Backup/snapshot or recovery plan when modifying an existing instance.
- Record Region, instance ID, real username, public IP, and key pair name, but **never record private keys or passphrases** in reports.

### 12.2. Execution

1. Generate an RSA key pair locally or create `lab-ecs-ssh-2026` in the ECS console. Never store the private key on the server.
2. Bind the key pair during ECS creation or use **Bind Key Pair** on an existing Linux instance and **restart on schedule**.
3. Verify the ECS is `Running` and healthy after restart.
4. In the SG, allow inbound TCP/22 solely from your client workstation's public IP.
5. Check the **server host key** SHA256 fingerprint via ECS Instance System Logs or an independent channel.
6. Run `ssh -i ... ecs-user@<ECS_PUBLIC_IP>` from the client (using the real username).
7. Once logged in, run `whoami`, `hostname`, `id` to confirm you reached the intended instance.
8. Log out, then test with a wrong key or unauthorized source IP per the matrix below.
9. Remove unnecessary EIPs/public rules after the lab; keep snapshots or release resources per cost policy.

### 12.3. Permission and Access Checks

```bash
# On client: block other users from reading the private key
chmod 600 ~/.ssh/lab-ecs-rsa

# View user public key fingerprint (not host fingerprint)
ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub -E sha256

# Connect and print OS identity (substitute real username/IP)
ssh -i ~/.ssh/lab-ecs-rsa -o IdentitiesOnly=yes \
  ecs-user@<ECS_PUBLIC_IP> 'whoami; hostname; id'
```

These commands are illustrative; `ecs-user` must exist on your image. Do not run against hosts you are not authorized to access.

### 12.4. ALLOW/DENY Matrix

| ID | Condition | Expected Result |
|---|---|---|
| S1 | Valid key + valid user + source IP in SG + verified host key | **ALLOW** SSH |
| S2 | Wrong key, valid user | **DENY** (`publickey`) |
| S3 | Valid key, non-existent user | **DENY** |
| S4 | Valid key, source IP not in SG | **DENY/timeout** |
| S5 | Valid key, SSH port blocked by host firewall | **DENY/timeout** |
| S6 | Server host fingerprint mismatches `known_hosts` | Client **blocks/warns**; investigate |
| S7 | User logs in, not in sudoers | SSH **ALLOW**, `sudo` command denied |
| S8 | New key bound via console but instance not restarted | New key not guaranteed active yet |
| S9 | Public key added manually with proper `authorized_keys`/permissions | Login with new key **ALLOW** once properly updated |

**Never perform a "DENY test" by disabling the sole active admin access on a production server.** For scenarios S5/S8, prepare Session Manager/VNC before making changes.

## 13. Hands-On Lab B — Managing Private ECS via Session Manager

**Objective:** Access an application server with no EIP and no inbound TCP/22 rule.

1. Create a Linux ECS in a private vSwitch/VPC with no EIP/public IP.
2. Verify the Security Group has **no inbound TCP/22 from the Internet**.
3. Verify Cloud Assistant Agent is installed and running; for restricted outbound SGs, allow Agent connectivity (DNS, TCP/443).
4. Enable Session Manager per account admin policies if not yet enabled.
5. Grant `ecs:StartTerminalSession` for the target instance plus required Describe permissions in RAM.
6. From **ECS console → Instances → Connect → Session Manager**, choose password-free login.
7. After logging in, check `whoami`, `hostname`, and inspect app runtime/logs within user permissions.
8. Enable session logging if required by your organization; verify log storage location and access permissions.
9. Verify from an Internet machine that direct TCP/22 access to the ECS fails because there is no public endpoint.
10. Clean up test sessions and review granted RAM permissions.

**Note:** Session Manager does not require a key pair to connect; the goal of Lab B is learning **secure connection management** by eliminating public SSH. Successful connection does not mean the IAM user can read everything inside the OS; check the actual OS user and `sudo` rules.

### 13.1. Lab B Record Template

```text
Region / Instance ID: [authorized lab value]
ECS network: private IP, no EIP
SG inbound TCP/22: none from Internet
Cloud Assistant Agent: Normal
RAM StartTerminalSession: Allow specific instance
Session Manager: connected
Linux user: ecs-assist-user or actual configured user
sudo access: per policy, not root by default
Session logging: enabled/disabled per policy; if enabled, destination and retention
Internet direct SSH attempt: no public route/endpoint
```

Never store RAM tokens, session URLs/WebSocket credentials, passwords, private keys, or customer-data logs in lab reports.

## 14. Layer-by-Layer SSH Troubleshooting

Always start by asking: **did the connection fail to reach the SSH daemon, or did it reach the daemon and get rejected at authentication?** Diagnosing the wrong layer leads to overly broad firewall rules or unnecessary key changes.

| Symptom | Layer | Common Causes | Verification |
|---|---|---|---|
| `Connection timed out` | Network | Missing public IP/route, blocked by SG/NACL/host firewall, client IP changed | Check VPC, public/private IP, SG source, and TCP port |
| `Connection refused` | Transport/OS | Nothing listening on port, `sshd` down, or custom port | `ss -ltnp`, service status, firewall |
| `Permission denied (publickey)` | Authentication | Wrong key, wrong user, not bound/restarted, broken `authorized_keys` | `ssh -vvv`, key fingerprint, user, server logs |
| `UNPROTECTED PRIVATE KEY FILE` | Client file permissions | Private key readable by other users | `chmod 600` or fix Windows NTFS ACL |
| `Host key verification failed` | Server identity | Host key rotated, IP reused, MITM, stale `known_hosts` | **Verify host fingerprint out-of-band** before updating |
| `Too many authentication failures` | Client/agent | Agent offering too many keys automatically | Set `IdentitiesOnly=yes` and specify `-i` |
| `No route to host` | Network | Missing VPN/route to private IP or gateway/security block | Bidirectional routes, VPC peering/CEN, check CIDRs |
| SSH succeeds, `sudo` denied | Authorization | User lacks sudo privileges | Inspect user/groups/sudoers and policy |
| Workbench timeout | Workbench/SG | SSH port closed to Workbench source IPs or sshd/firewall error | Check whether Workbench SSH or Session Manager is used |
| Session Manager fails to connect | Agent/Cloud/RAM | Agent not Normal, outbound 443/DNS blocked, feature disabled, missing RAM | Check Cloud Assistant status, RAM permissions, SG egress |
| Bound new key but cannot log in | ECS binding | Not restarted; new key pair replaced old key | Check `AttachKeyPair` status and schedule restart |
| VNC works, SSH fails | SSH/network | `sshd` config, `authorized_keys`, SG, or host firewall | Inspect files/logs locally without opening public ports |
| Connection drops mid-session | Network/session | Idle timeout, NAT/VPN, keepalive, ECS maintenance | Check logs, VPN path, keepalive settings |

### 14.1. Client Diagnostic Commands

```bash
# Show verbose SSH handshake/authentication without printing the private key
ssh -vvv -i ~/.ssh/lab-ecs-rsa -o IdentitiesOnly=yes \
  ecs-user@<ECS_PUBLIC_IP>

# On Linux/macOS, test TCP port reachability with an appropriate tool
nc -vz -w 3 <ECS_PUBLIC_IP> 22

# View user public key fingerprint
ssh-keygen -lf ~/.ssh/lab-ecs-rsa.pub -E sha256
```

### 14.2. ECS Diagnostic Commands (via Authorized Admin Channel)

```bash
# Read-only status checks; do not edit live configs without a plan
sudo systemctl status sshd
sudo ss -ltnp | grep ':22'

# If your distro names the service ssh instead of sshd:
sudo systemctl status ssh

# Validate SSH daemon syntax
sudo sshd -t

# Read logs per distro / journal configuration
sudo journalctl -u sshd -n 100 --no-pager
sudo journalctl -u ssh -n 100 --no-pager
```

`systemctl status` reporting a missing unit may simply mean a different service name. Ubuntu typically uses `ssh`, while many RHEL/Alibaba Linux systems use `sshd`. Check `/var/log/auth.log` or `/var/log/secure` if the distro writes log files instead of journald.

**Never run `chmod -R 777 ~/.ssh`** or disable `StrictModes` to "fix" key errors; that exposes authorized keys and breaks SSH security checks.

## 15. Key Rotation, Revocation, and Incident Response

### 15.1. Periodic Key Rotation or Staff Changes

Follow this rotation order:

1. Prepare a backup management path (Session Manager/VNC) and snapshot/rollback if appropriate.
2. Generate a **new key pair** with clear owner, expiration, and passphrase.
3. Add the **new public key** via the appropriate mechanism; console bind requires a restart and replaces the old bound key.
4. Verify login with the **new key in a separate session**, verifying the host fingerprint too.
5. Revoke the **old public key** from all relevant `authorized_keys`/ECS bindings.
6. Remove the old private key from authorized machines/agents/secret stores, not just one copy on a laptop.
7. Review access logs and record the change in your inventory/change log.
8. Revoke any temporary SG rules/ports or RAM permissions granted during rotation.

When managing **manual `authorized_keys`** for multiple users, delete only the exact key line being revoked; **never delete the entire file** while other valid keys remain.

### 15.2. Lost Private Key with No Signs of Compromise

You cannot reconstruct a private key from a public key. Use a fallback management path such as Session Manager/Workbench password-free, VNC, or authorized ECS permissions to install a new key, verify login, and remove the old key. When replacing via console/API, account for restart and potential password-SSH impact. Rebuilding the ECS is a last resort if infrastructure is immutable and valid backups exist.

### 15.3. Suspected Private Key Compromise

1. Trigger incident response; identify the owner, affected servers, and environments.
2. **Revoke the public key** from `authorized_keys` across all affected users/hosts; if console-managed, replace/detach the binding and apply per restart rules.
3. Temporarily tighten SSH inbound rules or block access for the affected user/device.
4. Rotate secrets/tokens the attacker could have read on ECS, especially RAM credentials, OSS secrets, and DB credentials.
5. Analyze `sshd` logs, ActionTrail, Bastionhost/session logs, and suspicious machine activity.
6. Check for persistence: unfamiliar public keys, systemd services, cron jobs, new users, outbound connections, and modified binaries.
7. Rebuild from a trusted image/backup if machine integrity is in doubt; never merely swap keys and declare the server clean.
8. Report and improve controls: eliminate shared keys, enforce MFA, Session Manager, and least privilege.

**Revoking a user public key only blocks new SSH logins**; already-open sessions or attacker-spawned processes may still be running. Assess and terminate active sessions and investigate the host before closing the incident.

## 16. Observability, Auditing, and Cost

| Tool | Observable Trail | Limits to Understand |
|---|---|---|
| **Linux sshd logs** | User, source IP, login time, auth failure reason | Does not automatically record every command run after login |
| **ActionTrail** | Admin API calls on ECS, SG, key pairs, RAM as configured | Does not capture individual SSH commands inside the OS |
| **Session Manager records** | Session content when recording/delivery is enabled | Must be enabled, with storage, read permissions, and retention configured |
| **Bastionhost** | Session/command audit and user–asset authorization per feature tier | Introduces separate configuration, permissions, and service fees |
| **CloudMonitor / Security Center** | Host metrics, anomalous behavior alerts, baseline/agents where supported | Does not replace SSH logs, forensics, and policies |
| **VPC Flow Logs** | ENI traffic metadata (when supported) | Does not log command content because SSH is encrypted |

Recommended monitoring signals:

- Unusual spikes in failed SSH authentication by time and source IP.
- Changes to key pair bindings, `authorized_keys`, SG inbound TCP/22, and OS users/sudoers.
- Off-hours logins, logins from unfamiliar sources, or logins as `root`.
- Cloud Assistant/Session Manager connectivity failures leaving no recovery path.
- Proportion of ECS instances with EIPs and public inbound SSH, tracked by prod/dev tags.
- Costs for EIPs/public bandwidth, VPN/Express Connect, Bastionhost, log storage, and snapshots.

**SSH key authentication itself carries no separate fee**, though ECS, EIP, bandwidth, VPN, Bastionhost, monitoring, and log storage may incur charges. Session Manager itself has no usage fee per current information; enabling session record delivery/storage may incur log storage charges. Check official pricing tables and Regions when budgeting.

## 17. Capstone Exercise: Operating Two Environments

**Scenario:** A development team deploys Spring Boot onto two ECS instances in a VPC: a test server with a temporary EIP and a production server with only a private IP behind an Internet-facing ALB. Engineers need to read logs, deploy services, and recover if SSH is locked out. Security requires individual identities and forbids public TCP/22 on production.

**Tasks:**

1. Diagram the two paths: **lab client → SSH key → test ECS** and **RAM/MFA → Session Manager → private prod ECS**.
2. Generate an ECS-compatible RSA SSH key, import the **public key**, and keep the private key on the admin workstation with proper passphrase and file permissions.
3. Bind the key pair to the test ECS, state when a restart is required, and verify the host fingerprint from an independent source before the first SSH login.
4. Restrict the lab SG `22/tcp` to the exact client IP; confirm inbound from another source is denied.
5. Use a non-root user and verify `sudo` is scoped strictly to required tasks; never share a `root` private key.
6. Keep the production ECS without a public IP; enable Session Manager with appropriate Cloud Assistant Agent and RAM permissions.
7. Test an `sshd_config` change in the lab: run `sshd -t` before reloading, keep the existing session open, and verify a second session before closing.
8. Document a rotation workflow: add new key → test new login → revoke old key → record change/audit.
9. Simulate `Host key verification failed`: do not immediately wipe `known_hosts`; verify fingerprints and explain the MITM risk.
10. Build a recovery decision table for lost SSH keys or a stopped `sshd` daemon.
11. Propose RAM and OS audit policies for an operator who only reads logs, preventing unauthorized SG or key pair changes.
12. Record complete test logs, error codes, and billable resources; clean up temporary EIPs/rules after the lab.

**Minimum Test Result Matrix:**

| Test | Expected |
|---|---|
| L1: Valid key + user, SG restricted to client IP | **ALLOW** |
| L2: Wrong key | **DENY** |
| L3: Source outside allowlist | **DENY** |
| L4: Unverified host fingerprint change | Client warns and aborts |
| L5: Console key replaced without restart | New key not necessarily active yet |
| L6: Session Manager to private ECS, no inbound 22 | **ALLOW** if RAM/Agent/outbound suffice |
| L7: RAM user lacks `ecs:StartTerminalSession` | **DENY** |
| L8: SSH login works, `sudo` lacks permission | **DENY** specifically on `sudo` command |
| L9: Compromised private key; revoke public key and terminate sessions | No new logins possible with old key |
| L10: Bad config breaks SSH | VNC/Session Manager recovery path works |

**Pass criteria:** clearly distinguish user keys from host keys; never upload private keys to ECS; never open SSH to the entire Internet in SGs; understand restarts during ECS key binding; verify host fingerprints; establish private or session-based management for production; and support revocation and auditing.

### Self-Check Questions

1. **Does a private key need to be uploaded to ECS for SSH login?** No. ECS only needs the user public key; the private key stays on the client.
2. **Do `known_hosts` and `authorized_keys` store the same kind of key?** No. `known_hosts` stores server host keys; `authorized_keys` stores permitted user public keys.
3. **Does binding a new key pair to a running instance in the ECS console take effect immediately?** No; ECS management requires a restart/start to apply it.
4. **Does having `ecs:StartTerminalSession` give a RAM user root inside Linux?** No. RAM permissions and OS users/sudo are separate layers.
5. **Can an ECS without a public IP still be managed?** Yes, via Session Manager/Workbench password-free or VPN/Bastionhost.
6. **Why shouldn't `StrictHostKeyChecking` be disabled?** Doing so skips server identity verification and increases MITM risk.
7. **If SSH works but `sudo` is denied, is it an SG issue?** No; that is OS authorization.
8. **If an employee's key is compromised, is deleting the private key from their laptop enough?** No. Revoke the public key on hosts, handle active sessions/secrets, and investigate.
9. **Can two key pairs be bound via the ECS console so two engineers log into one instance?** The console binds at most one managed key pair; manage multiple public keys/users manually or use a centralized identity solution.
10. **Is changing SSH port 22 to 2222 sufficient security?** No; it mostly reduces scan noise while still requiring SGs, keys, host verification, and OS hardening.

## 18. Official Alibaba Cloud Documentation

The following documents serve as references for Region/console and current version specifics; check update dates before applying to production:

1. [ECS — Instance logon credentials and key pairs](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-logon-credential-management): creating/importing, attaching/restarting, managing multiple keys, Linux users, and key pair limits.
2. [ECS — Connect to a Linux instance with OpenSSH or Xshell](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-a-linux-instance-by-using-an-ssh-key-pair): OpenSSH clients on Windows/macOS, key files, SG 22, host fingerprints.
3. [ECS — Choose a connection method](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-instance): Workbench, Session Manager, VNC, private vs. public connections.
4. [ECS — Log on using Workbench](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-a-linux-instance-by-using-a-password-or-key): password-free, SSH keys, networking, and login requirements.
5. [ECS — Session Manager overview](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-an-instance-by-using-session-manager-2/): WebSocket Secure, Cloud Assistant Agent, RAM policies, no inbound SSH.
6. [ECS — Connect with Session Manager console](https://www.alibabacloud.com/help/en/ecs/user-guide/connect-to-an-instance-by-using-session-manager-1): Agent/network/RAM prerequisites and console steps.
7. [ECS — Configure network permissions for Cloud Assistant Agent](https://www.alibabacloud.com/help/en/ecs/user-guide/configure-network-permissions-for-the-cloud-assistant-agent): outbound TCP 443/DNS and regional endpoints.
8. [ECS API — AttachKeyPair](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-attachkeypair): key replacement, password behavior, restarts, partial success, and error inspection.
9. [ECS — Troubleshoot SSH connections to Linux instances](https://www.alibabacloud.com/help/en/ecs/troubleshooting-guidelines-when-you-cannot-remotely-log-on-to-a-linux-instance-through-ssh): SG, sshd, permissions, auth logs, and host keys.
10. [ECS — Incorrect SSH permissions](https://www.alibabacloud.com/help/en/ecs/failed-to-remotely-connect-to-a-linux-instance-due-to-an-ssh-access-exception): fixing bad ownership/modes, recovery requiring backups.
11. [ECS — Operating system security](https://www.alibabacloud.com/help/en/ecs/user-guide/operating-system-security/): secure login, key pairs, Session Manager, and hardening.
12. [ECS — Bastionhost for operation auditing](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-bastion-machine-for-operation-and-maintenance-to-meet-the-requirements-of-equal-protection-2-0): centralized user–asset control, permissions, and auditing.

**Key takeaway:** secure administrative connectivity requires **authorized network sources, verified server host keys, valid user credentials, least-privilege OS permissions, and audit/revocation capability**. For production ECS instances that do not need SSH from the Internet, prefer Session Manager or controlled private connections; use direct SSH keys only when clearly necessary, backed by fingerprint verification and strict key lifecycle management.
