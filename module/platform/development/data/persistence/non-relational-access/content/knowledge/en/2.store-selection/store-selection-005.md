# Latency, Throughput, Scalability, and Access Cost

## 1. Why Do These Four Criteria Determine Data Store Selection?

When building a Java application, choosing a non-relational data store is not just picking among document, key–value, wide-column, and graph models. A design with a reasonable data model can still fail if every read takes too long, the system cannot sustain peak-hour traffic, it fails to scale as data grows, or operational costs exceed budget.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, candidates are typically examined through **MongoDB, Redis, Cassandra, and Neo4j**. Each technology has its own data model, drivers, query styles, indexing, consistency guarantees, transactions, and scaling model. This lesson focuses on four related yet non-interchangeable metrics:

- **Latency:** how long a single operation takes from start to result.
- **Throughput:** how many useful operations are completed per unit of time.
- **Scalability:** how the system responds as traffic, data volume, or user count grows.
- **Access cost:** the resources and money paid to execute, maintain, and protect read/write paths.

The goal is to know how to **describe a workload, measure the right metrics, explain root causes, and make conditional decisions**, rather than picking a database from a single benchmark number.

## 2. Latency: What Is the User Waiting For?

### 2.1. Define Exact Start and End Points

Suppose the API \`GET /orders/{id}\` calls a MongoDB repository. There are at least three measurement scopes:

| Scope | Measured From... To... | Used to Answer |
|---|---|---|
| **Database execution** | Server receives and processes the query | Are the query/index/disk on the server efficient? |
| **Repository call** | Java invokes the driver until data mapping completes | How much time does a storage operation actually cost the application? |
| **End-to-end request** | Client sends request until receiving response | What is the user or calling service experiencing? |

Latency from the application's perspective can be approximated as:

\[
L_{\text{repository}} \approx L_{\text{wait-for-connection}} +
L_{\text{network}} + L_{\text{server}} +
L_{\text{transfer}} + L_{\text{decode/map}}
\]

Here, each component can be affected by load, topology, result size, and configuration. If a use case calls the data store multiple times sequentially, their latencies add up; if called in parallel, duration is usually dominated by the slowest branch plus coordination overhead.

Illustrative example: server query execution takes 4 ms, while waiting for a connection takes 8 ms, network round-trip takes 6 ms, and data conversion takes 2 ms; the repository call takes about **20 ms**. Looking only at server execution time and concluding the API "takes 4 ms" is unfounded.

### 2.2. Averages Are Not Enough: p50, p95, p99

If you sort 1,000 response times from lowest to highest:

- **p50** (median): about 50% of samples do not exceed this value.
- **p95:** about 95% of samples do not exceed this value; the remaining 5% can be slower.
- **p99:** about 99% of samples do not exceed this value; reflects part of *tail latency*.

For example, a measurement set has p50 = 12 ms, p95 = 45 ms, and p99 = 150 ms. An average query may look fine while 1% of operations are very slow. Out of 10,000 operations, roughly 100 fall into the slowest p99 region; this describes the observed distribution and does not guarantee that every future batch of 100 operations has exactly one slow result.

A **Service Level Objective (SLO)** should state explicitly: *"Over a 30-day measurement window, at least 99% of cart lookup requests complete under 100 ms, measured from API ingress to response."* You must also add requirements for correctness, success rate, data freshness, and corresponding load. An API SLO and a repository SLO are two distinct scopes.

### 2.3. Why Does Latency Spike Under High Load?

When resources such as CPU, connection pools, disk I/O, or network approach capacity, requests must wait in queues. Latency rises due to **queueing** even when server processing time per command changes very little. Typical causes:

1. Queries scan too many items due to missing indexes or mismatched filter conditions.
2. A few keys or partitions receive excessive traffic (*hot key/hot partition*).
3. Many Java tasks wait on occupied connections, threads, or event loops.
4. Replicas, nodes, or networks are busy; queries span multiple nodes.
5. Cache misses or cache rebuilds make the read path more expensive.
6. Deep pagination, large payloads, complex object mapping, or GC pauses.

**Latency is the outcome of the entire access path**, so it must be observed from the application through the driver to the data store.

## 3. Throughput: How Much Useful Work Is Completed?

Throughput is typically measured in:

- **Requests/second (RPS):** API requests completed per second.
- **Operations/second (ops/s):** database operations completed per second, specifying reads, writes, batches, or commands.
- **Bytes/second:** rate of data transferred over the network or written/read at the storage layer.

**One API request does not necessarily equal one database operation.** For instance, serving a single request might read a profile, read a permissions table, and write an event. A batch operation might process 200 documents in a few network round-trips; the driver may still send multiple commands or the server may perform multiple units of work.

Distinguish **offered load** (incoming work submitted) from **completed throughput** (work actually finished). If a load generator sends 20,000 requests/s while the server completes only 6,000 requests/s and queues grow continuously, sustainable throughput is not 20,000 requests/s.

### 3.1. Workload Conversion Formula

For request types \`i\`:

\[
Q_{\mathrm{db}} \approx \sum_i R_i \times A_i
\]

Where:

- \`R_i\`: requests/second of type \`i\`.
- \`A_i\`: average database operations per request of type \`i\`.
- \`Q_db\`: approximate database operations/second.

With caching, \`A_i\` depends on hit/miss ratios and refresh behavior. If operations touch multiple partitions/nodes, the same number of client commands can generate vastly different internal workloads.

**Example with hypothetical figures:** a service handles a peak load of **3,000 requests/s**, split 70% reads and 30% writes:

| Request Type | Requests/s | Database Operations/Request | Total Operations/s |
|---|---:|---:|---:|
| Read | 2,100 | 2 | 4,200 |
| Write | 900 | 1 | 900 |
| **Total** | **3,000** | — | **5,100** |

If each database operation returns an average payload of 1.5 KiB, the hypothetical response data volume alone is roughly \`5,100 × 1.5 = 7,650 KiB/s ≈ 7.47 MiB/s\`, **excluding** request payloads, headers, replica traffic, and other overhead. Network sizing must measure actual sizes per operation type; do not assume one uniform size across all commands in a heterogeneous workload.

### 3.2. Relationship Between Throughput, Latency, and Concurrency

For a system in steady state, **Little's Law** states:

\[
N = \lambda \times W
\]

Where \`N\` is the average number of work items in the system, \`\lambda\` is completed items per second, and \`W\` is the average time each item spends in the system (including queueing).

If an API completes 3,000 requests/s with an average duration of 40 ms:

\[
N = 3,000 \times 0.040 = 120 \text{ average concurrent requests}
\]

This is a relationship among **average values** in a steady-state system, not a formula to predict p99 or the exact thread/connection count to allocate. If response time climbs to 200 ms while holding 3,000 requests/s, average in-flight/queued requests rise to about 600. In practice, request concurrency may be capped by threads, queues, pools, or backpressure, causing throughput to drop and errors to rise.

### 3.3. Batching and Pipelining Are Not Free

Grouping commands can reduce network round-trips:

- **Redis pipelining** sends multiple commands without waiting for individual responses; it reduces round-trip impact, yet still consumes CPU, network, and queue memory. Pipelining **does not** automatically make the group atomic.
- **MongoDB bulk writes** can reduce overhead and improve processing efficiency; distinguish ordered vs. unordered execution, partial failures, and idempotency.
- **Cassandra prepared statements** reduce query parsing overhead and bind parameter types; Cassandra batches primarily serve write-coordination semantics and are not a default throughput optimization, especially across unrelated partitions.
- **Neo4j** should avoid many consecutive small queries for the same graph traversal; combining them appropriately into one bounded Cypher query reduces round-trips, though execution plans must be checked.

Optimization techniques must be measured by **completed business work**: batching looks faster on paper, yet an oversized command can spike p99 latency and risk out-of-memory errors.

## 4. Scalability: Scaling What, and How?

### 4.1. Three Axes to Distinguish

| Scaling Axis | Question | Common Risks |
|---|---|---|
| **Traffic** | Going from 2,000 to 20,000 ops/s, do SLOs still hold? | CPU, indexes, queues, hot keys, connection pools |
| **Data volume** | Going from 100 GiB to 20 TiB, do queries remain efficient? | Index bloat, compaction, backups, partitioning, migrations |
| **Footprint/topology** | How does it handle multiple regions or node/zone failures? | Cross-region latency, replication, quorums, failover, network costs |

**Vertical scaling (scale up)** increases a single machine/node's resources: CPU, RAM, disk, and bandwidth. It can be simple but hits hardware ceilings and steep pricing tiers.

**Horizontal scaling (scale out)** adds nodes. This improves workload capacity only if data and queries distribute effectively, the system has suitable partitioning/coordination mechanisms, and no hot key or shared bottleneck stalls progress.

### 4.2. Partitioning and Hot Spots

In distributed stores, the **partition key/shard key** dictates how data and work are distributed. A skewed key forces one node to absorb most traffic even when the rest of the cluster has spare capacity.

Example storing view history:

~~~text
Hot-spot-prone design:
  partition_key = "all-events"  -> all views hit one partition

Conditional design:
  partition_key = (account_id, time_bucket)
  clustering_key = (event_time, event_id)
~~~

The second pattern may fit if the common query is "fetch recent events for an account". Still, huge accounts can create hot partitions, and the time bucket must be sized for query frequency, total partition size, and retention. This is a modeling idea, **not a universally valid schema across all databases**.

### 4.3. Read Replicas Do Not Solve Every Problem

Read replicas can help distribute certain reads, yet:

- Adding replicas does not always increase write capacity.
- Reading from replicas may carry different consistency/freshness guarantees than reading from a primary or quorum.
- Every replica adds storage, synchronization, and sometimes cross-zone/region transfer costs.
- During failover or node loss, access paths and latency can shift.

Scalability evaluations must always include **real read/write semantics and failure scenarios**, not merely benchmarks on a healthy cluster.

## 5. How Does the Storage Model Affect Performance and Scaling?

The observations below describe **tendencies based on access structures**, not an absolute speed leaderboard.

| Data Store | Favorable Access Paths | Common Challenges | What to Verify Before Choosing |
|---|---|---|---|
| **Redis — key–value and in-memory structures** | Key-based reads/writes, TTL, counters, ephemeral state | RAM capacity, hot keys, large payloads, persistence/replication, cache invalidation | P99 of actual commands, hit ratio, expiration/eviction policies, RAM cost, and data durability |
| **MongoDB — document** | Fetching documents by ID, indexed field queries, reading nested aggregate data | Unindexed queries, oversized documents, resource-heavy aggregations, shard key choice | Query plans, cardinality, indexes, working set, replica read concern, data growth |
| **Cassandra — wide-column** | Reads/writes by partition key, predetermined queries, scaling across nodes | Hot/wide partitions, queries off the partition key, tombstones, compaction, consistency levels | Partition size, read/write p99, write amplification, repair/compaction, replication factor |
| **Neo4j — graph** | Finding start nodes and traversing relationship patterns, bounded paths | Overly broad traversals, supernodes with huge degree, unoptimized Cypher | EXPLAIN/PROFILE, starting labels/indexes, traversal depth and edge count, memory/cluster architecture |

### 5.1. MongoDB: Query Time Depends on Indexes and Result Size

Suppose a page needs a **customer's 50 most recent orders**. With the Java Sync Driver, the query portion might look like:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

MongoCollection<Document> orders = database.getCollection("orders");

// Create indexes via migration/provisioning; avoid recreating on every request.
orders.createIndex(
    Indexes.compoundIndex(
        Indexes.ascending("customerId"),
        Indexes.descending("createdAt"),
        Indexes.descending("_id")
    )
);

List<Document> recent = orders
    .find(eq("customerId", customerId))
    .sort(descending("createdAt", "_id"))
    .limit(50)
    .into(new ArrayList<>());
~~~

Here \`database\` is an already-configured \`MongoDatabase\`, and \`customerId\` is an input parameter. The snippet illustrates code inside an adapter method; to run it, place it inside a class/method, initialize variables, and add the driver dependency.

The query filters by \`customerId\` and sorts by \`createdAt\`, \`_id\` for deterministic ordering when multiple orders share a timestamp. The compound index above is **a candidate to verify**, not guaranteed optimal in all cases. Use \`explain\`, measure \`keysExamined\`, \`docsExamined\`, documents returned, and latency before concluding. Returning unnecessary fields inflates network transfer and mapping costs; an appropriate projection can improve this.

For deep pagination, large \`skip\` values waste work discarding preceding results. **Cursor/keyset pagination** over \`(createdAt, _id)\` can reduce work, provided comparison conditions, sort order, and concurrent insertions between reads are handled properly.

### 5.2. Redis: Avoid Wrong Trade-offs Between Speed and Correctness

Redis fits data with explicit keys, for example:

~~~text
Key:   product:8421:summary
Value: { "name": "Notebook", "stock": 27 }
TTL:   60 seconds
~~~

This can serve as a **cache** in front of a source-of-truth store. Measuring effectiveness also requires tracking:

- **Cache hit ratio:** fraction of reads finding valid data in cache.
- **Cache miss latency:** latency incurred when falling back to the source and warming the cache.
- **Staleness:** how far cached data can lag behind the source.
- **Memory/eviction:** key eviction rate, memory growth, and TTL behavior.

If the hit rate is 95% yet the 5% misses coincide at peak hours and overload the source store, API p99 can degrade severely despite Redis p50 being tiny. Consider TTL jitter, cache-miss stampede protection, and business-driven invalidation strategies.

**Do not treat Redis as a durable database by default just because operations return success:** durability depends on AOF/RDB configuration, replication, deployment topology, and failure timing.

### 5.3. Cassandra: High Throughput Requires Proper Key Modeling and Operations

Cassandra organizes data by partition key; rows inside a partition are ordered by clustering columns. If the use case is "read the 100 latest events for a customer in a month", a \`(customer_id, month)\` partition key sorted by timestamp can be a starting point. However, querying "find all events containing the same keyword across all customers" does not fit naturally without building a dedicated model for that query.

Optimization in Cassandra also requires examining:

- **Replication factor** and consistency levels, which dictate replica count and required acknowledgements.
- **Compaction/tombstones**, which impact I/O, read latency, and operational overhead.
- **Partition distribution and partition sizes**, which govern horizontal scaling across nodes.
- **Prepared statements, page size, and backpressure** in the Java driver under concurrent queries.

Cross-partition batches should not be assumed by default to speed up writes. Experiments must compare bounded-concurrency asynchronous single writes against semantically appropriate batches.

### 5.4. Neo4j: Node Count Alone Does Not Predict Graph Query Cost

In a graph database, looking up a user by ID and traversing \`FOLLOWS\` edges two hops is vastly different from an unbounded expansion starting at a node with millions of relationships.

~~~cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
RETURN v.id AS followedUserId
LIMIT 50
~~~

Create and verify appropriate constraints/indexes on \`User.id\`, inspect execution plans with \`EXPLAIN\` or \`PROFILE\`, and bound result counts. **LIMIT** caps returned results, yet it does not guarantee every execution plan only touches 50 relationships; planners, filters, and sorts may do much more work. In Java, measure both initial response and full result **consumption**, since drivers may stream records lazily.

## 6. Access Cost: Calculate Total Cost, Not Just Server Price

### 6.1. Cost Categories

**Total Cost of Ownership (TCO)** for a data access path can include:

| Cost Category | Components to Account For | Commonly Overlooked Costs |
|---|---|---|
| **Compute** | CPU, RAM, instances/nodes, autoscaling, coordinators | Overprovisioning to survive peak-hour p99 |
| **Storage** | Primary data, indexes, replicas, logs, backups, snapshots | Large indexes or replication factor 3 |
| **I/O and queries** | Read/write units or ops, IOPS, disk bandwidth | Queries scanning far more data than returned |
| **Network** | Cross-region links, data egress, replication | Reading remote caches, multi-region replication |
| **Operations** | Monitoring, maintenance, backup/restore, upgrades, on-call | Managing multiple distinct database engines |
| **Development and risk** | Migrations, testing, team skills, incident recovery time | Product delays from complex sync pipelines |

For managed services, providers may bill by storage, nodes, request volume, provisioned throughput, or combinations thereof. For self-hosted deployments, server bills omit administrative effort and incident response labor.

A high-level estimation model:

\[
C_{\text{month}} \approx C_{\text{compute}} +
C_{\text{storage + replicas + backup}} +
C_{\text{I/O}} + C_{\text{network}} +
C_{\text{operations}} + C_{\text{risk}}
\]

This is an analytical framework, not a fixed pricing sheet. The risk component can be estimated via expected incident cost, provided assumptions are stated explicitly.

### 6.2. Cost per Useful Operation

Instead of asking only "how much per million commands?", ask:

\[
\text{Cost per useful operation} =
\frac{\text{Total cost in period}}
{\text{Business tasks completed within SLO in period}}
\]

If queries suffer retries, flawed pagination, cross-partition fan-out, or repeated failures, database operations rise without a corresponding rise in useful work.

**Hypothetical example, not any provider's pricing:** two options both satisfy business correctness:

| Metric / Month | Option A | Option B |
|---|---:|---:|
| Total cost (hypothetical) | \$1,200 | \$1,700 |
| Tasks completed within SLO | 100 million | 160 million |
| Cost per 1M SLO-compliant tasks | \$12 | \$10.625 |

Option B has a higher total bill yet is cheaper per unit of compliant work if demand actually utilizes that capacity. When actual load is only 50 million tasks/month and costs are mostly fixed, the conclusion flips. Therefore, calculate across **current load, peak load, and growth scenarios**.

### 6.3. Watch Out for "Cost Optimizations" That Shift Costs Elsewhere

- Data compression saves network/storage at the expense of CPU for encode/decode.
- Adding indexes speeds up specific reads while inflating storage and write maintenance cost.
- Extending cache TTL cuts source reads at the expense of staleness; enlarging cache size costs RAM.
- Adding replicas supports reads or fault tolerance while increasing synchronization overhead.
- Using multiple specialized databases optimizes individual queries while introducing integration and sync overhead.

A sound choice must satisfy correctness and SLOs first, then compare total cost.

## 7. Store Selection Process from a Real Workload

### Step 1: Describe Critical Access Paths

For each use case, record **input keys**, search criteria, read/write ratio, data size, query complexity, required freshness, frequency, and transaction requirements. For example:

| Use Case | Read/Write | Requirements to Clarify |
|---|---|---|
| View order details | Read by \`orderId\` | p99, document size, access control, freshness |
| View customer order list | By \`customerId\`, timestamp, pagination | Indexes, row count returned, pagination depth |
| Access login session | Read/write by \`sessionId\`, TTL | Latency, expiration policy, security |
| Store behavioral events | High-volume writes, read by \`userId + time\` | Peak write rate, partitions, retention |
| Social/graph recommendations | Multi-hop relationship traversal | Depth, fan-out, resource bounds |

### Step 2: Set Non-Negotiable Thresholds

Example (all numbers below are **hypothetical for exercise purposes**):

- Order detail read: end-to-end p99 under 120 ms at 3,000 RPS peak.
- Order write: zero loss of acknowledged data within the agreed durability commitment.
- Order listing: return at most 50 records/page with deterministic order.
- Incident recovery time and cache staleness defined as concrete targets.

Track error rates as well; an option that responds very fast by dropping or failing requests is not acceptable.

### Step 3: Form Candidate Options by Access Pattern

An initial evaluation direction:

- **Redis** is a candidate for key-accessed state, TTLs, and caching.
- **MongoDB** is a candidate for whole-document reads/writes and queries on indexed fields.
- **Cassandra** is a candidate for high-write-volume data with predictable partition-based queries.
- **Neo4j** is a candidate when relationship traversal is the primary operation.

All four technologies need not be present. Also include existing relational databases in the candidate set if they meet requirements at reasonable cost. Introduce a new store only when benefits clearly outweigh added complexity.

### Step 4: Build a Fair Comparative Experiment

Keep these conditions transparent: identical dataset with production-like skew, identical request ratios, identical required consistency/durability rules, identical payloads, equivalent geographic/network topology, and uniform total-cost accounting. Never compare an in-memory-only Redis cache against Cassandra configured for durable multi-replica writes and claim one engine is universally faster.

Measure in sequence:

1. **Correctness first:** do returned data, conditional writes, TTL, transactions, and consistency meet requirements?
2. **Warm-up:** have driver connections, caches, JIT, and indexes reached the stated baseline? Measure cold-start separately if operationally relevant.
3. **Baseline → peak → burst load:** ramp load gradually; log p50/p95/p99, completed throughput, and error rate.
4. **Growth load:** scale data size, partition count, concurrent clients, and node count; measure shifts.
5. **Failure scenarios:** node loss, network timeouts, primary failover, cache stampedes, or compaction; observe functionality and recovery time.
6. **Total cost:** nodes, RAM, disk, replicas, I/O, network, operations, and incident response time.

Generate load using an **arrival-rate model** so tail latency is not masked when the server slows down. If a tool only sends the next request after the prior one finishes (closed-loop), results can misrepresent real incoming traffic and cause **coordinated omission**. State the load tool, generation model, and percentile calculation method explicitly.

### Step 5: Make a Conditional Decision

Do not sum arbitrary weighted scores that allow "low cost" to offset violated transaction guarantees. First eliminate options that **fail mandatory requirements** for correctness, security, durability, and SLOs; then compare cost, complexity, operability, and scaling risk among surviving candidates.

## 8. Measure Directly at the Java Access Layer

Database administration tools expose server-side metrics, but the application must measure actual **repository call** durations. Example using Micrometer with an \`OrderStore\` port:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.List;

interface OrderStore {
    List<String> findRecentOrderIds(String customerId, int limit);
}

final class TimedOrderStore implements OrderStore {
    private final OrderStore delegate;
    private final Timer readTimer;

    TimedOrderStore(OrderStore delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.readTimer = Timer.builder("data.access.duration")
            .description("Duration of reading customer order list")
            .tag("store", "orders")
            .tag("operation", "find_recent")
            .register(registry);
    }

    @Override
    public List<String> findRecentOrderIds(String customerId, int limit) {
        // Timer.record measures queueing, query execution, and mapping inside delegate.
        // If delegate throws an exception, Timer still records this synchronous call.
        return readTimer.record(
            () -> delegate.findRecentOrderIds(customerId, limit)
        );
    }
}
~~~

This example illustrates a **synchronous repository**; for reactive/non-blocking drivers, measure publisher/stream completion time and propagate trace context carefully. The Timer must be configured with appropriate histogram/export settings in your observability backend to compute p95/p99; not all metrics backends provide accurate percentiles without histogram configuration.

Metric instrumentation rules:

- Tag bounded values such as \`operation\`, \`database\`, \`result\`, or \`exception_category\`. **Do not** tag \`customerId\`, \`orderId\`, or dynamic queries, which cause cardinality explosions and risk leaking sensitive data.
- Measure **queue/connection acquisition**, server response, and application mapping separately when supported by the driver.
- Separate **success, not found, conflict, timeout, and failure** when tracking error rates.
- Track returned row counts, payload sizes, round-trip counts, and retry rates.
- Add distributed tracing across API → application → adapter to pinpoint slow calls, while redacting secrets and sensitive data.

The \`Timer.record\` example above measures failing calls too, yet does not classify error types automatically. For separate error metrics, the adapter or decorator should record status using bounded tags on exceptions; consistency of measurement is key.

### Driver Configuration Is Part of the Benchmark Result

When comparing MongoDB/Redis/Cassandra/Neo4j in Java, record driver version, client lifecycle management, connection pool size, timeouts, retry policies, concurrency limits, TLS, serialization, and result consumption. An undersized pool can ruin p99 even when the database has plenty of headroom; an oversized pool can overload the server or waste connections.

For asynchronous code, cap in-flight operations using semaphores, bounded queues, or proper backpressure. Launching unbounded \`CompletableFuture\`/reactive calls merely shifts pressure onto the driver and server without yielding sustainable throughput.

## 9. Practice Problem: Designing an Event Read Path

**Context:** A Java service receives 12,000 events/s during peak hours. Each event averages 700 bytes as an application payload. The most frequent query fetches the 100 latest events by \`tenantId\` and time range; data is retained for 90 days. Occasionally there is a request to filter globally by content, with no SLA defined yet.

Draft a preliminary design:

1. Compute incoming payload bandwidth per second and total raw payload over 90 days **assuming 12,000 events/s is sustained continuously**.
2. Propose at least two storage candidates and how to choose partition/shard keys or indexes for "100 latest events for a tenant".
3. Outline the Java access path: API/service → port → adapter/driver → database; mark where latency and throughput are measured.
4. Identify which metrics must be measured under realistic load before finalizing technology.
5. List costs omitted by simply multiplying event count by payload size.

**Solution guide with arithmetic check:**

Incoming payload bandwidth:

\[
12,000 \times 700 = 8,400,000\text{ bytes/s}
\]

That is roughly **8.4 MB/s** in decimal units, or about **8.01 MiB/s**. If that rate continues nonstop for 90 days:

\[
8,400,000 \times 90 \times 24 \times 3600
= 65,318,400,000,000\text{ bytes}
\]

Equivalent to roughly **65.3 TB** of raw payload data (decimal units), **before** indexes, metadata, replicas, compaction, backups, or compression. If 12,000 events/s is only a short-lived peak, actual capacity must be recalculated using the hourly/daily traffic profile.

**Cassandra** can be a candidate if queries primarily filter by tenant and time bucket, with partition and clustering keys directly serving latest-record reads. **MongoDB** can also be a candidate if flexible field filtering is additionally needed, though indexes, sharding design, and storage cost at this scale must be checked. **Redis** can supplement by caching latest results when warranted, whereas **Neo4j** only belongs in the picture if traversing relationships among events is genuinely an important requirement.

Global content filtering must be analyzed separately: it may require dedicated indexes or a specialized search engine; never assume a structure optimized for per-tenant reads is also optimal for global text scans.

## 10. Mistakes That Commonly Skew Decisions

| Flawed Evaluation | Grounded Approach |
|---|---|
| Comparing only **average latency** | Measure p50/p95/p99 at both API and repository levels, alongside error rates |
| Reporting **submitted requests** as throughput | Measure correctly completed tasks, queueing, and sustainable load limits |
| Comparing an in-memory cache workload against durable disk queries | Enforce identical correctness, consistency, durability, and topology requirements |
| Assuming adding nodes automatically scales | Verify partition keys, hot keys, coordinators, network, and design limits |
| Testing with a small, uniformly random key dataset | Test realistic distributions, hot keys, data growth, hot/cold data, and cold caches |
| Counting only server compute bills | Account for indexes, replicas, backups, I/O, network, operations, and incident recovery |
| Pushing concurrency until max RPS | Find the threshold that still meets p99, error rate, backpressure, and target cost |
| Treating a one-time benchmark as a permanent promise | Track performance across versions, data growth, traffic shifts, and operational incidents |

## 11. Decision Checklist for the Engineering Team

Before selecting a NoSQL store for Java access, the team should be able to answer:

- **Workload:** which read/write operations dominate traffic, what are the input keys, and how fast does data grow?
- **Latency:** what p95/p99 must the API and repository meet, and under what load conditions?
- **Throughput:** what useful completion capacity is needed at peak/burst, with concurrency limits and retries?
- **Scale:** how do growing data volume, user count, and regions affect partitions/indexes/replicas?
- **Correctness:** are transaction, consistency, durability, and timeout-handling requirements satisfied?
- **Cost:** are monthly total cost and cost per SLO-compliant task acceptable across growth scenarios?
- **Evidence:** do you have query plan checks, metrics, benchmarks, and fault-injection tests on a representative workload?

The best choice is **the data store that satisfies real operations, correctness, SLOs, and budget under projected growth**. Performance must be proven through the Java application's actual access path, and cost must be measured per unit of useful work rather than isolated speed or price numbers.
