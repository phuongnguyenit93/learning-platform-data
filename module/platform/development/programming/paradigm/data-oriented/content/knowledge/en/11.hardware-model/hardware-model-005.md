# Data Prefetching and Predictable Access Patterns

In **Data-Oriented Programming (DOP)**, the same computation can run significantly faster or slower depending on **the order in which data is read from memory**. A loop stepping sequentially through array elements can be favorable for the cache hierarchy and **data prefetching**, whereas a loop following scattered references on the heap often makes it hard to predict which address will be read next. This difference becomes important when the dataset is larger than the caches close to the CPU.

This topic belongs to the **Hardware Model** chapter of the `DATA_ORIENTED_PROGRAMMING` module. Data-centric thinking requires two things together: **expressing clear contracts and transformations with minimal shared mutable state**, while understanding **memory layout, locality, ECS, batch processing, and SIMD** to reason about performance in parts of the program that actually carry heavy load. You must never trade away correctness, numeric precision, or data ownership for prefetching.

After this lesson, you will be able to:

1. Explain how prefetching differs from CPU demand loads and from loading an entire dataset into RAM.
2. Recognize sequential, fixed-stride, blocked, indirect, and pointer-chasing access patterns.
3. Analyze the relationship between cache lines, memory latency, bandwidth, TLB, and concurrent outstanding memory accesses.
4. Write Java loops over primitive arrays, compare traversal orders, and preserve business contracts.
5. Know when SoA, ECS, batching, or SIMD makes access patterns more predictable, and how to measure to verify.

## 1. The CPU Usually Does Not Wait Until Data Is Needed to Look for Everything

A modern CPU has multiple memory layers with different latencies and capacities. Conceptual model:

```mermaid
flowchart LR
    Core["CPU core / load instruction"] --> L1["L1 cache"]
    L1 --> L2["L2 cache"]
    L2 --> LLC["Last-level cache / LLC"]
    LLC --> RAM["Main memory / DRAM"]
    PF["Hardware prefetcher"] -. "Predicts upcoming addresses" .-> L2
```

This is a **conceptual diagram**, not an exact depiction of every path or target cache level of a prefetch request on every architecture. Different processors can place prefetched data into different cache levels, operate multiple prefetchers in parallel, and use distinct optimization mechanisms.

When a program instruction requests a read from an address, the CPU looks for the data in the cache hierarchy. If it is not in a nearby level, it must fetch from farther levels; if it has to go down to DRAM, latency is typically significantly higher. Prefetching attempts to **bring the cache line of an address likely to be used in the future closer to the CPU before the read instruction actually needs it**.

In other words:

- **Demand load:** the program actually requests a value; data is loaded to satisfy that instruction.
- **Hardware prefetch:** the hardware observes the access stream and guesses the next cache lines, issuing read requests early.
- **Software prefetch:** code or the compiler emits a prefetch hint for an expected address; it may be honored or ignored depending on the platform.

Prefetching is a **speculative optimization technique**, not a guarantee that data is already present, not a guarantee of a cache hit, and it **does not change the semantics** of the computation. Incorrect prefetching can consume bandwidth and evict useful data from cache.

### 1.1. Cache Lines Matter More Than Individual Elements

Caches typically transfer data in **cache lines**, rather than moving just four bytes for every `int` read. A 64-byte line size is common on many modern CPUs, though **it is not a universal constant across all platforms**.

Example with a 64-byte cache line and an `int[]` array (4 bytes per element):

```text
One 64-byte cache line segment
+---------------------------------------------------------------+
| int 0 | int 1 | int 2 | ... | int 13 | int 14 | int 15       |
+---------------------------------------------------------------+
  4 B     4 B     4 B          4 B       4 B       4 B

Elements on the same line can be reused if the program reads sequentially.
```

If a loop reads `data[0]` then `data[1]` and continues, subsequent values may already reside in the loaded line. If it reads `data[0]` and jumps to `data[16]`, each access may fall on a different line (under appropriate alignment), leaving most transferred bytes unused immediately.

This is **spatial locality**. There is also **temporal locality**: reading the same data again while it still resides in cache.

### 1.2. Latency and Bandwidth Are Different Problems

- **Latency:** the time for an individual memory request to have its data served.
- **Bandwidth:** the amount of data that can be transferred per unit time when enough requests are in flight.
- **Algorithm throughput:** the amount of work completed per second, which is also bounded by arithmetic, branches, memory, and many other factors.

Prefetching can **hide part of the latency** by starting loads early. It does not create infinite DRAM bandwidth. When a loop is already saturating memory bandwidth, prefetching more aggressively may not help and can sometimes cause contention.

## 2. When Can Hardware Predict the Next Address?

Hardware prefetchers can recognize certain repetitive access forms, such as addresses advancing steadily across contiguous elements. Exact capabilities **depend on CPU microarchitecture, cache state, memory regions, and instruction streams**: there is no rule that every CPU will recognize every stride or every stream.

### 2.1. Sequential Streaming

```java
long sum = 0L;
for (int i = 0; i < values.length; i++) {
    sum += values[i];
}
```

If `values` is an `int[]`, elements are laid out contiguously by index. Read instructions follow an easily recognizable pattern:

```text
Index:    0  1  2  3  4  5  6  7  ...
Access:   ↑  ↑  ↑  ↑  ↑  ↑  ↑  ↑
Direction: ---------------------->
```

This pattern favors utilizing each cache line and can help hardware detect streams. However, for very small arrays that already fit in L1, prefetching offers no meaningful gain; for very large arrays, speed may be limited by bandwidth.

### 2.2. Fixed Stride

```java
long sampleSum = 0L;
for (int i = 0; i < values.length; i += 16) {
    sampleSum += values[i];
}
```

This has a stride of 16 elements, or about **64 bytes between selected elements** of `int[]`. Some prefetchers can recognize a constant stride, but if each line uses only a single `int`, **utilization of data brought into cache is low**. Being predictable **does not mean** a pattern is bandwidth-optimal.

The two loops in Sections 2.1 and 2.2 **do not perform the same computation** because the strided loop skips elements. They only illustrate which addresses are read. When benchmarking two layouts for **the same business task**, you must ensure the quantity and set of elements processed are equivalent.

### 2.3. Blocked / Tiled Access

If a computation reuses the same small segment multiple times, data can be partitioned into **blocks that fit the working set**. For example, matrix multiplication, convolutions, or image region scans are often optimized with tiling: load a block, perform multiple computations on that block, then move on.

Tiling improves **cache reuse** and sometimes makes read sequences more predictable. However, block size depends on the number of arrays involved, cache size, cache set conflicts, layout, thread count, and arithmetic. You should not take an "optimal block size" from another machine and treat it as a universal rule.

### 2.4. Indirect Access (*Indexed / Gather*)

```java
long sum = 0L;
for (int i = 0; i < indices.length; i++) {
    sum += values[indices[i]];
}
```

`indices[i]` could be `0, 1, 2, 3` or a near-random permutation such as `8, 1002, 5, 4096`. In the latter case, the address of reading `values[...]` is only known after loading the index element. If indices jump across distant regions, useful data per cache line drops and hardware may struggle to prefetch accurately.

**Having an index array does not automatically mean slow:** if `indices` follows a near-sequential sequence, the dataset is small enough to stay in cache, or multiple read requests can overlap, performance may still be good.

### 2.5. Pointer Chasing

```java
final class Node {
    int value;
    Node next;
}

long sum(Node head) {
    long total = 0L;
    for (Node p = head; p != null; p = p.next) {
        total += p.value;
    }
    return total;
}
```

At each step, the CPU typically must read `p.next` to learn **the address of the next node**. That is a **data dependency chain**; hardware has difficulty accurately predicting the next target if nodes are irregularly distributed. Even an *out-of-order* CPU is constrained when the second load depends on the result of the first load.

In Java, `LinkedList` is a classic example of a node-linked structure; iterating with an iterator does not turn its nodes into a contiguous primitive array. Still, if the list is small and already resides in cache, the practical difference may be negligible.

## 3. Predictable, Prefetchable, or Parallelizable?

These three properties are related but **not identical**:

| Capability | Question | Example |
| --- | --- | --- |
| **Address predictability** | Does the CPU know or infer the next read address? | `a[i], a[i+1]` is more favorable than `nodes[nodes[i].next]`. |
| **Timely prefetching** | Is there enough time between issuing the load and actually using the data? | Long streams give more opportunity; short streams may finish before prefetch pays off. |
| **Independent memory ops** | Can multiple read requests be issued concurrently without waiting on each other? | Reading two arrays `a[i]` and `b[i]` can be independent; chasing `next` is dependent. |

A CPU can use **memory-level parallelism (MLP)** to keep multiple outstanding memory accesses in flight simultaneously. A loop with multiple independent reads can sometimes hide latency better than a dependent pointer chain, even without perfect hardware prefetching.

Conversely, issuing too many prefetch requests has limits: tracking resources for outstanding memory requests, queues, cache capacity, and bandwidth are finite. Prefetching does not eliminate those limits.

### Distinguishing from Branch Prediction

*Branch prediction* predicts the direction of control-flow branches (`if`, loops). *Data prefetching* predicts **which data addresses will be loaded**. A loop with easily predictable branches can still access data randomly; a branchless loop can still chase scattered pointers. When measuring performance, identify the true bottleneck and avoid equating "branchless" with "cache-friendly."

## 4. Data Structures Determine How Predictable Reads Are

### 4.1. Primitive Arrays vs. Reference Arrays

```java
int[] quantities = {2, 4, 1, 5};
Integer[] boxed = {2, 4, 1, 5};
```

With `int[]`, each `int` is stored directly inside the array. With `Integer[]`, slots in the array hold references to `Integer` objects; values must be read through references and may require unboxing. This layout creates the risk of **pointer chasing or scattered heap accesses**, although JVM optimizers can sometimes eliminate unobservable overhead.

An important distinction in Java: `record Particle(float x, float y)` placed in `Particle[]` **does not become a C-style inline array of structs by default**. This Java array stores references to `Particle` objects. When numeric values genuinely need to be contiguous, `float[]` or `double[]` is a much more controllable representation.

### 4.2. Array of Structures (AoS) and Structure of Arrays (SoA)

Suppose a simulation system stores positions `x`, `y` and velocities `vx`, `vy` for each entity.

**Logical AoS:**

```java
record Particle(float x, float y, float vx, float vy) {}
Particle[] particles = new Particle[10_000];
// Each element of Particle[] is a reference in standard Java.
```

**SoA using primitive arrays:**

```java
float[] x  = new float[10_000];
float[] y  = new float[10_000];
float[] vx = new float[10_000];
float[] vy = new float[10_000];

for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * 0.016f;
    y[i] += vy[i] * 0.016f;
}
```

If only updating coordinates, the SoA version scans contiguous array streams with addresses simply computed from index `i`. This **can** benefit caching, prefetching, and vectorization. Still, SoA does not always win: when each operation needs every attribute of an entity, an entity-grouped organization may enjoy better locality. You must also measure conversion costs and keep indices synchronized across columns.

### 4.3. ECS: Grouping Data to Be Processed

In an **Entity Component System (ECS)**, a system might read only `Position` and `Velocity`. When needed components are stored in dense groups (*dense chunks/archetype tables*), the system can scan those groups relatively sequentially instead of looking up each entity across disparate structures.

However, **ECS does not automatically guarantee cache hits or hardware prefetching**. Specific engine layout, component count, structural changes between frames, chunk density, and cross-entity lookups all matter. A system that frequently looks up another entity's components by random ID can still encounter hard-to-predict reads.

### 4.4. Batch Processing to Reduce Back-and-Forth Across Memory Regions

Instead of reading one record from a database, computing a little, and querying a related record again, you can:

1. Project only the needed fields and decode them at the I/O boundary.
2. Group a batch of records sharing the same transformation.
3. Normalize and join relationships by index before entering the hot computation loop.
4. Store key numeric columns in arrays or buffers with clear ownership.
5. Scan sequentially chunk by chunk and emit results only after the chunk's data is validated.

This approach can reduce I/O round-trips, reduce pointer chasing, and improve locality. However, buffering overly large batches in RAM can trigger GC pressure, **backpressure**, latency spikes, and inability to handle late-arriving data. You must bound memory usage and publication latency.

## 5. Traversal Order Matters Even When Data Does Not Change

You do not always have to change representation to benefit from sequential access. Consider a 1D array used as a 2D matrix in **row-major** convention:

```java
int rows = 512;
int columns = 256;
int[] matrix = new int[Math.multiplyExact(rows, columns)];
// Assume values have been initialized according to the contract.

long sumByRows = 0L;
for (int row = 0; row < rows; row++) {
    for (int col = 0; col < columns; col++) {
        sumByRows += matrix[row * columns + col];
    }
}

long sumByColumns = 0L;
for (int col = 0; col < columns; col++) {
    for (int row = 0; row < rows; row++) {
        sumByColumns += matrix[row * columns + col];
    }
}

System.out.println(sumByRows == sumByColumns); // true.
```

Both loops read **the exact same set of elements** and accumulate into a `long`, but in two orders:

- **By rows:** `matrix[0]`, `matrix[1]`, `matrix[2]`, ... then the next row; nearly contiguous accesses.
- **By columns:** `matrix[0]`, `matrix[columns]`, `matrix[2 * columns]`, ...; jumping an entire row after each read.

With `columns = 256`, the column stride here is roughly **1,024 bytes between two consecutive `int` reads**. It may utilize cache lines less effectively in some working configurations. Loop interchange is often a simple optimization **if the operations are independent or the calculation remains valid under reordering**.

**Be careful with non-commutative operations:** never reorder updates arbitrarily if there are read-write dependencies, floating-point calculations requiring deterministic summation order, or operations with side effects. For overflow-checked integer sums, changing traversal order does not change the mathematical value; for floating-point numbers, changing addition order can produce slightly different results due to rounding error.

Java's `int[][]` is an **array of arrays**; each row is an independent array object, with no guarantee that the whole matrix occupies one contiguous block like a flat `int[]`. When choosing a 2D representation, distinguish layout and reference indirection costs.

## 6. Complete Java 17 Example: Same Data, Two Access Orders

Let us model a batch containing `quantity` and `unitPriceVnd` for order lines. The goal is to compute the total amount in VND. The processing core fetches no new data from caches or databases, does not mutate inputs, and may traverse in any order **as long as it is a valid permutation of all rows**.

Contract requirements:

1. `quantity` is a non-negative integer; `unitPriceVnd` is a non-negative integer, both in well-defined meaningful units.
2. Both columns have the same length; index `i` across both columns refers to **the same business row**.
3. The traversal order list contains every index from `0` to `N-1` **exactly once**, without skipping or duplicating rows.
4. Compute totals using overflow-checked multiplication and addition without converting to floating-point.
5. The processing step operates on an **owned snapshot**, observing no mid-flight mutations.

Code:

```java
import java.util.Arrays;
import java.util.Objects;
import java.util.Random;

public final class PredictableAccessDemo {
    static final class PriceBatch {
        private final int[] quantities;
        private final long[] unitPricesVnd;

        private PriceBatch(int[] quantities, long[] unitPricesVnd) {
            this.quantities = quantities;
            this.unitPricesVnd = unitPricesVnd;
        }

        static PriceBatch snapshot(int[] rawQuantities, long[] rawPrices) {
            Objects.requireNonNull(rawQuantities, "quantities");
            Objects.requireNonNull(rawPrices, "unitPricesVnd");
            if (rawQuantities.length != rawPrices.length) {
                throw new IllegalArgumentException("Two columns have different lengths");
            }
            // Copy at the ownership boundary; caller retains originals.
            int[] q = rawQuantities.clone();
            long[] p = rawPrices.clone();
            for (int i = 0; i < q.length; i++) {
                if (q[i] < 0 || p[i] < 0) {
                    throw new IllegalArgumentException(
                        "Negative quantity or price at row " + i);
                }
            }
            return new PriceBatch(q, p);
        }

        int size() {
            return quantities.length;
        }

        long sumByPermutation(int[] externalOrder) {
            Objects.requireNonNull(externalOrder, "order");
            int[] order = externalOrder.clone();  // Order snapshot.
            checkPermutation(order, size());      // Exclude from core benchmark.

            long totalVnd = 0L;
            for (int i = 0; i < order.length; i++) {
                int row = order[i];
                long amount = Math.multiplyExact(
                    (long) quantities[row], unitPricesVnd[row]);
                totalVnd = Math.addExact(totalVnd, amount);
            }
            return totalVnd;
        }
    }

    static void checkPermutation(int[] order, int size) {
        if (order.length != size) {
            throw new IllegalArgumentException("Row count mismatch");
        }
        boolean[] seen = new boolean[size];
        for (int row : order) {
            if (row < 0 || row >= size || seen[row]) {
                throw new IllegalArgumentException(
                    "Index out of bounds or duplicated: " + row);
            }
            seen[row] = true;
        }
    }

    static int[] sequentialOrder(int n) {
        int[] order = new int[n];
        for (int i = 0; i < n; i++) order[i] = i;
        return order;
    }

    static int[] shuffledOrder(int n, long seed) {
        int[] order = sequentialOrder(n);
        Random random = new Random(seed);
        for (int i = n - 1; i > 0; i--) {
            int j = random.nextInt(i + 1);
            int old = order[i];
            order[i] = order[j];
            order[j] = old;
        }
        return order;
    }

    public static void main(String[] args) {
        int[] quantity = {2, 3, 1, 4};
        long[] price = {5_000L, 12_000L, 7_000L, 3_000L};
        PriceBatch batch = PriceBatch.snapshot(quantity, price);

        int[] sequential = sequentialOrder(batch.size());
        int[] reordered = {2, 0, 3, 1};
        long a = batch.sumByPermutation(sequential);
        long b = batch.sumByPermutation(reordered);
        if (a != 65_000L || b != a) {
            throw new AssertionError("Incorrect total amount");
        }
        System.out.println("Total: " + a + " VND"); // 65000 VND.

        quantity[0] = 99; // Mutating source does not alter snapshot.
        if (batch.sumByPermutation(sequential) != 65_000L) {
            throw new AssertionError("Snapshot was mutated unexpectedly");
        }
    }
}
```

In the small sample, both orders produce **65,000 VND**. On very large batches, if `shuffledOrder` is prepared as a pseudorandom permutation, accesses to `quantities[row]` and `unitPricesVnd[row]` may scatter across more cache lines than sequential order. That is a **hypothesis to measure**, not a conclusion that random order is always slower by a specific percentage.

**Why use the same `sumByPermutation` method for both cases?** Because it keeps the exact same operations and value lookups, changing only the index sequence. However, the method also **clones and validates** the index array. When benchmarking pure access cost, permutation generation, cloning, and validation must be moved **outside the timed region** under a safe internal contract, using the exact same computation core for both. You must not compare a validated loop against an unvalidated loop and attribute all the difference to prefetching.

In real code, a requirement to process individual order lines in strict order may **prohibit** randomizing traversal. The comparison here is only meaningful because summing non-negative numbers with overflow checks over the same set of rows yields the same result. For time-ordered state updates, event order may be part of the contract.

## 7. When Should You Actively Software Prefetch?

Sometimes the program knows an upcoming address before the CPU can infer it. Certain languages, compilers, and architectures support **prefetch hint instructions**. Pattern:

```text
Loop at position i:
    prefetch hint for data expected at i + d
    compute on data at i
```

The distance `d` depends on per-iteration processing time, memory latency, element size, and how many outstanding memory requests can be in flight. A hint too close may **arrive late**; too far may **evict cache entries before they are needed** or pull in data that is never used.

Cases worth considering:

- Very long loops over large datasets where a profiler reveals significant cache misses.
- Upcoming addresses are **known early by program logic**, yet hard for hardware prefetchers to predict.
- Enough independent work exists to hide load latency.
- The library or platform exposes an explicit, meaningful API, verified on the deployment CPU/JDK.

Cases where you usually **should not** intervene:

- Sequential arrays that hardware prefetching already handles well.
- Small working sets that fit in cache.
- Loops bound by compute, synchronization locks, or saturated bandwidth.
- Code needing high portability when prefetch mechanisms exist only on one hardware target.
- Without benchmarks proving an access-latency bottleneck.

**Standard Java 17 has no universal Java SE `prefetch(array, index)` method guaranteed to emit prefetch instructions on every JVM.** The JIT may optimize loops on its own. Using specialized APIs/JNI or native libraries incurs call overhead, memory safety considerations, and compatibility constraints. Do not invent a dummy `prefetch` call and assume the CPU executes it.

## 8. When Data Gets Very Large: TLB, Memory Pages, and NUMA

Prefetching is not only about data caches. Application addresses are **virtual addresses**; hardware must translate them to physical addresses via page tables, cached in the **TLB** (*Translation Lookaside Buffer*).

If a loop jumps across many memory pages unpredictably, in addition to cache misses it can increase **TLB misses**. Contiguous access typically reuses multiple values within a single page and limits how many pages are active over a short interval.

On multi-socket servers or **NUMA** architectures, fetching data can also depend on whether a memory page resides on the local node or a remote node relative to the thread's CPU. For very large or multi-threaded batches, work partitioning and memory allocation placement can matter more than an individual prefetch hint.

Still, do not blame every slowdown on TLB or NUMA. Measure page walks, cache misses, bandwidth, and actual thread placement with platform-appropriate profilers/counters. Whether huge pages, thread pinning, or NUMA-aware allocation help is a system-level decision requiring testing, not a default optimization for every program.

## 9. Predictable Data Does Not Mean Data Must Be Mutated In Place

In DOP, boundaries between **storage, processing, and state** must remain clear. Switching to primitive arrays for better prefetching does not mean every function may mutate its input arrays:

- **Immutable or privately owned snapshots** can be scanned sequentially across multiple stages without unexpected concurrent modifications.
- In hot loops, **localized** mutation on exclusively owned buffers may be appropriate and avoid repeated allocations.
- If two systems concurrently read and write buffers, you need scheduling, synchronization, partitioning, or **double buffering** where appropriate.
- When data comes from multiple sources, validate keys, versions, units, and consistency **before** building columns for computation.

For example, `quantity[i]` and `unitPriceVnd[i]` form a valid row only when both arrays are aligned by **the same row key**. Sorting one array without sorting the other can make the multiplication very fast while producing **completely wrong results**. Speed never compensates for breaking a contract.

### Prefetch and SIMD Do Not Replace Each Other

**SIMD** processes multiple elements via vector instructions when software, JIT, and hardware allow it. **Prefetch** attempts to bring data into cache before it is needed. They can complement each other, but they solve two different problems: one addresses **grouped compute throughput**, the other addresses **data access latency**.

A sequential read loop with calculation dependencies or complex error handling may not vectorize. Conversely, a vectorized loop over huge data can still be bandwidth-bound. In Java, verify what the JIT actually compiles or inspect benchmark results rather than inferring from array syntax.

## 10. How to Measure Without Misattributing Every Gain to Prefetching

### 10.1. Designing a Fair Comparison

When measuring sequential vs. random access on the same two columns:

1. Prepare **the exact same input data** and ensure random order is a true permutation, neither duplicating nor skipping rows.
2. Keep **the same operations** and overflow/missing-value handling policies.
3. Generate and validate `indices` before benchmarking; do not let shuffling time skew results.
4. Test multiple data sizes: smaller than cache, roughly cache-sized, and larger than cache.
5. Measure multiple iterations after warmup so the JIT stabilizes; prevent dead-code elimination by consuming the result.
6. Observe **throughput, latency, allocation, GC, and bandwidth utilization**; if hardware supports it, also inspect cache/TLB misses and prefetch metrics.
7. Run under comparable CPU/JDK conditions and repeat on the intended deployment environment.

**JMH** is typically appropriate for JVM microbenchmarks. However, hardware event counters depend on CPU, OS, and tooling; not every machine exposes a readable "prefetch hit" counter or defines it identically.

### 10.2. Sources of Noise

| Factor | Why Does It Mislead Conclusions? |
| --- | --- |
| Dataset fits in L1/L2 | Both access patterns hit cache; does not reflect DRAM scenarios. |
| Initializing data immediately before measurement | Cache is still warm or first iteration suffers page faults. |
| Comparing different operations | Difference stems from arithmetic/branches rather than layout alone. |
| Shuffling inside the timed region | Measures permutation generation rather than just access. |
| Sum result unused | JIT may optimize away part or all of the work. |
| Running a single iteration | Unwarmed JIT, OS noise, and GC distortion. |
| Multiple threads sharing bandwidth | Bandwidth/NUMA limits may mask locality benefits. |
| Changing `Integer[]` to `int[]` while also changing the algorithm | Cannot isolate boxing, layout, and traversal order effects. |
| Comparing `int[]` with `List<Integer>` at different logical sizes | Benchmarks do not perform the same amount of work. |

### 10.3. Interpreting Results

- If sequential is faster once the dataset exceeds cache, **possible causes include** better cache line utilization, fewer TLB misses, easier prefetching, and greater memory-level parallelism.
- If results are nearly equal, data may already fit in cache, hardware may handle both well, or the loop may be compute-bound.
- If an optimization adds array creation/conversion such that the end-to-end pipeline becomes slower, it fails the user goal even if a local microbenchmark looks good.
- If speed increases while numbers become wrong or determinism is lost, the optimization is unacceptable.

**You cannot conclude "prefetching yielded X%" from a single elapsed-time number alone.** Attributing cause requires controlled experiments and profiler/counter evidence.

## 11. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Thinking prefetch loads the entire dataset into RAM | Misjudges cache and DRAM latency | Understand prefetch as hinting/proactively bringing cache lines into cache ahead of use. |
| Thinking strided access is always fast because it is "regular" | Each cache line uses only a few bytes | Measure line utilization and working set; reconsider layout. |
| Assuming `int[]` guarantees SIMD | JIT may not vectorize the loop | Rely on benchmarks and target JIT/CPU inspection. |
| Using a linked list for large arithmetic scans | Pointer-chasing load chains hide latency poorly | Consider primitive arrays or dense buffers. |
| Changing traversal order when operations are order-dependent | Business results change | Establish commutativity/dependencies before reordering. |
| Treating a Java record array as an inline struct array | Misjudges physical layout | Understand reference arrays and use primitive arrays when needed. |
| Optimizing only the loop while ignoring normalization/boxing/copying | Overall pipeline becomes slower | Measure end-to-end and separate conversion costs. |
| Converting currency to `float[]` to "make SIMD easier" | Precision loss and reconciliation errors | Keep overflow-checked integer or decimal representations. |
| Sorting only one column in SoA | Price and quantity no longer match the same row | Apply the same permutation using consistent keys or indices. |
| Issuing manual prefetch too far ahead | Cache pollution, wasted bandwidth | Only test when a profiler shows a bottleneck and the platform supports it. |
| Ignoring TLB/NUMA on very large datasets | Optimizing the wrong bottleneck | Measure cache/TLB/bandwidth and memory placement first. |

## 12. Checklist Before Optimizing Access Patterns

```text
Data contract, units, and precision that must be preserved:
Data volume: element count, bytes, number of streams, working set:
Data state: immutable snapshot or exclusively owned buffer:
Read pattern: sequential / strided / blocked / indirect / pointer chasing:
Cache line size and useful bytes per line (estimate):
Cache/TLB miss cost relative to arithmetic and I/O:
Number of independent loads vs. address-dependent chains:
Is data read again soon enough to benefit from temporal locality:
Does changing layout increase copy/boxing/gather costs elsewhere:
Does changing order break correctness, business ordering, or float rounding:
Can SoA/ECS chunks, batching, or tiling be applied cleanly:
Do target SIMD/JIT and hardware support this loop shape:
Benchmark: same data, warmup, multiple sizes, setup excluded:
Track throughput, latency, allocation/GC, bandwidth, cache/TLB:
Measured full pipeline and tested output before/after optimization:
```

**Practical Exercise.** A simulation application has one million entities, each with `positionX`, `positionY`, `velocityX`, `velocityY`, and `entityId`. One system uses an object array `Particle[]`, and another uses `float[]` columns. Do the following:

1. Write position update loops in ascending order and by an index permutation; require the final results to **match per `entityId`** assuming each entity is updated once with no inter-entity dependencies.
2. Explain which access pattern is more favorable for hardware prefetching, and why a Java record array differs from true SoA.
3. Assume a 64-byte cache line and 4-byte `float`: estimate the maximum number of values one line can hold, and state the limits of that estimate.
4. Plan a JMH benchmark across sizes from smaller than cache to larger than cache, separating permutation preparation from processing time.
5. Extend to two ECS systems both reading/writing `Position`, and propose an update schedule or double buffering ensuring no unintended read-write interference.
6. State cases where random access remains acceptable and when you should not convert all data to SoA.

**Conclusion:** Data prefetching delivers value when a program has **sufficiently predictable access patterns, enough work ahead, and memory latency is a bottleneck**. Sequential traversal, blocking, and organizing data around the operations that process it generally favor caches, TLBs, and memory-level parallelism over unpredictable dependent chains. Yet prefetching is not magic: a sound DOP system must first preserve **contracts, row alignment, and ownership**, then use profilers and benchmarks to decide when to adopt SoA, ECS, batching, or SIMD.
