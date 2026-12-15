# Encryption at Rest

## Learning Objectives

After this lesson, you will be able to:

- Explain encryption at rest and identify which data needs protection while stored.
- Distinguish disk encryption, storage-layer encryption, database encryption, field-level encryption, and backup encryption.
- Design models using data encryption keys (DEKs), key encryption keys (KEKs), and envelope encryption.
- Manage keys across creation, storage, permissioning, usage, rotation, revocation, and destruction.
- Evaluate the role of KMS, HSM, access control, auditing, and separation of duties.
- Test recovery capabilities, handle key incidents, and verify data protection coverage.

## 1. What Is Encryption at Rest?

Encryption at rest transforms data stored on a device or storage service into an unreadable form without the proper decryption key. The goal is to reduce the risk of an attacker reading data if they obtain a copy of a disk, snapshot, backup, object, file, or storage medium.

Stored data exists in many places:

- Operating system disks, server volumes, container volumes, and mobile devices.
- Databases, data warehouses, caches, search indexes, and message brokers with persistent storage.
- Object storage, file shares, archives, snapshots, and backups.
- Logs, telemetry, crash dumps, exports, reports, and temporary files.
- Secret stores, configurations, database clones, and staging data.
- Artifacts, packages, image layers, and data stored in CI/CD systems.

Encryption at rest protects data while residing on storage media or in copies extracted outside normal access environments. When applications read data, it is typically decrypted for processing. Therefore, encryption at rest does not stop authorized users or services from reading data, does not replace authorization, and does not fully defend against a compromised runtime workload actively accessing decrypted data.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, storage locations and data copies must be treated as assets in the attack surface. An encrypted database can still leak via exports, backups, logs, or snapshots lacking equivalent policies. Analysis must trace data from creation, storage locations, copies, authorized readers, and recovery workflows.

## 2. Protection Goals and Limitations

Encryption at rest can mitigate risks such as:

- Attackers acquiring disks, devices, snapshots, or backups without possessing the keys.
- Personnel or providers accessing raw storage media directly outside the application layer.
- Data copies being misplaced or shared unexpectedly.
- Devices being lost, decommissioned, or repurposed before secure data erasure.
- Temporary files, exports, or archives being copied out of primary storage.

Encryption at rest does not automatically resolve cases where:

- An application or account authorized to read data is compromised.
- An attacker obtains both encrypted data and the key or KMS access privileges.
- Data leaks through APIs, screens, logs, decrypted caches, or unencrypted exports.
- Authorized insiders misuse data.
- Data is tampered with if the encryption scheme lacks integrity authentication or the application skips integrity checks.
- Keys are lost, rendering data unrecoverable.

Consequently, encryption at rest must work alongside data classification, access controls, key management, auditing, backups, runtime protection, and data deletion processes.

## 3. Scoping Data Requiring Encryption

Before choosing technologies, map data and its copies:

1. Identify data types and sensitivity levels: public, internal, personal, financial, trade secrets, credentials, or contractually regulated data.
2. Identify where data is created, processed, stored, and transmitted across services.
3. List all copies: replicas, caches, snapshots, backups, exports, archives, logs, search indexes, and temporary files.
4. Identify who can access data, who can access keys, and which intermediate systems can decrypt.
5. Determine retention periods, geographic regions, recovery requirements, and deletion timelines.
6. Document responsibilities across application teams, platform teams, cloud providers, DBAs, and key management teams.

### Encryption scope matrix

| Data/Storage Type | Questions to Verify | Common Controls |
|---|---|---|
| Disk/volume | Is the entire volume encrypted and the key protected? | Full-disk or volume encryption. |
| Database | Are data files, transaction logs, temp files, replicas, and snapshots protected? | TDE, storage encryption, or field-level encryption. |
| Object/file storage | Do objects, versions, multipart uploads, and replicas share the same policy? | Server-side encryption or client-side encryption. |
| Backup/archive | Are backups independently encrypted and are keys recoverable? | Backup encryption, controlled key escrow, and immutable backups. |
| Log/telemetry | Do logs contain tokens, personal data, or sensitive contents? | Data minimization, storage encryption, access controls, and retention. |
| Cache/search index | Do decrypted copies exist in caches or indexes? | Storage encryption, field minimization, and TTLs. |
| Temp/export files | Where are files written, how long do they persist, and how are they deleted? | Encrypted temporary storage, access controls, and proper secure deletion. |
| Secret/configuration | Are secrets stored in plaintext inside files, repos, or state? | Secret managers, envelope encryption, and auditing. |

Never assume "database encryption is enabled" means every copy is protected. Check exact platform feature coverage and verify snapshots, exports, replicas, logs, and backups.

## 4. Layers of Encryption at Rest

### 4.1 Disk and volume encryption

Block-device encryption protects data on volumes or physical drives. The OS or platform handles decryption when the volume is mounted and used. This suits server disks, laptops, VMs, and cloud volumes.

Its advantage is minimal application changes and broad file coverage. However, decrypted data remains readable by processes or principals authorized on the host. Volume encryption also does not cover exports, logs shipped elsewhere, or copies created at the application layer.

### 4.2 Storage- or service-layer encryption

Object storage, file services, managed databases, and cloud platforms commonly offer server-side encryption. The provider encrypts data before writing to storage and manages part of the key lifecycle depending on configuration choices.

Benefits include broad coverage, easy integration, and automatic application to new objects. Verify default encryption, behavior on legacy objects, replication, cross-region copies, versioning, snapshots, and exports. Identical feature names across providers do not guarantee identical coverage.

### 4.3 Database encryption

Transparent Data Encryption (TDE) or equivalent encrypts data files, transaction logs, and certain database storage components. Applications normally do not need query changes. Explicitly verify whether temp files, dumps, backups, replicas, logs, caches, and exports are included.

TDE does not stop users with SQL permissions from reading data via valid queries. When requirements demand limiting DBAs or platform admins from reading specific sensitive fields, application-layer or field-level encryption with keys separated from the database may be necessary.

### 4.4 Application-layer or field-level encryption

The application encrypts certain fields before writing to a database or storage. This can restrict users holding raw storage access from reading plaintext. In return, the application must manage keys, nonces/IVs, versions, rotation, searching, and processing of encrypted values.

Field encryption can impact sorting, filtering, indexing, joins, and analytics. If search is required, design dedicated handling; never invent deterministic or searchable encryption schemes without assessing pattern leakage and inference risks.

### 4.5 Backup and archive encryption

Backups often hold broad data scopes, persist long-term, and replicate across environments. Encrypt backups upon creation, protect keys separately, restrict restore permissions, and test recovery. Snapshots or archives shared with other teams must retain policies and metadata regarding origin, expiration, and sensitivity.

## 5. Key Model: DEKs and KEKs

Secure encryption depends on key management. A common model involves:

- **Data Encryption Key (DEK):** key used directly to encrypt data or a unit of data.
- **Key Encryption Key (KEK):** key used to encrypt/wrap DEKs. KEKs are typically managed inside a KMS or HSM.
- **Ciphertext:** encrypted data.
- **Wrapped DEK:** a DEK encrypted by a KEK so it can be stored alongside metadata or data.

Envelope encryption works as follows:

1. An application or service requests the KMS to generate or provide a suitable DEK.
2. It uses the DEK to encrypt data with an approved algorithm.
3. It uses a KEK in the KMS to wrap the DEK.
4. It stores the ciphertext, wrapped DEK, key identifier, algorithm/version, and required metadata.
5. On read, an authorized principal asks the KMS to unwrap the DEK; the DEK decrypts the data.
6. Clear the DEK from memory once no longer needed; avoid writing plaintext DEKs to logs, temporary files, or crash dumps.

```mermaid
flowchart LR
    A[Plaintext data] --> B[DEK]
    B --> C[Encrypt data]
    A --> C
    C --> D[Ciphertext]
    B --> E[KEK in KMS/HSM]
    E --> F[Wrapped DEK]
    D --> G[(Storage)]
    F --> G
    G --> H[Authorized reader]
    H --> I[KMS unwrap DEK]
    I --> J[Decrypt in application]
    G --> J
```

Envelope encryption separates data keys from root keys. Separate DEKs can be created per object, tenant, database, or dataset to bound blast radius. Key granularity must balance isolation, operational overhead, performance, and key inventory size.

### Metadata to store alongside ciphertext

Store enough metadata to decrypt and validate proper context:

- Key ID or key version (never store a plaintext KEK).
- Algorithm and encryption format version.
- Nonce/IV and authentication tag as required by the algorithm.
- Wrapped DEK and encryption context if supported by the KMS.
- Tenant, object, or purpose identifiers needed to bind context.
- Schema or format version to support migrations.

Metadata must not disclose secrets. With AEAD, fields needing binding without encryption can be placed in Additional Authenticated Data (AAD) per library and protocol design.

## 6. Choosing Algorithms and Encryption Modes

Prefer modern algorithms, maintained libraries, and modes fitting the data type. For application data encryption, authenticated encryption such as AES-GCM or ChaCha20-Poly1305 is commonly used when properly supported by libraries and platforms. These modes provide both confidentiality and integrity authentication for ciphertext.

For block-device encryption, platforms may use modes built for sector or block storage, such as XTS. Understand that XTS protects block confidentiality yet does not inherently provide data integrity authentication; never substitute it for AEAD at the application layer.

Practical principles:

- Never design custom cryptographic algorithms, modes, or protocols.
- Never use ECB for data with repeating patterns.
- With AEAD, ensure nonces/IVs are never reused under the same key per algorithm requirements.
- Use crypto libraries with safe APIs, explicit error handling, and clear nonce management.
- Never hardcode keys or store keys alongside ciphertext when separation of privilege is needed.
- Verify integrity during decryption; reject data with invalid authentication tags.
- Select key sizes and algorithms per organizational baselines, platform standards, and applicable regulations.
- Evaluate performance, compatibility, and algorithm agility plans across the data lifecycle.

Do not invent arbitrary algorithms or key sizes in implementation specs without consulting standards and target platforms. Use approved configurations and official documentation for the active library/KMS.

## 7. KMS, HSM, and Separation of Duties

A Key Management Service (KMS) provides APIs for creating, storing, wrapping, unwrapping, rotating, and auditing keys. A Hardware Security Module (HSM) protects key operations inside dedicated hardware. Depending on the platform, a KMS may be backed by HSMs or offer tiered protection levels.

When designing KMS/HSM usage, determine:

- Who can create, import, disable, enable, rotate, schedule deletion, or use keys.
- Which principals may encrypt/decrypt or wrap/unwrap; constrain by key, resource, tenant, and encryption context.
- Which applications may call KMS and under what conditions.
- Whether key administration is separated from data administration and application operations.
- Where audit events go, who can delete logs, and retention duration.
- Break-glass procedures, dual-control approvals, and recovery when KMS or a region fails.
- Whether keys are backed up, replicated, or escrowed per policy.

### Principle of separation of duties

Storage administrators do not inherently need decryption rights. Application operators may need rights to use a specific key without rights to administer or delete it. KMS administrators should not automatically hold permissions to read application data. Separating roles reduces the risk that a single compromised account can both retrieve ciphertext and exercise decryption privileges.

Encryption contexts or policy conditions can bind key usage to an account, tenant, workload, or resource type. Verify that the KMS actually enforces those conditions and that applications cannot arbitrarily supply fake contexts to bypass policies.

## 8. Key Lifecycle

Keys must be managed from creation through destruction:

1. **Creation:** use KMS/HSM or approved entropy sources; assign owner, purpose, scope, and metadata.
2. **Distribution:** distribute keys or usage rights only over authenticated channels to authorized principals; never send keys over email, chat, or logs.
3. **Storage:** keep KEKs inside KMS/HSM; keep plaintext DEKs in memory for the shortest duration possible.
4. **Usage:** restrict encrypt/decrypt by workload, data, environment, and purpose.
5. **Monitoring:** audit operations, alert on anomalous usage, and review permissions periodically.
6. **Rotation:** generate new key versions, migrate data, or re-wrap DEKs as planned.
7. **Revocation/Disabling:** block key usage upon suspected leaks or when principals no longer need it.
8. **Destruction:** delete keys only after confirming no remaining decryption needs, retention, or legal holds; understand KMS deletion waiting periods.

### Rotation vs. re-encryption

If a KEK is rotated, DEKs can be re-wrapped with the new KEK without re-encrypting all underlying data, depending on the envelope model and KMS. If a DEK is rotated, data encrypted with the old DEK must be decrypted and re-encrypted or transitioned per design. Rotating a key does not automatically re-encrypt existing ciphertext under the new key.

Retain key versions and metadata sufficient to read legacy data throughout retention periods. Never delete old keys before confirming data, backups, archives, and replicas have migrated or aged past retention.

## 9. Backups, Snapshots, Replicas, and Recovery

Backups are part of encryption-at-rest scope. A complete strategy must answer:

- Which key encrypts backups, and in which account or system does that key live?
- Which principals hold create, read, download, share, and restore permissions on backups?
- Do automated snapshots, cross-region copies, and exports inherit encryption policies?
- Are keys available when restoring in a DR region or account?
- Do backup keys depend on the same account that could be compromised alongside production?
- Can recovery succeed while the primary KMS is unavailable?
- Are restores and integrity checks tested periodically?

Separate backup creation permissions from backup deletion permissions; use immutable or retention locks where appropriate. Isolate recovery keys or accounts from production admin paths so an attacker cannot wipe both live data and recovery capabilities.

An encrypted backup whose key is inaccessible during recovery fails recovery objectives. Restore drills must verify KMS permissions, key versions, encryption contexts, data formats, and that applications can read decrypted data.

## 10. Encryption by Storage Type

### 10.1 Cloud object storage

- Enable default encryption and audit pre-existing objects created before the policy took effect.
- Choose provider-managed or customer-managed keys per control and audit requirements.
- Restrict object read permissions, key usage permissions, and bucket policy modification permissions.
- Verify replication, versioning, inventory reports, access logs, and exports carry equivalent protection.
- Use bucket or organization policies to reject uncompliant uploads when supported by the platform.
- Audit public access and cross-account sharing independently of encryption.

### 10.2 Databases and data warehouses

- Verify data files, transaction logs, temp storage, replicas, snapshots, and backups.
- Separate application, DBA, backup operator, and key administrator roles.
- Use field-level encryption for fields needing stronger protection than TDE, balancing query and performance impacts.
- Restrict export, dump, and snapshot creation permissions; audit these actions.
- Exclude sensitive plaintext from query logs, slow logs, error reports, or telemetry.
- Test rotation and restores on clones before applying to production.

### 10.3 Filesystems, disks, and container volumes

- Enable encryption for volumes and devices holding sensitive data.
- Check ephemeral disks, swap, hibernation files, crash dumps, and temporary files.
- Protect unlock keys and boot processes; avoid storing decryption credentials next to volumes.
- Use volume encryption for persistent volumes and check snapshots/clones.
- Do not assume container images or writable layers share volume protections; check registries, node storage, and runtime caches.
- When decommissioning or repurposing devices, apply appropriate cryptographic erasure or secure sanitization procedures.

### 10.4 Logs, caches, and exports

- Minimize or redact sensitive data from logs before storage.
- Encrypt log storage and restrict query/download permissions.
- Set TTLs, access controls, and encryption for caches holding sensitive data.
- Generate exports in encrypted staging areas with restricted recipients and automatic expiration.
- Track data copies generated by BI, analytics, support, and troubleshooting.

## 11. Provider-Managed, Customer-Managed, and Client-Side Encryption

| Model | Who Manages Root Key | Characteristics | Considerations |
|---|---|---|---|
| Provider-managed key | Service provider | Easy to deploy, often enabled by default with low key-ops overhead. | Control, auditing, and policy options may be constrained by the service. |
| Customer-managed key (CMK/CMEK) | Customer manages policies/lifecycle in KMS; provider runs KMS infrastructure. | Stronger control over key usage, rotation, disabling, and auditing. | Misconfigured policies or key deletion can disrupt all dependent data. |
| Bring your own key (BYOK) | Customer generates or imports key material via supported mechanisms. | Enables control over key generation origin or compliance rules. | Must protect import procedures, backups, rotation, and compatibility. |
| Hold your own key (HYOK) | Customer retains keys in external systems and grants decryption by design. | Can reduce reliance on the provider's KMS. | Increases complexity, latency, availability risks, and operational burden. |
| Client-side encryption | Client application encrypts before sending to the service. | Storage provider sees ciphertext only. | Harder to search, share, recover, and manage keys across devices. |

No single model is universally best. Choose based on data classification, threat model, control requirements, operational capacity, recovery needs, and shared responsibility.

## 12. Practical Example: Encrypting Object Storage with Envelope Encryption

An application stores customer records in object storage. The requirement is that only workloads belonging to the profile service may decrypt them; storage admins can manage objects without inherently holding plaintext read rights.

Design flow:

1. The profile service's workload identity is authenticated and permitted only to call encrypt/decrypt on a specific KMS key.
2. The application requests a DEK; KMS returns a plaintext DEK for in-memory use and a wrapped DEK.
3. The application encrypts record content with AEAD, passing relevant metadata as AAD.
4. The application stores ciphertext, nonce, tag, wrapped DEK, key ID/version, and object metadata.
5. On read, the application checks user permissions on the record before asking KMS to unwrap the DEK.
6. The application verifies the authentication tag and decrypts; if invalid, it rejects the data and logs an audit event.
7. When rotating the KEK, re-wrap DEKs per procedure; when rotating DEKs, re-encrypt ciphertext in a controlled migration.

```mermaid
sequenceDiagram
    participant App as Profile service
    participant KMS
    participant Store as Object storage
    App->>KMS: Generate DEK / request wrap DEK
    KMS-->>App: Plaintext DEK + wrapped DEK
    App->>App: AEAD encrypt data
    App->>Store: Ciphertext + wrapped DEK + metadata
    Store-->>App: Ciphertext + wrapped DEK
    App->>KMS: Unwrap DEK (authorized principal)
    KMS-->>App: Plaintext DEK
    App->>App: Verify tag and decrypt
```

This example still requires application-level authorization checks. If a user holds permission to read a record via the API, the application decrypts and returns it. Encryption at rest does not prevent a valid user account or compromised application from reading data that principal is authorized to access.

## 13. Access Control and Key Auditing

KMS policies should follow least privilege:

- Separate `Encrypt`, `Decrypt`, `GenerateDataKey`, `ReEncrypt`, `Describe`, `Rotate`, `Disable`, and `ScheduleKeyDeletion` by role.
- Constrain by specific resource/key, account, region, environment, workload identity, and encryption context.
- Avoid wildcard decrypt permissions across all applications or ops teams.
- Use short-lived credentials and workload identities; avoid static access keys in configs.
- Require multi-party approvals for destructive or critical changes where supported by the platform.
- Ship audit logs to an independent system; restrict who can disable logging or delete logs.
- Alert on unusually high decrypt volumes, new principals using keys, key policy changes, and deletion operations.

Audit events should record principal, key ID, operation, timestamp, caller source, and outcome. Avoid logging key material, plaintext, or sensitive data. During investigations, correlate KMS audits with storage, database, and application access logs to determine who obtained ciphertext and also exercised decryption rights.

## 14. Handling Key Incidents

When suspecting a key leak or abuse of key permissions:

1. Identify key ID/version, key type, dependent data, and workloads.
2. Preserve audit logs and determine principal, timestamp, operation, and access scope.
3. Assess whether to immediately disable the key or revoke permissions; forecast impact on apps, backups, and restores.
4. Generate a new key or key version via a tested procedure.
5. Re-wrap DEKs or re-encrypt data based on exposure level; do not assume rotating a KEK automatically handles all DEKs.
6. Revoke abused credentials and policies; check copies, exports, snapshots, and already-decrypted data.
7. Test read/write, restore, and integrity using the new key.
8. Destroy the old key only after confirming retention, legal hold, and recovery needs.

If only one principal should no longer use a key, narrowing policies may suffice instead of re-encrypting all data. If key material itself leaked, assess all ciphertext protected by that key and execute corresponding key replacement. Decisions must rest on incident evidence and recovery readiness.

## 15. Testing Encryption at Rest

Testing should cover configuration, permissions, integrity, and recovery:

| Test Category | Test Case | Expected Result |
|---|---|---|
| Coverage | Create objects, snapshots, backups, exports, and replicas. | All in-scope copies are encrypted per policy. |
| Unauthorized access | Storage principal lacking decrypt permission attempts to read plaintext. | Cannot obtain plaintext or invoke KMS unauthorized. |
| Key policy | Workload outside the service attempts to call decrypt. | KMS denies and logs audit event. |
| Integrity | Tamper with ciphertext, nonce, tag, or AAD. | Decryption fails; application does not return corrupted data. |
| Rotation | Rotate KEK/DEK in a test environment. | New and legacy data remain readable per plan; key versions tracked. |
| Backup restore | Restore backup in a DR environment or region. | Required permissions and keys exist; restored data is readable. |
| Key disable/deletion | Simulate disabling or scheduling key deletion. | Behavior and alerts fire accurately; no accidental loss of recovery. |
| Audit | Perform encrypt/decrypt and policy changes. | Logs capture principal, key, operation, timestamp, and outcome. |
| Performance | Measure latency, throughput, and KMS quotas. | Within operational targets; safe key caching used if required by design. |

Do not rely solely on an "encryption enabled" badge in a console. Verify new data, legacy data, copies, policies, and behavior when permissions or keys are missing.

## 16. Common Mistakes

| Mistake | Why It Is Dangerous | Improvement |
|---|---|---|
| Treating disk encryption as sufficient | Backups, exports, logs, and snapshots may sit outside coverage. | Map all copies and verify every storage layer. |
| Storing keys next to ciphertext | Someone stealing a copy also steals the key. | Isolate KEKs in KMS/HSM and restrict usage rights. |
| Using one key for all apps | One compromised key impacts multiple systems and tenants. | Scope keys by workload, environment, and data. |
| Rotating keys and immediately deleting old ones | Legacy backups or archives may become unreadable. | Inventory dependent data and test migration/restore before destruction. |
| Assuming KMS replaces authorization | Principals with decrypt rights can still read data out of purpose. | Pair KMS policies with app- and storage-level authorization. |
| Not testing backup restores | Ciphertext exists without accessible keys or metadata to recover. | Conduct regular restore drills including KMS/key versions. |
| Rolling your own crypto | Easy to misuse nonces, tags, key derivation, or error handling. | Use maintained, reviewed cryptographic libraries and APIs. |
| Logging plaintext or keys | Logs become a data and key leak vector. | Sanitize, restrict logs, and inspect telemetry. |
| Treating encryption at rest as runtime protection | Data is decrypted when applications use it. | Combine with least privilege, isolation, monitoring, and data access controls. |

## 17. Encryption-at-Rest Review Checklist

- [ ] Data is classified and all storage locations and copies are mapped.
- [ ] In-scope volumes, databases, objects, files, caches, logs, snapshots, exports, and backups are evaluated.
- [ ] Encryption model matches threat model and data requirements.
- [ ] Approved algorithms and libraries are used; nonces/IVs and authentication tags are handled properly.
- [ ] DEKs and KEKs are separated; root keys are protected in appropriate KMS/HSM.
- [ ] Key policies restrict principal, operation, resource, environment, and encryption context.
- [ ] Storage permissions, decrypt permissions, and key administration permissions are separated.
- [ ] Key lifecycle includes owner, rotation, revocation, backup, and destruction procedures.
- [ ] Backups/replicas/DR have required keys and metadata for recovery.
- [ ] Audit logs and alerts track key usage and policy changes.
- [ ] Tests for unauthorized access, tampering, rotation, and restore pass.
- [ ] Plaintext and key material are excluded from logs, temporary files, and unprotected artifacts.
- [ ] Exceptions have justification, compensating controls, owner, and review deadline.

## 18. Self-Check

**Scenario 1:** A database has TDE enabled. Can we conclude backup exports are protected identically to the database?

**Suggested answer:** No. Verify whether backups/exports are encrypted separately, which key is used, who holds download/restore rights, and where copies are stored. TDE may not cover all export formats or copies.

**Scenario 2:** An object is encrypted with a DEK, and the DEK is wrapped by a KEK in KMS. Can a storage administrator read plaintext solely via object read permissions?

**Suggested answer:** No, if separation is designed properly and the storage admin cannot unwrap DEKs or call decrypt. Still, verify KMS permissions, workload identities, and which principals the application returns plaintext to.

**Scenario 3:** An organization rotates its KEK. Must it always decrypt and re-encrypt all data?

**Suggested answer:** Not always. With envelope encryption, DEKs can be re-wrapped under the new KEK without re-encrypting ciphertext, depending on architecture and KMS. If a DEK was compromised or needs replacement, data may require re-encryption. Preserve readability of legacy data during transition.

**Applied exercise:** Pick a system storing records, transaction data, or logs. Trace data from plaintext into database/object storage, backups, snapshots, and exports. Identify encryption layers, DEKs/KEKs, principals permitted to decrypt, auditing, and rotation procedures. Design at least five tests covering unauthorized reads, ciphertext tampering, key rotation, backup restore, and KMS permission loss; specify evidence to collect.

## Conclusion

Encryption at rest reduces the risk of data disclosure when storage copies are extracted from protected environments, yet effectiveness depends on coverage scope and key management. Trace data across databases, objects, volumes, logs, caches, snapshots, and backups; separate DEKs from KEKs; restrict decryption privileges; maintain auditing; and test recovery. Encryption is only one layer of data protection and must be combined with authorization, runtime protection, copy management, and key incident response.
