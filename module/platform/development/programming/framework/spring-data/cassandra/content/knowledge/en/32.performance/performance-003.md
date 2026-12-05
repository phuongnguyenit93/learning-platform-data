# Detecting Large Partitions, Hot Keys, and Skewed Distribution

In **SPRING_DATA_CASSANDRA**, a query executed through a repository or `CassandraTemplate` may have valid CQL syntax and use the right **partition key**, yet still run slowly or overload specific Apache Cassandra nodes. Three phenomena that must be distinguished are **large/wide partitions**, **hot partition keys**, and **skewed distribution**. They relate to query-driven table design, read/write speed, replication, paging, and distributed cluster performance.

This lesson belongs to the **Performance** chapter. The goal is to recognize measurement signals, trace root causes, and choose verifiable schema or query adjustments. No single partition-size threshold or traffic ratio fits every application; conclusions must be grounded in actual load and configuration.

## 1. Three Problems Similar in Symptoms, Different in Nature

Consider a Cassandra table with the following primary key:

```sql
CREATE TABLE shop.events_by_tenant (
    tenant_id uuid,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

`tenant_id` is the **partition key**, while `occurred_at` and `event_id` are **clustering columns**. All events for a tenant reside in the same logical partition. Cassandra hashes the partition key to compute a token and place replicas around the token ring. Clustering columns only sort data **within** a partition; they do not spread rows sharing the same `tenant_id` across different tokens.

| Phenomenon | Definition | Common Symptoms | Must They Co-Occur? |
| --- | --- | --- | --- |
| **Large partition** | A partition holds too many rows/bytes, driving up read, write, compaction, or repair costs. | High maximum partition size, single-key queries reading massive amounts of data, GC or latency spikes when processing that partition. | Can be cold historical data, not necessarily currently hot. |
| **Hot key** | One partition key or a tiny group of keys receives disproportionate read/write traffic over a short window. | Certain replicas show high CPU, request rates, pending tasks, and `p99` latency; top-partition samplers flag standout keys. | The partition can be **small** yet read/written very frequently. |
| **Skewed distribution** | Disk capacity, token ownership, traffic, or coordinator/replica roles are unevenly balanced across nodes/DCs. | Some nodes run under heavy load or time out while others have spare capacity. | Can stem from hot keys, hardware/replication differences, token placement, or routing. |

> **Key distinction:** A "large partition" is about **accumulated size**; a "hot key" is about **traffic over time**; "skewed distribution" is about **load or capacity balance across cluster locations**. One flaw can trigger all three, but you cannot diagnose it from a single CPU graph alone.

A hot key is still **replicated** across multiple nodes according to the replication factor (RF), yet that does not spread the load across every node in the cluster. The replicas owning that partition can still face concentrated pressure; the coordinator may also bear extra load depending on driver routing and consistency level.

## 2. Why Do Large Partitions Cause Problems?

In `events_by_tenant`, if a tenant generates millions of events per day and there is no time boundary in the partition key, that tenant's data keeps growing inside **one logical partition**. The following operations can become expensive:

- Reading long row lists across many pages, scanning a wide clustering-key range, or running `COUNT(*)` on a large partition.
- Having many SSTables hold slices of the same partition, making read amplification, compaction, and data maintenance unpredictable.
- Updating/deleting many rows in the same partition, creating tombstones that must be scanned past during reads and await suitable compaction/garbage collection conditions to be purged.
- Writing new data into a partition under continuous access: both growing its size and potentially heating up its replicas.
- Repairs, streaming, or node restarts having to process unevenly distributed data.

**Partition size is not equivalent to row count.** A million tiny rows can be lighter than many rows with large collections or payloads; TTLs, tombstones, spread across SSTables, and compaction strategies also affect real cost. A table with a low mean partition size but a huge **maximum** is a sign to inspect the tail distribution.

Quick mental math: if a tenant produces 2 million events averaging 512 bytes of application data each, the payload alone is roughly 1 GB, **before** counting keys, metadata, compression, tombstones, or SSTable overhead. This is illustrative only, not a hard alert threshold.

## 3. Start from Observable System Symptoms

### 3.1. Matching Application Symptoms to Cluster Signals

| Symptom in Spring Data Cassandra / API | What to Check in Cassandra | Suggested Hypothesis |
| --- | --- | --- |
| `findByTenantId(...)` is fast sometimes and slow others; `p99` climbs when returning many rows | Partition size histogram, result size, page count, read latency, tombstones | Wide partition or overly broad read query. |
| Write burst from one tenant causes timeouts while other tenants stay normal | Request rate by key pattern, replicas owning the token, write latency, pending tasks | Hot partition key. |
| A few nodes have sustained high CPU/disk/network while others stay low | `nodetool status`, per-node load, token ownership, replica placement, coordinator and client routing | Cross-node skew or resource disparity. |
| Only one group of tables is slow while nodes look generally healthy | Table-level metrics, compaction, SSTables per read, partition histograms | Issue is isolated to specific tables or queries. |
| Read timeouts appear after adding filters / increasing returned rows | CQL `WHERE`, `ALLOW FILTERING`, partitions touched, paging | Query design no longer matches the schema. |
| Latency rises during heavy deletes / TTL expirations | Tombstone warnings, tombstone scan metrics, compaction backlog | Read amplification from tombstones, possibly alongside large partitions. |

**Do not equate every timeout with a hot key.** Timeouts can also come from networking, GC pauses, consistency levels, unavailable nodes, disk saturation, driver pools, coordinator issues, or overly broad reads. Correlate multiple layers of telemetry over the exact same time window.

### 3.2. Establish the Measurement Window and Baseline

Before analyzing, lock down:

1. **Time window:** e.g., 15–60 minutes covering the `p99` spike; compare against a normal period with similar traffic.
2. **Scope:** cluster, datacenter, keyspace, table, API operation, and deployed version.
3. **Baseline:** `p50/p95/p99` latency, requests/s, read/write timeout rate, CPU, disk I/O, network, GC pauses, pending compactions, thread pool backlogs.
4. **Recent changes:** traffic surge from a tenant, batch imports, TTL/deletes, migrations, query changes, cluster scaling, compaction, or consistency configuration.
5. **Load definition:** distinguish coordinator requests, replica operations, and logical reads/writes. With RF > 1, one request generates work on multiple replicas; do not naively sum metrics and call that client requests.

Metrics need bounded-cardinality labels: table name, operation type, error class, node/datacenter. **Never** attach raw `tenant_id`/`event_id` values directly as Micrometer/Prometheus tags because tag cardinality will explode. To identify suspect keys, use sampling or dedicated diagnostic logging with data governance controls. Do not put sensitive partition keys into metric tags.

## 4. Diagnostic Tools: From Cluster Overview to Specific Partitions

The `nodetool` commands below are operator examples run on a host with cluster access. Option names, output formats, and metrics vary by **Apache Cassandra version/distribution**; run `nodetool help <command>` before using them.

### 4.1. Check Capacity and Token Ownership Across Nodes

```bash
nodetool status
nodetool ring
```

- `nodetool status` shows node state, load, and ownership (where applicable; effective ownership depends on keyspace/RF). This gives a picture of data distribution and availability—**not** a per-partition request chart.
- `nodetool ring` helps inspect token/range placement. With virtual nodes (vnodes), one node can own many token ranges.
- Compare nodes within the **same datacenter and hardware/role tier**, because raw comparisons across DCs or different disks lead to false conclusions.
- If disk load is uneven, check storage per **keyspace/table**. A node with high disk load is not necessarily caused by a hot key; repairs, compaction, bootstrapping, and other tables also change disk load.

When suspecting token imbalance, check RF, `NetworkTopologyStrategy`, vnode/token counts, node states, datacenter placement, and cluster expansion history before proposing topology changes. Moving tokens or streaming data has major operational impact and requires a dedicated plan.

### 4.2. Find Table-Level Size Distributions and Latencies

```bash
# Depending on version, tablestats can filter by keyspace/table.
nodetool tablestats shop

# Inspect histogram statistics for a specific table.
nodetool tablehistograms shop events_by_tenant
```

Inspect available fields such as mean/max partition size, SSTable counts, read/write latency, pending flushes/compactions, live disk space, and tombstones. Some partition statistics in `tablestats` are estimates derived from SSTables or compacted data; they are **not exact real-time counts** of every logical partition. `tablehistograms` shows distribution/latency histograms with granularity depending on Cassandra version.

In large clusters, collect output from **multiple nodes** and compare within the right scope. A node with a high max must be correlated with replica placement and the offending table; never deduce a specific key solely from the max number.

Cassandra can emit warnings or metrics for large partitions, tombstones, or slow queries, though exact messages, thresholds, and configuration depend on version. Collect timestamped logs, inspect surrounding context, and correlate with latency. Do not leave verbose cluster-wide logging enabled continuously during peak hours.

### 4.3. Estimate Distribution by Token Range

On versions providing the `system.size_estimates` system table, operators can query:

```sql
SELECT range_start, range_end, mean_partition_size, partitions_count
FROM system.size_estimates
WHERE keyspace_name = 'shop'
  AND table_name = 'events_by_tenant';
```

These numbers are **per-token-range estimates**, which may lag and be incomplete; they neither list exact hot keys nor reflect request rate. They help form hypotheses about **capacity skew**, which should then be cross-checked against `nodetool`, SSTable statistics, and per-node metrics.

### 4.4. Isolate Hot Partitions by Read/Write Traffic

Some Cassandra versions support **top-partition sampling** via `nodetool toppartitions`; check:

```bash
nodetool help toppartitions
```

Syntax, duration, sampler capacity, and read/write modes vary by Cassandra release. Sampling carries statistical error and observation overhead; pick a **short, intentional window**, inspect results on the relevant nodes/replicas, and cross-check against request metrics. Avoid running heavy sampling continuously during peak hours.

If the sampler is unavailable, add **access-distribution telemetry in the application**: e.g., log slow operations with anonymized tenant identifiers per policy, or maintain top-N key counts in a dedicated telemetry system. Never put sensitive partition keys into metric tags.

### 4.5. Investigation Anti-Patterns to Avoid

- Do not run unbounded `SELECT COUNT(*)` across partitions to "quickly measure" an entire table; that operation itself triggers expensive scans.
- Do not run ad-hoc `ALLOW FILTERING` or wide `token(...)` ring scans in production to hunt for hot keys.
- Do not declare a node hot solely from token ownership: measure **request rate, replica operations, latency, and resource usage**.
- Do not treat a `p99` spike as sole proof of a large partition; cross-check GC, disk, network, and concurrent workloads.
- Do not alter topology, RF, compaction strategy, or raise timeouts based on a single metric snapshot.

## 5. Diagnosis: Large Partition, Hot Key, or Node Skew?

Follow this reasoning sequence:

```mermaid
flowchart TD
    A[Latency / timeout / resource skew] --> B[Locate DC, node, keyspace, table, operation]
    B --> C{Abnormal tail in partition size / histogram?}
    C -->|Yes| D[Check large keys, time span, row size, tombstones]
    C -->|No or unclear| E[Sample top read/write partitions]
    D --> E
    E --> F{Do a few keys dominate traffic?}
    F -->|Yes| G[Hot key: check timing, replicas, caching, sharding]
    F -->|No or unclear| H[Compare ownership, load, coordinator routing]
    H --> I{Significant node/DC skew?}
    I -->|Yes| J[Check RF, tokens/routing, disk, compaction, topology]
    I -->|No| K[Check queries, client concurrency, network, GC]
    G --> L[Propose a small change and benchmark]
    J --> L
    K --> L
```

Suppose three signals appear together:

- High max partition size in `events_by_tenant`: suspect one tenant's multi-year historical data accumulation.
- Over 10 minutes, one `tenant_id` receives most read requests: this is a **hot key** during that window, even if the partition is not huge.
- Two nodes in the same DC have higher read latency than others: verify whether they hold replicas of the hot key, or are holding more data / running compaction.

Reason along an **evidence chain**: from request pattern, partition key, and tokens/replicas to resources and latency. Until replica scope or sampling is verified, state findings as hypotheses rather than proven causes.

## 6. Fixing Large Partitions with Time Bucketing

If the application primarily queries events for a tenant within a time window, add a **time bucket** to the partition key:

```sql
CREATE TABLE shop.events_by_tenant_day (
    tenant_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

For each tenant, each day becomes one logical partition. The application computes `bucket_day` using a consistent rule (e.g., UTC) and reads only the needed buckets:

```sql
SELECT tenant_id, bucket_day, occurred_at, event_id, event_type, payload
FROM shop.events_by_tenant_day
WHERE tenant_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?;
```

The `?` placeholders are bind markers for prepared statements/drivers; in `cqlsh`, use CQL-type-compatible literals. The query provides **all partition key components** and constrains the first clustering column, requiring no `ALLOW FILTERING`.

**Choose bucket width using measured data:**

- Estimate events/bucket based on the **heaviest tenant**, not only the table-wide mean.
- Factor in row size and peak ingestion rate alongside retention/TTL, SSTable count, and target `p99`.
- Start with day/week/month depending on workload; narrow buckets increase partition count and read fan-out for wide time-range queries, while wide buckets risk growing large again.
- For late-arriving events, define buckets explicitly by **event time** or ingestion time; readers and writers must follow the same rule. If using event time, backfilled events must target historical buckets.
- Never switch bucket rules in a new client while ignoring legacy data: support dual-layout reads or a controlled migration.

### 6.1. Daily Buckets Can Still Run Hot

If a tenant produces millions of events **within the current day**, today's partition still absorbs all reads and writes. Time bucketing primarily bounds **accumulated size over time**; it does not automatically split traffic for an active hot bucket across multiple tokens. You may need to **add a shard** to the partition key, at the cost of reading multiple partitions and merging results in the application.

## 7. Mitigating Hot Keys with Bucket + Shard

A design for high-volume tenants:

```sql
CREATE TABLE shop.events_by_tenant_bucket (
    tenant_id uuid,
    bucket_day date,
    shard smallint,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, bucket_day, shard),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Each `(tenant_id, bucket_day, shard)` tuple creates a separate partition; these partitions generally map to different tokens, so traffic **can** spread across different replica sets. Cassandra does not auto-generate shards: the producer/service must compute the same `shard` on write, and readers must know the shard range.

Java example computing a UTC daily bucket and an event-ID-based shard:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public record EventPartition(LocalDate day, short shard) {}

public final class EventPartitioning {
    private static final int SHARD_COUNT = 16; // Versioned configuration.

    private EventPartitioning() {}

    public static EventPartition forEvent(UUID eventId, Instant occurredAt) {
        LocalDate day = occurredAt.atZone(ZoneOffset.UTC).toLocalDate();
        short shard = (short) Math.floorMod(eventId.hashCode(), SHARD_COUNT);
        return new EventPartition(day, shard);
    }
}
```

`UUID.hashCode()` is only an illustrative rule when all producers standardize on Java. Across multiple programming languages, define a canonical hash over the UUID bytes. **Never change `SHARD_COUNT`** after data has been written without a versioning/migration plan; otherwise readers will miss partitions written under the old configuration.

Valid single-partition query:

```sql
SELECT *
FROM shop.events_by_tenant_bucket
WHERE tenant_id = ?
  AND bucket_day = ?
  AND shard = ?
  AND occurred_at >= ?
  AND occurred_at < ?;
```

If an entire day's events are needed, the application reads shards `0..15`, **paginates each shard independently**, and merges by `occurred_at` and `event_id`. Cassandra does not perform global `ORDER BY` across multiple partitions. Parallel reads can improve latency under some loads, but they increase fan-out and request volume; bound concurrency, page size, and buckets/shards per request.

| Approach | Partition Size | Hot Key | Cost / Trade-Offs |
| --- | --- | --- | --- |
| Time bucket | Bounds accumulated size if bucket is small enough | Does not split load within the current bucket | Must read multiple buckets for long ranges. |
| Time bucket + shard | Bounds size further per shard | Can distribute traffic across more replicas | Fan-out, merge/sort, multiple paging states, maintenance cost. |
| Read cache for hot keys | Does not shrink partitions | Cuts read load when cache hit rate is high | Invalidation, stale data, cache stampedes. |
| Dedicated query table | Depends on new key design | Depends on partitioning scheme | Duplicate writes and cross-table consistency management. |
| Adding nodes | Does not change partition layout | May not relieve a single hot key | Higher infrastructure cost and operational/streaming work. |

Do not pick a random partition key solely to spread data if the API loses its ability to query by tenant/time. The goal is to **distribute load while still serving the primary query pattern**.

## 8. Mapping and Querying with Spring Data Cassandra

Spring Data Cassandra handles entity mapping, repositories, and `CassandraTemplate`; the library **does not automatically decide** bucket/shard rules, nor does it merge results across multiple partitions into a globally ordered list. Those responsibilities belong in the service layer.

Illustrative mapping for the composite key above (omitting imports, constructors, getters/setters, `equals`, and `hashCode`):

```java
@PrimaryKeyClass
public class EventKey implements java.io.Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "shard", ordinal = 2,
                      type = PrimaryKeyType.PARTITIONED)
    private Short shard;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.ASCENDING)
    private UUID eventId;
}

@Table("events_by_tenant_bucket")
public class EventByTenantBucket {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;
}
```

Java types `UUID`, `LocalDate`, `Short`, and `Instant` map to `uuid`, `date`, `smallint`, and `timestamp` respectively; the `shop` keyspace is assumed selected in Cassandra configuration. Using `CassandraTemplate` to access one partition:

```java
Query query = Query.query(Criteria.where("tenant_id").is(tenantId))
    .and(Criteria.where("bucket_day").is(day))
    .and(Criteria.where("shard").is(shard))
    .and(Criteria.where("occurred_at").gte(fromInclusive))
    .and(Criteria.where("occurred_at").lt(toExclusive));

List<EventByTenantBucket> rows =
    cassandraTemplate.select(query, EventByTenantBucket.class);
```

This illustrates the `WHERE` predicate and is **not a complete pagination implementation**. In production, do not load huge results into a `List`; use a paging/fetch-size mechanism suited to your API and Spring Data/driver version. Each shard maintains its own paging state bound to its exact query and bind values. `LIMIT` caps rows rather than replacing paging, and it does not fix a hot partition.

Before and after adding shards, measure CQL requests per API call, pages fetched, bytes returned, `p95/p99` latency, and timeout/retry rates. Consistency level affects latency, consistency guarantees, and availability, but **cannot fix a flawed partition key design**. Never substitute `ALLOW FILTERING` or full-partition scans with service-side filtering for proper table modeling.

## 9. When Skew Comes from Topology or Background Work

Even with reasonable partition sizes, a cluster can become imbalanced due to:

1. **Token/replica placement:** RF, vnodes, `NetworkTopologyStrategy`, actual token ownership per keyspace, datacenter placement.
2. **Heterogeneous nodes:** differing CPU, heap, disk IOPS, network, or virtualization limits.
3. **Coordinator routing:** driver not performing token-aware routing properly, uneven connection distribution, or traffic concentrated in one datacenter.
4. **Asymmetric traffic:** a few partitions read/written heavily, putting pressure on the replicas holding them.
5. **Background jobs:** compaction, repair, streaming, bootstrapping, backups, and GC causing variance during the measurement window.
6. **Data shape:** TTL/tombstones, large collections, many SSTables, and wide range scans.

Correlate **disk load/storage**, **coordinator/replica request rates**, **latency**, and **resource saturation** over the same time window. A node holding more data with a normal request rate points toward storage skew; a node with a high request rate but moderate disk load points toward routing or a hot key. The two cases require different interventions.

Operational commands such as `nodetool cleanup`, repairs, token moves, or adding nodes are I/O-intensive and shift data across replicas. Do not trigger them as a knee-jerk reaction to "cure" a hot partition, and never run them without a plan tailored to the live cluster.

## 10. Measuring Impact Before and After Changes

A controlled experiment should proceed in order:

1. **Write a measurable hypothesis:** e.g., "The largest tenant's max partition size far exceeds the median; during peak hour, two replicas receive abnormally high write rates," rather than "Cassandra is slow."
2. **Capture a baseline:** `p50/p95/p99` read/write latency, timeout rate, partition size histogram, max/median traffic per node, SSTables per read, tombstone scans, CPU/disk, and CQL requests per API call.
3. **Reproduce the load:** tenant count, heavy-tail distribution, peak write rate, retention window, TTL, row size, and wide range queries.
4. **Change one primary variable:** move from tenant partitioning to tenant/day, verify results, and add sharding only if the active bucket remains hot.
5. **Evaluate both sides:** write throughput may improve while full-tenant reads slow down due to multi-partition fan-out, merging, and paging.
6. **Plan migration:** backfill/dual-write or controlled cutover; avoid missing days or reading wrong data when shard count or bucket rules change.
7. **Monitor post-deploy:** compare at equal load levels; alert if `p99`, timeouts, fan-out, or partition size tails creep back up.

| Metric | Expected Outcome After Change |
| --- | --- |
| Partition size `p95`/max | Bounded by bucket age and empirical budget. |
| Cross-node traffic/latency | Variance drops across equal hardware/DCs; no sustained node overload. |
| Request `p99`, timeout rate | Meets SLO during peak hours and multi-day queries. |
| Partitions / CQL requests per API call | Fan-out is bounded and predictable. |
| Paging, result ordering | No dropped or duplicated records across pages and shard merges. |
| CPU/disk/compaction/GC/network | No new pressure exceeding operational budget. |

A diagnostic dashboard should combine:

```text
API:     GET /tenants/{id}/events | p99 | requests/s | pages/request
TABLE:   events_by_tenant_bucket  | partition size histogram | tombstones
CLUSTER: node CPU/disk/read-write latency/coordinator & replica operations
SKEW:    max(node request rate) / median(node request rate), by DC
EVENT:   deploy / backfill / repair / compaction / timeout spike
```

The `max/median` ratio is a relative signal; if the median is near zero, the ratio loses meaning. Do not interpret this ratio without knowing total request volume and replica placement.

## 11. Practice Scenario

A system writes events from thousands of tenants into `events_by_tenant`. Most tenants generate a few thousand events/day, but one large tenant generates millions of events/day. The `GET /tenants/{id}/events` API returns results ordered by time with pagination. After six months, `p99` for the large tenant spikes, and several nodes consistently exhibit high CPU and read latency.

**Investigation steps:**

1. Inspect the CQL: `WHERE tenant_id = ?` targets the right partition key, yet each query may read too many rows/SSTables and pages.
2. Check `tablestats`/`tablehistograms`, tombstone/compaction metrics; look for evidence of max partition size far above the overall distribution.
3. During high load, run top-partition sampling if supported by the cluster; confirm **whether the large tenant is actively hot**.
4. Match the suspect partition's tokens/replicas against the slow nodes, while also checking compaction/repair/network.
5. Prototype daily/hourly time bucketing sized for per-tenant peak volume; add sharding only if the current bucket stays hot.
6. Benchmark API `p99`, fan-out query counts, paging, result correctness, and read/write cost before rolling out to production.

**Takeaway:** querying by the right partition key is necessary but not sufficient for performance. If that key holds too much data or absorbs too much traffic, the partition design itself must change.

## Remember

- **Large partitions:** check size, row count, tombstones, and growth over time; time bucketing caps accumulated size.
- **Hot keys:** inspect top read/write keys during load windows; consider sharding, caching, and reducing access frequency.
- **Skewed distribution:** examine storage, token ownership, replica placement, coordinators, and resource usage together; one CPU chart is not enough.
- **Spring Data Cassandra:** repositories/`CassandraTemplate` handle CQL and mapping, while the application must explicitly compute buckets/shards, paginate, and merge across partitions.
- **Validation:** consider an issue fixed only when `p99`/timeouts improve under real load without creating unacceptable fan-out or data inconsistencies.
