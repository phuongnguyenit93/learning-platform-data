# Encryption at Rest: Design, Operations, and Proving Effectiveness

## 1. What Does Encryption at Rest Protect?

A system may store employee records, payroll tables, payment details, export files, and backups on databases, object storage, or cloud storage devices. While data resides on these media, **encryption at rest** transforms plaintext into ciphertext so that parties lacking the appropriate key or decryption privileges cannot read the contents through ordinary means.

Encryption at rest is a vital protection layer for scenarios such as stolen hardware/media, unauthorized access to snapshots/backups, compromised storage accounts, or data copied outside controlled environments. However, **encryption does not prevent an application already authorized to decrypt from returning data to an unauthorized party**. If an API lets a tenant A user read tenant B's records, data can still leak even when both the database and disks have encryption enabled.

**Encryption at rest** is the application of cryptographic mechanisms to protect data stored on devices, services, or backups, paired with key management ensuring only authorized identities and processes can use decryption keys. To assess it properly, one must examine **data scope, encryption method, keys, key-usage permissions, access paths, copies, and recovery capabilities**.

In the **Encryption and Keys** chapter of the **SECURITY_SECURITY_ASSURANCE** module, this lesson guides building evidence that a system meets security objectives: from risk and requirements analysis, control design, encryption and key management implementation, to testing, auditing, remediation, and continuous monitoring across development and operations.

After this lesson, learners will be able to:

1. Identify assets and data copies falling within the scope of encryption at rest.
2. Distinguish device/volume, database, object storage, field-level, and client-side encryption.
3. Explain **DEK, KEK, envelope encryption, KMS/HSM, key rotation, revocation, and crypto-erasure**.
4. Design authorization, separation of duties, and key recovery plans aligned with risk.
5. Build reproducible test plans and evidence packages.
6. Assess limits accurately: encryption enabled, key protected, and data truly protected are distinct claims.

## 2. Objectives, Assumptions, and Limitations of Encryption at Rest

### 2.1. Threats Encryption at Rest Can Mitigate

| Scenario | Role of Encryption | Additional Controls Needed |
| --- | --- | --- |
| Device/disk removed from server or lost. | Data on media is hard to read without keys and unlocking mechanisms. | Secure boot, device controls, key management, incident procedures. |
| Snapshot or backup copied outside storage account. | Copies contain no plaintext if properly encrypted and keys are independently protected. | IAM, privilege separation, backup isolation, audit, and restore controls. |
| Object storage accessed directly. | Encryption reduces readability when copies are taken without decryption rights. | Private access, resource policies, signed URL scope/TTL, authorization. |
| Provider or operations staff accessing media. | Key models can limit who is capable of decrypting data. | Customer-managed keys or client-side encryption when needed, contracts, audit, separation of duties. |
| Export files or temporary data stored unexpectedly. | Encryption protects copies if keys and permissions are controlled. | Inventory, lifecycle, secure deletion, endpoint protection, and appropriate DLP. |
| Attacker reads database files without key rights. | Encryption can preserve content confidentiality. | KMS protection, anomalous access detection, DB permissions, and response. |

### 2.2. What Encryption at Rest Does Not Solve by Itself

- Legitimate users accessing the **wrong tenant, wrong record, or wrong purpose** via the application.
- A compromised application/server calling KMS to decrypt using its granted permissions.
- Plaintext appearing in memory, process dumps, caches, logs, crash reports, or temp files.
- Keys being leaked, misused, or Decrypt permissions granted too broadly.
- Data tampering if using an encryption mode lacking proper integrity authentication.
- Uninventoried, unencrypted copies persisting past required retention periods.
- Inability to recover data upon losing a key, KMS region, or emergency identity.

Accordingly, encryption at rest must work alongside **authorization, minimization, integrity controls, key management, monitoring, backup/restore, retention, and incident response**.

### 2.3. Distinguishing States

| Claim | What Can Be Proven | What Cannot Be Inferred Yet |
| --- | --- | --- |
| "Service supports encryption." | Platform offers the capability. | Specific assets have encryption enabled. |
| "Encryption configuration is enabled." | Config or IaC declares desired state. | Runtime state hasn't drifted and all copies are protected. |
| "Runtime storage is encrypted." | Asset had active encryption state at inspection time. | Keys are properly authorized or backups can restore. |
| "Keys are protected." | In-scope evidence exists for KMS/HSM, IAM, lifecycle, and audits. | Application cannot return unauthorized data. |
| "Encryption at rest control is effective." | Design, implementation, and operating evidence meet defined criteria. | All data risks are zero or out-of-scope assets pass. |

## 3. Scoping: Which Data Must Be Encrypted?

A common mistake is inspecting only the primary database. In real systems, the same record can appear in many places:

- Primary/replica databases, transaction logs, write-ahead logs, and database snapshots.
- Object storage, file shares, block volumes, persistent volumes, and local disks.
- Backups, archives, disaster recovery copies, and cross-region replicas.
- Queues, event streams, dead-letter queues, caches, search indexes, and data warehouses.
- CSV/PDF export files, temp files, staging directories, and download folders.
- Logs, traces, crash dumps, support attachments, and CI/CD artifacts.
- Laptops/mobile devices, operator workstations, and removable storage media.
- Partner/SaaS systems receiving data, including copies created by recipients.

### 3.1. Data Inventory for Encryption at Rest

| Inventory Field | Question | Example |
| --- | --- | --- |
| **Asset ID** | Which asset is being assessed? | `DA-PAYROLL-DB-01`. |
| **Data classification** | How sensitive is the content? | Restricted: payroll data. |
| **Storage type** | What storage mechanism? | Managed database, object storage, backup vault. |
| **Environment/tenant/region** | Where is it deployed? | Production, tenants A/B, approved region. |
| **Data copies** | Are there replicas, exports, snapshots, or caches? | DB replica, CSV export, DR backup. |
| **Encryption layer** | At which layer is it encrypted? | Volume, database TDE, object SSE, field encryption. |
| **Key reference** | Which key protects the data? | KMS key alias/ref, never record key material. |
| **Key owner and usage identity** | Who administers and which workload uses the key? | Platform key owner, payroll service role. |
| **Access policy** | Who can read plaintext or invoke decrypt? | DB role, storage role, KMS grants. |
| **Lifecycle/retention** | When is data or the key rotated/deleted? | Retention rule, rotation policy, deletion plan. |
| **Evidence refs** | Which evidence confirms status? | Runtime config, IAM snapshot, tests, and restore drills. |

### 3.2. Reconciling to Avoid Omissions

Reconcile the data inventory against cloud resource inventories, database catalogs, backup catalogs, job schedules, object storage prefixes, deployment manifests, data-flow diagrams, and integration lists. Also check **ownerless assets** and assets created outside standard pipelines.

If a region, legacy bucket, or backup provider cannot yet be verified, record **Unknown/Unverified** and create an action item. Do not exclude it from the denominator and report "100% encrypted." Only mark **Not applicable** when evidence shows the asset holds no in-scope data or encryption requirements do not apply per approved criteria.

## 4. Layers of Encryption at Rest

### 4.1. Full-Disk and Volume Encryption

Full-disk or volume encryption protects data if media is detached, snapshots are copied, or infrastructure storage layers are accessed outside the unlocking mechanism. In the cloud, managed block storage may provide volume/snapshot encryption; on servers or laptops, full-disk encryption can be used.

**Evidence to verify:** asset inventory, runtime volume encryption state, default policy for new volumes, snapshot/replica settings, key references, key usage permissions, and appropriate negative access tests. A "default encryption" policy does not prove older volumes or assets outside managed accounts were converted.

### 4.2. Database Encryption at Rest

Databases may offer **transparent data encryption (TDE)** or provider storage encryption mechanisms. TDE typically encrypts data files/logs/snapshots at the database/storage tier depending on architecture; it does not restrict SQL queries executed by an already-authorized database account.

Points to examine:

- Are database instances, replicas, transaction logs, snapshots, and backups in scope?
- Is the encryption setting active on running assets or only in creation templates?
- Are keys provider-managed or customer-managed; what are key permissions and audits?
- Do export/replication/restore operations preserve protection status?
- Are DBA/app roles overly broad or lacking separation of duties?

### 4.3. Object Storage and File Encryption

Object storage commonly offers server-side encryption with provider-managed or customer-managed keys. Some architectures perform client-side encryption prior to upload. Export files, archives, attachments, and temporary objects must be inventoried.

Verify **effective bucket/container policies, object-level settings where supported, replication, lifecycle, signed URLs, KMS permissions, and download paths**. Encryption does not replace private access policies; a public bucket can still serve plaintext through a service permitted to decrypt.

### 4.4. Field-Level / Column-Level Encryption

Encrypting specific fields can limit the plaintext visible to database administrators or analytics systems. For example, bank account numbers or sensitive identifiers can be protected at the application layer.

In return, assess:

- Which component holds keys and performs encrypt/decrypt?
- Are search, join, sort, or indexing needed on encrypted fields?
- Does plaintext appear in logs, caches, query parameters, backups, or error messages?
- Can decryption rights be separated from database read rights?
- Does key rotation require re-encrypting legacy data or merely rewrapping DEKs?

### 4.5. Client-Side Encryption

Client-side encryption encrypts data before it reaches storage/providers, reducing the infrastructure provider's ability to read plaintext if keys stay strictly within customer/user control. However, this increases key management, recovery, sharing, and search/processing responsibilities.

If the application server still needs to decrypt for computation, the server or workload must access keys at some point; benefits against the provider/infrastructure must be described accurately. **Do not claim zero-knowledge or provider inability to read** if the actual architecture sends plaintext or decryption rights to them.

### 4.6. Choosing Layers per Threat Model

| Layer | Best Suited to Protect | Main Limitation |
| --- | --- | --- |
| Full-disk/volume | Stolen media/volumes or out-of-host access. | Unlocked OS and applications can still read data. |
| Database/TDE | Database files, logs, snapshots per deployment scope. | Valid queries and authorized accounts still receive plaintext. |
| Object storage SSE | Stored objects, copies, and certain backup flows. | Access policies and signed URLs still decide who fetches objects. |
| Field/column encryption | Specific sensitive fields and finer decryption privileges. | Key management, querying, and integration are more complex. |
| Client-side encryption | Limits storage provider visibility into plaintext. | Harder to process/search/restore; key loss can mean data loss. |

No single layer replaces all others. Organizations select based on **data classification, attacker model, architecture, key management maturity, recovery requirements, and operational cost**.

## 5. Cryptographic Foundations: Ciphertext Needs Confidentiality and Integrity

### 5.1. Encryption and Authenticated Encryption

Symmetric encryption uses the same secret key for encryption/decryption. For stored data, use **authenticated encryption with associated data (AEAD)** per the organization's approved crypto baseline and maintained libraries. AEAD provides confidentiality and verifies integrity/authenticity of both ciphertext and associated data.

A common example in modern systems is AES-GCM when properly configured and used. However, this lesson does not mandate a single immutable algorithm/key length for all organizations; follow **current cryptographic standards, platform guidance, risk assessments, and approved policies**.

### 5.2. Nonce/IV and Associated Data

With AEAD, nonces/IVs must be generated and used strictly per algorithm rules. For instance, AES-GCM requires **never reusing a nonce with the same key**; violations can destroy security guarantees. Even if every object uses its own DEK, per-DEK nonce constraints still apply.

**Associated data (AAD)** is unencrypted data authenticated alongside ciphertext, such as format version, tenant ID, or record ID. AAD detects ciphertext attached to the wrong context, yet **does not grant access rights**. AAD values during decryption must originate from trusted sources—never trust a client-supplied tenant ID blindly.

### 5.3. Avoid Rolling Your Own Cryptography

- Use maintained cryptographic libraries and high-level platform APIs.
- Never invent algorithms, chain hashes/XORs, or treat Base64 as encryption.
- Never embed a static key in source code, images, or public config files.
- Never hardcode nonces/IVs or reuse nonces against algorithm rules.
- Never log plaintext, key material, passwords, bearer tokens, or wrapped keys with sensitive data unnecessarily.
- Include version/format metadata to support future decryption and migrations.
- Review error handling, authentication tag failures, and truncated/tampered ciphertext behavior.

**Encryption protects only when implementation and key lifecycle are sound.** A good library cannot save a system where every workload holds permission to decrypt everything.

## 6. Envelope Encryption: Separating Data Keys from Key-Protecting Keys

### 6.1. DEK and KEK

**Envelope encryption** is a pattern using a **Data Encryption Key (DEK)** to encrypt data, and a **Key Encryption Key (KEK)** or KMS wrapping mechanism to protect the DEK. The app stores ciphertext and the wrapped DEK; when reading, an authorized workload requests KMS to unwrap the DEK and decrypts the data.

- **DEK:** key encrypting data or an object/group of data by design.
- **KEK/wrapping key:** key protecting DEKs, typically kept inside KMS/HSM.
- **KMS:** service managing keys, policies, grants, audits, and lifecycles per platform.
- **HSM:** hardware protecting cryptographic operations/keys per device model and assurance level.

### 6.2. Encryption and Decryption Flow

```mermaid
flowchart TD
    A["Application requests KMS to generate data key"] --> B["KMS returns plaintext DEK + wrapped DEK"]
    B --> C["Application encrypts plaintext using DEK and AEAD"]
    C --> D["Store ciphertext + nonce + tag + wrapped DEK + metadata"]
    D --> E["On read: authenticate principal and data rights"]
    E --> F["Authorized workload requests KMS to unwrap DEK"]
    F --> G["KMS checks IAM/key policy/grant/context"]
    G --> H["Application decrypts and verifies authentication tag"]
    H --> I["Return minimal data per authorization"]
```

In this flow, the plaintext DEK should reside in memory only as needed and briefly; handle errors and wipe memory per platform capabilities. **KMS does not automatically enforce business permissions on individual records** unless the architecture integrates fitting conditions. Applications must check permissions prior to invoking decryption.

### 6.3. Why Is Envelope Encryption Useful?

- Separates bulk data encryption operations from root key management.
- Enables rotating/rewrapping KEKs without necessarily re-encrypting all payloads.
- Allows restricting which workloads can use KEKs.
- Creates an audit trail for key usage operations.
- Supports key partitioning by application, environment, tenant, or data sensitivity.

Yet envelope encryption **does not automatically ensure** isolation if a single service role can decrypt all DEKs, KMS key policies are overly broad, or the app returns unauthorized plaintext.

## 7. Key Management Lifecycle: Keys Are Assets Requiring Protection

Keys can be as critical as or more critical than ciphertext. A system with encryption where keys sit in source code, share permissions with data, or cannot be recovered during disaster recovery can still fail.

### 7.1. Key Lifecycle Phases

| Phase | Assurance Questions | Evidence |
| --- | --- | --- |
| **Generate/provision** | Where was the key generated, via what random source/mechanism, and by whom? | KMS/HSM configuration, audit event, approved key policy. |
| **Store/protect** | Does key material leave the protection boundary? Who administers it? | KMS/HSM evidence, access policy, separation of duties. |
| **Distribute/use** | Which workloads can encrypt/decrypt/wrap/unwrap? | IAM grants, runtime identity, usage logs, negative tests. |
| **Rotate** | When/under what conditions is the key replaced; how is legacy data handled? | Rotation policy, events, version mappings, and tests. |
| **Revoke/disable** | Upon compromise or termination of access, how is usage blocked? | Incident runbook, disabled/revoked state, deny tests. |
| **Backup/recover** | Can the key be used during authorized recovery? | Key recovery procedure, restore drills, and approvals. |
| **Destroy/retire** | When is it destroyed, and what is the impact on data and backups? | Approvals, retention/dependency review, destruction evidence. |

### 7.2. Separation of Duties and Least Privilege

A model typically distinguishes:

- **Key administrator:** manages policies, lifecycle, and key configuration.
- **Key user/workload:** executes granted cryptographic operations without modifying key policies.
- **Data/application owner:** decides which data and workloads require decryption per purpose.
- **Security/auditor:** reviews permissions, logs, exceptions, and verifies controls.
- **Recovery approver:** authorizes emergency actions via an appropriate independent process.

Not every organization requires five distinct teams; however, for keys protecting sensitive data, avoid letting **a single identity create keys, grant permissions, use keys, delete audits, and self-approve exceptions** if that exceeds risk tolerance.

### 7.3. Never Share Key Material in Evidence

Evidence may include key IDs/aliases, status, algorithm/key types, policies, grants, owners, timestamps, audit events, and test results. **Never export plaintext keys, private keys, or KMS secrets** to prove existence. Likewise, never place key material in Markdown, tickets, unprotected CI variables, or logs.

## 8. KMS, HSM, and Selecting a Key Model

### 8.1. Provider-Managed, Customer-Managed, and External Keys

| Model | Characteristics | Suitable When | Questions to Assess |
| --- | --- | --- | --- |
| **Provider-managed key** | Provider manages most lifecycle and key material per service. | Reducing operational overhead when platform meets baseline. | Control over policies, audits, rotation, region, and provider responsibilities? |
| **Customer-managed key (CMK)** | Customer manages policies/lifecycle or key usage rights inside provider KMS. | Needing tighter control over permissions, revocation, audit, and governance boundaries. | Who administers/uses; what is the impact of outages/disabled keys? |
| **External key management** | Keys or key management service reside outside primary storage platform per integration model. | Independence or dedicated key governance requirements exist. | Latency, availability, recovery, rotation, and shared responsibility? |
| **HSM-backed key** | Operations or key material protected by HSM per specific certification/config. | Appropriate physical/cryptographic boundaries are required. | HSM mode, key exportability, partitions, admin roles, audit, and DR? |
| **Client-side key** | Client or organization holds keys outside the storage provider. | Minimizing provider ability to view plaintext. | Key loss, multi-device, sharing, recovery, and server-side processing? |

The label "customer-managed" does not prove the customer controls all key material or that the provider cannot access it. Examine **architecture, contracts, specific services, and current evidence**.

### 8.2. Key Policies and Grants

Key policies/IAM should restrict by:

- Specific principal or workload identity.
- Necessary operations: encrypt, decrypt, generate data key, wrap/unwrap, describe, rotate, disable, or administer.
- Appropriate resources, environments, tenants, and context conditions.
- Caller source, network/service conditions where supported by the platform.
- Expiration/conditions for temporary grants and emergency workflows.
- Logging, alerting, and review of policy changes.

**Do not use broad decrypt permissions to work around application authorization flaws.** If every service can decrypt all data, encryption may still protect offline media, yet no longer creates meaningful separation between workloads.

### 8.3. Assessing HSM/KMS Independently of Product Names

Do not infer a KMS satisfies a specific standard or certification merely from its service name. Verify documentation/certifications for the exact **service, region, mode, version, scope, and effective date**. When relying on provider assurance, record which artifacts were received, report limitations, and customer-owned integration configuration duties.

## 9. Multi-Tenant Data Encryption

Multi-tenant SaaS systems must decide **whether key boundaries should mirror required data isolation levels**. No single key model fits all products.

### 9.1. Strategies

| Strategy | Description | Pros | Trade-offs / Risks |
| --- | --- | --- | --- |
| **Shared KEK, per-object DEK** | Multiple tenants share one KEK protecting individual DEKs. | Easier to manage and scale, fewer root keys. | Shared KEK/policy has larger blast radius; requires AAD and tenant authorization. |
| **Per-tenant KEK, per-object DEK** | Each tenant has a dedicated KEK protecting object DEKs. | Partitions permissions, revocation, and audits per tenant. | High key/policy counts; more complex rotation and DR operations. |
| **Per-tenant data key** | Tenant has a dedicated DEK for a group of data. | Clearer cryptographic boundary than a shared DEK. | Requires managing per-tenant rotation, copies, and access. |
| **Client-side tenant keys** | Customers hold or control keys on their side. | Can increase independence boundary from SaaS provider. | Difficult recovery, sharing, search, and handling customer key loss. |

### 9.2. Key Separation Does Not Replace Tenant Authorization

If a system uses per-tenant keys yet an API lets clients pass the tenant ID used to request KMS decrypt, an attacker could test wrong contexts if the service role holds broad permissions. Applications require **trusted-source tenant/resource binding**, fitting key policies, and cross-tenant tests.

AAD can bind ciphertext to a tenant ID, record ID, or purpose context. On decryption, the app must pull these values from trusted metadata and check consistency. **AAD prevents out-of-context ciphertext attachment; it does not replace permission checks**.

### 9.3. Blast Radius Risk

Map dependencies across data, DEKs, KEKs, KMS roles, and workloads. If one KEK covers every tenant, decrypt permission compromise causes wide impact. If multiple KEKs exist yet all are governed by one shared admin role, a common single point of failure remains.

## 10. Protecting Copies: Backups, Snapshots, Logs, Caches, and Exports

### 10.1. Backups and Snapshots

Backups typically hold complete datasets and often live longer than active data. Verify:

- Is backup encryption enabled for **every backup type** and region?
- Which key encrypts snapshots/replicas; are they copied to other accounts/regions?
- Does the backup vault have separated IAM and protection against unauthorized deletion/alteration?
- Who holds restore and decrypt rights; do emergency permissions require approval?
- Are keys accessible in DR if the primary region goes down?
- Are retention and deletion applied to copies per policy/obligations?
- Could restores reintroduce expired-purpose data into active systems, and how is that handled?

### 10.2. Logs, Traces, and Crash Dumps

Logs can capture tokens, emails, payloads, identifiers, or transaction data. Encryption at rest on log storage is necessary when in scope, yet first you must **minimize sensitive data**. Encrypted logs can still be read by many staff holding logging access; enforce RBAC, redaction, retention, audits, and key access controls.

### 10.3. Caches, Queues, and Temporary Files

These components are easily overlooked due to short lifespans or ownership by different teams. Check persistence, disk spills, snapshots, dead-letter retention, export staging, temp files, and copies created by retry jobs. If a component exists strictly in memory, assess dump/swap/host compromise risks separately; do not claim encryption at rest applies to a place without persistent storage.

### 10.4. Coverage Evidence

Build an **asset → storage layer → encryption setting → key reference → policy → runtime test → evidence** matrix. A report listing only database instance counts without object storage/backups/exports does not prove full data coverage.

## 11. Key Rotation, Rewrap, Re-encryption, and Migration

### 11.1. Rotation Does Not Always Re-encrypt Data

In envelope encryption, a KEK can be replaced by **rewrapping DEKs** (decrypting the DEK under the old KEK inside a protected boundary and re-wrapping it under the new KEK), while data ciphertext remains unchanged. Replacing a DEK or algorithm/format may require **decrypting and re-encrypting the data**. These two processes differ in cost, risk, time, and rollback behavior.

| Activity | What Changes? | Evidence Required |
| --- | --- | --- |
| **KEK rotation** | Replaces the key version protecting DEKs per KMS mechanism. | Rotation event, key version mapping, policy, and old/new data decrypt tests. |
| **DEK rotation** | Replaces the data encryption key. | Migration coverage, ciphertext version, handling of unmigrated data. |
| **Rewrap** | Re-wraps DEKs with a different KEK. | Record counts, old/new key refs, integrity/decrypt tests, completion state. |
| **Re-encryption** | Re-encrypts payloads with a new key/format. | Job progress, error handling, plaintext equivalence/integrity checks, rollback. |
| **Algorithm/format migration** | Transitions cryptographic mechanisms/formats. | Compatibility tests, versioning, data coverage, and retirement plan. |

Do not declare "rotated" merely because KMS created a new key version. Establish **which data uses which version, whether old keys are still needed to read backups/ciphertext, when old keys can retire, and how to verify**.

### 11.2. Rotation Triggers

Triggers may include crypto baseline schedules, suspected compromise, personnel/permission changes, provider changes, algorithm changes, or contractual/policy requirements. **There is no universal cycle for every key**; signing keys, data encryption keys, ephemeral DEKs, and KEKs play different roles.

### 11.3. Safe Migration Process

1. Inventory all ciphertexts, wrapped DEKs, backups, and consumers depending on the old key.
2. Approve migration; define owner, change window, rollback, and success criteria.
3. Create/enable the new key within an approved trust boundary with least-privilege policies.
4. Rewrap or re-encrypt in controlled batches, recording versions/metadata.
5. Verify record counts, authentication tags/decrypts, errors, unprocessed records, and restorability.
6. Retire the old key only after confirming **all legitimate dependencies** migrated and backups/retention are addressed.
7. Store evidence, update inventory, risk register, and inspection schedules.

## 12. Revocation, Compromise, and Crypto-Erasure

### 12.1. Disabling/Revoking Keys

When a key or usage permission is suspected compromised, responses may include restricting principals, disabling keys, revoking grants, rotating keys, re-encrypting/rewrapping, assessing ciphertext, and auditing logs. However, **disabling a key immediately** can break data recovery and disrupt business operations. Decisions must weigh incident severity, blast radius, revocable permissions, copies, and authorized decision-makers.

### 12.2. What Is Crypto-Erasure?

**Crypto-erasure** is a method of rendering encrypted data undecryptable by securely destroying or permanently disabling access to the necessary keys, where architecture and procedures guarantee no key copies or valid decryption paths remain. It can be one component of a data deletion strategy, yet **does not automatically prove all plaintext copies were deleted**.

To conclude crypto-erasure, verify:

- All in-scope ciphertext was actually encrypted with the destroyed/unusable keys/DEKs.
- No wrapped DEKs remain unwrap-able via other key versions, backups, replicas, or principals.
- No plaintext copies, exports, caches, logs, crash dumps, or downstream recipients exist out of scope.
- No key backups/credentials remain capable of restoring contrary to intent.
- KMS/HSM destruction states and audit evidence meet approved workflows.
- Valid recovery capability for other data is not unintentionally broken.

Simply deleting a key alias or disabling a key policy is insufficient to claim crypto-erasure if other key copies or plaintext remain. Key destruction is **an action with difficult-to-reverse consequences**; verify dependencies, retention/legal holds, approvals, and plans before executing.

### 12.3. Separating Key Destruction from Access Revocation

| Action | Impact | What Must Be Verified |
| --- | --- | --- |
| Revoke a workload's decrypt rights. | Workload can no longer use the key per policy. | Other legitimate workloads, inherited rights, and runtime denies. |
| Temporarily disable key. | Operations needing the key may fail. | Impact scope, recovery, and re-enablement conditions. |
| Rotate KEK. | DEKs are rewrapped or transitioned to a new key version. | Ciphertext and wrapped key mappings remain readable. |
| Destroy key material. | Dependent data may become permanently undecryptable. | No valid dependencies remain; approvals and destruction evidence. |

## 13. Availability, Recovery, and Failure Behavior

Encryption introduces a dependency: data is readable only when **ciphertext, keys, permissions, KMS/HSM, network, identity, and application** operate properly together. A KMS outage or bad key policy can take down a service even while storage remains healthy.

### 13.1. Failure Modes to Analyze

| Failure Mode | Consequence | Control / Testing |
| --- | --- | --- |
| KMS unavailable or times out. | Cannot generate DEKs/unwrap keys; data reads/writes fail. | HA/DR, bounded retries, timeouts, fail behavior, and runbooks. |
| Workload loses decrypt rights due to policy drift. | Service cannot read data. | IAM monitoring, policy tests, and approved recovery procedures. |
| Key disabled by mistake. | Multiple assets become inaccessible. | Change approvals, impact maps, controlled break-glass. |
| Out-of-sync key rotation. | New data readable while legacy ciphertext fails, or vice versa. | Mixed-version tests and migration reconciliation. |
| Primary KMS region lost. | DR storage survives but cannot be decrypted. | Restore drills simulating loss of region/representative dependencies. |
| KMS admin account compromised. | Attacker alters policies, disables/destroys keys, or grants decrypt. | Separation, MFA/PAM, alerts, and incident response. |
| Wrapped DEK metadata lost/corrupted. | Cannot identify key/version/context to decrypt objects. | Metadata integrity, backup, and migration tests. |
| Plaintext leaked via logs/caches. | Encryption at rest does not protect uncontrolled copies. | Redaction, data inventory, log/cache tests. |

### 13.2. Fail-Secure Does Not Mean Ignoring Availability

If KMS is unavailable, the system should not **silently bypass encryption or return unverified sensitive data**. Yet healthcare or payment systems must weigh the consequences of inaccessible data. Approved bounded caches/credentials or recovery zones may be designed within set limits, requiring:

- Bounds on time, data, and authorized principals.
- Protection of key material and access auditing.
- Checks for revoked rights and stale data.
- Expiration conditions, monitoring, and return-to-normal paths.
- Testing both security and availability in drills.

Never build an "emergency plaintext key" or unrestricted global decrypt permission solely to maintain uptime.

### 13.3. Restore Drills Must Include Key Dependencies

Restore tests should verify **backup data, key versions, KMS permissions, emergency identities, networking, metadata/wrapped DEKs, applications, and approval workflows**. Record measured recovery time and data loss, comparing against **business-approved RTO/RPO**. A green backup job or healthy KMS check does not prove end-to-end system recovery.

## 14. Evidence: Design, Implementation, and Operating Effectiveness

### 14.1. Evidence Matrix

| Level | Question | Artifact Examples | Limitations |
| --- | --- | --- | --- |
| **Design** | Which assets must be encrypted, which threats are mitigated, and what are the key boundaries? | Data inventory, threat model, encryption architecture, key lifecycle standard. | Does not yet prove runtime state. |
| **Implementation** | Which mechanisms did code/IaC/config deploy? | Terraform/IaC, database/storage configs, KMS policies, key references. | May drift or miss out-of-pipeline resources. |
| **Operating** | Are live assets encrypted, correctly authorized, and decryptable/restorable? | Runtime API snapshots, effective IAM, negative tests, rotation/restore drills. | Covers only tested assets/times/environments. |
| **Remediation** | Were findings fixed and verified? | Change records, before/after, retests, approvals, risk decisions. | Closing a ticket is insufficient without verification. |

### 14.2. Minimum Evidence Package

1. **Scope and inventory:** asset IDs, data classes, environment/tenant/region, copies, and sources.
2. **Encryption configuration:** layer, mode, effective state, key reference, and version.
3. **Key governance:** owners, KMS/HSM boundaries, policies, grants, separation, rotation/revocation/destruction rules.
4. **Runtime access:** principals/workloads, encrypt/decrypt operations, effective grants, audit events.
5. **Tests:** positive/negative, unauthorized key usage, ciphertext integrity, backup/restore, rotation, and failure scenarios.
6. **Evidence provenance:** source, collector, timestamp, build/config version, method, outcome, and limitations.
7. **Findings/decisions:** owners, due dates, remediation, retest, residual risk, and approval level.

### 14.3. Do Not Store Secrets in Audit Records

Evidence may contain **key aliases/IDs, redacted policies, metadata, grant lists, event IDs, test results, and references to protected vaults**. Never attach plaintext DEKs/KEKs, private keys, credentials, bearer tokens, or ciphertexts with wrapped keys unless strictly needed for assessment under proper safeguards.

A screenshot showing "Encryption: Enabled" does not prove **asset coverage, key access, rotation, restore, or backups**. If screenshots are used, pair them with asset IDs, environments, timestamps, contexts/filters, and runtime source reconciliation.

## 15. Testing Encryption at Rest

### 15.1. Test Matrix

| Test ID | Scenario | Expected Outcome | Evidence |
| --- | --- | --- | --- |
| **ENC-T01** | Create new asset under mandatory encryption policy. | Runtime asset has correct layer/key encryption per baseline. | Resource ID, config, timestamp, policy version. |
| **ENC-T02** | Inspect legacy assets, replicas, and snapshots. | No in-scope asset left unencrypted. | Inventory reconciliation, runtime states. |
| **ENC-T03** | Unauthorized principal requests decrypt. | KMS denies, returns no plaintext/DEK. | Deny event, principal, policy, and test result. |
| **ENC-T04** | Authorized workload decrypts in-scope object. | Decrypt succeeds and integrity/authentication tag is valid. | Synthetic test fixture, key ref, build, and expected/actual. |
| **ENC-T05** | Ciphertext, tag, or AAD modified. | Verification fails; no plaintext returned. | Negative crypto test and error handling. |
| **ENC-T06** | Tenant A ciphertext paired with tenant B metadata. | AAD/context validation rejects. | Tenant fixture, expected/actual, audit. |
| **ENC-T07** | KMS policy modified to grant broad access. | Change gate/alert detects; out-of-scope principal test denied. | Policy diff, approval, negative IAM test. |
| **ENC-T08** | Rotate KEK and rewrap DEK. | Old/new data remains readable; old key retired only post-verification. | Rotation event, record reconciliation, decrypt tests. |
| **ENC-T09** | Disable/revoke key under controlled scenario. | Appropriate behavior; unauthorized principals remain denied. | State, deny/allow tests, recovery procedure. |
| **ENC-T10** | KMS timeout or connection loss. | No encryption bypass; error/fallback matches approved design. | Fault injection, service logs, availability results. |
| **ENC-T11** | Restore backup in DR environment. | Data restored and decrypted within target RTO/RPO. | Drill report, key dependencies, measured time/data loss. |
| **ENC-T12** | Check logs/traces/crash dumps. | Contains no key material or sensitive plaintext outside policy. | Synthetic marker test, redaction report. |
| **ENC-T13** | Create export/temp file and check lifecycle. | Copies encrypted with accurate permissions and retention. | Storage policy, file lifecycle, negative access. |
| **ENC-T14** | Crypto-erasure or key retirement rehearsal. | Dependencies inventoried; executed only with approval and verifiable state. | Dependency inventory, approval, KMS audit. |

Tests triggering KMS failures, disabling keys, restores, or destruction rehearsals must run in **authorized environments with synthetic data**—never disable production keys arbitrarily or risk data loss.

### 15.2. Verify Both Key Usage Paths and Data Permissions

A test can prove KMS rejects an unauthorized principal. Yet proving the application does not return cross-tenant data requires **API/resource authorization tests**, checking what workloads can decrypt, and evaluating bypass paths via storage, exports, caches, or jobs. Encryption and authorization must carry independent conclusions before assessing combined risk.

### 15.3. Migration Testing

When changing keys or formats, create synthetic datasets representing old/new versions and test:

- Decrypting old data while migration is incomplete.
- Encrypting new data with the target key/version.
- Rewrapping without altering plaintext or breaking authentication tags.
- Retries/idempotency and handling corrupt/missing-metadata records.
- Rollback under defined conditions without re-enabling revoked permissions.
- Restoring from backups created before and after rotation.

## 16. Case Study: Multi-Tenant HR SaaS Payroll and Export Encryption

### 16.1. Context

An HR SaaS serves tenant A and tenant B. Each tenant stores employee profiles and payrolls. The system uses a managed database, object storage for CSVs, background jobs, KMS, audit logs, and cross-region DR backups. Objectives:

- Unreadable data from media/snapshots without keys and authorization.
- Only authorized workloads/roles can decrypt required data.
- Tenant boundaries separated per threat model and approved requirements.
- Backups restorable even if the primary region fails.
- Export files and copies carry appropriate lifecycles, permissions, and evidence.

### 16.2. Hypothetical Asset and Key Map

| Asset | Data Class | Layer | Key Model | Critical Evidence |
| --- | --- | --- | --- | --- |
| **DA-DB-HR** | Restricted | Database TDE + storage encryption | Customer-managed KEK protecting service keys. | Runtime database state, KMS policy, grants, backup settings. |
| **DA-CSV-EXPORT** | Restricted | Object SSE or envelope encryption | Per-object DEK, wrapped by KEK per tenant strategy. | Bucket policy, object metadata, decrypt/download tests. |
| **DA-LOG-AUDIT** | Confidential/Restricted per field | Log storage encryption + redaction | Dedicated key per log platform. | Field scans, IAM, retention, audit events. |
| **DA-BACKUP-DR** | Restricted | Backup encryption + isolated vault | Key usable under DR procedures. | Key access review, restore drills, retention. |
| **DA-CACHE** | Per cached data | Disk encryption if persistent; TTL/clear controls. | Platform or application encryption if required. | Persistence config, cache access, dump/log tests. |

### 16.3. Threat Scenarios

| Risk ID | Scenario | Control to Prove |
| --- | --- | --- |
| **R-ENC-01** | DB snapshot copied out of account. | Snapshot encryption and independent key access. |
| **R-ENC-02** | Tenant A service role decrypts tenant B objects. | KMS policy/context, application authorization, and per-tenant controls. |
| **R-ENC-03** | Admin can edit key policies and delete audits. | Separation of duties, privileged reviews, immutable/independent logging where appropriate. |
| **R-ENC-04** | Old backups unreadable after rotation. | Key version mapping, restore drills, and retirement gates. |
| **R-ENC-05** | CSV export exposed publicly or retained overdue. | Private storage policy, signed URLs, lifecycle, and effective access tests. |
| **R-ENC-06** | KMS outage halts payroll service. | HA/DR, fail behavior, and recovery tests. |
| **R-ENC-07** | Key compromised yet only alias swapped; data still relies on old key. | Incident rotation plan, rewrap/re-encryption coverage, and retests. |

### 16.4. Sample Findings and Conclusion

Suppose assessment yields:

- Database and snapshots show in-scope runtime encryption evidence.
- Export storage is encrypted, yet **a single service role can decrypt objects for both tenants**.
- Backup jobs succeeded, yet no restore drill ran after rotating the KMS key.
- A key rotation event occurred, yet old objects and wrapped DEKs weren't fully reconciled.
- Logs redact at the main API, yet worker crash dumps are untested.

Appropriate conclusion:

**Encryption state** passes for inspected storage assets; **key authorization and tenant separation** are not fully met; **restore assurance and migration coverage** remain unverified; **log/crash dump coverage** has gaps. One cannot conclude all HR data is protected solely from TDE being enabled on the database.

### 16.5. Remediation Plan

1. **R-ENC-02:** narrow service roles per tenant/workload, verify tenant context from trusted sources, test cross-tenant decrypt denial, and review equivalent permissions.
2. **R-ENC-04:** inventory backups and wrapped DEKs by key version, conduct restore drills before retiring old keys.
3. **R-ENC-07:** determine which keys ciphertexts actually use; plan rewrap/re-encryption and check unmigrated data/backups.
4. **R-ENC-05:** reconcile effective object policies, signed URL TTLs, and lifecycles; test direct download paths.
5. **R-ENC-06:** simulate KMS outages in representative environments, measure availability, and confirm no fail-open behavior.
6. **R-ENC-03:** segregate key administration/usage and protect logs in an appropriate privilege domain; test unauthorized policy edits.

Each action has an owner, deadline, evidence, and verifier. **Do not close a finding simply because an IAM policy PR merged**; re-read effective permissions and run fitting tests.

## 17. Java Example: Illustrative Envelope Encryption

The snippet below demonstrates an architectural pattern: the app asks KMS to generate a DEK, encrypts data with the DEK using AEAD, and stores **ciphertext, nonce, wrapped DEK, and metadata**. It uses abstract interfaces to avoid tying to a single provider; it is not a complete production implementation.

```java
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.SecureRandom;
import java.util.Arrays;

record GeneratedDataKey(byte[] plaintextKey, byte[] wrappedKey) {}

record EncryptedRecord(
        byte[] ciphertext,
        byte[] nonce,
        byte[] wrappedDataKey,
        String keyReference,
        String formatVersion) {}

interface DataKeyProvider {
    GeneratedDataKey generate(String keyReference);
}

final class RecordEncryption {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private final DataKeyProvider keyProvider;
    private final SecureRandom random = new SecureRandom();

    RecordEncryption(DataKeyProvider keyProvider) {
        this.keyProvider = keyProvider;
    }

    EncryptedRecord encrypt(
            String keyReference,
            String tenantId,
            String recordId,
            byte[] plaintext) throws Exception {

        GeneratedDataKey dataKey =
                keyProvider.generate(keyReference);
        byte[] dek = dataKey.plaintextKey();
        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);

        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            SecretKeySpec key = new SecretKeySpec(dek, "AES");
            cipher.init(
                    Cipher.ENCRYPT_MODE,
                    key,
                    new GCMParameterSpec(TAG_BITS, nonce));

            // AAD is authenticated but not encrypted.
            // Values must come from trusted server-side metadata.
            byte[] aad = (tenantId + ":" + recordId + ":v1")
                    .getBytes(java.nio.charset.StandardCharsets.UTF_8);
            cipher.updateAAD(aad);
            byte[] ciphertext = cipher.doFinal(plaintext);

            return new EncryptedRecord(
                    ciphertext,
                    nonce,
                    dataKey.wrappedKey(),
                    keyReference,
                    "v1");
        } finally {
            // Best-effort cleanup; managed runtimes may retain copies.
            Arrays.fill(dek, (byte) 0);
        }
    }
}
```

**Conditions missing before production:** verify key length/algorithm against the crypto baseline; `DataKeyProvider` must invoke KMS via a least-privilege identity; `keyReference` must be a traceable version/ID; each DEK must obey AEAD nonce uniqueness; AAD must come from verified metadata; exception handling must never log plaintext/keys; store format/algorithm/version; verify authentication tags on decryption; control concurrency, retries, memory, and rotation. Here `keyReference` is stored as reference metadata, not key material.

Do not implement wrapping or manage KEKs inside the application when the platform provides a suitable KMS/HSM. Use maintained SDKs/APIs and undergo security reviews.

## 18. Sample Evidence Register for Encryption at Rest

The YAML below is an **assurance record sample**, not a directly deployable cloud configuration:

```yaml
assessment_id: "ENC-ASSURE-HR-2026-Q4"
service: "HR SaaS multi-tenant"
scope:
  environments: ["production-review", "staging-tests"]
  assets: ["DA-DB-HR", "DA-CSV-EXPORT", "DA-BACKUP-DR"]
  tenants: ["tenant-A", "tenant-B"]
  exclusions:
    - "Legacy worker crash dumps lack evidence"
controls:
  - control_id: "ENC-01"
    objective: "In-scope storage is encrypted per baseline"
    design_status: "approved"
    implementation_status: "implemented"
    operating_status: "pass_for_checked_assets"
    evidence_refs: ["EV-DB-01", "EV-STORAGE-02"]
  - control_id: "KEY-02"
    objective: "Workloads only use keys within granted scope"
    design_status: "approved"
    implementation_status: "implemented"
    operating_status: "failed"
    evidence_refs: ["EV-KMS-IAM-03"]
    finding_ref: "FIND-KEY-02"
  - control_id: "DR-01"
    objective: "Restore encrypted data within RTO/RPO"
    design_status: "approved"
    implementation_status: "implemented"
    operating_status: "unverified"
    evidence_refs: ["EV-BACKUP-04"]
    action_ref: "ACT-RESTORE-01"
evidence_manifest:
  - evidence_id: "EV-DB-01"
    type: "runtime_encryption_state"
    source: "Database control plane"
    asset_id: "DA-DB-HR"
    captured_at: "2026-11-28T09:00:00+07:00"
    result: "pass_for_asset"
    storage_ref: "protected-evidence-store:EV-DB-01"
  - evidence_id: "EV-KMS-IAM-03"
    type: "effective_key_permissions"
    source: "KMS/IAM policy and grants"
    asset_id: "DA-CSV-EXPORT"
    captured_at: "2026-11-28T10:00:00+07:00"
    result: "overbroad_decrypt_permission"
    finding_ref: "FIND-KEY-02"
  - evidence_id: "EV-BACKUP-04"
    type: "backup_job_status"
    source: "Backup service"
    asset_id: "DA-BACKUP-DR"
    captured_at: "2026-11-28T11:00:00+07:00"
    result: "backup_created_restore_not_tested"
findings:
  - finding_id: "FIND-KEY-02"
    risk_ref: "R-ENC-02"
    owner_role: "Cloud platform owner"
    verifier_role: "Security QA"
    status: "open"
  - finding_id: "FIND-DR-01"
    risk_ref: "R-ENC-04"
    owner_role: "Operations lead"
    verifier_role: "Assurance reviewer"
    status: "open"
decision:
  risk_owner_role: "HR product risk owner"
  current_residual_risk: "Not reduced for key separation and DR"
  target_residual_risk: "Evaluate after retest and restore drill"
  decision_ref: "DEC-ENC-01"
review_triggers:
  - "Key rotation or revocation"
  - "New storage/backup asset"
  - "IAM policy change"
  - "Security incident"
```

This sample intentionally illustrates how **storage encryption Pass, key permissions Fail, and restore Unverified** can simultaneously be true. Never lump them into a single "Encryption compliant" label.

## 19. Managing Findings and Residual Risk

### 19.1. Findings Must Record Complete Details

An encryption/key finding should contain:

- ID, timestamp, owner, and asset/key reference.
- Data classification, tenant/region/environment, and affected copies.
- Control objective, requirement, risk scenario, and failure mode.
- Raw evidence, source, timestamp, build/config version, expected/actual.
- Exposure scope, assumptions, and unknowns.
- Authorized immediate exposure-reduction actions.
- Remediation owner, deadline, change plan, and retest criteria.
- Post-fix verification outcome and reviewer.
- Current/target residual risk, valid exceptions if any, and decision authority.

### 19.2. Distinguishing Statuses

| Status | Meaning |
| --- | --- |
| **Pass in scope** | Evidence suffices for inspected assets, environments, and time. |
| **Partial** | Some layers/assets pass while others fail or remain uncovered. |
| **Implemented, unverified** | Code/config exists, yet lacks appropriate tests/runtime evidence. |
| **Failed** | Evidence shows control fails to meet criteria. |
| **Unknown** | Insufficient sources/permissions/evidence to conclude. |
| **Not applicable with reason** | Substantiated grounds proving out-of-scope status. |

### 19.3. Current Residual Risk Does Not Drop Because a New Key Was Created

If a new KEK was created yet old data still relies on the old key, **current residual risk** must reflect the active transition state. If decrypt rights are overly broad, do not lower risk simply because a ticket to narrow permissions was opened. Update only once effective states and dependencies are verified, followed by evaluation from the risk owner/authority.

## 20. RACI for Encryption and Key Management

The matrix below is illustrative. **R = Responsible**, **A = Accountable**, **C = Consulted**, **I = Informed**; each activity has one A identifying final accountability.

| Activity | Leadership (LD) | Data/Product Owner (PO) | Security/GRC (SEC) | Platform/Key Owner (KEY) | Engineering (ENG) | QA/Assessor (QA) | Operations/DR (OPS) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Data classification & encryption requirements | I | **A/R** | R | C | C | C | C |
| Select encryption architecture & key boundaries | I | C | **A** | R | R | C | C |
| Create/administer KMS/HSM & key policies | I | C | C | **A/R** | C | C | R |
| Implement encryption for DB/storage/apps | I | C | C | R | **A/R** | C | R |
| Check effective permissions & rotation | I | C | R | **A/R** | C | R | C |
| Build test plans & verify effectiveness | I | C | C | R | R | **A/R** | R |
| Backup/restore & DR drills | I | C | C | R | C | R | **A/R** |
| Remediate technical findings | I | C | C | R | **A/R** | R | R |
| Aggregate assurance & gap reporting | I | C | **A** | R | R | **R** | C |
| Accept residual risk within authority | I | **A** | R | C | C | C | C |
| Risk exceeding product owner authority | **A** | R | R | C | C | C | C |
| Program & resource review | **A** | R | R | R | C | C | R |

In smaller systems, one person may wear multiple hats, yet **conflict-of-interest controls**, peer reviews, and separate authorities for irreversible actions like key destruction remain vital.

## 21. Metrics: Measuring Coverage and Effectiveness, Not Just Toggled Flags

| KPI/KRI | Measurement | Limitations to State |
| --- | --- | --- |
| **Asset encryption coverage** | In-scope assets with runtime encryption evidence / reconciled total in-scope assets. | Quality depends on inventory completeness. |
| **Key permission review coverage** | Critical keys/KEKs with reviewed effective grants and owners / total in-scope keys. | Reviews do not prove negative behavior. |
| **Unauthorized decrypt test coverage** | Critical principal/operation tests run / total scenarios needing verification. | Tests must target real keys/resources/tenants. |
| **Key rotation verification** | Key rotations with version mapping, data coverage, and decrypt/restore tests / total rotations due. | Creating a key version does not mean data migrated. |
| **Backup encryption and restore coverage** | In-scope backups with encryption evidence and passing restore drills / total backup scenarios to test. | Backup job success does not replace restores. |
| **Stale key/config evidence** | Evidence older than change triggers or unrepresentative of runtime. | Cannot auto-score Pass. |
| **Overbroad decrypt grants** | Principal/key grants exceeding criteria, by severity and finding age. | Must weigh blast radius, not just count. |
| **Crypto migration completion** | Objects/DEKs rewrapped/re-encrypted and verified / total objects in migration scope. | Job success counts do not prove per-record state. |
| **Key dependency recovery** | KMS/key access recovery drills vs. RTO/RPO/availability targets. | Applies only to rehearsed scenarios and regions. |
| **Unencrypted or unknown assets** | Failed/unknown assets broken down by data class, owner, region, and age. | Incomplete inventory creates artificially low counts. |
| **Key lifecycle findings** | Overdue rotation/revocation/destruction findings lacking retests. | Ticket Done does not equal verified. |
| **Audit-to-response latency** | Time from key use/policy change event to alert/triage/action. | Misses unlogged events. |

A dashboard reading "100% databases encrypted" can overlook **object exports, backups, snapshots, local files, and overbroad decrypt permissions**. Reports must separate **coverage, key governance, access behavior, recovery, and gaps**.

## 22. Common Mistakes

| Mistake | Why Dangerous? | Better Practice |
| --- | --- | --- |
| Enabling encryption only on the primary database. | Misses backups, exports, logs, caches, and replicas. | Data inventory and full reconciliation of all copies. |
| Assuming encryption enabled means data is safe. | Decrypt/API permissions may be overbroad or return wrong-tenant data. | Check key policies, authorization, and negative tests. |
| Keeping keys in source/configs alongside ciphertext. | Storage/app compromise exposes both data and keys together. | Approved KMS/HSM or key management, separate privileges. |
| Treating Base64 as encryption. | Base64 is mere encoding, providing zero confidentiality. | Use approved cryptographic libraries. |
| Designing custom crypto or using unauthenticated modes. | Prone to nonce, integrity, or protocol bugs. | AEAD and crypto baselines; review implementations. |
| Misusing/reusing nonces. | Can break security guarantees of AEAD like AES-GCM. | Enforce nonce uniqueness, testing, and DEK management. |
| Using one service role to decrypt all tenants. | Large blast radius despite per-tenant metadata. | Least privilege, tenant binding, policies/context, and tests. |
| Thinking rotation auto-re-encrypts all data. | Old ciphertext still relies on old keys/versions. | Distinguish rotation, rewrap, and re-encryption; reconcile. |
| Deleting an alias and assuming the key is destroyed. | Key versions or key copies may persist. | Track platform-accurate key lifecycle and destruction evidence. |
| Disabling a prod key to test a negative case. | Can cause outages or permanent recovery loss. | Use test keys/authorized environments, rollbacks, and approvals. |
| Treating backup success as restore pass. | Lacking permissions/keys/infra still causes restore failure. | Restore drills with dependencies. |
| Ignoring key outage scenarios. | KMS becomes a single point of failure. | HA/DR, failure tests, runbooks, and RTO/RPO. |
| Recording plaintext/keys in logs or evidence. | Creates new leakage vectors. | Redaction, synthetic data, access-controlled evidence stores. |
| Marking uninspected assets N/A. | Hides gaps from coverage metrics. | Mark Unknown/unverified with owner and deadline. |
| Lowering residual risk when remediation merges. | Confuses intent with runtime effectiveness. | Retest and verify effective state before concluding. |

## 23. Practical Exercise: Assessing Encryption at Rest for a Payment Service

**Context:** a multi-tenant payment platform stores customer profiles, beneficiary accounts, transactions, and audit events. Architecture includes a managed database, object storage for statements, message queues, caches, cross-region DR backups, KMS, and an analytics system. During review, the team discovers:

- The database and snapshots have encryption enabled.
- Object storage uses provider-managed keys; one application role can read all tenants.
- Backups use customer-managed keys, yet no restore drill ran after the latest rotation.
- Analytics exports store temporary files on an uninventoried volume.
- Retry job logs may write transaction payloads.
- A team proposed crypto-erasure upon tenant closure without inventorying copies.
- A key administrator can edit policies and delete audit logs under the same role.

### Tasks

1. **Build an inventory:** at least 10 data assets/copies with classification, storage layer, environment, tenant, key ref, owner, and retention.
2. **Threat model:** write at least six scenarios covering compromise, key misuse, data copies, restore failure, and tenant crossover; distinguish what encryption mitigates from what needs other controls.
3. **Design key hierarchy:** describe DEK/KEK/KMS/HSM, shared vs. per-tenant keys, workload identities, and policies. State blast radius/operational trade-offs.
4. **Specify rotation:** separate KEK rotation, DEK rotation, rewrap, and re-encryption; state coverage, rollback, and old-key retirement criteria.
5. **Test plan:** at least 10 tests from ENC-T01 through ENC-T14, covering unauthorized decrypt, AAD mismatch, key policy drift, restore, and log leakage.
6. **Evidence manifest:** write YAML with scope, source, time, environment, build/config, result, limitations, findings, and protected storage refs.
7. **Classify status:** which assets are Pass, Partial, Failed, Unverified, or N/A with justification; do not merge all layers into one label.
8. **Remediation:** define immediate actions for the overbroad decrypt role and payload logging; specify owners, due dates, retests, and incident criteria.
9. **Crypto-erasure:** build a pre-action dependency and approval checklist; distinguish disabling, revoking, retiring, and destroying keys.
10. **Report:** present current/target residual risk, backup/restore gaps, key blast radius, and evidence limitations to the risk owner.

**Pass criteria:** an independent reviewer can trace from **asset → threat → encryption/key control → effective permission → test/evidence → finding → remediation/retest → residual risk → decision**, understanding precisely what is encrypted and what remains unproven. Never use real keys, tokens, or customer data in the exercise.

## 24. Self-Check Questions

**1. Does database encryption stop an API from returning wrong-tenant data?**  
No. Database/TDE protects data at the storage tier; the API still needs authorization by principal, tenant, and object.

**2. How do DEK and KEK differ?**  
A DEK encrypts data; a KEK or wrapping key protects the DEK. Envelope encryption separates the roles and enables key hierarchy management.

**3. Why are KMS policies part of encryption assurance?**  
Because principals authorized to invoke decrypt determine who can actually read plaintext. Overbroad key policies diminish encryption's value.

**4. Does rotating a KEK always require re-encrypting payloads?**  
No. DEKs can simply be rewrapped; changing DEKs or formats may require re-encryption. You must inventory and test per migration type.

**5. Does encryption at rest protect plaintext in memory?**  
No. When applications decrypt for processing, plaintext resides in memory and can expose via dumps, logs, or runtime compromise.

**6. Why must backups be tested alongside key dependencies?**  
Because backups can exist yet remain undecryptable if keys, IAM, metadata, or KMS are unavailable in DR.

**7. Do per-tenant keys guarantee tenant isolation on their own?**  
No. Applications still require trusted tenant binding, authorization, KMS policies, and cross-tenant tests; a broad service role can still decrypt multiple tenants.

**8. Does hashing evidence prove runtime encryption is accurate?**  
No. Hashes only help detect artifact alteration post-reference; trusted runtime sources, scope, and collection methods are still needed.

**9. Does crypto-erasure mean erasing every plaintext copy?**  
No. You must verify all keys/backups/wrapped DEKs and plaintext copies in caches, exports, logs, and downstream systems. Conclude only within proven scope.

**10. When can an old key be retired post-rotation?**  
Once all legitimate dependent ciphertexts/DEKs/backups are verified migrated or otherwise dispositioned, restore tests pass, and authorized personnel approve.

**11. During a KMS outage, should encryption be bypassed to keep services running?**  
No. Fail securely and execute approved availability/DR plans with limits, audits, and testing; do not open plaintext pathways on your own.

**12. What proves an encryption at rest control is effective?**  
A combination of full-scope inventory, runtime encryption state, key lifecycle/permissions, positive/negative tests, restore/rotation evidence, provenance, and remediation outcomes.

## 25. Summary

**Encryption at rest is a control protecting stored data, yet effectiveness depends on asset scope, cryptographic implementation, and the entire key lifecycle.** Inspect databases, volumes, objects, exports, logs, caches, snapshots, backups, and third-party copies; distinguish encryption layers from plaintext read access; design DEKs/KEKs and KMS/HSM; govern generation, usage, rotation, revocation, recovery, and destruction; and safeguard availability and restorability.

In **SECURITY_SECURITY_ASSURANCE**, evidence-backed conclusions must follow **data inventory → threat/risk → encryption requirement → architecture/key design → runtime configuration and effective permissions → negative/positive tests → rotation/restore evidence → finding/remediation/retest → residual risk → decision and continuous monitoring**. An "Encryption enabled" flag is merely a single observation. Only when in-scope data, key usage rights, and operational behavior are all verified can an organization stand behind its actual data protection posture across development and operations.
