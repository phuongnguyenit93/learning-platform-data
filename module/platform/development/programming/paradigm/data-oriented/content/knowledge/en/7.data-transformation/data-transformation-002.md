# Filtering, Projection, and Removing Unnecessary Data

In **Data Oriented Programming (DOP)**, a program typically receives well-structured data and applies transformations to produce new results. Two of the most fundamental transformations are **filtering** (*filter*) — keeping records that satisfy a condition — and **field selection**, or **projection** (*projection*) — keeping only the attributes needed for subsequent work. Combining these two operations clarifies processing intent, reduces data that must be transferred or temporarily stored, and avoids exposing unnecessary information across system boundaries.

This lesson belongs to the **Data Transformation** chapter. The goal is to clearly understand what is kept, what is discarded, how data semantics are preserved, and when data reduction improves maintainability or performance. This mindset aligns with DOP principles: explicit data contracts, operations separated from storage structures, and minimal shared mutable state. In large pipelines, it also connects to batch processing, memory locality, and optimal data layouts.

## 1. Distinguishing Record Filtering from Field Selection

Suppose a system has a set of learning progress records. Each record contains learner, course, lesson, status, update timestamp, and several internal administrative fields.

We can ask two independent questions:

1. **Which records do we keep?** For example, select only progress for learner `L-01` in course `COURSE-DOP`. This is **row filtering / selection**.
2. **Which attributes do we keep in each record?** For example, display only `lessonId`, `status`, and `updatedAtIso`. This is **column projection**.

```text
Source data: 4 records, each with multiple fields
     │
     ├── Filter: learnerId = L-01 and courseId = COURSE-DOP
     ▼
   2 records, still containing all fields
     │
     ├── Projection: lessonId, status, updatedAtIso
     ▼
   2 records, each containing only the 3 fields needed for display
```

Written in relational notation, for a set of records `R`:

- Selection (filter): `σ_{condition}(R)` — keeps rows satisfying the condition.
- Projection: `π_{field_1, field_2, ...}(R)` — keeps only the selected attributes.

**Note:** Projection in classical relational algebra uses set semantics and therefore eliminates duplicate tuples. In JavaScript arrays or ordinary SQL `SELECT` queries, projecting fields **does not automatically deduplicate records**. If deduplication is required, an explicit step must be specified (`DISTINCT`, `Set`, or grouping by an appropriate key).

## 2. End-to-End TypeScript Example

Let's design a source data model independent of the display screen:

```ts
type LessonStatus = "not_started" | "in_progress" | "completed";

type ProgressRecord = Readonly<{
  learnerId: string;
  learnerEmail: string;
  courseId: string;
  lessonId: string;
  status: LessonStatus;
  secondsSpent: number;
  updatedAtIso: string;
  internalNote?: string;
}>;

const progressRecords: readonly ProgressRecord[] = [
  {
    learnerId: "L-01", learnerEmail: "l01@example.test",
    courseId: "COURSE-DOP", lessonId: "LESSON-01",
    status: "completed", secondsSpent: 300,
    updatedAtIso: "2026-12-01T09:00:00Z", internalNote: "Reconciled"
  },
  {
    learnerId: "L-01", learnerEmail: "l01@example.test",
    courseId: "COURSE-DOP", lessonId: "LESSON-02",
    status: "in_progress", secondsSpent: 120,
    updatedAtIso: "2026-12-02T10:00:00Z"
  },
  {
    learnerId: "L-02", learnerEmail: "l02@example.test",
    courseId: "COURSE-DOP", lessonId: "LESSON-01",
    status: "completed", secondsSpent: 240,
    updatedAtIso: "2026-12-02T11:00:00Z"
  },
  {
    learnerId: "L-01", learnerEmail: "l01@example.test",
    courseId: "COURSE-SQL", lessonId: "LESSON-01",
    status: "completed", secondsSpent: 180,
    updatedAtIso: "2026-12-03T11:00:00Z"
  }
];
```

Source fields describe business facts; they do not need `render()` or `save()` methods. A learner's progress screen does not need email, internal notes, or total seconds spent just to show lesson IDs and statuses.

### Step 1 — Filter the Right Records

```ts
const learnerRows = progressRecords.filter(row =>
  row.learnerId === "L-01" && row.courseId === "COURSE-DOP"
);

console.log(learnerRows.length); // 2
```

`filter()` returns a **new array** containing elements that satisfy the condition. The original array still has four elements. However, the retained elements **are still references to the original objects**; `filter()` does not deep-copy each record.

### Step 2 — Project Only the Necessary Fields

```ts
type LearnerProgressView = Readonly<{
  lessonId: string;
  status: LessonStatus;
  updatedAtIso: string;
}>;

function toLearnerProgressView(row: ProgressRecord): LearnerProgressView {
  return {
    lessonId: row.lessonId,
    status: row.status,
    updatedAtIso: row.updatedAtIso
  };
}

const viewRows = learnerRows.map(toLearnerProgressView);

console.log(viewRows);
// [
//   { lessonId: "LESSON-01", status: "completed",
//     updatedAtIso: "2026-12-01T09:00:00Z" },
//   { lessonId: "LESSON-02", status: "in_progress",
//     updatedAtIso: "2026-12-02T10:00:00Z" }
// ]
```

`map()` returns a new array; `toLearnerProgressView()` constructs a new object with an **allowlist of fields**. Thus, the output does not contain `learnerEmail`, `secondsSpent`, `internalNote`, or `courseId`. No source data is deleted from storage simply because it does not appear in the output.

### Step 3 — Combine into an Independent Transformation Function

```ts
function getLearnerProgressView(
  rows: readonly ProgressRecord[],
  learnerId: string,
  courseId: string
): readonly LearnerProgressView[] {
  return rows
    .filter(row =>
      row.learnerId === learnerId && row.courseId === courseId
    )
    .map(toLearnerProgressView);
}

const displayed = getLearnerProgressView(
  progressRecords, "L-01", "COURSE-DOP"
);
console.log(displayed.length); // 2
```

This function executes no SQL queries, mutates no source data, reads no global variables, and has no knowledge of which framework will render the UI. The same inputs produce the same output. We can test it with sample arrays, and let the orchestration layer decide when to fetch data and when to return JSON.

## 3. Filter Predicates Must Accurately Describe Business Logic

Technically, a filter is usually a `predicate` function taking a record and returning `boolean`. From a business perspective, the predicate must reflect the **exact definition of the result set**.

For example, filtering completed lessons in a course:

```ts
function completedInCourse(
  rows: readonly ProgressRecord[],
  courseId: string
): readonly ProgressRecord[] {
  return rows.filter(row =>
    row.courseId === courseId && row.status === "completed"
  );
}

console.log(completedInCourse(progressRecords, "COURSE-DOP").length);
// 2: L-01/LESSON-01 and L-02/LESSON-01
```

In this example, `status === "completed"` is more accurate than "not `not_started`", because `in_progress` **does not mean completed**.

Several common pitfalls:

- **Data types:** comparing `"1"` and `1` in JavaScript behaves strictly with `===`; do not implicitly coerce external data unless the contract specifies it.
- **`0`, `false`, empty strings:** `filter(row => row.secondsSpent)` drops records with `secondsSpent === 0`, even though 0 seconds can be valid. Write explicit conditions such as `row.secondsSpent >= 0` or `row.secondsSpent > 0`.
- **Optional fields:** an absent `internalNote` differs from a note with content; `if (row.internalNote)` lumps both `undefined` and `""` into the false branch.
- **Time:** filtering by date/month requires defining the time zone and comparison method. UTC-normalized ISO 8601 strings can be compared lexicographically, but do not assume all date-time strings share the same format and time zone.
- **Access control:** filtering on an arbitrary `learnerId` sent by the caller is insufficient to protect data. The server must authenticate and verify identity/permissions before selecting records to return.

If the dataset represents **historical events** rather than current state, the same learner and lesson may have multiple rows. In that case, `filter(status === "completed")` counts *completion events*, not necessarily the number of *distinct completed lessons*. Agree on keys, latest-state selection rules, or grouping before interpreting results.

## 4. Field Selection Using an Allowlist

When returning data over an API, the safest and most maintainable projection approach is usually **building the target record from an allowlist of fields**:

```ts
function toSafeView(row: ProgressRecord): LearnerProgressView {
  return {
    lessonId: row.lessonId,
    status: row.status,
    updatedAtIso: row.updatedAtIso
  };
}
```

Avoid copying the entire record by default and deleting a few fields:

```ts
// Example to avoid when building API payloads:
const copied = { ...progressRecords[0] };
delete copied.internalNote;
// copied still contains learnerEmail, secondsSpent, and other fields.
// If the model later adds a new sensitive field, it could be leaked.
```

The snippet above illustrates a **design risk**: an exclusion list must be updated every time the source model grows. With an allowlist (`toSafeView`), new source fields do not automatically leak into the DTO. In TypeScript, `delete` also faces type constraints and applies only to deletable optional properties; here `internalNote` is optional.

Similarly, rest syntax:

```ts
const { learnerEmail, internalNote, ...rest } = progressRecords[0];
// `rest` still contains all other source fields, including future additions.
```

Useful internally when you truly want "all fields except two," but **should not be treated as an access-control mechanism for exposed fields**. For nested structures, spread/rest is also a shallow copy; child references can still be shared.

### Projection Changes the Output Contract

After projection, the data type is `LearnerProgressView`, **no longer `ProgressRecord`**. A function needing `secondsSpent` cannot compute totals from a DTO that omitted that field. Therefore, transformation steps must be ordered so every operation still has the data it needs.

For example, if both total study time and the lesson list are needed:

```ts
type LearnerProgressSummary = Readonly<{
  totalSeconds: number;
  lessons: readonly LearnerProgressView[];
}>;

function summarizeLearnerProgress(
  rows: readonly ProgressRecord[],
  learnerId: string,
  courseId: string
): LearnerProgressSummary {
  const selected = rows.filter(row =>
    row.learnerId === learnerId && row.courseId === courseId
  );
  return {
    totalSeconds: selected.reduce(
      (total, row) => total + row.secondsSpent, 0
    ),
    lessons: selected.map(toLearnerProgressView)
  };
}
```

We compute `totalSeconds` from the filtered source **before or alongside** projecting to the DTO, because that field no longer exists on the UI record. If `secondsSpent` comes from an external API, validate that it is a non-negative integer and that the sum does not exceed the safe integer range before computing; a `number` type annotation alone does not guarantee that.

## 5. Order of Filtering and Projection

A common application pipeline is:

```mermaid
flowchart LR
    R[Source data] --> V[Validate contract]
    V --> F[Filter needed records]
    F --> A[Compute values needing source fields]
    A --> P[Project to result contract]
    P --> O[Return API / store / display]
```

**Filter first, project later** usually makes sense when the filter condition relies on fields omitted from the output, and when constructing DTOs has non-trivial cost. In the progress example, we filter by `learnerId` and `courseId` before dropping those fields from the display result.

However, order is not a rigid rule. If projection retains all fields used for filtering, the two orders may yield equivalent results; if projection drops filter fields, the order cannot be swapped arbitrarily. Other operations such as sorting, grouping, pagination, and deduplication also affect semantics:

```text
Filter → Sort → Take first 10 records → Project fields
```

This flow differs from:

```text
Take first 10 records → Filter → Project fields
```

In the second flow, if the first 10 records contain few matching elements, the result may have fewer than 10 records even when the full dataset contains many valid elements. When paginating, choose appropriate filters, stable sort order, and total-count calculation.

### Filtering, Projection, and Deduplication Are Three Different Things

```ts
const codes = ["A", "A", "B"];
const projected = codes.map(code => ({ code }));
console.log(projected.length); // 3 — does not automatically deduplicate

const uniqueCodes = [...new Set(codes)];
console.log(uniqueCodes); // ["A", "B"]
```

For complex records, deduplication requires defining a **business key**. Two records with different timestamps might share `learnerId` and `lessonId` while reflecting two distinct events; arbitrarily dropping one can lose important history.

## 6. Removing Unnecessary Data Differs from Deleting Source Data

In practice, the phrase "removing data" can mean three very different actions:

| Action | Actual Meaning | Example | Impact |
|---|---|---|---|
| **Omit from result** | Create a projection with fewer fields | Return `lessonId` and `status` to UI | Source data remains intact. |
| **Exclude from working set** | Drop rows not matching a condition | Process only `COURSE-DOP` progress | Persistent data is unchanged. |
| **Delete at source storage** | Mutate persistent data | Delete records from SQL | Requires authorization, transactions, retention policy, and recovery handling if applicable. |

Most `filter()` and `map()` operations in examples are **read transformations**, not database deletions. Omitting sensitive fields from a DTO does not automatically erase them from databases, logs, caches, or previously transmitted copies.

Separating these three meanings is essential when discussing security and data lifecycles. For instance, minimizing data returned in an API reduces unnecessary exposure, but it does not replace authorization checks or personal-data governance policies.

## 7. Pushing Filtering and Projection Down to the Database

If data resides in a relational database and the application needs only a small subset, filtering and field selection can be pushed down into the query:

```sql
SELECT lesson_id, status, updated_at_iso
FROM lesson_progress
WHERE learner_id = :learner_id
  AND course_id = :course_id
ORDER BY lesson_id;
```

`WHERE` selects rows meeting the condition; the column list after `SELECT` specifies which fields are returned. The driver or mapping layer can convert column name `lesson_id` to `lessonId` in the application DTO. The `:learner_id` parameter syntax is illustrative; actual syntax varies by DBMS/driver. **Always use parameterized queries**; never concatenate user-supplied identifier strings directly into SQL.

Compared to `SELECT *` followed by filtering and projecting everything in the application, the query above can reduce rows, columns, and network payload. However, actual gains depend on indexes, query plans, table size, and filter selectivity. For large datasets, inspect `EXPLAIN` and measure query duration along with returned data volume before deciding.

Do not confuse SQL projection with deleting data from a table. Also do not assume `SELECT` without `DISTINCT` deduplicates rows. If you need to count distinct learners who completed a lesson, you may need `COUNT(DISTINCT learner_id)` or a defined grouping rule.

For calls to external service APIs, the same principle applies: request only needed fields and record subsets if the protocol supports it, rather than downloading everything and discarding most of it. Outputs still need contract validation before passing to business functions.

## 8. Performance: Reducing Memory, Batch Processing, and Locality

Each `filter()` or `map()` over an `n`-element array typically traverses the data once, with **O(n)** time complexity per operation when the predicate and projection take constant time. In the two-step example, `filter` allocates a temporary array of `k` matching elements and `map` allocates `k` result objects. This cost is completely acceptable for typical datasets; when processing millions of records, measure actual allocations and runtime.

### Fuse Operations into One Loop When Justified

To avoid the temporary array created by `filter()`, use a single loop and allocate target records only for kept elements:

```ts
function getLearnerProgressViewOnePass(
  rows: readonly ProgressRecord[],
  learnerId: string,
  courseId: string
): readonly LearnerProgressView[] {
  const result: LearnerProgressView[] = [];
  for (const row of rows) {
    if (row.learnerId !== learnerId || row.courseId !== courseId) {
      continue;
    }
    result.push(toLearnerProgressView(row));
  }
  return result;
}
```

`result.push()` is **mutating a local buffer owned exclusively by the function**; it does not modify `rows` or source objects. This is a reasonable DOP trade-off when reducing intermediate allocations while keeping input/output contracts clear. Do not claim a loop is always faster than `filter().map()`; optimizers, data types, and dataset sizes can produce different outcomes. Benchmark with a representative workload if performance is critical.

### Physical Representation May Differ from Business Representation

When computing statistics over large numbers of records, the program may not need to read `learnerEmail` or `internalNote` in the hot loop. Some specialized paths can convert validated data into **Structure of Arrays (SoA)**:

```text
Array of Structures (AoS):
[
  { lessonId: "A", statusCode: 2, secondsSpent: 300 },
  { lessonId: "B", statusCode: 1, secondsSpent: 120 }
]

Structure of Arrays (SoA):
lessonIds:      ["A", "B"]
statusCodes:    [2,   1]
secondsSpent:   [300, 120]
```

To preserve the meaning of each record, columns must have the **same element count**, and elements at the same index must belong to the same logical object. If only counting records by status, columnar data allows sequential reads of `statusCodes` without touching other fields. Computations over homogeneous numeric arrays can be leveraged by compilers or engines using **SIMD** under suitable conditions; meanwhile **ECS** in games/simulations uses components and systems to process sets of entities with matching data. These are specialized organization techniques connected to selecting only the data needed for processing.

Memory locality, SIMD, and batching **do not automatically make a projection faster**. Re-encoding data, converting AoS to SoA, and managing buffers all have costs. Optimize only after identifying which accesses are bottlenecks, then measure throughput, runtime, memory, and conversion overhead.

## 9. Validating the Contract After Transformation

Filtering and projection **do not automatically validate input data**. If `status` from an API is a misspelled string like `"compeleted"`, `map` can still copy that value into the DTO if data has not passed runtime validation. Declaring `ProgressRecord` in TypeScript does not validate JSON from the network.

The output contract of the example can specify:

- `lessonId` must be a non-empty string; `status` must belong strictly to `LessonStatus`.
- `updatedAtIso` must represent a point in time following the agreed timestamp format.
- `learnerEmail` and `internalNote` do not appear in the public DTO.
- Every output record belongs to the correct learner, course, and data scope the caller is authorized to view.
- If a deduplicated list of lessons is required, keys and selection rules must be defined, because `filter`/`map` do not guarantee uniqueness.

Separate steps into **external data validation → authorization/context checks → filtering and transformation → output formatting**. Output validation is also valuable at critical boundaries, especially when multiple sources or schema versions supply data.

### Testing Correctness and Invariants

For the sample data above, worthwhile tests include:

| Case | Expected Result |
|---|---|
| Learner `L-01`, course `COURSE-DOP` | Two rows: `LESSON-01` completed, `LESSON-02` in progress. |
| Learner `L-02`, course `COURSE-DOP` | One row: `LESSON-01` completed. |
| Learner with no records | Empty array `[]`, no unexpected errors. |
| Source model adds field `internalToken` | DTO still contains only the three allowed fields. |
| Input contains wrong type or invalid status | Rejected at validation step, not silently copied into DTO. |
| After retrieving result, inspect `progressRecords` | Original array and source objects remain unmodified. |

Also test result ordering if the UI or pagination depends on order. `filter()` and `map()` preserve the relative order of selected elements, but **do not sort automatically**. If chronological order is needed, add an explicit sort step; for instance use `[...selected].sort(...)` to avoid mutating the source array, or `toSorted()` in runtimes that support it.

## 10. Common Mistakes

| Mistake | Why It Is Problematic | Remedy |
|---|---|---|
| Returning full source record to client and letting client drop fields | Sends excess information and increases data-leak risk | Project allowlisted fields server-side before returning results. |
| Copying `{ ...record }` then deleting a few keys | New fields can accidentally appear in output | Use an allowlist when constructing DTOs. |
| Projecting too early, losing fields needed for computation | Subsequent functions lack data or must reload source | Order pipeline steps according to each step's data needs. |
| Filtering by truthiness instead of business condition | Wrongly drops `0`, `false`, or valid optional values | Write explicit comparison expressions. |
| Using `map` and assuming duplicates were removed | Multiple records may still share the same key | Deduplicate or group by business key. |
| Paginating before filtering | Results do not reflect the intended dataset | Establish the proper order of filtering, sorting, and pagination. |
| Nesting `filter` inside a loop to find related records | Can cause heavy repeated scanning cost | Group/index with a `Map` or use an appropriate query. |
| Optimizing with SoA/SIMD before measuring | Conversion overhead may outweigh benefits | Benchmark on realistic data and workloads. |

## 11. Practice Exercises

A learning platform has a list of progress records with `learnerId`, `courseId`, `lessonId`, `status`, `secondsSpent`, `updatedAtIso`, `learnerEmail`, and `internalNote`. A new feature needs to display a table of a learner's incomplete lessons while also returning total study time for the viewed course.

1. Write a filter predicate keeping the right learner, right course, and status `not_started` or `in_progress`. Why should you avoid filtering with `status !== "completed"` if the system might add new statuses in the future?
2. Design a public DTO containing only `lessonId`, `status`, and `updatedAtIso`. Explain why allowlist projection is easier to control than deleting `learnerEmail` from a full copy.
3. Should total study time be computed over **all lessons in the course** or only **incomplete lessons**? Determine the business requirement before choosing the order of filtering and aggregation.
4. If sorting by update timestamp and then paginating are required, where should these two operations sit relative to filtering and projection?
5. If there are millions of records in SQL, write a query fetching only the needed columns, then explain how indexes, `EXPLAIN`, and measurements evaluate performance.
6. If data is converted to SoA arrays, state the invariants needed so columns do not get out of alignment across rows.

**Key Takeaway:** Filtering determines **which records are kept**; projection determines **which fields are kept in each record**. Omitting data from a result does not mean deleting source data. In DOP, express transformations with functions that have clear contracts, select only the data needed for each task, avoid copying or exposing unnecessary fields, and optimize memory layout only when measurements demonstrate a benefit.
