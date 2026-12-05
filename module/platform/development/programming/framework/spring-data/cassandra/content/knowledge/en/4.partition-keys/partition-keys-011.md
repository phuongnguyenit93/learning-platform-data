# Evaluating data distribution with representative loads and sample datasets

Apache Cassandra distributes **partitions** across nodes according to tokens computed from the partition key. A key design may appear well balanced on a small sample dataset, yet create a **hot partition** when a few customers write millions of events or get queried relentlessly during peak hours. Therefore, to evaluate data distribution, you must simulate both **stored data** and **real traffic sent to the system**.

This lesson belongs to the **Keys and Partitioning** chapter of **Spring Data Cassandra**. We will construct CQL tables and queries for a Java application, evaluate partition keys before adopting them in entities/repositories or `CassandraTemplate`, use representative datasets to spot load skew, and measure latency, pagination, consistency level, and read/write costs on a Cassandra cluster.

**Learning objectives:**

1. Distinguish partition distribution, disk usage, and read/write traffic distribution.
2. Select samples reflecting large/small tenants, peak loads, old/new data, TTL, and real queries.
3. Estimate partition sizes, workload concentration, and the impact of replication factor.
4. Set up repeatable tests and read the right metrics from Cassandra and the Spring application.
5. Compare daily partitions, hourly partitions, or sharding; choose a design based on measurements alongside query costs.

## 1. What does uniform distribution mean?

In Cassandra, a partition key is encoded into bytes and converted into a token by the partitioner. Tokens determine token ranges and replica sets based on replication/topology configuration. Therefore, a key with uniform hash distribution still **does not guarantee** a balanced workload.

Consider three distinct perspectives:

| Perspective | Question | Example of imbalance |
| --- | --- | --- |
| **Partition distribution** | How many partitions exist and how large is each? | Many tiny partitions, yet one partition towers over the rest |
| **Data distribution across nodes** | How much data and background work does each node/replica carry? | One node has high disk usage/SSTable/compaction backlog |
| **Traffic distribution** | Which keys or nodes receive the most reads/writes at any moment? | One tenant accounts for 50% of reads while holding only 5% of storage |

For example, 10,000 partitions of 5 MiB each total roughly 49 GiB of logical data before replication and overhead. If **one partition is read 20,000 times/second**, it can still run far hotter than the remaining 9,999 partitions even when disk usage across nodes looks balanced.

```mermaid
flowchart TD
  A["Sample dataset + query load"] --> B["Partition key design"]
  B --> C["Partitioner computes tokens"]
  C --> D["Replication strategy places replicas on nodes"]
  A --> E["Read/write frequency per partition"]
  D --> F["Storage and work per node"]
  E --> F
  F --> G["Measure p95/p99, CPU, I/O, partition size, hot keys"]
  G --> H{"Meets targets?"}
  H -->|"Yes"| I["Keep design and monitor"]
  H -->|"No"| J["Adjust buckets, shards, query tables"]
  J --> B
```

**Important point:** a node owning a smaller token range does not inherently receive fewer queries; a node holding more data does not inherently have higher latency. Inspect replica placement, driver routing, and where queries are actually sent.

## 2. Start from real query paths, not random sample tables

Suppose a multi-tenant system stores tenant activity logs. Key screens include:

- Fetch the **50 newest events** for a tenant on a given day.
- Step through subsequent pages in the same day using **paging state**.
- View tenant history across a date range; the application iterates daily buckets and combines results.
- Write events continuously, occasionally updating or deleting miswritten events.

Initial design:

```sql
CREATE TABLE tenant_events_by_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

The **partition key** is `(tenant_id, event_day)`; `occurred_at` and `event_id` are clustering columns that locate and order rows inside the partition. All events for **one tenant on one day** sit in the same logical partition, replicated across multiple replicas per the replication factor.

Primary query:

```sql
SELECT occurred_at, event_id, event_type, payload
FROM tenant_events_by_day
WHERE tenant_id = 3b97ef7a-55e1-49fa-9cfa-9f6aa67fd513
  AND event_day = '2026-11-25'
LIMIT 50;
```

The query supplies the full partition key and leverages clustering order, giving a direct read path within one partition. Yet if a tenant has an extreme write rate, the **daily partition** can grow wide, get hit too frequently, or accumulate many tombstones. A synthetic sample of 100 tenants uniformly writing 100 events/day would hide all of those issues.

Do not switch to `PRIMARY KEY (event_id)` solely because UUIDs hash uniformly: that form supports looking up one event by ID, yet **does not directly support** tenant/day event lists. Cassandra must be modeled around the set of queries to serve, potentially requiring **multiple tables** for different query directions.

## 3. Representative samples must include both the "long tail" and high-pressure outliers

There is no single "representative dataset" universal to all systems. A sample is only useful when it reflects **characteristics that alter partition size and requests per partition**.

### 3.1. Tenant stratification

Suppose product metrics show the system has **500 tenants** and **12 million events/day** total. The following table is a **hypothetical scenario for learning how to design tests**, not measurements from a real cluster:

| Tier | Tenant count | Share of writes | Share of reads | Avg events/tenant/day |
| --- | ---: | ---: | ---: | ---: |
| Large tenants | 5 (1%) | 40% | 70% | 960,000 |
| Medium tenants | 95 (19%) | 35% | 20% | Approx. 44,200 |
| Small tenants | 400 (80%) | 25% | 10% | 7,500 |
| **Total** | **500** | **100%** | **100%** | — |

If you pick 50 tenants uniformly at random without stratification, you could miss all five large tenants—even though they drive **40% of new data and 70% of read queries**.

A better sampling strategy:

1. Retain **all** large tenants and the highest-load keys.
2. Sample medium and small tenants across diverse traffic levels, data lifecycles, and timezones.
3. When scaling data down for test runs, record **weights** so you do not misinterpret proportions in the original population.
4. Add dedicated scenarios for brand-new tenants, tenants experiencing sudden bursts, and anomalous tenants.

Stratifying by **tenant count** and stratifying by **request volume** are two different things: preserve both. A tenant with few rows can still run extremely hot if the application polls the same history page continuously.

### 3.2. Mandatory dimensions to cover

| Data or load dimension | What the sample must include | Bias if omitted |
| --- | --- | --- |
| Key distribution | Large/small tenants, top read/write tenants, many quiet tenants | Underestimates hot partitions |
| Time | Normal hours, peak hours, weekends, month-end, campaign days | Misses bursts and hourly skew |
| Data age | Today, last 7 days, old data, TTL-expired data | Misses historical partitions and SSTables/tombstones |
| Row size | Median, p95/p99 payload, unusually large values | Underpredicts partition size |
| Operation mix | Inserts, updates, deletes, reads, paging in realistic proportions | Unrealistic write-only or read-only simulation |
| Queries | Single-partition lookups, multi-day, type filters, first/deep pages | Picking a key good for one API that causes fan-out in another |
| Read/write interference | Same tenant written and read simultaneously during peak hours | Misses CPU/I/O contention on replicas |
| Consistency and topology | RF, datacenter count, consistency level, rack layout | Comparing under mismatched operational conditions |
| Lifecycle | Retention, TTL, bulk deletes, late backfills, history edits | Misses tombstones, compaction, and long-term growth |

**Sample data does not need real personal information.** Use stable synthetic tenant IDs and anonymized or synthetically generated payloads that preserve **realistic size and frequency distributions**. Replacing every payload with identical short strings alters compression ratios too; generate mock data matching real lengths and compressibility.

## 4. Separating static dataset sampling from dynamic workload traces

A snapshot holding exactly 12 million events still does not tell how many requests/second Cassandra sustains. Two input sets are required:

### A. Dataset: what resides in the table

For each partition key `(tenant_id, event_day)`, capture:

- Row/cell count, estimated bytes, and payload sizes.
- Data age, presence of TTL, update/delete rates.
- Partitions per tenant/day and size percentiles: p50, p95, p99, max.
- Active buckets surviving within the retention window.

### B. Workload trace: operations the application sends

Each trace line can contain:

```text
timestamp_utc, operation, tenant_id, event_day, query_shape, page_size, payload_bytes
2026-11-25T09:00:00.012Z, READ_DAY, tenant-A, 2026-11-25, LATEST_EVENTS, 50, 0
2026-11-25T09:00:00.018Z, WRITE,    tenant-B, 2026-11-25, INSERT_EVENT,  0, 2300
2026-11-25T09:00:00.029Z, READ_DAY, tenant-A, 2026-11-25, NEXT_PAGE,     50, 0
```

Tenant IDs in the trace snippet are illustrative labels; use valid UUIDs when running SQL. The `query_shape` attribute is especially critical: reading by ID, reading the 50 newest events, and reading 10 days carry vastly different costs even for the same customer.

Track **arrival rate** and **concurrency**. For example, an average of 8,000 writes/sec with 25,000 writes/sec peaks and repeated 60-second bursts creates completely different pressure than a flat 8,000 writes/sec all day. Inter-arrival timing matters, not just totals.

### Avoiding two common sampling errors

**Error 1 – uniform 1% row sampling.** This sampling preserves row proportions across large tenants, yet strips away 99% of **rows inside each partition**, making a real 1 GiB partition look like 10 MiB. When evaluating size, keep large partitions **intact** or faithfully reconstruct their true scale.

**Error 2 – uniform random traffic across all keys.** Giving every tenant equal read probability erases the skew where a few tenants dominate QPS. Use **weighted distributions** and reproduce both hot keys and traffic spikes.

## 5. Estimating distribution before benchmarking

### 5.1. Partition size

For partition `p`:

\[
S_p \approx \sum_{r \in p} (\text{payload bytes of row } r + \text{storage overhead})
\]

This size is an **estimate**, not exact disk usage. Cassandra adds serialization, metadata, indexes, compression, tombstones, and SSTable structures; real measurements on nodes can differ noticeably.

Using the **large tenant** example from section 3, assuming average business payload per row is roughly **1.5 KiB**:

\[
\frac{12\,000\,000 \times 40\%}{5} = 960\,000\ \text{rows/tenant/day}
\]

\[
960\,000 \times 1.5\ \text{KiB}
\approx 1.37\ \text{GiB/partition/day}
\]

The **1.37 GiB** figure is estimated raw row data alone, before overhead and compression effects. It warns that daily partitions for the large tier may be far too wide. Per Apache Cassandra data-modeling guidance, a common **rule of thumb** is keeping partitions under roughly **100 MB** and cell counts under roughly **100,000**; this is a **reference guideline**, not a hard limit, and must be verified on your exact version and workload.

Also compute:

- `p50(S_p)`, `p95(S_p)`, `p99(S_p)`, and `max(S_p)`;
- Count of partitions exceeding internal thresholds and the **byte share** held by those partitions;
- Whether partition size grows unboundedly with data age or is bounded by time buckets.

**Looking only at average size hides the distribution tail.** One million tiny partitions do not offset a single oversized partition causing timeouts.

### 5.2. Traffic distribution per partition

Let `R_p(t)` and `W_p(t)` denote reads/writes per second hitting partition `p` during interval `t`. Useful metrics:

| Metric | Simple calculation | Meaning |
| --- | --- | --- |
| Top 1% key share | Total QPS of hottest 1% keys / total QPS | Degree of traffic concentration |
| Max/median QPS | Hottest key QPS / median QPS of **active keys** | Gap between hot keys and typical keys |
| Burst ratio | Peak QPS / average QPS for the same key group | Amplitude of traffic spikes |
| Read/write mix | Read vs. write query count by API and key | Distinguishes read vs. write bottlenecks |
| Rows scanned vs. returned | Rows/cells/tombstones scanned vs. rows returned | Efficiency of the query shape |

When median QPS is 0, do not divide max/median; report inactive key counts separately and use meaningful percentiles. A **tenant × hour heatmap** reveals temporal skew far better than a daily average chart.

### 5.3. From partitions to replicas and nodes

With replication factor `RF = 3` in a single datacenter, one partition has **three logical copies** across appropriate replicas. Cluster disk footprint driven by table data is roughly:

\[
\text{Raw data footprint} \times RF
\]

In practice, adjust for compression, indexes, commit logs, compaction, snapshots, inter-replica variance, and reserve headroom. This is **not** an exact per-machine disk prediction formula.

A 1-node / RF=1 test does not represent an RF=3 production cluster if the goal is evaluating replica distribution, consistency overhead, and network I/O. With multiple datacenters, also factor in the replication strategy and consistency levels like `LOCAL_QUORUM`.

## 6. Designing three candidate partition keys for comparison

Instead of mutating one table repeatedly and comparing uncontrolled metrics, create **independent candidate tables in a test environment**. Each table holds the same business content while varying how partitions are formed.

### Option A: by tenant/day

```sql
CREATE TABLE tenant_events_by_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

**Pros:** looking up a single day only needs tenant and date, reading one partition. **Risks:** large tenants produce huge partitions and concentrate requests onto a single replica set.

### Option B: by tenant/hour

```sql
CREATE TABLE tenant_events_by_hour (
    tenant_id uuid,
    event_hour timestamp,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_hour), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

`event_hour` must be a **UTC-normalized start-of-hour timestamp**. Every client must share the exact same bucket calculation rule to avoid writing to the wrong partition.

**Pros:** partitions data by time, capping row accumulation per key. **Trade-off:** querying an entire day must scan up to 24 populated hourly buckets and merge sort results in the application.

### Option C: by tenant/hour/shard

```sql
CREATE TABLE tenant_events_by_hour_shard (
    tenant_id uuid,
    event_hour timestamp,
    shard smallint,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, event_hour, shard), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

The application derives a deterministic `shard` from the event ID, e.g. `shard = floorMod(hash(event_id), N)` with `N = 8`. The same `event_id` must always resolve to the same shard so updates/deletes hit the right partition. Persist/resolve the `N` applied per bucket if shard count policies change later.

**Pros:** spreads writes for one tenant/hour across multiple partitions, usually reducing size and access rate per partition. **Trade-off:** reading an hour's full data requires reading all shards and **merge-sorting** by `occurred_at` and `event_id`. Fan-out, paging, and merge costs can outweigh load-spreading gains if shard count is too high.

| Design question | A: tenant/day | B: tenant/hour | C: tenant/hour/shard |
| --- | --- | --- | --- |
| Partitions to read a full day | Up to 1 | Up to 24 | Up to `24 × N` |
| Hot partition size bounding | Low | Better if load spreads across hours | Better if hash/shards spread load well |
| Complexity of descending-time reads | Low | Must iterate hourly buckets | Must iterate shards and merge order |
| Writes of a very hot tenant | Can create a hotspot | Shrinks size, yet still hot within the hour | Opportunity to spread across more tokens |
| Schema/routing changes | Simple | Adds bucket rules | Adds shard rules, versioning, and merging |

The "up to 24" figure assumes a full 24-hour UTC day and an API reading all hours. Queries reading only the latest hour incur far less fan-out. Do not add shards if hourly bucketing alone already meets targets.

## 7. Planning a truly representative test run

Define a **test matrix** before generating data or sending requests:

| Scenario | Dataset | Workload | Goal |
| --- | --- | --- | --- |
| **Baseline** | Tenant tiers at realistic ratios, 7–30 days of data | Normal load | Verify partition sizes and read paths |
| **Peak hour** | Same dataset | Replay minute-by-minute peak read/write rates | Spot hot partitions and p99 under load |
| **Single-tenant spike** | One large tenant surges in one hour | Elevated requests to the same partition | Verify tolerance to severe skew |
| **Historical reads** | Realistic age distribution, TTL, and deletes | Multi-bucket reads, deep pagination | Measure fan-out, tombstones, and deep-page latency |
| **Backfill/mutations** | Late-arriving events, historical edits | Interleaved updates/deletes with reads | Measure compaction, SSTables, and read cost |
| **Soak test** | Dataset growing through retention | Sustained load long enough for flush/compaction | Catch designs that only look good initially |

For meaningful comparisons:

1. Keep **identical machine types, Cassandra version, RF, topology/DC, consistency level, compaction strategy, and logical payloads** across candidates; if any variable changes, record it as a separate experiment.
2. Set **acceptance targets** beforehand: e.g. read API p99 under 200 ms at target load, acceptable timeout/error rate, p99 partition within size budget, and headroom on CPU/I/O/disk. These numbers are illustrative; actual SLAs come from your system.
3. Preload the dataset **first**, warm up connections/caches, run a ramp-up, and collect metrics during steady state. Repeat runs to reduce noise.
4. For TTL/compaction behavior, run long enough to observe the data lifecycle; a 2-minute benchmark cannot prove multi-day stability.
5. Separate **client-side latency** (from the app), **server-side latency** (node), and total API latency spanning multiple queries/fan-out.
6. Record healthy node count, pending compactions, disk utilization, and load-test client resource limits. An underpowered load generator can skew conclusions about Cassandra.

Never run heavy load tests against a production cluster. Use a properly sized test environment or resource-bounded replay after testing with small workloads first.

### Validate query shapes before sending load

For the daily table, a proper query supplies both `tenant_id` and `event_day`:

```sql
SELECT occurred_at, event_id, event_type
FROM tenant_events_by_day
WHERE tenant_id = 3b97ef7a-55e1-49fa-9cfa-9f6aa67fd513
  AND event_day = '2026-11-25'
LIMIT 50;
```

Do not use `ALLOW FILTERING` or full-table `SELECT COUNT(*)` to measure dataset sizes: those queries scan widely and distort the workload. Compute input distributions **outside the online query path**, or measure via well-designed metrics/sampling pipelines.

## 8. Observing Cassandra at the right metric levels

On Cassandra nodes with administrative access, you can run:

```bash
nodetool status
nodetool tablestats <keyspace>.tenant_events_by_day
nodetool tablehistograms <keyspace> tenant_events_by_day
nodetool toppartitions <keyspace> tenant_events_by_day 10000
nodetool compactionstats
```

Here `toppartitions` uses a **10,000 ms** sampling window following Cassandra 5.0 documentation syntax; options and output formatting may vary by version. This tool **samples local activity** on a node rather than providing an exhaustive cluster-wide ledger of every hot key. To compare across the cluster, sample across relevant nodes and windows.

| Observation | What it tells you | What NOT to infer |
| --- | --- | --- |
| `nodetool status` | Node up/down, overall load, and token ownership | "Nodes with equal disk load have equal QPS" |
| `tablestats` | Disk/SSTable space, estimated partitions, reads/writes, tombstones, table health on the node | "Exact byte size of each individual hot partition" |
| `tablehistograms` | Estimated percentiles of partition size, cell count, SSTables per read, and local latency | "These percentiles equal client-observed API p99" |
| `toppartitions` | Partitions sampled as hot during the measurement window | "Lists every hot key at all times" |
| `compactionstats` | Running/pending compactions and background backlog | "Zero backlog means the partition key is optimal" |
| Driver/application metrics | Request rates, retries, timeouts, p50/p95/p99, queries per API call | "Low p99 on tiny data is good enough" |

**Measure both node and application.** For example, `tablehistograms` p99 may be low, yet an API reading 24 buckets shows high p99 because the app executes many queries and merges results. Conversely, high CPU on a coordinator does not automatically mean storage replicas are skewed; inspect driver config, token-aware routing, and retries.

To inspect the token of **a known key**:

```sql
SELECT token(tenant_id, event_day) AS partition_token,
       tenant_id, event_day
FROM tenant_events_by_day
WHERE tenant_id = 3b97ef7a-55e1-49fa-9cfa-9f6aa67fd513
  AND event_day = '2026-11-25'
LIMIT 1;
```

Token values help understand partitioner mapping, not as a "score" for hotness. **Tokens do not represent partition size or read frequency.** The query above only returns a result when the partition exists and has visible rows.

## 9. Evaluating from Spring Data Cassandra

Spring Data Cassandra provides entity mapping, repositories, and `CassandraTemplate`, yet **partition key design still governs** whether requests route to the right partitions.

### Matching the CQL schema in mappings

Key and entity skeleton for Option A:

```java
@PrimaryKeyClass
public class TenantEventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.ASCENDING)
    private UUID eventId;

    // Add constructors, getters/setters, equals, and hashCode.
}

@Table("tenant_events_by_day")
public class TenantEvent {
    @PrimaryKey
    private TenantEventKey key;
    private String eventType;
    private String payload;

    // Add constructors and getters/setters.
}

public interface TenantEventRepository
        extends CassandraRepository<TenantEvent, TenantEventKey> {
}
```

This is an **illustrative mapping snippet**; add imports and Java class methods before compiling. With default naming, verify camelCase vs. snake_case column names; declare `@Column("event_type")` explicitly if naming conventions are not uniformly enforced across the project.

`PARTITIONED` columns must match **both order and values** of the CQL partition key. Never benchmark a properly keyed CQL query and then let a production repository run a query missing `event_day`: the two read paths are no longer equivalent.

### A direct read path with `CassandraTemplate`

```java
UUID tenantId = UUID.fromString("3b97ef7a-55e1-49fa-9cfa-9f6aa67fd513");
LocalDate day = LocalDate.of(2026, 11, 25);

Query query = Query.query(
        Criteria.where("tenant_id").is(tenantId),
        Criteria.where("event_day").is(day)
).limit(50);

List<TenantEvent> events =
        cassandraTemplate.select(query, TenantEvent.class);
```

This example fetches only a **50-row bounded slice** within one partition; real code needs imports for `Query`, `Criteria`, and `CassandraTemplate` configuration. For multi-page queries, use **paging state**/`Slice` as supported by Spring Data Cassandra/the driver. Cassandra pagination progresses **sequentially forward**; "jump straight to offset 500,000" is not a natural pagination path like SQL `OFFSET`.

### Instrumenting application and driver

Record metrics along dimensions that can be analyzed without label-cardinality explosion:

| Metric or attribute | Examples |
| --- | --- |
| Query shape | `READ_LATEST_DAY`, `READ_HISTORY_WEEK`, `WRITE_EVENT` |
| Load level | Current QPS, in-flight requests, bytes/second |
| Latency | Client p50, p95, p99; server latency per table |
| Result stats | Rows returned, page size, page count, timeouts, retries |
| Hot keys | Top keys from controlled sampling/tracing/audits |
| Topology | DC, RF, consistency level, coordinator/target node via proper metadata |

Avoid attaching **raw `tenant_id` or `event_id` as metric labels on every request**: cardinality can explode. To analyze hot tenants, use sampled logs or windowed aggregations outside high-cardinality metric systems; if data is sensitive, use stable anonymized IDs.

A driver with token-aware routing can prefer appropriate replicas when queries include full routing keys, yet it **cannot split a hot partition into smaller partitions**. When requests pile onto one key, change the bucket/shard design or workload distribution rather than merely swapping repositories for templates.

## 10. Interpreting results and choosing a design

Suppose testing with identical data/load yields these **simulated results** (numbers illustrate the analytical method only, **not a real benchmark**):

| Metric | A: daily | B: hourly | C: hourly + 8 shards |
| --- | ---: | ---: | ---: |
| Largest observed partition | 1.45 GiB | 110 MiB | 17 MiB |
| p99 "50 newest events" API | 380 ms | 130 ms | 110 ms |
| p99 "full-day history" API | 410 ms | 180 ms | 360 ms |
| Max partitions read for one day | 1 | 24 | 192 |
| Peak CPU on hottest replica | 93% | 71% | 64% |
| Extra fan-out requests | Low | Medium | High |

Suppose the p99 target for both APIs is 200 ms, and operational budgets aim to keep most partitions under ~100 MiB:

- **A** fails both partition size and latency for both APIs, despite simple single-partition reads.
- **B** improves dramatically, though the 110 MiB peak partition warrants inspecting hourly distribution and payloads; bucketing could be tuned for extreme tenants.
- **C** drops peak partition size and CPU, yet **full-day history is slower than B** because of shard fan-out even when each partition is tiny.

**Do not pick Option C merely because its partitions are smallest.** If the primary feature is viewing a full day's history, B may offer a better overall cost. If the product prioritizes ingesting hundreds of thousands of events/sec from huge tenants, C may be worthwhile provided read costs stay controlled.

A decision scorecard should include:

1. **Correctness:** do required query shapes remain supported, with result ordering and consistency preserved?
2. **Speed:** per-API p99 at peak, timeouts/retries, sustainable throughput.
3. **Capacity:** max/p99 partition size, total SSTables, disk headroom for compaction.
4. **Operations:** bucket/shard complexity, changing `N`, backfill, TTL, repair, scale-out.
5. **Growth:** if traffic grows 2–5x, does the design stay safe or require re-partitioning?

In real applications, changing a partition key usually means **creating a new table, backfilling, and dual-writing/reading during cutover**, because you cannot simply `ALTER TABLE` to change a primary key. Migration cost belongs in the decision.

## 11. Mistakes that produce "deceptively pretty" test results

| Mistake | Why conclusions fail | How to avoid |
| --- | --- | --- |
| Generating only random UUIDs with equal rows per key | Hashes look even, yet hot tenants are missing | Preserve per-tier volume and QPS distributions |
| Sampling 1% of rows and measuring partition size directly | Large partitions shrink 100x | Reconstruct full-scale partitions for major tiers |
| Testing only one day of freshly written data | Hides TTL, tombstones, multiple SSTables, compaction | Include aged data and extended soak tests |
| Testing RF=1 and extrapolating to RF=3 | Misses replica, network, and consistency costs | Keep topology/RF consistent across comparisons |
| Checking only `nodetool status` | Disk load/ownership does not show hot keys or API p99 | Combine histograms, toppartitions, and driver metrics |
| Measuring only median latency | Hides large tenants and traffic spikes | Track p95/p99 and timeouts per query shape |
| Varying payload/TTL/consistency across options | Breaks controlled comparison | Pin variables and document any differences |
| "Just add nodes" | One hot partition still maps to one replica set | Re-evaluate partitioning, sharding, and per-key load |
| Enabling `ALLOW FILTERING` to run any query | Causes wide scans and masks data model flaws | Design tables for real queries |
| Increasing shard count arbitrarily | Read fan-out and merge/paging costs spike | Shard only with evidence of hot partitions |

### Notes on consistency and paging

Raising consistency level can require more replicas to respond and alter latency, yet **cannot fix an unbalanced partition key**. When comparing two partitioning designs, keep consistency level constant (e.g. `LOCAL_QUORUM` if that matches production) and track errors/timeouts alongside retry rates.

For APIs reading multiple buckets or shards, each query stream has its **own paging state**. To present a globally time-ordered result page, the application must retain stream states and perform an ordered merge; never concatenate `Slice` pages arbitrarily and assume they form an accurate global page.

## 12. Reusable evaluation process for projects

| Step | Deliverable | Check question |
| --- | --- | --- |
| 1. Catalog queries | Query shapes, WHERE clauses, sort, LIMIT, paging | Does every query have a directly supporting table/partition key? |
| 2. Gather distributions | Tenant-stratified dataset, QPS by key/hour, payloads, TTL | Are both hot keys and the long tail included? |
| 3. Estimate partitions | p50/p95/p99/max rows, cells, bytes, and growth | Are any partitions oversized or unbounded? |
| 4. Prepare candidates | CQL schemas and Spring mappings per option | Do writers and readers always compute buckets/shards identically? |
| 5. Execute tests | Results across baseline, peak, skew, and history | Are RF, consistency, payloads, and hardware equivalent? |
| 6. Analyze | API p99, hot keys, partition histograms, compaction/disk | Is the bottleneck in keys, queries, or other resources? |
| 7. Decide | Chosen option, trade-offs, scaling/migration plan | Does it meet SLAs and remain operable under growth? |

Record the data generator seed, schema version, and load-test parameters so scenarios can be re-run after optimizations. Compare on **identical business units and data scales**, not disparate row counts across runs.

## 13. Knowledge self-check

**Question 1.** A cluster shows nearly even disk load across nodes, yet read p99 for one tenant is consistently high. Can you conclude the partition key is good because tokens are evenly spread?

<details>
<summary>Suggested answer</summary>

No. Disk load and token ownership do not reflect partition hotness. Check per-key read QPS/frequency, partition size, tombstone count, routing, and query p99 for that tenant.
</details>

**Question 2.** Among 500 tenants, 5 large tenants produce 40% of events. Why is taking a 1% row sample and measuring sample partition sizes usually insufficient?

<details>
<summary>Suggested answer</summary>

Row sampling shrinks row counts per partition, whereas production stores **all** matching rows in those partitions. The test dataset must recreate large partitions at true density and simulate the traffic of hot tenants.
</details>

**Question 3.** Hourly bucketing shrinks partition size 24x. Is p99 for an API viewing an entire day guaranteed to drop 24x?

<details>
<summary>Suggested answer</summary>

No. The API may have to query up to 24 partitions and merge results. Fan-out, network overhead, paging, and total scanned rows can make the API slower even though each individual partition is small.
</details>

**Question 4.** You shard using `hash(event_id) mod 8`, later increasing to mod 16. Which key must be used to delete an older event?

<details>
<summary>Suggested answer</summary>

You must use **the shard rule applied when the old event was written**, i.e. `N = 8` if that governed that bucket/data version. Recomputing with 16 can target the wrong partition. Track shard policy versions or execute an explicit migration.
</details>

**Question 5.** Why measure p99 at the Spring/driver layer alongside node-level `tablehistograms`?

<details>
<summary>Suggested answer</summary>

Because one application request can emit multiple CQL queries across buckets/shards and wait on network, retries, paging, and result merging. Single-query execution time on a node does not represent the full end-to-end API latency seen by users.
</details>

## 14. Takeaways

- **Uniform hash distribution ≠ uniform disk usage ≠ uniform load.** Measure all three separately.
- **Representative datasets must preserve very large partitions and hot tenants**, while workload traces must capture peak hours, query shapes, read/write mix, TTL, and data age.
- **Evaluate partition keys against query SLAs**, partitions touched per request, and replica hotness—not average size alone.
- **Bucketing** bounds data accumulation; **sharding** can spread hot partitions, yet increases fan-out and merge/paging complexity.
- With **Spring Data Cassandra**, entities, repositories, and `CassandraTemplate` must use the exact partition keys validated in CQL, and latency/timeouts must be measured at the application layer.

### References

- [Apache Cassandra – Data modeling: Introduction](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – Evaluating and refining data models](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/data-modeling_refining.html)
- [Apache Cassandra – nodetool toppartitions](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/toppartitions.html)
- [Apache Cassandra – nodetool tablestats](https://cassandra.apache.org/doc/latest/cassandra/managing/tools/nodetool/tablestats.html)
- [Apache Cassandra – nodetool tablehistograms](https://cassandra.apache.org/doc/stable/cassandra/managing/tools/nodetool/tablehistograms.html)
- [Spring Data for Apache Cassandra – Persisting entities with CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Cassandra repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html)
