# Alerting on Broad Queries, Tombstones, and Large Partitions

In a **Spring Data Cassandra** application, an endpoint may still return the right data while latency steadily climbs as data accumulates. The cause does not necessarily reside in Java or connections: queries may be reading too many partitions, scanning through thousands of **tombstones**, or hitting an **oversized partition**. As load grows, these issues lead to timeouts, retries, rising CPU/disk/compaction pressure, and knock-on effects on other queries in Apache Cassandra.

This lesson belongs to the **Observability and Operations** section of the Spring Data Cassandra module. Its goal is to establish actionable monitoring and alerting signals, pinpoint problematic queries, and refine query-driven data modeling. It applies across **entity mapping, repositories, `CassandraTemplate`, and CQL**, while connecting to **partition keys, consistency, paging**, and the performance boundaries of a distributed database.

## 1. Three Signals to Distinguish

| Signal | Nature | Common consequences |
| --- | --- | --- |
| **Broad query** (*wide/broad query*) | Query touches many partitions, scans many rows, or reads a larger slice than business needs require | Latency grows with data volume; read amplification, high network/disk load |
| **High tombstones** | Deleted or TTL-expired rows/cells/ranges that must be read and reconciled while returning live data | A query returning a few rows still scans many deletion markers; may hit warning/failure thresholds |
| **Large partition** | A partition key holds too much data, or becomes a hotspot due to concentrated traffic | Slow reads/updates/deletes, difficult compaction, high memory consumption, and node load skew |

These three phenomena can occur together, yet **they are not synonymous**:

- A large partition can still be read quickly if the query fetches a small slice by clustering key and dead data is minimal.
- A moderately sized partition can still read slowly if the target slice contains many tombstones.
- A query lacking a partition key predicate can hit very many small partitions; bounding individual partition size will not fix an overly broad read on its own.

A sound monitoring setup observes both **user impact** (latency, timeouts, errors) and **causal signals** (tombstones scanned, partition size, query patterns, compaction).

## 2. Recognizing Broad Queries in Cassandra

Cassandra is optimized for queries that specify the **partition key** upfront and leverage **clustering column** ordering. Suspect situations include:

1. `SELECT * FROM events_by_tenant_day` with no bounded data scope.
2. Querying on a non-primary-key column and adding `ALLOW FILTERING` to "make it work".
3. `IN` queries over a long list of partition keys, issuing many sub-queries, or triggering large service-layer fan-out.
4. Scanning many partitions or many pages only to filter down to a few records in Java.
5. `SELECT` fetching large payload columns even when the UI only needs a couple of fields.
6. Querying with a valid partition key yet reading an entire massive partition instead of bounding by clustering key and time range.

**Example to avoid** when a table is modeled for reads by tenant and day:

```sql
-- Missing tenant_id/day_bucket: the read scope is not bounded by the partition key.
SELECT * FROM events_by_tenant_day;

-- ALLOW FILTERING does not create an efficient access path on its own.
SELECT * FROM events_by_tenant_day
WHERE event_type = 'PAYMENT_FAILED'
ALLOW FILTERING;
```

There is no relational-style `EXPLAIN` yielding a single deterministic execution plan to rely upon. Inspect **the schema, CQL, partition keys, number of partitions touched, row count returned, and actual resource usage**. Tracing can be used on a small number of queries in a controlled environment, though tracing adds overhead and should not be enabled broadly in production.

### Designing Point or Bounded Range Queries

Example table for looking up a tenant's events by day:

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Query with an explicit range:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND day_bucket = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 100;
```

Here `(tenant_id, day_bucket)` identifies the partition; `occurred_at` is a clustering column, allowing a time-range read within the partition. Selecting only required columns reduces bytes transferred and decoded.

**Note:** `LIMIT 100` only bounds the number of result rows returned; it **does not guarantee Cassandra reads only 100 physical rows**. If the slice contains excessive tombstones or an extremely large partition, Cassandra may need to scan far more to find 100 live rows. If a single tenant generates too many events per day, revisit bucket size or sharding (`shard`) based on real access patterns.

## 3. What Are Tombstones and Why Alert on Them?

In Cassandra, `DELETE` operations, writing `null` to certain column types, updating certain collections, or **TTL expiration** can generate tombstones. A tombstone is a deletion marker retained so replicas know stale data must not resurrect during synchronization. Data marked for deletion can only be physically purged when safety conditions and compaction permit.

Example:

```sql
INSERT INTO events_by_tenant_day (
    tenant_id, day_bucket, occurred_at, event_id, event_type, payload
) VALUES (?, ?, ?, ?, 'SESSION_EXPIRED', ?)
USING TTL 3600;

-- After the TTL expires, expired cells do not immediately vanish from SSTables.
-- Subsequent reads may have to scan the corresponding tombstones.
```

Suppose a partition holds tens of thousands of TTL-expired records, while a query only needs 20 live rows. The server may have to scan numerous tombstones to locate those 20 rows. That creates **read amplification** and hurts latency, even when the response payload is tiny.

### What to Monitor?

| Signal | Meaning when elevated | Interpretation limits |
| --- | --- | --- |
| Tombstones scanned in a query/read | One request must skip past large amounts of deleted data | Must know which table/query is responsible; do not conclude from cluster-wide tombstone totals |
| Distribution of tombstones scanned (p95/p99/max) by table | Surfaces a severely impacted group of queries | Histograms may reflect multiple query patterns; combine with application telemetry |
| Tombstone warnings in Cassandra logs | Queries hit operational warning thresholds | Thresholds depend on version and configuration; warnings do not automatically tell you how to fix it |
| Concurrent read latency, read timeouts, and error rate | Confirms user-facing impact | Slowness could also stem from CPU, disk, network, or overload |
| Compaction backlog, disk utilization, and TTL-expired volume | Indicates cleanup capacity and storage pressure | Do not treat "waiting for compaction" as a cure for poor data modeling |

Cassandra provides configuration settings for warning/failure thresholds when scanning tombstones, commonly `tombstone_warn_threshold` and `tombstone_failure_threshold` in `cassandra.yaml`. **Do not assume a single default value across all versions**, and do not raise thresholds merely to silence logs: queries will still scan the same tombstones, and you only lose early warning signals.

Do not arbitrarily shorten `gc_grace_seconds` just to clear tombstones faster. That setting governs safe deletion windows, repair, and replicas that missed deletions. Misconfiguring it can cause deleted data to resurrect under failure or delayed-replica scenarios.

## 4. How Do Large Partitions and Hot Partitions Differ?

A **large partition** is a partition holding a large amount of data on disk or too many rows/cells. A **hot partition** is a partition receiving concentrated read/write traffic compared to others. A partition can be:

- Large yet infrequently accessed: issues center on maintenance, read scans, and compaction.
- Small yet very hot: causes load imbalance because requests concentrate on the same token/replicas.
- Both large and hot: the highest risk, especially as tombstones accumulate.

For instance, `PRIMARY KEY ((tenant_id), event_id)` gathers **every event of a tenant over its entire lifetime** into a single partition that can grow indefinitely. Using `PRIMARY KEY ((tenant_id, day_bucket), occurred_at, event_id)` bounds size by day, yet a tenant generating millions of events per day can still produce a huge partition. You can consider hourly bucketing, event-type splitting, or sharding, provided read queries can route accurately and fan-out remains bounded.

**There is no single MB threshold valid for every workload.** Many teams set a review threshold starting at **tens of MB** and treat around **100 MB** as a signal that a partition needs thorough evaluation, though actual limits depend on Cassandra version, column types, tombstone ratio, hardware, compaction strategy, latency SLOs, and query patterns. This number is an **operational reference point**, not a hard Cassandra limit.

### Back-of-the-Envelope Estimate Before Data Grows Large

Suppose each event stores an average of **2 KB** of data and metadata, and a tenant generates **100,000 events/day**:

\[
\text{Partition/day} \approx 100{,}000 \times 2\ \text{KB}
                          \approx 200\ \text{MB}
\]

This is a rough logical-size estimate before accounting for overhead, indexes, compression, or SSTables. It is enough to show a daily partition may grow too large. With hourly buckets (evenly distributed), each partition drops to roughly 8.3 MB; however, if traffic spikes within a single hour, evaluate peak volume. Moving to finer buckets increases the number of partitions an API must look up when reading a longer time window, so you must balance **per-partition size** against **number of partitions read per request**.

## 5. Measurement Layers: Application, Driver, and Cassandra Node

Observing only one layer is rarely sufficient. A slow endpoint could be due to queuing in Java, rising retry attempts, broad queries, or a node undergoing heavy compaction.

| Layer | What to collect | Helps answer |
| --- | --- | --- |
| **Spring HTTP/service** | Throughput, p50/p95/p99, error rate, deadline exceeded; stable `query_id` per query pattern | Which user flows are affected? |
| **Spring Data / CQL call site** | Operation duration, actual rows returned, page count, page size, attempts, and outcome | Which Repository/Template/CQL call produces heavy queries? |
| **Java Driver** | Request latency, timeouts/errors, retries/speculative execution, in-flight requests, per-node connection pool | Is the client experiencing retry storms or connection waiting? |
| **Cassandra per-table** | Read latency, tombstones scanned, live cells scanned, SSTables per read, estimated partition size | Which table suffers from read amplification or large partitions? |
| **Cassandra per-node** | CPU, heap/GC, disk/IO, pending tasks, compaction, read/write timeouts, dropped messages if any | Is the bottleneck resources or data layout? |
| **Logs/tracing** | Tombstone warnings, large partition warnings, safely sampled queries/traces | Concrete evidence for investigating a symptom |

Metric names **are not uniform across Cassandra versions, Java Driver releases, and JMX/Prometheus exporters**. For example, Cassandra exposes metric families related to `TombstoneScannedHistogram`, `LiveScannedHistogram`, `EstimatedPartitionSizeHistogram`, and `SSTablesPerReadHistogram`; how they are exported into Prometheus metric names and labels depends on exporter configuration. Inspect actual metrics on your cluster first and build a mapping table in your dashboards rather than copying unverified PromQL names.

### Node Investigation Commands

The following commands are useful within permitted node/cluster access boundaries:

```bash
# Table statistics in the keyspace.
nodetool tablestats app_keyspace.events_by_tenant_day

# Histograms for read/write latency, partition size, and cell count.
nodetool tablehistograms app_keyspace events_by_tenant_day

# Check compaction progress/backlog and thread pool status.
nodetool compactionstats
nodetool tpstats
```

Inspect results **across relevant nodes** and compare over time. One node does not represent the entire cluster; partition size histograms are usually **estimates** based on local node information rather than exact measurements of every partition. Output formatting of `nodetool tablestats` and `tablehistograms` can vary between versions; verify your format before automating parsing.

### Targeted Logs and Tracing

When Cassandra logs tombstone or large-partition warnings, record the timestamp, node, keyspace/table, reported count/estimate, and relevant application query identifier. Never put **partition key values, CQL containing user data, or sensitive payloads** into metric labels.

CQL tracing can reveal SSTable reads and replicas handling a request, but it adds system overhead. Enable it only for a small number of queries, within a time limit, and under proper controls; **never trace all production traffic** to resolve an alert.

## 6. Attaching Stable Query Names in Spring Data Cassandra

A chart saying "Cassandra is slow" is not enough to know where to fix the code. Every access path should have a **stable query identifier**, for example:

| `query_id` | Call path | Expected scope description |
| --- | --- | --- |
| `events.by_tenant_day.range` | `CassandraTemplate` / CQL | One tenant, one day, clustering key range, max row cap |
| `orders.by_id` | `CassandraRepository.findById` | Single primary key |
| `orders.by_customer.page` | Repository query by customer key | One partition with paging state |
| `events.search_admin` | Admin API with bounded fan-out | Explicitly capped max number of buckets/partitions |

These identifiers are **statically declared in code or config**, not taken directly from dynamic CQL, user IDs, tokens, or client-supplied filter strings. With many users, using a partition key as a metric label causes cardinality explosions and data exposure risks. You can record a **hashed/anonymized** key token in access-controlled sampled diagnostic logs, but never use millions of hashes as a histogram dimension.

### Example: Measuring Latency and Outcome with Micrometer

The wrapper below works around synchronous repository, `CassandraTemplate`, or CQL calls. It records timing even when the query throws an exception:

```java
import java.util.function.Supplier;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CassandraQueryMetrics {
    private final MeterRegistry registry;

    public CassandraQueryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    // queryId must come from a controlled list of constants.
    public <T> T record(String queryId, Supplier<T> operation) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return operation.get();
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            sample.stop(Timer.builder("app.cassandra.query.duration")
                .tag("query", queryId)
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .description("Duration of an application Cassandra query")
                .register(registry));
        }
    }
}
```

Usage example:

```java
// ordersRepository is a CassandraRepository provided by the application.
return queryMetrics.record(
    "orders.by_id",
    () -> ordersRepository.findById(orderId)
);
```

With Spring Boot, Micrometer/Actuator and the matching registry must be configured for your real environment. The metric name here is a **custom application-defined metric**, not a built-in metric emitted by Spring Data Cassandra. Histograms consume memory and generate many time series; enable them only for low-cardinality `query_id` values and tune buckets to your SLOs and monitoring budget.

If using Spring WebFlux or the reactive driver, use asynchronous instrumentation measuring until publisher completion/error rather than measuring **publisher creation time**. For paged queries, decide whether to measure **each page** or **the full multi-page fetch**; report both if necessary.

### Example: Bounded CQL Query with Page Size

```java
var statement = com.datastax.oss.driver.api.core.cql.SimpleStatement
    .builder("""
        SELECT occurred_at, event_id, event_type
        FROM events_by_tenant_day
        WHERE tenant_id = ? AND day_bucket = ?
          AND occurred_at >= ? AND occurred_at < ?
        LIMIT 100
        """)
    .addPositionalValues(tenantId, dayBucket, from, to)
    .setPageSize(100)
    .setIdempotent(true)
    .build();

var rows = queryMetrics.record(
    "events.by_tenant_day.range",
    () -> session.execute(statement).all()
);
```

In this example, `LIMIT 100` caps total returned rows, `setPageSize(100)` sets the driver-side page size, and `setIdempotent(true)` suits pure side-effect-free reads. Do not blindly apply `setIdempotent(true)` to writes or counters. An API requiring multiple pages should use paging state properly; **page size is not a total data cap**.

## 7. Designing Alerts by Impact and Root Cause

Alerts are only useful when they have **clear conditions, sustained duration, an owner, and a next action**. The numbers below illustrate how to structure alerts; calibrate them to your actual SLOs, baselines, traffic, and Cassandra configuration.

| Alert | Suggested condition | Priority / action |
| --- | --- | --- |
| **Query latency exceeds SLO** | `query_id` p99 exceeds SLO for 10 minutes with sufficient request count in the window | High priority if user-impacting; inspect query, nodes, paging, and load |
| **Read timeouts/errors rising** | Sustained rise in `ReadTimeout` / `Unavailable` rate alongside latency or load | Investigate consistency, replicas, hot partitions, retries |
| **Tombstones scanned rising** | Per-table p95/p99 tombstones scanned spikes above baseline, or repeated warning logs | Identify `query_id`, TTL/`DELETE` patterns, and scanned clustering key range |
| **Abnormal partition size** | Estimated partition size trends upward past the chosen review threshold | Evaluate bucketing/sharding and select migration strategy |
| **Hot partition / skewed node load** | A subset of replicas shows markedly higher latency/CPU/in-flight with concentrated traffic | Identify hot query/tenant via safe sampled logs; examine data distribution |
| **Compaction falling behind** | Sustained growth in pending compactions, disk usage, or read amplification | Check TTL, tombstones, compaction strategy, and write rate |
| **Retry load amplification** | Attempts per request or speculative executions climb alongside timeouts | Reduce retries, apply retry budgets, cap concurrency |

Do not fire paging emergencies for a **single** tombstone threshold breach or **one** large partition that causes no service impact. Use *warning* alerts to investigate trends, and escalate severity when latency, error rate, node resources, or alert frequency deteriorate simultaneously. Conversely, extreme node/partition warnings may warrant action before end users see errors.

### Illustrative PromQL from the Application Metric Above

With the Micrometer Prometheus registry and published histograms, `app.cassandra.query.duration` from the example above may be exposed as `app_cassandra_query_duration_seconds_bucket`. Verify exact exported names before adding them to alert rules.

```promql
# p99 by query ID over 5 minutes:
histogram_quantile(
  0.99,
  sum by (le, query) (
    rate(app_cassandra_query_duration_seconds_bucket[5m])
  )
)
```

```promql
# Error rate per query ID over 5 minutes:
sum by (query) (
  rate(app_cassandra_query_duration_seconds_count{outcome="error"}[5m])
)
/
sum by (query) (
  rate(app_cassandra_query_duration_seconds_count[5m])
)
```

To minimize noise, fire error-rate/p99 alerts only when request volume is sufficiently high, apply an appropriate `for` duration, and exclude groups with insufficient samples. If Prometheus lacks an `outcome="error"` series during error-free windows, handle missing-series behavior explicitly in the final alert rule. These expressions serve as **investigation guidance**, not a complete production alert configuration.

Cassandra tombstone/partition metrics depend on the exporter, so do not blindly hardcode a PromQL formula with unverified names. After choosing an exporter, verify matching metrics via dashboards/JMX and alert on **per-request scan counts or size distributions**, not just total table row count.

## 8. Response Workflow When an Alert Fires

```mermaid
flowchart TD
    A[Alert: latency / tombstones / partition size] --> B{Are users being impacted?}
    B -->|Yes| C[Shed load, limit concurrency/retries and fan-out]
    B -->|Unclear/No| D[Check trends and scope]
    C --> D
    D --> E[Identify query_id, table, node/replicas, consistency]
    E --> F{Primary cause}
    F -->|Broad scan| G[Block queries lacking partition key, paginate/bound]
    F -->|Tombstones| H[Inspect TTL/DELETE/collections and read slice]
    F -->|Large/hot partition| I[Analyze bucketing, sharding, partition key]
    G --> J[Update data model/query and load test]
    H --> J
    I --> J
    J --> K[Re-measure latency, errors, and read amplification]
```

### Step 1 — Determine Scope and Impact

Record onset time, breached SLOs, endpoints, traffic, `query_id`, and error rate. Distinguish **one slow query group** from **an entire slow node/cluster**. Correlate with recent deployments, data growth, cron/batch/TTL expirations, and backfill runs.

### Step 2 — Isolate the Table and Query

For the slow `query_id`, inspect the repository/`CassandraTemplate`/CQL source. Verify the query provides the **full partition key**, filters by clustering key in valid order, and selects only necessary columns. Check page count, response size, partition fan-out count, and retries from driver/service layers.

Do not run `SELECT COUNT(*)` on a large table as a "quick check" during an incident; that itself adds load. Likewise, do not add `ALLOW FILTERING` to patch a schema flaw in production.

### Step 3 — Inspect Cassandra Evidence

On the relevant nodes, check tombstone/large-partition logs, `nodetool tablestats`, `tablehistograms`, CPU, GC, disk, pending tasks, and compaction. Know the currently configured `tombstone_warn_threshold` rather than guessing from generic warning messages.

If a hot partition is suspected, capture diagnostic samples in a **bounded and anonymized** way; avoid creating high-cardinality metrics using raw partition keys.

### Step 4 — Mitigate Immediate Impact

- Bound concurrency, reduce fan-out, block unbounded query paths, or move large batches to controlled jobs.
- Reduce retries or enforce a retry budget if errors are triggering a retry storm. Do not raise timeouts indefinitely to hide slow queries.
- Restrict the time range per request, number of partitions/buckets scanned, and data returned; consider caching repeated reads where business consistency and TTL allow.
- Prioritize data safety and SLOs; do not hastily raise tombstone thresholds, tweak `gc_grace_seconds`, or trigger manual cluster-wide compaction without evaluating impact.

### Step 5 — Fix Root Cause and Verify

For **broad queries**, create a dedicated table supporting that access path or redesign the API to require explicit partitions/buckets. For **dense tombstones**, review TTL design, `DELETE`/`UPDATE NULL` patterns, collections, wide range deletions, and data retention cycles. For **large/hot partitions**, design bucketing/sharding aligned with real traffic, plan multi-bucket reads, and execute safe migration/backfill.

Measure before and after using the same query set and load: p95/p99 latency, total requests, timeouts, tombstone histograms, partition sizes, compaction backlog, and resource consumption. Never declare an incident resolved just because an alert stopped firing after raising a threshold.

## 9. Design Case Study: From Unbounded Partition to Time Buckets

Suppose an application stores a tenant's entire history as follows:

```sql
-- Schema prone to unbounded partition growth.
CREATE TABLE events_by_tenant (
    tenant_id uuid,
    occurred_at timestamp,
    event_id timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id), occurred_at, event_id)
);
```

The API asks to "fetch the tenant's 100 latest events". Initially with a few hundred rows it runs fast; months later a tenant has millions of rows, many TTL-expired. At that point:

- The tenant's partition keeps growing even though older history is rarely viewed.
- Certain read windows accumulate many tombstones; even `LIMIT 100` takes time stepping over dead data.
- High-traffic tenants concentrate requests onto the replica set owning that token.

One improvement is the `events_by_tenant_day` table from section 2, querying **today first**, then earlier days within an explicit limit. If daily event volume is still too large, consider hourly bucketing or controlled sharding.

Changing the schema is not just adding `day_bucket` to an entity:

1. Characterize the workload: how many days one request inspects, p99 events/tenant/day, and peak traffic spikes.
2. Choose buckets/shards to bound both partition size **and** partitions touched per query.
3. Implement the new projection, dual-write or backfills with reconciliation, tracking progress and errors.
4. Shift repository/template/CQL reads to the new table via controlled rollout.
5. Verify counts, ID sets, paging results, and consistency against application requirements.
6. Only retire the old table/purge data according to retention policy after confirming the new read path.

**There are no foreign keys or general transactions** to automatically keep two Cassandra tables consistent across a multi-partition migration. You need explicit write/reconciliation mechanics and a rollback plan. Overly tiny buckets also cause trouble: the API must fan out across many partitions, and performance can degrade even though each partition is small.

## 10. Operational Nuances of Paging, Consistency, and Retries

### Paging

In Cassandra, `page size` primarily limits how much data each page returns. Reading "all pages" of an unbounded query is still ultimately a broad scan. With `CassandraRepository`, `CassandraTemplate`, or driver queries, design APIs to use **paging state** properly rather than emulating SQL offset pagination.

Monitor these signals: pages per request, rows returned, per-page latency, total time to fetch all pages, and abandoned request rate. An endpoint that consistently reads 100 pages in the background can generate heavy load even at 100 rows per page.

### Consistency

`LOCAL_ONE`, `LOCAL_QUORUM`, and other levels govern which replicas must respond and affect latency. If a `LOCAL_QUORUM` request slows down due to overloaded replicas, **lowering consistency** just to clear an alert may violate your data contract. Analyze the query, surviving replicas, and required business consistency before changing it.

### Retries and Speculative Execution

Timeouts caused by broad queries can trigger retries at the gateway, Spring service, or Java Driver. Speculative execution can fire parallel queries before the first attempt finishes. Therefore, compare **user requests** against **actual CQL attempts** and enforce a total retry budget; otherwise, the system amplifies load precisely when Cassandra is already slow.

Before marking a statement `setIdempotent(true)`, confirm retrying is business-safe. For non-idempotent writes, do not blindly retry on timeout because the prior attempt may have succeeded.

## 11. Testing Alerts and Preventing Recurrence

After building dashboards and alerts, verify they actually catch the failure modes your system can encounter.

| Controlled test scenario | What to observe |
| --- | --- |
| Query missing partition key on test dataset | Abnormal latency/load or query guardrail rejecting CQL |
| Gradually growing records within one partition | Estimated partition size, latency, and bucket bounds |
| Creating many short-TTL records and letting them expire in test | Tombstones-scanned histogram and ability to read live rows |
| Concurrent reads targeting the same hot partition | Per-node latency distribution, in-flight, throughput, and timeouts |
| Reading many pages of a large dataset | Page count, total bytes, per-page latency, and request budget |
| Simulating node/replica failure on an appropriate test cluster | Impact on consistency, timeouts/retries, and SLOs |
| Multi-layer retries on slow queries | Attempt amplification ratio and retry budget enforcement |
| After fixing bucketing/query | Same workload yields better latency, fewer tombstones scanned, and lower resource usage |

Do not generate millions of tombstones or scan an entire production table just to test alerts. Use a load-test environment with representative data, then validate the production metric/alert pipeline using safe, reversible conditions.

### What Should a Dashboard Answer?

1. **Where are users impacted?** Endpoint, operation, latency, error rate, and start time.
2. **Which query caused it?** `query_id`, table, page count, row count, elapsed time.
3. **What is happening inside Cassandra?** Tombstones scanned, partition size estimates, pending compactions, CPU/IO, read timeouts.
4. **Is it growing?** Comparison against same-hour/same-day baseline, 1-week trend, partition growth rate, and TTL churn.
5. **Who responds and what is next?** Owner, runbook, anonymized/redacted logs/traces, and recent change history.

A single overall p99 chart across all of Cassandra can hide one very slow low-traffic `query_id`. Include both **service-wide views** and **views grouped by bounded-cardinality query IDs**. For tombstone warning logs, tie them to timestamps, tables, and application versions to aid root-cause investigation.

## 12. Pre-Production Operations Checklist

- [ ] Every key query has a stable `query_id`, expected partition key, bucket limit, and row/page cap.
- [ ] Service/driver metrics capture p95/p99 latency, throughput, errors/timeouts, retries, and in-flight requests.
- [ ] Tombstones scanned, partition size distributions, and read/compaction metrics matching the Cassandra version are collected.
- [ ] Tombstone and large-partition warning settings are verified on the actual cluster rather than relying on unchecked defaults.
- [ ] Alerts include SLO/baseline thresholds, minimum traffic conditions, sustained `for` windows, owners, and runbooks.
- [ ] Partition key values, raw CQL with data, user IDs, or request IDs are never used as metric labels.
- [ ] Read queries specify proper partition keys; `LIMIT` and page size are understood accurately and not treated as fixes for broad queries.
- [ ] Plans exist to cap fan-out, concurrency, and retry budgets when Cassandra is overloaded.
- [ ] TTL/`DELETE` policies, compaction, and retention are evaluated alongside tombstone risk; `gc_grace_seconds` is never tuned arbitrarily.
- [ ] Large/hot partitions have bucketing, sharding, and data-driven migration plans that also account for multi-bucket read cost.
- [ ] Dashboards and alerts have been tested under controlled load/fixtures with before-and-after metric comparisons.

**Conclusion:** Alerting on **broad queries**, **tombstones**, and **large partitions** in Spring Data Cassandra starts with a query-driven data model, then links service, driver, and Cassandra node metrics into a coherent chain of evidence. Good alerts tell you **which query**, **which table/partition**, **how users are impacted**, and **the next investigation step**. Once the cause is confirmed, sustainable fixes usually lie in bounding read scope, refining TTL/retention strategy, and balancing partition distribution—not merely raising timeouts or moving alert thresholds.
