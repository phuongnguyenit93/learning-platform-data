# Measure Before Optimizing Impactful Code

## 1. Why Performance Needs Evidence Instead of Intuition

A Java snippet with multiple loops or a long-looking query is not necessarily what makes users wait. Conversely, a single simple line calling an external service can account for most of the response time. If a team optimizes based on gut feeling, they can make code harder to read while delivering virtually no benefit to users.

In the `CODE_QUALITY_FUNDAMENTALS` module, learners explore **the properties that determine whether source code is reliable, understandable, and easy to change**. This topic in the **Performance and Resources** chapter is: **measure before optimizing impactful code**. It is not just a technique for speeding up programs, but also a way to preserve design quality: relying on data to avoid unnecessary complexity and never trading correctness for untrustworthy measurements.

Suppose an order-viewing API responds slowly. The team plans to replace `ArrayList` with `HashMap` in a search step, assuming map lookups are always faster. However, real measurements might show that most time is spent in a database query, while the search step takes only a tiny fraction. If so, optimizing the data structure will barely change what users experience.

On the other hand, if profiling shows that matching thousands of customer IDs runs repeatedly on a hot path, changing the data structure can be justified. The conditions are that **you must measure the right path**, verify both implementations produce identical results, and inspect memory costs as well.

### Learning Objectives

- Distinguish **user-facing goals** from technical metrics such as CPU, allocation, latency, throughput, and GC.
- Know how to establish an initial **baseline** before modifying code.
- Use system observability, profiling, and benchmarks at the right level to locate impactful code.
- Understand a Java example comparing list vs. set lookups, including correctness and memory trade-offs.
- Recognize common JVM measurement pitfalls: cold start, JIT, GC, unrepresentative data, mixed-in I/O, and dead-code elimination in benchmarks.
- Evaluate whether an optimization is worth keeping when factoring in complexity, reliability, and operational cost.

## 2. Before Measuring: Define the Problem and Target Outcome

A vague request like "make the API faster" is not enough to pick where to optimize. First, you need to know **who is affected**, **which operation is slow**, **under what conditions**, and **what level of change counts as useful**.

| Question | Example Answer to Verify |
| --- | --- |
| What problem do users face? | Order list loads slowly when filtering by excluded customer IDs |
| Scope of impact? | Order read endpoint during peak hours |
| Reproduction conditions? | Around 10,000 orders and 5,000 customer IDs excluded from the filter |
| Primary criterion? | p95 response time of the endpoint at the specified load |
| Guardrail criteria? | Error rate, filter results, CPU, memory, and GC time do not degrade past limits |
| Resource constraints? | Current memory budget, instance count, review and testing effort |
| Release goal? | Before/after measurement evidence and a rollback plan if load rises |

The numbers in the table are **hypothetical data for a learning scenario**, not figures from a real system.

### 2.1. Distinguishing Goals from Proxy Metrics

If the goal is for users to get results sooner, prioritize measuring end-to-end response time and success rate for the relevant flow. CPU or allocation are **explanatory or warning** metrics, but lower CPU does not automatically mean a faster UI.

If the goal is to cut operational cost, measure throughput per instance, CPU/memory usage at the same load, instances needed to hold SLOs, and infrastructure cost. A function running faster in a microbenchmark may not lower cost if the service spends most of its time waiting on I/O.

If the goal is to avoid running out of memory, measuring average latency alone is insufficient: monitor heap, allocation rate, off-heap memory when relevant, GC counts, and container resource limits.

### 2.2. Measurement Targets Must Be Specific

A well-formed target looks like this:

> On a defined representative dataset and load level, reduce the p95 latency of the order-filtering endpoint without changing result ordering or matched set, while neither increasing errors nor exceeding the allowed memory budget.

This target does not prescribe a specific technique like "must use a cache" or "must add threads". It lets measurement drive the solution.

## 3. Measure the Right Quantities: Latency, Throughput, and Resources

| Metric | Meaning | Interpretation Risks |
| --- | --- | --- |
| **Latency** | Time for one operation to finish | A good average can still hide very slow requests |
| **p50 / p95 / p99** | Response time percentiles: roughly 50%, 95%, and 99% of observations do not exceed that value | Requires enough samples and an appropriate window; p99 fluctuates easily with few samples |
| **Throughput** | Operations processed per unit of time | Higher throughput can come with higher latency and error rates |
| **CPU utilization** | Share of CPU resources used during the measurement interval | Low CPU may be due to waiting on I/O, locks, or insufficient load |
| **Heap / RSS / native memory** | Different views of memory consumption | Small heap does not equal small total process memory |
| **Allocation rate** | Rate of object/memory allocation | High allocation can increase GC pressure, though it is not automatically a bug |
| **GC pause / GC time** | Time the application spends on or paused by GC | Must account for collector, JVM version, and load characteristics |
| **Error / timeout rate** | Share of failed or timed-out requests | Being "faster" by skipping work or failing early is not a useful improvement |
| **Queue depth / saturation** | Backlog level or resource saturation | May point to a bottleneck outside the code currently under inspection |

**p95** does not mean "95% of requests take that exact duration". It is a percentile threshold over an observation set computed by a specific rule. Nor can you take the arithmetic mean of per-instance p95s and claim it as the system-wide p95; you must aggregate from compatible distributions or histograms.

### 3.1. Aligning the Measurement Path with Behavior

An HTTP request may pass through:

```mermaid
flowchart LR
    A[Client request] --> B[Authentication]
    B --> C[Application logic]
    C --> D[Database / external service]
    D --> E[Serialize response]
    E --> F[Client receives result]
```

Measuring total latency from B to E shows how long the backend takes; measuring from A to F can include network and client overhead. **These two numbers answer two different questions.** If the issue is that users perceive slowness, client-side or synthetic end-to-end data may be needed. To locate the cause inside the backend, per-component traces and metrics are required.

### 3.2. Do Not Optimize Speed at the Expense of Correctness

A fix that makes an API faster by skipping permission checks, querying incomplete data, not waiting for a transaction to finish, or ignoring error states is **quality degradation**, not a successful optimization. Performance numbers should accompany business correctness checks: returned record counts, transaction states, uniqueness, monetary precision, and error rates.

## 4. Find the Bottleneck Before Changing Code

Diagnosis typically narrows from broad to specific:

1. **View the whole system:** which endpoint violates targets? Is it slow by time of day, data size, or concurrent load?
2. **Read metrics:** is CPU saturated, are queues growing, does the connection pool have room, is GC rising?
3. **Correlate tracing:** is time concentrated in Java logic, SQL, external HTTP calls, or serialization?
4. **Profile the process under realistic load:** which methods consume CPU or allocate heavily? Are threads waiting on locks, I/O, or thread pools?
5. **Form a falsifiable hypothesis:** "The excluded ID list is scanned linearly for each order, causing CPU growth when the list is large."
6. **Only then propose a change:** change data structures, optimize queries, adjust batching, enforce limits, or cache as needed.

### 4.1. Tools and Evidence Sources in Java

| Method | Answers | Caveats |
| --- | --- | --- |
| Application metrics (e.g., Micrometer/OpenTelemetry) | Slow endpoints, error rates, percentiles, throughput | Metric labels must control cardinality; never attach user IDs |
| Distributed tracing | Which requests wait on DB/HTTP or make repeated calls | Sampling and instrumentation have overhead; not every request has a trace |
| Java Flight Recorder (JFR) | CPU, allocation, GC, locks, and select JVM behavior | Choose appropriate configuration; events and detail depend on JDK |
| Java Mission Control / JFR readers | Investigating JFR recordings | Understand filters and load conditions |
| CPU / allocation profiler | Hot methods, major allocation sources | Sampling and instrumentation have limits; re-measure under representative conditions |
| DB query plans / query metrics | Slow SQL, scans, indexes, N+1 queries | Measure with representative data and statistics; caches affect results |
| Load tests in a controlled environment | Latency, throughput, saturation as users increase | Need safe limits, defined load model, and dataset |
| JMH | Comparing small, in-process Java snippets | Does not replace measuring API, DB, network, or the whole system |

When measuring in practice, pick tools based on your JDK, framework, and operational permissions. **Enabling maximum-detail profiling in production is not always safe**: overhead, sensitive data, and CPU/disk limits must be controlled.

### 4.2. A CPU Hotspot Is Not Necessarily the Whole Cause

A method accounting for 70% of an active thread's CPU time may be worth investigating, yet if requests spend 90% of their time waiting on the network, cutting CPU in that method may barely improve end-to-end latency.

Likewise, if 90% of CPU time belongs to a background job outside the user request path experiencing complaints, optimizing that job may cut resource cost without solving the endpoint's target. Always connect **the bottleneck to the impact you want to improve**.

## 5. A Simple Model: Limits to Gains from Optimizing One Part

Amdahl's Law helps sanity-check expectations when one fraction of time can be sped up while the rest stays unchanged:

\[
S = \frac{1}{(1-f) + f/s}
\]

Where:

- \(f\) is the **fraction of time** spent in the optimized portion relative to initial total time;
- \(s\) is the speedup factor of that portion;
- \(S\) is the maximum overall speedup under this model.

**Hypothetical example:** if 20% of processing time is in the Java logic being optimized and the remaining 80% is unchanged work, making the Java logic twice as fast (\(s=2\)) yields only:

\[
S = \frac{1}{0.8 + 0.2/2}
  = \frac{1}{0.9}
  \approx 1.11
\]

That means the whole operation is roughly **1.11 times** faster, corresponding to about a **10%** drop in total time under ideal assumptions. This is not a real benchmark result, and reality is further shaped by concurrency, resource contention, caches, GC, and interacting components.

Takeaway: **do not look only at "the function is 2x faster"**; know how much time that function occupies on the critical path.

## 6. Java Example: Optimizing an Impactful Filter Loop While Preserving Results

### 6.1. Context and Hypothesis

An API needs to retain orders whose customer ID is **not in a blocked list**. In our hypothetical scenario, each request may process thousands of orders and thousands of blocked IDs.

Business requirements:

- Preserve the **relative order** of allowed orders.
- Do not drop or duplicate orders.
- Match customer IDs strictly via `String.equals`; do not automatically ignore case.
- The blocked ID list may contain duplicates; duplicates must not alter check semantics.
- Inputs have been validated per contract: `Order` cannot be null and customer IDs are non-blank.
- The method must not mutate input collections.

**Hypothesis:** if every order calls `List.contains` on a long blocked list, total comparisons can grow sharply. Building a `HashSet` once per request may pay off when the lists are large enough.

### 6.2. Current Approach: Linear Lookup

Place the Java 17 example in `OrderFilters.java`:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class OrderFilters {
    private OrderFilters() {}

    public record Order(String orderId, String customerId) {
        public Order {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("orderId must not be blank");
            }
            if (customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("customerId must not be blank");
            }
        }
    }

    public static List<Order> filterUsingList(
            List<Order> orders, List<String> blockedCustomerIds) {

        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(blockedCustomerIds, "blockedCustomerIds");

        List<Order> allowed = new ArrayList<>();
        for (Order order : orders) {
            if (!blockedCustomerIds.contains(order.customerId())) {
                allowed.add(order);
            }
        }
        return List.copyOf(allowed);
    }

    public static List<Order> filterUsingSet(
            List<Order> orders, List<String> blockedCustomerIds) {

        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(blockedCustomerIds, "blockedCustomerIds");

        Set<String> blockedLookup = new HashSet<>(blockedCustomerIds);
        List<Order> allowed = new ArrayList<>();
        for (Order order : orders) {
            if (!blockedLookup.contains(order.customerId())) {
                allowed.add(order);
            }
        }
        return List.copyOf(allowed);
    }
}
```

Both methods return a new list, preserve original order, and compare strings with identical semantics for valid inputs. If `orders` contains a null element, both can fail at `order.customerId()`; the example assumes validated inputs and does not treat null orders as accepted input.

### 6.3. Complexity Analysis Is Only an Initial Hypothesis

Notation:

- \(n\): number of orders to filter;
- \(m\): number of blocked customer IDs.

With a standard list, `contains` may scan up to \(m\) items per call, so search cost can scale as **\(O(nm)\)**. With `HashSet`, building the set typically takes roughly **\(O(m)\)**, and lookups expect near **\(O(1)\)** each, giving an average total around **\(O(n+m)\)**, aside from building the output list.

This is an **average-case model**; actual `HashSet` performance depends on hash distribution, string comparison, data sizes, JVM, and CPU caches. Notably, the set version adds roughly **\(O(m)\)** memory for the lookup structure alongside memory for the result list.

**Important:** if \(m\) is only 2 or 3, the cost of allocating a `HashSet` may exceed lookup savings. If the blocked list is shared and reused across requests, rebuilding the set every call may be suboptimal; however, caching/reuse introduces refresh rules, immutability, and concurrency safety. Only measurement decides which approach fits real load.

### 6.4. Behavioral Equivalence Tests Before Benchmarking

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderFiltersTest {
    @Test
    void keepsOrderAndIgnoresDuplicateBlockedIds() {
        var orders = List.of(
                new OrderFilters.Order("o1", "c1"),
                new OrderFilters.Order("o2", "c2"),
                new OrderFilters.Order("o3", "c3"),
                new OrderFilters.Order("o4", "c1"));

        var blockedIds = List.of("c2", "c2", "other");

        var expected = List.of(
                new OrderFilters.Order("o1", "c1"),
                new OrderFilters.Order("o3", "c3"),
                new OrderFilters.Order("o4", "c1"));

        assertEquals(expected,
                OrderFilters.filterUsingList(orders, blockedIds));
        assertEquals(expected,
                OrderFilters.filterUsingSet(orders, blockedIds));
    }

    @Test
    void preservesAllOrdersWhenBlockedListIsEmpty() {
        var orders = List.of(new OrderFilters.Order("o1", "c1"));

        assertEquals(orders, OrderFilters.filterUsingList(orders, List.of()));
        assertEquals(orders, OrderFilters.filterUsingSet(orders, List.of()));
    }

    @Test
    void doesNotIgnoreCaseWithoutBusinessRequirement() {
        var orders = List.of(new OrderFilters.Order("o1", "ABC"));

        assertEquals(orders, OrderFilters.filterUsingList(orders, List.of("abc")));
        assertEquals(orders, OrderFilters.filterUsingSet(orders, List.of("abc")));
    }
}
```

These tests protect the **filtering contract**; they do not verify which one runs faster. Add null/invalid-element tests if application boundaries allow unvalidated inputs. For large or randomized inputs, **property-based testing** can compare both implementations across many valid lists, though test results must still be interpreted within scope.

Never start optimizing by changing the meaning of `customerId` or deduplicating orders if the requirements do not call for it.

## 7. Measuring Java Snippets Properly: Why Use JMH for Microbenchmarks?

A common manual measurement pattern is:

```java
long started = System.nanoTime();
for (int i = 0; i < 1000; i++) {
    OrderFilters.filterUsingSet(orders, blockedIds);
}
long elapsedNanos = System.nanoTime() - started;
```

This can be useful for a quick experiment, but it is **insufficient for publishing credible benchmark conclusions** because results are affected by warm-up, JIT compilation, dead-code elimination, garbage collection, execution order, CPU temperature, background load, and data preparation.

**Java Microbenchmark Harness (JMH)** is a dedicated tool for measuring small Java operations on the JVM. It provides warm-up, measurement iterations, forking, and result consumption to avoid several common traps. Use JMH to test **specific code-level hypotheses**; afterward, still verify impact on the actual API or workload.

### 7.1. JMH Example Comparing Both Approaches

The following is an illustrative Java 17 benchmark, requiring the project to configure the **JMH dependency** and corresponding runner plugin or setup. It is not a JUnit unit test and will not compile with the standard JDK alone without JMH libraries.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class OrderFilterBenchmark {
    @Param({"100", "10000"})
    public int orderCount;

    @Param({"10", "5000"})
    public int blockedCount;

    private List<OrderFilters.Order> orders;
    private List<String> blockedIds;

    @Setup(Level.Trial)
    public void prepareData() {
        List<OrderFilters.Order> generatedOrders = new ArrayList<>();
        for (int i = 0; i < orderCount; i++) {
            generatedOrders.add(
                    new OrderFilters.Order("o-" + i, "c-" + (i % 20000)));
        }
        orders = List.copyOf(generatedOrders);

        List<String> generatedBlocked = new ArrayList<>();
        for (int i = 0; i < blockedCount; i++) {
            generatedBlocked.add("c-" + (i * 2));
        }
        blockedIds = List.copyOf(generatedBlocked);
    }

    @Benchmark
    public List<OrderFilters.Order> listLookup() {
        return OrderFilters.filterUsingList(orders, blockedIds);
    }

    @Benchmark
    public List<OrderFilters.Order> setLookup() {
        return OrderFilters.filterUsingSet(orders, blockedIds);
    }
}
```

In JMH, a benchmark method's return value is consumed appropriately by the harness to reduce the risk of the JVM eliminating work whose result is unused. Both variants measure the same dataset prepared in `@Setup`, so fixture creation time is excluded from each iteration. However, **building the `HashSet` inside `filterUsingSet` is measured**, because that is the real cost of the per-request approach.

The `@Param` choices create different data combinations: small sets and large sets. This illustrates the methodology rather than a specific enterprise workload model. In a real project, also choose duplicate distributions, blocked-ID hit rates, string lengths, and data sizes based on authorized system observations.

### 7.2. What Must Be Recorded Alongside Results

A reproducible microbenchmark report must state:

- JDK version, key JVM flags, and garbage collector.
- CPU specs, OS, process resource allocations, and background load conditions.
- JMH version, mode, forks, warm-up, measurement iterations, and parameter choices.
- Data type and distribution, match rate, and whether data is built inside the measured phase.
- Measured values, units, variance, and appropriate uncertainty (not just one best number).
- Code commits/versions before and after the change.
- Functional tests proving both solutions preserve identical behavior.

JMH can also measure allocation activity via suitable profiling support, such as JMH's GC profiler when supported. Still, **bytes allocated in a microbenchmark do not automatically equal service-wide memory footprint**; observe heap/RSS and GC under real load.

### 7.3. Never Conclude Before Running

From complexity analysis, we **predict** the `HashSet` version may perform better when both \(n\) and \(m\) are large. We **must not report** "X times faster" or "saves Y MB" before running benchmarks and measuring resources. Those figures can also shift across JDK versions or data distributions.

Only with actual measurements and protected correctness should you decide to keep an optimization.

## 8. Microbenchmarks Do Not Replace Load Tests and End-to-End Observability

Suppose benchmarks show set filtering is faster on large datasets. In a real API call, other costs exist:

```mermaid
flowchart TD
    A[Incoming request] --> B[Read data & check permissions]
    B --> C[Query DB or external service]
    C --> D[Filter order list]
    D --> E[Serialize & return response]
    E --> F[Measure end-to-end latency]
    D --> G[JMH benchmark of filter step]
    C --> H[DB traces & query metrics]
```

If filtering represents only a small fraction of total latency, JMH speed does not translate into endpoint speed. If the set increases allocations and triggers more GC under high concurrency, local CPU gains can be wiped out or reversed.

Thus, a complete measurement plan has three layers:

1. **System diagnosis:** identify the endpoint, load level, and component causing slowness.
2. **Local change measurement:** use appropriate tests and benchmarks to test the hypothesis.
3. **Integration / representative load measurement:** confirm before/after latency, throughput, CPU, memory, GC, and error rates.

If JMH results look good yet endpoint p95 does not move, that does not necessarily mean JMH was wrong; it may mean the optimized code **was not a large enough bottleneck**.

## 9. Designing Fair Before-and-After Measurements

An uncontrolled comparison easily yields false conclusions. For instance, running version A while the system is idle and version B while the database is overloaded, then claiming B is slower, is baseless.

### 9.1. Keep Key Conditions Equivalent

| Factor | Must Control or Record |
| --- | --- |
| Workload | Same operation mix, arrival rate, and data size distribution |
| Dataset | Size, duplication rate, selectivity, and data version |
| Runtime | JDK, JVM args, thread pool and GC configuration |
| Infrastructure | CPU, RAM, container limits, database, and network |
| Measurement method | Same observation points, percentile calculation, window, and sample count |
| Warm-up | Ensure both sides reach appropriate operating state before steady-state measurement |
| Environment | Avoid background job interference; document noise if unavoidable |
| Correctness | Identical business results, data, and error rates |
| Concurrency | Same client/arrival-rate model; watch for saturation |

Run multiple iterations or independent trials and examine **variance**, rather than cherry-picking the fastest run. Looking only at averages misses tail latency; looking only at p99 with very few samples is equally misleading.

### 9.2. Understanding Warm-Up and Cold Start

On the JVM, code may run interpreted before JIT compiles and optimizes hot paths. Class loading, caches, connection pool creation, and dependency initialization also affect initial execution time.

Distinguish two goals:

- **Steady-state performance:** application has stabilized after warm-up; measured under representative load.
- **Startup/cold-path latency:** startup time, scale-from-zero, or first-request latency is itself a product requirement.

Never warm up first and claim fast startup; nor use a cold-start measurement to compare steady-state performance of two algorithms.

### 9.3. Measure Allocation and GC Alongside Latency

An optimization that reduces CPU time while increasing allocated objects can impact GC when handling many concurrent requests. In the order-filtering example, the set variant allocates a hash table. Under high load and tight heaps, watch:

- Allocation rate or bytes allocated per operation (when tooling supports it).
- Heap usage and RSS over time, especially under resource pressure.
- GC pause frequency and duration.
- Error rates, timeouts, and throughput at the same load.

Do not automatically reject the set approach just because it allocates more; the goal is to check whether that cost degrades **system behavior** beyond acceptable bounds.

## 10. Optimizations That Easily Go Wrong Without Measuring the Right Bottleneck

### 10.1. Premature Caching

Caching can reduce query time, yet complicates data freshness, invalidation, and memory usage. Know the repeat-access rate, miss cost, TTL, and consequences of stale data. For inventory or payment status, serving stale data can break business logic.

Before adding a cache, measure how much time the actual query takes and check whether indexing, batching, or query structure can be improved first.

### 10.2. Adding Threads or Parallelism

Parallelism can help suitable CPU-bound work with independent parts, yet it also adds overhead, CPU contention, allocation, and race condition risks. If the bottleneck is a saturated database connection pool, adding threads may only lengthen queues.

Measure CPU, parallelizability, thread pools, locks, dependency resources, and error rates before expanding concurrency.

### 10.3. Switching Data Structures by Theory Without Checking Inputs

`HashMap` or `HashSet` offers good expected lookup times, but carries hashing, table, and memory costs. For very small datasets or few lookups, `ArrayList` can be simpler and fast enough. For many lookups, a set can pay off. Measure typical sizes, peak sizes, and match rates.

### 10.4. Optimizing Java While SQL Causes N+1

A Java loop calling a repository per line item can trigger thousands of queries. Replacing `for` with streams does not reduce round trips to the database. Use traces and query metrics to spot N+1; if confirmed, consider batch queries or appropriate fetch strategies while checking data volume, pagination, transactions, and SQL parameter limits.

### 10.5. Dropping Validation or Error Handling to Be "Faster"

Skipping permission checks, trusting unvalidated data, or returning success before a transaction finishes can make metrics look better because **less required work is being done**. In comparisons, both versions must satisfy the **same contract** and error cases.

### 10.6. Optimizing Simply Because Code Looks "Heavy"

A method with many layers not on the hot path may not deserve priority. Conversely, a short snippet calling HTTP repeatedly can dominate latency. **Profilers and tracing**, not method length or syntax preferences, locate bottlenecks.

## 11. Rolling Out Optimizations to Production Without Losing Resilience

Good results in testing may not hold in production, where data differs, load fluctuates, and multiple versions run side by side.

Controlled release workflow:

1. **Preserve the baseline** of the running version, including business and error metrics.
2. **Protect behavior** with unit tests, integration tests, and affected invariants.
3. **Limit rollout** via canary, feature flag, or percentage rollout when supported.
4. **Compare equivalent cohorts** in traffic, data, and time; avoid claiming causality across mismatched load sets.
5. **Observe p95/p99 latency, throughput, CPU, memory, GC, and error rates** over a meaningful window.
6. **Define clear rollback conditions** if correctness, errors, or resource usage breach thresholds.
7. **Verify data and compatibility** if the optimization alters caches, result order, pagination logic, or protocols.
8. **Update decision documentation:** what was measured, why the solution was chosen, and which assumptions must be revisited.

A local improvement should only be considered successful when **end-to-end metrics and business contracts** match the stated targets.

### Watch Out for Observability Overhead and Sensitive Data

When adding metrics or tracing for diagnostics, do not put `customerId`, tokens, or full URLs containing sensitive data into high-cardinality metric labels. Use route templates, operation types, or stable error codes; keep correlation IDs in logs/traces under proper security policies. Instrumentation also has overhead, so choose appropriate sampling and detail levels.

## 12. An Optimization Decision Report Template

When reviewing a performance proposal, ask for evidence structured briefly like this:

```text
Problem:
  Order filtering endpoint is slow under large workloads (verified).

Contract that must not break:
  Preserve exact order set and ordering; do not alter ID matching rules.

Baseline:
  [Fill in real measurements only] p50/p95, throughput, CPU, heap, GC, error rate.
  Record JDK, environment, data volume, load, and measurement window.

Hypothesis:
  List.contains is called n times on a list of length m.

Localization evidence:
  Tracing/profiler confirms the filter step accounts for a major share of the hot path.

Approach:
  Build a HashSet once per request before filtering.

Correctness checks:
  Tests for ordering, duplicate IDs, case sensitivity, empty sets, invalid data.

Microbenchmark:
  [Real JMH numbers], multiple n and m sizes; measure allocation if needed.

Integration evaluation:
  [Real numbers] endpoint latency, CPU/memory/GC under the same workload.

Trade-offs:
  HashSet costs O(m) memory; may be slower for very small m.

Decision:
  Keep/revert optimization based on targets and real measurements.

Post-release monitoring:
  Metrics, rollback thresholds, and owner.
```

You do not need a long document for every minor tweak, but these facts prevent "successful optimizations" backed only by a screenshot of a faster benchmark.

## 13. Checklist for Evaluating a Performance Change

- [ ] Has the user-facing or operational resource issue been described concretely?
- [ ] Is there a baseline from the same execution path and comparable measurement conditions?
- [ ] Was the bottleneck identified via metrics, profiling, traces, or query metrics?
- [ ] Is there a causal hypothesis and a falsifiable prediction?
- [ ] Have CPU time, wall-clock latency, I/O wait, and GC been distinguished?
- [ ] Does benchmark data reflect realistic sizes, distributions, and match rates?
- [ ] For Java, have warm-up, JIT, forking, GC, and result consumption been handled?
- [ ] Do tests prove old and new behavior match across key cases?
- [ ] Were CPU, memory/allocation, and error rates measured if the change can affect them?
- [ ] Was end-to-end benefit confirmed rather than relying solely on a microbenchmark?
- [ ] Were noise, run count, and variance controlled?
- [ ] Have added complexity cost and rollback paths been considered?
- [ ] Is there a post-deployment monitoring plan to verify assumptions still hold?

A checked-off checklist **does not replace real data**. Its value lies in forcing the author to specify what evidence must be gathered and the limits of the conclusion.

## 14. Practice Exercises and Self-Assessment Questions

### Exercise 1 — Optimizing the Wrong Place

An API responds in 900 ms. A hypothetical trace shows roughly 760 ms waiting on an external service, 100 ms in the database, and 40 ms in Java logic. A developer proposes making the Java logic twice as fast.

Estimate the **ideal upper bound on improvement** from speeding up only the Java part, list additional metrics to measure, and propose where to diagnose next. Distinguish latency optimization from CPU cost optimization.

### Exercise 2 — Is HashSet Always Faster?

Two datasets: (A) 20 orders, 3 blocked customer IDs; (B) 50,000 orders, 10,000 blocked IDs. Both use the same filtering semantics as in the lesson. Predict CPU and memory trade-offs, choose sensible `@Param` values in JMH, and describe how to verify outside the microbenchmark.

### Exercise 3 — JMH Running "Too Fast"

A benchmark creates objects without using the result, runs a single loop on the author's machine, and announces "100x faster" without warm-up or forks.

Identify the sources of bias, propose how to design the benchmark to prevent dead-code elimination, and specify minimum required facts before accepting the conclusion.

### Exercise 4 — Cache Corrupting Data

Optimizing an inventory endpoint with a cache lowered p95, yet remaining stock counts occasionally turned wrong after concurrent purchases. Identify which quality attribute was broken, what consistency level needs clarification, and what concurrency tests and observability signals must be added.

### Exercise 5 — Low CPU Yet High Latency

A service shows 25% CPU, sharply rising p99, and growing request queues. Propose measurements to distinguish database bottlenecks, thread pools, locks, external I/O, or GC. Explain why adding more threads could make the system worse.

### Exercise 6 — Great Benchmark, No User-Visible Gain

JMH shows a function is much faster on large datasets, yet API end-to-end latency barely changes. Apply the model of the optimized time fraction, compare local time with I/O wait time, and recommend whether to keep an optimization that increases memory usage.

### Exercise 7 — Checking Behavioral Equivalence

Two order-filtering implementations return the same element count on one fixture, yet the new version silently lowercases customer IDs before filtering. Explain why asserting counts alone is insufficient, write the needed test cases, and describe the contract-change risks upon deployment.

Each answer should follow: **goal → baseline evidence → hypothesis → measurement → correctness verification → trade-offs → conclusion within evidence limits**.

## 15. Key Takeaways

- **Measure before optimizing:** start from real user or resource issues, not from code that merely looks slow.
- **Identify impactful code:** tracing, profiling, and metrics connect bottlenecks to the execution path needing improvement.
- **Choose the right yardsticks:** percentile latency, throughput, CPU, memory, allocation, GC, and error rates provide different perspectives.
- **Microbenchmarks are not end-to-end benchmarks:** JMH helps test hypotheses on small Java snippets; real benefit must still be measured under realistic workloads.
- **The JVM has measurement quirks:** JIT, warm-up, GC, workload, dead-code elimination, and environmental noise can distort results.
- **Theoretical complexity is a starting point:** `HashSet` can reduce average lookup work while increasing setup cost and memory; effectiveness depends on the data.
- **Correctness is a hard requirement:** filter results, monetary data, permissions, transactions, and error behavior must not change just for faster numbers.
- **Evaluate at the system level:** a faster function does not guarantee a faster endpoint; DB, network, serialization, and saturation costs may dominate.
- **Keep evidence-backed optimizations:** the final choice must weigh observed gains, added costs, maintainability, and rollback plans.

The core principle of code quality is **never sacrificing understandability and modifiability for an unproven "optimization"**. Use measurements to find what truly matters, use tests to preserve business commitments, and accept only technical complexity proportional to verified gains.
