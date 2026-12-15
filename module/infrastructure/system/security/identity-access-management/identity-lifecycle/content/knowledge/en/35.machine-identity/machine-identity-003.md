# Device Certificate: Device Digital Certificates in Machine Identity Lifecycle Management and IAM

A corporate laptop is granted internal Wi-Fi access via a digital certificate, an industrial gateway uses **mutual TLS (mTLS)** to send data to a platform, and another laptop has been stolen while its certificate remains valid for six more months. On the surface, all three devices present a **device certificate** issued by a trusted PKI. However, the organization must answer different questions: **is this genuinely the registered device, is the private key safe, does the device still belong to the organization, has the certificate been revoked, and which resources is the device allowed to access?**

A **device certificate** is a digital certificate—most commonly in **X.509** format—used to bind a **public key** to a **device identifier** under the policy of a **Certification Authority (CA)**. When the holder of the **private key** executes an appropriate key-possession protocol, the verifier can confirm that the connection uses the key matching the certificate. This verification is trustworthy only if the **certificate chain, CA, intended usage, name/identifier, validity window, revocation status, and policy conditions** are checked accurately.

Within the **Identity Lifecycle** module of **Identity and Access Management (IAM)**, the **Device certificate** lesson sits in the **Machine identity** chapter. It focuses on the **device identity lifecycle**—from registration, attestation, and issuance/rotation through disabling and revocation when a device, workload, or owner changes. It connects **Joiner–Mover–Leaver (JML)**, IdP, SSO, SCIM, RBAC/ABAC, service accounts, PAM, auditing, and reconciliation to reduce **residual access**.

> **Core principle:** A valid certificate only authenticates **the key and identifier attested by the CA within a specific trust scope**; it does not prove the device is healthy, authenticate the human currently operating the device, or grant access to all resources.

## 1. What Is a Device Certificate?

In PKI, a digital certificate contains a **public key**, identifying/usage attributes, and the issuer's digital signature. The CA signs the certificate using its issuing key. Relying parties build and verify a trust chain from the device certificate up to a configured **trust anchor**.

A device digital certificate can serve:

- **TLS client authentication/mTLS:** an app or device proves identity when connecting to an API/broker.
- **Wi-Fi 802.1X with EAP-TLS:** authenticating a device or user/device via certificate per supplicant and RADIUS configuration.
- **VPN certificate authentication:** verifying the client before granting network access.
- **Device management:** identifying the device on an MDM/UEM management channel when supported by the product.
- **IoT/edge onboarding:** authenticating gateways, sensors, or controllers connecting to the cloud.
- **Service-to-service identity:** in some environments, certificates bind to workloads or services running on the device, though these two identity types must be kept distinct.

### 1.1. A Certificate Is Not the Private Key

| Component | Nature | Protection Requirement |
|---|---|---|
| **Private key** | Secret key used to sign/prove key possession. | Strict confidentiality; prefer non-exportable if platform supports. |
| **Public key** | Shareable key allowing others to verify signatures. | Verify binding to certificate and policy. |
| **Device certificate** | CA-signed assertion binding public key to identity/attributes. | Can be shared per protocol; protect integrity and enforce context. |
| **CA certificate** | Certificate of a root or intermediate CA. | Trusted via trust store/policy; do not treat all CAs equally. |
| **Trust anchor** | Key/certificate configured as the root of trust. | Strictly govern trust stores and changes. |
| **Device record** | Device entry in inventory/MDM/CMDB. | Link certificate to authoritative asset/owner/lifecycle. |

Stealing a **public certificate** is insufficient to impersonate a device if the attacker lacks the corresponding private key. Conversely, a copied private key allows multiple endpoints to share the same identity until the key/certificate is invalidated by the system's verification mechanisms.

### 1.2. Why Use Certificates Instead of Shared Passwords?

Each device can hold its own key pair with CA-managed issuance, eliminating the need to share one password/API key across thousands of devices. In mTLS/EAP-TLS, devices **prove possession of the private key** without sending the private key to the server.

However, a certificate **has no built-in anti-cloning mechanism**. Actual security depends on where keys are generated/stored, enrollment controls, attestation, and revocation capability.

### 1.3. Device Certificate vs. User Certificate vs. Server Certificate

- **Device certificate:** binds a public key to an endpoint/device identity under CA policy.
- **User certificate:** binds a public key to a human user identity via a defined process; sometimes used for personal login.
- **Server certificate:** authenticates a server endpoint, typically carrying DNS/IP SANs and EKU appropriate for TLS server authentication.
- **Workload certificate:** binds a key to a workload/service identity, such as a SPIFFE ID, not inherently a physical device identity.
- **CA certificate:** verifies an issuing chain, not a standard endpoint certificate.

The same X.509 format can serve different roles, yet **trust policy, SAN, EKU, private-key custody, and lifecycle** must match each case.

## 2. Important Fields in an X.509 Certificate

A certificate typically includes:

| Field/Extension | Role | Verification Notes |
|---|---|---|
| **Subject** | Subject details per issuer schema. | Never rely solely on Common Name (CN) to identify a target. |
| **Subject Alternative Name (SAN)** | Additional identifiers such as DNS, IP, URI, email, or other types. | Check SAN matches identity type and protocol. |
| **Issuer** | Name of the issuing organization/CA. | Name alone is insufficient; verify signature and trust chain. |
| **Serial Number** | Certificate identifier unique within the issuer's scope. | Use with issuer to identify a certificate instance; do not replace stable device ID. |
| **Not Before / Not After** | Time validity window. | Reliable clock, watch for rollover and time skew. |
| **Subject Public Key Info** | Public key and algorithm. | Validate algorithm/key strength against policy. |
| **Signature Algorithm** | Algorithm used to sign the certificate. | Block weak/disallowed algorithms. |
| **Basic Constraints** | Distinguishes CA vs. end-entity, constrains CA chain. | Devices use end-entity certs; verify chain. |
| **Key Usage (KU)** | Cryptographic purposes permitted for the key. | Must match protocol usage. |
| **Extended Key Usage (EKU)** | Application purposes such as TLS client/server authentication. | Reject certs used contrary to EKU/policy. |
| **Authority/Subject Key Identifier** | Aids locating key/certificate links in the chain. | Does not replace signature and trust-path validation. |
| **AIA/CDP** | Metadata for fetching issuer/status if deployed. | Never assume clients automatically fetch or check revocation. |
| **Certificate Policies** | OIDs describing CA issuance policy. | Meaningful only if relying parties actually inspect/understand them. |

### 2.1. Illustrative Certificate Display

```text
Version:              3
Serial Number:        00A19F42
Issuer:               CN=Corp Device Issuing CA
Subject:              CN=managed-device-1045
Validity:
    Not Before:       2026-12-01T00:00:00Z
    Not After:        2027-03-01T00:00:00Z
Subject Public Key:   P-256 (example)
Basic Constraints:    CA:FALSE
Key Usage:            digitalSignature
Extended Key Usage:   clientAuth
Subject Alt Name:     URI:urn:corp:device:device-1045
```

This is a **textual representation**, not a valid PEM certificate. Organizations must choose algorithms, identifier fields, and certificate profiles per system requirements, standards, and TLS libraries. An example SAN URI **creates no standard meaning** unless verifiers define how to interpret it.

### 2.2. What Are Issuer, Serial, and Fingerprint Used For?

An inventory may store:

- **Issuer + serial:** identifies a specific certificate instance.
- **Fingerprint** (e.g., SHA-256): identifies specific certificate bytes.
- **Public-key identifier:** identifies the key referenced in the record.
- **Stable device ID:** asset management key independent of the current certificate.
- **Enrollment transaction ID:** tracks the issuance process.
- **Owner/workload ID:** links the device to people/teams/resources.

Upon renewal, a certificate changes **serial and fingerprint** while **device identity stays constant**. Never substitute CN or certificate serial number for the device ID.

## 3. Machine Identity, Device Identity, and Asset Identity

### 3.1. Three Related but Distinct Concepts

- **Machine identity:** technical identity for a non-human entity, including devices, services, workloads, robots, or agents.
- **Device identity:** identity of an endpoint/device or managed hardware entity.
- **Asset identity:** asset/CMDB identifier for tracking ownership, location, warranty, or operational lifecycle.

A laptop can have an asset code and stable device ID while holding multiple certificates for **Wi-Fi, VPN, and device management**. Those certificates may come from different CAs and have independent lifecycles.

### 3.2. Why Not Bind a Device Certificate Directly to One Employee?

A laptop can:

1. Be issued to employee A.
2. Be reclaimed when A Moves/Leaves.
3. Be wiped/re-enrolled.
4. Be reissued to employee B.

If a certificate identifies only the **device**, it is not designed to authenticate **user A**. When A leaves the company, the organization may need to revoke/rotate the certificate depending on circumstances and policy, yet **one must not assume** every machine certificate always becomes invalid or should always stay untouched. Evaluate **custody, re-enrollment, private-key integrity, and each target's policy**.

### 3.3. A Device Is Not Always a Workload

One physical server may run 20 services. A host certificate **does not automatically give** those 20 services independent identities; sharing one private key hampers service isolation and traceability.

Designs can separate:

- **Device/host certificate:** proves a managed endpoint.
- **Workload/service certificate:** issued per service/pod/agent.
- **User certificate:** for human users if required by policy.

Link them clearly rather than merging everything under a `machine=true` flag.

## 4. Architecture for Issuing and Using Device Certificates

A typical architecture includes:

- **Device registry / CMDB / MDM-UEM:** manages device ID, owner, status, enrollment, and posture.
- **Registration Authority (RA):** checks enrollment requests/issuance eligibility under the PKI model.
- **Certification Authority (CA):** signs certificates and governs issuer/keys/policies.
- **Hardware security / TPM / Secure Enclave / Secure Element:** can help generate/hold hard-to-export keys.
- **Enrollment protocol/service:** SCEP, EST, ACME, or proprietary mechanism supported by the ecosystem.
- **Certificate inventory:** maps certificate ↔ device ↔ owner ↔ application targets.
- **Relying party / verifier:** RADIUS, VPN gateway, API gateway, TLS server, or service.
- **Revocation/status service:** CRL/OCSP or appropriate status/short-lived certificate mechanism.
- **IAM/IGA/IdP/PKI workflows:** human, device/workload lifecycle states, and authorization policies.
- **Audit/SIEM/reconciliation:** evidence of issuance, usage, rotation, revocation, and effective enforcement.

### 4.1. Responsibility Diagram

```mermaid
flowchart LR
    HR["HRIS / JML"] --> IAM["IAM / IGA"]
    MDM["MDM / Device inventory"] --> ENR["Enrollment / RA"]
    IAM --> ENR
    DEV["Device + protected private key"] --> CSR["CSR / Enrollment"]
    CSR --> ENR
    ENR --> CA["Issuing CA"]
    CA --> CERT["Signed device certificate"]
    CERT --> DEV
    DEV --> RP["mTLS / VPN / Wi-Fi RADIUS"]
    TRUST["Trust store + revocation/status"] --> RP
    MDM --> PDP["Authorization policy / posture"]
    IAM --> PDP
    RP --> PDP
    CA --> AUD["Certificate inventory + audit"]
    MDM --> AUD
    RP --> AUD
    PDP --> AUD
```

This is a **logical** architecture. Platforms may bundle RA/CA/enrollment into one product or push certificates via MDM. What matters is **who checks eligibility, who signs, who trusts, who enforces, and who closes the lifecycle**.

### 4.2. Trust Boundaries

There are at least four boundaries:

1. The device proves possession of the private key.
2. The CA/RA decides which certificates may be issued and which device names are attested.
3. The verifier decides whether to trust the certificate/issuer/identity for this protocol.
4. The authorization engine decides whether the identity/device may access the specific resource.

Steps (1)–(3) must never be assumed to include step (4).

## 5. Enrollment Readiness: Is the Device Truly Eligible for a Certificate?

Before issuing a certificate, verify:

- Does the device have a **stable device ID** registered by a trusted source?
- Is the device corporate, partner, or BYOD?
- Who is the owner, custodian, team, or service sponsor?
- Is the device `REGISTERED`, `ENROLLING`, `MANAGED`, `QUARANTINED`, or `RETIRED`?
- Was enrollment initiated via an authorized method?
- Are eligibility checks such as MDM compliance, boot state, or hardware attestation required?
- Which name/SAN will the CA issue, and how will verifiers interpret it?
- What is the certificate's purpose: Wi-Fi, VPN, mTLS, device management?
- Where is the key generated, and is it protected against export?
- Are **enrollment replay/duplicate identity** guards enforced?
- Are access scopes bounded and revocation/rotation paths defined?

### 5.1. Device Enrollment Differs From User Login

**Enrollment** brings a device under governance, binding it to an identity and issuance policy. A user may need to sign in via IdP/SSO to **initiate** enrollment, but that alone does not prove the device is in a secure state.

For instance, user A signs into SSO from an unmanaged machine and requests a certificate for a corporate device ID. If the RA checks only user login without verifying **device binding**, the system could issue a certificate to the wrong target.

### 5.2. Bootstrap Trust Is a Hard Problem

A device without a certificate yet must prove enrollment eligibility via a bootstrap mechanism, such as:

- Short-lived, scoped enrollment code/secret bound to the device.
- Hardware signals or manufacturing identity trusted and verified by the system.
- Enrollment through an MDM/UEM that has verified the device.
- Factory provisioning with strict key/asset custody procedures.
- Manufacturer/platform-supported hardware attestation.
- Manual approval and physical verification for high-risk devices.

No single bootstrap method fits every system. Crucially, **never allow a device to arbitrarily choose another device's identity/SAN without RA verification**.

## 6. Private Keys: Generation, Storage, and Anti-Copying

### 6.1. Why Protecting the Private Key Is Central

A TLS verifier trusts that the client proved possession of the private key matching the certificate. If that key is copied, an attacker can prove the same key possession on another machine. **An X.509 certificate cannot detect key cloning by itself.**

Protection depends on:

- Where the key is generated.
- Key exportability.
- OS-level access permissions to the key.
- Secure hardware protection.
- Backup/recovery practices.
- Privilege model of processes permitted to invoke the key.
- Monitoring for device changes or anomalous usage.

### 6.2. Software Keys vs. Hardware-Protected Keys

| Storage Option | Characteristics | Limitations |
|---|---|---|
| Software key file | Easy integration across many clients. | Can be copied if file/host permissions are compromised. |
| OS key store | Access controlled by the operating system. | Not inherently non-exportable on all platforms. |
| TPM-backed key | Keys generated and used inside TPM per API/platform. | Requires policy checks and key attestation to prove hardware binding. |
| Secure Element | Hardware protects key operations. | Capabilities, provisioning, and recovery vary by device. |
| HSM-backed key | Dedicated hardware protects keys. | Typically suits servers/gateways/CAs; requires performance and availability design. |

**Hardware-backed ≠ uncompromisable.** Malware with permission to invoke signing operations on the device can abuse the key without exporting it; remote attestation/posture provides complementary controls.

### 6.3. CSR and Proof of Possession

In many workflows, the device:

1. Generates a key pair locally.
2. Creates a **Certificate Signing Request (CSR)** containing the public key and requested attributes.
3. Proves control of the private key per CSR/enrollment mechanics.
4. The RA checks identity, ownership, policy, and registration eligibility.
5. The CA signs the certificate using the validated data.

**A signed CSR proves the request binds to the private key**, yet **does not prove the sender is authorized for that identity/SAN**, that the key is non-exportable, or that the device is compliant. Those require separate verification sources.

### 6.4. Attestation Differs From Certificate Issuance

**Hardware attestation** can supply evidence about a key or device state under a given trust model. It is not identical to an X.509 client certificate and does not automatically grant access permissions.

If policy requires `hardwareBacked=true`, the RA/verifier must inspect evidence issued by a trusted source—**never trust a self-reported flag from the device**.

## 7. Issuance Flow: From Registration to Issued Certificate

### 7.1. Sequential Model

```mermaid
sequenceDiagram
    participant D as Device / Key Store
    participant M as MDM / Device Registry
    participant RA as Enrollment / Registration Authority
    participant CA as Certificate Authority
    participant RP as Target Relying Party
    participant A as Audit / Inventory

    D->>M: Register / enroll device
    M->>M: Verify device ownership and policy
    M-->>D: Enrollment profile / authorization
    D->>D: Generate device private/public key
    D->>RA: Submit CSR + authenticated enrollment request
    RA->>M: Verify stable device ID, state, scope
    M-->>RA: Approved metadata and policy
    RA->>CA: Request issuance with validated identity
    CA-->>RA: Signed end-entity certificate
    RA-->>D: Certificate + required chain
    RA->>A: Record issuer/serial/device mapping
    D->>RP: Client authentication (e.g. mTLS)
    RP->>RP: Validate chain, identity, purpose, status
    RP->>A: Auth event with certificate reference
```

The diagram does not mandate one specific enrollment protocol. Authentication, device validation, and signing steps may vary in order across ecosystems, yet **identity verification must never be skipped before issuing a security-significant SAN**.

### 7.2. SCEP, EST, ACME, and Custom Mechanisms

| Method | Possible Context | Points to Watch |
|---|---|---|
| **SCEP** | Certificate enrollment across many device-management ecosystems. | Must protect bootstrap/challenge and authorization mapping. |
| **EST** | Enrollment over HTTPS with implementation-dependent client auth. | Requires trust bootstrap, authentication, and RA identity checks. |
| **ACME** | Automated issuance/renewal per CA and client support. | Do not assume all ACME CAs issue device-client certificates. |
| **MDM/UEM native flow** | Certificate profile tied to device enrollment/management. | MDM authorization and inventory linkage must be accurate. |
| **Vendor/IoT provisioning** | Factory/field devices with dedicated trust models. | Check manufacturer trust, key ownership, transfer, and revocation. |

Protocol names **do not guarantee** secure issuance. Inspect the specific protocol profile, CA policy, client software, and identity proofing.

### 7.3. Pre-Issuance Checks

An issuance policy might state:

```text
PERMIT issueDeviceCertificate if:
  device.registryState == MANAGED
  AND device.enrollmentAuthorized
  AND deviceId comes from an authoritative registry
  AND requestedIdentity matches approvedDeviceIdentity
  AND CSR proves possession of corresponding private key
  AND keyAlgorithm meets policy
  AND requestedEKU is permitted for certificateProfile
  AND device not RETIRED/QUARANTINED by policy
  AND issuanceCount/duplicate constraints satisfied
```

This is RA pseudocode. Conditions like `device.registryState` and attestation must come from trusted systems; never accept `{"managed":true}` JSON as self-authenticating proof.

## 8. Certificate Identifiers and Inventory Mapping

### 8.1. Identifiers Must Be Stable and Never Arbitrarily Reused

Identification patterns can include:

- SAN URI holding a stable device ID under an internal namespace.
- DNS/IP SAN when appropriate for the protocol.
- OtherName/OID agreed between CA and relying parties.
- Subject fields per enterprise profile.

Avoid indiscriminately using **hostname** or **hardware serial** as a global identity if they can change, collide, be spoofed, or conflict with policy.

Example:

```yaml
deviceRecord:
  deviceId: device-1045
  assetId: asset-laptop-078
  deviceType: CORPORATE_LAPTOP
  lifecycleState: MANAGED
  ownerTeam: endpoint-operations
  assignedHumanId: person-1045
  managementAuthority: uem-prod
certificateIdentity:
  sanType: URI
  sanValue: "urn:corp:device:device-1045"
  intendedUse: tls-client-auth
  profile: wifi-device-v3
```

This is an illustrative schema. When a laptop is reassigned, **`assignedHumanId` can change** while the device ID persists; if wiped/re-enrolled, the profile and certificate can be reissued.

### 8.2. Preventing Overlapping Identity Registrations

The RA must prevent:

- Device A requesting Device B's SAN.
- A bootstrap token being reused outside policy.
- Two unexpectedly active certificates for the same key/device.
- Cloned VMs/IoT images carrying identical private keys.
- A `RETIRED` device re-enrolling via an old challenge.
- Enrollment into the wrong tenant/org.
- A `clientAuth` profile being issued as `serverAuth` contrary to policy.

**Multiple certificates per device ID are not necessarily wrong** during renewal overlap or for distinct purposes. The inventory must record the relationship and justification.

## 9. Device Certificates in TLS and mTLS

### 9.1. TLS Server Authentication and mTLS

In standard TLS, the client verifies the **server certificate** to avoid connecting to an impostor endpoint. In **mTLS**, the server also requests and verifies a **client certificate**. The client device uses its private key to prove key possession during the handshake.

Logical flow:

```text
Device -> Server: TLS connection
Server -> Device: Server certificate / chain
Device: Verify server trust and target name
Server: Request client authentication
Device -> Server: Client certificate / chain
Device: Prove possession of client private key
Server: Validate client chain, purpose, identity, and policy
Server -> Authorization layer: deviceId + context
Authorization layer: Permit or deny specific action/resource
```

Exact message ordering depends on TLS version, library, and handshake mode. **Never skip server verification** merely because the client uses mTLS.

### 9.2. What mTLS Proves

When implemented properly, mTLS proves the peer controls the private key corresponding to a client certificate issued by a trusted CA. It **does not automatically prove**:

- The device is still enterprise-managed.
- The operating system is patched.
- The current operator is employee A.
- The certificate was not copied to another device.
- The API caller is authorized to read tenant B's data.
- The principal is still `ACTIVE` in IAM/MDM.
- The session is not being leveraged by malware on the device.

Device inventory/attestation/posture and authorization remain necessary.

### 9.3. TLS Client Auth Profile

Verifiers must check at minimum:

- PKI signature chain up to an appropriate trust anchor.
- Validity period and time policies.
- EKU/client authentication and KU per TLS stack/policy.
- Basic Constraints and critical extensions.
- Algorithms/signatures/key strength per deployment standards.
- SAN/identity binding against the approved registry.
- Issuer/profile belonging to the CA set designated for this **device identity**.
- Revocation/status per risk policy and protocol capability.
- Target/tenant audience of the certificate if defined by policy.
- Session/cache management aligned with validity/status updates.

Relying on `Subject CN=managed-device` or `issuerName="Corp CA"` without verifying signatures, chain, and identity is insecure.

## 10. Wi-Fi 802.1X/EAP-TLS and VPN

### 10.1. EAP-TLS for Corporate Networks

A typical architecture includes:

- **Supplicant:** user's device.
- **Authenticator:** switch or access point.
- **Authentication server:** RADIUS/AAA, capable of validating EAP-TLS.
- **Certificate PKI:** CA issuing machine/user certificates per profile.
- **Policy/NAC:** determines VLAN, network access, or restriction tier.

```mermaid
flowchart LR
    DEV["Managed device + client cert"] --> AP["Wi-Fi AP / Switch"]
    AP --> AAA["RADIUS / EAP-TLS"]
    AAA --> CA["Trust chain + revocation policy"]
    AAA --> REG["MDM / Device status"]
    AAA --> DEC["Network access decision"]
    DEC --> AP
    AP --> NET["Allowed VLAN / Network access"]
```

Nodes represent responsibilities. In real deployments, whether AAA queries MDM online, status check frequency, and 802.1X modes vary by vendor.

### 10.2. Device Cert vs. User Certificate in EAP-TLS

- **Machine authentication:** proves the device is registered.
- **User authentication:** proves the user per configured mechanism/phase.
- **Combined policy:** may require both device and user, or posture, in NAC/conditional access models.

Having only a machine certificate must not lead to concluding the person at the keyboard is a valid employee or authorized across the entire internal network.

### 10.3. VPN Certificate Authentication

A VPN gateway may require a client certificate. However, issuing a certificate should only open the channel per policy; **access to internal systems** still requires segmentation/ACLs/app authorization. An unexpired certificate on a Leaver's laptop must not enable VPN access once the device is marked retired/lost.

### 10.4. Risk of Misconfigured Trust Checks

A gateway trusting every certificate from a shared CA might inadvertently accept certificates meant for **other purposes** if it skips EKU/profile/identity checks. Separate CA/trust policies by use case or enforce strict constraints rather than treating "signed by an internal CA" as universal access.

## 11. Device Posture, Zero Trust, and Access Control

### 11.1. Certificate Is an Authentication Signal

A device certificate can be a strong **Zero Trust** signal when paired with:

- An active, valid device registry record.
- MDM compliance and endpoint management.
- Security posture/patch state.
- Risk assessment.
- An authenticated user when required by the resource.
- Application RBAC/ABAC.
- Network/context and resource sensitivity.
- Tenant, project, and time-bound policies.

"Possessing a certificate" does not replace "the device is healthy."

### 11.2. Illustrative ABAC Condition

```text
PERMIT api.report.read if:
  tls.clientCertificate verified for intended purpose
  AND certificateDeviceId maps to valid device registry entry
  AND device.lifecycleState == MANAGED
  AND device.complianceState == COMPLIANT per trusted source
  AND device.tenantId == resource.tenantId
  AND principal holds report.read permission on resource
  AND session/risk satisfies policy
```

A gateway may pass the verified device ID to a backend via a **protected trust channel**; the backend must never trust a raw `X-Device-Id` header directly supplied by the client.

### 11.3. Certificate Authentication and Human Authorization

Employee A's laptop holds an organizational certificate. If B uses that laptop, the device identity may still be valid. **User B** must be authenticated separately for resources tied to personal permissions. Never treat the device certificate as sole proof that A is logged in.

### 11.4. Session Caching and Posture Freshness

Posture and revocation can change between handshakes. Relying parties must define:

- Required freshness of MDM status.
- Decision cache lifetimes.
- When re-authentication/session termination is needed.
- How to block lost devices promptly.
- Behavior when posture services are unavailable.

Never infer from a future `NotAfter` date that the risk posture remains acceptable until that date.

## 12. Device Certificates in the Joiner–Mover–Leaver Lifecycle

### 12.1. Joiner — Employee Receives a Corporate Device

A typical workflow:

1. HRIS confirms Joiner, manager, and start date.
2. IAM/IT provisions a laptop with asset/device ID.
3. MDM/UEM enrolls the device and applies baselines.
4. Device generates a private key (preferring hardware protection where supported).
5. RA checks eligibility, SAN binding, and enrollment source.
6. CA issues certificates for the right profiles (Wi-Fi/VPN/mTLS).
7. RADIUS/VPN/API validate the certificate and device state.
8. Once effective date and policies pass, the user receives separate business permissions.
9. Inventory logs device ↔ certificate ↔ assigned owner ↔ targets and review date.

**A Joiner not yet `ACTIVE`** may have a device prepared/enrolled, yet should not gain active resource access before the effective date unless permitted by policy.

### 12.2. Mover — Changing Department, Owner, or Device Purpose

When an employee transfers departments:

- Determine whether the device stays with the same owner or is reassigned.
- Recalculate required network, VPN, app access, and certificate profiles.
- Check whether the old certificate carried overly broad department-based entitlements.
- Remove old roles/groups/ACLs in IdP, NAC, VPN, or targets per policy.
- Reissue certificates if names/profiles/trust requirements change.
- Do not strip device-management certificates solely for a department change if management remains valid under policy.
- Check for residual sessions and entitlements.
- Reconcile certificate inventory with MDM/target state.

### 12.3. Leaver — Employee Departs the Organization

Separate **user permissions** from **device permissions**:

1. HRIS emits an effective-dated Leaver event.
2. IdP/IAM disables personal access, blocks SSO, and revokes app access.
3. Reclaim/recover the device per policy.
4. If lost/unreturned or private key exposure is suspected: revoke certificates and block device identity at relevant PEPs.
5. If reused: wipe/re-enroll and evaluate rekey/reissue before reassignment.
6. Revoke user-bound credentials, VPN sessions, and related tokens.
7. Verify MDM device state, CA status, and VPN/RADIUS/API allow/deny behavior.
8. Record evidence and open findings where unverifiable.

**There is no universal rule that "Leaver always revokes every machine certificate"**: a corporate device may remain owned by the organization and run management services. However, the departed person must retain zero effective access paths via any device or credential they once controlled.

### 12.4. JML Matrix

| Event | Desired Identity/Device State | Verification |
|---|---|---|
| Joiner before start date | Device may be prepared; user rights inactive. | No unauthorized production access. |
| Joiner `ACTIVE` | Managed device and profile-accurate certificates. | Handshake + ABAC user/device policies. |
| Mover | Old permissions removed, new profiles as needed. | Network/VPN/app reconciliation. |
| Leaver returns machine | User permissions removed; device reclaimed/wiped and re-managed. | Token/session and device custody readback. |
| Leaver does not return machine | Device `LOST/RETIRED` per policy, cert/key handled urgently. | NAC/VPN/API deny across checked paths. |
| Device reassigned to new employee | Re-enroll/rekey if required; inherit no permissions from old user. | New assignment + credential inventory. |
| Contractor expires | Sponsor/user permissions end; device ownership determined. | Contract expiry + certificate status/policy. |
| Device decommission | Certificates/keys/trust bindings retired. | Revoke, dispose key, target `DENY`. |

### 12.5. Out-of-Order Events

```text
Version 52: person A ACTIVE, device assigned A
Version 53: person A TERMINATED, device QUARANTINED
Version 54: device wiped + REASSIGNED to person B

If event version 52 arrives late and resets owner to A,
the workflow must not re-open old permissions/certificates for A.
```

Require stable event IDs, versions/`effectiveAt`, separate identity/device states, and idempotency. On device reassignment, a new **enrollment generation** prevents stale events from overwriting the new lifecycle.

## 13. Separate State Machines for Certificates and Devices

### 13.1. Certificate Lifecycle

```text
REQUESTED
  -> VERIFIED_ENROLLMENT
  -> ISSUED
  -> INSTALLED
  -> ACTIVE
  -> RENEWING / REKEYING
  -> SUPERSEDED
  -> EXPIRED

Branches:
  -> REVOKED
  -> FAILED_ISSUANCE
  -> QUARANTINED_BY_POLICY
  -> UNKNOWN_STATUS
```

`SUPERSEDED` can be an **inventory** status (indicating an older certificate was replaced) rather than a standard X.509 state. An old certificate only becomes truly unacceptable if it is **expired, revoked, or blocked by relying-party policy**.

### 13.2. Device Lifecycle

```text
DISCOVERED -> REGISTERED -> ENROLLING -> MANAGED
MANAGED -> NONCOMPLIANT -> QUARANTINED
MANAGED -> LOST / STOLEN
MANAGED -> REASSIGNING -> MANAGED (new enrollment generation)
MANAGED -> RETIRED -> DECOMMISSIONED
```

This is a suggested model. A device may be `MANAGED` while its certificate is `EXPIRED`; or a certificate may be unexpired while the device is `LOST`. **Reconcile both lifecycles rather than collapsing them.**

### 13.3. Invariants

- Never issue a certificate for a device ID lacking trustworthy enrollment authorization.
- A `REVOKED` certificate must not revert to `ACTIVE` due to an old MDM event.
- A `LOST/RETIRED` device must not keep receiving network permissions under policy even if its certificate is unexpired.
- A new key must bind to a new certificate and appropriate enrollment generation.
- Never allow private key export when the profile mandates non-exportability and the platform supports it.
- Never mark an endpoint `PASS` if an expired certificate is still `ALLOW`ed by a verifier contrary to policy.
- Renewing a certificate does not extend user permissions, contracts, or entitlements.
- Revoking a certificate does not imply all prior sessions were terminated.

## 14. Renewal, Rotation, and Rekey

### 14.1. Why Do Certificates Need a Proactive Lifecycle?

If 50,000 machines receive certificates on the same day expiring in 12 months, lack of a renewal scheduler risks widespread access outages. Furthermore, unexpired certificates on lost or compromised machines remain dangerous.

Therefore you need:

- Inventory tracked by `NotAfter`.
- Early alerts suited to device classes, connectivity, and SLAs.
- Automated renewal with clear authorization.
- Rekey/rotation when dictated by key policy, owner changes, risk, or profiles.
- Bounded old/new certificate overlap to avoid downtime.
- Verification that targets accept the new certificate and reject the old after cutoff.
- Handling for offline devices, failed enrollments, and enrollment retries.

### 14.2. Renewal vs. Rekey

- **Renewal:** issuing a new certificate; depending on CA/profile, it may reuse or replace the key.
- **Rekey:** generating a new key pair, issuing a matching certificate, and retiring the old key/certificate per policy.
- **Revocation:** the CA/issuer records that the certificate is no longer trusted via its status service, though verifiers must actively check.
- **Replacement/re-enrollment:** may replace both the device management binding and the key/certificate.

Practical guidance generally favors **fresh keys when aligned with security policy**, especially on suspected key exposure. Never claim every renewal process in every product mandates generating a new key.

### 14.3. Safe Transition Plan

```mermaid
flowchart TD
    A["Certificate nearing expiry"] --> B["Check device state + enrollment authorization"]
    B --> C["Generate / approve new key + CSR"]
    C --> D["Issue new certificate"]
    D --> E["Install + test relying party"]
    E -->|"New cert accepted"| F["Switch preferred identity"]
    E -->|"Error"| G["Repair + retry within policy"]
    F --> H["Revoke/retire old cert if required"]
    H --> I["Verify old credential denied"]
    I --> J["Update inventory/audit"]
```

### 14.4. When Devices Are Offline on Renewal Day

An IoT gateway may lose connectivity for weeks. Determine:

- Could certificate expiry cause the device to **lose connectivity needed to renew**?
- Is there a dedicated recovery/enrollment path independent of expired certificates?
- Are valid clock/trust-bootstrap policies defined for offline restarts?
- Can new certificates be delivered securely over a registered channel?
- Do temporary permissions/exceptions increase risk?
- When the device reconnects, how are MDM/CA state and revoked keys handled?

**Never solve this by disabling certificate validation or accepting all expired certificates indefinitely.** Design specific, bounded recovery paths.

## 15. Revoking Certificates: CRL, OCSP, and Short-Lived Certificates

An unexpired certificate does not mean the CA or enterprise still wants to trust it. When a device is lost, a key leaks, a device leaves inventory, or a certificate is mis-issued, the organization may require **revocation** prior to `NotAfter`.

### 15.1. Certificate Revocation List (CRL)

A **CRL** is a list of certificates revoked by a CA within a publishing cycle, signed and distributed per PKI mechanisms. Relying parties must:

- Retrieve the CRL from a policy-approved source.
- Verify signature/issuer, data validity window, and CRL scope.
- Match certificates by issuer + serial.
- Define behavior if the CRL is unreachable or stale.

**CA adding a certificate to a CRL ≠ every client using the latest CRL.** Caching, offline networks, and client policies introduce lag.

### 15.2. Online Certificate Status Protocol (OCSP)

**OCSP** reports certificate status from a trusted/authorized responder. Relying parties must verify the response, signature/responder authorization, data freshness, and behavior when the responder is unreachable.

A `good` OCSP response **does not prove the endpoint is healthy or the account is permitted to call an API**; it reflects only certificate status within the responder's scope.

### 15.3. Short-Lived Certificates

Short validity windows limit how long a credential remains trusted when reliable online revocation is unavailable everywhere. However:

- Requires automated renewal and accurate clocks.
- Offline devices may lose connectivity when certs expire.
- Short-lived certificates **still have an abuse window before expiry** if a key leaks.
- Requires policy blocking `LOST/RETIRED` devices at PEPs or other channels when fast cutoff is needed.
- Prevent automatic renewal on devices whose management authority was revoked.

### 15.4. Distinguishing Revoke, Expire, and Denylist

| Control | Where Recorded | What to Check |
|---|---|---|
| **CA revocation** | CRL/OCSP or supported issuer status. | Do verifiers actually check and get fresh data? |
| **Expiry** | `NotAfter` in the certificate. | Do verifiers reject after expiry? |
| **Device denylist** | NAC/API/MDM/authorization policy. | Are all relevant paths blocked? |
| **Rekey/rotation** | Device/CA/registry. | Are old certificates/keys still accepted? |
| **Account/entitlement revoke** | IAM/IdP/SaaS/PAM/targets. | Are old sessions/tokens/app roles handled? |
| **Network quarantine** | NAC/VPN/segmentation. | Does the device retain valid management/recovery paths? |

**No single measure replaces all others.** Revoking user access in SSO does not inherently revoke a device certificate; revoking a device certificate does not automatically log a user out of an established SaaS session.

## 16. Offline Revocation Checking and Fail-Open Risks

### 16.1. Relying Party Cannot Reach the Status Service

Suppose an API gateway requires a client certificate. It verifies the chain and sees the cert is unexpired, yet the OCSP responder is unreachable.

Policies can include:

- **Fail-closed:** reject authentication when mandatory status data is missing.
- **Conditional fail-open:** permit specific access types using cached status within approved bounds.
- **Restricted/isolation mode:** permit only low-sensitivity resources or recovery endpoints.
- **Short-lived trust:** rely on short TTLs if designed accordingly.

No single answer fits all environments. For **production admin or sensitive data**, inability to check revocation may require blocking; offline industrial equipment may need specialized policies and tight network controls.

### 16.2. Design Parameters to Specify

| Attribute | Question |
|---|---|
| `statusSource` | CRL, OCSP, denylist, or combination? |
| `statusFreshness` | Maximum acceptable age of status data? |
| `statusCacheTTL` | Can cache be used past update time? |
| `unreachableBehavior` | `DENY`, limited access, or exception? |
| `riskTier` | Which data/roles must never fail-open? |
| `sessionReauth` | When status changes, how are open sessions handled? |
| `recoveryMode` | How do valid devices recover if blocked during an outage? |
| `auditRequirement` | Are reasons for cached status or exceptions logged? |

### 16.3. TLS Session Resumption Risks

Each fresh handshake can verify the certificate per configuration; long-lived connections or session resumption may have **different re-verification semantics** depending on the TLS stack. Relying parties must define:

- Session lifetime.
- Re-authentication mechanisms if supported.
- When policy/revocation is re-evaluated.
- How to terminate connections to blocked devices.
- Maximum deadline for all API paths to deny a `LOST` device.

Never assert "the CRL updated so all active sockets closed automatically." Inspect **data-plane behavior**.

## 17. Responding to Compromise, Lost Devices, and Key Cloning

### 17.1. Scenarios Causing Loss of Trust

- Laptop lost and not yet reclaimed from employee.
- Malware invokes private key on a managed device.
- Software private key copied onto a second machine.
- Factory image bundled with the same key.
- Firmware/device identity spoofed during enrollment.
- Certificate profile issues unauthorized duplicate SANs.
- RA token/challenge leaked.
- CA or intermediate key compromised.
- Relying party uses an overly broad trust store without checking EKU.
- Device sold/disposed while certificates/keys remain unaddressed.

### 17.2. Lost-Device Response Procedure

1. Receive authoritative `LOST/STOLEN` event.
2. Identify stable device ID and all active/renewing certificates tied to the device.
3. Block device identity at relevant PEPs/NAC/VPN per risk policy.
4. Revoke certificates at the appropriate issuer.
5. Revoke associated sessions/tokens/app access rather than only replacing the cert.
6. Cancel or lock renewal authorization so the device cannot re-enroll itself.
7. Reconcile CRL/OCSP caches and target status checks.
8. Preserve evidence and assess data exposure.
9. If recovered, run attestation/re-enrollment/rekey per policy.
10. Do not close the incident before knowing **which scopes are blocked and which are `UNKNOWN`**.

### 17.3. Private Key Exposure Cannot Be Fixed by Changing the Subject

If the same private key is used to issue a new certificate, an attacker holding that private key can still use the new certificate if they obtain it and hold permissions. On suspected key compromise, **perform a true rekey**, revoke the old cert, and cut off all authorizations tied to the exposed credential.

### 17.4. Factory Cloning

A dangerous IoT mistake is flashing **the exact same certificate and private key** onto batches of devices at the factory. If one unit is compromised, every device sharing that identity is impacted, and mTLS cannot tell them apart.

Better practices:

- Generate a unique key per device wherever feasible.
- Bind manufacturer/device attestation per trust model.
- Record key/cert mappings and detect duplicate fingerprints/public keys.
- Avoid long-lived shared factory credentials as operational device identities.
- Audit transitions from manufacturing identity to operational identity.

## 18. CA Trust Lifecycle, Trust-Store Rotation, and Issuer Compromise

### 18.1. CAs Also Have a Lifecycle

Relying parties trust root/intermediate CAs via trust stores. When rotating a CA, you cannot simply issue new device certificates and hope servers automatically trust the new issuer.

Plan for:

1. Preparing the new CA and certificate profiles.
2. Verifying policies, name constraints/path validation, and algorithms.
3. Updating **relying-party trust stores** within controlled scope.
4. Testing that new clients connect using the new chain.
5. Issuing/renewing certificates under the new issuer.
6. Monitoring handshake rates and errors across systems.
7. Removing the old issuer from trust stores once migration completes per policy.
8. Revoking/decommissioning old certificates and keys as required.
9. Recording audit/trust inventory and fallback plans.

### 18.2. Trust Stores Must Not Be Overly Broad

If a production API should only accept tenant A's **Device Issuing CA**, trusting the entire internal root can open the door to certificates meant for other purposes unless issuer constraints and authorization are sufficient.

A policy can check:

- Specific trust anchor.
- Intermediate chain or issuer policy OID.
- EKU/KU and allowed SAN namespace.
- Tenant-scoped registry status.
- Device type/classification.
- Device ID not revoked at the policy layer.

**Trust policy configuration is part of the authorization boundary**, not just installing another CA certificate.

### 18.3. CA Key Compromise

If a CA signing key is compromised, revoking individual device certificates may be insufficient because the attacker can mint rogue certificates under that issuer.

A PKI-level incident response plan is required:

- Isolate the issuer/key and halt issuance.
- Determine the affected CA chain scope.
- Update trust stores, removing trust in the untrusted CA per recovery plan.
- Reissue certificates from a clean CA.
- Verify chain validation across all relying parties.
- Audit certificate issuance logs and exceptions.
- Balance recovery availability against refusing to trust the compromised issuer.

This differs fundamentally from a **single device private key leak** and must be rehearsed separately.

### 18.4. Trust-Store Distribution Is an Operational Challenge

Part of the fleet may run older firmware lacking the new CA. Never disable certificate validation for "temporary compatibility." Instead, create a compatibility/rollout plan, inventory by firmware/OS, run canary tests, and enforce intentional cutover deadlines.

## 19. Device Certificates, IdP/SSO, and User Permission Differences

### 19.1. Device Authentication Is Not SSO User Authentication

**IdP/SSO** primarily verifies user identity via protocols like SAML/OIDC. A device certificate can:

- Authenticate endpoints for network/VPN access.
- Serve as a **signal** to the IdP or Conditional Access per vendor support.
- Authenticate a service/client to an API.
- Support proof-of-possession in specific models.

However, it does not inherently carry user lifecycle status and does not replace human login. A laptop with a valid certificate still must not let an unauthorized user read sensitive reports.

### 19.2. Certificates May Lose Validity Independently of Login

| State | Device Cert | User IdP | Policy-Sound Decision |
|---|---|---|---|
| Managed laptop, user `ACTIVE`. | Valid. | Valid. | May permit access if ABAC/RBAC pass. |
| Lost laptop, user `ACTIVE`. | May still be within validity. | User login still valid. | Device blocked under lost-device policy. |
| Managed shared workstation, user Leaver. | May remain valid for machine management. | User Leaver disabled. | User denied access; machine managed per policy. |
| Personal BYOD unenrolled. | Cert revoked or dropped from policy trust. | User still `ACTIVE`. | Block channels requiring managed devices. |
| Cert expired, user `ACTIVE`. | Invalid. | Valid. | Block channels requiring device certificate. |
| Certificate renewed, user Mover. | Newly valid. | Old role no longer valid. | Do not re-grant old entitlements from certificate. |

### 19.3. Never Embed User Permissions Indefinitely Into SANs

A certificate carrying a device ID SAN must not serve as a permanent "pass" for a department or project if ownership can change. If a profile includes business attributes, clarify:

- Can they go stale upon Mover?
- Are certificates reissued immediately on change?
- Do relying parties check current policies and sources?
- How are sessions created prior to renewal handled?

For frequently changing permission data, **runtime authorization** should rely on current policy sources rather than long-lived static certificate attributes.

## 20. SCIM, Directories, RBAC/ABAC, and Provisioning Boundaries

### 20.1. SCIM Does Not Manage PKI by Itself

**SCIM** primarily synchronizes Users/Groups and attributes per implementation. It is not a standard X.509 issuance/revocation mechanism for device certificates.

A pipeline might consist of:

```text
HRIS Joiner/Mover/Leaver
  -> IAM/IdP account and group lifecycle
  -> MDM/device assignment and policy
  -> RA/CA certificate issuance or revocation
  -> NAC/VPN/mTLS relying parties
  -> Target authorization & reconciliation
```

SCIM can participate in **user/group provisioning**, yet never assume `SCIM DELETE` revokes all device certificates, sessions, or private keys.

### 20.2. RBAC Governs Certificate Administration

An IAM RBAC policy may separate:

- Enrollment operator.
- Device inventory reader.
- RA approver.
- CA certificate issuer.
- Revocation operator.
- Trust-store administrator.
- Audit reviewer.
- Emergency recovery custodian.

One person should not easily be able to **self-approve enrollment, issue arbitrary SANs, add new CA trust, and delete logs** where SoD is required.

### 20.3. ABAC Evaluates Contextual Access

ABAC can inspect:

```text
Subject:
  authenticatedDeviceId
  device.lifecycleState
  device.complianceState
  human.userState (if present)
  service/workload owner

Resource:
  tenantId
  sensitivity
  allowedDeviceTypes
  environment

Environment:
  authTime
  networkZone
  riskScore
  revocationStatusFreshness
```

Never let the caller submit `device.compliant=true` in the request body. The PDP/PIP must pull from MDM or authoritative sources; the PEP must block API/resource access when policy returns `DENY`.

### 20.4. Certificate-Based mTLS Does Not Replace OAuth/OIDC Authorization

An API may require **both an mTLS device identity** and an **OAuth access token** representing the user/workload. In that case:

- mTLS authenticates the endpoint/key.
- The OAuth access token conveys claims/permissions per issuer/audience/scope.
- The resource server verifies exact **token type, issuer, audience, and expiry**.
- Policy binds device, principal, and resource.
- Never substitute an ID Token for an access token.
- Token binding/certificate-bound tokens count only when the protocol, issuer, and resource server **all implement and verify them**.

A valid device certificate **never authorizes skipping token/app role checks**.

## 21. Device Certificates in IoT, Edge, and Service Accounts

### 21.1. Differences in IoT Fleets

Corporate laptops typically have MDM/UEM and human users. An IoT gateway may:

- Be manufactured elsewhere.
- Operate in offline environments.
- Run older firmware with constrained resources.
- Lack direct human login.
- Run continuously while connecting to a broker/cloud.
- Outlive individual certificates.
- Separate manufacturer identity from operational certificates.

PKI must account for **factory provisioning, ownership transfer, secure boot/attestation where available, batch rollouts, system clocks, offline renewal, revocation, and decommissioning**.

### 21.2. Factory Identity vs. Operational Identity

A device may hold:

1. **Manufacturer identity:** proves the device to the organization's onboarding workflow.
2. **Operational identity:** issued by the enterprise CA for mTLS within a specific tenant/project.

Do not use a manufacturer certificate to grant **broad production access** merely because a manufacturer CA is trusted. Enforce enrollment, ownership, and provisioning rules before admitting it to business environments.

### 21.3. Workload Certificates Are Not Necessarily Device Certificates

Service meshes can issue short-lived certificates for workload identities. For instance, a **SPIFFE**-style URI namespace models workload identity in supporting systems and **does not prove a specific physical machine**.

If a device is compromised while service certificates continue reissuing on it, inspect:

- Trust of the workload attestor/agent.
- Node identity and workload identity.
- Secret/key ACLs.
- Service account permissions.
- Short-lived credential rotation.
- Workload decommissioning and owner.

### 21.4. Service Principals and Credential Lifecycles

A service account may use certificates for client authentication or signed assertions depending on the protocol. Inventory:

- Service/workload ID and owner team.
- Certificate/issuer/key reference.
- Permitted client identity/audience.
- API permissions/scopes.
- Issuance/renewal/revocation mechanism.
- Deployment pipeline and secret distribution.
- Rotation strategy and rollback.
- Audit trails linking workload runs/jobs to principals.

Never fabricate an HRIS manager for a workload. An owner's **Leaver** lifecycle may trigger reviewing/rotating credentials that individual administered, yet a valid workload can continue under a new owner.

## 22. Privileged Device Certificates, PAM, and Admin Workstations

### 22.1. Certificates on Privileged Workstations

An organization may require admins to access production only from managed privileged access workstations. The device certificate proves **a registered endpoint**; PAM/IdP can add:

- User identity and MFA/step-up.
- Approval and JIT role activation.
- Device posture.
- Network isolation.
- Session recording/audit.
- Resource scope/TTL.
- SoD and privileged role owner reviews.

**Holding a device certificate does not make a user Global Admin.** Separate device authentication from administrator authorization.

### 22.2. Break-Glass When PKI/IdP Fails

If every rescue account depends on a certificate issued by an offline CA/status service, the system faces a **circular dependency**. Emergency access must incorporate recovery designs that do not become permanent, unmonitored bypasses.

Drills must verify:

- Trust store and issuer failure scenarios.
- Recovery identities that do not solely depend on the failing component.
- Appropriate independent custody/SoD/audits.
- Post-emergency credentials are rotated/resealed per policy.
- Rescue privileges are no longer effective afterward.

## 23. Java: Configuring mTLS With KeyStore and TrustStore

A Java application can use a **KeyStore** for client identity and a **TrustStore** for trusted CA/server certificates. The following example shows only **setting up an `SSLContext`**, not a complete device enrollment or authorization system.

### 23.1. Client-Side `SSLContext` Skeleton

```java
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

public final class DeviceTlsContext {
    private DeviceTlsContext() {}

    public static SSLContext create(
            Path identityStorePath,
            char[] identityPassword,
            Path serverTrustStorePath,
            char[] trustPassword
    ) throws Exception {
        KeyStore identity = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(identityStorePath)) {
            identity.load(in, identityPassword);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm()
        );
        kmf.init(identity, identityPassword);

        KeyStore serverTrust = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(serverTrustStorePath)) {
            serverTrust.load(in, trustPassword);
        }

        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );
        tmf.init(serverTrust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            kmf.getKeyManagers(),
            tmf.getTrustManagers(),
            new SecureRandom()
        );
        return context;
    }
}
```

In real systems:

- Passwords must be provided securely without hardcoding/logging; callers handle lifecycle and zero sensitive arrays when feasible.
- Private keys may reside in hardware providers/keystores rather than PKCS#12 files.
- The trust store must hold **only exact trusted CAs/servers**; never install a trust-all `X509TrustManager`.
- **Hostname verification** must be enabled in the HTTP/TLS client stack; `SSLContext` alone does not configure hostname verification across all APIs.
- Protocol/cipher suite choices and validation policies must follow platform configuration.
- **Revocation checking** must not be assumed enabled simply by using `TrustManagerFactory`; configure and verify separately per JDK and PKIX deployment.
- After handshake, the application/server must still enforce **authorization** by principal/device/resource scope.

### 23.2. An Illustrative HTTP Client

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import javax.net.ssl.SSLContext;

public final class ExampleDeviceRequest {
    public static void callApi(SSLContext tlsContext) throws Exception {
        try (HttpClient client = HttpClient.newBuilder()
                .sslContext(tlsContext)
                .build()) {
            HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://device-api.example.invalid/health"))
                .GET()
                .build();
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString()
            );
            System.out.println("HTTP status: " + response.statusCode());
        }
    }
}
```

**Java compatibility note:** The `HttpClient` API is available in modern JDKs, while `close()` via try-with-resources depends on the JDK version; this illustrates the concept without guaranteeing compilation on every release. Do not send real data to example domains. A 200 API response **does not prove the server demanded a client certificate** unless the server enforces mandatory mTLS.

### 23.3. Server-Side Must Require Client Auth

An illustrative server-side configuration model:

```yaml
tls:
  enabled: true
  requireClientCertificate: true
  trustedDeviceIssuers:
    - corp-device-issuing-ca
  expectedClientEku: clientAuth
  trustedDeviceIdSource: verified-san-uri
  certificateRevocationPolicy: high-risk-strict
authorization:
  deviceStateMustBe: MANAGED
  requireDeviceInventoryBinding: true
  enforceResourceTenant: true
  requireApplicationPrincipalWhenNeeded: true
```

This is **pseudoconfig**, not a specific framework's file. A valid server `SSLContext` without requiring **client authentication** does not enforce mTLS.

## 24. Certificate Inventory and Reconciliation

### 24.1. Inventory Must Connect Certificates to Real Identities

A record may store:

```json
{
  "deviceId": "device-1045",
  "assetId": "asset-laptop-078",
  "deviceState": "MANAGED",
  "assignedHumanId": "person-1045",
  "ownerTeam": "endpoint-operations",
  "certificatePurpose": "VPN_CLIENT_AUTH",
  "certificateIssuerId": "corp-device-issuing-ca-02",
  "serialNumber": "00A19F42",
  "fingerprintSha256": "synthetic-fingerprint-reference",
  "sanDeviceId": "urn:corp:device:device-1045",
  "validFrom": "2026-12-01T00:00:00Z",
  "expiresAt": "2027-03-01T00:00:00Z",
  "certificateInventoryState": "ACTIVE",
  "keyProtection": "TPM_BACKED_IF_VERIFIED",
  "enrollmentGeneration": 5,
  "lastTargetSeenAt": "2026-12-01T09:25:00Z"
}
```

**Synthetic data.** `TPM_BACKED_IF_VERIFIED` emphasizes that key-protection attributes require evidence rather than self-assertion.

### 24.2. Desired, Issued, and Observed

```text
Desired (MDM/IAM):
  which profiles and tenants is the device allowed to use?

Issued (CA):
  which certificates were issued for the device/SAN/key?

Installed (device/MDM):
  which certificates/keys does the device actually hold?

Trusted (relying party):
  which issuers/serials/device identities does the target still accept?

Effective:
  which operations/connections do API/NAC/VPN currently accept?
```

**Managing certificates at the CA differs from enforcing permissions at targets.** If the CA revokes a cert while the VPN gateway uses a stale CRL, desired state has changed yet effective access remains.

### 24.3. Finding Taxonomy

| Finding | Example | Action |
|---|---|---|
| `CERT_EXPIRED_IN_USE` | Gateway still accepts expired certificate due to misconfiguration. | Fix verifier, run negative test, check others. |
| `LOST_DEVICE_CERT_ACTIVE` | Laptop `LOST` yet VPN still returns `ALLOW`. | Handle revocation/denylist/sessions. |
| `DUPLICATE_DEVICE_ID` | Two devices share the same identity. | Investigate cloning/issuer mapping. |
| `DUPLICATE_PRIVATE_KEY` | Fleet shares public key/key material outside policy. | Rekey/reissue and assess compromise. |
| `UNKNOWN_CERT_OWNER` | Cert fails to map to an asset/workload owner. | Assign owner, triage, set remediation deadline. |
| `UNAUTHORIZED_ISSUER` | Target trusts an unapproved CA. | Fix trust store/CA policy. |
| `WRONG_EKU_OR_SCOPE` | `serverAuth` cert used as device client identity. | Check verifier profile and reissue. |
| `REVOCATION_NOT_ENFORCED` | CA revoked, target still permits access. | Inspect CRL/OCSP/cache/revocation policy. |
| `STALE_OWNER_MAPPING` | Laptop reassigned yet cert policy binds old owner. | Re-enroll/adjust grants/reconcile. |
| `RENEWAL_FAILURE` | Device failed to renew cert before expiry. | Remediate per device criticality. |
| `UNKNOWN_TARGET_COVERAGE` | Cannot read state from VPN/IoT gateway. | Record `UNKNOWN`, never report `MATCH`. |

### 24.4. `MATCH`/`MISMATCH`/`UNKNOWN` Conclusions

- **`MATCH`:** within inspected scope, certificate, registry, CA, and relying-party policy align with desired state.
- **`MISMATCH`:** wrong-purpose issuance, `LOST` device retaining access, stale keys/certs, or targets still trusting revoked certificates.
- **`UNKNOWN`:** missing collectors, missing target readback, unknown OCSP/CRL state, or unknown live sessions.

Never fold **`UNKNOWN`** into "healthy." Specifically, never treat an `ACTIVE` inventory certificate record as proof that targets accept the right certificate.

## 25. Auditing and Telemetry for Device Certificates

### 25.1. Events to Collect

- Device registration and proofing/enrollment source.
- CSR submitted, RA authorized/denied, CA issued.
- Certificate serial/issuer/fingerprint, profile, SAN namespace.
- Install success/failure via MDM if supported.
- mTLS/EAP-TLS/VPN authentication outcomes.
- Resource access permitted/denied by device ID.
- Certificate renewal, rekey, overlap cutover.
- Device `LOST/QUARANTINED/RETIRED`.
- Revocation requested/applied, CRL/OCSP publishing status.
- Session/token invalidation and relying-party deny evidence.
- Owner reassignment/Mover/Leaver and credential handoff.
- Trust-store/CA/profile policy changes.
- Emergency access/issuer recovery.
- Findings, exceptions, remediation, and verification.

### 25.2. Illustrative Audit Event

```json
{
  "eventType": "DEVICE_CERTIFICATE_AUTHORIZATION",
  "eventId": "devcert-event-0201",
  "deviceId": "device-1045",
  "certificateRef": {
    "issuerId": "corp-device-issuing-ca-02",
    "serialNumber": "00A19F42"
  },
  "targetSystem": "corp-vpn",
  "action": "vpn.connect",
  "decision": "DENY",
  "reasonCode": "DEVICE_LOST",
  "deviceRegistryVersion": 56,
  "policyId": "vpn-managed-device-v4",
  "observedAt": "2026-12-01T09:30:00Z"
}
```

This is an example event. Never store private keys, raw OAuth tokens, session cookies, enrollment secrets, or user data beyond audit requirements.

### 25.3. Privacy and Correlation

Certificates may carry device identifiers close to users; correlation with HRIS can constitute personal data. Ensure:

- Limits on retention, access, and processing purposes.
- Avoid embedding unnecessary PII into Subject/SAN because certificates appear in networks/logs.
- Use stable opaque IDs instead of emails or person names where appropriate.
- Protect audits against admins capable of deleting their own evidence.
- Include source/timestamp/version to distinguish current enrollments from old ones.
- Retain sufficient detail to investigate cloned certificates or unauthorized mTLS usage.

## 26. Certificate Lifecycle Program KPIs/SLOs

| Metric | What It Measures | Notes |
|---|---|---|
| **Certificate inventory coverage** | Ratio of certificates linked to device/service owners. | Separate unobservable fleets. |
| **Renewal-before-expiry rate** | Ratio renewed/rekeyed on time. | Do not measure request submission alone. |
| **Near-expiry certificates** | Number of certs nearing expiration by risk tier. | Classify offline/critical devices. |
| **Revocation-to-deny latency** | Time from revocation decision to target rejecting connections/actions. | Do not stop at CA status updates. |
| **Hardware-bound key coverage** | Ratio of keys with hardware-protection evidence. | Never trust self-reports. |
| **Duplicate identity/key detections** | Detections of cloning/mis-issuance. | Exclude legitimate renewal overlaps. |
| **Unmanaged certificates accepted** | Certs lacking MDM policy still accepted by targets. | Indicates authorization gaps. |
| **Expired/revoked acceptance failures** | Verifiers still accepting invalid certs. | High priority. |
| **CA trust-store compliance** | Targets matching issuer/trust policy versions. | Avoid trusting all internal CAs. |
| **Unknown revocation coverage** | Where CRL/OCSP/effective access cannot be verified. | Avoid false zero-finding reports. |
| **Device JML drift** | Owner changed yet old certs/grants stay bound to person. | Mover/Leaver handoff risk. |
| **Certificate issuance policy violations** | Mis-issued SANs/profiles/trust. | Measures RA/CA governance. |

A dashboard showing "99% of certificates unexpired" **cannot tell** whether targets block a lost laptop or accept a leaked key.

## 27. Functional, Security, and Lifecycle Testing

### 27.1. Enrollment / Key Tests

| ID | Scenario | Expected |
|---|---|---|
| `DC-01` | Registered/managed device, valid CSR. | Issue only permitted profile/identity. |
| `DC-02` | Unenrolled device sends CSR self-declaring `MANAGED`. | `DENY`. |
| `DC-03` | Device A requests Device B's SAN. | `DENY` identity spoofing. |
| `DC-04` | CSR lacks valid proof-of-possession. | Do not issue. |
| `DC-05` | Requested EKU outside profile. | Reject or normalize strictly per policy; never issue arbitrarily. |
| `DC-06` | Bootstrap token replayed out of semantics. | Prevent unauthorized issuance. |
| `DC-07` | `RETIRED` device attempts automatic renewal. | `DENY`. |
| `DC-08` | Two cloned devices share key outside policy. | Detect/triage, rekey appropriately. |
| `DC-09` | Key policy requires TPM without trusted attestation. | Do not mark compliant; block if mandatory. |
| `DC-10` | Enrollment from wrong tenant. | `DENY`. |

### 27.2. Authentication / Authorization Tests

| ID | Scenario | Expected |
|---|---|---|
| `DC-11` | mTLS client with right cert/key/CA/profile. | TLS auth succeeds per policy. |
| `DC-12` | Self-signed certificate outside trust store. | `DENY`. |
| `DC-13` | Issuer name matches trusted CA yet invalid signature. | `DENY`. |
| `DC-14` | Cert expired or before `NotBefore`. | `DENY` per trusted time. |
| `DC-15` | Cert fails EKU/KU match. | `DENY` for wrong purpose. |
| `DC-16` | SAN/device ID differs from approved registry. | `DENY` or refuse identity mapping. |
| `DC-17` | Valid certificate yet device `LOST`. | Resource/NAC/VPN must `DENY` per policy. |
| `DC-18` | Valid device yet user Leaver. | User denied personal actions. |
| `DC-19` | Cert valid in tenant A, request targets tenant B. | `DENY` cross-tenant. |
| `DC-20` | Gateway trusts client cert without requiring client auth. | Test `FAIL`s mTLS requirement. |
| `DC-21` | Client skips server hostname verification. | Test `FAIL`s server-auth requirement. |
| `DC-22` | Caller injects forged `X-Device-ID` header. | Untrusted header ignored. |
| `DC-23` | User lacks role despite managed laptop. | App authorization returns `DENY`. |
| `DC-24` | OAuth token has wrong audience despite valid mTLS. | API returns `DENY`. |

### 27.3. Revocation / Reliability / JML Tests

| ID | Scenario | Expected |
|---|---|---|
| `DC-25` | CA revokes cert while target caches stale CRL. | Detect revocation latency/misconfiguration. |
| `DC-26` | OCSP unreachable for high-risk resource. | Proper fail-policy behavior, no arbitrary fail-open. |
| `DC-27` | TLS session opened before revocation. | Test session termination/revalidation per SLA. |
| `DC-28` | Renewal succeeds, new cert accepted by target. | `PASS` acceptance. |
| `DC-29` | Old cert remains active past overlap window. | Finding, revoke/deny, and verify. |
| `DC-30` | Device offline past cert expiry. | Recovery path follows policy, not trust-all. |
| `DC-31` | Mover changes owner/department, old ACLs remain. | Detect residual authorization. |
| `DC-32` | Leaver keeps laptop with unexpired cert. | Lost/Leaver controls block VPN/API. |
| `DC-33` | Device returned and reissued to employee B. | Policy-compliant re-enrollment/custody/permissions; inherits nothing from A. |
| `DC-34` | Old assignment event arrives after new enrollment generation. | Does not reassign old identity or permissions. |
| `DC-35` | Service identity owner Leaver while workload remains valid. | Handover + risk-based rotation; no blind deletion. |
| `DC-36` | New CA trust missing on one gateway. | Detect canary failures before fleet-wide rollout. |
| `DC-37` | Root/intermediate CA marked compromised. | Incident recovery path triggered. |
| `DC-38` | CA API reports revoke success, gateway still `ALLOW`s. | Remediation not `VERIFIED`. |
| `DC-39` | Target offline/access state unreadable. | `UNKNOWN`, never report `MATCH`. |
| `DC-40` | Device profile gets client cert yet API grants out-of-scope admin rights. | `FAIL` authorization, do not test TLS alone. |

### 27.4. Evaluating `PASS` Accurately

- **Enrollment `PASS`:** CA issued the right profile to the verified device.
- **Authentication `PASS`:** verifier actually checks chain/identity/purpose and proof-of-possession.
- **Authorization `PASS`:** resource permits only policy-approved actions/tenants.
- **Revocation `PASS`:** certificates/grants no longer allow access within defined scope and deadline.
- **Reconciliation `PASS`:** CA, registry, device, and target states align.
- **`UNKNOWN`:** insufficient sources or actual permissions untestable.

Never declare a system "revoked" merely because the CA database says `status=REVOKED`.

## 28. Case Study: Lost Laptop With an Unexpired VPN Certificate

### 28.1. Context

An enterprise operates:

- HRIS/IGA tracking employees and managers.
- IdP/SSO managing user sessions.
- UEM/MDM managing laptops and device inventory.
- RA/CA issuing VPN/EAP-TLS certificates.
- VPN gateway, RADIUS, and network segmentation.
- SaaS systems with separate application permissions.
- SIEM and reconciliation monitoring target data.

Employee **Minh** is issued laptop `device-1045` carrying a VPN certificate valid for 60 more days. Minh reports the device lost while traveling.

### 28.2. Pre-Incident State

```yaml
deviceId: device-1045
assignedHumanId: person-minh
deviceState: MANAGED
certificate:
  issuer: corp-device-issuing-ca-02
  serial: 00A19F42
  purpose: VPN_CLIENT_AUTH
  status: ACTIVE
  notAfter: "2027-03-01T00:00:00Z"
vpnPolicy:
  requireDeviceManaged: true
  requireUserAuthentication: true
  allowedTenant: tenant-a
```

Synthetic example, not a real gateway config.

### 28.3. Upon Loss Report

1. Security verifies the incident and stable device ID.
2. MDM transitions `deviceState=LOST`.
3. IAM/network policies block the device at VPN/NAC.
4. CA revokes the associated certificate and blocks unauthorized enrollment.
5. VPN handles open sessions per policy.
6. Inspect Minh's account/sessions for signs of compromise.
7. Audit records issuer + serial, device ID, timestamps, and policy version.
8. Relying-party test confirms the device certificate no longer opens VPN.
9. If targets are unreadable, report `UNKNOWN` and continue monitoring/remediation.

### 28.4. Comparing Three States

| Step | CA/MDM | VPN Target | Conclusion |
|---|---|---|---|
| 09:00 | Device `LOST`. | VPN still `ALLOW`s old cert/session. | Residual device access. |
| 09:05 | CA `REVOKED`. | CRL cache unrefreshed; new `ALLOW`s still possible. | Revocation unverified. |
| 09:10 | Policy denylist + fresh CRL applied by gateway. | New handshake returns `DENY`. | New connections blocked. |
| 09:12 | Session termination completed. | Old sessions no longer permit API/network actions. | Check closure within scope. |

Timestamps are illustrative only, not a guarantee that CRL/OCSP syncs in 5 minutes.

### 28.5. If the Machine Is Recovered Two Weeks Later

Do not simply flip CA status from `REVOKED` to `ACTIVE`. With revoked certificates, follow **device inspection, wipe/re-enrollment/rekey/new certificate** procedures per policy. Verify the device is clean of malware and inventory assignment matches before restoring access.

### 28.6. If Minh Leaves Shortly Afterward

User permissions must be blocked via HRIS Leaver independently of the lost machine. Never infer from CA revocation that **all of Minh's SaaS refresh tokens, app roles, or local accounts** were revoked. Both workflows must be tracked and reconciled.

## 29. Case Study: Offline IoT Gateway and Certificate Expiry

### 29.1. Context

A factory operates 5,000 edge gateways sending data over mTLS to a broker. One group sits in an unstable network zone, connecting only every few days.

Illustrative policy:

- Each gateway has its own key/cert.
- Client certificates expire in 90 days.
- Renewal begins 20 days prior to expiry when connected.
- Broker requires valid issuer/profile and device status.
- `RETIRED` devices cannot renew.
- Controlled out-of-band recovery exists for long-offline devices.

### 29.2. Incident

A gateway goes offline for 45 days and returns after its certificate has expired. If the device cannot reach the enrollment API because the API also requires a valid unexpired certificate, self-recovery hits a deadlock.

Design considerations to evaluate:

- Dedicated policy-governed bootstrap/recovery identity.
- Operational runbooks to restore the gateway to a trusted state.
- Accurate device clocks.
- Key handling and re-enrollment authorization.
- Avoid letting all expired certificates connect normally.
- Rate limiting/monitoring when many devices reconnect simultaneously.
- CA/issuer/network availability.

### 29.3. Lesson

**Short lifetimes reduce exposure windows yet increase demands on automation and recovery.** No single certificate validity policy suits every laptop, IoT gateway, and workload. Balance security, offline constraints, continuity, and observability.

## 30. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating an unexpired certificate as a trusted device. | Lost/retired devices keep accessing systems. | Device status + revocation/PEP policy. |
| Binding identity to easily collided CN/hostname. | Impersonation or mis-mapping. | Stable ID + SAN/profile/registry authority. |
| Trusting every cert from an internal root. | Out-of-scope issuers/purposes accepted. | Restrict issuer/EKU/SAN and policy. |
| Skipping TLS server certificate verification. | Client connects to rogue servers. | Chain + hostname verification. |
| Not requiring client certificates on servers. | API operates without real mTLS. | Strict client-auth setting/test. |
| Arbitrarily using user certificates as device identities. | Conflates humans and machines. | Separate identity types. |
| Trusting device self-asserted CSR identities. | Cert issued for another device's name. | RA verification and authorization. |
| Sharing one private key across an entire fleet. | Cloned mTLS credentials. | Unique per-device keys, key protection. |
| Trusting self-reported hardware-bound flags. | Unverified assurance. | Verified attestation if policy requires. |
| Issuing without inventory/revocation. | Departed devices stay trusted. | End-to-end lifecycle. |
| Waiting for expiry on high-risk `LOST` laptops. | Extended abuse window. | Denylist/revocation/session mitigation. |
| CA revokes yet gateway does not check. | Relying party continues permitting access. | CRL/OCSP policy + target tests. |
| Treating OCSP `good` as a healthy device. | Posture/authorizations still wrong. | MDM and ABAC authorization. |
| Auto-failing open when status service is offline. | Revoked certificates remain usable. | Risk-based outage policy. |
| Mass renewals close to expiry. | Fleet outages. | Staggered scheduler and canaries. |
| Renewing with old key after key compromise. | Attacker retains the private key. | Rekey and revoke. |
| Not separating device and human JML. | Deletes valid machine accounts or leaves wrong user rights. | Separate lifecycles and account mapping. |
| Using SCIM disable instead of CA revocation. | Targets still accept certificates. | Separate CA/MDM/NAC workflows. |
| Immediately removing old CA from all trust stores. | Unrenewed devices lose connectivity. | Phased CA rotation. |
| Not separating workload certificates from host certs. | Hard to isolate services/privileges. | Purpose-based identities. |
| Skipping API authorization after mTLS. | Device cert turns into system-wide access. | Per-resource PEP RBAC/ABAC. |
| Reporting only CA issued/revoked counts. | Fails to measure effective access. | Target readback and reconciliation. |
| Logging private keys/tokens in audits. | Credential leakage. | Log references, redaction, ACLs. |
| Declaring clean when targets are unreadable. | Hides residual access. | `UNKNOWN` coverage and follow-up. |

## 31. Scenario Exercises

### Scenario A — Valid Cert, `LOST` Device

A laptop holds a certificate valid for 90 days, yet MDM marked it `LOST`. VPN still permits login via client certificate.

**Question:** Which check is missing?

**Hint:** policy binding to device lifecycle, CA revocation/denylist, and effective access check at VPN; certificate validity does not override lost-device state.

### Scenario B — CSR Requests Another Machine's SAN

Device A generates a new key and submits a CSR with `SAN=urn:corp:device:device-B`. The RA checks only the CSR signature.

**Question:** Can it be issued?

**Hint:** no. CSR proof-of-possession does not prove entitlement to B's device ID; the RA must verify authoritative identity/asset binding.

### Scenario C — SSO Leaver While Device Remains Valid

Employee A leaves, the corporate laptop is reclaimed and transferred to B. The machine certificate is unexpired, and A's SSO account is disabled.

**Question:** Should machine certificates always be revoked immediately when A Leaves?

**Hint:** evaluate custody, security/ownership, and certificate purpose. User A must lose permissions; the machine can remain managed, typically requiring wipe/re-enrollment/rekey per handover policy.

### Scenario D — CA Revokes Yet API Still Permits Actions

The certificate is `REVOKED` at the issuer. The API gateway still accepts it due to a stale CRL or unconfigured revocation check.

**Question:** Can remediation be closed?

**Hint:** no. Must verify gateway/PEP rejection per SLA and handle associated sessions/caches.

### Scenario E — Valid mTLS Yet User Lacks Permission

A corporate device completes mTLS, then sends API `exportPayroll` with a principal lacking the `payroll-exporter` role.

**Question:** How should the API decide?

**Hint:** `DENY` per application authorization; mTLS only authenticates the device/key within scope.

### Scenario F — One Private Key Across Thousands of Sensors

A manufacturer flashes the same private key onto every sensor. One sensor is stolen, and an attacker opens many mTLS connections.

**Question:** Which principle was violated?

**Hint:** no unique per-device identity/key; protect keys, issuance, and build a migration/rotation strategy.

### Scenario G — Device Offline Past Expiry

A legitimate gateway cannot renew because its certificate expired and the enrollment API requires an unexpired cert.

**Question:** What should the design have accounted for?

**Hint:** verified recovery/bootstrap path, key/clock governance, and risk controls; never disable validation permanently.

### Scenario H — New CA Issued Yet Verifier Does Not Trust It

The CA signed new certificates for 10,000 laptops. A VPN gateway had not updated its trust store, causing all clients to fail.

**Question:** What was missing from the migration process?

**Hint:** phased trust-anchor distribution, canaries, compatibility monitoring, and rollout planning before mass issuance.

## 32. Checklist for Implementing Device Certificates in IAM

1. Have **device identity, workload identity, human identity, and asset ID** been separated?
2. Are all certificates inventoried by issuer+serial, fingerprint, profile, SAN, device/owner, and expiry?
3. Does every device have a stable ID from an authoritative registry/MDM?
4. Does enrollment verify owner, tenant, lifecycle, and certificate purpose?
5. Does the RA verify SAN/device ID rather than trusting self-asserted CSRs?
6. Does the CSR carry proper proof-of-possession and pass key policy?
7. Are private keys generated/stored securely, non-exportable when profile requires and platform supports?
8. Are hardware-backed/attestation claims backed by trusted evidence?
9. Are shared private keys across multiple devices avoided outside specialized, risk-reviewed architectures?
10. Are certificate profiles separated for Wi-Fi, VPN, mTLS, and services/workloads?
11. Do verifiers check **chain, trust anchor, KU/EKU, SAN, expiry, algorithms, and critical extensions** properly?
12. Do TLS clients verify server identity/hostname accurately?
13. Do servers actually **require client certificates** when mTLS is intended?
14. Are issuer/trust namespaces constrained by tenant and purpose?
15. Is a valid certificate not equated with a healthy/managed device?
16. Is MDM lifecycle/compliance checked from trusted sources for sensitive permissions?
17. Are human auth/SSO and application authorization independent of device certs?
18. Are clients prevented from spoofing device IDs via HTTP headers?
19. Do ABAC/RBAC/PEPs validate resource/action/tenant and grant state?
20. Are direct grants, OAuth tokens, and sessions handled separately from device certificates?
21. Does Joiner enroll/issue aligned with effective dates and authorization?
22. Does Mover review owners, device profiles, and old entitlements?
23. Does Leaver revoke user access and handle device custody/credentials per policy?
24. Does reassignment perform wipe/re-enroll/rekey when risk or policy requires?
25. Are lost/stolen/retired devices blocked even while certs remain unexpired?
26. Are early renewal/rekey, canary, and staggered scheduling strategies in place?
27. Is there a recovery mechanism for offline IoT devices with expired certificates?
28. Are CRL/OCSP or revocation/status designs suited to relying parties?
29. On status provider outages, do verifiers follow explicit fail policies?
30. Are revocation-to-effective-deny latency and session/caching measured?
31. Post-revocation, is it verified that old credentials are rejected within scope?
32. Are trust-store/CA rollover plans and issuer compromise playbooks ready?
33. Are RA/CA/trust admin/revocation/audit duties separated per SoD?
34. Do service/workload identities have independent owners and lifecycles?
35. Is manufacturer→operational credential transition governed for IoT?
36. Are issuance, renewal, revocation, authentication, owner/MDM changes, and trust updates audited?
37. Are private keys, tokens, enrollment secrets, and excessive sensitive data excluded from logs?
38. Does reconciliation compare **desired, issued, installed, trusted, and effective** states?
39. Are `MATCH`/`MISMATCH`/`UNKNOWN` recorded explicitly for unreadable systems?
40. Does the test matrix cover spoofed enrollment, cloned keys, expired certs, wrong EKU/SAN/tenant, revocation/cache, and user Leaver?
41. Are IdP, PAM, CA, CRL/OCSP, and recovery dependencies tested in emergency designs?
42. When certificates reissue, is reactivation of old user permissions or decommissioned service principals prevented?
43. Are SLAs and owners defined for unauthorized issuance and residual device privileges?
44. Can you prove **valid devices authenticate accurately, lost/unauthorized devices are blocked, and resources enforce separate authorization**?

## Conclusion

**Device certificates** are a cornerstone of **machine identity**, binding a public key to a device identity within a PKI trust system. Their value lies not in "a signed, unexpired certificate," but in **accurate target enrollment, private key protection, chain/SAN/EKU/purpose validation, device status policies, renewal/rekey/revocation mechanisms, and relying-party authorization enforcement**. A certificate can identify an endpoint, yet never fully replaces user identity, workload identity, a secure device, or resource access rights.

In the **Identity Lifecycle**, enterprises must govern **device lifecycles**, **certificate/key lifecycles**, **human user lifecycles**, and **workload/service account lifecycles** in parallel. **Joiner–Mover–Leaver** events alter ownership and entitlements, while **IdP/SSO** authenticates users, **SCIM/connectors** perform supported sync steps, **RBAC/ABAC/PAM** bound permissions, and **CA/MDM/NAC/API** decide whether the device identity remains trusted. Only when **audit/reconciliation and target readback** verify that revocation makes targets reject unauthorized permissions can an organization reduce **residual access** without disrupting legitimate devices and services.
