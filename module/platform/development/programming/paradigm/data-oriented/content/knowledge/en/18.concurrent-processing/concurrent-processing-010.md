# Limits of Parallel Streams and the Cost of Splitting Work

## Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between **sequential streams**, **parallel streams**, **multithreading**, **asynchrony**, **batch processing**, and **SIMD**, and identify which ones actually utilize multiple CPU cores.
2. Understand how the Java Stream API uses **`Spliterator`**, recursive task splitting, **Fork/Join**, work stealing, and result combining.
3. Analyze the costs of **splitting, scheduling, coordination, merging, allocation, cache misses, memory bandwidth**, and load imbalance—without assuming `parallel()` is always faster.
4. Apply a **cost model** and Amdahl's Law to estimate speedup ceilings and find dataset/work thresholds large enough to justify parallelization.
5. Write Java pipelines with **pure transformations**, **valid reductions**, and **proper `Collector`s** while avoiding shared mutable state, side effects, ordering bugs, and floating-point drift.
6. Know when to choose `parallelStream()`, `ExecutorService`, a configured `ForkJoinPool`, or **batch/chunk processing**, and when I/O, backpressure, and transactions belong at another layer.
7. Separate **data semantics, immutability, ownership, and consistency** from execution strategy, and understand how work stealing, thread-local state, and structural changes cause bugs.
8. Design fair measurements using representative workloads, JMH/profilers, and metrics like **speedup, efficiency, throughput, p95/p99, allocation, GC, and memory bandwidth** before committing to parallel streams.

---

## 1. First Question: Which Bottleneck Does a Parallel Stream Solve?

Suppose you have one million lines of data and want to evaluate a function per line. It looks deceptively simple:

```java
long total = lines.parallelStream()
    .mapToLong(this::calculateCost)
    .sum();
```

If `calculateCost` is independent CPU math, distributing elements across workers can utilize multiple cores. Yet adding `parallel()` **never guarantees speedup**. It simultaneously introduces overhead:

- Splitting the input into work units.
- Creating and scheduling multiple tasks.
- Moving data across cores and caches.
- Merging partial results.
- Preserving encounter order when the contract requires it.
- Contending on memory bandwidth or shared resources.
- Interfering with other requests sharing the same execution pool.

If each element merely adds an integer, parallel management overhead can **dwarf the real work**. If most time goes to database calls, network I/O, or mutexes, adding CPU workers can make bottlenecks worse.

This lesson, **"Limits of Parallel Streams and the Cost of Splitting Work,"** belongs to the **Concurrent Processing** chapter of **DATA_ORIENTED_PROGRAMMING**. In that context:

- **Data-Oriented Programming (DOP)** expresses inputs, outputs, contracts, and transforms without hidden mutable state.
- **Data-Oriented Design (DOD)** addresses how data is partitioned, accessed, laid out in memory, and passed among workers.
- **Parallel streams** are one execution mechanism for running transforms across workers **when semantics and workloads justify it**.

The goal is not "as many threads as possible," but **measurable latency reduction or throughput gain while keeping correctness and resources within budget**.

### 1.1. Four Scenarios to Distinguish

| Scenario | Likely bottleneck | Preferred approach |
|---|---|---|
| One million vectors, heavy numeric math per vector | CPU-bound, independent | Chunked parallelism, good layout, potential SIMD |
| One million numbers, adding 1 to each | Memory bandwidth / loop overhead | Sequential scan, vectorization, fewer memory passes |
| 500 IDs to fetch from a database | Network/DB round-trips, connection limits | Batched queries, indices, projections, bounded I/O pool |
| Pipeline writing 20,000 orders | Transactions, ordering, side effects | Transaction/idempotency boundaries, queues/backpressure |

Element count alone reveals nothing about cost. **What each element does and which resource it stresses** determines whether and how to parallelize.

## 2. Distinguishing Concurrency, Parallelism, Async, Batching, and SIMD

### 2.1. Concurrency and Parallelism

- **Concurrency:** structuring multiple tasks with overlapping lifetimes, which may interleave on a single core.
- **Parallelism:** actually executing multiple operations simultaneously, typically across multiple CPU cores or compute units.
- **Asynchronous:** callers do not block waiting for completion; does not imply CPU math runs across multiple cores.
- **Batch processing:** grouping items to amortize per-item overhead or optimize memory/I/O access.
- **SIMD:** one vector instruction operating across multiple data lanes; distinct from running Java tasks across multiple threads.

```text
CPU multithreading:
  Core 0: [task A] [task C]
  Core 1: [task B] [task D]

SIMD inside one core:
  1 vector instruction: [lane0 lane1 lane2 lane3 ...]
```

A kernel can combine **SIMD inside each task** with multiple tasks running across cores. Both optimizations share **memory bandwidth, caches, and thermal/power limits**.

### 2.2. What Is a Java Parallel Stream?

The Java Stream API describes a pipeline of data operations such as `filter`, `map`, `reduce`, and `collect`. In **parallel** mode, the implementation can split data and execute pieces across multiple threads.

```java
// Sequential path.
long a = values.stream()
    .mapToLong(Long::longValue)
    .sum();

// Parallel path.
long b = values.parallelStream()
    .mapToLong(Long::longValue)
    .sum();
```

This **does not turn the pipeline into an async API**. Terminal operations like `sum()` normally **block until processing finishes** or throws. Nor does `parallel()` mean "spawn one thread per element."

A Stream **is not a reusable container**: once a terminal operation executes on a stream instance, that instance cannot be reused. Benchmarks must create a **fresh stream** from the valid source on every iteration.

### 2.3. JavaScript and TypeScript Have Different Models

In JavaScript, ordinary `array.map(...)` runs sequentially on the JS thread. `Promise.all` overlaps async I/O, yet **never runs pure CPU math across multiple cores**. True CPU parallelism requires platform workers, bringing copy/transfer/shared-memory and coordination costs.

This lesson uses **Java parallel streams** as its concrete API example; the same splitting, ownership, and measurement principles apply to batch workers in any language.

## 3. How Do Parallel Streams Operate?

Conceptual model:

```mermaid
flowchart TD
    A["Data source / Spliterator"] --> B["Split into segments"]
    B --> C1["Task 1"]
    B --> C2["Task 2"]
    B --> C3["Task 3"]
    B --> C4["Task ..."]
    C1 --> D["Local results"]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E["Combine / Collector combiner"]
    E --> F["Terminal result"]
```

This is a **logical model**, not a promise that the runtime spawns four tasks or dedicates one thread per task.

### 3.1. Spliterator: Can the Source Be Split Effectively?

A `Spliterator` handles two responsibilities:

1. Traversing elements within its owned range.
2. Attempting to split off part of its range into another `Spliterator` via `trySplit()`.

Indexed structures like arrays or `ArrayList` split easily into balanced chunks. Sequential sources like linked nodes, iterators, or I/O streams are hard to split cleanly or require **buffering/copying** to divide.

Key `Spliterator` characteristics:

| Characteristic | Relevance to parallelism |
|---|---|
| `SIZED` | Knows exact element count under specified conditions |
| `SUBSIZED` | Child `Spliterator`s from splits are also `SIZED` per API contract |
| `ORDERED` | Has a defined encounter order |
| `IMMUTABLE` | Source structure cannot change during traversal per contract |
| `CONCURRENT` | Designed to allow certain concurrent structural changes |
| `DISTINCT`, `SORTED` | Metadata enabling certain pipeline optimizations |

**Never assume `SIZED` or `SUBSIZED` guarantees speed:** intermediate operations, balance, and per-element cost still govern runtime. And `CONCURRENT` **never gives stream operations business-level transactional guarantees**.

### 3.2. Splitting a List in Practice

```java
import java.util.List;
import java.util.Spliterator;
import java.util.stream.StreamSupport;

public class SplitDemo {
    public static void main(String[] args) {
        List<Integer> values =
            List.of(10, 20, 30, 40, 50, 60, 70, 80);

        Spliterator<Integer> suffix = values.spliterator();
        Spliterator<Integer> prefix = suffix.trySplit();

        if (prefix != null) {
            List<Integer> left =
                StreamSupport.stream(prefix, false).toList();
            List<Integer> right =
                StreamSupport.stream(suffix, false).toList();

            System.out.println(left);
            System.out.println(right);
        }
    }
}
```

For an ordered list's `Spliterator`, the split-off piece is the **prefix** per the ordered `trySplit` contract. **Exact half sizes are not guaranteed across every implementation**; never write tests assuming a strict 4–4 split on arbitrary sources.

After `trySplit`, the original `Spliterator` retains only the **unsplit suffix**. Never treat both as still representing the entire list.

### 3.3. Fork/Join and Work Stealing

Standard parallel stream pipelines execute via Fork/Join, where idle workers **pull tasks from other workers' queues** (*work stealing*).

Benefits: when task durations vary, idle workers absorb remaining work, improving load balance.

Costs and risks:

- Task creation, splitting, scheduling, and completion overhead.
- Synchronization when workers steal work.
- Lost cache locality when tasks/data move across cores.
- Unpredictable execution order.
- Contention when unrelated tasks share the thread pool.

By default, parallel streams use the **common `ForkJoinPool`**, often alongside the calling thread. Never assume a fixed thread count or isolation from other workloads; execution depends on runtime, call context, and configuration.

## 4. Cost Model: Useful Work Is Not Total Cost

Let:

- \(N\): element count.
- \(c\): average useful compute time per element in a simple model.
- \(P\): workers able to make simultaneous progress.
- \(T_s\): data splitting and setup cost.
- \(T_q\): scheduling, queuing, work stealing, and coordination cost.
- \(T_m\): partial-result merging cost.
- \(T_x\): extra contention/cache/memory/GC overhead.

Approximate model:

\[
T_{\mathrm{seq}} \approx Nc.
\]

\[
T_{\mathrm{parallel}}
\approx T_s+T_q+\frac{Nc}{P_{\mathrm{eff}}}+T_m+T_x.
\]

Here \(P_{\mathrm{eff}}\le P\) reflects load balance, parallelizable fraction, and bottlenecks. This is a **mental model**, not an exact predictor across runtimes; terms overlap and shift with workloads.

**Break-even condition** under this approximation:

\[
Nc-\frac{Nc}{P_{\mathrm{eff}}}
> T_s+T_q+T_m+T_x.
\]

In plain words, **saved compute time must exceed parallelization overhead**.

### 4.1. Hypothetical Numerical Illustration (Not a Benchmark)

Suppose each element takes 50 ns of CPU work, fixed parallel overhead is ~1 ms, and effective parallelism is four workers:

| \(N\) | Hypothetical sequential | Hypothetical parallel | Observation |
|---:|---:|---:|---|
| 1,000 | 0.05 ms | 1.0125 ms | Overhead dominates |
| 10,000 | 0.5 ms | 1.125 ms | Parallel is slower |
| 100,000 | 5 ms | 2.25 ms | Potentially worthwhile |
| 1,000,000 | 50 ms | 13.5 ms | Clear ideal benefit |

These numbers **only illustrate the inequality**. Memory, GC, dataset structure, and real overhead **do not stay flat at 1 ms** as `N` scales; never cite this table as Java measurements on real hardware.

### 4.2. Granularity: Task Size

**Granularity** is how much work a single task performs.

- Tasks **too small**: excessive splitting/scheduling/merging overhead.
- Tasks **too large**: fewer tasks than cores, poor load balance, fewer work-stealing opportunities.
- Tasks **just right**: enough compute to amortize overhead while leaving enough segments for balance.

There is no magic "1024 elements" chunk size. At microseconds per element, 1024 items hold plenty of work. For a single addition per element, 1024 items are tiny.

### 4.3. Effective Workers Do Not Simply Equal Core Count

Logical processors reported by the runtime do not yield linear scaling:

- Hyper-threading/SMT shares execution units inside a physical core.
- CPU cores share L3 cache and memory controllers.
- Containers may enforce CPU quotas, cgroups, or OS limits.
- Other concurrent requests share the machine.
- DRAM bandwidth can saturate before all cores are busy.
- Operations may serialize on data dependencies, locks, or I/O.

Never call `parallel()` just because "the box has 32 CPUs" without testing under **realistic concurrent load**.

## 5. Amdahl's Law: Speedup Ceiling When Only Part Parallelizes

Suppose fraction `f` of sequential time speeds up across `P` workers while `1-f` remains strictly sequential:

\[
S(P)=\frac{1}{(1-f)+f/P}.
\]

For `f = 0.8` and `P = 8`:

\[
S(8)=\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx3.33.
\]

Even in an ideal model, you **cannot reach 8x speedup** because 20% stays sequential. In practice, task splitting, merging, and memory contention push speedup lower still.

### 5.1. Speedup and Efficiency

Two standard metrics:

\[
\operatorname{Speedup}(P)
=\frac{T_1}{T_P},
\qquad
\operatorname{Efficiency}(P)
=\frac{\operatorname{Speedup}(P)}{P}.
\]

At 3.33x speedup across 8 workers, efficiency is roughly \(0.416\), or **41.6%** by this definition.

That does not mean "41.6% CPU utilization." Efficiency measures **speedup per worker**, not percentage of busy CPU cycles.

### 5.2. Parallelism Cannot Rescue a Wasteful Algorithm

If a lookup needs 10 IDs yet calls `parallelStream()` to scan one million records, you still process 999,990 irrelevant items. **Fix the algorithm or index first** to read only needed data, then evaluate parallelizing mandatory work.

If you truly must sum **every** element, sequential and parallel both read the full dataset. Then array layout, SIMD, locality, and memory bandwidth can matter more than task count.

## 6. Which Stream Sources Split Well vs. Poorly?

| Source | Typical traits | Guidance |
|---|---|---|
| `int[]`, `long[]`, primitive ranges | Known size, contiguous access | Easy to split into ranges; avoids boxing |
| `ArrayList` | Indexed access, splittable `Spliterator` | Often a sensible baseline |
| `LinkedList` | Scattered nodes, pointer chasing | Splitting buffers/copies; poor locality |
| `HashSet` | Membership-based, unstable order | Splittable depending on backing buckets, different locality/order |
| `TreeSet` | Sorted tree nodes | Harder to split evenly than arrays |
| Bounded `Stream.iterate(...)` | Sequentially generated | Depends on generator/split behavior; never guess from syntax |
| `Files.lines(...)` | File I/O, decoding, OS resource | Must be closed; rarely a good blind CPU-parallel candidate |
| `BufferedReader.lines()` | Sequential I/O reader | Poor fit for genuine multi-core CPU scaling |
| DB/HTTP streams | Network, connections/transactions | Use batching, projections, and bounded I/O pools |

This table shows **general tendencies**, not guarantees across every library or JDK version. Inspect the **real source, size, `Spliterator` characteristics, and profiler data**.

### 6.1. Boxing Changes Costs Dramatically

`List<Integer>.parallelStream()` allocates/unboxes `Integer` objects. For numeric loops, prefer primitive streams:

```java
long total = java.util.stream.IntStream
    .range(0, values.length)
    .parallel()
    .mapToLong(i -> (long) values[i] * values[i])
    .sum();
```

`mapToLong` avoids boxing intermediate numbers. Still, `IntStream.range(0,N)` does not guarantee CPU SIMD, and `long` summation can overflow on huge inputs.

### 6.2. Stateful Stages Create Coordination Barriers

Operations such as `sorted()`, `distinct()`, `limit()`, `skip()`, and order-preserving steps force pipelines to buffer, sort, or coordinate across splits.

Example:

```java
List<String> result = names.parallelStream()
    .distinct()
    .sorted()
    .toList();
```

Elements may process across tasks, yet `distinct` and `sorted` are not independent per-element maps. Computing accurate outputs requires **deduplication, ordering, and merging**—which may be faster, slower, or more memory-hungry depending on data.

**Note:** `limit(100)` on an ordered stream must preserve **the exact first 100 elements** in encounter order, restricting splitting efficiency; never add `unordered()` just for "speed" when picking the true prefix is a domain requirement.

## 7. Pipeline Correctness: Independence, Statelessness, and Non-Interference

Java Streams behave reliably only when functions passed to stages are:

- **Stateless:** no hidden mutable state affecting evaluations across elements.
- **Non-interfering:** never mutating the stream's underlying source mid-traversal.
- **Side-effect free** whenever possible: deterministic mapping from input to output with zero external side effects.

This is where DOP's **explicit data and pure transforms** shine.

### 7.1. Wrong Example: Appending to a Shared `ArrayList`

```java
List<Integer> output = new ArrayList<>();

values.parallelStream()
    .map(v -> v * 2)
    .forEach(output::add); // UNSAFE: shared mutable ArrayList.
```

Multiple workers mutate `size` and internal storage concurrently without synchronization, causing **lost updates, corrupted state, exceptions, or undefined thread-safety violations**. Passing a few runs never proves safety.

### 7.2. Right Way: Use a Proper Terminal Collector

```java
List<Integer> output = values.parallelStream()
    .map(v -> v * 2)
    .toList();
```

`toList()` is a built-in terminal operation in modern Java. It collects results safely inside the Stream framework without exposing a shared mutable `ArrayList`.

**Do not assume the returned list deep-clones payloads:** if elements are mutable objects, external aliases can still mutate those objects.

### 7.3. Synchronized Collections Do Not Make Algorithms Good

Wrapping a list in synchronization:

```java
List<Integer> output =
    java.util.Collections.synchronizedList(new ArrayList<>());
```

may avoid low-level array corruption on `add`, yet forces all workers onto a single lock. **Insertion order also ceases to match encounter order** because workers finish unpredictably.

When order does not matter, use an appropriate collector. When order matters, state the contract clearly and use order-preserving mechanisms.

### 7.4. Never Mutate the Source During Traversal

```java
// Do NOT do this:
items.parallelStream()
    .filter(item -> shouldDelete(item))
    .forEach(items::remove);
```

This mutates the traversed collection mid-stream, triggering exceptions, skipped items, or unpredictable failures depending on the collection. Instead:

1. Collect IDs/elements to delete over a stable snapshot.
2. Finish the traversal.
3. Apply deletions under proper ownership/transactions.

This mirrors **mark-then-sweep** batching and deferred ECS structural commands.

## 8. Crucial Constraint: Reductions Need Valid Algebraic Combiners

Parallel streams split inputs, compute **local partials**, and merge via a **combiner**. If the combiner lacks the right algebraic properties, results vary with how tasks split or finish.

### 8.1. Rules for `reduce(identity, accumulator)`

Given operation \(\oplus\) and identity \(e\):

\[
e\oplus x=x,\qquad x\oplus e=x.
\]

It must be **associative**:

\[
(a\oplus b)\oplus c
=a\oplus(b\oplus c).
\]

Multi-argument `reduce`/`collect` also requires **compatibility** between accumulator and combiner per Stream API contracts.

64-bit modulo `long` addition in Java is associative, though if the domain forbids **overflow**, enforce explicit bounds/checks. Floating-point addition suffers **rounding error** and is not strictly associative.

### 8.2. Counterexample: Reducing with Subtraction

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

This is invalid if you expect split-independent outputs: subtraction is non-associative, and `0` is not a two-sided identity for subtraction. Different splits produce different answers from sequential loops.

### 8.3. Money Total Example with Explicit Numeric Domain

To avoid float errors in financial totals, store amounts as **integer cents** and specify **totals stay within `long` bounds**.

```java
import java.util.List;
import java.util.Objects;

public final class OrderTotals {
    public record OrderLine(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public OrderLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                unitPriceCents < 0 ||
                quantity < 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }
    }

    public static long lineTotal(OrderLine line) {
        return Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );
    }

    public static long sequentialTotal(List<OrderLine> lines) {
        Objects.requireNonNull(lines);
        return lines.stream()
            .mapToLong(OrderTotals::lineTotal)
            .reduce(0L, Math::addExact);
    }

    public static long parallelTotal(List<OrderLine> lines) {
        Objects.requireNonNull(lines);
        return lines.parallelStream()
            .mapToLong(OrderTotals::lineTotal)
            .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<OrderLine> lines = List.of(
            new OrderLine("SKU-A", 12_500, 2),
            new OrderLine("SKU-B", 7_500, 1),
            new OrderLine("SKU-C", 2_500, 2)
        );

        System.out.println(sequentialTotal(lines)); // 37500
        System.out.println(parallelTotal(lines));   // 37500
    }
}
```

**Why is this example sound?**

- `OrderLine` holds only per-line data; `String` is immutable and record invariants are validated at construction.
- Each line calculation is pure with zero shared writes.
- `Math.multiplyExact` and `Math.addExact` throw on `long` overflow instead of silently wrapping.
- All amounts are **non-negative**; if the **true total fits in `long`**, every non-negative partial sum fits in `long` too. Thus tree reduction never triggers spurious intermediate overflows on valid totals.
- Every output stems strictly from input lines with zero side effects.

**Limitation:** `List<OrderLine>` must remain **unmodified during stream execution**. If a caller passes an `ArrayList` and another thread mutates it mid-stream, immutable records cannot protect the collection structure. Copy a snapshot via `List.copyOf` at the boundary while no concurrent mutations occur.

If the domain allows **negative numbers, refunds, or reversals**, "no intermediate overflow whenever final sum fits" no longer holds. Design explicit bounds, overflow policies, and combiners rather than reusing that assumption.

### 8.4. Floating-Point Sums Can Vary

```java
double total = measurements.parallelStream()
    .mapToDouble(Measurement::value)
    .sum();
```

Floating-point summation may run as a **reduction tree** instead of left-to-right linear order, altering the least-significant bits relative to sequential loops. `DoubleStream.sum()` does not promise one fixed accumulation algorithm across implementations.

When **bitwise determinism** is required for replay, audits, or scientific validation, define:

- Controlled reduction order.
- Numeric types and precision.
- Policies for `NaN`, `Infinity`, and signed zero.
- Whether FMA or compiler arithmetic reassociation alters rounding.
- Explicit tolerances vs. strict bitwise equality requirements.

Never assume "pure map lambdas" guarantee bitwise-identical reductions.

## 9. Collectors: Local Containers and Merging

A `Collector` accumulates multiple values into an aggregate result. The contract hinges on a **valid combiner** and thread-local/task-local containers—never pass one shared mutable object hoping Streams synchronize it automatically.

### 9.1. Example Computing Count and Total

You can place these members **inside `OrderTotals`** from Section 8:

```java
public record Summary(long lineCount, long totalCents) {}

private static final class Acc {
    long lineCount;
    long totalCents;

    void add(OrderLine line) {
        lineCount = Math.addExact(lineCount, 1L);
        totalCents = Math.addExact(
            totalCents,
            OrderTotals.lineTotal(line)
        );
    }

    void combine(Acc other) {
        lineCount = Math.addExact(lineCount, other.lineCount);
        totalCents = Math.addExact(
            totalCents,
            other.totalCents
        );
    }
}

public static Summary summarizeParallel(
    List<OrderLine> lines
) {
    Acc accumulator = lines.parallelStream().collect(
        Acc::new,
        Acc::add,
        Acc::combine
    );

    return new Summary(
        accumulator.lineCount,
        accumulator.totalCents
    );
}
```

`collect` manages accumulators and combiners per Stream contracts; we **do not allocate one global singleton `Acc`** mutated by everyone. The mutable accumulator converts into an immutable `Summary` record before leaving the API.

**Do not overgeneralize** to "each thread gets exactly one accumulator": the framework may create multiple containers per task/partition. What matters is that **containers and combiners satisfy the contract**.

### 9.2. A Common Collector Bug

```java
// Counterexample: never use in production.
List<String> shared = new ArrayList<>();

var result = values.parallelStream().collect(
    () -> shared,      // Every task gets the SAME container!
    List::add,
    List::addAll
);
```

The supplier must return a fresh container per contract; returning the same `shared` instance violates container isolation, causes races, and can merge a list into itself. **Never "optimize allocations" by sharing an unsynchronized mutable accumulator.**

### 9.3. When Are Concurrent Collectors Appropriate?

Specialized collectors marked `CONCURRENT` coordinate multi-task accumulation into a shared concurrent container under explicit contracts, trading off **contention and ordering**.

For example, `Collectors.groupingByConcurrent(...)` suits huge group-by workloads where encounter order does not matter like ordered collectors. Still, it is not automatically faster than `groupingBy`: key skew, group count, contention, and combine cost determine the winner.

If nearly all items share **a single key**, workers contend on the same bucket/accumulator and parallelism brings little gain.

## 10. Output Order: Encounter Order Differs from Execution Order

Sources like `List` have a defined encounter order. In parallel streams, **task execution order** often differs from source order.

### 10.1. `forEach` vs. `forEachOrdered`

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

// Print order is not guaranteed to match encounter order.
values.parallelStream().forEach(System.out::println);

// Enforces action execution in encounter order.
values.parallelStream().forEachOrdered(System.out::println);
```

`forEachOrdered` requires **synchronization/buffering** to preserve encounter order. When the action is tiny I/O, parallelizing may add pure overhead.

If you need **ordered outputs** from pure per-element transforms, prefer `map(...).toList()` over ordered sources rather than pushing into a shared `ArrayList` via `forEach`.

### 10.2. `findFirst` vs. `findAny`

`findFirst` preserves "first matching element in encounter order." `findAny` may return **any** matching element, allowing looser optimization when order is irrelevant.

If domain rules demand "highest-priority matching rule first," **never replace `findFirst` with `findAny` for speed**.

### 10.3. Use `unordered()` Only When Domain Semantics Allow It

`unordered()` hints that the pipeline need not preserve encounter order where applicable. It does not mean "randomly shuffle elements," nor does it guarantee speedup.

Never apply it to:

- Chronological event streams.
- Ordered state-mutating commands.
- Top-k requiring deterministic tie-breaking.
- Selecting the first error in a batch.
- Order-sensitive accounting entries.

### 10.4. Side Effects Break Optimization Reasoning

Never put mandatory logic inside `peek` for logging or DB writes, because pipelines can elide or reorder stages based on the terminal operation, skipping side effects developers expected to run.

**Safer design:** let the stream compute a **pure list of decisions/commands**, then let an application layer execute side effects in order with proper transactions and idempotency.

## 11. Parallel Streams Do Not Replace Transactions or Ownership

Tasks in stateful systems can be **independent on reads** yet **conflicting on writes**.

Inventory example:

```text
Order A: deduct 3 units of SKU-1
Order B: deduct 2 units of SKU-1

Both read stock = 4.

If both compute new stock and write independently:
  A writes 1
  B writes 2

5 units were deducted from stock 4, yet the database
retains a wrong value due to lost update.
```

Running `orders.parallelStream().forEach(order -> updateStock(order))` **does not solve** atomicity, isolation, retries, or idempotency—it simply triggers the race more often.

### 11.1. Recommended Pattern: Read, Compute, Commit

```mermaid
flowchart TD
    A["Immutable input snapshot"] --> B["Validate contract"]
    B --> C["Pure computation per partition"]
    C --> D["Merge decisions/results"]
    D --> E["Validate invariants and version"]
    E --> F["Commit via transaction/owner"]
    F --> G["Publish events/output"]
```

Step 3 parallelizes cleanly when computations are independent. Steps 5–6 require **transactions**, versioning/CAS, or a single commit owner. Never label an entire pipeline "thread-safe" just because its `map` stage is pure.

### 11.2. Data Snapshots Must Remain Stable

`Collections.unmodifiableList(original)` returns only an **unmodifiable view**; it does not stop another thread from mutating `original`. Take an actual snapshot:

```java
List<OrderTotals.OrderLine> snapshot =
    List.copyOf(input);
```

For immutable records holding primitives and `String`s, this snapshots membership safely **provided copying completes without concurrent mutation**. If records wrap mutable arrays or objects, copying the outer list does not freeze nested payloads.

### 11.3. Never Share Mutable Buffers Carelessly

Multiple tasks writing non-overlapping slices of one array **can be valid** when:

- Every element has a single writer during the phase.
- Readers do not demand an unmodified old snapshot while writes occur.
- No aliases overlap unfinished elements.
- Proper **happens-before/synchronization** occurs before outputs are read.
- No external side effects escape from uncommitted slices.

This can outperform Collectors for huge dense arrays, yet demands strict ownership discipline; the Stream API itself does not make arbitrary mutation safe.

## 12. Memory Bandwidth: More Cores Do Not Double DRAM

Array scans often have **low arithmetic intensity**: very few operations per byte read or written.

Adding two `float64` arrays into a third:

```text
Per element:
  read  a[i]: 8 bytes
  read  b[i]: 8 bytes
  write c[i]: 8 bytes

At least ~24 bytes of useful payload per addition,
excluding write-allocate, cache-line effects, and metadata.
```

If a few workers already saturate RAM bandwidth, adding more workers:

- Yields zero throughput gain.
- Increases memory stalls and cache contention.
- Degrades p99 latency for co-located workloads.
- Increases power, thermal throttling, and frequency drops.

Here, **contiguous layouts, SoA, projections, and fewer memory passes** beat spawning more threads.

### 12.1. Data-Oriented Design: Optimize Bytes Before Workers

If a record has 30 fields and the calculation needs only 2, scanning an object graph full of cold fields costs far more in memory reads than math.

Before reaching for `parallelStream()`:

1. Project only needed fields from storage/database.
2. Convert to a compact representation when conversion costs amortize.
3. Scan linearly to exploit cache and prefetching.
4. Fuse compatible passes to reduce memory round-trips.
5. Measure whether the job is compute-bound or memory-bound.
6. Parallelize only after identifying the bottleneck.

For millions of numeric values, primitive arrays or typed buffers eliminate most object/boxing overhead.

### 12.2. False Sharing

Two workers writing **different variables** on the same cache line generate coherence traffic called **false sharing**—for example, adjacent per-worker counters.

Mitigations include:

- Local accumulation, merged on completion.
- Partitioning writes into large contiguous slices rather than interleaved indices.
- Intentional padding/alignment when confirmed by a profiler.
- Avoiding global counter updates on every element.

Never pad blindly everywhere: it bloats memory footprints and hurts cache locality for other passes.

### 12.3. NUMA and Cache Affinity

On multi-NUMA servers, memory allocated near the executing core has lower latency and higher bandwidth. Work stealing can migrate tasks across cores and nodes, altering memory paths.

Java parallel streams do not give you **explicit pinning of tasks to CPU cores or NUMA nodes**. If strict affinity is needed, use different partitioning and execution tools—only after measurements on target hardware prove NUMA is significant.

## 13. Load Imbalance: Equal Element Counts Do Not Mean Equal Time

Suppose records vary sharply in processing cost:

```text
Partition 1: 1000 light records ->  2 ms
Partition 2: 1000 light records ->  2 ms
Partition 3: 1000 heavy records -> 80 ms
Partition 4: 1000 light records ->  2 ms

Total duration is dominated by Partition 3
if the heavy work cannot be split finer.
```

Equal **element counts** do not guarantee equal **compute cost**. Fork/Join and work stealing help when tasks split cleanly, yet cannot steal half of an indivisible 80 ms task.

### 13.1. Load-Balancing Techniques

- Split input into more chunks than workers, large enough to avoid scheduling bloat.
- Use metadata cost estimates to weight partitions where known.
- Use bounded work queues and independent workers when backpressure control is needed.
- Split huge individual items into subtasks when the algorithm allows.
- Measure per-partition tail latency rather than aggregate CPU alone.

**Never** reorder elements by "weight" if input order carries domain meaning, unless outputs restore order cleanly and side effects stay unchanged.

### 13.2. Chunks Too Small vs. Chunks Too Large

With chunk size `G`, task count is roughly \(\lceil N/G\rceil\).

- Small `G` → heavy scheduler/queue overhead.
- Large `G` → poor load balance on skewed costs.
- Moderate `G` → amortizes overhead while leaving enough tasks for work stealing.

No universal `G` exists; it depends on `c`, cache size, worker count, cost variance, and shared resources.

## 14. Java Example: Explicit Range Partitioning for Chunk Control

Parallel streams are concise, yet some pipelines need explicit range control or positional placement. For numeric arrays, create **range tasks** writing into independent slots.

The snippet below illustrates **parallel execution via `ExecutorService`**—not a claim that every workload must abandon parallel streams. To maximize compatibility across Java versions (with or without `AutoCloseable` executors), it uses `try/finally` and `shutdown()`.

### 14.1. Non-Overlapping Array Range Partitioning

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ChunkedSquares {
    public static long[] compute(
        int[] input,
        int chunkSize,
        int workers
    ) throws Exception {
        if (input == null ||
            chunkSize <= 0 ||
            workers <= 0) {
            throw new IllegalArgumentException(
                "Invalid input/chunkSize/workers"
            );
        }

        final long[] output = new long[input.length];
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);

        try {
            List<Callable<Void>> tasks = new ArrayList<>();

            for (int start = 0; start < input.length; ) {
                final int from = start;
                final int span = Math.min(
                    chunkSize,
                    input.length - start
                );
                final int to = from + span;

                tasks.add(() -> {
                    for (int i = from; i < to; i++) {
                        output[i] = (long) input[i] * input[i];
                    }
                    return null;
                });
                start = to;
            }

            List<Future<Void>> futures = pool.invokeAll(tasks);

            // get() verifies completion, surfaces exceptions,
            // and establishes result visibility per Future contract.
            for (Future<Void> future : futures) {
                future.get();
            }

            return output;
        } finally {
            pool.shutdown();
        }
    }
}
```

**What this demonstrates:**

- Each `output[i]` has one owning task for every `i`.
- `(long) input[i] * input[i]` prevents `int` multiplication overflow before widening to `long`.
- Ranges do not overlap and cover the array sequentially.
- `Future.get()` waits for completion and propagates exceptions; reading output after `get()` has guaranteed visibility.
- Output preserves input indexing regardless of task completion order.

**Notes on the example:** computing `span = min(chunkSize, input.length - start)` then `to = start + span` avoids `start + chunkSize` integer overflow. Still, production implementations must bound task count, worker count, allocation sizes, and batch limits before accepting huge inputs.

### 14.2. Overflow-Safe Index Stepping Pattern

Safe chunk-planning loop:

```java
for (int from = 0; from < input.length; ) {
    int span = Math.min(
        chunkSize,
        input.length - from
    );
    int to = from + span;

    // Create task reading [from, to).
    from = to;
}
```

Because `span <= input.length - from`, `to <= input.length` never overflows past array bounds.

### 14.3. Remaining Limitations

- One task is allocated per chunk; excessive chunks bloat queues and memory.
- `invokeAll` materializes all tasks upfront without **streaming backpressure**.
- `Future.get()` may surface an exception after sibling tasks have already mutated `output`.
- Output is not **all-or-nothing** on failure: the array may be partially written.
- `shutdown()` does not automatically roll back business effects; add explicit fail/retry/cancel and commit policies.
- Throwing raw `Exception` simplifies the lesson snippet and is not a production error contract.

### 14.4. Separate Publication Layer for All-or-Nothing Semantics

Instead of mutating reader-visible state directly:

1. Write into an **unpublished buffer**.
2. Verify every `Future` succeeded.
3. Validate outputs and invariants.
4. Publish the new reference/snapshot via an explicit owner or transaction.

Remember: in-RAM publication is **not a database transaction** when I/O or multiple processes exist.

## 15. When Does Parallel Stream Beat `ExecutorService`?

| Criterion | Parallel stream | ExecutorService / chunk tasks |
|---|---|---|
| Independent transform, easily splittable source | Concise API, good fit | More boilerplate |
| Fine control over worker/chunk counts | Not the primary API goal | Explicitly configurable |
| Per-job priority, deadlines, cancellation | Hard to control finely | More tools, still requires design |
| Bounded queues and backpressure | Not built in for arbitrary sources | Can build explicit queue/producer control |
| Positional output placement | `collect` handles encounter order | Explicit range writes when safe |
| Heavy blocking I/O calls | Usually avoid | Bounded I/O pool or async client |
| Shared across concurrent server requests | Beware common-pool contention | Can isolate dedicated pools/schedulers |
| Small one-off datasets | Sequential stream is simplest | Adds unneeded overhead |
| Predictable library resource bounds | Common pool complicates isolation | Dedicated config, metrics, and caps |

**Never create a new pool per request** as simplified demos might tempt you to copy. Server applications manage long-lived pools bounded and shut down cleanly at service lifecycle hooks.

### 15.1. A Custom `ForkJoinPool` Is Not Magic Isolation

Some patterns wrap `parallelStream()` inside a task submitted to a custom `ForkJoinPool`. Internal stream execution, caller-thread participation, and common-pool interactions depend on runtime/implementation details.

When you need strict **resource isolation, worker counts, deadlines, and admission control**, prefer execution APIs with explicit contracts and **verify on your target runtime**, rather than assuming a custom-pool lambda governs every Java version identically.

### 15.2. Virtual Threads Do Not Speed Up CPU-Bound Loops

Virtual threads shine for large volumes of blocking I/O waits on supported runtimes. However, **one million CPU calculations do not create one million CPU cores**. Virtual threads cannot bypass memory bandwidth, data contention, or physical core counts.

Match tools to **work type**: CPU-bound needs bounded core parallelism; I/O-bound needs concurrency and downstream resource limits.

## 16. Blocking I/O Inside Parallel Streams: A Classic Trap

Example:

```java
List<Product> products = ids.parallelStream()
    .map(id -> repository.loadProduct(id))
    .toList();
```

If `repository.loadProduct` executes blocking SQL or network calls:

- Workers **sit idle waiting**, wasting pool slots for CPU work.
- Database connection pools can exhaust or contend on locks.
- Hundreds of concurrent requests amplify fan-out spikes.
- `parallelStream()` lacks built-in **downstream rate limits**, per-query timeouts, retries, or circuit breakers.
- N+1 queries stay N+1 queries—merely issued concurrently.

### 16.1. A Better Pattern

When the database supports it:

```text
Input: 1000 IDs
   |
Validate/authorize IDs
   |
Batch query SELECT ... WHERE id IN (...)
   |
Join/map returned rows back to input positions
   |
Compute purely (optionally parallel CPU if truly heavy)
   |
Bounded, properly ordered output
```

Most gains come from **cutting round-trips and query count**, not parallelizing 1,000 tiny queries.

### 16.2. When Independent I/O Calls Are Unavoidable

Use an executor or async client featuring:

- Downstream-appropriate concurrency limits.
- Bounded queues and backpressure.
- Timeouts, cancellation, and idempotent retries.
- Bulkheads per tenant or endpoint.
- Connection-pool and batch-size caps.
- Metrics for in-flight calls, queue waits, and error rates.

A "CPU parallel stream" is never a substitute for proper I/O orchestration.

## 17. Common Pool, Nested Parallelism, and Oversubscription

### 17.1. The Common Pool Is Shared Infrastructure

When many incoming requests invoke `parallelStream()` for heavy work, tasks fight for shared pool threads, CPU, and memory. A single request benchmark showing speedup can turn into **lower aggregate throughput** under 100 concurrent requests.

Benchmark two distinct regimes:

1. **Isolated single job:** completion latency.
2. **Concurrent multi-job load:** aggregate throughput, p95/p99, CPU saturation, contention, and memory.

Never claim "4x pipeline speedup" from an isolated single-job test when production serves concurrent multi-tenant traffic.

### 17.2. Nested Parallel Streams

```java
groups.parallelStream()
    .forEach(group ->
        group.parallelStream()
            .forEach(this::process)
    );
```

This usually signals a design smell. Two nested parallel levels can:

- Spawn excessive tiny tasks.
- Contend on pool workers.
- Worsen imbalance and combine overhead.
- Complicate profiling and tuning.
- Risk stalls if inner tasks block or hold locks.

Nested parallelism is not guaranteed to deadlock or always slow down, yet **must prove its necessity**. Almost always, pick one primary parallel level and execute the rest sequentially or in chunks.

### 17.3. Deadlines and Cancellation

A parallel stream does not offer clean **immediate, controlled cancellation** on caller timeout. Short-circuit terminals like `anyMatch` or `findAny` can stop early in some cases, yet **never promise already-started tasks halt immediately**, especially with side effects or blocking I/O.

Never base correctness on "request timeout rolls back running lambdas." Side effects require idempotency and transactions; long CPU batches require cooperative cancellation tokens/checkpoints under deadlines.

## 18. Data Partitioning and Work Stealing Impact Locality

Large datasets live as **contiguous arrays** or **object graphs**. Task splitting shapes memory access paths.

### 18.1. Index-Range Partitioning

```text
Input positions:
0 ........................................ N-1

Task 1: [0 .......... a)
Task 2: [a .......... b)
Task 3: [b .......... c)
Task 4: [c .......... N)
```

Scanning contiguous ranges harnesses **spatial locality, cache lines, and prefetching**. Grouping nearby records per task cuts random jumps and overhead compared to "one task per entity."

### 18.2. Random-ID Partitioning

If tasks grab scattered IDs and look up heap objects or `Map`s per ID, memory accesses disperse:

```text
Task A: entities 9, 8002, 17, 91034, ...
Task B: entities 1, 2009, 701, 88011, ...
```

Adding workers then generates **more concurrent cache misses** without making DRAM faster. Depending on semantics, sorting reads by ID/address can improve locality while keeping **output order and side effects** intact.

### 18.3. SoA / Typed Arrays and Component Processing

In ECS or simulations:

```text
positionX[]  positionY[]  velocityX[]  velocityY[]
        \      |             |        /
               Movement System
```

When rows are independent, you can:

1. Scan each chunk sequentially by index.
2. Leverage SIMD inside each worker if the compiler/ISA emits it.
3. Assign disjoint chunks across workers.
4. Synchronize/merge at tick end.

Yet if multiple systems read/write `Position` or entities migrate archetypes mid-iteration, you need **schedulers, snapshots, deferred structural commands, and explicit ownership**. Parallelism never waives correctness rules.

### 18.4. Never Let Scheduling Induce False Sharing

If Task A writes `output[0], output[2], ...` while Task B writes `output[1], output[3], ...`, both workers bounce the same cache lines despite distinct indices. **Contiguous** range partitioning avoids most line sharing.

Do not assume "separate arrays per task" always wins if copying/merging outputs costs too much; balance **bytes moved, locality, and allocations**.

## 19. Case Study: Batch Analytics on Independent Sensor Readings

Suppose a service ingests 500,000 device measurements, each having:

- Device ID, timestamp, measurement value.
- Validity-filtering rules.
- Heavy independent numeric transform per record.
- Per-device aggregation returning versioned metrics.

### 19.1. Problematic Initial Design

```text
for each reading:
    load device policy via SQL
    transform
    update shared HashMap<DeviceId, Stats>
    write a database row
```

Blindly swapping `for` for `parallelStream().forEach(...)` causes:

- Concurrent N+1 SQL queries.
- Unsynchronized shared `HashMap` corruption.
- Exhausted connection pools and lock contention.
- Uncontrolled output order and transaction boundaries.
- Inconsistent policy snapshots across records.
- Excessive DB write round-trips.

### 19.2. Data- and Access-Driven Redesign

```mermaid
flowchart TD
    A["Input readings"] --> B["Validate, cap bytes/count"]
    B --> C["Batch-load policy snapshot"]
    C --> D["Partition readings into chunks"]
    D --> E1["Pure transform chunk 1"]
    D --> E2["Pure transform chunk 2"]
    D --> E3["Pure transform chunk ..."]
    E1 --> F["Merge immutable summaries"]
    E2 --> F
    E3 --> F
    F --> G["Validate totals & version"]
    G --> H["Commit/publish via proper transaction"]
```

Pipeline stages:

1. **Input boundary:** parse and validate sizes, types, tenant permissions.
2. **Read model:** batch-load policies/projections pinned to a snapshot version.
3. **Transform:** pure CPU math over independent records or chunks.
4. **Aggregate:** associative combiners or partitioned accumulators per chunk then merge; watch single-device skew.
5. **Commit:** persist outputs via transactions/idempotency without letting workers write arbitrarily.
6. **Observe:** monitor CPU, queue waits, DB waits, memory, and p95/p99.

### 19.3. Where Does a Parallel Stream Fit?

The **CPU-heavy transform** over in-RAM data is the valid candidate. **SQL policy loading** and **commits** belong in specialized storage batches. **Per-device aggregation** can map/reduce across chunks then combine; if one device dominates all readings, merge contention can still bottleneck.

### 19.4. Domain Invariants to Preserve

- Every reading counts **exactly once** per batch.
- Timestamps and policy versions apply consistently.
- Tenants/IDs never cross-contaminate.
- Per-device aggregates never overflow or exceed error tolerances.
- Failed batches obey explicit all-or-nothing vs. partial-success policies.
- Retries never duplicate statistics or notifications.
- Read snapshots never mutate under active workers.

Speeding up a `map` loop while breaking any of these invariants is not an improvement.

## 20. Benchmarking: Measure End-to-End and Variance

### 20.1. Setting Up a Fair Baseline

To compare `stream()` vs. `parallelStream()`:

- Use **identical data**, order, and policy versions.
- Use identical element types / primitive specializations.
- Never put I/O, printing, or logging inside CPU benchmark lambdas.
- Test multiple sizes: very small, medium, large.
- Test varied per-element compute weights.
- Verify output correctness before timing.
- Measure **snapshot/build, processing, merging, and output** matching real usage.

### 20.2. JMH for Java Microbenchmarks

JMH is the standard JVM microbenchmark harness handling warm-ups, forks, and benchmark modes. The snippet below assumes the project **already configures JMH dependencies**; it is not standalone without JMH.

```java
import java.util.stream.IntStream;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class ParallelMapBenchmark {
    @Param({"100", "10000", "1000000"})
    public int size;

    private int[] input;

    @Setup
    public void setup() {
        input = IntStream.range(0, size).toArray();
    }

    private static long cost(int x) {
        // Pure CPU math: no I/O, no shared mutable state.
        long value = x;
        for (int i = 0; i < 100; i++) {
            value = (value * 31 + 7) % 1_000_003;
        }
        return value;
    }

    @Benchmark
    public long sequential() {
        return IntStream.range(0, input.length)
            .mapToLong(i -> cost(input[i]))
            .sum();
    }

    @Benchmark
    public long parallel() {
        return IntStream.range(0, input.length)
            .parallel()
            .mapToLong(i -> cost(input[i]))
            .sum();
    }
}
```

**Limits and reading results carefully:**

- `cost` is a synthetic loop; JIT compilers may optimize unpredictably.
- `@State(Scope.Thread)` ties state to each benchmark thread; multi-threaded JMH runs alter pool contention.
- Timings vary across CPUs, JVM versions, heap sizes, GC flags, and container limits.
- Run multiple forks, warm-ups, and measurement iterations, inspecting spread/variance.
- Both methods return `long` to keep JMH results observable; verify **semantic equivalence** separately.
- `long` sums can overflow for huge `size`/cost; this is a Java arithmetic demo, not a financial model. Domains requiring overflow-free sums need explicit numeric policies.

### 20.3. Varying Granularity and Data Layout

Useful axes to test:

| Dimension | Values to test | Purpose |
|---|---|---|
| \(N\) | 100, 10k, 1M, 10M if RAM permits | Break-even overhead threshold |
| Work per record | 1 op, 100, 1000 | CPU-bound vs. memory-bound |
| Cost distribution | Uniform, heavy-tail | Load-balancing resilience |
| Source | Primitive array, `ArrayList`, `LinkedList` | Split/boxing/cache costs |
| Workers | 1, 2, 4, 8, quota-matched | Scaling and contention |
| Ordering | Ordered vs. legal `unordered()` | Coordination cost |
| Collectors | Reduce, concurrent grouping | Combiner/contention |
| Layout | AoS/objects vs. SoA/primitives | Byte traffic and indirection |
| Request concurrency | 1, 10, 100 | Common-pool interference and tail latency |

Change one variable at a time so you know what caused any shift.

### 20.4. Evaluation Metrics

- **Throughput:** records/s or jobs/s.
- **Latency:** single-job duration; p50/p95/p99 under concurrent jobs.
- **Speedup, efficiency:** relative to sequential baseline on the exact same machine.
- **CPU utilization and cycles:** are cores doing productive math?
- **Allocation rate, GC time, peak RSS:** memory cost of collectors and buffering.
- **Memory stalls / cache misses / bandwidth:** did parallelization hit memory ceilings?
- **Queue wait, task count, steals:** coordination overhead and balance.
- **DB/network latency, pool saturation:** if I/O exists.
- **Correctness:** record counts, ordering, errors, precision, idempotency.

"Parallel is 1.2x faster in isolation" **does not justify switching** if production p99 degrades under concurrent load.

## 21. Anti-Patterns to Recognize

| Anti-pattern | Why it is dangerous | Better approach |
|---|---|---|
| Adding `parallel()` to every stream | Huge overhead on small work | Measure and gate behind workload thresholds |
| `parallelStream().forEach(sharedArrayList::add)` | Races, lost items, scrambled order | `map().toList()` or proper collector |
| Synchronized list to "speed up" | Lock contention and lost order | Local accumulation + combine |
| `reduce(0, (a,b) -> a-b)` | Non-associative combiner | Use algebraically valid reductions/collectors |
| Mixing side effects into `map`/`peek` | Unpredictable order, hard retries/cancel | Keep transforms pure; commit separately |
| Querying DB inside every lambda | N+1 I/O, pool exhaustion | Batch fetches and bounded I/O concurrency |
| Parallelizing hard-to-split streams | Extra copying/buffering or serial bottlenecks | Arrays/chunks/projections or better sources |
| Unchecked nested parallel streams | Task bloat, contention | Pick one primary parallel layer |
| All workers hitting one `AtomicLong` per item | Hot-counter contention | Local reduce then combine |
| Using `findAny` when `findFirst` is needed | Breaks domain priority rules | Keep encounter order and test |
| Using `unordered()` on ordered commands | Wrong side effects/priority | Drop ordering only when contract allows |
| Assuming `List.copyOf` deep-clones | Mutable inner payloads remain shared | Immutable payloads, ownership, or deep copy |
| Reading output before tasks finish | Missing visibility / partial state | Completion barriers and snapshot publication |
| Heavy work on common pool across requests | Request interference, p99 spikes | Admission control / dedicated schedulers |
| Using virtual threads to "multiply CPU cores" | CPU does not scale past hardware cores | Bound CPU parallelism to cores/quotas |
| Optimizing from single-request microbenchmarks | Misses concurrent load behavior | Load-test throughput + tail latency |
| Parallelizing bandwidth-bound loops | Threads fight over DRAM | Cut bytes, fix layout, fuse passes |
| Skipping validation for speed | Breaks contracts and security | Validate at boundaries; optimize clean hot paths |

## 22. Decision Checklist for Using Parallel Streams

Step-by-step checklist:

1. **Goal:** lower single-batch latency, raise service throughput, or use idle CPUs?
2. **Identify bottleneck:** CPU, memory bandwidth, GC, DB/network, locks, or queue waits?
3. **Access pattern:** need all records, or only a few indexed lookups?
4. **Scale:** `N`, bytes/record, real work per record, and cost skew?
5. **Splittable source?** Array/primitive range or sequential iterator/I/O?
6. **Independent math?** Zero reads of other elements' mutating state?
7. **Valid collector/reduction?** Associative, compatible identity/combiner, clear overflow policy?
8. **Order sensitive?** First match, sequences, transactions, error order, timestamps?
9. **Any I/O in lambdas?** If yes, batch or use bounded concurrency first.
10. **Ownership and snapshots:** who may mutate inputs, outputs, component stores, or buffers?
11. **Shared resources:** pools, caches, DB connections, rate limits, memory, GC?
12. **Granularity:** enough work per task, heavy-tail risks, work-stealing needs?
13. **Workload threshold:** sequential may win for small `N`; use a hybrid threshold?
14. **Correctness tests:** edge sizes, failures, overflows, `NaN`, stale data, ordering?
15. **Benchmarks:** setup + split + compute + merge + output + p99 under realistic load?
16. **Rollback path:** if scaling falls short or complexity spikes, can you revert cleanly to sequential?

Without evidence answering the key questions, **keeping a clean, correct sequential pipeline** is the right engineering call.

## 23. Practice Exercises

### Exercise 1 — Classify the Bottleneck

An API takes 120 ms: 105 ms SQL/network, 10 ms decoding, and 5 ms array math.

**Task:** Should you start with `parallelStream()` on the array math? Use Amdahl's Law to estimate total speedup if the CPU segment runs twice as fast.

**Hint:** Total drops from 120 ms to 117.5 ms ideally—barely ~2.1% faster; prioritize queries, batching, and I/O.

### Exercise 2 — Hypothetical Overhead Numbers

Given \(N=10{,}000\), 50 ns CPU per item, 1 ms split/schedule/merge overhead, and 4 effective workers.

**Task:** Compute \(T_{\mathrm{seq}}\) and \(T_{\mathrm{parallel}}\) using Section 4's model. Which path wins?

**Hint:** 0.5 ms vs. 1.125 ms; sequential wins in this hypothetical model.

### Exercise 3 — Amdahl Calculation

A job has 80% parallelizable work on an 8-worker machine.

**Task:** Compute ideal speedup and efficiency, and explain why it falls short of 8x.

**Hint:** Speedup ~3.33x, efficiency ~41.6%; 20% stays sequential.

### Exercise 4 — Shared Mutable List Bug

Given:

```java
List<Integer> result = new ArrayList<>();
source.parallelStream()
    .map(x -> x + 1)
    .forEach(result::add);
```

**Task:** Identify two potential bugs and rewrite using a proper collector. How do you preserve encounter order?

**Hint:** `ArrayList` is not thread-safe; insertion order is lost. Use `map(...).toList()` on an ordered source.

### Exercise 5 — Invalid Reduction

```java
int result = values.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Task:** Prove subtraction is non-associative with three numbers and explain why parallel partitions diverge.

**Hint:** E.g., \((10-3)-2=5\), while \(10-(3-2)=9\).

### Exercise 6 — Source Splitting

One job processes 5 million `int`s in an array; another reads lines from a `BufferedReader`.

**Task:** Compare splitting ability and design how to keep sequential I/O from bottlenecking CPU workers.

**Hint:** Arrays split cleanly; for readers, use a bounded-chunk pipeline separating the I/O stage.

### Exercise 7 — Business Ordering

A rule engine must select **the first matching rule** in priority order.

**Task:** Why is `findAny()` not equivalent to `findFirst()`? Is `unordered()` allowed?

**Hint:** No when priority order matters. Parallel streams can still run, provided they return the first match in order.

### Exercise 8 — Count and Sum Collector

Design an accumulator tracking `count` and `sum` of non-negative integers in a batch.

**Task:** Specify supplier, accumulator, combiner, and correctness conditions for merging. Why can't the supplier return a shared singleton?

**Hint:** Fresh container per partial; combiner adds counts/sums with explicit overflow handling.

### Exercise 9 — Memory Cost

Two workers scan alternating indices of a huge array and write interleaved slots to output.

**Task:** Explain why false sharing occurs compared to contiguous slices per worker.

**Hint:** Distinct logical slots still share cache lines; contiguous ranges minimize cross-core line bouncing.

### Exercise 10 — Heavy-Tail Cost

Four partitions take 2, 2, 2, and 80 ms.

**Task:** Will adding workers fix the 80 ms task? Propose how to break down heavy work.

**Hint:** Not if the 80 ms block is unsplittable; decompose internally / use dynamic scheduling.

### Exercise 11 — Blocking I/O

`ids.parallelStream().map(id -> repository.load(id))` fires 1,000 queries per request.

**Task:** Analyze connection-pool impact and propose batch fetching / bounded concurrency.

**Hint:** Cut SQL round-trips, bound fan-out, add timeouts and backpressure.

### Exercise 12 — Fair Benchmarking

A team reports 4x speedup on an isolated parallel job, while production runs 80 concurrent requests.

**Task:** Design a load test measuring throughput, p99, common-pool contention, and memory bandwidth.

**Hint:** Test across concurrency levels, recording aggregate throughput/latency, CPU, GC, and pool/queue metrics.

### Exercise 13 — Immutable Snapshots

A caller passes an `ArrayList<OrderLine>` into a parallel stream while another thread adds/removes items.

**Task:** Why aren't immutable `OrderLine` records enough? Where must snapshot copying sit?

**Hint:** List membership is mutating; snapshot copying must happen where concurrent list mutations are excluded.

### Exercise 14 — Overflow and Floating Point

A financial total uses `double` and a sensor total uses `double`; parallel outputs differ by a few bits.

**Task:** What arithmetic contracts do money vs. scientific metrics need?

**Hint:** Money needs integer/decimal units and overflow rules; scientific totals use tolerances or fixed-order deterministic reductions when needed.

### Exercise 15 — Partitioning Output Slots

Compute `output[i]=input[i]*input[i]` for 1 million independent elements.

**Task:** Propose chunk partitioning preventing write conflicts, tracking completion, and keeping output order.

**Hint:** Each task owns disjoint `[from,to)`; publish only after all tasks complete cleanly.

### Exercise 16 — Nested Parallelism

A batch has 1,000 groups of 100 elements; both outer and inner loops call `parallelStream()`.

**Task:** Name at least three risks and design a single-level parallelization with proper granularity.

**Hint:** Task overhead, pool contention, memory/cache pressure; parallelize at the level creating well-sized chunks.

### Exercise 17 — ECS Processing

Movement System reads `Position`/`Velocity` and writes `Position` for 500,000 entities.

**Task:** List conditions for splitting across four independent chunks. What belongs in a scheduler or deferred commands?

**Hint:** No overlapping writes, stable entity/component mapping, no mid-iteration archetype moves, no concurrent `Position` writes from other systems.

### Exercise 18 — When Sequential Wins

A job processes 100 records once per second doing one addition per record. Someone proposes a custom `ForkJoinPool`, query caching, padding, and CPU pinning.

**Task:** Counter using cost criteria and evidence. What should be measured first?

**Hint:** Granularity is tiny; simple sequential code with clear contracts is faster and far easier to maintain.

## 24. Glossary

| Term | Brief definition |
|---|---|
| **Parallel stream** | A Java stream configured to split and execute across multiple workers |
| **Spliterator** | Abstraction for traversing and potentially splitting a data source |
| **Fork/Join** | Task-splitting and result-combining execution model |
| **Work stealing** | Idle workers pulling tasks from peers' queues |
| **Granularity** | Amount of work contained in each task/chunk |
| **Speedup** | Ratio of sequential duration to parallel duration |
| **Efficiency** | Speedup divided by worker count |
| **Amdahl's Law** | Speedup ceiling imposed by non-parallelizable work |
| **Encounter order** | Element sequence defined by source/pipeline |
| **Associativity** | Property satisfying \((a\oplus b)\oplus c=a\oplus(b\oplus c)\) |
| **Identity** | Neutral element for a merge operation |
| **Collector combiner** | Operation merging two local accumulation containers |
| **False sharing** | Multiple workers modifying separate data on the same cache line |
| **Memory bandwidth** | Data transfer rate across the memory hierarchy |
| **CPU-bound** | Primarily limited by CPU compute speed |
| **I/O-bound** | Primarily limited by storage or network waits |
| **Ownership** | Read/write permissions bounded by lifetime and scope |
| **Backpressure** | Mechanism preventing producers from outrunning consumers |

## 25. Key Takeaways

- **`parallelStream()` is a parallel execution hint**, never a guarantee of faster runs, fixed thread counts, or async execution.
- **Split → schedule → compute → combine** defines the full cost path; parallelism wins only when saved compute **exceeds overhead**.
- **`Spliterator` and source layout** govern splittability. Arrays/ranges split far better than sequential I/O or linked structures.
- **Granularity and load balance** matter: tiny tasks burn overhead; oversized or heavy-tail tasks leave workers waiting.
- **Amdahl's Law and memory bandwidth** prevent linear scaling even with many cores. Optimize algorithms and bytes touched before adding threads.
- **Stateless, non-interfering lambdas and associative combiners** keep pipelines correct; shared mutable state, side effects, and invalid reductions corrupt outputs.
- **Encounter order is a data contract**, distinct from task execution order; never use `findAny` or `unordered()` when priority/order matters.
- **Proper Collectors** avoid appending into shared `ArrayList`s; synchronized collections often bottleneck anyway.
- **Parallel streams do not fix N+1 SQL, transactions, or deadlines**; I/O needs batching, bounded concurrency, idempotency, and backpressure.
- **Explicit chunks/`ExecutorService`** make sense when fine control over workers, queues, lifecycles, and output placement is needed, at higher code complexity.
- **Immutability, snapshots, and ownership** enable independent work; verify lifetimes of both collections and payloads, not just `final`/`record`.
- **Benchmark representative workloads:** end-to-end times, concurrent request throughput, p99, GC, memory bandwidth, and correctness before keeping optimizations.

When considering parallel streams in Data-Oriented Programming, start by asking **"which data must be read, what does each element compute, is it truly independent, and do splitting/merging costs pay off?"** For genuinely CPU-bound, easily splittable workloads with valid combiners, parallel streams are clean and effective. For small workloads, RAM/DB-bound paths, or heavy side effects and shared state, a clear sequential pipeline with proper batching, indices, and contracts is far more reliable. **Performance gains must be proven by measurements without trading away correctness, reproducibility, or system safety.**
