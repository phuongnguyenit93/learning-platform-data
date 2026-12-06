# Write Costs from Indexes, Replication, and Durability Guarantees

## 1. What Does a NoSQL Write Actually Have to Do?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access document, key-value, wide-column, and graph models via MongoDB, Redis, Cassandra, and Neo4j while weighing indexes, consistency, transactions, scaling, and error handling. The **Performance** chapter asks a key question: **why can the same payload and write count yield vastly different latency, throughput, disk usage, and fault tolerance?**

A Java method looks simple:

~~~java
repository.save(order);
~~~

Underneath, the engine may have to:

1. Check permissions and write preconditions.
2. Locate the target document, row, key, node, or partition.
3. Apply the change to the primary data structure.
4. Update one or more indexes.
5. Append to a write-ahead log, journal, commit log, or transaction log.
6. Create/synchronize replicas according to topology and consistency/write concern.
7. Wait for acknowledgments from disk, replicas, or consensus protocols per policy.
8. Emit change events and maintain caches, projections, or materialized views.
9. Perform deferred background work such as compaction, segment merges, checkpoints, garbage collection, and snapshots.

Not every backend performs all nine steps, not every step happens synchronously before ACK, and terminology/paths vary by engine. Therefore, <code>save()</code> returning success never automatically means "all data is durable on every replica and visible to every query."

### 1.1. Lesson Objectives

After this lesson, learners can:

- Distinguish **write latency**, **write throughput**, **write amplification**, **storage amplification**, and **replication lag**.
- Quantify the cost of adding an index, a replica, or stronger durability guarantees.
- Compare typical write paths across MongoDB, Cassandra, Redis, Neo4j, DynamoDB, and specialized stores.
- Separate commit/acknowledgment, visibility, durability, replication, and failover behavior.
- Explain how batch size, concurrency, payload size, and partition/index design drive p95/p99.
- Choose write concern/consistency based on **RPO, RTO, and business invariants**, not merely fast write benchmarks.
- Build fair A/B benchmarks measuring individual changes against baselines under controlled conditions.
- Design Java applications that handle post-commit timeouts, idempotent retries, and partial write failures.
- Spot side effects: index hot spots, secondary-index lag, compaction debt, disk saturation, and backpressure.
- Produce capacity budgets, operational checklists, and reproducible test suites.

### 1.2. Running Example

An Order Service writes an order:

~~~json
{
  "tenantId": "tenant-a",
  "orderId": "order-7001",
  "customerId": "customer-42",
  "createdAt": "2026-11-29T08:00:00Z",
  "status": "NEW",
  "totalCents": 125000,
  "version": 1
}
~~~

The application must look up by <code>tenantId + orderId</code>, list by customer and time, process status updates, and prevent duplicate <code>orderId</code>s. Adding many indexes for fast queries means every insert/update maintains multiple auxiliary structures. Requiring durable acknowledgment from a majority of replicas can raise ACK latency while reducing data-loss risk on a single-node failure per configured semantics. No single choice fits every order type and load profile.

## 2. Five Concepts Never to Conflate

| Concept | Question | Unit / observation |
|---|---|---|
| Write latency | How long does one operation take from caller to outcome? | p50/p95/p99 milliseconds |
| Write throughput | How many operations complete per second? | logical writes/s, operations/s |
| Write amplification | How much I/O or bytes written does one unit of logical data trigger? | physical bytes / logical bytes |
| Storage amplification | How much storage is needed to hold one unit of logical data? | total stored bytes / logical live bytes |
| Replication lag | How far behind the source are replicas in time or operations? | time lag, queued bytes/ops |

**Write amplification** typically covers logs, index writes, compaction/rewrites, and replica writes depending on measurement scope. State the **measurement layer** explicitly: bytes written on one node, across the cluster, logical stored bytes, or network bytes. Inconsistent denominators invalidate comparisons across engines.

### 2.1. A Qualitative Cost Model

For one logical mutation, total cluster cost can be represented conceptually as:

\[
C_{\mathrm{write}} \approx C_{\mathrm{validation}} + C_{\mathrm{base}} +
C_{\mathrm{indexes}} + C_{\mathrm{log}} + C_{\mathrm{replication}} +
C_{\mathrm{coordination}} + C_{\mathrm{background}}
\]

Terms **can overlap in implementation**: index updates may be logged/replicated, and background compaction may rewrite data and indexes together. This model is for asking questions, **not** an exact byte-summing formula for an engine.

An easier accounting breakdown by layer:

~~~text
Logical mutation payload
  -> local foreground CPU + memory + bytes
  -> local durable logging/checkpoint path
  -> replication/network + remote replicas doing their own writes
  -> deferred compaction/merge/reindex work
~~~

Do not mechanically multiply everything by the replication factor: protocols, quorum/leader roles, secondary indexes, materialized views, and storage engines on replicas can behave differently.

### 2.2. Example Cost Multiplication—Not a Benchmark

Suppose a record is 2 KiB, with three indexes and replication factor 3. You cannot deduce "2 KiB × (1+3) × 3 = 24 KiB physical writes" because:

- Index entries are rarely 2 KiB each.
- WAL/journals encode differently from full records.
- Updates may touch few or many index keys.
- Compression, page caches, and compaction alter write amplification.
- Replicas may apply writes differently.
- Commit logs can group/batch fsyncs.
- Secondary indexes on some engines are asynchronous/deferred.
- Replicas or secondary indexes on managed services follow service-specific billing rules.

**Lesson:** use formulas to identify variables to measure, never to invent physical multipliers from index and replica counts.

## 3. Lifecycle of a Write Over Time

A conceptual timeline for a leader/primary-and-followers system:

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant P as Primary/Leader
    participant L as Local storage/log
    participant R1 as Replica 1
    participant R2 as Replica 2
    J->>P: write(order-7001)
    P->>L: append log / update state
    P->>R1: replicate
    P->>R2: replicate
    R1-->>P: replica acknowledgment
    L-->>P: local persistence signal
    P-->>J: ACK at configured threshold
    Note over P,R2: Remaining replication/index visibility may continue
~~~

This diagram is an abstract model, **not a literal blueprint for Cassandra, Redis, or Neo4j**. Cassandra is leaderless for standard writes (coordinators forward to replicas), MongoDB replica sets use a primary, Neo4j clusters/consensus have their own protocol, Redis replication is normally asynchronous, and DynamoDB is a managed service with API-defined guarantees.

### 3.1. Three Moments Easily Confused

- <code>t_sent</code>: Java dispatched the command.
- <code>t_ack</code>: the backend met the configured acknowledgment threshold and replied.
- <code>t_visible_elsewhere</code>: another replica, index, or search projection reflects the write.

Normally you **cannot** assume <code>t_ack == t_visible_elsewhere</code>. Durable log sync also has its own timing. When read APIs hit lagging replicas or eventual indexes, callers can see stale data even after a write ACK succeeded.

### 3.2. A Post-Send Timeout Does Not Mean Rollback

~~~text
Java sends write
  -> DB commits (or partial replicas apply)
  -> ACK lost on network
  -> Java receives timeout
~~~

The application **cannot know for certain** whether the commit occurred. Retrying with a new ID can create duplicate Orders; retrying a counter increment can double-count. Use stable idempotency keys, conditional writes, or consistent readbacks. This is a correctness trade-off independent of throughput goals.

## 4. Index Costs: One Data Update Can Mean Multiple Structure Updates

An index speeds up reads while typically adding CPU, storage I/O, memory, and sometimes coordination to writes. Every record insert/delete can update multiple index entries; updates affect indexes containing modified fields/keys, and can also alter identity/location or engine-specific structures.

~~~text
Order insert
   |
   +-> primary key / document identity
   +-> index (tenantId, customerId, createdAt)
   +-> index (tenantId, status, createdAt)
   +-> unique index (tenantId, orderId)
   +-> transaction log / durable log
~~~

Unique indexes also enforce engine-level uniqueness checks, which can cause contention or hot keys when concurrent writers collide on values or index ranges.

### 4.1. Primary Keys and Secondary Indexes

- **Primary key/index:** usually essential for identifying/accessing records; cannot easily be removed while keeping correctness.
- **Secondary index:** widens access paths at the cost of write maintenance.
- **Unique index/constraint:** enforces invariants; dropping it for write TPS can break correctness.
- **Composite index:** accelerates matching filter/sort prefixes, yet updating any included field adds maintenance.
- **TTL/expiration index:** incurs background expiration/deletion overhead; never free.
- **Multikey/array index:** one document/row can emit multiple index entries proportional to array length.
- **Text/full-text/inverted index:** requires tokenization/analysis and segment maintenance distinct from B-trees.

### 4.2. Index Cost Depends on Workload, Not Just Count

An index on a rarely modified field costs less to update than an index on a frequently changing <code>status</code>. A unique index enforcing idempotency may be far more valuable than the extra TPS gained by deleting it. Ask:

1. Which queries need this index, and at what frequency and p99?
2. Are there indexes with overlapping leading fields or near-zero usage?
3. Which fields change on each write?
4. How many index entries does one record generate? Is there array fan-out?
5. Does the index create hotspots from sequential keys or skewed distributions?
6. How much RAM and disk does the index consume?
7. How much write overhead is acceptable to preserve correctness?
8. If dropped, how much would read amplification, scans, and storage costs jump?

### 4.3. Cost of Building Indexes on Existing Large Datasets

Beyond **steady-state index maintenance**, building or rebuilding an index incurs:

- Full scans or index build work.
- CPU for key extraction, sorting, and merging.
- Temporary storage and memory.
- Extra I/O competing with online writes.
- Blocking, locking, or visibility phases varying by engine/version.
- Backfill and replication lag if rolled out without planning.

Never assume steady-state throughput before an index build proves the cluster has enough headroom during a rebuild. Monitor build progress, latency, disk headroom, and failover risk.

## 5. B-Trees, LSM-Trees, Inverted Indexes, and Graph Indexes Have Different Write Paths

### 5.1. B-Tree/B+Tree and Variants

Tree indexes maintain ordered structures. Updates can trigger page modifications, write-ahead logging, page splits, and cache churn depending on the storage engine. **Random versus sequential** keys affect locality and contention, yet there is no universal rule that "UUIDs always beat sequences" across all backends.

### 5.2. LSM-Tree

Many wide-column/LSM engines absorb writes into a memtable and commit log, later flushing immutable SSTables and compacting them in the background. Sequential/amortized ingest can be very fast, in exchange for:

- Compaction rewriting data over time.
- Tombstones/deletions waiting on compaction for cleanup.
- Read amplification rising if too many SSTables accumulate.
- Extra temporary disk space and background I/O headroom needed.
- Fast writes over a few minutes failing to prove sustainability once compaction debt builds.

### 5.3. Inverted/Search Indexes

Search indexing analyzes text, writes segments, and merges segments. A refresh makes new documents searchable sooner yet increases overhead if run too frequently; translog/durable commit semantics differ from refresh/flush. Never equate "search visible" with "durable write" in measurements.

### 5.4. Graph Indexes and Constraints

Neo4j indexes and constraints speed up start-node lookups and enforce uniqueness, yet adding/removing nodes, labels, or indexed properties increases write work; graph relationships also maintain adjacency/record structures. Never assume a Cypher `MERGE` is fast without supporting indexes/constraints or if `MATCH` fan-out is large.

### 5.5. Measuring Shifted Costs

Dropping indexes can slow queries enough to force adding caches or materialized views. If materialized views update synchronously or asynchronously, write work may simply **move elsewhere** rather than vanish. Evaluate total read+write+storage+operational cost across the system, not a single metric.

## 6. Replication: Higher Availability at Extra Network, CPU, and I/O Cost

Replication reduces single-node failure risk and supports certain read patterns, yet also:

- Sends logs/data across the network.
- Triggers remote writes, indexing, and fsync/compaction on replicas.
- Consumes extra storage and backup capacity.
- Requires managing lag, catch-up, and membership changes.
- Can raise ACK latency when clients wait for multiple replicas or quorum.
- Can increase contention and write bottlenecks at leaders/coordinators.
- Causes heavy recovery, repair, or rebalance work when replicas fail or clusters scale.

### 6.1. Replication Factor Counts **Logical Copies**, Not ACK Latency

With RF=3, three copies exist per topology, yet writes are not automatically three times slower. Replicas can work in parallel, networks/caches/batching vary, and ACK policies need not wait for all three. Conversely, sustainable throughput can drop sharply if network, disk, or CPU lacks headroom.

### 6.2. RF and Consistency Level Are Separate Knobs

RF defines how many copies should exist; consistency/write concern defines **how many and what kind of acknowledgments** are required before reporting success. RF=3 with single-replica ACK vs majority ACK has very different failure semantics.

### 6.3. Lag and Recovery Backlog

A slow replica can accumulate an apply backlog. Benchmarking only primary throughput without measuring lag can make a system look fast right up until failover forces promoting an out-of-date replica. Capacity planning must test steady state, catch-up, and node isolation/recovery.

### 6.4. Multi-Region Replication

Cross-region distance, network RTT, egress costs, conflict resolution, and consistency sharpen trade-offs. Synchronous cross-region quorum/consensus increases write latency substantially; asynchronous propagation gives faster ACKs while requiring explicit RPO and conflict/reconciliation policies. There is no "free replication" just because a cloud provider manages it.

## 7. Data Durability: Write-Ahead Logs, Journals, Snapshots, and ACKs

**Durability** is a promise that written data survives a defined failure model. Every claim must specify the failure model: process restart, node crash, single-node power loss, disk failure, availability zone loss, or full-region disaster?

### 7.1. Logs and Flushes

Many engines append to a log before or alongside updating in-memory state. Writing to memory buffers or the OS page cache **differs** from bytes synced to storage with intended guarantees. `fsync`/group commit, battery-backed disk caches, filesystems, and engine settings govern survival after power loss.

Never assume "`fsync=true` makes data loss impossible"—hardware faults, multi-node quorums, software bugs, misconfigurations, accidental deletes, and regional disasters still exist.

### 7.2. Group Commit

Instead of fsyncing every mutation individually, an engine can group log entries into a shared sync. Group commit amortizes flush overhead, yet ties latency to arrival rates and scheduling. Large-batch benchmarks can achieve high throughput while single-item write p99 still misses SLOs.

### 7.3. Snapshots Differ from Log Replay

- **Snapshot/checkpoint:** captures state at a point in time for faster recovery or backups.
- **Append-only/transaction log:** records mutations for replay.
- **Replication:** live copies running alongside primary; also replicates bugs and accidental deletes.
- **Backup/PITR:** provides independent recovery copies per retention policy.

Replicas **do not replace backups**. Accidental deletes replicate rapidly; only independent backups/snapshots with tested restores cover many recovery scenarios.

### 7.4. RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured in time or operations.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service to an acceptable state.

A system tolerating a few seconds of cache loss picks different policies from an order/payment system needing durable postconditions. `RPO=0` within a specific failure model must be backed by design and testing; never advertise "RPO 0" against every disaster merely because majority/quorum is enabled.

### 7.5. Durability Does Not Imply Immediate Visibility

A write can be journaled/replicated while reads via an index, cache, follower, or projection still return old values. Distinguish:

~~~text
ACKNOWLEDGED
DURABLE under declared failure model
REPLICATED to a declared threshold
VISIBLE through a declared read path
BACKED UP / RECOVERABLE from independent copy
~~~

Each state has its own measurement and proof.

## 8. Matrix of Acknowledgments, Durability, and Data-Loss Exposure

An API or driver can report "success" at various thresholds. The table below outlines **principles**, not a substitute for product-specific version documentation.

| Conceptual write policy | What is awaited before ACK? | Typical advantage | Risks to weigh |
|---|---|---|---|
| Local memory accepted | One node accepts into memory | Low latency | Lost on process/node crash |
| Local log accepted | One node logs without guaranteed sync | Throughput | Power-loss window |
| Local durable | Durable sync per policy on one node | Single-node durability | Node/disk loss, failover rollback |
| One replica acknowledged | One replica confirms operation | Latency, availability | Other replicas may lag |
| Majority/quorum acknowledged | Reaches replica/consensus threshold | Lower failover loss within failure model | Extra coordination/latency, replica lag |
| All replicas acknowledged | Waits for every required replica | Cuts lag per threshold | Slowest replica hurts p99/availability |
| Multi-region synchronous | Waits across multiple regions | RPO within designed scope | Wide-area RTT, partitions/failures |
| Asynchronous replica propagation | ACKs before all replicas receive | Write latency | Cross-region or follower lag |

Never assume a majority ACK is **always** safe against every failure: it still depends on replica durable logging, failure modes, topology, failover mechanics, and configuration. Conversely, never dismiss quorums as "too slow" if the business cannot tolerate losing committed orders.

### 8.1. Lost ACK on the Return Path

~~~mermaid
sequenceDiagram
    participant App as Java client
    participant Db as Database
    App->>Db: Write Order(order-7001)
    Db->>Db: Commit at configured level
    Db--xApp: ACK lost
    App->>App: Deadline exceeded
    App->>Db: Verify by stable business ID
    Db-->>App: Expected ID/version present
    App->>App: Resolve as already applied
~~~

If the operation is `INCR` or a balance increment lacking an operation ID, reading the total back does not prove which specific write applied. Use idempotent command/event logs or conditional writes. A timeout exception never turns a remote commit into a rollback.

### 8.2. Questions to Capture in the SLO

- Which write concern/consistency level does an ACK promise?
- Have counted replicas synced their durable logs?
- After primary failover, which writes could roll back?
- Which read endpoints must reflect read-after-write immediately?
- Does the slowest 0.1% write budget include quorum coordination?
- If an AZ/region fails, does the system prioritize availability or halt writes?
- What RPO/RTO have backups and restore drills proven?
- Are unknown outcomes and retries handled idempotently?

## 9. You Cannot Optimize by "Writes per Second" Alone

Suppose a 60-second benchmark reports:

~~~text
Config A (weaker acknowledgment):
  18,000 writes/s
  p99 latency = 45 ms
  replica lag = 90 seconds

Config B (stronger acknowledgment):
  11,000 writes/s
  p99 latency = 95 ms
  replica lag = < 2 seconds during this run
~~~

These are **hypothetical numbers** to practice reading trade-offs, not MongoDB or Cassandra benchmarks. Config A looks faster at the client yet leaves growing backlog and failover risk; Config B likely fits an Order Service with a strict RPO.

Measure under **identical workloads, topologies, hardware, data volumes, active indexes, record sizes, rate limits, and consistency requirements**. Changing index count and write concern together makes it impossible to attribute the effect.

### 9.1. ACKed Throughput Is Not Sustainable Throughput

An LSM engine can accept writes quickly into memtables for a short burst and then stall once compaction debt mounts. An async replica setup can accept leader writes rapidly while apply backlogs swell. To claim **sustained** throughput, run long enough for flushes, compaction, replica lag, and memory to reach a stable regime.

### 9.2. Use Accurate Measurement Units

- **Logical orders/s**: distinct new order IDs meeting postconditions.
- **DB operations/s**: insert/update/delete commands, possibly multiple per order.
- **Attempts/s**: including retries.
- **Document/row mutations/s**: possibly multiple rows per order.
- **Network or physical disk MB/s**: infrastructure load, not automatically convertible to records/s.
- **Acknowledged/s vs durably confirmed/s**: never equate under async paths.

Counting retries as new orders inflates apparent throughput while service efficiency is actually dropping.

### 9.3. Multi-Layer Latency Budget

~~~text
end-to-end write latency =
  queue/admission wait
  + serialization
  + network/client pool acquisition
  + server-side processing
  + log/replication/ack waiting as configured
  + response decoding/handling
~~~

This decomposes latency for observation; stages can overlap, so **never** simply add isolated p99 histograms to get end-to-end p99. Measure end-to-end p99 directly and use tracing to diagnose contributors.

## 10. MongoDB: Indexes, Journal/Oplog, Replication, and Write Concern

MongoDB combines document indexes, storage engine write paths, and replica sets. A write can:

- Locate the target document/collection/shard.
- Apply document updates and maintain affected indexes.
- Record recovery journal/log structures.
- Append an entry to the replication mechanism/oplog per replica set behavior.
- Wait for the requested write concern.
- Emit change-stream events and trigger downstream consumer work.

Secondary index overhead increases particularly on document inserts or updates modifying indexed fields. Unique indexes protect invariants while potentially increasing contention on hot keys.

### 10.1. Write Concern `w:1`, `majority`, and Journaling

| Conceptual setting | What it confirms | What not to assume |
|---|---|---|
| <code>w:1</code> | Primary acknowledged write per configuration | Replicated to majority or safe across failover |
| <code>w:"majority"</code> | Write reached majority acknowledgment per replica set semantics | Every secondary updated, or every read path sees it instantly |
| <code>j:true</code> | Requests journal acknowledgment per deployment semantics/config | Backed up or safe from all disasters |
| <code>wtimeout</code> | Caps wait time for write concern | Operation rolled back on timeout |

Interaction between majority acknowledgment and journaling also depends on server settings/versions, such as `writeConcernMajorityJournalDefault`. When strict durability is required, inspect server configuration and the exact write concern sent by the app rather than assuming uniform behavior across all MongoDB deployments.

### 10.2. MongoDB Java Driver: Making Contracts Explicit

Example with a compatible Java Sync Driver API:

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> orders =
    database.getCollection("orders");

MongoCollection<Document> durableOrders =
    orders.withWriteConcern(
        WriteConcern.MAJORITY.withJournal(true));

Document order = new Document("_id", "tenant-a:order-7001")
    .append("tenantId", "tenant-a")
    .append("customerId", "customer-42")
    .append("status", "NEW")
    .append("version", 1);

durableOrders.insertOne(order);
~~~

This illustrates **explicitly declaring majority + journal acknowledgment intent**; the API alone does not guarantee bug-free business logic or zero data loss under every failure model. Measure latency for your topology and verify the server honors the chosen write concern. Never use `WriteConcern.UNACKNOWLEDGED` to speed up Orders requiring confirmed postconditions.

### 10.3. Which Operations Does an Added Index Affect?

Suppose the Order collection has:

~~~text
Index PK: _id
Index A: (tenantId, customerId, createdAt)
Index B: (tenantId, status, createdAt)
Index C: unique (tenantId, orderId)
~~~

- **Insert:** normally adds entries across the relevant indexes.
- **Update status:** Index B updates because an indexed key changed; A/C may stay untouched if their indexed fields did not change.
- **Update unindexed description:** avoids rewriting every secondary index entry while still incurring document, storage, and log work.
- **Delete:** removes the document and associated index entries.
- **Insert with unique business key:** checks uniqueness; a duplicate error on retry may mean already-applied or conflicting payload, requiring payload/version readback.

Actual costs depend on WiredTiger layout, compression, hot pages, shard topology, index selectivity, and server version. Never use a simplistic "each index adds 1 network call" cost model.

### 10.4. Compound Indexes Raise Write Cost While Cutting Read Cost

A well-chosen compound index eliminates expensive full collection scans on critical APIs. Dropping it can spike read p99 and overload the whole cluster. System optimization evaluates the weighted read/write mix and business SLOs rather than chasing peak insert TPS.

### 10.5. TTL and Partial Indexes

- **TTL indexes:** run background expiration deletes; storage, CPU, and delete operations also replicate. TTL is not a millisecond-exact timer.
- **Partial indexes:** index only documents matching a filter; can reduce index entries for suitable access patterns, though query/uniqueness semantics must be verified.
- **Multikey indexes:** arrays emit multiple entries, increasing cardinality.
- **Hidden indexes / rollout techniques:** test dropping an index where supported, without removing write maintenance while the hidden index still exists.

### 10.6. Replica Sets, Sharding, and Throughput

A MongoDB replica set uses one primary for standard writes; adding secondaries does not multiply primary write throughput. Sharding distributes writes with a good shard key, yet adds router, metadata, chunk migration, hot shard, and per-shard replication considerations. Monotonically increasing shard keys concentrate load; verify per-shard write distribution rather than assuming "more shards = linear TPS."

### 10.7. Bulk Writes and Shared ACKs

~~~java
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import java.util.List;

List<WriteModel<Document>> batch = List.of(
    new InsertOneModel<>(doc1),
    new InsertOneModel<>(doc2)
);

var result = durableOrders.bulkWrite(
    batch, new BulkWriteOptions().ordered(false));
~~~

`doc1` and `doc2` are prepared documents. Batching amortizes overhead yet **does not eliminate index, replica, or journal update costs**, and `bulkWrite` is not an all-or-nothing transaction by default. On ordered/unordered partial errors or lost ACKs, classify outcomes per logical record.

## 11. MongoDB: Method to Measure Index and Write Concern Impact

Design a clean experiment matrix:

| Experiment | Secondary indexes | Write concern | Data |
|---|---|---|---|
| M1 | 0 | w:1 | same 1M Orders |
| M2 | 2 | w:1 | same dataset/key distribution |
| M3 | 4 | w:1 | same dataset/key distribution |
| M4 | 4 | majority | same dataset/key distribution |
| M5 | 4 | majority + j:true | same dataset/key distribution |

Never jump directly from M3 to M4 and claim "adding indexes doubled p99" when write concern changed too. Give each case warm-up, consistent resets/snapshots, and repetitions to eliminate run-order bias.

### 11.1. Metrics to Collect

- Client acknowledged writes/s, broken down by success, error, and unknown outcome.
- p50, p95, p99, and timeout rates.
- Server slow operations, index sizes, cache pressure.
- Disk write bytes/s, IOPS, queue depth, and journal pressure.
- Oplog rate and secondary replication lag.
- Open connections and pool acquisition wait times.
- Java CPU system/user, memory, and GC.
- Retry rates, duplicate-key errors, and version conflicts.
- Recovery behavior after controlled primary failover.

### 11.2. Risk of Benchmarking ACK-Only Results

Choosing `w:1` returns fast client ACKs under that policy. Never compare it directly against `majority+j:true` and call the latter "inefficient" when the two offer completely different data protection. Place **RPO and data-loss risk** right beside throughput.

### 11.3. Planned Recovery Verification

Run fault injection only on isolated test/staging clusters. Issue writes with stable IDs, count ACKs per concern, then execute a controlled node restart/failover. Reconcile IDs and versions after recovery. Testing one failure scenario does not prove resilience to all disasters; document scope and environment.

## 12. Cassandra: Fast Commit Log + Memtable First, Compaction Paid Later

Cassandra uses a distributed wide-column model, normally receiving mutations at a coordinator and forwarding to replicas for the partition key. On each replica, the write path writes to the **commit log** and **memtable**; memtables later flush to immutable SSTables, which compaction merges/rewrites in the background.

~~~mermaid
flowchart LR
    J["Java CqlSession"] --> C["Coordinator"]
    C --> R1["Replica A"]
    C --> R2["Replica B"]
    C --> R3["Replica C"]
    R1 --> L["Commit log"]
    R1 --> M["Memtable"]
    M --> S["SSTable flush"]
    S --> P["Compaction / tombstone cleanup"]
~~~

The diagram zooms into Replica A's write path; other replicas perform their own storage work. Commit log sync policies, replication, SSTable flushing, and compaction depend on configuration and version. Never treat a coordinator ACK as proof every byte was fsynced on every node.

### 12.1. Why Can Write Latency Look So Good?

Append-only logs and memtables absorb writes quickly without random in-place page rewrites. Still, disk and CPU are never free: flushes, compaction, index builds, repairs, and replication all consume resources later.

### 12.2. Compaction Debt and Write Amplification

If ingest continuously outpaces compaction:

- SSTables accumulate.
- Read amplification and tombstone scanning worsen.
- Disk usage and temporary compaction space grow.
- Latency and throughput eventually collapse.
- Recovery and rebalancing grow riskier as disks fill.

A 5-minute benchmark hides this completely. Track compaction backlog/throughput, SSTable counts, disk usage, write timeouts, and p99 over long runs.

### 12.3. Secondary Indexes, SAI, and Materialized Views

Cassandra offers secondary indexing options depending on version/distribution, such as Storage-Attached Indexing (SAI) in supporting releases. Each carries indexing, RAM/disk, and query trade-offs. Avoid blanket claims like "Cassandra secondary indexes are always bad" or "SAI has zero write cost"; evaluate per data model, partition distribution, and workload.

**Materialized views** automatically maintain another query path while bringing version-specific write/consistency constraints. Maintaining extra query tables like `orders_by_customer` manually in a service also multiplies logical mutations and demands idempotency/reconciliation across tables.

### 12.4. Partition Keys Govern Load Distribution

Using `tenantId` alone as the partition key for hundreds of millions of Orders creates hot/oversized partitions. Consider time/customer bucketing, clustering keys, and access patterns. Raising replication factor does not distribute writes evenly off a single hot partition.

## 13. Cassandra: RF, Consistency Level, LWT, and Batches

With RF=3 in one datacenter, `ONE` requires one replica acknowledgment per semantics; `LOCAL_QUORUM` requires a local datacenter quorum—typically two replicas when local RF=3. `ALL` demands more, making write latency and availability sensitive to any slow replica.

### 13.1. Setting Consistency in Java Driver 4.x

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "INSERT INTO orders_by_customer " +
        "(tenant_id, customer_bucket, order_id, total_cents) " +
        "VALUES (?, ?, ?, ?)")
    .addPositionalValues(
        tenantId, customerBucket, orderId, totalCents)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

cqlSession.execute(statement);
~~~

This is illustrative CQL; tables and keys must exist in the schema. `LOCAL_QUORUM` controls required replica acknowledgments, yet does not create multi-partition transactions and does not guarantee per-replica fsync before ACK unless commit-log sync policies are configured accordingly.

### 13.2. Write Latency Depends on More Than Consistency Level

Latency also depends on coordinator routing, network, replica load, commit-log sync, memtable flush pressure, compaction, tombstones, batching, and GC. One struggling replica can spike p99 whenever consistency waits on it or a majority.

### 13.3. LWT/Paxos Adds Coordination

Cassandra Lightweight Transactions (`IF NOT EXISTS` or conditional updates where supported) require consensus coordination beyond simple inserts. They enforce uniqueness/compare-and-set at higher latency/lower throughput; never disable LWT just to inflate benchmarks if duplicate-order prevention depends on it. Protocols vary across versions, so do not assume a fixed round-trip count for every cluster.

### 13.4. CQL `BATCH` Is Not a Bulk Throughput Accelerator

~~~cql
BEGIN BATCH
  INSERT INTO orders_by_customer (...) VALUES (...);
  INSERT INTO orders_by_status (...) VALUES (...);
APPLY BATCH;
~~~

This is a **CQL sketch**, not executable as written with ellipses. Logged batches incur batchlog coordination with Cassandra-specific semantics, distinct from broad SQL isolation transactions. Batching thousands of unrelated partitions to cut RPCs overloads coordinators; prefer bounded asynchronous writes on a sound data model instead of massive batches.

### 13.5. Tombstones and TTLs Are Deferred Write Costs

Deletes and TTLs create tombstones that persist through consistency and compaction windows rather than vanishing on ACK. Update/delete-heavy workloads pay heavily in later reads and compaction. Never measure insert throughput alone while ignoring deletion lifecycles.

### 13.6. Hinted Handoff, Repairs, and Replication

When a replica misses a write, hinted handoff, repairs, and streaming assist recovery per policy/retention, yet do not replace consistency levels and cannot recover missed writes regardless of outage duration. Track pending hints, repair health, and consistency anomalies under fault tests.

## 14. Redis: Memory Writes, AOF, RDB, Replication, and fsync Costs

Redis is famous for in-memory speed. Yet writes like `SET` or `INCR` must be judged by **persistence configuration** and replication topology, not raw in-memory command throughput alone.

### 14.1. RDB Snapshots

RDB captures point-in-time snapshots. If the Redis process or host crashes before the next snapshot, writes since the last snapshot cannot be recovered from RDB. Fork/copy-on-write (COW) memory, disk I/O, and snapshot cadence carry operational cost; frequent snapshots add background write load.

### 14.2. AOF: Append-Only File

AOF logs mutations for recovery. `appendfsync` modes are commonly contrasted as:

| Conceptual policy | Main trade-off |
|---|---|
| `always` | More frequent fsyncs, higher overhead/latency; stronger durability within scope |
| `everysec` | Balances throughput against potential data loss near a crash |
| `no` | Relies mostly on OS flushing, less control over crash loss window |

Exact behavior and support vary by Redis version and storage. Never assume `everysec` strictly bounds data loss to one second in every failure; OS scheduling and storage behavior vary.

### 14.3. AOF Rewrite

As AOF grows, Redis rewrites it to compact file size, consuming CPU, I/O, and extra memory via fork/COW. Short benchmarks on an empty AOF miss sustained throughput during concurrent AOF rewrites and RDB snapshots.

### 14.4. Replication Is Normally Asynchronous

A Redis primary may ACK a write before replicas receive and persist it. On failover, recent writes may not have reached the promoted replica. Caching can tolerate such loss; if Redis acts as a source of truth, evaluate persistence, replication, and recovery policies carefully against desired guarantees.

### 14.5. Redis Cluster and Hot Keys

Adding replicas does not raise write throughput on a primary shard. Cluster sharding spreads keys, yet hot keys/slots and fan-out clients still drive p99. Large pipelines can create burst queuing on a connection/server rather than always boosting effective throughput.

## 15. Redis `WAIT`/`WAITAOF` Do Not Automatically Create Multi-Replica Transactions

Redis provides commands for replica/durability acknowledgments in supporting versions, whose exact scope must be understood.

### 15.1. `WAIT`

Example:

~~~text
SET order:7001 payload
WAIT 2 1000
~~~

`WAIT 2 1000` waits for the specified number of replicas to acknowledge prior writes issued on the **corresponding connection** per Redis semantics, with a millisecond timeout. It returns the **count of acknowledging replicas**, which may be fewer than requested. Never assume `WAIT` returning success means every replica fsynced AOF, and never treat Redis as a full consensus/quorum transaction engine.

### 15.2. `WAITAOF` in Supporting Versions

Some Redis versions offer `WAITAOF` to wait for local/replica AOF fsync thresholds per parameters and configuration. Do not assume it exists in every deployment or replaces backups/cluster consistency. Check syntax, semantics, and version, and always verify the returned acknowledgment counts rather than ignoring the return value.

### 15.3. Java Redis Clients Must Mind Connection Scope

With Lettuce or Spring Data Redis, writes and `WAIT` can be dispatched across different connections due to pooling or async scheduling unless constrained. When relying on `WAIT` for prior writes **on the same connection**, bind transaction/connection scope properly via driver APIs. Never call `WAIT` as an unrelated repository call assuming it waits on writes sent over another connection.

### 15.4. Write Correctness and Retries

`SET` with a stable key/value is far easier to make idempotent than `INCR`. If `INCR` executes and the response times out, retrying increments twice. Use operation-ID deduplication, properly designed Lua scripts, or an authoritative event log. Replication acknowledgments do not solve duplicate effects.

### 15.5. Never Swap Cache SLAs with Transaction SLAs

Losing cached keys on Redis failover may merely cause extra cache misses recoverable from MongoDB/Cassandra. Storing strict business sessions, tokens, or rate-limit counters requires analyzing loss and replication-lag risks. Never apply persistence settings benchmarked for caches straight onto a business ledger.

## 16. Neo4j: Transaction Logs, Indexes, Constraints, and Cluster Coordination

Neo4j stores nodes, relationships, properties, and graph structures. A Cypher write updates graph data, maintains indexes/constraints, writes transaction logs, and participates in cluster coordination. Never measure write cost solely by `nodesCreated`.

### 16.1. `MERGE`, Unique Constraints, and Correctness

~~~cypher
MERGE (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
ON CREATE SET
  o.status = 'NEW',
  o.totalCents = $totalCents
RETURN o.orderId AS orderId;
~~~

This pattern requires a matching unique constraint to protect business identity under concurrent writers. Example for supporting Neo4j versions/editions:

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Constraints add index lookup/maintenance overhead yet protect correctness. Never drop them merely for TPS without an alternative uniqueness guarantee.

### 16.2. Dominant Write Cost Contributors

- Locating nodes/relationships before updating; a broad `MATCH` fan-out can cost more than the mutation itself.
- Writing node, relationship, property records, and index entries.
- Checking uniqueness, locks, and transaction conflicts.
- Transaction log writes, commits, and checkpoint/storage I/O.
- Cluster leader/replication/consensus per topology and version.
- Background index builds/rebuilds on schema changes.
- Client retries on transient transaction failures.

### 16.3. Java Driver: Managed Transaction Boundaries

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.Map;

void saveOrder(Driver driver, String tenantId, String orderId) {
    try (Session session = driver.session()) {
        session.executeWrite(tx -> {
            tx.run(
                "MERGE (o:Order {tenantId:$tenant, orderId:$id}) " +
                "ON CREATE SET o.status = 'NEW'",
                Map.of("tenant", tenantId, "id", orderId)
            ).consume();
            return null;
        });
    }
}
~~~

`executeWrite` is the Neo4j Java Driver API in supporting releases (typically 5.x). Managed transaction callbacks can retry automatically, so never place non-idempotent emails, Redis `INCR`, or external payment calls inside the callback expecting Neo4j to roll back external side effects.

### 16.4. Grouping Writes in Transactions Has Trade-Offs

Packing many operations into one transaction amortizes overhead yet holds locks, memory, and transaction logs longer. `UNWIND` cuts request overhead for multi-record writes while still paying index costs. When using batched transactional subqueries, each subtransaction commits independently; never equate one subtransaction's ACK with completion of the whole job.

### 16.5. Causal Consistency, Bookmarks, and Replica Costs

Neo4j clusters have version-specific topology/consensus semantics. Bookmarks coordinate causal reads/writes across sessions where supported; they neither make transaction logs more durable nor act as backups. Measure commit latency, lock waits, replication/cluster health, and query plans in benchmarks.

## 17. DynamoDB: Write Capacity on Tables and Secondary Indexes

DynamoDB is a managed key-value/document service. Java does not manage per-node WALs or fsyncs directly; write performance is evaluated through API semantics, item size, table/index capacity, hot partitions, transactions, global replication, and service limits.

### 17.1. Item Size and Capacity Units

For standard writes under provisioned capacity, DynamoDB normally rounds item sizes up in 1 KiB increments when calculating Write Capacity Units (WCUs). For **illustration**, an item billed as 2.3 KiB consumes 3 base-table WCUs for a standard write under this rule. On-demand and transactional writes follow their own pricing/unit calculations; verify current service documentation.

### 17.2. GSIs Add Separate Write Work

Global Secondary Indexes (GSIs) store projected attributes with their own write capacity and throttling. Adding GSIs triggers index updates and consumes separate capacity per insert/update, and under-provisioned GSI throughput can throttle base-table writes. Never monitor only base-table `WriteThrottleEvents`; track GSI metrics and key distributions too.

### 17.3. LSIs Are Not "Free GSIs"

Local Secondary Indexes (LSIs) share partition key scope with the base table while having different constraints, capacity, and storage behavior from GSIs. Neither LSIs nor GSIs are free on writes. Choose based on access patterns, size/consistency needs, and documented limits.

### 17.4. Capacity Calculation Exercise

Suppose a base-table item is billed as 2.3 KiB, with two GSIs each receiving a 0.4 KiB index entry on insert:

~~~text
Base table: ceil(2.3 KiB / 1 KiB) = 3 units
GSI-1:      ceil(0.4 KiB / 1 KiB) = 1 unit
GSI-2:      ceil(0.4 KiB / 1 KiB) = 1 unit

Illustrative burden:
  3 units on base table
  + 1 unit on GSI-1
  + 1 unit on GSI-2
~~~

Do not treat this as one shared 5-WCU pool: base tables and indexes have separate consumption/budgets, actual billed item sizes depend on keys/projections/metadata and operations, and transactional writes or global tables have distinct costs.

### 17.5. Projections and Read–Write Trade-Offs

`KEYS_ONLY` or `INCLUDE` GSI projections are smaller than `ALL`, reducing storage and index write costs, yet read APIs might need extra base-item fetches or redesigned queries. Tune index projections against overall request throughput, latency, and extra read costs rather than insert TPS alone.

### 17.6. Condition and Transaction Costs

`PutItem` with `ConditionExpression` prevents overwriting business keys; `TransactWriteItems` carries different overhead/capacity from standard writes. Never swap conditional writes for unconditional `BatchWriteItem` merely for TPS if the app relies on insert-only idempotency.

### 17.7. Multi-Region Global Tables

Cross-region writes and conflict resolution follow Global Tables version/config semantics. An ACK in region A does not automatically imply synchronous durable copies in all regions; inspect propagation lag, concurrent-write conflict rules, and RPO/RTO against your failure model.

## 18. DynamoDB Java SDK v2: Keeping Correctness While Optimizing

Conditional `PutItem` with a stable composite key:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;

void insertOrder(
        DynamoDbClient client,
        String tenantId,
        String orderId,
        long totalCents) {

    Map<String, AttributeValue> item = Map.of(
        "PK", AttributeValue.builder()
            .s("TENANT#" + tenantId).build(),
        "SK", AttributeValue.builder()
            .s("ORDER#" + orderId).build(),
        "totalCents", AttributeValue.builder()
            .n(Long.toString(totalCents)).build()
    );

    PutItemRequest req = PutItemRequest.builder()
        .tableName("Orders")
        .item(item)
        .conditionExpression("attribute_not_exists(PK)")
        .build();

    client.putItem(req);
}
~~~

This assumes a table primary key `(PK, SK)`. On a condition failure, read back and compare versions to distinguish an already-applied retry from a conflicting payload. Never retry with a fresh `orderId`.

### 18.1. `BatchWriteItem` Differs from `TransactWriteItems`

- **`BatchWriteItem`:** groups Puts/Deletes within service limits and returns `UnprocessedItems`; does not support per-Put conditions like `PutItem`.
- **`TransactWriteItems`:** supports transactions and conditions within API limits at distinct cost.

A batch response returning unprocessed items does not mean every item failed. Retry only the unprocessed subset with bounded backoff; if the whole call times out without a response, treat the submitted scope as `UNKNOWN`.

### 18.2. Hot Partitions, On-Demand, and Retries

On-demand removes manual provisioning yet does not provide infinite throughput; partition hotspots, scaling rates, and service quotas remain. Increasing concurrency or retries under throttling worsens p99 and cost. Measure consumed write capacity, throttling, attempt counts, per-tenant fairness, and partition-key distribution.

## 19. Elasticsearch/OpenSearch: Translogs, Refreshes, and Segment Merges

Search engine indexing adds extra layers: text analysis, inverted index creation, translog writes, replica shard operations, refreshes, and segment merges.

### 19.1. Refresh Differs from Durability

- **Refresh:** makes new documents visible to search queries per engine semantics.
- **Translog:** supports recovery/durability per config and policy.
- **Flush/merge:** manages on-disk segments and background cost.
- **Replica acknowledgment:** tied to shard routing and replication settings.

`refresh=wait_for` in supporting versions waits for search visibility; it **does not** guarantee every replica, fsync, or backup completed. Forcing refreshes per record creates many tiny segments and hurts sustained indexing throughput.

### 19.2. Mappings, Analyzers, and Nested Fields

One logical document can expand into many tokens/postings. Indexing many analyzed fields, nested objects, or uncontrolled dynamic mappings spikes write and storage amplification. Keep only genuinely needed access paths and check query latency after mapping changes.

### 19.3. Bulk Endpoints Have Per-Item Errors

Bulk APIs can return HTTP-level success carrying item-level failures. Parse per-operation outcomes, separate permanent mapping errors from transient throttling, and preserve stable document IDs. Post-commit timeouts yield unknown outcomes; response size and indexing throughput never substitute for correctness proof.

### 19.4. Replica and Shard Counts

More replica shards increase storage/replication costs; more primary shards can distribute load while adding resource, merge, and metadata overhead. Never drop replicas to 0 just to win a benchmark and treat it as production-ready if availability contracts require replicas.

## 20. ClickHouse and Time-Series: Merges and Retention Are Deferred Costs

### 20.1. MergeTree Inserts and Parts

ClickHouse MergeTree creates data parts per insert and combines them via background merges. Many tiny inserts spawn excessive parts and overhead; right-sized batches boost throughput, whereas giant batches cause memory spikes and timeouts. Track active parts, pending merges, disk space, and sustained ingest rather than 60-second ACKs.

### 20.2. Materialized Views

Inserting into a base table can trigger materialized view transformations and extra writes into target tables. Dropping materialized views lowers ingest cost while forcing analytics queries to scan/aggregate more data. Total cost shifts between write and read paths.

### 20.3. Async Insert Acknowledgments

Async inserts buffer/flush with settings controlling when ACKs return (such as `wait_for_async_insert` behavior in supporting versions). Never equate "accepted into buffer" with "flushed per durability policy." Verify backend versions/settings and retry/readback plans when responses are lost.

### 20.4. InfluxDB Point Collisions

Some time-series engines identify points by measurement, tag set, and timestamp. Two distinct business events sharing the same point identity can merge or overwrite fields instead of persisting as separate logical events, depending on version/engine. Never equate accepted writes with business event counts without checking schema/event identity design.

### 20.5. TTLs, Downsampling, and Retention

TTLs, downsampling, rollups, and compaction add background work and delete data over time. A 10-minute benchmark misses performance when retention purges kick in days later. Measure storage growth, merges/compactions, and data correctness across retention windows.

## 21. Multi-Store Architectures: Replicas of One Engine Differ from Projections to Another

An Order Service might use MongoDB as authoritative source, Redis for caching, Cassandra for timelines, and Neo4j for customer–order graphs:

~~~mermaid
flowchart TD
    A["Java Order API"] --> B["MongoDB authoritative Order"]
    B --> O["Durable outbox"]
    O --> P["Bounded projector workers"]
    P --> R["Redis cache"]
    P --> C["Cassandra timeline"]
    P --> N["Neo4j graph"]
    P --> S["Search/analytics"]
~~~

Each projection is **another logical write**, separate from MongoDB's own replicas. You cannot count "MongoDB RF=3 + Redis + Cassandra + Neo4j = 6 equally safe copies": each differs in schema, retention, consistency, and rebuildability.

### 21.1. Synchronous Fan-Out

Making the HTTP request wait for MongoDB, Cassandra, and Neo4j together ties latency to the slowest store or error policy and complicates partial/unknown outcomes. Calling three repositories in one Java method does not create a shared ACID transaction.

### 21.2. Durable Outbox and Async Projectors

When Order mutations and outbox events commit atomically in the authoritative store where supported, the API can ACK while projectors update read models idempotently from a durable backlog. Benefits: isolates HTTP p99 from downstream stores and enables replay. Trade-offs: eventual consistency, projection lag, retry/dedup logic, and retention.

### 21.3. Counting Business Records Accurately

~~~text
Logical Order Created:
  authoritative MongoDB mutation
  outbox event
  Redis cache update
  Cassandra timeline record
  Neo4j relationship
  search index document
~~~

That is multiple logical mutations for **one Order**. If a projector retries five times, attempts rise while Order count stays one. Throughput reports must separate distinct new logical orders/s from driver attempts/s and physical disk bytes.

### 21.4. Preventing Retry Amplification

Client retries, API retries, SDK retries, and projector retries can multiply attempts across layers. Enforce global attempt budgets, end-to-end deadlines, jitter, stable business IDs, conditional writes, and readbacks when ACKs are lost. Never allow unbounded retries on non-idempotent increments.

## 22. Batching, Concurrency, and Backpressure

Batching cuts per-request overhead without removing index/replication/log costs per mutation. Raising concurrency hides RTT until backend saturation drives up queuing, p99, and timeouts.

### 22.1. Illustrative Workload Policy

~~~text
maxBatchItems = 200
maxBatchBytes = 1 MiB
maxConcurrentBatches = 8
maxAttemptsPerRecord = 3
maxQueuedRecords = 5000
operationDeadline = 3s
~~~

Numbers are for exercise design only; each backend has its own limits. Since an item may be 100 bytes or 1 MiB, pair byte caps with item counts.

### 22.2. Little's Law

In a stable system:

\[
L = \lambda \times W
\]

At 2,000 logical writes/s sustained and 0.05 s average write latency, roughly 100 writes are in flight on average. Allowing 20,000 in-flight writes does not make the server faster; it only swells queues.

### 22.3. Too Many Items per Batch

- Waiting to assemble batches raises end-to-end latency.
- Timeouts leave many records `UNKNOWN`.
- Java holds large payloads/results on heap.
- Large transactions hold locks, memory, and logs longer.
- Partial result mapping grows complex.
- A batch may exceed API max request sizes.
- One hot shard suffers a sudden spike.

### 22.4. Batches Too Small

- Higher network round trips, TLS, and protocol overhead.
- Can cause ClickHouse/search engines to generate many small parts/segments.
- Misses group-commit and batch amortization.
- Low throughput under higher RTT.

### 22.5. Concurrency Differs from Connection Count

Reactor `flatMap(...,concurrency=8)` caps inner publishers only within that operator; it does not bound 20 HTTP pods globally and does not equal TCP connection count. Combine per-backend/global bulkheads, bounded queues, per-tenant fairness, and driver pool metrics.

### 22.6. Pick Batch Size via Empirical Curves

Test batch sizes 1, 20, 100, and 500 within backend limits while holding payloads, indexes, write concern, and key distributions constant. Plot throughput, p99, memory, unknown/partial-error rates, replica lag, and compaction debt. Pick a point that is **sustainable and data-correct**, not merely a 60-second TPS peak.

## 23. Java Instrumentation: Measuring ACK Without Equating It to Commit

Java wrapper recording elapsed duration:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class TimedWrite {
    public static <T> T run(
            String operation,
            Supplier<T> action,
            WriteMetrics metrics) {

        long start = System.nanoTime();
        try {
            T result = action.get();
            metrics.record(
                operation, "ACK",
                TimeUnit.NANOSECONDS.toMicros(
                    System.nanoTime() - start));
            return result;
        } catch (RuntimeException error) {
            metrics.record(
                operation, "ERROR_OR_UNKNOWN",
                TimeUnit.NANOSECONDS.toMicros(
                    System.nanoTime() - start));
            throw error;
        }
    }
}
~~~

`WriteMetrics` is an application-defined interface. This times from caller entry to response/exception, without proving durable commit on its own. On post-send timeouts, verify status via readback matching consistency and business operation IDs.

### 23.1. p99s Cannot Be Added Mechanically

`System.nanoTime()` measures elapsed duration within one JVM, not cross-node wall-clock timestamps. Pool-wait p99 + network p99 + DB p99 generally does not equal end-to-end p99; use end-to-end histograms and traces with valid intervals.

### 23.2. Required Metric Suite

| Layer | Metric | Purpose |
|---|---|---|
| API | Logical writes/s, timeouts, p95/p99 | Caller SLO |
| Java driver | Retries, pending requests, pool wait | Client overhead |
| Indexes | Size, build/maintenance activity | Secondary paths |
| Durability | Journal/commitlog/fsync latencies | Local persistence |
| Replication | Replica ACK wait, lag, apply backlog | Cluster safety |
| Storage | Disk write bytes, IOPS, disk queues | Sustainable throughput |
| LSM/search | Compaction/merge backlogs | Background debt |
| Service quotas | Capacity consumed, throttling | Managed cloud limits |
| Correctness | Distinct IDs, UNKNOWN, duplicates | Logical success |
| Projections | Outbox lag, DLQ, version mismatches | Cross-store convergence |

Not every backend exposes all metrics; record units, measurement points, and sampling rates. Never use `orderId`, raw access tokens, or per-retry IDs as unbounded metric labels.

### 23.3. JMH Does Not Replace Database Load Tests

JMH benchmarks serialization, BSON mapping, and key encoding inside the JVM, yet cannot substitute for multi-node tests with fsync, replication, networks, compaction, and failures. Never infer real write TPS from in-memory `Map.put` microbenchmarks.

## 24. Designing Benchmarks to Isolate Root Causes, Not Pretty Numbers

### 24.1. Independent Questions

Examples:

- How much does adding two secondary indexes raise insert p99?
- How does switching MongoDB `w:1` to `majority` affect latency and failover correctness?
- How do Cassandra `ONE` vs `LOCAL_QUORUM` compare in throughput/p99 at the same RF?
- How do Redis AOF `always` vs `everysec` compare in crash loss windows and disk I/O?
- How much write capacity does a DynamoDB GSI with `ALL` projection consume?
- How does a Neo4j uniqueness constraint affect write cost and duplicate prevention?

Change **one variable** per experiment unless explicitly testing interactions.

### 24.2. Illustrative Workload Configuration

~~~yaml
dataset:
  logicalRecords: 1000000
  avgPayloadBytes: 2048
  maxPayloadBytes: 32768
  keyDistribution: "uniform or skewed; separate cases"
operations:
  insertRatio: 0.50
  updateRatio: 0.40
  deleteRatio: 0.10
  updatedIndexedFieldsRatio: 0.25
load:
  mode: "open-loop target arrival rate"
  targetWritesPerSecond: 3000
  durationMinutes: 60
  concurrencyLimit: 128
  batchSize: 100
  retries: "bounded and reported"
~~~

This is an experiment descriptor, not tied to a specific load tool. Insert-only runs against an empty table look very different from workloads with 40% updates and large indexes.

### 24.3. Open-Loop vs Closed-Loop

- **Closed-loop:** workers send the next request only after the previous finishes. When the backend slows, arrivals drop; watch for *coordinated omission* making latency look cleaner than real traffic.
- **Open-loop:** sends at a target arrival rate regardless of completion; exposes queuing and overload better while requiring queue caps and recording late-start requests.

Document generator type, pacing, client/pod counts, latency timing, and timeout accounting. Never exclude timeouts from p99 reports.

### 24.4. Warm-Up, Steady State, and Recovery

1. Prepare identical datasets and indexes; wait for index builds to finish.
2. Let replicas, commit logs/compactions, and storage settle to baseline.
3. Warm up pools, JIT, and caches consistently.
4. Run long enough to trigger background work (flushes/merges/rewrites).
5. Record throughput/latency/lag/disk per minute.
6. Run controlled node faults only in isolated staging when evaluating durability.
7. Reconcile stable business IDs and versions.
8. Reset datasets or restore snapshots between experiments.
9. Repeat runs to avoid run-order bias.
10. Archive versions, hardware, topology, write concerns, and policies.

### 24.5. Measure Mixed Read/Write Workloads Too

An index that lowers writes/s while slashing read p99 can be a net win. Run **write-only isolation** to measure cost and **mixed workloads** to assess overall value. Never drop an essential index based solely on an insert-only benchmark.

### 24.6. Minimum Results Template

| Group | Contents |
|---|---|
| Test identity | Config checksum, test ID |
| Engine | Version, topology, driver |
| Workload | Distribution, item sizes, updated fields |
| Contract | Consistency/write concern, RPO target |
| Throughput | Distinct logical writes/s |
| Latency | p50/p95/p99, errors/timeouts |
| Retry/correctness | Attempts, unknown, conflicts, missing IDs |
| Resource cost | CPU, heap, disk I/O, network |
| Background | Compaction/merge/replication backlog |
| Recovery | Results after controlled failover |
| Financial | Storage, capacity units, egress |
| Repeatability | Run count, variance, known limitations |

## 25. Write Amplification and Capacity Sizing

Consistent denominators prevent invalid comparisons:

\[
WA_{\mathrm{local}} =
\frac{\text{physical bytes written on a node over a measured interval}}
{\text{logical mutation payload bytes attributed to that node}}
\]

Cluster-wide:

\[
WA_{\mathrm{cluster}} =
\frac{\text{sum of physical storage bytes written on relevant nodes}}
{\text{logical payload bytes for distinct business writes}}
\]

The two ratios are not interchangeable: cluster WA includes replica writes while local WA does not. Logging, compaction, and snapshot/index builds can occur outside the write interval; measure over sufficiently long intervals or document deferred work explicitly.

### 25.1. Byte Sizing Example from Hypothetical Measurements

Suppose 5,000 **distinct logical inserts/s**, each with a 2 KiB normalized payload, and steady-state cluster write amplification was measured at **6×**:

~~~text
Logical writes:
  5,000 × 2 KiB/s = 10,000 KiB/s
  ≈ 9.77 MiB/s

Cluster physical write I/O:
  9.77 MiB/s × 6 ≈ 58.6 MiB/s
~~~

The factor 6 is a **hypothetical measured result**, not derived automatically from replica and index counts. 58.6 MiB/s is the modeled cluster total, not a single disk's share: allocate across nodes, shards, and hot partitions, adding peak factors, headroom, and separate read/network I/O.

### 25.2. Peaks and Backlog Recovery

An average of 2,000 writes/s with a 10-minute flash sale at 8,000 writes/s can build deep log and replica apply backlogs. Afterward, the cluster still drains deferred compaction/replication work, slowing subsequent traffic. Capacity sizing requires:

- Peak write bytes/s and burst duration.
- Backlog growth rate at peak.
- Post-burst catch-up/drain rate.
- I/O headroom with one replica/node down.
- Headroom during index builds or rebalances.
- Temporary disk space for compaction/merges.

### 25.3. What Does Storage Amplification Include?

100 GiB of logical live data may need extra storage for:

- Intra-region and multi-region replicas.
- Secondary/search/graph indexes and materialized views.
- WAL/journals/commitlogs/oplogs/translogs.
- Stale versions, tombstones, and merge temp files.
- Backups, snapshots, and PITR retention.
- Backfill, restore, and resharding/rebalance artifacts.
- Durable outbox, CDC logs, and DLQ retention.

Avoid double-counting vendor-included items or mixing compressed and uncompressed bytes. Use observed capacity allocations, clearly separating "logical live bytes" from each billable storage tier.

### 25.4. Network Replication Also Costs Money

Cross-region writes carry network egress or replicated-write charges on managed services outside local disk WA. Cutting write latency via async replication trades higher RPO/visibility lag and does not necessarily reduce total cost.

### 25.5. Decide by Data Value

Order/payment ledgers may justify strict durability despite higher p99; rebuildable caches can use weaker persistence. Never force a single write concern across an entire platform: evaluate by **record class, acceptable loss, authoritative status, and downstream rebuildability**.

## 26. Anti-Patterns When Optimizing Write Speed

| Anti-pattern | Risk | Alternative |
|---|---|---|
| Dropping unique index for TPS | Duplicate Order IDs | Keep constraints / conditional writes |
| Disabling journal/logs without RPO check | Crashes lose ACKed writes | Policies tied to failure models |
| Treating HTTP 200 as all bulk items succeeded | Misses per-item errors | Result reconciliation |
| Counting attempts as new orders | Retries fake higher TPS | Distinct logical identities |
| Retrying `INCR` after timeout | Double-counted values | Idempotent event/operation IDs |
| Adding every secondary index "just in case" | Higher disk/CPU/write latency | Index per actual queries |
| Dropping indexes blindly for slow inserts | Read scans/p99 spike | Mixed-workload A/B tests |
| Calling `w:1` majority on RF=3 | Lacks majority ACK/failover proof | Explicit write concern |
| Equating majority ACK with backup | Accidental deletes replicate too | Backup/PITR + restore tests |
| Equating write ACK with search visibility | Eventual lag | Explicit read/refresh contract |
| Raising concurrency during throttling | Queue/retry storms | Admission control / backoff |
| Multi-partition Cassandra BATCH for TPS | Coordinator overload | Bounded async CQL writes |
| Ignoring compaction in short benchmarks | Throughput collapses after warm-up | Long steady-state runs |
| Equating Redis WAIT with AOF fsync | Crash loss window remains | Proper persistence policy |
| Assuming MongoDB `wtimeout` means rollback | Double inserts on retry | UNKNOWN handling / readback |
| Ignoring GSI write capacity | DynamoDB throttling | Per-index capacity tracking |
| Neo4j `MERGE` without constraints | Duplicate graph nodes | Unique business identities |
| Neo4j `MATCH` before write scanning graph | High p99 | Indexes and query plans |
| Forcing search refresh on every record | Segment overhead | Batch/refresh policies |
| Equating ClickHouse async ACK with durable flush | Blind to pending buffers | Verify flush settings |
| Recording only successful benchmark writes | Hides UNKNOWN/conflicts | All-outcome accounting |
| Publishing TPS after 60s warm-cache run | Misses background debt | Cold + sustained trials |
| Unauthorized fault injection in production | Outages / data loss | Isolated staging |
| Weakening durability without approval | Violates business SLAs | Risk/change review |
| Conflating replicas and projections | Misunderstands recovery | Per-store consistency models |
| Unbounded retries across SDK and app | Load amplification | End-to-end retry budgets |
| Ignoring billable index storage | Cloud bills surge | Cost-per-logical-write |

### 26.1. Reviewing a Proposal to Increase Writes/s

1. Does it raise **logical successful writes** or merely attempts/s?
2. Do RPO, failover, and correctness contracts change?
3. Do replica lag and compaction debt stay stable over hours?
4. How does dropping indexes impact read p99?
5. Do UNKNOWN, timeout, or rejected counts increase?
6. How does cost per logical business record change?
7. If a node/AZ fails, which SLOs still hold?
8. Are rollback plans and post-rollout data reconciliation ready?

## 27. From Symptoms to Root Causes

| Symptom | Hypothesis | What to observe |
|---|---|---|
| Insert p99 rises after adding index | Index maintenance/contention | CPU/cache, index size, query plans |
| Status updates slow while inserts unchanged | Indexed status key churn | Which indexed fields change |
| `w:1` fast while `majority` slow | Replica ACK/network lag | Replication lag, RTT, write concern |
| Cassandra fast initially then drops | Compaction/flush debt | SSTables, pending compactions |
| Redis p99 spikes periodically | AOF rewrite/RDB snapshot/COW | Persistence and memory metrics |
| Neo4j writes slow on large graph | `MATCH` fan-out/locks | `PROFILE`, DB hits, constraint conflicts |
| DynamoDB base writes throttled | GSI or hot partition | GSI capacity / partition skew |
| Search bulk HTTP 200 yet missing docs | Per-item errors, refresh lag | Per-item outcomes, visibility |
| ClickHouse many small parts | Tiny insert batches | Part count, merge backlog |
| Failover loses recent writes | Weak ACK / async replication | Write concern vs recovered IDs |
| Write ACK fast, reads stale | Secondary/index lag | Read path, consistency |
| Higher concurrency → more 5xx | Saturation/retries | In-flight, queues, throttling |
| Disk full despite small live dataset | Replicas/indexes/logs/compaction | Component disk accounting |
| Duplicate orders after timeouts | Retries without stable keys | Idempotency/operation history |
| Cloud bill spikes after GSI | Secondary-index writes/storage | Per-index cost allocation |

### 27.1. Never Guess Bottlenecks from One Metric

A p99 spike can stem from JVM GC, connection pool wait, disk fsync, replica lag, or hot partitions. Combine request tracing, driver metrics, and DB metrics against baselines and current workloads before turning off replication or indexes.

### 27.2. Regression Guards on Changes

Rolling out weaker write concerns or fewer indexes needs guardrails on write p99, read p99, timeout/unknown rates, replication lag, disk pressure, and recovery behavior. If invariants or RPO break, roll back or fix immediately even if throughput jumped.

## 28. Selection Matrix Based on Business Requirements

| Workload | Priority | Common decisions to weigh |
|---|---|---|
| Authoritative Order ledger | Zero lost/duplicate logical orders | Unique identity, write concern/quorum, idempotency, backups |
| Rebuildable product cache | Latency, throughput, availability | Redis memory/eviction/persistence per SLA |
| Cassandra event timeline | Write throughput and partition queries | Partition keys, CL, compaction/retention |
| Neo4j recommendation graph | Accurate relationships and fast traversals | Constraints/indexes, transaction scopes |
| DynamoDB customer state | Managed capacity, availability, key spread | GSIs/LSIs, conditional writes, capacity modes |
| Search logs/analytics | High ingest, tolerant of delayed visibility | Batching, refreshes, shards/replicas |
| Financial counter | Exactly-once logical effect | Conditional transactions/event ledgers; no blind retries |
| Multi-region audit | Recovery and integrity | Cross-region replication, backups, conflict policies, reconciliation |

### 28.1. Guarantee Changes Must Go Through Business Owners

Dropping `majority` to `w:1`, enabling async ACKs, or cutting replicas makes benchmarks faster, yet cannot be treated as "pure performance tuning" because it alters failure models and RPO. Require data-owner sign-off, rollback plans, and recovery tests.

### 28.2. Optimize Reads and Writes Together

An index or read model can add write work while saving massive read scans, meeting query p99, or enforcing constraints. Base decisions on total system cost/SLOs and representative read:write ratios—never insert-only microbenchmarks.

### 28.3. Pick the Simplest Design Satisfying the Contract

Never introduce multiple stores when one database and one read cache suffice. Every new replica, index, materialized view, and projector adds write overhead, failure modes, and reconciliation duties. Add components only when justified by verified access patterns, isolation, or recovery needs.

## 29. Case Study: Order Service Wants Higher Write TPS Without Losing Orders

A Java/Spring Boot platform uses a MongoDB replica set as the authoritative source, Redis as cache, and Cassandra for timelines. Peak traffic hits 3,000 Orders/s; business rules enforce uniqueness on `(tenantId,orderId)`, p99 limits, and strict RPO after primary failures. Someone proposes "disable journaling, drop write concern to `w:1`, and remove secondary indexes." Evaluate reads, writes, durability, and correctness together.

### 29.1. Actual Workload

~~~text
MongoDB Orders:
  _id = canonical tenantId + orderId
  tenantId, orderId, customerId, createdAt
  status, totalCents, version

Q1: lookup order by stable key
Q2: recent orders by customer + createdAt
Q3: pending orders by status + createdAt

C1: insert-only Order
C2: update status if expected version matches
~~~

Indexes:

~~~text
I0: _id primary
I1: (tenantId, customerId, createdAt)
I2: (tenantId, status, createdAt)
I3: unique (tenantId, orderId), if primary key encoding
    does not already enforce the same invariant
~~~

If `_id` is already the canonical unique key, I3 may be redundant; prove it with schema and concurrency tests before removing. Never remove Q2/Q3 indexes based on insert TPS alone, as they prevent costly read scans.

### 29.2. Write Pipeline and Outbox

~~~mermaid
flowchart TD
    A["Java Order API"] --> B["MongoDB Order + outbox transaction"]
    B --> C["Order ACK per write concern"]
    B --> D["Durable outbox delivery"]
    D --> E["Cassandra timeline idempotent projection"]
    D --> F["Redis cache refresh"]
~~~

To make Order and outbox atomic, commit both inside a MongoDB-supported transaction per contract. Two separate repository calls in a Java service do not create a transaction.

### 29.3. Single-Variable Experiments

| Run | Secondary indexes | Write policy | Batch | Purpose |
|---|---:|---|---:|---|
| A | 2 | w:1 | 1 | Baseline |
| B | 2 | majority+j:true | 1 | Isolate durability cost |
| C | 3 | majority+j:true | 1 | Isolate extra-index cost |
| D | 3 | majority+j:true | 100 | Isolate batching |
| E | 3 | majority+j:true | 100 | Controlled failover/recovery |

Hold record sizes/distributions, topology, hardware, driver version, read traffic, and operation mix constant. Run E injects a fault unlike Run D, so do not use the D/E TPS gap to measure index cost.

### 29.4. **Completely Hypothetical** Results Table for Analysis Practice

| Run | ACKed writes/s | p99 ACK | End-of-run replica lag | Notes |
|---|---:|---:|---|---|
| A | 15,500 | 25 ms | 45 s | Fast ACK, RPO unmet |
| B | 11,800 | 58 ms | 2 s | Stronger ACK |
| C | 9,900 | 72 ms | 2 s | Extra index maintenance |
| D | 12,600 | 67 ms | 2 s | Batching amortizes overhead |
| E | 9,100 | 140 ms | Lag drained post-recovery | Fault scenario |

Never present these figures as actual MongoDB benchmarks. Config A achieves peak TPS yet fails authoritative data requirements. Config D may strike the right balance if mixed read/write SLOs, memory, durability, latency, and retry correctness all pass.

### 29.5. Lost ACK and Safe Retries

~~~text
Order order-7001
  -> DB commit
  -> ACK lost
  -> Java timeout
  -> readback stable (tenantId,orderId,version,payloadHash)
  -> matching record found
  -> mark satisfied, do not generate a random new Order ID
~~~

If readback lacks trustworthy consistency or indexes lag, never assume "not written." Keep `UNKNOWN` and run bounded/idempotent reconciliation.

### 29.6. Reconciling 10,000 Orders After an Outage

Suppose a test manifest contains 10,000 distinct IDs:

~~~text
Initial:
  confirmed satisfied: 9,850
  business conflict: 50
  unknown outcomes: 100
  total: 10,000
~~~

Readback confirms 70 `UNKNOWN`s already wrote valid Orders; the remaining 30 retry safely with the same stable key and confirm:

~~~text
Final:
  confirmed satisfied: 9,850 + 70 + 30 = 9,950
  conflicts: 50
  unresolved: 0
  total: 10,000
~~~

This is **simulated data illustrating the reconciliation method**; real runs may still leave unresolved `UNKNOWN`/`CONFLICT` cases that must be reported separately. Never substitute HTTP success counts for identity/version verification.

### 29.7. Case Study Conclusion

Select policies meeting RPO/RTO and query p99; preserve uniqueness and idempotency; measure **sustainable** throughput including replica lag, index maintenance, and background work; maintain failover/restore procedures; track unknown outcomes; and roll out only with guardrails and owner sign-off. A 20% boost in ACK TPS that loses promised Orders is a severe regression, not an optimization.

## 30. Hands-On Exercise: Benchmarking Indexes, Replicas, and Durability with Data Reconciliation

**Objective:** in a test environment, demonstrate the impact of at least one secondary index and one acknowledgment policy on throughput, p99, resource cost, and recovery. Use MongoDB as the primary backend and pick one secondary backend from Cassandra, Redis, Neo4j, DynamoDB, or a specialized store.

### Part A — Prepare Manifest and Test Dataset

Generate 100,000–1,000,000 synthetic records with stable business IDs and varying payload sizes. Example:

~~~json
{
  "tenantId": "tenant-a",
  "orderId": "order-000100",
  "customerId": "customer-42",
  "createdAt": "2026-11-29T08:00:00Z",
  "status": "NEW",
  "totalCents": 125000,
  "version": 1
}
~~~

Sample workload:

~~~text
10% small, 80% medium, 10% large

60% inserts
30% updates (including indexed fields)
10% deletes or TTL-like lifecycle

Key distributions:
  uniform
  heavily skewed (hot tenant/key)
~~~

Ratios are lab suggestions, not production recommendations. Never copy real sensitive data into benchmarks.

### Part B — MongoDB Index Matrix

1. Create the collection with required primary identity/unique constraints.
2. Run baseline inserts/updates with only essential indexes.
3. Add a compound index for Q2 (customer history).
4. Rerun the exact workload and compare p99 and index/disk sizes.
5. Add an index for Q3 (status queue).
6. Compare write p99 and Q2/Q3 read p99 under a mixed workload.
7. Compare updating an indexed status field vs an unindexed field.
8. Measure replica oplog/lag, disk I/O, and cache usage.
9. Reconcile counts and payload hashes for stable Order IDs.
10. Write a keep/drop recommendation grounded in the read/write trade-off.

### Part C — Durability Matrix Under the Same Workload

On a test replica set, test:

~~~text
Case 1: w:1
Case 2: majority
Case 3: majority + j:true
~~~

Document actual MongoDB server settings: if `majority` already includes journal acknowledgment under your configuration, Cases 2 and 3 may behave nearly identically; never claim a guaranteed difference without verifying. Measure p95/p99, throughput, write-concern timeouts, disk sync, replication lag, and recovery after controlled failover.

### Part D — Choose One Additional Backend

| Backend | Controlled variables | What to observe |
|---|---|---|
| Cassandra | CL `ONE`/`LOCAL_QUORUM`, constant RF | ACKs, replica health, compaction |
| Redis | AOF `everysec`/`always` and snapshots | fsync, p99, crash recovery |
| Neo4j | Unique constraints, batch sizes | Query plans, write latency, conflicts |
| DynamoDB | Base table vs adding GSI projection | Capacity consumed, throttling, cost |
| Search | Refresh/replica/bulk policies | Visibility, per-item errors, segments |
| ClickHouse | Row-by-row vs batched inserts | Parts/merges, sustainable throughput |
| Time-series | Distinct vs colliding point identities | Logical event count post-ingest |

Never compare "MongoDB 10,000 writes/s vs DynamoDB 20,000 writes/s" unless payloads, key distributions, indexes, and durability/consistency contracts are equivalent.

### Part E — Required Java Load Generator Features

- Deterministic input seed and source manifest.
- Stable `operationId`/`businessKey` and `payloadHash`.
- Bounded item counts and bytes per batch.
- Bounded in-flight requests and total queue depth.
- Explicitly documented open-loop or closed-loop mode.
- Configurable write concern/consistency level—never hardcoded to the weakest setting.
- Latency histograms including protocol timeouts.
- Separate counters: intended, attempted, acknowledged, conflict, rejected, unknown, reconciled.
- Bounded retries with backoff and jitter.
- Key- and version-based readback/verification after every run.
- Reports recording config hash, backend/driver versions, duration, and fault events.

### Part F — Fault Injection

| Scenario | Required outcome |
|---|---|
| Lost ACK after commit | `UNKNOWN` detected, no double insert |
| Slow secondary/replica | Majority latency/lag quantified |
| One Cassandra node unavailable | CL/failure semantics explained |
| Power-loss-style Redis restart in test | RDB/AOF recovery observed, not guessed |
| DynamoDB GSI throttling | Proper error retries, no storm |
| Neo4j uniqueness conflict | Invariant never silently violated |
| Compaction backlog | Sustained throughput measured long enough |
| Search bulk partial failures | Per-item statuses tracked, no dropped records |
| ClickHouse async flush delay | ACK and visibility kept separate |
| Index build under load | Headroom and rollback verified |
| Near-full disk in isolated env | Alerts/admission engage, safe test stop |

Never inject faults into production without authorization. Explicitly state the **tested failure model**; surviving a single-node crash does not prove safety against multi-region disasters.

### Part G — Calculation Exercise

A system receives 5,000 Orders/s, averaging 2 KiB payload, with a measured **cluster WA=6** over a sufficiently long interval.

1. Compute logical ingest in MiB/s.
2. Compute cluster-wide physical storage writes in MiB/s.
3. Why can you not divide that total bytes/s evenly across every node?
4. If peak jumps 4× for 10 minutes, what other metrics must be measured beyond disk throughput?
5. If two GSIs are added, why can you not simply multiply bytes by three to forecast load?
6. When removing a secondary index raises read p99, are write-benchmark results alone enough to decide?
7. If `w:1` ACKs faster than `majority` yet failover loses some acknowledged orders, which fits a strict business RPO?
8. Why must a timed-out request never automatically be counted as permanently rejected?

Answers to the two numerical steps:

~~~text
Logical throughput:
  5,000 × 2 KiB = 10,000 KiB/s ≈ 9.77 MiB/s

Cluster physical writes:
  9.77 × 6 ≈ 58.6 MiB/s
~~~

The remaining questions require explaining topology, backlog/recovery, index entry sizes, and correctness rather than arithmetic alone.

### Part H — Acceptance Criteria

| Item | Evidence |
|---|---|
| Test reproducibility | Manifest, seed, config hashes |
| Write amplification | Local/cluster scope and measured bytes |
| Index costs | A/B metrics, query plan/read impact |
| Replication | RF, lag, replica ACK thresholds |
| Durability | Journal/commitlog/ACK semantics explicitly documented |
| Throughput | Distinct successful business writes/s |
| Latency | p50/p95/p99 and timeouts |
| Background work | Compaction/merge/rewrite/recovery metrics |
| Correctness | Expected IDs vs actual IDs/versions/hashes |
| Retries | Idempotent unknown resolution |
| Cost | Storage, network, capacity units |
| Failure model | Controlled fault and recovery evidence |
| Decision | Fit to RPO/RTO/SLO, trade-off/rollback plan |

**Passing criteria:** at least one conclusion backed by A/B data, zero discrepancies in business record counts, clear explanation of index and durability threshold costs, and a recommendation aligned with data requirements rather than peak write TPS alone.

## 31. Self-Assessment Questions

1. Why can a single Java <code>save()</code> generate multiple disk writes?
2. How does write latency differ from write throughput?
3. How does local-node write amplification differ from cluster-wide write amplification?
4. How does storage amplification differ from write amplification?
5. Why can you not multiply index count × RF to compute exact physical bytes?
6. How many index entries can a single document insert update?
7. Does updating an unindexed field necessarily update every index?
8. What correctness role does a unique index play beyond read speed?
9. How can a multikey/array index increase write amplification?
10. Does TTL expiration create background work?
11. How do B-tree and LSM write paths differ in principle?
12. Why can an LSM store write fast initially and stall once compaction backlog builds?
13. How do tombstones affect reads, writes, and retention?
14. Does replication factor mean the same thing as write concern?
15. Does adding replicas automatically increase leader write throughput?
16. How does replica lag affect failover and RPO?
17. How do MongoDB <code>w:1</code> and <code>majority</code> ACKs differ?
18. What does MongoDB <code>j:true</code> request?
19. Does <code>wtimeout</code> prove an operation rolled back?
20. Why does a majority ACK not replace backups?
21. Does a write ACK guarantee secondary reads see the write immediately?
22. Do the MongoDB journal and oplog serve the same role?
23. When a compound index is added, how do inserts and status updates change?
24. Why can MongoDB sharding still suffer hot shards?
25. Which stages do Cassandra commit logs, memtables, and SSTables belong to?
26. How many ACKs does Cassandra `LOCAL_QUORUM` typically require with local RF=3?
27. Does consistency level automatically guarantee fsync on every replica?
28. What coordination cost does LWT pay in exchange for invariants?
29. Why is Cassandra `BATCH` not a bulk throughput tool across partitions?
30. How do Redis RDB snapshots and AOF differ in crash loss windows?
31. Does Redis AOF <code>everysec</code> strictly guarantee at most one second of data loss in every failure?
32. What background costs does a Redis AOF rewrite incur?
33. Does Redis `WAIT` mean replicas have fsynced?
34. When using `WAIT`, why does Redis client connection scope matter?
35. What problem does a Neo4j uniqueness constraint solve for `MERGE`?
36. Does a Neo4j transaction roll back side effects in Redis?
37. How do DynamoDB GSI projections change write capacity and storage?
38. Why do DynamoDB query/access patterns govern how many GSIs to create?
39. Is `BatchWriteItem` equivalent to `TransactWriteItems`?
40. Does DynamoDB on-demand eliminate throttling or hot partitions?
41. How does search refresh differ from translog durability?
42. Why does bulk indexing HTTP 200 still require checking individual item outcomes?
43. What cost do many tiny ClickHouse MergeTree inserts cause?
44. Does an async insert ACK always mean data is durable on disk?
45. How can TSDB point collisions skew logical event counts?
46. Why does a 60-second benchmark fail to capture sustained throughput?
47. How can a closed-loop load generator mask queuing latency?
48. If a request times out after commit, what identity/postcondition should Java use to reconcile?
49. In capacity sizing, why must you account for post-burst compaction and replication backlogs?
50. To decide on dropping an index or changing write concern, what evidence is needed regarding **write throughput, read latency, RPO/RTO, and data actually retained**?

**Conclusion:** A NoSQL write can trigger multiple index updates, logging/journaling, replication, quorum coordination, and background tasks like compaction or segment merges. These costs cannot be deduced accurately from replica or index counts alone; measure alongside data models, workloads, and failure policies. MongoDB, Redis, Cassandra, Neo4j, DynamoDB, and search/time-series stores have distinct write paths and ACK/durability contracts. True optimization is not blindly picking the fastest ACK setting, but finding **sustainable throughput with p99, cost, and data-loss guarantees matching the business**, while preserving idempotency, per-record reconciliation, backup/restore, and verifiable failover testing.
