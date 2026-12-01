# Logical Backups, Physical Backups, and Consistency Conditions

A NoSQL ordering system might create backups every night and still fail to recover accurate data after an incident. For example, an export reads the `Orders` collection at 01:00 but reads `OrderItems` at 01:12, while the system continuously creates, modifies, and cancels orders. Upon restore, some orders may lack complete line items. Conversely, copying an entire data directory from a database while it is writing does not guarantee the files belong to a single consistent state either.

This lesson, part of the **Backup and Recovery** chapter in the **NoSQL Database** module, focuses on three questions:

1. **How do logical backups and physical backups differ?** At which layer do they copy, what metadata do they preserve, and which scenarios do they suit?
2. **What does "consistency" mean in backups?** Do you need crash-consistent, transaction-consistent, application-consistent, or a distributed cluster consistent cut?
3. **How do you know a backup is restorable?** What metadata, logs, decryption keys, restore drills, data validations, and RPO/RTO targets are needed?

Examples from MongoDB, Cassandra/ScyllaDB, Redis, DynamoDB, and search/read models are used for illustration. These products **do not share the same backup commands or snapshot guarantees**. Syntax, retention, permissions, online-backup capabilities, and version compatibility must be verified on your **actual engine, version, and topology**. All numbers are learning assumptions.

> **Principle:** A trustworthy backup does not merely contain copied data; it has a **defined consistency boundary**, complete metadata/log chains, decryption access, and **proof of successful recovery**.

## 1. Backup, Replication, Archive, and Disaster Recovery Are Not Synonyms

| Concept | Primary Purpose | Replaces Backups? |
|---|---|---|
| **Backup** | Create a copy used to recover a defined state | It is the recovery source, though it must be verified |
| **Replication** | Increase availability, propagate changes across replicas | **No**: deletes/corruption can propagate to replicas |
| **Snapshot** | Record state at a point or interval via a specific mechanism | Can be a backup component; still needs consistency/restore testing |
| **Archive** | Retain data/events long-term | Aids rebuilding, but is not automatically a full backup |
| **CDC/event log** | Stream/replay changes | Only if retention and semantics remain sufficient |
| **Disaster recovery (DR)** | Restore service when infrastructure/region fails | Requires backups, replication, configs, and runbooks |

Three replicas applying an accidental collection delete will **replicate the mistake too**. Returning to before the delete requires an independent recovery source aligned with business objectives.

### 1.1. Backups Do Not Automatically Capture Every Transaction Up to the Incident

A backup at 01:00 can recover state up to 01:00. Writes acknowledged at 01:03 may be lost without logs/PITR. Define **Recovery Point Objective (RPO)** instead of merely saying "daily backup."

## 2. What Is a Logical Backup?

A **logical backup** exports records/documents/keys, collections/tables, and metadata such as schema/index definitions through an interface understood at the logical data layer.

~~~mermaid
flowchart LR
    DB[("NoSQL source")] --> READ["Logical read / export"]
    READ --> ENCODE["Encode data + metadata"]
    ENCODE --> FILE[("Logical backup files")]
    FILE --> IMPORT["Decode / import"]
    IMPORT --> TARGET[("Restored NoSQL")]
~~~

An illustrative structure:

~~~text
backup-2026-11-14/
  metadata.json
  collections/
    orders.ndjson.zst
    order_items.ndjson.zst
    customers.ndjson.zst
  schemas/
    indexes.json
    validators.json
  manifest.json
  checksums.txt
~~~

This is **not a standard format of any product**. Exporting all documents may still omit users/roles, sharding metadata, encryption configurations, transaction logs, or external secrets.

### 2.1. Characteristics of Logical Backups

- Easy to inspect/transform when formats and schemas are compatible.
- Enables partial recovery or filtering by tenant/collection if permissions and tools permit.
- Can assist migrations across engines/versions, though compatibility is not guaranteed.
- Restoring must parse, insert, rebuild indexes, and restore appropriate metadata.
- Does not preserve internal page/cache/SSTable layouts.
- Full scans/serialization/networking can consume significant source resources.
- **Not automatically transaction-consistent if writes continue concurrently.**

## 3. What Is a Physical Backup?

A **physical backup** copies data at the file/volume/storage-engine image or native snapshot layer—such as data files, segments, pages, SSTables, and required commit logs.

~~~mermaid
flowchart LR
    ENGINE["NoSQL storage engine"] --> VOL["Data files + logs"]
    VOL --> SNAP["Engine/storage coordinated snapshot"]
    SNAP --> COPY[("Physical backup")]
    COPY --> RECOVER["Restore + engine recovery"]
    RECOVER --> TARGET[("Restored instance")]
~~~

### 3.1. Characteristics of Physical Backups

- Can leverage native storage snapshots and incremental changed blocks.
- Can recover faster than logical imports at certain scales/topologies.
- Depends on storage format, engine/version, OS/volume, and encryption keys.
- Manual file copying while the DB writes is not automatically consistent.
- Requires supported snapshot/checkpoint/quiesce protocols.
- May require preserving WAL/commitlog/oplog and topology metadata.
- Not always easy to restore a single document or switch engines.

**Copying a running data directory with plain file copy does not equate to a consistent physical backup.**

## 4. Comparing Logical and Physical Backups

| Criterion | Logical Backup | Physical Backup |
|---|---|---|
| Data layer | Records/schemas/collections | Pages/files/segments/storage image |
| Engine coupling | Usually lower | Usually higher |
| Portability | Often more favorable | Requires compatible format/engine |
| Consistency under writes | Needs read/snapshot protocol | Needs engine/storage coordinated snapshot |
| Load on source | Queries/scans, encoding, egress | Snapshot COW, flush, disk copy I/O |
| Size | Depends on data/format/compression | Depends on blocks/segments, snapshot chain |
| Partial restore | Usually easier | May require restoring a temporary instance |
| Restore | Import/index rebuild can take time | Can be fast if native restore is supported |
| Metadata | Needs separate schema/index/role export/import | Some metadata sits in image, still must verify |
| PITR | Requires compatible log/history | Commonly combines snapshots + logs |
| Distributed | Needs consistent cut/reconciliation | Needs coordinated node/shard snapshots |
| Security | May export plaintext PII | May contain full raw image/data |

**No backup type is best in every situation.** Choose based on RPO/RTO, data, portability, topology, granularity, storage cost, and verifiability.

## 5. Full, Incremental, and Differential Are an Orthogonal Classification Axis

Do not confuse "logical/physical" with "full/incremental/differential."

- **Full:** backs up an entire scope at a defined state/point.
- **Incremental:** changes since the previous reference point per tool/engine mechanism.
- **Differential:** changes relative to the baseline full backup if supported by the tool.

Incremental example:

~~~text
Sunday: full B0
Monday: incremental B1
Tuesday: incremental B2
Wednesday: incremental B3

Restore Wednesday:
  B0 + B1 + B2 + B3
~~~

Differential example:

~~~text
Sunday: full B0
Monday: differential D1 from B0
Tuesday: differential D2 from B0
Wednesday: differential D3 from B0

Restore Wednesday:
  B0 + D3
~~~

One missing incremental can render the entire chain unrecoverable. Real engines may use changed-block lists, synthetic fulls, snapshot dependencies, or other backup forms, so **the recovery chain must come from the actual manifest**.

### 5.1. An Incremental Backup Is Not a CDC Log

An incremental snapshot may store blocks/files, not a history of business events. CDC may lack before-images or sufficient retention. Never assume "incremental" means you can recover to any arbitrary second.

## 6. Backup Consistency Levels

| Level | Definition | What Is Not Guaranteed |
|---|---|---|
| Uncoordinated file copy | Copies individual files at arbitrary times | May fail to open at all |
| **Crash-consistent** | Equivalent to storage image after power loss at an instant within snapshot scope | Does not cover multi-system transactions |
| **Database-/transaction-consistent** | Valid under commit/transaction semantics at cutoff | Does not cover API/external effects |
| **Application-consistent** | Business invariants recoverable across multiple stores | Requires application protocol |
| **Distributed-consistent cut** | No effect event missing its causal predecessor under the model | Not automatic on all clusters |

A volume snapshot can be crash-consistent for that volume yet inconsistent across multiple DB shards or between a DB and an event broker.

**Naming something a "snapshot" does not prove any consistency level.** Record the engine, scope, mechanism, and verification method.

## 7. Crash-Consistent: Understanding Power-Loss Recovery

An engine using a WAL/commitlog can recover from a data image and log if the snapshot obeys the engine's **write-order rules**:

~~~text
WAL state + data files from consistent storage cut
    -> engine crash-recovery procedure
    -> committed work replayed if needed
    -> incomplete work discarded/rolled back if applicable
    -> recoverable DB state
~~~

However, the copy must include **all required files and volumes**. If the WAL sits on volume A and data files on volume B, two separate snapshots taken moments apart may not yield a valid state. You need atomic multi-volume snapshots or a provider-supported coordination/checkpoint protocol.

**Crash-consistent does not mean application-consistent.** A database instance may recover cleanly while the payment provider or message broker sits at a different point, requiring reconciliation.

## 8. Transaction-Consistent: Reading at a Single Point in Time

Suppose:

~~~text
T0: Transaction X begins.
T1: Export starts reading Orders.
T2: Transaction X commits Orders + OrderItems.
T3: Export starts reading OrderItems.
~~~

If the export simply reads "latest committed" on each request, `Orders` and `OrderItems` can reflect two different points in time. If the system supports snapshot reads at **the same logical timestamp S** and the tool holds snapshot S across the entire export, reads can capture one consistent state per engine semantics.

Clearly answer:

- Does the snapshot cover a key, collection, database, shard, or the whole cluster?
- Is one session/snapshot timestamp preserved across multiple pages and connections?
- How long does the engine allow holding a snapshot while scanning 10 TB?
- How much does retaining old versions/undo/compaction grow storage?
- Can index/DDL changes occur during the export?
- Is log/history pinning or special read consistency required?
- If the backup uses multiple workers, can they share the same cut?

**Strong read concern on individual GETs does not create an atomic snapshot across millions of GETs.**

## 9. Application-Consistent: Recovering Business Invariants

An order may pass through:

~~~text
1. Inventory reservation committed.
2. Order state CONFIRMED committed.
3. Outbox event committed.
4. CDC/search projection updates later.
5. Payment provider confirms charge.
~~~

A database backup may include step 2 without step 4's projection; that can be **acceptable** if search is derived data that can be rebuilt. However, if the backup omits an outbox event awaiting dispatch, restoring can leave downstream systems missing notifications.

You must define:

1. **Source of truth** for each field and business fact.
2. Which intermediate workflow states are valid.
3. How outbox/inbox, idempotency keys, and pending job states recover.
4. Which positions broker offsets and CDC consumers resume from.
5. How external effects (charges/emails/third parties) that occurred yet are absent from the DB backup are reconciled.
6. Which projections are rebuilt rather than restored verbatim.

You do not need to back up every system at the exact same nanosecond if you have a **reconvergence protocol** built on durable sources/outboxes and reconciliation rules.

## 10. Distributed Snapshots: Nodes and Shards Capture Different Times

~~~mermaid
flowchart TD
    API["Application"] --> ROUTER["Router / coordinator"]
    ROUTER --> S1["Shard A"]
    ROUTER --> S2["Shard B"]
    ROUTER --> S3["Shard C"]
    S1 --> B1["Snapshot A"]
    S2 --> B2["Snapshot B"]
    S3 --> B3["Snapshot C"]
~~~

If:

~~~text
Snapshot A: 01:00:00
Snapshot B: 01:00:18
Snapshot C: 01:00:43
~~~

then the files may not represent a **global consistent cut**. A cross-shard transaction may appear in one copy and not another.

Options depending on engine:

- Native cluster-consistent snapshot.
- Shared logical snapshot/read timestamp.
- Coordinated write pause/quiescence.
- Snapshots at different points + **sufficient log replay** to a consistent recovery target.
- Reconciling application facts against invariants when a global snapshot is unnecessary.
- Separating authoritative sources and derived copies, rebuilding the latter.

Do not copy individual nodes and assemble the files into a new cluster unless the product supports restoring that topology.

## 11. Consistent Cuts Based on Causal Relationships

Example:

~~~text
Shard A: reserve inventory  ----causes---->
Shard B: confirm order
~~~

A cut containing the confirmation while missing the inventory reservation can be invalid if the app expects them consistent. Conversely, in a saga, a state with the reservation present and the order not yet confirmed can still be valid if the workflow supports retry/compensation states.

**Validity must be defined by the application's state machine and invariants**, rather than imposing "every component must commit simultaneously" on every system.

Check causal relationships across outbox events, business records, logs, and snapshots. When multiple independent write origins exist, wall-clock timestamps do not establish an exact total order.

## 12. Manifests: A Recovery Point Is More Than a Filename

A conceptual manifest:

~~~json
{
  "backupId": "orders-bk-20261114-0100",
  "clusterRef": "orders-prod",
  "engine": "example-nosql",
  "engineVersion": "documented-version",
  "backupKind": "physical-snapshot",
  "consistency": "engine-coordinated",
  "startedAt": "2026-11-14T01:00:00Z",
  "completedAt": "2026-11-14T01:05:00Z",
  "sourcePositions": {
    "shard-A": "log-position-A",
    "shard-B": "log-position-B"
  },
  "schemaVersion": "schema-v12",
  "keyReference": "backup-key-reference"
}
~~~

This is **illustrative metadata**; not every engine exposes global log positions or similar timestamps. A manifest must answer: where it was taken, under which consistency contract, which files/logs/schemas/keys are needed, and up to what point it can restore.

**CompletedAt** is merely when the backup job finished, not automatically the recovery point.

## 13. WAL, Oplog, Commitlog, and PITR

**Point-in-Time Recovery (PITR)** is the ability to recover to an engine-supported timestamp or commit position, typically combining a baseline snapshot with appropriate transaction/change logs.

~~~mermaid
flowchart LR
    B["Base snapshot at S"] --> R["Restore base image"]
    L["Continuous log archive S..T"] --> P["Replay to target T"]
    R --> P
    P --> D[("Recovered state at T")]
~~~

Conditions:

- Logs are complete and contiguous from the snapshot checkpoint to the target.
- Ordering and commit semantics match the engine; no log gaps are skipped.
- Metadata maps log/transaction IDs to the target.
- The snapshot is compatible with the log segments/version.
- Retention exceeds any upload/restore latency required.
- Encryption keys, permissions, storage, and replay tooling are available.
- Recovery does not replay events past the target.

**Do not substitute an arbitrary CDC topic for a WAL/PITR log.** CDC may carry only post-operation images, lack transaction boundaries, or fail to meet crash-recovery semantics.

## 14. RPO and RTO: Turning "Good Backups" into Measurable Targets

**RPO**: the duration of data loss permitted from an incident back to a guaranteed recovery point.

**RTO**: the target time for the service to reach required operational state after an incident.

Example:

~~~text
Incident time: 12:00
Latest verified recovery point: 11:50
Service usable again: 12:42

Observed data-loss window: 10 minutes
Observed recovery duration: 42 minutes
~~~

If target RPO is 5 minutes, a daily backup is insufficient unless logs/PITR or another mechanism meets the requirement. If target RTO is 30 minutes, a thorough backup that takes 7 hours to restore and rebuild indexes also misses the target.

### 14.1. "Hourly Backups" Do Not Automatically Mean a One-Hour RPO

A backup starting at 01:00 and finishing at 01:45 with a consistency cut at 01:00 leaves a gap; if the next backup fails, the recovery point grows even older. Measure the **last successfully restorable point**, copy lag to independent storage, and log chain verification status.

## 15. Rough Calculations of Capacity, Time, and Budget

Assuming 8 TiB of data, 400 MiB/s effective restore throughput, ignoring overhead:

\[
T_{\mathrm{transfer}}
=\frac{8\times 1024\times1024\ \mathrm{MiB}}{400\ \mathrm{MiB/s}}
\approx20{,}972\ \mathrm{s}
\approx5.8\ \mathrm{hours}.
\]

This is **only a rough lower bound for transfer**, excluding API calls, decryption, unpacking, log replay, index rebuilds, data validation, replica resync, and application warm-up. Speeds cited in provider docs do not automatically match actual restore throughput in your topology.

An 8 TiB logical export may need to read billions of records; a physical snapshot copy may use changed blocks yet still must transfer sufficient data to restore into a new location. Measure **restore time**, not just backup creation time.

### 15.1. A Realistic RTO Budget Includes Many Phases

~~~text
Incident detection + decision
+ provision target environment
+ acquire backup and encryption keys
+ restore base data
+ replay logs to target
+ rebuild indexes / replicas if needed
+ validate consistency and business invariants
+ switch routing and warm critical paths
= end-to-end recovery time
~~~

RTO must include people/process time, especially if approvals or emergency access must be handled during an incident.

## 16. Recovery Granularity: Restore What, and to Where?

A backup policy must answer:

- Restore the whole cluster or a single database/collection/table?
- One tenant, one document, one key, or one partition?
- Restore current state or before a delete/corruption?
- Must related relationships/aggregates be restored together?
- Must we restore to a temporary cluster and selectively copy?
- Must order IDs, primary keys, indexes, and TTL metadata be preserved?
- Does the target accept older schemas/versions, or must it migrate?

**Partial restores** raise the risk of mixing data from two points in time. Restoring a single Order from yesterday into today's live source can break inventory/payment invariants; domain reconciliation is mandatory rather than treating a document backup as an isolated truth.

## 17. Logical Exports While Writes Continue

Suppose an exporter reads page by page:

~~~text
Page 1 at 01:00:00: Orders O1..O100
Page 2 at 01:00:20: Orders O101..O200
Page 3 at 01:00:40: Orders O201..O300
~~~

Meanwhile users continuously create, update, and delete documents. Scenarios:

- A record is modified after the exporter read it -> file contains the stale version.
- A record is created in an already-scanned keyspace range -> may be missed.
- Keys/sort order shift -> pagination may duplicate or skip items.
- A record is deleted before its turn -> may not be exported.
- Related collections are read at two different times.
- TTL expiration or schema migration alters record shape mid-scan.
- Driver scan retries duplicate a page; snapshot cursors expire.

You cannot say "every page was scanned so it is consistent." You need a **consistent snapshot** or **snapshot + change log handoff** with a protocol handling overlaps/versions.

## 18. Snapshot + CDC: Logical Bootstraps Can Catch Up to Changes

~~~mermaid
flowchart TD
    A["Establish source checkpoint S"] --> B["Read consistent snapshot if supported"]
    B --> C["Export IDs/versions"]
    C --> D["Replay changes since S"]
    D --> E["Catch up to target T"]
    E --> F["Validate and seal backup"]
~~~

The hard part: **tying the snapshot to a meaningful log position S**. Some connectors offer integrated snapshot+streaming; if building your own, prove no gaps occur and changes do not replay out of order.

| Event | Snapshot May See | Replay Must |
|---|---|---|
| Update before key is read | Old or new state | Determine version |
| Update after key is read | Old state | Apply newer update |
| Insert during scan | Present or absent | Deduplicate or insert record |
| Delete during scan | May include old copy | Apply tombstone |
| Multiple updates to same key | Single state copy | Respect full-state vs. delta semantics |
| Shard rebalance | Cursor/routing shifts | Rely on connector checkpoint semantics |

**CDC does not retain history indefinitely.** If a backup runs longer than retention without archival/log pinning, the recovery chain may be incomplete.

## 19. Current-State Backups vs. History/Event Backups

The latest Order:

~~~json
{
  "orderId": "O1001",
  "status": "REFUNDED",
  "totalMinor": 240000,
  "sourceVersion": 14
}
~~~

does not by itself tell you when it was CONFIRMED, its original price, or how it was REFUNDED. Historical reporting may need facts:

~~~text
OrderCreated
OrderConfirmed
PaymentCaptured
RefundRequested
RefundCompleted
~~~

A current-state export suits current read models, but it cannot replace an event store if business reports/audits require all state transitions. **Choose what to back up based on what must be recoverable**, not merely what is easiest to export.

## 20. Logical Backups Need Metadata Beyond Documents

Items commonly needing capture:

- Collections/tables/keyspaces and namespace mappings.
- Data types and binary/decimal/timestamp/UUID serialization.
- Primary/partition/clustering keys.
- Index definitions, uniqueness, and collations.
- Validation schemas and TTL/retention policies.
- Schema/data-transform versions.
- Table/collection options.
- Permissions/roles to be restored per policy.
- ID generation/sequence state if the application depends on it.
- CDC/checkpoint/log references.
- Encryption key references.
- Counts/bytes/checksums, producer version, backup scope/cutoff.

Importing documents while forgetting indexes or TTLs can slow the system or retain data beyond policy. Never import raw production credentials directly into test clusters; roles and secrets must be reissued per environment.

## 21. Logical Data Type Fidelity

Converting NoSQL documents to JSON text can lose:

- 64-bit integer precision if passed through JS `Number`.
- Decimal/currency precision if floating-point is used.
- Binary subtypes/UUIDs/ObjectIds.
- Timestamp precision/timezones.
- Missing fields vs. explicit `null`.
- Array ordering/collation.
- Absolute TTL expiration timestamps vs. relative durations.
- Stable primary keys and schema metadata.

A type-aware intermediate example:

~~~json
{
  "orderId": "O1001",
  "amount": "9007199254740993",
  "amountEncoding": "int64-as-decimal-string",
  "createdAt": "2026-11-14T01:00:00.123Z",
  "sourceVersion": 12
}
~~~

This is **purely an illustration of preserving precision**, not a mandatory schema. When an engine offers a type-preserving logical export format, use compatible tooling and verify restore fidelity.

## 22. Single-Tenant Backups: Dependency Closure

A company wants to export only tenant `t01`:

~~~text
tenant t01
  -> Orders
  -> OrderItems
  -> CustomerProfiles
  -> Attachments references
  -> Shared catalog references
~~~

Consider:

- Do Orders reference payments in another system?
- Which global catalog version corresponds to the snapshot?
- Are there valid cross-tenant shared objects/constraints?
- Do search/analytics collections hold other tenants' data?
- Does the export query enforce server-derived tenant scoping on every page?
- Could key collisions happen when restoring into a new cluster?

A partial backup can miss dependencies needed for business invariants. **Partial restores need a merge/reconciliation plan**, not just swapping tenant ID strings inside records.

## 23. Logical Backups Place Heavy Load on the NoSQL Source

A full logical scan can:

- Consume read IOPS/RCUs, CPU, and network.
- Evict hot data from caches.
- Hold MVCC old versions or snapshot resources open for a long time.
- Allocate large cursor/batch memory.
- Increase replication lag or slow down hot partitions.
- Extend CDC/log retention requirements.
- Trigger retry amplification under throttling.
- Incur high egress costs.

Limit **read ops/s, bytes/s, per-shard concurrency**, backlogs, and retry budgets, with pause/resume support. Backups must not push transactional sources past p99/error SLOs; overnight backups can still collide with compaction or repair jobs.

## 24. Logical Restore: Imports Must Restore Semantics

A pipeline:

~~~text
Provision compatible target
 -> validate manifest, checksums, keys, scope
 -> create collections/tables and required policies
 -> import records with correct types and stable IDs
 -> build/verify indexes and constraints
 -> restore related metadata/objects
 -> apply recovery log if needed
 -> reconcile counts, hashes, business invariants
 -> switch traffic only after complete validation
~~~

Building indexes before vs. after import carries trade-offs: beforehand enforces uniqueness at higher insert cost; afterward can be faster yet requires handling duplicates and verifying constraints. Behavior depends on the engine. Never silently skip invalid records and call a restore complete; record IDs/reasons and execute a repair plan.

## 25. Java Pseudocode: Checkpointed Page Export (Not Automatically Consistent)

~~~java
import java.util.List;

public interface SnapshotReader {
    Page readNext(String snapshotRef, String cursor, int maxItems)
            throws Exception;
    record Row(String id, long version, byte[] encoded) {}
    record Page(List<Row> rows, String nextCursor, boolean done) {}
}

public interface BackupSink {
    void writeBatch(String backupId, int batchNo,
                    List<SnapshotReader.Row> rows) throws Exception;
    void checkpoint(String backupId, int batchNo,
                    String nextCursor) throws Exception;
}

public final class LogicalBackupJob {
    private final SnapshotReader reader;
    private final BackupSink sink;

    public LogicalBackupJob(SnapshotReader reader, BackupSink sink) {
        this.reader = reader;
        this.sink = sink;
    }

    public void export(String backupId, String snapshotRef,
                       String startCursor) throws Exception {
        String cursor = startCursor;
        int batch = 0;
        while (true) {
            SnapshotReader.Page page =
                reader.readNext(snapshotRef, cursor, 500);
            sink.writeBatch(backupId, batch, page.rows());
            // Checkpoint after durable batch write only.
            sink.checkpoint(backupId, batch, page.nextCursor());
            if (page.done()) break;
            cursor = page.nextCursor();
            batch++;
        }
    }
}
~~~

This code **only illustrates pagination/checkpointing**; it does not establish snapshot consistency. It lacks engine-specific snapshot acquisition/expiration, stable cursors, atomicity between artifact writes and checkpoints, retry/idempotent batch identity, byte limits, throttling, metadata, encryption, log handoff, and validation.

**Exporting every page does not prove the copy can restore accurately.**

## 26. Physical Backups: File Copy, Filesystem Snapshots, and Native Backups

There are at least three physical-layer backup approaches:

1. **File copy while DB is running:** catches each file at a different moment; **not restorable by default**.
2. **Filesystem/storage snapshot:** captures an image at a point within supported volume/filesystem scope.
3. **Engine-native physical backup:** database/provider tools coordinate checkpoints, logs, metadata, and snapshot files.

A filesystem snapshot may be atomic **within one volume**, yet a system with WAL on volume A and data files on volume B needs a **coordinated multi-volume snapshot** or appropriate engine protocol.

### 26.1. Copy-on-Write Is Not Free

COW snapshots typically retain prior block versions as the source keeps writing, creating costs in:

- Changed-block storage and metadata.
- Write amplification.
- I/O latency and cleanup.
- Retention/storage headroom.
- Risk of snapshot failure if space runs out.

A snapshot command returning quickly **does not mean copy/retention overhead is zero**. Measure storage growth and foreground I/O impact.

## 27. Checkpoints, Flushes, and Snapshot Scope

Databases may buffer data in memory before flushing, while durability also depends on WAL/commitlogs. A supported physical backup tool may:

- Trigger checkpoints/flushes via engine APIs.
- Pause writes or apply bounded, scoped locks.
- Ensure WAL/logs remain in the recovery chain.
- Freeze volume groups in proper order.
- Record recovery checkpoints/log positions.
- Ensure data files are in an engine-acceptable state.
- Release locks/quiescence even if the backup fails.

Do not assume a `sync` command or manual volume snapshot makes a backup DB-consistent. A checkpoint can shorten log recovery without automatically synchronizing every shard.

## 28. Multi-Volume Physical Snapshots and Write Ordering

Example:

~~~text
Volume A: WAL/commitlog
Volume B: data files
Volume C: secondary index files

At time T:
  WAL describes transaction X.
  Data B contains only some updates.
  Index C still has an older view.
~~~

Snapshotting A at T, B at T+5s, and C at T+20s can yield an image the engine cannot recover. Some engines can rebuild indexes, yet you must verify in documentation rather than guessing.

Questions:

1. Does the engine support this multi-volume snapshot layout?
2. Is atomic group snapshotting available?
3. Is a DB-level freeze/checkpoint required?
4. Where are WAL retention and restore checkpoints stored?
5. Are volumes in the same region/zone with matching backup permissions and encryption?
6. What permissions/paths/ownership does restore require?
7. How does losing one volume in the chain affect recovery?

When moving the WAL to a separate disk, **the backup procedure must change too**.

## 29. Physical Incrementals: Dependency Chains and Retention

A chain:

~~~text
Base image B0
 -> changed blocks I1
 -> changed blocks I2
 -> changed blocks I3

Restore target after I3:
 B0 + I1 + I2 + I3
~~~

Risks:

- Corrupted `I2` renders targets after `I3` incomplete.
- Deleting `B0` breaks dependent incrementals.
- Retention/lifecycle rules accidentally delete manifests/chunks.
- A PITR log segment falls outside retention.
- Old backup decryption keys are revoked.
- Cross-region backup replication has not completed when the primary region fails.

Retention must preserve the **dependency closure** for every committed restore point, not just "the last 30 files."

## 30. Physical Restore Is More Than Copying Files Back

~~~text
Provision compatible engine/version/topology
 -> verify manifest, files, key access
 -> restore images to supported volumes/paths
 -> restore WAL/log/metadata per engine protocol
 -> start isolated recovery
 -> engine crash recovery
 -> verify schema, node/cluster health
 -> validate business records, indexes, replication
 -> configure security, CDC, backup and routing
 -> cut over only after checks
~~~

Account for file ownership/permissions, storage formats, CPU architecture, encryption keys, cluster/node IDs, replica membership, token/shard assignments, version compatibility, secrets, and external attachments.

**Never boot a restored image alongside the source in the same cluster with duplicated node identities.** Follow an engine-supported procedure to stand up a new cluster or replace a node.

## 31. Online vs. Offline Backups

| Property | Online | Offline |
|---|---|---|
| System keeps writing | Possible, per capability | Usually requires stopping writes/processes |
| Coordination needed | High | Lower if entire scope is truly quiescent |
| Availability | Less downtime, added load | Maintenance/downtime required |
| Consistency | Relies on engine protocol | Must ensure proper flush/stop |
| Multi-shard | Still needs distributed cut | Stopping one node is insufficient |
| RPO/RTO | Can run frequently | Depends on stop/copy schedule |

An offline snapshot of one replica **does not mean the whole application stopped writing**. That node may lag behind the primary, or external brokers/services may still mutate state. Tie the backup point to the recovery contract.

## 32. Backing Up from Replicas: Lower Primary Load, Potentially Older Data

Backing up from a replica/secondary can offload the primary, provided you verify:

- Has the replica applied commits up to the desired checkpoint?
- Is it currently in initial sync, repair, or heavy lag?
- Does snapshotting worsen replica lag?
- If the primary fails over, how does the backup job switch nodes?
- Is WAL/oplog history on the replica sufficient?
- Does a recovery point older than the primary still meet RPO?
- Is the replica in an appropriate AZ/region with backup key permissions?

A secondary lagging by 90 seconds produces an image **valid for the secondary's state** yet older than data ACKed on the primary. Never infer the recovery point from the time the snapshot button was pressed.

## 33. Distributed Cluster Backup Coordinator

~~~mermaid
flowchart TD
    C["Backup coordinator"] --> H["Discover topology and health"]
    H --> CUT["Establish supported cut/checkpoint"]
    CUT --> A["Shard/node A"]
    CUT --> B["Shard/node B"]
    CUT --> D["Shard/node C"]
    A --> M["Manifest + checksums"]
    B --> M
    D --> M
    M --> S[("Encrypted independent storage")]
    S --> V["Verify chain and recoverability"]
~~~

The coordinator must handle mid-flight node failures, topology changes, partial completion, idempotent retries, and log retention. Mark **FULL BACKUP COMPLETE** only when every mandatory artifact is present and metadata matches.

If 8 of 9 shards succeed, the job may retain partial artifacts to resume, **but it must never declare a cluster-wide recovery point**.

## 34. Backup Verification Levels

1. **Job completed:** process exited without error.
2. **Files readable:** artifacts download, decompress, and decrypt.
3. **Chain complete:** base/incrementals/logs/metadata are all present.
4. **Engine restore succeeds:** compatible version restores cleanly.
5. **Business state valid:** records/invariants/queries are accurate.
6. **RPO/RTO met:** recovered to the required point within target time.

Checksums detect byte corruption. Cryptographic hashes/signatures can support integrity/provenance per policy. However, **valid checksums do not prove transactional consistency**. If an attacker can alter both backups and manifest hashes, independent storage/attestation is needed.

## 35. Restore Rehearsal: Verifying via Real Restores

A rehearsal:

~~~text
Choose recovery target T.
Provision isolated compatible engine/topology.
Retrieve backup chain, metadata and decryption keys.
Restore base image, replay logs to T.
Validate engine health, indexes, replicas, auth.
Run business reads, conditional writes and reconciliation.
Measure end-to-end recovery duration.
Store evidence, failure reasons and follow-up owners.
Securely destroy/retain isolated environment by policy.
~~~

Measure time-to-provision, transfer throughput, missing chunks, decryption issues, log replay, actual recovery point, index rebuilds, replication catch-up, and business readiness.

A backup created daily that has never been restored **lacks evidence of meeting RTO or business recovery correctness**.

## 36. MongoDB: `mongodump`, Oplog, and Coordinated Snapshots

MongoDB offers backup approaches depending on deployment:

- **Logical:** `mongodump` and `mongorestore` or provider tooling, covering supported databases/collections and metadata.
- **Logical + changes:** certain replica-set workflows combine oplog options/replay where supported; verify limits of `--oplog`, versions, DDL, and sharded topologies.
- **Physical:** storage snapshots/backup agents coordinating WiredTiger, logs, and topology.
- **Managed:** snapshots/PITR within service-committed recovery windows and consistency guarantees.

Never assume:

1. `mongodump` while the app continuously writes produces a global transaction snapshot across all collections.
2. The oplog never rolls over during a long logical dump.
3. A replica-set backup equals a full sharded cluster backup.
4. Copying a live WiredTiger directory is a valid backup.
5. A dump already includes cluster configs, secrets, users/roles, and all metadata needed for DR.
6. A partial collection restore needs no business reconciliation.

An **illustrative syntax reference to visualize the tool**, not a production runbook:

~~~text
mongodump --uri="<uri-provided-securely>" --out="/isolated/backup"
mongorestore --uri="<isolated-target-uri>" "/isolated/backup"
~~~

Never record credentials in command history or logs; use appropriate secure authentication mechanisms. These basic commands **do not automatically guarantee snapshot consistency, encryption, verification, or PITR**.

## 37. Cassandra: Per-Node SSTable Snapshots

Apache Cassandra provides SSTable snapshot workflows, commonly via `nodetool snapshot` per version. However:

- A single-node snapshot **is not a global consistent cut**.
- Schemas/keyspaces, token/rack/DC topology, replication factors, and data placement are required.
- Memtable/flush and commitlog semantics must follow snapshot tooling.
- A single replica does not automatically hold all writes ACKed across the cluster.
- Nodes snapshotted at different times can diverge under continuous writes.
- Restoring SSTables follows dedicated ingest/refresh/streaming procedures; do not just drop files into a live cluster.
- Repair, hinted handoff, tombstones/TTL, and consistency levels affect recovery outcomes.
- Replacing a node differs from standing up a new cluster from backups.

Large wide-column datasets can make logical full scans very expensive; physical snapshots are attractive, yet **completeness and read/write consistency across replicas must be explicitly designed**.

## 38. ScyllaDB: Do Not Assume It Is Identical to Cassandra

ScyllaDB shares a wide-column model and some SSTable/compaction concepts, yet **backup tools, APIs, formats, and restore protocols can differ by product and version**.

Determine:

- Supported native snapshot/backup tool.
- Node/shard/token layout and cluster-rebuild metadata.
- Whether incremental/PITR is supported in your edition/service.
- Impact of snapshots/copies on disk I/O and OLTP p99.
- TTL/tombstones, compaction, and replication behavior.
- Restoring into a new cluster vs. a running cluster.
- Schemas, encryption keys, and access privileges.
- Post-restore repair/streaming/reconciliation.

Do not mechanically run Cassandra commands on ScyllaDB. Test restores on your exact running version.

## 39. DynamoDB: On-Demand Backups, PITR, and Exports

With the managed DynamoDB service, users do not copy server data files directly. Approaches include:

- On-demand table backups and restores via provider API.
- PITR when enabled and the target lies within the recovery window.
- Export to S3 or supported export methods suitable for data workflows.
- Streams/event archives when rebuilding derived read models, not as a replacement for backup/PITR.

Questions:

1. Was PITR enabled before the incident, and does the recovery window cover the target?
2. Does restore create a new table or replace the existing table per API?
3. Which indexes, TTLs, Streams, IAM policies, tags, and capacity settings must be reconfigured?
4. Which types/metadata do backups/exports preserve?
5. Are KMS/IAM/S3 permissions configured for artifacts and restores?
6. Do Global Tables/multi-region setups require reconciliation or replication rebuilds?
7. How do application routing and endpoints change during cutover?
8. How do hot partitions/import throughput affect RTO?

**DynamoDB Streams retention does not mean infinite historical storage**, and export-to-object-storage is not a default transaction log for PITR.

## 40. Redis: RDB, AOF, and Role-Based Policy

Distinguish whether Redis is a cache or an authoritative datastore.

- If purely a **rebuildable cache**, backing up the durable NoSQL source and having a warm-up plan can matter more than backing up every cache key.
- If Redis holds unlosable state, design persistence/backups/replication to match business RPO.

Key concepts:

- **RDB:** point-in-time snapshot per Redis persistence mechanism.
- **AOF:** records operations per persistence policy, aiding restarts/recovery, yet **not automatically an immutable, independent backup**.
- **Replication:** accidental deletes/edits can propagate.
- **Offsite backup:** copying and verifying files in storage independent of the instance.

TTL/expiration can cause restored keys to behave differently based on elapsed time/expiry semantics. If Redis holds idempotency tokens, distributed locks, or session state, restoring an old snapshot can cause dangerous races/replays; use expiration/fencing/reconciliation per contract.

## 41. Elasticsearch/OpenSearch: Native Snapshots for Read Models

For search engines, **copying live shard directories directly** is generally not a supported backup path. Native snapshot/repository mechanisms coordinate index/segment metadata.

Check:

- Index/shard/cluster state and snapshot completeness.
- Repository IAM, encryption, and retention.
- Snapshot task status and partial failures.
- Templates, aliases, ingest pipelines, and security metadata per version.
- Index name collisions when restoring into the same cluster.
- Refresh/visibility, reindexing, and search query correctness.
- CDC lag relative to the NoSQL source.

Search indexes can recover from snapshots or **rebuild from authoritative NoSQL + CDC**. If rebuilding, ensure complete source replay, tombstone application, tenant policies, and bounded source read QPS.

## 42. HBase/Couchbase and Other NoSQL Systems: Transferable Principles

For HBase, Couchbase, graph databases, or other managed document services, never infer backup behavior from the label "NoSQL." Investigate:

- Native backup/snapshot APIs and consistency scope.
- Storage engine file formats and transaction logs.
- Sharding/partitioning/replication behavior.
- Cross-node coordination and online backup requirements.
- Full/incremental/point-in-time support.
- Index metadata, schemas, users/roles, and permissions.
- Version constraints on import/export/restore.
- Operational overhead, source I/O, and backup cost.
- Vendor support when backups fail or storage corrupts.

An abstraction layer like `backupAll()` must never obscure that engine A supports cluster snapshots with a cutoff while engine B only offers per-node filesystem snapshots. **Recoverability must be documented per engine and topology.**

## 43. Choosing Strategies by Data Class

| Data Class | Recovery Source | Backup Approach to Consider |
|---|---|---|
| Transaction Orders | Authoritative NoSQL, outbox | Native consistent backup + PITR/logs if needed |
| Product catalog | Source NoSQL | Logical export or physical backup depending on RTO |
| Search index | Derived from catalog/orders | Index snapshot or rebuild + CDC |
| Redis cache | Rebuildable | Source backup + bounded warm-up |
| Event store | Durable event log/archive | Log retention, copies, schema/version metadata |
| Reporting aggregates | Derived from immutable facts | Back up facts; rebuild aggregates or snapshot |
| User-uploaded files | Object storage | Object versioning/backups + DB reference reconciliation |
| Audit evidence | Tamper-resistant store | Immutability, controlled retention/keys |
| Config/secrets | IaC + secret manager | Versioned configs, encrypted key recovery |

A system may need **multiple strategies simultaneously**. What matters is linking recovery points and dependencies—not forcing every store onto a single tool.

## 44. Backups Must Be Independent of the Database's Failure Domain

Backups on the same disk/host/account as the source can be lost to disk failure, accidental deletion, ransomware, region outage, or compromised admin credentials. The **3-2-1** principle helps reason about multiple copies and out-of-domain copies; do not apply it mechanically without adapting to cloud-native setups.

Guardrails:

- Separate account/project/credentials and IAM.
- Offsite/cross-region copies per DR policy.
- Object versioning and immutability/WORM where appropriate.
- Backup jobs lack permission to delete all backups.
- Auditing for list/download/decrypt/delete/restore actions.
- Sufficient retention for base, incremental, and PITR log chains.
- Verify cross-region copies complete and decryption keys are available.

**In-progress backup replication does not mean an offsite copy is ready to restore.** Monitor the latest complete recovery point in both primary and DR storage.

## 45. Encryption, KMS, and Permissions on Backup Artifacts

Backups can hold complete historical/PII datasets, so access controls may need to be stricter than point-lookup APIs:

1. TLS for data transfer and backup APIs.
2. Encryption at rest for objects/volumes.
3. Key manager/KMS policies and decrypt auditing.
4. Separate download permissions from decrypt privileges.
5. Rotation/revocation while supporting valid historical backups.
6. JIT/approval workflows for privileged restores.
7. Never log plaintext secrets in manifests/logs/CLI arguments.
8. DR key availability if the primary region/identity service fails.
9. Retention/deletion aligned with privacy/legal policies.

A copy in region B is useless if the decryption key only works in failed region A. Restore drills must exercise **data + key + permissions + target** together.

## 46. Backups and Privacy Deletion: Do Not Resurrect Deleted Data

~~~text
T0: Snapshot contains customer profile.
T1: Authorized privacy deletion completed.
T2: Incident triggers restore from T0.
T3: Without suppression, old profile reappears.
~~~

Establish policies for deletion events/tombstones, a source of truth for privacy requests, and a suppression/reconciliation step **before opening the restored service**. Backup retention and legal holds may carry separate rules; do not assume every deletion mandates immediately rewriting every encrypted historical backup across all systems.

For derived stores/search/caches, also enforce deletion propagation during rebuilds. **Restoring to an older state is not a license to publicly serve previously deleted data.**

## 47. Metrics for Monitoring Backups and Restorability

| Metric | Question Answered |
|---|---|
| Latest successful backup | Did the latest job succeed? |
| Latest verified restorable point | Up to what point can we actually recover? |
| Last restore drill duration | What was the measured RTO? |
| Backup age/retention headroom | Are we breaching RPO or missing logs? |
| Artifact checksums/verification | Do bytes/chunks retain integrity? |
| Incremental chain completeness | Are any dependencies missing? |
| Partial shard/node counts | Did the backup cover full scope? |
| Snapshot COW storage growth | Is it creating capacity pressure? |
| Source read IOPS/CPU/p99 | Is the backup hurting OLTP? |
| Replica/CDC lag | Is lag making the recovery point stale? |
| Decrypt/access failures | Can keys and artifacts be used? |
| Cross-region copy lag | Is the DR copy ready? |
| Restore business mismatch count | Does recovery preserve invariants? |
| Security audit events | Are there out-of-policy downloads/deletes? |

Never equate **backup job success** with **verified restorable backup**. Critical alerts should track latest recoverable point age and chain health, not only failed backup commands.

## 48. Scheduling and Rate-Limiting Backups

Backups consume read units, disk, CPU, memory, and network egress, and can interfere with caches/compaction. Nightly schedules can still overlap with ETL, repair, TTL cleanup, or other backups.

Configure:

- Read ops/s and bytes/s caps.
- Per-node/partition concurrency limits.
- Batch/page sizes, retry budgets, and backoff.
- Disk/volume snapshot growth limits.
- Background job priority and ability to pause.
- Stop thresholds on OLTP p99, throttling, free disk, and replication lag.
- Log retention headroom so pausing does not break the recovery chain.

When the source shows overload, throttle/pause safely—while monitoring the **RPO trade-off** if backups slow down too long.

## 49. Backup Failure Matrix

| Incident | Why It Matters | Remediation Approach |
|---|---|---|
| Missing one shard | Incomplete cluster image | Do not mark complete; retry/repair |
| WAL/oplog gap | Cannot PITR across the gap | Use another archive/backup |
| Checksum mismatch | Corrupted artifact | Fetch another verified copy |
| Key decrypt denied | Backup unusable | Fix IAM/KMS per policy |
| Replica backup lag | Effective RPO is older | Pick valid source/cut |
| Incremental base deleted | Broken chain | Preserve dependencies/adjust restore target |
| Backup overloads DB | Degrades API SLOs | Throttle/pause source reads |
| Export pagination gap | Missing/duplicate records | Snapshot/CDC protocol, retries |
| Missing schema/indexes | Incorrect or very slow restore | Restore/rebuild metadata |
| DR copy incomplete | Region failover lacks full backup | Track/accelerate copy, do not mark ready |
| Restore test fails | No proof of recoverability | Open incident/task to fix workflow |
| Deleted PII resurrected | Privacy risk | Quarantine and run deletion reconciliation |

**Missing logs cannot be fixed by adding import workers; missing KMS keys cannot be fixed by disabling encryption.** Classify the root cause before acting.

## 50. Runbook A — Accidental Collection Delete While Source Still Accepts Writes

Suppose the `Orders` collection is deleted at 11:10. A full backup was taken at 00:00, and logs/PITR extend to 11:08. After 11:08, additional writes were ACKed.

Procedure:

1. **Contain:** stop further destructive commands; preserve audit and log evidence.
2. Identify deletion scope: collection, tenant, region, derived stores.
3. Verify backup chain, log range, and recovery target prior to the delete.
4. Compute RPO and **writes after target that may be missing**.
5. Provision an isolated target cluster with matching version/schema/keys.
6. Restore the full backup and replay logs up to the supported target.
7. Reconcile Orders, items, inventory reservations, and payment references.
8. Verify idempotency/outbox events/unknown outcomes.
9. Apply privacy suppression for validly deleted data.
10. Choose cutover/routing and merge newer writes per domain policy.
11. Monitor p99, errors, replication, CDC, and business outcomes.
12. Record actual RPO/RTO, incident notes, and controls to prevent accidental deletes.

Do not hastily overwrite live production if valid writes occurred after the recovery target; doing so can destroy even more valid data.

## 51. Runbook B — Single NoSQL Node Disk Failure

Suppose one Cassandra-like node loses its disk while other replicas remain healthy.

1. Determine whether this is **node replacement** or a full-cluster disaster.
2. Check healthy replicas, consistency/quorum, and source of truth.
3. Assess whether rebuilding from peers is safer/faster than restoring an image.
4. If using a physical backup, follow the engine's replace-node/bootstrap protocol.
5. Avoid duplicated node IDs or conflicting token ownership.
6. Restore disk permissions, certificates, and encryption keys.
7. Run required streaming/repair/anti-entropy.
8. Monitor disk, compaction, replication, and foreground p99.
9. Verify sample records/partitions and application queries.
10. Reintroduce the node to service under control and update backup metadata.

In a replicated cluster, restoring from backup is **not always the best node-recovery path**. Decide based on engine, surviving replicas, RTO, and integrity guarantees.

## 52. Runbook C — Backup Exists, Restore Is Slower Than RTO

Assumptions:

~~~text
Backup size:             12 TiB
Effective transfer:      250 MiB/s
RTO target:              2 hours
~~~

Data transfer lower bound:

\[
T\approx
\frac{12\times1024\times1024\ \mathrm{MiB}}
{250\ \mathrm{MiB/s}}
\approx 50{,}332\ \mathrm{s}
\approx 14\ \mathrm{hours}.
\]

This already far exceeds two hours even before decryption, log replay, index rebuilds, resync, verification, and routing.

Design options:

- Native snapshot restores/fast cloning if suitable.
- Higher storage/network/provisioning throughput.
- Parallel restores within engine limits.
- Warm standby/DR replicas **paired with independent backups**, never using replication as a backup substitute.
- Prioritizing recovery of critical functions first if business approves.
- Ensuring backup chains do not introduce excessive overhead.
- Running restore drills and adjusting architecture or RTO targets after risk review.

**A throughput-infeasible RTO must be caught before an incident.**

## 53. Runbook D — Restore Engine Runs, Yet Data Is Wrong

Situation:

~~~text
Backup job: SUCCESS
Restore engine: HEALTHY
Orders count: nearly matches source
Some Orders have no OrderItems
Reserved inventory total does not match confirmed Orders
~~~

Investigate:

1. Did the logical export use the same snapshot/read timestamp?
2. Were there read-page gaps/duplicates from concurrent updates?
3. Were shards captured at a single consistent cut?
4. Was the WAL/oplog chain complete through the target?
5. Did the import drop poison records or hit type mismatches?
6. Was related index/collection metadata missing?
7. Were there external payment/CDC/outbox effects outside the cutoff?
8. Were TTLs/deletes/tombstones mishandled?
9. Were counts/hashes compared at the **exact same recovery point**?
10. Can you re-restore to a different target or replay missing events?

If invariants cannot be proven, mark the restore **UNVERIFIED** and do not cut over merely because the service is Running. Matching approximate row counts does not guarantee valid business relationships.

## 54. Runbook E — Missing Link in Incremental/PITR Chain

Example:

~~~text
Base B0: complete
Increment I1: complete
Increment I2: MISSING
Increment I3: complete
WAL archive after I3: present
~~~

You cannot skip `I2`, combine `B0+I1+I3`, and hope for a valid image. Procedure:

1. Inspect the manifest/dependency graph and provider backup semantics.
2. Mark recovery points depending on `I2` as unavailable.
3. Search for verified copies/mirrors/object versions of `I2`.
4. Check encryption keys and byte integrity.
5. If `I2` cannot be found, identify the latest recovery point **not dependent on** `I2`.
6. Check if a synthetic full/new base is eligible.
7. Assess the RPO breach and notify the system owner.
8. Fix retention/lifecycle policies, cross-region copies, and alerts.
9. Drill restoring the chain after remediation.

Never alter a manifest to mark it "complete" when a dependency is actually missing.

## 55. Runbook F — Backups Overload Production

Suppose:

~~~text
Checkout p99:        150 ms -> 850 ms
Backup scan reads:     0 -> 15,000 ops/s
Source disk await:     4 ms -> 90 ms
Driver retries:       1.1x -> 2.5x
Backup copied:        35% of planned dataset
~~~

Actions:

1. Check correlation with the backup job and concurrent compaction/repair.
2. Protect user-facing SLOs: throttle/pause the backup cleanly with checkpoints and proper cancellation.
3. Curb retry storms while preserving write idempotency.
4. Measure disk/network/cache pressure and per-partition source load.
5. If backup snapshots pin logs/history, monitor retention/disk space while paused.
6. Never mark an incomplete backup as successful.
7. Evaluate reading from a replica/offload/export service as a safer option.
8. Apply multi-dimensional throttling: reads/s, bytes/s, per-shard concurrency.
9. Resume under quota while monitoring p99 and recovery-point age.
10. Update capacity plans, maintenance windows, and backup RPO alerts.

**Slowing down backups to protect transactions makes the recovery point older.** Monitor both risks and plan capacity increases or strategy changes if SLOs and RPO cannot both be met.

## 56. Decision Table: Logical, Physical, or Hybrid?

| Requirement | Approach Worth Considering | What Must Be Proven |
|---|---|---|
| Restore multi-TiB cluster with short RTO | Engine-native physical snapshots/PITR | Consistent scope, restore throughput, metadata |
| Export one collection for migration | Logical export | Type fidelity, schema, snapshot consistency |
| Rebuild search index | Source snapshot + CDC or index snapshot | No lost updates, tombstones, freshness |
| Roll back prior to destructive write | PITR/backup + logs | Target cut and complete chain |
| Restore a single tenant | Selective logical or isolated restore + merge | Dependencies, auth, no key collisions |
| Loss of entire region | Offsite backup + keys + IaC + runbook | Actual DR RPO/RTO |
| Redis is pure cache | Durable source + warm-up | Source capacity/miss path |
| Redis holds unique business state | Persistence + independent backups | Durability/restore correctness |
| Recover historical reporting | Event/fact archive + schemas | Complete history, deduplication |
| Ransomware defense | Immutable/isolated copies | Identity/delete separation |
| Replace one node in replicated cluster | Replica resync or engine-specific restore | Quorum, topology, integrity |

A strong strategy often **combines physical baselines, incremental/log replay, and selective logical exports**. Never force every data class into one method.

Questions before choosing:

1. What are the mandatory RPO and RTO?
2. Must we recover the whole cluster or just a collection/tenant?
3. What are the data size, write rate, shard count, and active transactions?
4. Does the engine offer native consistent snapshots and PITR?
5. Are we restoring to the same engine/version or do we need portability?
6. Is event history required or only current state?
7. What dependencies exist in external effects/outbox/attachments?
8. Do offsite copies and decryption keys survive region loss?
9. Did the most recent restore drill meet objectives?

## 57. Exercise A — Exporting Multiple Collections Under Concurrent Writes

Given:

~~~text
Orders/O1001 -> status CONFIRMED
OrderItems/O1001/1 -> SKU-A, qty=2

01:00 exporter reads Orders.
01:04 O1002 is created with two items.
01:07 exporter reads OrderItems.
01:10 backup completes.
~~~

Tasks:

1. Why might the two collections not come from the same snapshot?
2. Propose a consistent read timestamp or snapshot+CDC handoff.
3. What semantics must checkpoint S have?
4. How are inserts/updates/deletes during the scan handled?
5. How can retrying a page create duplicates?
6. How do full-state and delta CDC differ on replay?
7. Which TTLs/tombstones must be retained?
8. What schema versions, source positions, and checksums should the manifest record?
9. How should source read QPS/bytes/s be bounded?
10. How do you verify the `Order`–`OrderItems` invariant upon restore?
11. If the backup outlasts CDC retention, what should you do?
12. When must the job be marked INCOMPLETE?

## 58. Exercise B — Calculate RPO and RTO

Assumptions:

~~~text
Full backup cut:          00:00
Incrementals:             every 4 hours
PITR log complete until:  14:55
Incident time:            15:02
Restore start:            15:20
Service usable:           16:35
~~~

Tasks:

1. Calculate the data-loss window if restoring to 14:55.
2. Calculate observed recovery time from incident time.
3. Against RPO=5 minutes, is the target met?
4. Against RTO=90 minutes, is the target met?
5. Does a job completing at 00:30 mean a 00:30 cut?
6. If a log segment from 12:01–12:04 is missing, is PITR to 14:55 still guaranteed?
7. If an incremental base is lost, how do you inspect the dependency chain?
8. If the DR copy lags behind primary, does DR RPO differ?
9. How should a dashboard display the latest **verified** recovery point?
10. Propose a restore drill covering provisioning, replay, and validation.

**Hint:** 14:55 to 15:02 is 7 minutes; 15:02 to 16:35 is 93 minutes. The two numbers measure **two distinct criteria**.

## 59. Exercise C — Three Shards Snapshotted at Different Times

Assumptions:

~~~text
Shard A snapshot at 01:00:00
Shard B snapshot at 01:00:30
Shard C snapshot at 01:01:00

Transaction X begins 01:00:10
Transaction X commits 01:00:20
~~~

Requirements:

1. Why might independent snapshots lack a global consistent cut?
2. Why might wall-clock timestamps fail to reflect commit order?
3. How can a native coordinated backup help?
4. With only physical snapshots, what logs/metadata are needed for recovery?
5. If A does not see X yet B sees X, which invariant could break?
6. If the workflow is a saga, which pending state must be preserved?
7. Define recovery target T and the conditions data must satisfy.
8. Standing up a restore cluster requires which versions, identities, and keys?
9. How do you reconcile counts, versions, and multi-shard effects?
10. If one shard fails to finish its snapshot, what should the job status be?

## 60. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Approach |
|---|---|---|
| "Three replicas equal three backups" | Corruption/deletes replicate | Independent backups |
| "Having a snapshot means it's consistent" | Scope/cut may be undefined | Consistency contract |
| "Copying the folder is a proper physical backup" | Files reflect different states | Engine-supported backups |
| "Crash-consistent equals application-consistent" | External effects/flows differ | Recovery protocol/reconciliation |
| "Logical exports are always portable" | Types/schemas/indexes differ | Type-preserving restore test |
| "Exporting all pages is atomic" | Writes interleave between pages | Snapshot+CDC/consistent reads |
| "Full backup means physical backup" | Two orthogonal axes | Separate full/incremental from logical/physical |
| "Incremental equals CDC log" | Changed blocks differ from business events | Log semantics |
| "TTL rollback restores expired data" | Records were already deleted | Restore/replay |
| "Quorum replication gives a global snapshot" | Shard cuts differ | Coordinated snapshots |
| "Oplog/Streams keep infinite history" | Retention is finite | Backups/long-term archives |
| "Job success = restorable" | May lack keys/chunks/schemas | Restore rehearsal |
| "Valid checksum = valid business state" | Only checks byte integrity | Invariant reconciliation |
| "CompletedAt is the recovery cutoff" | Job start/end is not the cut | Manifest/checkpoints |
| "Hourly backups guarantee 1-hour RPO" | Jobs can fail or lag | Verified recovery point |
| "Fast backup means fast restore" | Import/index/log/rebalance are slow | Actual RTO drill |
| "Backing up only the DB is enough" | Attachments/outbox/configs/keys | Dependency inventory |
| "Secondary backups are always fresh" | May have replication lag | Checkpoint verification |
| "Adding workers always speeds restores" | Disk/network/quota limits | Benchmark bottlenecks |
| "Partial document restores are always safe" | Related invariants break | Domain reconciliation |
| "Encrypted backups are always usable" | Decrypt grants/keys may be lost | DR key testing |
| "Cross-region copies always complete" | Async copies lag | Verify remote chains |
| "Restoring old archives has no privacy risk" | Deleted PII can resurrect | Suppression/retention |
| "Search snapshots replace source backups" | Search is eventual/derived | Authoritative source |
| "Redis AOF is an immutable backup" | Logs can corrupt/be deleted with source | Protected independent copies |
| "One node snapshot suffices for a Cassandra cluster" | Node/replica scope only | Coordinated backups |

## 61. Self-Check Questions

1. At which data layer do logical and physical backups differ?
2. Which classification axis do full, incremental, and differential belong to?
3. Why does replication not replace backups?
4. How does RPO differ from RTO?
5. How does a recovery point differ from backup completion time?
6. What conditions does a crash-consistent snapshot require?
7. Why can multi-volume snapshots be invalid?
8. How does transaction-consistent differ from application-consistent?
9. How does a consistent cut relate to causal dependencies?
10. Why does snapshotting each shard separately not form a global snapshot?
11. How can a logical scan miss records during concurrent writes?
12. What checkpoint does a snapshot+CDC handoff require?
13. How are deletes, TTLs, and tombstones handled?
14. Can the latest document reconstruct full event history?
15. Why is type fidelity critical for money, UUIDs, and timestamps?
16. Do logical backups require schema/index/role metadata?
17. Why does a partial tenant backup need dependency closure?
18. How do you throttle backup load on the source?
19. Do checksums prove transactional consistency?
20. What happens if an incremental chain loses its base?
21. Why must PITR logs be contiguous from checkpoint to target?
22. How does a CDC log differ from a WAL/crash-recovery log?
23. How must physical restores handle node identities/topology?
24. How does backing up from a lagging secondary affect RPO?
25. Do COW snapshots still incur I/O/storage costs after creation?
26. When is replica resync preferable to restoring a node from backup?
27. Does a MongoDB logical dump automatically create a global sharded cut?
28. Is a Cassandra single-node snapshot enough to recover a cluster?
29. How does DynamoDB PITR differ from Streams?
30. How does Redis RDB differ from AOF?
31. When can a search index be rebuilt from a NoSQL source?
32. Which failure domain should backups live in to survive region loss?
33. How do you verify KMS key availability in DR?
34. How can restoring from old backups resurrect deleted PII?
35. Which metrics represent the latest verified recovery point?
36. Which phases must a restore drill measure?
37. Why can source p99 degrade while a logical backup runs?
38. What problems arise when backing up a source without its outbox?
39. What should you do before overwriting a live production DB receiving writes?
40. Which data tests prove `Order`–`OrderItems` alignment?
41. Why must "backup completed" be separated from "restore verified"?
42. How do you calculate a lower bound on restore transfer time?
43. When a WAL archive has a gap, how should RPO be reported?
44. Which unique constraints can a partial single-tenant restore violate?
45. Who must own backup, restore, KMS, and privacy suppression runbooks?

## 62. Summary: Backups Have Value When Data Is Restorable and Meaningful

**Logical backups** export data at the record/document level with metadata, making them convenient for selective recovery or migration while requiring attention to scan consistency, data types, and schemas/indexes. **Physical backups** preserve storage-engine images, which can benefit large datasets yet depend on checkpoints/WALs, coordinated volumes/shards, version compatibility, and topology-aware restores.

Both can be full or incremental, and both can become **inconsistent** if executed with the wrong protocol. A database-consistent image may still not be application-consistent with outboxes, brokers, object attachments, and payment effects. RPO/RTO must be proven via restore drills and business reconciliation, not merely a "backup enabled" badge.

A reliable workflow:

~~~text
1. Identify authoritative data, dependencies, RPO, and RTO.
2. Choose logical/physical and full/incremental per engine capabilities.
3. Define consistency scope and recovery cutoffs.
4. Coordinate snapshots and WAL/logs/CDC per supported protocols.
5. Preserve schemas/indexes, metadata, keys, and topology information.
6. Throttle backups to protect OLTP SLOs.
7. Protect artifacts and log chains in an independent failure domain.
8. Verify checksums, chain completeness, and decrypt permissions.
9. Test restores on isolated targets with compatible engines/versions.
10. Reconcile counts, versions, invariants, and deletion policies.
11. Measure actual RPO/RTO including provisioning, replay, and cutover.
12. Alert when the latest verified recovery point grows too old.
13. Update runbooks, retention, and security after every drill or incident.
~~~

**Core conclusion:** *A backup is only truly valuable when it lets you restore a meaningful data state, within committed time bounds, via a verifiable and repeatable sequence of steps.* Design consistency and recovery paths before optimizing backup speed or storage size.
