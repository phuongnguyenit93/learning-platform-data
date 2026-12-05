# Commit Log, Memtable, SSTable, and Write Stages in Cassandra

In **Spring Data Cassandra**, a `repository.save(entity)` or `cassandraTemplate.insert(entity)` call can look just like a relational database write. However, Apache Cassandra uses a storage architecture optimized for distributed writes: data is routed to replicas, passes through the **commit log** and **memtable**, and is written into immutable **SSTable** files. Afterward, **compaction** merges those SSTables according to the configured strategy.

Understanding this path helps distinguish when a request is acknowledged from when data appears in an SSTable, evaluate crash recovery, interpret performance metrics accurately, and design query-driven tables.

## 1. Three Core Components

| Component | Location and Characteristics | Primary Responsibility | When Does It Change? |
|---|---|---|---|
| **Commit log** | Sequential append-only log on disk, organized into segments | Persists mutations so un-flushed data can be recovered after a node crash | Appended on every mutation; old segments are reclaimed once their data is safely in SSTables |
| **Memtable** | In-memory write structure per node, associated with a table | Holds and sorts recent changes to serve fast writes and reads | Updated on writes; during flush, the active memtable becomes immutable to new writes |
| **SSTable** (*Sorted String Table*) | Ordered data file set on disk, immutable once created | Stores durable flushed data; supports lookups by partition/clustering key | Created by flush or compaction; old files are never modified in place |

A mutation can be an insert, update, delete, or a write with TTL. One partition may simultaneously have versions of data in a memtable and across multiple SSTables. On reads, Cassandra must merge the relevant sources while accounting for timestamps, tombstones, and data reconciliation rules.

> **Key distinction:** the commit log serves **recovery**, the memtable serves **in-memory writes**, and SSTables serve **long-term storage**. Write acknowledgement does not mean Cassandra has already flushed that mutation to an SSTable.

## 2. Distributed Context: Coordinator, Replica, and Consistency Level

The application connects through the Cassandra driver (used by Spring Data Cassandra). The node receiving a request acts as **coordinator**: it determines the replicas responsible for the partition using the partition key and replication configuration, forwards the mutation to those replicas, and aggregates responses according to the chosen **consistency level** (CL).

Each replica runs its own **local** write path: writing the commit log, updating the memtable, and sending an acknowledgement after completing the steps required by Cassandra's write mechanism. The coordinator may return a result before all replicas reply, depending on CL.

```mermaid
flowchart TD
    A["Spring Data Cassandra Application"] --> B["Cassandra driver"]
    B --> C["Coordinator"]
    C --> R1["Replica 1"]
    C --> R2["Replica 2"]
    C --> R3["Replica 3"]
    R1 --> W1["Commit log → Memtable"]
    R2 --> W2["Commit log → Memtable"]
    R3 --> W3["Commit log → Memtable"]
    W1 --> K["Coordinator aggregates ACKs per CL"]
    W2 --> K
    W3 --> K
    K --> B
    W1 -. "later flush" .-> S1["SSTable on disk"]
    W2 -. "later flush" .-> S2["SSTable on disk"]
    W3 -. "later flush" .-> S3["SSTable on disk"]
```

Consider a keyspace with **replication factor = 3** in one datacenter:

- With `LOCAL_ONE`, the coordinator can return success after a valid response from **one replica in the local datacenter**.
- With `LOCAL_QUORUM`, a majority of replicas in that datacenter is required, meaning **two out of three** in this example.
- With `ALL`, responses from all required replicas must arrive; write availability drops whenever any replica stops responding.

CL governs **how many responses are required to acknowledge a request**, not directly when a memtable flushes to an SSTable. Mechanisms like hinted handoff and repair address separate aspects of replica synchronization; a successful write at a low CL must not be taken as proof that every replica already shares identical state.

## 3. The Local Write Path, Stage by Stage

Suppose the application writes order events to a table designed to be queried by customer/tenant and day:

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Here, `(tenant_id, bucket_day)` is the **composite partition key**; `occurred_at` and `event_id` are **clustering columns**. Rows for the same tenant and day reside in one logical partition, ordered by the clustering key. This design serves latest-by-tenant/day queries, though data volume inside each partition still needs monitoring.

A corresponding CQL write operation:

```sql
INSERT INTO events_by_tenant_day
    (tenant_id, bucket_day, occurred_at, event_id, payload)
VALUES (?, ?, ?, ?, ?);
```

On each replica receiving the mutation, the general flow is:

1. **Receive mutation:** the replica identifies the target table and partition. Data is represented with metadata such as timestamp and optional TTL.
2. **Append commit log:** the mutation is appended to the sequential log. This enables replay if the node restarts before the mutation is flushed.
3. **Update memtable:** the change enters the in-memory structure, coexisting with older versions already stored in SSTables.
4. **Return ACK to coordinator:** once the local write satisfies the write mechanism's condition, the replica responds; the coordinator waits for enough ACKs per CL.
5. **Asynchronous flush:** later, the memtable is written to an SSTable once a flush trigger is reached. This does not happen per `INSERT`.
6. **Background compaction:** Cassandra can merge multiple SSTables, discard obsolete versions, and purge tombstones once safe conditions are met.

```mermaid
flowchart LR
    M["Mutation from coordinator"] --> L["Append to commit log"]
    L --> T["Update memtable"]
    T --> A["ACK"]
    T -. "flush threshold reached" .-> F["Flush memtable"]
    F --> S["New SSTable"]
    S -. "background task" .-> C["Compaction"]
    C --> N["Replacement SSTable"]
```

This diagram shows the logical sequence, not a guarantee that every Cassandra version shares the same execution schedule or disk-sync configuration. The **commit log sync** mechanism directly affects crash durability guarantees during power loss or OS failures.

## 4. Commit Log: Why Keep a Log Even After ACKing?

The commit log follows a principle close to *write-ahead logging*: keeping a record of changes so that if the in-RAM memtable is lost, the node can reconstruct un-flushed mutations. Sequential writes are typically far friendlier to disks than randomly modifying many spots across a large dataset.

Example timeline:

| Time | State of New Mutation |
|---|---|
| T1 | Mutation has been written to the commit log and memtable |
| T2 | Replica has ACKed, though no SSTable contains the mutation yet |
| T3 | Node stops abruptly; in-RAM memtable is lost |
| T4 | Node restarts and replays the required commit log entries |
| T5 | Mutation is restored into writable memory state and remains eligible to be flushed |

Replay works only if **the corresponding commit log entry exists and was durably persisted**. Do not interpret an ACK as a promise that *every mutation was immediately fsynced to disk*. Cassandra offers commit log sync modes, commonly:

- **`periodic`:** syncs the commit log at a configured interval; optimizes throughput/latency balance, but leaves a risk window of losing the newest mutations if a failure loses un-synced data before it hits storage.
- **`batch`:** syncs groups of mutations before acknowledging under this mode's rules; typically trades higher write latency for tighter durability boundaries.

Exact parameters and behavior depend on version, `cassandra.yaml` configuration, filesystem, and hardware. **Replication and consistency level do not substitute for understanding per-replica durability settings.**

The commit log is divided into **segments**. One segment can contain mutations for multiple tables/memtables. Cassandra can only reclaim a segment once all required data in that segment has been flushed or is no longer needed for recovery; thus old segments can still occupy space even if some tables have finished flushing.

If the commit log keeps growing, inspect flush progress, disk throughput, and memtable activity rather than assuming every large segment is an error.

## 5. Memtable and Flush: Moving from RAM to SSTable

The memtable absorbs recent mutations. When a memtable needs flushing, Cassandra allocates a new active write structure and writes the old memtable's contents to an SSTable on disk. Flush triggers include memory pressure, commit log limits, and manual operational flushes.

Key points to grasp:

- **Flush is not a transaction commit.** Cassandra can acknowledge a write before flushing; the commit log preserves replayability during that interval.
- **Flushing creates a new SSTable.** Old SSTables are never overwritten in place, so multiple generations of SSTables can simultaneously hold data for one partition.
- **Cassandra sorts data by key inside SSTables.** Auxiliary structures such as indexes, summaries, and Bloom filters help locate positions or skip irrelevant SSTables on the read path.
- **Flush is background I/O work.** If flush speed cannot keep up with write rate, memtable/commit log pressure and latency can rise.

Performance-wise, this architecture avoids updating a massive data file on every mutation. In return, the system accepts **write amplification** from flushes and compaction, along with **read amplification** when a query must inspect multiple SSTables.

## 6. SSTable and Compaction: Why Doesn't UPDATE Modify Old Data Directly?

SSTables are immutable. When updating the same primary key, Cassandra writes a **new mutation version** to the commit log/memtable and later into a new SSTable. On reads, the system reconciles versions using metadata such as timestamps and tombstones to determine the valid result.

Example:

```sql
UPDATE events_by_tenant_day
SET payload = 'processed'
WHERE tenant_id = ?
  AND bucket_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

An `UPDATE` does not search and overwrite bytes inside an old SSTable. This property also explains why `INSERT`/`UPDATE` in Cassandra generally carry **upsert** semantics for the same key, unlike unique-key constraints and in-place updates expected in many relational databases.

**Compaction** reads a set of SSTables and produces replacement SSTables to reduce the number of files scanned on lookups, merge data versions, and reclaim obsolete data. Common strategies include:

| Strategy | High-Level Organization | When to Consider |
|---|---|---|
| **STCS** (*Size-Tiered Compaction Strategy*) | Groups SSTables of similar sizes | Write-heavy workloads willing to accept higher read amplification |
| **LCS** (*Leveled Compaction Strategy*) | Organizes SSTables into levels to bound overlap | Read-heavy workloads needing steadier read latency; trades higher compaction I/O |
| **TWCS** (*Time-Window Compaction Strategy*) | Groups data into time windows | Time-series workloads with TTL and largely chronological writes |

No single strategy fits every table. In particular, using **TWCS** requires evaluating updates to older data, out-of-order late writes, and TTL values; these factors can prevent time windows from being reclaimed as expected.

### Tombstones and TTL

Deleting data in Cassandra usually writes a **tombstone** so replicas know the data was deleted, rather than immediately wiping every copy on disk. Data whose TTL expires can also leave deletion markers that the read path and compaction must process.

```sql
DELETE FROM events_by_tenant_day
WHERE tenant_id = ?
  AND bucket_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

Compaction only drops tombstones once safe conditions are satisfied; timing settings such as `gc_grace_seconds`, replica repair health, and potential stale copies all matter. Purging tombstones too early before replicas converge can cause deleted data to reappear (*zombie data*). Therefore, **DELETE/TTL does not equate to immediate disk space reclamation**.

## 7. When a Node Fails: What Is Preserved?

Examine these cases to understand system boundaries:

| Scenario | Accurate Expectation |
|---|---|
| Node stops before ACKing; application gets a timeout | Cannot conclude the mutation definitely failed; some replicas may have applied it. On retry, account for duplicate writes or re-updates to the same key |
| Replica ACKed, mutation still in memtable with durably synced commit log | After restart, the node can replay the mutation from the commit log if not yet flushed |
| Replica ACKed, but mutation was only in an un-synced portion of commit log under `periodic` mode | If a failure loses un-fsynced data, risk of losing the mutation on that replica remains |
| Memtable flushed to SSTable and file persistence completed | Data is stored in SSTable; commit log entries for that mutation no longer need to be kept indefinitely |
| One replica temporarily lacks the mutation | Replica sync mechanisms and repair govern convergence; a `LOCAL_QUORUM` ACK does not prove all three replicas wrote it |

With RF=3 in the same datacenter, a **`LOCAL_QUORUM` write** paired with a **`LOCAL_QUORUM` read** overlaps in responding replica sets under normal conditions. This improves the likelihood of reading the latest write, but must not be equated with multi-row ACID transactions, nor does it bypass timestamp conflicts, network partitions, repairs, or application-level concurrency handling.

Additionally, a single CQL statement can mutate multiple cells; **atomicity within Cassandra's supported scope** must be distinguished from cross-table or multi-partition transactions. If business logic requires a condition like "write only if it does not exist," evaluate **lightweight transactions** such as `IF NOT EXISTS` with their consensus cost, rather than assuming an upsert validates conditions for the application.

## 8. Impact of Table Design on the Write Path

With Cassandra, design starts from **the queries to serve**, and only then selects partition key and clustering columns. The write path above works best when data is well distributed and SSTable/tombstone counts do not grow unchecked.

Example query suited to the events table:

```sql
SELECT occurred_at, event_id, payload
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND bucket_day = ?
LIMIT 20;
```

The query provides the full partition key and fetches the first 20 events in the defined clustering order. For long lists, use **paging state** via driver/Cassandra pagination; avoid relational SQL's incrementing `OFFSET` mindset. To view multiple days, the application should explicitly query multiple buckets and merge results as needed.

Decisions with direct impact:

1. **Partition key distribution:** poorly distributed keys create *hot partitions/hot nodes*, overloading one replica group with write traffic.
2. **Partition size:** if a single tenant writes massive event volumes per day, daily bucketing may still be too large; consider smaller buckets or adding a shard component, accepting more complex read logic.
3. **Clustering key:** determines ordering *within a partition*, useful for latest-N queries; clustering keys do not take over the partition key's load-distribution role.
4. **TTL and bulk deletes:** can generate heavy tombstones, slowing reads and adding compaction work.
5. **CQL Batch:** `BEGIN BATCH ... APPLY BATCH` is not a default speedup tool for independent writes across many partitions. Logged batches incur coordinator/batchlog overhead; weigh them against atomicity needs and data model.
6. **Off-key queries:** `ALLOW FILTERING` cannot fix a table modeled for the wrong queries; typically you should design dedicated query tables for major access patterns.

## 9. Connecting Spring Data Cassandra: From Entity to Mutation

Spring Data Cassandra handles object mapping and CQL execution, but **does not change Cassandra's internal write path**.

Outline mapping for the example table:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.repository.CassandraRepository;

@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Add appropriate constructor, getters/setters, and equals/hashCode.
}

@Table("events_by_tenant_day")
public class TenantEvent {
    @PrimaryKey
    private EventKey key;

    @Column("payload")
    private String payload;

    // Add constructor and getters/setters.
}

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, EventKey> {
}
```

This illustrates the mapping annotations; in a real project, each public class/interface usually resides in its own Java file, and `EventKey` must implement all key components fully. When calling:

```java
repository.save(event);

// Or at a more direct operation layer:
cassandraTemplate.insert(event);
```

Both approaches issue a write to Cassandra with the corresponding CQL semantics. There is no `flush()` step like in JPA to "finalize" mutations into SSTables: Cassandra manages memtable flushes and compaction autonomously.

When implementing, pay attention to:

- **Consistency level:** configure at the driver/session level or per statement when needed; `save()` by itself does not imply writing to every replica.
- **Timeouts and retries:** if the client times out, the coordinator/replicas may still have executed the write. For event creation flows, reusing a deterministic key across retries prevents creating duplicate rows from regenerating a new UUID each attempt.
- **Timestamps and overwrites:** multiple writes to the same primary key follow Cassandra's timestamp reconciliation. Do not expect relational row locking.
- **Paging:** prioritize queries supplying the proper partition key; use cursors/paging state when scanning large results.
- **Custom CassandraTemplate/CQL:** helpful for operations needing custom statements, TTLs, or complex queries, while still respecting partition keys, CL, and I/O cost.

**Note on the example:** keyspace/replication setup, Spring Data Cassandra dependencies, driver connection config, and entity initialization code are omitted to focus on the write architecture. When running in practice, create the keyspace and ensure schema/data types match the mapping.

## 10. Monitoring and Troubleshooting Performance Issues

When application write latency starts climbing, examine **the application, coordinator, replicas, and background tasks** together. Useful signals include:

| Symptom | Check First | Mitigation Direction |
|---|---|---|
| P95/P99 write latency spikes, a few nodes unusually busy | Token/partition distribution, hot keys, CPU, queues, and network | Adjust partitioning/bucketing, balance load; do not merely raise timeouts |
| Commit log disk usage rising or nearing limit | Flush backlog, disk I/O, memtables, commit log segments still referenced | Identify why flushes are lagging; evaluate I/O capacity and configuration |
| Many SSTables, reads slowing down over time | SSTables per query, pending compactions, compaction strategy | Tune strategy to access pattern; monitor compaction overhead |
| Reads return few rows yet consume heavy resources | Tombstone scans, TTL/deletes, overly wide partitions | Reduce designs creating unnecessary tombstones; pick suitable buckets and TTLs |
| Retries rising after timeouts | CL, active replica counts, network, saturation, idempotency | Classify errors and retry policies; keep keys deterministic and avoid retry storms |

Specific metrics can be inspected via JMX/metrics, tracing, Cassandra logs, and driver telemetry depending on your environment. Never judge write cost solely by `repository.save()` duration: **flush and compaction can occur after the request returns**, impacting other requests through shared CPU and disk I/O.

Do not automatically run `nodetool flush` after every write command. Manual flushing is an administrative tool for specific situations; calling it repeatedly can produce many tiny SSTables and increase compaction load.

## 11. Addressing Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`save()` returning means data is already in an SSTable." | Replicas typically ACK after the commit log/memtable write path; SSTables appear during later flushes. |
| "Consistency level `ALL` replaces durability controls." | CL governs cross-replica acknowledgements; commit log sync and local storage still carry their own guarantees. |
| "`UPDATE` directly edits old data files." | SSTables are immutable; new mutations are appended and reconciled during reads/compaction. |
| "Deleting data frees disk space immediately." | Tombstones and compaction/repair policies govern when deleted data is actually reclaimed. |
| "Cassandra writes fast, so any partition key works." | The partition key distributes load; hot partitions can break performance targets. |
| "Batching across many partitions is faster." | Logged multi-partition batches add coordination overhead; require a clear business justification. |

## 12. Self-Review Checklist When Designing a Write Flow

Before shipping a repository or `CassandraTemplate` write path to production, review:

1. **What is the primary query?** Does the table have matching partition key and clustering columns?
2. **How is write load distributed?** Could any tenant, device, or time window create a hot partition?
3. **What is the desired consistency level?** Are RF, datacenter topology, write/read CL, and node failure scenarios defined?
4. **What are power-loss durability requirements?** Do commit log sync settings and storage characteristics match acceptable risk?
5. **How are timeouts and retries handled?** Are mutations idempotent in key and business effect? Are `IF` conditions or application-level deduplication needed?
6. **How long does data live?** Are TTLs, tombstones, partition sizes, and compaction strategy aligned?
7. **Is operations observability in place?** Are latency, memtable flushes, commit log, SSTables, compaction, and tombstones monitored?

Remember one core chain: **driver sends mutation → coordinator selects replicas → replicas write commit log and memtable → ACK per consistency level → flush creates SSTable → compaction reorganizes SSTables**. This chain underpins both the fault tolerance and the performance boundaries of Spring Data Cassandra on a distributed data architecture.
