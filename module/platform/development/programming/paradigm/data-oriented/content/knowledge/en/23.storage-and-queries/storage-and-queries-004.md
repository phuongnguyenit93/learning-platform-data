# Indexes and Maintenance Costs on Updates

In a learning platform, progress data can contain millions of records. A profile page needs to quickly fetch a learner's lessons; a dashboard needs to find completed lessons by course; an analytics system needs to scan all data to generate reports. If every query iterates through all records, response time can grow with storage size. **Indexes** help quickly locate matching records without always scanning the entire dataset.

However, an index is not a free speedup. Every time an indexed value is inserted, deleted, or modified, the system must **update the index structure** to stay consistent with the source data. Having many indexes can increase memory/disk usage, write traffic, allocations, lock operations, and maintenance time. For a read-heavy, write-light workload, this can be a great trade-off; with millions of updates per second or queries that mostly read the majority of records, a redundant index can do more harm than good.

This lesson belongs to the **Storage and Queries** chapter of **Data Oriented Programming (DOP)**. We will analyze indexes from the perspectives of **data contracts, state ownership, memory layout, and read–write costs**, while also connecting to SoA, AoSoA, ECS, batching, and SIMD. The examples use learning progress data and secondary index structures in TypeScript and SQL. The goal is not to pick one index type for every application, but to **design appropriate access paths and maintain correctness when data changes**.

> **Principle:** An index is a **derived representation** from authoritative data. A fast query using an index is only correct if the index still reflects the data state that the query is allowed to observe. Therefore, query optimization must go hand in hand with the cost of building, updating, recovering, and synchronizing the index.

## 1. Source Data and Indexes Have Two Different Roles

Suppose each record describes the current state of a lesson for a learner:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  id: number;          // Stable, unique internal key
  learnerId: string;   // Learner
  courseId: string;    // Course
  status: ProgressStatus;
  secondsSpent: number; // Seconds, non-negative integer
}>;

const rows: readonly ProgressRow[] = [
  { id: 101, learnerId: "L-01", courseId: "DOP",
    status: "completed", secondsSpent: 300 },
  { id: 102, learnerId: "L-01", courseId: "SQL",
    status: "in_progress", secondsSpent: 120 },
  { id: 103, learnerId: "L-02", courseId: "DOP",
    status: "completed", secondsSpent: 240 },
  { id: 104, learnerId: "L-03", courseId: "DOP",
    status: "not_started", secondsSpent: 0 }
];
```

If the application asks "which records belong to learner `L-01`?", the simple approach is to scan the rows:

```ts
function scanByLearner(
  source: readonly ProgressRow[], learnerId: string
): readonly ProgressRow[] {
  return source.filter(row => row.learnerId === learnerId);
}

console.log(scanByLearner(rows, "L-01").map(row => row.id));
// [101, 102]
```

A secondary index can store a **mapping from lookup key to a set of record IDs**:

```text
Primary data: id -> ProgressRow

101 -> { learnerId: L-01, courseId: DOP, ... }
102 -> { learnerId: L-01, courseId: SQL, ... }
103 -> { learnerId: L-02, courseId: DOP, ... }
104 -> { learnerId: L-03, courseId: DOP, ... }

Index by learnerId:
L-01 -> {101, 102}
L-02 -> {103}
L-03 -> {104}

Query L-01: find ID group -> fetch rows 101 and 102
```

**Source data** determines the actual fields of a record. **The index** determines the path to locate those records. A `Map` by ID and another `Map` by `learnerId` serve as a logical illustration; databases may store B-trees, index pages, row identifiers, primary keys, or copies of certain columns in different ways.

Because `learnerId` is non-unique, an index must point to **multiple records**. You cannot use `Map<learnerId, singleRow>` if a learner has multiple lessons/courses; doing so can silently overwrite results. **The shape of an index must obey key cardinality** and the query contract.

## 2. From Full Scan to Lookup: Theoretical Costs

Let n be the number of records, k be the number of records matching the query, and g be the number of distinct keys in the index. The following estimates mainly describe **algorithmic operation time**; cache access, I/O, paging, and specific database engines can make constant factors very different.

| Access method | Typical read cost | Build/space cost | Key characteristics |
|---|---|---|---|
| **Sequential scan** | O(n) per filter pass | No secondary index needed | Good when reading most of the table or when data is contiguous. |
| **Hash index** | O(1 + k) average on exact key lookup | O(n) or by entry count, depending on design | Suits equality lookup; does not naturally support ordering/ranges. |
| **B-tree/B+tree** | Typically O(log n + k) in a balanced model | O(n) space by entry count | Supports equality, ranges, and some types of ORDER BY. |
| **Sorted array** | O(log n + k) via binary search then scanning matching region | Requires maintaining order | Fast reads; inserting into the middle of a flat array may shift O(n) elements. |
| **Bitmap index** | Depends on bitmap/bitwise operations and selectivity | Cost by number of groups, bitmaps, compression | Useful for filtering/combining on suitable data; updates can be expensive. |
| **Unindexed but partitioned** | Scans only relevant partitions if pruning is valid | Metadata/partitioning cost | Suitable when queries are typically bounded by date, key, or shard. |

The `O(1)` of a hash is **expected/average**, not a worst-case or fixed I/O time guarantee. Meanwhile, a B-tree may require multiple page reads, branching, and lock management; `O(log n)` does not mean it will always beat a sequential scan over an array of small n.

More importantly, **finding the right IDs is not the entire cost of a query**. If an index only returns k IDs, the system still has to fetch k records, check permissions, filter other conditions, sort, or aggregate. With IDs scattered across disk or RAM, k random accesses can be more expensive than sequentially scanning a contiguous region.

## 3. Selectivity Determines When an Index Helps

**Selectivity** is the proportion of records that satisfy a condition. For example, if a table has 1,000,000 records and the condition `learnerId='L-01'` matches only 50 records, the match rate is `50 / 1,000,000 = 0.005%`: an index on learner can avoid reading almost the entire table.

Conversely, the condition `status='completed'` matching 850,000 records (85%) may not benefit much from fetching IDs and then accessing rows one by one. A full scan, especially if data is stored contiguously or columnarly, can be more efficient. **Actual cost also depends on record width, where data resides, cache, clustering, which columns the query returns, and the execution plan.**

Distinguish between:

- **Key cardinality:** number of distinct values, e.g., number of learners, number of courses, or just three status values.
- **Condition selectivity:** proportion of rows selected in a specific query.
- **Distribution skew:** one learner or one course may have an unusually large number of records; averages do not represent every query.
- **Correlation between fields:** `courseId` and `status` may have a joint distribution very different from individual field statistics.

Do not conclude "a column with few distinct values never needs an index." A **partial index** for a rare group, a **bitmap index** in an analytical warehouse, or a combination of multiple conditions can still be useful. Conversely, a high-cardinality column is not automatically worth indexing if no query uses it.

## 4. Single-Column Indexes, Composite Indexes, and Key Order

In SQL, a composite B-tree index can contain multiple fields in order, such as `(learner_id, course_id)`. For queries that typically narrow by learner and then course, this choice can support them very well:

```sql
-- Example using PostgreSQL syntax.
CREATE TABLE lesson_progress (
    id BIGINT PRIMARY KEY,
    learner_id TEXT NOT NULL,
    course_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('not_started', 'in_progress', 'completed')
    ),
    seconds_spent BIGINT NOT NULL CHECK (seconds_spent >= 0)
);

CREATE INDEX idx_progress_learner_course
    ON lesson_progress (learner_id, course_id);

SELECT id, status, seconds_spent
FROM lesson_progress
WHERE learner_id = 'L-01' AND course_id = 'DOP';
```

In a multi-column B-tree, **column order matters**: the leading left prefix usually plays a major role in narrowing the search range. The index `(learner_id, course_id)` is usually useful when filtering on `learner_id`, but is not automatically the most effective index for a query filtering only on `course_id`. The ability to use each predicate, skip-scan, and specific optimization styles still depends on the database/version, so inspect the execution plan instead of applying an absolute rule.

If queries frequently need `WHERE course_id = ... AND status = ...`, an index on `(course_id, status)` may fit better. However, adding it means **writes may have to maintain another structure**. Collect actual queries before creating many similar index combinations.

### Covering Indexes and Partial Indexes Also Have Write Costs

Some engines allow a **covering index** containing extra columns just to satisfy query results without fetching the full base record. In PostgreSQL, for example:

```sql
CREATE INDEX idx_progress_course_status_cover
    ON lesson_progress (course_id, status)
    INCLUDE (seconds_spent);

CREATE INDEX idx_progress_completed_by_course
    ON lesson_progress (course_id)
    WHERE status = 'completed';
```

The first index adds `seconds_spent` data to the entry, so it typically consumes more space and when that field changes, index maintenance work may arise. It **does not guarantee** every query will be an index-only scan; in PostgreSQL, row version visibility conditions also affect whether visiting the heap is necessary.

The second index contains only `completed` rows: it can be smaller than a full-table index if this status is rare and the query matches the predicate. However, when a record transitions from `in_progress` to `completed`, it must **be added to the partial index**; when it transitions back or is deleted, the entry must be removed according to the engine's mechanism. Small size does not mean free updates.

## 5. Write Cost: One Change Must Update Multiple Access Paths

Suppose the data has **two secondary indexes**: by `learnerId` and by `courseId`. We need to examine three basic operations:

| Operation | Base data | Index by learner | Index by course |
|---|---|---|---|
| **INSERT** row 105 for L-01/DOP | Add row 105 | Add ID 105 to L-01 group | Add ID 105 to DOP group |
| **UPDATE** 105 from L-01 to L-02 | Change `learnerId` field in row | Remove ID 105 from L-01, add to L-02 | Unchanged if `courseId` stays the same |
| **UPDATE** 105 changing only `secondsSpent` | Change time in row | No membership change needed | No membership change needed |
| **DELETE** row 105 | Delete row 105 | Remove ID 105 from current learner group | Remove ID 105 from current course group |

A change only affects an index **if an indexed column, a partial index predicate, or data included in the index changes in a way the engine needs to maintain**. Thus, you cannot say every `UPDATE` always rewrites every index at the same cost. In relational DBMSs, mechanisms like MVCC, index tuples, page layout, and row update strategies determine the exact physical operations.

With a B-tree, adding/removing an entry can require finding the target page, modifying the page, splitting/merging/reclaiming pages according to the algorithm, updating metadata, and writing recovery logs. With an **LSM-tree**, the write path may be optimized via append/batch, but later it must merge data levels (*compaction*), handle deletion records (*tombstones*), and incur **write amplification** in other phases. All of this is part of the price paid so future queries have fast access paths.

### Workload Cost Model

Suppose over a period there are Q key lookups and U updates. Total cost can be estimated by the model:

\[
C_{\text{scan}} \approx Q\,c_{\text{scan}}(n)
+ U\,c_{\text{base-write}}.
\]

\[
C_{\text{indexed}} \approx Q\,c_{\text{index-read}}(n,k)
+ U\,[c_{\text{base-write}} + c_{\text{index-maint}}]
+ c_{\text{build}} + c_{\text{storage}}.
\]

Where `c_build` is the cost of building the index (amortized over the observation lifetime), and `c_storage` includes corresponding storage/retention costs. An index is worth using when **query savings sufficiently outweigh write and storage costs** for the system's goals, not merely when lookup has a nicer Big-O.

**Do not fill in assumed timings:** an O(log n) query can be slow due to scattered I/O, while an O(n) scan can run fast over compressed columns and cached data. The model above helps formulate questions to measure, not replace benchmarks.

## 6. TypeScript Example: Base Data and Two Secondary Indexes

To make maintenance responsibilities explicit, let us create an **in-memory data store** with primary key `id` and two secondary indexes `learnerId`, `courseId`. Each secondary index uses `Map<string, Set<number>>`, because a learner or course can match multiple rows. The example intentionally avoids an ECS framework or database to clarify the basic mechanism.

```ts
type Status = "not_started" | "in_progress" | "completed";

type Row = Readonly<{
  id: number;
  learnerId: string;
  courseId: string;
  status: Status;
  secondsSpent: number;
}>;

function validateRow(row: Row): void {
  if (!Number.isSafeInteger(row.id) || row.id < 0 ||
      typeof row.learnerId !== "string" || !row.learnerId.trim() ||
      typeof row.courseId !== "string" || !row.courseId.trim() ||
      !["not_started", "in_progress", "completed"].includes(row.status) ||
      !Number.isSafeInteger(row.secondsSpent) || row.secondsSpent < 0) {
    throw new Error("Invalid progress record");
  }
}

class ProgressStore {
  private readonly rows = new Map<number, Row>();
  private readonly byLearner = new Map<string, Set<number>>();
  private readonly byCourse = new Map<string, Set<number>>();

  private static add(
    index: Map<string, Set<number>>, key: string, id: number
  ): void {
    let ids = index.get(key);
    if (ids === undefined) {
      ids = new Set<number>();
      index.set(key, ids);
    }
    ids.add(id);
  }

  private static remove(
    index: Map<string, Set<number>>, key: string, id: number
  ): void {
    const ids = index.get(key);
    if (ids === undefined || !ids.delete(id)) {
      throw new Error("Index inconsistent with primary data");
    }
    if (ids.size === 0) index.delete(key);
  }

  put(input: Row): void {
    validateRow(input);  // Reject invalid data before mutating store.
    const next: Row = Object.freeze({ ...input });
    const old = this.rows.get(next.id);

    // Only update membership when the key value changes.
    if (old?.learnerId !== next.learnerId) {
      if (old !== undefined) {
        ProgressStore.remove(this.byLearner, old.learnerId, old.id);
      }
      ProgressStore.add(this.byLearner, next.learnerId, next.id);
    }
    if (old?.courseId !== next.courseId) {
      if (old !== undefined) {
        ProgressStore.remove(this.byCourse, old.courseId, old.id);
      }
      ProgressStore.add(this.byCourse, next.courseId, next.id);
    }

    this.rows.set(next.id, next);
  }

  delete(id: number): boolean {
    const old = this.rows.get(id);
    if (old === undefined) return false;
    ProgressStore.remove(this.byLearner, old.learnerId, id);
    ProgressStore.remove(this.byCourse, old.courseId, id);
    this.rows.delete(id);
    return true;
  }

  find(id: number): Row | undefined {
    return this.rows.get(id);
  }

  findByLearner(learnerId: string): readonly Row[] {
    const result: Row[] = [];
    for (const id of this.byLearner.get(learnerId) ?? []) {
      const row = this.rows.get(id);
      if (row === undefined) throw new Error("Index contains orphan ID");
      result.push(row);
    }
    return result;
  }

  countByCourse(courseId: string): number {
    return this.byCourse.get(courseId)?.size ?? 0;
  }

  // Bidirectional check: primary data -> index and index -> primary data.
  verifyInvariants(): void {
    for (const [id, row] of this.rows) {
      if (!this.byLearner.get(row.learnerId)?.has(id) ||
          !this.byCourse.get(row.courseId)?.has(id)) {
        throw new Error(`Missing index entry for id=${id}`);
      }
    }
    for (const [key, ids] of this.byLearner) {
      for (const id of ids) {
        if (this.rows.get(id)?.learnerId !== key) {
          throw new Error(`Wrong learner index entry: ${id}`);
        }
      }
    }
    for (const [key, ids] of this.byCourse) {
      for (const id of ids) {
        if (this.rows.get(id)?.courseId !== key) {
          throw new Error(`Wrong course index entry: ${id}`);
        }
      }
    }
  }
}
```

**Intentional design:** `Row` contains only primitives and strings, while `ProgressStore` is responsible for indexes and state changes. The `Row` object is frozen with `Object.freeze` before storing so external code cannot easily mutate `learnerId` via reference and leave the index stale. This is only **shallow freezing**; the example is safe at this level because `Row` has no mutable nested objects. Do not assume TypeScript `Readonly` or shallow `Object.freeze` will protect every nested data model.

### Testing Inserts, Key Changes, and Deletes

```ts
const store = new ProgressStore();

store.put({ id: 101, learnerId: "L-01", courseId: "DOP",
  status: "in_progress", secondsSpent: 120 });
store.put({ id: 102, learnerId: "L-01", courseId: "SQL",
  status: "completed", secondsSpent: 300 });
store.put({ id: 103, learnerId: "L-02", courseId: "DOP",
  status: "completed", secondsSpent: 240 });

console.log(store.findByLearner("L-01").map(r => r.id));
// [101, 102]

// Change the learner owning record 101: must update index membership.
store.put({ id: 101, learnerId: "L-03", courseId: "DOP",
  status: "completed", secondsSpent: 180 });

console.log(store.findByLearner("L-01").map(r => r.id)); // [102]
console.log(store.findByLearner("L-03").map(r => r.id)); // [101]
console.log(store.countByCourse("DOP"));                 // 2

store.delete(103);
console.log(store.countByCourse("DOP")); // 1
store.verifyInvariants();               // Throws no error.
```

When `status` or `secondsSpent` changes while `learnerId` and `courseId` stay the same, these two index memberships do not need to be modified. If an index by `status` is added later, status updates **must** update the new index; you cannot just add code for the read path and forget `put()` and `delete()`.

**Important limitation:** the example runs synchronously on a **single thread/agent**, with no interleaved queries between modification steps. It does not guarantee atomicity against every unexpected exception (e.g., out-of-memory when allocating a `Set`) and **is not a transactional system**. In multi-threaded implementations, locks, snapshots/COW, or synchronization protocols are needed so readers do not observe updated indexes while primary data has not changed yet. For durable data, proper transactions/recovery are required, not just a `Map` class.

## 7. Bidirectional Invariants and Stale Index Risks

A correct secondary index must satisfy **both directions**:

1. For every record `row` in the primary data, its ID **must appear** in every index corresponding to its current key values.
2. For every entry `(key, id)` in an index, record `id` **must still exist** and its indexed field must equal `key`.

```text
Broken state:
  Source data 101: learnerId = L-03
  byLearner[L-01] = {101, 102}
  byLearner[L-03] = {}

Result:
  Query L-01 mistakenly returns 101.
  Query L-03 misses 101.

Correct fix:
  remove(byLearner[L-01], 101)
  add(byLearner[L-03], 101)
  update row[101].learnerId
  (all applied as one consistent logical change)
```

If you only check "every row has an index entry," an orphan entry in the old index can still remain. If you only check index → row, a record missing from the new index goes undetected. The `verifyInvariants()` method in the example scans both directions and is useful for tests, recovery, or debugging; running it after every update on a hot path costs O(n) in records/index entries.

**Correctness before optimization:** a slow scan query that is right is better than a fast index that drops data. Some systems use asynchronous indexes or external search indexes, in which case they must explicitly document **sync lag**, the possibility of stale results, and a strategy to re-verify against primary data when needed.

## 8. Transactional Databases Maintain Indexes Automatically, Applications Still Pay the Cost

In a relational database, indexes are managed by the database engine's mechanisms; the application does not manually call `index.add()` after every SQL statement. For example:

```sql
BEGIN;

UPDATE lesson_progress
SET learner_id = 'L-03', seconds_spent = 180
WHERE id = 101;

COMMIT;
```

The database is responsible for updating related indexes and recording changes according to its transaction mechanism. However, **maintenance costs still appear** in `UPDATE` latency/throughput, log writes, storage overhead, and resource contention. Adding an index can increase write latency even though the application's `UPDATE` statement does not change by a single character.

Furthermore, **not every index lives in the same transaction as the primary data**. If the application writes a row to the DB and then emits an event to update a search index in another service, there can be a window where the search index has not seen the change yet. For strict consistency requirements, transactional outbox, CDC, idempotency, checkpoints, retries, and out-of-order event handling according to contract are needed. Do not assume a `COMMIT` in the database automatically makes every cache or external search system consistent immediately.

### Indexes and MVCC

Many database systems support **Multi-Version Concurrency Control (MVCC)**, keeping multiple data versions so transactions read appropriate snapshots. When a row is updated, index costs can involve pointing to the new row version, cleaning up old versions, and ensuring visibility. In PostgreSQL, updates that do not change indexed columns may be able to leverage **HOT updates** when storage conditions permit; one should not assume every `UPDATE` always modifies all indexes the same way.

Conversely, an index-only scan may also need visibility checks, depending on the engine and page state. Creating a covering index only increases the chance of a favorable read path; **it does not guarantee** the query always avoids accessing the base table.

## 9. Correctness with Multiple Writers and Multiple Readers

In an in-memory store, one thread might update `rows`, `byLearner`, and `byCourse` in three consecutive operations. If another thread queries in the middle without synchronization, it can see a **partial change**. A consistency protocol must be defined:

| Strategy | Idea | Trade-off |
|---|---|---|
| **Mutex or read/write lock** | Protects data and index changes as one consistent domain | Readers/writers contend for locks; latency depends on lock hold duration. |
| **Immutable snapshot** | Writer builds new state and indexes, then publishes one root snapshot | Copy/COW, version lifecycle, and publication cost. |
| **Single writer + command queue** | One component is responsible for applying all updates | Easy to preserve order; the writer can become a bottleneck. |
| **Asynchronously synced external index** | Base data updates first, index rebuilds/applies events later | Must accept eventual consistency, with explicit version/watermark. |

If choosing immutable snapshots, **publish a single root containing both primary data and all indexes**. Publishing separate index pointers independently can let a reader see the new version of `rows` alongside the old version of `byLearner`. Old snapshots must stay alive while readers hold them; buffers must not be reused before read leases expire.

If the system requires **linearizable lookups** or read-your-writes, an asynchronously updated index may fall short. If it is only a recommendation/search table tolerating a few seconds of lag, eventual consistency with origin verification may fit. **Freshness and discrepancy handling must be a contract**, not left for users to guess.

## 10. Batch Updates: Update Element by Element or Rebuild the Index?

Suppose you need to ingest one million new records. There are at least two approaches:

1. **Incremental maintenance:** insert each row and immediately update every related index.
2. **Bulk load/rebuild:** ingest data in batches, sort or rebuild certain indexes with an appropriate algorithm, then publish the complete version.

Incremental maintenance fits when continuous queries must be served and changes are small. Bulk loading can exploit sequential scans, key sorting/grouping, and reduce random operations; however, it requires temporary memory/disk, a sync schedule, and a strategy to avoid missing updates occurring during the rebuild.

```text
Incremental:
  row 1 -> base + index A + index B
  row 2 -> base + index A + index B
  ...

Bulk rebuild:
  read source in batches -> normalize/validate
    -> group or sort keys -> build new index
    -> verify invariants -> swap snapshot/index at publication point
```

When the volume of changes is large relative to existing data, **rebuilding** can be more efficient than millions of scattered updates. However, there is no universal threshold: engine, index size, number of distinct keys, write rate, and tolerance for read pauses all affect the choice. Some databases support concurrent index builds to reduce writer blocking, though conditions and costs differ from regular index creation.

In DOP, we can separate the **step of computing the new index** from the **publication step**: build from a snapshot or validated batches, verify ID → group relationships, then swap shared state at a consistency boundary. This is also a useful pattern when migrating between AoS/SoA or rebuilding search indexes after schema changes.

## 11. Data Layout and Indexes Are Two Different Optimization Axes

An index answers **"which records should we find?"**; data layout answers **"how much does reading their fields cost?"**. These two axes should be optimized together, not conflated.

| Layout | Query characteristics | Update costs to watch |
|---|---|---|
| **AoS**: array of objects/records | Easy to use when queries read many fields of the same row | Each record may be allocated separately; indexes pointing to objects/IDs need lifecycle management. |
| **SoA**: columnar arrays | Scans a few contiguous numeric columns, favorable for filtering/batch/SIMD | Columns must stay index-aligned; mid-array inserts/deletes can incur O(n) shifts. |
| **AoSoA/chunk** | Processes small field-grouped chunks; good locality for suitable kernels | Moving entities between chunks changes positions; index mappings must be updated. |
| **Columnar/bitmap** | Good for analytical query sets and columnar filtering under right conditions | Random edits or many small updates can increase write amplification. |

In **ECS**, entity IDs are typically logical identities, whereas components are stored in dense arrays or chunks. If deletion uses **swap-and-pop**, the last element moves into the newly vacated slot: an index pointing to the **old physical offset** becomes immediately wrong. A safe system can store `entity ID → current slot`, or use handles with generations to detect slot reuse, and update mappings on moves.

```text
Before deleting entity 102:
slot:     0    1    2
entity: 101  102  103

After swap-and-pop:
slot:     0    1
entity: 101  103

Mapping entity 103 -> slot 2 must change to slot 1.
```

**Optimizing locality does not eliminate metadata costs.** Contiguous arrays speed up scans but can raise insert/delete and mapping costs; B-tree or hash indexes speed up ID lookup but random access can still cause cache misses. Design should depend on the ratio of keyed queries to batch scans and entity mutation frequency.

## 12. When Can a Scan Outperform an Index?

There are cases where you **should not rush to create an index**:

- Queries need nearly **every record**, such as summing total time across the entire dataset nightly.
- The dataset is small or always fits in cache; lookup overhead, pointer chasing, and result allocation can exceed scan cost.
- Data is stored contiguously by column and can be processed very efficiently via **SIMD**, vectorized execution, or batch scans.
- The workload mutates individual records continuously while very rarely querying by the proposed index key.
- **Natural partitioning or ordering** already eliminates most data without needing a new secondary index.
- Results must read many columns/rows not covered by the index; batches of base-table fetches can be expensive.

An analytics engine can keep `status[]` as small numeric codes and use bitset scans to count `completed` elements; this can be a faster path than per-ID lookups. Conversely, an API needing one specific learner usually benefits clearly from an index or learner-based partitioning.

**Loop fusion** to count, sum, and filter in a single pass can reuse data already in cache. **Indexes** and **loop fusion** solve different problems: one narrows the set to traverse, the other reuses data within one processing pass. You do not always need both.

## 13. The Query Planner and Actual Measurements

In an SQL database, having an index **does not guarantee** the planner will use it. The planner usually estimates matching row counts, value distributions, I/O costs, CPU, sorts, and joins. Stale statistics or skewed distributions can lead to suboptimal plans.

With PostgreSQL, you can inspect a query using:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, seconds_spent
FROM lesson_progress
WHERE learner_id = 'L-01' AND course_id = 'DOP';
```

`EXPLAIN ANALYZE` **executes the query** to collect metrics. For read-only `SELECT` statements like the example, it is a standard tool; for DML, do not run it carelessly on production data just to inspect a plan. Observable metrics include actual time, estimated vs. actual rows, scan type, page reads, and buffers used. This syntax is **PostgreSQL-specific** and does not apply verbatim to every DBMS.

A scorecard when testing multiple index configurations:

| Scenario | No secondary index | One suitable index | Multiple indexes |
|---|---|---|---|
| Lookup by learner, p95 | Measure | Measure | Measure |
| Full batch scan | Measure | Measure | Measure |
| INSERT/UPDATE/DELETE, p95 | Measure | Measure | Measure |
| Index + data size | Measure | Measure | Measure |
| WAL/log writes and I/O | Measure | Measure | Measure |
| Lock/contention or compaction | Measure | Measure | Measure |
| Are query results right and consistent? | Verify | Verify | Verify |

Do not fill in guessed benchmark numbers. Use data with **realistic key distributions**, including hot keys, rare keys, statuses with varying selectivity, and growing record counts. Measure **high-percentile latencies (p95/p99)**, update throughput, cache/memory, index build time, snapshot or GC costs for in-memory indexes, and restart recovery.

## 14. Common Mistakes in Index Design

| Misconception | Consequence | Remedy |
|---|---|---|
| "Every column used in WHERE needs an index." | Excess indexes, higher storage and write cost. | Prioritize dominant query paths, selectivity, and planner measurement. |
| "O(1) index is always faster than O(n) scan." | Ignores cache, random I/O, k results, and constant factors. | Measure on realistic data volumes and distributions. |
| "UPDATE doesn't change row count so indexes need no maintenance." | Key or predicate changes while index stays stale. | Maintain remove-old/add-new; use transactions. |
| "Changing `secondsSpent` always modifies the learner index." | Unnecessary work if index only holds learner key and ID. | Distinguish which fields actually live in the index or affect its predicate. |
| "Only verify ID exists in the index." | Orphan entries or missing entries for new keys can remain. | Check bidirectional invariants. |
| "If an index exists, the planner always picks it." | Query cost or statistics may favor sequential scan. | Read EXPLAIN, update statistics with admin tools. |
| "In-memory indexes can point to array slots forever." | Swap-and-pop or relocation shifts slots. | Use stable IDs/handles and update mappings. |
| "Data and search index are always consistent on COMMIT." | External index can lag or miss events. | Outbox/CDC, retries, versions, idempotency. |
| "Adding covering indexes only improves reads." | Larger entries, higher write/visibility overhead. | Measure full workload and keep only needed indexes. |
| "More indexes always means less scanning." | Indexes compete for RAM/cache and take longer to maintain. | Evaluate each index by net value. |

## 15. Index Design Process in DOP Thinking

1. **Lock down the data model:** what is the primary key, which fields can change, are duplicate records allowed, what units do timestamps/metrics use?
2. **List real queries:** equality, range, join, order, group, ID lookup, or batch scan; how often does each run?
3. **Measure baseline without secondary indexes:** read/write latency, dataset size, key distribution, sources of CPU/I/O/cache cost.
4. **Propose minimal indexes:** pick keys, composite order, predicate/covering where beneficial; factor in which fields are frequently updated.
5. **Estimate maintenance:** how many indexes and metadata does one INSERT/UPDATE/DELETE affect? Is there write amplification, compaction, or GC?
6. **Define consistency boundaries:** must primary data and indexes share a snapshot/transaction, or is versioned eventual consistency acceptable?
7. **Verify invariants:** no missing/extra IDs; indexed queries and full scans must return the same result set on the same snapshot.
8. **Test batch and rebuild behavior:** on large ingests, evaluate incremental vs. bulk load, lock duration, peak memory, and query continuity.
9. **Measure both read and write sides:** query p95/p99, update throughput/latency, index size, WAL, CPU, cache/GC, and sync lag.
10. **Keep ownership clear:** entity ID differs from physical slot; migrating AoS→SoA/AoSoA or adding ECS systems must not break indexes or data contracts.

## 16. Practice Exercises

A learning platform manages **5 million progress records**. The API needs to fetch all lessons for a learner; the dashboard frequently filters `courseId` and `status`; the background pipeline ingests about 50,000 update events per minute while running a full-dataset aggregation report overnight.

1. **Choose indexes:** propose a minimal set of indexes for the three query types and explain why you should not index every column. For `(learnerId, courseId)` and `(courseId, status)`, which query paths does each column order serve?
2. **Cost analysis:** if an `UPDATE` changes `learnerId` but keeps `courseId`, which indexes must change membership? If only `secondsSpent` changes, what changes when this column is inside a covering index?
3. **Read correctness:** write a version using `Map<learnerId, Set<rowId>>`. After changing record 101 from L-01 to L-03, state the index invariants before and after the update.
4. **Fast-delete compatibility:** an ECS stores progress in dense arrays and uses swap-and-pop. Deleting the element at slot 2 moves the last element into slot 2. Which mappings must be updated so indexes do not return the wrong entity?
5. **Selectivity:** if `status=completed` matches 90% of the table, why might a sequential scan beat an index lookup? In what cases might a partial index or bitmap be more useful?
6. **Batch rebuild:** describe how to ingest one million new records and rebuild indexes while still letting existing readers see a self-consistent version. When should you update incrementally only?
7. **Concurrency:** while a writer modifies `byLearner` and primary data, what bugs could a reader observe? Compare a mutex, immutable snapshots, and an eventually consistent search index.
8. **Benchmark design:** propose experiments measuring lookup p95, update p95, memory/disk, pages read, write amplification, and GC cost of a `Map` index; compare SoA batch scanning against an index when queries return 1%, 50%, and 90% of records.

**Remember:** **Indexes trade write and storage costs for faster read paths**. A useful index must match queries of real value, have suitable selectivity, and be maintained consistently across inserts/updates/deletes. In DOP, keep primary data as the source of truth, manage indexes as derived representations with clear ownership and lifecycles, separate logical IDs from physical positions, and measure queries, updates, memory, batching, and AoS/SoA/AoSoA layouts before deciding to create or drop an index.
