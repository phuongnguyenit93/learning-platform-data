# Device Account: Device Accounts in Identity and Role Management

## 1. What Is a Device Account?

In **Identity and Access Management (IAM)**, a device can be treated as a **non-human subject** requiring its own identity to be recognized, authenticated, managed, and access-controlled. A **device account** is a record or account representing a device in an identity system, directory, management platform, or target service. Depending on technology, it may be a computer account in an enterprise directory, a device object registered in an **Identity Provider (IdP)**, or a device identity using certificates to communicate with services.

For example, laptop `LAPTOP-042`, work phones, warehouse barcode scanners, and IoT sensors can all have device identifiers. Organizations need to know: which devices exist, who owns them, whether they are trustworthy at the moment of access, which credentials they use, and which resources they are still allowed to access.

**Core point:** device identity and user identity are **two distinct entities**. Users sign in with workforce accounts; devices can be authenticated and evaluated independently. A valid access request often requires **both an authorized user, a policy-compliant device, and an appropriate context**.

This topic belongs to the **Subjects and Roles** section of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module: managing identity lifecycles, granting and revoking permissions under Joiner–Mover–Leaver (JML), integrating IdP/SSO, SCIM, RBAC/ABAC, auditing, and reducing residual access. For devices, the identity lifecycle must tie simultaneously to the asset lifecycle, owner, and authentication secrets.

## 2. Distinguishing Device Identity, Device Account, and Related Concepts

| Concept | Definition | Example | Governance Note |
|---|---|---|---|
| **Device identity** | Logical identifier of a device, provable via keys/certificates or registration relationships | `deviceId=dev-8f21` | Answers "which device?" |
| **Device account / device object** | Record representing a device in an identity system | Computer account in Active Directory (AD), device object in IdP | Not every platform calls it an "account" |
| **User account** | Account of a worker or application user | `lan@example.org` | A user's business permissions do not transfer automatically to a device |
| **Service account** | Identity for applications, services, or automated jobs | `svc-deploy-prod` | A service account may run on multiple hosts; not synonymous with a device |
| **Local account** | Account managed directly on the device OS | Local administrator, local system account | May exist outside the IdP and require separate management |
| **Device registration/enrollment** | Process of recording a device, connecting it to IdP/MDM, and applying policies | Enrolling a laptop into a device management system | Successful enrollment does not prove the device is always secure |
| **Device credential** | Secret or cryptographic material the device uses to prove identity | Private key, X.509 certificate, machine account password | Must govern issuance, protection, renewal, and revocation |
| **Device posture/compliance** | State of the device against policy at a point in time | Disk encryption, patches, endpoint protection, not reported lost | A signal for access policies, does not by itself identify the device |

Some easily confused technical details:

- An **AD computer account** is a security principal in Active Directory holding an identity and credentials for machine trust with a Windows domain. It differs from the user account logged into the machine and from local administrator accounts.
- A **Cloud IdP device object** may store an ID, registration state, organization join type, and user/device relationships. It does not necessarily share the same mechanisms or permissions as an AD computer account.
- **MDM (Mobile Device Management)** manages configuration, compliance, and device actions. MDM records, IdP records, and asset inventory/CMDB records may be separate objects that must be linked accurately.
- A **device certificate** proves possession of the corresponding private key; trusting it also requires validating trust chain, validity period, identity binding, policies, and revocation status per system design.

Thus, "deleting a device account" is a specific operation in an identity store; **complete device offboarding** also includes disabling secrets, policies, connections, access rights, and related records.

## 3. How Devices Participate in the Subject – Role – Resource Model

Access control models ask: **who/what is requesting**, **what do they want to do**, **on which resource**, and **under what conditions**?

```mermaid
flowchart LR
    U[User: User identity] --> Q[Access request]
    D[Device: Device identity] --> Q
    P[Posture: compliance state] --> Q
    Q --> E[Policy Enforcement Point]
    E --> Z[Policy Decision Point]
    Z --> R[RBAC / ABAC / access conditions]
    R --> Z
    Z -->|Allow / deny| E
    E --> A[Resource: app, API, data]
```

For example, an employee with the `Finance-Analyst` role views financial reports. The organization may add the condition that the device must be company-managed and meet security policies. Then:

- **User subject** is checked for business permission `report:read`.
- **Device subject** is checked for identity, management state, and security signals.
- **Environment** may add time, network location, session risk level, or data sensitivity.
- **Resource/action** specifies which report, read or export.

**RBAC** grants permissions by roles such as `Finance-Analyst`; **ABAC** evaluates attributes such as `device.managed`, `device.compliant`, `user.department`, `resource.classification`. Device state acts as an **access condition**, and should not automatically create business permissions for users.

### Example ABAC Policy (Pseudocode)

```text
allow(request) if
    user.status == "ACTIVE"
    and "Finance-Analyst" in user.roles
    and request.action == "report:read"
    and device.registrationStatus == "ACTIVE"
    and device.managed == true
    and device.compliant == true
    and device.riskLevel in {"LOW", "MEDIUM"}
    and resource.classification == "INTERNAL"
```

This is **illustrative pseudocode**, not configuration syntax for a specific product. Policies must source attributes from trusted origins and verify information freshness; never blindly trust `compliant=true` sent by an app on the device without verification.

## 4. Attributes to Manage for a Device Account

A device identity model typically needs the following attributes. Data scope depends on device type and privacy requirements:

| Category | Example Attributes | Purpose |
|---|---|---|
| Identification | `deviceId`, directory ID, MDM ID, asset ID, serial when appropriate | Link records across IdP, MDM, CMDB, and target services |
| Classification | Device type, OS, environment `prod/test`, application group | Select appropriate policies |
| Ownership | Owning unit, responsible person, support team, sponsoring system | Know who approves and acts when the device changes |
| Status | `PENDING`, `ACTIVE`, `SUSPENDED`, `RETIRED` | Control lifecycle and access rights |
| Trust | Enrollment method, attestation if supported, public key or certificate link | Authenticate device identity |
| Compliance | Patches, encryption, MDM policies, endpoint alerts, check timestamp | Assess risk at access time |
| Credential | Certificate ID, expiration, rotation method, revocation status | Manage secrets and trust windows |
| Auditing | Creation/activation time, updates, last authentication, approver, ticket | Trace lifecycle events |

**Never use hostname, IP address, MAC address, or serial number as sole authentication proof.** These values can change or be spoofed in many environments and do not substitute for proving credential possession. Serial numbers help asset management, yet must be cross-referenced against identifiers issued by trusted systems.

### Example Device Identity Record

```json
{
  "deviceId": "dev-8f21",
  "displayName": "LAPTOP-042",
  "deviceType": "CORPORATE_LAPTOP",
  "identityState": "ACTIVE",
  "ownerPersonId": "P-1042",
  "department": "Finance",
  "idpDeviceObjectId": "idp-device-421",
  "mdmEnrollmentId": "mdm-993",
  "managed": true,
  "compliance": {
    "state": "COMPLIANT",
    "checkedAt": "2026-11-23T08:30:00+07:00"
  },
  "credential": {
    "type": "X509_CLIENT_CERT",
    "certificateRef": "cert-ref-37",
    "expiresAt": "2027-02-20T00:00:00+07:00"
  }
}
```

This example is a **hypothetical internal model**, not a standard SCIM object or out-of-the-box API. In practice, ensure cross-system identifiers link via stable keys rather than matching solely on hostname. **Never place private keys, passwords, secrets, or raw tokens in metadata records or logs.**

## 5. Device Account Lifecycle

The device lifecycle relates to JML, yet **does not align identically** with an employee's lifecycle: a device can transfer from one person to another, get lost, have a motherboard replaced, stop operating, or be reclaimed before an employee departs.

```mermaid
stateDiagram-v2
    [*] --> Discovered: Newly purchased / asset discovered
    Discovered --> Enrolling: Verify & enroll
    Enrolling --> Active: Authenticated + policy met
    Enrolling --> Quarantined: Enrollment error / risk
    Active --> Suspended: Reported lost / violation / temp leave
    Suspended --> Active: Verify and re-issue trust
    Active --> Reassigned: Change owner person/group
    Reassigned --> Enrolling: Wipe old data, re-issue credentials
    Active --> Retiring: Decommission / retire
    Suspended --> Retiring: Cannot recover safely
    Retiring --> Retired: Revoke permissions & verify
    Retired --> [*]
```

This is a **reference diagram**. Enterprises may have `LOST`, `COMPROMISED`, `REPAIR`, `INACTIVE`, or other states depending on design. Separate **identity state**, **device state**, **compliance state**, and **account state in target applications**; they may not change simultaneously.

### 5.1. Enroll: Bringing a Device Under Management

1. **Verify origin and ownership:** device comes from an approved asset warehouse, vendor, user, or provisioning platform.
2. **Create verifiable identity:** issue an ID in the IdP/directory or device management system, linked to asset inventory and accountable person/group.
3. **Establish keys/certificates/trust:** prefer hardware-backed keys such as TPM/secure element when appropriate and supported.
4. **Apply security policies:** disk encryption, patches, firewall settings, endpoint protection, MDM, and device attestation if available.
5. **Grant least privilege:** allow the device access only to networks and services needed for its device class, role, or task.
6. **Reconcile:** verify device object, MDM enrollment, certificate, asset list, and target system state; record outcomes.

**Distinguish** between a managed device, a compliant device, and an access-authorized device. A newly enrolled device may need to stay in *quarantine* until patches and verification steps complete.

### 5.2. Operate: Running and Monitoring

- Update owner, OS, policies, compliance state, and access groups upon changes.
- Renew/rotate certificates, keys, or machine account passwords as designed; catch expiration errors before service outages.
- Detect anomalous logins, configuration drift, uninventoried devices, overdue patches, or cloned device identities.
- Review long-unused permissions and discrepancies among IAM inventory, MDM, AD, cloud platforms, and applications.

### 5.3. Suspend/Quarantine: Suspending or Isolating

When a device is lost, suspected compromised, or non-compliant, the system can **block conditional access, suspend registration, quarantine network access, disable credentials, or require re-authentication** depending on risk. Setting `compliant=false` only works at policy enforcement points consuming compliance signals; independent access paths still require inspection.

If restoring access, verify device origin and condition, re-evaluate keys/credentials, scan for malware, and re-enroll if required by design. Do not mark safe automatically merely because the device reconnects.

### 5.4. Reassign: Transferring a Device to a New Owner

When a laptop passes from Employee A to Employee B, it may retain many access traces of A: browser sessions, refresh tokens, VPN profiles, SSH keys, secret files, credential caches, and local admin rights. Changing `ownerPersonId` **does not erase those traces**.

A handover process should include: inventorying and preserving needed data, revoking the prior owner's sessions/credentials, wiping or reinstalling the device per policy, ensuring a valid device identity record, updating owner, and provisioning proper permissions for the new user. Whether to **wipe clean, reset, or re-enroll** depends on device type, data sensitivity, and management model.

### 5.5. Retire/Deprovision: Ending Usage

1. Remove the device from allowed access groups and block active sessions or connections if needed.
2. Revoke or disable certificates, keys, IdP registrations, machine accounts, VPN configs, and target service permissions.
3. Handle local accounts, credential caches, device-owned resources, and secrets used in automation.
4. Securely wipe data or destroy the device per policy; preserve data required by retention rules.
5. Cross-check AD/IdP, MDM, asset inventory, PKI, VPN/NAC, cloud, and access logs to find still-active identities.
6. Retain evidence of disablement timestamps, per-system results, incomplete items, and accountable owner.

Never mark `RETIRED` completely while a certificate, account, or key usable in another system remains unaddressed.

## 6. Device Accounts in Joiner–Mover–Leaver

JML describes changes in human/organizational relationships; these changes act as **triggers** for managing related devices:

| Event | Related Device Account Change | Risk If Only User Account Is Handled |
|---|---|---|
| **Joiner**: new employee | Provision device, enroll in IdP/MDM, link owner, set posture baseline, grant task-based access | Unmanaged devices might be used or employee lacks secure access means |
| **Mover**: role/unit change | Re-evaluate device classification, owner, network/app groups, profiles, certificates, and local rights if any | Device keeps old access channels, residual data/secrets, accumulated privileges |
| **Leaver**: relationship ends | Reclaim device, block user rights, clear sessions and credentials on machine, hand over/reimage/retire per case | Device account stays active or old user tokens still work |

**Concrete scenario:** a departing employee returns a laptop to IT. The IdP locks the employee's user account, yet the machine account in AD and the device Wi-Fi certificate remain valid. The laptop can still connect to internal networks within what the certificate permits. IT must check each access path, revoke or reissue certificates per policy, handle the machine account, wipe data, and complete handover records. Conversely, if the laptop is a shared shift device, the device identity does not necessarily get deleted when one employee leaves; separate the **departing person's rights** from the **valid rights of an active shared device**.

## 7. Device Authentication and Credential Protection

### 7.1. Common Mechanisms

| Mechanism | High-Level Operation | Key Limitations |
|---|---|---|
| **AD computer account / Kerberos** | Domain-joined machine maintains machine credentials and interacts with AD infrastructure | Domain trust does not prove all apps and data on the host are safe |
| **X.509 client certificate / mTLS** | Device proves possession of private key matching certificate; mutual authentication in TLS when configured | Must verify identity in certificate, trust chain, lifetime, permissions, and revocation |
| **Keys in TPM/secure element** | Protects private key operations inside supported hardware | Limits key copying, but does not eliminate all risks from compromised OS or apps |
| **Device registration in IdP** | Device registers keys/identifier and receives organizational join status | Must evaluate enrollment type, signal trust, and app policies |
| **MDM certificate/profile** | Management system distributes configs/credentials to managed devices | MDM enrollment does not replace verifying full access requests |
| **Workload identity** | Device/agent running workloads receives scoped machine or workload identity | Must separate physical device identity from applications running on it |

### 7.2. Credential Lifecycle

Device credentials have their own lifecycle: **issue → use → renew/rotate → suspend/revoke → expire**. Track at minimum: credential ID, bound device ID, issuer, intended purpose, expiration timestamp, accountable owner, and destruction evidence.

For certificates, policies may use short lifetimes, CRL/OCSP, target-system status checks, and PKI revocation mechanisms. Revocation effectiveness depends on the capabilities and configuration of checking systems; do not assume "revoking at the CA" drops all established TLS sessions immediately. When key compromise is suspected, consider **revoking credentials and terminating existing sessions/connections** at enforcement points.

### 7.3. Device Identity Does Not Replace User Authentication

In business applications, proving "this is a managed laptop" does not implicitly prove "the person using the laptop is an employee with the accountant role." Policies must authenticate **user and device as required** and reliably bind those signals to the same access session. On shared terminals, user identities change across sessions; roles should not be permanently bound to the machine merely because the prior user held them.

## 8. Integration with IdP, SSO, SCIM, MDM, and Target Systems

```mermaid
flowchart TD
    HR[HRIS / Human JML] --> IAM[IAM / IGA: policies and approvals]
    ASSET[Asset inventory / CMDB] --> IAM
    IAM --> IDP[IdP / Directory: user + device identities]
    IAM --> MDM[MDM / UEM: enrollment and compliance]
    IAM --> PKI[PKI: device certificates]
    IDP --> SSO[SSO / conditional access]
    MDM -->|Verified status| SSO
    PKI --> NAC[NAC / VPN / Wi-Fi / mTLS gateway]
    SSO --> APP[Enterprise applications]
    NAC --> APP
    APP --> AUDIT[Reconciliation / audit]
    IDP --> AUDIT
    MDM --> AUDIT
    PKI --> AUDIT
```

Interpret these connections accurately:

- **IdP** can manage user and device objects and supply data for sign-in policies. Which system is authoritative for `deviceId` depends on architecture.
- **SSO** (typically via SAML/OIDC) primarily handles federated sign-in. Device posture can serve as an input to IdP conditional access; SSO alone does not revoke all certificates, machine accounts, or API keys on a device.
- **SCIM** standardizes provisioning of objects like **User** and **Group**, plus supported extensions. Do not assume an arbitrary SCIM connector can manage *device accounts* or device certificates under a single uniform schema. Device lifecycles may require dedicated IdP/MDM/PKI APIs, directory protocols, or custom integrations.
- **MDM/UEM** manages enrollment, configuration, compliance, and device commands; **EDR** provides endpoint risk detection and response signals.
- **NAC/VPN/Wi-Fi/gateways** are device network enforcement points that may validate certificates and connection policies independently of app SSO.
- **IGA, IAM, and auditing** govern ownership, exception approvals, access reviews, and cross-system revocation tracking.

A common implementation problem is **one device having multiple IDs**: asset tag, hostname, `deviceId` in IdP, enrollment ID in MDM, and certificate serial. Maintain a verifiable mapping table with data source and update timestamp. Never match solely by display name, as names easily change or collide.

## 9. Device Permissions: RBAC, ABAC, and Least Privilege

### 9.1. Device RBAC

Enterprises can group devices by purpose, for example:

| Device Group | Illustrative Access Need | Should Not Receive Automatically |
|---|---|---|
| `CORP-WORKSTATION` | Configuration, update, authentication services, and user-authorized apps | Production infrastructure admin rights |
| `WAREHOUSE-SCANNER` | Narrowly scoped warehouse APIs | Full CRM, accounting data, management networks |
| `KIOSK-DEVICE` | Kiosk application and controlled maintenance services | Privileged user logins across all systems |
| `IOT-SENSOR` | Send telemetry to designated endpoint/messaging topic | Read other devices' data or administer cloud |

These groups represent **device roles/trust classes**, not human business roles. Depending on the system, they may be enforced at the network, gateway, API policy, or cloud IAM layer.

### 9.2. Device ABAC and Changes Over Time

ABAC can inspect `device.type`, `managed`, `compliant`, `ownerTeam`, `credentialExpiry`, `device.riskLevel`, and `environment`. For high privileges, require step-up authentication or contextual access conditions. For example, a sensor may publish data to its topic only while its certificate identity is valid and belongs to an active project.

Watch **posture freshness**: a compliance signal recorded three weeks ago may be insufficient for a decision right now. Design must define signal acceptance windows, how to handle MDM unavailability, and policy when status cannot be verified. For sensitive resources, do not default to *allow* when the posture source is unreachable.

### 9.3. Care with Multi-User Devices

Shared workstations, kiosks, and lab machines can have many users logging in. Machine permissions (connecting to networks or running kiosk apps) should stay separate from individual user permissions (viewing reports, approving transactions). Never map `deviceId → HR role` statically when users rotate frequently.

## 10. Auditing and Reconciliation to Detect Residual Access

**Residual device access** arises when a device has been reclaimed, changed owners, or retired yet still retains access through some path. Frequently overlooked traces:

- Directory computer account still enabled; network/VPN groups unremoved.
- Machine or Wi-Fi certificate still valid and accepted at gateways.
- Old device object still exists in IdP after the device was reassigned to someone else.
- Local accounts, login profiles, tokens, SSH keys, API keys, or app secrets left on the device unhandled.
- MDM record deleted while an app or cloud policy still trusts old credentials.
- Device lacking a clear owner, absent from asset inventory, yet still appearing in authentication logs.

### Multi-Source Reconciliation

```text
for device in inventory + idpDevices + mdmDevices + pkiCertificates:
    actual = collectState(device, ["IdP", "AD", "MDM", "PKI", "NAC", "VPN"])
    expected = policyFor(device.lifecycleState, device.owner, device.type)
    differences = compare(expected, actual)

    if differences:
        createFinding(device, differences, owner, dueDate, severity)
        enforceImmediateRestrictionIfRequired(device, severity)
        verifyRemediationFromTargetSystems()
```

This is **conceptual pseudocode**, not an executable tool. Reconciliation must distinguish devices on temporary leave, under repair, awaiting reassignment, and retired. A stale record does not necessarily have live access, yet is a signal to inspect. Conversely, absence of a record in one IdP does not prove all credentials are disabled across other systems.

### Evidence to Retain

| Event | Minimum Evidence |
|---|---|
| Enrollment | Verification source, asset ID, device ID, owner, enrollment type, approver, timestamp |
| Grant or change permissions | Before and after groups/permissions, policy version, request and approver if required |
| Owner change | Who handed over, who received, how data/credentials were handled, re-issuance verification |
| Risk detection | MDM/EDR signals, timestamp, isolation action, who approved restoration |
| Retire/Leaver | Accounts and credentials revoked per system, timestamps, final check outcome, open exceptions |

Logs should carry a **correlation ID** tying source events, IAM workflows, and target commands. Protect device data linked to individuals and avoid storing secrets or personal data beyond audit needs.

## 11. Real-World Scenarios from Provisioning to Revocation

### Scenario A: New Employee Joins with a New Laptop

A new hire starts in Finance. HRIS generates a Joiner event while IT stockroom issues a laptop with an asset tag. The device enrolls in IdP and MDM, sets up keys/certificates, applies security config, and binds `ownerPersonId`. The user receives a separate user account and `Finance-Analyst` role. When accessing reports, policy checks **user role + managed device + current compliance state**. If either side fails, access is denied or remediation is required per policy.

### Scenario B: User Transfers Departments While Keeping the Device

The user moves from Sales to Finance. Mover updates user permissions while checking whether the laptop holds VPN profiles, network groups, app-access certificates, or cached app secrets tied to Sales. Some device configurations remain (MFA, encryption); others must be removed or re-issued. **Changing only the user's group in the IdP does not reliably remove endpoint and network resource access.**

### Scenario C: Employee Leaves, Laptop Is Reused

Leaver disables the user account and revokes sessions and business rights. IT reclaims the laptop, wipes data per policy, handles credential caches, certificates, and local accounts, and decides whether to keep or re-enroll the device object. The next recipient is verified and granted separate permissions. Handover evidence must confirm **no sessions, credentials, or personal rights of the previous user remain**.

### Scenario D: IoT Sensor Is Lost or Has Hardware Replaced

A sensor sends telemetry via mTLS to a gateway. When lost, the system locks the device identity, revokes its certificate, and denies connections per gateway policy, while updating asset status. When a board or entire unit is replaced, re-verify device origin and issue a new identity/keys per policy. Never automatically copy old private keys onto new hardware merely to preserve an operational ID.

## 12. Common Operational and Control Metrics

| Metric | Meaning | Practical Value |
|---|---|---|
| **Orphan device identities** | Device identities lacking valid owner/asset or unreconciled | Catch forgotten managed objects |
| **Inactive-but-enabled devices** | Devices past expected activity yet accounts/credentials stay enabled | Prioritize residual access checks |
| **Credential nearing expiry** | Credentials nearing expiration without renewal plans | Prevent outages and rushed re-issuance |
| **Deprovisioning completion time** | Time from revocation trigger to verified completion at target systems | Measure true access-closure lag |
| **Compliance signal freshness** | Age of posture info at decision time | Avoid trusting stale compliance data |
| **Unlinked IdP–MDM records** | Device objects mismatched between IdP and MDM | Detect sync errors and wrong owners |

SLAs should be risk-tiered; for instance, a lost laptop holding credentials to sensitive systems takes priority over an isolated lab device. Never treat "wipe command sent" as proof data was erased when the device is offline; track execution outcomes and enforce infrastructure-side blocks.

## 13. Device Account Implementation Checklist in IAM Lifecycle

1. **Identification:** Does every managed device have a durable ID, device type, and clear owner? Are IDs accurately linked across asset inventory, IdP, directory, and MDM?
2. **Verification:** Does enrollment verify origin? Do credential mechanisms protect private keys, enforce lifetimes, and support revocation?
3. **Authorization:** Are device permissions separated from user and service account permissions? Do RBAC/ABAC enforce least privilege and evaluate posture timely?
4. **JML:** Does Joiner link owner; Mover revisit device access; Leaver handle device accounts, tokens, certificates, local accounts, and asset return?
5. **Response:** When a device is lost, suspected compromised, or non-compliant, are real access paths blocked with a reliable recovery process?
6. **Reconciliation:** Do you periodically reconcile state across asset inventory, IdP, AD, MDM, PKI, VPN/NAC, and target services?
7. **Auditing:** Can you prove who issued/changed/revoked credentials, when, in which systems, and with what actual outcome?

### Key Takeaway

**A device account is a technical identity representing a device and its trust relationships; it does not replace user accounts, business permissions, or device security posture.** In IAM lifecycle management, link devices to owners, manage keys/certificates, enforce least privilege, evaluate posture, execute JML, and **reconcile revocation across every target system**. That is how to curb orphaned device accounts and reduce residual access permissions when devices or owners change.
