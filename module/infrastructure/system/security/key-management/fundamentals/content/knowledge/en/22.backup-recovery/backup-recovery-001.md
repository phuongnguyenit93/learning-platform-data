# What is Key Backup

In the **Backup and recovery** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module, this lesson explains how to create and protect backup copies of cryptographic keys so they can be restored in the event of loss, hardware failure, accidental deletion, or a disaster in an operating region. This is part of the key management lifecycle: keys must be generated, stored, and used securely, while maintaining an appropriate recovery plan for as long as data or services still depend on those keys.

## 1. The Concept of Key Backup

**Key backup** is the process of creating, protecting, and maintaining a recoverable copy of a cryptographic key, or an equivalent recovery mechanism provided by a KMS/HSM. The copy may contain encrypted key material (wrapped key), be stored in a secure backup device, or be maintained as a replica managed by the service. The goal is to restore the exact key required when the active copy is lost or inaccessible.

Cryptographic keys play a special role because encrypted data is usually unreadable without the corresponding key. A data backup may remain intact yet become useless if the sole decryption key is deleted or misplaced. Conversely, retaining the key without retaining the ciphertext cannot recover lost data either. Therefore, a backup and recovery plan must treat data, keys, and their interdependent components as a single system.

Key backup is not simply copying a file containing a key. The copy must be protected against unauthorized access, modification, and destruction; at the same time, the organization must have sufficient information, permissions, and hardware to restore it. Simply storing a copy without keeping the key needed to unwrap that copy, lacking KMS/HSM access permissions, or not knowing which key version protected the data will prevent the backup from providing practical recoverability.

### Distinguishing Backup from Related Concepts

| Concept | Purpose | Key Distinctions |
|---|---|---|
| Key backup | Restore a key when the active copy is lost or corrupted | Must preserve both the copy and the entire dependency chain to unwrap, verify, and use the key |
| Key replication | Maintain service availability from a copy in another system or region | Replication usually synchronizes changes; deletions or misconfigurations can propagate to replicas. It does not automatically provide historical recovery points |
| Key rotation | Replace the current key with a new key per policy or upon risk | Rotation creates or activates a new key; backup helps restore old keys while they are still permitted for use |
| Key escrow | Deposit or store a copy of a key under the control of a designated party/individual | Escrow is a custody and access governance model; it may be part of a backup plan but has distinct objectives and constraints |
| Data backup | Restore data and application state | Does not guarantee recovery of the key needed to decrypt that data |

A system can use replication and backup simultaneously. Replicas help fail over operations to another region when the primary region experiences an outage; versioned backups with retention policies help restore state prior to accidental deletion, data corruption, or misconfiguration.

## 2. Why Key Backup is Needed

Losing a key can cause different consequences depending on its intended purpose:

- **Data encryption keys:** if a decryption key is lost, stored data may become permanently inaccessible, even if the ciphertext still exists and is uncorrupted.
- **Key Encryption Keys (KEK):** if a KEK used to wrap DEKs is lost, the wrapped DEKs may no longer be unwrapped. This can impact a large number of records or files at once.
- **Asymmetric decryption keys:** if a system needs a private key to decrypt legacy data, losing the key can render past messages or archives unreadable.
- **Digital signing keys:** losing a private key can disrupt new signing operations. However, if a private key is exposed or improperly restored, an attacker can forge signatures. Therefore, backing up signing keys must be carefully weighed against policy and the trust model.
- **Root keys or HSM domain keys:** without a recovery mechanism, the organization may lose access to many keys protected beneath them.

Appropriate backups reduce the risk of service disruption, loss of ability to decrypt long-term archived data, and dependence on a single device or single region. They also support disaster recovery plans, though they are only effective when recovery time and recoverable data scope meet business requirements.

## 3. What Needs to be Protected in a Key Backup

What needs to be backed up depends on the key type, implementation approach, and security policy. A recovery package usually requires more than just key material:

| Component | Role in Recovery |
|---|---|
| Key material or recoverable representation | Provides the secret/private key itself, or a reference to a KMS/HSM-managed recovery mechanism |
| Key ID and version | Identifies the exact key referenced by the application or data |
| Algorithm, key length, and intended usage | Helps verify that the restored key has the right type and function |
| State and timestamps | Indicates whether the key is active, expired, revoked, or retained solely for decrypting historical data |
| Wrapping information | Identifies which key wrapped the backup and how to recover that wrapping key |
| KMS/HSM information | Records the tenant, security domain, device, or service required for the recovery procedure |
| Policies and access permission references | Supports restoring usage permissions under the principle of least privilege |
| Certificates, public keys, or fingerprints | Supports verifying the identity and integrity of asymmetric keys |
| Encrypted data and wrapped DEKs | Required in envelope encryption systems so data and data keys can be recovered together |

Metadata is not secret like key material, yet it must still be protected against tampering. If a backup is tagged with the wrong key ID, version, or intended usage, the system may restore the wrong key or reject valid data.

Some types of keys do not need or should not be backed up. Very short-lived session keys, derived keys that can be safely regenerated from root inputs, or keys used only for a single communication session can usually be freshly generated when a new session begins. The decision must be based on whether data will need to be decrypted later, key regenerability, retention periods, and organizational policy.

Public keys generally do not need to be kept secret, but they still need to be stored and integrity-verified to validate signatures or maintain the trust chain. Private keys and symmetric keys require stricter protection because anyone obtaining them can decrypt data or perform cryptographic operations on behalf of the system.

## 4. Key Backup Implementation Approaches

There is no single backup method that applies to every type of key. The implementation must fit where the key is generated and stored.

### 4.1. Software Key Backup

For keys managed in software that are permitted to be exported, the system can create an encrypted export. The key material must be wrapped with an independent backup protection key, commonly called a backup wrapping key. This protection key should be stored in an HSM or a separate security domain with strict access controls.

Do not export keys in plaintext into shared folders, emails, source code management systems, logs, or regular server backups. If the workflow must pass through temporary memory, restrict access permissions, lifetime, and disk paging; once completed, securely erase it according to platform mechanisms.

### 4.2. Key Backup in an HSM

HSMs are typically designed to restrict exporting key material. For non-exportable keys, the organization must use backup/restore mechanisms supported by the HSM vendor, such as encrypted backups bound to a security domain or compatible device. Restoration may require a replacement device, a backup domain key, multiple administrators, or a threshold confirmation workflow.

Do not assume that synchronous replication across HSMs in a cluster can replace backups. An HA cluster maintains availability when one device fails, whereas an independently protected, versioned backup helps recover when devices, configurations, or an entire operational domain fail.

### 4.3. Key Backup in a KMS

A KMS can manage key lifecycle and key material on behalf of applications. For provider-managed keys, direct export of key material is typically not permitted. Recoverability may rely on multi-region replicas, internal backup mechanisms, deletion waiting periods, or recovery features provided by the service.

Because each KMS has different limitations and behaviors, clearly verify which keys can be exported, which can only be replicated, retention windows after a deletion request, recovery conditions, and provider responsibilities. The design must be based on actual service capabilities and verified operational documentation. Do not treat a key ID or KMS configuration as a backup if the service can no longer recover the corresponding key material.

### 4.4. Escrow and Controlled Copy Retention

Some organizations require escrow to meet long-term recovery needs, separation of authority, or legal obligations. A copy of the key is entrusted to a designated custodian or group, accompanied by access conditions, intended usage, retention periods, and approval workflows. Escrow increases the number of places where a key can be accessed, so identity, accountability, and usage logs must be strictly controlled.

## 5. Protecting Backups

A backup contains or enables recovery of cryptographic secrets, making it a sensitive asset itself. If an attacker obtains both the backup and the key used to unwrap it, they may gain capabilities equivalent to obtaining the original key.

### 5.1. Encryption with an Independent Protection Key

When backing up key material, wrap it with an independently managed backup wrapping key. Do not use the key being backed up to encrypt its own copy. If the original key is lost or corrupted, the backup may also become impossible to open; this creates a circular dependency.

The wrapping key needs its own recovery path, protected inside an HSM or a separate key management domain. If a backup can only be opened by a key residing in the same device or the same account that could be lost, the design still has a single point of failure. Define in advance how to recover the backup wrapping key when the primary device or account is no longer available.

### 5.2. Separation of Permissions and Storage Locations

- Apply least privilege: the principal creating a backup does not automatically have permission to restore or use the key.
- Use dual control or an M-of-N mechanism when sensitivity requires multi-person approval.
- Separate KMS/HSM administration permissions, backup repository management permissions, and application key-usage permissions.
- Store copies in a different failure domain from the primary system; consider offline or immutable copies to reduce the risk of simultaneous deletion.
- Encrypt data in transit and at rest; restrict who can download, copy, delete, or replace backups.
- Write audit logs for backup creation, reading, restoration, policy changes, and destruction.

Geographic separation protects against site-level incidents, but does not automatically protect against compromise of a shared administrator account. Both permission domains and authentication credentials must be separated.

### 5.3. Integrity Checking and Version Management

Each backup should have a manifest describing the key ID, version, algorithm, creation timestamp, wrapping method, and integrity verification information. The manifest can be digitally signed or stored in a tamper-resistant system. Checksums detect data corruption; signatures or authentication mechanisms detect unauthorized manifest modifications.

Retain version history according to the retention policy. When a key is rotated, backups of old keys may still be needed to decrypt previously stored data. If the backup wrapping key is rotated, ensure old backups remain readable throughout their retention period: old wrapping key versions can be retained in a secure domain, or a verified rewrap process can be performed.

## 6. Key Backup Creation Workflow

A workflow can be implemented with the following steps:

1. **Inventory and classify keys.** Identify owner, purpose, sensitivity level, required retention period, and consequences of key loss. Mark which keys require backup, which are recovered via replica, and which can be regenerated.
2. **Select a supported method.** Verify export, backup, replication, and restore capabilities of the software, HSM, or KMS. Do not build workflows on the assumption that every key can be exported.
3. **Create the backup.** Execute using approved tools or APIs. Attach the exact key ID and version to avoid confusion among keys serving the same purpose.
4. **Wrap and protect the copy.** Use an independent backup wrapping key; store the copy in a controlled repository isolated from the primary system's failure domain.
5. **Record metadata and audit logs.** Save the manifest, actor, timestamp, outcome, and storage location. Do not log key material or secrets capable of unwrapping keys.
6. **Verify the backup.** Check integrity, readability, and prerequisites for restoration. Verification must avoid exposing key material.
7. **Schedule and retain.** Create backups after critical changes such as key generation, protection configuration changes, or rotation; also execute on a cadence matching system criticality.

Policy must specify backup frequency, number of retained versions, storage locations, personnel authorized to restore, target restoration timelines, and how expired copies are destroyed. These parameters must align with the service's RPO (acceptable data loss) and RTO (recovery time objective).

## 7. Key Restoration Workflow

A backup is only valuable when the organization can restore it under real-world conditions. The restore procedure must be documented in a runbook, assigned an accountable owner, and rehearsed periodically.

1. **Confirm the incident and authority.** Determine whether the key is lost, corrupted, or only temporarily inaccessible; verify the requester and approvals per policy.
2. **Assess the key's security state.** Determine whether the key has been exposed or is suspected of compromise. If the key is compromised, do not restore it to continue using it as a trusted key; follow revocation, key replacement, and related data handling procedures.
3. **Select the correct backup.** Verify key ID, version, state, creation timestamp, and manifest. Select only a copy verified as valid and unaffected by the incident.
4. **Recover the backup protection key.** Ensure the backup wrapping key or backup domain key can be accessed through an independent, properly approved, and audited workflow.
5. **Restore into a trusted environment.** Use the import/restore procedure supported by the KMS/HSM. Preserve intended usage and key export restrictions; do not grant broader permissions just to make the restore succeed.
6. **Verify the key.** For asymmetric keys, compare the public key fingerprint or known certificate. For symmetric keys, use platform-supported verification mechanisms and test on sample test data; do not print or compare plaintext key material in logs.
7. **Verify functionality and restore service.** Test the exact operation the application requires, such as decrypting a known ciphertext sample or verifying a test signature. Only put the key into live processing after verification succeeds.
8. **Document and review.** Record approvers, backup used, target device, test results, and completion timestamp. Monitor the system post-recovery to detect errors or anomalous access.

Do not restore directly into production before verifying integrity and security state. An isolated recovery environment reduces the risk of reintroducing a corrupted backup or a compromised key into the system.

## 8. Example: Backup in Envelope Encryption

In envelope encryption, an application generates a Data Encryption Key (DEK) to encrypt data. The DEK is then wrapped by a Key Encryption Key (KEK) inside a KMS/HSM. The application can store the ciphertext alongside the wrapped DEK without storing the DEK in plaintext.

```mermaid
flowchart TD
    A[Plaintext] -->|Encrypt with DEK| B[Ciphertext]
    D[DEK] -->|Wrap with KEK| E[Wrapped DEK]
    B --> F[Data Backup]
    E --> F
    G[KEK in KMS or HSM] --> H[KEK backup or recovery mechanism]
    F --> I[Data Recovery]
    H --> I
    I -->|Unwrap DEK then decrypt| J[Recovered Plaintext]
```

To recover data, the system simultaneously needs the ciphertext, the wrapped DEK, and access to use the corresponding KEK. Backing up only the ciphertext and wrapped DEK while the KEK is permanently deleted leaves the DEK impossible to unwrap. Backing up only the KEK while the data and wrapped DEK are lost also cannot reconstruct the data content.

For example, a multi-year record archiving system needs to back up data in archival storage and maintain KEK recoverability throughout the record retention period. When rotating the KEK, the organization must ensure old wrapped DEKs can still be unwrapped with the old KEK version, or perform a full DEK rewrap and verify results before retiring the old version.

## 9. Handling Common Scenarios

### Accidental Key Deletion

First check whether the key is in a pending deletion waiting period or can be recovered using a native KMS feature. If not, use a valid backup and execute the restore procedure. Afterward, verify that applications reference the restored key ID and version correctly.

### HSM or Key Storage Device Failure

Execute device replacement and restore procedures per vendor instructions. A backup domain key, compatible backup hardware, required administrator credentials, and a tested runbook must be ready. HA cluster replicas can keep services running, but should not be treated as the sole plan for a disaster destroying the entire cluster.

### KMS Unavailability in a Region

If the architecture includes multi-region replicas, operations can fail over following the designed procedure. Verify whether the replica holds the same key material and required policies, whether applications can reach the alternate endpoint, and whether failover introduces unintended write or deletion risks. Failover capability depends on the specific KMS's features and limitations.

### Key Compromise

This is a security incident response scenario, not routine loss recovery. A compromised key must be isolated, disabled, or revoked per policy; generate a replacement key and assess potentially accessed data. For encrypted data, evaluate re-encryption under a new key if the threat model and security requirements demand it. Do not restore a backup of a compromised key and return it to active use merely because the backup copy is intact.

## 10. Design Mistakes to Avoid

- **Encrypting a backup with the key being backed up:** when the original key is lost, the backup cannot be opened either.
- **Placing the backup and its protection key in the same failure domain:** a single outage or compromised account can destroy both.
- **Confusing replication with backup:** accidental deletions or erroneous changes can propagate to replicas.
- **Not retaining old key versions:** long-term archived data may still depend on rotated keys.
- **Not backing up required metadata and permissions:** having key material without knowing the key ID, wrapping key, or access path still prevents recovery.
- **Never rehearsing restore:** backups may be corrupted, missing dependencies, or incompatible with new hardware without the organization noticing until an incident occurs.
- **Granting restore permissions to too many people:** backups can become a shortcut to obtain sensitive keys.
- **Restoring a compromised key:** this action can reintroduce the very risk incident response is trying to eliminate.

## 11. Criteria for Evaluating a Key Backup Plan

A solid plan should answer the following questions:

- Which keys need backup, why must they be retained, and for how long?
- By what mechanism is the backup created, and is it platform-supported and verified?
- How is the key used to unwrap the backup independently protected and recovered?
- Who has permission to create, read, restore, and destroy backups? Is multi-person approval required?
- Does the backup contain sufficient metadata, versions, and dependency info to select the right key?
- Can restoration be performed in a different failure domain from the primary system?
- How long does restoration take, does it meet RTO/RPO, and is it rehearsed periodically?
- Is there a way to distinguish a lost key from a compromised key to avoid improper restoration?

Key backup is a mechanism for maintaining the usability of data and services throughout a key's lifecycle. Its value is determined by verified recoverability, the protection level of the copy, and comprehensive management of dependencies such as wrapping keys, KMS/HSM, metadata, access permissions, and key versions. A backup is only truly useful when the organization can restore the right key, in the right state, with the right permissions when needed.
