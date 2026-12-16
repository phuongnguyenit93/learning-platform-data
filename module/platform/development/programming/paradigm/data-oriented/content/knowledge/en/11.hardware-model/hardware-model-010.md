# Limits of Hardware Reasoning Without Empirical Measurements

In the **Hardware Model** chapter of **Data-Oriented Programming (DOP)**, we study CPUs, caches, RAM, data locality, batch processing, and vectorization to inform design decisions. However, **understanding a hardware property is not enough to conclude that a piece of code will run faster**. A claim such as "contiguous arrays utilize caches, so they are definitely faster than objects" is a **performance hypothesis**, not a measured fact.

Hardware executes programs inside a complex environment: compilers or JITs can alter machine code, CPUs predict branches and prefetch data, caches are shared with other tasks, the OS schedules threads, garbage collectors run unevenly, data may sit in RAM or cache, and an application may spend more time waiting on databases or networks than on the CPU. Consequently, architectural choices must rest on **models that generate sound hypotheses** paired with **measurements representative of the real problem**.

**Learning objectives:** know what hardware models can suggest and what they cannot prove; recognize factors that skew predictions; design benchmarks that test hypotheses; interpret results without confusing correlation with causation; and make evidence-based decisions when changing layouts, batching, ECS, or SIMD.

## 1. Distinguishing Knowledge, Hypotheses, and Evidence

Examine three types of statements:

1. **Background knowledge:** When scanning contiguous data, a *hardware prefetcher* generally has a better opportunity to work well than under unpredictable accesses. That is why locality is worth examining.
2. **Conditional hypothesis:** For a workload scanning a single numeric field across many records, moving from an array of objects to a typed array may cut unneeded bytes read and improve speed.
3. **Measured conclusion:** On a specific dataset, runtime, hardware, compilation flags, and test conditions, version B showed lower median latency than version A by a measured margin while satisfying correctness requirements. Only this is a conclusion, and only for **the tested scope**.

You cannot leap directly from (1) to (3). For example, if data is small enough to fit completely in cache, or a loop spends most of its time in function calls or condition checks, changing layout may deliver no meaningful gain. In some cases, the compiler already optimized the original representation, yielding equivalent performance for both versions.

| Common Claim | What May Be True | What Remains Unproven |
|---|---|---|
| "AoS has many objects so it's slow" | Can increase indirection and metadata | Where objects actually live, how the JIT optimizes them, how many fields the workload uses |
| "SoA is contiguous so it's fast" | Can cut bytes read when few columns are needed | Conversion overhead, ID lookups, multi-column updates, and synchronization |
| "Fewer allocations will be faster" | Can ease GC pressure | Whether GC actually dominates latency |
| "Fewer branches will be faster" | Can cut hard-to-predict branches | Whether current branches actually mispredict often, and whether the alternative costs more |
| "SIMD processes multiple elements at once" | True of vectorization principles | Whether compiler/runtime emits SIMD, data fits, and overhead is recouped |
| "Cache misses are very expensive" | True that they can raise latency | Miss count, overlap via out-of-order execution, and whether the program is waiting on RAM |

An essential habit of a data-oriented designer is **tying every optimization choice to a mechanism and a measurement capable of falsifying the hypothesis**.

## 2. The Memory Hierarchy Model: Useful, Not an Exact Runtime Map

Modern computers typically have registers, cache levels, RAM, and persistent storage. Accesses closer to the processor generally have lower latency than farther tiers, yet that is strictly a **qualitative model**:

```mermaid
flowchart TD
    CPU["CPU core: registers, pipeline"] --> L1["L1 cache"]
    L1 --> L2["L2 cache"]
    L2 --> L3["L3 cache / last-level cache"]
    L3 --> RAM["RAM"]
    RAM --> IO["Storage / network / database"]
```

This diagram is a simplified mental picture; it **does not claim** every CPU has exactly three cache levels, identical sharing topology, or that every access walks tier by tier sequentially. In reality there are also split instruction/data caches, virtual memory, TLBs, write policies, prefetchers, buffers, cache-coherence protocols, and architectural differences.

### Why Knowing Cache Sizes Alone Is Insufficient

- **Working set differs from total dataset size.** A 1 GiB dataset does not mean every loop touches all 1 GiB; sometimes only a few kilobytes are read repeatedly.
- **A cache line is not "one object."** Data moves in fixed units; objects contain metadata and references, and real layout depends on the runtime.
- **Caches are shared and evicted.** Other tasks, the OS, or concurrent threads affect hit rates.
- **Prefetching alters outcomes.** Sequential access favors many prefetchers, yet effectiveness varies by CPU and access pattern.
- **Multiple memory requests can overlap.** A CPU does not always stall the entire pipeline on every cache miss; memory-level parallelism and data dependencies shape total runtime.
- **Virtual memory / TLB matters too.** Scattered page accesses can raise translation misses even when total bytes read barely change.

Therefore, saying "array A fits in L2 so it beats B" is only a hypothesis until you know **actual size, allocation layout, working set, hit rates, and executed machine code**.

## 3. Latency and Throughput Are Two Different Quantities

A read's **latency** is the time from issuing a request until the result is ready. **Throughput** is the amount of work or data completed over a period of time. The two are related yet non-interchangeable.

Examples:

- Scanning a numeric sequence contiguously can exploit memory bandwidth well even when total data exceeds cache.
- Following pointers from node to node creates a **dependency chain**: you must fetch the next address before continuing, making latency hard to hide.
- Independent requests let the CPU keep multiple memory accesses in flight; "one cache miss takes many cycles" does not imply total cost equals miss count multiplied by single-miss latency.
- A system achieving high throughput under many concurrent requests can still suffer poor **p99 latency** from queues, locks, or resource contention.

When stating goals, specify: **single-request response time**, **elements/s**, **bytes/s**, **CPU usage**, **peak memory**, or **p95/p99 latency**. Saying merely "faster" leaves unclear what should be measured.

## 4. Bounding Models: Sanity Checks, Not Certain Predictions

Two classic useful models are **Amdahl's law** and **Roofline**.

### 4.1. Amdahl: Speeding Up One Part Does Not Scale the Whole System Equally

Suppose the part to optimize accounts for fraction `p` of total time, and can be accelerated by factor `s`. In the simple model, overall speedup is:

\[
S_{\mathrm{total}} = \frac{1}{(1-p)+\frac{p}{s}}
\]

For instance, if a loop takes **20%** of request time and we speed up that loop **4×**, then:

\[
S_{\mathrm{total}} = \frac{1}{0.8+0.2/4} \approx 1.176
\]

So total request time improves by only about **17.6%** under the model, not 4×. If total time goes mostly to waiting on network or database calls, optimizing a small loop's memory layout has bounded payoff.

**Model limits:** `p` must be measured on real workloads. After optimizing, cost distribution can shift; adding parallelism, contention, or I/O changes can also diverge from the simple formula.

### 4.2. Roofline: Bounded by Compute or Bandwidth

For a numeric kernel, **arithmetic intensity** is defined roughly as useful operations per byte transferred across a chosen memory boundary:

\[
I = \frac{\text{Useful operations}}{\text{Bytes transferred}}
\]

The ideal Roofline model expresses the performance ceiling:

\[
P \le \min(P_{\mathrm{peak}},\; B_{\mathrm{sustained}}\cdot I)
\]

where `P_peak` is peak compute throughput under defined conditions and `B_sustained` is sustained bandwidth at the examined memory tier.

Illustrative example: reading **two Float64 columns**, **1,000,000 elements** each. Together the two columns occupy roughly **16 MB (decimal)** of raw numeric data. If we **assume** 40 GB/s effective bandwidth and the kernel must read all 16 MB from that tier, data transfer alone has an ideal lower bound around:

\[
\frac{16\,000\,000\ \text{bytes}}{40\,000\,000\,000\ \text{bytes/s}}
= 0.0004\ \text{s} = 0.4\ \text{ms}
\]

**0.4 ms is not a runtime forecast.** The 40 GB/s bandwidth assumption is unmeasured, data may reside in cache or generate extra bytes, and the loop must still execute instructions, checks, and control flow. If the compiler elides the loop because outputs go unused, "measured" time is meaningless too.

Roofline helps ask "does this look bandwidth-bound or compute-bound?", yet it does not replace real profiling—especially with random accesses, branches, synchronization, or I/O-heavy workloads.

## 5. Hardware Variables That Frequently Break Predictions

| Factor | How It Can Affect Results | What to Verify |
|---|---|---|
| **Cache hierarchy & locality** | Reading one field in a large object may load unused bytes | Working set, cache misses, scan speed |
| **TLB & paging** | Scattered page accesses cost translation; low RAM can trigger paging | Page faults, TLB misses (if supported), physical RAM |
| **Branch prediction** | Hard-to-predict branches can flush the pipeline | Branch misses, input data distribution |
| **Out-of-order execution** | Overlaps independent instructions and memory requests | Data dependencies, exploited ILP/MLP |
| **SIMD / vectorization** | One instruction handles multiple lanes given suitable data and ops | Actual machine code, throughput, gather/shuffle cost |
| **Cache coherence** | Multiple threads writing the same line/region contend | Contention, false sharing, thread count |
| **NUMA** | Accessing memory on a remote node differs from local node | Thread/memory placement and pinning policy |
| **Thermal / power management** | Clock speeds and power budgets shift over sustained load | Thermals, throttling, DVFS/turbo, result stability |
| **I/O & queues** | Network, filesystem, or database time can dwarf CPU time | End-to-end traces, queue wait times |

Not every factor is present on every machine or observable with the same tools. The table's purpose is to **spot confounding variables and build testable hypotheses**, not to recite buzzwords as proof.

## 6. AoS and SoA Example: Two Layouts, One Computation

Suppose a simulation stores positions and velocities of many entities. An analytics step needs only **the X coordinate**; we want to compare two representations:

- **AoS (Array of Structures):** each element is an object containing `x`, `y`, `vx`, `vy`.
- **SoA (Structure of Arrays):** each field has its own buffer, such as a `Float64Array` for `x`.

### 6.1. Semantically Identical Contract and Test Data

```ts
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function createParticleData(n: number): Readonly<{
  aos: ReadonlyArray<Particle>;
  soa: ParticleColumns;
}> {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("n must be a non-negative integer");
  }

  const aos: Particle[] = [];
  const soa: ParticleColumns = {
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
  };

  for (let i = 0; i < n; i++) {
    const x = (i % 1000) * 0.25;
    const y = (i % 500) * 0.5;
    const vx = (i % 11) * 0.125;
    const vy = (i % 7) * -0.125;
    aos.push({ x, y, vx, vy });
    soa.x[i] = x;
    soa.y[i] = y;
    soa.vx[i] = vx;
    soa.vy[i] = vy;
  }
  return { aos, soa };
}

function sumXAoS(items: ReadonlyArray<Particle>): number {
  let sum = 0;
  for (let i = 0; i < items.length; i++) sum += items[i].x;
  return sum;
}

function sumXSoA(columns: ParticleColumns): number {
  let sum = 0;
  for (let i = 0; i < columns.x.length; i++) sum += columns.x[i];
  return sum;
}
```

From a mechanical standpoint, SoA `x` is contiguous, so it **may** read less off-target data than scanning objects that also hold `y`, `vx`, and `vy`. Yet to conclude SoA is better, you need real latencies across chosen dataset sizes and runtimes.

Even if `sumXSoA` runs faster, that **does not prove** SoA is always better: updating all four fields may behave differently; AoS is convenient for per-entity operations; adding/removing entities or mapping ID → slot creates separate costs for SoA.

### 6.2. Verify Correctness Before Performance

```ts
const tiny = createParticleData(10);
const left = sumXAoS(tiny.aos);
const right = sumXSoA(tiny.soa);
if (!Number.isFinite(left) || !Number.isFinite(right) ||
    Math.abs(left - right) > 1e-9) {
  throw new Error("Two versions computed different results");
}
```

The example uses `Float64Array` to preserve the same IEEE 754 double numeric type as JavaScript `number` properties. Switching to `Float32Array` can change results due to rounding. When comparing floating-point outputs, use a **context-appropriate tolerance** or numeric contract rather than blindly expecting exact equality.

## 7. Small Node.js Benchmark: One Test, Not Universal Proof

The TypeScript snippet below can sit alongside Section 6 in a TypeScript-configured Node.js program. It demonstrates preparing data outside the timed section, warming up both functions, consuming outputs to avoid dead benchmarks, repeating runs, and alternating execution order.

```ts
import { performance } from "node:perf_hooks";

const SAMPLE_COUNT = 300_000;
const ITERATIONS_PER_SAMPLE = 20;
const PAIRS = 20;
const dataset = createParticleData(SAMPLE_COUNT);

const calculateA = () => sumXAoS(dataset.aos);
const calculateB = () => sumXSoA(dataset.soa);

if (Math.abs(calculateA() - calculateB()) > 1e-6) {
  throw new Error("Must not benchmark differing results");
}

// Warm-up outside timed region. Warm-up depth must fit the runtime.
let checksum = 0;
for (let i = 0; i < 10; i++) {
  checksum += calculateA() + calculateB();
}

function measureAverageMs(operation: () => number): number {
  const start = performance.now();
  for (let i = 0; i < ITERATIONS_PER_SAMPLE; i++) {
    checksum += operation();
  }
  return (performance.now() - start) / ITERATIONS_PER_SAMPLE;
}

const timesA: number[] = [];
const timesB: number[] = [];
for (let pair = 0; pair < PAIRS; pair++) {
  // Avoid letting one version always benefit from fixed execution order.
  if (pair % 2 === 0) {
    timesA.push(measureAverageMs(calculateA));
    timesB.push(measureAverageMs(calculateB));
  } else {
    timesB.push(measureAverageMs(calculateB));
    timesA.push(measureAverageMs(calculateA));
  }
}

function median(values: ReadonlyArray<number>): number {
  if (values.length === 0) throw new Error("Missing measurements");
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[mid]
    : (sorted[mid - 1] + sorted[mid]) / 2;
}

console.log({
  medianAoSMs: median(timesA),
  medianSoAMs: median(timesB),
  checksum,
});
```

**No empirical measurements are claimed here.** You must run the test on your target environment across multiple independent executions before drawing conclusions. This is merely an illustrative harness, not a full benchmarking framework.

Points to watch:

1. **Keep measured subjects equivalent.** Both functions sum X over the exact same data in the same order; do not mix AoS/SoA construction time into scan speed measurements.
2. **Measure creation/conversion separately.** If incoming data is AoS and processed only once, converting to SoA may cost more than scan savings.
3. **Reduce clock noise.** If a single pass is tiny, loop enough times per sample; CPU clocks, GC, and OS still create variance.
4. **Warm up without assuming the JIT never shifts.** Size distributions, object shapes, and value types can trigger JIT deoptimization after warm-up.
5. **Consume calculation outputs.** `checksum` discourages eliding unused work, though inspecting emitted code/optimizer diagnostics is still needed for strict conclusions.
6. **Never treat one run as truth.** Each execution faces GC, scheduling, thermals, and background processes.
7. **Report consistent units.** E.g., milliseconds per scan averaged across iterations; do not compare against nanoseconds per single operation elsewhere.

For Java, C/C++, Rust, or other environments, use benchmark harnesses and profilers suited to those runtimes; never extrapolate Node.js numbers directly to the JVM or native code.

## 8. What Do Benchmarks Easily Mis-Measure?

| Bias | Symptom | How to Mitigate |
|---|---|---|
| **Cold vs. warm cache** | Later-running variant is faster because data stays cached | Alternate order; measure both cold and warm as fits production |
| **Warm-up / JIT** | Early runs slow, later steady; possible deopt | Warm up, inspect result distributions, use profiler/JIT diagnostics |
| **Dead-code elimination** | Work disappears because results go unused | Checksum / controlled side effects; inspect assembly if critical |
| **Constant folding** | Benchmark measures precomputed values | Use dynamic yet controlled inputs |
| **GC and allocations** | Occasional sudden slow samples | Measure allocations and GC; do not drop outliers arbitrarily |
| **Order effects** | A always wins by running first or B enjoys warm cache | Interleave/reverse order, multiple independent runs |
| **Unrepresentative input** | Tiny, uniform, or all-zero data | Match production sizes, distributions, and edge cases |
| **Contention** | Other threads, services, or VMs share the host | Log background load; use stable production-like hosts |
| **Debug vs. release** | Running unoptimized builds or heavy instrumentation | Measure production-equivalent builds |
| **Wrong metric** | Measuring throughput when product needs p99 | Define SLOs and measure the matching latency/throughput |

**Never delete "outliers" just because they look ugly.** For p99 latency targets, those slow runs may be the most important ones. If a corrupted sample has a known cause to exclude, document the exact rule and reason rather than cherry-picking favorable numbers.

### Measurements Must Report Distributions, Not Just Averages

An illustrative table **strictly for practicing interpretation, not actual benchmark results**:

| Variant | Hypothetical Median | Hypothetical p95 | Hypothetical Extra Memory |
|---|---:|---:|---:|
| AoS | 4.8 ms | 6.1 ms | Low if data already starts in AoS |
| SoA | 3.9 ms | 7.4 ms | Needs extra column buffers if converted |

If median is the priority, SoA looks worth investigating; if p95 is the priority, the hypothetical numbers warn about tail latency. **Insufficient evidence** to conclude from this table alone: you need multiple runs, GC tracking, conversion times, variance bounds, and real workloads. Do not treat a tiny gap in one run as solid proof.

## 9. Memory Regions and Layouts Change Behavior with Problem Size

A benchmark can reverse outcomes as `N` varies:

- **Very small N:** loop, call, check, and JIT overhead can outweigh RAM reads; both layouts may sit in cache.
- **Medium N:** data crosses a cache boundary, making locality and prefetch differences visible.
- **Very large N:** bandwidth limits, paging, GC, cache sharing, NUMA, or parallelism can dominate.

Therefore, measure **performance curves across sizes**, not a single `N`:

```text
N:          100      10,000     1,000,000     10,000,000
AoS time:   measure  measure    measure       measure
SoA time:   measure  measure    measure       measure
Memory:     measure  measure    measure       measure
GC:         measure  measure    measure       measure
```

Never fill in predicted numbers in place of measurements. A crossover point between two curves often shows that decisions must hinge on **actual production data sizes**.

## 10. Branches, SIMD, and Algorithms: Which Mechanism to Optimize?

### 10.1. Branches Are Not Always "Bad"

Consider numeric filtering:

```ts
function sumPositive(values: Float64Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    if (values[i] > 0) sum += values[i];
  }
  return sum;
}
```

If most elements are positive, the branch can be easy to predict. If positive/negative signs fluctuate unpredictably, it can become harder to predict. Replacing `if` with formulas or bit tricks is not automatically faster—it may add operations, introduce dependencies, or alter `NaN`, `-0`, and overflow semantics. Measure with **representative input distributions**.

### 10.2. SIMD Is a Possibility, Not an Automatic Property of Typed Arrays

Vectorization can boost throughput for uniform operations on contiguous sequences, depending on compiler/JIT, instruction set, alignment, loop-carried dependencies, and data. Some floating-point reductions restrict reordering addition when bitwise reproducibility is required.

If a `Float32Array` variant beats `Float64Array`, verify **result accuracy** and **conversion cost**. Never claim equivalence when the computation contract forbids the precision loss.

### 10.3. Algorithms Usually Matter More Than Layout Choices

A lookup across one million items can drop from an `O(n)` scan to expected near-`O(1)` ID indexing or `O(log n)` ordered search. For point lookups, switching AoS to SoA while still scanning the entire set can lose badly to choosing **the right algorithm or index**.

Conversely, if the workload scans every element, adding an index can slow writes without helping aggregation loops. Distinguish **algorithmic complexity improvements** from **hardware constant-factor improvements**.

## 11. Concurrency and False Sharing: More Threads Does Not Mean Linear Scaling

When multiple workers/cores update data, performance also depends on:

- **Lock contention:** threads waiting on shared locks or resources.
- **Cache coherence:** cores maintaining consistency across shared writes.
- **False sharing:** two threads writing **different** variables on the same cache line, bouncing line ownership back and forth.
- **Load imbalance:** one worker receiving heavier slices than others.
- **NUMA:** workers reading/writing remote-node memory, especially on multi-socket servers.
- **Scheduling and coordination overhead:** over-partitioning tasks can cost more than useful work.

For example, slicing an array by index works well for **read-only** scans. Yet if every thread increments a **global counter**, contention can erase parallel gains. Another strategy lets each worker compute a local subtotal and combine results at the end.

This ties **DOP** directly to performance: functions taking explicit inputs/index ranges, producing isolated outputs, and minimizing shared mutable state are easier to schedule and test. Even so, parallel optimizations must still measure **speedup, scalability, total memory bytes, and coordination overhead**, never extrapolating from core count.

## 12. Java/JVM, JavaScript/Node.js, and Native Code Have Different Costs

"Object," "array," and "struct" do not share a single memory representation across environments:

| Environment | Factors to Examine | What Not to Assume |
|---|---|---|
| **Java / JVM** | Heap, GC, JIT, escape analysis, vectorization, object/array headers | Every object survives to GC; every numeric loop uses SIMD |
| **JavaScript / V8 / Node.js** | JIT optimization/deoptimization, object shapes, GC, typed arrays, event loop | `number[]` behaves like `Float64Array`; every object has fixed size |
| **C / C++ / Rust / native** | Compiler optimizations, ABI, alignment, aliasing, padding, target arch | Structs pack without padding to exact field sum; compiler always vectorizes |
| **Database / analytics engine** | Queries, indexes, vectorized execution, page cache, I/O, network | Changing app-layer object layout always speeds up the whole system |

For instance, Java can optimize away certain allocations via escape analysis under suitable conditions, and JavaScript engines optimize stable object shapes; if input shapes keep changing, execution falls back to slower paths. Native code faces padding, alignment, and aliasing rules that paper analysis often misses.

**Do not use benchmark numbers from another language to decide for your product.** Use them to form hypotheses and pick experiments; final evidence must come from your actual runtime, version, optimization settings, and workload.

## 13. Finding the Bottleneck Before Changing Layout

An outside-in performance diagnostic workflow:

```mermaid
flowchart TD
    A["Define SLOs and workload"] --> B["Measure end-to-end / trace"]
    B --> C{"Where is most time spent?"}
    C -->|"Network / DB / I/O"| D["Measure queries, queues, I/O"]
    C -->|"CPU / memory"| E["Profile hotspots, allocations, GC"]
    D --> F["Propose fix targeting real bottleneck"]
    E --> G["Form cache / branch / layout / SIMD hypothesis"]
    G --> H["Microbenchmark + integration benchmark"]
    F --> I["Compare before/after, verify correctness"]
    H --> I
    I --> J{"Meets SLOs and trade-offs?"}
    J -->|"Yes"| K["Ship and monitor"]
    J -->|"No"| L["Keep baseline, investigate further"]
```

Measurement layers:

1. **End-to-end:** complete request or batch latency, throughput, p95/p99, CPU, and memory.
2. **Tracing / telemetry:** breakdown across database wait, network, queues, locks, and processing stages.
3. **Profiler:** identify CPU hotspots, allocations, GC, and contention; some tools surface hardware counters.
4. **Microbenchmark:** isolate one operation to test a specific hypothesis about layout/branch/SIMD.
5. **Integration or canary benchmark:** confirm gains survive concurrent requests, I/O, realistic data, and continuous updates.

**Microbenchmarks do not replace integration benchmarks.** A loop 40% faster that accounts for 5% of request time will not speed up requests by 40%; furthermore, extra conversion cost or memory growth can degrade real-world performance.

## 14. Documenting Results So Others Can Reproduce Them

Every benchmark report should record:

| Section | What to Record |
|---|---|
| **Goal** | Lower p95 latency, higher throughput, or lower memory? |
| **Workload** | Sizes, distributions, scan counts, read/write ratios, consumer count |
| **Baseline & variant** | Exact changes made: AoS → SoA, indexing, batch size... |
| **Environment** | CPU model, core count, RAM, OS, runtime/compiler and versions, settings |
| **Methodology** | Warm-up, run count, A/B ordering, sample duration, memory/GC measurement |
| **Results** | Units, median, p95/p99 where relevant, throughput, variance |
| **Correctness** | Equivalent outputs; invariants and edge cases verified |
| **Limits** | Is the dataset representative? Was the environment quiet/stable? |
| **Trade-offs** | Layout conversion cost, allocations, code complexity, data ownership |
| **Decision** | Ship, investigate further, or reject; criteria for revisiting |

Example of a **properly scoped** conclusion:

> Under the recorded configuration and dataset, for single-column scans at specified size N, SoA achieved a lower median than AoS. Results do not prove gains for multi-field updates, small datasets, other hardware, or end-to-end request latency; conversion overhead and memory footprint must be measured before changing architecture.

Never write "SoA beats AoS in all cases" from a single microbenchmark.

## 15. Design-Change Decision Checklist

Before changing a data structure or optimizing for hardware, answer:

1. **Which bottleneck was measured?** CPU, RAM, GC, I/O, locks, or queues?
2. **Which workload has the issue?** One function, one endpoint, one batch, one data size, or all?
3. **What mechanism is expected to help?** Fewer bytes read, fewer lookups, fewer branch mispredictions, SIMD friendliness, or fewer allocations?
4. **Is there a falsifiable hypothesis?** Moving AoS → SoA, which metric must move, and what result refutes the hypothesis?
5. **Is there a verified baseline?** Outputs must match under arithmetic and business contracts.
6. **What is the conversion cost?** Buffer creation, index upkeep, add/remove/update costs, serialization/DTO mapping.
7. **Have multiple sizes and distributions been measured?** Hot/cold paths, read/write mixes, edge cases.
8. **Are there concurrency impacts?** Ownership, aliasing, false sharing, snapshots, and locks.
9. **Are there memory and tail-latency impacts?** p95/p99, GC, compaction, or rehashing.
10. **Has it been measured integrated?** Kernel gains must remain meaningful at the system level.
11. **Are readability and maintainability preserved?** Tiny gains with huge complexity may not be worth it.
12. **Is there a monitoring and rollback plan?** Test gains may evaporate as production data grows.

## 16. Self-Check Exercises

### Scenario A — "Objects Are Definitely Slow"

A teammate proposes converting all application objects into `Float32Array` because "cache lines are small and SIMD is faster." The dataset has 500 items, each request accesses one object by ID, and most request time waits on the database. How do you respond?

> **Hint:** Determine how much time CPU actually takes, whether tasks even scan all 500 items, whether Float32 precision is acceptable, and the cost of conversion/ID lookup. Use end-to-end traces; if the kernel is not a hotspot, changing layout may deliver negligible benefit.

### Scenario B — Benchmark Winner Flips with N

At `N = 100`, AoS looks faster; at `N = 1,000,000`, SoA looks faster. Is this proof that the measurement is broken?

> **Hint:** Not necessarily. Overhead, working set/caches, JIT, and bandwidth shift with size. Measure across many points, repeat independently, and check correctness, data distributions, and common production sizes.

### Scenario C — Loop Sped Up 5×, Request Barely Faster

A numeric function is optimized 5× faster in a microbenchmark, yet request latency drops only 2%. Why?

> **Hint:** Apply Amdahl's law: the function may represent a tiny share of end-to-end time; requests also wait on DB/network, serialization, queues, or GC. Or the benchmark may be unrepresentative or introduce new layout conversion cost. Re-measure the time breakdown.

### Scenario D — Two Threads Handling Two Different Columns

Two workers update two separate counters, yet throughput drops when running in parallel. Which hardware factors could be involved?

> **Hint:** Check for false sharing if both counters sit on the same cache line, contention, memory bandwidth, scheduling, and NUMA. Never declare false sharing without data; test properly padded/aligned layouts and remeasure.

### Scenario E — Good Median, Bad p99

Version B has a lower median than A yet frequently exhibits very slow runs. The product enforces a strict p99 ceiling. Should you choose B?

> **Hint:** Not yet. Collect distributions across multiple runs; check GC, rehashing, compaction, contention, and workload shape. Decide against actual SLOs, not median alone. If possible, fix the tail-latency source and remeasure.

## Conclusion

**The limits of hardware reasoning without empirical measurements** lie in the gap between a sound theoretical model and a live program running amid many interacting forces. Caches, locality, TLB, branch prediction, SIMD, concurrency, and bandwidth are **mechanisms for forming hypotheses**, not guarantees of speedup. DOP organizes data and processing around clear contracts and limits uncontrolled mutation; DOD evaluates AoS, SoA, ECS, batching, and memory layouts. Yet decisions should be finalized only with **representative workloads, verified baselines, reproducible measurements, and full-system cost evaluation**. Use models to know **what to measure**, then let measured results decide **whether to optimize in that direction**.
