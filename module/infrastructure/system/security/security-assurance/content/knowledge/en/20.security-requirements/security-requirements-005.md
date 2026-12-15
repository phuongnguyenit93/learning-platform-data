# Encryption Requirements: Specifying Verifiable Cryptographic Requirements

A development team building an online learning platform stores personal information, exams, and learning outcomes for multiple organizations (tenants). The design document contains only one line: "Data must be encrypted with AES and communication must use HTTPS." The project team marks the requirement complete because the database has encryption at rest enabled and the gateway provisions a TLS certificate. However, one service still writes access tokens to logs; an export bucket is unencrypted against approved config; backups use a different key with no clear owner; several internal connections skip certificate verification; and support staff hold decryption permissions outside their job scope.

Not necessarily because AES or TLS has been cryptographically broken. The issue is that **the requirement did not specify asset scope, who must be protected against, who is permitted to decrypt, key lifecycles, exception handling, and acceptance criteria**. "Having encryption" does not equal "meeting the security objective."

A **cryptographic security requirement** is a binding statement specifying **the asset or data flow to protect, required security properties, applicability conditions, permitted/prohibited behaviors, enforcement responsibilities, and verification methods**. A good requirement is clear enough for architects to select suitable solutions, developers to implement properly, testers to define expected outcomes, auditors to trace evidence, and risk owners to understand residual risk.

In the **Security requirements** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the goal is to establish an evidence-based approach to evaluating whether a system meets security objectives: from risk analysis, security objectives, and controls to testing, auditing, remediation, and continuous assurance. Accordingly, encryption requirements must form an unbroken chain:

**Assets and data flows → risks/threat model → security objectives → requirements → design/controls → tests → evidence → findings/residual risk → reassessment.**

> **Key point:** Writing "must encrypt data" is not enough. You must know **which data, where, when, against whom, using which approved mechanism, who holds keys, what happens on failure, and what evidence proves the outcome**. Encryption is meaningful only within a system featuring key governance, authorization, protection of data in use, and access-path controls.

## 1. Distinguishing security objectives, requirements, and cryptographic controls

These three concepts are related and must not be used interchangeably.

| Component | Function | Example |
|---|---|---|
| **Security objective** | Desired goal for confidentiality, integrity, authenticity, availability | Only the owning organization may read learner records |
| **Risk scenario** | How the objective could be compromised | An attacker obtains a database snapshot and reads customer records |
| **Security requirement** | Mandatory, evaluable condition | Sensitive record copies must be encrypted at rest; decryption paths granted only to approved services |
| **Control/design** | How the requirement is met | TDE or application-level AEAD; KMS with IAM and key separation |
| **Verification** | How enforcement of the requirement is checked | Runtime config review, negative KMS permission tests, backup inspection |
| **Evidence** | Actual data/records supporting the conclusion | Key policy export, deployment snapshot, test logs, approval records |
| **Assurance conclusion** | Bounded decision by scope and point in time | PASS/FAIL/INCONCLUSIVE, plus residual risk and limitations |

For example:

- **Objective:** protect export files containing PII.
- **Risk:** export files in object storage could be read if access configs are broadened.
- **Requirement:** every export file containing PII must be encrypted using a mechanism approved by the crypto policy, using keys in the production domain with an owner and lifecycle; only the authenticated export service holds permission to perform required key operations; files expire per the retention policy.
- **Design:** object storage SSE-KMS combined with IAM, bucket policy, logging, retention, and download authorization checks.
- **Evaluation:** verify key references, default encryption, object-level overrides, access policies, and test new object creation plus backup/replication.
- **Limitation:** SSE-KMS does not prevent a principal holding object-read permission from receiving plaintext automatically decrypted by the storage service upon download.

A security requirement must describe **what must be true**, without depending entirely on one product name. Designs can change from technology A to B provided acceptance criteria remain satisfied under change control.

## 2. When is encryption an appropriate requirement?

Encryption commonly helps mitigate risks around:

- **Confidentiality:** preventing parties lacking the appropriate key from reading plaintext if traffic is intercepted or storage copies are stolen.
- **Integrity:** detecting unauthorized data or message modification when using suitable authenticated mechanisms.
- **Authenticity:** supporting verification of origin or key possession in protocol/signature contexts.
- **Non-repudiation-related evidence:** digital signatures can support accountability, yet do not automatically prove the signer approved the content or that the key was not misused.
- **Key separation:** limiting blast radius if one key domain is compromised.
- **Privacy and regulatory obligations:** supporting data protection per purpose and applicable requirements.

Encryption **does not automatically guarantee**:

- That a user is authorized to read data merely because they connect over HTTPS.
- That data cannot be read once the application decrypts it in memory.
- Protection against SQL injection, SSRF, session theft, or insider misuse.
- Protection against tampering if using unauthenticated encryption.
- That keys stay safe if hardcoded in code or logs.
- That backups and export files contain no plaintext.
- That all data is erased upon deleting one key while other copies remain.
- That a transaction is business-valid merely because its cryptographic signature verifies.

Therefore, combine encryption with **authorization, least privilege, secret management, data minimization, monitoring, secure coding, and incident response**.

## 3. Classifying information and scoping requirements

Before writing algorithm or TLS conditions, determine **which data is protected**.

### 3.1. Data inventory

For a multi-tenant learning platform, an inventory might include:

| Asset | Example content | Illustrative sensitivity | Where it resides |
|---|---|---|---|
| Learner records | Full name, email, group, learning history | PII/internal | DB, cache, backups, exports |
| Exam results | Scores, answers, feedback | Confidential/business-sensitive | DB, search index, analytics |
| Access/refresh tokens | Session credentials | Secret | Browser/app, cache, gateway logs |
| JWT signing keys | Private signing key | Cryptographic secret | KMS/HSM or secret-management boundary |
| Public lectures | Public resources | Public | CDN, object storage |
| Payment details | References, sensitive fields per design | Restricted | Dedicated service and provider |
| Audit events | Actor, timestamp, IP, resource | Sensitive metadata | Logging/SIEM, archive |
| Backups/snapshots | Mixed data copies | Highest classification within scope | Backup service, DR region |

Sensitivity tiers are illustrative and must follow the organization's data classification. A backup containing mixed data types generally cannot be treated as "low sensitivity" merely because it resides on internal infrastructure.

### 3.2. Data flow diagram and trust boundaries

~~~mermaid
flowchart LR
    U["Learner browser/mobile"] -->|TLS| EDGE["API Gateway"]
    EDGE -->|TLS / mTLS as required| APP["Learning service"]
    APP -->|DB connection| DB[("Student database")]
    APP --> CACHE[("Cache")]
    APP --> EXP["Export job"]
    EXP --> OBJ[("Object storage")]
    DB --> BK[("Backup / DR")]
    APP --> AUD["Logging / SIEM"]
    KMS["KMS / HSM / key registry"] -. "Key operations and authorization" .-> APP
    KMS -. "Storage encryption keys" .-> OBJ
    KMS -. "Backup key governance" .-> BK
    IDP["Identity / IAM"] -. "Who may access data and keys" .-> APP
~~~

A DFD helps identify boundaries:

- Internet/browser → gateway.
- Gateway → microservice.
- Microservice → database/cache/search.
- Application → object storage/exports.
- Database → snapshots/backups/DR.
- Workload → KMS/HSM.
- KMS → backup/restore/administration.
- Service → logging/telemetry/incident tools.
- Production → development/test or another tenant's region.

**An encryption requirement must cover relevant copies and transit paths**, not only the primary database.

### 3.3. Data states: at rest, in transit, in use

| State | Examples | Objective | Limitations |
|---|---|---|---|
| **Data at rest** | DB files, snapshots, objects, local disks, backups | Reduce plaintext exposure if storage media/copies are stolen | Services authorized to access can receive decrypted plaintext |
| **Data in transit** | HTTPS, service-to-service, DB, broker, replication | Prevent eavesdropping and tampering on the wire per protocol | TLS terminates at endpoints; does not protect data post-termination |
| **Data in use** | Memory, CPU, plaintext processed inside services | Limit exposure during processing | Hard to protect completely; requires process isolation, memory hygiene, confidential computing where suitable |
| **Data-derived copies** | Logs, search indices, caches, analytics, screenshots, exports | Protect all equivalently valuable copies | Encryption on the source does not automatically propagate to copies |

Requirements must specify the **threat boundary**. "Disk encryption" can protect stolen physical drives yet does not necessarily protect when an attacker logs in with database administrator rights or compromises an unlocked host.

## 4. Structure of a verifiable encryption requirement

A good requirement should contain minimum fields:

| Field | Question |
|---|---|
| **ID** | Under what identifier is the requirement tracked? |
| **Title / objective** | What must be protected and why? |
| **Scope / asset** | Which data, state, system, tenant, environment, and copies? |
| **Threat/risk reference** | Which scenario does it prevent, per which risk register? |
| **Normative behavior** | What is mandated or prohibited? |
| **Cryptographic constraints** | Which crypto policy, approved algorithms/modes/key types apply? |
| **Key ownership** | Who owns and may create/use/rotate/destroy keys? |
| **Trust boundary** | Which path carries data before and after encryption/decryption? |
| **Failure behavior** | How to handle missing keys, TLS verification errors, KMS outages? |
| **Exceptions** | When are exceptions permitted, who approves, when do they expire? |
| **Acceptance criteria** | What are the measurable or observable pass/deny conditions? |
| **Verification / evidence** | Which tests/configs/logs/records prove it? |
| **Traceability / lifecycle** | Control owner, test IDs, evidence IDs, version, and review triggers? |

### 4.1. Suggested formula

A useful sentence template:

**"For [asset/data] in [state and scope], [responsible component] MUST [verifiable behavior], conforming to [crypto/security policy], such that [target property]; upon [failure/exception], the system MUST [safe behavior]. Passing conditions are [acceptance criteria] and evidence is [test/evidence]."**

For example:

**REQ-CRYPTO-REST-01:** "Every object classified Confidential or higher created in the production export bucket MUST be encrypted using a storage encryption mechanism approved by the crypto policy, with managed production keys and access policies separated from object-read groups. Objects lacking compliant encryption config must be rejected on write or prevented beforehand by enforced configuration checks. Creation, reading, cross-region replication, and restoration must be verified against runtime configuration and object metadata."

This is a reviewable requirement. **Algorithm names, parameters, key types, or module validations** reference the applicable crypto standard version rather than hardcoding static choices with no lifecycle.

### 4.2. Do not write requirements solely as "use AES-256"

The sentence "Data must use AES-256" fails to answer:

- Which mode? An unauthenticated mode may fail integrity needs.
- Where are the keys, and who can decrypt?
- Are nonces/IVs managed properly?
- Which data and where?
- Encrypted before or after leaving the application boundary?
- Are backups, caches, file uploads, and logs protected?
- Does a plaintext export path exist?
- If the key service fails, does the app halt or use a default key?
- What evidence proves production enforces it?

**Algorithm selection is one part of requirements and technical standards, not the entire security requirement.**

## 5. Examples of turning vague requirements into acceptance criteria

| Vague | Stricter | Verification method |
|---|---|---|
| "Encrypt the database" | Production databases, snapshots, and replicas containing Restricted data must have encryption at rest enabled per baseline; keys and admin access are controlled | Config snapshot, restore test, KMS policy |
| "Always use HTTPS" | Browser → gateway and service boundaries carrying tokens/PII must use crypto-policy-approved TLS, verifying certificates and hostnames | TLS config scan, invalid-certificate tests |
| "Do not store exposed passwords" | Passwords are stored only using approved password hashing schemes with appropriate salts/work factors; no plaintext/reversible password stores | Auth code/config review, schema inspection, regression tests |
| "Use secure keys" | Every key has an owner, purpose, allowed operations, lifecycle, and access policy; key material is never hardcoded in artifacts | Key registry, negative access tests, secrets scan |
| "Digitally sign transactions" | Signing uses approved keys and algorithms bound to verified data/approvals; verifiers reject tampered payloads | Signature verification, business authorization tests |
| "Encrypt backups" | All in-scope backup copies and DR replicas are encrypted per key custody and restore policies; verified post-recovery | Backup job config, restore exercise |
| "Rotate keys periodically" | Key rotation has triggers, approvers, transition/old-key retention plans, and retests | Key version timeline, migration/restore tests |
| "Decrypt when needed" | Only allowlisted workloads hold decrypt/unwrap rights for the exact key/purpose; deny other workloads/tenants | IAM/KMS negative tests and audit |

**Acceptance criteria must be clear enough for testers to construct both allowed and denied cases**, not just confirm an "encryption enabled" checkbox.

## 6. Encryption-at-rest requirements

Storage encryption can be implemented at multiple layers:

- **Full-disk / volume encryption:** typically protects physical media/volumes in certain theft or media-loss scenarios.
- **Database Transparent Data Encryption (TDE):** encrypts files/blocks at the database engine layer.
- **Storage service encryption:** object storage or managed services encrypt data per key policy.
- **Application/field-level encryption:** the application encrypts data before storage, enabling separation between data-store access and decryption rights.
- **Client-side encryption:** data is encrypted before reaching the service within a specific trust model.
- **Backup/snapshot encryption:** protects copies, depending on backup paths and key ownership.

Each layer has distinct strengths and limits. One cannot claim TDE replaces application-layer encryption if the threat model includes a database admin able to query plaintext.

### 6.1. Sample requirement set

**REQ-CRYPTO-REST-01 — Protect all in-scope stores**

All database files, object storage, volumes, backups, replicas, and exported artifacts containing Restricted data must use approved storage encryption mechanisms with managed inventories and exceptions.

**REQ-CRYPTO-REST-02 — Govern decryption permissions**

Decrypt/unwrap permissions must be granted by workload purpose and resource scope, never automatically attached to every principal able to read metadata or administer storage.

**REQ-CRYPTO-REST-03 — Backup and restore**

Backups must have key custody, retention, restore procedures, and recovery verification without producing plaintext copies or out-of-policy decryption rights.

**REQ-CRYPTO-REST-04 — Default state**

New storage resources designated for sensitive data must have compliant default encryption configurations; creating non-baseline resources must be blocked or detected and remediated via release gates/continuous controls.

### 6.2. Threat models and limitations

| Scenario | Layer that helps | Additional controls needed |
|---|---|---|
| Physical disk lost | Disk/volume encryption | Endpoint management, key custody |
| Snapshot copied unauthorized | Snapshot encryption with key controls | Snapshot access, cross-account policy, audit |
| Storage admin abuses rights | Application encryption with key separation can reduce exposure | IAM, SoD, data access audit |
| App compromised while processing plaintext | Encryption at rest does not stop completely | Runtime security, least privilege, detection |
| Valid user downloads too much data | Encryption at rest does not block | Authorization, purpose/export approval, rate controls |
| Backup loses key | Encryption stops reading yet may prevent restore | Policy-compliant DR/key escrow, restore exercises |

## 7. Data-in-transit protection requirements

**TLS** is a channel protection mechanism, provided protocols, algorithms, certificate verification, and session behavior are properly configured. An encrypted connection that **skips verifying the peer** can still remain vulnerable to man-in-the-middle attacks.

### 7.1. Connections to inventory

- Browser/mobile → CDN/edge/API gateway.
- Gateway → authentication service.
- API gateway → microservices.
- Microservices → databases, caches, message brokers.
- Application → KMS/HSM.
- Services → logging/monitoring providers.
- Services → third-party payment/email/webhooks.
- Primary region → replicas/backups/DR.
- Admin consoles, operator tooling, and CI/CD connections.

Note on TLS termination: HTTPS traffic from browser to load balancer **does not prove** the load balancer-to-backend connection is protected. Each trust boundary requires separate analysis.

### 7.2. Requirement groups

**REQ-CRYPTO-TRANSIT-01 — Channel confidentiality and integrity**

Connections carrying credentials/PII or sensitive data across identified trust boundaries must use TLS and configurations approved by the crypto policy.

**REQ-CRYPTO-TRANSIT-02 — Peer authentication**

Clients must verify certificate chains, hostnames/service identities, validity periods, and corresponding trust policies; bypassing verification in production is prohibited.

**REQ-CRYPTO-TRANSIT-03 — Service identity**

Service boundaries requiring mutual authentication must use mechanisms such as mTLS with managed credential lifecycles suited to the service mesh or platform.

**REQ-CRYPTO-TRANSIT-04 — Safe failure**

When certificates are invalid, TLS handshakes fail, or no approved trust anchor exists, clients must reject sensitive connections rather than downgrading to plaintext or disabling verification.

**REQ-CRYPTO-TRANSIT-05 — Certificate renewal and observability**

Certificates have owners, expiry tracking, renewal procedures, rotation, and appropriate alerts; test that applications continue functioning after rotation and reject untrusted certificates.

### 7.3. TLS does not solve everything

TLS authenticates endpoints and protects channels, yet does not automatically ensure:
- That the request is business-valid.
- That the backend is authorized to access the resource.
- That payloads are unmodified post-TLS termination.
- That responses contain no other tenant's data.
- That copies in logs, caches, or storage are safe.
- That users are not phished or endpoints free of malware.

Combine with **resource-level authorization, authentication, API validation, logging, and data controls**.

### 7.4. Design flaws requiring negative tests

- Trust-all certificate managers.
- Disabled hostname verification.
- Permitted insecure protocol fallbacks.
- Self-signed certificates lacking trust/distribution policies.
- Forgetting to encrypt internal brokers, database connections, or backup replication.
- Valid non-expired certificates with wrong subject/service identity.
- Shared client certificates across multiple workloads breaking attribution.
- Failure to test certificate rotation/expiry or revoked credentials per suitable mechanisms.

## 8. Application-layer encryption: AEAD and integrity protection

When requirements demand both confidentiality and integrity at an application boundary, a common design approach is **Authenticated Encryption with Associated Data (AEAD)** such as AES-GCM per approved crypto policy.

AEAD can provide:
- Confidentiality for plaintext.
- Authentication/integrity checks for ciphertext and supplied AAD.
- Decryption failure when ciphertext/tag/AAD is invalid, assuming keys and nonces are used properly.

AEAD **does not** automatically provide:
- End-user identity without binding to a trust model.
- Resource authorization.
- Anti-replay unless the protocol designs freshness/sequencing.
- Protection of plaintext in app memory post-decryption.
- Safety if the same key and nonce are improperly reused.
- Resistance to traffic analysis or metadata leakage outside the ciphertext.

### 8.1. Nonce/IV and uniqueness

With AES-GCM, **never reuse the same key and nonce pair**. Reuse can catastrophically break confidentiality and integrity protections.

A concrete requirement must specify:
- Nonce length per crypto standard/implementation; common configs use 96-bit nonces.
- Suitable nonce generation methods and limits on total ciphertexts per key.
- Mechanisms preventing reuse across process restarts, replication, clusters, and retries.
- Key lifetime controls and rotation prior to danger thresholds.
- Nonces need not be secret, yet uniqueness must be guaranteed by the mechanism.
- Valid and failure-mode tests; never assume "random nonce" is automatically safe at arbitrary scale.

**In high-volume or multi-node systems**, account for collision probabilities, algorithmic bounds, and standard/vendor limits; counter/key-domain allocation strategies or other reviewed mechanisms may be used.

### 8.2. AAD: context binding

AAD is not encrypted, yet is bound to the authentication tag. AAD can bind ciphertext to:

- Tenant ID.
- Record ID.
- Schema version.
- Field type.
- Purpose/data classification.
- Cryptographic envelope version.

For example, when encrypting exam answers for tenant A, record 42, AAD can represent the canonical form of these attributes. If a ciphertext is swapped into record 99 or tenant B, decryption must fail when decryption-side AAD is constructed from the target record's authoritative context.

**Never build AAD solely from attacker-supplied metadata alongside the ciphertext and treat that as authorization.** The server must verify tenant/resource ownership and construct or verify AAD from trusted sources.

### 8.3. Ciphertext format/version

Application requirements need a versionable envelope:

| Field | Meaning |
|---|---|
| Format version | Enables reading data across migrations |
| Key ID/version | Selects the right key; should not need to be a hidden secret |
| Algorithm/mode | Accepts only allowlisted values |
| Nonce/IV | Stored alongside ciphertext where appropriate |
| Ciphertext + authentication tag | Encrypted/authenticated data |
| AAD context reference | May be needed to reconstruct AAD properly |
| Migration/retention metadata | Supports rotation, restoration, and audit |

Never allow untrusted input to select weak algorithms or production key aliases arbitrarily. Decryption operations must rely on a **trusted key registry and version policy**.

## 9. Passwords, hashing, MACs, and digital signatures: do not use one mechanism for every goal

### 9.1. Password storage

Passwords **should not be reversibly encrypted solely for authentication**. Use **appropriate password hashing/password-based key derivation** with unique salts and managed work factors per policy standards; choices like Argon2id, scrypt, or PBKDF2 depend on requirements and approved environments.

Requirements must cover:
- Never store plaintext or reversible passwords in authentication systems lacking specially approved needs.
- Unique salt per password; never substitute one system-wide salt.
- Work factors/parameters aligned with brute-force resistance and operational budgets.
- Support for upgrading parameters/hash formats over time.
- Never log passwords or password hashes.
- Protect reset/recovery tokens and enforce rate limiting.
- Separately protected peppers may be considered per threat model, though not assumed mandatory everywhere.

**Plain fast hashing like SHA-256 is not suitable for password storage**, even though SHA-256 is a strong hash function for other purposes.

### 9.2. Plain hashes

Cryptographic hashes can aid integrity checks or serve as signature components, yet **a standalone public checksum/hash does not prove a trusted sender**. An attacker able to modify both the file and accompanying hash can recompute both.

### 9.3. MAC/HMAC

MACs use a shared secret to authenticate data among parties holding the key. Requirements must address:
- Key management and separation by purpose.
- Canonical message format.
- Scope, expiry, or anti-replay when needed by the protocol.
- Constant-time comparison where appropriate.
- Preventing attackers from choosing keys/trust boundaries.

HMAC does not inherently provide non-repudiation between two parties holding the same shared key.

### 9.4. Digital signatures

Digital signatures can support integrity and prove signing occurred with a private key. Requirements must consider:
- Signer identity, key custody, algorithm, and certificate/trust chain.
- Payload canonicalization, version, and signature encoding.
- Signing only data authorized by workflows/approvals.
- Key usage, rotation, revocation, and historical verification.
- Timestamps/trust evidence matching the use case.
- Verifiers rejecting modified data, wrong keys, or unapproved algorithms.

A valid cryptographic signature **does not prove a user approved the business action** if the signing service was compromised or allowed to sign arbitrary payloads.

## 10. Key management is a mandatory part of requirements

**Strong encryption paired with weak key management can still defeat protection goals.** Describe the key lifecycle from creation, approval, and use through backup, rotation, revocation, and destruction.

### 10.1. Minimum lifecycle

~~~mermaid
flowchart TD
    A["Risk, purpose and key request"] --> B["Approve owner / algorithm / usage"]
    B --> C["Generate or controlled import"]
    C --> D["Activate and restrict operations"]
    D --> E["Use / monitor / audit"]
    E --> F{"Trigger: time / risk / compromise?"}
    F -- "No" --> E
    F -- "Yes" --> G["Rotate / rewrap / re-encrypt"]
    G --> H["Retain old key only while needed"]
    H --> I["Revoke / disable / archive"]
    I --> J["Destroy with copy / backup review"]
    J --> K["Verify and retain evidence"]
~~~

### 10.2. Key requirements

**REQ-KEY-01 — Generation and import:** Keys must be generated using approved cryptographic mechanisms and suitable randomness sources or imported through approved procedures; origin and key attributes are verified.

**REQ-KEY-02 — Registry/ownership:** Every key must have an ID, owner, purpose, environment, allowed operations, data/resource scope, activation/rotation state, and evidence references.

**REQ-KEY-03 — Least privilege:** Only approved workloads/operators hold encrypt/decrypt/sign/wrap/unwrap permissions for the exact key. Key administration rights must not automatically allow reading business data.

**REQ-KEY-04 — Custody/protection:** Key material must be protected per risk via KMS/HSM/secure modules or approved mechanisms; never hardcode in repositories, container images, or logs.

**REQ-KEY-05 — Rotation/revocation:** Define periodic or event-driven triggers (compromise, role change, vendor, algorithm migration), updating key references, rollback, and old-key behavior verification.

**REQ-KEY-06 — Backup/restore:** If data recovery depends on keys, maintain backup/custody/recovery procedures and practical drills meeting applicable RTO/RPO.

**REQ-KEY-07 — Destruction:** Key destruction must account for key copies, wrapped backups, replicas, archives, and historical decryption obligations; record evidence and conclusion bounds.

**REQ-KEY-08 — Audit:** Key operations and policy/role changes must produce appropriate audit events without exposing keys/plaintext and while protecting integrity/retention.

### 10.3. KMS vs. HSM differences

- **KMS:** API/service managing keys, policies, grants, lifecycles, and possibly performing crypto operations; a KMS may use HSMs underneath.
- **HSM:** dedicated cryptographic module with hardware/firmware and explicit key/operation boundaries.
- **Cloud-managed KMS:** convenient, yet requires understanding key backing, shared responsibility, auditing, availability, and restrictions.
- **Application secret stores:** generally serve secrets rather than acting as cryptographic HSMs or guaranteeing key non-exportability.

Requirements should state the **target key custody/assurance level**, not merely a service name. If policy requires validated cryptographic modules, verify certificates, versions, operational modes, and applicable scope. **Module validation does not prove overall IAM, key lifecycles, or application authorization pass.**

### 10.4. Separation of duties and key ceremonies

Critical keys may require separation between:
- Requester and approver.
- Security officer and application operator.
- Key custodian and auditor.
- Backup/restore operator and risk owner.
- Dual control or M-of-N quorum per sensitivity.

Not every ephemeral DEK needs a multi-person ceremony. Scope controls to key risk; avoid unnecessary overhead for routine operations, yet require **ceremony evidence** for critical keys such as root CAs, code signing, or root backup keys when policy mandates.

## 11. Envelope encryption and KEK/DEK separation

A common model uses a **Data Encryption Key (DEK)** to encrypt data and a **Key Encryption Key (KEK)** to wrap/protect the DEK.

~~~mermaid
flowchart LR
    DATA["Plaintext sensitive record"] --> ENC["App encryption: AEAD with DEK"]
    DEK["DEK / per object or dataset"] --> ENC
    ENC --> CT[("Ciphertext + IV + tag")]
    KEK["KEK in managed KMS/HSM"] --> WRAP["Wrap DEK"]
    DEK --> WRAP
    WRAP --> WDEK[("Wrapped DEK")]
    CT --> STORE[("Encrypted storage")]
    WDEK --> STORE
    STORE --> AUTH["Authorized read path"]
    AUTH --> UNWRAP["KMS unwrap after IAM/purpose check"]
    KEK --> UNWRAP
    UNWRAP --> DEC["AEAD decrypt with trusted AAD"]
    DEC --> OUT["Plaintext only to authorized consumer"]
~~~

Items requiring specification:

- Who may generate/obtain DEKs and unwrap DEKs?
- In which process memory and for how long does plaintext DEK reside?
- Is key-wrapping metadata checked for integrity/purpose?
- Are KEKs and DEKs separated by tenant, environment, data, or use case?
- Can wrapped DEKs/ciphertexts be swapped across tenants?
- How does the system handle KMS outages?
- Does rotating KEKs require rewrapping, and does rotating DEKs require re-encrypting data?
- How long are old key versions kept for reading/restoring?
- Does key deletion break backups/DR or data required under retention?

### 11.1. Do not confuse rotating KEKs with rotating DEKs

**Rotating a KEK** usually requires rewrapping DEKs (depending on design); if DEKs and ciphertexts remain unchanged, DEK-exposure risks may remain unaddressed.

**Rotating a DEK** may require re-encrypting data and updating metadata. If key compromise occurred, reassess exposed data; rotation alone cannot undo theft of plaintext or old keys.

## 12. Crypto-agility and algorithm lifecycle requirements

Security requirements should adapt when algorithms, key sizes, TLS protocols, certificate schemes, or providers become unsuitable.

Required elements:
- **Crypto standard version:** authoritative source approving algorithms/parameters and effective date.
- **Algorithm allowlist:** disallow fallbacks to weak/legacy algorithms outside exceptions.
- **Key/ciphertext versioning:** data remains decryptable across migrations.
- **Dual-read/single-write:** write new data with new algorithms/keys while reading old data under control during transition.
- **Cutover plan:** migration, rollback, performance, capacity, and business continuity.
- **Certificate/key lifetime:** rotation/reissue/renewal and trust distribution.
- **Inventory:** know where each algorithm/key is used, including third parties.
- **Reassessment triggers:** security advisories, vendor lifecycles, standard updates, incidents, or requirement changes.

**Never hardcode cryptographic choices as permanent constants**. A system using "AES-256" still needs mode, nonce, permissions, key lifetime, and data-in-use controls. A system using "TLS 1.3" still needs peer/identity verification and other trust boundary controls.

### 12.1. Cryptographic standards and crypto policy

A requirement may reference approved versions of:
- Internal cryptography policy.
- Standards/technical recommendations accepted by the organization or competent authorities.
- Applicable contractual, industry, and national requirements.
- Validation requirements for cryptographic modules if genuinely mandatory.

Do not assume every system in every country must follow a specific FIPS level or specific algorithm. **Concrete legal/technical constraints must be confirmed within actual scope** by authorized functions before becoming acceptance criteria.

## 13. Fault-tolerance and fail-safe behavior requirements

A cryptographic design can pass "happy path" tests yet break when keys, certificates, providers, or metadata become unavailable. Requirements must explicitly describe behavior at failure points.

| Failure | Dangerous behavior | Requirement to define |
|---|---|---|
| KMS unavailable | Hardcoded key or plaintext fallback | Never silently downgrade protection; designed and approved fail-safe/degraded mode |
| Key alias missing | Generate arbitrary key or use shared default key | Reject operations lacking key binding; emit controlled alerts |
| Invalid authentication tag | Return partial plaintext or swallow exception | Reject data; never consume unauthenticated plaintext |
| Invalid TLS certificate | Disable hostname/certificate verification | Reject connection; log errors without leaking secrets |
| Expired certificate | Downgrade to HTTP | No plaintext fallback; rotation and rollback procedures |
| Randomness provider fails | Use fixed seed to continue | Never generate non-compliant keys/nonces; fail-safe |
| Key revoked | Use old backups without checking | Check lifecycle and policy on usage |
| Unknown AEAD algorithm/key version | Try weaker modes until decryption succeeds | Reject unsupported formats/versions; define migration paths |
| Audit pipeline fails | Disable auditing permanently | Durable queue/alert or restrict sensitive operations per policy |
| Backup restore missing key | Drop encryption on restored copy | Restore under proper key policy or halt/controlled DR decision |

Not every outage must halt the entire system. Public resources may remain available while sensitive features lock down. Yet degraded behavior must be **classified by resource/action, tested, and audited**, rather than using permissive fallbacks.

### 13.1. Confidentiality–availability trade-offs

If KMS fails, the system cannot decrypt new data. Solutions may include:
- Multi-zone KMS endpoints/HA per supported service.
- Bounded retries, timeouts, and circuit breakers.
- Caching key material/derived keys **only if crypto policy permits**, with proper scope/TTL and memory protection.
- Controlled read-only/degraded service when decrypting sensitive data is unnecessary.
- DR runbooks and restore/region-failure drills.
- Risk owner approval for emergency situations.

Do not turn unmanaged long-term key caching into an unconditional fix for availability; that magnifies host compromise impact.

## 14. Multi-tenant encryption and key/data isolation

In multi-tenant SaaS, specify whether encryption uses:
- One shared key across the organization.
- Per-application/region/environment keys.
- Per-tenant keys.
- Per-dataset/document keys.
- Per-object/record or per-encryption keys.

**No single key granularity is universally best.** Per-tenant isolation can shrink certain blast radii while increasing key count, cost, lifecycle overhead, and recovery complexity. Requirements must balance risk, isolation goals, data conditions, and governance.

### 14.1. Example requirements

**REQ-CRYPTO-TENANT-01:** Tenant A and B data must not be decrypted via permissions of a workload/identity scoped only to another tenant unless policy permits.

**REQ-CRYPTO-TENANT-02:** Application-layer ciphertexts must bind to trusted tenant/resource context via AAD or equivalent suitable mechanisms, and backend authorization must independently verify tenant ownership.

**REQ-CRYPTO-TENANT-03:** Key registry/KMS permissions must restrict key usage by service, environment, and key purpose; never allow users to select another tenant's key from requests.

**REQ-CRYPTO-TENANT-04:** Backups, exports, analytics, caches, and search indices must fall within data-segregation scope; do not treat tenant encryption on primary tables alone as sufficient.

### 14.2. Evaluating effective permissions

A service holding decrypt access only for tenant A's key yet also holding permission to alter KMS policies or assume a privileged deployment credential to impersonate service B still poses high risk. Analyze the **effective access graph**: application IAM, KMS grants, control-plane roles, database queries, and resource ownership.

A ciphertext bound with tenant A AAD can still be abused if the backend constructs AAD from a client-controlled query parameter. Tenant context must come from **verified principals and trusted record metadata**.

## 15. Encryption and key management in cloud/containers/CI/CD

### 15.1. Infrastructure as Code and policy-as-code

Requirements can translate into checks:

- Object storage enables default encryption and valid key policies.
- Volumes/databases/backups enable encryption per classification.
- Block deploying hardcoded secrets or overly broad service accounts.
- IAM/KMS grants follow least privilege; no wildcards outside exceptions.
- TLS enabled and certificate validation never disabled.
- Logging/monitoring/alerting for key operations and configuration changes.
- Replication/DR uses compliant key/region policies.
- Runtime configs are reconciled against IaC post-deployment.

**Valid IaC configuration does not prove runtime compliance.** Console edits, remote configs, legacy deployments, and provider defaults can alter effective state.

### 15.2. Containers and secret handling

Never embed private keys, keystore passwords, or KMS credentials in:
- Source repositories.
- Dockerfiles or image layers.
- Plaintext config files inside artifacts.
- CI/CD logs and build outputs.
- Public debug endpoints/heap dumps.
- Committed default configuration variables.

Secret managers, workload identities, and HSM/KMS APIs separate key custody from code, yet still require governing who receives secrets, rotation, sessions, and audits.

### 15.3. Continuous validation

Each release should include:
- Crypto dependency inventory and version reviews.
- Static checks for insecure algorithms/modes and hardcoded secrets.
- Config tests for TLS, IAM/KMS, storage encryption, and certificate validation.
- Unit tests for encryption/authentication APIs.
- Integration tests for authorized/unauthorized decryption, key rotation, and KMS outages.
- Runtime evidence snapshots and drift detection.
- Policy approvals, exception registries, findings, and retests.

## 16. Java 17: example requirement protecting a field with AES-GCM

**Illustrative requirement — REQ-CRYPTO-APP-01:** "Exam result fields containing sensitive data are encrypted using an approved AEAD mechanism before writing to the persistence layer; ciphertexts bind to tenant/record context and cannot decrypt to valid plaintext if ciphertext/tag/AAD is modified; keys are provisioned per policy and managed outside code."

To illustrate the **encrypt/decrypt** portion, the Java 17 example below uses JCA with AES-GCM, 96-bit random nonces, and 128-bit authentication tags. It **does not implement KMS, envelope encryption, a production key registry, or distributed nonce allocation**. Keys are generated in memory solely for demo purposes; in real systems, keys need owners, lifecycles, permissions, and appropriate providers/KMS.

### 16.1. Versioned ciphertext structure

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

record EncryptedField(String keyId, byte[] nonce, byte[] ciphertext) {
    EncryptedField {
        if (keyId == null || keyId.isBlank()
                || nonce == null || nonce.length != 12
                || ciphertext == null || ciphertext.length < 16) {
            throw new IllegalArgumentException(
                    "Invalid encrypted field metadata");
        }

        // Avoid retaining mutable arrays owned by the caller.
        nonce = nonce.clone();
        ciphertext = ciphertext.clone();
    }

    @Override public byte[] nonce() {
        return nonce.clone();
    }

    @Override public byte[] ciphertext() {
        return ciphertext.clone();
    }
}

public final class AeadFieldCipher {
    private static final int NONCE_SIZE_BYTES = 12;
    private static final int AUTH_TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private AeadFieldCipher() {}

    // DEMO ONLY. Production keys need managed custody/lifecycle.
    public static SecretKey newDemoKey()
            throws GeneralSecurityException {
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, RANDOM);
        return gen.generateKey();
    }

    public static EncryptedField encrypt(
            String approvedKeyId,
            SecretKey key,
            byte[] plaintext,
            byte[] trustedAad) throws GeneralSecurityException {

        validateKeyAndContext(approvedKeyId, key, trustedAad);

        if (plaintext == null) {
            throw new IllegalArgumentException(
                    "Plaintext must be provided");
        }

        byte[] nonce = new byte[NONCE_SIZE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(AUTH_TAG_BITS, nonce));
        cipher.updateAAD(trustedAad);

        // In Java GCM, doFinal returns ciphertext plus auth tag.
        byte[] ciphertext = cipher.doFinal(plaintext);
        return new EncryptedField(
                approvedKeyId, nonce, ciphertext);
    }

    public static byte[] decrypt(
            EncryptedField field,
            String expectedKeyId,
            SecretKey key,
            byte[] trustedAad) throws GeneralSecurityException {

        if (field == null) {
            throw new IllegalArgumentException(
                    "Encrypted field is missing");
        }
        validateKeyAndContext(expectedKeyId, key, trustedAad);

        // Prevent switching to an unrelated key alias from metadata.
        if (!Objects.equals(field.keyId(), expectedKeyId)) {
            throw new SecurityException("Unexpected key id");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(AUTH_TAG_BITS, field.nonce()));
        cipher.updateAAD(trustedAad);

        // Fails authentication when tag, ciphertext or AAD differs.
        return cipher.doFinal(field.ciphertext());
    }

    // Canonical, unambiguous AAD built from verified identifiers.
    public static byte[] aad(String tenantId, String recordId) {
        if (tenantId == null || tenantId.isBlank()
                || recordId == null || recordId.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant and record must be verified");
        }

        byte[] tenant = tenantId.getBytes(StandardCharsets.UTF_8);
        byte[] record = recordId.getBytes(StandardCharsets.UTF_8);

        return ByteBuffer.allocate(8 + tenant.length + record.length)
                .putInt(tenant.length)
                .put(tenant)
                .putInt(record.length)
                .put(record)
                .array();
    }

    private static void validateKeyAndContext(
            String keyId, SecretKey key, byte[] aad) {

        if (keyId == null || keyId.isBlank()
                || key == null
                || !"AES".equalsIgnoreCase(key.getAlgorithm())
                || aad == null || aad.length == 0) {
            throw new IllegalArgumentException(
                    "Invalid key or trusted context");
        }
    }
}
~~~

### 16.2. What the code does and does not prove

**Illustrated:**
- Using an AEAD API with AES-GCM.
- Generating a random nonce per encryption.
- Returning no plaintext when the authentication tag is invalid.
- Binding AAD to tenant and record using canonical length-prefixed encoding.
- Rejecting key identifiers other than `expectedKeyId`.
- Avoiding hardcoded keys in the demo.

**Not yet proven:**
- That keys are protected inside KMS/HSM or non-exportable.
- That KMS IAM genuinely blocks unauthorized services from decrypting.
- That nonces never collide in distributed/high-volume systems; **random nonces must be evaluated against data volume, algorithm limits, key lifetimes, and risk**.
- Encryption at rest of databases/backups and API TLS.
- That callers are authenticated/authorized; `tenantId`/`recordId` must originate from trusted sources.
- Complete ciphertext versioning/migration; the demo record has `keyId` only, lacking an explicit envelope version.
- Anti-replay: an attacker can replay an old ciphertext that still authenticates unless sequence/anti-replay rules exist.
- That logs/memory do not expose plaintext post-decryption.
- That demo keys are stored/issued/rotated/backed up per policy.

**Note:** Java arrays are mutable; the code clones byte arrays in constructors/accessors to prevent unintended mutations via the record. Production requires proper memory handling, concurrency, provider behavior, and resource lifecycles rather than treating array cloning as a secret-zeroization mechanism.

### 16.3. JUnit 5 tests for acceptance criteria

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.charset.StandardCharsets;
import javax.crypto.AEADBadTagException;
import javax.crypto.SecretKey;
import org.junit.jupiter.api.Test;

class AeadFieldCipherTest {

    private static byte[] bytes(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void roundTripWithinVerifiedRecordContext() throws Exception {
        SecretKey key = AeadFieldCipher.newDemoKey();
        byte[] aad = AeadFieldCipher.aad("tenant-A", "exam-42");

        EncryptedField sealed = AeadFieldCipher.encrypt(
                "exam-key-v3", key, bytes("answer-99"), aad);

        assertArrayEquals(bytes("answer-99"),
                AeadFieldCipher.decrypt(
                        sealed, "exam-key-v3", key, aad));
    }

    @Test
    void rejectsWrongTenantOrRecordContext() throws Exception {
        SecretKey key = AeadFieldCipher.newDemoKey();
        EncryptedField sealed = AeadFieldCipher.encrypt(
                "exam-key-v3", key, bytes("answer-99"),
                AeadFieldCipher.aad("tenant-A", "exam-42"));

        assertThrows(AEADBadTagException.class,
                () -> AeadFieldCipher.decrypt(
                        sealed, "exam-key-v3", key,
                        AeadFieldCipher.aad("tenant-B", "exam-42")));

        assertThrows(AEADBadTagException.class,
                () -> AeadFieldCipher.decrypt(
                        sealed, "exam-key-v3", key,
                        AeadFieldCipher.aad("tenant-A", "exam-43")));
    }

    @Test
    void rejectsTamperedCiphertext() throws Exception {
        SecretKey key = AeadFieldCipher.newDemoKey();
        byte[] aad = AeadFieldCipher.aad("tenant-A", "exam-42");
        EncryptedField sealed = AeadFieldCipher.encrypt(
                "exam-key-v3", key, bytes("answer-99"), aad);

        byte[] modified = sealed.ciphertext();
        modified[0] ^= 0x01;
        EncryptedField tampered = new EncryptedField(
                sealed.keyId(), sealed.nonce(), modified);

        assertThrows(AEADBadTagException.class,
                () -> AeadFieldCipher.decrypt(
                        tampered, "exam-key-v3", key, aad));
    }

    @Test
    void rejectsWrongKey() throws Exception {
        SecretKey key1 = AeadFieldCipher.newDemoKey();
        SecretKey key2 = AeadFieldCipher.newDemoKey();
        byte[] aad = AeadFieldCipher.aad("tenant-A", "exam-42");
        EncryptedField sealed = AeadFieldCipher.encrypt(
                "exam-key-v3", key1, bytes("answer-99"), aad);

        assertThrows(AEADBadTagException.class,
                () -> AeadFieldCipher.decrypt(
                        sealed, "exam-key-v3", key2, aad));
    }

    @Test
    void rejectsWrongKeyAliasEvenWithSameKey() throws Exception {
        SecretKey key = AeadFieldCipher.newDemoKey();
        byte[] aad = AeadFieldCipher.aad("tenant-A", "exam-42");
        EncryptedField sealed = AeadFieldCipher.encrypt(
                "exam-key-v3", key, bytes("answer-99"), aad);

        assertThrows(SecurityException.class,
                () -> AeadFieldCipher.decrypt(
                        sealed, "other-key", key, aad));
    }

    @Test
    void rejectsMissingTrustedAad() throws Exception {
        SecretKey key = AeadFieldCipher.newDemoKey();

        assertThrows(IllegalArgumentException.class,
                () -> AeadFieldCipher.encrypt(
                        "exam-key-v3", key, bytes("x"), null));
    }

    @Test
    void rejectsMalformedEnvelope() {
        assertThrows(IllegalArgumentException.class,
                () -> new EncryptedField("key", new byte[4], new byte[32]));
    }
}
~~~

### 16.4. Testing outside the cryptographic unit

The unit tests above must be supplemented by:

- **KMS/IAM integration:** approved services decrypt successfully; other services, other tenants, and expired roles are denied.
- **Persistence:** only ciphertext appears in DB/object logs; in-scope backups/replicas are protected.
- **TLS:** invalid certificates/hostnames are rejected with no plaintext fallback.
- **Rotation:** old-key-version records remain readable per policy; new writes use new keys; disable/destroy plans exist.
- **Recovery:** restore encrypted backups with authorized key recovery and measure actual RTO/RPO.
- **Misuse:** key aliases cannot be chosen from requests, ciphertexts cannot be swapped across tenants/records, and no direct plaintext exports occur outside policy.
- **Failure:** KMS timeouts, revoked keys, unknown envelopes, and invalid tags never return success or unauthenticated plaintext.
- **Audit:** key operations/authorization decisions are logged per minimal schema without containing keys/plaintext/unnecessary PII.

Never run destructive key rotation/deletion/firmware tests in production without authorization and a runbook.

## 17. YAML requirements dossier template

A requirements document can capture **normative behavior, rationale, acceptance criteria, and traceability**, while actual algorithms/parameters reference a versioned crypto standard.

~~~yaml
requirements_set:
  id: "CRYPTO-REQ-LEARNING-005"
  module: "SECURITY_SECURITY_ASSURANCE"
  chapter: "Security requirements"
  topic: "Encryption requirements"
  version: "1.0"
  environment: "production"
  owner: "<security-architect-and-data-owner>"
  crypto_policy:
    policy_id: "<approved-crypto-standard-id>"
    version: "<approved-version>"
  scope:
    system: "multi-tenant-learning-platform"
    assets:
      - "learner-pii"
      - "exam-results"
      - "exports"
      - "backups"
    data_states: ["at-rest", "in-transit", "in-use"]
    access_paths: ["web", "api", "batch-export", "backup-dr"]
  requirements:
    - id: "REQ-CRYPTO-REST-01"
      objective: "Confidentiality of sensitive data copies"
      statement: >
        All Confidential and Restricted data in primary storage,
        replicas, exports and backups must use approved encryption.
      owner: "<storage-data-owner>"
      risk_refs: ["RISK-CRYPTO-01"]
      controls: ["CTRL-CRYPTO-01"]
      acceptance:
        - "New objects use approved encryption and key policy"
        - "Runtime config and replication paths comply"
        - "Unauthorized key use is denied"
      tests: ["TEST-CRYPTO-01", "TEST-CRYPTO-04"]
      evidence_refs: ["<runtime-storage-snapshot>", "<kms-negative-test>"]
    - id: "REQ-CRYPTO-TRANSIT-01"
      objective: "Confidentiality and integrity in transit"
      statement: >
        Sensitive connections across documented trust boundaries
        must use approved TLS and verified peer identities.
      owner: "<network-platform-owner>"
      risk_refs: ["RISK-CRYPTO-02"]
      controls: ["CTRL-CRYPTO-02"]
      acceptance:
        - "Invalid certificate or hostname is rejected"
        - "No plaintext fallback on sensitive paths"
      tests: ["TEST-CRYPTO-06", "TEST-CRYPTO-07"]
      evidence_refs: ["<tls-config>", "<negative-certificate-test>"]
    - id: "REQ-CRYPTO-APP-01"
      objective: "Application-layer confidentiality and integrity"
      statement: >
        Exam result fields are protected by approved AEAD encryption
        with resource/tenant context and controlled key usage.
      owner: "<application-owner>"
      controls: ["CTRL-CRYPTO-03"]
      acceptance:
        - "Tampered ciphertext, tag or AAD is rejected"
        - "Wrong tenant/record context does not decrypt"
        - "Key version is validated by approved registry"
      tests: ["TEST-CRYPTO-11", "TEST-CRYPTO-13"]
      evidence_refs: ["<app-integration-tests>", "<key-registry-review>"]
    - id: "REQ-KEY-05"
      objective: "Safe cryptographic key lifecycle"
      statement: >
        Keys have approved rotation and recovery procedures,
        with evidence of old-key handling and access restrictions.
      owner: "<key-management-owner>"
      controls: ["CTRL-CRYPTO-04"]
      acceptance:
        - "New encrypt operations use approved current key"
        - "Old keys are disabled or retained only as authorized"
        - "Restore exercise meets approved recovery criteria"
      tests: ["TEST-CRYPTO-19", "TEST-CRYPTO-20"]
      evidence_refs: ["<rotation-report>", "<restore-report>"]
  assessment:
    release: "<release-id>"
    tested_at: "<ISO-8601>"
    status: "INCONCLUSIVE"
    limitations:
      - "Legacy export path is not yet assessed"
  exception_management:
    approver: "<authorized-risk-owner>"
    required_fields: ["scope", "rationale", "controls", "expiry"]
  reassessment_triggers:
    - "New data state, access path, tenant or export workflow"
    - "Key compromise, certificate or algorithm policy change"
    - "New storage, KMS, library, provider or DR architecture"
~~~

This YAML is an **educational data template, not runnable configuration for a specific product**. Real adoption requires schemas, validation, and version/approval workflows. Never store raw keys, secrets, credentials, or plaintext PII in requirements/evidence records.

## 18. Requirements-to-controls traceability matrix

Transparent mapping identifies which requirements lack controls or full assessment.

| Risk / threat | Requirement | Suggested control | Evaluation method | Evidence |
|---|---|---|---|---|
| **RISK-CRYPTO-01:** PII copy stolen | REQ-CRYPTO-REST-01 | CTRL-CRYPTO-01: storage encryption + KMS | Runtime config/object/backup review | Resource inventory, key policy, scan |
| **RISK-CRYPTO-02:** traffic sniffed/tampered | REQ-CRYPTO-TRANSIT-01/02 | CTRL-CRYPTO-02: verified TLS/mTLS | Invalid-cert, plaintext-fallback tests | TLS config, PEP/service traces |
| **RISK-CRYPTO-03:** ciphertext tampered | REQ-CRYPTO-APP-01 | CTRL-CRYPTO-03: AEAD with trusted AAD | Tampered tag/ciphertext/AAD tests | Unit/integration reports |
| **RISK-CRYPTO-04:** key leaked from artifact | REQ-KEY-04 | CTRL-CRYPTO-04: approved key custody | Secrets scan, runtime key review | KMS/HSM config, CI result |
| **RISK-CRYPTO-05:** over-privileged decryption | REQ-KEY-03 | CTRL-CRYPTO-05: least-privilege KMS policies | Wrong-client/tenant/decrypt test | IAM diff, negative test, audit |
| **RISK-CRYPTO-06:** unrecoverable after key loss | REQ-KEY-06 | CTRL-CRYPTO-06: backup/restore/DR | Restore exercise, key recovery test | DR report, actual RTO/RPO |
| **RISK-CRYPTO-07:** weak legacy algorithm | Crypto-agility requirement | CTRL-CRYPTO-07: allowlist/inventory/migration | Unsupported algorithm rejection | Policy version, inventory, CI checks |
| **RISK-CRYPTO-08:** nonce reused | AEAD nonce requirement | CTRL-CRYPTO-08: nonce strategy + lifetime | Load/concurrency/restart analysis | Design proof, negative tests, usage metrics |
| **RISK-CRYPTO-09:** easily brute-forced passwords | Password hashing requirement | CTRL-CRYPTO-09: approved password hashing | Config/schema review, migrated hash tests | Auth design, regression evidence |
| **RISK-CRYPTO-10:** signing wrong business payload | Signature authorization requirement | CTRL-CRYPTO-10: signing policy/approval | Wrong-purpose/payload tests | Approval trace, signature logs |
| **RISK-CRYPTO-11:** plaintext from logs/exports | Data-copy requirement | CTRL-CRYPTO-11: minimization/secure export/logging | Synthetic secret, data-flow tests | Log sample, DLP/export review |
| **RISK-CRYPTO-12:** ineffective key revocation | REQ-KEY-05/07 | CTRL-CRYPTO-12: key lifecycle and deny | Old-key access/revoke/restore tests | Key state, KMS logs, retest |

IDs in this table are **lesson examples**, not external standard identifiers. Real traceability must link to the risk register, security control catalog, threat model, and approved requirement versions.

### 18.1. Checking coverage bidirectionally

**Forward traceability:** every major risk has at least one requirement; every requirement has controls, tests, and evidence.

**Backward traceability:** every control and test has a sound objective/risk; avoid enabling controls merely because a product offers a toggle.

Warning signs:
- Requirement lacks an owner.
- Requirement marked "implemented" without evidence.
- Control has happy-path tests yet lacks negative tests.
- Tests verify staging configs while conclusions claim production.
- Evidence lacks timestamps/versions/resources.
- Expired exceptions remain in use.
- Findings closed without retesting effective operation.

## 19. Cryptographic requirement test matrix

To reach an evidence-backed conclusion, at least **positive, negative, integration, failure-path, and operational testing** within scope is needed.

| Test ID | Scenario | Expected | Evidence |
|---|---|---|---|
| **TEST-CRYPTO-01** | Create new sensitive object in production bucket | Encryption and key ID match baseline | Runtime object metadata |
| **TEST-CRYPTO-02** | Create resource/storage with encryption disabled | IaC/admission/runtime policy blocks or flags finding per criteria | Policy-as-code, runtime scan |
| **TEST-CRYPTO-03** | Backup/replica to DR region | Encryption/key policy accurate with valid restore path | Backup/replication evidence |
| **TEST-CRYPTO-04** | Workload without decrypt grant calls KMS key | DENY | IAM/KMS negative test |
| **TEST-CRYPTO-05** | Storage principal reads out-of-scope object | DENY per data authorization; encryption does not replace permissions | Negative access test |
| **TEST-CRYPTO-06** | TLS client encounters untrusted certificate | Reject connection | TLS integration log |
| **TEST-CRYPTO-07** | Certificate hostname mismatches | Reject, never disable verification | Negative TLS test |
| **TEST-CRYPTO-08** | Backend TLS connection disabled | Block/alert per policy, do not inspect edge alone | Service mesh/DB config test |
| **TEST-CRYPTO-09** | Certificate expired or version rotated | Rotation succeeds; expired cert rejected | Cert lifecycle test |
| **TEST-CRYPTO-10** | Offered weak/unsupported TLS protocol | Reject | Protocol negotiation test |
| **TEST-CRYPTO-11** | AEAD encrypt/decrypt with valid key, AAD | Round-trip succeeds | Java unit test |
| **TEST-CRYPTO-12** | Modify ciphertext or authentication tag | Authentication fails, no plaintext returned | Tamper negative test |
| **TEST-CRYPTO-13** | Modify tenant/record AAD | Cannot decrypt | Context-binding test |
| **TEST-CRYPTO-14** | Use wrong key/key ID/version | Reject, never try out-of-policy fallback keys | Key-selection test |
| **TEST-CRYPTO-15** | Nonce/IV generation under parallel load | Obeys uniqueness strategy and operational bounds | Design review, stress analysis |
| **TEST-CRYPTO-16** | Replay old ciphertext/message | Protocol prevents or detects per anti-replay requirement | Sequence/idempotency test |
| **TEST-CRYPTO-17** | New password created | Stores only approved password hash/parameters | Auth storage/config tests |
| **TEST-CRYPTO-18** | Logs receive token, key, raw PII | Not stored or redacted per schema | Synthetic secret/log test |
| **TEST-CRYPTO-19** | Rotate to new key version | New writes use new key, historical reads follow policy | Rotation integration evidence |
| **TEST-CRYPTO-20** | Restore encrypted backup with key custody | Read/recover successfully within RTO/RPO | DR exercise report |
| **TEST-CRYPTO-21** | Workload attempts decrypt with revoked key | Denied per lifecycle semantics | KMS negative test |
| **TEST-CRYPTO-22** | KMS outage/timeout | Fail-safe; no hardcoded keys or plaintext | Fault-injection report |
| **TEST-CRYPTO-23** | TLS trust store missing/altered | Reject or controlled failure | Boot/runtime config test |
| **TEST-CRYPTO-24** | App producer sends data via queue/logging | Copies comply with data-state policy | Data flow integration |
| **TEST-CRYPTO-25** | Public/legacy export uses different key/ACL | No policy bypass or covered by approved exception | Direct-path negative test |
| **TEST-CRYPTO-26** | Add new tenant or new region | Does not inherit broad keys/permissions outside baseline | Provisioning/tenant-isolation test |
| **TEST-CRYPTO-27** | Admin alters KMS policy/algorithm selection | Approval/audit/alert per governance | Change-control evidence |
| **TEST-CRYPTO-28** | Delete key while backups or historical data remain | Prevented or risk-approved workflow, avoiding surprise data loss | Destruction/restore procedure test |
| **TEST-CRYPTO-29** | System receives unsupported algorithm/ciphertext version | Reject; never silently downgrade | Version/format negative test |
| **TEST-CRYPTO-30** | CI policy passes yet runtime config drifted | Drift detected and handled | CI-vs-runtime evidence |
| **TEST-CRYPTO-31** | Tenant A user accesses tenant B ciphertext via app | Business authorization + key policy deny | Cross-tenant E2E |
| **TEST-CRYPTO-32** | Sign tampered/wrong-purpose payload | Verifier or signing gateway rejects | Signature + business logic tests |

### 19.1. Bounded and authorized testing

- Use synthetic data, test keys, test partitions, and authorized environments.
- Avoid destroying keys or wiping production data just to "see if restore works".
- Negative TLS tests require valid target environments; never attack third-party systems.
- Backups/restores require runbooks, checkpoints, and approvers.
- Evidence must exclude raw private keys, secrets, or sensitive data.
- Record build/release, policy version, environment, data class, key version, timestamp, expected/actual outcomes, and test owner.
- Where environment restrictions prevent direct experiments, record **limitations and alternative methods** rather than marking PASS.

### 19.2. Acceptance milestones must tie to risk

Certain requirements demand measurable thresholds:
- Time to remediate key policy errors.
- Freshness of access reviews/key inventories.
- Time to handle expiring certificates.
- Time from compromise to effective key revocation.
- Post-restore RTO/RPO.
- Percentage of in-scope resources with verified encryption configurations.

Specific thresholds must originate from **security policy, operational capacity, and risk owners**, rather than copying arbitrary numbers as universal standards.

## 20. Claim – Argument – Evidence for encryption requirements

An assurance claim requires **scope, conditions, and limitations**.

| Component | Example |
|---|---|
| **Claim** | Confidential/Restricted learner record data across in-scope paths and environments of the assessed release is protected by appropriate encryption at rest and in transit, alongside key governance and failure-path testing |
| **Argument** | Inventory/DFD identifies all copies; crypto policy mandates mechanisms; KMS/IAM restricts key usage; TLS verifies peers; app AEAD protects fields; runtime and negative tests support |
| **Evidence: design** | Threat model, data classification, DFD, crypto standard/ADR, requirements set |
| **Evidence: implementation** | IaC + runtime config, JCA provider setup, TLS settings, key registry, and IAM policies |
| **Evidence: tests** | Tamper/AAD/TLS invalid cert, unauthorized KMS use, rotation, restore, outage |
| **Evidence: operations** | KMS/HSM access logs, key lifecycle records, cert monitoring, drift reviews, findings |
| **Assumptions** | Trust anchors, provider cryptographic primitives, and identity sources operate within controlled scope |
| **Limitations** | One legacy export path lacks runtime evidence; one offline backup was not restored during the period |
| **Residual risk** | Compromise of an app holding decrypt permission; exposure in memory/logs on uncovered paths; certificate/key compromise detection lag |
| **Conclusion** | PASS/FAIL/INCONCLUSIVE with owner/risk decision, never claiming absolute security |

### 20.1. Design, implementation, operating, and remediation effectiveness

| Level | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Do requirements and crypto design mitigate the exact risks? | Threat model, requirement-to-control mapping, key hierarchy |
| **Implementation effectiveness** | Were configs/code applied properly on the release and resources? | Runtime storage/TLS/KMS config, negative integration |
| **Operating effectiveness** | During the period, did rotation, certificate renewals, access reviews, restores, and alerts execute properly? | KMS events, change records, DR tests, incident logs |
| **Remediation effectiveness** | Was the discrepancy fixed at runtime without recurring on other paths? | New release/config, retest, population scan, owner sign-off |

A vendor certificate stating a product supports an algorithm does not prove the app uses the right mode or key. One successful encrypt/decrypt call does not prove data at rest or backups are compliant. One node's config snapshot does not prove all replicas or regions adhere to the baseline.

### 20.2. When is an outcome INCONCLUSIVE?

- Incomplete population of data stores/export paths.
- Missing key registry or unclear key owner.
- Unable to verify actual certificate validation behavior.
- Tests ran only in staging while the claim targets production.
- Cannot determine whether caches/logs hold plaintext.
- Restore untested and backup key custody unknown.
- Evidence lacks timestamp or version.
- A material exception lacks an approver/expiry.

**INCONCLUSIVE does not equal FAIL:** it states there is insufficient evidence to conclude. Yet risk owners must still decide whether to restrict rollout or require compensating controls based on impact and obligations.

## 21. Sample finding: TLS only at gateway, backend skips verification

Suppose a project team concluded REQ-CRYPTO-TRANSIT-02 passed because the public URL uses HTTPS. An audit discovers an internal HTTP client configured with a trust-all verifier to connect to an invalid certificate on a downstream service.

| Field | Content |
|---|---|
| **Finding ID** | FND-CRYPTO-005 |
| **Criteria** | REQ-CRYPTO-TRANSIT-02: peer identity on sensitive paths must be verified |
| **Condition** | Service-to-service HTTP client skips certificate chain/hostname checks |
| **Evidence** | Source/config review, negative bad-certificate test, and runtime connection trace |
| **Risk** | An actor able to intercept traffic or control an endpoint can impersonate the service and read/modify data |
| **Root cause to verify** | Test-environment workaround carried into production; review inspected only edge TLS |
| **Owner** | Service owner, platform/security engineering |
| **Immediate action** | Block unverified path or restrict access; assess impacted sessions/data |
| **Remediation** | Remove trust-all, use approved trust store/PKI/mTLS, manage cert lifecycle, test fail-safe |
| **Verification** | Valid certificates connect; bad chain/hostname rejected at runtime; scan all other HTTP clients |
| **Residual risk** | Legacy clients and vendor traffic require assessment per updated DFD |

**Do not close the finding** merely by changing one line of source code. Verify the running binary/release, trust configuration, environment overrides, and that other HTTP clients have no remaining bypasses.

### 21.1. Another finding: unrestricted shared KMS key

A DB backup is encrypted, yet its key is granted to every workload in the cloud account. From an **at-rest encryption** angle it may appear compliant; from an **unauthorized decrypt** requirement angle it fails. Remediation must include IAM policies, key separation, credential lifecycles, and negative authorization tests.

## 22. Auditing security requirements: population, sampling, and evidence

### 22.1. Population is more than a requirements table

To assess completeness, inventory:
- In-scope data classes and datasets.
- Databases, object storage, caches, search, logs, backups, DR replicas.
- Network paths, internal services, external integrations, certificates.
- Encryption keys, key versions, signing keys, KEKs/DEKs.
- Key owners, KMS/HSM partitions, IAM grants, and privileged operators.
- Applications, environments, releases, and legacy deployments.
- Encryption exceptions, key rotation events, KMS incidents.
- Relevant requirements and test results from SDLC/operations.

Sampling only buckets tagged "encrypted" misses new untagged buckets or legacy export paths. **Scope completeness** is a prerequisite before concluding effectiveness.

### 22.2. Bounded sampling

Suppose an auditor selects 20 object stores out of a population of 120 stores holding PII; 3 stores lack key access review evidence. The certain conclusion is **3/20 stores in the sample lacked review evidence**. Do not extrapolate 15% across all stores unless sampling was designed for statistical inference.

Samples should prioritize high risk: PII, signing keys, privilege grants, cross-account backups, public-facing endpoints, large exports, decrypt permissions, and recently altered exceptions.

### 22.3. Evidence quality

| Criterion | Must verify |
|---|---|
| **Relevance** | Does evidence support the exact requirement/asset/property? |
| **Completeness** | Are all paths, resource copies, and keys in the population? |
| **Provenance** | Who/which tool generated it, from which account/resource? |
| **Integrity** | Are config exports, logs, and approvals protected from undetected alteration? |
| **Freshness** | Do snapshots/tests match the assessed release and policy version? |
| **Repeatability** | Are procedures and expected results available to repeat? |
| **Independence** | Did the config author self-approve/certify controls when policy demands independent checks? |
| **Confidentiality** | Does evidence accidentally store plaintext, keys, or secrets? |
| **Traceability** | Connects requirement → control → test → artifact → owner/finding? |

### 22.4. Separating configuration and operational evidence

- **Configuration evidence:** how current policy defines encryption, key use, and TLS.
- **Runtime evidence:** what configuration a resource/connection actually enforces.
- **Test evidence:** whether unauthorized access attempts are rejected.
- **Operational evidence:** how rotation, restores, cert renewals, audit reviews, and responses occurred during the period.

Never substitute an `"encrypted=true"` screenshot for the full assurance case.

## 23. Metrics for cryptographic requirements

| Metric | Question answered | Limitation |
|---|---|---|
| **Encrypted storage coverage** | What share of in-scope resources have verified encryption? | Encryption does not prove key use is restricted |
| **Transit protection coverage** | Which trust-boundary connections use verified TLS? | Edge TLS does not cover backends |
| **KMS/key owner coverage** | Do keys have owners, purposes, and registries? | Metadata does not prove permissions are right |
| **Excess decrypt grants** | How many principals hold decrypt permissions beyond duties? | Requires effective-permission analysis |
| **Certificate risk exposure** | Weak/expired/expiring certificates per policy | Certificate count does not equal TLS quality |
| **Rotation policy compliance** | Which keys rotated per triggers/plans? | Rotation does not mean old keys are destroyed |
| **Restore exercise pass rate** | Can encrypted data be recovered within targets? | One restore does not cover all DR scenarios |
| **Crypto test negative coverage** | How many failure paths were tested? | Test count does not prove completeness |
| **Crypto drift age** | How long do production deviations persist? | Must classify by severity |
| **Unapproved algorithm usage** | Locations using non-allowlisted algorithms | Incomplete inventory skews figures |
| **Key revocation effective latency** | From revocation to operations being denied | Must measure at specific APIs/KMS/sessions |
| **Open cryptographic findings** | Unremediated risks and open duration | Needs impact, not just count |
| **Evidence freshness** | Does evidence reflect current release/scope? | Fresh evidence can still lack source or suitability |

### 23.1. Example of accurate metric interpretation

If 200 identified object stores are in scope, 190 have compliant runtime evidence, 5 lack encryption, and 5 lack collected evidence, report:
- **Verified compliant:** 190/200.
- **Known non-compliant:** 5/200.
- **Unknown/inconclusive:** 5/200.

Do not merge "unknown" into "passing" and do not declare "95% of data is secure": object stores differ in data sensitivity and permissions; numbers reflect **coverage of defined criteria**, not all risks.

## 24. Governance, responsibilities, and approvals

| Role | Responsibility |
|---|---|
| **Business/data owner** | Data classification, purpose, impact of exposure/corruption/loss |
| **Security architect** | Translating risks/objectives into verifiable requirements |
| **Cryptography/key management owner** | Crypto policy, key custody, algorithms, rotation, and backups |
| **Application owner** | Implementing app encryption, TLS validation, error handling, authorization |
| **Platform/cloud owner** | Storage/DB/network encryption, IAM/KMS config, CI/IaC policy |
| **Identity/IAM owner** | Workload identities, authorized key operations, privileged access |
| **Backup/DR owner** | Encrypted backups, key recovery, and restore exercises |
| **QA/security tester** | Positive/negative/failure tests, regression, and test evidence |
| **Privacy/legal/compliance** | Data/industry/national obligations and limitations |
| **Auditor/assessor** | Independent assessment of control design/implementation/operations |
| **Risk owner** | Accepting residual risks/exceptions per authority |

### 24.1. Required RACI for key lifecycle

One person should not unilaterally create root/signing keys, grant all decrypt permissions, edit audit logs, and approve that same action when policy requires SoD. For sensitive keys, consider:
- Independent approval.
- Dual control/M-of-N quorum when needed.
- Privileged access management.
- Key ceremony/witness evidence.
- Separate audit review.
- Time-limited, scoped, post-reviewed break-glass.

Do not mandate quorums for every ephemeral session key without risk rationale; controls must balance practicality and assurance.

## 25. Requirements in SDLC and continuous assurance

A cryptographic requirement must persist across architecture, code, deployment, and operations.

| Phase | Activities | Evidence |
|---|---|---|
| **Discovery** | Data inventory, classification, use cases, stakeholders | Inventory/DFD |
| **Risk assessment** | Leak, tamper, key misuse, crypto failure threats | Risk register, STRIDE |
| **Requirement design** | Normative statements, acceptance criteria, crypto policy | Approved requirement set |
| **Architecture** | Layer choice, key hierarchy, TLS/PKI, trust boundaries, DR | ADR, diagrams, policy mapping |
| **Development** | Proper JCA/providers, AEAD, secrets handling, business authz | Code review, static checks |
| **CI/CD** | Policy-as-code, crypto dependency review, test suite | Pipeline results, PR approvals |
| **Pre-production** | KMS/TLS/backup integration and failure-path tests | Reports, logs, evidence IDs |
| **Release** | Production config, key/cert refs, no insecure fallbacks, exceptions | Release gate, runtime snapshot |
| **Operations** | Monitor key operations, cert expiry, drift, access reviews | KMS/HSM logs, alerts, tickets |
| **Rotation/incident** | Handle compromises, revocations, migrations, key recovery | Incident timeline, rotation/restore tests |
| **Decommission** | Dispose data, key copies/backups, certificate retirement | Key destruction/retention evidence |
| **Reassessment** | When risks, standards, algorithms, architecture, or data scope change | Updated mapping, decisions, retests |

### 25.1. Triggers requiring reassessment

- Adding tenants, data classes, or data recipients.
- Changing databases, storage, cloud accounts, or regions/replication.
- Splitting monoliths into microservices or adding public APIs.
- Changing KMS/HSM, key custody, key hierarchy, or IAM policies.
- Changing crypto providers/libraries/JDK or TLS termination.
- Security advisories or deprecated algorithms.
- Suspected key/certificate compromise, loss of admin control, or incidents.
- Changing backup/DR, retention, or deletion/crypto-erasure policies.
- Adding exports, analytics, search, caches, or mobile offline storage.
- Audit findings, KMS outages, failed restore tests, or runtime drift.
- Changes to policies, customer requirements, contracts, or applicable regulations.

### 25.2. Continuous feedback loop

~~~mermaid
flowchart TD
    A["Data / threat / architecture change"] --> B["Reassess risk and security objective"]
    B --> C["Update measurable crypto requirement"]
    C --> D["Approve controls, key design and exceptions"]
    D --> E["Implement and verify via tests"]
    E --> F["Capture runtime and operational evidence"]
    F --> G{"Claim supported?"}
    G -- "Yes within scope" --> H["Operate and monitor"]
    G -- "No / inconclusive" --> I["Finding, owner and remediation"]
    I --> J["Deploy fixes and retest"]
    J --> F
    H --> A
~~~

## 26. Common misconceptions

| Misconception | Why insufficient | Accurate understanding |
|---|---|---|
| "Using AES-256 makes data safe." | Mode, nonce, key custody, and plaintext paths may be flawed | Requirements must check cipher config and the entire data flow |
| "Enabling TDE stops admins from reading data." | Database decrypts to serve queries | Define threat boundaries and decryption rights |
| "HTTPS at CDN means every hop is secure." | TLS may terminate before reaching backend | Verify every trust boundary |
| "TLS needs no hostname check if the channel is encrypted." | Skipping peer verification enables MITM | Verify chain/identity and fail-safe |
| "Hashing passwords with SHA-256 is enough." | Fast hashes are unsuitable for password storage | Use dedicated password hashing mechanisms |
| "Using a hash prevents data tampering." | Attackers can recompute hashes lacking secrets/trust | Use MAC/signature/AEAD per goal |
| "AES-GCM encryption always blocks replays." | Old ciphertexts can still authenticate | Add sequence/nonce protocol/idempotency per use case |
| "Nonces are secrets and cannot be stored with ciphertext." | Nonces usually need uniqueness, not secrecy | Protect keys and nonce uniqueness strategy |
| "Rotating KEK rotated all the data." | DEKs/ciphertexts may remain unchanged | Distinguish rewrapping from re-encryption |
| "With an HSM, apps cannot abuse keys." | Apps may invoke granted operations beyond intent | Enforce key-use authorization and signing/decrypt policies |
| "Backed-up data is encrypted, so restore will work." | Keys/quorums/providers may be lost or versions mismatched | Run restore exercises and verify key custody |
| "Encryption at rest protects data in memory." | Apps decrypt data to process it | Use runtime/memory/process controls |
| "Non-exportable keys mean no copies exist." | Backups/wrapped copies and policies may differ | Review full key topology |
| "One `encrypted=true` checkbox suffices for audit." | Hides key use, scope, paths, and runtime evidence | Use CAE and multi-source tests |
| "Sharing one key across tenants simplifies without affecting risk." | Blast radius and isolation risks may rise | Choose key granularity by threat model |
| "Everything should encrypt with the same algorithm." | Passwords, signatures, MACs, and AEAD serve different goals | Pick primitives for the property protected |
| "No decryption errors means integrity is good." | May be using an unauthenticated mode | Test tampering/AAD/tags and policy |
| "Validated algorithm means the system is compliant." | Validation covers specific modules/firmware/modes | Operational controls, IAM, and app evidence remain essential |
| "Deleting a key deletes all data." | Backups/replicas/old key copies may persist | Scope and verify destruction/crypto-erasure |
| "On KMS outage, fall back to plaintext to stay online." | Defeats the security objective | Use intentional, approved degraded modes |
| "Periodic key rotation is enough." | Compromises, policy changes, revocations, and recovery also matter | Govern key lifecycles by both time and events |
| "Passing encrypt/decrypt unit tests satisfies the requirement." | Misses storage/TLS/authorization/DR | Separate unit, integration, runtime, and operating evidence |

## 27. Case exercise: specifying encryption requirements for a multi-tenant SaaS

A cloud-hosted enterprise learning platform processes:

- Learner profiles and training histories.
- Exam results and sensitive feedback data.
- Public and restricted course materials.
- JWT/access tokens.
- Administrator-requested exports.
- Analytics, search, caches, logs, and backups/DR.

An initial audit finds:

1. Database enables TDE, yet export jobs generate plaintext CSV files.
2. One region's backups lack verified encryption key ownership.
3. Gateway uses TLS, yet an internal service disables hostname verification.
4. One app service holds decrypt permissions for all tenants.
5. JWT signing key is stored in CI variables readable by many pipelines.
6. A developer calls AES-GCM with a nonce reused from a counter that resets on every restart.
7. Passwords are stored with SHA-256 lacking password-specific work factors.
8. A KMS outage caused a batch job to switch to a hardcoded key.
9. The security assurance report contains only an `"encrypted=true"` screenshot.
10. Restoring encrypted data after rotating the KEK has never been tested.

**Tasks:**

1. Classify assets and draw a DFD covering both sources and derived copies.
2. Identify at least **eight threat scenarios**, distinguishing confidentiality, integrity, authenticity, availability, and key misuse.
3. Write at least **ten verifiable requirements**: REST, TRANSIT, APP, KEY, TENANT, PASSWORD, SIGNING, BACKUP/DR.
4. Ensure each requirement specifies **scope, normative behavior, failure behavior, owner, acceptance, and tests/evidence**.
5. Select an **envelope encryption** scheme and explain key granularity choices.
6. Design a plan to fix nonce lifecycles, validate AAD/AEAD, and handle decryption failures.
7. Write negative tests for wrong keys, wrong tenants, bad certificates, KMS access denied, KMS outages, and plaintext fallbacks.
8. Plan rotation of signing keys and KEKs/DEKs plus verification of historical data/signatures.
9. Draft a bounded **Claim–Argument–Evidence**; explain why the encryption screenshot is insufficient.
10. Propose findings, owners, deadlines, remediation, deployment-linked retests, and residual risk.

**Reference hints:** the issue goes beyond enabling TDE; verify exports, backups, key custody, permissions, TLS peer validation, and password hashing. AES-GCM nonce reuse is a severe flaw requiring impact-scoped remediation. Hardcoded fallbacks violate fail-safe requirements. Cases with unclear key access or untested restores must be recorded as **INCONCLUSIVE or corresponding findings**, never marked PASS.

## 28. Checklist for evaluating encryption requirements

- [ ] **Risk-based scope:** assets, classifications, data states, and all copies/paths are identified.
- [ ] **Threat model:** disclosure, tampering, replay, misuse, key loss, and outage risks are described.
- [ ] **Objectives:** confidentiality, integrity, authenticity, availability, and privacy are distinguished.
- [ ] **Requirement IDs:** each requirement has an ID, owner, version, and risk reference.
- [ ] **Normative statement:** clear mandatory/prohibited behaviors, not just algorithm names.
- [ ] **Acceptance criteria:** measurable or observable pass/fail conditions.
- [ ] **Algorithm policy:** algorithms, key sizes, modes, and parameters reference an approved crypto standard.
- [ ] **At rest:** DBs, volumes, objects, caches, search, exports, backups, and replicas are appropriately scoped.
- [ ] **In transit:** TLS across all sensitive trust boundaries, not only the public edge.
- [ ] **Peer verification:** certificate chain/hostname/service identity and fail-safe behaviors are verified.
- [ ] **In use:** plaintext memory, process boundaries, logging, and export paths have supplemental controls.
- [ ] **AEAD:** mode/tag, nonce strategy, uniqueness, AAD, and format versioning are defined.
- [ ] **Anti-replay:** where business needs dictate, protocols have sequence/freshness/idempotency independent of AEAD.
- [ ] **Password storage:** dedicated password hashing scheme, salts, work factors, migration, and recovery.
- [ ] **MAC/signature:** suitable primitives; key custody, verification, and workflow authorization separated.
- [ ] **Key registry:** owner, purpose, scope, allowed operations, activation, rotation, and expiry managed.
- [ ] **Key custody:** no hardcoded/exposed key material in repos/images/logs; KMS/HSM suited to risk.
- [ ] **Least privilege:** workloads/operators hold encrypt/decrypt/sign/unwrap rights strictly per duty.
- [ ] **Multi-tenant:** tenant/key boundaries and resource authorization tested across API/DB/KMS.
- [ ] **KEK/DEK:** key hierarchy, rewrapping/re-encryption, and rotation impacts understood.
- [ ] **Backup/DR:** key copies, custodians, recovery procedures, restores, and RTO/RPO evaluated.
- [ ] **Revocation/destruction:** old keys and encrypted copies handled per policy/retention.
- [ ] **Crypto-agility:** algorithm/key format versions, migrations, and legacy exceptions planned.
- [ ] **Failure paths:** missing keys, wrong tags, invalid certs, unsupported versions, and KMS outages do not fail open.
- [ ] **CI/CD:** code/config/IaC scans catch insecure modes, hardcoded secrets, and permissive key policies.
- [ ] **Runtime:** actual configs reconciled against baseline/crypto policy on the exact release/environment.
- [ ] **Testing:** positive, negative, integration, lifecycle, failure-injection, and DR evidence present.
- [ ] **Traceability:** risk → requirement → control → test → evidence → finding linked.
- [ ] **Evidence quality:** provenance, completeness, integrity, freshness, and limitations checked.
- [ ] **Audit:** key/cert/config changes, authorized operations, and policy exceptions logged and reviewed.
- [ ] **Governance:** SoD, approvers, key owners, resource owners, and risk decisions clear.
- [ ] **Metrics:** denominators/scopes clear; compliant, non-compliant, and unknown separated.
- [ ] **Remediation:** findings have root causes, severities, owners, deadlines, and runtime retests.
- [ ] **Reassessment:** new data paths, keys, tenants, algorithms, providers, incidents, or standard changes trigger reviews.
- [ ] **Assurance conclusion:** conclude only within evidenced scope/period; never extrapolate to "data is completely secure".

**Remember:** An encryption requirement is a **provable security specification**, not a slogan like "use AES, HTTPS, and KMS." In **SECURITY_SECURITY_ASSURANCE**, quality requirements must clarify **targets and risk scenarios, properties to protect, data and transit scopes, policy-compliant configs/algorithms, key lifecycles, failures and exceptions, testing methods, and operational evidence**. Only when the **risk → requirement → design/control → test/evidence → finding/remediation → reassessment** chain is maintained for the exact version and environment does an organization have grounds to conclude cryptographic objectives are met within the assessed scope.
