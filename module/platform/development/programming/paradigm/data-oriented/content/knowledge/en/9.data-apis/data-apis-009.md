# Keeping Contracts Stable While Changing Internal Layout

A system designed with **Data Oriented Programming (DOP)** might start by representing data as readable records, then evolve to columnar arrays, indexed structures, sequential buffers, or component sets to handle high throughput. Those changes serve **how the program stores and accesses data**. They do not have to alter the **API contract** consumed by mobile apps, web UIs, or external services.

Within the **Data APIs** chapter, this lesson explains how to keep data meaning and format stable at external boundaries while optimizing internal data layouts. The focus is on separating the **public data model** from **physical representation**, using explicit conversion layers, preserving invariants, and verifying compatibility before switching execution paths.

> **Key idea:** The API promises *what consumers may rely on*; internal layout decides *how the system fulfills that promise*. Switching from AoS to SoA, adding indexes, or optimizing in batches are implementation details. Changing units, field meanings, sort rules, or missing-data handling can break the contract even if the JSON keeps the exact same shape.

## 1. Two Boundaries: External Contract vs. Internal Layout

Suppose a learning platform returns a learner's progress. Consumers care which lessons are completed, time spent, and when progress updated. They do not need to know whether the system stores progress in JavaScript objects, SQL tables, contiguous numeric arrays, or caches.

An API contract can specify:

- **Resource and invocation:** HTTP method, path, parameters, and auth/permission rules.
- **Structure:** field names, types, required vs. optional fields, array and object shapes.
- **Semantics:** `secondsSpent` is in seconds, `status` takes only published values, `updatedAtIso` is a UTC instant.
- **Result rules:** filtering by learner/course, element ordering, empty-result behavior, pagination, and duplicate guarantees.
- **Errors and compatibility:** HTTP status codes, error shapes, unknown-field handling, and versioning rules.

Meanwhile, internal data layout covers how records sit in memory, choosing Array of Structures (**AoS**) vs. Structure of Arrays (**SoA**), encoding statuses as numbers, indexing by learner, batching, caching, and physical storage organization.

| Decision | Part of public contract? | Explanation |
|---|---|---|
| JSON field `secondsSpent` measured in seconds | **Yes** | Clients may perform calculations assuming this unit. |
| Returned status is `completed` or `in_progress` | **Yes** | Enum values are part of API semantics. |
| Rows returned in ascending `lessonId` order | **Yes, if promised** | Changing order can affect UI display, reconciliation, and pagination. |
| Using `Uint8Array` to store status codes | No | Internal representation that can change as needed. |
| Using `Map`, SQL indexes, or array-scan filters | No | Different execution strategies can yield equivalent results. |
| Rule returning `[]` when no lessons exist | **Yes** | Never silently switch from an empty array to `null`. |

**Contract stability does not require byte-for-byte identical JSON**: JSON object key order is generally not a guarantee. However, every property clients are entitled to rely on must remain intact per the published contract.

## 2. Example: A Stable Learning Progress API

Suppose the public endpoint is:

```http
GET /v1/learners/L-01/progress?courseId=COURSE-DOP
Accept: application/json
```

For an authorized learner, a successful response looks like:

```json
{
  "learnerId": "L-01",
  "courseId": "COURSE-DOP",
  "lessons": [
    {
      "lessonId": "LESSON-01",
      "status": "completed",
      "secondsSpent": 300,
      "updatedAtIso": "2026-12-01T09:00:00Z"
    },
    {
      "lessonId": "LESSON-02",
      "status": "in_progress",
      "secondsSpent": 120,
      "updatedAtIso": "2026-12-02T10:00:00Z"
    }
  ]
}
```

The illustrative contract specifies that lessons are sorted ascending by `lessonId`, each `(learnerId, courseId, lessonId)` tuple has at most one **current-state** record, `secondsSpent` is a non-negative integer in **seconds**, and `updatedAtIso` is a UTC instant in the agreed format. If the course has no lessons yet, `lessons: []`. Distinguish this current-state set from a **historical event stream**, where the same lesson can appear multiple times.

Here, `learnerId` from the path must be **authenticated and authorized** against the caller's identity. A client-supplied query filter does not replace access control. The example focuses on data representation and transformation once the request is authorized.

Type definitions for the public contract:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type LessonProgressDto = Readonly<{
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number; // Seconds, non-negative integer
  updatedAtIso: string;  // UTC ISO 8601
}>;

type ProgressResponse = Readonly<{
  learnerId: string;
  courseId: string;
  lessons: readonly LessonProgressDto[];
}>;
```

Static types catch errors in TypeScript source code, yet **do not validate JSON at runtime**. Ingress handlers must still validate value constraints, uniqueness, and permissions at the appropriate boundary.

## 3. First Layout: Array of Records (AoS)

A straightforward initial representation is an array of records, each holding all fields for one progress entry:

```ts
type ProgressRow = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;
  updatedAtIso: string;
  internalSource: string; // Internal use only
}>;

const rows: readonly ProgressRow[] = [
  {
    learnerId: "L-01", courseId: "COURSE-DOP",
    lessonId: "LESSON-01", status: "completed",
    secondsSpent: 300, updatedAtIso: "2026-12-01T09:00:00Z",
    internalSource: "sync-worker"
  },
  {
    learnerId: "L-01", courseId: "COURSE-DOP",
    lessonId: "LESSON-02", status: "in_progress",
    secondsSpent: 120, updatedAtIso: "2026-12-02T10:00:00Z",
    internalSource: "web"
  }
];

function findFromRows(
  source: readonly ProgressRow[],
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  return source.filter(row =>
    row.learnerId === learnerId && row.courseId === courseId
  );
}
```

The API must not return `rows` directly because they contain `internalSource`, a field outside the public contract. Instead, a **presenter/mapper layer** builds the output object from an allowlist of fields:

```ts
function toResponse(
  learnerId: string,
  courseId: string,
  selected: readonly ProgressRow[]
): ProgressResponse {
  const lessons: LessonProgressDto[] = selected.map(row => ({
    lessonId: row.lessonId,
    status: row.status,
    secondsSpent: row.secondsSpent,
    updatedAtIso: row.updatedAtIso
  }));

  lessons.sort((a, b) =>
    a.lessonId < b.lessonId ? -1 : a.lessonId > b.lessonId ? 1 : 0
  );

  return { learnerId, courseId, lessons };
}

const responseA = toResponse(
  "L-01", "COURSE-DOP",
  findFromRows(rows, "L-01", "COURSE-DOP")
);
console.log(responseA.lessons.length); // 2
```

`findFromRows()` only fetches data; `toResponse()` formats it and enforces the API contract's sort rule. If storage changes later, `toResponse()` stays untouched as long as the retrieval layer returns records conforming to the internal contract.

**Note:** In this example, `ProgressRow` is treated as already validated. Ensure identifiers are non-empty, statuses belong to the enum, timestamps are valid, seconds are non-negative integers, and no two current-state entries share the same key. If read straight from JSON or a SQL driver, validation/normalization must run before treating this type as trusted.

## 4. Second Layout: Columnar Arrays (SoA)

When scanning millions of records for analytics, the system may primarily read `status` and `secondsSpent`. AoS gives natural per-record access, yet can add allocation pressure and pull unneeded fields during certain workloads. We can switch to SoA, storing each attribute in its own column where **elements at the same index belong to the same logical record**.

```text
AoS:
  [ {lessonId: L1, status: completed, secondsSpent: 300},
    {lessonId: L2, status: in_progress, secondsSpent: 120} ]

SoA:
  lessonIds:      [L1, L2]
  statusCodes:    [ 2,  1]   // 0 = not_started, 1 = in_progress, 2 = completed
  secondsSpent:   [300,120]
```

To illustrate, keep `ProgressRow` at the internal boundary and change the underlying **storage structure** to columns:

```ts
type ProgressColumns = Readonly<{
  learnerIds: readonly string[];
  courseIds: readonly string[];
  lessonIds: readonly string[];
  statusCodes: Uint8Array;
  secondsSpent: Uint32Array;
  updatedAtIso: readonly string[];
  internalSources: readonly string[];
}>;

function encodeStatus(status: ProgressStatus): number {
  switch (status) {
    case "not_started": return 0;
    case "in_progress": return 1;
    case "completed": return 2;
  }
}

function decodeStatus(code: number): ProgressStatus {
  switch (code) {
    case 0: return "not_started";
    case 1: return "in_progress";
    case 2: return "completed";
    default: throw new Error(`Invalid status code: ${code}`);
  }
}

function toColumns(source: readonly ProgressRow[]): ProgressColumns {
  for (const row of source) {
    if (!Number.isSafeInteger(row.secondsSpent) ||
        row.secondsSpent < 0 || row.secondsSpent > 0xffffffff) {
      throw new Error("secondsSpent exceeds Uint32Array range");
    }
    // Other fields were validated at the data-ingestion boundary.
  }

  return {
    learnerIds: source.map(row => row.learnerId),
    courseIds: source.map(row => row.courseId),
    lessonIds: source.map(row => row.lessonId),
    statusCodes: Uint8Array.from(source.map(row => encodeStatus(row.status))),
    secondsSpent: Uint32Array.from(source.map(row => row.secondsSpent)),
    updatedAtIso: source.map(row => row.updatedAtIso),
    internalSources: source.map(row => row.internalSource)
  };
}

function findFromColumns(
  columns: ProgressColumns,
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  const result: ProgressRow[] = [];
  for (let i = 0; i < columns.learnerIds.length; i++) {
    if (columns.learnerIds[i] !== learnerId ||
        columns.courseIds[i] !== courseId) {
      continue;
    }
    result.push({
      learnerId: columns.learnerIds[i],
      courseId: columns.courseIds[i],
      lessonId: columns.lessonIds[i],
      status: decodeStatus(columns.statusCodes[i]),
      secondsSpent: columns.secondsSpent[i],
      updatedAtIso: columns.updatedAtIso[i],
      internalSource: columns.internalSources[i]
    });
  }
  return result;
}

const columns = toColumns(rows);
const responseB = toResponse(
  "L-01", "COURSE-DOP",
  findFromColumns(columns, "L-01", "COURSE-DOP")
);

console.log(JSON.stringify(responseA) === JSON.stringify(responseB)); // true
```

**Identical JSON contract**, two different storage strategies. `findFromColumns()` reconstructs the needed fields and decodes numeric statuses back to public strings. Code `2` is an internal optimization detail; emitting `"status": 2` instead of `"completed"` breaks the API contract.

### Mandatory Invariants When Using SoA

All columns must have the same length, the same record order, and aligned identity relationships. If `statusCodes[1]` of `LESSON-02` is paired with `secondsSpent[0]` of `LESSON-01`, the output may be **type-correct yet semantically wrong**. Verify column alignment when constructing/loading data; never sort a single column in isolation.

The example stores seconds in `Uint32Array` and proactively checks bounds before converting. If a value exceeds `2^32 - 1`, coercing straight into `Uint32Array` silently loses bits; changing representations requires domain bounds and conversion rules. Likewise, valid API status codes must map cleanly on read/write and reject unrecognized internal codes.

`Readonly<ProgressColumns>` does not make `Uint8Array` or `Uint32Array` contents immutable at runtime. Under concurrency, avoid arbitrary column writes while processes read; use clear ownership, snapshots, dedicated buffers, or synchronization so one response never mixes data from different state versions.

The snippet illustrates conversion rather than claiming SoA is always faster. If every request converts all data to columns and then rebuilds records, conversion overhead can slow the system down. SoA shines when data is loaded once and many tasks scan specific columns repeatedly.

## 5. Placing Adapters at the Right Boundary

To swap internal layouts with minimal disruption elsewhere, maintain a stable **logical data-access interface** between the API layer and storage:

```ts
interface ProgressReader {
  findByLearnerAndCourse(
    learnerId: string,
    courseId: string
  ): Promise<readonly ProgressRow[]>;
}

async function getProgressResponse(
  reader: ProgressReader,
  learnerId: string,
  courseId: string
): Promise<ProgressResponse> {
  const selected = await reader.findByLearnerAndCourse(
    learnerId, courseId
  );
  return toResponse(learnerId, courseId, selected);
}
```

One adapter can query SQL and map rows to `ProgressRow`; another can read SoA, ECS, or caches. Response construction uses the exact same contract. In production, authorization checks live in orchestration/before retrieval, and external input validation lives at its respective boundary.

```mermaid
flowchart TD
    C[Web / Mobile / Other services] --> API[HTTP API: public contract]
    API --> AUTH[Authentication and authorization]
    AUTH --> APP[Application logic using ProgressReader]
    APP --> P[Presenter builds ProgressResponse]
    P --> API
    APP --> R{Retrieval adapter}
    R --> A[AoS: record list]
    R --> S[SoA: columns + status codes]
    R --> D[DB / index / cache]
    A --> V[Normalize to ProgressRow]
    S --> V
    D --> V
    V --> APP
```

These are **adapter options**; a single request need not touch all of them. `ProgressReader` is an *internal port*: it expresses the capability to read business-meaningful data without prescribing where it lives. The API DTO is a separate contract for external consumers. Both contracts can evolve independently as long as mapping layers preserve meaning.

Never let details like `columnIndex`, `statusCode`, or cache keys appear in public DTOs merely because a new storage layer uses them. Letting an internal choice harden into a public constraint makes future optimizations harder.

## 6. What Must Stay Constant Beyond Field Names

A response can preserve its JSON structure yet still break compatibility due to **semantic changes**. When changing data layouts, check at least these dimensions:

| Guarantee | Example breaking change | How to keep stable |
|---|---|---|
| **Field names and types** | `status` changed from string to number | Decode internal codes to enum strings before egress. |
| **Units and precision** | `secondsSpent` changed from seconds to ms; large values overflow | Pin units; validate bounds before encoding. |
| **Field semantics** | `updatedAtIso` changed from update time to cache-load time | Keep true semantic source; publish a new contract if meaning changes. |
| **Ordering and uniqueness** | Array returned in column order; duplicate lesson appears | Sort and enforce logical keys before API return. |
| **Missing, `null`, empty arrays** | No data returns `null` instead of `[]` | Specify empty-result behavior explicitly. |
| **Permissions and data scope** | New filter forgets to scope by learner | Enforce permissions and selection filters at proper boundaries. |
| **Snapshot consistency** | Some columns come from old version, others from new | Use snapshots or synchronization on reads/writes. |
| **Error/routing behavior** | Unauthorized data treated differently as not-found than before | Preserve published error policies or version changes. |

For instance, packing status codes into bitfields to save RAM is safe only if decoding still emits `completed`, `in_progress`, and `not_started`. Adding a `paused` status is a **contract domain change** that can break clients using exhaustive `switch` statements over older values. Do not treat that as a purely physical change.

Similarly, storing timestamps as epoch integers can help sorting or math. Yet if the API promises `updatedAtIso` as UTC ISO 8601 strings, conversion must restore that format without losing promised precision. Physical schemas can diverge from public schemas provided mappings preserve meaning.

## 7. Separating Internal Changes from API Evolution

Not every change can be hidden inside an adapter. When business requirements change—for example, the API begins returning multiple historical states instead of a single current state—review the contract and possibly introduce a new version.

Distinguish two cases:

1. **Compatible implementation change:** switching AoS to SoA, adding indexes, partitioning data, caching, moving from loop filters to SQL, or batching, provided observable results and guarantees stay intact.
2. **Contract change:** altering types, names, units, meanings, required fields, enum values, pagination behavior, or error semantics that clients depend on. Evaluate compatibility, communicate, and roll out cleanly, sometimes via a new API version.

For example, `GET /v1/...` can run on either layout, whereas returning `completedAtMs` instead of `updatedAtIso` should not slip into V1 as a "display optimization". That is a change clients must handle.

Schemas across layers also serve different goals: SQL schemas guard uniqueness and persistence integrity; internal models optimize access; HTTP schemas define external communication. Keep them aligned via mapping rules and tests without forcing identical column names or physical types.

## 8. Contract Testing When Changing Layouts

Instead of testing only a column encoder, test the output consumers actually observe. Given well-defined input data, both implementations must produce **semantically equivalent results**.

```ts
function publicResultsEqual(
  a: ProgressResponse,
  b: ProgressResponse
): boolean {
  // Works here because toResponse normalizes ordering and
  // builds DTO fields in the same allowlisted order.
  return JSON.stringify(a) === JSON.stringify(b);
}

const oldResult = toResponse(
  "L-01", "COURSE-DOP",
  findFromRows(rows, "L-01", "COURSE-DOP")
);
const newResult = toResponse(
  "L-01", "COURSE-DOP",
  findFromColumns(toColumns(rows), "L-01", "COURSE-DOP")
);

console.log(publicResultsEqual(oldResult, newResult)); // true
```

Comparing JSON strings here is a simple illustration because both results share the same presenter. In real tests, compare parsed structures per contract while ignoring non-guaranteed details such as JSON object key order. **Never compare only array lengths or response byte counts**: misaligned columns can still produce well-formed JSON with wrong values.

Essential test groups:

| Scenario | What to assert |
|---|---|
| Two valid lessons | Both AoS and SoA return identical IDs, statuses, seconds, and timestamps. |
| No results | Returns `lessons: []`, never `null` or out-of-contract errors. |
| Unordered source rows | Presenter still returns the published sort order. |
| Record with `0` seconds | Preserved accurately as `0`, not dropped by truthy checks. |
| `secondsSpent` exceeds `Uint32Array` | Caught before coercing into a lossy storage type. |
| Invalid status code in column | Caught rather than emitted raw to the API. |
| Duplicate logical keys | Caught at load/storage or handled per contract, never silently returning two states. |
| New internal field added | Does not appear automatically in public DTOs. |
| Unauthorized caller | Rejected per permission policy regardless of active adapter. |

**Property-based testing** can generate varied valid datasets and check that `toResponse(findFromRows(...))` and `toResponse(findFromColumns(toColumns(...)))` match. Include empty sets, large counts, skewed distributions, and near-duplicate keys. Test untrusted-input errors separately at the validation boundary.

## 9. Performance: Optimize Hot Paths While Preserving Contracts

Switching layouts is a **performance hypothesis** that requires measurement, not an automatic win. Ideal layouts depend on access patterns:

- **AoS** is handy when an operation reads many fields of one record, such as building a detailed lesson response.
- **SoA** can shine when repetitive math touches the same field across many records, such as scanning statuses across millions of lessons.
- **Key indexes** avoid full scans when looking up one learner; in the example, `findFromColumns()` still scans sequentially and does not prove SoA improves `GET` endpoint latency.
- **Batch processing** cuts per-record orchestration overhead; contiguous numeric arrays can aid **memory locality** and **SIMD** when operations and runtimes match.
- **ECS (Entity Component System)** in games and simulations separates data components from processing systems; for entity-read APIs, a layer building stable DTOs from needed components is still required. ECS does not define HTTP contracts.

Real optimizations often combine techniques: index `learnerId + courseId` to locate rows quickly, store numeric columns for analytics, and build DTOs at the API boundary. Every layer carries memory and synchronization costs. Caching or read replicas can introduce **stale data**; if the contract promises freshness or consistency, verify those too.

When evaluating before/after, measure on identical data and load: end-to-end API latency (especially p95/p99), throughput, allocations, peak memory, conversion time between layouts, and index maintenance cost. Measure batch scans separately so you do not misinterpret results from a keyed-lookup endpoint.

**Safe internal changes** require both outcomes: the contract stays accurate and performance actually meets measured goals. A layout that speeds up column scans yet slows down primary endpoints may not fit the current workload.

## 10. Controlled Rollout of Layout Changes

In live systems, never swap an entire data path based on one successful micro-example. Proceed step by step:

1. **Lock down current contract:** document field names, types, units, filters, ordering, empty states, permissions, and error behavior; add tests for observable responses.
2. **Form a performance hypothesis:** identify which task is too slow, which fields are hot, and whether allocation or access patterns are the bottleneck.
3. **Build the new adapter:** move to SoA/indexes/new structures internally while keeping ports and presenters stable. Enforce invariants when creating and updating the new representation.
4. **Shadow compare:** run both paths on the same snapshot or test dataset, compare normalized results, and measure speed. In production, account for cost and data privacy during comparisons.
5. **Shift traffic gradually:** use server-side adapter switches or feature flags, watch contract-error rates, latency, and resource usage, and keep a clear rollback path.
6. **Verify write consistency:** if dual read/write representations coexist, define source of truth, sync ordering, cutover points, and concurrent update handling.
7. **Complete transition:** once results and metrics meet targets, retire the legacy path cleanly; API docs and clients never need to know physical storage changed.

Reads are often easier to migrate than writes. When records are updated row-by-row while syncing to columns, systems risk column drift, lost updates, or torn snapshots. Clear write ownership, transactions, versioning, and update rules are vital to keeping contracts truly stable.

## 11. Common Misconceptions

| Misconception | What to understand instead |
|---|---|
| "Keeping the JSON identical keeps the API identical." | You must also preserve promised field semantics, units, ordering, permissions, and error behavior. |
| "Switching AoS to SoA forces responses to become columnar arrays." | Columns are internal details; presenters can rebuild the same public DTOs. |
| "Typed arrays automatically make data valid." | Typed arrays have numeric coercion rules; validate bounds and preserve column alignment. |
| "Renaming fields in a mapper is enough." | Verify semantics, precision, missing values, duplicates, and concurrency states. |
| "Memory optimization automatically speeds up endpoints." | Keyed queries may need indexes; conversions and DTO creation have costs. |
| "Returning internal records saves code." | Leaks internal fields and couples clients to implementation details. |
| "Comparing two sample JSON outputs is enough." | Test empty sets, edge values, column invariants, permissions, concurrency, and real load. |

## 12. Practice Exercises

A team migrates learning-progress storage from `ProgressRow[]` to columns `learnerIds`, `lessonIds`, `statusCodes`, and `secondsSpent`. Clients currently call `GET /v1/learners/{id}/progress` to render lessons and study durations.

1. List at least five contract guarantees the team must preserve besides JSON field names.
2. If `statusCodes` uses `0/1/2`, which layer should translate codes into `not_started/in_progress/completed`? Why not return numeric codes straight to clients?
3. If one column is sorted while other columns stay unchanged, what kind of bug occurs? Why might TypeScript still treat the arrays as type-valid?
4. If total study time exceeds `Uint32Array` limits, what representation or contract options exist? Which option best preserves the existing API?
5. Two implementations return identical content in different lesson orders. If the API promises ascending order by `lessonId`, is that a compatible change?
6. Write a test and benchmark plan proving the new adapter both preserves the contract and speeds up scanning millions of progress entries without regressing common endpoint latency.

**Key takeaway:** API contracts protect the stability consumers rely on; internal data layouts are tools to meet processing and performance goals. In DOP, keep public boundary data and rules crystal clear, use adapters/presenters to translate representations, guard invariants, and verify observable behavior before switching from AoS to SoA, adding indexes, batching, or applying other optimizations.
