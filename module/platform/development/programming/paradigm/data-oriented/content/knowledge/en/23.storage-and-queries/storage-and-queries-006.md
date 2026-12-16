# Grouped Aggregation and Data Partitioning

In **DATA_ORIENTED_PROGRAMMING**, many tasks do not need individual records—they need **grouped results**: total study time by course, daily revenue, event counts by type, or entity status statistics. When data is large, you cannot assume you can load all records into an array and call `groupBy`. You must decide **which keys to group by**, **where to hold aggregation state**, **how to partition data**, and **when results can be published**.

**Grouped aggregation** transforms many records into a result set keyed by group. **Data partitioning** divides data into parts by explicit rules for storage, querying, processing, or distributing work. The two techniques are tightly related yet not synonymous: you can partition to reduce data read, or partition so records belonging to the same group reach the same compute node.

This lesson belongs to the **Storage and Queries** chapter of the **DATA_ORIENTED_PROGRAMMING** module. Its focus is clear data contracts, separating transformations from storage models, controlling mutable state and memory, and then weighing cache locality, batch processing, ECS, and SIMD when paths are hot enough. We will build a verifiable TypeScript/Node.js example and then scale out to large datasets, disk partitioning, and multi-worker systems.

## 1. Learning Objectives

After this lesson, you will be able to:

- Precisely specify **grouping keys**, aggregate functions, filter conditions, numeric bounds, and rules for `null`, duplicate records, and time.
- Distinguish `GROUP BY` from storage/distribution `PARTITION BY`, as well as the roles of `WHERE`, `HAVING`, `ORDER BY`, and window functions.
- Compare **hash aggregation**, **sort/streaming aggregation**, and **partial aggregation + merge** strategies.
- Explain why hash aggregation uses memory proportional to **distinct group count**, not just batch size.
- Choose **hash partitioning**, **range/time partitioning**, or hybrid partitioning by workload, and understand when **partition pruning** vs. **shuffling** applies.
- Write a TypeScript example aggregating by `(courseId, dayUTC)`, partitioning with a deterministic hash function, merging partial results, and verifying correctness against a single-pass baseline.
- Recognize data **skew**, hot keys, too many small partitions/files, duplicate events, and retry bugs.
- Design spill-to-disk strategies, external merges, bounded batches and state, and versioned hash/partitioning rules.
- Measure throughput, peak memory, I/O, and output correctness before optimizing with columns, ECS, or SIMD.

## 2. Ask the Business Question Before Picking an Algorithm

Suppose a learning platform receives events shaped like:

```json
{
  "eventId": "EV-1001",
  "courseId": "CO-A",
  "occurredAt": "2025-06-15T10:20:30.000Z",
  "durationMs": "2000"
}
```

The business requires a report **per course, per UTC day**:

- Number of events recorded in the group.
- Total study duration in **milliseconds**, exact as an integer.

The grouping key is the **pair `(courseId, dayUTC)`**, where `dayUTC` comes from the UTC instant of `occurredAt`. Events for `CO-A` on two different days do **not** belong to the same group. Two distinct events in the same course/day **belong to the same group**, even when `durationMs = 0`.

| `eventId` | `courseId` | UTC Day | Duration (ms) |
| --- | --- | --- | ---: |
| EV-01 | CO-A | 2025-06-15 | 2,000 |
| EV-02 | CO-B | 2025-06-15 | 1,000 |
| EV-03 | CO-A | 2025-06-15 | 500 |
| EV-04 | CO-A | 2025-06-16 | 2,000 |
| EV-05 | CO-B | 2025-06-15 | 0 |

Expected result:

| `courseId` | `dayUTC` | `eventCount` | `totalDurationMs` |
| --- | --- | ---: | ---: |
| CO-A | 2025-06-15 | 2 | 2,500 |
| CO-A | 2025-06-16 | 1 | 2,000 |
| CO-B | 2025-06-15 | 2 | 1,000 |

Note: in this example **each row is one event to count**. If the same `eventId` is redelivered due to retries, the problem needs a separate deduplication contract; never report duplicate-inflated counts as unique events.

## 3. The Grouping Key Contract Determines the Result

An aggregation operator can be described as:

```text
Input : Event[]
Key   : key(event) = (courseId, dayUTC)
Value : (count = 1, durationMs = event.durationMs)
Reduce: add count and durationMs within the same key
Output: one GroupSummary per distinct key
```

Decisions that cannot be skipped:

1. **What is the key?** `courseId` or `(courseId, dayUTC)`? Is it case-sensitive, whitespace-sensitive, or Unicode-normalized?
2. **Which timezone defines the day?** A UTC day differs from a local-timezone day near midnight. Regional reports must specify an IANA time zone and DST policy.
3. **Missing keys:** is `courseId = null` or a missing property rejected, bucketed into "unknown," or dropped? There is no universal default across businesses.
4. **Negative values and units:** are negative durations valid? Is `durationMs` an integer, float, or string? Can sums overflow?
5. **Uniqueness:** do multiple rows with the same `eventId` count as distinct events or retries? If deduplicating, is it by `eventId` or `(eventId, sourceVersion)`?
6. **Result ordering:** a hash table guarantees no business order. If an API requires sorting by day then course, specify and add a sort step.
7. **Publication timing:** do totals count events arrived so far, or final end-of-day totals? Can late-arriving data revise published results?

Do not use `Map<object, ...>` in JavaScript with freshly allocated `{ courseId, dayUTC }` objects per row expecting equal contents to share one key. `Map` compares object keys by **identity**, not structural equality. Use a two-level `Map<courseId, Map<dayUTC, ...>>`, a canonical string key, or a key type with explicit equality/hashing rules.

## 4. `GROUP BY` in SQL and the Questions It Answers

An illustrative query, assuming the table already stores `day_utc` computed under proper UTC rules:

```sql
SELECT
    course_id,
    day_utc,
    COUNT(*) AS event_count,
    SUM(duration_ms) AS total_duration_ms
FROM learning_events
WHERE day_utc >= DATE '2025-06-01'
  AND day_utc <  DATE '2025-07-01'
GROUP BY course_id, day_utc
HAVING COUNT(*) >= 2
ORDER BY day_utc, course_id;
```

In this query:

- `WHERE` filters **input rows before grouping**, cutting processed data.
- `GROUP BY` defines each `(course_id, day_utc)` pair as one group.
- `COUNT(*)` counts all filtered rows, whereas `COUNT(duration_ms)` typically **skips NULLs** in that column.
- `SUM(duration_ms)` aggregates non-null values per SQL semantics; for a group containing only NULLs, many DBs return `NULL` rather than `0`.
- `HAVING` filters **groups after aggregation**, never replacing `WHERE`.
- `ORDER BY` sets output order; without it, never rely on incidental result ordering.

**SQL arithmetic does not automatically match TypeScript.** `SUM` over integers/decimals has DBMS- and type-dependent range and overflow rules. If totals can grow large, choose `DECIMAL` or a sufficiently wide type per contract. Never switch to `FLOAT` when duration or money requires exact precision.

### `NULL` in Grouping vs. `NULL` in Counting

In SQL, `GROUP BY` typically places `NULL` keys together in one group, even though `NULL = NULL` does not return `TRUE` in SQL expressions. That does **not** mean a record missing `course_id` should automatically be grouped with others: the `NULL` policy belongs in the data contract.

Additionally, `GROUP BY` **reduces rows** to one row per group. **Window functions** like `SUM(duration_ms) OVER (PARTITION BY course_id)` typically **preserve original rows** and attach window results; `PARTITION BY` in a window function does not mean physical table partitioning on disk.

## 5. Three Ways to Execute Grouped Aggregation

### 5.1. Hash Aggregation

For each record, compute the group key, look up its accumulator in a hash table, and update it:

```text
groups = Map<GroupKey, Accumulator>
for each event:
    key = keyOf(event)
    acc = groups.get(key) or zeroAccumulator()
    acc.count += 1
    acc.totalDurationMs += event.durationMs
return groups
```

Expected cost is roughly **`O(N)` hash-table operations** for `N` records, depending on hash quality, key size, collisions, allocations, and memory pressure. Memory grows primarily with **`U` = number of distinct group keys**, not just batch element count.

If there are 100 million records yet only 50 groups, the accumulator table is tiny. If all 100 million records carry distinct keys, the hash table grows nearly as large as the record count.

### 5.2. Sort-Based Aggregation

If data is sorted by **the full group key**, records of each group appear contiguously. You only need an accumulator for the **current group**, emitting results whenever the key changes:

```text
currentKey = none
currentAcc = zero
for event in input sorted by group key:
    if keyOf(event) != currentKey:
        emit(currentKey, currentAcc)  // if group exists
        currentKey = keyOf(event)
        currentAcc = zero
    add(currentAcc, event)
emit(last group)
```

Aggregation state can be **`O(1)` in group count**, plus read/write buffers, **provided** the source is sorted and outputs stream out. However, **sorting** input is not free: in-RAM sorting typically takes `O(N log N)` comparisons and memory; external sorting uses temporary files and multiple I/O passes.

### 5.3. Streaming Aggregation When the Source Is Already Ordered

A query reading an index ordered by `(course_id, day_utc)` or pre-sorted files can scan and combine **without re-sorting**. The requirement is that the order is genuinely guaranteed by the source under matching key-comparison rules; never inspect a few leading rows and assume the rest is sorted.

| Strategy | Needs sorted input? | Group state in RAM | Dominant costs |
| --- | --- | --- | --- |
| Hash aggregation | No | `O(U)` | Hashing, key materialization, memory pressure |
| Sort then aggregate | No, must sort | Depends on sort; merge holds few groups | Sorting, spill/I/O |
| Stream over sorted source | Yes | One active group | Sequential I/O, group-boundary checks |
| Partial aggregate + merge | No | Depends on groups/batch/partition | Shuffling, merging, synchronization |

When comparing, evaluate the **whole pipeline**: to group by a new unindexed key, scan + hash can beat sorting; if many queries reuse that order, a sorted layout/index may justify its write cost.

## 6. What Makes an Aggregation State Mergeable?

Batch processing and partitioning typically require merging **partial results**. To remain correct, accumulators need an explicit associative merge operation.

| Statistic | Partial state | Merge operation |
| --- | --- | --- |
| `COUNT(*)` | `count` | Add `count`s |
| Exact `SUM` | `sum` | Add `sum`s in a wide-enough numeric domain |
| `MIN` / `MAX` | `min` / `max` or empty state | Take min/max |
| `AVG` | **`(sum, count)`** | Sum components, divide only at the end |
| Variance | `(count, mean, M2)` or compatible math state | Use a numerically stable two-group combination formula |
| Exact distinct count | ID set or external dedup algorithm | Set union / global deduplication |
| Approximate distinct count | Sketch like HyperLogLog with fixed parameters/contract | Merge compatible sketches, accepting bounded error |

**Common mistake:** averaging each batch and then averaging the batch averages:

```text
Batch A: count=2, sum=20, avg=10
Batch B: count=8, sum=160, avg=20
Wrong average:   (10 + 20) / 2 = 15
Correct average: (20 + 160) / (2 + 8) = 18
```

`(sum, count)` is mergeable state. With `bigint` or exact integers, addition is associative over the mathematical integers as long as no finite-width overflow wraps. With `float`, changing addition order across partitions can alter rounding; bitwise reproducibility requires a fixed reduction strategy.

Metrics such as **exact median**, exact `COUNT DISTINCT` over wide ID domains, or order-dependent stateful updates do **not naturally have** constant-size mergeable accumulators. Choose algorithms and accept their memory/I/O costs.

## 7. Physical Partitioning, Logical Partitioning, and Worker Distribution

**Storage partitioning** may live in directory layouts, database table partitions, shards, or separate files. **Processing partitioning** determines how records/batches route to workers or reducers. The two schemes **can differ**:

```text
Storage: partitioned by day to scan one month fast
    day=2025-06-15/...
    day=2025-06-16/...

Processing: shuffled by hash(courseId)
    worker 0: CO-A, CO-D...
    worker 1: CO-B, CO-E...
    worker 2: CO-C, CO-F...
```

One physical partition can hold many groups, and one logical group can span many physical partitions. Computing total duration by **`courseId` across an entire month** still requires **merging partials across days under the same key**.

### Three Common Strategies

| Partitioning | Partition function | Helpful for | Trade-offs |
| --- | --- | --- | --- |
| **Hash partition** | `hash(groupKey) % P` | Spreading groups fairly evenly when keys/hash distribute well | Date-range queries may touch all partitions; changing P usually remaps keys |
| **Range/time partition** | Day/month or value intervals | Time filters, retention, dropping old data, partition pruning | Uneven volume over time; multi-day groups require merging |
| **Hybrid partition** | Day/month then key hash | Both time pruning and load splitting within each period | More partitions/files, complex metadata and routing rules |

**Purpose dictates the partition key.** If most queries read a single month, monthly partitions help greatly. If most computations group by a well-distributed key, hashing by that key co-locates records needing merging. Neither hash nor time partitioning is universally better.

## 8. Where Must Records of the Same Group Key Land?

For a global aggregation by key `K`, the critical routing requirement when sending data to reducers is:

```text
If key(a) = key(b)
then partition(a) = partition(b)
```

This holds with `partition = hash(key) mod P` using **the exact same key encoding, hash function, and P** everywhere. Different keys do not need to land in different partitions; hash/partition collisions merely share a reducer without **corrupting group boundaries**, as long as aggregation inside the partition still keys by the full group key.

For multi-field keys, **never concatenate strings ambiguously**:

```text
("AB", "C")  → "ABC"
("A",  "BC") → "ABC"  // collision from broken key encoding!
```

Instead use an unambiguous tuple encoding: canonical JSON array, length-prefixed encoding, or a versioned binary encoder with explicit delimiters/escaping. In this lesson's TypeScript example, the key uses `JSON.stringify([courseId, dayUTC])`, with both components already validated and normalized.

**Special note on duplicate events:** if deduplicating by `eventId` while retries could carry a different `courseId`, hashing by `(courseId, dayUTC)` routes them to **different partitions**. Global `eventId` deduplication cannot happen purely inside each group partition; either deduplicate by `eventId` in an earlier pass, or enforce a contract guaranteeing the same ID always maps to the same group and source version.

## 9. TypeScript Example: Data Types and Decoder

This example uses **Node.js 20+ and TypeScript**. All consecutive `ts` snippets in Sections 9–12 can be concatenated in order into one file `group-partition-demo.ts`. The sample operates on a small **in-memory** dataset to verify the contract; multi-GB file pipelines are covered separately in Section 13. Do not mistake the in-memory sample for bounded-RAM streaming.

### 9.1. Record Contract

```ts
type StudyEvent = Readonly<{
  eventId: string;
  courseId: string;
  dayUTC: string;
  durationMs: bigint;
}>;

type GroupSummary = Readonly<{
  courseId: string;
  dayUTC: string;
  eventCount: bigint;
  totalDurationMs: bigint;
}>;

const ID = /^[A-Z0-9-]{1,32}$/;
const UTC_MS =
  /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z$/;
const DECIMAL = /^(0|[1-9][0-9]*)$/;
const MAX_DURATION_MS = 86_400_000n;

function decodeEvent(input: unknown): StudyEvent {
  if (input === null ||
      typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Event must be a JSON object");
  }
  const raw = input as Record<string, unknown>;
  const fields = ["eventId", "courseId", "occurredAt", "durationMs"];
  for (const key of Object.keys(raw)) {
    if (!fields.includes(key)) {
      throw new TypeError("Unsupported field: " + key);
    }
  }
  for (const key of fields) {
    if (!Object.prototype.hasOwnProperty.call(raw, key)) {
      throw new TypeError("Missing field: " + key);
    }
  }

  if (typeof raw.eventId !== "string" ||
      !ID.test(raw.eventId) ||
      typeof raw.courseId !== "string" ||
      !ID.test(raw.courseId)) {
    throw new TypeError("Invalid ID");
  }
  if (typeof raw.occurredAt !== "string" ||
      !UTC_MS.test(raw.occurredAt)) {
    throw new TypeError("occurredAt must be UTC ISO milliseconds");
  }
  const epochMs = Date.parse(raw.occurredAt);
  if (!Number.isSafeInteger(epochMs) ||
      new Date(epochMs).toISOString() !== raw.occurredAt) {
    throw new RangeError("Invalid occurredAt");
  }
  if (typeof raw.durationMs !== "string" ||
      raw.durationMs.length > 8 ||
      !DECIMAL.test(raw.durationMs)) {
    throw new TypeError("durationMs must be a canonical integer string");
  }
  const durationMs = BigInt(raw.durationMs);
  if (durationMs > MAX_DURATION_MS) {
    throw new RangeError("durationMs out of range");
  }
  return Object.freeze({
    eventId: raw.eventId,
    courseId: raw.courseId,
    dayUTC: raw.occurredAt.slice(0, 10),
    durationMs,
  });
}
```

We use `bigint` for sums to avoid rounding when accumulating huge record counts. `dayUTC` comes from the **validated, UTC-normalized** timestamp, never `new Date().getDate()` which depends on host timezone.

Production software must also bound **raw JSON input bytes before parsing**, field counts, and nesting depth; `decodeEvent` takes an already-parsed object for illustration. To reject duplicate JSON keys, check at the parser/tokenizer level before `JSON.parse`, as duplicates cannot be detected once an object is built.

## 10. TypeScript: Single-Pass Grouping and Merging Partial Results

First, define the group key and merge function. Each `GroupSummary` holds only primitive values, retaining no references to original `StudyEvent` instances:

```ts
function keyOf(event: Pick<StudyEvent, "courseId" | "dayUTC">): string {
  return JSON.stringify([event.courseId, event.dayUTC]);
}

function merge(
  first: GroupSummary,
  second: GroupSummary
): GroupSummary {
  if (keyOf(first) !== keyOf(second)) {
    throw new Error("Cannot merge two groups with different keys");
  }
  return {
    courseId: first.courseId,
    dayUTC: first.dayUTC,
    eventCount: first.eventCount + second.eventCount,
    totalDurationMs: first.totalDurationMs + second.totalDurationMs,
  };
}

function groupRows(events: readonly StudyEvent[]): Map<string, GroupSummary> {
  const groups = new Map<string, GroupSummary>();
  for (const event of events) {
    const key = keyOf(event);
    const one: GroupSummary = {
      courseId: event.courseId,
      dayUTC: event.dayUTC,
      eventCount: 1n,
      totalDurationMs: event.durationMs,
    };
    const previous = groups.get(key);
    groups.set(key, previous === undefined ? one : merge(previous, one));
  }
  return groups;
}
```

`groupRows` returns a `Map` with **one entry per key**. The example constructs a new accumulator on merge to keep value semantics easy to observe, though that allocates inside hot loops. In production, a worker with exclusive ownership can mutate an **internal accumulator** and publish an immutable snapshot at batch end to cut allocations.

For untrusted data, if `events` was not validated beforehand, key construction and summation can violate domain/type bounds. Keep the `decode/validate → groupRows` boundary explicit.

## 11. TypeScript: Key Partitioning and Two-Phase Computation

We use 32-bit FNV-1a **solely to illustrate deterministic routing**. It is not a cryptographic hash or a defense against hash-flooding with adversarial keys.

```ts
function hashKey(key: string): number {
  let hash = 0x811c9dc5;
  for (const byte of Buffer.from(key, "utf8")) {
    hash ^= byte;
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash >>> 0; // unsigned 32-bit
}

function partitionOf(key: string, partitions: number): number {
  if (!Number.isSafeInteger(partitions) ||
      partitions < 1 || partitions > 1024) {
    throw new RangeError("Partition count must be in 1..1024");
  }
  return hashKey(key) % partitions;
}

function aggregateInBatches(
  events: readonly StudyEvent[],
  partitions: number,
  batchRows: number
): Map<string, GroupSummary> {
  if (!Number.isSafeInteger(batchRows) || batchRows < 1) {
    throw new RangeError("batchRows must be a positive integer");
  }
  if (!Number.isSafeInteger(partitions) ||
      partitions < 1 || partitions > 1024) {
    throw new RangeError("partitions must be in 1..1024");
  }

  // Illustration: one accumulator Map per shard.
  // These shards remain in RAM, not external partitioning.
  const shards: Array<Map<string, GroupSummary>> =
    Array.from({ length: partitions }, () => new Map());

  for (let offset = 0; offset < events.length; offset += batchRows) {
    // Partial aggregate bounded by one batch from existing source.
    const local = groupRows(events.slice(offset, offset + batchRows));
    for (const [key, partial] of local) {
      const shardId = partitionOf(key, partitions);
      const target = shards[shardId];
      const previous = target.get(key);
      target.set(
        key,
        previous === undefined ? partial : merge(previous, partial)
      );
    }
  }

  const result = new Map<string, GroupSummary>();
  for (const shard of shards) {
    for (const [key, summary] of shard) {
      if (result.has(key)) {
        throw new Error("Same group routed to multiple shards");
      }
      result.set(key, summary);
    }
  }
  return result;
}
```

Every partial for a given key reaches the same shard because `partitionOf(key, P)` is deterministic for the same `key` and `P`. Within each shard, merging still keys on the **full group key**, so two distinct keys colliding modulo `P` are never combined by mistake.

The example still **holds the full `events` array and all shard maps**: memory scales with `N` and `U`. Its purpose is proving equivalence between single-pass and two-phase grouped aggregation. Truly bounding memory requires replacing the source with a stream and replacing oversized shard maps with spilling/external merges in Sections 13–14.

## 12. TypeScript: Verifying Correctness and Result Ordering

```ts
function wire(
  eventId: string,
  courseId: string,
  occurredAt: string,
  durationMs: string
): unknown {
  return { eventId, courseId, occurredAt, durationMs };
}

const input = [
  wire("EV-01", "CO-A", "2025-06-15T10:20:30.000Z", "2000"),
  wire("EV-02", "CO-B", "2025-06-15T10:20:31.000Z", "1000"),
  wire("EV-03", "CO-A", "2025-06-15T10:20:32.000Z", "500"),
  wire("EV-04", "CO-A", "2025-06-16T00:00:00.000Z", "2000"),
  wire("EV-05", "CO-B", "2025-06-15T10:21:00.000Z", "0"),
].map(decodeEvent);

function canonicalOutput(groups: Map<string, GroupSummary>): string {
  return JSON.stringify(
    [...groups.entries()]
      .sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)
      .map(([, value]) => ({
        courseId: value.courseId,
        dayUTC: value.dayUTC,
        eventCount: value.eventCount.toString(),
        totalDurationMs: value.totalDurationMs.toString(),
      }))
  );
}

const onePass = groupRows(input);
const partitioned = aggregateInBatches(input, 3, 2);

if (canonicalOutput(onePass) !== canonicalOutput(partitioned)) {
  throw new Error("Partitioned aggregation is not equivalent to one pass");
}
if (onePass.size !== 3 ||
    onePass.get(keyOf({ courseId: "CO-A", dayUTC: "2025-06-15" }))
      ?.totalDurationMs !== 2500n ||
    onePass.get(keyOf({ courseId: "CO-B", dayUTC: "2025-06-15" }))
      ?.eventCount !== 2n) {
  throw new Error("Wrong group result");
}

console.log(canonicalOutput(partitioned));
```

Results are sorted **after** aggregation to yield deterministic output. JavaScript `Map` preserves insertion order, yet event, batch, and shard orders can change under parallel execution; **never rely on insertion order as business order**. Here IDs are strictly ASCII so `<` is deterministic for the illustrative keys; when grouping by user-entered Unicode text, apply versioned collation/normalization rules.

JSON does not serialize `bigint` directly, so `canonicalOutput` converts `eventCount` and `totalDurationMs` to **decimal strings**. When APIs return such results, consumers must know the schema and units of those fields.

## 13. From In-Memory Sample to Truly RAM-Bounded Pipelines

For multi-hundred-GB NDJSON files, you cannot call `input = allEvents.map(decodeEvent)`. A practical batch pipeline can do:

```mermaid
flowchart TD
    A["Byte stream / snapshotted source"] --> B["Framing + validate + record limits"]
    B --> C["Batch up to B records"]
    C --> D["Partial GROUP BY key"]
    D --> E["Hash key into P temp partitions"]
    E --> F["Read back each partition"]
    F --> G["Merge accumulators / spill further"]
    G --> H["Reconcile and publish"]
```

This is an **external hash aggregation design**, not complete production code. Steps:

1. **Streaming read:** enforce `maxRecordBytes`, handle UTF-8 boundaries and NDJSON framing properly. `readStream` does not guarantee one chunk equals one line.
2. **Validate:** verify IDs, timestamps, integers, units, and schema before grouping; apply explicit error policies.
3. **Batch up to B records:** build local partials `(groupKey, count, sum)`. One batch may contain many occurrences of the same key.
4. **Partition partials:** hash the **canonical group key** and write each summary to one of `P` temporary files/buckets. Await writer backpressure; never spawn unbounded write promises.
5. **Release batch:** once partials are flushed per acknowledgment policy, drop references to input rows and the local map.
6. **Process each bucket:** for each bucket, read partials, merge identical keys, emit results or spill recursively.
7. **Verify:** total `eventCount` across all summaries must match accepted records, total duration must reconcile, and rejected/error counts must be reported.
8. **Commit:** publish outputs only after all buckets finish, reconciliation passes, and version metadata is recorded.

**Critical takeaway:** having `P` buckets alone does not guarantee bounded RAM. If a single bucket accumulates too many distinct keys to hold a map in RAM, you must **repartition in a controlled way**, **external-sort by key**, or use a storage/index engine supporting keyed upserts. If a single key is super-hot, it can dominate execution time even though its accumulator is just one object.

### What Determines Peak Memory?

```text
memoryPeak ≈ readerBuffers + maxRecordBytes
           + maxInFlightBatches × localBatchMemory
           + activeBucketAccumulator
           + writerBuffers + runtimeOverhead
```

In this model, `activeBucketAccumulator` **must have a budget or spill strategy**; without one, RAM can still grow with the number of groups inside a bucket. Parsed object overhead can far exceed raw wire bytes, so measure actual heap rather than only file sizes.

## 14. External Sort/Merge and Repartitioning Under Skew

An alternative is **sorting data into small runs** and merging:

1. Read as many partial summaries as fit in RAM.
2. Sort by `groupKey`, combine duplicate keys inside the run, and write the sorted run to disk.
3. Repeat until the source is exhausted.
4. Perform a **k-way merge** across the sorted runs, holding one reader per run (or multi-pass merges under open-file-handle limits).
5. As records with the same key pass through, sum accumulators and emit one summary.

External sorting trades extra I/O and scratch disk space for handling **vast group counts** without keeping them all in RAM. Sorting must use the exact same key encoding/collation as grouping.

### Data Skew and Hot Keys

Suppose 80% of events belong to `CO-A` on one day while other keys are sparse. Hashing on `(courseId, dayUTC)` sends **all** `CO-A` events for that day to a single reducer. One shard becomes a CPU/I/O bottleneck while other shards sit idle.

Skew can be mitigated via:

- **Local combining before shuffle:** 1 million events for the same group inside one batch collapse into **one partial**. Cuts network/I/O traffic sharply.
- **Two-stage hot-key salting:** temporarily split hot keys into `(groupKey, salt)`, aggregate in parallel, then **merge finally** back to the original `groupKey`. Never expose salt as a business group.
- **Range/batch source splitting:** balance parsing and transformation costs before reaching reducers.
- **Adaptive partitioning or external merging:** when a bucket grows too large, stop allocating an unbounded hash table.
- **Concurrency and queue limits:** stop producers from blowing up memory when one reducer slows down.

Never apply salting to an order-dependent stateful computation without proving merge equivalence. For exact integer `SUM`/`COUNT`, partial merging is simple; for "last record by timestamp," preserve timestamps, tie-breakers, and business ordering.

## 15. Partition Pruning and Data Layout for Queries

Another goal of partitioning is **skipping irrelevant data**. Suppose data on disk is partitioned by month:

```text
events/
  month=2025-05/part-000.parquet
  month=2025-06/part-000.parquet
  month=2025-06/part-001.parquet
  month=2025-07/part-000.parquet
```

If a query asks only for June and the engine knows partition metadata is accurate, it can read only files under `month=2025-06`. This is **partition pruning**. It reduces candidate I/O data, distinct from **predicate pushdown** at row-group/column-statistics level or engine-side filtering.

| Technique | Which cost is reduced? | Requirements |
| --- | --- | --- |
| Partition pruning | Skips entire out-of-range partitions/files | Predicate compatible with partition key, accurate metadata |
| Predicate pushdown | Filters near source, sometimes skips row groups/pages | Supported by engine/format/predicate type |
| Column pruning | Skips reading unused columns | Columnar format and planner leveraging projection |
| Index lookup | Locates matching ranges/keys quickly | Maintained index, good selectivity |
| Partial aggregation | Cuts records shuffled | Associative/mergeable aggregate |
| Materialized view | Avoids recomputing totals from raw data | Update policy, versioning, freshness contract |

**Changing partition keys to optimize one query can hurt another.** For instance, partitioning by every `courseId` across millions of courses creates vast numbers of tiny directories/files, inflating metadata, listing time, file handles, and scheduling overhead. Often a better choice is monthly partitioning **plus hash bucketing** with a moderate bucket count, paired with suitable indexes/metadata for keyed queries.

## 16. Do Not Create Too Many Partitions or Small Files

Writing data by day, course, and a hundred buckets yields a huge number of potential partition paths:

```text
365 days × 10,000 courses × 100 buckets
= 365,000,000 potential partition combinations
```

Not every combination will have data, yet writing files per sparse combination leaves the system managing vast numbers of **small files**. Each file adds metadata, open/close, scheduling, and header/footer overhead. On object storage, listing/GET request counts and latency can become major costs.

Design guidelines:

- Partition on **fields with strong pruning value**, such as month or day when queries filter mostly by time.
- Pick hash bucket counts from actual load, **never** from raw key cardinality as physical partition counts.
- Use **compaction** to merge small files into well-sized files while preserving schemas/snapshots and avoiding duplicate writes.
- Enforce **retention** policies and drop old partitions wholesale when permitted rather than deleting single rows inside immutable files unnecessarily.
- Budget for metadata, open file handles, temporary files, and scratch disk space.

**There is no single ideal file size for every workload.** Storage engines and media differ in throughput, latency, metadata limits, and query patterns. Decide from end-to-end measurements.

## 17. Changing Partition Counts and Versioning Routing Rules

With `partition = hash(key) % P`, changing `P = 16` to `P = 32` **relocates many keys**. Changing the hash function, key encoding, or Unicode rules also shifts partitions even if group names stay identical. Therefore metadata should record:

```text
partitionSchemeVersion
hashAlgorithm + encodingVersion
numberOfPartitions
groupKeyDefinition + collation/timezone
sourceSnapshotId / sourceRevision
schemaVersion
```

When moving from 16 to 32 buckets, you must **rehash/repartition** data or route reads across both layouts during transition. You cannot let new readers look only at 32-bucket paths over old 16-bucket data and treat missing keys as "group does not exist."

**Consistent hashing** or shard routing tables can reduce data movement when adding nodes in some designs. Yet neither replaces migrations, idempotency checks, and metadata: whenever partitioning rules change, systems must handle keys sitting in old locations during transition.

The FNV-1a function in our example **does not defend against adversarial keys crafted to collide into one bucket**. For untrusted inputs, enforce input limits, monitor skew, and consider keyed hashing or distribution strategies suited to security requirements.

## 18. Late-Arriving Data, Incremental Aggregation, and Published Results

Daily aggregation raises a question about **event time** vs. **system ingestion time**. An event occurring at 23:59 UTC on the 15th yet arriving at 00:10 on the 16th still belongs to **day 15** if the contract uses event time.

Three publication patterns:

1. **End-of-period batch:** wait until the source set/snapshot closes before computing final totals. Easy to audit, higher latency.
2. **Incremental view:** update summaries as events arrive. Fast, yet must handle late data, retries, and result versioning.
3. **Watermarked windows:** define allowed lateness, publish provisional or final results, and handle late events per documented rules.

If a record from the 15th arrives late after dashboards already published "day 15 total," the system must decide whether to **revise the total**, **emit an adjustment**, **quarantine**, or accept within a closing SLA. Never silently count it under day 16 merely because it arrived on the 16th.

### Idempotent Incremental Merging

If a worker retries a partial `(key, count=5, sum=9000)` after a timeout, executing:

```text
UPDATE totals SET count = count + 5, sum = sum + 9000
```

can add **twice** if the first attempt committed while the ACK was lost. Achieving an effectively exact-once update requires the target to track each applied `(jobId, sourceRevision, partitionId, batchSequence)` or use a suitable transactional/upsert protocol.

A **partial result** needs a stable identity and source. Records lacking `eventId`/clear deduplication contracts are hard to reconcile cleanly from at-least-once delivery into exact totals.

## 19. SoA, ECS, SIMD, and Columnar Grouped Aggregation

After validating data, a batch can be stored in **columns (SoA)** instead of an object array:

```text
courseIdIndex[] : Uint32Array   // dictionary codes
dayIndex[]      : Uint32Array   // encoded UTC days
durationMs[]    : BigInt64Array // range-checked integers
validityMask[]  : bitmap        // if schema permits missing/null
```

Elements at the same index must belong to **the same event**. If `courseId` is dictionary-encoded, the `courseId ↔ index` table must bind to a **version/snapshot**; never decode dictionary-B data using dictionary-A codes.

Strengths:

- Skips columns unused by totals, such as display names or event metadata.
- Sequential scans over numeric columns favor cache/prefetching; can group by **an encoded key column**.
- Multiple workers can process separate batches into partials before sending to reducers.
- In ECS, systems iterate component columns aligned per row in an archetype/chunk.

Yet keep contracts intact:

- `BigInt64Array` stores signed 64-bit integers; sums across millions of rows could overflow 64 bits, so accumulators need `bigint` or wide types with an explicit overflow policy.
- SIMD on typed arrays **is not automatically guaranteed**; types and runtime/compiler decide. Never cast exact sums to `Float32Array` just to get more lanes.
- If group keys require hashing/string lookups, key lookup and random access can dominate even if numeric addition vectorizes.
- In ECS, **swap-remove** shifts dense indexes. Never pair columns from two differently ordered component stores purely because both use index `i`.
- Bound worker mutable state and summary publication; two workers mutating the same unsynchronized `Map` or counter still race regardless of layout.

For low-cardinality workloads, you can index **accumulator arrays directly by dictionary ID** instead of a hash map to cut overhead, checking ID bounds and density first. Over sparse/wide ID spaces, allocating arrays sized to max ID wastes more than a hash table.

## 20. Benchmarking and Testing: Measure the Whole Query

Do not evaluate an aggregation plan solely by timing updates to a `Map` already in RAM. Real pipelines also read files, parse, validate, resolve keys, partition, shuffle, spill, merge, sort outputs, and write results.

| Metric | Question |
| --- | --- |
| **Throughput** (rows/s, MB/s) | How many useful rows are processed per second? |
| **End-to-end latency** | How long from reading source to committing output? |
| **Peak heap/RSS** | Does peak memory scale with row count or group count? |
| **Number of groups** | What are cardinality `U` and rows-per-group distribution? |
| **Partition skew** | How large is the biggest partition vs. the average? |
| **Shuffle/spill bytes** | How many partial/temp bytes are written and read? |
| **Input/partition pruning** | What percentage of files/row groups are skipped? |
| **GC/allocations** | Does key/accumulator creation pressure GC? |
| **CPU and I/O** | Is the bottleneck parsing, hashing, sorting, disk, network, or reduction? |
| **Correctness** | Do counts/sums, group counts, order, and error counts match the baseline? |

### Experiment Matrix

| Workload | Aggregation options to compare | What to observe |
| --- | --- | --- |
| 10M rows, 20 groups | Hash vs. partial+merge | Is partitioning overhead worthwhile? |
| 10M rows, 8M groups | Hash vs. external sort | How does RAM scale with `U`? |
| 80% rows share one key | Hash partition, local combine, salted partial | Is the hot shard relieved? |
| Query one day in a 1-year store | Full store vs. time partition/pruning | I/O savings vs. metadata overhead |
| Query month by `courseId` | Time partitions then merge by course | Cost of merging partials across days |
| Late events / retries | Incremental view with idempotency | Any double-counting or wrong day? |

**Value tests** should cover empty sets, single keys, many keys, leading-zero keys, sums exceeding safe JS `number`s, duplicates, UTC midnight boundaries, short trailing batches, `P=1`, `P>U`, huge group counts, and 100% hot-key sets.

**Property-based tests** can generate random valid events and compare:

```text
groupRows(allEvents)
    ==
mergeGroups(
    groupRows(batch1),
    groupRows(batch2),
    ...
)
```

with identical key definitions, arithmetic, and **canonicalized output ordering**. Moreover, permuting input event order must not change exact integer counts/sums (when there is no "keep first/keep last" rule).

### Ownership and Concurrency

A worker can hold and mutate a **local `Map`** during its compute phase. For parallel execution, never let multiple workers mutate a shared map without synchronization contracts. A cleaner design:

```text
Worker i: reads its partition/batch → immutable partial summaries
Reducer : receives partials by key → merges at a single owner
Commit  : publishes outputs after verifying version and job status
```

If every worker holds a huge map, total memory equals worker count times per-worker state; parallelism **does not automatically solve** high cardinality.

## 21. Common Mistakes

1. **Confusing group key with partition key:** partitioning by day does not automatically solve year-long per-course sums.
2. **Choosing group keys without a timezone contract:** one instant can fall on different dates in UTC vs. local time.
3. **Using `Map<object,...>` with new key objects per row:** JS compares objects by reference identity, creating distinct groups for identical contents.
4. **Concatenating composite keys without unambiguous encoding:** `("AB","C")` and `("A","BC")` collide.
5. **Assuming small batch size ⇒ bounded group memory:** the map still grows with distinct keys `U`.
6. **Assuming hash partitioning guarantees load balance:** hot keys or skewed distributions still overload one reducer.
7. **Assuming `P` buckets ⇒ every bucket fits in RAM:** distributions are unpredictable; plan spills/repartitioning.
8. **Averaging batch averages:** wrong when batch sizes differ; keep `(sum,count)`.
9. **Casting `bigint` to `number` for JSON:** loses precision; define explicit wire schemas.
10. **Confusing missing, null, and 0:** `COUNT(*)`, `COUNT(col)`, and `SUM` have distinct semantics.
11. **Relying on hash-table insertion order in APIs:** order is not guaranteed without sorting.
12. **Deduplicating by `eventId` after partitioning by another key:** duplicates can land in different buckets.
13. **Retrying partials with non-idempotent increments:** can double-add when ACKs are lost.
14. **Salting a hot group without final un-salted merge:** breaks business results.
15. **Partitioning by high-cardinality IDs:** creates massive numbers of small files/metadata.
16. **Changing hash/P without versioning routing rules:** queries miss old partitions.
17. **Assuming partition pruning always triggers:** predicates mismatched with partition keys or bad metadata still force scans.
18. **Reporting event time yet grouping by ingestion time:** late events land on the wrong day.
19. **Optimizing SIMD around hashing/JSON parsing without profiling:** parsing/key lookups often dominate addition.
20. **Indexing differently ordered dense ECS columns with the same slot:** fast yet scrambles entities.
21. **Benchmarking addition while ignoring shuffle/spill/commit:** misses true query costs.

## 22. Practice Exercises

An educational platform records **120 million learning events daily** across regions. Events contain `eventId`, `courseId`, `studentId`, `occurredAt`, `eventType`, and `durationMs`. Two reports are needed:

- **Report A:** total duration and event count by `(courseId, dayUTC)`.
- **Report B:** **unique** learners per course each month.

Data lives on object storage, served by batch jobs and a near-real-time incremental dashboard. One popular course can account for **75%** of events in an hour; the source retries and produces late events.

Tasks:

1. Write **contracts** for `eventId`, `courseId`, `studentId`, UTC day, duration, `null` validity, and duplicate definitions. Explain why the two reports use different keys and states.
2. For Report A, write SQL `GROUP BY` with a `WHERE` date range and `ORDER BY` day/course; if only groups with ≥ 100 rows are wanted, add `HAVING`.
3. Compare hash aggregation and streaming aggregation on sorted sources. Predict memory in terms of `N` and `U`, without substituting batch size for cardinality.
4. Design hash partitioning for A using a canonical composite key. State the condition ensuring all partials for one group reach one reducer.
5. Propose **time partition + hash bucket** layout on object storage. Explain how single-day queries prune files and why monthly per-course queries still merge across days.
6. When one hot course hits 75%, apply local combining or first-stage salting and describe the final merge. State risks for non-associative calculations.
7. For Report B, explain why `COUNT(*)` differs from **distinct `studentId` count**, and why `Map<studentId,...>` or `Set` can exceed RAM. Propose external sort/partitioning or approximate sketches if business rules tolerate error.
8. Design backpressure, limits for `maxRecordBytes`, `maxBatchRows`, `maxInFlightBatches`, `maxBucketMemory`, and a spill policy. Describe what to do if one partition still exceeds limits.
9. Propose checkpoints `(jobId, sourceRevision, partitionId, batchSequence)`, staging writes, and idempotent commits so retries never double-count.
10. Define a policy for **late events** belonging to already-published days: update summary version, post adjustments, or quarantine? Pick one and explain what dashboards show.
11. Design `courseIdIndex`, `dayIndex`, `durationMs`, and `studentIdIndex` columns with dictionaries/validity masks; specify row-alignment requirements and worker ownership. Weigh ECS/SoA/SIMD.
12. Build a benchmark matrix varying distinct key counts, hot-key ratios, bucket counts, and file sizes; measure CPU, I/O, peak memory, spill bytes, small-file counts, latency, and result **correctness**.

**Self-check:** with 120 million rows yet only 10 groups, `GROUP BY` state can be tiny; with 12 million groups, an unbounded map can OOM even if each batch holds only 1,000 rows. Conversely, hash-partitioning into 100 buckets does not guarantee every bucket fits in RAM. Distinguish **total records `N`**, **distinct groups `U`**, **partitions `P`**, and **in-flight batches**, and budget each separately.

**Remember:** grouped aggregation is a **contract over keys and reduction operations**; data partitioning is a **layout and routing strategy** to execute that contract efficiently. Identical keys must merge at the right place, partials must combine cleanly, and memory must be bounded by **group count**, not only batch size. Pick hash, range/time, external sort, or hybrid strategies from queries and distributions; control skew, duplicates, late events, and partition versions. Only after correctness, recoverability, and memory are bounded should you tune locality, SoA, ECS, or SIMD based on whole-pipeline measurements.
