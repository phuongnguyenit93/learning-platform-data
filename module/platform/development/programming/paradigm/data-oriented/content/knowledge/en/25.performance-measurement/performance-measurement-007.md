# Varying Data Size to Identify Cache Boundaries

## Lesson objectives

Why does a program scanning 8 KiB of data sometimes have a very low cost per element, yet when increased to 8 MiB or 80 MiB that cost changes noticeably? Did the data just exceed L1, L2, or L3? Or is it due to RAM bandwidth limits, TLB misses, prefetching, JIT, GC, CPU throttling, arithmetic operations, or data structures no longer behaving as before?

In the **Performance Measurement** chapter of the **Data Oriented Programming (DOP)** module, we design experiments that **sweep the active dataset (*working set*) size in a controlled way** to observe regimes where memory access behavior shifts. This method helps test hypotheses when choosing **AoS/SoA** data layouts, separating *hot/cold fields*, chunking **ECS** data, batching, and evaluating **SIMD**. It is not an automated probe that certifies the exact capacity of each cache level.

By the end of this lesson, you will be able to:

1. Explain working sets, cache lines, cache capacity, cache misses, TLB, and prefetching across access patterns.
2. Calculate **bytes touched** inside a loop and distinguish them from total heap allocated.
3. Choose geometric scan sizes from KiB to MiB and sample more densely in transition regions.
4. Distinguish **sequential scans** (bandwidth-oriented) from **random dependent accesses** (latency-oriented).
5. Write Java benchmarks with **JMH** parameterized by payload, preparing data outside measurement, with warm-up and result verification.
6. Design exploratory measurements with JavaScript `TypedArray` without mixing preparation with computation.
7. Normalize `ns/op` into `ns/element` or logical bandwidth; read repeated runs rather than picking one attractive point.
8. Recognize potential interference from TLB, associativity, prefetching, JIT, GC, CPU frequency, and multiple workers.
9. Place microbenchmark results into the full processing path: parsing, conversion, snapshots, batching, synchronization, and queries.
10. Draw conclusions calibrated to the strength of the evidence.

> **Limitation:** byte counts in this lesson are calculated from data types, and curves are illustrative only, **not actual measured outputs**. A 64-byte cache line is common on many CPUs, not a universal hardware guarantee. Cache topology, JIT, NUMA, and GC depend on the machine and measurement environment.

## 1. Why does varying N reveal memory effects?

A loop can run the exact same formula over vastly different data sizes. For example, summing elements of a `long[]`:

~~~java
static long sum(long[] values) {
    long total = 0L;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
~~~

If `N` is the element count, the array payload is:

\[
W_{\text{payload}} = 8N\ \text{bytes}.
\]

At `N = 4,096`, payload is `32,768 bytes = 32 KiB`. At `N = 1,048,576`, payload is `8,388,608 bytes = 8 MiB`. If run repeatedly on **that exact data**, the program can transition from a regime easily reused inside CPU-near caches to one needing more service from distant cache levels or RAM.

~~~mermaid
flowchart LR
    A["CPU / registers"] <--> B["L1: small, close to CPU"]
    B <--> C["L2: larger"]
    C <--> D["LLC / L3: may be shared"]
    D <--> E["Main memory / DRAM"]
~~~

This diagram only illustrates the **hierarchy concept**. Some microarchitectures have different structures, cluster-shared caches, or differing inclusive/non-inclusive policies.

We vary size N while holding constant:

- Operations per element.
- Data types, element width, and traversal direction.
- Data generation rules, write permissions, and correctness checks.
- Measurement collection and warm-up state.
- Worker count, CPU, and run conditions where possible.

If the cost **per element** shifts reproducibly, we have an **observation to form hypotheses** about memory. However, never immediately declare “this CPU has an exact 256 KiB L2” solely from a bend in a graph.

## 2. Cache capacity, cache lines, latency, and bandwidth differ

| Concept | Meaning | How to observe |
| --- | --- | --- |
| **Working set** | Data actually touched frequently enough within a phase | Estimate bytes from arrays/columns read or written by the loop |
| **Cache capacity** | Cache line storage capacity at a level | Cost may shift when working set exceeds useful space |
| **Cache line** | Contiguous transfer/storage unit in cache; 64 bytes is common | Contiguous reads reuse multiple values within the same line |
| **Load-to-use latency** | Time a load must wait before its value is ready | Dependent access along an index chain |
| **Memory bandwidth** | Bytes transferred per second | Sequential read/write loops with many independent loads |
| **TLB** | Translation cache mapping virtual to physical page addresses | Scattered accesses across many pages can trigger page walks |
| **Prefetcher** | Hardware predicting soon-to-be-read addresses | Often helpful for sequential or predictable-stride scans |
| **Associativity** | How cache organizes sets/ways, risking conflict evictions | Specific address patterns or strides evict each other |

Assuming a **hypothetical 64-byte cache line**, one line holds up to **16 contiguous 4-byte `int` values** or **8 contiguous 8-byte `long` values** when aligned favorably. That is a payload model, not a guarantee that every 8 `long` loads cause exactly one off-chip memory fetch.

**Not every `array[i]` reads DRAM.** The value may already live in cache/registers or be prefetched. A cache level also holds code, metadata, other data, and mapping constraints; *effective* benchmark capacity does not necessarily equal nominal chip specs.

### Two distinct questions

- **Latency:** “How long must I wait for the next element when its address is unknown until the previous element's value arrives?”
- **Throughput:** “How many contiguous elements per second can I process when many independent addresses are known ahead of time?”

A sequential measurement may be bandwidth-limited and **fail to expose** each latency tier. A pointer-chasing measurement exposes wait latency better, yet simultaneously becomes sensitive to TLB misses and dependent-load overhead.

## 3. Compute working set from fields actually used, not whole-system objects

Theoretical payload for **1,048,576 elements**:

| Array type | Bytes/element | Payload |
| --- | ---: | ---: |
| `byte[]` / `Uint8Array` | 1 | 1 MiB |
| `int[]` / `Int32Array` | 4 | 4 MiB |
| `long[]` / `Float64Array` | 8 | 8 MiB |
| `Float32Array` | 4 | 4 MiB |
| `Integer[]` | Reference array + `Integer` objects | Depends on JVM and live wrappers |
| `Particle[]` in Java | Reference array + `Particle` objects | Depends on JVM/layout |
| `Particle[]` in JS | Element/reference array and engine objects | Should not assume one fixed formula |

**Payload is not the whole heap:** object headers, alignment, backing stores, GC metadata, auxiliary arrays, and other caches still consume memory. Conversely, if an app stores 20 columns yet a calculation touches only four, the byte total of all 20 columns **is not** that phase's direct working set.

Consider a simulation with four `Float32Array` columns of N elements each:

~~~text
x:  4N bytes
y:  4N bytes
vx: 4N bytes
vy: 4N bytes

Total hot payload of four columns = 16N bytes.
~~~

For `N = 65,536`, hot payload is **1,048,576 bytes = 1 MiB**. The software may also store `ids[]`, labels, sprites, and debug metadata; they contribute to the access path only if actually read or written during the measured phase.

For position updates, count **both reads and writes**, and note whether source and destination sit in separate buffers. A 1 MiB payload does not mean actual data traffic equals 1 MiB: write-allocate, evictions, cache-line transfers, and reuse all apply.

## 4. Three access patterns and the questions each answers

### 4.1. Sequential scan

~~~java
static long sequentialSum(long[] a) {
    long total = 0L;
    for (int i = 0; i < a.length; i++) {
        total += a[i];
    }
    return total;
}
~~~

Addresses are contiguous and predictable; the CPU can prefetch and keep multiple independent loads in flight. At large N, the benchmark usually reflects **throughput / cache bandwidth / DRAM bandwidth** rather than isolated single-load latency.

### 4.2. Strided access

~~~java
static long stridedSum(long[] a, int stride) {
    if (stride <= 0) throw new IllegalArgumentException("stride");
    long total = 0L;

    // Visit every position exactly once even as order changes.
    for (int offset = 0; offset < stride && offset < a.length;
         offset++) {
        for (int i = offset; i < a.length;) {
            total += a[i];
            // Compute in long to avoid int overflow on huge strides.
            if ((long) i + stride >= a.length) break;
            i += stride;
        }
    }
    return total;
}
~~~

If you only ran `for (int i=0;i<n;i+=stride)`, the element count read would **shrink** as stride grew. The benchmark would no longer do the same work, easily producing “better results” simply by skipping data. The function above visits remaining offsets to sum every element properly.

With 8-byte `long`, `stride = 8` elements corresponds to roughly **64 address bytes** between consecutive loads in an inner pass. Results are also shaped by cache lines, prefetching, TLB, loop overhead, and conflict misses.

### 4.3. Dependent pointer chasing

~~~text
cursor = start
cursor = next[cursor]
cursor = next[cursor]
cursor = next[cursor]
...
~~~

Each next load address depends on the value just loaded, hindering prefetching and memory-level parallelism. If `next[]` forms a single cycle visiting all N indices, each invocation touches all N elements and measures a form of **dependent access latency**.

**Important trap:** setting `next[i] = random(0..N-1)` does not guarantee one long cycle. A short cycle can trap the program inside a few slots and **fail to touch a large working set**. Generate a full permutation of all indices and link it into one single cycle.

These three measurements **do not have equal instruction counts**. Use them to distinguish mechanisms, rather than directly comparing `ns/op` across all three to claim which one “hits L1” faster.

## 5. Choosing a size sequence and expanding the experiment

Test payloads in powers of four:

| Payload | `long` count (8 bytes) | `int` count (4 bytes) |
| --- | ---: | ---: |
| 8 KiB | 1,024 | 2,048 |
| 32 KiB | 4,096 | 8,192 |
| 128 KiB | 16,384 | 32,768 |
| 512 KiB | 65,536 | 131,072 |
| 2 MiB | 262,144 | 524,288 |
| 8 MiB | 1,048,576 | 2,097,152 |
| 32 MiB | 4,194,304 | 8,388,608 |
| 128 MiB | 16,777,216 | 33,554,432 |

These are **payload levels to test**, not a list of actual cache capacities on your machine. Set upper limits based on RAM/heap and concurrent test harnesses. Allocating a 128 MiB array adds runtime overhead, and other benchmarks may hold temporary buffers.

### Loop for locating transition regions

1. Sweep 8 KiB → 32 MiB with multiple samples per size.
2. Normalize time per element or step.
3. Locate intervals with shifts **larger than measurement noise**.
4. If 128–512 KiB looks notable, add intermediate points like 192, 256, 320, 384, and 448 KiB.
5. Re-run several times with altered size ordering.
6. Compare sequential, strided, and chase; if PMU/counters are available, gather cache/TLB evidence.

Steps that are too coarse can miss a transition zone; steps that are too fine drown in noise. Never conclude from one random spike or a single run.

## 6. Metrics and normalizing measurements

| Metric | Formula / source | Interpretation |
| --- | --- | --- |
| `ns/op` | JMH, time per invocation | Not directly comparable if invocations process different N |
| `ns/element` | `ns/op ÷ elements scanned` | Normalized cost of a scan |
| `ns/step` | `ns/op ÷ dependent loads` | Normalized cost of chase, including loop overhead |
| `elements/s` | `elements ÷ time(s)` | Throughput |
| `GB/s` | `logical bytes ÷ time(s) ÷ 10⁹` | Logical byte bandwidth, base 10 |
| `GiB/s` | `logical bytes ÷ time(s) ÷ 2³⁰` | Logical bandwidth, base 2 |
| Cache/TLB misses | Counters when CPU, OS, and permissions allow | Hardware events have vendor-specific definitions; verify |
| Allocation/GC | Relevant profiler/JFR/JMH GC profiler | Separate runtime overhead from locality |

**Logical bytes are not actual measured DRAM bytes.** Prefetching, repeated misses, cache-line fills, writebacks, and reuse make real traffic differ from `N×bytesPerElement`.

### Calculation example, not actual measured output

Suppose an **8 MiB** scan takes **2 ms**:

\[
B_{\text{logical}} =
\frac{8\times 2^{20}\text{ B}}{0{,}002\text{ s}}
\approx 4{,}19\text{ GB/s}.
\]

If that represents 1,048,576 `long` elements:

\[
\frac{2{,}000{,}000\text{ ns}}{1{,}048{,}576}
\approx 1{,}91\text{ ns/element}.
\]

These two numbers only illustrate **unit conversion**. You cannot deduce any CPU's L1/L2/L3 sizes from them.

## 7. Java benchmark with JMH: setup outside timed scope

**JMH** (*Java Microbenchmark Harness*) handles warm-up, measurement iterations, JVM forks, and benchmark result consumption. The code below uses **Java 17** features and JMH annotations, requiring a project with JMH dependencies and build setup; **it is not plain Java with JMH built in**.

Two separate `@State` classes share `payloadBytes`, while element counts for `long[]` and `int[]` differ so target payloads match. Arrays are built in `@Setup(Level.Trial)`, and only reads run inside `@Benchmark`.

~~~java
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 500, timeUnit = TimeUnit.MILLISECONDS)
@Measurement(iterations = 8, time = 500, timeUnit = TimeUnit.MILLISECONDS)
@Fork(2)
public class CacheSizeSweepBenchmark {

    @State(Scope.Thread)
    public static class SequentialData {
        @Param({
            "8192", "32768", "131072", "524288",
            "2097152", "8388608", "33554432"
        })
        public int payloadBytes;
        public long[] values;

        @Setup(Level.Trial)
        public void setup() {
            if (payloadBytes <= 0 ||
                payloadBytes % Long.BYTES != 0) {
                throw new IllegalArgumentException("payloadBytes");
            }
            int n = payloadBytes / Long.BYTES;
            values = new long[n];

            for (int i = 0; i < n; i++) {
                values[i] = i % 97;
            }
        }
    }

    @State(Scope.Thread)
    public static class ChaseData {
        @Param({
            "8192", "32768", "131072", "524288",
            "2097152", "8388608", "33554432"
        })
        public int payloadBytes;
        public int[] next;
        public int start;

        @Setup(Level.Trial)
        public void setup() {
            if (payloadBytes <= 0 ||
                payloadBytes % Integer.BYTES != 0) {
                throw new IllegalArgumentException("payloadBytes");
            }

            int n = payloadBytes / Integer.BYTES;
            next = new int[n];

            int[] order = new int[n];
            for (int i = 0; i < n; i++) order[i] = i;

            SplittableRandom rng = new SplittableRandom(20261213);
            for (int i = n - 1; i > 0; i--) {
                int j = rng.nextInt(i + 1);
                int temp = order[i];
                order[i] = order[j];
                order[j] = temp;
            }

            // One single cycle visiting all n indices.
            for (int i = 0; i < n; i++) {
                next[order[i]] = order[(i + 1) % n];
            }
            start = order[0];
        }
    }

    @Benchmark
    public long sequentialSum(SequentialData s) {
        long sum = 0;
        for (int i = 0; i < s.values.length; i++) {
            sum += s.values[i];
        }
        return sum;
    }

    @Benchmark
    public long dependentChase(ChaseData s) {
        int cursor = s.start;
        long checksum = 0;

        for (int step = 0; step < s.next.length; step++) {
            cursor = s.next[cursor]; // Address depends on prior load.
            checksum += cursor;
        }
        return checksum;
    }
}
~~~

### Validity explanation

- `@Param` uses **bytes**, not a shared N. At an 8 MiB payload, sequential has **1,048,576 `long` elements**, while chase has **2,097,152 `int` elements**. Compare each path against itself across payload sizes; never divide `ns/op` between the two benchmarks to infer a direct bandwidth/latency ratio.
- `@Setup(Level.Trial)` keeps allocation and shuffling outside timing. Hence this measures **accessing an already-constructed dataset**, not end-to-end creation.
- One permutation links into a **single cycle across all indices**, avoiding the bug of spinning in a tiny subset.
- Benchmarks **return checksums** so results are observed; separate functional tests should verify sums and full cycle coverage before running JMH.
- `@Fork(2)` and multiple iterations reduce single-process dependence; they do not remove CPU frequency shifts, background load, GC, or NUMA effects.
- `@State(Scope.Thread)` gives each thread separate state, yet does not prevent multiple concurrent threads from competing for shared LLC/bandwidth. Start measurements with **one thread**; multithreading is a separate experiment.

**Technical limit:** the chase method also pays loop overhead, checksum addition, index arithmetic, and TLB lookups; it is **not** a pure isolated single-load latency probe. Nor does JMH force the JVM to emit SIMD; verifying vectorization requires inspecting compiled assembly or suitable counters.

### Run command is illustrative only

Once the project configures JMH to build `benchmarks.jar`, a run command may look like:

~~~text
java -jar target/benchmarks.jar CacheSizeSweepBenchmark -prof gc -rf csv
~~~

Do not assume that JAR already exists; file names depend on your build. When reading `Score = ns/op`, compute:

\[
\text{scanNsPerElement}
=\frac{\text{scanNsPerOp}}{\text{payloadBytes}/8},
\quad
\text{chaseNsPerStep}
=\frac{\text{chaseNsPerOp}}{\text{payloadBytes}/4}.
\]

The 32 MiB parameter in chase uses a 32 MiB `int[] next` and temporarily holds a 32 MiB `int[] order` during `setup`. Ensure enough heap/RAM for **both auxiliary arrays**, not only the benchmark payload.

## 8. Exploratory experiment with Node.js TypedArray

In a JavaScript environment, you can run `cache-sweep.mjs` with modern Node.js. The goal is observing a **sequential scan** over `Float64Array`, allocating arrays outside timing, warming code beforehand, and verifying checksums.

~~~js
// cache-sweep.mjs
import { performance } from "node:perf_hooks";

const SIZES = [
  1024, 4096, 16384, 65536,
  262144, 1048576, 4194304
]; // Equivalent to 8 KiB -> 32 MiB payload.

const TARGET_ELEMENTS = 8 * 1024 * 1024;
const TRIALS = 7;
let sink = 0;

function scan(data, passes) {
  let sum = 0;
  for (let p = 0; p < passes; p++) {
    for (let i = 0; i < data.length; i++) {
      sum += data[i];
    }
  }
  return sum;
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

function measure(n) {
  const data = new Float64Array(n);
  let expectedOnePass = 0;

  for (let i = 0; i < n; i++) {
    data[i] = i % 97;
    expectedOnePass += data[i];
  }

  const passes = Math.max(1, Math.ceil(TARGET_ELEMENTS / n));
  const expected = expectedOnePass * passes;
  const observations = [];

  for (let i = 0; i < 3; i++) {
    sink += scan(data, Math.min(passes, 4)); // Warm-up.
  }

  for (let trial = 0; trial < TRIALS; trial++) {
    const begin = performance.now();
    const result = scan(data, passes);
    const elapsedMs = performance.now() - begin;

    if (result !== expected) {
      throw new Error("Checksum mismatch at N=" + n);
    }
    sink += result;
    observations.push(
      elapsedMs * 1_000_000 / (n * passes)
    );
  }

  return {
    payloadKiB: n * 8 / 1024,
    nsPerElementMedian: median(observations),
    nsPerElementMin: Math.min(...observations),
    nsPerElementMax: Math.max(...observations)
  };
}

for (const n of SIZES) {
  console.log(measure(n));
}

console.log("sink", sink);
~~~

### Limitations to record alongside results

1. `Float64Array` has 8-byte elements, yet still involves JavaScript runtime objects/views/GC and memory mapping.
2. `TARGET_ELEMENTS` keeps roughly the same **elements summed** per trial; for small N, many passes cause strong cache reuse. This is a **steady-state scan**, not first-touch.
3. `performance.now()` carries system noise and resolution limits; each trial must do enough work so timer overhead does not dominate.
4. A global `sink` and sum check prevent discarding results, yet **do not guarantee identical compiler optimizations**.
5. Sweeping sequentially from smallest to largest is convenient for illustration; for serious studies, **reverse or shuffle size order** across runs/processes.
6. Median/min/max across seven trials is exploratory information, not a substitute for forks, confidence intervals, and profiling.
7. Never compare Node `ns/element` directly against Java JMH as if both loops executed the same instruction count.

## 9. Designing measurements to avoid confounding time and work

A disciplined checklist:

| Factor | Decision to record |
| --- | --- |
| CPU | Model, core count, SMT, shared LLC, throttling status |
| RAM and NUMA | Capacity, nodes, page size/huge pages if relevant |
| Operating system | Version, background processes, scheduling/core affinity |
| Runtime | JVM/Node version, flags, JIT, GC, heap |
| Data | Type, bytes, N, seed, initialization, alignment when controlled |
| Workload | Sequential/stride/chase, read-only vs. read-modify-write |
| Results | Expected checksum, invariants, observable output |
| Warm-up | Present/absent, rounds, whether allocation sits inside or outside |
| Samples | Trials, forks, median/percentiles, error/dispersion |
| Run order | Small→large, large→small, or shuffled across runs |
| Analysis | `ns/element`, effective bandwidth, counters if available |

Running all small sizes first and large sizes last can create a false trend as **the CPU heats up, boost drops, or background tasks start**. Re-test in reversed/shuffled orders across independent forks.

**CPU affinity** can reduce core-migration jitter while altering cache sharing/NUMA; state explicitly whether it was used. Never alter production OS settings just to make a benchmark look cleaner.

## 10. Reading charts without mislabeling cache levels

Plot the X-axis as **payload bytes** on a log₂ scale or KiB/MiB ticks, and the Y-axis as **`ns/element`** (scan) or **`ns/step`** (chase). Keep separate curves per algorithm and show dispersion across runs.

**Hypothetical illustrative shape**, not measured data:

~~~text
Cost / element
    ^
    |                             _________
    |                       _____/
    |                 _____/
    |         _______/
    |________/
    +------------------------------------------> working set (log scale)
      small     medium         large     very large

Transition regions may be blurry, shifted, or barely visible.
~~~

Results table for **learners to populate from real runs**:

| Payload | Scan median ns/element | Chase median ns/step | Dispersion / forks |
| --- | ---: | ---: | --- |
| 8 KiB | *not measured* | *not measured* | *not measured* |
| 32 KiB | *not measured* | *not measured* | *not measured* |
| 128 KiB | *not measured* | *not measured* | *not measured* |
| 512 KiB | *not measured* | *not measured* | *not measured* |
| 2 MiB | *not measured* | *not measured* | *not measured* |
| 8 MiB | *not measured* | *not measured* | *not measured* |
| 32 MiB | *not measured* | *not measured* | *not measured* |

If a jump appears between 256 KiB and 512 KiB, a sound tentative conclusion is:

> Per-element cost on **the tested workload, runtime, and machine** shifted in this working-set region across three independent runs. A change in useful cache/locality or TLB may have contributed; finer sampling, repeated runs, and further evidence are needed.

Never write:

> The CPU is proven to have an exact 256 KiB L2 cache.

Timing measurements alone **do not uniquely identify** a specific cache level.

## 11. Cold, warm, and streaming are three different conditions

Memory regions change state as a program runs:

~~~text
Allocate new array
    ↓
First write / first-touch: page faults and zeroing may occur
    ↓
Warm-up: JIT, caches, and TLB change state
    ↓
Repeated scans of same array: steady-state / reuse
    ↓
Other work runs: caches are evicted/affected
~~~

A small array scanned repeatedly can stay close to the CPU, whereas an array larger than useful caches keeps requiring distant memory fetches on subsequent scans. Yet “data used repeatedly” **does not guarantee** all elements remain in one specific cache.

### Three measurements to separate

| Measurement type | Cost portion measured | Should not extrapolate to |
|---|---|---|
| **Steady-state hot loop** | Scanning prepared data after warm-up | Full allocation, parsing, or structure construction cost |
| **First-touch / new allocation** | Allocation, initialization, page faults, initial reads/writes | Pure data-cache latency |
| **Streaming fresh batches** | Scanning distinct arrays/chunks matching real streams | Performance of a fixed array pinned in cache |

In the JMH example, `@Setup(Level.Trial)` keeps allocation outside `@Benchmark`. In the Node example, `Float64Array` is built before the clock starts, and multi-pass loops amortize startup noise. Therefore **neither measures first-touch**.

### Can caches be made completely “cold” before every measurement?

There is no portable instruction in pure Java or JavaScript guaranteeing L1/L2/L3 are all empty. Scanning a huge unrelated array for **cache-thrashing** evicts many lines yet simultaneously perturbs TLB, prefetcher, memory controller, CPU frequency, and bandwidth. That creates a **cold-ish** experiment, not a clean cache reset.

If narrow conclusions about cold latency are needed, use hardware-appropriate tools and techniques, documenting the exact procedure. **Never mix warm and cold points** on the same curve as if measured under equal conditions.

## 12. Four causes of inflection points other than “out of cache”

### 12.1. TLB and page-level working set

CPUs use the TLB to accelerate virtual-to-physical address translation. A random access chain spanning many **memory pages** can trigger TLB misses and page walks as array size grows. That is a different cost from a cache line missing in data cache.

Additional tests:

- Vary stride to change how many pages are touched.
- Compare against sequential scans of the same payload.
- Record page size, huge pages, and NUMA if applicable.
- Collect TLB/page-walk counters when hardware and permissions permit.

Never write “N exceeded L2” when data is actually dominated by TLB misses.

### 12.2. Cache associativity and conflict misses

Total capacity is not the whole story. Caches are organized into sets and ways; distinct addresses can map to the same set and evict each other. Thus a particular stride or alignment can trigger more misses than sequential scanning even when the working set is **smaller than nominal capacity**.

Test multiple offsets/alignments, strides, and seeds where controllable; verify repeatability before concluding.

### 12.3. Prefetching and memory-level parallelism

A sequential scan issues many independent loads, giving the CPU opportunities to predict upcoming data and overlap memory requests. Once data exceeds cache, speed **may degrade smoothly** if prefetching and bandwidth keep up. Pointer chasing depends on prior loads, hiding far less latency; its `ns/step` curve can shift sharply at the same payload.

### 12.4. CPU, runtime, and environment

The JIT can recompile code, GC can pause execution, the OS can migrate threads across cores, and thermal throttling can lower CPU clocks. With multiple threads, LLC and bandwidth suffer contention. Any sudden jump must be cross-checked against **runtime metrics and cross-run variance**, not attributed blindly to array size.

## 13. Using hardware counters to test hypotheses

Timing is an **observation**. Concluding “caused by cache misses” is an **explanation** requiring evidence.

On supported platforms, tools can read CPU performance monitoring unit (PMU) counters: cache references/misses, LLC load misses, dTLB load misses, page walks, stalled cycles, branch misses, instructions, and memory bandwidth. On Linux, for instance, `perf` can be used when permitted; other OSes have corresponding CPU profilers.

However:

- Counter names and event definitions **are not uniform across all CPUs**.
- Counters can suffer multiplexing, VM restrictions, or lack of privileges.
- A “cache misses” event may not represent **every** data load at every cache tier.
- Hardware prefetching, sampling, and miss counting depend on microarchitecture.
- Some measurements incur profiler overhead, which must itself be measured.

Use **triangulation across three kinds of evidence**:

1. Normalized cost `ns/access` shifts in a payload range across repeated runs.
2. Relevant cache/TLB counters also shift in line with the hypothesis.
3. The effect shifts sensibly when changing **access patterns** while preserving work volume and results.

Without counters, state conclusions tentatively as **“consistent with the hypothesis”** rather than upgrading them to proven certainty.

## 14. From micro-measurements to AoS/SoA and hot/cold data

Measuring `long[]` alone cannot immediately answer “should the app replace `List<Particle>` with SoA?”. It illuminates only one **hardware facet**. Choosing a layout requires testing realistic workloads and conversion costs.

Consider a motion model:

~~~ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  label: string;
  debugNote: string;
}>;
~~~

Each tick needs only `x, y, vx, vy`. A columnar representation stores:

~~~text
Hot:
  x : Float32Array(N)  -> 4N B
  y : Float32Array(N)  -> 4N B
  vx: Float32Array(N)  -> 4N B
  vy: Float32Array(N)  -> 4N B

Cold:
  id -> label, debugNote, UI metadata
~~~

**Total hot payload = 16N bytes**, excluding allocation overhead and memory management state. At N = 65,536, that is **1 MiB**. Yet with **double buffering** so a renderer reads the old snapshot while simulation writes the new one, account for every read/written buffer; total working set increases.

| Model | Potential benefit | Cost / warning |
| --- | --- | --- |
| Logical AoS `Particle[]` | Reading one complete particle is straightforward | Object references, layout/GC, allocating new records if immutable |
| Hot SoA `Float32Array` | Contiguous numeric columns, easy batch scans | Must maintain ID→slot, synced column order, clear ownership |
| SoA + cold metadata | Avoids reading labels/debug fields every tick | Cold lookup adds indirection; must sync versions |
| ECS chunks | Systems process homogeneous entity subsets | Archetype/chunk migrations, index/generation, system scheduling |

### Designing a fair comparison

1. Use **the exact same N**, identical input data, and identical update formula.
2. Specify mutation rules: in-place updates on an **exclusive** buffer vs. creating **immutable** copies; never compare two different ownership policies and blame layout for the whole gap.
3. Verify every coordinate, ID, and ordering against an independent reference.
4. Measure `T_convert` (record-to-column) and `T_tick` (per simulation step) separately.
5. Sweep K ticks (e.g., K = 1, 10, 100) to see if projection cost pays off.
6. Measure UI paths reading cold metadata, GC, snapshots, live memory, and latency distributions.
7. Sweep N by **hot working-set size**, not object count alone.

A conceptual cost model:

\[
T_{\text{SoA}}
\approx T_{\text{convert}}
+K\times T_{\text{tick,SoA}}
+T_{\text{refresh}}.
\]

\[
T_{\text{AoS}}\approx K\times T_{\text{tick,AoS}}.
\]

This equation is for **forming hypotheses**, not predicting exact wall-clock times. For small K, projection can cost more than locality saves; for large K, multi-tick savings can offset conversion.

**DOP does not demand SoA at all costs.** It demands choosing representations justified by contracts, workloads, and measured evidence.

## 15. ECS, batching, SIMD, and multi-worker effects

In ECS, a system typically reads/writes component sets per chunk. For `MovementSystem` using four `Float32Array` columns, theoretical per-chunk working set is:

\[
W_{\text{chunk}}\approx
N_{\text{chunk}}\times(4+4+4+4)
+W_{\text{scratch}}.
\]

At `N_chunk = 4,096`, four columns give **65,536 bytes = 64 KiB** of payload, before scratch buffers or double buffering.

### Small chunks vs. large chunks

- **Chunks too small:** dispatch, task, synchronization, bookkeeping, and loop-boundary overhead rises.
- **Chunks too large:** hot/cold data crowds cache, reducing reuse; temporary buffers and single-job latency grow.
- **Too many workers:** cores contend for shared LLC and DRAM bandwidth; NUMA traffic and scheduling overhead increase.
- **False sharing:** two threads writing distinct variables inside the same cache line cause continuous cache-line ping-pong, even without a logical data race.

Test scaling from 1 → 2 → 4 → 8 workers in a **separate experiment**, keeping total N and operations equivalent. Measure **system-wide** throughput, per-worker latency, contention, memory traffic, and result correctness.

### SIMD does not emerge automatically from TypedArrays

Contiguous numeric arrays can enable compiler/runtime auto-vectorization for suitable math, yet it is never guaranteed. Data dependencies, branches, floating-point precision rules, and aliasing all matter. Verify:

- Accuracy and acceptable error tolerances.
- Cases where N is not divisible by vector width.
- Actual work executed.
- Reference equivalence when operations are reordered/grouped.
- Assembly/profiling if confirming the compiler actually emitted SIMD.

If you change **layout, thread count, and algorithm** at once, you cannot tell which factor drove the difference. Vary one controlled variable intentionally.

## 16. Reporting methodology and confidence levels

A performance study should provide enough detail for others to reproduce.

### Environment description template

| Field | What to record |
| --- | --- |
| CPU / cache topology | Model, core count, shared LLC; verification source |
| Memory / NUMA / page size | Configuration and access conditions |
| OS / scheduler | Version, core affinity, background tasks |
| JVM or Node | Vendor/version, compiler/GC flags, heap |
| Input | Type, N, payload bytes, seed, access pattern |
| Benchmark | Code version, warm-up, forks, measurement iterations |
| Metrics | `ns/op`, `ns/element`, logical GB/s/GiB/s, percentiles |
| Correctness | Checksums/invariants, number of elements visited |
| Counters | Event names and CPU scope if collected |
| Caveats | Background noise, NUMA, GC, thermal, missing data |

If `a` is the normalized median at a small size and `b` at a large size, the ratios:

\[
\text{ratio}=b/a,\qquad
\text{relativeChange}=(b-a)/a.
\]

Compare ratios only when **both measurements share the exact same definition**. If variation ranges overlap heavily or shifts fail to repeat across runs, report “no clear evidence” rather than forcing a threshold.

### Examples of sound phrasing

**Observation:** “On the documented test configuration, dependent-chase `ns/step` increased in the 256–512 KiB working-set range across three independent runs.”

**Hypothesis:** “A shift in effective cache/TLB residency may contribute; the exact cache level is undetermined without hardware counters and offset/stride checks.”

**Avoid writing:** “The CPU was proven to have L2 = 256 KiB,” based solely on timings at a handful of points.

## 17. Repeatable experimental workflow

~~~mermaid
flowchart TD
    A["Choose workload and correctness contract"] --> B["Calculate working set in bytes"]
    B --> C["Choose geometric size sweep"]
    C --> D["Warm-up, forks, and repeated runs"]
    D --> E["Verify checksum / invariants"]
    E --> F["Normalize ns/element, throughput"]
    F --> G{"Shift exceeds noise?"}
    G -->|"No"| H["Report insufficient clear evidence"]
    G -->|"Yes"| I["Sample denser, vary size ordering"]
    I --> J["Compare scan, stride, chase, and counters"]
    J --> K["Measure real pipeline + design decision"]
~~~

1. **Choose a linear-time operation:** growing N must not accidentally switch to `O(N log N)` work, map rehashing, or nested lookups.
2. **Calculate bytes:** record exactly which fields/columns are read/written and any auxiliary snapshots.
3. **Pick the N sequence:** KiB to MiB suited to RAM; no need for GiB without reason.
4. **Prepare properly:** arrays initialized, expected checksum known upfront.
5. **Warm-up and multiple runs:** stabilize JIT, watch GC, vary size order.
6. **Read normalized outputs:** raw `ns/op` misleads when invocations do varying work.
7. **Locate notable zones:** multiple data points and dispersion ranges, not one isolated spike.
8. **Test hypotheses:** vary access pattern, stride, alignment, and collect counters if available.
9. **Verify end-to-end:** measure parsing, allocation, projection, sync, queries, and output.
10. **State bounded conclusions:** report exactly what was observed and what cannot yet be inferred.

### Mandatory functional checks for benchmarks

| What to verify | Test |
| --- | --- |
| Sequential reads all N | Compare against sum formula or reference loop |
| Strided reads every element once | Across multiple strides, checksum equals sequential |
| Chase visits all N slots | Use visited bitmap; no duplicate index before returning to `start` |
| Varying N never overflows silently | Input values and accumulator type are wide enough |
| Data untouched by other workers | Explicit snapshot/ownership or synchronization |
| AoS and SoA share identical semantics | Compare all required fields, IDs, and order |
| Chunk split/merge is exact | No lost, duplicated, or mis-matched IDs/slots |
| Real results returned | Checksum is observed, not optimized away |
| First-touch measured separately | Never mix allocation/init with steady-state silently |
| Resource errors handled | Benchmark fails explicitly on OOM instead of faking a cache boundary |

## 18. Common mistakes

1. **Equating total RAM/heap with the working set.** The code touches four columns yet counts unread metadata.
2. **Comparing equal N across different types and calling payloads equal.** `int[]` is 4N bytes; `long[]` is 8N bytes.
3. **Comparing `ns/op` across different N and claiming the larger one suffered more cache misses.** It may simply be doing more work.
4. **Strided scans that skip elements.** Work volume drops, invalidating the comparison.
5. **Generating short random cycles.** Huge array yet tiny actual working set touched.
6. **Omitting checksums.** The JIT may eliminate or simplify unobserved work.
7. **Including allocation inside one measurement and calling it “cache latency”.** Page faults, zeroing, and GC are separate costs.
8. **Measuring a single run or single point.** Scheduling and JIT jitter easily create fake peaks.
9. **Blaming every inflection on L1/L2/L3.** It could be TLB, associativity, bandwidth, NUMA, or throttling.
10. **Assuming cache lines are always 64 bytes and cache sizes match across machines.** Verify topology.
11. **Sweeping small-to-large once.** CPU clock speed or thermals can drift over time.
12. **Equating logical payload with exact DRAM traffic.** Caches, prefetching, and writebacks make them differ.
13. **Equating typed arrays with auto-vectorization.** SIMD requires compatible algorithms and compiler support.
14. **Measuring SoA scans while ignoring build/copy/refresh costs.** End-to-end can be slower.
15. **Forgetting snapshot ownership.** Renderers or other workers may read buffers while you overwrite them.
16. **Taking a single average and claiming certainty.** Inspect distributions and independent runs.
17. **Skipping output checks when changing layout.** Wrong IDs, shifted columns, or wrong sums still look “fast” in benchmarks.
18. **Omitting runtime/hardware metadata.** Results become irreproducible and incomparable.

## 19. Practice exercises

**Exercise 1 — Payload.** For `long[]` arrays of 4,096, 65,536, and 1,048,576 elements, compute payloads in KiB/MiB. *Reference answers:* **32 KiB, 512 KiB, and 8 MiB**. Why can these numbers not be treated as total JVM heap?

**Exercise 2 — Charts and units.** One scan reads 8 MiB in **2 ms**. Compute decimal GB/s, binary GiB/s, and `ns/element` for 1,048,576 `long` elements. *Reference answers:* roughly **4.19 GB/s; 3.91 GiB/s; 1.91 ns/element**. Explain why these are not actual measured DRAM traffic bytes.

**Exercise 3 — Scan vs. chase.** On the same machine, sequential `ns/element` barely changes from 8 KiB to 8 MiB, while chase `ns/step` climbs earlier. Propose at least three hypotheses (MLP/prefetch, TLB, cache latency...) and follow-up tests.

**Exercise 4 — Exact element coverage with strides.** Write tests for `stridedSum(a,1)`, `stridedSum(a,8)`, and `stridedSum(a,64)`, confirming outputs match sequential sum when N is not divisible by stride.

**Exercise 5 — Valid random cycle.** For a 10,000-element `next[]`, build a permutation and link it into one cycle. Use a visited bitmap to confirm every index appears once before returning to `start`. Why does `next[i] = randomIndex` fail?

**Exercise 6 — Reading JMH.** Using `CacheSizeSweepBenchmark`, compute `ns/element` for scan and `ns/step` for chase at 8 KiB, 512 KiB, and 8 MiB payloads. Why do the two states have different element counts at the same `payloadBytes`?

**Exercise 7 — Warm/cold.** Design a steady-state benchmark on pre-initialized arrays and a first-touch benchmark including allocation. Point out which costs appear in the second and why not all of them belong to cache.

**Exercise 8 — Sampling transition zones densely.** An initial sweep shows a difference between 128 and 512 KiB. Propose five intermediate points, run counts, and reordering; state when evidence is still insufficient to label it an L2 limit.

**Exercise 9 — SoA working set.** `MovementSystem` has four `Float32Array` columns `x, y, vx, vy`, each with 65,536 elements. Compute hot payload. If `x/y` are double-buffered, which additional regions count during the update phase?

**Exercise 10 — Conversion costs.** Hold N entities constant and vary K = 1, 10, 100 ticks. Compare AoS records against SoA hot columns, measuring `T_convert`, `T_tick`, and output serialization. When does SoA fail to pay off despite faster ticks?

**Exercise 11 — Multi-worker ECS.** Scale from 1 to 8 workers with 4,096-entity chunks at 16 bytes hot payload/entity. Compute hot payload per chunk (**64 KiB**). Why can shared LLC, NUMA, and memory bandwidth make the optimal chunk size differ from single-threaded benchmarks?

**Exercise 12 — TLB and stride.** A sharp jump appears at page-sized strides unlike sequential scans. Propose how counters, stride variations, and page settings help distinguish TLB misses from capacity misses.

**Exercise 13 — Node exploration.** Run `cache-sweep.mjs` if your environment allows. Vary `TRIALS` and size order while preserving checksums across runs; explain three reasons JavaScript and JMH results can differ on the same CPU.

**Exercise 14 — SIMD and tails.** Write or describe a vector update loop whose length N is not divisible by vector width; compare outputs against an exact scalar loop across multiple N, including N=0 and N smaller than one vector. Why does lower time alone not prove the shift came from cache?

**Exercise 15 — Credible reporting.** Write two sentences: one **observation** from `ns/element` results and one **hypothesis** about cache/TLB, separating certainty levels. List environment, checksum, median, run count, counters, and verification tests required.

## Key takeaways

**Sweeping data size is a way to ask questions about locality, not an automated cache detector.** Measure by **bytes actually accessed**, hold work equivalent, verify checksums, normalize time by element/step count, and repeat multiple runs. Sequential scans tend to reflect **throughput/bandwidth**, while dependent access chains expose **latency** more clearly; TLB, associativity, prefetching, JIT, and OS effects can still produce inflection points.

In Data Oriented Programming, size-sweep results help test hypotheses about **AoS/SoA, hot/cold splitting, ECS chunks, batching, and SIMD**, yet final decisions must rest on **correctness, data contracts, ownership, conversion costs, synchronization, allocation/GC, and end-to-end performance**. A clean chart is valuable only when measurement conditions are disclosed and conclusions never outrun the evidence.
