# Including Schema, Configuration, Permissions, and Encryption Keys in the Protection Plan

An enterprise stores orders in MongoDB, events in Cassandra, cache in Redis, and several business tables in DynamoDB. The operations team schedules nightly snapshots that succeed every night, stores multiple copies in another region, and feels confident that **the data is protected**. One day, a mistaken operation corrupts the primary cluster. The team stands up a new environment and restores the snapshots, yet the application still fails to work:

- MongoDB data is intact, yet **unique indexes, validators, and read/write configurations** were not recreated properly; the app writes duplicate data.
- Cassandra tables are recreated with **different replication strategies and datacenter names**, breaking the consistency levels the app relies on.
- Redis restores keys, yet **ACLs, TLS, and cluster topology** are missing, so Java services cannot connect.
- The new service's IAM lacks permission to read backups or decrypt with the **old KMS key**.
- An encryption key that protected older backups was destroyed after a key rotation; the backup files still exist, yet cannot be decrypted.
- CDC consumers lack compatible checkpoints, leaving projections and search indexes missing data even though the primary database recovered.

**Having copies of bytes does not mean having the ability to recover the service.** You must protect everything the data depends on so it can be decrypted, interpreted accurately, accessed under proper permissions, placed in the right topology, and returned to a consistent business state.

This lesson belongs to the **Backup and Recovery** chapter of the **NoSQL Database** module. We will build a protection plan covering **data, schemas, configurations, identities/permissions, encryption keys, backup metadata, and downstream dependencies**. The material applies to both self-managed NoSQL and managed services, with examples from MongoDB, Cassandra, Redis, DynamoDB, and CouchDB.

> **Core verification question:** If the entire primary cluster is lost, can operators stand up a new trusted environment, read the backups, recreate schemas/topology, grant proper permissions, decrypt the data, and return the application to SLO within committed RTO/RPO?

Illustrative times and configurations in this lesson are **not default policies or commitments of any service**. Verify version guides, service limits, security policies, and applicable laws/contracts for your live environment.

## 1. Difference Between "Data Backup" and "Recoverability Protection"

**Data backup** answers the question: "Do we have copies of records, files, snapshots, or logs?"

**Recoverability protection** must also answer:

1. Do we have all **schemas, indexes, validators, constraints, views, and metadata** needed to interpret the data?
2. Do we have the right **system configurations, replication, consistency, durability, storage, and topology**?
3. Can we recreate **users, roles, IAM/ACLs, service identities, and network trust**?
4. Do we still have **decryption keys, key references, KMS/HSM access, and required secret rotation history**?
5. Do we have **snapshot/log chains, checkpoints, manifests, checksums, and source versions**?
6. Do we have compatible **application/driver versions and migration history**?
7. Can we recover **streams, projections, indexes, and dependent services**?
8. Can we **validate** data post-restore and meet RPO/RTO?

A green "backup job" status proves none of those downstream steps.

## 2. Minimum Components of a Protection Package

| Component | Examples | If Missing at Restore |
|---|---|---|
| Data | Snapshots, collection dumps, SSTables, RDB/AOF | No business state |
| Recovery logs | WAL, oplog, commit log, PITR chain | May breach RPO or fail replay |
| Schema | Collections/validators, keyspaces/tables, data types | Cannot read/write in the right format |
| Indexes/views | Unique/TTL/compound indexes, materialized views | Slow queries or logic violations |
| Configuration | RF, consistency, caches, retention, cluster settings | Semantics shift |
| Topology | Shards, slots, token ranges, AZ/DC placement | Missing replicas, skewed distribution |
| Identities | Roles, IAM policies, ACLs, certificates | Access denied or overly broad privileges |
| Encryption keys | KMS/HSM key dependencies, key versions, wrapped DEKs | Backups exist yet cannot decrypt |
| Secrets | Database credentials, service certificates, references | Application cannot connect |
| Manifest | Version, hash, snapshot time, source scope | Unknown what the copy contains |
| Dependencies | CDC offsets, outbox, search projections, app configs | Desynchronized state |
| Runbooks | Restore order, owners, stop conditions | Ad-hoc recovery, missed RTO |

These components **do not need to live in a single file**. In practice, dedicated systems should manage them—source-controlled infrastructure-as-code, secret managers, identity providers, KMS, and backup catalogs. However, the recovery plan must **explicitly specify where each is found, how it is protected, and in what order it is restored**.

## 3. Recovery Dependency Graph

~~~mermaid
flowchart TD
    ID["Recovery identity / break-glass access"] --> KMS["KMS/HSM and decryption keys"]
    ID --> STORE["Backup storage and catalog"]
    KMS --> DECRYPT["Decrypt snapshots/logs"]
    STORE --> DECRYPT
    IAC["IaC, topology, network, version"] --> CLUSTER["Provision NoSQL cluster"]
    SECRETS["Secret manager / certificates"] --> CLUSTER
    DECRYPT --> RESTORE["Restore data + log chain"]
    CLUSTER --> RESTORE
    SCHEMA["Schema / validator / index definitions"] --> RESTORE
    RESTORE --> VALID["Verify correctness and RPO"]
    POLICY["IAM/ACL roles and service bindings"] --> APP["Application and drivers"]
    VALID --> APP
    APP --> REPLAY["CDC/outbox/search/index catch-up"]
    REPLAY --> SLO["Meet SLO and confirm RTO"]
~~~

This is a **dependency graph**, not a rigid universal sequence. For instance, Cassandra schemas typically must exist before loading SSTable data; a logical restore mechanism may carry metadata in its own format. Every engine needs a **verified restore sequence**.

## 4. Two Concepts: Recovery Artifact vs. Recovery Dependency

A **recovery artifact** is something you restore or use to recreate part of state:
- Snapshots, dumps, WAL/oplog archives.
- DDL/schema definitions.
- Configuration/IaC revisions.
- Audit manifests, checksums, runbooks.

A **recovery dependency** is something that must function for an artifact to be usable:
- An identity permitted to call KMS.
- The appropriate encryption key version.
- The backup bucket/object store.
- Control plane/IAM.
- Network/DNS/TLS.
- Compatible database binaries/drivers.
- Required product licenses or modules.

A dependency might **never export into a conventional backup file**. For example, a key inside an HSM cannot have raw key material exported; instead of copying keys, the plan must protect **the existence, redundancy, permissions, and usability of that key during recovery**.

## 5. Schema-Flexible NoSQL Does Not Mean Schema-Free

A document store may allow two documents with different structures, yet applications still depend on:
- Field names and types.
- Required-field/validation rules.
- Nested structures and serialization formats.
- Unique, compound, TTL, or text indexes.
- Collation and sorting semantics.
- Shard/partition keys.
- Application-side invariants.

A wide-column store like Cassandra has explicit keyspace/table/type definitions. Redis commonly leaves applications to manage value formats, TTLs, and key conventions. DynamoDB has key schemas, index definitions, and runtime data contracts. CouchDB has design documents and security/config metadata.

**The schema to protect is the entire contract for interpreting and accessing data**, not merely a relational DDL file.

## 6. Technical Schema vs. Business Schema

Example document:

~~~json
{
  "_id": "order-101",
  "schemaVersion": 3,
  "tenantId": "tenant-7",
  "items": [{"sku": "item-1", "quantity": 2}],
  "totalMinorUnits": 125000,
  "status": "PAID"
}
~~~

The technical layer may enforce only unique `_id`; the application layer may require:
- Non-negative `totalMinorUnits`.
- `status` following a state machine.
- Non-empty `items`.
- Mandatory, immutable `tenantId`.
- `schemaVersion` compatible with the current serializer.

After restore, the database may accept documents while a newer app **cannot decode `schemaVersion` 1 data** if a converter was removed. Thus schema protection also covers **migration history and application decoder compatibility**.

## 7. Protecting Index Definitions

A records-only restore may omit:

~~~javascript
// Illustrative MongoDB index structure example
db.orders.createIndex(
  { tenantId: 1, externalOrderId: 1 },
  { unique: true, name: "tenant_external_unique" }
);
db.orders.createIndex(
  { tenantId: 1, createdAt: -1 },
  { name: "tenant_createdAt" }
);
~~~

Without the unique index, the app can create duplicate `externalOrderId` values within a tenant. Without query indexes, an API running at 30 ms p99 degrades into huge scans and timeouts. Without a TTL index, data is not cleaned up per policy; with a misconfigured TTL index, data can be deleted prematurely.

**Indexes are part of accurate recovery**, not merely performance tuning.

Never run commands directly on production from examples. Plans must verify index types, options, collations, partial filters, and engine version compatibility.

## 8. Protecting Validators, Constraints, and Policies

Rules can reside in:
- Database collection validators.
- Application code.
- Search mappings/index templates.
- ORM/serializer schemas.
- Infrastructure configurations.
- Authorization policies.
- TTL/retention settings.

Restoring data before restoring matching rules can:
- Admit invalid new data.
- Block writes due to an overly new validator.
- Fail index builds due to duplicates.
- Mistakenly delete records via wrong TTLs.
- Leak cross-tenant reads due to missing policies.

The plan must specify **which rules restore first, when writes are enabled, and how schema versions align**.

## 9. Version Compatibility During Restore

Versions to track:
- Database server/edition/feature compatibility.
- Storage formats and backup tool formats.
- Driver/SDK versions.
- Application schema versions.
- Serialization/codec versions.
- Index option/feature versions.
- KMS integration/encryption formats.
- CDC connector versions.

For instance, a snapshot from a newer version may not restore directly onto an older binary. A new field may not be understood by older code. An index feature exclusive to the target version complicates rollbacks.

**Never equate "backup is stored" with "any version can read the backup."** Always check the restore target matrix against your exact engine and version.

## 10. Migration Scripts Must Be Managed as Recovery Components

A migration manifest:

~~~text
M001-create-orders-collection
M002-add-tenant-externalOrderId-unique-index
M003-introduce-totalMinorUnits
M004-backfill-currency
M005-change-order-status-format
~~~

Record:
- Migration contents.
- Version/checksum.
- Execution order.
- Pre/post conditions.
- Idempotency properties.
- Mapping/conversion logic.
- Old/new compatibility.
- Reconciliation data.
- Rollback or rollforward paths.
- Approvers and deployment artifacts.

Never recreate the final state by "blindly running every migration" if the snapshot already sits at version M004. You need **version markers and a plan to restore to the right milestone**.

## 11. Schema at Backup Time vs. Schema at Restore Time

Suppose:

~~~text
10:00 Snapshot data at schema v3.
10:30 Deploy app expecting schema v4.
11:00 Partial migration v3 -> v4.
11:15 Incident; need to restore to 10:00.
~~~

If you restore v3 yet launch app v4 immediately:
- New fields may be misread.
- v4 business invariants may fail.
- Cleanup logic may drop v3 data.
- New indexes do not exist.
- Consumers receive unexpected event formats.

The restore plan must specify **which app/driver and schema versions pair with the recovery point**. A controlled forward migration after restore may be required, preserving source versions, idempotency, and reconciliation.

## 12. Cluster Configuration Affects Data Semantics

Do not record only hostnames. Critical settings include:
- Replication factor and placement.
- Read/write consistency settings.
- Durability/acknowledgment modes.
- Shard keys/partition strategies.
- Cache/memory limits.
- Compaction/flush/retention policies.
- TTL settings.
- Snapshot/log retention.
- Query/transaction timeouts.
- Authentication/TLS settings.
- Index/stream/CDC settings.
- Network ACLs and endpoints.
- Backup schedules.
- Monitoring/audit configurations.

If you restore only records, a new cluster can **return unexpected results** because read preferences or consistency settings changed—even while app endpoints return HTTP 200.

## 13. Separating Version-Controlled Configs from Secrets

**Appropriate for Git/IaC:**
- Cluster topology and instance classes.
- Database/server config templates.
- Replica placement.
- Schema/index/migration code.
- IAM policy definitions (without credentials).
- Backup lifecycle policies.
- Alarm/monitoring configs.

**Never place plaintext in Git/runbooks:**
- DB passwords.
- TLS private keys.
- API tokens.
- KMS raw key material.
- Secret recovery phrases.
- Encrypted blobs if they carry sensitive classification without policy controls.

Instead store **references, version identifiers, and authorization procedures** via secret managers/KMS/HSMs. A config backup containing `password=...` in plaintext can create a worse security incident than data loss.

## 14. Infrastructure as Code Is a Recovery Blueprint

IaC can recreate:
- VPCs/subnets/firewalls/security groups.
- Node/cluster definitions.
- Volumes/object buckets.
- Replication topology.
- IAM roles and policy bindings.
- Backup jobs and alerts.
- Secret references.
- KMS key aliases/policies per supported model.

Benefits:
- Version/commit hashes.
- Reviews and approvals.
- Drift comparison between production and desired state.
- Repeatable DR environment provisioning.

Yet IaC **is not a backup of data or keys**, and it may depend on a Git server, CI identity, or state backend unavailable during a disaster. DR plans need an independent **bootstrap path**.

## 15. Recovery Bootstrap and Dependency Loops

A common dependency loop:

~~~text
Building the cluster requires running CI.
Running CI requires reading secrets from the secret manager.
Fetching secrets requires logging in through the IdP.
IdP/secret manager depend on infrastructure in the failed region.
~~~

Without designing bootstrap:
- Snapshots exist without permission to download them.
- IaC exists without runners/credentials.
- Keys exist yet operators cannot call KMS.
- Backup catalog exists yet cannot be read when the production account is locked.

Establish **break-glass procedures**, independent recovery principals, and tested secure access docs. Never store plaintext passwords in a README to break dependency loops.

## 16. Identities and Permissions Are Part of System State

Distinguish:
- **End users**: application login/authorization.
- **Service identities**: Java API, CDC connectors, backup agents.
- **Database users/roles**: read/write/DDL/maintenance rights.
- **Cloud IAM**: permissions over tables, backups, KMS, network resources.
- **Recovery operators/break-glass**: incident-response privileges.
- **Audit/SOC identities**: read access to evidence logs.
- **Key administrators**: key management rights, separable from decrypt rights.

When restoring to a new cluster, identity providers and database users/roles **do not necessarily travel with data snapshots**. Inventory and recreate them accurately.

## 17. Restoring Permissions Is Not "Granting Admin to Every Service"

A hasty reaction:
~~~text
Restore finishes, yet the app hits AccessDenied.
Grant full-admin to every service account.
```

Consequences:
- Tenant isolation breaks.
- A compromised app gains broader privileges than before.
- One mistake can wipe backups/keys.
- Permission drift reconciliation vanishes.

Restore **least-privilege roles** and test allow/deny rules:
- APIs read/write only required collections/tables.
- CDC connectors hold source and sink permissions per contract.
- Backup agents can create backups without automatically deleting all copies.
- Recovery operators hold scoped, time-bound emergency privileges.
- Audit readers cannot alter logs.

Recovery must preserve **separation of duties**, even during incidents.

## 18. Separate Backup Writer, Reader, and Deleter Privileges

Distinct roles:

| Principal | What It Must Do | Should Not Have by Default |
|---|---|---|
| Backup writer | Write copies into protected storage | Delete/purge all backup versions |
| Restore operator | Read catalog/backups and use keys within scope | Alter retention policies or export unrelated data |
| Retention administrator | Manage lifecycle per approval | Decrypt and read business data |
| KMS administrator | Manage key metadata/policies | Arbitrary decryption if roles are separated |
| Application service | Read/write required business data | Delete backups, disable keys, alter IAM |
| Security auditor | Read evidence and key-use logs | Modify/delete evidence |

A single account compromise must not simultaneously delete data, delete backups, destroy keys, and disable audits.

## 19. What Do KMS/HSM Do in Backups?

In a typical **envelope encryption** model:
1. Data is encrypted with a **Data Encryption Key (DEK)** or equivalent data key.
2. The DEK is encrypted/wrapped with a **Key Encryption Key (KEK)** managed by KMS/HSM or equivalent protection.
3. The backup stores ciphertext and metadata pointing to the encrypted DEK/key reference.
4. At restore time, an authorized principal invokes KMS/HSM to decrypt/unwrap the DEK per policy and algorithm.

~~~mermaid
flowchart TD
    DATA["Plaintext business data"] --> ENC["Encrypt with DEK"]
    DEK["Data Encryption Key"] --> ENC
    ENC --> BACKUP["Encrypted backup bytes"]
    KEK["KMS/HSM protected KEK"] --> WRAP["Wrap DEK"]
    DEK --> WRAP
    WRAP --> EDEK["Encrypted DEK + key metadata"]
    EDEK --> BACKUP
    BACKUP --> REST["Restore process"]
    REST --> KMS["KMS decrypt/unwrap permission"]
    KMS --> DEC["Decrypt data to authorized target"]
    KEK --> KMS
~~~

Not every product uses this exact layout; systems may encrypt at the disk, file, database, client, or cloud-service layer. Yet every approach carries **key dependencies that must persist for as long as backups remain restorable**.

## 20. Encrypted Backups Are Useless If the Key Is Lost

Scenario:
~~~text
Snapshot S1 remains in object storage.
S1 is protected by key K1.
After key rotation, an operator deletes K1.
K2 is active for new data.
```

If S1 still needs K1 or an older key version to decrypt, **the backup is unusable** even though the file is intact.

Manage:
- Key ID/version/algorithm dependencies per backup.
- Enabled/disabled/pending-deletion states.
- How long key material must remain available.
- Key policies and decrypt permissions in the DR environment.
- Service-specific rotation behaviors.
- Cross-region/cross-account availability.
- Restore drills after rotations.

Never assume "repointing the alias to K2" lets K1-protected ciphertext decrypt with K2.

## 21. Key Rotation Is Not Always Re-Encryption

Several patterns exist:
- **Key material rotation** under the same managed key identity, where the provider keeps prior versions for decryption.
- **Switching to a new key identity** for new writes/backups.
- **Rewrapping DEKs** under a different KEK.
- **Re-encrypting data/backup bytes** under another key.
- **Certificate rotation** for TLS, distinct from encryption-at-rest keys.

Behaviors depend on provider, engine, and algorithm. Never infer from the word "rotate" that all older copies were re-encrypted.

Before retiring a key:
1. Inventory all backups/snapshots/logs referencing the key.
2. Verify key ID/version bindings.
3. Test decrypt/restore using the oldest backup still retained.
4. Execute rewrap/re-encryption if needed and supported.
5. Verify new copies and DR permissions.
6. Only then consider disabling/deleting per retention and approval.

## 22. A Key Alias Is a Name, Not the Key Itself

Example:
~~~text
alias/production-backup
    -> key K1 on snapshot day.
alias/production-backup
    -> key K2 after rotation.
~~~

If the manifest stores only the alias without the **key identifier bound to the ciphertext**, recovery may call the wrong key. Check what metadata the encryption format requires—never store plaintext keys.

A plan might record:
~~~yaml
encryption:
  provider: approved-kms
  keyReference: "opaque-key-id-or-arn"
  keyVersionOrGeneration: "record-when-applicable"
  cryptographicFormat: "documented-backup-format"
  decryptRoleReference: "dr-backup-restore-role"
  rawKeyMaterialIncluded: false
~~~

Fields are illustrative; not every KMS exposes identical key-version APIs or export options.

## 23. Key Deletion, Disabling, and Crypto-Shredding

**Disabling a key:** prevents decryption even while data remains intact.

**Scheduled deletion:** may offer a waiting window per product, yet once key material is destroyed, dependent ciphertext may be permanently unrecoverable.

**Crypto-shredding:** intentionally destroying decryption capability by destroying key material; fits certain data-deletion policies, yet conflicts with backup retention or legal holds unless carefully designed.

Never treat key deletion as "post-rotation cleanup" without auditing **every backup and log chain** needing the old key. Conversely, never keep keys forever just because a backup once existed; key lifecycles must follow approved policies.

## 24. KMS Permissions Differ from Backup Read Permissions

A principal might:
- Read backup objects yet lack decrypt permission.
- Hold decrypt rights yet lack object-read permission.
- Hold backup rights yet lack permission to create a target database.
- Hold target database rights yet fail to reach KMS from a DR region/account.

Recoverability requires the right combination of permissions **plus matching network/region/key-policy conditions**.

A restore drill must run using the **exact recovery identity and environment** intended for incidents—never bypassing policy checks with personal admin credentials and declaring the runbook passing.

## 25. Not Every Key Can Be Exported to a Backup File

HSMs and many KMS platforms are built so key material **cannot be exported**. Thus protecting keys does not mean copying plaintext keys onto a USB drive.

You may need:
- Provider-backed key durability/availability guarantees.
- Multi-region keys/replicas where supported.
- Dedicated HSM backup/restore with quorum/controls if supported.
- IaC management of KMS account/resource policies.
- Key inventories and emergency access paths.
- Decrypt testing from backup accounts/regions.
- Explicit key-destruction and retention contracts.

**Never export, display, or embed raw encryption keys in runbooks** "just in case."

## 26. Cross-Region Does Not Automatically Mean Keys Are Ready

A backup is copied from region A to B, yet:
- The KMS key works only in A.
- The key policy excludes the restore principal in B.
- The encrypted DEK depends on a key identity absent in B.
- IAM/resource policies block cross-account access.
- Network/endpoints to KMS A are unreachable.
- Copy/replication does not apply to that key type.

Design cross-region encryption/key strategies around real capabilities, potentially re-encrypting backup copies under a target-region key. Never copy encrypted blobs and assume recovery works if the source region disappears completely.

## 27. Cross-Account DR and Control-Plane Loss

A ransomware-resistant architecture might look like:
~~~text
Production account:
  Business databases and application identities.

Recovery account:
  Immutable or restricted backup copies.
  Recovery KMS/key access.
  Separate administrators.
  Preconfigured restore identities.
```

Benefit: lowers the risk that compromising the production account wipes all backups.

Risks:
- Misconfigured cross-account policies.
- Missing KMS grants.
- Backup share/copy feature limits.
- DR account missing networking, quotas, or service setup.
- Backup readers inadvertently granted overly broad rights.

Drills must verify **actually opening copies and restoring into a target**—not merely seeing objects listed in a bucket.

## 28. Managing Application Secrets vs. Data Keys

Secret managers may store:
- Database passwords.
- API tokens.
- TLS certificate/private-key references.
- CDC connector credentials.
- Service-to-service secrets.

KMS/HSMs may protect encryption key material or the secret manager itself.

Plan:
- Track secret paths/references and ownership.
- Maintain an identity bootstrap path.
- Never hardcode secret values in IaC.
- Coordinate rotation with service consumers.
- Ensure DR availability and secret reissue/rehydration when needed.
- Monitor expiration, CA trust, and revocation.
- Revoke temporary recovery credentials post-incident.

**Having a data encryption key does not mean the application can log in**, and having a password does not mean backups can decrypt.

## 29. Certificates and CA Trust Are Connection Prerequisites

After restore:
- Nodes may present a new TLS certificate while clients trust an old CA.
- Certificate SANs/hostnames fail to match the DR endpoint.
- Node clock skew makes certs look not-yet-valid or expired.
- Mutual TLS identities were not reissued properly.
- One service rotated its truststore while batch consumers lagged behind.

Protect:
- Certificate issuance/renewal procedures.
- Trusted CA chains and rollout strategies.
- Secret references/private-key custody.
- Client truststore configurations.
- Emergency renewal permissions.
- Service-role handshake tests.

Never dump private keys arbitrarily into backup metadata; **reissuing** certificates for the recovery environment may be required.

## 30. Backup Manifests Must Document Every Dependency

Sample manifest:

~~~yaml
recoveryPackage:
  id: "orders-dr-2026-11-14"
  dataOwner: "commerce-platform"
  environment: "production"
  engine: "mongodb"
  engineVersion: "documented-source-version"
  createdAt: "2026-11-14T01:00:00Z"
  backup:
    type: "consistent-snapshot-plus-log-chain"
    catalogReference: "opaque-backup-ref"
    sourceCluster: "commerce-primary"
    scope: ["orders", "payments-metadata"]
    consistencyPoint: "documented-checkpoint-reference"
    checksumManifest: "verified-digest-reference"
  schema:
    revision: "git-commit-or-artifact-digest"
    validatorRevision: "validator-bundle-v7"
    indexRevision: "index-bundle-v12"
    migrationVersion: 42
  configuration:
    iacRevision: "git-commit-or-artifact-digest"
    topologyRevision: "dr-topology-v3"
    durabilityPolicyRef: "write-policy-v5"
  access:
    rolePolicyRevision: "iam-policy-v11"
    recoveryRoleReference: "dr-restore-role"
    secretReferences: ["secret-manager-path-or-id"]
  encryption:
    keyReference: "opaque-kms-key-id"
    keyVersionReference: "if-applicable"
    rawKeyMaterialIncluded: false
  dependencies:
    applicationRelease: "orders-api-compatible-release"
    cdcCheckpoint: "cdc-checkpoint-ref"
    searchIndexSpec: "search-index-v8"
  verification:
    lastRestoreDrill: "2026-11-01"
    rpoTargetMinutes: 5
    rtoTargetMinutes: 60
~~~

**Never put plaintext passwords, raw key material, customer rows, or full tokens inside manifests.** Manifests require integrity protection, access controls, and versioning; references must resolve even when the primary region/account is lost.

## 31. Signatures and Checksums Do Not Prove Complete Restorability

Checksums/hashes verify:
- Artifacts were not altered relative to a known digest.
- File chunks match.
- Catalogs were not tampered with if anchored by trusted signatures.

Yet checksums do not prove:
- Snapshot consistency across shards.
- Sufficient WAL/PITR logs.
- Accurate indexes/schemas.
- Surviving decryption keys.
- Working DR IAM permissions.
- Valid post-restore application data.

**Byte integrity is only one layer of recovery correctness.** Restore drills and business validation are essential.

## 32. Consistent Snapshots and Log Chains

While a database accepts writes, you may encounter:
~~~text
Snapshot begins at t0.
Some files copy earlier, others later.
Writes continue.
Logs continue appending.
~~~

If the backup strategy lacks a guaranteed consistency point and log continuity, assembled files may represent an inconsistent state.

Methods per engine:
- Engine/database-aware snapshots.
- Transactionally consistent exports within supported scope.
- Snapshots plus WAL/oplog/commit-log chains.
- Application quiesce or coordination barriers where needed.
- Per-shard checkpoints/watermarks with reconciliation protocols.

Never copy random files from a live data directory and call it a complete backup.

## 33. Cross-Shard Consistency Can Be Harder Than Single-Node

If a workflow updates two shards:
~~~text
Shard A snapshot at LSN 100.
Shard B snapshot at LSN 90.
A transaction touches both.
~~~

Restored results can reflect half an effect unless backups provide a global consistent point or appropriate log replay.

The plan must know:
- How the engine supports consistent multi-shard backups.
- How distributed transactions are checkpointed/restored.
- Whether metadata/config services align with the same recovery point.
- Which outbox/ledger records need reconciliation.
- How business invariants are verified post-restore.

**A timestamp written on a folder does not turn independent snapshots into a transactionally consistent cluster backup.**

## 34. RPO: Acceptable Data-Loss Window

**Recovery Point Objective (RPO)** is the maximum time-based data loss permitted on recovery.

Example:
~~~text
RPO target: 5 minutes.
Full snapshot at 00:00.
Incremental/log archive through 09:57.
Incident at 10:00.
```

In theory, the log chain puts the recovery point near 09:57, yet it must be continuously checked and replayable.

Actual RPO depends on:
- Verified recovery point.
- Backup log health.
- Replication semantics.
- Key availability.
- Backup integrity.
- Auxiliary data sources needing synchronization.

**Never compute RPO solely from "nightly snapshot schedule"** if PITR exists—or if the latest copy is actually corrupt or unreadable.

## 35. RTO: Time Until Service Is Useful Again

**Recovery Time Objective (RTO)** must define the service recovery milestone. A newly booted cluster does not automatically mean the app meets SLOs.

Illustrative time budget example:

| Stage | Duration |
|---|---:|
| Incident detection and DR activation | 5 minutes |
| Assuming recovery identity/KMS access | 10 minutes |
| Provisioning infrastructure/cluster | 20 minutes |
| Downloading and restoring data/logs | 35 minutes |
| Rebuilding/verifying indexes, schemas, permissions | 20 minutes |
| Business correctness checks and reconnecting apps | 15 minutes |
| CDC/search catch-up, traffic ramp | 15 minutes |
| **Assumed sequential total** | **120 minutes** |

Against a committed 60-minute RTO, this plan **fails**, even though backups exist. You may need pre-provisioned infrastructure, warm standbys, safe parallel tasks, or adjusted RTO/investment.

Some steps can parallelize; the **critical path** determines actual elapsed time, rather than blindly summing independent tasks.

## 36. Recovery Critical Path

Example:
~~~text
IAM bootstrap -> KMS access -> decrypt -> restore data -> validate.
       \
        -> IaC cluster provisioning -----/
```

Even if data restore takes 20 minutes, if IAM/KMS bootstrap takes 90 minutes, hitting a sub-90-minute RTO is unlikely.

DR plans need:
- Per-step timings measured in drills.
- Parallelizable steps identified.
- Pre-staged dependencies.
- Elimination of unstaffed manual approval waits.
- Known bandwidth/IOPS bottlenecks.
- Prioritization of read-only vs. read-write recovery per business goals.

**Optimizing backup download speed without testing the decryption/auth path may fail to improve RTO.**

## 37. General Recovery Sequence

A sample runbook:

~~~text
1. Declare incident and pick an approved recovery point.
2. Freeze operations that could destroy evidence; record source state.
3. Assume independent recovery identity and verify IAM/KMS.
4. Inspect catalog, integrity, snapshot/log chains, and key references.
5. Provision networking, cluster topology, and compatible engine/version.
6. Provision TLS/secret references and least-privilege roles.
7. Restore schema/index metadata in engine-required order.
8. Restore data and replay logs to the recovery point.
9. Verify resource versions, counts, consistency, and invariants.
10. Complete indexes/views/validators and controlled TTL policies.
11. Open app/service permissions by scope.
12. Run smoke tests covering reads, writes, auth denies, and key decryption.
13. Reconcile outbox/CDC/streams and rebuild projections/search as needed.
14. Traffic ramp/canary while watching p99/errors/lag and SLOs.
15. Record audits, recovery evidence, backup schedules, and handoff.
~~~

This is a **workflow template**, not a rigid sequence for every engine. MongoDB logical restores may rebuild index definitions alongside data, whereas Cassandra SSTable restores require schemas/tokens set up beforehand. Never enable destructive TTL/cleanup jobs or full production writes before schemas and permissions are verified.

## 38. Phased Application Startup

One rollout approach:
- **Phase A – Isolated:** provision and restore inside a network blocked from external traffic.
- **Phase B – Read-only checks:** verify schemas, data, indexes, encryption, and authorization.
- **Phase C – Controlled writes:** dedicated test data or canary tenants.
- **Phase D – Stream recovery:** CDC/outbox/search projections and caches.
- **Phase E – Traffic ramp:** increase traffic against SLOs.
- **Phase F – Full service:** enable normal backups/alerts/audits and hand off.

Never bring all services online the moment the database process reports UP; if newer app code auto-runs migrations or TTL cleanups, it can alter newly restored data before validation.

## 39. Watch Out for Uniqueness and Constraints During Rebuilds

If the source was already corrupted before backup:
- Duplicates may exist.
- Unique index rebuilds fail.
- Newer validators block writes.
- TTL indexes immediately purge old records upon creation.
- Application projection inconsistencies surface.

During recovery:
1. Pick a pre-error recovery point whenever possible.
2. Retain an immutable copy of data for reconciliation.
3. Check business duplicates and data quality.
4. Remediate via an audited runbook—never silently drop indexes.
5. Apply constraints at the right stage.
6. Verify read/write behavior once enabled.

Never treat "dropping the unique index so restore finishes" as success if the business relies on uniqueness.

## 40. MongoDB: Critical Dependencies

For MongoDB, a protection package may need:
- Collections and documents.
- Index definitions: unique, compound, TTL, partial, text, collation, options.
- Collection validators and collection options.
- Replica set/sharded topology and config metadata.
- Users/roles and authentication mechanisms per backup scope.
- Server configs and FCV/version compatibility.
- Oplog/PITR continuity if backup design uses log replay.
- Encryption-at-rest/KMS integration, TLS, and secret refs.
- Change Stream consumers/resume tokens and downstream apps.

**Never assume** a logical dump automatically captures all users, custom roles, server configs, cluster metadata, and keys. Choose backup tools and scope appropriately.

## 41. MongoDB Logical Exports Differ from Full-Cluster Recovery

Example:
~~~text
Single-collection logical dump:
  document contents plus selected metadata/index definitions
  depending on tool and options.

Full-cluster recovery:
  replica sets, sharded config metadata, users/roles,
  encryption, cross-shard consistency,
  log chains, application dependencies.
```

A dump works well for migrating a data subset, yet may be insufficient to recover a whole production cluster within RPO/RTO.

Test **exact versions of `mongodump`/`mongorestore` or snapshot/managed backup tools**, verifying precisely what gets preserved rather than relying on assumptions.

## 42. MongoDB Index and Validator Verification

After restore, inspect via read-only queries in an authorized environment:

~~~javascript
// Illustrates reading metadata in a database only.
db.orders.getIndexes();
db.getCollectionInfos({name: "orders"});
~~~

Compare against saved schema revisions:
- Do expected unique indexes exist with exact options?
- Are TTL policies accurate?
- Do collection validators/collations match?
- Do shard keys/placement align?
- Are source/restore versions compatible?

Never conclude success just because document counts match.

## 43. Cassandra: Keyspace/Table/Type Metadata Required

A Cassandra snapshot primarily preserves storage data per engine mechanics—it does not give operators clear schema understanding without versioned schema exports.

What to protect:
- Keyspace replication strategy and per-DC RF.
- Table schemas and partition/clustering keys.
- UDTs, indexes, views, and table options.
- Compaction/compression/TTL settings.
- Roles/permissions and TLS configs.
- Token/rack/DC topology.
- Snapshot/commit-log recovery strategies.
- Repair/bootstrap/streaming state.

**Never create a new keyspace with default RF and load SSTables** if the app expects `LOCAL_QUORUM` or a specific topology.

## 44. Cassandra Schema and Replication Example

~~~sql
CREATE KEYSPACE commerce
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': '3'
};

CREATE TABLE commerce.events_by_account (
  account_id text,
  event_day date,
  event_ts timestamp,
  event_id uuid,
  payload text,
  PRIMARY KEY ((account_id, event_day), event_ts, event_id)
) WITH CLUSTERING ORDER BY (event_ts DESC);
~~~

This is a DDL example, **not commands to run directly on a live environment**. Datacenter name `dc1`, RF, compaction, GC grace, TTL, and consistency settings must come from verified topology and requirements.

Restoring a mismatched schema alters:
- Partitioning.
- Query lookup paths.
- Replica counts for consistency requirements.
- Tombstone/TTL behavior.
- Storage footprint and compaction cost.

## 45. Cassandra: Roles and Access Policies Must Also Be Recreated

After building a new cluster, check:
- Authentication/authorization enablement.
- Database roles and permission grants.
- Service-to-keyspace/table scoping.
- TLS certificates/credentials.
- Cluster internode security.
- Repair/backup operator permissions.
- Which database system keyspaces are needed and how to restore them per official process.

Never restore system tables blindly into incompatible topologies or versions. Security metadata and system keyspaces follow special procedures per version and distribution.

## 46. Redis: RDB/AOF Is Not a Full Environment Backup

Redis may use RDB snapshots or AOF persistence per config, yet business recovery also needs:
- `redis.conf` and runtime configurations.
- `maxmemory` and eviction policies.
- ACL definitions/users and credentials.
- TLS certificates/CAs.
- Redis Cluster hash-slot assignments and master/replica mappings.
- Sentinel configurations if Sentinel is used.
- Persistence policies and replication settings.
- Modules/scripts/functions per deployment/version.
- Application key conventions, serialization, and TTL expectations.

Never assume RDB/AOF recreates the new cluster's network topology, ACLs, or certificates.

## 47. Redis Cluster: Slot Ownership Is Operational Metadata

A Redis Cluster holds:
~~~text
16384 hash slots.
Masters own ranges of slots.
Replicas support failover.
```

After rebuilding nodes from data:
- Verify full slot coverage.
- Confirm no unintended uncovered slots.
- Verify master/replica mappings.
- Confirm clients handle `MOVED`/`ASK`/slot-map refreshes per semantics.
- Verify each key maps to the right slot.
- Confirm TLS/ACLs and persistence work.
- Ensure origin fallback capacity if caches are cold.

Restoring data files onto a node **does not safely restore cluster membership and slot maps**.

## 48. Redis Cache Can Rebuild, but Must Be Proven

If Redis is strictly a cache-aside layer:
- You may choose not to back up all cached values.
- You still must protect configs, ACLs/TLS, key namespaces, TTL policies, and bootstrap.
- You need authoritative data sources sized to absorb cache-miss surges.
- Use throttled prewarming, single-flight coalescing, and rate limiting.
- Measure time-to-SLO after cache loss.

Conversely, if Redis holds queues, counters, or state unrecoverable elsewhere, **never treat it as ephemeral**. Establish commensurate RPO/RTO, persistence/replication, and recovery strategies.

## 49. DynamoDB: Restoring Data Differs from Recreating the Ecosystem

In a DynamoDB design, inventory:
- Table names/key schemas and required GSIs/LSIs.
- Enabled and tested PITR or backup/export capabilities.
- Capacity modes/autoscaling policies.
- TTL configurations.
- Streams configurations and consumers.
- Global tables/replication if used.
- IAM policies/roles and resource policies if applicable.
- KMS key dependencies per encryption settings.
- Application/SDK endpoints, table aliases, and environment configs.
- Alarms, quotas, and backup retention.

**Each restore mode carries specific semantics**: creating a new target table, index/setting states, streams/TTLs, and permissions may require separate configuration or verification per service/version. Never assume table data backups clone IAM or Global Tables topology.

## 50. DynamoDB Point-in-Time Recovery and Service Cutover

A runbook must clarify:
1. Which recovery point is valid/retained?
2. What is the restored target table's name/ARN/region?
3. Are key schemas/index statuses accurate?
4. Are IAM/KMS permissions compatible on the table and backup?
5. Where will Streams/consumers read from post-restore?
6. Do TTLs/autoscaling/capacity/alarms match policy?
7. How will global replication be re-established?
8. How do app configs and DNS/table mappings shift to the target?
9. How are post-recovery-point writes reconciled?
10. Have consistency, business invariants, and empirical RTO been tested?

Never automatically route all production traffic to the target simply because the table status reads active.

## 51. CouchDB: Design Documents and Security Metadata

CouchDB uses a document model with design documents, revisions, `_changes`, and replication. When recovering, account for:
- Business documents and revisions per backup method.
- Design documents/views/index definitions.
- Database security configurations.
- Cluster/replication endpoints and auth.
- Replication checkpoints/cursors.
- Conflict handling.
- Database configs and user/role access.
- TLS/encryption dependencies.

A `_changes` cursor tracks source sync position—**it is not proof an entire cluster can restore** from a feed without corresponding snapshots and retention.

## 52. Search Indexes and Materialized Views Are Also Dependencies

An application may store source data in MongoDB while serving product reads from a search index. Restoring the source does not restore the search index.

Two paths:
- **Back up and restore the projection/index** with schemas/mappings.
- **Rebuild from source** via snapshot + CDC catch-up.

Verify:
- Index mapping/analyzer/template versions.
- Derived view schemas.
- Event replay capability and source retention.
- Idempotency/deduplication.
- Index build time and memory/disk cost.
- Read-path consistency while serving.
- Cutover/alias swap timing.

If reindexing takes six hours while RTO is one hour, "we can rebuild it" is not an RTO-compliant plan.

## 53. CDC/Outbox Checkpoints Are State to Protect

A system:
~~~text
MongoDB source state restored to t0.
CDC consumer checkpoint points to t1 > t0.
```

If the consumer resumes from t1, it can **skip events between t0 and t1** needed to rebuild projections. If the checkpoint sits far back in time and source logs expired, normal replay also fails.

The plan must:
- Record linked source snapshots/watermarks/cursors.
- Distinguish source commit positions from consumer-applied positions.
- Use stable event IDs/idempotent consumers.
- Have a rebuild/resnapshot protocol when cursors expire.
- Budget downstream replay into RTO.
- Never `resume latest` just to silence errors.

Backups of authoritative databases and backups of **stream processing state** require clear recovery-point alignment.

## 54. Never Use Backups to Erase Operational Footprints

When a mistaken operation loses data and a snapshot restores:
- Business state returns to an earlier point.
- Audit/security evidence of what happened must still be preserved.
- Newer orders/transactions after the backup point may need reconciliation.
- External payments/emails/fulfillments already triggered do not self-reverse.
- Downstream caches/search/queues may still hold newer state.

**Data rollback is not real-world rollback.** Compensating operations, ledger reconciliation, and audit correction events may be required.

## 55. Protecting Backups Against Ransomware and Insider Threats

Threat model:
~~~text
Attacker compromises production DB admin credentials.
Attacker deletes or encrypts business data.
Attacker attempts to delete backups, disable keys, and shorten retention.
```

Defensive layers:
- Backup copies in a separate IAM boundary.
- Immutability/object-lock/WORM where appropriate.
- Separate create/read/delete and key-administration privileges.
- Delayed deletion and dual approval.
- Auditing changes to backup/KMS policies.
- Alerts when backup jobs stop or key deletion is scheduled.
- Test restores using an independent account.
- Offline/isolated copies as required.

Not all immutability options are equal, and none solves key loss. **An immutable backup whose key was deleted remains useless.**

## 56. The "Multiple Copies" Rule Still Depends on Decryption

A strategy may hold:
- Primary backup copy.
- Second copy in another failure domain.
- One immutable or offline copy.
- Snapshot + log chain.
- Controlled encryption key access.

Yet if all three copies rely on a single KMS key confined to a region assumed completely lost in the DR plan, **three copies do not yield three independent recovery options**.

Evaluate **failure domains across data, metadata, keys, IAM, and networking** together.

## 57. Protecting Backup Manifests from Tampering

An attacker might alter rather than delete backups:
- Catalog references.
- Checksum manifests.
- Key identifiers.
- Restore scripts.
- Schema revisions.
- Recovery timestamps.
- IAM policies.
- Runbook links pointing to spoofed environments.

Enforce:
- Versioned manifests and protected approvals.
- Checksums/signatures with trusted verification keys.
- Immutable/append-only change records where suitable.
- Access auditing.
- Integrity verification in every restore drill.
- Never executing scripts downloaded from untrusted sources during DR.

A manifest is the **recovery map**; a tampered manifest can defeat recovery even when bytes remain intact.

## 58. Monitoring for Recoverability

| Metric | Question Answered |
|---|---|
| `last_successful_backup_age` | How old is the latest backup? |
| `last_verified_restore_age` | When was a restore last proven? |
| `backup_artifact_integrity_status` | Do checksums/copies have integrity? |
| `PITR/log_chain_gap_count` | Is the recovery chain broken? |
| `snapshot_coverage_by_shard` | Are any shards/partitions missing? |
| `backup_copy_age_by_region` | Are DR copies lagging? |
| `KMS_decrypt_test_success` | Can the recovery principal decrypt? |
| `key_deletion_pending_count` | Are needed keys scheduled for deletion? |
| `schema_config_drift_count` | Are desired and actual metadata drifting? |
| `permission_drift_count` | Have role/policy scopes changed? |
| `certificate_expiry_days` | Are TLS certs nearing expiry? |
| `recovery_drill_duration` | What is the empirical RTO? |
| `restored_data_validation_failures` | Are business invariants failing? |
| `CDC_replay_gap_count` | Are streams/projections missing events? |
| `backup_access_anomaly_count` | Are there anomalous accesses/exports? |

Never put raw secrets or customer identifiers in metric labels. Route alerts on key deletion or backup privilege changes to an on-call team empowered to act.

## 59. Review Cadence Should Not Depend Solely on Backup Schedules

Checks follow different cadences:
- **Daily:** backup success, PITR chains, copy lag, disk/quotas, KMS status alerts.
- **Weekly or on change:** schema/index/config drift, service-role permissions, certificate status.
- **After schema upgrades/key rotations:** compatibility tests against retained backups.
- **Per DR drill schedule:** end-to-end restore, RPO/RTO, and application checks.
- **Post-incident/change:** inspect new dependencies, update owners/runbooks.

These intervals are governance examples only. A KMS key policy change today can break recoverability **today**, not next quarter.

## 60. Restore Drills Differ from Backup Inspection

**Inspection** checks that backups exist, sizes match, and checksums pass.

A **restore drill** must:
1. Use the intended recovery identity/permissions.
2. Stand up an isolated target.
3. Locate and decrypt backups with the right KMS/keys.
4. Apply schemas/configs/roles.
5. Restore data and log chains.
6. Test database reads/writes with test identities.
7. Verify unique/TTL/index behaviors and consistency.
8. Run application smoke/business tests.
9. Verify stream/CDC/projection recoverability.
10. Measure elapsed time and log blockers.

Running drills solely under an unrestricted admin user **skips the exact IAM gaps the drill needs to catch**.

## 61. Restore Environments Must Isolate Sensitive Data

Backups carry PII, financial records, or application-level secrets. Restore tests must enforce:
- Dedicated environments and IAM.
- Encryption at rest and in transit.
- Restricted networks, no public endpoints.
- Access auditing and data minimization.
- No pointing notification/payment integrations at production.
- Synthetic test accounts and strict bans on real customer emails.
- Post-drill cleanup.
- Explicit retention for temporary restores.
- Never copying plaintext dumps onto laptops, tickets, or chats.

Safe restore drills must avoid **turning a recovery plan into a data breach**.

## 62. Post-Restore Business Validation

Checks include:
- Record counts by tenant/partition/collection.
- Checksums/aggregates explaining expected deltas at the recovery point.
- Zero duplicate unique business keys.
- Document schema versions decodable by the application.
- Conditional writes/optimistic concurrency working.
- Read-your-writes/consistency matching policy.
- TTL/retention rules not prematurely deleting records.
- Reconciled order/payment/ledger totals.
- `reader` roles blocked from writing.
- `writer` roles blocked from deleting backups/keys.
- Source projections/search/CDC able to catch up.

Matching row counts do not prove **values, ordering, or business relationships**, especially under concurrent writes and denormalized models.

## 63. Schema Drift and Config Drift

Drift happens when:
- Operators create indexes directly without updating IaC.
- An emergency IAM rule is added and never revoked.
- Actual replica RF diverges from the manifest.
- TLS certificates are swapped outside pipelines.
- KMS key aliases change without updating runbooks.
- Backup lifecycle rules are edited in the console.
- A new `schemaVersion` deploys without a committed migration file.

Fixes:
- Snapshot live inventories from the control plane.
- Diff against versioned desired state.
- Record discrepancies and owners.
- Update manifests under change review.
- Alert on drift impacting recovery.
- Use IaC only with safe import/adoption flows rather than blindly overwriting live resources.

**Never treat Git as complete truth when production has drifted**; reconcile and adjust safely.

## 64. DR Access Can Be Simultaneously Too Narrow and Too Broad

Two opposite risks:

**Too little access:**
- Cannot read backups.
- Cannot call KMS.
- Cannot provision target networking.
- Cannot create tables/indexes.
- Cannot restore users/roles.

**Too much access:**
- Restore operator can delete production.
- CI runners see plaintext customer data.
- Service accounts hold full admin.
- DR targets sit on the public internet.
- Backups delete without approval.

A proper process requires a **tested permission matrix**, not "log in as global admin during an incident."

## 65. Pre-Restore Preflight

~~~text
[ ] Incident/recovery objective and recovery point approved.
[ ] Classified: logical corruption, disaster, ransomware, or migration error.
[ ] Backup catalog, data scope, and snapshot/log chain complete.
[ ] Checksums/integrity and manifest signature valid.
[ ] KMS/HSM key references usable.
[ ] Least-privilege recovery identities tested.
[ ] IaC/config/schema/app versions compatible.
[ ] Network/quotas/storage/compute headroom sufficient.
[ ] Certificate/secret bootstrap ready.
[ ] Source and target isolation exact.
[ ] Side-effect/CDC/outbox/replay plan approved.
[ ] RPO/RTO/cutover and stop conditions defined.
[ ] Monitoring, auditing, and on-call personnel ready.
~~~

Not every incident allows waiting through every manual check, yet emergency exceptions require **recorded authority, risk, and decisions**—never treating "missing evidence" as a default GO.

## 66. Restore Execution State Machine

~~~mermaid
flowchart TD
    A["Select recovery point"] --> B["Verify manifest, data and keys"]
    B --> C{"All required dependencies usable?"}
    C -->|"No"| STOP["NO-GO / resolve blocker"]
    C -->|"Yes"| D["Provision isolated target"]
    D --> E["Apply schema, configs, identities"]
    E --> F["Restore bytes and replay logs"]
    F --> G["Verify indexes, keys, authorization"]
    G --> H["Business data reconciliation"]
    H --> I{"RPO / correctness achieved?"}
    I -->|"No"| STOP
    I -->|"Yes"| J["Reconnect apps / CDC / projections"]
    J --> K{"SLO / RTO and access tests achieved?"}
    K -->|"No"| STOP
    K -->|"Yes"| L["Controlled cutover, monitor, audit"]
~~~

Restore steps need checkpoints/idempotency; never blindly "resume from the latest spot" without knowing which actions completed. An interrupted restore can leave partial data; runbooks must dictate **clean restart vs. safe resume**.

## 67. When Restores Fail with `AccessDenied`

Do not immediately grant global admin. Diagnose layer by layer:
1. Which principal/role actually sent the request?
2. Did failure hit backup storage, KMS, DB target, or secret manager?
3. Are account, region, and resource ARN exact?
4. Do both the IAM identity policy and resource/key policy allow the action?
5. Are there explicit denies, permission boundaries, org policies, or network conditions?
6. Do encryption contexts/KMS grants match if used by the service?
7. Are tokens/sessions expired or clocks skewed?
8. Do audit events confirm policy evaluation?
9. What is the **minimum** permission fix needed?
10. Was it re-tested under the intended recovery principal?

**`AccessDenied` is not a signal to disable security**, but a clue identifying an unrecovered dependency.

## 68. When Backup Files Exist Yet Decryption Fails

Hypotheses:
- Wrong key ID/region/version.
- Key disabled, pending deletion, or deleted.
- Missing KMS policy/grant.
- Incompatible encrypted DEK metadata.
- Corrupted ciphertext or wrong encryption context.
- Backup copy not re-encrypted under target-region policy.
- HSM/KMS service unavailable.
- Cryptographic format unsupported by client/tool.
- A secret in the envelope encryption chain was lost.

Never attempt brute force or manually inject plaintext key material in production. **Verify metadata and authorized permissions**, check alternate backups, follow product restore-drill docs, and contact security/key owners.

If key material was destroyed with no provider- or design-supported recovery path, **decryption may be impossible**—report status honestly.

## 69. When Data Restores Yet the Application Still Fails

Checklist:
- `schemaVersion`/serializer compatibility.
- Missing validators/indexes.
- Unique index builds failing from duplicates.
- Mismatched keyspace/table/collection names.
- Wrong IAM/DB roles.
- TLS/hostname/CA trust errors.
- Changed query/read/write consistency.
- Driver server discovery/connection pools.
- Redis key serialization and namespaces.
- Unrebuilt search indexes/projections.
- CDC checkpoints misaligned with recovery point.
- App configs still pointing to old endpoints.

Never just raise timeouts or disable authorization to mask errors. Locate **which dependency is missing compared to the recovery manifest**.

## 70. When Restores Succeed Yet Breach RTO

Example:
~~~text
Data restore: 25 minutes.
Schema/index rebuild: 70 minutes.
KMS approval: 40 minutes.
CDC catch-up: 30 minutes.
```

Real-world totals can breach RTO even when backups are fast.

Improvements:
- Pre-provision DR networking and roles.
- Warm-standby metadata/indexes where appropriate.
- Regularly test key grants.
- Optimize backup granularity and transfer bandwidth.
- Maintain incremental restore/PITR paths.
- Prioritize service tiers: read-only first if permitted.
- Avoid heavy data/index rebuilds via proper snapshot strategies.
- Revisit RTO with business owners if requirements are infeasible.

Never report "25-minute restore succeeded" if the business service took over two hours to hit SLO.

## 71. When Data Restores Accurately Yet Permissions Are Too Broad

Post-DR, you might discover:
~~~text
All services use temporary admin credentials.
Some collections containing other tenants' data became readable.
Backup storage is public/readable to unrelated roles.
```

This is a **new security incident** even though RPO was met.

Actions:
1. Lock down privileges to the permission matrix.
2. Revoke break-glass/temporary credentials.
3. Run deny tests and tenant isolation checks.
4. Review backup/KMS access audits.
5. Check network ingress.
6. Assess whether keys/secrets must rotate.
7. Record remediation evidence and post-incident review.

**Recovery success always includes security correctness**, not just data correctness.

## 72. Different Failure Models and Recovery Goals

| Incident | Distinct Challenges |
|---|---|
| Single node failure | Replica rebuild, placement, cold caches |
| Full cluster failure | Restoring topology, data, roles, keys |
| Cloud region loss | Cross-region copies, KMS/IAM independence |
| Production account compromise | Backup immutability, separate recovery principals |
| Logical corruption | PITR prior to error, avoiding replaying bad operations |
| Ransomware | Backup/key/audit isolation, verifying clean state |
| Key disabled/deleted | Cryptographic dependencies, potential permanent decryption loss |
| Faulty schema migration | Snapshot versions and app compatibility |
| Credential leak | Rotate/reissue and audit backup access |
| Lost CDC log retention | Rebuild projections from snapshots and reconciliation |
| Backup catalog tampered | Signatures/independent manifests |
| DR control plane unavailable | Bootstrap paths and pre-provisioned resources |

A single plan may not cover every threat model. Prioritize **scenarios with significant likelihood and impact**.

## 73. Responsibility Matrix for the Recovery Package

| Component | Suggested Owner | Verification Evidence |
|---|---|---|
| Data backups/log chains | Database platform | Restore drills + checksums |
| Schemas/indexes/migrations | Application + data platform | Schema diffs and migration tests |
| IaC/topology/configs | Platform/SRE | Recreated environments |
| IAM/ACLs/roles | Security/IAM owner | Least-privilege allow/deny tests |
| KMS/HSM dependencies | Key management/security | Decrypt tests with recovery principal |
| Secrets/TLS | Security/platform | Service handshakes and rotation drills |
| CDC/stream consumers | Data integration team | Replay/reconciliation |
| Business data validation | Product/domain owner | Invariant checks |
| RPO/RTO | Business continuity owner | Timed exercise reports |
| Audit/privacy retention | Security/privacy | Access/deletion/hold evidence |

No manifest should be ownerless. Whenever schemas, keys, or IAM policies change, specify **who updates the docs and drills**.

## 74. A Post-Restore Reconciliation Model

Verification example:
~~~text
Source snapshot reference S at t0.
Recovered cluster R after replay to t0.
```

Compare:
- Document counts per collection/tenant and valid deltas.
- Checksums per partition/bucket.
- Business aggregates such as order totals and ledger balances.
- Unique key constraints.
- Data/schema versions.
- Permission matrices.
- KMS decrypt tests.
- Index and query plan behavior.
- CDC/outbox sequence checkpoints.
- Retention/TTL rules.

For eventually consistent datasets or replication lag, state **snapshot points and comparison bounds**. Never compare live production at t1 against restored t0 and treat every difference as an error.

## 75. Practical Exercises

### Exercise 1 — Backups Exist Yet Cannot Recover

A MongoDB backup has valid checksums, yet the DR environment lacks indexes, database roles, and KMS grants. Separate data artifacts from recovery dependencies and propose a remediation order.

### Exercise 2 — Flexible Schemas

A document store lets each document hold different fields. Why must `schemaVersion`, serializers, validators, unique indexes, and migration history still be protected?

### Exercise 3 — Missing Unique Index

Documents restored cleanly, yet the unique index on `(tenantId, externalOrderId)` is missing. Identify broken invariants and how to verify before enabling production writes.

### Exercise 4 — Wrong TTL Index

A restored collection gets a TTL index with a shorter expiry than production. Which data is at risk of loss, and what preflight checks are required?

### Exercise 5 — Schema v3 and App v4

Snapshot is at schema v3; current application release expects v4. Design a compatibility matrix and safe forward-migration steps.

### Exercise 6 — Infrastructure as Code

Design an IaC bundle for networking, database topology, IAM policies, and backup schedules. Which fields belong in version control, and which must only reference a secret manager?

### Exercise 7 — Bootstrap Dependency Loop

CI needs the secret manager, which depends on an IdP in the lost region. Propose an independent recovery identity/path and drill procedure.

### Exercise 8 — Least Privilege

A restore engineer was granted full-admin to recover. Design a permission matrix separating backup reader, KMS decrypt, DB target provisioning, and policy administrator.

### Exercise 9 — Envelope Encryption

Diagram `data -> DEK -> wrapped DEK/KEK -> encrypted backup -> decrypt path`. Distinguish DEK, KEK, and backup access credentials.

### Exercise 10 — Key K1 Deleted After Rotation

Backup S1 requires K1; the system already uses K2. If K1 is destroyed, what happens to S1? State pre-retirement policies for K1 without exposing raw keys.

### Exercise 11 — Key Alias Changed

Manifest records only alias `backup/current`. Why can omitting key identity/version cause errors when restoring older copies?

### Exercise 12 — KMS Disabled

Backups remain in object storage while the key is disabled. Propose monitoring, recovery privileges, and handling steps without granting unrestricted admin.

### Exercise 13 — Non-Exportable HSM Keys

Raw keys cannot leave the HSM. Design a multi-failure-domain key availability/restore strategy without copying plaintext keys.

### Exercise 14 — Cross-Region DR

Encrypted backups copy from region A to B. KMS A becomes unreachable during an A outage. Which conditions must be verified to restore in B?

### Exercise 15 — Cross-Account Isolation

An attacker holds production database admin rights without access to the DR account. Design backup copies, immutability, IAM, and KMS separation.

### Exercise 16 — TLS and Secrets

Restored database holds data, yet client handshakes fail due to mismatched CA trust. List certificate/secret reference preflights and client update procedures.

### Exercise 17 — Manifest

Author a YAML manifest capturing data scope, snapshot/log chains, checksums, schema revision, IaC revision, IAM role reference, KMS key ID, app release, and CDC checkpoint—strictly free of raw secrets.

### Exercise 18 — Consistent Snapshots

Files are copied while the DB writes without coordination or WAL. Why isn't this automatically a consistent backup? Propose an alternative strategy.

### Exercise 19 — Cross-Shard Recovery Points

Two shards were snapshotted at different times with distributed transactions involved. What metadata/protocols prevent recovering half-states?

### Exercise 20 — RPO

Required RPO is 5 minutes; midnight snapshot, log chain reaches only 09:57, incident at 10:00. Compute theoretical RPO and list verification requirements.

### Exercise 21 — RTO Critical Path

A restore takes: provisioning 20 min, KMS approval 40, data restore 35, index builds 70, CDC catch-up 30. Build the dependency graph, find the critical path, and propose ways to cut RTO.

### Exercise 22 — MongoDB Scope

Compare a single-collection logical dump against full-cluster recovery: indexes/validators/users/roles/config servers/oplog/KMS. What must be verified per tool/version?

### Exercise 23 — Cassandra Schema

SSTables restore, yet the keyspace was created with wrong replication strategy and datacenter. Analyze impacts on `LOCAL_QUORUM` and query routing accuracy.

### Exercise 24 — Cassandra Security

What version, topology, and supported-method limits constrain migrating users/roles and system keyspace metadata to a new cluster?

### Exercise 25 — Redis RDB/AOF

Redis restores keys, yet lacks ACLs, TLS, and cluster slot maps. Design a runbook to reconnect apps and verify slot coverage.

### Exercise 26 — Redis Cache vs. Authoritative State

When can Redis caches rebuild from MongoDB without backing up all cached values? When does Redis hold data requiring its own RPO?

### Exercise 27 — DynamoDB PITR

A table restores into a new target. Check table/index schemas, IAM, KMS, Streams, TTLs, autoscaling, Global Tables, and app cutover without assuming settings auto-clone.

### Exercise 28 — CouchDB Design Documents

Business docs restored, yet design docs, security configs, and replication checkpoints are off. What failures can occur?

### Exercise 29 — Search Projections

The source database restores in 20 minutes while rebuilding the search index takes six hours against a one-hour RTO. Propose projection backup options or tiered service recovery.

### Exercise 30 — Misaligned CDC Checkpoints

Source restores to t0 while consumer checkpoints sit at t1 > t0. Why is `resume latest` unsafe? Design snapshot + replay/reconciliation.

### Exercise 31 — Ransomware

An attacker can delete databases and backups in the same account. Propose separation of duties, immutable DR copies, KMS key protection, and detection.

### Exercise 32 — Restore Drills Containing PII

A team wants to download production backups onto personal laptops to test restores. Propose an isolated test environment, permissions, encryption, auditing, and cleanup.

### Exercise 33 — Monitoring Recovery Readiness

Design a dashboard tracking last restore drill, backup age, PITR gaps, key-decrypt tests, IAM drift, schema drift, CDC lag, certificate expiry, and RTO.

### Exercise 34 — `AccessDenied` Runbook

Recovery principal cannot read backup objects or invoke KMS. Write a procedure isolating identity/resource/key policy issues without granting full-admin.

### Exercise 35 — Multi-Platform Integration

A platform runs Java services, MongoDB orders, Cassandra events, Redis Cluster, DynamoDB preferences, and search indexes. Build a plan covering:

1. Business RPO/RTO per data class.
2. Snapshot/log chains per engine.
3. Schema/index/validator/serialization revisions.
4. IaC/topology/consistency/durability configs.
5. IAM/DB roles/ACLs/secret references.
6. KMS/HSM key inventory, rotation, and cross-region decrypt.
7. Immutable/offsite backups and threat models.
8. Manifests, integrity, approvals, and ownership.
9. Restore ordering and CDC/outbox/projection recovery.
10. Drills, functional/security validation, and postflight handoff.

### Exercise 36 — Critiquing a Flawed Protection Plan

A proposal states:

~~~text
Nightly backups of data files are enough.
No need to save indexes/schemas because NoSQL is schemaless.
Restoring Redis RDB automatically brings back ACLs and Cluster slot maps.
Use a shared admin credential for all DR jobs.
After rotation, all old KMS keys can be deleted.
Copying encrypted backups to another region makes us DR-ready.
No need to check stream checkpoints or app versions.
Use production backups to test on employee laptops.
Seeing the database UP after restore means RTO is met.
No need to test deleting/reading backups with the recovery identity.
~~~

Identify each false assumption and its consequences, then rewrite into a plan **fully protecting data, schemas, configurations, permissions, and decryption capability** with verifiable evidence and safe access controls.

---

**Conclusion:** A NoSQL backup and recovery plan is trustworthy only when it protects **the entire capability to rebuild the service**, not just data bytes. **Schemas, validators, indexes, migration versions, configurations/topology, identities/IAM/ACLs, TLS/secrets, and KMS/HSM encryption keys** are all recovery dependencies. Backups need manifests capturing scope, consistency points, log chains, key references, and compatibility; encryption keys must persist and remain usable from the DR environment with proper permissions—even after rotations or regional failures. A sound practice implements **least privilege, separation of duties, integrity checks, immutable copies, and restore drills** to prove backup readability, schema/permission recovery, business-state reconciliation, CDC/projection catch-up, and RPO/RTO compliance. **Never treat existing backups, an UP database process, or a green dashboard as sufficient proof that the system can recover safely.**
