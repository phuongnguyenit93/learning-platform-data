# Separating Data from Objects While Preserving External Contracts

> **Chapter:** Design Migration  
> **Module:** DATA_ORIENTED_PROGRAMMING — approaching software design from shape, lifecycle, contracts, and data flow; separating processing logic from data storage structures, limiting hard-to-control mutable state, and optimizing memory/locality, ECS, batching, or SIMD only when backed by measurements.  
> **Focus:** Moving from an "objects own data" model to separate data stores and processing systems, **without breaking the APIs, observable values, and operational guarantees that library/application callers depend on**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **external contract** from the **internal organization of data and code**.
2. Inventory a class/service's contract: constructors, methods, properties, identity, errors, serialization, side effects, and lifetime.
3. Recognize reasons to move away from "every object holds all its data and processing" when changing layouts, batch processing, or sharing data across systems.
4. Use a facade/adapter to keep the API unchanged while state moves into a repository, table, SoA, or ECS store.
5. Write data transformations as pure functions and delineate mutation/transaction boundaries.
6. Preserve aliasing, snapshots, copies, identity, stable IDs, and handle-lifetime rules.
7. Ensure behavior under concurrent calls, retries, I/O, and partial failures does not change outside the contract.
8. Design a multi-stage migration plan with cross-version tests, canarying, rollback, and contract conditions.
9. Build a correctness gate consisting of golden tests, contract tests, differential tests, and count/ID/value invariants.
10. Measure end-to-end gains alongside conversion cost, allocations, GC, peak memory, and maintenance before adopting SoA/SIMD.
11. Connect separating data from objects with ECS, dense/sparse arrays, and batch systems without equating every problem to ECS.
12. Know when to stop at an adapter + plain data rather than building a custom framework or optimizing memory prematurely.

## 2. Problem: Changing Internal Architecture While Clients Still Call the Old API

A library initially has an `Order` class. Each object holds one order's data and handles its own operations:

```ts
const order = new Order("O-10", 2500n, 2);
order.add(3);

console.log(order.id);             // "O-10"
console.log(order.getQuantity());  // 5
console.log(order.totalMinor());   // 12500n
console.log(order.snapshot());     // Current data
```

A few years later, the backend may need to:

- Process hundreds of thousands of orders in batches.
- Receive/snapshot data from queues, networks, and databases.
- Run rules/validation in multiple contexts without allocating huge numbers of objects.
- Change layout or pack columns to improve hot-loop locality.
- Integrate with an ECS or another data-oriented system.
- Better control mutation, auditing, and idempotency.

We want to transform this into:

```text
Public API:
    Order.add(), Order.snapshot(), Order.totalMinor()
                         |
                         v
                   Facade / Adapter
                         |
                         v
               State store / Data tables
                         |
                         v
               Pure transforms / Systems
```

However, if we directly change calls from `order.add(3)` to `addOrderLine(store, handle, 3)`, every consumer using the old API must be updated. That is a **migration that breaks the external contract**, even if the new algorithm is faster.

### 2.1. The Exact Goal

**The external contract stays intact; internal data ownership and logic structure may change.**

This does not mean every quirk of the old object must stay forever. Distinguish:

- Details that are **published, relied upon in practice, or tested as a contract**: must be kept or managed as a breaking change.
- Unpublished internal details: may change as long as observable behavior does not differ.
- Undocumented behaviors that consumers rely on: investigate rather than declaring "not part of the API."

### 2.2. Two Migration Strategies

| Approach | Characteristics | When Suitable |
| --- | --- | --- |
| **Big-bang rewrite** | Replace all classes and callsites at once | Small systems, no independent consumers, low risk |
| **Incremental / branch by abstraction** | Keep facade, swap implementation and underlying storage in phases | Many clients, long-lived data, canary/rollback needed |

In systems with many users or multiple versions running concurrently, incremental migration generally manages risk better.

## 3. What Does the "External Contract" Include?

An API is not just a list of method names or a TypeScript interface. A contract can span many layers.

| Layer | Example | Risk During Data Migration |
| --- | --- | --- |
| Signature | `new Order(id, price, qty)` | Replacing constructor with factory forces caller edits |
| Names & return types | `totalMinor(): bigint` | Changing to `number` loses precision |
| Postconditions | `add(3)` increments by exactly 3 | Writes lost during batch flush |
| Errors | Invalid units must throw `RangeError` | Changing to silent clamping or rejection |
| Error timing | Throws immediately on `add` | Deferring error until `await flush` |
| Mutation visibility | `getQuantity` sees update immediately | Deferred write-back |
| Identity | `order.id` is stable | Slot reuse creates duplicate or wrong ID |
| Object semantics | `order1 === order1`, `instanceof Order` | Returning plain DTO instead of class |
| Snapshot/aliasing | `snapshot()` is an independent copy | Returning live view, caller mutates storage |
| Ordering | `add` then `cancel` events | Batching reorders operations |
| Serialization | `JSON.stringify(order)` uses old schema | BigInt/raw columns fail to encode |
| Side effects | Event emitted after commit | Moving logic publishes before commit |
| Concurrency | Two requests update with proper order/revision | Lost updates, data races |
| Lifecycle | Handle becomes invalid after release/destroy | Stale reference points to a different entity |
| Performance/SLO | API previously met deadlines | Adapter increases copy/GC too much |
| Security | Permission checks before mutation | Bypassed by calling internal system directly |

**Parts may be explicitly declared out of contract**—for example, consumers must not introspect private fields—but that decision must be documented.

### 3.1. TypeScript Contracts Do Not Replace Runtime Checks

```ts
type OrderPort = {
  readonly id: string;
  add(units: number): void;
  getQuantity(): number;
  totalMinor(): bigint;
};
```

An interface aids TypeScript compile-time checking, yet does not automatically verify incoming JSON, runtime errors, concurrency, or how callbacks are invoked. Tests are needed at real boundaries.

### 3.2. A Class Contract Differs from a DTO Contract

A consumer might write:

```ts
if (order instanceof Order) {
  // Some code depends on runtime constructor/prototype.
}
```

If the new implementation returns a plain object with identical properties, `instanceof` will behave differently. Thus "same shape" is not enough for every public class.

Conversely, if the public boundary only sends JSON objects and forbids prototype reliance, replacing an internal class with plain data may preserve the contract.

## 4. Start by Mapping Consumers and Data Paths

Before modifying a class, list who constructs, reads, writes, and serializes it.

```mermaid
flowchart LR
  A["HTTP / UI / SDK callers"] --> F["Order public facade"]
  B["Batch imports"] --> F
  C["Message consumers"] --> F
  F --> M["Internal state / operations"]
  M --> D["DB / cache / event log"]
  M --> E["Reporting / analytics"]
```

For each consumer, find:

1. How instances are created (constructor, factory, dependency injection).
2. Which methods/properties are called and in what order.
3. Whether long-lived references are retained or passed across workers.
4. Whether `JSON.stringify`, spread, destructuring, `Object.keys`, or reflection is used.
5. Whether stable IDs, revisions, and save/reload capabilities are required.
6. Which side effects, logs, events, or transactions are involved.
7. Whether multiple client/library versions run concurrently.
8. Which formal contract tests or production scenarios depend on it.

Do not read sources outside authorized scope in a real workspace; this checklist is a **design methodology**, not a mandate to inspect unrelated project code.

### 4.1. Illustrative Inventory Table

| Consumer | Dependency | Stability Level to Preserve |
| --- | --- | --- |
| REST endpoint | `new Order`, `add`, `totalMinor` | Public API and errors |
| Admin UI | `snapshot` and JSON schema | Field names, types, freshness |
| Worker | `add` then `cancel` | Ordering/side effects |
| Analytics | Exported batch data | Counts, IDs, monetary totals |
| Persistence | Versioned DTO | Able to read legacy data |
| Client tests | `instanceof`, object references | Constructor/prototype |
| ECS simulation | Mapping ID → dense slot | Handle/generation/lifetime |

A migration candidate may change the internals of each row, provided it specifies the mechanism preserving those dependencies.

## 5. Before and After Architecture: Do Not Confuse Separating Data with Abandoning Encapsulation

### 5.1. Before: Objects Hold Both Data and Logic

```text
Order instance A:
  id, unitPriceMinor, quantity, status
  add(), cancel(), totalMinor(), snapshot()

Order instance B:
  id, unitPriceMinor, quantity, status
  add(), cancel(), totalMinor(), snapshot()
```

Instances created via `new` own their individual state. External callers interact through methods.

### 5.2. After: Data + Operations + Facade

```text
Order instance A ── handle A ──┐
Order instance B ── handle B ──┼─> OrderStore
Order instance C ── handle C ──┘     |
                                   v
                         OrderData records
                                   |
                                   v
                      Validate / Add / Cancel
                           Pure transforms
```

Now:

- The facade provides the legacy API.
- The store owns state, identity, and lifecycle.
- Pure operations execute logic on plain data/immutable values or within a context with clear mutation boundaries.
- Outside callers do not know whether storage uses `Map`, `Array`, SoA, or ECS.

**Encapsulation does not disappear; it moves from "private fields per object" to "module boundary/facade controlling access to the data store."**

### 5.3. Separate Logic First, Change Layout Later

Two separate decisions:

1. **Separate logic and data:** turn business rules into testable functions with an explicit data model.
2. **Optimize representation:** move from records/`Map` to SoA, dense arrays, ECS archetypes, pools, or SIMD.

Step 1 delivers testability and state-management benefits even with zero speedup. Step 2 is worth applying only after profiling confirms the hotspot and semantics can be preserved.

## 6. Specifying an Order Contract Used Throughout This Lesson

To compare both implementations, we agree on the domain contract:

- Constructor `new Order(id, unitPriceMinor, quantity)`.
- `id` is a string of 1–64 characters, non-empty and without leading/trailing whitespace.
- `unitPriceMinor` must be a non-negative `bigint`.
- `quantity` is a positive safe integer.
- `getQuantity()` returns the latest state in the same process immediately after a successful call.
- `add(units)` accepts only a positive safe integer; if exceeding `Number.MAX_SAFE_INTEGER`, throws `RangeError("QUANTITY_OVERFLOW")`.
- When `cancel()` succeeds, `status` becomes `CANCELLED`; repeated `cancel` calls are no-ops.
- After cancellation, `add` throws `Error("ORDER_CANCELLED")`. Validation order against `units` is specified: **check status first**, then check `units`.
- `totalMinor()` returns `BigInt(quantity) * unitPriceMinor`. In this example, `cancel` **does not clear total**; it only changes status. If business rules require total after cancel to be 0, that is a different contract and must be stated explicitly.
- `snapshot()` returns an independent value object, preventing callers from mutating Store state through the snapshot.
- `toJSON()` returns a stable schema, with money formatted as a decimal string (since JSON cannot represent `BigInt` directly).
- An `Order` instance has reference identity; two `new Order` calls with the same business `id` remain two distinct objects in this example. The store uses an **opaque handle** to avoid conflating two objects by ID.
- No `dispose` method exists in this minimal contract version; object/store release lifetimes are examined in a later section.

### 6.1. Shared Types

```ts
type OrderStatus = "OPEN" | "CANCELLED";

type OrderSnapshot = Readonly<{
  id: string;
  unitPriceMinor: bigint;
  quantity: number;
  status: OrderStatus;
}>;

type OrderWireV1 = Readonly<{
  schemaVersion: 1;
  id: string;
  unitPriceMinor: string;
  quantity: number;
  status: OrderStatus;
}>;
```

### 6.2. Shared Validation Rules

```ts
function requireId(id: string): void {
  if (
    typeof id !== "string" ||
    id.length === 0 ||
    id.length > 64 ||
    id.trim() !== id
  ) {
    throw new RangeError("INVALID_ID");
  }
}

function requirePrice(value: bigint): void {
  if (typeof value !== "bigint" || value < 0n) {
    throw new RangeError("INVALID_PRICE");
  }
}

function requirePositiveUnits(
  value: number,
  errorCode = "INVALID_UNITS"
): void {
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new RangeError(errorCode);
  }
}
```

Type annotations do not replace runtime checks. For JSON inputs, use an `unknown` decoder and additional schema validation; the functions above express preconditions on internally typed API values.

## 7. Baseline: Legacy Class Holding Both Data and Processing

The code below uses the name `LegacyOrder` so it can sit side-by-side with the new candidate in this lesson; in the legacy application, this is the implementation of the public export `Order`.

```ts
class LegacyOrder {
  readonly id: string;

  private readonly unitPriceMinor: bigint;
  private quantity: number;
  private status: OrderStatus = "OPEN";

  constructor(
    id: string,
    unitPriceMinor: bigint,
    quantity: number
  ) {
    requireId(id);
    requirePrice(unitPriceMinor);
    requirePositiveUnits(quantity, "INVALID_QUANTITY");

    this.id = id;
    this.unitPriceMinor = unitPriceMinor;
    this.quantity = quantity;
  }

  getQuantity(): number {
    return this.quantity;
  }

  add(units: number): void {
    if (this.status === "CANCELLED") {
      throw new Error("ORDER_CANCELLED");
    }

    requirePositiveUnits(units);

    if (
      this.quantity >
      Number.MAX_SAFE_INTEGER - units
    ) {
      throw new RangeError("QUANTITY_OVERFLOW");
    }

    this.quantity += units;
  }

  cancel(): void {
    this.status = "CANCELLED";
  }

  totalMinor(): bigint {
    return BigInt(this.quantity) * this.unitPriceMinor;
  }

  snapshot(): OrderSnapshot {
    return Object.freeze({
      id: this.id,
      unitPriceMinor: this.unitPriceMinor,
      quantity: this.quantity,
      status: this.status
    });
  }

  toJSON(): OrderWireV1 {
    const value = this.snapshot();
    return {
      schemaVersion: 1,
      id: value.id,
      unitPriceMinor: value.unitPriceMinor.toString(),
      quantity: value.quantity,
      status: value.status
    };
  }
}
```

### 7.1. Quick Baseline Check

```ts
const oldOrder = new LegacyOrder("O-10", 2500n, 2);
const before = oldOrder.snapshot();

oldOrder.add(3);

console.log(oldOrder.getQuantity()); // 5
console.log(oldOrder.totalMinor());  // 12500n
console.log(before.quantity);        // 2, independent snapshot

oldOrder.cancel();
// oldOrder.add(1) must throw ORDER_CANCELLED.
```

### 7.2. Semantics Easily Overlooked

- `add` updates state **immediately when the method returns**.
- `totalMinor` does not use `number` for monetary totals.
- `snapshot` does not return a reference to a mutable internal record.
- `toJSON` does not pass `BigInt` directly to `JSON.stringify`.
- `cancel` is idempotent.
- If `add` overflows, the prior quantity remains unchanged.
- Error precedence inside `add` is deterministic.
- Two objects sharing the same `id` do not merge state.

An "optimized" migration that alters any of these points must be treated as a contract change, not merely a refactor.

## 8. First Separation Step: Plain Data and Pure Operations

We extract business rules into functions that depend only on inputs and return new values. They have no knowledge of whether storage is a `Map`, table, or SoA.

### 8.1. Separate Data Model

```ts
type OrderData = Readonly<{
  id: string;
  unitPriceMinor: bigint;
  quantity: number;
  status: OrderStatus;
}>;

function createOrderData(
  id: string,
  unitPriceMinor: bigint,
  quantity: number
): OrderData {
  requireId(id);
  requirePrice(unitPriceMinor);
  requirePositiveUnits(quantity, "INVALID_QUANTITY");

  return {
    id, unitPriceMinor, quantity, status: "OPEN"
  };
}
```

### 8.2. Pure Operations Preserving the Error Policy

```ts
function addUnits(
  data: OrderData,
  units: number
): OrderData {
  if (data.status === "CANCELLED") {
    throw new Error("ORDER_CANCELLED");
  }

  requirePositiveUnits(units);

  if (
    data.quantity > Number.MAX_SAFE_INTEGER - units
  ) {
    throw new RangeError("QUANTITY_OVERFLOW");
  }

  return {
    ...data,
    quantity: data.quantity + units
  };
}

function cancelOrder(data: OrderData): OrderData {
  if (data.status === "CANCELLED") {
    return data;
  }

  return { ...data, status: "CANCELLED" };
}

function totalMinor(data: OrderData): bigint {
  return BigInt(data.quantity) * data.unitPriceMinor;
}
```

### 8.3. Why Return Immutable Values?

- Functions can be tested without a database or world.
- If an error is thrown, no new record is committed.
- Identical valid inputs always yield identical outputs.
- Easy to compare baseline against candidate.
- Operations work across AoS repositories, caches, or batches.

On the flip side, `{...data}` allocates a new record. For large workloads, mutable arrays can be used inside an explicit transaction/ownership boundary to avoid per-row allocation. **DOP thinking does not forbid all mutation**; it requires clear data/contracts and explicit, controllable mutation boundaries.

### 8.4. Do Not Let Business Functions Emit Events Directly

```ts
// Avoid hiding I/O inside quantity addition.
function addUnitsWithHiddenPublish(
  data: OrderData,
  units: number
): OrderData {
  const next = addUnits(data, units);
  // publishEvent(next) here breaks purity.
  return next;
}
```

If an event must be emitted after commit, place dispatch in the application orchestration/outbox layer. A pure function can return both the new state and descriptions of intended events without executing side effects internally.

## 9. Store Owns Data, Facade Preserves API

Initially, SoA is unnecessary. A `WeakMap` can move state out of each object's private fields while keeping its lifetime tied to the facade itself.

### 9.1. Store Keyed by Object Identity

```ts
class OrderStore {
  private readonly records = new WeakMap<object, OrderData>();

  attach(owner: object, initial: OrderData): void {
    if (this.records.has(owner)) {
      throw new Error("ORDER_ALREADY_ATTACHED");
    }
    this.records.set(owner, initial);
  }

  read(owner: object): OrderData {
    const data = this.records.get(owner);

    if (data === undefined) {
      throw new Error("ORDER_NOT_ATTACHED");
    }
    return data;
  }

  update(
    owner: object,
    operation: (data: OrderData) => OrderData
  ): void {
    const before = this.read(owner);
    const after = operation(before);

    // Commit only after the operation succeeds.
    this.records.set(owner, after);
  }
}

const orderStore = new OrderStore();
```

A `Map<string, OrderData>` keyed by business ID would merge two distinct objects if the legacy class allowed two instances with the same ID. A `WeakMap` keyed by the facade object avoids altering that semantics. It also does not keep key objects alive solely because an entry exists, though it is **not enumerable** and therefore not a global batch store.

### 9.2. Public Facade Keeps the Name `Order`

This is the new implementation of the public `Order` export in the next release; `LegacyOrder` in section 7 represents the old implementation for comparison.

```ts
class Order {
  readonly id: string;

  constructor(
    id: string,
    unitPriceMinor: bigint,
    quantity: number
  ) {
    const initial = createOrderData(
      id, unitPriceMinor, quantity
    );

    this.id = initial.id;
    orderStore.attach(this, initial);
  }

  getQuantity(): number {
    return orderStore.read(this).quantity;
  }

  add(units: number): void {
    orderStore.update(this, (data) => addUnits(data, units));
  }

  cancel(): void {
    orderStore.update(this, cancelOrder);
  }

  totalMinor(): bigint {
    return totalMinor(orderStore.read(this));
  }

  snapshot(): OrderSnapshot {
    const data = orderStore.read(this);

    return Object.freeze({
      id: data.id,
      unitPriceMinor: data.unitPriceMinor,
      quantity: data.quantity,
      status: data.status
    });
  }

  toJSON(): OrderWireV1 {
    const data = this.snapshot();

    return {
      schemaVersion: 1,
      id: data.id,
      unitPriceMinor: data.unitPriceMinor.toString(),
      quantity: data.quantity,
      status: data.status
    };
  }
}
```

### 9.3. Why the Facade Enables Safe Migration

- Callers still use `new Order(...)`, `add`, `cancel`, `getQuantity`, and `totalMinor`.
- `instanceof Order` remains true for the existing public constructor.
- After `add`, the updated state is immediately observable without waiting for a queue flush.
- Error classes/messages are preserved.
- `snapshot` returns an independent value just like the baseline.
- `toJSON` preserves schema v1 and the decimal string for `BigInt`.
- Two objects sharing a business ID still own independent state.
- Pure operations know nothing about the facade, DB, or layout.

### 9.4. Limitations to Document

Public reflection such as `Object.keys(order)` may differ: TypeScript `private` fields on the legacy class can exist as runtime properties after compilation, whereas the new version omits them. If clients rely on reflection, provide a compatibility adapter or breaking-change policy. `WeakMap` does not support enumerating all records; if business logic needs batch/global queries, design a dedicated store with explicit lifecycle and identity. Nor does `WeakMap` provide multi-record transactions by itself.

## 10. Identity, Lifetime, and Stable Handles

### 10.1. Object Identity Is Not Business ID

```ts
const a = new Order("O-10", 100n, 1);
const b = new Order("O-10", 100n, 1);

console.log(a === b); // false

a.add(1);
console.log(a.getQuantity()); // 2
console.log(b.getQuantity()); // 1
```

Using a `Map` keyed by `id` breaks this behavior if the public contract allows duplicate IDs across independent objects.

### 10.2. Stable ID Differs from Dense Index

In a large data store:

```text
Business ID "O-10" → opaque handle → denseIndex=27
                                   |
                                   v
                            SoA data columns
```

Sorting, compaction, or swap-remove can change `denseIndex`. A live business ID/handle must always resolve to the right entity, never "drifting" onto another row.

### 10.3. WeakMap and GC

- Keys in a `WeakMap` do not keep the object alive solely because the map holds them.
- Entries can be collected once the facade becomes unreachable.
- Do not rely on GC timing to emit side effects or clean up critical resources.
- A store using `Map<symbol, Data>` is enumerable, but holds strong references to records until deleted.
- If the system manages an iterable world/repository, define an owner and create/destroy protocol; never use an unbounded Map with no cleanup.

### 10.4. Explicit Lifecycle If `dispose` Exists

A `dispose/destroy` contract should specify: whether repeated calls are no-ops or errors, what reads after destroy return, how generation increments on slot reuse, when subscriptions are canceled, and how in-flight async tasks holding handles behave. Never silently add cleanup to legacy objects if it breaks consumers still holding references.

## 11. Snapshots, Aliasing, and Ownership

Separating state from objects makes it easy for a facade to accidentally return an internal reference instead of an independent value.

### 11.1. Wrong Example: Returning a Mutable Record

```ts
class UnsafeRepository {
  private readonly data = new Map<string, {
    quantity: number
  }>();

  readMutable(id: string) {
    return this.data.get(id);
  }
}
```

If an API returns `readMutable` directly, callers can write `record.quantity=999`, bypassing validation.

### 11.2. Snapshots Must Be Truly Independent

```ts
const order = new Order("O-7", 10n, 2);
const snapshot = order.snapshot();

order.add(3);

console.log(snapshot.quantity); // 2
console.log(order.snapshot().quantity); // 5
```

In this example, snapshots hold only primitive fields, so a shallow copy suffices. If data contains nested arrays/objects, top-level `Object.freeze` does not deep-freeze; deep copy, immutable structures, or an explicit ownership contract is required.

### 11.3. A Live View Is a Different API

A `subarray` avoids copying payloads, yet can share mutations, retain a huge backing buffer, become invalid after array growth, or get overwritten on pool reuse. Never silently turn `snapshot()` into a view for performance. If you want a live view, explicitly declare read/write access, lifetime, `await` rules, and invalidation semantics.

### 11.4. `readonly` Is Not Runtime Isolation

TypeScript's `Readonly<T>` applies only at compile time on type-checked accesses; it does not guarantee objects are immutable at runtime or safe from worker races.

## 12. Transactions, Call Ordering, and Observable Errors

### 12.1. Preserve Synchronous Read-Your-Writes

```ts
order.add(3);
const current = order.getQuantity();
// Must immediately observe the prior update.
```

If the new facade merely enqueues commands and applies them at the end of a batch, `getQuantity` may return the stale value. That is a breaking behavioral change even when method signatures are identical.

You can implement a pending overlay to guarantee read-your-writes, or intentionally shift the contract to async in a new API version; never call it a transparent refactor.

### 12.2. Single-Record Updates Are Atomic in Memory

`OrderStore.update` calls `set` only if the pure operation does not throw. If `units` are invalid or quantity overflows, the prior record remains intact.

```ts
const x = new Order("O-20", 50n, 2);

try {
  x.add(Number.MAX_SAFE_INTEGER);
} catch {
  // Must not leave a partial commit.
}

console.log(x.getQuantity()); // 2
```

This reasoning holds for a synchronous store inside an exclusive ownership context, not as a multi-process transaction guarantee.

### 12.3. Two Requests Can Cause a Lost Update

```ts
const oldState = await repo.read(id);
const nextState = addUnits(oldState, 2);
await repo.write(id, nextState);
```

If two requests both read `quantity=5` and both write `7`, one addition is lost. Use atomic SQL updates, transaction locks, revision compare-and-swap, or a single owner processing commands sequentially per contract.

### 12.4. Optimistic Concurrency in the Database

Suppose the migrated repository has a `revision` column:

```sql
UPDATE orders
SET quantity = $1,
    revision = revision + 1
WHERE id = $2 AND revision = $3
RETURNING revision;
```

Zero rows returned may mean a conflict or a missing ID; callers must apply bounded retries or error handling. Never retry an external side effect without idempotency.

### 12.5. Preserve Transaction Boundaries and Side Effects

If a legacy method debited, credited, and then published an event, splitting systems must not break atomicity across data that must commit together. For DB/event-bus integration, consider transactional outbox and idempotent consumers. Pure operations should express intent; the application layer controls commit/ACK.

## 13. Serialization: Internal Layout Can Change, Wire Contracts Must Stay Explicit

### 13.1. External JSON Retains Its Published Schema

```json
{
  "schemaVersion": 1,
  "id": "O-10",
  "unitPriceMinor": "2500",
  "quantity": 2,
  "status": "OPEN"
}
```

`unitPriceMinor` is a decimal string because `JSON.stringify` does not serialize `BigInt` by default. If the store moves to SoA, do not force v1 clients to reassemble columns themselves.

### 13.2. Standalone Encode Adapter

```ts
function encodeOrderV1(state: OrderData): OrderWireV1 {
  return {
    schemaVersion: 1,
    id: state.id,
    unitPriceMinor: state.unitPriceMinor.toString(),
    quantity: state.quantity,
    status: state.status
  };
}
```

`Order.toJSON` can delegate to the adapter to avoid duplicating schema logic. If responses are signed or hashed, field order and canonical encoding must follow a dedicated contract rather than parsed JSON equality alone.

### 13.3. Decode from `unknown` Instead of Casting

```ts
type DecodeResult<T> =
  | { ok: true; value: T }
  | { ok: false; reason: string };

function isRecord(
  input: unknown
): input is Record<string, unknown> {
  return typeof input === "object" &&
    input !== null &&
    !Array.isArray(input);
}

function decodeOrderV1(
  input: unknown
): DecodeResult<OrderData> {
  if (!isRecord(input) || input.schemaVersion !== 1) {
    return { ok: false, reason: "INVALID_VERSION" };
  }

  const { id, unitPriceMinor, quantity, status } = input;

  if (
    typeof id !== "string" ||
    id.length < 1 ||
    id.length > 64 ||
    id.trim() !== id ||
    typeof unitPriceMinor !== "string" ||
    unitPriceMinor.length > 40 ||
    !/^(0|[1-9][0-9]*)$/.test(unitPriceMinor) ||
    !Number.isSafeInteger(quantity) ||
    (quantity as number) <= 0 ||
    (status !== "OPEN" && status !== "CANCELLED")
  ) {
    return { ok: false, reason: "INVALID_FIELDS" };
  }

  return {
    ok: true,
    value: {
      id,
      unitPriceMinor: BigInt(unitPriceMinor),
      quantity: quantity as number,
      status
    }
  };
}
```

The 40-digit decimal string limit is an illustrative policy only. Production systems should bound payload bytes/depth before parsing, validate domain fields, and guard against untrusted objects with accessors.

### 13.4. Round-Trip

```ts
const state = createOrderData("O-10", 2500n, 2);
const restored = decodeOrderV1(encodeOrderV1(state));

if (
  !restored.ok ||
  restored.value.id !== state.id ||
  restored.value.unitPriceMinor !== state.unitPriceMinor ||
  restored.value.quantity !== state.quantity ||
  restored.value.status !== state.status
) {
  throw new Error("Wire schema changed");
}
```

## 14. Incremental Migration Roadmap

```mermaid
flowchart TD
  A["P0 Legacy class"] --> B["P1 Lock contract and baseline tests"]
  B --> C["P2 Extract data + pure operations"]
  C --> D["P3 Compatible facade + repository"]
  D --> E["P4 Migrate internals to data API"]
  E --> F["P5 Change layout/hot path if needed"]
  F --> G["P6 Canary, cutover, cleanup"]
```

### 14.1. P0 → P1: Inventory and Oracle

Document constructors/methods/properties, error types/timing, snapshots, JSON schemas, identity, ordering, and I/O semantics. Save golden fixtures; measure baselines and identify hot paths.

### 14.2. P1 → P2: Extract Operations

Have the legacy class delegate to `addUnits` and `cancelOrder` instead of duplicating business logic; add tests before changing storage. The goal is reducing the number of simultaneous changes.

### 14.3. P2 → P3: Swap Implementation Under the Facade

Move `Order` to the Store while keeping exports, contract, and synchronous behavior intact. Run differential tests before expanding rollout.

### 14.4. P3 → P4: Migrate Internal Callsites

Internal systems can switch to the data API/commands in batches. Public callers continue calling the facade. Do not force external clients to upgrade just because the internal data store changed.

### 14.5. P4 → P5: Conditional Optimization

Move to SoA, ECS, or pooling only when profiling confirms a bottleneck. Measure adapters, packing/unpacking, memory, and maintenance cost together.

### 14.6. P5 → P6: Rollout and Legacy Cleanup

Shadow/canary, compare results per ID alongside p95/p99 and peak memory, and keep a kill switch. Remove legacy paths only once data, consumers, and the rollback window are safe. Never change the public API and wire schema simultaneously with layout changes when releases can be separated.

## 15. Databases, Events, and Legacy Client Versions

### 15.1. Data Outside the Process Is Long-Lived

Older formats may sit in DB rows, backups, queues, DLQs, event logs, browser caches, offline mobile storage, snapshots, or external integrations. Migrating in-memory classes does not automatically migrate persisted records.

### 15.2. Expand → Migrate → Contract

- **Expand:** add new schema/decoders while keeping old paths working.
- **Migrate:** backfill in batches, throttling I/O and reconciling revisions, counts, and values.
- **Cutover:** switch read/write sources only once old writers are gone and data is sufficiently consistent.
- **Contract:** delete legacy fields/adapters only after old readers, queue retention, and rollback dependencies expire.

### 15.3. Dual-Write and Stale Fields

If an old writer updates only `quantity` while a new writer updates both `quantity` and `item_count`, a new reader preferring `item_count` may read stale data because the new field is non-null. During a mixed-writer window, keep the old field as the read source; flip only after a writer barrier, backfill, and consistency check. `new ?? old` does not prove freshness.

### 15.4. Events and the Transactional Outbox

When a new data system emits events, ensure state changes and event emission intents commit properly. An outbox closes the gap between DB commit and event publish; consumers must tolerate retries/duplicates. Never accumulate side effects before the specified commit point.

### 15.5. External APIs and Offline Clients

A v1 client might send commands weeks later. The v1 adapter must decode them, validate current permissions/domain rules/revisions, and handle conflicts/idempotency. Public contracts often outlive internal data formats; decouple versioning from deprecation timelines.

## 16. Separating Data from Objects Does Not Mean Using SoA

| Representation | Strengths | Trade-offs |
| --- | --- | --- |
| Plain data object | Clear, easy to test, easy to serialize | Many objects in large batches |
| `Map<Id, Data>` | Direct lookup/iteration | Retention/lifecycle |
| `WeakMap<Facade, Data>` | Couples lifetime to facade | Not enumerable |
| Dense AoS array | Easy batching and sorting | Row indices change |
| SoA/typed arrays | Scanning many entities, locality | ID mapping, capacity, precision |
| ECS archetype | Efficient component queries | Complex structural mutations |
| Columnar storage | Columnar scans/analytics/I/O | Versioning, encode/decode cost |

### 16.1. Choose by Access Pattern

- Frequent lookups by entity ID → Map/repository.
- Scanning a few fields across millions of entities → SoA is a candidate worth measuring.
- Complex business rules on a few objects → plain data is usually simpler.
- Many component systems → ECS/SoA.
- Public JSON API with legacy clients → DTO adapter regardless of internal layout.

There is no rule stating "DOP requires typed arrays." Separating data and logic alone often improves testability and maintainability; changing memory layout is a separate decision.

## 17. AoS → SoA: Preserving ID Mapping and Precision

Once you have a facade and independent operations, you can evaluate SoA for hot loops that genuinely scan many entities. Example particle position data:

```ts
type ParticleState = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

type ParticleSoA = {
  ids: string[];
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  activeCount: number;
  indexById: Map<string, number>;
};
```

Here `Float64Array` preserves binary64 representation compatible with JavaScript `number` on finite ranges. If switching to `Float32Array`, establish a numeric contract and tolerance because conversion introduces rounding.

### 17.1. Pack from Plain Data to Columns

```ts
function packParticles(
  source: readonly ParticleState[]
): ParticleSoA {
  const n = source.length;

  const output: ParticleSoA = {
    ids: [],
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    activeCount: n,
    indexById: new Map<string, number>()
  };

  for (let i = 0; i < n; i++) {
    const p = source[i];

    if (
      p.id.length === 0 ||
      output.indexById.has(p.id) ||
      !Number.isFinite(p.x) ||
      !Number.isFinite(p.y) ||
      !Number.isFinite(p.vx) ||
      !Number.isFinite(p.vy)
    ) {
      throw new Error("Invalid particle at " + i);
    }

    output.ids.push(p.id);
    output.indexById.set(p.id, i);
    output.x[i] = p.x;
    output.y[i] = p.y;
    output.vx[i] = p.vx;
    output.vy[i] = p.vy;
  }

  return output;
}
```

This snippet assumes normal plain records without getters causing side effects. In production, validate at boundaries and enforce data size/quotas before allocating large typed arrays.

### 17.2. Unpack Back to Snapshots for Legacy Consumers

```ts
function unpackParticles(
  data: ParticleSoA
): ParticleState[] {
  const n = data.activeCount;

  if (
    !Number.isSafeInteger(n) ||
    n < 0 ||
    n > data.ids.length ||
    n > data.x.length ||
    n > data.y.length ||
    n > data.vx.length ||
    n > data.vy.length
  ) {
    throw new Error("Invalid activeCount");
  }

  const result: ParticleState[] = [];

  for (let i = 0; i < n; i++) {
    result.push({
      id: data.ids[i],
      x: data.x[i],
      y: data.y[i],
      vx: data.vx[i],
      vy: data.vy[i]
    });
  }

  return result;
}
```

### 17.3. Columnar Loop

```ts
function advancePositions(
  data: ParticleSoA,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new RangeError("INVALID_DT");
  }

  for (let i = 0; i < data.activeCount; i++) {
    data.x[i] = data.x[i] + data.vx[i] * dt;
    data.y[i] = data.y[i] + data.vy[i] * dt;
  }
}
```

This function is an illustrative kernel and does not promise full-batch rollback if addition overflows to `Infinity` on the last element. If the legacy public API requires atomicity on arithmetic errors, precompute/validate all outputs before committing or use a different transaction strategy.

### 17.4. Sorting a Single Column Is an Identity Bug

```text
IDs = [P-1, P-2]
x   = [ 10,  20]

Sorting only x:
IDs = [P-1, P-2]
x   = [ 20,  10]  // Wrong ID-to-value mapping.
```

Counts and sums still match. When reordering, apply **the same permutation** across all columns and rebuild `indexById`. Verify data by ID, not merely by position.

### 17.5. Active Count Differs from Capacity

An SoA buffer with capacity 10,000 and `activeCount` 6,000 must iterate only `[0, 6000)`. Deleted slots can hold stale data. The facade must never return a snapshot from an inactive dense index or one belonging to a different handle.

## 18. ECS: Entity Handles as the Boundary Between Objects and Data

ECS separates entity identity, component data, and systems. A public facade can preserve `character.move` or `character.snapshot` while routing internally to an ECS world.

```mermaid
flowchart LR
  A["Public facade"] --> B["Stable handle + generation"]
  B --> C["ECS world"]
  C --> D["Position / Velocity columns"]
  C --> E["Inventory components"]
  F["Movement system"] --> D
  G["Snapshot adapter"] --> A
  G --> D
  G --> E
```

### 18.1. Generations Prevent Stale-Handle Bugs

```text
T1: A = (slot 12, generation 4)
T2: destroy A, slot 12 is freed
T3: B = (slot 12, generation 5)

A's handle cannot access B's components.
```

If only the slot index were stored, an old facade could "revive" under B's identity. That violates object reference contracts even if world entity counts look right.

### 18.2. Structural Changes and Archetypes

Adding `Velocity` to an entity may move a row from archetype A to B. Test:

- Entity ID remains intact.
- Existing components move along.
- A's count drops by 1, B's rises by 1, world total stays constant.
- Lookup indices and generations update.
- Old row views are invalidated per contract.
- Deferred commands have an explicit commit phase.

### 18.3. Not Every Object Should Become an Entity

Accounting orders with transactions, audits, and currency invariants often fit a repository + data functions better than ECS. ECS pays off when access patterns center on component sets and systems processing large numbers of entities.

## 19. Batch Processing, SIMD, and Compatibility

### 19.1. Item-by-Item vs. Batch Processing Have Different Error Semantics

Baseline:

```ts
for (const order of orders) {
  order.add(1);
}
```

If the third order is already cancelled, the baseline has already updated the first two orders before throwing. Switching to an atomic all-or-nothing batch changes observable behavior. Both policies can be valid, yet **they are not equivalent unless the contract changes**.

### 19.2. Partial Results Must Preserve Provenance

```ts
type BatchResult = Readonly<{
  updated: readonly {
    sourceIndex: number;
    value: OrderData;
  }[];
  errors: readonly {
    sourceIndex: number;
    message: string;
  }[];
}>;

function addBatchPartial(
  rows: readonly OrderData[],
  units: number
): BatchResult {
  const updated: {
    sourceIndex: number;
    value: OrderData;
  }[] = [];
  const errors: {
    sourceIndex: number;
    message: string;
  }[] = [];

  for (let i = 0; i < rows.length; i++) {
    try {
      updated.push({
        sourceIndex: i,
        value: addUnits(rows[i], units)
      });
    } catch (error) {
      errors.push({
        sourceIndex: i,
        message: error instanceof Error
          ? error.message
          : String(error)
      });
    }
  }

  return { updated, errors };
}
```

The new results live in memory and are not necessarily committed yet. If an atomic batch is required, validate and compute everything first, then commit in a transaction with revision/idempotency checks.

### 19.3. SIMD and Floating-Point Arithmetic

Vectorization can change floating-point addition order. Where the domain permits tolerance, test by ID with justified bounds across lengths `0, 1, w-1, w, w+1` for lane width `w`; always check tails, `activeCount`, and no out-of-bounds reads/writes.

Money, IDs, counts, and accepted/rejected events must be exact. Never use an `epsilon` that drops an entity or a minor currency unit.

### 19.4. Metrics to Measure

- Kernel-only: computation loop over prepared data.
- Boundary-inclusive: pack/unpack, facade, validation, allocations.
- End-to-end: request → response/commit, queues, DB/I/O, serialization.
- p50/p95/p99, throughput, CPU, GC, allocation rate, peak RSS, retained buffers.
- Small/large inputs, cold/warm caches, sorted/shuffled inputs, concurrency, backpressure.

Never compare a 2 ms SoA kernel against an entire 10 ms legacy pipeline and claim a 5x speedup.

## 20. Contract Tests and Differential Tests for Both Implementations

### 20.1. A Behavioral Interface for Tests

```ts
type OrderPublic = {
  readonly id: string;
  getQuantity(): number;
  add(units: number): void;
  cancel(): void;
  totalMinor(): bigint;
  snapshot(): OrderSnapshot;
  toJSON(): OrderWireV1;
};

type OrderFactory = (
  id: string,
  unitPriceMinor: bigint,
  quantity: number
) => OrderPublic;
```

### 20.2. Capturing Errors and State Across Identical Scenarios

```ts
function captureError(action: () => void) {
  try {
    action();
    return { threw: false, name: "", message: "" };
  } catch (error) {
    if (!(error instanceof Error)) {
      throw new Error("Unexpected thrown value");
    }

    return {
      threw: true,
      name: error.name,
      message: error.message
    };
  }
}

function runOrderScenario(factory: OrderFactory) {
  const order = factory("O-10", 2500n, 2);
  const first = order.snapshot();

  order.add(3);
  const afterAdd = order.snapshot();

  const invalid = captureError(() => order.add(0));
  const afterInvalid = order.snapshot();

  order.cancel();
  order.cancel();
  const afterCancel = order.snapshot();

  const cancelled = captureError(() => order.add(1));

  return {
    id: order.id,
    first,
    afterAdd,
    invalid,
    afterInvalid,
    afterCancel,
    cancelled,
    quantity: order.getQuantity(),
    total: order.totalMinor(),
    wire: order.toJSON(),
    serialized: JSON.stringify(order)
  };
}
```

### 20.3. Differential Testing Old vs. New

```ts
import test from "node:test";
import assert from "node:assert/strict";

test("Order public behavior preserved", () => {
  const legacy = runOrderScenario(
    (id, price, qty) => new LegacyOrder(id, price, qty)
  );
  const migrated = runOrderScenario(
    (id, price, qty) => new Order(id, price, qty)
  );

  assert.deepEqual(migrated, legacy);
});
```

Both implementations might share a buggy helper, so add **hand-calculated fixtures** as well.

### 20.4. Golden Test for Money and Snapshots

```ts
test("total, snapshot, JSON remain stable", () => {
  const order = new Order("O-1", 2500n, 2);
  const oldSnapshot = order.snapshot();

  order.add(3);

  assert.equal(order.getQuantity(), 5);
  assert.equal(order.totalMinor(), 12500n);
  assert.equal(oldSnapshot.quantity, 2);
  assert.equal(Object.isFrozen(oldSnapshot), true);

  assert.deepEqual(order.toJSON(), {
    schemaVersion: 1,
    id: "O-1",
    unitPriceMinor: "2500",
    quantity: 5,
    status: "OPEN"
  });
});
```

### 20.5. Testing Errors and No Partial Commit

```ts
test("invalid mutation leaves state untouched", () => {
  const order = new Order("O-2", 1n, 2);

  assert.throws(
    () => order.add(0),
    { name: "RangeError", message: "INVALID_UNITS" }
  );
  assert.equal(order.getQuantity(), 2);

  assert.throws(
    () => order.add(Number.MAX_SAFE_INTEGER),
    { name: "RangeError", message: "QUANTITY_OVERFLOW" }
  );
  assert.equal(order.getQuantity(), 2);

  order.cancel();

  assert.throws(
    () => order.add(0),
    { name: "Error", message: "ORDER_CANCELLED" }
  );
});
```

### 20.6. Testing Identity with Two Facades Sharing a Business ID

```ts
test("same id does not alias independent instances", () => {
  const a = new Order("O-X", 10n, 1);
  const b = new Order("O-X", 10n, 1);

  a.add(4);

  assert.equal(a.getQuantity(), 5);
  assert.equal(b.getQuantity(), 1);
  assert.notStrictEqual(a, b);
});
```

If the original public contract required globally unique IDs, test rejecting duplicates instead of testing independence. This example follows the contract in section 6.

## 21. Property-Based, Metamorphic, and Fault Tests

A single test with `quantity=2` and `add(3)` does not cover limits, aliasing, or cancellation states.

### 21.1. Properties of `Order`

For valid, non-overflowing inputs:

\[
q_{\mathrm{after}} = q_{\mathrm{before}} + u
\]

\[
total_{\mathrm{after}} =
q_{\mathrm{after}} \times unitPriceMinor
\]

Other invariants:

- `id` never changes across mutations.
- `cancel` is idempotent; after cancellation, `add` never modifies state.
- If `add` throws `RangeError`, snapshots before and after are equal.
- Two distinct object identities never share state under the example contract.
- `decode(encode(snapshot))` preserves every meaningful field.
- Sorting/packing/unpacking never misaligns values by ID.
- Public JSON version is independent of internal layout.

### 21.2. Seeded Fixture Generator

```ts
function seededRandom(seed: number) {
  let state = seed >>> 0;

  return () => {
    state = (
      Math.imul(1664525, state) + 1013904223
    ) >>> 0;

    return state / 4294967296;
  };
}

function randomInt(
  random: () => number,
  min: number,
  max: number
): number {
  return min + Math.floor(
    random() * (max - min + 1)
  );
}
```

This generator is only for reproducible tests, not security. On test failure, record the seed and the failing sequence of operations.

### 21.3. Multi-Step Differential Tests

```ts
test("legacy and facade agree on generated steps", () => {
  for (let seed = 0; seed < 100; seed++) {
    const random = seededRandom(seed);
    const id = "O-" + seed;
    const price = BigInt(randomInt(random, 0, 100000));
    const qty = randomInt(random, 1, 100);

    const legacy = new LegacyOrder(id, price, qty);
    const migrated = new Order(id, price, qty);

    const updates = randomInt(random, 1, 20);

    for (let i = 0; i < updates; i++) {
      const units = randomInt(random, 1, 100);
      legacy.add(units);
      migrated.add(units);

      assert.deepEqual(
        migrated.snapshot(), legacy.snapshot()
      );
    }

    legacy.cancel();
    migrated.cancel();

    assert.deepEqual(
      migrated.toJSON(), legacy.toJSON()
    );
  }
});
```

This test does not simulate DB concurrency or async side effects. Those boundaries require dedicated integration and fault tests.

### 21.4. Testing Boundary Values

| Category | Cases |
| --- | --- |
| Constructor | Empty ID, ID > 64 chars, whitespace, `quantity=0` |
| Numeric | Negative price, non-integer quantity, `NaN`/`Infinity`, `MAX_SAFE_INTEGER` |
| Overflow | `q+units` exceeding safe integer domain |
| State | Double cancel, `add` after `cancel` |
| Identity | Two instances sharing an ID, two references to the same instance |
| Snapshot | Mutation after capture, nested values if any |
| Serialization | BigInt decimal string, field order if canonical, unknown version |
| Batch | N=0, 1, exact multiples and non-multiples of chunk size |
| SoA | Duplicate IDs, empty, reorder, `activeCount` < capacity |
| ECS | Spawn/destroy/reuse, stale generation, component migration |
| Async | Lost update, failure after commit before ACK, premature buffer reuse |

### 21.5. Metamorphic Relations

If a process only reorders data without altering content, per-ID outputs must stay unchanged. If a chunk is split into two chunks for a stateless operation permitted by the domain contract, merged results must be equivalent. If the process is partial/first-wins or has conflicts/side effects, do not apply those properties mechanically.

### 21.6. Mutation Testing

Deliberately break the implementation:

- Remove the `cancel` check.
- Convert `total` to `Number`.
- Allow `quantity` overflow.
- Return a mutable record instead of a snapshot.
- Key the `Map` by business ID.
- Sort only one SoA column.
- Drop the loop tail.
- Reuse a slot without incrementing generation.

The test suite must fail accordingly. If everything still passes, the correctness gate has gaps.

## 22. Contracts Beyond the Class: HTTP, JSON, SDK, Events, and Caches

An application may have consumers that never import the TypeScript class directly.

| Boundary | Observable Contract | How to Verify |
| --- | --- | --- |
| SDK | Constructors, methods, prototypes, errors | Runtime contract tests |
| HTTP API | Paths, status codes, response schemas, auth | Provider/consumer tests |
| Serialization | Field names, versions, precision, optionality | Golden fixtures, round-trips |
| Event bus | Event types, IDs, ordering, retries | Compatibility matrix |
| Database | Primary keys, revisions, isolation | Migration/integration tests |
| Cache | Key namespaces, TTLs, value schemas | Old/new decode tests |
| Mobile offline | Legacy payloads and conflict policy | Replay tests |
| Batch export | Cardinality, stable identity, checksums | Reconciliation |

### 22.1. Never Replace Public JSON with Internal SoA

Even if the internal store switches to five columns, the public API can still emit:

```json
{
  "schemaVersion": 1,
  "id": "O-10",
  "unitPriceMinor": "2500",
  "quantity": 5,
  "status": "OPEN"
}
```

Codecs/DTOs are boundary adapters. Clients do not need to know about dense row indices or ECS archetypes.

### 22.2. Public `instanceof` and Reflection

If a library exports a class, a facade class keeping the export and methods is safer than replacing it with plain objects whenever consumers rely on `instanceof`. Still, `Object.keys`, `Object.getOwnPropertyDescriptors`, getters, prototype methods, or subclassing may be affected. Inventory actual usage and test each contract rather than assuming matching method names suffice.

### 22.3. Consumer Version Compatibility

An internal v2 server release may still serve wire v1 to v1 SDKs. Do not conflate application version, DB schema version, event schema version, and internal layout. Sunsetting and deprecation need their own plans.

### 22.4. Stable Errors and Telemetry

If the old API returned HTTP 409 for concurrency conflicts, the new facade must not silently return 200 and overwrite values. Likewise, if validation errors must occur before I/O, deferring them to a background task breaks caller behavior and complicates monitoring.

## 23. Benchmarking Under an Equivalent Contract

The initial goal is separating data to improve design; performance gains must be **measured**, not inferred from code style.

### 23.1. Paths to Compare

```text
Legacy:
  parse → validate → construct objects
  → object methods → serialize → commit

Facade + data:
  parse → validate → create data
  → store/facade lookup → operations
  → serialize → commit

Facade + SoA:
  parse → validate → pack columns
  → systems/loops → unpack DTO
  → serialize → commit
```

Measuring only the SoA kernel omits packing/unpacking. For requests with only a few items, conversion overhead can outweigh any kernel speedup.

### 23.2. Metrics and Workloads

- Throughput in records/s and ops/s at target concurrency.
- End-to-end p50/p95/p99 latency.
- CPU/event, allocation bytes/event, GC pauses.
- Peak RSS/heap/external buffers, retained views.
- Bytes copied/packed/unpacked and working set size.
- Error rate, conflicts/retries, identity mismatches.
- Sizes 0, 1, 16, 17, 128, 129, 1,000, 100,000 rows.
- Cold vs. warm cache, skewed data, dense vs. sparse component sets.
- Soak tests for memory retention and queue backlogs.

### 23.3. Evaluation Rules

Compare only candidates that **have already passed the correctness gate**. A speedup achieved by skipping validation, switching money to `Float32`, or dropping two tail items is not equivalent.

When differences are within noise, do not declare victory. Record runtime/hardware/seeds, warm-up, multiple samples, and uncertainty under test conditions.

### 23.4. Amdahl

If a hot loop accounts for 10% of total latency and is sped up by 5x, theoretical total time drops by about 8% with everything else constant. Overhead from layout conversion can shrink or eliminate that gain.

### 23.5. Memory Is Not Just Allocation Count

A `WeakMap`, store `Map`, pool, or cache may cut allocations while increasing retained memory. An 8-byte view can pin a 64 MiB backing buffer while still referenced. Do not judge solely by allocated objects; measure peak memory, lifetimes, and concurrency.

## 24. Maintenance Cost and Sensible Stopping Points

Moving data out of objects can clarify code, yet adds moving parts:

- Facade/proxy adapters.
- Data types/validation.
- Repository/Store ownership.
- Mapping between handles and stable IDs.
- Migrations/compatibility layers.
- Tests for old/new implementations.
- Metrics/feature flags/rollback logic.

### 24.1. Example: Cost of Adding One Field

Adding `discountMinor` touches:

1. Domain semantics and validation.
2. `OrderData` and pure operations.
3. Public methods/snapshots if the contract expands.
4. DTO versioning and v1/v2 decoders.
5. Database migrations/backfills.
6. If SoA: adding columns, grow logic, swap-remove, pack/unpack.
7. Cache/event schemas.
8. Differential/property tests and performance fixtures.

With a plain data store, step 6 may not exist. That is why separating data and changing layout are two distinct decisions.

### 24.2. When to Stop at Facade + Plain Data

- The public API is kept stable.
- Business rules have become testable.
- Bottlenecks are not in object allocations or cache locality.
- Workloads are mostly small and I/O-bound.
- Simple structures already meet SLOs and memory budgets.

You do not need ECS or SIMD to prove you are doing DOP.

### 24.3. When to Invest in SoA/ECS

- Hot paths genuinely scan many entities/columns.
- Data is reused across multiple systems.
- Speedup accounts for pack/unpack and concurrency costs.
- Precision, identity, and lifecycle are tested.
- The team has clear ownership and can debug/roll back.
- Schema-change overhead is justified by measured gains.

### 24.4. Keep Reference Implementations for Tests, Not Forever in Production

The legacy implementation can remain a test oracle after cutover. Running two production code paths indefinitely increases schema, feature-flag, QA, and incident-response costs. Set a date/gate to remove old code once rollback is no longer needed.

## 25. Controlled Rollout

### 25.1. Preparation

1. Freeze contracts and golden fixtures.
2. Extract operations and write tests.
3. Deploy facade to staging.
4. Reconcile data by ID, money, status, and error policies.
5. Profile end-to-end latency, peak memory, and concurrency.
6. Prepare flags/canary/fallback and runbooks.
7. Verify DB/event/client versions independently of code releases.

### 25.2. Shadow Compute, Never Shadow Side Effects

Run both legacy and candidate on **the exact same snapshot** to compare results, while allowing only one path to commit to the DB or emit events.

```text
Request / canonical input
      |
      +--> Legacy computes result --> approved output
      |
      +--> Candidate computes result --> compare only
```

Running shadow twice increases CPU/memory load. If the legacy method contains internal I/O, isolate or stub side effects so nothing writes twice.

### 25.3. Canary

Route a small portion of traffic to the new facade/data store. Monitor:

- Mismatches in results/snapshots by stable ID.
- Error names/codes, HTTP statuses, and timing.
- Duplicate/omitted events and retries.
- p95/p99 latency and CPU.
- Allocations, GC, peak RSS.
- DB locks/replica lag if storage schemas also changed.
- Lifetime bugs surfacing on long-running requests.

### 25.4. Go/No-Go and Kill Switch

Never ramp traffic if correctness mismatches or hard memory/SLO limits fail. A kill switch works only if newly written data **remains readable by legacy code**. If the candidate wrote a schema old code cannot read, use forward-fix or a migration/restore plan.

### 25.5. Contract/Drop Legacy Safely

Verify no legacy writers, legacy readers, or undecodable message/snapshot versions remain; backfill satisfies invariants; and the rollback window has closed before removing old fields/adapters. Never delete the fallback path on the same day a stateful canary opens.

## 26. Rollback and Data Recovery Plans

### 26.1. Code Rollback Differs from Data Rollback

If the new implementation swaps only an in-memory Store and emits the exact old schema, rolling back the release can be simple. If DB tables, IDs, numeric units, or serialized event formats changed simultaneously, old code may fail to read new data.

### 26.2. Phased Fallback Paths

| Phase | Expected Rollback | Constraint |
| --- | --- | --- |
| Pure function extraction | Revert to legacy logic | No data schema changes |
| Facade/WeakMap | Revert to legacy class | In-memory state must handle restarts |
| Internal SoA | Disable new hot path | Snapshots/adapters remain compatible |
| DB expand | Disable new code, keep new columns | Do not drop old fields |
| Dual-write/backfill | Keep reading old until consistency gate | Coordinate old/new writers |
| Read cutover | Switch reads back to old if synced | Feature flags and data invariants |
| Contract/drop old | Code rollback may be impossible | Dedicated forward-fix/restore/migration |

### 26.3. Snapshots/Revisions When Migrating Live Data

If a backfill reads an old record and writes a new record while the application mutates it concurrently, newer updates can be overwritten. Use revisions/transactions, write barriers, cursors/checkpoints, and idempotent backfills. Measure mismatched records after migration rather than merely counting rows scanned.

### 26.4. Irreversible Mistakes

If `bigint` is replaced with `Float32` and rounded, no down-migration can reliably recover the original monetary values. If entity IDs lose generations, handles cannot always be reconstructed from indices. That is why precision and identity belong in the pre-rollout correctness gate.

## 27. Anti-Patterns to Avoid

| Anti-Pattern | Failure Mode | Replacement |
| --- | --- | --- |
| Replacing a public class with a DTO and claiming equivalence | Breaks `instanceof`, methods, errors | Facade preserving contract or versioned API |
| Moving state to a `Map` by ID when objects are independent | Merges two instances' state | Stable object handles/identity policy |
| Global `Map` with no cleanup | Unbounded memory retention | Explicit owner/lifecycle, `WeakMap` where suitable |
| Returning a mutable record as a snapshot | Callers mutate storage bypassing validation | Snapshot copies / immutable boundaries |
| Changing sync methods to deferred batches | Breaks read-your-writes | Overlay / commit barrier / new API version |
| Dropping validation for speed | Changes semantics, leaks bad data | Runtime decoder + contract tests |
| Switching money from `BigInt` to `Float32` | Loses precision | Exact integer representation |
| Sorting one SoA column alone | Misaligns ID/value mapping | Apply shared permutation to all columns |
| Omitting generation on ECS slot reuse | Stale handles read new entities | Index + generation handles |
| Writing DB and events without a transaction protocol | Partial commits / duplicate events | Transactions / outbox / idempotency |
| Reading new fields while old writers write only old fields | Reads stale data | Writer barrier / backfill / read gate |
| Comparing kernel-only while ignoring pack cost | Reports illusory speedups | Measure boundary-inclusive / E2E |
| Testing only happy paths | Misses cancel, overflow, rollback | Golden/differential/edge tests |
| Moving everything to ECS without profiling | Unnecessary complexity | Choose by access pattern |
| Dropping old fields as soon as v2 code ships | Breaks old readers/rollback | Expand–migrate–contract |
| Adding pooling without ownership | Races / stale buffers | Explicit leases / lifetimes |
| Running shadow I/O twice | Duplicate side effects | Compute-only shadow |
| Checking only counts/totals without matching IDs | Hides missing/duplicate items | Per-ID equality |

## 28. Decision Scenarios

### 28.1. A REST API at 20 Requests/Second

Each request creates an order, checks total price, and writes to the DB; profiling shows:

- DB/I/O dominates latency.
- Object logic takes tiny time.
- Record count per request is small.
- API and tests are stable.

**Reasoned choice:** extract pure validation/business logic for testability if helpful, yet there is no compelling reason to move data to SoA/ECS. Keep classes or a facade + plain data. Prioritize DB queries, indexes, or I/O pipelining if profiling points there.

### 28.2. A Simulation with 200,000 Entities

Every frame updates `Position`/`Velocity` for most entities; profiling shows heavy cache misses and object allocations. Several systems read the same `Position` data.

**Reasoned choice:** test ECS/SoA for numeric columns while preserving external facades/adapters; evaluate conversion cost, state lifetimes, cache locality, and SIMD. Benchmark across multiple frames, component combinations, active counts, and structural changes; retain a scalar reference to compare per-ID outputs.

### 28.3. A Publicly Released SDK

An SDK exposes `new Order`, and clients rely on `instanceof Order`, `snapshot`, and `JSON.stringify`. Internally, the team wants to extract business data to share rules with a batch service.

**Reasoned choice:** keep the public class facade and `toJSON`, migrating state to an object-identity Store first. Add compatibility tests for runtime prototypes, errors, identity, and snapshots. If transitioning the SDK to plain DTOs, plan a separate major version and deprecation schedule.

### 28.4. An Event-Processing Queue with Retries

A legacy object method wrote to the DB and emitted events. After migrating to pure operations + an event system, workers begin retrying concurrently.

**Risk:** computed values are right, yet events may fire twice or state may be partially written.

**Reasoned choice:** place transaction boundaries in the application layer, attach per-event idempotency keys, use a transactional outbox if needed, ACK only after commit; test crashes occurring after commit and before ACK.

### 28.5. Live Storage Migration Across Releases

The DB adds new tables/fields while v1 and v2 code run simultaneously. V1 writers write only the old schema.

**Risk:** v2 readers preferring new fields read stale values; rollback cannot read newly written data.

**Reasoned choice:** expand schema, run v2 in compatibility mode, establish a writer barrier, backfill and reconcile, cut over reads, enforce a reader barrier, then contract. Never break schema contracts alongside an object/layout refactor.

### 28.6. When Are Two Implementations "Equivalent" Yet Different in Performance?

A class-based version and a facade-based version may:

- Return identical outputs and errors.
- Differ in allocations, cache locality, and GC.
- Differ in retained memory due to store ownership.
- Differ in p99 under high concurrency.
- Differ in effort to add a field.

After passing the correctness gate, decisions rest on **workload, SLOs, memory budgets, and maintenance cost**, not on "OOP" vs. "DOP" preference.

## 29. Practice Exercises

### Exercise 1 — Contract Inventory

An SDK exposes a `Session` class with a constructor, `start()`, `stop()`, `getStatus()`, and `toJSON()`. List at least eight contract items to verify before moving state into a repository.

### Exercise 2 — Preserving Constructors and Prototypes

Why can replacing `new Order(...)` with an object literal `{id, add(){...}}` break clients even if method names match? Give two compatible migration approaches.

### Exercise 3 — Two Objects with the Same ID

Two instances created via `new Order("O-1",...)` do not share state in legacy code. A refactor introduces a global `Map<orderId, OrderData>`. Analyze the bug and propose a different storage key.

### Exercise 4 — State Mutated Outside the Validator

A facade returns a raw object from the repository via `snapshot()`. A caller sets `snapshot.quantity=999`. Explain the violation and how to fix it.

### Exercise 5 — Synchronous vs. Async

Legacy `add(3)` is synchronous, so calling `getQuantity()` right afterward must observe the new count. The new implementation enqueues commands to a worker for later execution. Does this preserve the contract? Propose two solutions.

### Exercise 6 — Overflow and Error Precedence

An `Order` is already cancelled, and a caller invokes `add(0)`. Under this lesson's contract, which error must be raised? What goes wrong if the store update writes quantity before checking overflow?

### Exercise 7 — BigInt and JSON

`unitPriceMinor` is a `bigint`, while the SDK emits JSON to clients. Design a v1 schema that avoids precision loss, a safe decoder, and a round-trip test.

### Exercise 8 — `WeakMap` or `Map`?

A public class has no `dispose` method and creates many short-lived instances. What happens if all state moves to `Map<symbol, Data>` without deleting entries? When is `WeakMap` suitable and when is it insufficient?

### Exercise 9 — Sorting SoA

A store holds IDs `[A, B]` and `x` `[10, 20]`. An optimization sorts only `x` to `[20, 10]`. Why do count and total `x` miss the bug? Which test catches it?

### Exercise 10 — ECS Generations

Entity A holds handle `(slot=7, generation=4)`. After destruction, B reuses slot 7. If the facade stores only the slot index, what bug occurs? State the invariants and required tests.

### Exercise 11 — Partial vs. Atomic Batches

Three orders are processed sequentially; the third is already cancelled so `add` throws. The baseline loop may have already updated the first two orders. An optimized version chooses all-or-nothing. Are the two equivalent? When is this change valid?

### Exercise 12 — Concurrent v1/v2 Schemas

Writer v1 writes only `quantity`. Writer v2 writes both `quantity` and `item_count`. Reader v2 prefers `item_count ?? quantity`. Show a scenario that returns stale data and propose safe migration phases.

### Exercise 13 — Outbox and Retries

A business operation commits to the DB but fails to publish its event due to a network error. Once pure functions are moved out of the class, what components must the team add to preserve the side-effect contract?

### Exercise 14 — Contract Test Harness

Design a test executing `constructor → add → invalid add → cancel → add after cancel → snapshot → toJSON` on both legacy and facade. Which fields and exceptions must be compared?

### Exercise 15 — Choosing Optimization Level

A service has 95% of requests under 50 records, with DB taking 80% of latency. A proposed SoA + SIMD kernel is 3x faster, yet pack/unpack raises overall p95. What should you decide and what measurements are needed?

### Exercise 16 — Field Maintenance Cost

An SoA system holds `Position`, `Velocity`, and `Inventory`. When adding a `z` field, what places must be updated to keep IDs aligned and avoid breaking v1 serialization? What is the trade-off compared to a plain data representation?

### Exercise 17 — Mutation in Nested Snapshots

A snapshot has `items: Item[]`. `Object.freeze(snapshot)` is called without copying/freezing `items`. A caller mutates `items[0].quantity`. Explain why `Readonly` and shallow freezing are insufficient.

### Exercise 18 — Rollback Decision

V2 code stopped reading an old column and dropped the column queried by v1 code. After an incident, the team wants to roll containers back to v1. Is it safe? What recovery options exist?

<details>
<summary>Answer Hints</summary>

**Exercise 1.** Constructor signatures/defaults, method names/returns, errors and error timing, state transitions, idempotency, snapshot vs. live view, identity/references, ordering, JSON schema, side effects, async/reentrancy, and lifecycle.

**Exercise 2.** Plain objects have different prototypes/constructors; `instanceof`, subclassing, and reflection can fail. Keep a class facade preserving the old API, or ship a new major-version API with an adapter/deprecation window.

**Exercise 3.** Keying a Map by business ID merges both states so updates to A mutate B. Use `WeakMap<Facade, Data>` if each object owns its state, or unique opaque handles per instance; if the domain requires unique IDs, run an explicit contract migration.

**Exercise 4.** Callers mutate store data bypassing validation, breaking encapsulation and invariants. Return an isolated snapshot value; copy/deep-copy or use immutable structures for nested data; never return raw mutable records.

**Exercise 5.** Does not preserve the contract because `getQuantity` can read stale values. Commit local state synchronously before enqueuing I/O with explicit consistency semantics, or version the API as async; to preserve the legacy contract, read-your-writes must hold.

**Exercise 6.** By status-first precedence, throw `Error("ORDER_CANCELLED")` before validating `units`. Updates must compute and validate before committing; if overflow throws, old quantity stays unchanged.

**Exercise 7.** Encode `unitPriceMinor` as a decimal string alongside `schemaVersion`; decoders take `unknown`, validate format, length, and range/units before calling `BigInt`, then assert all fields on round-trip. Never cast `BigInt` to a JSON number when precision could be lost.

**Exercise 8.** A strong Map retains every record forever, causing a memory leak. `WeakMap` fits state tied to object lifetimes without enumeration; it is insufficient for global batch scans since it is not enumerable and GC cannot drive business cleanup.

**Exercise 9.** Count, ID set, and sum of `x` stay identical, yet A→20 and B→10 is wrong. Compare snapshots by stable ID or apply one shared permutation across all columns and update `indexById`.

**Exercise 10.** Facade A can read B's components via slot reuse. Store generations and check them on every access; test destruction, stale handles, spawning B, component cleanup, and membership/counts.

**Exercise 11.** Not equivalent: baseline partial mutations differ from atomic rollback. Change this only if the public contract allows it or via a new API version with consumer agreement and updated tests.

**Exercise 12.** Writer v1 updates `quantity` without updating `item_count`, leaving the non-null new field stale. Keep reading old during the mixed-writer phase; after writer v1 exits, backfill + pass consistency gate → flip reads to new; drop old only after old readers and rollback dependencies expire.

**Exercise 13.** Define transaction boundaries in the application layer, write to an outbox atomically with the state change, run a retrying dispatcher, enforce consumer idempotency, and ACK/receipt after commit. Pure operations compute state and intent without hidden I/O.

**Exercise 14.** Compare before/after snapshots, counts, status, amounts, BigInt values, error classes/messages/timing, `toJSON` property types/versions, identity, no partial commits, and cancel idempotency. Add golden values so both implementations cannot share the same wrong answer.

**Exercise 15.** Do not adopt SoA/SIMD yet because overall p95 worsened and DB is the bottleneck; re-profile the full path, measure conversion, memory, p99, concurrency, and gains on large requests. Keep plain data and optimize DB calls first.

**Exercise 16.** Update component schemas, allocation/growth, move/swap-remove, serialization adapters, snapshots, index mappings, versioning, `activeCount` tests, per-ID value tests, and workload benchmarks. Plain data is easier to evolve, though potentially less cache-local for bulk scans.

**Exercise 17.** `Object.freeze` only locks top-level properties of the snapshot object; the `items` array reference and `Item` objects remain mutable unless copied/frozen. Return deep snapshots or immutable value semantics; `Readonly` is primarily compile-time.

**Exercise 18.** Unsafe: v1 queries a column that no longer exists. Use a forward-fix or restore/migrate schema and data from verified backups/checkpoints; use expand–migrate–contract and honor the rollback window before dropping columns.

</details>

## 30. Safe Data-Separation Implementation Checklist

### 30.1. Contracts

- [ ] Inventoried public constructors, methods, fields, and overloads.
- [ ] Distinguished object identity, business IDs, and handles.
- [ ] Defined schemas/DTOs, numeric types, and error policies.
- [ ] Defined sync/async, ordering, and side-effect contracts.
- [ ] Specified snapshot vs. live-view rules and mutation rights.
- [ ] Checked whether consumers use `instanceof`, reflection, or subclassing.
- [ ] Surveyed caches, queues, DBs, SDKs, and offline clients.

### 30.2. Implementation Design

- [ ] Pure business operations separated from I/O where appropriate.
- [ ] Data store has an owner, lifecycle, and resource bounds.
- [ ] Facade preserves external API, runtime return types, and errors.
- [ ] Does not merge objects by ID contrary to the legacy contract.
- [ ] Does not leak mutable internal data through snapshots.
- [ ] Transaction/concurrency/idempotency boundaries established.
- [ ] If SoA: `activeCount`, ID→index mapping, and precision verified.
- [ ] If ECS: generations, structural changes, and stale handles verified.
- [ ] If batch/SIMD: tails, error semantics, and ordering tested.

### 30.3. Testing

- [ ] Hand-calculated golden fixtures exist.
- [ ] Differential tests legacy↔new across identical scenarios exist.
- [ ] Tests cover invalid inputs, overflow, cancel, and duplicate IDs.
- [ ] Tests cover snapshot immutability and JSON round-trips.
- [ ] Property/metamorphic tests use reproducible seeds.
- [ ] Integration tests cover DB/queue retries and commits.
- [ ] Mixed-version client/data compatibility tests exist.
- [ ] Negative/mutation tests prove the correctness gate catches defects.

### 30.4. Measurement and Operations

- [ ] Profiler confirms the hot path needs optimization.
- [ ] Measured kernel-only and end-to-end including pack/unpack.
- [ ] Measured p95/p99, throughput, allocations/GC, and peak memory.
- [ ] Accounted for maintenance cost of adding fields/schemas.
- [ ] Canary/shadow never doubles side effects.
- [ ] Feature flags, kill switch, and data-safe rollback ready.
- [ ] Gates enforce backfill completion and writer/reader transitions.
- [ ] Legacy paths removed only after zero dependencies remain.

## 31. Glossary and Conclusion

- **External contract:** commitments observable by callers/consumers outside the boundary.
- **Facade:** an object/API maintaining the public surface while delegating calls to an internal implementation.
- **Adapter:** converts between two contracts/representations without exposing the far side's structure to consumers.
- **Anti-corruption layer:** a boundary preventing one system's domain/schema semantics from leaking into another.
- **Plain data:** data structured as records/columns with explicit schemas and lifecycles, separated from orchestration methods.
- **Pure function:** a function with no side effects that returns results determined by its inputs per contract.
- **Store/Repository:** the component owning and mediating access to state.
- **Object identity:** the identity of a specific instance/reference.
- **Business identity:** a domain key such as `orderId`, distinct from object identity.
- **Opaque handle:** a reference token preventing callers from relying on internal indices.
- **Generation:** a slot version counter used to detect stale handles after reuse.
- **Encapsulation:** controlling read/write access to data behind an explicit boundary.
- **Aliasing:** multiple references pointing to the same data region, affecting mutation visibility.
- **Snapshot:** a value representing state at a point in time, not a live view.
- **Live view:** a reference sharing storage data, governed by lifetime/ownership policies.
- **Read-your-writes:** after a successful write, subsequent reads by the caller observe that write within contract scope.
- **Atomicity:** a change or group of changes committing or rolling back together at a defined boundary.
- **Idempotency:** retries do not duplicate a business effect.
- **Outbox:** persisting event-emission intent inside the same transaction as the data change.
- **AoS:** Array of Structures, storing each entity as its own record.
- **SoA:** Structure of Arrays, storing data by column.
- **ECS:** Entity–Component–System, separating identities, components, and processing systems.
- **SIMD:** Single Instruction, Multiple Data, operating across multiple numeric lanes.
- **Correctness gate:** the invariants and contract tests that must pass before comparing performance.
- **Differential testing:** comparing behavior between legacy and new implementations on identical inputs.
- **Expand–migrate–contract:** a multi-phase compatible schema evolution strategy.
- **Canary/shadow:** testing a new implementation on limited traffic or computing in parallel without committing.
- **Rollback/forward-fix:** reverting to a safe system state or patching forward once data formats have changed.
- **TCO:** Total Cost of Ownership, encompassing build, maintenance, and operational costs.

**Conclusion:** Separating data from objects in Data-Oriented Programming does not mean breaking established APIs. The safe path is **specifying the external contract first**, extracting business rules into testable operations, moving state to a Store with clear ownership and lifecycle, and retaining a facade or adapter to preserve constructors, methods, identity, errors, snapshots, serialization, and side effects. SoA/ECS/batching/SIMD are follow-up optimizations justified only when workloads prove their value. A migration succeeds when **correctness**, compatibility, memory budgets, end-to-end performance, and maintainability/rollback are all verified—not merely when the new code looks more "data-oriented."
