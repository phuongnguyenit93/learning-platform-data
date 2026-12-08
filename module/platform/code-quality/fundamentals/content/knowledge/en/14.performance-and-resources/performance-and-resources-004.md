# Costs of Computation, Allocation, I/O, and Waiting

In the `CODE_QUALITY_FUNDAMENTALS` module, code quality lies not only in returning the right result, but also in how **reliable, understandable, and easy to change** the code is when operating under real workloads. In the **Performance and Resources** chapter, distinguishing **computation cost**, **memory allocation**, **I/O**, and **waiting** helps developers pinpoint why a feature is slow or resource-heavy, rather than optimizing by intuition.

An API taking 400 ms does not mean the CPU spent 400 ms computing. During that span, the handling thread might have used the CPU for only 15 ms, spending the rest waiting for a database connection, an SQL query, another service's response, or a held lock. Conversely, a job processing millions of records might make almost no network calls while heavily consuming CPU, continuously allocating temporary objects, and pressuring the garbage collector.

**Lesson goal:** build a habit of reasoning from program work to consumed resources, gathering measurement evidence, and choosing changes with clear benefits that preserve correctness.

After this lesson, you will be able to:

- Distinguish request elapsed time (*wall-clock latency*) from CPU time, waiting, and I/O activity.
- Recognize algorithmic costs, object creation, GC, DB queries, network calls, locks, and queues in Java applications.
- Analyze an example slowed by repeated external lookups and design a batched loading approach.
- Understand why optimizing a small point may fail to improve overall performance.
- Use metrics, tracing, profilers, and load tests to verify an optimization hypothesis.
- Weigh performance trade-offs against memory, correctness, complexity, and resilience.

## 1. Response Time Is Not Just Computation Time

When a user clicks "Checkout", the perceived time is the span from sending the request until receiving a meaningful response. That span usually comprises multiple kinds of work:

| Cost Category | Typical Activities | Key Resource or Risk |
| --- | --- | --- |
| **Computation (CPU)** | Filtering, sorting, encryption, validation, pricing, data parsing | CPU processing time, algorithms, and parallelizability |
| **Memory allocation & management** | Creating temporary lists/strings/objects, holding caches, reclaiming garbage | Heap, allocation rate, GC, pause times, and memory pressure |
| **I/O (Input/Output)** | File reads, DB queries, HTTP calls, logging, data transmission | Device/network latency, bandwidth, number of round trips |
| **Waiting** | Waiting on locks, executor queues, connection pools, I/O results, synchronization | Contention, queue depth, concurrency limits, and timeouts |

**I/O and waiting often overlap in how they are observed.** A thread waiting for an HTTP response is experiencing I/O wait time, not two separate additive charges of "network time + waiting for network". GC likewise consumes JVM CPU while potentially pausing application work. Therefore, avoid summing metrics collected from disparate systems into one combined duration.

### Illustrating a Sequential Request Flow

Suppose tracing shows a request with the following **non-overlapping** segments (numbers are purely hypothetical for explanation):

| Activity Segment on the Main Path | Duration |
| --- | ---: |
| Authentication and local computation | 12 ms |
| Waiting to acquire a connection from the pool | 18 ms |
| Sending query and waiting for DB response | 85 ms |
| Mapping DB rows to objects and building response | 10 ms |
| Waiting on lock to update local state | 5 ms |
| **Total illustrative sequential duration** | **130 ms** |

The longest segment is interacting with the database, yet you cannot immediately conclude that **SQL** ran for 85 ms: that figure may include network time, DB lock waits, query execution, and reading results. You must measure deeper to know whether to optimize the SQL statement, add an index, fetch fewer fields, or resolve contention.

If tasks execute in parallel, request time can track the **critical path** rather than the sum of all individual durations. For example, two network calls started together that finish in 40 ms and 70 ms may span roughly 70 ms on the critical path plus coordination overhead, rather than defaulting to 110 ms. This holds only if the calls truly run concurrently without sequential dependencies between them.

```mermaid
flowchart LR
    A["Receive request"] --> B["Authenticate"]
    B --> C["Wait for connection pool"]
    C --> D["Call DB / wait for I/O"]
    D --> E["Transform result"]
    E --> F["Return response"]
    D -. "may include" .-> G["DB lock wait / I/O / CPU"]
```

### Distinguishing Performance Targets

- **Latency:** time to complete an operation or request, usually inspected via percentiles like p50/p95/p99.
- **Throughput:** requests or work items completed per unit of time.
- **CPU utilization:** share of CPU time used; know whether the denominator is one core, multiple cores, or container quota.
- **Allocation rate:** memory allocated for objects per unit of time.
- **Memory footprint:** memory currently held, covering heap and possibly off-heap memory depending on the metric.
- **Saturation:** how close a resource is to its limit, such as a full connection pool, growing queue, or CPU running at quota.
- **Error/timeout rate:** share of failed or timed-out requests; performance only matters while behavior remains correct.

Define **a measurable target** before changing code, such as: "At 100 requests/second, p95 latency of the get-cart endpoint is under 250 ms and error rate stays within committed limits." Thresholds in this lesson are illustrative examples, not defaults for every system.

## 2. Computation Cost: Look at Both Algorithm and Data Scale

The CPU performs comparisons, arithmetic, string parsing, data structure traversal, and cryptography. Computation cost is affected by both the **number of operations** and **operation type**, CPU cache locality, the JIT compiler, machine architecture, and resource contention.

Big-O notation describes how **step count grows with input size**. However, Big-O is not wall-clock milliseconds and omits constant factors. Two `O(n)` algorithms can still differ markedly due to allocation volume, memory access patterns, or I/O costs.

### Java Example: Choosing an Appropriate Data Structure

Suppose we need to find SKUs that were requested but are **not** in the existing SKU list. A simple implementation:

```java
import java.util.ArrayList;
import java.util.List;

static List<String> findMissing(
        List<String> requested, List<String> existing) {
    List<String> result = new ArrayList<>();
    for (String sku : requested) {
        if (!existing.contains(sku)) {
            result.add(sku);
        }
    }
    return result;
}
```

With `requested` having `n` elements and `existing` having `m` elements, `List.contains` may scan up to `m` items each time. In the worst case, search work scales as `O(n × m)`. When both lists are large, this can consume substantial CPU.

If you only need existence checks based on `equals/hashCode`, you can build a lookup set:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

static List<String> findMissing(
        List<String> requested, List<String> existing) {
    Set<String> existingSet = new HashSet<>(existing);
    List<String> result = new ArrayList<>();
    for (String sku : requested) {
        if (!existingSet.contains(sku)) {
            result.add(sku);
        }
    }
    return result;
}
```

Building the `HashSet` takes roughly `O(m)` average work and uses extra memory. Each lookup typically averages near `O(1)` if hashes distribute well, making total average cost approximately `O(n + m)` aside from building the output list. This is **not** a constant-time promise in all conditions: hash collisions, adversarial inputs, sizes, and runtime details still affect performance.

Both methods preserve the **order and duplicate occurrences** of missing SKUs in `requested`. Still, when switching data structures, check the equality contract: `HashSet` relies on both `hashCode` and `equals`; an object type with inconsistent `equals/hashCode` could behave differently from `List.contains`. Using `String` avoids that pitfall here.

**Trade-off:** for very small `m`, allocating a `HashSet` can cost more than linear scanning saves. Big-O only suggests where to measure; use realistic data and input sizes to decide.

### Avoid Confusing One Operation's Cost with the Whole Workflow

- A simple `for` loop is not necessarily a bottleneck; each iteration might call the DB or run complex regexes.
- Calling `stream()` is not inherently faster or slower than a loop; performance depends on the pipeline, boxing, allocation, optimizer behavior, and data.
- Using `parallelStream()` does not guarantee speedups. For small tasks, splitting overhead, contention, and the runtime environment can outweigh parallel gains.
- A short method can perform `O(n²)`, whereas a long method checking fixed conditions may take nearly constant time.

Algorithmic complexity matters, yet optimizing a program requires knowing **which call paths are hot** (*hot path*) and what data scales actually occur.

## 3. Memory Allocation: Look at Object Lifetimes, Not Just Heap Size

In Java, allocating objects on the heap is convenient and often very fast. However, a hot loop continuously creating short-lived objects drives up the **allocation rate**, pressuring memory regions and potentially increasing *garbage collection* (GC) activity.

Costs to distinguish:

- **Allocation:** creating objects, arrays, strings, wrappers, or intermediate collections.
- **Retention:** data remaining referenced, such as unbounded caches or collections holding all results.
- **Collection:** the JVM identifying and reclaiming unused objects; depending on the GC algorithm, phases consume concurrent CPU and/or pause the application.
- **Off-heap memory:** direct buffers, native memory, thread stacks, metaspace, etc., which affect process RSS/container limits even when heap looks fine.

**High allocation rate is not automatically a bug**, and you should not assume "creating objects is slow". The JVM can eliminate some allocations via JIT/escape analysis and other optimizations. What matters is measuring the impact on throughput, latency, GC, and memory under realistic load.

### Example: String Concatenation in a Loop

```java
import java.util.List;

static String joinSlow(List<String> parts) {
    String result = "";
    for (String part : parts) {
        result += part;
    }
    return result;
}
```

Because `String` is immutable, repeated string concatenation in a loop generally creates a new result rather than mutating the old string. For many similarly sized parts, total characters copied can grow quadratically with the number of parts. A clearer expression of intent:

```java
import java.util.List;

static String joinEfficiently(List<String> parts) {
    StringBuilder builder = new StringBuilder();
    for (String part : parts) {
        builder.append(part);
    }
    return builder.toString();
}
```

`StringBuilder` maintains a resizable buffer and typically avoids allocating a full new string on **every iteration**. For large inputs with a reasonably known total length, supplying an initial capacity can reduce array resizing. However, over-sizing wastes memory; only tune it when data shows it helps.

In code reviews, watch for similar patterns: creating `new ArrayList` inside each step when local scoping allows safe reuse, boxing/unboxing on hot paths, parsing the same data repeatedly, and collecting large streams into lists when incremental processing suffices. Never replace immutable objects with shared mutable state just to cut allocations if doing so introduces race conditions.

### Distinguishing GC Pressure from a Memory Leak

An application creating many **short-lived** objects may trigger frequent GCs while keeping live memory stable. An application retaining references to no-longer-needed data (such as an endlessly growing cache) causes the **live set** to climb: heap usage after GC cycles continues rising, leading to long pauses or `OutOfMemoryError`.

To tell them apart, inspect **heap charts over time**, allocation rates, GC logs/metrics, and heap dumps when appropriate. Looking at heap percentage at a single instant cannot prove a memory leak. When optimizing memory, never grow an unbounded cache and call it "reducing CPU", as you may just be shifting the cost to memory and GC.

## 4. I/O: Round-Trip Count Can Matter More Than a Few Computations

Reading and writing data typically has much higher latency than an in-memory calculation, though the exact gap depends on hardware, caches, queries, network paths, and system state. A single I/O call can involve acquiring a connection, sending a request, remote queuing, execution, data transfer, decoding, and releasing resources.

Therefore, **counting calls and transferred data volume** is often the best first step:

- How many SQL queries run per request? Are queries issued per element in a loop?
- Are you fetching extra columns or rows the user does not need?
- Do indexes and execution plans match the filter conditions?
- Are large files/HTTP payloads streamed in chunks instead of buffered wholly in RAM?
- Does every call define timeouts, response size limits, and clear retry rules?
- Are connections or resources held open longer than necessary?

### 4.1. Java Example: N+1 Queries in Basket Pricing

Suppose each basket line holds an SKU and quantity. The repository looks up unit prices in the database. The code below queries the repository **once per line**:

```java
import java.math.BigDecimal;
import java.util.List;

record BasketLine(String sku, int quantity) {
    BasketLine {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid basket line");
        }
    }
}

interface PriceRepository {
    BigDecimal findUnitPrice(String sku);
}

final class BasketPricing {
    private final PriceRepository repository;

    BasketPricing(PriceRepository repository) {
        this.repository = repository;
    }

    BigDecimal total(List<BasketLine> lines) {
        BigDecimal total = BigDecimal.ZERO;
        for (BasketLine line : lines) {
            BigDecimal price = repository.findUnitPrice(line.sku());
            if (price == null) {
                throw new IllegalStateException("Missing price: " + line.sku());
            }
            total = total.add(
                    price.multiply(BigDecimal.valueOf(line.quantity())));
        }
        return total;
    }
}
```

With 100 lines, the method triggers **100 lookups**. If each lookup is a DB query over the network, total duration can be dominated by round trips, even though `BigDecimal` multiplication is tiny. In ORM-backed code, a common variant is loading parent rows and lazily triggering a query per child: the *N+1 query problem*.

One improvement is introducing **an operation to load unit prices for a set of SKUs**. The repository interface and pricing code can look like:

```java
import java.math.BigDecimal;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

interface BulkPriceRepository {
    // Returns prices for found SKUs; must not return null values.
    Map<String, BigDecimal> findUnitPrices(Set<String> skus);
}

final class BulkBasketPricing {
    private final BulkPriceRepository repository;

    BulkBasketPricing(BulkPriceRepository repository) {
        this.repository = repository;
    }

    BigDecimal total(List<BasketLine> lines) {
        Set<String> skus = new LinkedHashSet<>();
        for (BasketLine line : lines) {
            skus.add(line.sku());
        }
        if (skus.isEmpty()) {
            return BigDecimal.ZERO;
        }

        Map<String, BigDecimal> prices = repository.findUnitPrices(skus);
        if (prices == null) {
            throw new IllegalStateException("Price lookup unavailable");
        }

        BigDecimal total = BigDecimal.ZERO;
        for (BasketLine line : lines) {
            BigDecimal price = prices.get(line.sku());
            if (price == null) {
                throw new IllegalStateException("Missing price: " + line.sku());
            }
            total = total.add(
                    price.multiply(BigDecimal.valueOf(line.quantity())));
        }
        return total;
    }
}
```

In this example, Java-level repository calls drop from **once per line** to **once for the entire basket**; the repository can implement this via a suitable query like `WHERE sku IN (...)` or an equivalent mechanism. However, that is the goal of the batch contract, **not a guarantee** that every DB/ORM executes exactly one physical query: the implementation may need to chunk batches to respect parameter count or query size limits.

Conditions to verify before switching:

1. **Preserve price semantics:** unit prices share the same currency, unit, and rounding rules; do not replace historical prices on finalized orders with current prices.
2. **Preserve missing-SKU handling:** missing SKUs from the repository must still raise errors rather than silently pricing at zero.
3. **Preserve quantities and lines:** summing still processes every line, including repeated SKUs; the SKU set is only for lookup.
4. **Control batch scale:** very large SKU sets may need pagination, chunking, or alternative parameter passing.
5. **Understand consistency:** multiple prices can change between reads. If rules require all prices from one consistent snapshot, design snapshots, transactions, or price-list versions; "calling one batch method" alone does not guarantee that.

**Trade-off:** the batch version allocates a `Set`, a `Map`, and holds price results in memory. If price lookups were previously served entirely from a local cache with very few items, gains will differ. I/O optimizations must measure **actual query counts**, **response payload sizes**, **DB time**, and **application memory**.

### 4.2. Reducing Unnecessary Data

Not every query should "SELECT all". On a listing page showing only SKU, name, and price, loading huge description fields increases transfer volume, decoding, and object allocation.

Commonly helpful practices:

- Fetch only required fields and rows; paginate according to real scale rather than loading everything by default.
- Watch out for deep `OFFSET` pagination on large tables; consider keyset pagination when sorting contracts permit.
- Add indexes matching filter and sort predicates after checking query plans and data distributions.
- Stream or chunk large files/responses instead of buffering everything in RAM when the problem allows.
- Compress payloads when bandwidth savings are significant, keeping in mind compression/decompression consumes CPU.

Verify both **correctness and result ordering**. Limiting rows, adding caches, or changing pagination can drop, duplicate, or desynchronize records if contracts are unclear.

## 5. Waiting Cost: Threads Idle on CPU Can Still Keep Users Waiting

A request can spend substantial time waiting, for example:

- Waiting on a connection pool when all connections are busy.
- Waiting on locks over shared state or database locks.
- Waiting on a `Future`, HTTP response, or another task.
- Waiting for an executor slot when active tasks hit the cap.
- Waiting on a shared overloaded resource, such as storage with a long queue.

**Waiting is not resource-free.** A waiting request can still hold memory, connections, transactions, threads, or quotas. As waiting requests pile up, cascading overload can follow: connection pools exhaust, executors fill, timeouts spike, and retries generate even more load.

### 5.1. Distinguishing CPU Time from Wall-Clock Time

In the JVM, profiling tools let you compare an operation's *wall-clock time* against the thread's CPU time. `System.nanoTime()` is suitable for measuring elapsed time within a process; it does **not** measure CPU time and is not an absolute wall-clock timestamp for business logging.

Illustrative timing snippet:

```java
long started = System.nanoTime();
try {
    processRequest();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    // Record via the chosen metrics/tracing mechanism.
    // Do not treat elapsedNanos as thread CPU time.
}
```

This observes the **elapsed time** of `processRequest()`, which may include CPU, GC, I/O, lock waits, and OS scheduling. Identifying CPU cost requires a profiler or CPU-time tooling. Adding synchronous detailed logging on hot paths also creates I/O, so measurement must minimize perturbation to what is being measured.

### 5.2. Queues Amplify Latency Near Capacity Limits

When arrival rate approaches a resource's processing capacity, new work queues up longer. Performance can therefore drop sharply even though **the time to execute a single calculation** barely changes.

Under **Little's Law** for a stable system with consistent measurements:

\[
L = \lambda W
\]

Where `L` is the average number of requests in the system, `\lambda` is the steady-state average arrival/completion rate, and `W` is the average time a request spends in the system (including waiting if within scope). For example, sustaining 100 requests/second with an average in-system time of 0.2 seconds means roughly 20 concurrent requests on average. This relationship applies to **averages**; never plug p95 into `W` to estimate p95 concurrency.

Little's Law **does not** tell you the exact thread or connection count needed, because that depends on execution mechanics, connection hold times, fan-out, and other limits. It reminds us that longer wait times increase the amount of work residing in the system unless arrival rates drop.

### 5.3. Do Not Treat Adding Threads as a Default Fix

Increasing threads or connections can sometimes reduce waiting if real headroom exists. Yet if the DB is already overloaded, raising concurrency makes more queries contend, drives DB CPU higher, worsens locking, and degrades p99. For CPU-bound work, adding threads past processing capacity adds context switching without proportional throughput gains.

Choose mitigations based on evidence:

| Waiting Issue | What to Inspect / Improve | Risk if Applied Mechanically |
| --- | --- | --- |
| Long connection pool wait | Connection hold time, query count, pool size, DB latency | Enlarging pool on a saturated DB makes things worse |
| JVM lock contention | Immutability scope, lock hold time, I/O inside locks | Splitting locks wrongly breaks consistency |
| Growing executor queue | Arrival/completion rates, worker cap, backpressure | Unbounded queues inflate latency and memory |
| Slow HTTP upstream | Timeouts, deadlines, connection reuse, retry policy, outcomes | Cascading retries amplify load and duplicate side effects |
| DB lock wait | Long transactions, write queries, isolation level, deadlocks | Dropping locks or lowering isolation can break invariants |
| High fan-out to other services | Calls per request, caches, batching, bounded parallelism | Excessive concurrent fan-out triggers upstream storms |

### 5.4. Bounded Parallelism and the Critical Path

Two **independent** I/O calls can run concurrently to cut latency, provided you verify they truly have no ordering dependency and handle partial failures properly. Firing unbounded parallel requests can overload upstreams and raise timeout rates.

In Java, `CompletableFuture`, executors, and async APIs help structure concurrent work. However, running **blocking I/O** via `supplyAsync` on an executor does not make I/O non-blocking; executor threads remain occupied while waiting. Real systems need appropriate executors, concurrency limits, timeouts/deadlines, and cancellation/load-shedding mechanisms.

Avoid using `Thread.sleep()` to "wait until the result is ready". For asynchronous work, await real completion signals or future outcomes per contract; sleeping merely delays execution without establishing a happens-before completion relationship.

## 6. Measure the Cause Instead of Guessing Fixes

A change qualifies as a "performance optimization" when **evidence** shows it improves a real target under comparable conditions without breaking other requirements. Typical minimal workflow:

1. Define the operation, load, and specific target.
2. Collect a baseline before modifying code.
3. Formulate a hypothesis about the slow resource or wait path.
4. Pick a measurement capable of falsifying the hypothesis.
5. Make one clearly scoped change.
6. Re-measure under equivalent conditions and verify correctness.

### 6.1. Choosing Tools for Each Question

| Question to Answer | Suitable Data or Tool | Interpretation Notes |
| --- | --- | --- |
| "Where is the user waiting?" | Distributed tracing, per-span durations, endpoint p95/p99 | Nested or parallel spans do not simply add up to total request time |
| "Which methods use CPU?" | CPU profiling, flame graphs, Java Flight Recorder (JFR) | Hot CPU does not automatically prove a section is easy or worth optimizing |
| "Where are many objects allocated?" | Allocation profiling, JFR allocation events, allocation rate | Allocation volume differs from live heap and GC count |
| "Is GC affecting latency?" | GC logs/metrics, pause times, heap occupancy, allocation rate | Correlate pause timestamps with latency spikes, not just GC count |
| "Are requests waiting on locks or thread pools?" | Thread dumps, JFR lock contention, pool queue/wait metrics | A thread in `WAITING` state alone does not prove deadlock |
| "Where are DB queries slow?" | SQL timings, query count, slow query log, `EXPLAIN`/execution plans | Check execution time, lock waits, I/O, and actual data volume |
| "Is upstream slow or the app slow?" | Connection acquisition time, DNS/TLS where relevant, request/response, retries | Tracing must separate queue wait from network/upstream time |
| "Does it saturate under higher load?" | Load tests, throughput, error rate, queue depth, resource saturation | Measure across multiple load levels, including near capacity |

Do not blindly enable heavy profiling or intense logging in production: collection can add overhead, expose sensitive data, or distort execution timing. Select sampling rates, collection windows, and environments carefully, and factor overhead into readings.

### 6.2. Percentiles Matter More Than a Single Average

Suppose most requests finish in 70 ms while a small subset waits 2 seconds on a lock. The average can mask the severely degraded experience of affected users.

Commonly tracked summary metrics:

- **p50:** roughly 50% of observations are at or below this mark; typically close to the median.
- **p95:** roughly 95% of observations do not exceed this mark, depending on the tool's percentile method.
- **p99:** tracks the slower tail; fluctuates easily with small sample sizes and must be read alongside sample counts.
- **Mean (average):** useful for aggregate resources/average duration, but does not represent tail latency well.

When comparing runs, control for **the same request mix**, data sizes, cache hit ratio, concurrency level, JDK version, heap/GC flags, CPU quota, and DB state. If pre-optimization tests used 5-line baskets and post-optimization used 500-line baskets, the numbers are not directly comparable.

### 6.3. Microbenchmarking Differs from End-to-End Measurement

To compare `List.contains` vs. `HashSet.contains` in Java, a microbenchmark harness like **JMH (Java Microbenchmark Harness)** is generally better than running one loop with `System.nanoTime()`. Reliable microbenchmarks must handle warm-up/JIT, avoid dead-code elimination and constant folding, run multiple iterations/forks, use representative inputs, and report variance.

Yet JMH cannot tell you how much faster the real endpoint became if the bottleneck is a DB query. Conversely, an end-to-end load test may not isolate the cost of a single data structure. Both measurement tiers **complement**, rather than replace, each other.

Measurements can run at these levels:

- **Unit/microbenchmark:** tests a small algorithm or operation with minimal I/O.
- **Integration benchmark:** tests real repositories/adapters with representative data.
- **Load/soak test:** tests many requests long enough to reveal queuing, GC, connection pools, memory retention, and failures under load.
- **Production observability:** confirms gains under live traffic using safe instrumentation and rollout practices.

## 7. Case Study: Diagnosing a Slow Basket Endpoint

Suppose `GET /basket/summary` faces rising traffic and users report slow responses. The team records **illustrative numbers, not a real benchmark**:

| Hypothetical Baseline Signal | Observation | Initial Interpretation |
| --- | ---: | --- |
| p95 latency | 420 ms | Slow request cohort exceeds the target under review |
| Service CPU | 25% of average quota | CPU is unlikely the primary bottleneck; check peaks and throttling |
| Repository calls per 80-line request | 80 calls | Signs of per-line unit price lookup |
| DB pool wait time on slow requests | 90 ms | Pool or queries may be holding connections too long |
| Total time across DB round trips | High and repeated | Inspect traces, query count, and execution plans |
| Allocation rate | Not yet measured | Cannot conclude GC or object allocation is the cause |

**Hypothesis 1:** much of the added latency occurs because each SKU triggers a separate price lookup; concurrent requests prolong connection hold times.

**Discriminating check:** check actual SQL query counts in tracing/DB metrics, and compare a batched loading approach on identical baskets and DB conditions. If query count, pool wait, and latency drop together, the hypothesis is strengthened. If the repository was already fully cached in memory and issued no SQL, redirect the investigation.

**Fix approach:** use `BulkBasketPricing` from section 4 with a batch repository; thoroughly test prices, quantities, repeated SKUs, missing SKUs, and empty baskets. Then re-measure:

| Post-Fix Criterion | What to Verify |
| --- | --- |
| Correctness | Totals remain unchanged for equivalent data, including boundary and error cases |
| I/O count | Actual SQL statements per request drop as expected, not just Java method calls |
| Latency | p50/p95/p99 under equivalent load, with no increase in timeouts |
| Memory | Price-table `Map` does not push heap/GC beyond acceptable limits |
| DB load | Does not create overly huge `IN` clauses, worse query plans, or worse lock waits |
| Reliability | Does not read wrong price versions or silently skip items when an SKU is missing |

Under high concurrency, cutting DB round trips can shorten connection hold times and reduce **pool wait**, even if the batch approach uses slightly more CPU and memory in the application.

### Testing the Batch Approach Behavior

A JUnit 5 unit test can verify not only the total amount, but also that the repository is invoked exactly once, because **reducing call count is a concrete goal of this fix**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class BulkBasketPricingTest {
    @Test
    void usesOneBatchAndPreservesLineQuantities() {
        AtomicInteger calls = new AtomicInteger();
        BulkPriceRepository repository = skus -> {
            calls.incrementAndGet();
            assertEquals(Set.of("A", "B"), skus);
            return Map.of(
                    "A", new BigDecimal("100000"),
                    "B", new BigDecimal("20000"));
        };

        BulkBasketPricing pricing = new BulkBasketPricing(repository);
        BigDecimal actual = pricing.total(List.of(
                new BasketLine("A", 2),
                new BasketLine("B", 3)));

        assertEquals(new BigDecimal("260000"), actual);
        assertEquals(1, calls.get());
    }

    @Test
    void emptyBasketSkipsLookup() {
        AtomicInteger calls = new AtomicInteger();
        BulkPriceRepository repository = skus -> {
            calls.incrementAndGet();
            return Map.of();
        };

        assertEquals(BigDecimal.ZERO,
                new BulkBasketPricing(repository).total(List.of()));
        assertEquals(0, calls.get());
    }
}
```

This tests the business class contract with a fake repository. It **does not prove** the real repository runs exactly one SQL statement or that the DB is faster. Integration tests and measurements against a real repository are needed to monitor queries, timings, load, and potential errors.

## 8. Understanding Trade-Offs and Limits of Every Optimization

### 8.1. Amdahl's Law: Optimizing a Small Fraction Yields Small Overall Gains

Suppose a sequential task spends 10% of its time in local computation and 90% in I/O/waiting. Even if computation time drops to nearly zero, total latency drops by at most roughly 10% in this simplified model.

With improvable time fraction `p` and speedup `s` of that part alone, the idealized Amdahl model states:

\[
S_{\text{total}} = \frac{1}{(1-p)+\frac{p}{s}}
\]

If `p = 0.1` and `s` approaches infinity, overall speed increases by at most roughly `1 / 0.9 ≈ 1.11` times. This formula assumes the rest stays constant, total work stays unchanged, and fractions are measured consistently; in systems with contention, queues, or parallel execution, real behavior can be far more non-linear.

Thus, when requests spend most of their time waiting on the DB, micro-optimizing a Java expression taking a few microseconds is rarely the best priority.

### 8.2. Costs Often Shift Rather Than Disappear

| Proposed Optimization | Potential Benefit | Shifted Cost / Risk |
| --- | --- | --- |
| Cache computation/DB results | Reduces repeated CPU and I/O | Extra memory, stale data, invalidation, cache contention |
| Batch queries/HTTP calls | Fewer round trips | Large responses, memory, parameter limits, partial failure handling |
| Parallelize I/O calls | Cuts critical-path latency | Higher concurrency; pools/DB/upstreams may saturate |
| Stream data in chunks | Cuts peak memory | May increase read calls, logic complexity, and recovery effort |
| Increase connection pool | Cuts pool wait in some cases | DB may overload or suffer increased lock contention |
| Retain objects / reuse buffers | Cuts temporary allocations | Shared mutable state, memory retention, concurrency hazards |
| Add DB index | Speeds up matching reads | Extra storage, write and index maintenance overhead |
| Compress payloads | Reduces network transfer | Adds CPU and compression/decompression latency |

An optimization can improve the average while worsening p99, raising error rates under load, or breaking correctness. Evaluate properties jointly rather than picking the single prettiest number.

### 8.3. Load Shedding Is Part of Reliable Design

When a system nears saturation, limiting concurrent work, backpressure, traffic prioritization, and controlled early rejection can be far better than accepting every request and letting them all wait until timeout. Appropriate limits **protect resources and preserve resilience**.

For operations with side effects such as placing orders or charging payments, design retries around idempotency keys and committed state. Trying to mask slow waits with unbounded retries can generate **extra work and duplicate outcomes**, hurting both performance and correctness.

## 9. Code Review Workflow Based on Real Costs

When you see code that "looks slow", ask questions in order:

1. **Which behavior matters?** Which endpoint, background job, or pipeline fails needs? Is latency, throughput, or memory the target?
2. **What are the inputs and load?** Line counts, dataset sizes, concurrency, cache hit rates, and resource limits?
3. **Where does the time go?** CPU, allocation/GC, I/O, lock waits, pools, or queues? What measured evidence supports this?
4. **Is the hypothesis falsifiable?** For example, "switching from per-row to batch queries will lower p95 at the same load."
5. **Which contracts must hold?** Outputs, ordering, errors, consistency, monetary accuracy, access control, and side effects?
6. **What are the trade-offs?** CPU for RAM, RAM for I/O, latency for concurrency, caching for data freshness?
7. **Was it re-measured after the fix?** Compared under identical conditions, confirming no increase in errors, timeouts, or resource leaks?

Do not refactor an entire codebase when a new SQL query is the primary culprit. Conversely, do not postpone fixing an `O(n × m)` algorithm on large data merely because machine-wide average CPU looks low; inspect CPU during peak load and on the executing path.

## 10. Practice Exercises

### Exercise 1 — Classify Costs

A request takes 300 ms; tracing records 20 ms local processing, 60 ms waiting on the connection pool, 200 ms for DB activity, and 20 ms building the response, with non-overlapping segments. Classify computation, I/O, and waiting; identify what to measure next to tell whether the 200 ms DB time is SQL execution or lock/network wait. Explain why looking only at CPU usage is insufficient.

### Exercise 2 — Choose a Data Structure

Given two SKU lists of lengths `n` and `m`, explain the worst-case complexity of `List.contains` inside a loop; compare it against `HashSet` in average time and memory. Identify a very small `m` scenario where rushing to change is unwarranted.

### Exercise 3 — N+1 in the Shopping Basket

A basket has 80 lines and the current repository runs SQL for each `findUnitPrice`. Design a batch price-loading contract, describing behavior for duplicate SKUs, missing SKUs, and concurrent price changes. Write unit tests verifying totals remain unchanged and check **actual** query counts at the integration layer.

### Exercise 4 — Distinguish Memory Leaks from High Allocation

One system has a high allocation rate yet stable heap after GC; another shows post-GC heap climbing steadily over hours. For each system, state a hypothesis, metrics to inspect, and actions to avoid before concluding.

### Exercise 5 — Queues and Increasing Workers

A pool has growing waiting requests while the DB is already near CPU and I/O limits. If you double the pool size, what outcomes might occur? Propose how to measure pool wait, connection hold time, throughput, tail latency, and timeout rates to decide whether to enlarge the pool or reduce query volume.

### Exercise 6 — Controlled Benchmarks

Compare the two string-joining implementations in section 3. Build a microbenchmark plan covering varied input sizes, warm-up, avoiding JIT dead-code distortions, and allocation comparisons. Explain why these numbers alone cannot predict full endpoint p95.

### Exercise 7 — Optimize While Preserving Correct Data

The team adds a price cache to avoid queries. Product prices change, yet previously placed orders must retain their confirmed prices. Propose a price-reading policy, price versioning, and cache invalidation rules; identify tests proving historical prices do not change.

### Exercise 8 — Pick Where to Improve First

A service has 30% CPU, high p99, and rising upstream timeouts, while the code contains a heavily branched method. Formulate hypotheses across all four cost categories, propose discriminating measurements, and explain why code complexity metrics alone cannot prove the branchy method causes latency.

**Self-evaluation criteria:** learners identify performance targets, distinguish CPU/allocation/I-O/waiting costs, choose matching metrics, spot risks of optimizing the wrong layer, and verify business behavior remains intact after changes.

## Takeaways

**Performance is an outcome of the entire execution path, not CPU speed alone.** Computation costs involve algorithms and data; allocation costs involve object lifetimes, heap, and GC; I/O involves round trips, payload sizes, and downstream services; waiting involves locks, pools, queues, and saturated resources. These cost groups overlap and interact. Always **measure first, form hypotheses, fix the real bottleneck, and verify afterward**, while safeguarding correctness and reliability. Truly high-quality code meets performance requirements while remaining **understandable, testable, and safe to change**.
