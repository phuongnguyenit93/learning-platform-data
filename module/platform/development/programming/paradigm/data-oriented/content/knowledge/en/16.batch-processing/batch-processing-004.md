# Reading Once and Performing Multiple Computations on the Same Data

In **Data Oriented Programming (DOP)**, we often have a shared dataset serving multiple goals: counting elements, summing totals, finding maximums, computing grouped statistics, building indices, or preparing API responses. A straightforward approach runs a separate loop for each calculation. Another approach is **reading each element once, running all needed calculations on that element immediately, and then moving to the next element**.

The second strategy is a form of **batch processing that combines multiple aggregations in a single pass** (*single-pass aggregation*, related to *loop fusion*). It can reduce source scans, record decoding passes, and intermediate data reads. When the source comes from a large file, database cursor, or event stream, an even larger benefit is **not having to hold the entire dataset in RAM** just to compute final statistics.

In the **Batch Processing** chapter, we will distinguish a logical single pass from a single physical I/O read, build an explicit aggregator in TypeScript, weigh state costs, examine chunking/streaming, parallel aggregation, and cases where fusing computations hurts performance or breaks semantics. The DOP goal is keeping **clear data contracts**, separating processing from reading/writing, and optimizing data paths only after verifying correctness.

> **Core idea:** Read a record once, extract everything needed for calculations *that can advance immediately*, and then discard that record. However, not every statistic runs in constant memory, and not every data query belongs in a single loop.

## 1. What Does "Reading Once" Mean?

In practice, this phrase refers to different layers:

| Scope | What "once" actually means | Limits to understand |
|---|---|---|
| **Single pass in code** | One `for` loop reading each record of the input collection once. | Records may already sit in RAM; disk access is not guaranteed reduced. |
| **Single parse/decode pass** | JSON, CSV, or messages are decoded once and reused across calculations. | Aggregation state can still consume memory. |
| **Single pull from source** | A cursor or stream emits rows/blocks one at a time for processing. | Drivers may prefetch pages; OS may read multiple cache lines. |
| **Single DB query** | Metrics are computed in one query/aggregation group. | The DB engine may run multiple internal phases to sort, hash, or execute the plan. |

Therefore, **"one loop" does not guarantee "only one physical read from RAM or disk."** A more accurate phrasing is *one logical pass over the supplied elements*. To claim reduced I/O, inspect the query plan or measure bandwidth, cache misses, and execution time.

## 2. Scenario: One Progress Dataset, Multiple Metrics

Suppose a learning platform stores the **current progress state** for each `(learnerId, courseId, lessonId)`. We want to build a dashboard showing: record count, completed lessons, total study time, distinct learners, and per-course breakdowns.

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number; // Seconds, non-negative integer
}>;

const progressRows: readonly ProgressRow[] = [
  { learnerId: "L-01", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 300 },
  { learnerId: "L-01", courseId: "DOP", lessonId: "B",
    status: "in_progress", secondsSpent: 120 },
  { learnerId: "L-02", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 240 },
  { learnerId: "L-01", courseId: "SQL", lessonId: "A",
    status: "completed", secondsSpent: 180 },
  { learnerId: "L-03", courseId: "DOP", lessonId: "A",
    status: "not_started", secondsSpent: 0 }
];
```

Expected results for this dataset:

| Metric | Value | Meaning |
|---|---:|---|
| Total records | 5 | 5 learner–course–lesson tuples recorded. |
| Completed records | 3 | Three `completed` statuses. |
| Total time | 840 seconds | `300 + 120 + 240 + 180 + 0`. |
| Distinct learners | 3 | `L-01`, `L-02`, `L-03`. |
| DOP course | 4 records; 2 completed; 660 seconds | Counting only `courseId === "DOP"`. |
| SQL course | 1 record; 1 completed; 180 seconds | Counting only `courseId === "SQL"`. |

**Source contract is a prerequisite.** Each `(learnerId, courseId, lessonId)` key must be unique if this is a current-state table. If the source is an **event log**, one learner could emit multiple completion events for the same lesson, causing `completed` to count *events* rather than *distinct completed lessons*. The unit of aggregation must be defined **before** optimizing loops.

## 3. Multiple Passes: Easy to Write, Potentially Redundant Work

A direct way computes each metric separately:

```ts
const records = progressRows.length;

const completed = progressRows.filter(
  row => row.status === "completed"
).length;

const totalSeconds = progressRows.reduce(
  (sum, row) => sum + row.secondsSpent, 0
);

const uniqueLearners = new Set(
  progressRows.map(row => row.learnerId)
).size;

const dopSeconds = progressRows
  .filter(row => row.courseId === "DOP")
  .reduce((sum, row) => sum + row.secondsSpent, 0);

console.log({ records, completed, totalSeconds, uniqueLearners, dopSeconds });
// { records: 5, completed: 3, totalSeconds: 840,
//   uniqueLearners: 3, dopSeconds: 660 }
```

Each `filter`, `reduce`, and `map` typically traverses its input. If each calculation scans n records, k separate calculations examine roughly **k × n** items. With k as a fixed constant, Big-O remains **O(n)**; one should not claim separate passes are necessarily O(n²). The difference lies in **constant factors**, repeated field reads, and temporary arrays allocated.

Here, `filter()` allocates a new reference array for selected rows; `map()` creates a temporary learner array, then `Set` hashes and stores distinct IDs. For small datasets, those allocations are minor and completely acceptable. For large sources or streamed network data, scanning repeatedly can be costly and sometimes impossible if the source emits items only once.

## 4. Single Pass: Maintaining Local Aggregation State

To compute multiple metrics in **the same loop**, create an **accumulator** holding in-progress values: counters, total seconds, learner set, and per-course stats. This is *local state serving a single transformation*, not arbitrary shared global state.

```ts
type CourseSummary = Readonly<{
  courseId: string;
  records: number;
  completed: number;
  secondsSpent: number;
}>;

type ProgressDashboard = Readonly<{
  records: number;
  completed: number;
  secondsSpent: number;
  uniqueLearners: number;
  courses: readonly CourseSummary[];
}>;

type MutableCourseTotals = {
  records: number;
  completed: number;
  secondsSpent: number;
};

type WorkingTotals = {
  records: number;
  completed: number;
  secondsSpent: number;
  learners: Set<string>;
  courses: Map<string, MutableCourseTotals>;
};

function newWorkingTotals(): WorkingTotals {
  return {
    records: 0,
    completed: 0,
    secondsSpent: 0,
    learners: new Set(),
    courses: new Map()
  };
}

function addProgress(state: WorkingTotals, row: ProgressRow): void {
  // Essential checks; network inputs still need a dedicated validator.
  if (typeof row.learnerId !== "string" || !row.learnerId.trim() ||
      typeof row.courseId !== "string" || !row.courseId.trim() ||
      typeof row.lessonId !== "string" || !row.lessonId.trim() ||
      !["not_started", "in_progress", "completed"].includes(row.status) ||
      !Number.isSafeInteger(row.secondsSpent) || row.secondsSpent < 0) {
    throw new Error("Invalid progress record");
  }

  const previous = state.courses.get(row.courseId) ?? {
    records: 0, completed: 0, secondsSpent: 0
  };
  const nextGlobalSeconds = state.secondsSpent + row.secondsSpent;
  const nextCourseSeconds = previous.secondsSpent + row.secondsSpent;
  const nextGlobalRows = state.records + 1;
  const nextCourseRows = previous.records + 1;

  if (![nextGlobalSeconds, nextCourseSeconds,
        nextGlobalRows, nextCourseRows].every(Number.isSafeInteger)) {
    throw new Error("Counter or sum exceeded safe integer");
  }

  const isComplete = row.status === "completed";
  state.records = nextGlobalRows;
  state.completed += isComplete ? 1 : 0;
  state.secondsSpent = nextGlobalSeconds;
  state.learners.add(row.learnerId);
  state.courses.set(row.courseId, {
    records: nextCourseRows,
    completed: previous.completed + (isComplete ? 1 : 0),
    secondsSpent: nextCourseSeconds
  });
}

function finishDashboard(state: WorkingTotals): ProgressDashboard {
  const courses = [...state.courses.entries()]
    .map(([courseId, totals]) => ({ courseId, ...totals }))
    .sort((a, b) => a.courseId < b.courseId ? -1 :
      a.courseId > b.courseId ? 1 : 0);

  return {
    records: state.records,
    completed: state.completed,
    secondsSpent: state.secondsSpent,
    uniqueLearners: state.learners.size,
    courses
  };
}

function summarizeOnce(
  rows: readonly ProgressRow[]
): ProgressDashboard {
  const state = newWorkingTotals();
  for (const row of rows) {
    addProgress(state, row);
  }
  return finishDashboard(state);
}

const dashboard = summarizeOnce(progressRows);
console.log(dashboard.records); // 5
console.log(dashboard.completed); // 3
console.log(dashboard.secondsSpent); // 840
console.log(dashboard.uniqueLearners); // 3
console.log(dashboard.courses);
// [
//   { courseId: "DOP", records: 4, completed: 2, secondsSpent: 660 },
//   { courseId: "SQL", records: 1, completed: 1, secondsSpent: 180 }
// ]
```

**Each source record is visited once** in the `for` loop. Upon reading a row, we immediately update every metric computable from that row. The `Set`/`Map` structures stay **private inside** the aggregation and are never exposed directly. The return value is a **separate data model** ready for UI/API consumption without leaking accumulation internals.

`finishDashboard()` sorts courses so output order is deterministic. Thus the **source scan** is average O(n) for hash-table operations, while the overall function also pays **O(g log g)** to sort g distinct courses. Describing a method as "single-pass" **does not imply every auxiliary step is O(1)**.

### Does Local Mutable State Contradict DOP?

`addProgress()` mutates `WorkingTotals`, so it is **not an isolated pure function**. However, that mutation lives inside an accumulator created and owned by `summarizeOnce()`; input `rows` is untouched, no hidden SQL or I/O occurs, and results are returned explicitly. That trade-off is usually sound when avoiding intermediate allocations.

If a strictly immutable style is preferred, you can write `reduce` returning a fresh accumulator at every step. Yet cloning a large `Set` or `Map` on every record consumes substantial time and memory; avoid doing so just for the appearance of "no assignments." DOP emphasizes **bounding ownership and state mutation scope**, not forcing hot loops to allocate new objects per element.

## 5. Time and Memory Costs: Reading Once Is Not Free

Let n be record count, u distinct learners, and g distinct courses. For the aggregation code above:

| Component | Typical cost | Reason |
|---|---|---|
| Scan n records | O(n) | Each row is processed once. |
| `Set`, `Map` lookup/update | O(1) average per op | Depends on hash table and key length; not worst-case guaranteed. |
| Store distinct learners | O(u) memory | `Set` must remember seen IDs for exact counts. |
| Store per-course stats | O(g) memory | One accumulator entry per course. |
| Sort g course results | O(g log g) time | Runs once at completion if API requires ordering. |

**Exact distinct counting cannot run in O(1) memory in general** when identifiers can grow arbitrarily without a bounded domain structure. `Set` trades scan passes for O(u) memory. Simple totals like overall counts/sums require O(1) numbers; retaining all IDs or groups scales memory with distinct keys.

A huge n with only a handful of courses collapses to a few counters. Conversely, if every record had a unique `courseId`, `Map` would grow near n entries; the output is no longer small state. **Single-pass does not mean small memory**—analyze intermediate state and output size.

### Bandwidth Estimates Are Not Benchmark Results

Suppose a physical representation uses **64 useful bytes per record** and n = 10 million. One full scan touches ~`640 MB` of logical payload; four scans move ~`2.56 GB` through loops. If data exceeds cache capacity, avoiding three passes *potentially* reduces memory traffic significantly.

Yet these are **not** guaranteed DRAM bytes read. Data may reside in cache, compilers may eliminate redundant loads, AoS layouts may cause strided access, and hash-table updates trigger their own cache misses. Only measurements on target hardware and real workloads reveal actual fusion speedups.

## 6. Processing a Source Batch-by-Batch in One Logical Pass

Single-pass processing shines when inputs arrive in **small chunks/batches** rather than loading everything into memory. A database driver can emit pages or a pipeline can stream file chunks while reusing the exact same accumulator:

```ts
async function summarizeBatches(
  source: AsyncIterable<readonly ProgressRow[]>
): Promise<ProgressDashboard> {
  const state = newWorkingTotals();

  for await (const batch of source) {
    for (const row of batch) {
      addProgress(state, row);
    }
    // After this pass, the batch no longer needs to stay in RAM.
  }

  return finishDashboard(state);
}

async function* sampleSource(): AsyncGenerator<readonly ProgressRow[]> {
  yield progressRows.slice(0, 2);
  yield progressRows.slice(2, 4);
  yield progressRows.slice(4);
}

// Inside an async application function:
// const streamed = await summarizeBatches(sampleSource());
```

Each `batch` is processed immediately and only **aggregated state** persists across batches. With real sources, JSON/CSV decoding, field validation, and authorization occur before `addProgress()`; drivers may need prefetch caps to bound memory pressure.

Unlike a synchronous loop over a fixed array, `summarizeBatches()` performs **asynchronous I/O over the source**, so the outer function is not pure; metric updates remain isolated inside `addProgress`. This separation lets you unit-test aggregation rules on sample data, then swap in files, databases, or queues without changing metric definitions.

### Batches Are Not Transactions

A batch size of 1,000 is purely a transport/processing unit; it does not guarantee those 1,000 rows are delivered once. If a batch replays due to retry, every counter can be added twice. Contracts need **record keys**, checkpoints, transactions, or ID-based deduplication if exactness across retries is required. For current-state tables, the source must provide snapshots or consistency policies so rows do not shift between pages; otherwise offset pagination can skip or double-read records.

## 7. Fusing Computations That Run Independently per Record

Many metrics fit per-element incremental updates:

| Computation type | State kept between records | Single-pass feasible? |
|---|---|---|
| `COUNT(*)` | Counter | Yes. |
| `SUM(secondsSpent)` | Running sum | Yes, check numeric bounds. |
| `MIN`, `MAX` | Min/max seen so far | Yes. |
| Arithmetic mean | Sum + count, or incremental mean | Yes, must define weighting. |
| Status distribution | One counter per status | Yes. |
| Per-course totals | `Map<courseId, totals>` | Yes; memory grows with group count. |
| Exact distinct learners | `Set<learnerId>` | Yes; memory grows with ID count. |
| Top-K by score | Heap/buffer of K items | Yes if K is fixed and tie-breaking is defined. |
| Exact median of arbitrary values | Often retains extensive info or order structure | Not O(1) memory in general. |
| Normalize *each row* by **whole-set mean** and emit immediately | Final mean needed before emitting | Usually needs extra pass, buffering, or revised output contract. |

The key is identifying **sufficient state** for each computation. `SUM` needs one number; `COUNT DISTINCT` generally remembers seen IDs; row transformations depending on whole-dataset statistics often cannot emit final values on the first pass.

### Advanced Example: Online Mean and Variance

Variance can be computed in one pass without storing all numbers using **Welford's algorithm**. For each new value `x`, maintain observation count `n`, running `mean`, and accumulated squared deviation `m2`:

```ts
type VarianceState = {
  count: number;
  mean: number;
  m2: number;
};

function addVariance(state: VarianceState, x: number): void {
  if (!Number.isFinite(x)) throw new Error("Non-finite value");
  state.count += 1;
  const delta = x - state.mean;
  state.mean += delta / state.count;
  const deltaAfter = x - state.mean;
  state.m2 += delta * deltaAfter;
}

const variance: VarianceState = { count: 0, mean: 0, m2: 0 };
for (const row of progressRows) {
  addVariance(variance, row.secondsSpent);
}
const populationVariance = variance.count === 0
  ? null : variance.m2 / variance.count;
console.log(variance.mean); // 168
```

This yields **population variance** (`m2 / count`). Sample variance typically divides by `count - 1` when at least two observations exist. The algorithm avoids keeping every input value yet remains subject to floating-point precision limits. Computing variance per *progress row* differs from variance per *learner*: define the statistical unit accurately so learners with more lessons do not implicitly carry heavier weight.

## 8. When Multiple Passes or Stages Are Needed, State Why

Do not force every requirement into one pass. Some algorithms require whole-dataset knowledge before emitting outputs:

- **Normalize by whole-set mean:** `normalized[i] = x[i] - mean(all x)`. To stream `normalized[i]` immediately without storing `x` or re-reading, the final `mean` is not yet known. Either compute the mean in pass 1 and re-read in pass 2, or buffer values to emit later; each has trade-offs.
- **Full sorting:** emitting data in global order generally requires buffering enough data or running multi-pass external sort I/O.
- **Future-dependent transforms:** two-sided sliding windows require look-ahead or boundary buffering rather than emitting immediately upon seeing the first item.
- **Algorithms over disjoint fields:** fusing them can force a single loop to touch unrelated columns, hurting cache locality or SIMD potential.
- **Rules with side effects:** writing individual outputs to a DB or emitting messages mid-scan requires error, retry, commit, and idempotency handling; fusing loops does not create atomicity.

In DOP, **correctness and output contracts outweigh pass count**. Sometimes two sequential passes and a simple structure are far more maintainable than a complex single-pass algorithm that allocates heavily or blocks parallelization.

## 9. One Source Scan Does Not Guarantee Faster Multi-Metric Fusion

Combining operations relates to **loop fusion**, yet performance depends on memory layout and machine code:

- With **AoS (Array of Structures)**, a multi-field record is already loaded into cache; running related computations together exploits temporal locality.
- With **SoA (Structure of Arrays)**, each column is contiguous; if only counting `status`, a dedicated pass over the status column transfers fewer bytes than fusing it with calculations reading `secondsSpent`, `learnerId`, and `courseId`.
- With **AoSoA**, multiple metrics can run over one block before moving to the next, while keeping lanes/columns aligned and blocks reasonably sized.
- With **ECS**, one system can read a component set and compute multiple metrics over matching entities. Fusing systems from different phases must not alter read/write ordering or component ownership.
- With **SIMD**, simple loops over uniform numeric arrays vectorize much more easily; a fused loop juggling `Map` lookups, dynamic branches, and strings may defeat vectorization. Splitting loops (*loop fission*) is sometimes faster.

Measure more than `for`-loop count: inspect **bytes actually read/written, cache misses, decoding time, allocation counts, register pressure, and end-to-end latency**. If distinct counting via `Set` dominates runtime, saving one array scan may barely register.

## 10. A Single SQL Query Can Compute Multiple Metrics Together

When source data lives in a relational database and only statistics are needed, loading every row into the application is unnecessary. Most SQL engines support **conditional aggregation** and **grouping** in one query:

```sql
SELECT
    course_id,
    COUNT(*) AS record_count,
    SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END)
        AS completed_count,
    SUM(seconds_spent) AS total_seconds,
    COUNT(DISTINCT learner_id) AS unique_learners
FROM lesson_progress
WHERE course_id IN ('DOP', 'SQL')
GROUP BY course_id
ORDER BY course_id;
```

This query returns one summary row per course and avoids shipping full progress records over the network. It computes `unique_learners` **per course**; those per-course counts cannot be summed directly to obtain system-wide distinct learners, because one learner can enroll in multiple courses. Semantics of `seconds_spent` and `completed` must match application rules.

This is **one SQL statement**, yet the database may execute hash aggregations, sorts, index scans, or multi-stage plans internally. `COUNT(DISTINCT ...)` carries its own cost, and indexes may or may not help depending on data skew. Inspect `EXPLAIN` / execution plans and benchmark on representative data rather than assuming one SQL query equals one disk scan.

At large scale, evaluate where computation belongs: in SQL, in a batch service, or in a stream processor. DOP encourages **separating contracts and transformations from infrastructure choices**, rather than forcing every calculation into a JavaScript loop.

## 11. Parallel Aggregation: Single-Pass Results Must Be Mergeable

Batch processing can partition datasets across workers to compute local statistics. If each worker outputs row count, completed count, and total seconds, results **merge via addition**:

```ts
type AdditiveTotals = Readonly<{
  records: number;
  completed: number;
  secondsSpent: number;
}>;

function mergeTotals(
  a: AdditiveTotals, b: AdditiveTotals
): AdditiveTotals {
  return {
    records: a.records + b.records,
    completed: a.completed + b.completed,
    secondsSpent: a.secondsSpent + b.secondsSpent
  };
}

console.log(mergeTotals(
  { records: 2, completed: 1, secondsSpent: 420 },
  { records: 3, completed: 2, secondsSpent: 420 }
));
// { records: 5, completed: 3, secondsSpent: 840 }
```

To merge **per-course** results, add matching course entries; to compute exact `uniqueLearners` across two partitions, **never add the two separate counts**, since the same ID can appear in both partitions. You must merge the **ID sets** or use a distributed distinct strategy with explicit contracts. Approximate algorithms like HyperLogLog save memory if statistical error bounds are acceptable and disclosed; never swap them in for exact counts silently.

Similarly, two **arithmetic means** cannot be averaged directly if groups differ in size. Retain `(sum, count)` or sufficient statistics for weighted merging. For Welford variance, merge `(count, mean, m2)` using the parallel variance merge formula; simply adding two variances is wrong.

### Correctness Under Retries or Sub-Batching

A batch recomputed after a failure can be added twice if the aggregating reducer lacks a unique execution key. When running parallel workers over a snapshot, guarantee **each logical record belongs to strictly one partition** or deduplicate at merge time. Associativity of addition does not fix overlapping partitions; idempotency and checkpoint management remain the orchestrator's responsibility.

## 12. Testing: Same Results Regardless of Batch Split

For the progress example, testing invariants should include:

| Scenario | Expected outcome |
|---|---|
| 5-row sample dataset | `records=5`, `completed=3`, `secondsSpent=840`, `uniqueLearners=3`. |
| Split data into 2–2–1 batches | Aggregated result matches single-array run. |
| Empty input array | Counters/sums are 0; `courses=[]`; distinct learners 0. |
| Zero seconds spent | Still counted in record count; not dropped by truthy checks. |
| Source has `secondsSpent=-2` or `NaN` | Rejected before accumulation. |
| Same learner in two courses | Whole-set `uniqueLearners` counts once, not summing per-course counts. |
| Duplicate current-state record | Source contract must detect/dedup; pure aggregation double-counts. |
| Reordered input records | Totals and counts stay unchanged; output course list remains stably sorted. |

Verify **equivalence between multi-pass and single-pass** on the same validated snapshot:

```ts
const baselineCompleted = progressRows.filter(
  r => r.status === "completed"
).length;
const baselineSeconds = progressRows.reduce(
  (sum, r) => sum + r.secondsSpent, 0
);

const combined = summarizeOnce(progressRows);
console.assert(combined.completed === baselineCompleted);
console.assert(combined.secondsSpent === baselineSeconds);
console.assert(combined.courses.reduce(
  (sum, course) => sum + course.records, 0
) === combined.records);
```

These are illustrative assertions, not a replacement for an automated test suite. For floating-point or parallel computations, altered summation orders can shift low-order bits; test within documented tolerances or use higher-precision accumulation. For currency, use integer/decimal types per contract to prevent unintended precision loss.

## 13. Choosing Between Single-Pass and Multi-Pass Processing

A pragmatic pipeline design workflow:

1. **Define data units and semantics:** are records state snapshots, events, transactions, or physical elements? Do counts and sums require deduplication?
2. **List computations and sufficient state:** counts, sums, extrema, grouped stats, distincts, top-K, percentiles, or global-data transforms.
3. **Classify dependencies:** which metrics update immediately per row, which need neighboring rows, and which need final global aggregates?
4. **Pick the I/O boundary:** aggregate in SQL, stream via cursor, process in batches, or scan in-memory arrays; do not pull every row just to run `filter()` if the source aggregates efficiently.
5. **Design accumulators with clear ownership:** keep working state local, avoid exposing mutable `Set`/`Map` internals, and define deterministic output shapes.
6. **Calculate time and memory costs:** O(n) is not enough; check group counts, distinct IDs, array sizes, allocations, and conversion overhead.
7. **Handle failures and retries:** define snapshots, checkpoints, idempotency, and merge behavior when sources or workers rerun.
8. **Benchmark on realistic workloads:** compare multi-pass, single-pass, batching, and SQL; measure CPU, peak memory, source reads, cache misses, p95, and throughput where relevant.

### Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Five `filter` calls is O(n²)." | Five independent scans is O(5n), which is still O(n); constant factors can still be significant. |
| "A single `for` loop uses O(1) RAM." | `Set`, `Map`, or multi-key outputs can require O(n) memory. |
| "One SQL query always reads disk once." | Query plans, caching, hashing, and sorting govern physical passes. |
| "Fusing every computation is always faster." | Complex loops can increase branching, cache misses, or inhibit SIMD. |
| "Sum distinct counts across batches." | IDs spanning batches will be double-counted. |
| "Streaming reads are automatically exactly-once." | Retries, pagination, and concurrency can duplicate or skip rows. |
| "Single-pass code needs fewer tests." | Combining more metrics increases the need to verify invariants against baselines. |

## 14. Applied Exercises

A system holds **5 million** progress records, each containing `learnerId`, `courseId`, `lessonId`, `status`, `secondsSpent`, and `scorePercent`. Analytics needs distinct learners, completed lessons, total time, max duration, mean score, and per-course stats.

1. List the sufficient state for each computation. Which state is O(1), and which grows with learners or courses?
2. Write an accumulator updating max `secondsSpent` and mean `scorePercent` over valid records. What must be defined for missing or `null` scores?
3. If the source emits 10,000 records per batch, design how to update the accumulator while holding only one batch in RAM at a time. What happens if a batch replays?
4. Two workers process two halves of the data. How can `COUNT`, `SUM`, mean, and distinct learners be merged? Which cannot merge via simple addition?
5. If a dashboard must output each record normalized by the **whole-dataset mean**, can it emit exact results in one unbuffered streaming pass? Propose a two-pass, buffered, or revised-requirement solution.
6. With data stored in SQL, compare a `GROUP BY` query against loading all records into TypeScript. Which costs must be measured to choose?
7. After converting numeric columns to SoA for SIMD scanning, should you fuse `COUNT DISTINCT learnerId` into the numeric loop or keep them separate? State a hypothesis and how to benchmark it.

**Key takeaway:** **Reading once and computing multiple metrics** reuses active data, eliminates redundant scans, and can lower I/O, temporary arrays, and peak memory. Yet pass count is only one piece of the problem. In DOP, define contracts and statistical units, keep accumulators local, distinguish exact from approximate aggregations, preserve consistency across streaming/retries, and measure before deciding whether to fuse loops, batch, or delegate to the database.
