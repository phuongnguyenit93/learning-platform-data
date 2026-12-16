# Exposing Internal Layout Makes APIs Hard to Evolve

A system might start with a very readable `ProgressRow[]`, then move several fields into `Uint32Array` or a **Structure of Arrays (SoA)** layout to scan faster. If external callers know only about **logical records**, this internal change can be tested, migrated, and shipped without touching any client. However, if the API directly returns `secondsSpent[]`, `statusCode[]`, `slot` positions, or `chunk` offsets/indices, internal optimization details become **part of the contract clients depend on**.

Consequences often surface later: introducing **swap-and-pop** for fast deletes, column compression, data repartitioning, nullable fields, ID-type changes, ECS archetypes, or new batch sizes causes clients to read the wrong records, retain invalidated views, or require lockstep upgrades. **The API runs fast in v1 yet becomes progressively harder to evolve.**

In **Data Oriented Programming (DOP)**, data and contracts are modeled explicitly, unnecessary mutable state is constrained, and processing is separated from data storage models. Those principles **do not mean hiding every byte**: binary APIs, zero-copy transfers, and columnar data can be completely sound when explicitly designed as **public versioned contracts with clear ownership and compatibility rules**. The common pitfall is **accidentally turning an in-process optimization layout into an external stable interface**.

> **Rule:** **Expose what the data means and which operations are guaranteed; expose physical layout only when that layout is deliberately designed and governed as a contract.** Changing AoS, SoA, AoSoA, ECS, SIMD, or storage mechanisms must not automatically become a breaking API change.

## 1. Distinguish Logical Data, Physical Layout, and API Contracts

Three concepts are often lumped together as "data structures," yet serve distinct roles:

| Layer | Purpose | Example | Who Should Depend on It? |
|---|---|---|---|
| **Logical model** | Expresses entities and business rules | Progress has ID, lesson, status, seconds spent | Business logic, data contracts. |
| **Internal layout** | Organizes bytes/objects, memory, and indexes for speed | AoS, SoA, ECS chunks, `Uint32Array`, `Map<ID,slot>` | Storage layer and kernels authorized to touch that layout. |
| **API contract** | Promises values, operations, errors, versions, observation semantics | `getProgress(id)` returns DTO with `id` and `secondsSpent` | Clients, consumers, independent modules. |

Logical data example:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressDTO = Readonly<{
  id: string;
  learnerId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;          // Seconds, non-negative integer
  lastActivityEpochMs: number | null;
  revision: number;              // Record state version
}>;
```

The same `ProgressDTO` can be read from a row-oriented SQL table, JSON object, SoA store, or ECS snapshot. **Field names, units, null semantics, access rights, and revisions** form the logical contract; whether `status` sits in RAM as a string enum or a `Uint8Array` is purely an internal detail.

**Do not equate "hiding layout" with "hiding business rules."** Clients still must know whether `secondsSpent` is seconds or milliseconds, when `revision` increments, whether IDs are stable, and which errors return when records are missing.

## 2. What Does an API Accidentally Exposing Internal Layout Look Like?

Suppose an author wants callers to read SoA cheaply:

```ts
// FRAGILE COUPLING EXAMPLE — not recommended as a public API.
interface LeakyProgressStore {
  ids: string[];
  learnerIds: string[];
  statusCodes: Uint8Array;
  seconds: Uint32Array;
  activeCount: number;

  getSlotById(id: string): number;
  updateSecondsAtSlot(slot: number, newValue: number): void;
}
```

A client might write:

```ts
const slot = store.getSlotById("P-101");
const secondsSpent = store.seconds[slot];
const completed = store.statusCodes[slot] === 2;
store.updateSecondsAtSlot(slot, secondsSpent + 30);
```

This caller implicitly relies on **many fragile assumptions**: slots never shift, IDs and columns share identical ordering, status code 2 always means completed, `seconds` fits unsigned 32-bit integers, no validity column exists, clients may mutate one column alone, and buffers remain live while reading.

Later, changing just one assumption breaks clients even though "add 30 study seconds" never changed meaning.

| Internal Change | What Happens to Coupled Clients? |
|---|---|
| Delete a row via **swap-and-pop** | Old slot can now point to a different learner. |
| Switch `statusCode` to a bitmap or new codes | `statusCodes[slot] === 2` quietly turns wrong. |
| Switch `Uint32Array` to `Float64Array` or 64-bit ints | Access shape, value range, and serialization change. |
| Sort/regroup by `learnerId` | Row order shifts; external physical indices lose meaning. |
| Split into AoSoA chunks or ECS archetypes | There may no longer be a single "global slot." |
| Add inactive records / tombstones | `length`, `capacity`, and live row counts diverge. |
| Use immutable snapshots and swap roots | Views/pointers retained from old snapshots go stale or break. |

**Code can keep running** while reading corrupted data—far worse than a compile error. If clients infer permissions or learner identity from array positions, consequences extend into **security and privacy**.

## 3. What Constitutes Layout Leakage?

Leakage is not only exposing `x[]`. Any storage or execution detail that clients treat as a promise is design leakage:

1. **Physical location:** slots, offsets, pointers, chunk indices, page positions, array order.
2. **Internal encoding:** integer enums, bit masks, sentinels, numeric bit widths, compression.
3. **Data lifetimes:** "this view stays valid across updates," "this buffer never relocates."
4. **Update mechanics:** clients writing single columns directly, bypassing validation and transactions.
5. **Storage algorithms:** "IDs stay contiguous," "deletes preserve order," "entities never change chunks."
6. **Internal performance assumptions:** "reads are `O(1)` by slot," "reads never allocate."
7. **Implicit ordering:** physical storage order mistaken for business or chronological order.

Leakage is not limited to types. Method names like `getInternalIndex()`, parameters like `rowOffset`, or a JSON field `slot` all invite client coupling.

Within **a tightly owned group of internal kernels/modules**, sharing layout deliberately to avoid overhead can make sense. Trouble starts when that boundary **goes undefined**: an optimization layer built for a few systems gradually gets called directly by independent modules, plugins, or external clients.

## 4. Stable APIs Describe Operations and Data, Not Placement

A logical port for learning progress can look like:

```ts
interface ProgressReader {
  get(id: string): ProgressDTO | undefined;
  listByLearner(learnerId: string): readonly ProgressDTO[];
}

interface ProgressWriter {
  upsert(row: ProgressDTO): void;
  delete(id: string): boolean;
}

type ProgressRepository = ProgressReader & ProgressWriter;
```

This API states clear commitments:

- **Lookup by logical ID** instead of physical slot.
- **Return schema-bound values** instead of internal buffer views.
- **Explicit error handling:** e.g., `undefined` means not found; invalid inputs are rejected.
- **Listing by learner** is a logical query requiring no knowledge of indices or chunks.
- **Controlled writes** preventing callers from mutating one column and forgetting related indexes or columns.

One implementation can use `Map<string, ProgressDTO>`; another can use `Uint32Array`, `Uint8Array`, and `Map<string, number>`. When swapping layouts, **callers change zero lines** if both conform to the contract.

**Be careful with the API above itself:** `upsert(row)` fits a simple state-storage demo. In a multi-user service, HTTP clients must never dictate `revision`, `learnerId`, or sensitive statuses freely. Authentication and business layers must govern who updates what, with proper version control and transactions. **Hiding layout does not replace authorization.**

## 5. Value Contracts Mean More Than Declaring `Readonly`

Another mistake is thinking `Readonly<T>` automatically stops mutations:

```ts
type ExposedSnapshot = Readonly<{
  ids: string[];
  seconds: Uint32Array;
}>;

// Readonly does not forbid mutating inner array elements:
function change(snapshot: ExposedSnapshot): void {
  snapshot.seconds[0] = 999;
}
```

TypeScript's `Readonly` primarily restricts property reassignment at **compile time**. It does not freeze buffers at runtime, copy data, or stop aliasing. In JS, `Object.freeze` on an outer object is shallow; it does not freeze nested objects or arrays. Freezing typed-array views with elements also has strict JavaScript limitations, so **never rely on freeze as a buffer-ownership mechanism**.

An API returning `ProgressDTO` with primitives and strings builds **value snapshots** more simply. For nested objects, enforce copying, immutable structures, copy-on-write, or explicit ownership rules.

**Rules to publish explicitly:** may recipients mutate the result, does it survive updates, is ordering guaranteed, and does it represent **a single consistent point in time**?

## 6. Why Physical Slots Must Never Serve as Identity

In dense SoA/ECS stores, deletes commonly use **swap-and-pop**:

```text
Before deleting P-102:

  slot:        0       1       2
  id:        P-101   P-102   P-103
  seconds:    120     300     180

Delete P-102:
  Move P-103 from slot 2 to slot 1, decrement size.

  slot:        0       1
  id:        P-101   P-103
  seconds:    120     180

=> slot 1 is NO LONGER P-102.
```

If a client saved `slot=1` for its next update, it writes straight into **P-103**. Meanwhile, logical ID `"P-102"` is clearly deleted, and `"P-103"` still resolves via the current map:

```text
get("P-103")
    |
    v
slotById["P-103"] = 1
    |
    v
Read columns at slot 1 -> ProgressDTO with id="P-103"
```

Systems can use **generational handles** like `(index, generation)` to catch slot reuse. When handles cross external contracts, specify generation rules, permissions, and lifetimes—never assume `index+generation` survives restarts, compaction, migrations, or sharding.

In business APIs, IDs should carry **scope-appropriate stability**—surviving memory reorganization unchanged. Never confuse **record `revision`**, **schema version**, and **slot `generation`**.

## 7. Returning Buffers Directly: Zero-Copy Can Freeze API Evolution

Returning a `Uint32Array` or `subarray` directly looks like a free copy optimization:

```js
const source = Uint32Array.from([120, 300, 180]);
const view = source.subarray(0, 2);
const copy = source.slice(0, 2);

source[0] = 999;
console.log(view[0]); // 999: view shares backing memory.
console.log(copy[0]); // 120: independent copy.
```

If a client receives `view` and a writer mutates `source`, the client observes **new values desynchronized** from other columns. If `source` reallocates or a pool reuses the buffer, `view` points to **stale versions** or repurposed memory. `subarray` builds a view over the existing payload, **not an immutable snapshot**.

Intentional options:

| Policy | API Contract | Tradeoff |
|---|---|---|
| **Return DTO or copy** | Recipient gets an independent point-in-time value | Copy/materialization and allocation cost. |
| **Time-bounded borrowed read-only view** | View valid only inside callback/lease, never past commit | Must enforce or verify lifetimes. |
| **Immutable snapshot** | Reader holds a version root/buffer writers never mutate | Multi-version RAM, ref-counting/epochs, or reclamation. |
| **Owned transferable buffer** | Ownership moves from producer to consumer | Sender loses prior access; requires transfer protocol. |
| **Public binary format** | Byte layout is an explicit versioned wire contract | Must maintain byte/endianness/schema compatibility; no longer internal. |

**Zero-copy never means zero-contract.** It trades copy overhead for stricter rules on ownership, versioning, lifetimes, alignment, and compatibility. Match policy to boundary: two systems inside one tick differ vastly from a public HTTP API serving external clients.

## 8. Example of a Stable External Contract

An API JSON DTO can declare:

```json
{
  "id": "P-101",
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "status": "in_progress",
  "secondsSpent": 120,
  "lastActivityEpochMs": null,
  "revision": 3
}
```

The contract specifies:

- `id` is stable within system scope—never a slot/index.
- `status` is a **semantic enum**, not storage column code `0/1/2`.
- `secondsSpent` is measured in **seconds**, a non-negative integer bounded by application rules.
- `lastActivityEpochMs` is **UTC milliseconds since Unix epoch**; `null` means unknown, **distinct from `0`**.
- `revision` versions the record's state for optimistic concurrency if supported.
- API defines policies for **missing fields, nulls, unknown enums**, and schema versions.

DTOs insulate clients from knowing whether data lives in a `Map`, SQL row, buffer, SoA cache, or ECS snapshot. **Data contracts still need proper schemas and versions** whenever clients outlive upgrades.

## 9. An Adapter Layer at the Boundary Instead of Leaking Layout

Adapters **translate internal representations into DTOs**:

```mermaid
flowchart LR
    A[Client / API] --> B[DTO + validation]
    B --> C[Port ProgressRepository]
    C --> D[AoS Adapter]
    C --> E[SoA / ColumnStore Adapter]
    C --> F[SQL / Cache Adapter]
    D --> G[Dedicated kernel / storage]
    E --> G
    F --> G
```

When experimenting with optimizations:

1. Keep **DTO schemas and port behavior** fixed.
2. Swap the adapter or underlying storage.
3. Run shared **contract tests** across every adapter.
4. Measure **adapter cost** too so expensive copies do not hide.
5. Roll out to a slice of traffic, verify equivalence, and keep rollback ready.

You do not always have to materialize an **object DTO per row** if consumers aggregate across millions of records. Adapters can expose **logical batch queries** or projections without leaking slots and buffer types—explored in the sections below.

## 10. Node.js 20+ Example: Two Storage Layouts, One Value API

Let's implement two **layout-independent** repositories:

- `RowStore` stores objects in `Map<ID, ProgressDTO>`.
- `ColumnStore` stores `Uint32Array`, `Uint8Array`, and `Float64Array` columns with an `ID → slot` map and metadata map.

Both expose **`upsert(row)`, `get(id)`, `listByLearner(id)`, `delete(id)`**. Callers never see status codes, row positions, capacity, or byte buffers. This teaching sample **runs synchronously in one process**; it does not replace DB transactions, authorization, or real optimistic concurrency.

### 10.1. Shared DTO Validation and Normalization

Create `progress-repository.mjs`, starting with:

```js
// progress-repository.mjs — Node.js 20+
const STATUSES = ["not_started", "in_progress", "completed"];
const MAX_U32 = 0xffff_ffff;

function validId(value) {
  return typeof value === "string" && value.trim().length > 0;
}

function normalize(row) {
  if (row === null || typeof row !== "object" || Array.isArray(row) ||
      !validId(row.id) || !validId(row.learnerId) ||
      !validId(row.lessonId) || !STATUSES.includes(row.status) ||
      !Number.isSafeInteger(row.secondsSpent) ||
      row.secondsSpent < 0 || row.secondsSpent > MAX_U32 ||
      !Object.hasOwn(row, "lastActivityEpochMs") ||
      (row.lastActivityEpochMs !== null &&
        (!Number.isSafeInteger(row.lastActivityEpochMs) ||
         row.lastActivityEpochMs < 0)) ||
      !Number.isSafeInteger(row.revision) ||
      row.revision < 1 || row.revision > MAX_U32) {
    throw new TypeError("Invalid ProgressDTO");
  }

  // Selective copy per contract; never pass internal fields outward.
  return Object.freeze({
    id: row.id,
    learnerId: row.learnerId,
    lessonId: row.lessonId,
    status: row.status,
    secondsSpent: row.secondsSpent,
    lastActivityEpochMs: row.lastActivityEpochMs,
    revision: row.revision
  });
}

function compareId(a, b) {
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

export class RowStore {
  #rows = new Map();

  get size() { return this.#rows.size; }

  upsert(input) {
    const row = normalize(input);
    this.#rows.set(row.id, row);
  }

  get(id) {
    const row = this.#rows.get(id);
    return row === undefined ? undefined : normalize(row);
  }

  listByLearner(learnerId) {
    const result = [];
    for (const row of this.#rows.values()) {
      if (row.learnerId === learnerId) result.push(normalize(row));
    }
    return result.sort(compareId);
  }

  delete(id) { return this.#rows.delete(id); }
}
```

`normalize` **validates numeric bounds before storing** and copies only defined DTO fields. This example intentionally bounds seconds/revisions to `u32` so both adapters share the same value domain. If a real system needs seconds exceeding `2^32−1` or larger revisions, change **the contract and codecs**, never letting `Uint32Array` silently truncate.

`RowStore.get()` returns a fresh copy with primitive fields, and `Object.freeze` guards the outer layer against casual runtime edits. Nested data needs deeper copy/ownership rules. Sorting by ID in `listByLearner` is an **explicit public commitment**, never relying on physical layout or `Map` insertion order.

### 10.2. `ColumnStore` With Encapsulated Columns and Stable IDs

Append to `progress-repository.mjs`:

```js
export class ColumnStore {
  #idBySlot = [];
  #slotById = new Map();
  #metadata = new Map(); // ID -> {learnerId, lessonId}

  #seconds = new Uint32Array(2);
  #status = new Uint8Array(2);
  #epoch = new Float64Array(2);
  #hasEpoch = new Uint8Array(2);
  #revision = new Uint32Array(2);

  get size() { return this.#idBySlot.length; }

  #grow(required) {
    if (required <= this.#seconds.length) return;
    const capacity = Math.max(required, this.#seconds.length * 2);

    const seconds = new Uint32Array(capacity);
    const status = new Uint8Array(capacity);
    const epoch = new Float64Array(capacity);
    const hasEpoch = new Uint8Array(capacity);
    const revision = new Uint32Array(capacity);

    seconds.set(this.#seconds);
    status.set(this.#status);
    epoch.set(this.#epoch);
    hasEpoch.set(this.#hasEpoch);
    revision.set(this.#revision);

    this.#seconds = seconds;
    this.#status = status;
    this.#epoch = epoch;
    this.#hasEpoch = hasEpoch;
    this.#revision = revision;
  }

  upsert(input) {
    const row = normalize(input); // Validate before mutating columns.
    let slot = this.#slotById.get(row.id);
    if (slot === undefined) {
      slot = this.size;
      this.#grow(slot + 1);
      this.#idBySlot.push(row.id);
      this.#slotById.set(row.id, slot);
    }

    this.#metadata.set(row.id, Object.freeze({
      learnerId: row.learnerId,
      lessonId: row.lessonId
    }));
    this.#status[slot] = STATUSES.indexOf(row.status);
    this.#seconds[slot] = row.secondsSpent;
    this.#hasEpoch[slot] = row.lastActivityEpochMs === null ? 0 : 1;
    this.#epoch[slot] = row.lastActivityEpochMs ?? 0;
    this.#revision[slot] = row.revision;
  }

  #toDto(slot) {
    const id = this.#idBySlot[slot];
    const metadata = this.#metadata.get(id);
    if (metadata === undefined) {
      throw new Error("ColumnStore: missing metadata");
    }
    return normalize({
      id,
      learnerId: metadata.learnerId,
      lessonId: metadata.lessonId,
      status: STATUSES[this.#status[slot]],
      secondsSpent: this.#seconds[slot],
      lastActivityEpochMs: this.#hasEpoch[slot] === 0
        ? null : this.#epoch[slot],
      revision: this.#revision[slot]
    });
  }

  get(id) {
    const slot = this.#slotById.get(id);
    return slot === undefined ? undefined : this.#toDto(slot);
  }

  listByLearner(learnerId) {
    const rows = [];
    for (let slot = 0; slot < this.size; slot++) {
      const id = this.#idBySlot[slot];
      if (this.#metadata.get(id)?.learnerId === learnerId) {
        rows.push(this.#toDto(slot));
      }
    }
    return rows.sort(compareId);
  }

  delete(id) {
    const slot = this.#slotById.get(id);
    if (slot === undefined) return false;

    const last = this.size - 1;
    if (slot !== last) {
      const movedId = this.#idBySlot[last];
      this.#idBySlot[slot] = movedId;
      this.#seconds[slot] = this.#seconds[last];
      this.#status[slot] = this.#status[last];
      this.#epoch[slot] = this.#epoch[last];
      this.#hasEpoch[slot] = this.#hasEpoch[last];
      this.#revision[slot] = this.#revision[last];
      this.#slotById.set(movedId, slot);
    }

    this.#idBySlot.pop();
    this.#slotById.delete(id);
    this.#metadata.delete(id);
    return true;
  }

  verify() {
    if (this.#slotById.size !== this.size ||
        this.#metadata.size !== this.size) {
      throw new Error("Mismatched ID and metadata counts");
    }
    for (let slot = 0; slot < this.size; slot++) {
      const id = this.#idBySlot[slot];
      if (this.#slotById.get(id) !== slot ||
          !this.#metadata.has(id) ||
          this.#status[slot] >= STATUSES.length ||
          this.#hasEpoch[slot] > 1) {
        throw new Error("Broken invariant at slot " + slot);
      }
    }
  }
}
```

**Most importantly:** `ColumnStore`'s public API **exposes no** `getSlotById()`, `getStatusBuffer()`, `getCapacity()`, or offset-based column setters. It can double capacity, use swap-and-pop, pack statuses, or split into chunks later without breaking any client.

`verify()` checks internal invariants in tests; it is not a business API for clients. Checking everything after **every** mutation costs `O(n)`, so real systems pick appropriate checkpoints and local assertions.

**Example limits:** `upsert` treats the full input as an already-authorized snapshot without checking `expectedRevision`. It runs synchronously without `await` between writes and does not handle out-of-memory errors, crashes, or concurrent writers. In production, wrap it in proper concurrency/transaction protocols and revision checks.

## 11. Contract Tests: Changing Layout Preserves Behavior

Rather than writing tests coupled to `ColumnStore` slots, write **one test suite run against both implementations**. Create `progress-repository.test.mjs`:

```js
// progress-repository.test.mjs — Node.js 20+
import test from "node:test";
import assert from "node:assert/strict";
import { RowStore, ColumnStore } from "./progress-repository.mjs";

const a = {
  id: "P-101", learnerId: "L-01", lessonId: "DOP-01",
  status: "in_progress", secondsSpent: 120,
  lastActivityEpochMs: null, revision: 1
};
const b = {
  id: "P-102", learnerId: "L-01", lessonId: "DOP-02",
  status: "completed", secondsSpent: 300,
  lastActivityEpochMs: 0, revision: 2
};
const c = {
  id: "P-103", learnerId: "L-02", lessonId: "DOP-03",
  status: "not_started", secondsSpent: 0,
  lastActivityEpochMs: 1760000000000, revision: 1
};

for (const Store of [RowStore, ColumnStore]) {
  test(Store.name + ": round-trip preserves DTO", () => {
    const store = new Store();
    for (const row of [a, b, c]) store.upsert(row);

    assert.equal(store.size, 3);
    assert.deepStrictEqual(store.get("P-101"), a);
    assert.deepStrictEqual(store.get("P-102"), b);
    assert.equal(store.get("P-999"), undefined);
    assert.deepStrictEqual(
      store.listByLearner("L-01").map(row => row.id),
      ["P-101", "P-102"]
    );

    // Every get returns an independent DTO, not a column pointer.
    const first = store.get("P-101");
    const second = store.get("P-101");
    assert.notStrictEqual(first, second);
    assert.equal(Object.isFrozen(first), true);
    assert.equal(store.get("P-101").lastActivityEpochMs, null);
    assert.equal(store.get("P-102").lastActivityEpochMs, 0);
    if (store instanceof ColumnStore) store.verify();
  });

  test(Store.name + ": middle delete preserves live row identity", () => {
    const store = new Store();
    for (const row of [a, b, c]) store.upsert(row);

    assert.equal(store.delete("P-102"), true);
    assert.equal(store.delete("P-102"), false);
    assert.deepStrictEqual(store.get("P-103"), c);
    assert.equal(store.get("P-102"), undefined);

    store.upsert({ ...c, secondsSpent: 60, revision: 2 });
    assert.equal(store.get("P-103").secondsSpent, 60);
    assert.deepStrictEqual(
      store.listByLearner("L-02").map(row => row.id), ["P-103"]
    );
    if (store instanceof ColumnStore) store.verify();
  });

  test(Store.name + ": rejects invalid input before writing", () => {
    const store = new Store();
    store.upsert(a);
    assert.throws(() => store.upsert({
      ...a, secondsSpent: 4_294_967_296
    }));
    assert.throws(() => store.upsert({
      ...a, status: "finished"
    }));
    assert.throws(() => store.upsert({
      ...a, lastActivityEpochMs: undefined
    }));
    assert.deepStrictEqual(store.get("P-101"), a);
    if (store instanceof ColumnStore) store.verify();
  });
}
```

Run in the folder containing both files:

```text
node --test progress-repository.test.mjs
```

This is **contract testing**: identical inputs, observable behavior, and returned values; tests neither know nor care which version uses objects and which uses buffers. A key check is deleting **P-102** and reading **P-103**: any broken slot mapping after swap-and-pop fails immediately.

In production, add **property-based / differential tests** over long operation sequences (insert, update, delete, metadata edits, resizes, snapshots), large value ranges, and **avoid using the tested implementation itself as the sole oracle**. Independent golden fixtures catch shared bugs across adapters.

## 12. Hide Slots Without Giving Up Fast Batch Processing

A valid objection to DTOs is: **allocating objects for millions of rows just to aggregate them is expensive**. The fix does not require dumping internal buffers publicly. Expand **the task contract** to match real operations:

```ts
type ProgressSummary = Readonly<{
  matched: number;
  completed: number;
  totalSeconds: number;
}>;

interface ProgressAnalytics {
  summarizeByLearner(learnerId: string): ProgressSummary;
  listByLearner(
    learnerId: string,
    options?: Readonly<{ limit?: number; cursor?: string }>
  ): readonly ProgressDTO[];
}
```

Here:

- `summarizeByLearner` lets the adapter scan SoA/columns **internally** without allocating intermediate DTOs.
- `listByLearner` is a business-level operation; another implementation can back it with an index or scan.
- APIs can expose **projections** like `getProgressOverview(id)` with documented schemas instead of returning all fields and forcing clients to filter.
- Some consumers can use **logical-record iterators/streams** to cap peak memory.

Clean APIs **do not have to be slow**. They separate **how data is stored** from **what work is requested**, letting each adapter optimize its execution path.

**Do not promise `O(1)` for every method.** `ColumnStore.listByLearner` in the demo scans metadata by slot, making it `O(n)` in live records; lookup-heavy workloads need secondary indexes or dictionary encoding, with write-path maintenance costs measured.

## 13. Projections and Batches Must Be Versioned Logical Contracts

In multi-consumer systems, not everyone needs every field. Instead of leaking internal columns to dodge object allocation, publish a **projection**:

```json
{
  "schemaVersion": 1,
  "learnerId": "L-01",
  "summary": {
    "completedLessons": 12,
    "totalSeconds": 3600
  }
}
```

It states **meaning**, hiding whether the server computed it via `Array.reduce`, SoA, SIMD, or SQL `GROUP BY`. For large volumes, you can return **batches of DTOs or explicitly schema-bound public columns** if designed intentionally from day one.

If exposing a columnar wire format, document:

| Aspect | Contract Questions |
|---|---|
| **Schema/version** | How do consumers identify column versions and field IDs? |
| **Encoding** | Numeric types, endianness, lengths, and null bitmaps? |
| **Identity** | Which ID does each row belong to? Are duplicate IDs allowed? |
| **Ordering** | Is row order meaningful or purely intra-batch? |
| **Snapshots** | Do all columns come from the exact same point in time? |
| **Buffer lifetimes** | Who owns buffers, and when may they be mutated or retained? |
| **Compatibility** | How do older readers handle new columns or new enum values? |

**Arrow, Parquet, Protobuf, and similar columnar/binary protocols** specify parts of these, yet naming a format does not automatically solve schema evolution or zero-copy lifetimes. Cross-system reading/writing still requires verifying exact data contracts and resource lifetimes.

## 14. Never Turn Capacity, Index, or Accidental Order into API

An SoA store often keeps `capacity >= size` to avoid reallocating on every insert. If clients inspect `seconds.length` directly, they count **unused slots** whose zeros look like valid progress.

Likewise, `Map` iteration matching insertion order or SQL rows happening to return in primary-key order does not mean the API **promises business ordering**. Migrating to B-trees, sharding, or swap-and-pop changes that order.

Instead of returning `capacity` or `internalIndex`, publish meaningful contract fields:

- `totalCount`: live logical record count;
- `hasMore` and `nextCursor`: pagination state;
- `sort` and `sortDirection`: requested/guaranteed order;
- `revision` or `snapshotId`: data version for consistency;
- `limit`: maximum returned results under a clear contract.

**A cursor must never be a Base64-encoded array slot.** Encoding a physical offset breaks whenever compaction shifts offsets, rows insert ahead of the page, or partitions split. Stable cursors tie to **logical sort keys, query scopes, and appropriate snapshots/versions**, or explicitly declare cursor expiration semantics.

## 15. Never Leak Internals Through Errors, Logs, or Debug Endpoints

Even with DTO APIs, layout still leaks via:

- Error messages containing `chunk=7,slot=204` that clients start parsing for retries.
- `/debug/columns` left enabled in production and treated as an unofficial API.
- Events carrying `physicalOffset` used by consumers as identifiers.
- Update parameters named `expectedArrayIndex` instead of business ID/revision.
- Telemetry containing sensitive IDs or snapshot payloads repurposed as secondary data feeds.

**Diagnostic logs can hold internal context**, yet must never be treated as stable APIs or exposed to untrusted clients. Restrict access, redact sensitive values, and keep business error codes separate from internal debug traces.

For example, external errors return `PROGRESS_NOT_FOUND` or `REVISION_CONFLICT`; mismatched `slotById` details stay in restricted operational logs, never as fields for clients to automate against.

## 16. Backward and Forward Compatibility When Changing Layout

Separate **changing in-RAM layout** from **changing the API contract**:

| Change | Needs API Schema Change? | Condition |
|---|---|---|
| AoS → SoA in the same process | Usually **no** | DTOs and observable behavior stay identical. |
| `Uint32Array` → `Float64Array` in adapter | Usually no, if DTO range/meaning stays identical | Validate ranges; never let precision/truncation alter results. |
| ECS chunks instead of shared arrays | Usually no | IDs and snapshots stay right; never leak slots. |
| Add optional DTO field | Contract change, often non-breaking | Old readers tolerate unknown fields; old field semantics intact. |
| Change `secondsSpent` from seconds to millis | **Semantically breaking** | Requires new schema/version or new unit-explicit field. |
| Change public enum or meaning of `null` | Potentially breaking | Must test old and new readers. |
| Return binary columnar instead of JSON DTO | Wire format change | Requires schema agreement, decoders, and migration. |

**Backward read compatibility** means new readers understand old data; **forward read compatibility** means old readers understand new data per contract. Neither comes free just because JSON allows extra fields. If old readers reject unknown fields or a new field alters security semantics, adding it can still break clients.

A sound migration keeps **legacy API paths** active during a deprecation window via schema-translating adapters, retiring them only after auditing consumers and historical data.

## 17. Nulls, Enums, and Integer Widths Behind Layout Boundaries

A nullable field like `lastActivityEpochMs` may be stored internally as:

```text
epoch[]    = [0, 1760000000000, 0]
hasEpoch[] = [0,             1, 1]

DTO:
slot 0 -> null
slot 1 -> 1760000000000
slot 2 -> 0  (real Unix epoch 0, NOT null)
```

Reading `epoch[slot]` directly cannot tell slot 0 from slot 2. The adapter is responsible for combining **the data column and validity flag** before emitting DTOs.

Similarly, `statusCode=2` has meaning only in internal encoding. Public APIs return named enums—or if numeric codes are explicitly part of a **versioned public protocol**, never silently reassign old numbers to new meanings.

For integers, `Uint32Array` holds `0..2^32-1`; assigning out-of-range numbers silently truncates/wraps instead of throwing. Therefore, **range validation before writing** is mandatory and must never be sacrificed for kernel speed. `Float32Array` loses precision on larger integers like `16_777_217`, whereas `Float64Array` preserves all JavaScript **safe integers** yet cannot replace full 64-bit `BigInt`.

## 18. Layout Changes and Per-Record Atomicity

When one logical record spans multiple columns, a writer may update `statusCode[i]`, `secondsSpent[i]`, `epoch[i]`, and `revision[i]`. If readers observe intermediate writes, they see **combinations that never existed in any valid logical state**.

```text
State S0:
  status = in_progress, seconds = 120, revision = 3

Writer updating:
  statusCode[i] = completed
  // Reader interleaves here.
  seconds[i] = 300
  revision[i] = 4

Reader may observe:
  status = completed, seconds = 120, revision = 3  <-- torn state
```

Hiding layout behind `get(id)` **is not enough** if `get` itself reads columns inconsistently. Define the concurrency model:

1. **Single-writer, non-interleaving:** apply updates in one synchronous sequence, letting readers run only afterward within the event loop.
2. **Mutex / read-write locks:** guard all columns and indexes as one consistent region.
3. **Immutable snapshots:** writers build a new version and publish one root for all columns; readers hold a single version.
4. **Transactional storage:** commit multi-column changes inside DB transactions.
5. **Versioned eventual consistency:** disclose lag explicitly if derived views trail the source of truth.

Never promise **linearizable reads**, **read-your-writes**, or atomic updates unless the code genuinely enforces them. API contracts include **temporal consistency**, not just JSON shapes.

## 19. Preserving Data Ownership Under Zero-Copy Optimization

On very hot internal paths, allocating DTOs per entity can strain GC. You can deliberately offer a **borrowed view API**:

```ts
interface BorrowedProgressColumns {
  readonly length: number;
  // View lifetime is scoped to one read/snapshot lease.
  readonly secondsSpent: Uint32Array;
  readonly statusCodes: Uint8Array;
}

interface InternalBatchReader {
  withReadLease<T>(
    use: (columns: BorrowedProgressColumns) => T
  ): T;
}
```

**This is an internal API with a different contract from DTOs**, not full layout hiding. Using it requires forbidding callers from retaining views past the lease, forbidding writes on read leases, and specifying buffer-pool handling, column versions, and exception behavior. TypeScript cannot enforce lifetimes or element-level read-only `Uint8Array` views automatically; you may need runtime checks, module boundaries, or languages with stronger borrow checking.

Another option is yielding **batches of logical rows** via iterators or streaming decoders to cap simultaneously live objects. Pick by workload:

- **Summary metrics:** push aggregation into adapters or data stores.
- **Exporting millions of rows:** stream/batch DTOs with backpressure and schema versions.
- **Internal ECS/SIMD kernels:** operate directly on owned columns under clear ownership contracts.
- **Long-lived HTTP clients:** prioritize stable data contracts independent of server RAM.

**Never build an overly narrow abstraction** forcing every job into millions of `get(id)` calls and then complain "clean APIs are slow." Build **right-sized** boundaries rich enough to optimize real workloads.

## 20. ECS and AoSoA: Hide Component Placement, Expose Entity Semantics

In ECS, entities migrate across archetypes when components are added or removed. Systems process **chunks** holding `Position` and `Velocity` columns; chunk indices, lanes, and slots shift after structural edits.

```text
Logical layer:
  entity ID 101 -> has Position, Velocity, Health

Physical layer at T0:
  archetype A, chunk 3, slot 8

Physical layer at T1 (after adding component):
  archetype B, chunk 1, slot 4

Entity 101 is still entity 101, yet storage location differs from T0.
```

A public API promising `getPositionByChunkSlot(3,8)` always returns entity 101 blocks compaction, archetype migration, and swap-and-pop. Stable APIs look like `getPosition(entityId)` or `applyMovement(entityId, delta)` with explicit access rights and revisions.

For batch optimization, internal systems can run **component queries** returning chunks for a bounded phase—without turning chunk coordinates into long-lived public identifiers.

**Note:** a generational handle works in ECS as a logical ID **within a world's lifetime**, yet is not automatically stable across serialization, restarts, or network replication. Define ID scope before exposing it externally.

## 21. When Is Exposing Layout the Right Decision?

Hiding layout is not always optimal. For some APIs, **byte layout is the product**:

- GPU or SIMD interfaces taking typed buffers with explicit strides/alignments.
- Columnar analytics protocols where consumers process millions of elements.
- Memory-mapped files or shared-memory protocols with explicit versions and ownership.
- Binary file formats with documented offsets, byte orders, lengths/framing, and schemas.
- Compiler/runtime or profiling APIs inspecting memory directly.

The difference is **deliberate intent and explicit contracts**. When exposing SoA, publish:

| Aspect | Required Questions |
|---|---|
| **Version** | Does changing layout bump version? Which versions do readers support? |
| **Byte layout** | Numeric types, endianness, alignment, strides, headers, and padding? |
| **Metadata** | Null bitmaps, schema IDs, dictionary codes, counts, capacities? |
| **Identity/order** | How do row IDs relate across columns? Is reordering permitted? |
| **Ownership** | Who may mutate buffers; may views outlive callbacks/snapshots? |
| **Concurrency** | Memory ordering/synchronization and publication boundaries? |
| **Compatibility** | Added/removed fields, unknown fields, migrations, fallbacks? |
| **Failure behavior** | How are expired buffers, version mismatches, overflows, or CRC errors reported? |

Then layout is **no longer an internal detail**, but a governed protocol. That tradeoff can pay off for performance—just never let it happen accidentally through a convenient `getRawBuffer()` method.

## 22. Measure Adapter Costs Instead of Deleting Abstractions

Every adapter layer adds work: ID lookups, schema checks, DTO assembly, allocations, and serialization. Measure fairly by isolating:

```text
External request
   -> Auth/Validation
   -> Adapter / Query dispatch
   -> Storage (AoS or SoA)
   -> Kernel / Aggregate
   -> DTO / Encode
   -> Response
```

Compare at minimum:

| Measured Segment | Question |
|---|---|
| **Direct kernel** | Which layout wins for isolated compute? |
| **Adapter lookup** | How much overhead do `get(id)` or `listByLearner` add? |
| **Projection/batch** | Can we avoid needless object builds while keeping contracts? |
| **End-to-end** | How do request P95/P99, throughput, and errors change? |
| **Write path** | How much do indexes, metadata, compaction, and column sync cost on writes? |
| **Resources** | Allocations, GC, live set, RSS, memory bandwidth, cache misses? |

**Test as a hypothesis, not dogma:** "Returning DTOs makes the system too slow." True if an API builds one million objects for a kernel needing two columns; false if a server returns twenty filtered rows where DTO overhead vanishes beside I/O. Better fixes are **aggregation APIs or projections**, not dumping raw buffers.

**Amdahl's Law** reminds us optimizing a tiny fraction of request latency yields minimal overall gain. If an adapter takes 2% of request time, doubling its speed cuts at most ~1% of total time ideally (other parts unchanged). Never trade a stable contract for raw layout over a narrow microbenchmark.

## 23. Roadmap for Fixing an API That Already Leaked Layout

If clients already depend on `slot`, `statusCode`, or raw buffers, you cannot simply delete the old API and hope everything keeps working. Follow a phased roadmap:

1. **Inventory real consumers:** which services, jobs, plugins, mobile apps, batch pipelines, and historical datasets use the old API?
2. **Define the replacement logical contract:** stable IDs, DTO schemas, errors, statuses, nulls, revisions, and ordering.
3. **Wrap existing layout in an adapter:** new API returns logical data mapped from old layout.
4. **Build contract tests:** test old and new operations/data against independent golden fixtures.
5. **Run new paths in parallel:** migrate consumers gradually while instrumenting old-API usage.
6. **Measure performance:** confirm DTOs/projections/batches meet SLOs; tune inside adapters before blaming abstractions.
7. **Swap internals behind the new boundary:** migrate AoS→SoA/AoSoA, indexes, ECS chunks, or codecs independently.
8. **Shadow read / differential checks:** compare logical outputs between paths on identical snapshots/revisions.
9. **Cut over with rollback:** feature flags, error/latency tracking, retaining source data and fallback paths during a safe window.
10. **Retire the leaky API:** only after consumers upgrade and deprecation schedules finish; revoke unused raw access.

### Backfill and Concurrent Mutations

Reading old buffers in a new adapter is straightforward; building a **derived** SoA from row storage while writers continue updating needs a **snapshot point or checkpoint** so updates between backfill and cutover are never lost. Use snapshot + change log/CDC, transactional dual-writes, or bounded writer locks during rebuilds.

**Never promise safe rollback merely by keeping old code.** If new writers emit data or enums old readers cannot parse, reverting to old binaries fails. Plan schema and persisted-data compatibility separately from RAM layout swaps.

## 24. Security Bugs When APIs Treat Layout as Identity or Authorization

An endpoint like `PATCH /progress/slot/42` is dangerous if slot 42 can be reassigned to another learner. Even with zero buffer overflows, an old client can send updates straight to **a different record occupying that slot**. If authorization relies on old indices, it becomes an **access-control bypass**.

Safer design:

- Accept **logical IDs** from requests, authenticate callers, and check permissions against **the current record**.
- Never treat internal offsets/slots as authorization tokens.
- Enforce **revision / expected version** under concurrent writers to prevent lost updates.
- Never return raw buffers containing other tenants' records merely because they share a physical chunk.
- Filter sensitive fields **before serialization** per contract rather than shipping internal objects hoping clients hide fields.
- Emit structured error logs without leaking PII or unnecessary layout internals.

Well-schemaed DTOs still require authorization and validation; **separating layout from API** removes coupling and confusion surfaces without replacing security controls.

## 25. Common Misconceptions

| Misconception | Consequence | Accurate Understanding |
|---|---|---|
| "Exposing `Uint32Array` in the API is fast and free." | Buffer aliasing, lifetimes, and versioning fall onto clients. | Zero-copy works only with explicit ownership contracts. |
| "`slot` is an ID because ID currently equals index." | Deletes, compaction, or sharding point IDs to wrong entities. | Use logical IDs; slots are transient physical addresses. |
| "`Readonly` makes views immutable." | Typed-array elements still mutate via aliases. | Separate runtime ownership from type-system hints. |
| "JSON-serializing typed arrays yields normal DTOs." | Outputs often diverge from expected schemas. | Use explicit encoders/adapters per contract. |
| "`capacity` and `length` equal record count." | Unused slots get counted as real records. | Expose logical counts; separate `size` from `capacity`. |
| "Changing `status` from string to code 2 keeps API compatible." | Clients expect public enums, not internal codes. | Decode/encode at boundaries. |
| "Drop adapters to optimize everything." | Clients lock tightly to layout and versions. | Optimize with projections, batches, and logical operations. |
| "Hiding layout means cloning everything." | Needless allocations. | Pick small DTOs, aggregates, streams, or scoped borrowed leases. |
| "If both use DTOs, data is automatically consistent." | Readers can mix columns from different versions. | Design snapshot/transactional publication. |
| "APIs return lists in storage order by default." | Rebuilds, hashes, or swaps change order. | Specify logical sorting/cursors explicitly. |
| "Keeping field names keeps schemas compatible." | Changing units, precision, or security still breaks semantics. | Test semantic compatibility too. |
| "A kernel benchmark suffices to pick the public API." | Ignores adapters, I/O, GC, and maintenance. | Measure end-to-end workloads and upgrade risks. |

## 26. Checklist for Designing Layout-Independent APIs

1. **Define boundaries:** which modules optimize internally, and which APIs serve independent clients?
2. **Define schemas:** are IDs, types, units, nulls, enums, revisions, ordering, and errors explicit?
3. **Audit API names:** are `slot`, `offset`, `chunk`, `internalIndex`, or meaningless bit codes leaking?
4. **Protect identity:** do deletes, compaction, or sharding ever change public IDs?
5. **Isolate ownership:** can returned objects/views mutate, expire, or alias active writers?
6. **Check consistency:** do all returned fields belong to a single snapshot/revision?
7. **Preserve fast paths:** do APIs offer aggregates, projections, or batches/streams instead of forcing millions of `get(id)` calls?
8. **Version appropriately:** do external schemas handle upgrades/unknown fields while internal layouts evolve independently?
9. **Profile performance:** are adapter, CPU, cache, GC, serialization, and `P95`/`P99` costs measured?
10. **Share tests:** do AoS and SoA adapters pass identical contract tests and golden fixtures?
11. **Guard writes:** are revisions, validation, authorization, and atomicity enforced before mutating columns?
12. **Plan migrations:** do you have shadow reads, versions/checkpoints, rollback, and old-API telemetry?
13. **Check security:** do raw buffers, logs, or debug endpoints leak sensitive data or internals?
14. **Expose layout only deliberately:** for binary/zero-copy APIs, are byte layouts, owners, and lifetimes fully specified?

## 27. Practice Exercises

A learning platform holds **two million progress records**. The service currently returns `{ ids: string[], statusCodes: Uint8Array, seconds: Uint32Array }` to all consumers. The data team wants to migrate to ECS chunks, while an old mobile app caches `slot` to update progress and assumes `statusCode=2` means "completed."

1. **Identify coupling:** list at least six layout details currently exposed by the API. Which internal changes break each one?
2. **Design DTO:** propose a stable `ProgressDTO` with logical ID, meaningful status, seconds spent, nullable timestamp, and revision. Which internal fields must stay hidden?
3. **Swap-and-pop:** when deleting row at slot 1 moves the last row into slot 1, why does a mobile client holding `slot=1` corrupt another learner's record? How should ID-based updates work?
4. **Nullable timestamp:** if storage uses `epoch[]` and `hasEpoch[]`, explain why returning `epoch[slot]` conflates `null` and `0`.
5. **Run the code:** build `progress-repository.mjs` and `progress-repository.test.mjs` from this lesson and run `node --test`. Why do shared tests need zero knowledge of slots?
6. **Keep speed:** a dashboard aggregates 2 million rows without wanting per-row DTOs. Propose `summarizeByLearner` or batch/projection APIs so adapters can use SoA internally.
7. **Consistency:** a writer updates `status`, `secondsSpent`, and `revision` across three columns; what torn state can readers see? Pick an atomic publish/snapshot design.
8. **Versioning:** V1 returns string `status`; V2 adds `progressLevel`. When is adding a field compatible, and when do legacy readers break?
9. **Zero-copy:** explain how `TypedArray.subarray` differs from `slice` in aliasing, allocation, and ownership. Propose an internal lease contract if zero-copy is required.
10. **Pagination:** why does a Base64-encoded physical-offset cursor break after compaction? What extra info does a cursor using logical keys and snapshots need?
11. **Security:** describe a scenario where learners A and B share a chunk; how can returning raw buffers without authorization leak data?
12. **Safe migration:** design a plan moving from raw columns to DTOs/aggregates: consumer inventory, adapters, contract tests, shadow reads, cutover, and rollback.
13. **Tradeoff conclusion:** if DTOs raise allocations yet the API returns only 20 filtered rows per query, is exposing raw SoA publicly worth it? What must be measured and weighed?

**Key Takeaways:** **Exposing internal layout makes APIs hard to evolve** because choices like array slots, enum codes, ECS chunks, `TypedArray` widths, and buffer lifetimes harden into long-term client commitments. DOP means **expressing explicit data contracts, separating storage from usage, and controlling state**—not forcing every client to understand SoA or memory layouts. Expose logical IDs and operations, use adapters, DTOs, projections, or batches suited to workloads, run shared AoS/SoA equivalence tests, govern snapshots/ownership, and expose byte layouts only as deliberate, versioned, and protected protocols.
