# Identifying Multi-Partition Queries and Redesigning Access Paths

## Learning Objectives

After completing this lesson, you will be able to:

- Explain **partition keys**, **clustering keys**, coordinators, and replicas in Cassandra, distinguishing a single-partition lookup from a query probing multiple partitions.
- Detect **multi-partition fan-out**, token/range scans, overly wide partitions, hot partitions, tombstone-heavy reads, and costly uses of `ALLOW FILTERING`.
- Read CQL patterns, primary-key models, logs/tracing, and metrics to predict query cost before micro-optimizing Java.
- Design Cassandra tables **around query patterns**: changing partition keys, time bucketing, sharding/bucketing, dedicated read tables, and bounding time windows.
- Write Java using **Apache Cassandra Java Driver 4** with prepared statements, bounded paging, deadlines, bounded fan-out, sorting/merging, and explicit partial-result handling.
- Understand why `LIMIT`, fetch size, `paging state`, `IN`, or raising consistency level **does not by itself turn** a wide scan into a cheap query.
- Plan migrations from legacy tables to new read models, handling late events, versioning, TTL/tombstones, and testing against skewed datasets.

## 1. Context: One Simple API Can Wake Up the Entire Cluster

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). The **Java and Cassandra** chapter focuses on implementing read/write patterns aligned with Cassandra's distributed model.

A device monitoring system stores telemetry:

~~~text
tenantId      = factory-a
deviceId      = pump-07
observedAt    = 2026-11-29T08:30:00Z
temperatureC  = 41.7
eventId       = 550e8400-e29b-41d4-a716-446655440000
~~~

API requirement:

> Give me **the 50 latest temperature readings** for device `pump-07` in `factory-a`.

A developer might assume:

~~~sql
SELECT *
FROM telemetry
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
ORDER BY observed_at DESC
LIMIT 50;
~~~

is a tiny query because it returns only 50 rows. Yet **cost is not determined by returned row count alone**. If the partition key is unconstrained or records scatter across too many partitions, Cassandra may have to inspect many data regions, nodes, or tombstones before gathering 50 results.

A query with `LIMIT 50` that touches thousands of partitions is **fundamentally different** from fetching the first 50 rows of one known partition.

### 1.1. Two Kinds of Cost to Watch

| Cost Type | Example | Why It Is Dangerous |
| --- | --- | --- |
| **Many partitions** | Query scatters across 90 days, many shards, many devices | Many requests/replicas, fan-out, coordination, and merging |
| **One oversized partition** | One device writes 1,000 events/sec into the same partition all day | Wide/hot partition, SSTable/tombstone scans, memory and latency |

A design that reduces partition counts without controlling **each partition's size and hotness** can also fail. Conversely, splitting too finely forces a single result page to hit too many partitions.

### 1.2. Concrete Target Design

By the end of this lesson, we replace "fetch everything then filter/sort in Java" with:

~~~text
API: GET /tenants/me/devices/pump-07/readings?from=...&to=...
           |
           v
Java: authenticate tenant + cap window
           |
           v
Compute bounded list of bucket_days (e.g., max 7 days)
           |
           v
Query each (tenant, device, day) partition via prepared CQL
           |
           v
Bound rows, page size, concurrent queries, and deadline
           |
           v
Build response + cursor/hasMore with explicit semantics
~~~

## 2. How Does Cassandra Route Data by Partition?

### 2.1. The Partition Key Determines Where Data Lives

Consider the table:

~~~sql
CREATE TABLE readings_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    quality text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Explanation:

- **Partition key:** `(tenant_id, device_id, bucket_day)` identifies the partition.
- **Clustering columns:** `(observed_at, event_id)` order rows **inside the partition** according to the declared clustering order.
- **Regular columns:** `temperature_c`, `quality` are payload data.
- `event_id` prevents two events at the same `observed_at` from overwriting each other via duplicate primary keys, and provides a deterministic tie-breaker within the partition.

~~~text
Partition (factory-a, pump-07, 2026-11-29):
  08:30:02  event-3   41.7
  08:30:01  event-2   41.6
  08:30:00  event-1   41.5

Partition (factory-a, pump-07, 2026-11-28):
  23:59:59  event-9   40.8
  23:59:58  event-8   40.7
~~~

In a cluster, a partition gets a **token** hashed from its partition key. Token distribution and replication strategy assign the responsible replicas. The driver supports **token-aware routing** when given the complete partition key and matching metadata.

### 2.2. Querying the Exact Partition

~~~sql
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
  AND bucket_day = '2026-11-29'
LIMIT 50;
~~~

The query specifies the full partition key, so Cassandra can compute the token and locate replicas. With the declared clustering order, it returns the newest rows first **within that partition**.

Of course, a single partition can still grow oversized or accumulate many tombstones. **Targeting one partition is a necessary condition for cheap online queries, not a universal guarantee of low latency.**

### 2.3. Query Missing Part of the Partition Key

~~~sql
-- Wrong query pattern for the table above:
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
LIMIT 50;
~~~

`bucket_day` is a **component of the partition key**. A query cannot simply "omit" it and still perform an index seek to one partition. Under this schema, CQL rejects queries missing partition-key predicates; adding `ALLOW FILTERING` does not turn the problem into a single-partition query.

In Cassandra, a composite partition key **is not an RDBMS prefix index** that lets you query on a subset of columns and still efficiently reach only matching partitions.

### 2.4. Clustering Keys Do Not Replace Partition Keys

~~~sql
-- Has time, yet cannot locate the partition:
SELECT *
FROM readings_by_device_day
WHERE observed_at >= '2026-11-29T08:00:00Z';
~~~

`observed_at` is a clustering key, useful **only after a partition has been selected**. It is not a global index to search across all devices in the cluster by time.

If an API needs "the 50 latest events **across the whole factory**", you need **another query-oriented table**, a search engine, or a pre-aggregated read model. Never point at `readings_by_device_day` expecting Cassandra to join/sort all partitions like an RDBMS.

### 2.5. How Many Nodes Does One Query Touch?

Never claim:

> A single-partition query always touches exactly one node.

Cassandra stores **replicas** of a partition per replication factor, and how many replicas the coordinator queries/awaits depends on read consistency level, topology, and cluster health.

Distinguish:

- **One logical partition:** the set of rows sharing the same partition key.
- **Replicas of that partition:** multiple copies placed across nodes.
- **Multi-partition fan-out:** a query or app having to look up many different partition keys.

A single-partition query at `LOCAL_QUORUM` can still contact multiple replicas, yet it never needs to scan every partition of a tenant to find rows belonging to the requested key.

## 3. Query Patterns Signaling High Partition Cost

### 3.1. CQL Identification Matrix

| Query Pattern | Signal | Analysis |
| --- | --- | --- |
| Equality on **entire partition key** | `tenant_id=? AND device_id=? AND bucket_day=?` | Can route to one partition |
| Range on clustering key after full partition key | `... AND observed_at>=? AND observed_at<?` | Usually good if range inside partition is bounded |
| Omitted partition-key component | Missing `bucket_day` | Cannot perform intended single-partition seek |
| Non-key filter only | `WHERE quality='BAD'` | Needs index/other read table or costly filtering |
| `IN` across multiple partition keys | `device_id IN (...)` where CQL supports | Logical fan-out; not free just because it is one statement |
| Many buckets with one query per bucket | App loops 365 consecutive days | 365 partition visits; must bound window |
| `token(...)` range scan | Reading by token intervals | Fits controlled batch/ETL, not interactive top-N APIs |
| `ALLOW FILTERING` | Planner may filter after reading data | Scan warning, not an optimization toggle |
| `LIMIT 20` without partition predicate | Small output yet large scan | `LIMIT` caps output, not routing |
| `SELECT *` on large rows/collections | Large payload despite few rows | Needs projection and result-size bounds |

**Important:** modern Cassandra versions/indexes like SAI and specialized query patterns can look up non-partition fields more efficiently. Still, having an index **does not automatically guarantee** global sorting, group-bys, or visiting few partitions. Verify version, query plans/metrics, and real data.

### 3.2. Anti-Pattern Example: Paginating via a Scan

Suppose a developer writes:

~~~sql
SELECT tenant_id, device_id, observed_at, temperature_c
FROM readings_by_device_day
WHERE quality = 'BAD'
ALLOW FILTERING;
~~~

Cassandra lacks sufficient key info to target one partition. Without a suitable index on `quality`, the server may scan and filter vast amounts of data.

Adding:

~~~sql
LIMIT 20
~~~

means only "return at most 20 matching rows", **not that only 20 rows/partitions were inspected**. If `BAD` events are rare, massive amounts of data may be scanned before finding 20 matches.

### 3.3. `ALLOW FILTERING` Is Not an Architectural Solution

A query like:

~~~sql
SELECT *
FROM readings_by_device_day
WHERE quality = 'BAD'
ALLOW FILTERING;
~~~

might work in small-dataset experiments, yet rarely fits endpoints with strict SLAs and continuously growing data.

Mandatory questions before using it:

1. Does the query specify the partition key?
2. Is a dedicated index compatible with the predicate?
3. How much data must be inspected to produce one result?
4. What are the call frequency and concurrency?
5. Will growing data or post-migration phases cause costs to spike suddenly?
6. Can we build a **query-driven read table** instead?

Post-filtering inside a **known small partition** can be acceptable in bounded cases; do not turn the warning into a blind ban on `ALLOW FILTERING`, yet never use it to mask modeling flaws.

### 3.4. `IN` on a Partition Key Still Causes Fan-Out

Suppose we have:

~~~sql
CREATE TABLE device_state_by_id (
    tenant_id text,
    device_id text,
    status text,
    last_seen_at timestamp,
    PRIMARY KEY ((tenant_id, device_id))
);
~~~

A UI showing 500 devices can fetch details via keyed lookups:

~~~text
GET state(factory-a, pump-001)
GET state(factory-a, pump-002)
...
GET state(factory-a, pump-500)
~~~

This remains **500 logical partitions**, whether Java wraps them in one method, pipelines them, or uses `IN` syntax where CQL permits. For composite keys, `IN` syntax also depends on key position and CQL version; never assume you can pass arbitrary tuple lists and ignore routing.

Optimization starts with asking **whether the UI truly needs 500 entities**, whether a group/site read model exists, what batch size fits, and how fan-out is bounded.

### 3.5. One Oversized Partition Is Also an Anti-Pattern

~~~sql
CREATE TABLE all_events_by_device (
    tenant_id text,
    device_id text,
    observed_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, device_id), observed_at, event_id)
);
~~~

A device emitting telemetry continuously for **years** causes one partition to grow unboundedly. When a device becomes a "hot key", read/write load concentrates on the same replica set. Adding cluster nodes does not split **a single partition key** across multiple tokens.

Common remedies are **time bucketing**, and when a single bucket remains too hot, intentional **deterministic sharding/bucketing**.

## 4. Observe with Data and Metrics Instead of Guessing

### 4.1. Write a "Query Pattern Card" per Endpoint

Before editing code, document:

~~~text
Name: telemetry.latestByDevice
Caller: REST GET /devices/{id}/readings
Tenant: from authenticated principal
Filter: tenantId, deviceId, [from,to)
Sort: observedAt DESC, eventId ASC
Limit: 50 (max 100)
SLO: p95 target defined by ops team
Dataset: 1 million devices, heavily skewed traffic by device
Current fan-out: 1..365 day partitions
Authority: Cassandra readings table
Cache: yes/no; allowed staleness
Failure on one bucket: fail whole request or partial per contract
~~~

Only then decide indexes, bucket sizes, and API limits. You cannot tune an endpoint without knowing **partition size and access frequency distributions**.

### 4.2. Signals in the Java Application

Metrics and logs to collect:

| Metric / Attribute | Question Answered |
| --- | --- |
| `partition_keys_per_request` | How many partitions does one request touch? |
| `days_or_buckets_per_request` | How wide is the requested time window? |
| `rows_returned_per_partition` | How many rows does each partition contribute? |
| `partition_read_latency` p50/p95/p99 | Is one bucket driving tail latency? |
| `fanout_inflight_requests` | Are parallel queries causing overload? |
| `driver_request_timeout_total` | Are read timeouts climbing? |
| `driver_retry_count` | How often did the driver retry before app retries? |
| `api_deadline_exceeded_total` | How often do overall deadlines expire? |
| `request_payload_bytes` | Are few rows carrying huge payloads? |
| `partial_result_total` | Are incomplete results returned, and do clients know? |

Never use raw `tenantId`, `deviceId`, or partition keys as high-cardinality metric labels. Use correlation IDs in internal traces/logs under retention and security policies.

### 4.3. Selective CQL Tracing

In `cqlsh` in a test environment:

~~~text
TRACING ON;
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id='factory-a'
  AND device_id='pump-07'
  AND bucket_day='2026-11-29'
LIMIT 20;
TRACING OFF;
~~~

CQL tracing shows the coordinator, data lookup steps, and replica exchanges. Tracing carries overhead, however; **never enable it broadly on production traffic** just to "see if queries are fast or slow".

Cassandra queries have no universal `EXPLAIN` like MongoDB's `explain("executionStats")` across all CQL patterns. Combine **schemas, traces, driver metrics, and node metrics** to analyze scope and cost.

### 4.4. Node-Side Measurements

Depending on version and deployment, use tools/metrics such as:

- `nodetool tablestats`: table statistics, partition estimates, SSTables, read/write counts, and storage info.
- `nodetool tablehistograms`: latency, partition/cell size distributions per version capabilities.
- Cassandra/JMX/Prometheus metrics: read latency, SSTables-per-read, tombstones scanned, pending compactions, dropped messages, and threadpool backlogs.
- `system.size_estimates` or suitable partition metadata where supported: **estimates**, not exact per-partition byte lists.
- Slow query logging / sampled traces when configured and authorized.

Never claim "a table with 10 million rows will be slow to query" if those 10 million rows spread across many small partitions and the API reads one partition. Conversely, a 100,000-row table with **one massive partition** can still cause severe trouble.

### 4.5. Partition Risk Estimation Formula

For a write workload:

\[
\text{rows/partition} \approx
\text{events/second per entity}
\times \text{bucket seconds}
\div \text{number of shards}
\]

And:

\[
\text{logical payload bytes} \approx
\text{rows/partition} \times
\text{average row payload bytes}
\]

Suppose a device writes **1,000 events/second**, each roughly **300 bytes payload**:

| Design | Estimated Rows per Partition | Raw Payload (Excluding Overhead) |
| --- | ---: | ---: |
| One partition/day, unsharded | 86,400,000 | ~25.9 GB |
| One partition/hour, unsharded | 3,600,000 | ~1.08 GB |
| One partition/10 min, unsharded | 600,000 | ~180 MB |
| One partition/10 min, 8 shards | ~75,000 | ~22.5 MB |

These are **design-guidance estimates**, not exact on-disk sizes. Storage overhead, compression, tombstones, SSTable fragmentation, data types, and skew change real numbers. Meanwhile, 8 shards force a "50 latest events" query to **hit up to 8 partitions for the same bucket**, unless the exact target shard is known beforehand.

There is no single fixed optimal partition size across all Cassandra versions, hardware, and SLOs. Measure with realistic telemetry.

## 5. Access-Path Redesign Process (*Query-First Modeling*)

### 5.1. Step 1: Separate Read Paths

A telemetry system often has:

1. **Point lookup:** fetch one reading by `eventId`.
2. **Latest by device:** 50 latest readings of a device.
3. **Range by device:** all readings of a device over 15 minutes.
4. **Alerts by site:** devices in `site-2` with unhandled alerts.
5. **Daily aggregation:** count, min/max/avg temperature by site/day.
6. **Ad-hoc investigation:** search arbitrary fields across months.

One table rarely serves all six read paths well. Cassandra favors **query-driven tables**, accepting controlled data duplication and write amplification.

### 5.2. Step 2: Determine Key Scope

| Query | Candidate Partition Key | Clustering |
| --- | --- | --- |
| Read reading by event ID | `(tenant_id, event_id)` | None needed if single row |
| Latest/range for device by day | `(tenant_id, device_id, bucket_day)` | `observed_at DESC, event_id` |
| Alerts by site and status | `(tenant_id, site_id, status, bucket_day)` | `triggered_at DESC, alert_id` |
| Daily site aggregates | `(tenant_id, site_id, bucket_day)` | Metric/device ID per query |
| Multi-field ad-hoc search | Suitable index/search/analytics store | Do not force everything into a partition key |

A partition key with too many columns **is not automatically better**; it must consist solely of fields **always known** at query time. If the query lacks `bucket_day`, the app must be able to derive valid buckets from the requested time range.

### 5.3. Step 3: Put Access Limits into the API Contract

Example:

~~~text
maxLookbackDays = 7
maxPageSize = 100
maxDistinctDevices = 20
maxBucketsPerRequest = 8
maxConcurrentPartitionReads = 4 per request
requestDeadline = aligned with API latency budget
~~~

These numbers are **design examples**. For a service exporting a full year of data, instead of letting one HTTP request fan out across 365 days, provide an **asynchronous export job** with resumable checkpoints.

### 5.4. Step 4: Re-Measure on Skewed Datasets

Test datasets should include at least:

- Nearly idle devices.
- Normal devices emitting a few events/minute.
- "Hot" devices emitting hundreds or thousands of events/second.
- Large tenants orders of magnitude bigger than average tenants.
- Heavy tombstones/TTLs and late-arriving events.
- Replica lag or read timeouts in a distributed test environment.

Never seed 1,000 evenly distributed rows and declare the design ready when one tenant drives 80% of traffic.

## 6. Designing Time Buckets to Bound Partitions

### 6.1. A Daily Bucket

DDL:

~~~sql
CREATE TABLE readings_by_device_day (
    tenant_id text,
    device_id text,
    bucket_day date,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    quality text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Insert:

~~~sql
INSERT INTO readings_by_device_day (
    tenant_id, device_id, bucket_day,
    observed_at, event_id, temperature_c, quality
)
VALUES (
    'factory-a', 'pump-07', '2026-11-29',
    '2026-11-29T08:30:00Z',
    550e8400-e29b-41d4-a716-446655440000,
    41.7, 'OK'
);
~~~

One device–day maps to one partition. Thanks to `observed_at DESC`, the newest readings of the day sit at the head of clustering order; `event_id ASC` resolves tied timestamps.

### 6.2. Time-Range Query Within One Partition

~~~sql
SELECT observed_at, event_id, temperature_c, quality
FROM readings_by_device_day
WHERE tenant_id = 'factory-a'
  AND device_id = 'pump-07'
  AND bucket_day = '2026-11-29'
  AND observed_at >= '2026-11-29T08:00:00Z'
  AND observed_at < '2026-11-29T09:00:00Z'
LIMIT 100;
~~~

Predicates:

- Pinpoint one partition via `(tenant_id, device_id, bucket_day)`.
- Bound the clustering range inside that exact partition.
- Return at most 100 rows in clustering order.

Notice the **half-open interval** `[from, until)`. When splitting ranges across adjacent buckets, exclusive upper bounds prevent double-counting boundary events.

### 6.3. A One-Week Query Is a Bounded Bucket List

~~~text
from = 2026-11-23T00:00:00Z
to   = 2026-11-30T00:00:00Z

7 days: 2026-11-23 ... 2026-11-29
=> 7 partition keys for one device
~~~

The Java app computes day buckets from the time range, capped at e.g. 7 or 8 buckets. If a client requests 5 years, the API must not silently spawn 1,826 parallel queries.

### 6.4. Why Must Buckets Be Computed Consistently?

Given an event:

~~~text
observedAt = 2026-11-29T23:59:59.900Z
~~~

If writers compute dates in local time while readers compute in UTC, an event lands in an unexpected `bucket_day`. Rules:

- Standardize timestamps and buckets on **UTC** or one explicitly agreed business timezone.
- Derive buckets from **event time** or **ingest time** per contract; never mix both.
- On late-arriving events, writers must still target the event-time bucket (when using event-time bucketing).
- Whenever bucketing rules change, plan data migration or a time-bounded read fallback.

### 6.5. Daily Buckets Are Not Enough for Extreme Hot Devices

At 1,000 events/second, a daily bucket builds a massive partition. Switch to hourly or 10-minute buckets:

~~~text
partition key = (tenant_id, device_id, bucket_start_utc)
~~~

`bucket_start_utc` is a fixed boundary, e.g., `2026-11-29T08:20:00Z` for a 10-minute bucket. It is **part of the partition identity** and must never be calculated differently between Java producers and consumers.

Moving from daily to 10-minute buckets:

- Shrinks partitions and lowers hot-partition risk.
- **Increases** how many partitions a query spans for the same time window.
- Complicates cursors and migrations.

Do not pick the smallest bucket mechanically. Base it on **ingest rate, typical query span, partition size, and acceptable fan-out**.

### 6.6. Distinguish Data TTL from Retention Buckets

To retain readings for 90 days, use per-insert/update TTL per policy:

~~~sql
INSERT INTO readings_by_device_day (
    tenant_id, device_id, bucket_day,
    observed_at, event_id, temperature_c, quality
)
VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
~~~

A TTL anchored to **write time** can keep late events alive longer than intended if the app always sets 90 days at ingest. To expire relative to `observed_at`, calculate remaining TTL per policy and reject or handle overly old events to avoid invalid TTLs or retention leaks.

TTLs create expired cells/tombstones; frequent deletes/long scans inflate read amplification. For telemetry, pair suitable compaction strategies, retention, repair, and late-arriving data handling.

## 7. Designing Dedicated Read Tables Instead of Status Fan-Out

### 7.1. "Latest PAID Orders" Is a Different Query

Suppose Cassandra has:

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    created_at timestamp,
    total_amount_minor bigint,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

To list **the 20 latest PAID orders for a tenant**, querying:

~~~sql
SELECT *
FROM orders_by_id
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
ALLOW FILTERING;
~~~

is not equivalent to an efficient status/time index seek. Primary key `(tenant_id, order_id)` serves **ID lookups**, not status listings.

### 7.2. Query-Oriented Read Table

~~~sql
CREATE TABLE orders_by_tenant_status_month (
    tenant_id text,
    status text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    total_amount_minor bigint,
    version bigint,
    PRIMARY KEY (
        (tenant_id, status, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

Single-partition query:

~~~sql
SELECT created_at, order_id, total_amount_minor, version
FROM orders_by_tenant_status_month
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
  AND month_bucket = '2026-11'
LIMIT 20;
~~~

Since `month_bucket` derives from `created_at`, the app can **traverse backward by month** to gather the newest orders without fanning out across all months at once — e.g., read November, and only fetch October if fewer than 20 rows match.

### 7.3. Trade-Offs of Partitioning by Mutable Status

Order `status` is mutable. When an order transitions `NEW -> PAID`, its record must be **deleted from the `NEW` partition and inserted into the `PAID` partition**. Cassandra does not move rows across partition keys automatically; projections must be maintained carefully.

These two operations:

~~~text
DELETE from orders_by_tenant_status_month(status=NEW)
INSERT into orders_by_tenant_status_month(status=PAID)
~~~

can expose brief windows of **missing or duplicate** items in the read model, especially under retries or out-of-order events. A logged batch does not turn them into an isolated transaction across readers and partitions; never treat batches as a universal consistency cure.

Sounder design:

1. `orders_by_id` or the authoritative source guards status/version with conditional updates.
2. Emit `OrderStatusChanged(orderId, oldStatus, newStatus, version, operationId)`.
3. Consumers process events in version order to update read tables.
4. Use tombstones/generations or reconciliation so stale events cannot resurrect deleted rows.
5. Listing APIs document projection lag; critical decision paths read the authoritative source.

### 7.4. Split Queries Needing Different Keys

Access paths:

~~~text
order by ID          -> orders_by_id
order by customer    -> orders_by_customer_month
order by status/time -> orders_by_tenant_status_month
~~~

make sense as **three tables** in Cassandra. This is query-driven denormalization, not a design flaw. The trade-off is write amplification, multiple sync paths, and reconciliation needs.

Do not create a dedicated table for every minor filter permutation; analyze query frequency and cost to decide which tables earn their maintenance cost.

## 8. When One Bucket Is Still Too Hot: Controlled Sharding

### 8.1. Adding a Shard to the Partition Key

When a device produces 1,000 events/second and a 10-minute bucket is still oversized, a table can use:

~~~sql
CREATE TABLE readings_by_device_10m_shard (
    tenant_id text,
    device_id text,
    bucket_start timestamp,
    shard smallint,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_start, shard),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Writers compute a deterministic shard, e.g.:

~~~text
shard = floorMod(hash(eventId), 8)
~~~

This spreads a bucket's events across **8 logical partitions**. However, querying all events for a device in 10 minutes must query **up to 8 partitions** and merge by `(observed_at DESC, event_id ASC)`.

### 8.2. Sharded Table Trade-Offs

| Property | Fewer Shards | More Shards |
| --- | --- | --- |
| Partition size | Larger | Smaller |
| Hot partition risk | Higher | Can reduce |
| Partitions per query | Fewer | More |
| Fan-out/merge in Java | Smaller | Larger |
| Coordination overhead | Usually lower | Usually higher |
| Hot ingest scalability | Potentially constrained | Better if hashes distribute evenly |

Sharding by event ID distributes write load yet **does not give free global ordering**. For `latest 20`, any shard could contribute multiple rows or zero rows; the app must merge via bounded reads and handle cursors carefully.

### 8.3. Never Make Shard Count an Arbitrary Input

Schemas/protocols must pin active shard counts, hash functions, seeds, and versioning rules:

~~~text
shardAlgorithmVersion=1
shardCount=8
sourceOfHash=eventId
~~~

If producers write 8 shards while readers read 16, half the shard IDs yield misses or old writes fall outside expected buckets. Changing shard counts requires **versioned bucket mappings** or dual-read migrations, never changing a constant and expecting old data to rebalance itself.

### 8.4. Alternative Strategy: Tiering Hot and Cold Paths

Options include:

- Smaller buckets for ultra-hot devices and larger buckets for normal devices, with explicit **metadata mapping** for readers.
- Short hot windows in Redis (bounded Sorted Sets/Streams) and long-term history in Cassandra — two read models with distinct freshness contracts.
- An ingest layer writing an event log and materializing Cassandra views per traffic tier.
- Analytics/search stores for tenant-wide aggregations or ad-hoc filtering.

Every option adds complexity. Do not "optimize for hot keys" by forcing 1,000 shards onto every device, forcing sparse devices to probe hundreds of empty partitions.

## 9. `LIMIT`, Driver Fetch Size, and Paging State: Three Distinct Concepts

### 9.1. `LIMIT` Caps Rows Returned by a Query

~~~sql
SELECT observed_at, event_id, temperature_c
FROM readings_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
LIMIT 100;
~~~

It applies to CQL results **after locating/reading**, without reducing partitions visited if the predicate lacks partition keys. `LIMIT 100` on a keyed query bounds response size; on a wide scan it does not guarantee bounded server work.

### 9.2. Fetch Size Is the Driver's Transport Page Size

In Java Driver 4:

~~~java
BoundStatement bound = prepared.bind(
        "factory-a", "pump-07",
        java.time.LocalDate.parse("2026-11-29"))
        .setPageSize(50);
~~~

`setPageSize(50)` hints to the driver/Cassandra the result page size **per fetch**, never replacing `LIMIT` or capping partitions visited. Iterating through the full `ResultSet` lets the driver **auto-fetch subsequent pages**.

Never call `.all()` on an unbounded query claiming `setPageSize(50)` made it "memory-safe". `.all()` still pulls **every result into RAM**, just over multiple round trips.

### 9.3. Paging State Resumes the Same Query

The driver provides paging state to continue reading multi-row queries. This state binds to **the statement, protocol/driver, and server state**, not a free offset number allowing arbitrary filter edits.

When exposing paging state in an API cursor:

- **Never trust/deserialize unvalidated** user-provided tokens.
- Bind tokens to tenant, query signature, page size, version/schema, and expiration.
- Sign or store server-side; never leak sensitive internals in plaintext.
- Never apply one query/partition's paging state to another query/partition.
- Tokens can invalidate across version upgrades or query changes; define a clear fallback.

For **multiple partitions** queried independently, a single Cassandra paging state **cannot represent the merged cursor** across all partitions.

### 9.4. Example Cursor Traversing Time Buckets

For `readings_by_device_day` sorted newest first:

~~~text
Cursor:
  bucketDay        = 2026-11-29
  pageStateForDay  = opaque bytes or suitable position
  lastReturnedKey  = (observedAt,eventId) if seeking
  filterFingerprint= hash(canonical query)
  formatVersion    = 1
  expiresAt        = server-defined
~~~

With a paging-state cursor, the app finishes day 29 and advances to day 28. To return an **accurate `hasMore`** when trailing buckets might be empty, either probe a sentinel from the next bucket or document `nextCursor` as "more range to scan" rather than guaranteeing items exist.

With custom keyset pagination, predicates must match `(observed_at DESC, event_id ASC)` ordering. Cassandra CQL **does not support arbitrary ORs across clustering columns and mixed sort directions** like MongoDB. Never copy MongoDB `$or` formulas to CQL without verifying support. Driver paging state for a single partition or a single dedicated sort key is often less error-prone.

### 9.5. Paging Does Not Freeze Data

Cassandra paging state **does not automatically create an immutable snapshot** across HTTP requests or partitions. New events, TTL expirations, deletions, or replica lag can alter results across pages.

Distinguish:

- **Sequential traversal by partition and clustering order:** fits historical feeds.
- **Extracting an exact point-in-time report at T:** may require closed windows/snapshots/event logs or dedicated jobs.
- **Exact sums without omissions/duplicates:** never rely on paging a mutating dataset as an exactly-once sum.

## 10. Java Driver 4: Bounded Single-Partition Queries

### 10.1. Defining DTO and Parameters

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

record Reading(
        Instant observedAt,
        UUID eventId,
        double temperatureC) {}

record DeviceQuery(
        String tenantId,
        String deviceId,
        LocalDate bucketDay,
        Instant fromInclusive,
        Instant untilExclusive,
        int maxRows) {

    DeviceQuery {
        if (tenantId == null || tenantId.isBlank()
                || deviceId == null || deviceId.isBlank()) {
            throw new IllegalArgumentException("Tenant/device required");
        }
        if (bucketDay == null
                || fromInclusive == null
                || untilExclusive == null
                || !fromInclusive.isBefore(untilExclusive)) {
            throw new IllegalArgumentException("Invalid time range");
        }
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException("maxRows must be 1..100");
        }
    }
}
~~~

`tenantId` must come from a trusted security context, never freely from multi-tenant clients. `bucketDay` must be derived and verified against `[fromInclusive, untilExclusive)`; accepting unvalidated bucket input lets callers query outside the authorized time window.

### 10.2. Prepared Statement and Bounded Paging

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

final class CassandraReadingQueries {
    private final CqlSession session;
    private final PreparedStatement byDeviceDay;

    CassandraReadingQueries(CqlSession session) {
        this.session = session;
        this.byDeviceDay = session.prepare("""
            SELECT observed_at, event_id, temperature_c
            FROM readings_by_device_day
            WHERE tenant_id = ?
              AND device_id = ?
              AND bucket_day = ?
              AND observed_at >= ?
              AND observed_at < ?
            LIMIT ?
            """);
    }

    List<Reading> readOneBucket(DeviceQuery query) {
        BoundStatement statement = byDeviceDay.bind(
                query.tenantId(),
                query.deviceId(),
                query.bucketDay(),
                query.fromInclusive(),
                query.untilExclusive(),
                query.maxRows())
                .setPageSize(Math.min(query.maxRows(), 50))
                .setConsistencyLevel(
                        DefaultConsistencyLevel.LOCAL_QUORUM)
                .setTimeout(Duration.ofSeconds(2))
                .setIdempotent(true);

        ResultSet result = session.execute(statement);
        List<Reading> items = new ArrayList<>();

        for (Row row : result) {
            // LIMIT bounds total rows returned by the query.
            items.add(new Reading(
                    row.getInstant("observed_at"),
                    row.getUuid("event_id"),
                    row.getDouble("temperature_c")));
        }
        return List.copyOf(items);
    }
}
~~~

**Assumptions and notes:**

- Schema matches Section 2: `tenant_id`/`device_id` are `text`, `bucket_day` is CQL `date`, `observed_at` is CQL `timestamp`, `event_id` is `uuid`.
- In Java Driver 4, `LocalDate` and `Instant` bind natively via codecs without turning timestamps into strings.
- `LOCAL_QUORUM` fits only when datacenter topology/replication supports it; choose consistency from read needs rather than blindly.
- `setIdempotent(true)` fits side-effect-free `SELECT`s, yet driver retries still require deadlines and bounded retry policies.
- `LIMIT maxRows` caps iterator reads at 100 rows; fetch size 50 splits responses into smaller chunks.
- Code never catches `Exception` to return an empty list on Cassandra timeouts. A failed query must never be reported as "no readings".

### 10.3. Why Never Call Unbounded `.all()`?

~~~java
// Anti-pattern when statement lacks explicit LIMIT/range:
var allRows = session.execute(unboundedStatement).all();
~~~

The driver can pull many pages into Java heap, causing GC pressure, memory spikes, and tail latency. `setPageSize(50)` caps only each individual fetch, not total rows or partitions read.

Sound designs combine **known partition bounds**, **clustering ranges**, **overall limits**, **page sizes**, and **deadlines**. For exporting millions of records, use a backpressure-aware streaming/checkpoint job instead of an unbounded `List`-returning request.

## 11. Java Driver 4: Async Page Reading and Backpressure Control

### 11.1. `AsyncResultSet` and Current Page

Java Driver 4 provides `AsyncResultSet` to read pages without blocking a thread on I/O:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class AsyncBucketReader {
    private final CqlSession session;

    AsyncBucketReader(CqlSession session) {
        this.session = session;
    }

    CompletionStage<List<Reading>> read(
            BoundStatement statement,
            int maxRows) {
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException("maxRows must be 1..100");
        }
        return collect(
                session.executeAsync(statement),
                new ArrayList<>(), maxRows);
    }

    private CompletionStage<List<Reading>> collect(
            CompletionStage<AsyncResultSet> stage,
            List<Reading> output,
            int maxRows) {

        return stage.thenCompose(page -> {
            for (Row row : page.currentPage()) {
                if (output.size() == maxRows) {
                    break;
                }
                output.add(new Reading(
                        row.getInstant("observed_at"),
                        row.getUuid("event_id"),
                        row.getDouble("temperature_c")));
            }

            if (output.size() == maxRows
                    || !page.hasMorePages()) {
                return CompletableFuture.completedFuture(
                        List.copyOf(output));
            }
            return collect(
                    page.fetchNextPage(), output, maxRows);
        });
    }
}
~~~

This focuses on **page-by-page reads for an already validly bounded statement**. `maxRows` is a Java-side cap; the statement itself still needs proper **partition keys, ranges, and `LIMIT`** so the server avoids wasted work.

Async result callbacks may run on driver I/O threads. Never put heavy CPU work, sleeps, blocking HTTP calls, or synchronous DB queries inside callbacks; offload heavy work to a bounded executor.

### 11.2. Backpressure Is More Than Just Async APIs

`executeAsync` **does not stop** one request from firing 10,000 queries to Cassandra simultaneously. Spawning many futures and calling `CompletableFuture.allOf` only gathers results; it does not enforce in-flight limits.

You need:

- Hard caps on partitions/buckets per request.
- Global/per-request semaphores or executor/reactive concurrency limits.
- Bounded queues and overload rejection.
- Overall request deadlines and per-query timeouts.
- Explicit partial-failure policies per API contract.
- Real monitoring of in-flight queries, retries, and tail latency.

### 11.3. Cap Fan-Out at Planning Time

~~~java
import java.time.LocalDate;
import java.util.List;

final class BucketPolicy {
    private static final int MAX_BUCKETS = 8;

    static void validateBuckets(List<LocalDate> days) {
        if (days == null || days.isEmpty()
                || days.size() > MAX_BUCKETS) {
            throw new IllegalArgumentException(
                    "Time range requires too many partitions");
        }
        if (days.stream().distinct().count() != days.size()) {
            throw new IllegalArgumentException(
                    "Duplicate day buckets");
        }
    }
}
~~~

Key takeaway: **reject overly wide queries before launching any futures**. `MAX_BUCKETS=8` is illustrative; if an API supports 100 devices × 8 days, the true upper bound is **800 partitions**, not 8. Multiply **all fan-out dimensions**.

### 11.4. Total Work Caps Must Span All Dimensions

~~~text
maxDevicesPerRequest = 20
maxBucketsPerDevice  = 8
maxShardsPerBucket   = 4

Upper bound logical partitions:
  20 × 8 × 4 = 640
~~~

640 partitions may still be excessive for latency-sensitive APIs even when each partition reads 10 rows. Combine:

- Tighter bounds on request degrees of freedom.
- Splitting requests into smaller batches.
- Aggregate endpoints or alternate read models.
- Background exports for wide spans.

**Never divide total `LIMIT` by 640 assuming Cassandra only performs 20 units of work.** Every partition incurs latency, coordinator/replica work, and at least one query step.

## 12. Controlled Fan-Out and Merging Results

### 12.1. Two Distinct Strategies

**Strategy A — sequential across buckets**: fits **non-overlapping** time buckets sorted newest first. Read the newest bucket, and only query the prior bucket if more items are needed; no k-way merge is required because every timestamp on day 29 is newer than day 28.

~~~text
Page size 20:
  day 29 -> 12 readings
  day 28 -> 8 readings
  stop
~~~

Cost is bounded by the buckets needed to fill the page. When recent data is dense, one bucket suffices. When sparse, more buckets are visited — hence `maxBucketsPerRequest` remains mandatory.

**Strategy B — parallel then merge**: needed when each bucket has multiple shards and timestamps interleave across shards. Query at most K shards, each returning items in local sort order, then merge top N via a priority queue.

~~~text
shard 0: 10:00 09:58 09:51
shard 1: 09:59 09:55 09:53
shard 2: 10:01 09:56 09:50

merge DESC:
  10:01, 10:00, 09:59, 09:58, ...
~~~

**Never** concatenate results in future-completion order, as faster-responding partitions do not necessarily hold newer events.

### 12.2. Java Sort Order Must Match Cassandra

For our table:

~~~sql
WITH CLUSTERING ORDER BY (observed_at DESC, event_id ASC)
~~~

Java can sort with:

~~~java
import java.util.Comparator;

Comparator<Reading> newestFirst =
        Comparator.comparing(
                Reading::observedAt, Comparator.reverseOrder())
        .thenComparing(
                Reading::eventId);
~~~

For UUIDs, note that Java's `UUID.compareTo` compares signed longs in Java representation; CQL ordering for `uuid`/`timeuuid` bytes has specific encoding rules, so **test tie-breakers with real data** before claiming identical order in every case. When strict cursor ordering is critical, choose IDs/encodings with uniform ordering or a comparator verified against CQL types.

Never assume row lists from 10 shards can simply be concatenated into a global order.

### 12.3. Top-N Can Bound Rows Read per Shard

If you need **the 20 newest results** across K shards sharing the same sort order, a simple bound is fetching **at most the top 20 items from each shard**, then selecting the global top 20. Because no shard can contribute more than 20 items to the global top 20, you never need the entire history for page 1.

Still:

- Total fetched items can reach `K × 20`.
- For subsequent pages, maintain **per-shard cursors** and track items fetched yet not emitted.
- Concurrent mutations can make snapshots inconsistent across shards.
- A timed-out shard must never be silently dropped from the merge while returning a "complete" list if the API promises completeness.

### 12.4. Multi-Shard Merged Cursor Problem

Suppose each shard fetches 20 rows yet only some are emitted to the client. Recording the **last fetched position** per shard in the cursor causes fetched-but-unconsumed rows to be **skipped** on the next page.

Correct designs use one of:

1. Store each shard's **consumed position** in the cursor, not its fetched position.
2. Cache **unemitted buffers** in a server-side cursor state with TTL.
3. Use composite seek keys queried cleanly via CQL on each shard.
4. Reduce merge needs by traversing sequential buckets or building an ordered read table.

Never use one single driver paging state to represent 8 partitions. Each statement has its own cursor/position, and the API must bind them to the same filter/sort contract.

### 12.5. Partial Failures Must Be Surfaced Explicitly

~~~text
Bucket day 29: succeeded, 8 items
Bucket day 28: timeout
Bucket day 27: succeeded, 12 items
~~~

If the client receives 20 items with no warning, it assumes those are **the 20 latest readings**, even though day 28 may hold newer readings than day 27.

Depending on API contract, choose:

- **Fail closed**: return a dependency timeout error; never claim a complete list.
- **Partial result**: only when contractually allowed, return `partial=true`, safe failed-bucket info, and retry/resume support.
- **Async export**: resume the job later with separate status reporting.

Never return 404 or an empty page simply because one partition timed out.

## 13. Tuning Consistency, Speculative Execution, and Retries

### 13.1. Raising Consistency Level Does Not Reduce Fan-Out

`LOCAL_QUORUM` provides proper replica overlap for reads/writes inside a DC when designed well. Yet:

~~~text
1 partition at LOCAL_QUORUM   -> keyed read, multiple replicas may reply
640 partitions at LOCAL_QUORUM -> 640 logical reads, each doing replica work
~~~

Switching `ONE` to `LOCAL_QUORUM` changes freshness and replica quorum counts; **it does not turn 640 partitions into one**.

For sensitive or strongly guaranteed data, consistency is a business decision; never drop to `ONE` just to mask latency from a bad data model.

### 13.2. Retry Storms Risk Under Large Fan-Out

An API hitting 100 partitions where each has a 1% transient timeout probability triggers frequent retries. The driver has retry policies; adding outer app retries without a budget multiplies request volume.

Requirements:

- Track how many attempts the driver retried and under what conditions.
- Enforce an overall deadline; never let a 2-second request spawn hundreds of retries after the caller abandoned it.
- Use backoff and jitter where appropriate.
- Enforce global/per-key concurrency caps to protect the cluster.
- Add circuit breakers when dependencies degrade.
- Mark read-only queries idempotent when accurate; treat writes/counters/LWTs carefully.

### 13.3. Use Speculative Execution Only When Cost Is Understood

The driver supports **speculative execution** for eligible idempotent requests, sending an extra attempt when the first runs slowly. On well-tuned single-partition queries with occasional tail spikes, it can be evaluated with telemetry.

Across a 200-partition fan-out, however, speculation can double load right when the cluster slows down. Never enable broad speculation expecting it to fix multi-partition scans.

### 13.4. Read Timeouts vs. Write Timeouts Differ

For reads:

~~~text
Timeout -> no read result obtained.
Never infer the row does not exist.
~~~

For writes/updates:

~~~text
Timeout after send -> may have applied on some replicas.
Never blindly retry if the operation is non-idempotent.
~~~

Migration and read-model updates in the next section need operation IDs and versions so timeouts neither duplicate nor drop events.

## 14. Tombstones, TTLs, and Single-Partition Scans

### 14.1. Even the Right Partition Can Still Read Very Slowly

Suppose `pump-07`'s partition had many readings deleted or expired via TTL:

~~~text
10:00  live
09:59  tombstone
09:58  tombstone
...
00:01  tombstone
00:00  live
~~~

A `LIMIT 20` query may scan past huge numbers of tombstones before collecting 20 live rows. **Partition read amplification** can be severe even on a single logical partition.

### 14.2. Causes of Heavy Tombstones

- Very short TTLs applied to millions of readings.
- Updating/deleting many columns or rows in a large partition.
- Late writes arriving after tombstones were written.
- Partitions/buckets misaligned with retention windows.
- Repairs/compactions lagging behind schedule.
- Queries scanning broad expired ranges instead of tight clustering intervals.

Evaluate compaction strategies, retention windows, `gc_grace_seconds`/repairs, delete patterns, query SLAs, and Cassandra version. Never treat setting `gc_grace_seconds=0` as a universal optimization, as it undermines deletion safety under lagging replicas or restores.

### 14.3. Dropping/Expiring by Bucket Beats Deleting Individual Rows

For time-bounded telemetry, **daily/hourly buckets** paired with sensible TTLs contain old data regions. Time-series workloads often pair well with `TimeWindowCompactionStrategy (TWCS)` and matching TTL/bucket policies.

Yet TWCS cannot fix:

- Queries missing partition keys.
- Oversized or hot buckets.
- Late-arriving/backfilled events crossing time windows.
- Models permitting unbounded tenant/time queries.

Coordinate **schema + queries + TTL + compaction**, rather than flipping a compaction setting alone.

## 15. SAI / Secondary Indexes: When to Use and When Not To

### 15.1. Cassandra Has Indexes, Yet They Are Not "Free"

Modern releases include indexing mechanisms like **Storage-Attached Indexing (SAI)** on supported Cassandra versions/distributions; exact mechanics, scope, and query capabilities depend on your release. Legacy secondary index forms also exist with distinct trade-offs.

Example requirement:

~~~text
Find all device_state rows with status = 'DISABLED'
~~~

A suitable index can avoid full-table scans in specific cases, provided you evaluate:

- Selectivity of `status`: `ACTIVE` at 99% behaves very differently from `FAILED` at 0.1%.
- Are tenant/site filters included, and how big is the result set?
- Does the query require global sorting/ranges or aggregations?
- Index maintenance, write amplification, compaction, and disk footprint.
- How many nodes/partitions data spans.
- Practical paging, `LIMIT`, and consistency behavior of indexed queries.

### 15.2. When a Query-Specific Table Beats an Index

If a dashboard queries `top 20 alerts by site` every second, a read table:

~~~sql
CREATE TABLE alerts_by_site_day (
    tenant_id text,
    site_id text,
    bucket_day date,
    triggered_at timestamp,
    alert_id uuid,
    severity text,
    device_id text,
    PRIMARY KEY (
        (tenant_id, site_id, bucket_day),
        triggered_at,
        alert_id
    )
) WITH CLUSTERING ORDER BY (
    triggered_at DESC,
    alert_id ASC
);
~~~

reads `(tenant, site, day)` directly and returns top N in clustering order. If alert status is mutable and the query wants "open alerts only", use a status-specific projection/materialized mechanism with clear synchronization/versioning.

SAI suits selective, flexible filter queries, whereas query-specific tables suit **stable, high-throughput access patterns with strict sorting/limits**. Decide via benchmarks.

### 15.3. Never Confuse Token Scans with Secondary Indexes

Reading token ranges:

~~~text
Scan all partitions in token interval A..B
~~~

is a **batch-job** distribution pattern, not searching by business fields. Large clusters can scan checkpointed token ranges for exports/ETL, never inside low-p95 interactive top-20 HTTP endpoints.

## 16. Migrating from Legacy Designs to New Read Models

### 16.1. You Cannot Alter Primary Keys In Place

Cassandra's primary key defines storage layout; you cannot simply run:

~~~sql
ALTER TABLE readings SET PRIMARY KEY (...);
~~~

to re-partition existing rows. Migrations typically require **a new table** and a copy/backfill pipeline.

### 16.2. Controlled Migration Process

1. **Define target query patterns, SLAs, and schema** from real workloads.
2. **Create target table** (e.g. `readings_by_device_day_v2`) with sound partition keys/buckets/shards.
3. **Update write path** to feed new events to the target; preferably emit from an authoritative source/idempotent stream rather than two unsynced writes.
4. **Checkpoint-based backfill** across small token/time/tenant slices with bounded concurrency.
5. **Ensure late events** land in the right target buckets rather than being missed once backfill passes that timestamp.
6. **Compare data and metrics** across sampled tenants: grounded row counts, checksums, latest events, latency.
7. **Controlled dual-read/shadow-read**, without running full comparisons on every live request.
8. **Shift read traffic gradually** while monitoring latency, timeouts, omissions, and duplicates.
9. **Keep a rollback path** to the old read path for a defined window.
10. **Retire legacy table** only after verifying retention, backups, and zero remaining dependents.

### 16.3. Avoid Duplicates on Replay

When event identity is `(tenant,device,bucket_day,observed_at,event_id)`, replaying the same event with identical key and payload can be safe in many cases. Generating a fresh random ID per retry, however, creates **duplicate rows**.

Requirements:

- Stable event IDs supplied by the source.
- Timestamp/write-ordering rules preventing stale events from overwriting newer states.
- Operation IDs/versions when updating mutable projections.
- Deduplication/reconciliation for duplicate or out-of-order deliveries.
- Processed delete/tombstone tracking so old events never resurrect deleted rows.

### 16.4. Dual-Writes Are Not Transactional

~~~text
INSERT old_table   -> OK
INSERT new_table   -> TIMEOUT
~~~

A timeout on the new table **does not prove the insert failed**. Two Cassandra tables, a Redis cache, and a MongoDB source never commit/rollback together automatically.

For reliability, use event logs/outboxes, idempotent retries, checkpoints, reconciliation, and tracked migration state. Single-partition Cassandra batches have narrow semantics that **never change** isolation limits across partitions or stores.

## 17. Testing Partitioned Queries and Performance

### 17.1. Functional Test Matrix

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Query one device–day | Full partition key + range | Accurate rows and ordering |
| Missing `bucket_day` | Invalid schema query | Rejected or flagged; never disguised as cheap |
| 3-day window | Query 3 matching partitions | Reads nothing outside computed range |
| 365-day window | API max 7 days | Rejected before issuing queries |
| Two events sharing timestamp | Distinct `event_id`s | No overwrite; deterministic order |
| Events on UTC boundary | `23:59:59` and `00:00:00` | Correct buckets, no double-count on half-open range |
| 20 devices × 8 buckets | Planner | Computes exactly 160 logical partitions and enforces limits |
| 8 shards with top N | Merge | Matches reference sort order on static dataset |
| Mid-bucket cursor | Paging state/seek | No skips/duplicates from sentinels or prefetches |
| One shard times out | k-way merge query | Never reports fake complete result |
| Tombstone-heavy partition | Retention test | Latency/read amplification monitored |
| Late event | Writer buckets by event time | Event lands in proper bucket |
| Retry insert with same event ID | Idempotent write path | No duplicate row created |
| Different tenant | Query/adapter | Never leaks events outside authorized tenant |

### 17.2. Minimal Benchmark Profiles

Define distinct profiles:

~~~text
Profile A:
  cold device: 1 event / 10 min
  30-day retention

Profile B:
  average device: 1 event / sec
  90-day retention

Profile C:
  hot device: 1,000 events / sec
  7-day hot retention

Profile D:
  tenant with many devices, Zipf/skewed distribution
~~~

Measure designs:

| Design | Metrics |
| --- | --- |
| One partition/device | Size and hot-partition pressure |
| Partition/device/day | Day visits and size per partition |
| Partition/device/10min | Increased fan-out vs. smaller partitions |
| Partition/device/10min/shard | Tail latency, merge cost, hot slots |
| Read table by site/status | Query cost and write amplification |

Run benchmarks only in authorized environments with representative data, never impacting production clusters. Use deterministic seeds and fixed deadlines for fair comparisons.

### 17.3. Targeted Java Unit Tests

A pure Java test checking query planning:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

class BucketPolicyTest {
    @Test
    void rejectTooWideRangeBeforeAnyDatabaseCall() {
        List<LocalDate> requested = List.of(
                LocalDate.parse("2026-11-21"),
                LocalDate.parse("2026-11-22"),
                LocalDate.parse("2026-11-23"),
                LocalDate.parse("2026-11-24"),
                LocalDate.parse("2026-11-25"),
                LocalDate.parse("2026-11-26"),
                LocalDate.parse("2026-11-27"),
                LocalDate.parse("2026-11-28"),
                LocalDate.parse("2026-11-29"));

        assertThrows(
                IllegalArgumentException.class,
                () -> BucketPolicy.validateBuckets(requested));
    }

    @Test
    void allowBoundedBucketList() {
        assertDoesNotThrow(() -> BucketPolicy.validateBuckets(
                List.of(
                    LocalDate.parse("2026-11-29"),
                    LocalDate.parse("2026-11-28"))));
    }
}
~~~

This unit-tests the **hard cap**, not Cassandra routing optimality. Integration tests must execute prepared CQL against real Cassandra, verifying partition-key validity, paging results, CL, latency, and driver errors.

### 17.4. Fault Injection Tests

In a multi-replica test environment:

- Slow or offline replica while reading a bucket.
- One partition timing out mid k-way merge.
- Throttling/overload when Java fans out many requests.
- Failover while paging state is in use.
- Timestamp/bucket transitions and late events during an active migration.
- Tombstones from TTL/deletes alongside read repair/compaction.

Assert **semantic outcomes**: a missing bucket must tell the API the result is incomplete, rather than asserting only exception class names.

### 17.5. Never Use Mocks as Performance Proof

Mocks prove Java built 3 `BoundStatement`s, yet cannot measure token-aware routing, SSTables, tombstone scans, partition sizes, or network fan-out. Verify latency assumptions against realistic data distributions on a topology-matched Cassandra cluster.

## 18. Case-Study Exercise: Multi-Tenant Telemetry API

A system has 300 factories, 500,000 devices, and two traffic tiers:

- 95% emit one reading/minute.
- 5% emit 500 readings/second when active.

Users want:

1. View **the 30 latest readings** of one device.
2. Search readings across **a 2-hour window** of one device.
3. View **the 20 latest alerts** of one site.
4. Export 90 days of data for 100 devices.
5. Find all readings with `temperature_c > 80` across an entire tenant.

Initially only one table exists:

~~~sql
CREATE TABLE telemetry_bad (
    tenant_id text,
    device_id text,
    observed_at timestamp,
    event_id uuid,
    temperature_c double,
    PRIMARY KEY (
        (tenant_id, device_id),
        observed_at,
        event_id
    )
);
~~~

### 18.1. Tasks

1. Identify the partition key and clustering key of `telemetry_bad`.
2. Estimate the risk when 5% of devices emit 500 readings/second into an unbucketed partition.
3. Design at least two tables/read models serving requirements (1), (2), and (3).
4. Propose time buckets and/or shards, detailing partition-size vs. fan-out trade-offs.
5. Design how to handle requirement (4) without blocking an HTTP request or launching hundreds of thousands of futures.
6. Explain why requirement (5) is not solved by `ALLOW FILTERING LIMIT 20`.
7. Choose Java Driver 4 APIs for bounded page reads and distinguish `LIMIT` from `setPageSize`.
8. When one shard times out, may the API return a "complete 30 latest readings"?
9. When events arrive late or alert statuses change, how are read models updated?
10. Name at least 5 metrics to measure before claiming the new model is better.

### 18.2. Solution Guidance and Trade-Offs

**Q1:** partition `(tenant_id, device_id)`; clustering `(observed_at, event_id)` ascending by default if not overridden. It supports device lookups yet partitions **have no time bound**.

**Q2:** 500 events/sec × 86,400 sec = 43.2 million events/day for one hot device. Without bucketing, the partition grows across days/months; hot reads/writes hammer one partition.

**Q3:** use `readings_by_device_day` or `readings_by_device_10m_shard` for (1)/(2), and `alerts_by_site_day` for (3). If "latest" alerts involve mutable status, design explicit projection/status handling.

**Q4:** normal devices can use daily buckets; hot devices should consider 10-minute or smaller buckets plus a few shards, **guided by measurements**. If bucketing varies dynamically by device tier, maintain versioned metadata mappings so readers find the right partitions.

**Q5:** move to an async export job scanning token/bucket ranges in small batches with checkpoints and throttling, writing output to a secured download location. Never hold an HTTP `GET` connection open until all data is read.

**Q6:** `temperature_c` is a regular column and tenant-wide queries do not pinpoint partition keys; filtering can scan massive data. Consider SAI/search/analytics, a threshold-event index, or a dedicated read table if frequency justifies it.

**Q7:** prepared `SELECT ... WHERE full partition key ... LIMIT ?`, `.setPageSize(...)`, `AsyncResultSet`, and `.fetchNextPage()` to bound memory and paginate cleanly. `setPageSize` does not cap total rows.

**Q8:** no — the failed shard could contain newer events than all surviving shards combined. Fail or return `partial` per contract; never claim all 30 items are complete.

**Q9:** use event IDs/versions and an outbox/CDC or deduplicating pipeline routing to the event-time bucket; for mutable status, consumers use tombstones/generations/reconciliation to stop stale resurrections.

**Q10:** measure partition sizes, partitions/request, p95/p99, SSTables-per-read, tombstones scanned, driver timeouts, retry attempts, CPU/disk/compaction, cross-node load, rows fetched vs. returned, merge overhead, and write amplification.

### 18.3. Extension Questions

A team wants to increase hot-device shards from 4 to 16 mid-day. What happens if writers switch to 16 shards while readers stay on 4? Propose versioned shard configs, dual-read migration windows, and reconciliation so zero events are lost.

Another team uses one partition's paging state as `nextCursor` for a 16-shard merged result. Prove with an example of **prefetched-but-not-emitted rows** how that cursor drops events; then propose per-shard cursors or server-side buffered cursors.

## 19. Pre-Release Checklist for Java/Cassandra Query Paths

1. **Clear query pattern** covering tenant, partition keys, ranges, sort, limit, and SLO.
2. **Every CQL read knows its exact partition key**, or index/scatter-gather cost has been evaluated.
3. **No `ALLOW FILTERING` by default** on latency-sensitive APIs.
4. **Never treat `LIMIT` as a bound on partition visits.**
5. **Never treat driver `setPageSize` as a total row cap.**
6. **Monitor partition size and hot partitions**, not only total table row counts.
7. **Size buckets from real ingest rates**, testing extreme tenants/devices.
8. **Align bucket time calculation** between writers and readers, with late-event rules.
9. **Enforce hard caps on every fan-out dimension**: `devices × days × shards`.
10. **Bound concurrency and overall request deadlines**; never spawn unbounded futures.
11. **Merge shards by true sort keys**, never future-completion order.
12. **Multi-partition cursors never rely on a single paging state**; account for prefetched rows.
13. **APIs disclose freshness and partial-result semantics**, never hiding timeouts as empty pages.
14. **Set consistency levels from business requirements**, never lowering CL to hide bad queries.
15. **Know what driver retries/speculative execution do** and enforce a retry budget.
16. **Check tombstones/TTLs/compaction** on frequently read partitions.
17. **If using SAI/secondary indexes**, verify version support, selectivity, and benchmarks.
18. **Mutable-state read models enforce versioning/tombstones/reconciliation**.
19. **Migrations use new tables, checkpointed backfills, and rollbackable cutovers** — never alter primary keys in place.
20. **Tenant authorization governs query construction**, never trusting cursors or raw input.
21. **Test against real Cassandra with skewed distributions**, never using mocks as performance proof.
22. **Monitor p95/p99, partition counts, scans/tombstones, memory, retries, and compaction**.
23. **Separate bulk exports/ad-hoc analytics from interactive endpoints** when partition costs are high.

## Conclusion

In Cassandra, a good query is not merely one that "returns few rows" — it must **target few partitions, keep partitions sensibly sized, and scan bounded clustering ranges**. Warning signs like missing partition keys, excessive buckets/shards, `ALLOW FILTERING`, hot partitions, tombstone-heavy reads, or `LIMIT` masking large scans signal that **the data access design** needs revision, not just Java timeouts. Start from query patterns, build query-oriented tables, size time buckets/shards from workload metrics, cap fan-out, and read with prepared statements and bounded paging. For multi-partition results, handle global ordering, cursors, and partial failures accurately; for mutable projections, enforce versions and reconciliation. Only when **schema, Java Driver, consistency policies, testing, and operational metrics** align can an API scale without turning every page view into a cluster-wide scan.
