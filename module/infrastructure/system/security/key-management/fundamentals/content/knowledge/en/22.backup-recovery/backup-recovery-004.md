# Backup Encryption

## 1. What is Backup Encryption?

**Backup encryption** is the cryptographic protection of backup data so that unauthorized parties lacking appropriate key material cannot read its contents, while unauthorized modifications are detected when paired with an appropriate integrity verification mechanism.

Backups may include:

- Full copies of databases, file systems, object storage, or virtual machines.
- Block volume snapshots, disk images, container volumes, or database snapshots.
- Incremental copies, transaction logs/WAL/binlogs, or archives.
- Application data exports, configurations, secrets, audit logs, and source artifacts.
- Copies across other regions, other cloud accounts, offline media, or long-term archives.
- Copies created and held on behalf of customers by SaaS/backup providers.

Backups typically contain **more sensitive data than a single active record**: historical records, accounts, PII, payment data, secrets, access tokens, configurations, and even records already deleted from the primary system. Consequently, backups are **high-value data copies** requiring protection throughout creation, transit, storage, restoration, and destruction.

Effective backup encryption must simultaneously answer:

1. **Confidentiality:** who can read the backup?
2. **Integrity/authenticity:** can tampered/swapped ciphertext, manifests, or snapshot chains be detected?
3. **Availability/recoverability:** do required keys and permissions remain available to restore when production or KMS fails?
4. **Isolation:** does compromising one tenant, operator, or credential impact backups of other tenants?
5. **Lifecycle:** which key encrypts new backups, which keys remain needed to read old backups, and when may keys be rotated/revoked/destroyed?

Backup encryption protects **content**. It does not automatically guarantee snapshot consistency, prevent backup deletion, ensure proper application restoration, or stop attackers from altering data prior to backup creation. Combine encryption with snapshot consistency, access control, immutable storage, integrity verification, retention, monitoring, and restore drills.

This lesson belongs to the **Backup and recovery** chapter of the `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` module. The module covers the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction—connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing. In the backup context, **key recoverability is part of data recoverability**.

### 1.1. Learning Objectives

After this lesson, you can:

1. Distinguish **server-side encryption, client-side encryption, database-native encryption, volume encryption, and TLS**.
2. Design the **root of trust → KEK → DEK → backup ciphertext** hierarchy using KMS/HSM.
3. Choose DEK scoping: per backup, per snapshot, per chunk, per object, or per tenant.
4. Construct manifests binding tenant/dataset/backup IDs, key references/versions, nonces, formats, and AAD.
5. Explain the roles of **AEAD, AES-GCM, authenticated metadata, signatures, and hash chaining**.
6. Separate privileges for backup creation, reading/restoration, retention administration, key administration, and data destruction.
7. Plan rotation, rewrap, re-encryption, retention, legal hold, and crypto-erasure.
8. Protect backups against ransomware, insiders, credential compromise, region outages, and lost KMS access.
9. Write a Java 17 example encrypting backups with per-backup DEKs, wrapping DEKs under a KEK, and restoring using exact key versions.
10. Design restore drills, DR key continuity, auditing, test matrices, and production checklists.

## 2. Threat Model: Backups Are Attractive Targets

Backups may hold older data that remains valuable to attackers. An adversary does not necessarily need to compromise the production database if they can download a weakly encrypted snapshot, steal keys elsewhere, or destroy both backups and recovery keys.

### 2.1. Primary Risks

| Threat | Impact | Controls to Consider |
| --- | --- | --- |
| **Unauthorized backup storage access** | Exposure of PII, secrets, and historical data | Client-side/envelope encryption, IAM, private endpoints |
| **Raw DEK exposure** | Decryption of corresponding backups | Per-backup/chunk DEKs, memory protection, re-encryption |
| **Abuse of KEK/KMS permissions** | Unwrapping numerous DEKs or forging backups | Least privilege, KMS grants, context, auditing |
| **Compromised backup admin** | Deleting, altering, or shortening retention | Immutable/WORM, separate admin plane, MFA/SoD |
| **Compromised KMS admin** | Disabling/destroying keys or granting broad privileges | Dual control, protected key policies, break-glass |
| **Simultaneous deletion of backups and keys** | Complete loss of recoverability | Cross-account/region copies, independent recovery controls |
| **Ransomware alters data prior to backup** | Backups store encrypted/corrupted data | Detection, clean restore points, immutable history |
| **Snapshot swapping or rollback** | Restoring wrong tenant/dataset/point-in-time | Authenticated manifests, signatures, monotonic catalogs |
| **Invalid or reused nonce/AAD** | AEAD guarantees broken or decryption fails | Per-key nonce strategy, canonical AAD, format versioning |
| **KMS region outage** | Unable to unwrap DEKs | Tested replica/recovery key paths, DR identity |
| **Loss of old key versions** | Old backups become unreadable | Key dependency inventory, retention alignment |
| **Plaintext appearing in logs/temp files** | Bypasses encryption at rest | Secure staging, cleanup, logging controls |
| **Backups stored outside residency** | Policy/contract violations | Region controls, inventory, provider review |

### 2.2. Confidentiality, Integrity, and Availability Are Distinct Goals

- **Encryption** keeps ciphertext unreadable without keys.
- **AEAD authentication** detects tampering with ciphertext and AAD within the scope of an authenticated object/record.
- **Digital signatures or authenticated catalogs** protect manifest origin, snapshot ordering, and policy metadata.
- **Immutable storage/WORM** restricts alteration/deletion within retention, yet does not protect keys itself.
- **Cross-account/offline copies** aid recovery when one control plane is compromised, yet require key continuity.
- **Restore testing** proves actual readability and recoverability.

A file with a valid AES-GCM tag can still be a **backup of data encrypted by ransomware prior to the snapshot**. Backup encryption does not replace incident detection at the application/data layer.

## 3. Backup Encryption Layers

Not every encryption layer protects the same trust boundary.

| Layer | Where Is Data Encrypted? | Who Usually Controls Keys? | Limitations |
| --- | --- | --- | --- |
| **TLS in transit** | Backup agent → storage/KMS connection | TLS endpoints/certificate owners | Does not protect objects after storage |
| **Volume/disk encryption** | Block device/snapshot volume | Cloud/platform KMS or host | When mounted, workloads can read plaintext |
| **Database-native backup encryption** | Backup engine produces encrypted dumps/archives | Database engine/key store | Tied to DB product and export/restore tooling |
| **Storage server-side encryption (SSE)** | Storage service encrypts objects upon saving | Provider-managed or customer-managed KMS | Storage service can decrypt when serving requests |
| **Client-side encryption** | Backup agent encrypts before upload | Customer/application KMS/HSM | Must protect agent and key distribution |
| **Application envelope encryption** | DEK encrypts payload, KEK wraps DEK | KMS/HSM + application | Requires managing manifests, key versions, and restoration |
| **Layered encryption** | Multiple independent layers | Multiple control planes | Increases complexity; does not replace threat modeling |

### 3.1. Server-Side Encryption (SSE)

With SSE, the backup client uploads data and the storage service encrypts it before writing to storage media. Variants include:

- **Provider-managed keys:** provider operates keys and rotation per service.
- **Customer-managed keys (CMEK):** customer manages key resources/policies in KMS.
- **Per-object keys or internal envelopes:** storage service uses provider data keys and key hierarchies.

SSE helps protect data at rest on storage media, yet note that **the storage service can decrypt to serve authorized principals**. If an attacker holds read permissions on the object and access to the storage service's decryption path, SSE does not necessarily stop them.

### 3.2. Client-Side Encryption

The backup agent or application encrypts **before sending** to storage. Storage receives only ciphertext and encrypted metadata under a proper design.

Benefits:

- Reduces ability of storage operators to read plaintext.
- Keeps KEKs within customer-controlled KMS/HSM.
- Allows using one encrypted backup format across multiple storage providers.

In return, you must manage agents, KMS connectivity, plaintext memory/temp files, key metadata, restore tooling, and recoverability when the source environment no longer exists.

### 3.3. When Is Layered Encryption Useful?

An architecture may combine **client-side envelope encryption + SSE-KMS + TLS**. Three layers protect three distinct boundaries:

1. TLS protects data in transit.
2. Client-side encryption protects payloads from the storage provider.
3. SSE protects media/objects at the storage layer.

However, adding layers does not automatically improve key custody. If both client-side KEK and SSE KEK are administered by the same admin credentials, a common failure domain persists.

## 4. Key Hierarchy for Backup Encryption

A common pattern is **envelope encryption**:

- **DEK (Data Encryption Key):** data key encrypting backup payloads with AEAD.
- **KEK (Key Encryption Key):** key in KMS/HSM wrapping DEKs.
- **Root of trust:** foundation protecting KEKs, HSM/KMS administrative controls, and recovery/replica strategies.

```mermaid
flowchart TD
    ROOT["KMS/HSM root of trust"] --> KEK["Backup KEK / tenant key ring"]
    KEK --> WRAP["Wrap DEK"]
    DEK["Fresh DEK per backup artifact"] --> AEAD["AEAD encrypt backup payload"]
    PAYLOAD["Database snapshot / archive"] --> AEAD
    AEAD --> CIPHER["Ciphertext + nonce + tag"]
    WRAP --> WDEK["Wrapped DEK"]
    CIPHER --> MANIFEST["Authenticated backup manifest"]
    WDEK --> MANIFEST
    MANIFEST --> STORE["Immutable / cross-account backup storage"]
    IAM["Backup writer / restore identity"] -.-> KEK
```

### 4.1. Fresh DEK per Backup Artifact

A controllable choice is generating a **fresh random DEK for each backup artifact**:

- Day 1 backup uses DEK-1.
- Day 2 backup uses DEK-2.
- Day 3 backup uses DEK-3.
- All DEKs are wrapped by an appropriate KEK.

If DEK-2 is exposed, direct blast radius can be bounded to artifacts encrypted with DEK-2, assuming no unintended reuse/copying. Never reuse a single DEK forever across an entire backup repository.

### 4.2. Key Granularity Scope

| Scope | Advantages | Trade-offs |
| --- | --- | --- |
| **DEK per full backup** | Simple management and independent restoration | Very large backups have large blast radius |
| **DEK per snapshot** | Each snapshot has its own key | Snapshot chains accumulate many keys to track |
| **DEK per chunk/object** | Fine containment, supports parallelism | More wrapped DEKs/metadata and KMS operations |
| **DEK per tenant** | Reduces key count | Compromise affects multiple backups for that tenant |
| **Shared repository-wide DEK** | Fewer operations, initially simple | Huge blast radius; hard to revoke/crypto-erase individually |

Choose granularity based on backup size, throughput, KMS quotas, recovery requirements, retention, and blast radius. **One DEK per backup** is often a reasonable starting point for well-bounded archive artifacts; large systems may opt for per-chunk or per-object.

### 4.3. KEK Scope

KEKs can be scoped by:

- Environment: production, staging, development.
- Tenant/customer.
- Dataset/classification: payment, identity, audit, analytics.
- Region/residency boundary.
- Backup tier: short-term, archive, legal-hold.
- Purpose: backup wrapping, manifest signing, application data.

Do not use one global KEK across all environments/tenants if the threat model requires blast-radius separation. **Distinct key names do not prove independent key material**; registry/provider inventories must verify actual resources and ownership.

### 4.4. Generating and Using DEKs

In KMS systems offering a **GenerateDataKey**-style API or equivalent workflow:

1. Workload identity is authenticated.
2. KMS/HSM generates a DEK using an approved algorithm/length.
3. Client receives a temporary plaintext DEK and wrapped DEK, or a provider-specific key handle/operation result.
4. Client encrypts payload with the plaintext DEK in memory.
5. Client clears the DEK from controllable buffers and persists only the wrapped DEK.
6. Manifest stores the exact KEK reference/version or opaque provider blob per contract.

Never generate keys from a `UUID`, timestamp, dataset name, tenant ID, or hash of a public identifier. Use CSPRNG/KMS/HSM and approved algorithms.

## 5. AEAD, AES-GCM, and Authenticated Backup Metadata

### 5.1. Encryption Must Include Integrity

An AEAD mode such as **AES-GCM** provides both confidentiality and authentication for ciphertext and AAD. Upon restoration, tag validation must succeed before plaintext is trusted.

Do not use custom compositions such as AES-CBC without MACs, or AES-ECB. If legacy systems separate encryption and MAC, use standardized constructions, authenticate in the right order, and enforce key separation.

### 5.2. AAD Should Bind Backup Identity

AAD is data that is **unencrypted yet authenticated**. For example:

```text
payload-AAD:
  domain        = "backup-payload/v1"
  formatVersion = 1
  tenantId      = "tenant-01"
  datasetId     = "billing-db"
  backupId      = "backup-2026-11-28T010000Z"
  chunkIndex    = 0
  algorithm     = "AES-256-GCM"
```

If an attacker swaps ciphertext from tenant A into tenant B's manifest or another object ID, the tag must fail verification when the reader constructs expected AAD.

**AAD is not access control.** Readers must still verify the principal is authorized to restore the dataset/tenant before calling KMS or returning plaintext.

### 5.3. Separating Wrap Context and Payload AAD

- **Payload AAD** binds stable attributes: tenant, dataset, backup ID, format, chunk.
- **Wrap AAD/encryption context** binds the wrapped DEK to tenant, dataset, backup ID, purpose, and KEK reference/version per provider.

This design enables **rewrapping DEKs when KEKs rotate without re-encrypting payloads**, provided wrapping headers/context remain authenticated and payload AAD does not depend on mutable KEK versions.

If payload AAD includes KEK version, changing key versions breaks legacy AEAD tags. Design formats upfront rather than patching headers to skip authentication.

### 5.4. Canonical Encoding

Do not build AAD via naive string concatenation like `tenant + "|" + dataset + "|" + backup` if values could introduce delimiter/encoding ambiguity. Use **length-prefixed encoding, canonical CBOR, or canonical JSON** per specification; all implementations must emit identical bytes.

## 6. Backup Manifests: Metadata Is Part of the Security Boundary

Backups are not merely ciphertext. Restoration needs **exact dataset, timestamp, snapshot sequence, key reference, schema, and integrity metadata**.

### 6.1. Illustrative Manifest JSON

```json
{
  "manifestVersion": 1,
  "tenantId": "tenant-01",
  "datasetId": "billing-db",
  "backupId": "backup-2026-11-28T010000Z",
  "backupType": "FULL",
  "snapshotSequence": 1042,
  "createdAt": "2026-11-28T01:00:00Z",
  "formatVersion": 1,
  "contentAlgorithm": "AES-256-GCM",
  "aadSchema": "backup-payload-v1",
  "kekReference": "backup/prod/tenant-01/kek",
  "kekVersion": "v3",
  "wrappingAlgorithm": "KMS-NATIVE-WRAP",
  "wrappedDek": "<opaque-wrapped-data-key>",
  "nonce": "<base64url-96-bit-nonce>",
  "ciphertextObject": "objects/backup-1042.enc",
  "ciphertextLength": 84512000,
  "previousManifestHash": "<optional-chain-reference>",
  "signatureKeyReference": "backup-manifest-signer:v2"
}
```

`<...>` strings are placeholders, not provider formats. Manifests must never contain raw DEKs/KEKs or credentials.

### 6.2. Key Fields

| Field | Role | Checks During Restore |
| --- | --- | --- |
| `tenantId` / `datasetId` | Ownership/scope | Matches trusted catalog and caller |
| `backupId` | Unique identifier | Not duplicated/altered |
| `backupType` | FULL/INCREMENTAL/LOG | Dependency chain and ordering |
| `snapshotSequence` | Snapshot/log ordering | Prevents wrong restore or rollback |
| `createdAt` | Retention and timeline | Trusted time source |
| `formatVersion` / `aadSchema` | Parser/AAD | Compatible handler available |
| `contentAlgorithm` | Cipher suite | Server-side allowlist |
| `kekReference` / `kekVersion` | Resolve exact KEK | Trusted registry/provider blob |
| `wrappedDek` | Recover DEK | Not swapped with raw DEK |
| `nonce` / tag | AEAD | Valid size/format |
| `ciphertextLength` | Truncation/size checks | Matches actual stored object |
| `previousManifestHash` | Chain continuity | Check sequence/integrity |
| `signatureKeyReference` | Verify origin | Trusted signer/policy |

Key references are generally not secret yet may expose topology/tenant names. Manifests and catalogs require appropriate ACLs, retention, and auditing.

### 6.3. Manifest Signatures and Rollback Protection

AEAD protects payloads under AAD yet cannot prove **this backup is the newest snapshot or was generated by the legitimate backup service**. Sign manifests using a separate signing key:

- Backup writer signs the manifest after ciphertext and metadata commit.
- Restore verifier validates issuer/key trust, signature, dataset scope, sequence, and retention.
- Public verification keys distribute via a trusted trust store.
- Signing private keys follow dedicated policies and are never shared with KEKs/DEKs.
- Hash chains or append-only catalogs detect missing/altered/reordered snapshots.

A valid signature alone does not prevent replaying an older valid manifest. Require a **trusted latest sequence/catalog, monotonic state, or approvals** to prevent rollback.

## 7. Encrypted Backup Creation Pipeline

```mermaid
flowchart TD
    A["Authorize backup job + dataset scope"] --> B["Create consistent snapshot"]
    B --> C["Resolve approved KEK for tenant/purpose/region"]
    C --> D["Generate fresh DEK"]
    D --> E["AEAD encrypt snapshot/chunks with AAD"]
    E --> F["Wrap DEK under KEK via KMS/HSM"]
    F --> G["Build manifest + integrity metadata"]
    G --> H["Sign manifest / commit catalog"]
    H --> I["Upload ciphertext + manifest"]
    I --> J["Verify stored object and retention lock"]
    J --> K["Audit outcome, destroy temporary plaintext buffers"]
```

### 7.1. Execution Order

1. **Authenticate workload:** backup job runs under a dedicated workload identity.
2. **Authorize dataset:** verify tenant, database, environment, and snapshot scope.
3. **Create consistent snapshot:** database checkpoint/quiesce/WAL or appropriate snapshot primitive.
4. **Resolve KEK:** trusted registry selects active key for exact tenant/purpose/region.
5. **Generate DEK:** fresh DEK per backup artifact/chunk per policy.
6. **Encrypt payload:** AEAD, nonce strategy, and canonical AAD.
7. **Wrap DEK:** KMS/HSM; encryption context binds tenant/dataset/backup ID.
8. **Build manifest:** store exact key ref/version, wrapped DEK, nonce/tag, schema, and snapshot metadata.
9. **Sign/authenticate manifest:** per trust model.
10. **Upload ciphertext:** over TLS to storage, using private endpoints/approved destinations.
11. **Verify persisted object:** length, checksum, AEAD/tag check, or read-after-write sample per design.
12. **Set retention/immutability:** lock object per policy and verify lock applied.
13. **Audit:** backup ID, principal, key ref/version, KMS operation ID, outcome; never log secrets.
14. **Clean staging:** delete temporary plaintext files and limit DEK memory lifetime per runtime capabilities.

### 7.2. Snapshot Consistency Is a Separate Requirement

A well-encrypted backup taken from an inconsistent database state may still fail to restore. Depending on workload, use:

- Database-native consistent snapshots.
- Transaction checkpoints or quiescing.
- WAL/binlog/transaction logs alongside base snapshots.
- Filesystem freeze/quiesce during volume snapshots.
- Application hooks to flush buffers.
- Recording snapshot sequences and dependency chains inside the manifest.

**Encryption cannot fix logical corruption** or snapshots torn mid-transaction.

### 7.3. Avoid Uncontrolled Plaintext Staging

If a backup tool writes temporary plaintext files to disk prior to encryption:

- Staging volumes must have appropriate encryption/access controls.
- Directory/permissions/umask and temp naming must be secure.
- File deletion does not always guarantee secure erase on SSDs, snapshots, or copy-on-write filesystems.
- Preferably, stream data through an encryption pipeline before writing to target storage when tooling supports it.
- Never write plaintext backups into container layers, debug logs, crash dumps, or shared workspaces.

## 8. Restore Pipeline: Verify Before Trusting Data

```mermaid
sequenceDiagram
    participant O as Restore operator
    participant A as Restore service
    participant C as Trusted backup catalog
    participant K as KMS/HSM
    participant S as Immutable storage
    O->>A: Request restore for approved tenant/dataset/point
    A->>A: Authenticate operator + approve restore scope
    A->>C: Resolve trusted manifest/sequence
    C-->>A: Manifest + signature/catalog evidence
    A->>A: Verify signature, ownership, retention, chain
    A->>S: Fetch ciphertext object(s)
    S-->>A: Ciphertext + manifest metadata
    A->>K: Unwrap DEK with exact KEK ref + context
    K-->>A: Temporary DEK
    A->>A: AEAD decrypt + verify tag/AAD
    A->>A: Validate snapshot/log chain and data integrity
    A->>A: Restore into isolated staging environment
    A-->>O: Restore result + audit evidence
```

### 8.1. Mandatory Steps

1. Authenticate restore operator and approve **dataset, tenant, point-in-time, target environment**.
2. Resolve manifest from the **trusted catalog**; never trust caller-uploaded self-declared manifests.
3. Verify signatures/hash chains, sequences, timestamps, backup types, and dependencies.
4. Check tenantId, datasetId, region, retention, and restore scope.
5. Retrieve exact key reference/version from trusted metadata; validate key state and purpose.
6. Call KMS/HSM Unwrap with exact encryption context.
7. Decrypt and verify AEAD tag/AAD; if tag fails, halt and investigate.
8. Check ciphertext length, chunk ordering, snapshot/WAL sequence, and format parser.
9. Restore into **isolated staging**, never overwriting production immediately.
10. Verify application/data consistency, record counts, and business invariants.
11. Perform security review before cutover/failback; preserve old production if rollback is needed.
12. Revoke DR grants/time-bound permissions and audit restore completion.

### 8.2. Never Blindly Restore Directly into Production

Backups may contain:

- Malware or ransomware payloads present prior to the snapshot.
- Compromised admin accounts/SSH keys/credentials.
- Vulnerable binaries, scheduled tasks, backdoors, or malicious database triggers.
- Data deleted/altered by attackers prior to the backup timestamp.
- Expired or untrusted secrets.

Restoration requires **clean-room/isolation**, scanning, and verification before promotion. Encryption protects data at rest; it does not prove content safety.

### 8.3. When AEAD Tag or Signature Verification Fails

- Halt restoration of the failing object/chain; never skip tag checks.
- Preserve ciphertext, manifests, storage version IDs, and logs for investigation.
- Verify key version, AAD schema, nonce, serialization, region, and provider context.
- Retry only after confirming transport/metadata errors using a trusted copy; never brute-force keys.
- Check other independent backup copies and hash/catalog evidence.
- Log an incident rather than silently swapping in plaintext or hardcoded keys.

## 9. Incremental Backups, Log Chains, and Dependency Graphs

Encrypting individual backup files independently does not solve dependencies across **full backups, incremental backups, and transaction logs**.

For example:

```text
Full F0 (Sunday)
  ├── Incremental I1 (Monday)
  ├── Incremental I2 (Tuesday)
  ├── Incremental I3 (Wednesday)
  └── WAL/binlog segments W1 ... Wn

Point-in-time restore at Wednesday 10:15:
  F0 -> I1 -> I2 -> required WAL/binlog segments
```

### 9.1. Each Artifact Needs Individual Identity and Key Metadata

One option gives each full/incremental/log segment:

- Unique backup ID and snapshot/log sequence.
- Individual DEK per artifact or chunk group.
- Wrapped DEK and exact KEK reference/version.
- AAD containing tenant, dataset, artifact ID, sequence, type, and format.
- Manifest recording parent/base backup ID and dependency references.
- Integrity/authenticity metadata and retention expiry.

If an incremental depends on F0 and I1, restoration must retrieve **every required artifact and key** across the dependency graph. Checking only the latest backup is insufficient.

### 9.2. Encrypting Log Segments

WAL/binlogs typically consist of continuous small segments. You can:

- Use a dedicated DEK per segment or a short-epoch DEK with explicit usage bounds.
- Bind sequence, segment ID, database identity, and previous segment hash into AAD/manifests.
- Record checkpoints, start/end LSNs, or transaction sequences.
- Verify continuity, preventing dropped segments or replayed older segments.
- Rotate based on byte/operation thresholds, time, and incident policies.

Never reuse a GCM nonce under the same key across segments. If sharing one DEK across multiple chunks, enforce a global unique nonce strategy across all writers/processes.

### 9.3. Deleting One Backup Can Break the Chain

Before lifecycle policies delete a full backup or incremental segment, check whether **any restore point still within retention** depends on that artifact. Deleting an older object can break restoration for numerous subsequent snapshots even if their ciphertexts remain intact.

Catalogs must track dependency graphs, reference counts/retention, legal holds, and restore verification states.

## 10. Large Backups: Chunking, Streaming, and Nonce Strategies

A database dump may exceed process memory. Never read an entire plaintext backup into a single array just to invoke AES-GCM when backups span hundreds of GBs.

### 10.1. Chunked Authenticated Encryption

A format can split payloads into independent chunks:

```text
Backup ID: B-1042
DEK: one fresh DEK for this artifact (or a scoped chunk-key hierarchy)

Chunk 0: nonce N0, AAD=(B-1042, index=0, total/format), ciphertext+tag
Chunk 1: nonce N1, AAD=(B-1042, index=1, total/format), ciphertext+tag
Chunk 2: nonce N2, AAD=(B-1042, index=2, total/format), ciphertext+tag
...
Manifest: ordered chunk IDs, lengths, count, hashes, wrapped DEK
```

AAD must bind **backup ID, chunk index, dataset/tenant, format, and structural metadata**. Upon restoration, verify every chunk and the full sequence.

### 10.2. Preventing Reordering, Duplication, and Truncation

If each chunk is AEAD-authenticated yet the manifest fails to authenticate total chunk count/sequence, an attacker could drop the final chunk or reorder chunks. Design should authenticate:

- Chunk index and total count (or terminal marker).
- Expected byte length and plaintext length.
- Backup ID, snapshot sequence, dataset.
- Previous/next chunk hash or Merkle root where appropriate.
- Signed/authenticated manifest stored in the trusted catalog.
- Completion marker committed only after all chunks are written and verified.

Each chunk's AEAD tag proves chunk validity under AAD; the **manifest/catalog** proves overall backup completeness and expected order.

### 10.3. Nonces for AES-GCM

AES-GCM mandates **zero nonce reuse under the same key**. With random 96-bit nonces, collisions are not impossible; probability grows with usage under the same key. Require:

- Usage limits aligned with standards/providers and threat models.
- Bounds on chunk/byte/operation counts per DEK.
- Unique nonce allocation when multiple workers share a key.
- Or generating independent DEKs per chunk/group to simplify domain uniqueness.
- Never using chunk index directly as a nonce without verified domain separation, key uniqueness, and format design.
- On retry, never encrypting new plaintext under the same key+nonce already used for different plaintext.

Retrying an identical operation may return already-committed ciphertext if idempotency is guaranteed; if generating a new encryption attempt, use a fresh nonce per policy.

### 10.4. Avoid Designing Custom Streaming Cipher Protocols

For large backups, prefer **reviewed backup formats/libraries**, database-native encryption, or standardized/verified chunked AEAD constructions. Never slice AES-GCM streams ad-hoc and stitch nonces/tags without specifications covering parsing, ordering, truncation, crash recovery, and versioning.

## 11. Storage Immutability, Ransomware, and Separation of Duties

Encryption protects confidentiality, whereas ransomware typically targets **recoverability** by deleting backups, destroying catalogs, or disabling/destroying keys.

### 11.1. Separating Control Planes

| Role | Necessary Permissions | Permissions Not Granted by Default |
| --- | --- | --- |
| **Backup writer** | GenerateDataKey/Wrap, upload ciphertext | Destroy KEK, alter retention lock, read all datasets |
| **Restore operator** | Request restore per ticket, Unwrap in scope | Delete backups, alter key policy, admin all tenants |
| **Storage administrator** | Manage storage platform per role | Unwrap DEK or read client-side encrypted plaintext |
| **KMS key administrator** | Provision, rotate, policy changes per approval | Delete backup objects or self-restore sensitive data |
| **Retention/compliance officer** | Approve legal hold/retention exceptions | Export raw keys or bypass audits |
| **Security auditor** | Read-only audit/config evidence | Sign/Decrypt/Destroy keys |
| **Break-glass recovery** | Time-bound constrained restore | Standing administrator credentials |

Not every product exposes these exact roles; this is a **responsibility model** to map onto IAM/KMS/storage permissions.

### 11.2. Immutable/WORM Backups

Immutable storage or WORM retention prevents deleting/altering objects during locked windows. Verify:

- Is retention lock truly enabled across all objects, manifests, and versions?
- Who can shorten retention or bypass governance mode?
- Do object versioning/replication retain bad copies written by attackers?
- Do catalogs/manifests sit inside the same control plane as backup objects?
- Can a KMS key administrator destroy the KEK, leaving backups immutable yet unreadable?
- Can a storage administrator delete replicas or disable the account?

**Immutable ciphertext helps nothing if an attacker destroys the sole key**, and intact keys help nothing if all backups are deleted.

### 11.3. 3-2-1-1-0 as an Operational Principle

A common mnemonic:

- Maintain multiple data copies.
- Store across multiple media types or failure domains.
- Keep at least one copy outside the primary site/region.
- Keep one copy offline or immutable/air-gapped.
- Achieve zero unverified backup errors after planned restore verification checks.

This is a **resilience** principle, not a substitute for encryption/key custody design. Every copy needs manifests, key dependencies, access controls, and restore tests.

### 11.4. Preventing Attackers from Deleting Both Backups and KEKs

- Separate accounts/projects/subscriptions for backups and KMS where appropriate.
- Enforce dual control for key destruction and retention changes.
- Maintain offline/independent recovery material per threat model.
- Prevent backup writers from destroying KEKs; prevent key admins from deleting immutable backups.
- Protect root/admin identities with MFA, phishing-resistant auth, and just-in-time access.
- Alert on bulk deletions, key disables, policy changes, or retention changes.
- Verify deletion protections across catalogs, manifest signers, and audit stores.

## 12. KMS/HSM, IAM, and Key Custody for Backups

### 12.1. Permission Matrix

| Principal | GenerateDataKey/Wrap | Unwrap/Decrypt | Key Admin | Destroy | Conditions |
| --- | --- | --- | --- | --- | --- |
| **Backup writer** | Allow per tenant/dataset/purpose | Usually needs no read access to old backups | Deny | Deny | Verified job identity and scope |
| **Restore service** | Unneeded for pure restore | Allow per ticket/tenant/backup | Deny | Deny | Time-bound grant, object authorization |
| **Backup catalog service** | Unneeded | Needs no raw DEK | Metadata-only | Deny | Holds no secrets |
| **KMS key admin** | Manage resource/policy per role | Not by default | Allow with approval | Dual approval | Separation of duties |
| **Storage admin** | Deny | Deny under client-side encryption | Storage only | Cannot bypass retention | Immutable policy |
| **Auditor** | Deny | Deny | Read-only evidence | Deny | Least privilege |
| **Break-glass** | Case-by-case | Case-by-case | Not by default | No | Approval, expiry, audit |

KMS APIs use differing operation names. For instance `GenerateDataKey`, `Encrypt`, `Decrypt`, `ReEncrypt`, or wrapping calls have distinct semantics. Verify **actual provider APIs** rather than blindly translating this business table into IAM without testing.

### 12.2. Encryption Context

A KMS provider may support encryption context bound to encrypted data keys and evaluated in policy conditions. Context should contain non-secret yet stable identifiers:

- Purpose: backup-dek-wrap.
- Immutable Tenant ID.
- Dataset ID.
- Backup ID or artifact ID.
- Environment/region when policy requires.

Never include passwords, bearer tokens, raw secrets, or unnecessary PII in context. Context is not automatic authorization; values must originate from trusted backup catalogs/identity layers.

### 12.3. Non-Exportable KEKs and Plaintext DEKs

KEKs can be non-exportable inside KMS/HSM. However, some data-key APIs return a temporary plaintext DEK to the backup process. Ensure:

- Restrict workload identities and process privileges.
- Never log requests/responses containing DEKs.
- Never pass DEKs in environment variables, CLI arguments, or crash reports.
- Restrict heap dump/core dump access.
- Avoid reusing DEKs across backups.
- Zeroize buffers where possible, without claiming absolute zeroization if runtimes/providers may copy memory.
- Use appropriate KMS/HSM operations/handles if the provider supports encryption without exporting raw keys.

### 12.4. KMS Admins Should Not Be Default Restore Operators

If one identity can alter key policies, export/unwrap all keys, and delete backups, one compromise breaks the entire recovery boundary. Separating privileges and requiring independent approvals reduces blast radius; audits must show who requested, who approved, and who executed.

## 13. Key Recovery: Retaining Keys Long Enough While Protecting the Recovery Path

Losing keys can be as dangerous as losing backups. **Valid ciphertext without a path to obtain the exact DEK/KEK is an unrestorable backup.**

### 13.1. Recovery Dependency Chain

```text
Backup object
  -> manifest / AAD schema / format parser
  -> wrapped DEK
  -> exact KEK resource/version or provider-native blob
  -> KMS/HSM account, region, policy and recovery identity
  -> data restore tooling + database/application dependencies
```

Keeping wrapped DEKs while deleting the KEK is insufficient. Keeping the KEK while losing manifests/AAD schemas or parsers can also cause restore failure.

### 13.2. Models for Protecting KEK Recoverability

- **Provider-managed KMS durability:** relies on provider SLA/backup/replication; verify scope and account recovery.
- **Multi-region/replica keys:** supports failover per actual provider capabilities; verify regional semantics.
- **Cross-account recovery keys:** independent resources/key rings protecting recovery material per approved architecture.
- **HSM backup/replication:** device, partition, quorum, and operator ceremony workflows.
- **Key escrow:** holds recovery material or access in a separate controlled system; increases attack surface so requires dual control.
- **Customer-held/BYOK source material:** customer holds origin copies; requires clear inventory, backup, and accountability.
- **Threshold/dual-control recovery:** multiple people/devices collaborate to recover, preventing single-person unilateral access.

Do not export raw KEKs to files by default "just in case". Exporting creates high-risk copies and undermines non-exportability. Select mechanisms matching product/contract and test actual restoration.

### 13.3. Escrow Involves Trade-Offs

Escrow helps recover when a KMS account is lost, yet simultaneously creates a **second unlock path**. Define:

- Who are custodians and who may request recovery?
- How is material encrypted/protected?
- Is dual control or threshold approval enforced?
- Which region/account/physical site holds the escrow copy?
- How are audits and tamper-evidence protected?
- What is the schedule for restore rehearsals and material rotation?
- When keys are compromised or tenants offboard, how are escrow copies handled?

An untested escrow copy may fail during an incident; an overly accessible escrow copy becomes a prime target.

### 13.4. KMS Account Recovery and Root Identities

Backup teams must know how to recover KMS access when:

- Admin identities are locked out or the organization loses account admin access.
- Billing/subscription is suspended.
- Regions/control planes experience outages.
- KMS key policies are misconfigured, locking out all valid principals.
- HSM partitions or quorum/operator credentials are lost.
- Vendors/contracts change.

Recovery plans should be stored where neither backup admins nor production admins can alter/delete them unilaterally. Rehearse an **independent recovery path** without relying on the production control plane.

## 14. Rotation and Retention of Backup Keys

Backups outlive everyday application state. Making a new key active for today's backups **does not automatically rekey 5-year-old archives**.

### 14.1. New Backups Use Active KEK; Old Backups Use Exact Historical KEKs

```text
Before rotation:
  backup B1 -> DEK1 -> wrapped by KEK v2
  backup B2 -> DEK2 -> wrapped by KEK v2

Cutover:
  new backup wrapping -> KEK v3
  KEK v2 -> RESTORE_ONLY (if policy permits)

After cutover:
  backup B3 -> DEK3 -> wrapped by KEK v3

Restore:
  B1/B2 -> exact v2
  B3    -> exact v3
```

Never resolve a `current` alias to decrypt legacy backups. Manifests/catalogs must route to exact key versions or provider-native blobs per contract.

### 14.2. KEK Rotation: Rewrap DEK or Re-Encrypt Payload?

| Action | What Changes | When Appropriate |
| --- | --- | --- |
| **KEK rotation + new backups** | New backup DEKs wrapped under new KEK | Starting use of a new key |
| **Rewrap old DEKs** | Wrapped DEKs move from old KEK to new KEK | Old KEK must retire while DEKs/payloads remain safe |
| **Re-encrypt backup payload** | Fresh DEK, fresh ciphertext/tag/nonce | DEK exposed, weak suite, policy mandate |
| **Re-sign manifest** | New signature under new signer/trust | Signing key rollover or signature policy |
| **Retain old key for restore** | Legacy archives remain untouched | Retention/legal hold still depends on them |

Rewrapping **does not** re-protect an already exposed DEK. If an attacker copied a raw DEK, evaluate re-encryption and past data exposure.

### 14.3. Rotation Must Never Break Restore Points

Before rotating or retiring a key:

1. Provision the new KEK and verify IAM.
2. Ensure the restore service can Unwrap under the new version.
3. Create, upload, download, and fully restore a test backup.
4. Cut over backup writers.
5. Keep old KEK in restore-only state per policy.
6. If migrating, batch rewrap/re-encrypt with checkpoints/idempotency.
7. Check all full/incremental/log chains and offsite copies.
8. Destroy only after dependencies, retention, and approvals clear.

### 14.4. Backup Keys Have Different Cryptoperiods Than Production Data Keys

A KEK may stop being allowed to Wrap new data while still needed to Unwrap archives. **Originator-use periods** and **recipient-use periods** must be defined separately. Never destroy a key simply because its window for creating new backups expired.

## 15. Retention, Legal Hold, and Crypto-Erasure

### 15.1. Backup Retention and Key Retention Must Align

If backups must be retained 7 years yet the KEK is deleted after 1 year, archives hold object bytes that cannot be decrypted. Conversely, keeping KEKs indefinitely after backups are deleted leaves orphaned key material with no owner or purpose.

The catalog should record:

- Backup ID, dataset/tenant, backup type, creation time.
- Retention expiry and legal hold state.
- Wrapped DEK/key version dependencies.
- Archive/replica locations.
- Restore verification date.
- Migration status and destruction eligibility.

### 15.2. Crypto-Erasure

Crypto-erasure can render backup ciphertext computationally infeasible to decrypt once **all required key material within scope** is destroyed and no usable plaintext/DEK/key copies remain.

Verify:

- No raw DEKs reside in exports, memory dumps, temp files, or caches.
- KEKs and imported/BYOK/escrow copies are handled.
- Whether wrapped DEKs and ciphertext persist in snapshots/replicas/offsite copies.
- Plaintext exports, search indexes, analytics copies, and downstream systems.
- Legal holds, contractual retention, and audit obligations.
- Provider destruction completion—not merely alias deletion or disabling.

**Deleting an object or destroying a KEK does not prove every copy vanished.** Crypto-erasure must be a conclusion backed by scope and evidence.

### 15.3. Legal Holds Can Block Key Destruction

If a backup is under legal hold, destroying its sole KEK can prevent the organization from fulfilling data preservation/recovery obligations. Require approvals from data owners/legal/compliance before destructive operations; operators must not guess retention periods.

## 16. Java 17: Encrypting Backups with Dedicated DEKs and a Key-Ring KEK

The example below simulates a backup artifact featuring:

- Fresh AES-256 DEK per backup.
- Initial KEK v1, followed by provisioning and activating KEK v2.
- Legacy backups still restore via exact KEK v1 while v1 is in `RESTORE_ONLY`.
- New backups must be wrapped under v2.
- Payload AAD binds tenant, dataset, backup ID, and format.
- Wrap AAD additionally binds exact KEK ID/version.
- Negative tests for cross-tenant access, wrong key version, and tampered ciphertext.

**This is an in-JVM JCA demo**, not a real KMS/HSM integration. KEKs reside on the heap; production requires non-exportable KEKs/provider APIs, IAM, trusted catalogs, immutable storage, manifest signatures, and distributed restore controls.

### 16.1. Source: `BackupEncryptionDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class BackupEncryptionDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int FORMAT_VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final String CONTENT_ALG = "AES-256-GCM";
    private static final String WRAP_ALG = "AES-GCM-DEK-WRAP-DEMO";
    private static final String KEK_ID =
        "backup/prod/tenant-01/billing-kek";

    enum KeyState { ACTIVE, RESTORE_ONLY, REVOKED }

    record KeyRef(String id, String version) {}

    // Identity must come from authentication/authorization layer.
    record Principal(
        String name, String tenantId, Set<String> roles
    ) {}

    // Demo DTO: production must defensive-copy all byte[].
    record BackupEnvelope(
        int formatVersion,
        String tenantId,
        String datasetId,
        String backupId,
        String contentAlgorithm,
        String wrappingAlgorithm,
        KeyRef kekRef,
        byte[] wrapNonce,
        byte[] wrappedDek,
        byte[] payloadNonce,
        byte[] ciphertextAndTag
    ) {}

    static final class KeySlot {
        final KeyRef ref;
        final SecretKey material;
        KeyState state;

        KeySlot(KeyRef ref, SecretKey material, KeyState state) {
            this.ref = ref;
            this.material = material;
            this.state = state;
        }
    }

    static final class BackupKeyRing {
        private final Map<KeyRef, KeySlot> slots = new HashMap<>();
        private KeyRef active;

        synchronized void register(KeyRef ref, SecretKey kek) {
            if (slots.containsKey(ref)) {
                throw new SecurityException("Duplicate KEK reference");
            }
            // New key is staged for restore, not yet active for writes.
            slots.put(ref, new KeySlot(
                ref, kek, KeyState.RESTORE_ONLY
            ));
        }

        synchronized void activate(KeyRef ref) {
            KeySlot next = slots.get(ref);
            if (next == null || next.state == KeyState.REVOKED) {
                throw new SecurityException("KEK not eligible");
            }
            if (active != null) {
                KeySlot old = slots.get(active);
                if (old != null && old.state == KeyState.ACTIVE) {
                    old.state = KeyState.RESTORE_ONLY;
                }
            }
            next.state = KeyState.ACTIVE;
            active = ref;
        }

        synchronized KeySlot forNewBackup() {
            KeySlot slot = slots.get(active);
            if (slot == null || slot.state != KeyState.ACTIVE) {
                throw new SecurityException("No active backup KEK");
            }
            return slot;
        }

        synchronized KeySlot forRestore(KeyRef ref) {
            KeySlot slot = slots.get(ref);
            if (slot == null || slot.state == KeyState.REVOKED) {
                throw new SecurityException("KEK unavailable/revoked");
            }
            return slot;
        }

        synchronized void requireNewWrite(KeyRef ref) {
            KeySlot slot = forNewBackup();
            if (!slot.ref.equals(ref)) {
                throw new SecurityException(
                    "Historical KEK cannot wrap new backup"
                );
            }
        }

        synchronized void revoke(KeyRef ref) {
            KeySlot slot = slots.get(ref);
            if (slot == null) {
                throw new SecurityException("Unknown KEK");
            }
            slot.state = KeyState.REVOKED;
            if (ref.equals(active)) {
                active = null; // Never fall back to an older key.
            }
        }
    }

    static SecretKey newAes256() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        return generator.generateKey();
    }

    static byte[] randomNonce() {
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        return nonce;
    }

    static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    // Stable payload AAD: excludes mutable KEK version.
    static byte[] payloadAad(BackupEnvelope e) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeField(out, "backup-payload/v1");
            out.writeInt(e.formatVersion());
            writeField(out, e.contentAlgorithm());
            writeField(out, e.tenantId());
            writeField(out, e.datasetId());
            writeField(out, e.backupId());
        }
        return buffer.toByteArray();
    }

    // Wrap AAD binds DEK to exact KEK ref/version.
    static byte[] wrapAad(BackupEnvelope e) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeField(out, "backup-dek-wrap/v1");
            out.writeInt(e.formatVersion());
            writeField(out, e.wrappingAlgorithm());
            writeField(out, e.tenantId());
            writeField(out, e.datasetId());
            writeField(out, e.backupId());
            writeField(out, e.kekRef().id());
            writeField(out, e.kekRef().version());
        }
        return buffer.toByteArray();
    }

    static byte[] aead(
        int mode, SecretKey key, byte[] nonce,
        byte[] input, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            mode, key, new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(input);
    }

    static void authorize(
        Principal caller, String tenant, String role
    ) {
        if (caller == null || caller.name() == null
                || caller.name().isBlank()
                || caller.roles() == null
                || !Objects.equals(caller.tenantId(), tenant)
                || !caller.roles().contains(role)) {
            throw new SecurityException("Backup access denied");
        }
    }

    static BackupEnvelope encryptBackup(
        BackupKeyRing keyRing,
        Principal writer,
        String trustedTenant,
        String trustedDataset,
        String trustedBackupId,
        byte[] plaintext
    ) throws Exception {
        authorize(writer, trustedTenant, "backup-writer");
        if (trustedDataset == null || trustedDataset.isBlank()
                || trustedBackupId == null || trustedBackupId.isBlank()
                || plaintext == null) {
            throw new SecurityException("Invalid backup input");
        }

        // Synchronization only simulates cutover inside one JVM.
        synchronized (keyRing) {
            KeySlot kek = keyRing.forNewBackup();
            SecretKey dek = newAes256();
            byte[] rawDek = dek.getEncoded();
            if (rawDek == null || rawDek.length != 32) {
                throw new GeneralSecurityException("Invalid DEK");
            }

            byte[] wrapNonce = randomNonce();
            byte[] payloadNonce = randomNonce();
            BackupEnvelope header = new BackupEnvelope(
                FORMAT_VERSION, trustedTenant, trustedDataset,
                trustedBackupId, CONTENT_ALG, WRAP_ALG,
                kek.ref, wrapNonce, null, payloadNonce, null
            );

            try {
                byte[] wrappedDek = aead(
                    Cipher.ENCRYPT_MODE, kek.material,
                    wrapNonce, rawDek, wrapAad(header)
                );
                byte[] ciphertext = aead(
                    Cipher.ENCRYPT_MODE, dek,
                    payloadNonce, plaintext, payloadAad(header)
                );
                return new BackupEnvelope(
                    FORMAT_VERSION, trustedTenant, trustedDataset,
                    trustedBackupId, CONTENT_ALG, WRAP_ALG,
                    kek.ref, wrapNonce, wrappedDek,
                    payloadNonce, ciphertext
                );
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }
    }

    static byte[] restoreBackup(
        BackupKeyRing keyRing,
        Principal restoreOperator,
        BackupEnvelope e,
        String trustedTenant,
        String trustedDataset,
        String trustedBackupId
    ) throws Exception {
        authorize(restoreOperator, trustedTenant, "backup-restore");
        if (e == null || e.kekRef() == null
                || e.formatVersion() != FORMAT_VERSION
                || !CONTENT_ALG.equals(e.contentAlgorithm())
                || !WRAP_ALG.equals(e.wrappingAlgorithm())
                || !KEK_ID.equals(e.kekRef().id())
                || !Objects.equals(e.tenantId(), trustedTenant)
                || !Objects.equals(e.datasetId(), trustedDataset)
                || !Objects.equals(e.backupId(), trustedBackupId)
                || e.wrapNonce() == null
                || e.wrapNonce().length != NONCE_BYTES
                || e.wrappedDek() == null
                || e.wrappedDek().length < 16
                || e.payloadNonce() == null
                || e.payloadNonce().length != NONCE_BYTES
                || e.ciphertextAndTag() == null
                || e.ciphertextAndTag().length < 16) {
            throw new SecurityException("Invalid backup envelope");
        }

        synchronized (keyRing) {
            KeySlot kek = keyRing.forRestore(e.kekRef());
            byte[] rawDek = aead(
                Cipher.DECRYPT_MODE, kek.material,
                e.wrapNonce(), e.wrappedDek(), wrapAad(e)
            );
            try {
                if (rawDek.length != 32) {
                    throw new GeneralSecurityException("Invalid DEK length");
                }
                SecretKey dek = new SecretKeySpec(rawDek, "AES");
                return aead(
                    Cipher.DECRYPT_MODE, dek,
                    e.payloadNonce(), e.ciphertextAndTag(),
                    payloadAad(e)
                );
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }
    }

    static BackupEnvelope withKekVersion(
        BackupEnvelope e, String version
    ) {
        return new BackupEnvelope(
            e.formatVersion(), e.tenantId(), e.datasetId(),
            e.backupId(), e.contentAlgorithm(), e.wrappingAlgorithm(),
            new KeyRef(e.kekRef().id(), version),
            e.wrapNonce(), e.wrappedDek(),
            e.payloadNonce(), e.ciphertextAndTag()
        );
    }

    public static void main(String[] args) throws Exception {
        BackupKeyRing keyRing = new BackupKeyRing();
        KeyRef v1 = new KeyRef(KEK_ID, "v1");
        KeyRef v2 = new KeyRef(KEK_ID, "v2");

        Principal writer = new Principal(
            "service://backup-writer", "tenant-01",
            Set.of("backup-writer")
        );
        Principal restorer = new Principal(
            "service://restore-service", "tenant-01",
            Set.of("backup-restore")
        );
        Principal otherTenant = new Principal(
            "service://tenant-02-restorer", "tenant-02",
            Set.of("backup-restore")
        );

        keyRing.register(v1, newAes256());
        keyRing.activate(v1);

        byte[] oldPayload = "snapshot=FULL-100;records=500"
            .getBytes(StandardCharsets.UTF_8);
        BackupEnvelope oldBackup = encryptBackup(
            keyRing, writer, "tenant-01",
            "billing-db", "backup-100", oldPayload
        );

        // Provision v2, then switch new backup writes to v2.
        keyRing.register(v2, newAes256());
        keyRing.activate(v2);

        byte[] newPayload = "snapshot=FULL-101;records=520"
            .getBytes(StandardCharsets.UTF_8);
        BackupEnvelope newBackup = encryptBackup(
            keyRing, writer, "tenant-01",
            "billing-db", "backup-101", newPayload
        );

        byte[] restoredOld = restoreBackup(
            keyRing, restorer, oldBackup,
            "tenant-01", "billing-db", "backup-100"
        );
        byte[] restoredNew = restoreBackup(
            keyRing, restorer, newBackup,
            "tenant-01", "billing-db", "backup-101"
        );
        System.out.println(
            "Old backup still restores with v1: "
            + MessageDigest.isEqual(oldPayload, restoredOld)
        );
        System.out.println(
            "New backup uses v2 and restores: "
            + MessageDigest.isEqual(newPayload, restoredNew)
        );

        boolean oldKeyNewWriteDenied = false;
        try {
            keyRing.requireNewWrite(v1);
        } catch (SecurityException expected) {
            oldKeyNewWriteDenied = true;
        }
        System.out.println(
            "Old KEK denied for new backup: " + oldKeyNewWriteDenied
        );

        boolean crossTenantDenied = false;
        try {
            restoreBackup(
                keyRing, otherTenant, newBackup,
                "tenant-01", "billing-db", "backup-101"
            );
        } catch (SecurityException expected) {
            crossTenantDenied = true;
        }
        System.out.println(
            "Cross-tenant restore denied: " + crossTenantDenied
        );

        boolean wrongVersionRejected = false;
        try {
            restoreBackup(
                keyRing, restorer,
                withKekVersion(newBackup, "v1"),
                "tenant-01", "billing-db", "backup-101"
            );
        } catch (AEADBadTagException expected) {
            wrongVersionRejected = true;
        }
        System.out.println(
            "Wrong KEK version rejected: " + wrongVersionRejected
        );

        byte[] changed = newBackup.ciphertextAndTag().clone();
        changed[0] ^= 1;
        BackupEnvelope tampered = new BackupEnvelope(
            newBackup.formatVersion(), newBackup.tenantId(),
            newBackup.datasetId(), newBackup.backupId(),
            newBackup.contentAlgorithm(), newBackup.wrappingAlgorithm(),
            newBackup.kekRef(), newBackup.wrapNonce(),
            newBackup.wrappedDek(), newBackup.payloadNonce(), changed
        );
        boolean tamperRejected = false;
        try {
            restoreBackup(
                keyRing, restorer, tampered,
                "tenant-01", "billing-db", "backup-101"
            );
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        System.out.println(
            "Tampered backup rejected: " + tamperRejected
        );

        Arrays.fill(oldPayload, (byte) 0);
        Arrays.fill(newPayload, (byte) 0);
        Arrays.fill(restoredOld, (byte) 0);
        Arrays.fill(restoredNew, (byte) 0);
        Arrays.fill(changed, (byte) 0);
    }
}
```

### 16.2. Running the Demo

Save the source as `BackupEncryptionDemo.java` and run with JDK 17+:

```bash
javac BackupEncryptionDemo.java
java BackupEncryptionDemo
```

Expected output:

```text
Old backup still restores with v1: true
New backup uses v2 and restores: true
Old KEK denied for new backup: true
Cross-tenant restore denied: true
Wrong KEK version rejected: true
Tampered backup rejected: true
```

### 16.3. Demo Limitations

1. **No real KMS/HSM:** KEKs sit on the Java heap; process compromise exposes material and bypasses the registry.
2. **No file streaming/persistence:** uses byte arrays for small payloads; production backups need streaming/chunked AEAD and atomic storage.
3. **No manifest signature/catalog:** DTO does not prevent replay/rollback of a valid older backup.
4. **No distributed fencing:** `synchronized` locks only one JVM, not ensuring all workers/regions have switched KEKs.
5. **No storage immutability:** code does not enable WORM/object lock or cross-account replication.
6. **No database snapshot consistency:** demo plaintext is assumed to represent a valid snapshot.
7. **Mutable `byte[]`:** production needs defensive copies, size limits, and parser validation.
8. **AES-GCM used for wrapping in demo:** production prefers KMS-native data-key wrapping, AES-KW/KWP, or provider-approved constructions.
9. **Random 96-bit nonces do not guarantee zero collisions:** enforce usage bounds and nonce/DEK strategies per production workload.
10. **`Arrays.fill` does not zeroize every copy:** JVM/providers may copy keys into native memory.
11. **No multi-tenant key registry:** example uses a single tenant to illustrate boundaries.
12. **No full restore authorization workflow:** principals/roles are assumed authenticated; production requires tickets, approvals, target isolation, and auditing.
13. **No compliance validation run:** JCA/AES-256 does not automatically prove FIPS validation or compliance.

## 17. Multi-Region and Disaster Recovery

Backups are often stored in a region different from production to reduce site-loss risk. However, **ciphertext replication does not imply key replication**.

### 17.1. Key Continuity Across Regions

Before enabling cross-region backup, verify:

- Does the KEK resource support provider-managed multi-region/replicas?
- Is the wrapped DEK portable across regions, or bound to an exact regional key resource?
- Does the DR region have required principals/roles and KMS grants?
- Does encryption context/AAD embed region or resource IDs?
- Is BYOK/HSM source material permitted for use in the target region?
- Do quotas, throttling, latency, and service endpoints meet RTO?
- Do legal/data-residency rules restrict copying key material or ciphertext?

Never manually rewrite a KEK ID string in a manifest to point to a same-named resource in another region. Use **replicas, rewrapping, or migrations** supported by provider and architecture.

### 17.2. Separating Failure Domains

A DR design can separate:

- Production account/project.
- Backup storage account/project.
- KMS key administration account/project.
- Security/audit account.
- Offline recovery custody.

Account separation helps only when credentials, administrators, policies, and recovery paths are also separated. If one root identity administers all accounts, a common failure domain remains.

### 17.3. DR Key Access Must Be Rehearsed

Do not wait until a production KMS outage to discover the restore service lacks Unwrap permissions. Run rehearsals:

1. Select real backups and real manifests.
2. Run restore from the DR region/account.
3. Resolve the exact historical KEK/version or provider blob.
4. Unwrap under a DR identity holding time-bound approval.
5. Verify AEAD tags/AAD and snapshot/log sequences.
6. Restore into an isolated target.
7. Measure RTO, data throughput, and KMS throttling.
8. Revoke grants and retain audit evidence.

### 17.4. Do Not Trade Confidentiality for RTO

A raw global KEK copied into every region can speed up restoration yet creates a massive blast radius. Evaluate **non-exportable replicas, authorized rewrapping, recovery accounts, or dual-control escrow** per threat model rather than distributing plaintext keys merely to shave seconds off latency.

## 18. Restore Testing, RPO/RTO, and Recovery Evidence

### 18.1. RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a time interval or transaction sequence.
- **RTO (Recovery Time Objective):** target duration to restore the service/data.

Encryption adds overhead for KMS calls, Unwrap, decryption, signature verification, and data validation. However, **authentication/tag checks must never be skipped to meet RTO**.

### 18.2. Backup Verification Levels

| Level | Check | What It Proves | What It Does Not Yet Prove |
| --- | --- | --- | --- |
| **Job success** | Backup job finishes without errors | Pipeline reported success | Object is readable/restorable |
| **Storage verification** | Object exists, length, checksum/version | Upload appears complete | Keys/AAD/parsers work |
| **Crypto verification** | Unwrap DEK, AEAD tag passes | Keys and ciphertext authenticate | Database/application consistency |
| **Sample restore** | Restore a subset of data | One restore path works | Entire dependency chain |
| **Full restore drill** | Restore full + incrementals/logs | End-to-end recovery workflow | Every failure mode/region verified |
| **Application validation** | Start app, verify invariants | Data usable under scenario | Every business process/DR SLA |

### 18.3. Restore Drill Schedule

Frequency depends on criticality, retention, and system changes. A plan may include:

- Automated crypto verification after upload.
- Periodic sample restores per dataset/tenant.
- Full restore drills on an approved schedule.
- Immediate restore testing after changes to KMS policies, KEK rotation, manifest schemas, or backup software.
- Cross-region/account DR rehearsals.
- Incident-driven restore tests after ransomware or key compromise.

Do not test only recent backups; include **old archives nearing end-of-retention** because they often exercise rarely invoked key versions/parsers.

### 18.4. Restore Evidence

Record at minimum:

- Backup ID, dataset/tenant, snapshot sequence, and region.
- Manifest/signature/catalog validation outcome.
- KEK resource/version and KMS operation reference.
- AEAD/tag verification outcome.
- Restore duration, data volume, and measured RPO/RTO.
- Application/data consistency checks.
- Identities/approvals and temporary grants.
- Findings, failed objects, and remediation owners.

Never place raw keys or sensitive plaintext into evidence. Evidence itself requires integrity, access control, and retention.

## 19. Tenant Isolation and Restore Permissions

In multi-tenant SaaS, backup encryption must ensure **the restore service cannot become a confused deputy**.

### 19.1. Tenant-Aware Key Selection

Safe sequence:

```text
Authenticated restore principal
    -> authorize tenant membership and dataset ownership
    -> resolve trusted backup manifest/catalog
    -> verify tenant + dataset + backup ID
    -> trusted registry resolves exact tenant KEK
    -> KMS Unwrap with authenticated context
    -> AEAD verify with tenant/dataset/backup AAD
    -> restore to approved isolated target
```

Never let clients submit `tenantId`, `kekReference`, or a storage URL and have the backend invoke KMS with those exact parameters without verifying ownership. A key ID is a reference, not a credential.

### 19.2. Key-per-Tenant and DEK-per-Backup

A viable pattern:

- Dedicated KEK per tenant or tenant/data domain.
- Fresh DEK per backup artifact or chunk group.
- AAD binds tenant/dataset/backup ID.
- Restore IAM unwraps only KEKs inside approved scopes.
- Catalog restricts metadata and backup object read permissions.
- Audit logs record upstream caller, tenant, object, and KMS operation.

If using a shared KEK, context/AAD can bind tenants yet **does not create key-material isolation**. Compromising a shared raw KEK or an overly broad broker credential can still impact multiple tenants.

### 19.3. Restoring to Another Tenant Is Migration, Not a Metadata Edit

Moving tenant A's backup to tenant B requires verifying ownership/consent, decrypting/verifying under A's context, creating a fresh envelope with tenant B and fresh AAD, wrapping a DEK/fresh DEK under B's policy, atomically updating the manifest/catalog, and auditing. Merely editing `tenantId` in a manifest breaks authenticated context or opens a cross-tenant path.

### 19.4. Restore Operators Should Not Hold Default Access Across All Tenants

Enforce tickets/approvals, short-lived grants, exact dataset/backup scopes, break-glass logging, and dual approval where needed. An operator allowed to restore all tenants can read sensitive data even if storage admins cannot.

## 20. Backup Compromise and Incident Response

### 20.1. Incident Classification

| Incident | What to Assess | Common Actions to Consider |
| --- | --- | --- |
| **Ciphertext downloaded unauthorized, KEK/DEK unexposed** | KMS access, wrapped DEKs, metadata exposure | Revoke storage credentials, audit KMS usage, assess key scope |
| **Raw DEK exposed** | Backup artifacts/chunks encrypted under that DEK | Re-encrypt if needed, handle copies and data breach |
| **KEK exposed** | Wrapped DEKs, tenant/dataset scope, imported copies | Halt new usage, provision clean KEK, assess DEKs/re-encryption |
| **KMS restore principal compromised** | Successful Unwraps, plaintext DEKs, data reads | Revoke grants/sessions, inspect logs and restore destinations |
| **Backup admin compromised** | Deletions/retention edits, manifest/catalog | Immutable copies, revoke admin, preserve evidence |
| **Manifest/catalog tampered** | Wrong key routing, rollback, snapshot substitution | Restore trusted catalog, signature/hash-chain verification |
| **Pre-ransomware backup** | Data altered prior to snapshot | Locate clean point, malware/data validation |
| **KMS account unavailable** | Key resources, IAM, and recovery identities | Tested DR/escrow/replica path |
| **Key destroyed prematurely** | Copies/replicas/provider recovery state | Assess whether any authorized recovery material remains |

### 20.2. Runbook for Backup Key Compromise

1. **Triage:** identify KEK/DEK/key version, tenant/dataset, time range, principals, and exposure type.
2. **Contain:** revoke credentials/grants or block key operations within scope; halt new backup writes under affected keys.
3. **Preserve evidence:** retain KMS/HSM logs, storage access logs, object versions, manifests/catalogs, and IAM changes.
4. **Determine data exposure:** did attackers obtain ciphertext, wrapped DEKs, raw DEKs, KEKs, or plaintext?
5. **Provision clean keys:** create new KEKs/DEKs via KMS/HSM/CSPRNG and verify reader readiness.
6. **Cut over:** new backups use clean keys; never silently fall back to compromised keys.
7. **Migrate:** rewrap if only the KEK retired and DEKs remain safe; re-encrypt if DEKs were exposed or policy demands.
8. **Verify:** restore full/incremental chains, cross-region copies, and negative access tests.
9. **Review retention:** decide which legacy backups to retain, migrate, or destroy per legal/contract policy.
10. **Communicate and close:** notify appropriate parties, record residual risks and approvals.

### 20.3. If Ransomware Deletes Backups and Disables KMS

Response is not merely key rotation. Use tested immutable/offline/cross-account copies; restore key access via an independent identity/control plane; verify catalog and manifest integrity; restore into a clean environment; audit credentials/secrets inside older snapshots and rotate them post-recovery.

### 20.4. Do Not Rewrap an Exposed DEK and Declare It Safe

If an attacker holds a raw DEK and ciphertext, wrapping that same DEK under a new KEK **does not stop the attacker from decrypting copied backups**. Re-encrypting with a fresh DEK protects currently stored copies, yet cannot recall ciphertext/plaintext already exfiltrated. Incident reports must explicitly state retroactive limitations.

## 21. Policy-as-Code for Backup Encryption

The YAML example below describes **business policy intent**, not directly runnable configuration for every KMS/storage provider:

```yaml
policyId: backup-encryption-v2
environment: production
defaultDecision: DENY
scope:
  tenantId: tenant-01
  datasetId: billing-db
  purpose: backup-dek-wrapping
encryption:
  contentAlgorithm: AES-256-GCM
  dekScope: per-backup-artifact
  keySource: approved-kms
  activeKekReference: backup/prod/tenant-01/billing-kek
  requireFreshDek: true
  requireAuthenticatedAad: true
  aadFields:
    - tenantId
    - datasetId
    - backupId
    - formatVersion
  wrappingContextFields:
    - tenantId
    - datasetId
    - backupId
    - purpose
storage:
  requireTls: true
  requireImmutableRetention: true
  requireCrossAccountCopy: true
  plaintextUploadAllowed: false
restore:
  requireApprovedOperator: true
  requireTrustedManifest: true
  requireExactKeyVersion: true
  requireAeadVerification: true
  requireIsolatedStaging: true
  defaultFallback: DENY
keyLifecycle:
  oldKeyRestoreAllowed: true
  newBackupWithOldKey: false
  destroyRequiresDependencyCheck: true
  destroyRequiresDualApproval: true
audit:
  include:
    - principal
    - tenantId
    - datasetId
    - backupId
    - keyReference
    - keyVersion
    - operation
    - providerOperationRef
    - restoreResult
  exclude:
    - rawDek
    - rawKek
    - plaintext
    - credentials
```

### 21.1. Declared, Configured, and Observed

| Layer | Question | Evidence |
| --- | --- | --- |
| **Declared** | Does policy mandate client-side encryption/dedicated KEKs? | Approved policy/version |
| **Configured** | Are KMS IAM, storage locks, TLS, and catalog actually enforced? | Provider config, grants, object retention |
| **Observed** | Do new backups use the exact KEK and do restores verify tags? | KMS logs, manifests, restore evidence |
| **Recoverable** | Can restoration succeed when production/primary KMS is unavailable? | DR drills, replica/escrow rehearsals |
| **Residual** | Do plaintext/DEK copies or old key dependencies persist? | Inventory, forensic/retention reviews |

A YAML file stating `requireImmutableRetention: true` does not turn on Object Lock by itself; automation and tests must enforce it.

## 22. Auditing and Monitoring

### 22.1. Backup Creation Event

```yaml
event: backup.encryption.completed
eventTime: "2026-11-28T01:00:00Z"
requestId: backup-job-1042
principal: principal://prod/backup/billing-writer
tenantId: tenant-01
datasetId: billing-db
backupId: backup-2026-11-28T010000Z
backupType: FULL
contentAlgorithm: AES-256-GCM
keyReference: backup/prod/tenant-01/billing-kek
keyVersion: v3
providerOperationRef: kms-op-1042
ciphertextObjectVersion: storage-version-81
immutableRetentionApplied: true
manifestVerified: true
result: success
rawKeyMaterialLogged: false
```

### 22.2. Restore Event

```yaml
event: backup.restore.completed
eventTime: "2026-11-28T03:15:00Z"
restoreRequestId: restore-req-204
operator: principal://prod/dr/restore-operator
approvalRef: dr-ticket-204
tenantId: tenant-01
datasetId: billing-db
backupId: backup-2026-11-28T010000Z
keyReference: backup/prod/tenant-01/billing-kek
keyVersion: v3
kmsOperationRef: kms-unwrap-204
manifestSignatureVerified: true
aeadTagVerified: true
snapshotChainVerified: true
target: isolated-staging-cluster
result: success
rawKeyMaterialLogged: false
```

These are illustrative schemas; avoid logging plaintext, raw DEKs/KEKs, access tokens, private keys, or unnecessary personal data. Tenant/object/key IDs can also be sensitive, so restrict log viewers and retention.

### 22.3. Metrics and Alerts

| Signal | What It May Indicate |
| --- | --- |
| Backup job succeeded yet manifest/catalog commit missing | Incomplete backup or interrupted pipeline |
| Wrapped DEK key version differs from active policy | Stale writer or key selection bug |
| Sudden spike in KMS Unwrap calls | Anomalous restoration or credential abuse |
| One principal restoring multiple tenants | Privilege abuse or mis-scoped automation |
| Backup object deleted/retention altered | Ransomware/admin compromise |
| KMS key disabled/destroyed outside change window | Control-plane compromise |
| AEAD tag/signature failure | Corruption, tampering, wrong key/AAD |
| Snapshot/WAL sequence gap | Incomplete backup chain |
| Restore drill exceeds RTO | Capacity, KMS quota, or workflow issue |
| Old KEK uncalled recently yet archives still depend on it | Inventory/monitoring gap |
| Unusual spike in plaintext temp files | Cleanup/staging issue |
| Cross-region restore fails Unwrap | Key replica/IAM/region mismatch |

### 22.4. Cross-Checking Multiple Sources

To prove backups are encrypted and restorable, correlate:

- Backup job outcomes.
- KMS GenerateDataKey/Wrap/Unwrap audits.
- Trusted manifests/catalogs.
- Storage object versions, retention locks, and replication state.
- AEAD/signature verification results.
- Restore drills and application consistency evidence.

Never rely on a single `backup_success_total` metric to claim backups are recoverable.

## 23. Case Study: Ransomware Targeting the Backup Repository

### 23.1. Scenario

An enterprise runs its production database, backup object storage, and KMS inside the same cloud account. The backup writer holds object write/delete permissions; an automation principal can alter retention; KMS admin and backup admin share a single administrator identity. An attacker compromises that credential.

The attacker:

1. Encrypts production data.
2. Deletes all deletable backup objects.
3. Shortens retention or deletes the catalog.
4. Disables/destroys KEKs if policy permits.
5. Deletes logs inside the same account.

### 23.2. Why Encrypting Backups Alone Is Not Enough

Ciphertext preserves confidentiality yet **does not protect availability**. Attackers do not need to decrypt backups; they need only destroy objects, manifests, or key access so the organization cannot restore.

### 23.3. Improved Design

- Separate backup storage, KMS administration, and production identities into distinct failure domains.
- Enforce immutable/WORM retention requiring independent approvals.
- Deny backup writers permissions to delete, destroy keys, or shorten retention.
- Deny KMS admins permission to delete the backup repository.
- Ship audit logs to a separate account/security plane.
- Maintain tested offline or cross-account copies, catalogs, and recovery paths.
- Alert on bulk deletions, retention changes, KMS disables, and grant escalations.
- Include old backups, key continuity, and clean-room recovery in restore drills.

### 23.4. Lesson

**Backup encryption protects confidentiality; immutable copies and independent key recovery protect recoverability.** Both are essential for ransomware resilience.

## 24. Case Study: Losing KMS Access After an Organizational Account Change

### 24.1. Scenario

A company migrates cloud accounts/tenants or terminates a provider contract. Backup ciphertext was copied into a new archive, yet the KEK remained in the old account; the old account's root admin is no longer active. Manifests retain key IDs and wrapped DEKs, yet the restore service has no Unwrap path.

### 24.2. Root Causes

- Backup project stored only ciphertext, lacking key owner/account/region inventory.
- KMS account recovery depended on a single individual administrator.
- BYOK source material or HSM backups lacked custody records.
- No restore rehearsal ran after changing accounts/providers.
- The team mistook copying backup objects for portability.

### 24.3. Prevention

1. Record key resource owner, account/project, region, provider, version, and contract.
2. Define how to replicate/re-wrap/migrate keys using provider-supported processes.
3. Maintain dual-control recovery identities and account recovery procedures.
4. Test restoration from the destination account before closing the old account.
5. Retain old KMS/key access until all backup dependencies are migrated/retired.
6. Obtain security/data owner and legal/compliance sign-off before destruction.
7. Never store raw KEKs beside backups as a workaround.

### 24.4. Lesson

**Backup portability requires ciphertext, manifests, parsers, and key portability/recovery together.** A key ID cannot regenerate key material once an account or provider is gone.

## 25. Common Misconceptions and Anti-Patterns

| Misconception/Anti-Pattern | Reality |
| --- | --- |
| "Storage SSE suffices for every threat model." | Storage services can decrypt for authorized principals; client-side encryption may be needed. |
| "TLS is backup encryption." | TLS protects data in transit, not stored objects. |
| "Encrypted backups need no immutable storage." | Encryption does not block deletion/retention tampering. |
| "Immutable backups mean KEKs need no protection." | Destroying/disabling keys renders ciphertext unrestorable. |
| "One global KEK is simpler so it is always better." | Blast radius, tenant isolation, and destruction scope may become excessive. |
| "Distinct KEK names prove distinct key material." | Aliases/imports/derivations may share underlying material or roots. |
| "One DEK across all backups reduces KMS calls." | DEK compromise exposes the entire repository and complicates revocation. |
| "Having a wrapped DEK equals having backup recovery." | Exact KEK, manifest, AAD, IAM, parser, and restore tooling are all required. |
| "Repointing `current` alias switches old backups to the new key." | Old backups require exact historical keys or genuine rewrapping. |
| "Destroying the KEK erases all plaintext." | DEKs/caches/exports/plaintext copies may still exist. |
| "Rewrapping an exposed DEK makes past data safe." | Attackers holding the raw DEK can still decrypt exfiltrated ciphertext. |
| "Backup job exit 0 proves restorability." | Requires AEAD verification and end-to-end restore drills. |
| "Unkeyed checksums replace AEAD." | Plain hashes detect accidental corruption yet do not authenticate origin if attackers swap hashes. |
| "AEAD tags prove a snapshot is the newest." | Requires trusted catalogs/sequences to block replay/rollback. |
| "Per-chunk GCM tags prevent truncation." | Manifests must authenticate counts/sequences/terminal markers. |
| "Random 96-bit nonces can never collide." | Collision probability exists; use usage bounds and nonce strategies. |
| "Manifest `tenantId`/`keyVersion` can just be edited." | Breaks AAD/wrap authentication; metadata must remain bound. |
| "Restore can skip AEAD tags on huge files." | Never consume plaintext when authentication fails. |
| "Restoring directly to production is fastest." | Backups may harbor malware, old credentials, or pre-snapshot tampering. |
| "Key escrow always makes DR safer." | Escrow creates new unlock paths and enlarges attack surface. |
| "BYOK means SaaS providers cannot read data." | If SaaS can invoke Unwrap, it may still obtain DEKs/plaintext under its model. |
| "Sharing KMS admin and backup admin rights is convenient." | One compromised credential destroys both keys and backups. |
| "No recent Unwrap calls means zero dependencies remain." | Archived/offline backups may need keys years later. |
| "Disabling and destroying keys are identical." | Disabling may be reversible; destruction can permanently remove recoverability. |
| "Cross-region backups automatically have keys there." | Ciphertext replication and KMS key replication are separate operations. |
| "Crypto-erasure means deleting the object." | Must address all keys/DEKs/plaintext copies and dependencies in scope. |
| "KMS audits see every DEK usage." | DEKs can be used locally after KMS returns plaintext. |
| "Old backup keys must always be kept forever." | Retention/legal policies and destruction eligibility must be explicitly defined. |

## 26. Backup Encryption Test Matrix

| Category | Scenario | Expected Result |
| --- | --- | --- |
| **Key generation** | Create new backup artifact | Fresh DEK, entropy/algorithm per policy |
| **Key wrapping** | Wrap DEK with valid tenant/dataset/backup context | KMS/broker allows within scope |
| **Key selection** | Stale alias/key version | Writer blocked from encrypting new backups with inactive key |
| **Payload AEAD** | Encrypt then restore with identical AAD | Plaintext accurately restored |
| **Ciphertext tampering** | Flip one byte of ciphertext/tag | AEAD authentication fails |
| **AAD tampering** | Alter tenant/dataset/backup ID | Authentication fails |
| **Wrapped DEK tampering** | Alter wrapped DEK/context/key version | Unwrap/authentication fails |
| **Wrong tenant** | Tenant A restores backup B | Denied prior to KMS or before returning plaintext |
| **Wrong dataset** | Billing manifest used for identity DB | Denied/context fails |
| **Wrong key** | Resolve key outside trusted registry | Denied; never brute-force keys |
| **Old key rotation** | New backup after cutover | Uses newly active KEK |
| **Legacy restore** | Old backup under KEK v1 | Restores with exact v1 if policy permits |
| **Revoked key** | Key revoked | Normal restore denied; separate recovery path |
| **KMS outage** | GenerateDataKey/Unwrap unavailable | Fail closed, no hardcoded fallback |
| **Manifest signature** | Alter metadata/manifest | Signature/catalog verification fails |
| **Rollback** | Replay older valid manifest | Trusted sequence/catalog detects it |
| **Chunk order** | Swap chunk positions | Chunk AAD/manifest verification fails |
| **Truncation** | Drop final chunk | Count/terminal marker verification fails |
| **Duplicate chunk** | Duplicate chunk ID/index | Parser/catalog rejects |
| **Nonce policy** | Retries or multiple workers | Zero nonce reuse under the same key |
| **Incremental chain** | Missing base full or WAL segment | Restore preflight detects dependency gap |
| **Snapshot consistency** | Backup taken mid-transaction | DB/application validation detects inconsistency |
| **Immutable retention** | Backup writer attempts delete/shorten lock | Provider denies and alerts |
| **Cross-account copy** | Restore from backup account | Exact key/region/IAM path works |
| **Cross-region DR** | Missing KMS replica/permissions | Readiness gate detects before failover |
| **KMS admin abuse** | Disable/destroy outside change window | Alerts, approval controls trigger |
| **Backup admin abuse** | Delete catalog/object versions | Immutable/offline copies recover |
| **Plaintext staging** | Temp files left after job | Cleanup/access control finding |
| **Raw DEK logging** | Debug log contains data-key response | Redaction/blocking test catches it |
| **Restore authorization** | Operator lacks approval | Denied prior to Unwrap |
| **Isolated restore** | Backup contains old credentials/malware | Staging scan catches; no automatic promotion |
| **Retention/legal hold** | Destroy key with active dependencies | Destruction preflight denies |
| **Crypto-erasure** | KMS key destroyed yet BYOK copy remains | Does not report erasure complete |
| **Restore drill** | Full + incremental + log chain | RPO/RTO, data integrity, and application checks pass |
| **Key loss** | Account owner/KMS unavailable | Recovery/escrow/replica rehearsal passes |
| **Auditing** | Missing KMS operation reference | Evidence coverage finding |
| **Noisy neighbor** | One tenant spikes backups/KMS calls | Quota isolation and SLA controls hold |

## 27. Production Checklist: Backup Encryption

1. **Data scope:** inventoried databases, volumes, objects, exports, WAL/binlogs, snapshots, logs, and third-party copies?
2. **Classification:** do backups contain PII, credentials, tokens, secrets, financial, or legal records?
3. **Threat model:** defending against storage operators, cloud admins, backup operators, or attackers compromising production?
4. **Encryption boundary:** justified selection among TLS, volume, database-native, SSE, or client-side envelope?
5. **Key hierarchy:** root of trust, KEK, DEK, manifest signer, and trust store separated by purpose?
6. **DEK granularity:** per backup/snapshot/chunk/object matched to blast radius, throughput, and restore dependencies?
7. **Key generation:** DEKs/KEKs generated via CSPRNG/KMS/HSM, never UUIDs/timestamps/tenant IDs?
8. **KEK custody:** non-exportability, account/region, owner, and recovery path explicitly defined?
9. **Tenant isolation:** do key resources/contexts/IAM block cross-tenant restores?
10. **Algorithm:** AEAD/wrapping suites approved, versioned, and allowlisted?
11. **Nonce:** zero AES-GCM nonce reuse under the same key; usage limits and multi-worker strategy defined?
12. **AAD:** binds tenant/dataset/backup ID/format/chunk using canonical encoding?
13. **Wrap context:** KMS context binds exact tenant/dataset/backup/purpose without leaking secrets/excess PII?
14. **Manifest:** records backup type, sequence, key ref/version, wrapped DEK, nonce/tag, schema, and dependencies?
15. **Manifest authenticity:** signature/hash chain/trusted catalog prevents tampering/replay/rollback?
16. **Snapshot consistency:** DB checkpoints/WAL/application hooks guarantee transaction consistency?
17. **Streaming:** large backups use reviewed chunked AEAD/libraries preventing reordering/truncation?
18. **Temporary plaintext:** staging volumes, memory, heap dumps, temp files, and logs controlled?
19. **Transport/storage:** TLS, private endpoints, storage ACLs, encryption-at-rest, and replication follow policy?
20. **Immutability:** retention locks/WORM enforced across objects, manifests, versions, and catalogs?
21. **Separation of duties:** writer, restorer, storage admin, KMS admin, retention approver, and auditor roles separated?
22. **IAM:** writer holds only GenerateDataKey/Wrap; restorer holds scoped Unwrap; destroy requires dual approval?
23. **KMS audit:** correlates backup jobs, tenants, objects, actual key refs, and provider operations?
24. **Key recovery:** recovery procedures documented for KMS accounts, regions, HSM partitions, BYOK/escrow, and root identities?
25. **Rotation:** new backups use active KEK; old archives retain exact historical keys for restoration?
26. **Rewrap:** wrapped DEKs migratable without altering payloads thanks to stable AAD?
27. **Re-encryption:** workflow exists to replace DEKs upon raw DEK compromise or algorithm/policy mandates?
28. **Retention:** key lifetimes match backup retention, archives, and legal holds?
29. **Crypto-erasure:** raw DEK/KEK copies, plaintext exports, BYOK/escrow, and replicas inventoried?
30. **Multi-region:** ciphertext, key resources, IAM, catalogs, AAD, and restore tooling all ready?
31. **DR identity:** restore operators use short-lived/time-bound grants and approvals?
32. **Restore staging:** data restored in isolated environments, scanned for secrets/malware, and validated?
33. **RPO/RTO:** measured end-to-end, including KMS latency/quotas, decryption, and application recovery?
34. **Restore drills:** cover full/incremental/log chains, old key versions, and cross-region tests?
35. **Incident response:** runbooks exist for DEK leaks, KEK leaks, KMS grant abuse, ransomware, and lost keys?
36. **Monitoring:** alerts on bulk deletions, retention changes, KMS disables, Unwrap spikes, tag failures, and dependency gaps?
37. **Customer-managed keys:** contracts clarify disable/revoke behavior, caching, recovery, and data availability?
38. **Ownership:** clear owners for backups, key policies, restore testing, rotation, retention, and destruction?
39. **Evidence:** manifests, provider operation IDs, immutable logs, and restore verification records preserved?
40. **Destruction:** executed only after dependency/legal/backup copy reviews, approvals, and provider completion evidence?

## 28. Self-Check Questions

**1. Is SSE-KMS identical to client-side encryption?** No. SSE encrypts/decrypts inside the storage service per provider permissions; client-side encryption encrypts prior to upload and can keep KEKs inside customer domains.

**2. Why should each backup artifact have its own DEK?** To bound blast radius if one DEK is exposed, manage nonces/rotation/crypto-erasure per artifact, and prevent a single key from unlocking the entire repository.

**3. When rotating a KEK, must every backup payload be re-encrypted?** Not necessarily. DEKs can be rewrapped if payload AAD does not bind mutable KEK metadata and wrapping contexts remain authenticated. If a DEK was exposed, rewrapping is insufficient.

**4. Why do manifests need signatures or a trusted catalog?** AEAD authenticates payloads/context yet does not prove a backup is the latest snapshot or stop replay of valid older manifests.

**5. If backup objects are already immutable, why still protect KMS?** Attackers can disable/destroy keys or revoke restore permissions, rendering ciphertext unrecoverable.

**6. Can a KEK be deleted once backups pass retention?** Only after verifying all replicas, snapshots, legal holds, exported copies, raw DEKs, and recovery dependencies within scope.

**7. Does successfully restoring one file prove DR readiness?** No. Full/incremental/log chains, snapshot consistency, application invariants, RPO/RTO, and isolated recovery must all be verified.

**8. Why must old backups be restore-tested?** Old archives may rely on rarely exercised key versions, AAD schemas, parsers, or provider resources that may have changed.

## 29. Conclusion

**Backup encryption** is an integral part of key management and disaster recovery—not merely toggling an encryption checkbox on storage. A sound design uses **fresh DEKs per backup artifact**, wraps DEKs under **KEKs protected in KMS/HSM**, binds tenant/dataset/backup identity with **AAD and authenticated manifests**, and stores ciphertext under IAM, immutable retention, and independent copies.

Recoverability requires preserving exact **key references/versions, wrapped DEKs, manifests/parsers, KMS identities, regional/account access, and dependency chains** throughout retention. When rotating KEKs, new backups shift to the active key; legacy backups continue needing exact historical keys or genuine rewrap/re-encryption workflows. When a raw DEK is exposed, rewrapping does not restore secrecy for data encrypted under that DEK. When ransomware wipes storage or KMS, immutable copies and an independent recovery control plane enable recovery.

Validate backups through **end-to-end restore drills**, never job statuses or object existence alone. Declare recoverability only when manifests, keys, AEAD authentication, snapshot/log chains, and applications all function inside a controlled recovery environment. **Ciphertext without keys is unreadable data; keys without proper backups make recovery meaningless.**
