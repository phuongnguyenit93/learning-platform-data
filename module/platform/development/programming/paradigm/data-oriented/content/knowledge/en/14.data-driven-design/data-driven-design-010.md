# Avoiding Premature Optimization Before Identifying Bottlenecks and Goals

A development team wants to speed up an order-reporting API. One person suggests replacing all objects with primitive arrays, another proposes rewriting in ECS, adding SIMD, or converting all data to Structure of Arrays (SoA). Those ideas may be useful, yet **there is no measurable goal yet and nobody knows which part actually slows the system down**. If 70% of request time is spent waiting on the database, doubling the speed of a summation loop rarely solves the main problem.

In **Data-Oriented Programming (DOP)**, being "data-centered" does not mean optimizing every byte from day one. We prioritize **clear data contracts, controlled mutable state, and processing separated from storage models**, then use real observations to decide where memory layout, locality, batching, ECS, or SIMD should be improved. Data-driven design starts by asking **what the data and workload actually require**, not which technology looks appealing.

This lesson belongs to the **Data-Driven Design** chapter of the `DATA_ORIENTED_PROGRAMMING` module. The goal is establishing a verifiable decision process: define success, establish a baseline, locate bottlenecks, form hypotheses, make controlled changes, re-measure, and keep or revert optimizations.

After this lesson, you will be able to:

1. Distinguish **premature optimization** from designing clean contracts and observability from the start.
2. Turn vague wishes like "faster" into **SLOs, throughput, latency, resource limits, and correctness constraints**.
3. Pick appropriate measurement tools: tracing, metrics, profiling, database plans, allocation profilers, and JMH.
4. Use Amdahl's law to estimate maximum total improvement from speeding up one section.
5. Run a controlled experiment comparing two lookup approaches in Java 17.
6. Decide on SoA, ECS, batching, SIMD, or algorithmic changes based on evidence rather than isolated intuition.

## 1. What Is "Premature Optimization" Really?

**Premature optimization** is making a change intended to boost performance **before adequately understanding targets, real load, or limiting causes**, risking costs and complexity that outweigh gains. It differs from sound upfront design.

Examples:

- **Essential design:** defining `quantity` as a positive integer, storing prices in VND, disallowing orders with non-existent SKUs; validating data at boundaries and guarding against overflow.
- **Extensible design:** separating the totaling function from database access so lookup strategies can be benchmarked and swapped without changing business rules.
- **Premature optimization:** writing native SIMD for a calculation loop before knowing the API spends 80% of its time calling external services.
- **Evidence-based optimization:** a profiler shows a linear product search runs millions of times inside a batch; test replacing it with a one-time lookup table and measure the entire pipeline.

The rule is not "never optimize," but **never optimize an unverified assumption**. Irreversible decisions or changes that complicate data require even stronger evidence.

### 1.1. Three Questions to Answer Before Changing Code

1. **Goal:** which metric needs to improve, by how much, under what conditions?
2. **Bottleneck:** what dominates time, resources, or cost under a representative workload?
3. **Trade-off:** if the optimization succeeds, how do correctness, memory, GC, complexity, concurrency safety, and maintainability change?

Missing any one of the three risks merely **shifting costs from one place to another**: the compute loop gets faster while preprocessing, serialization, or peak heap worsens; average requests speed up while p99 degrades.

### 1.2. Avoiding Premature Optimization Does Not Mean Accepting Bad Design

Some principles apply upfront even without a profiler: bounding batch sizes, avoiding per-row database queries when N+1 is obvious, protecting foreign keys, managing buffer lifecycles, and avoiding numeric types that corrupt currency. Those ensure **correctness, operability, and modifiability**, not tuning cache lines by guesswork.

In Data-Oriented Design, data structures should still reflect **known access patterns**. Yet distinguish "knowing enough to structure data flows cleanly" from "having proven an extreme layout is necessary." You can start with readable records or collections, then isolate a hot path into primitive arrays when evidence warrants it.

## 2. What Makes a Good Performance Goal?

"Run fast," "use little RAM," or "maximize optimization" is insufficient for making decisions. A useful target ties to **units of work**, load levels, data distributions, and **acceptance thresholds**.

Example reporting API:

| Target Component | Illustrative Definition |
| --- | --- |
| Functionality | Accurately compute total VND from valid order lines without dropping or duplicating orders. |
| Load | 500 requests/second; catalog of 5,000 SKUs; reports of 20,000 lines/request; realistic SKU distribution. |
| Latency | p95 `≤ 250 ms`, p99 `≤ 600 ms`, measured at the API boundary over a defined evaluation window. |
| Throughput | Sustain target load without error-rate spikes. |
| Resources | Stay within heap/CPU budgets, with headroom to absorb bursts. |
| Correctness | Identical totals, error fields, and lookup semantics between old and new versions. |
| Business impact | Reports arrive on time without slowing down other critical requests. |

These numbers **are hypothetical assumptions for learning how to set targets**, not real measurements or SLAs published by an external system.

### 2.1. Throughput, Latency, and Concurrency Are Not the Same

- **Throughput:** requests, records, or tasks completed per second; clearly define what "completed" means.
- **Latency:** end-to-end time for one request; usually track p50/p95/p99 percentiles, not just averages.
- **Concurrency:** number of tasks actively running or waiting simultaneously. Many requests waiting on I/O raise concurrency without necessarily raising throughput.
- **Resource utilization:** how heavily CPU, heap, GC, database connections, network bandwidth, or storage IOPS are used.
- **Cost per unit:** cost to process one valid business unit, e.g., money per million rows or CPU-ms/request.

By **Little's law** in a stable system at steady average state, `L = λW`, where `L` is average requests in the system, `λ` is average arrival/completion rate, and `W` is average time spent in the system. This is not an equation directly predicting p95/p99; applying it requires considering system boundaries, steady state, and corresponding load.

Near saturation, **queue wait times** can spike sharply. Optimizing a rarely called loop by 10% will not reduce p99 if a shared resource remains congested.

### 2.2. Choosing SLIs/SLOs and Guardrails

An **SLI** is an observed quantity, such as end-to-end latency of successful requests. An **SLO** is a target value for that SLI, such as at least 95% of requests under 250 ms over an evaluation window.

Optimizations need **guardrails** that must never break:

- Business results remain exact; distinguish `null` from `0`, check overflow, and verify references.
- Error rates, timeouts, and retries do not rise.
- p99 does not suffer severely when p50 improves.
- Peak heap, GC pauses, network bandwidth, and connection counts stay within limits.
- Traceability, auditing, and rollback capability remain intact.

Optimizing one metric while breaking the remaining constraints **is not system success**.

## 3. Finding Bottlenecks Across the Full Data Path

In a data application, time is not spent only in Java loops. A request may pass through queries, decoding, joins, computation, serialization, and transport.

```mermaid
flowchart LR
    A["Request / validation"] --> B["DB / service I/O"]
    B --> C["Decode and build snapshot"]
    C --> D["Join / lookup"]
    D --> E["Transform / compute core"]
    E --> F["Serialize / network"]
    F --> G["Response"]
    H["Queues, scheduler, locks, GC"] -. "can impact multiple stages" .-> D
```

The **bottleneck** is whatever currently limits the target under specific measurement conditions. It can shift as load, data, or design changes.

### 3.1. Illustrative Trace Example

Suppose a trace of **one single request** spans 310 ms:

| Observed Trace Component | Illustrative Time |
| --- | ---: |
| Queue wait before processing | 45 ms |
| Database query / wait | 205 ms |
| Decode and normalize | 15 ms |
| Join and sum | 25 ms |
| Serialize and send response | 20 ms |
| **Total of illustrative trace** | **310 ms** |

Never sum **per-component p95s** and call that the request p95: percentiles can come from **different requests**. The table analyzes **one trace**, guiding subsequent measurements over the overall distribution.

If join and summation take only 25/310 ms in this trace, halving that stage saves at most about 12.5 ms **for similar requests**, assuming other stages stay unchanged. Drawing conclusions about p95 requires measuring across many requests under representative load.

### 3.2. Never Confuse "High-CPU Section" with "Cause of Slow Requests"

A CPU profiler might show 70% of **on-CPU time** in serialization, while requests sit waiting hundreds of milliseconds on the database—which an on-CPU profiler does not count as CPU time. Conversely, I/O traces might look fine while requests wait on locks or GC.

Pick observability tools to match the question:

| Question | Suitable Observation Method | What It Cannot Answer Alone |
| --- | --- | --- |
| Where is the request slow? | Distributed tracing, stage timings, queue metrics | Which CPU instruction is the root cause. |
| Which function burns CPU? | Sampling CPU profiler, JFR, or suitable profiler | Blocked time or I/O waits if sampling on-CPU only. |
| Is time lost to objects/GC? | Allocation profiling, heap/JFR, GC logs | Exact cache miss rate. |
| Is the database congested? | Slow queries, execution plans, buffer/cache, wait events | Whether the JVM processes arrays efficiently. |
| Are cache/TLB misses an issue? | CPU/OS hardware performance counters | Automatically proves causality or output correctness. |
| Is a loop variant faster? | JMH microbenchmark | Whether end-to-end p95 targets are met. |

### 3.3. Real Load Can Shift the Bottleneck

- At low load, requests may be bound by single-query latency.
- At high load, connection pools, queues, GC, or bandwidth may saturate.
- With small catalogs, linear search may be fine; as products and lines grow, algorithmic complexity becomes the issue.
- With large batches, heap and locality may dominate; small batches are dominated by startup/call overhead.

There is no single immutable "application bottleneck" across all scales. **Document the workload whenever drawing conclusions.**

## 4. Amdahl's Law: Every Optimization Has a Gain Ceiling

Amdahl's law estimates the **maximum overall speedup** when improving only one part of a job:

\[
S_{\text{total}}=\frac{1}{(1-p)+p/s}
\]

Where:

- `p` is the **baseline time fraction** spent in the part to optimize (for a fixed workload model).
- `s` is the local speedup factor for that part, e.g., `s=4` means 4× faster.
- `S_total` is the modeled overall speedup.

**Example 1.** If the compute loop takes `p=0.20` and we speed it up `s=4`×:

\[
S_{\text{total}}=\frac{1}{0.8+0.2/4}
=\frac{1}{0.85}\approx 1.176.
\]

The overall task is only about **1.18×** faster—roughly a **15%** time reduction—even though the optimized section runs four times faster.

**Example 2.** If join/lookup takes `p=0.70` and becomes twice as fast:

\[
S_{\text{total}}=\frac{1}{0.3+0.7/2}
=\frac{1}{0.65}\approx 1.538.
\]

This case offers much bigger potential gain because it targets the dominant consumer of time.

| Baseline Time Share `p` | Local Speedup `s` | Modeled Overall Speedup |
| ---: | ---: | ---: |
| 10% | 2× | ≈ 1.05× |
| 20% | 4× | ≈ 1.18× |
| 50% | 2× | ≈ 1.33× |
| 70% | 2× | ≈ 1.54× |
| 90% | 10× | ≈ 5.26× |

### 4.1. Limits of Amdahl Estimates

This is a **model of total time for a fixed workload**; it does not directly predict p99, queue saturation, CPU frequency, GC, or distributed-system speed. If an optimization alters the workload, adds allocations, increases contention, or shifts the bottleneck to I/O, actual numbers can differ sharply.

Use Amdahl's law to **filter out low-ceiling ideas**, not as a replacement for benchmarks. If a section takes 1% of runtime, rewriting it in SIMD with high maintenance cost is rarely justified unless special resource budgets or real-time deadlines apply.

## 5. Designing Controlled Experiments

Once you have a baseline, turn observations into a **falsifiable hypothesis**.

**Vague hypothesis:** "Primitive arrays are definitely faster because of locality."

**Testable hypothesis:** "In a 100,000-line batch with a 10,000-SKU catalog where the report only looks up prices by `sku`, building a `sku → price` index before summing will reduce total computation time compared to scanning the entire catalog per line; even including index build cost, the variant still meets throughput targets on realistic workloads."

A clear experiment specifies:

1. **Independent variable:** change only lookup strategy, or only layout, or only read order.
2. **Dependent variables:** time, throughput, allocations, GC, cache/TLB, total cost.
3. **Controlled variables:** identical dataset, row counts, currency types, validation logic, and JVM.
4. **Correctness:** verify both methods produce identical results, errors, and state boundaries.
5. **Acceptance criteria:** improvement is large enough on end-to-end goals, outside measurement noise, without breaking guardrails.
6. **Falsification criteria:** gains vanish once setup/conversion costs are included, or outputs diverge due to bugs.

Never simultaneously switch `List<Order>` to SoA, replace an O(N²) algorithm with O(N), change thread count, and upgrade the JDK, then credit **SoA** for the entire speedup. Isolate variants or run proper multi-factor experiments.

## 6. Java 17 Case Study: Fix Lookup Strategy Before Writing SIMD

A reporting step receives a product catalog and order lines. Each `Line` has an `sku` key, quantity, and order ID. The requirement is computing **total VND** without modifying input data.

Two strategies:

- **Linear scan:** for each order line, scan `List<Product>` until finding the matching SKU.
- **Indexed lookup:** build `Map<String, Long>` once, then look up each line's SKU.

With `P` catalog products and `L` order lines, linear scanning performs up to **O(L×P)** SKU comparisons; building a hash map takes average **O(P)** and lookups take average **O(L)** under good hashing. Big-O alone does not prove which wins on small batches: building an index consumes memory, hashing, and setup effort.

### 6.1. Contracts and Work Boundaries

Before measuring, agree on:

- `sku` is a stable, **unique** product key in the catalog; ID strings are non-empty.
- `quantity` is a positive integer; `priceVnd` is a non-negative `long`.
- Never silently skip lines with missing SKUs: both algorithms must throw an error.
- Totals use `Math.multiplyExact` and `Math.addExact` to catch `long` overflow.
- Do not mutate catalog or order lines externally during snapshots; `Product` and `Line` are immutable records.
- Prices used are those selected for **the same business snapshot**; if a report requires historical prices, store transaction-time prices or price-table versions rather than silently looking up current prices.
- Data generation, validation, index building, and summation can be measured **separately**; end-to-end evaluations must sum all realistic stages.

### 6.2. Standalone Java 17 Code

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class OrdersTotalExperiment {
    record Product(String sku, long priceVnd) {}
    record Line(String orderId, String sku, int quantity) {}
    record Prepared(List<Product> products, List<Line> lines) {}

    static boolean validId(String value) {
        return value != null && !value.isBlank();
    }

    static Prepared prepare(List<Product> sourceProducts,
                            List<Line> sourceLines) {
        Objects.requireNonNull(sourceProducts, "products");
        Objects.requireNonNull(sourceLines, "lines");
        // Records and Strings are immutable; lists are snapshotted before processing.
        List<Product> products = List.copyOf(sourceProducts);
        List<Line> lines = List.copyOf(sourceLines);

        Set<String> seen = new HashSet<>();
        for (Product product : products) {
            if (!validId(product.sku()) || product.priceVnd() < 0) {
                throw new IllegalArgumentException("Invalid product");
            }
            if (!seen.add(product.sku())) {
                throw new IllegalArgumentException(
                    "Duplicate SKU: " + product.sku());
            }
        }
        for (Line line : lines) {
            if (!validId(line.orderId()) || !validId(line.sku()) ||
                line.quantity() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
        return new Prepared(products, lines);
    }

    static Map<String, Long> indexCatalog(List<Product> products) {
        Map<String, Long> index = new HashMap<>();
        for (Product product : products) {
            Long previous = index.putIfAbsent(
                product.sku(), product.priceVnd());
            if (previous != null) {
                throw new IllegalArgumentException(
                    "Duplicate SKU: " + product.sku());
            }
        }
        return Map.copyOf(index);
    }

    static long totalByScan(Prepared input) {
        long total = 0L;
        for (Line line : input.lines()) {
            Long price = null;
            for (Product product : input.products()) {
                if (product.sku().equals(line.sku())) {
                    price = product.priceVnd();
                    break; // Catalog already validated for unique SKUs.
                }
            }
            if (price == null) {
                throw new IllegalArgumentException(
                    "Non-existent SKU: " + line.sku());
            }
            total = Math.addExact(total,
                Math.multiplyExact((long) line.quantity(), price));
        }
        return total;
    }

    static long totalByIndex(Prepared input,
                             Map<String, Long> prices) {
        long total = 0L;
        for (Line line : input.lines()) {
            Long price = prices.get(line.sku());
            if (price == null) {
                throw new IllegalArgumentException(
                    "Non-existent SKU: " + line.sku());
            }
            total = Math.addExact(total,
                Math.multiplyExact((long) line.quantity(), price));
        }
        return total;
    }

    public static void main(String[] args) {
        Prepared input = prepare(
            List.of(
                new Product("BUT", 5_000L),
                new Product("SACH", 40_000L),
                new Product("VO", 12_000L)
            ),
            List.of(
                new Line("DH-01", "BUT", 2),
                new Line("DH-01", "SACH", 2),
                new Line("DH-02", "VO", 3)
            ));

        Map<String, Long> prices = indexCatalog(input.products());
        long scan = totalByScan(input);
        long indexed = totalByIndex(input, prices);

        // 2*5000 + 2*40000 + 3*12000 = 126000 VND.
        if (scan != 126_000L || scan != indexed) {
            throw new AssertionError("Calculations are not equivalent");
        }
        System.out.println(indexed); // 126000.
    }
}
```

### 6.3. What Was Actually Optimized?

Using a `Map` improves **lookup complexity** when `L` and `P` are large enough. It needs no SIMD, does not require turning every object into arrays, and does not necessarily optimize cache lines. On large datasets, a `HashMap` still incurs node/bucket allocations and random memory accesses; that is why **you must measure**, rather than assuming from Big-O that it wins for every `P`.

Note that `prepare` uses `List.copyOf`: it copies the container into a read-only snapshot without deep-copying potentially mutable element objects. In this example `Product`/`Line` are records holding `String` and primitives, making component data immutable; for JSON/third-party inputs, validate shapes before calling. This is also **not a database transaction**: if concurrent tasks update the price table mid-run, orchestration must select a consistent versioned snapshot.

For reports run repeatedly over the same catalog, the index can be built once and reused. If each request looks up just one SKU in a three-product catalog, building a `Map` can cost more than a single scan. **Measure index lifecycle** alongside real lookups.

## 7. Benchmarks Do Not Separate Contracts from Preparation Costs

A one-shot `System.nanoTime()` call on the JVM is unreliable: JIT warmup, GC, CPU frequency, warm/cold caches, and dead-code elimination can skew results. Use **JMH** to measure hot sections, yet never substitute microbenchmarks for end-to-end measurements.

### 7.1. JMH Harness for Both Lookup Strategies

The code below is a **separate benchmark**, meant to sit in the same package as `OrdersTotalExperiment` with a JMH dependency (not included in the JDK). It invokes the exact methods from the example above:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class CatalogLookupBench {
    @Param({"64", "2048"})
    public int productCount;

    @Param({"100", "2000"})
    public int lineCount;

    private OrdersTotalExperiment.Prepared input;
    private Map<String, Long> index;

    @Setup(Level.Trial)
    public void prepareData() {
        List<OrdersTotalExperiment.Product> products =
            new ArrayList<>(productCount);
        List<OrdersTotalExperiment.Line> lines =
            new ArrayList<>(lineCount);

        for (int i = 0; i < productCount; i++) {
            products.add(new OrdersTotalExperiment.Product(
                "SKU-" + i, 1_000L + i));
        }
        for (int i = 0; i < lineCount; i++) {
            lines.add(new OrdersTotalExperiment.Line(
                "DH-" + (i / 10), "SKU-" + (i % productCount), 1));
        }
        input = OrdersTotalExperiment.prepare(products, lines);
        index = OrdersTotalExperiment.indexCatalog(input.products());

        if (OrdersTotalExperiment.totalByScan(input) !=
            OrdersTotalExperiment.totalByIndex(input, index)) {
            throw new AssertionError("Baseline and variant differ");
        }
    }

    @Benchmark
    public long linearLookup() {
        return OrdersTotalExperiment.totalByScan(input);
    }

    @Benchmark
    public long indexedLookup() {
        return OrdersTotalExperiment.totalByIndex(input, index);
    }
}
```

Here:

- Identical `input` and identical `Math.*Exact` math; only price lookup changes.
- `productCount` and `lineCount` test several scales to observe the break-even point.
- `@Setup(Level.Trial)` builds the catalog and index outside `@Benchmark`; hence this measures **lookups given an existing index**, **not** total cost including rebuilding the index per request.
- JMH consumes the benchmark's return value; the check in `prepareData` preserves output equivalence.
- The SKU sequence here follows a uniform cyclic distribution. Production workloads may be heavily skewed (a few ultra-popular SKUs), so benchmark **representative distributions too** rather than extrapolating from synthetic uniform data.

### 7.2. Measure End-to-End Costs Too

Alongside the microbenchmark, measure the full flow:

```text
Baseline time:
  read data + normalize + scan catalog per line
  + compute total + emit response

Variant time:
  read data + normalize + build/update index as needed
  + indexed lookup + compute total + emit response
```

If the catalog updates constantly, **index maintenance and version consistency cost** belong to the workload. If the product table loads once per hour, index build cost amortizes across many reports. If every request brings a new catalog with only 10 lines, gains may vanish.

Also measure allocations/GC, peak heap, error rates, and API p95/p99 latency—not only loop milliseconds.

## 8. When Do Memory Layout and Locality Actually Become the Bottleneck?

After cutting obvious algorithmic and I/O overhead, you may find a large arithmetic scan genuinely dominates CPU and memory. That is when to evaluate **AoS/SoA, cache locality, prefetching, ECS, batching, and SIMD**.

### 8.1. AoS and SoA: Optimizing for Real Operations

Suppose a simulation tracks position and velocity:

```java
record Particle(float x, float y, float vx, float vy) {}

// Logical AoS in Java 17:
Particle[] objects = new Particle[1_000_000];

// SoA with primitive data in separate columns:
float[] x = new float[1_000_000];
float[] y = new float[1_000_000];
float[] vx = new float[1_000_000];
float[] vy = new float[1_000_000];

for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * 0.016f;
    y[i] += vy[i] * 0.016f;
}
```

In standard Java 17, `Particle[]` is an array of **references to `Particle` objects**, not an inline struct buffer. SoA lets loops read primitive columns contiguously and can boost locality. Yet claiming "faster" still depends on CPU/JDK, caches, operations, branches, conversion count, and allocation patterns.

If the simulation loop runs once before exporting back to objects, **SoA construction and conversion-back costs** can exceed savings. If it runs thousands of steps over the same data, gains amortize better.

### 8.2. ECS Is an Access-Organization Pattern, Not a Performance Certificate

In Entity Component System (ECS), a system iterates densely over entities owning `Position` and `Velocity`. Engines using archetypes/chunks can keep needed components close together.

Yet verify:

- Do entities change archetypes frequently, triggering component copies or index updates?
- Must systems randomly look up other entities' components by ID?
- Do two systems reading/writing shared data experience contention or scheduling stalls?
- What is the cost of creating/destroying entities and managing generational handles?
- Are per-entity component relationships preserved accurately after swap-remove or compaction?

Without knowing system access paths and observing evidence of memory stalls, **converting a whole application to ECS can merely add complexity**.

### 8.3. Batching and SIMD: Do Not Prescribe the Wrong Cure

**Batching** reduces I/O overhead, call counts, or coordination costs while normalizing data for contiguous processing. However, oversized batches can raise peak heap, latency, and publication delays.

**SIMD** can process more arithmetic elements per instruction group, yet helps only when the loop fits, data is well laid out, and **the real limit lies in compute/loop capacity**. If requests still wait on the database, vectorization helps little. If memory bandwidth is already saturated, vectorization may not boost throughput as hoped.

Never switch `long` VND money to `float` just to make SIMD easy: that breaks business precision. Sums, discounts, and rounding must preserve the exact same contract before and after changing computation strategy.

### 8.4. Matching Intervention Level to Cost and Reversibility

| Observed Finding | Hypothesis to Try First | What Not to Rush Into |
| --- | --- | --- |
| Many DB queries, N+1 signs | Batch fetch, selective joins/plans/DB indexes | Replacing all Java objects with SoA. |
| Repeated linear lookups | Build a `Map` index once, measure break-even | Writing SIMD for `String` comparisons. |
| Too many `Integer` wrappers | Keep primitives in hot sections | Rewriting the whole API to avoid collections. |
| Cache/TLB misses and pointer chasing dominate | Test primitive arrays, SoA, or chunks; re-measure | Converting every domain model to ECS. |
| Lock contention / false sharing | Shard data, cut shared mutation, try `LongAdder` if fitting | Adding manual padding without measuring. |
| Bandwidth saturated | Cut bytes/element, raise reuse, cut copies | Adding unlimited prefetching. |
| CPU arithmetic genuinely dominates | Test algorithm/loop tweaks, SIMD if fitting | Complicating unrelated distributed systems. |

## 9. Measuring Properly on the JVM and Real Systems

### 9.1. Different Tools Answer Different Questions

- **Metrics + tracing:** inspect request distributions, queues, I/O, errors, end-to-end latency, and meaningful spans.
- **JFR and GC logs:** spot allocations, safepoints, GC pauses, thread states, and runtime events depending on config.
- **CPU profiler:** find methods and stacks consuming CPU on a given workload.
- **Allocation/heap profiler:** inspect object counts, allocation paths, and retained memory.
- **Database execution plans:** inspect table scans/indexes/joins, actual vs. estimated rows, and wait events.
- **JMH:** measure small computations under controlled JVM conditions; do not use in place of load tests.
- **Hardware counters:** observe L1/L2/LLC, TLB, bandwidth, branches, and memory stalls **if CPU/OS supports them**, keeping in mind events and meanings are not fully portable.

Never call `cache-misses / instructions` a cache-miss rate per cache access: that is an instruction-normalized ratio, close to **MPKI** if multiplied by `1000`. A miss rate must use **matching event types and scopes** in numerator and denominator. A generic `cache-misses` counter does not default to L1D misses on every CPU.

### 9.2. Always Record Conditions When Measuring the JVM

```text
CPU / RAM / architecture / OS:
JDK version / JVM build / GC / heap flags:
Thread count, pool size, actual concurrency:
Dataset size and key distribution:
Data state (warm/cold cache, miss percentage):
Warmup, iterations, forks, or load-test schedule:
Timing methodology and work boundaries:
p50/p95/p99, throughput, error, and cost numbers:
Allocations, GC, CPU, and bandwidth:
Counters specifying exact event names, without guessing cache levels:
Before/after correctness tests:
```

A good measurement must be **reproducible** with identical data and builds. Never treat a single laptop run as a permanent conclusion for production servers.

### 9.3. Interpreting Noisy Results

Never adopt a variant just because it beat baseline by 1% in a single run. Run multiple trials/forks, record dispersion, and define the **smallest practically meaningful improvement**. Even statistically significant gains must be large enough to outweigh maintenance cost, bug risk, and resource budgets.

Moreover, **correlation does not automatically prove causation**: seeing cache misses drop alongside runtime is a strong clue, yet a change may simultaneously cut instructions or allocations. Attributing root cause requires additional controls or counter/profiler analysis.

## 10. DOP Design Defers Optimization Without Locking Evolution

Separating data from processing **lowers the cost of changing representations**, rather than forcing everything into arrays upfront.

### 10.1. Three Boundaries to Keep Explicit

1. **Inbound boundary:** receive JSON/DB/events, validate types, keys, missing values, units, and versions; produce snapshots or clear ownership regions.
2. **Processing core:** functions taking contracted data and returning outputs, minimizing I/O and shared mutation for easy testing/benchmarking.
3. **Outbound boundary:** serialize or publish outputs, enforce transactions/idempotency, error details, and observability.

```mermaid
flowchart LR
    A["Inputs / adapters"] --> B["Validate and snapshot"]
    B --> C["Pure-ish domain processing"]
    C --> D["Output / commit"]
    P["Profile / benchmark"] -. "measure bottleneck" .-> C
    O["Counters + traces"] -. "observe end-to-end" .-> A
    O -.-> D
```

"Pure-ish" here means **isolating infrastructure side effects** and keeping data ownership clear; inside a hot loop, an exclusively owned mutable buffer can avoid allocations. Not every DOP operation must copy entire arrays at every step.

### 10.2. Keep APIs Stable, Swap Internal Strategies

A simple contract might state: "Given a validated catalog and order lines, return total VND or an error." Strategies can evolve from `List` to `Map`, columnar tables, or a reusable index.

When callers depend only on **semantics**, implementations can be swapped without spreading optimization decisions across the codebase. This preserves a simple baseline for differential testing while testing new variants.

**Avoid overengineering:** do not build a complex abstract strategy framework just in case SIMD *might be needed someday*. Introduce seams or interfaces only at genuine business/technical boundaries where measuring or swapping pays off.

### 10.3. Controlled Snapshots and Mutations

Immutable or read-only snapshots allow repeatable measurements without concurrent threads mutating state. However, turning every edit into copying all `N` elements also costs O(N) time and allocations. For large batches, an **exclusively owned mutable buffer** inside one stage can be both clear and fast.

The real question is not "absolute mutability vs. immutability," but **who may mutate, when, and when new state becomes visible**. If multiple stages write to one array or mutate SoA columns independently, computation may run fast while producing wrong results.

## 11. Criteria to Stop, Keep, or Roll Back an Optimization

Before writing code, write a brief decision note:

| Criterion | Verification Question |
| --- | --- |
| Goal | Does it meet defined SLO/throughput/CPU budgets under representative load? |
| Correctness | Do all invariants, row counts, missing values, overflow, keys, and errors match the contract? |
| Performance | Does the improvement exceed measurement noise and meaningful thresholds? |
| Extra cost | Did heap, GC, I/O, cache pressure, or index build time increase? |
| Complexity | Is the code harder to read/debug/test or tied to specific JVM behavior? |
| Operability | Are dashboards, feature flags/configs, alerts, and a rollback path in place? |
| Durability | Must benchmarks rerun if workload, JDK, or hardware changes? |

If an optimization improves only microbenchmarks while degrading real p95, **roll back** or keep it behind a flag for further study. Never turn a local measurement into a permanent architectural commitment.

### 11.1. Sample Decision Note

```text
Goal: report API p95 <= 250 ms at 500 req/s.
Baseline: p95 340 ms; many traces show high DB wait time.
Hypothesis H1: eliminating N+1 queries cuts p95 more than tuning compute loops.
Experiment H1: batch fetch; identical data/rules, measure p95 and errors.
Hypothesis H2: if CPU lookup stays hot, use a reusable Map.
Guardrails: total VND and reference errors unchanged, heap/GC within budget.
Decision: prioritize H1; try H2 only if profiler confirms.
Rollback: keep baseline path and explicit toggle criteria.
```

These values are an **illustrative scenario only**, not claiming any real system achieved those numbers.

## 12. Common Pitfalls

| Pitfall | Consequence | How to Avoid |
| --- | --- | --- |
| Seeing slow code and rewriting everything to SoA | High rework and index-bug risk without fixing DB waits | Measure traces, CPU, and heap first; optimize hot paths. |
| Trusting Big-O alone to claim `Map` always wins | Ignores hashing/index-build cost and small sizes | Measure break-even points and reuse frequency. |
| Summing per-span p95s to get request p95 | Statistically invalid percentile aggregation | Inspect individual request traces and end-to-end percentiles. |
| Optimizing p50 while ignoring p99 and error rates | Tail latency/timeouts can worsen | Set p95/p99 and error-rate guardrails. |
| Comparing validated baseline against unvalidated variant | Unfair benchmark and data-corruption risk | Keep contracts intact and isolate validation costs by purpose. |
| Benchmarking with a single `nanoTime` run | Warmup/JIT/GC noise | Use JMH and repeated runs; run end-to-end tests separately. |
| Changing multiple variables at once | Cannot tell which change helped | Change one variable or run multi-factor designs. |
| Optimizing CPU loops when DB/I/O dominates | Request improves very little overall | Use Amdahl's law to check the gain ceiling. |
| Omitting AoS ↔ SoA conversion time | End-to-end can actually be slower | Measure allocations, copies, and peak heap. |
| "Just use ECS/SIMD and it's fast" | Ignores data access, scheduling, and bandwidth | Profile real workloads; measure on target CPU/JVM. |
| Summing money in `float` for easy vectorization | Can break business precision | Keep currency units and overflow checks. |
| Treating passing unit tests as performance proof | Throughput/latency under load remains unknown | Run load tests and benchmarks separately. |
| Treating low cache misses as automatic success | Algorithm may execute more instructions or data already fits cache | Measure wall time, MPKI/bandwidth/stalls appropriately. |
| Having no rollback path | Hard to recover if optimization causes incidents | Keep baselines/flags and output comparison checks. |

## 13. Pre-Optimization Decision Checklist

```text
Specific business problem and SLO/guardrails:
Representative workload: data, sizes, distributions, concurrency:
End-to-end baseline and hotspot evidence:
Primary limiter: I/O, query plan, CPU, cache, GC, lock, bandwidth:
Impactable time share and Amdahl gain ceiling:
Falsifiable hypothesis and metrics that would disprove it:
Target variable and factors held constant:
Contracts for values, IDs, ordering, nulls, currency, and overflow:
Number of runs to control measurement noise:
Inclusion of prep, copy, indexing, allocation, and GC costs:
Matching boundaries and denominators for metrics/counters:
Whether SoA/ECS/batch/SIMD truly fits the access path:
Equivalence of baseline and variant outputs:
Acceptable maintenance cost, complexity, and memory budget:
Criteria to keep, stop, roll back, and when to re-benchmark:
```

**Practice Exercise.** An inventory app generates end-of-day reports from **2 million transaction lines** and **30,000 SKUs**. Currently p95 is **1.8 seconds**, target is **under 1 second**, error rate cannot exceed **0.1%**, and peak load leaves only 512 MiB of heap headroom. These numbers are hypothetical exercise inputs.

1. List SLIs/SLOs, correctness guardrails, resource budgets, and fixed load conditions.
2. Propose a tracing diagram separating database wait, decoding, lookup, aggregation, serialization, and GC/queue time.
3. If a profiler shows 15% of time on a fixed workload goes to SKU lookup, use Amdahl's law to estimate maximum speedup if made 4× faster. Explain why this number does not directly predict p95.
4. Design two experiments: (a) catalog scan vs. `Map` including index build; (b) AoS vs. SoA for summing validated quantities. Keep identical values, ordering, and line sets in both.
5. Write tests for non-existent SKU, duplicate SKU, invalid `quantity = 0` per assumed contract, valid `priceVnd = 0`, and multiplication/addition overflow.
6. Outline a JMH plan for the lookup loop and a load test for the API, noting which measurement *cannot* prove the p95 target.
7. Propose an intervention priority order if database waits still exceed half of total latency. Explain when to stop, deploy, or roll back.

**Conclusion:** Avoiding premature optimization does not mean rejecting performance—it means **optimizing with clear goals and evidence**. A good DOP program keeps data contracts, ownership, and processing boundaries transparent so strategies can swap when needed. Start from **SLOs and workloads**, measure baselines, locate bottlenecks, estimate gain ceilings, run controlled experiments, verify correctness, and re-measure the full pipeline. Only when data reveals issues with memory layout, locality, ECS, batching, or SIMD should you spend added complexity on those techniques.
