# Changing Default Device Credentials

**Removing or replacing default device credentials** is a foundational hardening requirement that is easily executed incompletely: network devices, infrastructure management appliances, or IoT devices may ship with preconfigured accounts, passwords, community strings, keys, or access rights. If these credentials are **shared across multiple devices, predictable, publicly documented, or unmanaged across their lifecycle**, someone can access the **management plane** without exploiting any software vulnerability. Conversely, hastily changing passwords without inventorying dependencies, backup management paths, and high availability (HA) state can cause an organization to **lose administrative control, lose telemetry, or disrupt services**.

This lesson belongs to the **Network Device and Service Hardening** chapter of the **SECURITY_NETWORK_SECURITY** module. It connects knowledge of firewalls, routers/switches, network segmentation, VPNs, IDS/IPS, DNS protection, wireless device administration, cloud/network appliances, and network monitoring to solve a practical question: **how do you prove every risky default credential has been replaced or disabled, integrations still function properly, and no unauthorized login path remains?**

> **Safety and scope:** test, configure, and experiment strictly on **devices under your administrative authority and within an approved change window**. Do not use vendor password lists to test third-party devices, do not automate mass login spraying, do not paste real passwords into logs/tickets/chat, and do not modify production devices without **backups, a recovery path, approvals, and a rollback plan**. Examples in this lesson use **fictitious** accounts, addresses, and secrets, not instructions to apply verbatim to a specific device line. CLI/API commands must be checked against documentation for the exact firmware/vendor version.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **factory default credentials, vendor-published credentials, shared initial passwords, service credentials, recovery identities, SSH keys, certificates/private keys, API tokens, and SNMP communities**.
2. Inventory devices, management interfaces, accounts, credential usage, owners, dependencies, HA/DR, and lifecycles before making changes.
3. Identify risks when **default accounts remain enabled, passwords repeat across devices, secrets are hardcoded in automation, or admin rights are overly broad**.
4. Design policies for **unique, high-entropy, device-specific credentials**, stored in a vault and distributed under least privilege.
5. Distinguish **password rotation, key rotation, token revocation, SNMP community replacement, TLS certificate rotation, and disabling unneeded management services**.
6. Select **local accounts, TACACS+/RADIUS, directory/SSO, MFA/PAM, and break-glass accounts** per platform capabilities without causing management lockouts.
7. Build a **preflight → staged rotation → verify → revoke old access → evidence → rollback/recertify** workflow for one device and across a fleet.
8. Handle credentials depended upon by **monitoring, config backups, NMS, automation, HA peers, VPN/Wi-Fi, IPMI/BMC, and remote access**.
9. Verify changes via **readback, authorized login/negative tests, audit logs, management access policies, and health/SLO checks**.
10. Handle **lost login access, credential leaks, factory resets, firmware migrations, zero-touch provisioning (ZTP), and DR restores**.
11. Create threat models, monitoring rules, acceptance checklists, and remediation plans with owners and expirations.
12. Practice in an **offline lab using synthetic inventories, credential references, and events**, without sending real secrets or altering production.

## 2. Default Credentials: Understanding the Exact Target to Change

### 2.1. What Is a Default Credential?

A **default credential** is authentication material preassigned, shared, or initialized by a manufacturer/integrator workflow before being replaced with **credentials controlled by the system owner**. Several cases exist:

- **Factory-wide shared password:** many devices of the same model/firmware share an identical account/password.
- **Installer/integrator default:** a deployment integrator assigns the same password for bulk provisioning.
- **First-login bootstrap account:** an initial account forcing a password change during onboarding.
- **Per-device unique initial secret:** may be printed on a label or delivered via a separate channel; **not automatically a shared factory password**.
- **Service account:** credentials for agents, NMS, backups, API integrations, or provisioning.
- **Recovery/maintenance access:** vendor-specific backup management mechanisms (which may not be changeable like normal passwords).
- **Default trust material:** certificates/private keys, shared SNMP communities, VPN PSKs, or sample-config API tokens.

**Not all of them use the same “change password” action.** A certificate pairs a public key and private key with a different lifecycle from a password; SNMPv3 uses per-user authentication/privacy keys; OAuth tokens have issuers/expiries/revocation; hardware may have immutable recovery mechanisms requiring physical access controls or vendor workflows.

### 2.2. Shared Defaults vs. Unique Per-Device Initial Credentials

| Type | Typical Risk | Handling |
| --- | --- | --- |
| **Shared factory credential** | Knowing one credential unlocks many devices | Replace/disable immediately during controlled onboarding |
| **Shared installer password** | Leaked from other projects or deployment staff | Provision unique per-device/account credentials; revoke installer access |
| **Per-device printed secret** | Exposed via label photos, shipping, or asset records | Rotate when policy requires, restrict access, store vault ref; verify uniqueness |
| **Forced-change bootstrap** | Safe only if forced change is genuinely enforced | Verify default login is invalid post-enrollment |
| **Undocumented service account** | Secondary management/agent path persists | Verify vendor support, owner/dependencies, and privilege controls |
| **Default/weak SNMP community** | Reads network info or edits configs depending on rights | Disable SNMPv1/v2c where possible; migrate to SNMPv3 authPriv |
| **Sample API token/PSK** | Grants admin/integration or tunnel access | Revoke/replace; scope, rotate, and audit |
| **Default self-signed TLS certificate** | May fail to verify endpoint identity | Deploy managed PKI and validate peers |

**A unique per-device secret** does not automatically make a device safe: if printed on an accessible label, stored in unrestricted inventories, or left active after ownership transfer, it still requires action.

### 2.3. Authentication, Authorization, and Management Reachability

Three independent questions:

1. **Reachability:** from which networks can the management interface be reached?
2. **Authentication:** which principals can log in using passwords, keys, tokens, client certificates, or AAA?
3. **Authorization:** once authenticated, which functions may that principal view or modify?

Changing a password partially addresses **authentication**, yet **does not close an Internet-exposed Web UI**, automatically fix **admin RBAC**, or invalidate separate API tokens. A defensive architecture requires **management VLAN/OOB, ACLs/firewalls, TLS/SSH, MFA/PAM, least privilege, and auditing** together.

~~~mermaid
flowchart LR
  U["Authorized operator"] --> PAM["PAM / MFA / identity"]
  PAM --> J["Management network\nbastion or OOB"]
  J --> IF["Device management interface\nHTTPS/SSH/console"]
  IF --> AU["Authentication\nlocal or AAA"]
  AU --> RB["Authorization\nscoped role/privilege"]
  RB --> D["Router / switch / firewall\nor managed device"]
  V["Secret vault"] -. "Scoped, audited checkout" .-> PAM
  SIEM["Audit / SIEM"] -. "Login and config events" .-> IF
  SIEM -. "Health and change correlation" .-> D
~~~

This diagram illustrates structure and does not assume every device supports PAM, MFA, OOB, centralized AAA, and granular RBAC simultaneously.

### 2.4. Common Device Classes

| Group | Management Surface | Credentials to Track |
| --- | --- | --- |
| Router/switch | Console, SSH, HTTPS, SNMP, NETCONF/RESTCONF | Local admin, AAA, API/service users, SNMP, automation |
| Firewall/UTM/VPN | UI/API/SSH, VPN portal, CLI, HA | Admin, break-glass, VPN PSK/cert, API keys, HA trust |
| Wireless AP/controller | Web/controller, SSH, cloud enrollment | Local AP login, controller admin, provisioning tokens, wireless keys |
| NAS/storage | HTTPS/SSH/SMB/agent API | Admin/service accounts, backup credentials, share permissions |
| Camera/NVR/printer/IoT | Web/app/cloud onboarding, RTSP, API | Local/cloud credentials, stream accounts, installer access |
| BMC/IPMI/out-of-band | Dedicated management NIC, remote console | Local admin, directory users, virtual media, remote management |
| Hypervisor/appliance | Console/UI/SSH/API | root/admin, automation, recovery users, cluster secrets |
| DNS/DHCP/NTP appliance | Web/API/CLI, monitoring | Local admin, DNS update keys, SNMP, backup integration |
| Industrial/OT gateway | Vendor console, remote maintenance, fieldbus gateways | Service/recovery identities, remote-access credentials |
| Cloud-managed virtual appliance | SSH/API, cloud IAM, bootstrap | Appliance admin plus IAM/metadata/service principals |

**Never force the exact same operation onto every product**: some systems use per-device initial passwords, some allow controller-only logins, and some prohibit disabling rescue accounts. Read **vendor-specific hardening guidance** and verify firmware/features pre-change.

## 3. Threat Model: Which Paths Does a Weak Credential Open?

### 3.1. Risks of Unchanged Credentials

A default/shared credential can cause:

- **Unauthorized management login** from any reachable network.
- **Configuration tampering:** altering firewall rules, NAT, VLANs, DNS, routing, or logging.
- **Telemetry suppression:** disabling syslog/SNMP/IDS or redirecting audit destinations.
- **Service disruption:** rebooting, disabling interfaces, resetting devices, altering authentication.
- **Lateral movement:** pivoting from switches/APs/BMCs into other networks or hosts if privileges permit.
- **Exposure of sensitive configurations:** VPN keys, Wi-Fi credentials, network topology, backup settings.
- **Fleet-scale impact:** shared credentials across devices mean one leak compromises many targets.
- **Persistence/re-entry:** a lingering default account remains active even after rotating another admin account.
- **Supply-chain/integrator exposure:** third parties retain credentials used during deployment.

Exploitability depends on **reachability, firmware behavior, privileges, rate limiting, MFA, network segmentation, and other controls**. Never conclude a device was breached solely because an initial account remained enabled; nevertheless, it remains a **potentially severe misconfiguration**.

### 3.2. STRIDE at the Management Plane

| STRIDE | Scenario | Mitigation |
| --- | --- | --- |
| **Spoofing** | Unauthorized actor uses shared admin password | Unique credentials, MFA/PAM, AAA, and management ACLs |
| **Tampering** | Alters policy/VLAN/DNS/config after login | Least privilege, config change review, tamper-evident auditing |
| **Repudiation** | Shared admin account prevents individual attribution | Named identities, PAM session mapping, immutable logs |
| **Information disclosure** | API/web admin reads config holding VPN PSKs or topology | Reduce rights, encrypted vaults/backups, admin network isolation |
| **Denial of service** | Credential rotation locks out operators or admin abuses reboot | OOB/recovery, staged changes, approvals, and positive tests |
| **Elevation of privilege** | Service account holds full admin rights; default account remains | Granular RBAC, command authorization, revoke unused identities |

### 3.3. Defensive View of the Attack Path

~~~mermaid
flowchart TD
  A["Management interface reachable"] --> B{"Strong identity and access controls?"}
  B -- "No / shared credential" --> R["Unauthorized access risk"]
  B -- "Yes" --> C["Named MFA/PAM or scoped local identity"]
  C --> D{"Authorized role and change?"}
  D -- "No" --> E["Deny / alert / investigate"]
  D -- "Yes" --> F["Audited configuration operation"]
  R --> G["Config/route/secret/availability impact"]
  H["Controls"] --> I["OOB/management segmentation\nunique vault secrets\nAAA and audit"]
  I -. "Reduce exposure" .-> A
  I -. "Reduce risk" .-> R
~~~

This diagram identifies **control points and evidence**, not instructions for unauthorized login attempts.

### 3.4. Asset Prioritization

| Asset | Impact Example | Suggested Priority |
| --- | --- | --- |
| Internet-facing firewall/VPN | Alters trust boundaries and remote access | Very high |
| BMC/hypervisor/identity management | Controls host/boot/virtual media, deep privileges | Very high |
| Core routers/switches and DNS/DHCP appliances | Disrupts many services, enables traffic steering | High |
| Wireless controllers/APs with many clients | Affects wireless access and segmentation | High |
| NAS/backup systems | Data and ransomware recovery | High |
| Printers/cameras/IoT | Lateral movement/privacy, often lightly patched | Based on exposure, rights, and network placement |
| Isolated lab gear | Lower impact yet still needs standards | Per lab policy and inventory |

This is not a rigid ranking: **an Internet-exposed camera** may outrank a lab switch, or a printer on a sensitive network may carry higher risk than an isolated network appliance.

## 4. Safe Discovery and Inventory Process

### 4.1. Pre-Change Inventory

At minimum, each asset needs:

| Data Group | Example Fields | Why Needed |
| --- | --- | --- |
| Asset identity | Asset ID, serial ref, model, firmware, location/zone | Avoid modifying the wrong device |
| Governance | Owner/team, support contract, maintenance window | Confirm authority and dependencies |
| Surfaces | Management IPv4/IPv6, FQDN, console/OOB, web/SSH/API | Plan access/recovery |
| Credential references | Vault item IDs, account names, purpose, privilege | Never store raw secrets in tables |
| Credential status | Default suspected/verified, local/AAA, enabled, last rotated | Prioritize and measure coverage |
| Dependent systems | NMS, backups, config managers, automation, HA clusters | Prevent outages during rotation |
| Security posture | MFA/AAA, ACLs, TLS/SSH, SNMP, firmware, logging | Defense in depth |
| Recovery | Tested OOB, verified backups, vendor procedure, rollback owner | Reduce lockout risk |
| Evidence | Change ID, auth audit refs, readback/check results | Acceptance and re-auditing |

A **vault reference** is not a credential value. Company-wide CSVs or CMDB tables must never hold passwords or private keys.

### 4.2. Prefer Non-Invasive Discovery

Primary sources first:

1. **CMDB/asset inventory** and deployment handoff records.
2. **NMS/controllers/cloud management** approved by the organization.
3. **Config backups/read-only APIs** within authorized scope.
4. **Network topology/management VLAN mappings** and firewall inventories.
5. **PAM/secret vault records** of credential rotations.
6. **Change tickets and device onboarding records**, serials/firmware/versions.
7. **Approved security assessments** and vendor recommendations.

Do not run **Internet-wide discovery, credential spraying, mass login checks, or unauthorized network scans**. If internal asset scanning is required, enforce **scope, timing, rate limits, and lockout handling**. Findings from asset inventories still require authorized verification on the device itself.

### 4.3. Classify—Do Not Probe—Default Passwords

A familiar account name or common username **does not prove the password is still default**. Conversely, renaming a username while keeping a weak password fails to solve the risk. Valid evidence includes:

- Onboarding records **missing a rotation step**.
- Vendor-managed state reporting **initial credential unchanged** (where supported).
- Approved device configuration audits/secret vaults showing incomplete lifecycle steps.
- Accounts remaining enabled without owners or policy compliance.
- Credentials shared across multiple assets per organizational inventories.

**There is no need to test logins using Internet-published default passwords.** A safer approach is rotating credentials inside an authorized management session, then confirming the **old credential is rejected** via an approved, rate-bounded test workflow.

### 4.4. Status Classification Table

| Status | Meaning | Action |
| --- | --- | --- |
| **UNASSESSED** | Credential state unknown | Assign owner/discovery |
| **DEFAULT_CONFIRMED** | Vendor/records confirm initial credential still active | Remediate per plan |
| **SHARED_OR_WEAK** | Not necessarily default yet fails uniqueness policy | Rotate and narrow scope |
| **ROTATION_PLANNED** | Ticket, backups, and OOB/recovery ready | Execute staged change |
| **ROTATED_UNVERIFIED** | Changed but login/dependencies/old-access untested | Not yet accepted |
| **VERIFIED** | New authorized access works, old access disabled per scope | Close finding with evidence |
| **EXCEPTION_APPROVED** | Cannot change immediately due to vendor/OT limits | Segmentation, compensating controls, expiry |
| **FAILED_LOCKOUT** | Change caused lockout/functional regression | Recover per runbook, IR/change escalation |

Distinguish **UNKNOWN** from **PASS**: an empty `last-changed` field in a CMDB is not proof a password changed.

## 5. Generating New Credentials: Unique, Strong, and Operable

### 5.1. Do Not Replace Defaults with Another Shared Password

A common mistake is changing every device from its vendor password to one **“company standard password”**. That merely trades a **vendor-shared secret** for an **organization-shared secret**, retaining:

- **Large blast radius:** leaking one secret compromises the entire fleet.
- **Weak accountability:** multiple people and automation tools share one account.
- **Costly rotation:** changing hundreds of devices simultaneously.
- **Integration leakage:** passwords duplicated across NMS, CI, scripts, and docs.
- **Painful offboarding:** departing staff or contractors still know the shared secret.

Prefer **per-device, per-account, per-environment unique credentials**. Where centralized AAA manages devices, use **named human accounts** and central authorization; local break-glass passwords must still remain unique and tightly scoped.

### 5.2. Randomness and Length

Credentials are privileged secrets and should be generated via a system **cryptographically secure random number generator (CSPRNG)** or trusted **enterprise password vault** generator. Avoid:

- Device names, serials, models, locations, hostnames, admin names.
- Birthdays, company names, predictable repeating patterns.
- Templates like **Company@Year!Device01** incrementing per device.
- Copying passwords via spreadsheets, clipboard history, or CLI command history.
- Pseudo-random generators unsuitable for security.

A **truly random** 20-character password drawn from a 64-character alphabet has a space of \(64^{20}=2^{120}\) possibilities if characters are chosen **independently and uniformly**. This is only a **theoretical entropy illustration** and does not guarantee human-chosen passwords reach 120 bits. Some firmware imposes length/character restrictions or weak hashing, so **verify device support and policy**.

Guidance:

1. Generate **unique high-entropy credentials** in the vault using the maximum length and character set reliably supported by the device.
2. When frequent manual entry is unavoidable, consider **random** vault-generated passphrases rather than predictable human phrases.
3. Never weaken passwords for “compatibility” around device bugs without evaluating **firmware updates, supported characters, AAA/MFA, and segmentation**.
4. Prefer **named identities + MFA/PAM** for humans; manage machine passwords via a secret store.
5. Check **character normalization/truncation** and firmware maximum lengths so keys are never silently truncated.
6. Never expose **generated values** in logs, tickets, repositories, diagnostic dumps, or chat.

### 5.3. Firmware Password Hashing Is Not Always Admin-Selectable

On devices, password storage may be vendor-determined: hashed/salted, reversibly encrypted, or proprietary. Administrators should:

- Choose firmware and settings that **avoid plaintext storage** where configurable.
- Never treat an **obfuscated string in config** as an unbreakable secret.
- Restrict access to **running/startup configurations and backups**.
- Review vendor hardening guidance on algorithms/features rather than inventing unsupported CLI hashing.
- Protect vaults and encrypt backups independently of how devices store secrets locally.

A masked field in a web UI does not prove config backups or API exports omit reusable secrets.

### 5.4. Never Share Secrets Over Uncontrolled Channels

Examples of what to avoid:

~~~text
Incident chat:
  "All switches now use password = [REAL_PASSWORD]"

Deployment ticket:
  "Please paste the new firewall admin password here."

Automation command:
  cli-tool --password=[REAL_PASSWORD]
~~~

These examples use fictitious markers. **Command-line arguments** can be captured via process listings, EDR, or CI logs; shell history and verbose logs create extra copies. Use **secret injection** via reviewed tools/vendor APIs/vaults, minimize human exposure to raw values, and display only **vault references, rotation event IDs, and pass/fail status**.

### 5.5. Secrets Manager/Vault as the Source of Management

A vault record should include:

~~~yaml
device_credential_record:
  asset_id: fw-prod-east-01
  principal: local-breakglass
  secret_ref: vault://network-devices/fw-prod-east-01/local-breakglass
  secret_value_in_document: false
  purpose: emergency-console-only
  owner: network-security
  scope: device-specific
  last_rotation: "2026-11-28T05:00:00Z"
  next_review: "2027-02-28"
  checkout: just-in-time-with-approval
  auditing: enabled
  recovery_envelope: restricted
  synthetic: true
~~~

This is a **fictitious vault URI** containing no real value. In live systems, enforce **RBAC/ABAC, MFA, approvals, checkout/session auditing, retention, vault backups/DR, and break-glass rights**. Secret management lacking a recovery path can become a **single point of failure** during network or IdP outages.

### 5.6. Rotation Is Not Just “Changing a String”

| Type | Lifecycle | Verification |
| --- | --- | --- |
| Local admin password | Change/set + login test | New authorized login works; old auth invalid |
| API token | Create scoped new → migrate client → revoke old | API permissions least privilege; old token rejected |
| SSH authorized key | Add approved key → verify → remove old key | Authorized key access works; old key removed from policy |
| SSH host key | Regenerate/re-enroll **if compromised/exposed** | Verified host identity/trust; clients updated securely |
| VPN PSK | Coordinate peer cutover + revoke old | Tunnel/auth established with new trust; old rejected |
| SNMPv2c community | Replace and migrate monitoring; prefer SNMPv3 | Read-only monitoring works; old community rejected |
| SNMPv3 auth/privacy | Rotate user keys/passwords via supported workflow | AuthPriv succeeds; old auth no longer valid |
| TLS cert/private key | Issue/deploy/validate/revoke when needed | SAN/chain/expiry/client trust verified |
| Cloud enrollment token | Reissue/revoke through controller | Device registration bound cleanly; old token invalid |

**Changing a device login password does not rotate SSH host keys**, and replacing a TLS server cert does not revoke API tokens. Target the **exact credential type, subject, and consumers**.

## 6. Management Plane Hardening Alongside Rotation

### 6.1. Management Plane Entry Paths Must Be Restricted

In a secure architecture:

~~~mermaid
flowchart LR
  OPS["Operator\nnamed identity"] --> P["PAM + MFA"]
  P --> B["Bastion / OOB\napproved management"]
  B --> ACL{"Management ACL\nsource/port"}
  ACL -- "Approved" --> D["Device UI/API/SSH\nTLS/host verification"]
  ACL -- "Unapproved" --> DENY["Deny + audit"]
  D --> RB["Role and command\nauthorization"]
  RB --> CONF["Configuration operations\nand change audit"]
  PUB["Untrusted Internet/user LAN"] -. "Blocked" .-> ACL
~~~

OOB management aids recovery when the data plane fails, yet **is not automatically secure**: it still requires segmentation, identity controls, and logging.

### 6.2. Disable Unneeded Management Services

Where supported by devices:

- Prefer **SSH/HTTPS** with proper peer verification; disable **plaintext Telnet/HTTP** outside unavoidable exceptions with compensating controls.
- Restrict **web management, REST APIs, SSH, and SNMP** to management VLAN/OOB/bastion or approved endpoints.
- Disable/lock **demo/guest/installer accounts** post-onboarding when vendor permits.
- Restrict unnecessary **UPnP/automatic remote management and cloud-connect remote support**.
- Block management **from Wi-Fi client/guest VLANs** to APs/controllers.
- Disable **network discovery protocols/service broadcasts** where unneeded, balancing risk and operational impact.
- Patch firmware to resolve **authentication bypasses, default credential bugs, and weak TLS/SSH handling**.

**Never simply move management ports to obscure numbers and consider the device hardened.** Nonstandard ports may cut scan noise, yet never replace **authentication, ACLs, TLS, and patching**.

### 6.3. MFA Enforcement Varies by Layer

Some network devices lack native MFA. Enforce MFA at **SSO/PAM/bastions/VPNs** ahead of the device while restricting local break-glass accounts to console/OOB when needed. Verify:

- Remote login truly fails if **PAM/IdP/MFA is not satisfied**, with no unauthorized local bypass.
- MFA covers **APIs, CLIs, web UIs, and remote support paths** as appropriate.
- **Recovery/MFA reset** is tightly governed so it cannot become a weaker backdoor.
- Session/account attribution maps to **individuals**, not a shared admin login.

Never claim “MFA enabled” for device CLIs when MFA gates only the upstream VPN while local device passwords still work directly over another route.

### 6.4. Centralized AAA: TACACS+, RADIUS, and Local Fallback

A device may support **TACACS+ or RADIUS** alongside **local authentication**. Key design choices:

| Area | What to Evaluate |
| --- | --- |
| Identity | Named users, group mappings, account lifecycle |
| Authorization | TACACS+ command authorization or vendor role mappings |
| Accounting | User/session/command auditing and central log retention |
| Transport | AAA traffic protection, shared secrets, source limits; platform-specific versions/transports |
| Availability | Redundant AAA servers, routing/DNS/time sync |
| Fallback | When local fallback is allowed, and which role/privileges apply |
| Break-glass | Vault-stored unique local credentials, OOB/console scope |
| Testing | AAA success/failure, offline fallback under approved conditions |

**TACACS+ / RADIUS does not encrypt every connection end-to-end identically**; verify **vendor-specific transport/security features**, TLS-protected variants where supported, and management-network policies. Some devices trigger **local fallback** only when AAA is unreachable rather than on explicit reject; test exact firmware behavior rather than assuming.

### 6.5. Role-Based Access Does Not Replace Password Uniqueness

Separate **read-only monitoring** accounts from **configuration-admin** accounts:

- Human operators: named principals, least privilege, MFA/PAM.
- Automation: scoped API/service identities, no shared human logins.
- Monitoring: read-only SNMPv3/APIs where possible.
- Backup/restore: scoped to backup duties, not blanket full admin everywhere.
- Break-glass: unique per device, restricted checkout, monitored, emergencies only.

Never reuse **one full-admin credential** across backup agents, NMS polling, config automation, and interactive human logins. If leaked, the blast radius is massive.

### 6.6. Verify SSH/TLS Peer Identities Too

Changing passwords is insufficient if operators fail to verify **they are talking to the right device**:

- SSH clients must validate **host keys** or managed trust; never auto-accept unknown keys in automation.
- HTTPS management requires valid **certificate chains/hostnames** and compliant TLS versions/ciphers.
- Where devices use **self-signed certificates**, implement managed internal PKI or pinned trust; never leave **verify=false** permanently.
- API clients must restrict **redirects and targets**, never forwarding credentials to unintended hosts.
- Firmware upgrades may rotate certs/SSH host keys; perform **verified re-enrollment** instead of disabling verification.

**Operator authentication and server/device authentication are opposite directions**; both must be protected when transmitting secrets across networks.

## 7. Preflight Before Changing Credentials: Non-Negotiable Prerequisites

### 7.1. Draft a Specific Change Ticket

~~~text
Change ID: CHG-NET-CRED-003
Assets: fw-prod-east-01, fw-prod-east-02
Credential category: local emergency administrator
Current state: initial credential still enabled (verified by asset audit)
Approved target: unique per-device vaulted credential
Management path: dedicated OOB + named PAM access
Owner: Network Security
Approver: Infrastructure Security and NOC
Window: approved maintenance interval
Dependencies: HA sync, NMS, config backup, remote support
Backup: validated and encrypted; no plaintext sharing
Recovery: console/OOB + vendor-approved process
Rollback: restricted emergency recovery, not restoring default password
Acceptance: new access works, old account/secret rejected,
            HA/session/monitoring/business traffic unaffected
~~~

This is an example ticket containing **no raw secrets**. Rollback targets **safe access recovery**, not reverting to widely known factory passwords.

### 7.2. Pre-Apply Checklist

1. **Confirm exact asset ID/model/firmware**, ensuring no duplicate names/interfaces/serials.
2. **Confirm scope** and authorized target environment/devices.
3. Have **restorability-tested config backups**, encrypted and access-restricted.
4. Have a **tested console/OOB recovery path** and vendor support contacts in case of lockout.
5. Know **which accounts change**, their privileges, fallback behavior, and immutable accounts.
6. Have **unique new credentials** ready in the vault, never written outside secure channels.
7. Verify **password length/character rules, vendor CLI/API quirks, and firmware caveats**.
8. Know **AAA/MFA/PAM dependencies** and active sessions.
9. Map which **NMS, SNMP, backups, automation, VPN peers, monitoring, and HA** rely on which secrets.
10. Assign an **on-call and rollback owner** with time/capacity to handle failures.
11. Capture baseline **management reachability, log export, device health, and traffic/SLOs**.
12. Hold a test plan separating **new credential works** from **old access disabled**, compliant with lockout policy.

If recovery paths are missing and the device is a single point of failure, **do not rotate via one lone remote session** just to beat a compliance deadline; build recovery/maintenance readiness first.

### 7.3. HA Devices and Clusters

A firewall pair or wireless controller cluster may **sync configs while handling local admins/passwords differently**. Ask:

- Are credentials **node-specific** or **cluster-shared**?
- How do AAA/management access behave on **active vs. standby**?
- Do HA members run identical firmware/versions/roles?
- Does rotating member A **replicate to B**; if so, is it vendor-documented?
- Does OOB access work to each individual member?
- Can failover reactivate an old password/credential?
- Are **per-node audits** and post-change readbacks performed?

Never log into only the active member and mark the entire HA pair hardened. Especially for **unique local break-glass**, verify **every member/identity domain** per vendor semantics.

### 7.4. Credential Dependencies to Inventory

~~~mermaid
flowchart TB
  C["Device credential planned for rotation"] --> N["NMS polling / SNMP"]
  C --> B["Configuration backup"]
  C --> A["Automation / IaC controller"]
  C --> S["SIEM/syslog and telemetry"]
  C --> V["VPN / Wi-Fi / authentication peer"]
  C --> H["HA peer / DR restore"]
  C --> R["Remote support / OOB"]
  N --> T["Update scoped refs and test"]
  B --> T
  A --> T
  S --> T
  V --> T
  H --> T
  R --> T
  T --> X["Revoke old credential and verify"]
~~~

**Not every branch always uses the same secret.** This diagram reminds you to check dependencies—not to consolidate every tool onto one new password.

### 7.5. When Immediate Rotation Is Not Feasible

On legacy/OT devices, you may face:

- Vendor firmware lacking safe credential rotation methods.
- Credentials tied to **safety-critical controls** or contractually bound remote maintenance.
- Vendor participation required to rotate without disruption.
- Devices lacking feasible OOB/console recovery.
- Hardware/firmware upgrades required before supporting individual local accounts.

Document an **approved exception with asset owner, expiry, compensating controls, and replacement roadmap**—such as management isolation, jump host/MFA, strict ACLs, monitoring, physical locks, and blocking Internet access. **Never log an exception as “credential rotated”.**

## 8. Safe Credential Rotation Workflow on a Single Device

### 8.1. Two-Phase Overview: Preserve Management, Then Revoke Old Access

~~~mermaid
flowchart TD
  A["Preflight: asset + backup + OOB + dependencies"] --> B["Create unique new secret\ninside approved vault"]
  B --> C{"Platform supports safe\nparallel credential transition?"}
  C -- "Yes" --> D["Enroll new scoped account/key/token"]
  C -- "No" --> E["Controlled atomic change\nwith recovery operator ready"]
  D --> F["Verify new authorized access\nand correct device/role"]
  E --> F
  F --> G{"New credential + services\nvalidated?"}
  G -- "No" --> R["Stop rollout, diagnose and\nrecover via approved method"]
  G -- "Yes" --> H["Migrate integrations\nNMS, backup, automation"]
  H --> I["Disable/revoke old account,\npassword/token/key"]
  I --> J["Verify old access rejected\nwithout unsafe lockout testing"]
  J --> K["Readback + audit + HA/OOB\nand SLO verification"]
  K --> L["Close change, retain evidence\nand review schedule"]
~~~

**Use the parallel-transition branch only when safely vendor-supported**: if a device cannot hold two credentials simultaneously, rotate atomically with console recovery ready rather than inventing unapproved extra admin accounts. Some devices force changing the active account's password and drop the session immediately; never assume remote sessions survive to the end.

### 8.2. Step 1 — Confirm Exact Device and Management Session

Before acting:

1. Connect via an **approved management path**, avoiding guest/public networks.
2. Verify **host key/TLS certificate**, asset ID, serial/model, firmware, and management context.
3. Confirm **device configuration revision** and latest backup timestamp.
4. Review **local/AAA admin inventory** with read-only privileges.
5. Check **account lockout, password policies, active sessions, and CLI command authorization**.
6. Know whether the edit impacts **HA sync, restarts management daemons, or reloads services**.
7. Enable **central audit/session recording** without logging secrets.

If **identity/certificate mismatches inventory**, halt and verify out-of-band; never send new passwords to an unverified endpoint.

### 8.3. Step 2 — Prepare the Credential in the Vault

The vault or password manager generates a **unique secret** bound to **device ID, principal, privilege, and environment**. Metadata should record:

~~~text
Vault ref: network/prod/fw-east-01/local-admin
Secret class: device administrator password
Scope: one device / one administrative identity
Generated by: approved CSPRNG vault generator
Owner: network-security
Read access: PAM checkout with approvals
Rotation job: approved change ID
Value in ticket/logs: NEVER
~~~

If the vendor enforces unusual password rules, record **character/length constraints** without recording secret contents. Never copy secrets to unencrypted temp files or persistent global environment variables on jump hosts; follow organizationally reviewed injection tools.

### 8.4. Step 3 — Apply Change via Vendor-Supported Method

Workflow varies by device:

- **Direct local password change:** use vendor-supported UI/CLI/API and ensure changes persist to running/startup configs where applicable.
- **Named admin migration:** create new identity with required privileges, verify login, then disable/revoke old account per policy.
- **API token rotation:** create scoped token, update clients, smoke-test, revoke old token, and verify rejection.
- **SNMPv3 key migration:** coordinate NMS polling/trap endpoints, configure auth/privacy, and plan rollback.
- **Controller-managed credentials:** update in controller/vault; verify subordinate devices/HA members adopted changes and no longer accept initial credentials.

Never run one **universal vendor CLI snippet** across heterogeneous hardware: syntax, privilege levels, commit/save semantics, and backup mechanics vary sharply. Production changes must follow **model/firmware-specific runbooks** validated in a lab.

### 8.5. Step 4 — Positive Authentication Test

Post-change:

- Open a **fresh authorized session** over the **intended management interface**; never rely on pre-existing sessions.
- Confirm the new credential/account works with the exact intended role, without unintended full-admin grants.
- Confirm **TLS/SSH peer identity** checks were not bypassed.
- Verify **MFA/PAM/AAA policies** when logging in centrally.
- If separate OOB/console paths exist, confirm recovery works without exposing secrets.
- Verify device audits record the **named principal/change ID** without printing passwords.

An HTTP 200 UI response does not prove proper admin privileges; test an **authorized read-only/permitted action** per the test plan.

### 8.6. Step 5 — Migrate Dependencies

Check every consumer:

| Consumer | Post-Rotation Verification |
| --- | --- |
| NMS/monitoring | Poll/agent status, SNMP auth, timestamps, expected metrics |
| Configuration backup | Backup job succeeds, encrypted output, success logs |
| Network automation/IaC | Read-only diff/plan and controlled operation on lab target |
| SIEM/syslog | Authentication/config events continue reaching collector |
| HA/cluster peers | Per-node/account state accurate; management works via dedicated paths |
| VPN/Wi-Fi integration | Tunnels/client auth/handover match service dependencies |
| Remote support | Vendor no longer uses installer creds; support follows approvals |
| DR | Recovery vault/break-glass and restored images never reintroduce defaults |

**Never rely solely on “service UP”**: NMS polling can fail while data-plane traffic runs normally, backup failures may not alarm immediately, and HA standbys may remain untested.

### 8.7. Step 6 — Revoke Old Access, Not Just Rename Accounts

Once the new path is verified:

1. **Disable/remove initial/installer accounts** if vendor permits; if only passwords changed, ensure the old secret is rejected.
2. **Revoke old API tokens, authorized keys, SNMP communities, and VPN PSKs** per credential type.
3. Inspect **active sessions/remembered tokens**: changing a password may not kill existing sessions.
4. Remove/update **secret references in scripts, NMS, CI, and config files** via approved pipelines.
5. Mark **old vault versions retired**, restricting retention/access per policy; clear clipboards/temp files.
6. Verify **no unowned factory/installer remote support path** remains.
7. Monitor **attempts using old identities/secrets** in audits without replaying old passwords in bulk.

For **hardcoded/immutable accounts**, enforce compensating controls instead of pretending they are disabled. For cloud tokens/certificates, know **provider revocation/TTL behavior**; some platforms reject only new tokens while old sessions survive until expiry.

### 8.8. Step 7 — Safe Negative Authentication Test

Negative tests prove old access is blocked yet risk **account lockouts, rate limiting, SIEM alerts, and audit noise**. Approach:

- If vendor APIs support **readback confirming password changed/token revoked/account disabled**, collect that evidence first.
- If testing old credentials is mandatory, run **one approved test attempt** on the exact target/management path to verify rejection without triggering sprays or lockouts.
- Never test old passwords from the public Internet or on out-of-scope devices.
- Tag test events in SIEM with the **change ID** to avoid detection noise.
- Distinguish **wrong password** from **network deny**: a connection timeout does not prove the auth backend rejected old credentials.
- Never record raw old/new secrets in test reports; record **expected denial reason, source, timestamp, and evidence ID**.

**Devices locking accounts after few attempts** require stricter policies; rely solely on **configuration/issuer readback without probing old passwords directly**, per vendor docs and risk.

### 8.9. Step 8 — Save, Readback, Verify Backups, and Audit

Post-change:

- Read back **account enabled/status, privileges, AAA source, and password policy** without reading raw secrets.
- Confirm changes **persist across restarts/config saves** per product semantics; do not reboot without approval.
- Check **startup vs. running config** parity where applicable.
- Confirm **central audit/syslog** logs action, actor, target, outcome, and timestamp.
- Sync inventory/vault metadata and the **change ticket**.
- For HA rotations, confirm **per-node state**.
- Verify vault/backup restorability without exporting plaintext solely as proof.

### 8.10. Rollback and Recovery on Lockout

Rollback aims to **restore management without permanently reintroducing default credentials**:

1. **Halt rollout** immediately when tests/monitoring fail; do not proceed to further fleets.
2. Diagnose whether the fault is **identity/password**, AAA outage, network ACL, TLS trust, or controller sync.
3. Use prepared **console/OOB/break-glass** paths; never spray default passwords across out-of-scope gear.
4. Follow **vendor-supported recovery** and incident/change procedures; avoid factory resets where possible as they wipe configs.
5. If a **device reset** is unavoidable, verify backup integrity, downtime, HA impact, lost secrets/certs, post-reset hardening, and approvals.
6. Generate **a new secure credential**, update vault/consumers, and never widen management ACLs just to “get back in easily”.
7. Rerun positive/negative tests, health checks, and central audits.
8. Document root cause, owner, and lessons learned.

A safe rollback might **temporarily check out a controlled prior vault version** under emergency policy, yet must never leave shared factory passwords active long-term or unaudited. Without a recovery path, **escalate** rather than brute-forcing.

### 8.11. Fleet Rollout: Canaries and Blast-Radius Control

Never rotate hundreds of devices simultaneously:

~~~text
Wave 0: staging / representative model and firmware
Wave 1: one low-risk production device with OOB recovery
Wave 2: one device per model/firmware/AAA profile
Wave 3: grouped rollout by site, maintenance window, and dependency
Wave 4: exceptions/legacy devices with compensating controls
Wave 5: post-rollout re-audit, inventory, and negative tests
~~~

Define **success criteria, failure thresholds, rollback owners, and monitoring windows** per wave. For **HA peers**, ensure rotations never lock out both nodes concurrently. If any wave triggers unexpected login failures, **halt subsequent waves** and investigate rather than re-running bulk rotations.

## 9. Credentials Depended Upon by Monitoring and Automation

### 9.1. NMS and SNMP

NMS tools use SNMPv1/v2c communities or SNMPv3 users to gather metrics. Rotating without updating NMS causes:

- Lost interface/CPU/memory polling.
- Lost trap/inform notifications or auth failures.
- SIEM falsely marking devices offline while data-plane traffic flows normally.
- NMS retries triggering rate limits or flooding AAA logs.
- Elevated device load from auth-failure retries.

Workflow: separate **read-only vs. read-write**, prefer **SNMPv3 authPriv** where supported and suitable, provision unique users/keys, update collectors, verify metrics/traps from authorized sources, revoke legacy communities, and track the monitoring window.

**SNMPv3 authNoPriv lacks confidentiality compared to authPriv.** SNMPv1/v2c community strings lack default transport encryption, requiring management-network isolation and migration plans; never treat a “long community” as equivalent protection.

### 9.2. Backups / Config Management

Config backups may rely on SSH, NETCONF, RESTCONF, or vendor APIs. When rotating:

- Ensure the **backup principal** lacks unnecessary full-admin rights.
- Update **vault references** rather than pasting passwords into scripts.
- Verify **scheduled runs + safe manual tests** produce complete encrypted backups.
- Retain pre/post backups within **policy scope and retention**.
- Never dump backups holding VPN PSKs/SNMP secrets into unapproved artifact stores.
- If tools pin SSH host keys, update trust only on **verified device identity changes**, never by disabling verification.

### 9.3. Network Automation Controllers

Automation stores credentials across inventory vars, controller stores, runbook params, CI environments, vaults, and caches. You must:

1. Inventory every **consumer + credential reference**.
2. Update the **secret store** rather than manually editing hundreds of plaintext playbooks.
3. Enforce **least-privilege automation roles** and management ACLs.
4. Cap **parallelism/retries** to prevent lockouts during rotation race conditions.
5. Run read-only **inventory/health validation** prior to config pushes.
6. Inspect **error logs** to ensure passwords never print.
7. Revoke old credentials only once clients migrate, barring urgent compromise containment.

**Automation succeeding with a stale cached session does not prove the new credential works.** Test **fresh authentication** with the new reference.

### 9.4. Wi-Fi Controllers, AP Enrollment, and PSKs

Distinguish:

- **Management administrator login:** accounts entering controller/AP UIs.
- **Wireless client PSK (WPA2/WPA3-Personal):** keys connecting clients to SSIDs; rotating disrupts client fleets.
- **Enterprise Wi-Fi identity (802.1X/EAP):** user/device identities, RADIUS/PKI lifecycles.
- **Controller–AP adoption/enrollment tokens/certificates:** onboarding APs to controllers.
- **Guest portal/admin/operator accounts:** portal/config roles.

This lesson focuses on **default device credentials**, not changing all Wi-Fi client PSKs in the same window. If **default/shared PSKs** are found, schedule a **separate controlled rotation** with client migration, site surveys, and rollbacks.

### 9.5. VPN, HA, and Site-to-Site Peer Secrets

Firewalls/VPNs may hold:

- Local/AAA admin accounts.
- VPN user accounts/certificates.
- Site-to-site **pre-shared keys** or certificates.
- HA peer trust/authentication.
- API tokens for controllers/monitoring.

These secrets carry **peer dependencies**. A VPN PSK requires two-sided coordination; changing one side drops the tunnel. HA credentials may sync via vendor rules; never blindly apply local-admin password workflows to VPN/HA secrets.

### 9.6. Cameras, Printers, NAS, and Service Protocols

In IoT/appliances:

- Separate **accounts may exist for web UI, RTSP, SMB, ONVIF, FTP, and vendor clouds**, each with distinct privileges.
- Camera stream accounts may be used by NVRs and VMS platforms.
- NAS backup credentials differ from console admins; NAS shares and snapshots carry separate access scopes.
- Printer scan-to-email/SMB credentials break if changed uncoordinated.
- Vendor remote support/cloud apps use **separate enrollment and tenant identities**.

Audit all **protocol-specific users**; rotating only the web admin password leaves RTSP/SMB/API accounts exposed. Disable unneeded services and isolate network segments.

### 9.7. BMC/IPMI and Out-of-Band Infrastructure

BMCs control **power, remote consoles, virtual media, and firmware**, making default credentials especially dangerous:

- Place BMCs on a **dedicated OOB network, blocking Internet and user LANs**.
- Replace with unique local credentials and named directory integration where supported.
- Disable unneeded **legacy cipher/auth modes** per vendor guidance.
- Audit user inventories, privileges, sessions, and virtual-media permissions.
- Rotate credentials upon ownership handoff, mainboard swap, or factory reset.
- Maintain **firmware updates** and recovery workflows without disabling OOB and losing incident recovery.

**Host OS logins and BMC logins are separate domains.** Changing Linux root passwords leaves default BMC logins wide open.

### 9.8. OT/ICS and Legacy Devices

Industrial environments carry constraints around **physical safety, uptime, vendor certification, and support lifecycles**. When immediate rotation is impossible:

- Assess **safety impact** and coordinate with owners/vendors per site procedures.
- Isolate management networks, enforcing **jump hosts/MFA** and restricted maintenance windows.
- Block unsolicited Internet/VPN access and monitor out-of-band.
- Maintain approved backups/recovery and firmware/hardware inventories.
- File time-bound exceptions/compensating controls and replacement roadmaps.
- Never trigger ad-hoc factory resets or firmware upgrades on live production lines.

**Preserve safe operations**: a legacy safety-critical device holding a default credential does not justify rotating its password mid-operation without formal procedures.

## 10. Embedding Credential Rotation into the Device Lifecycle

### 10.1. Credential Management Is Not a One-Time Event

A secure fleet requires **procurement → receiving → provisioning → operational maintenance → incident response → transfer/RMA → decommissioning**. Each stage carries distinct risks and evidence:

| Stage | Risk | Control |
| --- | --- | --- |
| Procurement/handoff | Vendor/installer retains shared secrets | Vendor requirements, unique initial credentials, contracts |
| Receiving | Label/serial/QR secrets photographed or emailed | Chain of custody, restricted inventories |
| Provisioning/ZTP | Devices use bootstrap accounts over broad management routes | Isolated staging, secure bootstrap, identity attestation |
| First production login | Default password unchanged or login from user VLAN | Enforced change and management ACLs |
| Operations | Credentials shared/copied into NMS scripts, owner shifts | Vaults, PAM, role separation, auditing |
| Firmware upgrades | Account/auth behavior shifts or resets to defaults | Staged testing, config/credential readback |
| HA member replacement | New node holds different or initial credentials | Per-member onboarding and verification |
| Incident / suspected leak | Shared secrets linger, sessions remain active | Scoped containment, revoke/rotate, impact assessment |
| DR restore | Old backups restore pre-rotation passwords/keys | Secure restore, post-restore credential audits |
| RMA/transfer | Devices shipped to vendors or transferred holding old secrets | Secure sanitization, token/cert revocation, physical custody |
| Decommissioning | Credentials and cloud enrollments remain valid | Revoke access, retire vault refs per policy, disposal records |

**Never mark a device permanently VERIFIED** if **factory resets, firmware recovery, controller re-enrollment, or DR restores** can revert it to initial credentials.

### 10.2. Secure Bootstrap and Zero-Touch Provisioning

Zero-touch provisioning (**ZTP**) scales onboarding yet introduces surfaces to guard:

- Which network does an **unconfigured** device join?
- How does it authenticate the **provisioning server**?
- Are bootstrap credentials/tokens **uniquely issued with tight scope/TTLs**?
- Do firmware/images/templates carry vendor **provenance/signatures**?
- Is staging protected against **rogue DHCP/DNS/provisioning endpoints**?
- Are deployment channels **encrypted and peer-authenticated**, not merely generic HTTPS?
- Post-bootstrap, is **initial access** revoked/rotated and OOB/AAA configured?
- Do logs confirm **device identity, owner, and final config version**?

~~~mermaid
flowchart LR
  RECEIVE["Receive device\nasset and serial check"] --> STAGE["Isolated onboarding\nnetwork"]
  STAGE --> ATTEST["Verify provisioning endpoint\nand device identity"]
  ATTEST --> BOOT["Bootstrap from approved\nimage and config"]
  BOOT --> ROT["Generate unique credential\nstore vault reference"]
  ROT --> HARD["AAA/MFA + management ACL\nTLS/SSH + logging"]
  HARD --> V["Readback and tests\nold access removed"]
  V --> PROD["Production enrollment\nowner and lifecycle review"]
~~~

Never place a newly reset device carrying factory credentials onto user or Internet networks hoping to change them quickly. **Staging isolation** blocks unauthorized access before hardening finishes.

### 10.3. Firmware Upgrades and Factory Resets

Upgrades/resets can alter:

- **Password policies and character lengths**.
- **Local admin/AAA fallback** behavior.
- **SSH host keys/TLS certificates** and required trust checks.
- Default enabled services/ports.
- Management ACLs, logging, SNMP, or API tokens.
- Save/commit/HA sync behavior.

Post-return checklist:

1. Verify **device identity**, firmware/version, and trusted recovery source.
2. Re-read account inventory and **initial/default** status.
3. Confirm **unique vaulted credentials** and right privileges.
4. Re-enable MFA/PAM/AAA, ACLs, and peer verification.
5. Check NMS/backups/automation, health, and traffic.
6. Re-record **rotation verification evidence** in the asset registry.

**Factory resets often revert devices to open configs or default management access.** Perform only with vendor runbooks, backups, business authorization, and isolated staging.

### 10.4. RMA, Hardware Replacement, and Ownership Transfers

When returning hardware for warranty or transferring ownership:

- Protect config/data potentially residing in **flash/SSD/NVRAM/TPM-like storage**.
- Execute **vendor-supported sanitization** per policy; verify serial/asset lifecycle.
- Revoke **cloud enrollments, device certificates, API tokens, VPN keys, and admin account references**.
- Remove the asset from NMS/PAM/AAA/monitoring allowlists.
- Update inventory/CMDB and link evidence; never reissue old vault secrets to another device.
- Replacement hardware must undergo **fresh onboarding**; never share local passwords just because the replacement reuses a hostname.

Even a **device-specific password** must retire from its lifecycle when the hardware leaves the organization—never just “rename the device in a spreadsheet”.

### 10.5. Risk- and Event-Driven Re-Evaluation

Rotation requires both **event-driven** and **policy-based reviews**:

- Suspected credential disclosure, lost device, unauthorized admin access.
- Staff/admins/contractors leaving teams with secret access.
- Ownership transfers or service/vendor integration shifts.
- Firmware upgrades/resets/DR restores.
- Discovering **shared/duplicate initial credentials** across the fleet.
- Over-privileged or unowned API tokens/service accounts.
- Security assessments uncovering overly broad vault permissions.
- Periodic review/rotation cycles per organizational risk and standards.

**Avoid rotating passwords overly often into predictable variants.** For managed passwords, prioritize **high-entropy unique secrets, MFA, and event-driven rotation**; when policy or devices mandate periodic rotation, automate via vaults without sacrificing entropy.

## 11. Post-Change Verification: Right Person, Right Secret, Right Path, Right Services

### 11.1. Building an Acceptance Matrix

| Layer | What to Verify | Evidence |
| --- | --- | --- |
| **Asset/identity** | Exact device and management endpoint | Device ID/serial/cert/host key |
| **Credential** | New unique secret works; old default/installer rejected | Auth tests/readback/revocation events |
| **Privilege** | Account holds only required role | RBAC/AAA role readback, approved read-only op |
| **Management route** | Only bastion/OOB/admin VLAN reaches device | ACL/firewall/SG, positive/negative network tests |
| **Peer security** | SSH/HTTPS server identity verified | Host key/TLS certificate checks |
| **AAA/MFA/PAM** | Named identity/approval/session audit active | IdP/PAM logs, AAA responses |
| **Dependents** | NMS, backups, automation, HA/VPN/Wi-Fi functional | Health, polling, backup outputs, peer sync |
| **Audit** | Auth/config changes logged without leaking secrets | Central logs/synthetic markers |
| **Durability** | Config persists across save/reboot/restore where safely tested | Readback/startup revision/approved validation |
| **Recovery** | OOB/break-glass usable | Approved recovery test |
| **Ownership** | CMDB/vault refs and `last-rotated` updated | Asset record/change ID |

**One successful login with the new secret checks only one cell**, proving nothing about old accounts, monitoring, HA, or remote bypasses.

### 11.2. Positive Tests

Examples:

~~~text
P01  Operator named account + PAM/MFA -> device SSH      EXPECT ALLOW
P02  Local emergency account via approved OOB            EXPECT ALLOW
P03  NMS read-only SNMPv3 poll                            EXPECT ALLOW
P04  Config backup through vault reference               EXPECT SUCCESS
P05  Automation read-only inventory/plan                 EXPECT SUCCESS
P06  HA standby management using intended account        EXPECT SUCCESS
P07  Central audit/identity events                       EXPECT RECEIVED
P08  Production data-plane business flow                 EXPECT UNCHANGED
P09  Management TLS/SSH host verification                EXPECT PASS
P10  Controlled post-restart readback (when authorized)  EXPECT PERSISTED
~~~

**P02 does not require logging into OOB with a single password shared across devices.** P10 must never reboot production devices without change approval.

### 11.3. Negative Tests

~~~text
N01  Old initial/installer credential                 EXPECT REJECTED
N02  Disabled default account                          EXPECT REJECTED
N03  Unauthorized device-management source network     EXPECT DENIED
N04  Read-only service account attempts config action  EXPECT DENIED
N05  Revoked API token                                 EXPECT REJECTED
N06  SNMP old community after migration                EXPECT REJECTED
N07  Admin login without required MFA/PAM               EXPECT DENIED
N08  Management through guest/client Wi-Fi segment      EXPECT DENIED
N09  API redirect to untrusted hostname                 EXPECT NO CREDENTIAL FORWARD
N10  Unverified SSH host key/TLS peer                    EXPECT BLOCK/REVIEW
~~~

**Do not run live N01/N02/N05/N06 against production** when risking lockouts/rate limits or lacking authorization. Substitute **issuer/account readback, synthetic test credentials, vendor state APIs, and non-invasive authorized checks**. A pre-auth **timeout** does not prove old passwords were rejected; separate **network deny vs. authentication reject** in evidence.

### 11.4. Verifying Configuration Persistence

Devices may separate **running configuration, startup configuration, saved configuration, or controller desired state**. Always:

- Post-change, **save/commit** using exact vendor syntax and verify responses.
- Read back account/AAA configs **directly on the target**.
- For controller-managed devices, check **actual delivered state**, not just controller intent.
- After firmware rollbacks/HA failovers, confirm initial credentials **were not restored**.
- When importing configs from older backups, inspect for **credential/version drift**.
- When restart tests are required, run them in planned **maintenance/sandboxes**.

A **GitOps source of truth** holding a credential reference does not prove the device received the new key; verify via device readback and fresh authentication.

### 11.5. Network Negative-Path Checks

Build a matrix:

| Source | Destination | Protocol | Expected |
| --- | --- | --- | --- |
| Bastion/OOB | Device management IP | SSH/HTTPS | Allow + authorized identity |
| NMS | Device SNMP management | SNMPv3 | Allow read-only |
| User VLAN | Device management | SSH/HTTPS | Deny |
| Guest Wi-Fi | Controller/AP management | HTTPS/SSH | Deny |
| Public Internet | Device management | Any management port | Deny |
| Unknown partner VPN | Device management | SSH/HTTPS | Deny |
| Approved CI runner | API management | Scoped TLS/API | Allow only required roles |
| IPv6 user subnet | Device IPv6 management | SSH/HTTPS | Deny unless approved |

Tests must originate from **approved vantage points** targeting authorized devices. If a device has no management IPv6, document the feature/scope instead of forcing traffic. If upstream firewalls deny, conclude only **end-to-end reachability denied**, not that device-local ACLs matched without evidence.

### 11.6. Verifying Audits Contain No Secrets

An appropriate event:

~~~json
{
  "event_id": "device-rotation-synthetic-001",
  "event_time": "2026-11-28T05:00:00Z",
  "asset_id": "sw-core-01",
  "change_id": "CHG-NET-CRED-003",
  "principal": "network-operator-17",
  "credential_reference": "vault-ref-001",
  "operation": "local-admin-credential-rotated",
  "result": "success",
  "scope": "device-only",
  "new_login_verified": true,
  "old_auth_revoked": true,
  "monitoring_healthy": true,
  "raw_secret_logged": false,
  "synthetic": true
}
~~~

Never populate `old_auth_revoked=true` merely because **rotation was requested**. It requires vendor state, issuer revocation, or controlled negative test evidence. Also avoid logging crackable password hashes into general SIEM stores.

### 11.7. Separating Credential Validity from Active Sessions

Some devices preserve **existing interactive sessions/API tokens/cookies** after a password changes:

- New passwords apply to **fresh logins**.
- Existing sessions may **persist** until timeout or explicit admin termination.
- Old API tokens may **keep working** unless explicitly revoked.
- AAA caches/tickets may carry **provider-specific expirations**.
- CLI line/vty sessions may require **explicit session revocation** per runbook.

During incidents, decide **whether active sessions must be terminated immediately**. Never assume password rotation instantly logs out all admins, yet avoid blindly clearing sessions on critical gear without assessment.

### 11.8. When Evidence Is Incomplete

Sample status:

~~~text
Rotation applied: yes
New login: verified
Old local account: still enabled (status unknown)
NMS: lost polling
HA peer B: not reachable for readback
Old API token: unreviewed

Decision: NOT VERIFIED
Next action: restore safe monitoring, readback peer B,
             identify and revoke stale access.
~~~

**Never close a finding** with “password changed” while dependencies or re-entry paths remain unchecked. Services may stay temporarily operational under compensating controls and escalation, while documenting residual risk.

## 12. Monitoring and Detecting Default Credentials Post-Hardening

### 12.1. Telemetry Sources

| Source | Useful Events | Limitations |
| --- | --- | --- |
| Device AAA/auth logs | Login success/fail, account, source, protocol | Weak shared-login attribution, clock skew |
| PAM/SSO/MFA | Operator, approvals, sessions, failures | Misses direct local bypasses outside PAM |
| Config change audit | Account/AAA/ACL/SSH/SNMP edits | Does not prove new auth works |
| Secret vault | Generation/checkout/rotation/revocation refs | Misses device runtime without readback |
| NMS/SNMP | Poll failures, reachability, metrics | NMS status may lag or cache |
| Backup automation | Config archive success/fail | Backup success does not prove old secret invalid |
| Network firewall/flow | Management reachability/attempts | Lacks password values/auth outcomes |
| EDR/host logging | Runner/management client activity | Does not cover all appliances |
| Cloud/controller audit | Enrollment/API/admin account edits | Eventual consistency and policy attachment |
| CMDB/inventory | Asset owners and verification status | May be stale; needs correlation |

Never store raw credentials in SIEM for detection. **Vault metadata + device account state + audited change outcomes** yield far stronger evidence than plaintext snapshots.

### 12.2. Detection Rules

| ID | Detection | Required Context |
| --- | --- | --- |
| DC-01 | New device enrolled without credential rotation record | Asset onboarding time, policy |
| DC-02 | Default/installer account enabled past onboarding SLA | Device model, vendor support, exceptions |
| DC-03 | Credential reference shared among unrelated devices | Vault/inventory, HA semantics |
| DC-04 | Same privileged account used fleet-wide without attribution | PAM/AAA logs |
| DC-05 | Rotation marked success, new-login test missing | Device readback/test evidence |
| DC-06 | Password rotated yet old account unexpectedly enabled | Vendor status/approval |
| DC-07 | API token used after planned revocation | API/device audit and client owner |
| DC-08 | NMS SNMP auth failures immediately post-rotation | Change time, NMS health |
| DC-09 | Backup job fails after credential change | Backup automation and config |
| DC-10 | High-risk management login from unexpected source | Firewall/PAM/device auth |
| DC-11 | Login attempt outside window with stale identity | Device/PAM session logs |
| DC-12 | Device management exposed to Internet or guest segment | Authorized routing/firewall checks |
| DC-13 | MFA/PAM disabled or local bypass expanded | AAA/config change audits |
| DC-14 | Account privilege escalated post-rotation | RBAC/role audits |
| DC-15 | SNMPv1/v2c community enabled where forbidden | Config inventory |
| DC-16 | Unknown local admin/service account appears | Per-device account diffs |
| DC-17 | HA member credential status diverges | Per-member readback |
| DC-18 | Factory reset / firmware recovery restores defaults | Device events + onboarding policy |
| DC-19 | Unusual vault checkout timing/scope | Vault/PAM/change tickets |
| DC-20 | Old credential appears in CI logs/config repos | Authorized secret scanner |
| DC-21 | Remote support enrollment/token active post-contract | Controller/vendor management audits |
| DC-22 | Device admin password expiry/exception overdue | Registry/review cycles |
| DC-23 | SSH/TLS peer verification disabled in automation | Config/repo reviews |
| DC-24 | Logging disabled alongside credential change | Independent audits/heartbeats |
| DC-25 | Default account reappears after DR restore | DR snapshots and post-restore audits |

**Never assume every detection is a compromise.** NMS auth failures post-rotation are usually config dependencies; alerts must separate **availability regressions** from **unauthorized login attempts**, though both require resolution.

### 12.3. Correlating Rotation with Functional Failures

~~~mermaid
flowchart LR
  A["Rotation event\nchange ID + asset"] --> C["Correlate by device,\nprincipal and time"]
  B["Vault / PAM\ncheckout + tests"] --> C
  D["NMS / backup / CI\nhealth + failure"] --> C
  E["Device auth + AAA\nand config audit"] --> C
  C --> F{"Impact and risk?"}
  F -- "Correct + all deps healthy" --> OK["Verify and close"]
  F -- "Auth denial / lockout" --> RE["Stop rollout and recover"]
  F -- "Old credential used" --> IR["Investigate stale client\nor misuse"]
  F -- "Coverage missing" --> GAP["Record unknown,\nrestore independent logging"]
~~~

A dashboard showing 0 unauthorized logins **means nothing** if device AAA logs aren't ingested or firmware drops logs. Measure **coverage** and heartbeats.

### 12.4. Metrics/SLOs

- **Credential coverage:** verified assets / in-scope assets.
- **Unique secret coverage:** truly per-device admin credential refs / required admin identities.
- **Overdue default accounts:** devices unrotated past onboarding windows.
- **Successful rotation rate:** % of changes completing new-login, old-revoke, and dependency checks.
- **Lockout/availability incidents:** rotations causing lost management or outages.
- **Time to rotate after exposure:** from confirmed leak to revocation/verified new access.
- **Break-glass audit rate:** % of uses backed by incident/approval/session evidence.
- **Vault secrets without owner:** secret records missing owner/expiry/review.
- **AAA/PAM coverage:** % of human admin paths using named identities/MFA, excluding approved exceptions.
- **Monitoring health:** % of devices retaining audit/NMS/backup post-rotation.

**Never report “100% passwords changed”** while inventory omits IoT/BMCs, shared credentials remain, or VERIFIED entries lack evidence.

### 12.5. When Negative Evidence Is Meaningful

If zero old login attempts occur post-rotation:

- That alone does not prove the old secret is invalid—perhaps nobody tried it yet.
- If readback shows the old account disabled/token revoked, confidence rises.
- If AAA/IdP/PAM/device logs are **healthy** across the window, absence of attempts carries operational weight, though it still does not replace revocation verification.
- If a factory reset or DR restore occurs after T2, status **must be re-verified**.

Distinguish **no abuse observed** from **old auth mechanism eliminated**.

## 13. Offline Lab: Planning and Verifying Credential Rotation for a Simulated Fleet

### 13.1. Objectives and Constraints

This lab focuses on **governance thinking, safety preconditions, and evidence**, using zero real default credentials:

- Build an **inventory** and classify credentials by device/account.
- Construct a **dependency graph** and safe rollout waves.
- Identify cases where **passwords changed yet remediation remains incomplete**.
- Define **positive/negative tests** by credential category.
- Correlate **vault/checkpoint/device audit/NMS/HA**.
- Distinguish **credential rotation applied** from **old credential access revoked**.
- Write **runbooks for lockouts, unsupported devices, and DR restores**.
- Flag scenarios requiring **HOLD_APPROVAL**, rather than rushing production changes.

All data is **synthetic**. Do not create common usernames paired with factory passwords, do not connect to Internet devices, and do not store real passwords in labs or worksheets.

### 13.2. Simulated Topology

~~~mermaid
flowchart TB
  P["Operator + MFA/PAM"] --> O["OOB/Bastion management"]
  O --> FW["Firewall HA\nfw-east-a, fw-east-b"]
  O --> SW["Core switch\nsw-core-01"]
  O --> WL["Wireless controller\nwlc-lab-01"]
  O --> BM["Server BMC\nbmc-lab-01"]
  O --> IOT["Camera/IoT\ncam-lab-01"]
  V["Secret vault\nrefs only"] -. "Credentials per asset" .-> O
  N["NMS + config backup\nread-only integration"] --> SW
  N --> FW
  CI["Automation controller\nscoped service role"] --> FW
  SIEM["Device auth / network flow / audit"] -. "Evidence" .-> O
  SIEM -. "Evidence" .-> N
~~~

**Do not simulate by connecting to live hardware.** Solve this on Markdown/worksheets and generate synthetic events offline.

### 13.3. Inventory Data

~~~yaml
lab_id: DEVICE-CRED-HARDENING-003
environment: training
devices:
  - asset_id: fw-east-a
    type: firewall
    tier: critical
    ha_group: fw-east
    credential_class: local-breakglass
    credential_status: DEFAULT_CONFIRMED
    recovery: oob-verified
    vault_ref: null
    dependencies: [ha-peer, pam, audit]
  - asset_id: fw-east-b
    type: firewall
    tier: critical
    ha_group: fw-east
    credential_class: local-breakglass
    credential_status: UNASSESSED
    recovery: oob-unknown
    vault_ref: null
    dependencies: [ha-peer, pam, audit]
  - asset_id: sw-core-01
    type: switch
    tier: high
    credential_class: snmpv2c-community
    credential_status: SHARED_OR_WEAK
    recovery: console-verified
    vault_ref: vault://lab/sw-core-01/snmp-ref
    dependencies: [nms, config-backup]
  - asset_id: wlc-lab-01
    type: wireless-controller
    tier: high
    credential_class: controller-local-admin
    credential_status: ROTATION_PLANNED
    recovery: console-verified
    vault_ref: vault://lab/wlc-lab-01/admin-ref
    dependencies: [ap-enrollment, guest-portal, audit]
  - asset_id: bmc-lab-01
    type: bmc
    tier: critical
    credential_class: local-admin
    credential_status: DEFAULT_CONFIRMED
    recovery: physical-verified
    vault_ref: null
    dependencies: [remote-console, hardware-team]
  - asset_id: cam-lab-01
    type: iot-camera
    tier: medium
    credential_class: web-ui-and-stream
    credential_status: UNASSESSED
    recovery: unknown
    vault_ref: null
    dependencies: [nvr, vms]
notes:
  - All assets and vault references are fictitious.
  - Secret values are intentionally absent.
~~~

**Do not treat `vault_ref=null` as proof of a default password.** It shows only a missing inventory reference; `DEFAULT_CONFIRMED` in this lab assumes an authoritative onboarding audit source.

### 13.4. Change Events Data

~~~json
[
  {"id":"L01","time":"2026-11-28T01:00:00Z","asset":"fw-east-a","event":"rotation_requested","change_id":"CHG-201","approved":true,"status":"planned"},
  {"id":"L02","time":"2026-11-28T01:05:00Z","asset":"fw-east-a","event":"local_password_changed","change_id":"CHG-201","status":"device_commit_success"},
  {"id":"L03","time":"2026-11-28T01:10:00Z","asset":"fw-east-a","event":"fresh_authorized_login","principal":"local-breakglass","result":"success"},
  {"id":"L04","time":"2026-11-28T01:12:00Z","asset":"fw-east-b","event":"rotation_skipped","reason":"oob_recovery_unverified"},
  {"id":"L05","time":"2026-11-28T01:15:00Z","asset":"sw-core-01","event":"new_snmpv3_user_configured","status":"committed"},
  {"id":"L06","time":"2026-11-28T01:20:00Z","asset":"sw-core-01","event":"nms_poll","credential":"new_snmpv3","result":"success"},
  {"id":"L07","time":"2026-11-28T01:22:00Z","asset":"sw-core-01","event":"old_snmpv2c_community","status":"still_enabled"},
  {"id":"L08","time":"2026-11-28T01:25:00Z","asset":"bmc-lab-01","event":"new_vault_secret_generated","secret_value_in_event":false},
  {"id":"L09","time":"2026-11-28T01:30:00Z","asset":"bmc-lab-01","event":"password_change_failed","reason":"unsupported_character","no_lockout":true},
  {"id":"L10","time":"2026-11-28T01:35:00Z","asset":"bmc-lab-01","event":"rotation_halted","reason":"platform_policy_review_required"},
  {"id":"L11","time":"2026-11-28T01:40:00Z","asset":"wlc-lab-01","event":"controller_admin_rotated","status":"commit_success"},
  {"id":"L12","time":"2026-11-28T01:45:00Z","asset":"wlc-lab-01","event":"ap_controller_adoption","result":"success"},
  {"id":"L13","time":"2026-11-28T01:50:00Z","asset":"cam-lab-01","event":"web_ui_password_rotated","status":"success"},
  {"id":"L14","time":"2026-11-28T01:55:00Z","asset":"cam-lab-01","event":"rtsp_service_account","status":"initial_credential_still_enabled"},
  {"id":"L15","time":"2026-11-28T02:00:00Z","asset":"fw-east-a","event":"pam_session_review","status":"old_session_not_verified"},
  {"id":"L16","time":"2026-11-28T02:05:00Z","asset":"fw-east-a","event":"config_backup_after_rotation","result":"success","secret_in_log":false},
  {"id":"L17","time":"2026-11-28T02:10:00Z","asset":"sw-core-01","event":"old_community_disabled","status":"readback_confirmed"},
  {"id":"L18","time":"2026-11-28T02:15:00Z","asset":"wlc-lab-01","event":"guest_portal_account","status":"shared_initial_credential_still_active"},
  {"id":"L19","time":"2026-11-28T02:20:00Z","asset":"fw-east-b","event":"ha_config_snapshot","credential_state":"unknown","sync_status":"healthy"},
  {"id":"L20","time":"2026-11-28T02:30:00Z","asset":"cam-lab-01","event":"nvr_stream_auth","result":"success_with_old_stream_account"},
  {"id":"L21","time":"2026-11-28T02:40:00Z","asset":"bmc-lab-01","event":"oob_management_acl","result":"restricted_to_admin_network"},
  {"id":"L22","time":"2026-11-28T02:50:00Z","asset":"fw-east-a","event":"device_audit","status":"rotation_recorded_without_plaintext"}
]
~~~

These are **synthetic logs**, not output from real products. **L02 is a commit**, L03 is fresh auth, L07 shows old SNMP still enabled prior to L17, and L19 does not confirm HA node local credentials.

### 13.5. Classification Exercise L01–L22

| Asset | Observed Successes | Gaps/Failures | Proposed Status |
| --- | --- | --- | --- |
| **fw-east-a** | Commit, fresh login, config backup, audit | Old sessions/revocation and HA peer B unverified | ROTATED_UNVERIFIED |
| **fw-east-b** | HA sync reports healthy | OOB recovery and local account state unknown | UNASSESSED / HOLD |
| **sw-core-01** | SNMPv3 + NMS polling, old community disabled readback | Verify SNMPv3 authPriv/role and other uses | Conditionally VERIFIED |
| **wlc-lab-01** | Controller admin rotated, AP adoption OK | Guest portal uses shared initial credential | PARTIAL |
| **bmc-lab-01** | New secret generated, ACL restricted | Password change failed, platform review needed | FAILED / EXCEPTION PENDING |
| **cam-lab-01** | Web admin rotated | RTSP/stream initial account still active | PARTIAL / NOT VERIFIED |

**`HA sync=healthy` does not prove local admin credentials match.** **Web UI password rotated** does not prove camera stream accounts are secure. **NMS poll success** does not prove the old SNMP community was disabled until L17.

### 13.6. Designing Remediation Waves

Simulated:

~~~text
Wave 0 (preflight):
  Validate all assets, owners, vault, OOB, and vendor limitations.

Wave 1 (low risk):
  sw-core-01: SNMPv3 authPriv migration/readback;
              old SNMPv2c community removal.

Wave 2 (application integrations):
  wlc-lab-01: identify separate guest portal account.
  cam-lab-01: migrate NVR/VMS RTSP account safely.

Wave 3 (critical):
  fw-east-a/b: verify per-member OOB and credential model;
               do not rotate both without staged recovery.

Wave 4 (vendor exception):
  bmc-lab-01: compatibility fix/firmware plan and
              compensating controls, no unsafe password retries.
~~~

In live environments, priority also depends on **Internet exposure and confirmed compromised credentials**. An Internet-reachable default BMC may require **immediate containment** even if rotation awaits a vendor fix.

### 13.7. Policy Gate Pseudocode

~~~text
function evaluateDeviceRotation(asset, change, evidence):
    if not asset.isOwnedAndAuthorized:
        return BLOCK("ownership/scope unknown")

    if not change.hasApprovedWindowAndRecoveryOwner:
        return HOLD("change approval or recovery incomplete")

    if not evidence.backupVerified or not evidence.oobOrRecoveryPlanVerified:
        return HOLD("lockout risk not controlled")

    if not evidence.uniqueVaultSecretForAsset:
        return HOLD("new credential not unique or not secured")

    if not evidence.deviceChangeCommitted:
        return PENDING("rotation not applied")

    if not evidence.newFreshLoginVerified:
        return PENDING("new authentication not verified")

    if evidence.oldAccessStillEnabledOrUnreviewed:
        return PENDING("previous access not revoked")

    if not evidence.dependencyHealthPassed:
        return PENDING("NMS, backup, API or business impact")

    if not evidence.managementACLAndAAAValidated:
        return PENDING("management route or identity coverage")

    if not evidence.haAndDRScopeValidated:
        return PENDING("not all target devices checked")

    return VERIFIED("credential lifecycle evidence complete")
~~~

This is **educational pseudocode** and modifies no devices. Real implementations must distinguish **vendor-specific readback, active sessions, HA/non-HA, user vs. service identities, audit integrity, and asynchronous propagation**. Never assume old access was revoked simply because a test field lacks logs.

### 13.8. 40-Test Suite

| ID | Scenario | Expected |
| --- | --- | --- |
| T01 | Inventory asset has no owner | HOLD, assign owner |
| T02 | Factory credential still enabled | Finding, remediation plan |
| T03 | Per-device initial secret unchanged | Review policy; do not equate with shared factory |
| T04 | One new password used across 30 devices | Reject fleet-shared design |
| T05 | Unique vault-generated credential per device | PASS generation policy |
| T06 | Real secret value pasted into ticket | Reject; security incident/data handling |
| T07 | Device model rejects generated character | Adjust supported policy after review, no mass retries |
| T08 | Password change committed, no new login yet | ROTATED_UNVERIFIED |
| T09 | New fresh authorized login OK | Positive test PASS |
| T10 | Old account still enabled | Finding/revoke or approved exception |
| T11 | Old auth rejected via controlled test | Evidence PASS per layer |
| T12 | Network timeout prior to auth | Do not count as old password rejection |
| T13 | Privileged shared admin still used by NMS | Separate service identity and least privilege |
| T14 | SNMPv3 authPriv OK, SNMPv2c still enabled | Partial; revoke legacy access |
| T15 | NMS polling fails post-rotation | Stop rollout and restore dependency |
| T16 | Config backup job uses old secret | Migrate vault ref; test backup |
| T17 | CI job log contains password | Scrub logs, rotate, and review exposure |
| T18 | New API token works, old token still valid | PENDING revoke |
| T19 | Local password changed, old session persists | Review session revocation policy |
| T20 | Device SSH host key unverified | Block/review endpoint identity |
| T21 | Management UI reachable from guest Wi-Fi | Network hardening finding |
| T22 | Management access only via bastion/OOB | Positive/negative network tests |
| T23 | AAA/MFA enabled yet direct local bypass open | Review access routes |
| T24 | AAA server offline, fallback behavior unknown | Test in sandbox, HOLD risky cutover |
| T25 | HA active admin changed, standby unverified | HOLD whole HA verification |
| T26 | HA sync healthy yet local accounts differ | Verify per-node separately |
| T27 | One device locked out, no OOB | Stop fleet rollout and escalate |
| T28 | Recovery uses factory reset | Re-provision in isolated staging per vendor runbook |
| T29 | Factory reset restores default identity | Re-onboard; do not mark pre-reset status valid |
| T30 | BMC password default yet OOB isolated | Still remediate/exception; isolation is defense |
| T31 | Camera web account changed, RTSP account old | Partial; migrate stream credentials |
| T32 | Wireless controller admin changed, SSID PSK unrelated | Do not change PSK without separate scope |
| T33 | VPN PSK changed one side, tunnel down | Planned coordinated peer recovery |
| T34 | Remote support vendor account still enabled | Scope/approval/expiry review |
| T35 | Device password rotated yet startup config unsaved | Verify persistence safely |
| T36 | Post-restore backup reintroduces old credential | Re-audit, rotate, and verify |
| T37 | Read-only monitoring account has full admin | Least-privilege finding |
| T38 | Device auth collector silent during rotation | Coverage gap, no automatic PASS |
| T39 | Old secret spotted in copied inventory spreadsheet | Handle exposure; rotate, purge copies |
| T40 | All new/old/HA/dependency/ACL/audit checks pass | VERIFIED with references and owner |

Scenarios T11/T24/T28/T33/T35 must be **simulated or tested on authorized gear inside approved maintenance**; never run credential spraying, forced lockouts, or factory resets on production just to complete a lab.

### 13.9. Evidence Report Template

~~~json
{
  "case": "CHG-NET-CRED-003",
  "asset": "fw-east-a",
  "credential_class": "local-breakglass",
  "default_status_before": "confirmed-by-onboarding-audit",
  "new_secret_reference": "vault-ref-fw-a",
  "raw_credential_in_report": false,
  "change_event": "L02",
  "new_login_evidence": "L03",
  "old_access_rejected": "unverified",
  "ha_peer_state": "unverified",
  "backup_health": "passed",
  "audit_health": "passed",
  "status": "ROTATED_UNVERIFIED",
  "next_action": "check sessions, revoke old access and verify fw-east-b",
  "owner": "network-security",
  "synthetic": true
}
~~~

This format focuses on **references and verification status**. Never mark **VERIFIED** while old access, dependencies, HA, or management paths remain unknown.

### 13.10. Post-Lab Discussion Questions

1. Why can **fw-east-a** not yet be accepted even though the password changed and new login succeeded?
2. Why can **fw-east-b** report healthy HA sync yet still not have safe local credentials?
3. To what extent has **sw-core-01** completed SNMP remediation, and what remains?
4. How does **cam-lab-01** demonstrate the difference between **web UI admin** and **RTSP/service credentials**?
5. Why is generating a new password for **bmc-lab-01** insufficient when the device rejects it?
6. When NMS fails post-rotation, what should you do before rotating other devices?
7. In a secret-free report, what evidence proves **old token revoked**?
8. Why prefer **per-device vault references** over one shared secret in a spreadsheet?
9. Which two **negative tests** can run safely on a network without replaying factory passwords?
10. When a DR restore brings back initial credentials, which evidence must be refreshed?

## 14. Incident Response: When Default Credentials Are Exposed or Abused

### 14.1. Distinguishing Configuration State from Intrusion Evidence

| Finding Level | Example | Supportable Conclusion |
| --- | --- | --- |
| **Exposure condition** | Shared factory account enabled, UI reachable | High risk; no evidence of use yet |
| **Suspected credential disclosure** | Password/config emailed or logged in CI | Requires containment/rotation and copy audit |
| **Authentication anomaly** | Login attempts from non-management IPs | Worth investigating; not necessarily successful |
| **Confirmed unauthorized login** | Device/PAM audit shows unauthorized principal logged in | Identity/control-plane access incident |
| **Confirmed unauthorized change** | Firewall/DNS/VLAN/route altered unapproved | Scope/impact investigation and containment |
| **Confirmed misuse/data impact** | Resource audit proves secret reading/exfil/traffic steering | Full IR per impacted assets/data |
| **Unknown due to telemetry gap** | Auth logs off or collector dropped data | Insufficient evidence; never report “no compromise” |

An unchanged default credential may demand high-priority remediation **even with zero successful logins**; however, classifying **misconfiguration** vs. **confirmed intrusion** must rest on evidence.

### 14.2. Runbook When Discovering a Device Using Default Credentials

1. **Confirm asset ownership and scope:** model, firmware, management interfaces, zones, accounts.
2. **Assess exposure:** Internet/user VLAN/partner VPN, privileges, remote services, HA, data sensitivity.
3. **Restrict access paths** if risk is high: management ACL/bastion/OOB, reduce external exposure under IR/change authority.
4. **Preserve evidence:** device/AAA/PAM logs, redacted config snapshots, identity/route changes, event times.
5. **Identify related credentials:** local admin, installer, SNMP, API, VPN, cloud support, and service accounts.
6. **Prepare vault unique secret, backups, OOB/recovery, and dependencies**.
7. **Rotate/revoke** per credential type via vendor-supported flows.
8. **Verify fresh authorized login, old access disabled, NMS/backups/HA/business health**.
9. **Assess potential abuse** during the exposure window via logs and config diffs.
10. **Increase post-remediation monitoring**, record owner/risk/expiry, and document evidence-based conclusions.

Never run Internet-wide password guessing to “assess exposure”; it may be unlawful, cause lockouts, or generate unnecessary intrusion activity.

### 14.3. Runbook When a Secret Leaks in Chat/Repos/Logs

If an **active device admin password** appears outside the secret vault:

~~~mermaid
flowchart TD
  A["Credential exposure reported"] --> B["Confirm scope/owner\nwithout copying raw secret"]
  B --> C["Restrict access / contain\nwhere risk warrants"]
  C --> D["Preserve source references\nand who could access"]
  D --> E["Generate unique replacement\nin approved vault"]
  E --> F["Rotate on affected assets\nusing approved recovery plan"]
  F --> G["Update consumers and\nrevoke old secret/sessions"]
  G --> H["Audit logins and changes\nduring exposure window"]
  H --> I["Remediate source leak\nrepo/chat/CI/backup retention"]
  I --> J["Positive/negative tests,\nmonitoring and sign-off"]
~~~

**Never paste the credential into an incident ticket** to prove it leaked. Record **asset, secret class, reference, location/recipients, exposure window**, and audit access. Deleting a chat message or log **never guarantees backups/indexes/forwarded copies are gone**; rotating/revoking is essential to invalidate the exposed credential.

### 14.4. Upon Confirming a Successful Unauthorized Login

Unauthorized management-plane logins can alter far more than credentials. Beyond rotating:

- Identify **actor/session/source/entry point** and time window.
- Audit **admin accounts/keys/API tokens**, local and AAA group memberships.
- Compare **running/startup configs** against approved baselines.
- Inspect **firewall/NAT/DNS/VLAN/routing/VPN/ACL** edits.
- Confirm **SNMP/telemetry/exporters** were not disabled or redirected.
- Assess **config backups, device certs/keys, and shared secrets** readable by that admin role.
- For suspected privileged compromise, consider **vendor-supported firmware/config recovery or device re-provisioning** rather than changing one password alone.
- Hunt **lateral impact** across devices sharing credentials.
- Audit NMS/backup/automation/CI credentials that could have been read.

**Changing a password does not remove a rogue NAT rule, new API token, or second local admin** created earlier. Incident response must include **config integrity verification**.

### 14.5. Blast Radius When Secrets Are Shared Across a Fleet

If the same installer/admin credential spans many devices:

1. Identify the **exact asset set** holding that credential, with owners and sensitivity.
2. **Contain high-risk management exposure** before or during rotation.
3. Group rollout waves by **model, firmware, OOB readiness, and HA/DR dependencies**.
4. Generate **unique per-device replacements**, never another shared password.
5. Watch **credential usage** from NMS/backups, separating valid clients from suspicious sources.
6. Post-rotation, verify **old shared credentials are rejected** via safe vendor controls.
7. Ensure **factory restores/RMA/staging** cannot reintroduce the old secret.
8. Audit **device config changes** across the exposure window.
9. Update CMDB/vault and offboard installer/vendor accounts.

You do not always need to **rotate every device in the exact same minute**: balance risk/availability, and on confirmed exploitation perform **emergency containment** on dangerous paths while cleanup proceeds.

### 14.6. Recovery When Credential Rotation Causes a Lockout

Common causes:

- **New password rejected** due to character limits, case/encoding, truncation, or commit/save failure.
- **AAA fallback** behaved differently from assumptions.
- ACL permitted management only over a route that just changed.
- PAM/MFA enrollment failed.
- **HA standby** missed the account change.
- Automation retried the old password, locking the account.
- Console/OOB lacked authorized personnel.

Distinguishing fault layers:

| Layer | Symptom | Safe Verification Step |
| --- | --- | --- |
| Network reachability | TCP timeout/route denied | Management ACL/route/HA/OOB status |
| Server identity | TLS/SSH host verification fails | Certificate/key/device identity; never skip verify |
| Authentication | Explicit login rejection | Account enabled, AAA source/password policy |
| Authorization | Login OK yet commands denied | Role/privilege/command authorization |
| Account lockout | Temporary auth rejection after retries | Vendor lockout status; halt retries |
| Controller sync | Active works, standby fails | Per-member credential/readback |
| Dependency | NMS/backup fails post-rotation | Consumer vault reference and logs |

**Halt repeated password retries** when suspecting a lockout. Never reach for factory reset first on core gear; let **OOB/vendor recovery and change authority** guide actions.

### 14.7. When Is Device Re-Provisioning Needed Instead of Just Password Changes?

Consider re-provisioning if:

- Privileged management access was confirmed compromised by an attacker.
- Firmware/config integrity is no longer trustworthy.
- Unexplained unknown admin accounts/API keys/routes exist.
- Default credentials sit in components unchangeable through normal config.
- Factory restores/DR backups risk reintroducing tainted configs.
- Security logging was disabled/tampered for a prolonged window.
- Multiple systems shared secrets and blast radius cannot be bounded.

Re-provisioning must use **trusted firmware/images, sanitized configs, unique credentials, scoped key/cert regeneration/revocation, secure bootstrap, and full network validation**. Never blindly re-import old unreviewed backups.

### 14.8. Evidence and Attribution

An incident report should include:

~~~text
Case: IR-DEV-CRED-SYNTHETIC
Asset/firmware/management context: ...
Credential class (no value): local administrator
Detection: shared initial credential confirmed
Exposure: management UI reachable from a partner network
Identity events: ... (known/unknown)
Configuration changes: ... (baseline diff reference)
Containment: management ACL narrowed
Rotation: unique vault ref assigned and applied
Old access: revoked/verified/unknown
Active sessions: reviewed/unknown
Dependent services: NMS, backup, HA status ...
Security impact: confirmed/suspected/not observed
Residual risks: ... owner and due date
Recovery evidence/approver: ...
~~~

Never state **“the attacker used the password”** merely because a device had a default account. When logs are missing, record **unknown** instead of claiming no abuse occurred.

### 14.9. When Can an Incident or Finding Be Closed?

At minimum:

1. **Default/shared credential is no longer valid** per vendor/account scope.
2. **Known unauthorized access paths** are closed or constrained.
3. **Other admin accounts/tokens/keys** have been audited if exposure evidence existed.
4. Config integrity/unauthorized changes were evaluated where warranted.
5. New authorized access and **business dependencies** PASS.
6. HA/OOB/recovery are confirmed.
7. NMS/AAA/PAM/config/audit logs have coverage.
8. Residual vendor/OT exceptions carry **risk owner, expiry, and compensating controls**.
9. **Reopen triggers** are set: old credential accepted, new unauthorized account, logging disabled, factory reset, unexpected cloud remote support login.

A **finding can be closed under an approved exception**, yet status must explicitly note **credential unchanged** rather than reporting VERIFIED.

## 15. Governance, Role Separation, and Long-Term Hardening Programs

### 15.1. RACI and Role Separation

| Role | Responsibilities |
| --- | --- |
| **Device owner** | Owns availability, business scope, approved access |
| **Network/platform operator** | Executes vendor-supported changes and reads back state |
| **Security architect/assessor** | Risk tiers, IAM/MFA/PAM, segmentation, and policy checks |
| **Secrets/PAM team** | Vault generation, checkout approvals, lifecycle/revocation |
| **NOC/monitoring** | NMS/backup/HA/traffic health and on-call |
| **Identity/AAA team** | TACACS+/RADIUS/SSO integration, sessions, and fallback |
| **Change manager** | Maintenance windows, approvals, rollback evidence |
| **Incident commander** | Emergency containment/risk acceptance on exposed credentials |
| **Vendor/OT engineer** | Safe recovery/firmware limits on specialized platforms |

One person may cover multiple roles in small organizations, yet **high-risk changes require independent review where policy dictates** and sufficient auditing for attribution.

### 15.2. State-Based Policy Instead of Verbal Confirmation

Control example:

~~~text
Policy:
  No network device enters production unless:
    owner assigned
    factory/installer identity lifecycle reviewed
    unique credential or approved central AAA is configured
    management interfaces are segmented
    recovery path documented
    vault reference exists when local secret is required
    fresh auth + old access + dependent health are validated
    logs and firmware baseline are checked

Exceptions:
    recorded with risk owner, compensating controls,
    expiry, vendor limitation and replacement plan
~~~

**Do not rely on a “password changed” checkbox**; enforce admission/provisioning gates backed by independent verification evidence.

### 15.3. Separating Credential Domains

Model:

~~~text
Human management:
  named PAM/SSO/MFA identities + scoped role

Local emergency:
  unique per-device vaulted break-glass account

Monitoring:
  read-only SNMPv3 / API identity, restricted source

Backup:
  scoped config access + encrypted backup storage

Automation:
  service credential / token with least privilege, managed TTL

Remote support:
  time-bound vendor access, explicit approval, audit

Device-to-device:
  HA/VPN/controller trust material, rotated per peer workflow
~~~

Never reuse **one root password** across all domains. Secrets with **different purposes** need separate rotation mechanics and owners.

### 15.4. Maturity Stages

| Level | Characteristics | Next Step |
| --- | --- | --- |
| **0 — Unknown** | Devices, accounts, owners lack inventory | Asset/management discovery |
| **1 — Manual** | Factory passwords rotated manually on onboarding | Vault and evidence-backed checklists |
| **2 — Managed** | Unique per device, CMDB, OOB, staged rotation | Dependency mapping, AAA/PAM |
| **3 — Audited** | SIEM, config readback, old-account verification | Automated drift/risk reporting |
| **4 — Lifecycle** | Event-driven rotation, ZTP/DR/RMA gates, managed exceptions | Continuous validation and full coverage |

Maturity is not a pass/fail certification; a **legacy IoT** fleet may retain exceptions on some assets while enforcing **segmentation, owners, and replacement roadmaps**.

### 15.5. KPIs and Executive Reporting

| Metric | Definition | Accurate Interpretation |
| --- | --- | --- |
| **Inventory coverage** | Devices with owner/model/mgmt path / total devices | Depends on CMDB denominator |
| **Default-credential remediation** | VERIFIED default credentials / total default findings | Never count ROTATED_UNVERIFIED |
| **Unique-secret adoption** | Unique local credential refs / required local accounts | Zero plaintext in reports |
| **AAA/PAM/MFA coverage** | Controlled named privileged sessions / total paths | Include direct local bypasses |
| **Recovery readiness** | Assets with verified OOB/recovery / critical assets | Not merely having OOB docs |
| **Dependency success rate** | Rotations passing NMS/backup/API checks / total | Tracks availability regressions |
| **Mean remediation time** | Finding to verified old-access revocation | Tracked by risk tier |
| **Open exceptions** | Active or overdue vendor/OT exceptions | Require owners and expirations |
| **Credential leak response time** | From disclosure to effective revocation | Requires provider-level evidence |
| **Post-reset revalidation** | Restored devices with fresh auth audits / restored devices | Prevents default reappearance |

**Never conflate “changed” with “verified”.** A device with a new secret whose NMS broke and whose old local account stays active has not passed hardening acceptance.

### 15.6. Periodic Recertification

Periodically per policy/tier and on trigger events:

1. Reconcile **device inventory + vault refs + active admin accounts**.
2. Review **AAA local fallback, PAM/MFA paths, remote support**.
3. Cross-check asset owners, departed staff, and access approvals.
4. Inspect **firmware, reset/DR restore/RMA events**.
5. Review logs for unauthorized logins/account edits.
6. Hunt **shared secrets, stale tokens, old SNMP communities**.
7. Test OOB/recovery per approved schedule.
8. Close or renew approved exceptions; never auto-extend indefinitely.

### 15.7. Preventing Fleet-Wide Lockouts by Automation

Automated password rotators must enforce:

- Prior **per-model/firmware compatibility tests**.
- Rate limits, bounded retries, and **stop-on-error**.
- **Staged waves** and concurrency respecting HA/sites.
- Never logging passwords in task args/logs.
- **Idempotency** anchored on evidence/reference state, avoiding resending stale secrets.
- **Least-scope privilege**, avoiding global admin where unneeded.
- Human-approved fallback when devices lack safe dual transitions.
- Device and dependent-service health gates.
- Recovery/incident escalation on partial execution.

If automation desyncs **vault values from device-accepted secrets**, halt and recover via **approved recovery paths** rather than guessing candidate passwords.

## 16. Operational Scenarios: Hardening Correctly Without Breaking Systems

### Scenario A — Rotating All Switches to One “Company Standard” Password

After an audit, an engineer replaces the shared factory password on 200 switches with one team-chosen password and reports 100% remediation.

**Analysis:** reduces factory-value exposure yet leaves a **fleet-shared secret**; leaking one device/config or one person knowing it compromises the entire fleet. Implement **unique per-device or per-principal credentials** in a vault, named AAA accounts, role separation, and auditing. Report **partial remediation**, not VERIFIED.

### Scenario B — Unowned Device

A warehouse access point stays online with no known managing team or credential record. Inventory flags it as “default suspected”.

**Analysis:** **suspected** is not confirmed. Gather CMDB/controller/physical-label and owner data per process; isolate management paths while unclear, identify vendor model/firmware, and onboard properly. Never test common passwords or reset live user-serving gear without approval.

### Scenario C — New Password Incompatible with Firmware

The vault generates a strong secret, yet a legacy appliance rejects special characters or silently truncates long strings. The operator assumes commit succeeded, and the new login fails.

**Analysis:** test **vendor-supported character/length behavior** on matching model/firmware pre-rollout. Halt the wave, recover via OOB, and generate a new secret with sufficient entropy within allowed characters. Never shrink to a short password or paste secrets in tickets to “debug”.

### Scenario D — Active Firewall Rotated, Standby Still Default

An HA firewall pair runs normally, yet the new local admin password was verified only on the active node; the standby has no console test.

**Analysis:** **HA sync health does not guarantee local accounts synced**, depending on firmware. Do not accept the full HA pair. Run per-member readbacks and OOB recovery checks; avoid unscheduled production failovers.

### Scenario E — AAA Disconnects Mid-Rotation

A router uses centralized TACACS+ with local fallback. During maintenance, the AAA server goes offline; neither named accounts nor the backup local account can log in as expected.

**Analysis:** confirm vendor behavior for **unreachable vs. explicit reject**, AAA server priorities, management ACLs, and break-glass. Test fallback in a lab rather than assuming every device falls back on all errors. Recover via OOB/vendor runbook without creating new shared admin passwords.

### Scenario F — NMS Stops Monitoring After SNMPv3 Cutover

A switch moves from SNMPv2c to SNMPv3, yet NMS still uses the old community; monitoring dashboards show the device offline.

**Analysis:** data plane may still run fine, yet **telemetry coverage dropped**. Update the NMS vault credential and SNMPv3 authPriv, verify polls/traps, then revoke the old community and audit. Never reopen SNMPv2c to all subnets just to “get data back”.

### Scenario G — Old SNMP Community Remains Active

Once SNMPv3 polling succeeds, the team forgets to disable the SNMPv2c community. Compliance marks “migrated to SNMPv3”.

**Analysis:** migration is incomplete—the old access path persists. Verify via readback and execute controlled retirement of the legacy community while restricting SNMP source ACLs. Mark **ROTATED_UNVERIFIED** or **PARTIAL**.

### Scenario H — Device Mixes Web Admin and API Tokens

A NAS rotates its UI admin password, yet backup jobs rely on an unreviewed API token holding read/write/delete rights across all data.

**Analysis:** UI logins and API tokens have **separate issuers/permissions/lifecycles**. Inventory token owners, scopes, and usage, and rotate/revoke if default/shared/compromised. Never declare all credentials secure just because one password changed.

### Scenario I — Camera Rotates Web Login While RTSP Retains Initial Credentials

An operator updates camera web UIs, yet VMS/NVR servers still authenticate streams via the installer account. Video streams continue normally.

**Analysis:** classify **web/RTSP/ONVIF/cloud enrollment** and integrations. Rotate/revoke stream accounts in coordination with VMS/NVR, verify physical-security recording and management ACLs, and avoid abruptly cutting live security cameras.

### Scenario J — Default BMC Local Admin Despite Changed OS Root Password

The server team claims hardening is complete after rotating Linux root. BMC/iDRAC/IPMI still holds its initial management identity on the OOB network.

**Analysis:** OS and BMC are **two separate control planes**. BMCs control power, virtual media, and consoles, requiring unique credentials, OOB restrictions, firmware hardening, vault/PAM, and auditing. OS password changes are insufficient.

### Scenario K — Cloud-Managed AP Retains Local Fallback

Access points use cloud SSO/MFA, yet each AP retains an unchanged local rescue login and client VLANs can reach its web UI.

**Analysis:** cloud MFA does not protect **direct local management paths**. Restrict management ACLs, set unique local credentials if vendor supports, and verify cloud enrollment/tenants and recovery paths.

### Scenario L — Wi-Fi Client PSK Rotated by Mistake

A ticket asks only to rotate the controller admin password. Automation instead rotates the Wi-Fi client PSK used by IoT gear, disconnecting clients.

**Analysis:** separate **device administrator credentials** from **wireless client authentication keys**. Rotating client PSKs requires its own plan, SSID grouping, client migration/rollback, and risk assessment.

### Scenario M — Site-to-Site VPN Tunnel Drops After One-Sided PSK Rotation

A firewall PSK leaks. The operator rotates the local side and forgets the peer, dropping DR and monitoring tunnels.

**Analysis:** PSKs are **shared peer secrets**, unlike local login passwords. Coordinate with peer owners and maintenance cutover windows, store in vault, verify tunnel/auth and data-plane routes, and revoke old material. On severe leaks, urgent containment follows IR authority.

### Scenario N — Password Rotation Leaves Existing Sessions Open

A device local admin password changes; a pre-existing remote support session retains admin rights until timeout.

**Analysis:** determine firmware session-invalidation behavior and policies to **kill/revoke active sessions** on suspected compromise. Gather evidence on sessions/remote support, not just the new password.

### Scenario O — Break-Glass Account Kept Uncontrolled on Paper

Operations stores a shared emergency password in an envelope accessible to many staff without access auditing.

**Analysis:** fallback remains vital, yet **per-device uniqueness, tamper-evident seals/access logs, dual control/MFA/PAM where suitable, and periodic audits/rotations** matter. For offline OOB lacking online vaults, establish an approved **offline emergency access process** rather than an unowned shared secret.

### Scenario P — Vendor Remote Support Account Never Expired

An integrator hands over systems while retaining an installer account; post-contract, the account stays enabled with an Internet-reachable portal.

**Analysis:** verify support contracts, owners, **time-bound privileged access**, account disable/revocation, network ACLs, and historical login/config audits. Never retain uncontrolled vendor access just in case “warranty support might need it”.

### Scenario Q — Camera Resets to Defaults After Power Loss

An IoT appliance hits a firmware bug restoring factory config on reboot, reactivating the initial account. Inventory still shows VERIFIED from months ago.

**Analysis:** verify **config persistence**, firmware/reset events, enrollment, and auto-remediation. Post-reset, **re-onboard inside an isolated segment**, verifying credentials and admin services. Tie VERIFIED status to **last verified revision/timestamp**, never permanently.

### Scenario R — Factory Reset Used to Fix a Login Failure

An operator loses remote access and immediately resets a core firewall to regain the default login without backups or a recovery window.

**Analysis:** wipes routes, VPNs, NAT, HA, and logs, causing a major outage. Halt and use **approved OOB/vendor recovery**. Factory resets apply only after full assessment of config/data loss, backups, downtime, and post-reset hardening.

### Scenario S — API Automation Uses Stale Session, Producing False Pass

The vault rotated passwords, yet the automation client kept a cached token/session; integration tests still PASS. When the session expires, batch config backups fail.

**Analysis:** tests must force **fresh auth** using the new credential reference rather than reusing sessions. Inspect token/session lifetimes and stale clients before revoking old access.

### Scenario T — Departed Staff Member Knew Shared Admin Password

Their personal SSO account was offboarded, yet multiple devices still hold an old shared local admin password known to that operator.

**Analysis:** offboarding must review **shared secrets and direct local access**. Rotate to unique per-device vault/PAM credentials, block direct network paths, and adopt named accounts. Disabling SSO does not invalidate local passwords.

### Scenario U — Device Backup Leaks Passwords into CI Logs

Config automation exports backups holding shared VPN PSKs and local credentials into internally public CI artifacts.

**Analysis:** this is **secondary credential exposure** caused by security workflows. Lock down artifact access, purge retention/copies, rotate exposed secrets per risk, move backups into encrypted restricted vaults, and ship only redacted metadata to SIEM.

### Scenario V — Operator Disables Certificate Verification on Script Error

After a firmware update, the management API certificate changes. The rotation script hits a TLS verification error; the operator sets “ignore certificate validation” to finish.

**Analysis:** risks sending new credentials to a spoofed peer. Verify device identity, certificate chain/SAN/PKI, and update trust properly. Never disable verification just to meet ticket deadlines.

### Scenario W — New Password Predictably Derived from Serial/Model

A script generates passwords by concatenating site name, serial, and year, calling them unique.

**Analysis:** string uniqueness **does not equal unpredictability**. Serials/models are easily gleaned from labels/inventories. Use a CSPRNG/vault generator independent of public asset attributes.

### Scenario X — OT Device Cannot Safely Rotate Credentials

Production-line control gear relies on a vendor service account where changing the password risks safety or operational certification.

**Analysis:** do not modify live production unilaterally. Enforce **network isolation, tightly controlled vendor maintenance access, physical controls, monitoring, signed exceptions, and replacement plans** with OT/safety owners. Log **exception approved** instead of faking rotation.

### Scenario Y — HA Failover Reactivates Legacy Management Credential

The active controller changed passwords while standby retained old configs; upon failover, an initial admin account becomes valid again.

**Analysis:** verify **per-device credential state and failover policy parity**, not just cluster health. Test during maintenance/DR game days and monitor for reappearance post-recovery.

### Scenario Z — Password Changed While Web UI Remains on Public Internet

A small-office router receives a very strong password, yet HTTPS management stays exposed directly to the Internet on unpatched firmware.

**Analysis:** rotation is **one layer**. Block public management, use VPN/bastion/MFA/OOB properly, patch firmware, and audit remote support. Strong passwords do not fix authentication bypasses or exposed management endpoints.

### Scenario AA — Network Rule Change Causes False Monitoring Failure

Post-rotation, NMS receives no SNMP replies because a firewall ACL was narrowed. Operations assumes the new SNMP password is wrong.

**Analysis:** separate **network reachability** from authentication. Check flows/ACLs/routes, SNMP auth responses, and NMS client identity. Never reopen management ACLs any-any to debug; fix exact sources/ports.

### Scenario AB — Monitoring Sees Failed Logins from Automation Post-Rotation

SIEM logs hundreds of failed logins from a registered automation controller IP right after an operator rotated an admin password.

**Analysis:** likely **stale credentials/configs** rather than external brute force, yet still risks lockouts and telemetry noise. Halt job retries, fix vault references, validate new auth, then revoke old access. Correlate with change IDs without blindly whitelisting all automation IP alerts.

### Scenario AC — Device Sold/Transferred Still Bound to Controller

An old AP moves to another unit; local credentials changed, yet enrollment tokens/certificates and the cloud controller tenant still point to the prior organization.

**Analysis:** transfers require **sanitizing/revoking enrollment/trust material**, updating owners/CMDB/vault, and re-onboarding under the new tenant. Local password changes alone are insufficient.

### Scenario AD — Dashboard Reports 100% by Ignoring Unvaulted Devices

Reports count only vaulted routers/switches, omitting cameras, BMCs, and printers, claiming all credentials rotated.

**Analysis:** broken denominator. Metrics must span **all in-scope inventory devices and credential types**, reporting **UNKNOWN/unassessed** and exceptions. Never equate absent records with completed hardening.

## 17. Default Credential Control and Acceptance Checklist

### 17.1. Pre-Deployment

- [ ] Captured **asset ID, model, firmware, owner, zone, location, and management interfaces**.
- [ ] Identified **account/credential category**: local, AAA, SNMP, API, SSH keys, VPN, certificates, remote support.
- [ ] Distinguished **shared factory default, per-device initial, installer shared, service identity, and break-glass**.
- [ ] Recorded **confirmed/suspected/unassessed** state without guessing from usernames.
- [ ] Secured **change approval, maintenance window, and recovery owner**.
- [ ] Verified **complete, protected, restorable backups**.
- [ ] Confirmed safe **OOB/console/break-glass paths** and vendor recovery procedures.
- [ ] Checked **HA/DR** and local credential sync semantics.
- [ ] Inventoried **NMS, SNMP, backup, automation, wireless, VPN, cloud vendor, and API** dependencies.
- [ ] Verified password length/character rules and firmware limits.
- [ ] Prohibited Internet-wide credential probes, login spraying, or unapproved resets.

### 17.2. Generating and Storing New Credentials

- [ ] New secrets generated via **CSPRNG/vault generator**, never derived from serials/hostnames/names.
- [ ] Secrets are **unique per device/account** or replaced by named central AAA per policy.
- [ ] Complies with **vendor password policies** while maintaining policy entropy.
- [ ] Stored with **vault reference, owner, privilege, purpose, environment, and rotation record**.
- [ ] Human admins use **named identities, MFA/PAM, and RBAC** where supported.
- [ ] Monitoring/automation use **least-privilege service credentials**, never shared full-admin logins.
- [ ] Local break-glass accounts are **restricted/audited**, recovery-tested, and asset-unique.
- [ ] Never placed **secret values** in tickets, chat, email, CI logs, scripts, or source repos.
- [ ] Vault enforces **RBAC, approvals, checkout/session logging, and backup/DR** per risk.
- [ ] Passwords, API tokens, SNMP keys, SSH keys, and certs maintain **separate lifecycles** and owners.

### 17.3. Management Plane Hardening

- [ ] Device management restricted to **management VLAN/OOB/bastion** per design.
- [ ] **Guest/user/public Internet** have zero direct management reachability outside approved exceptions.
- [ ] SSH/HTTPS preferred; **plaintext Telnet/HTTP** disabled absent documented controls.
- [ ] Device **TLS/SSH peer identity** verified, with no permanent `verify=false`.
- [ ] **AAA/TACACS+/RADIUS** and local fallback configured per vendor support.
- [ ] MFA/PAM enforced on **all required human admin paths** without policy bypasses.
- [ ] Local/AAA accounts hold accurate roles and **least privilege**.
- [ ] API/admin source allowlists restrict source/protocol/port.
- [ ] SNMPv3 authPriv preferred; SNMPv1/v2c eliminated where feasible.
- [ ] Firmware/auth features reviewed and patched per lifecycle.
- [ ] Central audit and config-change logging active without logging raw credentials.

### 17.4. During Rotation

- [ ] Verified **exact device/firmware/HA member/account** prior to action.
- [ ] Applied new credential via **vendor-supported UI/API/CLI** within approval scope.
- [ ] Properly **saved/committed** configs; change event audited.
- [ ] Performed **fresh authorized authentication** with new credential.
- [ ] Verified new principal holds accurate role/authorization without excess admin rights.
- [ ] Migrated automation/NMS/backup/VPN/other integrations to new references per dependencies.
- [ ] **Old accounts/tokens/keys/communities** disabled/revoked appropriately rather than merely renamed.
- [ ] Reviewed existing sessions and provider revocation/TTLs per incident/risk.
- [ ] Halted mass retries on login failures to prevent lockouts.
- [ ] Enforced **canary/waves, stop-on-error**, and clear accountability.

### 17.5. Post-Rotation

- [ ] Fresh login over **approved management path** PASSES.
- [ ] Old initial/default access rejected via **safe vendor readback/controlled tests**.
- [ ] No policy-violating installer/guest/hidden service accounts remain.
- [ ] Local break-glass/OOB access confirmed within required scope.
- [ ] NMS/SNMP polling, syslog, config backups, and automation operate cleanly.
- [ ] Data-plane traffic, HA sync/failover readiness, Wi-Fi/VPN, and dependencies unharmed.
- [ ] Management ACL denial/positive tests PASS on IPv4/IPv6 if in scope.
- [ ] Running/startup/controller configs read back; zero default state remains.
- [ ] Vault metadata/CMDB/change records updated with **zero raw secrets**.
- [ ] Zero secrets leaked via automation logs/config backups.
- [ ] If partial/unverified, **never mark VERIFIED**; log action with owner/expiry.

### 17.6. Incident/Exception Handling

- [ ] Assessed exposure window and copies for suspected/confirmed leaks.
- [ ] Enforced **containment of unauthorized management paths** on high risk.
- [ ] Inventoried and remediated all devices sharing an exposed secret per blast radius.
- [ ] Investigated confirmed unauthorized logins for **config integrity, accounts, tokens, NAT/DNS/route edits**.
- [ ] Audited active sessions/token issuers and dependent service identities.
- [ ] Scheduled **trusted vendor re-provisioning** where integrity is uncertain.
- [ ] Unrotatable legacy/OT devices hold **approved exceptions, compensating controls, replacement plans, and safety owners**.
- [ ] Factory resets/firmware recovery/DR restores trigger **credential revalidation**.
- [ ] Partial failures and lockouts have **runbooks, evidence, owners, and recovery actions**.
- [ ] Configured **reopen triggers** for old access accepted, unexpected accounts, vault leaks, resets/re-enrollments.

### 17.7. Acceptance Matrix

| Control | Required Evidence | PASS When |
| --- | --- | --- |
| **Inventory** | Asset owner, model, account types, management surfaces | No in-scope credential class overlooked |
| **Uniqueness** | Vault-generated per-device refs + policy check | No shared predictable secrets used |
| **New identity** | Fresh authorized login and right role | New credential holds accurate privileges |
| **Old identity** | Disabled account/revoked token/vendor state/test | Old default/shared access unusable |
| **Transport** | TLS/SSH peer verified, no plaintext management | Secrets traverse only verified endpoints |
| **Network isolation** | Bastion/OOB/ACLs and negative tests | Unauthorized management paths denied |
| **AAA/PAM/MFA** | Identity/session logs + fallback tests | Named human access controlled |
| **Dependencies** | NMS/backup/automation/VPN/Wi-Fi tests | No monitoring/business outage |
| **HA/DR** | Per-member/restore readback | No default reappearance on failover/restore |
| **Auditing** | Device/Vault/PAM/CI events without secrets | Full traceability and zero secondary leaks |
| **Recovery** | OOB/console, backups, vendor procedures | Lockouts recoverable safely |
| **Governance** | Change ID, owner, exception expiry, metrics | Clear scope, approvals, and follow-up |

**Never let one passing row substitute for another**: rotating a password while leaving a public UI open or an installer account active leaves hardening incomplete. Legacy devices with exceptions may remain operational under risk acceptance, yet must report **EXCEPTION_APPROVED**, never VERIFIED.

### 17.8. Minimum Acceptance Record

~~~yaml
change_id: CHG-NET-CRED-003
asset_id: fw-east-a
credential_category: local-breakglass
change_approved: true
secret_reference: vault-ref-fw-a
raw_secret_stored_here: false
new_access_test: PASS
old_access_revoke: PENDING
session_revoke_review: PENDING
management_acl_test: PASS
ha_peer_readback: PENDING
nms_backup_health: PASS
audit_logging: PASS
overall_status: ROTATED_UNVERIFIED
owner: network-security
required_follow_up:
  - verify old sessions no longer authorize
  - verify standby credential status and recovery
synthetic: true
~~~

**Intentionally NOT VERIFIED**: while old access and HA checks stay pending, the change is not closed security-wise even without service downtime.

## 18. Design Exercises and Review Questions

### 18.1. Design Exercise: Enterprise-Wide Default Credential Program

Suppose an enterprise runs:

~~~text
Production:
  10 HA firewall pairs (remote admin + VPN + API)
  80 switches/routers (SNMP, SSH, config backup)
  120 APs under 3 wireless controllers
  60 BMC management interfaces
  200 IoT cameras and 15 NVRs
  12 NAS/backup appliances
  8 isolated OT/legacy gateways

Identity and management:
  Central SSO/PAM with MFA and TACACS+/RADIUS
  Dedicated OOB/bastion network
  Vault (passwords and API token references)
  Central NMS, config backup and IaC automation
  CI and central syslog/SIEM

Current problems:
  Some devices still use installer credentials
  One shared local admin password spans multiple sites
  Several API tokens and SNMP communities have no owner
  Standby HA nodes have not been checked
  OT equipment cannot be restarted in business hours
  Camera streams rely on undocumented service accounts
~~~

**Design requirements:**

1. Build an inventory with **asset owners, models/firmware, management surfaces, credential types, last-rotation status, dependencies, and OOB**.
2. Separate **shared factory defaults, installer accounts, unique per-device initial secrets, and unknowns**.
3. Prioritize remediation by **exposure, privilege, blast radius, and availability**.
4. Propose a **vault/PAM/MFA/AAA + unique local emergency credentials** architecture.
5. Design a **staged rollout** by site/model/HA pair with stop-on-error.
6. Build a **dependency graph** across SNMP/NMS/backup/automation/Wi-Fi/VPN/NVR.
7. Define vendor-compliant CSPRNG/secret policies, avoiding serial-derived passwords.
8. Specify handling of **local accounts vs. centralized AAA** and fallback testing.
9. Write a **per-device verification checklist** avoiding shared test passwords.
10. Design **management ACLs/segmentation**, covering guest Wi-Fi, IPv4/IPv6, and OOB.
11. Propose **configuration and secret backup protection** with readback/recovery.
12. Plan **SNMPv2c → SNMPv3 authPriv** migration with NMS validation.
13. Separate **controller admin** and **Wi-Fi client PSK/802.1X** into distinct workflows.
14. Plan for **BMC/OT legacy** vendor limits and exception expirations.
15. Address **HA standbys, DR restores, and RMA/factory resets** reintroducing defaults.
16. Design **SIEM monitoring** for auth, account edits, old token usage, and missing telemetry.
17. Write an **incident runbook** for credential leaks and shared-secret blast radius.
18. Choose fair KPIs spanning the **entire inventory**, separating VERIFIED/PARTIAL/EXCEPTION.
19. Draft a **change acceptance record** using references without raw credentials.
20. Define **when to HOLD_APPROVAL, conditionally accept, or mark VERIFIED**.

**Pass criteria:** prove new credentials are **unique, strong, and governed**, old access is invalidated, **human/machine identities are role-separated**, management paths are restricted, dependencies and HA/DR stay stable, and evidence leaks zero secrets. Never equate “long passwords” with comprehensive policy.

### 18.2. Self-Check Questions

**Question 1.** Why are default device credentials risky?

*Hint:* Often shared/widely known, granting admin access wherever interfaces are reachable.

**Question 2.** How does a factory shared password differ from a per-device initial secret?

*Hint:* Shared hits multiple devices at once; per-device unique carries label/distribution/lifecycle risks without inherently being shared across devices.

**Question 3.** Is migrating all devices to one shared company password acceptable hardening?

*Hint:* No. Fleet-wide blast radius, weak attribution, and painful offboarding persist.

**Question 4.** Why do CSPRNGs and entropy matter?

*Hint:* Reduces predictability; avoids deriving from sites, serials, or public attributes.

**Question 5.** Is a unique string combining hostname and year truly unpredictable?

*Hint:* No; the pattern is guessable even if values differ per device.

**Question 6.** Why keep passwords out of CLI arguments and CI logs?

*Hint:* Exposed via process lists, shell history, artifacts, and monitoring.

**Question 7.** Which fields belong in a vault record besides the secret value?

*Hint:* Asset ID, principal, purpose, scope, owner, privilege, rotation/audit/checkout metadata, and references.

**Question 8.** Are login passwords, SSH host keys, and TLS server certificates interchangeable?

*Hint:* No. They authenticate different entities/directions and carry separate lifecycles.

**Question 9.** What risks do SNMPv2c communities pose?

*Hint:* No default confidentiality protection; abusable depending on community rights.

**Question 10.** How does SNMPv3 `authPriv` improve on `authNoPriv`?

*Hint:* `authPriv` adds payload confidentiality/encryption alongside auth/integrity, per supported algorithms.

**Question 11.** Is rotating a camera's web UI admin password enough?

*Hint:* RTSP/ONVIF/NVR/vendor cloud/service accounts may still remain.

**Question 12.** Is BMC admin equivalent to OS root?

*Hint:* No. BMC is a separate management plane controlling the host hardware.

**Question 13.** What role should local break-glass accounts play?

*Hint:* Emergency/recovery access when AAA fails—unique, scoped, controlled, never used daily.

**Question 14.** Why avoid bulk-rotating an HA firewall pair untested?

*Hint:* Local credential sync, OOB, and AAA semantics may differ, locking out both members.

**Question 15.** Do AAA/PAM/MFA automatically protect direct local device logins?

*Hint:* Only if all access routes are controlled; direct bypasses require ACLs/disabling/monitoring.

**Question 16.** Does changing a password automatically kill existing admin sessions?

*Hint:* Not necessarily; depends on firmware/provider session invalidation.

**Question 17.** Why is a fresh login required for acceptance?

*Hint:* Old sessions or cached tokens can produce false passes.

**Question 18.** If an upstream firewall drops an old credential attempt, does that prove the auth backend rejected it?

*Hint:* No. Network deny differs from authentication rejection.

**Question 19.** What cautions apply to negative login tests?

*Hint:* Lockouts, rate limits, SIEM noise, scope/authority; avoid mass probing.

**Question 20.** Why verify backups and OOB recovery before rotation?

*Hint:* Enables safe recovery on login failure without factory resets or outages.

**Question 21.** Does NMS going offline after rotating SNMP keys mean the data plane is down?

*Hint:* Not necessarily; likely monitoring authentication or ACL issues.

**Question 22.** If SNMPv3 works while SNMPv2c communities stay enabled, what is the status?

*Hint:* Incomplete security migration; legacy path persists.

**Question 23.** How do API token lifecycles differ from login passwords?

*Hint:* Separate scopes, issuers, TTLs, and revocations; can coexist with passwords.

**Question 24.** Why is HTTPS management with `verify=false` dangerous?

*Hint:* Fails to authenticate the peer; secrets may be sent to a rogue server.

**Question 25.** Why does changing a device password not eliminate public management exposure?

*Hint:* Network reachability/ACLs and firmware auth bypasses are separate layers.

**Question 26.** Does a common account name prove the password is still default?

*Hint:* No; requires onboarding, vendor state, or credential lifecycle evidence.

**Question 27.** Does healthy HA sync mean local passwords synced?

*Hint:* Not guaranteed; verify vendor semantics and per-node readbacks.

**Question 28.** Why give legacy IoT/OT exceptions rather than forcing live rotations?

*Hint:* Safety, uptime, vendor certification, and recovery limits; compensate and plan replacement.

**Question 29.** What can a factory reset do to hardening?

*Hint:* Restores default credentials/ports/logging/ACLs and wipes network configs.

**Question 30.** What must be verified for ZTP/secure bootstrap?

*Hint:* Device/endpoint identities, isolated staging, token scope/TTL, trusted images, credential revocation.

**Question 31.** If NMS/backups still use old passwords, what is the rotation status?

*Hint:* Unmigrated dependencies mean old access may persist; not VERIFIED.

**Question 32.** Why is offboarding a user from SSO insufficient if they knew a shared local admin?

*Hint:* Local passwords exist outside the IdP; rotate uniquely and restrict management ACLs.

**Question 33.** When finding a default credential, can you conclude an attacker used it?

*Hint:* No. Misconfiguration/exposure differs from confirmed unauthorized logins.

**Question 34.** When a device admin account is used unauthorized, what else must be checked beyond rotation?

*Hint:* Config integrity, accounts/API tokens, routing/NAT/DNS, auditing/logging, and shared blast radius.

**Question 35.** Why avoid logging full device configs into SIEM?

*Hint:* May expose VPN PSKs, tokens, password hashes, keys, and sensitive topology.

**Question 36.** Do “0 failed login alerts” matter when the collector is offline?

*Hint:* No. Zero events during a logging outage is a coverage gap.

**Question 37.** Which KPI is better than “number of passwords changed”?

*Hint:* VERIFIED per scoped credential + old revocation + dependency/HA checks against full inventory denominator.

**Question 38.** Is changing credentials sufficient before sending a device for warranty RMA?

*Hint:* Requires sanitization, revoking enrollments/tokens/certs, removing from controllers/vaults, and chain of custody.

**Question 39.** When automation locks out multiple devices, what is the first step?

*Hint:* Halt rollout/retries, preserve state, and use approved recovery paths rather than brute-forcing.

**Question 40.** When can a device credential be marked VERIFIED?

*Hint:* Unique/new authorized access confirmed, old access revoked, privilege/network controls, dependencies/HA/recovery/audits PASS, and complete evidence recorded.

### 18.3. Post-Rotation Audit Analysis Exercise

~~~text
08:00  CHG-501 approved for fw-ha pair local emergency credentials
08:10  vault: unique replacement generated for fw-a
08:12  fw-a: local account password change committed
08:15  fw-a: fresh authorized login succeeds from OOB
08:17  fw-b: HA sync shows healthy, local account state unknown
08:20  NMS: polls to fw-a successful
08:22  backup: config backup successful, secret value not in logs
08:30  PAM: old privileged session remains open on fw-a
08:40  fw-a: management HTTPS reachable from guest segment
08:45  automation: still using a separate privileged API token
08:50  SIEM: central log collector receives 0 events, heartbeat offline
09:00  Change owner requests VERIFIED and closure
~~~

**Requirements:**

1. List **three pieces of evidence** showing partial rotation succeeded.
2. Explain why **HA healthy** is insufficient to conclude `fw-b` rotated its local secret.
3. Classify the lingering **old privileged session** by security exposure and vendor revocation behavior.
4. Why is **guest-segment management HTTPS reachable** still a finding despite a strong password?
5. Must the API token at 08:45 be migrated if the ticket covered only local emergency credentials? When should scope expand?
6. How does the 08:50 SIEM heartbeat outage change **evidence confidence**?
7. Distinguish **ROTATED_UNVERIFIED** from **VERIFIED** at 09:00.
8. Build a three-step plan with owners/approvals to close gaps without causing an HA lockout.
9. Propose positive/negative tests **without using factory passwords over unauthorized networks**.
10. Write a brief report covering **facts, remaining risks, next actions, and expected acceptance evidence**.

**Guided answer:** `fw-a`'s new credential applied and fresh login succeeded; NMS and backups PASS. However, **`fw-b` local accounts remain unverified, an old session persists, guest-segment management is exposed, a privileged API token is unreviewed, and SIEM is offline**. Do not mark the full HA pair **VERIFIED**. Perform **per-member readbacks, session/management ACL reviews, API access classification, and restore logging**, then re-test.

### 18.4. Exercise Comparing Two Remediation Plans

**Option 1:** create one very long password shared across all switches, run one overnight rotation script without OOB recovery, leave NMS on the admin account, and mark success when CLI returns 0.

**Option 2:** inventory assets and consumers, generate separate vault secrets, roll out by models/waves, verify OOB/backups, rotate via vendor-supported procedures, use named AAA/PAM for humans, separate NMS roles, read back device/HA state, migrate automation, revoke old access, and verify business flows and audits.

Analyze across **blast radius, traceability, entropy, recovery, dependencies, approvals, verification, and residual risk**. Option 2 carries higher prep overhead yet delivers **verifiable security outcomes**, curtails mass-lockout risks, and governs lifecycles. Not every device supports all AAA/MFA features; handle gaps via **documented exceptions/compensating controls**.

## 19. Summary

- **Removing default credentials is a mandatory risk-driven hardening step**, yet means far more than changing one password. Understand **factory shared, per-device initial, installer, service, API token, SNMP, SSH key, VPN PSK, TLS/cert, and recovery identities** with distinct lifecycles.
- **Never replace shared default passwords with a shared company password.** Prefer **unique high-entropy CSPRNG secrets stored in a vault** with owners, scopes, audits, and rotation records.
- **Authentication, authorization, and network reachability are three separate layers**: strong passwords do not close public management interfaces, fix admin privileges, or patch firmware auth bypasses.
- **Management VLAN/OOB/bastions, MFA/PAM, named AAA identities, least privilege, SSH/TLS peer verification, logging, and segmentation** protect before and after rotation.
- **Safe rotation demands preflight:** exact device/firmware, backups, OOB/recovery, rollback owner, window, HA semantics, and dependency inventory; lacking recovery paths, **never rotate blindly in production**.
- **Staged rotation** starts with unique vault credentials, applies via vendor-supported methods, verifies **fresh authorized logins**, migrates NMS/backup/API/Wi-Fi/VPN integrations, and **revokes old accounts/tokens/sessions** per platform support.
- **Positive tests never replace negative tests.** A working new login does not prove old credentials died; a pre-auth network timeout does not prove the backend rejected old passwords.
- **HA/DR and resets/re-provisioning** require per-device checks: standbys, factory restores, firmware upgrades, ZTP, and vendor support can all restore initial credentials.
- **IoT, BMCs, and OT** often hold secondary management planes/credentials or safety constraints; inventory web/RTSP/controller/BMC surfaces, use vendor workflows, and record approved exceptions when unrotatable.
- **Credential leaks or unauthorized management logins** require assessing **config integrity, routing/NAT/DNS/firewall edits, other accounts/keys, and shared fleet blast radius**—not merely resetting one password.
- **Post-rotation monitoring** must fuse **device auth/config audits, PAM, vaults, NMS, backups, management firewalls, and collector health**; zero alerts during a collector outage is not safety.
- **Acceptance requires per-credential/asset evidence**: default access eliminated, new access works, privileges/management routes accurate, dependencies healthy, OOB/HA ready, and audits/owners intact. Unchecked items must stay **ROTATED_UNVERIFIED or EXCEPTION_APPROVED**, never painted VERIFIED.
- The ultimate goal is not **“100% clicked change password”**, but **eliminating unauthorized initial management access, ensuring credentials are governed and revocable, preserving infrastructure availability, and keeping security state verifiable across the entire device lifecycle**.
