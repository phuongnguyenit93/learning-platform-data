# Mark-Then-Sweep vs. Immediate Deletion Inside a Loop

## Learning Objectives

After this lesson, you can:

1. Explain why **deleting elements inside a loop** can **skip items, double-process items, invalidate iterators, or alter ordering**.
2. Distinguish **immediate deletion**, **reverse iteration**, **swap-remove**, **filtering to a new array**, **mark-then-sweep**, and **stable compaction**.
3. Choose a strategy based on **deletion ratio, ordering requirements, buffer ownership, index structures, dataset scale**, and memory budgets.
4. Use markers/tombstones or **deferred command buffers** to avoid mutating collections concurrently read by systems, iterators, or other workers.
5. Write TypeScript with **input validation**, **separation of decision from write phases**, **snapshot preservation**, and consistent index updates.
6. Distinguish **in-RAM single-owner atomicity** from **database/distributed transactions, soft deletes, tombstones, and garbage collection**.
7. Design tests and benchmarks comparing **total complexity, locality, allocations, GC, peak memory, throughput, p95/p99**, and correctness.

---

## 1. The Problem: A Loop Mutating the Collection It Iterates Over

In a batch pipeline, we frequently remove elements that are no longer valid:

- Deleting completed jobs whose retention window expired.
- Destroying dead entities during an ECS update tick.
- Removing expired products from a result list.
- Pruning closed connections from a registry.
- Dropping duplicate events, expired sessions, or validation failures.

The most intuitive code **deletes elements as soon as it sees them during iteration**:

```typescript
const numbers = [1, 2, 4, 5];

for (let i = 0; i < numbers.length; i++) {
  if (numbers[i] % 2 === 0) {
    numbers.splice(i, 1);
  }
}

console.log(numbers); // [1, 4, 5] — wrong: 4 remained!
```

Why was `4` skipped?

```text
Initial:
index:   0  1  2  3
value:  [1, 2, 4, 5]
            ^
            i = 1

Delete element at i = 1:
value:  [1, 4, 5]
            ^
            4 shifted down into index 1

Loop increments i to 2:
value:  [1, 4, 5]
               ^
               i = 2, now reading 5

=> 4 is never checked.
```

This is an **index-shifting bug**, unrelated directly to cache performance. However, calling `splice` can also shift many elements in memory, making the approach both **bug-prone** and **costly** when repeated many times.

### 1.1. "Deletion" Has Multiple Meanings

Before picking an algorithm, clarify the requirement:

| Meaning of deletion | Example | Mandatory condition |
|---|---|---|
| **Exclude from output** | Omit invalid rows from return value | Need not mutate source |
| **Remove from RAM collection** | Prune job array | Must not desync indices or secondary references |
| **Destroy ECS entity** | Entity dies after damage system | Must not break iteration/queries or handles |
| **Logical delete marker** | `deletedAt`, `isDeleted` | Every reader must apply consistent filtering |
| **Durable delete** | Delete database row | Transactions, foreign keys, audit, isolation |
| **Free heap memory** | Allow GC to reclaim objects | No remaining live references keeping objects alive |
| **Reclaim off-heap resources** | Close sockets, files, GPU buffers | Proper lifecycle cleanup, error handling |

**Mark-then-sweep in application logic is not blindly calling `delete` on every resource.** Often the goal is simply **computing the set of elements to remove**, then **applying changes at a safe boundary**.

## 2. Questions to Answer Before Deleting

The right choice stems from the **data contract** and **access pattern**:

1. **Does order matter?** E.g., event histories must preserve chronological ordering.
2. **Does anything else hold references/indices into the collection?** Shifting or swapping breaks them.
3. **Does removal depend on other elements?** If so, deleting early can alter later decisions.
4. **Are there side effects?** DB writes, notifications, or resource cleanup must not fire mid-way before success is certain.
5. **What is the deletion rate?** 1 in 1,000,000 or 70% per pass?
6. **How often does scanning occur?** Once, every frame, or every few batches?
7. **Is the dataset huge?** Can RAM hold both old and new arrays simultaneously?
8. **Is all-or-nothing atomicity needed?** If one item fails, were earlier items allowed to be deleted?
9. **Are readers running concurrently?** How are snapshots and ownership structured?
10. **Do secondary indices exist?** `Map<ID, index>`, `Set<ID>`, secondary lookups, adjacency lists...
11. **Does deletion need undo, audit, or retry?** Logical deletion may beat immediate physical deletion.
12. **When must physical cleanup happen?** Are there backlog thresholds, memory budgets, or SLAs?

**Data-Oriented Programming (DOP)** encourages explicit data, contracts, and transformations while minimizing hidden mutations. **Data-Oriented Design (DOD)** adds focus on scan loops, locality, data movement, and allocations. Together they suggest: **deciding what to delete and performing the deletion are two separable responsibilities**.

## 3. Immediate In-Loop Deletion: Fixing the Bug Still Has Trade-offs

Not every immediate deletion is broken. If deletions are **independent**, the structure is exclusively owned, and index math is right, safe patterns exist.

### 3.1. Iterating Backwards

```typescript
const values = [1, 2, 4, 5];

for (let i = values.length - 1; i >= 0; i--) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1);
  }
}

console.log(values); // [1, 5]
```

Removing index `i` leaves earlier elements (indices `< i`) untouched in the unvisited prefix, preventing skipped elements.

**Preconditions:** the predicate must be independent of remaining elements, and forward processing order must not be required. Reverse iteration alters **the order of error detection, logs, or side effects**.

### 3.2. Iterating Forward and Advancing Only When Keeping

```typescript
const values = [1, 2, 4, 5];

let i = 0;

while (i < values.length) {
  if (values[i] % 2 === 0) {
    values.splice(i, 1);
    // Do not increment i: the element shifted into i needs inspection.
  } else {
    i++;
  }
}

console.log(values); // [1, 5]
```

This preserves left-to-right inspection order. Yet repeated `splice` calls on large arrays remain expensive.

### 3.3. Why Those Approaches May Still Scale Poorly

On an array of length \(N\), deleting near the front shifts trailing elements. Across \(K\) deletions at unfavorable positions, shift work can reach:

\[
O(KN),
\]

and when \(K=O(N)\), total work reaches \(O(N^2)\).

This is a **standard contiguous-array cost model**; exact JavaScript `Array` internals depend on the engine, so do not assume fixed nanosecond costs.

For \(N=100\), a few `splice` calls are simple and plenty fast. For \(N=1{,}000{,}000\) with heavy deletions every tick, prefer **marking and compacting in one pass**.

### 3.4. Iterator Rules Differ Across Data Structures

A C++ `vector` iterator can be invalidated on erase/insert. Java collections often use fail-fast iterators that throw if mutated outside the iterator API. JavaScript `for...of` over `Array` or `Map` has language-defined behavior, yet **that does not make mid-loop structural mutation business-safe**.

Never adopt a blanket rule like "iterators are always safe for deletion." Read the collection/framework contract. In ECS, removing a component can **move an entity between storage/archetypes**; even if an iterator keeps running, it is not guaranteed to visit the right entity set.

## 4. Swap-Remove: Fast Deletion When Reordering Is Allowed

When **element order does not matter**, overwrite the removed slot with the final element and `pop`:

```typescript
function swapRemoveAt<T>(items: T[], index: number): T {
  if (
    !Number.isSafeInteger(index) ||
    index < 0 ||
    index >= items.length
  ) {
    throw new RangeError("index out of bounds");
  }

  const removed = items[index];
  const last = items.length - 1;

  if (index !== last) {
    items[index] = items[last];
  }

  items.pop();
  return removed;
}

const entities = ["A", "B", "C", "D"];
swapRemoveAt(entities, 1);
console.log(entities); // ["A", "D", "C"]
```

Advantage: given an index, removal takes constant steps (\(O(1)\) model) without shifting the entire tail.

**Trade-offs:**

- Original order is lost.
- Any `Map<ID, index>` must update the moved tail element's index.
- Readers holding raw indices or non-generational handles may read **the wrong entity** after a swap.
- When scanning with an increasing index, after deleting you must **re-evaluate the current index**, since the tail element just moved there.

### 4.1. Looping with Swap-Remove Without Skipping

```typescript
const entities = [
  { id: "A", dead: false },
  { id: "B", dead: true },
  { id: "C", dead: true },
  { id: "D", dead: false }
];

let i = 0;

while (i < entities.length) {
  if (entities[i].dead) {
    swapRemoveAt(entities, i);
    // Element swapped from the end must be inspected at i.
  } else {
    i++;
  }
}

console.log(entities.map(e => e.id)); // ["A", "D"]
```

If entity processing triggers order-dependent side effects, swap-remove changes outcomes even without skipping entities. It fits **dense component storage** lacking ordering guarantees—not orders, logs, or FIFO queues.

## 5. Mark-Then-Sweep: Separating Decisions from Structural Mutation

The **mark-then-sweep** pattern in application processing has two phases:

1. **Mark:** scan a stable dataset and identify **which elements to remove**, without mutating the collection being iterated.
2. **Sweep/compact:** apply all decisions at an **ownership boundary**, update indices, and publish results.

```mermaid
flowchart LR
    A["Input snapshot"] --> B["Evaluate condition"]
    B --> C["Markers / removal ID set"]
    C --> V{"Invariants & write rights valid?"}
    V -->|No| E["Abort plan / report error<br/>No partial deletion"]
    V -->|Yes| S["Compact / build new snapshot"]
    S --> I["Build or update indices"]
    I --> P["Publish next state"]
```

### 5.1. Illustration with a Job List

```text
Initial:
[A-live, B-dead, C-live, D-dead, E-live]

MARK phase:
[A-live, B-dead, C-live, D-dead, E-live]
          ^                 ^
        marked            marked

SWEEP phase:
[A-live, C-live, E-live]

Readers scanning the initial set observe no reordering or shifting
while selection conditions are evaluated.
```

Benefits of separating phases:

- Never mutates the structure while iterating to find candidates.
- Allows **validating the entire batch** before writing any mutation.
- Enables batching, deduplicating, ordering, or scheduling cleanup.
- Reduces element movement to **one compaction pass**.
- Makes predicates and write phases independently testable.
- Suits ECS/systems needing **deferred commands** after query loops.

**Not free:** may add a scan pass, marker storage/sets, and keeps "dead" elements in RAM until cleanup runs.

### 5.2. How to Store Marks?

| Marking mechanism | Advantage | Caveat |
|---|---|---|
| `boolean deleted` on record | Intuitive, direct read | Mutates object, aliasing, stale snapshots |
| `Set<ID>` to remove | Leaves source untouched, auto-dedups | Hash/metadata; IDs must be stable and unique |
| `Uint8Array` by dense index | One byte/slot, contiguous scan | Indices shift on swap/reorder; needs versioning |
| Bitset | Minimal bytes per flag | Bit manipulation and alignment/bounds |
| Command buffer `Despawn(entityHandle)` | Decouples decisions from ECS mutation | Handle may go stale; revalidate at apply time |
| Tombstone with reason/timestamp | Supports audit, retry, policy cleanup | Readers must filter and physically purge on schedule |

**Pick ID or index based on lifecycle.** Marking index `5` stays valid only if slot 5 still holds the same entity at sweep time. In ECS with swap-remove or slot reuse, **generational entity handles (ID + generation)** are far safer than raw indices.

## 6. Sweeping via Single-Pass Stable Compaction

When **relative order of surviving elements** must be preserved, use two pointers:

- `read` inspects each original element.
- `write` points to the next slot for a surviving element.

### 6.1. In-Place Compaction Algorithm

```typescript
type Keyed = Readonly<{ id: string }>;

function sweepMarkedInPlace<T extends Keyed>(
  rows: T[],
  markedIds: ReadonlySet<string>
): number {
  const before = rows.length;
  let write = 0;

  for (let read = 0; read < before; read++) {
    const row = rows[read];

    if (markedIds.has(row.id)) {
      continue;
    }

    rows[write] = row;
    write++;
  }

  // Drop trailing references so GC can collect if no aliases exist.
  rows.length = write;
  return before - write;
}

const rows = [
  { id: "A" },
  { id: "B" },
  { id: "C" },
  { id: "D" },
  { id: "E" }
];

const marked = new Set(["B", "D"]);
const removed = sweepMarkedInPlace(rows, marked);

console.log(removed);             // 2
console.log(rows.map(r => r.id)); // ["A", "C", "E"]
```

### 6.2. Why Order Is Preserved

Every surviving element appears **once in ascending `read` order** and is written to consecutive ascending `write` slots. No tail element is ever swapped into the middle.

Invariant after processing `0..read-1`:

> Slice `rows[0..write-1]` contains **precisely the elements to keep** from the scanned prefix, in **original order**.

Complexity:

- Time: \(O(N)\) assuming average \(O(1)\) `Set` membership checks.
- Scratch memory: \(O(1)\) for the **compaction step**, **excluding** the marker `Set` itself.
- One linear scan, usually friendlier to cache locality than repeated mid-array `splice` calls.

### 6.3. Preconditions for Safe In-Place Usage

This performs **in-place mutation**. Use only when:

- The caller exclusively owns `rows` and no reader expects the old array snapshot.
- The mark phase is complete; no arbitrary async/callback runs mid-sweep and fails halfway.
- Marks use **stable IDs**, not mutable indices.
- Any `Map<ID, index>` is updated or rebuilt after compaction.
- Inputs were verified free of duplicate IDs if uniqueness is required.

TypeScript `ReadonlySet` restricts API calls at compile time **without freezing the set at runtime**. The mark set must not mutate concurrently during the sweep.

### 6.4. Using an Index-Aligned Flag Array

If data occupies stable dense slots across the whole batch:

```typescript
function sweepFlagsInPlace<T>(
  rows: T[],
  flags: Uint8Array
): number {
  if (flags.length !== rows.length) {
    throw new Error("Flag count and element count mismatch");
  }

  const before = rows.length;
  let write = 0;

  for (let read = 0; read < before; read++) {
    if (flags[read] !== 0) continue;
    rows[write++] = rows[read];
  }

  rows.length = write;
  return before - write;
}
```

`flags[read]` maps to **the element's position at phase start**. If anything inserts, deletes, or swaps elements before the sweep, that mapping **breaks**. Lock the structure, verify a version counter, or mark by ID/generation instead.

## 7. Filtering to a New Array: Simple and Snapshot-Friendly

To avoid mutating the input array:

```typescript
type Item = Readonly<{
  id: string;
  expired: boolean;
}>;

const input: ReadonlyArray<Item> = [
  { id: "A", expired: false },
  { id: "B", expired: true },
  { id: "C", expired: false }
];

const retained = input.filter(item => !item.expired);

console.log(retained.map(item => item.id)); // ["A", "C"]
console.log(input.length);                 // 3: source unchanged
```

`filter` preserves relative order at \(O(N)\) cost in standard models, allocating a new array holding references to surviving elements. It **does not deep-clone** objects.

When multiple readers retain older snapshots, building a new array and **publishing it atomically** is often cleaner than in-place mutation. Costs:

- Allocates a new array.
- Both **old and new arrays** may live concurrently during transition.
- If inner objects remain mutable via aliases, old snapshots are **not deeply immutable** just from copying the array.

### 7.1. When Is `filter` Better Than Flags + Compaction?

- Moderate data sizes, infrequent cleanup.
- Simplicity is prioritized and old snapshots must stay readable.
- Few secondary indices needing incremental updates.
- Pure predicate with no side effects or complex transaction constraints.

### 7.2. When Should Marking Be Split from `filter`?

- The entire predicate pass must validate **before** any mutation occurs.
- Multiple systems contribute IDs to remove.
- Deduplication, auditing, or authorization checks must precede commit.
- Multiple related indices must update consistently together.
- Stale plans must be caught via version checks.
- You want to test "who to remove" independently from "what sweep retains."

## 8. Strategy Comparison Summary

Suppose an array holds \(N\) elements and \(K\) require deletion, ignoring engine-specific optimizations and exact position distributions.

| Strategy | Estimated work | Extra memory | Preserves order | Mutates source? |
|---|---|---|---|---|
| Forward `splice` with index adjustment | Up to \(O(KN)\) | Usually minimal | Yes | Yes |
| Reverse `splice` | Up to \(O(KN)\) | Usually minimal | Yes | Yes |
| Swap-remove with known index | \(O(K)\) deletes; plus lookup cost | \(O(1)\) per op | **No** | Yes |
| `filter` to new array | \(O(N)\) | \(O(N-K)\) refs | Yes | No |
| Mark `Set<ID>` + stable compaction | Expected \(O(N+K)\) if K IDs known; plus mark cost | \(O(K)\) marks, \(O(1)\) sweep | Yes | Yes |
| Mark flags + stable compaction | \(O(N)\) sweep, plus mark cost | \(O(N)\) flag bytes | Yes | Yes |
| Mark + build new snapshot & index | Expected \(O(N+K)\) plus mark cost | \(O(N)\) new snapshot/index | Yes | Leaves old snapshot intact |
| Tombstone + periodic sweep | Mark \(O(1)\)/ID; sweep structure-dependent | Unreclaimed dead data | Depends | Logical mutation |

**No row is "always fastest."**

- For \(N=20\), a couple of `splice` calls are often the cleanest choice.
- For \(N=1{,}000{,}000\) and \(K=400{,}000\) removed from an ordered array, single-pass compaction is usually worthwhile.
- For \(K=3\) with direct indices into an **unordered** sparse set, swap-remove avoids scanning \(N\) elements.
- If readers hold prior snapshots, `filter` or building a new snapshot can be architecturally right despite extra RAM.
- For database-backed records, scanning an in-RAM array does not solve durability or isolation.

### 8.1. Break-Even Model

Let \(c_s\) be relative per-element shift cost during `splice`, and \(c_c\) be average per-element cost in one compaction pass.

In adverse cases:

\[
T_{\text{splice}}\sim c_sKN,
\qquad
T_{\text{compact}}\sim c_cN+T_{\text{mark}}.
\]

When \(K\) is large, compaction wins easily. When \(K\) is tiny and indices are known directly, scanning all \(N\) elements in compaction can cost more. **This is solely a decision model**, not measured timings: factor in marker creation, GC, cache locality, and secondary indices.

## 9. What to Mark and at What Timestamp?

A key principle of mark-then-sweep is **clear semantics for the removal set**.

Suppose a job has:

- `status`: `queued` or `done`.
- `expiresAtMs`: retention expiration timestamp.
- Rule: delete only jobs that are **done** and **past retention expiration**.

Correct condition:

\[
shouldRemove(job, cutoff)
= (job.status=\text{done})\land(job.expiresAtMs\le cutoff).
\]

A `queued` job **must not be deleted** merely because `expiresAtMs` passed if the contract defines expiration for completed records. If the business also wants expired queued jobs purged, that is **a separate policy** requiring explicit design.

### 9.1. Freeze the Decision Timestamp

Never call `Date.now()` per element when purging a snapshot against one cutoff: jobs at the start and end of the array would be compared against different times. **Fix `cutoffMs` once** at the start of the batch.

```typescript
type PurgeCandidate = Readonly<{
  id: string;
  status: "queued" | "done";
  expiresAtMs: number;
}>;

function shouldPurge(
  row: PurgeCandidate,
  cutoffMs: number
): boolean {
  return row.status === "done" &&
    row.expiresAtMs <= cutoffMs;
}
```

This is a **pure predicate**: identical records and cutoff yield identical results without hidden system-clock dependencies.

### 9.2. Marks May Need Reasons

When multiple deletion causes exist:

```typescript
type RemovalReason =
  | "RETENTION_EXPIRED"
  | "INVALIDATED_BY_POLICY"
  | "EXPLICIT_USER_REQUEST";

type RemovalMark = Readonly<{
  id: string;
  reason: RemovalReason;
  decidedAtMs: number;
}>;
```

Do not treat reasons as decorative labels. User-requested deletion may carry different **deadlines, authorization, and audit rules** than cache eviction; retention events may fall under compliance laws. Collapsing everything into one boolean destroys policy verification.

## 10. End-to-End TypeScript Example: Two-Phase Job Store Cleanup

This example models a **local job store** maintaining an ordered list, an ID index, and snapshot versioning. We:

1. Parse untrusted input into contract-valid records.
2. **Mark:** determine all job IDs eligible for removal.
3. **Sweep:** construct a new array and new index preserving surviving order.
4. **Publish:** swap snapshot/index/version inside a single synchronous owner once built.
5. Test old snapshots, no-op purges, and contract errors.

Snippets `10.1` through `10.6` concatenate **in order into one file**. This demonstrates in-RAM processing, **not database transactions**.

### 10.1. Data and Error Contracts

```typescript
type JobStatus = "queued" | "done";

type JobRecord = Readonly<{
  id: string;
  status: JobStatus;
  expiresAtMs: number;
  payloadBytes: number;
}>;

type BatchErrorCode =
  | "INVALID_SHAPE"
  | "INVALID_ID"
  | "INVALID_STATUS"
  | "INVALID_TIME"
  | "INVALID_SIZE"
  | "DUPLICATE_ID"
  | "TOO_MANY_RECORDS"
  | "VERSION_OVERFLOW";

type BatchError = Readonly<{
  code: BatchErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: BatchError }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T = never>(
  code: BatchErrorCode,
  path: string,
  message: string
): Result<T> {
  return {
    ok: false,
    error: { code, path, message }
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validJobId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length >= 1 &&
    value.length <= 128 &&
    value.trim() === value;
}

function validTimestamp(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0;
}
```

**Scope note:** IDs must be unique across the store. Multi-tenant apps usually require a composite key `(tenantId, jobId)` or explicit partitioning, never unscoped IDs across tenants. `payloadBytes` is byte-size metadata, **not an actually retained payload** here.

### 10.2. Validating Input Before Indexing

```typescript
function parseJobs(raw: unknown): Result<ReadonlyArray<JobRecord>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE",
      "$",
      "Job store input must be an array."
    );
  }

  if (raw.length > 1_000_000) {
    return failure(
      "TOO_MANY_RECORDS",
      "$",
      "Exceeds one-million-job example limit."
    );
  }

  const seen = new Set<string>();
  const jobs: JobRecord[] = [];

  for (let i = 0; i < raw.length; i++) {
    const value: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(value)) {
      return failure(
        "INVALID_SHAPE",
        path,
        "Each job must be an object."
      );
    }

    if (!validJobId(value.id)) {
      return failure(
        "INVALID_ID",
        path + ".id",
        "Invalid or unnormalized ID."
      );
    }

    if (value.status !== "queued" && value.status !== "done") {
      return failure(
        "INVALID_STATUS",
        path + ".status",
        "Invalid job status."
      );
    }

    if (!validTimestamp(value.expiresAtMs)) {
      return failure(
        "INVALID_TIME",
        path + ".expiresAtMs",
        "Expiration time must be a non-negative integer."
      );
    }

    if (!validTimestamp(value.payloadBytes)) {
      return failure(
        "INVALID_SIZE",
        path + ".payloadBytes",
        "Payload size must be a non-negative integer."
      );
    }

    if (seen.has(value.id)) {
      return failure(
        "DUPLICATE_ID",
        path + ".id",
        "Job ID must be unique in store."
      );
    }

    seen.add(value.id);

    // Primitive fields copied; no aliases to input retained.
    jobs.push(Object.freeze({
      id: value.id,
      status: value.status,
      expiresAtMs: value.expiresAtMs,
      payloadBytes: value.payloadBytes
    }));
  }

  return success(jobs);
}
```

**Never use `JSON.parse(payload) as JobRecord[]` instead of runtime validation.** TypeScript casts perform zero runtime checks. Real adapters must also bound bytes, record count, JSON nesting depth, parse duration, and access permissions before accepting inputs.

### 10.3. Job Store and Purge Summary

```typescript
type JobSnapshot = Readonly<{
  version: number;
  rows: ReadonlyArray<JobRecord>;
}>;

type PurgeSummary = Readonly<{
  scanned: number;
  marked: number;
  removed: number;
  remaining: number;
  version: number;
}>;

class JobBatchStore {
  #rows: ReadonlyArray<JobRecord>;
  #byId: Map<string, JobRecord>;
  #version = 0;

  private constructor(rows: ReadonlyArray<JobRecord>) {
    this.#rows = Object.freeze(rows.slice());
    this.#byId = new Map(
      rows.map(row => [row.id, row] as const)
    );
  }

  static create(raw: unknown): Result<JobBatchStore> {
    const parsed = parseJobs(raw);
    if (!parsed.ok) {
      return { ok: false, error: parsed.error };
    }

    return success(new JobBatchStore(parsed.value));
  }

  get version(): number {
    return this.#version;
  }

  get size(): number {
    return this.#rows.length;
  }

  readById(id: string): JobRecord | undefined {
    return this.#byId.get(id);
  }

  snapshot(): JobSnapshot {
    return Object.freeze({
      version: this.#version,
      rows: this.#rows
    });
  }

  purgeCompleted(cutoffMs: number): Result<PurgeSummary> {
    if (!validTimestamp(cutoffMs)) {
      return failure(
        "INVALID_TIME",
        "cutoffMs",
        "Invalid purge cutoff timestamp."
      );
    }

    const before = this.#rows;
    const markedIds = new Set<string>();

    // MARK: evaluate on a snapshot without mutating structure.
    for (const row of before) {
      if (
        row.status === "done" &&
        row.expiresAtMs <= cutoffMs
      ) {
        markedIds.add(row.id);
      }
    }

    if (markedIds.size === 0) {
      // No changes: do not bump version or allocate
      // a full copy just to retain existing data.
      return success({
        scanned: before.length,
        marked: 0,
        removed: 0,
        remaining: before.length,
        version: this.#version
      });
    }

    if (this.#version >= Number.MAX_SAFE_INTEGER) {
      return failure(
        "VERSION_OVERFLOW",
        "version",
        "Cannot publish next version."
      );
    }

    // SWEEP: build new state without publishing yet.
    const nextRows: JobRecord[] = [];
    const nextById = new Map<string, JobRecord>();

    for (const row of before) {
      if (markedIds.has(row.id)) continue;

      nextRows.push(row);          // Preserve stable order.
      nextById.set(row.id, row);  // Build index matching new snapshot.
    }

    // COMMIT: no await/external callbacks between assignments.
    // Only the store owner may swap these two structures.
    this.#rows = Object.freeze(nextRows);
    this.#byId = nextById;
    this.#version++;

    return success({
      scanned: before.length,
      marked: markedIds.size,
      removed: markedIds.size,
      remaining: this.#rows.length,
      version: this.#version
    });
  }
}
```

### 10.4. What Makes These Two Phases Safe?

Inside `purgeCompleted`:

- Uses caller's `cutoffMs` rather than **reading the clock mid-loop**.
- Marks against validated data and current snapshot without **mutating source**.
- Marks by **ID**, independent of compacted positions.
- Leaves snapshot/version untouched if nothing needs removal.
- Fails **before mutating** if version cannot increment.
- Constructs the full **new array and new index** before publishing.
- Contains no `await` or external callbacks inside the commit section.
- Old snapshots hold `Object.freeze` arrays of `Object.freeze` primitive-field records; readers never see stale snapshots mutate through this API.

Assigning multiple fields **is not a hardware or multi-threaded transaction**. In single-threaded synchronous JavaScript with one owner, other code cannot interleave between assignments absent callbacks/yields. Systems using shared memory, native addons, or multiple processes require explicit synchronization.

### 10.5. Test Run: Deleting the Exact Set, Preserving Order and Snapshots

```typescript
const created = JobBatchStore.create([
  {
    id: "A",
    status: "done",
    expiresAtMs: 500,
    payloadBytes: 128
  },
  {
    id: "B",
    status: "queued",
    expiresAtMs: 100,
    payloadBytes: 256
  },
  {
    id: "C",
    status: "done",
    expiresAtMs: 2_000,
    payloadBytes: 512
  },
  {
    id: "D",
    status: "done",
    expiresAtMs: 1_000,
    payloadBytes: 64
  }
]);

if (created.ok) {
  const store = created.value;
  const oldSnapshot = store.snapshot();

  const result = store.purgeCompleted(1_000);

  if (result.ok) {
    console.log(result.value.removed);   // 2
    console.log(result.value.remaining); // 2
    console.log(result.value.version);   // 1
  }

  console.log(
    store.snapshot().rows.map(row => row.id)
  ); // ["B", "C"]

  console.log(
    oldSnapshot.rows.map(row => row.id)
  ); // ["A", "B", "C", "D"] — old snapshot untouched

  console.log(store.readById("A")); // undefined
  console.log(store.readById("C")?.status); // "done"

  const repeated = store.purgeCompleted(1_000);

  if (repeated.ok) {
    console.log(repeated.value.removed); // 0
    console.log(repeated.value.version); // 1, no unnecessary bump
  }
}
```

Rule `expiresAtMs <= cutoffMs` removes `A` and `D`, including `D` expiring **exactly at cutoff**. `B` is past expiration yet still `queued`, so **retained**. `C` is `done` but not yet expired.

### 10.6. Error Test: No Half-Finished State

```typescript
const invalid = JobBatchStore.create([
  {
    id: "A",
    status: "done",
    expiresAtMs: 100,
    payloadBytes: 10
  },
  {
    id: "A",
    status: "done",
    expiresAtMs: 200,
    payloadBytes: 20
  }
]);

console.log(invalid.ok); // false: DUPLICATE_ID

const good = JobBatchStore.create([
  {
    id: "X",
    status: "done",
    expiresAtMs: 100,
    payloadBytes: 1
  }
]);

if (good.ok) {
  const before = good.value.snapshot();

  const failureResult = good.value.purgeCompleted(NaN);
  console.log(failureResult.ok); // false: INVALID_TIME

  console.log(good.value.version === before.version); // true
  console.log(good.value.size === before.rows.length); // true
}
```

Key lesson: **a fast deletion loop that mutates data before validating the whole input is a risky design**. Splitting mark/sweep sharpens failure boundaries.

## 11. When to Switch from Snapshot Copying to In-Place Compaction?

`JobBatchStore` builds fresh snapshots to keep versions immutable. When record counts are huge and batches run nonstop, allocating fresh arrays and indices can become expensive.

Switch to **in-place compaction** when:

1. **One single owner** holds mutation rights over the buffer.
2. No reader retains old arrays or indices.
3. Marks are finalized with no interleaved structural mutations.
4. Indices can be rebuilt or updated for every shifted slot.
5. Marker cleanup and reference release are handled cleanly.

### 11.1. Rebuilding the Index After Compaction

```typescript
type IndexedItem = Readonly<{ id: string; score: number }>;

function rebuildIndex(
  rows: ReadonlyArray<IndexedItem>
): Map<string, number> {
  const byId = new Map<string, number>();

  for (let i = 0; i < rows.length; i++) {
    if (byId.has(rows[i].id)) {
      throw new Error("Duplicate ID after compaction");
    }
    byId.set(rows[i].id, i);
  }

  return byId;
}
```

If the old array mapped `A→0, B→1, C→2` and B is removed, C's index becomes 1. Removing only `B` from the Map while leaving `C→2` causes wrong lookups or out-of-bounds reads.

**Never assume `Map<ID, index>` updates itself** when an array undergoes `splice`, `filter`, stable compaction, or swap-remove.

### 11.2. Handle Stability

A raw index `2` is not stable identity when records move. Solve this via:

- Stable IDs + ID-to-position mappings.
- ECS handles combining `slot + generation`.
- Prohibiting readers from holding raw positions across structural updates.
- Snapshot versions and API-mediated lookups instead of raw buffer aliases.

Avoid using array indices as primary business keys when lifecycles shift frequently.

## 12. ECS and Deferred Despawn: The Classic Mark–Sweep Case

A system identifies dead entities after updating Health. If it **destroys entities immediately while iterating the query**, storage may swap-remove, pulling another entity into the current slot or shifting archetypes.

```text
Query: all(Health, Position)
System: if Health.current <= 0 then Despawn

Risks of immediate deletion:
  entity shifts slots
  iterator / query cache may invalidate
  next entity gets skipped
  old component references go stale
```

### 12.1. Buffer Commands, Apply After Iteration

```typescript
type EntityHandle = Readonly<{
  id: number;
  generation: number;
}>;

type DespawnCommand = Readonly<{
  entity: EntityHandle;
  reason: "HEALTH_DEPLETED";
}>;

// Pseudocode against a World interface with lifecycle checks:
function collectDeadEntities(
  world: {
    queryHealth(): ReadonlyArray<EntityHandle>;
    getHealth(e: EntityHandle): number | undefined;
  }
): ReadonlyArray<DespawnCommand> {
  const commands: DespawnCommand[] = [];

  for (const entity of world.queryHealth()) {
    const health = world.getHealth(entity);

    if (health !== undefined && health <= 0) {
      commands.push({
        entity,
        reason: "HEALTH_DEPLETED"
      });
    }
  }

  return commands;
}
```

Then, at a safe boundary:

```text
commands = collectDeadEntities(world)

for command in deduplicated(commands):
    if world.isAlive(command.entity):
        world.destroy(command.entity)
    else:
        apply policy for stale command

world.refreshQueryIndexesIfRequired()
```

This is a **deferred structural command**. Benefits:

- Leaves entity sets unchanged during the decision phase.
- Collects commands across systems and resolves conflicts together.
- Checks **generation** and liveness before committing.
- Logs or meters planned commands without perturbing iteration.

### 12.2. Do Not Overlook Command Conflicts

Multiple systems might target the same entity:

```text
Damage System:   Despawn(E)
Lifetime System: Despawn(E)
Spawner System:  AddComponent(E, Trail)
```

Policies needed:

- Deduplicate `Despawn(E)` by full entity handle, **including generation**.
- Should attaching a component to an already-despawned entity be ignored or raise an error?
- Does commit order across command groups matter?
- Must destroying an entity emit an event **at most once**?
- If a slot ID is reused, can a stale command hit the new entity?

**A `Set<number>` holding slot IDs alone is insufficient** when slots recycle. In generational worlds, command keys or final checks must include generation.

### 12.3. Mark–Sweep Is Not a Full State Snapshot

The entity list queried at frame start may stay fixed while **Health and Position mutate** in other systems. If despawn decisions must read a single consistent tick state, snapshots, scheduler ordering, or explicit read/write permissions are needed.

Deferred commands solve **mid-iteration structural mutation**; they do not automatically solve data races, snapshot consistency, or side effects.

## 13. When Removal Depends on Other Elements

Mark–sweep shines when deciding "who gets removed" is non-local.

### 13.1. Example: Keep Only the Last Event per ID

```text
Ordered input:
  A@1, B@2, A@3, C@4, B@5

Requirement:
  keep only the latest event per ID, preserving relative order.

Output:
  A@3, C@4, B@5
```

Deleting older events immediately upon seeing newer ones forces managing shifting indices and output order. A two-phase approach:

1. Scan backward; `Set<ID>` tracks seen IDs and **marks earlier duplicates**.
2. Scan forward; copy only unmarked events.

```typescript
type VersionedEvent = Readonly<{
  id: string;
  sequence: number;
}>;

function keepLastById(
  events: ReadonlyArray<VersionedEvent>
): ReadonlyArray<VersionedEvent> {
  const seen = new Set<string>();
  const remove = new Uint8Array(events.length);

  for (let i = events.length - 1; i >= 0; i--) {
    if (seen.has(events[i].id)) {
      remove[i] = 1;
    } else {
      seen.add(events[i].id);
    }
  }

  const kept: VersionedEvent[] = [];
  for (let i = 0; i < events.length; i++) {
    if (remove[i] === 0) kept.push(events[i]);
  }

  return kept;
}

const events: ReadonlyArray<VersionedEvent> = [
  { id: "A", sequence: 1 },
  { id: "B", sequence: 2 },
  { id: "A", sequence: 3 },
  { id: "C", sequence: 4 },
  { id: "B", sequence: 5 }
];

console.log(keepLastById(events).map(e => e.sequence));
// [3, 4, 5]
```

**Contract condition:** input is already ordered as desired and "last" means **last occurrence in input**. If business logic requires the maximum timestamp regardless of position, compare timestamps, define tie-breakers, and handle late events.

### 13.2. Separating Computation from Side Effects

`keepLastById` sends no emails, debits no accounts, and writes no DB rows. It purely **selects data**. If each event fired side effects as processed, pruning "older" events afterward cannot undo external effects.

Design **deduplication before side effects** or idempotency at storage boundaries. Never rely on post-processing mark–sweep to claim "exactly once" after side effects already fired multiple times.

## 14. Tombstones and Logical Deletion: Deferred Cleanup

A **tombstone** marks a record/slot as **logically deleted** without immediately reclaiming physical storage.

Session list example:

```typescript
type Session = Readonly<{
  id: string;
  closedAtMs: number | null;
}>;

// If closedAtMs != null, normal readers must not treat session as active.
```

When a session closes, set `closedAtMs` instead of shifting every entry right away. Later, a scheduled job **compacts** the list or purges records per retention policy.

### 14.1. Why Tombstones Are Useful

- Avoids structural changes during active scans.
- Records deletion timestamps and reasons.
- Batches many marks before one sweep.
- In certain hash tables or logs, preserves probe/sync metadata.
- In distributed systems, lets lagging replicas learn that a record existed and was deleted.

### 14.2. Costs of Tombstones

- Dead records and payloads still occupy RAM/disk.
- Readers must filter tombstones across every relevant query path.
- Indices accumulate dead entries, degrading lookup speed.
- Cleanup requires SLAs, watermarks, or thresholds; otherwise backlogs grow unboundedly.
- Purging tombstones too early during replication can cause deleted data to **resurface** from lagging replicas depending on protocol.

Tombstones **do not guarantee erasure of sensitive data** from copies, logs, backups, or caches. Security and retention rules must be enforced at the system layer.

### 14.3. Application Mark–Sweep Differs from Garbage Collection

In classic **mark-and-sweep GC**, the mark phase marks **reachable live objects to KEEP**, and sweep reclaims **unmarked** objects.

In this lesson's application examples, markers mean **REMOVE**. The two conventions are **inverted**!

Never read "mark-and-sweep" and assume marker bits share the same polarity everywhere. Name variables explicitly: `markedForRemoval` vs. `reachableForRetention`, and test accordingly.

### 14.4. Removing from an Array Does Not Trigger Immediate GC

After compaction, objects become collectible only when **zero live strong references** remain. References may linger in:

- Secondary `Map`/`Set` indices not yet updated.
- Old snapshots still held by readers.
- Closures, event queues, caches, or timers.
- Temp logs/buffers or subsystem references.

Even when unreachable, **actual GC timing is decided by the runtime**. Never treat a drop in `array.length` as proof that RSS must fall immediately.

## 15. Deleting in Databases: Soft Deletes and Physical Cleanup

Databases have transactions, foreign keys, query plans, and concurrency; `Array.splice` intuitions do not translate directly to deleting millions of SQL rows.

### 15.1. Logical Deletion First

```sql
-- PostgreSQL example with a deleted_at column.
UPDATE jobs
SET deleted_at = CURRENT_TIMESTAMP
WHERE id = $1
  AND deleted_at IS NULL;
```

Queries reading "active jobs" must consistently filter `deleted_at IS NULL` or query standardized views. Unique constraints, foreign keys, audits, and replicas must align with the application contract.

**Soft deletes do not physically erase data**, do not satisfy every data-erasure mandate automatically, and do not keep multi-table updates atomic without proper transactions.

### 15.2. Bounded-Batch Physical Cleanup

Illustrative PostgreSQL pattern:

```sql
WITH candidates AS (
  SELECT id
  FROM jobs
  WHERE status = 'done'
    AND expires_at <= $1
  ORDER BY id
  LIMIT $2
  FOR UPDATE SKIP LOCKED
)
DELETE FROM jobs AS j
USING candidates AS c
WHERE j.id = c.id
RETURNING j.id;
```

Idea:

1. Select a bounded batch of eligible candidates.
2. Lock matching rows inside the command's transaction.
3. Delete that batch in one SQL operation.
4. Return deleted IDs for accounting.

**Note:** this illustrates one database dialect and a hypothetical schema. `SKIP LOCKED` skips currently locked rows, requiring repeated runs for remainder cleanup. Tune batch limits, indexes, lock/WAL impact, foreign keys, transaction scope, and tenant isolation. Multi-worker setups need strategies preventing worker collisions or starvation.

### 15.3. Atomicity Boundaries

In RAM, building `nextRows` and swapping references inside a single owner is a **local snapshot publication**.

In a database, marking/deleting multiple rows requires **transactions and isolation** to protect invariants against concurrent writers.

Across multiple services, **emitting a "deleted" event and committing the database** are two steps that can fail independently. Use outboxes, idempotency, retries, and recovery workflows—an in-process marker `Set` never provides distributed exactly-once guarantees.

## 16. Cleanup Cadence: Every Tick, Threshold-Driven, or Batch-End?

Three common cleanup schedules:

| Timing | Benefit | Trade-off |
|---|---|---|
| **Right after marking in same batch** | Compact state, minimal tombstone backlog | Frequent sweeps if batches are tiny |
| **End of frame/tick** | Preserves ECS iteration; syncs with scheduler | "Pending despawn" entities linger briefly |
| **Periodic or threshold-based** | Amortizes many marks across one sweep | Retained dead memory, reader filtering, cleanup spikes |

### 16.1. A Tombstone-Ratio Policy

Suppose an array holds \(N\) slots with \(D\) marked slots. Cleanup may trigger when:

\[
\frac{D}{N} \ge \tau,
\]

where \(\tau\) is a system-chosen threshold—say 0.2 **purely as an experimental starting point**. There is no universal optimal ratio. Handle \(N=0\) explicitly to avoid division by zero.

Beyond ratios, monitor:

- Bytes retained by tombstones, not just slot counts.
- Single-sweep duration and p99 latency.
- New marks per second.
- Sweep rate/s and backlog bounds.
- Max age an item lingers after marking.
- Old snapshot retention and GC pressure.

### 16.2. The Backlog Problem

Suppose 5,000 records are marked every second while cleanup sustains only 4,000 records/s. During steady load before throttling, backlog grows at **1,000 records/s**.

"Marked" does not equal "resources freed." Increase cleanup throughput, throttle ingress, batch work, apply backpressure, tighten retention, or adjust storage architecture per contract.

### 16.3. Balancing Throughput and Tail Latency

Sweeping/compacting 10 million elements in one shot can trigger **CPU, allocation, or GC spikes**. Splitting cleanup into chunks caps per-pass duration while adding intermediate state to manage.

To keep ticks within a strict time budget, use an **incremental sweep** with a cursor, defining:

- Which snapshot/version does the cursor reference?
- May anything mutate the array while the cursor is mid-sweep?
- Do readers see marked-but-unswept elements?
- On interruption/resume, how are duplicates and skips avoided?

This trades off **simplicity, single-shot atomicity, and tail latency**.

## 17. Streaming and Data Larger Than RAM

For huge files or streams, avoid loading everything or building a massive marker `Set` when unnecessary.

A streaming pipeline can:

1. Read bounded chunks.
2. Validate records and evaluate predicates.
3. Write surviving records to a **temporary output**.
4. Flush/sync per storage protocol.
5. Publish the new file/revision only after full success.

```mermaid
flowchart TD
    S["Input stream"] --> C["Read bounded chunk"]
    C --> V["Validate & mark keep/drop"]
    V --> O["Write to temp output"]
    O --> Q{"More data?"}
    Q -->|Yes| C
    Q -->|No| F["Verify output integrity"]
    F --> P["Publish/swap revision"]
```

This is **streaming stable filter/compaction**. It requires no full-input RAM buffer when every record decides independently.

Yet if deletion depends on **the last event per ID** appearing at the very end of the file, single-pass streaming fails. Consider:

- Two read passes.
- External sort or disk-backed index.
- Bounded state in a database/KV store.
- Watermarks, time windows, and late-event policies.

**Never alter business semantics just to force sequential single-pass streaming.**

## 18. Ownership, Concurrency, and Versioning

Mark and sweep occur at separate moments. If another writer mutates data in between, markers go **stale**.

### 18.1. Stale Indices

```text
At version 8:
  index 3 = Entity A
  mark slot 3 for removal

Meanwhile:
  Entity A is deleted
  slot 3 is reassigned to Entity B

Sweep using index 3:
  accidentally deletes Entity B.
```

Prevention:

- Mark by **ID/generation**, not bare slots, when slots recycle.
- Tag plans with `structuralVersion` or epoch.
- Forbid structural mutations between mark and sweep, or detect version mismatch and **replan**.
- Revalidate business conditions at commit when external state can shift.
- Route mutations through a single-writer command queue.

### 18.2. List Snapshots vs. Data Snapshots

Copying an `Array<EntityHandle>` at query time only snapshots **the handle list**; component values can change immediately afterward. Holding `ReadonlyArray<JobRecord>` of immutable records captures values better in memory, yet **external process state** can still diverge.

When deletion decisions must stay consistent with database state, use database transactions/snapshot reads or optimistic version checks.

### 18.3. No `await` Between Local Prepare and Commit

Code like:

```typescript
// Anti-pattern pseudocode:
const toRemove = await findCandidates();
await notifyExternalService();
compactArray(toRemove);
```

gives zero guarantee that the collection matches `findCandidates`. Other tasks can mutate state during `await`.

If I/O is unavoidable:

1. Capture snapshot/version and candidate IDs.
2. Perform I/O outside the write lock.
3. Upon return, re-verify **version, permissions, removal criteria, and lifecycle**.
4. Commit conditionally; on conflict, retry or reject explicitly.

A homegrown `isDeleting = true` flag is also insufficient across processes.

### 18.4. Data Races and False Sharing

Multiple workers writing to one buffer need locks, atomics, or disjoint partitioning. Even writing distinct slots sharing the **same cache line** causes false sharing and cache-coherence traffic.

On `SharedArrayBuffer`, JavaScript `Atomics` apply only to supported typed arrays; never treat plain Array writes as cross-worker transactions.

## 19. Error Handling: Fail-Fast, Error Collection, and Resource Cleanup

A batch may contain contract-invalid elements.

### 19.1. Fail-Fast Before Mutating

To guarantee **nothing is deleted when a batch fails**:

1. Validate all inputs, IDs, permissions, and preconditions.
2. Build the mark plan.
3. Verify remaining invariants.
4. Construct the new state.
5. Commit only when error-free.

That is why `JobBatchStore` parses upfront and builds a new snapshot before publishing.

### 19.2. Intentional Partial Success

When requirements allow "100 jobs, 3 invalid, process the remaining 97," model outcomes explicitly:

```typescript
type PerItemOutcome =
  | Readonly<{ id: string; status: "REMOVED" }>
  | Readonly<{ id: string; status: "SKIPPED" }>
  | Readonly<{
      id: string;
      status: "FAILED";
      code: string;
    }>;
```

Callers need to know **which jobs succeeded and which failed** for safe retries. Never return a single boolean `true` for a partial batch.

### 19.3. Off-Heap Resource Cleanup Can Fail

Suppose an entity owns a file handle or GPU resource. Removing it from a list does not close files or free GPU memory. You may need to:

- Separate **prepare-to-destroy** from **resource release**.
- Use `try/finally` or language-level scoped resource management.
- Make close/release idempotent across retries.
- Track release failures for follow-up cleanup; never mark "released" while resources leak.
- Avoid unbounded I/O inside critical sections protecting array/index invariants.

Mark–sweep organizes **timing**, not every failure mode of external resource disposal.

## 20. Fair Benchmarking Between Immediate Deletion and Mark–Sweep

A fair microbenchmark must perform **the same work and produce the same result**.

### 20.1. Three Variants to Compare

1. **Reverse splice:** iterate backward and delete via `splice`.
2. **Stable compaction:** mark first, compact in one pass.
3. **Filter snapshot:** build a new array, leaving source intact.

If adding **swap-remove**, acknowledge that ordering is lost and compare **ID sets** rather than ordered arrays.

### 20.2. Illustrative Benchmark Harness

```typescript
type BenchRow = Readonly<{
  id: number;
  remove: boolean;
}>;

function reverseSplice(rows: BenchRow[]): void {
  for (let i = rows.length - 1; i >= 0; i--) {
    if (rows[i].remove) rows.splice(i, 1);
  }
}

function stableCompact(rows: BenchRow[]): void {
  let write = 0;
  for (let read = 0; read < rows.length; read++) {
    if (!rows[read].remove) {
      rows[write++] = rows[read];
    }
  }
  rows.length = write;
}

function filterSnapshot(
  rows: ReadonlyArray<BenchRow>
): ReadonlyArray<BenchRow> {
  return rows.filter(row => !row.remove);
}

function ids(rows: ReadonlyArray<BenchRow>): number[] {
  return rows.map(row => row.id);
}

function sameIds(a: number[], b: number[]): boolean {
  return a.length === b.length &&
    a.every((id, i) => id === b[i]);
}
```

To compare fairly, **clone inputs per iteration**, run each variant, and verify `sameIds` before recording timings. `reverseSplice` and `stableCompact` mutate private copies; `filterSnapshot` returns a new array.

**These are test-harness helpers**, not benchmark results measured in this article.

### 20.3. Workload Patterns to Test

| Scenario | \(N\) | Removal rate | What to observe |
|---|---:|---:|---|
| Tiny | 20 | 10% | Call overhead, simplicity |
| Sparse deletion | 100,000 | 0.01% | Is a full scan worthwhile? |
| Moderate deletion | 100,000 | 10% | `splice` shifts vs. compaction |
| Dense deletion | 1,000,000 | 70% | Throughput, peak RAM, GC |
| Front-loaded deletion | 100,000 | First 10% | Worst case for `splice` |
| Tail-loaded deletion | 100,000 | Last 10% | Favorable case for `splice` |
| Large payloads | 100,000 | 20% | Retained references and GC |
| Many secondary indices | 100,000 | 20% | Index rebuild/update cost |

Never benchmark a single random distribution and claim "compaction is X times faster everywhere." Deletion positions drastically alter results.

### 20.4. Measure the Full Path, Not Just One Loop

Report:

- **Mark** time (predicate evaluation).
- **Sweep/compact/filter** time.
- **Index update** or query-cache refresh time.
- **Off-heap resource cleanup** time, if any.
- Allocation rate, GC pauses, peak heap/RSS.
- Correctness: ordering, IDs, counts, duplicates, errors.
- Per-tick latency or p95/p99 when cleanup runs alongside interactive requests.
- CPU and memory bandwidth utilization if profiling tools support them.

**Fair comparison:** if reverse `splice` evaluates the predicate inline while mark–sweep marks in a separate pass, mark–sweep's total time **must include the mark pass**. If one rebuilds an index and the other doesn't, account for identical total work.

### 20.5. Controlling the Measurement Environment

- Warm up the JIT in TypeScript/JavaScript runtimes.
- Repeat runs and examine medians/distributions.
- Never mutate shared inputs and accidentally benchmark an already-pruned array on subsequent runs.
- Keep `N`, removal sets, and correctness invariants identical.
- Alternate variant execution order to reduce cache/GC bias.
- Distrust measurements near or below timer resolution.
- Do not assume JS `Array` matches C++ `std::vector` layout or cost.
- Include **DB/network read times** if modeling a real application flow.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forward `splice` with unconditional `i++` | Skips element shifted into old index | Reverse loop, hold `i`, or mark–sweep |
| Reverse iteration with order-sensitive side effects | Observed order reverses | Separate predicate from business-ordered commit |
| Swap-remove on ordered lists | Scrambles events/orders | Stable compaction or new snapshot |
| Deleting from array while keeping stale `Map<ID, index>` | Wrong lookups or out-of-bounds | Rebuild or update mappings |
| Marking by index across mid-way reorders | Deletes wrong item | Structural version or ID/generation |
| Using `Set<object>` to dedup by ID | Distinct object instances don't match | Store canonical IDs in Set |
| Marking and forgetting to sweep | Tombstones/backlog/retained memory grow | Cleanup cadence, thresholds, metrics |
| Sweeping live data read by multiple readers | Old snapshots mutate silently | New snapshots or strict ownership |
| Treating `ReadonlyArray` as runtime immutability | Mutable aliases still mutate | Encapsulate, freeze/copy appropriately |
| Treating RAM mark–sweep as a DB transaction | Lost updates or inconsistent restarts | DB transactions, version/CAS, recovery |
| Assuming array removal frees objects immediately | Maps/closures/snapshots retain references | Clear all strong references and check retained heap |
| Ambiguous marker flag naming | Confusing "keep" vs. "remove" | Name `markedForRemoval` and write tests |
| Sweeping everything in an interactive request | P99 spikes from CPU/GC | Bounded batches/deadlines, background cleanup |
| Deduplicating after side effects already ran | Duplicate effects cannot be undone | Idempotency before I/O or commit |
| Full scan when deleting a few known IDs | Unnecessary \(O(N)\) work | Indexed delete if structure/order allow |
| Benchmarking without mark/index costs | Unfair comparison | Measure full pipeline |
| Deleting inline just for shorter code | Hard to validate batch errors | Define failure semantics upfront |
| Soft deletes with readers forgetting filters | Deleted records leak into queries | Standardize views/queries/permissions |
| Sharing deletion rules across tenants | Risk of cross-tenant deletes/leaks | Scope keys by tenant |

## 22. Practice Exercises

### Exercise 1 — Spot the Skipped Element Bug

Given:

```typescript
const values = [1, 2, 4, 6, 7];

for (let i = 0; i < values.length; i++) {
  if (values[i] % 2 === 0) values.splice(i, 1);
}
```

**Task:** trace every deletion step and state the wrong output. Write two fixes: reverse iteration and a `while` loop that does not increment `i` on removal.

**Hint:** adjacent even numbers get skipped due to index shifting. Verify final output is `[1, 7]`.

### Exercise 2 — Choosing an Order-Preserving Approach

One million chronological events; 300,000 are marked duplicate, and surviving events must keep relative order.

**Task:** choose between stable compaction, swap-remove, or repeated `splice`; explain Big-O, memory, and business rationale.

**Hint:** stable compaction or filter snapshot; swap-remove breaks ordering.

### Exercise 3 — Why Does Swap-Remove Require Index Updates?

```text
rows: [A, B, C, D]
byId: A→0, B→1, C→2, D→3
```

Delete B by moving D into slot 1.

**Task:** write `rows` and `byId` afterward. Show the bug if `D→3` remains.

**Hint:** `rows=[A, D, C]`, `D→1`, and remove `B` from the Map.

### Exercise 4 — Marking by ID vs. Position?

An entity with handle `(slot=8, generation=2)` is marked for destruction. Before cleanup, it is destroyed elsewhere and slot 8 is reused for a generation-3 entity.

**Task:** if the marker stored only slot 8, what happens? Propose a check before despawning.

**Hint:** verify generation match, structural version, or owner policy.

### Exercise 5 — Estimating Cost

An array has \(N=100{,}000\) elements and \(K=40{,}000\) deletions in adverse positions.

**Task:** compare \(O(KN)\) for repeated `splice` against \(O(N+K)\) for mark + compact. Why can't you claim an exact speedup ratio from Big-O alone?

**Hint:** constant factors, caching, allocations, deletion positions, and index updates matter heavily.

### Exercise 6 — Checking Cutoff and Status

Four jobs:

```text
A: done,   expiresAt=500
B: queued, expiresAt=200
C: done,   expiresAt=2000
D: done,   expiresAt=1000
```

**Task:** with cutoff 1000 and rule "done and expired," which jobs are deleted? Why is B kept?

**Hint:** A and D; B is still queued, C has not expired yet.

### Exercise 7 — Testing Batch Atomicity

A batch marks 99 valid jobs and the 100th ID does not exist. The system requires all-or-nothing.

**Task:** describe the validate/plan/commit flow preventing partial deletion. Contrast this with atomicity requirements in a database.

**Hint:** validate everything first; commit inside one owner. Databases require transactions and versioning.

### Exercise 8 — Distinguishing GC Markers

One doc says "mark objects to keep," another says "mark jobs to delete."

**Task:** explain why they don't contradict and propose variable names preventing confusion.

**Hint:** GC reachability marking uses opposite polarity from application removal tombstones.

### Exercise 9 — Tombstones and Memory Retention

A service marks 10,000 closed sessions/s while sweeping only 8,000 sessions/s.

**Task:** estimate backlog after 60 seconds at steady rates before throttling. Explain why GC cannot automatically reclaim sessions still referenced by a `Map`.

**Hint:** backlog grows by ~120,000 sessions; strong references keep objects reachable.

### Exercise 10 — ECS Deferred Commands

Damage System and Lifetime System both schedule destroying the same entity in a frame.

**Task:** design a command buffer, deduplication policy, and apply order. Why is generation needed if slots recycle?

**Hint:** dedup by full handle, verify `isAlive`, define conflict resolution and single event emission.

### Exercise 11 — Keep-Last by ID

Data:

```text
A@1, B@2, A@3, C@4, B@5
```

**Task:** use `Set<ID>` and a flag array to mark from the back, then filter from the front. Give the output and complexity.

**Hint:** `A@3, C@4, B@5`; expected \(O(N)\) time, \(O(N)\) marker bytes plus `Set` memory.

### Exercise 12 — When to Sweep at Frame End?

A game has 50,000 entities; one system reads Position and Health while another tags Dead and destroys entities.

**Task:** compare immediate in-iterator deletion vs. end-of-frame deferred despawn. What risks must be checked?

**Hint:** swap-remove shifts, stale query handles, cross-system conflicts, and event ordering.

### Exercise 13 — Resource-Bounded Streaming

A 200 GB log file cannot fit in RAM. Deletion criteria depend strictly on each individual record.

**Task:** propose a streaming filter pipeline using temp output and safe publication. If you must keep the **last event per ID** scattered across the file, how must the algorithm change?

**Hint:** chunked filter works for independent predicates; keep-last requires two passes, external sort, or a durable index.

### Exercise 14 — Fair Benchmarking

One team times `stableCompact` without counting building the mark `Set`, while another times `reverseSplice` including predicate evaluation.

**Task:** design a fair benchmark, listing identical variables and summed costs.

**Hint:** same dataset, same predicate, same output, include mark/compact/index rebuild costs, and measure GC/peak memory.

### Exercise 15 — Stale Plans and Optimistic Versioning

A reader builds a deletion list at version 12. Before cleanup runs, another writer updates a job and bumps version to 13.

**Task:** should the version-12 plan apply blindly? Give at least two valid strategies.

**Hint:** check expected version and retry/replan; or revalidate each ID and removal criteria inside a transaction.

## 23. Cleanup Strategy Selection Checklist

1. **Are removal criteria clear?** Pure predicate, cutoff, status, reason, permissions, and timestamp?
2. **Must order be preserved?** If yes, avoid swap-remove without order restoration.
3. **What is the deletion ratio \(K/N\)?** Delete a few IDs via index or sweep the whole array?
4. **Do readers hold old snapshots?** If yes, use copies/snapshots or an ownership protocol.
5. **Do marks attach to IDs or indices?** Can indices shift or slots recycle?
6. **Do multiple systems mark concurrently?** Dedup and resolve conflicts before commit.
7. **Do structural changes occur during active queries?** Use deferred commands or contract-safe iterators.
8. **Are there secondary indices?** Rebuild or update via mappings post-compaction.
9. **What if a batch fails mid-way?** Fail-fast, all-or-nothing, or reported partial success?
10. **Is I/O or a transaction involved?** In-RAM mutation does not substitute for durability or DB atomicity.
11. **How long may tombstones linger?** Are there backlog budgets and cleanup deadlines?
12. **Do off-heap resources need cleanup?** Idempotent close/release retries?
13. **Is data larger than RAM?** Streaming, chunked sweeps, or external processing?
14. **Are versions/generations needed?** Stale plans, stale handles, multi-writer races, retries?
15. **Did you measure mark, sweep, and index costs together?** Never benchmark one step in isolation.
16. **Did you test all deletion positions?** Front, middle, end, adjacent, all, none, duplicate IDs?
17. **Are marker semantics named clearly?** Distinguish marked-for-removal from marked-live.
18. **Is added complexity worth maintaining?** Keep the simple option unless measurements prove real benefits.

## 24. Key Takeaways

- **Deleting immediately inside a forward loop** risks skipping items when `splice` shifts indices; reverse loops or holding `i` on removal fix the logic bug without removing shift overhead.
- **Swap-remove** deletes in \(O(1)\) when indices are known and **order does not matter**; mappings and handle lifecycles must stay updated.
- **Mark–then–sweep** separates decisions from structural mutations, supporting whole-batch validation, deferred ECS commands, and consistent multi-index updates.
- **Stable compaction** preserves surviving order in a single \(O(N)\) pass; perform it in-place under exclusive ownership or build fresh snapshots for concurrent readers.
- **Markers must bind to identity and version**; reordered indices or recycled slots can cause sweeps to delete the wrong entity.
- **Tombstones and deferred cleanup** cut structural churn while increasing retained memory, backlogs, and reader filter costs; enforce thresholds and cleanup policies.
- **GC mark-and-sweep and application mark-for-removal use opposite polarities**; avoid confusing "marked live" with "marked for removal."
- **RAM and databases have different boundaries:** publishing a local snapshot is not a SQL transaction or distributed exactly-once guarantee.
- **Performance must be measured per workload:** deletion count, positions, read/write ratio, allocations, GC, peak memory, index rebuilds, and system-wide latency.
- **Correctness comes first:** ordering, idempotency, permissions, snapshots, error semantics, and resource cleanup must be solid before optimizing.

When pruning elements in a batch, ask **"am I allowed to mutate the structure while iterating?"** before picking the shortest snippet. When multiple systems read concurrently, ordering matters, or whole-batch validation must precede commit, **mark-then-sweep** keeps state boundaries clear and provably sound. When deleting a handful of known positions on an exclusively owned structure, **immediate deletion** remains simple and effective. The right choice rests on **access patterns, data contracts, ownership, and measurements**—not algorithm names.
