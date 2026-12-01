# Defining Latency, Throughput, and Measured Operation Scope

## 1. Starting from a Testable Question

Suppose a Java development team is evaluating MongoDB, Cassandra, and DynamoDB for an order lookup service. The initial benchmark report states:

> “Database A achieves 15,000 ops/s with an average latency of 4 ms. Database B only achieves 8,000 ops/s, but its p99 is 20 ms.”

Can we immediately choose A? **Not yet.** The numbers above are nearly meaningless without knowing:

- Is `ops/s` the number of operations **dispatched**, **acknowledged by the database**, or **completed at the business level**?
- Is one operation a primary-key `GET`, an index query, a scan, a 100-record batch, or a transaction containing multiple writes?
- Was 4 ms measured at the server, the driver, the HTTP API, or the user's device?
- Were timed-out, retried, rejected, or incorrect-data requests counted?
- Are the payload, consistency level, partition distribution, and cache hit rate the same?
- Is the dataset large enough to exceed RAM? Are indexes, replicas, and compaction comparable?
- Over how many samples, what time window, and what load level was p99 computed?

In the **Performance and Benchmarking** chapter of **NoSQL Databases**, this lesson focuses on the most foundational task: **precisely defining latency, throughput, and operation scope before measuring**.

The goal is not to collect a lot of numbers, but to ensure every number shares the same **units, boundaries, request set, completion state, and measurement conditions** so comparisons are meaningful.

## 2. The Triad of Concepts: Latency, Throughput, Operation Scope

### 2.1. Latency

The latency of an operation is typically the elapsed time from a defined start milestone to a defined completion milestone:

\[
L_i=t_{\text{end},i}-t_{\text{start},i}
\]

For example, `getOrder("O100")` starts calling the driver at `10:00:00.100` and returns the result at `10:00:00.118`:

\[
L=18\ \text{ms}
\]

However, if the request previously waited 40 ms in the API queue, the **end-to-end latency** is already different.

### 2.2. Throughput

Throughput is the amount of work **processed/completed** per unit of time, according to a defined work type and counting criteria:

\[
X=\frac{N_{\text{completed operations}}}{\Delta t}
\]

For example, 6,000 valid operations complete in 2 seconds:

\[
X=3,000\ \text{ops/s}
\]

If 6,000 operations are issued but only 4,000 succeed and 2,000 time out, you must report **offered load, completed throughput, and error rate**, rather than writing a single number “6,000 ops/s”.

### 2.3. Operation Scope

An “operation” needs a definition such as:

```text
Operation: GetOrderById
Key: orderId
Result: one document with 12 fields
Consistency: primary read / explicitly stated mode
Payload: ~2 KiB
Start: before calling the driver
End: when the driver returns a result or exception
Success: valid document found
Timeout: 200 ms
Retries: max 1, counted separately
```

**Without operation scope, latency and throughput are numbers without context.**

## 3. A Good Measurement Must Be a Contract

Instead of writing “MongoDB read p99=25 ms”, write:

```text
Workload ID:
  orders-get-by-id-2k-payload-v1

Source:
  MongoDB replica set 3 members, documented topology

Operation:
  find one order by primary key
  read preference=primary
  projection=12 fields, ~2 KiB serialized BSON

Measurement boundary:
  Java caller -> synchronous driver -> response decoded

Offered load:
  4,000 requests/s, open-loop

Duration:
  warmup 5 minutes; measure 20 minutes

Result:
  achieved successful throughput 3,970 ops/s
  p50=8 ms, p95=22 ms, p99=58 ms
  timeout=0.4%, error=0.35%, remainder per specific rules
```

Illustrative numbers are not benchmark results of a real product.

### 3.1. Which Conditions Are Part of the Contract?

- Database and version.
- Cluster topology, shard/replica count, failure domains.
- Dataset size, distribution, and indexes.
- Operation type, size, query/projection.
- Read/write consistency, durability, transaction scope.
- Cache mode and hit ratio.
- Load model, arrival rate, concurrency.
- Driver/SDK version, connection pool, retry policy.
- Network topology, region, TLS.
- Warmup, measurement window.
- Definition of success/error/timeout.
- Histogram construction and metric recording method.

When a critical condition is missing, explicitly mark it **unspecified** rather than inferring it from an aggregate number.

## 4. Common Measurement Boundaries

Diagram of a request:

```text
Browser
   |
   | A: browser network
   v
API Gateway / Load Balancer
   |
   | B: queue, auth, routing
   v
Java Application
   |
   | C: validation/business logic/cache
   v
NoSQL Driver
   |
   | D: pool wait, serialization, retry, network
   v
NoSQL Coordinator/Server
   |
   | E: admission, execution, storage/replication
   v
NoSQL Response
   |
   | F: decode, application processing
   v
API Response
   |
   v
Browser
```

Measurable points:

| Metric | Start → End Milestone | Includes |
|---|---|---|
| Client-perceived latency | User/client sends → receives result | Network, gateway, API, DB, response |
| HTTP server latency | Gateway/API starts processing → returns response | Queue depending on instrumentation, business logic, dependencies |
| Repository latency | Enter repository method → return | Mapping, driver, database, errors/retries depending on method |
| Driver operation latency | Before driver command → receives result/exception | Pool wait, serialize, network, server, decode, retry |
| Server execution time | Server receives request → finishes processing | Server instrumentation scope only |
| Storage service time | Worker starts storage operation → done | Excludes all queues, network |
| Cache lookup latency | Cache GET starts → returns | Lookup only; miss may trigger another path |
| Business workflow latency | Checkout intent → CONFIRMED/FAILED state | Multiple services, queues, retries, and waits |

**Do not arbitrarily subtract two wall-clock timestamps across two machines:** clocks can drift. Duration is best measured using a monotonic clock **within the same process**, or tracing with an appropriate clock-skew calibration/evaluation mechanism.

## 5. Client Latency Differs from Server Execution Time

Example:

```text
Java driver call:             35 ms
  Connection pool wait:       10 ms
  Serialization/routing:       2 ms
  Network round trip:         12 ms
  Server queue + execution:    8 ms
  Decode/other:                3 ms
```

The server dashboard might display **8 ms**, while the application observes **35 ms**. Both can be correct because they measure different segments.

### 5.1. When to Measure Client-Side?

- When setting application SLOs.
- When comparing drivers/configurations.
- When evaluating the impact of network/connection pools.
- When users complain even though server CPU is low.

### 5.2. When to Measure Server-Side?

- When finding query engine/storage bottlenecks.
- When evaluating indexes, compaction, shard hotspots.
- When understanding queuing/admission/throttling.
- When analyzing why client-side measurements increase while server execution does not.

### 5.3. Do Not Mechanically Add Numbers Together

Some stages may overlap, be measured by different clocks, or use different aggregation windows. Pool wait p99 plus server execution p99 **does not automatically equal end-to-end p99**.

## 6. Response Time, Service Time, and Queueing Time

An approximate breakdown:

\[
T_{\text{response}}\approx
T_{\text{queue}}+T_{\text{service}}+T_{\text{network}}+
T_{\text{client overhead}}
\]

- **Queue time:** waiting for pool, scheduler, server admission, or worker.
- **Service time:** executing the operation once served by the resource.
- **Network time:** data transfer, RTT, TLS, congestion.
- **Client overhead:** encode, decode, mapping, application work.

### 6.1. Why Does Queueing Matter?

A database executes a query in just 2 ms, but if the pool is saturated, a request may wait 200 ms before being sent. Reducing server execution from 2 ms to 1 ms may not solve p99.

### 6.2. A Timeout Can Start at Many Milestones

- Waiting for connection pool;
- Waiting for server selection;
- Waiting for socket/HTTP;
- Waiting for query;
- Waiting for commit quorum;
- Waiting for the entire workflow.

Clearly state whether `timeout=200 ms` applies to **a single attempt**, **the driver call including retries**, or **the entire request**.

### 6.3. Cancellation

A client canceling a request does not guarantee the server has stopped the operation or has not committed it. Count canceled requests separately when possible; business writes require idempotency.

## 7. Units Must Be Consistent

| Quantity | Unit | Example |
|---|---|---|
| Duration | µs, ms, s | `p99=42 ms` |
| Request throughput | req/s or RPS | `4,000 HTTP requests/s` |
| Database operation throughput | ops/s | `8,000 item GET/s` |
| Transaction throughput | tx/s or TPS | `700 committed transactions/s` |
| Document throughput | documents/s | `80,000 documents/s` |
| Row throughput | rows/s | `100,000 returned rows/s` |
| Byte throughput | MB/s, MiB/s | `200 MiB/s read` |
| Event throughput | events/s | `5,000 CDC events/s` |
| Request unit/capacity | RU/s, RCU/WCU, service-specific unit | Per vendor contract |
| Concurrency | in-flight operations | `250 concurrent requests` |
| Queue backlog | messages/operations | `40,000 pending` |

### 7.1. MB and MiB

\[
1\ \text{MB}=10^6\ \text{bytes}
\]

\[
1\ \text{MiB}=2^{20}\ \text{bytes}
\]

A report must use units consistently when comparing disk/network throughput.

### 7.2. Ops/s Does Not Automatically Imply MB/s

5,000 GET/s × 2 KiB payload is vastly different from 5,000 GET/s × 2 MiB payload. Request bytes, response bytes, index scan bytes, and replication traffic are also needed if they have an impact.

### 7.3. Request Units Are Not a Universal Unit

A managed NoSQL service may calculate capacity using RU/RCU/WCU or proprietary multipliers. Do not convert them into CPU or ops/s of another database without the exact workload and formula.

## 8. Offered Load, Achieved Throughput, and Goodput

Distinguish three numbers:

- **Offered load:** the rate of requests fed into the system under test, e.g., 5,000 req/s.
- **Achieved throughput:** the rate of completed requests (successful and/or failed, must be stated explicitly).
- **Goodput:** the rate of tasks that are **successful, valid, and useful per the contract**.

Example of a 10-second window:

```text
Submitted requests:       50,000
Finished successfully:    38,000
Finished with errors:      7,000
Still pending / timeout:   5,000
```

If computed over 10 seconds based on arrivals:

```text
Offered load = 5,000 req/s
Successful goodput ~ 3,800 req/s
```

Error/timeout rates should have an explicit formula and denominator, because pending requests may finish after the window.

### 8.1. Do Not Rename Submitted Load to Throughput

A load generator might **issue 100,000 requests/s** while the server completes only 10,000/s. Calling 100,000/s “database throughput” is misleading.

### 8.2. Do Not Silently Drop Errors from Charts

If you only compute latency for successful requests and drop 30% timeouts, the reported p99 may look substantially better even though the system is severely degraded.

### 8.3. Goodput Requires Correctness

A read returning `200 OK` with stale data violating the contract, or a checkout returning CONFIRMED for a duplicate seat, cannot automatically be counted as a business success.

## 9. Defining an Operation When Benchmarking NoSQL

An operation can be at one of the following levels:

```text
Database command
   |-- a single-key GET
   |-- a query returning multiple documents
   |-- a batch containing multiple sub-operations
   |-- a transaction comprising multiple commands

Application operation
   |-- repository.findById()
   |-- cache-aside read with hit/miss
   |-- business reserve() with conditional write

Workflow operation
   |-- checkout across Order, Inventory, Payment
```

If one HTTP GET calls the database three times, **1 HTTP request** can correspond to **3 DB operations**. Do not compare 10,000 HTTP RPS and 10,000 DB ops/s as if they were the same.

### 9.1. Count Queries or Count Rows?

A query returning 1,000 rows can be counted as:

- 1 query;
- 1,000 returned rows;
- 1 cursor and multiple `fetchNextPage` calls;
- 100 KiB/10 MiB response.

Each way answers a different question.

### 9.2. Batch Write

A batch of 100 items:

```text
One batch request = 1 RPC
100 item writes = up to 100 item operations
```

If 5 items fail and are retried individually, report **batch RPC/s, item/s, successful item/s, and retries**.

### 9.3. Transaction

A transaction consists of two reads, three writes, and one commit. You can report:

```text
TPS = committed transactions/s
Commands/s = total inner commands/s
Commit latency = from begin to commit ACK
```

Do not multiply 5 commands × 1,000 TPS and say “5,000 TPS”.

## 10. Defining Read Success

A successful read can be defined differently:

- Reading an existing key.
- Correctly returning `NOT_FOUND` for a non-existent key.
- Returning a document from cache.
- Returning a record **fresh enough** per session/read consistency.
- Returning a page with the right size and continuation token.
- Returning top-K vector results meeting recall/quality criteria.
- Returning a graph traversal satisfying depth/limit.

### 10.1. Is `NOT_FOUND` a Success?

If a benchmark has 20% non-existent keys, `NOT_FOUND` may be a valid outcome. Separate hit/miss because their costs differ and affect latency.

### 10.2. Reading from a Secondary

A secondary read may be faster and cheaper in one region, yet stale. If the goal is an authoritative read, freshness/consistency must be included in correctness.

### 10.3. Pagination

A query with `LIMIT 100` returning the first page is not equivalent to retrieving **all 10,000 records**. Define whether the operation is `fetchPage` or `fetchAll` before computing latency.

## 11. Defining Write Success

Milestones of a write:

```text
Request received
   |
   v
Validated
   |
   v
Accepted/queued
   |
   v
Applied locally
   |
   v
Replicated / committed
   |
   v
Durable according to contract
   |
   v
Visible on read path
   |
   v
Downstream projection updated
```

Depending on the system, these milestones may occur at different times and do not form a simple strict sequence across all topologies.

### 11.1. What Does ACK Mean?

- MongoDB: write concern and journaling/majority context.
- Cassandra: consistency level for regular writes or LWT semantics.
- DynamoDB: item/transaction success per API; global replication mode is a separate question.
- Redis: command ACK; persistence/replication/failover depend on mode.
- Elasticsearch: index write ACK differs from search refresh visibility.

### 11.2. A `202 Accepted` Is Not a DB Commit

If writing via write-behind or a durable queue, the API may only confirm the command was durably received, not yet applied by the database. The benchmark must measure **accept latency** and **persist latency** separately.

### 11.3. Rejected Conditional Write

`IF NOT EXISTS` returning condition false may be a **valid business conflict**, not an infrastructure failure. Report the conflict rate separately and do not count it as a successful claim.

### 11.4. Timeout After Commit

A write may have committed while the response was lost. A retry may be unsafe if it generates a new ID or performs a new side effect. The benchmark needs to use an operation ID and verify the outcome before classifying it.

## 12. Query Types Must Be Separated in Reports

| Operation class | What to specify | Dominant factors |
|---|---|---|
| Primary-key point read | Hit/miss, projection, size, consistency | Network, cache, partition placement |
| Partition-key range read | Range length, clustering/order, page size | Row count, scan bytes, tombstones |
| Secondary-index query | Index, selectivity, covered/projection | Index fan-out, fetch, sort |
| Full scan | Dataset size, filters, parallelism | I/O, CPU, partitions |
| Aggregation | Group/sort/join/lookup, spill | Memory, shuffle, query plan |
| Full-text search | Analyzers, terms, scoring, shards | Search index, candidate count |
| Vector KNN/ANN | Dimensionality, top-K, recall target | Index/search parameters, recall-latency |
| Graph traversal | Start node, hop count, fan-out | Index, graph degree, visited set |
| Counter update | Atomic increment vs client RMW | Contention, partition hotspot |
| Conditional write | CAS/LWT/transaction scope | Coordination, conflict rate |
| Batch/transaction | Batch size, read/write mix, durability | Coordination, failure handling |
| CDC consume | Events decoded/applied/checkpointed | Source shards, sink speed, retention |

**One optimized query path does not represent the entire NoSQL system.**

## 13. Primary-Key Lookup and Document Size

A `GET by id` benchmark needs to specify:

```text
Dataset: 10 million documents
Key distribution: uniform or Zipfian
Document sizes: p50/p95/p99 bytes
Projection: full document or a few fields
Cache: warm/cold
Read path: primary/replica/local region
```

If the dataset has only 1,000 documents that all fit in RAM, the results do not represent a disk-heavy production workload.

### 13.1. Key Distribution

- **Uniform:** probability of accessing keys is nearly equal.
- **Zipfian/skewed:** a small number of keys receive most requests.
- **Latest:** favors newly created records.
- **Hotspot:** intentionally concentrates load on one partition/key.
- **Sequential:** creates or reads keys in sequential order.

Each distribution affects cache hit ratio, partition contention, and storage access.

### 13.2. Document Size

A GET returning 500 bytes differs from a GET returning 500 KiB: network, deserialization, heap allocations, and GC all differ.

### 13.3. Projection

If only `status` is needed, benchmarking a query that returns a full 100-field document exaggerates real API cost. Conversely, a benchmark that fetches only `_id` may understate real cost.

## 14. Queries, Indexes, and Scans Must Be Separated

A NoSQL query:

```text
find orders where customerId=U42 and status=PAID
```

can use:

- An index matching the predicates;
- Partition key + clustering key;
- GSI;
- Search index;
- Full scan/filter;
- Fan-out across multiple shards.

### 14.1. Benchmarking Optimized Queries

Record the index definition, cardinality, selectivity, and explain/plan. Do not just write down the filter statement and measure.

### 14.2. Unindexed Queries

A full scan returning 10 results might scan millions of records. Latency depends on data read, not just the result count.

### 14.3. Pagination Tokens and Offsets

Deep offset pagination can be much more expensive than keyset/continuation tokens; distinguish `page 1` from `page 1,000`.

### 14.4. Explain Differs from Benchmarking

An execution plan shows the access path, not a substitute for measuring under real load. A reasonable plan can still suffer from queueing or a hot partition.

## 15. Write Workloads Must Also Be Classified

- `INSERT` new key;
- `UPSERT` overwriting an existing key;
- `UPDATE` a few fields;
- Full-document replacement;
- `DELETE` creating tombstones/deletion metadata;
- Conditional insert/update;
- Atomic increment;
- Batch write;
- Multi-item transaction;
- Write triggering secondary-index updates;
- Write with TTL;
- Write with CDC/outbox fan-out.

### 15.1. Upsert Differs from Pure Insert

If 50% of keys already exist, index maintenance, update path, and conflict behavior differ from an all-insert workload.

### 15.2. Delete Is Not Always Cheap in the Long Run

In LSM NoSQL engines, tombstones, compaction, and repair can create costs later. A 60-second DELETE benchmark that stops immediately may not reveal the aftermath.

### 15.3. TTL

Expirations may occur after the write load; disk/compaction behavior needs to be measured across both steady state and cleanup phases.

### 15.4. Conditional Conflict Rate

If 90% of requests attempt to claim the same key and fail, “condition-check/s” throughput differs from **successful claims/s** throughput.

## 16. Batches, Pipelines, and Transactions: Measure Both Denominators

Example:

```text
Batch size: 100 items
Batches completed: 300/s
Items successfully written: 29,500/s
Items rejected/failed: 500/s
```

Report all of:

- 300 batch RPC/s;
- 29,500 successful item writes/s;
- batch latency p50/p95/p99;
- per-item failure rate;
- retry attempts;
- batch response bytes.

### 16.1. Larger Batches Are Not Always Best

Batching reduces per-request overhead, but can increase queueing, memory pressure, head-of-line blocking, and latency for tail items.

### 16.2. Transaction Throughput

A 10-item transaction typically has different cost/coordination than 10 independent item writes. Report committed TPS and items/transaction.

### 16.3. Partial Success

Some bulk APIs return per-item status; do not treat an HTTP 200 for a batch as meaning all sub-operations succeeded. The consumer must inspect the response body.

### 16.4. Retry Amplification

One failed item in a batch causing the entire batch to be resent can increase **physical operations** far beyond **logical operations**.

## 17. Read/Write Mix and Load Cycles

A workload with 95% reads and 5% writes is very different from 50/50.

Example:

```text
Read  70% -> GET order by id
Write 20% -> UPDATE status with version
Scan   5% -> List orders by customer
Event  5% -> Read CDC event and index
```

Explicitly state the denominator: is 70% by **requests**, **items**, or **CPU time spent**?

### 17.1. Mixed Workloads Have Cross-Effects

Writes can evict cache, trigger compaction, and mutate indexes; reads can contend with writes for CPU/I/O. Separate read-only and write-only benchmarks do not fully describe concurrent execution.

### 17.2. Background Jobs

Repair, snapshots, index builds, backups, TTL cleanup, CDC, replication, and compaction consume resources. Production-like tests should schedule and record these activities.

### 17.3. Time-Varying Load

Traffic spikes, flash sales, nightly batch ETL, and delayed cross-region traffic produce different distributions than steady load.

## 18. Average Latency and the Pitfalls of Averages

An example with 100 requests:

```text
99 requests: 10 ms
 1 request: 1,000 ms
```

Mean:

\[
\bar L=\frac{99\times10+1000}{100}=19.9\ \text{ms}
\]

A mean of 19.9 ms looks fine, yet one request waited 1 second.

### 18.1. Averages Hide the Tail

When an API has many dependencies, a small fraction of slow calls can cause timeouts, erratic user experience, or queue buildup.

### 18.2. Mean Is Still Useful

Mean is useful for cost modeling and Little's Law if computed over the proper population/window, but it **does not replace p95/p99** for SLOs.

### 18.3. Min/Max

Min may reflect a perfect cache hit; max is easily skewed by a single outlier. Look at the distribution and define timeouts.

## 19. Percentiles p50, p90, p95, p99, and p99.9

Percentile \(p_q\) is a threshold below which roughly \(q\%\) of observations fall, according to a stated or consistently chosen quantile calculation method.

| Percentile | Approximate Interpretation |
|---|---|
| p50 | 50% of operations are no slower than this threshold |
| p90 | 90% are no slower |
| p95 | 95% are no slower |
| p99 | 99% are no slower |
| p99.9 | 99.9% are no slower |

### 19.1. p99 Is Not the “Slowest Request”

Out of 1,000,000 requests, roughly 10,000 requests can lie above p99. That is a large enough set to affect users.

### 19.2. p99 on Few Samples Can Be Unstable

With only 100 observations, the slowest 1% region corresponds to roughly one sample. Estimating p99/p99.9 reliably requires sufficient samples, observation duration, and appropriate uncertainty reporting.

### 19.3. Do Not Compute p99 by Averaging Per-Minute p99s

Example:

```text
Minute 1: p99=20ms, 10,000 requests
Minute 2: p99=200ms, 100 requests
```

The average of the two p99s is 110 ms, **not the p99 of the entire window**. You must merge histograms/distributions with proper counts.

### 19.4. Histogram Precision

Buckets that are too coarse can misestimate p99. Choose histogram/t-digest/HDRHistogram according to latency range, memory footprint, and required accuracy.

## 20. Histograms and Distributions

A sample histogram:

```text
Latency bucket    Count
0–5 ms            4,000
5–10 ms           3,000
10–20 ms          1,500
20–50 ms          1,000
50–100 ms           400
>100 ms             100
Total             10,000
```

A histogram shows how many requests fall into each band; it is far more informative than a single mean.

### 20.1. Buckets for SLOs

If the target is `p99 < 100 ms`, buckets should have sufficient resolution around 100 ms for analysis. A histogram with only a 0–1s bucket cannot distinguish 99 ms from 900 ms well.

### 20.2. High Dynamic Range

A benchmark with latencies ranging from 50 µs to 30 s needs an appropriate histogram structure. HDRHistogram stores measurements across many orders of magnitude with configurable relative precision; you still need to specify measurement and coordinated-omission correction behavior.

### 20.3. Do Not Add Percentiles

Percentiles do not add linearly, and end-to-end p99 cannot be inferred by summing span p99s.

### 20.4. Count Timeouts Alongside Histograms

A request timing out at 5 s is an observation of a request that failed/did not complete per a rule. Do not silently drop it from charts and call p99 “fast enough”.

## 21. SLO, SLI, and Error Budget

**SLI** is the quality measurement indicator, for example:

```text
SLI: proportion of valid Order GETs completing within 100 ms
     under defined conditions and time window.
```

**SLO** is the target:

```text
Over a 30-day window, at least 99% of valid Order GETs
must succeed within 100 ms.
```

**Error budget** is the amount of violation permitted under the SLO.

### 21.1. Latency and Availability Can Be a Joint Target

A request returning a 500 error in 2 ms should not be counted as “meeting the latency SLO” if the goal is **successful response under threshold**.

### 21.2. When Benchmarking NoSQL

Define SLIs per operation type, e.g., `GetOrderById`, `ReserveInventory`, `SearchProducts`. Do not combine 1 million cache hits with 100 payment-critical writes and conclude the system “meets p99”.

### 21.3. SLO by Region and Tenant

A region far from the data center or a tenant with a hot partition may have a different p99. Specify whether the SLO is per region, AZ, tenant tier, or system-wide.

## 22. Offered Load Model: Open-Loop

**Open-loop** issues requests on a schedule/arrival process relatively independent of whether previous requests have completed.

Example target of 1,000 req/s:

```text
T=0ms:     request A
T=1ms:     request B
T=2ms:     request C
...
```

A slow request does not necessarily stop the load generator from issuing subsequent requests.

### 22.1. Advantages

Models external traffic that continues arriving even when the system slows down; helps reveal queue buildup and overload.

### 22.2. Controlling the Generator

If the load generator fails to issue on schedule when CPU is busy, actual offered load may be lower than planned. Measure **scheduled vs actually issued arrivals**.

### 22.3. Arrival Distribution

Constant-rate, Poisson arrivals, bursty traffic, and production trace replay create different queueing even with the same mean RPS.

### 22.4. Avoid Unbounded Backlogs

An open-loop model under heavy load requires queue caps, timeouts, and backpressure in the tool, and must explicitly note when offered load can no longer be sustained.

## 23. Closed-Loop: Fixed Concurrent Clients

**Closed-loop** has N workers, each waiting for its previous request to finish before issuing the next one.

```text
Worker 1: request -> response -> request -> response
Worker 2: request -> response -> request -> response
...
Worker N: request -> response -> request -> response
```

### 23.1. When Is It Appropriate?

- A finite group of users performing request–think–request cycles.
- Evaluating the impact as the number of clients/connections grows.
- Workloads that naturally have one outstanding request per client.

### 23.2. Drawbacks When Measuring Overload

When the server slows down, clients wait longer so the **rate of new requests automatically drops**. Charts may make the system look more resilient than it is if production arrivals do not stop that way.

### 23.3. Do Not Call Concurrency 100 “100 RPS”

100 in-flight requests is **concurrency**, not requests per second.

## 24. Coordinated Omission: A Famous Statistical Pitfall

**Coordinated omission** occurs when a load generator records latency only for requests actually issued and pauses issuing while the system stalls, **omitting requests that should have arrived** according to the load schedule.

For example, expected schedule is 1,000 req/s, but one worker blocks for 1 second:

```text
Expected:
  ~1,000 arrivals in 1 second

Actual closed-loop:
  worker waits on one request for 1 second,
  does not issue subsequent arrivals
```

The histogram from sent requests may **fail to reflect the full impact of the stall period** on the expected load schedule.

### 24.1. How to Mitigate

- Choose open-loop when simulating response-independent arrivals.
- Record both scheduled start and actual issue/start.
- If using tool/histogram correction, only correct according to a **valid expected interval model**.
- Record source/generator saturation.
- Do not treat corrected and uncorrected results as the same metric.

### 24.2. Do Not Apply Correction Blindly

A truly closed-loop workload can represent business behavior: a user waits for a result before acting again. Applying an inappropriate open-loop correction can distort the model. Choose the workload model first.

### 24.3. Stall/Fault Test

Inject a controlled pause in staging and inspect the histogram. If p99 still looks “clean” even though many scheduled requests were not issued on time, re-examine the generator/instrumentation.

## 25. Throughput, Concurrency, and Little's Law

For a **stable system in an appropriate state**:

\[
L=\lambda W
\]

Where:

- \(L\): average number of work items in the system (in-flight).
- \(\lambda\): steady-state completion/arrival rate, in operations/s.
- \(W\): average time each work item spends in the system, in seconds.

Example:

\[
\lambda=5,000\ \text{ops/s},\quad W=0.04\ \text{s}
\]

then:

\[
L=5,000\times0.04=200\ \text{in-flight operations}
\]

### 25.1. What Is It Used For?

- Estimating concurrency corresponding to throughput and mean latency.
- Checking whether metrics are unit-consistent.
- Sizing pools/queues under steady-state conditions.

### 25.2. Conditions for Use

Do not apply blindly if backlogs grow unboundedly, requests are dropped, boundaries are mismeasured, or arrival rate is taken from one side and response time from another.

### 25.3. Do Not Plug p99 into the Mean Formula

Little's Law uses **mean system time**, not p99. Writing \(L=\lambda\times p99\) and calling that expected concurrency is wrong.

### 25.4. Think Time

In closed-loop systems with user think time, active user count does not equal in-flight requests; the interactive response time law must account for think time separately.

## 26. Saturation Curve

A benchmark should step up load in stages, for example:

```text
Offered RPS:  500  1000  2000  3000  4000  5000  6000
Goodput:      500  1000  2000  2990  3910  4200  4100
p99 ms:        12    15    22    35    85   400  1500
```

Illustrative numbers for learning purposes.

Interpretation:

- Initially, goodput scales nearly linearly.
- As resources approach thresholds, p99 rises rapidly.
- At 5,000–6,000 offered RPS, goodput plateaus or drops.
- Latency/error rate reflects queue buildup and timeouts.

### 26.1. “Max Throughput” by Which Criterion?

- Highest completion rate even at 1.5 s p99?
- Highest rate still keeping p99 under 100 ms?
- Highest rate still keeping errors under 0.1%?
- Sustained rate for 30 minutes without backlog growth?

Define the **capacity threshold** by SLO, not just the peak of the ops/s chart.

### 26.2. Knee Point

The point where increasing load begins to drive latency up sharply relative to marginal throughput gains is typically the warning region. Operating margin must account for bursts, failover, and growth.

## 27. Measuring Tail Latency in Systems with Multiple Dependencies

An HTTP request may execute:

```text
1. Redis GET
2. MongoDB GET
3. DynamoDB conditional UPDATE
4. Publish event
```

If sequential, latency accumulates. If parallel, completion depends on the slowest step or critical path.

### 27.1. Fan-Out

If a request calls 20 shards in parallel, just one slow shard makes the whole request slow if it must wait for all.

If each shard has an independent \(1\%\) probability of exceeding a threshold, the probability that **at least one** of 20 shards exceeds the threshold in a simple model is:

\[
P(\text{at least one slow})=1-(0.99)^{20}\approx18.2\%
\]

This illustration assumes independence; real shards may exhibit correlated failures.

### 27.2. Record Fan-Out Size

A query fanning out to 2 shards differs from one fanning out to 200 shards. Do not compare p99s when one side changed the number of participating shards.

### 27.3. Hedged Requests

Issuing an extra parallel read to another replica can reduce tail latency in some models, but it increases load and must respect read consistency. The benchmark should document the policy if enabled.

## 28. How Cache Hit Ratio Affects Latency and Throughput

A cache-aside API has two paths:

```text
Cache HIT:
  Redis GET -> return

Cache MISS:
  Redis GET -> NoSQL GET -> cache SET -> return
```

If 90% of reads hit cache, p50 primarily reflects Redis; the database may serve only 10% of requests. Calling that result “MongoDB GET p50” is wrong.

### 28.1. Report Separately

- `cache_hit_rate`.
- `cache_hit_latency`.
- `cache_miss_end_to_end_latency`.
- `source_db_read_latency`.
- `api_end_to_end_latency`.
- Source QPS and cache QPS.

### 28.2. Cold Cache vs Warm Cache

A benchmark with a well-warmed cache does not describe cold starts/failovers, when all requests fall back to the database.

### 28.3. Cache Warming

If pre-loading 100,000 hot keys, document the warmup procedure and amount of data in cache. Two environments with different cache sizes are not a fair comparison.

### 28.4. TTL/Invalidation

Update-driven cache invalidation and mass TTL expirations can cause stampedes. Run a separate expiration-burst test.

## 29. Read Consistency and Write Durability Are Workload Variables

NoSQL systems typically offer selectable read/write levels. For example:

- MongoDB read preference/read concern, write concern.
- Cassandra `ONE`, `QUORUM`, `LOCAL_QUORUM`, LWT/serial consistency.
- DynamoDB eventually/strongly consistent reads per API, transactional operations, multi-region mode.
- Redis persistence/replication ACK semantics.
- Cosmos DB consistency levels and region topology.
- Firestore transactions/strong consistency with appropriate scope and client mode.

### 29.1. Do Not Compare `ONE` Read with `QUORUM` Read as the Same Operation

A read path with less coordination may be faster, yet provides a different guarantee. Those are two different workloads.

### 29.2. Do Not Compare Local Write ACK with Majority Durable Write

A 2 ms write waiting only on the local primary differs from a 10 ms write waiting on a majority commit. If the durability requirement is majority, the 2 ms path is not an equivalent candidate.

### 29.3. Staleness Must Be Measured Separately

Reading fast while returning an old version is not automatically “better”. You can measure:

```text
sourceVersion
readVersion
ageOfData
percentageStale
maxStalenessObserved
```

### 29.4. Critical Invariant

A fast cache read has no authority to confirm the last seat. Capacity planning for `ReserveSeat` must measure authoritative conditional claims, not use cache GET hits as a proxy.

## 30. Replication, Quorum, and Geography

A NoSQL cluster with three replicas in the same AZ differs from a cluster spanning three AZs or multiple regions.

### 30.1. Network RTT

Cross-region RPCs raise the latency floor when waiting for remote acknowledgements. The benchmark must record the regions of the load generator and data replicas.

### 30.2. Quorum and Failover

When a replica is slow/down, the driver may reroute or consensus election may occur. Measure both steady-state and fault/recovery windows.

### 30.3. Read Locality

Reading from a nearby replica can lower RTT, but may be stale or operate under a different consistency mode. Report the read path.

### 30.4. Do Not Extrapolate a Single-Node Cluster to Production

A single-node benchmark is useful for storage/CPU baselines, but excludes replication, quorum, failover, and cross-node fan-out. Do not use it to commit production SLAs for a distributed cluster.

## 31. Data Shape and Size Distribution

A real dataset is usually non-uniform.

Example:

```text
Order document p50 size:   2 KiB
Order document p95 size:  10 KiB
Order document p99 size: 100 KiB
```

If a benchmark generates only fixed 1 KiB documents, serialization/network/GC and query plans may differ from production.

### 31.1. Record Count

The dataset should be large enough to trigger the target storage/index/cache behavior. If production has 500 million records and the benchmark has 10,000, results may be overly optimistic.

### 31.2. Index Cardinality

Fields such as `tenantId`, `status`, and `createdAt` have different selectivity. Querying `status=PAID` may return most records; querying `orderId=O100` may return one record.

### 31.3. Tombstones and TTL

LSM stores can accumulate many tombstones after churn; benchmarking a clean dataset differs from a cluster after 12 months of deletes/TTLs.

### 31.4. Compression and Data Entropy

A payload made entirely of the character `A` usually compresses far better than realistic random JSON. The dataset generator must reflect realistic entropy/compressibility.

## 32. Hot Keys, Hot Partitions, and Multi-Tenant Workloads

NoSQL systems distribute data by partition key/token/shard. Uneven load can saturate one shard even while the cluster has spare CPU.

Example:

```text
Tenant A: 70% requests -> Partition P1
Tenant B/C/D: 30% requests -> other partitions
```

### 32.1. Report the Distribution

- QPS by key/partition/tenant.
- Top N hot keys.
- Hot partition CPU/queue time.
- Partition sizes and growth.
- Split/rebalance behavior.

### 32.2. Uniform Benchmarks Can Hide Hotspots

If a benchmark always picks keys uniformly at random while production has 20% extremely hot products, real tail latency will differ.

### 32.3. Query Fan-Out and Skew

An analytical query across many partitions may wait on the slowest shard; distinguish average node utilization from hotspots.

### 32.4. Fairness

Does increasing Tenant A's load degrade Tenant B's p99? Many systems require workload isolation and per-tenant SLOs rather than reporting only average cluster throughput.

## 33. LSM, Compaction, Page Cache, and Long-Term Performance

Some NoSQL databases use LSM storage engines (e.g., Cassandra/RocksDB-family systems) while others use different architectures. When benchmarking, consider:

- Memtable/write buffer.
- WAL/commit log persistence.
- Flush.
- Compaction.
- Bloom filters.
- Tombstone cleanup.
- Read amplification.
- Write amplification.
- SSD IOPS/bandwidth.
- OS page cache.
- Disk fullness.

### 33.1. Write Amplification

One logical write can generate many physical bytes written due to WAL, replication, index maintenance, and compaction. `5,000 writes/s` does not describe total disk I/O.

### 33.2. Read Amplification

A point lookup may need to consult multiple structures/index segments; tombstones and cache misses increase cost.

### 33.3. Run Long Enough

A 2-minute benchmark on clean data may only measure the memory buffer. Run a sustained test long enough for flush/compaction/GC/TTL to occur if evaluating long-run capacity.

### 33.4. Disk Age

SSD wear, fullness, background rebuilds, and storage volume burst credits (if the cloud provider uses that mechanism) affect results. Record infrastructure configuration.

## 34. Java-Specific Overhead When Benchmarking NoSQL

A Java application generating load and processing results adds:

- JIT compilation/warmup.
- Garbage collection.
- Heap size.
- Thread scheduling.
- Connection pooling.
- BSON/JSON serialization.
- Object mapping (Spring Data/driver codec).
- TLS.
- Logging/tracing.
- Allocation pressure.

### 34.1. JVM Warmup

Running once briefly and reporting p50 often reflects class loading/JIT. Use a dedicated warmup phase, but do not use warmup to hide cold-start cost if cold start is a product requirement.

### 34.2. GC Pauses

A p99 spike can be caused by a GC pause in the load generator or Java app, not the NoSQL server. Collect JVM metrics or GC logs when needed.

### 34.3. JSON Conversion

A DAO returning `Document` differs from a DAO mapping into nested POJOs. To compare database engines, hold conversion overhead constant or measure driver-level and service-level separately.

### 34.4. Logging

Logging every request during a benchmark can bottleneck the load generator's disk/CPU. Yet disabling all logging/tracing can make the test diverge from production config; document the sampling level.

## 35. Java: Measuring Duration with `System.nanoTime()`

In Java, `System.nanoTime()` is suitable for measuring **elapsed time** within the same JVM:

```java
long started = System.nanoTime();

try {
    Order result = orderRepository.getById("O100");
    // verify result against business contract
} finally {
    long elapsedNanos = System.nanoTime() - started;
    // record measurement, including exception paths
}
```

### 35.1. Do Not Use `currentTimeMillis()` for Short Durations

Wall-clock time can be adjusted. `nanoTime()` is a monotonic-style elapsed time source for the same JVM, with no absolute epoch meaning.

### 35.2. Do Not Compare `nanoTime()` Across Two Processes

`System.nanoTime()` values in JVM A and JVM B share no reliable common origin to subtract directly.

### 35.3. Record Failures Too

If code only measures after a method returns normally, exceptions disappear from latency sampling. Use `finally` and outcome classification.

### 35.4. Do Not Print to Console Per Operation

`System.out.println` on the hot path can distort results. Use histograms/counters or pre-designed sampling.

## 36. Java: Example Collector for Latency and Outcome

A NoSQL-library-independent Java 17 example measuring a call inside the JVM. It illustrates the **measurement boundary**, not a complete production benchmark:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.atomic.LongAdder;

public final class OperationMeter {

    private final LongAdder success = new LongAdder();
    private final LongAdder failure = new LongAdder();
    private final LongAdder totalDurationNanos = new LongAdder();

    public <T> T measure(
            String operationName,
            Callable<T> action
    ) throws Exception {
        long begin = System.nanoTime();
        boolean succeeded = false;

        try {
            T value = action.call();
            succeeded = true;
            return value;
        } finally {
            long elapsed = System.nanoTime() - begin;
            totalDurationNanos.add(elapsed);

            if (succeeded) {
                success.increment();
            } else {
                failure.increment();
            }

            // operationName must be a low-cardinality label.
            // Production: record into histogram + counter;
            // do not create a time series per orderId.
        }
    }

    public long successes() { return success.sum(); }
    public long failures()  { return failure.sum(); }
    public long totalNanos() {
        return totalDurationNanos.sum();
    }
}
```

Usage:

```java
OperationMeter meter = new OperationMeter();

Order order = meter.measure(
        "get-order-by-id",
        () -> repository.getById("O100")
);
```

### 36.1. Limitations of This Example

- Does not record histograms/percentiles.
- Does not distinguish timeout, conflict, not-found, or infrastructure error.
- `success` only means the callable did not throw an exception; business logic may need to inspect the result payload.
- Does not track offered load/scheduled time.
- Does not support distributed tracing/correlation.
- `LongAdder.sum()` is not a synchronized atomic snapshot while concurrent updates are occurring.

For production/serious benchmarking, use an appropriate metrics/histogram library and record outcomes with exact definitions.

## 37. Java: Micrometer Timer and Labels

In Spring Boot, Micrometer is commonly used to export latency histograms/counters to an appropriate metrics backend.

Illustrative example:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Callable;

public final class OrderReadMetrics {

    private final MeterRegistry registry;
    private final OrderRepository repository;

    public OrderReadMetrics(
            MeterRegistry registry,
            OrderRepository repository
    ) {
        this.registry = registry;
        this.repository = repository;
    }

    public Order getById(String id) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return repository.getById(id);
        } catch (Exception e) {
            outcome = "error";
            throw e;
        } finally {
            sample.stop(
                    Timer.builder("nosql.operation.latency")
                            .tag("operation", "getOrderById")
                            .tag("outcome", outcome)
                            .publishPercentileHistogram()
                            .register(registry)
            );
        }
    }

    public interface OrderRepository {
        Order getById(String id) throws Exception;
    }

    public record Order(String id, String status) {}
}
```

### 37.1. Label Cardinality

Do not attach `orderId`, `userId`, raw SQL/CQL, or random request IDs as metric tags. The number of time series can explode.

### 37.2. Timer Boundary

The timer measures **from before the repository call until return/throw**, including mapping/driver retries inside the call. It does not automatically measure HTTP queue time.

### 37.3. Percentiles in the Backend

Depending on Prometheus/OTel/backend, histograms, summaries, and percentile aggregation differ. Standardize buckets, registry config, and queries; do not average p99 gauges.

### 37.4. Outcome Tag

The example only has `success/error`, whereas a real benchmark needs `timeout`, `condition_failed`, `not_found`, `canceled` across a bounded set of categories.

## 38. Java Load Generator: Closed-Loop and Mis-Measurement Risks

A simple way to generate concurrency:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public final class ClosedLoopLoadExample {
    public static void run(
            int workers,
            int operationsPerWorker,
            Runnable operation
    ) throws InterruptedException {
        ExecutorService pool =
                Executors.newFixedThreadPool(workers);

        for (int i = 0; i < workers; i++) {
            pool.submit(() -> {
                for (int n = 0; n < operationsPerWorker; n++) {
                    operation.run();
                }
            });
        }

        pool.shutdown();
        if (!pool.awaitTermination(10, TimeUnit.MINUTES)) {
            pool.shutdownNow();
            throw new IllegalStateException(
                    "Load run did not finish"
            );
        }
    }
}
```

### 38.1. This Is Closed-Loop

Each worker waits for `operation.run()` to finish before running the next iteration. When the DB slows down, offered load drops. Do not use this example to conclude the system can handle 10,000 independent arrivals/s.

### 38.2. Does Not Fully Record Failures/Latency

`submit` holds exceptions inside `Future` if `get` is not called; the illustrative code does not collect `Future`s. In a real benchmark, collect outcomes for each task, record histograms, and verify completion.

### 38.3. Generator Has Limits

100 threads does not mean 100 concurrent database connections if the pool is smaller. Conversely, 100 threads can make the load generator CPU/GC-bottlenecked.

### 38.4. Measuring the Right Time Window

A run must have a start barrier, warmup, measurement window, and metrics flush; do not just time from pool creation to JVM shutdown when measuring server throughput.

## 39. Load Testing Tools: Choosing by Layer

| Tool / Group | Best Suited For | Does Not Solve Automatically |
|---|---|---|
| YCSB | Key-value/read/update/scan NoSQL workloads, compatible bindings | Domain transactions, all NoSQL features, network/application SLOs |
| k6/JMeter/Gatling | HTTP APIs and user/arrival behavior | Native DB time without instrumentation |
| Custom Java driver benchmark | A specialized API/feature | Correct load model/histograms if self-written poorly |
| JMH | Microbenchmarking Java code/serialization/mappers | Production throughput of a distributed database |
| Prometheus/Micrometer/OpenTelemetry | Operational metrics/traces | Load generation, correctness, workload reproducibility |
| Database native profiler/metrics | Server execution/index/storage | End-to-end user latency |
| Linux/OS profiling | CPU, disk, network, scheduler | Business operation semantics |

### 39.1. YCSB

YCSB supports operation mixes like read/update/insert/scan via workloads and database bindings. Check the binding version, thread count, operation count, field size, request distribution, and batching config. Do not assume default benchmarks represent every specialized query.

### 39.2. JMH

JMH provides warmup/fork/blackhole for microbenchmarking code. It is great for comparing internal BSON codecs/JSON mappers, but networked NoSQL faces queueing, replication, compaction, and failover; microbenchmarking a local method cannot infer cluster TPS.

### 39.3. HTTP Load Tests

Measuring user-facing checkout/search/get profiles should send HTTP traffic along the real path (gateway, auth, cache) combined with tracing to isolate DB spans.

### 39.4. Native Database Benchmarks

When comparing engines or driver semantics, measure the DB API directly to reduce app noise while still recording network/driver overhead.

## 40. A Reproducible Workload Matrix

Design a matrix instead of a single number:

| Case | Operation | Payload | Keys | Consistency | Offered load |
|---|---|---|---|---|---|
| R1 | GetById | 2 KiB | Uniform | mode A | 1k/3k/5k RPS |
| R2 | GetById | 2 KiB | Zipfian | mode A | 1k/3k/5k |
| R3 | GetById | 32 KiB | Zipfian | mode A | 1k/3k |
| Q1 | QueryByCustomer | 100 rows/page | Skewed | mode A | 500/1k |
| W1 | UpdateStatusCAS | 2 fields | Uniform | durable mode B | 500/1k/2k |
| W2 | ReserveHotInventory | 1 item | Hot key | conditional/serial | 100/500 |
| B1 | BatchUpsert | 100 items | Uniform | mode B | 100/300 batches/s |
| T1 | MultiItemTransaction | 3 items | Partitioned | transaction mode | 200/500 TPS |
| S1 | Search top-K | 20 results | Realistic vectors | specified quality | 100/300 RPS |
| C1 | CDC to sink | 2 KiB events | 16 shards | at-least-once | 5k/10k eps |

Values are illustrative only. Modes A/B must be replaced with concrete configurations before running.

### 40.1. Change Only One Significant Variable at a Time

To evaluate payload impact, hold other factors nearly constant. To evaluate concurrency, use the same dataset/query distribution.

### 40.2. Random Seed

Record the generator seed to reproduce key selection, while remembering that production variability still requires multiple runs.

### 40.3. Workload Scale

Run from a low baseline up to the SLO failure point, not just at one overloaded level without knowing why.

## 41. Phases of a Load Test

A benchmark run should have these phases:

```text
Provision/prepare data
       |
       v
Validate query/index/configuration
       |
       v
Warmup JVM, pools, caches/storage
       |
       v
Ramp up offered load
       |
       v
Sustained measurement window
       |
       v
Steady-state / compaction observation
       |
       v
Ramp down and drain
       |
       v
Reconcile success/error/pending
       |
       v
Archive report/config/metrics
```

### 41.1. Warmup

Do not mix warmup with the measurement window unless cold-start behavior is the primary target.

### 41.2. Steady-State

Throughput, backlog, memory, and disk usage should be relatively stable. If queues grow indefinitely, short-term throughput can be deceptive.

### 41.3. Cooldown/Drain

After stopping load generation, requests remain pending. Count them and their final outcomes; do not treat them as “non-existent”.

### 41.4. Recovery/Failover

A separate test must measure time to return to SLO after losing a node/region, rather than silently mixing unintentional incidents into a baseline run.

## 42. The Load Generator Must Also Be Measured

A slow load generator can make the server look very healthy.

### 42.1. Generator-Side Metrics

- CPU/memory/GC.
- Scheduled arrivals.
- Actual issued requests.
- Failed-to-schedule count.
- Active tasks/queue length.
- Outgoing bandwidth.
- Connection errors.
- DNS/TLS setup.
- Local histogram throughput.
- Timestamp precision.

### 42.2. Generating Load from Multiple Machines

If one generator lacks CPU/network capacity, distribute load, but synchronize the measurement window definition and merge histograms properly. Unsynchronized clocks cause errors when comparing cross-node timestamps.

### 42.3. Co-Located Generator

Do not run overload benchmarks on the same node as the database unless the goal is specifically to measure shared contention. Usually isolate resources so you do not bottleneck the source's CPU/disk.

### 42.4. Load Generator Success

Success means issuing load on schedule and recording results accurately, not merely “the script ran without errors”.

## 43. Retries and Timeouts Change Measurements

Suppose 1,000 logical API requests per second, and 10% must retry once.

```text
Logical requests:   1,000/s
Physical attempts:  1,100/s
```

If some requests retry twice, amplification increases further. Formula:

\[
A_{\text{retry}}=
\frac{N_{\text{physical attempts}}}
{N_{\text{logical requests}}}
\]

### 43.1. Measure at Two Layers

- End-to-end logical request latency: from start to final business outcome.
- Per-attempt latency: duration of each driver/broker attempt.

One logical request may comprise multiple attempts and backoff.

### 43.2. Dropping Failed Attempts Creates Artificially Clean Charts

If the first attempt timed out at 200 ms and the retry succeeded in 10 ms, reporting `latency=10ms` while ignoring the 200 ms the user waited is wrong for end-to-end SLOs.

### 43.3. Timeouts and Canceled Writes

A timeout can happen after a source commit. Do not automatically generate a new command with a new ID when benchmarking business writes with side effects.

### 43.4. Retry Storm

Increasing load causes timeouts, retries increase physical load, causing more timeouts. Measure retry rate and behavior under overload, not just increasing thread count.

## 44. Errors and Outcomes Must Be Classified

A result table can separate:

| Outcome | Example | How to Report |
|---|---|---|
| Success | GET returns valid data per contract | Successful goodput + latency |
| Valid miss | Key does not exist and expected | Separate hit/miss rates |
| Business conflict | CAS version mismatch, seat taken | Conflict rate, separate latency |
| Throttled | 429/provisioned limit | Throttle rate, retry cost |
| Timeout | Deadline exceeded | Timeout rate, unknown outcome if write |
| Server error | 5xx, unavailable | Error rate, recovery |
| Client error | Invalid request/schema | Exclude from capacity conclusions if workload is invalid; still report |
| Canceled | Client abort | Count/latency policy |
| Stale/incorrect | Response violates consistency/business contract | Correctness violation |
| Pending | Workflow accepted but not yet finished | Queue age, completion latency |

### 44.1. Do Not Lump Conflicts into Vague Failures

An inventory system where many customers contend for one seat may rightly reject 99 claims. That is valid business behavior, yet not 99 successful reservations.

### 44.2. Unknown Write Outcome

If a client times out, reconcile via idempotency key/authoritative state before declaring failed/succeeded.

### 44.3. Response Verification

A benchmark that only checks HTTP 200 without verifying JSON/result correctness may rate a system highly even if it returns empty/wrong data.

## 45. CDC and Read-Model Freshness: Lag Differs from API Latency

A write to MongoDB may commit at T0, be captured by change stream at T1, published to broker at T2, applied to search index at T3, and become visible to search queries at T4.

```text
T0 Source commit
   |
T1 CDC capture
   |
T2 Broker publish
   |
T3 Sink apply
   |
T4 Search visible
```

There are at least:

- **Capture lag:** T1 − T0.
- **Publish lag:** T2 − T1.
- **Sink apply lag:** T3 − T2.
- **Visibility lag:** T4 − T3.
- **End-to-end freshness lag:** T4 − T0.

### 45.1. `event/s` Differs from `business operation/s`

One Order update may emit multiple changes/events. CDC throughput of 10,000 events/s does not equal 10,000 checkouts/s.

### 45.2. Lag Backlog

When the source produces 20k events/s while the sink processes 15k/s, backlog grows. Short-burst throughput may look good while the freshness SLO degrades.

### 45.3. Checkpointed Does Not Mean Visible

A consumer checkpointing an event sent to a search service can occur before search queries see the record if refresh is asynchronous.

### 45.4. Measuring Correct Freshness

Use source versions/timestamps per contract, event IDs, and read-model verification to measure the lag users actually observe.

## 46. NoSQL Cost Efficiency: Throughput per Resource

Alongside ops/s and latency, capacity planning needs cost:

\[
\text{Cost per million successful operations}
=\frac{\text{Cost over window}}
{N_{\text{successful operations}}/10^6}
\]

State what costs are included:

- Compute/database nodes.
- Storage and IOPS.
- Cross-AZ/region data transfer.
- Managed request/capacity charges.
- Replicas/backups.
- Cache.
- Logging/metrics.
- CDC/broker.
- Load generation if tracking full test cost.

### 46.1. Fair Comparison

A system achieving p99=10ms using 20 nodes may cost more than one achieving p99=20ms using 3 nodes, while both meet a 50ms SLO.

### 46.2. Scalability

Measure performance when scaling a cluster from N to 2N, noting how much throughput increases, how p99 changes, whether hot partitions remain, and what rebalancing costs.

### 46.3. Do Not Evaluate Only by ops/s/node

When nodes differ in CPU/RAM/SSD or managed capacity configs, ops/s/node is not a fair denominator. Record hardware specs and cost/time.

## 47. Benchmarking Under Fault and Degradation Conditions

A distributed system may meet SLOs when healthy yet degrade severely during:

- Replica/node crash.
- Leader election.
- Network partition.
- Rolling upgrade.
- Snapshot/backup.
- Compaction peak.
- Cache restart.
- Storage I/O throttling.
- Region failover.
- CDC connector restart.

### 47.1. Measure Recovery Metrics

- Time to detect outage.
- Unavailability window.
- Data loss or unknown outcomes, if any.
- p99 during and after fault.
- Backlog/queue drain time.
- Recovered goodput.
- Staleness/freshness lag.

### 47.2. Do Not Mix “Healthy Baseline” and “Fault Test”

The two runs serve different purposes; report separately with an incident timeline.

### 47.3. Never Run Destructive Chaos on Unauthorized Production

Use staging or approved runbooks, synthetic data, blast-radius controls, and rollback.

## 48. Detailed Benchmark Report Example

A report for `GetOrderById` can be presented as:

```text
Workload:
  GET Order by primary key; 2 KiB payload
  12 million orders; 80% hot keys / 20% cold keys
  3-node replica set; read from primary
  4,000 offered requests/s; open-loop
  Warmup 5 min, measure 20 min
  Java driver synchronous; pool max 200
  No application cache

Outcomes:
  Scheduled: 4,800,000 requests
  Completed successful: 4,776,000
  Timeout: 12,000
  Other errors: 12,000

Latencies for successful responses:
  p50: 8 ms
  p95: 26 ms
  p99: 71 ms
  p99.9: 180 ms

Other:
  Successful goodput: 3,980 ops/s
  Timeout rate: 0.25% of scheduled
  Error rate: 0.25% of scheduled
  Retries: disabled for benchmark
  Client CPU peak: 55%
  Server CPU peak: 68%
  Oldest request backlog: 0 during steady state
```

Numbers are hypothetical yet consistent: `4,000 × 1,200s = 4,800,000` scheduled; `4,776,000 / 1,200 = 3,980` successful ops/s. If pending requests remain after the window, the report must account for and explain them separately.

### 48.1. Do Not Mix Latency Samples

The table above explicitly specifies percentiles for **successful responses** and lists timeouts/errors separately. You can add an SLI “successful within 100ms / total scheduled” so success-only percentiles do not mask availability.

### 48.2. Questions Remaining to Ask

- Does the data volume exceed RAM yet?
- What is the DB page cache hit rate?
- Are there compaction/GC spikes?
- Is response payload content verified?
- How are percentiles calculated?
- Does RPS stay steady over time?
- Are default driver retries enabled?
- Is read staleness aligned with the primary read contract?

## 49. Analyzing a Flawed Benchmark Result

Suppose two tests:

```text
Test A:
  50 threads closed-loop
  20,000 ops/s completed
  p99=30ms
  1 KiB keys hot in RAM
  cache enabled
  relaxed read consistency

Test B:
  5,000 req/s open-loop
  4,900 success/s
  p99=80ms
  100 KiB documents mixed hot/cold
  cache disabled
  stronger read consistency
```

You cannot conclude A is “four times faster” than B because:

1. Different load models.
2. Different payloads.
3. Different datasets/caches.
4. Different consistency levels.
5. Different task types.
6. Different offered loads and concurrency.
7. Percentiles may use different sampling/outcome policies.

### 49.1. Fair Comparison

Hold operation, size, keys, consistency, result correctness, load shape, measurement boundary, duration, and environment comparable; measure across multiple load levels.

### 49.2. Depends on the Goal

If choosing infrastructure for a real application, compare **end-to-end SLO + cost**. If measuring storage engine internals, isolate application and mapper overhead.

## 50. Common Mistakes

**“Throughput is the number of requests sent.”** No. Separate offered load, completed throughput, and goodput.

**“p99 is the slowest request.”** No; roughly 1% of observations remain above it.

**“Low mean means every user is fast.”** No; the tail can be very high.

**“System-wide p99 equals the sum of service p99s.”** No.

**“Averaging per-minute p99s gives the daily p99.”** No.

**“Do not measure timeouts because they have no response time.”** Wrong for SLOs; timeout/error metrics are required.

**“A query returning 1,000 rows is 1,000 queries.”** No, depends on the defined denominator.

**“A 100-item batch is one item write.”** No; both RPC/s and item/s are needed.

**“A transaction with 10 commands is 10 transactions.”** No.

**“A 5ms driver call means a 5ms browser request.”** No; different scope.

**“2ms database server execution means the connection pool is not bottlenecked.”** No.

**“50 concurrent threads means 50 requests/s.”** No.

**“Closed-loop always measures overload accurately.”** No; coordinated omission can occur.

**“Open-loop runs at the exact rate just because the script sets rate=1000.”** No; measure issued vs scheduled arrivals.

**“Cache hit p50 is database p50.”** No.

**“Read `ONE` and read `QUORUM` can be compared as the same operation.”** No if contracts differ.

**“Local write ACK and majority-durable write are the same.”** No.

**“A key GET on a 10k-record dataset represents a billion-record cluster.”** Unlikely.

**“No compaction seen in 2 minutes means it does not affect throughput.”** No.

**“Increasing batch size indefinitely increases throughput.”** No; memory, latency, and partial failures impose limits.

**“Retries do not affect load.”** No; physical attempts can exceed logical traffic.

**“HTTP 200 means business success.”** Not necessarily; verify content/invariants.

**“CDC event/s equals checkout/s.”** No; one business action can emit multiple events.

**“Adding 10 nodes gives 10x performance.”** No if a hot partition/single leader/sink is the bottleneck.

**“Localhost benchmarks represent multi-region.”** No; network/quorum differ.

**“Under overload, success-only p99 is still low so everything is fine.”** No if most requests time out or drop.

## 51. Practice Exercises

### Exercise 1 — Basic Throughput

6,000 successful operations in 2 seconds.

**Question:** Goodput?

**Hint:** 3,000 ops/s.

### Exercise 2 — Offered vs Achieved

Load generator issues 10,000 requests in 1 second; the server completes 7,000, of which 6,500 succeed.

**Question:** Offered load, completed throughput, goodput?

**Hint:** 10,000 req/s, 7,000 completions/s, 6,500 successes/s in the assumed window.

### Exercise 3 — Mean Latency

99 requests take 10ms and one request takes 1000ms.

**Question:** Mean?

**Hint:** 19.9 ms.

### Exercise 4 — p99

A system processes 1 million requests.

**Question:** Roughly how many requests can lie above p99?

**Hint:** Roughly 10,000 (depending on quantile definition and ties).

### Exercise 5 — Little's Law

Steady goodput is 5,000/s, mean response time is 40ms.

**Question:** Mean in-flight operations?

**Hint:** Roughly 200.

### Exercise 6 — Do Not Use p99 in Little's Law

Throughput is 2,000/s, p99 is 100ms.

**Question:** Can you infer mean concurrency equals 200?

**Hint:** No; you need mean response time and steady-state conditions.

### Exercise 7 — Driver vs Server

Client sees 50ms, server execution is 5ms.

**Question:** What other components need measuring?

**Hint:** Pool wait, network, queue, serialize/decode, retry.

### Exercise 8 — Batch

200 batches/s, 100 items per batch, 5% of items fail.

**Question:** Ideal successful item writes/s?

**Hint:** 19,000 items/s, if 5% is out of 20,000 attempted items/s.

### Exercise 9 — Transaction

500 transactions/s, each transaction has 3 writes.

**Question:** Is this 1,500 TPS?

**Hint:** No; 500 TPS, roughly 1,500 item writes/s if every transaction commits fully.

### Exercise 10 — Pagination

A query returns page 1 with 100 records.

**Question:** Does this measure the latency to retrieve all 10,000 records?

**Hint:** No; only one page was measured.

### Exercise 11 — Cache

90% hit rate, cache read 2ms, DB miss path 50ms.

**Question:** Is reporting `DB p50=2ms` accurate?

**Hint:** No; that is the application cache path.

### Exercise 12 — Unindexed Query

A query returns 10 results but scans 10 million docs.

**Question:** Which additional metrics matter?

**Hint:** Scanned records/bytes, query plan, and index selectivity.

### Exercise 13 — Retry Amplification

1,000 logical requests, 200 requests retry once.

**Question:** Physical attempts and amplification?

**Hint:** 1,200 attempts, amplification 1.2.

### Exercise 14 — Timeout After Commit

Client times out, yet the DB updated the record.

**Question:** Should it definitely be counted as a failed write?

**Hint:** Unknown outcome; check operation ID/source.

### Exercise 15 — Conditional Conflict

100 clients contend for one seat; one client reserves it.

**Question:** Are 99 conflicts equal to 99 successful reservations?

**Hint:** No; track conflict outcome separately.

### Exercise 16 — Closed-Loop

100 threads, each waiting for a response before sending the next request.

**Question:** When response time doubles, what usually happens to offered rate?

**Hint:** It drops if there is no other workload; that is closed-loop.

### Exercise 17 — Coordinated Omission

A worker blocks for 2 seconds and does not send scheduled requests.

**Question:** What might the histogram hide?

**Hint:** The impact of arrivals skipped while the system stalled.

### Exercise 18 — Open-Loop Generator

The script sets 5,000 req/s, but the generator's CPU saturates and sends only 3,000.

**Question:** Which number should be recorded?

**Hint:** Both target 5,000 and actual issued 3,000, noting generator bottleneck.

### Exercise 19 — Multi-Region

A benchmark from the same AZ has p99=5ms; production clients are on another continent.

**Question:** Can you promise 5ms p99 to those clients?

**Hint:** No; RTT/routing differ.

### Exercise 20 — Strong vs Eventual Read

Test A uses eventual read; B uses strongly consistent read.

**Question:** Can you compare latency directly to decide?

**Hint:** No if the consistency requirement matches B.

### Exercise 21 — Hot Partition

Average cluster CPU is 30%, one partition worker is at 100%.

**Question:** Why is p99 still high?

**Hint:** Hotspot/queueing; average CPU hides the bottleneck.

### Exercise 22 — LSM Compaction

A 1-minute test yields 20k writes/s; a 1-hour test drops to 11k/s.

**Question:** What should be investigated?

**Hint:** Flush/compaction, disk, GC, cache, tombstones.

### Exercise 23 — Payload

Test A reads 1 KiB; B reads 1 MiB.

**Question:** Does `5k ops/s` mean the same capacity?

**Hint:** No; bytes/s, network, and deserialization differ.

### Exercise 24 — p99 Aggregation

Minute 1 has 10,000 requests at p99 20ms; minute 2 has 100 requests at p99 200ms.

**Question:** Is total p99 equal to 110ms?

**Hint:** No; the entire distribution must be merged.

### Exercise 25 — Server Time vs End-to-End

DB query execution is 10ms, API queue is 100ms.

**Question:** Is query indexing necessarily the first optimization path?

**Hint:** Not yet; inspect queue/pool and saturation.

### Exercise 26 — CDC

Source commit T0, CDC capture T1, broker T2, sink T3, search visible T4.

**Question:** From where to where is user-facing freshness lag measured?

**Hint:** T4 − T0.

### Exercise 27 — Goodput SLO

Offered 10,000 RPS: 9,000 successful under 100ms, 500 successful after 100ms, 500 failed.

**Question:** Rate meeting “successful under 100ms”?

**Hint:** 90% of 10,000.

### Exercise 28 — Cost

A benchmark spends \$30 for 15 million successful operations.

**Question:** Cost per million successes?

**Hint:** \$2/million, within the stated cost scope.

### Exercise 29 — Failure Capacity

Healthy cluster goodput is 5k/s; losing one node leaves 3k/s with p99 exceeding SLO.

**Question:** Which capacity should be reported for HA planning?

**Hint:** Both healthy and degraded SLO-compliant capacity.

### Exercise 30 — Design a Complete Benchmark

A Java service uses Redis cache-aside for Order, MongoDB as the source, Kafka CDC updating Elasticsearch, and Inventory in DynamoDB.

**Requirement:** Design the workload matrix, 3 measurement boundaries, load model, dataset, metrics, success criteria, retry handling, and failure tests.

**Hint:** Measure cache hit/miss separately, MongoDB point read, DynamoDB conditional reserve, HTTP checkout, CDC/search freshness; choose open-loop for incoming traffic, record source versions, p50/p95/p99 alongside errors/goodput; test cache restart, source failover, unknown commit, hot inventory, and CDC lag.

## 52. Template for Defining a Benchmark

Use this template before running:

```yaml
benchmarkId: orders-get-by-id-v1

objective:
  description: "SLO-compliant capacity for point read"
  target: "99% successful requests <= 100ms"
  maximumErrorRate: "0.1%"

operation:
  name: GetOrderById
  scope: "one driver call, one existing order"
  keyDistribution: "Zipfian, params specified separately"
  payload: "2 KiB typical, report distribution"
  consistency: "primary read, exact mode in config"
  success: "valid document, expected version/freshness"
  retries: "disabled in baseline"
  timeout: "200ms end-to-end driver call"

environment:
  databaseVersion: "record exact version"
  topology: "3 voting/data nodes, AZ/region documented"
  datasetRecords: 12000000
  index: "primary key"
  clientRegion: "same region, separate load node"
  cache: "disabled"
  tls: true

load:
  model: "open-loop"
  arrivalRatesRps: [1000, 2000, 3000, 4000, 5000]
  warmupMinutes: 5
  measureMinutes: 20
  repetitions: 3

report:
  latency: [p50, p90, p95, p99, p999]
  throughput: [offered, completed, successfulGoodput]
  outcomes: [success, notFound, conflict, timeout, error]
  resources: [cpu, memory, gc, network, disk, pool, queue]
  correctness: [validResponse, dataFreshness]
```

This is a **YAML documentation template**, not a directly runnable YCSB/k6 configuration. Values must be replaced and clarified according to actual goals.

### 52.1. Why Specify Repetitions?

A single run may be affected by compaction, GC, or a cloud noisy neighbor. Multiple runs reveal variance and prevent picking the “best-looking run” as the conclusion.

### 52.2. Why Define the Objective First?

If the goal is 99% of reads under 100ms, optimizing for maximum throughput regardless of p99 does not answer the business question.

## 53. NoSQL Load Testing Checklist

- [ ] Defined operation with start/end and outcome.
- [ ] Distinguished HTTP request, DB command, transaction, batch item, and workflow.
- [ ] Specified units: req/s, ops/s, tx/s, rows/s, bytes/s.
- [ ] Recorded offered load, achieved completions, and successful goodput.
- [ ] Did not exclude timeouts/errors from serving capacity.
- [ ] Stated histogram/percentile sampling method and measurement window.
- [ ] Did not infer p99 from averages or from per-minute p99s.
- [ ] Included client-side, driver-side, and server-side latency where needed.
- [ ] Identified pool wait, network, queue, execute, and decode boundaries.
- [ ] Selected open-loop/closed-loop appropriately and documented coordinated-omission policy.
- [ ] Verified the generator actually issued expected arrivals.
- [ ] Did not call concurrent thread count “requests/s”.
- [ ] Used Little's Law properly with mean and steady state.
- [ ] Benchmarked multiple load levels to find SLO-compliant capacity.
- [ ] Representative dataset size, shape, and key distribution.
- [ ] Separated hot/cold cache, hit/miss, TTL/invalidation.
- [ ] Included index/explain and query selectivity.
- [ ] Separated GET, query, scan, aggregation, write, CAS, batch, transaction.
- [ ] For writes, clarified ACK/durability/consistency semantics.
- [ ] For reads, clarified freshness and which replica serves them.
- [ ] For batches, reported RPC/s and successful items/s.
- [ ] For transactions, reported committed TPS and transaction size.
- [ ] For retries, reported logical vs physical attempts.
- [ ] For Java, recorded driver/JVM/GC/pool/serialization settings.
- [ ] Included warmup/ramp/sustained/drain phases and repetitions.
- [ ] Collected metrics for CPU, memory, disk, network, shards, pool, queue.
- [ ] Included long-running tests for compaction/TTL/repair/background jobs.
- [ ] Included failure/degraded tests and recovery timelines.
- [ ] For CDC, measured source-to-visible freshness, not only broker lag.
- [ ] Included correctness checks for stale reads, lost updates, oversell.
- [ ] Reported topology, region, versions, and cost.
- [ ] Did not conclude a database is “faster” when operations/guarantees differ.

## 54. Summary

To measure NoSQL performance meaningfully, first answer three questions:

**Latency of which operation?** From where to where: user request, Java method, driver command, server execution, transaction commit, or change visible in a search projection? These boundaries can differ by tens or hundreds of milliseconds.

**Throughput of what?** Offered requests/s, completed operations/s, successful transactions/s, item writes/s, bytes/s, and CDC events/s are different denominators. Only call a number “ops/s” when the operation and success criteria are clearly defined.

**What are the scope and measurement conditions?** Query shape, index, payload size, key distribution, cache hit rate, consistency, replication, region, transaction size, concurrency, open/closed load, retries, and timeouts all change the result. p50/p95/p99 are comparable only when populations and measurement methods are compatible.

Once your measurements are meaningful, step up offered load incrementally to observe the **throughput–latency–error curve**, use the SLO to choose operating capacity, and validate long-run compaction, Java GC, cache cold starts, failover, and downstream freshness.

**Core principle:** *Do not start with “how many QPS can the database handle?”. Start with “what constitutes a valid business-meaningful successful operation, where is it confirmed, how long does it take from which perspective, and under what load does the system still uphold that contract?”.* Only once answered do latency and throughput numbers become a reliable foundation for designing, optimizing, and selecting NoSQL systems.
