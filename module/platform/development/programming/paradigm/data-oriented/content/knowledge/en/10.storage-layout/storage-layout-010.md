# Algorithmic Complexity and Memory Costs of Practical Representations

When choosing a storage structure, the question is not only **how many steps the algorithm runs**, but also **how much memory each step accesses, where the data sits, and how much it costs to build and maintain that representation**. Two approaches that both have O(n) time complexity can still differ dramatically in execution time, allocated memory, and CPU cache pressure.

In **Data Oriented Programming (DOP)**, we define data contracts and meanings clearly, separate processing from models, and optimize physical layout only when real access paths warrant it. That is the core of the **Storage Layout** chapter: balancing readable, low-mutation designs against performance via AoS, SoA, memory locality, batch processing, ECS, and SIMD.

> **Core thesis:** Big-O describes how cost scales with input size; it does not tell you how many bytes a record occupies, how many cache lines load, how many objects pressure GC, or how long representation conversion takes. Good decisions combine **asymptotic analysis**, **memory estimation**, and **measurement on representative workloads**.

## 1. Two Cost Models to Evaluate Together

**Algorithmic complexity** is typically expressed in element count n, query count q, group count g, or result size k. Examples:

- Scanning an array once to count states: O(n) time.
- Finding an element by sequential scan: O(n) worst case.
- Building a hash index once then querying repeatedly: typically O(n) build and O(1) *expected* per key lookup, before returning k matching rows.
- Sorting an n-element array with standard comparison sorts: typically O(n log n).

**Practical representation cost** includes at least:

1. **Payload:** numeric values, states, identifiers, and the actual data bytes.
2. **Metadata and overhead:** object/array headers, references, type metadata, alignment padding, hash-table structures, spare capacity.
3. **Auxiliary data:** indexes, dictionary codebooks, bitmaps, copies, caches, and order-tracking structures.
4. **Access costs:** cache misses, scattered memory accesses, address math, conditional branches, data decoding.
5. **Lifecycle costs:** allocations, copying, garbage collection (GC), format conversions, and keeping multiple structures synchronized on updates.

Never treat Big-O as a direct measure of latency. O(n) only says cost grows linearly under a given model; scanning a contiguous numeric array behaves very differently in memory from traversing millions of heap-scattered reference objects.

## 2. End-to-End Example: Querying Learning Progress

Suppose a platform stores lesson statuses across many learners. Each record is the **current state** of one `(learner, course, lesson)` tuple; the system renders a learner's progress and aggregates completed lessons.

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;
}>;

const rows: readonly ProgressRow[] = [
  { learnerId: "L-01", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 300 },
  { learnerId: "L-01", courseId: "DOP", lessonId: "B",
    status: "in_progress", secondsSpent: 120 },
  { learnerId: "L-02", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 180 },
  { learnerId: "L-01", courseId: "SQL", lessonId: "A",
    status: "completed", secondsSpent: 60 }
];
```

Key dataset contracts include: valid identifiers; status strictly one of the three values; `secondsSpent` a non-negative integer in seconds; and no duplicate current-status records for the same `(learnerId, courseId, lessonId)` key. Enforce these invariants at appropriate boundaries. TypeScript types check statically only and do not validate JSON or numbers at runtime.

### Simple Approach: Array Scan

```ts
function progressForLearner(
  source: readonly ProgressRow[],
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  return source.filter(row =>
    row.learnerId === learnerId && row.courseId === courseId
  );
}

console.log(progressForLearner(rows, "L-01", "DOP").length); // 2
```

With n records, each query runs O(n) checks and allocates an output array holding k references, using O(k) extra memory for that array. It preserves relative order of matching records without mutating the input array; it **does not deep-copy** retained objects.

Scanning an array is dead simple, especially when n is small or queries are rare. Yet if q independent requests each scan all n elements, total work approaches O(qn). For large n and large q, that becomes a bottleneck.

## 3. Complexity of Common Operations

Let n be input row count, k be returned row count, and g be distinct group count. The table gives **typical estimates**, not hard guarantees across every library and dataset:

| Operation and representation | Typical time | Typical auxiliary memory | Key takeaway |
|---|---|---|---|
| Scan array to count | O(n) | O(1) | Can avoid intermediate allocations. |
| `filter()` on array | O(n) | O(k) | New result array; element objects may be reused. |
| `map()` creating new records | O(n) | O(n) | Can allocate n new result objects. |
| Linear scan for a key | O(n) | O(1) or O(k) | Depends on returning one row vs. a list. |
| Comparison sort | Typically O(n log n) | Algorithm-dependent | `sort()` may mutate array; copy to preserve input. |
| Binary search on sorted keys | O(log n) | O(1) | Excludes sorting cost and collecting all matching rows. |
| Build `Map` index | Expected O(n) | O(n) | Hash table, keys, and position lists all take space. |
| Key lookup via `Map` | Expected O(1) + O(k) to return k rows | O(k) if building output | Key hashing and worst-case collisions are not free. |
| Group into `Map` | Expected O(n) | O(g) or O(n) | Depends on storing aggregates vs. all elements. |
| Convert AoS to SoA | O(n) for converted columns | O(n) | Pays both conversion work and new storage. |

With variable-length string keys, hashing or key comparison also scales with **key length**; expected O(1) for hash tables is an abstract model, not a claim every access takes one CPU cycle. Also distinguish building an index once from maintaining it across continuous updates: when data mutates, indexes must be updated or rebuilt.

## 4. Trading Space for Time: Indexing Queries

Suppose one million progress rows are queried repeatedly by `(learnerId, courseId)` thousands of times. Scanning the array per query performs massive redundant work. One option indexes keys to **array element positions**:

```ts
type ProgressIndex = ReadonlyMap<
  string,
  ReadonlyMap<string, readonly number[]>
>;

function buildProgressIndex(
  source: readonly ProgressRow[]
): ProgressIndex {
  const byLearner = new Map<string, Map<string, number[]>>();

  source.forEach((row, position) => {
    let byCourse = byLearner.get(row.learnerId);
    if (byCourse === undefined) {
      byCourse = new Map<string, number[]>();
      byLearner.set(row.learnerId, byCourse);
    }

    let positions = byCourse.get(row.courseId);
    if (positions === undefined) {
      positions = [];
      byCourse.set(row.courseId, positions);
    }
    positions.push(position);
  });

  return byLearner;
}

function queryWithIndex(
  source: readonly ProgressRow[],
  index: ProgressIndex,
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  const positions = index.get(learnerId)?.get(courseId) ?? [];
  return positions.map(position => source[position]);
}

const index = buildProgressIndex(rows);
console.log(queryWithIndex(rows, index, "L-01", "DOP").length); // 2
```

Nested `Map`s avoid fragile manual string-key concatenation, which can collide if identifiers contain delimiters. Building the index visits n rows; each subsequent query looks up quickly and reads only the k matching rows. Across many queries, the O(n) setup cost pays off against O(qn) repeated scans.

In return, the index consumes memory for hash tables, keys, position arrays, and spare capacity. Storing positions as JS `number`s inside regular arrays **does not mean** 4 bytes each like `Uint32Array`; internal representation depends on the JS engine. Moreover, `ReadonlyMap` and `readonly number[]` restrict mutation only in the type system, not at runtime.

**Sync constraint:** if `source` undergoes deletions, insertions, or re-sorting, old positions point to wrong rows. Update the index alongside mutations, use immutable snapshots, or rebuild the index. If queries come from a database, using **database indexes** is often far better than loading an entire table into application RAM. **DOP does not require pulling every transformation into app memory**.

### When Should You Skip Indexing?

- Scanning data once for a report; index construction cost may exceed any benefit.
- Dataset is small enough that simple scans already meet latency targets.
- Data mutates constantly while key queries are rare, making index maintenance costly.
- Aggregating whole columns (`status`, `secondsSpent`) rather than fetching by key; sequential scans may suit better.

**Selection rule:** compare total cost `build + query + update + memory`, not query time after an index already exists.

## 5. AoS and SoA: Same Big-O, Different Memory Behavior

**Array of Structures (AoS)** stores related fields per record. **Structure of Arrays (SoA)** places each field into its own sequence, aligning fields by index. This is a **physical** layout choice that need not alter the logical contract.

```text
AoS (by record):
  [ { status: 2, seconds: 300, learnerCode: 10 },
    { status: 1, seconds: 120, learnerCode: 10 },
    { status: 2, seconds: 180, learnerCode: 11 } ]

SoA (by column):
  statusCodes:    [  2,   1,   2 ]
  secondsSpent:  [300, 120, 180 ]
  learnerCodes:  [ 10,  10,  11 ]
```

In a loop only **counting completed records**, both inspect n statuses: O(n). Yet SoA reads a contiguous `statusCodes` buffer instead of stepping past unrelated fields in every record. On suitable hardware, this uses cache lines and memory bandwidth better.

Conversely, when building full API responses for a few records, AoS keeps a record's fields together conveniently. SoA would touch multiple columns to reconstruct target objects. Analyze the **dominant access path** rather than claiming SoA always beats AoS.

**Language caveat:** a JavaScript object array is not equivalent to a C/C++ array of structs packed contiguously in one byte block. JS arrays can hold references to heap objects scattered across memory, depending on engine behavior. To control numeric layout more tightly in JS/TS, use `TypedArray` or binary buffers, accepting the corresponding conversion and contract management costs.

## 6. Byte Estimation: Payload vs. Overhead Differ

Suppose we store one million records with already-encoded numeric fields:

- `learnerCode`: non-negative integer up to 32 bits → `Uint32Array`, **4 bytes/element**.
- `statusCode`: one of `0`, `1`, `2` → `Uint8Array`, **1 byte/element**.
- `secondsSpent`: non-negative integer seconds within 32 bits → `Uint32Array`, **4 bytes/element**.

For **n = 1,000,000**, the raw element payload of the three typed arrays is:

\[
M_{\text{payload}} = n(4 + 1 + 4) = 9,000,000\ \text{bytes} \approx 8.58\ \text{MiB}.
\]

One `MiB = 2^{20}` bytes. Nine million bytes **counts only those three element buffers**, excluding typed-array headers/objects, `ArrayBuffer` overhead, app memory, string-to-code maps for `learnerId`, `courseId`/`lessonId` fields, timestamps, copies, indexes, or peak memory during conversion. Never conclude from it that "one million full records take only 8.58 MiB."

To keep layouts within valid domains, validate numbers **before** inserting into typed arrays. For instance, `Uint32Array` holds `0` to `2^32 - 1`; out-of-range numbers wrap or truncate silently. `Uint8Array` can store `255`, yet the `statusCode` contract permits only `0`, `1`, `2`.

```ts
function encodeSeconds(seconds: readonly number[]): Uint32Array {
  for (const value of seconds) {
    if (!Number.isSafeInteger(value) ||
        value < 0 || value > 0xffffffff) {
      throw new Error("Seconds cannot be represented as Uint32");
    }
  }
  return Uint32Array.from(seconds);
}

const encoded = encodeSeconds([300, 120, 180]);
console.log(encoded.length); // 3
console.log(encoded.byteLength); // 12 element bytes
```

For a **JavaScript object array**, do not estimate size by adding C-struct field bytes and ignoring everything else. Objects have headers, property storage, references, strings, and engine-version-dependent overhead; some strings or small numbers may be optimized invisibly in source code. Measure exact sizes in the target environment.

### Alignment and Padding in Explicit-Layout Languages

Even in C/C++, "1 + 4 + 8 = 13 bytes" is not necessarily the size of a `struct`:

```c
#include <stdint.h>

typedef struct {
    uint8_t status;    // 1-byte payload
    uint32_t seconds;  // 4-byte payload
    uint64_t epoch_ms; // 8-byte payload
} ProgressPhysicalRow;
```

On **many common ABIs**, `ProgressPhysicalRow` takes **16 bytes** due to field alignment padding. Three separate SoA buffers have a raw payload sum of `1 + 4 + 8 = 13` bytes per row before per-array overhead. That illustrates **constant-factor differences** when both layouts use O(n) memory. Never assume `sizeof(struct) == 16` across every architecture or packing pragma; verify with `sizeof`/`alignof` on the target platform.

Alignment, spare capacity, `std::vector`/hash-table internals, and growth factors all affect memory. Saving a few bytes while triggering extra decoding or updates can hurt overall efficiency.

## 7. Memory Locality and Caches Change Constant Factors

CPUs have multiple cache tiers; sequential reads let hardware prefetch and reuse cache lines effectively. When an operation needs only one column, bytes sitting between useful values in AoS waste memory bandwidth.

Example summing seconds spent on completed lessons across two index-aligned columns:

```ts
function sumCompletedSeconds(
  statusCodes: Uint8Array,
  secondsSpent: Uint32Array
): number {
  if (statusCodes.length !== secondsSpent.length) {
    throw new Error("Columns have different element counts");
  }
  let total = 0;
  for (let i = 0; i < statusCodes.length; i++) {
    const code = statusCodes[i];
    if (code > 2) {
      throw new Error("Invalid status code");
    }
    if (code === 2) {
      total += secondsSpent[i];
      if (!Number.isSafeInteger(total)) {
        throw new Error("Sum exceeds safe integer range");
      }
    }
  }
  return total;
}

console.log(sumCompletedSeconds(
  Uint8Array.from([2, 1, 2]),
  Uint32Array.from([300, 120, 180])
)); // 480
```

Both arrays are scanned with index i so each status pairs with its exact seconds count. **Matching lengths alone do not guarantee correctness:** sorting one column alone misaligns rows even while every value keeps a valid type. Preserve row invariants across every insert, delete, sort, and conversion.

Real speed also depends on the `completed` ratio, branch behavior, working set size vs. cache size, runtime JIT optimizations, and access patterns of other columns. **SIMD** can help uniform operations on contiguous numeric buffers, yet the loop above does not promise vectorization. Verify with compiler/profiling tools and real data.

## 8. Sparse Datasets, Encoding, and ECS

Not every entity holds every attribute. In simulations or games, only some entities have velocity or collision state. Storing ultra-wide records with mostly unused fields wastes memory on empty slots, defaults, or optional wrappers.

Layout options include:

| Representation | Advantage | Costs to consider |
|---|---|---|
| Dense array by index | Contiguous scan, cache-friendly | Middle insert/delete can cost O(n); ordering management. |
| Hash map (`Map`) by entity ID | Flexible key lookup, fast average lookup | Table overhead, scattered access, maintenance on edits. |
| Sparse array by ID | Direct O(1) lookup for valid indexes | Wasteful if IDs are huge and mostly empty. |
| Dense + sparse index | Active elements contiguous, fast ID lookup | Extra mapping table; must update on swap-remove. |
| Bitmap / bitset | Very compact boolean flags, bulk bit ops | Bit-level masking; multi-value states need multiple bits. |
| SoA / component arrays | Scans only attributes a system needs | Must keep columns row-aligned and handle component churn. |

For one million `true/false` flags, a bitset has a theoretical payload of **1,000,000 / 8 = 125,000 bytes**, vs. 1,000,000 bytes in a `Uint8Array`. Yet bit access requires shifts and masks; three-value states (`0/1/2`) need at least two bits per element. Bitmaps also carry metadata and often handle non-multiple-of-8 lengths.

**ECS (Entity Component System)** applies a variant of this thinking: components hold data while systems process matching component sets. A movement system needs only position and velocity, skipping render or audio data. Scanning arrays in batches can boost locality, while keeping entity–component mappings updated on entity add/remove. `swap-and-pop` deletes from a dense array in O(1) if order may change and the moved entity's index is updated; it breaks contracts relying on stable positions.

## 9. Conversion, Allocation, and Data Lifecycle Costs

Converting AoS to SoA is not free. Starting from object records, building three typed arrays requires iterating n items, validating values, and encoding IDs. Keeping both AoS for APIs and SoA for analytics means holding **two representations of the same data** temporarily or permanently.

Costs to factor in:

- **Peak memory:** during conversion, source, destination, and scratch buffers can coexist. Peak RAM can matter more than final footprint.
- **GC and allocations:** many small objects pressure the collector; large typed arrays cut object counts yet still occupy memory and require lifecycle management.
- **Data freshness:** a columnar cache can turn stale after source records update. Define sync or snapshot policies clearly.
- **Update cost:** editing one record's field is simple in AoS, whereas inserting/deleting rows and reordering SoA columns updates multiple arrays consistently.
- **Serialization cost:** JSON APIs typically require objects/strings per contract; internal SoA may need decoding back to JSON.

Rather than converting on every read, build the optimized layout **once for many passes**, or parse directly from the input source into target buffers. In multi-threaded programs, also manage memory ownership and read/write synchronization. A fast layout producing inconsistent state is invalid.

## 10. Complexity and Cost of Joining Data

Another example showing **algorithm** and **representation** must be chosen together: joining n progress rows with m lessons to attach lesson titles.

Naive approach scanning m lessons for each of n progress rows:

```ts
type Lesson = Readonly<{ lessonId: string; title: string }>;

function joinByScanning(
  progress: readonly ProgressRow[],
  lessons: readonly Lesson[]
): ReadonlyArray<Readonly<{ lessonId: string; title: string }>> {
  return progress.map(row => {
    const lesson = lessons.find(item => item.lessonId === row.lessonId);
    return { lessonId: row.lessonId, title: lesson?.title ?? "(unknown)" };
  });
}
```

Worst-case scanning of m lessons per progress row costs O(nm). Indexing lessons in a `Map` drops cost to **expected O(m + n)** to build the lookup and join n rows, trading off O(m) auxiliary space:

```ts
function joinWithLookup(
  progress: readonly ProgressRow[],
  lessons: readonly Lesson[]
): ReadonlyArray<Readonly<{ lessonId: string; title: string }>> {
  const titleById = new Map(
    lessons.map(lesson => [lesson.lessonId, lesson.title] as const)
  );
  return progress.map(row => ({
    lessonId: row.lessonId,
    title: titleById.get(row.lessonId) ?? "(unknown)"
  }));
}
```

This assumes `lessonId` is unique in `lessons`; duplicate IDs cause `Map` to keep the last entry, silently hiding bad data. Validate uniqueness before indexing when contracts require it. When data already lives in SQL, an indexed database `JOIN` often beats loading both tables into app memory. **DOP never mandates moving all transformations into application memory**.

## 11. Measure to Separate Hypotheses from Conclusions

Before changing layouts, specify the **hot operation**. "Reading one million records" is vague; "counting completed statuses across one million rows per second" or "returning one learner's progress under a p95 latency target" creates a measurable goal.

A meaningful comparison checks:

1. **Correctness first:** AoS, SoA, and indexed variants must produce identical contract-compliant outputs; test empty inputs, duplicate keys, edge values, and missing records.
2. **Representative datasets:** realistic row counts n, unique ID counts, group distributions, status ratios, string lengths, update rates, and read/write mixes.
3. **Warm-up and run conditions:** separate cold starts from runtime-optimized steady state; run multiple trials, control background load, and log hardware/software specs.
4. **Full-lifecycle cost:** include index construction, AoS→SoA conversion, allocations, API decoding, and write-maintenance costs—not merely a scan loop over pre-packed buffers.
5. **Measure the right memory components:** payload bytes, peak memory, heap, `ArrayBuffer` memory, copies, and GC. Metrics like RSS, heap used, and `arrayBuffers` reflect overlapping or distinct aspects; never sum them blindly.
6. **Latency and throughput:** compare median, p95/p99 API latency, batch rows/sec, and CPU/bandwidth usage where tooling exists.

An empirical decision table template after measurement—**never fill in fabricated numbers**:

| Approach | Build / conversion | Learner query | Aggregate scan | Peak memory | Maintenance complexity |
|---|---|---|---|---|---|
| AoS + scan | None | Measure p95 | Measure rows/s | Measure | Low |
| AoS + index | Measure build time | Measure p95 | Measure rows/s | Measure | Medium |
| SoA + DTO decoder | Measure conversion time | Measure p95 | Measure rows/s | Measure | Higher |
| DB with proper index | Measure index build/maint | Measure end-to-end p95 | Measure aggregate query | Measure app + DB | Infra-dependent |

An optimization is justified only when it improves a **key objective** without violating memory budgets, latency targets, scalability, or correctness. The smallest-byte layout is not always highest-throughput; the fastest-scan layout does not always serve key-based API queries best.

## 12. Practical Guide to Selecting a Structure

Follow a pragmatic sequence:

1. **Define logical data and invariants.** What does it hold, which keys are unique, what values are valid, and how do fields relate?
2. **List access paths.** Full-record reads, single-attribute scans, key lookups, joins, grouped aggregations, or frequent updates?
3. **Estimate overall Big-O.** Include index building and maintenance for repeated queries; avoid accidental nested scans in joins.
4. **Estimate practical memory.** Separate payload from headers, references, indexes, spare capacity, and peak conversion RAM.
5. **Start with the simplest compliant representation.** Record arrays are usually clear defaults; add indexes or SoA when bottlenecks justify them.
6. **Guard mutation boundaries.** Use adapters translating internal storage to stable domain/API models so internal status codes or indexes never leak publicly.
7. **Measure, compare, and iterate.** Test on realistic loads, document trade-offs, and discard optimizations that fail to show real benefit.

### Applied Exercise

A service stores **2 million** progress records. Every minute it answers **10,000 queries** by learner, while a background job sums completed lessons across all learners. A team wants to convert the whole record array to SoA to "reduce Big-O."

1. When scanning all n rows to count statuses, does time complexity change from AoS to SoA? Which costs *might* decrease?
2. For learner queries, why does switching to SoA while still scanning n rows every time fail to remove the bottleneck? Which indexes are worth trying?
3. With 2 million `statusCode` (`Uint8Array`) and `secondsSpent` (`Uint32Array`) elements, what is the **payload of just those two columns** in bytes and MiB? Which memory costs are omitted?
4. If using a `Map` to store row positions, what must be guaranteed when the source deletes or sorts records?
5. If `secondsSpent` can exceed `2^32 - 1`, what risk does `Uint32Array` introduce? How should you validate or pick another representation?
6. Propose benchmarks comparing: AoS + scan; AoS + index; SoA for aggregation + index for queries; and a DB-indexed query solution. When does SoA conversion pay off?

**Takeaway:** Algorithmic complexity tells you **how cost scales with size**; storage layout determines **constant factors, real memory footprint, and hardware access patterns**. In DOP, start from sound contracts, pick algorithms matching queries, evaluate AoS/SoA, indexes, ECS, batching, and SIMD on concrete access paths, and measure speed and memory before changing designs.
