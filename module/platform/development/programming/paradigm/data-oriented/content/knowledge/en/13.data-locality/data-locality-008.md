# Trade-Off Between Adding Scan Passes and Reducing Data Per Pass

## Lesson Objectives

In the **Data Locality** chapter of **Data Oriented Programming**, an intuitive assumption that often misleads is: "Scanning an array in one pass is always faster than scanning in two passes." That holds in some cases, yet is no universal rule. When a single scan has to inspect many irrelevant records, or the same data is scanned repeatedly, **adding a preparation pass to build a small, contiguous data region** can reduce total work.

Conversely, adding a scan pass can also slow a system down by reading the source again, allocating buffers, copying values, retaining extra memory, and synchronizing derived data. This lesson focuses precisely on the **trade-off between pass count and the data/work cost per pass**.

After this lesson, you will be able to:

1. Distinguish **number of scan passes** from **bytes, records, computations, and indirect accesses** required per pass.
2. Implement direct per-record processing alongside a **filter-then-compact** approach serving multiple subsequent scans.
3. Build a cost model using element count `N`, selectivity `p`, and query count `K`; determine when preparation cost has a chance to pay for itself.
4. Relate this decision to **cache lines, working set, spatial locality, AoS/SoA, batch processing, and SIMD**.
5. Protect correctness when projecting data into columns, indices, or batches; control snapshots and buffer ownership.
6. Design fair measurements incorporating filtering/preparation steps and changing inputs.

> **Convention:** examples use TypeScript/JavaScript and a dimensionless metric. Access counts are **algorithm-level estimates**, not hardware-measured cache misses or DRAM bytes. Cache lines, JIT behavior, and speedups depend on runtime, CPU, and real workloads.

## 1. How Much Work Can "One Scan Pass" Do?

Consider two algorithms both reading one million records:

- **A:** in one pass, checks each record's status, finds related data, reads values, computes multiple metrics, and emits outputs.
- **B:** in the first pass, checks only status and selects needed records; in subsequent passes, processes only selected values inside a contiguous numeric region.

Simply counting `for` loops makes A look like "fewer loops." Yet total runtime depends on several quantities:

| Quantity | What does it represent? |
| --- | --- |
| Source scan passes | How many times must every record in the initial dataset be examined? |
| Elements per pass | One million elements or only one hundred thousand selected elements? |
| Data per element | Just one 8-byte number or multiple fields, strings, and references? |
| Sequential/indirect access | Reading contiguous columns or chasing scattered objects/indices? |
| Computation count | Skipping unneeded records or computing before discarding? |
| Allocation and copying | Must new buffers be allocated, converted, or used for intermediates? |
| Reuse factor | Is the prepared set used once or scanned hundreds of times? |
| Data freshness | Does the selected set remain valid after source updates? |

An algorithm can make **more scan passes yet perform less total work**. Still, whether it actually wins must be proved by measurement; there is no guarantee an extra pass always helps the cache.

### Data Flow Illustration

~~~mermaid
flowchart TD
    A["N source records"] --> B["Approach A: each query scans N records"]
    A --> C["Approach B: scan to select valid records"]
    C --> D["Compact m needed values"]
    D --> E["K queries scan m values"]
    B --> F["Result"]
    E --> F
~~~

Here `m` is the number of retained elements after filtering, `m ≤ N`. When `m` is much smaller than `N`, each pass over the compacted set touches far less data. Yet Approach B also carries **the cost of building the compacted set**, which must be added to the total.

## 2. Why Hardware May Care About Separating Passes

CPUs normally read and store data through caches rather than hitting DRAM for every element. On many CPUs, a cache line is 64 bytes, though actual size varies by architecture. Contiguous elements can share a line, creating **spatial locality**. Reusing data still near the CPU within a short span creates **temporal locality**.

In a `Float64Array`, each numeric element occupies 8 bytes. Assuming a 64-byte line and favorable alignment, one line can hold eight consecutive elements:

~~~text
64 B line (illustrative)
┌─────────────────────────────────────────┐
│ v0 │ v1 │ v2 │ v3 │ v4 │ v5 │ v6 │ v7 │
└─────────────────────────────────────────┘
  8 B per Float64 value
~~~

If a scan needs only valid elements, copying them into a compacted `Float64Array` allows sequential reads over a small region instead of repeatedly inspecting original records and dereferencing values.

However:

- **Reading an object does not force loading every object field.** JavaScript engines apply their own object layouts and optimizations; you cannot assume every unused field gets pulled into cache.
- **A filtering pass also reads data.** It can incur cache misses, allocate memory, and add total bandwidth.
- **A small compacted set helps only when reused productively.** Compacting just to scan once requires careful verification of preparation overhead.
- **`O(N)` complexity does not capture speed.** Two linear algorithms can differ vastly in bytes touched, work performed, and memory access behavior.
- **More passes do not automatically cut DRAM traffic.** Caches might already hold the source, or conversely the compacted set might exceed cache.

Therefore, frame the problem around **the total data path**, not source-code loop counts.

## 3. Running Scenario: Scanning Observation Records Repeatedly

Suppose an application receives many observation records, each with:

- `id`: stable identifier.
- `quality`: `"valid"` or `"rejected"`.
- `value`: a floating-point measurement.
- `label` and `debugNote`: UI metadata unnecessary for summation.

Analytics needs to compute multiple weighted sums over **valid records only**. Queries share the filter `quality === "valid"` while applying different weights. No unit conversion or financial accounting rules apply in this example.

~~~ts
type Observation = Readonly<{
  id: number;
  quality: "valid" | "rejected";
  value: number;
  label: string;
  debugNote: string;
}>;

type ObservationSnapshot = Readonly<{
  revision: number;
  records: readonly Observation[];
}>;

const snapshot: ObservationSnapshot = {
  revision: 1,
  records: [
    { id: 101, quality: "valid", value: 10,
      label: "Sensor A", debugNote: "Normal" },
    { id: 102, quality: "rejected", value: 900,
      label: "Sensor B", debugNote: "Read error" },
    { id: 103, quality: "valid", value: 20,
      label: "Sensor C", debugNote: "Normal" },
    { id: 104, quality: "valid", value: 30,
      label: "Sensor D", debugNote: "Normal" },
    { id: 105, quality: "rejected", value: 800,
      label: "Sensor E", debugNote: "Uncalibrated" },
  ],
};

// Use only valid values: 10, 20, 30.
const weights: readonly number[] = [1, 2, 0.5];
// Three expected results: 60, 120, 30.
~~~

Before optimizing, state the contracts:

1. `revision` is a positive integer representing a stable source snapshot.
2. `id` is a safe positive integer, unique within the set; duplicate IDs are errors.
3. `quality` accepts only the two published values. Never turn an unknown status into `"valid"`.
4. `value` and every `weight` must be finite (`Number.isFinite`).
5. Sum outputs include only `value` from records with `quality = "valid"`.
6. Valid elements preserve their order in this example's compaction, easing comparison and testing.
7. Published snapshots must never be mutated through a mutable alias while building or using projections.

TypeScript's `Readonly<T>` expresses **compile-time read-only intent** and does not freeze snapshots at runtime. Data arriving from JSON, APIs, or files must be validated at the boundary before being treated as an `ObservationSnapshot`.

### Boundary Contract Validation

~~~ts
function validateSnapshot(data: ObservationSnapshot): void {
  if (!Number.isSafeInteger(data.revision) || data.revision <= 0) {
    throw new Error("Invalid snapshot revision");
  }

  const seen = new Set<number>();

  for (const item of data.records) {
    if (!Number.isSafeInteger(item.id) || item.id <= 0) {
      throw new Error("Invalid observation ID");
    }
    if (seen.has(item.id)) {
      throw new Error("Duplicate ID: " + item.id);
    }
    seen.add(item.id);

    if (item.quality !== "valid" && item.quality !== "rejected") {
      throw new Error("Invalid quality status");
    }
    if (!Number.isFinite(item.value)) {
      throw new Error("Measured value must be finite");
    }
    if (typeof item.label !== "string" ||
        typeof item.debugNote !== "string") {
      throw new Error("Invalid metadata");
    }
  }
}

validateSnapshot(snapshot);
~~~

This validates **already-typed** TypeScript data. Untrusted inputs require an `unknown` parsing step verifying `records` is an array and validating each field's runtime type **before** calling this function. Never use `as ObservationSnapshot` in place of runtime checks.

## 4. Approach A: Direct Scan on Every Computation

The following function receives the snapshot and a weight, iterates all records, and sums only valid records:

~~~ts
function weightedDirect(
  records: readonly Observation[],
  weight: number
): number {
  if (!Number.isFinite(weight)) {
    throw new Error("Weight must be finite");
  }

  let total = 0;
  for (const item of records) {
    if (item.quality !== "valid") continue;
    total += item.value * weight;
  }
  if (!Number.isFinite(total)) {
    throw new Error("Result exceeded finite numeric range");
  }
  return total;
}

const directResults = weights.map(
  (weight) => weightedDirect(snapshot.records, weight)
);

console.log(directResults); // [60, 120, 30]
~~~

For `N` records and `K` weights, this checks status roughly `K × N` times and computes over valid records roughly `K × m` times. It **does not necessarily read `value` of rejected records**: the loop skips them right after checking `quality`.

Advantages:

- Zero intermediate buffers.
- Always reflects current filter conditions of the passed snapshot.
- Easy to read and test; sensible for single queries or small datasets.
- Simple data path with no stale projections to maintain.

Disadvantages appear when `K` is large: repeatedly traversing and checking the same `N` records for every weight when only `m` records contribute. If source data consists of metadata-heavy objects, repeated scans can incur higher object/cache access costs than a compact numeric array.

**There is no way to deduce absolute speed from this code alone.** The engine may optimize loops, data may remain in cache, and small arrays rarely dominate real pipeline execution time.

## 5. Approach B: Adding a Prep Pass So Subsequent Passes Scan Less

The second approach **projects** selected data into a contiguous `Float64Array` and reuses it across all weights.

We take **two passes over the source**:

1. **Counting pass:** inspect only `quality` to determine exact capacity needed.
2. **Filling pass:** inspect `quality` again and copy `value` of valid records into the exact-sized compact buffer.

Each query then scans **only `m` elements** instead of `N` source records.

~~~ts
type CompactValues = Readonly<{
  sourceRevision: number;
  values: Float64Array;
}>;

function selectValidValues(
  data: ObservationSnapshot
): CompactValues {
  let count = 0;
  for (const item of data.records) {
    if (item.quality === "valid") count++;
  }

  const values = new Float64Array(count);
  let i = 0;

  for (const item of data.records) {
    if (item.quality === "valid") {
      values[i] = item.value;
      i++;
    }
  }

  if (i !== count) {
    throw new Error("Source mutated during compaction");
  }

  return { sourceRevision: data.revision, values };
}

function weightedCompact(
  values: Float64Array,
  weight: number
): number {
  if (!Number.isFinite(weight)) {
    throw new Error("Weight must be finite");
  }

  let total = 0;
  for (let i = 0; i < values.length; i++) {
    total += values[i]! * weight;
  }

  if (!Number.isFinite(total)) {
    throw new Error("Result exceeded finite numeric range");
  }
  return total;
}

const compact = selectValidValues(snapshot);
const compactResults = weights.map(
  (weight) => weightedCompact(compact.values, weight)
);

console.log(Array.from(compact.values)); // [10, 20, 30]
console.log(compactResults);             // [60, 120, 30]
console.log(compact.sourceRevision);     // 1
~~~

Both approaches yield identical outputs on the sample data. `selectValidValues` preserves the order of selected elements. However, if source records mutate between the counting and filling passes, inconsistencies occur: `count` may become wrong, or count matches while values changed. Checking `i === count` **does not catch all mutations**; a stable snapshot throughout conversion is mandatory.

In return, Approach B performs **one `Float64Array` allocation** and writes `m` values. If `m = 0`, the buffer is empty and the sum is 0. If all records are valid (`m = N`), we added two source scans without shrinking element count for later passes.

### Count First or Push to a Dynamic Array?

An alternative scans the source in **one pass**, `push`ing valid values into `number[]` and converting to `Float64Array`:

~~~ts
function selectValidInOneSourcePass(
  data: ObservationSnapshot
): CompactValues {
  const temporary: number[] = [];

  for (const item of data.records) {
    if (item.quality === "valid") {
      temporary.push(item.value);
    }
  }

  return {
    sourceRevision: data.revision,
    values: Float64Array.from(temporary),
  };
}
~~~

This reads the source fewer times yet allocates a **temporary dynamic array** plus a copy into the typed array; resizing and JS array representation overhead vary by engine. Two-pass count-then-fill allocates the exact destination buffer upfront. Neither wins universally: measure across your real selectivity and scale.

## 6. The N – m – K Cost Model

Let:

- `N`: source record count.
- `m`: selected record count.
- `p = m/N`: **selectivity**, with `0 ≤ p ≤ 1`.
- `K`: number of computations/queries sharing **the same filter condition** while the snapshot stays valid.
- `C_check`: cost to inspect one source record and decide keep/drop.
- `C_copy`: cost to extract and copy one selected value.
- `C_direct`: average per-record cost of a direct scan pass (including checking and required work).
- `C_compact`: average per-element cost of scanning the compacted buffer.

A very simple hypothesis-forming model:

\[
T_A \approx K \times N \times C_{\text{direct}}
\]

\[
T_B \approx 2N \times C_{\text{check}}
+ m \times C_{\text{copy}}
+ K \times m \times C_{\text{compact}}.
\]

In practice, `C_direct` may depend on `p` since rejected records skip arithmetic. Nor are these constants **truly constant** with scale: caches, JIT, branch prediction, GC, bandwidth, and allocations all vary.

### Count Example, Not Measured Results

Assume `N = 1,000,000`, `p = 10%`, so `m = 100,000`.

| Case | Approach A: source checks | Approach B: source checks | Approach B: compact scans |
| --- | ---: | ---: | ---: |
| `K = 1` | 1,000,000 checks | 2,000,000 checks + 100,000 copies | 100,000 elements |
| `K = 5` | 5,000,000 checks | 2,000,000 checks + 100,000 copies | 500,000 elements |
| `K = 20` | 20,000,000 checks | 2,000,000 checks + 100,000 copies | 2,000,000 elements |

In both approaches, meaningful additions still run on roughly `K × m` valid values. The difference is **whether the entire source is re-traversed and re-checked**, and **where valid values sit when reread**.

With `m = 100,000`, the compacted numeric buffer occupies roughly:

\[
100{,}000 \times 8
= 800{,}000\ \text{bytes}
\approx 0{,}76\ \text{MiB}.
\]

This covers only **the numeric buffer payload**, excluding the retained source data, typed-array wrapper object, and metadata. If IDs are also needed, mapping data adds overhead; if the source is no longer retained, application lifecycle can release it, though you cannot assume original memory is immediately reclaimed.

### Break-Even Depends on Reuse

One way to express the test condition:

\[
K \times \bigl(\text{per-pass source scan cost}
- \text{per-pass compact scan cost}\bigr)
> \text{compaction build cost}.
\]

This is a **model-level decision inequality**, not an exact threshold formula for `K` until real costs are measured. At `K = 1`, Approach A can be far better. When `K` is large and `p` is small, Approach B becomes worth testing. If `p` nears 1 or the source mutates constantly forcing rebuilds, benefits can vanish.

## 7. Fewer Bytes Per Pass Does Not Necessarily Mean Fewer Total Bytes

A sound solution distinguishes two goals:

- **Reducing data per repeated pass.** Compaction strips unused records and cold fields out of the hot path.
- **Reducing total traffic from ingestion to final output.** For this, include source filtering reads, copying, buffer writes, calculation passes, and projection maintenance.

For example, if you only need **a single sum** over a dataset, a direct one-pass scan is usually a strong baseline. Counting, allocating, and compacting before summing can add net work.

Conversely, with 100 queries on the same filtered subset, a small compacted region can be reused heavily and stay near the CPU. Still measure: a loop multiplying numbers by a constant may be bound by dependent additions or runtime overhead rather than memory bandwidth.

**Avoid inferring "64-byte cache line ⇒ reading 8 floats always equals one cache miss."** Alignment, evictions, upper/lower cache tiers, prefetching, and multi-core sharing all influence reality. Nor should you assign a speedup factor to SoA or compaction without benchmarking.

## 8. Beyond Value Compaction: Indices, Partitioning, and Multi-Phase Processing

Compacting into one numeric buffer is not the only choice. Other approaches alter per-pass data volume with different trade-offs.

### 8.1. Keeping Only Indices of Selected Elements

If subsequent calculations still need multiple fields from source records, store **indices** instead of copying every field:

~~~ts
function selectValidIndices(
  records: readonly Observation[]
): number[] {
  const indices: number[] = [];
  for (let i = 0; i < records.length; i++) {
    if (records[i]!.quality === "valid") {
      indices.push(i);
    }
  }
  return indices;
}

function weightedByIndices(
  records: readonly Observation[],
  indices: readonly number[],
  weight: number
): number {
  if (!Number.isFinite(weight)) {
    throw new Error("Invalid weight");
  }

  let total = 0;
  for (const i of indices) {
    const item = records[i];
    if (!item) throw new Error("Index is no longer valid");
    total += item.value * weight;
  }

  if (!Number.isFinite(total)) {
    throw new Error("Result is not finite");
  }
  return total;
}

const indices = selectValidIndices(snapshot.records);
console.log(indices); // [0, 2, 3]
console.log(weightedByIndices(snapshot.records, indices, 2)); // 120
~~~

This avoids rechecking `quality` per query and avoids copying `value` into another buffer, yet still performs **indirect accesses into source records**. When selected items are scattered, locality may trail value compaction. Also, JS `number[]` lacks the compact byte layout of `Uint32Array`; if fixed-width numeric indices are needed, pick an integer array matching dataset bounds and measure.

More importantly, **positional indices** go stale if records are inserted, deleted, or sorted. If identity is required, store stable `id`s and a versioned `id → slot` index; account for that lookup cost.

### 8.2. Partitioning Before Multiple Operations

When different processing steps target different subsets, you can **partition** data by status or kind. One partitioning pass adds upfront cost, yet subsequent passes scan smaller groups with fewer branches. Partitioning must preserve ordering rules if output depends on order.

~~~text
Source: valid, rejected, valid, valid, rejected
                         ↓ partition
Valid group:    [v0, v2, v3]
Rejected group: [v1, v4]

Valid stats: scan only valid group
Error stats: scan only rejected group
~~~

If the system always processes **every group exactly once**, pre-partitioning may just add work. It becomes worth testing when each group runs a distinct algorithm, is reused repeatedly, or gains measurable locality and predictability.

### 8.3. Two Passes for Global Information

Another situation motivating multiple passes is normalization by global mean or min/max: the first pass computes summary parameters, and the second applies them per element. One-pass online algorithms exist for certain objectives, so never claim every normalization must be two-pass.

For example, computing min/max over valid items and normalizing only selected values can work as:

1. First pass selects items and finds min/max.
2. Second pass normalizes only kept items without rereading cold metadata.
3. If multiple consumers need normalized values, they can share the result.

Handle empty sets and `min = max` per contract. Also verify floating-point error and operation order; changing summation order can shift least-significant bits.

## 9. How Do AoS, SoA, ECS, Batching, and SIMD Relate?

**Array of Structures (AoS)** groups fields per record. **Structure of Arrays (SoA)** groups values of each field into columns. In TypeScript, `Observation[]` is AoS **logically**; JavaScript does not guarantee objects lie contiguously like a C struct array. `Float64Array` guarantees contiguous numeric elements inside its backing buffer.

| Requirement | Representation to consider | Costs to watch |
| --- | --- | --- |
| Inspect full observation by ID | Original object/record | Per-object or index lookup |
| Compute one simple sum once | Direct source scan | Zero projection allocation |
| Many queries sharing a filter | Compact selected values | Filtering cost and rebuild on source change |
| Many queries needing varied fields | Selective indices or SoA columns | Indirect reads, column alignment |
| Running distinct algorithms per group | Partition/batch by group | Partitioning cost, output order |
| Scanning a few components across many entities | ECS with matching component layout | Entity, archetype, and mapping management |

**ECS (Entity–Component–System)** applies the same idea: a system may need only `Position` and `Velocity` rather than all entity fields. When entities are filtered out conditionally, building a compact active entity set ahead of repeated scans can shrink read paths. Yet grouping components, filtering, and archetype updates also cost work; "using ECS" does not automatically guarantee cache locality.

**Batch processing** can divide a compacted region into contiguous index ranges for batched execution, avoiding per-step metadata lookups. When multiple workers write shared memory, enforce non-overlapping partitions, synchronization, and publication rules. Never confuse batching with automatic thread safety.

**SIMD (Single Instruction, Multiple Data)** executes one operation across multiple numeric elements in vector lanes. Homogeneous, contiguous numeric columns generally favor certain forms of vectorization. Yet using `TypedArray` **does not guarantee** the JS engine emits SIMD; reduction dependencies and rounding rules must be verified whenever changing algorithms.

Choose structures around actual computations and access patterns, not buzzwords.

## 10. Projected Data, Snapshots, and Ownership

A compacted buffer does not automatically notice source updates. Whenever `quality` or `value` changes, projections derived from them can go **stale**.

### Version Checking at the Read Boundary

~~~ts
function requireCurrent(
  source: ObservationSnapshot,
  selected: CompactValues
): void {
  if (source.revision !== selected.sourceRevision) {
    throw new Error("Projection is stale and must be rebuilt");
  }
}

requireCurrent(snapshot, compact);
~~~

This is a **conventional version check**. It is reliable only if every relevant change to the snapshot increments the revision and nothing mutates data silently via a mutable reference. If source and projection live in separate services, also handle commits, late events, retries, and cross-store consistency rules.

Rules to make explicit:

- If `value` or `quality` changes, the compact projection must update or rebuild before queries requiring fresh data.
- If only `label`/`debugNote` changes and the projection ignores them, data-dependency-wise it may **not need** rebuilding; a global revision is conservative and can be replaced by dependency-scoped versions if needed.
- `Float64Array` **is mutable at runtime**. `Readonly<CompactValues>` does not protect buffer elements. Keep buffers inside an owning module and expose read-only APIs or copies across untrusted boundaries.
- `subarray()` creates a view sharing memory; `slice()` copies elements. Never hand overlapping writable views to uncoordinated tasks.
- A two-pass source filter is valid only if both passes observe **the exact same consistent snapshot**. Checking final count alone misses cases where values change while valid count happens to stay identical.
- If retaining both source and projection, account for live footprint and reclamation lifecycle of both.

### Trade-Off When Data Changes Frequently

Suppose a query series shares a projection, yet after every single query one element flips `quality`. Then the compact set must be rebuilt or patched continuously. Maintenance overhead can exceed read savings.

If the UI must reflect updates immediately, a direct query or atomically updated projection may fit better. If a dashboard permits eventual consistency, the projection can refresh in batches, provided it **publishes its timestamp/version** and stale versions are never used for decisions requiring exact up-to-date data.

## 11. Fair Benchmarking: Compare Equivalent Work, Include Preparation

A benchmark timing only `weightedCompact` after the buffer exists omits Approach B's key cost. Conversely, timing compaction followed by a single query when production runs hundreds hides reuse gains.

### Two Pipelines to Compare

~~~ts
function directQueries(
  source: ObservationSnapshot,
  queryWeights: readonly number[]
): number[] {
  return queryWeights.map((w) => weightedDirect(source.records, w));
}

function compactQueries(
  source: ObservationSnapshot,
  queryWeights: readonly number[]
): number[] {
  const prepared = selectValidValues(source);
  return queryWeights.map((w) => weightedCompact(prepared.values, w));
}

function assertSameValues(a: readonly number[], b: readonly number[]): void {
  if (a.length !== b.length) {
    throw new Error("Result lengths differ");
  }

  for (let i = 0; i < a.length; i++) {
    const x = a[i]!, y = b[i]!;
    const tolerance = 1e-12 * Math.max(1, Math.abs(x), Math.abs(y));
    if (!Number.isFinite(x) || !Number.isFinite(y) ||
        Math.abs(x - y) > tolerance) {
      throw new Error("Variants are not equivalent at index " + i);
    }
  }
}

const baseline = directQueries(snapshot, weights);
const optimized = compactQueries(snapshot, weights);
assertSameValues(baseline, optimized);
console.log(optimized); // [60, 120, 30]
~~~

The same functions can drive a benchmark. A minimal timing probe (not a scientific benchmark) in an environment with `performance.now()`:

~~~ts
// Warm up a few iterations to reduce JIT noise.
for (let i = 0; i < 10; i++) {
  directQueries(snapshot, weights);
  compactQueries(snapshot, weights);
}

const start = performance.now();
const resultA = directQueries(snapshot, weights);
const afterA = performance.now();
const resultB = compactQueries(snapshot, weights);
const afterB = performance.now();

assertSameValues(resultA, resultB);
console.log({
  directMs: afterA - start,
  compactIncludingBuildMs: afterB - afterA,
});
~~~

**Never draw performance conclusions from three sample rows!** At tiny scale, timer resolution, JIT, and allocation noise dominate. Serious verification requires many runs on sufficiently large datasets, median/percentile reporting, alternating run order to curb bias, and profiling memory, GC, and cache misses where supported.

### Experiment Matrix to Cover

| Experiment axis | Cases worth testing | Objective |
| --- | --- | --- |
| Scale `N` | 1,000; 100,000; 1,000,000; larger if appropriate | Identify working-set inflection points |
| Selectivity `p` | 1%; 10%; 50%; 100% | Does compaction actually shrink the dataset? |
| Query count `K` | 1; 5; 20; 100 | Find reuse required to break even |
| Record width | Minimal metadata vs. heavy metadata | Does it alter object access behavior? |
| Source update rate | Almost static; changes every 10 queries; every query | Rebuild/invalidation overhead |
| Source storage format | `Object[]`; pre-normalized numeric columns | Avoid attributing type-conversion gains solely to compaction |
| Prep strategy | Count+fill; dynamic array then convert; index list | Compare allocations and locality |
| Arithmetic policy | Same formula and summation order | Keep comparisons semantically valid |

Preserve **identical business outputs**, query counts, and inputs across variants. When floating-point tolerance is allowed, document it and explain why.

### Timing Breakdowns to Report Separately

- Source validation/normalization time (if mandatory for both variants).
- Selection and compact-buffer allocation time.
- Time to execute `K` queries.
- Projection rebuild time after updates.
- Total end-to-end time and live memory footprint.

When comparing isolated parts, clearly state whether they are included in totals. Never compare an isolated scan over a prebuilt buffer against another variant's full JSON-to-result pipeline.

## 12. Cases Where Adding a Pass Is Not Worthwhile

| Situation | Why prefer the simpler approach or measure carefully? |
| --- | --- |
| Only one sum is needed | Filtering and compacting can add useless reads, allocations, and copies |
| Selectivity near 100% | Compacted buffer has nearly as many elements as the source |
| Tiny source already fitting in cache | Projection overhead can dominate |
| Each query uses a different filter | Same compacted subset cannot be reused |
| Values/statuses mutate after every query | Continuous projection rebuilds or updates |
| Task needs full metadata per record | Compacting one numeric column omits needed fields |
| Random ID lookups for few items | Indexing and direct lookup are more appropriate |
| Bound by network/DB or another algorithm | CPU memory optimization may not move end-to-end metrics |
| Hard to guarantee snapshot consistency | Stale projection bugs outweigh speedups |

If software must explain results back to individual records, dropping IDs during compaction loses traceability. You must then retain mappings, use indices, or narrow the API contract to aggregate stats — contractual choices you cannot drop arbitrarily for speed.

## 13. Applied Exercises

**Exercise 1 — Count work, not just loops.** With `N = 1,000,000`, `p = 10%`, and `K = 20`, calculate how many `quality` checks direct scanning performs versus count+fill. Calculate how many compacted elements are scanned across 20 queries. *Check answer:* 20 million source checks vs. 2 million source checks plus 100 thousand copies; 2 million compacted element reads. Note these are not cache misses.

**Exercise 2 — Single query.** When `K = 1` and `p = 100%`, recommend which variant serves as baseline. Name at least three extra costs compaction pays, and a rare case where you might still consider it.

**Exercise 3 — Compare three strategies.** Using the `Observation` data from Section 3, write three variants: direct scan, filter into `Float64Array`, and filter into indices. Compute results for weights `1`, `2`, `0.5` and verify all return `[60, 120, 30]`.

**Exercise 4 — When metadata becomes necessary.** If a new query must also return the `id` of top-contributing observations, is a `value`-only buffer enough? Choose between adding an aligned ID column or storing snapshot indices; explain memory cost and stale-index risks.

**Exercise 5 — Source changes between passes.** Right after `selectValidValues` finishes counting, another thread flips record `id=102` from rejected to valid. Describe possible failure modes, why the final count check is insufficient, and how snapshot or ownership design prevents the bug.

**Exercise 6 — Break-even benchmark design.** Measure `K = 1, 5, 20, 100` across selectivities 1%, 10%, 50%, 100% with identical inputs and formulas. Report compaction build time, query time, total time, memory, and variance. Which outcomes would lead you to reject compaction?

**Exercise 7 — ECS and batching.** A `MovementSystem` processes only `active` entities with Position/Velocity columns. Compare checking `active` every tick against maintaining a compacted active-entity list for scanning. Analyze the cost when entities flip active/inactive constantly and how to update mappings to avoid writing to the wrong entity.

## Takeaways

**More scan passes are not automatically slower, and smaller passes are not automatically faster.** Optimize **total read, compute, allocation, conversion, and synchronization cost** on your actual workload. When a filter condition serves many operations and selectivity is low, adding a prep pass can create a small, contiguous working set favorable to caches, batching, or SIMD in suitable runtimes.

Start by **stating contracts and preserving correctness**, then compare a single-pass baseline against a multi-phase design over identical data. Keep compacted projections only when measured gains outweigh build, maintenance, and staleness risks. That is Data Oriented Programming thinking: organize data around how it **is used**, rather than optimizing source-code line or loop counts.
