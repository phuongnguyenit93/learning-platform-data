# Verifying Improvements with Before-and-After Evidence

A development team notices an order-listing API returning results slowly and decides to "optimize the query". After editing, a single run on a personal laptop takes 120 ms instead of 400 ms. The team concludes performance more than tripled. Yet the first run might have just booted the JVM while the second benefited from warm caches; queried data might differ, concurrency might differ, or timing might measure only inside the controller while skipping serialization.

**A performance improvement is credible only when you prove what changed, measure under comparable conditions, and confirm behavior remains correct.** Sometimes newer code runs faster yet consumes more memory, increases errors under load, or speeds up a tiny calculation while most latency still comes from the database.

This lesson belongs to the **Performance and Resources** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, where code quality is evaluated across three goals: **reliable, understandable, and easy to change**. Before-and-after measurement guides evidence-based improvements, exposes trade-offs, and keeps teams from maintaining complex optimizations with unproven value.

After this lesson, you will be able to:

- Write a concrete performance hypothesis and define pass criteria before editing code.
- Choose the right metrics for response time, throughput, CPU, memory, I/O, GC, and dependency utilization.
- Collect reproducible **baseline** measurements, change one intended factor, and re-measure with the same method.
- Distinguish real improvements from artifacts caused by caches, JIT, data differences, environment shifts, or load changes.
- Use a Java example to spot N+1 queries, cut database round trips, and verify behavioral equivalence.
- Recognize the limits of microbenchmarks, unit tests, and load tests, combining them appropriately.
- Decide whether to keep, tune, or revert an optimization based on benefits, risks, and maintenance cost.

## 1. "Faster" Is a Conditional Conclusion

Claiming "version B is faster than version A" lacks essential context unless you answer:

1. **Faster at which operation?** An in-memory lookup, an HTTP API, a report export job, or a full user journey?
2. **With what data and load?** 100 records or 1 million records; a single isolated request or hundreds per second?
3. **By which metric?** Median latency, p95, peak throughput, CPU, or batch completion time?
4. **How large is the difference?** 1 ms, 100 ms, or 30% at p95?
5. **Was behavior preserved?** Are results, ordering, permissions, transactions, and error handling equivalent?
6. **At what cost?** Memory, connection counts, code complexity, infrastructure spend, or stability under load?

A single change can improve one metric while worsening another. For example, caching cuts query count yet consumes RAM and risks serving stale data. Batching requests cuts network calls yet can inflate response payloads and increase per-item wait times.

Never start with a solution name like "let's add a cache" or "let's use parallel streams". Start with a **measurable symptom** and a falsifiable hypothesis.

## 2. State a Hypothesis and Criteria Before Optimizing

Suppose `GET /orders?customerId=...` shows p95 around 700 ms under expected load. Tracing reveals most of the time is spent fetching line items for each order.

A strong hypothesis:

> When a page holds 100 orders, each order triggers a separate query for its items. If we fetch items in one query across the page's order ID list, query count typically drops from 101 to 2 and API p95 should fall, provided returned data and ordering stay equivalent.

This is a **prediction**, not a measured result yet. It states the cause, planned change, and expected evidence.

Illustrative acceptance criteria:

- Under a 40 requests/second workload on the same dataset, p95 must drop substantially and meet the agreed target.
- Data-fetching queries per 100-order page drop as predicted.
- Error rates do not rise, and p99 and memory usage do not degrade significantly.
- Orders, line items, ordering, and access controls stay identical.

Agree on **practical significance**. Saving 2 ms on a 1-second API rarely justifies extra memory and complexity. Conversely, saving 2 ms on a step called millions of times per minute can be highly worthwhile.

### Distinguishing Goals from Measurements

| Information Type | Example | Role |
| --- | --- | --- |
| Business goal | 95% of requests under target load finish under 300 ms | Defines user-facing quality requirement |
| Technical hypothesis | Cut 101 queries down to 2 via batch fetch | Explains why the change should help |
| Observed metrics | p50, p95, p99, query count, database CPU | Tests hypothesis and trade-offs |
| Comparison conditions | Identical data, load, JVM version, resources | Keeps results meaningful |
| Safety guardrails | No corrupted data, no error spike, no OOM | Prevents speed gains from breaking other quality attributes |

Do not treat the example's numeric target as a universal standard. Acceptable latency for an interactive API differs from a background batch aggregation job.

## 3. Pick the Right Metrics for the Performance Aspect Under Review

### Latency and Percentiles

**Latency** is how long an operation takes to finish—for example, from server receipt until response completion at the chosen measurement point. Client-side measurements also include network transit and intermediate hops.

- `p50`: roughly 50% of observations have latency no greater than this value.
- `p95`: roughly 95% of observations do not exceed this mark; useful for seeing slow-cohort experience.
- `p99`: reveals the slower tail, though it fluctuates sharply when sample counts are small.

**Averages cannot replace percentiles.** A few very slow requests can heavily hurt user experience even when averages look healthy.

Never compare p95 from 50 requests on the old build against p95 from 100,000 requests on the new build without accounting for sample confidence and load differences. Nor should you average per-minute p95s and call that the overall p95; percentiles must come from raw distributions or properly mergeable histograms.

### Throughput and Saturation

**Throughput** is completed work per unit time: requests/second, records/minute, or jobs/hour. **Saturation** is how close a resource is to its limit: busy CPU, waiting connection pools, growing queues, or blocked threads.

A change might improve p95 at 10 requests/second yet fail to sustain 200 requests/second. Conversely, raising parallelism can boost aggregate throughput while lengthening individual request latency under high load.

### Resources and Reliability

| Metric | When It Matters | Pitfalls to Avoid |
| --- | --- | --- |
| p50/p95/p99 latency | Interactive APIs, user experience | Know exact start/end boundaries of measurement |
| Throughput | Overall serving capacity | Do not equate "server finishes more" with "each user gets faster responses" |
| CPU time / utilization | Compute optimization, CPU load | Low CPU may simply mean threads are waiting on I/O |
| Allocation rate, heap, GC pauses | Memory pressure, GC stop times | Low live heap does not mean low allocation rate |
| Query count, SQL time, connection wait | Database-bound APIs | Fewer queries do not guarantee lower total SQL time |
| Network calls / bytes | Connection cost, external service calls | Fewer calls can return larger payloads |
| Queue depth, active workers | Background tasks and concurrency | Empty queues can mean requests are being rejected |
| Error and timeout rates | Reliability under load | Looking faster by skipping work or failing early is invalid |

When picking metrics, ask "which bottleneck limits requests?" before choosing between CPU profilers, DB query logs, tracing, or load tests.

## 4. Establish a Baseline Before Changing Code

A **baseline** is the measurement set of the current version under clearly documented conditions. Without a recorded baseline, after-the-fact comparisons rely on memory or arbitrary single runs.

A minimal baseline should record:

- **Version:** running commit or build ID, configuration, and startup flags.
- **Environment:** CPU, memory, JVM/JDK, connection pools, database, and related dependencies.
- **Dataset:** order count, items per order, size distributions, indexes, and cache state.
- **Workload:** request mix, arrival rate, concurrent clients/threads, and measurement duration.
- **Measurement method:** latency start/end points, histogram collection, tools, and timing.
- **Results:** latency, throughput, errors, and resources across multiple runs.

If testing on the same host, keep everything else stable. If the environment also changed (e.g., upgrading JDK or adding CPUs), treat that as a separate factor rather than attributing the entire delta to your algorithm edit.

### Workload Shapes to Separate

A dataset of "100 orders" is rarely representative enough. You may need to test:

- **Typical case:** pages of 20–100 orders, each with several line items.
- **Valid heavy case:** many line items, high row counts, or selective/heavy filters.
- **Empty case:** zero orders or zero items; ensure no redundant queries fire.
- **Concurrent load:** many clients calling concurrently, sharing pools.
- **Cold vs. warm conditions:** unstabilized caches/memory/JIT vs. steady state.

Avoid choosing only the smallest dataset because it is easy to test. An optimization that helps only on massive datasets must be weighed against any overhead on common small cases.

## 5. Java Scenario: Spotting N+1 Queries

Suppose each request returns a page of orders and each order's item list. The repository exposes these methods:

```java
import java.util.List;

record Order(long id, String customerId) {}
record OrderItem(long id, long orderId, String sku, int quantity) {}
record OrderView(Order order, List<OrderItem> items) {}

interface OrderRepository {
    List<Order> findPageByCustomer(String customerId, int pageSize);
    List<OrderItem> findItemsForOrder(long orderId);
    List<OrderItem> findItemsForOrders(List<Long> orderIds);
}
```

In the initial version, code loops over every order to fetch its items:

```java
final class OrderReader {
    private final OrderRepository repository;

    OrderReader(OrderRepository repository) {
        this.repository = repository;
    }

    List<OrderView> loadBefore(String customerId, int pageSize) {
        List<Order> orders =
                repository.findPageByCustomer(customerId, pageSize);

        return orders.stream()
                .map(order -> new OrderView(
                        order,
                        repository.findItemsForOrder(order.id())))
                .toList();
    }
}
```

If `findPageByCustomer` runs one query and each `findItemsForOrder` runs another query, a page of `N` orders issues roughly `1 + N` queries. For `N = 100`, that is **101 queries** in this model.

This is commonly called an **N+1 query**. Under load, database network round trips, connection borrowing, and query overhead accumulate.

Still, **never assume N+1 solely from reading a loop**. The repository might cache, use batch fetching, or rely on ORM fetch rules. Measure actual SQL statements and times at the database boundary before editing.

### Why Controller-Only Timing Misses the Root Cause

Suppose tracing shows:

```text
HTTP request:             710 ms
  ├─ auth / permissions:   15 ms
  ├─ order list query:     35 ms
  ├─ item fetch loop:     580 ms
  ├─ DTO / serialization:  45 ms
  └─ remainder:            35 ms
```

These numbers are **illustrative trace examples only**, not measurements from a live system. They suggest item fetching is a prime optimization candidate, though you must still verify which spans overlap under async execution.

## 6. Improved Version: Batch Loading While Preserving Behavior

One improvement fetches the page of orders first, then queries items for **that page's set of order IDs**:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

final class BatchedOrderReader {
    private final OrderRepository repository;

    BatchedOrderReader(OrderRepository repository) {
        this.repository = repository;
    }

    List<OrderView> loadAfter(String customerId, int pageSize) {
        List<Order> orders =
                repository.findPageByCustomer(customerId, pageSize);

        if (orders.isEmpty()) {
            return List.of();
        }

        List<Long> orderIds = orders.stream()
                .map(Order::id)
                .toList();

        Map<Long, List<OrderItem>> itemsByOrder =
                repository.findItemsForOrders(orderIds).stream()
                        .collect(Collectors.groupingBy(OrderItem::orderId));

        return orders.stream()
                .map(order -> new OrderView(
                        order,
                        List.copyOf(itemsByOrder.getOrDefault(
                                order.id(), List.of()))))
                .toList();
    }
}
```

If the repository runs **one query for the page** and **one query for all items**, query count drops conceptually from `1 + N` to `2` for non-empty pages. For empty pages, only the page query runs, skipping the item query altogether.

Concrete effects:

1. Reduces round trips across the application–database boundary.
2. Groups items by `orderId` in a `Map` for fast lookup when assembling views.
3. Preserves the order sequence from the fetched `orders` list.
4. Returns an empty item list rather than `null` for orders with no items.

**Do not treat query count as the sole proxy for performance.** A huge `IN` query can be resource-heavy, return large row volumes, and inflate Java heap. Page sizes must stay bounded; the repository may need to split batches to respect database parameter limits. Also specify item ordering in SQL if the UI or contract requires deterministic item ordering.

### Keeping Boundaries Right

Real repository implementations must use **bound parameters**, never concatenating client input into SQL strings. Batch queries must enforce the exact same tenant/data scope and permission checks as the single-order query. If data updates concurrently between the two queries, inspect transaction boundaries, isolation levels, and API consistency expectations.

`List.copyOf` returns an unmodifiable list, whereas an earlier repository might have returned a mutable list. If mutability was part of the public contract, check compatibility. Code that runs faster by altering behavior or permissions is **an unacceptable change**.

## 7. Verify Correctness Before Comparing Performance

Behavioral tests verify both versions produce identical outputs under controlled scenarios. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class OrderReaderTest {
    static final class FakeRepository implements OrderRepository {
        int singleItemCalls;
        int batchItemCalls;

        private final List<Order> orders = List.of(
                new Order(1L, "C-1"),
                new Order(2L, "C-1"));

        private final List<OrderItem> items = List.of(
                new OrderItem(10L, 1L, "SKU-A", 2),
                new OrderItem(11L, 1L, "SKU-B", 1));

        @Override
        public List<Order> findPageByCustomer(
                String customerId, int pageSize) {
            return orders.stream().limit(pageSize).toList();
        }

        @Override
        public List<OrderItem> findItemsForOrder(long orderId) {
            singleItemCalls++;
            return items.stream()
                    .filter(item -> item.orderId() == orderId)
                    .toList();
        }

        @Override
        public List<OrderItem> findItemsForOrders(List<Long> orderIds) {
            batchItemCalls++;
            return items.stream()
                    .filter(item -> orderIds.contains(item.orderId()))
                    .toList();
        }
    }

    @Test
    void batchVersionPreservesOrderAndItemContent() {
        FakeRepository beforeRepo = new FakeRepository();
        FakeRepository afterRepo = new FakeRepository();

        List<OrderView> before =
                new OrderReader(beforeRepo).loadBefore("C-1", 100);
        List<OrderView> after =
                new BatchedOrderReader(afterRepo).loadAfter("C-1", 100);

        assertEquals(before, after);
        assertEquals(2, beforeRepo.singleItemCalls);
        assertEquals(1, afterRepo.batchItemCalls);
        assertTrue(after.get(1).items().isEmpty());
    }
}
```

This test demonstrates **equivalence on fake data** and the reduction in repository call count. It **is not a timing measurement**, nor does it prove the real SQL implementation runs exactly two queries. Confirming SQL execution requires database integration tests or JDBC/ORM statement counters.

Add critical edge cases: empty pages, many items/duplicate SKUs, ordered items, page limits, multi-tenant isolation, concurrent updates, and DB failures. Check HTTP responses too if serialization or pagination contracts apply.

Always verify behavior **before announcing performance gains**. Code returning missing data is often faster, yet never counts as a valid optimization.

## 8. Designing Fair Before–After Experiments

A practical sequence follows these steps:

### Step 1: Pick a Measurable Question

For example: "Does batch fetching reduce p95 of the 100-order listing API at 40 requests/second without increasing error rates?"

Do not mix changing queries, upgrading the JVM, tuning connection pools, and adding instances at the same time. Changing multiple factors makes attribution impossible.

### Step 2: Lock Code Versions and Data

Record commits/builds of both versions, configurations, schemas, and test data snapshots. Fix the ratio of empty pages, full 100-order pages, and items per order. Avoid mutating data between runs when comparing algorithms on fixed inputs.

### Step 3: Keep Environment and Workload Comparable

Use identical CPU/RAM limits, JDK, connection pools, indexes, and databases. If autoscaling or shared services exist, record their impact. Configure the load generator with a **fixed arrival rate**, rather than "as fast as possible", when comparing latency at equal load.

### Step 4: Warm Up and Repeat Runs

Java relies on JIT compilation, class loading, caches, and GC. Measuring immediately upon startup reflects cold start more than steady state. Explicitly state warm-up duration, measurement window, and target cache state.

Run each build multiple times under equivalent conditions. Alternating order (A–B–A–B) helps reveal environmental drift over time. Never report only the single best run.

### Step 5: Collect Metrics Across Layers

In each run, capture at minimum:

- Latency p50/p95/p99 and distributions by route/request type.
- Completed RPS, response codes, timeouts, and error rates.
- SQL statement counts, total SQL duration, connection wait times.
- CPU, heap/allocation rate, GC, queues, or threads where relevant.

Collect every metric over the **exact same time window** as the workload so relationships can be interpreted accurately.

### Step 6: Inspect Deltas and Stability

Compare differences, run-to-run variance, and check for regressions anywhere. Improving p50 while worsening p99 may fail goals if users are sensitive to tail latency.

### Step 7: Decide and Archive Evidence

Document results, test conditions, modified code, unmeasured limits, and why the solution was kept or rejected. This helps future maintainers understand **why the current structure exists**.

## 9. Example: Reading a Before-and-After Table

The table below uses **purely hypothetical data to practice analysis**, not measurements from the Java snippet above.

Suppose each version ran 5 times: 5 minutes warm-up, 10 minutes measurement, with identical data and a 40 requests/second load. The table summarizes typical aggregated values under the same rules for both builds.

| Metric at Equal Workload | Before (A) | After (B) | Interpretation |
| --- | ---: | ---: | --- |
| Latency p50 | 170 ms | 90 ms | Typical requests finish faster |
| Latency p95 | 710 ms | 240 ms | Slow request cohort improved markedly |
| Latency p99 | 1,300 ms | 420 ms | Latency tail also improved |
| Queries per 100-order page | 101 | 2 | Matches hypothesis assuming no hidden caching/batching |
| DB CPU utilization | 65% | 46% | Lower database load under test conditions |
| Allocation/request | 1.4 MiB | 1.8 MiB | Allocation cost increased; inspect why |
| Error rate | 0.1% | 0.1% | No observed increase in hypothetical run |

For p95, the absolute drop is `710 − 240 = 470 ms`. The relative reduction is:

\[
\frac{710-240}{710}\times100\%\approx66.2\%.
\]

This is a meaningful gain **if** measurement methodology, datasets, and loads were truly equivalent. Meanwhile, allocation per request rose from 1.4 to 1.8 MiB—likely because batching builds extra lists and maps in memory; verify whether GC or memory pressure becomes concerning at higher loads.

Never write "66.2% overall system performance improvement". The figure specifically shows **API p95 at the tested workload dropped by roughly 66.2%**. It does not prove peak throughput rose by the same percentage, does not guarantee other datasets, and does not generalize to every endpoint.

### Two Signals That Require Investigation Before Concluding

**First:** query count dropped as expected, yet p95 stayed flat. Serialization, locking, connections, network, or an overly heavy batch query may dominate. Locate the new bottleneck rather than declaring victory just because queries dropped.

**Second:** p95 dropped, yet allocations surged and p99 worsened at 200 requests/second. The batch strategy may consume too much memory, driving GC or saturation. Compare across higher load tiers before rolling out to production.

## 10. Is the Observed Difference a Real Improvement?

Performance measurements carry noise. Common sources include:

- **JIT and class loading:** early Java execution is not yet optimized like steady state.
- **GC:** pause timings and counts differ across runs.
- **Caches:** app memory, ORM, query caches, DB buffer caches, OS page caches.
- **Data:** record counts, distributions, fragmentation, and shifting query plans.
- **System background:** competing processes taking CPU, disk, network, or shared cloud capacity.
- **Load:** variations in actual request rates and active clients.
- **Tooling:** sampling, profiler overhead, clock issues, and percentile estimation rules.

A difference smaller than run-to-run variance is insufficient to conclude. Report individual runs, medians across runs, observed ranges, and confidence intervals or proper statistical summaries where helpful.

Hypothetical example:

```text
p95 (ms) — five runs under identical conditions

A: 704, 718, 690, 713, 709
B: 236, 245, 240, 251, 238
```

The two groups clearly differ beyond within-group variance, though you still must verify identical sampling and rule out systematic environmental shifts. By contrast, a shift from 300 ms to 297 ms when runs fluctuate by ±20 ms is insufficient evidence.

**Never turn correlation into causation** merely because a chart dipped. Credible measurements tie the delta to the tested change under controlled, repeatable conditions.

## 11. Microbenchmarking with JMH: Measuring an In-Memory Algorithm

When asking "how do two Java algorithms compare in cost across input sizes?", a microbenchmark beats timing a single call.

Example comparing checking duplicate IDs via repeated linear scan vs. building a `HashSet`. Both must perform **the same total work**; the set variant must include building the set if production builds it per call.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class MembershipBenchmark {
    @Param({"100", "1000"})
    public int size;

    private List<String> requestedIds;
    private List<String> allowedIds;

    @Setup(Level.Trial)
    public void setup() {
        requestedIds = new ArrayList<>();
        allowedIds = new ArrayList<>();

        for (int i = 0; i < size; i++) {
            requestedIds.add("ID-" + i);
            if (i % 2 == 0) {
                allowedIds.add("ID-" + i);
            }
        }
    }

    @Benchmark
    public int linearSearch() {
        int matches = 0;
        for (String requested : requestedIds) {
            if (allowedIds.contains(requested)) {
                matches++;
            }
        }
        return matches;
    }

    @Benchmark
    public int hashSetSearch() {
        Set<String> lookup = new HashSet<>(allowedIds);
        int matches = 0;
        for (String requested : requestedIds) {
            if (lookup.contains(requested)) {
                matches++;
            }
        }
        return matches;
    }
}
```

This is a **JMH benchmark template requiring project JMH dependencies and runner**; it will not run directly via `java MembershipBenchmark.java`. When executing, configure warm-up, measurement iterations, JVM forks, and parameters properly. Never conclude from a single run.

Both methods return the matched ID count, letting you verify equal output before timing. JMH handles JVM quirks like warm-up, repetition, and dead-code elimination far better than one manual `System.nanoTime()` loop.

### What Microbenchmarks Cannot Answer

JMH cannot tell you if the live API under load got faster when most time sits in databases, networks, or serialization. In-memory membership checks may also run faster while using extra memory for the set. Validate conclusions at a higher tier closer to production workloads.

A favorable `@Benchmark` delta may still leave end-to-end latency unchanged. Determine **the share of total time** that segment occupies before investing heavily in optimizing it.

## 12. Analyze Bottlenecks Before Picking Solutions

Optimizing code that takes little time yields limited benefit. If a request takes 1 second—900 ms waiting on the database and 10 ms computing in Java—doubling computation speed saves at most roughly 5 ms if everything else stays unchanged.

A reasoning flowchart:

```text
Symptom: high p95
        |
        v
Inspect traces + metrics + profiles
        |
        +-- Mostly DB wait? --------> query plan, N+1, index, locks
        |
        +-- Mostly CPU? ------------> algorithm, profiler, JMH if needed
        |
        +-- Mostly GC/memory? ------> allocation, object lifetimes, heap
        |
        +-- Mostly network wait? ---> call count, payload, timeouts, batching
        |
        +-- Mostly queue wait? -----> concurrency, capacity, backpressure
        |
        v
Form concrete hypothesis -> change -> re-measure
```

Always separate **wall-clock time** (elapsed time) from **CPU time** (active CPU execution). An HTTP call taking 500 ms wall-clock may consume almost no CPU while the thread waits.

Concurrent load also reshapes bottlenecks. At light load, slowness comes from single-call latency; under heavy load, connection pools and queues often dominate.

### Mind the Upper Bound on Gains

If the target segment accounts for 20% of total time, even making it infinitely fast cuts total theoretical time by at most 20% while everything else holds steady. That is the intuition behind **Amdahl's Law**, checking whether improvement targets are realistic.

Time shares observed in a trace apply only to that workload; once you fix one bottleneck, another component can become the new limit. Never use a single fixed percentage to predict behavior across every load tier.

## 13. Performance and Resources Often Trade Off Against Each Other

A faster implementation may consume more of another resource:

- **Caching:** lowers read latency yet increases RAM, invalidation overhead, and stale-data risk.
- **Batching:** cuts DB/network calls yet holds larger payloads per batch and may raise batch-accumulation wait time.
- **Parallelism:** cuts runtime when idle resources exist yet increases threads, contention, and pool pressure.
- **Database indexes:** speed up read queries yet consume storage and slow down writes/updates.
- **Precomputation:** cuts read-time compute yet raises update cost and desynchronization risk.
- **Streaming:** lowers peak memory yet can increase I/O operations or total processing time.

Saying only "p95 dropped 60%" is incomplete if the new code uses four times more RAM or corrupts data under concurrency.

A decision table places **benefits, costs, and risks** side by side:

| Option | Expected Benefit | Costs / Risks to Measure |
| --- | --- | --- |
| Batch fetch items | Fewer DB round trips | Large payloads, RAM, and query plans |
| Add ID cache | Fewer repeated queries | Memory, invalidation, stale data |
| Enlarge thread pool | Potential throughput gain if headroom exists | Context switching, connection pool contention, queues |
| Better algorithm & data structure | Lower CPU on large datasets | Allocation and structure-building cost |
| Move reports to async job | Fast API response, controlled load | Job state, queues, storage, waiting experience |

Do not pick whichever row has the longest list of benefits; base the choice on real needs and measured numbers.

## 14. Post-Deployment Verification: Canaries and Live Observability

Test-environment numbers can diverge from production due to real data, networks, caches, traffic skew, and external dependencies. For impactful changes, roll out in stages:

1. **Set safety thresholds:** errors, timeouts, p95/p99, CPU, memory, DB load, and relevant business metrics.
2. **Canary deployment:** route a small traffic share to the new build with fast rollback ready.
3. **Compare identical time windows:** check for user, request-mix, and hardware differences between canary and control.
4. **Verify correctness:** not just latency, but returned data, completed orders, and business error counts.
5. **Ramp traffic gradually:** only once metrics stabilize; observe across representative load cycles.
6. **Record final decision:** keep, adjust, or roll back if thresholds breach.

Canaries help control for time-of-day variance, yet **do not automatically create a fair experiment**. If the canary receives lighter customers or runs on stronger hardware, observed differences may reflect those factors.

When both builds share the same database, one build's change can impact the control group too. Account for cross-effects before inferring causality.

### Measure What Users Actually Care About

Lowering latency on one endpoint may not speed up the full user journey. An order page may also depend on a shipping-quote API or browser rendering. Combine backend metrics with real user-experience signals where appropriate.

Likewise, boosting throughput while raising error rates or corrupting data is never a success.

## 15. Practices That Easily Lead to Wrong Performance Conclusions

**Measuring only once.** Results swing with JIT, caches, GC, and background load; always repeat.

**Changing multiple things before comparing.** Adding a cache, rewriting SQL, and adding CPU together hides which change mattered. Isolate changes where possible.

**Comparing mismatched datasets.** If old handled 1,000 records and new handled 100, faster timings prove nothing.

**Treating unit test runtime as a benchmark.** Unit tests verify behavior; runtimes reflect fixtures, JIT, and test runners. Use dedicated performance measurements.

**Optimizing only p50.** Slow requests can worsen while median improves; monitor p95/p99 and errors aligned with goals.

**Counting only queries or lines of code.** Fewer queries can still be heavier; shorter code can allocate more memory.

**Disabling validation, critical logging, or safeguards to go "faster".** Altering contracts and risk means the comparison is no longer equivalent.

**Growing caches without limits.** Hit rate may rise while memory, GC pauses, and staleness risks climb. Enforce quotas, TTLs, and eviction.

**Comparing latency across mismatched loads.** A system serving 100 RPS and one serving 50 RPS cannot have latencies compared directly without stating load.

**Ignoring optimization cost in source code.** Tiny speedups adding extra layers, flags, and hidden state degrade long-term maintainability.

**Trusting synthetic numbers over production reality.** Controlled tests and benchmarks are essential evidence, yet cannot mirror every live condition.

## 16. Before–After Report Template for a Change

A concise yet verifiable report can follow this structure:

```text
Problem:
  GET /orders p95 is high when returning pages with many orders.

Hypothesis:
  The repository runs one items query per order (N+1).

Change:
  Fetch items for the list of order IDs and group results by orderId.

Comparison conditions:
  Commits A and B; identical JDK, CPU/RAM, DB snapshot/indexes.
  Identical page mix, 40 RPS, 5-min warm-up, 10-min measurement.
  Each version run 5 times with per-run results saved.

Evidence:
  Queries/request: A ... ; B ...
  p50/p95/p99: A ... ; B ...
  Throughput/errors: A ... ; B ...
  DB CPU, allocation, GC: A ... ; B ...

Correctness checks:
  Tests for empty orders, many items, ordering, permissions, and DB errors.
  No output differences detected beyond intended behavior.

Limitations:
  Untested above ... load or under ... configuration.
  Re-measure when data grows by ...x.

Decision:
  Keep/adjust/revert, with rationale and monitoring thresholds.
```

Fill in numbers only after actually running measurements. The `...` placeholders represent real readings; never present hypothetical numbers as "evidence" without actual runs.

A strong report enables **reproducible reasoning**. Readers know what changed, on which data, how effective it was, and where conclusions stop.

## 17. Scenario Exercises

### Scenario A: Replacing a Loop with a Parallel Stream

A team switches a list transformation to `parallelStream()`. On a developer laptop with 10,000 items, runtime drops from 200 ms to 120 ms. Under concurrent requests, however, CPU hits nearly 100% and p99 rises.

Write an initial hypothesis, metrics to capture at both operation and whole-system levels, and load conditions to hold fixed. When should sequential processing be kept?

### Scenario B: Adding a Price Table Cache

A pricing API calls a dependency on every request. After adding a cache, p95 drops, yet some customers see old prices after updates. The team wants to declare the optimization a success.

Identify the altered business behavior, how to measure cache hits/misses, latency, RAM, stale data, and a plan to test freshness. When does caching fit a pricing contract?

### Scenario C: Cutting Queries with Batching

An order-listing API previously ran 101 queries and now runs 2. On 10-order pages, latency drops clearly; on 1,000-order pages, the batch query returns massive item lists and GC rises.

Propose a comparison workload suite, pagination limits, memory metrics, and how to read results per page tier. If `pageSize` cannot grow arbitrarily, where should that boundary be enforced?

### Scenario D: Optimizing a Tax Function

A profiler shows the tax method uses 2% of total CPU and 1% of request time. The team spends a week rewriting it to run 3x faster in JMH.

Estimate the maximum impact on request time if everything else stays constant, then list what additional evidence is needed to decide whether added code complexity is justified.

### Scenario E: Faster Reads, More Database Errors

After adding an index, read query p95 drops, yet write durations and deadlocks rise at peak hours. Evaluate success across the whole workload rather than reads alone, proposing before–after metrics and rollback conditions.

### Scenario F: Measuring in Two Different Environments

Version A was measured on a 2-CPU machine with a cold database; B ran on an 8-CPU machine with a warm buffer cache. B ran 70% faster.

Explain why the difference cannot be attributed to the code change. Redesign the experiment, listing which factors to fix and what measurements test the hypothesis.

For each scenario, answer along: **goal → hypothesis → baseline → test conditions → before/after evidence → correctness & trade-offs → decision**.

## 18. Key Takeaways

Evaluating performance improvements with evidence is a verifiable engineering loop:

1. **Observe:** identify which users or components face problems under which workload.
2. **Hypothesize:** state a measurable cause and expected outcome.
3. **Baseline:** measure multiple times, recording environment, data, load, and method.
4. **Change:** modify only the relevant part while preserving business behavior.
5. **Re-measure:** use the identical method, inspecting latency, throughput, errors, and resources.
6. **Evaluate:** separate real gains from noise, checking regressions and maintenance cost.
7. **Monitor:** verify in live conditions and archive evidence for future decisions.

**A good optimization is one you can explain and prove.** Faster code that is obscure, unverified, or breaks behavior is rarely higher quality. Before-and-after evidence helps teams keep genuinely valuable improvements while avoiding optimizations driven by gut feel or uncontrolled numbers.
