# Replacing Part of Storage with Primitive Arrays or Columnar Layouts

An active production system usually cannot replace its entire data model just because one array scan is slow. APIs still accept and return legacy records, databases still hold history, and admin features still need full objects, while only a few frequently run paths face CPU, memory, or Garbage Collection (GC) pressure. In this situation, **replacing part of storage with primitive arrays or columnar layouts** is a pragmatic design migration path: improving data locality where needed while preserving the externally observable contract.

Following **Data Oriented Programming (DOP)**, we start from **data shape and actual operations**, then choose suitable storage. An Array of Structures (*AoS*) is convenient for exchanging records; contiguous numeric columns (*Structure of Arrays — SoA*) can be far better for scanning a few fields across millions of records; a hybrid layout can keep strings and metadata outside hot arrays. Nothing requires converting every field, every table, or every layer at once.

This lesson belongs to the **Design Migration** chapter and covers incremental migration: analyzing workloads, preserving data contracts, picking suitable columns, building adapters, maintaining ID indexes, handling nulls and integers, updating/deleting safely, differential testing both paths, measuring conversion costs, and rolling out with rollback capability. Examples model learning progress in TypeScript/JavaScript with a runnable Node.js program, alongside notes connecting to the JVM, ECS, batch processing, and SIMD.

> **Practical rule:** Moving from objects to primitive arrays is an **internal data layout change** and must never silently alter record semantics. A sound migration replaces a hot access path while readers, writers, and APIs continue agreeing on the exact meaning of the data.

## 1. Why Replace Part of Storage Instead of Rewriting Everything?

Suppose a learning platform holds millions of progress records. Different queries read different fields:

| Processing Path | Frequently Used Fields | Characteristics |
|---|---|---|
| Learner detail page | ID, name, description, lesson, status, timestamps | Reads many fields of a few records; objects are convenient. |
| Completion-count dashboard | Status, learner/course IDs | Large scan; optimizable via columns and indexes. |
| Total study seconds aggregation | `secondsSpent`, filter predicate | Needs contiguous loading of a couple numeric columns. |
| Progress synchronization | ID, revision, update time, status | Needs update, ordering, and consistency contracts. |
| Report export | Many fields, strings, schemas, authorization | Representation conversion/serialization may dominate cost. |

If the system is slow only when **summing across many records**, converting the entire API from objects to columns creates excessive risk. Instead:

1. Keep **exchange interfaces** and non-hot business code unchanged.
2. Pick a few **fixed-width**, frequently scanned fields to move into primitive arrays.
3. Keep strings, metadata, or sparse data in auxiliary structures.
4. Build an **adapter** so outside callers still see schema-compliant records.
5. Switch read/write paths only after verifying correctness and end-to-end gains.

The goal is not "SoA is always faster than AoS," but **cutting cost in the right place** within memory, migration time, and maintenance budgets.

## 2. Separate Logical Contracts from In-Memory Byte Layout

A sample progress record:

```ts
type Status = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  id: string;              // Unique, stable key
  learnerId: string;       // Learner
  lessonId: string;        // Lesson
  secondsSpent: number;    // Total seconds studied, non-negative integer
  status: Status;
  updatedAtMs: number | null; // Milliseconds since Unix epoch UTC
}>;
```

This is a **logical model**, not a promise that every row in RAM must be an object. The exact same record can be realized in multiple forms:

```text
AoS (each row is an object):
  [
    { id: A, learnerId: L1, secondsSpent: 120, status: in_progress },
    { id: B, learnerId: L2, secondsSpent: 300, status: completed }
  ]

SoA/hybrid (each field is a column or auxiliary structure):
  slot              0      1
  id                A      B
  secondsSpent     120    300
  statusCode         1      2
  learnerId         L1     L2
```

If the API still returns `ProgressRow` with identical semantics and units, changing internal layout *can* remain an internal change. If `secondsSpent` accidentally flips from seconds to milliseconds, `null` turns into `0`, or IDs in one column drift out of alignment with another, that is a **semantic change**, not a harmless internal optimization.

A migration must preserve at minimum:

- **Identity:** an ID must never change when elements move positions.
- **Value domain:** non-negative integers, width bounds, and out-of-range behavior.
- **Null/missing:** distinguish "no timestamp yet" from timestamp `0`.
- **Status:** internal numeric codes must map accurately to external enums.
- **Ordering:** if the API promises an order, adapters must preserve or re-sort accordingly.
- **Versioning:** readers must never mix columns from two different snapshots.

## 3. Survey the Workload Before Choosing Columns

Not every field deserves primitive arrays. Measure or document critical queries:

| Question | Why You Need to Know |
|---|---|
| Which fields are read repeatedly inside loops? | Identifies *hot columns* likely to benefit from contiguous access. |
| How many records per pass? | Small datasets may not repay adapter overhead. |
| Reading nearly all records or looking up a few IDs? | Column scans and indexed lookups are very different workloads. |
| How many inserts, updates, and deletes per second? | Contiguous arrays pay slot- and capacity-maintenance costs. |
| Are multiple concurrent snapshots required? | Mutable arrays impose ownership and publication rules. |
| Is source data already columnar? | Converting AoS → SoA per request may cost more than compute. |
| Can computations batch or vectorize? | Guides choosing SoA, AoSoA, SIMD, or ECS chunks. |

A testable hypothesis:

> Given a snapshot of one million progress records where total seconds is summed repeatedly, storing `secondsSpent` and `status` codes in primitive arrays will lower scan/allocation cost compared to traversing objects; gains must remain significant after counting column construction, update synchronization, and API response assembly.

This is a **hypothesis**, not a conclusion. If each request scans `ProgressRow[]` freshly decoded from JSON only once, array construction cost can outweigh scan savings. Compare both cases.

## 4. Hybrid Design: Keep Cold Metadata, Move Hot Fields to Columns

To limit migration scope, you can keep:

- `Map<id, metadata>` holding `learnerId` and `lessonId` strings needed by the UI.
- `idBySlot[]` binding a stable ID to each physical slot.
- `slotById` for average O(1) ID → slot lookup.
- `Uint32Array secondsSpent` for total seconds.
- `Uint8Array statusCode` for the three-state enum.
- `Float64Array updatedAtMs` for **safe-integer** milliseconds.
- `Uint8Array hasUpdatedAt` to distinguish missing timestamps from `0`.

```text
                               Logical ID
                                    |
                   +----------------+----------------+
                   |                                 |
              slotById Map                     metadata Map
                   |                        ID -> learner, lesson
             physical slot
                   |
            +------+------+------+---------+
            |idBySlot|seconds|status|timestamp|
            +------+------+------+---------+
              slot 0   120      1     (null)
              slot 1   300      2   1760000000000
                         |
                    hasUpdatedAt[]
                      0     1
```

**Why `Float64Array` for timestamps?** JavaScript `number` represents integers exactly from `-(2^53 - 1)` to `2^53 - 1`. Millisecond timestamps within the safe integer range store accurately in `Float64Array`. If the contract requires the full `u64` range, never cast arbitrary `bigint` to `number`: use `BigUint64Array` or another range-checked representation.

**Why `Uint32Array` for seconds?** It uses **4 bytes/element** payload across `0..4,294,967,295`. Out-of-range values must be rejected or use a wider type; never let `Uint32Array` assignment silently truncate high bits.

## 5. Numeric Type Choices to Decide Upfront

| Internal Type | Bytes/Element | Best For | Risks / Trade-Offs |
|---|---:|---|---|
| `Uint8Array` | 1 | Flags, statuses, byte validity masks | Range `0..255` only; requires status code conventions. |
| `Uint16Array` | 2 | Small codes, medium dictionary indices | Overflows as distinct code count grows. |
| `Uint32Array` | 4 | Counters, medium unsigned numeric IDs | Silently truncates/wraps if unvalidated before write. |
| `Int32Array` | 4 | Signed 32-bit integers | Cannot hold all JS safe integers. |
| `Float32Array` | 4 | Approximate coordinates/measurements | Rounds values beyond 24 bits of precision. |
| `Float64Array` | 8 | 64-bit floats, JS safe integers | Cannot represent arbitrary 64-bit integers exactly. |
| `BigUint64Array` | 8 | Unsigned 64-bit integers | Returns `bigint`; requires JSON and interop handling. |

Never pick a type by smallest payload without checking **semantics**. For example, `Float32Array.of(16_777_217)[0]` is **16,777,216**, so using `float32` for exact IDs or counters loses precision. For timestamps, `0` is the Unix epoch, not "unknown." A separate **validity column** makes the contract explicit.

The 4-byte and 8-byte figures above measure **element payload only**, excluding `TypedArray` wrappers, `ArrayBuffer` headers, ID maps, metadata, spare capacity, and heap/runtime overhead.

## 6. Node.js 20+ Implementation: A Column Store with a Record API

The following ES module runs directly on Node.js 20+ while keeping TypeScript-friendly naming. Inputs and outputs retain **the `ProgressRow` shape**, while internal storage uses primitive arrays paired with metadata.

**Example contract:**

1. `id`, `learnerId`, and `lessonId` are non-blank strings.
2. `secondsSpent` is a safe integer from `0` to `2^32 - 1`.
3. `status` is one of the three published values.
4. `updatedAtMs` is present and either `null` or a non-negative safe integer.
5. `put(row)` inserts or replaces all fields for an ID; `get(id)` returns a **fresh object** without exposing mutable buffers.
6. `delete(id)` may alter **physical positions** of other rows, yet never changes logical IDs.
7. The example runs with **a single synchronous writer**; it does not provide durable transactions or multi-thread safety.

```js
// progress-columns.mjs — Node.js 20+
const STATUS_TO_CODE = Object.freeze({
  not_started: 0,
  in_progress: 1,
  completed: 2
});
const CODE_TO_STATUS = ["not_started", "in_progress", "completed"];
const MAX_U32 = 0xffff_ffff;

function checkRow(row) {
  if (row === null || typeof row !== "object" ||
      typeof row.id !== "string" || !row.id.trim() ||
      typeof row.learnerId !== "string" || !row.learnerId.trim() ||
      typeof row.lessonId !== "string" || !row.lessonId.trim() ||
      !Object.hasOwn(STATUS_TO_CODE, row.status) ||
      !Number.isSafeInteger(row.secondsSpent) ||
      row.secondsSpent < 0 || row.secondsSpent > MAX_U32 ||
      !Object.hasOwn(row, "updatedAtMs") ||
      (row.updatedAtMs !== null &&
       (!Number.isSafeInteger(row.updatedAtMs) ||
        row.updatedAtMs < 0))) {
    throw new TypeError("ProgressRow violates contract");
  }
}

export class ProgressColumnStore {
  #idBySlot = [];                 // idBySlot[slot] -> ID
  #slotById = new Map();          // ID -> slot
  #metadata = new Map();          // ID -> { learnerId, lessonId }
  #seconds = new Uint32Array(4);
  #status = new Uint8Array(4);
  #updatedAt = new Float64Array(4);
  #hasUpdatedAt = new Uint8Array(4);

  get size() { return this.#idBySlot.length; }
  get capacity() { return this.#seconds.length; }

  #ensureCapacity(required) {
    if (required <= this.capacity) return;
    const nextSize = Math.max(required, this.capacity * 2);
    // Allocate all new buffers before swapping references.
    const seconds = new Uint32Array(nextSize);
    const status = new Uint8Array(nextSize);
    const updatedAt = new Float64Array(nextSize);
    const hasUpdatedAt = new Uint8Array(nextSize);
    seconds.set(this.#seconds);
    status.set(this.#status);
    updatedAt.set(this.#updatedAt);
    hasUpdatedAt.set(this.#hasUpdatedAt);
    this.#seconds = seconds;
    this.#status = status;
    this.#updatedAt = updatedAt;
    this.#hasUpdatedAt = hasUpdatedAt;
  }

  put(input) {
    checkRow(input); // Validate before mutating any column.
    let slot = this.#slotById.get(input.id);
    if (slot === undefined) {
      slot = this.size;
      this.#ensureCapacity(slot + 1);
      this.#idBySlot.push(input.id);
      this.#slotById.set(input.id, slot);
    }
    // Metadata holds only strings; never share mutable input objects.
    this.#metadata.set(input.id, Object.freeze({
      learnerId: input.learnerId,
      lessonId: input.lessonId
    }));
    this.#seconds[slot] = input.secondsSpent;
    this.#status[slot] = STATUS_TO_CODE[input.status];
    this.#hasUpdatedAt[slot] = input.updatedAtMs === null ? 0 : 1;
    this.#updatedAt[slot] = input.updatedAtMs ?? 0;
  }

  get(id) {
    const slot = this.#slotById.get(id);
    if (slot === undefined) return undefined;
    const meta = this.#metadata.get(id);
    if (meta === undefined) throw new Error("Inconsistent metadata");
    return {
      id,
      learnerId: meta.learnerId,
      lessonId: meta.lessonId,
      secondsSpent: this.#seconds[slot],
      status: CODE_TO_STATUS[this.#status[slot]],
      updatedAtMs: this.#hasUpdatedAt[slot] === 0
        ? null : this.#updatedAt[slot]
    };
  }

  delete(id) {
    const slot = this.#slotById.get(id);
    if (slot === undefined) return false;
    const lastSlot = this.size - 1;
    if (slot !== lastSlot) {
      // Swap-and-pop: move last row into the freed slot.
      const movedId = this.#idBySlot[lastSlot];
      this.#idBySlot[slot] = movedId;
      this.#seconds[slot] = this.#seconds[lastSlot];
      this.#status[slot] = this.#status[lastSlot];
      this.#updatedAt[slot] = this.#updatedAt[lastSlot];
      this.#hasUpdatedAt[slot] = this.#hasUpdatedAt[lastSlot];
      this.#slotById.set(movedId, slot);
    }
    this.#idBySlot.pop();
    this.#slotById.delete(id);
    this.#metadata.delete(id);
    return true;
  }

  totalSeconds() {
    let total = 0;
    for (let slot = 0; slot < this.size; slot++) {
      total += this.#seconds[slot];
      if (!Number.isSafeInteger(total)) {
        throw new RangeError("Total seconds exceeded safe integer range");
      }
    }
    return total;
  }

  countCompleted() {
    let count = 0;
    for (let slot = 0; slot < this.size; slot++) {
      if (this.#status[slot] === 2) count++;
    }
    return count;
  }

  // Build DTOs; current order is slot order, NOT guaranteed by ID.
  toRows() {
    return this.#idBySlot.map(id => this.get(id));
  }

  verify() {
    if (this.#slotById.size !== this.size ||
        this.#metadata.size !== this.size) {
      throw new Error("ID or metadata count mismatch");
    }
    for (let slot = 0; slot < this.size; slot++) {
      const id = this.#idBySlot[slot];
      if (this.#slotById.get(id) !== slot ||
          !this.#metadata.has(id) ||
          this.#status[slot] > 2 ||
          this.#hasUpdatedAt[slot] > 1) {
        throw new Error("Inconsistent column data at slot " + slot);
      }
    }
  }
}
```

Part of **hot storage** moved into numeric arrays while string metadata and ID lookups remain Maps/arrays. Nothing requires dictionary-encoding every string upfront. In systems with millions of records, you can evaluate dictionary-encoding `learnerId` or `courseId` to `Uint32Array` later, recognizing each dictionary adds its own mapping and update rules.

## 7. Testing Reads, Updates, and Deletes Without Breaking IDs

```js
// progress-columns.test.mjs — Node.js 20+
import test from "node:test";
import assert from "node:assert/strict";
import { ProgressColumnStore } from "./progress-columns.mjs";

const first = Object.freeze({
  id: "P-101", learnerId: "L-01", lessonId: "DOP-01",
  secondsSpent: 120, status: "in_progress", updatedAtMs: null
});
const second = Object.freeze({
  id: "P-102", learnerId: "L-01", lessonId: "DOP-02",
  secondsSpent: 300, status: "completed", updatedAtMs: 0
});
const third = Object.freeze({
  id: "P-103", learnerId: "L-02", lessonId: "DOP-01",
  secondsSpent: 180, status: "completed",
  updatedAtMs: 1760000000000
});

test("reads back exact schema and distinguishes null from epoch 0", () => {
  const store = new ProgressColumnStore();
  store.put(first);
  store.put(second);
  store.put(third);
  assert.deepStrictEqual(store.get("P-101"), first);
  assert.deepStrictEqual(store.get("P-102"), second);
  assert.equal(store.totalSeconds(), 600);
  assert.equal(store.countCompleted(), 2);
  store.verify();
});

test("upsert, middle delete, and updating a relocated ID", () => {
  const store = new ProgressColumnStore();
  for (const row of [first, second, third]) store.put(row);

  // Middle delete: P-103 moves from slot 2 to slot 1.
  assert.equal(store.delete("P-102"), true);
  assert.equal(store.delete("P-102"), false);
  assert.equal(store.get("P-102"), undefined);
  assert.deepStrictEqual(store.get("P-103"), third);

  // Update by logical ID rather than stale physical slot.
  store.put({
    ...third, status: "in_progress", secondsSpent: 200
  });
  assert.equal(store.get("P-103").secondsSpent, 200);
  assert.equal(store.countCompleted(), 0);
  store.verify();
});

test("rejects numbers above u32 and missing fields", () => {
  const store = new ProgressColumnStore();
  assert.throws(() => store.put({
    ...first, secondsSpent: 4_294_967_296
  }));
  assert.throws(() => store.put({
    ...first, status: "finished"
  }));
  assert.throws(() => store.put({
    ...first, updatedAtMs: undefined
  }));
  assert.equal(store.size, 0);
  assert.equal(first.secondsSpent, 120);
});
```

Run from the directory containing both files:

```text
node --test progress-columns.test.mjs
```

The most critical test in columnar array designs is not only numeric values, but **ID alignment after structural changes**. In `delete()`, swap-and-pop moves the last element into the deleted slot and updates `slotById` for the relocated ID. Omit that update and `get(id)` reads the wrong row even though every column holds valid types.

**Example scope:** tests happy paths and standard business validation errors. Do not mistake it for durable transactional storage: mid-operation OOM, crashes, concurrent writers, or publishing buffers across workers require stricter designs. Production systems may need transaction logs, staged snapshots, or persistence layers guaranteeing atomicity.

## 8. Invariants of the Hybrid Store

A column store is valid only while multiple invariants hold simultaneously:

1. `0 <= size <= capacity`, and every numeric column holds at least `size` slots.
2. Every `slot` in `[0, size)` has **exactly one logical ID**.
3. `slotById.get(idBySlot[slot]) === slot`, including after swap-and-pop.
4. `metadata` contains entries for exactly the live IDs, with zero orphans.
5. `status` codes lie in `{0, 1, 2}`; timestamp flags are `0` or `1`.
6. Whenever `hasUpdatedAt=0`, readers return `null` even if the numeric column holds `0`.
7. Once a snapshot is published, readers never observe **metadata and numeric columns from different versions**.

```text
Wrong:
  idBySlot[2] = P-103
  slotById[P-103] = 1
  seconds[2] = 180

Right:
  idBySlot[slot] <-> slotById[id] is a bijection
  all columns at the same slot belong to the same logical record
```

`verify()` suits tests, post-import checks, or debug audits. Because it scans all slots, **do not run an O(n) check after every small update** on a hot path without accounting for its cost. Production code can check local assertions on writes and schedule full sweeps separately.

## 9. Capacity Growth and Deletion Strategies in Contiguous Arrays

`TypedArray`s have fixed length; growing slots allocates larger buffers and copies existing data. Allocating an `n+1` array on every insert drives cumulative copy cost to **O(n²)**. Therefore, the example grows capacity **exponentially**:

```text
size:       1   2   3   4   5 ...  8   9 ...
capacity:   4   4   4   4   8 ...  8  16 ...
```

With doubling, capacity-growth copying amortizes to O(1) per append, though an **individual resize** remains O(n). Throughput and peak memory must account for the moment **both old and new buffers coexist**.

Deleting via **swap-and-pop** moves a fixed number of columns in O(1), yet **does not preserve slot order**. If an API requires ordering by `id` or timestamp, sort on read or maintain a separate ordering index. If slots must stay stable because external systems store physical indices, use **tombstones / free lists** instead of swapping; that leaves holes, requiring compaction and generation checks.

**There is no free lunch:** dense arrays scan faster than sparse structures, yet inserts, deletes, and mappings carry cost. Real access patterns dictate slot management.

## 10. Separate Payload from Overhead: Counting Memory Properly

In the example, each slot holds four primitive columns:

| Column | Type | Payload/Slot |
|---|---|---:|
| `secondsSpent` | `Uint32Array` | 4 bytes |
| `statusCode` | `Uint8Array` | 1 byte |
| `updatedAtMs` | `Float64Array` | 8 bytes |
| `hasUpdatedAt` | `Uint8Array` | 1 byte |
| **Total payload by capacity** | | **14 bytes/slot** |

One million slots allocated exactly to row count need **14,000,000 bytes of payload**, roughly **13.35 MiB**. At capacity 1,048,576, column buffers total `1,048,576 × 14 = 14,680,064 bytes`. That is not total application memory:

- `idBySlot[]` stores references to ID strings.
- `slotById` and `metadata` hold entries, hash buckets, objects, and strings.
- `TypedArray`/`ArrayBuffer` instances carry runtime headers, alignment, and allocator overhead.
- Original AoS records may **still be retained** during comparison windows.
- During capacity growth, **both old and new buffers** coexist.
- GC, heap fragmentation, and caches add their own footprints.

Thus "SoA costs 14 bytes/row" holds only for **the payload of those four columns**. Never conclude process RSS rises by only 14 MiB per million records.

## 11. Which Columns to Optimize, Where to Keep Metadata?

Summing **all** `secondsSpent` or counting **all** `completed` rows touches only numeric columns without dereferencing metadata per row. That hot path directly benefits from locality.

Conversely, "sum seconds for one learner" needs `learnerId`. If every slot calls `metadata.get(id)`, Map lookups and string reads can **outweigh** the benefit of `secondsSpent[]`. Three options:

1. **Keep a Map or per-learner index** when ID-keyed point lookups dominate.
2. **Dictionary-encode `learnerId` into `Uint32Array learnerCode`** if filtering by learner happens frequently in batches; maintain string ↔ code mappings and guard against code overflow.
3. **Partition/chunk data by learner or course** when scanning one group contiguously; inserts, deletes, and group transfers then pay movement costs.

That is why this lesson talks about **replacing part of storage**: migrating just **two numeric columns** is often enough; migrating all metadata can add complexity without speedups.

## 12. Cost Model: Build Once, Scan How Many Times?

Let:

- `C_convert`: cost of converting from AoS to columns.
- `T_A`: time for one scan over AoS.
- `T_S`: time for one scan over SoA.
- `m`: number of times columns are reused before data mutates or needs rebuilding.

Simple model:

```text
AoS cost                  = m × T_A
Convert-then-use SoA cost = C_convert + m × T_S

SoA wins on time if:
    C_convert + m × T_S < m × T_A

When T_A > T_S:
    m > C_convert / (T_A - T_S)
```

**Hypothetical** example, not real measurements: building columns takes 24 ms, AoS scan takes 8 ms/pass, SoA scan takes 3 ms/pass. Then `m > 24 / (8 - 3) = 4.8`, requiring at least **5 passes** for SoA to have lower total time in the model. For a single scan, converting can be counterproductive.

This model omits **column updates, memory, GC, serialization, and caching**, so use it only to frame measurement questions. If storage already delivers SoA data, `C_convert` per request may vanish. If writers must sync two copies on every change, that extra cost shifts to the **write path**.

## 13. Java/JVM: Primitive Arrays vs. Collection Wrappers

In Java, an equivalent migration step moves hot fields from `List<Long>` or `List<Progress>` into `long[]`/`int[]`. That can reduce object references and improve contiguous memory scans while still respecting null and numeric contracts.

```java
import java.util.List;

public final class PrimitiveMigration {
    static long[] toPrimitive(List<Long> source) {
        long[] result = new long[source.size()];
        for (int i = 0; i < source.size(); i++) {
            Long value = source.get(i);
            if (value == null) {
                throw new IllegalArgumentException("null at index " + i);
            }
            result[i] = value; // Unbox and write into new buffer.
        }
        return result;
    }

    static long sum(long[] values) {
        long total = 0L;
        for (long value : values) {
            total = Math.addExact(total, value);
        }
        return total;
    }

    public static void main(String[] args) {
        long[] values = toPrimitive(List.of(100L, 200L, 300L));
        if (sum(values) != 600L) throw new AssertionError();
        System.out.println(sum(values)); // 600
    }
}
```

`List<Long>` holds wrapper references while `long[]` holds contiguous primitives, yet **you cannot claim every autobox always allocates a new object**: wrapper caches and JIT scalar replacement change allocation behavior. Use JFR/allocation profilers and warmed-up benchmarks rather than counting `Long` occurrences.

This example chooses to **reject nulls**. When `null` carries business meaning, pair primitives with a **validity array**, `OptionalLong` at boundaries, or a compatible representation instead of silently mapping null to `0`. Exporting to JSON or a DB still needs adapters; in-memory primitive structures do not automatically serve as wire formats.

## 14. Separate the Compute Core from Storage Adapters

To migrate without rewriting every business function, separate three layers:

```mermaid
flowchart TD
    A[API / DTO ProgressRow] --> B[Validation + Adapter]
    B --> C{Active storage backend}
    C --> D[Legacy AoS store]
    C --> E[New hybrid column store]
    D --> F[Contract-compliant reader/transform]
    E --> F
    F --> G[DTO / Serialization / UI]
```

At the system level, define logical operations:

```ts
interface ProgressRepository {
  get(id: string): Promise<ProgressRow | undefined>;
  put(row: ProgressRow): Promise<void>;
  delete(id: string): Promise<boolean>;
  summarize(): Promise<{
    totalSeconds: number;
    completedCount: number;
  }>;
}
```

`ProgressColumnStore` above is a **synchronous in-memory storage core**, so plugging it into a real async interface requires an adapter coordinating persistence, versioning, and snapshots. Never pretend an in-process Map provides full database transactions.

When designing business-level interfaces, avoid hiding access patterns behind inefficient methods: if the API exposes only `get(id)` while summarization must call `get` a million times, you lose batch processing. Expose dedicated aggregate operations or chunked iterators without forcing consumers to guess internal layout.

## 15. Expand Gradually: Designing a Safe Rollout Roadmap

Migrating from AoS to hybrid columns can proceed in explicit phases:

| Phase | Work | Exit Criteria |
|---|---|---|
| **0. Baseline** | Measure throughput, p95/p99, allocations, GC, memory, and correctness of legacy path. | Representative datasets and clear metrics exist. |
| **1. Adapter** | Build Row ↔ ColumnStore codec/validator without shifting traffic. | Round-trip preserves schemas and numeric domains. |
| **2. Backfill** | Build columns from legacy snapshot; lock checkpoints/versions. | Row counts, checksums, and ID mappings match. |
| **3. Shadow read** | Read both old and new paths to compare results, **serving only legacy**. | Mismatch rate is 0 or contract-explained. |
| **4. Sync changes** | Propagate updates via events/CDC or consistent write protocol. | Zero lost updates; idempotency and watermarks work. |
| **5. Read cutover** | Route a fraction of read traffic to new columns via feature flag. | p95/p99, errors, memory, and parity meet thresholds. |
| **6. Write cutover** | Shift authoritative writes per transaction/rollback plan. | Zero data loss on rollback; replay verified. |
| **7. Contract** | Remove legacy path once safe and zero dependent readers remain. | Backups, historical jobs, offline clients, and retention audited. |

Not every system needs **dual-write** from day one; phase order must fit the architecture. Many systems keep the database as the source of truth and run SoA as a **rebuildable derived cache**, avoiding ownership migration of durable data. That is usually far safer than immediately replacing a database with in-memory buffers.

## 16. Backfill and Concurrent Updates: Avoiding Lost Writes

A classic hazard:

```text
T0: Begin scanning database to build columns.
T1: A progress record updates from 120 -> 180 seconds.
T2: Backfill completes and publishes the 120-second snapshot.

Bug: the new columns miss the update that happened mid-build.
```

You need a **consistency boundary**. Implementations depend on storage:

- Build from a **snapshot at version V**, then apply the change log starting at `V+1` before publishing.
- Briefly pause writers if system and SLA permit, then atomically swap the state root.
- Use **transactional dual-write** when both representations share one transaction domain; across separate systems, build retries, outbox/CDC, and idempotency.
- Attach a **revision or sequence number** to every change so stale events never overwrite newer versions.

Synchronization is safe only when **ordering, duplicates, dropped events, and retries** are all handled. "Writer sent successfully to two stores" does not guarantee consistency under partial failures. For a derived SoA cache, **eventual consistency** with watermarks and refresh rules may be acceptable, provided staleness is documented when users expect read-your-writes.

## 17. Snapshots and Memory Ownership with Multiple Readers

`ProgressColumnStore` manages mutable buffers owned by one instance. In a single synchronous writer on one event loop, no reader interleaves inside `put()`/`delete()`, keeping control simple. Once workers, shared memory, or `await`s appear between updates, define publication rules:

```text
Reader A -> holds Snapshot S0
Writer   -> builds S1 columns in a separate workspace
Writer   -> verifies S1 invariants
Writer   -> atomically publishes S1 root/version
Reader B -> reads S1

Reuse S0 buffers only once zero readers still reference S0.
```

Three strategies:

1. **Single writer + lock or command queue:** updates all columns in one guarded region so readers observe complete states.
2. **Chunk-level copy-on-write:** clone only modified chunks while sharing unmodified chunks if their contents are truly immutable.
3. **Double buffering:** writer fills a separate buffer and swaps roles; retain the old buffer until active readers finish.

**Never publish individual columns via separate pointers** assuming readers will automatically see matching versions. If `secondsSpent` is at `S1` while `statusCode` is at `S0`, reports will mix data from two different instants.

## 18. Equivalence Testing Between Old and New Paths

Design migration should maintain a simple AoS **reference implementation** as an oracle during transition. Also validate the oracle independently against business fixtures so both implementations do not share the same bug.

```js
// Compare outputs independent of slot order.
function normalizeRows(rows) {
  return [...rows].sort((a, b) =>
    a.id < b.id ? -1 : a.id > b.id ? 1 : 0
  );
}

function sameRows(oldRows, columnStore) {
  const oldValue = normalizeRows(oldRows);
  const newValue = normalizeRows(columnStore.toRows());
  return JSON.stringify(oldValue) === JSON.stringify(newValue);
}
```

`sameRows` here is illustrative for objects with primitive properties in a fixed construction order. In real test suites, use deep equality and a **schema-aware comparator** handling optional fields, `null`, `bigint`, decimals, and floats per contract; stringifying JSON is not a general comparator for all types.

Mandatory test categories:

| Category | Scenario | Invariant to Preserve |
|---|---|---|
| **Round-trip** | AoS → columns → DTO | Values, nulls, status, IDs, units. |
| **Boundary values** | `0`, max `u32`, out-of-range numbers, invalid enums | Never silently truncate or alter meaning. |
| **Mutations** | Upsert existing ID, update metadata, delete start/middle/end | Zero missing, duplicate, or misaligned IDs. |
| **Capacity** | Insert past 4, 8, 16 ... slots | All columns and ID maps remain aligned after resize. |
| **Batches** | Multiple commands on same ID, mid-batch failures | Commit/rollback behavior matches contract. |
| **Snapshots** | Writer updates while reader holds older version | Reader never observes torn/hybrid state. |
| **Schemas** | Historical records missing fields or carrying new versions | Adapters handle accurately without inventing defaults. |
| **Differential** | AoS scan vs. column scan on seeded datasets | Identical logical results regardless of slot order. |

If SoA optimizes **floating-point** math, tests need explicit error tolerances. For the integer columns in this lesson, exact comparison over the published domain is right.

## 19. Benchmarks: Comparing the Kernel vs. Full Conversion

A valid measurement must specify **where boundaries sit**. You cannot compare an SoA kernel running over pre-converted data against an entire AoS pipeline (reading, validating, computing, and serializing) and claim the whole application sped up by that ratio.

Recommend at least four measurements:

| Measurement | Includes | Excludes |
|---|---|---|
| **AoS kernel** | Scanning prebuilt `ProgressRow[]` to sum. | Decoding, converting, encoding. |
| **SoA kernel** | Scanning prebuilt numeric buffers. | Column construction cost. |
| **AoS pipeline** | Contract load/validate, aggregate, build DTO/serialize. | SoA-only steps. |
| **SoA pipeline** | Load/validate, build or update columns, aggregate, build DTO/serialize. | Must not silently drop equivalent steps. |

Record time/operation, throughput, p50/p95/p99 where samples suffice, **allocations/operation**, heap/live set, RSS, GC CPU/pauses, update/delete costs, and record counts. Test across sizes, filter selectivities, batch sizes, and key distributions.

In Node.js, `performance.now()` works for illustration; still use warmups, multiple runs, separate processes, and consume outputs. In Java, JMH and JFR cleanly separate microbenchmarks from allocation/GC profiling. **Never draw production performance conclusions from a single run.**

## 20. Business Value of Migration Lives in End-to-End Metrics

Even if column scans are several times faster, API gains depend on the scan's share of total request time. Under **Amdahl's law**:

```text
S_total = 1 / ((1 - f) + f / s)

f = fraction of API time spent in the kernel
s = kernel speedup
```

Hypothetical example: if the kernel takes 10% of a request and speeds up 3x, maximum speedup with everything else unchanged is:

```text
S_total = 1 / (0.90 + 0.10/3)
        ≈ 1.0714x.
```

That is roughly a **6.67% time reduction**, before subtracting new copy, GC, persistence, or sync costs. If workloads target **request p95**, measure request p95 directly; **never sum stage p95s**. For batch jobs, also include batching wait times, queues, retries, I/O, and downstream consumption rates.

A migration may still pay off if it cuts CPU on continuously running jobs despite small API latency changes; conversely, a kernel taking 1% of app time rarely justifies complex adapters and rollback paths.

## 21. When to Use SoA, AoSoA, ECS, or Keep AoS?

| Choice | Reasonable Scenario | Prominent Costs / Risks |
|---|---|---|
| **Keep AoS** | Mostly reading many fields of few records, frequent DTO/API assembly, small sets | Scanning a few numeric fields over huge sets loads unused data. |
| **Hybrid: hot columns + metadata Map** | Only certain aggregations/scans need speedups; want bounded migration | Two representations must stay synced; metadata lookups stay costly per key. |
| **Full SoA** | Analytical pipelines scanning columns repeatedly; inputs arrive columnar or columns are reused | Column build cost, key mappings, schema evolution. |
| **AoSoA / chunked** | Small block processing where cache locality and vector lanes matter | Chunk metadata, tail lanes, entity moves, fragmentation. |
| **ECS archetype** | Systems repeatedly querying fixed component sets across many entities | Structural changes, archetype moves, handles, scheduling. |
| **Out-of-RAM columnar storage** | Analytical queries reading few columns with compression/batch scans | Random updates, compaction/indexes, transactions can be costly. |

**SIMD** can help when loops are independent, data is contiguous, and numeric types fit. Still, `TypedArray` or SoA **does not guarantee** the JIT auto-vectorizes; inspect assembly, compiler diagnostics/profilers, or measure throughput on representative data. For reductions, float summation order can change results, requiring tolerance contracts.

## 22. Common Pitfalls in Partial Migrations

| Pitfall | Consequence | How to Avoid |
|---|---|---|
| "SoA is always fast, so convert every field." | Inflates adapters, copies, overhead, and maintenance. | Convert only profiled hot columns. |
| "`Uint32Array` throws on overflow." | Values silently truncate/wrap on write. | Validate numeric domains before every assignment. |
| "Null and timestamp 0 are the same." | Loses unknown-timestamp semantics. | Use a validity column or proven sentinel contract. |
| "Array slots are stable IDs." | Swap-and-pop returns wrong records after deletes. | Keep logical IDs and ID↔slot maps; test invariants. |
| "Clone an `n+1` array on every append." | Cumulative copy cost hits O(n²). | Grow capacity geometrically; measure peak memory. |
| "Arrays allocate no objects, so zero GC." | Adapters, metadata, buffers, and snapshots still allocate. | Profile the entire pipeline, not just the kernel. |
| "One clean shadow read means cutover is safe." | Misses concurrent updates and edge cases. | Compare by version, replay, and test under load. |
| "Dual-write is always consistent." | Partial failures, retries, out-of-order events. | Transactions/CDC/outbox + idempotency and watermarks. |
| "Old snapshots die immediately upon publish." | Active readers still hold buffers; reuse corrupts reads. | Manage ownership, lifetimes, and synchronization. |
| "Switching `float64` to `float32` only saves RAM." | Alters numeric values and business results. | Evaluate domain/precision and test before changing. |
| "Unchanged wire schema means data cannot corrupt." | Columns can misalign IDs or corrupt nulls. | Adapter tests, differential tests, checksums. |
| "Winning microbenchmarks means migration succeeded." | Column build and API costs still dominate. | Measure conversion, writes, GC, and end-to-end. |

## 23. Decision and Implementation Checklist

1. **Where is it actually slow?** Do you have CPU profiles, allocation traces, and representative API/job stats?
2. **What is the current contract?** IDs, enums, nulls, units, bit widths, and output ordering?
3. **Which hot fields merit moving?** Does telemetry show repeated scans of those columns?
4. **Which primitive arrays fit?** Are value ranges, overflow, signs, and precision verified?
5. **Where does cold metadata live?** Are ID indexes or dictionaries present to avoid scanning Maps every pass?
6. **Can slots move?** Are swap-and-pop, growth, compaction, and generations managed?
7. **Who owns memory?** Who can mutate buffers; how long do readers retain snapshots?
8. **How do writes stay synced?** Are transactions, versions, CDC, replays, and idempotency defined?
9. **Is there a clean adapter?** Do existing APIs still read/write valid `ProgressRow`s?
10. **Do shadow/differential tests pass?** Covering bounds, nulls, resizes, updates, deletes, and rollbacks?
11. **Are benchmarks scoped accurately?** Separating kernel, conversion, serialization, GC, and full operations?
12. **Are rollout guardrails defined?** Data errors, p95/p99, memory, throughput, and consistency?
13. **Is rollback viable?** Are authoritative data sources, checkpoints, and legacy retention preserved?
14. **When can legacy paths be removed?** Have consumers, historical jobs, and retained data all been inventoried?

## 24. Practice Exercises

A learning platform holds **5 million progress records**. The API currently uses `ProgressRow[]`; dashboards repeatedly sum seconds and count completed lessons. Detail requests still need `learnerId` and `lessonId` strings, plus occasional unknown timestamps (`null`).

1. **Design migration scope:** propose two hot fields to move into primitive arrays, two fields to keep in metadata, and justify based on workload.
2. **Calculate payload:** for four columns `Uint32`, `Uint8`, `Float64`, and `Uint8`, compute payload by slot count for 5 million records. Why is that number not full process RSS?
3. **Type validation:** when `secondsSpent` exceeds `2^32 - 1`, what happens if assigned directly to `Uint32Array`? Where must validation sit?
4. **Null semantics:** design how `updatedAtMs = null` is distinguished from `updatedAtMs = 0`. Write round-trip tests for both values.
5. **ID mapping:** given three rows A/B/C at slots 0/1/2, after deleting B via swap-and-pop, which entries in `slotById` must update?
6. **Operational phases:** describe baseline → adapter → backfill → shadow read → cutover; how should versions/checkpoints handle updates occurring mid-backfill?
7. **Comparing old/new read paths:** design a slot-order-independent differential test covering metadata edits, middle deletes, and capacity resizes.
8. **Ownership:** while reader A holds an older snapshot, the writer wants to reuse its buffers. Propose a safe design using double buffering or copy-on-write.
9. **Amortizing conversion:** if building SoA takes 24 ms, an AoS scan takes 8 ms, and an SoA scan takes 3 ms, how many scans over the same data are needed to win in the ideal model?
10. **Java:** a service has `List<Long>` while a kernel needs `long[]`. Design a `null`-handling adapter and measure boxing/unboxing + conversion cost versus primitive scans.
11. **ECS/SIMD:** if adding chunked `Position` and `Velocity` across many entities, how do you test correctness on tail lanes and archetype transitions?
12. **Practical decision:** build a scorecard with query p95, update p95, throughput, allocated bytes, peak memory, and rollback safety; state under what conditions a team should **not** ship SoA even when the kernel is faster.

**Key takeaway:** **Replacing part of storage with primitive arrays or columnar layouts is a migration of contracts and data lifecycles, not merely changing array types.** Start from the workload, move hot fields with well-defined domains, keep logical IDs separate from physical slots, preserve nulls/enums/exact arithmetic, and keep old and new views version-aligned. DOP lets you keep clean APIs while optimizing hot columns, batching, ECS, or SIMD underneath; final value must be proven via equivalence tests, whole-pipeline measurements, and safe rollback capability.
