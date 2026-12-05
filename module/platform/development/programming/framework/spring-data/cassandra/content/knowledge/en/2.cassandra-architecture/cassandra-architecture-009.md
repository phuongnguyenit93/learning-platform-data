# Compaction, Tombstones, and Deleted Data Lifecycle

In Apache Cassandra, a `DELETE` statement does not immediately erase data bytes from disk. It creates a **tombstone** (a deletion marker) so replicas in the distributed system agree that older versions are no longer valid. Cassandra can only reclaim storage space when **compaction** merges SSTables and confirms that dropping the deletion marker is safe.

This lesson belongs to the **Cassandra Architecture** chapter of **Spring Data Cassandra**. Understanding this lifecycle lets you explain why a repository deleted records yet disk usage has not dropped, why aggressive TTLs can slow down queries, and why lowering `gc_grace_seconds` carelessly risks bringing deleted data back to life.

**After this lesson, you will be able to:**

- Describe the path of a mutation from memtable to SSTable, tombstone, and compaction.
- Distinguish logical deletion, TTL expiration, safe purge eligibility, and physical space reclamation.
- Choose a compaction direction suited to frequently updated data or time-series data.
- Structure deletes, TTLs, and performance monitoring via CQL, repositories, and `CassandraTemplate` while respecting partition keys, replicas, and consistency levels.

## 1. Why Doesn't Cassandra Delete In Place?

Cassandra uses a storage architecture modeled on a **Log-Structured Merge Tree (LSM-tree)**. Writes pass through the commit log and memtable; on flush, the memtable produces immutable **SSTables** on disk. An `UPDATE` does not modify the old cell inside an SSTable directly: the new version lives in the memtable or a separate SSTable.

For example, the same `status` column can be written at three points in time:

| Time | Data Written | Observed State on Read |
| --- | --- | --- |
| `t1` | `status = 'NEW'` | `NEW` |
| `t2 > t1` | `status = 'PAID'` | `PAID` |
| `t3 > t2` | `DELETE status` | `status` value no longer visible |

Those older versions have not necessarily disappeared from disk. Cassandra reconciles versions by **write timestamp** and conflict-resolution rules; a tombstone with a newer timestamp shadows older versions within the deleted scope.

```mermaid
flowchart TD
    W["INSERT / UPDATE"] --> M["Commit log + memtable"]
    D["DELETE"] --> T["Tombstone with write timestamp"]
    L["Write with TTL"] --> X["Expires: value becomes invalid, handled like a tombstone"]
    T --> M
    X --> R["Read: filters out expired data"]
    M --> F["Flush into immutable SSTable"]
    F --> R
    R --> C["Background compaction: read and merge SSTables"]
    C --> Q{"Tombstone eligible for safe purge?"}
    Q -->|"Not yet"| K["Keep tombstone in new SSTable"]
    Q -->|"Yes"| P["Drop tombstone and shadowed older versions"]
```

**Compaction** is a background task that reads selected SSTables, merges duplicate-key versions, retains valid values, and writes new output SSTables. Once the output is ready, the input SSTables can be discarded. As a result, compaction reduces the number of SSTables checked on reads and can reclaim disk space. In exchange, it consumes CPU, I/O, and temporary disk space while files are rewritten.

Never conflate three distinct events:

1. **No longer returned in queries**: a tombstone or TTL hides the data logically.
2. **Old enough to be considered for reclamation**: `gc_grace_seconds` has elapsed alongside other safety conditions.
3. **Physically removed**: compaction has actually processed the relevant SSTables and dropped the old data.

## 2. How Are Tombstones Formed?

A **tombstone** is a deletion marker carrying timestamp metadata and deletion scope. Cassandra must propagate this marker across replicas because replicas can receive updates at different times or experience temporary disconnections.

Common sources of tombstones:

| Action | Consequence | Notes |
| --- | --- | --- |
| `DELETE column` | Tombstone for that column value | The row may still exist via other columns |
| `DELETE` a row | Tombstone for the row/values within the deleted scope | Old versions in other SSTables may still exist physically |
| `DELETE` a partition or clustering range | Deletion marker for the partition or row slice | One marker can shadow many rows; reading that range still incurs cost |
| `INSERT/UPDATE ... USING TTL` | Value is written with an expiration timestamp; afterward treated as deleted | TTL does not guarantee SSTable files are reclaimed right on time |
| Writing `null` in certain update paths | May be interpreted as a column deletion | Behavior depends on the statement and framework mapping; avoid relying on `null` as an ambiguous delete contract |

A single tombstone can shadow data across multiple SSTables—it does not have to live in the same file as the old value. On reads, the system must combine data from the memtable and relevant SSTables to determine which values remain valid.

### CQL Example: Orders by Customer and Day

Suppose a Spring Data Cassandra application needs to list a customer's orders for a given day. The partition key is designed to match that query path:

```sql
CREATE TABLE orders_by_customer_day (
    customer_id uuid,
    order_day date,
    created_at timestamp,
    order_id uuid,
    status text,
    note text,
    PRIMARY KEY ((customer_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC)
  AND gc_grace_seconds = 864000;
```

The value `864000` seconds equals **10 days**, a common Cassandra default. Real configuration must weigh replica repair SLAs, maximum node downtime, and the running Cassandra version.

Insert sample data:

```sql
INSERT INTO orders_by_customer_day (
    customer_id, order_day, created_at, order_id, status, note
) VALUES (
    8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae,
    '2026-11-25',
    '2026-11-25T02:00:00Z',
    4d769737-9dc3-44aa-bfd1-4d0d06e05b45,
    'NEW',
    'Morning delivery'
);
```

Delete only the note:

```sql
DELETE note FROM orders_by_customer_day
WHERE customer_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND order_day = '2026-11-25'
  AND created_at = '2026-11-25T02:00:00Z'
  AND order_id = 4d769737-9dc3-44aa-bfd1-4d0d06e05b45;
```

This command deletes `note`; `status` remains readable. To delete the entire row, omit the column name after `DELETE` while still supplying the **full primary key** to target the exact row:

```sql
DELETE FROM orders_by_customer_day
WHERE customer_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND order_day = '2026-11-25'
  AND created_at = '2026-11-25T02:00:00Z'
  AND order_id = 4d769737-9dc3-44aa-bfd1-4d0d06e05b45;
```

In both cases, the operation is routed by `(customer_id, order_day)` and resolved on the partition's replica set. Clustering columns pinpoint the row within the partition; they do not alter the token or partition distribution.

## 3. TTL: Automatic Expiration Without Immediate Physical Deletion

**TTL (Time To Live)** lets you specify a data lifetime at write time. Measured in seconds, TTL can be set per write operation or via a table's `default_time_to_live`. In Cassandra, TTL attaches to the written values themselves, rather than running a scheduled `DELETE` job in the Spring layer.

Example storing a test order for seven days:

```sql
INSERT INTO orders_by_customer_day (
    customer_id, order_day, created_at, order_id, status, note
) VALUES (
    8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae,
    '2026-11-25',
    '2026-11-25T03:00:00Z',
    e8c8e705-f7f2-4d5d-812e-342d11de5027,
    'TEMP',
    'Test order'
) USING TTL 604800;
```

Check remaining TTL on a column while the data is still visible:

```sql
SELECT status, TTL(status), WRITETIME(status)
FROM orders_by_customer_day
WHERE customer_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND order_day = '2026-11-25'
  AND created_at = '2026-11-25T03:00:00Z'
  AND order_id = e8c8e705-f7f2-4d5d-812e-342d11de5027;
```

`TTL(status)` returns remaining seconds when the column has a TTL and is still live; `WRITETIME(status)` reflects the column value's write timestamp. Once a value expires, its absence from query results only confirms **logical expiration**—not that it has been purged from SSTables.

**Two lifetimes serve distinct purposes:**

- **TTL** answers: "How long before the application stops seeing this data?"
- **`gc_grace_seconds`** answers: "After data is deleted or expired, how long must deletion markers be kept at minimum to prevent stale replicas from resurrecting old data?"

Different TTLs on columns within the same row can cause some columns to vanish before others. When an application updates a column, the TTL of the **newly written value** is governed by the new operation's TTL option or the table's default TTL; never assume every update automatically preserves the old TTL.

In particular, **mixing TTL and non-TTL data—or wildly different TTLs—within the same partition** can prevent SSTables from being dropped cleanly upon expiration. This directly impacts compaction strategy selection.

## 4. Disconnected Replicas, Tombstones, and "Zombie Data"

Consider a partition with **replication factor RF = 3** across three replicas `R1`, `R2`, and `R3`:

1. Initially, all three replicas hold version `X = A`.
2. `R3` loses connectivity before the client issues `DELETE X`.
3. `R1` and `R2` receive the new tombstone, while `R3` retains the old version `A`.
4. While the tombstone is still retained, synchronization/repair can deliver the deletion marker to `R3` to shadow `A`.
5. If the deletion marker is purged on the healthy replicas **before** `R3` is synchronized, the lingering `A` on `R3` can be treated as live data to replicate and reappear. This is **zombie data**.

```text
Initial:          R1 [A]         R2 [A]         R3 [A]
R3 disconnected:  R1 [A,T]       R2 [A,T]       R3 [A]
Timely repair:    R1 [T]         R2 [T]         R3 [T]
Risk:             R1 [empty]     R2 [empty]     R3 [A]
                   ^ Tombstone purged; old version may resurrect
```

Here `T` is a tombstone with a newer timestamp than `A`; the diagram illustrates logical state, not exact SSTable layouts on each node.

### Role of `gc_grace_seconds`

`gc_grace_seconds` is the protection window **measured from deletion marking time** before a tombstone becomes eligible for eviction. Once this window expires, Cassandra **may** purge it during compaction if safety checks pass; it does not mean purging must happen immediately.

For example, with `gc_grace_seconds = 864000`, a tombstone created on December 1 should not be purged before 10 days pass. If a replica stays down too long, risk remains because the system cannot assume it received all changes while offline.

**Operational principle:** run repairs regularly so replicas receive deletions within the grace period, while monitoring node downtime. Hinted handoff and high-consistency reads can help sync in some cases, but **never replace a repair schedule** when a replica is partitioned for an extended time.

Setting `gc_grace_seconds = 0` or slashing this setting is appropriate only when you have proven guarantees against old data reappearing and fully understand the topology/repair implications. Never treat it as a "quick delete to reclaim disk" trick in multi-replica clusters.

### Consistency Level Does Not Substitute for Tombstone Handling

`LOCAL_QUORUM` or `QUORUM` specifies how many replicas must reply per operation; they do not change `gc_grace_seconds`, force compaction to run, or prove that previously offline replicas have been repaired. Safer reads and writes require combining consistency levels, repair policies, and dead-node handling.

## 5. When Is Compaction Actually Allowed to Drop a Tombstone?

Suppose `SSTable-A` holds `status = 'NEW'` from yesterday, and `SSTable-B` holds a tombstone deleting `status` written later. If compaction inspects only `B` and drops the tombstone while `A` still exists, subsequent reads could observe the stale value. Thus **tombstone age is necessary, but not sufficient**.

Key factors governing purging:

1. The tombstone has passed the table's grace period.
2. Cassandra verifies that older data shadowed by the tombstone no longer exists in other SSTables excluded from this compaction pass; overlapping SSTable and timestamp rules are critical here.
3. Data-repair safeguards are satisfied. If `only_purge_repaired_tombstones` is enabled, only data meeting repaired-state requirements qualifies for tombstone eviction.
4. An actual compaction or SSTable-drop operation runs. Expired tombstones can stay on disk until a suitable compaction happens.

Examples:

| State | What Can Be Concluded? |
| --- | --- |
| `DELETE` succeeded | Deletion marker was written per the request's consistency requirement; data is no longer visible under reconciliation rules |
| 10 days elapsed with 10-day grace | Tombstone is old enough to be *considered* for purging |
| Compaction has not included older data | Tombstone may have to be retained to avoid exposing old versions |
| Safe compaction replaced relevant SSTables | Older data and corresponding tombstones can be reclaimed |
| Disk usage has not decreased | Not necessarily a delete bug; inspect overlapping SSTables, compaction strategy, and backlog |

For TTL workloads, an **entirely expired SSTable** can be dropped as a whole file if Cassandra confirms the file is not needed to shadow older data elsewhere. The `sstableexpiredblockers` tool helps diagnose which SSTables are blocking reclamation. Never enable the dangerous `unsafe_aggressive_sstable_expiration` flag just to speed up reclamation: it can bypass safety checks and cause data loss or zombie data resurrection.

## 6. Compaction Strategies and Trade-Offs

A compaction strategy determines **which SSTables are merged, when they merge, and how many times data is rewritten**. Pick a strategy based on query patterns, read/write ratio, update/delete rate, TTLs, and Cassandra version.

| Strategy | Typical Fit | Things to Watch |
| --- | --- | --- |
| **STCS – SizeTieredCompactionStrategy** | Groups new files by size; can suit write-heavy workloads, multi-version SSTables, and older setups | Large SSTables can sit unmerged for a long time; tombstones are harder to purge evenly; major compactions can spike disk usage |
| **LCS – LeveledCompactionStrategy** | Read-heavy workloads, frequent updates/deletes, needing fewer overlapping SSTables on reads | Higher write amplification and compaction I/O |
| **TWCS – TimeWindowCompactionStrategy** | Time-series data, largely append-only writes, fairly uniform TTLs | Late writes/backfills, older timestamps, or mixed TTLs can entangle SSTables across windows and block drops |
| **UCS – UnifiedCompactionStrategy** | Recommended by Cassandra 5.x for most new workloads; tunes to balance read/write demands | Requires Cassandra support, configuration/tuning, and monitoring I/O, data size, and latency |

**Version note:** Cassandra 5.0 introduced UCS, and official docs recommend UCS for most new tables. In Cassandra 3.x/4.x, supported strategies and defaults differ. Never copy configurations verbatim from newer releases onto older clusters.

Example TWCS configuration for a largely append-only event table with uniform TTL and one-day windows:

```sql
ALTER TABLE orders_by_customer_day
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
```

This snippet **only illustrates syntax**. A real orders table often receives status updates or selective deletes, making TWCS a poor match. Before changing strategies on a live dataset, evaluate write/TTL patterns, free disk headroom, I/O capacity, and SSTable reorganization impact; this is not a change you can judge safely just by looking at an `ALTER TABLE` statement.

### Three Performance Concepts

- **Read amplification:** a single read must inspect multiple SSTables, versions, or tombstones.
- **Write amplification:** a value is rewritten multiple times across compaction cycles, increasing CPU and disk wear.
- **Space amplification:** extra disk space must be maintained for old SSTables, new SSTables, and data awaiting reclamation.

Reducing one cost often increases another. For instance, LCS bounds overlapping files on reads at the expense of higher rewrite I/O.

## 7. How Do Many Tombstones Impact Queries?

Suppose a screen fetches the **20 newest orders** for a customer/day. If that partition contains tens of thousands of deleted or TTL-expired orders ahead of live rows, Cassandra may have to scan huge numbers of tombstones just to assemble 20 live results.

```sql
SELECT created_at, order_id, status
FROM orders_by_customer_day
WHERE customer_id = 8c24c965-4762-4c1f-bdcf-05e0c5e5d2ae
  AND order_day = '2026-11-25'
LIMIT 20;
```

**`LIMIT 20` does not guarantee Cassandra only reads 20 physical items.** Tombstones must still be scanned to filter out invalidated data. Increasing fetch size or using driver/Spring Data Cassandra paging state does not eliminate the work of scanning deletion markers.

Consequences can include rising read latency, higher GC/CPU/I/O, tombstone warnings in logs, and query timeouts when a single read crosses too many tombstones. Exact tombstone warning/failure thresholds vary by version and cluster config; inspect live metrics rather than assuming one universal limit.

### Monitoring and Diagnosis

In environments with operator access, common commands include:

```bash
nodetool compactionstats
nodetool tablestats <keyspace>.orders_by_customer_day
nodetool tablehistograms <keyspace> orders_by_customer_day
```

| Tool / Metric | Question Answered |
| --- | --- |
| `compactionstats` | Which compactions are running/pending; is a backlog building up? |
| `tablestats` | What are SSTable count, droppable tombstone ratio, tombstones scanned per read, and storage usage? |
| `tablehistograms` | How are read/write latency, partition size, and cell counts distributed? |
| Tracing / logs / metrics | Which queries hit excessive tombstones or scan too many SSTables? |
| `sstableexpiredblockers` | Why has an expired SSTable not been dropped yet? |

A high "droppable tombstones" ratio is a **signal to investigate**, not a promise that the very next compaction will reclaim that exact percentage of disk space. Also distinguish compaction CPU/disk graphs from root causes in partition and query design.

### Fixing the Root Cause

1. Design **query-driven partition keys** and bound partition size (e.g., day/hour buckets if traffic warrants).
2. Avoid "heavy writes followed by row-by-row deletes" inside a hot partition. Consider retention via time-bucketed tables/partitions with uniform TTLs when appropriate.
3. Avoid mixing long-lived and short-lived data in the same table/partition if reclamation requirements differ sharply; sometimes separate tables per read pattern are warranted.
4. Pick STCS/LCS/TWCS/UCS based on actual workload, measuring before and after changes.
5. Maintain repairs, track offline nodes, and reserve sufficient disk headroom for compaction; never treat shortening the grace period as a first resort.

## 8. Connecting to Spring Data Cassandra: Entity, Repository, and Template

Spring Data Cassandra maps CQL tables to entities and organizes operations via repositories or `CassandraTemplate`. Still, **it does not alter tombstone and compaction behavior inside Cassandra**. Deleting via Java still emits key-scoped delete mutations that replicas must process.

For the example table, the key must model both partition key columns and both clustering columns:

```java
@PrimaryKeyClass
public class OrderKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "order_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate orderDay;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Add constructor, getters/setters, equals, and hashCode.
}

@Table("orders_by_customer_day")
public class CustomerOrder {
    @PrimaryKey
    private OrderKey key;
    private String status;
    private String note;

    // Add constructor and getters/setters.
}

public interface CustomerOrderRepository
        extends CassandraRepository<CustomerOrder, OrderKey> {
}
```

The classes above are **illustrative mapping snippets**; in a real project, add imports, constructors, accessors, `equals`/`hashCode` on the key, and Spring configuration. `ordinal` ordering must match the CQL schema; two `PARTITIONED` columns form the composite partition key, and two `CLUSTERED` columns identify the row. The `ordering` attribute must align with the table's `CLUSTERING ORDER BY`.

Calling the repository or template:

```java
// key holds full customerId, orderDay, createdAt, and orderId.
repository.deleteById(key);

// Same goal using CassandraTemplate:
cassandraTemplate.deleteById(key, CustomerOrder.class);

// TTL applies to the values written by this insert operation.
InsertOptions opts = InsertOptions.builder()
        .ttl(Duration.ofDays(7))
        .build();
cassandraTemplate.insert(order, opts);
```

These APIs are synchronous (imperative). `CassandraRepository.deleteById` and `CassandraTemplate.deleteById` do not mean "bytes vanished from SSTables"; they issue CQL deletes subject to the cluster's storage engine. To delete only `note`, use an explicit `DELETE note ... WHERE ...` CQL statement or a well-defined update rather than assuming setting a Java field to `null` carries identical meaning across all `save`/`insert`/`update` calls.

**Regarding application performance:** a fast repository call does not prove compaction overhead is low. Monitor query latency, read tombstone counts, partition size, compaction backlog, and disk usage together. When paging, fetch pages within the proper partition key and carry the driver's paging state across requests rather than relying on arbitrary offset pagination.

## 9. Practical Scenario: Retaining 30 Days of Transaction History

A system ingests several million events per day and only needs lookups within 30 days. Design starts with these questions:

- Do queries fetch events by `tenant_id` and day, or frequently filter across many days/all tenants?
- Are events updated or backfilled into past dates?
- Do all events share the same retention period, or must some groups stay longer?
- How long can the cluster lose a replica, and can repairs complete within the grace window?

If events are **mostly immutable with uniform TTLs**, tenant/day bucketing paired with time-window compaction can let expired SSTables drop cleanly. With Cassandra 5.x, UCS is also worth evaluating since it targets broad workloads; compare via measurement before choosing.

If events **frequently mutate status** or receive backfills, multiple SSTables across different windows can accumulate versions of the same partition. TWCS then fits worse than expected; LCS/UCS or separate query tables may be worth testing. Never change strategies or cut `gc_grace_seconds` solely because disk grew during a burst of updates.

A short verification workflow:

1. Write events with TTL via CQL or `CassandraTemplate.insert(..., InsertOptions)`.
2. Inspect `TTL(column)` and re-read after expiration to confirm logical invisibility.
3. Observe `tablestats`, `compactionstats`, and SSTable state; never expect disk space to drop the exact second TTL expires.
4. Audit repair, maximum offline duration, retention plans, and safety before adjusting compaction or grace settings on live systems.

## 10. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "`DELETE` removes data from disk right away." | `DELETE` writes a marker; physical reclamation depends on compaction and replica safety. |
| "TTL is `gc_grace_seconds`." | TTL sets data visibility lifetime; grace protects tombstones after deletion/expiration. |
| "A 10-day-old tombstone is guaranteed to be purged." | Compaction must run and no older shadowed data may remain in other SSTables. |
| "With three replicas, we don't need repair." | Offline replicas can miss deletion markers; repairs must finish per operational policy. |
| "`LIMIT 20` only scans 20 records." | Cassandra may scan many tombstones before finding 20 live rows. |
| "Raising page size removes tombstones." | Paging changes result delivery, not storage layout or purge eligibility. |
| "TWCS is always best when a table has a timestamp." | TWCS needs matching time-series workloads; backfills, updates, and mixed TTLs undermine its benefits. |
| "Repository delete succeeded means the deletion lifecycle is over." | Replica sync, grace periods, compaction, and performance monitoring still remain. |

## 11. Self-Check Questions

**Question 1.** A column has a seven-day TTL. On day eight, queries no longer return it, yet SSTable size has not shrunk. Did Cassandra fail to apply TTL?

<details>
<summary>Suggested Answer</summary>

No. TTL ends logical visibility; SSTables can still retain expired data/tombstones. Physical reclamation waits for safety conditions and suitable compaction.
</details>

**Question 2.** Why shouldn't you set `gc_grace_seconds = 0` to reclaim disk quickly in an RF = 3 cluster that might lose a node for multiple days?

<details>
<summary>Suggested Answer</summary>

An offline replica can still hold old data without having received the tombstone. If tombstones on other replicas are purged early, later synchronization can resurrect the deleted data.
</details>

**Question 3.** A `LIMIT 10` query routinely scans thousands of tombstones. What do you inspect first?

<details>
<summary>Suggested Answer</summary>

Check the partition key and query, delete/TTL volume inside the partition, partition size, overlapping SSTables, `tablestats`, compaction backlog, and compaction strategy choice. Never assume simply bumping `LIMIT`, fetch size, or lowering grace solves it.
</details>

**Question 4.** When is TWCS preferable to mixing all events into a single frequently updated table?

<details>
<summary>Suggested Answer</summary>

When events are mostly write-once, arrive chronologically, and have fairly uniform TTLs, TWCS groups expiring data into SSTables that can be dropped whole. Frequent backfills or edits to old events significantly erode those gains.
</details>

## 12. Takeaways When Designing with Spring Data Cassandra

- A tombstone is **timestamped deletion metadata**, essential so replicas agree on state in a distributed system.
- Compaction merges SSTables and discards obsolete data, yet **grace expiration does not mean immediate disk deletion**.
- TTL, `gc_grace_seconds`, consistency levels, and repair solve **different problems** and must be designed together.
- Oversized partitions, heavy deletes, and mixed TTLs can turn a small query into a massive tombstone scan.
- Repositories and `CassandraTemplate` are data-access APIs; compaction and tombstone behavior still depend on Cassandra and topology.

### References

- [Apache Cassandra – Compaction overview](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/overview.html)
- [Apache Cassandra – Tombstones](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/tombstones.html)
- [Apache Cassandra – Time Window Compaction Strategy](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/twcs.html)
- [Apache Cassandra – Unified Compaction Strategy](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/ucs.html)
- [Spring Data for Apache Cassandra – Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data for Apache Cassandra – Persisting entities](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
