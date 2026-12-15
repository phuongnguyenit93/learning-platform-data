# Device Identity in the IAM Identity Model

## 1. What Is Device Identity and Why Must IAM Manage It?

In an **Identity and Access Management (IAM)** system, an employee may access the same account from a corporate laptop, a personal phone, or a public computer. Successful authentication of the employee is not enough to conclude that **the device being used** is trusted, managed by the organization, or permitted to access sensitive data.

**Device identity** is the set of information and mechanisms used to identify a specific device, link it to a management record, and, when necessary, **verify that the device genuinely holds a registered key/credential**. This identity helps:

- Distinguish managed devices from unregistered or revoked devices.
- Enforce access policies based on **user + device + resource + context**.
- Manage devices during **Joiner–Mover–Leaver** events, ownership transfers, device loss, and decommissioning.
- Issue, rotate, and revoke credentials/certificates associated with a device.
- Investigate incidents and reduce **residual access** when employees leave or devices exit the fleet.

This lesson belongs to the **Identity Model** chapter of **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. Its scope covers device identification, authentication, and lifecycle, while connecting with IdP, SSO, SCIM, RBAC/ABAC, service account governance, auditing, and the human **Joiner–Mover–Leaver** model.

**Running example:** Linh works in Finance. Linh signs in via SSO with her corporate account on an enrolled laptop holding a valid device certificate. The system may allow Linh to view internal reports. If Linh switches to an unregistered personal laptop, her user account is still valid, yet policy can deny downloading sensitive reports to that machine.

## 2. Distinguishing User, Device, and Application Identities

| Subject | What the Identity Represents | Example Authentication Proof | Typical Lifecycle |
| --- | --- | --- | --- |
| **Human identity** | Employee, partner, customer. | Passkey, MFA, SSO/OIDC session. | Joining, role change, offboarding, contract termination. |
| **Device identity** | Laptop, phone, physical server, IoT/OT device. | Hardware-bound private key, machine certificate, enrollment-issued credential. | Procurement/init, enrollment, assignment, management change, loss, revocation, disposal. |
| **Workload/service identity** | Application, container, background task, service account. | Workload identity token, service certificate, managed key. | Deployment, version update, credential rotation, service retirement. |

A server may carry a **device identity** for its hardware/OS alongside multiple **workload identities** for services running on it. Do not automatically assume those workloads share identical permissions simply because they run on one host. Likewise, a laptop may be used across shifts by multiple people; a device identity **does not replace** individual user identities.

Further distinctions:

1. **Identifier:** a lookup string such as an asset ID or device ID in MDM. It can be copied or spoofed if unprotected.
2. **Credential:** a private key/certificate or secret the device uses to prove possession. Assurance depends on how keys are issued and protected.
3. **Enrollment/registration:** the workflow establishing the binding among the device, credential, organization, and management record.
4. **Device posture:** security state such as disk encryption, OS version, patch level, EDR status, screen lock, root/jailbreak status, etc. Posture changes over time.
5. **Authorization:** the decision on whether a specific request is allowed after evaluating user, device, permissions, and resource.

Thus, **"knowing the device name," "authenticating the device," "device meets security posture,"** and **"device is authorized for access"** are four distinct conclusions.

## 3. Types of Device Identifiers and Trust Levels

| Data / Signal | Appropriate Use | Key Limitations |
| --- | --- | --- |
| **Asset tag** | Inventory tracking, department assignment, handover. | Can be relabeled; not an authentication credential. |
| **Serial number, IMEI, firmware UUID** | Cross-referencing devices with procurement/MDM records from trusted sources. | Can be exposed, read, or spoofed in some environments; uniqueness depends on vendor. |
| **MAC address, IP address, hostname** | Network operations and diagnostics. | Easily changed or spoofed; MAC addresses are also randomized on many platforms. |
| **MDM/UEM-generated Device ID** | Internal reference key to look up enrollment and compliance records. | A bare ID does not prove the sender of a request is the registered device. |
| **X.509 certificate + device private key** | Cryptographic authentication via mTLS/EAP-TLS when trust chains and key possession are verified. | Quality depends on certificate issuance, key storage, CA governance, and revocation. |
| **TPM / Secure Enclave / secure element key** | Reduces key-copying risk; can support attestation where platform and policy permit. | Does not independently prove the machine is malware-free or the user is authorized. |
| **Device fingerprint** | Auxiliary risk signal (OS, browser, network traits, etc.). | Unstable, privacy-sensitive; never use as sole authentication proof. |

**Principle:** never treat a serial number, IMEI, MAC address, or client-submitted `deviceId` field as a device "password." Authenticating a device requires a **trusted enrollment** process and **proof of possession**, such as signing a challenge with a private key or performing mTLS with a registered key.

### What Fields Typically Make Up a Device Identity?

A management record may have this conceptual structure:

```yaml
deviceId: dev-7c13
assetId: LAPTOP-FIN-024
organizationId: org-example
assignedUserId: user-4821
ownershipType: CORPORATE
platform: WINDOWS
management:
  provider: UEM
  enrollmentState: ENROLLED
  compliance: COMPLIANT
  postureObservedAt: "2026-11-20T08:30:00Z"
credential:
  type: X509_CERTIFICATE
  certificateThumbprint: "example-sha256-thumbprint"
  expiresAt: "2027-02-01T00:00:00Z"
lifecycleState: ACTIVE
```

This is **illustrative YAML to explain the data model**, not a mandatory schema for an MDM or IAM product. Credentials should hold **references or metadata only**; never embed private keys, passwords, or refresh tokens in published records or logs.

A device entity may exist even before a certificate is issued. When replacing hardware or re-issuing certificates, management records must track links between the **device ↔ active credentials and revoked credentials** to support investigations and avoid confusing new and old hardware.

## 4. Device Identity Lifecycle

```mermaid
flowchart LR
    A["DISCOVERED / asset recorded"] --> B["PENDING_ENROLLMENT"]
    B --> C["ACTIVE / managed"]
    C --> D["QUARANTINED / non-compliant"]
    D --> C
    C --> E["LOST_OR_STOLEN / suspected loss"]
    D --> F["RETIRED / decommissioned"]
    E --> F
    C --> F
    F --> G["REVOKED / credentials revoked"]
```

State names are examples for an internal workflow; MDM products may define different states and transitions. Crucially, **actions can happen in multiple orders**: when a device is reported lost, credentials must be revocable and access blocked **immediately upon notification**, without waiting until final disposal.

| Stage | Core Activities | Conditions to Verify |
| --- | --- | --- |
| **Discover / intake** | Inventory, identify procurement/ownership source, custodian. | Asset has a trusted origin and does not duplicate another device. |
| **Enroll / register** | Verify enrollment rights, apply management profiles, generate keys, issue certificate, link IdP/MDM. | Device and enrollment are accepted; private key resides in appropriate protected storage. |
| **Operate** | Check posture, deploy patches, rotate credentials, evaluate access per request. | Enrollment remains active, compliance signals are fresh, access matches policy. |
| **Transfer / handover** | Revoke prior user's access, wipe data per policy, change owner, re-enroll if needed. | No residual sessions, apps, or data from the previous user. |
| **Quarantine** | Restrict access when non-compliant or suspected of issues. | Allow connections only to remediation infrastructure per policy. |
| **Lost / stolen / compromise** | Immediately block access paths, revoke certificates/tokens, trigger incident response. | Record block timestamp and verify enforcement at target apps. |
| **Retire / disposal** | Revoke identity, credentials, network access, app rights; securely wipe data by device type. | Record closed, credentials rejected, disposal evidence archived. |

Systems should retain **state history** for auditing; do not delete records immediately upon retirement if incident investigation or revocation proof may be needed.

## 5. Trusted Device Enrollment

A typical enrollment flow for a corporate laptop:

1. **Verify device provenance:** check procurement inventory, issuance, and alignment with the organization's deployment program. For automated vendor enrollment, verify origin and administrative ownership.
2. **Authenticate enrollment authority:** the admin, recipient user, or automated flow must prove authority to enroll the device into the organization's tenant. Enrollment tokens should be time-bound and purpose-limited.
3. **Generate device keys:** prefer generating the private key directly inside a TPM/secure element when supported and configured per policy, avoiding generating keys elsewhere and transmitting them over insecure channels.
4. **Attestation (if available):** verify hardware/software claims regarding key origin, key protection properties, or boot state per platform capabilities. Validate issuer trust, challenge freshness, and claim timestamps.
5. **Issue credentials:** internal PKI/CA or credential manager issues a certificate with appropriate scope, validity period, and usage policy.
6. **Link and manage:** UEM/MDM records device, owner, groups, and mandatory configurations; IdP/conditional access receives status signals when integrated.
7. **Verify completion:** test authentication with the issued key, verify compliance, and confirm access rules before permitting sensitive resource usage.

**Attestation is not a guarantee of "absolute safety."** A key may genuinely originate in a TPM while the device is running malware; a valid posture report at 09:00 does not guarantee the device remains compliant at 16:00. Re-evaluate according to resource sensitivity and signal freshness.

### Corporate-Owned vs. BYOD

| Device Type | Common Management Approach | Privacy and Handling Boundaries |
| --- | --- | --- |
| **Corporate-owned** | Full device management, disk encryption, EDR, key protection, policy-driven revocation and wipe. | Maintain transparency on data collection and administrative permissions. |
| **BYOD (Bring Your Own Device)** | Work profile/app management, data containers, access policies, platform-supported device posture. | Collect only necessary signals; prefer selective work-data wipe without arbitrarily erasing personal data. |
| **Shared/kiosk device** | Stable machine identity, per-session personal login, automatic user session cleanup between shifts. | Never use a shared device identity to attribute actions to an individual. |
| **IoT/OT device** | Per-device certificate, inventory, network segmentation, firmware/updates per device capability. | May lack MDM support; choose compensating controls and practical replacement/revocation procedures. |

Do not apply one enrollment policy to all device types. Device controls must match ownership rights, technical capabilities, risk level, and data protection commitments.

## 6. How Does Device Authentication Work?

### Device Certificates and mTLS

In **mutual TLS (mTLS)**, both server and client authenticate with appropriate certificates/keys. When a device acts as the TLS client, it proves possession of the private key matching an accepted certificate. The server or gateway must check:

- The trust chain and whether the CA is authorized to issue device certificates.
- Certificate validity, key usage/Extended Key Usage where applicable, and matching names or identity bindings.
- Revocation status via system-supported mechanisms (CRL/OCSP or blocklists/certificate management with adequate freshness).
- Binding of the certificate to the **device record**, tenant, and current enrollment/key status.

**mTLS proves client control over a credential**, not who is physically operating the machine. If a certificate is copied out of weak storage, another machine can impersonate the device until detection/revocation takes effect.

### Wi-Fi/VPN and EAP-TLS

For corporate networks, **802.1X/EAP-TLS** commonly uses machine or user certificates to authenticate to AAA/RADIUS infrastructure. The network may assign VLANs/ACLs per policy. Connecting to corporate Wi-Fi does not inherently grant read rights to financial systems; APIs must still perform their own authorization checks.

### SSO/IdP and Device Status

In an SSO flow, the IdP authenticates the **user**. Some platforms also receive signals indicating a registered device, compliance status, or keys bound to the login environment. **Conditional Access** systems can require MFA, a managed device, or block access based on risk.

Not every OIDC/SAML application receives a verifiable "device identity." If access decisions rely on device state, verify where the signal comes from, how it is protected, how fresh it must be, and which session it binds to. **A user's ID token does not inherently prove device status** unless the protocol and IdP provide corresponding attested signals.

### SCIM and Device Identity

**SCIM** is primarily used to manage objects like `Users` and `Groups` in target systems, keeping **human identity** lifecycles and entitlements consistent. SCIM is not a device attestation protocol and does not inherently sync MDM records or revoke machine certificates. Enforcing device policies in applications requires integrating with an IdP, UEM/MDM, gateway, or trusted posture source.

## 7. Architecture Combining User Identity and Device Identity

```mermaid
flowchart TB
    HR["HRIS: Joiner–Mover–Leaver"] --> IGA["IAM/IGA: ownership and rights"]
    IGA --> IDP["IdP: user identity, SSO/MFA"]
    ASSET["Asset inventory: device/owner"] --> MDM["MDM/UEM: enrollment and posture"]
    CA["PKI/CA: certificate lifecycle"] <--> MDM
    DEVICE["Device: device key + user session"] --> GATEWAY["Gateway/PEP: verify certificate/session"]
    IDP --> GATEWAY
    MDM --> SIGNAL["Device compliance/trust source"]
    SIGNAL --> POLICY["PDP: RBAC + ABAC + device rules"]
    IGA --> POLICY
    GATEWAY --> POLICY
    POLICY --> GATEWAY
    GATEWAY --> API["Application/API: per-resource checks"]
    CA --> GATEWAY
```

In this diagram, the **PEP (Policy Enforcement Point)** enforces allow/deny decisions; the **PDP (Policy Decision Point)** computes decisions against policies. The API remains responsible for checking permissions on **specific objects** (e.g., exact report, department, tenant), even after the gateway verifies the device.

In real deployments, the gateway must never blindly trust headers like `X-Device-Id` sent by an Internet client. When forwarding device info, enforce a strict trust boundary: the gateway **verifies** proof first, strips spoofed external headers, and passes identity context over a protected internal channel or verifiable token.

## 8. Device-Based Authorization Using RBAC and ABAC

An access decision can be expressed as:

> **allow = authenticatedUser ∧ authorizedAction ∧ trustedDevice ∧ acceptableContext ∧ authorizedResource**

This is a conceptual formula; real systems also require deny-overrides, approved exceptions, and handling for missing or stale attributes.

| Attribute | Example | Trusted Verification Source |
| --- | --- | --- |
| User identity | `user-4821`, active employment. | IdP and trusted HR/IGA source. |
| Role/entitlement | `FINANCE_REPORT_READER`. | Current permissions from IAM/app policy; never trust client-supplied roles. |
| Device identity | `dev-7c13`, certificate bound. | MDM/registry and verified proof of key possession. |
| Device posture | Disk encryption on, supported OS, compliance = true. | MDM/EDR or posture evaluator within defined freshness bounds. |
| Resource | Finance report, `INTERNAL` or `RESTRICTED` data. | Resource store/manager, not client-supplied labels. |
| Environment | Action sensitivity, risk level, location, time. | Trusted signal sources and risk policies. |

### Illustrative Policy Example

```yaml
policyId: finance-report-download
effect: allow
subject:
  employmentStatus: ACTIVE
  requiredRole: FINANCE_REPORT_READER
device:
  registered: true
  lifecycleState: ACTIVE
  ownershipType: CORPORATE
  compliant: true
  maxPostureAgeMinutes: 30
  credentialNotRevoked: true
resource:
  tenantMustMatchSubject: true
  classification: RESTRICTED
action: DOWNLOAD
fallback: DENY
```

This is **illustrative pseudoconfiguration**, not directly applicable syntax for a specific IdP/PDP. For example, it restricts **downloading RESTRICTED reports** to active corporate laptops compliant within the past 30 minutes. Organizations might allow **viewing** on other devices with added safeguards while still prohibiting **downloads**; policies must evaluate exact actions rather than lumping everything into one "access allowed" flag.

### Backend Verification Example

```java
// Java pseudocode; identity context is supplied only by a trusted gateway/IdP.
Report downloadReport(RequestContext request, String reportId) {
    UserIdentity user = trustedIdentityProvider.requireUser(request);
    DeviceIdentity device = trustedDeviceGateway.requireVerifiedDevice(request);
    Report report = reportRepository.find(reportId);

    if (!user.isActive()) {
        throw new AccessDeniedException("inactive_user");
    }

    // Re-check current status and freshness; deviceId is only a lookup key.
    DeviceRecord current = deviceRegistry.lookup(device.id());
    if (!current.isActive()
            || !current.credentialMatches(device.verifiedCredential())
            || !current.hasFreshCompliantPosture()) {
        throw new AccessDeniedException("device_not_trusted");
    }

    if (!policy.canDownloadReport(user, current, report)) {
        throw new AccessDeniedException("forbidden");
    }
    return report;
}
```

The `trustedDeviceGateway` check must genuinely tie back to cryptographic verification or a trusted assertion; **reading a cookie or `deviceId` header and calling it "verified" is insufficient**. In distributed systems, balance reading live status, TTL caching, and risk level; ultra-sensitive actions may require immediate re-evaluation.

## 9. Device Identity in Joiner–Mover–Leaver

User accounts and devices follow distinct lifecycles connected through relationships like **assigned-to**, **managed-by**, **approved-for**, and **credential-issued-to**.

| Event | User Actions | Device Actions | Residual Access Check |
| --- | --- | --- | --- |
| **Joiner** | Verify identity, create IdP account, assign initial roles. | Issue hardware, enroll in UEM, issue certificate/keys, assign owner, apply security baselines. | Deny unauthorized data access prior to start date; verify correct device and rights afterward. |
| **Mover** | Revoke old roles, assign new roles, check separation of duties. | Update assigned owner/policy groups as needed; re-evaluate posture or dedicated hardware; reissue credentials if trust scope changes. | Ensure the old device does not retain ACLs, VPN, or entitlements from the prior unit. |
| **Leaver** | Lock IdP, revoke sessions/refresh tokens, deprovision apps via SCIM/API. | Retrieve device, block certificates/device logins, terminate sessions, reassign or dispose per policy. | Check local accounts, certificates, VPN/Wi-Fi, API tokens, offline files, and shared permissions. |

### Scenario 1: Mover Changing Departments

Mai moves from Sales to Audit. Her SSO account stays the same, yet:

1. IAM revokes Sales data permissions Mai no longer needs.
2. MDM/UEM updates the user–device relationship and configuration groups when the new department imposes stricter security requirements.
3. Audit system policies require disk encryption, EDR, managed credentials, and sufficiently fresh compliance.
4. Grant Audit roles matching her duties; if the laptop fails posture checks, require remediation or hardware replacement before allowing access.
5. Review certificates, VPN profiles, synced folders, and old-team software to eliminate leftover data/access.

**It is not always necessary to replace or wipe the entire device identity** on role transfer: the choice depends on management model, data sensitivity, and whether credentials bind to user or device. What is mandatory is evaluating and properly revoking old permissions.

### Scenario 2: Leaver with a Corporate Laptop

Before An's departure date, systems need an inventory of managed laptops, phones, and all associated credentials. At the effective departure time, synchronize IdP, application, and device access states; require hardware return, revoke VPN/Wi-Fi certificates or enforce corresponding block policies, terminate revocable sessions, and verify data handover.

**Never disable only the IdP and consider the job finished.** A VPN using an independent machine certificate may still connect; an app with local sessions may stay usable; the device holds offline data. Therefore, check **device trust**, **account trust**, **sessions/tokens**, and **data access** across every pathway.

### Scenario 3: Lost or Suspected Compromised Device

Upon a lost-device report, an incident workflow can:

1. Immediately transition device state to `LOST_OR_STOLEN` or `QUARANTINED`.
2. Revoke certificates or apply denylists at authentication points; address VPN/Wi-Fi/mTLS and non-hardware-bound credentials.
3. Revoke sessions/tokens as supported by IdP, gateway, and apps; consider locking the user account if credential exposure is suspected.
4. Trigger remote lock or corporate data wipe if supported, while recognizing offline machines may not immediately receive the command.
5. Inspect logs for anomalous access, document the incident, and restore access only after investigation/re-verification.

Never return a device to `ACTIVE` purely on a verbal claim of "found the laptop"; verify integrity, management status, and issue fresh credentials where appropriate.

## 10. Certificates, Private Keys, Tokens, and Revocation Challenges

Certificates have expiration dates, but **expiration does not substitute for early revocation** when a machine is lost, changes owners, or suffers key compromise. A well-designed system manages all of these simultaneously:

- **Certificate lifecycle:** issuance, renewal, distribution, key rotation, revocation, expiration, and post-revocation access testing.
- **Private keys:** store in protected hardware regions where available; never export keys to unencrypted logs/backups; plan for TPM loss or motherboard replacement.
- **Sessions and tokens:** minimize unnecessary lifetimes; verify claims/issuer/audience/expiry; use revocation or risk-based re-evaluation.
- **Posture signals:** enforce explicit TTLs; stale "compliant" reports must not remain trusted indefinitely.
- **Offline access:** downloaded files or local copies do not vanish when credentials are revoked; enforce encryption, data governance, and incident response policies.

When using CRL or OCSP, failure behavior when revocation-checking services are unavailable must be decided based on risk. Never assume a gateway automatically checks latest revocation status unless configured, enabled, and tested.

### Why "Deleting from MDM" Does Not Equal "Revoking All Permissions"

Deleting a management record removes the lookup source and remediation channel, while previously issued certificates, local accounts, app sessions, or API keys may remain valid. Safe retirement should **block access first**, execute revocation/reconciliation across target systems, and only then close or archive the management record per policy.

## 11. Common Security Risks

| Mistake | Attack / Consequence | Recommended Control |
| --- | --- | --- |
| Trusting raw `deviceId` from requests | Client claims to be a managed device. | Authenticate with keys/credentials and trusted assertion channels, never self-declared values. |
| Using MAC/serial as sole proof | Identity spoofing, bypassing device policies. | Use trusted enrollment and proof of possession. |
| Easily copyable certificates and private keys | Another device uses stolen credentials. | Non-exportable keys where supported, verified attestation, rotate/revoke. |
| Not binding devices to tenant/owner | Credentials from another unit misused out of context. | Verify registry link, issuer, tenant, owner, and policy. |
| Checking posture only at enrollment | Machine later loses patches/EDR yet retains access. | Continuous or TTL/risk-based posture checks; quarantine when needed. |
| Deleting MDM record before revoking credentials | Lose management visibility while old access paths persist. | Revoke, reconcile every target system, then retire. |
| Sharing one certificate across hundreds of devices | One key leak compromises the entire fleet. | Unique identity/credential per device; centralized issuance management. |
| Relying purely on network trust | Machine on VPN accesses data beyond its permissions. | API/resource-level authorization, least privilege, and network segmentation. |
| Using fingerprinting beyond stated purpose | Privacy violation; unreliable signals. | Data minimization, clear purpose/retention, cryptographic authentication. |

**A managed device does not mean a malware-free device**; compliance is one input into risk decisions, never a license to bypass user and data authorization checks.

## 12. Audit, Reconciliation, and Lifecycle Metrics

Useful logs to demonstrate device identity lifecycles are genuinely enforced:

| Event Group | Required Fields (per Data Policy) | Investigation Question |
| --- | --- | --- |
| Enrollment | Device ID, asset ID, owner, tenant, enrollment method/authority, timestamp, outcome. | Who enrolled the device, and via what mechanism? |
| Credential issuance | Cert reference, fingerprint, issuer, expiry, device ID, status. | Which credential is bound to which device? |
| Posture/compliance | Device ID, signal source, timestamp, outcome, failure reasons. | Which policies did the device satisfy at access time? |
| Access decision | User ID, verified device ID, action, resource scope, policy/version, allow/deny, correlation ID. | Why was access granted or denied? |
| Transfer/retire/lost | Before/after state, operator, approval, revocation timestamps, errors and retries. | Has device access ended across every system? |

Store only fields needed for operations/auditing; minimize PII and **never log private keys, access tokens, refresh tokens, or secrets**. Avoid exposing serials/IMEIs or device location unnecessarily. Apply appropriate retention, log access controls, and correlation IDs to link HR, IdP, MDM, and gateway events.

Metrics to track:

- **Enrollment coverage:** percentage of devices permitted access that hold valid records/credentials.
- **Compliance freshness:** percentage of devices with posture signals within policy age limits.
- **Orphaned devices:** devices lacking a valid owner while retaining active credentials or access.
- **Revocation latency:** time from lost-device/Leaver event until enforcement points actually reject old credentials/sessions.
- **Expired/expiring credentials:** count of expired or soon-to-expire certificates not yet rotated.
- **Reconciliation drift:** discrepancies among MDM, PKI, IdP, VPN, inventory, and applications.

Measuring only "revoke command sent" is insufficient; separate **request time**, **target system confirmation**, and **observed/tested access denial**. If a target service fails to respond, record the error and responsible owner rather than marking it complete.

## 13. Implementation Checklist for an Application or Organization

1. **Define device types and sources of truth:** corporate/BYOD/shared/IoT, assets, owners, tenants; stable identifiers and deduplication rules.
2. **Select trust model:** whether IdP/MDM posture assertions suffice or dedicated mTLS/device certificates at the gateway are needed; which resources require managed devices.
3. **Design secure enrollment:** verify enrollment rights, time-bound bootstrap, secure key generation, and attestation if supported and reliable.
4. **Separate authentication and authorization:** verify user, verify device, check compliance, then check action/resource/tenant at the backend.
5. **Define freshness and missing-signal handling:** posture TTL, permission caching, compromise events, deny/quarantine or restricted-access rules.
6. **Integrate Joiner–Mover–Leaver:** handovers, owner transfers, profile revocation, handling devices with remaining data, blocking credentials independent of IdP.
7. **Standardize credential operations:** issuance/renewal/rotation/revocation, lost-key handling, expired certificates, and revocation-check failover.
8. **Reconcile and test:** departed accounts, lost devices, revoked certificates, stale posture, wrong tenant, and insufficient permissions must be denied at the right enforcement points.
9. **Protect privacy:** collect only signals needed for governance; isolate corporate data from personal BYOD data per policy.

### Minimum Test Scenario Suite

| Scenario | Expected Outcome |
| --- | --- |
| Valid user, active device + verified credential, valid resource rights | Allowed per action/resource policy. |
| Valid user, unregistered laptop sending a corporate machine's `deviceId` | Do not treat self-declared device ID as proof; deny actions requiring a trusted device. |
| Valid user, revoked device credential | Denied after committed revocation SLA; logged and verified across enforcement points. |
| Device compliant last week, posture past TTL | Require re-evaluation or deny/restrict per policy. |
| Trusted device, user lacks role or accesses cross-tenant resource | Denied at application authorization layer. |
| Departed employee with active independent VPN certificate | Discrepancy detected, certificate/rights revoked, and VPN path reconciled. |
| Shared device with new user after prior shift | Force new user authentication; never reuse previous shift's session or data. |
| BYOD device leaves management | Revoke corporate access and data per capability/policy; protect personal data. |

## 14. Knowledge Check

**Question 1.** An API receives `deviceId=dev-7c13` from a browser and sees the ID exists in MDM. Can the device be considered authenticated?

**Answer:** No. An ID is only for lookup; trustworthy proof is needed showing the client controls a credential bound to the device, along with state and enrollment link checks.

**Question 2.** A user successfully logs into SSO with MFA, but uses a personal phone failing posture checks. Should the application allow downloading restricted data?

**Answer:** It depends on organizational policy; if the operation requires a trusted/compliant device, it must be denied or require switching to a compliant device. User MFA does not replace device trust.

**Question 3.** Is an unexpired machine certificate issued by a trusted CA enough to allow viewing financial reports?

**Answer:** No. Verify the credential, check revocation and registry status, then verify user identity, role, tenant, action, resource, and context.

**Question 4.** Why must VPN certificates and devices still be reviewed after an employee leaves?

**Answer:** Device certificates, VPN sessions, and local rights may exist independently of IdP/SSO; disabling a user does not automatically revoke every access path.

**Question 5.** Can a device marked compliant yesterday remain automatically trusted forever?

**Answer:** No. Posture changes; bounded freshness and re-evaluation mechanisms aligned with resource sensitivity are required.

---

**Key Takeaway:** *Device identity* gives IAM a way to identify and authenticate hardware, but secure access decisions always require **user/workload identity, device credentials, current posture, resource permissions, and context**. Designing the full lifecycle from enrollment to revocation and reconciliation prevents orphaned devices, live leftover credentials, and residual access after Joiner–Mover–Leaver events.
