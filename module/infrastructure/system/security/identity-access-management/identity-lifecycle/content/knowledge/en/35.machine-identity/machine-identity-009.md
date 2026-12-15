# Compromised or Uncontrolled Devices: Detecting, Isolating, and Recovering Machine Identities in IAM

> **Chapter: Machine identity.** An **uncontrolled device** is a situation in which a device, server, virtual machine, node, endpoint, IoT/OT device, or other machine entity **no longer resides within the governance and trust tier required by the organization**, or evidence indicates its machine identity, keys, certificates, sessions, or access rights have been hijacked or abused. "Loss of control" may involve **physical loss, compromise, leaving management policy, exposed keys/certificates, ownership changes, spoofed devices, or unverifiable status**. In IAM identity lifecycle management, the right response is never merely locking one User: you must identify **device identity**, linked principals, authentication paths, effective access, evidence confidence, blast radius, containment methods, and **when trust may be restored**. This lesson connects Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC, PKI/mTLS, MDM/UEM, EDR, service identities, and auditing to reduce residual access.

## Learning Objectives

After completing this lesson, you can:

1. Explain **uncontrolled devices** and distinguish them from **offline devices**, **noncompliant devices**, **stolen devices**, **compromised device identities**, and **unknown-origin devices**.
2. Identify identity layers: **human identity, device identity, machine/workload identity, service accounts, certificates, keys, tokens, and sessions**, avoiding blaming every incident on a single username.
3. Establish **device inventory and ownership** with stable identifiers, tenants, device classes, trust anchors, enrollments, statuses, and relationships to Users/workloads/resources.
4. Design detection signals and the **triage → contain → revoke → investigate → recover → verify** workflow, including handling missing telemetry.
5. Explain the roles of **MDM/UEM, EDR, IdP, CA/PKI, mTLS, RBAC/ABAC/PBAC, API/Resource Servers, PAM, and secrets management** in isolating devices.
6. Revoke the right **certificates, keys, refresh/access tokens, enrollments, accounts/roles, sessions, trust, and resource access** when required—never declaring success simply because an endpoint returned 200.
7. Govern **Joiner–Mover–Leaver**, owner changes, shared machines, intermittently offline IoT, service identities, and cases requiring forensic preservation.
8. Design policies, event models, pseudocode, test matrices, scenario exercises, and metrics measuring **residual device access**.

## 1. Opening Scenario: Laptop Missing While Accounts Remain Active

Employee Lan uses a managed laptop to sign into the IdP and access a reporting app. The laptop holds a device registration key, carries a certificate for VPN or Wi-Fi, and may retain SSO sessions, app cookies, access/refresh tokens, or platform-protected SSH keys. Lan reports the laptop lost while traveling.

A simple reaction like "change Lan's password" may fail to close the risk:

- The device key/certificate may remain trusted at the VPN, gateway, or APIs.
- Sessions and tokens issued before the loss report may remain valid.
- Depending on mechanisms, the device might re-authenticate with a refresh token despite the password reset.
- A service account or local credential on the machine might not link to User Lan.
- The device might still show **`compliant`** in one service's cache even after MDM flagged it lost.
- If the machine holds offline sensitive data, locking the account does not erase stored files.

Conversely, **losing MDM connectivity does not automatically mean the machine was stolen**: the battery may be dead, network down, or device out of coverage. Distinguish **current confidence in trust** from **evidence of compromise** to respond proportionately.

### The True Objective

> Block or restrict access paths of devices no longer trustworthy, protect data and evidence sources, avoid wrongly disrupting legitimate devices or workloads, and restore access only once device identity and state are re-verified.

## 2. "Uncontrolled" States That Must Be Distinguished

| State | Illustrative Signal | Trust Level | Initial Response |
|---|---|---|---|
| **`LOST / STOLEN`** | Device owner confirms loss or theft. | Physical, credential, and on-device data risk. | Mark lost, restrict access, protect data, investigate. |
| **`SUSPECTED_COMPROMISED`** | EDR flags risky behavior; cert used from unusual source. | Suspicious yet unconfirmed system-wide. | Risk-based containment, gather evidence. |
| **`CONFIRMED_COMPROMISED`** | Trustworthy proof keys/device or sessions were hijacked. | Unacceptable for normal access. | Scoped revoke/rotate, isolate, incident response. |
| **`UNMANAGED / UNENROLLED`** | No longer under MDM/UEM or stripped of admin profile. | Fails management requirements. | Block resources requiring managed devices; re-verify. |
| **`NONCOMPLIANT`** | Fails policy: encryption, patches, endpoint protection, or posture. | Ineligible for high-risk resources. | Remediate or restrict by risk tier. |
| **`OFFLINE / STALE_TELEMETRY`** | Missed check-ins past configured window. | Current state uncertain. | Apply freshness policy; never auto-conclude compromise. |
| **`IDENTITY_CLONE_SUSPECTED`** | Same credential/device ID used contrary to model from multiple places. | Suspected key leak or spoofed device. | Suspend trust, investigate keys/attestation and access paths. |
| **`DECOMMISSIONED`** | Device formally retired/disposed. | Zero remaining access permitted. | Revoke registration, certificates, trust, roles, and credentials. |
| **`OWNERSHIP_UNKNOWN`** | Active device lacking identifiable owner/sponsor. | Governance accountability gap. | Isolate or restrict safely; identify owner. |
| **`QUARANTINED`** | Placed into isolation/restricted mode. | May stay technically online without normal access. | Permit dedicated remediation channels only. |

**This is an illustrative internal taxonomy**, not a mandatory standard state list for MDM, PKI, or SCIM.

### Three Non-Equivalent Questions

1. **Is the device still active?** Being online or pingable reflects connectivity only.
2. **Is the device still managed and trustworthy?** Requires enrollment, posture, keys, attestation, and resource conditions.
3. **Does the device retain effective access?** Depends on tokens/sessions, certificates, trust, direct grants, gateways, and PEPs.

An offline device can retain valid credentials; an online yet unmanaged device can be blocked by policy; a device whose registration was just revoked may keep old tokens if Resource Servers omit revocation checks.

## 3. Device Identity vs. Human Identity and Workload Identity

One machine can involve **multiple identities**:

| Identity/Object | Represents | Example | Management Point |
|---|---|---|---|
| **Human identity** | Accountable person or operator. | `IAM:ID-LAN-2041` | HR/JML, IdP, MFA, approvals. |
| **Device identity** | Registered, attested device/instance. | `device:tenant-b:dev-882` | MDM/UEM, registry, keys/certs, posture. |
| **Workload identity** | Process, service, pod, or VM workload calling APIs. | `workload:payments-worker` | Service registry, cloud IAM, workload federation. |
| **Service account** | Account used by automation/daemons. | `service:backup-agent` | Owner, grants, credentials, service lifecycle. |
| **Credential** | Proof used for authentication. | X.509 cert, private key, signing key, token | PKI/CA, secret store, TPM/HSM, revocation. |
| **Device/user session** | Authenticated session in an app/gateway. | SSO session, VPN session, SSH session | IdP, VPN, apps, PAM, Resource Servers. |
| **Resource entitlement** | Permission to act on resources. | `storage.read`, `deploy.update` | RBAC/ABAC/PBAC, ACLs, resource policies. |

### One Device Does Not Mean One User

- **Corporate machine issued to one employee:** owner/assignee can link to HR identity.
- **Shared/kiosk machine:** multiple operators sign into separate sessions; never use device ID to attribute every action.
- **IoT/OT device:** has a site owner and operator, not necessarily a regular HR user.
- **Server/VM:** has an application owner and workload owner; `root` is a local technical account, not a human.
- **Container/pod:** short-lived; workload identity represents the service rather than unstable pod names.
- **Third-party/BYOD device:** ownership, remote wipe authority, and personal data carry explicit limits.

One person leaving does not mean every team workload must be deleted; conversely, **locking a human account does not automatically revoke machine credentials** deployed onto a device.

## 4. Machine Identity Trust Chain

Typically, a device must **enroll** into management, prove key ownership, pass posture evaluation, and only then reach protected resources.

~~~mermaid
flowchart LR
    D["Physical/virtual device"] --> K["Device key / TPM / secure storage"]
    K --> E["Enrollment / device registry"]
    E --> C["PKI certificate or device assertion"]
    E --> M["MDM/UEM posture & compliance"]
    C --> P["Gateway / IdP / Resource PEP"]
    M --> P
    U["Human or workload identity"] --> P
    P --> R["Protected resource"]
    X["Incident & lifecycle policy"] -.-> P
    X -.-> E
    X -.-> C
~~~

Conceptual diagram. **Not every platform includes the same components or checks posture simultaneously.** Some services verify mTLS certificates only, while others enforce IdP device registration and conditional access.

### Layers to Separate

1. **Hardware/boot integrity:** signals from secure boot, TPM, attestation, or platform equivalents.
2. **Key possession:** connecting peer proves control over the right private key/token.
3. **Enrollment/trust:** key or certificate is accepted by CA/registry and current policy.
4. **Management posture:** device meets config, encryption, EDR, patch, and check-in rules.
5. **Human/workload identity:** who is operating the device and with what rights?
6. **Authorization/runtime:** does the resource enforce scope, tenant, session, device state, and revocation?

**A valid certificate does not prove the machine is clean of malware.** Conversely, a `"healthy"` EDR status does not replace checking subjects, audiences, permissions, or resource scopes.

### TPM, Secure Enclave, and Non-Exportable Keys

Hardware-generated/protected keys can **reduce private-key extraction risk**, yet cannot stop a compromised OS/app from invoking signing operations on the device. Likewise, attestation holds value when **the attestation chain, nonce/freshness, and measurements** are verified; it is never a permanent `"clean machine"` badge.

## 5. Inventory and Ownership: Prerequisites to Isolate the Right Device

You cannot revoke accurately if you only know a hostname. Hostnames can change, be reused, collide across tenants, or be spoofed.

### Minimum Inventory Fields

| Field | Purpose |
|---|---|
| **`deviceId`, `namespace`, `tenant`** | Stable identifier inside an authoritative system. |
| **`assetId`/`serialRef`** | Links to physical asset when present. Never use alone as identity proof. |
| **`deviceType`, `environment`, `location/site`** | Laptop, server, kiosk, IoT; production/staging/site. |
| **`owner`/`sponsor` and `assignee`** | Who is accountable, who operates, and who approves. |
| **`enrollmentId`/`provider`** | Device registration in MDM/IdP/UEM. |
| **Certificate thumbprints / key IDs** | Which credentials belong to the device; never store private keys. |
| **Workload/service bindings** | Service principals, apps, and identities permitted on the machine. |
| **Roles/entitlements/access paths** | VPN, Wi-Fi, cloud, APIs, SSH, SaaS, local admin. |
| **Management/compliance state** | Managed, compliant, stale, quarantined, and signal source. |
| **`lastSeenAt`/`lastAttestedAt`** | Freshness of device status. |
| **Lifecycle state** | Enrolled, active, missing, compromised, decommissioned, recovered. |
| **Credential validity/revocation state** | Issuance, expiration, rotation/revocation, and authority. |
| **Incident/recovery references** | Handling evidence and re-enrollment history. |

### Internal Record Example

~~~json
{
  "deviceRef": "uem:tenant-b:dev-882",
  "assetRef": "ASSET-882",
  "deviceType": "LAPTOP",
  "tenant": "tenant-b",
  "assignedHumanIdentityId": "IAM:ID-LAN-2041",
  "serviceOwnerId": null,
  "enrollmentRef": "uem-enrollment-882",
  "certificateRefs": ["cert-thumbprint-1"],
  "managementState": "MANAGED",
  "trustState": "SUSPECTED_LOST",
  "lastSeenAt": "2026-12-01T08:55:00+07:00",
  "incidentId": "INC-DEVICE-2026-008"
}
~~~

Illustrative schema, not a SCIM, CMDB, MDM, or PKI standard. Never store **private keys, raw access tokens, cookies, or passwords** in the inventory.

### Keep One-to-Many Relationships Clear

~~~text
Human Lan
    -> managed laptop dev-882
    -> smartphone dev-311
    -> cloud admin account admin-lan

Laptop dev-882
    -> device certificate cert-1
    -> VPN session vpn-882
    -> cached SaaS session session-45
    -> SSH key/key reference key-22

Workload payments-worker
    -> runs on VM node-14
    -> workload federation trust trust-8
    -> API permission payments.read
~~~

When laptop `dev-882` goes missing, **handle the credentials/sessions attached to that exact device**. Do not blindly disable smartphone `dev-311` or production workloads without broader impact evidence—and do not miss independent credentials hosted on `dev-882`.

## 6. Detecting Loss of Control: Signals, Sources, and Confidence

### Signal Sources

| Source | Useful Signals | Limitations |
|---|---|---|
| **User/asset owner** | Reports loss, theft, unenrolled state, operator change. | Must verify reporter and asset ID. |
| **MDM/UEM** | Enrollment, compliance, check-in, lock/wipe status. | Offline agents miss commands; data lags. |
| **EDR/XDR** | Anomalous execution, compromise indicators. | False positives/negatives; sensors can be killed or offline. |
| **IdP/Conditional Access** | Device registration, posture claims, sign-in risk, sessions. | Caches/tokens and device state may desynchronize. |
| **PKI/CA** | Issued certs, revoke/expire status, issuance anomalies. | Revocation checks depend on relying parties and reachability. |
| **VPN/Network/NAC** | Connections from unusual device certs/hosts/networks. | IP addresses are not unique machine IDs. |
| **Cloud/Workload IAM** | Role assumptions, service token issuance, trust anomalies. | Principals represent services, not necessarily specific hosts. |
| **SIEM/Audit** | Correlation across certs, Users, resources, actions, incidents. | Logs may lag or miss paths. |
| **Inventory/CMDB** | Owners, asset disposal, sites, hardware lifecycle. | Manual metadata can go stale. |

### "Stale Telemetry" Is Not Always Compromise

Suppose policy requires a 24-hour check-in for sensitive access. After 26 hours without check-in, you lack **sufficient current evidence of compliance**, so restrict or demand revalidation for risky resources. Yet never conclude `"infected with malware"` from that timestamp alone.

Freshness thresholds must reflect device and environment realities: office laptops, kiosks, periodically connected OT sensors, and air-gapped clusters differ fundamentally.

### Distinguishing Detection, Classification, and Enforcement

- **Detection:** signal received that `"device certificate appears used outside expected device."`
- **Classification:** suspected key leak, confirmed compromise, or mere network change?
- **Enforcement:** gateway blocks cert/token, IAM revokes trust, EDR isolates endpoint, or step-up required.

An alert does not automatically revoke permissions; an MDM status is not automatically enforced by every Resource Server.

## 7. Impact Classification Before Action

A server holding production CI credentials threatens more systems than a doc-reading laptop. Yet a lost laptop holding unencrypted sensitive data also carries high risk. Evaluate:

1. **Evidence confidence:** suspected, strong indicators, or confirmed compromise.
2. **Effective privileges:** accounts/roles, private keys, tokens, privileged sessions, and escalation paths.
3. **On-device data:** offline caches, disk encryption, secrets/backups, customer records.
4. **Resource blast radius:** tenants/projects, apps, clusters, internal networks, production.
5. **Containment reach:** whether EDR/MDM is online, and whether gateways/CAs enforce revocation.
6. **Sharing scope:** single-user, shared, or multi-workload host.
7. **Availability criticality:** industrial control equipment, payment systems, or recovery terminals.
8. **Spread potential:** reused credentials, cross-tenant trust, IAM policy edit rights, code signers.
9. **Legal/business obligations:** forensic preservation, personal data, notification timelines where applicable.

### Preliminary Decision Matrix

| Evidence | Privileges/Sensitivity | Response Direction |
|---|---|---|
| Stale heartbeat, low-risk data only | No other compromise signals | Restrict per freshness, investigate and recheck; do not wipe blindly. |
| Stolen laptop holding app sessions/credentials | Possible data/session exposure | Block device access, revoke tokens/sessions, consider lock/wipe per policy and online reachability. |
| Exposed private key for production mTLS | API or deployment privileges | Revoke key/cert/trust, rotate, block new sessions, check live sessions. |
| Compromised CI server with production access | Pipeline and secret impact | Contain host, revoke impacted credentials, inspect trust/supply chain, preserve evidence. |
| Disconnected OT sensor in control network | Availability/safety impact | Coordinate OT/safety owners, approved containment; avoid spontaneous wipe/reboots. |

This is operational guidance, not a universal auto-action matrix. On safety-critical systems, unplanned isolation can create physical hazards.

## 8. Triage: Identifying the Right Device and Access Paths

An uncontrolled-device event must link a **stable `deviceRef`** to impacted credentials and resources.

### Triage Checklist

1. Verify the loss reporter or alert source via trusted channels.
2. Confirm `assetId`, `deviceId`, `enrollmentId`, tenant, owner, device class, and environment.
3. Record **`eventAt`, `detectedAt`, `lastSeenAt`**; never merge all timestamps into one.
4. Classify loss of control: `LOST`, `STOLEN`, `COMPROMISED`, `NONCOMPLIANT`, `UNMANAGED`, `OFFLINE/UNKNOWN`.
5. Enumerate potentially impacted cert/key IDs, refresh tokens, active sessions, device-bound tokens, local accounts, SSH keys, and workload credentials.
6. Identify Users/workloads sharing the device and resources actively accessed.
7. Assess local data, encryption/backups, and remote lock/wipe feasibility.
8. Choose appropriate containment and authority; store incident `correlationId`.
9. Determine whether **forensic preservation** or rapid recovery takes precedence.
10. Separate **immediate actions** from actions blocked while offline; track `pending` states explicitly.

### Illustrative Incident Record

~~~json
{
  "incidentId": "INC-DEVICE-2026-008",
  "deviceRef": "uem:tenant-b:dev-882",
  "assignedIdentityId": "IAM:ID-LAN-2041",
  "classification": "LOST_REPORTED",
  "reportSource": "VERIFIED_ASSET_OWNER",
  "eventAt": "2026-12-01T09:15:00+07:00",
  "detectedAt": "2026-12-01T09:21:00+07:00",
  "lastSeenAt": "2026-12-01T08:55:00+07:00",
  "riskTier": "HIGH",
  "requiredActions": [
    "BLOCK_DEVICE_TRUST",
    "REVOKE_RELEVANT_SESSIONS",
    "EVALUATE_CERTIFICATE_REVOCATION"
  ],
  "status": "TRIAGE"
}
~~~

Omit raw secrets or unnecessary sensitive details here. Incident ID is a correlation key, not sole proof the device was lost.

## 9. Response Cycle: Identify → Contain → Revoke → Recover → Verify

~~~mermaid
flowchart TD
    A["Alert / Owner report / Device signal"] --> B["Verify device identity, owner,<br/>incident and affected access paths"]
    B --> C["Classify risk / source confidence"]
    C --> D{"Significant suspicion<br/>or loss of management?"}
    D -->|Insufficient| E["Restrict by freshness policy,<br/>investigate and recheck"]
    D -->|Yes| F["Contain: quarantine, block new trust,<br/>restrict network/device access"]
    F --> G["Revoke/rotate affected certificate,<br/>keys, tokens, sessions, grants"]
    G --> H["Forensics + recovery decision<br/>wipe/reimage/re-enroll or retire"]
    H --> I["New trust proof / attestation<br/>resource policy + least privilege"]
    I --> J["Readback target and test effective access"]
    J --> K{"Old identity and paths<br/>no longer authorized?"}
    K -->|Yes| L["VERIFIED + audit + owner signoff"]
    K -->|No| M["PARTIAL_FAILURE<br/>containment, retry, escalation"]
    M --> G
~~~

Steps may overlap: when production credentials leak, **urgent revocation** can start in parallel with evidence gathering. Never wait for complete forensics before blocking actively exploited tokens.

### Target Outcomes per Layer

| Layer | Example Actions | What to Verify |
|---|---|---|
| **Device registry / MDM** | Mark lost/quarantined, disable registration, lock/wipe when suitable. | Registry state, command status, device ack if received. |
| **PKI / mTLS** | Revoke certificate, rotate impacted keys, remove trust. | Revocation publication and relying-party checks. |
| **IdP/SSO** | Disable impacted device trust; revoke device-linked sessions/tokens where supported. | New logins blocked; session behavior within boundaries. |
| **VPN/NAC/network** | Block device cert/identity, restrict routes, or isolate endpoint. | Old/new connections, active gateway policy. |
| **Apps/APIs** | Revoke local sessions, PATs/API keys, scoped direct grants. | No effective access left via old paths. |
| **Cloud/Workload IAM** | Revoke roles/credentials/trust tied to impacted workload or host. | Whether tokens/sessions and role assumptions remain valid. |
| **PAM** | Close privileged sessions, vault checkouts, rotate exposed secrets. | Target sessions genuinely terminated per policy. |
| **Inventory/Audit** | Update incident, owner, device/cert lineage, outcome. | Full readback evidence; zero false completion marks. |

## 10. Containment: Blocking Access Even While the Device Is Offline

**Containment** limits abuse of a device or credential before finishing root-cause remediation.

### Priority Principles

- For lost or high-risk suspected-compromised devices, **restrict/block new access** at remotely enforceable control points.
- If online, use EDR isolation or MDM lock per capabilities and policy. Never assume a sent command has already executed.
- If offline, **never wait for remote wipe** before blocking sessions/certificates/tokens at the IdP, gateways, PKI, or apps.
- On shared machines, separate **device-bound**, **User-bound**, and **workload-bound** credentials to avoid breaking unrelated services.
- When a host holds high-privilege secrets/tokens, treat them as potentially exposed under the threat model and **evaluate separate rotation/revocation**, rather than merely marking the host quarantined.
- Preserve **restricted management paths** for security/forensics when evidence collection is needed; quarantine does not always mean pulling every network plug.

### Remote Lock vs. Remote Wipe

| Action | Goal | Limitations |
|---|---|---|
| **Remote lock** | Locks device interface/session per MDM support. | Does not revoke tokens or erase previously copied data. |
| **Selective wipe** | Removes corporate-managed data/profiles on BYOD. | Must bound permitted erasure and respect privacy. |
| **Full wipe** | Wipes entire device per ownership and procedure. | Can destroy evidence, personal data, or cause outages; stays pending while offline. |
| **EDR isolation** | Restricts endpoint network traffic. | Some channels remain open; does not revoke copied keys. |
| **Network deny/NAC quarantine** | Restricts network/service access. | Already-open sessions or off-network paths need separate handling. |
| **Certificate revocation** | Stops relying parties from trusting impacted cert. | Effective only when relying parties check status and policies support it. |

**Important:** if digital forensics is needed, **preserve evidence before destructive actions** whenever time and risk permit, following IR procedures and legal authority. Never blindly wipe every suspected-compromised machine.

## 11. Certificates, Keys, and mTLS on Uncontrolled Devices

Machine identities often rely on **X.509 certificates, private keys, SSH certificates/keys, workload tokens, or mTLS**. Identify **which exact credentials are impacted** rather than revoking an entire CA when one endpoint goes missing.

### PKI Components Involved

| Component | Role | What to Check |
|---|---|---|
| **Certificate Authority (CA)** | Signs certificates per issuance policy. | Right CA/trust chain, issuance controls, revocation support? |
| **Certificate** | Binds public key to identity/attributes and validity. | Serial, issuer, subject/SAN, EKU, `notBefore`/`notAfter`, status. |
| **Private key** | Proves key possession in TLS or signing. | Hardware protection, exportability, suspected exposure? |
| **Relying party** | Gateway, app, or service verifying certificates. | Checks chain, purpose, name, expiry, revocation, and identity mapping? |
| **CRL / OCSP** | Publishes revocation status per implementation. | Do endpoints check, freshness/cache, unreachable behavior? |
| **Device enrollment** | Binds certs/keys to managed devices. | Could re-enrollment resurrect revoked trust? |

### Certificate Revocation Requires Both Sides

1. **Issuer/registry side:** revokes the certificate by exact serial/issuer and publishes status.
2. **Verifier (relying party) side:** enforces certificate/status policies to reject revoked certs on connection.

If a gateway skips revocation checks, holds long caches, or **fails open** when OCSP/CRL is unavailable, CA `"revoked"` will not stop access promptly. Run safe **negative handshakes** and document real limits.

### Example mTLS Flow

~~~mermaid
sequenceDiagram
    participant D as Device / Client
    participant GW as mTLS Gateway
    participant CA as CA/Revocation Service
    participant IAM as Device Registry / IAM
    participant API as Protected API
    D->>GW: TLS handshake + client certificate
    GW->>GW: Check chain, EKU, identity binding, time
    GW->>CA: Check current revocation status per policy
    CA-->>GW: Valid / revoked / unavailable
    GW->>IAM: Device trust and lifecycle posture
    IAM-->>GW: Allowed / blocked / unknown
    alt Certificate and device eligible
        GW->>API: Forward authenticated identity + scoped context
        API->>API: Authorize action and resource
    else Revoked, blocked or required data unknown
        GW-->>D: Reject according to policy
    end
~~~

**mTLS proves the connecting peer controls the private key**, not that the operator is authorized, the device is malware-free, or the API action is Permitted. Authorization still checks scope, tenant, principal, and resource.

### When Private Key Exposure Is Suspected

- Do not revoke the old certificate while **keeping the same private key** to issue a fresh certificate.
- Generate a fresh key pair in a trusted environment and issue a new certificate after policy-compliant re-enrollment/attestation.
- Assess key/service reuse: was the same private key deployed on other devices or apps?
- Handle credentials/tokens minted using the old certificate plus open TLS sessions.
- On CA or signing-key compromise, scope spans beyond one device; evaluate trust chains and all relying parties.

Never equate **certificate expiry** with an immediate runtime revocation signal; established connections/sessions may continue depending on the application.

## 12. Remaining Access Tokens, Refresh Tokens, and Active Sessions

A device may lose control **after** obtaining access tokens, refresh tokens, cookies, or admin sessions. Revoking enrollment does not guarantee all of those artifacts instantly become invalid.

### Distinguishing Access Paths

| Access Path | Where Typically Checked | Risk After Device Loss |
|---|---|---|
| **SSO session/cookie** | IdP and application session stores. | May re-login or call APIs while session persists. |
| **OAuth/OIDC access token** | Resource Server checks signature, audience, scope, expiry, policy. | Self-contained tokens stay usable until expiry without live checks. |
| **OAuth refresh token** | Authorization Server or token endpoint. | Can mint fresh access tokens while valid, depending on binding/rotation. |
| **Device-bound token/credential** | Service verifying device/key binding. | Risk depends on key protection and live binding validation. |
| **API key/PAT** | Application or API gateway. | Often independent of SSO accounts and MDM. |
| **SSH key/certificate** | SSH servers/bastions/PAM. | Host keys or principals stay accepted until revoked. |
| **VPN/TLS session** | VPN gateway or mTLS endpoints. | Established sessions may persist even after cert revocation. |
| **Local admin session** | OS, PAM, terminal, RDP/SSH. | Host administration independent of IdP sessions stays usable. |
| **Workload access token** | Cloud IAM/Service APIs. | Host-resident workloads may hold tokens outside User scope. |

### Residual Access Example

~~~text
09:00    API issues JWT with scope storage.read, exp=10:00
09:15    Laptop is lost
09:20    Device registry marks LOST
09:22    IdP blocks new sign-ins from device
09:23    User refresh tokens revoked where supported
09:24    API validates JWT offline via signature/exp only

Risk:
    Already-issued JWT may remain accepted until exp,
    unless revocation or live policy checks exist.
~~~

Responses can combine **short-lived access tokens, introspection/revocation checks, session termination, Continuous Access Evaluation where compatibly deployed, device binding, and API-level authorization**. Never assert one mechanism fits every platform or that all APIs kill tokens instantaneously.

### Token Binding Does Not Mean Uncompromised Devices

Binding tokens to a device key deters **copying bearer tokens to another machine**, yet if the device itself is attacker-controlled, malware can still use the token or trigger signing within the key's permissions. Keep **posture, behavioral signals, scoped rights, and incident controls**.

## 13. IdP, SSO, and Conditional Access for Uncontrolled Devices

Modern architectures use an IdP to authenticate Users and **conditional access/device trust** to gate sign-ins or ongoing sessions.

### Logical Flow

~~~text
User authentication:
    subject = IAM:ID-LAN-2041

Device context:
    deviceRef = uem:tenant-b:dev-882
    managementState = QUARANTINED
    trustStatus = REVOKED
    observedAt = time with source authority

Resource request:
    action = finance-report.read
    tenant = tenant-b

Decision:
    Valid user + scoped token
    are STILL INSUFFICIENT if resource requires managed trusted device
    and device trust is revoked.
~~~

This enforcement is trustworthy only when **device context comes from an authorized verifier**, never from arbitrary browser/client parameters sent to APIs.

### Layered Controls

1. **Block new sign-in/enrollment:** revoke device registration or set ineligible device state.
2. **Revoke affected sessions:** at IdP and supporting applications.
3. **Require trusted device context:** gateways/APIs enforce policy on sensitive resources, not just UI logins.
4. **Re-authentication/step-up:** demand re-verification on a remaining trusted device if policy and features permit.
5. **Check device freshness:** reject stale posture and trust signals past validity bounds.
6. **Account recovery:** prevent whoever holds the lost device from resetting MFA or re-enrolling on the valid account.

### Blocking One Device vs. Locking the Whole Employee

Lan may lose a laptop while retaining a trusted registered phone or receiving a replacement machine. The org can **block `dev-882` and its sessions** while allowing Lan to work from another device after proofing and policy checks. If account credential exposure is suspected, **expand containment to User/sessions**. Base scope on **evidence**, not all-or-nothing reflexes.

### Re-Registration Risk

If an attacker retains User login capability, removing a device in the IdP while allowing self-service device enrollment via weak recovery reopens access. Harden **enrollment/re-authentication/recovery**, especially for privileged roles.

## 14. How MDM/UEM, EDR, NAC, and PKI Coordinate

| Component | Primary Scope | Does Not Automatically Prove |
|---|---|---|
| **MDM/UEM** | Enrollment, config, compliance, lock/wipe per capabilities. | SaaS API tokens revoked; offline device received wipe. |
| **EDR** | Endpoint telemetry, detection, agent isolation. | All exposed keys/tokens rotated; device ID blocked elsewhere. |
| **NAC/VPN** | Network admission, network quarantine, cert-based access. | Direct Internet-facing cloud APIs are also blocked. |
| **PKI/CA** | Certificate issuance, status, revocation, key lifecycle. | Relying parties check revocation or open sessions terminated. |
| **IdP/SSO** | User login, device registration, conditional access, sessions. | Local admin, PATs, or non-IdP workload credentials revoked. |
| **IAM/IGA** | Identity correlation, ownership, desired access, JML, reviews. | Target changes converged and runtime access ceased. |
| **PAM/PIM** | Privileges, JIT, vault, sessions/custody per features. | Direct SSH/cloud tokens invalidated. |
| **Resource Server/PEP** | Action/resource enforcement decisions. | Fresh trust/device/policy states if PIP/caching fails. |

### There Is No "Single Revoke-All Button"

When a device loses control, response **fans out** across many control planes: MDM, IdP, VPN, CA, SaaS, cloud IAM, secret stores, and PAM. Each has distinct data models, latencies, and statuses. Central orchestration must track **each operation and readback**, never claiming "fully isolated" just because one API returned HTTP 200/204.

### Sources Can Contradict Each Other

Example:

~~~text
UEM:       device dev-882 = QUARANTINED
IdP:       device dev-882 = COMPLIANT (cache 2 hours old)
VPN:       certificate cert-1 = still accepted
CA:        cert-1 = REVOKED, status published 15 minutes ago
App:       existing session = ACTIVE

Conclusion:
    NOT VERIFIED_CLOSED.
    Apply authoritative and freshness policy to each field,
    investigate enforcement gaps and residual sessions.
~~~

Never treat `"whichever message arrived most recently"` as absolute truth across systems with **different authorities and semantics**. Require field ownership, event versions, `observedAt`, and missing-data policies.

## 15. RBAC, ABAC/PBAC, and Zero Trust for Uncontrolled Devices

**RBAC** limits User/service permissions by role. **ABAC/PBAC** incorporates **device trust, posture, environment, resource sensitivity, time, and incident signals** into decisions. **Zero Trust** refuses implicit access merely for being `"on the internal network."`

### Pseudo-Policy

~~~text
PERMIT finance.report.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.hasEntitlement("FinanceReportReader")
    AND subject.tenantId == report.tenantId
    AND session.authenticationAssurance meets report.requiredAssurance
    AND device.deviceRef is verified
    AND device.trustStatus == TRUSTED
    AND device.managementState == MANAGED
    AND device.postureFreshAt(now, policy.maxPostureAge)
    AND device.incidentState NOT IN {LOST, COMPROMISED, QUARANTINED}
    AND resourcePolicy.allMandatoryGuardsPass

ELSE: NO_PERMIT
~~~

This is **pseudocode**, not syntax for a specific policy engine. For server workloads lacking user MDM, policies must use **workload-appropriate attestation/trust sources** rather than mechanically demanding laptop UEM fields.

### Hard Deny, Default Deny, and Remediation Scope

~~~text
DENY privileged.* if device.trustStatus == COMPROMISED
DENY sensitive.export if device.trustStatus == LOST
DENY production.deploy if workload.attestationState fails
DENY newDeviceEnrollment if identity.lifecycleStatus == TERMINATED
DENY resource.* on tenant mismatch without approved trust
~~~

A quarantined device may still need access to **agent update endpoints, re-authentication, or helpdesk portals** via a tightly scoped policy. Avoid blanket network blocks that prevent a device from remediating when remediation is the intended goal.

### Unknown Status

When device status cannot be read:

- For high-risk resources, policy should **deny or demand revalidation** instead of reusing stale trust claims.
- For approved remediation tasks, restricted isolated channels may be allowed.
- Never assume **`UNKNOWN = TRUSTED`**, nor always assert **`UNKNOWN = COMPROMISED`**.
- Log exact unavailable sources and compensating controls where needed.

## 16. Joiner: Registering New Devices Safely

During **Joiner**, organizations often prepare accounts, laptops, and authenticators ahead of start dates. Mis-binding devices or granting premature access are common risks here.

### Joiner Workflow

1. Verify HR identity with stable ID, contract/`startAt`, and device owner.
2. Assign asset/device to the right employee, tenant, location, and management group per policy.
3. Enroll via trusted channel, generating a **dedicated device key** and certificate/registration.
4. Bind IdP User to `deviceId` through verified workflows rather than matching emails alone.
5. Enable management baselines: encryption, endpoint protection, updates, screen lock, compliance.
6. Restrict access **before `startAt`**; pre-enrollment does not grant business data access.
7. Grant roles/entitlements per duties, least privilege, SoD, and resource policies.
8. Run positive/negative tests: valid device reaches scoped resources; unenrolled devices are blocked per policy.
9. Record owner, device lineage, certificate IDs, `activationAt`, and review schedule.

### Joiner Cancelled After Pre-Enrollment

~~~text
v20 HR: Joiner scheduled, startAt 2026-12-01
v21 UEM: Device dev-882 enrolled
v22 HR: Onboarding cancelled
v23 Queue: old app assignment retry

Required:
    dev-882 must not receive production access due to v23.
    enrollment/device trust and sessions are reviewed or revoked.
~~~

Before any provisioning job commits, revalidate lifecycle/approvals using trusted `sourceVersion`/`effectiveAt`. If hardware was physically shipped to a candidate, execute asset recovery and data-protection steps.

## 17. Mover: Changing Users, Owners, and Device Scope

A **Mover** may change teams/projects/locations/tenants, replace devices, or transfer ownership of a server/workload. Risks include **lingering old rights** and **mis-binding devices to new owners**.

### Mover Types

| Type | Example | Must Update |
|---|---|---|
| **User transfers teams** | Lan moves from Finance to Support. | Remove Finance roles; update device policies per resource/tenant. |
| **Laptop handed to someone else** | `dev-882` moves from Lan to Minh. | Appropriate reimage/reset, revoke old sessions/user tokens, fresh enrollment/assignment. |
| **Server changes owner** | Node `dev-prod-14` moves from Platform A to Platform B. | Service owner, access policies, cert trust, and related secrets. |
| **Workload changes environment** | Build agent moves from staging to production. | Separate identity and credentials; never inherit staging trust. |
| **Tenant/legal-entity transfer** | Asset transferred to tenant C. | Separate device registration, policies, certs, keys, and old data. |
| **Device management state changes** | Unmanaged BYOD becomes corporate-managed. | Proofing, enrollment, compliance, access rights per new policy. |

### Handing Over a Machine Is Not Just Editing the Owner Name

If a laptop holding Lan's tokens/sessions/SSH keys moves to Minh, updating the CMDB assignee does not erase old secrets. Execute **controlled wipe/reimage or secure reset**, revoke old personal credentials, re-enroll fresh identities, and confirm zero former-user paths remain.

### Event Ordering Risks

Enabling the new user's production access while the machine still holds the former user's credentials or trust creates **cross-identity privilege accumulation**. Enforce a clean handoff boundary: **revoke/clean old access → verify device state → establish new trust → grant new access**.

### Service Owner Mover

When a server/pipeline owner switches departments, never delete the production workload simply because the owner left the team. **Hand over service ownership**, assess credentials known by the departing owner, trim unneeded roles/trust, and update responders and audits.

## 18. Leaver: Revoking Human Accounts and Device Trust Are Separate Tasks

**Leaver** demands fast cutoff across multiple paths, especially for employee-issued or personally registered devices.

### Leaver Checklist

1. **Human identity:** disable sign-in/SSO per effective policy; revoke sessions and Groups/roles.
2. **Managed devices:** reclaim assets, update device ownership/assignments, and set appropriate suspension states.
3. **Device enrollment/trust:** decide whether devices need unenrollment, quarantine, reassignment, or retirement.
4. **Credentials:** handle device certs, SSH keys, passkeys/device-bound credentials per ownership and risk; never blindly delete unrelated workload credentials.
5. **SaaS/local accounts:** remove direct grants, PATs, app sessions, and local admin still tied to the Leaver.
6. **Privileged paths:** PAM checkouts, broker sessions, API keys, cloud roles, and trusts granted to the employee.
7. **Shared credentials:** evaluate rotating shared passwords/secrets known by the Leaver.
8. **Workload ownership:** transfer owners for active service machine identities; never blindly kill live services.
9. **Evidence:** read back target paths requiring revocation; log pending/partial failures.

### Distinguishing Three Cases

| Situation | Primary Action |
|---|---|
| Leaver returns corporate laptop | Revoke User/sessions/credentials; reclaim asset, reset/re-enroll or retire. |
| Leaver fails to return laptop | Treat as unreturned/lost asset; block device trust and evaluate credential/data exposure. |
| Leaver owned production servers | Revoke human admin grants; hand over service/workload ownership, govern secrets; never blindly delete servers. |

### Leaver and Previously Issued Tokens

~~~text
17:00 HR Leaver effective
17:01 IdP blocks new sign-ins
17:02 UEM marks assigned laptop as retired
17:03 SaaS session from laptop still active
17:04 Resource API accepts old JWT

Conclusion:
    Employee and device access are not yet fully revoked
    within a boundary that requires immediate denial.
~~~

Define **acceptable revocation windows per resource**; never mark `"Leaver verified"` while critical paths stay open or unverifiable.

## 19. Service Accounts and Workload Identities on Uncontrolled Devices

A compromised host can run **multiple services**, each with distinct identities/secrets. Map the **host-to-workload-to-credential-to-resource graph**.

~~~mermaid
flowchart TD
    H["Compromised VM node-14"] --> A["Payments API workload"]
    H --> B["Metrics collector"]
    H --> C["Deploy agent"]
    A --> K1["Workload token / audience payments"]
    B --> K2["Metrics API key"]
    C --> K3["CI/CD credential"]
    K1 --> R1["Payments resources"]
    K2 --> R2["Observability"]
    K3 --> R3["Production control plane"]
    IR["Incident response"] -.-> K1
    IR -.-> K2
    IR -.-> K3
~~~

### Questions to Ask

- Which workloads ran on the host at compromise time?
- Which identities are **federated** from metadata services or workload identity providers?
- Could tokens/secrets have been extracted and used elsewhere?
- Do credentials enforce proper **audience/scope/environment**, or were they shared across staging/production?
- Can CI/CD or agents deploy/alter code, assume roles, or read other secrets?
- Are there rights to modify trust policies, role bindings, or mint long-lived credentials?
- Can the host be replaced to preserve service continuity while issuing fresh identities/credentials?

### Do Not Assume Host Compromise Automatically Leaks Every Service Equally

Actual exposure depends on workload isolation, key custody, metadata services, runtime, logs, and timing. Still, lacking conclusive proof, **assess under your threat model and reasonable worst-case scope**, prioritizing sensitive accessible credentials. Never ignore leakage risk merely because a token has a short TTL.

### Workload Recovery Flow

1. Isolate suspected-compromised node/host per IR guidance.
2. Preserve evidence prior to destructive steps when feasible.
3. Identify impacted service identities, keys, token issuers, and active grants.
4. Revoke/rotate sensitive credentials and update trust/policies.
5. Provision fresh workloads on verified images/hosts with dedicated identities and least privilege.
6. Never copy suspected-compromised credentials onto new hosts.
7. Verify legitimate API operation and negative denial via old credentials.
8. Decommission old nodes and reconcile inventory/owners.

### Federation Does Not Eliminate Metadata Protection

Workload identity federation curbs static secret reliance, yet if an attacker controls a token-eligible runtime, they can mint fresh tokens while trust holds. **Revoke workload trust, block issuance from the compromised host/instance, check audiences/subjects/claims, and review issued sessions.**

## 20. IoT/OT, Offline Machines, and Safety-Critical Devices

IoT/OT devices may not check in daily, cannot run standard EDR, and carry strict **safety/availability** constraints. Laptop rules can fail dangerously on factory controllers.

### Key Differences

| Aspect | Office Laptop | IoT/OT or Edge Device |
|---|---|---|
| Connectivity | Regular Internet/MDM check-ins. | Potentially long offline windows, segmented networks. |
| Management | Standard UEM/EDR/IdP. | Device registries, gateways, firmware attestation, OT platforms. |
| Credentials | User SSO, device certs, VPN, passkeys. | Device certs, pre-provisioned keys, PSKs, gateway trust. |
| Revocation | IdP/gateway/MDM when online. | May depend on gateways fetching CRLs/policies or on-site action. |
| Wipe/reimage | Per ownership and data policy. | Risk of halting physical functions and creating safety hazards. |
| Recovery | Reissue device/user enrollment. | Field service, secure provisioning, replacement, safety sign-off. |

### Offline Does Not Automatically Justify Remote Wipe

If a device controls physical machinery when connectivity drops, isolation decisions require **system owners, safety engineers, and incident commanders** per policy. Steps may include:

- Blocking **new control connections via gateways** before servicing the device.
- Preserving safe operational modes by design.
- Enforcing certificate/key validation at gateways or on-site physical checks.
- Replacing devices/firmware and issuing fresh identities once verified.
- Tracking undelivered revocation commands and un-updated gateways.

Never equate `"sent revoke event"` with an offline device receiving or obeying it.

### CRL/OCSP Limits in Segmented Networks

If gateways cannot reach OCSP/CRL externally, define **revocation freshness policies, internal status distribution, TTLs, and outage handling** matched to risk. Never default to fail-open; yet design controlled availability/safety rather than pulling critical plant functions without safe operational fallbacks.

## 21. Evidence Preservation, Data Protection, and Remote Wipe

Lock/wipe commands impact **availability, forensics, personal data, and device ownership**.

### Pre-Wipe Decisions

1. Is the device corporate, BYOD, or partner-owned?
2. Is on-device data encrypted with policy-compliant key management?
3. Is selective corporate-data wipe possible instead of a full wipe?
4. Is a security incident suspected needing forensic imaging and chain of custody?
5. Is the device online and confirmed receiving commands?
6. Do production accounts/services depend on the device?
7. Who is authorized to approve potentially evidence-destroying actions?
8. Which credentials/tokens could still be used elsewhere **after a wipe**?

### Command Dispatched vs. Command Completed

~~~text
MDM Command:
    WIPE_REQUESTED at 09:30
    device offline from 09:15
    WIPE_ACKNOWLEDGED = false

Correct status:
    WIPE_PENDING / UNVERIFIED

Incorrect claim:
    "Device data erased and safe" only because API returned 202.
~~~

Even a device-confirmed wipe does not prove **data wasn't copied beforehand** or credentials weren't stolen. Handle tokens/keys/trust and exposure assessments independently.

### Chain of Custody

When investigating, log **who collected the device or forensic evidence, when, using which tools/procedures, integrity hashes, storage location, and access controls**. Never alter or wipe traces simply to restore a compliant status.

## 22. Restoring Trust: Quarantine Never Ends Automatically When a Machine Reconnects

Recovery means **device, identity, keys, configs, and access paths meet current trust requirements again**—not merely `"MDM reconnected."`

### Conditions Before Restoring Trust

| Condition | Suitable Evidence |
|---|---|
| **Incident assessed** | IR established root cause/scope or approved safe rebuild. |
| **Asset identity verified** | Device hardware/instance identity, tenant/asset, and owner confirmed. |
| **Trusted boot/runtime** | Reimage/rebuild from controlled source, security baseline, attestation if available. |
| **Fresh credentials** | Keys/certificates/tokens issued after remediation; zero reuse of suspected-leaked secrets. |
| **Valid enrollment** | MDM/UEM/registry via authorized workflow with anti-spoofing. |
| **Fresh posture** | Encryption, EDR, patches, key protection, `lastAttestedAt`, matching policy. |
| **Current JML/owner** | User/workload/service owner stays `ACTIVE` in right team/tenant. |
| **Least privilege** | RBAC/ABAC/PBAC, SoD, resource scope, JIT as needed. |
| **Zero residual old paths** | Old certs, tokens/keys/sessions, direct grants cleared. |
| **Positive and negative tests** | New identity works properly; old/revoked paths are denied. |

### Reuse Old Identity or Issue a New One?

Depends on **continuity evidence and threat model**:

- If the device only **failed posture checks** and patched cleanly, policy may permit revalidation/re-enrollment without changing hardware identity.
- If **private keys leaked or the host was compromised**, fresh keys/certificates and invalidating old credentials are essential; often a **new enrollment/device identity instance** is warranted.
- If the asset changes owner or tenant, prevent reusing the former owner/tenant's trust, sessions, and credentials.
- If a decommissioned machine's serial/hostname is reused, stable IDs/history must block **ghost device identities** from resurrecting.

### Re-Enrollment Is Not "Clearing a Compromised Flag"

An attacker might try re-registering a blocked device using an active User account. Returning to trusted status demands **subject proofing, protected enrollment channels, asset/tenant policies, fresh keys where required, and recovery controls**.

### State Machine Model

~~~mermaid
stateDiagram-v2
    [*] --> REGISTERED
    REGISTERED --> TRUSTED: Enrollment, proofing, posture verified
    TRUSTED --> STALE: Posture/heartbeat timeout
    STALE --> TRUSTED: Revalidation succeeds
    STALE --> QUARANTINED: Risk policy requires restriction
    TRUSTED --> SUSPECTED: Loss report / threat signal
    SUSPECTED --> QUARANTINED: Containment decision
    SUSPECTED --> TRUSTED: Investigation clears + revalidation
    QUARANTINED --> REVOKED: Credential/trust compromised or retire
    QUARANTINED --> REVALIDATING: Remediation or rebuild verified
    REVOKED --> REVALIDATING: New authorized enrollment, new credential
    REVALIDATING --> TRUSTED: Required proofs and access checks pass
    REVALIDATING --> QUARANTINED: Verification fails
    REVOKED --> DECOMMISSIONED: Retirement confirmed
    DECOMMISSIONED --> [*]
~~~

**This is an operational state example**, not a mandatory protocol. Transitioning `REVOKED → REVALIDATING` needs clear policy: it may mean **issuing a brand-new device identity**, rather than reinstating revoked certs/keys.

## 23. Race Conditions, Caches, and Out-of-Order Events

Device trust is distributed state. MDM events, IdP updates, and certificate revocations reach control points **asynchronously**, creating policy-violating gaps.

### Stale Retry Resurrecting a Device

~~~text
v41 Joiner: enroll dev-882, trust=TRUSTED
v42 Incident: dev-882 reported LOST, trust=BLOCKED
v43 PKI: cert-1 revoked

Execution order:
    v42/v43 complete
    delayed v41 enrollment retry arrives

Required:
    v41 cannot recreate trust for cert-1/dev-882
    without a new authorized recovery/re-enrollment process.
~~~

Much like JML races, an **old provisioning job** must never overwrite a **newer revocation state**. Enforce authoritative sources, per-device/identity versions, idempotency keys, and guards at **commit time**, not solely when reading queues.

### Concurrency Pitfall Table

| Race or Failure | Risk | Mitigation |
|---|---|---|
| Enrollment retry post-revocation | Trust and certs reopened. | `SourceVersion`/epoch, terminal guards, or mandatory recovery flow. |
| User Leaver after cert approval | Issues credentials to departed person. | Revalidate human lifecycle at issuance. |
| Device `LOST` while posture cache says `COMPLIANT` | API accepts stale trust. | Separate trust revocation from compliance; deny signals take precedence. |
| CA revokes before gateway updates CRL | New mTLS handshakes pass. | Monitor revocation distribution, policy freshness, gateway containment. |
| Session opened before cert revocation | Session persists. | Session termination / target authorization rechecks. |
| Re-enrollment racing incident response | Suspected-compromised device trusted prematurely. | Quarantine release conditions and verified recovery versions. |
| Two operators assign conflicting owners | Wrong revocation or lost attribution. | Optimistic concurrency, authoritative owner registry. |
| Device switches tenants while old-tenant token lives | Cross-tenant access. | Revoke old trust/sessions; issue tenant-scoped identities. |
| Revocation API times out after target changed | Unknown state; unsafe retries. | Read back by credential ID, idempotent retries. |
| Device ID reused post-decommission | Old trust attaches to another machine. | Stable namespaces, tombstones, fresh identity/attestation. |

### Never Rely on Raw Timestamps Alone as Authority

Systems track **`eventAt`, `receivedAt`, `observedAt`, and `effectiveAt`** with different semantics. A later-arriving message does not necessarily describe a newer event. For example, a cert is revoked at 10:00, then MDM delivers a posture report observed at 09:55 arriving at 10:05. Never let the older report overturn `REVOKED`.

### Linking Incident State to JML

When a device loses control, both human and machine identities may need updates. Conversely, a human Leaver can strip an assigned device of role eligibility even when the hardware itself is clean. Maintain **two independent states** and enforce both:

~~~text
resourcePermit =
    humanOrWorkloadEligible
    AND deviceTrustedForResource
    AND entitlementValid
    AND sessionValid
    AND resourcePolicyAllows
~~~

This avoids two errors: **blocking an entire org over one device** and **Permitting solely because the User stays `ACTIVE` after device revocation**.

## 24. Desired, Observed, and Effective Device Access

Successful governance checks three layers:

| Layer | Question | Example |
|---|---|---|
| **Desired trust/access** | Per incident and policy, what may the device access? | `dev-882` `LOST`: remediation channel only, zero `FinanceReports`. |
| **Observed state** | What do registry, CA, IdP, gateway, apps, and MDM report? | CA revoked `cert-1`; app cookie still active. |
| **Effective access** | Which actions can the device/key/token/session still execute at resources? | Does the API still return data for the old JWT? |

### Reconciliation Matrix

| Desired | Observed | Effective | Conclusion |
|---|---|---|---|
| Trusted device with right owner | Valid enrollment, fresh posture | Resource allows scoped access | `MATCH`. |
| `LOST` device, app blocked | IdP device blocked | SaaS local session still reads data | `RESIDUAL_ACCESS`. |
| `COMPROMISED` device, cert revoked | CA revoked | Gateway skips CRL so mTLS succeeds | `REVOCATION_ENFORCEMENT_GAP`. |
| `NONCOMPLIANT` device, remediation only | UEM quarantined | Endpoint pulls updates; Finance API Denies | `MATCH` per remediation policy. |
| `REVOKED` device, no re-creation | Old enrollment job active | API still mints device assertions | `STALE_REGRANT`. |
| Recovering device | Fresh credential, posture passes | Old key Denied, new key scoped Permit | `RECOVERY_VERIFIED`. |
| Missing session-inspection API | Registry reports blocked | Cannot verify app-local sessions | `UNKNOWN_EFFECTIVE_ACCESS`. |

**Never turn `UNKNOWN` into `VERIFIED`** to meet KPIs. An API returning `"no active devices"` despite missing permissions or truncated pagination is not clean proof.

### Controlled Negative Testing

For revoked certificates or tokens, use **authorized test credentials/identities** in suitable environments to confirm gateway rejection. Never brute-force, replay real user secrets, or run destructive production actions solely to test Deny. For sensitive actions, use reliable policy simulation/dry-runs or non-destructive test targets.

### Verification Coverage

If a laptop had 5 access paths requiring revocation and only 3 are proven blocked, **`coverage=3/5`**—not finished. Record paths, credential types, `verifiedAt`, and owners for the remaining two.

## 25. Pseudocode for Handling Uncontrolled Devices

Pseudocode illustrates **invariants and business logic**—not production code or any vendor's MDM/IdP/PKI API.

### 25.1. Incident Intake and Classification

~~~text
handleDeviceControlIncident(report):
    evidence = verifySourceAndIncident(report)
    device = resolveTrustedDevice(
        provider = report.provider,
        tenant = report.tenant,
        deviceId = report.deviceId
    )

    if device unresolved or evidence untrusted:
        recordInvestigationWithoutMutatingUnknownDevice(report)
        return IDENTITY_OR_EVIDENCE_UNRESOLVED

    current = loadCurrentDeviceStateAndVersion(device)
    classification = assessDeviceRisk(
        evidence,
        device.owner,
        device.entitlements,
        device.lastAttestation,
        device.dataClassification
    )

    with versionGuard(device):
        recordIncidentAndClassification(
            device,
            classification,
            evidence.reference,
            effectiveAt = report.effectiveAt
        )
        if classification.requiresContainment:
            transitionToQuarantineOrRevokedAccordingToPolicy(device)
            blockNewDeviceTrustAndCredentialIssuance(device)

    enqueueScopedCredentialAndSessionAssessment(
        device,
        incidentId = report.incidentId,
        stateVersion = device.currentVersion
    )

    return CONTAINMENT_STARTED_OR_INVESTIGATION_REQUIRED
~~~

**Separate `"suspected"` from `"confirmed"`**, yet do not wait for perfect forensics before blocking dangerous paths when risk policy authorizes urgent containment.

### 25.2. Revoking Impacted Paths

~~~text
reconcileCompromisedDevice(deviceRef, incidentId):
    device = loadCurrentTrustedDevice(deviceRef)
    incident = loadCurrentIncident(incidentId)
    if incident not linked to device:
        return DENY_WRONG_TARGET

    paths = inventoryRequiredCredentialAndAccessPaths(
        deviceRef,
        includeCertificates = true,
        includeSessions = true,
        includeTokens = true,
        includeLocalGrants = true,
        includeWorkloadCredentials = true
    )

    if paths.hasUnknownOwnershipOrIncompleteCoverage:
        recordInvestigationAndContainmentOwner(paths)

    for path in paths.verifiedAffectedPaths:
        if incident.policyRequiresRevocation(path):
            revokeOrRotateIdempotently(path, incident.version)
        else if incident.policyRequiresRestriction(path):
            restrictToRemediationScope(path)

    observed = readBackAllRequiredSources(paths)
    effective = verifyTargetEnforcementWhereSupported(paths)

    if observed.hasUnverifiedPaths or effective.hasResidualAccess:
        return PARTIAL_FAILURE_WITH_OWNER_AND_DEADLINE

    return VERIFIED_FOR_SCOPE_OF_CHECKED_PATHS
~~~

For **active production workloads**, coordinate dependencies and credential replacement to prevent needless outages; never blindly delete a service account merely because its host or owner appears in an incident.

### 25.3. Never Auto-Restore Trust Simply Because the Device Comes Online

~~~text
requestDeviceRecovery(deviceRef, newEnrollmentEvidence):
    old = loadCurrentDeviceAndIncident(deviceRef)
    if old.incidentState not eligibleForRecovery:
        return DENY

    proof = validateAssetOwnershipAndIdentity(newEnrollmentEvidence)
    security = validateRebuildOrRemediationAndFreshPosture(proof)
    keys = verifyFreshKeysAndRequiredCertificateIssuance(proof)
    lifecycle = verifyCurrentHumanOrServiceOwnership(old)

    if any required proof unavailable:
        return REVALIDATION_REQUIRED
    if not oldCredentialRevocationBoundaryVerified:
        return PARTIAL_FAILURE_OR_COMPENSATING_REVIEW

    newIdentity = issueOrLinkNewDeviceIdentityAccordingToPolicy(
        old.deviceRef, proof, keys, lifecycle
    )
    assignMinimalAccessUsingCurrentPolicy(newIdentity)

    if positiveAndNegativeAccessChecksPass(newIdentity, old):
        markTrustedWithIncidentClosureEvidence(newIdentity)
        return RECOVERED_VERIFIED

    quarantine(newIdentity)
    return RECOVERY_PARTIAL_FAILURE
~~~

### 25.4. Blocking Stale Jobs After Revocation/Leaver

~~~text
provisionDeviceTrust(job):
    device = loadLatestAuthoritativeDeviceState(job.deviceRef)
    principal = loadLatestOwnerOrWorkloadLifecycle(job.principalRef)

    if job.deviceVersion is superseded by device.version:
        return SUPERSEDED_NO_GRANT
    if device.trustState in {LOST, COMPROMISED, REVOKED, DECOMMISSIONED}:
        return DENY_NO_GRANT
    if principal is not eligible under current policy:
        return DENY_NO_GRANT
    if enrollmentProofOrScopeNotCurrent(job):
        return DENY_NO_GRANT

    return provisionIdempotentlyAndReadBack(job)
~~~

### 25.5. Never Hide Implicit Assumptions

- Increasing versions in one source do not establish a **global order across all sources**.
- `"Certificate revoked"` does not prove relying parties checked revocation.
- `"Wipe command accepted"` does not prove an offline device erased data.
- `"User disabled"` does not prove all tokens, local sessions, and service principals are handled.
- One User may own many devices; one device may host many identities.
- Policies must separate **immediate access cutoff** from **preserving safety-critical operations**.

## 26. Auditing, Evidence, and Traceability

Audit trails for uncontrolled devices must answer: **Which device? Who was accountable? Which access paths existed? How far did containment execute? And what proves unauthorized access ended?**

### Fields to Retain

| Field | Purpose |
|---|---|
| `incidentId`, `correlationId` | Correlate actions across MDM, IdP, PKI, PAM, Resource Servers. |
| `deviceRef`, tenant, `assetRef`, `enrollmentId` | Identify device within exact namespace; avoid confusion. |
| `assignedHumanIdentityId` / `serviceOwnerId` | Connect JML and ownership. |
| `classification`, `evidenceSource`, `confidence` | Separate suspected, confirmed, offline, and noncompliant. |
| `eventAt`/`detectedAt`/`observedAt` | Analyze detection latency and stale telemetry. |
| Lifecycle `sourceVersion`/`effectiveAt` | Block races; reconstruct state at incident time. |
| Certificate serial/issuer/key ID | Trace revoked/rotated credentials without storing private keys. |
| `sessionRef`/`tokenRef` (never raw secrets) | Track paths needing revocation. |
| Resource/action/tenant scope | Prevent over-revocation and scope impact. |
| Containment action/command status | Separate requested, acknowledged, applied, and verified. |
| Reviewer/approver, change/IR evidence | Prove authorization to act. |
| Target readback, verification result/time | Assess effective permissions. |
| Recovery enrollment/attestation lineage | Prove new device safely replaced the old one. |
| Unresolved paths, owner/deadline | Govern `PARTIAL_FAILURE`. |

### Illustrative Audit Event

~~~json
{
  "eventType": "IAM_DEVICE_TRUST_REVOKE_VERIFICATION",
  "incidentId": "INC-DEVICE-2026-008",
  "deviceRef": "uem:tenant-b:dev-882",
  "assignedIdentityId": "IAM:ID-LAN-2041",
  "classification": "LOST_CONFIRMED",
  "deviceStateVersion": 43,
  "credentialRef": "pki:issuer-a:serial-5566",
  "action": "REVOKE_CERTIFICATE_AND_BLOCK_DEVICE_TRUST",
  "observedAt": "2026-12-01T09:45:00+07:00",
  "verification": {
    "issuerRevocation": "CONFIRMED",
    "gatewayNewHandshake": "DENIED",
    "existingAppSession": "PENDING_VERIFICATION"
  },
  "overallStatus": "PARTIAL_FAILURE",
  "correlationId": "device-882-inc-008"
}
~~~

**Fields are a lesson schema, not a universal standard.** Never log passwords, raw OAuth tokens, session cookies, MFA seeds, private keys, sensitive customer data, or unnecessary forensic payloads.

### Evidence Quality and Verification Tiers

| Evidence | What It Proves | What It Does Not Prove |
|---|---|---|
| UEM reports `QUARANTINED` | Registry recorded quarantine status. | Offline device received command; other APIs blocked. |
| EDR isolation requested | Isolation command dispatched. | Sensor executed it; external credentials invalidated. |
| CA returns revoke accepted | CA recorded revocation command. | Every relying party checked status. |
| IdP reports device disabled | New logins via IdP blocked per policy. | SaaS local sessions/PATs revoked. |
| Resource API test denied | One tested action/context was blocked. | All untested paths, tenants, or sessions are blocked. |
| Complete target inventory readback | Current grants/ACLs/tokens per that API. | Effective access via paths outside that API. |

### Privacy and Device Telemetry

Device telemetry can reveal locations, personal info, installed apps, and user activity. Collect only data **required for security and incident handling**, restrict viewers, cap retention, protect logs, and follow applicable regulations/data classifications.

## 27. Monitoring Metrics for Managing Uncontrolled Devices

| Metric | What to Measure |
|---|---|
| **Time to detect device loss/compromise** | From event or indicator onset to detection. |
| **Time to block new device trust** | From incident to IdP/gateway enforcing new denies. |
| **Time to verified certificate revocation** | From revocation to target rejecting connections. |
| **Residual session duration** | How long sessions/tokens remain usable after loss of control. |
| **Unmanaged/noncompliant device access count** | Sensitive resources still accepting non-compliant devices. |
| **Unknown-owner devices** | Active devices lacking verified owners/sponsors. |
| **Stale posture accepted** | Permits granted using posture older than freshness threshold. |
| **Revocation coverage** | Share of in-scope credentials/access paths handled. |
| **Wipe/lock command acknowledgment lag** | Dispatch-to-ack delay, separating offline devices. |
| **Unverified incidents** | Incidents closed in tickets without proving access cutoff. |
| **Device re-enrollment failures/abuse** | Out-of-policy or failed recovery/enrollments. |
| **Lost devices after Leaver** | Assets/credentials still linked to departed staff. |
| **Workload credential exposure count** | Service keys/tokens potentially exposed on compromised hosts. |
| **Policy version/freshness drift** | IdP, gateway, PKI, and API out of sync on rules/status. |
| **False-positive containment impact** | Valid workloads/Users wrongly blocked due to bad mappings. |

### Metrics Must Show Denominators

Suppose 20 incidents occurred: 18 dispatched revocations, 16 got target readback, and 13 verified all access paths. Never announce **"90% fully remediated"** just because 18/20 commands fired. Separate:

- Containment/revocation dispatch rate.
- Target acknowledgment rate.
- Readback completion rate.
- Effective access checked-and-passed rate.
- Unverifiable paths, owners, and deadlines.

Never use **"all devices compliant"** as a lone goal: a compliant device with a leaked key/certificate stays risky, and a temporarily offline device is not compromised simply for missing one heartbeat.

## 28. Test Matrix for Uncontrolled Devices

Tests must span **incident classification, identity mapping, trust/revocation, JML, humans and machines, offline behavior, old sessions/tokens, delayed events, recovery, and auditing**. Use test principals and approved environments; never craft real malware, steal real credentials, or wipe production data to test.

| ID | Scenario | Expected Result |
|---|---|---|
| MI-01 | Trusted device, valid owner, fresh posture, right role. | Accesses approved resources/actions. |
| MI-02 | Unenrolled device, User signs in validly. | Resources requiring managed devices deny or prompt enrollment. |
| MI-03 | MDM heartbeat past freshness without compromise proof. | Apply stale/unknown policy; never auto-label confirmed compromise. |
| MI-04 | Laptop verified `LOST` by owner. | Block new trust/device access; handle credentials/sessions per scope. |
| MI-05 | `LOST` device offline during remote wipe. | Wipe `PENDING/UNVERIFIED`; never report erased. |
| MI-06 | Owner misreports another employee's `deviceId`. | Mapping conflict; never blindly revoke unrelated device. |
| MI-07 | CA revokes cert yet gateway hasn't updated CRL. | Flag revocation enforcement gap; not `VERIFIED`. |
| MI-08 | Gateway receives revoked cert on new mTLS handshake. | Reject per revocation policy; log audit. |
| MI-09 | TLS session existed prior to cert revocation. | Test session boundary and remaining permitted actions. |
| MI-10 | Private key leaked; cert reissued with same key. | Recovery unverified; generate new key per policy. |
| MI-11 | Two devices use same credential outside enrollment policy. | Detect clone/reuse, investigate origin, lock. |
| MI-12 | EDR reports compromise while IdP posture cache stays `COMPLIANT`. | Cache must not override incident block; check source/freshness. |
| MI-13 | Quarantined device needs agent update endpoint. | Permit approved remediation channel only. |
| MI-14 | User Lan has two devices; only `dev-882` lost. | Block `dev-882`; do not lock other devices lacking evidence. |
| MI-15 | Lost laptop holds refresh tokens and app cookies. | Handle tokens/sessions per issuer/app; measure residual rights. |
| MI-16 | IdP disabled device; SaaS PAT still accepted by API. | Not `VERIFIED`; revoke PAT or apply containment. |
| MI-17 | Device cert revoked yet dedicated SSH key works. | Flag independent SSH path; avoid false safety conclusion. |
| MI-18 | Joiner pre-enrolled before `startAt`. | Zero business data access before activation. |
| MI-19 | Joiner cancelled by HR; old enrollment job retries. | Never reopen device trust or grant permissions. |
| MI-20 | Mover shifts device to another tenant. | Revoke old-tenant trust/sessions; re-enroll in new tenant. |
| MI-21 | Reassigned laptop retains former owner's cookies. | Reset/revocation flow blocks former account access. |
| MI-22 | Leaver disabled User yet kept laptop. | Handle as unreturned/lost; block trust and credentials. |
| MI-23 | Leaver owned production server running valid service. | Revoke human access, transfer service owner; never blindly delete workload. |
| MI-24 | Staging workload credential calls production API. | Deny if trust/environment/audience mismatches. |
| MI-25 | Compromised CI host can mint fresh federated tokens. | Revoke/limit host trust source, not just old tokens. |
| MI-26 | IoT device checks in infrequently by design. | Apply device-appropriate freshness policy; never auto-wipe. |
| MI-27 | OT controller suspected compromised where isolation risks safety. | Mandate OT/safety coordination and runbook. |
| MI-28 | Revoked device auto-re-enrolls via active User account. | Recovery proofing/policy blocks unauthorized restoration. |
| MI-29 | Old-version Joiner job arrives after fresh revocation. | Never resurrect trust; mark superseded. |
| MI-30 | Revoke API times out after target updated. | Read back, idempotent retry, avoid mutating wrong credential. |
| MI-31 | CA revoked yet relying party skips OCSP/CRL offline. | Log gap, deny/contain per approved policy; never mark Verified. |
| MI-32 | Recovered device has fresh key/posture yet old PAT lives. | Recovery not fully `VERIFIED` if PAT belongs in revocation scope. |
| MI-33 | Lost/compromised device needs forensic preservation. | Coordinate IR/forensics before destructive wipe when feasible. |
| MI-34 | Wipe ack succeeded yet raw secrets were copied earlier. | Never treat wipe as resolving credential exposure. |
| MI-35 | Valid User account while device trust `REVOKED` at PEP. | Reject actions requiring trusted devices. |
| MI-36 | Valid workload identity while host node `COMPROMISED`. | Check host/workload trust; isolate or revoke per risk policy. |
| MI-37 | Revoking Device A unexpectedly breaks shared service on B. | Detect over-broad impact; check ownership/paths and compensate. |
| MI-38 | Resource API returns 403 yet commits side effect. | Test `FAIL`s; authorization must run prior to mutation. |
| MI-39 | Inventory API misses pagination, returns zero devices. | Mark `INCOMPLETE`; never report `"no remaining devices."` |
| MI-40 | Incident closed while app-local sessions stay alive. | `PARTIAL_FAILURE/UNVERIFIED`, with owner and deadline. |

### Given–When–Then Tests

~~~gherkin
Feature: A lost or compromised device cannot retain unauthorized access

  Scenario: The resource denies a lost trusted device
    Given a managed laptop was registered for Lan
    And the device is verified as LOST
    And the resource requires current trusted device posture
    When a session associated with that laptop requests sensitive data
    Then the request is denied according to the revocation policy
    And the denial is correlated with the device incident

  Scenario: A cached compliant posture cannot override revocation
    Given the device registry marks dev-882 as REVOKED
    And the IdP cache still contains a COMPLIANT posture
    When the device attempts a new privileged session
    Then the new session is denied
    And the outdated posture does not restore trusted status

  Scenario: A delayed Joiner job cannot re-enroll a revoked device
    Given an authorized security incident revoked dev-882
    And an older Joiner enrollment task remains in the queue
    When that task retries
    Then no device trust or certificate is reissued by the old task
    And the task is recorded as superseded

  Scenario: A Leaver does not silently keep device-based access
    Given a human worker has an enrolled corporate device
    And an authoritative Leaver event is effective
    When the old session requests a resource requiring an active worker
    Then access is denied under current lifecycle policy
    And local app sessions and tokens are reconciled

  Scenario: Workload recovery uses new credentials and keeps least privilege
    Given a production host with a workload identity is compromised
    And its affected credentials and trust paths were identified
    When the workload is rebuilt on a verified host
    Then newly authorized credentials are issued within approved scope
    And old affected credentials are denied where policy requires
    And unrelated workload identities are not revoked without cause

  Scenario: An offline wipe command is not proof of erasure
    Given a lost laptop has not connected to the UEM service
    When a remote wipe command is sent
    Then the wipe state remains pending or unverified
    And account and credential containment proceeds independently
~~~

### Tests Must Verify Real Enforcement

If MDM/PKI/IdP returns success while **the API still serves data for the old token**, the test must fail revocation policy. If removing the token still lets the valid User access via a new machine per policy, that can be the **correct outcome**—you do not need to freeze every user action over one lost device.

Never execute destructive production actions to `"prove Deny."` For deletion, fund transfers, deployments, or shutdowns, use sandboxes, reliable policy simulation, or approved test resources while documenting coverage limits.

## 29. Practice Scenarios

### Scenario A — Laptop Lost, IdP Blocked Yet SaaS Retains Cookies

**Context:** Lan reports a lost corporate laptop. Security unregisters the device and blocks new IdP sign-ins. However, the Finance app still honors old session cookies.

**Question:** Can we report `"all access blocked"`?

**Hint:** No. Handle app sessions, refresh/access tokens, PATs if any, and verify at the Finance API. `IdP blocked` proves only the IdP-controlled path.

### Scenario B — EDR Disconnected for 30 Hours

**Context:** An IoT device heartbeats every 48 hours by design, yet a rule copied from laptops flags over 24 hours as compromised.

**Question:** What is wrong?

**Hint:** Freshness policy mismatches the device class. Apply telemetry-based access limits without labeling compromised or wiping without other evidence, especially given safety impacts.

### Scenario C — Certificate Revoked Yet mTLS Still Connects

**Context:** The CA revoked `cert-1`. The gateway still accepts the certificate because it skips CRL/OCSP checks in certain cases.

**Question:** Does the fault lie with the CA or the enforcement point?

**Hint:** Inspect the full chain. The CA may have recorded revocation cleanly while the relying party fails to enforce it. Log a revocation enforcement gap and contain at the gateway/API per policy.

### Scenario D — Recovered Device Reuses Exposed Private Key

**Context:** Operations reimages a compromised machine and issues a fresh certificate from the same private key to avoid reconfiguring.

**Question:** Is trust safely restored?

**Hint:** Not if the private key was suspected compromised. Generate fresh keys in a trusted environment, revoke old keys/certificates, and revalidate enrollment.

### Scenario E — Employee Contract Ends While Server Keeps Running

**Context:** An employee owning a production CI node resigns. The Leaver workflow tries to delete all devices attached to that person's identity.

**Question:** Should the CI node be deleted immediately?

**Hint:** Not automatically. Revoke human admin grants, hand over service ownership, inspect secrets/tokens the leaver knew and rotate trust, while preserving valid workload continuity via replacement processes.

### Scenario F — Device Lost While User Retains Trusted Phone

**Context:** Lan loses laptop `dev-882`, while registered phone `dev-311` shows zero exposure indicators.

**Question:** Must Lan's entire Human identity be locked?

**Hint:** Depends on evidence. Block `dev-882` and its sessions at minimum. Reset/harden account credentials if exposed, yet do not automatically conclude all other devices are compromised.

### Scenario G — Mover Reassigns Laptop to Another Employee

**Context:** `dev-882` changes owner in the CMDB from Lan to Minh without wiping or revoking old sessions.

**Question:** Main risk?

**Hint:** The new holder may inherit the former user's tokens, local user state, SSH keys, or data. Perform secure reset/reimage per policy, revoke old artifacts, re-enroll, and provision permissions for the new identity.

### Scenario H — Client Certificate Stored in TPM

**Context:** A device keeps a non-exportable key in TPM, yet EDR catches malicious code running with high privileges.

**Question:** Can operations continue because the private key cannot be exported?

**Hint:** No. Attackers controlling the runtime can invoke the device/key directly. Assess compromise, contain, revoke sessions/trust, and recover the device.

### Scenario I — Remote Wipe Not Yet Received by Device

**Context:** MDM API returns 202 and queues wipe; the laptop stays offline for days.

**Question:** How should status be reported?

**Hint:** `WIPE_PENDING/UNVERIFIED`; never assert data is erased. Separately contain accounts, certificates, tokens, and assess on-device data exposure.

### Scenario J — Compromised Host Running Multiple Services

**Context:** A node runs Payments API, a metrics collector, and a deploy agent. One CI credential holds production privileges while others only read non-sensitive data.

**Question:** Should all be handled identically?

**Hint:** Evaluate all impacted credentials via the graph and threat model, prioritizing high-risk CI credentials while checking the rest. Coordinate rebuilds/rotations to avoid paralyzing valid workloads or missing node trust.

### Scenario K — Device Re-Enrolls After Being Revoked

**Context:** A lost device is found. The user logs in, the agent auto-re-enrolls, and the gateway immediately Permits sensitive APIs.

**Question:** Which conditions were skipped?

**Hint:** Ownership/chain-of-custody proof, risk remediation, fresh keys if needed, posture checks, and old credential cleanup; self-re-enrollment with a User session does not prove the device is trustworthy again.

### Scenario L — OT Device Needs Continuous Operation

**Context:** A PLC is suspected of running unauthorized firmware, yet cutting control networks immediately could halt production lines and create safety hazards.

**Question:** Should laptop-style EDR isolation be applied automatically?

**Hint:** No. Coordinate a runbook with safety engineers, OT owners, and IR to evaluate safe operating modes and phased containment—neither ignoring security nor creating physical danger.

### Scenario M — Evidence Deleted Before Investigation

**Context:** A suspected-compromised server is wiped immediately before collecting logs/memory/disk evidence despite policy requiring preservation.

**Question:** What went wrong?

**Hint:** Destroys evidence and hinders scoping secret exposure. Balance urgent containment with forensic preservation per IR/legal policy.

### Scenario N — Scanner Reports Zero Rogue Devices

**Context:** An inventory API returns only the first page, yet Security reports `"100% of devices accounted for."`

**Question:** What is the flaw?

**Hint:** Incomplete collection. Handle pagination, read permissions, sources, and `observedAt`; never infer `"non-existent"` from truncated data.

## 30. Common Mistakes

1. **Equating missed check-ins with compromise.** Stale telemetry makes trust unknown; it does not prove an attack.
2. **Locking only the User while ignoring device identity.** Certificates, tokens, local sessions, or workload keys may remain independent.
3. **Removing device registration and declaring revocation complete.** APIs may still honor old JWTs/cookies.
4. **Trusting a cached `COMPLIANT` state over an authoritative revocation.** Re-permits `LOST` devices.
5. **Revoking certificates without checking gateways.** Relying parties may skip revocation or hold stale caches.
6. **Reusing a suspected-compromised private key in a new certificate.** Fails to fix the underlying risk.
7. **Sending remote wipe and assuming data is erased.** Offline devices may never receive it.
8. **Using hostname/email as the sole primary key.** Confuses assets, Users, tenants, and reassigned hardware.
9. **Revoking all service accounts owned by a Leaver.** Breaks production while leaving exposed secrets unrotated.
10. **Allowing compromised devices to auto-re-enroll.** Attackers restore trust via weak recovery.
11. **Applying laptop posture rules to IoT/OT.** Causes false positives and safety impacts.
12. **Wiping forensic-critical machines without preservation.** Impedes determining secret-leak blast radius.
13. **Overlooking indirect access paths.** Local admin, PATs, SSH keys, delegated cloud roles, and CI tokens slip through.
14. **Failing to block stale job retries.** Old Joiner/Mover tasks resurrect certs/trust after incidents or Leavers.
15. **Closing tickets while `PARTIAL_FAILURE` persists.** Metrics misrepresent effective access.
16. **Checking only new logins.** Misses previously issued sessions, tokens, and credentials.
17. **Treating attestation/TPM as absolute compromise immunity.** Hijacked runtimes can still request valid cryptographic signatures.
18. **Leaving account recovery and enrollment unprotected.** Blocked devices simply re-register via weak flows.

## 31. Self-Check Questions

**1. Does "uncontrolled device" always mean hacked by an attacker?**

No. It may mean lost, unmanaged, failing posture, suspected key exposure, or unable to prove current trust. Classify by evidence tier.

**2. Why isn't an offline device automatically labeled compromised?**

Dead batteries, network outages, or long operational cycles cause stale telemetry. Policy may still restrict access until re-verified.

**3. How does device identity differ from human identity?**

Human identity represents a person; device identity represents a registered device/instance. One person holds many devices; one device serves multiple Users or workloads.

**4. Is a machine identity always a SCIM User?**

No. Workload principals, device certificates, cloud roles, SSH identities, and IoT credentials follow distinct models outside default SCIM User/Group scope.

**5. Is MDM reporting `QUARANTINED` proof that all cloud APIs blocked the device?**

No. Verify enforcement at IdP/gateways/APIs and address live tokens/sessions.

**6. Why doesn't CA certificate revocation guarantee new mTLS connections are denied?**

Relying parties must check revocation, freshness, chains, and acceptance policies; gateways may fail to update or fail open.

**7. If a private key sits in a TPM, is the device guaranteed safe?**

No. Compromised runtimes can hijack the device and sign with the key without exporting it.

**8. Remote wipe dispatched yet device offline: what is the true status?**

Pending or unverified until matching evidence arrives. Never claim data is erased.

**9. What lets an OAuth token keep working after device registration is deleted?**

Resource Servers may accept unexpired self-contained access tokens without querying current device state, or apps may honor independent cookies/PATs.

**10. Why distinguish key rotation from certificate revocation?**

Revoking an old certificate does not neutralize an exposed private key if that key is reused; evaluate generating fresh keys and cutting all credential paths.

**11. In Joiner, should a device enrolled before `startAt` immediately access business apps?**

Not by default. Pre-enrollment prepares hardware while access must obey effective dates and policies.

**12. In Mover laptop handovers, is changing the owner in CMDB enough?**

No. Reset/re-enroll and revoke old tokens/sessions/secrets so the new holder inherits zero prior permissions.

**13. In Leaver, should all production servers previously owned by the departing employee be deleted?**

No. Revoke human privileges, hand over service ownership, rotate affected secrets, and preserve valid workloads smoothly.

**14. Does workload identity federation eliminate host-compromise risk?**

No. Compromised hosts/workloads can mint fresh tokens while trust holds; govern identity sources, claims, audiences, and revocation.

**15. How do device trust and session trust differ?**

Device trust evaluates device/credential/enrollment; session trust evaluates sessions/tokens and ongoing conditions. Revoking one layer does not automatically close the other.

**16. Why check desired–observed–effective?**

Desired states what policy demands; observed shows target configuration; effective proves what actions still succeed. All three can diverge.

**17. If an inventory API misses pagination, can we report zero rogue devices?**

No. Incomplete data must be recorded as incomplete/unknown, never verified empty.

**18. Should a revoked device auto-re-enroll just because the User stays `ACTIVE`?**

Not by default. Require recovery proofing, incident investigation, authorized enrollment, fresh keys/certs when needed, and trustworthy posture.

**19. For OT devices, what matters alongside confidentiality?**

Safety and availability, plus physical impacts of disconnecting or wiping; coordinate OT/safety owners and runbooks.

**20. When can an incident be reported resolved?**

Only within the scope of required access paths read back and verified per policy. Track unverifiable credentials/sessions as `PARTIAL_FAILURE/UNVERIFIED` with owners and deadlines.

## Key Takeaways

- **Uncontrolled devices** are not merely "offline machines": they include **lost, unmanaged, noncompliant, compromised, or key/certificate-exposed endpoints**. Separate suspected, confirmed, and unknown states.
- **Human identity, device identity, workload/service identity, credentials, sessions, and entitlements** are distinct entities. Locking one User, device, or certificate **does not automatically close every other path**.
- **Namespaced/owned inventory, enrollment proofing, key protection, attestation, MDM/UEM, EDR, PKI/mTLS, IdP/SSO, RBAC/ABAC/PBAC, PAM, and PEPs** must coordinate to govern machine identity.
- Response follows **triage → containment → revoke/rotate → investigate/preserve evidence → recover/re-enroll → readback and effective-access verification**; never treat wipe dispatch, CA revocation, or API 200/204 as proof that all access stopped.
- **Joiner** must enroll the right device per effective date; **Mover** must clear old trust/sessions prior to handover; **Leaver** must revoke human access, device trust, and related credentials without blindly deleting valid workloads. Stale jobs must never restore access after revocation.
- For **IoT/OT**, tailor freshness/containment with safety/availability owners; for **workloads**, evaluate the host-to-service-to-credential graph and federation trust rather than a single account.
- **Desired–observed–effective access, negative tests, live token/session checks, `sourceVersion`, audits, recovery proofing, and residual-access reconciliation** restore trustworthy machine identities across the IAM lifecycle.
