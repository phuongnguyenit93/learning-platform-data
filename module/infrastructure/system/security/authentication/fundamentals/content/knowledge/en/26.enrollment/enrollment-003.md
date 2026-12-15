# Device enrollment — Registering and establishing trust for devices

> **Chapter:** Enrollment  
> **Topic:** Device enrollment  
> **Scope:** Security Authentication Fundamentals — registering devices with accounts or organizations, establishing device identity via keys/certificates, verifying key possession, assessing management status, and operating the device lifecycle.

## Learning objectives

After this lesson, you can:

1. Distinguish device enrollment, device registration, credential enrollment, and MDM/UEM device management.
2. Design a bootstrap process to bind a device to the right user, account, and organization.
3. Explain the role of device keys, hardware key protection, certificates, and attestation.
4. Build a challenge-response protocol to prove a device holds a registered private key.
5. Evaluate differences between managed devices, BYOD, shared/kiosk devices, and devices without security hardware.
6. Manage pending, active, suspended, lost, and revoked states; handle device replacement, lost devices, offboarding, and recovery.
7. Identify device signals usable in risk policies and their limitations.
8. Test enrollment, binding, attestation, proof of possession, revocation, and tenant isolation.

## 1. What is device enrollment?

**Device enrollment** is the process of bringing a device into the identity and policy scope of an application or organization. During this process, the system determines which account/organization the device belongs to, establishes one or more cryptographic proofs to identify the device, and records its management status and permitted access.

Example: A new employee signs into the company portal on a laptop. After identity verification, the portal instructs the device to generate a key pair. The private key is kept inside the device's secure area; the public key is sent to the server and bound to the employee's account and organization. Thereafter, the device can prove key possession when accessing resources that require an enrolled device.

Enrollment establishes a relationship among entities:

- **User/account:** the authenticated user or internal account;
- **Organization/tenant:** the organization owning the policy and management scope;
- **Device:** the physical device or identified device environment;
- **Device credential:** a public key, certificate, or credential used to prove key possession;
- **Management authority:** MDM/UEM or a device management system if present;
- **Relying service:** the application/API accepting device proof per policy.

**An enrolled device is not inherently secure.** Enrollment only establishes initial identity and status. A device can subsequently be lost, rooted/jailbroken, compromised by malware, unenrolled from management, or fall out of policy compliance.

## 2. Distinguishing enrollment from related concepts

| Concept | What is established? | Example |
| --- | --- | --- |
| **Device enrollment** | Binds a device to an account/organization and policy | Adding an employee's laptop to the permitted devices list |
| **Device registration** | Records a device/credential for recognition or login | Storing a phone's public key for an account |
| **Credential enrollment** | Creates an authentication method | Registering a passkey or security key |
| **MDM/UEM enrollment** | Brings a device under configuration and compliance management | Installing management profiles, enforcing screen lock and disk encryption |
| **Device attestation** | Provides evidence regarding key/platform origin or properties | Verifying a key was generated in TPM/secure hardware per policy |
| **Device authentication** | Proves control over a device's credential | Signing a challenge with a registered private key |
| **Device compliance** | Evaluates whether the device currently satisfies policy | OS still supported, encrypted, and not jailbroken |

Activities may occur within the same experience yet answer different questions. A device may have a registered key without being MDM-managed. Conversely, a laptop may be MDM-managed yet lack a credential to prove its identity to an API.

### Device identity is not user identity

A device key proves control over a credential bound to a device or device environment. It does not on its own prove which employee is sitting at the device. Systems typically need both:

- Proof of user identity;
- Proof that the device holds the key;
- Policy linking the two identities;
- Checks on account, tenant, privileges, and current status.

Do not use a device certificate to completely replace user authentication, unless the system has a dedicated workload/device identity model and clearly defines the represented principal.

## 3. Trust model and security boundaries

An enrollment architecture typically spans these trust domains:

`````````mermaid
flowchart LR
    subgraph USER["User domain"]
        U["User / Account"]
        APP["Enrollment client"]
    end
    subgraph DEVICE["Device domain"]
        KEY["Private key"]
        HW["TPM / Secure Enclave / Keystore"]
        KEY --- HW
    end
    subgraph CONTROL["Control domain"]
        ENROLL["Enrollment service"]
        REG["Device registry"]
        CA["CA / Key service"]
        MDM["MDM / UEM"]
        ENROLL --> REG
        ENROLL --> CA
        MDM --> REG
    end
    subgraph RESOURCE["Resource domain"]
        API["Gateway / Resource API"]
        POLICY["Device + user policy"]
        API --> POLICY
    end
    U --> APP
    APP -->|"Challenge / public key / proof"| ENROLL
    HW -->|"Signature or attestation"| ENROLL
    REG --> POLICY
    CA --> REG
    MDM --> POLICY
`````````

Boundaries to protect:

- **Account binding:** who is authorized to add a device to an account?
- **Tenant binding:** which tenant does the device belong to and can it be used in another tenant?
- **Key custody:** can the private key be exported or copied?
- **Attestation trust:** which manufacturers, platforms, and certificate chains does the system trust?
- **Management trust:** which authoritative source provides MDM/compliance state?
- **Runtime trust:** is stale evidence still trustworthy at the time of the current request?

## 4. Designing bootstrap: verifying the user before device registration

Enrollment is an operation that can expand an attacker's access. If an attacker hijacks a user's session, they can enroll their own device and retain access after the initial session is revoked. Therefore, adding a device must be protected as a security-sensitive operation.

### Pre-enrollment conditions

1. The user is authenticated using a method matching the risk level.
2. For sensitive accounts, require step-up with a passkey/MFA or phishing-resistant method.
3. Determine account and tenant from server-side data; never trust client-submitted user IDs/tenant IDs.
4. Check that the account is still active and the user has permission to enroll devices.
5. Create a dedicated enrollment transaction with a random ID, purpose, expiration, and pending state.
6. Enforce limits on device count, attempt count, and enrollment creation rate.
7. Notify the user or administrator when a new device is added.

### Never use email alone as enrollment proof

An email link may serve as a confirmation step or notification channel, but should not be the sole proof for adding a device with high access privileges. Email can be compromised, forwarded, or reused. For sensitive operations, require re-authentication with a trusted credential or a recovery process with commensurate assurance.

## 5. Establishing cryptographic device identity

A common way to identify a device is generating an asymmetric key pair:

- The device generates a **private key** and retains it in an appropriate secure storage area;
- The server receives the **public key** and stores it alongside the device record;
- When device authentication is needed, the server sends a fresh challenge;
- The device signs the challenge with the private key;
- The server verifies the signature using the stored public key.

The private key never needs to leave the device. This is the foundation for proof of possession (PoP).

### Key storage locations

| Platform/location | Typical properties | Limitations to evaluate |
| --- | --- | --- |
| **TPM** | Hardware key protection, may support key attestation and policy | Features depend on device, firmware, and configuration |
| **Secure Enclave / Secure Element** | Isolated hardware area protecting key operations | APIs and assurance levels vary by platform |
| **Hardware-backed Keystore** | Keys may be generated/held in security hardware | Not all devices support the same tier |
| **Software Keystore** | Stores keys via OS/software mechanisms | Extraction resistance depends on OS and device state |
| **Regular file/key store** | Easy to deploy and migrate | Private key can be copied if the environment is compromised |

If policy requires non-exportable or hardware-backed keys, verify that property using an appropriate platform mechanism. Merely reading a device name or client-asserted field does not prove hardware key protection.

### One device may hold multiple keys

Keys can be separated by purpose:

- A device key to prove device identity;
- A client certificate key for mTLS;
- A passkey for user authentication via WebAuthn;
- Keys for data signing or local encryption.

Avoid reusing one private key across multiple protocols/purposes unless required by policy or standards. Separation limits blast radius when a credential is exposed or needs revocation.

## 6. Challenge-response and proof of possession

After enrollment, the server must verify the device controls the private key corresponding to the registered public key. Never rely solely on a device ID, serial number, or client-submitted identifier string.

### Challenge-response flow

1. The client requests device authentication.
2. The server generates a random, time-bound nonce/challenge bound to the request, device record, tenant, and purpose.
3. The server returns the challenge to the client.
4. The device signs a structured message containing the challenge and necessary context.
5. The client sends the signature, key ID, and transaction reference back to the server.
6. The server verifies the signature using the registered public key.
7. The server checks that the challenge is unexpired/unused, matches the right device/tenant/purpose, and consumes the challenge atomically.
8. The server proceeds to check device status and authorization.

### Content to bind in the signed message

- Server-generated random challenge;
- Device credential/key identifier;
- Audience or receiving service of the proof;
- HTTP method/path or transaction/action if the proof is request-bound;
- Timestamp/expiry if required by protocol;
- Server-derived tenant/account context;
- Version/algorithm or domain separator to prevent cross-protocol proof reuse.

### Illustrative pseudocode

`````````
verifyDeviceProof(deviceId, challengeId, signedPayload, signature):
    device = loadDeviceFromTrustedRegistry(deviceId)
    require(device.status == ACTIVE)
    require(device.tenantId == request.tenantId)

    challenge = loadPendingChallenge(challengeId)
    require(challenge.deviceId == device.id)
    require(challenge.purpose == expectedPurpose)
    require(not challenge.expired)
    require(not challenge.consumed)
    require(payloadBindsChallengeAndRequest(signedPayload, challenge, request))
    require(verifySignature(device.publicKey, signedPayload, signature))

    consumeChallengeAtomically(challenge)
    require(devicePolicyAllowsCurrentUse(device))
    return DEVICE_AUTHENTICATED(device.id)
`````````

This is conceptual pseudocode. Real protocols must use standard serialization and signature algorithms, properly handling canonicalization, domain separation, nonces, and replay. Do not invent a custom cryptographic protocol to replace proven standards.

## 7. Attestation: what does a device prove?

**Attestation** is evidence signed by a trusted component describing properties of a key, authenticator, hardware, or platform state. During enrollment, attestation can help the server assess whether the key was created in a TPM/secure hardware or authenticator meeting policy.

Attestation may provide information such as:

- In which environment/hardware the key was generated;
- Authenticator type or model family;
- Certificate chain and attestation issuer;
- Key protection properties per profile;
- The challenge/nonce bound to that specific attestation.

### Attestation does not prove everything

Valid attestation does not automatically prove:

- The device has never been compromised by malware or a malicious local administrator;
- The operating system is fully up to date;
- The person using the device is the account owner;
- The device has not been lost or shared;
- Every app on the device is safe;
- The device remains compliant on all future requests.

Attestation is a scoped signal. It must be combined with user authentication, device management, runtime state, session risk, and authorization.

### Attestation verification process

1. Accept only configured attestation formats/profiles.
2. Verify the signature and certificate chain up to an approved trust anchor.
3. Verify the nonce/challenge matches the enrollment transaction.
4. Check validity period, revocation status, and certificate policies where applicable.
5. Evaluate model/AAGUID/attestation type or hardware properties against policy.
6. Validate format and version; reject missing or malformed data.
7. Store evaluation results and required metadata without storing excessive data beyond the purpose.

### Attestation privacy

Some attestation forms allow linking multiple enrollments to the same device or root key. This can introduce user-tracking risks. Prefer attestation types and granularity matching security objectives; avoid requiring globally unique device identifiers unnecessarily.

## 8. Device certificates and PKI

An organization can issue a **device certificate** to a device after enrollment. The certificate binds a public key to a device identity or principal per Certificate Authority (CA) policy.

### Certificate issuance flow

1. The device generates a key pair in an appropriate key storage location.
2. The device creates a Certificate Signing Request (CSR) containing the public key and permitted subject/attributes.
3. The enrollment service verifies user, tenant, device, and policy.
4. The CA or certificate service issues the certificate per an approved template/profile.
5. The device installs the certificate and retains the corresponding private key.
6. When using mTLS, the client proves private key possession during the TLS handshake.
7. The resource server checks the certificate chain, EKU, SAN, validity period, issuer, and revocation status per policy.

### A device certificate is not a user certificate

A device certificate proves key/device identity per the issuing CA. If an application needs to know which user is acting, user authentication or an explicit delegation mechanism is still needed. A shared laptop may hold one device certificate yet serve many different users.

### Certificate lifecycle

- Issuance and installation;
- Renewal/rotation before expiry;
- Revocation upon device loss, compromise, or offboarding;
- Updating trust stores/CAs;
- Checking CRL/OCSP or equivalent status mechanisms;
- Handling expired certificates and deleted private keys;
- Auditing all issuance, renewal, and revocation operations.

Do not use serial numbers or subject DNs as sole unique identifiers unless the system guarantees uniqueness and namespacing. Store certificate fingerprint, issuer/serial, device record, and status together.

## 9. Managed devices, BYOD, and shared devices

Enrollment policies should reflect actual ownership and management levels.

| Device type | Model | Appropriate controls |
| --- | --- | --- |
| **Corporate-managed** | Organization-owned or managed via MDM/UEM | Device certificate, compliance, encryption, screen lock, remote wipe per policy |
| **BYOD** | Employee owns personal device | Work data partitioning, limiting personal data collection, selective wipe, clear access conditions |
| **Shared/kiosk** | Multiple users share a device | Per-user authentication, session isolation, device locking, and auto-logout |
| **Contractor device** | Partner/contractor device | Limited access scope and duration, dedicated tenant/resources, clear offboarding |
| **Unmanaged device** | No MDM or lacks compliance evidence | Restrict resources, require step-up, or deny per risk policy |

### MDM/UEM enrollment

MDM/UEM can provide:

- Inventory and device ownership;
- OS version, patch level, or compliance state;
- Screen lock, disk encryption, and security configuration;
- Certificate/profile deployment;
- Remote lock/wipe or selective wipe;
- Disabling devices and reporting status to the policy engine.

The RP must determine which MDM source is authoritative for the tenant and how status is received. Never trust a client-supplied `managed=true` field. If using attestation/compliance APIs, verify signatures, audience, freshness, and device/account binding.

### BYOD and privacy

For BYOD, organizations should collect the minimum data needed for security decisions. Distinguish corporate device data from personal data; clearly explain what data is read, stored, deleted, and under what circumstances. Remote wipe should be scoped to the work data container where supported by the platform.

## 10. Binding devices to users and organizations

A device record needs a stable internal identifier and clear bindings to owner/tenant. Avoid using serial numbers, hostnames, or user-chosen names as authentication proof.

### Suggested metadata

`````````yaml
device:
  device_id: dev-7f31
  tenant_id: tenant-42
  owner_account_id: account-1042
  credential:
    key_id: device-key-91
    public_key_thumbprint: sha256:example-fingerprint
    key_protection: hardware_backed
  management:
    state: managed
    provider_id: corporate-mdm
  enrollment:
    transaction_id: enroll-2d81
    enrolled_at: "2026-11-22T06:00:00Z"
  status: active
`````````

This is illustrative metadata. Never store private keys or device secrets in the registry. Attributes like hostname, model, serial, and OS version aid inventory but do not independently prove device identity.

### Binding rules

- One device credential belongs to one specific device record;
- A device record belongs to a defined tenant;
- Owner/account is verified at enrollment time;
- Ownership transfers require a separate workflow, audit, and step-up;
- Never allow a device in tenant A to switch to tenant B by modifying a request;
- Multiple users can be supported on shared devices, provided user identity and device identity remain separated;
- When credentials rotate, update bindings in a controlled manner and preserve audit history.

## 11. Enrollment lifecycle

Device enrollment is not a one-time set-and-forget operation. Devices and credentials require explicit states.

`````````mermaid
stateDiagram-v2
    [*] --> PENDING: Enrollment started
    PENDING --> ACTIVE: User, key, and policy verified
    PENDING --> REJECTED: Attestation/proof/policy failed
    PENDING --> EXPIRED: Enrollment transaction expired
    ACTIVE --> SUSPENDED: Suspended due to risk/compliance
    ACTIVE --> LOST: User reports device lost
    ACTIVE --> REVOKED: Permanently revoked
    SUSPENDED --> ACTIVE: Re-evaluated and allowed
    SUSPENDED --> REVOKED: No longer meets policy
    LOST --> REVOKED: Confirmed lost or compromised
    LOST --> ACTIVE: Recovered after verification and review
    REJECTED --> [*]
    EXPIRED --> [*]
    REVOKED --> [*]
`````````

State meanings:

| State | Behavior |
| --- | --- |
| **PENDING** | Cannot be used to grant access; awaiting verification and approval |
| **ACTIVE** | Can prove device credential and proceed through policy evaluation |
| **SUSPENDED** | Temporarily denied or restricted during review |
| **LOST** | Reported lost; immediately blocked or restricted per policy |
| **REJECTED** | Enrollment failed conditions |
| **EXPIRED** | Transaction not completed within deadline |
| **REVOKED** | Credential/device no longer accepted |

Never reuse a REVOKED record for a new device. New enrollments should create new transactions and credentials, preserving history for audit.

## 12. Device authentication on every access

After enrollment, systems may require device proof on certain requests or sessions. Tiers include:

- **Device credential proof:** signing a fresh challenge with the private key;
- **mTLS:** client certificate proves key possession in the TLS handshake;
- **Device-bound token:** token bound to a device key per supported profile/protocol;
- **Managed-device assertion:** MDM/attestation service supplies signed compliance proof;
- **Risk signals:** OS version, network, location, or behavioral signals supporting evaluation.

These proofs are not equivalent. mTLS proves the client controls the certificate key at handshake time; it does not prove the user is active or the device remains compliant. Device compliance assertions must be verified for source, audience, timestamp, and device binding.

### Do not substitute one-time enrollment for current checks

A laptop enrolled last month may have been lost yesterday or unenrolled from MDM this morning. Resource servers must use current state or caches with TTLs aligned to risk.

For sensitive operations, require:

1. User re-authentication/step-up;
2. Fresh device proof;
3. Fresh compliance evidence;
4. Tenant/resource authorization;
5. Risk evaluation and transaction confirmation.

## 13. Revocation, lost devices, and recovery

When a device is lost or suspected compromised, the first goal is preventing its credential from continuing to be accepted.

### Lost device procedure

1. The user or administrator reports the device lost via a verified channel.
2. Mark the device record LOST/SUSPENDED at the authoritative source.
3. Revoke the device certificate or credential if necessary.
4. Revoke associated sessions, refresh tokens, and token/device bindings.
5. Issue a lock/wipe command via MDM if appropriate and permitted.
6. Inspect audits from the suspected time of loss: logins, APIs, recovery changes, new device enrollments.
7. Notify the user and organizational owner.
8. If a replacement device is needed, run a new enrollment after verifying user and policy.

### Revocation requires propagation

A device may be cached at gateways, APIs, token verifiers, or policy engines. Measure the time from when a revocation commits until every enforcement point rejects the device's proof.

For certificates, handle CRL/OCSP or equivalent revocation mechanisms. For public key registries, update status and invalidate caches. Never treat deleting a device from an admin UI as full privilege revocation.

### Recovery

Users who lose a device should not be allowed to enroll a new device solely via a compromise-prone email. Recovery workflows may require:

- Backup passkey/credential;
- Re-verification via the corporate IdP;
- Helpdesk with identity verification and independent approval;
- Tenant administrator confirmation per policy;
- Waiting periods, alerts, and post-recovery transaction restrictions.

Recovery must have assurance commensurate with initial enrollment. After recovery, evaluate old credentials, old sessions, and the lost device; never automatically reactivate unverified credentials.

## 14. Device replacement, rotation, and ownership transfer

### Key rotation

Private keys may need rotation when:

- Device hardware changes or OS is reinstalled;
- Keys reach end of lifecycle or algorithms weaken;
- Certificates approach expiration;
- Keys show signs of exposure;
- Policy mandates periodic rotation.

Rotation workflows should verify the current device/owner, generate a new key pair, verify proof/attestation, update the public key/certificate, and revoke the old key. If the old key is compromised, do not keep an overlap period merely for transition convenience.

### Transferring a device to another user

For shared laptops or employee handovers:

1. Terminate sessions and wipe old user data/credentials per policy;
2. Revoke or remove old device-user bindings;
3. Handle old certificates and keys;
4. Check MDM ownership/compliance;
5. Create a new binding after verifying the new user;
6. Audit both the unbinding and new enrollment actions.

Never overwrite the owner ID on an old record without evidence. Device transfer is a security event, not merely an inventory edit.

## 15. Device signals and risk-based decisions

A policy engine can combine multiple signals:

| Signal | Can indicate | Does not prove |
| --- | --- | --- |
| Device key proof | Client controls the registered private key | Which specific user is acting |
| Hardware-backed key attestation | Key generated/held in an environment meeting profile | Device is completely uncompromised |
| MDM managed/compliant | Device meets MDM-reported state | Every app and request is safe |
| OS version/patch level | Reported update level | No unpatched vulnerabilities |
| Screen lock/encryption | Certain platform controls are enabled | No malware or session theft |
| Network/IP reputation | Connection context | Device or user identity |
| Device age/last seen | Usage history | Device still belongs to the user |
| Location signal | Contextual risk signal | Exact location or identity proof |

### Policy example

`````````
authorizeSensitiveAction(user, device, request):
    require(user.accountStatus == ACTIVE)
    require(user.hasPermission(request.action, request.resource))
    require(device.status == ACTIVE)
    require(device.tenantId == user.tenantId)
    require(device.proofFreshAndValid)
    require(device.complianceState == COMPLIANT)
    require(stepUpSatisfiedFor(request.action))
    return ALLOW
`````````

This is illustrative pseudocode. In practice, define data sources, freshness, MDM failure handling, and risk evaluation. If a compliance service is temporarily unresponsive, define behavior clearly by risk level; do not assume stale signals remain valid indefinitely.

## 16. Threat model: attacks on enrollment and device identity

| Risk | Description | Controls |
| --- | --- | --- |
| **Unauthorized enrollment** | Attacker hijacks session and adds their device | Step-up, transaction binding, notifications, rate limits |
| **Enrollment CSRF** | Browser tricked into initiating or confirming enrollment | CSRF protection, state, user confirmation |
| **Device impersonation** | Client spoofs device ID/serial/hostname | Private-key challenge-response |
| **Key extraction** | Private key copied off the device | Hardware-backed non-exportable keys where appropriate, OS protection |
| **Attestation forgery/replay** | Forged attestation or replaying old evidence | Trust chain, nonce, expiry, profile validation |
| **Tenant mix-up** | Device bound to a different tenant | Server-side tenant context and unique binding |
| **Stale compliance** | Using old MDM state to grant access | Freshness, signed assertions, re-evaluation |
| **Lost device** | Finder continues using session/key | Revoke, remote lock/wipe, short sessions, user verification |
| **Shared-device leakage** | Prior user leaves session/data for next user | Session isolation, auto-logout, per-user binding |
| **Certificate misuse** | Device certificate used to impersonate a user | Separate device identity from user identity |
| **Weak recovery** | Email/helpdesk weaker than enrollment | Recovery assurance, dual control, alerts |
| **Revocation delay** | Cache/gateway still accepts revoked credential | SLAs, invalidation, post-revocation monitoring |
| **Privacy overcollection** | Collecting excessive serial/location/attestation data | Data minimization, transparency, retention |

### Trust limits

Devices can be compromised after enrollment. Hardware-backed keys impede private key extraction, yet cannot stop an attacker controlling an unlocked or compromised device from requesting signatures. Therefore, combine user verification, session controls, device compliance, and authorization.

## 17. Design scenario: employee enrolling a new phone

Employee Mai is using the internal portal on a corporate laptop. She wants to add her personal phone to approve logins and receive notifications. The portal must verify the user, bind the phone to the right tenant, and support revocation if the phone is lost.

### Insecure design

1. The portal sends an email link; anyone opening the link can add a device.
2. The app reads model, serial, and device name sent by the client and treats them as device identity.
3. The server generates no challenge and simply stores the received public key.
4. The device is marked managed despite having no MDM evidence.
5. When Mai reports her phone lost, only the device name is deleted from the UI; the API still accepts the public key.

### Redesigned approach

1. Mai logs in with a passkey on her laptop and performs step-up.
2. The server creates an enrollment transaction bound to account, tenant, purpose, and expiration.
3. The phone generates a key pair; the private key stays in an appropriate keystore.
4. The phone signs the enrollment challenge; if policy requires, sends nonce-bound attestation.
5. The enrollment service verifies proof, attestation, and account/tenant status.
6. The server stores the public key, key ID, device record, and **BYOD** status; it does not mark managed without MDM.
7. The portal displays appropriate identifying info and sends a new-device notification.
8. Whenever device proof is required, the server creates a fresh challenge and verifies the signature; sensitive actions still require user step-up.
9. When Mai reports her phone lost, the server marks it LOST, revokes keys/sessions, and checks propagation to APIs.
10. A replacement phone must undergo a new enrollment; old credentials are never auto-reactivated.

### Expected outcomes

- Only Mai, after verification, can add a device to her account;
- The device record binds to the right tenant and owner;
- The server verifies private key possession without trusting client-declared device IDs;
- BYOD status is distinguished from managed/compliant;
- Attestation is used strictly within defined policy bounds;
- Device loss results in rejection of old credentials/sessions within SLA;
- Audits contain no private keys, tokens, or unnecessary personal data.

## 18. Acceptance test suite

| Case | How to test | Expected result |
| --- | --- | --- |
| **Valid enrollment** | Authenticated user, valid key proof | Create ACTIVE device record per policy |
| **Unauthenticated user** | Submit enrollment request without valid transaction | Rejected |
| **Missing step-up** | High-risk account adds device without re-authentication | Rejected or step-up required |
| **Wrong challenge** | Sign a challenge not belonging to the transaction | Rejected |
| **Challenge replay** | Resubmit already-used proof | Rejected |
| **Expired challenge** | Submit proof after TTL | Rejected |
| **Wrong tenant** | Tamper with tenant ID in request | Server uses stored binding and rejects |
| **Wrong owner** | Use credential belonging to another account | Rejected |
| **Public key changed** | Submit proof using a key differing from registry | Rejected |
| **Private key unavailable** | Device cannot prove possession | Rejected |
| **Wrong attestation nonce** | Attestation not bound to current challenge | Rejected if policy requires attestation |
| **Untrusted attestation chain** | Use certificate chain outside trust store | Rejected or downgraded per approved policy |
| **Attestation absent** | Device does not support attestation | Follow right policy branch; never auto-mark hardware-backed |
| **MDM state spoofing** | Client sends `managed=true` | Ignored; use only verified MDM source |
| **Stale compliance** | Expired compliance assertion | Require refresh or reject per policy |
| **Device suspended** | Submit proof from SUSPENDED device | Rejected or restricted per policy |
| **Device revoked** | Submit proof from REVOKED device | Rejected at all resource servers |
| **Lost device** | Report lost then continue calling API | Credentials/sessions blocked within SLA |
| **Shared device** | User A logs out, User B logs in | Cannot read A's sessions/data |
| **Owner transfer** | Change owner without workflow | Rejected and audited |
| **Key rotation** | Add new key then revoke old key | New key works; old key rejected after cutoff |
| **Certificate expiry** | Use expired certificate | mTLS/certificate validation rejects |
| **Certificate revoked** | Use revoked certificate | Rejected per revocation policy |
| **Enrollment flood** | Generate repeated requests continuously | Rate limited and alerted |
| **Audit redaction** | Inspect application/MDM/audit logs | No private keys, tokens, secrets, or unnecessary sensitive attestation payloads |
| **Recovery** | Lose device and register replacement | Completes only after recovery assurance and audit |

Testing should cover the enrollment API, device registry, policy engine, gateway, and resource servers. Checking only that the UI displays a new device does not prove the device was actually verified or revoked.

## 19. Auditing, monitoring, and operational metrics

Enrollment requires auditing for both administrative changes and device usage behavior.

| Event | Suggested data fields |
| --- | --- |
| device.enrollment.started | Transaction ID, actor/account reference, tenant, purpose |
| device.enrollment.approved | Device ID, owner, approver, policy version |
| device.enrollment.rejected | Reason code: challenge, attestation, tenant, account, policy |
| device.credential.created | Key ID, public key thumbprint, algorithm, protection level |
| device.certificate.issued/renewed | Certificate fingerprint, issuer, serial, expiry |
| device.status.changed | Old/new state, actor, reason, timestamp |
| device.proof.succeeded/failed | Device reference, request ID, reason code, freshness |
| device.compliance.changed | Management provider, compliance version/state, observed time |
| device.owner.changed | Old/new owner reference, approver, transaction |
| device.revoked | Credential reference, actor, reason, propagation status |
| device.recovery.completed | Recovery method reference, new device reference, approval |

Never log private keys, secrets, raw access tokens, session cookies, or full attestation payloads unnecessarily. Device serials, hostnames, IPs, and locations can be sensitive data; restrict access and retention.

### Metrics to track

- **Active device inventory:** count of ACTIVE devices by tenant, owner, platform, and management state;
- **Unowned device count:** devices lacking an accountable owner;
- **Enrollment completion/failure rate:** completion ratios and failure reasons;
- **Unauthorized enrollment attempts:** requests rejected due to invalid user/tenant/step-up;
- **Attestation rejection rate:** breakdown by trust chain, nonce, format, or policy failures;
- **Hardware-backed key coverage:** percentage of credentials meeting hardware requirements in corresponding policy groups;
- **Compliance freshness:** percentage of devices with fresh compliance evidence;
- **Device proof failure rate:** number of invalid or replayed proofs;
- **Revocation propagation latency:** time from revocation commit until all enforcement points reject;
- **Post-revocation accepted requests:** requests still accepted after revocation takes effect;
- **Lost-device response time:** time from loss report to blocking credentials/sessions;
- **Recovery abuse rate:** anomalous recoveries or those requiring exceptions.

Do not optimize solely for enrolled device count or completion rate. A system with many enrolled devices that lack owners, cannot revoke keys, or accept stale compliance remains at severe risk.

## 20. Device enrollment implementation checklist

- **Identity bootstrap:** Is the user sufficiently authenticated before adding a device?
- **Tenant binding:** Are tenant and account derived from server-side context?
- **Transaction:** Does enrollment have a challenge, transaction ID, expiry, purpose binding, and single-use semantics?
- **Key generation:** Is the private key generated via an appropriate CSPRNG/keystore and kept off the server?
- **Key protection:** Does policy distinguish hardware-backed from software-backed keys?
- **Attestation:** Are trust anchors, nonces, formats, certificate chains, and privacy handled explicitly?
- **Certificate:** Are CSR, CA profile, EKU/SAN, expiry, renewal, and revocation workflows defined?
- **MDM/UEM:** Is managed/compliant state fetched from an authoritative source with signature/freshness?
- **Device registry:** Are device ID, owner, tenant, key/certificate, status, and history stored consistently?
- **Proof of possession:** Does challenge-response bind request, audience, purpose, and prevent replay?
- **User/device separation:** Does device proof avoid replacing user authentication or authorization?
- **Lifecycle:** Do pending, active, suspended, lost, rejected, expired, and revoked states have clear semantics?
- **Recovery:** Does device loss have strong recovery and fresh enrollment?
- **Offboarding:** Does disabling an account/tenant revoke sessions, credentials, certificates, and privileges?
- **Privacy:** Do BYOD and attestation collect only necessary data?
- **Monitoring:** Are owner inventory, compliance freshness, revocation latency, and alerts tracked?
- **Testing:** Were unauthorized enrollment, challenge replay, tenant mix-up, invalid attestation, lost devices, and propagation tested?

### Self-check questions

1. How does device enrollment differ from credential enrollment and MDM enrollment?
2. Why are client-sent device IDs or serial numbers insufficient to prove a device?
3. What does challenge-response prove about the private key?
4. Which properties can attestation prove, and what can it not prove?
5. How does a device certificate differ from a user certificate in purpose and usage?
6. Why does an already-enrolled device still require compliance and current-state checks?
7. When a device is lost, why is simply deleting the record from the UI insufficient?
8. How can BYOD be supported without overcollecting personal data?
9. Why does device proof not replace user authentication?
10. Which metrics should be measured to know revocation has propagated to all resource servers?

## Conclusion

**Device enrollment establishes a verifiable binding among a device, credential, user, and organization.** A secure process verifies the user before adding a device, generates appropriate keys, validates proof of possession and attestation per policy, stores device records with explicit tenant/owner bindings, and continuously evaluates compliance and device state across its lifecycle. Device certificates, MDM enrollment, and passkeys serve distinct roles; no single signal should replace all trust layers. When a device is lost, changes owner, or is compromised, the system must revoke keys, certificates, sessions, and privileges across all enforcement points within a measurable deadline. Enrollment is only the starting point of device trust management; access still requires user authentication, authorization, and risk evaluation at the time of use.
