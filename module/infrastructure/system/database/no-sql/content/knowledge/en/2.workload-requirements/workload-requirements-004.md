# Latency, Throughput, Connections, and Service Level Objectives

## 1. Why Measure Workload Before Choosing or Designing a NoSQL Database?

An application can store data accurately and still fail its users. For example, an e-commerce service uses a document database to read product information. During normal hours, the product page renders in 100 ms; during a promotional sale, thousands of requests arrive per second, some page loads take 3–5 seconds, and the service begins throwing connection-exhaustion errors.

To understand and solve this situation, **data workload** and **service quality** must be described using measurable quantities:

- **Latency:** How long does it take for a single operation to complete?
- **Throughput:** How many operations does the system complete per unit of time?
- **Connections:** How many connections exist between the application and the database, and how are they used?
- **Service Level Objectives (SLO):** At projected load, how fast, accurate, and available must the system be?

These four quantities are interrelated but not interchangeable. Adding connections does not automatically increase throughput; high throughput does not guarantee low latency; low average latency does not guarantee a good experience for every customer.

In distributed NoSQL systems such as MongoDB, Cassandra, or distributed key–value stores, these factors are also shaped by **partition keys, data distribution across nodes, replication mechanisms, consistency levels, document sizes, and query patterns**. Consequently, data design and performance design must be considered together.

## 2. Latency: Time to Complete a Request

### 2.1. Clarify the Measurement Boundaries

The latency of a read request is the time from a defined start point until the result is received according to the chosen completion criterion.

Example:

```text
Client            API Server               NoSQL Cluster
  | -- HTTP GET --> |                           |
  |                 | -- Query product -------> |
  |                 | <-------- Result -------- |
  | <--- JSON ----- |                           |
  |_________________ API time __________________|
                    |____ DB time _____________|
```

Latency can be measured across at least three scopes:

| Scope | Start and End Points | Question Answered |
|---|---|---|
| Client-side latency | From client sending the request until receiving the full response | How long does the user wait? |
| API latency | From application receiving the request until completing the response | How long does the service take to process? |
| NoSQL operation latency | From driver initiating the DB call until receiving results or write ack | How much time does the database contribute? |

These measurements can differ due to network time, authentication, JSON serialization, business logic, queuing, retries, or multiple sequential DB calls.

When setting targets, always specify the **measurement target**, **operation type**, **start/end points**, and **handling of timeouts, errors, and retries**.

### 2.2. Reads, Writes, and Complex Queries Have Different Latencies

A point lookup by key may access a single partition and return a small record. A query filtering across multiple partitions, sorting large volumes of data, or aggregating millions of events can take far longer.

Similarly, two “successful write” calls may carry very different guarantees:

- The system received the operation and placed it in memory.
- The system flushed it to a durable commit log.
- A subset or majority of replicas acknowledged the write.
- A multi-step transaction committed successfully.

Therefore, never compare write latency between two databases without knowing their **write acknowledgment / durability level**. Ultra-low latency achieved by relaxing durability guarantees may be unacceptable for orders or financial transactions.

### 2.3. Mean, Median, and Percentiles

Suppose 100 product reads occur: most finish within tens of milliseconds, while a few wait much longer due to network hiccups, cache misses, or a node running compaction.

Commonly used statistics:

- **Mean (average):** Total duration divided by operation count; sensitive to extreme outliers.
- **p50 (median):** Roughly 50% of measurements do not exceed this value.
- **p95:** Roughly 95% of measurements do not exceed this value; the slowest tail makes up roughly 5%.
- **p99:** Roughly 99% of measurements do not exceed this value; reveals the “long tail” of the distribution.
- **Max:** The slowest measurement recorded in the window; highly sensitive to sample size and measurement glitches.

Sample report:

| Product Read API Latency Metric | Illustrative Value |
|---|---:|
| p50 | 24 ms |
| p95 | 95 ms |
| p99 | 280 ms |
| Mean | 42 ms |
| Application-configured timeout | 1,000 ms |

A “42 ms average” does not fully reflect the experience of slower requests. When an API calls multiple services or multiple partitions concurrently, a single slow branch can delay the final response. Hence, in distributed systems, p95 and p99 are often critical.

**Note:** p99 = 280 ms does not mean every request finishes under 280 ms; roughly 1% can be slower. Computing percentiles requires sufficient sample counts and consistent aggregation methods. Never average p99 values across multiple nodes to derive a system-wide p99.

### 2.4. Latency Is Composed of Multiple Segments

A useful breakdown:

```text
Total time
  = queuing time
  + connection pool wait time
  + network request time
  + DB execution time
  + network response time
  + data conversion / application processing time
  + retry time (if any)
```

This is a conceptual model; several phases may overlap under asynchronous execution. Use distributed tracing or instrumentation at the driver, API, and server layers to pinpoint where time is actually spent.

Example: database query latency is just 8 ms, yet the API exhibits a 900 ms p99. The bottleneck likely sits in connection queues, networking, thread pools, or non-DB steps; adding shards may not help at all.

## 3. Throughput: Work Completed Over Time

**Throughput** is the number of work units **completed** per second or per minute, using a clearly defined unit.

Common measurement units:

| Unit | Meaning | Typical Application |
|---|---|---|
| Requests per second (RPS) | API requests per second | API gateways, web services |
| Queries/Operations per second (QPS/ops/s) | DB queries or operations per second | Drivers or NoSQL clusters |
| Transactions per second (TPS) | Completed transactions per second | Business flows, multi-step transactions |
| MB/s or MiB/s | Byte rate read/written per second | Replication, data ingestion, scans |
| Events/s or records/s | Records/events processed per second | Telemetry, streams, ingestion |

**One RPS does not necessarily equal one QPS.** A single API request may issue 0 queries (cache hit), 1 query, or 5 queries; each query may in turn read multiple records. Never compare two numbers simply because both end in “per second.”

### 3.1. Offered Load vs. Successful Throughput

Suppose in 10 seconds, a system receives 25,000 requests, completes 23,000 successfully, and times out 2,000:

```text
Arrival rate          = 25,000 / 10 = 2,500 req/s
Successful throughput = 23,000 / 10 = 2,300 req/s
Failure rate          =  2,000 / 25,000 = 8%
```

Reporting only “2,500 RPS” misleads stakeholders into thinking the system cleanly handles that load. Performance reports must state **offered load**, **completed throughput**, **error rate**, and **latency** together.

### 3.2. Throughput Does Not Scale Indefinitely

As client request concurrency rises, throughput initially increases nearly linearly. Once a resource hits its limit—such as CPU, I/O, network bandwidth, a hot partition, or a connection pool—operations begin queuing.

```text
Completed Throughput
 ^
 |                      ____________
 |                  ___/
 |              ___/
 |          ___/
 |      ___/
 |  ___/
 +----------------------------------> Offered Load
                     ^
            near saturation zone

Latency typically rises sharply as load nears the saturation zone.
```

Real-world curves can be harsher: under overload, throughput sometimes drops due to retries, timeouts, resource contention, or garbage collection. Capacity must always be reported alongside latency and error rate at that load. “The DB achieves 20,000 ops/s” is meaningless if p99 at that load is 10 seconds.

### 3.3. Distinguish Reads and Writes

The same 5,000 ops/s can represent vastly different workloads:

- System A: 95% key reads, 5% small-document writes.
- System B: 20% reads, 80% writes across many indexes.
- System C: 80% reads, each scanning multiple partitions.

Operational outcomes differ due to read/write costs, index updates, compaction, replication, and result sizes. When stating throughput, include the **read/write mix, query types, data sizes, and consistency level**.

## 4. Connections: Communication Resources Between Application and Database

### 4.1. Connections Differ from Active Requests

A **connection** is typically a network connection/session maintained by a driver to a database node or proxy. An **in-flight operation** is an operation sent but not yet completed. **Concurrency** is the number of simultaneous operations actively executing or awaiting execution within the measured scope.

These three concepts are distinct:

- One connection can serve multiple operations sequentially.
- Depending on protocol and driver, one connection may serve one or multiple operations concurrently (multiplexing).
- An operation waiting for a connection still adds to response latency even before reaching the database.
- An application can hold hundreds of open connections while executing only a few queries.

You cannot infer “500 connections = 500 queries/s” or “500 connections = 500 concurrent queries” without knowing how the driver and protocol manage connections.

### 4.2. Connection Pools

Most applications use a **connection pool**: a group of pre-opened or lazily opened connections reused across requests to avoid the overhead of repeatedly establishing new connections.

```text
                  API instance A
         +----------------------------+
Request ->|    Connection pool       |
Request ->|   [C1] [C2] [C3] ...      |----> NoSQL nodes
Request ->|  wait queue (when busy)  |
         +----------------------------+
```

Parameters you typically need to know (exact names vary by driver):

| Parameter | Impact |
|---|---|
| Minimum pool size | Optionally keeps a baseline number of connections open |
| Maximum pool size | Caps connections per pool |
| Connection acquisition timeout | How long a request waits for a connection |
| Connection idle timeout/lifetime | When idle or aged connections are closed |
| Server selection/discovery timeout | How long the driver waits to locate an eligible node |
| Max in-flight requests | Caps active requests, potentially separate from connection cap |

If a single instance has a max pool of 20 connections, and autoscaling grows the service from 5 to 30 instances, the theoretical configured maximum climbs from 100 to **600 connections**. Actual socket counts also depend on node count, separate pools, topology, per-node driver connections, and traffic utilization.

Therefore, plan connections at the **application-wide and cluster-wide scale**, not per individual process.

### 4.3. Too Few or Too Many Connections Both Cause Problems

**Too few connections:** Requests queue inside the driver; the DB may not even be busy yet the API slows down. Check connection wait times, active/idle connections, pending requests, and queue depth.

**Too many connections:** Consumes memory, file descriptors, TLS overhead, state tracking, and CPU due to contention; easily overloads the database or proxy. Enlarging the pool when DB nodes are already saturated can worsen wait times and errors.

**Short-lived connections opened continuously:** Opening/closing a connection per request incurs handshake overhead and raises latency; typically reuse client/driver instances across the application lifecycle.

**Single-node saturation:** Cluster-wide connection count may appear normal while one node holds excessive requests due to a hot partition or routing behavior.

### 4.4. Connection Characteristics in Distributed NoSQL Systems

Never apply a single pool-size formula across all products:

- MongoDB drivers typically manage pools per known server in the topology; actual socket count depends on pool settings, monitoring, and server count.
- Cassandra drivers are typically topology-aware and route requests to nodes matching the partition key and consistency level; their concurrency model differs from relational DB drivers.
- Key–value stores like Redis often use fewer reused connections and may support pipelining or multiplexing depending on the client library.

The common rule is observing **actual connections, concurrent operations, queues, and per-node limits**, and consulting the configuration documentation of your specific product and driver.

## 5. Relationship Between Latency, Throughput, and Concurrency

A useful relationship in steady-state systems is **Little's Law**:

```text
L = λ × W

L : average number of work items in the system
λ : average completion rate (work units/second)
W : average time a work unit spends in the system (seconds)
```

For example, a service steadily completes 2,000 DB ops/sec, with each operation taking 40 ms on average from entry to exit of the measured scope:

```text
λ = 2,000 ops/sec
W = 40 ms = 0.04 seconds
L = 2,000 × 0.04 = 80 average concurrent operations
```

This shows that within the measured scope, an average of ~80 operations are being processed or queued at any instant. **80 is not the pool size to configure**, because one connection may handle multiple operations, a request may hold different connections across phases, and drivers may maintain separate queues.

Little’s Law uses **steady-state averages**, not p95 or p99 in place of `W`. When a backlog grows unboundedly, concurrency is no longer in steady state; do not use this formula to claim the system has sufficient capacity.

### 5.1. Example Under Increasing Load

Suppose the same key-lookup API is tested:

| Offered Load | Successful Throughput | Mean Latency | p99 | Interpretation |
|---|---:|---:|---:|---|
| 500 req/s | 500 req/s | 15 ms | 45 ms | Headroom available |
| 1,500 req/s | 1,500 req/s | 25 ms | 100 ms | Load rises, still responsive |
| 2,200 req/s | 2,180 req/s | 90 ms | 800 ms | Saturation begins |
| 3,000 req/s | 2,100 req/s | 450 ms | 2,500 ms | Overloaded, timeouts/retries likely |

These numbers illustrate one scenario. Crucially, 3,000 req/s offered load **does not** mean the system handles 3,000 req/s. Falling completed throughput and spiking p99 indicate the need to shed load, optimize queries, or add capacity at the real bottleneck.

### 5.2. Why Does p99 Rise Earlier Than Expected from the Mean?

When a subset of requests hits cache misses, waits for connections, or reads a hot partition, they form a long tail. If an API fans out to multiple services or shards, a single slow branch stretches overall response time. Optimizing p99 requires eliminating intermittent stalls, not merely speeding up the “typical” query.

## 6. NoSQL Factors Affecting the Three Operational Metrics

### 6.1. Partition Keys and Hot Data

Distributed NoSQL systems typically determine where data is stored and retrieved via a **partition key / shard key**. If every event carries `tenant_id = 'hot-tenant'` and lands on a single partition, one node can saturate even while cluster-wide average CPU stays low.

Example key designs for logs:

| Design | Risk / Strength |
|---|---|
| `tenant_id` only | A large tenant can overheat a single partition |
| `(tenant_id, day)` | Spreads across days, yet a massive tenant within one day can still overheat |
| `(tenant_id, day, bucket)` | Distributes writes across buckets; reads must query and merge multiple buckets |

Key selection requires knowing query patterns and load distribution. Adding buckets distributes writes but complicates reads and introduces fan-out. No single partition key fits every workload.

### 6.2. Document / Record Size

Returning an entire 2 MB document for a page needing only product name and price wastes network, CPU, and memory. Projection—selecting only required fields—cuts payload transfer; pagination prevents oversized responses. Still, disk reads and projection gains depend on the storage engine and indexes.

For documents with frequent small partial updates, deeply nested oversized structures can increase write cost, contention, or hit product-specific document size limits.

### 6.3. Indexes and Query Types

An indexed key lookup differs sharply from a full collection scan. Filtering, sorting, aggregation, and search queries require matching indexes; redundant indexes inflate write cost and storage size.

Never validate “5,000 QPS” using only key-lookup tests when production traffic mixes aggregations, sorts, unindexed queries, and varying selectivity.

### 6.4. Replication and Consistency

Replication improves fault tolerance and, in certain setups, distributes read load. However, operations waiting for multiple replica acknowledgments can raise write latency or drop completion rate when a replica lags.

For example, reads requiring stronger consistency may need extra cross-node coordination or wait for up-to-date nodes; reading from a nearby replica can be faster, though data freshness depends on the consistency mechanism.

Every benchmark measurement must record **read/write concern, consistency level, geographic regions, and topology** to be meaningful.

### 6.5. Caching and System State

When working sets reside in memory, queries are generally faster than reading from secondary storage. After restarts, shifting working sets, or cache refreshes, p95/p99 can change substantially.

Some storage engines require compaction, generating background I/O load. TTL expiration, tombstones, garbage collection, snapshots, backups, and replica sync also affect latency. Load tests must run long enough to observe steady state alongside key background activities.

### 6.6. Geographic Placement and Networking

An application in one region calling a DB in another pays round-trip network latency on every exchange. If one request issues multiple sequential reads, network latency compounds. Multi-region data placement must balance latency, replication cost, fault tolerance, and consistency.

## 7. Service Quality Targets: SLI, SLO, and SLA

### 7.1. Three Distinct Concepts

- **SLI (Service Level Indicator):** A quantitative metric measuring actual service quality, such as the ratio of successful requests or responses under a latency threshold.
- **SLO (Service Level Objective):** A concrete target set for an SLI over a defined time window.
- **SLA (Service Level Agreement):** A quality commitment contract with customers, typically specifying obligations, credits, or remedies if missed.

SLOs are engineering tools for operations, usually tighter and measured continuously. SLAs may reference similar indicators but represent binding commitments between parties. Not every SLO becomes an SLA.

### 7.2. Defining a Measurable SLI

Example for a product-read API:

> Over a 30-day window, at least **99.9%** of valid `GET /products/{id}` requests must return an accurate status and full response body in **200 ms** or less, measured at the API gateway.

Here:

- **Target:** Product GET API.
- **Denominator:** Valid requests, per the service’s measurement definition.
- **Good requests:** Accurate response *and* returned within 200 ms.
- **Threshold:** 99.9% good requests.
- **Window:** 30 days.
- **Measurement point:** API gateway.

We can define:

```text
Good-request SLI (%) =
    100 × (valid requests returning accurate results in ≤ 200 ms)
          / (total valid requests)
```

Timeouts and server errors reduce the good-request ratio. Clearly specify handling of client-canceled requests, 4xx invalid-parameter errors, synthetic probes, retries, and gateway errors. Avoid arbitrarily excluding slow or failed cases just to make dashboards look better.

A **combined latency-and-error SLO** like the above directly answers whether users receive usable responses in time. Services should still track p50/p95/p99, error rates, and availability separately for diagnostics.

### 7.3. Error Budget

If the target is 99.9% good requests, the budget for “bad” requests is:

```text
Error budget = 100% - 99.9% = 0.1%
```

In a window with 20,000,000 eligible requests:

```text
Bad-request budget
    = 20,000,000 × 0.001
    = 20,000 requests
```

All errors, timeouts, and responses exceeding 200 ms defined as bad consume that budget. This tracks tolerance for degraded quality against chosen criteria—not a license to cause outages intentionally.

For a 99.9% **time-based availability** SLO over a fixed 30-day window, the maximum allowed downtime is:

```text
30 days × 24 hours × 60 minutes × (1 - 0.999)
= 43.2 minutes
```

A time-based budget differs from a request-based budget; never mix the two calculations. If peak-hour traffic far exceeds baseline, a single minute of failure can ruin huge numbers of requests even though downtime looks brief.

### 7.4. SLOs for Different Operation Types

| Workload | Example Technical Target | Clarifications Needed |
|---|---|---|
| Product data reads | API p95 ≤ 120 ms at target load; success rate ≥ 99.9% | Cache hit ratio, document size |
| Order placement | Transaction accuracy ≥ 99.95% and latency within dedicated threshold | Atomicity, deduplication, durable acknowledgment |
| Telemetry ingestion | Sustain ≥ 50,000 events/s, error rate ≤ 0.1% | Event size, retry policy, tail lag |
| Analytical queries | p95 ≤ 5 s for defined query classes | Scan volume, concurrent query users |
| Search sync | 99% of changes appear in index within ≤ 10 s | Propagation lag and sync errors |

The numbers above are **SLO design examples**, not universal presets for every project. Every SLO must be agreed upon with product stakeholders and verified by real measurements.

### 7.5. Tying SLOs to User Experience and Correctness

Never set only “DB p99 < 50 ms” if the API still responds slowly or inaccurately. Final objectives must reflect user experience and functional correctness. Database metrics serve as supporting signals for analysis and alerting.

For instance, in a payment system, data written “super fast” without durable acknowledgment or duplicate protection still fails quality standards. Speed only matters alongside guarantees of data correctness.

## 8. Building a Workload and Capacity Profile

Before configuring a database, build a **workload profile** per operation group.

A minimal profile can include:

| Attribute | Example |
|---|---|
| Request types | Product get-by-ID, cart update, event write |
| Read/write ratio | 75% reads, 25% writes |
| Average / peak-hour load | 1,000 / 4,000 API req/s |
| Traffic skew | 20% of keys receive 80% of accesses, if observed in reality |
| Data size | 2 KB average document; 100 KB p99 |
| Record count | 50 million documents; growing 2 million/month |
| Target latency | Read p95 ≤ 100 ms; read p99 ≤ 300 ms |
| Consistency level | Per business requirement of each read/write type |
| Burst profile | Promotions, synchronized telemetry bursts |
| Topology | Node count, shards, replicas, geographic regions |

Input figures should come from production telemetry, access logs, and observable metrics. Where data does not exist yet, explicitly flag assumptions to replace after pilot deployment.

### 8.1. Initial Concurrency Calculation Example

An API is projected to run at **2,000 req/s**, with 70% reads averaging 35 ms and 30% writes averaging 70 ms. Assuming each API request maps 1-to-1 to a single DB operation and all measurements share the same scope:

```text
Average W = 0.70 × 35 ms + 0.30 × 70 ms
          = 45.5 ms = 0.0455 s

L = 2,000 × 0.0455 = 91 average operations
```

The figure 91 helps visualize average concurrency under Little’s Law. It **does not automatically prescribe** setting the pool size to 91 or needing 91 connections. Inspect how the driver multiplexes requests per connection, instance count, server count, queuing, peak load, and failure headroom.

If traffic suddenly triples while the cluster sustainably handles only 2,500 req/s, the system will queue, fail fast, or shed load; opening more connections creates zero extra CPU or disk capacity.

## 9. Load Testing to Find Safe Operating Thresholds

### 9.1. Test Types

| Test Type | Execution Method | Purpose |
|---|---|---|
| Baseline | Low, steady load | Establish initial latency/throughput reference |
| Load test | Run projected normal and peak-hour loads | Verify SLOs at target traffic |
| Stress test | Push load past projected capacity | Find saturation point and failure behavior |
| Spike test | Sudden brief traffic surge | Verify queuing, autoscaling, and backpressure |
| Soak / endurance | Sustain load for many hours | Expose memory leaks, compaction, cache, and disk issues |
| Failure test | Disrupt a node/replica or network link in staging | Observe failover, retries, and latency during faults |

For NoSQL workloads, test data must match production in **record count, sizes, key distribution, indexes, read/write mix, and consistency level**. A test with 1,000 sample documents poorly represents a production system with hundreds of millions of documents and multiple hot partitions.

### 9.2. Load Generation Mechanics Affect Results

A **closed-loop** load generator waits for the prior request’s response before sending the next. When the system slows down, it automatically sends fewer requests; measured load drops right when you want to observe overload behavior.

An **open-loop** load generator attempts to emit requests at the scheduled rate regardless of slow responses; this is typically better for measuring responsiveness when real demand keeps arriving. However, it requires sufficient resources on load-generator machines and accurate accounting for delayed or unsent requests.

**Coordinated omission** occurs when measurements ignore the wait time during which requests should have arrived while a generator stalled waiting for replies. This can make reported p99 look better than reality. Choose tooling and arrival schedules aligned with test goals; record both queuing delays and rejected requests.

### 9.3. A Practical Testing Procedure

1. Define APIs/queries, target load, correctness criteria, consistency level, run duration, and SLOs.
2. Prepare a representative dataset including both popular and cold keys.
3. Verify the load generator has ample CPU, network, and client workers so it does not become the bottleneck.
4. Warm up at low load, let the system stabilize, and capture baseline metrics.
5. Step up load incrementally, recording successful throughput, errors, p50/p95/p99, connection counts, and queue wait times.
6. Monitor every DB node: CPU, memory, I/O, network, hot partitions, replica lag, compaction, GC, and pool usage.
7. Run long enough to capture background activity; test behavior during faults and post-recovery.
8. Identify the highest load where **all SLO criteria still pass**, plus headroom for spikes or failures.

When changing data design or infrastructure, reuse the exact same test conditions for meaningful comparisons.

### 9.4. Metrics to Observe Together

```text
Application / API
  - Incoming request rate, successful throughput
  - Response time p50/p95/p99
  - 4xx/5xx/timeout rates, retries
  - In-flight requests, queue depth

Driver / Connections
  - Active/idle/opening connections
  - Pool wait time, acquisition timeout
  - In-flight requests, retries, and server selection

NoSQL cluster
  - CPU, RAM, disk IOPS/latency, network
  - Read/write ops, query latency
  - Hot partitions, scatter-gather, scans
  - Cache hit rate, compaction/GC, replica lag
```

Dashboards should allow slicing by **time, endpoint, query type, node, and shard/partition**. Cluster-wide averages can hide a single overloaded node.

## 10. How to Respond When the System Is Slow or Overloaded

Work from measured symptoms to root causes; avoid treating a single knob like “connection count” as a universal fix.

| Symptom | Common Causes | Diagnostic / Remediation Path |
|---|---|---|
| High API p99, fast DB queries | Pool wait, app processing, network, retries | Trace each phase; measure pool wait and queues |
| Pool full while DB CPU is low | Pool too small, connection leak, concurrency cap | Audit connection borrow/release; tune per driver |
| Increasing connections worsens p99 | DB saturated, I/O or CPU contention | Bound concurrency, optimize queries, scale the bottleneck |
| Low cluster CPU, one node overloaded | Hot partition or imbalanced distribution | Measure load per shard/key; revisit partitioning |
| Slow reads on cache miss | Disk access needed, suboptimal indexes | Inspect execution plans, indexes, cache hit rate |
| Periodic write slowdowns | Compaction, replication, index write amplification | Track background I/O, tune/spread load, revisit write design |
| Error spike during traffic burst | Unbounded queues, retry storms, long timeouts | Add backpressure, bounded timeouts, capped retries with jitter |
| Good p50 but very high p99 | Rare heavy queries, fan-out, slow node, GC | Trace slow outliers; inspect individual nodes |
| Performance drops after adding nodes | Rebalancing, replica sync, network, routing | Measure data-movement phase; verify topology |

### 10.1. Query and Data Model Optimization

Start by asking: what do the slowest operations read or write? Do they filter properly by partition key? Are matching indexes present? Are they returning more fields than needed? Are they using size-bounded pagination?

In NoSQL, changing **how records are grouped, designing partition keys, or adding query-specific read models** often matters more than upgrading hardware. Yet denormalizing for read speed must be paired with update strategies and consistency controls for duplicated data.

### 10.2. Caching

Caching cuts DB read load when many requests repeat the same data. Decide:

- Which data is cached, and under what key?
- What is the TTL, and when is it invalidated or refreshed?
- When underlying data changes, is serving slightly stale cache entries briefly acceptable?
- When cache entries expire simultaneously, how do you prevent a thundering herd hitting the DB?

Never use caching to mask correctness or consistency flaws in critical workflows. Data such as account balances or available seats requires far stricter design than product catalog descriptions.

### 10.3. Backpressure, Timeouts, and Retries

When requests arrive faster than capacity, the system needs throttling controls:

- **Concurrency limits** or bounded queues in the application to prevent unbounded load buildup.
- **Timeouts** aligned with total request time budgets; driver timeouts should fit inside upstream timeouts.
- **Fail fast** or return controlled overload statuses once capacity is exhausted.
- **Bounded retries with exponential backoff and jitter** for transient errors; never retry non-idempotent operations blindly.
- **Idempotency keys** or deduplication mechanisms for writes that might be re-sent.

For instance, if every client immediately retries three times when one node slows down, incoming load on that node multiplies and prolongs the outage. Retries must be budgeted and monitored as part of total load.

### 10.4. Scale the Actual Bottleneck

If one node’s disk is maxed out on IOPS, adding connections will not make the disk faster. If every request hits one hot key, adding nodes may not distribute that load. If latency comes from cross-region networking, adding DB CPU may yield no gain.

Scaling actions can include upgrading node resources, re-sharding data, adding read replicas, tuning indexes, or isolating analytical workloads from transactional paths. Every action must tie back to metrics proving where the limit lies.

## 11. Example: Designing SLOs and Load Capacity

Suppose an API service uses a NoSQL document database to serve a product catalog.

**Context:**

- Normal hour: 600 req/s; projected peak hour: 2,000 req/s.
- Most requests look up by `product_id`; some fetch filtered product lists.
- Catalog responses average a few KB, though some products carry large metadata.
- The API must return accurate responses; product descriptions may be cached within agreed freshness limits.

**Proposed Measurement Targets (Illustrative):**

| Criterion | Specification |
|---|---|
| Good-request SLO | ≥ 99.9% of valid GET requests return accurate results in ≤ 200 ms over 30 days |
| Load-test thresholds | At 2,000 req/s, p95 ≤ 120 ms and p99 ≤ 300 ms; error rate ≤ 0.1% |
| Measurement scope | At API gateway, per endpoint; DB driver metrics for diagnostics |
| Connection checks | Zero prolonged pool waits or acquisition timeouts at committed load |
| Cluster checks | No sustained node/partition saturation; headroom survives a single-node fault per system requirements |

A load test showing p99 ≤ 300 ms does not automatically prove an SLO of “99.9% within ≤ 200 ms”; measure the exact share of requests meeting 200 ms separately. Nor does a single short benchmark prove a long-term SLO.

**Steps Applied in Design:**

1. Sample real queries and separate point lookups from multi-condition filters.
2. Ensure common queries have indexes and project no unnecessary fields.
3. Inspect access key distribution to spot ultra-popular products or oversized records.
4. Use a driver pool managed across the application lifecycle; compute total connections under autoscaling.
5. Monitor API latency, driver pool wait, query latency, errors, and per-node metrics.
6. Test at 600, 2,000, and above 2,000 req/s, including traffic spikes and node failures.
7. If an SLO fails, locate the slow layer before deciding to enlarge pools, add nodes, or alter the data model.

Early on, a service might need only a single DB and a cache. Introducing new technologies or overhauling the storage model should be driven by measured data and real operational costs.

## 12. Mistakes to Avoid

**“Adding connections definitely increases QPS.”** Connections are only one resource. If the bottleneck is CPU, I/O, a hot spot, or replication, adding connections can make the system slower.

**“p99 under 100 ms means all requests finish under 100 ms.”** False. Roughly 1% of samples can exceed that threshold; also check timeouts, errors, and sample size.

**“The DB hits 10,000 ops/s, so the API can sustain 10,000 req/s.”** False. One API request may issue multiple DB operations, incur extra processing, scan multiple records, or call other services.

**“Average latency is enough for setting SLOs.”** False. Averages hide slow requests; good SLOs should reflect desired user experience, such as the ratio of good requests within a latency threshold.

**“More data inevitably reduces throughput at the same fixed rate.”** You cannot infer that from size alone. Performance also depends on access patterns, indexes, caching, record sizes, key distribution, and resource sizing.

**“Benchmarking with 1,000 records proves the system scales to 100 million records.”** False. Data volume, index depth, cache fit, and partitioning heavily affect behavior.

**“An SLO is just a p95 number without a time window.”** Insufficient. An SLO requires measurement units, measurement point, eligible request scope, evaluation window, and rules for errors or exclusions.

**“Increasing retries stabilizes an overloaded system.”** Unbounded retries usually amplify overload. Use timeouts, concurrency limits, backoff, and idempotency controls.

## 13. Self-Practice Exercises

### Exercise 1: Concurrency Volume

A database read service runs at 1,200 ops/s in steady state, with an average round-trip operation time of 50 ms from send to completion.

1. By Little’s Law, how many operations on average are inside the measured scope?
2. Can you conclude the pool needs that exact number of connections? Why or why not?

**Hint:** `L = 1,200 × 0.05 = 60` operations. Required connection count depends on the driver, multiplexing support, instance count, query routing, and resource caps. You cannot derive it directly from `L`.

### Exercise 2: Throughput and Error Rate

Over 60 seconds, a benchmark sends 150,000 requests; 141,000 succeed and 9,000 time out.

1. What is the average offered load in requests/s?
2. What is the successful throughput in requests/s?
3. What is the error rate? Should you claim the system “handles 2,500 RPS”?

**Hint:** Offered load is 2,500 req/s, successful throughput is 2,350 req/s, and timeout rate is 6%. That load fails requirements if the error SLO is below 6%.

### Exercise 3: Finding the Bottleneck

An API has a p99 of 1,200 ms, yet DB query p99 is only 30 ms. Driver metrics show 400 ms waiting on the connection pool for some requests, and DB CPU sits around 40%.

**Question:** Which component should you investigate first?

**Hint:** Inspect pool wait times, client reuse, connection leaks, in-flight request counts, and pool limits relative to instance count. There is no evidence yet that adding DB nodes or changing schemas would fix 400 ms of pool waiting.

### Exercise 4: Defining an SLO

A development team wrote: “The API must be fast and 99.9% available.” Rewrite this into a verifiable target.

**One phrasing:** “Over a 30-day window, at least 99.9% of valid GET requests received at the API gateway return accurate results within 250 ms; timeouts and server errors count as bad requests.” Then explicitly define client cancellations, invalid input errors, start/end timestamps, and metric aggregation rules.

## 14. Conclusion

When designing a NoSQL-backed system, examine **latency, throughput, concurrency, connection limits, and SLOs** together. Latency reflects wait time; throughput reflects completed work; connection pools partly govern how the application interacts with the DB; SLOs turn user-experience goals into verifiable criteria.

A reliable system does more than score high throughput in a synthetic key-lookup benchmark. It must uphold latency and correctness under real-world traffic—even during hot partitions, cold caches, traffic spikes, or node failures. Profiling workloads, instrumenting multiple metric layers, testing with representative data, and scaling the true bottleneck form the foundation for sound NoSQL operational decisions.
