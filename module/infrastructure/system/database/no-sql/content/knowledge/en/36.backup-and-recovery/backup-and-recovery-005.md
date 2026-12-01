# Backing Up While Writing and Supplemental Data Scope

A 24/7 user-facing NoSQL system generally cannot halt all writes to take a backup. While a backup process scans a collection, copies SSTables, takes a volume snapshot, or exports data to object storage, the application keeps creating new orders, changing statuses, updating balances, deleting records, and evolving data structures. **Copying many bytes does not automatically produce a backup that can restore to a consistent state.**

This lesson belongs to the **Backup and Recovery** chapter of the **NoSQL Database** module and focuses on two questions that must be answered together:

1. **How do you back up while writes continue without dropping records, mixing invalid states, or creating an unrecoverable copy?**
2. **Beyond primary data, what else must be captured—logs, metadata, configurations, encryption keys, external data, and sync points—so the application genuinely operates after restore and meets RPO/RTO?**

The general method is to establish a **meaningful source time/progress boundary**, use a database-supported snapshot/backup technique, preserve **the changes needed to move from the snapshot to the recovery point**, and **verify through restores**, rather than merely checking a `backup completed` message.

> **Central principle:** A sound backup must have a **defined data scope, a defined recovery point, sufficient data to replay/recover, verified integrity, and proof of successful restore**. When writes continue, you must know precisely which mutations the snapshot includes, which it excludes, and where changes during the overlap window live.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **offline backups, online/hot backups, crash-consistent snapshots, application-consistent snapshots, logical exports, physical snapshots, and incremental backups**.
2. Explain why **scanning changing data** does not necessarily yield a consistent cut.
3. Describe **write ACKs, transaction commits, WAL/commit logs/oplogs, MVCC, snapshot boundaries, checkpoints, and recovery replay**.
4. Determine the conditions for a backup to include every change before the recovery point without leaking partial transactions after it.
5. Distinguish **online backups on a single node** from **consistent snapshots across a replica set, shard group, multiple partitions/collections, and multiple systems**.
6. Identify supplemental data required: **log tails, indexes/schemas, tombstones, TTL state, topology/roles, encryption keys, users/permissions, configs, external blobs, CDC/outbox offsets, and dependencies**.
7. Design **backup manifests**, checkpoints, checksums, retention chains, and repeatable replay.
8. Diagnose **gaps, overlaps, stale snapshots, missing deletes, log retention expiry, orphan blobs, schema mismatches, and backups missing decryption keys**.
9. Plan RPO/RTO, PITR, restore rehearsals, isolation, and fault-injection testing while writes continue.
10. Contrast key differences across MongoDB, Cassandra/ScyllaDB, Redis, DynamoDB, Cosmos DB, and Elasticsearch/OpenSearch without misapplying guarantees across products.

## 2. Running Problem: Backing Up the Order Service at Peak Hours

Suppose a Java application handles:

~~~text
Database: 80 million Orders
Logical stores:
  Orders collection / table
  OrderItems collection / table
  Payments ledger or outbox
  Search index / read model
  Object storage holding order attachments

Traffic during backup:
  12,000 reads/s
   2,000 writes/s

Backup:
  Starts at 10:00
  Completes at 10:30
  Database continues accepting writes.
~~~

During the 30-minute backup, these changes occur:

~~~text
10:03 Order O101 CREATED
10:07 Order O102 PAID
10:10 Order O101 CANCELLED
10:11 Order O103 DELETED
10:20 Order O102 SHIPPED
10:25 Order O104 CREATED
~~~

If the backup job reads O102 at 10:05 and O101 at 10:28, the export may contain:

~~~text
O102: status=CREATED   (read before PAID/SHIPPED)
O101: status=CANCELLED (read after update)
~~~

That **almost certainly does not match** the database state at any single point in time. If `OrderItems`, `Payments`, and `Orders` are also scanned in different orders, the backup may mix a new `Order` with an old `Payment` or vice versa.

### 2.1. Risk of "Copying All Files While the Database Runs"

In a physical store, the database may be actively:

- Writing WAL/commit logs.
- Flushing dirty pages/memtables.
- Compacting/merging files.
- Updating manifest/index metadata.
- Replacing files and generations.

Using generic file copy (`cp`, `robocopy`, single-pass `rsync`) **without an engine snapshot/hot-backup mechanism** yields files from different points in time, missing logs, or missing manifests. The database may **fail to start after restore** or recover to an unproven state.

### 2.2. Risk of "Scan Then Subscribe to Change Stream After Scan Finishes"

~~~text
t0: Begin full scan.
t1: Scan key O101 version 3.
t2: Source updates O101 to version 4.
t3: Finish scan.
t4: Subscribe CDC from LATEST.
~~~

The update event to v4 between the scan and subscription can be **absent from both the scan and the stream**. This is a **gap**.

You cannot fix a gap simply by adding workers or checking total record counts read.

### 2.3. A Backup Can "Succeed" Yet Fail RPO

A backup finishes at 10:30 with a consistent cut at 10:00 and no supplemental logs. If an incident hits at 10:31, the system can only restore to 10:00: **potentially losing 31 minutes of writes** under that failure scenario, even though object storage received the backup at 10:30.

Therefore, distinguish:

- `backupStartedAt`: when the job started.
- `snapshotBoundary`: the state the snapshot represents.
- `backupFinishedAt`: when byte copying completed.
- `lastRecoverablePosition`: the latest position **backed by complete backup/log data** for recovery.
- `recoveryTarget`: the point an operator selects at restore time.

## 3. Backup Types and Consistency Levels

| Type | Meaning | Notes When Writes Continue |
| --- | --- | --- |
| **Offline backup** | Stop database/writes or enter a suitable quiesced state | Easy to reason about state; causes downtime |
| **Online/hot backup** | Create backup while database keeps serving | Must use a supported protocol/tool |
| **Logical backup/export** | Extract documents/rows/objects | Multi-page scans may not share a snapshot |
| **Physical backup** | Copy data files/SSTables/volume snapshots | Requires file/log/checkpoint consistency |
| **Crash-consistent snapshot** | State as if power was cut at a defined instant | Safe only if the engine supports crash recovery from that volume/log set |
| **Application-consistent snapshot** | App and DB complete/freeze required constraints | Requires a coordinator across stores/services |
| **Full backup** | Complete baseline within scope | Expensive in storage/bandwidth; may take long |
| **Incremental backup** | Changes since a prior baseline | Needs complete chain and ordering/versions |
| **Differential backup** | Changes since a full baseline | Shortens chain length in some models |
| **PITR (Point-in-Time Recovery)** | Restore to a supported point within a window | Requires baseline + continuous log/change history |

### 3.1. Hot Backup Does Not Mean Snapshot Isolation for Every Query

A backup tool may internally take a product-supported consistent snapshot. However, an ordinary API query like `find()` or `Scan` over changing data **is not automatically granted consistent snapshot semantics** just because it targets the same database.

### 3.2. Crash-Consistent Differs from Application-Consistent

Example: Java Order Service transferring money:

~~~text
Step 1: Database writes Payment=CAPTURED.
Step 2: External payment provider confirms payment.
Step 3: Database writes Order=PAID.
~~~

A crash-consistent DB backup right after Step 1 may be completely valid for the storage engine, yet **the business workflow between DB and payment provider** is mid-flight. On restore, **idempotency/outcome reconciliation** is required. A database snapshot does not create a distributed transaction with the payment partner.

### 3.3. A Consistent Snapshot Must Specify Scope

There are at least these levels:

~~~text
One document / key
One partition / transaction scope
One node / local storage engine
One shard / replica group
All shards in one database cluster
Multiple database clusters
Database + object storage + external provider
~~~

A per-key atomic primitive does not guarantee a consistent cut across shards, and snapshotting one filesystem does not automatically cover files on another volume.

## 4. What Is a "Consistent Cut" While the Database Keeps Writing?

View the database as having a history of committed changes:

~~~text
C1 -> C2 -> C3 -> C4 -> C5 -> C6
~~~

For a source with an ordered commit log, a consistent snapshot at \(L=4\) ideally reflects:

~~~text
Included: C1, C2, C3, C4
Excluded: C5, C6
~~~

That is, the snapshot represents **a valid state after a committed prefix**; with transactions, it must not contain a *half-transaction* if snapshot scope promises transaction consistency.

### 4.1. Snapshot + Log Replay

A PITR model:

~~~mermaid
flowchart LR
    S["Snapshot state at L0"] --> R["Replay committed changes (L0, Ltarget]"]
    R --> T["Recovered state at Ltarget"]
    M["Backup manifest / schema / keys"] --> S
    L["Archived WAL / oplog / change history"] --> R
~~~

If \(S(L_0)\) already includes all changes up through \(L_0\), replay changes **after** \(L_0\) per engine semantics. If an API only supports inclusive replay at \(L_0\), the recovery tool must handle overlap/duplicates per source and engine; never apply non-idempotent deltas twice.

### 4.2. Why Can a Backup Run for Minutes Yet Have One Boundary?

Databases can use **MVCC, copy-on-write pages, immutable SSTables, snapshot handles, transaction log pinning**, and similar mechanisms to maintain a logical view at one cut while bytes copy gradually. The condition is that the engine/tool controls **which versions/files/logs stay alive until copying finishes**.

Without a mechanism holding a consistent view, a long scan easily reads mixed versions lacking a single cut.

### 4.3. An Online Snapshot May Have "Fuzzy" Pages Yet Still Recover Cleanly

In some physical backup protocols, pages/files are copied at different times so the physical copy looks "fuzzy," yet **sufficient transaction logs and an engine-supported recovery protocol** redo/undo to restore a consistent state. Do not equate "files copied at different times" with "definitely corrupt backup"; the crux is **backup tool + required logs + restart/recovery contract**, not guessing from copy order.

### 4.4. Distributed Cluster Cuts Are Harder Than Local Crash Cuts

Suppose a transaction shifts state:

~~~text
Shard A: decrement reserved inventory.
Shard B: create order.
~~~

If shard A backs up before the transaction and shard B after, restoring can yield an Order without reserved inventory unless the engine provides **distributed snapshot/transaction recovery semantics** or business repair. Independent per-node snapshots do not automatically form a global transaction-consistent backup.

### 4.5. Important "Happens-Before" Cases

When a write completes before a snapshot carrying a strong boundary contract after the write, the state must reflect that write. When a write runs concurrently with a snapshot, the backup only needs to obey its published **scope and cut protocol**; do not assume every concurrent write must appear.

## 5. Timestamps That Must Never Be Mixed Up

| Point | Example | Key Question |
| --- | --- | --- |
| Client sends write | t=10:05:00 | Merely a request, not yet committed? |
| DB ACK | t=10:05:01 | ACK under which durability/write concern? |
| Source commit position | L=1500 | Same log/epoch? |
| Snapshot cut | L=1400 | Up to where does the snapshot include? |
| Backup file copy completed | 10:30:00 | Only when byte transport finished |
| Archived log position | L=1490 | Any gap between 1400 and 1490? |
| Restore target | L=1475 | Can logs replay cleanly up to here? |

A backup finishing copy at 10:30 with logs only up to L=1490 does **not** mean it can recover a committed write at L=1500. To confirm RPO, you must know **the durable backup set and log high-water mark**.

### 5.1. Wall-Clock Time Is Not a Log Sequence

Many engines expose logical positions such as LSN, oplog timestamp/term, sequence number, commit-log replay position, or checkpoint token. Each has its own semantics and scope. Never use a client-supplied `updatedAt` instead of a source log position.

### 5.2. Multi-Shard May Require Vector Positions

~~~yaml
snapshotBoundary:
  shardA: "opaque-A-500"
  shardB: "opaque-B-630"
  shardC: "opaque-C-910"
~~~

Three positions do not automatically form a **global consistent cut**. You need a protocol verifying they align with the cluster's distributed transactions/dependencies. Never combine them with `max()` or compare offsets across different shards.

### 5.3. Backup Age Does Not Equal Recoverable Age

A sound dashboard needs at least:

~~~text
lastSuccessfulBackupCompletion
lastVerifiedRestorableSnapshotBoundary
lastContiguouslyArchivedLogPosition
oldestAvailablePITRPosition
latestAvailablePITRPosition
lastSuccessfulRestoreDrill
~~~

Measuring only "24 hours since last successful backup" leaves you blind if log archiving stopped 10 hours ago.

## 6. Backing Up While Writing: Core Protocols

### 6.1. Protocol A — Brief Controlled Write Pause

~~~text
Pause writes / stop accepting new mutations.
Drain in-flight transactions to a known state.
Establish backup boundary.
Create supported snapshot.
Resume writes.
Copy snapshot bytes / archive logs.
~~~

Pros: simple to reason about. Cons: relies on genuinely quiescing **all writers/services/regions** and a backup primitive that sets the boundary quickly. Turning on a "maintenance UI" alone fails if background workers keep writing.

### 6.2. Protocol B — Consistent Snapshot via Database Mechanism

~~~text
Database establishes snapshot handle/cut.
Writers continue.
Backup tool copies stable snapshot view.
Manifest records snapshot generation and source position.
Restore tool reconstructs that exact view.
~~~

Suitable when the engine supports online backups/snapshots at the needed scope. Never substitute an ordinary paginated scan without equivalent guarantees.

### 6.3. Protocol C — Physical Backup + WAL/Commit-Log Continuation

~~~text
Start backup with engine-approved checkpoint/log archive.
Copy data files while writes continue.
Keep all required WAL/commit log segments.
Record the log sequence needed to begin recovery.
Continue archiving through desired restore target.
Restore base backup and replay logs in documented order.
~~~

Crucially, **zero required segments may be lost**. If one segment between L1000 and L1050 is deleted, retaining up to L2000 cannot patch the gap.

### 6.4. Protocol D — Logical Snapshot + Overlapping CDC

A system lacking a global snapshot primitive may use:

~~~text
Open CDC before beginning scan.
Persist a safe start position.
Scan initial data by bounded chunks.
Buffer/replay changes emitted during scan.
Apply version-aware merge + delete tombstones.
Mark complete after proving no gap.
~~~

This is **a design family**; there is no universal "open CDC then scan" recipe for every NoSQL engine. You need source-specific cursors/sequences, collision/window handling, per-key ordering, transaction boundaries, and version semantics so an older scanned row never overwrites a newer change.

### 6.5. Protocol E — Managed Point-in-Time Backup

A managed database may provide PITR/continuous backups as an official feature, managing snapshots/logs internally. The team still must check:

- Actual RPO/retention window and supported mode.
- Per-table/container/cluster/region scope.
- Resources excluded from backup.
- Whether restore creates a **new resource** or replaces in place.
- Whether configs/IAM/networking/keys restore automatically.
- How the application shifts traffic and validates post-restore.

Do not assume the label "continuous backup" means all microservices recover to a single global cut.

## 7. Three Classic Races When Backups Meet Writes

### 7.1. Race A — Lost Update Between Scan and Change Capture

~~~text
t0 Scan O101 v1
t1 UPDATE O101 to v2
t2 Scan completes
t3 CDC starts at LATEST
~~~

If the snapshot holds v1 and CDC missed the v2 event, the restore is permanently wrong. You need a **snapshot cut with log continuation** or change capture before/during the scan per protocol.

### 7.2. Race B — Stale Snapshot Row Resurrects a Delete

~~~text
t0 Scanner reads O102 v9 into an in-memory page.
t1 Source DELETE O102 v10 commits.
t2 CDC applies DELETE v10 to backup-derived target.
t3 Scanner flushes its buffered v9 upsert.
~~~

If the target blind-upserts, O102 **resurrects**. Ordering/version guards and tombstone/generation semantics are needed; with engine-native filesystem snapshots, recovery semantics must handle this per the snapshot/log contract rather than stitching scans manually.

### 7.3. Race C — Multi-Record Transaction Split in Half

~~~text
Transaction T42:
  Write Payment PAID in partition P1.
  Write Order CONFIRMED in partition P2.

Backup P1 at logical time 12:01.
Backup P2 at logical time 12:00.
~~~

Without a global transaction snapshot, restoring can show Payment without Order. You need distributed transactions/consistent cuts or **reconciliation of business invariants** via event/outbox/ledger history after restore.

### 7.4. Race D — Logs Truncated While Backup Is Still Running

~~~text
t0 Backup captures base at L100.
t1 WAL segment covering L101..L200 is archived temporarily.
t2 Source retention removes that segment.
t3 Backup finishes and tries to replay from L100.
~~~

If segment L101..L200 was not durably saved to the backup repository, the recovery chain breaks. **Retention capacity is a correctness requirement**, not just storage optimization.

### 7.5. Race E — Schema Changes Mid-Export

~~~text
t0 Export first half using schema v1.
t1 Deployment changes shape/index/serialization.
t2 Export second half using schema v2.
~~~

Backups need engine-supported schema cuts/DDL capture or transformer versioning; otherwise restores may drop fields, misapply defaults, or misread data. Backup scope **includes metadata/schema changes** whenever they affect how bytes are interpreted.

## 8. Backups Must Answer "How Far Back Can We Recover?"

### 8.1. Recovery Point Objective (RPO)

**RPO** is the maximum data loss the business accepts in an incident. One way to express it:

~~~text
RPO target: <= 5 minutes of acknowledged writes
~~~

Measuring it requires knowing under which mode writes were ACKed and what the last recoverable source position/time is. Daily backups paired with continuous log archiving achieve a very different RPO than daily full backups alone.

### 8.2. Recovery Time Objective (RTO)

**RTO** is the time to restore service to a defined level. It includes:

~~~text
Detect incident
  -> authorize recovery
  -> allocate restore resources
  -> copy/read base backup
  -> replay logs / rebuild indexes
  -> validate correctness
  -> reconnect clients / cut over
  -> warm up caches and stabilize
~~~

A smaller backup does not automatically yield a smaller RTO if the incremental chain is long, decryption keys are unavailable, or index rebuilds drag on.

### 8.3. PITR Granularity

Depending on the engine, targets may be selectable only by **timestamp, LSN, cluster time, or nearest bound**. Never promise millisecond-level recovery if the service supports only coarse granularity or log retention has gaps.

### 8.4. RPO Differs from Write Replication Lag

A replica catching up to the primary does not mean the backup repository holds the latest data. Conversely, the log archive may already hold committed changes while a follower lags. **Replication health and backup recoverability need separate metrics.**

### 8.5. Durability Must Specify the Failure Model

A backup in the same account/region/credentials as the source can vanish when ransomware or an admin script wipes both. Protecting against disasters requires factoring in **the backup repository's failure domain**, cross-region/object-lock/immutable backups, credential isolation, and restore drills—not just engine consistency.

## 9. What Is "Supplemental Data Scope"?

A backup can contain **every document/row** yet still lack critical information required to restore the application. Build an **inventory of state and dependencies** before choosing backup tools. Scope must flow from business invariants and recovery paths, not merely the database name.

### 9.1. Component Matrix to Evaluate

| Component | Why It May Be Needed | What Breaks If Missing? |
| --- | --- | --- |
| Primary data: documents/rows/keys | Source-of-truth state | Missing records/values |
| WAL/commit log/oplog/log tail | Replay post-snapshot changes/PITR | Lost writes between backup and recovery point |
| Database metadata/manifests | File/table/shard mappings, file generations | Physical backup fails to open or wrong scope |
| Schema/collection/keyspace definitions | Data types, validators, TTLs, partition strategy | Bytes restore, yet app reads/writes fail |
| Index definitions | Uniqueness/search/access semantics | Broken performance; uniqueness enforcement may differ |
| Tombstones/delete history | Reflects deleted records | Old backups can resurrect records |
| Transaction/commit metadata | Commit/abort, distributed transaction recovery | Half-transactions or uncommitted state applied |
| Users/roles/permissions | DB privileges and service accounts | Service cannot log in or gets excessive privileges |
| TLS/certificates/trust bundles | Connections and endpoint verification | Client handshakes fail |
| Encryption keys/KMS references | Decrypt data files/backup objects | Bytes exist, yet cannot be decrypted |
| Database engine/version/config | File formats, compression, feature flags | Incompatible restore |
| Shard/rack/region/topology metadata | Replica placement and routing | Cluster boots with wrong placement/routing |
| CDC/outbox connector offsets | Resume event processing | Events duplicated or skipped |
| Consumer checkpoints/read model positions | Track where projections applied up to | Search/cache/analytics wrong or double-effected |
| External blobs/attachments | Files stored outside NoSQL | Records point to missing objects |
| Backup catalog/manifests/checksums | Identify chains and integrity | Unknown which artifact set to restore |
| Audit/ledger/idempotency keys | Distinguish executed operations | Double-charges/double-reserves after restore |
| Application version/migrations | Decode and process older schemas | New code cannot read old state |
| Infrastructure config/IaC | Provision networking/storage/runtime | Have backups, yet cannot stand up service |

**Not every component must sit inside the same tarball.** What matters is that each required component has a verified **recovery source, version, ownership, and procedure**.

### 9.2. Grouping into Three Categories

**A. Data that must be backed up or have an equivalent recovery copy**

- Authoritative entities.
- Immutable event/ledger history.
- Required objects in blob storage.
- Changelogs/logs for PITR.
- Encryption key material or a path to restore key usage rights.

**B. Data that can be regenerated, with a plan**

- Secondary/search indexes if rebuildable from authoritative sources.
- Cache entries if the cache is not a source of truth.
- Materialized views with deterministic rebuilds.
- Derived aggregates given complete raw events.

**C. Metadata/configuration to stand up the recovery environment**

- Data models/schemas/index policies.
- Topology, permissions, secrets/key references.
- Service configs, DNS/endpoints, feature flags.
- Backup manifests, checkpoints, migration versions.

Classification depends on the product and business. A search index assumed "derived" that stores human annotations existing nowhere else is **no longer fully rebuildable**.

## 10. Primary Data and Logical Collection/Table Scope

### 10.1. Inventory by Domain Rather Than Collection Name

Example Order domain:

~~~text
Orders
OrderItems
Payments
PaymentIdempotency
Refunds
OrderEvents
Outbox
CustomerCreditReservations
AuditTrail
AttachmentsMetadata
~~~

Backing up only `Orders` can restore a "PAID" Order lacking its Payment ledger, refund records, or idempotency entries. **Backup scope must reflect invariants**, not just the GET Order API.

### 10.2. New Namespaces Created During Backup

If an app deploys a new version creating `orders_v2` mid-backup, a job that snapshotted the collection list at start may miss the new namespace. You need:

- Database-native consistent catalog/snapshots.
- Backup discovery policies for schema/catalog changes.
- Backup versions/manifests listing protected namespaces.
- A freeze/migration policy during the snapshot window if required by engine/tooling.

### 10.3. Temporary Collections and Staging

Not all temporary data needs backing up, yet distinguish:

- Temporary collections holding purely rebuildable workspaces.
- Queues/staging holding **unprocessed commands**.
- Outboxes holding unpublished events.
- Upload staging holding unfinalized files already ACKed.

Blindly dropping "temporary" staging during restore can lose user-confirmed operations.

### 10.4. Unique Indexes and Validators

If unique indexes/validators are defined externally or rebuilt under different policies, restores can admit duplicates or reject valid records. **Preserve index definitions/constraints** or specify exact regeneration rules.

### 10.5. Secondary Indexes Are Sometimes Rebuildable

Some systems restore data and regenerate indexes automatically, avoiding physical index file copies. Still, **index definitions and rebuild durations** impact RTO and post-cutover performance. Never state "indexes don't need backing up" as a blanket rule.

## 11. Change Logs and the "Supplemental Time Window"

Suppose:

~~~text
Snapshot boundary: L1000
Backup ends:       L1800 (source progress at finish)
Crash later:       L2200
~~~

To recover to L2200, you need:

1. Valid snapshot at L1000.
2. **All required committed changes from after L1000 through L2200**.
3. Metadata defining log ordering, transaction boundaries, and source identity.
4. Recovery tooling capable of replaying cleanly.

Saving only an export at L1000 and the last known record at L2200 while missing L1001...L2199 is **insufficient**.

### 11.1. Logs Are Not Always Domain-Event Streams

**WAL/commit logs** used for storage recovery differ from:

- CDC change streams.
- Kafka topics of domain events.
- App audit logs.
- Outboxes.
- Replica shipping logs.

A CDC topic may filter operations, emit only latest values, drop tombstones, or expire too soon. It **does not automatically replace a WAL** for physical database recovery unless a product-backed recovery protocol permits it.

### 11.2. Immutable Baseline + Ordered Changes

In a simplified model:

~~~text
RecoveredState(Ltarget) =
  ApplyCommittedChanges(
      BaselineSnapshot(Lbase),
      ChangeRange(after Lbase, through Ltarget)
  )
~~~

Conditions:

- Snapshot has a valid boundary.
- Change range is **complete and in engine-required order**.
- Transactions/aborts/rollbacks are handled.
- Duplicate overlaps do not re-trigger non-idempotent effects.
- Deletes/TTLs/schemas/key changes are accurately represented.

### 11.3. Log Pinning and Retention

While a backup runs, the source may need to retain log segments longer than usual. If a snapshot takes 12 hours while useful oplog/commit log retention is only 2 hours, tooling may need to:

- Properly pin/retain segments.
- Archive continuously before source truncation.
- Shorten snapshot duration.
- Expand log/archive capacity.
- Or switch to another snapshot mechanism.

**Never extend retention arbitrarily** without accounting for disk usage, compaction, and engine limits.

### 11.4. Snapshot + Incremental Chain

Example:

~~~text
Full F1 at L1000
Increment I1: L1001..L1500
Increment I2: L1501..L2000
Increment I3: L2001..L2300
~~~

Restoring to L2250 requires F1 + I1 + I2 + the valid part of I3. If I2 is lost, I3 may remain a valid object yet **cannot form a complete chain**.

### 11.5. Key-Compacted Change Logs

A log retaining "latest value per key" can support building **latest-state projections** in some designs, yet omits intermediate business events/deltas. If recovery needs to replay `points += 5`, `points -= 3`, or audit every transaction, a compacted latest-state log **is not equivalent to a complete event ledger**.

### 11.6. Unknown Write Outcomes on Crash

A client timeout before ACK may still have committed. On restore, never assume "the request timed out so it isn't in the backup." Authoritative commit history and idempotency operation IDs must decide outcomes, reconciled with clients/external effects.

### 11.7. WAL Copies Must Be Backup-Tool Compatible

Never manually slice, read, or splice WAL bytes across engines or versions. Ordering, headers, checksums, log segment rotation, compression, transaction records, and retention are **protocol-specific**. Use vendor-supported recovery APIs/tools.

## 12. Tombstones, Deletes, TTLs, and "No-Longer-Present" Records

**Data deletion** is a critical mutation for recovery. A backup lacking tombstones or delete events can resurrect records the business deleted.

### 12.1. Example Timeline

~~~text
Snapshot at L100:
  O101 version 8 exists.

L110:
  DELETE O101 version 9.

Restore from snapshot L100
  and replay only INSERT/UPDATE events.
~~~

Wrong result: O101 still exists. To recover L110 accurately, replay deletes/tombstones per engine semantics.

### 12.2. Physical Tombstones Differ from Logical Delete Events

In LSM engines, tombstones are internal structures preventing old SSTables from resurrecting values. A **logical deletion record** in CDC/outbox is a different abstraction. With physical snapshots, the engine must preserve required tombstones; when building read models from logical events, consumers must handle delete semantics properly.

### 12.3. TTL Is Part of State or Policy

A record:

~~~json
{
  "sessionId": "s-100",
  "state": "ACTIVE",
  "expiresAt": "2026-11-14T12:00:00Z"
}
~~~

Backing up at 11:00 and restoring at 14:00 encounters policies:

- Engine TTL evaluates expiration against restore/runtime clocks.
- TTL metadata may or may not survive depending on backup type.
- TTL deletes may already have executed before or during backup.
- Business rules forbid treating expired sessions as active.

Therefore inspect **TTL metadata, expiration policies, and restore timing**. Never promise "exact 11:00 state" while ignoring clock-dependent expiration.

### 12.4. Tombstone Retention and Old Snapshots

If an old snapshot holds O101 v8, downstream replay must know O101 was deleted at v9. If tombstones are garbage-collected before old snapshot merges finish, the target can resurrect data. Keep version/generation/retention guards aligned with the **oldest replayable snapshot**.

### 12.5. Privacy-Driven Deletes

Backups may hold data users requested to delete. Retention, key destruction, legal holds, and restore procedures must obey applicable policies/laws. **Never restore an old backup and accidentally republish validly deleted data**; replaying a deletion ledger or post-restore deletion controls may be necessary.

### 12.6. Soft-Delete vs. Hard-Delete Differ

A `deleted=true` record is preserved state. Hard-delete leaves absence; verifying absence after restore requires knowing **that the key existed and when its delete committed** if the goal is preventing resurrection.

## 13. Transaction Boundaries Across Multiple Collections/Partitions

### 13.1. Per-Document/Partition Atomicity Does Not Extend Cluster-Wide

A NoSQL database may guarantee atomic single-document or single-partition updates; that does not grant a **consistent backup of all collections** while concurrent transactions run. Align backup scope with transaction scope.

### 13.2. Cross-Shard Transactions

If an engine supports distributed transactions, backup/PITR must specify how to handle:

- Transactions begun before the snapshot cut that commit after the cut.
- Durable commit decisions not yet applied on one shard.
- Transactions aborted after prepare.
- Coordinator/transaction metadata living outside data shards.

Never stitch independent per-shard snapshots picked "close in timestamp" to fabricate a transactionally consistent result.

### 13.3. Outbox and Inbox Are Business Data

Java example:

~~~text
Transaction:
  save Order PAID
  save OutboxEvent(OrderPaid, eventId E42)
~~~

If a snapshot includes the Order without its OutboxEvent in the same consistency boundary, downstream misses the event. Restoring Outbox without Order can publish an event lacking source state.

### 13.4. Consumer State and Event IDs

After restore, connectors/consumers may re-read E42. The system needs:

- Stable event/operation IDs.
- Idempotent target application.
- Checkpoints aligned with **durable apply**, not mere fetch.
- Procedures when offsets expire past retention.

Never attach an old environment's checkpoint directly onto a database restored from an older snapshot without handling the case where **checkpoints sit ahead of state**.

### 13.5. Payment Providers Are Outside the DB Backup

If Payment was captured externally, a restored database may not reflect that capture. On restart, reconcile via **idempotent provider queries/webhooks/ledgers**—never re-trigger capture from stale local records.

## 14. External NoSQL Data and Multi-System Boundaries

An Order document may store only a file path:

~~~json
{
  "orderId": "O900",
  "invoiceObjectKey": "invoices/2026/O900.pdf",
  "invoiceObjectVersion": "obj-ver-12",
  "status": "PAID"
}
~~~

If the NoSQL backup keeps the document while the object storage bucket purged `obj-ver-12`, the invoice file is lost. **Database backups and blob backups require a cross-system consistency plan.**

### 14.1. Referential Consistency with Blobs

Suppose:

~~~text
t0 Upload blob B1.
t1 Write DB reference to B1.
t2 Delete old blob B0.
~~~

Backing up DB at t1 with blobs from before t0 leaves an orphan reference to B1. Backing up blobs after t2 with DB from before t1 leaves DB pointing to deleted B0.

### 14.2. Object-Versioned Backup Protocol

One design:

1. Store **immutable object versions** or object version IDs.
2. DB records point to specific versions, not just "latest path."
3. Bucket snapshots/backups/retention preserve versions referenced by retained DB snapshots.
4. Choose a DB recovery cut.
5. Restore/validate object references against the manifest.
6. Garbage-collect old objects **only after required retention**.

Object versioning alone does not guarantee consistent cuts; retention/reference tracking and recovery policies are needed.

### 14.3. Message Brokers

Kafka/queues may hold published yet unprocessed events. DB backed up at L100 with broker state at offset 300 can cause:

- Events published while restored DB lacks the source write.
- DB holds outbox events missing from the broker.
- Consumer checkpoints mark processed while restored target lacks effects.

Define **event replay protocols, producer idempotency, outbox state, and checkpoint recovery**, rather than copying topic files.

### 14.4. Caches and Search Read Models

Caches are often marked **do-not-backup** since they rebuild, yet upon source restore:

- Pre-disaster cache entries may hold **future state** relative to the restored DB.
- Search indexes may have applied events past the recovery point.
- Client sessions may carry `expectedVersion` ahead of the restored source.

Thus **invalidate/reset/rebuild** per recovery epoch or restore projections to the same cut. Never reuse a "still running" cache/index without comparing source lineage.

### 14.5. Tenant-Specific Scope

When restoring only one tenant:

- Data may share shards/collections with other tenants.
- Unique indexes/aggregate counters may have global scope.
- Cross-tenant references or shared auth rules may interfere.
- Replaying tenant-only events requires filtering while preserving invariants.

An engine supporting cluster PITR does not necessarily support **transactionally consistent single-tenant restores** without touching other tenants. Dedicated export/import/reconciliation procedures are needed.

## 15. Metadata, Configuration, Permissions, and Encryption Keys

A backup with bytes yet missing metadata or keys can be **unusable**.

### 15.1. Schemas and Migration Versions

Record:

~~~text
database engine/version
collection/table/namespace definitions
index and uniqueness definitions
TTL policy
validation rules
serialization formats / schema registry
application migration version
compatibility notes
~~~

For example, restoring a database to schema v3 while deploying a Java service expecting v5 causes errors or incompatible writes.

### 15.2. Shard Topology and Routing

Physical backups may embed partition/shard placement metadata and replication terms per engine. Restoring to a new cluster may require **topology reconfiguration**, never copying member IDs/hostnames/configs directly to boot with identical identities on the production network.

In particular, prevent **two clusters claiming authority** when restoring into a test environment near production.

### 15.3. Users/Roles/Permissions

Data-only backups do not always include:

- Database users/roles.
- Service account mappings.
- Authentication configurations.
- Network allowlists.
- TLS trust/certificates.
- IAM policies.

Use Infrastructure-as-Code, secrets management, and privileged recovery procedures to recreate proper access—**never bundle plaintext credentials alongside backup objects**.

### 15.4. Encryption at Rest and KMS

If a backup is encrypted under key ID K1, restoring requires **decrypting with K1 or a recovery wrapping key**. If K1 is deleted/disabled/revoked, backups can become useless.

Store:

~~~text
key reference / version / region
encryption algorithm/mode metadata
roles authorized to decrypt
key-retention policy >= backup retention
cross-region key portability constraints
documented emergency recovery procedure
~~~

Never record **private keys/passwords/secret bytes** in lessons, logs, or public manifests; enforce least privilege and separation of duties.

### 15.5. Encryption in Transit and Restore Isolation

A restore drill must never connect by mistake to production brokers or payment providers with live credentials and trigger side effects. Restore environments need **network isolation, dummy credentials/endpoints, masked test data, and zero outgoing customer notifications**.

### 15.6. Backups Are Sensitive Data

Backups may hold PII, tokens, and embedded credentials. Enforce encryption, access logs, immutability, retention/deletion policies, geographic residency, and auditing per legal/organizational requirements.

## 16. Backup Manifest: Description Proving a Recovery Set

A backup should never be just a folder `backup_2026-11-14/` with thousands of files. You need a **manifest** describing every artifact, source, snapshot boundary, logs, dependencies, checksums, versions, and restorability.

### 16.1. Illustrative Manifest

~~~yaml
backupId: "orders-prod-20261114-100000"
formatVersion: 1
status: "COMPLETE"
createdAtUtc: "2026-11-14T10:00:00Z"
completedAtUtc: "2026-11-14T10:32:15Z"
source:
  engine: "illustrative-nosql"
  engineVersion: "documented-release"
  clusterIdentity: "orders-prod-r1"
  region: "r1"
  epoch: "term-42"
scope:
  namespaces:
    - "orders"
    - "payments"
    - "outbox"
  excludedNamespaces:
    - "rebuildable-temporary-cache"
consistency:
  guarantee: "engine-supported-point-in-time-snapshot"
  snapshotBoundary: "opaque-source-position-L1000"
  transactionScope: "documented-by-engine"
artifacts:
  - id: "base-001"
    uri: "object://private-backups/orders/base-001"
    sizeBytes: 100000000000
    sha256: "<calculated-checksum>"
requiredChangeHistory:
  startExclusive: "L1000"
  archivedThroughInclusive: "L1800"
  archiveArtifacts:
    - "logs-1001-1400"
    - "logs-1401-1800"
dependencies:
  schemaBundle: "schema-version-15"
  appRelease: "order-service-42"
  encryptionKeyRef: "kms:private-key-reference"
  objectVersionCatalog: "object-catalog-20261114"
  cdcCheckpointPolicy: "reconcile-after-restore"
validation:
  checksumStatus: "PASS"
  restoreDrillId: "not-yet-run"
  verifiedRestorableThrough: "L1800"
~~~

This is an **information template**, not a universal format automatically understood by any database or backup tool. `status: COMPLETE` should only be published once files/log segments/checksums/cut metadata are durably committed; `restoreDrillId: not-yet-run` signals no restore proof yet exists.

### 16.2. Inclusive/Exclusive Boundaries and Log Ranges

`startExclusive: L1000` means the snapshot already contains mutations through L1000, so log replay begins **after L1000**. If tooling uses inclusive source positions, apply an engine-appropriate deduplication protocol. Never write vague labels like "backup logs from around 10 AM."

### 16.3. Manifest Immutability After Publish

A pattern:

~~~text
1. Write artifacts to staging prefix.
2. Upload and verify checksums and lengths.
3. Verify source-log coverage / artifact generation.
4. Write immutable complete manifest last.
5. Publish a small pointer to latest complete manifest.
~~~

If a crash occurs at step 2, no complete manifest exists and the backup is not considered successful. If object storage/repositories offer atomic puts/conditional writes/versioning, use them per contract; never assume directory renames are atomic across all object stores.

### 16.4. What Do Checksums Guarantee?

SHA-256/CRC detects corruption or transfer mismatches within scope. **Checksums do not prove database consistency** or that all documents are present. An export missing deletes yet free of bit errors still has a "valid" checksum.

### 16.5. Signed Manifests and Provenance

In high-risk environments, sign manifests and record:

- Backup agent/tool version.
- Source cluster identity and term.
- Executing IAM principal.
- Timestamp and location.
- Repository generation/object version.
- Approval/audit trail.

Never trust a `latest.txt` pointer without verifying a properly signed/authorized manifest, especially when recovering after a security incident.

## 17. Backup Chains and the "No-Gap" Condition

An incremental chain might look like:

~~~text
F1: full snapshot at position L1000
I1: changes L1001..L1200
I2: changes L1201..L1600
I3: changes L1601..L1900
~~~

Restoring to L1800 requires `F1 -> I1 -> I2 -> part of I3` per recovery protocol. **Losing I2 destroys the ability to recover L1800**, even if I3 is intact.

### 17.1. Why Timestamp Overlap Is Not Enough

Two archive artifacts:

~~~text
File A: 10:00..10:10
File B: 10:10..10:20
~~~

They look contiguous by wall clock, yet that does not prove contiguous log positions—especially when:

- Source clocks jump.
- Log segments rotate.
- Shards fail over/epochs change.
- Log compaction runs.
- Data streams suffer gaps within the interval.

Rely on source positions/segments and vendor recovery-chain validation.

### 17.2. Incremental Types Depend on Engine

"Incremental" can mean:

- Changed file blocks.
- Newly flushed immutable SSTables.
- New WAL segments.
- Logical change records.
- Managed service snapshots.

Never splice an incremental from baseline F1 onto baseline F2 merely because they share a namespace if versions, file identities, or backup chains are incompatible.

### 17.3. Garbage Collection Can Delete a Needed Base Backup

If retention checks only creation date and deletes F1 while I1..I5 still depend on F1, the incremental chain becomes unusable. Evaluate **the dependency graph of restore sets** before expiring artifacts.

### 17.4. Garbage Collection in Object Repositories

Blobs referenced by any active manifest must never be deleted. GC must understand:

~~~text
Live manifests
  -> required baseline artifacts
  -> incremental/log artifacts
  -> object versions
  -> key references
~~~

If a manifest publishes before artifacts are durably persisted, GC or restore jobs may observe a "complete" backup missing bytes.

### 17.5. Backup Chain Length Affects RTO

Restoring one full + 100 incrementals can consume far more time/metadata/objects than a fresh full, even if total stored bytes are smaller. Test **actual restore throughput and dependency resolution**, not just storage bills.

## 18. Controlling WAL/Oplog/Commit-Log Retention

Log retention must cover the **oldest required recovery boundary** with headroom and source pressure accounted for.

### 18.1. Log Rate Sizing Problem

Suppose:

~~~text
Average committed log production: 30 MiB/s
Full snapshot duration:           6 hours
Safety reserve:                   2 hours
~~~

Raw log volume over 8 hours at steady rate:

\[
30\ \mathrm{MiB/s}\times8\times3600
=864\,000\ \mathrm{MiB}
\approx843.75\ \mathrm{GiB}
\]

This excludes compaction, compression, traffic spikes, per-shard skew, filesystem overhead, and replication backlogs. If the source retains only 100 GiB without parallel archiving, holding enough logs is dubious.

### 18.2. Never Wait Until Backup Ends to Ship Logs If Retention Is Short

If the log window is 2 hours while a snapshot takes 6 hours, starting log archival **after** the snapshot misses early committed changes. Use **log archiving/pinning before or during the snapshot** per engine.

### 18.3. Headroom Must Budget for Worst Case

Holidays or batch imports can quintuple write rates. Retention sized for averages can exhaust in one hour. Monitor:

- Archive rate and byte backlog.
- Oldest log still retained.
- Last contiguously archived segment.
- Log disk used and free.
- Estimated snapshot duration remaining.
- Per-shard max delay.

### 18.4. Archive Pipelines Also Have Failure Modes

- Object storage throttling/outage.
- KMS unavailability.
- Network egress saturation.
- Insufficient local staging disk.
- Corrupted/partial uploads.
- Wrong permissions/expiration.
- Worker checkpoints advancing ahead of durable uploads.

A collector reporting "read WAL" does not mean the WAL **is durably preserved in the backup repository**.

### 18.5. Missing Log Segment: Do Not Patch with `LATEST`

If restoring L1000->L2000 yet segment L1300->L1400 is missing, never skip it and declare PITR success. You must:

- Select a valid later full snapshot.
- Recover to before the gap if RPO remains acceptable.
- Locate an alternate valid copy/archive.
- Or disclose the recovery gap/data loss and execute reconciliation.

### 18.6. Log Archiving Can Impact the Source

Pinning logs too long fills disks or blocks compaction/recycling. Balance backup coverage and live availability using storage budgets, rate controls, and alarms—never crash production just to preserve infinite old logs.

## 19. Managing Backups Under Concurrent Compaction/Rebalance

NoSQL engines can alter file layouts and shard placement **even while logical data remains unchanged**.

### 19.1. LSM Compaction

An LSM engine may delete older SSTables after merging into new files. If a backup copies a directory without file pinning or snapshot handles, files can vanish between listing and opening. Use engine-appropriate **snapshot manifests, hardlinks, filesystem snapshots, or backup APIs**.

### 19.2. MongoDB/WiredTiger Page Versions

MongoDB has specific storage engine, cache, journal, and replication oplog semantics. Never treat copying a live data directory via ordinary filesystem commands as a valid online backup. Use supported methods (logical, physical snapshots/hot backups, managed service backups) per topology.

### 19.3. Resharding During Backups

A key may migrate from shard A->B while snapshots scan concurrently:

~~~text
Scanner A has not yet read the key.
Migration moves key from A to B.
Scanner B already passed its destination range.
~~~

Without cluster-aware snapshot/resharding semantics, keys can be **skipped or duplicated**. Never run uncoordinated per-shard scans and stitch them into a consistent database image.

### 19.4. Leader Election/Term Changes

If a source leader fails over mid-backup, positions/terms can shift. Backup chains require engine protocols tracking log history, rollbacks, and commit points—never subtract offsets across two epochs as a single continuous sequence.

### 19.5. TTL/Compaction and Replica Divergence

A lagging replica may hold older files/rows differing from the primary. Taking a physical backup from an ineligible replica can produce an older-than-expected recovery point. Pick a **healthy/caught-up/eligible read source** per backup tooling and write concern—never pick a follower solely because it is lightly loaded.

### 19.6. Multi-Volume Snapshots

If WAL sits on volume V1 and data files on V2, sequential volume snapshots without atomic groups or coordination can yield an inconsistent crash image. Use a **multi-volume consistency mechanism or documented recovery ordering**.

### 19.7. Backing Up from a Replica to Offload Leaders

This can be a valid strategy if you check:

- How far has the replica applied/persisted?
- Does the backup tool support secondary/follower sources?
- Does backup load hinder replication apply/catch-up?
- Is there a snapshot/log cut tied to the authoritative source?
- Can the exact restorable position be recorded?

Backing up from a slow follower does not meet RPO simply because the follower holds a copy of the data.

## 20. Online Backups and Cluster Performance Impact

Backups are real workloads consuming:

- Storage read IOPS/throughput.
- Page cache / DB cache.
- CPU for compression/checksums/encryption.
- Memory for buffers.
- Network egress and object-storage uploads.
- WAL/log retention space.
- Rebalance/compaction bandwidth.

### 20.1. Scans Evict Cache Locality

A 50 TiB full scan can evict hot point-read pages from cache. Users see p99 climb even though backups are "read-only." Measure cache misses, device queues, page-cache churn, and read traffic on the source.

### 20.2. Backups Affect Write Latency

If backup copies contend for disk against WAL fsyncs/compaction, write p99 rises even at constant logical write QPS. You need to:

- Rate-limit backup I/O.
- Pick suitable backup sources.
- Avoid overlapping heavy maintenance windows.
- Adjust concurrency to live SLOs.
- Trigger pauses/throttling when latency breaches thresholds.

### 20.3. An Illustrative Budget

~~~yaml
backup:
  maxConcurrentReaders: 3
  maxReadMiBPerSecond: 250
  maxUploadMiBPerSecond: 200
  maxBufferMiB: 1024
  pauseWhen:
    criticalWriteP99MsAbove: 600
    walFreeGiBBelow: 100
  resumePolicy: "from durable checkpoint"
~~~

This is a **sample policy**, not a standard configuration for every NoSQL engine.

### 20.4. Archiving Resources Matter Even More Than Full Backups

If full backups throttle heavily while log generation stays high, archive spools can fill up. Design throttling alongside **log retention and catch-up**, not just scanner load reduction.

### 20.5. Targets to Measure

A backup operates safely when:

~~~text
Live API SLO remains acceptable.
No source log coverage gap.
Backup objects are durably stored.
Snapshot/metadata boundaries remain valid.
Archive backlog stays within budget.
Restore drill succeeds from published manifest.
~~~

"Backup job ran 30% faster" is not success if it degraded API p99 or dropped log segments.

## 21. Backup Repository Security and Anti-Ransomware

A multi-AZ cluster does not protect backups from a credential authorized to delete all objects.

### 21.1. Protective Layers

- Separate backup repository permissions from application write principals.
- Write-once/immutability/object lock where infrastructure supports it and configured properly.
- Versioning and delete protection.
- Encryption at rest and in transit.
- Offsite/cross-region copies per residency policy.
- KMS key-retention aligned with backup retention.
- Separate recovery role with approval/auditing.
- Periodic verification and restore drills.

### 21.2. Do Not Substitute "Multi-Region Replicas" for Backups

An accidental delete or faulty deployment can replicate to every region immediately. Immutable backups with retention and isolated restore plans protect against **logical/cyber corruption** scenarios that replication cannot solve.

### 21.3. Test Separate Recovery Privileges

Do not allow a backup job service account both to write source data and delete all backup generations unnecessarily. Recovery operators need emergency decrypt/read rights under audit and least privilege. Test **emergency break-glass procedures** in authorized environments.

### 21.4. Independence from Region Failures

If the backup repository sits in the same region as the database while the goal is surviving full region loss, maintain copies/retention in another failure domain or an equivalently committed managed service. Three-AZ data replicas in one region do not meet a region-failure DR objective.

### 21.5. Deleted Data and Retention Policies

Anti-ransomware retention can clash with deletion/privacy requirements if unmanaged. Design backup data, key revocation, deletion ledgers, expiration, and restore guards under applicable regulations—never retain data forever assuming "more backups always equals safer."

## 22. MongoDB: Logical Dumps, Oplog, Physical Snapshots, and Sharded Clusters

MongoDB exemplifies **how one product has multiple distinct backup procedures**, depending on standalone, replica set, sharded cluster, or managed service deployments. Never mix guarantees across modes.

### 22.1. `mongodump` Is a Logical Export

Illustrative shell example:

~~~bash
mongodump --uri="mongodb://backup-user@replica-hosts/?replicaSet=orders-rs" --out=/secure/backup/orders
~~~

This shows command shape only—omitting secrets, TLS, output, storage, and policy handling. Never put passwords in command-line history. While data mutates during scans, **an ordinary logical dump does not automatically produce a global consistent snapshot across all namespaces/shards**.

### 22.2. Oplog-Assisted Dump/Replay Where Supported

Some MongoDB Database Tools support `mongodump --oplog` and `mongorestore --oplogReplay` in specific topologies/use cases. The idea is **capturing oplog changes during the dump and replaying them alongside the baseline** per tool support conditions.

~~~text
Start logical dump with supported oplog capture.
Dump documents/collections.
Retain oplog entries covering modifications during dump.
Restore baseline and replay captured oplog.
~~~

Verify **tool versions, replica-set topology, dump scope, oplog window, and restrictions**. Never apply that same recipe to a sharded cluster and claim a global consistent backup.

### 22.3. Oplog Retention

If a dump runs longer than the oplog window and the source rolls over required changes, log continuity is lost. Monitor oplog capacity, write rate, first retained position, and tool errors.

### 22.4. Sharded MongoDB

A sharded cluster has:

- Multiple shards (typically replica sets).
- Config servers and metadata/catalogs.
- `mongos` routers.
- Cross-shard transactions/resharding/balancer behavior.

Dumping each shard independently at different times **does not yield a transactionally consistent cluster-wide state**. You need a snapshot/backup procedure supported by MongoDB or the managed service for **that exact sharded cluster and version**, including metadata and transaction/rebalance semantics.

### 22.5. Physical Snapshots

Filesystem/volume snapshots can work when the storage engine and documented procedure guarantee recovery correctness, especially across journal/data volumes. Never use `cp -r` on a live data directory as a default solution. Account for multi-volume consistency, journaling, snapshot handles, log continuation, and member identities on startup.

### 22.6. MongoDB Atlas/Managed Backups

Managed deployments offer snapshots/PITR with specific windows and restore workflows. Document:

~~~text
Cluster/tier/region supported?
Snapshot frequency and retention?
PITR time granularity and window?
Restore in-place or new cluster?
Index/schema/users/network config included?
Encryption/key permissions?
Sharded transactions and topology behavior?
~~~

Never assume Atlas/managed backups reporting `snapshot complete` means a new Java service automatically connects to the right endpoint and permissions after restore.

### 22.7. Change Streams Are Not Full Backups

Change streams typically lack full historical state prior to subscription, have finite retention, and emit delete payloads differently from updates. Rebuilding from zero requires **initial state + complete change range + schema/delete semantics**, or native backups.

### 22.8. A Recommended Experiment

In a staging replica set:

1. Generate 100,000 synthetic Orders.
2. Run writes/inserts/deletes during a logical backup.
3. Restore per tool-supported procedure to an isolated cluster.
4. Compare state at the documented recoverable boundary, including deletes.
5. Verify backups fail if the oplog window is insufficient.

Never test by comparing the restore against **the current live source** without sharing the same consistent cut; the source keeps mutating after the boundary.

## 23. Cassandra/ScyllaDB: SSTable Snapshots and Commit Logs

In Cassandra/ScyllaDB, persistent data typically lives as SSTables/LSM artifacts; snapshots preserve immutable file generations for safe copying depending on engine/version/tooling.

### 23.1. `nodetool snapshot` Is a Node/Table-Scoped Mechanism

Cassandra example, with proper permissions and environment:

~~~bash
nodetool snapshot -t backup-orders-20261114 orders
~~~

Flag names/syntax depend on version; this illustrates a **keyspace snapshot** on one node. Snapshotting may flush memtables depending on implementation; follow the exact documented procedure.

Crucial: **A single `nodetool snapshot` on one node is not a global, transaction-consistent snapshot of all partitions across all cluster replicas.**

### 23.2. Scope to Define

- Protected keyspaces/tables.
- Nodes holding replicas for each token range.
- Topology/DC/RF/snitch configuration.
- Schema definitions.
- SSTable formats/versions/manifests/checksums.
- Commit-log/CDC/incremental policies.
- Tombstone/TTL/repair semantics.

### 23.3. Incremental Backups and Commit-Log Archiving

Cassandra offers incremental mechanisms tied to SSTable flushes/backups alongside commit logs. **Never assume enabling incremental SSTable backups creates a complete PITR solution.** True point-in-time recovery requires a baseline, log/archive coverage, defined consistency scope, and documented restore procedures.

### 23.4. Repair/Tombstone Retention

When restoring an older replica snapshot while other replicas hold delete tombstones or newer mutations, follow the engine's restore/rebuild/repair protocols. If tombstones were already purged or timestamp/conflict semantics differ, old data can resurrect in some recovery scenarios.

### 23.5. Cluster Topology and Token Ownership

Snapshot artifacts from node N under token ownership T0 cannot be arbitrarily assigned to node M after token ranges rebalance. Track data-range ownership and tooling support for restoring into a new cluster vs. recovering a node.

### 23.6. Multi-Datacenter Snapshots

If DC1 and DC2 replicate asynchronous/concurrent writes, snapshotting each DC separately does not automatically yield **a global causal cut**. Select datacenter/consistency and restore strategies suited to business needs.

### 23.7. ScyllaDB Manager and Vendor Tools

ScyllaDB provides version-specific backup orchestration tools/managers. Choose native supported backup/restore mechanisms and verify snapshot consistency, SSTable retention, and incremental/restore guarantees for your release—never copy Cassandra commands blindly onto every Scylla deployment.

### 23.8. Cassandra Validation Examples

~~~text
Can the restored cluster start with expected schema?
Do RF/DC/rack settings match target topology?
Do token ranges contain expected keys?
Are deletes and TTL semantics preserved?
Are LWT/conditional writes and timestamps safe after restore?
Does anti-entropy/repair converge safely?
~~~

Never run `repair` mechanically on a restored/production cluster before confirming identities and recovery targets.

## 24. Redis: RDB Snapshots, AOF, and Replication Are Not Backups

Redis supports multiple deployment modes; if purely a rebuildable cache, backups may be unnecessary. If it stores durable business state, design persistence/backups differently.

### 24.1. RDB Snapshots

RDB represents a dataset snapshot per Redis persistence mechanics. `BGSAVE` creates snapshots while the primary continues accepting writes, typically using background processes/copy-on-write behavior depending on platform/version.

~~~text
t0 Redis begins background snapshot.
t1 Writes continue.
t2 RDB snapshot file completes.
~~~

An RDB snapshot reflects a point-in-time snapshot state per engine, **not automatically including newer writes after the boundary**. Understand RPO if relying solely on periodic RDBs.

### 24.2. AOF Persistence

Append Only File (AOF) logs commands/mutations per persistence policy. AOF helps recovery stay closer to recent writes, yet durability does not default to "every ACKed command is immediately fsynced durably"; it depends on `appendfsync`, AOF rewrites, and OS failure modes.

### 24.3. RDB + AOF Is Not Arbitrarily Combining Two Files

Modern Redis versions may use **multi-part AOF** with base/incremental artifacts and a manifest. Copying live files without documented backup/atomic rotation methods can produce an incomplete set. Match backup procedures to your Redis version, config, and persistence mode.

### 24.4. Copy-on-Write Memory Overhead

During background saves/rewrites, heavy writes inflate copy-on-write memory usage. Under tight RAM/cgroup limits, a backup job can trigger memory pressure/OOMs. Monitor fork latency, COW size, persistence status, and free RAM.

### 24.5. TTL/Expiration and Cache Semantics

Redis keys carry expirations; backups/restores reapply expiry behavior per timestamps/engine policies. A session already expired at restore time **must not be treated as active** merely because the prior backup still contained the key.

### 24.6. Replication Is Not an Independent Backup

Primary and replicas can all receive `DEL`, business-logic corruption, or bad commands. Redis Cluster/Sentinel failover aids availability within scope, without replacing immutable backups/PITR.

### 24.7. Redis Cluster

Redis Cluster shards keys by hash slots across multiple primaries. An RDB/AOF from one node **does not hold the entire cluster dataset**. Backups need group coverage, slot assignments/cluster identity, and restore procedures across all primaries/shards with consistent time semantics.

### 24.8. When to Discard Caches and Rebuild?

If Redis is purely a derived cache over MongoDB/Cassandra:

~~~text
Restore authoritative NoSQL.
Invalidate old cache namespace/generation.
Rebuild cache lazily or by bounded warm-up.
~~~

Never back up stale caches and load them alongside a source restored to an earlier point, as caches may contain **future values** ahead of the restored source.

## 25. DynamoDB: On-Demand Backups and PITR by Table/Resource

DynamoDB is managed NoSQL; the service provides table-level backup/recovery features under current service conditions. Users do not copy storage files or read host WALs.

### 25.1. On-Demand Table Backups

An on-demand backup produces a recovery artifact per service contract without stopping writes. Check table/index scope, encryption, retention, and the service's restore API.

### 25.2. Point-in-Time Recovery

PITR restores to a point within the **service-supported window** for enabled tables. Retrieve exact time ranges, granularity, regions, restore destinations, and feature limits from documentation for your deployment.

### 25.3. Restores Typically Create New Resources

In many DynamoDB workflows, restoring creates a **new table** instead of overwriting the active table. That aids validation and routing cutover, yet the application must:

- Switch table name/ARN/endpoint configurations.
- Restore/reconcile IAM, streams, TTLs, autoscaling, capacity, tags, and global table membership per feature support.
- Verify indexes and table settings.
- Reconcile outbox/consumer checkpoints.
- Protect clients reading/writing the old table during cutover.

Never assume all operational settings automatically restore alongside item data.

### 25.4. DynamoDB Streams Do Not Replace PITR

Streams retain changes over a finite window depending on stream view type and shard sequencing. They fit event-driven/CDC within limits, **never holding a full historical baseline** or acting as long-term durable backups.

### 25.5. Global Tables Require Regional Scope

When Global Tables replicate across regions, restoring a table in Region A does not automatically recreate conflict history, settings, and routing for the entire Global Table. Plan both region-specific and global table recovery.

### 25.6. TTL and Deletes

DynamoDB TTL deletions execute asynchronously; restores must safeguard business expiration invariants and account for stream record behavior across regions/modes. Never rely on TTL workers as **exact-time deletion** or a backup consistency cut.

### 25.7. Application-Level Consistency

PITR on an Orders table does not automatically synchronize with a Payments table, object storage, or queues. If transactions/invariants span tables or systems, restores need a **coordinated or compensating recovery protocol**.

## 26. Azure Cosmos DB for NoSQL: Continuous/Periodic Backup Modes

Cosmos DB offers managed backup modes/capabilities depending on account configuration, region, and API. Some modes use periodic backups; others provide continuous backup/PITR with distinct constraints.

### 26.1. Explicitly Record Mode and Scope

~~~text
Account API kind and mode
Continuous or periodic backup
Target region
Restore point/window
Containers/databases included
Account-level configuration dependencies
Encryption key and identity dependencies
~~~

Do not assume "Cosmos DB has backups" means every account shares the same recovery granularity or multi-region consistency guarantees.

### 26.2. Transactional Batch Scope

Transactions in Cosmos DB for NoSQL are scoped to a logical partition per product design; that does not automatically create an **atomic cut across all containers/regions** at a user-selected timestamp.

### 26.3. Change Feed Does Not Replace Full Restores

Change feed modes vary in latest versions, deletes, and history. Using a feed to rebuild post-snapshot state requires a baseline, start position, continuation tokens, partition range changes, retention, and delete semantics. Never treat a current-state-only feed mode as a complete audit log.

### 26.4. Restore Into Isolated Resources

After restore, check account/database/container identities, partitions, throughput/RU configs, regional routing, consistency modes, IAM/keys, and app connection strings. Never route production traffic to the target before validating source watermarks/schemas.

## 27. Elasticsearch/OpenSearch: Snapshots Are Not a Single Global Instant Across Shards

Search engines provide native snapshot repository APIs storing index/shard data and metadata per version/feature scope.

### 27.1. Snapshotting While Indexing Continues

The engine can capture snapshots while writes/indexing remain active. Snapshots generally record **a range of progress across shards** per documented API; **never treat them as a cluster-wide transactionally consistent cut at one exact wall-clock instant**.

### 27.2. Index vs. Cluster State

A snapshot may capture selected indices/data streams and optional cluster/feature states depending on API/config. Inventory:

- Index mappings/settings/templates.
- Ingest pipelines.
- Aliases/ILM policies.
- Security/feature states.
- Repository registrations/credentials.
- External application configurations.

Never assume every operational resource is included by default.

### 27.3. Is Search a Read Model or Source of Truth?

If the search index is built from an Order source:

~~~text
Restore authoritative Orders.
Recreate search schema/mapping.
Rebuild index from source / replay CDC.
Validate before alias cutover.
~~~

If the search index holds annotations/business state existing nowhere else, it **must be protected like source data**, not treated as a mere cache.

### 27.4. Post-Restore Index Refresh/Visibility

An index with restored shards may still undergo recovery, rebalancing, or cold caches, elevating search p99. RTO must include search readiness, aliases, routing, and data freshness—not just snapshot restore API completion.

### 27.5. Snapshot Repositories and Version Compatibility

Snapshots enforce format/index compatibility constraints across engine versions. Check the official restore matrix, especially across major versions or between Elasticsearch and OpenSearch.

## 28. Quick Comparison Table of Mechanisms

| System | Typical Backup Unit | Focus While Writes Continue | Supplemental Scope Needed |
| --- | --- | --- | --- |
| MongoDB replica set | Logical dump + oplog where supported, physical/managed snapshots | Oplog capture window, read/write concern | Indexes/schemas/users, oplog, keys |
| MongoDB sharded | Cluster-aware backups | Cross-shard transactions/metadata/resharding | Config servers, shards, recovery cut |
| Cassandra/ScyllaDB | SSTables/node snapshots, managed backups | Multi-node consistency, flush/commit logs | Schemas, token ranges, repair/tombstones |
| Redis | RDB/AOF/versioned artifacts | COW memory, AOF fsync/rewrite, slot coverage | AOF manifests, TTLs, per-shard files |
| DynamoDB | Managed table backups/PITR | Table/region/time restore scope | IAM/settings, streams, global table policies |
| Cosmos DB | Managed backup/restore modes | Account/region/consistency scope | Container configs, keys, change feed |
| Elasticsearch/OpenSearch | Native snapshot repository | Per-shard snapshot timing, index changes | Cluster/index/feature states, aliases |

This is a **conceptual architecture table**, not a substitute for version-specific provider documentation. Choose tooling by **required restore guarantees**, not copy speed alone.

## 29. Designing an Online Backup Architecture for the Order Service

A logical architecture option:

~~~mermaid
flowchart LR
    API["Java Order Service"] --> DB["NoSQL source of truth"]
    DB --> SNAP["Native snapshot / backup agent"]
    DB --> LOG["Engine-supported log archiver"]
    SNAP --> REPO["Protected backup repository"]
    LOG --> REPO
    META["Schema / config / keys references"] --> MAN["Backup manifest"]
    REPO --> MAN
    MAN --> VALID["Isolated restore drill"]
    VALID --> REPORT["Recovery validation report"]
~~~

### 29.1. Roles

**Application**

- Continues writing under the write contract.
- Uses appropriate idempotency and transaction/outbox patterns.
- Monitors p99/throughput/errors while backups run.

**Backup coordinator**

- Requests database-native snapshot boundaries.
- Maintains source log archiving/retention as needed.
- Tracks artifact progress/checksums.
- Publishes complete manifests **after** physical/protocol checks.

**Repository**

- Stores artifacts + metadata durably.
- Protects against accidental deletion/security incidents.
- Provides versioning, retention, and auditing.

**Restore controller**

- Reads immutable manifests.
- Provisions isolated target environments.
- Applies base backups + changes per engine.
- Validates source/target invariants before cutover.

### 29.2. Backup State Machine

~~~mermaid
flowchart TD
    A["REQUESTED"] --> B["ESTABLISHING_BOUNDARY"]
    B --> C["COPYING_BASE"]
    C --> D["ARCHIVING_REQUIRED_CHANGES"]
    D --> E["VERIFYING_ARTIFACTS"]
    E --> F["PUBLISHING_MANIFEST"]
    F --> G["COMPLETE"]
    B --> X["FAILED / RETRYABLE"]
    C --> X
    D --> X
    E --> X
    F --> X
~~~

In some products, archiving must start **before establishing the boundary** or run parallel to snapshotting. This state machine shows coordination milestones rather than overriding source-specific ordering rules. A job must never record `COMPLETE` while log continuity remains unknown.

### 29.3. Separate Restore States

~~~text
RESTORE_REQUESTED
  -> RESOLVING_DEPENDENCIES
  -> COPYING_BASE
  -> APPLYING_HISTORY
  -> ENGINE_RECOVERING
  -> VALIDATING
  -> READY_FOR_CUTOVER
  -> SERVING
~~~

If an artifact or decryption key is missing, **fail closed** at dependency resolution—never boot a target with data gaps and route traffic.

### 29.4. Publishing a Backup vs. Publishing a Recovery Capability

A complete snapshot at L1000 can be a **usable backup** for L1000 even while ongoing log archiving advances toward L2000. Two milestones can be published separately:

~~~text
Base snapshot complete at L1000.
Last continuous log archived through L1800.
Latest verified recoverable target: L1800.
~~~

You do not wait forever for "the live latest log" to have a recovery set, yet you must pinpoint the final target **durably stored and contiguous**.

## 30. Java Example: Checking a Gap-Free Log Chain

The following code models **a sequential log with consecutive integers on one partition**. It is **not a WAL parser for MongoDB/Cassandra/Redis** and does not replace vendor-native recovery validators. It illustrates one rule: to restore from a cut to a target, log segments must **contiguously** cover every required position.

~~~java
import java.util.Comparator;
import java.util.List;

public final class ArchiveCoverage {
    public record Segment(
        long firstInclusive,
        long lastInclusive,
        String artifactId
    ) {
        public Segment {
            if (firstInclusive < 0 || lastInclusive < firstInclusive) {
                throw new IllegalArgumentException("Invalid segment range");
            }
            if (artifactId == null || artifactId.isBlank()) {
                throw new IllegalArgumentException("Missing artifact ID");
            }
        }
    }

    public static void assertContiguous(
        long snapshotCut,
        long target,
        List<Segment> segments
    ) {
        if (snapshotCut < 0 || target < snapshotCut) {
            throw new IllegalArgumentException("Invalid restore positions");
        }
        if (target == snapshotCut) {
            return; // No post-snapshot changes needed.
        }
        if (snapshotCut == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid snapshot position");
        }

        long nextRequired = snapshotCut + 1L;
        var ordered = segments.stream()
            .sorted(Comparator.comparingLong(Segment::firstInclusive))
            .toList();

        for (Segment segment : ordered) {
            if (segment.lastInclusive() < nextRequired) {
                continue; // Segment wholly before required position.
            }
            if (segment.firstInclusive() > nextRequired) {
                throw new IllegalStateException(
                    "Missing source positions starting at "
                    + nextRequired
                    + " before artifact "
                    + segment.artifactId()
                );
            }
            // The current segment covers nextRequired.
            if (segment.lastInclusive() >= target) {
                return;
            }
            nextRequired = segment.lastInclusive() + 1L;
        }
        throw new IllegalStateException(
            "Archive does not reach target position " + target
            + "; next required: " + nextRequired
        );
    }
}
~~~

### 30.1. Usage

~~~java
var ok = List.of(
    new ArchiveCoverage.Segment(1001, 1200, "seg-1"),
    new ArchiveCoverage.Segment(1201, 1500, "seg-2"),
    new ArchiveCoverage.Segment(1501, 1800, "seg-3")
);

ArchiveCoverage.assertContiguous(1000, 1750, ok); // Covered.

var broken = List.of(
    new ArchiveCoverage.Segment(1001, 1200, "seg-1"),
    new ArchiveCoverage.Segment(1301, 1800, "seg-3")
);

ArchiveCoverage.assertContiguous(1000, 1750, broken);
// Throws: missing range starting at 1201.
~~~

### 30.2. Limitations of the Integer Model

Real logs can feature:

- Opaque positions, terms, and epochs.
- Non-consecutive IDs.
- Transaction records and abort markers.
- Multiple partitions/shards.
- Compacted histories.
- Cross-shard ordering dependencies.
- Checksums and segment generations.

**Never cast real source positions to `long` and subtract them if the engine lacks total-order semantics.** A production coverage oracle must be backed by supported database/connector APIs or formal proofs over the source stream.

### 30.3. Checksums Are Not Validated in This Example

This code checks metadata ranges only—it **never opens artifacts** to verify bytes/checksums. A user-entered `Segment(1001,1200)` does not prove the file actually holds 200 records. Before publishing a manifest, verify object receipt, checksums, source identity, and recovery-tool compatibility.

## 31. Java Example: Verifying Backup File Integrity

After uploading a backup artifact, you can compute a byte digest and compare against the manifest. This is **storage integrity checking**, not lesson Content QA or state consistency verification.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class BackupDigest {
    public static String sha256(Path file) throws IOException {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }

        try (InputStream source = Files.newInputStream(file);
             DigestInputStream in =
                 new DigestInputStream(source, digest)) {
            byte[] buffer = new byte[1024 * 1024];
            while (in.read(buffer) != -1) {
                // DigestInputStream feeds bytes to the digest.
            }
        }
        return HexFormat.of().formatHex(digest.digest());
    }
}
~~~

### 31.1. Upload Integrity vs. Remote Durability

Hashing a local file before sending it to object storage only confirms **local source bytes**. Verifying the remote copy requires:

- Upload outcome/ETag/checksum semantics matching the provider.
- Object version/length.
- Repository readback or provider checksum validation.
- Storage retention/access controls.
- Manifest referencing only the durably committed object version.

Never assume an HTTP 200 upload response carries identical durability semantics across every storage service without checking its contract.

### 31.2. Checksums Do Not Replace Restore Drills

A backup file with a matching SHA-256 can still lack `config server` metadata, a WAL segment, KMS access, or an index definition. **Only restoring into a real environment and checking invariants yields end-to-end proof.**

## 32. Java Example: Domain Metadata for Restore Reconciliation

An Order record can carry version/generation and an idempotency key:

~~~java
public record RestorableOrder(
    String tenantId,
    String orderId,
    long generation,
    long version,
    String status,
    String invoiceObjectVersion
) {}

public record RecoveryObservation(
    String keyHash,
    long expectedGeneration,
    long expectedVersion,
    long observedGeneration,
    long observedVersion,
    boolean objectReferenceResolvable
) {}
~~~

### 32.1. Do Not Compare by `updatedAt` Alone

A restored record with `updatedAt=10:30` does not guarantee it holds the right committed write. Client clock skew, mutable timestamps, or stale projections can mislead. Compare **source-authoritative versions/generations, checksums/payload projections, and commit cuts** where available.

### 32.2. Not All Records Need the Same "Last Time"

For a snapshot at 10:00, an Order last updated last year is still accurate if that was its latest committed state **before 10:00**. Never require `updatedAt >= snapshotAt` for every record.

### 32.3. Deletes Must Be Verified

An Order deleted before the recovery target **must be absent or tombstoned** per policy. Comparing only record counts can miss one missed delete paired with one spurious insert leaving totals unchanged.

### 32.4. Checking Business Invariants

Example:

~~~text
For each PAID order:
  matching payment ledger entry exists.

For each captured payment:
  unique idempotency key exists.

For each invoice object reference:
  exact object version is retrievable.

For each outbox event:
  event identity and source aggregate version are consistent.
~~~

If source backups cut mid-way through distributed workflows, invariants may require **reconciliation** rather than mechanically asserting immediately post-restore.

## 33. Safe Restore Workflow When Backups Were Taken During Writes

### 33.1. Phase 1 — Choose Recovery Target

Determine:

- When the incident occurred.
- When suspected corruption began.
- A valid recovery target **prior to corruption** or closest per RPO.
- Available baseline/log chains/regions.
- Business impact of dropping post-target mutations.
- Cases where **external operations already executed after the target**.

If an accidental delete happened at 11:15, choosing PITR 11:14 rescues data, yet transactions from 11:14–11:30 need separate handling—never pretend they did not happen in the outside world.

### 33.2. Phase 2 — Isolate Target

~~~text
Create isolated restore cluster/account.
Disable outgoing payment/email/webhook side effects.
Block production writes until authority decisions are made.
Do not reuse source cluster/member identity blindly.
Set secure credentials and encryption key access.
~~~

This prevents restored outboxes/consumers from re-publishing events and causing double charges/emails.

### 33.3. Phase 3 — Verify Dependencies

- Manifest complete, signed/authorized if required.
- Full/incremental/log artifacts complete.
- Checksums/lengths/object versions valid.
- Engine/version/format supported.
- KMS keys/permissions valid.
- Schema/config/application versions runnable.
- Required object-storage versions still present.

If any mandatory dependency is missing, **halt before cutover**—never partially recover and mark `READY`.

### 33.4. Phase 4 — Restore Base + Replay History

Per documented engine procedure:

~~~text
Restore base snapshot at cut L0.
Recover engine internal files/transactions.
Replay or apply changes through target Lt.
Ensure correct commit/abort and delete semantics.
Rebuild or verify indexes if required.
Do not replay effects beyond Lt unless policy says so.
~~~

These operations are **not equivalent** to writing a custom JSON-reading `upsert` loop when the source has distributed transactions, timestamp conflicts, or complex storage metadata.

### 33.5. Phase 5 — Reset/Reconcile Dependent Systems

- Caches: invalidate or rotate versions/epochs.
- Search/read models: rebuild or rewind/position-align.
- CDC/outbox: determine start positions and replay idempotently.
- Message brokers: never use stale consumer offsets to skip events.
- Object storage: reconcile referenced object versions.
- External systems: reconcile payments/reservations/shipments.
- Auth/user/session stores: apply session invalidation policies.

### 33.6. Phase 6 — Validation

Run a suite of assertions:

~~~text
Database is readable and accepts permitted test writes.
Expected namespaces/schema/indexes exist.
Counts and checksums match a consistent comparison scope.
Critical sample keys have correct versions and values.
Deletes and TTL are respected.
Cross-entity business invariants checked/reconciled.
Object references resolve to expected versions.
Application smoke tests pass without real side effects.
~~~

### 33.7. Phase 7 — Cutover

Route traffic only when:

1. Recovery authority is established.
2. Old systems/forks are fenced or blocked from conflicting writes.
3. Client endpoints/DNS/secrets switch under control.
4. Read model/cache policies match the restored source.
5. Any RPO/data gap is accepted/communicated if applicable.
6. Rollback plans and monitoring are ready.

### 33.8. Phase 8 — Post-Recovery Monitoring

- Read/write p50/p95/p99.
- Business operation success/error rates.
- Unexpected duplicate events/charges.
- CDC backlogs.
- Cache/search freshness.
- Replication health and storage capacity.
- New backup generation from the recovered authority.

A restore succeeding when the database boots while gateways still hit old endpoints **has not met end-to-end RTO**.

## 34. Partial Restores and "Restoring Only One Customer"

Scenario: Tenant A needs Orders restored to 10:00 while Tenant B must not be rolled back.

### 34.1. Full-Cluster PITR Does Not Automatically Fit

Restoring the whole cluster to 10:00 makes Tenant B lose writes after 10:00. A safer path is usually:

~~~text
Restore snapshot to isolated temporary cluster.
Extract tenant A data under consistent scope.
Compare tenant A current and historical versions.
Apply a domain-aware repair plan to live source.
Use version/idempotency guards and audit every mutation.
~~~

### 34.2. Reference Challenges

Tenant A records may reference:

- Shared catalog/product IDs.
- Payment ledgers.
- External invoice objects.
- Global unique indexes.
- Cross-tenant aggregate caches.

Never just copy a JSON document and declare domain state recovered.

### 34.3. Do Not Overwrite Valid Newer Writes

If live Tenant A has Order v15 while backup holds v12, blind upserts wipe updates v13–v15. **Compare versions, select fields/history, and get business approval** for each correction type.

### 34.4. GDPR/Privacy Deletions and Tenant Restores

If data was deleted per a valid request after the backup, older restores must apply the matching deletion ledger/policy before serving data. Backup retention and data-deletion compliance are integral to restores.

## 35. Case Study A — Backup Completes Yet Misses Mutations During Scan

**Scenario:** A team writes a custom Java scanner that scans 10 million documents and ships JSON to object storage.

~~~text
10:00 Start Scan.
10:03 Scan O101 version 2.
10:05 User updates O101 to version 3.
10:30 Finish Scan.
10:31 Subscribe to Change Stream using LATEST.
11:00 Source fails.
~~~

### 35.1. What Was Missed?

The backup holds O101 v2; the stream starts after the v3 update, missing that event. Without a native snapshot boundary or a capture-before-scan connector protocol, **O101 v3 falls into the gap**.

### 35.2. Why Doesn't Total Record Count Catch It?

An `UPDATE` does not change record count. A backup holding all 10 million JSON documents still contains wrong content.

### 35.3. How to Fix

Choose database-native consistent snapshots/PITR or:

1. Start change capture from a supported source position before scanning.
2. Spool changes durably without exhausting retention.
3. Scan chunks with valid version/collision semantics.
4. Apply changes/deletes and checkpoint against target apply.
5. Prove zero gaps before publishing the backup.

### 35.4. Acceptance Evidence

Inject synthetic writes during a scan, restore, and verify O101 v3 is present at the target. Run fault injection at scan boundaries, source positions, and checkpoints.

## 36. Case Study B — Physical Backup Has All Files Yet Fails to Start

**Scenario:** SSTable data files reside on volume A; WAL/commit logs reside on volume B. The backup job snapshots volume A first and volume B several minutes later without multi-volume coordination.

~~~text
t0: Snapshot data volume A.
t1: Source commits transactions and rotates logs.
t2: Snapshot log volume B.
~~~

### 36.1. Why Can It Fail?

The two snapshots belong to **two different crash instants**. Data files and WAL in the restored set may violate engine recovery invariants—missing a log segment needed by data files, or pointing to missing file generations.

### 36.2. How to Fix

Use an **engine-supported multi-volume/online backup procedure**, atomic snapshot groups where storage supports them, or proper quiesce/checkpoint steps to build the recovery set. Follow exact product recovery semantics—never "fix" it by nudging snapshot timings closer together at random.

### 36.3. Required Evidence

Restore engine boots cleanly, log recovery completes cleanly, checksums/version mappings match, and business records/transactions show valid states at the advertised boundary.

## 37. Case Study C — Snapshotting a Lagging Follower

**Scenario:** Primary committed up to L2000; follower backup source has only applied to L1800. Backup finishes at 12:00 and the team reports "recoverable to 12:00."

### 37.1. What Is Wrong?

`backupFinishedAt=12:00` does not mean the backup reflects writes through 12:00. Snapshotting the follower at L1800 limits the **advertised recoverable cut** to L1800 unless log archives/recovery tools supply the rest.

### 37.2. Signals to Measure

- Primary committed/majority positions.
- Follower applied/durable positions.
- Backup source read concern/eligibility.
- Snapshot cut.
- Archived log tail through target.

### 37.3. How to Handle

Use supported backup source selection/cut protocols, select a healthy caught-up follower, or combine logs as allowed by the engine. If the follower is ineligible, the backup must report an **older recovery point**, never label it latest.

## 38. Case Study D — Deleting Data Then Restoring Resurrects It

~~~text
Backup snapshot at 10:00: user profile U1 exists.
10:05: privacy deletion request completes.
11:00: database corrupts.
11:10: restore snapshot from 10:00.
~~~

Simply restoring the old snapshot and opening public APIs can bring U1 back. You need:

- Protected deletion/tombstone history.
- Privacy deletion workflows/ledgers.
- Proper restore target selection.
- Post-restore deletion reconciliation before serving.
- Audits/approvals per legal/retention policies.

**Never trade away valid data-deletion compliance merely to shave RTO.**

## 39. Case Study E — Redis Backup OOMs the Primary

**Scenario:** Redis primary has high memory utilization and uses background snapshots; heavy active writes inflate copy-on-write overhead.

~~~text
Before backup:
  Resident memory near configured/container limit.

During background persistence:
  Write churn increases COW footprint.
  Memory pressure rises.
  Primary process is terminated.
~~~

### 39.1. Why Does a "Read-Only Backup" Still Crash?

Persistence can fork/copy-on-write and add memory pressure depending on implementation/version. Budget headroom, monitor, and test under **write churn**, not just static key volume.

### 39.2. Mitigations

Pace writes/persistence timing if suitable, add memory headroom, back up via supported replica/snapshot modes, avoid collisions with AOF rewrites, and verify failover/RPO. Never disable persistence/durability arbitrarily.

## 40. Case Study F — Incremental Chain Missing One Segment

~~~text
Full F1 at L1000.
I1 covers L1001..L1200.
I2 should cover L1201..L1500 but upload failed.
I3 covers L1501..L1800.

Manifest incorrectly says recoverableThrough=L1800.
~~~

### 40.1. Consequence

You cannot claim clean recovery to L1800 because mutations L1201..L1500 have no source. Checksums on F1/I1/I3 may all pass while recovery **remains broken**.

### 40.2. How to Fix

- Publish manifests only after an archive coverage verifier passes.
- Detect gaps via source positions/segment identities.
- Alert on log archive durability backlogs.
- Never silently skip a missing segment.
- Pick a valid later full snapshot or alternate archive when needed.

## 41. Case Study G — Database Restores Cleanly, Attachments Are Gone

~~~text
NoSQL restored Order O900.
Order references invoice object version V12.
Object storage retention deleted V12.
Public API GET /orders/O900/invoice fails.
~~~

### 41.1. Root Cause

Recovery scope covered only NoSQL documents, **excluding external object versions**. A DB backup alone does not prove the full business entity recovered.

### 41.2. Solution

Inventory object references/versions, align bucket retention with backup windows, maintain an object catalog, and verify link integrity in restore drills. If an object version is gone, declare partial recovery and run business repair procedures.

## 42. Case Study H — Outbox Restored Into the Past

**Scenario:** Source database restores to L1000 while broker consumer/checkpoints sit at L1500.

~~~text
Restored DB outbox contains E1..E100.
Broker already contains E1..E150.
Downstream consumer checkpoint = E150.
~~~

### 42.1. Two Opposing Risks

- If the app republishes E1..E100, downstream may double-process.
- If connectors resume from checkpoint E150, mutations needing regeneration after restore may be skipped depending on recovery plan.

### 42.2. What Must Be Done?

Establish a **recovery epoch**, identify source-of-truth event history, and coordinate idempotency keys/dedup/inboxes with connector offsets. If the old broker holds events past the recovery target, execute business reconciliation/compensation before resuming. Never just reset all consumer offsets to earliest and hope for the best.

## 43. Case Study I — KMS Key Is Gone

~~~text
Backup artifacts in remote object storage: intact.
SHA-256 checksums: pass.
Encryption key K1: revoked/deleted.
Restore environment: cannot decrypt.
~~~

A backup with complete bytes and passing checksums remains **unrestorable**. Maintain key lifecycle/rotation policies, key retention matching backup retention, cross-region decrypt permissions, and emergency recovery drills.

Never dump plaintext keys into logs or worksheets for "easier restores"; that creates a security vulnerability.

## 44. Case Study J — Complete Backup Yet RTO Breaches Target

~~~text
Full backup copy/download: 2 hours
Incremental chain replay: 4 hours
Index rebuild: 3 hours
External object verification: 1 hour
App validation/cutover: 1 hour
Total serial critical path: ~11 hours
Business RTO: 2 hours
~~~

The backup may be **recoverable** yet miss RTO. Mitigations include:

- Shorter incremental chains/newer full baselines.
- Pre-provisioned standbys.
- Parallel per-shard restores where supported by tooling.
- Precomputed object inventories.
- Warm standby/read-model rebuild strategies.
- Faster storage/networking/provisioning.

RTO must be measured in a **full restore drill**, not extrapolated from upload duration.

## 45. Case Study K — Backed Up Before Schema Change, Restored with New App Version

**Scenario:** Backup stores schema v4; the app has deployed v7 containing only the v7 serializer.

~~~text
Restored DB:
  Orders use amount decimal in schema v4.

New Java service:
  Expects amountMinorUnits long in schema v7.
~~~

Booting the new app immediately causes misreads, monetary errors, or crashes. You need:

- Schema bundles and migration versions in the manifest.
- Compatible app releases or controlled forward migrations.
- Reconciliation/checksums in business units.
- Rollouts/cutovers gated on smoke tests.

Never treat "database port is open" as proof the application recovered.

## 46. Case Study L — Two Regions, Two Snapshots Without a Shared Business Cut

Region A accepts orders; Region B manages payment events. Two managed backup jobs run near 10:00.

~~~text
Region A backup boundary: before Order E42 committed.
Region B backup boundary: after Payment E42 committed.
~~~

Close timestamps do not prove consistency across a **distributed workflow**. Use idempotent reconciliation/ledgers/event identities or a supported coordinated snapshot protocol. When a global cut is impossible, document the **recovery consistency model** and runbook for repairing business state post-restore.

## 47. Case Study M — Deleting Base Backups While Keeping Incrementals

A retention script deletes full baseline F1 because it is "over 30 days old," while incrementals I2/I3 still depend on F1.

**Result:** Incremental files exist yet cannot restore. Fix retention using a **dependency graph of complete recovery sets**, with dry-runs, reference counting, and verified alternate baselines prior to deletion.

## 48. Case Study N — Backups Fill the Log Disk

An online snapshot runs for 14 hours; the source must hold many log segments while the archive process hits network throttling. The WAL volume fills and writes stall.

You need:

- Forecasts of peak log production and retention.
- An independent durable archiving pipeline.
- Disk free/headroom alarms.
- Bounded snapshot durations/rates.
- Abort/restart/rebaseline procedures if coverage cannot hold.

**Backups must never unexpectedly take down the source** just to preserve an overdue snapshot.

## 49. Controlled Fault-Injection Plan

Run experiments only in **staging/lab or authorized environments** using synthetic data—never run destructive backup tests arbitrarily in production.

| Scenario | Injected Fault | Outcome to Verify |
| --- | --- | --- |
| Writes during scan | INSERT/UPDATE/DELETE between chunks | Zero gaps, right recoverable cut |
| Late snapshot row | CDC delete applies before stale snapshot row | No resurrection |
| Scanner crash | Crash after target copy before checkpoint | Safe retry |
| Archiver crash | Crash after upload before manifest | Never publish false complete |
| Missing log segment | Delete one archived segment in lab | Restore blocked |
| Oplog retention expired | Hold connector past retention | Gap detected |
| Failover mid-backup | Leader/term changes | Source identity/positions handled |
| Schema migration | Change data format mid-scan | Metadata/version handling |
| Resharding | Move keys across shards | No missing/duplicate keys per protocol |
| TTL expiration | Record expires inside backup | Right restore policy |
| Delete/tombstone | Delete after snapshot cut | Delete replayed |
| Cross-shard transaction | Commits while snapshot runs | No half-transactions per guarantee |
| KMS unavailable | Disable decrypt permission in lab | Recovery fails closed |
| Missing object version | Delete referenced version in test | Referential check fails |
| Incremental chain gap | Drop I2 | Validation fails |
| Storage corruption | Corrupt test artifact | Checksum fails |
| Resource stress | Spike I/O/GC/compaction during backup | Live SLO and retention remain safe |
| Consumer checkpoint ahead | Restore old DB, keep newer broker offset | Reconciled cleanly |
| App schema mismatch | Restore v4 with Java v7 | Migration/compatibility gate catches it |
| Region outage | Drop source region in lab | RPO/RTO/backup availability verified |

### 49.1. Must Every Test Run on the Same Engine Internals?

No. Managed NoSQL services may restrict WAL access or killing replicas; substitute **provider-supported failure simulations/restore drills** and verify outcomes at the service layer. Base tests on the failure model and controllable APIs.

### 49.2. Every Test Needs Evidenced Results

A record:

~~~yaml
testId: "hot-backup-delete-race"
sourceEngineMode: "recorded"
backupId: "test-backup-01"
injectedEvent:
  type: "DELETE"
  key: "synthetic-O102"
  version: 10
expected:
  atRecoveryCut: "ABSENT"
observed:
  result: "ABSENT"
  checksum: "recorded"
status: "PASS"
~~~

Use synthetic data only and log sources/protocols; never declare a pass if a restore was not actually executed to the target cut.

## 50. Runbook: Handling a Source Failure While Backups Are Running

### Step 1 — Protect Current Data

Identify the authoritative source, log retention, replicas, commit positions, and ACKed writes. Avoid killing or pruning log archives still needed for recovery.

### Step 2 — Identify the Latest Complete Backup Set

Inspect immutable manifests, source identities, snapshots, archived log high-water marks, checksums/keys, and retention. **Never pick the newest backup merely because its timestamp filename is largest.**

### Step 3 — Choose the Recovery Target

If corruption began at L1800, restore prior to L1800; if infrastructure failed with clean data, pick the closest point per RPO. Record business decisions on data loss and external side effects.

### Step 4 — Prepare an Isolated Target

Provision environment/region/credentials, block production side effects, and verify keys and restore destinations. Never "restore directly" over a healthy source without approved change control.

### Step 5 — Restore per Vendor Procedure

Base + logs/chains, preserving transaction/delete/schema semantics. If an artifact is missing, stop and investigate alternative complete recovery sets.

### Step 6 — Reconcile Across Systems

Reconcile Orders/Payments/Outbox/Objects/Indexes/Caches/CDC positions, idempotency, and privacy deletes. Resolve unknown write outcomes before allowing payment/notification workflows to resume.

### Step 7 — Cutover and Observe

Fence the old authority, route clients, run read/write load smoke tests, alert on version mismatches/duplicates/latency, and establish a fresh backup generation from the recovered authority.

### Step 8 — Postmortem

Record actual RPO/RTO, last recoverable cut, missing changes, user impact, root causes, coverage gaps, missing tests, and required process fixes.

## 51. Practical Exercises

### Exercise 1 — Live Copy Is Not an Online Backup

An engineer runs `cp -r /var/lib/database /backup` while the database actively writes across multiple files.

1. Which types of state may be inconsistent?
2. Why does an exit code of 0 not prove restorability?
3. When can a filesystem snapshot be valid?
4. What must be known about journals/WALs, multi-volume layouts, and the engine?

### Exercise 2 — 30-Minute Scanning Backup

~~~text
10:00 Start ordinary paginated Scan.
10:10 Read O100 version 1.
10:20 UPDATE O100 -> version 2 commits.
10:30 Finish scan.
10:31 Subscribe CDC from LATEST.
~~~

1. Which version of O100 may appear in the backup?
2. Is mutation v2 guaranteed to appear in CDC?
3. What type of gap is this?
4. Propose a protocol with a no-miss proof.

### Exercise 3 — Snapshot Cut and Logs

Snapshot at L1000; archive holds all logs L1001...L1800.

1. What is needed to restore to L1500?
2. Does L1000 need replaying if the snapshot already includes L1000?
3. If replay is inclusive at L1000, what must be handled?
4. If the backup archive reaches only L1800 while the source reached L2000, what is the last recoverable point?

### Exercise 4 — Calculating Log Capacity

Source produces an average of 20 MiB/s of commit logs; snapshot lasts six hours.

1. Estimate six-hour log bytes in GiB.
2. If the archive spool is 100 GiB, is it enough without draining over six hours?
3. With a 4x write burst, what safety factor is needed?
4. Why does retention also depend on log segment overhead/compaction?

### Exercise 5 — Full + Incremental

~~~text
F1 at L1000
I1 L1001..L1200
I2 L1201..L1500  (missing)
I3 L1501..L1800
~~~

1. Can you cleanly restore to L1700?
2. Can I3 be applied directly onto F1?
3. What valid options exist when I2 is missing?
4. How must retention cleanup use a dependency graph?

### Exercise 6 — Delete Race

~~~text
Scanner buffers O101 v10.
Source commits DELETE O101 v11.
CDC target applies DELETE v11.
Scanner later writes O101 v10.
~~~

1. If the target uses blind upserts, what happens?
2. Where are version/tombstone guards needed?
3. With an engine-supported physical snapshot, how does this differ from a custom scan?
4. If the key is recreated with a new generation, what must the comparator know?

### Exercise 7 — TTL

A 09:00 backup holds Session S1 expiring at 12:00, restored at 15:00.

1. Should S1 be treated as active or expired under business policy?
2. How must TTL metadata be restored?
3. What is the difference between logical expiration checks and physical TTL cleanup?
4. Why can comparing row counts right after restore against the backup mislead?

### Exercise 8 — Multi-Volume Snapshots

A database stores data files on V1 and WAL on V2. V1 is snapshotted at 10:00, V2 at 10:05.

1. Why is this unlikely to represent a single crash instant?
2. Under what conditions can the engine recover safely?
3. Can you manually combine two volume backups by timestamp?
4. What should be tested during a restore drill?

### Exercise 9 — Cross-Shard Transactions

Transaction T1 updates Order and Payment across two shards. Shard A backs up before T1 commits; shard B after T1 commits.

1. Which invariants can break?
2. What must a distributed snapshot/transaction recovery protocol protect?
3. Without a global cut, how are event ledgers/reconciliation used?
4. Why are close wall-clock timestamps insufficient?

### Exercise 10 — Schema Migration Mid-Backup

Order schema changes `priceDecimal` to `priceMinorUnits` during a dump.

1. Which schema versions does the backup need?
2. If the export holds both v1 and v2 documents, what must the restore/migration pipeline do?
3. If the app retains only a v2 reader, what preparation is needed?
4. Should unsupported fields be silently dropped?

### Exercise 11 — External Invoice Blob

Order O900 in the DB references `invoiceObjectVersion=V12`. The DB backup holds O900, yet object storage retains only V11.

1. Has the system fully recovered?
2. Why is keeping just the object key insufficient?
3. How do you synchronize retention between DB snapshots and object versions?
4. What must validation reconcile?

### Exercise 12 — Outbox and Consumer Checkpoints

Database restores to source position L1000; message broker consumer checkpoint sits at L1400.

1. What event-loss or duplication risks exist?
2. When must consumer progress be reset/reconciled?
3. Why are event identities/idempotency vital?
4. Should restored workers connect directly to the live payment provider immediately?

### Exercise 13 — KMS

A 10 TiB backup encrypted with K1 is stored in Region B. One year later, K1 is destroyed during key rotation.

1. Can the backup still be restored while its bytes remain intact?
2. Which key references/regions and permissions should be recorded?
3. How do you verify cross-region decryption in a restore drill?
4. Why should plaintext K1 never be placed in the manifest?

### Exercise 14 — Backing Up from a Follower

Primary position is L2000; follower applied L1800. Follower backup finishes at 12:00.

1. Can you advertise recovery point 12:00/latest?
2. What conditions allow catching up from L1800 to L2000?
3. If the follower is a read-only backup source, what can cause it to lag?
4. Which metrics should be reported?

### Exercise 15 — MongoDB

A team runs `mongodump` with an ordinary scan on an active sharded cluster, then expects to restore to "exactly 10:00" across all shards.

1. Why is this expectation unproven?
2. When can an oplog-assisted dump be useful?
3. Why shouldn't it be applied arbitrarily to a sharded cluster?
4. Which config server/transaction/resharding metadata must be inspected?

### Exercise 16 — Cassandra/ScyllaDB

A team runs a snapshot on one Cassandra node and copies SSTables to restore the whole cluster.

1. Does one node's snapshot hold all token ranges?
2. Are schema/keyspace definitions required?
3. How do commit logs/incrementals and repair/tombstone semantics affect outcomes?
4. What happens if topology has rebalanced?

### Exercise 17 — Redis

Redis holds critical state; hourly RDB snapshots run without archiving AOF/changelogs.

1. What can RPO be in a failure window?
2. How does RDB background snapshotting under write churn affect RAM?
3. In a Redis Cluster with three primaries, is one RDB enough?
4. When should you rebuild Redis caches from the NoSQL source instead of restoring cache?

### Exercise 18 — DynamoDB PITR

Orders reside in one DynamoDB table; Payments in another table; invoices in object storage.

1. Does PITR on the Orders table create a global business cut?
2. Restoring to a new table requires what application cutover changes?
3. Can Streams replace long-term PITR?
4. What must be verified across TTLs, permissions, GSIs, and global tables?

### Exercise 19 — Cosmos DB

A Cosmos DB account uses continuous backup mode; the app has multi-region reads/writes and external Kafka consumers.

1. What restore mode/window/region scope must be verified?
2. Do session tokens and consistency settings affect read paths after restore?
3. Do Kafka offsets rewind automatically alongside the database?
4. Which invariants need reconciliation?

### Exercise 20 — Search Snapshots

A team snapshots a continuously indexing OpenSearch index and treats the snapshot as exact 10:00 state across all shards.

1. Why might this assumption be false?
2. Can the search index be rebuilt from the authoritative Order source?
3. If not rebuildable, what backup scope is required?
4. How are features/index mappings/aliases/version compatibility verified?

### Exercise 21 — RPO

~~~text
Latest full snapshot:  01:00
Latest complete log:   10:55
Incident:              11:02
Business RPO target:   <= 5 minutes
~~~

1. Based on the given assumptions, what is the gap between the incident and the latest recoverable cut?
2. Is target RPO met if no other log source exists?
3. Why does the 01:00 full backup not necessarily dictate RPO?
4. Which alert metrics detect this ahead of time?

### Exercise 22 — RTO

~~~text
Provision restore resources:  20 min
Download/decrypt baseline:    45 min
Replay log:                  100 min
Rebuild indexes:             60 min
Validate/cutover:            25 min
~~~

1. Total duration if steps run sequentially?
2. Is a 3-hour RTO met?
3. Which steps can be optimized/parallelized within tooling limits?
4. Why is relying on backup upload time wrong?

### Exercise 23 — Java Log Coverage

Given:

~~~text
Snapshot cut: L500
Target:       L900
Segments:
  S1 [501, 600]
  S2 [601, 750]
  S3 [752, 950]
~~~

1. What should the Java coverage checker report?
2. What is the missing position?
3. If S3 changes to `[751,950]`, is there still a gap?
4. Why is contiguous range metadata insufficient to prove valid file bytes?

### Exercise 24 — Restore with Matching Checksums

Restore completes and every file's SHA-256 matches. Yet the Java API cannot open the collection due to a missing schema validator and KMS permission.

1. Should the restore be marked successful?
2. What did the checksum prove?
3. Which metadata/dependencies were missing?
4. Which smoke tests should run?

### Exercise 25 — Recovery Epoch and Cache

Database restores to Order v18, while Redis cache/search still holds Order v22 from before the disaster.

1. Is this replication lag or a **recovery epoch mismatch**?
2. How do you prevent the API from returning "future data" relative to the restored authority?
3. How can a shadow index/rebuild be executed?
4. How must user sessions carrying `minVersion=22` be reconciled?

### Exercise 26 — Retention Dependencies

Full F1 was created on day 1; incrementals on days 2–15 depend on F1. A retention script deletes every file over 10 days old.

1. On day 15, can the remaining incrementals restore?
2. How must the dependency graph be computed?
3. When is it safe to delete F1?
4. Why is test-restoring from the newest complete manifest necessary?

### Exercise 27 — Backup Overloading Production

While a backup runs:

~~~text
CPU +10%
Storage read IOPS +500%
WAL free space: 70 GiB -> 5 GiB
Write p99: 100ms -> 900ms
~~~

1. Distinguish storage pressure from CPU load.
2. What is the risk if WAL free space keeps shrinking?
3. Should backup scan concurrency be increased?
4. Design a throttle/abort/retry/checkpoint policy.

### Exercise 28 — Partial Single-Tenant Restore

Tenant A wants data restored to yesterday while Tenant B requires today's data.

1. Why can in-place cluster PITR harm Tenant B?
2. What is the isolated restore -> extract -> guarded repair plan?
3. Which shared references/global uniqueness checks apply?
4. How do you preserve valid newer writes for Tenant A?

### Exercise 29 — Capstone Exercise: Designing Backups for a Sales Campaign

~~~text
Database: 200 million Orders over 12 shards
Write rate: 8,000 mutations/s
Backup duration: 6 hours
WAL production peak: 120 MiB/s
Source oplog/log retention: 3 hours at typical rate
RPO target: 5 minutes
RTO target: 3 hours
External invoice objects: 100 TB
Cross-shard transactions and outbox enabled
~~~

Propose:

1. Backup method supporting an online consistent cut.
2. Log archiving policy outlasting snapshot duration.
3. Spool/retention capacity with peak load and safety margin.
4. Cross-shard transaction/metadata coverage.
5. Object version retention and manifest.
6. Encryption key availability/cross-region DR.
7. Incremental/full schedule meeting RTO.
8. End-to-end restore drill and sampling/verification.
9. Degraded-mode p99 guardrails.
10. Plan for handling a log chain gap.

### Exercise 30 — Critiquing a Backup Proposal

A proposal reads:

> "Every day at 01:00 run a `cp` script on the data directory while the app runs. Back up to the same server. Checking the file count is enough. Then delete the WAL to save disk. Save only the Orders collection, since Payments are out of scope. No indexes/schemas/keys needed because the app has them. Keep the Redis cache untouched during restore. To recover, copy files back and start a new Java service."

Identify **at least ten risks or unproven assumptions** and rewrite it into a plan with backup boundaries, log coverage, external dependencies, security, RPO/RTO, and restore drills.

## 52. Solution Hints for Selected Exercises

### 52.1. Exercise 2 — Scan Then Subscribe Creates a Gap

The backup may hold O100 v1; because CDC subscribes from `LATEST` after v2 commits, the v2 event may **never be replayed**. Use a database-native snapshot + log position or a complete capture-before-scan/merge protocol with tombstone/version ordering and continuous source log coverage.

### 52.2. Exercise 3 — Boundary L1000

Restoring to L1500 requires snapshot L1000 plus change history **after L1000 through L1500**. If the restore API accepts L1000 inclusively, handle overlap per engine; never blindly reapply deltas already inside the snapshot. If logs exist only up to L1800 with no other source, the **latest supported recovery target is L1800** under the verified scope/chain, regardless of the source currently sitting at L2000.

### 52.3. Exercise 4 — Log Storage

Over six hours:

\[
20\ \mathrm{MiB/s}\times6\times3600
=432\,000\ \mathrm{MiB}
\]

\[
432\,000/1024=421.875\ \mathrm{GiB}
\]

A 100 GiB spool is insufficient **without consumer/archive draining** over the six hours at steady rate. Under a 4x peak, raw six-hour log volume can climb to **1,687.5 GiB** assuming the peak persists all six hours, excluding overhead. Size for peak duration/source backlog, not averages alone.

### 52.4. Exercise 5 — Missing Incremental I2

You cannot claim an accurate restore to L1700 from F1 + I1 + I3 if I2 is missing. Locate an alternate I2, a later full snapshot with a valid cut, or pick a recovery target before the gap if the business accepts it. Retention must protect **every dependency of active complete manifests**.

### 52.5. Exercise 6 — Tombstone Race

Blindly upserting O101 v10 after DELETE v11 **resurrects** deleted data. Target merges must enforce atomic version/generation/tombstone guards in custom snapshot+CDC pipelines. Native physical backups must follow engine recovery protocols—never splice file snapshots with JSON CDC arbitrarily.

### 52.6. Exercise 7 — TTL After Restore

A session expiring at 12:00 restored at 15:00 is normally considered **expired** by business policy (unless stated otherwise). Physical cleanup may not have run yet, yet the API should enforce expiration so stale login sessions cannot become active. Preserve TTL/expiration semantics in the recovery plan.

### 52.7. Exercise 8 — Multi-Volume

Data V1 and WAL V2 snapshotted five minutes apart do not automatically produce a crash-consistent state. Use snapshot groups/engine backup procedures or recovery log coordination per product. Restore drills must verify startup, log replay, and committed transaction validity.

### 52.8. Exercise 11 — Object Versions

Restoring O900 in the DB without invoice object version V12 leaves business state **incomplete**. The object key identifies only a logical path; version IDs and retention must preserve the exact bytes. Validate exact object versions/hashes/permissions, not just HTTP 200 on "latest."

### 52.9. Exercise 12 — Outbox Checkpoints

Database at L1000 while a consumer remains checkpointed at L1400 can skip events/changes missing from the restored state; replaying earlier can trigger duplicate external effects. Establish a recovery epoch, event IDs, idempotency/dedup, and business ledger reconciliation. Never let restored workers send live payment events to real providers before side effects are controlled.

### 52.10. Exercise 13 — Key Retention

Without decryption key K1 or equivalent privileges, the backup is completely unreadable despite matching checksums. Maintain key lifecycles, KMS references/versions, regions/policies, decrypt tests, and separation of duties; never store plaintext secrets next to backup manifests.

### 52.11. Exercise 14 — Follower Lag

A follower backup at L1800 cannot advertise latest L2000 simply because the job finished at 12:00. Only with complete replayable logs L1801...L2000 matching source history can recovery reach L2000—and terms, transactions, and log retention must still be verified.

### 52.12. Exercise 17 — Redis Snapshot Cadence

Hourly RDBs with no log continuation can lose **nearly an hour of writes** if an outage hits right before the next snapshot, assuming the last snapshot was valid and depending on write ACK/durability modes. Actual RPO depends on completion times, replication/persistence settings, and alternate recovery sources. During background saves, COW memory can grow with write churn; Redis Cluster requires covering every primary/hash-slot group.

### 52.13. Exercise 21 — RPO

Incident 11:02, latest recoverable log 10:55:

\[
11{:}02-10{:}55=7\text{ minutes}
\]

Under the given data, **RPO <= 5 minutes is not met**. The 01:00 full backup remains useful as a baseline; continuous log coverage determines the latest recovery point. Alert when **oldest unarchived age or last contiguously archived source position** crosses safety thresholds.

### 52.14. Exercise 22 — RTO

Assuming five sequential steps:

\[
20+45+100+60+25=250\text{ minutes}
\]

250 minutes = **4 hours 10 minutes**, breaching a 3-hour RTO. Shorten chain length, take newer full baselines, use parallel shard restores/index rebuilds where supported, and pre-provision recovery infrastructure. Never infer total restore time from backup upload speed.

### 52.15. Exercise 23 — Coverage Gap

S1 [501,600], S2 [601,750], S3 [752,950] is missing **position 751**. The coverage checker must fail. Changing S3 to [751,950] removes the gap in the integer model; you must still read/verify actual log bytes, checksums, source epochs, and transaction compatibility.

### 52.16. Exercise 25 — Cache from the Future

DB restored to v18 while cache holds v22: this is a **recovery epoch mismatch**, not simple replication lag. Invalidate/rotate cache namespaces, rebuild/rewind search, and handle client session tokens carrying higher versions per application policy—never serve "v22 latest" when the restored authority sits at v18.

### 52.17. Exercise 27 — Overloaded Backup

Spiking storage IOPS, shrinking WAL free space, and rising write p99 indicate backup/recovery work is **competing for I/O and threatening source availability**. Do not raise scan concurrency. Throttle/pause backups, protect log archiving, scale resources under control, and abort/rebaseline if coverage can no longer hold.

### 52.18. Exercise 28 — Tenant Restore

Do not run cluster-wide in-place PITR if Tenant B must not roll back. Restore the backup to an isolated cluster, extract Tenant A at the right consistency cut, compare versions/operations against live, and apply guarded repairs with auditing and domain reconciliation. Avoid blindly overwriting valid newer writes.

### 52.19. Exercise 29 — Peak Log Sizing

If a 120 MiB/s peak persists **for the full six hours**:

\[
120\times6\times3600
=2\,592\,000\ \mathrm{MiB}
\]

\[
2\,592\,000/1024
=2\,531.25\ \mathrm{GiB}
\approx2.47\ \mathrm{TiB}
\]

This is an extreme scenario excluding overhead/safety margins. With three-hour retention at typical rates, a six-hour snapshot cannot rely on the source holding logs from the start; **durable continuous archiving from before/at the boundary** or another protocol is mandatory. Meeting a 3-hour RTO also requires real restore drills with 200 million Orders, 100 TB of objects, and indexing.

### 52.20. Exercise 30 — Major Flaws

The `cp` live DB directory proposal has at least these issues:

1. No database-native snapshot/online backup contract.
2. Files can mutate mid-copy.
3. Data and WAL lack a consistent recovery boundary.
4. Deleting WAL breaks PITR and potentially recovery itself.
5. Backing up on the same server is a single failure domain.
6. No offsite/immutable/permission isolation.
7. Fails to back up Payments/Outbox/business invariants.
8. Fails to back up external objects/versions.
9. Lacks proof of index/schema/metadata coverage.
10. Fails to preserve encryption key references/permissions.
11. Lacks source log/epoch/transaction boundaries.
12. Lacks backup manifest/checksum/incremental dependency management.
13. No restore drills/RPO/RTO validation.
14. Ignores Redis cache containing future state.
15. Fails to control restored app side effects.
16. Lacks authority/fencing on cutover.
17. Lacks privacy delete/TTL/tombstone reconciliation.
18. Lacks load/throttle/space monitoring during backups.

The fix is an **engine-supported online snapshot + contiguous log coverage**, complete manifests, a protected repository, domain-scoped backups, isolated restores + validation + coordinated cutover, and capacity/RPO/RTO testing.

## 53. Operational Checklist Before Enabling Online Backups

### 53.1. Source and Backup Boundaries

1. Are database engine, version, and topology documented?
2. Is the backup mechanism vendor-supported while **writes continue**?
3. Are logical/physical/crash-consistent/application-consistent scopes clear?
4. Does the snapshot cut carry valid source positions/epochs/terms?
5. Are transaction boundaries and commit/abort semantics protected?
6. Have ordinary Scans been prevented from being mistaken for consistent snapshots?
7. Are write ACK/durability levels used for RPO defined?
8. Is there a plan for leader failovers, resharding, and schema changes mid-backup?

### 53.2. Logs and Retention

9. Does log archiving/pinning align cleanly with the snapshot cut?
10. Is **gap-free** log coverage verified from snapshot to recovery target?
11. Is log read/received distinguished from durably stored in the repository?
12. Are multi-shard positions/transaction metadata protected at scope?
13. Do alerts fire before log retention runs out for snapshots/recovery?
14. Have peak log production and archive spool capacity been sized?
15. Are inclusive/exclusive replay positions understood?
16. Are engine WAL/commit logs distinguished from CDC/domain events?
17. Is there a recovery plan if a segment is lost or expires?

### 53.3. Primary Data and Supplemental State

18. Are all authoritative collections/tables/keyspaces inventoried?
19. Are Orders/Payments/Outbox/Idempotency/Audit covered per domain?
20. Are schemas, index definitions, unique constraints, and TTL policies captured?
21. Are deletes/tombstones and generation/version data/metadata captured?
22. Are external blob/object versions kept under aligned retention?
23. Are CDC offsets, consumer checkpoints, event IDs, and reconciliation plans ready?
24. Is it specified which derived caches/search indexes will rebuild?
25. Is transient staging/queues holding business-ACKed commands handled?
26. Are client/app migration compatibility and serializer versions tracked?
27. Are tenant-specific restore requirements addressed?

### 53.4. Metadata, Configuration, and Security

28. Does the backup manifest record cluster identity, region, and source epoch?
29. Are engine/version/format/feature compatibilities recorded?
30. Are database roles/users/IAM/network/TLS dependencies captured?
31. Are KMS key references, retention, and cross-region decrypt permissions verified?
32. Are encryption at rest/in transit and least privilege enforced?
33. Is backup object storage immutable/versioned per threat model?
34. Is separation of duties enforced between backup vs. delete/restore?
35. Are audit logs, signed manifests, and provenance captured where needed?
36. Are backup retention/deletion/privacy policies governed?

### 53.5. Backup Execution and Integrity

37. Is there a staging -> verify -> publish manifest protocol?
38. Are artifact checksums, lengths, and object versions verified?
39. Is the backup chain dependency graph checked before GC?
40. Do checkpoints/retries ensure crashes never publish false successes?
41. Are concurrency, memory, and I/O throttling bounded?
42. Are live API p99/errors monitored while backups run?
43. Are cache misses, WAL space, compaction, and network egress monitored?
44. Is there a stop/abort policy if production SLOs or retention gaps are threatened?
45. Is **latest verified recoverable position** actively measured?

### 53.6. Restore Rehearsals and Cutover

46. Are restore drills executed in an **isolated** environment?
47. Is compatibility across old/new applications and schemas tested?
48. Is PITR replayed to specific targets and tested with deletes/TTLs?
49. Are source and restore compared at a consistent boundary?
50. Are business invariants, external objects, and idempotency verified?
51. Are caches/search/read models cleaned, reset, or rebuilt?
52. Are event/outbox/broker checkpoints reconciled?
53. Are payment/email/webhook side effects blocked during restore tests?
54. Are old-source fencing and authority handoff enforced on cutover?
55. Are RPO/RTO measured **end-to-end**, not just download duration?
56. Is a rollback plan ready if the restored cluster fails cutover?

### 53.7. Monitoring and Continuous Improvement

57. Are latest complete backup, latest PITR position, and restore drill status reported?
58. Do missing segments, checksum errors, decrypt failures, and retention breaks trigger alerts?
59. Are fault-injection drills run for writes-during-backup, crashes, deletes, schema changes, and region outages?
60. Is there a clear owner/runbook for recovery target selection, data-loss communication, and approvals?

## 54. Decision Matrix: Choosing a Backup Strategy

| Condition | Strategy to Prioritize | What Must Be Proven |
| --- | --- | --- |
| Engine has native hot backup + PITR | Use native snapshot/log archive | Recovery cut, log coverage, retention |
| Snapshot completes fast under quiesce | Brief write pause + supported cut | In-flight writes drained, all writers paused |
| Small, read-only, or low-write data | Logical consistent export | Snapshot read scope + metadata |
| Sharded database + cross-shard transactions | Cluster-aware backup | Global cut/transaction recovery |
| Only need to rebuild derived search/cache | Back up authoritative source, rebuild target | RTO/replay and schema compatibility |
| Multi-system ledger + external blobs | Coordinated recovery + object versioning | Referential/business consistency |
| Log retention shorter than snapshot | Parallel durable archiving/pinning | No gaps before source truncation |
| RPO in minutes, RTO in hours | Full/incremental/PITR with rehearsals | Measured latest recovery position and total restore time |
| Ransomware threat model | Immutable isolated backups | Key/credential separation and restore authority |
| Single tenant needs rollback | Isolated cluster restore + guarded repair | Other tenants untouched |

## 55. Claims Never to Infer from a Pretty Metric

| Dashboard Shows | What Remains Unproven |
| --- | --- |
| `backupStatus=SUCCESS` | Backup is actually restorable |
| Checksum files match | Data is consistent and logs have no gaps |
| 100% documents scanned | All concurrent writes/deletes were captured |
| Backup completed at 10:30 | Recovery cut is 10:30 |
| Replication lag=0 | Backup repository persisted all writes |
| Consumer lag=0 | Target is missing zero source events |
| RF=3 enabled | Protected against logical deletions/ransomware |
| PITR enabled | All tables/external blobs share a global cut |
| Redis RDB completed | No new writes lost after snapshot |
| Restored DB process healthy | Java API/business workflows recovered |
| Index restored | Search queries see all data at the same cut |
| KMS key ID exists | Restore role has decrypt permissions |
| All shards have snapshots | Cross-shard transactions are consistent |
| Logs archived through L2000 | Zero gaps since L1000 snapshot |

## Conclusion

**Backing up while writing** is the problem of defining and protecting a **valid recovery state**—not merely copying bytes while the system stays up. A snapshot may be created in minutes or copied over hours, yet declaring a backup valid depends on **consistent cuts, WAL/oplog/commit-log coverage, transaction semantics, and verifiable manifests**.

Key takeaways:

- **Ordinary paginated scans or copying live files are not automatically consistent online backups.** Use native database mechanisms or protocols with no-gap proofs.
- **Snapshot boundaries differ from job completion times.** The latest recoverable position comes from base + complete archived history, not the backup folder timestamp.
- **WAL/oplog/log tails are essential while writes continue.** Retain enough segments, detect gaps, and never silently skip expired positions.
- **Replication does not replace backups.** Corruption, logical deletions, and security incidents propagate across all replicas.
- **Recovery scope goes beyond data documents.** Schema/index definitions, transaction metadata, TTLs/tombstones, outbox/idempotency, object versions, configs/keys, and app compatibility determine restore success.
- **Multi-shard or multi-system backups need explicit consistency scopes.** Per-node or per-table snapshots do not automatically yield a global transaction cut.
- **Incremental backups need complete dependency chains.** Having the latest files without a baseline or one log segment still prevents recovery.
- **KMS and security are restore dependencies.** Encrypted backups with lost keys or missing permissions become unusable.
- **Restores must be isolated and reconcile external effects.** Never re-run payments/emails/outboxes in a restored environment without idempotency and reconciliation.
- **RPO/RTO must be measured via restore rehearsals.** Never treat `backup SUCCESS` or download time as proof the service recovered.
- **NoSQL products have vastly different mechanisms.** MongoDB oplog, Cassandra SSTables, Redis RDB/AOF, managed PITR, and search snapshots share no copy/paste universal protocol.

The single most important closing question is:

> **"Which exact committed state does this backup represent? Where do all required post-cutoff changes live, which metadata and external data must supplement it, and have we ever actually restored to the target point with accurate business state?"**

If you can answer each part using **source positions, manifests, checksums, restore logs, and reconciliation results**, you have moved from "having backup files" to **verifiable NoSQL recovery capability**.
