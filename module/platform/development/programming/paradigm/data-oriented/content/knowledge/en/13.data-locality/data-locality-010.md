# Measuring Cache Miss Rate and Testing Locality Hypotheses

When a data-processing loop runs slowly, it is tempting to jump to conclusions like "too many CPU cache misses" or "objects are scattered across memory." That is still only a **hypothesis**. The same program might be bound by memory latency, bandwidth, arithmetic throughput, branching, synchronization locks, or allocation/GC overhead. To decide whether to move from objects to arrays, AoS to SoA, or batched execution, you must **measure the right quantities and test under identical workloads**.

This lesson belongs to the **Data Locality** chapter of the `DATA_ORIENTED_PROGRAMMING` module. A Data-Oriented Programming approach first clarifies **inputs, data contracts, ownership, and transformations**, curbing shared mutable state. Once the model is sound, we examine memory layout, locality, ECS, batching, and SIMD to weigh clarity against performance. This lesson focuses on **measuring cache miss rates** and **testing locality hypotheses through controlled experiments**.

After this lesson, you will be able to:

1. Distinguish cache hits, cache misses, miss rate, MPKI, latency, and bandwidth; avoid mismatched denominators.
2. Understand why L1, L2, and LLC count misses differently, and why hardware counters depend on CPU and platform.
3. Formulate falsifiable hypotheses about spatial/temporal locality, pointer chasing, and working sets.
4. Write a Java 17/JMH benchmark testing two access orders over **the exact same data and arithmetic**.
5. Design measurements for runtime, throughput, cache/TLB misses, and allocation/GC, and interpret results with proper caveats.
6. Use evidence to decide when SoA, ECS, batching, or SIMD optimizations are worth adopting.

## 1. What Is Locality and Why Measure It?

**Spatial locality** is the tendency for a program to read nearby addresses within a short time span. For instance, scanning an `int[]` in ascending index order often makes use of multiple values sitting inside the same cache line.

**Temporal locality** is the tendency to re-access the same data before it gets evicted from cache. For example, reusing a matrix block repeatedly rather than scanning a massive matrix entirely before returning to the first block.

```mermaid
flowchart TD
    A["Hypothesis: data access lacks locality"] --> B["Choose workload and output invariants"]
    B --> C["Measure baseline time + relevant counters"]
    C --> D["Change one factor only: order or layout"]
    D --> E["Measure under same conditions, repeat trials"]
    E --> F{"Do timing and counters support hypothesis?"}
    F -->|"Yes"| G["Check full pipeline and trade-off costs"]
    F -->|"Unclear or no"| H["Revise hypothesis / look for other bottlenecks"]
    H --> B
```

**Why are both measurements and hypotheses required?** If a loop speeds up by 30% after changing structures, the cause could be less boxing, fewer allocations, simpler branches, or JIT vectorization — not necessarily lower cache misses. Runtime tells you **how much changed**; auxiliary metrics help investigate **likely causes**.

### 1.1. Cache Lines and Cache Hierarchy

CPUs generally transfer memory in blocks called **cache lines**. A 64-byte line size is common across many processors, though not a universal rule for every CPU. A Java `int[]` holds 4-byte `int` primitives directly; when favorably aligned, a 64-byte line holds roughly **16 elements**.

```text
int[] array (4 bytes per number)
index:   0  1  2 ... 15 | 16 17 ... 31 | 32 ...
line:       line A      |     line B     | ...

Sequential scan: 0, 1, 2, 3, ...   -> reuses bytes within each line.
Stride 16:       0, 16, 32, 48 ... -> each step may hit a different line.
```

Each cache tier has distinct capacity, latency, and replacement policies. Conceptual interpretation:

| Tier | Typical characteristics | What to keep in mind when measuring |
| --- | --- | --- |
| **L1D** | Closest to CPU core, small and fast | An L1D miss does not mean reading DRAM; data may sit in L2. |
| **L2** | Typically larger and slower than L1 | An L2 miss may be served by the last-level cache or another tier. |
| **LLC** (*last-level cache*) | Typically the final cache tier before DRAM | An LLC miss does not guarantee a DRAM fetch: data may come from another core's cache or coherence traffic. |
| **DRAM** | Large capacity, higher latency than caches | Measure bandwidth/latency per workload; not all requests cost the same. |

L1 misses can be relatively high while a program stays fast if L2 serves well and independent reads overlap. Conversely, a long pointer chain with fewer total misses where **each miss depends on the previous miss's result** can still be heavily latency-bound.

## 2. Cache Miss Rate: Numerator and Denominator Must Match

A basic definition:

\[
\text{Miss rate}=\frac{\text{cache accesses that missed}}{\text{total cache accesses of the same scope}}
\]

For example, if a specific access category occurs **50 million times** with **5 million misses of that exact category**, then:

\[
m=\frac{5\,000\,000}{50\,000\,000}=0{,}10=10\%.
\]

**Crucial point:** the formula is meaningful only when you know the exact scope of **both numerator and denominator**. Never divide L1D demand-load misses arbitrarily by retired CPU instructions, cache references from another tier, or total function calls and label the quotient "L1 miss rate."

### 2.1. Local Miss Rate vs. Global Miss Rate

In a multi-level cache hierarchy, an idealized breakdown reads:

- **L1 local miss rate:** L1 misses / L1 accesses of the same kind.
- **L2 local miss rate:** L2 misses / accesses reaching L2 of the same kind.
- **Global miss rate to L2:** L2 misses / initial hierarchy accesses, provided a consistent access path is defined.

**Hypothetical arithmetic illustration (not hardware measurements):**

| Quantity | Illustrative count |
| --- | ---: |
| Data demand loads entering L1 | 100,000,000 |
| L1 misses forwarded to L2 | 10,000,000 |
| L2 misses forwarded to LLC | 2,000,000 |
| LLC misses going farther | 500,000 |

Under this simplified model: L1 local miss = **10%**; L2 local miss = **20%**; LLC local miss = **25%**; fraction of initial requests passing all three tiers = **0.5%**.

On real CPUs, hardware prefetching, write-allocate/read-for-ownership, victim caches, cache coherence, and microarchitectural counters prevent numbers from **forming a strict 1:1 cascade**. Do not multiply rates blindly just because counter names resemble cache tiers in a textbook diagram.

### 2.2. MPKI: Misses Per Kilo-Instructions

To compare certain workloads, use **misses per kilo-instructions**:

\[
\text{MPKI}=\frac{\text{cache misses}}{\text{retired instructions}}\times1000.
\]

For example, if counters record **2 million LLC misses** and **400 million retired instructions**, then **LLC MPKI = 5**.

MPKI differs from miss rate: **the denominator is retired instructions**, not cache accesses. It helps when two algorithm variants execute different instruction counts or load densities, though it still does not directly tell you how long the program waited on memory.

| Metric | Denominator | Helps answer |
|---|---|---|
| L1D miss rate | L1D requests matching the miss counter | What percentage of these requests were absent from L1D? |
| LLC miss rate | Corresponding LLC requests | What percentage of requests reaching LLC missed? |
| MPKI | Retired instructions / 1000 | How many selected miss events occur per thousand instructions? |
| Misses/element | Business elements processed | How many miss events does each element trigger? |
| Bytes/element | Business elements processed | How many data bytes does the pipeline move per element? |
| ns/element | Elements processed | What is the average time per element? |

**Never treat these metrics as absolute goals.** An algorithm with higher MPKI but far fewer instructions can still run faster; an algorithm with fewer misses that does extra work can still run slower.

### 2.3. Average Latency and Cache Levels

To build intuition, a simplified textbook model writes:

\[
AMAT=T_{L1}+m_{L1}\bigl(T_{L2}+m_{L2}T_{\text{far}}\bigr).
\]

Here `T` is approximate service cost at a tier and `m` is the corresponding **local miss rate**. This is strictly a **pedagogical model** for a single serialized access stream across levels; it ignores MLP, prefetching, bandwidth saturation, cache coherence, writebacks, hit-under-miss, and much else.

Hence **theoretical AMAT is not a loop's measured latency**. When memory requests execute in parallel, per-element time can fall well below summed per-request latency; when bandwidth saturates, AMAT fails to capture the primary bottleneck.

## 3. Hardware Counters: Know Exactly Which Event You Are Counting

Hardware performance counters are exposed by the CPU and read/interpreted by monitoring tools. Event names, filtering capabilities, counting semantics, and availability **depend on CPU, OS, and tooling**. A generic "cache misses" label does not guarantee L1D demand-load misses or LLC demand-load misses.

Useful event groups typically include:

- **Cycles, instructions retired:** estimate CPI/IPC and execution scale.
- **L1D demand loads/misses:** gauge L1 data-cache miss behavior for demand loads.
- **L2/LLC references/misses:** observe how the working set interacts with deeper cache levels.
- **DTLB misses/page walks:** indicators of address-translation overhead when TLB lacks entries.
- **Memory stalls, offcore requests, memory bandwidth:** indicators of memory-bound execution, where supported by the CPU.
- **Branches/branch misses:** test the competing hypothesis that branching is the true bottleneck.
- **Allocation/GC/JIT activity:** observe Java runtime overhead; these are not raw PMU cache counters.

### 3.1. Example Reading Counters on Linux

On Linux, start exploring available events with:

```bash
perf list

# Example collecting broad stats, not an exact L1D miss rate:
perf stat -e cycles,instructions,cache-references,cache-misses \
  -- java -jar target/benchmarks.jar '.*LocalityBench.sequentialIndexed' -f 1
```

**Important limitations:**

- `cache-references` and `cache-misses` are **generic events**; the cache tier and operation types they capture vary across CPUs. Never label them "L1D hit/miss" automatically.
- Wrapping an entire JMH process in `perf stat` captures JVM startup, warm-up, GC, and harness code — **not solely the `@Benchmark` method**. Tighter comparisons require profiling during the measurement phase, picking CPU-specific events, and aligning sampling scopes.
- `perf` may face restricted PMU permissions, missing events, or **multiplex** more counters than hardware supports, reporting scaled estimates. Inspect output for errors, active runtime, and event multiplexing percentages.
- To measure LLC demand-load misses on a specific CPU, look up the exact event name and definition **for that CPU** via `perf list` or vendor docs; match numerator and denominator carefully.

On Windows, use hardware-counter profilers appropriate to your CPU such as Intel VTune or AMD uProf where available; ETW/WPA and JFR help with OS/runtime overviews, yet **traces do not automatically contain L1/L2/LLC hardware counters**.

### 3.2. Does a Cache Miss Mean the CPU Is Definitely Stalled?

**No.** The CPU can overlap multiple independent memory requests, rely on hardware prefetching, or execute independent work while waiting. Therefore, interpret miss counts alongside **execution rate, memory stalls, bandwidth, and memory-level parallelism (MLP)**.

Conversely, an address-dependent `node.next` chain can incur heavy stall time from **pointer chasing** even if its total miss count looks smaller than a streaming loop over millions of items. To optimize effectively, target **what dominates runtime**, not simply the largest counter number.

## 4. Formulating a Falsifiable Hypothesis

A useful hypothesis specifies **subject, conditions, change, metrics, and falsification criteria**.

Insufficient hypothesis:

> "SoA is faster because of better locality."

Testable version:

> "With 4 million elements and a summation loop reading only `quantity` and `unitPrice`, laying them out as two primitive arrays and scanning sequentially will achieve lower time per element than traversing a random permutation over **those exact same two arrays**; additionally, workload-appropriate cache/TLB miss indicators will be lower or memory stalls reduced. If neither differs meaningfully or the gap disappears after removing unrelated overhead, the data does not support the hypothesis."

When testing **SoA vs. AoS**, change *data layout* alone rather than changing layout, algorithm, element count, and numeric types simultaneously. Each experiment should change **one deliberate factor**, or use a factorial design isolating each factor's impact.

### 4.1. Choosing Three Control Workloads

| Workload | Access pattern | Testable hypothesis |
|---|---|---|
| **Sequential scan** | `a[0], a[1], a[2], ...` | Utilizes cache lines; hardware can prefetch more easily. |
| **Permutation access** | `a[index[i]]` with shuffled `index[]` | With a large working set, can degrade spatial locality. |
| **Block reuse** | Repeated passes over a small tile | Can improve temporal locality when working set fits in cache. |

Notably, permutation access **neither adds nor drops values**: it alters read order while still visiting every element once. This keeps integer summation correctness easy to verify.

### 4.2. Confounding Factors to Hold Constant

- **Data volume:** identical row count and business values.
- **Data types:** do not switch `Integer` to `int` at the same time if testing read order alone.
- **Arithmetic:** keep the same loop body, branches, and overflow handling.
- **Allocation:** create arrays and permutations **outside the timed region** if measuring the access kernel.
- **JIT and CPU:** sufficient warm-up; control JDK, version, CPU frequency, power state, and thread count.
- **Warm/cold cache:** know whether trials repeat over the same memory; test multiple dataset sizes.
- **GC and synchronization:** do not compare variants differing in GC or locking and attribute everything to locality.
- **Result consumption:** force the runtime to use computed totals to prevent dead-code elimination.

## 5. Java 17 Example: Same Data, Two Traversal Orders

Assume we need to sum a normalized quantity column of non-negative integers. With `int[]`, values sit contiguously in a single array. An `order[]` array defines traversal order.

Contract:

1. Each `values[i]` carries **the same unit and range**, e.g., non-negative item quantities.
2. `order` is a permutation of all indices from `0` to `N-1`, with no duplicates or omissions.
3. Use `long` to avoid `int` overflow in the example; real systems must verify `long` bounds too.
4. One thread owns the data during execution with no concurrent writes.
5. Both traversal orders yield the **exact same sum**, while differing in access characteristics and runtime.

### 5.1. Standalone Java 17 Program

```java
import java.util.Random;

public final class LocalityExperiment {
    static int[] sequentialOrder(int size) {
        int[] order = new int[size];
        for (int i = 0; i < size; i++) {
            order[i] = i;
        }
        return order;
    }

    static int[] shuffledOrder(int size, long seed) {
        int[] order = sequentialOrder(size);
        Random rng = new Random(seed);
        for (int i = size - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            int tmp = order[i];
            order[i] = order[j];
            order[j] = tmp;
        }
        return order;
    }

    static void verifyPermutation(int[] order, int size) {
        if (order.length != size) {
            throw new IllegalArgumentException("Invalid order length");
        }
        boolean[] seen = new boolean[size];
        for (int index : order) {
            if (index < 0 || index >= size || seen[index]) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate index: " + index);
            }
            seen[index] = true;
        }
    }

    static long sumByOrder(int[] values, int[] order) {
        long sum = 0L;
        for (int i = 0; i < order.length; i++) {
            sum += values[order[i]];
        }
        return sum;
    }

    public static void main(String[] args) {
        final int size = 1_000_000;
        int[] values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = (i * 31) & 1023;
        }

        int[] sequential = sequentialOrder(size);
        int[] shuffled = shuffledOrder(size, 2026L);
        verifyPermutation(sequential, size);
        verifyPermutation(shuffled, size);

        long seqSum = sumByOrder(values, sequential);
        long shuffledSum = sumByOrder(values, shuffled);
        if (seqSum != shuffledSum) {
            throw new AssertionError("Reordering altered the result");
        }
        System.out.println("Same sum: " + seqSum);
    }
}
```

In this program, both `sequential` and `shuffled` index the exact same `int[] values`. There is no per-element boxing, node object, or allocation inside `sumByOrder`. Traversing `sequential` tends to read adjacent addresses; traversing `shuffled` scatters addresses via a permutation, especially noticeable once the array exceeds cache size.

**This is not yet a performance measurement.** It merely verifies identical outputs. Never wrap a single `System.nanoTime()` check in `main` and publish steady-state claims: single-loop timing is distorted by JIT warm-up, CPU frequency scaling, warm caches, GC, and background load.

### 5.2. Why Use a Permutation Instead of Independent Random Indices?

If you write `values[rng.nextInt(size)]` per iteration, some positions are read multiple times and others skipped. Both traversals then **stop doing the same business work** and sums diverge. A Fisher–Yates permutation guarantees every position appears **exactly once**, preserving a valid experimental control.

With floating-point values, changing addition order can alter rounding. This example uses `int` values summed into `long` to preserve determinism; do not extrapolate that property to every business domain.

## 6. JMH: Measuring Warmed Loops Instead of Relying on One Run

**JMH (Java Microbenchmark Harness)** is a JVM microbenchmarking framework. It manages warm-up, iterations, forks, and output consumption to curb common measurement errors. It is an **external library outside the JDK**, requiring JMH dependencies/plugins in your project before running; the code below illustrates benchmark structure.

### 6.1. Benchmark Comparing Access Orders

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class LocalityBench {
    @Param({"65536", "4194304"})
    public int size;

    private int[] values;
    private int[] sequential;
    private int[] shuffled;

    @Setup(Level.Trial)
    public void prepare() {
        values = new int[size];
        sequential = new int[size];
        shuffled = new int[size];

        for (int i = 0; i < size; i++) {
            values[i] = (i * 31) & 1023;
            sequential[i] = i;
            shuffled[i] = i;
        }
        Random rng = new Random(2026L);
        for (int i = size - 1; i > 0; i--) {
            int j = rng.nextInt(i + 1);
            int tmp = shuffled[i];
            shuffled[i] = shuffled[j];
            shuffled[j] = tmp;
        }
    }

    private long sum(int[] order) {
        long total = 0L;
        for (int i = 0; i < order.length; i++) {
            total += values[order[i]];
        }
        return total;
    }

    @Benchmark
    public long sequentialIndexed() {
        return sum(sequential);
    }

    @Benchmark
    public long shuffledIndexed() {
        return sum(shuffled);
    }
}
```

This design has several strengths:

- Both benchmarks call **the exact same method** `sum` over `size` elements, varying only `order`'s contents.
- `values` and both index arrays are created in `@Setup(Level.Trial)`, keeping shuffle time out of each timed measurement.
- `@Param` tests one case around **256 KiB of value data** and one around **16 MiB** (`int` = 4 bytes), excluding index arrays and overhead. This is not an exact "fits L1 / exceeds LLC" threshold for every CPU.
- JMH consumes the return value of `@Benchmark` methods via its harness, preventing dead-code elimination. Output equivalence should still be verified in a separate unit test.
- `Scope.Thread` isolates data per benchmark thread, avoiding mutable-input races. It **does not simulate** multiple threads competing for memory bandwidth in production.

If you want to measure **direct `values[]` access** without reading `order[]`, add a separate direct sequential-loop benchmark doing equivalent work, and **avoid attributing the entire gap purely to locality**. Keeping `order[]` provides a cleaner control for indirection count, though index-array overhead and dual-stream behavior remain present.

### 6.2. Variants That Should Be Measured Separately

| Variant | Deliberate change | What is tested |
|---|---|---|
| Sequential index vs. permutation | `order[]` contents | Impact of address pattern at equal compute volume. |
| Direct scan vs. sequential indexed scan | Presence of index array | Indirection cost, not just cache locality. |
| `int[]` vs. `List<Integer>` | Element type and layout | Combined boxing, pointers, GC, and locality. |
| AoS vs. SoA | Layout of accessed fields | Bytes touched, dereferences, conversion cost. |
| Full-table scan vs. tiled | Data reuse order | Temporal locality and working set. |
| Single-threaded vs. multi-threaded | Bandwidth contention and coherence | Scalability, contention, false sharing risk. |

Never collapse separate experiments into a blanket "prefetching is better" claim if each test changed multiple variables. State clearly what **causal factor is under test**.

## 7. Reading Results Properly: Time, Misses, and Bandwidth

An experiment report must separate **measured data** from **interpretation**. Recording template:

| Report column | Meaning | Notes |
|---|---|---|
| CPU/JDK/JVM/flags | Execution setup | Re-run when changing versions or hardware. |
| `size` and total bytes/working set | Test scale | Include index arrays, outputs, objects, metadata. |
| Time per invocation | ms/op in JMH | Same element count within parameter set. |
| Time per element | ns/element | Compute `ms/op × 10^6 / size`; never compare raw ms/op across differing sizes. |
| L1D and LLC misses by event | Counts on chosen counters | Quote exact event names and measurement scope. |
| Miss rate or MPKI | Same-scope ratio or misses per 1,000 instructions | Never divide counters from mismatched tiers. |
| Bandwidth, stalls | Memory-bound indicators | Draw conclusions only from reliable counters. |
| Allocation and GC | JVM runtime overhead | Use JFR/JMH GC profiler where needed. |
| Result verification | Equal per contract | Verify correct output before accepting optimizations. |

### 7.1. Hypothetical Interpretation Example

Suppose a **reliable, same-event-scope** measurement records:

| Hypothetical metric | Sequential | Permutation |
| --- | ---: | ---: |
| Elements processed | 4,194,304 | 4,194,304 |
| L1D accesses matching counter definition | 20,000,000 | 20,000,000 |
| L1D misses under same definition | 2,000,000 | 6,000,000 |
| L1D miss rate from rows above | 10% | 30% |

These are **fictional numbers for practicing interpretation**, not predictions for `LocalityBench` on any specific machine. They suggest the permutation suffers more L1 misses; yet they **do not prove time rose due to L1 misses alone**, as you must check elapsed time, L2/LLC, stall latency, throughput, and counter reliability.

Computing MPKI requires **retired instructions** over the exact same scope; never substitute L1D access counts for instruction counts. If your CPU or profiler lacks a matching event pair, **do not publish that miss rate**; report raw event counts and tool limitations instead.

### 7.2. A Low Miss Rate Can Mislead

Suppose Algorithm A reads 10 million elements performing one operation each; Algorithm B scans 100 million elements, hitting warm cache repeatedly. Algorithm B may show a lower miss rate thanks to reuse, **yet still run slower because it processes ten times as much work**.

Normalize comparisons per **unit of business work**: orders processed, entities updated, or data bytes analyzed — not merely total instructions or total cache references.

### 7.3. Distinguishing Bandwidth Saturation from Latency

When data is read sequentially, prefetching works smoothly, and the CPU keeps many requests in flight, the loop may become **memory-bandwidth bound**. Reducing certain miss types may not shrink runtime then.

When every `next` load waits on the prior node (pointer chasing), requests cannot overlap; the program can be **latency-bound** even while overall DRAM bandwidth stays low.

Before optimizing:

1. Check whether reads are independent or address-dependent.
2. Measure bandwidth and memory stalls/MLP where counters exist.
3. Verify whether the CPU stalls on memory or is compute/JIT-bound.
4. Test one small, reversible change at a time.

## 8. Working Set, Warm Cache, Cold Cache, and TLB

The **working set** is the data actually touched within a work interval. Allocated size **need not equal** working set: a 1 GB array might touch only 1 MB, whereas a join jumping across several small tables can exceed cache capacity.

Distinguish these regimes:

- **Warm cache:** data was accessed previously and remains resident in caches.
- **Cold cache:** accesses must fetch from farther tiers, depending on cache and page state.
- **Streaming:** reading a large dataset with little reuse; prefetching and bandwidth dominate.
- **Temporal reuse:** running multiple operations on a small block to keep data near the CPU.

You cannot reliably "flush CPU caches" with portable Java code before each benchmark; cache-cold setups are costly and platform-specific. Describe clearly what state the experiment actually measures instead of labeling freshly allocated arrays "cold cache."

### 8.1. TLB and Virtual Memory

CPUs translate virtual addresses to physical addresses. The **TLB** translation cache has finite capacity. When random accesses span many memory pages, **DTLB misses/page walks** can add latency partly independent of data cache misses.

For example, with 4 KiB pages and 4-byte `int`s, one page holds roughly **1,024 `int` values** in payload. Stepping by one page per read touches far more active pages than a contiguous scan. Actual page behavior still depends on the OS, allocator, huge pages, and layout; treat this as an intuitive model rather than an exact page count.

If DTLB misses spike, examine working set, stride, and work partitioning. Do not rush to enable huge pages or thread pinning without assessing cost, system privileges, and portability.

### 8.2. Small Datasets Do Not Prove Locality

A table with `N = 1024` can sit completely inside cache, revealing little about production workloads with millions of records. Measure across **a range of sizes**:

- Smaller than expected L1D (counting all active arrays).
- Larger than L1D, fitting inside L2/LLC.
- Larger than expected LLC.
- Representative of production scale and distributions.

Never treat nominal cache size as a guaranteed "effective capacity": competing processes, set-associative conflicts, shared core caches, and auxiliary structures all consume space.

## 9. Verifying a DOP Optimization: AoS, SoA, and ECS

Suppose input consists of one million records:

```java
record SensorSample(int sensorId, long measuredAt, int value,
                    boolean valid) {}

SensorSample[] samples = new SensorSample[1_000_000];
```

On standard Java 17, `SensorSample[]` holds **object references**, not inline structs. A loop summing `value` must read the reference array and dereference each object, inflating the working set and indirection count.

Test an SoA variant:

```java
int[] sensorIds = new int[count];
long[] measuredAt = new long[count];
int[] values = new int[count];
boolean[] valid = new boolean[count];

long total = 0L;
for (int i = 0; i < count; i++) {
    if (valid[i]) {
        total += values[i];
    }
}
```

SoA lets the computation over `valid` and `values` avoid touching other columns per iteration. Yet it brings trade-offs:

- **Correctness:** every column must stay row-aligned; deleting or sorting one column alone corrupts data.
- **Missing state:** `valid[i] = false` differs from a measured `values[i] = 0`; never erase that distinction.
- **Ownership:** mutable buffers must stay inside controlled snapshots or exclusive ownership, never exposed to surprise mutation.
- **Conversion cost:** converting millions of objects to SoA and back per request can let allocation/copying dwarf calculation time.
- **No guaranteed vectorization:** primitive arrays help, yet actual JIT/SIMD execution must be measured.

### 9.1. Dedicated Measurement Plan for AoS → SoA

| Step | Requirement |
|---|---|
| Baseline | Measure AoS loop, throughput, and allocations on standard dataset. |
| Variant | SoA with identical fields, types, row counts, branches, and logic. |
| Testing | Verify equivalence for `value = 0`, missing values, edge values, and every row key. |
| Separation | Measure `AoS → SoA` conversion separately from **post-conversion scan**. |
| Counters | L1D/LLC/TLB, memory stalls, bandwidth if events are reliable. |
| Full pipeline | Include serialization, GC, peak heap, and snapshot creation time. |
| Decision | Adopt only if full-pipeline improvements fit requirements without breaking contracts. |

### 9.2. ECS: Data Locality Depends on How the Engine Stores Components

In an **Entity Component System**, a system can iterate `Position` and `Velocity` over entities having both components. Dense chunks/archetypes aid sequential traversal, yet:

- Randomly accessing another entity's component by ID still triggers cache misses.
- Entities migrating between archetypes shift physical indices, requiring mapping updates.
- Component additions/removals can fragment chunks or trigger data copies.
- Two systems writing the same component need scheduling, partitioning, or double buffering.

Therefore, **never call ECS "cache-friendly" merely by pattern name**. Benchmark the **specific access paths**: which columns systems read/write, at what frequency, by which keys, and whether joins with external data occur.

### 9.3. Batching, SIMD, and Cache Misses Solve Different Problems

**Batching** cuts coordination overhead and can keep working data together. **SIMD** operates on multiple values in vector instructions where suitable. **Locality** cuts distant address jumps or boosts reuse; **prefetching** loads anticipated data ahead of time.

They can reinforce one another without being interchangeable:

- A batch job can still perform random accesses.
- A vectorizable SIMD loop can still be memory-bandwidth bound.
- A low-miss loop can still be slow due to compute, branches, or GC.
- Overly large batches can blow cache capacity and raise peak heap.
- Monetary data requires exact numeric types: never switch casually to `float` for vectorization.

## 10. Pitfalls That Skew Measurement Conclusions

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Dividing cache misses by retired instructions and calling it miss rate | That resembles MPKI/per-instruction rate, not same-tier access rate | Name metrics accurately; use matching denominators for miss rate. |
| Treating generic `cache-misses` as L1D misses | Event meaning varies by CPU/PMU | Check event descriptions; record CPU and exact counter name. |
| Comparing variants with different element counts | Unequal work volume | Use identical data; normalize to ns/element. |
| Comparing sequential scan against strided sampling skipping elements | Different totals and work | Use a permutation when every element must be read once. |
| Including shuffle setup inside a benchmark | Measures prep work rather than access cost | Prepare in `@Setup`; time conversion separately. |
| Timing one `System.nanoTime()` loop | JIT warm-up, CPU frequency, and cache noise skew results | Use JMH, multiple iterations/forks, and report spread. |
| Using tiny datasets | Data fits entirely inside cache | Test multiple sizes including realistic working sets. |
| Looking only at L1 misses, ignoring wall time | Misses may be hidden by fast L2 hits | Track ns/element, LLC, stalls/bandwidth. |
| Changing objects to primitives and traversal order at once | Cannot tell which change drove the difference | Isolate layout and order experiments. |
| Ignoring GC or allocations when converting to SoA | End-to-end latency may worsen | Measure conversion, peak heap, and GC. |
| Treating `perf stat` wrapping JMH as `@Benchmark`-body counters | Includes harness/JIT/warm-up | Profile within measurement phase and report scope. |
| Conflating TLB misses with data cache misses | Two separate subsystems and counters | Track DTLB misses separately from L1D/LLC. |
| Speedup gained by turning missing data into `0` | Violates business contract | Use validity bitmaps/`Optional` and test invariants. |

## 11. 8-Step Practical Workflow for Testing Hypotheses

1. **Define computation and success criteria.** E.g., "sum valid quantities across 4 million rows," exact output, and p95 below target.
2. **State invariants upfront.** Preserve data, units, `null` states, key mappings, and business ordering if required.
3. **Measure end-to-end baseline.** Latency, throughput, peak heap, GC; profile to pinpoint hotspots.
4. **Formulate a concrete hypothesis.** E.g., "indirect reads drive up cache/TLB misses once the working set exceeds LLC."
5. **Create a single-variable control.** Same types, math, and size; vary only read order or layout.
6. **Measure across layers.** JMH with warm-up and varied sizes; PMU counters where supported; identical CPU/JDK/flags.
7. **Evaluate results and rival hypotheses.** Misses, bandwidth, stalls, IPC, branches, allocations/GC; separate correlation from causation.
8. **Decide and re-verify in system.** Check correctness, conversion cost, full-pipeline latency, and stability across JVM/hardware updates.

### Experiment Log Template

```text
Hypothesis:
Transformation/output and invariants to preserve:
Suspected access path: sequential / stride / indexed / pointer:
Single controlled difference between baseline and variant:
Dataset size, rows, bytes, working set:
CPU, OS, JDK/JVM, GC, flags, thread count:
Warm-up, iterations, forks, and output consumption:
ms/op, ns/element, run distribution:
Exact counter event names; numerator/denominator:
L1D miss rate / LLC miss rate / MPKI (if measurable):
Memory stalls, bandwidth, DTLB misses (if supported):
Allocations, GC, peak heap, conversion cost:
Output verification; null, 0, overflow, boundary tests:
Supported conclusions; unproven claims:
Decision to keep/drop optimization and re-test triggers:
```

**Practice exercise.** A telemetry service receives one million records per minute shaped as `{deviceId, timestampMillis, reading?}`, where `reading?` may be missing and `0` is a valid reading. Data is used to compute sums, count valid measurements, and detect anomalous devices.

1. Formulate **two separate hypotheses**: (a) sequential SoA scanning beats permutation access; (b) SoA cuts overhead compared to `List<Sample>`. State clearly which results would falsify each hypothesis.
2. Design inputs and outputs preserving `deviceId`, timestamps, and missingness. List correctness tests before optimizing.
3. Write a JMH benchmark comparing sequential vs. permutation traversal ensuring each row is read once. Test sizes both smaller and larger than expected cache capacity.
4. Suppose a counter **for the same access scope** reports 12 million misses out of 80 million references: compute miss rate; given 600 million retired instructions, compute MPKI. Explain why the two metrics differ.
5. Propose how to collect L1D/LLC and DTLB counters on your target CPU/OS. Note what **cannot be concluded** from generic `cache-misses` alone.
6. Measure AoS-to-SoA conversion cost, GC, and peak heap separately. Give a case where SoA is faster in the compute loop yet slower end-to-end.
7. If the system adopts ECS, outline separate benchmarks for a system reading only `Position` and one performing random multi-entity lookups, distinguishing locality from SIMD.

**Conclusion:** cache miss rate is **one piece of evidence**, not the complete answer to performance. To test locality hypotheses rigorously, use **matched-scope numerators and denominators, equivalent workloads, repeated measurements, and verified outputs**. Sequential reads, SoA, ECS chunks, or batching can improve locality, yet every optimization must be measured on real CPUs/JVMs alongside bandwidth, latency, TLB, GC, and conversion costs. The DOP principle remains: **clarify data contracts and state first, then optimize from evidence.**
