# Describing Access Patterns: Read, Write, Scan, Search, and Aggregate

In **Data-Oriented Programming (DOP)**, understanding data means knowing its structure, contracts, and transformation flows. When analyzing a problem toward **Data-Oriented Design (DOD)**, we add another question: **which parts of the data does the program actually access, in what order, and how often?** This bridges understandable designs with minimal mutable state to memory layout, locality, batch processing, ECS, and SIMD.

A data model may look clean on a class diagram yet perform poorly if common operations traverse scattered objects, scan unneeded fields, or allocate repeatedly. Conversely, a layout optimized for tight numeric loops can make lookups, updates, or contract validation awkward. **Access patterns** move decisions from structural guesswork to observing the actual work required.

## 1. What Is an Access Pattern?

An access pattern describes **who uses which data, for what purpose, how it is accessed, how often, and under what conditions**. A thorough description reveals both the logical operation (e.g., "get the average temperature over one hour") and the physical operation (locate the time window, read the needed samples, accumulate the sum, and divide by the count).

Distinguish three layers:

| Layer | Question | Example |
|---|---|---|
| **Business** | What outcome does the user or system want? | "View device A's average temperature over the past hour." |
| **Logical access** | How must data be retrieved and transformed? | Find A's samples in the time range, then compute sum and count. |
| **Physical access** | Which data is loaded/written, contiguously or scattered? | Seek the start timestamp in a time series, read temperature values sequentially, and accumulate. |

Two systems solving the same business requirement may pick different layouts if one primarily fetches individual records while the other processes millions of values in batches.

**Note on terminology:** read, write, scan, search, and aggregate are **overlapping analytical labels**, not five mutually exclusive operations. Search often entails reading; aggregation often entails scanning; updates may involve both reading and writing.

## 2. Five Access Categories to Identify

### 2.1. Read

Reading retrieves existing data for use. Ask explicitly **which records, which fields, how many records, and whether ordering matters**.

- **Point read:** fetch one identified record, such as the state of the device with `deviceId = "A"`.
- **Partial read (projection):** read only `temperatureC` and `timestampMs`, skipping device descriptions, tags, or images.
- **Sequential read:** walk adjacent values by index; favorable for CPU caches and hardware prefetching.
- **Random read:** access unpredictable locations, such as chasing pointer chains or scattered keys; can trigger extra cache misses.

A query returning a single record does **not automatically** read only a single memory location. Without a proper index, the system may have to inspect many records to locate the match.

### 2.2. Write

Writes include **inserts**, **updates**, **deletes**, and **read–modify–write** operations. Separate these types because they place different pressures on data:

- **Append:** continuously adding new samples at the end of a sequence, well suited for batch-extendable storage.
- **In-place update:** mutating an existing element, reducing copies while requiring clear ownership and synchronization rules.
- **Multi-field update:** changing `positionX` and `positionY` together; must avoid states where one field is new and the other is stale when consistency is required.
- **Concurrent write:** multiple tasks modifying the same entity or data region; requires evaluating contention, locks, atomic operations, or partitioned ownership.

Notably, writes **can erode the benefits of a read index**: every new record must also update index structures, summary buffers, or sorted positions. Designs optimized for reads often carry extra write overhead.

### 2.3. Scan

Scanning traverses **a collection of elements sequentially** to test a condition or run a calculation. Distinguish:

- **Full scan:** read every record, e.g., checking all sensors to detect threshold violations.
- **Range scan:** traverse only a slice, e.g., timestamps from 10:00 to before 11:00.
- **Filtered scan:** walk a region while skipping elements that fail a condition.

Scanning is not inherently bad. When most of the dataset must be processed, **scanning needed fields sequentially** can outperform many random lookups. Conversely, running a full scan just to locate one record is a signal to revisit indexing or data layout.

### 2.4. Search / Lookup

Searching locates **elements or ranges** by key or condition:

| Search Type | Example | Options to Consider |
|---|---|---|
| Exact key lookup | Device with ID `A` | `Map`/hash table, key index |
| Range lookup on sorted data | Samples with timestamp from `t1` to `t2` | Ordered index, binary search followed by range scan |
| Multi-criteria lookup | Devices in region X with temperature above 40 | Filters, composite/appropriate index, batch scan |
| Extrema lookup | Sample with highest temperature | Single scan, secondary index, or maintained aggregate |

Algorithmic complexity is only part of the picture: an `O(1)` average hash table may still incur scattered memory accesses; an `O(log n)` binary search still jumps across distant locations; a contiguous `O(n)` scan can be very fast at moderate sizes. Never conclude performance from Big-O notation alone.

### 2.5. Aggregate / Reduce

Aggregation turns **many values into one or fewer results**: `count`, `sum`, `min`, `max`, averages, histograms, and *group-by* statistics.

- **Full aggregation:** sum an entire sequence.
- **Windowed aggregation:** compute an average within a time window.
- **Grouped aggregation:** count alerts per `deviceId`.
- **Streaming (online) aggregation:** update `sum` and `count` as each new sample arrives rather than rescanning the entire history.

Aggregation often pairs well with batch processing. Operations like summing numeric values may also be vectorizable or able to leverage SIMD if tools and data permit. However, grouped aggregation also involves key management, branching, and intermediate state; you cannot assume every aggregation automatically benefits from SIMD.

## 3. Describing Access Patterns with Measurable Attributes

Do not just write "read-heavy system" or "random access". Each important operation should be described using these attributes:

| Attribute | What to Record | Why It Matters |
|---|---|---|
| **Target/fields** | Which table, component, or fields are used? | Distinguishes *hot* vs. *cold* data. |
| **Dataset size** | Record count, bytes/record, total size, growth rate | Indicates whether working data fits in cache/RAM or exceeds it. |
| **Frequency** | Calls/second or share of each request type; peak hours | Prioritizes the operations contributing most to cost. |
| **Size per call** | One record, 256 samples/batch, or 1 million values? | Differentiates identically named requests with vastly different costs. |
| **Selectivity** | What percentage of elements match the condition? | Helps decide between using an index vs. scanning. |
| **Order and locality** | Sorted? Adjacent keys? Sequential or pointer-chasing traversal? | Relates to cache locality, prefetching, and batching. |
| **Read/write & ownership** | Read-only, append, or in-place update? Who may mutate? | Avoids conflicts and uncontrolled mutable state. |
| **Concurrency** | How many threads/requests access the same data? | Impacts locks, contention, and partitioning possibilities. |
| **Correctness needs** | Consistent snapshots, strict ordering, numeric precision? | Constrains which optimizations are valid. |
| **Quality metrics** | p95/p99 latency, throughput, allocations, memory | Evaluates designs against real outcomes. |

**Distinguish request share from cost share.** Illustrative example: a lookup occurring 1,000 times at 0.05 ms each totals 50 ms of sequential CPU work; a scan occurring only 10 times at 100 ms each totals 1,000 ms. These hypothetical numbers show that infrequent operations can still dominate total work. Do not simply sum those durations to predict response times in parallel execution.

## 4. Workflow for Access-Pattern Problem Analysis

### Step 1: Define Data Contracts and Lifecycle

List **inputs, outputs, types, validation rules, and mutation rights**. Example temperature monitoring system:

```ts
type TemperatureSample = Readonly<{
  deviceId: string;
  timestampMs: number;
  temperatureC: number;
  quality: "ok" | "invalid";
}>;
```

The sample contract states that `deviceId` is the identifier, `timestampMs` is the measurement time, `temperatureC` is the reading, and `quality` indicates whether the sample is valid for statistics. Beyond type checking, real systems must verify that `timestampMs` and `temperatureC` are finite numbers, and handle duplicate samples and late-arriving data.

This is the **DOP** part: clearly describing data semantics and processing while minimizing shared mutable state. Access-pattern analysis starts from this contract without prematurely forcing every sample to remain a separate object throughout the entire system.

### Step 2: Translate Each Requirement into an Operation Chain

For example:

```text
"Display the latest temperature for device A"
  -> lookup by deviceId
  -> read timestampMs, temperatureC, quality
  -> return result

"Compute average valid temperature over 1 hour"
  -> find sample set by deviceId and time range
  -> scan those samples
  -> filter quality = ok
  -> accumulate temperature and count
  -> compute average; handle empty-sample case

"Ingest a batch of 256 new samples"
  -> validate contract per sample
  -> append in batch
  -> update latest-query view / index if present
```

Each requirement can involve multiple operations. **Writing out the full dependency chain** exposes hidden costs: copies, conditional checks, format conversions, index updates, or secondary writes.

### Step 3: Build a Workload Table

These are **hypothetical numbers for learning how to analyze**, not measurements from a live system:

| Requirement | Request Share | Access Pattern | Data Scope | What to Verify |
|---|---:|---|---|---|
| Ingest data batch | 60% | Validate + append/write | 256 samples/request | Batch writes, allocation rate, late arrivals |
| Get latest sample by ID | 25% | Key search + read | One device | Is there a fast lookup table by ID? |
| View 1-hour chart | 10% | Range search + scan | One time series | Can we jump directly to the start timestamp? |
| Compute 1-day average | 5% | Scan + filter + aggregate | Many samples of one device | Rescan all samples or maintain incremental aggregates? |

Percentages summing to 100% represent **request counts**, not the share of records read/written, CPU time, or RAM usage. To find bottlenecks, add latency, bytes touched, and work per request type.

### Step 4: Observe and Measure a Baseline

Capture a representative workload including peak load and rare heavy requests:

1. Count invocations of each operation type and elements actually read/written.
2. Measure p50, p95, p99 latency, throughput, memory, allocation counts, and bytes copied.
3. Where tooling supports it, measure CPU profiles, cache misses, branch behavior, and I/O or lock wait times.
4. Confirm test data matches production distributions: device counts, series sizes, late-arrival rates, *hot keys*, and concurrency.

For disk-backed systems, separate **I/O and index costs** from **CPU cache and RAM costs**. For in-memory systems, watch object counts, indirection, and temporary copies.

### Step 5: Choose Layouts and Algorithms from Dominant Access Patterns

```mermaid
flowchart TD
  A["Contracts and business goals"] --> B["Operation chains: read/write/search/scan/aggregate"]
  B --> C["Frequency, size, distribution, concurrency"]
  C --> D["Measure baseline on representative workload"]
  D --> E["Test data layout, indexing, and batching"]
  E --> F["Verify correctness, re-measure, compare costs"]
  F -->|"Not met"| E
```

The diagram emphasizes a **measurement loop**—no single data structure is optimal for every access pattern.

## 5. Connecting Access Patterns to Data Layout and Performance

| Dominant Access Pattern | Designs to Test | Trade-Offs to Remember |
|---|---|---|
| Very frequent lookup by ID | `Map`, hash index, or ID lookup table | Costs memory and index update work; memory access may be scattered. |
| Reading most fields of a record | **AoS (Array of Structures)** or contiguous records | Simple for per-record processing; may load unused fields when scanning a few columns. |
| Scanning a few numeric fields over many entities | **SoA (Structure of Arrays)**, typed arrays, batching | Must keep arrays synchronized by index; full-record access can be more complex. |
| Scanning by time or ordered key | Sorted data, key/time partitioning, seek start then scan | Random inserts, late data, or reordering carry maintenance costs. |
| Repeated aggregation over the same windows | Incremental aggregates, summary tables, precomputation | Every write must update results; edits, deletes, and late arrivals are harder. |
| Many entities sharing components updated per frame | **ECS** with chunked component layouts | ECS needs good layout and query design; the ECS label alone guarantees nothing. |
| Uniform numeric math over contiguous ranges | Batch processing, evaluate vectorization/**SIMD** | Depends on batch size, alignment, branching, and compiler/runtime optimization. |

**Temporal locality** means recently used data is likely to be reused soon; **spatial locality** means data used together sits near each other in memory. Contiguous numeric arrays generally favor sequential access. Pointer-heavy object graphs can force the CPU to stall waiting on memory fetches, though they can still fit if the dominant task consumes an entire small object at once.

The table above lists **design hypotheses to measure**, not rigid rules like "SoA always beats AoS" or "SIMD always wins". Language, JIT behavior, data scale, and read/write mix determine the real outcome.

## 6. Coding Example: Range Lookup and Aggregation on Columnar Data

Suppose the processor groups samples for **one device** in chronological order. A common query is the average temperature in `[fromMs, toMs)`, inclusive of `fromMs` and exclusive of `toMs`.

A **DOP-leaning** representation keeps samples as records and applies clear transformations:

```ts
function averageValidTemperature(
  samples: ReadonlyArray<TemperatureSample>,
  fromMs: number,
  toMs: number
): number | null {
  const valid = samples.filter(
    (sample) =>
      sample.quality === "ok" &&
      sample.timestampMs >= fromMs &&
      sample.timestampMs < toMs
  );
  if (valid.length === 0) return null;

  const sum = valid.reduce((total, sample) => total + sample.temperatureC, 0);
  return sum / valid.length;
}
```

This function is easy to read, never mutates inputs, and works well for moderate sample counts or business-logic boundaries. If called repeatedly on huge datasets, `filter` scans all `n` samples and allocates a temporary array of up to `O(n)` elements. Time complexity is `O(n)` per call, even when the window holds only a few elements.

When **samples belong to a single device and are sorted by ascending timestamp**, we can test a columnar layout for the hot path:

```ts
type DeviceSeries = Readonly<{
  timestampMs: Float64Array; // ascending
  temperatureC: Float32Array; // same index corresponds to the same sample
}>;

function lowerBound(sorted: Float64Array, target: number): number {
  let left = 0;
  let right = sorted.length;

  while (left < right) {
    const middle = left + Math.floor((right - left) / 2);
    if (sorted[middle] < target) left = middle + 1;
    else right = middle;
  }
  return left;
}

function averageTemperatureInRange(
  series: DeviceSeries,
  fromMs: number,
  toMs: number
): number | null {
  const { timestampMs, temperatureC } = series;
  if (timestampMs.length !== temperatureC.length) {
    throw new Error("Component arrays must have equal length");
  }
  if (!Number.isFinite(fromMs) || !Number.isFinite(toMs) || fromMs >= toMs) {
    throw new Error("Invalid time range");
  }

  const startIndex = lowerBound(timestampMs, fromMs);
  let sum = 0;
  let count = 0;

  for (let i = startIndex; i < timestampMs.length; i++) {
    if (timestampMs[i] >= toMs) break;
    sum += temperatureC[i];
    count++;
  }
  return count === 0 ? null : sum / count;
}

const series: DeviceSeries = {
  timestampMs: Float64Array.from([1000, 2000, 3000, 4000]),
  temperatureC: Float32Array.from([20, 21.5, 23, 24]),
};
const mean = averageTemperatureInRange(series, 1500, 3500); // 22.25
```

Assuming the data satisfies the invariants **single device, sorted timestamps, index-aligned arrays, all samples valid**:

- `lowerBound` finds the start index via binary search in at most `O(log n)` steps.
- The loop scans only the `k` samples inside the range, taking `O(k)`; total time is `O(log n + k)`.
- Columnar buffers favor contiguous reads of `temperatureC` without allocating an intermediate result array.
- Returning `null` explicitly indicates an empty range instead of producing `NaN` from division by zero.

**Limits that must be stated clearly:** `Readonly<{ ... }>` only prevents property reassignment in TypeScript; it **does not make `Float32Array` or `Float64Array` deeply immutable**. The averaging code does not write to the arrays, yet external callers can still mutate their contents. If data is unsorted, mixes multiple devices, requires `quality` filtering, or gets mutated concurrently during reads, results can be wrong. Enforce contracts when building buffers, establish ownership and concurrency rules, and expand arrays or indexes when needed. `Float32Array` has limited precision, so high-precision domains must choose another storage type.

This example does not prove typed arrays outperform records on all datasets; it demonstrates how **a "range seek then scan/aggregate" access pattern leads to a testable data-organization option**.

## 7. Tricky Cases Easily Overlooked

### 7.1. Late Data, Updates, and Deletions

An array sorted by timestamp supports range lookups well, yet inserting old samples into the middle can require shifting many elements. When late data arrives frequently, consider write buffers, sorted segments, periodic merging, or suitable indexes. If values are pre-aggregated, modifying or deleting samples must update counters/totals to avoid stale results.

### 7.2. Hot/Cold Access and Query Diversity

`temperatureC` may be read every frame or every second, whereas `description`, `address`, and `imageUrl` are rarely needed. Separating hot and cold fields avoids pulling in unnecessary data. Yet if the UI regularly opens full details for **individual** devices, keep a clean access path to assemble complete records. A system often needs **multiple representations serving different access patterns**.

### 7.3. High Frequency Does Not Mean High Cost

Distinguish **reading one sample** from **reading one million samples**. A rare heavy scan can impact p99 latency far more than thousands of point reads. Use profiling and latency distributions to locate what genuinely needs optimization.

### 7.4. Parallelism Does Not Automatically Solve Locality

Splitting work across threads can increase contention if workers modify the same buffer or adjacent memory regions (including *false sharing*). Batch designs should assign clear data regions to each task and combine results only at defined boundaries. A data model with **clear ownership** supports both ease of reasoning and performance.

### 7.5. ECS, Batch, and SIMD Only Help When Matched to the Work

In a simulation with hundreds of thousands of entities, an ECS system updating `Position` from `Velocity` across many entities can benefit from contiguous component data. For looking up a single entity by ID, an ID-to-location map may matter more. Batching amortizes per-item overhead; SIMD processes multiple numbers per instruction when execution conditions allow. **Never adopt ECS or SIMD before understanding the loops and data they will serve.**

## 8. Template Sheet for Describing an Access Pattern

Use this template when discussing with a development team or inspecting a processing function in source code:

```text
Operation name: ____________________________________________
Goal / output: _____________________________________________
Data source and schema: ____________________________________
Fields actually read: ______________________________________
Fields actually written: ___________________________________
Operation types: read / write / scan / search / aggregate
Keys / filters and ordering requirements: __________________
Elements examined vs. elements returned: ___________________
Frequency and peak load: ___________________________________
Batch size; sequential / random access: ____________________
Data owner; consistency requirements: ______________________
Current metrics (p95, CPU, memory, allocations): ___________
Change hypothesis and verification benchmark: ______________
```

This sheet gives API designers, data engineers, and performance engineers a shared language. You do not need exact numbers for every field upfront; clearly mark **what is observed vs. what is an assumption to measure**.

## 9. Quick Analysis Exercises

**Exercise 1.** A "find user by email" feature runs 10,000 times/minute, returning only ID and status each time. Which labels describe it, and what should be measured?

> **Hint:** Key search + partial record read; measure email uniqueness and distribution, p95 latency, records examined, existing indexes, lookup structure size, and email update frequency. Do not accept a full scan merely because records happen to be stored in an array.

**Exercise 2.** Every frame, a system updates `position` for 300,000 entities from `velocity` without reading names or descriptions. Why do access patterns matter more here than a class diagram?

> **Hint:** This is a repeated scan + read/write over a few hot fields. Measure locality, allocation count, and memory bandwidth; test component arrays or suitable ECS chunks, batch processing, and compare results. Do not claim SIMD gains before verifying actual optimization.

**Exercise 3.** A dashboard calculates hourly average revenue by rescanning an entire year of data. What approaches should be tested, and what are the risks?

> **Hint:** Range/group aggregation; consider time partitioning, incremental aggregation, or precomputed summaries. Account for the cost of late-arriving transactions, edits, refunds, or recomputing a time range.

## Conclusion

Data-oriented analysis begins with **clear contracts and processing flows** (DOP), then describes **what is read, what is written, how much is scanned, what criteria are searched, and what is aggregated** (access patterns guiding DOD). Only once frequency, batch sizes, memory locality, ownership rules, and performance measurements are known do we have a sound basis for choosing records vs. columnar arrays, indexes vs. scans, recomputation vs. incremental aggregation, or ECS vs. sequential loops. **Access patterns are the evidence for choosing a design; benchmarks and correctness checks are how you validate that choice.**
