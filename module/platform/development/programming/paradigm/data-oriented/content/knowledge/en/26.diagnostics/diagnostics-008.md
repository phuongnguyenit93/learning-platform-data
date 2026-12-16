# Distinguishing Algorithmic Bottlenecks from Data-Layout Bottlenecks

## Lesson Objectives

When a data-processing program runs slowly, two common explanations are "the algorithm does too much work" and "the data is scattered so the CPU stalls waiting on memory." Both causes can occur together, yet they demand **different fixes**:

- If the program scans one million records for **each** of thousands of queries, cutting scan count with an index or pre-aggregation can matter far more than any cache optimization.
- If the algorithm is already near-linear, yet each loop iteration touches only a few fields inside huge objects, organizing data as **Structure of Arrays (SoA)** or splitting *hot/cold* fields can improve locality.
- If the program rebuilds a fresh projection on every read, even when the kernel over that projection flies, **construction/copying and allocation overhead** can make the overall pipeline slower than before.
- If data is shared and mutated mid-processing, speeding up with reusable buffers that corrupt snapshots/versions is a correctness failure.

In the **Diagnostics** chapter of **Data Oriented Programming (DOP)**, we do not pick solutions by reputation ("maps are fast," "SoA is cache-friendly," or "SIMD is always good"). We start from **data contracts, actual required work, measurements, and falsifiable hypotheses**. This lesson constructs a **two-dimensional independent experiment**: vary the algorithm while holding layout fixed, then vary layout while holding the algorithm fixed, showing how to pinpoint the true source of slowness.

After this lesson, you can:

1. Distinguish limits caused by **algorithmic complexity / work volume** from limits caused by **data layout and memory hierarchy**.
2. Read signals across `N`, `Q`, access counts, bytes, selectivity, cache misses, CPU cycles, allocations, and GC.
3. Build a **sound baseline** with an independent result oracle, representative workload, and reproducible conditions.
4. Design a **2×2 matrix: scan/index × AoS/SoA**, avoiding simultaneous changes to algorithm and layout that misattribute causes.
5. Write a TypeScript/Node example with **typed columns, keyed indices, correctness verification, and per-phase timing**.
6. Separate **query latency**, **preparation time**, **throughput**, **peak RAM**, **p95/p99**, and *end-to-end* cost.
7. Use CPU profilers, allocation profilers, cache/TLB counters, and size-sweep experiments to test hypotheses.
8. Know when indices, precomputation, batching, SoA, ECS chunks, or SIMD fit and when they do not.
9. Spot pitfalls: unequal-work benchmarks, artificially hot caches, JIT, branches, stale indices, overflow, and aliasing.
10. Make evidence-based decisions with breakeven conditions and post-change verification plans.

> **Scope:** TypeScript code is self-contained and illustrative, targeting Node.js using `performance` from `node:perf_hooks` and standard typed arrays. Timing tables in the lesson are **measurement design templates**, not executed experimental results. Byte figures represent theoretical payloads; real JavaScript object layouts and cache behavior depend on runtime and hardware. Deep academic QA falls outside technical benchmark execution here.

## 1. Two Different Bottlenecks That Can Look Alike

Suppose a system tracks millions of temperature samples. An API asks: "What is the sum of **valid** temperatures for sensor 101?" Initially every request scanned all records. Later, traffic grew, query volume climbed, and response times breached targets.

At least two hypotheses arise:

**Hypothesis A — Algorithm.** Each query scans `N` samples and there are `Q` queries, yielding roughly `N × Q` checks. Building a per-sensor sum table once can shift complexity toward `O(N + Q)` when queries read the same snapshot.

**Hypothesis B — Data layout.** Each record stores ID, measurement, validity flag, labels, and rarely used fields. Loops traverse objects and heap references. Projecting `sensorId`, `valueC`, and `valid` into contiguous numeric arrays shrinks hot data and indirection, though still scanning `N × Q` unless the algorithm changes.

Both changes can help together, yet **their gains differ dramatically by workload**. Specifically, once an index drops query cost near `O(1)` average, speeding up array scans via SoA helps little on a **query phase that no longer scans arrays**; any layout benefit shifts to the **index-building phase**.

| Symptom | Hypothesis to check first | What to inspect |
|---|---|---|
| Runtime grows nearly linearly with **Q** at fixed `N` | Re-scanning the same data per query | `N × Q` checks and per-phase timings |
| Runtime grows super-linearly with **N** | Algorithmic complexity, sorting, nested loops, rehashing | Operation counts; vary `N` keeping distribution fixed |
| Same `O(N)` yet high bytes read / CPU stalls | Locality, bandwidth, cache, TLB | Size sweep, SoA control, profiler/counters |
| Low CPU yet slow requests | Waiting on DB, network, locks, queues | End-to-end traces, I/O, contention |
| Heavy GC/allocations inside hot loops | Allocation/ownership design | Allocation profiler, live heap, buffer lifecycle |
| Fast queries yet very slow first request | Expensive index/projection construction | Separate prep/query, compute breakeven |
| Optimization wins only on small data | Fixed overhead or cache residency | Sweep multiple sizes and distributions |
| Unusually fast yet wrong outputs | Skipped work or logic bug | Independent oracle and invariant checks |

**Growth rate alone does not prove the cause.** An `O(N)` algorithm can still crawl due to cache/TLB misses; conversely, an `O(N log N)` algorithm can beat it at small `N` if constant factors are low. Use tables to form hypotheses, not for automatic diagnosis.

## 2. Defining the Contract and Exact Work Scope

We have a logical record:

~~~ts
type Reading = Readonly<{
  sensorId: number;       // positive uint32 integer
  valueC: number;         // measured value, must be finite
  valid: boolean;
  label: string;          // cold metadata, unused in sum
  debugNote: string;      // cold metadata, unused in sum
}>;
~~~

A query `sensorId = k` returns:

\[
\operatorname{sumValid}(k)
=
\sum_{\substack{r \in \text{readings}\\
r.sensorId=k\ \land\ r.valid}}
r.valueC.
\]

Semantic rules:

- If no valid sample exists for that sensor, the result is **0**.
- `valid = false` means the sample does not contribute to the sum; it does not mean `valueC` is unstored.
- `valueC` must be finite; a single `NaN` silently entering the sum turns the entire result into `NaN`.
- `sensorId` is an integer in `1…2³²−1`. Never coerce string IDs implicitly.
- Every query in a comparison must read the **same snapshot** of data.
- When data updates over time, indices must be **invalidated or updated by revision**, never serving stale totals as current.
- In the benchmark example, generated data uses **small integers** so sums remain exact within safe-integer bounds and paths can be compared strictly.

Defining the contract **before optimizing** is a DOP principle. Dropping `valid = false` rows during ingestion may be valid **for this sum**, yet invalid if another API inspects rejected samples. Always state **which purpose a derived representation serves**.

### Two independent parameters: N and Q

Let:

- `N`: number of readings in the snapshot.
- `Q`: number of queries answered against that snapshot.
- `S`: distinct sensors; at most `N`.
- `p`: fraction of valid readings.
- `W`: hot bytes touched per scan depending on layout and access pattern.
- `K`: number of times a snapshot/projection is reused before the source changes.

If a design answers `Q` queries and the source immediately changes, index/SoA amortization differs completely from a static snapshot queried millions of times over hours.

## 3. Classifying Costs: More Than One Word "Fast"

A request may flow through:

~~~mermaid
flowchart LR
    A["Read/decode data"] --> B["Validate + normalize"]
    B --> C["AoS / object snapshot"]
    C --> D["Optional: SoA projection"]
    C --> E["Optional: build index"]
    D --> E
    E --> F["Queries / batch"]
    F --> G["Result / serialization"]
~~~

Phases to separate:

| Cost | Example | Why measure it |
|---|---|---|
| `T_decode` | Parse JSON/binary, ORM mapping | Often exceeds compute loop cost |
| `T_validate` | Check types, IDs, finite numbers | Cannot be omitted for speed while claiming equivalence |
| `T_project` | Build three typed columns from `Reading[]` | Requires a source pass and buffer allocations |
| `T_buildIndex` | Scan N readings, accumulate into `Map` | Upfront cost paid for fast lookups |
| `T_query` | Scan by key or `Map.get` | Depends on N, Q, distribution, and caches |
| `T_serialize` | Format results, build JSON | Can incur heavy allocations |
| `T_wait` | I/O, locks, queues, contention | CPU profilers may miss it |

In real systems, note what sits on **user-facing latency** vs. what runs ahead of arrival. An index built offline leaves the request path yet still consumes CPU, RAM, sync, and introduces update lag.

## 4. Baseline: Scanning the Record Array (Logical AoS)

No typed arrays yet. Reference loop:

~~~ts
function scanAoS(
  readings: readonly Reading[],
  sensorId: number
): number {
  let sum = 0;

  for (const r of readings) {
    if (r.valid && r.sensorId === sensorId) {
      sum += r.valueC;
    }
  }
  return sum;
}
~~~

One query scans **N** elements, so Q queries perform roughly **NQ record checks**, giving `O(NQ)` complexity in standard RAM models.

At the CPU level, each step also pays for:

- Indexing an array slot and dereferencing an object reference (layout runtime-dependent).
- Reading `valid`, `sensorId`, and sometimes `valueC`.
- Branching/filtering and addition.
- Cache lines, TLB, prefetching, and branch prediction.
- Object indirection and runtime metadata.

Switching to SoA **may** cut those per-element costs without changing **how many elements are checked**. When `NQ` is huge, constant-factor gains alone may not suffice.

### Small example with a hand-verified oracle

~~~ts
const tiny: readonly Reading[] = [
  { sensorId: 1, valueC: 20, valid: true,  label: "A", debugNote: "" },
  { sensorId: 1, valueC: 99, valid: false, label: "B", debugNote: "error" },
  { sensorId: 2, valueC: -5, valid: true,  label: "C", debugNote: "" },
  { sensorId: 1, valueC: 15, valid: true,  label: "D", debugNote: "" },
];

console.log(scanAoS(tiny, 1));   // 35
console.log(scanAoS(tiny, 2));   // -5
console.log(scanAoS(tiny, 999)); // 0
~~~

On these records, you need no profiler to know the answers are **[35, −5, 0]**. Every optimized variant in this lesson must return those exact three values.

## 5. Changing the Algorithm While Keeping Layout: Building a Sum Index

When many queries hit the same snapshot, scan readings once and accumulate totals keyed by `sensorId`.

~~~ts
function buildIndexAoS(
  readings: readonly Reading[]
): ReadonlyMap<number, number> {
  const sums = new Map<number, number>();

  for (const r of readings) {
    if (!r.valid) continue;
    sums.set(r.sensorId, (sums.get(r.sensorId) ?? 0) + r.valueC);
  }
  return sums;
}

function fromIndex(
  sums: ReadonlyMap<number, number>,
  sensorId: number
): number {
  return sums.get(sensorId) ?? 0;
}

const tinyIndex = buildIndexAoS(tiny);
console.log(fromIndex(tinyIndex, 1));   // 35
console.log(fromIndex(tinyIndex, 2));   // -5
console.log(fromIndex(tinyIndex, 999)); // 0
~~~

Analysis:

- **Build:** one pass over `N` readings → roughly `O(N)` average, paying hashing and Map updates.
- **Query:** `Map.get` expects near-`O(1)` average in standard implementations; `Q` queries → roughly `O(Q)` average.
- **Total:** `O(N + Q)` when not rebuilt per query; extra memory scales with distinct key count `S`.
- **Operational cost:** index must match the **snapshot revision** of the source; adding readings or changing `valid`/`valueC` makes stale totals wrong if unrefreshed.

This is not merely "turning a loop into a map." You **pre-aggregated answers for one query shape**. Queries needing individual samples or time-range filters cannot use `Map<sensorId, sum>`. An index serves a specific query contract rather than replacing raw data.

### When does the new algorithm fail to pay off?

- Only **`Q = 1`** and `N` is small; Map construction overhead exceeds a single scan.
- Data mutates after every query, forcing constant index rebuilds.
- `S` is huge, blowing RAM or straining GC.
- Queries need other dimensions (time ranges, labels, order, sliding windows) requiring a different index.
- Precision or summation order shifts violate numeric contracts.

Never decide from Big-O alone. The breakeven point depends on **constant factors**, `N`, `Q`, distribution, runtime environment, and maintenance cost.

## 6. Changing Layout While Keeping the Algorithm: SoA Projection Still Scanning

Project the hot fields of each reading into three columns:

~~~ts
type HotColumns = Readonly<{
  sensorIds: Uint32Array;
  valuesC: Float64Array;
  valid: Uint8Array;
}>;

function toHotColumns(rows: readonly Reading[]): HotColumns {
  const n = rows.length;
  const sensorIds = new Uint32Array(n);
  const valuesC = new Float64Array(n);
  const valid = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const r = rows[i]!;

    if (!Number.isSafeInteger(r.sensorId) ||
        r.sensorId < 1 || r.sensorId > 0xffff_ffff) {
      throw new Error("sensorId outside positive uint32 range");
    }
    if (!Number.isFinite(r.valueC) ||
        typeof r.valid !== "boolean") {
      throw new Error("Invalid reading");
    }

    sensorIds[i] = r.sensorId;
    valuesC[i] = r.valueC;
    valid[i] = r.valid ? 1 : 0;
  }

  return { sensorIds, valuesC, valid };
}

function scanSoA(cols: HotColumns, targetId: number): number {
  const { sensorIds, valuesC, valid } = cols;

  if (sensorIds.length !== valuesC.length ||
      sensorIds.length !== valid.length) {
    throw new Error("Column length mismatch");
  }

  let sum = 0;
  for (let i = 0; i < sensorIds.length; i++) {
    if (valid[i] === 1 && sensorIds[i] === targetId) {
      sum += valuesC[i]!;
    }
  }
  return sum;
}

const tinyColumns = toHotColumns(tiny);
console.log(scanSoA(tinyColumns, 1)); // 35
~~~

**`NQ` is still `NQ`.** Every query still checks all `N` slots. What changed is how `sensorId, valueC, valid` are stored and that `label`/`debugNote` are untouched.

Three-column payload, excluding wrapper/backing-store overhead:

\[
W_{\text{SoA,hot}} = N(4+8+1)=13N\ \text{bytes}.
\]

At `N = 1,000,000`, payload is **13,000,000 bytes ≈ 12.40 MiB**. Never compare that directly against a "guessed" AoS size: object layouts, hidden classes, pointer compression, alignment, and GC depend on the JavaScript engine. Also, `valid[i]`, `sensorIds[i]`, and `valuesC[i]` live in **three separate buffers**, so one cache line does not hold all three fields of the same reading.

### Implications of projection

- Columns at the same **index `i`** must represent the **same reading**.
- Sorting `sensorIds` without permuting `valuesC`/`valid` identically silently corrupts outputs even while running fast.
- `Readonly<HotColumns>` does not prevent mutating `TypedArray` elements; enforce **ownership, snapshots, or synchronization**.
- `toHotColumns` allocates and copies, a **real cost** that must not be excluded from end-to-end timings when data is used once.
- Because `valueC` here is `number`, `Float64Array` preserves binary64 precision; casting `BigInt` into floats can lose precision.

## 7. Combining Both Dimensions: Indexing Over SoA

We can build the same index from columnar data:

~~~ts
function buildIndexSoA(cols: HotColumns): ReadonlyMap<number, number> {
  const { sensorIds, valuesC, valid } = cols;

  if (sensorIds.length !== valuesC.length ||
      sensorIds.length !== valid.length) {
    throw new Error("Column length mismatch");
  }

  const sums = new Map<number, number>();

  for (let i = 0; i < sensorIds.length; i++) {
    if (valid[i] !== 1) continue;
    const id = sensorIds[i]!;
    sums.set(id, (sums.get(id) ?? 0) + valuesC[i]!);
  }
  return sums;
}

const tinySoAIndex = buildIndexSoA(tinyColumns);
console.log(fromIndex(tinySoAIndex, 1)); // 35
~~~

Now we have **four variants**, all returning identical answers:

| | **Scan algorithm** | **Index algorithm** |
|---|---|---|
| **AoS** | Scan `Reading[]` per query | Build `Map` from `Reading[]`, look up |
| **SoA** | Project columns, scan typed arrays per query | Project columns, build `Map` from columns, look up |

This matrix beats comparing "old object loop" against "new columnar index," because the latter **changes two causes simultaneously**.

Predictions to test:

1. Keep AoS, switch scan→index: when `Q` is large and data is reused, total checks plummet.
2. Keep scan, switch AoS→SoA: complexity is unchanged; **constant-factor/locality** speedup may appear, yet must pay back `T_project`.
3. Keep index, switch AoS→SoA: queries are mostly `Map.get` in both; any layout gain sits mainly in **index building**, not queries.
4. When `Q` is small or snapshots are short-lived, **AoS scan** may win on both simplicity and overall system performance.

## 8. Theoretical Analysis Before Measuring

Let:

- `c_A`: average cost to check one reading in AoS.
- `c_S`: average cost to check one element in SoA.
- `p_S`: average cost to project one reading to SoA.
- `b_A, b_S`: average cost to update the index per reading in each layout.
- `h`: cost of one index lookup.
- `N`: reading count, `Q`: query count on one snapshot.

An **illustrative cost model**, not exact timing equations:

\[
\begin{aligned}
T_{\text{scan,AoS}} &\approx QNc_A,\\
T_{\text{scan,SoA}} &\approx Np_S+QNc_S,\\
T_{\text{index,AoS}} &\approx Nb_A+Qh,\\
T_{\text{index,SoA}} &\approx Np_S+Nb_S+Qh.
\end{aligned}
\]

Assuming `c_A > c_S` and other terms fixed, SoA scan breaks even only when:

\[
Q > \frac{p_S}{c_A-c_S}.
\]

The ratio makes sense only when measured on the **same workload and environment**. If `c_A \le c_S`, no positive `Q` makes SoA faster under this model, though layout might still help another workload.

For AoS index:

\[
QNc_A > Nb_A+Qh
\quad\Rightarrow\quad
Q > \frac{Nb_A}{Nc_A-h},
\]

when `Nc_A > h`. This is an **approximate** breakeven threshold; Map allocations, GC, caches, `N`-dependent effects, and non-constant costs shift the crossover.

### Big-O and bytes do not replace each other

| Variant | Approximate time | Derived memory | Work when source mutates |
|---|---|---|---|
| AoS scan | `O(NQ)` | Near `O(1)` for sum | No index to rebuild |
| SoA scan | `O(N+NQ)` | `O(N)` for typed columns | Must refresh or rebuild projection |
| AoS index | `O(N+Q)` average | `O(S)` for Map | Update/rebuild per revision |
| SoA index | `O(N+N+Q)` average | `O(N+S)` | Refresh columns and index |

Query count **`Q`**, mutation frequency, and access patterns govern the design. If `Q = 1`, AoS scan is already `O(N)` like index construction; building a Map can merely add constant overhead. If `Q = 10,000` on a static snapshot, an index has a decisive structural advantage.

## 9. Rules for Inferring from N and Q

Run two separate sweeps:

- **Hold `N` fixed, increase `Q`** from 1 → 8 → 128 → 2,048. If scan grows roughly with `Q` while index prep stays flat and query grows slowly, that is strong evidence of **repeated algorithmic work**.
- **Hold `Q` fixed, increase `N`** from thousands to hundreds of thousands. If per-reading scan/build time shifts with working-set size, **layout/cache/TLB** effects may be present, though runtime, GC, Map resizing, and data distribution must also be checked.

Increasing `N` **and** `Q` together creates quadratic growth even if CPU caches behave identically. Never plot a single "data size" curve without controlling `Q` and blame caches.

### Separate element count, bytes, and distribution

Keep these parameters explicit:

| Parameter | Example test levels | Reason |
|---|---|---|
| `N` | 4,096; 32,768; 131,072 | Size sweep |
| `Q` | 8; 128 | Separate repeated scans from index prep |
| `S` (sensors) | 16; 256; ~N | Map size and selectivity |
| `p` (valid ratio) | 10%, 75%, 99% | Branch behavior, addition count |
| Ordering | Grouped by sensor; interleaved; random | Locality and branches |
| Cold metadata | Short; long; present/absent | Object footprint/GC |
| `K` (snapshot reuse) | 1; 10; 100 query batches | Amortizing prep |
| Runtime | Same Node version and flags | Avoid JIT/GC discrepancies |

**Keep input semantics equivalent** when comparing AoS and SoA. If SoA drops invalid readings during projection while AoS scans them, the difference includes **shrinking `N`**, not just layout; report that explicitly as a **separate optimization**.

## 10. Verify Correctness Before Measuring Speed

Never benchmark two implementations that return **different answers**.

Domain validation helper in the example:

~~~ts
function checkReadings(readings: readonly Reading[]): void {
  for (const r of readings) {
    if (!Number.isSafeInteger(r.sensorId) ||
        r.sensorId <= 0 || r.sensorId > 0xffff_ffff) {
      throw new Error("sensorId out of range");
    }
    if (!Number.isFinite(r.valueC) ||
        typeof r.valid !== "boolean") {
      throw new Error("valueC/valid out of range");
    }
  }
}

function assertSame(
  expected: readonly number[],
  actual: readonly number[],
  name: string
): void {
  if (expected.length !== actual.length) {
    throw new Error(name + ": query count mismatch");
  }
  for (let i = 0; i < expected.length; i++) {
    if (!Object.is(expected[i], actual[i])) {
      throw new Error(name + ": mismatch at query " + i);
    }
  }
}
~~~

**Limitation of `Object.is`:** it distinguishes `-0` and `0` whereas `===` does not; generated benchmark inputs here are **small integers** with safe-integer sums, so rounding order never changes results. On arbitrary real floating-point data, specify tolerances and stable summation rules (`Kahan`, fixed order, units) rather than demanding bit-identical results. Comparison rules must belong to the **semantic contract**, never relaxed casually to let a buggy optimization PASS.

### Key invariant test

~~~ts
const expected = [35, -5, 0];
const queryIds = [1, 2, 999];

assertSame(expected, queryIds.map(id => scanAoS(tiny, id)), "AoS scan");
assertSame(expected, queryIds.map(id => scanSoA(tinyColumns, id)), "SoA scan");
assertSame(expected, queryIds.map(id => fromIndex(tinyIndex, id)), "AoS index");
assertSame(expected, queryIds.map(id => fromIndex(tinySoAIndex, id)), "SoA index");
~~~

Beyond numeric sums, verify that the **source snapshot stays unmodified**, columns share lengths/indices, indices match the active revision, no query is skipped, and missing sensors return 0.

## 11. Ask the Right Question Before Launching a Profiler

Profilers are invaluable, yet do not replace access tables and work counting.

~~~mermaid
flowchart TD
    A["Slow request"] --> B{"Is CPU busy or waiting?"}
    B -->|"High CPU"| C["CPU flame graph + operation count"]
    B -->|"Waiting"| D["Trace I/O, queues, locks, DB, network"]
    C --> E{"Repeated loops scaling with Q?"}
    E -->|"Yes"| F["Try index/precompute; keep AoS"]
    E -->|"Unclear"| G["Size sweep + layout/branch/GC"]
    G --> H{"Locality/bytes bottleneck?"}
    H -->|"Evidence supports"| I["Try SoA/hot-cold; keep algorithm"]
    H -->|"No"| J["Check JIT/alloc/contention and other hypotheses"]
    F --> K["Verify correctness + end-to-end"]
    I --> K
    D --> K
~~~

A **CPU flame graph** shows CPU time samples by call stack, revealing what burns CPU. Yet it does not tell whether a load missed cache or whether a loop has poor algorithmic complexity. Combine **call/query counts**, **loop trip counts**, **allocations**, and **memory counters**.

Next we build a runnable Node mini-lab implementing all four variants over identical inputs/outputs, interpreting per-phase timings rather than shouting a single "X× faster" number.

## 12. Runnable Mini-Lab: Four Variants, One Computation

Sections 4–7 presented TypeScript domain types and functions. So learners can run an experiment **without a TypeScript build step**, below is a self-contained **ESM JavaScript** file `diagnose.mjs` for modern Node.js implementing the four variants under a single contract.

Design highlights:

- `N` and `Q` vary independently across a size matrix.
- Each reading includes `label`/`debugNote` metadata, while queries read only the three hot fields.
- Generated values are **small integers**; sums stay well within JavaScript's safe-integer range.
- Query sets include both present and absent IDs.
- **Projection**, **index build**, and **query execution** are timed separately.
- All four variants are checked against reference results **per query**, not via a collapsible total checksum.
- An initial warm-up round is excluded; medians of subsequent trials are reported.
- No specific ranking is claimed upfront; **no benchmark was run inside this lesson**.

### Complete code: `diagnose.mjs`

~~~js
import { performance } from "node:perf_hooks";

const SIZES = [4096, 32768, 131072];
const QUERY_COUNTS = [8, 128];
const SENSOR_COUNT = 256;
const TRIALS = 5;

function generateReadings(n) {
  return Array.from({ length: n }, (_, i) => ({
    sensorId: (i % SENSOR_COUNT) + 1,
    valueC: (i % 23) - 11,       // Small integers, exact sums.
    valid: (i % 4) !== 0,
    label: "sensor-label",
    debugNote: "cold diagnostic metadata",
  }));
}

function generateQueries(q) {
  return Array.from({ length: q }, (_, i) =>
    i % 17 === 0 ? 999999 : ((i * 73) % SENSOR_COUNT) + 1
  );
}

function validateRows(rows) {
  for (const row of rows) {
    if (
      !Number.isSafeInteger(row.sensorId) ||
      row.sensorId < 1 || row.sensorId > 0xffff_ffff ||
      !Number.isFinite(row.valueC) ||
      typeof row.valid !== "boolean"
    ) {
      throw new Error("Invalid input");
    }
  }
}

function projectSoA(rows) {
  const n = rows.length;
  const ids = new Uint32Array(n);
  const values = new Float64Array(n);
  const valid = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const r = rows[i];
    ids[i] = r.sensorId;
    values[i] = r.valueC;
    valid[i] = r.valid ? 1 : 0;
  }
  return { ids, values, valid };
}

function scanAoS(rows, id) {
  let sum = 0;
  for (const r of rows) {
    if (r.valid && r.sensorId === id) {
      sum += r.valueC;
    }
  }
  return sum;
}

function scanSoA(cols, id) {
  const { ids, values, valid } = cols;
  if (ids.length !== values.length || ids.length !== valid.length) {
    throw new Error("Column length mismatch");
  }
  let sum = 0;
  for (let i = 0; i < ids.length; i++) {
    if (valid[i] === 1 && ids[i] === id) {
      sum += values[i];
    }
  }
  return sum;
}

function indexAoS(rows) {
  const totals = new Map();
  for (const r of rows) {
    if (!r.valid) continue;
    totals.set(r.sensorId, (totals.get(r.sensorId) ?? 0) + r.valueC);
  }
  return totals;
}

function indexSoA(cols) {
  const { ids, values, valid } = cols;
  const totals = new Map();
  for (let i = 0; i < ids.length; i++) {
    if (valid[i] !== 1) continue;
    const id = ids[i];
    totals.set(id, (totals.get(id) ?? 0) + values[i]);
  }
  return totals;
}

function answer(queries, lookup) {
  return queries.map(id => lookup(id));
}

function timed(fn) {
  const start = performance.now();
  const value = fn();
  return { value, ms: performance.now() - start };
}

function equalResults(expected, actual, label) {
  if (expected.length !== actual.length) {
    throw new Error(label + ": query count mismatch");
  }
  for (let i = 0; i < expected.length; i++) {
    if (!Object.is(expected[i], actual[i])) {
      throw new Error(label + ": mismatch at index " + i);
    }
  }
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

function trial(rows, queries) {
  // AoS data was built outside timed regions.
  const project = timed(() => projectSoA(rows));
  const buildA = timed(() => indexAoS(rows));
  const buildS = timed(() => indexSoA(project.value));

  const queryA = timed(() =>
    answer(queries, id => scanAoS(rows, id))
  );
  const queryS = timed(() =>
    answer(queries, id => scanSoA(project.value, id))
  );
  const lookupA = timed(() =>
    answer(queries, id => buildA.value.get(id) ?? 0)
  );
  const lookupS = timed(() =>
    answer(queries, id => buildS.value.get(id) ?? 0)
  );

  // Outside timed regions: check every result.
  equalResults(queryA.value, queryS.value, "SoA scan");
  equalResults(queryA.value, lookupA.value, "AoS index");
  equalResults(queryA.value, lookupS.value, "SoA index");

  return {
    projectMs: project.ms,
    buildAoSMs: buildA.ms,
    buildSoAMs: buildS.ms,
    scanAoSMs: queryA.ms,
    scanSoAMs: queryS.ms,
    lookupAoSMs: lookupA.ms,
    lookupSoAMs: lookupS.ms,
    endAoSMs: queryA.ms,
    endSoAScanMs: project.ms + queryS.ms,
    endAoSIndexMs: buildA.ms + lookupA.ms,
    endSoAIndexMs: project.ms + buildS.ms + lookupS.ms,
  };
}

// Independent oracle check before larger benchmarks.
const tiny = [
  { sensorId: 1, valueC: 20, valid: true },
  { sensorId: 1, valueC: 99, valid: false },
  { sensorId: 2, valueC: -5, valid: true },
  { sensorId: 1, valueC: 15, valid: true },
];
equalResults(
  [35, -5, 0],
  answer([1, 2, 999], id => scanAoS(tiny, id)),
  "hand-calculated oracle"
);

for (const n of SIZES) {
  const rows = generateReadings(n);
  validateRows(rows);

  for (const q of QUERY_COUNTS) {
    const queries = generateQueries(q);
    trial(rows, queries); // Warm-up, excluded from results.

    const observations = [];
    for (let k = 0; k < TRIALS; k++) {
      observations.push(trial(rows, queries));
    }

    const metrics = Object.keys(observations[0]);
    const report = { n, q };
    for (const key of metrics) {
      report[key] = median(observations.map(item => item[key]));
    }
    console.log(report);
  }
}
~~~

Run with Node in an authorized environment:

~~~text
node diagnose.mjs
~~~

**Never tweak trial parameters until your preferred variant wins.** Run across multiple processes, vary execution order, and record seeds and hardware specs before concluding.

### End-to-end calculation method in the mini-lab

| Variant | Phases included |
|---|---|
| **AoS scan** | `scanAoSMs` |
| **SoA scan** | `projectMs + scanSoAMs` |
| **AoS index** | `buildAoSMs + lookupAoSMs` |
| **SoA index** | `projectMs + buildSoAMs + lookupSoAMs` |

The sums in code are a **per-trial time decomposition**, not exact wall-clock time for an async or multi-worker parallel pipeline. When reporting medians, summing per-phase medians **need not equal the median of totals**; use the `end...Ms` fields computed per trial for accurate end-to-end medians.

**Fairness note:** all four paths receive identical rows and queries. `projectSoA` allocates fresh buffers every trial, and both indices rebuild every trial. This models **one fresh snapshot / one query batch**. When projections and indices persist across multiple batches, measure the **build-once, reuse-`K`-batches** model including invalidation/refresh costs.

### Intentional limitations of the mini-lab

- Runs in **one process** with a fixed execution order inside each trial. Cache/JIT/CPU state can favor later variants; **alternate order** in rigorous benchmarks.
- `Array.from` and metadata creation sit outside trial timers; timings exclude ingest/parse/source allocation. Real end-to-end timings must include them.
- `sensorId` cycles deterministically and `valid` follows a regular pattern. This is a fixed teaching workload, **not representative** of all real distributions. Test shuffled inputs, high/low key counts, and sparse/dense validity.
- All four `answer` calls allocate a `Q`-element output array; all variants share that output requirement. Post-query validation sits outside timers, yet validation remains a shared correctness requirement.
- Measuring `Map.get` for tiny `Q` can fall near clock-resolution noise; wrap outer repetitions **without altering reported outputs/work**, or use a dedicated benchmarking harness.
- `Uint8Array` and `Float64Array` carry allocation overhead while source AoS stays live, raising peak RAM. RAM usage cannot be inferred solely from `13N` bytes.
- Using `Object.is` works here only because generated data is **small integers summed in a deterministic order**. Never generalize that rule to arbitrary floating-point computations.

## 13. Reading 2×2 Results: Which Change Actually Mattered?

Analysis should focus on **controlled pairwise differences**, not just ranking four totals.

| Comparison | Held fixed | Changed | Question |
|---|---|---|---|
| AoS scan ↔ AoS index | AoS layout | Scan `Q` times ↔ build + lookup | Is algorithmic repetition the bottleneck? |
| SoA scan ↔ SoA index | SoA layout | Scan `Q` times ↔ build + lookup | Does the algorithmic conclusion hold? |
| AoS scan ↔ SoA scan | `O(NQ)` algorithm | Objects ↔ typed columns | Do locality gains pay back `T_project`? |
| AoS index ↔ SoA index | Build + lookup algorithm | Source layout for building | Does SoA help during index build? |

**Examples of sound inference without fabricated figures:**

1. If raising `Q` from 8 to 128 causes scans to do ~16× more reading checks while index build stays constant, that strongly signals **repeated work**. Time may not scale by exactly 16× due to caches, JIT, and fixed overhead.
2. If at `Q = 8` SoA scan has lower `queryMs` yet `projectMs` exceeds those savings, **full-pipeline AoS scan** still wins.
3. If at `Q = 128` AoS index already achieves tiny `queryMs`, cutting `scanSoAMs` no longer helps the indexed query path. Adding SoA pays off only if build/projection serves **other reused pipelines** or computations.
4. If scaling `N` shifts `ns/element` abruptly for the **same scan**, memory hierarchy effects may be involved; still check distributions, allocations, and hardware counters.
5. If both AoS and SoA slow unexpectedly at a given `N`, check **GC, CPU clock scaling, scheduling, Map resizing, or system pressure** rather than blaming layout alone.

### Key interactions

Layout and algorithmic effects do not add independently like fixed percentages:

- SoA can speed up **scanning** while barely changing `Map.get` latency.
- An index cuts query touches from `N` down toward 1 entry, removing source locality as the query bottleneck.
- A Map takes RAM and induces scattered accesses; at very large `S`, the index itself can hit cache/TLB misses.
- Tiny datasets fit in cache under both layouts, letting projection/Map overhead dominate.

That is why a **factorial design** beats stacking optimizations one after another and claiming "final is faster than initial."

## 14. CPU Profilers, Tracing, and Allocation Profilers: Looking Where Time Actually Goes

Before trying SoA or indexing in production code, gather evidence on what dominates runtime.

### CPU-bound vs. waiting are different

A 300 ms request might break down as:

~~~text
Network/DB waiting:       220 ms
JSON decode + validation:  30 ms
Build index:               20 ms
Query compute:             10 ms
Serialization + other:     20 ms
~~~

**These numbers are purely hypothetical.** Doubling query compute speed cuts only 5 ms in theory — 300 ms down to 295 ms — if everything else stays constant. This applies **Amdahl's Law**: overall speedup is limited by the **unaccelerated portion**.

If `f` is the fraction of time in the target portion and `s` is its speedup factor:

\[
\text{Speedup}_{\text{overall}}
\approx
\frac{1}{(1-f)+f/s}.
\]

With `f = 10 / 300` and `s = 2`, overall speedup is only ~`1.017×`. Speeding up the **hot loop** does not automatically yield meaningful request speedup.

### Tools and questions

| Tool/technique | What you can ask | Limitations |
|---|---|---|
| Request tracing / span timing | Is time spent in parse, DB, queue, build, query, or response? | Overlapping async timers require careful reading |
| CPU sampling profiler / flame graph | Which functions/loops use CPU while executing? | Does not separate cache misses from instruction counts |
| Allocation profiler | Where are temporary objects/buffers created; does GC rise? | Profiler adds overhead |
| JMH for Java hot loops | Microbenchmark timing with warm-up/forks | Does not replace production latency |
| JFR / JVM profiler | Allocations, GC, thread states, runtime events | Requires proper config and interpretation |
| Linux `perf` / CPU PMU | Misses, cycles, instructions, cache/TLB events when supported | Counters vary across CPUs and virtualization |
| DB `EXPLAIN` / slow query tracing | Table scans, JOINs, sorts, or DB waits? | Depends on DB stats and isolation |
| Heap/RSS monitor | Peak memory holding AoS + SoA + index together | Node `heapUsed` is not total process memory |

When claiming "cache is the bottleneck," pair **both CPU profiles and counter/layout evidence**. If CPU is low and traces show DB waits, converting `Reading[]` to `Float64Array` in a 1% function will not fix the primary cause.

### GC and allocation signals

Creating a `new Map` or `new Float64Array` per request can cause:

- Live memory growth under concurrent requests.
- Higher allocation throughput even when single queries are fast.
- GC pauses or RSS growth driving tail latency.
- Pooling/overwriting buffers cuts allocations yet requires strict ownership protection.

**Never optimize GC by sharing a mutable typed buffer across workers without snapshots**; wrong results are not offset by shorter pauses.

## 15. When Does Evidence Favor a Data-Layout Bottleneck?

After ruling out redundant scans, check:

**1. Byte working set.** Compute data touched in the hot loop, not total heap. With the three typed columns above, payload is ~`13N` bytes. For AoS objects, **measure/observe directly** rather than inventing a fixed object size.

**2. Size sweep.** Keep the scan algorithm fixed, scale `N` while holding valid ratio, key count, and `Q` constant. Plot normalized `ns/reading` or `ns/query`. Repeatable inflection zones suggest cache/TLB/bandwidth transitions.

**3. Vary access pattern.** Sequential scan, random order, strided access, pointer chasing (when relevant). Sequential favors throughput; dependent chasing favors latency. Avoid comparing variants doing **different amounts of work**.

**4. Counters.** When available, inspect cache misses, LLC, dTLB, memory stalls, and bandwidth. Counter names and meanings depend on CPU; no universal "ideal miss rate" fits every system.

**5. Inspect branches.** SoA can alter branch-prediction costs; sparse/dense validity alters additions and loads. If SoA and AoS differ in filtering or fields read, note that more than layout changed.

**6. Weigh cold fields.** When cold metadata is unused in hot loops, separating it from hot columns is a solid locality hypothesis. Yet if UI needs metadata immediately after every tick, include lookup/join cost too.

Convincing evidence looks like: **same algorithm, same input, verified output**, layout change improves across multiple runs, gains correlate with reduced bytes/indirection/cache stalls, and conversion cost does not erase end-to-end gains.

### Cache lines, TLBs, and conflicts can create inflection points

An inflection at 512 KiB **does not prove** L2 cache is exactly 512 KiB. TLB page walks, cache associativity, prefetchers, NUMA, JIT tiering, or CPU throttling can also shift with `N`. Test dense sizes near inflection points across seeds/offsets and check counters if available.

## 16. When Does Evidence Favor an Algorithmic Bottleneck?

Signals far stronger than saying "CPU cache is slow":

- **Operation counts:** 1,000 queries × 1,000,000 readings = ~1 billion reading checks if each query scans all. That holds regardless of layout.
- **Scaling `Q`:** scan runtime scales linearly with `Q` at fixed `N`, while index build stays roughly flat.
- **Scaling `N`:** with sorts/maps/joins or nested loops, count calls rather than timing alone.
- **Distribution:** if all queries ask the same `sensorId`, result caching helps too, provided revision invalidation is enforced.
- **Multi-key queries:** a `sensorId` index helps single-key sums, while adding time-range filters demands range indices, prefix sums, or specialized summary tables.
- **Update cost:** if every incoming reading invalidates the whole index, `O(N + Q)` for a static snapshot misses streaming maintenance costs.

### Indices are not always `Map`s

| Query pattern | Algorithmic structure to consider | What must be protected |
|---|---|---|
| Per-`sensorId` sum on snapshot | Hash-map pre-aggregation | Revision and freshness |
| Single-key lookup by ID | Map/dictionary | Memory, access control, lifetime |
| Time-range queries | Sorted array, binary search, prefix sums | Sortedness, bounds, source updates |
| Top K | Heap / selection instead of full sort | Tie-breaking and stable ordering |
| Joining datasets by key | Hash join or sort-merge join | Keys, duplicates, NULLs, cardinality |
| Repeated filtering of valid items | Compact selection/index array | Build cost, snapshots, ordering |
| Totals across all sensors | Single group/reduce pass | Numeric types, duplicates, filter rules |

Moving from nested loops `O(NM)` to an `O(N + M)` average hash join typically beats converting AoS to SoA while keeping nested loops. Conversely, huge hash tables can induce cache/GC pressure and lose to a merge join on pre-sorted data.

## 17. Another Controlled Check: Adding or Removing Work Deliberately

To separate the two cost sources, test **preserving outputs along altered data paths**:

### Fixed algorithm, varied layout

Run `scanAoS` and `scanSoA` with identical `N`/`Q`, valid ratios, and queries. For fresh-snapshot total time, include projection. To isolate steady-state scan speed, pre-build SoA **once before timing**, explicitly documenting that setup is excluded.

### Fixed layout, varied algorithm

Run `scanAoS` and `indexAoS` on the exact same `Reading[]`. Vary `Q` at fixed `N` and data; if indexing wins at large `Q` while scanning wins at small `Q`, you have a **measurable breakeven point**.

### Fixed `N`, varied key count `S`

As `S` grows from dozens toward `N`, the index Map gains entries. Memory footprint, hashing, and index cache locality shift; if the index turns slow later, **the new algorithm's read model** itself may be creating memory pressure.

### Fixed `Q`, varied valid ratio `p`

At low `p`, scans still check `N` readings yet perform fewer additions. Indexing **only valid readings** shrinks Map storage. Meanwhile branch prediction shifts depending on pattern; not only ratio `p` but **valid/invalid ordering** matters.

### Varying projection reuse count

For `K` query batches against one snapshot:

\[
T_{\text{scan,SoA}} \approx
T_{\text{project}} + K T_{\text{scanQueries,SoA}},
\]

\[
T_{\text{index,AoS}} \approx
T_{\text{indexBuild}} + K T_{\text{lookupQueries}}.
\]

At large `K`, prep amortizes across batches; at `K = 1`, prep often decides the winner. If the snapshot changes between batches, reuse becomes invalid without a refresh mechanism.

## 18. Ownership and Consistency: Faster Yet Stale Is Wrong

In live systems, new readings arrive while requests run. An index built at `revision = 12` must never be served as current data at `revision = 13`.

A sound data contract:

~~~ts
type ReadingSnapshot = Readonly<{
  revision: number;
  readings: readonly Reading[];
}>;

type IndexedSums = Readonly<{
  revision: number;
  sums: ReadonlyMap<number, number>;
}>;

function buildForSnapshot(snapshot: ReadingSnapshot): IndexedSums {
  return {
    revision: snapshot.revision,
    sums: buildIndexAoS(snapshot.readings),
  };
}

function requireIndexCurrent(
  snapshot: ReadingSnapshot,
  index: IndexedSums
): void {
  if (snapshot.revision !== index.revision) {
    throw new Error("STALE_INDEX");
  }
}
~~~

**Caveat:** revision checks work only if writers **atomically increment revision** on every sum-affecting change. `ReadonlyMap` does not prevent mutating the underlying `Map` via another alias; across multiple owners, enforce read-only APIs, immutable snapshots, copy-on-write, or clear write-ownership rules.

### Risks with typed arrays and buffer pools

~~~text
Worker A reads cols.valuesC on buffer X.
Worker B returns buffer X to the pool.
Producer writes new data into buffer X.
Worker A continues summing → mixed results from two versions.
~~~

Prevent this via **ownership/leases**, copies, or proper transfer timing. `Readonly<Uint8Array>` does not stop bytes from being overwritten through a mutable alias. With `SharedArrayBuffer`, enforce synchronization/snapshot rules rather than assuming disjoint indices make everything safe.

### Standardizing business outputs

When `valueC` uses real floating-point numbers, changing aggregation order (batching, parallel reduction, SIMD) can shift output bits because floating-point addition is non-associative. Define explicit **tolerances**, stable summation rules, units, and overflow/NaN handling. Never relax tolerances arbitrarily to accept a broken optimization.

## 19. Connecting ECS, Batching, SIMD, and Data Locality

In ECS, a `MovementSystem` needs only `Position` and `Velocity` on matching entities. When loop complexity is already right yet object-graph indirection slows it down, archetypes/chunks and hot columns make sense. However:

- If each tick locates entities by scanning the entire world per request, fix **queries/indices/partitioning** first.
- With only a few thousand entities, archetype migration, sparse sets, or scheduler overhead can exceed locality gains.
- When grouping entities cuts touched columns, measure **actual bytes read** and entity migration cost across chunks.
- When handing state to a renderer, ensure `Position` and `Velocity` come from the same snapshot revision.
- Batching similar computations reduces call/I/O overhead, yet never eliminates an `O(NQ)` algorithm.
- SIMD raises throughput over uniform numeric arrays; it cannot fix scanning `N` repeatedly and is not guaranteed just from using `Float32Array`.
- Scaling workers shares LLC and RAM bandwidth; single-thread benchmarks cannot predict 8-worker scaling.

### A priority order to avoid optimizing the wrong layer

1. **Preserve output correctness and contracts.**
2. **Eliminate redundant work or bad complexity:** indices, single-pass batching, invalidated caches, sound algorithms.
3. **Cut bytes and indirection on hot paths:** hot/cold splitting, SoA, column projection, compact selections.
4. **Optimize CPU execution:** vectorization, branch handling, prefetching when backed by evidence.
5. **Measure full pipeline, memory footprint, and tail latency**, not microbenchmarks alone.

This is a **hypothesis-testing order**, not a rigid law that algorithms must always precede layout. An application already running a linear algorithm may prioritize locality first.

## 20. Diagnostic Report: From Data to Decision

A strong engineering report separates **observations**, **hypotheses**, **verification experiments**, and **decisions**.

| Report section | What to record |
|---|---|
| Workload | Endpoint/job, `N`, `Q`, `S`, `p`, `K`, source update rate |
| Contract | Query semantics, missing IDs, `NaN`, versions, ordering, tolerances |
| Baseline | Identical inputs/outputs, checksums, per-phase timings |
| Environment | Node/JVM version, CPU, RAM, GC/flags, worker count |
| Experiments | Matrix of scan/index × AoS/SoA, repeats / alternated order |
| Metrics | p50/p95/p99, throughput, allocs, GC, peak RSS, build/query |
| Profiler | CPU hotspots, I/O waits, cache/TLB counters if available |
| Hypothesis | Is it `NQ`, bytes/indirection, GC, or contention? |
| Risks | Stale index, writer impact, higher RAM, buffer aliasing |
| Decision | Selected change, breakeven conditions, rollback plan |
| Monitoring | Metrics tracked post-rollout |

### Sample well-scoped conclusions

> "In workloads reading one snapshot with large `Q`, scan checks grow as `NQ`; switching to an index is expected to cut checks to one `N` build plus `Q` lookups. Re-measure index build cost, peak RAM, and invalidation before rollout."

> "In benchmarks holding scan algorithm and query count constant, SoA may lower hot-data access cost. Measure projection, GC, locality, and real pipeline paths separately; an `ns/element` jump alone does not prove an exact CPU cache size."

Notice how both conclusions target **testable causes**. Never claim "cache is the bottleneck" just from high CPU, nor prove repeated scans were eliminated merely because a loop ran faster.

### Avoid optimizing insignificant fractions of total time

If a 300 ms request spends only 10 ms querying, even making the query instantaneous leaves ~290 ms if everything else is unchanged. If queues or GC drive p95, a faster numeric loop will not fix p95. Inspect request traces and distributions, not just lab means.

## 21. Common Diagnostic Errors

1. **Checking Big-O only, ignoring constants and RAM.** `O(1)` average Maps still pay hashing, allocations, and cache misses.
2. **Checking cache misses only, ignoring pass counts.** An `NQ` algorithm generates many misses simply by doing excessive work.
3. **Changing algorithm and layout together.** Makes causal attribution impossible.
4. **Timing only index lookups, hiding index build.** Claims end-to-end speedup when `Q` is too small to break even.
5. **Comparing validated AoS against pre-filtered/cached SoA.** Unfair work mismatch.
6. **Forgetting per-query output comparisons.** Two wrong results can accidentally sum to the same checksum.
7. **Tiny hot benchmark datasets.** Fail to reflect production working sets.
8. **Cherry-picking the fastest trial.** Ignores JIT/GC noise and ordering effects.
9. **Assuming `Readonly` locks a `TypedArray`.** Mutable aliases can still overwrite buffers.
10. **Ignoring key distribution `S`.** A 16-key Map differs drastically from a multi-million-key Map.
11. **Ignoring valid ratio and branch predictability.** Equal `N` can carry very different per-element work.
12. **Equating high CPU with cache misses.** It may be redundant loops or parsing/serialization.
13. **Equating low CPU with fast algorithms.** Code may be blocked on DB, locks, or network.
14. **Assigning a size-sweep inflection definitively to L1/L2/L3.** TLBs, associativity, and bandwidth also contribute.
15. **Replacing serial with parallel without checking order.** Float sums can drift and buffers can race.
16. **Adding an index and forgetting invalidation.** Fast yet stale answers.
17. **Extrapolating single-thread benchmarks to multi-worker throughput.** LLC, NUMA, and bandwidth are shared.
18. **Ignoring projection cost and GC.** SoA can spike live heap while AoS stays alive.
19. **Assuming auto-SIMD is guaranteed.** Typed arrays do not guarantee vector instructions.
20. **Optimizing before identifying the goal.** A tiny stage speeds up while end-to-end latency barely moves.

## 22. Practice Exercises

**Exercise 1 — Identifying `N × Q`.** An API has `N = 500,000` readings and `Q = 2,000` queries. If each query scans all `N`, roughly how many record checks occur? If an index is built in one pass and queried 2,000 times, how does expected complexity change? Why can you still not predict exact runtime from Big-O alone?

**Exercise 2 — Hand-calculated oracle.** Using the four readings in Section 4, compute `sumValid(1)`, `sumValid(2)`, and `sumValid(999)`. If `valid = false` on sample 99 flips to `true`, which answer changes? Verify all four implementations return matching answers.

**Exercise 3 — 2×2 Matrix.** Construct the four-variant table of scan/index × AoS/SoA. Name the exact two pairs changing **only algorithm** and the two pairs changing **only layout**. Why can comparing AoS scan directly against SoA index not isolate the cause?

**Exercise 4 — Hot bytes.** With `N = 1,000,000`, compute payload size of `Uint32Array`, `Float64Array`, and `Uint8Array`. Reference answer: **13,000,000 bytes ≈ 12.40 MiB**. Why can you not determine `Reading[]`'s exact byte footprint from this number alone?

**Exercise 5 — Breakeven point.** Suppose in one test environment `T_project = 8 ms`, AoS scan takes 2 ms/query, and SoA scan takes 1.5 ms/query. Find the smallest integer `Q` where total SoA scan beats AoS scan under the simple model. *Hint:* `8 + 1.5Q < 2Q`, so **`Q > 16`**.

**Exercise 6 — Index build cost.** Given `T_buildIndex = 15 ms`, AoS scan 2 ms/query, and lookup 0.01 ms/query, find `Q` needed for the index to break even assuming constant timings. Why does the answer change if the source mutates and forces rebuilds after every query?

**Exercise 7 — Scaling N and Q independently.** Design two charts: hold `N` fixed while increasing `Q`; hold `Q` fixed while increasing `N`. Which axes and metrics separate repeated scanning from cache-locality changes?

**Exercise 8 — Spotting unfair benchmarks.** A team measures `scanAoS` on 100,000 raw records, measures `scanSoA` after pre-filtering out 90% `invalid` records, and declares "SoA is 10× faster because of cache." Identify the confounded variable and design a controlled experiment.

**Exercise 9 — Profiling.** In a 300 ms request, network/DB takes 220 ms, decode 30 ms, build 20 ms, query 10 ms, and other 20 ms. If query doubles in speed, what is the best-case modeled latency? Why should you not start with SIMD tuning on the query to cut request p95?

**Exercise 10 — Key distribution.** Hold `N`/`Q` fixed while growing `S` from 16 to 256 to `~N`. Predict how index Map memory and traffic shift. Design measurements to test this without changing algorithm or query count.

**Exercise 11 — Stale index.** Snapshot revision 12 has sum 35, then receives a valid `+5` reading at revision 13. The revision-12 index still returns 35. Propose error handling, index refresh, or snapshot tokens; why are timestamps alone unreliable?

**Exercise 12 — Ownership.** A worker reads `Float64Array` while a producer returns the buffer to a pool and overwrites it. Sketch the interleaving causing mixed data. Design lease/copy/transfer rules to prevent it, and explain why TypeScript `Readonly<HotColumns>` is insufficient.

**Exercise 13 — TLB or algorithm?** Above a certain `N`, `ns/element` rises for both scans while check count stays exactly `NQ`. Name three hardware/runtime mechanisms that could explain this and which tools/tests separate them.

**Exercise 14 — SoA in ECS.** For a `MovementSystem` needing `Position` and `Velocity`, compare AoS vs. SoA chunks under the same update formula. Account for archetype migration costs, ID/slot stability, renderer snapshots, and `N` not divisible by vector width.

**Exercise 15 — Diagnosing from real measurements.** Run `diagnose.mjs` on an authorized machine. Report per-phase medians and end-to-end medians for all four variants, then rerun with reversed execution order. Separate **observations**, **hypotheses**, **missing evidence**, and **conditional recommendations**.

**Exercise 16 — Real multi-filter problem.** An API that previously summed by `sensorId` now needs time ranges, quality filters, tenant scoping, and pagination. Which queries can a `sensorId` sum Map still serve? Propose alternative structures (sorted indices, prefix sums, DB query plans, or new read models) plus security/correctness invariants to uphold.

## Key Takeaways

An **algorithmic bottleneck** typically involves unnecessary work volume, such as scanning `N` records for each of `Q` queries; a **data-layout bottleneck** involves byte access patterns, indirection, locality, cache/TLB/bandwidth, and allocation costs. Both can coexist, yet must be diagnosed via **independent controlled changes over identical data and output contracts**.

The Data Oriented Programming diagnostic sequence is **define oracle and snapshot → measure end-to-end baseline → break down passes and bytes → build the scan/index × AoS/SoA matrix → verify with profilers and N/Q sweeps → include build, maintenance, GC, and ownership costs → deploy optimizations only with measured net gains**. Whether adding ECS, batching, or SIMD, preserve correctness and disclose every change. **An algorithm with low operation counts yet awful memory access can still crawl; a hyper-local layout repeating billions of redundant checks is not good design either.**
