# Defining Hypotheses, Metrics, and Baselines Before Measuring

In a data processing system, replacing `Array.filter()` with a `for` loop, converting data from **AoS** to **SoA**, fusing multiple loops, using ECS, or writing SIMD can be attractive optimization directions. However, source code that *looks* simpler or executes fewer instructions does not by itself prove that the application is faster. The same change may reduce computation time while increasing allocation, layout conversion, memory access, or cross-thread synchronization costs.

To optimize on a sound basis, before every measurement you need to define three things: **which hypothesis is being tested, which metric reflects the outcome to be improved, and what the *baseline* is**. Without any one of these three, a benchmark easily turns into a race for nice-looking numbers that fails to answer the original product or engineering question.

In **Data Oriented Programming (DOP)**, explicit data contracts, minimizing mutable state, and separating processing from data models help keep experiments well-controlled. You can keep the exact same input set and the exact same output contract, then vary just one factor such as the data traversal path, memory layout, or batch size. This lesson belongs to the **Performance Measurement** chapter, presenting a methodology from formulating a hypothesis to designing a baseline, running experiments, reading results, and deciding whether to keep an optimization.

> **Principle:** Performance measurement does not start with a stopwatch. It starts with the question: **“what is slow, why might it be slow, and what improvement is worthwhile while still preserving the contract?”**. A good hypothesis must be falsifiable by data; a good baseline must be clear enough for others to reproduce.

## 1. Separating product goals, observed phenomena, and technical hypotheses

These three layers are often conflated:

| Layer | Example in a learning platform | Question to answer |
|---|---|---|
| **Product goal** | The progress report page responds quickly during peak hours. | What experience do users need, and under what conditions? |
| **Observed phenomenon** | API p95 latency rises when the record count reaches millions. | Which metric is degrading, where, and since when? |
| **Technical hypothesis** | The pipeline scans data in three passes and creates intermediate arrays, causing unnecessary allocations and GC. | If a specific mechanism is changed, which result might improve? |

“Using SIMD to improve performance” is an **implementation intention**, not yet a hypothesis. “Switching to SoA is definitely faster” is an **unverified assertion**. By contrast, the following statement is testable:

> With the same 300,000 records and a course-filtering query, replacing the `filter → filter → reduce` pipeline with a single scan loop will reduce the number of intermediate arrays and is likely to reduce aggregation processing time. We compare both versions on the same data, verify identical results, and measure the time distribution and allocation volume; if the difference is unstable or end-to-end latency does not improve enough to meet the threshold, we do not consider the hypothesis supported.

The hypothesis above states a **possible cause**, an **intervention**, an **observable output**, and a **falsification condition**. It does not claim that the new version will win across all sizes and all match ratios.

## 2. Writing a falsifiable hypothesis

A practical template:

```text
Given [specific workload, data, configuration],
we observe [baseline metric and phenomenon].
Because of [suspected mechanism / profile evidence],
if we change [one technical variable],
then [primary metric] will improve by at least [threshold],
while [correctness and guardrails] are preserved.
If [failure condition], reject or revise the hypothesis.
```

An example of a concrete proposal, with thresholds that are **illustrative for planning, not measured results**:

| Experiment component | Planned content |
|---|---|
| Target | Aggregation kernel for `matched`, `completed`, `totalSeconds` by `courseId`. |
| Workload | 300,000 records, 10% matching `courseId`, Node.js on the same machine and same data. |
| Baseline | Three steps `filter`, `filter`, `reduce` under the current model. |
| Intervention | Single `for` scan loop, creating no two intermediate filtered arrays. |
| Primary metric | Time per aggregation after warm-up, evaluated by median across multiple rounds. |
| Explanatory metrics | Allocations/operation, GC time, CPU if measurable by profiler. |
| Guardrails | Same result values, no lost records; peak memory and API latency do not exceed set budgets. |
| Pilot acceptance criteria | E.g., median reduction of at least 15%, stably reproducible across independent runs. |
| Falsification condition | Improvement cannot be reproduced, results are incorrect, or other overhead worsens the overall outcome. |

The 15% threshold is **not an engineering law**. The team must choose thresholds based on product value, measurement error, implementation cost, and maintenance complexity. A 3% improvement can be very important on a processing path that consumes thousands of CPU-hours per day, but not worth trading away clarity in a feature that only runs a few times.

## 3. Defining the unit of work and correctness contract before timing

You cannot compare speed fairly when two implementations solve **two different problems**. For example, with progress data:

```ts
type ProgressRow = Readonly<{
  id: number;
  courseId: string;
  completed: boolean;
  secondsSpent: number;
}>;

type Summary = Readonly<{
  matched: number;
  completed: number;
  totalSeconds: number;
}>;
```

Suppose the requirement is to filter rows with `courseId === "DOP"`, then count the total matched rows, the number of rows marked completed, and the total seconds spent. Then **one operation** is “accept the entire `ProgressRow[]` set and return one `Summary` for course DOP”. Each operation must process the same number of rows, the same conditions, the same numeric domain, and the same error rules.

Distinguish some common units:

- **One record:** a physical record or logical entity; must be specified clearly because duplicate records can exist in an event log.
- **One operation/request:** a complete business call, which may process multiple records and multiple I/O steps.
- **One batch:** a set of records processed in one pass; batch size and batches/operation must be recorded.
- **One event:** a business change, which may differ from a current-state record.
- **One byte:** payload bytes or including metadata/framing? Must specify which kind.

If the new version skips invalid-data checks that the old version performed, or only counts `completed` events instead of unique completed learners/lessons, it may be faster but **is not contract-equivalent**. Correctness verification must be carried out *before* using timings to make decisions.

## 4. A representative workload matters more than a pretty test array

A benchmark must describe the **input distribution**, not just the element count. With the same n = 1 million rows, filtering cost can differ when 1%, 10%, or 90% of rows match; branches, cache, the number of copied elements, and result data volume all change.

| Dimension / property | Values to test | Why it matters |
|---|---|---|
| **Scale n** | E.g., 1,000, 100,000, 1,000,000 records | Small data often fits in cache; large data may be RAM-bandwidth bound. |
| **Selectivity** | 1%, 10%, 50%, 90% | Tests branching, intermediate data volume, and selectivity. |
| **Record width** | Few numeric columns vs. objects with strings and metadata | Bytes loaded and number of indirect accesses differ. |
| **Data order** | Grouped, interleaved, seeded random | Affects branch prediction and locality. |
| **Read/write ratio** | 95/5 or 50/50 if matching real load | Indexes, snapshots, and shared memory incur different costs. |
| **Batch size** | 1, 100, 10,000 or matching real load | Amortizes I/O overhead, affects peak memory and publish latency. |
| **Concurrency** | 1, 8, 32 clients or matching operations | Contention, queueing, GC, and throughput can change sharply. |
| **Cache state** | Cold, warmed cache, data in/out of RAM | Do not mix cold start and steady-state into one conclusion. |

If users primarily view **a single learner's progress**, a full-data scan benchmark is insufficient; it must be compared against an indexed lookup path by learner. If the system primarily runs nightly reports over nearly all data, a full scan in SoA or batch processing may matter more than an index for a rare key.

**Synthetic workloads** are suitable for isolating a mechanism, but often fail to represent all properties of real data. When possible, use an anonymized dataset or generate data according to **measured distributions** from production, with seeds, generator versions, and sensitive-data sanitization rules clearly managed.

## 5. A baseline is an entire profile, not a single number

**Baseline** is the reference version of the code, data, and measurement environment, together with the observed metrics. Simply writing “baseline = 32 ms” is incomplete: 32 ms for how many rows, doing what work, on what CPU, warm or cold, on which run?

A minimal baseline profile should include:

1. **Execution version:** commit/build, optimization flags, runtime, and configuration variables affecting the algorithm.
2. **Data:** data source or generator seed, record count, schema, key distribution, match ratio, actual byte size.
3. **Environment:** CPU, core count, RAM, OS, Node/JDK/compiler version, GC, and resource/container limits.
4. **Run conditions:** cold/warm, warm-up count, measurement rounds, concurrency, background load, cache, and I/O state.
5. **Correctness:** checksum or expected output, number of rejected cases, and tolerance rules.
6. **Result distribution:** at least sample count, median, p95/p99 if sample size is sufficient, min/max, and variance across independent runs.
7. **Resource cost:** CPU, allocations, GC, peak memory, bandwidth/disk reads, or relevant profile metrics.

Do not change the baseline mid-experiment and then compare against old results: when runtime, data, CPU configuration, or business logic changes, old measurements may no longer share the same conditions. You can store baselines across releases, but when reporting the **improvement of a change**, keep comparisons in the same environment or explicitly state which factors changed.

## 6. Choosing primary metrics and guardrails

Measured metrics must reflect the question. Some commonly confused concepts:

| Metric | Common units | Meaning | Interpretation risk |
|---|---|---|---|
| **Latency** | ms/request, ms/batch | Time to complete one operation. | A single average can hide tail latency. |
| **Throughput** | request/s, record/s, MiB/s | Amount of work completed per unit time. | Counting requests of unequal work volume misleads. |
| **CPU time/utilization** | CPU-ms, % per core | Compute resources consumed. | High CPU may be useful work or busy wait/GC. |
| **Allocation rate** | MB/s or bytes/operation | Rate of allocating new data. | Not equal to live set and does not alone determine GC pause. |
| **Heap/RSS/peak** | MiB | Active usage or peak memory. | RSS, heap used, and off-heap are different scopes. |
| **GC** | count, ms pause, % CPU | Garbage collection work. | Lower is not necessarily faster if the algorithm uses more CPU. |
| **Cache miss / bandwidth** | misses, %, GiB/s | Signs of locality and memory pressure. | Must be read alongside access counts and hardware traits. |
| **I/O** | bytes/s, reads/writes, wait time | Storage/network access cost. | Fewer bytes transferred does not guarantee lower latency. |
| **Correctness** | errors/operation, output diff | Ensures the optimization still does the right work. | Not a metric allowed to be sacrificed for speed. |

An experiment should choose **one primary success metric** aligned with the goal, along with a few secondary metrics explaining the mechanism and **guardrails** protecting correctness, memory, latency, or cost.

For example, for a progress-reading API, the primary metric might be **end-to-end p95 latency under target load**; throughput and p99 are guardrails. For an overnight compute job, the primary metric might be **job completion time** or **record/s**, while peak memory is a limit to prevent OOM. For a SIMD kernel, you can measure `ns/element`, but you must verify whether that improvement actually impacts the job or API.

## 7. Understanding mean, median, p95, and p99

Given a set of n timing measurements **sorted ascending**, the percentile under the *nearest rank* convention at fraction q can take the element at rank `ceil(q × n)` (1-indexed). For example, with 100 measurements, p95 is the 95th value of the sorted sequence under this convention.

```text
10 measurements (ms), sorted:
  8, 8, 9, 9, 10, 10, 11, 12, 14, 45

Mean   = (8+8+9+9+10+10+11+12+14+45)/10 = 13.6 ms
Median = (10+10)/2 = 10 ms
p90 by nearest-rank = 9th element = 14 ms
p95 by nearest-rank = 10th element = 45 ms
```

The number `45 ms` is a large tail value; using **the 13.6 ms mean** alone can hide the fact that most runs are near 8–12 ms while one run is significantly slower. Conversely, with **only 10 samples**, the p95 estimate is very unstable; do not extrapolate a reliable p99 from a few dozen requests. Statistical libraries may use different percentile interpolation methods, so reports must state the **convention and sample count**.

Especially important:

- **Do not add percentiles:** step A's p95 plus step B's p95 **does not necessarily equal** the whole request's p95. Measure end-to-end latency directly.
- **Do not average p95 values across groups** and call that the p95 of overall traffic if sample counts and distributions differ.
- **Per-request latency** differs from a function's CPU time; a request may wait on a queue, mutex, GC, disk, or network.
- **Throughput and latency** can degrade together when the system is saturated; load level and concurrent requests must be recorded.

When investigating small regressions, use multiple independent runs and appropriate variation ranges/confidence intervals instead of treating differences within measurement noise as solid proof.

## 8. Running example: multi-pass filtering and aggregation baseline

We need to count the number of rows belonging to course `DOP`, the number of `completed` rows, and the total seconds spent learning. A clear implementation that creates intermediate arrays is:

```js
function summarizeBaseline(rows) {
  const selected = rows.filter(row => row.courseId === "DOP");
  return {
    matched: selected.length,
    completed: selected.filter(row => row.completed).length,
    totalSeconds: selected.reduce(
      (sum, row) => sum + row.secondsSpent, 0
    )
  };
}
```

The candidate version performs a single loop and uses local accumulators:

```js
function summarizeOnePass(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.courseId !== "DOP") continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}
```

Algorithmically, both examine n rows and run in **O(n)** time; the baseline creates the `selected` array and a second array when filtering completion status, whereas one-pass avoids creating those two intermediate arrays. However, **fewer arrays does not guarantee faster execution in every runtime**: JIT, cache, match ratio, branch prediction, and instruction overhead all contribute.

For input rows where `secondsSpent` is a non-negative integer, the sum is within `Number.MAX_SAFE_INTEGER`, and `completed` is a valid boolean, the two functions produce the same result for this operation. A production pipeline must **validate the input contract at the boundary**; the fact that the benchmark example assumes valid data does not permit removing validation from the system and still calling it the same work.

## 9. Minimal runnable measurement program in Node.js

The following example is self-contained, using Node.js 20+ and the standard library. Data is generated **once outside the timed section**, with a deterministic distribution, both functions are warmed up beforehand, A/B run order is alternated to reduce part of positional bias, and results are verified with `assert`.

```js
// measure.mjs — run with Node.js 20+.
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

const count = Number(process.argv[2] ?? 300_000);
const matchPercent = Number(process.argv[3] ?? 10);

if (!Number.isSafeInteger(count) || count < 1_000 ||
    count > 5_000_000 || !Number.isInteger(matchPercent) ||
    matchPercent < 0 || matchPercent > 100) {
  throw new Error("Usage: node measure.mjs <count> <matchPercent 0..100>");
}

function makeRows(n, percent) {
  const data = new Array(n);
  for (let i = 0; i < n; i++) {
    data[i] = {
      id: i,
      learnerId: "L-" + (i % 10_000),
      courseId: i % 100 < percent ? "DOP" : "OTHER",
      completed: i % 3 === 0,
      secondsSpent: i % 17
    };
  }
  return data;
}

function summarizeBaseline(rows) {
  const selected = rows.filter(row => row.courseId === "DOP");
  return {
    matched: selected.length,
    completed: selected.filter(row => row.completed).length,
    totalSeconds: selected.reduce((s, row) => s + row.secondsSpent, 0)
  };
}

function summarizeOnePass(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.courseId !== "DOP") continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}

function percentile(sorted, q) {
  const index = Math.max(0, Math.ceil(q * sorted.length) - 1);
  return sorted[index]; // nearest-rank, sorted ascending.
}

function summarizeTimes(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return {
    count: sorted.length,
    medianMs: percentile(sorted, 0.5).toFixed(3),
    p95Ms: percentile(sorted, 0.95).toFixed(3),
    minMs: sorted[0].toFixed(3),
    maxMs: sorted[sorted.length - 1].toFixed(3)
  };
}

const rows = makeRows(count, matchPercent);
const expected = summarizeBaseline(rows);
assert.deepStrictEqual(summarizeOnePass(rows), expected);

const algorithms = {
  baseline: summarizeBaseline,
  onePass: summarizeOnePass
};

// Warm-up outside the main measurement region.
for (let i = 0; i < 15; i++) {
  for (const fn of Object.values(algorithms)) fn(rows);
}

const times = { baseline: [], onePass: [] };
let checksum = 0; // Consume result to prevent dead-code elimination.

for (let round = 0; round < 40; round++) {
  const order = round % 2 === 0
    ? ["baseline", "onePass"]
    : ["onePass", "baseline"];

  for (const name of order) {
    const start = performance.now();
    const result = algorithms[name](rows);
    const elapsed = performance.now() - start;

    assert.deepStrictEqual(result, expected); // Outside timing region.
    times[name].push(elapsed);
    checksum += result.completed + result.totalSeconds;
  }
}

console.log(JSON.stringify({
  count, matchPercent, expected,
  baseline: summarizeTimes(times.baseline),
  onePass: summarizeTimes(times.onePass),
  checksum
}, null, 2));
```

Run in the directory containing the sample file:

```text
node measure.mjs 300000 10
node measure.mjs 300000 90
node measure.mjs 1000000 10
```

The program **prints the actual measurements of the host machine**, without pre-declaring a winner or loser. `checksum` helps ensure the result is consumed and observable, though in more complex benchmarks you should use dedicated tools to control optimizations, result sets, and overhead. For Java, **JMH** can be used; for Node.js, corresponding benchmark/profiler tools can be used.

**Limitations of the example:** 40 rounds in a single process do not yet provide high statistical confidence for all workloads; `performance.now()` has its own resolution and overhead; GC, CPU scaling, JIT, and cache can add noise to the results. Do not treat these numbers as production standards. Repeat across multiple **independent processes**, measure allocations/GC with appropriate tools, and verify on representative data and hardware.

## 10. Reading results: differences, speedup, and practical significance

If the baseline has time `T_base` and the candidate has `T_new`, we typically compute:

```text
Time reduction (%) = (T_base - T_new) / T_base × 100
Speedup (factor)   = T_base / T_new
```

As a **hypothetical illustrative example**, not measurements from the program above: if `T_base = 120 ms` and `T_new = 90 ms`, time decreases by **25%**, and speedup is roughly **1.33×**. This is the time reduction of the **measured operation**, not an automatic 25% reduction in overall API latency.

| Result scenario | Initial interpretation | Next action |
|---|---|---|
| Kernel time drops clearly, allocations drop, results correct | Matches predicted mechanism | Repeat across multiple processes and measure API/job end-to-end. |
| Times of both versions are close, within noise | No reliable evidence of improvement yet | Increase rounds, inspect profiles, consider keeping the clearer version. |
| Kernel improves but API does not change | Kernel may not be the main bottleneck | Measure I/O, parsing, queueing, DB, and serialization time. |
| Median improves, p99 degrades | Tail latency/GC or contention may have appeared | Inspect sufficiently large samples, traces, and p99 guardrail. |
| One size wins, another size loses | Optimization depends on cache, branches, or overhead | Identify target workload; consider branching by size if worthwhile. |
| Results differ | Experiment is invalid | Fix correctness or update contract before discussing speedup. |

**Do not compare percentage reductions of two percentiles as if every request sped up by that exact percentage**. Percentiles reflect distributions; the requests at p95 of the two versions are not necessarily the same set of requests. For user-facing systems, directly measuring the latency distribution under realistic load matters more than a single improvement percentage.

## 11. Avoiding noise: warm-up, GC, CPU, cache, and run order

A benchmark is an **experiment with confounding variables**. Each variable can create differences that do not come from the algorithm:

| Noise source | Possible impact | Mitigation |
|---|---|---|
| **JIT warm-up** | Newly run code is slower than optimized compiled code. | Separate cold/steady-state; warm up both variants consistently. |
| **GC** | A collection pause intrudes on a latency sample. | Log/profile GC, measure many rounds; do not force GC arbitrarily to beautify results. |
| **CPU frequency/thermal** | Turbo, temperature, and power supply change CPU clock speed. | Run on a stable machine; record power/thermal policy if applicable. |
| **Cache and page cache** | The variant running second benefits from hot data in cache. | Alternate A/B order; test both cold/warm when meaningful. |
| **Background load and OS scheduling** | Threads are preempted or contend for CPU, RAM, I/O. | Reduce background load, use a relatively stable environment, repeat multiple times. |
| **Allocation and heap size** | Different heap sizes or live/dead object states cause different pauses. | Keep runtime configurations equivalent; measure peak heap and allocations. |
| **Different data** | Different branch/match ratios change actual work performed. | Keep inputs and distributions identical, with explicit seeds. |
| **Dead-code elimination** | JIT skips computation because the result is unused. | Consume and verify outputs; use a dedicated harness when needed. |

A common approach is **paired A/B runs on the same data**, alternating order, repeating across independent processes, and reporting run-to-run variation. This reduces some biases but **does not eliminate all time dependencies**; for example, GC may be triggered asymmetrically because one implementation allocates more—and that itself may be the effect to observe, not always noise to remove.

### Warm-up and cold start answer two different questions

A long-running daily service may prioritize steady-state after JIT is active. A CLI that runs for a few hundred milliseconds and exits needs cold-start timing. **Do not strip out startup time** if the product cares about it, and do not mix slow initial JIT runs into steady-state measurements and conclude the kernel itself is slow.

In the JVM and V8, machine code is optimized based on profiles and can be deoptimized when data shapes change. A dataset with only one object shape, few branches, or highly uniform values can produce results unrepresentative of real data. This is why you should measure across multiple distributions, not just arrays generated from one overly predictable pattern.

## 12. Using profiles to verify causes before optimizing

Benchmarks answer **“how much”**; profiles help locate **“where and why”**. If a hypothesis claims that intermediate arrays cause GC, look for allocation hotspot evidence and GC time rather than just observing a faster kernel.

Useful signals include:

- **CPU profile:** percentage of time spent in aggregation, deserialization, queries, hash lookups, or layout handling.
- **Allocation profile:** which functions allocate many objects/arrays, bytes/operation, and typical object lifetimes if supported by tools.
- **GC events:** frequency, pause duration, live set before/after GC, CPU spent on the collector.
- **Hardware counters:** cache misses, branch misses, cycles, instructions, and bandwidth (when tools/permissions are available).
- **I/O tracing:** DB wait times, file reads, network, queues, and bytes moved.

**Do not directly attribute a counter to a single cause** without context. For example, high cache misses are not necessarily due to AoS; they may result from random index lookups, oversized data, or worker counts exceeding memory bandwidth. Likewise, low CPU utilization does not prove CPU speed: the application may be waiting on I/O or concurrency-limited.

A solid investigation loop is: **measure baseline → find hotspot → state suspected mechanism → change one factor → compare measurements and profiles → decide**. If profiling shows aggregation accounts for only 2% of API time, optimizing that loop—even with a large speedup—will hardly improve the end-user experience.

## 13. Amdahl's law: a fast kernel does not guarantee a fast system

Suppose a component accounts for fraction `f` of total time, and we speed it up by factor `s`, leaving other parts unchanged. Total system speedup under Amdahl's model is:

```text
Speedup_total = 1 / ((1 - f) + f / s)
```

As a **hypothetical example**, if data aggregation accounts for **30%** of request latency and becomes **2×** faster (everything else unchanged), total speedup is only:

```text
Speedup_total = 1 / (0.70 + 0.30 / 2)
              = 1 / 0.85
              ≈ 1.176×

That is, total time drops by about 15%, not 50%.
```

This model is an approximation: in real systems, cache, queueing, concurrency, and shared resources can cause components to interact. Still, it highlights an essential point: **you must know the hotspot's share of total system time before setting expectations for overall speed**.

In DOP, switching from AoS to SoA may make an arithmetic kernel faster while costing time to convert data. If the kernel originally took only a small share, the net benefit can be negative. Therefore, measure **both layout preparation cost and business completion time**.

## 14. Hypotheses for AoS, SoA, AoSoA, and ECS

Different data representations optimize different access paths. Formulate hypotheses around **how data is actually used**, not around the name of a pattern.

| Representation / operation | Testable hypothesis | Appropriate metrics |
|---|---|---|
| **AoS: Array of Structures** | Reading nearly all fields of an entity in one pass is convenient and avoids separate column accesses. | Latency/entity, cache, allocations, total pipeline. |
| **SoA: Structure of Arrays** | Scanning two numeric columns contiguously instead of an object graph reduces unused data and may improve vectorization. | ns/element, MiB/s, cache misses, SIMD, end-to-end. |
| **AoSoA: chunked/blocked** | Chunks of size B fit the working set into cache and reduce traffic when iterating over multiple fields. | Time by block size, peak memory, tail lanes. |
| **ECS component query** | Iterating only required components avoids pulling cold data, though query/archetype management has overhead. | Components scanned, query time, entity update/move, GC. |
| **Array to index** | Looking up a rare key reduces scanned rows; maintaining an index makes each update more expensive. | Query p95, update p95, index size, write amplification. |

These hypotheses have **different optimal inputs**. With SoA, ensure columns `x[i]` and `vx[i]` belong to the same entity; with ECS, distinguish **logical ID** from a physical slot that can move; with AoSoA, test the final partial chunk with fewer than full lanes. If a transformation mismatches IDs or drops elements, any timing improvement is invalid.

**Layout cost** must also be measured: converting objects from API/JSON to SoA, grouping archetypes, allocating buffers, and converting results back. If the original data stream is already columnar, costs differ completely from converting on every request.

## 15. SIMD, vectorization, and bandwidth-bound hypotheses

A loop processing numeric arrays can be a candidate for **SIMD**, though not every loop is independent. If iteration i uses the result of iteration i−1, the compiler must preserve dependencies or find an equivalent algorithm. Using `float[]`, `Float32Array`, or SoA **does not by itself prove vectorization occurred**.

When testing a SIMD hypothesis, specify:

1. **Numeric type and precision:** `float32`, `float64`, or integers; what tolerance is allowed if addition/FMA order changes?
2. **Access and alignment:** contiguous data or gather/scatter; how many bytes read/written per element?
3. **Dependencies:** do reductions, aliasing, colliding histogram indices, or side-effecting branches prevent vectorization?
4. **Tail handling:** when n is not divisible by vector width, are all trailing elements processed properly?
5. **Compiler/runtime evidence:** vectorization reports, machine code, counters, or appropriate profilers.
6. **Hardware bottleneck:** is the kernel bottlenecked on ALU, memory bandwidth, cache misses, or branches?

A rough model for scanning one `float32` column and writing one `float32` result column is **at least** 4 bytes read + 4 bytes written of payload per element, excluding other loads, cache lines, write-allocate, and metadata. For 10 million elements, conceptual payload traffic is 80 million bytes. **This does not equate to the exact bytes transferred across DRAM**, because caches, vector writes, layout, and write mechanisms change real traffic.

If data already consumes near-maximum memory bandwidth, increasing the number of SIMD operations per cycle may yield little improvement. Conversely, when a kernel is compute-bound, valid vectorization can significantly raise throughput. **Do not hypothesize “SIMD is 8× faster” solely because one register holds eight lanes.**

## 16. Batch processing and end-to-end measurement points

Batch processing can amortize function call, allocation, I/O, or synchronization overhead; however, larger batches can increase **wait latency**, peak memory, and time before an element is published.

```text
Small batch:
  receive 10 records -> process -> publish
  advantage: early results
  risk: many calls/writes/locks

Large batch:
  receive 10,000 records -> process -> publish
  advantage: amortizes overhead, contiguous scans
  risk: accumulation wait, large memory, tail latency
```

State a clear hypothesis: “Increasing batch size from B1 to B2 **under the same load and SLO** increases record/s, while p95 latency from event arrival to publication stays within budget”. If you only measure **CPU time to process one batch** without counting the wait time to assemble the batch, you may pick a configuration with great throughput but poor user experience.

Measurements should separate at least **queue wait**, **decode/validate**, **transform**, **storage commit**, **serialization/network**, and **end-to-end latency**; and also record actual batch size, queue depth, arrival/consumption rates, and backpressure. For batch pipelines, do not confuse **record/s** with **batch/s** when batch size changes.

## 17. Concurrency, peak load, and omitting queue latency

Single-threaded benchmarks answer questions about **the cost of one operation under low contention**, not how many concurrent requests the system can handle. With multiple workers or clients, record **incoming load**, in-flight requests, queue depth, CPU, and backpressure policy.

Two load generation models:

- **Closed-loop:** a client sends a new request after receiving the response to the previous one. When the system slows down, the request generation rate automatically drops; measurements may miss the steady load real users actually generate.
- **Open-loop:** requests arrive according to a target schedule/rate largely independent of completion time. This model exposes queueing and overload, though failed/dropped/timed-out requests and load-generator overhead must be recorded.

**Coordinated omission** occurs when the load generator or measurement harness stops issuing or recording requests while the system stalls, yielding latency numbers that look better than the experience under real load. Choose appropriate tools and load models, recording **wait time from scheduled/actual arrival to completion** when needed, rather than only measuring service time of successfully completed requests.

Especially with multi-threaded ECS or immutable snapshots, one version may increase throughput while increasing latency due to contention or holding old snapshots. **Correctness and consistency remain guardrails**: multiple readers/writers must not lose updates, read half-built data, or reuse a buffer while a reader still holds it.

## 18. Table of common experimental design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Starting measurements without a hypothesis | Unclear what question the measured data answers. | Write workload, mechanism, metrics, and thresholds beforehand. |
| Reporting only a single number “40% faster” | Unclear units, environment, variance, and correctness. | Report full baseline/candidate profiles, distributions, and versions. |
| Two variants do not perform the same work | Unfair speed comparison. | Compare outputs, schemas, validation, and record counts before measuring. |
| Including data generation in timed scope for only one side | Measures unequal costs. | Separate setup; or include setup in both if part of the real operation. |
| Using only small data that fits in cache | Unrepresentative of large RAM-bound workloads. | Test multiple scales, cold/warm states, and distributions. |
| Drawing conclusions from a single measurement | Could be due to JIT, GC, background load, or CPU scaling. | Repeat across multiple rounds and processes; report variance. |
| Not consuming results | Compiler/JIT may eliminate computation in benchmark. | Use real outputs; verify checksum/expected result. |
| Taking per-step p95s and adding them together | Does not represent end-to-end p95. | Measure full operation/request latency. |
| Optimizing a kernel that takes 1% of API time | Very small product benefit. | Profile and use Amdahl's law to prioritize hotspots properly. |
| Looking only at throughput, ignoring queue latency | Large batches or overload make users wait long. | Measure queue wait, tail latency, and errors at target load. |
| Ignoring allocation/GC | Kernel looks fast while p99/heap worsens. | Measure resource costs and guardrails. |
| Running index/SoA/SIMD without correctness tests | May misread IDs, miss tail lanes, or incur arithmetic errors. | Keep golden fixtures and differential testing. |

## 19. Reusable experiment sheet template

A short sheet, filled out **before running measurements**, helps the team avoid shifting goals after seeing results:

```text
EXPERIMENT ID:
User problem / SLO:
Workload scale and frequency:
Input/output contract and correctness check:
Mechanism hypothesis (why it might be faster):
Changed variable (only one primary factor):

BASELINE:
  Commit / build / runtime / flags:
  CPU / RAM / OS / resource limits:
  Dataset ID / seed / n / distribution:
  Warm-up / rounds / processes / background load:
  Timing p50/p95/p99, throughput, allocation, peak memory:

CANDIDATE:
  Specific change:
  Same data and environment? If different, where:
  Correctness check results:
  Timing distribution and resource usage:

DECISION RULES (predefined):
  Primary metric and success threshold:
  Guardrails (correctness, p99, memory, operational cost):
  Falsification / insufficient evidence criteria:

POST-MEASUREMENT CONCLUSION:
  Actual observations, difference vs. baseline:
  Variability and confidence of results:
  Explanation consistent/inconsistent with profile:
  Keep, discard, or design next experiment:
```

When recording results, distinguish **measured numbers**, **inferred hypotheses**, and **proposed actions**. For instance, “allocation/operation decreased” is an observation; “therefore p99 dropped due to GC” is only an explanation if GC logs/profiles and latency data support it. A good report does not always have to end in success: refuting a weak optimization also saves time and avoids unnecessary complexity.

## 20. Checklist before running a benchmark

1. **Is the question clear?** What is causing the issue and how does the optimization help users or cost?
2. **Is the hypothesis falsifiable?** Are the suspected mechanism, intervention, and failure criteria recorded?
3. **Are operations semantically equivalent?** Do both implementations share the same data, record counts, and outputs?
4. **Is the dataset representative?** Are scale, selectivity, key distribution, batch size, and edge cases defined?
5. **Has the baseline been recorded?** Commit, environment, seed, flags, JIT warm-up, and run schedule?
6. **Are the right metrics chosen?** Kernel, request, job, throughput, p50/p95/p99, or bytes/record?
7. **Are guardrails in place?** Correctness, numeric tolerance, allocation/GC, memory, errors, and tail latency?
8. **Has noise been controlled?** A/B ordering, process count, background CPU/GC/cache, and consumed outputs?
9. **Is there hotspot evidence?** CPU/allocation profile, queue, DB, I/O, or RAM limits?
10. **Have you measured end-to-end?** Are data preparation, layout conversion, commit, and serialization included when part of the real workload?
11. **Have opposite regimes been checked?** Tested small/large datasets, low/high selectivity, and different read/write ratios?
12. **Are conclusions reproducible?** Are scripts, parameters, environment, results, and scope limits included?

## 21. Practice exercises

A development team is optimizing a progress analytics API for **1 million records**. The current version uses AoS objects and three filtering/aggregation loops; the proposed version uses a single scan and then considers switching to SoA to support SIMD. The API must also check access permissions, read from the database, and serialize JSON.

1. **Write hypotheses:** state one falsifiable hypothesis for loop fusion and a separate hypothesis for SoA. Each hypothesis must include workload, primary metric, guardrails, and a team-chosen success threshold.
2. **Design a baseline:** list the information needed so two different people can rerun the measurement and understand why results might differ.
3. **Choose metrics:** for an API with a p95 SLO under 200 ms, how would you measure kernel, request p95, throughput, allocations, and GC? Which metric determines product success?
4. **Create datasets:** choose three scales and three matching `courseId` ratios. Why can data where every `courseId` is identical distort branch prediction conclusions?
5. **Run the Node.js example:** verify identical `expected` when `matchPercent` is 0%, 10%, and 90%; run across multiple processes and record median/p95 without assuming speed beforehand.
6. **Interpret hypothetical data:** if baseline = 120 ms and candidate = 90 ms, compute time reduction percentage and speedup; explain why you cannot infer the API also drops by 25%.
7. **Apply Amdahl's law:** suppose transform takes 30% of request time and is sped up 2×. Compute overall speedup under the ideal model and state real-world factors that make results differ from the model.
8. **Batching and latency:** when increasing batch size from 100 to 10,000, throughput rises but users wait longer. Which additional metrics are needed to decide whether the configuration meets goals?
9. **Correctness under optimization:** if SoA shifts `learnerId[i]` out of alignment with `secondsSpent[i]`, a benchmark may still run fast. Design a test to catch this bug before measuring speed.
10. **Fill out an experiment sheet:** complete the template in section 19 for one chosen change, clearly separating which items are observations, which are hypotheses, and stopping criteria.

**Key takeaway:** **Defining hypotheses, metrics, and baselines before measuring** is the first step of any responsible performance optimization. In DOP, keep input/output contracts explicit, choose representative workloads and reproducible baselines, measure metrics tied to user experience or cost, protect correctness and resources with guardrails, and only then evaluate changes to loops, AoS/SoA/AoSoA layouts, ECS, batching, or SIMD. A useful result does not have to be “faster”: knowing **when, why, and under what conditions** an optimization helps is the foundation for sound engineering decisions.
