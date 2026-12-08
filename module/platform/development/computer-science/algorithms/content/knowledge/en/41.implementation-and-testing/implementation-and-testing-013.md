# Measuring Time, Memory, and Separating Data-Preparation Costs

When comparing two algorithms, the question **"which algorithm is faster and uses less memory?"** is meaningful only if we know **which phases were measured**, **whether inputs were equivalent**, **how the execution environment behaved**, and **what each unit represents**. A query-fast algorithm requiring expensive index construction can lose to direct scanning on a single query; an approach with low final heap usage need not have low **peak memory**; and a single Java run can be heavily skewed by JIT compilation, GC, CPU caches, and OS scheduling.

This lesson belongs to **Implementation and Testing** in **Computer Science Algorithms**, covering **Measuring Time, Memory, and Separating Data-Preparation Costs**. The goal is designing **reproducible, fair, explainable** measurements rather than reading one nanosecond number and jumping to conclusions.

We distinguish four measurement scopes:
1. **Data preparation:** generating/reading input, parsing, cloning, validating, normalizing, and generating query batches.
2. **Preprocessing / structure construction:** sorting, coordinate compression, building prefix sums, indices, graph adjacency lists, sieves, DP tables, caches.
3. **Query execution / algorithm kernel:** running the exact same query batch on an already-built structure, isolated from build cost.
4. **End-to-end:** from raw input to final result, encompassing all work a real user pays.

The lesson contrasts **direct range scanning** and **prefix sums** to illustrate cost separation, featuring a **standalone Java 17 program** with deterministic stdout, actual timings written separately to stderr since they vary by machine, per-query oracle verification, and checklists for contests, libraries, backends, and benchmarks.

## 1. Defining Exactly What Is Measured

A typical pipeline follows:

~~~text
raw input
   |
   v
load / parse / generate / normalize / copy / validate
   |                          T_prep
   v
build index / preprocessing / allocate data structures
   |                          T_build
   v
run Q queries / compute answer
   |                          T_query
   v
format / serialize / write result
                              T_output
~~~

For a single pass, the conceptual equation is:

\[
T_{\mathrm{total}}
\approx T_{\mathrm{prep}}+T_{\mathrm{build}}+
T_{\mathrm{query}}+T_{\mathrm{output}}+T_{\mathrm{overhead}}.
\]

The **approximation** matters: phases can overlap in parallel pipelines, background work like GC cannot always be pinned cleanly to one phase, and the sum of **medians of separately measured phases** does not necessarily equal the median of an **independent end-to-end** measurement.

**Ask before measuring:**
- Are we comparing **one query**, **100,000 queries**, or the full file-to-output run?
- Is input already in RAM or read from disk/network?
- Can the index persist across requests, or must it rebuild per request?
- Does building run at startup, on data updates, or before every query?
- How is the answer consumed so the compiler cannot eliminate the work?
- Are we measuring **wall-clock latency**, **CPU time**, **throughput**, **allocations**, **retained heap**, or **peak RSS**?

Omitting scope flips conclusions. Saying "prefix sums answer faster than scanning" can be true for **query-only** yet false for **single-query end-to-end**.

## 2. Standard Example: Range Sums via Scan vs. Prefix Sums

Given integer array `a` of length n and q half-open range sum queries `[l,r)` covering indices l,l+1,...,r−1.

**Method A — direct scan per query:**

~~~text
rangeSumScan(a,l,r):
    sum=0
    for i in [l,r):
        sum += a[i]
    return sum
~~~

Virtually no preprocessing; each query takes \(O(r-l)\). Total time across q queries:

\[
T_A=O\left(n_{\mathrm{load}}+\sum_{j=1}^q(r_j-l_j)\right).
\]

Here \(n_{\mathrm{load}}\) denotes loading/preparation if applicable; in **query-only** after input is ready, cost is the total span of queried elements.

**Method B — prefix sums:**

~~~text
prefix[0]=0
prefix[i+1]=prefix[i]+a[i]

rangeSumPrefix(prefix,l,r):
    return prefix[r]-prefix[l]
~~~

Builds the index in \(O(n)\) time and O(n) extra space; each query takes \(O(1)\). When all queries read **the same immutable array**:

\[
T_B=O(n+q).
\]

Neither method is **universally better**. At n=100,000 with one 10-element query, scanning 10 elements beats building 100,001 prefix entries. With 100,000 queries averaging 1,000 elements on one array, building prefix sums once pays off enormously. This is a statement about **operation counts under the cost model**, not an absolute wall-clock promise across all hardware.

### 2.1. Break-Even Formula

Let:
- \(B\): actual prefix build cost in consistent time units;
- \(s\): average time of one scan query;
- \(f\): average time of one prefix query;
- \(q\): query count on one input version.

Considering only build + query:

\[
T_A(q)\approx q\,s,\quad
T_B(q)\approx B+q\,f.
\]

When \(s>f\), prefix becomes advantageous under this approximate model when:

\[
\boxed{q>\frac{B}{s-f}}.
\]

If \(s\le f\), the model gives no positive break-even point for prefix. **Estimate B,s,f only via controlled measurements** or validated cost models; plugging in one noisy single-run nanosecond count for \(B\) is unreliable.

**When input mutates:** a prefix snapshot no longer fits; if every query sees an update requiring a rebuild, total cost changes. Fenwick or segment trees support updates and range queries with O(log n) and different memory trade-offs. Analyze **the query-to-update ratio** rather than treating all workloads identically.

## 3. Data Preparation Costs: Measure Separately and Fairly

"Preparation" can include:
- Creating arrays, seeded pseudo-random data generation;
- Reading files, parsing JSON/CSV/binary, decompression;
- Building graphs from edge lists, normalizing indices, deduplicating edges;
- Cloning inputs to preserve non-mutation contracts;
- Generating query lists, shuffling, filtering valid cases;
- Converting `List<Integer>` to `int[]`, or strings to chars/code points;
- Sorting, coordinate compression, key-to-ID mapping;
- Initializing buffers, thread pools, connections, object caches.

Decide which steps are **shared preparation for all algorithms** and which are **algorithm-specific preprocessing**. Never exclude **algorithm A's sort** from timing while including **algorithm B's index build**, biasing end-to-end comparisons toward A.

**Two distinct yet valid questions:**

1. *Query-only:* given prepared data and index, how fast is a query batch?
2. *End-to-end:* starting from unstructured data through final answers, including index construction, how long does it take?

Query-only numbers cannot substitute for end-to-end numbers. **Name the two measurements separately** instead of lumping both under "algorithm runtime."

### 3.1. Preparation Must Not Introduce Bias

Suppose A expects a sorted array while B runs on an unsorted array. Passing A a pre-sorted array without charging sort time breaks pipeline equivalence.

If both methods share an **immutable normalized input** by contract, measuring build/query separately is fair because shared prep is declared. If the user contract starts from raw input, measure **the full pipeline** or clearly document what was excluded.

**For mutating benchmarks:** each method must receive equivalent input copies before every trial. Never let an in-place sort/mutation alter the array handed to the next method. Clone deliberately and charge cloning either to setup or to the pipeline per contract, stating it explicitly.

## 4. Using `System.nanoTime()` Properly

Java provides:

~~~java
long start = System.nanoTime();
doWork();
long elapsedNanos = System.nanoTime() - start;
~~~

`System.nanoTime()` measures **elapsed intervals** within the same JVM. Its absolute value is not a Unix timestamp and never indicates wall time of day. Displaying **nanosecond** units does not mean the hardware timer has **1 ns absolute accuracy**.

**Do not use `System.currentTimeMillis()` for short benchmarks:** wall-clock time can jump on clock sync/adjustments and typically has coarser resolution. `nanoTime()` measures **elapsed wall time**, including OS preemption, lock contention, GC pauses, and I/O blocking.

**Three distinct time metrics:**

| Metric | What It Answers | What It Does Not Imply |
| --- | --- | --- |
| Wall-clock / elapsed | How long the user waited from start to finish | Not solely CPU time |
| Thread CPU time | CPU time consumed by one thread | Excludes other worker threads |
| Process CPU time | Total CPU time across all process threads | Not user-perceived wait time |

In multithreaded runs, process CPU time can **exceed** wall-clock time because multiple cores execute simultaneously. A thread blocked on I/O gains wall time without gaining CPU time. `ThreadMXBean` can report CPU time **when supported and enabled by the JVM**, though it does not automatically cover the entire process; use proper profilers for deep analysis.

## 5. JIT, Warm-Up, Tiered Compilation, and Dead-Code Elimination

Java code rarely runs at steady speed on its first execution. As the JVM runs, JIT compilers may:
- Compile hot bytecode to native machine code;
- Inline methods;
- Optimize loops and hoist bounds checks;
- Specialize for observed branch profiles;
- Trigger GC/cache shifts as allocations grow.

Measuring once from cold startup and declaring A "3× faster" is rarely reliable.

**Warm-up** runs the workload before timed trials to establish JIT profiles and reduce compilation noise. Warm-up does not guarantee every JIT tier has stabilized; rigorous comparisons use multiple independent **JVM forks**, many iterations, and variance reporting.

### 5.1. Risk of Dead-Code Elimination

Flawed benchmark:

~~~java
long t = System.nanoTime();
for (int i = 0; i < 100000; i++) {
    somePureComputation(i); // result discarded
}
long elapsed = System.nanoTime() - t;
~~~

If results are never observed, the JVM can eliminate or drastically simplify the computation, measuring an **optimized-away loop** instead of the algorithm.

In the demo, query results feed a **checksum**, get verified against an oracle, and write to a **`volatile` sink** so results stay observable. This lowers dead-code elimination risk, yet still **does not guarantee** microbenchmarks are immune to all compiler optimizations. For serious nanosecond-level microbenchmarks, **JMH** is far preferable to hand-rolled `nanoTime()` loops because it manages warm-up, forks, benchmark state, and blackholes properly.

### 5.2. Batching Multiple Repetitions per Sample

When a single query takes only nanoseconds, timer invocation overhead can rival or exceed the work itself. Time a **sufficiently large batch**:

~~~text
start = nanoTime()
repeat R times:
    process all Q queries
elapsed = nanoTime() - start
average_approx = elapsed / (R * Q)
~~~

`average_approx` is a **batch mean**, not per-request latency percentiles, nor does it capture production queueing, locks, or GC unless modeled.

Batches still exhibit cache/JIT effects; choose realistic workloads, gather enough samples, and never print to console **inside** timed regions. Console I/O is far costlier and noisier than small computations.

## 6. Running Multiple Trials, Medians, and Honest Percentiles

A straightforward protocol:
1. Build fixed, seeded inputs and queries.
2. Verify correctness before timing.
3. Warm up both A and B.
4. Measure multiple independent trials; **alternate A/B order** to reduce thermal/cache/JIT ordering bias.
5. Report raw samples, median/p50, min, and an appropriate high percentile.
6. For statistical claims, increase sample counts and use confidence intervals or multiple JVM forks.

**Median/p50** is the middle sorted sample, more resistant to outliers than the mean. **p95** depends on sample count and percentile definition; with **only 7 samples**, nearest-rank p95 is essentially **the max** and must never be mistaken for a stable production p95 estimate.

**Interpret numbers in context:** if A's median is 8 ms and B's is 7.9 ms with ±2 ms variance, never claim "B is faster." Increase sample size, inspect datasets and GC/JIT behavior, and set practical significance thresholds.

### 6.1. Factors Hurting Trial Reproducibility

| Factor | Impact | Control or Disclosure |
| --- | --- | --- |
| JIT compilation | Early trials run slower | Warm-up, multiple JVM forks |
| GC | Pauses and heap footprint fluctuate | Log collector/heap, GC logs/JFR |
| CPU scaling / thermal | Clock frequencies shift | Quiet host, interleaved trials |
| OS scheduling | Threads get preempted | Repeated trials, stable environment |
| Data distribution | Branching/caches/range lengths vary | Fixed seeds, histograms, identical inputs |
| Order bias | Later runs inherit warm caches | Alternate or balance execution order |
| Allocations | Memory pressure/GC differ | Measure allocation and retained heap separately |
| Dead-code elimination | Work vanishes | Checksums / blackholes / JMH |
| I/O / serialization | Masks algorithm cost | Measure end-to-end and kernel separately |
| JVM flags / JDK | Optimizer and GC differ | Document JDK, OS, flags |
| Background load | CPU/disk noise | Disclose environment, re-run |
| Worker / thread count | Throughput diverges from latency | Separate wall vs. CPU, report concurrency |

**Do not arbitrarily discard outliers** just to make charts prettier. For real latency, GC pauses or contention may be the exact phenomenon under study. When filtering outliers in microkernels, define exclusion rules before viewing results.

## 7. Memory: At Least Four Distinct Concepts

Asking "how much RAM does it use?" conflates four very different metrics:

1. **Logical payload:** total bytes of primitive elements in declared arrays/fields, excluding headers, alignment, references, allocator overhead, JIT, and metadata.
2. **Allocated bytes:** cumulative bytes allocated by the JVM over the run; a program can allocate gigabytes of short-lived objects while ending with tiny retained heap.
3. **Live/retained heap:** objects remaining reachable/alive at a checkpoint or post-GC, distinct from total cumulative allocations.
4. **Peak heap / process RSS:** maximum JVM heap or process resident memory over an interval, covering different regions depending on tooling.

For example, `long[n+1]` has a **payload** of `(n+1)*8` bytes, yet a Java array also carries an **object header, length field, alignment padding**, and temporary allocations during construction. Never treat element payload as "total program peak RAM."

### 7.1. What Does `Runtime.totalMemory()-freeMemory()` Measure?

In Java:

~~~java
Runtime runtime = Runtime.getRuntime();
long usedHeapEstimate =
    runtime.totalMemory() - runtime.freeMemory();
~~~

This is an **instantaneous JVM-reported used-heap estimate**. It is **not**:
- Exact bytes allocated by a recent code block;
- **Peak heap** during an operation;
- Native/off-heap memory such as direct buffers;
- Thread stacks, JIT code cache, or total process RSS;
- Exact retained bytes guaranteed after building a structure;
- Stable if GC runs between two snapshots.

The difference `usedHeapAfter−usedHeapBefore` **can be negative** if GC collects objects between snapshots. Never claim an algorithm "freed negative memory" from a negative delta. Avoid calling `System.gc()` to "clean up and measure precisely": it is only a hint to the JVM and perturbs benchmark behavior.

**Right tools for the job:** memory profilers / heap dumps for retained objects; JFR for allocation/GC/runtime events; JMH GC profiler for microbenchmark allocation rates; Native Memory Tracking and OS tools for off-heap or process-level footprints (where supported). Know what each tool actually measures.

### 7.2. Exact Payload Is Not Full Footprint

The program at the end allocates:
- `int[20000] data`: \(20,000\times4=80,000\) payload bytes.
- `int[10000] left`: \(10,000\times4=40,000\) bytes.
- `int[10000] right`: another 40,000 bytes.
- `long[20001] prefix`: \(20,001\times8=160,008\) bytes.

Total **primitive-array payload**:

\[
80{,}000+40{,}000+40{,}000+160{,}008
=\boxed{320{,}008\ \text{bytes}}.
\]

This is a **lower bound on element payload** for those four arrays, **not** total process RAM or peak heap. The `Workload` wrapper, array headers/alignment, and runtime memory are excluded.

### 7.3. Preprocessing Can Peak Higher Than Final Output

For example, out-of-place sorting allocates a second array; building adjacency lists from edge lists temporarily holds both; building a trie or index allocates temporary structures. Even if the final structure is compact, during construction the input, copies, temporary buffers, hash tables, and index may all coexist.

Under tight RAM limits, measure **peak memory across the entire pipeline**, not just start and end. Remember `-Xmx` caps **Java heap**, not total process RSS.

## 8. Complexity Is Not a Benchmark Number

Big-O describes asymptotic scaling with input size; it **does not** predict exact nanoseconds. Two O(n) algorithms can differ by an order of magnitude due to cache locality, allocations, branch prediction, or vectorization. An O(n log n) method beats O(n²) at large n while losing at tiny n.

**Present two separate tables:**

| Theoretical Model | Direct Scan | Prefix Sums |
| --- | --- | --- |
| Array/query prep | O(n+q) in demo | O(n+q) identical |
| Extra structure build | None | O(n) |
| Single query `[l,r)` | O(r−l) | O(1) |
| q queries | O(sum of range lengths) | O(q) after build |
| Extra space for index | O(1) | O(n) |
| When data updates | Reads new data directly | Must rebuild or switch to dynamic tree |

The empirical runtime table must list **machine/JDK**, `N`, `Q`, query-length distribution, `warmup`, `trials`, repetitions, metric scope, and results with units. Never copy the complexity column and call it a benchmark.

### 8.1. Do Not Compare Two Different Problems

If A includes input parsing while B starts with pre-parsed arrays, concluding "B is faster than A" is unfair. If A handles arbitrary inputs while B assumes sorted/unique inputs without validating, their contracts differ too.

Benchmarks must use **the same query batch and expected answers**, verified by oracle beforehand. For randomness, **fix seeds** for reproducibility, and test **multiple seeds/distributions** when generalizing.

## 9. Measuring Query-Only and End-to-End Together

We measure two pipelines on **an array immutable across the batch**:
- **Scan-only**: generate data/queries, build no index, scan directly.
- **Prefix-based**: generate the exact same data/queries, build prefix sums, answer the same queries.

The program sets `n=20000`, `q=10000`, maximum range length 512. `data[i] = (i*17+3)%101−50`, and each query's endpoints come from a 32-bit LCG with seed **2026**. The exact same query batch runs in every trial so neither method sees longer ranges.

**Mathematical invariants of the workload:**

| Quantity | Independently Verified Value |
| --- | ---: |
| n | 20,000 |
| q | 10,000 |
| maxLen | 512 |
| Sum of all values in `data` | −77 |
| Total elements scanned across all queries | 2,538,192 |
| Average range length | 253.8192 |
| Weighted checksum across queries | 36,641,646 |
| Payload of 4 primitive arrays | 320,008 bytes |

**Checksum** computes:

\[
H=\sum_{j=0}^{q-1}(j+1)\,
\operatorname{rangeSum}(l_j,r_j).
\]

Weight `(j+1)` makes the checksum sensitive to query ordering compared to a plain sum. It is **not** a cryptographic hash; the program also verifies **every single query**, avoiding false confidence from checksum collisions.

### 9.1. Specific Measurement Phases

- `prep_once_ns`: time to generate `data` and both endpoint arrays **once**.
- `prefix_build_once_ns`: time to build prefix sums **once**, excluding prep.
- `query_only`: timed on the **already-built** workload and prefix, warmed up and repeated, reporting median/p95.
- `full_pipeline_scan`: **each trial** generates a fresh workload and runs all q queries via scan.
- `full_pipeline_prefix`: **each trial** generates a fresh workload, builds prefix sums, and runs all q queries via index.

In this end-to-end demo, there is no file I/O or output serialization, so **end-to-end here means the full compute pipeline from generator through checksum**, not real disk/network I/O. Declaring this scope prevents misinterpretation.

`query_only` applies when an index is reused. `full_pipeline_*` captures trade-offs when data and index must be built from scratch each time. **Never add separate phase medians to infer a total median**; measure the full pipeline directly.

### 9.2. Complete Java 17 Code

Save the full code below as **BenchmarkPreparationDemo.java**. Everything printed to stdout consists of deterministic workload properties and verification checks; **actual observed timings and heap snapshots print to stderr** since they vary across machines.

~~~java
import java.util.Arrays;
import java.util.Locale;

public class BenchmarkPreparationDemo {
    static final int N = 20_000;
    static final int Q = 10_000;
    static final int MAX_LEN = 512;
    static final int WARMUPS = 3;
    static final int TRIALS = 7;
    static final int REPEATS = 8;

    // Keeps benchmark results externally observable.
    static volatile long blackhole;

    static final class Workload {
        final int[] data;
        final int[] left;
        final int[] right;

        Workload(int[] data, int[] left, int[] right) {
            this.data = data;
            this.left = left;
            this.right = right;
        }
    }

    static Workload generate() {
        int[] data = new int[N];
        int[] left = new int[Q];
        int[] right = new int[Q];

        for (int i = 0; i < N; i++)
            data[i] = (i * 17 + 3) % 101 - 50;

        // LCG with explicit modulo 2^32 masking.
        long state = 2026L;
        for (int i = 0; i < Q; i++) {
            state = (state * 1_664_525L
                + 1_013_904_223L) & 0xffff_ffffL;
            int from = (int) (state % N);

            state = (state * 1_664_525L
                + 1_013_904_223L) & 0xffff_ffffL;
            int width = 1 + (int) (state % MAX_LEN);

            left[i] = from;
            right[i] = Math.min(N, from + width);
        }
        return new Workload(data, left, right);
    }

    static void checkRange(int n, int l, int r) {
        if (l < 0 || l > r || r > n)
            throw new IllegalArgumentException(
                "Invalid half-open interval");
    }

    static long rangeScan(int[] data, int l, int r) {
        checkRange(data.length, l, r);
        long result = 0L;
        for (int i = l; i < r; i++)
            result += data[i];
        return result;
    }

    static long[] buildPrefix(int[] data) {
        long[] pref = new long[data.length + 1];
        for (int i = 0; i < data.length; i++)
            pref[i + 1] = Math.addExact(pref[i], data[i]);
        return pref;
    }

    static long rangePrefix(long[] pref, int l, int r) {
        checkRange(pref.length - 1, l, r);
        return Math.subtractExact(pref[r], pref[l]);
    }

    static long scanAll(Workload w) {
        long checksum = 0L;
        for (int i = 0; i < w.left.length; i++) {
            long sum = rangeScan(
                w.data, w.left[i], w.right[i]);
            checksum = Math.addExact(
                checksum, Math.multiplyExact(sum, i + 1L));
        }
        return checksum;
    }

    static long prefixAll(Workload w, long[] pref) {
        long checksum = 0L;
        for (int i = 0; i < w.left.length; i++) {
            long sum = rangePrefix(
                pref, w.left[i], w.right[i]);
            checksum = Math.addExact(
                checksum, Math.multiplyExact(sum, i + 1L));
        }
        return checksum;
    }

    static int verifyEveryRange(Workload w, long[] pref) {
        for (int i = 0; i < w.left.length; i++) {
            long expected = rangeScan(
                w.data, w.left[i], w.right[i]);
            long actual = rangePrefix(
                pref, w.left[i], w.right[i]);
            if (expected != actual)
                throw new AssertionError(
                    "Query mismatch at " + i);
        }
        return w.left.length;
    }

    static long sumData(int[] data) {
        long total = 0L;
        for (int x : data) total += x;
        return total;
    }

    static long sumWidths(Workload w) {
        long total = 0L;
        for (int i = 0; i < w.left.length; i++)
            total += w.right[i] - w.left[i];
        return total;
    }

    static long usedHeapEstimate() {
        Runtime rt = Runtime.getRuntime();
        return rt.totalMemory() - rt.freeMemory();
    }

    // Nearest-rank p95; with 7 trials this is nearly max.
    static long percentile95(long[] values) {
        long[] copy = values.clone();
        Arrays.sort(copy);
        int rank = (int) Math.ceil(0.95 * copy.length);
        return copy[Math.max(0, rank - 1)];
    }

    static long median(long[] values) {
        long[] copy = values.clone();
        Arrays.sort(copy);
        return copy[copy.length / 2]; // TRIALS=7 (odd).
    }

    static long queryTrial(
            Workload w, long[] pref, boolean indexed,
            long expected) {
        long start = System.nanoTime();
        long combined = 0L;
        for (int r = 0; r < REPEATS; r++) {
            long value = indexed
                ? prefixAll(w, pref) : scanAll(w);
            if (value != expected)
                throw new AssertionError("Timed query mismatch");
            combined = Math.addExact(combined, value);
        }
        long elapsed = System.nanoTime() - start;
        blackhole = combined;
        return elapsed;
    }

    // Each full pipeline trial generates a fresh workload with the same seed/data.
    static long fullPipelineTrial(
            boolean indexed, long expected) {
        long start = System.nanoTime();
        Workload w = generate();
        long value = indexed
            ? prefixAll(w, buildPrefix(w.data))
            : scanAll(w);
        if (value != expected)
            throw new AssertionError(
                "Full pipeline produced wrong answer");
        long elapsed = System.nanoTime() - start;
        blackhole = value;
        return elapsed;
    }

    static void edgeCases() {
        int[][] inputs = {
            {}, {0}, {-5, -1, -3}, {2, -1, 4, 3}
        };
        for (int[] data : inputs) {
            long[] pref = buildPrefix(data);
            for (int l = 0; l <= data.length; l++) {
                for (int r = l; r <= data.length; r++) {
                    if (rangeScan(data, l, r)
                        != rangePrefix(pref, l, r))
                        throw new AssertionError(
                            "Edge-case range mismatch");
                }
            }
        }

        boolean scanRejected = false;
        boolean prefixRejected = false;
        try {
            rangeScan(new int[]{1}, 1, 0);
        } catch (IllegalArgumentException expected) {
            scanRejected = true;
        }
        try {
            rangePrefix(new long[]{0L, 1L}, -1, 1);
        } catch (IllegalArgumentException expected) {
            prefixRejected = true;
        }
        if (!scanRejected || !prefixRejected)
            throw new AssertionError("Invalid range accepted");
    }

    public static void main(String[] args) {
        // A. PREPARATION (one cold observation).
        long prepStart = System.nanoTime();
        Workload w = generate();
        long prepNs = System.nanoTime() - prepStart;

        int[] originalData = w.data.clone();
        int[] originalLeft = w.left.clone();
        int[] originalRight = w.right.clone();

        // B. INDEX BUILD (one cold observation).
        long heapBeforeBuild = usedHeapEstimate();
        long buildStart = System.nanoTime();
        long[] pref = buildPrefix(w.data);
        long buildNs = System.nanoTime() - buildStart;
        long heapAfterBuild = usedHeapEstimate();

        // C. CORRECTNESS, not inside timed hot loop.
        int checked = verifyEveryRange(w, pref);
        long scan = scanAll(w);
        long indexed = prefixAll(w, pref);
        if (scan != indexed)
            throw new AssertionError("Checksum mismatch");
        edgeCases();

        boolean inputUnchanged =
            Arrays.equals(originalData, w.data)
            && Arrays.equals(originalLeft, w.left)
            && Arrays.equals(originalRight, w.right);
        if (!inputUnchanged)
            throw new AssertionError("Input was mutated");

        long payloadBytes = N * (long) Integer.BYTES
            + 2L * Q * Integer.BYTES
            + (N + 1L) * Long.BYTES;

        System.out.println(
            "n=20000, queries=10000, maxLen=512");
        System.out.println("dataSum=" + sumData(w.data));
        System.out.println("queriedElements=" + sumWidths(w));
        System.out.println("scanChecksum=" + scan);
        System.out.println("prefixChecksum=" + indexed);
        System.out.println("rangeChecks=" + checked);
        System.out.println("edgeCases=PASS");
        System.out.println(
            "inputArraysUnchanged=" + inputUnchanged);
        System.out.println(
            "primitivePayloadBytes=" + payloadBytes);

        // D. WARM-UP: both query-only and end-to-end.
        for (int i = 0; i < WARMUPS; i++) {
            if (scanAll(w) != scan
                || prefixAll(w, pref) != indexed)
                throw new AssertionError("Warmup changed answer");
            fullPipelineTrial(false, scan);
            fullPipelineTrial(true, scan);
        }

        // E. QUERY-ONLY: data + prefix already created.
        long[] scanQueryNs = new long[TRIALS];
        long[] prefixQueryNs = new long[TRIALS];

        // F. END-TO-END: generate again for EACH trial.
        long[] scanFullNs = new long[TRIALS];
        long[] prefixFullNs = new long[TRIALS];

        for (int trial = 0; trial < TRIALS; trial++) {
            // Alternate order to reduce cache/thermal/JIT bias.
            if (trial % 2 == 0) {
                scanQueryNs[trial] =
                    queryTrial(w, pref, false, scan);
                prefixQueryNs[trial] =
                    queryTrial(w, pref, true, scan);
                scanFullNs[trial] =
                    fullPipelineTrial(false, scan);
                prefixFullNs[trial] =
                    fullPipelineTrial(true, scan);
            } else {
                prefixQueryNs[trial] =
                    queryTrial(w, pref, true, scan);
                scanQueryNs[trial] =
                    queryTrial(w, pref, false, scan);
                prefixFullNs[trial] =
                    fullPipelineTrial(true, scan);
                scanFullNs[trial] =
                    fullPipelineTrial(false, scan);
            }
        }

        System.out.println(
            "benchmarkConfig=warmups=3,trials=7,repeats=8");
        System.out.println("fullPipelineChecks=PASS");
        System.out.println(
            "variableMeasurements=stderr");
        System.out.println("verification=PASS");

        // Actual measurements have NO fixed stdout.
        System.err.printf(Locale.ROOT,
            "observed_ns_once prep=%d prefixBuild=%d%n",
            prepNs, buildNs);
        System.err.printf(Locale.ROOT,
            "observed_query_ns p50_scan=%d p50_prefix=%d "
            + "p95_scan=%d p95_prefix=%d%n",
            median(scanQueryNs), median(prefixQueryNs),
            percentile95(scanQueryNs),
            percentile95(prefixQueryNs));
        System.err.printf(Locale.ROOT,
            "observed_full_ns p50_scan=%d p50_prefix=%d "
            + "p95_scan=%d p95_prefix=%d%n",
            median(scanFullNs), median(prefixFullNs),
            percentile95(scanFullNs),
            percentile95(prefixFullNs));
        System.err.printf(Locale.ROOT,
            "observed_heap_used_bytes beforeBuild=%d "
            + "afterBuild=%d delta=%d%n",
            heapBeforeBuild, heapAfterBuild,
            heapAfterBuild - heapBeforeBuild);
    }
}
~~~

### 9.3. Compile and Run

~~~bash
javac BenchmarkPreparationDemo.java
java BenchmarkPreparationDemo
~~~

You can run with a fixed Java heap limit to study heap-size effects:

~~~bash
java -Xms256m -Xmx256m BenchmarkPreparationDemo
~~~

Always disclose all JVM flags used, and never change flags between two competing algorithms while claiming a fair comparison. `-Xmx256m` bounds the Java heap, **not** total process memory at 256 MB.

### 9.4. Exact Stdout Derived from Workload and Oracle

**Stdout** of the Java demo consists solely of deterministic values:

~~~text
n=20000, queries=10000, maxLen=512
dataSum=-77
queriedElements=2538192
scanChecksum=36641646
prefixChecksum=36641646
rangeChecks=10000
edgeCases=PASS
inputArraysUnchanged=true
primitivePayloadBytes=320008
benchmarkConfig=warmups=3,trials=7,repeats=8
fullPipelineChecks=PASS
variableMeasurements=stderr
verification=PASS
~~~

**Stderr** prints four lines labeled `observed_ns_once`, `observed_query_ns`, `observed_full_ns`, and `observed_heap_used_bytes`. Because those depend on JDK/CPU/GC/OS, no sample numbers can be treated as **canonical timing stdout**. On a terminal, stdout and stderr can interleave depending on buffering; that does not change computation order.

### 9.5. Why Is This Example Verifiable Without Fabricating Timings?

- `data` comes from a deterministic formula; queries use a fixed-seed LCG with explicit modulo 2³² masking.
- Every query runs both via **actual array scanning** and **prefix subtraction**, checking **every individual result**.
- Across 10,000 queries, exactly 2,538,192 elements are scanned; input sum is −77.
- Both algorithms produce weighted checksum 36,641,646; this is **deterministic arithmetic**, independent of machine speed.
- Input arrays are cloned and checked with `Arrays.equals` afterward to confirm neither algorithm mutated the workload.
- `edgeCases()` checks empty, singleton, all-negative, mixed arrays, empty ranges, and two invalid ranges.
- Query-only executes on **the exact same prebuilt data and prefix**. Full-pipeline regenerates the deterministic dataset for every trial so neither algorithm receives data altered by the other.
- Measurements sent to stderr are explicitly marked **observed**, never used to claim absolute timings on another machine.

During authoring, the formulas and all queries were verified against an independent JavaScript model, and the Java 17 source was statically audited. No claim is made of executing `javac` on the user's machine.

## 10. Why Measuring Only Queries Can Reverse Conclusions

Suppose hypothetical timings in one environment were:

| Phase | Direct Scan | Prefix Sums |
| --- | ---: | ---: |
| Shared preparation | 5 ms | 5 ms |
| Structure build | 0 ms | 8 ms |
| 1,000 queries | 4 ms | 0.2 ms |
| End-to-end excluding output | 9 ms | 13.2 ms |
| 100,000 queries, same distribution | ~400 ms | ~20 ms + 8 ms build |

**These are illustrative hypothetical figures**, not observed measurements from the Java demo. They demonstrate:
- With few queries, prefix build time can **exceed** total query savings.
- With many queries against **one input snapshot**, build cost is **amortized** across those queries.
- Rebuilding the index per request distorts query-only advantages.
- Frequent input updates require factoring in index maintenance cost.

Real applications need measurements of **single-request latency**, **multi-request throughput**, and **batch build + query** matching real update ratios rather than looking only at axis Q.

### 10.1. Amortized Cost Over Data Lifetime

If building an index takes B and serves q queries before invalidation, average build cost per query is B/q. Average total cost per query:

\[
\frac{B+qf}{q}=\frac{B}{q}+f.
\]

This is **amortized time** under the assumption of building once and reusing across q queries. If data changes every m queries requiring a rebuild, real build cost per query is closer to B/m than B/q. Never divide by total system-wide queries q if the index does not survive across all of them.

For **one-shot** tasks, end-to-end reflects user experience. For services holding persistent caches/indices across millions of requests, query-only latency and throughput dominate, while startup or rebuild costs still require separate reporting.

## 11. Measuring Memory Before, During, and After Preprocessing

Building structures often creates temporary arrays, maps, or nodes exceeding final retained size. An end-to-end snapshot can miss **the intermediate peak**.

**Separate these metrics:**
- **Input retained:** long-lived memory of input data.
- **Index retained:** auxiliary structure memory after construction, e.g., `long[n+1]`.
- **Temporary allocation:** cumulative allocations during construction, potentially huge.
- **Peak live set:** simultaneously live objects, critical under tight heap caps.
- **Peak RSS:** resident memory of the whole process, including off-heap regions.
- **Allocation rate:** bytes/s or bytes/op, predicting GC pressure.

A table reporting only `usedHeapAfter−usedHeapBefore` cannot prove the prefix array "allocated exactly X bytes." Deltas are distorted by GC, class loading, JIT compilation, and unrelated allocations.

### 11.1. Using Profilers Properly

- **JFR (Java Flight Recorder):** observes allocations, GC pauses, thread activity, and runtime hotspots when properly configured.
- **Heap dumps / memory profilers:** identify retained objects, retained sizes, and reference paths.
- **JMH GC profiler:** measures per-operation allocation in microbenchmarks; understand what each counter captures.
- **OS process tools:** measure process-level RSS/working set/peak without confusing them with heap.
- **Native Memory Tracking (where supported):** inspects JVM-tracked native allocations, though not every byte system-wide.

When targeting a **128 MB online-judge memory limit**, test the entire pipeline at maximum input size and measure true peak process memory leaving headroom for the JVM/runtime — never rely on element payload bytes alone.

## 12. Mistakes That Make Benchmarks Look "Too Good"

### 12.1. Generating Data Inside Only One Algorithm's Timed Region

~~~java
long a = System.nanoTime();
int[] data = generate();
algorithmA(data);
long elapsedA = System.nanoTime() - a;

int[] dataB = alreadyPrepared;
long b = System.nanoTime();
algorithmB(dataB);
long elapsedB = System.nanoTime() - b;
~~~

This compares **two different scopes**. For query-only, prepare shared inputs before both A and B. For end-to-end, give both equivalent raw inputs and charge full preparation equally.

### 12.2. Passing Algorithm B an Input Already Mutated by Algorithm A

If A sorts an array in-place and B queries that already-sorted array, B gets "free" preprocessing or solves **a different problem**. Give each trial equivalent input snapshots, checking ownership and cloning/regenerating when needed.

### 12.3. Ignoring Computed Results

Discarding results allows JIT dead-code elimination or folding. Use checksums, correctness assertions, and blackholes. Never treat a single `volatile` variable as magic; follow proper benchmarking methodology.

### 12.4. Accidental Logging or Allocations Inside Timed Loops

`System.out.println`, string formatting, instantiating RNGs, cloning arrays, or allocating `List`s inside one algorithm's loop but not the other's turns the benchmark into a logging/allocation test. Include such work in end-to-end only if it belongs to **the user contract**; isolate it out of kernel measurements.

### 12.5. Single Run or Reporting Only Minimum Time

Minimum time captures one lucky run rather than latency distribution. Median resists outliers without replacing confidence intervals. p95 from 7 samples is unreliable for production SLOs.

### 12.6. Confusing Timer Resolution with Accuracy

`nanoTime` returns nanosecond units, yet timers have finite resolution and jitter; `17 ns` does not imply ±1 ns measurement accuracy. Batch enough operations or use JMH.

### 12.7. Reading `Runtime.freeMemory()` as RSS

Used heap, committed heap, and process RSS are distinct metrics. Used heap can shrink after GC while process RSS remains unchanged; that is not automatically a memory leak.

### 12.8. Calling `System.gc()` to Normalize Memory

`System.gc()` does not guarantee immediate full collection. Triggering GC before trials can benchmark GC effects rather than algorithm cost. Use profilers or standardized measurement methodologies for allocations/retained heap.

### 12.9. Validating with Checksums Alone

Two distinct output sequences can collide to the same checksum; check individual queries on small inputs against an oracle, as the Java demo does. For complex algorithms, add randomized differential tests and property-based checks.

### 12.10. Confusing Throughput and Latency

Adding threads can boost throughput while degrading **tail latency** via queueing, GC, or lock contention. Total batch duration does not describe per-request p95. Distinguish `ops/sec`, `latency/op`, `batch wall time`, and `CPU seconds`.

## 13. Fairness in Multithreaded Benchmarks

With multiple workers, specify:
- **Start time**: when tasks are submitted, or when workers actually begin executing?
- **End time**: when submission finishes, or when all task `Future`s / `CountDownLatch`es **complete**?
- **Thread-pool warm-up**: spawning worker threads adds startup overhead; separate startup from steady-state measurements.
- **Usable CPU cores**: P threads do not guarantee P idle cores or unlimited memory bandwidth.
- **Synchronization**: locks/queues/atomics can dominate runtime.
- **Fair scheduling**: one busy background core stretches tail latency even for sound algorithms.
- **Critical path**: high aggregate CPU work with DAG dependencies cannot finish faster in wall time than its span.

**Classic bug:**

~~~java
long start = System.nanoTime();
for (Runnable task : tasks)
    executor.submit(task);
long elapsed = System.nanoTime() - start;
// elapsed measures ONLY SUBMISSION TIME, NOT makespan.
~~~

To measure batch makespan, wait for **all `Future`s** or an explicit barrier:

~~~java
long start = System.nanoTime();
List<Future<?>> futures = new ArrayList<>();
for (Runnable task : tasks)
    futures.add(executor.submit(task));
for (Future<?> f : futures)
    f.get(); // wait for every task to finish (or throw)
long elapsed = System.nanoTime() - start;
~~~

This is an **illustrative snippet**, not a standalone program. Remember to shut down executors cleanly, propagate exceptions, and avoid concurrent input mutation. To isolate worker compute kernels, synchronize start with a barrier and document the exact scope.

## 14. Timing When Preparation Involves I/O

When reading from files, databases, or networks, preparation can dwarf algorithmic work:

~~~text
file -> parse -> validate -> build index -> query -> serialize
 35ms    20ms      5ms         15ms      2ms      10ms
~~~

These numbers are illustrative. If the goal is processing one file, end-to-end is 87 ms; never report only "query took 2 ms" as the total task time.

Yet if the same index serves millions of queries post-build, both **2 ms per query** and **75 ms startup prep/build** matter depending on workload.

**Account for caching:** files may sit in OS page cache by trial two; databases have buffer pools; networks reuse connections; JVMs warm JIT and loaded classes. Disclose whether measurements are **cold-start** or **warm-cache** and how conditions were reset. Never claim "disk read took 1 ms" when the file was cached in RAM.

**Separating parse and algorithm:** if A and B share an identical input format, parsing once to isolate algorithmic kernel differences is valid for kernel studies, while full end-to-end reports must include parsing whenever real applications incur it.

## 15. Designing a Proper Benchmark Report

A reproducible report should capture:

| Field | What to Record |
| --- | --- |
| Problem & correctness | Query type, oracle, correctness verification results |
| Input scale | n, q, edge count, data lengths, size distribution |
| Input generation | Seed, formula, data source, cold/warm cache |
| Machine / JVM | CPU, RAM, OS, JDK version, flags, GC |
| Units | ns, µs, ms, bytes, MiB, ops/s |
| Measured phases | prep, build, query-only, end-to-end, output |
| Warm-up / trials | Warm-up iterations, samples, repetitions, forks |
| Statistics | Raw samples, median/p50, p95 if sample size suffices, variance |
| Memory | Payload, allocation, retained heap, peak/RSS, measurement tool |
| Correctness | Per-query equality, input immutability, edge cases, overflow |
| Limitations | Synthetic inputs, single-threaded, no I/O, noisy GC |
| Conclusion | Which workloads favor A vs. B, crossover conditions |

**Well-grounded interpretation example:**

> "With 20,000 elements and 10,000 queries averaging length ~254, under a query-only model on prepared inputs, prefix sums run in O(1) per query whereas scanning traverses 2,538,192 total elements. Actual execution times of both pipelines are measured separately on stderr on the target host; no absolute speedup number is inferred from Big-O."

**Unsupported interpretation example:** "Prefix sums are always 100× faster than scanning and use only 160,008 bytes of RAM." 160,008 covers only the prefix array's element payload at n=20,000, ignoring inputs, query endpoints, and JVM overhead.

## 16. Diagnosing Anomalous Measurements

**A is faster at first, slower on run 20.** Inspect JIT/warm-up, caches, GC, thermal throttling, and trial ordering before touching code.

**Every query takes 0 ns or implausibly few ns.** Suspect dead-code elimination, constant folding, timer resolution, tiny batch sizes, or code not executing queries at all.

**`usedHeap` drops after build.** GC likely ran between snapshots. Use a profiler for allocations/retained size instead of reading a negative delta as "negative bytes."

**Index wins query-only yet loses full pipeline.** Entirely plausible: build cost is paid once. Compute the break-even query count q.

**Uniform random inputs look fast, real inputs are slow.** Algorithm cost may depend on range-length distributions, edge counts, branching factors, key collisions, recursion depth, or data skew. Benchmark **diverse shapes and adversarial inputs**, not just uniform random.

**Adding workers does not reduce wall time.** Check serial fractions, critical paths, memory bandwidth, contention, thread counts, and task granularity; higher total CPU time may reflect coordination overhead.

**RSS climbs steadily while used heap stays flat.** Suspect committed heap growth, native/direct buffers, thread stacks, JIT code cache, or native allocators. Use OS + JVM diagnostics rather than diagnosing a heap leak from RSS alone.

**Benchmarks intermittently fail correctness.** Halt performance interpretation immediately until races, mutations, overflows, or input mismatches are resolved; a broken algorithm cannot be credited as "faster."

## 17. Pre-Publication Measurement Checklist

1. [ ] State clearly whether measuring **query-only or end-to-end**, and whether build/index/copy/parse are included.
2. [ ] Specify input size, distribution, and query/update counts.
3. [ ] Give both algorithms identical **input/output contracts**.
4. [ ] Generate data outside the timed kernel when measuring query-only.
5. [ ] Account for preparation separately; never make preprocessing free for one method in full-pipeline comparisons.
6. [ ] For mutable data, clone/regenerate so earlier trials never pollute later ones.
7. [ ] Verify correctness against an independent oracle per query where size permits.
8. [ ] Use `System.nanoTime()` for elapsed intervals within one JVM.
9. [ ] Never mistake nanosecond units for 1 ns absolute clock precision.
10. [ ] Warm up both methods; run multiple trials and alternate A/B order.
11. [ ] Record JDK version, flags, CPU, OS, GC, and background load.
12. [ ] Use checksums/blackholes or JMH to prevent dead-code elimination.
13. [ ] Keep logging, formatting, and stray allocations out of timed kernels unless part of scope.
14. [ ] Report raw samples + median, and high percentiles only with enough samples.
15. [ ] Distinguish elapsed/wall time, CPU time, and throughput.
16. [ ] Distinguish element payload, cumulative allocations, retained heap, peak heap, and RSS.
17. [ ] Do not treat `totalMemory−freeMemory` deltas as bytes allocated.
18. [ ] Do not rely on `System.gc()` as proof of clean memory.
19. [ ] Use appropriate profilers for peak memory or allocation studies.
20. [ ] Amortize build cost only over **queries sharing one index version**.
21. [ ] In multithreaded benchmarks, wait for **all** tasks to finish before stopping the timer.
22. [ ] Measure multiple input sizes to observe crossover points, not just one size.
23. [ ] Test small inputs, boundary-scale inputs, and skewed distributions.
24. [ ] Document demo limits and never fabricate wall-clock numbers without running on the target machine.

## 18. Exercises with Answers

**Exercise 1.** Why can't you compare single-query runtime of prefix sums vs. direct scan and declare one universally best for the whole problem?

*Answer:* Prefix sums incur O(n) build cost. Full-pipeline winners depend on q, query lengths, and index lifetime.

**Exercise 2.** What are the four main phases in this lesson?

*Answer:* Data preparation, build/preprocess, query/compute, and output/end-to-end (end-to-end spans all required phases).

**Exercise 3.** What does `System.nanoTime()` measure?

**Answer:** Elapsed time intervals between two calls in the same JVM; not Unix calendar time.

**Exercise 4.** Do nanosecond units guarantee 1 ns clock accuracy?

*Answer:** No. Account for timer resolution, jitter, and batch scale.

**Exercise 5.** Why warm up Java benchmarks?

*Answer:** To reduce JIT/class-loading startup effects and measure steady-state compiled code.

**Exercise 6.** Does warming up once guarantee JIT stability?

*Answer:** No; use multiple iterations, forks, and proper tooling like JMH for rigorous claims.

**Exercise 7.** How does dead-code elimination skew benchmarks?

*Answer:** The JVM can remove computations whose results are unobserved, so timings no longer reflect the algorithm.

**Exercise 8.** Why keep a checksum?

*Answer:** To check correctness and force outputs to stay observable, preventing dead-code elimination.

**Exercise 9.** Do matching checksums prove every query matched?

*Answer:** No; collisions are possible. The demo also compares every individual query.

**Exercise 10.** On an array of n=100,000 and a single query of length 10, which query-only method performs fewer additions?

*Answer:** Prefix query is O(1) once built, yet if building from scratch, scanning just 10 elements is far more sensible.

**Exercise 11.** With q queries of average length L, what is the asymptotic scan work?

*Answer:** Roughly O(qL), specifically the sum of lengths \(\sum_j(r_j-l_j)\).

**Exercise 12.** How much time does prefix sums take to build and per query?

*Answer:** O(n) build, O(1) per query post-build.

**Exercise 13.** How much auxiliary memory do prefix sums require?

*Answer:** O(n) elements, typically n+1 prefix values.

**Exercise 14.** Approximate break-even point with scan/query s, prefix/query f, and build B?

*Answer:** When s>f, roughly q>B/(s−f).

**Exercise 15.** If data updates every 10 queries, is amortizing build cost across system-wide q valid?

*Answer:** No. Build cost is paid per data version, roughly B/10 per query under that assumption.

**Exercise 16.** At n=20,000, q=10,000 in the demo, what is the payload of the four primitive arrays?

*Answer:** 320,008 bytes, excluding headers, alignment, and VM overhead.

**Exercise 17.** What is the payload of `long[20001]`?

*Answer:** 20,001×8=160,008 bytes.

**Exercise 18.** Can peak heap be deduced from `usedHeapAfter−usedHeapBefore`?

*Answer:** No. Two snapshots miss intermediate peaks and GC can reclaim objects in between.

**Exercise 19.** If heap delta is negative, did building the structure use "negative memory"?

*Answer:** No. GC or concurrent heap fluctuations occurred between snapshots.

**Exercise 20.** Is RSS the same as Java heap?

*Answer:** No. RSS is process-wide resident memory, including heap, stacks, JIT/native code, and other regions.

**Exercise 21.** Are cumulative **allocated bytes** and **retained heap** identical?

*Answer:** No. High short-lived allocations that get collected can yield huge allocated bytes alongside tiny retained heap.

**Exercise 22.** Why alternate A/B order across trials?

*Answer:** To reduce bias from later runs inheriting warm caches/JIT or differing thermal states.

**Exercise 23.** With 7 samples, is nearest-rank p95 as reliable as production p95?

*Answer:** No; it essentially picks the maximum of 7 samples and carries high variance.

**Exercise 24.** Does median prep measured alone + median query measured alone necessarily equal median full pipeline?

*Answer:** No. Measure full pipeline separately because phase distributions and correlations differ.

**Exercise 25.** What are the demo's data sum and checksum?

*Answer:** Data sum −77; weighted query checksum 36,641,646 for both scan and prefix.

**Exercise 26.** How many total elements does the demo scan across 10,000 queries?

*Answer:** 2,538,192 elements.

**Exercise 27.** What does half-open `rangeSum(l,r)` return when l=r?

*Answer:** 0 for both scan and prefix.

**Exercise 28.** Why does the demo verify every query before benchmarking?

*Answer:** To ensure both algorithms compute identical results rather than timing buggy code.

**Exercise 29.** If you time only submitting 10,000 tasks and stop the timer, have you measured makespan?

*Answer:** No. You must wait until all `Future`s/tasks finish.

**Exercise 30.** Why does logging inside a timed loop distort benchmarks?

*Answer:** I/O and formatting overhead can swamp computation unless logging itself is part of the benchmarked contract.

**Exercise 31.** When prefer JMH over a simple `nanoTime()` loop?

*Answer:** For short microbenchmarks needing reliable forks, warm-up, blackholes, and optimizer control.

**Exercise 32.** Does `Runtime.totalMemory()-freeMemory()` include direct buffers or native memory?

*Answer:** No; it estimates only Java heap usage at one instant.

**Exercise 33.** When building an index allocates huge temporary arrays, which metric matters for avoiding OOM?

*Answer:** Peak live heap / peak process memory across the full pipeline, not merely final index size.

**Exercise 34.** If B wins query-only against A yet loses full pipeline, is that contradictory?

*Answer:** No. B's build/preparation cost can outweigh query savings on that workload.

**Exercise 35.** If one trial is 1% faster amid ±10% jitter, can you draw a firm conclusion?

*Answer:** No. Run more trials in a stable environment and evaluate uncertainty.

**Exercise 36.** If two versions run on different random inputs, is the comparison fair?

*Answer:** Unsupported. Use equivalent inputs/queries or strictly matched distributions, seeds, and workloads.

**Exercise 37.** How do CPU time and elapsed time diverge when a thread blocks on I/O?

*Answer:** Elapsed time climbs while waiting; thread CPU time barely moves.

**Exercise 38.** Does `-Xmx256m` guarantee process RSS stays under 256 MB?

*Answer:** No. `-Xmx` caps only the Java heap, not the whole process.

**Exercise 39.** Why isn't `System.gc()` a reliable allocation-measurement tool?

*Answer:** It is merely a hint with no guarantee on timing or completeness, and it perturbs benchmarks.

**Exercise 40.** What else must accompany median timings when publishing results?

*Answer:** Problem statement, input/query distributions, phase scopes, JDK/hardware/flags, warm-up, sample count, correctness checks, memory metrics, methodology, and extrapolation limits.

## Summary

**Benchmarking algorithms** begins with **contracts and scope**, not timer calls. Given identical inputs, separating **preparation**, **structure building**, **querying**, and **end-to-end** explains why one method wins query-only yet loses when rebuilding from scratch. When indices persist across reuse, analyze **amortized** build cost per query on a single data version.

In Java, `System.nanoTime()` measures elapsed intervals, requiring warm-up, batched repetitions, multiple trials, and result consumption to guard against dead-code elimination. Actual nanosecond timings are **machine-dependent**; never fabricate benchmark stdout. In memory analysis, **element payload, cumulative allocations, retained heap, peak heap, and RSS** are distinct quantities; `totalMemory−freeMemory` deltas never replace profilers or peak measurements.

A credible report pairs **verified correctness, equivalent workloads, transparent phase boundaries, multi-sample statistics, JIT/GC controls, and qualified conclusions** — keeping optimization grounded in reality rather than a misleading "faster" number lacking context.
