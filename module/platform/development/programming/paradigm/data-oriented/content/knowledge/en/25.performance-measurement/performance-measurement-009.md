# Distinguishing Microbenchmark Results from Real Application Performance

A calculation over numeric arrays can run **three times faster** after moving from a list of objects to **Structure of Arrays (SoA)**. Yet after deployment, the API responds at nearly the same speed, or even slower. That does not necessarily mean the benchmark was wrong: the initial measurement may have timed only the **compute kernel**, whereas the real application must read data, decode, convert memory layouts, check permissions, run queries, serialize, wait in queues, and send results over the network.

**Microbenchmarks** and **end-to-end application performance** answer different questions. Microbenchmarks excel at isolating the cost of a small operation under controlled conditions. End-to-end measurements show **what users or operational jobs actually experience** when all components work together. Equating the two risks optimizing one loop cleanly while missing the product's real bottleneck.

In **Data Oriented Programming (DOP)**, separating data from processing, specifying clear contracts, and minimizing mutable state help produce kernels with stable inputs and outputs. At the same time, choosing AoS, SoA, AoSoA, ECS, batch sizes, memory locality, and SIMD incurs **non-kernel costs** that must be accounted for. This lesson in the **Performance Measurement** chapter explains how to connect both measurement tiers for evidence-based optimization decisions rather than extrapolating directly from a flattering nanosecond number.

> **Key message:** A microbenchmark can highlight a promising technical mechanism; it **does not prove** that overall application speed, tail latency, throughput, or operating cost will improve proportionally. Preserve the result contract, define measurement boundaries, and verify the optimized piece's share in the real pipeline.

## 1. What does a microbenchmark measure, and what does it miss?

A microbenchmark normally tries to **isolate a function or kernel** to compare implementations under identical data and conditions—for example, summing one million integers in an `Int32Array`, looking up a key in a `Map`, converting a block from AoS to SoA, or running an ECS position-update pass.

```text
Microbenchmark:

    Data already prepared in memory
                  |
                  v
            [Kernel A/B]   <-- timed region
                  |
                  v
            Numeric result

Real application:

  Request -> Auth -> Database/Cache -> Decode/Validate
          -> Convert layout -> Kernel -> Encode -> Network
          -> Client render

  Also: queue wait, GC, contention, retries, logging...
```

**Timing boundaries** define what a result means. If the clock starts after building `Float32Array` columns and stops before sending outputs, it excludes column creation, allocations, database queries, and request queue wait.

| Measurement tier | Question answered | Example units | Cannot directly infer |
|---|---|---|---|
| **Microbenchmark** | How fast is a small operation under given conditions? | ns/element, µs/call, operations/s | API p95, overall system speed. |
| **Component benchmark** | How fast is a complete module including related steps? | ms/batch, MiB/s, allocations/batch | Network/DB latency or client behavior. |
| **End-to-end benchmark** | How long does a business flow take from start to finish? | ms/request, jobs/min, records/s | End-user experience if real UI and network are excluded. |
| **Load/soak test** | How does the system behave under concurrent load and over time? | p95/p99, throughput, error rate, RSS | Cost of individual machine instructions without profiling. |
| **Real-user monitoring (RUM)** | What timings do real users observe? | Web vitals, interaction times, client latency | Isolated cause inside a server kernel. |

These tiers **complement rather than replace** one another. A microbenchmark pinpoints *why* a scan is slow; an end-to-end measurement confirms *whether that speedup matters where needed*.

## 2. Start from business goals and the work contract

Suppose a learning progress dashboard requires: given a selected course, return the count of records for that course, the count of completed records, and total seconds learned. Logical input is a set of progress rows; logical output is:

```ts
type Summary = Readonly<{
  matched: number;
  completed: number;
  totalSeconds: number;
}>;
```

**One business operation** must enforce the same filter conditions and process the same input record count. If an optimized variant skips invalid records, changes counting rules, swaps integers for floats losing precision, or omits output fields, faster timings cannot count as a valid optimization.

Performance goals should tie to concrete requirements, such as: “Aggregation API p95 latency during peak hours must stay within the team's budget with error rate below threshold.” A **nightly batch job** goal might instead prioritize records processed per second over single-record latency.

Keep two questions separate:

1. **Correctness:** do both implementations return identical results and preserve access checks, version consistency, and arithmetic rules?
2. **Performance:** given equal correctness, which option better satisfies latency, throughput, memory, CPU, operating cost, and real-world scalability?

A microbenchmark lacking a **result verification oracle** can reward an implementation that skips work. Always test correctness across diverse datasets before running speed tests when optimizing loops, SoA, or SIMD.

## 3. Costs outside the microbenchmark boundary

Break down a typical request into phases:

| Phase | Work | Why a faster kernel may not help |
|---|---|---|
| **Queue wait** | Request waits for an available worker/connection | Kernel runs only after waiting; high load can dictate latency. |
| **Auth and authorization** | Checking tokens, tenants, read permissions | Unrelated to array summation speed. |
| **Data fetch** | SQL, cache, internal network, disk | Often dominates total request time. |
| **Decode and validate** | JSON/binary decoding, schema validation | Object creation, parsing, and checks carry distinct overhead. |
| **Layout conversion** | AoS → SoA, building ECS chunks, or partitioning batches | May scan and allocate across the entire dataset again. |
| **Kernel** | Filtering, transforming, aggregating, or updating components | Typically the scope of a microbenchmark. |
| **Write/publish** | Transactions, index updates, event publication | Can incur locks, I/O, retries, and sync delays. |
| **Encode and send** | JSON/binary serialization, compression, network | Kernel speed does not speed up wire transmission. |
| **Client** | Download, parse, UI build, layout, paint | Users still wait even after fast server replies. |

In a **server end-to-end** measurement, scope might end when response bytes flush to the socket. In **real-user measurement**, scope stretches until the user sees the rendered report. Define start and end points explicitly: both may be called “end-to-end” yet **measure different spans**.

Boundary diagram:

```mermaid
flowchart LR
    A[Request arrives] --> B[Queue/Auth]
    B --> C[Fetch/Decode]
    C --> D[Layout conversion]
    D --> E[Processing kernel]
    E --> F[Encode/Commit]
    F --> G[Response/client]
    E -. Microbenchmark .-> E
```

Never add **per-phase p95s** to claim a total request p95. Quantiles do not add linearly like durations of **one individual request**; different requests can hit p95 in different phases.

## 4. A DOP scenario: fast SoA kernel, not necessarily fast API

Suppose an API's real input is `ProgressRow[]`, each row having `courseCode`, `completed`, and `secondsSpent`. The team considers SoA to scan three contiguous primitive columns.

Two implementations:

```text
Option A: API data arrives as AoS

  ProgressRow[] -> summarizeAoS(rows) -> JSON response

Option B: API data arrives as AoS

  ProgressRow[] -> toColumns(rows) -> summarizeSoA(cols) -> JSON response
                   ^                  ^
                   |                  |
             conversion cost       SoA kernel

Microbenchmark times only summarizeAoS and summarizeSoA,
with both representations built before the clock starts.
```

Even if `summarizeSoA` is faster when **columns already exist**, that does not prove **every request should convert AoS to SoA first**. Conversion burns CPU and allocations; if each request runs just one aggregation, conversion cost may exceed savings. Conversely, if those columns feed **dozens of kernels on the same batch** or data already lives in SoA, the conclusion can flip.

This shows why we must distinguish: “Which kernel is faster?” from “Which pipeline meets goals in the **real data architecture**?”

## 5. Node.js example: measuring both kernels and conversion-inclusive pipelines

The code below runs on **Node.js 20+** using only standard modules. It builds deterministic inputs, implements AoS/SoA aggregation, verifies outputs with `assert`, and measures four cases:

- AoS kernel on existing `rows`.
- SoA kernel on prebuilt `columns`.
- AoS pipeline: direct aggregation plus JSON serialization.
- SoA pipeline: **AoS → SoA conversion per pass**, aggregation, plus JSON serialization.

This is a **purely in-memory pipeline model**, **not a real API or database measurement**. It isolates the trade-off between kernel speed and layout conversion; networking, queries, auth, and concurrency are addressed later.

```js
// compare.mjs — Node.js 20+, no npm install needed.
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

const n = Number(process.argv[2] ?? 150_000);
if (!Number.isSafeInteger(n) || n < 1_000 || n > 2_000_000) {
  throw new Error("Usage: node compare.mjs <count 1000..2000000>");
}

function makeRows(count) {
  const result = new Array(count);
  for (let i = 0; i < count; i++) {
    result[i] = {
      courseCode: (i * 17) % 11,
      completed: i % 4 === 0,
      secondsSpent: (i * 13) % 600
    };
  }
  return result;
}

function toColumns(rows) {
  const courseCode = new Uint16Array(rows.length);
  const completed = new Uint8Array(rows.length);
  const secondsSpent = new Uint32Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    courseCode[i] = row.courseCode;
    completed[i] = row.completed ? 1 : 0;
    secondsSpent[i] = row.secondsSpent;
  }
  return { courseCode, completed, secondsSpent };
}

function summarizeAoS(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    if (row.courseCode !== 3) continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}

function summarizeSoA(cols) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;

  for (let i = 0; i < cols.courseCode.length; i++) {
    if (cols.courseCode[i] !== 3) continue;
    matched++;
    if (cols.completed[i] !== 0) completed++;
    totalSeconds += cols.secondsSpent[i];
  }
  return { matched, completed, totalSeconds };
}

function endpointAoS(rows) {
  return JSON.stringify({ schemaVersion: 1, summary: summarizeAoS(rows) });
}

function endpointSoA(rows) {
  const cols = toColumns(rows); // Intentionally timed inside pipeline.
  return JSON.stringify({ schemaVersion: 1, summary: summarizeSoA(cols) });
}

function nearestRank(sorted, fraction) {
  return sorted[Math.max(0, Math.ceil(fraction * sorted.length) - 1)];
}

function report(values) {
  const s = [...values].sort((a, b) => a - b);
  return {
    samples: s.length,
    medianMs: Number(nearestRank(s, 0.5).toFixed(3)),
    p95Ms: Number(nearestRank(s, 0.95).toFixed(3)),
    minMs: Number(s[0].toFixed(3)),
    maxMs: Number(s[s.length - 1].toFixed(3))
  };
}

const rows = makeRows(n);
const columns = toColumns(rows); // Prepared outside micro timing.

const expected = summarizeAoS(rows);
assert.deepStrictEqual(summarizeSoA(columns), expected);
assert.strictEqual(endpointSoA(rows), endpointAoS(rows));

const cases = [
  { name: "micro_AoS", run: () => summarizeAoS(rows) },
  { name: "micro_SoA", run: () => summarizeSoA(columns) },
  { name: "pipeline_AoS", run: () => endpointAoS(rows) },
  { name: "pipeline_SoA_with_conversion", run: () => endpointSoA(rows) }
];

// Symmetric warm-up; excluded from main results.
for (let i = 0; i < 12; i++) {
  for (const c of cases) c.run();
}

const samples = Object.fromEntries(cases.map(c => [c.name, []]));
let sink = 0;

for (let round = 0; round < 30; round++) {
  // Alternate order to partly mitigate run-order effects.
  const ordered = round % 2 === 0 ? cases : [...cases].reverse();
  for (const c of ordered) {
    const start = performance.now();
    const value = c.run();
    const elapsed = performance.now() - start;
    samples[c.name].push(elapsed);

    // Consume output to avoid empty benchmark; outside timed span.
    sink += typeof value === "string"
      ? value.length : value.totalSeconds + value.completed;
  }
}

const result = Object.fromEntries(
  cases.map(c => [c.name, report(samples[c.name])])
);
console.log(JSON.stringify({ n, expected, result, sink }, null, 2));
```

Run across multiple sizes and independent processes, recording the environment:

```text
node --version
node compare.mjs 1000
node compare.mjs 150000
node compare.mjs 1000000
```

Never hardcode millisecond claims or declare SoA the guaranteed winner. **Only actual execution** on defined hardware, runtime, and data yields measurements. Repeated passes inside **one process** are correlated; rigorous evaluations need multiple processes/forks, larger samples, profiling, allocation/GC tracking, and variance bounds. For very short kernels, timer overhead matters; batch multiple iterations per sample or use a dedicated harness.

### Fairness checks in the example

Both kernels filter `courseCode === 3`, count `completed`, and sum `secondsSpent`. Data is created once with small integers so sums remain within JavaScript safe integer bounds across the allowed range of n. Both pipelines emit the **exact same JSON string** under the same schema. Data stays immutable during measurement.

`toColumns()` converts data on **every SoA pipeline pass**, reflecting the real cost of “convert per request”. In the SoA microbenchmark, columns are built outside timing, answering a different valid question: **how fast is reading data already in SoA?** Never swap names or cross-compare them to judge the whole app.

## 6. Interpreting both tiers without conflating conclusions

Fill real measurements into a table with explicit **work boundaries**:

| Measurement | Timed region | Metrics to record | Meaning if improved |
|---|---|---|---|
| `micro_AoS` | Only `summarizeAoS(rows)` | Median, distribution, ms/op | Kernel cost on AoS objects. |
| `micro_SoA` | Only `summarizeSoA(columns)` | Median, distribution, ms/op | Kernel cost when data is already columnar. |
| `pipeline_AoS` | AoS aggregation + JSON encoding | ms/op | Simulated in-process AoS pipeline time. |
| `pipeline_SoA_with_conversion` | Column copy/conversion + aggregation + JSON | ms/op, allocations | Simulated SoA pipeline including preparation. |
| **Real API** | Auth, fetch, decode, process, encode, send | p50/p95/p99, throughput, errors | Server behavior against product goals. |

Possible outcomes:

- **SoA kernel faster, SoA pipeline slower:** conversion/allocation costs exceed kernel savings. Keep AoS, store data in SoA ahead of time, or increase compute reuse per conversion.
- **SoA kernel faster, SoA pipeline faster too:** beneficial in the simulated pipeline; next test the real API, peak memory, and load stability.
- **Small kernel gap:** may not justify maintaining a layout-conversion layer and two representations.
- **Kernel faster yet real API unchanged:** compute may be a tiny share, or I/O, queues, GC, or serialization overshadow it.
- **Good median yet worse p99:** inspect GC, allocations, locks, or overload spikes; never publish only a flattering median.

A microbenchmark is not “wrong” when prepared SoA beats AoS; **the mistake is generalizing beyond the measured scope**.

## 7. Amdahl's law: why 4× faster kernel is not 4× faster app

Suppose a kernel takes fraction `f` of total app time, and optimization speeds it up by factor `s`, leaving other stages unchanged. **Amdahl's** model gives overall speedup:

\[
S_{\text{total}} = \frac{1}{(1-f)+f/s}.
\]

In a **hypothetical calculation**, not benchmark data: if the kernel takes only **5%** of request time and runs **4×** faster:

\[
S_{\text{total}} = \frac{1}{0{,}95 + 0{,}05/4}
= \frac{1}{0{,}9625} \approx 1{,}039.
\]

Ideally the app speeds up only **~1.039×**, cutting request time by roughly **3.75%**. If the kernel took **50%** of time, improvement would be much larger: `1 / (0.5 + 0.5/4) = 1.6×`. Therefore **knowing the target piece's share of total time is essential before setting expectations**.

Amdahl assumes remaining stages stay fixed, no new overhead is added, and `f` is measured accurately. In practice, AoS→SoA conversion **adds conversion cost** and can alter GC, caches, or worker scaling, shifting real speedup. Amdahl is a **sanity-check tool for expectations**, not a substitute for measurement.

## 8. When does data preparation cost amortize?

Suppose converting AoS to SoA costs `C_convert`; afterward, each AoS kernel pass takes `T_A` and each SoA kernel pass takes `T_S`. If the same columns can be reused for **m processing passes** preserving correctness and lifetimes:

```text
Cost using AoS:                   m × T_A
Cost using SoA with conversion:   C_convert + m × T_S

SoA wins when:
    C_convert + m × T_S < m × T_A

When T_A > T_S:
    m > C_convert / (T_A - T_S)
```

This simplified model ignores reverse conversion, peak memory, GC, and inter-pass data mutations. It shows why **the exact same kernel** may pay off in an analytics engine scanning one snapshot repeatedly, yet fail in an API running one pass over newly received AoS data.

If data **already resides in SoA** (e.g., long-lived analytical columns), per-request `C_convert` nears zero. If data mutates continuously, maintaining an SoA copy can force every `UPDATE` to sync multiple columns or indexes. The trade-off balances **read cost, write cost, memory, and freshness**, not merely kernel timings.

### Batching and ECS also carry amortization costs

In ECS, grouping entities by archetype or chunk costs work when entities add/remove components. `MovementSystem` then scans `Position` and `Velocity` faster via locality; yet if entities constantly shift archetypes, structural-change costs can grow large. Similarly, big batches amortize function calls or I/O while raising **batch-accumulation wait** and **buffered memory**. Measurements must span that full lifecycle when evaluating real app performance.

## 9. Decomposing end-to-end latency: sum per request, never sum percentiles

For a single request, an approximate breakdown is:

\[
T_{\text{response}} = T_{\text{queue}} + T_{\text{auth}}
+ T_{\text{fetch}} + T_{\text{decode}} + T_{\text{convert}}
+ T_{\text{kernel}} + T_{\text{encode}} + T_{\text{send}}.
\]

Phases can overlap under streaming, parallel, or async execution; simple addition holds only when **phases run sequentially without double-counting**. In practice use **per-request distributed tracing**, inspecting parent/child spans and wait times rather than summing concurrent spans.

Suppose a request takes 200 ms with a 6 ms kernel. Even making the kernel instantaneous leaves an ideal floor of 194 ms if everything else stays constant. If p95 must drop from 200 to 120 ms, optimizing a 6 ms kernel alone cannot achieve the goal.

**Never sum span p95s** and claim that as request p95: the quantile of a sum does not equal the sum of quantiles. One request may stall on a DB query while another stalls on GC. To know end-to-end p95, measure **whole-request latency** across enough samples at target load.

## 10. Mean latency, p95/p99, and tail latency

Two algorithms with identical medians can differ sharply in **tail latency**. In services with GC, threads, locks, and I/O, a small fraction of requests can run far slower.

| Metric | Helpful for understanding | Limitation |
| --- | --- | --- |
| **Mean** | Total time divided by request count; fits some resource models | Pulled by extreme values; hides distribution shape. |
| **Median/p50** | Typical midpoint request | Misses slow-request user pain. |
| **p95** | Bound not exceeded by ~95% of samples per statistical convention | Needs enough samples and right load model. |
| **p99** | Reveals deeper slow tail | Highly sensitive to small samples, outliers, and collection method. |
| **Max** | Worst single observed sample | One outlier may reflect noise rather than recurring behavior. |

With only a few dozen benchmark runs, **p99 carries little meaning**. If the app has a p99 SLO, measure enough requests across meaningful load periods and record error/timeout rates. Dropping timed-out or rejected requests from stats produces artificially flattering latencies.

**Kernel p99 and API p99 are two different numbers.** A single-process hot-data kernel lacks queue wait, network timeouts, multi-tenant contention, and retries seen in real apps.

## 11. Throughput, concurrency, and saturation

Throughput can be measured as requests/s, batches/s, records/s, or bytes/s. Keep **equivalent work units** when comparing options. Raising batch size from 100 to 10,000 can drop batches/s while boosting records/s; watching only one unit leads to inverted conclusions.

A single-threaded microbenchmark shows operations/second for an isolated kernel. Multi-user app throughput depends on **workers, contention, connection pools, DB/network bandwidth, queues, and GC**.

In a stable system, **Little's law** relates:

\[
L = \lambda W,
\]

where `L` is average work in the system, `λ` is average completion throughput, and `W` is average time spent in the system. As an **illustrative example**, serving `500 requests/s` stably at `0.1 s` average time implies ~`50` in-flight requests on average. This does not predict p99 or bypass timeouts, backpressure, and overload; stability conditions and scope boundaries must hold.

Once offered load exceeds capacity, queues grow and latency spikes even if kernel compute time remains tiny. Application performance testing must **sweep across multiple load levels** to map stable regions, saturation points, and overload behavior.

## 12. Open-loop, closed-loop, and coordinated omission

Load benchmarks must specify how requests are issued:

- **Closed-loop:** a client sends the next request only after receiving the previous response. When the server slows, client send rate drops automatically; results miss fixed-rate user demand.
- **Open-loop:** requests fire on a scheduled arrival rate largely independent of prior completions. This exposes queueing under target load, provided the generator is strong enough and records failed, dropped, and timed-out requests.

**Coordinated omission** happens when the generator or harness pauses issuing/recording requests while the system stalls, making measured latencies **look cleaner than real experience**. For instance, a synchronous client waits 2 seconds for request 1 before sending request 2, omitting samples for requests that would have arrived during that 2-second stall under independent traffic.

Open-loop alone does not solve everything. Record **scheduled arrival time, actual send time, server entry time, and completion time** matching study scope; separate server service time, queue wait, and arrival-relative end-to-end latency. Also measure rejected requests and load-generator saturation.

## 13. JIT, warm-up, and benchmark optimizations

On the **JVM** or **JavaScript/V8**, the same function can be interpreted, compiled at multiple optimization tiers, and **deoptimized** when data-shape assumptions change. Initial calls do not necessarily reflect long-running **steady-state**.

Microbenchmark risks:

1. **Cold start and warm-up mixed:** later variants benefit from warm JIT while earlier ones run cold.
2. **Unconsumed results:** compiler/JIT eliminates unobserved computations.
3. **Constant folding or specialization:** overly uniform inputs simplify work compared to real workloads.
4. **Timer overhead:** for nanosecond operations, clock-read overhead becomes substantial.
5. **Garbage collection:** an allocating variant triggers GC at different points from a non-allocating one.
6. **CPU thermal/power:** turbo, clock throttling, and background tasks shift speed over time.
7. **Unrealistic hot caches:** repeating one tiny dataset misrepresents continuous streaming apps.

For Java, **JMH** standardizes warm-up, measurement, forks, and result consumption. For Node.js, use dedicated harnesses and profilers. **Whatever the tool, control data and boundaries**; a framework name never guarantees application relevance by itself.

### Cold start can also be a real metric

If a function runs inside a short-lived job that exits right after, startup and warm-up are real product costs. Never strip cold-start out merely to stabilize microbenchmarks. Report **two distinct questions**: steady-state kernel speed and full job/app duration including startup, when both matter.

## 14. GC, allocations, and peak memory can reverse conclusions

Switching to SoA or immutable snapshots can boost locality yet allocate large **temporary copies**. A loop-only microbenchmark misses those costs if buffers are allocated before timing starts.

Distinguish:

| Memory metric | Meaning | Watch out for |
|---|---|---|
| **Allocation/operation** | New bytes created per business task | Not equal to memory retained afterward. |
| **Allocation rate** | Bytes allocated per second | Can rise with throughput even if bytes/op drops. |
| **Live set** | Data still reachable by references | Long-held reader snapshots inflate the live set. |
| **Peak heap/RSS** | Peak memory during measurement | RSS includes non-heap regions; differs from `heapUsed`. |
| **GC CPU/pauses** | Collection cost and latency pauses | Can hurt tail latency; confirm with profiles. |

An option allocating fewer objects via linked nodes can still run slowly from **scattered memory accesses**. An option allocating fresh arrays per request may have good medians yet **degrade p99 via allocation/GC**. Measure both timing and resource costs, never treating allocation rate as the sole metric.

If pooling buffers to cut allocations, manage **ownership and lifetimes**: never reuse a buffer still held by a reader or async pipeline. Speed gains from pooling must never trade off into data races, stale reads, or silent overwrites.

## 15. Locality, SIMD, and memory bandwidth limits

SoA and AoSoA pack numeric data contiguously, cutting wasted field reads and enabling **SIMD**. Yet executing more math operations per instruction does not expand **DRAM bandwidth**. If a kernel is data-fetch bound, vectorization may yield only modest speedups.

A rough heuristic is **arithmetic intensity**: useful operations per byte read/written. Kernels doing little math over huge datasets behave differently from compute-heavy kernels over small cached data.

For instance, reading one `float32` array and writing one `float32` array incurs a **minimum payload** of 4 bytes read + 4 bytes written per element, excluding write-allocate, metadata, and caches. Across 10 million elements, logical payload is 80 million bytes—not exact DRAM bus traffic, since caches and hardware architectures alter real transfers.

If microbenchmarks loop over L2/L3-resident data while production streams snapshots larger than cache, speeds diverge sharply. To extrapolate realistically, test **sizes exceeding all cache levels**, real access patterns, read/write mixes, and multi-thread bandwidth contention.

## 16. ECS, batching, and consistency boundaries

In an **Entity Component System (ECS)**, `MovementSystem` can scan `Position`/`Velocity` efficiently inside an archetype chunk. Measuring that kernel helps evaluate traversal, yet the app also pays to:

- Spawn, destroy, and migrate entities across archetypes when components change.
- Update entity ID ↔ slot/chunk mappings, handle swap-and-pop, and track generations.
- Synchronize systems with read/write conflicts to keep tick snapshots consistent.
- Manage double-buffered render snapshots, lifetimes, and publication.
- Collect events, serialize, and perform I/O when interacting with external services.

A benchmark updating static arrays reports huge throughput, yet **per-tick world simulation time** bears all those extra costs. Measure at least two levels: **kernel time vs. entity count** and **full tick time** (queries, scheduling, structural changes, sync). For rendering engines, track frame latency and missed-deadline rate rather than one system's CPU-ms.

In batching, aggregation gets faster with larger batches via amortized overhead, yet items wait longer to accumulate. **Latency from record arrival to result publication** often governs business needs. Near-real-time dashboards may prefer smaller batches even at lower records/s.

**Invariants and correctness remain guardrails:** if batch/SIMD optimization skips tail lanes, mis-assigns moved entities, or reads mismatched snapshot versions, fast numbers do not count as success.

## 17. Profiling and tracing connect microbenchmarks to applications

To verify whether a faster kernel creates real value, **measure the kernel's cost share in the application** using observability data:

1. Use **tracing** to measure request time across auth, DB, queues, decode, transform, encode, and network.
2. Use a **CPU profiler** to identify hot functions, workload shares, and contention.
3. Use an **allocation/GC profiler** to examine allocation sites, pauses, and live sets.
4. Inspect **database query plans and metrics** when queries/indexes dominate.
5. Check **hardware counters** (when available) to study cache misses, branch misses, bandwidth, or vectorization relative to work done.

Never deduce a single cause from one isolated number. Low CPU utilization can mean I/O waiting, not “fast code”. High cache misses can stem from random index lookups rather than AoS. Longer GC pauses can come from long-lived snapshots rather than `new` call counts.

A sound cycle is: **profile the app → identify worthwhile targets → microbenchmark mechanisms → component benchmark → load/end-to-end test → decide**. If the optimized piece is only 1–2% of request latency, tackle larger bottlenecks before investing in complex designs.

## 18. Designing reproducible experiments and making decisions

Before running, record a **falsifiable hypothesis** and acceptance criteria. For example: “For workloads scanning the same snapshot at least 20 times, maintaining SoA reduces total batch time by at least X% without increasing peak memory past Y%, while matching reference outputs.” Pick X and Y from real goals—**never tune thresholds after seeing results**.

An experiment record should capture:

| Category | What to record |
|---|---|
| **Versions** | Commit, build, Node/JDK/compiler runtime, JIT/GC flags, optimization levels. |
| **Hardware** | CPU, cores, RAM, OS, container limits, power/clock settings if relevant. |
| **Inputs** | N, schema, distribution, selectivity, batch size, seed/generator, canonical data. |
| **Scope** | Kernel, conversion, serialization, I/O, queueing, client render—what is in/out. |
| **Correctness** | Expected output, allowed tolerance, missing data, IDs, version consistency. |
| **Execution** | Warm-up, sample counts, processes/forks, A/B order, concurrency, background load. |
| **Metrics** | Median, p95/p99 (if sufficient samples), throughput, errors, CPU, GC, allocation, peak memory. |
| **Conclusion** | Comparison vs. baseline, variance, verified mechanisms, inference boundaries. |

Change **one primary factor per experiment**. Switching from `float64` to `float32`, AoS to SoA, enabling SIMD, and raising batch size all at once prevents attributing gains or isolating newly introduced arithmetic discrepancies. You can test the combined pipeline afterward, using component tests to understand mechanisms and risks.

### A/B, ABBA, and cross-run variance

Alternating A/B or ABBA order mitigates order and cache bias; independent processes expose variance across warm-ups, GC, and runtime states. However, sequential timings can still be **non-independent**; never treat thousands of iterations in one process as thousands of independent statistical samples to claim high confidence. If differences sit inside noise, gather stronger evidence rather than declaring victory.

## 19. Common pitfalls when interpreting benchmarks

| Hasty conclusion | Problem | Sounder interpretation & action |
|---|---|---|
| “SoA kernel is 3× faster, so the API is 3× faster.” | Ignores conversion, I/O, GC, and kernel share. | Measure kernel share in the API and full-pipeline speed. |
| “Fewer machine instructions is always faster.” | Caches, branches, bandwidth, and scheduling also matter. | Profile and benchmark across sizes and loads. |
| “Good mean time means good user experience.” | p95/p99, timeouts, and errors may be terrible. | Measure quantile latencies and error rates under real load. |
| “Zero GC in microbenchmark means zero GC in app.” | Test may exclude allocations and conversion. | Measure allocations, live set, and GC end-to-end. |
| “Single-thread benchmark proves 32-thread scaling.” | Contention, RAM/DB saturation, queues intervene. | Load test across concurrency levels. |
| “Second variant ran faster due to better code.” | JIT/cache/CPU warm-up or run order. | Symmetric warm-up, alternating order, multiple processes. |
| “DB p95 + code p95 = API p95.” | Percentiles do not add linearly. | Measure whole-request time directly with tracing. |
| “Lower ns/element is enough.” | Users care about requests/jobs, not kernels alone. | Tie back to product goals and SLOs. |
| “Batch 10,000 beats batch 100 because records/s is higher.” | Can raise wait latency and peak memory. | Measure queue wait, time-to-publish, and error rate. |
| “Result checks can be skipped while benchmarking.” | Fast code may drop elements or mis-map entities. | Verify against oracles/golden fixtures before timing. |
| “One synthetic benchmark run is enough.” | Real workloads have different skew, caches, and contention. | Test multiple distributions and representative environments. |

## 20. Checklist connecting micro results to real performance

1. **Is the goal clear?** Do users need lower p95, faster batch completion, or lower server cost?
2. **What is the microbenchmark's scope?** Was data prebuilt; does it include conversion/GC/allocation/validation?
3. **Do both variants do the exact same work?** Same inputs, results, precision, permissions, and semantics?
4. **What share of total time does the optimized part take?** Backed by profiles/tracing or reliable estimates?
5. **What overhead is added?** Layout conversion, copying, indexes, serialization, synchronization, batch wait?
6. **Is the workload representative?** Record counts, distributions, cold/warm caches, read/write ratio, concurrency?
7. **Is the runtime controlled?** Warm-up, JIT, GC, CPU, timers, consumed results, and run order?
8. **Were peak memory and allocations measured?** Are old snapshots or SoA buffers retained unexpectedly long?
9. **Were tail latency and errors measured?** p95/p99, timeouts, rejected requests, and coordinated omission?
10. **Were the right end-to-end boundaries measured?** Server request, full job, or actual user-perceived time?
11. **Were multiple load levels tested?** Where does the app saturate, and how do queues/backpressure behave?
12. **Are results reproducible?** Commits, environment, seeds, sample counts, and raw data archived?
13. **Do gains justify maintenance costs?** Must the team maintain two layouts, extra sync, code, and tests?

## 21. Practice exercises

A team is building a progress dashboard from AoS records stored in a database. An engineer tests scanning `Float32Array` columns in SoA and observes a **hypothetical** 4× microbenchmark speedup over scanning objects, yet the API currently has p95 = 250 ms and aggregation takes only ~5% of latency per tracing.

1. **Separate two questions:** what did the microbenchmark measure, and what remains unanswered about API p95? Which measurement scopes should be added?
2. **Apply Amdahl's law:** if aggregation takes 5% and speeds up 4× while everything else stays constant, what is maximum ideal speedup? Roughly what percentage does API time drop?
3. **Build a fair test:** use `compare.mjs` to time both micro kernels and column-building pipelines. Why must you never compare `micro_SoA` against `pipeline_AoS` to conclude SoA is better for the whole app?
4. **Amortization cost:** if conversion costs 20 ms, AoS kernel costs 8 ms, and SoA kernel costs 2 ms per pass (all **hypothetical numbers**), how many passes over the same columns are needed before SoA costs less?
5. **Choose metrics:** the API needs p95 below a target threshold; propose a primary metric, guardrails for p99/timeouts/memory, and micro-level explanatory metrics.
6. **Design workloads:** test 1,000, 100,000, and 1,000,000 rows; explain why warm caches, key skew, and match ratios can alter results.
7. **Scalability:** single-worker benchmarks look good, yet a 32-client load test spikes p99. Propose how to measure queue wait, CPU, GC, DB pools, bandwidth, and dropped requests.
8. **ECS/SoA:** if an ECS measures a very fast `Position` update loop, what other costs across a full tick (queries, scheduling, structural changes, snapshots/render) must still be counted?
9. **Numeric correctness:** explain why AoS using JavaScript `number` and SoA using `Float32Array` may not give bit-for-bit identical results; is strict equality appropriate for every contract?
10. **Make a decision:** based on hypotheses, profiles, and two-tier benchmarks, state when to keep AoS, when to maintain persistent SoA, and when to prioritize DB optimization or queue reduction first.

**Key takeaway:** **Microbenchmarks measure a narrow mechanism; real application performance reflects the entire data path, load level, and end-user output.** In DOP, processing over SoA, AoSoA, ECS, batches, or SIMD can speed up kernels while incurring or amortizing layout conversion, allocation, synchronization, and I/O costs. Preserve correctness contracts, state measurement boundaries clearly, use profiling and Amdahl's law to size bottlenecks, and verify p95/p99 and throughput under real load before deciding whether an optimization belongs in the system.
