# Measuring Throughput, Latency, Allocation, and Memory Usage

In the **Performance Measurement** chapter of the **DATA_ORIENTED_PROGRAMMING** module, we move from asking “does this data layout look faster?” to “does this representation and processing **actually meet the system's goals**, and by what measurements?”. This step is essential when evaluating Data-Oriented Programming (DOP) and Data-Oriented Design (DOD): separate processing from data structures, establish clear contracts, reduce mutable state, and only then evaluate memory layout, locality, ECS, batching, and SIMD.

Suppose a service processes entity position events. A developer converts an array of objects into `Float64Array`/`Uint8Array` columns for contiguous scanning. Loop benchmarks show each pass is faster, yet real requests slow down because objects must be converted into columns and results copied back. In another case, batching doubles throughput while forcing events arriving early in a batch to wait longer. A buffer pool reduces allocation count yet retains hundreds of MiB long after peak load.

All three examples point to the same principle: **no single performance metric suffices for a conclusion**. You must measure at least four distinct yet related dimensions—**throughput, latency, allocation, and memory usage**—while preserving correctness and identical input/output contracts.

**Learning outcomes:** after this lesson, you will be able to design clearly scoped measurements; compute throughput in exact units; distinguish mean latency from p50/p95/p99; recognize queueing, backpressure, and coordinated omission; distinguish allocation rate from heap live set, RSS, and direct memory; write TypeScript/Node.js benchmarks with correctness checks; use appropriate tools on the JVM; and make optimization decisions grounded in realistic workloads rather than an isolated microbenchmark result.

## 1. Measuring to answer a question, not just produce a number

A valuable experiment starts with a **falsifiable hypothesis**. For example:

> “On a workload of 100,000 entities at 25% active density, switching the update kernel to SoA will reduce single-tick processing time without exceeding the memory budget, changing outputs, or degrading end-to-end p99 latency.”

This hypothesis specifies:

- **Measurement target:** the state-update tick and the request wrapping it.
- **Data:** entity count, density, active distribution, batch size.
- **Independent variable:** AoS vs. SoA layout.
- **Baseline:** current functionally correct implementation.
- **Success criteria:** identical results, latency or throughput improved past a threshold, memory within budget.
- **Falsification conditions:** kernel time drops while end-to-end worsens or RAM retention grows too large.

Without stating scope, claiming “SoA is 30% faster” might describe only a single `for` loop while the application spends most of its time in I/O, validation, conversion, and persistence.

### Measurement and optimization cycle

```mermaid
flowchart TD
    A["Define goals and correctness contract"] --> B["Choose metrics and measurement scope"]
    B --> C["Build reproducible baseline"]
    C --> D["Profile to find dominant costs"]
    D --> E["Change one primary hypothesis only"]
    E --> F["Compare correctness + throughput + latency + memory"]
    F --> G{"Meets goals on representative workload?"}
    G -->|"No"| D
    G -->|"Yes"| H["Keep improvement, record metrics and regression gates"]
```

**Functional correctness is a prerequisite.** A variant that runs “faster” by skipping 20% of records, altering time units, or dropping input validation **is not the same measurement**.

## 2. Four metric groups: units and meaning

| Group | Question | Common units | Warning |
|---|---|---|---|
| **Throughput** | Over a period, how much valid work completes? | request/s, record/s, tick/s, byte/s | Must define “completed” and work unit size |
| **Latency** | How long must one work item wait from point A to B? | ms, µs; p50/p95/p99 | Mean hides the slow tail |
| **Allocation** | How much new memory does each operation create? Allocation rate? | byte/op, MB/s, allocs/s | Never infer from heap delta |
| **Memory usage** | How much memory resource is the system holding or occupying? | MiB heap, RSS, external, direct, peak | Not equal to cumulative bytes ever allocated |

Distinguish **input size**, **completed work unit**, and **resource unit**. For instance, 10,000 requests/s with 1 record each is not equivalent to 10,000 requests/s with 10,000 records each. When evaluating data-processing capacity, also record `records/s` and the `records/request` distribution.

Secondary metrics help explain the four primary groups:

- In-flight requests and queue depth.
- Success rate, timeouts, retries, and backpressure.
- CPU utilization, scheduling time, GC pauses, heap live set.
- Network/disk bandwidth, cache misses, page faults.
- Data ingestion/conversion time and serialization/emission time.

Metrics unrelated to the current hypothesis can stay off the main dashboard; yet during anomalies, they help **explain root causes** rather than merely observing symptoms.

## 3. Throughput: defining numerator and denominator

Over a steady measurement interval from `t_0` to `t_1`:

\[
\text{Throughput} = \frac{\text{valid completed work units}}{t_1-t_0}.
\]

If 20,000 requests finish **successfully** in 10 seconds, success throughput is 2,000 requests/s. If 1,000 requests also failed in that window, report **attempt rate** (2,100 requests/s) and **success rate** (2,000 requests/s) separately; never blend definitions.

### Labels to define explicitly

| Label | What is counted |
|---|---|
| `offered_rate` | Work generated/submitted by load generator or external source |
| `accepted_rate` | Work admitted by service, not yet guaranteed complete |
| `completed_rate` | Work finished, potentially including failures |
| `success_rate` | Work finished meeting the success contract |
| `records_per_second` | Total records **actually processed** divided by time |
| `bytes_per_second` | Meaningful bytes at the defined direction and measurement point |

A service rejecting 50% of requests under overload can still display a very high “requests received” count. Therefore, **throughput must always accompany error rate and latency**.

### Batching does not make throughput directly comparable

Suppose System A processes 100 batches/s of 1,000 records each, while System B processes 500 batches/s of 100 records each:

- A: 100,000 records/s.
- B: 50,000 records/s.

**Batches/s and records/s are different units.** When comparing batch sizes, report `batches/s`, `records/s`, batch size, per-record/request latency, and peak memory.

## 4. Latency: specify where measurement starts and ends

A system can have multiple latency definitions:

```text
Event arrives
   |
   v
[Wait in queue] → [Validate/parse] → [Convert data]
   |                                     |
   +------→ [Processing kernel] → [Serialize] → [Network/I/O reply]
                                                     |
                                                     v
                                               Result received

End-to-end latency: from event/request emission to result completion.
Service time:       actual processing time on a worker.
Queue wait:         time waiting before a worker begins.
Kernel time:        only the selected computation portion.
```

An approximate decomposition:

\[
L_{\text{end-to-end}}
=L_{\text{queue}}+L_{\text{service}}+L_{\text{transport/other}}.
\]

**Never add per-component p99s and call the sum end-to-end p99.** Percentiles of sums do not equal sums of percentiles because distributions and correlations across stages vary. Decomposition applies to **individual request durations** or means over the same observation set; to get end-to-end p99, measure end-to-end directly.

### Define SLI/SLO before measuring

Example targets:

- ≥ 99.9% of requests succeed within a defined window.
- **End-to-end** p99 does not exceed 200 ms at target load.
- p95 queue wait stays within a defined budget.
- Peak RSS stays within container budget.

These thresholds are **examples of how to formulate targets**, not defaults for every app. A batch ETL pipeline may prioritize `records/s` and memory footprint, while an interactive API prioritizes tail latency and timeouts.

## 5. Mean, p50, p95, and p99 measure different things

Suppose 100 requests occur: 99 take 10 ms and one takes 1,000 ms:

\[
\bar{L}=\frac{99\times10+1\times1000}{100}=19{,}9\text{ ms}.
\]

A mean of 19.9 ms conceals the fact that one request took **1 second**. Under the **nearest-rank** percentile convention:

- p50 = 10 ms.
- p95 = 10 ms.
- p99 = 10 ms when 100 sorted samples have 99 leading values of 10 ms.
- max = 1,000 ms.

This example also shows why **p99 does not always surface the single largest outlier** in a small sample. When reporting p99, always state sample count and percentile algorithm; with only 20 samples, p99 is a boundary statistic with low stability.

### Statistics to report together

| Statistic | Meaning |
|---|---|
| Mean | Arithmetic average; useful in total-cost models |
| Median/p50 | Typical experience for half the samples |
| p90/p95 | Slow tail affecting a noticeable fraction of requests |
| p99/p99.9 | Deep tail; requires many observations and longer measurement windows |
| Min/max | Sample extremes, sensitive to noise and sample size |
| Count | Number of observations; mandatory alongside any percentile |
| Histogram | Distribution for analysis and proper cross-window aggregation |

If instrumentation stores bucketed histograms, percentiles are **estimates**. When comparing environments, record bucket/resolution settings. **Averaging per-minute p99s usually does not yield the overall dataset p99**; merge histograms or raw samples properly instead.

## 6. A percentile function with explicit policy in TypeScript

The code below uses nearest-rank with `p` in `[0,1]`, returning `null` for empty sets. This helper suits **tests and small measurements**, not production histogram systems.

```ts
type LatencySummary = Readonly<{
  count: number;
  meanMs: number | null;
  p50Ms: number | null;
  p95Ms: number | null;
  p99Ms: number | null;
  maxMs: number | null;
}>;

function percentile(
  sortedAscending: ReadonlyArray<number>,
  p: number
): number | null {
  if (!Number.isFinite(p) || p < 0 || p > 1) {
    throw new Error("Percentile must be in [0,1]");
  }
  if (sortedAscending.length === 0) return null;
  const rank = Math.max(
    0, Math.ceil(p * sortedAscending.length) - 1
  );
  return sortedAscending[rank];
}

function summarizeLatencies(
  samplesMs: ReadonlyArray<number>
): LatencySummary {
  if (!samplesMs.every((ms) =>
    Number.isFinite(ms) && ms >= 0)) {
    throw new Error("Latency samples must be finite and nonnegative");
  }
  if (samplesMs.length === 0) {
    return {
      count: 0, meanMs: null, p50Ms: null,
      p95Ms: null, p99Ms: null, maxMs: null
    };
  }
  const sorted = [...samplesMs].sort((a, b) => a - b);
  const meanMs = samplesMs.reduce((s, v) => s + v, 0)
    / samplesMs.length;
  return {
    count: samplesMs.length,
    meanMs,
    p50Ms: percentile(sorted, 0.5),
    p95Ms: percentile(sorted, 0.95),
    p99Ms: percentile(sorted, 0.99),
    maxMs: sorted[sorted.length - 1]
  };
}
```

Testing edge cases:

```ts
import assert from "node:assert/strict";

assert.deepStrictEqual(summarizeLatencies([]), {
  count: 0, meanMs: null, p50Ms: null,
  p95Ms: null, p99Ms: null, maxMs: null
});
assert.equal(summarizeLatencies([7]).p99Ms, 7);
assert.equal(summarizeLatencies([3, 1, 2]).p50Ms, 2);
assert.equal(summarizeLatencies(
  [...Array(99).fill(10), 1000]
).p99Ms, 10);
assert.equal(summarizeLatencies(
  [...Array(99).fill(10), 1000]
).maxMs, 1000);
assert.throws(() => summarizeLatencies([NaN]));
assert.throws(() => percentile([1], 1.1));
```

The function takes collected samples and **never mutates the input**. It sorts a copy, requiring `O(M \log M)` time and `O(M)` memory for M samples. For millions of requests, do not retain all latencies in an unbounded array: use bounded histograms, documented sampling, or production observability tools.

**Note on real numbers:** sample medians/p99s are not guarantees that future requests stay below them. These metrics describe the **observed distribution** under recorded conditions.

## 7. Tail latency and “coordinated omission”

A benchmark can inadvertently **skip intervals when the system is stalled**. For example, a load generator sends a new request **only after the previous request finishes**. When the service freezes for 1 second, the generator pauses too; no new requests arrive during that freeze to record wait time. Once the service recovers, the generator resumes normally.

This phenomenon is called **coordinated omission**: measurements omit or underestimate latency experienced under an independent arrival schedule. That **does not mean closed-loop models are always wrong**. If real users genuinely wait for a response before sending the next request, closed-loop may fit. Yet when testing a service receiving continuous independent requests, control the **arrival schedule** independently of response time.

### Questions to ask your load generator

- Is load **open-loop** (scheduled arrivals over time) or **closed-loop** (each client waits before sending next)?
- Does latency start at **scheduled arrival time**, actual enqueue time, or worker start time?
- If the generator stalls and sends late, is that delay included?
- Are timed-out/failed requests recorded in the distribution or dropped from stats?
- Are queues bounded, with backpressure, rejection, or dropping?
- Does the load generator have sufficient CPU/network to sustain the offered rate?

There is no single universal fix for coordinated omission. **Arrival times and timeout policies must mirror real behavior**; any statistical correction method must be disclosed rather than silently adding fake latencies to samples.

## 8. Concurrency, saturation, and Little's law

**Concurrency** is the number of tasks queued or actively executing simultaneously; **parallelism** is the number truly progressing simultaneously on compute resources. Increasing concurrency can raise throughput for I/O-bound workloads; for CPU-bound work on a single event loop, it does not conjure extra CPU cores.

In a stable system, Little's law states:

\[
L=\lambda W
\]

where:

- `L`: average number of tasks in the system (including queue if scoped to include queue);
- `\lambda`: average arrival/completion rate in steady state without unbounded backlog growth;
- `W`: **average time** a task spends within that same system scope.

Illustrative example: at 1,000 requests/s and an end-to-end mean of 20 ms = 0.02 s, average requests in the system are roughly `1,000 × 0.02 = 20`. This is **not a formula using p99 to compute concurrency**, nor does it apply directly when arrival rate exceeds completion rate and queues grow unbounded.

### Saturation

As offered load rises:

1. Throughput may rise nearly linearly.
2. Near CPU, I/O, lock, or memory-bandwidth limits, throughput **begins to saturate**.
3. If offered load keeps rising without admission control, queue wait shoots up.
4. p95/p99 latency can climb while throughput stays flat.
5. With rejections/drops, throughput of **successfully processed** requests must be tracked separately from errors.

Hence a system “processing 50,000 records/s” may still be unacceptable if records sit in a 30-second queue. **Throughput must always be viewed alongside latency, queue depth, and success rate.**

## 9. Open-loop, closed-loop, and burst tests

| Model | When is work generated? | What does it measure? | Caveats |
|---|---|---|---|
| **Closed-loop** | Client finishes one request before issuing the next | Interactive clients, fixed client concurrency | Offered rate depends on response latency |
| **Open-loop** | Follows independent arrival schedule | Capacity under target arrival rate, queueing | Generator must keep schedule and log late sends |
| **Burst/backlog** | Pushes a large batch into the queue at once | Drain time, backpressure, peak queue | Last job's queue wait is large by design |
| **Steady-state** | After warm-up, stable load and resources | Reproducible throughput/latency comparisons | Avoid mixing startup time |
| **Soak/endurance** | Extended load after stabilization | Retention, leaks, GC, long-term tail | Monitor multiple memory pools and errors |

Never call a test enqueuing every request at `t=0` an “open-loop arrival test”—it is a **burst test**. Never call a synchronous `for` loop on one CPU core a “16-worker test” simply because it creates 16 Promises.

For batch analytics, **burst/batch loads** may match reality; for APIs, test both steady load and bursts to observe normal latency and overload behavior.

## 10. Allocation differs from memory usage

Suppose a pipeline allocates 100 MB of temporary data per second and frees it promptly. Heap after GC may stabilize at 50 MB, yet **allocation rate is still 100 MB/s**. Conversely, a pool allocated once and retaining 500 MB for hours has **near-zero steady-state allocation rate** yet a very large memory footprint.

Two distinct concepts:

\[
\text{Allocation rate}
=\frac{\text{total new bytes allocated}}{\Delta t}.
\]

\[
\text{Live/retained memory at }t
=\text{memory still reachable or retained by runtime at time }t.
\]

**`heapUsed_{after} - heapUsed_{before}` is not total bytes allocated.** GC may run inside the window; short-lived objects disappear before the snapshot; allocators may retain reserved regions for reuse. In V8/JVM, compiler optimizations may also eliminate allocations.

Metrics to track together:

| Metric | Helps answer | Cannot answer alone |
|---|---|---|
| `bytes_allocated/op` | How many new bytes per operation? | How long are they retained? |
| `allocation_rate_MBps` | Are many temporary objects created? | Current peak RAM? |
| `heap_used_after_GC` | Are many objects remaining live? | Total RSS or native memory? |
| `heap_committed/reserved` | How much heap space has the runtime reserved? | Are all reserved bytes holding live objects? |
| `RSS` | How much resident memory does the OS see for the process? | Are all bytes JS/Java objects? |
| `external/direct/native` | How much off-heap buffer memory is in use? | Is it immediately returned to OS when unreferenced? |
| `peak memory` | Does peak load breach budget? | Average memory over whole lifecycle? |

Never optimize allocation count by retaining objects forever. Watch both **allocation churn and retention**.

## 11. Process memory comprises multiple regions

Multiple footprint categories can coexist:

```text
Process RSS (OS resident memory, not equal to heapUsed)
 ├─ Managed heap: runtime objects/arrays
 ├─ Code, JIT-compiled code, and stacks
 ├─ Native runtime, allocator, and metadata
 ├─ Direct/off-heap / external buffers
 ├─ Memory-mapped pages, shared regions...
 └─ Fragmentation and allocator-retained arenas

Heap used: managed heap portion counted as currently used.
RSS: resident pages of the process per OS/runtime.
Peak RSS: highest observed value during measurement.
```

**RSS does not equal a naive sum of API fields.** Some metrics overlap or are categorized differently per runtime. For example, Node.js `arrayBuffers` is generally a subset of `external`, so adding `external + arrayBuffers` double-counts it.

In containers, resource limits and accounting can differ from process-level views. When validating memory budgets, know **cgroup/container limits, process/worker counts, and native memory**, not just one heap flag.

### Memory traffic and memory footprint are two different things

A kernel might retain only 100 MB while scanning 10 GB per second across repeated reads/writes. Conversely, a 2 GB cache might barely be touched. **Memory bandwidth and cache locality** cannot be deduced from `heapUsed` or RSS; they require data-access volume, cache misses, or kernel timing on hardware.

## 12. Observability tools in Node.js and on the JVM

**Node.js/V8** and the **JVM** report memory differently; choose runtime-appropriate tools and never compare Node `heapUsed` directly against JVM `RSS` as identical metrics.

| Goal | Node.js/V8 | Java/JVM |
|---|---|---|
| Monotonic clock | `performance.now()` or `process.hrtime.bigint()` | `System.nanoTime()` in harness; JMH for microbench |
| CPU hot paths | CPU profiler/DevTools, sampling profiler | JFR, async-profiler, JMH profilers |
| Allocation hot paths | Allocation sampling/heap profiler, V8 instrumentation | JFR allocation events, JMH `-prof gc` |
| Heap/live set | Heap snapshots, `process.memoryUsage()` | JFR, heap dumps, GC logs, MXBeans |
| GC pauses/frequency | GC events/instrumentation per Node version and flags | GC logs, JFR GC events |
| Native/direct footprint | `external`, `arrayBuffers`, RSS, OS tools | Native Memory Tracking, direct buffer metrics, RSS |
| Request latency | Timers + tracing/histograms | Timers + tracing/histograms |
| System throughput | Completed units/wall-clock | Completed units/wall-clock |

**JMH** handles many JVM microbenchmark pitfalls such as warm-up, forks, JIT, dead-code elimination, and sampling—yet JMH results still require **valid workloads and semantic contracts**. **JFR** observes allocations, GC, and runtime events with configurable overhead; never treat sampled allocation events as an exhaustive census of every object if the mode is sampling-based.

In Node.js, `process.memoryUsage()` typically exposes `rss`, `heapTotal`, `heapUsed`, `external`, and `arrayBuffers`. Exact fields and behavior vary with Node version and flags. To measure **real allocation rate**, use an allocation profiler/sampler; never take before/after heap deltas as bytes allocated.

### 12.1. JVM JMH example: measuring the right work unit

In Java, **JMH** is well-suited for benchmarking a small kernel. The template below measures one scan over an array allocated in `@Setup`, so the metric is labeled **kernel-only**, excluding data parsing and input allocation:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class ColumnScanBenchmark {
    @Param({"1024", "65536"})
    public int length;

    private double[] column;

    @Setup(Level.Trial)
    public void prepare() {
        column = new double[length];
        for (int i = 0; i < length; i++) {
            column[i] = (i % 11) - 5;
        }
    }

    @Benchmark
    public double scanColumn() {
        double total = 0;
        for (int i = 0; i < column.length; i++) {
            total += column[i];
        }
        return total;
    }
}
```

When using JMH in practice, configure dependencies/annotation processing in the build, place code in the benchmark source set, and run across multiple iterations and forks. JMH's `gc` profiler can report `gc.alloc.rate.norm` (**bytes/op** per JMH definitions). **Do not conclude from a kernel-only score that the whole request allocates 0 bytes**: decoding, conversion, projection, and I/O sit outside its scope. The JIT can emit different code depending on data, loops, and JVM version; still verify against a reference and measure end-to-end.

## 13. Designing a verifiable AoS/SoA workload

Consider this problem: a batch of objects containing `id`, `value`, and `active`. The kernel must compute `count` and `sum` of active records, **preserving input immutability and traversal order**, without reading inactive values. `value` uses small integers so exact comparison is straightforward in the example.

Two representations:

**Array of Structures (AoS):**

```text
rows:
  [{id:1, value:10, active:true},
   {id:2, value:NaN, active:false},
   {id:3, value:-4, active:true}]
```

**Structure of Arrays (SoA):**

```text
ids:       [ 1,   2,  3 ]
values:    [10, NaN, -4 ]
active:    [ 1,   0,  1 ]
```

SoA can help when kernels scan numeric columns contiguously, yet AoS→SoA conversion costs time and memory. **We will measure both the kernel-only path and the conversion-included path**, never taking kernel speed as the final verdict.

### Dataset and two implementations

The TypeScript snippets in sections 13–18 can be placed in **the same file**. Import `assert` from section 6 and `performance`/`process` below once. All examples run in Node.js with an appropriate TypeScript toolchain; this Markdown file does not configure packages or builds.

```ts
type DomainRow = Readonly<{
  id: number;
  value: number;
  active: boolean;
}>;

type Columns = Readonly<{
  ids: Int32Array;
  values: Float64Array;
  active: Uint8Array;
}>;

type CountAndSum = Readonly<{
  count: number;
  sum: number;
}>;

function makeRows(n: number, density: number): DomainRow[] {
  if (!Number.isSafeInteger(n) || n < 0 ||
      n > 1_000_000 ||
      !Number.isFinite(density) ||
      density < 0 || density > 1) {
    throw new Error("Invalid fixture arguments");
  }
  const activeOutOf100 = Math.round(density * 100);
  return Array.from({ length: n }, (_, i) => {
    // Deterministic distribution for reproducible benchmarks.
    const active = ((i * 37) % 100) < activeOutOf100;
    return {
      id: i + 1,
      value: active ? (i % 11) - 5 : Number.NaN,
      active
    };
  });
}

function toColumns(rows: ReadonlyArray<DomainRow>): Columns {
  const n = rows.length;
  const ids = new Int32Array(n);
  const values = new Float64Array(n);
  const active = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    const row = rows[i];
    ids[i] = row.id;
    values[i] = row.value;
    active[i] = row.active ? 1 : 0;
  }
  return { ids, values, active };
}

function sumRows(rows: ReadonlyArray<DomainRow>): CountAndSum {
  let count = 0;
  let sum = 0;
  for (const row of rows) {
    if (!row.active) continue;
    count++;
    sum += row.value;
  }
  return { count, sum };
}

function sumColumns(columns: Columns): CountAndSum {
  const n = columns.active.length;
  if (columns.ids.length !== n ||
      columns.values.length !== n) {
    throw new Error("SoA columns have different lengths");
  }
  let count = 0;
  let sum = 0;
  for (let i = 0; i < n; i++) {
    if (columns.active[i] !== 1) continue;
    count++;
    sum += columns.values[i];
  }
  return { count, sum };
}
```

**Example limits:** `makeRows` generates pre-controlled valid data; in production, input boundaries must validate `id`, masks, finite values, and schema uniqueness. `sumRows` and `sumColumns` are not parsers for untrusted data. When reading external files/DBs, validate before timing the hot path or include validation in end-to-end measurements. `id` is shown solely to illustrate layout; summation does not use IDs, so if a real optimization drops the ID column, report the actual memory footprint honestly.

## 14. Equivalence tests before measuring speed

If one implementation skips inactive records differently from baseline, or reads `NaN` in inactive slots, results break. With small integers and at most one million items in the fixture, sums stay in exact `number` precision so strict equality works.

```ts
for (const n of [0, 1, 2, 3, 31, 32, 33, 10_001]) {
  for (const density of [0, 0.01, 0.25, 0.5, 1]) {
    const rows = makeRows(n, density);
    const columns = toColumns(rows);
    assert.deepStrictEqual(sumColumns(columns), sumRows(rows));
  }
}

assert.deepStrictEqual(sumRows([]), { count: 0, sum: 0 });
assert.deepStrictEqual(
  sumColumns(toColumns(makeRows(1, 1))),
  sumRows(makeRows(1, 1))
);
assert.deepStrictEqual(
  sumColumns(toColumns(makeRows(1, 0))),
  { count: 0, sum: 0 }
);
```

The test matrix covers **empty arrays, singletons, all-active, all-inactive, sparse density, and 31/32/33 boundaries**. For arbitrary floating-point workloads, reordered additions can cause rounding differences; define contracted tolerances or deterministic reductions.

**Important:** check both `count` and `sum`, not just `sum`. Two datasets can sum to 0 yet differ in active element counts. In ECS applications, also verify **ID↔offset, ordering, and component mapping**, because identical count/sum can still attach values to the wrong entities.

## 15. Monotonic clocks and a synchronous benchmark harness

In Node.js, `performance.now()` provides a high-resolution monotonic timer suited to measuring durations. Never use `Date.now()` to guess timings of a few microseconds, and never use calendar wall clocks that system time adjustments can jump.

The function below measures **each synchronous kernel call**. It records wall-clock throughput, per-call duration distribution, and an observable checksum:

```ts
import { performance } from "node:perf_hooks";

type SyncBenchmark = Readonly<{
  name: string;
  operations: number;
  wallMs: number;
  throughputOpsPerSecond: number;
  latency: LatencySummary;
  checksum: number;
}>;

function measureSync(
  name: string,
  operation: () => number,
  warmup = 200,
  operations = 1_000
): SyncBenchmark {
  if (!Number.isSafeInteger(warmup) || warmup < 0 ||
      !Number.isSafeInteger(operations) || operations <= 0) {
    throw new Error("Invalid benchmark size");
  }

  let checksum = 0;
  for (let i = 0; i < warmup; i++) {
    checksum += operation();
  }

  const durationsMs: number[] = [];
  const runStart = performance.now();
  for (let i = 0; i < operations; i++) {
    const start = performance.now();
    checksum += operation();
    durationsMs.push(performance.now() - start);
  }
  const wallMs = performance.now() - runStart;
  if (!Number.isFinite(checksum) || !(wallMs > 0)) {
    throw new Error("Invalid benchmark measurement");
  }
  return {
    name,
    operations,
    wallMs,
    throughputOpsPerSecond: operations / (wallMs / 1000),
    latency: summarizeLatencies(durationsMs),
    checksum
  };
}
```

Running on the same dataset:

```ts
const rows = makeRows(20_000, 0.25);
const columns = toColumns(rows);
const expected = sumRows(rows);
assert.deepStrictEqual(sumColumns(columns), expected);

const aosHot = measureSync(
  "AoS kernel",
  () => sumRows(rows).sum
);
const soaHot = measureSync(
  "SoA kernel (columns built once)",
  () => sumColumns(columns).sum
);
const soaWithImport = measureSync(
  "SoA including AoS-to-SoA conversion",
  () => sumColumns(toColumns(rows)).sum,
  30,
  200
);

console.log(aosHot);
console.log(soaHot);
console.log(soaWithImport);
// No ms/s numbers are predicted upfront:
// Results depend on Node/V8, JIT, CPU, load, and data.
```

### Accurate interpretation

- `aosHot`: measures scanning an existing array of objects.
- `soaHot`: measures scanning pre-built columns; **excludes import cost**.
- `soaWithImport`: includes conversion in every operation; if the real pipeline imports per request, this is closer to end-to-end.
- `throughputOpsPerSecond` counts **kernel invocations**, not real requests/s. Since each call processes 20,000 rows, you can compute `records/s` from scanned rows and duration, stating `rows/operation`.
- `latency.p99Ms` is **per synchronous call in the harness**, not full request latency with queueing, I/O, and serialization.

**Harness limitations:** `performance.now()` has finite overhead and resolution; each iteration measures a single potentially fast operation. For kernels taking nanoseconds/microseconds, batch multiple calls per sample and normalize, or use a dedicated benchmark framework. No timing wrapper eliminates JIT, optimizer, GC, CPU scheduling, or OS noise. `checksum` makes results observable, not proof the JIT did not optimize parts away.

**Never compare runs with different operation counts as having equal statistical precision.** `soaWithImport` runs fewer rounds to avoid excessive allocation, so error margins and confidence differ; serious conclusions require multiple processes/forks and cross-run distribution analysis.

## 16. Why measure both kernel-only and end-to-end?

A real path may include:

```text
Input JSON / database rows
      |
      v
Validation + parsing + normalization
      |
      v
AoS-to-SoA conversion / batch materialization
      |
      v
Hot kernel: scan / simulation / aggregation
      |
      v
SoA-to-domain projection / serialization
      |
      v
Output I/O, network, persistence
```

Let:

\[
T_{\mathrm{SoA}}(k)
=T_{\mathrm{import}}+kT_{\mathrm{kernel,SoA}}+T_{\mathrm{export}}
\]

\[
T_{\mathrm{AoS}}(k)
=kT_{\mathrm{kernel,AoS}}
\]

in a simple model where input arrives as AoS, is processed `k` times, and converts in/out once. This is a **cost model, not measured data**; validation, I/O, and buffer lifetime may need to be added to both sides.

If import/export is costly yet data is scanned over 100 ticks, conversion amortizes. If scanned once, SoA can be **slower end-to-end** despite a faster kernel.

### Hypothetical arithmetic example

Suppose:

| Component | Hypothetical time |
|---|---:|
| One AoS kernel pass | 5 ms |
| One SoA kernel pass | 3 ms |
| AoS→SoA conversion | 8 ms |
| SoA→output conversion | 2 ms |

At `k=1`: AoS = 5 ms, SoA = 13 ms → SoA is **slower**. At `k=10`: AoS = 50 ms, SoA = 40 ms → SoA is **faster in this model**. Break-even occurs when:

\[
8+3k+2<5k \implies k>5.
\]

Never use illustrative arithmetic tables as real benchmarks. Deployment decisions require measuring the **real path and distribution of k**, including inter-tick memory retention, schema updates, and cross-worker synchronization.

## 17. Measuring queue, service, and end-to-end latency separately

Measuring only synchronous kernels misses requests waiting in queues. The example below simulates a **burst**: all `jobs` are treated as enqueued simultaneously, with up to `concurrency` async workers pulling tasks. This is **not an open-loop rate-controlled generator**.

```ts
type BurstReport = Readonly<{
  offered: number;
  succeeded: number;
  failed: number;
  wallMs: number;
  successThroughputPerSecond: number;
  queueLatency: LatencySummary;
  serviceLatency: LatencySummary;
  endToEndLatency: LatencySummary;
}>;

async function runBurst(
  jobs: number,
  concurrency: number,
  task: (jobId: number) => Promise<void>
): Promise<BurstReport> {
  if (!Number.isSafeInteger(jobs) || jobs < 0 ||
      !Number.isSafeInteger(concurrency) ||
      concurrency <= 0) {
    throw new Error("Invalid load parameters");
  }

  const queuedAt = performance.now();
  const queueWaits: number[] = [];
  const serviceTimes: number[] = [];
  const endToEndTimes: number[] = [];
  let nextJob = 0;
  let succeeded = 0;
  let failed = 0;

  async function worker() {
    for (;;) {
      const jobId = nextJob++;
      if (jobId >= jobs) return;

      const startedAt = performance.now();
      const queueMs = startedAt - queuedAt;
      try {
        await task(jobId);
        const finishedAt = performance.now();
        queueWaits.push(queueMs);
        serviceTimes.push(finishedAt - startedAt);
        endToEndTimes.push(finishedAt - queuedAt);
        succeeded++;
      } catch {
        failed++;
        // Production must also log latency and reason for failed jobs,
        // rather than excluding them from success histograms.
      }
    }
  }

  // Workers share one event loop, suitable for async I/O simulation;
  // Does NOT create CPU parallelism for CPU-bound JS.
  const workers = Array.from(
    { length: Math.min(concurrency, jobs) },
    () => worker()
  );
  await Promise.all(workers);

  const wallMs = performance.now() - queuedAt;
  return {
    offered: jobs,
    succeeded,
    failed,
    wallMs,
    successThroughputPerSecond:
      wallMs > 0 ? succeeded / (wallMs / 1000) : 0,
    queueLatency: summarizeLatencies(queueWaits),
    serviceLatency: summarizeLatencies(serviceTimes),
    endToEndLatency: summarizeLatencies(endToEndTimes)
  };
}
```

Example run:

```ts
const report = await runBurst(
  100, 8,
  async () => {
    await new Promise<void>((resolve) => setTimeout(resolve, 2));
  }
);
assert.equal(report.offered, 100);
assert.equal(report.succeeded + report.failed, 100);
assert.equal(report.endToEndLatency.count, 100);
console.log(report);
```

### Interpret results carefully

- Because all 100 jobs enter at once, later jobs wait longer than earlier ones; `queueLatency` is **wait time from burst start** until a worker picks up the job.
- `serviceLatency` is time from worker pickup to task resolution, **excluding prior queue wait**.
- `endToEndLatency` is time from burst enqueue to task completion; compare this against SLOs if matching the real work model.
- `successThroughputPerSecond` counts only successful completions; failed jobs are reported separately.
- Histograms in this example cover **only successful jobs**. If slow tasks frequently time out or fail, looking only at “success p99” is overly optimistic; production must track **time-to-error, timeouts, and loss/rejection**.
- `setTimeout(2)` does not promise exactly 2 ms. Actual times depend on the event loop, OS, and load.

**Clock and arrival times:** all jobs are “enqueued” immediately when the function starts; it does not schedule independent arrivals over seconds/minutes. For arrival-rate testing, log each job's `scheduledArrivalAt`, load-generator lag, and behavior when offered rate exceeds capacity.

## 18. Measuring memory usage in Node.js

Node.js exposes process memory snapshots. The example below converts using **MiB = 1,048,576 bytes**, avoiding confusion with decimal MB:

```ts
import process from "node:process";

const MIB = 1024 * 1024;

type MemorySnapshot = Readonly<{
  rssMiB: number;
  heapUsedMiB: number;
  heapTotalMiB: number;
  externalMiB: number;
  arrayBuffersMiB: number;
}>;

function snapshotMemory(): MemorySnapshot {
  const m = process.memoryUsage();
  return {
    rssMiB: m.rss / MIB,
    heapUsedMiB: m.heapUsed / MIB,
    heapTotalMiB: m.heapTotal / MIB,
    externalMiB: m.external / MIB,
    arrayBuffersMiB: m.arrayBuffers / MIB
  };
}

const beforeMemory = snapshotMemory();
const largeColumns = toColumns(makeRows(100_000, 0.5));
const afterMemory = snapshotMemory();

console.log({ beforeMemory, afterMemory });
console.log(sumColumns(largeColumns));
```

**Never conclude `afterMemory.heapUsedMiB - beforeMemory.heapUsedMiB` equals `toColumns` allocation.** That call creates hundreds of thousands of new row objects in `makeRows`, typed arrays, runtime internals, and GC activity. Typed array backing storage may show up in `arrayBuffers`/`external`. To quantify an allocation path accurately, use allocation sampling profilers or tighter controls.

To calculate **raw payload explicitly requested** when creating the columns:

\[
B_{\mathrm{columns}}=N(4+8+1)=13N\text{ bytes}
\]

because `Int32Array` takes 4 bytes/element, `Float64Array` takes 8, and `Uint8Array` takes 1. For 100,000 slots, total column payload is roughly **1,300,000 bytes**, excluding headers, alignment, row objects, and allocator overhead. This is a **schema calculation**, not RSS or actual total JVM/V8 allocation.

### Observed peak RSS in async tasks

```ts
async function observeAsyncPeak<T>(
  task: () => Promise<T>,
  intervalMs = 25
): Promise<{
  result: T;
  startRssMiB: number;
  endRssMiB: number;
  observedPeakRssMiB: number;
}> {
  if (!Number.isFinite(intervalMs) || intervalMs <= 0) {
    throw new Error("Invalid sampling interval");
  }
  const startBytes = process.memoryUsage().rss;
  let peakBytes = startBytes;
  const timer = setInterval(() => {
    peakBytes = Math.max(
      peakBytes, process.memoryUsage().rss
    );
  }, intervalMs);

  try {
    const result = await task();
    const endBytes = process.memoryUsage().rss;
    peakBytes = Math.max(peakBytes, endBytes);
    return {
      result,
      startRssMiB: startBytes / MIB,
      endRssMiB: endBytes / MIB,
      observedPeakRssMiB: peakBytes / MIB
    };
  } finally {
    clearInterval(timer);
  }
}
```

**Important caveat:** `setInterval` runs only when the event loop gets a chance to execute callbacks. If the task is a long synchronous CPU-bound loop, the timer may **not fire while the peak occurs**. Sampling every 25 ms can also miss brief spikes. Thus the name `observedPeak` is intentional: never call this **absolute peak RSS**. For strict peak-memory tests, monitor the process externally, use profilers, OS/cgroup metrics, or run tasks in a separate worker/process with appropriate sampling.

## 19. Allocation rate: right ways and wrong ways to measure

Three different numbers are often confused:

1. **Requested payload bytes:** per schema, e.g., `13N` bytes for three typed arrays; excludes all overhead.
2. **Actual runtime allocated bytes:** total allocations observed by a profiler; includes wrapper objects, temporary arrays, strings, closures, and native allocations.
3. **Retained bytes after GC:** data still held at a point in time; not total allocations.

A system can allocate `2 GiB/s` in short-lived objects while maintaining a `200 MiB` live set. A pool can allocate few objects per minute while retaining `800 MiB` after peak. **Both require different diagnostics**.

### Recommended methods

- Use an **allocation profiler/sampler** to identify which stacks/sites allocate objects.
- Tie allocation rate to the same measurement interval as throughput to compute `allocated bytes/op`, if tooling supplies suitable byte counts.
- On the JVM, JMH can report `gc.alloc.rate.norm` for microbenchmarks; inspect GC/JFR/async-profiler to separate allocation sites from live set.
- On Node.js, inspect V8 allocation/heap profiles; use `process.memoryUsage()` for footprint, **never to infer allocation rate**.
- For direct/native buffers, record requested bytes, active buffer count, release behavior, and off-heap memory.
- Never force GC between every timed operation if production does not behave that way. Forcing GC alters workload and allocator behavior.

**Allocation count also differs from allocated bytes.** Creating one 8 MiB array is one large allocation; creating 100 small objects is 100 allocations. Trade-offs across frequency, size, lifetime, and locality matter more than merely “fewer `new` calls”.

## 20. Memory bounds and locality of AoS/SoA

For N slots in typed arrays:

\[
\text{Input payload}\approx 4N+8N+1N=13N\text{ bytes}.
\]

If outputs add two `Float64Array` columns `positionX` and `positionY`:

\[
\text{Output payload}\approx16N\text{ bytes}.
\]

If double buffering is required for both position columns:

\[
\text{Position buffers}\approx32N\text{ bytes}.
\]

This excludes IDs, masks, adjacency, indexes, object wrappers, padding, import/export copies, task descriptors, and runtime resources. With AoS, elements incur object/header/reference overhead; yet **there is no single fixed overhead across all V8/JVM versions**. Measure empirically rather than claiming “SoA always uses exactly 13N bytes total”.

### Working set and cache locality

Although SoA stores contiguous columns, a kernel scanning only `values` and `active` gains locality mainly when AoS objects contain many unused fields. If every request must read all fields of an object, AoS may suffice or be more convenient. CPU caches, prefetching, memory bandwidth, and branch prediction all shape outcomes.

**Heap/RSS does not reveal cache hit rate.** Profile CPU/hardware counters when they genuinely clarify bottlenecks, then re-measure end-to-end times. Never equate “fewer stored bytes” with “fewer bytes moving across the memory hierarchy”.

## 21. Batch size: higher throughput can raise latency

Batching amortizes fixed costs of dispatch, I/O, validation, or API calls. A simple model:

\[
T_{\mathrm{batch}}(B)=T_{\mathrm{fixed}}+B\,T_{\mathrm{per-item}}.
\]

Theoretical batch throughput without other bottlenecks:

\[
\frac{B}{T_{\mathrm{fixed}}+B\,T_{\mathrm{per-item}}}.
\]

As B grows, fixed cost spreads across more items. Yet large batches:

- May wait to accumulate enough elements before processing starts.
- Increase wait latency for the first item in a batch.
- Raise peak memory and data-copy volume.
- Can cause cache pressure or larger GC cycles.
- Can force retrying the entire batch on a single invalid item unless the contract supports partial handling.

### What to measure when varying batch size

| Measurement | Why it matters |
|---|---|
| `batches/s` | Batch processing capacity |
| `records/s` | Actual data throughput |
| `first-item-to-result latency` | Latency of early arrivals |
| `last-item-to-result latency` | Items arriving just before flush |
| p95/p99 **request** latency | Impact on user experience/SLI |
| `batch_fill_ratio` | Whether batches actually fill as expected |
| peak buffer memory | Cost of holding batches in queues |
| failure/retry rate | Whether large batches make failures costlier |

A test measuring processing **only after the batch is assembled** cannot prove per-record end-to-end latency. Measure **from record arrival time** if that is the contract.

## 22. ECS and phased execution: kernel time is not tick time

An ECS often has multiple systems reading/writing components across phases:

```text
Tick starts
  → Query/assemble component views
  → MovementSystem
  → CollisionSystem
  → Structural changes + compaction
  → Barrier/snapshot publication
  → Tick completes
```

Measuring only `MovementSystem` and concluding “ticks are faster” can overlook:

- Time finding query-matching entities and building views.
- Cost of moving entities across archetypes/chunks.
- Synchronization when systems have read/write conflicts.
- Copying or swapping double buffers.
- Updating entity ID↔offset mappings.
- Snapshot serialization for networking.
- Long-tail stragglers at worker barriers.

### Metrics to report for ECS

| Level | Metric |
|---|---|
| **Per-system** | time and estimated memory traffic, entities processed |
| **Per-phase** | total phase time, barrier wait, scheduler overhead |
| **Per-tick** | ticks/s, p50/p95/p99 tick latency, deadline misses |
| **Memory** | bytes/slot, active density, chunk occupancy, allocations, RSS |
| **Correctness** | component/ID counts, snapshot versions, determinism |

In games/simulations targeting 60 ticks/s, the theoretical average budget per tick is roughly `1000/60 ≈ 16.67 ms`. This is **only an arithmetic budget** and depends on rendering, networking, and scheduling design. It does not mean one system can consume all 16.67 ms, nor guarantee p99 meets deadlines.

**SIMD** and batching can speed up kernels, yet do not eliminate conversion, synchronization, and buffer ownership costs. Reliable measurements compare identical snapshots, identical outputs, and identical publication points.

## 23. Amdahl's law: system-wide speedup limits

If a portion taking fraction `f` of total time speeds up by factor `s`, leaving everything else constant, maximum speedup under Amdahl's model is:

\[
S_{\mathrm{total}}=\frac{1}{(1-f)+f/s}.
\]

Suppose a kernel takes 20% of a request and speeds up 2×:

\[
S_{\mathrm{total}}
=\frac{1}{0{,}8+0{,}2/2}
=\frac{1}{0{,}9}
\approx1{,}11.
\]

A 2× kernel speedup here yields only **~1.11× overall speedup** if model assumptions hold. If the optimization adds conversion, locking, or memory pressure, real-world gain can be smaller or negative.

### When Amdahl is not enough

Amdahl assumes relatively fixed work and time shares. In real systems:

- Speeding up the kernel can shift the bottleneck to I/O or queues.
- Higher throughput can alter concurrency distributions and GC.
- Larger data can push working sets out of cache, changing per-item cost.
- Some optimizations cut allocations yet grow live sets or pause times.

Therefore, **use Amdahl to guide prioritization**, then measure end-to-end at target load; never treat it as a promise that an improvement will reach `S`.

## 24. Warm-up, cold start, and working set

First-run trials do not necessarily reflect steady-state performance:

- **JIT warm-up:** V8/HotSpot compile and optimize hot paths. Cold times differ from warm times.
- **Class/module loading:** loading modules, initializing structures, caches, or initial connections carries distinct cost.
- **Page cache and I/O cache:** initial file reads may hit disk while later reads hit page cache.
- **CPU cache and TLB:** small working sets fit in cache; larger sets incur RAM accesses.
- **GC and allocator state:** GC timing or heap sizing can vary between runs.
- **Special compiler optimizations:** unused outputs can be eliminated; repeated constant data behaves differently from changing production data.

### Cold and warm can both be critical problems

| Scenario | Appropriate measurement point |
|---|---|
| Function called millions of times in a long-lived service | Warm steady-state kernel and end-to-end |
| One-shot CLI that exits immediately | Startup + parse + transform + exit |
| Serverless or autoscaling workers | Cold start, resource initialization, and steady-state |
| Hourly batch jobs | Total job time, import/export, and peak memory |
| Game/simulation ticks | Warm tick latency and structural-change tail spikes |

**Never exclude warm-up when cold start is the real goal.** Conversely, when comparing steady-state kernels, warm up fairly and state how much warm-up was excluded. Reusing a single process across variants lets later variants inherit cache/JIT state; alternate order and use multiple independent processes/forks.

### Hot cache vs. cold cache

If a microbenchmark loops over one `N=1024` buffer, it tests a cache-hot path, whereas production may scan changing buffers totaling several GiB. To verify locality, test at least two regimes:

1. **Repeated same data:** scanning one buffer repeatedly, mirroring multi-tick reuse.
2. **Changing batches:** rotating across distinct memory regions, mirroring independent requests/streams.

Never claim unverified CPU “cache-clearing tricks” simulate production faithfully; focus on **defining access patterns and making workloads representative**.

## 25. Controlling noise variables before measuring

A meaningful comparison records conditions:

| Axis | What to fix or record |
|---|---|
| Runtime | Node/JDK version, V8/JIT, GC, flags |
| Hardware | CPU, core/thread counts, RAM, NUMA if relevant |
| Environment | OS, container limits, power mode, background load |
| Workload | N, density, distribution, schema, payload, batch size |
| Measurement scope | Kernel-only vs. end-to-end; validation/import/export included? |
| Concurrency | Worker count, scheduling, in-flight limit, arrival model |
| Warm-up | Round count, duration, data/cache state |
| Sampling | Sample size, window, histogram/percentile algorithm |
| Correctness | Golden/reference tests, errors/timeouts, checksums |
| Memory | Heap, RSS, external/direct, peak, sampling method |

**Never change three things at once**—for example, switching to SoA, raising concurrency from 1 to 8, and growing batch size from 100 to 10,000—and credit the gain to SoA. Run single-variable controlled experiments first, then test interactions intentionally when needed.

### A/B comparisons with alternating order

One way to reduce time bias:

```text
Run 1: Baseline A → Candidate B
Run 2: Candidate B → Baseline A
Run 3: Baseline A → Candidate B
Run 4: Candidate B → Baseline A

Each run has equivalent setup, warm-up, and inputs.
Compare pairs or multi-run distributions, never just
“B won on the first run”.
```

For JVM microbenchmarks, JMH handles warm-up/measurement/forks; for Node/V8, suitable frameworks or multi-process harnesses avoid tying results to one JIT trajectory. Yet **a benchmark framework cannot rescue an off-target workload**.

## 26. Dispersion, sample size, and decision thresholds

Never lock in an optimization just because two initial numbers differ by 2%. That gap may lie inside natural jitter from the OS scheduler, CPU frequency, GC, JIT, or load generator.

Responsible reporting:

- Run multiple **independent trials** (across multiple processes/forks if possible).
- Save raw results or per-run histograms alongside environmental metadata.
- Compute median/mean throughput across runs with dispersion ranges.
- Compare tail latencies at **equivalent offered rates and error compositions**, not filtered success subsets.
- Use confidence intervals or statistical analysis for high-stakes decisions, keeping in mind sequential samples can be time-correlated.
- Define **meaningful improvement thresholds** upfront, e.g., ≥ 10% end-to-end latency reduction with ≤ 5% peak memory growth. Such numbers are **decision-design templates**, not universal SLOs.

### Hypothetical results and how to read them

| Option | Hypothetical end-to-end p99 | Hypothetical throughput | Hypothetical peak RSS |
|---|---:|---:|---:|
| A — baseline | 180 ms | 6,000 records/s | 400 MiB |
| B — SoA kernel | 170 ms | 6,800 records/s | 650 MiB |
| C — scoped single-buffer reuse | 165 ms | 6,700 records/s | 430 MiB |

If the RSS budget is 512 MiB, **B fails deployment eligibility despite higher throughput**. If C improves p99 within budget, C is the candidate for deeper testing. This table illustrates multi-criteria decisions, **not measurements from any real machine**.

**Confidence also depends on distribution:** p99 is a tail estimate. A 10 ms p99 gap across 200 requests differs statistically from 10 ms across millions of requests. Inspect sample size, stability, errors/timeouts, and observation metrics.

## 27. CPU time, wall time, and resource wait time

An operation can have `wall time = 200 ms` using only 3 ms of CPU while waiting on I/O, queues, or scheduling. Conversely, a 20 ms single-core CPU-bound kernel uses close to 20 ms CPU, depending on runtime and measurement.

| Time | Meaning | When used |
|---|---|---|
| **Wall-clock elapsed** | Start to finish, including waits | User latency, batch duration |
| **CPU user time** | CPU time running user-space code | Quantifying compute cost |
| **CPU system time** | CPU time inside OS kernel | Syscall/I/O overhead |
| **Queue wait** | Waiting before worker pickup | Scheduling, backpressure |
| **Blocked/waiting** | Waiting on locks, disk, network, barriers | Explaining low CPU alongside high latency |

Node.js provides `process.cpuUsage()` for cumulative user/system CPU time of the process. This **does not replace per-request latency** and includes other activity in the process. On multithreaded processes, CPU time in a window can exceed wall time multiplied by one core.

Reading two CPU checkpoints:

```ts
const cpuBefore = process.cpuUsage();
const wallBefore = performance.now();

// Illustrative work, not a precise CPU test.
const dataForCpu = makeRows(50_000, 0.5);
const outputForCpu = sumRows(dataForCpu);

const cpuDelta = process.cpuUsage(cpuBefore);
const wallDeltaMs = performance.now() - wallBefore;
console.log({
  wallDeltaMs,
  cpuUserMs: cpuDelta.user / 1_000,
  cpuSystemMs: cpuDelta.system / 1_000,
  count: outputForCpu.count
});
```

Here timing covers **fixture allocation and processing**, not just `sumRows`. CPU time covers **the whole process in that interval**, including runtime background tasks. To attribute time to functions, use sampling profilers or appropriately scoped traces.

## 28. GC, leaks, fragmentation, and pools: reading memory over time

A single memory sample rarely explains behavior. Observe at least three phases:

```text
1. Idle baseline    → background memory
2. Rising/peak load → live data + transients + runtime overhead
3. Falling/idle     → memory after peak load

Repeat cycle 2→3 multiple times to observe trends.
```

### Signals to distinguish

**Allocation churn:** heap/RSS oscillates with GC while post-GC live set stays flat; allocation rate can be high. A pool may not beat GC here.

**Intentional retention:** caches/object pools keep memory after peak, preventing heap live set or external memory from shrinking. This can be valid design, provided budgets and eviction/shrink policies exist.

**Logical leak:** a structure continuously retains unneeded references; post-appropriate-GC live set climbs across load cycles. Use heap snapshots/dominator trees, not RSS alone.

**Fragmentation/reserved memory:** runtime/allocators may keep mapped pages even after objects are freed. RSS not dropping back to baseline **does not alone prove** reference leaks.

**Direct/off-heap pressure:** `ByteBuffer.allocateDirect`, native buffers, typed-array backing stores, mmap, or native libraries follow lifecycles outside the managed heap. Stable Java heap does not rule out hitting process memory limits.

### What to measure over time?

| Metric | Suggested interpretation |
|---|---|
| Heap used after GC | Is the live set trending upward? |
| Heap committed | Is the runtime keeping extra heap regions? |
| RSS and peak RSS | Pressure against process/container limits |
| External/direct/arrayBuffers | Off-heap or backing buffer usage |
| Allocation bytes/s | Churn level, even when retained memory is flat |
| GC count/pauses | Latency cost of GC under current load |
| Idle pool bytes/in-use bytes | Pool retention vs. active work |
| Backlog/in-flight | Is memory growing because queues are backing up? |

**Never call `global.gc()` arbitrarily inside benchmarks.** On Node.js, exposing and triggering GC requires special flags/conditions and alters measurement traits. It can be a **separate diagnostic experiment** in controlled settings, never a substitute for allocation profiling.

## 29. Tracking long-tail and memory pressure in async pipelines

A pipeline has stages:

```mermaid
flowchart LR
    A["Event source"] --> B["Bounded queue"]
    B --> C["Parse/validate"]
    C --> D["Batch builder"]
    D --> E["Compute SoA/ECS kernel"]
    E --> F["Serialize/I/O"]
    F --> G["ACK / publish output"]
```

Speeding up the compute stage may shorten the queue ahead of it. Yet if serialization/I/O becomes the bottleneck, output buffers pile up and **peak memory rises**. Therefore monitor **every queue, queued bytes, and buffer release times**, not just kernel throughput.

### Bound queues by bytes, not only job count

A queue of 1,000 jobs × 1 KiB differs starkly from 1,000 jobs × 10 MiB. Use:

\[
\text{queuedBytes}=\sum_{\text{jobs in queue}}\text{retainedPayloadBytes(job)}
\]

and set system budgets accordingly. If a job holds a view over a large backing buffer, retained memory can exceed the view's logical payload; track **backing allocation/lifetime**, not just `view.byteLength`.

### Measuring under backpressure

When a queue fills, a system may:

- wait before admitting more work;
- reject or return 429/busy;
- drop according to policy;
- coalesce/dedupe by key;
- spill to disk;
- ask upstream to slow down.

To evaluate performance, record **offered rate, accepted rate, completed success rate, rejected/dropped count, queue wait, end-to-end latency, and memory**. An algorithm “keeping queues short” by silently dropping requests yields pretty latencies while violating business contracts.

## 30. Common benchmark traps

**“A faster loop means a faster API.”** No. End-to-end includes import/export, queues, I/O, validation, and GC.

**“Throughput went up so every user gets faster responses.”** No. Queue wait and p99 can rise near saturation.

**“Queue p99 plus service p99 equals total p99.”** No. Percentiles do not add linearly.

**“p99 is the slowest request.”** No. Depending on sample count and percentile convention, max can be much higher than p99.

**“Averaging per-minute p99s gives hourly p99.”** No. Merge histograms/samples using a proper method.

**“Closed-loop load always matches real arrival rates.”** No. Pick load models matching real behavior; watch out for coordinated omission.

**“16 Promises create 16 CPU compute threads.”** No. One event loop does not parallelize CPU-bound JS; use worker threads/processes or parallel runtimes.

**“Memory after minus memory before equals bytes allocated.”** No. Allocations and retained memory differ; GC and allocators intervene.

**“High RSS means a Java/JS heap leak.”** No. External/direct/native memory, fragmentation, mmap, and reserved arenas can drive RSS.

**“Fewer allocations mean less memory.”** No. Pools/caches cut churn while raising live set or peak RSS.

**“Direct buffers are always faster than heap buffers.”** No. Depends on I/O, lifetime, allocation, copying, and workload.

**“SoA is always better than AoS.”** No. Access patterns, conversion cost, caches, and maintenance determine the winner.

**“SIMD happens automatically whenever data is contiguous.”** No. Compiler/ISA, data types, alignment, stride, and dependencies govern vectorization.

**“Once JIT is warm, cold start doesn't matter.”** Not if services restart frequently or scale out.

**“One benchmark run with good numbers is enough.”** No. Repeat under controlled conditions and report dispersion.

**“Benchmarks ignoring output still measure true processing cost.”** Compilers may eliminate unobserved work; consume results and verify semantics.

**“Measuring allocation only requires before/after heap snapshots.”** No. Use allocation profilers or suitable runtime tools.

**“Memory limits can be ignored if latency drops.”** No. An optimization breaching container limits risks OOM kills.

**“Measuring only success latency is enough.”** No. Errors, timeouts, and rejections strongly skew statistics.

**“Optimization can drop validation to run faster.”** Unfair if safety contracts change; measure equal functionality or explicitly accept the design change.

## 31. Applied exercises and scenarios

### Scenario A — Misleading batches/s throughput

System A reports 200 batches/s at 250 records/batch. System B reports 100 batches/s at 1,000 records/batch. Which processes more records?

> **Hint:** A = 50,000 records/s, B = 100,000 records/s. Yet you must also measure batch-assembly wait, per-record latency, memory, and error rate for a full evaluation.

### Scenario B — Fast kernel yet slower request

SoA cuts kernel time from 8 to 4 ms, but import/export costs 7 ms per request. AoS needs no import/export. Should SoA be used?

> **Hint:** For a single pass, AoS is 8 ms vs. SoA 11 ms in this simple model; SoA is slower. If data is reused across many ticks, measure break-even and end-to-end.

### Scenario C — Pretty p99 while timeouts climb

After optimization, **success** p99 drops from 190 to 120 ms, while timeouts jump from 0.1% to 4%. Is “faster” accurate?

> **Hint:** No. Success latency omits failed/slow requests; inspect success rate, timeout latency, offered rate, rejected work, and overall SLOs.

### Scenario D — Negative heap delta

A test allocates many buffers. Post-test `heapUsed` is 10 MiB lower than pre-test because GC ran. Can you conclude the algorithm “freed 10 MiB” and allocated nothing?

> **Hint:** No. Heap delta reflects retained/GC/allocator states at two snapshots, not allocated bytes. Use allocation profilers and monitor heap/external/RSS over time.

### Scenario E — Pool retains memory after peak

Peak load needs 200 buffers × 4 MiB, and afterward the idle pool keeps them all. Idle allocation rate is near zero, yet RSS stays high. What is the issue?

> **Hint:** The pool holds ~800 MiB of payload plus overhead. Add idle budgets/shrinking and track live set/retained bytes; GC cannot reclaim reachable buffers.

### Scenario F — Wrong p99 aggregation

Two 1-minute windows have 100 and 10,000 requests. Someone averages their p99s for overall p99. Why is this wrong?

> **Hint:** Different weights and percentiles are nonlinear. Merge histograms/samples properly, then compute the combined percentile.

### Scenario G — Coordinated omission

A load generator sends one request, waits for the response, and only then sends the next. During a 2-second server stall, no new requests are created. If production traffic arrives steadily, how can measurements mislead?

> **Hint:** It misses queueing delays real requests would suffer. Use independent arrival schedules for open-loop load models; record scheduled times, actual send times, queues, and timeouts.

### Scenario H — Increasing concurrency lengthens queues

Throughput plateaus past 8 workers while p99 spikes at 32 workers. What causes should be checked?

> **Hint:** CPU/memory bandwidth/locks/GC/DB are saturated, increasing queueing and contention. Measure utilization, queue wait, saturation curves, and cap concurrency appropriately.

### Scenario I — Same N yet different active density

Two SoA benchmarks have N=1 million: one at 1% active, one at 99%. Results differ sharply. Why?

> **Hint:** Field read/write counts, branch prediction, compaction K, and output sizes differ. Record N, K/N, mask distribution, and conversion costs.

### Scenario J — Timer-based “peak RSS” misses a spike

A synchronous CPU-bound task consumes huge RAM for 100 ms and frees it; `setInterval(25)` on the same event loop misses the peak. Why?

> **Hint:** The event loop cannot fire timer callbacks while blocked by synchronous work. Monitor externally via OS/worker tools or profilers; label timer-sampled figures *observed peak*.

### Scenario K — Fast ECS movement yet unchanged ticks

`MovementSystem` is 2× faster, yet ticks/s barely moves. What should you do?

> **Hint:** Measure scheduler, other systems, query assembly, barriers, compaction, and snapshots. Apply Amdahl's law to check movement's share; avoid optimizing non-dominant steps.

### Scenario L — Measurement lacking correctness

An SIMD version skips trailing elements when N is not divisible by vector width, scoring 12% faster in benchmarks. How should this be treated?

> **Hint:** It is a bug, not an optimization. Test `N=0, 1, width-1, width, width+1`; match the reference output before benchmarking equal workloads.

### Scenario M — Allocations drop yet p99 rises

An object pool cuts allocations/s yet retains many buffers behind one global lock for 16 workers. p99 climbs. What should be measured to diagnose?

> **Hint:** Lock contention/wait, reset cost, idle/in-use memory, GC live set, RSS, and throughput; compare against fresh allocation or per-owner reuse without a global pool.

### Scenario N — Measurement tooling alters the program

Detailed allocation profiling visibly slows the service; throughput differs when profiling is off. Which numbers can be published?

> **Hint:** Document profiler overhead and settings. Use profiles to locate allocation sites, and measure final performance with lightweight instrumentation across repeated runs; never mix different overhead levels as equal conditions.

## 32. Repeatable end-to-end experimental workflow

Recommended workflow for DOP/DOD problems:

1. **Freeze semantics:** input schema, valid/invalid cases, outputs, units, and invariants.
2. **Choose targets:** e.g., sustained throughput, p99 at offered load, bytes allocated/op, peak RSS.
3. **Prepare workloads:** N, active density, patterns, batch sizes, concurrency, and properly anonymized realistic data.
4. **Run correctness suite** on both AoS and SoA, including empty/singleton/sparse/large and tail boundaries.
5. **Collect end-to-end baseline** at current load, with p95/p99, errors, and memory.
6. **Profile bottlenecks:** CPU, allocation sites, queue wait, GC, I/O.
7. **Measure kernel separately** to understand why one representation might win.
8. **Measure conversion and integration**, without omitting “cold” costs paid on every request.
9. **Run warm-up and multiple independent runs** in an environment with logged runtime/versions.
10. **Sweep offered rates** to locate saturation and the latency knee.
11. **Test batch sizes and worker counts** within memory budgets.
12. **Measure allocations with a profiler**, never from heap deltas.
13. **Monitor peak RSS and live set** across peak loads and idle recovery.
14. **Measure errors/timeouts/rejected requests** alongside latency, not successes alone.
15. **Compare equal functional scopes**, including validation, snapshots, barriers, and I/O where applicable.
16. **Aggregate multiple runs** with well-defined metrics, avoiding averaging p99s.
17. **Make multi-criteria decisions:** meaningful gains without breaking SLOs/RAM limits, at reasonable maintenance cost.
18. **Document results and set up regression gates** to catch degradations in future code/runtime updates.

### Benchmark report template to archive

```text
Experiment ID: perf-soa-scan-v3
Hypothesis: SoA reduces tick p99 when active density=25%.
Runtime: <Node/JDK version>, <GC flags>
Hardware: <CPU>, <RAM>, <OS/container limit>
Input: N=100000, K/N=25%, pattern=deterministic-distributed
Work unit: one complete tick (validation/import/kernel/export)
Load: 8 concurrent workers, offered schedule=<described>
Warm-up: <rounds/duration>
Measurement: <runs, samples, percentile method>
Correctness: PASS, golden/reference checksum=<id>

Baseline:
  success throughput <...> records/s
  p50/p95/p99 end-to-end <...> ms
  allocation <...> bytes/op
  peak RSS <...> MiB
  error/timeout <...> %
Candidate:
  same metrics, same conditions

Decision:
  <ACCEPT / REJECT / INVESTIGATE>
Evidence:
  profiler/run ID, histograms, environment, source revision
```

**Never fill blank slots with “nice numbers” in real reports.** In organizations using CI benchmarking, storing result provenance (code commit, binary, dataset version, runtime, infrastructure) separates code regressions from environmental shifts.

## 33. Checklist for measuring throughput, latency, allocation, and memory

1. **Have a specific hypothesis**, never optimizing just because it “sounds fast”.
2. **Have a functionally correct baseline** and reference tests before measuring.
3. **Define the work unit:** request, record, batch, entity, or tick.
4. **Define success/error/retry** in the throughput numerator.
5. **Use accurate wall-clock intervals** for completed units/s.
6. **Measure latency across exact boundaries:** enqueue, service, response, or snapshot publish.
7. **Report p50/p95/p99, mean, count, max** as appropriate.
8. **Never add per-phase percentiles** to estimate total percentile.
9. **Never average p99 across windows** without merging histograms/samples properly.
10. **Choose the right load model:** open-loop, closed-loop, burst, steady, soak.
11. **Check for coordinated omission**, scheduling lag, and load-generator saturation.
12. **Record offered/accepted/success/error rates** under backpressure.
13. **Measure queue length/wait and concurrency** alongside throughput.
14. **Compare equivalent workloads:** N, K/N, distribution, batch size, schema.
15. **Separate kernel-only and end-to-end**, disclosing import/export costs.
16. **Maintain equivalent correctness and validation** across variants.
17. **Distinguish allocated bytes from heap deltas/retained bytes.**
18. **Use allocation profilers** to identify sites and bytes/op.
19. **Measure heap, RSS, external/direct, and peak** per runtime.
20. **Never sum overlapping memory metrics** with containment relationships.
21. **Track live set and GC** across load/idle cycles.
22. **Check pools/caches/ThreadLocals** for post-peak memory retention.
23. **Document peak-sampling intervals and timer/event-loop limits.**
24. **Never force GC inside hot benchmarks** when production does not.
25. **Control warm-up, JIT, cold start, and cache state.**
26. **Use multiple runs/forks and alternate A/B order** to reduce bias.
27. **Report dispersion and sample size**, especially for p99/p99.9.
28. **Never infer SIMD/cache locality from layout names alone**; verify with profiles.
29. **Measure barriers/queues/structural changes in ECS**, not just hot systems.
30. **Set RAM, CPU, timeout, and backpressure budgets** before stress testing.
31. **Record code/runtime/hardware/dataset versions** for reproducibility.
32. **Decide using multiple criteria**, including maintainability and risk.
33. **Establish regression tests and monitoring** after deployment.

## Conclusion

**Measuring throughput, latency, allocation, and memory usage** connects data-representation choices to real system outcomes. Throughput captures work completed per unit time; latency requires clear boundaries and p50/p95/p99 distributions; allocation rate describes newly created bytes, while heap live set, RSS, and direct memory describe distinct footprint layers. **None of these four groups can substitute for the other three.**

In DOP, keep data contracts, correctness, and measurement scopes explicit. In DOD, apply AoS/SoA, batching, ECS, locality, and SIMD to **measured bottlenecks**, and include conversion, queueing, synchronization, and buffer lifetime costs. Kernel-only comparisons explain root causes, while **end-to-end throughput, tail latency, allocation, and memory budgets determine whether an optimization genuinely helps in production**. A sound decision is reproducible, backed by evidence, and never trades correctness or stability for an appealing benchmark number.
