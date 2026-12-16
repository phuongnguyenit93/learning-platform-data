# Grouping, Partitioning, and Aggregating Data

In **Data Oriented Programming (DOP)**, data is represented with explicit contracts, and processing is organized into transformations with clear inputs and outputs. **Grouping**, **partitioning**, and **aggregation** are three transformations that frequently appear together, yet answer three different questions:

- **Grouping:** Which records share the same key?
- **Partitioning:** Where will a record be placed or processed?
- **Aggregation:** From multiple records, what summary information do we compute?

This lesson belongs to the **Data Transformation** chapter in the **DATA_ORIENTED_PROGRAMMING** module. We will move from verifiable transaction tables to TypeScript code, SQL queries, parallel pipelines, and batch processing, while analyzing impacts on memory, locality, ECS, and SIMD optimization opportunities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish grouping, partitioning, and aggregation by their **input/output contracts**.
2. Choose group keys, partition keys, and aggregation definitions suited to the question being answered.
3. Write transformations from a record list to grouped structures or summary tables without mutating input data.
4. Explain when an aggregation can **merge intermediate results** for parallel processing.
5. Handle common pitfalls: missing keys, composite keys, duplicate records, late-arriving data, large numeric values, empty groups, and partition skew.
6. Evaluate memory layout and computational cost before optimizing with batching, columnar data, or SIMD.

## 2. One Dataset, Three Transformations

Suppose a store records five completed sales events. Each event has a unique ID, region, product category, units sold, and **event revenue** in VND:

| Event | Region | Category | Units | Revenue VND |
| --- | --- | --- | ---: | ---: |
| E1 | HN | book | 2 | 100,000 |
| E2 | HCM | book | 1 | 60,000 |
| E3 | HN | book | 1 | 30,000 |
| E4 | HN | pen | 4 | 20,000 |
| E5 | HCM | book | 1 | 80,000 |

If we **group by region**, we get two sets of records:

~~~text
HN  -> [E1, E3, E4]
HCM -> [E2, E5]
~~~

If we **aggregate by region**, we get a table with fewer rows:

| Region | Event Count | Total Units | Total Revenue VND |
| --- | ---: | ---: | ---: |
| HN | 3 | 7 | 150,000 |
| HCM | 2 | 2 | 140,000 |
| **Total** | **5** | **9** | **290,000** |

If we **partition by region**, the system might decide to route all HN records to one worker and all HCM records to another worker. Partitioning does not require summing, nor does it necessarily produce a grouped table for users to view: it may simply be a way to divide work and storage locations.

The three outcomes are related but not identical. A practical transformation pipeline is often **partition → group by key → local aggregate → merge results**.

## 3. Group Keys and Data Semantics

A **group key** is an attribute or combination of attributes used to determine whether two records belong to the same group. Examples:

- By region: `region`.
- By product category: `category`.
- By region and category pair: `(region, category)`.
- By UTC date: the date computed from the event timestamp after time-zone normalization.

When grouping by **(region, category)**, the example above yields:

| Group Key | Events | Total Units | Revenue VND |
| --- | --- | ---: | ---: |
| (HN, book) | E1, E3 | 3 | 130,000 |
| (HN, pen) | E4 | 4 | 20,000 |
| (HCM, book) | E2, E5 | 2 | 140,000 |

Key definition is part of the **data contract**:

- Are `"HN"` and `"hn"` the same region? Normalization must be decided.
- Should unknown region values be grouped into an `UNKNOWN` group, or rejected?
- Is a date-based key in UTC, Vietnam time (UTC+7), or the customer's time zone?
- In an access-controlled system, is grouping by customer ID allowed, or only by an anonymized key?

Without agreeing on these rules, seemingly identical grouping operations can return different results.

### Composite Keys Should Not Be Concatenated Arbitrarily

With two components, keys like `region + "|" + category` can collide: `("A|B", "C")` and `("A", "B|C")` both produce `"A|B|C"`. You can use a composite key structure or canonical encoding, such as `JSON.stringify([region, category])` after validating both are normalized strings. With JavaScript `Map`, two separately created arrays have distinct reference identities; using a fresh array directly as the key each time will **not** group elements by value.

## 4. Design the Input Contract Before Computing

Define an explicit sales event:

~~~typescript
type Sale = Readonly<{
  id: string;          // unique identifier for each event
  region: string;      // e.g. "HN", "HCM", already normalized
  category: string;    // e.g. "book", "pen"
  units: number;       // positive integer
  revenueVnd: number;  // event revenue, non-negative integer
  occurredAt: string;  // validated ISO 8601 UTC ending in Z
}>;

const sales: readonly Sale[] = [
  { id: "E1", region: "HN", category: "book", units: 2,
    revenueVnd: 100_000, occurredAt: "2026-12-10T09:00:00Z" },
  { id: "E2", region: "HCM", category: "book", units: 1,
    revenueVnd: 60_000, occurredAt: "2026-12-10T09:05:00Z" },
  { id: "E3", region: "HN", category: "book", units: 1,
    revenueVnd: 30_000, occurredAt: "2026-12-10T09:10:00Z" },
  { id: "E4", region: "HN", category: "pen", units: 4,
    revenueVnd: 20_000, occurredAt: "2026-12-10T10:00:00Z" },
  { id: "E5", region: "HCM", category: "book", units: 1,
    revenueVnd: 80_000, occurredAt: "2026-12-10T10:30:00Z" }
];
~~~

In this example, `revenueVnd` **is already the total revenue of the event**. If the data had `unitPriceVnd`, you would need to multiply by units according to pricing/discount rules before aggregating; do not conflate the two fields. All revenues are assumed to be in the same unit (VND); adding VND and USD together does not produce a meaningful sum.

`Readonly` expresses the intent not to mutate fields in TypeScript, but **does not validate JSON at runtime** and does not freeze objects. Before transforming, the ingestion boundary must verify:

1. `id` is non-empty and qualifies as a unique identifier; handle replayed or duplicate events per policy.
2. `region` and `category` are valid, canonically formatted, and have a missing-value policy.
3. `units` is a positive safe integer; `revenueVnd` is a non-negative safe integer.
4. `occurredAt` is a valid timestamp with a defined offset converted to canonical UTC.
5. Event status matches report criteria (e.g., completed transactions only, with refunds handled by separate rules).

In this lesson, these preconditions are assumed satisfied so we can focus on the transformations. Do not use grouping code to silently fix invalid data.

## 5. Grouping: From a Flat List to Multiple Sets

A general implementation in TypeScript:

~~~typescript
function groupByKey<T>(
  values: readonly T[],
  keyOf: (value: T) => string
): ReadonlyMap<string, readonly T[]> {
  const result = new Map<string, T[]>();

  for (const value of values) {
    const key = keyOf(value);
    const bucket = result.get(key);
    if (bucket === undefined) {
      result.set(key, [value]);
    } else {
      bucket.push(value);
    }
  }

  return result;
}

const byRegion = groupByKey(sales, sale => sale.region);
console.log(byRegion.get("HN")?.map(sale => sale.id));
// ["E1", "E3", "E4"]

const byRegionAndCategory = groupByKey(
  sales,
  sale => JSON.stringify([sale.region, sale.category])
);
console.log(byRegionAndCategory.get(JSON.stringify(["HN", "book"]))?.length);
// 2
~~~

The function does not mutate `Sale` objects and creates a separate group structure. It performs local mutation inside the `Map` and arrays to avoid copying on every iteration. `ReadonlyMap` and `readonly T[]` declare read-only intent to TypeScript callers, **not runtime immutability guarantees**; if safety against untrusted code is needed, copy or freeze structures under an appropriate policy.

With a hash table and well-distributed keys, grouping `n` records typically takes **O(n)** expected time, plus memory for `n` record references and group buckets. Actual cost and traversal order depend on implementation.

**When should you group into arrays?** When the next step needs to inspect all elements of each group (e.g., picking the three most expensive orders per region, comparing events within a group). If only counts or sums are needed, retaining entire arrays wastes memory; **aggregate directly**.

## 6. Aggregation: Multiple Records into One Summary State

Aggregation defines a **summary state** and a rule for updating that state as new records arrive. In the example, each region needs three metrics:

~~~typescript
type Totals = Readonly<{
  saleCount: number;
  units: number;
  revenueVnd: number;
}>;

function emptyTotals(): Totals {
  return { saleCount: 0, units: 0, revenueVnd: 0 };
}

function checkedAdd(a: number, b: number): number {
  const total = a + b;
  if (!Number.isSafeInteger(total)) {
    throw new Error("Total exceeds safe integer range");
  }
  return total;
}

function totalsOf(sale: Sale): Totals {
  return {
    saleCount: 1,
    units: sale.units,
    revenueVnd: sale.revenueVnd
  };
}

function combineTotals(a: Totals, b: Totals): Totals {
  return {
    saleCount: checkedAdd(a.saleCount, b.saleCount),
    units: checkedAdd(a.units, b.units),
    revenueVnd: checkedAdd(a.revenueVnd, b.revenueVnd)
  };
}

function summarizeByRegion(
  values: readonly Sale[]
): ReadonlyMap<string, Totals> {
  const result = new Map<string, Totals>();
  for (const sale of values) {
    const previous = result.get(sale.region) ?? emptyTotals();
    result.set(
      sale.region,
      combineTotals(previous, totalsOf(sale))
    );
  }
  return result;
}

const summary = summarizeByRegion(sales);
console.log(summary.get("HN"));
// { saleCount: 3, units: 7, revenueVnd: 150000 }
console.log(summary.get("HCM"));
// { saleCount: 2, units: 2, revenueVnd: 140000 }
~~~

Here, the loop holds only one `Totals` per region instead of keeping lists of all events per group. With `n` records and `k` distinct keys, expected time is **O(n)** and auxiliary memory for summary state is typically **O(k)**. Of course, if `k` approaches `n` (every record has a unique key), the memory savings shrink.

### Not Every Aggregation Is a Sum

| Goal | State to Store | Final Result |
| --- | --- | --- |
| Count | `count` | Number of records. |
| Sum | `sum` | Sum of valid values. |
| Mean (average) | `sum` and `count` | `sum / count` if `count > 0`. |
| Min / Max | `min` or `max`, plus empty state | Extremum or no result. |
| Conversion rate | Conversions and eligible count | `conversions / eligible` if denominator is positive. |
| Exact distinct count | Set of seen keys | Set size; cost grows with key count. |

**Averages cannot be combined by averaging two averages** when subgroup sizes differ. For example, group A has one value `10`, group B has nine values `0`: the true mean is `1`, whereas the average of `10` and `0` is `5`. Combine sums and counts first, then divide:

~~~text
sumA = 10, countA = 1
sumB =  0, countB = 9

mean = (sumA + sumB) / (countA + countB) = 1
~~~

For empty sets, never divide by 0; represent "no result" explicitly. If data contains `null`, declare whether it is ignored or treated as a special group; never silently substitute `0` for `null`.

## 7. Partitioning: Splitting Data for Storage and Execution

**Partitioning** splits a dataset into subsets according to a rule. It serves several purposes:

- **Hash partition (by key):** routes records with the same key to the same place, suited for local per-key aggregation.
- **Range partition:** splits by time, value intervals, or identifier ranges for range scans.
- **Time partition:** e.g., daily data files in UTC, aiding time-bounded querying or retention.
- **Predicate split:** separates valid records from error records in a pipeline.
- **Batch size split:** divides into chunks of `n` records for parallelism, though the same key may appear across multiple batches.

Key-based partitioning is not the same as grouping for display. One partition holds **multiple keys**; the goal is to determine where processing occurs, not to render each key as a separate group.

### Deterministic Key Partitioning Example

The hash function below only illustrates assigning a region to a bucket. It is not a cryptographic algorithm or a production-grade load-balancing strategy.

~~~typescript
function hashKey(key: string): number {
  let hash = 2166136261;
  for (const char of key) {
    hash ^= char.codePointAt(0)!;
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function partitionByRegion(
  values: readonly Sale[],
  partitionCount: number
): readonly (readonly Sale[])[] {
  if (!Number.isSafeInteger(partitionCount) || partitionCount <= 0) {
    throw new Error("partitionCount must be a positive integer");
  }

  const partitions: Sale[][] = Array.from(
    { length: partitionCount },
    () => []
  );

  for (const sale of values) {
    const bucket = hashKey(sale.region) % partitionCount;
    partitions[bucket].push(sale);
  }
  return partitions;
}

const partitions = partitionByRegion(sales, 3);
// All events with the same region go to the same bucket.
// A single bucket may still contain multiple distinct regions.
~~~

For a partition to be valid, each input record must appear **exactly once** across the output partitions, unless the contract intentionally allows replication or filtering. Furthermore, hashing and key-normalization rules must match across all workers. Changing `partitionCount` can move many keys to different buckets; real systems often need re-partitioning plans, versioning, or consistent key distribution.

### Date Partitioning Can Produce Different Results

An event at `2026-12-10T23:30:00Z` belongs to **December 10 in UTC**, yet is already **December 11 in Vietnam (UTC+7)**. Partitioning by UTC date versus local date produces two different distributions. Contracts must state time zone, date-boundary rules, and how timestamps without offsets are handled.

If `occurredAt` is already normalized and validated as a fixed-format ISO UTC string, `sale.occurredAt.slice(0, 10)` yields the UTC date key. Do not apply string slicing to unvalidated timestamps or arbitrary offsets.

## 8. Partial Aggregation and Merging Results

To leverage multiple threads, workers, or machines, each partition can be aggregated first:

~~~mermaid
flowchart LR
    A[Sales: validated data] --> P[Partition / Batch]
    P --> W1[Worker 1: local aggregation]
    P --> W2[Worker 2: local aggregation]
    P --> W3[Worker 3: local aggregation]
    W1 --> M[Merge state by key]
    W2 --> M
    W3 --> M
    M --> O[Final result]
~~~

Aggregation via `Totals` has an **identity element** `(0, 0, 0)` and a `combineTotals` operation. Over exact integers within the safe range, this combine operation is **associative**:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c).
\]

Consequently, the system can merge intermediate results in different grouping orders while preserving the same result. Example:

~~~typescript
function mergeRegionSummaries(
  parts: readonly ReadonlyMap<string, Totals>[]
): ReadonlyMap<string, Totals> {
  const merged = new Map<string, Totals>();
  for (const part of parts) {
    for (const [region, totals] of part) {
      const previous = merged.get(region) ?? emptyTotals();
      merged.set(region, combineTotals(previous, totals));
    }
  }
  return merged;
}

const partialSummaries = partitions.map(summarizeByRegion);
const mergedSummary = mergeRegionSummaries(partialSummaries);
console.log(mergedSummary.get("HN")?.revenueVnd); // 150000
~~~

**Distinguish two ways of splitting:** If already partitioned by the group key `region`, all records for one region live in the same partition; per-region results need no cross-partition merging. However, when splitting by **ingestion batch, date, or a shard key other than the group key**, a region can appear across multiple partitions, making result merging mandatory.

Properties to verify before parallelizing:

1. **Associativity:** Can intermediate states be merged regardless of how batches are split?
2. **Identity:** What is the empty state, and does merging it leave results unchanged?
3. **Precision:** Integer sums must not overflow; floating-point sums can differ slightly when addition order changes due to rounding error.
4. **Duplicate events:** If the same event is processed in two partitions, merging sums still double-counts. Associativity does not replace ID-based deduplication.
5. **Input immutability:** Each worker needs a clear snapshot/partition to avoid overlapping writes to the same data.

Some statistics such as exact median or exact quantiles typically require retaining more state than sums and counts; they cannot be assumed mergeable via a single scalar number. Approximate algorithms with explicitly defined error bounds may be used when optimizing memory.

## 9. Expressing the Same Ideas in SQL

SQL has its own constructs for these transformations. Given a `sales` table with columns `id`, `region`, `category`, `units`, `revenue_vnd`, `occurred_at`:

~~~sql
SELECT
    region,
    category,
    COUNT(*) AS sale_count,
    SUM(units) AS total_units,
    SUM(revenue_vnd) AS total_revenue_vnd
FROM sales
GROUP BY region, category
ORDER BY region, category;
~~~

`GROUP BY` defines the groups, while `COUNT` and `SUM` perform aggregation. `ORDER BY` determines output presentation order, since SQL does not guarantee row order without explicit sorting.

**Note on NULL:** In SQL, rows with `NULL` group keys are typically gathered into a single group for `GROUP BY`; `COUNT(*)` counts rows, whereas `COUNT(column)` and `SUM(column)` ignore `NULL` in that column. That does not mean the application should treat a missing region as a real region. Decide whether to exclude, bucket into `unknown`, or reject at the ingestion boundary.

### `GROUP BY` Differs from `PARTITION BY` in Window Functions

A `GROUP BY` aggregation **reduces row count** to one row per group. By contrast, `PARTITION BY` inside a **window function** computes over groups of rows while typically **retaining every original row**:

~~~sql
SELECT
    id,
    region,
    revenue_vnd,
    SUM(revenue_vnd) OVER (
        PARTITION BY region
        ORDER BY occurred_at, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue_vnd
FROM sales
ORDER BY region, occurred_at, id;
~~~

The query above computes running revenue within each region ordered by event. Here `PARTITION BY` is a **logical partition for the window computation**. It does not necessarily match how the database stores the table in **physical partitions** on disk.

## 10. Continuous and Time-Windowed Aggregation

In event streams, data arrives incrementally with no "all records present" cutoff. We must define **windows** and result finalization timing:

- **Tumbling window:** each event belongs to one fixed, non-overlapping interval (e.g., each UTC hour).
- **Sliding/hopping window:** overlapping intervals advancing by a step; one event can belong to multiple windows.
- **Session window:** groups events separated by gaps within an inactivity/timeout threshold.

Example aggregating revenue by region and UTC hour:

~~~text
key = (region, hourBucketUtc(occurredAt))
state[key] = combineTotals(state[key], totalsOf(sale))
~~~

**Event time** is when the business event occurred; **processing time** is when the system receives/processes it. An event from 09:59 may arrive at 10:05. When using event time, the system must define how to handle late records, such as:

1. Allowing updates to old windows within a bounded lateness period.
2. Emitting correction records (updates/retractions) downstream.
3. Routing excessively late events to a separate queue for policy-based handling.

A **watermark** is how a streaming system estimates event-time progress to decide when a window is eligible to close; watermarks do not guarantee old events will never arrive. Publish explicit **allowed lateness** and result-correction policies. If messages are redelivered after network errors, idempotency/deduplication or equivalent processing guarantees are needed to avoid double-counting sums.

## 11. Correct Partitioning Can Still Be Slow If Skewed

Suppose 90% of records have `region = "HN"`. When hash-partitioning by `region`, all HN data piles onto one worker while others sit mostly idle. This is **data skew / hot key**.

Some mitigation approaches:

| Problem | Approach | Trade-off |
| --- | --- | --- |
| One key is huge, aggregation is mergeable | Split the hot key into sub-keys (salting), aggregate each part, then merge by original key. | Adds an extra merge pass and mapping rules. |
| Queries are mostly time-based | Partition by time ranges, optionally with a secondary key. | One logical key spans multiple partitions. |
| Group key count approaches record count | Avoid materializing arrays per group; consider sorting or streaming. | Can increase CPU or I/O cost. |
| Keys or worker count changes | Design re-partitioning and state-migration mechanisms. | Operational and data-consistency overhead. |
| Worker runs out of memory while grouping | Pre-aggregate early, spill to disk, or process in batches. | Increases I/O and latency. |

No partitioning strategy is optimal for every query. The best key for storage may differ from the key needed for reporting. Data movement (*shuffle*) cost between workers sometimes exceeds the addition itself.

## 12. DOP: Batch Processing, Locality, and SIMD

For a few thousand records, a `Map` and clear functions are readable and fast enough. For millions of records, data layout can significantly impact performance.

**Array of Structures (AoS)** places attributes of the same record side by side:

~~~text
[{region, units, revenue}, {region, units, revenue}, ...]
~~~

**Structure of Arrays (SoA)** places values of the same column side by side:

~~~text
regionCode: [0, 1, 0, 0, 1, ...]
units:      [2, 1, 1, 4, 1, ...]
revenue:    [100000, 60000, 30000, 20000, 80000, ...]
~~~

When computations only touch `units` and `revenue`, contiguous arrays can improve access locality and reduce object overhead. When group keys are strings, they can be encoded as integers after validation to reduce comparison/hashing costs, alongside an explicitly managed lookup table.

Example summing a column filtered by region code:

~~~typescript
function sumRegionRevenue(
  regionCode: Uint16Array,
  revenueVnd: Float64Array,
  target: number
): number {
  if (regionCode.length !== revenueVnd.length) {
    throw new Error("Columns have different lengths");
  }

  let sum = 0;
  for (let i = 0; i < regionCode.length; i++) {
    if (regionCode[i] === target) {
      sum = checkedAdd(sum, revenueVnd[i]);
    }
  }
  return sum;
}
~~~

This code illustrates **columnar access**. `Float64Array` does not enforce safe integers, so values and sums must be checked under contract at ingestion. If revenue can exceed safe integer bounds, choose another storage type—such as big integers/decimals as required—and a corresponding addition method.

**SIMD** suits identical arithmetic operations across many contiguous elements best. For `GROUP BY` involving key hashing, conditional branches, and updating scattered buckets, vectorization gains are harder to predict. Never assume merely using `TypedArray` makes the compiler/JIT automatically apply SIMD or run faster. Measure throughput, allocations, cache misses, and shuffle overhead on real data before restructuring.

### Connection to ECS

In an **Entity Component System**, a system can aggregate total damage received per entity group, or partition entities for parallel execution. The same principles apply:

- Each entity must belong strictly to the partition assigned by the schedule; do not write concurrently to the same component without synchronization.
- If only computing totals, the system needs only an accumulator, not an array of all entities in each group.
- When two workers compute partial summaries, merging must preserve arithmetic rules and entity identities.
- Rendering/analytics reads completed snapshots rather than state concurrently written without ordering by multiple systems.

## 13. Invariants to Test

When designing a pipeline, turn these properties into testable assertions:

| Property | Illustrative Check |
| --- | --- |
| **Partition coverage** | Total records across partitions equals input record count when not filtering/replicating. |
| **No duplicate across partitions** | Each event ID appears in exactly one partition. |
| **Correct group key** | Every element in a group has a key matching the published group key. |
| **Sum conservation** | Sum of group revenues equals total revenue of all valid input records. |
| **Merge equivalence** | Batch aggregation followed by merge equals single-pass aggregation. |
| **Input immutability** | Transformation functions do not mutate input records. |
| **Missing-data policy** | Null or missing keys/values are handled exactly per contract. |
| **No overflow** | Sums and counts stay within supported numeric bounds. |

Simple checks written in code:

~~~typescript
const countInPartitions = partitions.reduce(
  (sum, partition) => sum + partition.length, 0
);
console.assert(countInPartitions === sales.length);

const serial = summarizeByRegion(sales);
const distributed = mergeRegionSummaries(
  partitions.map(summarizeByRegion)
);

for (const [key, value] of serial) {
  const other = distributed.get(key);
  console.assert(other?.saleCount === value.saleCount);
  console.assert(other?.units === value.units);
  console.assert(other?.revenueVnd === value.revenueVnd);
}
~~~

These checks are illustrative and do not replace thorough testing for malformed data, duplicates, late events, empty partitions, and boundary values. In particular, if a key has a heavily skewed distribution, test both load and memory usage.

## 14. Common Design Mistakes

| Practice | Consequence | Improvement |
| --- | --- | --- |
| Using an ad-hoc group key | Regions/categories merged mistakenly, inconsistent results | Define key normalization and encoding in the contract. |
| Retaining all records in every group just to sum | Memory grows with record count | Accumulate summary state per key directly. |
| Merging batch averages via unweighted average | Wrong when batch sizes differ | Merge `sum + count` first, then divide. |
| Summing revenues of different currencies | Meaningless totals | Group by currency or convert using documented rules and rates. |
| Assuming every message arrives only once | Double-counting on retries | Deduplicate by ID and apply idempotency policies. |
| Using local time without specifying time zone | Wrong date/hour buckets around boundaries | Normalize timestamps; state event time and time zone explicitly. |
| Hash-partitioning while ignoring hot keys | One worker becomes a bottleneck | Measure skew; salt mergeable keys or switch strategy. |
| Summing floats in arbitrary order while expecting bitwise identical results | Slight differences due to rounding | Use appropriate numeric types; state tolerances or merge order. |
| Equating SQL `PARTITION BY` with physical partitions | Misunderstanding semantics and query cost | Distinguish logical windowing from storage layout. |
| Optimizing for SIMD before measuring | Added complexity without guaranteed speedup | Profile bottlenecks and optimize required structures first. |

## 15. Practice Exercises

**Exercise 1 — Multi-key Grouping.** Using the dataset at the start of the lesson, compute revenue by `(region, category)`. Verify that `HN-book` is 130,000 VND, `HN-pen` is 20,000 VND, and `HCM-book` is 140,000 VND. If display order must be stable, sort by key before outputting results.

**Exercise 2 — True Average.** One worker processes 2 records with revenues 20,000 and 40,000; another worker processes 8 records, each 10,000. What is the true average?

*Hint:* Total is 140,000 VND across 10 records, so the average is **14,000 VND**. The average of the two means 30,000 and 10,000 is 20,000, which is wrong.

**Exercise 3 — Batch Splitting.** 1,000,000 events are split into 100 batches of 10,000 events each to aggregate revenue by region. A region appears across multiple batches. What intermediate result must be stored to merge accurately?

*Hint:* Each batch returns a map `region -> (saleCount, units, revenueVnd)`. Merge corresponding entries by key; there is no need to send all raw events to one central worker.

**Exercise 4 — Late Events.** A daily UTC report has already published revenue for Dec 10. On Dec 12, a valid transaction arrives with `occurredAt` on Dec 10. Choose a policy: update the old report, reject it, or record a separate adjustment. Specify required notifications/traceability; do not arbitrarily add the event into the processing date.

**Exercise 5 — Skewed Partitioning.** 95% of records use a single region code. Why does hashing by region fail to utilize eight workers well, even if the hash function is very fast? When only computing sums and counts, explain how to split the hot key into sub-keys and merge afterward.

## 16. Key Takeaways

- **Grouping** collects records by key; **partitioning** decides how data or work is split; **aggregation** reduces multiple records into summary state.
- **Define the contract first:** key semantics, units, timestamps, duplicates, missing values, and numeric bounds.
- If only computing sums/counts, **direct per-key aggregation** typically uses far less memory than building arrays for every group.
- For aggregations with **mergeable state**, compute per batch/partition and merge; averages require `sum` and `count`, not a single mean scalar.
- **Partitioning does not automatically guarantee load balance or correctness.** Account for data skew, late events, worker count, and atomicity when updating state.
- **DOP connects understandable design with performance:** establish explicit processing contracts first, then consider SoA, batching, locality, and SIMD when measurements show real need.

**Final Question:** When a pipeline says "group by key then sum," can you identify **what valid input is, how keys are normalized, which partition each record enters, how intermediate state is merged, and how results will be corrected if data arrives late**?
