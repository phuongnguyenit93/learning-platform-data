# Evaluating Solution Limits and Recommending When to Migrate Storage Systems

File persistence can be a strong long-term choice when data, access patterns, and deployment topology match. An application running on a single node with one writer, well-defined record formats, atomic replacement, a journal, locking, and tested backups can serve real workloads without adding a database server. However, when writer counts, transaction requirements, query needs, availability targets, or growth rates change, the cost of operating a custom file store can outweigh its initial benefits.

Deciding to migrate storage systems should never be based solely on file count or disk usage. You must evaluate actual workloads, the semantics the application needs, limits of the current filesystem/backend, SLOs, RPO/RTO, and operational capacity. A new system solves problems only if it satisfies those requirements at acceptable total cost and risk.

This lesson builds an evaluation framework starting from a running file store, identifies signals that the solution has hit its limits, compares common migration targets, and plans a verifiable migration. The focus is knowing when to keep file persistence, when to add a complementary component, and when to migrate the primary source of truth.

## 1. Start from Workload and Data Contract

Before comparing technologies, describe what the application does with data. A file store typically supports several operation classes:

| Operation Group | Example | Characteristics to Measure |
|---|---|---|
| Record write | Create or replace profile | Frequency, size, p95/p99 latency |
| Read by ID | Open profile by key | Cache hit rate, file opens, latency |
| List/search | Filter by status, time | Files scanned, index size, latency |
| Update | Modify part of profile | Contention rate, lost updates, revisions |
| Event write | Append change to journal | Throughput, `force` latency, queue depth |
| Delete | Delete record or write tombstone | Recovery semantics and retention |
| Backup/restore | Snapshot store and restore | RPO, RTO, verification duration |

Next, write down the invariants the storage layer must enforce:

- Each ID maps to at most one current record.
- Concurrent updates never silently overwrite each other.
- Writes are acknowledged only per the published durability level.
- The journal has monotonically increasing sequences, and recovery identifies complete records.
- Indexes can be rebuilt or verified against the primary data source.
- Backups are restorable and satisfy RPO/RTO.
- Sensitive data is protected by appropriate permissions, encryption, and auditing.

This is the contract against which any new system is evaluated. Without knowing which invariants are currently preserved, moving to a database may merely relocate data without fixing root causes.

## 2. Understanding the Limits of File Persistence

File persistence has no single fixed capacity limit applicable to all applications. Practical limits depend on filesystem, hardware, backend, file count, directory size, caching, record layout, and workload. Key limits commonly emerge in the following areas.

### 2.1. Writer Count and Contention

A repository using a single-writer journal has an explicit commit order, yet all writes ultimately pass through one writer. When producers arrive faster than the writer can `force` data, queues grow. Once queues fill, the application blocks or rejects requests.

Group commit, record batching, buffering, and layout tuning can raise throughput. Yet these techniques do not remove the fundamental ceiling: a single journal has one sequential commit stream. If the workload needs multiple independent writers or concurrent multi-node writes, the architecture and protocol must change.

### 2.2. Multi-File Transactions

Atomic rename replaces a single file in one publication step, but does not provide atomic transactions across multiple files. If a business action must update a record, index, manifest, and journal, crashes can occur mid-way. The application must use journals, write-ahead logs, manifest generations, or recovery protocols to finish or roll back changes.

When many operations require cross-entity transactions, constraints, and rollbacks, custom implementation grows increasingly hard to maintain. That is a signal to evaluate a database with a transaction engine.

### 2.3. Queries and Indexing

Reading by ID from a deterministic path is straightforward. Querying across multiple attributes, sorting, pagination, combined filtering, and maintaining indexes add complexity. Index files can be rebuilt from records, yet still demand versioning, consistency, compaction, and bounded rebuild times.

When most engineering effort shifts to maintaining secondary indexes, query planners, uniqueness checks, and manual joins, a database can reduce total cost.

### 2.4. Multiple Processes and Multiple Nodes

`FileLock` and filesystem locks have provider-dependent semantics. Local filesystems, network filesystems, and volume drivers can differ in locking, cache coherence, rename, and `force`. A lock that works fine on a developer laptop may behave differently on NFS or a CSI volume.

When multiple replicas must write to the same data, a file store may require leader election, fencing tokens, shared filesystems, and failover procedures. If the backend cannot guarantee those semantics, a database/service with an explicit distributed protocol is usually more appropriate.

### 2.5. Durability and Recovery

`FileChannel.force` asks the provider to flush data, but creates neither replication nor backups. Filesystems, controllers, network mounts, and devices have distinct failure modes. A file store requires consistent snapshotting, journal recovery, off-domain backups, and restore drills.

If RTO is shorter than journal replay time, or RPO requires zero data loss across node/zone failures, you may need a storage backend with managed replication and failover.

### 2.6. Administration and Security

A file store requires managing permissions, ownership, encryption, key rotation, retention, auditing, capacity, inodes, cleanup, backups, and restores. As environments or teams multiply, manual permissions and operations become risky.

Managed databases provide some of these capabilities, yet introduce IAM configuration, networking, backups, patching, migrations, connection pooling, and service costs. Never assume moving to a database eliminates operational work.

## 3. Measure Before Concluding

Do not decide based on a single measurement or a low-traffic day. Collect metrics across peak hours, batch cycles, deployments, and backups.

| Metric | How to Measure | Question to Answer |
|---|---|---|
| Write p50/p95/p99 | Submit to durable acknowledgement | Does it breach SLO? |
| Read p50/p95/p99 | By query type | Which queries are slow and why? |
| Queue depth | Queue length over time | Is the writer keeping up with producers? |
| Queue wait time | Time spent waiting before writer processes | Does backpressure occur frequently? |
| Force latency | File/segment `force` duration | Is the backend the bottleneck? |
| Lock wait/conflict | Lock wait time and failure rate | Is there cross-process contention? |
| File count and directory size | File count, directory footprint | Are metadata ops slowing down? |
| Index rebuild duration | Time to rebuild indexes | Does recovery breach RTO? |
| Backup duration/age | Backup time and backup age | Are RPO/RTO met? |
| Restore duration | Start until readiness | Can we restore within deadline? |
| I/O errors/corruption | Exceptions, checksum mismatches, read-only | Are there backend reliability issues? |
| Storage growth | Bytes/day and projection | When will capacity run out? |

Tag metrics with storage identity, operation type, and sequence. Never log sensitive payloads. Separate queue wait, encoding, write, `force`, and projection updates to locate the real bottleneck.

### 3.1. Using SLO, RPO, and RTO as Criteria

- **SLO latency:** maximum latency reads/writes should satisfy at the chosen percentile.
- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time or sequences.
- **RTO (Recovery Time Objective):** maximum time to restore service after an outage.
- **Availability objective:** required uptime over a defined period.

For instance, if the requirement is near-zero RPO for single-node failure, files on a local disk alone are insufficient. If RTO is a few minutes yet journal replay takes hours, you need more frequent snapshots, log segmentation, or a backend with faster recovery.

There is no universal file-count, capacity, or latency threshold for switching to a database. Thresholds must derive from SLOs, growth, failure domains, and costs accepted by the organization.

## 4. Signals That a File Store Has Reached Its Limits

A single signal rarely mandates switching storage systems. Look for recurring trends and identify root causes:

1. **Queues chronically full:** producers exceed commit capacity even after batch/`force` tuning.
2. **Rising lock contention:** multiple processes or replicas wait on one writer, causing timeouts.
3. **Complex transactions:** single business flows mutate multiple records requiring cross-record atomicity.
4. **Growing query complexity:** custom indexes are hard to maintain or take too long to rebuild.
5. **Unmet failover needs:** shared filesystems lack required lock/rename/force guarantees.
6. **Recovery breaches RTO:** journals grow too long or backups cannot restore within target time.
7. **Unmet RPO:** current snapshots/replication do not protect the required failure domain.
8. **Rising operational toil:** frequent incidents from permissions, capacity, corruption, cleanup, or migrations.
9. **Insufficient audit/authorization:** need transaction logs, roles, row-level policies, or centralized auditing.
10. **Unpredictable growth:** capacity, inodes, or scan durations outpace administrative capability.

Before deciding, inspect fixable issues inside the file store: undersized queues, per-record `force` instead of group commit, too many files in one directory, missing indexes, uncompacted records, unpinned backups, or misconfigured storage volumes.

## 5. Distinguishing Tuning Problems from Storage-Engine Problems

| Symptom | File Store Can Be Tuned When | Evaluate Migrating Systems When |
|---|---|---|
| Slow writes | `force` policy, batching, or layout is suboptimal | Single writer still misses throughput after tuning |
| Slow reads | Missing rebuildable indexes or caches | Multi-dimensional queries, joins, and complex pagination are needed |
| Growing queues | Brief producer bursts can use backpressure | Sustained load exceeds a single writer's capacity |
| Multiple writers | Single process with stable locks | Multiple nodes must write concurrently |
| Slow crash recovery | Snapshots/segments are unoptimized | RTO is lower than feasible recovery time |
| Transaction failures | Actions touch a single file | Multi-record/multi-file transactions are routine |
| Storage full | Retention/compaction is misconfigured | Growth outpaces capacity or cost of current backend |
| Difficult backups | Lacking snapshot barriers and restore drills | Higher-SLA managed replication/backups are required |

The decision hinges on semantics and SLOs, not a gut feeling that a newer technology is more modern.

## 6. Choosing a Storage Target by Workload

No single replacement fits all scenarios. An application can combine multiple layers: a database for metadata/transactions, object storage for large blobs, and a search index for text queries.

### 6.1. Staying on File Persistence

Appropriate when:

- One process or one active writer manages the store.
- Data is primarily read/written by ID or appended sequentially.
- Transactions stay within one file or have explicit journaling/recovery.
- Complex query engines are unnecessary.
- The backend filesystem has verified semantics.
- Current snapshots, journals, and backups meet RPO/RTO.
- The team can operate and test the file store.

Improve it with segment rotation, group commit, rebuildable indexes, snapshots, record size limits, queue backpressure, and automated backups.

### 6.2. Migrating to an Embedded Database

SQLite or another embedded database fits when:

- The application still runs primarily on one machine or one active instance.
- Multi-record ACID transactions are required.
- Queries, indexes, constraints, and uniqueness are needed.
- You do not want to maintain custom journals, indexes, and recovery protocols.
- Database files sit on a local filesystem with supported semantics.

Embedded databases do not automatically solve multi-host concurrent writers. Check locking modes, journal/WAL modes, backup APIs, busy timeouts, and supported filesystems. Never place database files on network filesystems unless the vendor guarantees required semantics.

### 6.3. Migrating to a Relational Database Server

PostgreSQL, MySQL, or an equivalent relational DBMS fits when:

- Multiple instances must read/write the same data.
- Transactions span multiple entities.
- Rich constraints, joins, queries, and indexes are needed.
- Replication, failover, point-in-time recovery, or managed backups are needed.
- The team can manage connection pools, schema migrations, security, and monitoring.

A database server adds network latency, connection management, schema lifecycles, query tuning, backup policies, and infrastructure costs. Load-test and failover-test on realistic configurations.

### 6.4. Moving Large Blobs to Object Storage

Object storage suits large files, immutable artifacts, images, documents, and backups:

- Data is accessed by object key.
- Versioning, lifecycle policies, encryption, and replication may be required.
- POSIX directory trees or random in-place updates are unnecessary.
- Metadata and business relationships live in a separate database.

Object storage typically lacks filesystem semantics such as atomic rename or `FileLock`. Design around `PUT` object, version IDs, conditional writes/`ETag`, and manifests. Never assume object storage drops in directly for a `Path`.

When combining object storage with a database, the two do not share a single transaction. A safe workflow uploads the blob under an immutable object key, verifies version/checksum, and then commits metadata referencing that object in the database. If the database commit fails, the unreferenced object becomes an orphan handled by lifecycle cleanup. On deletion, commit the tombstone/metadata first and delete the blob via retention or an asynchronous job. Build retries and reconciliation in both directions.

### 6.5. Using Distributed Key-Value or Wide-Column Stores

Appropriate when:

- Access is primarily by key/partition key.
- Datasets are large and need multi-node partitioning/replication.
- Query patterns are well-defined with few joins.
- Consistency can be modeled per partition or per system API.

Evaluate partition keys, hot keys, consistency levels, transaction scopes, TTLs, tombstones, repair, and operational cost. A distributed key-value store does not replace a relational database if business logic relies heavily on joins and constraints.

### 6.6. Using Logs/Brokers for Event Streams

Message brokers or distributed logs fit when needing:

- Multiple independent consumers.
- Event streaming with retention and replay.
- Partition ordering and consumer offsets.
- Decoupling producers from multiple downstream systems.

Brokers are not necessarily databases for querying current state. Applications usually still need materialized views or a database for queries. Define delivery semantics, idempotent consumers, retention, replay, and dead-letter handling.

### 6.7. Using Search Engines for Search

Search engines suit full-text search, relevance ranking, faceting, and analytical queries. Treat them as projections rebuildable from the primary data source, since indexes may be eventually consistent and do not replace the transactional source of truth.

## 7. Comparison Matrix

| Criterion | File Store | Embedded DB | Relational DB Server | Object Storage | Distributed KV/Log |
|---|---|---|---|---|---|
| Initial operations | Low to moderate | Low to moderate | Moderate to high | Moderate | High depending on service |
| Multi-writer | Must coordinate manually | Limited by engine | Built-in transactions/concurrency | Per object API | Per partition/protocol |
| Multi-record transactions | Custom-built | Yes | Yes | Usually no | Product-dependent |
| Complex queries | Custom indexes | SQL/engine queries | Strong SQL | Not primary goal | Limited by data model |
| Large blobs | Possible, hard to optimize | Not ideal | Usually not ideal | Very well suited | System-dependent |
| Replication/failover | Custom or volume-dependent | Usually limited | Available per config | Usually native backend feature | Core capability |
| Portability | High with standard NIO, semantics vary | Moderate | Engine-dependent | API-dependent | Service-dependent |
| Recovery | App-managed journal/snapshot | Engine-managed + backups | Engine/backup/PITR | Versioning/replication | Per protocol/retention |

This table is directional, not a benchmark. A managed backend can reduce operational toil while introducing service lock-in; a well-engineered file store can be simpler and more reliable than a poorly operated database server.

## 8. Weighted Decision Matrix

To avoid choosing by preference, score each option against common criteria. Example scale:

- 1: does not meet or requires major workarounds.
- 2: partially meets, high risk.
- 3: meets with additional configuration/operations.
- 4: meets well.
- 5: naturally suited to the workload.

Assign weights reflecting requirement priority:

| Criterion | Example Weight |
|---|---:|
| Durability and recovery | 5 |
| Transactions/concurrency | 5 |
| Access patterns/queries | 4 |
| Availability/failover | 4 |
| Latency/throughput | 4 |
| Operational cost | 3 |
| Portability | 2 |
| Total cost | 3 |

Total score can be computed as:

\[
\text{Score} = \frac{\sum_i w_i s_i}{\sum_i w_i}
\]

Where \(w_i\) is the weight and \(s_i\) is the option's score. Never let a weighted score mask a mandatory requirement: if an option fails RPO or lacks required transactions, disqualify it regardless of high total score.

### 8.1. Illustrative Scoring Example

Suppose an application needs multiple instances writing concurrently, multi-record transactions, multi-attribute queries, and low RPO. The table below only illustrates the reasoning; real scores must come from benchmarks and team capabilities:

| Criterion | Weight | File Store | Embedded DB | Relational DB |
|---|---:|---:|---:|---:|
| Durability/recovery | 5 | 3 | 4 | 4 |
| Transactions/concurrency | 5 | 1 | 3 | 5 |
| Queries | 4 | 1 | 4 | 5 |
| Availability/failover | 4 | 1 | 2 | 4 |
| Latency/throughput | 4 | 3 | 4 | 4 |
| Operations | 3 | 3 | 4 | 3 |
| Portability | 2 | 4 | 4 | 3 |
| TCO | 3 | 4 | 3 | 3 |

Using the formula above, the illustrative weighted averages are 2.30 for file store, 3.47 for embedded database, and 4.03 for relational database. This reflects only the example's assumptions, not a universal benchmark. The file store is disqualified immediately anyway for failing mandatory multi-writer and failover requirements, despite low operational cost. A relational database is a strong candidate if the team can operate it and benchmarks confirm SLOs.

## 9. Example Evaluation of a Running File-Store Application

Suppose a customer profile service uses:

- One record file per profile with a stable ID.
- An append-only journal with sequences and checksums.
- One writer thread assigning sequences and forcing via group commit.
- Periodic snapshots to shorten replay.
- A status index rebuilt from the journal.
- One active instance running on a persistent volume.

Initially, the workload involves only reads by ID, profile updates, and occasional batch imports. The file store is simple, backups are easy, and RPO/RTO are met. A year later, the product adds:

- Six replicas needing to update profiles concurrently.
- A single action that must update profile, credit limit, and audit record together.
- A dashboard filtering by status, region, time, and sorting.
- Writer queues saturating during peak hours.
- Journal recovery approaching RTO.

These changes are not just volume growth. They alter transaction boundaries, topology, and access patterns. Tuning group commit can lower latency yet cannot create multi-entity transactions or safe multi-writer coordination. A relational database server becomes a logical target for metadata and transactions; object storage can hold large attachments. A search engine is needed only if full-text/faceted queries exceed database capabilities.

If the only change were growing attachment sizes while profiles remain read-by-ID and the journal writer still meets SLOs, you could keep metadata in the file store and move blobs to object storage. Migrating the entire system is not always necessary.

## 10. Can the File Store Scale Further Before Migrating?

Several improvements can extend file persistence's lifespan:

- Use group commit with bounded batch sizes and timeouts.
- Split journals into segments to avoid a single unbounded file.
- Take snapshots at sequence barriers.
- Use versioned indexes with rebuild paths.
- Partition by tenant/key with one writer per partition.
- Offload large blobs to object storage while keeping metadata in the file store.
- Add rebuildable caches for read-heavy workloads.
- Optimize directory layouts to avoid huge single directories.
- Reduce unnecessary fsyncs without dropping durability below contract.
- Separate backups, compaction, and cleanup from the critical write path.

These optimizations help when bottlenecks lie in the implementation. When core needs shift to multi-writer transactions or complex relational queries, piling on custom layers increases risk and delays the right architectural move.

## 11. Preparing Migration: Inventory and Data Contract

Before migrating, build an inventory:

| Item | What to Record |
|---|---|
| Entity/record | ID, schema version, size, lifecycle |
| Journal | Segments, sequence ranges, checksums, event types |
| Snapshot | Checkpoint sequence, format, checksum |
| Index | Rebuildable or not, authoritative source |
| Tombstones | Deletion representation and retention |
| Idempotency | Operation IDs and deduplication retention window |
| Revisions | Optimistic concurrency/versioning |
| Metadata | Store ID, format version, generation |
| Security | Encryption, access control, key ownership |
| Backups | Latest copy, restore evidence, RPO/RTO |

Define the data contract between source and target: mandatory fields, null semantics, time zones, numeric precision, encodings, enum mappings, ID stability, versioning, and deletion rules. Never use filenames as keys if filenames can change; migrate explicit logical IDs.

Reconcile business invariants rather than merely counting files. For example: active profile counts per status, sum of amounts per currency, unique operation ID counts, and highest revisions.

## 12. Choosing a Migration Strategy

Three primary strategies:

| Strategy | When Appropriate | Key Risks |
|---|---|---|
| Offline/big-bang | Small dataset, maintenance window available | Downtime, failed cutover |
| Snapshot + tail replay | Large dataset, short downtime | Requires exact watermark and replay |
| Incremental/strangler | Data can move group by group | Dual-read/write and routing complexity |

### 12.1. Offline Migration

1. Stop accepting new writes.
2. Drain the writer queue and `force` the journal.
3. Record the final checkpoint `K`.
4. Export snapshot and records through `K`.
5. Import into the target.
6. Verify counts, checksums, and invariants.
7. Switch the application to the target.
8. Open traffic and monitor.

This is the simplest way to guarantee zero deltas arise during copy, provided downtime fits within the maintenance window.

### 12.2. Snapshot Plus Tail Replay

For minimal downtime:

1. Select a committed sequence watermark `K`.
2. Capture a consistent snapshot at `K`.
3. Copy baseline data to the target.
4. Meanwhile, the source keeps accepting writes and appending to the journal.
5. Replay events from `K+1` to a newer watermark.
6. Pause writes briefly, drain queues, and `force` source at sequence `M`.
7. Replay remaining events through `M`.
8. Verify target has applied through `M`.
9. Fence the source writer and switch reads/writes to the target.

Watermarks must represent durable committed sequences, not allocated-but-unforced sequences. Targets must apply events idempotently so post-crash replays never create duplicates.

### 12.3. Strangler Migration

Move tenant by tenant or partition by partition:

- A routing layer decides which tenants remain on the file store and which use the target.
- Each partition has one explicit owner.
- Each migration tracks its own watermark.
- Read paths can shadow-read and compare results.
- Cut over a partition only once the target satisfies invariants.

Never update the same entity through two independent writers. If dual-write is unavoidable, use an outbox/journal as the source of truth with idempotent consumers; avoid two non-transactional writes hoping both always succeed.

## 13. Avoiding Inconsistent Dual-Writes

Dangerous pattern:

~~~text
write file store
write database
return success
~~~

If the process crashes after the first step, the file store and database diverge. Reversing the order merely reverses the failure mode.

Safer alternatives:

1. **Single source of truth + asynchronous replication:** commit to the primary source, append an event/outbox entry inside the same durability boundary, and let workers apply events to the target idempotently.
2. **Write freeze + snapshot + tail replay:** fits cutovers allowing a brief write pause.
3. **Target-supported transactional dual-write:** use only when an actual transaction spans both stores; never assume one exists.

During migration, explicitly document which system is the source of truth at every stage. Once the target accepts writes without reverse sync, rolling back to the source can lose new writes.

## 14. Snapshot and Replay Pipeline Example

Suppose the journal has contiguous sequences and the target supports idempotent upserts by operation ID:

~~~text
1. Freeze checkpoint K
2. Export snapshot at K
3. Import records to target
4. Replay events where sequence > K
5. Compare source and target at watermark M
6. Stop source writer and capture final watermark N
7. Replay M+1..N
8. Fence source and switch traffic
~~~

Pseudocode:

~~~java
long baseSequence = source.createConsistentSnapshot();
target.importSnapshot(source.exportSnapshot(baseSequence));

long replayedThrough = baseSequence;
while (replayedThrough < cutoverWatermark) {
    List<JournalEvent> batch =
        source.readEventsAfter(replayedThrough, 1_000);
    if (batch.isEmpty()) {
        break;
    }
    target.applyIdempotently(batch);
    replayedThrough = batch.get(batch.size() - 1).sequence();
    checkpointStore.save(replayedThrough);
}
~~~

This pseudocode outlines progression. `createConsistentSnapshot` must capture a consistent projection and sequence barrier; `applyIdempotently` must handle duplicate operations/events; and migration checkpoints must persist durably so workers resume after restarts.

When deletions exist, delete/tombstone events must also replay. Never copy only files existing at export time, as doing so can resurrect records deleted during migration.

## 15. Shadow Reads and Result Verification

Before shifting read traffic, read in parallel:

1. Real requests read from the source.
2. A shadow query reads the target with identical key/criteria.
3. Compare normalized results.
4. Emit mismatch metrics; never return shadow results to users.

Never shadow-write business mutations while the target is not the owner. Rate-limit and load-cap shadow reads so they do not overload the target.

Verification checks:

- Record counts by partition and status.
- Record-level or batch-level checksums.
- Sequence high-water marks.
- Per-entity revisions/versions.
- Business aggregations (sums/counts/groups).
- Tombstones and deletion semantics.
- Curated sample IDs.
- Query pagination and sort ordering.
- Idempotency outcomes for processed operations.

Classify mismatches: missing records, duplicates, stale revisions, field mapping errors, time-zone/precision mismatches, index lag, or query bugs. Never cut over with unexplained mismatches.

## 16. Cutover and Rollback

Cutover runbooks must specify owners, freeze times, go/no-go criteria, and fallback steps.

### Pre-Cutover Go/No-Go

- Target applied through the final source watermark.
- Counts, checksums, and invariants pass.
- Target read/write latency meets SLOs.
- Target backup exists and test-restore passed.
- Permissions, encryption, auditing, and alerts are operational.
- Connection pools, rate limits, and capacity are tested.
- Source is fenced against accepting post-cutover writes.
- Rollback plan exists with explicit understanding of post-cutover write implications.

### A Crucial Truth About Rollback

Rolling back code images or configuration does not roll back data. Once the target accepts new writes, the old source lacks them. Three options exist:

- Maintain a write freeze until target stability is confirmed.
- Reverse-sync target back to source using an idempotent protocol and watermarks.
- Accept read-only rollback, keeping the target as source of truth and fixing issues forward.

Decide before cutover. Never promise "rollback in minutes" without a concrete mechanism to bring new data back.

## 17. Retain File Store as Backup or Decommission?

Post-cutover, keep the source read-only during a retention window for reconciliation or rollback. Ensure you:

- Fence the old writer.
- Define retention period and owner.
- Encrypt, restrict access, and control PII.
- Prevent the application from accidentally writing back to the source.
- Back up the source per policy if needed.
- Delete only after retention, audit, and restore obligations conclude.

A read-only file store does not substitute for an independent backup. If source and backup share a volume or failure domain, one failure can destroy both.

## 18. Evaluating Total Cost of Ownership (TCO)

Compare costs over the same horizon, such as 12 or 36 months:

| Cost Category | File Persistence | Alternative System |
|---|---|---|
| Compute/storage | Volumes, nodes, IOPS | Instances/services, storage, IOPS |
| Engineering | Journals, locks, indexes, recovery, tooling | Schemas, queries, migrations, client integration |
| Operations | Backups, restores, capacity, incident response | Patching, replication, failover, monitoring |
| Reliability | Self-testing filesystem semantics | SLA/provider limits and service tuning |
| Security | Self-managed permissions, keys, auditing | IAM, networking, database roles, key management |
| Migration | None if staying | Export/import, dual-run, downtime, verification |
| Vendor/platform | Lower with standard filesystems | Can increase service dependency |

Do not compare storage price per GB alone. Include engineering hours, incident handling, downtime, backup retention, egress, licensing, on-call load, and training costs.

## 19. Decision Workflow

A practical workflow:

1. Document the data contract and invariants.
2. Collect peak-hour workload metrics.
3. Map against SLO, RPO, RTO, and failure domains.
4. Separate configuration bottlenecks from architectural limits.
5. List at least two options, including keeping the file store.
6. Eliminate options failing mandatory requirements.
7. Benchmark representative workloads on remaining candidates.
8. Estimate TCO and operational risks.
9. Run a proof of concept with anonymized data.
10. Draft the migration/rollback plan before finalizing technology choice.

Decision records should capture context, choice, alternatives considered, rationale, assumptions, metrics, risks, owner, and revisit triggers. Revisit triggers may include more writers, stricter RPO, sustained queue saturation, or recovery exceeding RTO.

## 20. Evaluation Practice Exercise

A profile service runs one JVM on one persistent volume using:

- One record file per profile.
- An append-only journal with sequences and checksums.
- One writer thread with a bounded queue.
- Batched group commit.
- Daily snapshots.
- Indexes rebuilt at startup.
- Nightly backups to another failure domain.

New product requirements:

1. Three application instances must update profiles concurrently.
2. One business flow must update both profile and credit limit in a single transaction.
3. Dashboards filter across multiple attributes and need p95 under 150 ms.
4. RTO drops from 2 hours to 10 minutes.
5. Attachment data grows rapidly and is mostly read as whole files.

Complete these steps:

**Step A — Identify Problems**

- Classify which requirements involve concurrency, transactions, queries, recovery, and blob storage.
- Identify which requirements the current file store can meet via optimization.
- Identify which requirements demand new semantics.

**Step B — Choose Architecture**

Evaluate at least three options:

- Keep the file store and partition by tenant.
- Move metadata/transactions to a relational database and blobs to object storage.
- Run an embedded database per instance with custom replication.

State clearly which options are disqualified and why. Never choose on total score alone if a mandatory requirement is violated.

**Step C — Propose Migration**

- Select snapshot sequence `K`.
- Define how the journal replays after `K`.
- Design idempotency and tombstones.
- Set shadow-read and go/no-go conditions.
- Define the source of truth before, during, and after cutover.
- Draft a rollback path when the target has already accepted new writes.

**Step D — Define Evidence**

List metrics, checksums, counts, and invariants to verify. Specify who signs off and when the old source may be deleted.

## 21. Sample Conclusion for the Practice Exercise

A sound recommendation might be:

- Use a relational database as the source of truth for metadata, profiles, limits, and multi-record transactions.
- Move large attachments to object storage, storing object keys/versions in the database.
- Keep a journal or outbox at the database transaction boundary to emit downstream events.
- Add a search index as a projection if dashboard/full-text queries require it.
- Retain the old file store read-only during reconciliation and the rollback window.

Rationale: the new requirements center on multi-writer concurrency, multi-entity transactions, and multi-attribute queries. Databases provide these natively more safely than expanding a custom file-store protocol. Object storage fits immutable blobs. An outbox guarantees events emit only from committed transactions while idempotent consumers handle replay.

When uploading attachments, generate an immutable object key and upload first; commit the database reference only after verifying object version/checksum. If the metadata transaction fails, a reconciliation job cleans up orphaned objects after a retention delay. On profile deletion, write a database tombstone first and delete blobs asynchronously per policy so metadata never points to missing objects.

This proposal still requires benchmarking with representative data, backup/restore testing, and confirming database operational readiness. If the organization cannot operate a database server, a managed service can be chosen with corresponding cost/dependency trade-offs accounted for.

## 22. Common Poor Decisions

| Decision | Why Risky | Better Approach |
|---|---|---|
| Switching to DB solely due to high file count | File count alone does not prove bottleneck | Measure metadata latency, lookups, and directory layout |
| Keeping file store despite needing multi-writer transactions | Custom protocols escalate complexity and risk | Choose an engine with fitting transaction/concurrency guarantees |
| Dual-writing file and DB then returning success | Crashes can diverge the two stores | Pick one source of truth, outbox, or snapshot + replay |
| Copying files while writer runs without a barrier | Snapshots can miss or tear records | Capture at a sequence watermark |
| Comparing only total record counts | Same count can mask altered content | Checksums, revisions, invariants, and sample reads |
| Rolling back code without data | Target already accepted new writes | Reverse sync or forward-fix |
| Deleting source right after cutover | Loses evidence and recovery path | Retain read-only per defined retention |
| Treating object storage like a filesystem | Lacks equivalent rename/lock semantics | Use object versions and conditional operations |

## 23. Pre-Approval Storage Migration Checklist

- Workload and access patterns have been measured.
- Data contract, invariants, and transaction boundaries are documented.
- SLOs, RPO, RTO, and failure domains are explicit.
- Configuration bottlenecks are distinguished from architectural limits.
- Continuing with the file store has been evaluated.
- The new target meets every mandatory requirement.
- Benchmarks use representative data and concurrency.
- TCO covers engineering, operations, and migration.
- Source of truth at each stage is defined.
- Snapshot/watermarking and tail replay have been tested.
- Idempotency, tombstones, and revisions are preserved.
- Shadow-read mismatches are explained.
- Target backup/restore has been tested.
- Cutover has an owner, go/no-go criteria, and a rollback plan.
- Old source is fenced with a retention/cleanup policy.
- Metrics and a decision record exist for future review.

## Conclusion

Keep file persistence when workloads suit key-based access or sequential appends, a single writer satisfies load, transactions have clear boundaries, and backup/recovery meets RPO/RTO. Tune queues, group commits, indexes, segments, and snapshots when bottlenecks lie in the implementation. Evaluate migrating systems when core needs shift to multi-writer concurrency, multi-record transactions, complex queries, multi-node failover, or recovery faster than a file store can sustain. Pick targets matching data models and workloads: embedded databases for local transactions, relational databases for multi-writer and relational integrity, object storage for blobs, distributed KV/logs for partitioned access or event streaming, and search engines for query projections. Migrations require explicit sources of truth, watermarks, idempotent replay, invariant checks, fenced cutovers, and rollback plans accounting for new writes. Good decisions rest on metrics and the semantics you must protect, not on raw data size or technology trends.
