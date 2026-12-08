# Performance Under Rising Load and Skewed Data

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a system that runs fast under light load can become slow or unstable as request rates, data sizes, and concurrency grow.
2. Distinguish **throughput**, **latency**, **tail latency**, **resource utilization**, and **saturation**.
3. Identify **data skew**, **hot keys**, **hot partitions**, **abnormally large groups**, and queries sensitive to data distribution.
4. Read load charts, p95/p99 percentiles, queue depths, CPU, memory, and connection counts to locate bottlenecks instead of relying solely on averages.
5. Choose appropriate measurement methods, load tests, and Java-level improvements; explain trade-offs with correctness, fairness, and maintainability.

In the **CODE_QUALITY_FUNDAMENTALS** module, code quality is examined through the attributes that determine whether code is **reliable, understandable, and easy to change**. Performance contributes to quality too: an operation that is correct yet takes too long, retains excessive resources, or only works on sample data can still fail product needs.

**Core idea:** Performance must be evaluated as **load and data distribution change**, not just by running a single request on a small, uniform dataset. Adding machines, adding threads, or tweaking one loop will not necessarily fix the actual bottleneck.

## 1. Why Light-Load Benchmarks Can Mislead

Consider an order search service:

- In development with 1,000 orders, a query returns in 10 ms.
- In production with 10 million orders, the query may scan huge amounts of data if indexes are missing or filters lack selectivity.
- With 300 concurrent users querying, the connection pool saturates and new requests wait.
- One enterprise customer owns 40% of all orders, while most customers have a few; querying that large customer processes a completely different volume of data.
- During a bulk import or promotion, traffic can concentrate on a single SKU, cache key, or partition.

These shifts do not naturally show up in a unit test with three orders or a microbenchmark calling a method 100 times.

Performance has at least **three dimensions to observe together**:

| Dimension | Question | Example |
| --- | --- | --- |
| **Input size** | What does an operation cost as record counts or payload sizes grow? | Querying 10 thousand vs. 10 million records |
| **Load & concurrency** | What happens when many operations need resources simultaneously? | 10 vs. 500 concurrent requests |
| **Data & workload distribution** | Do certain keys, groups, or queries outweigh the rest? | One tenant generating most of the traffic |

Measuring all three prevents declaring "the system is fast" prematurely based on averages over small test data.

## 2. Metrics to Understand Properly

### 2.1. Throughput: Completed Work

**Throughput** is the volume of work completed per unit of time, such as **requests/second**, **records/second**, or **orders/minute**.

Throughput must be paired with **the definition of work**: a cached read request is vastly different from a large report aggregation request. A service might achieve 1,000 requests/second in a cache-read test yet only 100 requests/second in a write-heavy scenario.

Besides arriving requests, monitor **completed requests** and **error rates**. Accepting many requests into a queue does not mean the system is completing them successfully.

### 2.2. Latency: Time to Complete One Unit of Work

**Latency** is normally measured from the start of an activity until a result is delivered per contract. For APIs, distinguish:

- Client-observed time, including network and intermediate hops.
- In-service request time, covering queue wait, dependency calls, and internal work.
- Breakdown by segment, such as DB queries, synchronized locks, serialization, or caches.

Optimizing computation from 8 ms down to 4 ms will barely improve user experience if requests still wait 300 ms on the database. To know where to fix, **measure and break down time**.

### 2.3. Mean, Median, p95, and p99

Suppose 100 requests consist of 99 requests taking 10 ms and one taking 1,000 ms:

- **Mean** = (99 × 10 + 1 × 1,000) / 100 = **19.9 ms**.
- **Median** (p50) = **10 ms**.
- There is **one very slow request**, even though the mean still looks fairly small.

**p95** and **p99** are percentiles: under a chosen computation rule, p99 approximates the value not exceeded by roughly 99% of observations. Libraries and dashboards may differ in interpolation and aggregation windows, so exact values on small samples need not match.

Tail latency matters because real users still hit those slow requests, especially when a page fans out to multiple services. If an operation awaits all parallel calls, the odds of hitting at least one slow branch rise with branch count under independence assumptions. In practice, branches are often **correlated**, for instance sharing a database or suffering the same network blip.

### 2.4. Utilization and Saturation

**Utilization** describes the fraction of resource capacity currently busy: CPU, worker threads, connections, memory, or I/O.

**Saturation** occurs when demand approaches or exceeds processing capacity, causing queues to grow, latency to spike, or errors/rejections to appear. CPU below 100% does not prove spare capacity: connection pools can be full, threads can be waiting on network, a lock can be contended, or a single partition can be saturated.

Example: a pool has only 20 DB connections. Even with app CPU at 30%, 100 concurrent requests needing connections force many to wait. **Measuring the contended resource** matters more than looking only at CPU.

### 2.5. Metrics That Should Be Read Together

| Metric | What It Shows | Easy Misreading in Isolation |
| --- | --- | --- |
| Completed requests/second | Actual serving capacity | Does not tell success rate or latency |
| p50/p95/p99 | Typical experience and slow tail | Depends on window, sample count, and request cohorts |
| In-flight requests | Concurrency level | Can rise from waiting on I/O, not just computation |
| Queue depth & queue wait | Backlog buildup | Large queues do not add capacity |
| Connection pool active/wait | Connection contention | Must examine query duration and connection hold time |
| CPU, GC, heap, allocation | JVM resource pressure | Not all slowness originates in the JVM |
| Lock contention | Waiting on locks or data contention | Might appear only on a single hot key |
| Errors, timeouts, rejections | Reliability under heavy load | High throughput can come from failing fast |
| Load share by key/tenant/partition | Distribution skew | Cluster-wide averages hide hotspots |

## 3. Under Rising Load, Latency Rarely Scales Linearly

A service has finite capacity. When arrival rate is well below serving capacity, most requests start right away. As load nears the limit, **wait time** usually rises sharply and becomes far more erratic.

Conceptual model:

~~~mermaid
flowchart LR
    A[Incoming requests] --> B[Bounded queue]
    B --> C[Workers or connection pool]
    C --> D[Database / other services]
    D --> E[Response]
    F[Rising load] -.-> B
    G[Slow dependency] -.-> C
~~~

If work arrives faster than it completes over a sustained period, backlogs keep growing until the system throttles, rejects, or exhausts resources. No mechanism makes an unbounded queue manufacture processing capacity.

### 3.1. Little's Law and Conditions for Using It

For a system in **steady state**, Little's Law states:

\[
L = \lambda \times W
\]

Where:
- \(L\): average number of work items in the system;
- \(\lambda\): average steady-state completion rate of work;
- \(W\): average time an item spends in the system, including waiting and processing.

Illustrative example: a system completing 200 requests/second with an average in-system time of 0.25 seconds holds roughly **50** concurrent requests on average. If duration climbs to 1 second while completion rate still holds at 200 requests/second, average waiting/processing requests rise to roughly **200**.

Do not apply this formula mechanically while queues are growing unstably. When arrival rate exceeds completion capacity, steady-state assumptions break down.

### 3.2. Raising Concurrency Does Not Raise Throughput Forever

Adding threads can increase parallel execution while CPU or I/O has spare headroom. Past a threshold, however:

- The CPU spends more time context switching.
- Threads/connections contend on locks or the same data rows.
- GC faces higher pressure from longer-lived objects.
- Databases or external services hit quotas or maximum throughput.
- Tail latency rises, keeping resources held even longer.

Choose thread counts, connection counts, and concurrency limits using **load tests** and dependency bounds, not a "more is faster" rule.

### 3.3. Deadlines and Controlled Rejection

Once a service is overloaded, admitting every request only to let them expire past deadlines wastes resources. **Bounded queues**, **concurrency limits**, **backpressure**, and **load shedding** stop the system from accepting more work than it can handle.

Rejection is part of the operational contract: clients must learn the request **was not accepted**, never receive fake success. For critical background jobs requiring guaranteed execution, durable queues and different delivery semantics from in-memory queues are needed.

## 4. What Is Skewed Data?

**Data skew** occurs when data or work is not distributed nearly as evenly as the design assumed. A few keys, groups, partitions, or queries concentrate most records and cost.

For instance, an orders table has one million rows:
- 90% of customers have fewer than 10 orders.
- One enterprise customer has 300,000 orders.
- Remaining customers share the rest.

A query by **customerId** can be very fast for normal customers yet slow for the large customer if the app returns all orders or aggregates without bounds. Measuring only average times over small customers misses the problem.

**Skew is not just record count.** Some records carry huge payloads; one request type calls extra external services; one customer sends 1,000 light requests while another sends 50 very heavy ones. The distribution of **execution cost** can skew differently from request count.

### 4.1. Common Types of Skew

| Skew Type | Symptom | Consequence |
| --- | --- | --- |
| **Hot key** | One key receives most queries/updates | Lock contention, cache stampede, one overloaded partition |
| **Hot partition/shard** | Data or requests concentrate on one partition | One node chokes even while cluster capacity remains |
| **High-cardinality group** | One customer/category has huge record counts | Group-by, join, or per-key queries become heavy |
| **Abnormally large records** | Some payloads are vastly larger than typical | Higher memory, bandwidth, serialization, and GC |
| **Join skew** | One key appears heavily on both sides of a join | Result rows explode, exhausting memory |
| **Temporal skew** | Load spikes at peak hours or exact clock boundaries | Sudden queue buildup, thundering herd |
| **Tenant skew** | One customer consumes far more resources than most | Smaller users suffer from the "noisy neighbor" |
| **Operation-type skew** | Some requests cost many times more CPU/I/O | Requests/second no longer represents true cost |

A distribution is often called **long-tailed** or **heavy-tailed** when a few values are orders of magnitude larger than most; popularity-ranked systems sometimes approximate a Zipf distribution. Never assume real data matches a specific mathematical distribution; **measure your actual data and load**.

## 5. Example: Request Count Does Not Reflect Total Work

Suppose an API serves three tenants over a time window:

| Tenant | Request Count | Estimated Avg Cost / Request | Estimated Total Work Units |
| --- | ---: | ---: | ---: |
| A | 700 | 3 | 2,100 |
| B | 150 | 1 | 150 |
| C | 150 | 1 | 150 |
| **Total** | **1,000** | — | **2,400** |

Tenant A accounts for **70% of requests** yet **87.5% of estimated work units**. Splitting requests evenly without considering weight can still leave resources imbalanced.

Work units here are a **weighted estimate**, not exact CPU measurements. In practice, weights may derive from CPU time, scanned rows, payload size, DB cost, or per-operation metrics. Never sum quantities with incompatible units without an explicit model.

### 5.1. Java 17 Code to Summarize Workload Skew

The example below does not auto-optimize a system; it illustrates **reading work distribution** rather than looking only at total request counts.

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class WorkloadSkewAnalyzer {

    // estimatedCostPerRequest is a relative work unit,
    // not to be assumed as milliseconds or measured CPU time.
    record Sample(
            String key,
            long requests,
            long estimatedCostPerRequest) {
        Sample {
            Objects.requireNonNull(key, "key");
            if (key.isBlank()
                    || requests <= 0
                    || estimatedCostPerRequest <= 0) {
                throw new IllegalArgumentException("invalid sample");
            }
        }
    }

    record Summary(
            long totalRequests,
            long totalWork,
            String hottestKey,
            long hottestWork) {

        double hottestWorkShare() {
            return (double) hottestWork / totalWork;
        }
    }

    static Summary analyze(List<Sample> samples) {
        Objects.requireNonNull(samples, "samples");
        if (samples.isEmpty()) {
            throw new IllegalArgumentException("empty sample set");
        }

        Map<String, Long> workByKey = new HashMap<>();
        long totalRequests = 0;
        long totalWork = 0;

        for (Sample sample : samples) {
            Objects.requireNonNull(sample, "sample");
            long work = Math.multiplyExact(
                    sample.requests(),
                    sample.estimatedCostPerRequest());

            totalRequests = Math.addExact(
                    totalRequests, sample.requests());
            totalWork = Math.addExact(totalWork, work);
            workByKey.merge(
                    sample.key(),
                    work,
                    (left, right) -> Math.addExact(left, right));
        }

        String hottestKey = null;
        long hottestWork = 0;
        for (var entry : workByKey.entrySet()) {
            if (entry.getValue() > hottestWork) {
                hottestKey = entry.getKey();
                hottestWork = entry.getValue();
            }
        }

        return new Summary(
                totalRequests, totalWork, hottestKey, hottestWork);
    }
}
~~~

With the sample dataset:

~~~java
var summary = WorkloadSkewAnalyzer.analyze(List.of(
        new WorkloadSkewAnalyzer.Sample("A", 700, 3),
        new WorkloadSkewAnalyzer.Sample("B", 150, 1),
        new WorkloadSkewAnalyzer.Sample("C", 150, 1)));

System.out.println(summary.totalRequests());   // 1000
System.out.println(summary.totalWork());       // 2400
System.out.println(summary.hottestKey());      // A
System.out.println(summary.hottestWorkShare()); // 0.875
~~~

**Important point:** Suppose each record represents a tenant in a time window. The code allows multiple samples for the same key and sums their work. **`Math.multiplyExact`** and **`Math.addExact`** fail loudly if estimates exceed `long` capacity rather than overflowing silently.

In production, collecting every key into a **`HashMap`** uses memory proportional to unique key count. At massive cardinality, you may need upstream aggregation, sampling, top-K tracking, or bounded-error streaming algorithms. Protect tenant identifiers when exposing logs, dashboards, or reports.

### 5.2. Unit Tests Protecting Data Analysis

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class WorkloadSkewAnalyzerTest {

    @Test
    void identifiesDominantWorkRatherThanOnlyRequestCount() {
        var summary = WorkloadSkewAnalyzer.analyze(List.of(
                new WorkloadSkewAnalyzer.Sample("A", 700, 3),
                new WorkloadSkewAnalyzer.Sample("B", 150, 1),
                new WorkloadSkewAnalyzer.Sample("C", 150, 1)));

        assertEquals(1000L, summary.totalRequests());
        assertEquals(2400L, summary.totalWork());
        assertEquals("A", summary.hottestKey());
        assertEquals(0.875, summary.hottestWorkShare(), 1e-9);
    }

    @Test
    void combinesMultipleSamplesOfTheSameKey() {
        var summary = WorkloadSkewAnalyzer.analyze(List.of(
                new WorkloadSkewAnalyzer.Sample("A", 2, 10),
                new WorkloadSkewAnalyzer.Sample("A", 3, 10),
                new WorkloadSkewAnalyzer.Sample("B", 4, 1)));

        assertEquals(5L + 4L, summary.totalRequests());
        assertEquals(54L, summary.totalWork());
        assertEquals("A", summary.hottestKey());
        assertEquals(50L, summary.hottestWork());
    }

    @Test
    void rejectsInvalidWorkEstimate() {
        assertThrows(IllegalArgumentException.class,
                () -> new WorkloadSkewAnalyzer.Sample("A", 0, 1));
    }
}
~~~

These tests use **JUnit Jupiter (JUnit 5)** and verify summing across matching keys. They **do not prove** that relative cost estimates map cleanly to production CPU or latency. Assigning weights requires observing real workloads.

### 5.3. From Metrics to Action

If tenant A genuinely drives most of the load, ask further:

- Does A send many light requests or a few heavy requests?
- Is A pinned to one partition because of key design?
- Can frequent reads be cached with clear invalidation policies?
- Can queries be paginated/batched or offloaded to background processing?
- Does per-key behavior require ordering, transactions, or immediate consistency?
- Is per-tenant concurrency limiting needed to protect other users?

Concluding "A is a hot key" alone does not prescribe the fix. Any optimization must match **business semantics** and **data constraints**.

## 6. Hot Partitions: Why Adding Machines May Not Help

Suppose data is partitioned via **`hash(customerId) % N`**. Each customer always lands on the same partition to keep related records co-located.

If one enterprise customer generates 40% of requests, all of that customer's load still hits **a single partition**, even if the cluster scales from 4 nodes to 8 nodes. Less busy nodes cannot make the hot partition run faster on its own.

~~~mermaid
flowchart TD
    A[Request by customerId] --> H[Hash partition key]
    H --> P1[Partition 1 - very hot]
    H --> P2[Partition 2]
    H --> P3[Partition 3]
    H --> P4[Partition 4]
    K[Large customer A] -.-> P1
~~~

**Good hashing spreads many keys**, yet cannot split a single key if all its requests must land on the same target. Mitigating a hot key may require changing the workload model, key structure, or serving policy.

### Options and Trade-Offs

| Solution | When Appropriate | Risks or Conditions to Check |
| --- | --- | --- |
| **Read caching** | Many requests read the same stable data | Stale data, cache stampedes, invalidation |
| **Pagination / result limits** | One key holds huge record counts | Changes response contract; requires stable sort order |
| **Split into batch or background jobs** | Single request scans/processes huge data | Needs progress state, retries, idempotency, and final delivery |
| **Per-key/tenant concurrency cap** | Prevent one customer from exhausting shared resources | May reject/delay the hot customer; needs fairness policy |
| **Sharding a key into subkeys** | Work can run independently in parallel | Hard to preserve order, aggregation, and atomic transactions; fan-out cost |
| **Changing partition key** | Current key distribution is overly skewed | Migration, re-querying, compatibility, and related data |
| **Pre-aggregation** | Frequent reads of the same aggregated totals | Syncing updates, data freshness, replay corrections |
| **Read replicas** | Read-heavy workload supported by storage engine | Replication lag, potentially stale reads; does not help writes |

**Never apply salted keys or subkeys mechanically.** If all transactions on an account must preserve strict order and atomic balance checks, splitting them across partitions can break the contract. Partition changes must start from consistency and aggregation requirements.

## 7. Skew Also Appears in Databases and Queries

### 7.1. A Column with Skewed Value Frequencies

Suppose a transactions table has a **`status`** column where most rows are **`COMPLETED`** and only 0.1% are **`PENDING`**. Filtering for `PENDING` selects very few rows, whereas `COMPLETED` selects nearly the whole table.

If you only benchmark the rare status, you might assume an index is always fast. For the common value, the query plan and I/O cost can look very different.

**Selectivity** measures how narrowly a filter reduces rows. An index may help or hurt depending on distribution, statistics, query predicates, and DBMS index usage. Never claim "an index guarantees fast queries" without inspecting the **execution plan** on real data.

### 7.2. Matching Keys on Both Sides of a Join

If table A has 1,000 rows with key **`K`** and table B has 500 rows with key **`K`**, joining solely on that key produces **1,000 × 500 = 500,000** pairs for `K` alone unless narrowed by additional predicates.

Consequences can include:
- Result sets vastly larger than expected.
- Surging CPU, intermediate memory, and network transfer.
- Downstream aggregations double-counting business figures.
- One partition taking far longer to execute the join than others.

Check **key cardinality and uniqueness**, not just SQL syntax. Fixes might involve refining join keys, scoping record versions, filtering before joining, or redesigning aggregation. If many-to-many relationships are genuinely required by business rules, you cannot arbitrarily apply `DISTINCT` without corrupting results.

### 7.3. Querying for a Very Large Tenant

If an API returns all 300,000 orders for one tenant in a single JSON response, the issue goes beyond SQL. It also affects:
- Rows read and retained in memory.
- ORM mapping, potentially triggering **N+1 queries**.
- Serialization, response size, and network bandwidth.
- Client and gateway timeouts.
- Whether users genuinely need all records simultaneously.

In such cases, **stable keyset pagination, time-range filters, and async export APIs** deliver far greater gains than Java micro-optimizations.

### 7.4. Inspecting Execution Plans on Representative Data

When tuning databases, inspect:
- Estimated vs. actual row counts at each query step.
- Step timings and rows filtered or joined.
- Index scans, full scans, sorts, hash joins, and disk spills, depending on the DBMS.
- Column value distributions and whether table statistics are up to date.
- How many queries the application issues.

Exact syntax and counters differ across PostgreSQL, MySQL, and other engines. **Never extrapolate an execution plan from a tiny dataset** to a skewed dataset with millions of rows without verifying.

## 8. Tail Latency: When a Few Slow Requests Dominate Experience

In distributed systems, a single user action often calls multiple dependencies:

~~~mermaid
flowchart TD
    A[Aggregator API] --> B[Pricing]
    A --> C[Inventory]
    A --> D[Promotions]
    A --> E[Recommendations]
    B --> F[Combine results]
    C --> F
    D --> F
    E --> F
~~~

If the API waits for every branch, response time is governed by the **slowest branch** plus assembly overhead. One dependency with poor p99 can noticeably drag down end-to-end p99. When branches share underlying resources, slowdowns can correlate **simultaneously**, invalidating independence assumptions.

Common causes of tail latency:
- Abnormally large payloads or data groups.
- Transient network errors, DNS, timeouts, retries.
- GC pauses or memory pressure.
- Lock, thread pool, or connection pool waits.
- Traffic spikes on a hot key.
- Cache misses or low-selectivity queries.
- A single degraded instance or shard.

### Optimizing p99 Differs from Optimizing Averages

If p50 is 10 ms and p99 is 2,000 ms, shaving 2 ms off the fast path will not fix slow user experiences. First analyze **what requests in the slow tail have in common**: key, tenant, endpoint type, payload size, instance version, cache state, or dependency wait time.

Do not compute only a single blended p99 across all endpoints. Mixing a lightweight lookup API with a heavy report export hides distinct behaviors. Group metrics by **operation**, load level, data cohort, and bounded-cardinality attributes—never putting unique user IDs into metric labels where cardinality explodes.

## 9. Common JVM/Java Bottlenecks

Skewed workloads can amplify small costs in Java code:

| Area | Symptom | Investigation Direction |
| --- | --- | --- |
| **Object allocation / GC** | Frequent Young GC, GC pauses, or rising allocations under load | Allocation profiles, object sizes, data lifetimes |
| **Lock contention** | Many threads waiting on a `synchronized` block or lock | Thread dumps, Java Flight Recorder, contention profiles |
| **Thread pools** | Active threads hit ceiling, queues grow | Separate I/O waits from CPU work, bound queues |
| **HTTP/DB connection pools** | High connection wait while CPU is idle | Pool metrics, connection hold times, dependency limits |
| **Serialization** | Large responses, rising CPU and bytes | Payload sizes, page limits, formats, streaming |
| **Collections** | Memory grows with key count or record count | Data structures, cardinality, Map/cache lifecycles |
| **Hot keys in cache** | Many concurrent requests recompute on expiry | Single-flight/coalescing, TTL jitter, fan-out limits |
| **Blocking I/O** | Long-lived threads with low CPU | Timeouts, concurrency limits, async structure where appropriate |
| **Many small queries** | Query count scales with row count | N+1, batching, filtering before mapping |

### Matching Tools to Questions

- **JDK Flight Recorder (JFR)** and **Java Mission Control** observe memory allocation, GC, locks, CPU, and JVM internals depending on configuration.
- **Thread dumps** spot threads waiting on locks or I/O, though multiple samples are needed and state alone does not prove root cause.
- **Profilers** identify major CPU or allocation hotspots.
- **Micrometer/OpenTelemetry** or similar telemetry measure requests, dependencies, and application resources.
- **JMH** suits microbenchmarking small Java snippets; it does not replace service-wide load testing.

During investigations, avoid running heavy profiling directly at peak traffic without assessing overhead. Use appropriate measurement configs and environments.

## 10. Algorithm and Data Structure Choices Must Reflect Real Distributions

Two algorithms with identical Big-O complexity can differ markedly in:
- Constant factors and cache locality.
- Memory allocation.
- Typical vs. extreme input sizes.
- Concurrency contention.
- Data selectivity and duplicate keys.
- External I/O costs.

For example, grouping by key with **`HashMap`** offers good expected time for many operations, yet consumes memory proportional to **distinct key count**. If user-supplied keys can grow without bound, accumulating everything in RAM may be unsafe.

Using **`ConcurrentHashMap<String, LongAdder>`** to count occurrences per key lets hot counters benefit from `LongAdder` under certain contention patterns. However:
- `LongAdder` does not bound how many keys get created.
- **`sum()`** is not an atomic snapshot across concurrent updates.
- Counting per key does not fix extremely heavy work attached to that key.
- Counter metrics may suit statistics, yet fail consistency requirements for account balances or transaction states.

**Never pick data structures solely from "faster" advice.** Protect the correctness contract first, then measure on representative workloads and distributions.

## 11. Add Resources or Reduce Work?

When a system slows down, teams often reach for more instances, CPU, or larger pools. That helps when work is **divisible** and the bottleneck is a scalable resource. First, though, ask whether the app is doing **unnecessary work**.

Questions to ask:

1. Is the same data queried multiple times within one request?
2. Is the backend returning full lists when the UI displays only 20 rows?
3. Is it issuing one object/SQL query per line instead of batching?
4. Are independent external service calls running sequentially instead of concurrently?
5. Can stable data use caching with appropriate invalidation and TTLs?
6. Is every request scanning a huge dataset to recompute the exact same metric?
7. Can heavy operations move to asynchronous jobs with clear outcome contracts?

Reducing work per request improves both throughput and latency. However, **reducing the wrong work** breaks correctness—such as skipping authorization checks to save time or returning stale cached values where immediate consistency is required.

### Distinguishing Scale Up, Scale Out, and Flow Optimization

- **Scale up:** add CPU/RAM to an instance; helps when single-node resources cap performance and software can use them.
- **Scale out:** add instances/partitions; helps when work partitions cleanly and shared infrastructure is not yet the bottleneck.
- **Reduce work:** optimize queries, batching, caching, pre-aggregation, pagination, and unnecessary fan-out.
- **Throttle/shape:** quotas, concurrency limits, or work prioritization so one traffic source cannot starve others.

These can combine, yet each solves a distinct problem. A hot partition does not split automatically by adding nodes; an N+1 query does not become efficient just by adding RAM.

## 12. How to Test Under Rising Load and Skewed Data

A useful load test must simulate realistic **arrival rates, concurrency, payload sizes, and data skew**—not just blast one endpoint with identical dummy payloads.

### 12.1. Define Targets Before Running

Hypothetical targets:
- At 200 requests/second, at least 99.5% of business requests succeed.
- p95 < 300 ms and p99 < 1 second for interactive endpoints.
- Waiting queues do not grow steadily during the steady-load phase.
- Error and rejection rates stay within budget.
- No single tenant exhausts the connection pool and starves other tenants.

These numbers are **purely illustrative**, not universal defaults. SLOs must derive from user experience, product constraints, and dependency capabilities.

### 12.2. Build Test Datasets

| Scenario | Data Distribution | Purpose |
| --- | --- | --- |
| **Uniform baseline** | Keys accessed at roughly equal frequencies | Check ideal behavior and baseline capacity |
| **Hot-key** | 1 key receives 50–90% of requests per scenario | Uncover lock/partition/cache contention |
| **Heavy tenant** | One tenant holds vastly more records | Verify queries, pagination, and memory |
| **Large payload** | Select requests carry huge data | Check serialization, queues, and size limits |
| **Burst** | Sharp traffic surge over a short interval | Check autoscaling, queues, rejections, and recovery time |
| **Soak/endurance** | Sustained steady load | Detect leaks, memory buildup, or gradual degradation |
| **Mixed read/write** | Realistic read/write ratio and mutated keys | Check contention, cache invalidation, and DB load |
| **Dependency slow/failure** | A dependency slows down or returns transient errors | Verify timeouts, retry budgets, bulkheads, and tail latency |

Specify **seeds** or deterministic generation so before/after runs are comparable. Overly uniform "random" data can erase hot keys that define real system behavior.

### 12.3. Open-Loop vs. Closed-Loop Load Generation

Distinguish two load generation models:

- **Closed-loop:** virtual clients wait for each request to finish before sending the next. When the server slows down, **the send rate automatically drops**, masking true arrival rates.
- **Open-loop:** requests follow a schedule or target arrival rate largely independent of response time. This better shows what happens when users keep arriving even while the service slows down.

Choosing the model depends on the goal. Testing only with a fixed concurrency of virtual users can miss **saturation under fixed arrival rates**. Note also that load generators have their own CPU, socket, and connection limits; if the generator bottlenecks, server measurements become unreliable.

Watch out for **coordinated omission**: if measurements omit timestamps where requests *should* have arrived while the server was stalled, tail latency looks artificially lower. Choose tools and schedules that reflect expected arrivals when evaluating this phenomenon.

### 12.4. Warm-Up and Execution Conditions

In Java, initial execution differs from steady state due to JIT compilation, class loading, and caches. Conversely, warming up caches excessively on tiny datasets makes tests unrepresentative.

Document:
- JVM version and heap/GC parameters.
- Instance counts, vCPU, RAM, connection/worker pools.
- Test dataset, key count, hot-key ratio, payload sizes.
- Warm-up and measurement durations.
- Error rates, retries, timeouts, and latency calculation method.
- External factors: DB, network, shared resources, quotas.

When comparing two builds, hold configuration and data distribution constant; avoid changing multiple variables at once and attributing everything to a single code change.

## 13. Analyzing Results: Find Root Causes Instead of Blaming "Java Is Slow"

Suppose a test shows:

| Arrival Load | Successful Req/s | p95 | p99 | Avg Queue |
| --- | ---: | ---: | ---: | ---: |
| 50 req/s | 50 | 60 ms | 100 ms | 0 |
| 100 req/s | 100 | 90 ms | 160 ms | 1 |
| 150 req/s | 149 | 250 ms | 700 ms | 20 |
| 200 req/s | 152 | 1,800 ms | 4,500 ms | 300 |

These are **hypothetical numbers** illustrating saturation. From 150 to 200 req/s, completed throughput barely rises while p95/p99 and queue depth spike. The system appears close to **current serving capacity**.

This table alone does not identify the culprit. Hypotheses to verify:

- Slow DB queries under specific data or saturated connection pool.
- A hot tenant or hot key occupying many workers.
- A contended lock.
- CPU hitting its limit, or surging GC activity.
- External calls with long timeouts tying up workers.
- Large-payload requests distorting p99.

### Pragmatic Investigation Sequence

1. **Pinpoint when and which operation** sees p99 or errors climb.
2. **Separate waiting from processing:** queue wait, DB wait, network wait, CPU, and GC.
3. **Slice data by cohort:** tenant, endpoint type, payload size, partition, cache hit/miss, dependency errors—respecting privacy and metric cardinality.
4. **Check correlation:** is only one shard hot, or are all instances equally slow?
5. **Form a falsifiable hypothesis:** "A missing index forces the large-tenant query to scan too many rows", rather than "SQL seems slow".
6. **Re-measure after one targeted change** under the same configuration and workload.
7. **Keep correctness and load regression tests** to ensure optimizations never drop functionality.

You do not need perfect observability before fixing an obvious bug. Yet when causes are unclear, **measuring the right spot** saves far more time than blind refactoring loops.

## 14. Unavoidable Trade-Offs

### 14.1. Caching Helps Speed, But Is Not Free

Caching helps read-heavy, slow-changing data. Yet expanding caches can:
- Serve stale data to users.
- Consume memory, raise GC pressure, or trigger eviction churn.
- Cause **cache stampedes** when many requests recompute an expired key simultaneously.
- Create hot keys on the cache itself or on recomputation locks.

Techniques like TTL jitter, request coalescing/single-flight, prewarming, or tiered caching can help, provided they are tested for data freshness and failure recovery.

### 14.2. Batching Cuts Overhead, But Increases Wait Latency

Grouping 100 records into one batch lowers network round trips and transactions. However:
- The first record must wait until the batch fills or a flush timeout expires.
- A failing batch may require splitting, retrying, or individual error handling.
- Large batches can cause memory spikes and long locks.
- With skewed data, a batch full of heavy jobs can miss deadlines.

Pick batch sizes and flush policies based on throughput, p99, memory, and latency contracts.

### 14.3. Parallelism Can Break Ordering or Raise Contention

Running independent computations concurrently often helps. Yet if multiple tasks update the same account or inventory item, lock contention rises; dropping locks to boost throughput risks corrupting totals.

Never split a hot key just to balance load if business rules require strict ordering or atomic transactions. Scaling there may require redesigning the domain model or choosing different safeguards.

### 14.4. Fairness vs. Throughput

One huge tenant can run efficiently using all idle resources. Hard per-tenant caps improve fairness yet reduce capacity utilization when other tenants are quiet.

Consider dynamic quotas, weighted fair queuing, per-tenant concurrency limits, or workload prioritization. State the goal clearly: **protect other tenants, meet SLOs, or maximize total throughput?** Those goals can conflict.

### 14.5. Pre-Aggregation and Consistency

Maintaining precomputed daily revenue totals speeds up reports, yet must update on cancellations, refunds, or late-arriving events. If compensation logic is flawed, answers are "fast" but wrong. Define update timing, source reconciliation, and recomputation mechanisms.

## 15. A Pre-Optimization Code Review Checklist

When reviewing a pull request claiming "improves performance", ask:

1. **Where was the issue measured?** p95/p99, throughput, CPU, allocation, DB, or another resource?
2. **Are test load and data representative?** Including hot keys, large tenants, outlier payloads, and bursts?
3. **Is the bottleneck inside the modified code?** Backed by profiler, trace, or execution plan?
4. **Is the contract preserved?** Inputs/outputs, order, timing, precision, errors, permissions, and side effects?
5. **Does it increase maintenance cost?** Added cache invalidation, hidden state, tricky config, or concurrency?
6. **Can work be reduced before adding resources?** Pagination, batching, better queries, or removing redundant calls?
7. **What becomes the next bottleneck?** After speeding up one step, do DB, connection pool, or network become the limit?
8. **How does the system behave past capacity?** Unbounded waiting, controlled rejection, or throttling?
9. **Can we re-measure and roll back?** Config/feature flags, telemetry, and regression tests?
10. **Does it matter at real operational scale?** Does a 20% faster microbenchmark actually improve endpoint p99?

A credible optimization never presents just a "faster" number; it includes **load context, measurement method, correctness checks, and impact scope**.

## 16. Case Study: Large-Customer Reporting

An order management system has 500,000 customers. Most have under 20 orders; 20 enterprise customers each have over 100,000 orders. `GET /customers/{id}/orders` returns a customer's entire order list in one call.

The team observes:

- Overall API p50 stays low, yet peak-hour p99 climbs to several seconds.
- Database CPU is not always high; occasionally the JVM consumes heavy memory mapping huge lists.
- Enterprise customer requests concentrate on a handful of partitions.
- The team doubled the thread pool size, yet p99 failed to improve sustainably.
- A background job aggregating orders by `customerId` also hits those huge keys.

### Questions

1. Which signs indicate workload **skew**, rather than merely insufficient CPU?
2. Why might enlarging the thread pool make things worse?
3. What additional measurements separate DB, memory, serialization, and queue causes?
4. What changes reduce per-request work while still meeting user needs?
5. If aggregation must preserve all transactions accurately, should you immediately split `customerId` into subkeys?
6. How would you design load tests to prove gains for both regular and enterprise customers?

### Analysis Guide

**Skew:** A few customers hold massive datasets, certain partitions run hot, and p99 is far higher than median. Inspect order count distribution per customer, query times by customer tier, and actual returned row counts.

**Thread pool:** More threads do not add real database or memory capacity. They can let more heavy requests run concurrently, worsening GC, connection contention, and queues.

**Measurements:** Trace result-set sizes, DB rows returned, query times, pool wait, allocations, GC, and serialization times. Slice metrics by tenant size or bucket instead of viewing one system-wide p99 chart.

**Reducing work:** Stable keyset pagination, time-range filters, indexes matching query predicates, async export APIs, and suitable summary tables. API changes must respect existing client contracts.

**Splitting keys:** Only do so if ordering, transactions, and aggregation semantics remain intact. For independent reads or commutative sums, fan-out/reduce can work; for ordered updates, never drop guarantees for speed.

**Testing:** Include typical customers, enterprise customers, repeated hot-key traffic, concurrent enterprise customers, and bursts. Compare p50/p95/p99, successful requests, DB rows scanned, memory, and rejection rates at equal load.

## 17. Self-Practice Exercises

### Exercise 1 — Calculating Hot-Key Impact

A system receives 10,000 requests/minute across 1,000 keys. One key receives 6,000 requests, while the remaining 999 keys share 4,000 requests.

Answer:
- What percentage of requests hit the hot key?
- If partitioned via `hash(key)`, will adding partitions spread that key's requests automatically?
- If each hot-key request costs three times a normal request, what is the hot key's share of relative work?

*Hint:* The hot key takes **60% of requests**. At 3x unit cost, hot work is 18,000 units vs. 4,000 for the rest, so its work share is **18,000 / 22,000 ≈ 81.8%**. Adding partitions will not split one key if routing maps it deterministically to one partition.

### Exercise 2 — Explaining p99

In a test, p50 = 20 ms, p95 = 100 ms, p99 = 2,000 ms, with a 0.2% error rate.

State at least three hypotheses for the tail latency and measurements to distinguish them. Explain why improving p50 from 20 ms to 15 ms does not prove users see fewer slow requests.

*Hint:* Check cache misses, large payloads, hot partitions, GC, lock contention, DB pool waits, and timeouts/retries. Slice measurements by request type, size, and processing stage.

### Exercise 3 — SQL Joins and Cardinality

Table **orders** has 100 rows with `customerId = A`; table **customer_labels** has 20 rows also belonging to A. Joining strictly on `customerId` with no other filter produces how many rows for A?

*Hint:* It can produce **100 × 20 = 2,000** rows for A. Check whether that matches the business relationship; if not, fix join keys/predicates rather than blindly slapping on `DISTINCT`.

### Exercise 4 — Designing Load Tests

An order API handles 300 req/s smoothly with roughly uniform random SKUs. During a flash sale, 70% of requests hit one SKU.

Propose two tests at **equal arrival rates**—one uniform and one hot-key—and list metrics to compare: p95/p99, cache hit/miss, DB queries, locks, connection counts, and errors. Explain why equal requests/second can yield starkly different outcomes.

### Exercise 5 — Caching Decisions

A team wants to cache account balances because each origin query takes 30 ms. Someone says "caching is always faster, so let's do it".

List:
- Freshness and accuracy requirements that must be clarified upfront?
- Consequences of stale cached balances?
- Whether to cache balances directly for transfer decisions or only secondary views?
- What must be measured before deciding?

*Hint:* Performance goals must never override consistency and access-control contracts. Optimizations must match business risk.

### Exercise 6 — Evaluating Data Structures

A service uses **`HashMap<String, List<Order>>`** to group all orders by tenant in RAM before summing. For large tenants, each `List` is huge; with many tenants, key counts are large too.

Propose how to investigate and list alternatives such as database-side aggregation, streaming/batching, external sorting, or pre-aggregation. Distinguish when full details must remain in memory vs. when only totals are needed.

## 18. Knowledge Check

**Question 1.** If cluster average CPU is 40%, is the system guaranteed not to be saturated?

*Answer:* No. A single partition, lock, connection pool, or external dependency can be saturated; cluster averages hide node imbalance.

**Question 2.** Why does "1,000 requests/second" fail to fully describe a load?

*Answer:* Requests vary in data volume, CPU, I/O, payload size, and side effects. You need the workload mix and distribution across keys/tenants.

**Question 3.** One key carries 80% of traffic. Does doubling partitions under the same `hash(key)` fix the hot key?

*Answer:* Not automatically. One key still hashes to one partition under that rule; explore caching, work reduction, routing changes, or key splitting while preserving contracts.

**Question 4.** Why measure p95/p99 alongside averages?

*Answer:* Averages hide small cohorts of very slow requests that hurt user experience and hold resources longer.

**Question 5.** Does an indexed query run fast for every filter value?

*Answer:* No. Effectiveness depends on selectivity, data distribution, statistics, execution plans, and how much data must be read.

**Question 6.** What can a uniform-data load test miss?

*Answer:* Hot keys, partition skew, huge data groups, lock contention, cache stampedes, and slow tails for specific tenants.

**Question 7.** `LongAdder` works well for call counters; can it replace transaction balances requiring exact snapshots?

*Answer:* Do not assume so. `LongAdder` optimizes specific concurrent counter patterns; **`sum()`** is not an atomic snapshot during concurrent updates, so it does not satisfy transactional consistency requirements.

**Question 8.** How do you verify a Java optimization truly helps an API?

*Answer:* Check via profilers and end-to-end measurements on representative loads, comparing p95/p99, throughput, resources, error rates, and correctness—not just a single method's microbenchmark.

## Takeaways

**Performance under rising load and skewed data** cannot be evaluated from one fast request or a single average. Observe **throughput, tail latency, saturation, queues, dependencies, and work distribution across keys/tenants/partitions**. One hot key can overload a single partition while the cluster still has spare CPU; one large data group or unselective join can degrade p99 even while most requests stay fast. Reliable improvements come from **measuring on representative workloads, pinpointing bottlenecks, cutting unnecessary work, bounding resources, and re-verifying correctness**. Choices like caching, batching, partitioning, or added parallelism must align with business contracts and real operational capabilities.
