# Combining Local Results with the Right Aggregation Operation

## Goals and Context

In the **Concurrent Processing** chapter of **Data Oriented Programming**, splitting data into batches for independent workers solves only **half the problem**. The other half is **combining local results** into a final output that is correct, stable, and verifiable.

Suppose eight workers each compute record counts, sums, averages, maximums, or per-customer statistics over their slice of data. You can sum local sums; however, **you cannot blindly average worker averages**, add distinct counts across overlapping sets, or take the median of medians. A flawed merge operation can return plausible-looking numbers—even very quickly—that are factually wrong.

A data-centric design must explicitly define the **local result type**, **merge operation**, **empty identity element**, **algebraic properties**, **source revision**, and **retry rules** when a worker fails.

After this lesson, you will be able to:

1. Distinguish **partition/map**, **partial aggregation**, **merge/reduce**, and **finalization** in a concurrent pipeline.
2. Select merge operations based on **associativity**, **commutativity when required**, **identity elements**, and domain invariants.
3. Design partial results carrying sufficient information for **sum, count, min/max, average, group-by**, and variance statistics.
4. Explain why **median, distinct count, top-k, string concatenation, and floating-point sums** need additional rules.
5. Organize workers with explicit memory ownership, non-overlapping batches, and version-tagged results.
6. Prevent **double-merging after retries**, missing batches, out-of-order arrivals, partial failures, and non-determinism.
7. Measure the total cost of **partitioning + parallel work + result transfer + merge**, rather than measuring worker loops in isolation.

> **Context:** examples use TypeScript and sensor measurements to focus on aggregation mechanics. `value` is a finite measurement, **not currency or financial metrics**. Floating-point additions in JavaScript follow IEEE 754 rounding rules; mathematical "associativity" does not guarantee **bit-identical outputs** when addition order changes.

## 1. Pipeline: One Data Source, Many Parts, One Result

A typical pipeline:

~~~mermaid
flowchart TD
    S["Versioned source data snapshot"] --> P["Split into partitions/chunks"]
    P --> A["Worker A: local aggregation"]
    P --> B["Worker B: local aggregation"]
    P --> C["Worker C: local aggregation"]
    A --> M["Reducer: validate and merge partials"]
    B --> M
    C --> M
    M --> F["Finalize: DTO / report"]
~~~

Each stage has a distinct responsibility:

| Stage | Input | Output | What must be guaranteed |
|---|---|---|---|
| **Partition** | Source snapshot | Chunks with clear IDs and boundaries | No dropped items, no unintended double-counting |
| **Map / local fold** | One chunk | Partial summary | Never mutate another worker's data; follow same schema |
| **Transfer** | Partial summary + metadata | Result delivered to reducer | Track chunk ID, revision, retries |
| **Merge / reduce** | Multiple partials | Combined summary | Valid merge operation; never apply same chunk twice |
| **Finalize** | Internal summary | User-facing values | Handle empty sets, units, division, and formatting |

Here, a **partial summary** can be tiny compared to the input chunk: a batch of millions of numbers may return only `count`, `sum`, `min`, and `max`. This minimizes data transferred to the reducer. However, not every metric has a small summary that preserves **exact accuracy**.

### Running Example Dataset

Consider six validated records with unique IDs:

| ID | Sensor | Value |
|---|---|---:|
| R-01 | A | 10 |
| R-02 | B | 4 |
| R-03 | A | 20 |
| R-04 | A | 30 |
| R-05 | B | 6 |
| R-06 | A | 40 |

Split into two three-record chunks:

- **Chunk 0:** A has `10, 20`; B has `4`.
- **Chunk 1:** A has `30, 40`; B has `6`.

Correct final result:

| Sensor | Count | Sum | Min | Max | Mean |
|---|---:|---:|---:|---:|---:|
| A | 4 | 100 | 10 | 40 | 25 |
| B | 2 | 10 | 4 | 6 | 5 |
| **Overall** | **6** | **110** | **4** | **40** | **110/6 ≈ 18.3333** |

Simply sum chunk sums and divide at the end; never compute an "overall mean" directly from local means while ignoring element counts.

## 2. A Valid Merge Operation Is an Algebraic Contract

Denote combining two summaries as `⊕`. To freely combine groups without changing **mathematical meaning**, we typically want:

**Associativity**

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c).
\]

When the merge is associative, we can combine in a binary tree, fold incrementally as workers finish, or group partials hierarchically. This property is essential when worker counts and completion order vary.

**Identity Element**

\[
a \oplus e = e \oplus a = a.
\]

`e` represents "no data yet." This allows the reducer to initialize from an empty accumulator and gracefully handle empty chunks.

**Commutativity — When Order-Independent Merging Is Needed**

\[
a \oplus b = b \oplus a.
\]

Commutativity helps if the reducer merges partials in arbitrary completion order. **Not every valid merge is commutative.** Ordered string concatenation is associative, yet `"AB"` differs from `"BA"`; if order carries meaning, store indices and merge in defined order.

An associative merge operation with an identity element is often described as a **monoid**. You do not need that term in public APIs, yet understanding why it works makes multi-branch reduction easy to design.

| Problem | Local summary | Merge operation | Notes |
|---|---|---|---|
| Element count | `count` | Add | Must prevent double-counting; watch integer limits |
| Numeric sum | `sum` | Add | Floats are not bitwise associative |
| Minimum/maximum | `min/max` | Take min/max | Empty set needs explicit representation or internal sentinel |
| Mean / average | `count, sum` | Add each field | Divide `sum/count` only during finalization |
| Group counts | `Map<key, count>` | Union keys, add counts | Canonicalize keys and handle duplicates |
| Histogram | Array of bin counts | Add bin-by-bin | Every worker must share identical bin boundaries |
| Distinct elements | `Set<id>` | Set union | Exact, though memory can grow large |
| Ordered list assembly | Chunk + sequence index | Concatenate by index | Not inherently commutative |
| Variance moments | `count, mean, M2` | Statistical moment merge | Never average variances directly |

**Be careful with "addition is associative":** that holds for ideal mathematical real numbers and non-overflowing integers. With JavaScript `number`, floating-point addition rounds; changing merge order can flip low-order bits. Currency or huge counts require dedicated numeric type contracts.

## 3. The Easiest Merge Operations to Get Wrong

### 3.1. The Mean of Means Is Not Always Right

Chunk A has `[10, 20, 30]`, mean `20`. Chunk B has `[100]`, mean `100`.

Computing:

\[
\frac{20+100}{2}=60
\]

is wrong. The true mean of all four numbers is:

\[
\frac{10+20+30+100}{4}=40.
\]

The right way is storing `(count, sum)`:

~~~text
A: count = 3, sum = 60
B: count = 1, sum = 100

Merge: count = 4, sum = 160
Finalize: mean = 160 / 4 = 40
~~~

If per-chunk means were already computed, a **count-weighted mean** works; keeping `sum/count` is usually simpler to verify and more flexible when total sums are also needed.

### 3.2. Never Add Distinct Counts Across Overlapping Chunks

Chunk A contains IDs `{X, Y}`; chunk B contains `{Y, Z}`. Adding `2 + 2 = 4` is wrong because the union has only **3** distinct elements.

For exact distinct counts across potentially overlapping chunks, union `Set`s and take the resulting size, though memory scales with unique IDs. If using an approximate structure like a *cardinality sketch*, pick an algorithm with a **valid merge operation and documented error bounds**; never arbitrarily add two estimates.

Only when partitions are guaranteed **disjoint on the counted key** can partial distinct counts be summed directly under that contract.

### 3.3. The Median of Medians Is Not the Global Median

Chunk A is `[1, 2, 3, 4, 5]`, median `3`; chunk B is `[100]`, median `100`. The median of the two medians under the even-count rule is `(3+100)/2 = 51.5`. The true median of the six sorted values is `(3+4)/2 = 3.5`.

Medians and percentiles generally require **value distributions**, sufficient sorted detail, or mergeable approximate quantile sketches. A single median scalar lacks the information needed to recover the union's median.

### 3.4. Concatenating by Completion Time Can Alter Meaning

If chunk 0 contains `[A, B]` and chunk 1 contains `[C, D]`, concatenating in worker completion order can yield `[C, D, A, B]`. List concatenation may still be valid if only a bag/set is required, yet wrong if the API promises source order.

**Solution:** attach `chunkIndex` or `offset`, verify zero gaps/duplicates, and concatenate in source order. Never confuse "associative merge" with "order-insensitive merge."

## 4. Partition Correctly Before Parallelizing

A good reducer cannot rescue a broken partitioner.

**Batch partitioning invariants** for our example:

- Every accepted record appears **exactly once** across chunks (if domain rules forbid double-counting).
- Chunks carry explicit `index` values; no two distinct chunks share the same job identity.
- All chunks belong to the **same source snapshot and revision**.
- Workers never mutate another worker's chunk contents.
- Never merge summaries from datasets whose meaning changed without versioning rules.
- If order matters, preserve index ranges or ordering keys.

### Data Model and Pre-Partition Validation

~~~ts
type Reading = Readonly<{
  readingId: string;
  sensorId: string;
  value: number;
}>;

type ReadingSnapshot = Readonly<{
  revision: number;
  readings: readonly Reading[];
}>;

const source: ReadingSnapshot = {
  revision: 7,
  readings: [
    { readingId: "R-01", sensorId: "A", value: 10 },
    { readingId: "R-02", sensorId: "B", value: 4 },
    { readingId: "R-03", sensorId: "A", value: 20 },
    { readingId: "R-04", sensorId: "A", value: 30 },
    { readingId: "R-05", sensorId: "B", value: 6 },
    { readingId: "R-06", sensorId: "A", value: 40 },
  ],
};

function validateSnapshot(data: ReadingSnapshot): void {
  if (!Number.isSafeInteger(data.revision) || data.revision <= 0) {
    throw new Error("revision must be a positive safe integer");
  }

  const seen = new Set<string>();
  for (const reading of data.readings) {
    if (!reading.readingId || !reading.sensorId ||
        typeof reading.readingId !== "string" ||
        typeof reading.sensorId !== "string") {
      throw new Error("Invalid data ID");
    }
    if (!Number.isFinite(reading.value)) {
      throw new Error("Measurement value must be finite");
    }
    if (seen.has(reading.readingId)) {
      throw new Error("Duplicate readingId: " + reading.readingId);
    }
    seen.add(reading.readingId);
  }
}

function partition<T>(
  values: readonly T[],
  chunkSize: number
): readonly (readonly T[])[] {
  if (!Number.isSafeInteger(chunkSize) || chunkSize <= 0) {
    throw new Error("chunkSize must be a positive integer");
  }
  const result: T[][] = [];
  for (let start = 0; start < values.length; start += chunkSize) {
    result.push(values.slice(start, start + chunkSize));
  }
  return result;
}

validateSnapshot(source);
const chunks = partition(source.readings, 3);
console.log(chunks.map((chunk) => chunk.length)); // [3, 3]
~~~

`slice` creates new chunk arrays while still sharing references to the inner `Reading` objects. Those objects must genuinely be treated as **immutable** over the computation lifetime; `Readonly` checks only at the TypeScript level. Across separate worker processes, data may be serialized or copied across the Worker boundary. With `SharedArrayBuffer`, shared views require real write-ownership rules and synchronization.

`validateSnapshot` here verifies unique IDs **across the whole dataset before partitioning**. In large streaming or distributed datasets, a global check can consume too much memory; instead use **idempotency keys/unique constraints, key-based partitioning, or stateful deduplication** at appropriate boundaries. A reducer receiving only `count/sum` **cannot detect by itself** that two chunks counted the same record.

## 5. Designing a Partial Type Rich Enough for Multi-Level Merging

We want per-`sensorId` statistics containing `count`, `sum`, `min`, and `max`. Do not place `mean` in the partial as a directly addable field.

~~~ts
type Stats = Readonly<{
  count: number;
  sum: number;
  min: number;
  max: number;
}>;

type GroupStats = ReadonlyMap<string, Stats>;

function emptyStats(): Stats {
  return {
    count: 0,
    sum: 0,
    min: Infinity,
    max: -Infinity,
  };
}

function addValue(previous: Stats, value: number): Stats {
  if (!Number.isFinite(value)) {
    throw new Error("Non-finite value");
  }
  const count = previous.count + 1;
  const sum = previous.sum + value;

  if (!Number.isSafeInteger(count) || !Number.isFinite(sum)) {
    throw new Error("Numeric range overflow");
  }

  return {
    count,
    sum,
    min: Math.min(previous.min, value),
    max: Math.max(previous.max, value),
  };
}

function mergeStats(a: Stats, b: Stats): Stats {
  const count = a.count + b.count;
  const sum = a.sum + b.sum;

  if (!Number.isSafeInteger(count) || !Number.isFinite(sum)) {
    throw new Error("Numeric range overflow during merge");
  }

  return {
    count,
    sum,
    min: Math.min(a.min, b.min),
    max: Math.max(a.max, b.max),
  };
}
~~~

`emptyStats()` serves as the **internal identity element**: `count = 0` and `sum = 0`, while `min = +Infinity` and `max = -Infinity` ensure merging an empty summary leaves min/max unchanged.

**Never serialize this internal state directly to JSON.** In JavaScript, `JSON.stringify` converts `Infinity` to `null`, losing semantics. Before emitting DTOs, map `count = 0` to an explicitly typed empty result.

Additions here use `number` to support floating-point data. `Number.isFinite` catches overflow past finite range, yet **does not prevent rounding loss**. For very large counts, `count` summation requires `BigInt` or explicit contract bounds.

### Folding One Chunk

~~~ts
function aggregateChunk(chunk: readonly Reading[]): GroupStats {
  const bySensor = new Map<string, Stats>();

  for (const reading of chunk) {
    if (!Number.isFinite(reading.value)) {
      throw new Error("Invalid measurement value");
    }
    const previous = bySensor.get(reading.sensorId) ?? emptyStats();
    bySensor.set(
      reading.sensorId,
      addValue(previous, reading.value)
    );
  }

  return bySensor;
}
~~~

`aggregateChunk` uses a mutable `Map` **locally inside the worker** to avoid sharing mutable state. Each record is folded once; the result is returned under a `ReadonlyMap` interface. Across untrusted boundaries, clone or serialize when passing results.

### Merging Two Group Summaries Without Mutating Inputs

~~~ts
function mergeGroups(left: GroupStats, right: GroupStats): GroupStats {
  const result = new Map<string, Stats>(left);

  for (const [sensorId, next] of right) {
    const previous = result.get(sensorId) ?? emptyStats();
    result.set(sensorId, mergeStats(previous, next));
  }

  return result;
}

type SensorSummary = Readonly<{
  sensorId: string;
  count: number;
  sum: number;
  min: number;
  max: number;
  mean: number;
}>;

function finalizeGroups(groups: GroupStats): readonly SensorSummary[] {
  return [...groups.entries()]
    .sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)
    .map(([sensorId, stats]) => {
      if (stats.count <= 0) {
        throw new Error("Cannot export an empty group as a metric");
      }

      return {
        sensorId,
        count: stats.count,
        sum: stats.sum,
        min: stats.min,
        max: stats.max,
        mean: stats.sum / stats.count,
      };
    });
}

const partial0 = aggregateChunk(chunks[0]!);
const partial1 = aggregateChunk(chunks[1]!);
const combined = mergeGroups(partial0, partial1);

console.log(finalizeGroups(combined));
/*
[
  { sensorId: "A", count: 4, sum: 100, min: 10, max: 40, mean: 25 },
  { sensorId: "B", count: 2, sum: 10, min: 4, max: 6, mean: 5 }
]
*/
~~~

`mergeGroups` allocates a new `Map` and stores merged `Stats` without modifying either worker's map. Copying maps is clear for illustration; with very large group counts, **a single reducer exclusively owning a mutable map** can avoid reallocating maps on every merge, provided readers never inspect intermediate states.

**Distinguish two empty cases:** an empty chunk returns an empty `Map` and leaves merges unchanged; an entry with `count = 0` is not a valid output group in this example. An empty source dataset returns an empty summary list rather than `NaN` or `Infinity`.

## 6. Local Results Need Metadata for Safe Merging

In concurrent systems, worker partials can arrive **out of order**, be resent after timeouts, or belong to a stale snapshot. Therefore, attach job metadata.

~~~ts
type PartialResult = Readonly<{
  sourceRevision: number;
  chunkIndex: number;
  groups: GroupStats;
}>;

function createPartial(
  snapshotRevision: number,
  chunkIndex: number,
  chunk: readonly Reading[]
): PartialResult {
  return {
    sourceRevision: snapshotRevision,
    chunkIndex,
    groups: aggregateChunk(chunk),
  };
}

function combinePartials(
  partials: readonly PartialResult[],
  expectedChunkCount: number,
  expectedRevision: number
): GroupStats {
  if (!Number.isSafeInteger(expectedChunkCount) ||
      expectedChunkCount < 0) {
    throw new Error("Invalid expected chunk count");
  }
  if (partials.length !== expectedChunkCount) {
    throw new Error("Missing or extra chunk results");
  }

  const ordered = [...partials]
    .sort((a, b) => a.chunkIndex - b.chunkIndex);

  for (let i = 0; i < ordered.length; i++) {
    const result = ordered[i]!;
    if (result.sourceRevision !== expectedRevision ||
        result.chunkIndex !== i) {
      throw new Error("Duplicate, missing, or wrong-revision chunk");
    }
  }

  let merged: GroupStats = new Map<string, Stats>();
  for (const partial of ordered) {
    merged = mergeGroups(merged, partial.groups);
  }
  return merged;
}

const parts = chunks.map((chunk, index) =>
  createPartial(source.revision, index, chunk)
);

// Simulate worker 1 returning before worker 0.
const reverseArrival = [...parts].reverse();
const safeResult = combinePartials(
  reverseArrival,
  chunks.length,
  source.revision
);

console.log(finalizeGroups(safeResult).map((x) => [x.sensorId, x.sum]));
// [["A", 100], ["B", 10]]
~~~

`combinePartials` verifies exactly one result per `chunkIndex` from `0` to `expectedChunkCount - 1`, all matching `sourceRevision`. It also **sorts deterministically** before merging, making reduction order explicit, though this alone does not guarantee bitwise-identical floating-point results across different platforms.

**Limitations of this check:** metadata does not prove a worker actually processed the chunk contents faithfully. In production, maintain an authoritative `(jobId, sourceRevision, chunkIndex) → range/checksum` mapping, enforce integrity, and reject results from other jobs. Checking final total count alone also cannot catch one ID being counted twice while another is skipped.

### Never Merge One Partial Twice

Addition is not **idempotent**:

\[
a \oplus a \ne a
\]

when `a` has non-zero count/sum. Thus, a worker timing out and delivering its partial after a retry has already fired is dangerous. The reducer must **commit at most one accepted result per chunk key**; if two differing payloads arrive for the same key, investigate the conflict instead of picking arbitrarily.

An in-memory `chunkKey → partial` map in the reducer deduplicates retried deliveries. In pipelines requiring durability across restarts, merged state and completed chunk markers must be persisted/recovered atomically to prevent double-counting after a crash.

## 7. Running Multiple Workers: I/O Concurrency vs. CPU Parallelism

An architectural split of responsibilities:

~~~text
Main/coordinator:
  - Pin snapshot and partition chunks
  - Dispatch tasks with jobId, revision, chunkIndex
  - Bound in-flight chunks
  - Collect partials and verify identity metadata
  - Merge then finalize after all chunks arrive

Worker:
  - Read only assigned chunk data
  - Compute partial using local state
  - Return partial + metadata
  - Never mutate a shared accumulator directly
~~~

TypeScript can express a worker pool interface:

~~~ts
interface ChunkWorkerPool {
  // Real implementations must enforce queuing and concurrency limits.
  execute(
    revision: number,
    chunkIndex: number,
    chunk: readonly Reading[]
  ): Promise<PartialResult>;
}

async function aggregateWithPool(
  snapshot: ReadingSnapshot,
  chunkSize: number,
  pool: ChunkWorkerPool
): Promise<readonly SensorSummary[]> {
  validateSnapshot(snapshot);
  const split = partition(snapshot.readings, chunkSize);

  // Only safe when pool.execute bounds in-flight work itself.
  const results = await Promise.all(
    split.map((chunk, chunkIndex) =>
      pool.execute(snapshot.revision, chunkIndex, chunk)
    )
  );

  const merged = combinePartials(
    results, split.length, snapshot.revision
  );
  return finalizeGroups(merged);
}
~~~

**`Promise.all` does not create extra CPU cores.** If `pool.execute` simply runs a synchronous function on the same JavaScript event loop, you get zero multi-core CPU parallelism. True CPU-bound parallelism requires **Web Workers, Node.js Worker Threads, child processes, or a multi-core runtime**, bringing data-transfer, worker-startup, queueing, and synchronization costs.

The function above intentionally delegates **bounding in-flight tasks** to the pool. Creating tens of thousands of promises and pushing every chunk simultaneously without limits can exhaust RAM. A pool needs bounded queues, backpressure, and timeouts/retries; chunk size must justify dispatch cost.

A **sequential adapter for contract testing** that does not pretend to parallelize CPU work:

~~~ts
const localPool: ChunkWorkerPool = {
  async execute(revision, chunkIndex, chunk) {
    return createPartial(revision, chunkIndex, chunk);
  },
};

// In environments with top-level await:
// const summaries = await aggregateWithPool(source, 3, localPool);
// console.log(summaries);
~~~

Separating the `ChunkWorkerPool` port from merging allows swapping the real executor for a test double while verifying identical input/output contracts.

## 8. Variance Aggregation: Retain Enough Intermediate Statistics

Variance is a classic case where **averaging local variances** is usually wrong. A numerically better approach than computing `sum(x²) - sum(x)²/n` directly on closely clustered large values is **Welford's algorithm** per chunk paired with a statistical merge formula.

Represent each group by:

- `count = n`;
- `mean`, the group average;
- `M2 = Σ(x - mean)²`, the sum of squared deviations from the group mean.

Given two groups A and B with counts `n_A, n_B`, means `μ_A, μ_B`, and `M2_A, M2_B`, let `δ = μ_B - μ_A` and `n = n_A + n_B`:

\[
\mu = \mu_A + \delta \frac{n_B}{n}
\]

\[
M2 = M2_A + M2_B +
\delta^2 \frac{n_A n_B}{n}.
\]

When `n = 0`, the empty group is the identity element. **Population** variance is `M2/n` for `n > 0`; **sample** variance is `M2/(n-1)` for `n > 1`. Never mix the two definitions.

~~~ts
type Moments = Readonly<{
  count: number;
  mean: number;
  m2: number;
}>;

function emptyMoments(): Moments {
  return { count: 0, mean: 0, m2: 0 };
}

function addMoment(current: Moments, value: number): Moments {
  if (!Number.isFinite(value)) {
    throw new Error("Non-finite value");
  }
  const count = current.count + 1;
  if (!Number.isSafeInteger(count)) {
    throw new Error("Element count exceeded limit");
  }

  const delta = value - current.mean;
  const mean = current.mean + delta / count;
  const delta2 = value - mean;
  const m2 = current.m2 + delta * delta2;

  if (!Number.isFinite(mean) || !Number.isFinite(m2)) {
    throw new Error("Statistics exceeded finite range");
  }
  return { count, mean, m2 };
}

function momentsOf(values: readonly number[]): Moments {
  return values.reduce(addMoment, emptyMoments());
}

function mergeMoments(a: Moments, b: Moments): Moments {
  if (a.count === 0) return b;
  if (b.count === 0) return a;

  const count = a.count + b.count;
  if (!Number.isSafeInteger(count)) {
    throw new Error("Element count exceeded limit");
  }

  const delta = b.mean - a.mean;
  const mean = a.mean + delta * (b.count / count);
  const m2 = a.m2 + b.m2 +
    delta * delta * (a.count * (b.count / count));

  if (!Number.isFinite(mean) || !Number.isFinite(m2)) {
    throw new Error("Statistics exceeded finite range");
  }
  return { count, mean, m2 };
}

function populationVariance(moments: Moments): number | null {
  if (moments.count === 0) return null;
  // Tiny rounding errors can push m2 slightly below 0.
  return Math.max(0, moments.m2) / moments.count;
}

const aMoments = momentsOf([2, 4, 4, 4]);
const bMoments = momentsOf([5, 5, 7, 9]);
const mergedMoments = mergeMoments(aMoments, bMoments);

console.log(mergedMoments.count); // 8
console.log(mergedMoments.mean);  // 5
console.log(mergedMoments.m2);    // 32 (in this example)
console.log(populationVariance(mergedMoments)); // 4
~~~

This floating-point algorithm is **more stable in many cases**, though not an absolute exactness guarantee under extreme inputs. For strict statistical requirements, test numerical error, overflow, missing-value semantics, partitioning, and merge order. Significantly negative `M2` must not be masked by `Math.max(0, ...)`; treat it as an error or define explicit arithmetic policy.

Storing `(count, mean, M2)` enables merging statistics without retaining all raw measurements in the reducer, illustrating a general rule: **design partial types to match finalization needs, not just whatever is easiest for one worker to compute**.

## 9. Group-By, Histograms, Max, and Top-K Need Dedicated Contracts

### Group-By

`Map<sensorId, Stats>` in Section 5 is a **group-by followed by reduce**. Each worker builds a per-group Map, and the reducer unions keys and merges `Stats` per key.

Costs can grow if there are very many groups. If one group dominates (**skewed key**), a reducer can become hot, hold oversized maps, or receive many partials for the same key. Key partitioning can cut transfer size, provided one group does not overload a single worker without secondary split/merge support.

Group keys must share identical semantics across workers: are `"A"` and `"a"` the same group? Is whitespace trimmed? Never normalize keys ad hoc in ways that collapse distinct identities.

### Histograms

A histogram stores `counts[i]` over defined value intervals. Two histograms can only merge by bin-wise addition when they share:

- The **exact same bin count and bin boundaries**;
- The same open/closed interval rules (e.g., `[a,b)`);
- The same units of measurement;
- The same handling of out-of-range or missing values.

If one worker uses `[0,10)` and another uses `[0,5)`, adding elements at the same array index produces nonsense. Histogram configuration should live in the partial schema/metadata, not implicitly inside worker code.

### Min/Max and Ties

For just the smallest/largest number, `Math.min`/`Math.max` suffices within valid numeric ranges. If you must return the **ID of the record achieving the max**, you need a tie-breaking policy.

For example, define a deterministic selection rule: prefer larger `value`; on ties, prefer lexicographically smaller `readingId`. Multi-branch merges then apply the identical tie-breaker instead of nondeterministically keeping "whichever arrived first."

### Top-K

To return the **k largest values**, each worker tracks its local top-k, and the reducer takes the union of candidates and selects top-k again using the **same total ordering** (descending value, ascending ID on ties). For non-overlapping chunks, any element outside a chunk's local top-k generally cannot make the global top-k, reducing data transfer.

Consistency requires uniform definitions of `k`, tie-breaking, identity keys, and duplicate handling. If the contract asks for **all records tied at rank k**, keeping strictly `k` local candidates can drop tied items; adjust the contract or expand candidate retention.

### Medians and Percentiles

Local medians cannot be merged by addition or taking the median of medians. For **exact** results, merge sorted streams or carry sufficient quantile distribution state to determine global ranks. When **approximations** are acceptable, use a mergeable sketch with well-defined error properties and validate on representative data.

## 10. Floating Point, Merge Order, and Determinism

IEEE 754 floating-point addition is generally **not strictly associative**:

~~~ts
const left = (1e16 + -1e16) + 1;
const right = 1e16 + (-1e16 + 1);

console.log(left);  // 1
console.log(right); // 0 (1 rounds away when added to -1e16)
~~~

Consequently:

- Two different parallel schedules can induce different summation orders, yielding close totals that differ in low-order bits.
- Tree reduction can differ from sequential `reduce`, even though both implement ideal addition accurately.
- Sorting chunks by fixed index **fixes partial merge order**, yet local summations also require deterministic order and consistent arithmetic environments if bitwise reproducibility is required.
- For floats, **pairwise summation**, *compensated summation*, and error testing can reduce drift across many cases without guaranteeing absolute exactness.
- Never assert strict `===` between floating-point sums when the contract permits small rounding drift; define domain-grounded tolerances. For money, never substitute tolerances for proper integer/decimal types.

### Currency or Large Counts

For money with a defined smallest unit (e.g., VND in an integer-unit contract), use **overflow-checked integers** or `BigInt` beyond `Number.MAX_SAFE_INTEGER`. `BigInt` cannot mix directly with `number` in arithmetic and does not serialize via default `JSON.stringify`; specify serialization policies (such as decimal strings).

Exact addition over **non-overflowing integers** merges identically regardless of order. However, "non-overflowing" is part of the contract, not something to ignore on fixed-width integer platforms.

### Do You Need Bitwise Reproducibility?

Not every report needs bitwise determinism. Small float differences may be fine if business decisions stay unchanged and tolerances are specified and measured. Conversely, lockstep simulations, audits, or strict snapshot tests may demand **fixed reduction order** or higher-precision numeric designs.

**Choose your determinism level before designing the scheduler**, rather than patching flaky tests afterward.

## 11. Safe Workers: Prefer Local Results Then Merge

A common anti-pattern has every worker **add directly into one shared sum variable**.

~~~text
Shared total = 0

Worker A reads total = 0
Worker B reads total = 0
Worker A adds 10 and writes 10
Worker B adds 20 and writes 20

Result = 20 instead of 30 without synchronization.
~~~

This is a **lost update**. Hardware cache coherence does not make a language's ordinary read–modify–write atomic.

An easier-to-verify pattern:

~~~text
Worker A owns only localSumA → 10
Worker B owns only localSumB → 20

After barrier/await:
Reducer owns total → 10 + 20 = 30
~~~

Key protections:

- Each worker keeps **local result storage** or returns immutable summary objects to the coordinator.
- Source data stays unmodified while workers read, or every worker reads a consistent snapshot/revision.
- During merging, no worker continues mutating a submitted partial.
- The reducer has a single write owner on its accumulator if merging mutably.
- When passing buffers between Workers, distinguish **copy/transfer** from **`SharedArrayBuffer`**; never share overlapping mutable views without synchronization.
- On multi-core CPUs, even writing **two separate variables** on the same cache line causes **false sharing**, hurting performance. Keeping per-worker buffers and merging at the end reduces contention.

### Should Atomics Be Used for Every Sum?

In JavaScript, `Atomics.add` supports atomic updates on eligible integer typed arrays backed by shared buffers. It **is not** a tool for summing `Float64Array` elements directly.

Atomic counters work for certain metrics, yet millions of atomic operations on one location cause heavy contention. For large sums or histograms, **per-worker local accumulation** followed by a final merge is usually worth testing first. For multi-bin histograms, still check hot bins, memory bandwidth, and false sharing.

**The goal is not forbidding all mutable state.** A worker-private `Map` or chunk-private `Float64Array` can be updated in-place safely because only one owner writes to it. Safety comes from **ownership and publication boundaries**, not from `readonly` syntax alone.

## 12. Retries, Partial Failures, and Merge-Once Semantics

Distributing work routinely leads to three failure modes:

1. A worker finishes, but its result message to the reducer is lost.
2. A worker is slow past a timeout, so the coordinator re-dispatches the same chunk to another worker.
3. Most chunks succeed while one fails and needs an individual retry.

If the reducer adds both **the first delivery** and **the retry delivery**, counts and sums inflate. If the reducer checks only "expected result count" and accepts two results for one chunk while missing another, the output is still wrong.

### Job Identity Keys

A key might include:

~~~text
jobId
sourceRevision
chunkIndex
chunkRange or chunkHash (per contract)
aggregationVersion (algorithm/schema version)
~~~

Results sharing the same key must represent the **same logical work unit**. Upon receiving a duplicate key, the reducer must ignore the repeat rather than applying its addition again. If payloads differ for the same key, treat it as a conflict to investigate—never silently pick the latest arrival.

In durable checkpointed pipelines, "mark chunk merged" and "update accumulator" must be atomic or idempotently reconstructible. Marking done before adding loses the chunk on crash; adding before marking risks double-counting on retry.

### When a Chunk Fails

Never publish a result as "complete" merely because 7/8 chunks succeeded, unless the API **explicitly reports incomplete status** and the contract allows partial results. Options:

- **Fail the whole job:** log the error and retry per policy.
- **Retry only the failed chunk:** retain verified partials from other chunks; prevent duplicates if reassigned.
- **Quarantine invalid records:** only if domain rules allow processing valid subsets; count drops and preserve an audit trail.
- **Stream progressive updates:** emit interim summaries labeled with `processedCount`, `expectedCount`, or watermarks; **never** present them as final totals.

For **time-window** aggregations, you also need event-time, late-event, and watermark rules. Computing "today's total" across two workers using different time zones or window boundaries cannot be fixed during merge.

## 13. Reducing Merge Count and Choosing a Reduction Shape

### Linear Merge

A single reducer folds `P` partials sequentially:

~~~text
acc = identity
for partial in partials:
    acc = merge(acc, partial)
~~~

This takes `P` sequential merge steps. For small numeric partials, cost is negligible. If partials are large `Map`s and every merge allocates a new map, allocation/copy cost can become significant.

### Tree Reduction

With `P = 8` partials, merge across three levels:

~~~text
Level 0: A  B  C  D  E  F  G  H
          \ /    \ /    \ /    \ /
Level 1:  AB     CD     EF     GH
            \    /        \    /
Level 2:     ABCD          EFGH
                  \        /
Level 3:           ABCDEFGH
~~~

Ideally, the sequential dependency depth of a balanced tree is `O(log P)`, provided merges at the same level run concurrently without contention. Total binary merges remain `P - 1`. Account for partial transfer, worker placement, object copies, and intermediate memory.

**Tree reduction may regroup operations only when the merge is associative under the contract.** For floats, changing grouping alters rounding. When determinism is required, fix the tree structure and order instead of letting completion timing dictate merge topology.

### Choosing Chunk Size and Worker Count

Chunks too small: excessive dispatch, serialization, partial creation, and merge overhead.

Chunks too large: fewer load-balancing opportunities, long tail on the last worker, higher latency and working-set memory.

More workers do not always speed things up due to CPU contention, memory bandwidth, cache pressure, GC, and transfer costs. Group-by keys can introduce **skew**, making chunks with identical record counts take vastly different times. Benchmark multiple chunk sizes and worker counts on **real data distributions**, not uniform toy datasets.

## 14. Measuring Performance and Accuracy End-to-End

Total time is not just worker execution time. A cost model:

\[
T_{\mathrm{total}}
=
T_{\mathrm{partition}}
+ T_{\mathrm{dispatch}}
+ T_{\mathrm{processing}}
+ T_{\mathrm{transfer}}
+ T_{\mathrm{merge}}
+ T_{\mathrm{finalize}}.
\]

When steps overlap or execute asynchronously, summation is an **analytical model**, not an exact wall-clock formula. Instrument timestamps for every phase.

| Metric | Meaning |
|---|---|
| Records/chunk and chunk count | Input shape and splitting granularity |
| Mean and p95/p99 per chunk | Load distribution and outlier chunks |
| Worker utilization, queue/in-flight | Saturation and backpressure |
| Serialize/transfer time | Cost of moving data across workers/processes |
| Merge duration and summary size | Is the reducer becoming a bottleneck? |
| Peak memory, allocations, and GC | Cost of partials and copies |
| Retry rate, duplicate results, missing chunks | Merge correctness under failure |
| Numerical drift vs. baseline | Accuracy after changing reduction order |
| Total throughput and p95 latency | End-to-end effectiveness for application SLAs |

### Benchmarking Procedure

1. **Define a correct sequential baseline:** scan one source snapshot and compute summaries under identical data rules.
2. **Representative datasets:** record counts, group counts, hot-group skew, mixed large/small floats, empty chunks, large payloads.
3. **Measure full pipeline costs:** source reading, validation, partitioning, dispatch, transfer, local aggregation, merge, and finalization.
4. **Vary scale and parallelism:** 1/2/4/8 workers as supported; tune chunks by record count and bytes.
5. **Warm up runtime and repeat runs:** never draw conclusions from a single run; report medians, quantiles, and variance.
6. **Verify correctness on every run:** group counts/sums/min/max, total counts, zero missing/duplicate chunks, float tolerance rules.
7. **Inject failure modes:** out-of-order worker responses, duplicate chunk retries, crash after commit, missing chunk, stale revision summary.
8. **Monitor operational overhead:** memory, GC, worker connection counts, and bandwidth; tune concurrency to avoid overload.

### A Simple Correctness Check

~~~ts
function expectEqualNumber(
  actual: number,
  expected: number,
  label: string
): void {
  const tolerance = 1e-12 *
    Math.max(1, Math.abs(actual), Math.abs(expected));

  if (!Number.isFinite(actual) ||
      Math.abs(actual - expected) > tolerance) {
    throw new Error(label + ": value mismatch");
  }
}

const oneChunk = aggregateChunk(source.readings);
const twoChunks = combinePartials(
  parts, chunks.length, source.revision
);

const direct = finalizeGroups(oneChunk);
const parallelStyle = finalizeGroups(twoChunks);

if (direct.length !== parallelStyle.length) {
  throw new Error("Group counts differ");
}

for (let i = 0; i < direct.length; i++) {
  const a = direct[i]!, b = parallelStyle[i]!;
  if (a.sensorId !== b.sensorId ||
      a.count !== b.count) {
    throw new Error("Group or count mismatch");
  }
  expectEqualNumber(a.sum, b.sum, "sum");
  expectEqualNumber(a.min, b.min, "min");
  expectEqualNumber(a.max, b.max, "max");
  expectEqualNumber(a.mean, b.mean, "mean");
}

console.log(parallelStyle.map((x) => [x.sensorId, x.count, x.sum]));
// [["A", 4, 100], ["B", 2, 10]]
~~~

The `1e-12` tolerance here is only for checking **small sample datasets**; for huge datasets or strict domain precision requirements, derive appropriate error bounds rather than copying this constant blindly.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unweighted average of local means | Biased when chunk sizes differ | Merge `sum/count` or weighted mean |
| Summing distinct counts across overlapping chunks | Overcounting duplicates | Deduplicate/Set or use a mergeable sketch |
| Median of medians | Incorrect global rank | Merge distributions or use appropriate quantile algorithms |
| Merging partials in arrival order when output is ordered | Output order shifts | Keep `chunkIndex`/offset and sort deterministically |
| Omitting an identity element | `NaN`, `Infinity`, or unclear crashes | Internal empty summary + explicit finalization |
| Merging a retried chunk twice | Inflated sum/count | Idempotency keys and merge-once enforcement in reducer |
| Dropping a chunk yet returning complete status | Silent missing data | Verify expected chunk list |
| Mixing partials from different source revisions | Inconsistent snapshot | Pin revision and validate metadata |
| Letting workers write one shared accumulator | Lost updates / contended atomics | Local results merged by an explicit owner |
| Believing `Readonly` freezes buffers | Aliases can still mutate data | Ownership, copy/transfer, or synchronization |
| Expecting bitwise-identical floats after reordering | Flaky tests | Define error tolerances or fixed reduction order |
| Ignoring transfer and merge costs | Unfounded speedup claims | Benchmark the full end-to-end pipeline |

## 16. Practice Exercises

**Exercise 1 – Weighted Mean.** Chunk A contains `[10,20,30]`; chunk B contains `[100]`. Compute each chunk's mean, the wrong average of the two means, and the correct mean via `sum/count`. State the minimal summary needed for mathematically exact merging.

**Exercise 2 – Classifying Merges.** For `sum`, `min`, `max`, `set union`, string concatenation, `median`, and `top-k`, fill in a table: does it have an identity element, is it associative, is it commutative, and what metadata is required? Distinguish associativity on ideal real numbers vs. `number` execution.

**Exercise 3 – Running the Sample Program.** Split the six `Reading` records into two chunks. Compute local `Stats` maps, merge with `mergeGroups`, and confirm A: `count=4, sum=100, min=10, max=40` and B: `count=2, sum=10, min=4, max=6`. Try reversing chunk arrival order and compare.

**Exercise 4 – Checking Retries.** Given four chunks `0,1,2,3`, the reducer receives `[2,0,1,2,3]` because chunk 2 was retried. Design logic to accept **only one** result for chunk 2, detect conflicting payloads under the same key, and recover after crashes.

**Exercise 5 – Variance Statistics.** Use two chunks `[2,4,4,4]` and `[5,5,7,9]`. Compute `(n, mean, M2)` per group, apply `mergeMoments`, and verify population variance equals `4`. Why is averaging two local variances insufficient?

**Exercise 6 – Group-By Skew.** One million records have 90% belonging to `sensorId = A`. Analyze why partitioning by `sensorId` overloads one worker; propose record-range partitioning followed by merging partial `A` summaries. Which metrics prove the new approach helps?

**Exercise 7 – Memory and ECS.** An ECS system iterates over one million entities by chunk, with each worker computing a `localMaxSpeed`. Diagram the pipeline from the `Velocity` component to the final max, specifying chunk ownership, the identity element, and empty-set handling.

**Exercise 8 – Non-Deterministic Float Sums.** Evaluate `(1e16 + -1e16) + 1` and `1e16 + (-1e16 + 1)`. Explain the difference, propose testing under tolerances, and explain how to enforce reproducibility when needed.

**Exercise 9 – End-to-End Benchmarking.** Compare a sequential group-by against 2/4/8 workers. Measure partition, local aggregate, transfer, merge, finalize, peak memory, and p95 latency. When is the multi-worker approach slower?

**Exercise 10 – Empty Inputs and Missing Batches.** When the source has zero records, state what `partition`, `aggregateChunk`, `combinePartials`, and `finalizeGroups` return. Then drop one partial from a three-chunk job and explain why the reducer must not publish the result as complete.

## Key Takeaways

**Local results can only be combined accurately when the summary type and merge operation preserve the semantics of the final computation.** Adding counts/sums, carrying `(sum,count)` for averages, or carrying `(count,mean,M2)` for variance are examples of **designing data representations to match usage contracts**. Never assume medians, distinct counts, top-k, or concatenations share the same merge rules.

In concurrent processing, partition snapshots cleanly without overlaps, grant workers ownership of local results, tag partials with `jobId/revision/chunkIndex`, verify completeness, and guard reducers against duplicate retries. Only after correctness is secured should you tune linear/tree reduction, SoA, batching, ECS, or SIMD for speed. **Optimizing the final outcome means optimizing work splitting, aggregation semantics, data-transfer cost, and fault recovery together**—not just single-worker loop times.
