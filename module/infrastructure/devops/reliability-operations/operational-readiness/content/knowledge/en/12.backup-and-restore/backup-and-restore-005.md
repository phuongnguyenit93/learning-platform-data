# Protecting Backups with Appropriate Access Controls and Encryption

A backup is only valuable when data is protected against unauthorized access, tampering, malicious encryption, or accidental deletion, while remaining accessible for recovery during an incident. If an application account can delete backups, if the same credentials administer both production and the backup vault, or if encryption keys are lost, backups can become useless right when recovery is needed. Therefore, access controls and encryption must be designed alongside the backup, restore, and incident response lifecycles.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, backup/restore capability is part of readiness assessment for data, security, recovery, and operational handover. This lesson covers identifying threats to backups, separating identities and permission scopes, applying least privilege, MFA, and dual control, protecting copies with immutability/retention, encrypting data in transit and at rest, managing key lifecycles, and proving secure restoration. The focus is on protecting backup data, metadata/catalogs, off-site copies, and the keys needed for decryption.

## 1. Why Do Backups Need a Dedicated Protection Layer?

Backups typically contain data of equal or higher value than live production: customer records, transactions, identity data, configurations, logs, database snapshots, or system files. Backups often centralize data from multiple systems and persist longer than active data. If access controls or encryption are weak, the backup store becomes an attractive target for attackers.

Common risk scenarios:

- Production credentials are stolen and used to delete backups or alter retention.
- A backup account holds broad admin rights and can also delete immutable copies or modify policies.
- One individual can simultaneously create backups, approve deletions, and alter keys without independent oversight.
- Backups are transferred over unencrypted networks or stored on unencrypted storage.
- Encryption keys are deleted, expired, disabled, or lose access permissions, leaving backups undecryptable.
- Attackers encrypt production data and then overwrite or delete backups reachable with the same identity.
- Backups are copied to another account/region, yet permissions and policies are still inherited from production.
- Old backups retain sensitive data beyond retention policy or fail to expire as required.
- A backup job reports success, yet the snapshot is incomplete, the catalog is wrong, or the key reference is invalid.

Consequently, backup protection objectives should cover at least four properties:

| Property | Questions to Answer | Typical Controls |
|---|---|---|
| **Confidentiality** | Who can read or decrypt backups? | Least privilege, encryption, key access policies, audits. |
| **Integrity** | Who can modify, overwrite, or replace backups? | Immutability, checksums, versioning, separation of duties. |
| **Availability / recoverability** | Are backups and keys accessible when needed for restore? | Replication, isolated accounts, key recovery, restore exercises. |
| **Retention / deletion governance** | Are copies retained and deleted strictly per policy? | Retention locks, lifecycle policies, approvals, and audit trails. |

Encryption protects confidentiality but does not prevent a privileged user from deleting objects. Immutability restricts modification/deletion for a period but does not guarantee the backup can be decrypted or that its contents are accurate. Multiple layers must work together.

## 2. Defining Scope and Threats

Before selecting technologies, map what needs protection and who can impact it. Scope goes beyond backup files; it includes snapshots, transaction logs, backup catalogs, encryption keys, policies, schedules, replication targets, and administrative accounts.

### 2.1. Assets to Protect

| Asset | Value / Impact If Compromised | Control Questions |
|---|---|---|
| Backup data | Data exposure, loss of recoverability, or restoring bad data. | How is it encrypted, made immutable, and integrity-verified? |
| Snapshots / volume copies | May contain entire filesystems or databases. | Who creates, mounts, copies, shares, or deletes snapshots? |
| Transaction logs / WAL / binlogs | Needed for point-in-time recovery; may contain sensitive changes. | Are they protected and retained continuously like full backups? |
| Backup catalog / metadata | Holds locations, timestamps, versions, key references, and chain links. | Could it be altered to hide copies or point to wrong backups? |
| Encryption keys | Losing keys can render data undecryptable. | Who manages, rotates, disables, deletes, and recovers keys? |
| Backup policies / schedules | Govern scope, timing, and retention. | Who can edit schedules, scope, retention, and destinations? |
| Backup credentials | Permit reading, writing, deleting, or orchestrating backups. | Are credentials isolated from production and securely managed? |
| Restore environment | Where data is decrypted and brought back into service. | Is it isolated, access-restricted, and scanned for malware/integrity? |
| Replication targets | Copies in other accounts, regions, or systems. | Are they independent in identity, policy, and deletion capability? |

### 2.2. Threat Scenarios

Consider inadvertent errors, misconfigurations, compromised insider accounts, and targeted attacks.

| Scenario | How It Happens | Potential Consequence |
|---|---|---|
| Ransomware | Attackers use production privileges to encrypt data and delete/overwrite backups. | No clean copy remains for recovery. |
| Credential compromise | Backup operator access keys, tokens, or sessions are stolen. | Backups are read, downloaded, deleted, or modified within granted rights. |
| Insider misuse | Authorized user deletes backups or shortens retention outside process. | Loss of copies needed for investigation/recovery. |
| Policy misconfiguration | Bucket/container is exposed publicly or policy grants overly broad principals. | Data leak or backup destruction. |
| Key loss / key deletion | KMS key is deleted or decrypt permissions are revoked. | Backups exist yet cannot be decrypted. |
| Replication propagation | Backup is deleted at source and deletion replicates to destination. | Multiple copies are lost simultaneously. |
| Retention failure | Lifecycle rules delete early or retention lock is not applied. | Insufficient history is retained. |
| Restore compromise | Malicious or altered backup is restored into production. | Re-infection or data corruption post-recovery. |

The threat model should record actors, initial privileges, access paths, affected assets, existing controls, detection capability, and recovery plans. For critical data, evaluate even the scenario where production admin accounts are compromised.

## 3. Backup Protection Architecture and Separation Principles

A secure design typically isolates backups from production across identity, permissions, account or subscription, network, and administrative domain boundaries. Isolation depth depends on platform and organizational needs, but must reduce the chance that a production incident simultaneously destroys all backups.

### 3.1. Separating Control Plane and Data Plane

- **Data plane:** backup data, snapshots, logs, and stored copies.
- **Control plane:** policies, schedules, catalogs, identities, key policies, retention, and administrative operations.

If the same account or role can read/write/delete data and alter all policies, an attacker can destroy data and disable controls together. Separate backup operations roles from retention, key, and account security administration roles.

### 3.2. Separating Administrative Domains

Options include:

- Separate backup vault or storage account from the production account.
- Dedicated project/subscription/account for backups.
- Replication to an independent region or storage system.
- Backup copies owned by a managed service or different account.
- Backup admin permissions not sharing credentials with application runtimes.
- Dedicated management channels or restricted network paths to the vault.

Not every organization needs a completely separate account for every workload. What must be proven is that application or production operator credentials cannot unilaterally delete all backups, alter retention, and delete keys without an additional approval layer.

### 3.3. Reference Model

```mermaid
flowchart LR
    subgraph PROD[Production account / environment]
      APP[Application / Database]
      AGENT[Backup agent / service identity]
      APP --> AGENT
    end
    subgraph VAULT[Isolated backup account / vault]
      INGEST[Backup ingest endpoint]
      STORE[(Encrypted immutable backup)]
      CATALOG[(Backup catalog / metadata)]
      INGEST --> STORE
      INGEST --> CATALOG
    end
    subgraph SECURITY[Security control plane]
      IAM[Identity and approval]
      KMS[KMS / HSM key management]
      AUDIT[Audit and alerting]
    end
    AGENT -->|Scoped write / append| INGEST
    KMS --> STORE
    IAM --> INGEST
    IAM --> KMS
    STORE --> AUDIT
    CATALOG --> AUDIT
    subgraph RECOVERY[Isolated recovery environment]
      RESTORE[Restore identity / operator]
      CLEAN[Quarantine and validation]
      TARGET[Recovery target]
      RESTORE --> CLEAN --> TARGET
    end
    STORE -->|Approved read / restore| CLEAN
    KMS -->|Authorized decrypt| CLEAN
```

The diagram illustrates domains of responsibility. Specific connectivity and permissions vary by provider; verify that the backup agent has only required rights, the restore identity can read the right copies, and the key policy allows decryption during approved recovery scenarios.

### 3.4. The 3-2-1 Principle and Immutable Copies

The 3-2-1 rule is commonly interpreted as keeping multiple copies, on at least two media types or storage domains, with at least one copy off-site/outside the primary environment. Many organizations extend it to 3-2-1-1-0: adding one offline or immutable copy and zero unverified errors across restore/integrity checks. This is a design guideline, not a substitute for RPO/RTO analysis, threat modeling, or legal requirements.

An off-site copy using the same admin credentials, same keys, and same deletion policies may not be independent against an attack. Evaluate independence across data, identity, control plane, key management, and cascading deletion risks.

## 4. Access Control via Least Privilege

Least privilege means each principal holds only the permissions needed for its assigned task, within the required scope and timeframe. For backups, separate permissions to create, write, read, restore, alter retention, delete, and manage keys.

### 4.1. Distinguishing Principals

| Principal / Role | Duties | Permissions Potentially Needed | Permissions to Restrict |
|---|---|---|---|
| Backup service identity | Create scheduled copies. | Read source data, send backups to vault, write required metadata. | Cannot delete old copies, alter retention locks, or delete KMS keys. |
| Backup operator | Monitor jobs and resolve backup failures. | View status, retry jobs, inspect logs and metadata. | No default permission to download all data or delete vaults. |
| Restore operator | Execute approved restores. | Read backups, request decryption, and write to recovery targets. | Cannot alter retention/key policies or access production unnecessarily. |
| Vault administrator | Manage vault configs, retention, and replication. | Update policies via process and approval. | Do not share with application runtime; sensitive ops require audit/approval. |
| Key administrator | Manage key lifecycle and policies. | Create/rotate/enable/disable keys under controls. | Cannot arbitrarily read backups or use keys to decrypt business data. |
| Security auditor | Review policies and logs. | Read-only access to policies, audit events, and configurations. | No rights to modify backups/keys. |
| Break-glass operator | Handle emergency incidents. | Time-bound, scoped, and logged permissions. | Not for routine use; requires approval and post-incident review. |

### 4.2. Separating Permissions by Action

A permission matrix should distinguish:

- `CreateBackup`: initiate a backup or snapshot.
- `WriteBackup`: write backup data to a designated destination.
- `List/Describe`: view listings and metadata.
- `ReadBackup`: read backup contents.
- `RestoreBackup`: initiate restore to an authorized target.
- `ChangeRetention`: modify retention periods or retention locks.
- `DeleteBackup`: delete copies once eligible.
- `ManageVault`: modify policies, replication, lifecycles, or access.
- `ManageKey`: create, rotate, disable, schedule deletion, or edit key policies.
- `Decrypt`: use a key to decrypt within an authorized context.

Avoid bundling everything into one `BackupAdmin` role assigned broadly to people or services. If the platform offers only composite roles, add compensating controls such as approvals, privileged access management, immutable retention, or account boundaries.

### 4.3. Sample Permission Matrix

| Principal | Create/write | Read/restore | Delete | Retention/key admin |
|---|---:|---:|---:|---:|
| Backup service | Yes, per designated source/destination | Not by default | No | No |
| Backup operator | Retry or trigger jobs per policy | Needed metadata/logs | No | No |
| Restore operator | Write to recovery target | Yes, per ticket/approval | No | No |
| Vault administrator | Per duty | Per duty | Only via separate workflow | With controls/approval |
| Key administrator | No | Not by default | No | With controls/approval |
| Security auditor | No | Read-only policies/audits | No | No |

This matrix is an example. Some platforms require read or decrypt permissions to perform backups/restores; analyze effective permissions and separate rights at the finest granularity the platform supports.

### 4.4. Separating Write and Delete Permissions

A backup agent typically needs to write new copies, not delete old ones. If the same identity holds both `PutObject` and `DeleteObject`, a compromised credential can wipe all backups. Prefer append-only/write-only scopes, object versioning, retention locks, or vault policies restricting deletion.

Deletion rights should belong to a separate role, exercised only after retention expires with approval/auditing. For critical data, require dual control: one person requests, an independent person approves.

### 4.5. MFA and Privileged Access

Sensitive operations—such as deleting backups, altering retention, disabling keys, editing trust policies, or changing vault access—should require strong authentication and appropriate privileged access workflows. Enforce MFA for admin users; service identities should use workload identities, certificates, or short-lived credentials instead of long-lived access keys.

If the platform supports just-in-time access, grant short-lived admin access tied to tickets/approvals with automatic revocation. Review permissions periodically and immediately when users change roles or leave the organization.

### 4.6. Break-Glass Access

Break-glass is emergency access used when standard access paths are unavailable. Procedures must state activation triggers, approvers, credential retrieval, expiry, scope, auditing, notifications, and post-event review. Emergency credentials must be separately protected, periodically tested, and never used for routine work.

Do not rely on a single break-glass account without testing accessibility when primary IAM fails. At the same time, avoid creating an unmonitored emergency account able to delete all backups and keys.

## 5. Immutability, Retention Locks, and Tamper/Delete Protection

Immutability restricts modifying or deleting backups for a protected period. Depending on the platform, mechanisms include WORM (Write Once Read Many), object locks, vault locks, immutable snapshots, locked retention policies, or offline copies.

### 5.1. Retention and Immutable Periods

Retention defines how long copies must be kept. Base retention on:

- RPO/RTO and required number of recovery points.
- Full/incremental frequency and transaction log retention.
- Business, contractual, audit, and regulatory requirements.
- Potential detection lag for incidents or ransomware.
- Storage cost and deletion requirements upon expiration.

The immutable period must be long enough to detect and respond to incidents, but never chosen arbitrarily. Too short allows attackers to wait out or delete copies before detection; too long can conflict with retention/deletion policies or inflate storage cost and data retention exposure.

### 5.2. Governance Mode vs. Compliance Mode

Some object stores offer retention modes with different protection guarantees. Governance mode may allow specially privileged principals to bypass retention with suitable rights; compliance mode can prevent even administrators from deleting or shortening retention before expiry. Exact names and semantics vary by provider.

Reviewers must verify actual platform behavior, which principals can bypass locks, whether policies can be altered, and whether actions are audited. Do not rely solely on an “immutable” label in the UI.

### 5.3. Versioning and Delete Protection

Versioning keeps multiple object versions, but does not automatically protect all versions from permanent deletion. Delete markers or lifecycle rules can make data hard to access even when object versions still exist. Inspect version deletion rights, marker deletion rights, retention locks, and lifecycle behavior.

### 5.4. Replication Does Not Equal Independent Backup

Replication maintains copies elsewhere, yet can replicate deletions, overwrites, or encrypted data. To resist sabotage, combine destination policies, retention locks, separate identities, and the ability to recover from a point prior to the incident.

### 5.5. Offline or Air-Gapped Backups

Offline/air-gapped backups reduce reachability from the production network. Examples include securely stored removable media or a vault with a separated control plane opened only by workflow. Balance isolation depth against timely recovery; offline backups also require inventorying, media checks, key management, and restore testing.

## 6. Encrypting Backups at Rest and in Transit

Encryption must apply at appropriate stages: data in transit from source to vault, data at rest on storage, replicated data, and data read during restore. Identify where encryption happens and who controls the keys.

### 6.1. Encryption in Transit

Connections between backup agents, backup servers, vaults, object storage, KMS, and recovery environments must use appropriate cryptographic protocols such as TLS. Verify:

- Endpoints and hostnames are properly authenticated.
- TLS versions/ciphers comply with organizational policy.
- Certificate chains and trust stores are valid.
- With mTLS, both sides verify identity and authorization.
- No side channels or fallback protocols transmit plaintext data.
- Credentials/tokens are never logged in URLs, logs, or command histories.

Even when backups travel over private networks, evaluate encryption in transit. Network isolation does not replace encryption because traffic may traverse proxies, peering, or shared infrastructure.

### 6.2. Encryption at Rest

Encryption at rest protects data on storage media or the storage tier. Verify which mechanism encrypts backups, what scope is covered, and whether keys are separated from data.

Common approaches:

- **Server-side encryption (SSE):** the storage service encrypts objects/volumes upon write and decrypts when an authorized principal reads.
- **Client-side encryption:** the backup client encrypts before sending to storage; storage receives ciphertext.
- **Database/native backup encryption:** the database tool encrypts the backup stream or backup file.
- **Volume/snapshot encryption:** the platform encrypts volumes or snapshots per key policy.

Server-side encryption reduces client complexity, yet the storage service participates in decryption on read. Client-side encryption adds an extra isolation layer, yet increases responsibilities for key management, format, metadata, and restore compatibility. Select based on threat model and operational capability.

### 6.3. Encryption Scope

Do not inspect only the primary backup file. Check:

- Incremental/differential backups and transaction logs.
- Snapshots, replicas, archives, and exported copies.
- Backup catalogs, manifests, indexes, and metadata containing sensitive information.
- Temporary files, staging areas, and backup agent local caches.
- Temporary restore files, dumps, and extracted data.
- Copies created for debugging or sent to vendors.

Metadata can also expose customer names, system structure, database locations, account IDs, or operational timestamps. Classify and restrict access accordingly.

## 7. Managing Encryption Keys

Encryption keys are part of recoverability. A backup may remain intact yet become undecryptable if keys are deleted, disabled, lose access permissions, or lack metadata to locate the right key version.

### 7.1. KMS, HSM, and Key Ownership

A Key Management Service (KMS) supports creating, storing, using, and managing key lifecycles. A Hardware Security Module (HSM) provides hardened hardware to perform cryptographic operations. Define who owns keys, who manages policies, who holds encrypt/decrypt rights, and who holds disable/delete rights.

Not every workload requires a dedicated HSM. Requirements depend on data sensitivity, policy, threat model, regulations, and platform. What matters is that keys are not stored alongside backups such that compromising one exposes both.

### 7.2. Envelope Encryption

Envelope encryption is a common pattern: data is encrypted with a data encryption key (DEK); the DEK is encrypted with a key encryption key (KEK) or KMS key. Backups store ciphertext and the encrypted DEK; during restore, an authorized principal calls KMS to unwrap/decrypt the DEK and then decrypts the data.

```mermaid
flowchart TD
    P[Backup plaintext] --> D[Generate DEK]
    D --> E[Encrypt backup with DEK]
    D --> W[Wrap DEK with KEK / KMS]
    E --> S[(Backup ciphertext)]
    W --> M[(Encrypted DEK + metadata)]
    S --> R[Restore principal]
    M --> R
    R --> K[KMS authorization and unwrap]
    K --> DEK[DEK in protected memory]
    S --> DEC[Decrypt backup]
    DEK --> DEC
    DEC --> V[Integrity and content validation]
```

Protect DEKs in memory and zero them out upon completion per runtime capability. Never log plaintext DEKs or key material in logs, unprotected temp files, or tickets. Metadata must record key ID/version and algorithm so restore knows how to decrypt.

### 7.3. Key Policies and Separation of Duties

Separate permissions for:

- Creating/rotating keys.
- Editing key policies or grants.
- Using keys to encrypt.
- Using keys to decrypt.
- Disabling keys.
- Scheduling/canceling deletion.
- Viewing audit logs.

The backup service may need permission to encrypt or generate data keys, without necessarily having permission to decrypt all backups. The restore role may need decrypt permissions scoped to approved vaults, accounts, keys, and recovery workflows. Key administrators should not implicitly hold rights to read all backup data.

### 7.4. Rotation and Versioning

Key rotation changes key material or creates a new key version per policy. Understand platform semantics: some KMS systems rotate within the same key ID, while others create a new key requiring data re-encryption or reference updates. Older backups may still require old key versions to decrypt.

Before rotating:

1. Inventory backups still within retention and the key versions protecting them.
2. Verify the restore path can access both old and new keys.
3. Determine how to rewrap DEKs or re-encrypt if required.
4. Check policies, principals, and audits post-rotation.
5. Test restoring one backup encrypted before rotation and one after rotation.
6. Retire old keys only when no retained backups depend on them or re-encryption is complete with evidence.

Never delete a key simply because a new key was created. Backup retention and key retention must be linked in the inventory.

### 7.5. Disabling, Revoking, and Deleting Keys

Disabling a key can break restoration even before the key is deleted. Scheduling deletion may include a waiting period, yet once deleted, data encrypted with that key can become permanently unrecoverable. These operations require independent approval, alerting, and backup dependency checks prior to execution.

### 7.6. KMS Accessibility During Disasters

KMS may reside in another account, region, or control plane from the backup vault. During a disaster, IAM, networking, or KMS endpoints may be unreachable. Verify:

- Keys exist and are supported in the target restore region.
- The restore identity can authenticate and is authorized to decrypt.
- Key/resource policies do not depend entirely on an isolated production account.
- Procedures exist to recover admin access when primary IAM fails.
- Replica keys or multi-region mechanisms exist by design if required.
- KMS dependencies (networking, DNS, identity provider) are included in the recovery plan.

Never export or store plaintext key copies as an ad-hoc fallback. If the organization requires escrow or key recovery, it must be formally designed, approved, and protected with dual control, audits, and testing.

## 8. Protecting Data and Keys During Restoration

Restoration is when backups are decrypted and placed into an accessible environment. Control the backup source, restore identity, target, network, temporary data, and verification steps before reconnecting to production.

### 8.1. Restoring into an Isolated Environment

When ransomware, compromise, or tampering is suspected, never restore directly into compromised production. Use an isolated recovery environment to:

- Verify backup source, timestamp, version, and chain.
- Verify checksums/signatures/integrity metadata.
- Scan for malware or signs of compromise per procedure.
- Verify key references and decrypt using the restore identity.
- Run consistency checks and reconciliation.
- Confirm data matches the target recovery point.
- Reconnect to production only after approval.

### 8.2. Controlling Temporary Data

Decrypted files, database dumps, temporary volumes, and staging copies may contain plaintext sensitive data. Restrict access, encrypt storage, set TTLs, securely wipe per platform standards, and log audits. Avoid storing temporary copies on laptops or unapproved shared workspaces.

### 8.3. Restore Identity

The restore identity should be separate from the backup writer and application runtime. Backup read and decrypt rights should be granted strictly within needed scope, tied to tickets/approvals and expiry. Restore targets should be approved environments; do not grant broad write access to production before data is verified.

### 8.4. Post-Decryption Integrity Verification

Encryption protects confidentiality, not content correctness. After decryption, verify checksums or authenticated encryption tags, backup manifests, database consistency, row counts/record ranges, application invariants, and required reconciliation. For incremental backups, verify the full dependency chain from base/full through the final log/segment.

## 9. Step-by-Step Backup Protection Setup

### Step 1: Classify Data and Define Requirements

Record data type, criticality, sensitivity, RPO/RTO, retention, storage region, and legal/contractual obligations. Determine which copies need immutability, offline storage, or cross-account isolation.

### Step 2: Build Threat Model and Scope

Inventory backup data, catalogs, policies, identities, keys, replication targets, and recovery environments. Identify actors, attack paths, and impact if each component is compromised.

### Step 3: Choose an Isolation Architecture

Select appropriate vaults/accounts/projects/regions, network paths, and control planes. Verify production incidents or credentials cannot unilaterally delete all copies.

### Step 4: Design Identities and Permissions

Create service identities for backups, operators, restores, vault admins, key admins, auditors, and break-glass access. Grant permissions by action and scope; separate write/delete and retention/key administration.

### Step 5: Configure Immutability and Retention

Select retention per requirements; configure object/vault locks, versioning, and delete protection. Verify which principals can bypass or modify policies.

### Step 6: Configure Encryption and Key Management

Enable encryption in transit/at rest; select SSE/client-side/native encryption; configure KMS/HSM policies, rotation, key version metadata, and recovery access.

### Step 7: Verify Replication and Independent Copies

Confirm destinations have independent policies, identities, and retention. Check delete propagation, key dependencies, cross-region/account access, and replication health.

### Step 8: Test Permissions and Recoverability

Run positive/negative permission tests, attempt deletes/edits in a test environment, restore using the restore identity, decrypt with the proper key, and verify integrity. Never run destructive tests on live production backups.

### Step 9: Set Up Monitoring and Runbooks

Monitor backup failures, policy changes, delete attempts, key disable/delete events, unusual reads/downloads, replication lag, and retention expiry. Define alert recipients and escalations.

### Step 10: Store Evidence and Feed into ORR

Link policies, identity matrices, encryption configurations, key lifecycles, immutability proof, audit events, and restore tests to acceptance criteria. Explicitly record limitations or exceptions requiring decision-owner sign-off.

## 10. Evidence Required in the ORR Package

| Category | Evidence | What Reviewers Must Verify |
|---|---|---|
| Backup inventory | List of datasets, backup types, locations, owners, retention, and key references. | Backup scope and accountability are clear. |
| Isolation | Account/project/vault topology, network boundaries, and replication design. | Backups have an appropriate independent protection domain. |
| IAM/RBAC | Roles/policies, principals, resource scopes, and permission matrices. | Least privilege, separation of duties, and no dangerous excess rights. |
| MFA / privileged access | MFA policies, JIT/PAM workflows, approvals, and break-glass records. | Sensitive operations are controlled. |
| Immutability | Retention lock/object lock/vault lock configurations and tests. | Backups cannot be altered/deleted prematurely by ordinary principals. |
| Encryption in transit | TLS configuration, endpoint verification, and mTLS policies if applicable. | Backup traffic is protected and peers are authenticated. |
| Encryption at rest | Storage encryption policies, algorithms/providers, and scope. | Required copies and metadata are encrypted. |
| Key management | KMS/HSM policies, key owners, rotation, versions, and deletion protection. | Keys are protected and remain accessible during recovery. |
| Audit and alert | Audit logs, alert rules, routing tests, and retention. | Sensitive actions are detected and traceable. |
| Restore test | Restore records, key/decrypt results, integrity checks, and RPO/RTO. | Practical recoverability is proven, not just backup job success. |
| Lifecycle | Retention/deletion policies, legal holds, and cleanup procedures. | Data is retained and deleted per policy. |
| Runbooks | Procedures for backup compromise, key issues, restore, and escalation. | On-call staff can execute tested steps. |

Evidence must include source, timestamp, account/region/vault, principal, policy version, and reviewer. Never attach plaintext backups, private keys, access tokens, or passwords. Use metadata and sanitized test results.

### 10.1. Sample Backup Protection Inventory

```yaml
backup_asset:
  id: BAK-ORD-001
  source: order-service-primary
  data_classification: confidential
  criticality: critical
  backup_type:
    - full
    - incremental
    - transaction_log
  destination:
    vault: commerce-recovery-vault
    account: isolated-backup-account
    region: recovery-region
  retention:
    policy: order-data-retention
    immutable: true
    immutable_days: 35
  encryption:
    in_transit: tls
    at_rest: customer_managed_kms_key
    key_reference: kms/order-backup-key/version-7
  identities:
    writer: order-backup-service
    restore: recovery-operator-role
    vault_admin: backup-vault-admin
    key_admin: security-key-admin
  recovery:
    rpo: "5 minutes"
    rto: "30 minutes"
  owner: commerce-data-owner
  last_restore_test: "2026-11-15"
```

This is illustrative metadata. Account names, regions, key references, retention, and RPO/RTO must come from approved designs. Never write secret values or key material into the inventory.

### 10.2. Sample Access Review

| Principal | Scope | Permissions | Justification | Owner | Last Reviewed |
|---|---|---|---|---|---|
| `order-backup-service` | Order DB → Order Vault | Read source, write new backups | Create scheduled backups | Data Platform | YYYY-MM-DD |
| `recovery-operator-role` | Order Vault → Recovery Project | List/read/restore, decrypt via approved key | Approved restorations | Recovery Lead | YYYY-MM-DD |
| `backup-vault-admin` | Recovery Vault | Manage retention per approval | Vault administration | Backup Platform | YYYY-MM-DD |
| `security-key-admin` | Backup KMS key | Rotate/manage policy under dual control | Key management | Security | YYYY-MM-DD |
| `security-auditor` | Vault/KMS audit | Read-only | Compliance inspection | Security Assurance | YYYY-MM-DD |

Reviews must examine group memberships and inherited policies, not just directly attached roles. When a principal holds permissions via multiple paths, effective permissions are the combination of relevant policies and conditions.

## 11. End-to-End Example: Protecting Backups for an Ordering System

Suppose the Order Service stores data in a managed database, taking daily full backups and continuous transaction logs to support point-in-time recovery. Backups replicate to a vault in a separate account and another region. The database holds customer data and transaction state, so it is classified confidential/critical under internal policy.

### 11.1. Identity Design

- The backup service identity reads only the database backup interface and writes new copies to the designated vault.
- Backup operators view job status and logs and can retry per procedure, but cannot delete copies.
- Restore operators read backups and write to the recovery project; decrypt permissions are granted via ticket/approval.
- Vault administrators modify retention policies under dual control.
- Key administrators manage KMS keys independently of backup operators.
- Security auditors have read-only access to policies and audit events.

### 11.2. Encryption and Key Lifecycle

Backup traffic uses TLS to the vault. Storage encrypts at rest with a dedicated backup KMS key. Each backup metadata record stores the key ID/version needed for decryption. Rotation is verified by restoring one older backup and one newer backup. Old keys are retired only after no retained backups require them or re-encryption is fully verified.

### 11.3. Immutability and Replication

The vault enforces a retention lock for the owner-approved duration. The backup identity cannot delete objects or alter retention. The replication destination has its own policy and denies deletion by production identities. The team tests a delete operation from a production principal in a test environment to prove denial.

### 11.4. Restore Exercise

During the exercise, the restore operator receives approval, reads the selected backup, uses KMS decrypt per policy, restores into an isolated recovery environment, and runs integrity/reconciliation checks. The team measures RTO/RPO, validates data, and records audit events. Afterward, temporary data is cleaned up per policy and temporary permissions are revoked.

## 12. Monitoring and Alerting on Backup Protection

Backup protection needs observability for both routine jobs and permission/policy changes. Signals to monitor:

- Backup jobs failing, missing schedule, or exhibiting abnormal completion times.
- Backup size dropping/spiking abnormally compared to baseline.
- Objects/snapshots deleted, overwritten, or retention modified.
- New principals granted read, decrypt, delete, or vault management permissions.
- Bucket/vault/key policies changed outside change windows.
- Keys disabled, scheduled for deletion, or policy modified.
- Backups falling outside retention or rising replication lag.
- Unusual download/read volumes or access from anomalous networks/locations.
- Restores failing due to keys, permissions, catalogs, or integrity.
- Audit log ingestion interrupted or retention nearing expiry.

### 12.1. Alerts Must Reach Accountable Owners

Alerts should include severity, asset, principal, action, timestamp, log source, and runbook. Alerts for backup deletion or key disabling must route to security/on-call and the backup owner. Test alert routing with test events rather than merely confirming rules exist.

### 12.2. Protecting Audit Logs

Audit logs covering permissions, keys, and backups should reside where access is independent, tampering/deletion is restricted, and retention is adequate. If an attacker can delete backups and audit logs using the same principal, investigative capability drops sharply. Log both successful and denied attempts for sensitive actions.

## 13. Runbook for Suspected Backup Compromise

When anomalous activity is detected, prioritize protecting remaining clean copies and stopping ongoing destructive actions. Adapt the runbook to platform specifics and organizational authority.

### Step 1: Confirm the Signal

Inspect audit events, principal, source IP/workload, timestamp, resource, and action. Distinguish normal backup jobs and approved changes from unwanted operations.

### Step 2: Activate the Incident Process

Notify the security incident lead, backup owner, and service owner per escalation. Record incident ID, timeline, and decision maker.

### Step 3: Isolate Suspect Identities

Revoke/disable sessions or credentials per procedure; stop compromised backup agents or pipelines if needed. Avoid accidentally disabling the sole recovery identity without an alternative path.

### Step 4: Protect Remaining Copies

Inspect other vaults/replicas, immutable periods, and account boundaries. Restrict delete/retention-change actions; require extra approvals if needed. Never run replication or cleanup blindly before understanding delete propagation.

### Step 5: Protect Keys

Inspect key usage, policies, disable/delete events, and principals with decrypt access. If a key is suspected compromised, coordinate with security on rotation/re-encryption; never delete old keys before securing decryption capability for existing valid backups.

### Step 6: Identify Trustworthy Backups

Select a recovery point prior to compromise using the backup catalog, audits, integrity metadata, and investigation. Never blindly pick the latest backup if it may already be encrypted or tampered with.

### Step 7: Restore in an Isolated Environment

Use the approved restore identity, decrypt per key policy, run malware/integrity/consistency scans, and reconcile data before bringing it into production.

### Step 8: Post-Incident Review and Control Restoration

Revoke temporary permissions, rotate affected credentials, review policies, save audits/evidence, and conduct a post-incident review. Re-verify backup schedules, immutability, key access, and alert routing.

## 14. Acceptance Criteria for Backup Protection

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| BAK-ISO-01 | Backups have a storage/identity domain sufficiently independent so production credentials cannot destroy all copies. | Account/vault topology, access tests, and replication policies. |
| BAK-IAM-02 | Backup writers only have scoped source read and copy write rights; no unneeded delete/retention/key admin permissions. | Effective permission review and negative tests. |
| BAK-REST-03 | Restore identity can read/decrypt the right backups and write only to approved recovery targets. | Restore exercise, IAM policies, and audit events. |
| BAK-MFA-04 | Sensitive admin/delete/key/retention actions enforce MFA or appropriate privileged access/approvals. | MFA/PAM configuration and approval records. |
| BAK-IMM-05 | Critical copies are protected by immutability/retention locks for the approved duration. | Vault/object lock config and denied deletion test. |
| BAK-ENC-06 | Backups are encrypted in transit and at rest per policy; scope covers required copies. | TLS checks, storage encryption config, and inventory. |
| BAK-KEY-07 | Keys have owners, policies, versions, rotation, and deletion protection; restore path accesses keys. | KMS/HSM policies, audits, and restore tests across key lifecycle. |
| BAK-AUD-08 | Policy, permission, key changes, and backup read/delete operations are logged and alerted. | Audit logs, alert rules, and routing tests. |
| BAK-RET-09 | Retention, lifecycles, and deletion align with requirements; no premature deletion and controlled expiry. | Retention policies, approvals, and lifecycle evidence. |
| BAK-REC-10 | Restores execute in controlled environments, decrypt, and verify integrity per RPO/RTO. | Restore records, decrypt results, checksum/consistency, and reconciliation. |
| BAK-IR-11 | Runbooks exist for credential compromise, backup deletion, and key issues. | Reviewed/exercised runbooks and incident exercise records. |

Retention thresholds, RPO/RTO, immutability periods, and encryption mechanisms must reflect service requirements, policies, and platforms. Never treat article examples as default configurations. Criteria pass only when evidence applies to the exact accounts, regions, vaults, identities, and keys used for production.

## 15. Common Errors

**Using the same credentials for production and backup.** If credentials are compromised, attackers can impact both source and copies. Separate identities, scopes, and administrative domains.

**Backup agent holds rights to delete old backups.** Write permission does not need delete permission. Use append-only scopes and retention controls.

**Encrypting without a key recovery plan.** Ciphertext remains yet cannot be decrypted. Manage key lifecycles alongside backup retention and test restores.

**Rotating keys and immediately deleting old keys.** Older backups may still depend on old key versions. Check the inventory and test restores before retiring keys.

**Enabling replication and treating it as independent backup.** Deletions or ransomware can propagate to the destination. Verify delete propagation, identities, and immutable retention.

**Assuming object versioning equals immutability.** Principals may still delete versions or lifecycles may purge data. Verify retention locks and version deletion permissions.

**Encrypting only the primary backup.** Logs, catalogs, staging files, and copies may also hold sensitive data. Define complete encryption scope.

**Testing restore by checking only job completion.** Must prove decryption, integrity, consistency, and application usability post-restore.

**Admins able to unilaterally change policies and approve actions.** Lacks separation of duties. Apply dual control for destructive or recoverability-reducing actions.

**Audit logs in the same permission domain as backups.** Attackers can erase tracks. Store audits in an independent domain and verify accessibility.

**Never testing break-glass access.** When primary IAM fails, emergency permissions may fail or credentials may be expired. Test on schedule and audit afterward.

## 16. Pre-ORR Practical Checklist

- [ ] Backup data is classified and RPO/RTO, retention, and sensitivity are defined.
- [ ] Backup data, snapshots, logs, catalogs, policies, keys, and replication targets are inventoried.
- [ ] Backup vault/account has appropriate isolation from production.
- [ ] Backup service identity is separated from application runtime with least-privilege rights.
- [ ] Permissions for create/write, read/restore, delete, retention admin, and key admin are separated.
- [ ] Administrators use MFA/PAM/JIT and dual control for sensitive actions.
- [ ] Break-glass access has an owner, approvals, expiry, audits, and testing.
- [ ] Critical backups have immutability/retention locks and anti-delete/tamper tests.
- [ ] Replication does not propagate unintended deletes/overwrites; destination has independent policies.
- [ ] Backup traffic is protected by TLS with proper peer verification.
- [ ] Backups, snapshots, logs, catalogs, and temporary data are encrypted per required scope.
- [ ] Keys have clear owners, policies, versions, rotation, and deletion protection.
- [ ] Restore identity can decrypt backups inside the recovery environment.
- [ ] Restores of old and new backups across key rotation have been tested.
- [ ] Audit logs record and alert on reads, deletions, policy changes, and key changes.
- [ ] Runbooks for credential compromise, ransomware, backup deletion, and key loss are reviewed/exercised.
- [ ] Restore exercises verify integrity/consistency and meet RPO/RTO targets.
- [ ] Evidence includes source, timestamp, account/region/vault, principal, key version, and reviewer.
- [ ] Findings/exceptions have owners, due dates, mitigations, and authorized risk acceptors.

Backups are truly recovery-ready only when data is isolated and protected from unauthorized tampering/deletion, permissions are separated by duty, encryption covers the right scope, keys remain accessible during disasters, and restore procedures are verified. Continuously monitor these controls and review them whenever identities, vaults, retention, keys, or recovery architectures change so backups remain reliable when production fails.
