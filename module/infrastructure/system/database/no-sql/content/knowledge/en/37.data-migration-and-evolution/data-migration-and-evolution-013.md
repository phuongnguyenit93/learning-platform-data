# Deleting Old Data, Retaining Necessary Copies, and Updating Operational Documentation

Finishing a **NoSQL data migration** does not simply mean routing traffic to the new cluster and seeing APIs return HTTP 200. The system may still retain data on the old cluster, keep dual-write or CDC jobs running, hold a rollback backup, carry legacy indexes or search projections, leave active credentials/secrets behind, and rely on runbooks instructing on-call engineers to troubleshoot an architecture that no longer matches reality.

**Cleaning up too early** can destroy rollback capability, lose unmigrated records, break audits, or crash a forgotten consumer. **Never cleaning up** inflates costs, increases data-exposure risks, adds operational complexity, and lets stale clients accidentally write back to an obsolete store. You therefore need a process that proves *what is no longer needed, what must be retained, and what must be updated to operate the new system safely*.

This lesson belongs to the **Data Migration and Evolution** chapter of the **Database No SQL** module, focusing on **post-cutover decommissioning and data lifecycle**: confirming the authoritative source switched, protecting required copies, deleting in controlled layers, and finalizing operational documentation alongside sign-off evidence.

> **Principle:** *Never delete just because a migration job reported success.* Delete only after **data reconciliation, read/write dependency verification, rollback and retention decisions, verified recovery drills, proper approvals, and post-deletion impact evidence**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **cutover**, **decommission**, **logical deletion**, **physical reclamation**, **archive**, **backup**, **retention**, and **rollback**.
2. Accurately identify which data, metadata, queues, logs, indexes, caches, secrets, connector offsets, and backups to retain or remove after a NoSQL migration.
3. Establish **deletion eligibility gates** based on authoritative source ownership, reconciliation, dual-write/CDC, client traffic, retention, and rollback viability.
4. Design phases of **deprecation → quarantine → verification → bounded deletion → resource reclamation**, instead of dropping an entire cluster immediately.
5. Distinguish **rollback copies**, **backups/PITR**, **audit archives**, and **rebuildable read models**.
6. Handle **tombstones, TTLs, compaction, replication, cached copies, snapshots, immutable backups, and privacy deletion requests**.
7. Understand differences across MongoDB, Cassandra/ScyllaDB, Redis, DynamoDB, Cosmos DB, and Elasticsearch/OpenSearch during cleanup.
8. Author and validate **conditional change/deletion plans, dry runs, approvals, audit trails, and rollback/forward-recovery contingencies**.
9. Update **architecture diagrams, SOPs/runbooks, on-call dashboards, alerting, IAM, IaC, backup policies, and ownership** to match the new system.
10. Design **tests, exercises, and acceptance checklists** for cleanup without triggering data incidents.

## 2. Running Scenario: Moving Order Service to a New NoSQL Store

Suppose the engineering team just migrated a Java Order Service from an old datastore to a new NoSQL architecture. This scenario does not imply two specific vendor products; the logic applies whenever changing clusters, key designs, schemas, regions, or engines.

~~~text
BEFORE MIGRATION
 Java Order API ----read/write----> Legacy Orders Store
    |                                 |
    +-- search index/caches            +-- backups/CDC

DURING MIGRATION
 Java Order API --primary?--> Old Store
               --shadow-->   New Store
                     CDC backfill/replay
                     reconcile counts, versions, deletes

EXPECTED POST-CUTOVER
 Java Order API ----read/write----> New NoSQL Store
    |                                 |
    +-- new indexes/caches             +-- new backup/PITR
 Old Store: read-only / quarantined / retired?
~~~

**Business objectives** (illustrative):

- All new order writes have only one declared authority.
- Confirmed pre-cutover orders are neither missing nor overwritten.
- Payment, refund, and idempotency records stay accurately linked.
- No stale client can silently fork a "shadow data branch" outside the authoritative store.
- A viable recovery/rollback plan exists across the agreed window.
- Regulated records are preserved; expired data is deleted per policy.
- On-call runbooks describe **current read/write paths**, no longer telling responders to patch the legacy cluster.

### 2.1. Illustrative Transition Timeline

~~~text
D0  Backfill and baseline reconciliation
D1  Dual-write/shadow read for testing
D2  Shift read path to new system
D3  Switch write authority to new system
D4  Stop dual-write/old CDC when safe
D5  Place legacy store into read-only/quarantine
D6  Rollback window closes + retention/approval gates
D7  Delete legacy data/resources per plan
D8  Post-deletion checks and finalize operational docs
~~~

Day numbers are **illustrative**, not recommended durations. Systems with long-term compliance obligations may retain archival copies for years; others may purge earlier when policy allows.

### 2.2. Why "Migration Successful" Is Not Enough to Delete

Cases missed by API smoke tests alone:

- An overnight batch consumer still reads the old database.
- A billing reconciliation job runs only at month-end.
- A low-activity tenant was skipped by a partition filter during migration.
- Deletes/tombstones were not replayed, so deleted records reappear in the new store.
- New-cluster snapshots have never been test-restored; only legacy backups remain proven.
- App code changed everywhere except one forgotten region's deployment.
- Legacy outbox/CDC offsets still hold an unprocessed backlog of events.
- Legacy backups contain records subject to legal erasure orders without a deletion replay policy.
- On-call runbooks still reference restarting or updating legacy endpoints.

Therefore, **deletion decisions must rest on operational and data evidence**, never a boolean `"migrationDone"` flag.

## 3. Terminology to Distinguish

| Term | Meaning | Does Not Automatically Mean |
| --- | --- | --- |
| **Cutover** | Shifting client traffic/authority to target | Old data is safe to delete |
| **Source of truth** | Store governing authoritative writes | All other copies hold zero value |
| **Decommission** | Stopping service and tearing down old infra | Data was safely erased |
| **Quarantine** | Isolating legacy store from ordinary traffic | Retention obligations satisfied |
| **Archive** | Long-term storage for compliance/retention | Instant restore as a live DB |
| **Backup/PITR** | Recovery artifacts up to a supported point | Queryable copy for ad-hoc reads |
| **Rollback copy** | Copy/snapshot enabling retreat to old architecture | No logs/cutover replay needed |
| **Soft delete** | Writing a marker to hide or flag deletion | Physical bytes reclaimed |
| **Hard/logical delete** | Deletion command in API/storage semantics | Every replica/backup physically wiped |
| **Physical reclamation** | Freeing storage bytes via compaction/GC/purge | Running `DELETE` alone frees SSD space |
| **Retention** | Mandatory preservation window and scope | Permission to keep everything forever |
| **Legal hold** | Legal/audit obligation freezing deletion | Exemption from security policies |
| **Tombstone** | Marker/logical state preventing resurrection | Safe to purge immediately |
| **Fencing** | Blocking stale writers/leaders from claiming authority | Flipping DNS alone |

### 3.1. "Deleted" Spans Multiple Layers

~~~text
Application: data is no longer displayed
Database API: DELETE acknowledged
Replica set: replicas received/applied change
Storage engine: tombstones/obsolete files reclaimed
Backups: retention/deletion policies applied
External copies: cache/search/analytics/blob/exports handled
Credentials: clients no longer hold read/write rights on legacy source
~~~

Compliance mandates for "data erasure" may differ from dropping a database namespace; explicitly define **scope and verification criteria**.

### 3.2. Cleanup Does Not Mean Immediate Destruction

The proper sequence is usually:

~~~text
Mark no longer authoritative
  -> fence writers
  -> preserve required artifacts
  -> prove zero remaining dependencies
  -> execute bounded deletion
  -> verify physical/resource cleanup
  -> store evidence/audit
~~~

Exact steps vary by asset type, yet the **burden of proof before deletion** remains universal.

## 4. Authoritative Source and Cutover Epoch

First, establish: **after cutover, who holds permission to accept writes?**

### 4.1. Single Write Authority at Any Moment

A safe pattern for domains requiring strict ordering:

~~~text
Before epoch E42:
  authoritative source = LEGACY

At controlled cutover:
  stop/admit-drain writes as required
  reconcile last committed legacy position L0
  activate NEW as authority
  increment authority epoch to E43

After epoch E43:
  authoritative source = NEW
  legacy refuses all business writes
~~~

If a system is intentionally active-active, a different conflict/merge authority protocol is required. Never declare "old is retired" while clients can still commit writes to the old store.

### 4.2. Dual-Write Must End Conditionally

Dual-write helps during transition yet introduces tricky failure modes:

~~~text
Write to new succeeds.
Write to old times out but actually committed.
Application retry duplicates a side effect.
```

Before disabling dual-write and deleting old data, verify:

- Protocol and ordering across both write paths.
- Resolution of any `UNKNOWN` or out-of-order writes.
- Preservation of idempotency keys and `operationId`s.
- Completed backfill and reconciliation.
- CDC/change replay caught up to an explicit boundary.
- No standby jobs relying on legacy write ACKs.

### 4.3. Epochs and Fencing Prevent Ghost Writes

A Java client running an old build may still point a pooled TCP socket at the legacy store across DNS cutover. Deleting old records while leaving legacy writes open causes records to **reappear in the old store** or create divergent history branches.

Engine-dependent controls:

- Revoke write roles from legacy clients.
- Drop inbound routes / deny legacy write traffic at the network layer.
- Rotate/retire endpoints and bump fencing tokens.
- Disable legacy connectors/producers after a verified checkpoint.
- Enforce generation/authority-version checks at the business commit layer.
- Alert on any attempted legacy write.

### 4.4. Writes With Initially Unknown Outcomes

If a client times out right at cutover, its write may have committed on legacy before fencing closed. Keep `operationId` and source logs / idempotency ledgers to reconcile **every admitted operation**. Never assume timeouts always failed to commit.

### 4.5. Read Traffic Must Also Be Verified

Blocking writes is not enough. A quarterly report job may still read from the legacy source. Inventory:

~~~text
online API reads
scheduled batch/exports
ad-hoc analytics/reporting
fraud/compliance tooling
search indexing
CDC connectors
backups
on-call/admin scripts
regional/tenant-specific clients
```

Never conclude "zero reads" from 24 hours of metrics when a billing job runs monthly.

## 5. Classifying Assets Before Deciding Retain vs. Delete

Never start with `DROP DATABASE`. Build an **inventory map** assigning an owner and disposition per component:

| Category | Example | Appropriate Disposition |
| --- | --- | --- |
| Source data | Legacy Orders/OrderItems | Quarantine, then delete after gates |
| New authoritative data | New Orders database | **Keep, protect with backups/PITR** |
| Change history | WAL/oplog/CDC segments | Retain per rollback/replay/retention needs |
| Idempotency/ledgers | Payment keys, refund/audit events | Retain per invariants and regulations |
| Deletes/tombstones | Delete markers, TTL metadata | Retain until replays/replicas converge safely |
| Backup snapshots | Full, incremental, PITR chains | Retain per RPO/retention/legal hold |
| Read-only archives | Audit exports, immutable objects | Retain bounded and secured |
| Secondary indexes | Old DB indexes | May drop alongside DB after cutoff |
| Search indexes | Legacy OpenSearch index | Rebuild / switch alias before deletion |
| Caches | Old Redis keys/namespaces | Rotate namespace, expire per policy |
| Object files | Invoice/blob versions | Retain per DB references and retention |
| Queues/CDC | Broker topics, connector offsets | Drain/stop/checkpoint per retention |
| Config/security | IAM, secrets, allowlists, DNS | Revoke with dependency verification |
| IaC/automation | Helm/Terraform, jobs, pipelines | Remove code/resources after review |
| Runbooks/alerts | On-call guides, old dashboards | Update prior to decommission |

### 5.1. Three Clear Dispositions per Asset

**KEEP:** actively authoritative, needed for rollback, or under retention mandate.

**ARCHIVE:** removed from live serving, retained in retrievable/restorable cold storage per policy.

**DELETE:** zero dependencies left, verified evidence complete, outside retention/holds, and formally approved.

Some assets can be **REBUILD** rather than KEEP—for instance, a search index rebuildable from the source. Document exact tooling, duration, and dependencies so RTO is never underestimated.

### 5.2. Decision Record Accompanied by Rationale

~~~yaml
asset: "legacy-orders-collection"
assetType: "source-data"
owner: "order-platform"
authorityAfterCutover: false
activeReadersObserved: 0
activeWritersObserved: 0
verificationWindow: "covers normal + monthly jobs"
reconciliationEvidence: "run-2026-11-14"
rollbackWindowEnds: "date-from-approved-policy"
legalHold: false
backupManifestRef: "immutable-reference"
decision: "QUARANTINE"
nextGate: "explicit-delete-approval"
~~~

This is an **illustrative governance record**, not an executable deletion YAML. `activeReadersObserved=0` is meaningful only when backed by **real telemetry sources over a sufficiently long observation window**.

## 6. Minimum Preconditions Before Deleting Old Data

A **deletion gate** may require every condition below simultaneously:

1. **Cutover accepted:** new authority handles writes per contract; legacy source fenced.
2. **Reconciliation complete:** target datasets and version/delete semantics satisfy signed acceptance rules.
3. **CDC/backfill complete:** zero missing or unknown change ranges awaiting replay.
4. **Read/write paths verified:** zero legitimate clients remain dependent on the legacy dataset.
5. **Rollback/forward recovery settled:** rollback horizon elapsed, or backup/log recovery is proven independently.
6. **Backups/retention ready:** retained copies carry manifests and passed restore drills.
7. **Compliance/privacy cleared:** legal holds, retention clocks, and erasure requests applied.
8. **Dependencies migrated:** search, caches, reports, blob refs, broker consumers, IAM, and IaC transitioned.
9. **Change approval recorded:** scope, timing, operator, reviewer, owner, and blast radius explicit.
10. **Verification and stop conditions wired:** dry-run checked, progress/error budgets set, abort path ready.

If any gate fails, keep the status **BLOCKED/QUARANTINED**—never transition to DELETED automatically.

### 6.1. "Deletable" Is Not One Global Condition

Decisions diverge per asset:

~~~text
Delete old search index?      Maybe, after alias cutover and rebuild proof.
Delete old source records?    Later, after reconciliation/rollback/retention.
Delete old KMS key?           Potentially much later; old backups may need it.
Delete old CDC offsets?       Only after no consumer/replay dependency.
Delete tombstones?            Let engine retention/compaction rules decide.
Delete old Terraform state?   No, may still manage other live resources.
~~~

### 6.2. Separate Deletion Authority From Job Credentials

Having a service account with `DELETE` privileges **does not mean an operator is authorized to delete**. Execution permissions and change approval must stay separate—especially for irreversible operations.

## 7. Reconciliation Before Removing the Legacy Source

**Reconciliation** proves target completeness and accuracy after migration. Running `COUNT(*)` or counting documents is only a preliminary signal.

### 7.1. Four Levels of Reconciliation

**Level 1 — Coverage**

- Which collections, tables, tenant IDs, and key ranges migrated?
- Were anomalous documents/keys filtered or skipped?
- Are deletes, tombstones, and TTL records within scope?
- Were any data sources or regions omitted?

**Level 2 — Identity and Version**

- Do key identities match or follow a deterministic mapping?
- Are duplicate records from retries absent?
- Do generations, versions, and ETags map accurately?
- Are partition/schema-key transformations deterministic?

**Level 3 — Values and Invariants**

- Are statuses, amounts, timestamps, arrays, nulls, and numeric precision intact?
- Do payment ledger aggregates balance?
- Are unique constraints and idempotency semantics preserved?
- Do external invoice/blob references resolve?

**Level 4 — Operational Behavior**

- Do API reads/writes meet SLOs and consistency contracts?
- Are CDC, outboxes, and consumers free of gaps?
- Can target backups and PITR actually restore?
- Do batch jobs, month-end close, and downstream reconciliation jobs pass?

### 7.2. "Equal Counts" Can Still Be Completely Wrong

Suppose legacy holds 1,000 Orders and target also holds 1,000, yet target is missing 10 live Orders while holding 10 already-deleted Orders. Counts match, yet **the data diverges**.

### 7.3. Compare Across a Valid Boundary

If the source keeps receiving writes during verification, comparing counts at two unaligned timestamps causes false positives/negatives. Use a consistent cut:

~~~text
Legacy committed cut: L5000
Migration/checkpoint:   applied through L5000
Target snapshot:        includes all effects through L5000
Reconciliation:         compare data state for same logical cut
~~~

In multi-shard systems, log positions are not unified; use a source-specific watermark or transaction consistency protocol rather than an illusory scalar `L5000`.

### 7.4. Layered Comparison Strategy

To avoid prohibitively expensive full scans:

1. Compare counts per tenant, shard, day, and status at a consistent cut.
2. Compare stable key sets / hashed partition ranges.
3. Compare canonicalized payload fingerprints where semantics allow.
4. Run risk-weighted sampling covering edge cases.
5. Run exhaustive comparison for payments, ledgers, critical balances, and mandatory invariants.

Never treat clean samples as absolute proof that no records were dropped. Confidence must match failure consequences.

### 7.5. Canonicalization Across Schema Changes

If legacy stored `priceDecimal=12.30` while target stores `priceMinorUnits=1230`, raw JSON bytes differ despite identical business meaning. Canonicalize first:

~~~text
Legacy document -> canonical business representation
New document    -> canonical business representation
Compare key identity + normalized payload + version meaning
~~~

For currency, use exact decimals or integer minor units—**never unguarded binary floating point**.

### 7.6. Deletes and Absence

Reconciling only present keys fails to detect stale records that were deleted on the source. Run delete-history/tombstone audits or full keyset diffs at the same boundary. For TTLs, define exact evaluation times and expiration rules.

### 7.7. Never Delete Before Resolving Mismatches

Even an unexplained mismatch on a quiet customer could represent critical data. Track decisions explicitly:

| Mismatch Class | Decision |
| --- | --- |
| Differing schema transform, business equivalent | Document normalization rule and test |
| Missing target record | Recopy/replay and re-verify |
| Target stale version | Check causal version and catch up |
| Target extra deleted record | Replay tombstone with version guard |
| Duplicate payment | Block deletion; reconcile domain ledger |
| Unknown source write outcome | Inspect `operationId` and commit logs |

Never "fix" mismatches by shrinking verification scope until charts turn green.

## 8. The Rollback Window and Closure Gates

The **rollback horizon** is the window during which reverting to the old store remains contractually and technically viable based on how state is preserved.

### 8.1. Keeping the Old Database Alive Does Not Guarantee Rollback

Suppose cutover occurred on D3, and from D3 to D7 writes went solely to the new store. By D7, legacy holds a D3 snapshot missing four days of orders. **Switching DNS back to legacy is not a safe rollback.**

Real rollback requires:

- Backward sync from new to legacy under a valid protocol.
- Complete history replay following domain semantics.
- Reconciling writes, deletes, idempotency, and conflicts.
- Validating compatible application and schema versions.
- Fencing the new authority when reverting.
- Verifying data, traffic, and SLOs.

Without a backward path, "keeping the old cluster for rollback" is a **false safety assumption**; instead plan forward recovery or restore paths.

### 8.2. Levels of Rollback Capability

| Level | Rollback Path | Limitation |
| --- | --- | --- |
| L0 | Revert reads only; writes remain on new | Not full business rollback |
| L1 | Old DB stays current via dual-write/CDC | Bound by consistency/conflict protocols |
| L2 | Restore legacy snapshot + replay new deltas | Needs reverse transform and complete history |
| L3 | Immutable archive for forensics/audit only | Not a fast production rollback |
| L4 | Zero old data kept; forward-fix target only | Requires explicit approval |

### 8.3. Gate to Close the Rollback Window

Before closing, verify:

1. Business owner agrees migration is complete.
2. A representative business cycle elapsed (day, week, month as required).
3. Zero unresolved reconciliations remain.
4. Migration-related production incidents are closed.
5. Target backups/PITR passed restore drills.
6. Recovery from target loss no longer relies exclusively on the old live DB.
7. All critical clients and batch jobs use the target.
8. Retention obligations for legacy data are classified.
9. Operations, security, and compliance sign off.

### 8.4. Rollback Window Does Not Equal Retention

Rollback may close after 14 days while audit retention runs for years. You can then **decommission the expensive live legacy cluster** while keeping appropriate archives/backups instead of paying for a live DB for years.

### 8.5. Past Rollback Horizon While Under Legal Hold

Never delete records or archives under legal hold simply because rollback closed. Equally, a legal hold does not authorize reusing the data for other purposes; enforce strict access controls, security, and hold-release procedures.

## 9. Which Copies to Keep: Live Copy, Immutable Archive, Backup/PITR, or Read Model?

### 9.1. Live Legacy Copy

Keeping the old cluster running helps short-term troubleshooting, yet incurs:

- Licensing, compute, storage, and network costs.
- Ongoing security patching, backups, and monitoring.
- Risk of accidental client reads or rogue writes.
- Growing divergence from the authoritative store.

Enforce **read-only quarantine, an owner, and a sunset date**; if active backward sync is needed, track its correctness and cost separately.

### 9.2. Immutable Archive

Archives fit when you need:

- Audits and forensics.
- Regulatory retention compliance.
- Rare historical lookups.
- Cutover audit evidence.

However, an archive **is not automatically a restore-ready database**. Include schemas, serializer versions, manifests, checksums, indexes/catalogs, and tested retrieval tools if data might be queried years later.

### 9.3. Backup / PITR

Backups recover the **new authoritative store** or a **legacy snapshot** to a defined recovery point. They require:

- Unbroken base + incremental/log chains.
- Available decryption keys.
- Engine version compatibility.
- Tested restore drills.
- Appropriate retention and failure-domain isolation.

Never keep an untested `.tar.gz` and promise you can bring the old cluster back online.

### 9.4. Search, Caches, and Read Models

When rebuildable from an authoritative store, keeping long-term historical copies is optional—provided you keep:

- Index mappings and schemas.
- Rebuild jobs and transform versions.
- Source watermarks and replay windows.
- Documented rebuild RTO estimates.

If a search index holds manual annotations stored nowhere else, it **is not purely rebuildable derived data**.

### 9.5. Reconciliation Evidence Copies

Samples, manifests, and hash sets prove migration accuracy, yet **hashes never replace raw data needed for recovery**. Keep minimal necessary evidence without scattering raw PII across logs and spreadsheets.

## 10. Designing Purpose-Driven Retention Policies

A thorough retention policy defines:

~~~text
Dataset/asset classification
Business owner
Purpose of retention
Legal/compliance basis
Start and end of retention clock
Legal hold exceptions
Backup/PITR dependency
Privacy deletion handling
Allowed access/region
Deletion method and evidence
```

### 10.1. Different Retention Clocks

- Age of the business record (`createdAt`, `closedAt`).
- Contract end date.
- Migration cutover date.
- Snapshot/backup creation timestamp.
- Legal hold release date.
- Log archive horizon required for PITR.

Never blindly apply "delete everything 30 days after migration."

### 10.2. Example Policy Matrix (Not Legal Advice)

| Asset | Purpose | Suggested Handling |
| --- | --- | --- |
| Legacy live Orders | Short-term rollback | Read-only; retain until rollback closure gate |
| Immutable cutover snapshot | Migration audit | Retain per approved retention schedule |
| New DB full/PITR backups | Operational recovery | Follow target RPO/RTO and backup policy |
| Old WAL/oplog archives | Boundary reconstruction | Keep full chains; expire per dependencies |
| Payment ledger | Regulatory/accounting | Independent financial policy, never cache TTL |
| Temporary backfill files | Migration staging | Delete post-reconciliation with zero holds |
| Old Redis cache namespace | Derived data | Expire after cutover/rollback gate |
| Personal data in exports | Sensitive PII | Purge or restrict access per privacy policy |
| KMS keys for retained backups | Decryption dependency | Retain decrypt capability until backups expire |

**Do not infer fixed day counts from this table.** Actual retention windows require policy and legal approval.

### 10.3. Retention Is Not Just Counting Days

If incremental backup `I5` depends on full backup `F1`, deleting `F1` at "day 30" breaks `I5` completely. Expiration requires a dependency graph:

~~~text
Active restore point
  -> required baseline
  -> log/incremental segments
  -> metadata/manifest
  -> encryption keys
  -> external object versions
~~~

### 10.4. Key Destruction Can Render Backups Useless

Before disabling an old KMS key, inspect every retained backup and archive referencing it. Either re-encrypt/migrate keys under supported procedures or retain tightly controlled decrypt access. Never stash plaintext keys beside archives "for convenience."

### 10.5. Privacy-Driven Deletions

Upon a valid erasure request, you may need to erase or restrict data across:

- The old live store.
- The new live store.
- Search, index, and analytics projections.
- Caches.
- Exports, archives, and backups per obligations and legal exemptions.
- CDC/broker logs within retention.
- External object blobs.

For immutable backups, policies often combine bounded retention, strict access controls, cryptographic erasure where valid, and **replaying a deletion suppression ledger before reactivating restored data**. Consult applicable legal/privacy policies—no single technique fits every jurisdiction.

### 10.6. Storage Reclamation Is Often Asynchronous

NoSQL engines use snapshots, reference counting, compaction, tombstones, and TTL sweeps. A successful `DELETE` does not immediately free SSD space. Track **logical deletions** and **physical bytes reclaimed** independently.

## 11. Archive Manifests and Preservation Evidence

An archive manifest can capture:

~~~yaml
archiveId: "orders-legacy-epoch42"
sourceSystem: "legacy-orders-cluster"
sourceRegion: "region-a"
authorityEpoch: "E42"
snapshotCut:
  sourcePosition: "opaque-committed-position"
createdAtUtc: "2026-11-14T09:00:00Z"
datasets:
  - "orders"
  - "order_items"
  - "payment_idempotency"
representation:
  format: "engine-supported-export-or-snapshot"
  schemaBundle: "orders-schema-v4"
artifacts:
  - uri: "private-archive://orders/object-0001"
    sha256: "calculated-not-placeholder-in-real-manifest"
dependencies:
  logChainManifest: "chain-epoch42"
  encryptionKeyRef: "kms-private-ref"
  objectVersionCatalog: "invoice-object-versions"
retention:
  policyId: "approved-policy-reference"
  legalHold: false
  expiresAt: "approved-date-not-auto-guessed"
recovery:
  drillId: "restore-drill-2026-11-14"
  lastVerifiedAt: "2026-11-14T10:00:00Z"
ownership:
  dataOwner: "order-platform"
  securityApprover: "authorized-role"
~~~

**This metadata is illustrative**, not proof of a valid real archive. Populate and verify every field rather than leaving placeholders, and keep secrets/PII out of general manifests.

### 11.1. Source Lineage Prevents Wrong-Backup Restores

A raw file named `orders-backup.zip` cannot tell you:

- Did it come from the old source or the new target?
- Before or after the cutover epoch?
- Before or after a rollback?
- Are incremental logs intact?
- Is it under legal hold?

Manifests carrying source identity, cuts/watermarks, and ownership prevent restoring or deleting the wrong dataset.

### 11.2. Test Restores, Do Not Rely on Checksums Alone

Matching SHA-256 hashes prove bytes did not corrupt in storage; they **never prove semantic completeness**. Test-restore into an isolated environment and check schemas, rows, deletes, external object refs, roles, and invariants.

### 11.3. Never Keep Live Clusters Forever Out of Fear of Restores

If archives or backups fail restore tests, the fix is to **repair and validate backup recovery**, not leave an unpatched legacy cluster running indefinitely.

## 12. Cleanup Sequence: From Reversible Changes to Irreversible Ones

A staged strategy:

~~~mermaid
flowchart TD
    A["Inventory & reconcile"] --> B["Fence old writes"]
    B --> C["Disable old reads/dependencies"]
    C --> D["Quarantine / read-only old resource"]
    D --> E["Preserve verified backup/archive"]
    E --> F{"Rollback/retention/compliance gates met?"}
    F -->|No| H["Keep with owner, expiry and monitoring"]
    F -->|Yes| G["Approve scoped deletion"]
    G --> I["Dry-run / bounded deletion"]
    I --> J["Verify deletion and no regressions"]
    J --> K["Reclaim infra, revoke access, close docs"]
~~~

Depending on the engine, archives may need to be taken **before or during cutover**, not solely after quarantine. The diagram emphasizes ensuring **preserved data and verified evidence exist before destructive steps**.

### 12.1. Stage A — Stop Routing Live Traffic to Legacy

- Update routing configs for readers and writers.
- Retire old feature flags once rollout hits 100%.
- Tag the legacy database as **not authoritative**.
- Instrument dashboards detecting any client still touching legacy.

This stage is easiest to undo, yet still requires preventing dual authority.

### 12.2. Stage B — Fence Writes at the Source

Removing app writes in code is insufficient; enforce fencing at server/IAM/network tiers:

~~~text
Old database client role: READ_ONLY or DISABLED
Old write API endpoint: fenced
Old producer/connector: stopped after checkpoint
Legacy write attempts: alarm, not silently ignored
~~~

Alert on every blocked attempt to flush out forgotten clients. Keep log visibility active during observation.

### 12.3. Stage C — Quarantine

Quarantine typically involves:

- Holding the dataset read-only inside an isolated account/VPC.
- Blocking public application routes.
- Enabling audit logging on all reads.
- Maintaining backups and decryption keys per retention.
- Recording an owner, monthly cost, and target retirement date.

Never confuse quarantine with an immutable backup: a read-only live cluster can still suffer storage corruption, credential loss, or accidental admin edits.

### 12.4. Stage D — Clean Rebuildable Dependencies

Once authority stabilizes, retire **legacy cache namespaces, shadow-read jobs, and old search aliases/indexes** per runbook and rebuild proof. Do not delete legacy source data simultaneously, so impacts remain isolated.

### 12.5. Stage E — Delete Data and Reclaim Infrastructure

Only after every gate clears:

- Delete an explicitly bounded scope; zero unreviewed wildcards.
- Use engine-supported APIs and tools.
- Enforce rate limits, timeouts, and stop conditions.
- Verify logical deletions and reclaimed storage/cost.
- Decommission credentials, network paths, compute, storage, and obsolete alerts in dependency order.

### 12.6. Stage F — Close the Migration Program

Finalize:

- Data retention and erasure records.
- Backup/recovery ownership.
- Updated architecture diagrams and runbooks.
- New alert thresholds and SLO baselines.
- On-call handoff and drills.
- Final decommission change record.

## 13. Selective Deletion and Blast-Radius Control

Deletion operations carry vastly different scopes:

~~~text
Delete 200 expired trial sessions in one tenant.
Drop legacy search index after alias switch.
Delete one unused collection.
Delete a table.
Delete an entire cluster/account.
Destroy an encryption key used by retained backups.
~~~

**Scope and recoverability vary dramatically**—never govern them all under one generic approval workflow.

### 13.1. Lock Down an Immutable Delete Scope

A plan should declare:

~~~yaml
planId: "cleanup-legacy-order-2026-11-14"
environment: "production"
sourceClusterId: "legacy-order-cluster-immutable-id"
targetNamespace: "orders_legacy_v1"
targetGeneration: "migration-epoch-42"
operation: "delete-approved-legacy-records"
eligibleFilter:
  migrationStatus: "VERIFIED"
  sourceAuthority: "NOT_AUTHORITATIVE"
  retentionExpiresBefore: "approved-cutoff"
expectedMaximumCount: 50000
batchSize: 100
mode: "DRY_RUN"
approvalRecord: "change-ticket-id"
rollbackEvidence: "verified-backup-manifest"
~~~

This is a **decision template**, not a script to run verbatim. Production tools must check cluster identity/namespace via authoritative APIs, authorization, and runtime guards.

### 13.2. Avoid Overbroad Filters

Unsafe example:

~~~javascript
// Anti-pattern: missing tenant, generation, and retention guards.
db.orders.deleteMany({})
~~~

Syntactically valid commands can cause **business catastrophes**. In production, forbid tools from running `deleteMany({})` without explicit data-scope fencing.

### 13.3. Is a Filter Safe When Data Keeps Changing?

Suppose a dry run matches 50,000 keys, and right before deletion a stray job writes a new key matching the same prefix. Executing by prefix wipes the brand-new record.

Mitigations:

- **Snapshot the exact eligible ID list** at a consistent cut.
- Bind deletions to a specific generation / authority epoch.
- Use conditional deletes checking expected `version`/`ETag` where supported.
- Fence all writers on the retiring namespace.
- Enforce a hard maximum deletion cap.
- Persist an audit trail of actual deleted IDs and counts.

### 13.4. Check Before, During, and After Every Batch

~~~text
PRE:
  approval valid
  cluster identity and environment match
  asset state QUARANTINED
  backup/retention gate valid
  expected set of IDs selected
  count <= approved limit

EACH BATCH:
  no new legacy writes
  data/source identity unchanged
  delete only approved IDs/versions
  rate/errors within budget
  checkpoint durable

POST:
  actual deletes matched approved scope
  remaining data matches retained set
  new source and business operations healthy
  audit record stored
~~~

### 13.5. Batch Deletion vs. Drop

**Batch deletion** bounds rate and scope, yet generates tombstones, WAL writes, index updates, and replication load. **Dropping a collection/table/index** frees logical namespaces faster, yet wipes the entire scope irrevocably outside full restores.

Neither is universally superior; choose based on engine mechanics, concurrent workload, and tenant isolation.

### 13.6. Stop Conditions

A cleanup job must halt automatically whenever:

- Cluster/account identity diverges from the plan.
- Any unexplained legacy write attempt occurs.
- Actual counts diverge from dry-run counts beyond tolerance.
- Any key falls outside approved scope.
- Auth, consistency, or conditional conflict errors appear.
- Source/target p99 or error rates breach SLO thresholds.
- Backup/restore readiness becomes invalid.
- Legal hold or retention flags change.
- Physical reclamation drives excessive compaction/storage load.

Never keep pushing forward just because "we're already 80% done" once a guard trips.

### 13.7. Idempotency When Retrying Deletions

A batch may time out after deleting half its keys. Never assume a timeout meant zero deletes. Track **operation IDs, batch manifests, checkpoints, and state comparisons** to retry safely. Key-scoped idempotent deletes help, though you must still account for tombstones, TTLs, and auditing.

### 13.8. Dry Runs Must Share the Exact Selector

If a dry run uses one filter and execution runs another, counts mean nothing. Generate one **immutable selection artifact** (ID + expected version + generation), get it reviewed, and execute strictly from that artifact.

### 13.9. Never Stack Multiple Destructive Changes at Once

Dropping an old index, deleting CDC checkpoints, and purging a legacy table in one deploy makes root-cause isolation impossible on failure. Stagger change windows with verification checkpoints unless an explicit atomic mechanism demands otherwise.

## 14. Tombstones and Compaction: Deletion Is More Than `DELETE`

LSM-tree stores like Cassandra/ScyllaDB persist deletion markers (tombstones) so older SSTables or offline replicas cannot resurrect deleted values.

### 14.1. Deletion Timeline in an LSM Store

~~~text
t0 Key K v10 resides in an old SSTable.
t1 DELETE K v11 creates a tombstone.
t2 Query K returns absent per visibility semantics.
t3 Tombstone is replicated/repaired as needed.
t4 Compaction/GC reclaims obsolete data per rules.
```

A query returning absent after `t1` **does not mean disk bytes were reclaimed at `t1`**.

### 14.2. Dropping Tombstones Too Early Is Dangerous

If replica A applied delete `v11` while offline replica B still holds `v10`, dropping the tombstone on A before B repairs/syncs risks **resurrecting `v10`** during future reads or repairs. Tune `gc_grace_seconds`, repair schedules, and retention cleanly—never drop grace periods to zero just to reclaim disk faster.

### 14.3. TTL Expiration Also Generates Cleanup Load

TTLs behave very differently across Cassandra, DynamoDB, Cosmos DB, Redis, and MongoDB:

- "Expired by timestamp" rarely means instant physical deletion.
- Background TTL sweepers can lag under heavy load.
- Expirations can emit tombstones or replication traffic.
- Existing snapshots/backups still contain older versions.

Whenever business rules require **hiding expired records immediately after time X**, filter on `expiresAt` along the read path rather than trusting background TTL reclamation alone.

### 14.4. Row-by-Row Mass Deletes Can Backfire

A huge key-by-key delete in a wide-column store causes:

- Tombstone accumulation.
- Read amplification and scan latency spikes.
- Heavy compaction pressure.
- Replication backlogs.
- Slow recovery of free disk space.

In many cases, dropping an entire retired table or rotating time-bucketed/TTL partitions via supported engine procedures works better—**provided the whole namespace is eligible**.

### 14.5. Search Index Segment Deletions

Elasticsearch/OpenSearch merges segments asynchronously; document deletes add deletion markers without immediately reclaiming disk, whereas **deleting an entire index** works differently. Never run aggressive `forcemerge` on a hot production cluster just to reclaim space without sizing disk and I/O headroom first.

### 14.6. Backup Snapshots Pin Physical Files

Files unreferenced by live queries may still be pinned by incremental snapshots or backup chains. Storage GC must honor **referenced artifacts**; deleting a file pinned by a snapshot corrupts recovery.

### 14.7. Slow Space Reclamation Does Not Equal Failed Deletes

Track independently:

~~~text
Logical selected/deleted count
Read visibility (should be absent)
Replication/tombstone apply
Compaction/GC progress
Storage bytes reclaimed
Backup repository retained bytes
```

Never loop `DELETE` jobs repeatedly simply because disk usage has not fallen yet.

## 15. Shutting Down Shadow Reads, Dual-Write, and CDC in Order

### 15.1. Shadow Reads

Shadow setups compare legacy and target while serving users from one path. Before shutting them off:

- Do mismatch rates and error budgets meet targets?
- Were all traffic shapes, tenants, and regions covered?
- Must recorded sensitive payloads be purged or retained per policy?
- Is shadow read load on legacy still tracked?

After turning shadow reads off, legacy read QPS drops, though **it will not hit zero if batch jobs remain**.

### 15.2. CDC Pipelines

Before deleting connectors and offset state:

1. Record committed source high-watermarks per stream/partition.
2. Confirm target durably applied up to that boundary.
3. Reconcile late events and deletes.
4. Stop producers/connectors cleanly per runbook.
5. Fence new source writes.
6. Retain offsets and manifests per rollback/recovery policy.
7. Delete connectors and backlogs once replay dependencies vanish.

`consumer lag = 0` alone never guarantees completeness if events were skipped or dropped earlier.

### 15.3. Dual-Write

If legacy kept receiving writes via dual-write until cutover, enforce **drain → fence → checkpoint**. Never purge the old store before proving every acknowledged write exists in the target.

### 15.4. Retry Queues and Dead-Letter Queues

DLQs holding failed messages often represent **unfinished business work**. Before purging:

- Audit message counts, event IDs, and business outcomes.
- Replay/reconcile or obtain explicit sign-off to discard.
- Export dead-letter audit evidence if policy requires.
- Never purge simply because "we migrated pipelines."

### 15.5. Outboxes and Inboxes

Outboxes hold committed-but-unpublished events; inbox/dedup tables hold payment idempotency keys. When deleting an old DB, verify **the new idempotency path** carries every required historical `operationId`. Dropping dedup history prematurely turns routine retries into double charges.

### 15.6. Reprocessing Risk After Cleanup

Restoring an archived legacy cluster later can wake up legacy connectors that re-emit old epoch events. Isolate recovered environments with **distinct recovery generations, namespace guards, disabled brokers, and idempotency policies**—never wire a restored legacy node straight to production brokers.

## 16. MongoDB: Old Collections, Indexes, TTLs, Change Streams, and Backups

In MongoDB, migrations involve collection redesigns, shard-key changes, replica-set/cluster moves, or region shifts. Cleanup must fit **deployment topology and data ownership**.

### 16.1. `deleteMany` vs. `drop`

- `deleteMany(filter)` removes matching documents while driving write, index, oplog, and replication work.
- `drop()` removes an entire collection and its structures per engine semantics.
- `dropIndexes()` drops specified indexes only, risking slow queries or dropped unique constraints if clients still rely on them.
- `dropDatabase()` carries the widest blast radius.

Never call `drop()` when only certain tenants or epochs inside a shared collection qualify for cleanup.

### 16.2. Preview Before Deleting

Read-only preview example in an **authorized environment**:

~~~javascript
const scope = {
  migrationEpoch: "E42",
  state: "RETIRED",
  retentionHold: { $ne: true }
};

const sample = db.legacyOrders
  .find(scope, { _id: 1, version: 1, migrationEpoch: 1 })
  .limit(20)
  .toArray();

const plannedCount = db.legacyOrders.countDocuments(scope);
printjson({ plannedCount, sample });
~~~

This is a **preview**, not authorization. If underlying records mutate, counts shift between preview and delete. For production deletions, freeze exact IDs/versions/generations via dry-run manifests and conditional guards.

### 16.3. TTL Indexes Are Not Hard Deadlines

MongoDB's TTL background thread runs periodically; expired documents can remain readable briefly past expiration. When business logic forbids serving records after `expiresAt`, enforce that filter in queries rather than relying solely on the TTL index.

### 16.4. Oplog and Change Streams

If downstream connectors watch change streams on legacy collections, `drop`/`delete` generates invalidate/delete events per engine semantics. Drain and stop connectors cleanly at checkpoints before modifying namespaces. Change streams alone do not replace archives or PITR once oplog retention expires.

### 16.5. Snapshots and Atlas Backups

Dropped collections still live inside retained snapshots. Deleting live data does not scrub historical backup generations; equally, expiring snapshots does not touch live collections. Govern **backup lifecycles and recovery requirements** separately.

### 16.6. Sharded MongoDB

Confirm no chunk migrations or resharding are underway on the namespace. Never drop collections directly on individual shard primaries—config servers, routers (`mongos`), and distributed metadata require cluster-level operations.

### 16.7. User and Role Cleanup

Once clients stop reading legacy, revoke client roles and credentials. Keep a separate, audited recovery role if archive/backup restore drills still need read/decrypt access rather than reusing application write credentials.

## 17. Cassandra/ScyllaDB: Tombstones, TTLs, Token Ranges, and Snapshots

In wide-column NoSQL stores, bulk deletions trigger **tombstone and compaction pressure**. Treating wide-column deletes like instant row-store frees invites outages.

### 17.1. TTL Expiration Semantics

Expired cells/rows hide from reads logically long before SSTables compact away bytes. Tombstone and SSTable cleanup wait on grace periods, compaction, and replica health.

### 17.2. Never Lower `gc_grace_seconds` Recklessly

Tombstone retention protects offline replicas from resurrecting deleted cells during repair. Cutting `gc_grace_seconds` without matching repair cadence and outage budgets risks **data resurrection**. Align tombstone settings with topology and operational repair policies.

### 17.3. Verify Every Token Range

Migrations often move keyspaces, tables, or datacenters. Reconcile and clean up across **all token ranges and replicas**, not merely queries via one local coordinator—stale SSTable snapshots on lagging nodes can still hold old versions.

### 17.4. Table/Keyspace `DROP` vs. Partition Deletes

When an entire legacy table is retired, formal `DROP TABLE` is clean; when purging one tenant inside a shared table, `DROP` is forbidden. Check all related components too:

- Secondary indexes and materialized views.
- Cluster schema agreement.
- Commit logs and incremental backups.
- Snapshots pinning old SSTables.
- Pending repairs and compactions.
- Application query routing.

### 17.5. Snapshots Pin Physical Bytes

SSTable snapshots create hardlinks preserving physical data files. Truncating or dropping a live table may barely reduce disk usage while old snapshots linger. Check backup chains and legal holds before clearing snapshots.

### 17.6. Compaction and Cleanup Load

Heavy compaction/cleanup saturates disk I/O, network, and temporary disk space (especially under STCS/LCS headroom requirements). Stagger operations away from hot partitions and active repairs.

### 17.7. ScyllaDB and Managed Variants

Exact CLI tools, tombstone behavior, compaction strategies, and backup managers vary by distribution and version. Follow **vendor-supported decommission, snapshot-cleanup, and restore procedures** rather than assuming identical commands everywhere.

## 18. Redis: Cache Namespaces, Key Expiration, RDB/AOF, and Cluster Slots

Redis serves varied roles—derived **cache**, session store, queue/stream, or authoritative state—dictating cleanup rules.

### 18.1. When Strictly a Derived Cache

A safe namespace pattern:

~~~text
Redis old namespace: order-cache:v1:*
Redis new namespace: order-cache:v2:*

Switch application reads/writes to v2.
Monitor requests to v1.
Keep v1 until rollback horizon/TTL policy.
Remove v1 with approved bounded cleanup.
```

Never run `FLUSHALL` on instances shared across services or tenants.

### 18.2. `DEL` vs. `UNLINK`

`DEL` reclaims keys synchronously on command semantics, whereas `UNLINK` offloads memory freeing to background threads for eligible payloads. Both still mutate the logical keyspace—**accurate key selection comes first**.

### 18.3. Prefer `SCAN` Over `KEYS` on Large Production Datasets

Namespace cleanup should iterate incrementally via `SCAN` to avoid blocking the single-threaded event loop like `KEYS`. Because `SCAN` **is not a point-in-time consistent snapshot** under concurrent writes/deletes, it can emit duplicates or skip keys—requiring **writer fencing** beforehand, idempotent deletes, and bounded verification passes.

### 18.4. Redis Cluster Coverage

Hash slots distribute across multiple primary nodes; scanning only one primary misses the rest of the cluster. Use cluster-aware clients iterating all primaries/slots and handling topology shifts cleanly.

### 18.5. RDB/AOF and Memory

Deleting keys in memory does not erase old RDB snapshots; AOF rewrites follow their own lifecycle. Compliance erasure must address live keyspaces, AOF/RDB files, replicas, and archived backups.

### 18.6. Sessions and Idempotency Keys Are Not Disposable Caches

If Redis stores payment dedup keys for 90 days, flushing the old namespace early lets retried callbacks double-charge. Set retention by **business operation windows**, not the word "cache."

## 19. DynamoDB: Table Retirement, TTLs, PITR, and Global Tables

DynamoDB is fully managed, abstracting raw SSTables/replicas—yet **table/index deletions and Stream/Global Table changes** carry high operational impact.

### 19.1. Table Cleanup Checklist

Before deleting an old table:

- Verify exact table ARN, name, region, and AWS account.
- Inventory all active clients and DynamoDB Streams consumers.
- Confirm PITR/on-demand backups and run a restore drill.
- Audit IAM policies, alarms, and export jobs.
- Verify Global Tables replication members and modes.
- Obtain formal deletion approval.

Never identify `old-orders-prod` across regions solely by table name.

### 19.2. TTL Deletion Is Asynchronous

DynamoDB deletes TTL-expired items asynchronously in the background (up to service limits). If business queries must hide expired rows immediately, filter on expiration timestamps in application queries—TTL is a lifecycle aid, **not a millisecond-exact SLA**.

### 19.3. TTLs and Streams

TTL expirations can emit delete records onto DynamoDB Streams per table semantics. When downstream projections rely on deletes, test **exact stream event fields** in your setup rather than assuming uniform behavior everywhere.

### 19.4. GSI Cleanup

Dropping unused GSIs saves money, yet breaks any leftover query or report targeting that index. Audit query metrics, throttling, and code paths before removing GSIs.

### 19.5. Global Tables

In multi-region Global Tables, retiring or deleting a replica depends on replication membership, consistency, and failover policies. **Never treat a replica table in Region B as an independent backup** when deletes from Region A replicate into B automatically.

### 19.6. PITR and Table Deletion

On-demand backups and PITR retention follow distinct service rules; deleting a live table leaves on-demand backups intact per policy, whereas wiping backup vaults destroys recovery. Check service capabilities explicitly before cleaning up.

## 20. Cosmos DB for NoSQL: Containers, TTLs, Change Feed, and Multi-Region

Cosmos DB centers on **containers, logical partitions, RU/s, region topologies, backup modes, and the change feed**.

### 20.1. Container-Level vs. Record-Level Cleanup

If a retired container held only migration v1, you can drop the container after clearing gates. Shared containers spanning active and retired tenants require scoped record deletes keyed by partition key.

### 20.2. Partition Keys Define Scopes

Point deletes typically require both `id` and partition key. Never scan and delete purely by `id` assuming account-wide uniqueness; respect true composite identity/partition boundaries.

### 20.3. TTLs and RU Consumption

High-volume TTL expirations or bulk deletes consume RUs, risking HTTP 429 throttling on live user queries. Rate-limit cleanup workers, monitor RU saturation, and tune retry/backoff.

### 20.4. Change Feed

Capture final continuation tokens/checkpoints and verify target projections applied all events before halting feeds. Different change feed modes vary on capturing deletes and retention bounds—**never assume every mode acts as a complete audit log**.

### 20.5. Multi-Region and Backup Modes

Periodic vs. continuous backup modes differ in restore scope, APIs, and retention; dropping a multi-region container can replicate deletions across regions. Never mistake geo-replication for immutable historical backups.

## 21. Elasticsearch/OpenSearch: Index Aliases, Templates, and Data Streams

Search migrations commonly swap an **alias** from `v1` to `v2`:

~~~text
orders-read alias
  old: orders-v1
  new: orders-v2

Read/write clients should use approved aliases.
```

### 21.1. Switching Aliases Does Not Authorize Deleting the Old Index

Post-switch, verify:

- Search queries, pagination, and business filters.
- Ingest pipelines and write-alias behavior.
- Freshness and completed backfills.
- Any consumer still querying `orders-v1` directly by physical name.
- Snapshot/backup retention.
- Index templates, ILM/ISM policies, and alerts.
- Rebuild speed and procedures.

### 21.2. Dropping an Index vs. Deleting Documents

Dropping an index removes everything cleanly yet instantly breaks clients hard-coded to the old index name; `delete_by_query` across documents creates segment-merge overhead. Choose per scope and ILM lifecycle.

### 21.3. Search PIT and Scroll Contexts

Analytics jobs holding Point-in-Time (PIT) or scroll handles fail mid-run if you drop an index underneath them. Keep the observation window wide enough for batch reporting.

### 21.4. Snapshot Repositories and Feature State

Cluster snapshots can hold index shards alongside templates, aliases, and feature states. Keep **repository compatibility, manifests, and restore tests** valid before deleting old indexes—and note that dropped indexes persist inside retained snapshots.

### 21.5. Derived Indexes vs. Authoritative Annotations

If `orders-v1` holds manual moderation tags not persisted elsewhere, it **is not purely derived data**. Back up or migrate those annotations—or get explicit data-loss sign-off—before dropping it.

## 22. Never Accidentally Delete Shared Infrastructure

Migrations often touch:

~~~text
Old VPC/security group/network endpoint
Old service account/IAM role
Old KMS key
Old bucket + backup repository
Temporary backfill workers and queues
Old secret/config map
Old metrics dashboards and alerts
Old Terraform/Helm resources
```

### 22.1. Resource Dependency Graph

~~~mermaid
flowchart TD
    APP["Java Order API"] --> NEW["New NoSQL"]
    CDC["Legacy CDC job"] --> OLD["Legacy NoSQL"]
    BAK["Retained backup"] --> KEY["KMS key"]
    BAK --> OBJ["Object storage"]
    REP["Restore procedure"] --> BAK
    REP --> KEY
    API["Legacy private endpoint"] --> OLD
~~~

Before deleting `KEY`, check `BAK` and restore dependencies. Before removing `OLD`, trace CDC and legacy endpoints; afterwards clean up IAM/network/secret drift without severing backup decrypt access.

### 22.2. Terraform / Infrastructure-as-Code

Never run broad `terraform destroy` on a state workspace shared with target resources just to clean up the old cluster. Inspect reviewed plans, immutable resource IDs, state ownership, and backup protections so deletions never wipe live shared infrastructure or leave orphan resources.

### 22.3. Secret and Key Lifecycle

Once legacy clients halt, revoke app write credentials. Decryption keys for archives and backups must outlive them. Separate:

- Application read/write credentials.
- Backup read/decrypt roles.
- KMS key materials and aliases.
- Service-to-service TLS certificates.
- Break-glass emergency restore access.

### 22.4. DNS and Network Routes

Never yank DNS names still referenced by legacy clients without monitoring for hits; hard-coded clients can fail or hit stale targets. Fence write authority first, then monitor and retire routes cleanly.

### 22.5. Balancing Cost vs. Safety

Shutting down idle compute saves the bulk of DB costs quickly. Cold archival storage is cheap relative to recovery risk, even factoring KMS/retrieval fees—calculate **total risk-adjusted cost** instead of wiping retained backups to save pennies on object storage.

## 23. Java: Building a Fail-Closed Deletion Gate

In Java services, **decouple eligibility evaluation from database `DELETE` execution**. That way a classification bug never cascades into uncontrolled mass deletion.

### 23.1. Change-Plan Data Structures

Java 17 example:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class CleanupModel {
    public enum Mode {
        DRY_RUN,
        EXECUTE
    }

    public record Candidate(
        String tenantId,
        String id,
        String generation,
        long expectedVersion
    ) {
        public Candidate {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(id);
            Objects.requireNonNull(generation);
            if (tenantId.isBlank() || id.isBlank() || generation.isBlank()) {
                throw new IllegalArgumentException("Blank identity field");
            }
            if (expectedVersion < 0) {
                throw new IllegalArgumentException("Invalid version");
            }
        }
    }

    public record Approval(
        String changeId,
        String sourceClusterId,
        String approvedNamespace,
        String approvedGeneration,
        Instant expiresAt,
        int maxRecords,
        boolean rollbackClosed,
        boolean reconciliationPassed,
        boolean restoreVerified,
        boolean legalHoldPresent
    ) {}

    public record LiveGate(
        String sourceClusterId,
        boolean oldWriteAuthorityDisabled,
        boolean dependenciesDrained,
        boolean backupStillRestorable,
        boolean newWritesToOldDetected
    ) {}

    public record Plan(
        Approval approval,
        String namespace,
        List<Candidate> candidates
    ) {
        public Plan {
            Objects.requireNonNull(approval);
            Objects.requireNonNull(namespace);
            candidates = List.copyOf(candidates);
        }
    }
}
~~~

`Plan` freezes an immutable candidate list. In production, store a **signed, versioned immutable selection manifest** proving nothing changed between dry run and execution. Ensure `tenantId`, `id`, and `generation` match the exact primary business/partition identity rather than assuming cluster-wide uniqueness.

### 23.2. Multi-Condition Preflight Check

~~~java
import java.time.Instant;

public final class CleanupGate {
    private CleanupGate() {}

    public static void check(
        CleanupModel.Plan plan,
        CleanupModel.LiveGate live,
        Instant now
    ) {
        var a = plan.approval();

        require(a != null, "No approval");
        require(a.changeId() != null && !a.changeId().isBlank(),
                "Missing change ID");
        require(a.sourceClusterId().equals(live.sourceClusterId()),
                "Wrong cluster identity");
        require(a.approvedNamespace().equals(plan.namespace()),
                "Namespace not approved");
        require(a.maxRecords() > 0, "Invalid approved maximum");
        require(plan.candidates().size() <= a.maxRecords(),
                "Candidate count exceeds approval");
        require(now.isBefore(a.expiresAt()),
                "Approval expired");

        require(a.rollbackClosed(), "Rollback window still active");
        require(a.reconciliationPassed(), "Reconciliation incomplete");
        require(a.restoreVerified(), "No verified recovery copy");
        require(!a.legalHoldPresent(), "Legal hold present");

        require(live.oldWriteAuthorityDisabled(),
                "Legacy still accepts writes");
        require(live.dependenciesDrained(),
                "Readers/CDC dependencies remain");
        require(live.backupStillRestorable(),
                "Retained backup unavailable");
        require(!live.newWritesToOldDetected(),
                "Unexpected legacy writes detected");

        for (var c : plan.candidates()) {
            require(a.approvedGeneration().equals(c.generation()),
                    "Candidate generation differs from approval");
        }
    }

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new IllegalStateException("CLEANUP BLOCKED: " + message);
        }
    }
}
~~~

**Note on verification timing:** This snippet illustrates the concept. Production systems must inject a trusted clock/policy source—approvals, retention status, and legal holds cannot simply be client-supplied booleans. Re-query policy stores dynamically or use **short-lived signed authorization tokens** with revocation support.

### 23.3. `DRY_RUN` by Default

A runner structure:

~~~java
public interface ConditionalLegacyStore {
    // Returns true only if a record with this exact identity/version
    // was deleted atomically under the database's documented semantics.
    boolean deleteIfVersionMatches(
        CleanupModel.Candidate candidate
    );
}

public interface LiveGateSource {
    CleanupModel.LiveGate currentGate();
}

public final class CleanupRunner {
    public static int run(
        CleanupModel.Plan plan,
        CleanupModel.Mode mode,
        LiveGateSource gates,
        ConditionalLegacyStore store
    ) {
        CleanupGate.check(
            plan, gates.currentGate(), java.time.Instant.now()
        );

        if (mode == CleanupModel.Mode.DRY_RUN) {
            return 0; // No DB mutations.
        }

        // An actual system also verifies a signed dry-run digest and
        // a separate execute authorization before reaching this branch.
        int deleted = 0;
        for (var candidate : plan.candidates()) {
            CleanupGate.check(
                plan, gates.currentGate(), java.time.Instant.now()
            );
            if (!store.deleteIfVersionMatches(candidate)) {
                throw new IllegalStateException(
                    "Conditional deletion failed for approved candidate"
                );
            }
            deleted++;
        }
        return deleted;
    }
}
~~~

This is an **educational model** omitting production essentials:

- No signed selection digests, external authorization service, or real retention policy backend.
- No durable batch checkpoints or audit writers.
- No multi-record atomic transaction across the whole candidate list.
- Process crashes leave batches partially completed.
- `deleteIfVersionMatches` must execute an engine-native atomic conditional delete rather than separate read-then-delete calls.
- Does not distinguish already-deleted records from version conflicts; production needs outcome taxonomy and idempotency.
- Lacks rate limits, retries, metrics, latency/error SLO stop gates, and graceful shutdown cancellation.
- Cannot prove multi-region/multi-writer cluster fencing via a single flag alone.

**Never deploy example snippets directly against production data.** It demonstrates `DRY_RUN` + fail-closed + per-record/version scoping.

### 23.4. Why Conditional Deletes Instead of Read-Then-Delete?

A classic race condition:

~~~text
t0 Cleanup reads O900 version 18, marked RETIRED.
t1 Unexpected writer changes O900 to version 19.
t2 Cleanup deletes O900 by ID without version check.
~~~

The job deletes a **different** state than was reviewed and approved. Atomic conditional deletes reject mutations whenever `version`/generation changed. Pair this with **writer fencing**, as CAS alone does not enforce cluster-wide authority rules.

### 23.5. Crash Resumption

Every deletion job should persist:

~~~text
planId
approved candidates manifest version
batchId
checkpoint of completed identities
last successful conditional delete
failures/conflicts
source region/cluster identity
audit timestamp
```

After restarting, resume only unconfirmed candidates under an idempotent contract—never re-run the selector dynamically to expand scope.

### 23.6. Keep PII Out of Default Audit Logs

Log hashed keys, aggregated tenant/region cohorts, counts, plan IDs, outcomes, and error classes. When legal audits require raw identities, place them in an encrypted, strictly scoped audit store with matching retention.

## 24. Observability Post-Cutover and During Cleanup

A cleanup dashboard bridges **migration state**, **deletion safety**, and **new-system health**:

| Category | Metric / Signal | Purpose |
| --- | --- | --- |
| Legacy access | Reads/writes by client identity, region, app version | Catch leftover dependencies |
| Authority | Old write ACKs, fencing rejections | Prevent split authority |
| Reconciliation | Mismatches, key coverage, missing deletes | Prove data completeness |
| CDC | Source high-water, target applied high-water, DLQ count | Prove zero gaps |
| Target health | p95/p99, error rates, throttles | Ensure cleanup causes no regression |
| Backups | Last verified restore, archive chain coverage | Protect recovery capability |
| Retention | Eligible assets, legal holds, exceptions | Prevent compliance breaches |
| Delete plan | Selected, approved, attempted, deleted, conflicted | Enforce scope and stop on drift |
| Storage | Tombstones, compaction, free bytes | Track physical reclamation |
| Operations | Stale alerts, decommissioned endpoints | Eliminate post-migration noise |

### 24.1. Watch Label Cardinality

Keep raw order IDs and PII out of metric labels; stick to bounded labels such as `dataset`, `region`, `clientVersion`, `operationType`, and `planId`. Route record-level traces to access-controlled audit logs.

### 24.2. Observation Windows Must Match Real Cycles

Monthly billing jobs stay invisible across 48 hours of live metrics. Combine:

- Service ownership and dependency inventories.
- Repo-wide IaC/config searches.
- Network and DB access logs.
- Scheduled job registries.
- On-call/admin script audits.
- Observation across full business cycles.

At minimum, cover every **known** batch cadence—recognizing no passive metric guarantees finding completely dormant scripts.

### 24.3. High-Value Alerts During Cleanup

- Any unexpected legacy write attempt.
- Stale reader appearing post-deprecation.
- Rising reconciliation mismatches.
- DLQ backlogs or CDC gaps.
- Actual deleted count exceeding approved count.
- Target latency p99 or error regressions.
- Expiring backup/restore drill evidence.
- New legal holds issued mid-execution.
- Storage saturation or compaction spikes.

### 24.4. Alerts to Retire After Decommission

Decommissioning obsolete CPU, replica-lag, and retired-endpoint alerts cuts noise. However, **preserve alerts covering archive integrity, backup chains, and retention compliance**, transferring ownership to the recovery/archive ops team.

## 25. Updating Operational Docs: Never Treat It as Optional

Stale documentation directly causes data corruption. If an outdated runbook says "on checkout error, re-sync from legacy" after legacy was quarantined, a responder following that guide overwrites valid new Orders with stale snapshots.

### 25.1. Minimum Documentation Updates Required

1. **Post-cutover architecture and data-flow diagrams.**
2. **Source-of-truth / authority policy** per domain.
3. **API endpoints and driver discovery/connection configs.**
4. **Schemas, partition keys, indexes, storage, and retention policies.**
5. **Read/write consistency, transactions, and idempotency contracts.**
6. **Backups/PITR, archives, restore procedures, and RPO/RTO.**
7. **On-call runbooks** for timeouts, stale reads, hot partitions, and node/region failures.
8. **Alert and dashboard ownership** with updated SLO baselines.
9. **New CDC, outbox, queue, offset, replay, and DLQ procedures.**
10. **IAM, keys, network policies, IaC, and emergency access.**
11. **Migration cleanup changelog** noting archives, purge dates, and evidence links.
12. **Rollback vs. forward-recovery rules** now that legacy writes are closed.

### 25.2. Before/After Diagrams Must Show Authority

~~~mermaid
flowchart LR
    U["User"] --> API["Java Order API"]
    API --> NEW["New NoSQL: authoritative Orders"]
    NEW --> CDC["New CDC / Outbox"]
    CDC --> SEARCH["Search read model"]
    API --> CACHE["Redis cache v2"]
    OLD["Legacy DB"] -. "quarantined, no writes" .-> ARC["Retained archive"]
~~~

Do not just swap a database icon; label **where authoritative truth lives**, active connectors, and quarantined/archived stores.

### 25.3. ADR: Architecture Decision Record

Useful ADR structure:

~~~markdown
# ADR: Retire Legacy Orders Store

## Context
Migration from legacy key schema to new NoSQL authority.

## Decision
New Orders DB is authoritative from approved epoch E43.
Legacy store is fenced/quarantined, then decommissioned by gates.

## Reasons
Reconciliation successful, consistency and SLOs accepted,
target PITR restore rehearsed, all known clients migrated.

## Consequences
No direct rollback to legacy without replay/repair.
Old archives retained under policy and isolated access.

## Rollout and safety
Per-region proof, conditional deletion, stop conditions,
owner and on-call escalation.

## Evidence
Links to reconciliation, restore drill, approvals and deletion manifest.
~~~

This is a **template**, not a signed production ADR.

### 25.4. Operational Changelog

Record milestones:

~~~text
Cutover authorized at epoch E43.
Legacy writes fenced.
Last CDC applied position per shard.
All known readers migrated.
Restore drill passed at approved source cut.
Legacy archive manifest published.
Rollback window formally closed.
Deletion approved/executed in batches.
Legacy IAM/endpoint retired.
On-call ownership moved to new platform team.
```

A page saying "legacy deleted" alongside instructions to "restore from legacy host" without explaining the archive creates dangerous ambiguity.

### 25.5. Documentation-as-Code

Version diagrams, runbooks, ADRs, and configs alongside code under PR review. Automate link and owner checks in CI, yet never treat zero `grep` matches for an old hostname as proof that every runtime client migrated.

### 25.6. On-Call Training Drills

Train on-call responders on:

- Identifying the current authoritative store.
- Inspecting CDC freshness and backlogs.
- Restoring from target backups/PITR.
- Querying archives solely under approved procedures.
- Handling write timeouts and duplicate idempotency keys.
- Halting cleanup jobs when gates fail.

Never declare documentation updated until on-call engineers successfully navigate it during an incident drill.

## 26. Runbook: Post-Migration Cleanup

This runbook targets **authorized operations engineers**, not blind production automation. Tailor exact commands to your database engine and environment.

### Step 1 — Open Change Record and Lock Scope

Document:

~~~text
Change ID / operator / reviewer / owner
Legacy cluster immutable identity / account / region
Target namespace and source generation
Dataset classification and retention policy
Rollback policy and close decision
Specific objects/IDs/table names to remove
Maximum affected records/bytes/resources
Scheduled window and communication channels
Stop conditions and escalation contacts
~~~

Never start with a vague plan saying "clean up old data" without exact **cluster IDs, namespaces, generations, and owners**.

### Step 2 — Confirm Authority and Write Fencing

- New DB declared authoritative for reads and writes.
- Legacy DB write roles revoked for all ordinary clients.
- App deployments and region routing finalized.
- Zero unmatched writes or unresolved unknown outcomes.
- Alerts active for attempted legacy writes.

If any unexpected writer appears, **halt cleanup immediately** and eliminate the divergence source.

### Step 3 — Finalize Data Reconciliation

- Baseline counts and key coverage per tenant/shard.
- Version and generation mappings.
- Deletes, tombstones, and TTL convergence.
- Business invariants.
- Outbox/CDC completion and DLQs.
- External object references.
- Signed reconciliation evidence stored with an owner.

Never delete legacy records to hide unresolved critical mismatches.

### Step 4 — Validate Retained Copies

- Legacy backup/archive holds complete manifests at the verified source cut.
- Incremental/log chains intact; decryption keys and permissions verified.
- Isolated restore drill executed from exact archival artifacts.
- Updated target RPO/RTO validated.
- Backup repositories reside in failure-independent regions matching threat models.
- Retention/legal-hold exceptions verified.

Never delete a live legacy store based solely on an untested archive file.

### Step 5 — Verify All Dependencies

| Component | Verification Question |
| --- | --- |
| Java API | Are all replicas and regions pointed at the new store? |
| Batch jobs | Have recent runs and upcoming runs passed on the new store? |
| Analytics | Do monthly/quarterly reports no longer touch legacy? |
| Search | Have read aliases, indexes, and ingest moved? |
| Caches | Are v1/v2 namespaces isolated? |
| Broker/CDC | Are consumer offsets, backlogs, and DLQs drained? |
| Object storage | Are referenced versions preserved? |
| Backup pipelines | Do old archives still require specific engines or KMS keys? |
| IAM / Network | Are legacy credentials and routes inventoried? |
| On-call | Do runbooks route solely to the new target? |

### Step 6 — Observed Quarantine Window

Place legacy into read-only quarantine, alert on unexpected hits, and observe across a representative business cycle. Never settle for 24 hours if critical billing jobs run monthly.

### Step 7 — Dry Run and Approve Selection

- Use fixed selectors pinned to generation, tenant, and partition.
- Emit candidate counts plus sampled IDs/versions within privacy rules.
- Verify count against approved ceiling.
- Persist immutable selection manifest.
- Require two-person review where policy dictates.
- Re-check legal holds right before execution.

### Step 8 — Staged / Batched Deletion

Run strictly via scope-bounded tooling defaulting to dry run:

~~~text
max records per batch
batch count checkpoint
per-request timeout
rate limit
conditional version/ETag guard
retry budget
monitoring interval
stop on unexpected delete/lag/hold
```

Never escalate casually from slow batch deletes to `DROP DATABASE`; that is a completely different risk scope.

### Step 9 — Post-Deletion Verification

- Target keys/namespaces deleted; retained sets untouched.
- Legacy writes stay fenced.
- Target API p95/p99, error rates, and consistency stay healthy.
- Zero CDC gaps, corruption, or accidental reprocessing.
- Tombstone, compaction, and snapshot metrics behave cleanly.
- Audits and exact deleted counts persisted.

### Step 10 — Retire Infrastructure and Revoke Access

- Tear down legacy compute/storage per dependency graph.
- Revoke old application secrets and IAM roles.
- Keep keys/permissions still required for retained backups.
- Remove obsolete services, dashboards, DNS entries, routes, and IaC per approved plan.
- Leave immutable archives and live target infra untouched.

### Step 11 — Finalize Documentation and Handoff

Update architecture, ADRs, SOPs, dashboards, backup/restore guides, IAM/on-call ownership, incident drills, and cost tags. Close the change ticket with **linked evidence**, not merely checked boxes.

### Step 12 — Post-Decommission Monitoring

Rare bugs surface when periodic schedules next fire. Keep alerts active for legacy access attempts, business anomalies, missing reports, and archive availability across the post-cleanup observation window.

## 27. Pre-Cleanup Validation Test Matrix

| Experiment | Fault / Test Condition | Expected Evidence |
| --- | --- | --- |
| Legacy write attempt | Old client tries writing post-fence | Rejected with alert fired |
| Legacy read attempt | Job reads legacy source | Principal and route identified |
| Incomplete CDC | Target applied offset misses one event | Cleanup gate blocks execution |
| Missed tombstone | Target still holds deleted record | Reconciliation fails |
| Delayed scheduled job | Batch fires after brief window | Owner identified before deletion |
| Key recreation | Same ID in newer generation | Conditional delete spares new record |
| Version race | Record mutates post-dry-run | Conditional delete fails safely |
| Legal hold issued | Hold activates prior to execute | Job halts immediately |
| Restore copy unavailable | KMS/repo temporarily unreachable | Deletion blocked |
| Missing archive manifest | Base or log segment absent | Deletion blocked |
| Backup restore drill | Restore retained copy in isolation | Data and invariants pass |
| Wrong cluster ID | Connection points to wrong account/region | Preflight fails closed |
| Excess candidate count | Selection exceeds approved max | Blocked before mutation |
| Retry after timeout | Batch times out mid-delete | Idempotency bounds scope |
| Stop on p99 regression | Target DB p99 spikes | Cleanup pauses/aborts |
| Cassandra tombstones | Mass delete spikes compaction load | Rate guard throttles cleanly |
| Redis Cluster SCAN | Node/slot missed | Coverage check fails |
| Lingering search alias | Client queries old physical index | Dependency audit flags |
| DynamoDB Global Table | Secondary region holds live client | Region-scope check fails |
| Old backup key dependency | Retained backup needs legacy KMS key | Key preserved safely |
| Ghost CDC consumer | Consumer restarts on old post-cutover | Deduplication prevents duplicates |
| Stale future cache | Restore target to earlier epoch | Cache invalidated/rebuilt |
| Privacy deletion ledger | Restored snapshot omits erasure | Reapplied before serving |
| Infra destroy plan | Terraform tries wiping shared resource | Manual review blocks |

Run fault injections and destructive scenarios in **isolated staging/lab environments**; production testing demands narrow canaries, approvals, and tight blast-radius limits.

### 27.1. Exit Criteria per Experiment

Example evidence record:

~~~yaml
testId: "unexpected-legacy-write"
environment: "staging"
sourceCluster: "old-order-test"
expected:
  acceptsWrite: false
  triggersAlert: true
observed:
  accepted: false
  alertReceived: true
evidence:
  traceId: "synthetic-trace-id"
status: "PASS"
~~~

This is an **illustrative evidence template**, not real test output. Production gates require verifiable provenance.

## 28. Case Study A — Old Client Still Writing After Cutover

### Context

The Order API migrated cleanly to the target, yet a legacy Java Sunday cron job still writes adjustments into the old database.

~~~text
Monday:  migrated reads/writes work on new.
Friday:  team decides to delete old collection.
Sunday:  old cron runs and writes adjustment E55.
```

### Symptom

New source dashboards never see `E55`. Because the legacy collection was deleted on Friday, investigating how the adjustment ran becomes impossible and financial reports diverge.

### Root Cause

Observation windows and dependency inventories missed the weekly cron job, and legacy write authority was never fenced.

### Right Design

Before cleanup:

1. Inventory scheduled jobs, service accounts, and network access logs.
2. Fence legacy writes.
3. Alert on every blocked attempt.
4. Observe across full weekly/monthly business cycles.
5. Reconcile any unknown outcomes.
6. Delete only after owner sign-off.

## 29. Case Study B — Rollback Fails Because Old Data Is Stale

### Context

The new store served writes for 12 days while legacy stayed up without reverse sync. An incident strikes, and the team flips DNS back to legacy.

### Consequence

Legacy lacks 12 days of orders; APIs return stale statuses or trigger duplicate payment captures.

### Lesson

**Keeping an old cluster running does not guarantee rollback.** You need reversible replay/transforms and idempotent reconciliation—or commit to forward recovery. Close rollback horizons based on real recoverability, not cluster hosting cost.

## 30. Case Study C — Prematurely Purging Payment Idempotency Keys

### Context

Orders migrated, yet dedup keys in Redis / a legacy table were labeled "cache" and wiped during cleanup.

~~~text
Payment capture request R42 completed before migration.
After cleanup, provider callback retries R42.
New system lacks durable idempotency mapping.
```

### Consequence

The application either re-executes the payment capture or loses track of committed state depending on provider contracts.

### Right Action

Classify idempotency stores by **business operation retention**, migrate or preserve mappings, reconcile via provider IDs, and enforce stable request IDs. Never purge state just because it sits inside Redis.

## 31. Case Study D — Resurrecting Deleted Records

### Context

Legacy held tombstone `DELETE Order O900 v20`, while target backfill dropped the delete event. Counts matched, so the team deleted the legacy source.

### Consequence

Target retains `Order O900 v19`, exposing deleted data. With legacy gone, proving what was deleted gets far harder.

### Solution

Reconcile **deletions/absences** and version histories, retain tombstone/CDC evidence until target convergence completes, and block cleanup on delete-coverage mismatches.

## 32. Case Study E — Destroying KMS Keys Before Backups Expire

### Context

The legacy cluster shut down, leaving an immutable backup encrypted under key `K1`. Automation revoked `K1` alongside app credentials.

### Consequence

Backup files and checksums remain intact yet permanently undecryptable, silently breaking compliance retention and recovery.

### Right Action

Maintain a `backup → key` dependency graph, audit key lifecycles, run isolated decrypt restore tests, and separate app credentials from backup decryption keys under least privilege.

## 33. Case Study F — Tombstone Storms During Cassandra Cleanup

### Context

A job purged tens of millions of Cassandra cells row-by-row during peak hours; disk space did not drop, so operators cranked up parallelism.

### Consequence

Compaction/write load spiked, read latency collapsed, tombstones piled up, and free space barely moved.

### Right Design

Evaluate **table drops, partition bucketing, TTLs, and compaction mechanics** first; throttle batch deletes; watch pending compactions, IOPS, and p99; preserve `gc_grace_seconds` for replica safety; and never ramp delete workers based solely on unrecovered disk space.

## 34. Case Study G — Search Alias Switched, Monthly Reports Still Hit Old Index

### Context

Online search switched alias `orders-search` to `orders-v2`, yet a month-end analytics script queried `orders-v1` directly by name.

### Consequence

Dropping `orders-v1` broke month-end reporting silently with zero errors on live API dashboards.

### Prevention

Audit hardcoded index names, access logs, and job owners; run monthly reports in staging or observe a full cycle; deprecate direct index access cleanly and update docs/ILM rules before dropping.

## 35. Case Study H — Stale Runbook Triggers Overwrite Backfill

### Context

Post-migration, an outdated runbook advised "re-run legacy-to-new sync" on read mismatches. An on-call responder ran it after target held days of new writes.

### Consequence

An unguarded batch overwrote newer target records with old legacy snapshots.

### Right Action

Update runbooks synchronously with cutover, enforce **authority epoch guards** inside migration jobs, revoke old sync credentials post-grace-period, drill responders, and publish an ADR banning pre-E43 backfills.

## 36. Case Study I — Date-Based Script Deletes Needed Base Backup

### Context

A retention script wiped full backup `F1` after 30 days even though recent incremental `I5` depended on `F1`.

### Consequence

Hundreds of backup files sat in storage while zero valid restore chains remained.

### Remediation

Expire artifacts only when **no complete recovery chain references them**, dry-run dependency graphs, enable object lock/versioning, and run restore drills after every retention policy update.

## 37. Case Study J — Metrics Look Green While One Quiet Tenant Disappears

### Context

98% of traffic and aggregate counts matched; one seasonal tenant with year-end activity never showed up in live samples. The legacy table was dropped.

### Consequence

When that tenant logged in months later, records were missing and original comparison evidence was gone.

### Prevention

Verify per-tenant and per-partition key coverage alongside edge cases rather than traffic-weighted samples alone; store complete reconciliation artifacts and archives before deleting.

## 38. Case Study K — Mistaking a Multi-Region Replica for an Archive

### Context

A managed NoSQL table replicated from Region A to Region B. After migrating elsewhere, the team treated Region B as "a backup" and wiped snapshots.

### Risk

Deletes or logical corruption in Region A replicate directly to Region B. Region B is not a point-in-time immutable backup, leaving zero recovery path from corruption.

### Solution

Keep distinct controls for:

- Multi-region availability / replication.
- Immutable backups / PITR.
- Retention and legal holds.
- Region failover authority.
- Per-region read/write routing.

Never treat an active replica as an independent backup.

## 39. Case Study L — Deleting After a Newly Issued Legal Hold

### Context

Cleanup won approval on D1 for execution on D7. On D5 compliance issued a legal hold on a subset of records, yet the D7 job reused D1's cached approval without rechecking.

### Consequence

Protected records were wiped permanently once backups expired, creating severe legal exposure.

### Solution

Give approvals tight expirations, re-check live holds and retention state right before executing, abort whenever scope/policy shifts, and maintain separated audit controls.

## 40. Case Study M — Redis Cluster Cleanup Scans Only One Primary

### Context

A Java script ran `SCAN` against a single Redis Cluster node, deleted a handful of `order:v1:*` keys, and declared cleanup finished.

### Root Cause

Redis Cluster shards slots across multiple primaries; one node covers only a fraction of slots, and `SCAN` is not snapshot-consistent under active writers.

### Solution

Run cluster-aware scans across every primary/slot, fence writers first, execute bounded idempotent deletes, verify per-slot coverage, and run a confirmation pass post-freeze.

## 41. Case Study N — "Deleted" PII Survives Inside Backups

### Context

A user requested account erasure. Teams deleted records from old/new DBs and search indexes, leaving hundreds of PII-bearing snapshots intact—which a later restore drill loaded into a shared test environment.

### Solution

Enforce privacy-aware backup/archive policies per regulation, strict access bounds, key lifecycle controls, deletion-ledger replay on restore, and **privacy gates before restore promotion**. Never equate "not returned by API" with "erased from all copies."

## 42. Case Study O — Old-DB Cleanup Breaks Target Backups

### Context

Temporary migration tooling reused one IAM service account across the old cluster and the target backup uploader. Cleanup revoked that entire IAM principal without tracing dependencies.

### Consequence

Target backups stopped uploading to object storage silently for days, breaching RPO without alerting.

### Solution

Assign resource-scoped least-privilege principals, map resource dependency graphs, and verify **target backup/restore health post-decommission** rather than checking API dashboards alone.

## 43. Case Study P — Infra Teardown Wipes Shared Target Resources

### Context

An old Terraform module managed both the retired table and a shared KMS key / VPC endpoint used by the new target. Removing the module destroyed shared dependencies.

### Consequence

A routine legacy cleanup brought down production target infrastructure.

### Solution

Inspect exact Terraform plans and state IDs, decouple shared-resource ownership cleanly into target modules, enable deletion protection, and gate shared-resource changes separately.

## 44. Practice Exercises

### Exercise 1 — Three Copies Exist; Which Should You Delete?

Migration completes with:

~~~text
Legacy live cluster: old Orders
New live cluster:    authoritative Orders
PITR backup:         latest verified target backup
Immutable archive:   cutover snapshot of old Orders
Search index:        legacy orders-v1
```

Classify each asset as **KEEP, ARCHIVE, QUARANTINE, DELETE, or REBUILD**, stating conditions and rationale beyond just its name.

### Exercise 2 — Fake Rollback

Cutover happened on D0; the new store accepted writes through D10 while the old store sat read-only with no backward sync.

1. Can you roll back at D10 by flipping DNS back?
2. Which mutations are missing on the old store?
3. What is required for a genuine rollback?
4. When can the rollback horizon safely close?

### Exercise 3 — Matching Counts

Both old and new stores hold 500,000 records, yet target misses 100 live records and keeps 100 deleted ones.

1. What does `COUNT` report?
2. Is deleting the old store safe?
3. Propose at least three additional reconciliation checks.
4. How must delete events/tombstones be used?

### Exercise 4 — Monthly Job

Seven days of DB logs show zero legacy reads. A billing job running on the last day of each month still queries the old store.

1. Was a 7-day window sufficient?
2. How do you catch infrequent batch jobs?
3. How do IAM principal access logs and job inventories help?
4. Once discovered, how must the job be validated on the new store?

### Exercise 5 — Ghost Writer

An old Java client retains a pooled socket to the old cluster and calls `reserveInventory` post-cutover.

1. Will changing DNS stop it?
2. Where must fencing live?
3. Which metrics expose it?
4. How should an unknown timeout outcome be handled?

### Exercise 6 — CDC Checkpoint

Source commit logs sit at `L9000`; target applied through `L8700`; broker consumer lag reads `0`.

1. Can you delete the old source?
2. Why is `broker lag = 0` insufficient?
3. Which high-watermarks and checkpoints are required?
4. How do you uncover the missing 300 units of work?

### Exercise 7 — Inexact TTL Timing

Legacy Redis session TTLs expired, yet keys still appear inside a snapshot. Policy forbids accepting sessions past 12:00.

1. Must physical key deletion finish at 12:00 sharp to enforce policy?
2. What must the read path do?
3. When restoring an older backup, how must TTL/`expiresAt` be handled?
4. Should Redis Session be classified as a disposable cache?

### Exercise 8 — Quarantine vs. Backup

Teams turned a legacy cluster read-only and skipped backups, assuming the cluster itself served as an archive.

1. Which failures still cause data loss?
2. Why doesn't read-only replace an immutable backup?
3. Which manifests, checksums, keys, and restore drills are missing?
4. How should ownership and retirement timelines be set?

### Exercise 9 — Scoped Namespace Deletion

A shared collection holds `migrationEpoch=E41` and `E42` records, with several `E42` records under legal hold.

1. Should you drop the collection?
2. What criteria belong in a safe selector?
3. Why can dry-run counts drift before execution?
4. How do immutable IDs, generations, and versions protect deletes?

### Exercise 10 — Delete Race

~~~text
t0 Job previews O900 v18 as RETIRED.
t1 A writer changes O900 to v19 ACTIVE.
t2 Job deletes by ID.
```

1. Where is the race bug?
2. How far does conditional delete on `expectedVersion` protect you?
3. Why is write fencing still mandatory?
4. On a conditional check conflict, what must the job do?

### Exercise 11 — Cassandra Tombstones

You must purge retired records for one tenant inside a shared Cassandra table.

1. Why is `DROP TABLE` wrong?
2. What overhead do mass `DELETE`s trigger?
3. Why must you avoid arbitrarily dropping `gc_grace_seconds`?
4. Which metrics track physical reclamation?

### Exercise 12 — Redis Cluster

A script scans primary `P1` only and deletes 1,000 keys across a cluster with primaries `P1`/`P2`/`P3`.

1. Is the namespace clean?
2. Does `SCAN` give a consistent snapshot?
3. How should the cluster be traversed instead?
4. Can you run `FLUSHALL` "just to be thorough"?

### Exercise 13 — MongoDB TTL and Indexes

Code migrated from `orders_v1` to `orders_v2`; `v1`'s TTL index is running, yet documents remain.

1. Are TTL indexes instant exact-time purges?
2. Why are archive/retention decisions still required?
3. Should you drop `v1` indexes if monthly batch reports still use them?
4. How does `drop()` differ in scope from `deleteMany()`?

### Exercise 14 — DynamoDB Multi-Region

Legacy Orders ran as a Global Table in Regions A/B; new code runs only in Region A on a new table.

1. Can you delete legacy Region B immediately?
2. Which clients and failover paths must be audited?
3. Does a Global Table replica replace PITR?
4. Which backup settings and IAM roles require review?

### Exercise 15 — Cosmos DB

A shared legacy container holds multiple tenants, and only Tenant A has migrated.

1. May you delete the container?
2. Why do partition keys plus `id` matter for scoped deletes?
3. How do bulk deletes impact RUs and HTTP 429s?
4. What must happen to change-feed continuation tokens?

### Exercise 16 — Elasticsearch Alias

Alias `orders-read` points to `v2`, yet a scheduled report hits `orders-v1` directly.

1. What breaks if you drop `v1`?
2. Why was switching the alias insufficient?
3. Which templates, ILM rules, and ingest pipelines must be checked?
4. If `v1` holds manual annotations, is it purely derived anymore?

### Exercise 17 — KMS Key Dependency

An archive passes checksums; its sole encryption key `K1` is scheduled for disabling.

1. Can you delete `K1` with two years of archive retention remaining?
2. What backup/key dependency graph is needed?
3. How do you verify decryption end-to-end?
4. Why must you never store a plaintext key beside the archive?

### Exercise 18 — Retention vs. Rollback

Rollback runs 10 days, audit retention runs 7 years, and keeping the old cluster live costs \$5,000/month.

1. Must the live legacy cluster stay powered on for 7 years?
2. In what form should long-term data be kept?
3. How do you verify encrypted storage, access control, and restore RTO?
4. When may the live cluster be decommissioned?

### Exercise 19 — Privacy Erasure

A user deletes personal data post-migration; old stores, new stores, search, caches, exports, and backups all held copies.

1. List every location requiring handling.
2. What policies/controls govern immutable backups?
3. When restoring an older snapshot, how do you prevent resurrection?
4. How does a legal hold alter execution order?

### Exercise 20 — Incremental Backup Chains

~~~text
F1 full backup at L1000
I1 covers L1001..L1200
I2 covers L1201..L1500
I3 covers L1501..L1800
```

A retention script tries deleting expired `F1` while `I3` remains active.

1. Why is this dangerous?
2. When can `F1` expire safely?
3. Must `F1`'s KMS key stay active too?
4. What evidence proves the restore chain works?

### Exercise 21 — Expired Approval

A deletion plan was approved on D1 expiring on D5. A failed job resumes on D7 with remaining records.

1. Can it reuse D1's approval?
2. What must be re-verified?
3. Why is a signed plan still unsafe if a legal hold appeared on D6?
4. If partial deletions finished before D5, how do you resume safely?

### Exercise 22 — Write p99 Spikes During Cleanup

Mid-cleanup of legacy data:

~~~text
New DB p99:    100ms -> 500ms
Old DB disk:   50% -> 95% busy
CDC backlog:   0 -> 300,000 events
```

1. What shared resources or dependencies might cause this?
2. Why pause and rate-limit immediately?
3. Define explicit stop conditions.
4. When is resuming safe?

### Exercise 23 — Undoing Data Deletion

Legacy live collections were physically deleted, leaving only an immutable archive in another region. Product asks for a "one-click rollback."

1. Can you perform an instant rollback?
2. Which rehydration, schema/app compatibility checks, and replays are required?
3. How does RTO differ from live-cluster rollback?
4. Which unknown external side effects require reconciliation?

### Exercise 24 — IaC Shared Resource

A Terraform plan destroys the legacy DB, a shared VPC endpoint, and a KMS key protecting new DB backups.

1. Can this plan be applied?
2. How do you untangle resource ownership?
3. What exact plan/state checks are mandatory?
4. After refactoring the state, which dependencies require testing?

### Exercise 25 — Documentation Drift

An old runbook advises "if a query returns missing data, read legacy and copy back into new," while legacy sits quarantined and new is authoritative.

1. Why is that dangerous?
2. What investigation flow should the updated runbook prescribe?
3. How must ADRs, diagrams, and lineage docs change?
4. How do you roll documentation changes out to on-call teams?

### Exercise 26 — Cost vs. Backups

A 6-node old cluster stayed online 18 months post-migration "just in case audits need it," even though archival restores already passed drills.

1. Can the 6 live nodes be torn down while keeping the archive?
2. Which preconditions must hold first?
3. What costs remain in object storage and KMS?
4. Which archive risks still need periodic testing?

### Exercise 27 — Wrong-Cluster Catastrophe

A deletion plan targets `orders_legacy`, yet the connection URI points at the target production cluster sharing the same namespace name.

1. Is filtering by namespace name enough protection?
2. Which immutable cluster identifiers must be verified?
3. How can generation, tenant, and ETag guards add defense?
4. How should tools react on an identity mismatch?

### Exercise 28 — Observation Windows and Defining "Zero Reads"

Metrics show zero legacy hits over 2 weeks, yet quarterly reports and a semiannual DR script exist.

1. Do 2 weeks of metrics prove zero dependencies?
2. How do code, config, and owner inventories bridge the gap?
3. How do synthetic reporting drills help?
4. When can legacy network endpoints finally close?

### Exercise 29 — End-to-End Cleanup Design

Order Service migrated from an old cluster to a new NoSQL cluster:

~~~text
Old logical data:        18 TiB
New logical data:        18 TiB
Cutover:                15 days ago
Old write attempts:     3 in last 24 hours
CDC last source:        L9000
CDC target applied:     L8995
Mismatch by tenant:     0.01% in two tenants
Rollback window:        30 days
Retained archive:       uploaded, not restore-tested
End-of-month report:    not yet tested on new
```

Design:

1. Today's disposition: keep, quarantine, or delete?
2. Hard blockers before deletion.
3. Plan to reconcile the 5 missing events and 2 mismatching tenants.
4. Fencing and tracing the remaining old writers.
5. Required backup/restore drill.
6. Validation for the month-end report.
7. Retention/approval gates and future delete window.
8. Dashboards and runbooks needing updates.

### Exercise 30 — Critiquing a Dangerous Proposal

Review this proposal:

> "Right after switching the API to the new DB, run `drop` on legacy immediately to save money. A tar backup sits in the log bucket so that's probably fine. Redis is just a cache so `FLUSHALL` the whole account. Silence all old alerts. Delete the KMS key since the DB is gone. Skip reconciliation because counts match. Update the wiki whenever someone has free time. If anything breaks, spin the old cluster back up from snapshot."

Identify **at least ten flawed assumptions or missing pieces of evidence**, then rewrite it into a safe post-cutover cleanup plan.

## 45. Solution Hints and Decision Methodology

### 45.1. Exercise 1 — Not Every Copy Stays Live

**New live cluster**: KEEP and back up/PITR. **Legacy live cluster**: QUARANTINE until rollback/retention gates close, then decommission. **Immutable archive**: KEEP/ARCHIVE per policy with restore tests and tight security. **Legacy search index**: DELETE once zero dependencies remain, aliases/queries moved, and rebuilds are proven. **PITR target**: KEEP per RPO/RTO; never substitute old archives for current backups.

### 45.2. Exercise 2 — Old Store Lacks 10 Days of Writes

With new writes across D0–D10 and no backward sync, DNS rollback drops **10 days of mutations** including deletes, status changes, and idempotency keys. You need ordered backward transforms/replays plus reconciliation—or forward recovery. Never label the old store "rollback-ready" without epoch-verified recovery tests.

### 45.3. Exercise 3 — Counts Do Not Prove Equivalence

Both counts hit 500,000 yet key sets and versions diverge. **Do not delete old.** Verify key coverage, canonical value hashes, deletion/tombstone histories, per-tenant breakdowns, and business invariants.

### 45.4. Exercise 4 — Observe Full Business Cycles

Seven days miss monthly billing. Pair live telemetry with scheduled-job inventories, IAM/service-account logs, batch configs, domain-owner signoffs, and staging rehearsals of month-end close on the new store.

### 45.5. Exercise 5 — Ghost Writers

DNS governs only new lookups; pooled sockets and hardcoded hosts persist. Enforce **server-side fencing, write-grant revocations, and authority epochs** while alerting on write attempts. For timeouts, check commit/idempotency ledgers before retrying.

### 45.6. Exercise 6 — Source `L9000`, Target `L8700`

Do not delete legacy. There is a **300-unit progress gap** on an illustrative linear log—meaning actual missing business operations could vary if positions aren't contiguous. `broker lag = 0` hides source-to-broker gaps; compare source high-watermarks, connector read positions, and target durable applied positions.

### 45.7. Exercise 9 — Shared Collections

Never `DROP` a collection mixing `E41`/`E42` or legal-hold records. Select exact IDs guarded by `tenantId`, generation, version, retention state, and hold checks; freeze the selection manifest and execute conditional deletes. Dry-run counts naturally drift if writers, TTLs, or churn continue.

### 45.8. Exercise 10 — TOCTOU Delete Race

Reading `v18` then issuing `DELETE by ID` creates a classic time-of-check/time-of-use race. Atomic conditional delete on `v18` prevents deleting `v19`, yet must fail closed on conflict and trigger investigation into why a `v19` writer existed. **Never retry with an unconditional delete.**

### 45.9. Exercise 11 — Tombstone Pressure

Because other tenants share the table, `DROP TABLE` is off-limits. Mass deletes generate tombstones, compaction spikes, and read latency; cutting `gc_grace_seconds` blindly invites data resurrection. Monitor tombstone stats, pending compactions, disk I/O, p99, and repair health.

### 45.10. Exercise 12 — Redis Cluster Coverage

Scanning `P1` skips `P2`/`P3`, and `SCAN` never freezes concurrent edits. Run cluster-aware slot scans, fence writers first, use bounded idempotent deletes, and never run `FLUSHALL` on shared instances.

### 45.11. Exercise 17 — KMS Keys Are Dependencies

With two years of retention left on `K1`-encrypted archives, never delete or disable `K1` without a verified key migration. Track key refs, recovery roles, and decrypt restore drills—never store plaintext keys inside manifests.

### 45.12. Exercise 18 — Archive Instead of Running Live Clusters

Seven-year audit retention does not require running six live DB nodes when policy permits archives backed by **manifests, checksums, schemas/serializers, decrypt keys, and tested restore procedures**. Decommission live compute after rollback/retention signoffs and keep secure archives instead.

### 45.13. Exercise 19 — Cross-Copy Privacy Erasure

Inventory old/new stores, caches, search, analytics, exports, brokers, blobs, and backups. Snapshot restores must replay valid deletion ledgers/policies before serving traffic, respecting legal exemptions. Never break immutable backup compliance rules ad hoc; let privacy/legal review dictate approved mechanisms.

### 45.14. Exercise 20 — Base `F1` Is Still Required

Because `I1`–`I3` depend on `F1`, expiring `F1` breaks the whole restore chain unless a newer full baseline exists. Preserve encryption keys and manifests alongside `F1`, verified through dependency graphs and real restore drills.

### 45.15. Exercise 21 — Expiring Approvals

Expired approvals are **invalid** for execution. Refresh source identity, selection manifests, holds/retention, backup status, active reader/writer checks, counts, and owner approvals. Resume partial batches strictly from per-ID checkpoints under fresh authorization without widening scope.

### 45.16. Exercise 22 — p99 and CDC Backlogs

Cleanup and backup I/O contend on disk, network, or worker pools with CDC and production traffic. Jumping p99 (`100 → 500 ms`) and growing CDC lag (`300,000`) require **pausing and rate-limiting to diagnose**, never bumping parallelism. Resume only after metrics stabilize and root cause is mitigated.

### 45.17. Exercise 24 — Shared IaC Resources

Never apply a Terraform plan destroying shared KMS keys or VPC endpoints needed by target backups. Separate shared state cleanly, verify exact diffs/IDs, and test backup/decrypt/network paths before and after.

### 45.18. Exercise 25 — Outdated Runbooks

Re-syncing from quarantined legacy corrupts authoritative target records. Updated runbooks must guide responders through target versions, read paths, CDC/outbox reconciliation, PITR restores, and escalations—explicitly **banning old-to-new backfills without epoch guards**. Update ADRs and diagrams at cutover, not "later."

### 45.19. Exercise 27 — Wrong Cluster Protection

Namespace names alone offer zero safety. Preflights must enforce immutable `account/cluster identity`, region, environment, generation, role, and approved scope—**failing closed immediately** on any mismatch.

### 45.20. Exercise 29 — Cleanup Blocked

Given:

~~~text
Old write attempts >0
CDC source L9000, target L8995
Reconciliation mismatch 0.01% in two tenants
Rollback window 30 days, only 15 days elapsed
Archive not restore-tested
Monthly report not validated
```

The right call today is **do not delete**; hold legacy in QUARANTINE with tight fencing and cost control. Track down the 3 lingering writers, apply/reconcile the 5 events and 2 tenants, test archive restores, validate month-end reports, wait out the 30-day rollback gate, and collect owner approvals.

### 45.21. Exercise 30 — Flaws in the Proposal

At least these flaws exist:

1. Switching API traffic does not prove all clients moved.
2. No write fencing exists on legacy.
3. No key/version/delete reconciliation; counts alone are inadequate.
4. Untested tar archive in a log bucket lacks manifest, log chain, and restore verification.
5. Unknown KMS key dependencies.
6. `FLUSHALL` wipes unrelated services' Redis state.
7. Ignores Redis-held payment idempotency keys.
8. Zero rollback horizon or forward-recovery planning.
9. Zero retention, legal-hold, or privacy analysis.
10. Skips staging, quarantine, dry runs, and approvals.
11. Ignores immutable cluster/namespace verification.
12. Deleting alarms blinds you to ghost legacy traffic.
13. Stale runbooks risk catastrophic operator actions.
14. Untested batch/monthly reporting.
15. Deleting KMS keys strands backups forever.
16. Spinning up an old snapshot loses all post-cutover writes.
17. Target PITR/RPO/RTO untested.
18. No evidence collected on deletions or physical reclamation.

Safe replacement sequence: **fence → reconcile → quarantine → archive/restore-verify → close rollback/hold gates → approve immutable selection → dry-run → bounded conditional deletion → verify → retire infra/credentials → update docs and post-cleanup monitoring**.

## 46. 60-Point Acceptance Checklist

This checklist guides **process design** and does not replace formal legal or production sign-offs for a specific environment.

### 46.1. Authoritative Source and Migration Boundaries

1. Has the **new authoritative source** been declared per domain and region?
2. Are cutover epochs, source/target cluster IDs, and time boundaries documented?
3. Is the old source fenced from all business writes?
4. Have `UNKNOWN` write outcomes been reconciled by `operationId`?
5. Was dual-write terminated cleanly without leaving divergent branches?
6. Did CDC apply completely through the finalized high-watermark?
7. Were all shards, partitions, tenants, and regions checked?
8. Is it explicitly established whether rollback is viable vs. forward-recovery only?
9. Did business owners sign off on closing the rollback window?
10. Are alerts active for any fresh legacy write attempt?

### 46.2. Reconciliation and Dependency Inventory

11. Were key coverages reconciled rather than row counts alone?
12. Were canonical values, versions, and schema transforms verified?
13. Were deletes, tombstones, TTLs, and generation resets checked?
14. Were payment, ledger, and idempotency invariants verified?
15. Were outboxes, DLQs, consumer checkpoints, and hidden batch jobs checked?
16. Is direct client traffic mapped by app version, region, and principal?
17. Did observation windows span daily, weekly, monthly, and quarterly jobs as needed?
18. Were search aliases, cache namespaces, and materialized views checked?
19. Were external blob/object versions and references verified?
20. Are any residual mismatches explained and signed off?

### 46.3. Retention, Backups, and Privacy

21. Does every asset carry a `KEEP`/`ARCHIVE`/`DELETE` decision and owner?
22. Are retention policies explicit with clear start and end clocks?
23. Were current legal holds and exemptions rechecked?
24. Do backup/archive manifests specify source identity and consistent cuts?
25. Are baseline, incremental, and log chains intact across the restore horizon?
26. Were checksums, object versions, and repository durability verified?
27. Did isolated restore drills succeed on retained copies?
28. Are KMS keys, roles, certs, and compatible schemas intact for restores?
29. Are privacy erasures propagated across old, new, search, caches, and backups?
30. Does a policy replay valid deletion ledgers whenever older backups restore?

### 46.4. Bounded Deletion Execution

31. Does the deletion plan lock exact cluster, account, region, namespace, and generation?
32. Are immutable candidate lists/filters and hard maximum counts approved?
33. Does tooling default to `DRY_RUN` with separate `EXECUTE` authorization?
34. Are per-ID/version conditional deletes used where applicable?
35. Are write-authority fencing, legal holds, and backup gates rechecked right before execute?
36. Are stop conditions wired for unexpected counts, identities, or conflicts?
37. Are batches, retries, deadlines, and rate limits bounded?
38. Are durable checkpoints and audits recorded for partial progress?
39. Are target API SLOs and source/replication/compaction health monitored during deletes?
40. Are actual affected counts, conflicts, and summaries archived?

### 46.5. NoSQL Mechanics and Physical Reclamation

41. Are differences between `DROP`, record `DELETE`, TTL, and physical reclamation understood?
42. Are wide-column tombstone, `gc_grace`, and repair interactions handled?
43. Were snapshots checked to confirm pinned physical files?
44. For Redis Cluster, did cleanup traverse every primary and hash slot?
45. For sharded / Global Tables / Cosmos DB, were region/partition scopes handled accurately?
46. For search, were aliases, indexes, templates, ILM, and direct clients audited?
47. Were aggressive cleanups/compactions avoided when threatening I/O or disk headroom?
48. Are logical deletions and physical bytes reclaimed tracked separately?
49. Is authoritative state separated from derived caches and indexes?
50. Were shared IaC, KMS, and network dependencies checked prior to `destroy`?

### 46.6. Operations, Docs, and Post-Decommission Checks

51. Are post-cutover architecture and data-flow diagrams updated?
52. Are ADRs/decisions on rollback, retention, and authority reviewed?
53. Are on-call runbooks purged of instructions telling responders to write to legacy?
54. Have target backup/PITR runbooks been restore-drilled with clear RPO/RTO?
55. Have dashboards/alerts shifted to target while keeping archive/retention monitoring?
56. Did IAM, service account, secret, and endpoint cleanup pass dependency review?
57. Did staging/fault-injection tests verify ghost writers, gaps, wrong cluster, and holds?
58. Are reconciliation, restore, approval, and deletion audit links attached to the change record?
59. Are clear owners assigned for archives, retention policies, and ongoing monitoring?
60. Is a post-deletion observation window scheduled with follow-up retrospectives?

## 47. Decommission Acceptance Certificate Template

~~~yaml
changeId: "cleanup-orders-legacy"
date: "approved-execution-date"
environment: "production"
legacyAsset:
  clusterId: "immutable-cluster-id"
  region: "region-a"
  namespace: "legacy-orders"
  authorityEpoch: "E42"
newAuthority:
  clusterId: "new-authoritative-cluster-id"
  authorityEpoch: "E43"
gates:
  reconciliation: "signed-evidence-reference"
  cdcDrained: "high-water-reference"
  clientInventory: "approved-dependency-report"
  rollbackClosed: "approved-record"
  retentionAndHold: "policy-check-reference"
  archiveVerified: "restore-drill-reference"
  operationsApproval: "change-approval-reference"
execution:
  mode: "bounded-conditional-delete"
  candidateManifest: "immutable-selection-reference"
  approvedMaximum: 50000
  actualDeleted: "measured"
  conflicts: "measured"
  aborted: false
  postDeleteVerification: "verification-report-reference"
operations:
  docsUpdated: true
  alertsUpdated: true
  iamReviewed: true
  retainedBackupOwner: "recovery-team"
  nextArchiveExpiryReview: "policy-derived-date"
~~~

**A certificate template is not proof of real deletion.** Populate `true`/`measured` values strictly from real verified evidence, approvals, and execution outputs—never fill in `actualDeleted`, `conflicts`, or timestamps by guessing.

## 48. Conclusion

**Deleting old data, retaining necessary copies, and updating operational documentation** are three sides of cleanly closing a NoSQL migration:

- **Deleting old data** removes divergent sources, cuts hosting cost, and eliminates stale copies—requiring fencing, reconciliation, retention/hold gates, dry runs, and explicitly approved scopes.
- **Retaining necessary copies** supports rollback, PITR, audits, investigations, and legal obligations—requiring archive/backup manifests, unbroken log chains, decryption keys, and tested restore drills rather than an unverified file dump.
- **Updating operational documentation** ensures the new platform is monitored, recovered, and debugged against true authority, topology, schemas, consistency, and dependencies—preventing stale runbooks from triggering severe incidents.

Most critical takeaways:

1. **Successful cutover does not grant permission to delete old stores.** Forgotten clients, rare jobs, CDC tails, and legal obligations may still depend on them.
2. **Rollback is a verified capability**, never merely leaving old servers turned on.
3. **Matching record counts never proves correctness.** Compare keys, values, versions, deletes, and invariants at an aligned consistency boundary.
4. **Never delete across unisolated scopes simultaneously.** Fence, quarantine, archive, approve, dry-run, execute bounded deletes, and verify.
5. **`DELETE`, tombstones, TTLs, compaction, and physical reclamation are distinct phases** across storage engines.
6. **Recovery copies differ from live operational replicas.** Multi-region replicas never replace immutable PITR backups.
7. **Backup retention requires full dependency chains**: baselines, incrementals/logs, schemas, KMS keys, permissions, and external object versions.
8. **Never override privacy/legal holds** simply to trim hosting bills.
9. **Legacy Java clients, SDKs, and schedulers must be fenced** at commit/auth boundaries, not just via DNS.
10. **IaC, KMS, IAM, and monitoring belong to the data lifecycle**, determining whether target systems run cleanly and backups remain decryptable.
11. **Every destructive workflow needs fail-closed guards**, signed/approved scopes, audits, and stop conditions.
12. **Updated runbooks must go live before old stores disappear**, and responders must know real recovery steps.

Before hitting "Delete," ask one final question:

> **"Have we proven the target store is the complete authoritative source, every client and pipeline left the old store, mandatory recovery copies are protected and test-restored, no obligation requires keeping this live dataset, and on-call engineers have accurate documentation for every incident afterward?"**

Whenever any part of that answer lacks **evidence**, keep the asset in **controlled quarantine** rather than executing irreversible deletion. Once every gate passes with proof, cleanup becomes **responsible lifecycle closure** rather than an operational gamble.
