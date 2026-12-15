# Encrypted backup — Encrypting backups securely while keeping data recoverable

## 1. What is an encrypted backup?

An **encrypted backup** is a copy of data intended for recovery that is **encrypted using appropriately managed algorithms and keys** to restrict unauthorized access to its contents while the backup sits in a storage repository, traverses networks, or moves to a recovery environment.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the **Backups and copies** chapter goes beyond turning on an encryption checkbox. It requires understanding **data classification, minimization, purpose limitation, access control, retention, hard deletion, derived copies, and preventing stale data from reappearing on restore**. A backup is a **data copy with its own permissions, expiry, and risks**, not an exempt vault allowed to hold all information indefinitely.

A backup pipeline may consist of:

~~~text
Production DB and application objects
  -> snapshot/export/incremental backup job
  -> temporary buffers/staging
  -> compression/deduplication
  -> encryption/envelope encryption
  -> backup repository + replicas + archives
  -> catalog/manifests + recovery metadata
  -> restore into restricted recovery environment
~~~

At every step, you must know **whether data is plaintext or ciphertext, where the keys reside, who can decrypt, which copies exist, and when they will be deleted**.

### 1.1. Learning objectives

After this lesson, learners can:

1. Distinguish source data encryption, encryption in transit, backup encryption, and provider-managed encryption.
2. Design **confidentiality, integrity, availability, and recoverability** models for backups.
3. Describe envelope encryption, data keys, wrapping keys, KMS/HSM, and key lifecycles.
4. Scope keys by dataset/tenant/backup set without losing out-of-scope data.
5. Understand the boundaries between backup encryption, immutability, ransomware defense, and hard deletion.
6. Classify and restrict permissions on snapshots, dumps, logs, manifests, catalogs, and metadata.
7. Manage encryption for full/incremental/differential backups, object versions, and replicas.
8. Design restore workflows verifying permissions, keys, integrity, deletion ledgers, and data minimization.
9. Plan retention, key rotation, key retirement, and conditional crypto-erasure.
10. Build YAML policies, pseudo-workflows, test matrices, scenarios, and deployment checklists.

## 2. What does encryption protect and what does it not?

| Goal | How backup encryption helps | Other measures required |
|---|---|---|
| **Confidentiality at rest** | Limits readability of copies without keys | Key access, identity, isolation, audit |
| **Confidentiality in transit** | Protects data moving over appropriately encrypted channels | TLS/mTLS and endpoint management |
| **Integrity** | AEAD/MAC can detect tampering within authenticated scope | Signed manifests, hashes, independent verification |
| **Availability** | Ciphertext can be stored safely across multiple locations | DR architecture, redundancy, monitoring |
| **Recoverability** | Restorable while keys and full chains remain intact | Proper key escrow, drills, restore procedures |
| **Ransomware resilience** | Adversaries stealing ciphertext alone cannot easily read contents | Immutability, separate privileges, offline/isolated copies |
| **Retention compliance** | Helps protect data while copies must be kept | Expiration, legal hold, and policy review |
| **Data deletion** | May support crypto-erasure in certain designs | Active deletion, restore gates, physical copy lifecycles |
| **Data minimization** | Does not change field counts or subjects in backups | Backup/purpose scoping, classification, and selective backup |
| **Vendor governance** | Limits plaintext access if provider lacks keys | Contracts, regional placement, subprocessors, access policies |

**Encryption does not delete excess data.** A backup holding full customer profiles remains a risky copy with processing limits, even when encrypted with a strong algorithm.

### 2.1. Encryption does not prevent authorized yet out-of-purpose operations

An admin holding decrypt and restore rights can access sensitive data without authorization, segregation of duties, and auditing. Encryption only helps when **keys and decryption actions are controlled independently of object read/write permissions**, commensurate with the threat model.

### 2.2. Encryption does not prevent deletion or tampering by itself

An attacker holding delete permissions for both encrypted backups and keys can destroy recoverability. Tampered ciphertext may fail decryption, yet detecting tampering does not produce a replacement backup. **Encryption + authenticated integrity + immutable/isolated copies + restore testing** address different risks.

## 3. Threat model for encrypted backups

Before selecting technologies, describe the assets and attack paths.

### 3.1. Assets to protect

- Source data contents in backups, including PII, secrets, business records, and logs.
- Backup catalogs, manifests, filenames, object keys, metadata, mapping tables, and versions.
- Data keys, wrapping keys, KMS policies, credentials, recovery shares.
- Backup job definitions, schedules, destination ACLs, and service identities.
- Temporary files, memory buffers, compression archives, chunks/dedup indexes.
- Replica/cross-region copies, offline media, vendor backups.
- Restore scripts, approval records, deletion barriers, and audit events.

### 3.2. Characteristic risks

| Threat | Scenario | Defensive design |
|---|---|---|
| **Backup theft** | Dump file leaked from storage | Encrypt at rest with independent key management |
| **Misconfigured bucket/share** | Public object or forwarded link | Private ACLs, scoped downloads, sharing reviews |
| **Key compromise** | Service identity reads backups and decrypt keys | Least privilege, IAM separation, KMS audit, rotation |
| **Insider misuse** | Admin decrypts backup for unapproved purpose | Approvals, purpose controls, restore isolation, audit |
| **Ransomware** | Deletes/encrypts production and backups | Isolated/immutable/offline copies, admin separation |
| **Data corruption** | Corrupted block/snapshot | Integrity checks, restore drills, redundant copies |
| **Key loss** | Key destroyed before retention expiry | Key lifecycle/escrow and restore tests |
| **Metadata leakage** | Backup filename contains email or secret tenant | Opaque naming, metadata minimization |
| **Cross-tenant restore** | Tenant A snapshot opened in tenant B | Tenant-scoped authorization and restore checks |
| **Old-data resurrection** | Restoring backup from before deletion | Deletion/restriction ledger + restore gate |
| **Unapproved replication** | Copying to unapproved region/vendor | Destination allowlist, classification, and copy registry |
| **Retention drift** | Ciphertext kept indefinitely "because it is encrypted" | Expiry, hold reviews, disposal verification |

### 3.3. Threat modeling questions

1. Can an attacker obtain **ciphertext**, **keys**, or both?
2. Does KMS share the same admin domain as storage?
3. Do backup endpoints/workers hold unneeded production secrets read access?
4. Does the backup format provide **authentication/integrity** or only confidentiality?
5. Can rollback to an older snapshot be detected?
6. Who may restore, in which environment, and for what purpose?
7. Which backups must be preserved for holds/DR and which are due for deletion?
8. If a key or copy is lost, is the valid dataset still restorable?

## 4. Encryption layers across a backup workflow

### 4.1. Encryption at rest at the source

The database may encrypt disks/volumes or tablespaces; this protects **source storage** within the mechanism's scope. However, `pg_dump` or logical exports can emit **plaintext files** even when source disks are encrypted. Never assume source TDE automatically encrypts all export files.

### 4.2. Encryption in transit

Backup jobs sending content over networks require compatible authenticated encrypted connections: TLS, mTLS, or platform-supported secure transport. TLS protects the **channel**; it does not encrypt the copy at rest at the destination.

### 4.3. Backup-side encryption prior to writing

Backups can be encrypted **before transfer** to object storage, reducing the number of trust boundaries exposed to plaintext. Still, the pipeline may hold plaintext in memory/staging, and decrypt/restore jobs require keys.

### 4.4. Provider-managed encryption at rest

Object storage may provide server-side encryption using provider-managed or customer-managed keys depending on configuration. In that setup, the provider/storage service may participate in authorized decryption; evaluate **key ownership, IAM, logs, access paths, and regional coverage**, rather than naively treating "SSE enabled" as zero-knowledge.

### 4.5. Double/envelope encryption

A backup may be both client-side encrypted and stored on an encrypted volume/bucket. Two layers do not double security if **the same identity can read both keys and ciphertext**, or if metadata/chunks outside a layer remain unprotected.

### 4.6. Protection layer matrix

| Layer | Where typically applied | Limitation |
|---|---|---|
| Source disk encryption | Disk/tablespace | Logical exports may be plaintext |
| TLS | Network | Data at rest is unprotected by TLS |
| Client-side backup encryption | Backup producer | Key lifecycle and restore paths must be handled |
| Server-side object encryption | Storage backend | Provider/storage permissions may decrypt |
| Backup archive encryption | Full/incremental archive | Headers/catalogs/filenames may retain metadata |
| Encrypted replicas | Secondary region/provider | Must verify replication uses policy keys |
| Encrypted local restore workspace | DR worker/volume | In-memory decryption and logs still require protection |

## 5. Envelope encryption architecture

**Envelope encryption** typically uses a **data encryption key (DEK)** to encrypt the payload and another key (**key encryption key, KEK**, often backed by KMS/HSM) to wrap the DEK. Key separation allows managing access/rotation across the key hierarchy at appropriate granularity.

~~~mermaid
flowchart TD
  A["Backup plaintext in restricted worker"] --> B["Generate per-backup data key DEK"]
  B --> C["Authenticated encryption<br/>ciphertext + integrity tag"]
  A --> C
  D["KMS / HSM-backed wrapping key KEK"] --> E["Wrap DEK under key policy"]
  B --> E
  C --> F["Encrypted backup object"]
  E --> G["Wrapped DEK metadata"]
  F --> H["Private versioned backup repository"]
  G --> H
  H --> I["Restricted restore worker"]
  I --> J["Authorize + unwrap DEK<br/>through KMS policy"]
  J --> K["Verify integrity + decrypt"]
  K --> L["Isolated restore and deletion gate"]
~~~

### 5.1. Roles of DEK/KEK

- **DEK:** key used for the data copy or backup object per design scope.
- **KEK:** key protecting the DEK, usually tied to a key management service or hardware key protection.
- **Wrapped DEK:** value that can be stored alongside ciphertext when wrapping and IAM are sound.
- **Key ID/version:** metadata identifying which key to use on restore; not the key material itself.
- **Nonce/IV and authentication tag:** parameters managed strictly per algorithm specifications.
- **AAD (Additional Authenticated Data):** can bind context like backup-set ID/tenant/format version if supported by the encryption mode and verified consistently.

### 5.2. Authenticated encryption

Prefer encryption mechanisms providing appropriate integrity authentication—such as **AEAD** (e.g., AES-GCM or ChaCha20-Poly1305 where policy/platform matches). Never use homegrown algorithms or mere encoding/base64. Using AEAD also requires proper nonce management: **reusing a nonce with the same key in modes forbidding it can break security**. Use vetted libraries/vaults/KMS/backup tools; never build IVs from timestamps and assume uniqueness.

### 5.3. How well are headers and manifests protected?

An archive may expose schema versions, tenant IDs, sizes, object names, backup dates, or file listings even when the payload is encrypted. Decide on **metadata minimization**, opaque IDs, manifest protection, and integrity verification. Not all metadata must be encrypted, but it must be **classified and access-restricted**.

### 5.4. Never embed keys inside the backup

Never store raw DEKs, passwords, private keys, or cloud access credentials **readable alongside ciphertext**. "Encrypted backup file with key.txt in the same ZIP" effectively defeats the security objective. Key references and wrapped keys can live in manifests when securely designed, **never plaintext secrets**.

## 6. Key lifecycle: create, use, rotate, revoke, destroy

| Stage | Requirement | Anti-pattern |
|---|---|---|
| **Generate** | Strong random keys from vetted source | Key derived from weak password or predictable value |
| **Activate** | Assign owner, scope, key ID/version | Unclear who manages the key |
| **Use** | Encrypt/decrypt rights per workload/purpose | One admin holds all rights everywhere |
| **Back up/recover keys** | Valid, restricted recovery plan | Sole key copy on a laptop |
| **Rotate** | Rotate/rewrap keys per policy | Disabling old keys while backups still need restore |
| **Restrict** | Disable compromised access, review impact | Leaving decrypt open to unneeded services |
| **Retire** | Stop using for new data encryption | Deleting keys before backup retention expiry |
| **Destroy** | Destroy when eligible, with evidence | Claiming all data deleted while plaintext copies remain |

### 6.1. Key rotation takes multiple forms

- **Rotate KEK:** may rewrap DEKs under a new key version without re-encrypting the entire payload, depending on architecture.
- **Rotate DEK:** requires producing new ciphertext for relevant data or appropriate re-encryption.
- **Rotate credentials:** swapping tokens/roles authorized to call KMS, without necessarily changing the encryption key.
- **Retire old key version:** only when no valid backup still needs that version or migration has completed and been verified.

Never apply a "delete old keys every 30 days" rule if backups must restore multi-month history without a rewrap plan.

### 6.2. KMS/HSM and permissions

KMS manages key usage/rotation; HSMs can protect cryptographic operations per capability. Yet **having an HSM does not guarantee correct IAM**: a service role holding `decrypt` across all keys can still abuse it. Enforce key policies per workload/dataset, approvers, and audits, separating backup producer and restore operator identities.

### 6.3. Encryption context and tenant binding

Where supported, encryption context/AAD can bind backup-set ID, tenant/dataset, and environment to reduce cross-context ciphertext misuse. Avoid passing sensitive values inside context if providers/audits log them in plaintext. Context must match the service's integrity semantics.

### 6.4. Key escrow and recoverability

An intact ciphertext backup without its key **cannot be recovered for its intended purpose**. DR plans must ensure keys/key policies and recovery identities survive KMS/account/region outages, aligned with threat models and legal hold obligations. Never dump plaintext keys into unprotected text files "just to be sure".

## 7. Backup and key permissioning: avoid a single actor holding everything

### 7.1. Roles to separate

| Role | Necessary function | Not granted by default |
|---|---|---|
| **Backup scheduler** | Triggers jobs for approved datasets | Viewing plaintext of all backups |
| **Backup writer** | Writes objects to restricted repo | Deleting all versions or decrypting everything |
| **KMS encrypt role** | Generates/wraps DEKs per policy | Unwrapping all DEKs and granting to others |
| **Backup inventory auditor** | Views appropriate metadata/manifests | Reading decrypted files |
| **Restore approver** | Approves cases and purposes | Accessing plaintext themselves |
| **Restore worker** | Temporarily decrypts exact backup-set | Permanent org-wide decrypt permission |
| **Retention operator** | Manages expiry schedules/holds | Removing retention locks outside workflow |
| **Security auditor** | Views key usage/access evidence | Exporting key material |
| **Incident responder** | Scoped break-glass | Indefinitely bypassing all holds/approvals |

### 7.2. Reading ciphertext differs from decrypting

A service may list or move encrypted objects without decrypt permission. A restore workflow must **verify backup set, tenant, purpose, and destination** before granting decryption, rather than trusting that an actor possesses a ciphertext download URL.

### 7.3. Limiting blast radius

Using one shared key across all tenants' backups makes key compromise or destruction wide-reaching. Keys may be partitioned by backup set, dataset, region, or tenant based on data map, cost, performance, and deletion needs. Still, **one key per tenant alone is insufficient** if records within that tenant carry differing retention/holds. Key granularity must align with **recovery units and deletion units**.

## 8. Classification and minimization for backed-up data

Backups exist to recover needed data per RPO/RTO and business continuity, **not to duplicate everything readable**.

### 8.1. Asset-to-backup matrix

| Asset | Backup need | Data considerations |
|---|---|---|
| Transactional database | State/consistency recovery | PII, payment references, retention |
| Object attachments | Recover documents still in purpose | Evidence docs, images, OCR, old versions |
| Application configs | Configuration recovery | May contain secrets/connection strings |
| Logs/APM | Investigative recovery if policy requires | Raw request/response PII |
| Cache | Often rebuildable, app-dependent | Avoid backing up entire cache unnecessarily |
| Derived search index | Rebuildable from source | Raw snippets, index metadata |
| Analytics tables | Rebuildable or separate purpose | Subject linkability, retention |
| Development/test | Do not back up production by default | Synthetic or controlled subsets |
| Backup catalog/manifest | Needed for restore | Can expose structure/asset names |
| Keys/key policies | Recoverable per DR design | Protected outside the backup repository |

### 8.2. Temporary data should not be duplicated merely because it is easy

Staging files, debug dumps, full request logs, expired export artifacts, or synthetic test data may not need the same backup policy as business records. Choose **backup exclusions** by owner, retention, and rebuildability. Wrong exclusions also cause data loss, so review DR consequences.

### 8.3. Backup retention does not automatically follow source retention

Source data may reach its deletion deadline before a backup snapshot expires. Design **backup retention and restore gates** so deleted data is not re-served; never assume "backups always keep everything 7 years because they are encrypted".

### 8.4. Data lineage for copies

A solid backup manifest should track:

- `source_asset_ref`, tenant/dataset scope.
- Backup set/job/snapshot ID and full/incremental type.
- Appropriate classification for the copy.
- Encryption profile, key refs, algorithm/version without raw keys.
- Destinations, regions, replicas, providers.
- Creation/cutoff time, dependency chain.
- Retention/holds and review owner.
- Restore compatibility, deletion ledger checkpoint.
- Integrity verification references and disposition.

## 9. Full, incremental, differential, and snapshots: what gets encrypted?

### 9.1. Full backup

Backs up required data at a point in time. Encryption protects the full archive yet produces **one large ciphertext** with keys/manifests to manage. Losing one key can render a wide swath of history unrecoverable.

### 9.2. Incremental backup

Stores changes since a baseline/point per product definition. Recovery may require a **continuous chain of full + incrementals**, alongside corresponding keys and metadata. One successful incremental **does not prove the full recovery chain is intact**.

### 9.3. Differential backup

Stores changes relative to a full baseline (per platform definition). Often reduces part counts compared to long incremental chains, yet requires assessing cost/retention/restore. Never assume all products implement identical semantics.

### 9.4. Storage snapshots

Volume/block/object snapshots may be encrypted by the storage service, yet verify **snapshot encryption inheritance, replica keys, copy operations, and sharing policies** on the real platform. Never assume "source volume encrypted means all snapshots/cross-account copies follow key policy".

### 9.5. Deduplication/compression

- Compressing before encryption is usually more effective than compressing ciphertext, yet execution must prevent uncontrolled plaintext artifacts.
- Cross-tenant deduplication can reveal existence or create metadata/timing leakage depending on design.
- Global chunks and shared keys complicate per-tenant selective deletion/crypto-erasure.
- Encrypted manifests/chunk indexes require integrity and access protection.
- Never roll deterministic encryption for cross-tenant dedup without security review.

### 9.6. The recovery chain is the unit to test

A chain is recoverable only when **full/incremental/snapshot components, catalog, wrapped keys, KMS access, integrity, and restore procedure** are verified against a target. Decrypting a single small test file does not prove full application recovery works.

## 10. Backup storage: isolation, versioning, and immutability

An encrypted backup still needs **survivability protection**.

~~~mermaid
flowchart TD
  A["Production workload"] --> B["Scoped backup producer"]
  B --> C["Encrypt + authenticate<br/>and create manifest"]
  C --> D["Primary backup repository<br/>private and versioned"]
  D --> E["Isolated copy / secondary account"]
  E --> F["Separate protection domain<br/>immutable or offline as justified"]
  K["KMS key lifecycle and policies"] --> C
  K --> G["Controlled restore service"]
  D --> G
  E --> G
  F --> G
  G --> H["Restricted recovery zone"]
  H --> I["Integrity, data quality,<br/>deletion/ACL restore gate"]
~~~

### 10.1. Versioning is not immutability

Versioning retains object versions, yet an actor with version-delete rights can destroy multiple versions. Immutability/WORM or proper retention locks protect against deletion/modification for a defined period; permissioning, lifecycles, and auditability remain necessary.

### 10.2. Encryption does not stop ransomware from destroying backups

An attacker with storage rights can delete ciphertext, making data unrecoverable even if keys remain safe. An attacker with KMS rights can disable/destroy keys or alter policies to cause disruption. Require **separate security domains, least privilege, isolated/offline copies, immutability, and tested recovery sets**.

### 10.3. Multiple-copy rules are principles, not one default setting

Spreading copies across distinct failure domains improves resilience, yet each copy adds obligations for **classification, encryption keys, region, retention, recipients, deletion, and cost**. Never replicate backups to a personal cloud or unapproved vendor just to "have an extra copy".

### 10.4. Backup copies require dedicated records

~~~text
backup_copy_registry:
  backup_set -> source assets / sensitivity / owners
  copy A -> primary encrypted repository
  copy B -> secondary protected region/account
  copy C -> offline or immutable tier (when justified)
  for each copy -> key policy, retention, hold, restore status
~~~

## 11. Retention, deletion, and legal hold for encrypted backups

Backups can hold data after source records are hard-deleted. This is a **temporal tension to manage**, not an excuse to block source deletion.

### 11.1. Distinct retention layers

- **Source retention:** business data still permitted/retained under valid basis.
- **Backup retention:** snapshots kept for DR over an approved window.
- **Key retention:** key versions kept to decrypt valid backups.
- **Catalog/manifest retention:** metadata needed to locate/verify/restore.
- **Legal hold:** scoped exception with authority and release review.
- **Deletion ledger retention:** long enough to block replay/restore of deleted data.
- **Audit retention:** evidence of jobs/restores/key usage under its own purpose.

A key must persist for valid backups without being kept needlessly long. Destroying a key too early **breaks recoverability**; keeping keys indefinitely enlarges blast radius.

### 11.2. Legal hold does not mean keeping all backups forever

Records/evidence under a hold must be handled within scope. If a snapshot mixes held and non-held data, evaluate separating/preserving minimal evidence or governing retention policies rather than turning one small exception into indefinite retention of all production snapshots.

### 11.3. Object versions and snapshot expiration

Deleting the current backup object may leave noncurrent versions, replicas, or immutable copies intact. Maintain inventories and lifecycles per version, object lock, storage region, and policy expiry. Never declare disposed while copies still require handling.

### 11.4. Crypto-erasure: requires domain-specific validation

Deleting or disabling keys may render ciphertext undecryptable within design scope, yet:

- Plaintext may remain in staging, logs, restore workspaces, or recipients.
- DEK/KEK copies, caches, backups, or escrow may persist.
- Keys may be shared with other backups still under obligation.
- Ciphertext and metadata may still exist.
- Legal/retention assessments may require different handling.

Never treat crypto-erasure as an "erase all data button" without proper **key-to-data lineage** and evidence.

## 12. Restore gate: recovering data without resurrecting deleted information

A backup taken at 01:00 may hold a record legitimately deleted at 10:00. If DR restores that snapshot and opens the API at 11:00, the record reappears. **Encrypted backups protect copies at rest; they do not automatically apply deletion decisions newer than the snapshot.**

### 12.1. Controlled restore workflow

~~~mermaid
flowchart TD
  A["Restore request<br/>actor + purpose + incident"] --> B["Authorize exact backup set<br/>target environment and recipients"]
  B --> C["Identify backup chain, manifest<br/>key versions and classifications"]
  C --> D["KMS grant for scoped decrypt"]
  D --> E["Verify authenticity/integrity<br/>and recovery chain"]
  E --> F["Restore into restricted environment<br/>no direct user serving"]
  F --> G["Load current deletion and<br/>restriction ledger"]
  G --> H["Reapply eligible deletes,<br/>labels, masking and ACLs"]
  H --> I["Rebuild/validate indexes and<br/>derived caches"]
  I --> J{"Data and policy checks pass?"}
  J -->|"No"| K["Quarantine / review / rollback"]
  J -->|"Yes"| L["Approve controlled cutover"]
  L --> M["Revoke temporary restore grants<br/>and clean staging"]
~~~

### 12.2. Boundaries to verify

- Do backup source, tenant/asset, region, and timestamp match the case?
- Do key ID/version match the wrapped DEK and manifest?
- Are incremental/differential parts complete and ordered?
- Have integrity and format been verified prior to serving?
- Does the restore environment restrict networking, permissions, and logging?
- Is the post-snapshot deletion ledger/restriction list available?
- Have current authorization and classification been reapplied?
- Is raw data leaking into debug logs, analytics, or new indexes?
- Post-cutover, were temporary access revoked and staging cleaned up?

### 12.3. Backups are not a backdoor for querying old records

An admin with DR rights must not use snapshots as a "shortcut" to read deleted/restricted user data. Evidence retrieval requests require justified evidence/retention processes and separate permissions. Recovery zones require **purpose-limited access**, not becoming a new data lake.

### 12.4. Restore tests vs. production restores

A restore drill may use synthetic fixtures or authorized test data. Emergency production restores carry higher stakes: key access, external connectivity, caches, CDC replay, other backups, and customer state may have shifted. Require clear playbooks with no-go gates before enabling traffic.

## 13. KMS availability and key-loss scenarios

Sound encrypted backups account for **storage surviving while the KMS/account/region fails**.

### 13.1. Key loss is not a "minor" failure

An encrypted archive may be intact yet unrecoverable if its key version is destroyed, KMS is unavailable, or IAM/credentials are lost. **Encrypted-backup success** must therefore be evaluated alongside **key-recoverability**, not merely "ciphertext upload succeeded".

### 13.2. Recovery dependencies

| Dependency | If broken | Control |
|---|---|---|
| KMS service | Cannot unwrap data keys | DR design for key service and tested recovery |
| KMS key policy | Restore role cannot decrypt | Scoped emergency access with approval/audit |
| Key version | Old backups fail decryption | Timely retirement, dependency inventory |
| Provider account | Locked or compromised | Isolated account/copies and proper DR rights |
| Network/IAM | Workers cannot reach KMS/storage | Offline/runbooks and pre-authorized recovery |
| Backup catalog | Cannot locate chains/key refs | Protect and back up catalog |
| Escrow material | Exposed or lost | Restricted permissions, SoD, testing |
| Recovery secrets | Lost alongside production secrets | Back up key/secret recovery in proper trust domain |

### 13.3. Do not solve this by "pasting raw keys into a wiki"

When a regional outage recovery plan is needed, use governed, tested key backup/escrow/hierarchy mechanisms. Never put raw KEKs, DEKs, recovery shares, or passwords in READMEs, spreadsheets, emails, or publicly readable backup manifests.

### 13.4. Key policy changes also require change control

Disabling a key, revoking decrypt grants, or editing IAM can break restores even though ciphertext is unchanged. Key policy changes should assess impact on **backups still within retention**, run staged recovery tests, and keep approved rollback/contingency plans.

### 13.5. Distinguish disable, schedule deletion, and destroy

- Disabling a key temporarily blocks decryption, without proving key destruction.
- Scheduling key deletion sets a pending request/window, not actual destruction.
- Destroying a key, per service semantics, must be reconciled against versions/copies and recoverability.
- A key alias pointing to a new version does not mean old backups auto-re-encrypted.

All evidence must reflect actual provider/KMS state and backup dependencies.

## 14. Integrity, authenticity, and rollback protection

Encryption alone may not detect all intentional tampering, depending on mode. A backup requires **confidentiality, integrity authentication, and chain trustworthiness**.

### 14.1. Verification layers

| Layer | Role | Considerations |
|---|---|---|
| AEAD tag/MAC | Detects payload alteration within auth scope | Must verify before using plaintext |
| Cryptographic digest | Checks bytes match manifest | Hash does not authenticate origin if manifest is modified too |
| Signed/authenticated manifest | Binds parts list, versions, scope | Signing key governance and anti-rollback |
| Source/database checks | Validates data consistency | Cannot rely solely on archive checksums |
| Backup chain validation | Ensures full + incrementals align | Prevents missing segments or wrong ordering |
| Restore application test | Validates usability and business integrity | Avoids restore tests that just "unzip succeeded" |
| Independent catalog/audit | Detects tampering/deletion or rollback | Access logs and integrity protected from the same actor |

### 14.2. Digests do not replace authentication

~~~text
archive.bin       -> SHA-256 digest
manifest.json     -> expected digest
~~~

If an attacker modifies **both the archive and the manifest**, the hash still matches. Protect manifests via permissions, signatures/MACs, or an independent trusted source commensurate with the threat model. SHA-256 here is an illustrative cryptographic checksum; authentication and dedicated signing keys must be managed where needed.

### 14.3. Replay/rollback to old backups

An older backup may be cryptographically authentic yet lack approved current state: missing deletions, security patches, policy labels, or revocations. Thus **authenticated archive ≠ authorized current restore**. Restore gates must reconcile policies/state newer than the snapshot.

### 14.4. Never serve partial output from failed decryption

If an authentication tag or manifest mismatches, do not try parsing partial output and releasing it; quarantine, record status, and recover from another copy per procedure. Decryption failure does not prove tampering—it could be a wrong key/nonce/format—but usage must **halt** until verified.

## 15. Backup job automation: avoiding raw temporary copies

Encrypting at the final step still leaves exposure if the pipeline creates plaintext files in unprotected staging.

### 15.1. Anti-pattern

~~~text
database -> /tmp/prod-customers.sql (plaintext)
         -> compress plaintext to /tmp/prod-customers.zip
         -> encrypt zip -> upload
         -> leave plaintext sql/zip in temp for 30 days
~~~

Weakness: raw dumps, compressed plaintext, diagnostic logs, and error artifacts become new PII/secret stores.

### 15.2. Better architecture pattern

~~~text
trusted database snapshot/stream
  -> scoped backup worker in restricted environment
  -> format-aware consistent capture
  -> authenticated encryption with managed data keys
  -> private encrypted repository
  -> commit protected manifest/catalog
  -> verify usable backup and lifecycle
  -> cleanup transient material/permissions
~~~

Streaming encryption reduces on-disk plaintext, yet **does not eliminate in-memory plaintext** or scratch files created by DB/backup tools. Know every component and verify empirically.

### 15.3. Orchestrator pseudocode

~~~text
function runEncryptedBackup(jobSpec, workloadIdentity):
    authenticateWorkload(workloadIdentity)
    assertAuthorizedBackupAssetAndDestination(jobSpec)

    policy = loadApprovedBackupPolicy(
        jobSpec.assetRef,
        jobSpec.classification,
        jobSpec.purpose
    )

    assertBackupTypeAndRetentionAllowed(jobSpec, policy)
    assertDestinationAndRegionApproved(jobSpec, policy)
    assertKeyPolicyAvailableForBackupAndRestore(policy)

    capture = openConsistentScopedBackupStream(
        source=jobSpec.assetRef,
        sourceSnapshot=resolveAuthorizedSnapshotPoint()
    )

    encryptionContext = createApprovedContext(
        backupSetRef=jobSpec.backupSetRef,
        tenantOrDatasetRef=jobSpec.scopeRef,
        policyVersion=policy.version
    )

    encryptedStream = encryptWithAuthenticatedBackupFormat(
        plaintextStream=capture,
        keyService=policy.kmsKeyRef,
        encryptionContext=encryptionContext,
        noRawPayloadLogging=true
    )

    object = writePrivateBackupObject(
        destination=policy.repository,
        content=encryptedStream,
        stableOperationId=jobSpec.operationId
    )

    manifest = buildMinimalAuthenticatedManifest(
        sourceSnapshotRef=capture.snapshotRef,
        encryptedObjectRef=object.ref,
        keyVersionRef=encryptionContext.keyVersion,
        backupChainRef=jobSpec.chainRef,
        retentionPolicyRef=policy.retentionRef
    )

    verifyBackupIntegrityAndChain(object, manifest)
    registerCopyLineageAndExpiry(object, manifest, policy)
    scheduleRestrictedRestoreVerification(jobSpec.backupSetRef)
    cleanTemporaryBuffersAndRevokeTransientGrants()
    return "BACKUP_RECORDED_PENDING_RESTORE_TEST"
~~~

This is **pseudocode**, not a runnable backup SDK. Beyond checking the backup artifact, restore tests or policy-defined verifications are required before transitioning to "recoverability verified".

### 15.4. Crash recovery and idempotency

Workers can crash after uploading ciphertext yet before committing to the catalog. Use operation IDs, object manifests, retry/reconciliation, and orphan cleanup without creating excess raw buffers or unretained copies. On retries, **never reuse a nonce with the same key in violation of encryption mode requirements**; rely on vetted libraries/formats.

### 15.5. Do not over-privilege backup jobs

A backup service needs broad source read access for its scope, yet does not need rights to alter retention locks or delete all versions. It can encrypt without permission to decrypt stored backups; a separate restore service gets case-scoped decryption.

## 16. Multi-tenant encrypted backups and selective recovery

### 16.1. Three common backup models

| Model | Advantage | Limitation |
|---|---|---|
| Shared full-database backup | Simple/efficient for full DR | Hard to selectively restore/delete per tenant |
| Per-tenant backup | Better isolation and selective recovery | More jobs/keys, higher cost and consistency complexity |
| Backup by data domain/cohort | Balances purpose and operations | Needs clear lineage, mapping, and permissions |

No single model fits every application. Tenant count, multi-tenant schema, foreign keys, cost, RPO/RTO, deletion obligations, and legal holds drive selection.

### 16.2. Cross-tenant confidentiality

If a shared snapshot contains tenants A/B, granting full-snapshot decrypt to tenant A's operator can expose tenant B's data. Never equate **encrypting an entire snapshot under one key** with tenant isolation. Solutions may require isolated restore zones, post-restore row-level export gates, tenant-specific backup sets, or distinct ciphertext/key separation.

### 16.3. Key-per-tenant and data-loss risks

Key-per-tenant shrinks blast radius, yet destroying tenant A's key can wipe invoices/records still under obligation. Map **keys → objects → retention units → backup chains** before crypto-erasure or key retirement.

### 16.4. Per-tenant recovery

Recovering a single tenant from a shared snapshot may require selective extraction inside an enclave with authorization, deletion ledgers, conflict resolution, and field minimization. Never dump full cross-tenant data onto an admin device "to filter later".

## 17. RPO, RTO, and real recoverability

- **RPO (Recovery Point Objective):** acceptable maximum data-loss window upon recovery.
- **RTO (Recovery Time Objective):** target duration to restore service.
- **Backup completion:** files created/stored.
- **Integrity verified:** backup parts/chains technically checked.
- **Restore validated:** recovery/data/workflows actually tested.
- **Business readiness:** application runs properly with ACLs/deletion restrictions and dependencies.

### 17.1. Encryption affects RTO

KMS latency, decryption, cross-region transfer, locating key versions, integrity scans, and applying deletion ledgers all lengthen recovery time. Never "optimize RTO" by disabling access/restriction controls prior to production cutover.

### 17.2. Measure recoverability, not just % of successful backup jobs

| Metric | What to measure | Warning |
|---|---|---|
| Backup job completion | Jobs creating artifacts per policy | Upload success ≠ usable backup |
| Chain integrity | Full/incremental parts complete | Missing deltas break restore |
| Key availability | Right key versions usable under DR rights | Never verify via plaintext key export |
| Restore success | Decrypted/restored into restricted zone | Test post-restore data/ACLs |
| Restore freshness | Snapshots meet RPO | Old backups may still pass crypto checks |
| Restore duration | Close to target RTO | Factor in policy/deletion gate duration |
| Unauthorized decrypt attempts | Key access outside cases | Triage without logging raw keys |
| Retention compliance | Backups/copies expire per policy | Account for legal hold exceptions |
| Copy inventory coverage | Registered copies/regions/providers | Unknown shadow copies |
| Deletion barrier success | Restore does not re-serve deleted records | Test with pre-deletion snapshots |

### 17.3. Designing evidence-backed drills

A good drill does more than decrypt one file. It restores the backup chain, validates application data, roles/ACLs, key access, recovery duration, and replays deletion/restriction decisions newer than the snapshot. For production-adjacent drills, use approved workflows and synthetic/bounded data whenever possible.

## 18. Metadata, audit, logging, and secrets in backups

### 18.1. Items easily leaked even when payload is encrypted

- Filenames like `customer_email@company.backup`.
- Object keys containing user IDs/secret tenants or confidential projects.
- Backup manifests listing full directories or subject names.
- DB schema names, row counts, classifications, and timestamps.
- KMS encryption contexts containing emails or account names.
- Job error dumps logging raw SQL parameters.
- HTTP headers/presigned URLs or cloud access tokens in logs.
- Restore consoles/screenshots showing user records.
- Overly broadly shared catalogs and snapshot labels.

**Encrypted data does not automatically make metadata safe.** Metadata needs its own classification and least privilege.

### 18.2. Sample audit event

~~~yaml
encrypted_backup_event:
  event_ref: BKP-EVT-2026-0042
  occurred_at: 2026-11-30T08:15:00Z
  operation_ref: backup-job-opaque-42
  actor_ref: scoped-backup-service
  source_asset_ref: commerce.orders
  data_scope_ref: tenant-scope-opaque-7
  classification: restricted
  backup:
    backup_set_ref: set-opaque-42
    type: incremental
    source_snapshot_ref: snapshot-opaque-41
    chain_manifest_ref: manifest-opaque-42
    repository_ref: encrypted-dr-repository
    copy_refs: [encrypted-copy-a, encrypted-copy-b]
  encryption:
    profile_ref: authenticated-encryption-v2
    key_ref: kms-key-alias-scoped
    key_version_ref: version-opaque-9
    plaintext_key_in_logs: false
  validation:
    artifact_integrity: passed
    backup_chain: passed
    restore_test: scheduled_not_yet_verified
  lifecycle:
    retention_ref: policies/backup-dr
    hold_status: none_known_at_capture
    deletion_barrier_ref: deletion-ledger-current
  status: encrypted_artifact_recorded
~~~

This is illustrative. `none_known_at_capture` does not guarantee no hold arises later; `scheduled_not_yet_verified` is not a passing restore. Audits must reflect **real events, test scope, and incomplete steps**.

### 18.3. Key usage telemetry

Track `Encrypt/Decrypt/GenerateDataKey` calls by identity, key version, scope, and purpose, without logging raw keys, DEKs, secret payloads, or decrypted customer records. KMS audits also carry dedicated retention and permissions, especially when encryption context contains linkable metadata.

### 18.4. Incident evidence

When suspecting backup/key exposure, store minimal evidence in a restricted vault; never copy full plaintext backups into tickets/chats for investigation. Distinguish **ciphertext-only exposure**, **key exposure**, **restore credential exposure**, and **confirmed plaintext disclosure** based on evidence.

## 19. Policy YAML for encrypted backups

The example below is an **illustrative policy-as-code contract**, not direct configuration for a cloud service. Policy refs, algorithms, retention windows, regions, and target services must be selected, tested, and approved in real deployments.

~~~yaml
encrypted_backup_policy:
  id: commerce-backup-confidentiality
  version: 2026-11-30-v1
  owner: platform-security-and-data-governance
  purpose: disaster_recovery
  source_assets:
    - commerce.orders
    - commerce.customer_profiles
    - commerce.object_attachments

  eligibility:
    data_inventory_required: true
    classification_propagation: required
    source_retention_review: required
    include_temporary_exports: false
    unknown_asset_behavior: review_before_backup
    subject_scope_and_tenant_isolation: required

  capture:
    consistency_profile_ref: policies/application-consistent-snapshot
    backup_types: [full, incremental]
    backup_chain_manifest: required
    avoid_unencrypted_temp_files: true
    approved_source_worker_required: true

  encryption:
    payload_format: authenticated_encryption
    algorithm_profile_ref: profiles/reviewed-aead-backup
    data_key_granularity: backup_set_or_smaller_when_justified
    key_management_service_ref: kms/approved-recovery-domain
    raw_key_material_in_repository: prohibited
    key_escrow_or_recovery_ref: policies/key-recovery
    verified_nonce_and_format_handling: required
    protect_catalog_and_metadata: required
    audit_key_use_without_secret_values: true

  transport:
    authenticated_encrypted_channel: required
    destination_verification: required
    no_unapproved_external_replication: true

  storage:
    approved_repositories:
      - encrypted-primary-dr
      - encrypted-isolated-secondary
    private_access: true
    public_links: prohibited
    replication_regions_ref: policies/approved-dr-regions
    backup_immutability_ref: policies/ransomware-resilience
    version_inventory: required
    all_copy_destinations_registered: true
    encryption_per_copy_verified: true

  access:
    scoped_backup_writer_identity: required
    restore_approval: required
    decrypt_grant_duration_ref: policies/restore-key-grants
    separate_restore_and_storage_admin_roles: required
    cross_tenant_restore: disallowed_without_separate_review
    break_glass_requires_case_and_audit: true

  retention:
    backup_retention_ref: policies/commerce-dr-retention
    source_deletion_policy_ref: policies/data-deletion
    legal_hold_registry_ref: records/approved-holds
    key_retirement_after_last_required_backup: true
    object_version_expiration: required
    orphan_staging_cleanup: required
    expired_copy_disposition_evidence: required

  restore:
    restricted_recovery_environment: required
    verify_backup_chain_and_integrity: required
    verify_key_version_and_scope: required
    apply_current_deletion_barriers: required
    apply_current_access_and_classification: required
    no_serving_before_restore_gate_passes: true
    test_with_synthetic_deletion_fixtures: true
    revoke_temporary_decrypt_access_after_use: true

  observability:
    raw_backup_payload_in_logs: prohibited
    raw_dek_or_kek_in_logs: prohibited
    register_manifests_and_copy_lineage: required
    key_usage_alerting: required
    verification_state_is_explicit: true
    alerts_have_owner_and_resolution_ref: required

  review_on:
    - encryption_profile_change
    - kms_key_policy_or_version_change
    - new_backup_destination_or_region
    - source_schema_or_classification_change
    - new_tenant_or_recovery_requirement
    - retention_or_hold_policy_change
    - restore_runbook_change
    - suspected_key_or_backup_compromise
~~~

### 19.1. Policy refs do not enforce themselves

YAML only states intent. Runtime must actually enforce: blocking backups to off-allowlist buckets; checking key policies; failing closed or routing to review when KMS is missing; verifying private ACLs; blocking restores before the deletion gate; and cleaning up temporary objects.

### 19.2. Do not hardcode one rigid algorithm/config for all systems

Libraries and platforms manage nonces, chunking, and key wrapping differently. Use security-reviewed profiles with explicit format/versioning, verify long-term restorability, and never roll custom encryption schemes or hardcode keys in scripts.

### 19.3. Encryption profiles require versioning

When migrating from profile A to B, older backups still need compatible readers/formats and key versions until retention expires or verified migration/re-encryption completes. Never drop old algorithms/keys merely because production now writes new backups under profile B.

## 20. Illustrative runbook for controlled restore

A recovery playbook cannot simply say "decrypt file and import database". It must verify identity, purpose, copies, keys, and current policies.

~~~text
function requestRestore(restoreRequest, actor):
    authenticate(actor)
    authorization = authorizeRestore(
        actor=actor,
        caseRef=restoreRequest.caseRef,
        backupSetRef=restoreRequest.backupSetRef,
        targetEnvironment=restoreRequest.environment,
        purpose=restoreRequest.purpose
    )

    if authorization.denied:
        return safeDeniedReceipt()

    chain = resolveBackupChainAndManifest(restoreRequest.backupSetRef)
    ensureChainAndCopiesWithinApprovedScope(chain)
    assertKeyVersionsAreAvailableUnderApprovedKmsPolicy(chain)

    case = createRestoreCase(
        requesterRef=actor.opaqueRef,
        backupSetRef=chain.ref,
        targetRef=authorization.approvedTarget,
        policyVersion=authorization.policyVersion
    )

    return enqueueRestrictedRestore(case.id)


function executeRestrictedRestore(caseId):
    case = loadAuthorizedRestoreCase(caseId)
    revalidateCaseAndKmsGrant(case)

    chain = loadProtectedBackupManifest(case.backupSetRef)
    verifyBackupChainAndCryptographicIntegrity(chain)

    workspace = createIsolatedEncryptedRecoveryWorkspace(
        source=chain,
        destination=case.approvedEnvironment
    )

    decryptUsingScopedKmsAccess(
        chain=chain,
        workspace=workspace,
        requireAuthenticatedDecrypt=true
    )

    verifyRecoveredApplicationData(workspace)
    currentDecisions = loadCurrentDeletionAndRestrictionLedger()
    reapplyAuthorizedDeletionAndRestrictions(workspace, currentDecisions)
    rebuildAndVerifyDerivedIndexesWithCurrentPolicy(workspace)

    if not verifiedForControlledServing(workspace, case):
        quarantineRestoreAndRecordReason(case, workspace)
        return "RESTORED_BUT_NOT_APPROVED_FOR_SERVING"

    recordApprovedCutover(case, workspace)
    revokeTemporaryDecryptPermissions(case)
    cleanRestrictedTemporaryFilesAndAuditMetadata(case)

    return "RESTORE_GATE_VERIFIED"
~~~

**This is pseudocode**, not a concrete SDK. Real systems must handle worker crashes, retries, cross-service consistency, KMS outages, rollbacks, and snapshot/versioning. "Backup decrypted successfully" does not yet equal "authorized for production serving".

### 20.1. Pre-decryption checklist

- Case/actor/approval remain valid.
- Backup set and source tenant verified.
- Chain complete, integrity valid.
- Destination is an approved isolated recovery environment.
- Key version, KMS access, and region verified.
- Latest deletion/restriction ledger present and restore gate initialized.
- No plaintext stored in logs or public folders.
- Plan exists for revoking grants/cleanup post-restore.

### 20.2. States to distinguish

~~~text
BACKUP_REQUESTED
BACKUP_ENCRYPTED_UPLOADED
BACKUP_CHAIN_INTEGRITY_VERIFIED
BACKUP_RESTORE_TEST_PENDING
BACKUP_RESTORE_TEST_PASSED
BACKUP_RESTORE_TEST_FAILED
RESTORE_APPROVAL_PENDING
RESTORE_DECRYPTION_AUTHORIZED
RESTORED_TO_RESTRICTED_ENV
RESTORE_DELETION_GATE_PENDING
RESTORE_GATE_VERIFIED
BACKUP_RETENTION_DUE
BACKUP_COPIES_DISPOSITION_PENDING
BACKUP_DISPOSITION_VERIFIED
~~~

Never collapse `BACKUP_ENCRYPTED_UPLOADED` into "DR ready" before verifying restore chains, key access, and data state.

## 21. Testing encrypted backups: from encryption to safe recovery

A solid test suite verifies confidentiality, integrity, recoverability, policy, retention, and failure behavior.

### 21.1. Test matrix

| Test | Scenario | Expected |
|---|---|---|
| Source TDE only | Create logical dump from encrypted source | Do not treat dump as automatically encrypted |
| TLS only | Transfer file over TLS to unencrypted storage | Policy requiring at-rest encryption blocks |
| Client-side encryption | Backup producer encrypts before upload | Storage never receives plaintext artifact |
| SSE configuration | Bucket has server-side encryption | Verify actual key mode/policy and scope |
| Wrong key | Restore lacks matching key version | Fails clearly, no plaintext fallback |
| KMS unavailable | Backup/restore cannot reach KMS | Fail/retry/review, never publish raw |
| KEK rotated | Old backup keeps wrapped DEK | Restorable or migrated per policy |
| DEK rotation | Re-encrypt output with new data key | Verify integrity and compatibility |
| Old key destroyed early | Backup still in retention loses decrypt | Tests/approvals prevent premature destruction |
| Key alias changed | Alias points to new version | Do not assume old backups auto-re-encrypted |
| Wrong encryption context | Tenant/key context mismatch | Decrypt blocked where mechanism supports |
| Missing nonce/tag | Artifact has damaged crypto metadata | Authenticated decryption fails |
| Altered ciphertext | Bit flipped inside backup | Integrity/authentication fails |
| Manifest tampered | Digests/parts modified | Authenticated manifest check fails |
| Missing incremental | Chain lacks a part | Restore not marked pass |
| Wrong incremental ordering | Inconsistent chain | Chain verification fails |
| Metadata leak | Object name contains email | Metadata rejected/sanitized |
| Access without decrypt | Storage admin holds ciphertext | Does not gain plaintext access |
| Unauthorized restore | User lacks case/permission | Restore denied |
| Temporary KMS grant | Restore case completes | Grant revoked/expired |
| Cross-tenant restore | Operator of tenant A tries restoring B | Denied or separate approval workflow |
| Backup source scope drift | Job pulls new Restricted table | Classification/owner review triggered |
| Excluded ephemeral data | Temp/debug dump unneeded for DR | Excluded from backup set |
| Object copied to new region | Unapproved replica | Blocked or flagged for review |
| Object versions | Noncurrent copy remains | Copy register/version lifecycle updated |
| Public repository ACL | Bucket/link public outside policy | Private enforced, alerted |
| Backup overwrite/delete | Ransomware has storage write access | Immutability/separate copy holds per threat model |
| Backup key disabled | KMS key disabled | Alarm and DR recovery plan |
| KMS region outage | Recovery in another region | Approved alternate recovery path tested |
| Encrypted catalog | Restore needs catalog/key refs | Catalog available/protected/accessible properly |
| Restore isolated | Snapshot cannot immediately serve publicly | Restricted environment enforced |
| Deletion after snapshot | Synthetic subject deleted post-backup | Ledger reapplied before serving |
| ACL changed after snapshot | Tenant/user rights revoked | Current ACL enforced |
| Legal hold | Snapshot holds preserved evidence | Not destroyed in violation of hold |
| Retention expiry | Backup due and no hold | Eligible copies disposed with evidence |
| Crypto-erasure shared key | Key shared across datasets | Key not destroyed if breaking other data |
| Crypto-erasure key copies | Escrow/backup key remains | Do not report keys destroyed everywhere |
| Backup catalog rollback | Old manifest valid cryptographically yet stale policy | Restore gate reviews current state |
| Streaming encryption worker crash | Job halts mid-stream | Partial artifact not marked valid backup |
| Retry/idempotency | Worker retries | No duplicate orphan/plaintext copies created |
| Restore data correctness | App runs yet record count wrong | Restore test fails business checks |
| RPO | Snapshot older than allowed threshold | Alert/review, do not report RPO met |
| RTO | KMS unwrap delays restore | Measure full end-to-end workflow duration |
| Secrets in job logs | Error prints raw key/token | Absent from audits/SIEM |
| Backup in QA | Prod restored to unapproved test env | Denied; use synthetic or restricted case |
| Downstream recipient | Vendor still holds another copy | Status pending, do not assume deleted |
| Restore cleanup | Decrypted staging remains post-test | Cleaned up and verified |
| Immutable retention | Actor tries shortening retention unauthorized | Denied + audited |
| Break-glass access | Emergency decrypt workflow | Scoped approval, expiry, audit |

### 21.2. Synthetic fixtures

~~~yaml
test_backup_fixture:
  source:
    asset_ref: synthetic-commerce-orders
    tenant_ref: TENANT-TEST-A
    sensitivity: restricted
    records:
      - ref: SYNTHETIC-ORDER-1
        customer_ref: SYNTHETIC-CUSTOMER-1
        email: demo@example.invalid
  backup:
    type: full_plus_incremental
    encryption_profile_ref: reviewed-aead-test
    key_ref: isolated-test-key
    repository_ref: restricted-test-backups
  lifecycle:
    baseline_snapshot_time: 2026-11-29T00:00:00Z
    deletion_event_after_snapshot: SYNTHETIC-CUSTOMER-1
    test_restore_target: isolated-dr-test
  expected:
    encrypted_at_rest: true
    archive_integrity_passes: true
    restore_requires_authorized_key_access: true
    deletion_event_applied_before_serving: true
    customer_deleted_after_snapshot_not_exposed: true
    no_plaintext_in_logs_or_public_staging: true
~~~

Never use real private keys or real production PII in fixtures. If a test requires real data, enforce purpose, approval, restricted access, and dedicated cleanup.

### 21.3. Key invariants

~~~text
for each backup_artifact:
    assert approved_source_and_destination()
    assert classification_and_copy_register_exist()
    assert encrypted_under_approved_profile()
    assert protected_manifest_and_integrity_verified()
    assert required_key_versions_have_recovery_plan()
    assert retention_and_disposition_policy_present()

for each restore_operation:
    assert actor_purpose_target_authorized()
    assert decryption_is_scoped_and_audited()
    assert isolated_target_used_before_cutover()
    assert current_deletion_barriers_applied()
    assert current_access_and_labels_enforced()
    assert temporary_plaintext_and_grants_cleaned()

for each deletion_or_key_retirement:
    assert legal_hold_and_key_to_backup_dependencies_checked()
    assert no_required_backup_became_unrecoverable_unintentionally()
    assert only_verified_targets_claim_disposed()
~~~

These are logical test requirements, not executable code. Never inspect `"encrypted=true"` in metadata alone to declare data confidential, resilient, and recoverable.

### 21.4. Controlled testing of KMS failures

Simulate key policy denials, KMS outages, or key alias drift using sandbox or test keys; never destroy production keys just to test backup behavior. Verify that failure fallbacks **never write plaintext backups** when KMS fails to return a key.

## 22. Practical scenario: encrypted backups for a multi-tenant commerce platform

A commerce platform runs:

~~~text
Orders DB, Customers DB, Support attachments
  -> production backup jobs
  -> encrypted object storage primary
  -> secondary region / isolated account
  -> KMS and backup catalog
  -> DR restore into isolated workspace
  -> search/warehouse and vendor integrations
~~~

Sources include:

~~~text
customers(
  customer_id, tenant_id, name, email,
  phone, shipping_address, classification
)

orders(
  order_id, tenant_id, customer_id,
  status, amount, completed_at
)

support_attachments(
  attachment_id, tenant_id, customer_id,
  object_ref, content_classification
)

backup_catalog(
  backup_set_ref, source_snapshot_ref,
  copy_ref, wrapped_dek_ref, key_version_ref,
  retention_ref, verification_status
)
~~~

### 22.1. Eight scenarios

**A — Plaintext logical dump:** Source database enables disk encryption, yet the `pg_dump` job writes a plaintext file to a temp folder and encrypts only on upload; the temp file persists post-job.

**B — Keys and ciphertext share permissions:** Backup bucket is private, yet the same IAM role can read objects, unwrap all backup keys, and disable storage retention.

**C — Uninventoried rotation:** Platform team switches the key alias and plans to destroy the old key version even though full+incremental chains still need it for restore.

**D — Multi-tenant snapshot:** Tenant A requests restoring a subset of data, yet the backup contains both tenants A/B under a single key.

**E — Backup unprotected against ransomware deletion:** Storage enables versioning, yet a compromised role holds permission to delete noncurrent versions and disable the backup key.

**F — Deletion resurrection:** Snapshot taken on day 1, subject deleted on day 2; DR restores day-1 snapshot and opens the API immediately without applying the deletion ledger.

**G — Ciphertext across regions:** Secondary copy created in a new region/provider; lacks key/copy registry or retention/recipient review.

**H — Valid backup but broken restore:** Artifact uploaded and checksum matches, yet the chain is missing an incremental segment; dashboard still shows "DR verified".

### 22.2. Learner tasks

1. Distinguish confidentiality, integrity, availability, and recoverability across A–H.
2. Identify every point where plaintext may arise, including dumps, tmp, logs, and recovery zones.
3. Propose key roles for backup writer, restore operator, KMS admin, and auditor.
4. Diagram the envelope-encryption flow identifying DEK/KEK, wrapped keys, manifests, and AAD.
5. For C, build a key-to-backup dependency map and rotation/retirement plan.
6. For D, design tenant-scoped restore without exposing the entire snapshot to unauthorized actors.
7. For E, distinguish versioning, immutability, isolated accounts, and key protection.
8. For F, design a restore gate using the current deletion ledger.
9. For G, establish a copy registry/region/retention and key policy per replica.
10. For H, design full-chain integrity and restore drills with business validation.
11. Write a YAML backup policy based on classification and data purpose.
12. Write at least 12 tests covering KMS outages, expired approvals, wrong keys, integrity tampering, restoration, and key cleanup.
13. Identify audit fields that avoid leaking raw PII, file secrets, or key material.
14. Design RPO/RTO monitoring and alerts when keys or chains become unavailable.
15. State conditions where crypto-erasure can or cannot be used when source data retention expires.
16. Distinguish "backup object encrypted", "backup restore test passed", and "backup copies disposed verified".

### 22.3. Suggested answers

| Case | Weakness | Remediation |
|---|---|---|
| **A** | Plaintext temp despite encrypted source | Avoid/sanitize raw staging, control workers and cleanup |
| **B** | One actor holds ciphertext/keys/delete | Least privilege, separation of duties, scoped decrypt grants |
| **C** | Destroying key breaks recovery chain | Retain old keys until dependencies clear or verified rewrap/re-encrypt |
| **D** | Full snapshot and single key fail row/tenant scope | Restricted restore, scoped extraction, or per-tenant backups |
| **E** | Versioning does not block deleting all versions | Isolated immutable/offline copies, resilient key IAM |
| **F** | Restore resurrects deleted data | Restricted restore + deletion/ACL reapplication before serving |
| **G** | Replica lacks classification/region/key governance | Destination approval, encryption/copy registry, retention |
| **H** | Single-object checksum misses recovery chain | Full-chain validation and application restore drills |

### 22.4. Completion criteria

A satisfactory design must demonstrate that **ciphertext is protected, keys and permissions are properly separated, backup sets can be decrypted when needed, recovery chains are consistent, restore environments block unauthorized access, deleted data does not reappear, and copies have explicit retention/disposition**.

## 23. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Source TDE = encrypted dump | Logical exports can be plaintext | Encrypt actual backup output |
| TLS = encryption at rest | Destination stores plaintext | Implement separate at-rest controls |
| Base64/weak ZIP password = crypto | Inadequate protection | Standard profiles and key management |
| Rolling custom crypto/nonce management | High design-flaw risk | Vetted libraries/formats |
| SSE enabled = zero knowledge | Provider/storage service can decrypt | Evaluate trust/key ownership |
| Encrypting yet leaving raw tmp files | Staging leakage | Avoid/sanitize transient copies |
| Key inside same ZIP as backup | Confidentiality effectively lost | Separate key management |
| One IAM role holds all privileges | Compromise of backups/keys/retention | Separation of duties |
| One shared key for all tenants | Large blast radius and hard selective deletion | Granularity review |
| Rotating KEK means full re-encryption | Misunderstood dependencies | Inventory wrapped DEKs/key versions |
| Deleting old keys too early | Valid backups become unrestorable | Dependency map + testing |
| Keeping keys forever unreviewed | Increased exposure | Retention and retirement policies |
| Never testing KMS outages | DR lacks decryption path | Recovery design/drills |
| Encryption = ransomware protection | Ciphertext can still be deleted | Immutability and isolated copies |
| Versioning = immutable | Admins can delete versions | WORM/retention locks where needed |
| Checksum = authenticated origin | Manifest tampered simultaneously | Authenticated manifests/trusted logs |
| Restore test = unzipping a file | Application/ACL flaws go unseen | End-to-end restore tests |
| Old backups as source of truth for rights | Stale ACLs/deletions resurrected | Restore gate |
| Failing to verify incremental chains | Missing deltas lose data | Chain manifests/verification |
| Encrypting only primary copy | Replicas/exports left plaintext | Per-copy encryption checks |
| Ignoring backup filenames | Metadata leaks info | Opaque keys and metadata reviews |
| Backing up debug/logs and caches | Unneeded data duplication | Backup necessity matrix |
| Legal hold = keeping all ciphertext | Retention exceeds purpose | Scope and review holds |
| Expired link = backup deleted | Object versions/replicas persist | Disposition verification |
| Crypto-erasure = universal hard delete | Plaintext/escrow still exists | Threat model, copy/key lineage |
| One backup success = DR ready | Keys/chains/restores unverified | Distinguish states/metrics |
| Opening recovery zone to all admins | Concentrated plaintext | Least privilege and isolation |
| Restoring production data into QA | Out-of-scope copy proliferation | Synthetic/approved test datasets |
| Logging raw keys/PII in audits | Creates new leak | Minimal audits, evidence stores |
| Not revoking restore grants | Prolonged decrypt access | Scoped temporary access |
| Ignoring region/vendor reviews | Out-of-scope copies | Destination and subprocessor governance |
| No owner for key retirement | Broken backups go unnoticed | Ownership and change reviews |

## 24. Encrypted backup implementation checklist

- [ ] Inventory data assets, classifications, backup needs, and owners.
- [ ] Distinguish source TDE, TLS, backup payload encryption, and SSE.
- [ ] Maintain threat models for theft, IAM, ransomware, key loss, and rollback.
- [ ] Approve backup purpose, RPO/RTO, and retention.
- [ ] Exclude temporary data, raw logs, and unneeded exports from backup scope where unnecessary.
- [ ] Use a reviewed standard encryption format with authenticated integrity.
- [ ] Manage nonces/chunks/key formats via vetted tools.
- [ ] Clarify DEK/KEK lifecycles, KMS key IDs, and version dependencies.
- [ ] Never store raw DEKs/KEKs/credentials in backup files, source code, or logs.
- [ ] Maintain controlled and tested key recovery/escrow.
- [ ] Plan rotation/re-encryption/rewrapping for older backups.
- [ ] Ensure key retirement does not break backups still under retention/hold.
- [ ] Separate permissions for backup writer, storage admin, KMS admin, and restore approver.
- [ ] Bind restore decryption to case, scope, approval, and expiry.
- [ ] Approve all backup destinations/regions/providers and replicas.
- [ ] Evaluate versioning and immutability/ransomware resilience separately.
- [ ] Keep repositories private with least privilege and audited access.
- [ ] Exclude unnecessary PII from catalogs, manifests, and object names.
- [ ] Verify authenticated manifests/chain integrity.
- [ ] Ensure full/incremental dependencies and source snapshot consistency are clear.
- [ ] Ensure workers leave no orphaned plaintext artifacts in tmp/ETL staging.
- [ ] Ensure retries/idempotency do not create duplicate copies with broken lifecycles.
- [ ] Separate backup job success from verified restore tests.
- [ ] Run restores in isolated recovery environments with data-quality checks.
- [ ] Apply current deletion/restriction ledgers before serving.
- [ ] Verify current ACLs/classifications/tenant scopes on restore.
- [ ] Never use recovery backups to access out-of-scope/expired data.
- [ ] Include synthetic deletion, KMS outage, and partial-chain cases in restore drills.
- [ ] Track RPO/RTO and key availability metrics.
- [ ] Assign scopes, owners, and review triggers to retention and legal holds.
- [ ] When deleting, inspect current/noncurrent versions, replicas, and catalogs.
- [ ] Use crypto-erasure only after checking key-to-data mappings/plaintext copies.
- [ ] Audit key usage and backup events without exposing keys or payloads.
- [ ] Maintain incident response plans for ciphertext/key/restore access exposures.
- [ ] Maintain a copy registry tracking `verified`, `pending`, `not_verifiable` states.
- [ ] Trigger reviews when adding tenants, data, regions, vendors, backup types, or changing key policies.

## 25. Summary and decision model

An encrypted backup decision should be answered in order:

~~~text
1. For what purpose is this data backed up to recover?
2. Which data must/must not be backed up, under what label and duration?
3. Where is the data protected (source, transit, backup, replicas, restore)?
4. Who can obtain ciphertext, who can use keys, and who approves restores?
5. How are backup chains and cryptographic integrity verified?
6. If KMS/a key version is lost, is recovery still possible?
7. If hit by ransomware, do isolated/immutable copies and access separation exist?
8. On restore, are current deletions, holds, labels, and ACLs reapplied?
9. Upon retention expiry, how are object versions, key dependencies, and metadata handled?
10. Does evidence prove exact scoped outcomes without logging raw PII/keys?
~~~

**Key takeaway:** *Encrypted backup* is not just password-protecting a `.zip` file or flipping a bucket flag. A sound backup must be **authenticated-encrypted, independently key-managed, and recoverable in DR scenarios**, paired with **access controls, minimization, retention, auditing, and preventing old backups from resurrecting deleted data**. Encryption protects confidentiality without the keys; it **cannot stop ransomware from deleting ciphertext, remove excess copies, replace authorization, or prove recoverability without ever testing a restore**.
