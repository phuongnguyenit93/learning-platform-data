# Time and Resource Efficiency

A feature can return the exact right result yet take too long to respond, forcing users to wait or causing the system to collapse under higher traffic. Another feature may answer fast while consuming excessive memory or database connections, degrading other features. Both raise issues of **performance efficiency** (time and resource efficiency).

Within the **Quality Dimensions** group of the CODE_QUALITY_FUNDAMENTALS module, performance efficiency evaluates whether source code performs the right work **within defined time, load, and resource limits**. It is also part of determining whether code is reliable, understandable, and easy to change: speed optimizations have no value if they produce wrong results or make code unmaintainable.

## 1. Understanding Efficiency Properly

**Performance efficiency** is the ability to produce expected results with appropriate response times and resource consumption under specific operating conditions.

This concept must be tied to **measurement context**: inputs, data size, concurrent users, hardware, database, network, JVM version, and runtime configuration. Without context, statements like "this function is fast" or "this app eats RAM" are insufficient to judge quality.

For example, for the same product-search API:

- With 10 products, scanning an in-memory list can complete almost instantaneously.
- With 10 million products, that same scan can consume significant time and CPU.
- With hundreds of concurrent requests, database queries may wait for connections even though the Java code itself did not change.

Therefore, consider **results** alongside the **cost to produce those results**.

### 1.1. Three Characteristic Groups to Observe

| Group | Meaning | Example metrics |
| --- | --- | --- |
| Time behavior | How long does it take to complete an operation? | Response time, processing time, p95/p99 latency |
| Resource utilization | How many resources are consumed while doing the work? | CPU, heap memory, allocated bytes, disk, network, connection count |
| Capacity / load handling | What demand level can be served within required limits? | Throughput, concurrent requests, error rate as load rises |

These groups are connected yet distinct. A service can show good response times at low load and degrade sharply under high load. An optimization may reduce CPU while increasing memory usage. Evaluation must rely on **multiple metrics tied to real goals**.

## 2. Time: Latency, Response Time, and Throughput

### 2.1. Latency and Response Time

In an API, **response time** is typically measured from when the caller sends a request until it receives the response across a chosen measurement boundary. This time can include:

1. Waiting in a queue or waiting for a worker thread.
2. Input validation and business processing in Java.
3. Waiting on databases, caches, or external services.
4. Network data transfer and message serialization/deserialization.

When speaking of **latency**, always state which operation or hop is being measured. The latency of a single SQL query is not equivalent to the user's wait time for an entire page.

~~~text
HTTP request
    |
    +-- Wait for resources / queue
    +-- Java business processing
    +-- Database queries
    +-- External service calls
    +-- Build and transmit response
    |
HTTP response
~~~

Optimizing a Java loop alone yields little benefit if most actual time goes to SQL queries or network calls.

### 2.2. Averages Do Not Tell the Whole Story

Suppose an API has an average response time of 120 ms. That number does not reveal whether some users are waiting several seconds.

**Percentiles** help describe the latency distribution:

- **p50:** roughly 50% of measurements do not exceed this value.
- **p95:** roughly 95% of measurements do not exceed this value.
- **p99:** roughly 99% of measurements do not exceed this value.

For example, if p95 is 400 ms, roughly 95% of requests in the measured sample responded within 400 ms, while roughly 5% may have taken longer. Percentiles must be computed over a sufficiently large sample with clear measurement methodology and load.

Averages, p50, p95, and p99 are all useful. High **tail latency** often points toward queueing delays, slow queries, garbage collection pauses, or contention bottlenecks under load.

### 2.3. Throughput and Load

**Throughput** is the amount of work completed per unit of time, such as:

- Completed HTTP requests per second (*requests/second*).
- Orders processed per minute.
- Records imported or exported per second.

Throughput must be paired with **success rate and latency**. A service returning thousands of error responses per second cannot be called efficient simply because completed request count is high.

**Load** describes the demand a system must serve: arrival rate of requests, work per request, concurrent actors, data size, or a combination of those factors.

As demand rises, finite resources like CPU, bandwidth, connection pools, and worker threads can become bottlenecks. Below saturation, higher load may still increase throughput. Beyond it, wait times and error rates can climb rapidly while throughput barely grows or drops.

Do not assume doubling thread count doubles throughput: shared resources and context switching can slow the system down.

## 3. Resources Are More Than Just CPU and RAM

| Resource | What to monitor? | Example issues |
| --- | --- | --- |
| CPU | Utilization, CPU time, anomalies under load | Recomputing identical data, unnecessary loops |
| Memory | Heap usage, allocation rate, long-lived objects | Loading entire huge files into RAM, holding unneeded references |
| Garbage collection (GC) | Pause frequency and duration, allocation pressure | Creating excessive temporary objects on hot paths |
| Disk and database | Read/write counts, I/O time, slow queries, connections | Issuing one query per element in a list |
| Network | Data volume transferred, round-trip count, wait time | Calling a remote service repeatedly instead of batching sensibly |
| Threads, connections, locks | Active counts, wait time, contention | Holding locks too long, exhausting connection pools |

**Resources carry opportunity cost.** When one request holds memory or a connection longer than necessary, other requests may have to wait. High consumption can also raise operational costs.

However, **minimizing resource usage is not always the optimal goal**. A service using extra RAM for a cache can cut database queries and reduce latency dramatically. What must be evaluated is the benefit, cost, and risk of that choice.

## 4. Algorithm Efficiency: Java Example

Suppose you have an array of order IDs and need to determine **whether any ID appears at least twice**. The two implementations below share the same contract:

- Return **true** if two equal elements exist; otherwise return **false**.
- Two **null** elements count as duplicates.
- String comparison is case-sensitive.
- If the input array itself is **null**, throw **NullPointerException** with message **orderIds**.

### 4.1. Approach A: Pairwise Comparison

~~~java
import java.util.Objects;

public final class DuplicateOrderIdChecker {
    private DuplicateOrderIdChecker() {}

    public static boolean hasDuplicate(String[] orderIds) {
        Objects.requireNonNull(orderIds, "orderIds");

        for (int i = 0; i < orderIds.length; i++) {
            for (int j = i + 1; j < orderIds.length; j++) {
                if (Objects.equals(orderIds[i], orderIds[j])) {
                    return true;
                }
            }
        }
        return false;
    }
}
~~~

When there are no duplicates, this approach checks about \(n(n-1)/2\) pairs for an array of length \(n\). Thus:

- **Time complexity:** \(O(n^2)\) in the worst case.
- **Extra memory:** \(O(1)\), excluding the input.

This approach is easy to understand and can fit when arrays are always tiny or extra memory is strictly constrained.

### 4.2. Approach B: Tracking Seen IDs

~~~java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

public final class DuplicateOrderIdChecker {
    private DuplicateOrderIdChecker() {}

    public static boolean hasDuplicate(String[] orderIds) {
        Objects.requireNonNull(orderIds, "orderIds");

        Set<String> seen = new HashSet<>();
        for (String orderId : orderIds) {
            if (!seen.add(orderId)) {
                return true;
            }
        }
        return false;
    }
}
~~~

Here, **HashSet.add** returns **false** if the set already contains an equivalent element. **HashSet** allows one **null** element, so the rule that two **null** values count as duplicates is preserved.

Under typical hashing conditions:

- **Expected time:** \(O(n)\) for the full array because each insert/lookup in HashSet normally averages \(O(1)\).
- **Extra memory:** \(O(n)\) when storing many distinct IDs.

This is a **time-memory trade-off**: Approach B can be far more efficient at large counts, yet allocates the set and internal structures. For very small inputs, the cost of creating a HashSet can make it no faster than Approach A. Big-O notation describes growth trends, **not actual runtime measurements**.

### 4.3. Verifying Behavior When Changing Algorithms

Both approaches are designed to preserve the same contract. Before changing code, test these cases:

| Input | Expected result | Reason |
| --- | --- | --- |
| Empty array | false | No IDs |
| Contains only A | false | Only one element |
| A, B, A | true | Duplicate at non-adjacent positions |
| A, B, C | false | No duplicates |
| null, A, null | true | Two null values count as duplicate |
| A, a | false | Case-sensitive comparison |
| Null input array | Throws NullPointerException with message orderIds | Invalid input |

JUnit 5 test example covering part of the contract:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class DuplicateOrderIdCheckerTest {
    @Test
    void detectsDuplicateIncludingNullElements() {
        assertTrue(DuplicateOrderIdChecker.hasDuplicate(
                new String[] {"A", "B", "A"}));
        assertTrue(DuplicateOrderIdChecker.hasDuplicate(
                new String[] {null, "A", null}));
    }

    @Test
    void reportsNoDuplicate() {
        assertFalse(DuplicateOrderIdChecker.hasDuplicate(new String[0]));
        assertFalse(DuplicateOrderIdChecker.hasDuplicate(
                new String[] {"A", "a"}));
    }

    @Test
    void rejectsNullArray() {
        NullPointerException error = assertThrows(
                NullPointerException.class,
                () -> DuplicateOrderIdChecker.hasDuplicate(null));
        assertEquals("orderIds", error.getMessage());
    }
}
~~~

These tests guard behavior when changing data structures. They do not prove performance improved. To conclude Approach B is faster in the real system, **measure on representative data and operating conditions**.

## 5. Real Bottlenecks Often Lie Outside Loops

Algorithmic complexity matters, yet overall efficiency also depends on how software interacts with other resources.

### 5.1. Repeated Database Queries

Suppose you need to display 100 orders along with customer details. An implementation that runs a customer lookup query for each order can trigger hundreds of queries. This manifests the **N+1 queries** problem.

Improvements can include **JOIN** queries, *batch fetching*, or redesigning data retrieval to cut database round-trips. Any choice still needs verification for correctness, row counts, duplicate-row risks from JOINs, memory use, and real query performance.

### 5.2. Handling Large Data

Reading an entire multi-gigabyte file into one String or in-memory list can cause huge allocations, prolonged GC pauses, or even *OutOfMemoryError*.

Where the problem allows, *streaming* or batch processing bounds the amount of data held at once. Conversely, batches that are too small can increase I/O overhead and round-trips. Choose an appropriate batch size through measurement.

### 5.3. Caching, Concurrency, and Contention

- **Caching** reduces repeated computation and queries, yet consumes RAM and demands a data-refresh strategy.
- **Parallel processing** can exploit multiple CPU cores, yet adds coordination overhead and contention risk, especially on small tasks.
- **Synchronization locks** protect shared state, yet if locks span wide scopes or are held across I/O, other requests stall.
- **Limiting in-flight work** sometimes keeps a system steadier by preventing resource exhaustion and curbing runaway queue times.

No single technique is always faster in every context; identify the true bottleneck and side effects first.

## 6. Measuring to Optimize with Evidence

### 6.1. Start with a Testable Requirement

For example, a non-functional requirement can be stated as:

> In the defined test environment, with representative data and a steady load of 150 requests/second, at least 95% of successful product-search requests must respond within 300 ms; the error rate must stay within the agreed threshold.

These numbers are **illustrative examples**, not mandatory thresholds for every service. A good requirement specifies measurement boundaries, request types, data, load level, test duration, environment, and acceptance thresholds.

### 6.2. Distinguishing Measurement Tools and Levels

| Approach | Best suited to answer | Things to watch out for |
| --- | --- | --- |
| **Microbenchmark** with JMH | Which data structure or small method has lower overhead? | Requires JVM warm-up, JIT/GC control, and avoiding dead-code elimination distortion |
| **Profiler** such as Java Flight Recorder | Where are CPU, allocations, and wait time concentrated? | Choose representative load and understand overhead; do not judge from one stack trace |
| **Load test** | How does the API behave as request rate and volume climb? | Examine latency, throughput, errors, and resources together |
| **Production monitoring** | At what loads or times does the live system struggle? | Correlate metrics, logs, traces, and deployment context |

Timing a single method once with **System.nanoTime()** is generally **unreliable** for comparing small Java optimizations. JIT compilation, code *warm-up*, garbage collection, OS load, and input data can introduce huge skew. Use JMH for method-level benchmarks and load tests when the target is end-to-end API experience.

### 6.3. Example Before-and-After Comparison

The table below shows **hypothetical figures to illustrate interpretation**, not real benchmark results:

| Metric under identical load and data | Before change | After change | Interpretation |
| --- | ---: | ---: | --- |
| Response time p50 | 110 ms | 95 ms | Typical users wait less |
| Response time p95 | 620 ms | 240 ms | Tail latency improved markedly |
| Response time p99 | 1,400 ms | 710 ms | Slow outliers remain to investigate |
| Average service CPU | 75% | 64% | Lower CPU pressure at measured load |
| Allocated memory per request | 1.2 MB | 1.8 MB | Trade-off: allocation rose, check GC impact |
| Error rate | 0.1% | 0.1% | Neither improvement nor regression seen here |

You cannot declare "total optimization success" solely from p95 dropping. Check whether increased allocation worsens GC at higher load, whether any behavioral regressions appeared, and whether runs are stable.

### 6.4. Step-by-Step Efficiency Improvement Workflow

1. **Define expectations:** behavior to preserve, latency or resource to improve, load conditions, and target thresholds.
2. **Measure baseline:** collect response time, throughput, errors, and resources on representative workloads. Record configuration for repeatability.
3. **Locate bottlenecks:** use profilers, traces, query stats, and metrics; separate compute time from wait time.
4. **Form a hypothesis:** e.g., "reducing queries from N to a small batch will lower p95 for long lists."
5. **Change controllably:** adjust algorithm, data structure, query, or resource management; avoid changing too many areas at once if attribution becomes unclear.
6. **Verify behavior:** run business tests, boundary cases, and appropriate integration tests.
7. **Re-measure and compare:** use the same load, data, environment, and method; run multiple trials if noisy. Inspect all metrics, including those that might worsen.
8. **Preserve observability:** keep regression tests and key metrics to catch degradations in future changes.

This workflow connects **runtime efficiency** to **safe code change**: an improvement needs evidence that it solves the intended issue without breaking existing contracts.

## 7. Common Trade-offs

| Choice | Potential benefit | Cost or risk |
| --- | --- | --- |
| Use HashSet for lookups | Fast average lookups on large data | Memory overhead; depends on data traits and hashing cost |
| Add a cache | Fewer repeated computations, queries, or network calls | Stale data, cache invalidation, memory, operational complexity |
| Increase parallelism | Uses multiple CPUs when work splits cleanly | Coordination overhead, contention, concurrency bugs |
| Stream processing | Cuts peak memory usage | Harder logic; not every task supports streaming |
| Batch requests or queries | Fewer I/O operations and round-trips | Can add batching delay, return excess data, alter ordering |
| Precompute results | Lower cost at read time | Higher write and synchronization cost |

**Trade-offs also touch internal quality.** A solution saving a few microseconds while making code hard to understand, hard to test, or prone to concurrency bugs may not be worth it if the system is nowhere near that performance limit.

## 8. Common Misconceptions

**"Fewer lines of code run faster."** Line count mostly reflects expression style. Speed depends on algorithms, data structures, execution paths, and environment.

**"Lower Big-O complexity always runs faster."** Big-O describes scaling as input grows. Constant factors, allocations, CPU cache locality, and small input sizes can make a better-Big-O solution slower at small scale.

**"If CPU is low, it can't be slow."** The program may be waiting on I/O, locks, or connections. Low CPU can coincide with very high latency.

**"Adding memory always makes the system faster."** More memory only helps when relieving a concrete bottleneck. Retaining too many objects or allocating constantly can still trigger heavy GC.

**"One benchmark run is enough."** Results require sound methodology, representative data, reasonable variance, and repeatability; otherwise you risk optimizing noise.

**"Faster means higher quality."** If an optimization breaks results, loses data, or excessively harms maintainability, the system has not improved overall.

## 9. Practice Scenario

An order-history API shows a p95 of 1.2 seconds under heavy user load. A developer sees Java server CPU at only 25% and proposes adding more threads. Meanwhile, a request trace reveals each transaction issues a separate query to fetch the customer name; for long lists, database wait time dominates response latency.

Consider:

1. Which metric shows users are impacted? Which metric is insufficient to conclude the root cause?
2. What is the most plausible bottleneck hypothesis?
3. What change can be tried before adding threads?
4. After the change, what else should be monitored besides p95?
5. How do you ensure the transaction list still preserves exact content, ordering, and authorization rules?

**Reference hints:** p95 reflects tail latency and shows a subset of users waiting long; 25% CPU does not rule out I/O bottlenecks. The trace points to an N+1 query issue; consider batch fetching or a tailored query, then compare under identical load. Monitor query count, SQL time, throughput, errors, connection count, memory, and returned contract. Integration tests should verify exact transactions, proper user scoping, and no duplicate or missing rows.

## 10. Key Takeaways

- Performance efficiency examines **completion time** and **resource consumption** under **defined load, data, and environment**.
- Distinguish **latency**, **throughput**, and **resource utilization**; no single metric fully describes quality.
- Algorithm analysis predicts scaling with input size, yet real performance also depends on I/O, concurrency, JVM behavior, and data traits.
- Optimization must start from **measurement and a bottleneck hypothesis**, then be verified with representative data.
- Every optimization must **preserve correct behavior** and weigh memory cost, complexity, testability, and maintainability.
