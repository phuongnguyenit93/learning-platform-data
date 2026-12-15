# Independent Backup Storage — Isolating Backup Storage from Production Key Management Systems

## 1. What is Independent Backup Storage?

**Independent backup storage** is an architectural design in which **backups, recovery data, and evidence needed to restore keys are stored in an administrative domain separate from the production environment**, with dedicated identities, access permissions, network boundaries, protection mechanisms, and recovery workflows.

The goal is to ensure that an incident in production **cannot automatically delete, alter, re-encrypt, or break access to backups**. A backup placed in a separate bucket that still shares the same administrative account, the same credentials, and the same deletion permissions can still be destroyed during an attack that compromises production privileges.

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, independent backup storage supports the key lifecycle from **generation, provisioning, storage, usage, rotation, and revocation to destruction**. It connects **symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing**.

For example, a Billing system uses KMS/HSM to protect KEKs, DEKs encrypt invoices, and a database stores ciphertext. A ransomware attack compromises production administrative privileges. If ciphertext backups, key version metadata, and recovery material all reside in the same account under those administrative privileges, the attacker can delete both the data and recoverability. An independent design establishes a **recovery boundary** that production privileges cannot unilaterally alter.

> **Principle:** A backup is truly independent only when **administrative paths, deletion permissions, credentials, recoverability, and integrity evidence** are protected against the same incident capable of destroying production.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **independent backup storage** from merely creating an additional copy within the same environment.
2. Design separation across **accounts, regions, networks, identities, administrators, and auditing**.
3. Distinguish encrypted data backup, key material backup, key metadata backup, and recovery evidence.
4. Select appropriate models for **KMS, HSM, wrapped DEKs, signing keys, and key hierarchies**.
5. Protect backups using **immutability/WORM, offline copies, encryption, integrity manifests, and quorum approvals**.
6. Design retention, RPO/RTO, restore order, key custody, and recovery drills.
7. Recognize risks of **ransomware, credential compromise, circular dependencies, and backup poisoning**.

## 2. Why a Backup Inside Production is Insufficient

Suppose production contains:

~~~text
Production account:
    Database
    Ciphertext object store
    KMS key / HSM partition
    Backup bucket
    Backup job
    IAM administrator
~~~

If an attacker compromises the account administrator role, they can simultaneously:

- Delete the database and the backup bucket.
- Alter retention or disable versioning.
- Delete snapshots/replicas.
- Modify the backup job to produce corrupted copies.
- Disable or schedule deletion of the KEK.
- Modify IAM to block the recovery team.
- Delete logs or falsify manifests.

**Different storage locations do not imply different trust boundaries.** Two buckets in the same account may fall under the same administrative authority; two regions may share the same identity provider and the same control plane.

### A Comparative Example

| Design | What It May Protect Against | Remaining Weaknesses |
| --- | --- | --- |
| Two directories on the same host | Mitigates simple accidental deletion | Host loss/ransomware destroys both |
| Two buckets in the same account | Certain object-level errors | Account admin can delete both |
| Two regions in the same account | Certain regional outages | Shared identity/admin/control plane |
| Separate backup account, separate credentials | Separates production privileges | Must control trust, recovery roles, and governance |
| Backup account + immutable copy + offline copy | Reduces simultaneous alteration/deletion risk | Still requires integrity checks, key recovery, and restore testing |
| Offline copy held by independent custodians | Isolated from daily network paths | Carries media loss, procedural error, and recovery failure risks |

### Independence Must Be Evaluated Across Multiple Dimensions

Do not ask only **"where is the backup stored?"**—also ask:

- Who holds write, read, delete, and retention-change permissions?
- Can production credentials assume a role in the backup account?
- Can backup admins log into production?
- Can one compromised IdP grant permissions to both sides?
- Do backup logs reside in the same account where an attacker can delete them?
- Does the recovery key depend on the very system being restored?
- Does an independent person or workflow verify restoration?

## 3. Distinguishing Four Types of Assets to Back Up in Key Management

In key management systems, "key backup" can refer to vastly different assets. Inventory them separately.

| Type | Examples | Purpose | Notes |
| --- | --- | --- | --- |
| **Encrypted data backup** | Database snapshots, object ciphertext, archives | Restore business data | May be unusable if keys are lost |
| **Key material backup** | HSM secure backup, wrapped key blob, recovery shares | Restore key usability | Depends on key type and provider mechanism |
| **Key metadata/config backup** | Key ID/version, purpose, attributes, policies, alias mappings | Reconstruct relationships and usage rules | Contains no raw secrets |
| **Recovery evidence** | Manifests, checksums, approvals, audits, certificate chains | Verify provenance and integrity | Must be kept independently and tamper-resistant |

### 3.1. Encrypted Data Backup

Data copies may include:

- Ciphertext.
- Nonce/IV and authentication tag.
- AAD or information needed to reconstruct AAD.
- Wrapped DEK.
- Key ID/material version.
- Schema version, record ID, and routing metadata.
- Database transaction/log sequence or object version.

**Having ciphertext without key version metadata and a way to recover the key can render the backup undecryptable.**

### 3.2. Key Material Backup

Not every key is permitted to be exported. Forms may include:

- **HSM vendor-supported secure backup:** material backed up in the device's protected format, typically dependent on backup domains/partitions and restore workflows.
- **Wrapped key backup:** keys wrapped under a controlled wrapping key.
- **KMS provider-managed durability/replication:** provider manages material and availability per service semantics; customers are not necessarily allowed to export raw keys.
- **Recovery shares or quorum material:** split recovery information under split-knowledge workflows.
- **Public key/certificate archive:** public data for historical verification; not a private key backup.

**Never export raw keys arbitrarily just to create a backup.** Always comply with key usage, exportability, custody policies, and backup mechanisms designed for the specific device/service.

### 3.3. Metadata/Config Backup

Metadata is generally not secret like raw keys yet may be sensitive regarding architecture and permissions. Store:

- Key ID, version, purpose, algorithm, and state.
- Owner, custodian, workload principal, and scope.
- Key policy/IAM revisions, grants, and allowed operations.
- Parent/child lineage if KDF is used.
- KEK–wrapped DEK dependencies.
- HSM partition, token/object identifier, and backup-set reference.
- Rotation, activation, revocation, and destruction history.
- Mappings from ciphertext/archives to key versions.

### 3.4. Recovery Evidence

Evidence answers **where did this backup originate, was it altered, who created it, and who approved restoration?** It includes manifests, signatures, digests, event references, timestamps, chain of custody, and restore test results.

## 4. Independence Model: Separating Control Plane and Recovery Plane

A reference design separates production and backup into two administrative domains.

~~~mermaid
flowchart LR
    subgraph PROD["Production trust domain"]
      APP[Workloads]
      DB[(Ciphertext database)]
      KMS[KMS / HSM production]
      APP --> DB
      APP --> KMS
      DB --> JOB[Backup export job]
      KMS --> META[Key metadata export]
    end
    subgraph REC["Independent recovery domain"]
      ING[Restricted backup ingest]
      IMM[(Immutable backup storage)]
      OFF[(Offline / isolated copy)]
      VAULT[Recovery evidence vault]
      ING --> IMM
      IMM --> OFF
      ING --> VAULT
    end
    JOB --> ING
    META --> ING
    IMM --> RESTORE[Approved restore workflow]
    OFF --> RESTORE
    VAULT --> RESTORE
~~~

**The backup data path can flow from production to the recovery domain**, yet production administrative privileges must never automatically become privileges to alter or delete stored copies.

### Boundaries to Separate

1. **Account/subscription/project:** backups reside in a dedicated account.
2. **Identity:** backup credentials do not reuse production service accounts.
3. **Administrator:** backup administrators are not automatically production admins.
4. **Network:** ingest paths are restricted; backup storage does not expose broad write APIs.
5. **Audit:** logs ship to a separate storage domain with independent deletion permissions.
6. **Retention:** production cannot unilaterally shorten retention or break legal holds.
7. **Recovery approval:** restore requires authentication and approval scaled to risk.
8. **Key custody:** recovery material is held under dedicated workflows, inventoried, and checked periodically.

### Account Separation Alone May Still Be Insufficient

If the backup account accepts role assumption from production root/admin, or both depend on a single compromisable IdP, independence degrades. Threat modeling must cover **identity federation, break-glass, organization policies, service control policies, billing/admin ownership, and audit controls**.

## 5. Required Layers of Independence

| Layer | Recommended Design | Verification Question |
| --- | --- | --- |
| **Logical** | Dedicated account/project/tenant | Can a production admin alter backup policies? |
| **Identity** | Independent IdP/roles/credentials or bounded trust | Does one compromised credential open both domains? |
| **Administrative** | Independent backup custodians and approvers | Can one person write, delete, and approve restores? |
| **Network** | Private ingest, isolated restore network, offline media | Can a production host reach and delete backups? |
| **Geographic** | Separate region/site per BCP/DR | Does a regional outage impact both? |
| **Storage** | Immutable/WORM/versioned/object-lock or offline | Can copies be modified/deleted within retention? |
| **Cryptographic** | Appropriate backup encryption keys and signing evidence | Does losing production KEK lose backup keys? |
| **Audit** | Independent, append-only logs and alerting | Can an attacker delete both events and alerts? |
| **Process** | Dual control, approvals, restore drills | Can recovery happen without relying on a single admin? |

### The "Blast Radius" Principle

**The goal is not creating as many accounts as possible**, but reducing the number of layers breakable by the same credential, the same admin, the same misconfiguration, or the same geographic incident.

## 6. Immutable, WORM, and Offline Backups

### 6.1. Immutable Storage

**Immutable backups** are copies protected against modification or deletion for a configured duration or condition. Common mechanisms include:

- Object lock with appropriate retention modes.
- WORM (*Write Once, Read Many*) storage.
- Snapshot locks or retention locks.
- Append-only repositories.
- Versioned object storage with restricted version deletion permissions.

Terminology and semantics vary across products. Verify **who can bypass, shorten, or alter retention**, when locks take effect, and deletion permissions after retention expires.

### 6.2. WORM Does Not Automatically Prove Data Correctness

An attacker may feed **maliciously encrypted backups or altered data** into an immutable store. WORM preserves that copy reliably, meaning it can also reliably preserve a **bad copy**.

Therefore, require:

- Backup manifests and checksums.
- Authentication of backup sources and job identities.
- Manifest signatures from an independently protected signer.
- Versioning and chain-of-custody.
- Restore testing and post-restore data verification.

### 6.3. Offline Backups

Offline copies may be media or repositories not routinely connected to the production network. They reduce the risk of ransomware spreading via credentials/networks, yet require:

- Media management, serials, locations, and custodians.
- Media encryption and protection of recovery keys.
- Procedures for moving media in and out of isolation zones.
- Malware scanning and integrity verification prior to restoration.
- Checking physical media lifespan, formats, and reading hardware.
- Rehearsing recovery when primary custodians are absent.

### 6.4. Combining Multiple Layers

~~~text
Copy A: production snapshot — for fast recovery
Copy B: immutable backup account — prevents unauthorized deletion/modification
Copy C: offline or isolated media — reduces wide-scale ransomware impact
Evidence: manifest, signature, audit, and restore tests — verifies provenance
~~~

Not every system needs three copies in the exact same way; copy count and placement must depend on RPO/RTO, data value, threat model, and retention requirements.

## 7. The 3-2-1 Rule and How to Apply It to Key Backups

The **3-2-1** rule is commonly stated as:

- Keep at least **3 copies of data** (including production).
- Store across at least **2 different media types or storage domains**.
- Keep at least **1 copy offsite**.

For key management, do not apply this mechanically as if **every raw key must have three exported copies**. What must be backed up are **valid recoverable assets**, using mechanisms safe for each key type.

### Commonly Used Extensions

Some organizations add:

- **1 immutable copy**.
- **1 offline/air-gapped copy**.
- Periodic restore testing.

This strengthens ransomware resilience rather than serving as a mandatory uniform standard for every organization.

### 3-2-1 by Asset Group

| Asset | Implementation Examples |
| --- | --- |
| Database/ciphertext | Snapshots, immutable object backups, offsite copies |
| Wrapped DEKs | Backed up alongside data and metadata, integrity-protected |
| HSM backup sets | Vendor-supported secure backups, copy stored in an independent location |
| KMS metadata/policies | Configuration exports and event references; material per provider semantics |
| Public certificates/JWKS history | Archives with integrity and provenance |
| Recovery shares | Stored separately, distributed across custodians, inventoried, with quorum |
| Audit/manifests | Append-only/WORM and independent copies |

**Never create extra raw secret copies violating policy** merely to hit the 3-2-1 numbers.

## 8. Backup Encryption: How Backup Protection Keys Must Be Managed

Backups typically contain sensitive data and may outlive production data. Both **confidentiality, integrity, and recoverability** must be protected.

### 8.1. Encrypting Backups

Envelope encryption can be used:

~~~text
backup plaintext stream
    -- AEAD with backup DEK -->
backup ciphertext
    -- wrap backup DEK with backup KEK -->
wrapped backup DEK
~~~

Where:

- **Backup DEK** encrypts a backup set or segment per design.
- **Backup KEK** protects the backup DEK.
- Key ID/version, nonce, tag, AAD, and manifest are stored alongside.
- The Backup KEK is protected in a trust domain with independent recoverability.

### 8.2. Avoiding Circular Dependencies

A dangerous flaw is:

~~~text
Reading backups requires the backup KEK.
Recovering the backup KEK requires the production KMS.
Production KMS is the lost system.
=> Recovery is impossible.
~~~

If backups are meant to recover after a production KMS outage, **do not make all backup decryption depend solely on that KMS**. Design an approved recovery path, such as an independent HSM backup domain, separately protected backup KEK, or provider-supported recovery mechanism.

### 8.3. Avoid Arbitrary Shared KEKs

A backup KEK can carry a large blast radius. Decide:

- Scoped per backup domain, service, dataset, or environment?
- Who is permitted to `Wrap/Unwrap`?
- Non-exportable or hardware-protected?
- Quorum required for restoration?
- How many backups are affected by backup KEK rotation?
- If the backup KEK is compromised, must backups be rewrapped or re-encrypted?

### 8.4. Separating Production and Recovery Privileges

Production workloads may be allowed to **write backup streams to an ingest endpoint**, yet not read/delete stored backups. Recovery operators may be allowed to **read an approved backup set after approval**, yet not automatically alter production KMS policies.

## 9. HSM Backup and Recovery

HSMs can have dedicated **secure backup/restore** mechanisms, distinct from copying keystore files.

### Verify Before Deployment

- Are key objects permitted to be backed up?
- Which **backup key, cloning domain, partition, or quorum secret** encrypts/protects the backup?
- Does the backup include key attributes and metadata?
- Which target devices/partitions/models/firmware versions support restoration?
- Does it require a specific number of HSMs, security officers, or M-of-N?
- Do backup sets depend on specific serial numbers, firmware, vendor licenses, or domains?
- Does restoration preserve `CKA_SENSITIVE`, `CKA_EXTRACTABLE`, `CKA_SIGN`, `CKA_DECRYPT`, and other attributes?
- Can key identity be verified post-restore via key check value/fingerprint or test operations?

### HSM Backup Does Not Mean Raw Key Export

A backup format may retain key material in a **vendor/HSM domain protected form**, preventing operators from viewing raw bytes. That is typically a property worth preserving.

### Common Mistakes

1. Backup files exist yet the **backup domain key** is lost.
2. Backup domain exists yet insufficient quorum custodians remain.
3. Attempting restoration onto incompatible hardware.
4. Key objects restore with **different attributes/policies** than originals.
5. Restored without knowing whether keys hold the required material/versions.
6. Backing up only the HSM while missing certificates, key labels, inventories, and consuming applications.
7. A single HSM admin can delete both backups and production keys.
8. Never testing restoration on standby hardware.

**Treat HSM backups as valid only after testing restoration and verifying semantics on actual models/firmware.**

## 10. Managed KMS Services: Replication Differs from Independent Backup

Many managed KMS offerings manage key material inside provider infrastructure. Customers may have features such as:

- Regional/multi-region key replication.
- Automatic durability and high availability.
- Key versioning/rotation.
- Import/export or external key stores depending on key type.
- Product-specific backup/restore or recovery workflows.

**Not every KMS allows exporting or backing up raw key material.** For some keys, the provider manages durability; the customer's responsibility is backing up **metadata, policies, grants, aliases, dependency mappings, ciphertext, and recovery configurations** according to exact service semantics.

### Replication May Share the Same Control Plane

A key replica in another region protects against some regional outages, yet may still be impacted by:

- Compromised administrator accounts.
- Modified policies or grants.
- Shared deletion of keys/replicas.
- Modified organization-level policies.
- Billing/tenant suspension or provider bugs.
- Misconfigurations synchronized across regions.

### Design Questions to Ask

1. Does the key have **multi-region replication** or merely independent keys in another region?
2. How does deleting the primary affect replicas?
3. Who is allowed to disable, schedule deletion, or change policies?
4. What deletion protections/retentions/approvals exist?
5. If the production account/IdP is lost, can the recovery team still access KMS?
6. Is there a way to reconstruct **metadata, IAM, and dependency maps** if resources cannot be restored?
7. Which key encrypts backup data and is there a decryption path when production KMS is unavailable?

**Never call replication an independent backup if permissions and failure domains remain shared.**

## 11. Protecting Metadata and Data–Key Mappings

A ciphertext backup requires metadata to locate the exact key and reconstruct decryption steps.

### Recommended Metadata Fields

| Field | Why It Is Needed |
| --- | --- |
| `backupSetId` | Identifies a backup collection |
| `sourceSystem` / environment | Identifies source and trust domain |
| `createdAtUtc` | Identifies snapshot timestamp |
| `dataVersion` / transaction watermark | Restores exact data point |
| `keyId` / `materialVersion` | Selects exact key version |
| `keyPurpose` / algorithm | Prevents misusing keys |
| `wrappedDekReference` | Locates wrapped DEK |
| `nonce` / `tag` / AAD profile | Executes authenticated decryption |
| `schemaVersion` | Parses and decodes right format |
| `manifestDigest` | Verifies integrity |
| `manifestSignatureRef` | Verifies backup origin |
| `retentionUntil` / legal hold | Prevents premature deletion |
| `restoreDependencyRefs` | Establishes restoration order |

### Attackers Can Tamper with Metadata to Cause Data Loss

For instance, an attacker swaps `keyId` from `billing-dek-v3` to `test-key-v1`, or alters AAD/tenant ID. The result can be decryption failure or, worse, misrouted data if applications lack validation checks.

Require **integrity-protected manifests**, versioned metadata, and restore tools validating **key purpose, tenant, source, and schema** prior to decryption.

### Never Put Raw Secrets into Manifests

Manifests should reference only key IDs/versions and wrapped material per policy. Never record raw DEKs/KEKs, private keys, HSM PINs, or recovery passwords.

## 12. Backup Integrity and Authenticity

**Checksums** detect accidental data alteration; **digital signatures or MACs** authenticate manifest origin under the chosen trust model.

### Distinctions

| Mechanism | What It Detects | What It Does Not Prove Alone |
| --- | --- | --- |
| Simple CRC/checksum | Transmission/random errors | That an attacker did not alter both data and checksum |
| SHA-256 digest | Bytes differing from manifest | Who created the manifest |
| HMAC | Manifest created by a party holding the shared secret | Individual identity if multiple parties know the key |
| Digital signature | Manifest signed by the corresponding private key | Whether the signer was authorized for the backup |
| Immutable storage | Written copy was not altered under lock conditions | That the initial copy was correct or non-malicious |
| Trusted timestamp | Time proof for stamped object | Business validity of the data source |

### What a Backup Manifest Might Contain

~~~yaml
schemaVersion: "1"
backupSetId: "billing-prod-2030-05-12T0100Z"
source:
  system: "billing"
  environment: "production"
  accountRef: "prod-account-ref"
createdAtUtc: "2030-05-12T01:00:00Z"
content:
  objectCount: 12840
  totalBytes: 845000000
  archiveDigest:
    algorithm: "SHA-256"
    value: "example-digest-reference"
encryption:
  algorithm: "AES-256-GCM"
  backupKeyId: "backup-kek-v4"
  wrappedDekReference: "wrapped-dek-object-ref"
  aadProfile: "backup-envelope/v1"
dependencies:
  keyMetadataSnapshot: "key-inventory-snapshot-ref"
  policySnapshot: "policy-revision-ref"
  transactionWatermark: "db-lsn-reference"
retention:
  immutableUntilUtc: "2030-08-10T00:00:00Z"
evidence:
  signatureReference: "backup-manifest-signature-ref"
~~~

**This is an illustrative structure**, not a universal provider schema. Digests and signature bytes must be stored/verified in a well-defined canonical format.

### Why an Independent Manifest Signature Is Needed

If an attacker can alter both the archive and manifest simultaneously, a recomputed SHA-256 digest will still match. A signature from a **backup manifest signing key** protected in an independent trust domain detects tampering by anyone lacking signing authority.

However, if the signing key or signing API itself is compromised, signatures can be forged. Therefore, enforce **approval, provenance, auditing, and separation of duties**.

## 13. Backup Signing Keys Also Need a Recovery Plan

If manifests are signed with a signing key, determine:

- Does that key share the same trust domain as production signing keys?
- Who is allowed to sign manifests and what content gets signed?
- Is the private key non-exportable inside an HSM?
- Where are public verification keys/certificates archived?
- If the backup signing key is compromised, how are historical backups verified?
- Is there a timestamp/evidence archive?
- Is there a procedure to rotate the signing key while still verifying old manifests?

**Never use a production release-signing key to sign backup manifests merely because it already exists.** Purposes differ, as do blast radii and approval workflows.

## 14. Separating Write, Read, Delete, and Restore Privileges

Backup storage permissions should be scoped by **operation**, rather than granting a single "backup-admin" role full authority across all actions.

| Role | Appropriate Permissions | Permissions to Separate |
| --- | --- | --- |
| **Production backup writer** | Push backups to ingest path, scoped by source identity | Cannot read/delete/alter retention of stored backups |
| **Backup storage service** | Write objects, enforce retention and versioning | Cannot administer production keys |
| **Backup custodian** | Manage storage policies and lifecycle per approvals | Cannot unilaterally approve sensitive restores |
| **Recovery operator** | Read approved backup sets, restore to quarantine | Cannot alter immutable retention |
| **Security approver** | Approve break-glass, key recovery, and scope | Cannot directly modify/delete evidence |
| **Auditor** | Read audits and inspect evidence | Cannot modify backups/logs |
| **Production administrator** | Administer production | Has no permission to delete independent copies |

### Operations Matrix

~~~text
Production writer:
    PutBackup      = ALLOW (restricted ingest)
    ListAllBackups = DENY
    ReadBackup     = DENY
    DeleteBackup   = DENY
    ChangeRetention= DENY
    Restore        = DENY

Recovery operator:
    ReadApprovedSet= ALLOW (time-bound)
    RestoreToQuarantine = ALLOW
    DeleteBackup   = DENY
    ChangeRetention= DENY

Independent approvers:
    ApproveRestore = ALLOW (separate identities)
    RawKeyExport   = DENY by default
~~~

This is a logical matrix. IAM syntax, object lock bypasses, and root/admin privileges vary by product. Test **direct APIs, role assumption, service accounts, and break-glass**.

### Dual Control and Quorum

For high-risk recovery material, require **M-of-N approval**, split knowledge, or two independent custodians. Two-person approval is not needed for every routine backup object; quorum fits **root key restoration, opening backup domains, exporting/importing private keys, or large-scale sensitive data recovery**.

## 15. Identity and Credentials for the Backup Domain

A separate account that reuses the same **production admin credentials** can lose its independence.

### Recommendations

- Create dedicated **backup workload identities** for ingest.
- Never store backup admin credentials in the production secret store.
- Prevent production workloads from assuming backup custodian roles.
- Recovery identities must use MFA/strong authentication and time-bound elevation.
- Separate permissions for creating, approving, executing restores, and deleting.
- Keep break-glass credentials offline or in a separate vault, inventoried and tested.
- Alert when backup policies, retention, locks, or audit configs change.
- Periodically review trust relationships between both accounts.
- Maintain post-incident credential rotation procedures.

### Avoid Creating an Unrecoverable One-Way Dependency

If the backup account logs in solely via the **production IdP**, when the production IdP is compromised or unavailable, the recovery team loses access. Design an independently controlled and rehearsed identity recovery path; avoid unmanaged local accounts or unaudited backdoors.

## 16. Network Isolation and Ingest Flow

### Backup Write Flow Should Be Minimal

~~~mermaid
flowchart TD
    P[Production backup agent] -->|Authenticated push| I[Restricted ingest endpoint]
    I --> V[Validate source identity and manifest]
    V --> S[Write-only staging]
    S --> C[Content and malware checks]
    C --> L[Immutable retention lock]
    L --> A[Independent audit]
    A --> R[Recovery catalog]
    R --> Q[Approved restore workflow]
~~~

### Flow Design

1. Production agents connect only to **one required ingest endpoint**.
2. The endpoint authenticates source, backup set, time window, and manifest.
3. Writes go into staging with narrow privileges.
4. Verify checksums/signatures, format, size, object count, and policy.
5. Move into **immutable retention** only after validation passes.
6. Separate ingest permissions from list/read/delete permissions.
7. Restoration passes through a **separate network/quarantine**, without connecting straight to production immediately.
8. Audit both allow/deny events, source identity, destination, backup ID, and retention.

### Preventing Backup Poisoning

An attacker may compromise production and submit altered backups carrying valid checksums computed by the attacker themselves. Cross-check against:

- Verified snapshots/transaction watermarks.
- Application-level consistency checks.
- Independent business controls or sources-of-truth.
- Multiple restore points over time.
- Malware scanning inside quarantine.
- Signatures/approvals from an independent backup pipeline.

**Integrity of bytes does not guarantee integrity of business content.**

## 17. Retention, RPO, and RTO

Independent backup storage must satisfy both **retention duration** and **actual recoverability**.

### Concepts

- **RPO (Recovery Point Objective):** maximum data loss by time acceptable to the business.
- **RTO (Recovery Time Objective):** target duration to restore the service.
- **Retention:** how long backups/evidence are kept.
- **Legal hold:** requirement to retain assets during investigation/litigation.
- **Cryptoperiod:** duration a key is permitted for defined operations; not synonymous with ciphertext or key backup retention.

### Example Targets

| Data Group | Example RPO | Example RTO | Notes |
| --- | --- | --- | --- |
| KMS/policy metadata | 1 hour | 4 hours | Requires snapshots upon significant changes |
| Key inventory/lineage | 1 hour | 4 hours | Keep history, not just current state |
| Database ciphertext | 15 minutes | 8 hours | Depends on transaction logs and volume |
| HSM secure backup | Per change/key ceremony | 1 day | Must test restoration on compatible hardware |
| Public cert/JWKS history | 1 day or per change | 4 hours | Needed for historical verification |
| Recovery evidence/audit | Per policy | 1 day | Protect integrity and retention |

**These numbers are examples only**, not universal SLAs. RPO/RTO must be approved by owners based on business impact and validated by drills.

### Key Retention and Data Retention Differ

Ciphertext may need 10-year retention while a DEK stops encrypting new data after 1 year. Nevertheless, **the old key or ability to recover the old key may still be required** to read archives throughout retention.

Never destroy a key solely because its **originator cryptoperiod ended**. Factor in data retention, backups, legal holds, and restore dependencies.

## 18. Backup Catalog and Inventory

Controlled restoration is impossible without knowing **which backup set contains what, which keys it depends on, and which copies passed verification**.

### What the Catalog Should Record

- Backup set ID, source system, environment, region, and creation time.
- Data type: ciphertext, wrapped DEK, key metadata, HSM backup set, public trust.
- Digest/checksum, manifest signature reference, and validation status.
- Key ID/version/purpose, wrapping key version, and key lineage.
- Storage account/bucket/media ID and immutability retention.
- Transaction watermark, snapshot ID, database/schema version.
- Restore prerequisites, software/firmware compatibility.
- Custodian, approver, restore history, and test results.
- Legal hold, expiry, and destruction approval.

### Do Not Store the Catalog Solely in Production

If the catalog is the sole index for finding backups yet a production admin can delete the catalog, backup files may remain intact while becoming **impossible to locate or interpret for restoration**.

Store catalog snapshots in an **independent backup domain or evidence vault** with integrity and version history. The catalog itself must also undergo restore testing.

## 19. Backup KDF, HSM Recovery Shares, and Split Knowledge

Some systems use a **master key, seed, or recovery shares** to recover the key hierarchy.

### Split Knowledge

Split knowledge divides secrets or required recovery information so no single individual holds the entirety. For instance, a recovery process requires **3 of 5 custodian shares**.

### M-of-N Quorum

Quorum can control:

- Restoring an HSM backup domain.
- Unlocking partition/root KEK recovery.
- Recovering CA signing keys.
- Importing private keys with broad impact.
- Executing break-glass decryption.

### What Must Be Managed

1. Shares carry identifiers, versions, and inventory; never mix old and new sets.
2. Different custodians—do not let one person control all shares.
3. Each share stored in an **independent protection zone**, sealed and inventoried.
4. Procedures for custodian replacement, lost shares, suspected compromise, and revocation.
5. Periodic quorum rehearsals using **test material**.
6. Never photograph/scan shares into tickets or unapproved cloud drives.
7. Backup shares also need backup/DR, yet avoid copying in ways that break split knowledge.
8. Audit participants, purpose, timestamps, and outcomes.

### Not All HSMs Use the Same Mechanism

Some devices use M-of-N activation, some use backup domain keys, quorum tokens, or vendor-specific workflows. Do not treat split knowledge terminology as if it were a universal standard API.

## 20. Restore Order: Restoring Along the Dependency Graph

A database backup may fail to decrypt if key hierarchies, metadata, and trust are not yet ready.

~~~mermaid
flowchart TD
    I[Incident containment and clean recovery environment] --> A[Restore identity and admin access]
    A --> E[Restore audit and evidence catalog]
    E --> M[Restore key metadata and policy]
    M --> H[Recover HSM/KMS/key backup domain]
    H --> T[Verify key identity and permitted operations]
    T --> D[Restore ciphertext, wrapped DEKs and database]
    D --> V[Validate manifest, AEAD tags and data consistency]
    V --> Q[Quarantine application and test reads]
    Q --> P[Approve controlled production cutover]
~~~

### Order May Vary

This is a sample dependency flow. If the provider KMS remains operational and only the database is lost, KMS restoration is unnecessary. If an HSM fails, recover the **HSM backup domain and quorum** prior to decryption. If the production IdP is compromised, establish independent recovery identities first.

### Never Push Unverified Data Straight into Production

Restore into **quarantine/staging**:

- Verify manifest/signatures.
- Check key IDs and purposes.
- Test decrypt/verify with test records or approved samples.
- Verify schema and transaction consistency.
- Scan for malware/IOCs if ransomware occurred.
- Confirm no planted policies or startup scripts exist.
- Cut over only after approval.

## 21. Integrity Checks: Checksums, Signatures, and Test Decryption

### Three Verification Layers

1. **Storage integrity:** do backup bytes match the digest/manifest?
2. **Cryptographic integrity:** do wrapped keys and AEAD ciphertexts verify?
3. **Application consistency:** does restored data match schemas, relations, and business invariants?

### Never Use Standalone Checksums as Proof of Authenticity

If both archive and checksum reside where an attacker can modify them, they can recompute a matching checksum. Require manifests **signed by a backup signing key** in an independent trust domain or an equivalent authenticity mechanism.

### Test Decryption

For AEAD ciphertext:

- Select a sample with clear metadata, AAD, and key version.
- Perform decryption inside an approved boundary.
- Verify the tag before consuming plaintext.
- Compare digests/business invariants against trusted reference data.
- Never log plaintext or DEKs.

**Do not merely test that an API returns `SUCCESS`**. Confirm the exact record, exact tenant, exact key version, and meaningful decrypted data.

## 22. Java 11+: Verifying Archive Digests and Manifest Signatures

The following example illustrates part of pre-restore verification:

- Stream the archive without loading the entire file into RAM.
- Compute SHA-256 and compare with the digest inside a **signature-verified manifest**.
- Verify the manifest's detached signature using a public key loaded from an **independent trust store**.
- Contains no private keys, raw DEKs, or credentials.
- Separates manifest signature verification from archive digest verification.

**This example does not implement PKI path validation, TSA, object lock, HSM, or a canonical manifest parser.** Production must validate certificate/trust chains and manifest formats per chosen standards.

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.SecureRandom;
import java.security.Signature;
import java.util.Arrays;

public final class BackupManifestVerifierDemo {

    static byte[] sha256(Path archive) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[64 * 1024];

        try (InputStream in = Files.newInputStream(archive)) {
            int read;
            while ((read = in.read(buffer)) != -1) {
                digest.update(buffer, 0, read);
            }
        } finally {
            Arrays.fill(buffer, (byte) 0);
        }
        return digest.digest();
    }

    static boolean verifyManifestSignature(
            PublicKey trustedBackupSigner,
            byte[] exactManifestBytes,
            byte[] detachedSignature) throws Exception {

        Signature verifier = Signature.getInstance("SHA256withRSA");
        verifier.initVerify(trustedBackupSigner);
        verifier.update(exactManifestBytes);
        return verifier.verify(detachedSignature);
    }

    static boolean verifyArchiveDigest(
            Path archive, byte[] expectedSha256) throws Exception {

        byte[] actual = sha256(archive);
        try {
            return MessageDigest.isEqual(actual, expectedSha256);
        } finally {
            Arrays.fill(actual, (byte) 0);
        }
    }

    static byte[] signManifest(PrivateKey testKey, byte[] manifest)
            throws Exception {
        Signature signer = Signature.getInstance("SHA256withRSA");
        signer.initSign(testKey, new SecureRandom());
        signer.update(manifest);
        return signer.sign();
    }

    static String toHex(byte[] bytes) {
        StringBuilder result = new StringBuilder(bytes.length * 2);
        for (byte value : bytes) {
            result.append(String.format("%02x", value & 0xff));
        }
        return result.toString();
    }

    static byte[] fromHex(String hex) {
        if (hex == null || (hex.length() & 1) != 0) {
            throw new IllegalArgumentException("Invalid hex digest");
        }
        byte[] result = new byte[hex.length() / 2];
        for (int i = 0; i < result.length; i++) {
            int high = Character.digit(hex.charAt(i * 2), 16);
            int low = Character.digit(hex.charAt(i * 2 + 1), 16);
            if (high < 0 || low < 0) {
                throw new IllegalArgumentException("Invalid hex digest");
            }
            result[i] = (byte) ((high << 4) | low);
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: BackupManifestVerifierDemo <archive-path>");
        }

        Path archive = Path.of(args[0]);

        // Demo generates an ephemeral signer to illustrate sign/verify flow.
        // Production must load the public key from a verified independent trust store,
        // never pulling an unverified trust anchor from the backup archive itself.
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(3072, new SecureRandom());
        KeyPair testSigner = generator.generateKeyPair();

        byte[] archiveDigest = sha256(archive);
        String digestHex = toHex(archiveDigest);
        byte[] manifestBytes = (
                "schemaVersion=1\n"
                + "backupSetId=demo-backup\n"
                + "archiveSha256=" + digestHex + "\n")
                .getBytes(StandardCharsets.UTF_8);
        byte[] manifestSignature = signManifest(
                testSigner.getPrivate(), manifestBytes);

        boolean signatureValid = verifyManifestSignature(
                testSigner.getPublic(), manifestBytes, manifestSignature);

        if (!signatureValid) {
            throw new SecurityException("Manifest signature invalid");
        }

        byte[] expectedArchiveDigest = fromHex(digestHex);
        boolean archiveValid;
        try {
            archiveValid = verifyArchiveDigest(
                    archive, expectedArchiveDigest);
        } finally {
            Arrays.fill(expectedArchiveDigest, (byte) 0);
            Arrays.fill(archiveDigest, (byte) 0);
        }

        if (!archiveValid) {
            throw new SecurityException("Archive digest mismatch");
        }

        System.out.println("Manifest signature: VALID");
        System.out.println("Archive digest: MATCH");
        System.out.println("Restore gate: READY FOR FURTHER VALIDATION");

        // Test detecting a manifest tampered with after signing.
        byte[] tampered = Arrays.copyOf(
                manifestBytes, manifestBytes.length + 1);
        tampered[tampered.length - 1] = (byte) '!';
        boolean tamperedAccepted = verifyManifestSignature(
                testSigner.getPublic(), tampered, manifestSignature);
        System.out.println("Tampered manifest accepted: "
                + tamperedAccepted);

        // READY does not mean automatic production restore is permitted.
        // Must verify retention, key dependencies, malware,
        // AEAD integrity, transaction consistency, and approvals.
    }

}
~~~

### How Does the Demo Differ from Production?

The demo generates an ephemeral RSA pair to run standalone and test the sign/verify flow. In production, **never use a key pair generated inside the same process to self-authenticate itself**: the public key/certificate must come from an independent trust store, validating chain, purpose, status, and policy. Automatically trusting a public key embedded inside an unverified archive lets an attacker swap both the manifest and the public key to forge a matching pair.

### Limitations to Understand

- SHA-256 confirms **bytes match the digest**, not who created the archive.
- Signatures authenticate the manifest under a public key, yet still require **verifying certificates/trust and signer authority**.
- The demo's manifest format uses simple fixed encoding; production needs versioned canonical formats with explicit length/escaping and tested parsers.
- `Arrays.fill` is best-effort only; buffers do not hold raw keys here yet are still cleared after reading.
- Contains no automated restoration or key import logic into KMS/HSM.
- Never treat `READY FOR FURTHER VALIDATION` as approval for production restoration.

## 23. Recovery Tests and Restore Drills

**A backup that has never been restore-tested is merely an assumption about recoverability.**

### Testing Tiers

| Tier | Test | Objective |
| --- | --- | --- |
| **Level 1 — Inventory** | Check backup sets, manifests, retention, and key refs | Able to locate the exact copy |
| **Level 2 — Integrity** | Verify digests/signatures and object versions | Detect tampered copies |
| **Level 3 — Key recovery** | Restore test keys/HSM backups to test hardware | Verify key backup mechanisms |
| **Level 4 — Data recovery** | Restore ciphertext and decrypt samples | Verify key/data dependencies |
| **Level 5 — Application recovery** | Start app in quarantine | Verify schema and business flows |
| **Level 6 — Full DR** | Rehearse losing production account/region/IdP | Prove independence and RTO/RPO |

### Scenarios to Test

- Total loss of the production account.
- Compromised production IdP or credentials.
- Primary KMS unavailable or key disabled.
- Primary HSM failed or partition lost.
- Ransomware deletes production and attempts to delete backups.
- Backup writer sends corrupted data.
- Backup KEK/recovery shares missing one custodian.
- Restore requiring an older key version to read archives.
- Missing or corrupted backup metadata.
- A backup copy lacking integrity evidence.

### Measurements

- Time to detect invalid backups.
- Time to grant approved recovery permissions.
- Time to recover keys and metadata.
- Time to restore ciphertext and verify AEAD.
- Percentage of backup sets successfully restored.
- Variance between actual RPO and target.
- Number of steps depending on a single person or credential.
- Ability to complete when production IdP/admins are unavailable.

## 24. Ransomware and Backup Poisoning

### Ransomware

Attackers can encrypt/delete production and hunt for backups via:

- Shared credentials.
- Network mounts or backup agents running with high privileges.
- Backup admin tokens stored inside production.
- APIs deleting snapshots/object versions.
- Turning off retention/immutability before deletion.
- Corrupting the backup catalog to prevent finding good copies.

**Immutable/offline copies** raise the cost and difficulty of such attacks, yet do not replace identity, retention, and restore testing controls.

### Backup Poisoning

A backup may be created after an attacker has already altered data or planted persistence. Keeping only the latest copy can cause immutable storage to durably preserve **a compromised state**.

Countermeasures:

- Retain multiple restore points over time.
- Determine the **earliest plausible compromise** and restore from before that timestamp.
- Inspect for malware/IOCs and application invariants.
- Use transaction watermarks and independent sources-of-truth.
- Quarantine prior to restoration.
- Do not automatically pick the latest copy purely by newest timestamp.

### Clean Recovery

When production compromise is suspected, stand up a clean recovery environment, inspect images/configs/dependencies and credentials before reconnecting production. Restoring a clean database while running compromised applications or startup scripts causes reinfection.

## 25. Recovery Key Custody and Break-Glass

Storage independence helps nothing if, when restoration is needed, nobody holds permissions or knows how to open backups.

### Break-Glass Must Be Designed Upfront

- Dedicated **recovery roles** granted least privilege and bounded duration.
- MFA or strong authentication.
- Independent approval matched to scope.
- Quorum for root key/HSM recovery where needed.
- Credentials kept separate from production.
- Every use emits audits to an independent domain.
- Post-recovery, revoke elevated credentials and review all actions.
- Never let a single individual control backups, key recovery, and log deletion.

### Avoid

1. Recovery passwords stored solely in the production password manager.
2. HSM backup keys held by a single person.
3. Quorum shares stored in the same safe or the same cloud drive.
4. Break-glass accounts never tested and already expired.
5. Restore admins holding permission to delete backup evidence.
6. Restore tools defaulting to suspected-compromised production credentials.
7. Procedures requiring email approval from an email system that is currently down.

**Break-glass is a controlled recovery path**, not an unaudited superuser account.

## 26. Backup Retention and Destruction

Backups must follow an explicit lifecycle:

~~~text
Created
  -> Validated
  -> Immutable / Retained
  -> Eligible for restore
  -> Retention expired or legal hold released
  -> Approved destruction
  -> Destruction evidence archived
~~~

### Preconditions Before Deletion

- Retention period has expired.
- No active legal holds, investigations, or regulatory holds.
- Verified replacement exists if policy requires.
- No remaining ciphertext/archive dependency on the key backup set being deleted.
- Independent quorum/approvals completed.
- All replicas, versions, offline media, and catalog references identified.
- Destruction evidence appropriate to provider/media.

### Crypto-Erasure

Some designs rely on **destroying the backup encryption key** to render ciphertext undecryptable. Understand clearly:

- Do key copies remain in HSM backups, escrow, caches, or replicas?
- Do alternate DEK/KEK backups exist?
- Do plaintext data or unencrypted backups exist?
- Is that key shared across multiple backup sets?
- Do legal holds or retention obligations apply?

**Crypto-erasure cannot be declared successful merely because an alias was deleted or a KMS resource disabled.** Evidence covering key material, replicas, backups, and all out-of-band copies is required.

## 27. Case Study A — Ransomware Compromises the Production Account

### Context

A system stores invoices as ciphertext. The database, KMS keys, backup bucket, and backup job all reside in the same production account. An attacker compromises the production admin and deletes the database, snapshots, and backup objects while scheduling KEK deletion.

### Why Did the Architecture Fail?

- Backup storage and production shared admin trust.
- Backup writer held broad list/delete permissions.
- No independent immutable retention.
- Key policies and backup catalog shared the same admin domain.
- No tested offline copy.

### Improved Design

1. Create a dedicated backup account with independent identities and administrators.
2. Production writer is restricted solely to pushing to an ingest endpoint.
3. Backup service verifies manifests before writing to immutable storage.
4. Maintain offline/isolated copies aligned with risk tiers.
5. Store key metadata, wrapped DEKs, and ciphertext dependency maps.
6. Protect recovery keys/backup domains with independent HSM/quorum controls.
7. Ship audits and alerts on retention changes/deletions to a separate domain.
8. Rehearse restoration when the production account is inaccessible.

### Lesson

**A backup in another region that a production admin can still delete is not a sufficiently independent copy.**

## 28. Case Study B — HSM Backup Exists Yet Cannot Restore

### Context

Operations created an HSM backup file and stored it in an immutable vault. When the primary HSM failed, the team discovered the backup was tied to a backup domain whose recovery shares were lost; standby hardware had incompatible firmware.

### Root Causes

- Confirmed only that the backup file uploaded.
- Did not inventory quorum shares and custodians.
- Never tested restoration on a compatible HSM.
- Failed to document firmware/partition mappings.
- Lacked alternates when primary custodians were absent.

### Remediation

1. Build an HSM backup inventory with backup-set IDs, domains, hardware compatibility, and key object references.
2. Manage recovery shares under split knowledge/quorum.
3. Store integrity-protected firmware/partition/config info.
4. Periodically test restoration with test material on standby hardware.
5. Verify key identities/attributes post-restore.
6. Rehearse with one custodian absent per quorum policy.
7. Record test results and remediation owners.

### Lesson

**Backup file existence does not mean keys are recoverable.** Verified restore paths, quorum, and compatibility prove recoverability.

## 29. Case Study C — Ciphertext Backups Exist Yet KMS Metadata Is Lost

### Context

Database snapshots and ciphertext objects were stored in a separate backup account. However, the key inventory, alias mappings, key policy revisions, and `wrappedDEK -> keyVersion` mappings existed solely inside the lost production database.

### Consequences

- Unknown which DEK/KEK versions the ciphertext used.
- The `current` alias changed and no longer reflects historical keys.
- Several keys were deactivated yet are still needed to read archives.
- KMS resources may still exist, yet the recovery team lacks scope/permission knowledge.
- Restore tools risk trying wrong keys or misapplying tenant contexts.

### Remediation

- Periodically back up key inventories and metadata snapshots.
- Retain **material versions, key purposes, key IDs, parent-child lineage, and policy revisions**.
- Archive public cert/JWKS history and HSM object metadata.
- Store mappings across ciphertext, wrapped DEKs, and schema/AAD versions.
- Protect the catalog independently of production.
- Restore-test the entire dependency graph, not merely object data.

### Lesson

**Data backups and backups of the ability to interpret/decrypt that data must be designed together.**

## 30. Common Mistakes When Designing Independent Backup Storage

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Separate bucket yet same admin account | Attacker deletes both | Separate accounts and identities |
| Reusing production credentials to write and delete backups | Ransomware gains delete privileges over copies | Writer limited to push/write-only |
| Calling multi-region replication an independent backup | Shared control plane remains single point of failure | Separate failure domains and test account loss |
| Backing up only ciphertext without metadata | Unknown key version/AAD/schema | Back up dependency catalog |
| Exporting raw keys arbitrarily for backups | Increases exposure and violates key usage | Use HSM/KMS-supported backups |
| Backing up HSM yet losing quorum shares | Unable to restore keys | Custodian inventory and drills |
| Making production KEK the sole dependency for backups | Circular dependency when KMS is lost | Independent recovery key path |
| Using a backup KEK without backing up/recovering it | Backup ciphertext cannot be opened | Backup domain key custody |
| Sharing one backup KEK across all environments | Wide blast radius | Separate backup trust domains |
| Using WORM without verifying manifests | Durably preserves poisoned backups | Signatures, digests, provenance |
| Storing checksums where attackers can modify them | Attacker alters both archive and checksum | Independently signed manifests |
| Trusting manifest signatures without checking signer trust | Signing key may be forged/compromised | Trust chains, approvals, auditing |
| Backup signer sharing release-signing key | Mixes purposes | Dedicated signing key for backups |
| Untested offline media | May degrade or lack reading hardware | Media lifecycle and drills |
| Recovery IdP depending on production IdP | Access lost during production outage | Independent identity recovery |
| One person holding all recovery shares | Single-person compromise | Split knowledge/M-of-N |
| Production admin able to shorten retention | Premature backup deletion | Immutable locks and independent approvals |
| Keeping only the latest backup | May preserve attacker-altered state | Multiple restore points |
| Restoring straight to production | Malware/persistence reinfection | Quarantine and validation |
| Skipping AEAD tag checks after restore | Accepts unauthenticated data | Verify tags before committing |
| HSM restore without verifying attributes | Restored key gains overly broad privileges | Verify usage/non-exportability |
| Deleting old keys while ciphertext remains in retention | Historical data loss | Dependency scans and legal holds |
| Treating key disable as crypto-erasure | Replicas/caches/copies may remain | Destruction evidence |
| Catalog existing only in production | Unable to locate backups | Independent catalog archive |
| Never testing when one custodian is absent | Quorum fails in reality | Rehearse personnel continuity |
| Failing to log restore approvals | Untraceable who restored | Independent auditing |
| Backup ingest permitting list/read/delete | Production compromise reads/deletes backups | Separate API permissions |
| Failing to check clock/retention timestamps | Wrongful deletion or flawed retention | Trusted time and policy reviews |
| Backup writer sending altered data | Immutability locks malicious copies | Multiple restore points and clean sources |
| Recording RPO/RTO only on paper | Targets unproven | Measure via restore drills |

## 31. Production Checklist — Independent Backup Storage

### A. Trust Boundary Separation

1. **Storage account:** Are backups in an independent account/project/subscription?
2. **Identity:** Are production credentials blocked from assuming backup custodian roles?
3. **Administrators:** Are backup administrators independent with separate approvals?
4. **IdP:** If production IdP is compromised/down, do recovery identities still work?
5. **Network:** Can production push only to ingest paths without broad access?
6. **Region/site:** Do copies exist outside the primary geographic failure domain?
7. **Audit:** Do backup logs and retention changes reside in a domain undeletable by production admins?
8. **Break-glass:** Do independent recovery roles/credentials exist with MFA and time-bound elevation?

### B. Backing Up Key and Data Assets

9. **Data backup:** Are ciphertext, nonce/tag/AAD, schemas, and transaction watermarks saved?
10. **Key material:** Do backup/replication mechanisms fit each KMS/HSM/key type?
11. **No raw export by default:** Are raw keys kept unexported rather than duplicated for copy count?
12. **Metadata:** Are key ID/version, purpose, state, policy revisions, and lineage backed up?
13. **Wrapped DEK:** Can wrapped DEK mappings to KEK/version be reconstructed?
14. **HSM:** Are backup domains, partitions, attributes, firmware compatibility, and quorum inventoried?
15. **KMS:** Are provider replication/durability/deletion and recovery semantics understood?
16. **Certificates:** Are public verification material, certificate chains, and JWKS history archived?
17. **Recovery evidence:** Do manifests, signatures, digests, approvals, and audit references have independent copies?

### C. Protecting Storage and Backup Keys

18. **Immutable:** Are retention/WORM/Object Lock enforced and tested for bypass privileges?
19. **Offline:** Do offline/isolated copies exist where risk tiers require, with media lifecycle?
20. **Encryption:** Is backup ciphertext protected with appropriate backup DEKs/KEKs?
21. **Independent KEK:** Do backup keys have a recovery path not solely tied to production KMS?
22. **Quorum:** Does root/HSM/recovery material enforce split knowledge/M-of-N where appropriate?
23. **Manifest:** Are archive digests and manifest signatures verified via an independent trust store?
24. **Purpose separation:** Are backup signing keys isolated from release/signing keys per policy?
25. **Retention:** Is production prevented from shortening retention or removing legal holds?
26. **Catalog:** Do the backup catalog and restore dependencies have independent copies?
27. **Poisoning:** Are multiple restore points and independent validation sources maintained?

### D. Restoration and Operations

28. **Restore order:** Does a dependency graph cover identity, audit, metadata, HSM/KMS, ciphertext, and applications?
29. **Quarantine:** Are backups restored into an isolated environment before production cutover?
30. **Key verification:** Are key identity, attributes, and permitted operations verified after HSM/KMS restore?
31. **AEAD:** Does sample decryption verify tag/AAD/key version before trusting plaintext?
32. **Consistency:** Are transaction watermarks, schemas, and business invariants verified?
33. **RPO/RTO:** Are targets measured during realistic drills?
34. **Custodian continuity:** Can restoration reach quorum when a share holder is absent?
35. **Credential hygiene:** Are recovery credentials rotated/revoked after break-glass use?
36. **Audit:** Are all writes, reads, approvals, restores, and retention changes logged?
37. **Destruction:** Are keys/backups blocked from destruction while dependencies, retention, or legal holds remain?
38. **Drill cadence:** Does a schedule test key, data, and full-system restoration?
39. **Ransomware:** Are tabletop exercises run for compromised production admin and IdP scenarios?
40. **Evidence:** Are drill outcomes, failures, actual RPO/RTO, and remediation owners recorded?

## 32. Summary

**Independent backup storage** is a recovery boundary protected against incidents capable of destroying production. Separating buckets or regions solves only part of the problem; separation must span **accounts, identities, administrators, networks, retention, auditing, key custody, and restore approvals**. Production workloads should only push backups to an ingest path; backup custodians and recovery operators require dedicated, audited, time-bounded permissions.

In key management, consistently back up **ciphertext, wrapped DEKs, key metadata, policy/lineage, HSM recovery material, and evidence** per each service's capabilities. **KMS replication is not automatically an independent backup; HSM backup file existence does not prove restorability; WORM does not prove initial content accuracy; checksums do not prove origin.** Avoid circular dependencies where backups rely on the lost production KMS for decryption.

Recoverability is proven only through **restore drills**: verifying manifests, restoring identities and keys under proper quorum, inspecting key attributes, decrypting samples with valid AEAD tags, checking transaction/business consistency, and measuring RPO/RTO. Retain multiple restore points, quarantine restored data, and never destroy old keys while ciphertext/archives still depend on them. **A good backup is one that can be located, verified, and securely restored even when the primary production account, credentials, or control plane can no longer be trusted.**
