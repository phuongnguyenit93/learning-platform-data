# Protecting Administrative Resources in Zero Trust Network Access

## 1. Why Administrative Resources Must Be Protected Differently

In an enterprise, a regular employee uses a browser to open an internal web page for daily work, whereas an administrator uses **SSH**, **Remote Desktop Protocol (RDP)**, the **Kubernetes API**, **cloud consoles**, firewall management UIs, DNS, PKI, or backup systems to alter how the entire infrastructure operates. When an administrative resource is compromised, impact extends well beyond leaking one dataset: an attacker can mint privileged accounts, rewrite network policies, steal signing keys, alter routing, or disable monitoring.

**Zero Trust Network Access (ZTNA)** tackles this through a clear principle: **never grant standing trust solely because a user sits on the internal network, connected via VPN, or holds an allowlisted IP**. Every administrative request must evaluate **identity, device posture, context, exact resource entitlement, and risk signals**, enforced at a control point callers cannot bypass.

A weak traditional pattern looks like:

~~~text
Administrator --VPN--> entire management subnet
                        |-- SSH to all servers
                        |-- RDP to jump hosts
                        |-- Network device console
                        |-- Kubernetes/API endpoints
                        +-- Secrets and backup management
~~~

In that setup, the VPN secures the tunnel into the corporate network, yet post-connection **lateral reachability** stays overly broad and hard to separate from misuse. A sound ZTNA design restricts **exact person, exact device, exact window, exact target, and exact operation**, while keeping audited emergency recovery available.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify and classify **critical administrative assets** across network, cloud, and container infrastructure.
2. Explain **control plane, management plane, data plane**, and trust boundaries along administrative paths.
3. Apply the ZTNA **Policy Decision Point (PDP), Policy Enforcement Point (PEP)**, and continuous signal model.
4. Combine **phishing-resistant MFA**, device posture, conditional access, Just-in-Time access, PAM/PIM, and least privilege.
5. Architect SSH/RDP, cloud consoles, Kubernetes APIs, and network gear **without unnecessary direct Internet exposure**.
6. Separate **network reachability, authentication, authorization, approvals, and auditing**.
7. Secure non-human identities, automation pipelines, and out-of-band management channels.
8. Design **break-glass/recovery** procedures without turning emergency accounts into permanently open backdoors.
9. Build **allow/deny test suites**, session monitoring, and incident response playbooks for suspected credential/device compromise.
10. Roll out changes in phases with safe rollbacks so operations teams never lock themselves out.

This topic sits in the **Zero Trust Network Access** chapter of **SECURITY_NETWORK_SECURITY**, integrating segmentation, firewalls, VPNs, IDS/IPS, DNS, TLS/PKI, connection authentication, and cloud network security to constrain **privileged control across the management plane**.

> **Lab safety scope:** Addresses and domains in examples are synthetic; commands are explicitly labeled **read-only** or **illustrative config**. Never attempt unauthorized logins, management-port scanning, IAM/firewall edits, or MFA toggles outside explicitly authorized test systems. Remote management changes always require tested recovery paths.

## 2. Defining and Classifying Administrative Resources

**Administrative resources** include any UI, API, system, credential, or service capable of viewing or modifying infrastructure state, access policies, security settings, or high-privilege operational data.

| Category | Examples | Consequence If Privileged Access Leaks |
|---|---|---|
| **Servers / OS** | SSH, RDP, Windows Admin Center, WinRM, remote shells | Execute commands, swap binaries, steal secrets, pivot |
| **Kubernetes / containers** | `kube-apiserver`, cluster admin, kubelet, runtime sockets, GitOps | Launch privileged Pods, read Secrets, alter NetworkPolicies |
| **Cloud control plane** | AWS/Azure/GCP consoles & APIs, IAM, org policies | Expose public endpoints, alter IAM, delete logs, take snapshots |
| **Network gear** | Firewalls, routers, switches, SD-WAN, VPN concentrators, Wi-Fi controllers | Alter ACLs/routes, hijack traffic, disable inspection |
| **Identity / trust infra** | IdP, directories, SSO, MFA admin, CA/PKI, HSM/KMS | Mint rogue identities/certs, subvert authentication |
| **DNS / secrets infra** | DNS control panels, Vault/secrets managers, cert automation | Redirect traffic, leak tokens or private keys |
| **Data / backups** | DB admin, object storage admin, backup consoles, DR orchestration | Steal/alter data, destroy recovery capability |
| **Virtualization / OOB** | Hypervisor consoles, BMC/IPMI/Redfish, serial consoles | Take control below OS, reflash firmware or alter boot |
| **DevOps / observability** | CI/CD runners, deploy tokens, SIEM/EDR admin, log configs | Poison supply chain, erase forensic evidence |
| **Network / security policy** | Security groups, NSGs, transit gateways, NACLs, WAF rules | Open bypasses, permit lateral movement |

**Not all management paths live on TCP/22 or 3389.** High-impact privileges travel through web portals, REST APIs, automation tokens, and cloud **control planes**. Moving SSH ports or naming a subnet `management-private` does not protect those paths.

### 2.1. Impact-Based Tiering

A practical tiering example:

- **Tier 0 / root control:** IdP/SSO administration, CA/KMS, directory admins, root cloud orgs, secrets root stores, hypervisors/BMCs, and foundational platforms governing identity/privileges for every lower tier.
- **Tier 1 / production infrastructure:** cluster admins, firewall controllers, production databases, deployment controls, and broad security tooling.
- **Tier 2 / application operations:** single-namespace deploys, non-prod admin, scoped operational dashboards.

This is a **risk-tiering example**, not a mandatory cross-industry standard. The principle holds universally: **never let lower-trust credentials or endpoints administer higher-criticality tiers directly**.

### 2.2. Assets Carrying “Derived Privileges”

Systems without “admin” in their name can still confer **indirect administrative control**, such as:

- Repositories/pipelines able to deploy privileged IAM roles.
- Kubernetes Pods able to mount container runtime sockets and take over nodes.
- Backup tools capable of restoring or modifying critical system images.
- DNS admins capable of redirecting domains used for SSO or PKI validation.
- Cloud automation runners permitted to rewrite routes or firewalls.

Asset inventories must map **who-can-grant-rights-to-whom graphs**, not merely a list of admin URLs.

## 3. Control Plane, Management Plane, and Data Plane

| Plane | Typical Function | Examples | Controls |
|---|---|---|---|
| **Data plane** | Handles live business/application traffic | Web APIs, packet forwarding, DB queries | WAF, L7 authZ, segmentation, TLS |
| **Control plane** | Defines desired state, distributes policies/routes | Kubernetes API, cloud control APIs, SDN controllers | Strong authN, PIM, RBAC, approvals, audit |
| **Management plane** | Administers, diagnoses, patches, recovers | SSH/RDP, OOB consoles, monitoring/backup admin | ZTNA, PAM, PAW, isolation, session evidence |

These planes **overlap in practice**. A cloud console acts as both management UI and control plane; Kubernetes API is both control plane and an administrative target. Rather than arguing labels, identify **every control-bearing operation** and constrain it tightly.

### 3.1. Decision and Enforcement Access Architecture

~~~mermaid
flowchart LR
    ADM["Administrator / PAW"] --> SSO["IdP + phishing-resistant MFA"]
    ADM --> Z["ZTNA client / access portal"]
    SSO --> PDP["Policy Decision Point"]
    DEV["Device posture / EDR"] --> PDP
    JIT["JIT request / approval / risk"] --> PDP
    PDP -->|"Permit limited action / TTL"| PEP["Policy Enforcement Point"]
    Z --> PEP
    PEP -->|"Target-specific session"| T["SSH/RDP/K8s API/Cloud console"]
    T --> LOG["Audit + session telemetry"]
    PEP --> LOG
~~~

This models **logical decision flows** without implying uniform portals, agents, or policy syntax across ZTNA products. Solutions place PEPs inside app proxies, identity-aware gateways, connectors, or native cloud IAM controls.

### 3.2. What PDP and PEP Do

The **PDP** combines policy with context (identity, MFA, device posture, sensitivity, approvals, location/risk, time) to authorize or deny requests. The **PEP** enforces that decision inline on the path to the resource—permitting only approved channels/actions, monitoring activity, and terminating sessions when required.

**Policies sitting in a dashboard while SSH/RDP stays directly reachable around the PEP provide incomplete enforcement.** Lock bypasses at firewalls, private routes, identity/API policies, and host rules, then verify from non-ZTNA sources.

### 3.3. Sessions Are Never Permanent Rights

An allowed grant can constrain:

~~~text
Subject: alice-admin@example.test (example)
Device: managed privileged workstation, EDR healthy
Resource: prod-db-admin-01
Protocol: SSH
Role: diagnostics-read-only
Valid: 15 minutes
Approval: change ticket CHG-LAB-015
Session: auditable, no clipboard/file transfer unless approved
Reevaluate: posture degradation, identity revocation, expiry
~~~

This illustrates **policy intent**, not verbatim vendor syntax. Durations and re-evaluation hooks must fit risk and protocol capabilities without promising instant cutoff where transport limits apply.

## 4. ZTNA Is Not Just a Rebranded VPN

Site-to-site or remote-access VPNs typically establish a **network tunnel** into the organization. ZTNA governs **access to specific resources** based on per-session context. Both frequently **coexist** rather than replacing each other one-for-one.

| Dimension | Traditional VPN (General Pattern) | Resource-Scoped ZTNA |
|---|---|---|
| Granted scope | Often network prefixes/routes | Approved app, hostname, port, or operation |
| Device posture | Supports certs/MFA/posture if configured | Device/risk signals usually sit central to policy |
| Authentication | At tunnel setup, optionally layered later | Per-app, per-session, identity- and policy-driven |
| Reachability | Risks broad east–west network exposure | Minimizes surface by connecting only approved targets |
| Lateral movement | Higher risk when routes/ACLs run broad | Reduced when PEPs lock bypasses and policies stay narrow |
| Visibility | Tunnel flows and VPN auth events | User/device/resource verdicts + session telemetry |

**Never dismiss all VPNs as lacking MFA or exposing the whole LAN.** Hardened VPNs use certificates, MFA, and segmented firewalls. The real distinction lies in **grant model and enforcement granularity**, not product marketing labels.

### 4.1. Contrasting Two Entry Paths

~~~mermaid
flowchart TD
    A["Remote administrator"] --> VPN["VPN / corporate network"]
    VPN -. "If broad routes + weak ACLs" .-> ALL["Management subnet / many systems"]
    A --> ZTNA["Identity-aware access broker"]
    ZTNA --> ONE["Only prod-db-admin-01:SSH"]
    ZTNA -. "No broad network grant" .-> BLOCK["Other management endpoints"]
~~~

The goal is not forbidding IP routing, but **never equating VPN connectivity with administrative authorization**. Even alongside a VPN, enforce **MFA, JIT roles, firewall ACLs, target authN/authZ, and session audits**.

## 5. Authenticating Administrative Identities: Prioritize Phishing Resistance

Administrative actions must bind to **traceable individual identities** using risk-appropriate authenticators. Shared accounts (`admin`, `root`, `administrator`) erase accountability—especially when passwords pass over tickets or chat.

### 5.1. Foundational Principles

- **Individual identities:** each operator requests sessions under a personal account whose grants/roles can be cleanly revoked.
- **Phishing-resistant MFA wherever feasible:** FIDO2/WebAuthn passkeys or hardware security keys bound to exact origins resist credential replay on lookalike sites—unlike TOTP/SMS codes users might type into phishing pages.
- **SSO and identity lifecycle:** tight joiner/mover/leaver workflows locking accounts immediately on offboarding or threat signals.
- **Step-up authentication:** high-risk operations (IAM edits, key exports, backup deletions, firewall changes) require fresh verification as supported.
- **Independent recovery paths:** an IdP outage must not strand operations, yet break-glass accounts demand heavy protection.

### 5.2. Separating Login from Authorization

~~~text
IdP verifies:
  This is an active organizational admin identity.

Device checks verify:
  Workstation satisfies baseline posture at decision time.

PAM/PIM verifies:
  Operator holds temporary approval for this specific target.

Target verifies:
  Session/role permits exact commands or API calls.

Audit records:
  Who entered, under which conditions, when, and what ran.
~~~

Passing SSO **never automatically turns an engineer into a cloud owner, Kubernetes cluster-admin, or firewall admin**. ZTNA does not replace target-native **RBAC/ABAC**.

### 5.3. Securing Identity Providers Is Also Tier 0

Anyone permitted to edit auth policies, enroll MFA factors, reset credentials, or modify federation trusts at the IdP controls access to **every resource trusting that IdP**. Never let IdP administration rely on single-person unreviewed changes. Enforce separation of duties and strict audits on **MFA resets, security-key enrollment, emergency role grants, and federation edits**.

## 6. Device Posture and Privileged Access Workstations (PAW)

**Strong identity alone fails** if the admin's endpoint is compromised. Even FIDO2 MFA cannot stop malware running inside an authenticated browser or hijacking active sessions. ZTNA requires verifying **device posture** and endpoint trustworthiness.

### 6.1. Common Posture Signals

| Signal | Interpretation | Key Limitation |
|---|---|---|
| Device enrollment / certificate | Hardware belongs to managed inventory | Does not prove endpoint is malware-free |
| EDR / anti-malware health | Agent runs and reports telemetry | Agents can be bypassed, disconnected, or delayed |
| OS / patch level | Meets minimum security patch baseline | Zero-days remain possible |
| Disk encryption | Protects stored secrets if lost/stolen | Does not protect unlocked active sessions |
| Screen lock & local privileges | Limits unauthorized local use | Bypassable by active malware |
| MDM / compliance state | Device passes policy bundle checks | Compliance is only **one signal** |
| Hardware-backed keys / Secure Boot | Anchors platform keys and boot integrity | Depends on hardware/attestation support |
| Network / risk context | Unfamiliar connections, anomalies, impossible travel | Geo-IP/NAT frequently introduce noise |

**Never treat posture as absolute proof of a clean machine.** It is a bounded risk signal requiring provenance, freshness, tamper resistance, and stale-signal rules.

### 6.2. PAWs Isolate Everyday Browsing from Administration

A **Privileged Access Workstation (PAW)** is a hardened endpoint/workspace dedicated solely to privileged operations:

- Never mix untrusted web browsing or email with Tier 0 administration in the same profile/device.
- Install minimal tools, strip local admin rights, and protect secrets/clipboards per risk policy.
- Block unmanaged devices from touching BMCs, firewall admins, or production SSH.
- Enforce EDR, patching, Secure Boot, disk encryption, and peripheral restrictions.
- Isolate administrative credentials, sessions, and audit trails from routine work.

Whether physical hardware or locked-down VDI, **calling a VM a “PAW” adds zero security** if credentials are shared, device posture goes unchecked, or full Internet browsing remains open.

### 6.3. Responding When Posture Degrades

~~~mermaid
flowchart TD
    START["User requests admin session"] --> CHECK{"Valid identity/MFA and posture?"}
    CHECK -- "No" --> NO["Deny or remediation path"]
    CHECK -- "Yes" --> JIT["Check JIT entitlement/approval"]
    JIT --> PEP["Open resource-scoped session"]
    PEP --> RECHECK{"Risk/posture shift or TTL expired?"}
    RECHECK -- "Yes" --> REVOKE["Re-evaluate / revoke per technical capability"]
    RECHECK -- "No" --> MON["Monitor session"]
    MON --> RECHECK
~~~

**Revoking in a portal does not automatically drop an already-established SSH shell or RDP session.** Test actual termination hooks, credential TTLs, target logouts, network blocks, and caches on every tool.

## 7. Least Privilege, JIT, JEA, and Privilege Management

**Privileged Access Management (PAM)** governs privileged accounts, credentials, sessions, and actions. **Privileged Identity Management (PIM)** manages role activation lifecycles. **Just-in-Time (JIT)** caps *duration*; **Just Enough Administration (JEA)** caps *permitted commands/operations*.

### 7.1. Why Standing Privileges Amplify Risk

Holding `cluster-admin` or cloud IAM write rights **24/7** creates continuous risk even when rarely exercised. If a token, session, or laptop leaks overnight, attackers immediately inherit standing powers without triggering an activation workflow.

JIT replaces standing access with:

1. Admin requests access to a **specific resource/role/action**.
2. System checks identity, MFA, device posture, ticket justification, and risk.
3. Reviewer or policy approves per sensitivity and **separation of duties**.
4. Broker/PIM mints time-bounded access or session to that exact target.
5. At TTL expiry, credentials/rights revoke and evidence logs retain the trail.

### 7.2. Grant by Task Rather Than Blanket Roles

| Operational Need | Appropriate Permission | Avoid |
|---|---|---|
| Read app logs | `get/list` logs in target scope | `cluster-admin` or reading all Secrets |
| Restart one Deployment | Patch/rollout in exact namespace/workload | Cluster-wide deploy powers |
| Investigate firewall issue | Read-only config and flow logs | Global rule write rights |
| Rotate one service cert | Scoped cert/Secret renewal rights | Exporting full PKI private keys |
| Restore database | Workflow-gated backup/restore role | Permanent always-on root DBA |
| Cloud incident triage | Read-only forensic role + JIT escalation | Standing owner/admin across all accounts |

**“Read-only” does not mean harmless** when it exposes Secrets, private keys, customer records, or backup snapshots. Classify data exposure, not merely HTTP GET or role names.

### 7.3. Approvals Do Not Enforce Themselves

An approved ticket proves **process consent**; if PEPs, IAM, or targets fail to bind the session to that exact role and TTL, users can still act outside scope. Link **approval, identity, resource entitlement, enforcement, and audit** to the same session.

### 7.4. Separation of Duties for Tier 0

For instance, one engineer **proposes** an IdP trust or CA policy change, a peer **approves**, and the system grants **only the approved change role for that window**. Never allow one user to grant, self-approve, wipe audit logs, and mint persistent break-glass credentials unchecked.

## 8. Segmenting Management Networks and Stopping PEP Bypasses

ZTNA aims for **authorized targets reachable only when entitled**—never a blanket path into the whole management subnet.

### 8.1. Three Coordinated Layers

1. **Network controls:** private subnets/VLANs/VRFs, default-deny inbound, cloud SGs/NSGs, ACLs, firewalls routing management access strictly via gateways.
2. **Identity/session controls:** MFA, device posture, JIT/PAM/PIM, session brokers, short-lived credentials.
3. **Target controls:** OS/SSH/RDP hardening, local RBAC/`sudo`/JEA, IAM policies, API authZ, auditing, patching.

~~~mermaid
flowchart LR
    USER["Remote admin + PAW"] --> ZTNA["ZTNA broker / PEP"]
    ZTNA -->|":22 limited target"| LNX["Linux management host"]
    ZTNA -->|":3389 limited target"| WIN["Windows management host"]
    ZTNA -->|"API scope"| K8S["Kubernetes API"]
    NET["Untrusted user network"] -. "No direct route" .-> LNX
    NET -. "No direct route" .-> WIN
    NET -. "No direct route" .-> K8S
    FW["Cloud/on-prem firewall"] -. "Enforce source/destination" .-> ZTNA
~~~

### 8.2. Public IPs Are Unnecessary for Remote Administration

A VM needs zero public IPv4/IPv6 addresses for SSH when **ZTNA connectors, private relays, cloud session brokers, site-to-site links, or private bastions** exist. Still, “no public IP” **is not enough**: VPNs, peering, transit hubs, rogue LBs, or breached Pods in the same VPC may still reach it.

### 8.3. Source Network Is Not Identity

Allowlisting a broker's IP in a cloud SG reduces exposure, yet **that IP never proves which human logged in or whether they deserve `sudo`**. Brokers must tie sessions to individual identities while targets enforce local roles/credentials.

### 8.4. Auditing Unintended Paths

| Bypass Vector | Risk | Control |
|---|---|---|
| Public SSH/RDP on secondary NIC | Direct entry skipping broker | Inventory all NICs, public IPs, firewalls |
| VPN routes to whole management CIDR | Post-VPN lateral pivot | Destination ACLs + per-resource PEP |
| Dual-homed jump hosts | Bridging/proxying from lower-trust zones | Hardening, egress allowlists, host firewalls |
| `hostNetwork`/privileged K8s Pods | Reach node/admin APIs | Admission control, CNI/host firewalls, identity |
| Standing cloud console roles | Accessing public cloud APIs around network PEPs | Native IAM conditional access/PIM |
| Exposed BMC interfaces | Bypassing OS firewalls/hypervisors completely | Dedicated OOB VRF/VLAN, separate creds, PEP |
| Lax DR management policies | Controls applied solely to primary region | Equivalent testing across all sites |

**Enforcement must cover every real entry path**, including cloud-native APIs and recovery channels. ZTNA portal rules cannot stop leaked IAM credentials hitting public cloud APIs without native IAM conditions.

## 9. SSH: Securing Linux/Unix Administrative Shells

SSH encrypts transport and authenticates servers/clients per config. Zero Trust management adds **session-level authorization, short-lived credentials, and network segmentation**.

### 9.1. Preferred Access Chain

~~~text
Administrator on managed PAW
  -> IdP with phishing-resistant MFA
  -> JIT approval / authorized role
  -> ZTNA/PAM broker with session audit
  -> Private SSH endpoint (approved port only)
  -> OS identity / sudo policy / command restrictions
~~~

On Linux targets, brokers should connect under **least-privilege OS accounts** while `sshd` continues checking server host keys, client credentials, permissions, and logs. Short-lived SSH certificates require governing **CA signing keys, principal mappings, TTLs, revocation, and host trust**.

### 9.2. SSH Host Keys and User Keys/Certificates

| Component | What It Verifies | Risk If Missing |
|---|---|---|
| **Server host key** | Client verifies exact destination server | MITM / connecting to spoofed hosts |
| **User public key / certificate** | Server authenticates client credential | Password spraying / stolen static key reuse |
| **PAM/IdP/broker entitlement** | Account approved for target/session | Single valid key unlocks excessive hosts |
| **Sudo / JEA / OS authorization** | Permitted commands post-login | SSH login escalates straight to full root |
| **Session audit** | Who connected, when, and commands run | Zero forensic attribution, especially on shared accounts |

**Never set `StrictHostKeyChecking=no` just to silence host-key prompts.** Legitimate ZTNA paths still validate host identities and catch unexpected key changes.

### 9.3. Sample SSH Hardening Config for Review

~~~text
# REFERENCE EXAMPLE for sshd_config; DO NOT blindly apply remotely.
# Always confirm fallback admin access and rollback plans first.
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
AllowGroups ops-ssh-approved
X11Forwarding no
AllowTcpForwarding no
~~~

**Settings do not apply identically everywhere.** Enabling `PasswordAuthentication no` before working key/cert auth locks admins out; wrong `AllowGroups` locks everyone out; some approved tunnels require TCP forwarding. Test via `sshd -T` with **verified out-of-band/console recovery** before reloading `sshd`.

### 9.4. Agent Forwarding, File Transfers, and Port Forwarding

SSH supports **agent forwarding**, local/remote/dynamic port forwarding, and SCP/SFTP. Useful legitimately, yet prime vehicles to **tunnel around segmentation, exfiltrate files, or hijack forwarded agents**. Disable by default and permit strictly as scoped; enforce single commands via **forced commands, cert extensions, or broker controls**.

**A full interactive SSH shell is not “Just Enough Administration”.** With `sudo ALL=(ALL) ALL`, locking gateway ports stops nothing once logged in.

## 10. RDP/Windows and Privileged Remote Administration

RDP provides graphical remote access for Windows and similar hosts. Like SSH, RDP enforces transport encryption/auth as configured, yet **network reachability to 3389 never equals authorized administration**.

### 10.1. Coordinated Controls

- Block **direct Internet RDP**; route strictly through authenticated brokers/gateways to approved hosts.
- Validate **server TLS identity** and require Network Level Authentication (NLA) per Windows policy.
- Enforce per-user privileged accounts, gateway MFA, and step-up auth for sensitive actions.
- Restrict **clipboard, drive mapping, printers/USB, and file transfer** by data classification.
- Enforce **Windows LAPS / managed local admin**, GPOs, and JEA/PowerShell remoting delegation.
- Monitor credential delegation, session idle locks, EDR, and Windows remote-session event logs.

### 10.2. Risks of Privileged Jump Desktops

RDP onto an approved jump host often grants access to **cloud consoles, Active Directory, and firewall UIs**. This **jump path** lets users clear the initial broker properly, then **pivot elsewhere bypassing initial ZTNA policies**.

Defenses include **jump-host egress restrictions, web allowlists, application control, PAW role separation, short-lived credentials, banning persistent token caches on jump hosts, and full session logging**. Never run one shared jump server touching all Tier 0 assets for convenience.

### 10.3. Network Disconnect vs. Windows User Session

Closing a gateway socket can leave a Windows user session, Kerberos ticket, or token alive locally. Verify how **session logoffs, role revocations, token invalidations, and endpoint policies** behave—never equate closing the VPN with ending privileges.

## 11. Kubernetes API and Container Platforms

The Kubernetes API is a Tier-0/1 control plane. Sufficient rights allow **launching privileged Pods, altering Services/Ingresses/NetworkPolicies, reading Kubernetes Secrets, or editing RBAC**, opening nodes and workloads completely.

### 11.1. Threat Model

~~~mermaid
flowchart LR
    PAW["Admin workstation / CI"] --> IDP["SSO/MFA or workload identity"]
    IDP --> PEP["Authorized API entry path"]
    PEP --> APIS["Kubernetes API server"]
    APIS --> RBAC["RBAC + admission"]
    RBAC --> RES["Pods, RBAC, Secrets, networking"]
    OTHER["Unapproved network or Pod"] -. "No admin API entitlement" .-> APIS
~~~

**Standard Kubernetes NetworkPolicy filters Pod traffic via CNI; it does not lock down the Kubernetes API server or cloud-managed control planes.** Enforce **API endpoint exposure locks, IdP integration, scoped RBAC, admission policies, audit logging, and network allowlists**.

### 11.2. RBAC Works Only When Narrowly Scoped

Sample Role granting **read-only Pod metadata** in a lab namespace:

~~~yaml
# SAMPLE KUBERNETES ROLE: mutates cluster only if applied.
# Review before production; grants zero Secrets access.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: ztna-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

A Role grants **nothing** until bound by a RoleBinding:

~~~yaml
# LAB EXAMPLE: group claim must come from a verified IdP.
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observers
  namespace: ztna-lab
subjects:
  - kind: Group
    name: ztna-lab-pod-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-observer
  apiGroup: rbac.authorization.k8s.io
~~~

**Boundary:** `get/list/watch pods` omits `pods/log`, `secrets`, and `pods/exec`. Even so, **Pod metadata can leak environment info**; weigh sensitivity carefully.

### 11.3. Commonly Underestimated Kubernetes Permissions

| Kubernetes Permission | Why Dangerous |
|---|---|
| `create pods`, `patch deployments` | Can launch code under privileged service accounts/host settings if admission is weak |
| `get secrets` | Extracts credentials/keys for lateral movement |
| `create/patch rolebindings` | Grants IAM/RBAC privileges to self or peers |
| `pods/exec` | Opens shells inside live workloads with mounted secrets/data |
| `nodes/proxy`, kubelet APIs | Reaches node-level APIs/agents within granted scope |
| `impersonate` | Acts as another user/group/SA within policy scope |
| `create tokenreviews` / access reviews | Scope tightly to purpose; not admin alone, yet sensitive |

Never claim every verb automatically equals full cluster takeover—actual impact depends on **admission controllers, PodSecurity, network policies, service accounts, add-ons, and isolation**. Trace concrete escalation paths.

### 11.4. Read-Only Permission Checks

~~~bash
# Read-only on an authorized lab cluster.
kubectl config current-context
kubectl auth can-i --list -n ztna-lab
kubectl auth can-i get pods -n ztna-lab
kubectl auth can-i get secrets -n ztna-lab
kubectl get roles,rolebindings -n ztna-lab
~~~

`kubectl auth can-i` checks **Kubernetes API authorization** for the current identity. It **proves neither device compliance, MFA, network lockouts, nor PAM approvals**—verify those separately.

### 11.5. Service Accounts and Automation

Never hand a static `cluster-admin` kubeconfig to all CI pipelines. Scope **CI identities by repository, environment, and action**, bind tightly to exact namespaces/resources, enforce short token TTLs/rotation, and exclude kubeconfigs from images/artifacts. Audit `serviceAccountName`, workload identity trusts, and secret access.

## 12. Cloud Management APIs and Consoles

Cloud IAM and control-plane APIs typically live on **provider-hosted public endpoints** rather than behind private company ZTNA gateways. Complete ZTNA architectures pair gateway access with **native identity/conditional access, PIM, organization guardrails, and auditing**.

### 12.1. Essential Control Layers

| Layer | Objective | Practical Examples |
|---|---|---|
| **Federated identity** | Cloud logins backed by lifecycle-managed IdP | SSO, phishing-resistant MFA, short sessions |
| **Native IAM** | Exact resource/action permissions | Scoped roles/policies, explicit deny guardrails |
| **JIT activation** | Eliminate standing privileges | PIM/PAM workflows, approvals, TTLs |
| **Org boundaries** | Block prohibited actions even on broad roles | Provider org policies / SCPs / management groups |
| **Resource/network security** | Prevent public exposure and bypass paths | SGs/NSGs/firewalls, private endpoints, audits |
| **Detection/audit** | Visibility into control-plane mutations | Cloud audit logs, identity alerts |

### 12.2. “Read-Only” Permissions Can Still Be Sensitive

Listing VM instances leaks IPs/tags; reading snapshots or Secrets leaks live data. Separate **metadata reads, sensitive data reads, and control-plane writes**. Never hand out blanket `*ReadOnlyAccess*` assuming zero confidentiality impact.

### 12.3. High-Priority Events to Monitor

- Creating/editing service principals, access keys, trust policies, or federation configs.
- Assigning owner/administrator roles or widening org/subscription/account/project scope.
- Disabling audit logs, shortening retention, or unlocking immutable storage/backups.
- Attaching public IPs/LBs or opening `0.0.0.0/0` / `::/0` on management ports.
- Editing routes to bypass firewall/egress inspection.
- Exporting Secrets, modifying KMS/PKI admins, or sharing snapshots externally.

**A secured browser console means little if leaked API credentials call cloud APIs directly.** Cover all **human and non-human API paths** with native IAM and org guardrails.

## 13. Network Devices, Hypervisors, and Out-of-Band Systems

Routers, firewalls, switches, VPN concentrators, wireless controllers, hypervisors, and **Baseboard Management Controllers (BMCs)** reshape **physical/virtual packet paths** or host boot states. One mistake here can sever remote management or drop segmentation.

### 13.1. Management VLANs/VRFs and Out-of-Band

~~~mermaid
flowchart TD
    PAW["Managed PAW"] --> PEP["Admin broker / PAM"]
    PEP -->|"Authenticated management path"| MGMT["Dedicated management VRF/VLAN"]
    MGMT --> R["Router / firewall admin"]
    MGMT --> H["Hypervisor admin"]
    MGMT --> BMC["BMC / IPMI / Redfish"]
    PUB["Guest / Internet"] -. "Denied direct admin network" .-> MGMT
    OPS["Emergency site access"] -. "Break-glass, audited" .-> BMC
~~~

An **out-of-band (OOB)** network keeps management reachable when data planes fail, making it **extremely sensitive**. Isolate OOB from the Internet and tenant networks; lock routing, ACLs, firmware, TLS, default passwords, session logs, and physical recovery.

### 13.2. Legacy Gear and Weak Management Protocols

Older appliances sometimes rely on outdated protocols, limited TLS validation, or lack native MFA. Layer compensating controls—**hardened jump gateways, serial console servers, tight network isolation, and formal maintenance procedures**. Never expose plaintext Telnet/HTTP publicly out of legacy convenience; minimize allowed sources and maintain time-bounded risk acceptances.

### 13.3. Avoiding Locking Yourself Out of Network Gear

Editing ACLs on the very firewall carrying your ZTNA session can **cut off both management and rollback**. Before risky changes, prepare:

1. Pre-tested OOB or physical recovery channel.
2. Peer-reviewed candidate config and diff.
3. **`commit-confirmed` / timed auto-rollback** where supported by firmware.
4. Immediate allow + deny validation post-change.
5. Second engineer or peer approval on Tier-0 network edits.

**`commit-confirmed` is not universal** across vendors/firmware; verify exact device behavior rather than assuming syntax.

## 14. PKI, Secrets, DNS, and Backups: Where Privileges Cascade

### 14.1. Identity and Key Infrastructure

PKI CAs, HSM/KMS platforms, vaults, and cert automation mint credentials trusted across the network. Exporting a CA signing key or issuing arbitrary host certs collapses trust globally.

Recommended controls:

- Separate **CA administrators, certificate requesters, approvers, and key custodians**.
- Protect keys inside HSM/KMS per threat model; block raw key export.
- Gate key-policy edits, CA templates, and trust-bundle updates with JIT roles.
- Log all cert issuance/revocation and CA trust changes.
- Periodically audit **templates, wildcard certs, and private-key read rights**.
- Maintain key-compromise revocation runbooks and trust-anchor recovery.

**mTLS cannot guarantee identity** if the issuing CA or minting pipeline is compromised.

### 14.2. DNS Administration and Traffic Steering

Changing DNS for `login.example.test` or internal APIs hijacks endpoints seamlessly. DNS admin carries **routing and trust impact**: scope roles per zone/record, enforce change reviews and auditing, enable DNSSEC where suitable, and alert on sensitive records. Note DNSSEC validates DNS records where supported—**never replacing TLS cert checks or zone write locks**.

### 14.3. Backups/DR and Destruction of Evidence

Backup consoles restore, export, or wipe entire environments—making them prime targets during ransomware attacks. Enforce:

- Separation among **backup operators, restore operators, and delete/retention admins**.
- Immutable/offline/air-gapped copies where supported, retention locks, and deletion guards.
- JIT + dual-party approval for destructive operations.
- MFA/PAW access to backup consoles, audit logging, and backup job failure alerts.
- Regular isolated **restore drills** validating real RPO/RTO.

**Seeing “backup succeeded” does not prove clean recovery.** ZTNA must also guard **who can delete or corrupt recovery points**.

## 15. Machine Identities and Unattended Automation

Not all admin actions come from humans clicking browsers. Terraform, GitOps, CI/CD, config tools, security agents, and cron jobs call control APIs using **workload identities**.

### 15.1. Dangers of Long-Lived Static Tokens

An unexpired CI `Administrator` token leaked from repo secrets, runner logs, build VMs, or artifacts lets attackers call cloud/Kubernetes APIs **even while every human enforces phishing-resistant MFA**.

Goals:

- Prefer **workload identity federation or short-lived credentials** where supported.
- Scope trusts to exact project, repo, workflow, branch, environment, resource, and action.
- Separate **plan/read** from **apply/write**, and staging from production.
- Never expose production deploy credentials to unreviewed pull requests.
- Harden runners/agents, artifact stores, outbound egress, and secret mounts.
- Bind audit trails to **job ID, commit/revision, triggering actor, approval, and target**.

### 15.2. Non-Human Identities Still Follow Zero Trust Principles

| Principle | Automation Application |
|---|---|
| Distinct identity | Dedicated service principal/workload ID per pipeline privilege tier |
| Least privilege | Exact approved actions/resources; avoid `*` wildcards |
| Temporal bounds | Short-lived tokens with clean rotation/revocation |
| Context | Attested workflow, environment, branch, and runner claims where supported |
| Policy enforcement | IAM, admission, and API rules—never VPN-only assumptions |
| Audit | Provenance tracing API calls to build/job IDs and approvals |
| Recovery | Token revocation, key rotation, pipeline rollback, forensics |

### 15.3. Never Run Automation on Human Sessions

Pipelines must never embed personal admin refresh tokens or browser cookies. Offboarding the employee breaks production, and leaked tokens blur human vs. machine activity. Provision **dedicated machine identities** with explicit owners.

### 15.4. Token Federation Boundaries

OIDC federation lets cloud/Kubernetes trust CI providers or external IdPs. Lock **issuer, audience, subject filters, token lifetime, and trust conditions**—accepting every token from a broad issuer lets unapproved repos or branches assume production admin roles.

## 16. Session Monitoring, Audit Trails, and Privacy

Secure administration provides **visibility into granted privileges and executed actions**, not merely “login succeeded”.

### 16.1. Session Metadata Bundle

~~~yaml
# Synthetic illustrative record; not a specific vendor schema.
session_id: pam-lab-session-0001
time_start_utc: "2026-11-28T06:00:00Z"
human_identity: admin-lab-01
identity_assurance: phishing-resistant-mfa
device_id: paw-lab-03
device_posture: compliant-at-decision-time
resource_id: prod-linux-admin-lab
resource_protocol: ssh
granted_role: diagnostics-read-only
approval_ref: CHG-LAB-015
grant_ttl_minutes: 15
policy_revision: admin-access-v12
decision: allow
session_end_reason: pending
artifact_links:
  - restricted-session-audit-reference
~~~

Values above are **synthetic**. Fields like `device_posture` require **timestamps, trusted sources, and freshness TTLs**, never client-asserted strings. Never log passwords, bearer tokens, MFA seeds, or clipboards carrying customer data.

### 16.2. Three Log Streams That Must Correlate

| Stream | Primary Facts | What It Cannot Prove Alone |
|---|---|---|
| **IdP/MFA** | Who signed in, auth factor/method, risk alerts | What commands or roles ran on target |
| **ZTNA/PAM/PEP** | Access verdict, target, session, TTL, approval, device | Exact OS commands absent target logs |
| **Target/Cloud API** | SSH/`sudo` commands, Windows events, K8s/cloud mutations | Individual human if using a shared local account |

Correlate via **session ID, trace/request ID, target resource, actor identity, and UTC timestamps**. Where shared target accounts remain unavoidable, brokers must keep auditable **human → checked-out credential → target session** mappings while migrating toward personal accounts.

### 16.3. Benefits and Limits of Session Recording

SSH/RDP session capture aids forensics when policy/law permit, yet **misses background tasks, API tokens used outside the terminal, and bypass paths**. Recordings frequently capture passwords or secrets on screen, demanding encryption, strict RBAC, retention limits, and immutability.

### 16.4. High-Risk Alerts Worth Prioritizing

- JIT admin activations off-hours or missing valid change tickets.
- Enrolling new MFA factors/security keys on Tier-0 accounts.
- Admin logins from unmanaged devices or mid-session posture drops.
- Out-of-scope API keys/roles, federation edits, or disabled audit logs.
- SSH/RDP sessions outliving TTLs or opening unexpected port forwarding.
- Firewall, VPN, route, IdP, or PKI edits opening non-policy admin paths.
- BMC/OOB traffic from unauthorized source networks.
- Backup retention/immutability downgrades or recovery-point deletions.

**Never judge malicious intent from one standalone signal** like GeoIP or time of day; correlate context, change tickets, and target telemetry.

## 17. Break-Glass and Recovery When IdP/ZTNA Fails

For management planes, **strict deny policies with zero recovery escape hatch** risk locking engineers out during IdP, DNS, CA, or bad-policy outages. Mature Zero Trust builds **tightly controlled break-glass paths**.

### 17.1. Safer Emergency Account Design

- Reserved solely for **system recovery**, never daily work.
- Minimal account count with assigned owners, custodians, and clear activation runbooks.
- Credentials sealed in vaults, HSMs, or secure offline custody—never shared in wikis.
- **Decoupled dependencies** wherever feasible: if the IdP fails, recovery cannot depend solely on that same IdP.
- Where standard MFA fails during an outage, enforce **compensating controls**: split custody, dual-person approval, restricted source networks, session recording, and immediate alerts.
- Post-use: rotate/reseal credentials, audit every action, check for persistence, and file a postmortem.

### 17.2. Break-Glass Is Not a Permanent Bypass

~~~mermaid
flowchart TD
    OUT["IdP/ZTNA outage or lockout"] --> ACT["Invoke approved emergency workflow"]
    ACT --> VALID["Verify identity/custody outside broken path"]
    VALID --> OOB["Open exact OOB/console recovery path"]
    OOB --> FIX["Restore policy, network, or identity"]
    FIX --> CLOSE["Close emergency access + rotate"]
    CLOSE --> AUDIT["Independent audit/post-incident review"]
~~~

A break-glass account sitting reachable over Internet SSH/cloud with unmonitored static passwords is an **always-on backdoor**, not resilience.

### 17.3. Mandatory Recovery Drills

Rehearse in authorized environments:

- IdP and ZTNA broker outages;
- MFA service interruptions;
- Firewall ACL edits accidentally blocking the broker;
- Broken cloud IAM policy deployments;
- Expired/corrupted CA or trust bundles;
- Network gear needing OOB recovery during data-plane outages.

**Test actual recovery AND cleanup/closure**—never stop at checking “password still sits in vault”. Schedule drills safely without jeopardizing production availability.

## 18. Threat Modeling Administrative Paths

Administrative systems carry massive **blast radii** since a single compromised console rewrites networks, IAM, backups, and logging. Threat models must cover **operators, endpoints, credentials, transport paths, PEPs, and native APIs**.

### 18.1. Asset, Risk, and Control Matrix

| Asset / Risk | Potential Attack Path | Primary Controls | Evidence |
|---|---|---|---|
| **Cloud global admin** phished | Lookalike SSO portal, token theft | Phishing-resistant MFA, conditional access, JIT, short tokens | IdP logs, role activation events |
| **SSH server** Internet-exposed | Public IP + open SG/firewall | Private route/PEP, host key checks, short SSH certs | Effective routes, exposure scans, SSH logs |
| **RDP jump host** abused | Shared creds, clipboard/drive transfer | Broker, PAW, managed local admin, disabled redirection, recording | PAM session + Windows logs |
| **Kubernetes API** compromised | Leaked kubeconfig, broad RBAC, public endpoint | Federated identity, network locks, RBAC/admission, audits | API audits, `can-i`, endpoint settings |
| **Firewall admin** hijacked | Weak local password / legacy UI | OOB network, MFA broker, least privilege, config diffs | Config diffs, admin logs, OOB ACLs |
| **BMC/hypervisor** exposed to user LAN | Unisolated management VLAN/VRF | Dedicated OOB network + PEP, firmware hardening | Reachability checks, routes/ACLs |
| **PKI signing key** exported | Broad CA admin rights or weak vault IAM | Key custody, HSM, role separation, audits | CA/KMS audit events |
| **Backups wiped** | Standing backup-admin deletion rights | Immutable retention, JIT destructive approval | Retention locks, deletion events |
| **CI/CD service principal** leaked | Static tokens, untrusted PR runners | Federation, branch/env scopes, no prod secrets on forks | Pipeline audits, IAM trust policies |
| **ZTNA connector/PEP** bypassed | Secondary NIC, NodePort, alternate route | Network allowlists, route parity, target RBAC | Negative direct-path tests |
| **Target privileges** exceed ticket | SSH role grants `sudo` root or wildcard IAM | JEA/`sudo` limits, native IAM least privilege | Permission tests, command/API logs |
| **Device compliance drops mid-session** | Stale posture, lingering active session | Re-evaluation, TTL/revocation, EDR response | Posture timeline, termination tests |
| **Break-glass abused** | Always-open credentials, missing alerts | Custody, dual control, narrow source, immediate alerts | Emergency activation audits |
| **DNS/IdP outage** locks out ops | Single dependency on SSO/broker | Decoupled OOB recovery, HA, drilled runbooks | Recovery exercises, measured RTO |
| **Cross-site DR** loosens security | Standby lacks primary firewall/IAM parity | Policy-as-code, multi-site regression checks | Effective controls per site |

### 18.2. Attack Chain and Control Gates

~~~mermaid
flowchart TD
    ATT["Attacker / compromised endpoint"] --> CRED["Compromised credential or session"]
    CRED --> MFA{"Phishing-resistant auth / active session policy"}
    MFA -- "Deny" --> STOP["Block new session"]
    MFA -- "Pass or existing session" --> PEP{"PEP + posture + JIT"}
    PEP -- "Deny" --> STOP
    PEP -- "Permit specific target" --> TGT["Management endpoint"]
    ALT["Direct network path if present"] -. "Bypass PEP" .-> TGT
    TGT --> AUTH{"Native target authorization"}
    AUTH -- "Deny" --> STOP
    AUTH -- "Allow action" --> CTRL["Control-plane change"]
    CTRL --> LOG["Audit + detection + rollback"]
~~~

Risk remains even when one gate holds: valid sessions leak, target permissions drift, or alternate paths bypass the PEP. Evaluate **the full defense chain** across every entry point.

### 18.3. Impact-Driven Prioritization

When prioritizing hardening:

- **Impact:** how many assets break if IAM/PKI/routers/backups are tampered?
- **Exposure:** public listener, VPN-only, private PEP, or isolated OOB?
- **Credential lifetime:** how long do sessions, bearer tokens, or SSH keys survive?
- **Lateral paths:** can one breached admin target pivot into another management plane?
- **Detectability:** are logs, alert owners, and rollback steps ready?
- **Recoverability:** how does operations recover if IdP/PEP goes offline?

Never let an aggregate score mask single catastrophic gaps like **unaudited CA key export** or **Internet-exposed Tier-0 consoles**.

## 19. Read-Only Configuration Inspection

Commands below apply strictly to **authorized labs, devices, clusters, and accounts**. Never scan external IPs or unapproved ranges. Read operations can expose sensitive configs; safeguard and redact evidence when sharing.

### 19.1. Checking Listeners and Routes on Linux Labs

~~~bash
# Run solely on authorized Linux labs/servers.
# Inspects sockets/routes read-only; modifies no firewall rules.
ip -br address
ip route show
ip -6 route show
ss -lnt

# Showing owning processes requires elevated privileges when authorized.
sudo ss -lntp
~~~

Seeing SSH bound to `0.0.0.0:22` or `[::]:22` means **local interface wildcard binding**, not proof of Internet reachability. Also check **public IPs, cloud routes, SGs/NSGs/host firewalls, and upstream paths**.

### 19.2. Inspecting SSH Config Without Altering State

~~~bash
# On an authorized OpenSSH lab host.
sudo sshd -T

# View public host-key fingerprint; NEVER export private host keys.
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
~~~

`sshd -T` prints global effective defaults; `Match` blocks vary by user/host/source (`-C`). Never assume every user shares identical SSH restrictions. **Never paste `/etc/ssh/ssh_host_*_key` private keys** into tickets or logs.

### 19.3. Checking Kubernetes Identity Permissions

~~~bash
# Read-only on authorized Kubernetes lab clusters.
kubectl config current-context
kubectl auth can-i --list -n ztna-lab
kubectl auth can-i get pods -n ztna-lab
kubectl auth can-i create deployments -n ztna-lab
kubectl auth can-i get secrets -n ztna-lab
kubectl get rolebindings,roles -n ztna-lab
~~~

Never treat `kubectl auth can-i` as proof of **API network isolation, MFA, device posture, admission rules, or impersonation safety**. An account blocked from `get secrets` directly can still read secrets by deploying a Pod if admission/SA permissions stay weak.

### 19.4. Probing an Authorized SSH Lab Endpoint

~~~bash
# Target solely authorized lab hosts.
# Never enter passwords on unverified hosts.
ssh -o BatchMode=yes \
    -o ConnectTimeout=5 \
    -o StrictHostKeyChecking=yes \
    admin-readonly@ssh.lab.example.test "id"
~~~

Because this establishes a live SSH session executing `id`, it is **not purely passive network inspection**, even though `id` only reads identity. Failures can come from missing keys or `known_hosts`—**never disable host-key checking to force a test green**. Where DNS/accounts/keys are absent, rely on config and reachability analysis.

### 19.5. Read-Only Cloud Management Surface Inventory

Cloud platforms lack one portable CLI across AWS/Azure/GCP. Through authorized read-only APIs, collect:

~~~text
Cloud account/project/subscription scope
Human admin identities and group memberships
High-privilege roles and standing assignments
MFA/conditional-access status where available
Public API endpoints and IP allowlists
Public IP/host listeners for SSH/RDP/admin panels
Service principals and access key age/rotation state
Organization guardrail policies
Cloud audit logs, retention and alerting status
Emergency users and recovery paths (metadata only)
~~~

Never dump raw **access keys, client secrets, refresh tokens, or private keys** “as audit proof”—record metadata IDs, ages, owners, and audit trails.

### 19.6. Avoid Indiscriminate Network Scanning

To verify “no Internet-facing SSH/RDP”, **inventories + effective route/firewall analyses** serve as baseline proof. Bounded checks from organization-owned test hosts can validate findings—never scan broad public or partner ranges without approval. Never trust a timeout alone when targets may be shut down or routed wrongly.

## 20. Administrative Resource Protection Test Matrix

Document **source identity, device identity, target resource, protocol/action, conditions, enforcement point, and expected outcome** per test. Every DENY check needs a **positive control** and layer-specific evidence rather than relying solely on timeouts.

| Test ID | Policy to Verify | Authorized Lab Method | PASS Criteria |
|---|---|---|---|
| **INV-01** | Complete inventory of management endpoints | Reconcile cloud, SSH/RDP, OOB, K8s, network inventories | Zero unowned or unlisted endpoints |
| **INV-02** | Zero unapproved public management ports | Inspect effective routes, NICs, listeners, firewalls | Zero unintended Internet direct paths |
| **ID-01** | Admins authenticate individually | Review IdP logs and lab logins | Every human action resolves to an individual |
| **ID-02** | Phishing-resistant MFA enforced on Tier 0 | Inspect auth method claims on test logins | Factor/method satisfies policy |
| **ID-03** | Disabled/revoked accounts cannot open sessions | Test disabled lab account | Zero new sessions issued |
| **DEV-01** | Unmanaged devices blocked from admin apps | Request from unmanaged test endpoint | Denied by PDP/PEP |
| **DEV-02** | Noncompliant posture blocks sessions | Approved noncompliance simulation | PEP denies or forces remediation |
| **DEV-03** | Mid-session posture drop handled | Lab TTL/recheck drill | Re-evaluated/revoked per product capability & policy |
| **JIT-01** | Zero standing admin privileges | Check rights prior to activation | Admin mutations blocked |
| **JIT-02** | JIT scopes strictly to target/action | Activate approved role and verify | Only approved resource/action works |
| **JIT-03** | Expired JIT rights revoked | Test past lab TTL | New sessions denied; open ones follow policy |
| **JIT-04** | Requester separated from approver | Review approval workflows | Self-approval blocked where dual control applies |
| **SSH-01** | No direct-to-SSH bypass around broker | Test non-broker network path | Blocked at network controls |
| **SSH-02** | SSH host identity verified | Verify host-key fingerprint/cert | Host-key verification never bypassed |
| **SSH-03** | OS admin role narrowly scoped | Run allowed read-only vs. forbidden commands | No excessive `sudo`/shell escalation |
| **SSH-04** | Port/agent forwarding constrained | Review configs and bounded lab tunnel tests | No unauthorized lateral tunneling |
| **RDP-01** | Public direct RDP blocked | Inspect LBs/firewalls/source probes | Accessible strictly via broker/approved path |
| **RDP-02** | Session data redirection enforced | Test clipboard/drive rules in lab | Sensitive data stays inside policy bounds |
| **K8S-01** | K8s admin API restricted to authorized callers | Review RBAC + API endpoint exposure | Unapproved callers denied |
| **K8S-02** | Avoid unnecessary `cluster-admin` | Audit `kubectl auth can-i` and roles | Namespace admins cannot escalate cluster-wide |
| **CLOUD-01** | Cloud IAM admin calls require conditions | Test lab role activation without MFA | Unapproved mutations denied natively |
| **CLOUD-02** | Non-human tokens lack wildcard write | Audit service-principal trusts/actions | Strictly scoped to target pipeline/resource |
| **NET-01** | Firewall/network UI reachable only via broker | Audit ACLs/VRFs and source probes | Guests/VPN users cannot reach consoles directly |
| **OOB-01** | OOB recovery isolated from Internet | Network inventory + ACL verification | BMC/console unreachable externally |
| **PKI-01** | CA/KMS operations separated by role | Audit roles and non-export tests | Unapproved callers cannot export/edit keys |
| **BKP-01** | Destructive backup edits gated | Test policy in backup lab | Deletions/retention drops blocked lacking approvals |
| **BYPASS-01** | Secondary NICs/IPv6 do not bypass PEP | Dual-stack effective path checks | Zero unintended secondary entry paths |
| **BYPASS-02** | VPN does not open whole management CIDR | Check VPN routes/ACLs + negative probes | Reachable strictly to designated targets/ports |
| **BYPASS-03** | Jump hosts block arbitrary pivoting | Inspect jump egress policies/routes | Cannot proxy arbitrarily to privileged tiers |
| **AUD-01** | Sessions trace back to humans | Correlate IdP → PAM → target logs | Actor, session, target, and action fully traceable |
| **AUD-02** | Admins cannot trivially delete audit logs | Review separation/storage/immutability | Audit tampering blocked |
| **BRK-01** | Break-glass functions during IdP failure | Authorized recovery drill | Recovery succeeds within RTO |
| **BRK-02** | Emergency credentials resealed post-use | Check rotation, alerts, tickets | Zero lingering emergency sessions/rights |
| **DR-01** | Standby failover preserves lockdowns | Compare primary/DR policies and test | Allow/deny parity maintained; no public leak |

### 20.1. Interpreting PASS / FAIL / INCONCLUSIVE

- **PASS:** *valid requests succeed* and *invalid requests fail at the intended policy control*, documented with resource, actor, policy revision, device state, and logs.
- **FAIL:** an unauthorized management path works, privileges exceed scope/TTL, or identity attribution fails.
- **INCONCLUSIVE:** target offline, broken DNS, wrong test source, missing logs, unverified posture, or blocked by an upstream firewall **before reaching the PEP under evaluation**.

**Example:** Timing out on SSH from the Internet does not prove “ZTNA authN passed”. If an outer firewall dropped packets before the broker or `sshd` stopped, the test never evaluated **whether the ZTNA PEP rejected an unentitled caller**. Test directly against the PEP.

### 20.2. Sample Evidence Record

~~~yaml
test_id: JIT-SSH-DENY-LAB-01
environment: authorized-isolated-lab
time_utc: pending
identity: admin-lab-unapproved
device: managed-lab-workstation
target: prod-linux-admin-lab
protocol: ssh
requested_role: privileged-shell
requested_duration_minutes: 15
expected:
  no_standing_privilege: true
  without_approval: deny
  direct_network_path: deny
  target_os_privilege: not_granted
positive_control:
  identity: approved-lab-admin
  resource: same-lab-host
  action: allowed-read-only-command
  expected: allow
evidence:
  - idp-mfa-method-and-device-posture
  - jit-policy-and-decision
  - pep-session-result
  - target-authentication-log
  - network-direct-path-check
result: pending-execution
~~~

Never record passwords, bearer tokens, MFA seeds, private keys, or customer payloads in test logs. This is an **intended template**, not executed evidence.

## 21. Case Study 1 — Legitimate VPN Yet Exposed Firewall Administration

### 21.1. Hypothetical Context

An enterprise gives engineers remote VPN access with MFA. Once inside the tunnel, firewall rules route the entire VPN subnet to the whole **management VLAN** across SSH, HTTPS, and RDP. Engineers also share one local firewall admin account and a monitoring host.

During an authorized drill, an unhealthy laptop (failing posture) still reaches the firewall admin UI over VPN because **VPN policy checked auth only at tunnel connect**, while management lacked per-resource broker policies.

**This scenario does not argue VPNs/MFA are inherently weak.** The flaw was overly broad **post-VPN routing and privileges**.

### 21.2. Risk Path

~~~mermaid
flowchart LR
    LAP["VPN-connected laptop"] --> VPN["VPN authenticated"]
    VPN --> CIDR["Full management subnet route"]
    CIDR --> FW["Firewall admin UI"]
    CIDR --> BMC["BMC console"]
    CIDR --> SSH["Linux admin SSH"]
    PAM["No resource JIT/target audit"] -. "Management gap" .-> CIDR
~~~

### 21.3. Gaps and Controls Needed

| Gap | Impact | Control |
|---|---|---|
| VPN routes to whole VLAN | Exposes lateral reach across assets | Firewall ACLs solely from broker to target |
| Standing admin roles | Compromised accounts modify configs immediately | JIT roles + approvals + timeouts |
| Shared local admin account | Eliminates individual accountability | Personal accounts or PAM credential mapping |
| Missing device posture checks | Compromised laptops keep admin power | Managed PAW + conditional access |
| Missing device audit logs | Obscures policy tampering | Config audit, central logs, session IDs |
| BMC sharing VLAN with SSH | VPN clients reach below-OS consoles | Dedicated OOB segmentation |

### 21.4. Migration Steps

1. Inventory every management-VLAN asset, cloud/VPN/peering path, and user.
2. Tier Tier 0/1/2 systems, separating VLANs/VRFs/OOB by risk.
3. Deploy resource-specific PEP/brokers alongside native endpoint RBAC.
4. Retire shared local accounts via PIM/PAM and MFA/PAW.
5. Lock firewalls strictly to designated broker → target ports, blocking direct VPN subnets.
6. Verify independent out-of-band console recovery with rollback before cutting over.
7. Canary with a subset of admins/devices, measuring latency/SLOs and testing negative paths.
8. Revoke old access, delete leftover direct routes, and monitor session/ACL telemetry.

### 21.5. Before/After Matrix

| Flow | Before (Hypothetical) | After (Target to Verify) |
|---|---|---|
| Approved PAW → broker → firewall admin | Reachable | ALLOW with MFA + JIT + audit |
| Direct VPN user → firewall admin | Reachable | DENY |
| Unmanaged laptop → broker | Unchecked posture | DENY / remediation |
| Approved admin → out-of-scope BMC | Reachable | DENY |
| Emergency OOB recovery | Untested | AVAILABLE under break-glass controls |

**Lesson:** Tunnel authentication matters, yet **never authorizes every destination beyond the tunnel**. ZTNA shields management planes only with **per-resource enforcement and closed bypasses**.

## 22. Case Study 2 — Humans Locked Down While CI Holds Cloud Admin Tokens

### 22.1. Hypothetical Context

A cloud team rolls out phishing-resistant MFA, PAWs, and JIT approvals for **human console logins**. Yet their deployment pipeline retains a long-lived service-principal token able to rewrite cloud IAM and security groups—accessible to every job in a repo, including unreviewed branches.

An unentitled contributor in a lab could edit infrastructure code inside CI; the runner calls cloud APIs using that **over-privileged machine credential**. Despite zero human console logins or FIDO2 MFA, **the control plane accepts the machine-signed mutation**.

> This analyzes a trust boundary, not how to exploit CI or bypass auth. Never test on unauthorized repos or cloud accounts.

### 22.2. Overlooked Privilege Path

~~~mermaid
flowchart LR
    USER["Human admins"] --> MFA["SSO/FIDO2 + PAW"]
    MFA --> PIM["JIT cloud role"]
    PIM --> API["Cloud management API"]
    PR["Unreviewed pipeline input"] -. "Enters CI job" .-> CI["Build/deploy runner"]
    CI -->|"Standing privileged machine token"| API
    GUARD["Missing workflow/branch/environment restrictions"] -. "Authorization gap" .-> CI
~~~

### 22.3. Root Cause Analysis

| Layer | Desired State | Hypothetical Flaw |
|---|---|---|
| Identity | Human & machine IDs separated with clean lifecycles | Pipeline holds unlimited admin rights |
| Authentication | Federated short-lived tokens per job context | Static long-lived client secret |
| Authorization | Scoped strictly to needed resources/actions | Combined IAM + broad network admin |
| CI trust | Protected branches, reviews, environment approvals | Unreviewed workflows reach prod |
| Network | API paths and org guardrails | Public cloud API trusts static credential blindly |
| Audit | Correlated repo/commit/job/actor/approval | Logged only as generic service principal |

### 22.4. Improved Architecture

1. Separate **lint/plan/read-only** jobs from **production apply** jobs.
2. Adopt **short-lived federated workload identities** scoped to repository, branch/tag/workflow/environment, and audience.
3. Require protected, reviewed deployment environments before assuming production roles.
4. Scope IAM by resource/action, separating read, deploy, IAM admin, and security policy edits.
5. Enforce org guardrails stopping log tampering or out-of-policy public admin ports.
6. Harden runners/containers and scrub tokens from logs, artifacts, and shared caches.
7. Correlate cloud audits with **CI job, commit, reviewer, and change ID**.
8. Revoke static tokens, monitor lingering usage, and run regression tests.

### 22.5. Expected Test Evidence

~~~yaml
case: pipeline-control-plane-privilege-lab
expected:
  unreviewed_branch_can_assume_prod_admin: false
  plan_job_has_write_iam_permission: false
  approved_deploy_job_has_scoped_role: true
  token_lifetime: short-lived-per-workflow
  audit_has_actor_job_and_revision: true
  manual_cloud_admin_requires_jit_and_mfa: true
  emergency_rollback_available: true
result: pending-execution
~~~

**Lesson:** Securing **human console logins** while ignoring **automated API callers** leaves high-privilege paths wide open. Zero Trust applies equally to **human and non-human access**.

## 23. Troubleshooting and Administrative Incident Response

### 23.1. Common Symptoms

| Symptom | Likely Hypothesis | Controlled Check |
|---|---|---|
| IdP login passes, PEP denies | Failed role, JIT, approval, or device posture | PDP decision ID, TTL, posture, target |
| MFA passes, SSH fails | Host key, credential mapping, host firewall, target auth | IdP/PEP logs, SSH auth logs, routes |
| VPN connects, ZTNA denies target | VPN reachability ≠ resource authorization | PEP policy/entitlements, path, app health |
| SSH reachable directly from Internet | Secondary NIC, open firewall, public IPv6, bypass route | Public IPs/routes/firewalls + authorized negative test |
| RDP succeeds, local admin denied | Windows group/role/JEA/LAPS policy | Target OS authorization logs |
| Kubernetes API returns 403 | Native RBAC/admission or missing token scope | `kubectl auth can-i`, K8s audit logs |
| Cloud API returns `AccessDenied` | IAM explicit deny, missing role, MFA/conditions, scope | IAM simulation & audit event verdicts |
| JIT granted yet target still denies | Sync lag, role mismatch, cached session | Activation timestamps, native target grants |
| TTL expired yet open session survives | Session not killed or local creds persist | PEP termination features and target logs |
| PAW flagged noncompliant | Offline EDR, stale MDM, OS baseline, certs | Signal freshness and device owner |
| Newly reset MFA fails login | Factor enrollment/attestation incomplete | IdP auth methods and ticket state |
| Broker outage strands admins | Missing HA or DNS/IdP/PKI dependency fault | Broker health, runbook, approved break-glass |
| OOB console unreachable | Management VRF/ACL/power/vendor fault | OOB route and physical recovery tests |
| Emergency account works from everywhere | Over-broad emergency path | Source firewall bounds, audits, rotation |
| Admin edits lack human attribution | Shared account/service principal lacking correlation | PAM session mapping, cloud audits |
| SSH key/cert expired prematurely | Expected TTL hit with failed rotation | CA issuance logs, trust, NTP clock sync |
| Agent drops mid-firewall/route edit | Session rode path being mutated | Path analysis, timed rollback, OOB recovery |
| Assets missing from ZTNA portal | Enrollment gap or misclassification | Inventory vs. route/LB metadata |
| DR site lets admins skip MFA | Divergent IdP, fallback, or policy drift | DR policies and direct tests |
| CI edits firewalls humans cannot | Distinct machine-identity scope | CI federation/IAM scopes, job audits |
| Session recording misses actions | Bypassed broker, disabled recording, or API edits | Actual path and API audit logs |
| Human blocked yet cloud API calls run | Reused long-lived tokens or non-human path | Token/role inventory and API audits |

### 23.2. Diagnostic Sequence for Administrative Requests

1. **Who?** Human identity or machine workload? Which IdP issuer, role, group, and session ID?
2. **From where?** Which device, latest posture, source network, UTC timestamp?
3. **To where?** Resource ID, management UI, protocol, action, and sensitivity tier?
4. **Entitlement?** Standing rights, JIT activation, approval, effective target IAM/RBAC?
5. **Network path?** DNS, private/public IP, routes, firewalls, VPN/PEP, IPv6 paths?
6. **Channel auth?** TLS certs, SSH host keys, device/agent trust, JWT/session tokens?
7. **Did PEP inspect it?** Present in session/decision logs or bypassed?
8. **Did target authorize it?** SSH/RDP/OS/Cloud/Kubernetes authorization logs?
9. **Session lifecycle?** TTL, open sessions, revocation propagation, lingering credentials?
10. **Recovery and validation:** runbook execution, ALLOW + DENY tests, evidence logs, rollback.

### 23.3. Never Widen Privileges Just to Silence an Error

When an admin is blocked, **never open `0.0.0.0/0`, enable passwords, turn off MFA, grant `cluster-admin`, or drop static unexpired API keys** as a quick fix. Use approved recovery paths and isolate the exact layer:

- DNS failures differ from policy denies.
- TLS/SSH host-key mismatches differ from JIT denials.
- PEP allow + native IAM deny differs from CNI/firewall drops.
- Network timeouts never prove MFA/identity policy evaluated the request.
- Cloud API 403s may reflect IAM guardrails rather than ZTNA gateways.

### 23.4. Suspected Compromise of an Administrative Session

Follow incident response playbooks within your authority:

1. Preserve **IdP, PAM, PEP, target, and cloud audit logs** aligned on UTC timestamps.
2. Scope affected identities, devices, sessions, keys, and resources.
3. **Block new sessions** and revoke suspected credentials/roles per policy.
4. Check **open sessions** requiring termination at targets and remaining valid tokens/keys.
5. Audit IAM grants, persistence backdoors, firewall/route edits, PKI/Secrets, and backup retention.
6. Restore clean configs under change control and rotate affected credentials.
7. Re-test negative/bypass paths, assess impact, and document lessons learned.

**Never purge logs or “reimage hosts” before preserving forensic evidence** per IR procedures.

## 24. Runbook for Securing the Management Plane with ZTNA

### Step 1 — Inventory Assets and Derived Privileges

Scope:

- All SSH/RDP/WinRM hosts, web admin UIs, Kubernetes/cloud APIs, and network gear.
- Management subnets/VLANs/VRFs, public IPs, secondary NICs, VPN/peering routes, IPv4/IPv6.
- PKI/IdP, backups, BMC/OOB, and all break-glass paths.
- Human roles, shared accounts, machine identities, CI pipelines, and standing tokens.
- System owners, impact tiers, recovery priorities, SLOs, and data classifications.

Prioritize **Tier 0 and Internet-facing paths** first. Never flip mass blocking policies before mapping real management dependencies.

### Step 2 — Map Trust Boundaries

Document each resource:

~~~yaml
# Policy-as-intent for design review; NOT directly deployable ZTNA schema.
resource: linux-prod-lab-01
owner: platform-team
classification: high-privilege
management_protocol: ssh
network_location: private-management-subnet
allowed_path: managed-paw-via-ztna-broker
allowed_human_role: diagnostics-read-only
authentication: phishing-resistant-mfa
device_requirement: enrolled-and-healthy
privilege_activation:
  type: just-in-time
  duration_minutes: 15
  approval: change-owner-for-sensitive-operations
target_controls:
  - verified-ssh-host-key
  - limited-os-account-and-sudo
  - no-direct-public-exposure
  - session-audit
emergency_access: approved-out-of-band-recovery
evidence_required:
  - identity-and-device-decision
  - pep-session-id
  - native-target-audit
  - direct-path-negative-test
~~~

Explicitly identify **PDP, PEP, target-native authorization, and emergency recovery**. Whenever cloud consoles skip private proxies, native IAM/conditional access must serve as that API's PEP.

### Step 3 — Standardize Identities and Device Assurance

1. Eliminate shared accounts where possible; tie rights to personal identities or keep audited PAM checkout mappings.
2. Roll out phishing-resistant MFA on Tier 0 with tightly governed enrollment/resets.
3. Establish PAWs, MDM/EDR baselines, and posture freshness limits.
4. Separate machine identities and migrate static tokens to short-lived federation.
5. Verify offboarding, device compromise locks, and live active-session termination.

### Step 4 — Implement Roles and Just-in-Time Privileges

- Model **read-only, operational, security-policy-change, and emergency** roles per resource.
- Remove standing high-privilege grants in favor of JIT/JEA and approvals.
- Bound session/credential TTLs and restrict **host, port, app, and API actions**.
- Gate high-risk actions: **key export, IAM trust edits, backup deletion, public firewall openings**.
- Enforce separation of duties on high-risk changes.

### Step 5 — Close Bypass Paths

- Restrict public IPv4/IPv6, SGs/NSGs, host firewalls, and NACLs.
- Never route whole management CIDRs over VPN when one target suffices.
- Constrain egress from jump hosts and connectors so they never act as open proxies.
- Lock direct access to BMCs, hypervisors, Kubernetes APIs, and cloud control APIs.
- Pair network PEPs with **native RBAC/IAM and admission/guardrails**.
- Test **OOB recovery paths** before turning on strict denials.

### Step 6 — Canary and Positive/Negative Testing

Validate first on a **lab/canary resource subset**:

~~~text
Positive:
  Approved admin + healthy PAW + valid JIT -> specific SSH target: ALLOW
  Approved CI job + scoped workload role -> allowed API action: ALLOW
  Approved emergency operator -> OOB recovery during drill: ALLOW

Negative:
  Unmanaged device -> admin resource: DENY
  VPN-only identity -> direct SSH target: DENY
  Approved admin -> unauthorized target: DENY
  Expired JIT role -> privileged API action: DENY
  Unreviewed CI workflow -> production admin role: DENY
  Wrong network path/IPv6 alternate -> target: DENY
~~~

**Positive controls require healthy targets and valid rights**; if `sshd` is dead, a timeout proves nothing about the PEP. Once inside, also test that operators cannot run **out-of-role commands**.

### Step 7 — Staged Rollout with Rollback

~~~mermaid
flowchart TD
    A["Asset + identity inventory"] --> B["Threat model & trust boundaries"]
    B --> C["PDP/PEP, IAM/RBAC, PAM/JIT design"]
    C --> D["Network isolation + break-glass review"]
    D --> E["Lab allow/deny tests & recovery drill"]
    E --> F{"Security & RTO/SLO met?"}
    F -- "No" --> G["Fix design / rollback"]
    G --> D
    F -- "Yes" --> H["Canary by tier/resource"]
    H --> I["Monitor identity, sessions, target audit"]
    I --> J{"Bypass or operational regression?"}
    J -- "Yes" --> G
    J -- "No" --> K["Expand rollout + periodic review"]
~~~

Every change requires **affected assets/roles, approvers, policy version, expected allow/deny, window, OOB contact, rollback steps, and post-deploy checks**. Remember edits to firewalls, VPN routes, IdP policies, or CA trusts can **cut off the very path needed to roll them back**.

### Step 8 — Continuous Monitoring and Privilege Cleanup

Regularly reconcile desired vs. effective state:

- Any new public management endpoints or policy drift?
- Which admins retain unused standing privileges?
- Any ownerless or aged service accounts/CI roles?
- Are MFA methods, posture, and session terminations meeting baselines?
- Do ZTNA/PAM records correlate cleanly with target/cloud audits?
- Did any emergency credentials get used without subsequent rotation?
- Do DR regions, OOB, and hybrid VPNs maintain matching security posture?
- Do all exceptions carry expiration dates and owners?

Deploying once never secures forever: workloads, staff, routes, cloud APIs, and posture evolve constantly. **Continuous verification** requires ongoing owners and concrete metrics.

## 25. Self-Check Exercises and Design Scenarios

### Exercise 1 — Does VPN Equal ZTNA?

An engineer connects to VPN with MFA and receives routes to `10.40.40.0/24`, housing all management hosts. Is that enough to say they can administer only authorized systems?

*Suggested answer:* No. VPN authenticates the tunnel and may use ACLs, yet subnet routing does not constrain **specific resources/actions**. Add firewalls, target RBAC, ZTNA/PAM JIT, and direct-path negative tests.

### Exercise 2 — Distinguishing Authentication and Authorization

An admin passes FIDO2 MFA yet holds no cloud IAM edit role. Should they be allowed to call `CreateAccessKey`?

*Answer:* No. Strong auth verifies identity; operation rights depend on native IAM/PIM policy.

### Exercise 3 — Device Posture

A laptop is MDM-enrolled, yet EDR stopped checking in yesterday. Can `managed = compliant` automatically grant Tier-0 access?

*Suggested guidance:* Not automatically. Posture requires **freshness, EDR/OS baselines, device risk**, and resource-tier policy—denying or requiring remediation.

### Exercise 4 — PAW

An engineer browses untrusted websites and opens CA admin on the same laptop. What risk does a PAW mitigate?

*Suggested guidance:* Stops general workstation malware, credential theft, and phishing compromising Tier-0 actions—paired with device management, role isolation, identity, and session controls.

### Exercise 5 — Source IP in SSH Allowlist

An SSH server permits connections solely from the ZTNA broker IP. Does every user connecting via the broker get a root shell?

*Answer:* No. IP filtering constrains only the network path; broker and SSH daemon still enforce **human/credential auth, OS/`sudo` rules, and session audits**.

### Exercise 6 — JIT Expiry

An admin activates a 15-minute role. After TTL expiry, an already-open SSH shell stays responsive. Is the entire JIT control broken?

*Suggested guidance:* Verify whether policy mandates **active-session termination** or solely blocking new sessions, plus technical caps and credential lifetimes. If policy demands immediate cutoff yet fails, log FAIL and fix.

### Exercise 7 — SCP / SSH Port Forwarding

An engineer allowed SSH to one host retains remote port forwarding enabled. What must be evaluated?

*Suggested guidance:* Tunneling/pivoting past network segmentation, agent forwarding, SFTP transfers, target egress, host firewalls, and broker logging.

### Exercise 8 — RDP Clipboard

A PAW accesses a jump host viewing PKI configs and can copy private keys back to the desktop. Does gateway MFA suffice?

*Answer:* No. Require JEA, key-export locks, disabled clipboard/drive redirection, target authZ, session monitoring, and HSM non-exportable keys.

### Exercise 9 — Kubernetes API

Someone needing Pod status in `ztna-lab` receives `cluster-admin`. What went wrong?

*Suggested guidance:* Severely over-privileged. Bind a narrow Role/RoleBinding scoped to the exact namespace, resource, and verbs, blocking escalation paths.

### Exercise 10 — Cloud APIs Bypassing Portals

A company forces admins through a ZTNA portal for cloud consoles, yet a static access key still calls admin APIs directly. What is this flaw?

*Answer:* Non-human/direct API bypass; requires native IAM, short-lived credentials, conditional access, org guardrails, and CI identity governance.

### Exercise 11 — Read-Only Is Not Always Harmless

Why can a “read-only cloud backup” account still trigger severe security impact?

*Suggested guidance:* It may read sensitive snapshots or metadata containing secrets. Evaluate data sensitivity and exact resources, not merely `GET`/`List` verbs.

### Exercise 12 — BMC and Out-of-Band

A server turns off public SSH behind a broker, yet its BMC/Redfish UI stays open on the employee LAN. Is it secured?

*Answer:* No. BMCs control hardware beneath the OS and need network isolation/PEPs, dedicated credentials, firmware hardening, and OOB audits.

### Exercise 13 — Break-Glass

An IdP outage locks ZTNA brokers out. Should admins open public SSH with a default password to restore access?

*Answer:* No. Use **pre-hardened, rehearsed break-glass/OOB paths** with custody, independent verification, restricted sources, logging, and post-use rotation.

### Exercise 14 — Shared Accounts

Three engineers log into a firewall as shared `admin`. Logs say `admin changed ACL`. What is missing for accountability?

*Suggested guidance:* Individual identities, approval/JIT session IDs, PAM checkout mappings, device/IP provenance, and target-side logs.

### Exercise 15 — CI Production Access

A CI job obtains a production cloud role on every branch and event. Which trust controls are required?

*Suggested guidance:* Short-lived federation, strict issuer/audience/subject filters, protected branches/environments, approvals, scoped role/actions/resources, runner isolation, and API audits.

### Exercise 16 — Immutable Backups

Backup storage supports immutability, yet backup admins can shorten retention locks. Which extra controls apply?

*Suggested guidance:* Separation of duties, dual-approved JIT for high-risk edits, IAM deny guardrails, tamper-resistant audits, restore drills, and credential custody.

### Exercise 17 — Flawed Negative Test

A tester gets an SSH timeout from the Internet and marks “ZTNA authentication DENY: PASS”. Is that valid?

*Answer:* No. Timeouts may stem from routing, firewalls, or a dead daemon. To prove **ZTNA authN/authZ**, test directly at the PEP against a healthy target and verify decision logs.

### Exercise 18 — IPv6 Paths

A VM holds only a private IPv4 address, yet keeps a global IPv6 address open on TCP/22 from `::/0`. Does “no Internet SSH” hold?

*Answer:* No. Evaluate IPv6 routes, interfaces, and firewall rules explicitly, close direct paths, and run negative dual-stack probes.

### Exercise 19 — Mid-Session Posture Change

A PAW passes EDR health at login, then someone disables the EDR agent mid-session. How should ZTNA react?

*Suggested guidance:* Ingest fresh posture signals, re-evaluate risk, and re-auth, revoke, or terminate sessions per PEP capability and policy, logging and managing lingering connections.

### Exercise 20 — Capstone Design

Design protections for **cloud IAM console, Kubernetes API, firewall UI, Linux SSH, and BMC** for a 3-admin Platform team with CI/CD and a DR site. Propose **four ALLOW flows, six DENY flows**, a break-glass path, and test criteria.

*Suggested guidance:* ALLOW: managed PAW+FIDO2+JIT → exact target; CI scoped role → single deployment API; approved auditor → read-only logs; emergency operator → audited OOB drill. DENY: unmanaged device; direct public SSH/RDP/BMC; VPN lateral pivot; unapproved role escalation; unreviewed CI branch → prod; expired JIT → new session; DR bypass. Specify PEPs, IAM/RBAC, identities, TTLs, logs, and positive controls.

## 26. Zero Trust Administrative Resource Checklist

### 26.1. Inventory and Tiering

- [ ] Inventoried all management interfaces: **SSH, RDP, WinRM, Kubernetes/cloud APIs, network gear, BMC/hypervisors, IdP, PKI, DNS, backups, and CI systems**.
- [ ] Recorded **owners, impact tiers, public/private exposure, protocols, IPv4/IPv6, paths, dependencies, and RTO/RPO**.
- [ ] Classified derived privileges: which assets mint rights, edit routes, issue certs, read Secrets, or wipe backups?
- [ ] Assigned owners to machine identities, shared/service accounts, and emergency credentials.

### 26.2. Identity, Device, and Entitlements

- [ ] Enforced **phishing-resistant MFA** on privileged accounts with protected factor enrollment/resets.
- [ ] Provisioned unique human admin identities tied to offboarding/revocation workflows.
- [ ] Mandated **PAWs / hardened privileged workspaces** for Tier-0 admins per risk policy.
- [ ] Fed PDPs with trusted, fresh posture/risk signals rather than self-asserted `compliant` flags.
- [ ] Replaced standing admin roles with **JIT/PIM/PAM** scoped by resource and action.
- [ ] Enforced step-up/dual control for IAM, PKI, backups, routes/firewalls, and destructive ops.
- [ ] Blocked Secret/backup reads under generic “read-only” roles.
- [ ] Restricted local admin, `sudo`, PowerShell remoting, file transfers, and port forwarding by task.

### 26.3. Blocking Bypasses and Hardening Targets

- [ ] Eliminated **public direct SSH/RDP/BMC** except tightly controlled, approved exceptions.
- [ ] Restricted cloud SGs/NSGs/firewalls and private routes/VRFs/VLANs/OOB strictly to **broker → target**.
- [ ] Prevented VPN tunnels from opening broad management CIDRs/ports.
- [ ] Placed ZTNA/PAM PEPs across all real entry paths: **secondary NICs/IPv6, DR sites, VPN/peering, and jump hosts**.
- [ ] Applied **native IAM, conditional access, and org guardrails** to cloud consoles/APIs outside brokers.
- [ ] Secured Kubernetes APIs with RBAC, admission, auditing, and endpoint restrictions—never relying on CNI NetworkPolicy alone.
- [ ] Verified SSH host keys, TLS certs, and target OS/app authorization.
- [ ] Isolated OOB/BMCs with dedicated networks, unique credentials, updated firmware, and emergency audits.
- [ ] Migrated CI/CD and workloads to **short-lived machine identities**, tight scopes, branch/env approvals, and auditing.
- [ ] Kept long-lived tokens/secrets out of images, repos, CI logs, and team chats.

### 26.4. Sessions and Monitoring

- [ ] Linked session IDs across **human, device, target, approval, TTL, role, and target-side actions**.
- [ ] Distinguished **PDP verdicts, PEP enforcement, and native target authZ**—never treating portal login as target authorization.
- [ ] Tested **live session termination** upon entitlement expiry or posture noncompliance.
- [ ] Logged UTC timestamps and owners while redacting passwords, private keys, tokens, and excess PII.
- [ ] Protected central audit logs from modification or deletion by monitored admins.
- [ ] Alerted on high-risk events: **privileged grants, MFA resets, key exports, route/firewall edits, backup wipes, unapproved OOB hits**.
- [ ] Applied privacy and retention controls to session recordings while also auditing non-interactive API mutations.

### 26.5. Testing, Operations, and Recovery

- [ ] Maintained **positive tests** confirming valid admins and CI jobs operate smoothly.
- [ ] Maintained **negative tests** covering wrong identities, unmanaged devices, expired JIT, wrong targets, direct paths, and IPv6 bypasses.
- [ ] Verified **target-level least privilege** beyond network socket checks.
- [ ] Maintained **decoupled break-glass/OOB recovery paths**, drilled regularly and resealed/rotated post-use.
- [ ] Prepared **canaries, config diffs, approvers, rollbacks, and OOB rescue** for firewall/IdP/PEP edits.
- [ ] Reviewed stale rights, policy drift, aged service accounts, and DR parity periodically.
- [ ] Validated IR steps for dropping active sessions, rotating credentials, hunting persistence, and preserving evidence.

**Conclusion:** Protecting administrative resources under Zero Trust takes far more than putting SSH/RDP behind a VPN or adding MFA to a console. It requires **verifying identity and device posture, scoping permissions by resource, action, and time, routing every path through proper PEPs, enforcing least privilege at the target, and maintaining full visibility**. Equally critical are securing cloud APIs, automation pipelines, OOB/PKI/backups, and keeping **tested recovery channels ready when controls fail**. Only by testing **both allowed operations and forbidden paths** do management boundaries hold up in practice.

### References

- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): Zero Trust tenets, PDP/PEP, policy decisions, and enforcement.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): access control, identity, audit, incident response, and contingency controls.
- [NIST SP 800-63B — Digital Identity Guidelines: Authentication](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication assurance and phishing resistance.
- [CISA — Zero Trust Maturity Model](https://www.cisa.gov/zero-trust-maturity-model): pillars for identity, devices, networks, applications/workloads, and data.
- [CISA — Secure Cloud Business Applications (SCuBA)](https://www.cisa.gov/resources-tools/services/secure-cloud-business-applications-scuba-project): baselines for cloud SaaS and identity governance.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): phishing-resistant authentication based on FIDO2/WebAuthn.
- [OpenSSH Manual — sshd_config](https://man.openbsd.org/sshd_config): SSH daemon configuration and authentication/forwarding restrictions.
- [OpenSSH Manual — ssh](https://man.openbsd.org/ssh): host-key checking, key-based authentication, and session options.
- [Kubernetes Documentation — Role-Based Access Control](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Roles, RoleBindings, and permission checks.
- [Kubernetes Documentation — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): Kubernetes API audit event design.
- [Microsoft — Securing Privileged Access](https://learn.microsoft.com/en-us/security/privileged-access-workstations/privileged-access-strategy): strategies for privileged accounts and workstations.
- [AWS IAM — Security Best Practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html): federated identity, MFA, temporary credentials, and least privilege.
- [Google Cloud — Identity and Access Management](https://cloud.google.com/iam/docs/overview): managing IAM roles and principal access.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting credentials/secrets and their lifecycle.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): auditing and sensitive-data hygiene in logs.
