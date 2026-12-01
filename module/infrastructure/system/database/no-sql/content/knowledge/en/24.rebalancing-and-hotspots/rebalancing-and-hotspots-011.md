# Detecting Hotspots from Real Metrics and Query Patterns

## 1. Opening Scenario: The Cluster Has Spare Resources, Yet Users Still Experience Slowdowns

An e-commerce platform stores inventory in a distributed NoSQL database. Each product has one record keyed by `sku`. On a normal day, most operations complete quickly. When a limited-edition sale starts for SKU `P100`, the inventory reservation API suddenly slows down and returns many errors.

Illustrative metrics over the same five-minute window:

```text
Cluster average CPU:                    38%
Cluster disk utilization:               45%
Total write throughput:           12,000 ops/s

Shard-01 write throughput:         1,100 ops/s
Shard-02 write throughput:         1,050 ops/s
Shard-03 write throughput:         8,600 ops/s
Shard-04 write throughput:         1,250 ops/s

ReserveStock p99 before event:       45 ms
ReserveStock p99 during event:      920 ms
Conditional-write conflicts: sharp increase on Shard-03
```

Looking at `average CPU = 38%`, the operations team might think “the cluster still has plenty of capacity.” In reality, **one shard or one key may have exceeded its processing limit while the rest sits idle**.

Suppose traces and key-frequency sampling show:

```text
SKU P100: 7,900 writes/s
SKU P200:   140 writes/s
Other SKUs: distributed
```

From this data, a reasonable hypothesis is a **hot key**: many requests are contending to update the same unit of data. However, you still need to cross-check key→partition/shard mapping, per-operation cost, updated indexes, retries, and engine limits. You should not draw conclusions from a single CPU chart.

**Lesson topic:** detecting hotspots (*hotspots*) in NoSQL by combining **properly scoped metrics, real query patterns, request traces, sharding configuration, and timeline progression**, rather than guessing root causes from cluster-wide averages.

## 2. Learning Objectives

After this lesson, learners can:

1. Distinguish **hot key**, **hot partition**, **hot shard**, **hot node**, **hot index**, **hot tenant**, and **hot region**.
2. Identify symptoms across four layers: **traffic → workload → saturation → user impact**.
3. Measure skew using per-shard throughput, top-key share, max/average ratio, and latency distribution.
4. Use traces, query logs, explain/query profiles, and request sampling to link business requests to the bottleneck location.
5. Understand how to investigate across MongoDB, DynamoDB, Cassandra, Redis Cluster, and Elasticsearch/OpenSearch.
6. Avoid confusing **cluster-wide capacity exhaustion** with **a hot key**, or confusing **a slow shard** with **a root cause originating on that shard**.
7. Design metrics with bounded cardinality, without putting user IDs, tokens, or sensitive data into labels.
8. Evaluate caching, shard-key redesign, bucketing, write aggregation, queues, adaptive capacity, and resharding according to the specific hotspot type.
9. Test skewed workloads (Zipf/flash sale), measure before and after, and choose meaningful success metrics.
10. Build an actionable diagnostic and alerting runbook.

## 3. What Is a “Hotspot” Really?

A **hotspot** is a part of the system receiving a **disproportionate** share of work or cost per unit of work, leading to resource pressure, latency, or errors beyond serving capacity.

A hotspot is not simply “the shard storing the most data.” You must distinguish:

- A shard with a large amount of data that is rarely accessed.
- A shard with little data that must process tens of thousands of updates per second.
- A small key that many actors contend on with CAS.
- A query shape that scans broadly across all shards, overloading the coordinator.
- A replica serving more reads than other replicas in the same set.
- A GSI/index partition receiving a surge of writes even though the base table is distributed fairly evenly.

### 3.1. Hotspot Levels

| Level | Hot Target | Example |
| --- | --- | --- |
| **Key/item/document** | A single identifier accessed excessively | `stock:P100` |
| **Logical partition** | A dataset sharing the same partition key | `tenantId=T01` |
| **Physical shard/tablet/token range** | A data distribution/coordination unit | Shard-03 receives most of the traffic |
| **Node/host** | A machine handling multiple shards or bearing background overhead | Node A high CPU/GC/IO |
| **Secondary index** | An index key with high access/write frequency | `status=PAID` in a GSI |
| **Query coordinator** | A node that must scatter, merge, sort, and group | System-wide dashboard |
| **Tenant/customer group** | A very large tenant or “noisy neighbor” | T01 generates 70% of writes |
| **Region/data center** | Clients or routing concentrated in one region | Global traffic funnels into Region A |
| **Time** | Load spikes abnormally around an event | Flash sale at 10:00 |

The same incident can carry multiple labels: **hot SKU → hot partition → hot shard → hot node**, but the arrows are only valid once the mapping is proven.

### 3.2. Hotspots Are Not Always a Design Bug

A naturally popular key can genuinely receive many requests. The issue is not “distribution must be perfectly uniform,” but **whether the system has enough capacity and the right consistency contract to serve that load**.

Some workloads intentionally co-locate data by aggregate to preserve invariants; spreading writes by splitting keys arbitrarily can break atomicity. Detecting a hotspot is the first step to evaluating **capacity, cost, and correctness**, not an automatic mandate to always shard further.

## 4. The Path of a Request Through a NoSQL System

An order request may pass through multiple layers:

```mermaid
flowchart TD
    C["Client"] --> G["API gateway"]
    G --> A["Order/Inventory API"]
    A --> CA["Application cache"]
    A --> D["Database driver/router"]
    D --> S1["Shard 01"]
    D --> S2["Shard 02"]
    D --> S3["Shard 03"]
    S3 --> IX["Secondary index / log / replica"]
    S1 --> M["Query merger"]
    S2 --> M
    S3 --> M
    A --> Q["Queue / event pipeline"]
    Q --> P["Projection / search"]
```

A slow request can originate from:

- **Gateway:** rate-limiting, connection pool, TLS.
- **API:** CPU, GC, thread contention, application-level locks.
- **Cache:** misses, stampede, stale locks.
- **Driver:** waiting for a connection, topology refresh, retries.
- **Router:** scatter–gather, misconfigured shard targeting.
- **Shard:** CPU, disk, hot key, lock/conditional-write contention.
- **Secondary index:** write amplification, index throttling.
- **Replica:** replication lag, quorum ACK, read routing.
- **Projection:** CDC backlog, search refresh and merge.

Therefore, before changing the shard key, you must determine **which layer is consuming the time**.

## 5. Four Signal Layers: From Symptoms to Root Cause

### 5.1. Traffic: What Kind of Work Is the System Receiving?

Questions to ask:

- Requests/second by endpoint, tenant tier, and operation.
- How is the read/write ratio changing?
- How many requests actually hit the database past the cache?
- Did a campaign cause one key or one query template to spike?
- How many times is the same operation being retried?
- Is there a batch job or backfill running concurrently?

Example metrics:

```text
http_requests_total{route,method,status}
db_operations_total{operation,collection}
db_retries_total{reason}
cache_requests_total{result}
queue_messages_received_total{consumer}
```

These metric names are illustrative only; do not assume an engine or SDK exports these exact names automatically.

### 5.2. Workload: Where Is the Work Distributed?

Look at:

- Read/write ops by shard/node/partition.
- Bytes read/written by shard.
- Rows/items scanned versus rows returned.
- CPU time/IO time by query shape.
- Top keys or top key-hash buckets by operation count.
- Number of shards contacted per query.
- Replica selection and leader location.
- Number of index mutations generated by a single write.

**Request count does not equal execution cost.** A 10 MB scan can be much heavier than thousands of point gets; a conflicted conditional update usually has a different cost profile than a blind set.

### 5.3. Saturation: Which Resource Is Hitting Its Limit?

Observe:

```text
CPU utilization and CPU throttling
Disk IOPS, disk bandwidth, and disk queue
Memory/heap, GC pauses, page cache misses
Connection pool utilization and pending borrowers
Thread pool/worker queue depth
Write queue/compaction backlog
Lock/CAS/transaction conflict rate
Network bandwidth, packet retransmits
Capacity-unit throttling or hot partition throttling
```

**Utilization near 100%** is a strong signal; however, per-partition limits can trigger before node-wide CPU reaches high levels.

### 5.4. User Impact: How Does the Incident Manifest?

- API p50/p95/p99.
- HTTP 429/503/5xx rates.
- Database timeouts/throttles/conflicts.
- Reservation/checkout success rate.
- Number of requests with unknown outcomes after timeouts.
- Search/list returning partial or stale results.
- CDC pipeline latency/lag.
- SLO error budget consumed.

Correlating skewed workload, saturation, and user impact over time builds a stronger hypothesis than looking at a single metric alone.

## 6. Example: Average Metrics Hide a Hot Shard

Suppose 8 shards have the following write throughput:

```text
Shard A  =   500 ops/s
Shard B  =   540 ops/s
Shard C  =   520 ops/s
Shard D  =   490 ops/s
Shard E  =   510 ops/s
Shard F  =   500 ops/s
Shard G  =   530 ops/s
Shard H  = 7,200 ops/s
```

Total throughput:

\[
Q_{\text{total}}=10,790\text{ ops/s}
\]

Average per shard:

\[
\bar Q=10,790/8=1,348.75\text{ ops/s}
\]

Ratio of the largest shard to the average:

\[
\text{SkewRatio}=\frac{\max_iQ_i}{\bar Q}
=\frac{7,200}{1,348.75}\approx5.34
\]

Shard H handles:

\[
\text{Top1Share}=\frac{7,200}{10,790}\approx66.7\%
\]

If all shards have equal capacity and comparable request costs, this represents major skew. However, those two assumptions might **not hold**:

- Shard H runs on a more powerful host.
- Some requests on H only read cache/in-memory, while others scan disk.
- H is a shard aggregating more logical partitions.
- Counters reflect retries or different background work.

Therefore, **SkewRatio is an investigation signal, not proof of a bug on its own**.

### 6.1. Skew Metrics

| Metric | Formula / Interpretation | Diagnostic Value |
| --- | --- | --- |
| `max/avg` | `max(Q_i) / avg(Q_i)` | Easy to spot an outlier shard |
| `max/median` | `max(Q_i) / median(Q_i)` | Less pulled upward by outliers in the mean |
| `top1 share` | `max(Q_i) / ΣQ_i` | Share of load concentrated in one target |
| `topK share` | Sum of top K shards/keys divided by total | Measures concentration in a few targets |
| `CV` | `stddev(Q_i)/avg(Q_i)` | Relative dispersion |
| `Gini` | Inequality measure | Highly skewed distributions |
| `p99 per shard` | Tail latency per shard | Finding stragglers |
| `max utilization` | Highest usage per node/shard | Detecting local saturation |

There is no single `max/avg > 2` threshold that applies universally to all systems. Alert thresholds must account for shard capacity, expected workload, and SLOs.

### 6.2. Shard Size Does Not Equal Hotness

A shard holding 1 TB of data may see very little traffic. A shard holding 2 GB may serve 10,000 updates/s across a few keys.

You need to measure **storage skew** and **traffic skew** separately:

```text
storage_bytes_by_shard
read_ops_by_shard
write_ops_by_shard
read_bytes_by_shard
write_bytes_by_shard
cpu_time_by_shard
```

For large query workloads, **items scanned** and bytes read are often more informative than request counts.

## 7. Counting Requests and Counting Cost Are Not the Same

Two query patterns:

```text
Q1: GetItem by PK, returns 1 KB
Q2: Scan by status, examines 2 million items and returns 20 rows
```

Both Q1 and Q2 might be recorded as “one request.” Yet Q2 consumes vastly more CPU, I/O, read capacity, network/merge overhead, and timeout budget.

A useful representation of workload:

\[
W_i = \sum_{j \in \text{operations on shard }i} cost_j
\]

`cost_j` can be:

- Service-specific read capacity/write capacity units.
- Bytes read/written.
- CPU seconds.
- Documents examined.
- Disk I/O or server execution time.
- Lock/transaction hold duration.

Each quantity measures **one dimension**, not a universal standard cost unit. When comparing throughput across shards, cross-check against query types and record sizes.

### 7.1. Write Amplification

A single document update can trigger:

```text
Update base record
Update index 1
Update index 2
Write log/WAL
Replicate to peers
Emit CDC event
```

A tenant with writes touching many index keys, or a secondary index with concentrated keys, can cause a hotspot **in the index** even when base keys are evenly distributed.

You should not merely count `UPDATE` requests and assume the entire write path has fixed cost.

## 8. Time Windows and Baselines

A hotspot may appear only during a short burst of load. Observing the wrong window flattens out the signal.

For example:

```text
09:55–09:59: 2,000 ops/s, fairly evenly distributed
10:00–10:03: 18,000 ops/s, 75% to SKU P100
10:04–10:15: 3,000 ops/s, load subsiding
```

If a dashboard only averages **hourly**, four minutes of severe bottlenecking can be hidden.

### 8.1. Use Multiple Resolutions

- 30-second to 1-minute window: pinpoint spikes, depending on sampling and data retention.
- 5-minute window: confirm whether skew persists.
- 1-hour/daily window: identify cyclical patterns.
- Compare with the same time window last week: distinguish normal organic growth.
- Compare before/after deploys, campaigns, autoscaling, and rebalances.

**Too short a window** can be noisy due to sampling and a single heavy request; **too long a window** masks incidents.

### 8.2. Counter Metrics Must Compute Rates

An ever-increasing cumulative counter such as:

```text
db_write_requests_total
```

cannot be compared by absolute value between two shards that joined at different times. You must compute rate/increase over an appropriate window and handle resets.

Example in PromQL, if a corresponding exporter exists:

```promql
sum by (shard) (
  rate(db_write_requests_total[5m])
)
```

This is a **hypothetical metric** to illustrate the calculation; replace it with the actual metric names and labels in your system.

### 8.3. Measure Close to Failure Time

If a spike occurs at 10:02 but traces are only searched at 10:30 after the system recovers on its own, you cannot infer the root cause from the current state. You must retain metric history, slow query samples, and deployment/event annotations long enough.

## 9. p50, p95, p99, and Histograms

A hot shard may show:

```text
p50 = 10 ms
p95 = 70 ms
p99 = 900 ms
```

Most requests remain fast, while a large group in the tail sits in queues for a long time.

### 9.1. Do Not Average Per-Shard p99s

System-wide p99 is **not** the average of individual shard p99s. It must be calculated from histograms/observations merged under the proper semantics.

If compatible histogram buckets exist, Prometheus can compute overall write p99 as in this example:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(db_write_latency_seconds_bucket[5m])
  )
)
```

And per shard:

```promql
histogram_quantile(
  0.99,
  sum by (le, shard) (
    rate(db_write_latency_seconds_bucket[5m])
  )
)
```

The names `db_write_latency_seconds_bucket` and `shard` are instrumentation examples only. Buckets must be properly defined with sufficient resolution and consistent semantics.

### 9.2. Fan-Out Increases Tail Latency

A dashboard query contacts 20 shards and must wait for all of them. If each shard independently has a 99% probability of finishing before the deadline, the probability that the entire query finishes within the deadline is:

\[
0.99^{20}\approx81.8\%
\]

This is a mathematical illustration, not an actual measurement. Shards may exhibit strongly correlated latencies, making behavior differ from an independent model.

### 9.3. Distinguish Server Time from Client Time

```text
Client observed latency = 650 ms
Database server execution = 12 ms
Driver connection wait = 580 ms
Network/serialization = 58 ms
```

This case is **not evidence that queries on the shard are slow**; the connection pool or application request queue is a much stronger suspect.

Trace spans and pool metrics are needed so you do not optimize the shard key for the wrong cause.

## 10. From Shard Metrics Down to Keys or Query Shapes

A high metric on shard-03 only answers **where load is landing**. Next, determine:

- Which key is hot?
- Which query shape is hot?
- Which tenant generates the load?
- Read or write?
- Is the load unique requests or retries?
- Is the query targeted or scatter?
- Does an index/mapping cause many logical keys to converge onto one physical partition?

Investigation moves from coarse to fine:

```mermaid
flowchart TD
    A["API p99 / error spike"] --> B["Identify endpoint and time window"]
    B --> C["Cross-check CPU, queue, throttle by node/shard"]
    C --> D{"Is a small subset overloaded?"}
    D -->|Yes| E["Hot shard / partition hypothesis"]
    D -->|No| F["Global capacity / fanout / dependency"]
    E --> G["Trace + query fingerprint + sampled top keys"]
    G --> H["Map key → shard / index / replica"]
    H --> I["Verify root cause and test mitigation"]
    F --> I
```

### 10.1. Normalizing Query Shapes

Here are two requests with different parameters but the same query shape:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(20);
```

```javascript
db.orders.find({
  tenantId: "T02",
  status: "PAID"
}).sort({ createdAt: -1 }).limit(20);
```

Conceptual fingerprint:

```text
orders.find({tenantId:?,status:?})
.sort({createdAt:-1}).limit(?)
```

Grouping by fingerprint reveals which workloads consistently consume resources. Only then do you segment by tenant tier or key-hash bucket to uncover skew.

### 10.2. Information to Retain in a Query Sample

A diagnostic record might contain:

```json
{
  "timestamp": "2026-11-14T10:02:31Z",
  "operation": "reserveStock",
  "queryShape": "stock.conditionalDecrementBySku",
  "collection": "inventory",
  "logicalPartitionHash": "bkt-17",
  "shard": "shard-03",
  "durationMs": 420,
  "retryAttempt": 2,
  "result": "CONDITIONAL_CONFLICT",
  "documentsExamined": 1,
  "documentsReturned": 0
}
```

Do not assume every NoSQL system provides all of these fields. Key/tenant details must be **pseudonymized, sampled, and access-controlled** appropriately; avoid logging raw order data or usernames.

### 10.3. Slow-Query Logs Are Often Biased

If you only inspect queries taking longer than 500 ms, you may miss a hot key processing 20,000 updates/s where each update still takes 5 ms yet causes severe pressure.

Combine:

- **Top by total cost:** total CPU/IO/requests for a query shape.
- **Top by frequency:** request count, bytes.
- **Top by tail latency:** p99 per operation.
- **Top by error/conflict:** throttles, retries, conditional failures.
- **Top by key concentration:** top key or bucket share.

Relying on just one of these views easily leads to the wrong conclusion.

## 11. Cardinality: Do Not Put Every Key Into Metric Labels

Here is a dangerous instrumentation approach:

```text
inventory_requests_total{sku="P100"}
inventory_requests_total{sku="P101"}
...
inventory_requests_total{sku="P999999"}
```

If the system has millions of SKUs plus other labels (`tenantId`, `region`, `instance`, `status`), the number of time series can explode, driving up storage costs and overloading the observability system itself.

### 11.1. Bounded-Cardinality Labels

Use dimensions with few, managed values:

```text
operation
route
database
collection
region
shard
node
result_type
tenant_tier
```

Depending on shard/node counts and churn rates, even these must be evaluated before publishing metrics.

Do not directly use:

```text
userId
email
phone
sessionToken
rawQuery
orderId
requestId
full URL with path ID
```

as metric labels.

### 11.2. How Do You Still Find Top Keys?

Options include:

- **Sampling** traces/query logs at a documented rate.
- **Top-N heavy hitter detector** over short windows.
- **Approximate frequency sketch** (e.g., Count-Min Sketch) with awareness of estimation error.
- **Fixed-cardinality hash buckets** to detect hot sets of keys.
- Built-in official top-keys/contributor analytics features of the database product.
- Offline aggregation over anonymized logs under proper access control.

A hot hash bucket alone does not prove a single key is hot: multiple distinct keys can share a bucket; controlled drill-down is required.

### 11.3. Privacy and Security

Before collecting key samples:

- Identify data classification and diagnostic purpose.
- Mask/HMAC or encrypt reference tokens per policy.
- Restrict retention and access.
- Never store raw queries containing PII or credentials.
- Ensure traces/logs do not leak tokens via exception messages.
- Avoid letting sampling introduce major extra load during an incident.

## 12. Tracing: Connecting Business Requests to the Bottlenecked Shard

A successful trace should reveal the critical path:

```text
POST /reservations (930 ms)
  ├── authenticate (8 ms)
  ├── inventory.reserve (890 ms)
  │     ├── db pool wait (15 ms)
  │     ├── conditional update shard-03 (280 ms)
  │     ├── retry backoff (150 ms)
  │     ├── conditional update shard-03 (290 ms)
  │     └── retry backoff (155 ms)
  └── response (7 ms)
```

Look for:

- Number of database calls per request.
- Time spent at client, pool, network, and server.
- Retry reason and deadline.
- Whether every retry goes back to the same shard/key.
- Whether conflicts are business states or infrastructure failures.
- Whether the request completed after the client timed out.

### 12.1. Instrument Query Fingerprints, Not Raw Queries

Useful trace attributes:

```text
db.system
db.operation.name
db.collection.name
db.query.fingerprint
db.shard.id
app.operation
app.retry.count
```

Exact attribute names depend on OpenTelemetry semantic conventions versions and instrumentation libraries. Only add controlled keys/labels; never record payloads containing sensitive data directly.

### 12.2. Sampling Loses Rare Signals

If you sample 1% of traces, a rare operation may not appear at all. Do not treat “not seen in traces” as “does not exist.”

Strategies include:

- Proportional head sampling.
- Tail sampling that retains error/tail-latency traces.
- Rare-route sampling.
- Short-lived targeted sampling during incidents.
- Full backend metrics for totals, traces for detail.

When computing top-key share from sampled data, check whether sampling is **biased by endpoint, latency, or tenant**.

## 13. Symptom Table for Narrowing Down the Suspect

| Symptom | Priority Hypothesis | Evidence to Cross-Check |
| --- | --- | --- |
| One shard has high write ops and queue | Hot shard/hot key | Key mapping, top write shapes |
| One shard has very large data bytes, low QPS | Storage skew | Storage distribution, compaction |
| All shards spike CPU when a dashboard runs | Scatter/scan/query fan-out | Plan, shards contacted, bytes examined |
| Writes throttled, reads fine | Write capacity/index bottleneck | WCU, index writes, hot partition |
| Reads surge after cache TTL expires | Cache stampede/hot read | Cache hit ratio, DB GET QPS, key concentration |
| p99 spikes, server time low | Client pool/network contention | Pool wait, DNS/TLS, RTT |
| Latency increases after rebalance | Data movement/compaction | Balancer events, disk/net, cache misses |
| Average CPU low, one key throttled | Per-key/per-partition ceiling | Top contributors, throttle reasons |
| Many CAS conflicts on same document | Hot contention | Expected version, conditional failures |
| Replica reads stale, write p99 normal | Replication/read path issue | Replica lag, read preference |
| Search queries slow when an index is hot | Search shard/merge bottleneck | Hot threads, shard query/aggregation metrics |
| Load concentrated by tenant | Noisy neighbor | Tenant-tier activity, rate limits |

This table only suggests **investigation hypotheses**. Do not apply resharding measures before proving causality.

## 14. MongoDB: Identifying Hot Shards and Query Patterns

A MongoDB sharded cluster has routers, shard replica sets, and routing metadata. A collection with a shard key suited for query targeting reduces the number of shards contacted. A hot shard can result from:

- A shard key with low cardinality or skewed distribution.
- A monotonically increasing shard key where writes concentrate at the upper range.
- A single overly hot tenant/SKU.
- Queries missing the shard key filter, causing scatter.
- Heavily updated secondary indexes.
- Expensive aggregation merges or sorts.
- Resharding/chunk migration and background compaction/IO.

### 14.1. Monotonically Increasing Shard Key Example

Suppose orders are range-sharded by `createdAt`:

```text
Shard A: older orders
Shard B: mid-range orders
Shard C: most recent time range
```

All new inserts with increasing `createdAt` can concentrate on the shard holding the latest range. This is a **hot write range**, even when total document counts across shards are fairly balanced.

Distinguish a hotspot caused by a **range shard key** from one caused by a **specific tenant**.

### 14.2. Observing Sharding Distribution

In a deployment with admin privileges, diagnostic tools/commands depend on version:

```javascript
// Illustrative operation to inspect sharding statistics.
sh.status();
```

Inspect collection info, shard keys, chunk/range distribution, and balancer state with the appropriate tools. Chunk count is not a direct measure of QPS; even balanced chunk counts can still harbor a hot key.

Some MongoDB versions provide distribution stats and query sampling commands to help analyze shard keys/resharding. Use the API of your **actual version**; do not assume all releases support the same commands.

### 14.3. Query Explain

```javascript
db.orders.explain("executionStats").find({
  tenantId: "T01",
  status: "PAID"
}).sort({
  createdAt: -1
}).limit(20);
```

Depending on sharding/index configuration, `explain` can show:

- Shards queried.
- Index scan vs. collection scan.
- Documents/keys examined.
- Whether the sort stage is blocking.
- Records flowing through execution stages.
- Timing and routing behavior.

A targeted query can still be slow if the tenant sits on a hot shard or lacks an index; a scatter query can be cheap per shard yet have excessive total fan-out.

### 14.4. Profiler and Current Operations

MongoDB provides a diagnostic profiler, current operations inspection, and slow-operation logs. Conceptual example:

```javascript
db.currentOp();
```

Or use the profiler/query logs according to version, permissions, and operational configuration.

**Do not indiscriminately enable full-query profiling in production**: it carries overhead, privacy risks, and heavy log volume. Choose sampling/thresholds, measure overhead, and enforce access controls.

### 14.5. Distinguishing a Hot Chunk from a Hot Document

The balancer can move ranges/chunks to balance bytes or data distribution, but if a **single document** receives all updates, moving it to another shard only moves the hotspot rather than splitting its writes.

If a large tenant contains many distinct logical keys, changing the shard key/bucketing or dedicated placement can help. However, if invariants are tied to one aggregate, consistency must be protected before splitting writes.

## 15. DynamoDB: Hot Partitions, Capacity, and Contributor Insights

In DynamoDB, data is organized by partition key and sort key. The service manages underlying physical partitions; applications should not infer partition placement from homemade hash rules.

Hot partitions commonly exhibit these patterns:

- Heavy reads on the same partition key.
- Heavy writes to a single item/partition key.
- A GSI with a concentrated partition key, even though the base table distributes well.
- A workload using Scan instead of targeted Query.
- Adaptive capacity/limits insufficient against spikes or a very hot item.
- A hot sort-key range in a specific access pattern.

### 15.1. Metrics to Monitor

On CloudWatch and operational sources depending on enabled features:

```text
ConsumedReadCapacityUnits
ConsumedWriteCapacityUnits
ReadThrottleEvents / WriteThrottleEvents
ThrottledRequests
SuccessfulRequestLatency
SystemErrors / UserErrors
ReturnedItemCount
```

Check the corresponding **dimensions/table/index, operation, and throttle reason**. Throttle reasons can indicate which capacity limit is under pressure; do not assume every throttle means exceeding total table provisioned capacity.

Metric names and dimension breakdowns vary by service/configuration; verify against current documentation and console metrics before relying on them.

### 15.2. Signs of a Hot Key Even When the Table Has Spare Capacity

Hypothetical example:

```text
Table consumed write capacity: 40% of provisioned total
Throttling: spiking sharply
Contributor analysis: most writes target PK=PRODUCT#P100
```

This requires investigating **per-key/per-partition limits**, not just raising total WCU. A table with spare aggregate capacity can still be throttled locally on a hot key or index.

### 15.3. Contributor Insights

DynamoDB offers Contributor Insights to help identify partition keys with standout activity from captured data paths. When using it:

- Enable it on the right resource/table/GSI.
- Understand event categories and statistical limits.
- Verify permissions to view top contributors.
- Consider partition key privacy.
- Do not treat the top-contributors table as an exact query counter beyond the feature's contract.

There is no need to put raw partition keys into Prometheus labels just to find top keys.

### 15.4. The GSI May Be the Real Bottleneck

Example:

```text
Base table PK = ORDER#<orderId>
GSI1PK = STATUS#PAID
```

If most orders write into the same GSI partition key `STATUS#PAID`, the index can become a hotspot. Evenly distributed base-table writes **do not eliminate** GSI write pressure.

A bucketed design:

```text
GSI1PK = STATUS#PAID#B00
GSI1PK = STATUS#PAID#B01
...
GSI1PK = STATUS#PAID#B15
```

can spread load across multiple logical keys, but global PAID queries must Query multiple buckets and merge. Measure read cost per query and size the bucket count to the workload.

### 15.5. Adaptive Capacity Is Not an Infinite Guarantee

DynamoDB provides adaptive capacity capabilities, and limits/features can vary by configuration. Never conclude:

> “DynamoDB splits partitions automatically, so hot items never need fixing.”

A **hot item/key** or a workload exceeding physical limits may still require caching, redesign, write sharding, or changing semantics. Always verify metrics and documentation for the mode in use.

### 15.6. Query vs. Scan

If an API frequently runs a full-table Scan with a FilterExpression, it can generate broad read load and mask access-pattern problems. Filters are evaluated under DynamoDB's Query/Scan semantics and do not automatically convert a Scan into a key lookup.

Prefer:

- Querying by a well-designed partition key.
- Using GSIs for secondary access patterns.
- Read models or analytics exports for table-wide reporting.

Do not keep adding partitions while still performing a full-table Scan on every page request when the root issue is query shape.

## 16. Cassandra: Hot Partitions, Token Ranges, and Thread Pools

Cassandra distributes partitions across a token/replication topology. A fairly even token distribution **does not prove request distribution is even**.

### 16.1. Distinguish Three Forms of Skew

1. **Token/storage skew:** nodes hold different amounts of data.
2. **Hot partition:** heavy reads/writes on the same partition key.
3. **Wide partition:** a partition holds too many rows/bytes, making reads, compaction, or repair expensive.

They can occur together, but they are not synonymous.

### 16.2. Diagnostic Sources

Depending on Cassandra version and drivers, you can use:

```text
nodetool status
nodetool tablestats
nodetool tablehistograms
nodetool tpstats
nodetool compactionstats
```

These help inspect ring health, table data, partition/cell size distributions, thread-pool pressure, dropped tasks, and compaction backlog.

Some versions include **top-partitions/partition sampling** via appropriate commands. Check version support and overhead; do not assume every command exists in every release.

### 16.3. Query Tracing and Driver Metrics

Cassandra supports tracing for certain operations depending on product capabilities. Drivers expose metrics for request latency, connections, retries, and speculative executions.

When a hot partition is suspected:

- Check the primary/partition key being used.
- Check RF and consistency level.
- Check coordinator/replica selection.
- Are reads fetching many clustering rows or one row?
- Are there tombstone scans or wide partitions?
- Is there compaction/GC pressure on the token owner node?
- Is one partition receiving far more requests than others?

### 16.4. A Partition-Targeted Query Can Still Be Hot

Example schema:

```sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY ((tenant_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC);
```

Query:

```sql
SELECT order_id, created_at, status
FROM orders_by_tenant
WHERE tenant_id = 'T01'
LIMIT 20;
```

This may be a valid access pattern, yet if T01 has millions of orders or receives 60% of requests, that partition can grow too large or too hot.

### 16.5. Time Bucketing

One option:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    order_day date,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC);
```

This bounds partition size per day, but:

- Queries spanning a month must read multiple partitions.
- The current day for a large tenant can still be hot.
- Additional write buckets may be needed.
- Global sorting across buckets requires merging.
- Retention/TTL/compaction must be explicitly designed.

### 16.6. Vnodes Do Not Automatically Solve Hot Partitions

Vnodes help distribute token ranges and support scaling/balancing in many topologies, but **a single logical partition key is not automatically split into independent write streams just because nodes own multiple vnodes**.

When a key is hot, adding nodes may not divide the same critical section; you must examine data modeling, bucketing, and business semantics.

## 17. Redis Cluster: Distinguishing Hot Keys, Big Keys, and Hot Slots

Redis Cluster distributes keys by hash slots. A hotspot can be:

- A key read/written tens of thousands of times per second.
- A hash slot containing many hot keys.
- A node owning slots whose combined traffic is too high.
- A **big key** causing slow command execution or serialization.
- A Lua script or command blocking the event loop for a long time.
- Skewed client pipelining or connection routing.

### 17.1. Big Key Is Not the Same as Hot Key

```text
Key A = 20 MB, read once/day
Key B = 500 bytes, read 50,000 times/second
```

A is a **big key**; B is a **hot key**. They require different remedies.

### 17.2. Reference Commands and Tools

Depending on Redis version, configuration, and permissions:

```text
INFO
INFO commandstats
SLOWLOG GET
LATENCY DOCTOR
CLUSTER SLOTS
```

Redis CLI provides discovery modes such as `--bigkeys` or `--hotkeys` under suitable conditions; for example, hot-key sampling requires compatible eviction/frequency metadata settings (typically LFU) and carries overhead. Do not treat a single scan as an exhaustive measurement.

### 17.3. Key Access Patterns and Cache Stampede

A cache key for a landing page:

```text
landing:campaign:P100
```

has a 60-second TTL. When it expires, thousands of requests miss simultaneously and call the database:

```text
Cache hit -> fast
TTL expiry -> many simultaneous misses
Database receives burst for same key
```

This is a **cache stampede** that creates hot reads on the origin, even though the Redis key itself normally serves quickly.

Mitigations:

- Single-flight request coalescing.
- TTL jitter to avoid simultaneous key expirations.
- Stale-while-revalidate if data freshness allows.
- Cache pre-warming.
- Rate limiting/backpressure.
- Revision-aware invalidation.

Never use stale cache data to authorize permissions or verify inventory if invariants forbid it.

### 17.4. Hash Tag Co-Location Can Create Hotspots

Redis hash tags can place related keys in the same slot:

```text
cart:{tenant:T01}:head
cart:{tenant:T01}:items
```

This supports multi-key operations, but if all data for a large tenant lands in the same slot, the node owning that slot can become hot.

Splitting keys across multiple slots reduces concentration, at the cost of restricting multi-key operations and potentially requiring application-level merging and revised consistency design.

## 18. Elasticsearch/OpenSearch: Hot Search Shards and Merges

A search cluster can become skewed due to:

- Indexing concentrated on the current index's shards.
- A tenant/query filtering down to a subset of shards.
- Global searches fanning out across many shards.
- Large aggregations or high-cardinality fields.
- Query cache, fielddata, or global ordinals pressure.
- One shard holding significantly more documents.
- Segment merges/refreshes, disk I/O, or heap pressure.
- Coordinating search nodes having to merge top-K results or aggregations.

### 18.1. Observation Endpoints

Common APIs depending on version:

```http
GET /_cat/shards?v
GET /_nodes/stats
GET /_nodes/hot_threads
GET /_cluster/health
```

For profiling a query:

```json
{
  "profile": true,
  "query": {
    "term": {
      "tenantId.keyword": "T01"
    }
  }
}
```

Profiling gives execution insights where supported, but adds overhead and does not necessarily cover full network/queue/fetch latency; do not enable it broadly on production traffic.

### 18.2. Search Slow Logs

Search slow logs help locate:

- CPU- or IO-heavy query shapes.
- Expensive aggregations.
- Search vs. fetch phases.
- Involved indexes/shards.

Correlate with node stats, heap, GC, disk pressure, and API traces to determine the **root cause**. A slow query appearing on a hot shard does not prove that query caused the problem; it may simply be a victim of already saturated resources.

### 18.3. Top-K and Group Aggregations

A `size:20` search across an entire index can require every shard to return candidates for the coordinator to merge. A `terms` aggregation over top buckets can create memory pressure; depending on settings and term distribution, per-shard candidate pruning can also affect the accuracy of global top buckets.

If a dashboard repeatedly computes system-wide groupings, consider rollups/transforms/read models rather than making search shards recompute everything on every page load.

### 18.4. Excessive Shard Counts Also Carry Costs

Increasing shard count to “spread load” can:

- Increase search fan-out.
- Increase metadata/heap and shard management overhead.
- Increase concurrent merge streams.
- Increase recovery time and routing work.

Choose shard size and count based on workload, index lifecycle, and real data. **More shards do not guarantee faster index-wide queries.**

## 19. Hot Reads and Hot Writes Require Different Remedies

### 19.1. Hot Read

Example:

```text
GET /products/P100
60,000 requests/s
Data changes only once every 10 minutes
```

Priority options:

- Cache near clients/regions, or CDN where appropriate.
- Cache warming.
- Request coalescing.
- Read replicas with appropriate consistency levels.
- Response compression and field projection.
- Rate limiting against abnormal traffic.

If a product has price/stock changing every second, separate slowly changing fields from **authoritative/freshness-sensitive** fields.

### 19.2. Hot Write

Example:

```text
UPDATE stock:P100
8,000 conditional writes/s
```

Caching does not solve write contention at the source. Options:

- Optimize into a single atomic conditional operation rather than a chain of multiple commands.
- Cut pointless retries.
- Admission control / per-key queueing.
- Batching/aggregation if semantics permit.
- Escrow/quota allocation across shards or workers.
- Separating owners or resource models if the business allows.

**Do not split a single balance or inventory into N counters and sum them blindly while violating invariants.**

### 19.3. Mixed Read/Write

An item updated continuously and read everywhere can cause a cache invalidation storm. Balance:

- Freshness contract.
- Write frequency.
- Cache TTL/invalidation.
- Read path.
- Replication lag.
- Cache miss rate as write rate rises.

There is no single TTL suitable for all data.

## 20. Hot Keys Caused by Contended Business Operations

Some hotspots not only burn CPU but also **create logical contention**.

For example, many workers concurrently update:

```json
{
  "sku": "P100",
  "available": 15,
  "version": 42
}
```

All read version 42 and attempt CAS. One actor succeeds; the others conflict.

Metrics may show:

```text
conditional_write_conflict_rate rising
CAS_retry_attempts rising
requests_per_key rising
p99 rising
actual successful writes not rising proportionally
```

Adding read replicas or expanding the connection pool **does not directly allow more CAS operations on the same item to succeed simultaneously**.

### 20.1. Distinguish Conflicts from Throttles

- **Conflict:** the operation is rejected because a business condition or version is no longer valid.
- **Throttle:** the engine rejects/limits due to capacity or rate limits.
- **Timeout:** no result before the deadline; commit outcome may be unknown.
- **Transaction abort:** the transaction is aborted due to conflict or other reasons.

Do not lump them all into a single `db_errors_total` counter and apply identical retry logic.

### 20.2. Retry Storms Make Hot Keys Even Hotter

If every conflicted request retries 10 times, 1,000 business requests can generate many thousands of database operations while producing few successes.

You need:

- Bounded retries.
- Backoff/jitter where appropriate.
- Re-reading current state rather than writing values computed from stale snapshots.
- Early rejection when out of stock.
- Per-key queueing/throttling.
- Idempotency for requests resent after timeouts.

### 20.3. Per-Key Queues Do Not Automatically Provide Durability or Exactly-Once Semantics

Serializing commands by SKU through a single consumer can reduce concurrent CAS failures, but you must still design for:

- Multiple producers.
- Consumer crashes/rebalances.
- Duplicate messages.
- Per-key event ordering.
- Idempotency and result lookup.
- Backpressure and queue depth.
- Processing quotas for hot keys.

A queue can shift a hotspot from the database into a **single-consumer backlog**. Measure total latency from queue entry to database commit.

## 21. Query Patterns That Can Cause Hotspots

### 21.1. Low-Cardinality Shard Keys

Suppose sharding/routing relies primarily on:

```text
status = PENDING | PAID | CANCELLED
```

Only a few values cause heavy concentration, especially when most records share one status.

Choose a key with suitable cardinality and distribution that also supports query targeting.

### 21.2. Monotonically Increasing Shard Keys

```text
createdAt = 10:00:01
createdAt = 10:00:02
createdAt = 10:00:03
...
```

Range sharding by timestamp can funnel all new writes to the tail end of the key space. Evenly distributed historical data does not eliminate a **latest-range hotspot**.

### 21.3. An Extraordinarily Large Tenant

Sharding by `tenantId` works well for single-tenant queries. Yet a tenant T01 generating 60% of traffic can concentrate reads/writes onto a single shard or narrow set.

You may need tenant buckets, workload splitting, or dedicated placement, trading off the cost of merging buckets on reads.

### 21.4. Queries Omitting the Shard Key

```javascript
db.orders.find({
  status: "PAID"
});
```

When the router cannot target, the query may scatter across every shard. If run many times per second, **every shard** can run hot simultaneously.

This can be mistaken for “not enough nodes,” whereas the primary fix lies in **access patterns and indexes/read models**, not simply raising shard count.

### 21.5. Post-Scan Filtering

In some NoSQL APIs, filters are applied after reading/scanning items; an endpoint returning 20 items does not mean the engine only processed 20 items.

Inspect items scanned, read capacity, and filter selectivity—not just response size.

## 22. Hot Indexes Even When Base Data Is Balanced

A single write can update multiple indexes. For example:

```text
Base PK: ORDER#<randomOrderId>
GSI PK: STATUS#PAID
```

The base table distributes well via random order IDs. Yet every newly PAID order funnels into the same GSI PK.

Symptoms:

- Base write distribution is fairly uniform.
- Index-specific throttling/latency rises.
- GSI replication/visibility lag increases.
- `UpdateOrderStatus` slows down while `GetOrderById` stays normal.

### 22.1. Remediation Approaches

- Add a bucket suffix to the index key.
- Choose a different GSI access pattern.
- Use read models bucketed by time/region/tenant.
- Reduce write amplification / unused indexes.
- Separate analytics from operational indexes.

Trade-off: reading `all PAID orders` requires querying multiple buckets and merging. **Write sharding shifts part of the cost onto read fan-out.**

### 22.2. Distinguish Index Issues from Source Issues

An eventually consistent index can lag even after the source commits properly. If an API relies on an index as the source of truth to check whether an order exists or permissions were updated, that is also a consistency-contract issue, not just a performance issue.

## 23. When Balancing Storage Fails to Balance Throughput

A balancer typically evaluates:

- Data size.
- Partition/chunk counts.
- Range placement.
- Per-node load or engine-specific policies.

Yet two shards each holding 100 GB:

```text
Shard A: 100 GB old history, 100 reads/s
Shard B: 100 GB hot SKU, 20,000 writes/s
```

carry completely different loads.

### 23.1. What Can Rebalancing Accomplish?

If the hotspot comprises **many independent keys/partitions**, moving some partitions to other nodes can spread the load.

If the hotspot is **a single logical key**, moving it usually only changes which node gets hot; the key still bears the same request rate.

### 23.2. Rebalancing Has Short-Term Costs

Data migration can increase:

- Network traffic.
- Disk reads/writes.
- Compaction.
- Cache misses.
- CPU/coordination overhead.
- Tail latency.

Do not conclude “the rebalance caused the outage” merely because two events overlap; compare before/after metrics and the migration timeline. At the same time, avoid triggering major resharding mid-incident without a rollback plan.

### 23.3. Replication and Leadership Distribution

A read-heavy replica can run hot due to routing policies even when data has multiple copies. Analyze:

- Which replica serves reads?
- Does the primary/leader take all writes?
- Read preference/locality.
- Replica lag.
- Failover/routing caches.
- Whether one node holds too many shard leaders.

A hot node does not necessarily hold more bytes; it may be acting as **leader/coordinator** for most of the traffic.

## 24. Capacity, Autoscaling, and Local Limits

A cluster with 50% unused total capacity **does not guarantee headroom for every request**.

Limits exist at multiple scopes:

```text
Per item/key
Per logical partition
Per physical partition
Per shard
Per node
Per region
Per service account/table/index
Per connection pool
Per customer quota
```

### 24.1. Autoscaling May Not Fix a Hot Key

If load spreads evenly, adding nodes/capacity raises aggregate throughput. If all requests update one key, they can still serialize or conflict at a single decision point.

Adding 10 nodes without changing the data model may make average capacity look emptier while **hot-key p99 barely improves**.

### 24.2. Headroom Must Be Calculated Against the Hottest Node

Instead of looking only at:

\[
\text{AverageUtilization}=40\%
\]

look at:

\[
\text{MaxUtilization}=\max_i \text{Utilization}_i
\]

One shard at 98% busy alongside seven shards at 30% busy is not “everything is safe.”

Still, a single CPU core at 98% does not prove database saturation if work is blocked on IO/locks; inspect multiple resources together.

### 24.3. Managed Service Quotas

With managed NoSQL services, you can encounter rate limits, provisioned/on-demand capacity ceilings, partition throughput limits, or service quotas. Read **throttle reasons and per-table/index/partition metrics**, rather than inferring from a single total WCU figure.

Product limits evolve over time; this lesson focuses on diagnostic methodology rather than assuming fixed physical limits across all versions.

## 25. Counters, Leaderboards, and Hot Aggregates

Some schemas naturally create a concentrated key:

```text
global:pageViewCount
global:activeUsersCount
leaderboard:today
inventory:P100
```

### 25.1. Counters Can Be Sharded If Business Semantics Allow

If an approximate or eventually consistent view count suffices:

```text
viewCount:P100:bucket0
viewCount:P100:bucket1
...
viewCount:P100:bucket15
```

Each request picks one bucket. Reads sum the buckets or query a materialized aggregate.

Consider:

- Event idempotency/duplication behavior.
- Merge method.
- Update latency.
- Exact vs. approximate values.
- The difference between *counting raw events* and *counting unique users*.

### 25.2. Inventory Is Not an Arbitrary Counter

With limited stock of 10, you cannot simply create 16 buckets each seeing 10 and decrement concurrently, as reservations could exceed the total stock.

Splitting write load requires **quota escrow/reservation allocation** or an arbiter protecting the total resource. A per-SKU queue can serialize writes, though latency will depend on backlog depth.

### 25.3. Leaderboards

A single sorted set receiving millions of updates can become a hotspot. Per-region/per-bucket partial boards can be merged, but if **exact real-time top-K** is required, you must prove the candidate-selection algorithm cannot omit a global winner.

Do not take local top-K values of distributed group sums without accounting for a group that contributes modestly on every shard yet ranks highest once merged.

## 26. Caching to Mitigate Hot Reads: Right Data, Right Conditions

### 26.1. Overall Cache Hit Ratio Can Mislead

```text
Overall API cache hit ratio: 95%
Endpoint /products/P100 hit ratio: 10%
```

Endpoint P100 can still push heavy read traffic to the database. Track hits/misses by route, resource class, and time window—not necessarily using raw keys as metric labels.

### 26.2. Request Coalescing

If 1,000 requests simultaneously miss cache key P100, a single-flight mechanism can:

1. Send one request to the origin.
2. Have remaining requests wait or receive stale data if permitted.
3. Share the populated cache result.
4. Enforce timeouts and failure policies so waiting requests do not hang indefinitely.

### 26.3. TTL Jitter

If many hot keys share the exact same TTL, they can expire together. Adding jitter within an acceptable tolerance spreads refresh timing.

Do not apply long TTLs to sensitive data like permissions or inventory without a proper invalidation/revalidation contract.

### 26.4. Cache Invalidation

When an origin write succeeds while stale cache remains, users can observe stale values. Control:

- Event ordering.
- Cache versions.
- TTL.
- Delete/invalidate races.
- Read-your-writes guarantees.
- Invalidation retries.

Reducing hot reads at the cost of breaking freshness contracts can create harder business bugs than the original problem.

## 27. Write Aggregation and Batching: Benefits and Risks

If multiple events can be combined:

```text
1,000 increments -> 1 batch increment(+1000)
```

this can cut operations on a hot key. Requirements:

- Same intent and additive unit.
- No requirement for immediate per-event ACK.
- Duplicate events handled properly.
- Durable buffering if event loss is unacceptable.
- Flush interval accounted for in the latency contract.
- Backpressure when downstream slows down.

### 27.1. Do Not Unconditionally Batch Independent State Transitions

Two operations:

```text
ReserveStock(4)
CancelReservation(4)
```

cannot be arbitrarily netted to 0 if user confirmations, state ordering, or external side effects have already occurred.

Batching must preserve business semantics, not just lower database QPS.

### 27.2. Observe Queue Delay

An API may return `202 Accepted` in 15 ms while the job sits queued for 5 minutes before committing. That is not a “15 ms end-to-end latency” for the reservation.

Measure:

```text
request -> accepted
accepted -> queued
queued -> processing
processing -> committed
committed -> client observed
```

And define clearly when the operation counts as **COMPLETED**.

## 28. A Java Example: Instrumenting Operations Without Label Explosion

Suppose you use Micrometer in a Java service. You can instrument operation counts and latency along bounded-cardinality dimensions:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.Callable;

public final class MeasuredRepository {
    private final MeterRegistry registry;

    public MeasuredRepository(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(
            String operation,
            String shardGroup,
            Callable<T> action) throws Exception {

        // Only accept operation/shardGroup from a managed
        // value set; never pass raw userId, SKU, or URL.
        Timer.Sample sample = Timer.start(registry);
        boolean success = false;

        try {
            T result = action.call();
            success = true;
            return result;
        } finally {
            String outcome = success ? "success" : "failure";

            Timer timer = Timer.builder("app.db.operation")
                .tag("operation", operation)
                .tag("shard_group", shardGroup)
                .tag("outcome", outcome)
                .register(registry);

            sample.stop(timer);

            Counter.builder("app.db.operation.calls")
                .tag("operation", operation)
                .tag("shard_group", shardGroup)
                .tag("outcome", outcome)
                .register(registry)
                .increment();
        }
    }
}
```

This code illustrates **cardinality-controlled instrumentation**, not a complete production library:

- `operation` and `shardGroup` must be validated/normalized against a small set.
- The timer wraps `action`, which may include network/retry/pool wait time; add inner spans to break those down.
- Do not conflate `conflict`, `timeout`, and `throttle` under a single `success` boolean; map result types explicitly to a bounded set of outcomes.
- Configure histogram/SLO buckets if computing p95/p99 from metrics.
- Never register new meters with raw SKU or tenant IDs per request.

### 28.1. Instrument Retries Separately

A conflict event may not be a “server error,” yet it remains a contention signal. Record:

```text
app_db_retries_total{operation="reserve",reason="version_conflict"}
app_db_retries_total{operation="reserve",reason="timeout"}
```

Define only low-cardinality, useful reason categories. Separating retries by reason shows whether a hot key reflects logical contention or infrastructure failure.

### 28.2. Correlation IDs

Traces and logs use request IDs or trace IDs to link spans, but never put raw IDs into metric labels. Correlation IDs belong **in logs/traces** with appropriate retention and access controls.

## 29. Dashboard Example: Viewing Metrics in the Same Time Window

A useful incident dashboard places panels side by side:

```text
[1] API requests/s by operation
[2] API p50/p95/p99 by operation
[3] Error, timeout, throttle, CAS conflict rates
[4] DB read/write ops and bytes by shard
[5] CPU/IO/queue/GC by node
[6] Cache hit/miss by route
[7] Query fingerprints by total cost
[8] Top-key sketches / contributor statistics
[9] Replica lag / index backlog
[10] Timeline of deploy, campaign, rebalance, failover
```

### 29.1. Illustrative PromQL: Busiest Shards

If the application actually exports the `db_write_requests_total` counter with a `shard` label:

```promql
topk(
  5,
  sum by (shard) (
    rate(db_write_requests_total[5m])
  )
)
```

### 29.2. Illustrative PromQL: Max-to-Average Ratio

```promql
max(
  sum by (shard) (
    rate(db_write_requests_total[5m])
  )
)
/
avg(
  sum by (shard) (
    rate(db_write_requests_total[5m])
  )
)
```

Comparisons are meaningful only if shards are observed at the same scope, in the same units, and with roughly equal capacity; new shards or missing samples must be handled explicitly.

### 29.3. Illustrative PromQL: Share of Load on the Hottest Shard

```promql
max(
  sum by (shard) (
    rate(db_write_requests_total[5m])
  )
)
/
sum(
  rate(db_write_requests_total[5m])
)
```

If metrics only count writes from instrumented shards, the result reflects share within the **instrumented subset**, not necessarily all real traffic. Verify coverage and label transformations.

### 29.4. Compare Against Latency and Errors

Observe:

```text
write skew ↑
write p99 ↑
conditional conflicts ↑
db timeout ↑
```

over the same window. If skew increases while p99/errors stay flat and utilization still has headroom, early alerting or capacity planning may suffice without immediate schema changes.

## 30. Case Study 1: Flash Sale on a Single SKU

### 30.1. Timeline

```text
09:58  Baseline traffic 2,000 req/s
10:00  Marketing push for SKU P100
10:01  ReserveStock 9,000 req/s
10:02  Conditional conflicts up 12x
10:02  Shard-03 write queue high
10:03  ReserveStock p99 = 1.2 s
10:05  Client retries further amplify DB load
```

### 30.2. Evidence

- Metrics confirm which API is affected.
- Traces show repeated retries of `reserveStock`.
- Top-key analysis shows `P100` accounts for a large share.
- Shard mapping places P100 on Shard-03.
- Query plans show a single-item conditional update, not a Scan.
- Resource queues/locks/CAS conflicts rise on that target.

Reasonable hypothesis: **high write contention on a single resource**, not uniform capacity exhaustion.

### 30.3. Short-Term Mitigation

- Cap unbounded retries; distinguish out-of-stock from conflicts.
- Per-SKU rate limiting/admission control.
- Limit concurrent mutations.
- Use idempotency keys.
- Optimize conditional updates to minimize round trips.
- Optionally queue per SKU if the business accepts PENDING status and backlogs.

### 30.4. Long-Term Design

- Safe reservation/quota model for flash sales.
- Split stock into escrow quotas while protecting total stock.
- Size serving capacity for the hottest SKU.
- Run skewed load tests prior to campaigns.
- Design UX for out-of-stock and in-progress states.

### 30.5. Common Wrong Moves

**Wrong:** splitting `stock=10` into 16 counters where each starts at 10 and sums later. This allows overselling.

**Wrong:** adding read replicas without reducing write contention on the item.

**Wrong:** immediately retrying every conflict, multiplying DB operations.

## 31. Case Study 2: Shard Key by Creation Time

A logs collection uses a monotonically increasing shard key `createdAt`. After a deploy doubles ingest rate:

```text
Shard A: 12 GB old data; low write QPS
Shard B: 14 GB old data; low write QPS
Shard C: 13 GB new data; very high write QPS
```

Storage is fairly balanced, yet Shard C repeatedly hits CPU/IO ceilings.

### 31.1. Hypothesis

Every new insert falls into the latest key range, so the router sends writes to one range/shard. Ascending indexes in some engines can also concentrate writes on a single region/leaf of the data structure.

### 31.2. Investigation

- Compare shard-key distribution against write arrival timestamps.
- Inspect per-shard insert QPS.
- Inspect routing/chunk ranges.
- Compare `createdAt` against other dimensions.
- Rule out Shard C compaction/IO as the primary cause.
- Check for a coinciding hot tenant or batch job.

### 31.3. Design Options

- Hash/bucket part of the shard key to spread writes.
- Time bucket + hash suffix.
- Partition by tenant/region if access patterns allow.
- Use a read model for timeline queries that merge across buckets.
- Bound bucket count and build keyset cursors.

Trade-off: querying “the 20 newest logs system-wide” requires scattering/merging across buckets; the design must balance **write distribution against read fan-out**.

## 32. Case Study 3: A Tenant Causing Noisy Neighbor

A multi-tenant application shards by `tenantId`. Tenant T01 runs a large import:

```text
T01: 68% write requests
T02..T500: 32% write requests
```

Other tenants sharing the same shard/node with T01 begin slowing down.

### 32.1. Finding the Cause

- Segment metrics by tenant tier instead of all raw tenant IDs.
- Use authorized sampled tenant mappings to isolate T01.
- Identify affected collections/tables.
- Compare latency for other tenants on the same host vs. other hosts.
- Check batch/import frequency, write size, and index cost.

### 32.2. Options

- Per-tenant rate limiting/fair queuing.
- Batch ingestion with backpressure.
- Dedicated partition/shard for large tenants if supported.
- Bucket large tenants and merge in the application per API contract.
- Tier-specific capacity and quotas.

Do not silently degrade other tenants just because one large tenant runs an unexpected workload. At the same time, do not expose raw tenant IDs in metric labels if cardinality or privacy is uncontrolled.

## 33. Case Study 4: A Dashboard Query Heating Up the Whole Cluster

A dashboard runs every 5 seconds:

```text
GROUP BY categoryId
ORDER BY SUM(revenue) DESC
LIMIT 10
```

on orders sharded by tenant. The query lacks a shard key filter and scans millions of orders.

Metrics:

```text
shards_contacted_per_query = 64
documents_examined high
network egress rising
coordinator merge CPU/heap high
p99 of many unrelated APIs also rising
```

This is not a hot key. It is an **expensive scatter–gather query** loading the entire cluster.

### 33.1. Remediation

- Reduce polling frequency or define a refresh contract.
- Precompute hourly/daily category revenue.
- Use CDC/streaming rollups with idempotency.
- Run analytics on a read model/warehouse.
- Cache results with watermarks/SLOs.
- Restrict time/tenant scope for interactive queries.

### 33.2. Correctness Watchouts

Do not fetch “local top 10 categories” from each shard and sum them blindly: a category with moderate revenue across many shards can be the global winner yet be pruned on every individual shard.

If using approximate Top-K, establish an algorithm/error contract; if financial reports require exact figures, use exact merging or proper snapshots.

## 34. Distinguishing Hotspots from Other Issues

### 34.1. Cluster-Wide Capacity Saturation

All shards sit at 95% CPU, queues are long, and traffic grows uniformly. This may be **overall capacity exhaustion**, not skew. Horizontal scaling or index optimization is more useful than splitting a key.

### 34.2. Disk Compaction or Checkpointing

One shard shows high p99 and elevated CPU/IO even though request load has not increased. Compaction, checkpointing, repair, or flushing may be responsible. Inspect background-task metrics before changing the shard key.

### 34.3. JVM GC Pauses

One node slows down across multiple operations, GC pauses rise, and request QPS is not skewed. This may be memory pressure, allocation rate, or heap tuning—not a hot partition.

### 34.4. Network/Region Locality

An API in Region B reads from a leader in Region A over WAN. p99 rises across many shards simultaneously while per-key load is unchanged. Inspect network RTT, read preference, and leader locality rather than assuming shard distribution is wrong.

### 34.5. Client-Side Connection Pool

Database server time is low, while app connection wait time is high. The bottleneck lies in the client pool or excessive concurrency. Increasing shard count will not fix it directly.

### 34.6. Locks Outside the Database

A `synchronized` block or distributed lock guarding every `ReserveStock` request can serialize the entire service. Traces show app lock waiting while DB QPS stays modest. The hotspot lives in the lock design, not the NoSQL partition.

### 34.7. Replica Lag

A follower/secondary returns stale data or applies logs slowly. Users see outdated data even though shard QPS has not risen. Check replication lag/ACK policy and read routing rather than rushing to change the partition key.

## 35. When to Add Nodes vs. When to Change the Data Model

| Finding | Add Nodes/Capacity | Change Shard Key/Bucketing | Cache/Read Model | Watchout |
| --- | --- | --- | --- | --- |
| Even load, all nodes near limits | Can help | Not necessarily needed | Depends on query | Check workload cost |
| Single hot item write contention | Little direct effect | Only if semantics allow | Cache won't solve writes | Atomic invariants |
| Hot tenant with many keys | Helpful if partitions split | Helpful | Helps reads | Merge/read fan-out |
| Single hot read key | Replicas/cache can help | Probably unnecessary | Usually worth considering | Freshness |
| Latest-range hotspot | Adding nodes may not fix | Hash/bucket often worth evaluating | Timeline read model | Query routing |
| Expensive cluster-wide scatter query | Can add capacity | Redesign query/data | Materialized analytics | Snapshots/exactness |
| Hot GSI partition | Raising total table capacity may fail | Bucket GSI key | Alternative read model | Eventual consistency |
| Compaction/GC bottleneck | Depends on resource | Not the first fix | Does not address root cause | Storage/heap tuning |

No single column is a default answer. Choose solutions after modeling **exhausted resources, load-generating keys/queries, and invariants**.

## 36. Setting Actionable Alerts

An alert based solely on:

```text
CPU > 70%
```

can fire many false positives or miss a hot key hitting throughput ceilings long before CPU climbs high.

### 36.1. Composite Alerts

Conceptual example:

```text
ALERT PotentialHotShard
WHEN
  shard_write_skew_ratio > baseline_threshold
AND
  (shard_queue_wait_p99 > SLO_budget
   OR shard_throttle_rate > threshold)
FOR 5 minutes
```

These fields are alert pseudocode, not runnable PromQL.

### 36.2. Distinguish Early Warnings from Incidents

**Early warning:**

- Skew rises clearly above baseline.
- Hot-key share grows.
- One shard's utilization climbs.
- SLO is not yet violated.

**Incident:**

- p99/errors/throttles impact users.
- Queues/backlogs keep growing.
- Deadline misses and unknown outcomes occur.
- Incident requires rate limiting/backpressure.

Adjust thresholds for traffic seasonality and capacity instead of hardcoding one absolute number across all shards.

### 36.3. Alerts Should Point to Next Diagnostic Steps

A good alert includes:

- Operation/time window.
- Affected shard/region.
- Top query fingerprints.
- Latency/error correlations.
- Dashboard link.
- Read-only investigative steps.
- Access controls and PII handling rules.

Never emit raw user IDs or query payloads into public alert channels.

## 37. Testing Causality Instead of Settling for Correlation

Hypothesis:

> “SKU P100 is making Shard-03 hot.”

Gather supporting evidence:

1. The P100 campaign started right as Shard-03 QPS jumped.
2. Top-key sampling shows P100 accounts for most writes.
3. Routing maps P100 onto Shard-03.
4. Traces show ReserveStock p99 comes from conditional updates on Shard-03.
5. CPU/queues/conflicts on Shard-03 spiked at the same time.
6. Controlled throttling of P100 traffic reduces pressure.
7. Other query shapes do not explain the bulk of the load increase.

The more independent lines of evidence, the stronger the hypothesis. Still, real incidents often involve overlapping changes (campaigns, deploys, compaction). Do not claim absolute causality from a single chart line.

### 37.1. Is a “Slow Query” the Cause or a Victim?

A normally 20 ms query can take 500 ms when the node is queued behind another hot key. Optimizing that innocent query while ignoring the underlying hotspot may yield no improvement.

Cross-check:

- Server CPU/IO time.
- Queue wait.
- Query execution plan and examined counts.
- Request arrival volume.
- Resource timing before/after the spike.

### 37.2. New Deploys Can Alter Query Shapes

A small code change such as dropping a `tenantId` filter can turn a targeted query into a scatter query. API QPS stays flat, yet each request hits 40 shards instead of 1.

Metrics:

```text
http_rps: unchanged
shards_contacted_per_request: jumped 1 -> 40
cluster-wide db read ops: sharp increase
p99: rising
```

This is **fan-out amplification**, not increased user traffic.

## 38. Skewed Load Testing to Reproduce Hotspots

Uniform load tests with random keys can look great while failing to reproduce production, where one SKU or tenant dominates traffic.

### 38.1. Three Distribution Shapes

**Uniform:**

```text
Every key receives nearly equal probability
```

**Zipf-like:**

```text
A few keys are very popular; the rest are rarely accessed
```

**Flash sale:**

```text
During a short window, 60–90% of traffic concentrates on a single key
```

Percentages are illustrative only; derive real distributions from anonymized production traffic/traces.

### 38.2. Workload Matrix to Test

| Scenario | Read/Write | Key Distribution | Goal |
| --- | --- | --- | --- |
| Baseline | 80/20 | Uniform | Cluster-wide capacity |
| Hot read | 95/5 | Top 1 key takes 70% reads | Cache/replica pressure |
| Hot write | 20/80 | Top 1 key takes 50% writes | Contention/conditional conflicts |
| Tenant skew | 50/50 | One tenant takes 60% | Noisy neighbor |
| Time-range hotspot | 10/90 | Monotonic IDs/timestamps | Range-shard pressure |
| Query fan-out | Read | Every query hits all shards | Coordinator/merge |
| Cache stampede | Read | Synchronized TTL expiry | Origin burst |
| Retry storm | Mixed | Inject timeouts | Amplification, idempotency |

Never sign off on flash-sale readiness using only a uniform distribution test.

### 38.3. Measure the Right Variables

- Achieved throughput, not merely offered load.
- Success/error/conditional conflict rates.
- p50/p95/p99 and deadline misses.
- Hot-key/partition rate.
- Max/median shard utilization.
- Queues/backlogs and retries.
- CPU/IO/memory/GC.
- Consistency/invariant violations.
- Cost per successful business operation.

### 38.4. Controlled Testing

Run load/stress/fault-injection tests only in approved environments with isolation, load caps, and rollback. Never inject flash-sale traffic or network faults in production outside a formal chaos/testing program.

## 39. Step-by-Step Hotspot Diagnostic Runbook

### Step 1 — Identify User Impact

Record exact affected endpoints, regions, error rates, and p99 latency. Do not start from a cluster-wide CPU dashboard and guess.

### Step 2 — Lock Down the Time Window

Mark campaign launches, deploys, batch jobs, cache expiries, rebalances, and failovers. Pull metrics before, during, and after the spike.

### Step 3 — Separate Reads, Writes, Indexes, and Background Work

Inspect database operations, scanned bytes, index updates, compaction/GC, and replica ACKs. Never lump everything into “DB traffic.”

### Step 4 — Compare by Node/Shard/Partition

Calculate max/avg, top1 share, p95/p99, queues, and throttling; determine whether **a small subset is hot** or the whole cluster is out of capacity.

### Step 5 — Find Query Fingerprints

Use sampled logs/traces, profiler data, and execution plans. Sort by total cost, frequency, errors, and tail latency.

### Step 6 — Identify Top Logical Keys Under Access Control

Use contributor analytics, key sampling, or bounded sketches; never put raw keys into unbounded metric labels.

### Step 7 — Map Keys/Queries to Shards/Indexes/Replicas

Verify routing, shard keys, index keys, partition placement, and leader locality. Confirm the suspect actually touches the saturated resource.

### Step 8 — Separate Symptoms from Root Causes

If DB server time is low while pool wait is high, fix client pools/rate limits first. If background compaction coincides with the spike, do not rush into resharding.

### Step 9 — Choose Safe Load Shedding

Short-term mitigations include rate limits, backpressure, bounded retries, caching/coalescing, pausing batch jobs, or cutting fan-out. Do not weaken consistency for critical operations without changing the business contract.

### Step 10 — Design Long-Term Remedies

Pick indexing, shard-key redesign, bucketing, read models, quota escrow, single-writer workflows, or capacity upgrades based on **hotspot type and invariants**.

### Step 11 — Measure Before and After

Compare equivalent traffic shapes or a valid A/B/canary rollout. Evaluate p99, errors, throughput, cost, max utilization, and successful business operations.

### Step 12 — Document Root Cause and Prevention

Update the query inventory, capacity plan, workload tests, runbook, alerts, and event timeline. Do not declare victory just because CPU dropped if retry backlogs or business failures increased.

## 40. A Diagnostic Report Template

```text
Incident: Inventory reservation latency
Time window: 10:00–10:15 UTC+7
User impact:
  ReserveStock p99 1.2s; timeout 4.5%
  Other endpoints mostly unaffected

Traffic:
  ReserveStock offered RPS up 4.5x
  Retry attempts up 3x

Distribution:
  Shard-03 handled 71% write attempts
  Top logical SKU accounted for 65% sampled attempts

Saturation:
  Shard-03 write queue and conditional conflicts high
  Cluster average CPU only 41%

Evidence:
  Traces show repeated CAS on same SKU
  Key-to-shard routing maps SKU to Shard-03
  No collection scan in this operation
  Index/background task load normal for comparison

Hypothesis:
  Single-key write contention amplified by retries

Immediate action:
  Bound retries; apply per-SKU admission control
  Return precise out-of-stock/conflict responses
  Monitor queue, unknown outcomes and business success

Long-term:
  Evaluate reservation queue/escrow quotas
  Load-test flash-sale distribution

Uncertainty:
  Exact per-key attempt rate is sampled
  Engine-specific per-partition capacity still to confirm

Success:
  p99, timeout and conflict amplification fall
  No overselling or duplicate reservations
```

A strong report states **evidence, hypothesis, level of certainty, and verification plan**. Avoid claiming “we found the hot shard” merely because it stood out on a CPU panel.

## 41. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Average CPU is 40%, so nothing can be bottlenecked.” | A single shard/key/partition can hit its ceiling |
| “The shard storing the most bytes is the hot shard.” | Storage skew and traffic skew are different |
| “A slow shard proves the shard key is wrong.” | Compaction, GC, network, or query shapes may be responsible |
| “With indexes, hotspots can't happen.” | Index keys can also run hot; local indexes don't eliminate fan-out |
| “All requests cost roughly the same.” | Scans, aggregations, CAS, and point gets differ drastically |
| “Adding nodes always fixes a hot item.” | One item can remain a single point of contention |
| “The balancer will automatically split a hot document across shards.” | Rebalancing generally moves ranges/partitions |
| “A hashed shard key is always enough.” | One hot logical key can still concentrate writes |
| “Cassandra vnodes eliminate hot partitions.” | A logical partition can still run hot |
| “DynamoDB adaptive capacity means no more key limits.” | Partition/index limits and workload patterns still matter |
| “A Redis big key is the same as a hot key.” | Size and access frequency are distinct |
| “Redis WAIT or adding replicas reduces write contention.” | Replica ACKs do not make a single update safe for parallel execution |
| “Slow query logs list every load offender.” | Fast yet ultra-frequent queries still cause hotspots |
| “System-wide p99 equals the average of shard p99s.” | Distributions must be merged properly |
| “Not seeing a hot key in a trace sample proves it isn't there.” | Sampling can miss or bias results |
| “Adding userId to Prometheus labels improves debugging.” | Cardinality and privacy issues can trigger a new outage |
| “Equal bytes per shard means equal QPS.” | Writes can funnel into the latest range |
| “Caching solves all hot writes.” | Caches mainly serve reads; writes still require an atomic source |
| “Lowering consistency level is a free optimization.” | It can break durability/read guarantees |
| “Splitting stock into random counters is always safe.” | Total quotas/reservations must be protected |
| “Retries always reduce errors.” | Retry storms multiply load and risk duplicate side effects |
| “GSIs are read-only paths.” | GSIs incur write maintenance and can throttle |
| “Even traffic means no workload skew.” | Query costs can still be heavily skewed |
| “Top-key sampling is always exact.” | Subject to bias, sample rates, and sketch error |
| “Metrics rising together prove causation.” | Mapping, traces, and verification experiments are required |
| “Once dashboards have data, no report is needed.” | Scope, explanation, and uncertainty still need documentation |

## 42. Practice Exercises

### Exercise 1 — SkewRatio

Four shards have QPS of 500, 500, 500, and 6,500.

**Question:** What are total QPS, average, max/avg, and top1 share?

**Hint:** Total 8,000; average 2,000; max/avg = 3.25; top1 share = 81.25%.

### Exercise 2 — Storage vs. Traffic Hotspot

Shard A holds 2 TB with 50 reads/s. Shard B holds 10 GB with 8,000 writes/s.

**Question:** Which shard is storage-heavy, and which is traffic-hot?

**Hint:** A is storage-heavy; B is write-traffic hot. Saturation/capacity metrics are still needed to assess user impact.

### Exercise 3 — Average CPU

Out of eight shards, one is at 98% CPU and seven are at 30% CPU.

**Question:** Why is average CPU insufficient to rule out a hotspot?

**Hint:** One shard can be near its ceiling despite a low average. Check max utilization, queues, errors, and p99.

### Exercise 4 — Point Read vs. Scan

Endpoint A executes `GetItem` with an exact PK. Endpoint B scans one million records and filters down to 20.

**Question:** Why is comparing requests/s insufficient?

**Hint:** Endpoint B's per-request cost is far higher; measure items examined, bytes, RCUs, and CPU/IO.

### Exercise 5 — Counter Rates

Two nodes have boot-time write counters of 10 million and 1 million, respectively, where the second node only just started.

**Question:** Can we conclude the first node handles 10x the load?

**Hint:** No. Calculate rate/increase over the same time window and handle resets.

### Exercise 6 — Tail Latency

One shard has p50 = 12 ms and p99 = 1 s; other shards have p99 = 25 ms.

**Question:** Should this shard be investigated as a straggler? Which additional metrics are needed?

**Hint:** Possibly; inspect queues, CPU/IO, GC, network, query shapes, and driver-side latency.

### Exercise 7 — Query Fingerprints

Two requests have different `tenantId` values but share `find({tenantId:?,status:?})`.

**Question:** Why group by fingerprint first?

**Hint:** To understand which query patterns consume resources; then drill down by tenant/key under proper controls.

### Exercise 8 — High-Cardinality Labels

A team wants to emit `db_ops_total{orderId,sku,userId}`.

**Question:** What are the risks?

**Hint:** Time-series explosion, high cost, and PII exposure; use bounded labels plus sampled logs/traces/top-key analytics.

### Exercise 9 — MongoDB Timestamp Shard Key

A collection is range-sharded by `createdAt`; all new inserts go to the shard holding the latest range.

**Question:** Will balancing chunk counts resolve the write hotspot?

**Hint:** Unlikely. Inspect write distribution and evaluate hashing/bucketing/shard-key redesign for the query patterns.

### Exercise 10 — MongoDB Targeted Queries

The shard key is `tenantId`; query A filters on `tenantId`, while query B filters only on `status`.

**Question:** Which query targets fewer shards?

**Hint:** A. A local `status` index on every shard does not make B targeted.

### Exercise 11 — DynamoDB GSI

Base PK is a random order ID; GSI PK is `STATUS#PAID`; millions of orders transition to PAID daily.

**Question:** Where can a hotspot arise?

**Hint:** The GSI partition key/status index; inspect index-specific metrics and bucketed/index designs.

### Exercise 12 — DynamoDB Scan

A Scan with a FilterExpression returns 20 items.

**Question:** Can we assume only 20 items were read?

**Hint:** No. Check scanned count/consumed read capacity; FilterExpression does not replace a key-based Query.

### Exercise 13 — Cassandra Vnodes

One tenant accounts for 60% of writes under partition key T01. The cluster adds vnodes.

**Question:** Does the hot partition disappear automatically?

**Hint:** No. The logical partition key remains concentrated; consider bucketing and consistency.

### Exercise 14 — Redis Big vs. Hot Keys

Key A is 50 MB and read once per hour. Key B is 1 KB and read via GET 20,000 times/s.

**Question:** Which key is big, and which is hot?

**Hint:** A is big, B is hot; each requires a different remedy.

### Exercise 15 — Cache Stampede

A cache key has a 60 s TTL. Upon expiry, 5,000 requests hit the database together.

**Question:** How can this burst be reduced?

**Hint:** Single-flight/coalescing, TTL jitter, pre-warming, or stale-while-revalidate if data semantics allow.

### Exercise 16 — Hot Writes and Retries

1,000 requests attempt CAS on the same item; each retries 10 times with no backoff.

**Question:** Why can total database QPS rise while successful writes fail to scale proportionally?

**Hint:** Conflict amplification/retry storm; apply bounded retries, queues/admission control, and early business rejections.

### Exercise 17 — Hot SKU Inventory

Total stock = 10, and the team wants to split it into 16 counters for parallel writes.

**Question:** What mechanism is required to prevent overselling?

**Hint:** Quota escrow allocation or a single owner/transaction protecting the total; simple counter sharding is insufficient.

### Exercise 18 — Hot Tenant

Tenant T01 generates 70% of traffic, slowing down other tenants on the same node.

**Question:** What mechanisms mitigate noisy neighbors?

**Hint:** Rate limiting/fair queuing, batching controls, dedicated shards/buckets, tier capacity, and monitoring.

### Exercise 19 — Cluster-Wide Search Query

A dashboard scans 64 shards every 5 seconds to aggregate revenue.

**Question:** Is this a hot key or expensive fan-out? How do you reduce load?

**Hint:** Expensive fan-out; apply targeted filters or move to rollups/materialized views/analytics engines.

### Exercise 20 — Top Products

Each shard returns its local top 10 products by revenue, and the merger picks the global top 10.

**Question:** Could this miss a global winner?

**Hint:** Yes, if a product accumulates sales across many shards without making any shard's local top 10.

### Exercise 21 — Pool Wait

Client p99 = 700 ms, DB server execution p99 = 15 ms, pool wait p99 = 620 ms.

**Question:** Should resharding be the first move?

**Hint:** No. Investigate the connection pool, concurrency, retries, and client-side saturation first.

### Exercise 22 — Compaction

Shard-02 shows high CPU/IO and bad read p99 while query QPS hasn't risen; compaction backlog is growing.

**Question:** What should be investigated?

**Hint:** Background compaction/IO, disk pressure, and retention/repair—do not conclude a hot key.

### Exercise 23 — Workload Benchmarks

A uniform load test across 100,000 keys fails to reproduce a production single-SKU flash sale.

**Question:** Which workloads should be added?

**Hint:** Zipf-like/hot-key distributions, flash-sale spikes, timeouts/retries, hot tenants, and concurrent CAS.

### Exercise 24 — Actionable Alerting

A team alerts on `CPU > 70%`, yet hot items are throttled when node CPU is 45%.

**Question:** What is a better alert design?

**Hint:** Per-shard/key-contributor skew combined with throttling, queue depth, p99, and user impact.

### Exercise 25 — Query Shape After Deployment

Before deploy, a query included a `tenantId` filter and hit 1 shard. After deploy, `tenantId` was omitted, hitting 40 shards; HTTP RPS is unchanged.

**Question:** Why did database CPU rise?

**Hint:** Fan-out amplification: each HTTP request generates far more DB operations.

### Exercise 26 — GSI Bucketing

A GSI with `status=PAID` is split into 16 buckets.

**Question:** What are the benefits and read costs?

**Hint:** Better write distribution, but reading all PAID orders requires querying multiple buckets and merging.

### Exercise 27 — Partial Sampling

A 1% trace sample shows no P100 calls, even as shard throttles spike.

**Question:** Can we rule out P100 as a hot key?

**Hint:** No. Sampling can miss or bias data; inspect contributor insights or targeted sampling.

### Exercise 28 — SLOs

SkewRatio increases from 1.5 to 3.0, yet p99/errors remain healthy and spare capacity exists.

**Question:** Is emergency resharding required?

**Hint:** Not necessarily. Emit an early warning, track trends/headroom, and run workload tests and capacity planning.

### Exercise 29 — Cache-Induced Endpoint Slowdown

DB write metrics stay steady, while GET `/product/P100` drives a spike in DB calls after TTL expiry.

**Question:** Which component is likely driving the hotspot?

**Hint:** Cache stampede/hot read; correlate hit/miss metrics and implement request coalescing.

### Exercise 30 — Outcome Classification

Retrying after a timeout risks committing twice, whereas a CAS conflict stems from two competing requests.

**Question:** Can one generic retry policy handle both?

**Hint:** No. Unknown outcomes require idempotency/state lookup; conflicts require re-reading and a business decision.

## 43. Field Checklist for a NoSQL Incident

When triaging an incident, run through these quick checks:

- **User impact:** which endpoints, SLOs, and error rates are affected?
- **Time window:** when did it start, and did a deploy/campaign/cron/rebalance occur?
- **Per-shard metrics:** max/median QPS, bytes, CPU/IO/queue, and p99?
- **Query shapes:** top shapes by frequency, cost, latency, and errors?
- **Logical keys:** is there evidence of top key/key-bucket/tenant share?
- **Mapping:** which shard/index/replica does the key/query actually hit?
- **Read vs. write:** is the hotspot in reads, writes, indexes, background tasks, or the coordinator?
- **Retries:** are timeouts/throttles/CAS conflicts amplifying load?
- **Consistency:** would proposed fixes affect uniqueness, inventory, permissions, or read-your-writes?
- **Observability:** do metrics suffer from sample bias, missing shards, or high cardinality?
- **Mitigation:** are rate limits, caches, coalescing, batch pauses, or bounded retries safe to apply?
- **Long-term:** evaluate key redesign, bucketing, read models, fair queues, quotas, and rebalancing?
- **Verification:** what happened to p99, errors, throughput, and business invariants after changes?
- **Documentation:** what has been proven, and what remains uncertain?

## 44. Conclusion

**Detecting hotspots in NoSQL is a matter of locating skew at the right scope and connecting it to user impact.** Average CPU, shard storage size, or an isolated slow-query list rarely suffices. You must cross-reference **per-operation traffic, per-shard/key/index load, resource saturation, p99/errors, traces, query fingerprints, and routing metadata** over the same time window.

A **hot key** requires different remedies than a **hot scan** or a **hot GSI**. Rebalancing helps when multiple independent partitions are distributed unevenly, but it will not automatically split a resource experiencing CAS contention. Caching mitigates hot reads, whereas hot writes often need optimized conditional operations, queues, batching, or escrow/quotas that preserve invariants. Adding nodes and total capacity does not necessarily overcome local ceilings.

Above all, **validate hypotheses with cross-layer evidence**, measure before and after, bound cardinality and sensitive information in telemetry, test skewed workloads instead of uniform ones alone, and never trade away data correctness just to make a latency chart look better.
