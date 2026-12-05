# Estimating Partition Size, Growth Rate, and Row Count

When designing tables for **Apache Cassandra** and accessing them via **Spring Data Cassandra**, the crucial question is not only "which columns does this query need?" but also **"how many rows will each partition hold, how large will it grow, and how fast will it grow?"**. An oversized partition can make reads, compaction, streaming, repair, and tombstone handling resource-intensive; a partition receiving the majority of traffic can become a **hot partition** even when its total storage size is still modest.

This lesson belongs to the **Query-Driven Design** section of Spring Data Cassandra. We will go from query requirements to calculating partition size, forecasting over time, choosing buckets/shards, and validating against operational metrics. These principles also apply when writing CQL, mapping entities, using repositories or `CassandraTemplate`, paginating, and selecting consistency levels.

## 1. Partitions must be estimated before creating tables

In Cassandra, rows with the **same partition key value** reside in one logical partition. The partition key determines the token used to distribute data across replicas. **Clustering columns** distinguish and order rows inside the partition; they do not create additional partitions.

Suppose an application needs to display **the 100 most recent events for a tenant in a day**, newest to oldest. Initial design:

```sql
CREATE TABLE telemetry_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload_ref text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

The **partition key** is `(tenant_id, event_day)`. For a specific tenant and day, all events sharing those two values belong to **one partition**, even though `occurred_at` and `event_id` differ.

```text
tenant_id = A, event_day = 2026-11-25
└── one partition
    ├── 10:03:22 | event_03
    ├── 09:18:01 | event_02
    └── 08:41:05 | event_01

tenant_id = A, event_day = 2026-11-26
└── another partition

tenant_id = B, event_day = 2026-11-25
└── another partition
```

Labels A, B, `event_01` are illustrative only; `uuid` columns require valid UUID values when executing CQL.

Query matching this design:

```sql
SELECT occurred_at, event_id, event_type, payload_ref
FROM telemetry_ks.events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 100;
```

Querying a single partition along the defined clustering order is generally easier to control than scanning multiple partitions. However, you must confirm that **the partition of the highest-volume tenant on a given day** still has an acceptable scale and load. You cannot substitute a system-wide average for the largest case.

## 2. Three quantities that must be separated

| Quantity | Question to answer | Common unit |
| --- | --- | --- |
| **Rows/partition** (`N_p`) | How many live rows at most exist for one partition key combination? | rows/partition |
| **Size/partition** (`S_p`) | How much actual data does that partition occupy per replica? | bytes, MiB, GiB/partition |
| **Write rate/partition** (`W_p`) | During peak hours or seconds, how many writes hit the partition? | writes/s/partition |

These three quantities do not substitute for one another:

- A partition with **many tiny rows** still increases the number of entries to process and scan cost.
- A partition with **few rows but very large payloads** can still be heavy.
- A partition of only a few MiB receiving thousands of writes/reads per second can still run hot.

Therefore, consider **averages, peaks, inter-tenant skew, and growth trends**. With a table unbounded by time (using only `tenant_id` as the partition key), a long-lived active tenant will keep accumulating rows in the same partition unless data expires or is deleted.

## 3. Initial estimation formulas

Definitions:

- `r`: number of **new rows with distinct primary keys** created per second, for **one tenant** (not cluster-wide).
- `T`: duration of each time bucket in seconds, e.g., 86,400 seconds for one day.
- `k`: number of shards within a time bucket, default `1`.
- `b`: average bytes per row, **estimated or measured** under the actual data model.
- `h`: additional partition and storage structure overhead, varying by data/version/configuration.

When load is relatively uniform across shards:

\[
N_{p} \approx \frac{r\times T}{k}
\]

\[
S_{p} \approx N_{p}\times b+h
\]

When forecasting daily with `V_d` new rows per tenant/day and daily partitioning:

\[
N_{p,\mathrm{day}} \approx \frac{V_d}{k}
\]

These are **planning formulas**, not universal laws for every workload. Adjust them for updates to the same primary key, deletes, TTLs, variable-sized payloads, skewed shard distribution, or bursty writes. In particular, `COUNT(*)` on a large partition should not be run continuously to measure row counts in production: a count query still scans the data and can consume significant resources.

### What is row size?

Do not take `length(payload)` and treat it as the full on-disk row size. Actual size also depends on:

- Bytes of partition/clustering keys, column values, cell metadata, and timestamps.
- Number of populated columns, `null` markers, collections, data types, and string encoding.
- How SSTables organize data, compression, indexes, and metadata.
- Updates/deletes/TTLs creating tombstones, co-existing SSTables, and compaction.

`b` should be measured on **representative data** after writing and flushing in an environment-appropriate way. When real data is not yet available, model multiple scenarios (small, typical, large) and add headroom; never assert that a 1 KiB JSON row will occupy exactly 1 KiB on disk.

## 4. Concrete numerical example

Suppose the application records events per tenant; for simplicity, **use 800 bytes/row as a planning assumption** after rough storage accounting. Each day is one bucket, without sharding (`k = 1`).

| Tenant usage level | New rows/day | Rows/daily partition | Estimated size/partition |
| --- | ---: | ---: | ---: |
| Low activity | 2,000 | 2,000 | 1.6 MB |
| Typical | 12,000 | 12,000 | 9.6 MB |
| High activity | 120,000 | 120,000 | 96 MB |
| Burst day | 500,000 | 500,000 | 400 MB |

In this table, **MB uses decimal units** (`1 MB = 1,000,000 bytes`), excluding overhead `h`. Actual values can differ substantially once data is compressed, modified, expired, or compacted.

For a typical tenant with 12,000 rows/day:

```text
12,000 rows/day × 800 bytes/row
  = 9,600,000 bytes/day
  = 9.6 MB for that tenant's partition on that day

30 days × 9.6 MB/day
  = 288 MB of logical tenant data across 30 daily partitions
  ≠ one 288 MB partition
```

If we placed **the same 30 days of data in a single monthly partition**, we would have roughly `360,000` rows and `288 MB` in **one monthly partition** (assuming no expiration/overwrites). Choosing daily buckets lowers the row count per partition, but queries reading 30 days must fetch and merge data from multiple partitions.

**Warning scenario:** a tenant reaching 500,000 events in a single day creates roughly a 400 MB partition under this assumption. Even if total cluster data is modest, this partition can put isolated pressure on the replicas holding it. Also account for **peak write rate**: 500,000 events concentrated into 10 minutes is very different from 500,000 events spread evenly over 24 hours.

### Logical size, replicas, and cluster capacity

Suppose total table data (counted at one copy) is `D`, and the keyspace uses replication factor `RF = 3` in a datacenter with sufficient nodes:

```text
Data size across replicas ≈ D × 3
```

For example, `288 MB × 3 = 864 MB` estimates the **total replica storage** for 30 days of one tenant, not the size of one partition. With multiple datacenters using different RFs, calculate per datacenter and sum them up. Actual provisioned capacity must leave room for SSTables, compaction, repair, snapshots/backups (if any), growth, and uneven distribution; multiplying by RF alone is not enough.

## 5. Forecasting growth rather than measuring only the present

A newly deployed system may not show large partitions yet. Therefore, estimate across **months of operation, user growth, and the highest-load tenant**.

Suppose a typical tenant starts at `12,000` events/day, event volume grows `20%` per month, and average row size stays at `800 bytes/row`. With `m` as the number of months:

\[
V_d(m)=12,000\times(1+0.20)^m
\]

| Time | Approx. rows/day | MB/daily partition without sharding |
| --- | ---: | ---: |
| Present (`m=0`) | 12,000 | 9.6 |
| After 3 months | 20,736 | 16.6 |
| After 6 months | 35,832 | 28.7 |

This is an **illustrative scenario**, not an actual forecast for every product. Beyond single-tenant growth, also project:

1. **Number of tenants:** affects partition count and total cluster storage.
2. **Growth of the largest tenant:** determines the largest partition and hot partitions.
3. **Events per business action:** changes rows/partition even if user counts stay constant.
4. **Retention period:** affects the number of live buckets and total retained data.
5. **Temporal distribution:** traffic may spike into minutes, work shifts, or campaigns.
6. **Row size over time:** adding columns or longer payloads increases bytes/row even with constant row counts.

With a 30-day retention and every tenant generating data daily, using one shard/day yields **roughly 30 daily partitions holding live data per tenant** at steady state. With four shards/day, at most around `30 × 4 = 120` partitions hold live data for that tenant; if a shard/day receives no writes, its partition might not be created. This number does not indicate when old SSTables/tombstones are physically reclaimed.

## 6. Choosing time buckets: day, hour, or month?

Time-bucket width dictates **the number of rows in a partition** when the partition key consists of tenant and that bucket.

| Partition key design | Growth per partition | Partitions to read for 30 days | Best suited when |
| --- | --- | --- | --- |
| `(tenant_id)` | Can accumulate long-term | 1, but risks growing huge | Dataset has a very small natural bound |
| `(tenant_id, event_month)` | Total rows of an entire month | About 1–2 | Low event volume, mostly viewed monthly |
| `(tenant_id, event_day)` | Total rows of one day | About 30–31 | Daily queries, moderate traffic |
| `(tenant_id, event_hour)` | Total rows of one hour | About 720 | High-write tenants, queries often hourly |

The partition read counts above are illustrative for querying the full interval; actual counts depend on bucket boundaries, query range, and how many buckets contain data.

**Bucket too wide**: partitions accumulate many rows, making compaction/read scopes heavy. **Bucket too narrow**: partition count rises, and long-range queries must fan out across many partitions, adding routing and merging overhead. Start from **required queries**, expected row counts, and load distribution; there is no "always pick daily" rule.

**Note on clocks and timezones:** normalize event timestamps consistently (typically UTC), while daily/hourly buckets must follow a clear convention. If business days use the tenant's timezone, computing `event_day` must be consistent and match between writes and reads, especially around day boundaries or daylight saving transitions.

## 7. When sharding inside a time bucket is needed

If a tenant can write 120,000 events/day (estimated 96 MB/partition at `b=800` bytes), consider adding `shard` to the partition key:

```sql
CREATE TABLE telemetry_ks.events_by_tenant_day_shard (
    tenant_id   uuid,
    event_day   date,
    shard       smallint,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload_ref text,
    PRIMARY KEY ((tenant_id, event_day, shard), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

When split into **four relatively even shards**:

```text
120,000 rows/day ÷ 4 shards = 30,000 rows/shard/day
96 MB/day ÷ 4 shards = approx. 24 MB/partition
```

A shard can be chosen using a deterministic hash of `event_id` modulo the shard count so the same event always lands in the same shard. Handle negative modulo behavior per programming language and maintain identical routing rules across reads and writes.

```text
tenant A, 2026-11-25
  ├── shard 0 -> partition (A, 2026-11-25, 0)
  ├── shard 1 -> partition (A, 2026-11-25, 1)
  ├── shard 2 -> partition (A, 2026-11-25, 2)
  └── shard 3 -> partition (A, 2026-11-25, 3)
```

CQL reading **one shard**:

```sql
SELECT occurred_at, event_id, event_type
FROM telemetry_ks.events_by_tenant_day_shard
WHERE tenant_id = ?
  AND event_day = ?
  AND shard = ?
LIMIT 100;
```

**Crucial trade-off:** adding shards reduces per-partition size and write rate, but the screen "100 most recent events of the tenant today" must now **read the relevant shards and merge by `occurred_at`/`event_id`** at the application layer. Clustering order applies only **within each partition**, not globally across shards. Paginating across multiple shards requires keeping each stream's paging state and a merge/deduplication strategy; a single Cassandra paging state does not represent the entire merged result.

With hourly partitions, sharding is sometimes unnecessary; with severely skewed hourly traffic, both **hour bucket + shard** may be needed. Choose shard counts based on worst-case load and fan-out read cost. Increasing the shard count for historical data without a routing/migration plan can leave reads unable to locate older events.

## 8. Write rate, load skew, and hot partitions

End-of-day size does not capture every risk. Also calculate:

\[
W_{p,\mathrm{peak}} \approx \frac{\text{writes during peak window}}{\text{seconds in that window}\times k}
\]

For the same 120,000 events/day:

- If spread evenly over 24 hours: `120,000 / 86,400 ≈ 1.39` events/second for that tenant.
- If 60,000 events hit within 10 minutes: `60,000 / 600 = 100` events/second during the peak window; with four evenly loaded shards, roughly 25 events/second/partition.

These numbers are illustrative; single-write cost also depends on row size, column count, read/write mix, replicas, consistency level, hardware specs, and other workloads on the node. When one partition is accessed continuously, **all three replicas of that partition can run hot simultaneously**; RF does not automatically turn one partition into multiple independent partition keys.

Measure separately by **tenant, time interval, and partition key**, covering at least: rows/partition, estimated bytes/partition, writes/s, reads/s, payload size, p95/p99 latency, and partitions touched per query. Watch both **the largest tenant's peak** and percentiles across all tenants; a low average does not prove no hot partitions exist.

## 9. TTL, updates, deletes, and tombstones change the math

Rows "ever written" differ from rows "logically live," and both differ from bytes "currently sitting on disk."

**With TTL:** if a table/event has a 30-day lifetime, data expires logically after 30 days. However, expired data and tombstones can remain inside SSTables until eligible and processed by compaction. Disk reclamation does not coincide exactly with TTL expiration.

**With updates to the same primary key:** Cassandra uses upsert semantics; rewriting the same partition key and clustering key does not create a new logical row, though it still creates write work and can temporarily increase physical data in SSTables until compaction.

**With deletes or frequently changing columns:** tombstones and cell versions make read/compaction cost deviate from `N_p × b`. Uncollected historical data can be substantial under frequent update/delete workloads.

Therefore, maintain **two parallel estimates**:

1. **Logical capacity**: data still valid under retention, used to predict rows eligible to be read.
2. **Physical capacity**: SSTable/metadata/replica size, tombstones, and headroom needed for compaction/repair, used for capacity planning.

Do not assume `TTL = 30 days` caps all on-disk data strictly at 30 days, or that a time bucket deletes itself when the day ends.

## 10. Measuring with representative data and reconciling forecasts

**Step 1 — Count from the write source or business telemetry.** As the application ingests events, track stats by `(tenant_id, event_day)` or the corresponding bucket/shard key: write count, **new `event_id` count**, rows/partition percentiles, max rows, and per-minute/per-hour rates. Use appropriate counters/metrics in the ingestion layer rather than continuously running CQL counts in production.

**Step 2 — Estimate bytes/row from real data.** Build a test workload representative of payload size, updates, TTL, compression, and column counts; write enough data to avoid distortion from fixed overhead. From SSTable size and actual rows/partition, derive an estimated range for `b` under documented test conditions.

**Step 3 — Observe Cassandra.** Administration tools expose table-level statistics, such as:

```bash
nodetool tablestats telemetry_ks.events_by_tenant_day_shard
```

Depending on the Cassandra version, reported fields and flag syntax may differ; check the help output for your exact running version. Min/max/mean partition size (where reported), SSTable count, disk space, tombstones, read/write latency, and metrics/JMX/monitoring are **signals for reconciliation**, not direct guarantees of per-tenant percentiles. Combine them with application metrics to spot the largest partitions and skewed load.

**Step 4 — Run real queries.** Read one day, multiple days, fetch next pages, and test the heaviest day and largest payloads. Inspect latency, partitions/data volume scanned, tombstone scans, and impact on replicas under concurrent load. Paging shrinks a single response size, but does not cure an oversized partition or a query missing its partition key.

**Step 5 — Add headroom and review periodically.** Compare forecasts against actuals after each growth phase; update `b`, peak write rates, and tenant counts. Prefer setting **operational thresholds verified on your own system** rather than treating a single row/partition or MiB/partition figure as an absolute universal safe limit for all versions and workloads.

> **Practical warning:** Do not run `SELECT COUNT(*)` or periodic full-table scans to hunt for large partitions on a heavily loaded production cluster. That measurement method generates heavy load itself and rarely gives as clear a distribution picture as write-path stats combined with Cassandra metrics.

## 11. Connecting to Spring Data Cassandra: mapping keys and queries properly

Spring Data Cassandra **does not automatically fix** large-partition problems. Entity mapping must match the CQL schema; repositories or `CassandraTemplate` only execute the queries you design.

For `events_by_tenant_day_shard`, the Java key can be modeled as follows (omitting imports, constructors, accessors, and `equals/hashCode` to focus on key partitioning):

```java
@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "shard", ordinal = 2,
                      type = PrimaryKeyType.PARTITIONED)
    private Short shard;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;
}

@Table("events_by_tenant_day_shard")
public class EventRow {

    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload_ref")
    private String payloadRef;
}
```

In this example:

- `tenantId`, `eventDay`, and `shard` are marked `PARTITIONED`: they identify **one partition**.
- `occurredAt` and `eventId` are marked `CLUSTERED`: they distinguish and sort rows **within the partition**. The `DESC` order is defined by the CQL DDL above; actual entities should keep mapping metadata aligned with the schema and Spring Data version in use.
- `CassandraRepository<EventRow, EventKey>` operates on the **full primary key**; the requirement "100 most recent events of the tenant in a day" needs a dedicated query supplying the **complete partition key**, or multiple queries plus a merge step if the day is sharded.
- For paging, favor APIs built on Cassandra/driver **paging state**. Do not treat relational-style offset paging as a zero-cost jump to the Nth row. Across multiple shards, manage per-shard state and merge order.
- Read/write consistency level affects how many replicas must respond and latency; it **does not change** the logical row-count math or shrink a partition's size. RF increases replica storage cluster-wide rather than splitting a single partition key.

The entities above are illustrative; in an application, add the appropriate Java members for key mapping/instantiation and validate mappings against your actual Spring Data Cassandra version.

## 12. Checklist before finalizing a partition key

| Check question | Desired evidence |
| --- | --- |
| Which exact partition key components does the hottest query know? | CQL list with explicit `WHERE` conditions |
| How many rows does the largest tenant write **in one bucket**? | Average, p95/p99, peak, and forecast |
| How does actual row size vary? | Measured on sample data, including overhead and update/TTL workloads |
| What is the peak write/read rate into the same partition? | Per-minute/per-second metrics by tenant/bucket |
| In 3, 6, 12 months, how large is the largest partition projected to get? | Growth scenarios and headroom levels |
| Does the daily/hourly/monthly bucket fit time-range queries? | Partitions to read, fan-out cost, and latency |
| Is sharding needed to avoid oversized or hot partitions? | Size/throughput math and merge/paging plan |
| Are TTL, updates, deletes, and compaction accounted for? | Logical and physical capacity tracked separately |
| How do RF and datacenter count affect capacity? | Per-datacenter capacity forecast and headroom |

### Self-check with three scenarios

**Scenario A.** A tenant generates 24,000 rows/day, 1,000 bytes/row under planning assumptions. How much data does partition key `(tenant_id, event_day)` hold for one day?

**Answer:** roughly 24,000 rows and `24 MB`/partition, excluding overhead and actual compression differences.

**Scenario B.** A tenant has 240,000 rows/day and chooses four balanced shards within a daily bucket. How many rows per partition are expected? What is the trade-off?

**Answer:** roughly 60,000 rows/partition. Querying the whole day requires hitting up to four shards and merging results in chronological order; paging becomes more complex.

**Scenario C.** Data has a 14-day TTL. After day 14, can we conclude the data has completely vanished from disk and compaction capacity can be ignored?

**Answer:** No. TTL expires data logically; physical storage reclamation still depends on tombstones, SSTables, and compaction.

---

**Takeaway:** when designing Cassandra tables from queries, project **`rows/partition × bytes/row`**, check both **read/write rates on the largest partition** and **future growth**. Time bucketing and sharding are tools to tune partition scale, at the cost of extra read orchestration, merging, and paging. Spring Data Cassandra helps map and query the chosen design; partition key quality still determines most of a distributed system's operational efficiency.
