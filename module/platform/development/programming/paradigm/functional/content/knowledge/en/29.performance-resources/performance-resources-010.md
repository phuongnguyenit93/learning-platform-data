# Evaluating Parallel Load Based on Data Size and Per-Element Cost

## Learning Objectives

In Java, changing `stream()` to `parallelStream()` or calling `parallel()` requires only a small syntax change. However, **more threads do not automatically make a program run faster**. If each element performs only a single addition, the cost of splitting work, scheduling, coordinating, and merging results can exceed the computation itself. If each element performs heavy, independent computation, parallel processing can bring significant benefits — provided the data is splittable, there is no contended shared state, and the system has enough available CPU resources.

A systematic evaluation requires observing two variables simultaneously:

- **Data size \(N\):** how many elements exist, segment sizes, and how the source can be split.
- **Per-element cost \(C\):** time and resources for one processing step; is the cost uniform across elements or heavily skewed?

Additionally, actual runtime depends on **available cores, resource contention, merge strategy, memory access, GC, encounter order, and concurrent load across the entire application**. In Functional Programming, it is especially important to distinguish **a pure transformation core over immutable data** from **execution costs of Streams, thread pools, and external systems**.

After this lesson, learners can:

- Explain when split and merge costs outweigh parallelization benefits.
- Reason using \(T_\text{seq}\), \(T_\text{par}\), total *work*, critical-path *span*, and sequential fractions.
- Estimate break-even thresholds based on \(N\), \(C\), effective parallelism, and overhead, without treating an approximate formula as a benchmark.
- Distinguish **CPU-bound**, **memory-bound**, and **I/O-bound** workloads, selecting appropriate execution models.
- Understand the role of `Spliterator`, source-splitting cost, `Collector`, and associative merge operations.
- Recognize the impact of **uneven per-element costs**, ordered operations, boxing, allocations, and GC.
- Design a **measurement matrix** varying both data size and per-element cost simultaneously.
- Use JMH for sound Java/JVM benchmarking, avoiding misinterpretations from `System.nanoTime()` or single runs.
- Verify correctness between sequential and parallel results before discussing speed.
- Decide between keeping sequential execution, using parallel execution, or choosing another task model based on real requirements.

> **Version note:** Main examples target **Java 17+**. The standalone Java program at the end is an **exploratory** tool, not a statistically rigorous benchmark. Formal microbenchmarks should use **JMH (Java Microbenchmark Harness)** in a controlled environment. Performance numbers in illustrative calculations are **hypothetical for reasoning**, not measurements from a specific JVM.

## 1. What Does Parallelization Optimize?

There are at least three distinct performance goals:

1. **Latency:** reducing completion time of **a single operation**.
2. **Throughput:** increasing requests or elements processed per **unit of time**.
3. **Resource efficiency:** using CPU, memory, and I/O appropriately within resource limits.

A `parallelStream` can shorten a single heavy CPU task, yet when hundreds of server requests simultaneously invoke `parallelStream`, overall throughput or tail latency (**p95/p99**) can worsen due to CPU, thread-pool, and memory-bandwidth contention.

### 1.1. Concurrency Is Not Parallelism

- **Concurrency:** tasks can make progress over overlapping time intervals.
- **Parallelism:** multiple pieces of work genuinely execute at the same instant across processing units.
- **Asynchrony:** the caller does not necessarily block waiting for completion at the call site.

`CompletableFuture` provides an asynchronous model; `parallelStream` requests parallel execution of pipeline stages. Neither turns I/O tasks into pure computation or guarantees faster execution.

### 1.2. Example: Same Data, Two Execution Modes

```java
long sequential = IntStream.range(0, n)
    .mapToLong(i -> compute(i))
    .sum();

long parallel = IntStream.range(0, n)
    .parallel()
    .mapToLong(i -> compute(i))
    .sum();
```

Here `compute` is just an illustrative name for a per-element processing function. If it is **pure**, mutates no external state, and aggregation obeys contracts, the two paths can be compared by value. Even so, **correctness does not prove performance**: measure across multiple `n` sizes and multiple `compute` cost levels.

### 1.3. First Evaluation Questions

Do not start by asking "how many CPU cores exist?". Ask:

- Are there enough elements to split?
- How much useful work does one element take?
- Is work independent across elements?
- Are splitting the source and merging results cheap?
- Does the output require encounter order?
- Are idle CPUs available when other tasks are also running?

These questions become axes in a **controlled measurement experiment**.

## 2. Two Primary Variables: Size \(N\) and Per-Element Cost \(C\)

With \(N\) elements each costing roughly \(C\) time units, total useful work can be modeled as:

\[
W \approx N \times C
\]

This is **total work**, not wall-clock runtime on a real machine. It excludes Stream overhead, cache misses, GC, core counts, and resource contention.

### 2.1. An Intuition Matrix

| Element Count \(N\) | Small Cost \(C\) | Large Cost \(C\) |
| --- | --- | --- |
| Few elements | Parallel usually loses due to overhead | May be worth trying, though small task count limits splitting |
| Many elements | May be bounded by memory bandwidth or split/merge cost | Typically the strongest candidate for benchmarking |

This is **guidance**, not a conclusion for every program. A single element with huge cost that **cannot be split** still runs on one worker. A large dataset purely reading contiguous memory can be faster sequentially due to locality.

### 2.2. Distinguish Useful Work from Per-Element Overhead

A trivial operation:

```java
.map(n -> n + 1)
```

may be only an addition, yet with `Stream<Integer>` there is added boxing/unboxing and API overhead.

A more expensive operation:

```java
.mapToLong(n -> expensivePureCalculation(n))
```

can spend hundreds or thousands of CPU operations. The ratio of **useful work to coordination overhead** is much higher, giving parallelism more room to help.

### 2.3. \(C\) Need Not Be Identical Across Elements

In JSON parsing, a short record parses quickly while a large one takes much longer. In image processing, varying dimensions yield varying costs. Thus using only `N` and **a single average \(C\)** sometimes underestimates issues.

When costs vary widely, measure **cost distribution**, not just the mean; Section 7 analyzes *load imbalance*.

## 3. Sequential and Parallel Cost Models

A rough model for sequential execution:

\[
T_\text{seq} \approx T_\text{init,seq} + N C
\]

For parallel execution, we can write:

\[
T_\text{par} \approx
T_\text{setup}
+
\frac{N C}{P_\text{eff}}
+
T_\text{merge}
+
T_\text{contention}
+
T_\text{memory}
\]

Where:

| Symbol | Meaning |
| --- | --- |
| `T_setup` | Cost of setup, task splitting, scheduling, and task management |
| `P_eff` | **Effective** parallelism, not necessarily equal to advertised core count |
| `T_merge` | Cost of merging intermediate states into the final result |
| `T_contention` | Contention for resources like locks, CPU, cache, or thread pool |
| `T_memory` | Memory access, allocation, and GC costs not modeled in `C` |

**Model note:** These components can overlap, so they cannot always be cleanly separated and summed from a profiler. The formula only helps form hypotheses, not act as an exact JVM timing predictor.

### 3.1. Why Is \(P_\text{eff}\) Smaller Than \(P\)?

Logical core count or pool parallelism does not guarantee proportional speedup. In practice:

- Tasks can have unequal costs.
- Some parts of the work must run sequentially.
- Threads can contend on caches/memory bandwidth.
- OS, container quotas, and sibling tasks share CPU.
- Overly tiny chunks add extra overhead.

Intuitively:

\[
P_\text{eff} = P \times E
\]

where \(E\) is an **assumed efficiency factor**, usually at most 1 in a simple ideal model. This is not a metric Java provides via an API; we generally **estimate it from measurements**.

### 3.2. Cheap Elements: Overhead Easily Dominates

Suppose total sequential computation takes `1 ms`, while parallel setup/split/merge alone takes `2 ms`. Even if computation ran infinitely fast, total parallel time could never drop below `2 ms` under that assumption.

Pure functions and immutable data keep **computation safe**, but do not make scheduling overhead vanish.

### 3.3. Expensive Elements: Overhead Is Amortized

If total useful work takes `1,000 ms` and splits cleanly across multiple CPUs, `2 ms` of overhead can be a tiny fraction. Still, verify merge time, heaviest single element, and actual CPU availability.

## 4. Computing a Break-Even Threshold with a Hypothetical Example

Assumed **for reasoning practice**, not real benchmark results:

- Per-element processing cost: \(C = 20\) microseconds, i.e., `0.02 ms`.
- Four workers with assumed `75%` overall efficiency, so \(P_\text{eff}=4\times0.75=3\).
- Fixed split/merge overhead: `1.8 ms`.
- Ignore other memory effects for a simple model.

Then:

\[
T_\text{seq}(N) \approx 0.02N\ \text{ms}
\]

\[
T_\text{par}(N) \approx 1.8+\frac{0.02N}{3}\ \text{ms}
\]

| \(N\) | Sequential, Hypothetical | Parallel, Hypothetical | Observation |
| ---: | ---: | ---: | --- |
| 50 | 1.00 ms | 2.13 ms | Parallel is slower |
| 100 | 2.00 ms | 2.47 ms | Overhead still large |
| 1,000 | 20.00 ms | 8.47 ms | Parallel wins per model |
| 10,000 | 200.00 ms | 68.47 ms | Overhead amortized |

Solving the break-even inequality:

\[
NC > T_\text{fixed} + \frac{NC}{P_\text{eff}}
\]

\[
N > \frac{T_\text{fixed}}{C\left(1-\frac{1}{P_\text{eff}}\right)}
\]

Substituting numbers:

\[
N > \frac{1.8}{0.02(1-\frac13)}=135
\]

Under this hypothetical model, size must be **greater than roughly 135 elements** before parallel time drops below sequential time.

### 4.1. Why Not Hard-Code Threshold 135 in Production?

Because `135` depends on **every assumption** about CPU, work, splitting, parallelism, JDK version, deployment environment, and load level. Moving from a laptop to a CPU-throttled container or changing element logic can shift the break-even point dramatically.

Measure **a range of sizes near the threshold** and adopt a conservative policy when differences are small or variance is high.

### 4.2. When One Element Costs 10x More

Changing only \(C\) from `0.02 ms` to `0.2 ms` while holding other assumptions constant cuts the formula's break-even threshold roughly **10-fold**. Still, real systems are rarely purely linear: costlier work may use more memory, allocate more objects, or wait on a shared resource.

## 5. Work, Span, and Speedup Limits

**Work \(W\)** is total computation required. **Span \(S\)** (*critical path*) is the longest chain of dependent work that cannot execute concurrently.

An ideal lower bound is:

\[
T_P \ge \max\left(\frac{W}{P}, S\right)
\]

If a task has 100 small independent pieces, span can be low. If 99 pieces must wait on the previous piece's result, span is large and extra cores help little.

### 5.1. Example with Dependencies

```text
A → B → C → D
```

B cannot run before A; C cannot run before B. Even with 16 cores, this chain remains a sequential critical path if each step truly needs the previous output.

In contrast:

```text
         A
         B
Source → C → Merge
         D
```

four pure, independent tasks A/B/C/D can run in parallel; merging still carries its own cost.

### 5.2. Amdahl's Bound

If the sequential fraction is `s` of a program and the rest parallelizes ideally across `P` workers, maximum speedup under Amdahl's model is:

\[
\text{Speedup}(P) \le
\frac{1}{s+\frac{1-s}{P}}
\]

For example, `s = 0.2` and `P = 8`:

\[
\text{Speedup}\le
\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx3.33
\]

Even with 8 workers, do not expect 8x speedup. And this is still an **idealized bound before adding overhead**.

### 5.3. Optimize What Actually Consumes Time

If most time is spent in a `Collector` merging a huge Map, parallelizing the mapper may improve little. If 90% of time goes to parsing CPU-bound records, optimizing that computation or splitting records has far greater impact.

**Profile before optimizing** to ensure you are reducing the dominant cost rather than changing syntax.

## 6. How Streams Split Data and the Role of Spliterator

Java Streams usually rely on **`Spliterator`** to traverse and potentially split a source into independent segments. Splittability depends on source type and declared characteristics.

### 6.1. Easily Splittable Data

```java
IntStream.range(0, 1_000_000)
    .parallel()
    .mapToLong(i -> work(i))
    .sum();
```

An integer range has a known size and can be split cleanly by index intervals. With arrays or `ArrayList`, index-based splitting is far smoother than sources needing sequential reads to discover subsequent elements.

### 6.2. Hard-to-Split or Sequentially Generated Data

Sources read from `BufferedReader.lines()`, stateful iterators, or `Stream.iterate(...)` can have **very different splitting costs** from arrays or ranges. Even with `parallel()`, real speedup may be poor if the source cannot feed work to workers fast enough.

Do not look only at `N` and `C`; account for **the cost of splitting segments**.

### 6.3. Spliterator Characteristics

Useful characteristics for reasoning:

| Characteristic | Suggested Meaning |
| --- | --- |
| `SIZED` | Remaining element count is known per contract |
| `SUBSIZED` | Split Spliterators also preserve sizing characteristics |
| `ORDERED` | Has encounter order |
| `DISTINCT` | Elements are distinct per equality rules |
| `SORTED` | Source has sorted order |
| `CONCURRENT` | Source supports certain concurrent modifications per contract |

These characteristics are **not speed promises**. Having `SIZED` does not make callbacks cheap; having `CONCURRENT` does not mean all underlying data is immutable or thread-safe for arbitrary operations.

### 6.4. Lazy Evaluation Makes Measurement Easy to Get Wrong

```java
IntStream pipeline = IntStream.range(0, n)
    .parallel()
    .map(i -> expensive(i));
```

Merely constructing the pipeline **does not execute** intermediate transformations. Measuring processing requires a **terminal operation** such as `sum()`, `toArray()`, or `collect()`.

Nor should you assume every terminal operation runs every mapper. For example, `count()` on a sized source can infer element count **without executing intermediate steps that do not change the count**. Hence benchmarking `map(expensive).count()` may fail to measure `expensive` at all.

## 7. Uneven Per-Element Cost: Load Imbalance

The \(N\times C\) model assumes each element has roughly equal cost. In reality, we might have:

```text
Record 1:  1 work unit
Record 2:  1 unit
Record 3:  1 unit
Record 4: 80 units
```

Splitting **element count** evenly into two groups does not necessarily balance **workload**.

### 7.1. Skewed Partition Case

```text
Worker A: [1, 1, 1] → 3 units
Worker B: [80]      → 80 units
```

Worker A finishes early and may sit idle while Worker B executes the heavy piece. Total time is bounded by **the heaviest branch**.

Even under perfect parallelism, total time cannot go below the cost of a single **indivisible element**.

### 7.2. Work Stealing Helps, Not Magically

Fork/Join often uses *work stealing* so idle workers take queued unstarted work from other workers. That helps when work splits into reasonably small tasks. However, it cannot split **a single element consuming the entire CPU** if the callback implementation lacks independent sub-parts.

### 7.3. Also Measure Dispersion of \(C_i\)

For each element \(i\) with cost \(C_i\):

\[
W = \sum_{i=1}^{N} C_i
\]

Ideal parallel execution is bounded by:

\[
T_P \ge \max\left(\frac{\sum_i C_i}{P}, \max_i C_i\right)
\]

This inequality assumes each element executes as one atomic block and ignores overhead. It shows **one huge element** can dominate total runtime even when total element count is large.

### 7.4. Designing Experiments with Cost Distributions

Beyond uniform loads, include at least two distributions:

- **Uniform:** elements have similar iteration counts.
- **Skewed:** most elements are light, a small fraction are very heavy.

When benchmarking, ensure sequential and parallel variants **process the exact same data and computation**. If shuffling the source to balance load, do so only when encounter order is not a business requirement or when a step restores output order per contract.

## 8. You Cannot Evaluate by Core Count Alone

Having 16 logical processors does not guarantee a pipeline gets 16 dedicated CPUs throughout its run.

Factors to verify:

- CPU quotas in containers or deployment environments.
- Hyper-threading and workload type.
- Other requests sharing pools and CPU.
- JVM warmup and GC activity.
- Source splittability.
- Memory-bandwidth bottlenecks.
- Parallelism actually used by the framework.

### 8.1. Common ForkJoinPool

Parallel Streams typically use the **ForkJoinPool common pool** in standard Java implementations. Calls may also involve the thread invoking the terminal operation. Do not infer "every parallel stream creates its own thread pool" or "concurrent stream calls do not affect each other".

```java
int processors =
    Runtime.getRuntime().availableProcessors();

int parallelism =
    ForkJoinPool.commonPool().getParallelism();
```

Both numbers describe the environment, yet **are insufficient to predict speedup**. The pool may be shared, effective parallelism lower, and merge steps still constrained.

### 8.2. Multiple Requests Running Parallel Streams Concurrently

Suppose each HTTP request runs a moderate computation, and the server receives hundreds of concurrent requests. If every request triggers parallel pipelines, CPU and pool resources can saturate.

A single task measured in an idle environment can look faster; under heavy load, **overall throughput and p95 latency** can drop. Therefore, measure at **realistic request concurrency**, not just an isolated microbenchmark.

### 8.3. Do Not Hard-Code Thread Counts from `availableProcessors`

`availableProcessors()` reflects what the JVM sees in its environment, which can vary by configuration and version. Tuning should rely on measurements under actual CPU limits and application load, rather than setting `P = availableProcessors()` and assuming guaranteed performance.

## 9. CPU-Bound, Memory-Bound, and I/O-Bound Loads

### 9.1. CPU-Bound

Work primarily exercises CPU operations: complex rule evaluation, in-memory decoding/transformation, statistical computation, or hashing.

Characteristics:

- Elements are independent with no shared locks.
- Data is splittable.
- Computation is heavy enough to outweigh overhead.
- CPU headroom exists.

These are typically strong candidates for **parallel computation**.

### 9.2. Memory-Bound

For example, a pipeline mostly reading millions of values and performing very little math:

```java
long total = Arrays.stream(numbers).sum();
```

Here, the CPU can stall waiting on data from memory. Adding workers increases cache/memory-bandwidth pressure, sometimes bringing no improvement or slowing down execution.

Measure **cache misses, memory bandwidth, allocations, and GC**, not merely operation counts.

### 9.3. I/O-Bound

For example, callbacks making HTTP/database calls:

```java
orders.parallelStream()
    .map(order -> remoteGateway.fetch(order.id()))
    .toList();
```

This is **not pure mapping** and carries risks:

- Blocking common-pool workers waiting on network.
- Exceeding connection pool limits or rate limits.
- Changing ordering, timing, and count of I/O calls.
- Breaking transaction boundaries or retry policies.
- Creating contention on external resources.

Never use `parallelStream` as the default for executing thousands of I/O requests. Use a **bounded concurrency mechanism**, timeouts, backpressure, and executor management tailored to external services.

### 9.4. Virtual Threads Do Not Speed Up CPU Work

Virtual threads arrived in **Java 21** (absent in the JDK 17 target of sample programs). They help high-concurrency blocking I/O under matching patterns, yet create no extra CPU cores and do not replace parallel splitting for CPU-bound work. Do not confuse **handling many concurrent connections** with **speeding up an algorithm on a dataset**.

## 10. Reductions, Collectors, and Pipeline Termination Costs

After processing individual elements, applications typically **merge** results.

A collector consists of:

```text
supplier    : ()      → A
accumulator : (A, T)  → void
combiner    : (A, A)  → A
finisher    : A        → R
```

During parallel collect, Stream can create separate accumulators, process each segment, and call the combiner to merge them.

### 10.1. Cheap Merges vs. Expensive Merges

A `(count, sum)` statistic only adds two number pairs:

```java
record Stats(long count, long sum) {
    Stats plus(Stats other) {
        return new Stats(
            count + other.count(),
            sum + other.sum()
        );
    }
}
```

Note: `+` on `long` follows Java overflow semantics. If business logic forbids overflow, bound inputs or change types/algorithms rather than treating this example as unbounded exact money math.

Conversely, merging two huge `Map`s with hundreds of thousands of keys, resolving duplicate keys, or assembling ordered lists can consume far more memory and CPU. Speeding up mapping then may not reduce total time.

### 10.2. Merging Must Obey Algebraic Laws Before Benchmarking Speed

Parallel reduction requires **identity** and **associativity** within meaningful domains. If output is ordered, the combiner must also preserve source order.

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Using subtraction or a combiner dropping the right-hand side yields results that change depending on how work was split. A wrong pipeline running fast is not a valid optimization.

### 10.3. `Collector.CONCURRENT` Does Not Mean More Efficient Parallelism

`Collector.Characteristics.CONCURRENT` indicates the accumulator supports concurrent updates to the same container under permitted conditions. It does not guarantee zero contention or speedup.

Sharing one `ConcurrentHashMap` can skip the merge phase on some workloads, yet creates update contention when many elements share keys. Choosing between `groupingBy` and `groupingByConcurrent` must rely on **ordering contracts, key distribution, and benchmarks**.

## 11. Encounter Order and Stateful Operations Can Limit Speedup

A Stream has **encounter order** when the source or pipeline defines element ordering. Several operations require extra coordination to preserve order in parallel pipelines:

- `sorted()`: typically requires global or partitioned sorting.
- `distinct()`: must identify duplicates and may manage state.
- `limit()` and `skip()` on ordered streams: must identify exact first elements or skipped prefix.
- `takeWhile()` on ordered streams: must find prefix by order.
- `forEachOrdered()`: preserves side-effect order yet limits free parallel execution.
- `findFirst()`: preserves "first element" semantics instead of picking any valid match.

### 11.1. `forEach` Differs from `forEachOrdered`

```java
List<Integer> values = List.of(1, 2, 3, 4);

values.parallelStream().forEach(System.out::println);
```

Printing is **I/O**, and output order may differ from `1,2,3,4`.

```java
values.parallelStream().forEachOrdered(System.out::println);
```

The second preserves encounter order of the action, yet is not a pure function and not a way to benchmark CPU work. Never compare two pipelines with different semantics and claim one is "better parallelized" just because print order differs.

### 11.2. `unordered()` Is Valid Only When Business Rules Allow

```java
long count = values.parallelStream()
    .unordered()
    .filter(this::matches)
    .count();
```

This snippet illustrates the idea: when counting elements matching a pure predicate, order typically does not change the result. Still, dropping the ordering constraint may or may not improve performance; measure it.

Never call `unordered()` on a transaction history and compare outputs as if ordering were required. Correctness outweighs optimization.

### 11.3. Short-Circuiting Makes Two Runs Do Unequal Amounts of Work

`anyMatch`, `findAny`, `findFirst`, and `limit` can stop early. When comparing sequential vs. parallel, how many elements actually get evaluated can differ. If the goal is measuring **per-element cost** of a transformation, choose a terminal operation forcing equal work (e.g., `sum` over consumed results).

## 12. Boxing, Allocation, and GC Can Overshadow Compute Cost

Compare:

```java
long sum1 = IntStream.range(0, n)
    .mapToLong(i -> i * 2L)
    .sum();

long sum2 = IntStream.range(0, n)
    .boxed()
    .map(i -> i * 2L)
    .mapToLong(Long::longValue)
    .sum();
```

The second pipeline boxes values through `Integer` and `Long`; boxing/unboxing, generic functions, and allocations can alter measurements, especially when per-element compute is cheap.

### 12.1. Immutable Data Does Not Automatically Free Programs from GC

Functional style can create many new values via `map`, `record`, or `List.copyOf`. The JVM has allocation, escape analysis, and GC optimizations, yet do not assume every object vanishes or carries zero cost.

A parallel computation allocating many temporary objects can increase **allocation rate**, GC pressure, and peak memory, hurting latency even if mapper CPU time drops.

### 12.2. Locality and Cache

Sequentially scanning an `int[]` typically enjoys good locality. A `List<Object>` holding references to scattered objects may touch many memory regions. Across multiple cores, cache misses and memory-bandwidth limits can keep speedup below expectations.

### 12.3. False Sharing and Shared State

Even when two threads write **two different variables**, if those variables sit on the same cache line, hardware may have to synchronize cache lines repeatedly. *False sharing* is one reason per-thread mutable accumulators sometimes perform poorly.

Do not start by manually adding padding or converting everything to atomics. Profile first, minimize shared mutable state, and use proper collectors/ownership designs.

## 13. Where Do Pure Functions and Immutable Data Help in Benchmarks?

A pure function:

```java
static long compute(long input) {
    return Long.rotateLeft(input * 31L, 13) ^ input;
}
```

depends only on `input`. Running `compute` on two distinct elements requires no state synchronization for the function itself. That makes evaluating transformation costs cleaner.

However, **pure does not mean "uses no memory"** or "threads never contend for resources". CPU caches, heap allocators, and the JVM scheduler remain shared.

### 13.1. Functional Core – Imperative Shell

A model:

```mermaid
flowchart TD
    A["Immutable snapshot input"] --> B["Measure / select execution strategy"]
    B --> C["Pure per-element map"]
    C --> D["Law-abiding reduce/collect"]
    D --> E["Typed output"]
    E --> F["I/O, storage, display in outer layer"]
```

The pure core makes **outputs easy to verify**. The outer layer handles scheduling, request load, databases, retries, and system communication.

### 13.2. Choosing Parallel Is a Policy, Not a Moral Property

```java
boolean useParallel = input.size() >= threshold;
```

This is merely an execution policy. When per-element cost varies widely, `input.size()` alone may be insufficient. Additional features like iteration counts, record sizes, byte sizes, or source characteristics may be needed.

Do not base policies on running a short benchmark per request: **measuring inside the hot path** can cost more than any benefit gained.

## 14. Experiment Design: The \(N\) and \(C\) Matrix

If you only benchmark `N=1_000_000`, `C=heavy`, you won't know when parallel becomes detrimental. Build a structured matrix.

### 14.1. Size Axis

Example:

```text
N ∈ {100, 1_000, 10_000, 100_000, 1_000_000}
```

Step exponentially to see trends, then **sample more densely near the crossover point** of the two curves. No need to fix these exact values if real workloads lie in another range.

### 14.2. Per-Element Cost Axis

Example pure kernel with iteration count:

```text
rounds ∈ {1, 10, 100, 1_000}
```

`rounds` is a **work-level control variable**, not a fixed number of microseconds. Actual time depends on compiler, CPU, cache, and JVM optimizations; measure real cost via benchmarks.

### 14.3. Distribution Axis

Add:

```text
distribution ∈ {uniform, skewed}
```

- Uniform: elements have similar loop counts.
- Skewed: a small fraction of elements are extremely heavy.

For varying datasets, compare total useful time **on identical inputs** between strategies; never run sequential on a light set and parallel on a heavy set.

### 14.4. Environment and Results Axis

Record at least:

| Group | Information |
| --- | --- |
| Runtime | JDK/vendor/version, JVM options, GC |
| Resources | Logical processors, container CPU quota, memory |
| Inputs | `N`, cost level, distribution, source `ArrayList`/array/range |
| Execution | Sequential/parallel, concurrent request level |
| Correctness | Checksum/`equals`, exceptions, invariants |
| Performance | Time, throughput, p50/p95 if applicable |
| Memory | Allocation rate, peak memory/GC if tools available |
| Reproducibility | Seed, fork count, warmup, measurement count |

A result saying "parallel is 2.7x faster" without experimental conditions has minimal value for architectural decisions.

## 15. Measuring Java Properly: Warmup, JIT, GC, and JMH

The JVM has a **JIT compiler**, runtime profiling, tiered compilation, inlining, garbage collection, and other optimizations. Hence the first iteration's timing can differ drastically from steady state.

### 15.1. Why One `System.nanoTime()` Call Is Insufficient

```java
long start = System.nanoTime();

long total = pipeline();

long elapsed = System.nanoTime() - start;
```

This yields one **observed interval**, easily distorted by:

- Class loading and first-time initialization.
- JIT compilation/warmup.
- Scheduling and background activity.
- GC or OS interference.
- Unrepresentative input size.
- JVM optimizing away unused computations.
- Variance across runs, if taking only one sample.

You can use it for **exploration and rough diagnostics**, not to finalize production optimization decisions.

### 15.2. JMH Suits Microbenchmarks

**Java Microbenchmark Harness (JMH)** is specialized for JVM code benchmarks, supporting warmups, measurement iterations, forks, and safeguards against common measurement traps. Good setup still requires the right workload; JMH cannot fix a benchmark measuring the wrong question.

### 15.3. Avoid Dead-Code Elimination

If a result goes unused, the JVM may optimize the work away. Example:

```java
// Unreliable benchmark if total result is ignored:
IntStream.range(0, n)
    .mapToLong(this::work)
    .sum();
```

In JMH, return the value from `@Benchmark` or use `Blackhole` per tool guidance so results stay observable. Nor should you add `System.out.println` inside benchmarks: I/O dominates timing and skews results.

### 15.4. Verify What Work Actually Ran

Never benchmark an expensive mapper with terminal `count()` on a `SIZED` source and conclude the mapper is fast, because counting may skip running the mapper. Use a terminal operation requiring transformed values and **verify checksums** between sequential and parallel paths beforehand.

### 15.5. Separate Correctness Checks from Speed Measurement

- **Correctness test:** compare results, reduce/Collector identity/associativity, empty/boundary inputs.
- **Benchmark:** measure cost of two **verified-correct** implementations on identical workloads.
- **Load test:** measure the system when multiple requests contend for CPU, memory, network, or databases.

Do not turn microbenchmarks into transaction verification, nor use a noisy network load test to isolate `map` overhead.

## 16. Illustrative JMH: Varying Size and Iteration Count

The example below can serve as a **dedicated benchmark class** after configuring JMH in a project. It will not run standalone with plain `javac` without JMH dependencies and runner setup.

```java
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class ParallelStreamCostBenchmark {

    @Param({"100", "10000", "100000"})
    public int size;

    @Param({"1", "200"})
    public int rounds;

    static long pureWork(int value, int rounds) {
        long x = value ^ 0x9E3779B97F4A7C15L;

        for (int i = 0; i < rounds; i++) {
            x ^= x << 13;
            x ^= x >>> 7;
            x ^= x << 17;
        }

        return x & 0xFFFFL;
    }

    @Benchmark
    public long sequential() {
        return IntStream.range(0, size)
            .mapToLong(i -> pureWork(i, rounds))
            .sum();
    }

    @Benchmark
    public long parallel() {
        return IntStream.range(0, size)
            .parallel()
            .mapToLong(i -> pureWork(i, rounds))
            .sum();
    }
}
```

### 16.1. What Do These Parameters Measure?

- `size` is **element count \(N\)**.
- `rounds` is **work-loop control variable per element**.
- Both methods call **the exact same pure computation**.
- `sum()` consumes values, avoiding measuring an unexecuted pipeline.
- JMH consumes the return value of `@Benchmark` per harness mechanics.
- Each pair of parameter values creates one test cell; the example has `3 × 2 = 6` cells per method.

**Do not treat `rounds=200` as "takes exactly 200 microseconds".** JIT and CPU can change per-iteration cost.

### 16.2. How to Read Results

Look at each `(size, rounds)` cell:

```text
T_seq(size, rounds)
T_par(size, rounds)

speedup = T_seq / T_par
```

- `speedup > 1`: parallel is faster on that metric.
- `speedup ≈ 1`: both are close; inspect variance and confidence intervals.
- `speedup < 1`: parallel is slower.

This is a ratio definition, **not measured results from the example**. Never invent a specific speedup without running measurements.

### 16.3. One Benchmark Describes Only One Kernel

`pureWork` uses `long` bit operations, minimal allocation, and no I/O. Results from it **do not automatically generalize** to:

- Object-allocating JSON parsers.
- Database queries.
- Collecting into large Maps.
- High-concurrency request loads.
- Data with skewed per-element costs.
- `sorted`/`distinct`/`findFirst` pipelines with different semantics.

Always cross-check benchmarks against **real workloads**.

### 16.4. JMH Does Not Replace Load Testing

JMH measures a JVM compute snippet under controlled settings. If an HTTP service cares about p95 latency, still run **end-to-end load tests** and watch CPU saturation, GC, and thread pools under concurrent requests.

## 17. Standalone Java 17 Program to Explore Break-Even Points

To let learners **observe trends firsthand** before setting up JMH, the program below runs on JDK 17+ with no external libraries. It runs two identical computation paths, compares results for correctness, warms up roughly, and prints **medians** over several `System.nanoTime()` runs.

> **Limitation:** This is an educational experiment, **not production benchmark evidence**. Printed numbers depend on the running machine, cores, JIT, scheduler, and GC. There is no fixed timing output. When numbers guide real optimization decisions, use JMH and load tests with fully recorded environmental conditions.

Save all code into `ParallelCostExploration.java`:

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.ForkJoinPool;
import java.util.stream.IntStream;

public class ParallelCostExploration {

    // Observation sink only, not business state.
    static volatile long sink;

    static long work(int value, int rounds) {
        long x = value ^ 0x9E3779B97F4A7C15L;

        for (int i = 0; i < rounds; i++) {
            x ^= x << 13;
            x ^= x >>> 7;
            x ^= x << 17;
        }

        // Each element returns [0, 65535], so sums
        // in the test suite below never overflow long.
        return x & 0xFFFFL;
    }

    static long aggregate(
        int size,
        int rounds,
        boolean parallel
    ) {
        IntStream source = IntStream.range(0, size);

        if (parallel) {
            source = source.parallel();
        }

        return source
            .mapToLong(i -> work(i, rounds))
            .sum();
    }

    static void assertEqual(int size, int rounds) {
        long sequential = aggregate(size, rounds, false);
        long parallel = aggregate(size, rounds, true);

        if (sequential != parallel) {
            throw new AssertionError(
                "Result mismatch: size=" + size
                + ", rounds=" + rounds
            );
        }

        sink = sequential;
    }

    // Demo uses raw median; does not replace JMH.
    static double medianMillis(
        int size,
        int rounds,
        boolean parallel
    ) {
        long[] samples = new long[7];

        for (int i = 0; i < samples.length; i++) {
            long start = System.nanoTime();

            long result = aggregate(
                size, rounds, parallel
            );

            samples[i] = System.nanoTime() - start;
            sink = result;
        }

        Arrays.sort(samples);
        return samples[samples.length / 2] / 1_000_000.0;
    }

    public static void main(String[] args) {
        System.out.println(
            "Logical processors: "
            + Runtime.getRuntime().availableProcessors()
        );

        System.out.println(
            "Common pool parallelism: "
            + ForkJoinPool.commonPool().getParallelism()
        );

        int[] sizes = {100, 10_000, 100_000};
        int[] costs = {1, 200};

        for (int rounds : costs) {
            for (int size : sizes) {
                assertEqual(size, rounds);

                // Rough warmup before measuring.
                for (int i = 0; i < 4; i++) {
                    sink = aggregate(size, rounds, false);
                    sink = aggregate(size, rounds, true);
                }

                double seq = medianMillis(
                    size, rounds, false
                );

                double par = medianMillis(
                    size, rounds, true
                );

                double speedup = par == 0.0
                    ? Double.NaN
                    : seq / par;

                System.out.printf(
                    Locale.ROOT,
                    "N=%d, rounds=%d, seq=%.3f ms, "
                    + "par=%.3f ms, speedup=%.2f%n",
                    size, rounds, seq, par, speedup
                );
            }
        }
    }
}
```

### 17.1. What Can Be Observed?

The program tests six `(size, rounds)` combinations. Learners can **fill in the table themselves** after running:

| `N` | `rounds` | `T_seq` | `T_par` | `T_seq/T_par` |
| ---: | ---: | ---: | ---: | ---: |
| 100 | 1 | Measure | Measure | Compute |
| 10,000 | 1 | Measure | Measure | Compute |
| 100,000 | 1 | Measure | Measure | Compute |
| 100 | 200 | Measure | Measure | Compute |
| 10,000 | 200 | Measure | Measure | Compute |
| 100,000 | 200 | Measure | Measure | Compute |

Results **do not always** follow "larger N means faster parallel": JVM optimization levels and memory limits can make curves irregular. If an anomaly appears, re-measure with JMH and document environmental conditions.

### 17.2. Why Use a Primitive Stream?

`IntStream.range` and `mapToLong` avoid most `Stream<Integer>` boxing, focusing the experiment on **mapper cost and parallel overhead**. A separate benchmark must assess boxing cost when real workloads use object streams.

### 17.3. Why Is `work` Pure?

`work(value, rounds)` uses only its two parameters and local variables; it reads no clock, random generator, or shared state. Each call's output is deterministic in Java bit arithmetic.

`sink` in the program is **an observation helper in the measurement harness**, never participating in `work`'s calculation. That separates the pure computation core from measurement effects.

### 17.4. Limitations of Manual Measurement

Taking the median of 7 runs with a few warmups **is not enough** to handle all bias from JIT, inlining, GC, isolated forks, interference, and timer resolution. The program also executes cells in a fixed order, allowing cross-cell warmup interference.

Never use a threshold inferred from this program to alter production logic without further verification.

## 18. Benchmark Results Must Accompany Correctness Verification

Suppose a parallel implementation returns wrong answers 4x faster: that is not success.

### 18.1. Compare Values on Identical Inputs

```java
List<Integer> input = List.of(2, 4, 6, 8);

long seq = input.stream()
    .mapToLong(Integer::longValue)
    .sum();

long par = input.parallelStream()
    .mapToLong(Integer::longValue)
    .sum();

if (seq != par || seq != 20L) {
    throw new AssertionError("Incorrect sum");
}
```

If the source is an ordered List and output is an ordered List, check **`equals` position-by-position**, not merely element counts.

### 18.2. Reductions Must Obey the Right Laws

```java
// Invalid for parallel reduction due to non-associative merge:
long wrong = Stream.of(10L, 3L, 2L)
    .parallel()
    .reduce(0L, (a, b) -> a - b);
```

There is no reason to expect subtraction with identity 0 to yield consistent results across arbitrary split trees. Use an operator with fitting laws (such as addition for sums) and define overflow behavior.

### 18.3. Do Not Mutate Shared Mutable State in Mappers

```java
List<Long> shared = new ArrayList<>();

// Avoid:
// IntStream.range(0, n).parallel()
//     .forEach(i -> shared.add(work(i, rounds)));
```

`ArrayList` is not thread-safe for concurrent updates. Use value-returning pipelines and proper terminal operations instead of having callbacks write into a shared container.

### 18.4. Test Multiple Split Trees

A Collector with a broken combiner can pass sequentially yet fail in parallel. Tests should **manually create separate accumulators and combine them across different tree shapes**, checking identity/associativity. Calling `stream.parallel()` once does not guarantee catching every combiner bug.

### 18.5. Do Not Benchmark Two Different Semantics

If one variant uses `findAny` and another uses `findFirst`, results are allowed to differ. If one uses `unordered()` and another preserves encounter order, do not directly claim one is "better" if business logic needs ordering.

First step of fair comparison: **confirm both implementations honor the exact same contract and required work**.

## 19. Whole-System Evaluation: Throughput, Latency, and Saturation

A microbenchmark for `map` does not tell you whether a web app performs better when 100 requests run concurrently.

### 19.1. Throughput and Latency Can Move in Opposite Directions

Hypothetical example:

- A sequential request takes 50 ms CPU on one core.
- Running parallel may cut single-request latency to 25 ms, yet uses multiple cores during that time.
- Under high concurrent requests, total CPU consumption may stay similar or rise due to overhead, preventing proportional throughput gains.

This is a qualitative model; real numbers depend on scheduling and workload. Never conclude "halving latency doubles throughput".

### 19.2. Tail Latency Matters

Beyond averages, measure:

- **p50:** median response time.
- **p95:** 95% of sampled responses complete within this time.
- **p99:** exposes slow tails critical to SLAs.
- **Error rate:** timeouts, overload, OOMs, or adapter failures.
- **Throughput:** requests/second at the specified load.

An optimization lowering `T_avg` while raising p99 due to GC or pool contention can **fail product goals**.

### 19.3. CPU Saturation and Backpressure

If CPU is already saturated, adding parallel work only increases contention. Cap concurrency, shed/throttle inputs, or optimize algorithms/data first.

If callbacks call I/O, watch thread pools, connection pools, and queues too, not just CPU%.

### 19.4. Measure Under Representative Load Levels

An experiment should cover at least:

```text
Single request / near-idle environment
Moderate load / representative concurrent requests
High load / near system limits
```

At each load level, measure both latency and throughput; the same parallel strategy can have different optimal points depending on concurrency.

## 20. Practical Process for Deciding Whether to Parallelize

A sound workflow for engineering teams:

1. **Define the goal:** lower single-job latency, raise throughput, save CPU, or meet an SLA?
2. **Write the output contract:** sum, ordered list, grouped map, error handling; specify exact results before optimizing.
3. **Classify the workload:** CPU-bound, memory-bound, or I/O-bound.
4. **Measure sequential baseline** with representative data and a warmed JVM.
5. **Measure \(N\), \(C\), and cost distribution:** element counts, median/tail costs, extreme records.
6. **Inspect source splitting:** range/array/list vs. hard-to-split iterator/stream.
7. **Verify state and combiners:** pure mappers, non-interfered data, identity/associativity, and ordered semantics.
8. **Build a benchmark matrix** over sizes and compute intensities; use JMH for microbenchmarks.
9. **Observe CPU/memory/GC** and test in environments matching production CPU quotas.
10. **Run load tests** at representative request concurrency.
11. **Inspect empirical break-even:** is the difference significant and stable?
12. **Decide and record measurements:** pick sequential, parallel, or another task model, documenting conditions and when to re-measure if workloads shift.

### 20.1. Quick Selection Table

| Situation | Evaluation Direction |
| --- | --- |
| Small `N`, trivial callback | Prefer sequential first |
| Large `N`, expensive independent CPU-bound callback | Benchmark parallel |
| Large `N` just summing a few primitives | Measure memory-bandwidth limits before expecting speedups |
| One massive element, rest cheap | Reconsider finer-grained work decomposition |
| Hard-to-split source | Measure `Spliterator` cost or batch data if sensible |
| Merging large Map with many duplicate keys | Profile combiner cost, contention, and key distribution |
| Must preserve encounter order across stateful ops | Measure coordination overhead; do not drop ordered semantics lightly |
| Callback calls DB/HTTP | Use bounded I/O concurrency, not parallel stream by default |
| Many requests competing for CPU | Measure throughput/p95 under real load; avoid single-request tuning |
| Unstable or mismatched outputs between paths | Fix correctness and state boundaries before measuring |

### 20.2. When Not to Optimize Yet?

If measurement differences lie within noise, new logic is more complex, or real workloads face no performance issue, **keeping the simpler, more maintainable solution** is usually better.

Do not build an overly complex dynamic parallel-switching threshold without solid data proving its value.

## 21. Common Misconceptions

1. **"`parallel()` definitely speeds things up because of more threads."** False: overhead, contention, and sequential fractions can make it slower.
2. **"Only size `N` determines whether to parallelize."** False: `C`, splitting, merging, source type, and load level matter too.
3. **"More compute per element always parallelizes well."** No: it can introduce heavy memory access, allocation, or shared state.
4. **"All elements cost the exact same amount of work."** No: real data often has skewed cost distributions.
5. **"Equal element counts mean equal load."** False when \(C_i\) varies.
6. **"8 cores means at least 8x faster."** False: Amdahl's law, span, overhead, and shared resources cap speedup.
7. **"No data races means guaranteed fast."** False: purity/immutability protects reasoning, not eliminating overhead.
8. **"`availableProcessors()` equals expected speedup."** False: that is an environment metric, not a benchmark.
9. **"Parallel Streams create a fresh thread pool per call."** Not a general contract; standard implementations use the common ForkJoinPool.
10. **"Large inputs always split efficiently via Spliterator."** False: source characteristics dictate splitting cost.
11. **"`map(expensive).count()` always measures `expensive`."** False: terminal `count` can optimize away running the mapper when applicable.
12. **"Benchmarking a pipeline without a terminal operation is valid."** False: intermediate Streams are lazy.
13. **"Running `System.nanoTime()` once suffices to pick an algorithm."** False: JVM warmup, JIT, GC, and noise weaken single-run conclusions.
14. **"JMH automatically turns dummy workloads into production-representative ones."** False: a good harness does not replace realistic data.
15. **"Speedup > 1 at one size means faster at all sizes."** False: break-even depends on `N` and `C`.
16. **"Matching checksums prove all Collector properties hold."** Insufficient: verify identity/associativity and boundary cases.
17. **"Parallel `double` addition always matches sequential bit-for-bit."** False: grouping changes rounding.
18. **"`CONCURRENT` on a Collector is always faster."** False: contention and accumulator thread-safety costs still apply.
19. **"`List.copyOf` or records eliminate all memory costs."** False: immutable data still incurs allocation and GC.
20. **"Encounter order can be ignored because sums are unordered."** Check the **specific pipeline's** contract rather than changing semantics arbitrarily.
21. **"`forEachOrdered` makes a pipeline a pure function."** False: it only enforces action execution order per encounter order.
22. **"`CompletableFuture` or virtual threads add CPU cores."** False: they are coordination/concurrency tools, not extra hardware.
23. **"Microbenchmark latency gains automatically boost web throughput."** Not guaranteed: concurrent requests share resources.
24. **"100% CPU saturation proves parallelism is working efficiently."** No: saturation can come from overhead, contention, or GC.
25. **"Results can be discarded during measurement to lighten the benchmark."** False: invites dead-code elimination and fails to measure real work.
26. **"Hard-code a laptop threshold across all servers."** False: environment and workload govern break-even points.
27. **"An unmeasured optimization is still good if code looks functional."** False: purity and performance are distinct properties requiring separate evaluation.
28. **"Performance tuning eliminates the need for integration/load tests."** False: transactions, I/O, and multi-request loads have separate bottlenecks.

## 22. Practice Exercises

**Exercise 1 — Two variables.** Explain why `N=100` with very high per-element cost can be worth trying in parallel, whereas `N=1,000,000` with cheap primitive addition can still be memory-bound.

**Exercise 2 — Cost model.** Given `N=1,000`, `C=0.02 ms`, `P_eff=3`, `T_fixed=1.8 ms`, calculate `T_seq`, `T_par`, and speedup per the illustrative model.

**Exercise 3 — Break-even threshold.** Solve `NC > T_fixed + NC/P_eff` with Exercise 2's values. How does the break-even point change if `C` increases 10x while other assumptions remain unchanged?

**Exercise 4 — Amdahl.** If 20% of work is strictly sequential, what is the ideal maximum speedup with 8 workers? Why isn't it 8?

**Exercise 5 — Work and span.** A job has 10 independent tasks of 10 ms each, followed by a 20 ms merge step after all finish. Estimate `W` and `S` for that simple graph. Why does ideal math not capture full runtime behavior?

**Exercise 6 — Skewed elements.** Data has costs `[1,1,1,80]`. How can splitting element count two-and-two cause load imbalance? Can work stealing completely fix a single 80-unit element?

**Exercise 7 — Terminal operation.** Why might `IntStream.range(0,n).map(expensive).count()` fail to measure `expensive`? Write a terminal operation that truly consumes mapper values.

**Exercise 8 — Source.** Compare splittability of `IntStream.range` vs. a sequential iterator. Why can identical `N` and `C` still yield different speedups?

**Exercise 9 — CPU or I/O.** Classify callbacks doing pure math, reading files/network, and copying huge arrays. For each, describe one risk when choosing `parallelStream`.

**Exercise 10 — Boxing.** Write two summing pipelines with `IntStream` and `Stream<Integer>`. List extra costs that can appear in the boxed version.

**Exercise 11 — Correctness check.** Before comparing speeds, write a test `sequential(input).equals(parallel(input))`. Which laws still need testing for a custom Collector?

**Exercise 12 — Associativity.** Does `(a,b)->a-b` fit parallel reduction? Illustrate with three numbers.

**Exercise 13 — Double.** With `(1e16,-1e16,1)`, why can two addition trees differ? What testing policy is needed when using `double`?

**Exercise 14 — Ordered.** How does `sorted().limit(100)` on an ordered source differ from `unordered().limit(100)`? Should they be benchmarked as equivalent semantics?

**Exercise 15 — Collector.** When `groupingBy` builds a Map with hundreds of thousands of keys and `groupingByConcurrent` handles many duplicate keys, which costs must be measured?

**Exercise 16 — JMH.** State the roles of `@Param`, `@Warmup`, `@Measurement`, `@Fork`, and `@Benchmark` return values in the JMH example.

**Exercise 17 — Reading results.** On the same workload, `T_seq=12 ms` and `T_par=8 ms`; what is the speedup? Why are multiple forks and representative load still needed?

**Exercise 18 — Load testing.** Explain why a parallel job that runs faster alone can still worsen p95 response times when a server handles many requests.

**Exercise 19 — Designing a matrix.** Propose at least three `N` values, three cost-per-item levels, and uniform/skewed distributions. List fields to record in results.

**Exercise 20 — Practical decision.** A quote-calculation service processes 20 line items per request, receives 500 requests/second, and has a low CPU quota. Would you prioritize benchmarking `parallelStream` per request, or optimizing the algorithm and measuring throughput under load? Explain using the cost model.

### Suggested Answers

- **Exercise 1:** Size governs how much work can be split, while per-element cost governs whether useful computation outweighs overhead; memory-bound workloads can saturate bandwidth even at huge `N`.
- **Exercise 2:** `T_seq=1,000×0.02=20 ms`; `T_par≈1.8+20/3=8.47 ms`; speedup `≈20/8.47≈2.36` under the assumptions.
- **Exercise 3:** `N>135` per model; raising `C` 10x lowers the theoretical threshold roughly 10x if all else truly remains constant.
- **Exercise 4:** `1/(0.2+0.8/8)=3.33`x ideally; sequential fractions and overhead cap gains.
- **Exercise 5:** Total work `10×10+20=120 ms`; span `10+20=30 ms` because the ten tasks can run concurrently before merging; ignores scheduling and contention.
- **Exercise 6:** One group gets element 80 while the other gets only light elements; work stealing helps when splittable tasks exist, yet cannot split one atomic 80-unit callback into independent pieces.
- **Exercise 7:** `count()` can read source size without invoking the mapper; use `mapToLong(...).sum()` and consume the result.
- **Exercise 8:** Ranges/arrays split cleanly by position; sequential iterators can bottleneck feeding elements and have poor `trySplit`.
- **Exercise 9:** Arithmetic: watch overhead/CPU saturation; I/O: blocking/rate limits, use bounded concurrency; array copies: memory bandwidth/cache misses.
- **Exercise 10:** Primitive uses `IntStream.range(...).mapToLong(...).sum()`; boxed adds `boxed()`, `map(...)`, and unboxing, potentially raising allocations.
- **Exercise 11:** Verify identity, associativity, empty-segment merging, non-interference, ordering if ordered, and independent supplier containers.
- **Exercise 12:** Unsuitable: `(10-3)-2=5` while `10-(3-2)=9`.
- **Exercise 13:** Floating-point rounding causes different grouping trees to diverge; set explicit tolerance and appropriate algorithms rather than assuming exact equality.
- **Exercise 14:** Dropping order can pick a different set of elements for `limit`, so never treat them as semantically equivalent when ordered top-100 is required.
- **Exercise 15:** Map merge cost, key count, hot-key skew, concurrent map contention, memory/GC, and encounter-order requirements.
- **Exercise 16:** `@Param` generates input matrix; warmup stabilizes JIT; measurement gathers samples; fork isolates JVMs; return values keep work observable to the harness.
- **Exercise 17:** Speedup `12/8=1.5`; variance, identical configurations, and load tests are still needed for stability/representativeness.
- **Exercise 18:** Concurrent requests contend for shared CPU/common pool/GC, raising queueing and contention even if a single isolated request improves latency.
- **Exercise 19:** E.g. `N={100,10_000,100_000}`, `rounds={1,50,500}`, uniform/skewed; record JDK version, CPU quota, correctness, timings, variance, memory, seeds, and pool settings.
- **Exercise 20:** With only 20 lines per request and low CPU quota, per-request parallel overhead can dominate. Prioritize CPU profiling, optimizing logic/boxing, and load-testing p95/throughput; try parallel only if data proves per-line compute is heavy and CPU headroom exists.

## Conclusion

**Evaluating parallel load must begin with both data size and per-element cost**, not merely CPU core counts or swapping `stream()` for `parallelStream()`. In the preliminary model, useful work grows as \(N\times C\), while parallelization adds splitting, scheduling, merging, and shared-resource costs. Thus there are always regimes where sequential wins, and regimes offering speedups when work is large enough, independent, and cleanly splittable.

**Pure functions** and **immutable values** decouple computation logic from shared state, making parallelization easier to verify. Yet they do not eliminate memory access, GC, load imbalance, Amdahl bounds, or ordering constraints. In particular, **a CPU-bound kernel**, **an I/O-bound callback**, and **a large Map merge** must be measured and architected differently.

Effective practice is **verifying correctness first**, constructing an `N × cost/item × distribution` matrix, measuring the JVM with proper tools like **JMH**, watching CPU/memory/GC, and checking **latency and throughput under realistic load**. Choosing sequential or parallel should rest on **result contracts and reproducible numbers**, not the expectation that more threads are always faster.
