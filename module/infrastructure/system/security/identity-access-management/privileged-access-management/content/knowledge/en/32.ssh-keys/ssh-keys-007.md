# SSH bastion

## 1. Bastion as a control point on the administrative path

An SSH bastion is a host or cluster acting as a transit point for SSH connections to administrative systems located in restricted network zones. Instead of letting every production server accept SSH from numerous laptops, organizations centralize ingress through a managed gateway.

In Privileged Access Management, a bastion's objective does not stop at “being able to SSH into the internal network”. It must help answer: who is accessing, which resources are they permitted to reach, at what time, using which identity, and leaving what evidence. A bastion supports path control; the PAM system also needs to manage privilege lifecycles, credentials, privilege escalation, and sessions.

This lesson belongs to the **SSH and keys** chapter and focuses on designing and operating a bastion within PAM scope for administrative accounts, service accounts, and sensitive infrastructure. The configurations below are illustrative design examples for practice, not universal production configs across all operating systems.

After this lesson, learners should be able to:

- Accurately describe the SSH flow through a bastion and where each authentication occurs.
- Distinguish a TCP-forwarding bastion from a PAM gateway that terminates and re-establishes SSH sessions.
- Design least privilege across network, bastion, target host, and privilege escalation mechanisms.
- Combine a bastion with JIT, SSH certificates, vaults, and access revocation.
- Build allow/deny tests and an evidence chain supporting investigations.

## 2. Scenario: operating applications through a controlled entry point

An operations team needs to inspect a payment service on two internal servers:

| Component | Example value | Role |
|---|---|---|
| Administrative workstation | Organization-managed laptop | Runs SSH client, holds or uses personal keys |
| Bastion | `bastion-prod.example.net` | Receives administrative connections from allowed zones |
| Application host A | `10.40.12.21:22` | Resource within appops scope |
| Application host B | `10.40.12.22:22` | Resource within appops scope |
| Database host | `10.40.20.11:22` | Belongs to a different privilege group |
| Operator | `linh` | Individual identity at each layer |
| Work ticket | `CHG-2048` | Reason, scope, and approval timeframe |

The design requirement is that Linh can only go through the bastion to the two application hosts when holding valid authorization. That authorization excludes a shell on the bastion, excludes the database host, and does not automatically grant root privileges on the application hosts.

These are three separate scopes. An account may be allowed to log into the bastion yet denied at the target host. Someone who has logged into the target host may still be denied privileged operations. Never infer privileges at the next layer from success at an earlier layer.

## 3. ProxyJump flow and trust boundaries

A common way to use a bastion is OpenSSH `ProxyJump`:

```mermaid
sequenceDiagram
    participant U as Linh's SSH client
    participant B as Bastion
    participant T as Application host
    U->>B: SSH to bastion, verify host key
    U->>B: Authenticate identity on bastion
    B->>T: Open TCP to permitted address and port
    Note over U,T: SSH to target host runs inside forwarded path
    U->>T: Verify target host's host key
    U->>T: Authenticate identity on target host
    T-->>U: Working session with target account privileges
```

OpenSSH describes `-J` as connecting via SSH to a jump host and then forwarding TCP to the destination. Configuration options for the jump host must be declared separately, as command-line options normally apply to the target host. [ssh(1) documentation](https://man.openbsd.org/ssh)

In this model, there are two independent trust relationships:

1. The client trusts it is talking to the right bastion and proves authorization to use the bastion.
2. The client trusts it is talking to the right target host and proves authorization to log into the target host.

The bastion opens a network connection to the target host, yet does not thereby become a trusted subject acting on the user's behalf. The private key used to authenticate to the target host can remain on the user's administrative workstation or key protection device.

At the network layer, the target host typically sees the bastion's source address, depending on NAT and routing design. That is useful for firewalls, yet insufficient to identify Linh. Individual identity must be preserved at the authentication layer and in correlated evidence.

### 3.1. How do a forwarding bastion and a PAM proxy differ?

| Attribute | Forwarding bastion with ProxyJump | Session-terminating PAM gateway |
|---|---|---|
| Where does SSH to the target terminate? | User client and target host | Gateway and target host |
| Who authenticates to the target host? | Client using user credentials | Gateway using issued credentials or identity |
| Who verifies the target host key? | Client | Gateway |
| Can the bastion/gateway read target session contents? | No under normal forwarding | Potentially, depending on implementation |
| Terminal recording at the midpoint | Not built-in solely from ProxyJump | Can be integrated if product supports it |
| Target credentials in vault | Not automatically injected into flow | Can be retrieved or issued by the gateway |
| Core architectural decision | Keep target SSH end-to-end between client and target | Place additional trust in the gateway and session recorder |

This table analyzes two deployment models, not a feature guarantee for a specific PAM product. When evaluating products, verify actual credential paths, decryption points, and recorded data.

A diagram labeled “bastion + recording” does not prove commands on the target host are recorded. You must show which component observes the content and what evidence confirms that observation scope.

## 4. Threat modeling before writing configuration

Bastion design should start with the assets to protect and attack conditions, rather than starting with a list of SSH options.

### 4.1. Scenarios to evaluate

**Admin laptop compromised.** An attacker can use valid credentials from a legitimate network source. Restricting IP addresses alone does not address this scenario. Combine endpoint protection, MFA or MFA-gated credential issuance, short-lived privileges, and monitoring.

**A bastion account exposed.** If the bastion provides a shell, arbitrary network tools, and broad egress, that account can become a lateral movement pivot. Restricting bastion sessions and limiting destinations are two complementary layers.

**Bastion compromised with root privileges.** An attacker can alter local policy, read connection metadata, and interfere with traffic. Do not store long-lived credentials for all of production or CA signing keys on the bastion. Client-side host key checking protects an important boundary, yet does not make an already-compromised bastion safe.

**Authorized user exceeds task scope.** A session approved to inspect application status should not necessarily allow reading database backups or changing firewall rules. Target host authorization and privilege escalation must reflect business scope.

**Access expires yet old sessions persist.** A system that only stops issuing new credentials may let already-authenticated sessions keep running. Revocation must address both new session establishment and active sessions.

### 4.2. Design conditions derived from the scenario

For Linh's scenario, an example policy can include:

- Only admin workstations in controlled zones have network reachability to the bastion.
- Production bastions do not serve as shared entry points for all environments.
- Appops may only open connections to the two registered application addresses.
- Accounts using the bastion have individual identities, no shell, and no privilege escalation on the bastion.
- Target hosts continue authenticating users independently with appropriate account permissions.
- System modification privileges on targets are granted separately per task.
- Evidence is shipped to a collection system outside the operator's write permissions.

This is an example policy proposed by the lesson. Organizations must adapt it to their resources, incident workflows, and availability requirements.

## 5. Network design: enforce the path without authorizing by IP

A bastion controls access effectively only when no unmanaged direct SSH path exists to the same target hosts.

| Flow | Sample policy | Purpose |
|---|---|---|
| Admin zone → bastion TCP/22 | Allow identified sources | Limit ingress point |
| Laptop → application hosts TCP/22 directly | Deny | Enforce administrative path |
| Bastion → two application hosts TCP/22 | Allow | Serve appops scope |
| Bastion → database TCP/22 | Deny for appops path | Limit lateral movement |
| Bastion → logging system | Allow per collection design | Ship evidence |
| Bastion → essential infra services | Allow explicitly | DNS, time, updates, and identity |
| Remaining flows | Follow default-deny policy | Reduce unintended connectivity |

Check IPv4, IPv6, secondary management interfaces, peering, VPNs, security groups, and legacy firewall rules. One correct rule on a single device does not prove the entire path is locked down.

When target hosts accept SSH from the bastion, they must still verify accounts and credentials. A rule saying “if arriving from bastion IP, allow login” turns bastion control into access across every machine behind it.

Bastion egress must also be managed. When unneeded, do not grant arbitrary access to the entire internal network. At the same time, do not block identity or time services without alternatives: systems may lose the ability to authenticate, verify expirations, or ship logs right when needed for investigation.

## 6. Client configuration: keeping each layer's identity clear

The following example uses separate identities for the bastion and target hosts. Addresses, usernames, and key names are illustrative data.

```sshconfig
Host bastion-prod
    HostName bastion-prod.example.net
    User linh
    IdentityFile ~/.ssh/id_ed25519_bastion
    IdentitiesOnly yes
    ForwardAgent no
    StrictHostKeyChecking yes

Host app-prod-a
    HostName 10.40.12.21
    User linh
    IdentityFile ~/.ssh/id_ed25519_appops
    IdentitiesOnly yes
    ProxyJump bastion-prod
    ForwardAgent no
    StrictHostKeyChecking yes

Host app-prod-b
    HostName 10.40.12.22
    User linh
    IdentityFile ~/.ssh/id_ed25519_appops
    IdentitiesOnly yes
    ProxyJump bastion-prod
    ForwardAgent no
    StrictHostKeyChecking yes
```

Once host keys are verified and credentials are provisioned through the proper process:

```bash
ssh app-prod-a
```

`HostName` is the real address for the alias; `IdentityFile` and `IdentitiesOnly` specify which identity is used. `StrictHostKeyChecking yes` requires pre-prepared trust data. Place host-specific blocks before broad defaults because OpenSSH typically takes the first matching value found. [ssh_config(5) documentation](https://man.openbsd.org/ssh_config.5)

Two distinct keys help separate credential scope, yet do not automatically create authorization boundaries. Corresponding public keys must still be accepted in the right places and remain revocable. If both keys sit on one compromised laptop, separating filenames does not eliminate device-level risk.

### 6.1. Do not move private keys onto the bastion

An operational shortcut that easily emerges is logging into a bastion shell, copying a private key there, and running SSH onward. When multiple people do this, the bastion becomes an unmanaged credential store.

ProxyJump avoids storing target keys on the bastion. Do not enable agent forwarding just to make the flow work: a forwarded agent can be abused by sufficiently privileged subjects on the intermediate host to authenticate, even without extracting the private key. [ssh(1) documentation, agent forwarding](https://man.openbsd.org/ssh#A)

For organizations needing a vault to inject credentials on users' behalf, choose an appropriate integration flow. “Credentials live in a vault” and “the client can use those credentials via a bastion” are two separate designs; a vault does not automatically participate in a standard ProxyJump connection.

### 6.2. Verify servers at both layers

Operations teams should distribute host keys or host CA details over a trusted management channel. A value retrieved from the very network connection under suspicion is not identity verification evidence.

If a target host fingerprint changes after a system rebuild, reconcile with approved change records and update trust data in a controlled manner. Never handle warnings by disabling host key verification across the entire production fleet.

In a bastion cluster, decide how to identify individual nodes or service names. Host certificates can help manage identities by issued hostname, yet host key lifecycles, CA keys, and signed naming scopes must still be controlled.

## 7. Configuring a forwarding bastion with restricted targets

The example below illustrates two separated groups:

- `ssh-bastion-admin` for administering the bastion OS through a dedicated process.
- `ssh-bastion-appops` for users only forwarding to application hosts.

Linh's account in this lesson belongs to the appops group. Group memberships must be managed explicitly; avoid overlapping groups that unintentionally grant broader privileges.

```sshdconfig
# Global section of the example configuration
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication no
AllowGroups ssh-bastion-admin ssh-bastion-appops

AllowAgentForwarding no
AllowTcpForwarding no
AllowStreamLocalForwarding no
X11Forwarding no
PermitTunnel no
GatewayPorts no
LogLevel VERBOSE

# This block must sit in the proper position in the actual configuration
Match Group ssh-bastion-appops
    AllowTcpForwarding local
    PermitOpen 10.40.12.21:22 10.40.12.22:22
    MaxSessions 0
    PermitTTY no
    PermitUserRC no
```

`MaxSessions 0` blocks shells, commands, and subsystems while still permitting forwarding. `PermitOpen` restricts host:port pairs; names are not automatically resolved for matching. Use the exact IP matching the client configuration. Blocking shells alongside egress controls reinforces forwarding limits. [sshd_config(5) documentation](https://man.openbsd.org/sshd_config)

A key takeaway from the example is that appops users have no shell environment on the bastion to run other network tools. `PermitTTY no` alone is insufficient: remote command execution does not require a terminal.

The configuration above uses public keys; **it does not yet implement MFA**. If policy mandates MFA, implementation teams must add compatible authentication mechanisms or MFA-gated short-lived credential issuance and clearly define the enforcement point. Never treat a local file decryption passphrase as proof the server checked an additional factor.

`PermitOpen` is not an application-protocol inspector. This design allows TCP connections to the registered SSH ports; the target host itself must secure the service on that port and control user actions post-login.

Do not apply a blanket rule disabling all forwarding and expect ProxyJump to keep working. When tuning an SSH baseline, include permitted access paths in testing to avoid configurations that look strict yet break required functionality.

### 7.1. Managing effective configuration

Production configurations may span multiple included files and multiple `Match` blocks. Reading one snippet is insufficient to conclude effective policy.

Check syntax and effective configuration with representative parameters before deployment:

```bash
sudo /usr/sbin/sshd -t

sudo /usr/sbin/sshd -T \
  -C user=linh,addr=192.0.2.25,host=admin-ws.example.net,laddr=192.0.2.10,lport=22
```

`sshd -t` checks configuration syntax and key validity; `-T -C` inspects the configuration applied to a hypothetical connection, including `Match` blocks. The `192.0.2.0/24` addresses here are purely illustrative data. [sshd(8) documentation](https://man.openbsd.org/sshd)

Results must match intent: appops forwards only to the two targets; bastion admins use a separate administrative path; users outside the groups are rejected. Also inspect actual group memberships, configuration file write permissions, and how configuration management deploys changes.

This exercise only requires building configuration in an authorized test environment. For live operational servers, maintain a verified recovery channel before reloading and confirm a fresh connection works after changes.

## 8. Target hosts must still enforce least privilege

If the bastion works properly yet everyone logs in as `root` on target hosts, the organization still lacks individual identity and action limits. Path control cannot substitute for operational privilege control.

A design for Linh could be:

1. Log into application hosts using individual account `linh` or a traceable identity mapping.
2. Read only operational data relevant to the appops group.
3. When needing to restart a service, request specific time-bounded operational privileges.
4. Log privilege escalation events and link them to `CHG-2048`.
5. Upon finishing work, revoke privileges and check for remaining sessions.

If a product uses a shared target account managed in a vault, preserve mapping from the real person to sessions using that account. A log entry saying only “svc-admin logged in” is insufficient for accountability.

Sudo mechanisms or task runners must be evaluated by actual behavior. Permission to invoke a program capable of spawning a shell, editing arbitrary files, or loading plugins can be far broader than the command name implies. Allowing “one command” does not prove JEA if that command allows escaping to broader privileges.

Service accounts also need separate flows. Do not use Linh's account for cron jobs or deployment tools to bypass human interaction requirements. Workloads need independent identities, target scopes, credential lifecycles, and evidence; sharing a bastion path does not make the two subject types identical.

## 9. Combining JIT, certificates, and vaults

### 9.1. A time-bounded authorization workflow

The following example is a proposed design for a 30-minute task; the duration is illustrative, not a standard duration applied to every task.

| Milestone | Control action | Required evidence |
|---|---|---|
| T0 | Linh submits request for the two application hosts | Identity, resources, reason, duration |
| T1 | Authorized person or policy approves | Decision and policy version |
| T2 | System verifies conditions and issues short-lived privilege | Auth result, lease, timestamp |
| T3 | Linh connects via bastion to exact target host | Two-layer events and session correlation |
| T4 | Linh executes permitted tasks | Target logs, elevation logs, recording if any |
| T5 | Duration expires or access is revoked | Issuance stop event and session handling |
| T6 | Outcome review | Reconcile request against actual behavior |

Short-lived privileges can be enforced via certificates, temporary memberships, gateway mechanisms, or layered combinations. Specify which component checks each condition; a ticket ID in a description does not create a policy.

### 9.2. SSH certificates in a bastion flow

Certificates bind a public key to CA-signed attributes such as principals and validity windows. Organizations can use them to reduce distributing many long-lived public keys. CA signing keys are highly sensitive assets and should be protected separately from the bastion.

You can inspect an issued certificate in a practice environment:

```bash
ssh-keygen -L -f ~/.ssh/id_ed25519_appops-cert.pub
```

OpenSSH supports certificates with principals, validity periods, and key revocation lists. The command above only displays certificate fields; acceptance decisions remain with target server policy. [ssh-keygen(1) documentation](https://man.openbsd.org/ssh-keygen)

In a PAM design, check:

- Which principals are accepted for bastion accounts and target accounts?
- Are forwarding privileges and target login privileges granted under the same or different scopes?
- Who can request certificate issuance and who approves?
- How is the certificate linked to the human, device, and access request?
- What is the propagation latency of revocation policies to hosts?
- If the credential issuance service is unavailable, what operational fallback applies?

Never place CA signing keys on the bastion merely for convenient local re-issuance. An incident at the transit point could then propagate across every system trusting that CA.

### 9.3. Credential expiration and session closure are two separate things

An authentication validity window is not a timer that automatically terminates every spawned process. Test your specific stack's behavior toward open sessions, reused connections, and background tasks.

For example, Linh's authorization ends at 10:30 while the connection started at 10:20. If policy checks only at login time, the old session can keep running past 10:30. A mechanism meeting “access stops when time expires” must be able to handle live sessions and related resources.

Similarly, rotating a credential in a vault typically affects subsequent authentications; it is not proof that existing sessions were terminated. During incident response, confirm both revocation outcomes and session termination outcomes separately.

### 9.4. Role of the vault

In an architecture where target credentials are held by the system, a vault supports owner inventory, policy-based dispensing, rotation, and usage evidence retention. Components retrieving credentials from the vault need dedicated identities and access strictly to credentials needed for the task.

With pure ProxyJump, users still need a valid way to authenticate at the target host. If the objective is hiding target credentials from users, choose a design such as a gateway logging in on users' behalf or issuing appropriately scoped temporary credentials. This is an architectural decision, not a built-in bastion flag.

## 10. Evidence collection: identifying what is actually observable

In the ProxyJump model, the bastion observes the forwarded stream yet does not inherently see plaintext of the target SSH session. Accordingly, distinguish types of evidence.

| Source | Questions it can help answer | Limitations to evaluate |
|---|---|---|
| Request/approval system | Who requested access and what was approved? | Does not prove tasks were executed |
| Credential issuance service | Who received authentication capability? | Does not prove a session was opened |
| Bastion authentication logs | Who entered the admin gate and from where? | Not automatically a log of target commands |
| Network or gateway logs | Where connections went and how long they lasted? | Metadata is not operation content |
| Target authentication logs | Which account did the target accept? | May see only the bastion IP at network layer |
| Target audit and privilege escalation logs | Which activities are configured for capture? | Coverage depends on policy and tooling |
| Recording at a plaintext point | Which terminal or activity was captured? | Does not inherently cover all channels and processes |

Do not claim `LogLevel VERBOSE` produces complete evidence of forwarding targets or all operations. Inspect actual events emitted by the version and configuration in use. Where needed fields are missing, add telemetry or adjust collection design.

### 10.1. Linking person, authorization, and session

A business evidence record model could include:

```json
{
  "access_request_id": "CHG-2048",
  "subject": "linh",
  "device_id": "admin-ws-17",
  "bastion_node": "bastion-prod-a",
  "target": "10.40.12.21:22",
  "target_account": "linh",
  "credential_reference": "cert-serial-84721",
  "approved_until": "2026-11-27T10:30:00+07:00",
  "session_reference": "access-session-5832"
}
```

This is an illustrative schema for an evidence correlation system, not OpenSSH's default log format. Fields must come from trusted sources and correlate with real events; never treat client-supplied comments as decisive evidence.

The evidence chain must preserve links across the real human, issued credential, account at each layer, and target resource. Time synchronization aids correlation yet does not replace session identifiers. When multiple people connect simultaneously from the same bastion, matching solely by IP and nearby timestamps easily causes confusion.

### 10.2. Protecting evidence

Ship logs to centralized storage with separate administrative permissions. If someone with bastion admin rights can also delete the only log copy, the organization will struggle to detect post-incident tampering.

Recordings can contain sensitive data, internal paths, or accidentally printed secrets. Define who may view them, allowed purposes, retention periods, and data handling procedures. Permission to access recordings is itself sensitive and must be controlled.

If session recording is mandatory for a PAM flow, the design must specify behavior when the recorder or storage is unavailable. Never silently allow access to continue while reporting that recording requirements were met.

## 11. Hardening, availability, and emergency paths

### 11.1. Keep the bastion minimal and rebuildable

A bastion is administrative infrastructure and should run only necessary components. Avoid turning it into a build server, source-code repository host, or staging ground for arbitrary tools from many teams.

Maintain inventories of owners, patches, configurations, background services, and dependencies. Monitor policy file changes, group membership changes, unexpected keys, and bastion administrative sessions. Administering the bastion must be a separate audited privilege, not a default right of everyone permitted to use it.

Rebuild plans must cover re-issuing host identities and host key verification. Having a golden image without managing new node identities can still lead users to bypass security warnings to restore work.

### 11.2. Bastion clusters must maintain consistent policy

Multi-node clusters reduce single-host dependency while adding places to update and test. Control drift across permitted destinations, trusted keys, group rules, and log collection settings.

During node failover, users normally need to open a new connection; do not assume open SSH sessions automatically migrate to another node. Recovery designs must be tested against sudden loss of a node.

Adding a standby bastion node that accepts all sources or lacks logging creates a weaker-controlled access path. Testing must cover every node and every published entry point.

### 11.3. Break-glass must be prepared in advance

If the IdP, CA, or entire bastion fails, on-call teams need a pre-approved recovery path. This could be an out-of-band management console or an emergency mechanism suited to the infrastructure.

That path needs an owner, activation criteria, appropriate authentication, expiration, alerting, evidence, and post-use review. Associated credentials must be revoked or rotated upon completion per design.

Never use emergency measures like opening production SSH to all sources and leaving it open after the incident. Restoring access and restoring policy are two halves of the same operational task.

## 12. Layered verification practice

Execute only against authorized test resources. The goal is not merely making connections succeed, but also proving out-of-scope paths are rejected.

### 12.1. Client configuration check

```bash
ssh -G bastion-prod
ssh -G app-prod-a
```

Check values related to hostname, user, identity, proxyjump, forwardagent, and host key checking. This verifies client intent; users can alter clients, so never rely on it as the sole enforcement layer.

### 12.2. Test matrix

| Lab test | Expected outcome | Evidence |
|---|---|---|
| Linh accesses app A via bastion | Succeeds when authorization is valid | Two-layer authentication |
| Linh accesses app B via bastion | Succeeds when authorization is valid | Two-layer authentication |
| Linh requests a shell on bastion | Denied | Test output and matching logs |
| Linh requests direct command execution on bastion | Denied | Confirm no exec session |
| Linh uses appops path to reach database | Denied | Target policy and outcome |
| Laptop SSHs directly to app A | Denied at network layer | Logs or firewall rule evidence |
| User outside group accesses bastion | Denied | Auth/authorization logs |
| Credential not accepted by target host | Bastion may pass; target denies | Target host logs |
| Host key mismatches trusted data | Client halts connection | Server verification warning |
| Authorization expires | Blocks new authentication per design | Outcome and revocation event |
| Emergency revocation during active session | Behavior matches session-closure policy | Before/after session events |
| One bastion node goes down | Recovery path matches design | Recovery time and surviving node logs |

Some illustrative commands:

```bash
# Test permitted path
ssh app-prod-a 'id'

# Appops group must not get a shell on bastion
ssh bastion-prod

# Must not execute commands directly on bastion
ssh bastion-prod 'id'
```

Out-of-scope target tests must run strictly against authorized lab hosts. Never probe a production subnet to test allowlists.

When testing authorization expiration, separate two cases: a brand-new connection and an already-existing or reused connection. If re-running a command reuses an old connection, results may not reflect a new authentication attempt.

### 12.3. Acceptance criteria

The sample environment meets requirements when operations demonstrates permitted paths work, out-of-scope paths are denied, identity remains traceable across both layers, and evidence is stored in the right place.

Proving only “I can SSH to app A” is insufficient. Having every connection fail is also insufficient: that can indicate a broken system rather than a sound policy.

## 13. Troubleshooting without arbitrarily loosening privileges

| Symptom | Check direction | Avoid hasty fixes |
|---|---|---|
| Cannot reach bastion | Network source, routing, firewall, SSH service | Opening port to entire Internet |
| Bastion rejects auth | User, groups, keys, credential issuance conditions | Switching to a shared account |
| Bastion entered yet forwarding denied | Effective Match, host:port, forwarding policy | Allowing all destinations |
| Forwarding opens yet times out to target | Bastion egress, target ingress, routing, target service | Letting laptops reach production directly |
| Target rejects public key | Target account, key/cert, principal, validity | Copying private key onto bastion |
| Host key changed | Legitimate host rebuild vs. wrong destination | Disabling host key verification |
| No commands found in bastion logs | Whether observation point has plaintext or metadata only | Blaming missing logs on user error |
| Access expired yet actions continue | Old sessions, connection reuse, other remaining rights | Shortening TTL alone and calling it done |
| User allowed only on app A reaches app B | Group mappings, allowlists, target policy | Checking only one layer |
| Another node behaves more permissively | Config drift, memberships, network rules | Leaving that node out of tests |

`ssh -v` can be used in the lab to distinguish failures at the bastion layer versus the target host layer. Diagnostic output can reveal usernames, addresses, fingerprints, and topology; handle according to organizational policy before sharing.

Troubleshooting should follow the connection path: client → bastion → forwarding → target host → action. Each step needs a hypothesis and concrete evidence; avoid loosening multiple policies at once, which obscures root cause and complicates restoring original boundaries.

## 14. Analysis scenario: valid bastion yet missing evidence

An organization reports all production access “goes through PAM” because servers allow SSH only from the bastion. After an erroneous change, investigators find logs of Linh logging into the bastion, yet cannot tell who modified configuration on the application host.

Upon inspection, they discover:

- Multiple people share the `ops` account on target hosts.
- The bastion uses ProxyJump yet was documented as recording all commands.
- There is no reliable mapping between real humans and target sessions.
- Sudo privileges on target hosts are broad and standing.
- Local logs on target hosts are the sole evidence source.

The root cause is not simply a missing higher log level. The architecture substituted path evidence for identity and action evidence.

Improvements may include individual accounts or managed session mapping, task-scoped privileges, collection at appropriate observation points, and shipping logs outside administered systems. If centralized recording is mandatory, select an appropriate gateway or endpoint recorder rather than inferring that capability from the word “bastion”.

After changes, operations must rehearse a concrete task and trace backward from request, authorization decision, connection, and target account to actions. Successfully reconstructing a real scenario is more trustworthy than a diagram listing tool names.

## 15. Self-check questions

1. Why do target hosts allowing only the bastion IP still need individual authentication?
2. When using ProxyJump, who verifies the target host's host key?
3. Can a bastion fully record commands executed on a target host using only standard SSH logs?
4. Why does blocking PTY not equate to blocking all command execution on a bastion?
5. If a public key is revoked, what else must be checked regarding existing sessions?
6. How do bastion access privileges, target login privileges, and privilege escalation rights differ?
7. If target credentials must never be exposed to users, how must the architecture change?
8. Why must negative testing also be performed against standby bastion nodes?
9. Is a ticket ID inside a key comment sufficient as approval evidence?
10. If the recording system goes down, how should a recording-mandatory access flow respond?

Evaluation hint: answers should identify enforcement points and observable evidence. Phrases like “we have a firewall”, “we have a vault”, or “we have a bastion” are insufficient unless they describe what each blocks, permits, and logs.

## 16. Conclusion

An SSH bastion helps organizations centralize administrative paths and reduce direct SSH exposure. Its PAM value depends on combining it with identity, destination restrictions, least privilege, time-bounded access, and evidence captured at points with appropriate visibility.

With ProxyJump, keep the two SSH relationships clear and verify server identities at both layers. With session-terminating gateways, also evaluate credential custody, decryption points, and session recording mechanisms. In both models, verify valid access, denied access, and revocation behavior.

## References

- [OpenSSH ssh(1)](https://man.openbsd.org/ssh): `-J` flow, client options, and agent forwarding risks.
- [OpenSSH ssh_config(5)](https://man.openbsd.org/ssh_config.5): host-based configuration and client options.
- [OpenSSH sshd_config(5)](https://man.openbsd.org/sshd_config): daemon policy, Match blocks, and forwarding/session restrictions.
- [OpenSSH sshd(8)](https://man.openbsd.org/sshd): configuration test mode.
- [OpenSSH ssh-keygen(1)](https://man.openbsd.org/ssh-keygen): certificate inspection, key management, and revocation lists.

Manual pages describe the OpenSSH version shipped by the documentation provider. When deploying, reconcile manuals against the effective configuration and version in your actual environment.
