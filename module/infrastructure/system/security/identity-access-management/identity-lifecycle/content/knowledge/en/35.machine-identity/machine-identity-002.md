# Device Registration in Machine Identity: Registering, Verifying, and Managing Device Identity Lifecycles

## 1. What Is Device Registration?

**Device registration** is the process of onboarding a physical or managed device into **an organization's identification and trust control system**, creating a **device identity record**, and binding it to cryptographic/verification evidence, an owning person or system, lifecycle status, access policies, and governance metadata.

In **Machine Identity**, a device is a technical principal that can be identified independently of the logged-in user: corporate laptops, work-approved phones, servers, IoT devices, kiosks, warehouse scanners, gateways, network appliances, or industrial operational equipment. A device can use **asymmetric keys, certificates, a managed device identity, or platform-issued credentials** to prove it holds a registered identity.

Successful registration **does not by itself prove that the device is secure, policy-compliant, or permitted to access all resources**. Rather, it provides the foundation for downstream decisions: is the device real, does it belong to the right organization, to what extent has it been verified, who is accountable, has it been lost or revoked, and does **RBAC/ABAC/PBAC** policy permit the current action?

For example, a new laptop issued to employee Lan might be associated with:

~~~text
Device ID:          dev-org-a-000482
Device type:        MANAGED_LAPTOP
Organization:       org-a
Custodian:          iam-lan-482
Asset reference:    asset-serial-lookup-482
Trust state:        REGISTERED_VERIFIED
Management state:   ENROLLED
Posture:            COMPLIANT_AT_2026-11-23T09:00+07:00
Key credential:     key-ref-tpm-482
Access scope:       evaluated separately by user, device, resource, policy
~~~

These values are **illustrative data**, not a mandatory schema for an IdP or MDM. A device record can be created before assignment to a user, and the user relationship can change while the **`deviceId` remains stable** under asset management policy.

### Learning Objectives

After this lesson, learners can: distinguish device registration from adjacent operations; design origin verification and key-possession proof flows; link device–asset–owner–user–tenant; manage keys/certificates and posture; incorporate device state into access policies; handle **Joiner–Mover–Leaver (JML)** and lost/revoked devices; and reconcile, audit, and test for residual access paths.

## 2. Why Does Device Registration Belong in the IAM Identity Lifecycle?

IAM models built around **Joiner–Mover–Leaver** usually start with humans, yet modern access decisions often depend on both **user identity** and **device identity**. These two entities follow distinct lifecycles:

| Component | Example | Who Manages It? | Lifecycle Events |
| --- | --- | --- | --- |
| **Person/worker** | Lan | HRIS/sponsor source | Joiner, Mover, Leaver |
| **IAM user identity** | `iam-lan-482` | IAM/IdP | Create, activate, lock, delete per policy |
| **Device identity** | `dev-org-a-000482` | Device registry/IdP/MDM/PKI | Register, verify, manage, suspend, retire |
| **Asset** | Asset laptop `A-482` | IT asset/CMDB | Procure, stock, assign, repair, dispose |
| **Credential** | Device key/certificate `K-482` | TPM/keystore/CA/PKI | Generate, activate, rotate, revoke, expire |
| **Device–user binding** | Lan currently holds laptop `A-482` | IT/MDM/asset assignment | Assign, reassign user, reclaim |
| **Access entitlement** | Permission to view Atlas reports | IAM/IGA/app owner | Grant, review, revoke |

When Lan **Moves** to a new project, the device may stay the same while data permissions must be recalculated per role. When Lan **Leaves**, the laptop must be reclaimed/transferred and user sessions invalidated per policy, yet the device identity does not necessarily need permanent deletion before IT performs **wipe, reset, and re-enrollment** for a new user.

Good design avoids using a single field like **`employeeStatus`** as a proxy for the entire device's state: a device can remain a valid corporate asset after its former user leaves the company.

## 3. Distinguishing Registration, Enrollment, Provisioning, Join, and Authentication

This group of terms is most commonly used interchangeably by mistake.

| Concept | Core Question | Typical Outcome |
| --- | --- | --- |
| **Device discovery/inventory** | Which devices does the organization observe? | An asset record or unverified device entry |
| **Device registration** | Which devices are recognized by the organization, in which scope, and with what evidence? | Device identity record, registration state |
| **MDM/UEM enrollment** | Has the device joined remote configuration and security management? | Management agent/profile, ability to apply policies |
| **Directory join/association** | Has the device been linked to a directory or administrative domain? | Product-specific trust relationship |
| **Credential provisioning** | Which keys/certificates/credentials does the device receive? | Lifecycle-managed and bound device credentials |
| **Device authentication** | Does the connecting party prove possession of a valid credential? | Challenge-response/mTLS result or verifier decision |
| **Device attestation** | Is there evidence of key/hardware/boot state from a trusted source? | Attestation evidence and verification result |
| **Device compliance/posture** | Does the device currently meet the baseline? | `COMPLIANT`, `NONCOMPLIANT`, or `UNKNOWN` at a point in time |
| **Device authorization** | What are this device, user, and context permitted to do? | Permit/Deny at API, VPN, ZTNA, or resource |

A device can be **REGISTERED** yet **not ENROLLED**; enrolled yet **NONCOMPLIANT**; hold a valid certificate while **the user is already a Leaver**; or be properly managed yet **unauthorized to read another tenant's data**.

**Never treat these states as equivalent.** Specific products may combine multiple steps into one workflow, but IAM design must keep the meaning and evidence of each step distinct.

## 4. Device Registration Is Not the OAuth Device Authorization Grant

OAuth 2.0 defines the **Device Authorization Grant** (commonly associated with input-constrained devices like TVs or consoles). It is an **OAuth authorization flow** allowing a client to have the user open a browser on another device, enter a code, and consent—not automatically **registering hardware identity into an organization**.

| Topic | Device Registration in IAM | OAuth 2.0 Device Authorization Grant |
| --- | --- | --- |
| Goal | Manage device identity, ownership, trust, and lifecycle | Obtain authorization/tokens for an OAuth client on an input-constrained device |
| Primary object | Device record/credential/hardware/owner | OAuth client, user authorization, and tokens |
| Evidence | Asset provenance, keys, attestation, MDM/directory binding | User authorization flow and token grant |
| Outcome | `DeviceId`, trust/compliance/lifecycle state | Access token/refresh token depending on grant and policy |
| Automatically proves device is corporate-owned? | No, unless source/authority is verified | **No** |
| Automatically grants business permissions? | **No** | **No**; tokens remain subject to resource authorization |

Similarly, **OAuth Dynamic Client Registration** registers an OAuth client with an authorization server, **not a universal standard for declaring organization-managed hardware**.

In API/record design, name objects clearly—such as **`deviceRegistry.register`**, **`oauthDeviceAuthorization`**, or **`clientRegistration`**—to avoid confusing a `user_code` with a stable device identity.

## 5. Types of Devices Requiring Registration

| Type | Examples | Governance Characteristics |
| --- | --- | --- |
| **Corporate laptop/desktop** | Employee machines, on-call laptops | Asset tracking, MDM/endpoint posture, user binding |
| **Mobile device** | Corporate phones or BYOD | Ownership, work profiles, privacy |
| **Shared/kiosk device** | Warehouse scanners, reception kiosks | Multi-user, user sessions must stay separated |
| **Server/bare metal** | Internal servers | Hardware/host identity, CMDB, PKI, service owner |
| **Virtual machine** | Cloud/private-cloud VMs | Ephemeral lifecycle, cloud instance metadata, workload identity |
| **IoT/OT device** | Sensors, gateways, PLCs | Constrained resources, bootstrap and offline operation, firmware |
| **Network appliance** | Routers, switches, firewalls | Device certificates, management-plane access |
| **Specialized appliance** | Backup vaults, HSM clients, recovery terminals | High sensitivity, custodians, and emergency procedures |

**Not every device has a TPM, MDM agent, or the same attestation method.** Legacy/IoT devices require lower trust tiers and **compensating controls** such as network segmentation, gateway enrollment, short-lived credentials, or traffic monitoring.

A container or function is generally a **workload instance**, not a physical device; it may require a workload identity instead of an asset-oriented device record. Avoid forcing every workload into the "registered laptop" concept.

## 6. Defining Trust Boundaries and Security Objectives

Device registration must answer these questions:

1. **Provenance:** Where did the device come from, and is it on an authorized list?
2. **Uniqueness:** Does it have a stable ID within the right namespace, preventing duplicate records?
3. **Proof of possession:** Does the registrant hold the private key corresponding to the public key?
4. **Hardware/boot assurance:** Is there trustworthy attestation or only an agent's self-report?
5. **Ownership/custody:** Does the organization or user own it; who is currently accountable?
6. **Tenant binding:** Which org/space does the device belong to, and can it transfer tenants?
7. **Credential lifecycle:** How are keys/certificates expired, rotated, revoked, and protected against copying?
8. **Management/posture:** Are management policies and security state sufficiently fresh?
9. **Authorization:** Where is device state evaluated alongside user/resource/action?
10. **Exit control:** On device loss, Leaver, or decommission, can the exact access paths be blocked?

**A `deviceId` merely submitted by a client has zero trust value.** The device record must link to evidence collected by an authoritative verifier/management system, and resulting permissions must be enforced at the backend/PEP.

## 7. Systems Involved in the Registration Flow

| System | Role | Inference to Avoid |
| --- | --- | --- |
| **Asset inventory/CMDB** | Serial, model, owner, asset lifecycle | An asset record does not automatically prove the connecting device is that asset |
| **HRIS/sponsor directory** | Person, contract, department, and effective dates | An ACTIVE human does not prove the device is compliant |
| **IAM/IGA** | Roles/policies, approvals, and entitlement lifecycle | Approved entitlements do not prove the device is enrolled |
| **IdP/device directory** | User/device identity, trust association, login policy | Directory registration does not equal endpoint health |
| **MDM/UEM/EDR** | Enrollment, endpoint inventory, compliance, and posture | An agent reporting compliant still needs freshness and trusted sourcing |
| **PKI/CA/KMS/HSM** | Credentials, certificate issuance, protection, revocation | A valid certificate does not automatically grant access to every API |
| **Attestation verifier** | Verifies TPM/TEE/secure boot evidence when supported | Attestation only holds within the scope of measured claims |
| **PDP/PEP/ZTNA/VPN** | Evaluates and enforces context-aware access | Cached Permit decisions can go stale once a device is revoked |
| **SCIM/target SaaS** | Provisions Users/Groups where supported by apps | Core SCIM is not a standard device registration API |
| **SIEM/audit** | Tracks registration, credentials, posture, access | Successful logs do not prove targets enforced Deny after revocation |

**Attribute-level authority** must be defined upfront: CMDB may decide asset ownership, HRIS employment, MDM enrollment/compliance, CA certificate status, and IAM policy and identity linking.

## 8. Minimal Data Model for Device Identity

A device record should separate **device ID, asset ID, key ID, account, and user assignment**:

| Field | Example | Notes |
| --- | --- | --- |
| **deviceId** | `dev-org-a-000482` | Stable internal ID with tenant namespace |
| **organizationId** | `org-a` | Current governing tenant |
| **deviceClass** | `CORPORATE_LAPTOP` | Classification for policy enforcement |
| **assetRef** | `asset-482` | Asset link; may be absent for BYOD |
| **ownershipType** | `CORPORATE`, `BYOD`, `SHARED` | Privacy and governance policies |
| **custodianIdentityRef** | `iam-lan-482` | Device holder, not necessarily legal owner |
| **serviceOwnerRef** | `platform-team-a` | For servers/IoT/shared devices |
| **registrationState** | `VERIFIED` | Registration verification outcome |
| **managementState** | `ENROLLED` | Management status, independent of trust |
| **postureState** | `COMPLIANT` | Must include `assessedAt` and source |
| **credentialRefs** | `device-cert-482` | Never store private keys |
| **attestationEvidenceRef** | `attestation-924` | Protected evidence with expiration |
| **registeredAt/lastSeenAt** | Offset timestamps | Distinguish history from recent observation |
| **sourceVersion** | `registry-v13` | Prevents stale events from overwriting |
| **retiredAt/revokedAt** | Timestamp or null | Meaningful per event/state |

Attributes such as serial number, MAC address, IMEI, and hostname can change, be spoofed, be missing, or collide. They help with inventory, yet **should never serve alone as cryptographic proof of a specific device**.

## 9. Entity Model: Asset, Device, User, Workload, and Credential

~~~mermaid
flowchart TD
    P["Person / employment relation"] -->|"Time-bound custody/assignment"| D["Device identity: deviceId"]
    A["CMDB asset record"] -->|"Asset association"| D
    O["Organization / tenant"] -->|"Registration authority"| D
    S["Service owner / workload"] -->|"Managed host / machine purpose"| D
    D --> K["Key references / device certificates"]
    D --> M["MDM enrollment & posture evidence"]
    D --> E["Attestation evidence & trust state"]
    P --> U["Human IAM identity / IdP account"]
    U --> Z["Session / OAuth token"]
    K --> G["Device authentication result"]
    E --> R["PDP authorization decision"]
    M --> R
    G --> R
    U --> R
    R --> X["PEP / API / VPN / ZTNA"]
~~~

The **user–device** relationship is **time-bound**: the same device can be handed over, reissued, or shared. One user can also have multiple devices. On a kiosk device, one `deviceId` persists, yet every login session must bind a **distinct `userIdentityId`** rather than attributing all activity to `"kiosk-user"` and losing the real actor.

**Credentials also have their own lifecycle**: one device may hold multiple certificates concurrently during rotation; revoking a key does not mean liquidating the asset; and a user becoming a Leaver does not mean every device they ever used must have its record deleted.

## 10. Choosing Clear Trust States and Lifecycle States

Status layers can be separated as follows:

| Layer | Example Values | Meaning |
| --- | --- | --- |
| **Registration** | `DISCOVERED`, `PENDING_PROOF`, `VERIFIED`, `REJECTED` | Has the device identity been verified? |
| **Management** | `NOT_ENROLLED`, `ENROLLED`, `UNMANAGED`, `LOST` | Is the device under management? |
| **Posture** | `COMPLIANT`, `NONCOMPLIANT`, `UNKNOWN`, `STALE` | Compliance level at evaluation time |
| **Credential** | `ACTIVE`, `EXPIRING`, `REVOKED`, `EXPIRED` | Is the key/certificate still accepted by verifiers? |
| **Lifecycle** | `IN_STOCK`, `ASSIGNED`, `REPAIR`, `SUSPENDED`, `RETIRED` | Asset/device business lifecycle state |
| **Access** | `ALLOW`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE` | Contextual request decision |

Avoid collapsing everything into a permanent **`trusted=true`** flag. **A device `VERIFIED` a year ago** could now be lost, rooted/jailbroken, or reassigned; **a `COMPLIANT` status from an hour ago** may not be fresh enough for a highly sensitive API.

When posture data is missing, record **`UNKNOWN/STALE`**; never default to `COMPLIANT`. For high-risk resources, policy can **Deny or require re-verification**. For restricted registration/recovery functions, a separately approved **remediation-only access** flow may be permitted.

## 11. End-to-End Device Registration Flow

~~~mermaid
flowchart TD
    A["Asset recorded / Subject requests registration"] --> B["Check source authority, tenant, owner"]
    B --> C{"Eligible to start?"}
    C -->|"No"| X["Reject / review identity & asset"]
    C -->|"Yes"| D["Initialize registration challenge and policy"]
    D --> E["Generate or select protected key pair"]
    E --> F["Proof of possession + attestation if required"]
    F --> G{"Verifier validates evidence?"}
    G -->|"No/UNKNOWN"| Y["PENDING_PROOF / restrict access"]
    G -->|"Yes"| H["Bind deviceId, keyRef, tenant, owner"]
    H --> I["Issue credential/CA per appropriate profile"]
    I --> J["MDM/UEM enrollment & posture (if required by policy)"]
    J --> K["Check trust, expiry, duplicates, risk"]
    K --> L{"Activation criteria met?"}
    L -->|"No"| Y
    L -->|"Yes"| M["Mark REGISTERED_VERIFIED / publish lifecycle event"]
    M --> N["PDP/PEP evaluates device + user + resource"]
    N --> O["Audit, readback, periodic reconciliation"]
~~~

This is a **reference workflow**, not a single mandatory sequence across all products. Some platforms perform **MDM enrollment first and then issue device identity**, others **register with the IdP first and then enroll**, and IoT devices may bootstrap via **factory credentials**. Design so that all paths pass through trust checks and produce evidence.

## 12. Bootstrap Phase: Whom to Trust Before a Device Identity Exists?

The root problem of registration is **chicken-and-egg**: without an organizational identity yet, how does a device prove it belongs to the organization?

Bootstrap choices depend on the platform:

| Initial Trust Source | Example | What Must Be Checked |
| --- | --- | --- |
| **Procurement/asset record** | Purchased via authorized channel, serial in CMDB | Record untampered, binds to the genuine device |
| **Factory-provisioned identity** | Manufacturer key/certificate | Chain of trust, manufacturer/serial binding, revocation |
| **One-time enrollment token** | Single-use code from IT | Expiry, audience, asset/user binding, anti-replay |
| **Out-of-band verification** | IT physically verifies the device | Verifier, evidence, scope, and logs |
| **MDM automated enrollment** | Profile pushed by a platform with independent trust | Asset eligible to enroll, preventing rogue devices |
| **Hardware attestation** | TPM/TEE proves key/hardware state | Nonce, signature, trust anchor, claims, and freshness |
| **Cloud instance identity** | Cloud-provided instance metadata/attestation | Issuer, account/project, instance lifecycle, and workload owner |

Never treat a **serial number or MAC address** as a strong credential; they are easily observed or spoofed. When using one-time tokens, store **used state** and bind strictly to tenant and role so a leaked token cannot mass-enroll unauthorized machines.

Registration **should never require exporting a private key to the server**. The standard secure model generates keys on the device or in protected hardware, transmitting only the public key/CSR along with **proof of private key possession**.

## 13. Proof of Possession (PoP): The Device Proves It Holds the Key

**Proof of Possession** verifies that the registrant can perform cryptographic operations using the **private key corresponding to the presented public key**, rather than copying someone else's public key.

Illustrative flow:

~~~text
1. Registration server -> device:
       nonce = random challenge
       audience = registry.example.invalid
       expiresAt = short-lived instant

2. Device:
       signature = Sign(privateDeviceKey, canonical(nonce + audience + deviceContext))

3. Device -> server:
       publicKeyRef, signature, nonceRef, deviceContext

4. Server:
       verify signature, nonce not reused, audience correct,
       challenge not expired, asset/tenant/policy constraints,
       then bind key reference to device identity
~~~

This is **protocol pseudocode**, not a standard wire protocol; in implementation, prefer vetted protocols/libraries rather than inventing a custom challenge format.

PoP proves **control over the key at check time**; it **does not by itself prove the key resides in a TPM, the OS is clean, or the device is genuine**. If the private key was copied, an attacker can also sign the challenge. Determining key/hardware properties requires appropriate attestation evidence and a verifier.

## 14. TPM, Secure Enclave, Keystore, and Non-Exportable Keys

Device keys can be protected by:

- **Trusted Platform Module (TPM)** on certain computers.
- **Secure Enclave/TEE or hardware-backed keystore** on certain devices.
- **HSM** or dedicated hardware keys on servers/appliances.
- **OS keystore/software keystore** when hardware protection is unavailable.
- **Factory secure element** on suitable IoT devices.

| Protection Property | Benefit | What Must Not Be Inferred |
| --- | --- | --- |
| **Non-exportable private key** | Limits key extraction via standard interfaces | Does not guarantee the machine cannot be hijacked to sign |
| **Hardware-backed key** | Reduces copying risk compared to file-based keys | Does not prove the calling application is trustworthy |
| **Secure boot / measured boot** | Can provide boot-state measurements | Does not capture all runtime vulnerabilities |
| **Device attestation** | Ties trust to hardware/measurement claims | Holds only within the scope of evidence and trust policy |
| **Key rotation** | Reduces long-term reliance on one credential | Does not automatically revoke previously issued sessions |

Not all operating systems or hardware expose the same verifiable claims. **A client claiming `"TPM present"` is insufficient**; the verifier must check signatures, chains/certificates where applicable, nonces, hardware policy, and evidence format.

## 15. Device Attestation: How Far Does Verification Go?

**Attestation** is signed or trust-protected evidence describing **a key, environment, device, or execution state**. For device registration, the goal may be verifying **the registration key was generated/protected in trusted hardware** or measuring boot state.

A verifier must evaluate:

1. **Trust anchor/attestation key:** where does it originate, and is it acceptable?
2. **Nonce/freshness:** prevents replaying stale evidence.
3. **Subject/key binding:** does the evidence bind to the exact key being registered?
4. **Measurement claims:** what do hardware model, OS state, and boot measurements signify?
5. **Policy version:** what assurance level does the organization require per resource?
6. **Revocation/trust list:** has the issuer or device been revoked?
7. **Privacy:** does the evidence expose serials/unique hardware identifiers unnecessarily?
8. **Failure handling:** `UNKNOWN` differs from `FAIL` and differs from `VERIFIED`.

**Attestation does not mean the device is immune to malware, uncompromisable, or that every application on it is trustworthy.** It is one input into trust and posture decisions and must be re-evaluated when context changes.

## 16. Device Certificates and PKI Lifecycle

An architecture may issue an **X.509 certificate** for a device key. The certificate binds a public key to a subject or device identifier under a controlled **certificate profile**.

The lifecycle typically involves:

~~~text
Bootstrap trust -> CSR / PoP -> Approval / enrollment policy
    -> Certificate issuance -> Install/bind key
    -> mTLS/device authentication -> Renewal/rotation
    -> Suspension/revocation/expiry -> Readback and retirement
~~~

Selected protocols/mechanisms:

| Mechanism | Role | Notes |
| --- | --- | --- |
| **EST** | Enrollment over Secure Transport for certificates in suitable infrastructure | Requires bootstrap authentication and CA policy |
| **SCEP** | Certificate issuance protocol in some ecosystems/legacy environments | Must verify implementation profile and security limits |
| **ACME** | Automated certificate management where suitable | Does not turn every ACME flow into device attestation |
| **mTLS** | Mutual TLS verifying accepted client certificates | Device authentication does not determine per-API roles |
| **CRL/OCSP or status service** | Checks revoked certificates per architecture | Caching, downtime, and freshness require explicit policy |

**X.509 does not prescribe a single IAM standard for asset ownership, MDM compliance, or users.** A certificate authenticates a key/subject along a trust chain; authorization must still enforce tenant, resource, and context.

## 17. Designing Certificate Subject, SAN, and Namespace

Identifiers inside a certificate must clarify **issuer, tenant, `deviceRef`, and intended scope**. Never use an ambiguous Common Name/hostname to determine tenant.

Illustrative internal model:

~~~text
Certificate issuer:  Org-A Device CA
Subject/SAN profile: organization-specific device identifier
Device registry ID:  dev-org-a-000482
Credential record:   device-credential-482-v2
Key usage/EKU:       matches approved authentication purpose
NotBefore/NotAfter:  short validity per risk policy
Revocation linkage:  CA and device registry
~~~

An mTLS server should verify **trust chain, validity, intended key usage/EKU where applicable, revocation per policy, and subject → verified `deviceId`/tenant mapping**. Checking only that a certificate was signed by "some internal CA" can cause certificates from another tenant to be mistakenly accepted.

**Hostname, `deviceId`, SAN URI, and thumbprint** each follow specific rules; every mapping must fit the product and certificate profile standards rather than assuming all certificates carry the same fields.

## 18. MDM/UEM Enrollment: Being Enrolled Does Not Mean Compliant

**Mobile Device Management (MDM)** or **Unified Endpoint Management (UEM)** can manage baselines such as:

- Encryption at rest and screen lock.
- OS/security patch level per policy.
- Endpoint protection/EDR state.
- Firewall, boot integrity, or device configuration.
- Work profile/managed applications.
- Compromised/rooted/jailbroken state where platform-supported.
- Device certificates, VPN/ZTNA, Wi-Fi configurations, and remote wipe.

**Enrollment is a management state**, whereas **compliance is a point-in-time evaluation result**. A newly enrolled device that has not yet received all policies may be **`PENDING_COMPLIANCE`** and must not automatically gain sensitive access.

Device policies need **posture `assessedAt`, source/version, freshness thresholds, and error states**. A `COMPLIANT` check from last week may be insufficient for a sensitive production operation today.

## 19. Ownership: Corporate, BYOD, Shared, and Server

Management capabilities and data collection vary by ownership type:

| Ownership | Required Evidence | Special Constraints |
| --- | --- | --- |
| **Corporate-owned** | Asset record, procurement/provisioning, assignment | Asset reclamation, reset/wipe before reissue |
| **BYOD** | Appropriate consent/acceptance, work profile, device assurance | Minimize personal data; cannot control the entire device lifecycle |
| **Shared/kiosk** | Location/team owner, shared device policy | Separate user sessions; device alone does not prove who acted |
| **Server/infra** | Host asset/instance identity, platform owner | Service identity and machine credential lifecycle |
| **IoT/OT** | Manufacturer/plant/asset/firmware identity | Offline operation, firmware lifecycle, network segmentation |

**BYOD registration does not automatically authorize the enterprise to wipe the entire personal device.** You must comply with disclosed policies, valid consent/legal basis, and platform capabilities; during offboarding, prioritize **selective wipe/work profile removal** where appropriate.

A **shared device** may register with a device certificate for the network channel, yet business APIs still need user/operator identification to control sensitive actions.

## 20. Zero Trust and Conditional Access: Device Is a Signal, Not a Free Pass

In a **Zero Trust** model, a registered device enriches access decisions, but it never creates a "trusted network forever."

Example decision:

~~~text
ALLOW READ(report) IF:
    user.identityVerified
    AND user.employmentActiveFor(report.organizationId)
    AND user.hasEntitlement("REPORT_READ", report.projectId)
    AND session.authenticationMeetsRequiredAssurance
    AND device.registrationState == VERIFIED
    AND device.managementState == ENROLLED
    AND device.postureState == COMPLIANT
    AND device.postureAssessedAt is sufficiently fresh
    AND device.notSuspendedOrRevoked
    AND report.organizationId == request.tenantId
    AND noHigherPriorityDeny
~~~

**This is policy pseudocode**, not a mandatory implementation language. Some resources allow limited access from unmanaged devices; others require hardware-backed keys and attestation; thresholds must come from **risk policy**.

**Human MFA does not replace device verification**, and **device mTLS does not replace human authorization**. Knowing a laptop is compliant without knowing who is currently using it must not let an API serve data under the previous assignee's role.

## 21. Layered Device Authentication and Authorization

An access flow may include:

1. **User authentication:** IdP/SSO/OIDC verifies the person and session/MFA.
2. **Device authentication:** verifier validates the device's key/certificate or trust assertion.
3. **Device posture/attestation:** MDM/verifier provides time-bounded status.
4. **Token issuance/conditional access:** policy may constrain tokens or require step-up.
5. **Resource authorization:** API checks user, device, role, tenant, action, and resource.
6. **Continuous/periodic re-evaluation:** handles revocation, session expiry, and stale posture.

Systems may place PEPs at a gateway, reverse proxy, ZTNA, VPN, or individual APIs; **a Permit at the gateway does not prove every object-level action is allowed**. Backends must enforce their own authorization according to business context.

In some systems, tokens can be **sender-constrained** using mTLS or DPoP to limit use of stolen tokens; however, usability and protection depend on the protocol, client, and resource server. **DPoP or mTLS token binding does not automatically replace MDM enrollment or device attestation.**

## 22. SCIM and Device Registration: Limits to Remember

**SCIM 2.0** (System for Cross-domain Identity Management) typically standardizes **User** and **Group** provisioning operations via a Service Provider. It **does not inherently define a standard Device resource** for all MDMs or device directories.

An organization can:

- Use SCIM to provision users/groups into SaaS once users qualify.
- Use native IdP/MDM/device platform APIs to register or disable devices.
- Use IAM/IGA to govern user–device/owner relationships and approvals.
- Use certificate enrollment or cloud provider identity services for device credentials.
- Use PDP/PEP to check device trust and user entitlements per request.

**SCIM `User active=false` does not automatically revoke device certificates, PATs, VPN sessions, or local device identities.** Conversely, removing a device from MDM does not automatically disable all accounts and grants issued to that person.

If a specific product provides extensions supporting device objects, that is a **product-specific contract**; consult that system's schema/mapping rather than assuming all SCIM servers manage the same device lifecycle.

## 23. Joiner: Registering Devices When Employees or Partners Start

For **Joiners**, new hires are often provisioned laptops or mobile devices before or on their start date. Workflows should separate **asset preparation** from **activating data access permissions**.

1. **HRIS/sponsor** confirms person, `employmentRelation`, organization, start date, and manager.
2. **IT/asset registry** records the device, `assetId`, ownership, accountable unit, and handoff plan.
3. **Device registration service** verifies the device per enrollment policy, assigns `deviceId`, and binds keys/credentials.
4. **MDM/UEM** enrolls, applies configurations, and assesses posture; never assume readiness simply because a record exists.
5. **IdP/IAM** links user–device using stable IDs and proper tenant scope.
6. **SSO/MFA** verifies the user on login rather than trusting only a device certificate.
7. **RBAC/ABAC/PBAC** computes access by duty and device state; may block actions before start date.
8. **Readback/positive and negative tests** verify the device accesses permitted resources without exceeding scope.

### Common Joiner Pitfalls

| Symptom | Risk | Check |
| --- | --- | --- |
| Device handed to wrong person | Wrong custody or leftover session data | Asset assignment and first login |
| Machine enrolled but retains former user's account | Data/token exposure | Wipe/reset/re-enroll per policy |
| Person has access before start date | Premature access | `effectiveFrom` and PEP enforcement |
| Device issued certificate without MDM | Unverified posture | Risk-based access conditions |
| Duplicate device record across two tenants | Cross-tenant mix-up | Namespace/correlation/issuer |
| MDM enrollment succeeds without PoP for key | Identity spoofing | Challenge/evidence at verifier |

**Never use a `"device registered"` event to infer the user has been approved for all entitlements.** A Joiner may satisfy the device-readiness gate while business permissions still require separate access requests/approvals.

## 24. Mover: Changing Device Holder, Organization, or Responsibilities

A **Mover** may change projects while keeping a laptop, change departments, change work location, or transfer a device to someone else.

| Scenario | Device Identity | Mandatory Evaluation |
| --- | --- | --- |
| Employee changes project, keeps laptop | Can remain unchanged | User entitlements, ABAC project scope, cached sessions |
| Transfers between two teams in same tenant | Can remain unchanged | Custodian, policy assignment, granting groups |
| Transfers to another tenant | Policy-dependent | Need unregister/re-enroll and rotate device credentials? |
| Hands machine to a new person | May keep `assetId`; may issue new device identity | Reset/wipe, user binding, sessions, local keys |
| Switches to a new laptop | New `deviceId` for the new device | Revoke old credential, controlled data migration |
| Service host changes owner team | Can keep host ID | Update owner, certificate scope, workload entitlements |

**A device certificate bound to tenant `org-a` must not automatically become a credential of `org-b`.** If cross-tenant transfer is allowed, require authority, key/ownership checks, revocation or rotation, and updates to all relevant policies/ACLs.

A user who **Moves off an on-call team** may still possess a compliant laptop yet must not keep emergency access. An authenticated device **does not preserve business permissions whose justification has expired**.

## 25. Leaver: User Leaves While Assets and Keys Still Exist

**Leaver** requires an HRIS- or sponsor-driven termination workflow rather than waiting for periodic reviews. Key actions:

1. Identify **which employment relation ended**, avoiding disabling independent active relations without basis.
2. Revoke or invalidate **user sessions, refresh grants, app tokens, and user entitlements** per policy.
3. Identify all assigned devices and record **reclamation, selective/full wipe, or legal hold inspection** tasks depending on ownership.
4. Remove **user–device custody** links once handoff completes; never record someone else as custodian before verification.
5. **Revoke/rotate device credentials** when risk exists that the former user still controls the device; for reassigned corporate assets, perform reset/re-enrollment per policy.
6. Address **PATs, SSH keys, VPN credentials, local accounts, and service credentials** potentially stored on the device.
7. Prevent **stale Joiner/Mover retries** from re-granting roles, device trust, or sessions to the Leaver.
8. Verify **effective deny** across paths requiring cutoff, logging evidence and any unverified items.

**Disabling a user in the IdP does not necessarily immediately invalidate mTLS certificates on the device or already-issued JWT tokens**, especially if APIs validate certificate chains and expiry offline. Resource servers need appropriate revocation/policy freshness strategies.

An **unrecovered device** after Leaver must be placed in **`LOST/AT_RISK/SUSPENDED`** state per policy, blocking related access paths rather than marking it "returned" simply because an IT ticket closed.

## 26. Lost, Stolen, or Uncontrolled Devices

When a device is **lost/stolen**, response depends on sensitivity and manageability:

~~~mermaid
flowchart TD
    A["Loss report / anomaly / device risk signal"] --> B["Verify deviceId, asset, owner, and credentials"]
    B --> C["Mark SUSPENDED/LOST with event/version"]
    C --> D["Block conditional access, revoke applicable credentials"]
    D --> E["Revoke sessions/grants/tokens per policy"]
    E --> F["MDM remote lock/wipe if authorized and feasible"]
    F --> G["Check local accounts, VPN, APIs, and target sessions"]
    G --> H["Readback + negative tests + record verification scope"]
    H --> I{"Sufficient evidence?"}
    I -->|"Yes"| J["Review incident, owner, handling outcome"]
    I -->|"No"| K["UNVERIFIED / escalation / monitoring"]
    K --> G
~~~

A **`remote wipe requested`** command does not mean the wipe executed: the device may be offline. Record **command accepted, delivered, executed, verified** per product contract. If unverifiable, status remains **`PENDING/UNKNOWN`**.

**Never assume `"certificate revoked"` immediately blocks all sessions/tokens**; evaluate open TLS sessions, self-contained tokens, caches, and services that only validated the certificate chain during an earlier handshake.

## 27. Credential Rotation and Renewal Without Losing Device Identity

To reduce long-lived key risk, organizations require **rotation/renewal** based on age and risk tier.

| Event | Action | Evidence |
| --- | --- | --- |
| Certificate nearing expiry | Reissue per policy, PoP, or appropriate auth | New certificate linked to the right device |
| Old key suspected exposed | Rotate to new key, revoke old key/cert | Endpoints reject old credential |
| MDM re-enroll | Bind new management record to trusted device/asset | No orphaned old mappings left behind |
| Device factory reset | Re-bootstrap and verify before re-granting access | Old credentials invalidated if needed |
| Device transfers tenant | Establish new trust and remove old trust | No longer allowed in old tenant |
| Device decommissioned | Revoke certificates/grants and record retired state | Negative tests/revocation records |

Some systems allow a short **overlap window** to transition from old to new certificates; it must be bounded and never leave two keys accepted indefinitely. Conversely, rotating credentials **should not automatically change `deviceId`** if the same device/asset remains valid and the architecture supports secure correlation.

**Reissuing a certificate based on a compromised old key** can be unsafe. On signs of compromise, require fresh trust bootstrap/attestation and risk-appropriate approval rather than self-renewing with the stolen credential.

## 28. Offline Devices, IoT/OT, and Stale Status Evaluation

IoT/OT devices may lack continuous connectivity, modern agents, or easy rotation. A factory sensor might sync only when a gateway operates.

Options to analyze:

- **Short-lived credentials** where reliable issuance/rotation is possible.
- **Network segmentation** and gateways verifying identity instead of granting broad network access.
- **Limited-scope local policy** for essential tasks while disconnected.
- **Offline revocation strategy** with defined maximum lifetimes, avoiding indefinite acceptance.
- **Heartbeat/`lastSeenAt`** and clear visibility into missing telemetry.
- **Firmware lifecycle** and replacing devices past security support.
- **Service owner** accountability when no direct human user exists.
- **Audit buffering** and log ingestion upon reconnection, with gap detection.

Do not blindly apply a "every device must report posture every 5 minutes" rule to OT systems with distinct operational safety requirements without impact analysis. **Offline does not automatically mean compromised**, yet policies should limit capabilities and scale trust to the lack of fresh data.

## 29. Shared Devices: Separating Device Identity From Human Actor

Consider a warehouse kiosk validly registered with a device certificate, where multiple employees log in to check inventory.

~~~text
Device authentication:
    deviceId = warehouse-kiosk-008
    key/cert = verified

User session A:
    actor = worker-201
    action = READ_INVENTORY

User session B:
    actor = worker-202
    action = ADJUST_INVENTORY

Authorization:
    evaluate actor role + device policy + warehouse scope
~~~

If logs only record **`warehouse-kiosk-008`** without a verified operator identity, the organization cannot attribute who modified data. Require **per-user authentication/sessions** or approved operator identification suited to the working environment.

Shared devices must enforce **logout, stale session cleanup, credential cache clearing, and local file/clipboard isolation** when users switch. A subsequent user must never inherit the previous user's privileges simply because the device remains `COMPLIANT`.

## 30. Detecting Duplicate or Spoofed Device Registrations

Signals:

| Signal | Possible Cause | Investigation Steps |
| --- | --- | --- |
| One serial appears across multiple `deviceId`s | Legitimate re-enroll or spoofed asset metadata | Inspect reset/reissue events and key/attestation |
| One public key bound to two tenants | Mapping bug or unsafe credential sharing | Verify authority, revoke, and isolate trust |
| One `deviceId` in two impossible locations simultaneously | Credential cloning/copying or clock/location error | Authenticate session, geo accuracy, key protection |
| Device attestation nonce replayed | Stale evidence reused | Nonce store, freshness, and signature verification |
| BYOD suddenly changes ownership | Legitimate change or account takeover | Owner/sponsor review, device binding |
| Agent sends `COMPLIANT` without trusted source | Posture spoofing | Verifier/management channel and source signature |
| MDM record active while asset retired | Lifecycle drift | Reconciliation and revocation |

Do not declare **cloning** solely from anomalous IPs/geography: VPNs, proxies, NAT, clock skew, and mobile networks can introduce false signals. Gather evidence across **key proofs, enrollment, tokens, attestation, and target logs**.

**Duplicate handling** must avoid automatically deleting a valid device when mappings are ambiguous. For sensitive privileges, set trust state to **`SUSPENDED_PENDING_REVIEW`** and investigate via an authorized playbook.

## 31. Registration APIs Must Validate Input and Prevent Replay

An internal device registration API might receive:

~~~http
POST /device-registry/v1/registrations HTTP/1.1
Content-Type: application/json
Authorization: Bearer ENROLLMENT_TOKEN_PLACEHOLDER
Idempotency-Key: registration-request-2026-482

{
  "requestedTenant": "org-a",
  "assetRef": "asset-482",
  "publicKeyRef": "key-request-482",
  "challengeRef": "nonce-session-482",
  "proofRef": "signed-proof-482",
  "deviceClass": "CORPORATE_LAPTOP"
}
~~~

This is a **hypothetical API**. It is not a standard SCIM/OAuth/EST schema, and `proofRef` only holds meaning if the server validates trustworthy challenge/PoP. The backend must:

1. Verify the **enrollment token/actor** against issuer, audience, expiry, one-time state, and tenant.
2. Never trust **`requestedTenant`, `assetRef`, `ownerId`, `deviceClass`, or posture** solely from the client.
3. Verify challenge **nonce, signature, expiry, and request binding**, preventing replay.
4. Validate asset/provenance and policies on device count per user/tenant.
5. Distinguish an already-registered device from a duplicate retry, preventing duplicates/squatting.
6. Apply **rate limits, quotas, and anti-enumeration** per risk.
7. Create the device record with **state/version**, never marking `VERIFIED` prematurely without full proof.
8. Issue only certificates/credentials matching **key, purpose, tenant, and lifetime**.
9. Emit events/audits without tokens or private keys.
10. On timeout, **read back** existing records and issued credentials before retrying creation.

**A client-sent idempotency key is not proof of authority.** It only helps prevent duplicate execution of the same intent; the server must still bind the key to the authenticated actor, scope, and verified request data.

## 32. Example JSON of a Device Registration Record

~~~json
{
  "deviceId": "dev-org-a-000482",
  "organizationId": "org-a",
  "deviceClass": "CORPORATE_LAPTOP",
  "ownershipType": "CORPORATE",
  "assetRef": "asset-482",
  "custodianIdentityRef": "iam-lan-482",
  "employmentRelationRef": "emp-org-a-482",
  "registration": {
    "state": "VERIFIED",
    "method": "MANAGED_BOOTSTRAP_WITH_KEY_PROOF",
    "registeredAt": "2026-11-23T09:00:00+07:00",
    "lastVerifiedAt": "2026-11-23T09:03:00+07:00",
    "policyVersion": "device-registration-v8"
  },
  "management": {
    "source": "mdm-primary",
    "state": "ENROLLED",
    "compliance": "COMPLIANT",
    "assessedAt": "2026-11-23T09:05:00+07:00",
    "policyVersion": "endpoint-baseline-v12"
  },
  "deviceCredentialRefs": [
    "device-cert-482-v2"
  ],
  "attestationEvidenceRef": "attestation-482-20261123",
  "lifecycleState": "ASSIGNED",
  "sourceVersion": 17,
  "lastSeenAt": "2026-11-23T09:06:00+07:00",
  "suspendedAt": null,
  "retiredAt": null
}
~~~

This is an **illustrative design record**, not a standard requirement for all MDMs/IdPs. A **`lastSeenAt`** field does not prove overall security health at that moment; an **`attestationEvidenceRef`** field does not alone specify which claims the verifier confirmed.

Asset, device, and employee records may involve personal data; govern **read permissions, retention, and purpose of use**. **Never store private keys, OAuth tokens, passwords, or full HR profiles.**

## 33. Device Registration State Machine

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> PENDING_PROOF: Request and asset/sponsor present
    PENDING_PROOF --> VERIFIED: PoP and trust checks pass
    PENDING_PROOF --> REJECTED: Policy/identity checks fail
    VERIFIED --> ACTIVE: Credential + management/policy met
    VERIFIED --> SUSPENDED: Missing assurance or risk
    ACTIVE --> SUSPENDED: Lost / compromised / posture high risk
    ACTIVE --> REENROLLMENT_REQUIRED: Reset / tenant transfer / key rollover
    REENROLLMENT_REQUIRED --> PENDING_PROOF: New bootstrap
    SUSPENDED --> REENROLLMENT_REQUIRED: Recovery authorized
    SUSPENDED --> REVOKING: Revoke or retire
    ACTIVE --> REVOKING: Lifecycle end
    REVOKING --> REVOKED_UNVERIFIED: Changes dispatched
    REVOKED_UNVERIFIED --> RETIRED: Credentials and access verified
    REVOKED_UNVERIFIED --> BLOCKED: Target unverified
    BLOCKED --> REVOKED_UNVERIFIED: Reconciliation/retry
    REJECTED --> [*]
    RETIRED --> [*]
~~~

This diagram is a **reference state machine**. In practice, keep **registration, management, posture, credential, and lifecycle states independent** as in Section 10. Specifically, transitioning `ACTIVE → SUSPENDED` does not automatically mean the asset is `RETIRED` or that the CA revoked its certificate; required steps must be executed per policy.

A device may **re-enroll after repair**, yet requires a fresh trust process; never let a `RETIRED` record revert to `ACTIVE` simply because a delayed MDM event arrived late.

## 34. Pseudocode: Controlled Device Registration

~~~text
registerDevice(enrollmentRequest, authenticatedRequester, now):
    requireAuthorizedEnrollmentRequester(authenticatedRequester)

    policy = loadCurrentDeviceRegistrationPolicy()
    tenant = resolveTrustedTenant(enrollmentRequest, authenticatedRequester)
    asset = loadAuthoritativeAssetOrSponsorRecord(enrollmentRequest.assetRef)

    if not asset.eligibleFor(tenant, enrollmentRequest.deviceClass):
        return INELIGIBLE_ASSET_OR_TENANT

    if duplicateOrAmbiguousDeviceIdentity(asset, tenant):
        return REVIEW_DUPLICATE_LINK

    challenge = loadOneTimeChallenge(enrollmentRequest.challengeRef)
    if not challenge.validFor(tenant, now):
        return INVALID_OR_EXPIRED_CHALLENGE

    keyProof = verifyProofOfPossession(
        challenge,
        enrollmentRequest.publicKeyMaterial,
        enrollmentRequest.signature
    )
    if not keyProof.valid:
        return PROOF_FAILED

    if policy.requiresAttestation(asset.deviceClass):
        attestation = verifyAttestationWithTrustedRoot(
            enrollmentRequest.attestationEvidence,
            challenge,
            enrollmentRequest.publicKeyMaterial
        )
        if not attestation.meetsPolicy:
            return ATTESTATION_NOT_ACCEPTED

    record = atomicallyCreateVersionedDeviceRecord(
        tenant, asset, keyProof.keyReference, status=VERIFIED
    )
    recordAuditEvent("DEVICE_REGISTERED_VERIFIED", record)
    return PENDING_CREDENTIAL_AND_MANAGEMENT_CHECKS
~~~

The pseudocode **does not grant business permissions**. Consistency handling is required when challenges face concurrent use or when certificate issuance and registry record creation span two independent services. An internal transaction does not guarantee CA and MDM both succeeded; **idempotency and reconciliation** are necessary.

## 35. Pseudocode: Authorization Evaluating Both User and Device

~~~text
authorizeSensitiveRead(session, deviceProof, resource, now):
    user = verifyUserSessionAndAssurance(session)
    device = verifyDeviceCredentialAndRegistryMapping(deviceProof)

    if user.unverified or device.unverified:
        return DENY_OR_INDETERMINATE_PER_POLICY

    employment = authoritativeRelationFor(user, resource.organizationId)
    if not employment.activeAt(now):
        return DENY

    if device.organizationId != resource.organizationId:
        return DENY_CROSS_TENANT

    if device.registrationState != VERIFIED:
        return DENY
    if device.lifecycleState in [LOST, SUSPENDED, RETIRED]:
        return DENY
    if device.credentialState != ACTIVE:
        return DENY

    posture = getTrustedPosture(device.deviceId)
    if posture.unknownOrTooOldFor(resource.classification):
        return DENY_OR_REQUIRE_DEVICE_REMEDIATION

    if not user.hasExpectedEntitlement("REPORT_READ", resource.projectId):
        return DENY

    if not evaluateCurrentResourcePolicy(user, device, resource, now):
        return DENY

    return PERMIT_WITH_AUDIT
~~~

Do not deploy this code as production configuration without policy evaluation. Some resources do not require managed devices, or emergency access may follow a separate controlled procedure. **Unavailable PIP/PDP status does not imply Permit.** Access should be decided at the **backend/resource server**, not merely by hiding frontend buttons.

## 36. Reconciliation: Registry, MDM, IdP, CA, and Resource Server

**Reconciliation** detects when the state decided at an authoritative source diverges from what is actually usable.

| Source State | Target State | Finding |
| --- | --- | --- |
| Device registry `SUSPENDED` | VPN still allows mTLS | Incomplete revocation/policy enforcement |
| MDM `NONCOMPLIANT` | SaaS still allows sensitive export | Conditional access not enforced properly |
| CA cert `REVOKED` | Gateway accepts old certificate | Inspect revocation checking/cache/fail-open |
| User `Leaver` | Local admin/PAT on device still active | Human-side residual privileges |
| Device `RETIRED` | Host's cloud/IAM role still exists | Residual workload/device access |
| Asset handed over to person B | Directory still linked to person A | Wrong custody/identity linking |
| Newly enrolled device | Registry holds two unintended `ACTIVE` key records | Duplicate credential/rotation failure |
| Workload service changes owner | Certificate policy still belongs to old owner | Governance drift |

**A successful update API call does not prove every target applied it.** Read back records from relevant sources and test **effective access** on restricted paths.

Organizations should define risk-based **SLAs/safety thresholds** for propagation and revocation; exact values depend on infrastructure, with no universal number for all devices.

## 37. Event Ordering, Idempotency, and Preventing Stale Trust Re-Grant

In distributed systems, this can occur:

~~~text
09:00  Device ACTIVE per registry version 10
09:01  Device reported LOST -> version 11, revoke requested
09:02  Queue replays MDM enrollment event of version 9
09:03  If handler ignores version, device flips back to ACTIVE
09:04  Old token/device cert may continue accessing resources
~~~

Required controls:

1. Store **`deviceId`, `tenant`, `eventId`, `sourceVersion`, `effectiveAt`, and `lifecycleVersion`**.
2. Never allow an older event to **overwrite** a newer state from an authoritative source.
3. Separate **approved re-enrollment flows** from replayed old enrollment events.
4. Use **idempotency keys** for registration/certificate issuance/revocation and retries.
5. Never issue unlimited additional certificates simply due to connector timeouts.
6. On **lost/compromised/Leaver**, block privilege paths stemming from old sessions/grants per policy.
7. Periodically reconcile **credentials known to the CA** whose owner no longer exists in the registry.

Not all sources share a compatible global version. When combining HRIS, registry, MDM, CA, and SaaS, preserve **per-attribute source authority** and update rules rather than naively picking the record with the newest `updatedAt` everywhere.

## 38. Security and Privacy of Device Registration

Devices can expose sensitive information: serial numbers, locations, network paths, usage history, installed apps, hardware identifiers, or personal data of BYOD owners.

| Risk | Appropriate Control |
| --- | --- |
| **Excessive device tracking** | Purpose-limited collection, transparency, and retention limits |
| **Unique identifier exposure** | Access control for views; do not expose asset/serial mappings publicly |
| **Tokens/credentials logged** | Field allowlists and redaction |
| **Stolen enrollment token** | Short TTL, one-time use, audience/tenant binding |
| **Device spoofing/cloning** | PoP, attestation where needed, rotation/revocation, anomaly detection |
| **API enumeration** | Authorization, rate limiting, avoid leaking arbitrary `deviceId` existence |
| **Cross-tenant data leak** | API-level tenant checks and asset registry authorization |
| **Insider self-registration** | SoD between requester, asset verifier, and privileged approver |
| **Unmanaged/BYOD privacy** | Work profile/managed container, minimal data collection |
| **Stale compliance** | Freshness/SLA and risk-based deny/step-up |

**Device registration can concentrate HR and asset data.** Viewers of a device catalog should not automatically have access to all posture or location telemetry; apply RBAC/ABAC to the registry and logs themselves.

Do not aim to **continuously track the location of every device** without lawful basis, policy, and commensurate security need.

## 39. Auditing: What to Log Across the Device Registration Lifecycle?

Recommended events:

| Event | Data to Retain |
| --- | --- |
| **`DEVICE_REGISTRATION_REQUESTED`** | Requester, device/`assetRef`, tenant, enrollment policy |
| **`DEVICE_PROOF_VERIFIED/FAILED`** | `ChallengeRef`, method, verifier/policy version; never log private keys |
| **`ATTESTATION_EVALUATED`** | Result, `evidenceRef`, permitted claims summary |
| **`DEVICE_REGISTERED`** | `deviceId`, trust state, source/version, timestamp |
| **`DEVICE_CREDENTIAL_ISSUED`** | `credentialRef`, issuer, purpose, validity, subject mapping |
| **`DEVICE_MDM_ENROLLED`** | Management source, enrollment state/time |
| **`DEVICE_POSTURE_CHANGED`** | Before/after, `assessedAt`, policy, and source |
| **`DEVICE_CUSTODY_CHANGED`** | Old/new `custodianRef`, approval, reason |
| **`DEVICE_SUSPENDED/LOST`** | Actor, incident, `effectiveAt`, and immediate restrictions |
| **`DEVICE_CREDENTIAL_REVOKED`** | `credentialRef`, issuer outcome, and propagation |
| **`DEVICE_UNREGISTERED/RETIRED`** | Lifecycle reason, owner, cleanup status |
| **`DEVICE_ACCESS_DENIED/ALLOWED`** | Verified subject/device/resource/action/policy and outcome |
| **`DEVICE_RECONCILIATION_FINDING`** | Expected vs observed state and owner |

Audit example:

~~~json
{
  "eventId": "device-audit-2026-0082",
  "eventType": "DEVICE_SUSPENDED",
  "deviceId": "dev-org-a-000482",
  "tenantId": "org-a",
  "assetRef": "asset-482",
  "actorIdentityRef": "iam-security-21",
  "incidentRef": "INC-2026-102",
  "reasonCode": "REPORTED_LOST",
  "sourceVersion": 18,
  "policyVersion": "device-security-v12",
  "occurredAt": "2026-11-23T10:05:00+07:00",
  "credentialRevocationState": "PENDING",
  "idpSessionRevocationState": "REQUESTED",
  "mdmWipeState": "UNKNOWN_OFFLINE_DEVICE",
  "verifiedTargetDenyAt": null,
  "correlationId": "lost-device-asset-482"
}
~~~

**`PENDING/UNKNOWN`** must retain their true meaning. This record **does not yet prove full revocation**. Link it to remediation and readback; never replace `UNKNOWN` with `SUCCESS` to polish reports.

**Never log secrets, tokens, full PII, or certificate private keys** in audit trails. Logs may need protection against tampering/deletion by device administrators themselves.

## 40. Monitoring, Detection, and KPIs

| Metric/Signal | Usage | Interpretation Warning |
| --- | --- | --- |
| **Registration completion rate** | Registrations backed by valid evidence | Do not count created records alone |
| **Unverified device ratio** | Devices with records lacking PoP/owner | Classify by purpose and risk |
| **Managed device coverage** | Ratio of policy-required devices enrolled in MDM | BYOD/OT follow different policies |
| **Posture freshness** | Age of compliance evaluations | `UNKNOWN` is not `COMPLIANT` |
| **Certificate expiring count** | Forecasts auth failures due to expiry | Alert aligned with actual renewal schedules |
| **Revoked devices still allowed** | Access still usable post-revocation | Inspect at PEP, prioritize by risk |
| **Lost-device response time** | From loss report to verified access cutoff | Not merely when wipe command is sent |
| **Orphaned device identity** | Devices lacking owner or asset/source | Could be legitimate workload/shared devices needing classification |
| **Duplicate device/key anomalies** | Suspicious duplicate credential mappings | Avoid inferring cloning from name/IP alone |
| **Leaver assigned devices** | Assets and credentials still linked to departed users | Distinguish asset recovery from access revocation |
| **Unmanaged sensitive access** | Sensitive APIs accessed from non-compliant devices | Review valid exemptions |
| **Registration/MDM/CA drift** | Sources disagree on trust/lifecycle | Requires reconciliation and owner |

KPI thresholds should reflect **SLAs, device offline behavior, system sensitivity, and observability**. An increase in registered devices does not equate to stronger security if orphaned devices or unrevoked keys also rise.

## 41. Test Cases for Device Registration

| Test | Scenario | Expected Result |
| --- | --- | --- |
| T01 | Valid corporate device, PoP and policy pass | Create `VERIFIED` `deviceId` in right tenant |
| T02 | Only serial known, no proof | Do not mark `VERIFIED` |
| T03 | Challenge nonce reused | Reject replay |
| T04 | Signature mismatches public key | Registration failed |
| T05 | Attestation claim tampered or missing trust anchor | Reject evidence |
| T06 | Attestation valid yet posture fails | Do not grant sensitive access |
| T07 | Registry has record, MDM not yet enrolled | Distinguish `REGISTERED` from `ENROLLED` |
| T08 | Device with `org-a` certificate requests `org-b` | Deny unless cross-tenant trust permitted |
| T09 | Valid user MFA while device revoked | Device gate Denies per policy |
| T10 | Compliant device while user is Leaver | User/resource authorization Denies |
| T11 | Device handed to new person | Reset/rotate/rebind; old sessions unusable |
| T12 | Asset reported `LOST` and offline | Suspend and record wipe `UNKNOWN`; never claim wiped |
| T13 | Certificate revoked, API still accepts via cache | Residual finding, not `VERIFIED_CLOSED` |
| T14 | Periodic certificate renewal | New credential on right `deviceId`, old key handled per policy |
| T15 | Two enroll retries after timeout | Idempotent, no duplicate identity/credential |
| T16 | Older-version MDM event arrives after `LOST` | Does not reactivate device |
| T17 | One kiosk used by multiple people | Audit keeps device and human actors distinct |
| T18 | Workload/server without human custodian | Has service owner and suitable machine policy |
| T19 | IoT offline past freshness threshold | Access restricted/evaluated per policy |
| T20 | SCIM User deactivated while certificate still active | Do not consider deprovisioning complete |
| T21 | Device enrollment token used for wrong audience | Deny |
| T22 | Client self-sends `compliance=true` | Untrusted unless from trusted source |
| T23 | Registration API brute-forced/enumerated | Rate limited, no sensitive mapping leaked |
| T24 | Lost-device recovery lacking fresh proof | Does not become `ACTIVE` |
| T25 | Identical `deviceId` string across orgs | Namespace and tenant validation prevent mixing |
| T26 | Business API checks only group, skipping device policy | Integration test catches bypass |
| T27 | Device-bound token replayed on another device | Rejected where verifier supports binding |
| T28 | Certificate expired while device record `ACTIVE` | AuthN/PEP rejects credential |
| T29 | BYOD offboarding | Selective removal per policy, no blind full wipe |
| T30 | Revocation sent yet target unreadable | Remains `UNVERIFIED` with owner/deadline |

**Unit tests** for rules and state machines must accompany **integration tests** across MDM, IdP, PKI, VPN/ZTNA, and enforcing APIs. When testing device loss, revocation, or wipe, use only **authorized test devices/tenants**; never perform destructive actions on real devices outside procedure.

## 42. Practice Scenario: Joiner, Mover, Device Loss, and Offboarding

**Context:** A company manages reporting data in **`org-a`**. Employee Lan joins the Atlas team and receives a corporate laptop. Lan later transfers to Nova, then loses the laptop while traveling.

### Phase A — Joiner and Registration

IT logs asset **`asset-482`** in the CMDB and assigns it to Lan. Device registration verifies the enrollment token and key proof on the device, binding **`dev-org-a-000482`** to `assetRef`; MDM then enrolls and assesses posture. The IdP authenticates Lan via SSO/MFA, and IAM grants **`Atlas ReportViewer`** per job duties.

Checks to verify:

~~~text
Device registry: dev-org-a-000482 -> VERIFIED
Management: ENROLLED
Posture: COMPLIANT at assessedAt
User relation: Lan ACTIVE in org-a / Atlas
READ Atlas report -> ALLOW
EDIT Atlas report -> DENY
READ Nova report -> DENY
~~~

### Phase B — Mover to Nova

HRIS/project registry confirms Lan moves from Atlas to Nova. The laptop remains in `org-a` and retains the same `deviceId` if no change is needed; IAM removes Atlas permissions and grants approved Nova permissions. Result:

~~~text
Device identity -> remains VERIFIED while trust conditions hold
User READ Atlas -> DENY
User READ Nova -> ALLOW once new entitlements take effect
~~~

**Never delete the device record merely because the user changed projects.** Device identity and job role are separate entities.

### Phase C — Reporting the Laptop Lost

Lan reports `asset-482` missing. Security marks the **device `LOST/SUSPENDED`**, requests revocation of device credentials and related sessions/tokens, and issues a remote wipe command per policy.

| Signal | Result | Interpretation |
| --- | --- | --- |
| Registry state | `SUSPENDED` | No longer considered `ACTIVE` |
| CA revoke | `ACCEPTED` | Must check propagation and cache |
| MDM remote wipe | `PENDING_OFFLINE` | Cannot be declared complete |
| VPN mTLS check with old device credential | `DENY` | Verified at tested VPN path |
| Old SaaS access token at API | `DENY` after appropriate action | Verified at tested endpoint |
| Asset physically recovered | `NO` | Continue tracking asset |

If an app still returns `ALLOW` for a pre-issued self-contained access token, the finding must remain **`REMEDIATION_PENDING`**. Never use `SUSPENDED` in the registry to conclude all live sessions are blocked.

### Phase D — Issuing a Replacement Device

IT issues a new laptop with a **new `deviceId`** and a separate bootstrap/registration process. Never reuse the lost device's certificate or private key to "save time." Lan gets valid Nova access once user/device policies pass.

### Phase E — Leaver

When Lan leaves the company, HRIS triggers Leaver. IAM revokes user entitlements, tokens/sessions, and custody binding on the new laptop; IT reclaims the asset. The device can be reset and assigned to someone else per procedure, yet **Lan's permissions must never resurrect** when the device re-enrolls.

### Practice Questions

**1. Why does holding a device certificate not prove Lan may read every report?**

Because the certificate only authenticates a device/key within a trust domain. The API must still verify **user entitlements, tenant, resource, session, and policy**.

**2. The device record is `VERIFIED`, yet MDM reports `NONCOMPLIANT`; should sensitive production access be `ALLOW`ed?**

Not automatically. The decision must follow policy; for resources requiring compliance, Deny or route to remediation-only flow.

**3. MDM returned wipe `SUCCESS` at the `"command queued"` level; can we conclude data is erased?**

No. You must confirm the device received and executed the command, especially when offline.

**4. After a Mover, must the device change its `deviceId`?**

Not necessarily. `DeviceId` can persist for the same device/tenant; update user entitlements and associations per policy.

**5. The user is a Leaver, and the laptop is reassigned to a new employee; is keeping the old certificate fine?**

Not by default. Perform reset/re-enrollment/credential rotation per policy to eliminate the former user's sessions, keys, and data. `assetId` may remain, but trust/credentials must be re-verified.

## 43. Device Registration Implementation Checklist

| Question | Required Evidence or Control |
| --- | --- |
| Distinguished device registration from MDM enrollment and authentication? | Separate state model, policy, and event contracts |
| Distinguished from OAuth Device Authorization Grant? | Protocols and registration objects explicitly named |
| Verify asset/tenant and source authority? | CMDB, sponsor, registration policy |
| Accurately link person, asset, device, and workload? | Namespaced stable IDs; not just email/serial |
| Trustworthy bootstrapping? | Enrollment token, factory credential, MDM authority, or OOB check |
| Proof of Possession (PoP)? | Nonce, signature, binding, anti-replay |
| Appropriate attestation when required? | Evidence/trust anchor, claims, and freshness |
| Protected private keys? | Hardware-backed keys where supported, non-exportable |
| Certificate/credential lifecycle? | Issuance, expiry, rotation, revocation |
| Trust state independent of posture/compliance? | `VERIFIED` vs `ENROLLED` vs `COMPLIANT` |
| Posture freshness enforced? | `assessedAt`, `sourceVersion`, freshness policy |
| Policies for BYOD/shared/IoT? | Privacy, ownership, user sessions, offline handling |
| Tenant/resource binding? | Reject cross-org roles/devices unless authorized |
| Backend checks both user and device? | RBAC/ABAC/PBAC, IdP/SSO/MFA, PEP/API |
| Anti-replay and duplicate-registration guards? | Challenge state, idempotency, unique device/key mapping |
| Joiner creates device properly and grants roles separately? | Asset handoff, enrollment, entitlement approval |
| Mover retains/rebinds device appropriately? | Custody, role delta, tokens/sessions, and target readback |
| Leaver revokes user and handles asset? | Employment cutoff, revocation, return/wipe/reissue |
| Immediate blocking process for lost devices? | `SUSPEND`, revocation, credential/session review |
| Revocation resists old events re-granting trust? | Source versions, lifecycle state, retry guards |
| Device registry audited? | Registration/credential/owner/posture/lifecycle events |
| Privacy controls in place? | Data minimization, log access, and retention |
| Monitor orphaned devices and state drift? | CMDB vs MDM vs IdP vs CA reconciliation |
| Verify effective access post-revocation? | Target readback and negative authorization tests |
| Explicit `UNKNOWN/UNVERIFIED` states? | Never report complete without evidence |
| Defined KPIs and accountable owners? | Risk-based SLA, detection, response, owner |

## 44. Summary

**Device registration** establishes a **governed device identity** backed by evidence of origin, keys, accountable person/unit, tenant, and lifecycle state. It **differs** from MDM enrollment, directory join, OAuth Device Authorization Grant, user authentication, and resource authorization. A valid device record or certificate **does not by itself prove the device is compliant or the user is authorized to access data**.

Within the **Joiner–Mover–Leaver** identity lifecycle, **HRIS/sponsor sources** provide employment relations; **asset/MDM/device registries** manage assets, enrollment, and posture; **IdP/SSO/MFA** authenticates users; **PKI/TPM/attestation** supports machine identity and key proofs; **SCIM** manages Users/Groups in supporting apps; and **RBAC/ABAC/PBAC and PEPs** decide permissions by user, device, tenant, resource, and time. **Workload/server/IoT identities** require owners and credential lifecycles tailored to their environments.

A secure implementation must **bootstrap trust from proper sources, verify proof-of-possession, govern certificates/credentials, keep posture fresh, protect privacy, handle lost/retired/reissued states, prevent replay and stale events**, and **read back target states to confirm access is blocked**. The result is devices that can be identified and governed across their lifecycle without introducing **excess privileges or residual access** when people, machines, or duties change.
