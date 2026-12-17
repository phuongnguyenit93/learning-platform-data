# Default Encryption and Data Protection

## 1. Why Protect Data Right from Initial Configuration?

In a system designed with **Security by design**, data must be protected from collection, transmission across components, processing, storage, backup, and sharing all the way to deletion. If a newly provisioned API allows unencrypted connections, a new bucket defaults to public, or a service automatically logs full customer details, fixing it after deployment may not recover already leaked data.

**Default encryption and data protection** means initial system configuration must uphold safety conditions aligned with the sensitivity and purpose of the data. A typical configuration will:

- **Encrypt data in transit** across trust boundaries, properly authenticate the peer, and reject connections failing policy.
- **Encrypt data at rest** where appropriate—including databases, object storage, snapshots, and backups—protecting encryption keys independently of data storage.
- **Restrict access by default**: only authorized identities can read, modify, export, or delete required data.
- **Collect and retain minimally**, avoiding sensitive data in logs, URLs, error messages, or temporary files unless necessary.
- **Fail securely**: errors fetching keys, verifying identity, or checking integrity never return raw data or skip protection steps.
- **Be verifiable** via config inspection, valid-flow tests, unauthorized-access tests, failure tests, and operational observability.

Encryption is **only one defense layer**. Data encrypted on disk still leaks if the API lets callers read across tenants. TLS protects the wire yet does not stop a compromised application from returning unauthorized content. Data protection must therefore combine **confidentiality**, **integrity**, **availability**, auditability, and least privilege.

### 1.1. Distinguishing Goals, Mechanisms, and Evidence

| Level | Example for Student Profile Data |
| --- | --- |
| **Security objective** | No one besides the student or authorized staff can read the profile; unauthorized edits must be prevented and traceable. |
| **Protective mechanism** | TLS on connections, per-object authorization in API, storage encryption, keys in KMS, access logs. |
| **Evidence** | Cross-account access tests blocked; encryption config verified; bad certificates rejected; service accounts lacking decrypt rights fail. |

You cannot conclude "data is safe" simply because `encryption: true` is toggled on. Inspect the specific data, where it appears, who holds decrypt privileges, and live access paths.

## 2. Map Trust Boundaries and Classify Data Before Choosing Settings

An appropriate default policy starts with a **data-flow map**. Consider a learning platform with browsers, an API, a score service, a database, object storage for submissions, a logging platform, and a notification provider:

```mermaid
flowchart LR
    U["Student browser"]
    G["API Gateway"]
    S["Score Service"]
    D[("Score Database")]
    O[("Object Storage")]
    L[("Audit / Monitoring")]
    N["Notification Provider"]
    K["Key Management"]

    U -->|"HTTPS"| G
    G -->|"TLS + service auth"| S
    S -->|"Protected connection"| D
    S -->|"Authorized access"| O
    S -->|"Filtered logs"| L
    S -->|"Minimal data"| N
    S -.->|"Key usage permission"| K
```

Arrows depict **information flows and verification points**, not implicit access rights. Every crossing—from Internet to service, service to data store, internal network to partner, or production to analytics—requires evaluating a trust boundary.

Classify at least by **sensitivity, processing need, and impact if leaked or altered**. An illustrative classification:

| Data Class | Example | Default Objective |
| --- | --- | --- |
| **Intentionally public** | Approved published course descriptions | Ensure integrity and publishing authenticity; avoid leaking unpublished items. |
| **Internal** | Non-secret business config, operational docs | Read limited to authorized teams/services; encrypt transit and storage per policy. |
| **Personal / sensitive** | Profiles, phone numbers, grades, payment references | Limit purpose and access scope; encrypt, control exports, minimize retention. |
| **Auth secrets / keys** | API keys, passwords, signing keys, access tokens | Dedicated secret/key management, least privilege, never logged or committed to code. |
| **Recovery data** | Backups, snapshots, data exports | Protected on par with source; verify keys, read permissions, retention, and restore capability. |

Classification goes beyond field names: aggregated datasets can still reveal personal details if granular enough; metadata such as email, IDs, URLs, or timestamps can also be sensitive depending on context. Design documents should specify the **data owner**, environment, recipients, retention period, sharing scope, and processing rationale.

### 2.1. Tracking the Data Lifecycle

```mermaid
flowchart LR
    C["Collection"] --> T["Transit"]
    T --> P["Processing"]
    P --> S["Storage"]
    S --> B["Backup / Sharing"]
    B --> E["Expiration / Deletion"]
    P --> E
```

At every stage, ask: *who accesses it, in what form does the data appear, where are protections enforced, and what happens on error?* For instance, data encrypted in the database can still appear in plaintext inside application memory, query logs, CSV exports, crash dumps, or emails.

## 3. Default Encryption for Data in Transit

### 3.1. HTTPS/TLS Is a Baseline Requirement, Not a Convenience Option

Paths carrying data needing protection should use TLS for **channel confidentiality and integrity**, while authenticating the server via proper certificates. Practical defaults include:

1. Use **HTTPS** between browsers, apps, and public APIs. Avoid serving sensitive data over plain HTTP; configure safe redirects where needed.
2. Prefer **TLS 1.3**; if TLS 1.2 remains needed for compatibility, restrict configuration to strong algorithms and cipher suites vetted by policy. Never invent custom encryption protocols.
3. **Validate certificates, hostnames, expiration, and trust chains**. Never disable certificate verification merely to "make connections work" in operational environments.
4. Consider **mTLS** between services or partners when mutual authentication is needed; it acts as an extra layer and does not replace resource-level authorization.
5. Avoid passing access tokens, secret keys, or sensitive data in query strings because URLs surface in browser history, logs, and analytics tools.
6. Enforce appropriate policies for redirects, cookies, and embedded content; set **Secure**, **HttpOnly**, and appropriate **SameSite** attributes on session cookies.

**HSTS** helps browsers maintain HTTPS for eligible domains once received; roll it out carefully because misconfiguration impacts reachability. For mobile apps and service clients, test server certificate verification directly instead of relying merely on an `https://` prefix.

### 3.2. Do Not Ignore Internal Connections

Inside a container cluster, traffic across APIs, workers, queues, databases, and monitoring still crosses trust boundaries. "Same VPC" or "same namespace" does not make connections inherently safe.

Questions to answer:

- Does the gateway terminate TLS at the edge? How is the hop from Gateway to API protected?
- Do services properly verify the database/queue/partner, or do they skip certificate checks?
- Which proxies, service meshes, or load balancers carry the traffic? Which segments are encrypted, and where does plaintext appear?
- If a certificate expires, handshake fails, or peer is invalid, does the service **refuse the connection** and alert properly?

**Critical negative test:** clients must reject forged, mismatched-hostname, expired, or untrusted-chain certificates. `curl -k` or `verify=false` are strictly local diagnostic bypasses and must never become product defaults.

## 4. Default Encryption at Rest

Encryption at rest protects data when disks, snapshots, files, or replicas are accessed outside authorized channels within the threat model. Coverage must span both **primary data and all copies**.

| Where Data Resides | Defaults to Review | Limitations to Understand |
| --- | --- | --- |
| **Disks/volumes** | Encrypt volumes and snapshots; restrict volume operations | Apps or accounts permitted to read the mounted filesystem still read plaintext. |
| **Databases** | Storage encryption, TLS connections, least-privilege DB roles, key management | Storage-level encryption does not stop SQL injection or unauthorized API queries. |
| **Object storage** | Object encryption, private access, block public access unless required, granular grants | Objects decrypted via API can still be shared or exported without authorization. |
| **Caches** | Authentication, network/permission restrictions, encrypt transit and storage for sensitive data | Plaintext may appear in memory dumps, telemetry, or cache replicas. |
| **Exports / CSV / temp files** | Restrict write destinations, TTL, read permissions; encrypt appropriately | Externalized files lose access controls enforced by the source database. |
| **Backups / snapshots** | Encrypt, restrict restore/delete privileges, manage keys, test restores | Encrypted backups become unrecoverable if keys are lost. |
| **Logs and tracing** | Minimize sensitive data, restrict access, encrypt transit/storage | Encryption does not make logging passwords or tokens acceptable. |

Managed services may enable "encryption at rest" by default, yet you must still verify **which resources are covered, which key types are used, and whether replicas and restores are included**. Never assume backups, replicas, or exports automatically inherit source settings.

### 4.1. Storage-Level vs. Field-Level Encryption

Suppose a database stores contact info and student IDs. **Volume encryption** mitigates risk if snapshots or physical media are accessed; however, any DB account with SELECT rights sees plaintext after decryption.

For highly sensitive fields, **application/field-level encryption** before storage may be needed so the storage layer itself cannot read plaintext. Still, define who holds keys, which apps decrypt, how search/filtering works, key rotation, and recovery. Field-level encryption does not remove the need for API authorization.

Never invent custom cryptography or use unauthenticated modes without integrity protection. For suitable data, **AEAD** primitives like AES-GCM or ChaCha20-Poly1305 provide authenticated encryption; implementations must uphold library rules for nonces, keys, and associated data.

## 5. Secure Key Management Defaults

**Encryption keys are the real protection boundary.** If data is encrypted using a key left in source code, public configs, or readable by everyone holding the data, encryption fails against targeted threats.

### 5.1. Key Lifecycle Principles

- **Generate keys from cryptographic randomness** using key sizes and algorithms supported by trusted libraries or key management systems.
- **Store and use keys inside a suitable KMS/HSM/secret manager** with least privilege. Never hardcode keys into source, container images, commits, logs, or docs.
- **Separate key-management rights from data access** where feasible: someone permitted to read data copies should not automatically gain decrypt privileges.
- **Scope keys by environment and purpose:** production keys differ from dev keys; data-encryption keys differ from token-signing keys when design policy requires.
- **Audit key usage**: caller identity, action, scope, and errors must be logged safely without exposing key material.
- **Plan rotation, revocation, and recovery** before ingesting real data: track key versions, old-key retention, data migration, and compromise playbooks.
- **Protect key backups and test recovery** per policy; permanent key deletion can render data unrecoverable.

In **envelope encryption**, data is encrypted with a *data encryption key* (DEK), while the DEK is wrapped by a *key encryption key* (KEK) inside a KMS or equivalent boundary. The system stores ciphertext, key version metadata, and the wrapped DEK, while unwrap permissions live in KMS policies.

```mermaid
flowchart LR
    P["Plaintext in application"] --> E["Encrypt with DEK"]
    E --> C["Ciphertext + metadata"]
    K["KMS / KEK"] --> W["Wrap / unwrap DEK"]
    W --> E
    W --> R["Wrapped DEK"]
    R --> C
```

The diagram shows **functional roles**, not a requirement to export plaintext KEKs out of KMS. In real systems, DEK generation and usage depend on the KMS's APIs and trust model.

### 5.2. Rotation, Revocation, and Key Loss

Consider at least three distinct scenarios:

1. **Rotating the KEK:** may require only re-wrapping DEKs in appropriate designs; it does not mean all underlying data ciphertext was re-encrypted.
2. **Rotating the DEK:** requires re-encrypting affected records or supporting multi-version decryption; test rollback and recovery.
3. **Suspected key compromise:** assess which data was exposed, exposure window, older copies, access rights, and key revocation—not merely updating a config variable.

When rotating keys, store non-secret metadata like `key_id` or `key_version` to select the right decryption key, **never the secret key itself**. Deleting old key versions requires proof that no active data or backups still depend on them.

## 6. Application-Layer Encryption: Bounded Safe Example

Suppose a service encrypts a sensitive field before database storage. The pseudocode below shows **AEAD** binding ciphertext to context via associated data. This is a design illustration, not production-ready code:

```python
# Illustrated with Python cryptography; keys must be securely provisioned
# with explicit access policies and lifecycle management.
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def encrypt_field(key: bytes, plaintext: bytes, tenant_id: str) -> dict:
    # 96-bit nonce must never be reused with the same key.
    nonce = os.urandom(12)
    aad = tenant_id.encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad)

    return {
        "algorithm": "AES-GCM",
        "key_id": "managed-key-version",
        "nonce": nonce,
        "ciphertext": ciphertext,
    }

def decrypt_field(key: bytes, record: dict, tenant_id: str) -> bytes:
    # Wrong key, nonce, ciphertext, or tenant_id causes verification to fail.
    aad = tenant_id.encode("utf-8")
    return AESGCM(key).decrypt(
        record["nonce"],
        record["ciphertext"],
        aad,
    )
```

**Limitations and additional requirements:** this snippet omits KMS key retrieval, decrypt authorization, byte serialization, real `key_id` issuance, error handling, memory safety, and tenant migration. AES-GCM requires **never repeating a nonce under one key**; random 96-bit nonces must be assessed against volume and key-usage limits, especially at large record counts. Associated authenticated data (AAD) helps only when the decryption context comes from a **verified source**, never raw untrusted request input.

If authenticated integrity fails, fail cleanly with a controlled error—never try "fixing ciphertext," returning partial plaintext, or downgrading to weaker modes. Never use `ECB`, reuse `GCM` nonces, roll custom algorithms, or ad-hoc combine cryptographic primitives.

### 6.1. When Should You Avoid Rolling Field-Level Encryption?

Field-level encryption carries engineering costs: search/filter/sort limits, rotation, schema migration, debugging, latency, and recovery complexity. If the goal is simply blocking unauthorized DB reads, first evaluate **authorization and access controls**. If you must defend against DB admins or DB accounts themselves, keys must live outside the DB's trust domain with independent decrypt authorization. Base the choice on the threat model and sensitivity rather than "encrypt everything indiscriminately."

## 7. Data Requiring Controls Beyond Standard Encryption

### 7.1. Passwords Must Not Be Encrypted for Reversal

When verifying user passwords, the system never needs to recover the original plaintext. Instead of reversible encryption, use a **dedicated password-hashing/key-derivation function** built to resist brute-force guessing, such as Argon2id tuned to system capacity and current trusted-library recommendations.

- Each password needs a unique random salt; password libraries typically generate and encode the salt in the hash string.
- Never store passwords using a single fast `SHA-256(password)` hash; fast hashes let attackers guess at massive speeds.
- Never log passwords, OTPs, or recovery tokens.
- Authentication controls, login attempt throttling, and account-takeover protections remain essential; password hashing does not replace them.

**Access tokens** let callers act under an identity. Even when signed or carrying claims, tokens must be transmitted, stored, and handled securely; digital signatures do not make token contents confidential. Limit scopes, lifetimes, storage locations, and reuse; keep tokens out of URLs and logs.

### 7.2. Masking, Tokenization, and Anonymization

- **Masking** hides part of a value only on display; underlying data still needs full protection.
- **Pseudonymization/tokenization** swaps identifiers for surrogate values, yet can be reversed via lookup tables or auxiliary data; typically still sensitive.
- **Anonymization** requires genuine assessment of re-identification risk in context; stripping names and emails alone is rarely enough.
- **Data minimization** often reduces risk more effectively than storing everything and trying to encrypt it: never collecting or promptly deleting unneeded data directly shrinks the attack surface.

Analytics systems should prefer suitably granular aggregate data rather than exporting raw personally identifiable records when the problem does not demand them.

## 8. Default Protections for Logs, Caches, Backups, Exports, and Partners

Data frequently leaks through **secondary paths** rather than primary tables. When designing defaults, do not overlook:

### Logs, Traces, Metrics, and Error Messages

- Audit key events: who accessed, action, target object, outcome, and correlation ID.
- Default to **not logging** passwords, access tokens, API keys, secret keys, full payment details, or unnecessary personal payloads.
- Use log field allowlists, ingress redaction, and review exception/crash reports.
- Restrict log viewing rights and retention; remember staff with observability access can often read large data volumes.
- Record decryption or data-access failures with enough detail to investigate without exposing plaintext or key material.

### Caches and Temporary Files

- Define which sensitive data may be cached, scope cache keys by tenant/user where needed, and enforce TTLs.
- Prevent shared caches from returning one user's data to another; apply appropriate `Cache-Control` headers for private content.
- Temp files and queues also require restricted reader identities, TTLs, storage isolation, and cleanup on failure.

### Backups, Replicas, and Restores

- Encrypt backups/snapshots and protect their repositories; separate **read**, **restore**, and **delete** permissions.
- Define retention and deletion schedules; when source data expires, track derived copies and handle them per system policy.
- Test **actual restores** and key availability at recovery time; never consider backups safe merely because a job reported success.
- Assess ransomware and admin-error risks to choose immutability, isolated copies, and least privilege.

### Data Exports and Third-Party Sharing

- CSV exports, report files, email attachments, and pre-signed URLs must enforce proper permissions, scope, purpose, and expiration.
- Never generate indefinite public share URLs by default. For signed URLs, bound resource, action, and lifetime; remember anyone holding a valid URL can use it within granted bounds.
- Send partners **the minimum data required**; track data crossing control boundaries and recipient storage/deletion obligations.
- Track data residency and privacy policies when personal data crosses jurisdictions; align specifics with organizational compliance rules.

## 9. Default Design for a Service: Reference Config Model

Suppose `Assessment Service` handles submissions and grades. It accepts Internet requests via Gateway, writes to a DB, stores submission files, and emits audit logs. Below is a **security-intent model**, not directly runnable syntax for a specific cloud or framework:

```yaml
service: assessment-service
data_classification: sensitive

transport:
  public_api: https_only
  tls_policy: modern_supported_versions
  verify_peer_identity: true
  internal_dependencies: encrypted_and_authenticated

storage:
  database_encryption_at_rest: enabled
  object_storage_encryption_at_rest: enabled
  object_storage_public_access: denied
  backups_encrypted: true
  backup_restore_access: restricted

keys:
  provider: managed_kms
  access_scope: assessment-service-only
  permissions: [encrypt, decrypt_required_fields]
  embedded_in_source_or_image: false
  rotation_and_recovery_plan: required

access:
  default_decision: deny
  authorize_per_resource_and_tenant: true
  production_export: restricted_and_audited

observability:
  log_sensitive_payloads: false
  log_secret_material: false
  audit_sensitive_actions: true
  retention_policy: defined

data_lifecycle:
  collection: minimum_required
  retention: approved_per_data_class
  secure_deletion_process: defined
```

What matters is not the syntax, but **what the system actually enforces without manual intervention**. For example, `backups_encrypted: true` must be enforced in backup infrastructure policies, not merely an app variable; `verify_peer_identity: true` must be tested on real outbound clients.

### 9.1. Mapping Objectives by Component

| Component | Security Objective | Default Control | Verification Method |
| --- | --- | --- | --- |
| **Browser/Gateway** | Submissions do not leak in transit; user sessions are not misused. | HTTPS/TLS, secure cookies, endpoint auth and authorization. | Verify HTTP and bad certs are rejected; unauthorized users cannot view work. |
| **Assessment API** | Never return or alter submissions outside user/tenant rights. | Default deny, per-object permission checks, return only needed fields. | Negative tests for cross-user/tenant access, unauthorized exports, and grade tampering. |
| **Database** | Data files/snapshots expose no plaintext outside authorized paths. | Encryption at rest, restricted DB roles, TLS connections. | Config review, test underprivileged accounts, verify snapshots/restores. |
| **Object Storage** | Submission files never become public unintentionally; unauthorized callers cannot read. | Private access, public access blocked, encryption, scoped signed URLs. | Verify anonymous GET and expired URLs are denied. |
| **KMS/Secrets** | Only authorized services decrypt required fields. | Minimal IAM/scope, auditing, key rotation plan. | Attempt decrypt from another service account; review logs and policies. |
| **Audit/Logging** | Trace sensitive actions without leaking credentials or submission content. | Log only approved fields, access controls, and retention. | Submit dummy tokens; confirm none appear in logs. |
| **Backup** | Legitimate data can be recovered while copies cannot be read/deleted unlawfully. | Encryption, separated permissions, deletion protection, restore drills. | Restore into isolated test environment; verify keys and permissions. |

### 9.2. Architectural Decision: Where to Encrypt?

Use this review checklist:

| Question | If "Yes" | Decision to Evaluate |
| --- | --- | --- |
| Stored beyond request lifetime? | Risk of disk, snapshot, backup exposure. | Encryption at rest and key/access management. |
| Crosses networks or other services? | Trust boundary and sniffing/spoofing risk. | TLS, peer verification, receiver-side authorization. |
| Must DB-privileged users be blocked from reading a field? | Storage encryption alone may be insufficient. | App/field-level encryption and separated key access. |
| Need search/query on encrypted fields? | App encryption may impact functionality. | Design indexes, derived fields, and leakage model; dedicated review. |
| Pushed to logs, analytics, or partners? | New copies may lack source protections. | Minimize data, mask/strip sensitive fields, separate access/retention. |
| What if keys are lost or KMS is down? | Risk of unrecoverable data or outages. | Recovery, HA, key lifecycle, and fail-secure behavior. |

A sound encryption decision answers *which risk shrinks*, *who can still read plaintext*, and *what operational/recovery cost is added*. Avoid applying field-level encryption to public data if it brings no threat-model benefit.

## 10. Fail Securely: What Happens When Protections Fail?

Failures must be treated as part of normal design:

1. **Cannot establish valid TLS:** reject or halt the sensitive operation; never fall back to HTTP/plaintext to "keep running."
2. **Cannot verify identity/permissions:** deny access or return controlled errors; never treat timeouts as `allow`.
3. **Cannot retrieve decryption key:** never return ciphertext as valid data, never log plaintext/keys, and never use a hardcoded fallback key. Emit operational errors and follow recovery steps.
4. **Tampered ciphertext or AEAD auth failure:** never ignore integrity failures; log security events and investigate per severity.
5. **Backup write fails:** alert, evaluate RPO/RTO and recoverability; never mark a partial unverified backup as complete.
6. **Data expires or deletion is requested:** address replicas, caches, retention rules, and business/legal constraints; never assume one SQL DELETE erases every copy.

**Not every failure must halt the entire system.** Non-sensitive public features can remain up while features requiring decryption enter an unavailable state with bounded retries. What is mandatory is **never silently downgrading from protection to allow or plaintext**.

## 11. Testing and Monitoring Data-Protection Defaults

Test from infrastructure provisioning, through CI pipelines, during runtime, and after changes. Combine config checks with behavioral tests; a YAML property reading `enabled` does not prove live enforcement.

| Objective | Test Case | Passing Result |
| --- | --- | --- |
| Mandatory TLS | Call sensitive endpoint over unencrypted connection | Sensitive data neither sent nor received over that channel. |
| Peer verification | Connect to service using wrong hostname or untrusted cert | Handshake rejected; verification not skipped automatically. |
| Private storage | Read object using anonymous or cross-tenant identity | Denied. |
| Storage encryption | Provision DB, object store, and snapshot from template | New resources adhere to approved encryption/key policy. |
| Decrypt rights | Call decrypt from unauthorized service account | KMS/policy denies; audit event recorded. |
| Integrity | Tamper with ciphertext or AAD and decrypt | Verification fails and returns no plaintext. |
| No log leaks | Send input with dummy secret and trigger app error | Logs/traces contain no secrets or sensitive payloads. |
| Data authorization | User A requests User B's data | API denies even though DB is encrypted. |
| Backup/restore | Restore backup into controlled test environment | Data intact, read rights and recovery keys valid. |
| Key loss / KMS outage | Simulate KMS unavailability | Operations needing decryption fail safely, alert, and recover cleanly. |
| Data retention | Data passes retention window in test setup | Deletion/access restriction executes within defined scope. |
| Regression | Re-provision infra or create new resources | No public buckets, wildcard decrypt rights, or unexpected plaintext hops appear. |

**Operational observability:** monitor expiring certificates, TLS handshake rejections, KMS denials, key-policy edits, public bucket/ACL creation, anomalous exports, backup failures, and decryption-error spikes. Alerts need owners, sensible thresholds, and playbooks—never include secrets in alert payloads.

### 11.1. Acceptance Criteria for a Security Objective

Example:

> **OBJ-DATA-01 — Protect Submissions in Transit and at Rest:** all submission flows from client to API, API to data stores, and backups must follow encryption policies; only authorized identities access data/keys; no sensitive export paths run over plaintext or public storage in default configs.

**Acceptance criteria** may include: TLS and cert tests; public-access and cross-tenant tests; DB/object/backup encryption evidence; key-permission tests; log redaction negative tests; restore drills. Owners must confirm where ciphertext lives, where decryption happens, and residual risks.

## 12. Practice Exercise: Protecting Submissions on a Learning Platform

A platform has three components: `Submission API` receiving work, `Object Storage` holding files, `Grading Worker` scoring work, and `Analytics Service` computing stats. When provisioning new environments, the submission bucket could default to public, the worker shares credentials with the API, analytics receives raw files, and logs capture user tokens.

**Requirements:**

1. Identify at least three **trust boundaries** in the data flow.
2. Specify defaults for transit, storage, keys, permissions, logs, and backups.
3. Write two testable security objectives, each with positive and negative tests.
4. Describe behavior when TLS fails and when KMS is unavailable.
5. Explain when `Analytics Service` needs raw data vs. aggregated data.

**Suggested answers:**

| Issue | Default Design | Evidence |
| --- | --- | --- |
| Browser → Submission API | HTTPS/TLS, session checks, per-user and per-exam authorization | Valid submissions succeed; insecure channels and wrong users denied. |
| Submission API → Object Storage | Private bucket, object encryption, service identity scoped to write/read designated prefix/resources | Anonymous GET and other service accounts denied; new objects protected per policy. |
| Object Storage → Grading Worker | Dedicated worker identity reading only assigned submissions; task verification | Valid jobs read cleanly; worker cannot read another tenant's files. |
| API/Worker → KMS | Per-service and data-scoped key permissions with auditing/rotation | Authorized service succeeds; out-of-scope identities denied. |
| Services → Logs/Analytics | Filtered metadata logs; analytics receives aggregates sufficient for business needs | Dummy tokens absent from logs; analytics receives no unneeded personal files. |
| Backups | Encrypted, private, separated restore/delete rights, tested recovery | Backup/restore job evidence; unauthorized identities cannot read/delete. |

Sample objective 1: *"Newly created submission files must be stored in an encrypted private store unreadable anonymously; users and service accounts access only files belonging to granted tasks."* Objective 2: *"Submission data and tokens must not leak over unprotected traffic or logs; certificate or authorization failures must result in controlled denial."*

If KMS fails temporarily, submission reads needing decryption can return temporary errors with safe retries—never plaintext fallbacks. If Analytics only needs completion rates or average scores, supply suitable aggregates, reducing permissions and personal data exposure.

## 13. Checklist Before Finalizing Design and Deployment

- [ ] Assets, sensitive data, data owners, purposes, and retention limits are defined.
- [ ] Data flows are mapped with trust boundaries marked, including internal and partner links.
- [ ] Protected links use TLS with peer verification and no plaintext fallbacks.
- [ ] Databases, objects, snapshots, backups, and exports have matching encryption/access policies.
- [ ] New resources default to private and enforce **least privilege** by action, scope, and tenant.
- [ ] Keys/secrets are generated, stored, used, and monitored safely with rotation, revocation, and recovery plans.
- [ ] Passwords, tokens, secret keys, and unneeded personal details are excluded from logs, traces, and error messages.
- [ ] Caches, temp files, analytics copies, and partner transfers are covered in the protection lifecycle.
- [ ] Fail-secure behavior is defined when TLS, authorization, decryption, integrity checks, or backups fail.
- [ ] Positive/negative tests, template-provisioned infra checks, config reviews, and restore drills exist.
- [ ] Configuration exceptions have an owner, rationale, scope, expiration, and revocation path.
- [ ] Deployment evidence and continuous monitoring detect drift from the secure baseline.

**Expected outcome** is clear traceability: *data/asset → trust boundary → risk → protection goal → default settings and controls → verification tests*. Whenever storage, transit, or sharing changes, the team has what it needs to re-evaluate architectural choices **before deployment**, shrinking attack surface and limiting blast radius when a component fails or loses control.