# Combining Immutability at Boundaries with Mutable Data Regions of Clear Ownership

> **Chapter:** Immutability  
> **Module:** DATA_ORIENTED_PROGRAMMING

In **Data-Oriented Programming (DOP)**, data should have easy-to-understand contracts, transformations should be expressed explicitly, and mutable state should stay within controlled scope. However, if a task must update millions of elements, making a full copy after every small change can cause heavy memory allocations and degrade performance.

The pragmatic solution is to **keep data immutable at shared boundaries** and **allow in-place mutation inside data regions with a single clear owner**. External components then observe stable values; inside each computation, the program can still leverage contiguous arrays, batch loops, and memory-optimization techniques.

This lesson explains when immutability is needed, who has write permission to data, how ownership is transferred, how to publish results safely, and how to combine ease of reasoning with the performance of Data-Oriented Design (DOD). This concept does not require banning every variable assignment or memory modification.

## 1. Learning Objectives

After studying this, you will be able to:

1. Distinguish **contract immutability** from physical mutability of a memory region.
2. Identify "boundaries" between APIs, modules, tasks, threads, processes, and storage; choose where stable snapshots are needed.
3. Recognize **aliasing** bugs: multiple references sharing write access to the same data.
4. Design the workflow **validate inputs → acquire ownership of working data → update locally → verify results → publish new snapshot**.
5. Write a multi-record update with an immutable interface while using a mutable `Map` or `TypedArray` internally.
6. Distinguish immutability from concurrency safety, transaction atomicity, and update contention control.
7. Explain trade-offs involving copying, structural sharing, cache, SoA, ECS, batch processing, and SIMD.

## 2. An Illustrative Problem: Batch Inventory Update

Suppose a service stores an inventory snapshot:

```json
{
  "version": 7,
  "rows": [
    { "sku": "BOOK-1", "available": 10 },
    { "sku": "PEN-2", "available": 4 }
  ]
}
```

A business command requests shipping three books and receiving two more pens. The expected result is:

```json
{
  "version": 8,
  "rows": [
    { "sku": "BOOK-1", "available": 7 },
    { "sku": "PEN-2", "available": 6 }
  ]
}
```

The system wants to satisfy these needs simultaneously:

- Readers of snapshot version 7 **do not unexpectedly see quantities changing** while running a report.
- If the second command in a batch fails, do not leave **half a batch applied** in a shared object.
- The batch execution part can use a lookup map or numeric arrays to update efficiently, without creating a snapshot after every line.
- Once the result is published, receiving components cannot arbitrarily mutate data and alter other places.
- If two concurrent requests update the same record in the database, version conflicts must be detected.

The key is distinguishing **published state** from an **unpublished working region**.

```mermaid
flowchart LR
    A["Snapshot V7 (read, shared)"] --> B["Create private workspace"]
    B --> C["Update in place inside workspace"]
    C --> D{"All invariants hold?"}
    D -->|No| E["Discard workspace; report error"]
    D -->|Yes| F["Package snapshot V8"]
    F --> G["Write with version check / publish"]
    G --> H["Snapshot V8 (read, shared)"]
```

This diagram places *mutation* in the middle step, where data is owned by exactly one task. The initial and final steps exchange data via stable contracts.

## 3. What Exactly Does Immutability at Boundaries Mean?

A **boundary** is where one component hands data to another component. Some typical boundaries:

| Boundary | Example | Why a stable contract is needed |
| --- | --- | --- |
| Function / module | Pricing function returns a `PriceQuote` | Callers must not mutate the result and cause another module to see unexpected changes. |
| HTTP / RPC | Server returns order JSON | Client and server do not share in-memory object references; stable structure and semantics are needed. |
| Event queue | `OrderPaid` is emitted to multiple consumers | A published event should describe a fact that happened and carry a contract version. |
| Across tasks | One worker hands calculation results to another worker | Avoid two tasks owning unsynchronized write access. |
| Cache / snapshot | Multiple requests use the current configuration | Readers must see a consistent version throughout processing based on that snapshot. |
| Data store | A transaction creates a new version | Correctness must be guaranteed under errors or concurrent updates. |

"Immutability" at a boundary can be enforced in several ways:

1. **Copy data on input or output:** each side has its own memory region and cannot modify the other's data through the same reference.
2. **Freeze the shared structure:** direct write operations are blocked at runtime, provided the freeze layer covers all values needing protection.
3. **Provide only a read-only interface:** types or the language prevent recipients from gaining write access; watch for runtime enforcement if type-bypassing is possible.
4. **Transfer ownership instead of copying:** the sender hands over data and **stops accessing the transferred region**.
5. **Share versioned immutable snapshots:** multiple parties keep unchanged parts together, while each modification creates a new version.

The goal is **no hidden write path breaking the contract that readers rely on**. Do not equate this goal with saying no byte in computer memory may ever change.

## 4. Why Can Shared References Cause Bugs?

### 4.1. One object, multiple reference holders

```typescript
type Item = {
  sku: string;
  available: number;
};

const rows: Item[] = [{ sku: "BOOK-1", available: 10 }];
const forReport = rows;
const forCheckout = rows;

forCheckout[0].available -= 3;

console.log(forReport[0].available); // 7
```

Both `forReport` and `forCheckout` point to the same array and inner object. The report may observe quantity 7 even though it earlier assumed it was working with the initial snapshot of 10.

This is **aliasing**: multiple names or access paths referencing the same data. Aliasing by itself is not wrong; risk arises when **multiple aliases have write permission, or one alias writes while another alias trusts the data is stable**.

### 4.2. Shallow copying still keeps aliases at inner layers

```typescript
const original = {
  version: 7,
  rows: [{ sku: "BOOK-1", available: 10 }],
};

const copy = { ...original };

console.log(copy === original);            // false
console.log(copy.rows === original.rows);  // true

copy.rows[0].available = 7;
console.log(original.rows[0].available);   // 7
```

Object spread creates a new outer object, yet does not deep-copy the `rows` array or child objects. Thus **"used spread" does not prove data is isolated**.

### 4.3. `const`, `readonly`, and `Object.freeze` differ

```typescript
const settings = { retryCount: 3 };
settings.retryCount = 4; // valid: const fixes the binding, does not freeze the object

type Config = Readonly<{
  version: number;
  limits: { maxItems: number };
}>;

const config: Config = {
  version: 1,
  limits: { maxItems: 100 },
};

// config.version = 2;    // blocked by TypeScript
config.limits.maxItems = 200; // still valid: Readonly is shallow
```

- **`const`** prevents reassigning the variable, yet the object can still change.
- **`Readonly<T>`** checks certain assignments at *compile time*, typically only at the direct property layer; it provides no runtime guarantee.
- **`Object.freeze(obj)`** prevents modifying direct properties at runtime; nested objects can still be modified unless separately protected.
- **Semantically immutable snapshot** is a design-wide commitment: every write path into the data must be eliminated or controlled, including aliases still held elsewhere.

An easily overlooked case: `Object.freeze` generally cannot directly freeze a non-empty `TypedArray`, because JavaScript runtimes throw a `TypeError` on typed-array views that have elements. Therefore, do not use `Object.freeze` as a default way to make arbitrary numeric buffers immutable.

## 5. Clear Ownership: Who Can Modify and Until When?

**Ownership** is the contract specifying which component is permitted to manage the lifecycle of and modify a data region. In JavaScript/TypeScript, many ownership rules must be established by architecture and API conventions. In languages like Rust, certain aliasing and mutable-borrowing rules are enforced by the compiler.

You can start with three states:

| Data state | Who can read? | Who can write? | Example |
| --- | --- | --- | --- |
| **Published snapshot** | Multiple parties permitted | Nobody through the same snapshot | Normalized configuration for a request |
| **Private workspace** | Owner, or controlled read borrows | One owner at a time | Inventory `Map` during a batch calculation |
| **Transferred data** | Recipient after transfer | Recipient under new contract | `ArrayBuffer` transferred to a worker |

When making design decisions, answer:

1. **Where is this data region created**?
2. Does **anyone else hold a reference** to it?
3. Can it be **modified directly**? If so, which component has permission?
4. After publication/transfer, does the creator still retain write permission?
5. How is misuse after transfer detected or prevented?
6. On mid-flight failure, can the data region **be discarded** without affecting published state?

A good design does not need every variable to be `const`; it needs unambiguous write permissions.

### 5.1. Shared reads can be safe; shared writes need coordination

Multiple tasks reading the same genuinely immutable snapshot usually do not need locks merely to protect read data. If any party can mutate underneath that snapshot, readers must be synchronized or properly isolated.

Do not infer that "an object that looks immutable" is safe when data contains arrays, buffers, or references to mutable data sources.

### 5.2. Local mutation does not make an interface unstable

```typescript
function sumPositive(values: readonly number[]): number {
  let sum = 0; // mutable local variable
  for (const value of values) {
    if (value > 0) sum += value;
  }
  return sum;
}
```

The function has a `sum` variable updated inside a loop, yet **does not mutate input data and produces no external side effects**. For the same valid inputs and arithmetic, it can be a pure computation in the sense observable by callers.

Purity of a **function interface** does not require every intermediate memory cell to be immutable.

## 6. Core Design Pattern: Copy-In, Mutate Privately, Publish-Out

The workflow can be stated in five steps:

1. **Validate:** verify shape, semantics, and invariants of input data at the boundary.
2. **Acquire ownership:** create a private workspace or obtain exclusive rights to a data region under a handoff contract.
3. **Mutate locally:** use assignments, loops, arrays, or Maps within that ownership scope.
4. **Verify:** check the post-transformation result; on error, discard the entire workspace.
5. **Publish:** create a snapshot or transfer ownership to another component; never write via the old alias afterward.

```mermaid
flowchart TD
    A["Data from boundary"] --> B["Parse + validate + normalize"]
    B --> C["Valid input snapshot"]
    C --> D["Create workspace owned by one task"]
    D --> E["Local / batch mutation"]
    E --> F{"Data invariants still hold?"}
    F -->|No| G["Discard draft; keep input snapshot"]
    F -->|Yes| H["Package result snapshot"]
    H --> I["Hand result to caller"]
    I --> J["Write with version check if persisting"]
```

If an application runs in a transactional flow, publishing in memory and **having a write accepted by the database** are two distinct things. A newly computed snapshot being correct does not prove the external transaction committed.

## 7. Complete TypeScript Example: Updating Inventory with a Private Workspace

The following types and functions represent an **I/O-free computational core**. A real system still needs runtime validation of incoming JSON before converting data into these types.

### 7.1. Defining snapshot, command, and result

```typescript
type StockRow = Readonly<{
  sku: string;
  available: number;
}>;

type StockSnapshot = Readonly<{
  version: number;
  rows: readonly StockRow[];
}>;

type StockDelta = Readonly<{
  sku: string;
  change: number; // negative: issue; positive: receive
}>;

type UpdateError =
  | "invalid_snapshot"
  | "invalid_command"
  | "unknown_sku"
  | "insufficient_stock"
  | "overflow";

type UpdateResult =
  | Readonly<{
      ok: true;
      next: StockSnapshot;
    }>
  | Readonly<{
      ok: false;
      reason: UpdateError;
      sku?: string;
    }>;
```

In this example, stock is a **non-negative safe integer**. Each SKU must be a meaningful string and unique within the snapshot. The `change` command must be a non-zero safe integer.

### 7.2. Batch computation function: mutable inside

```typescript
function applyStockDeltas(
  snapshot: StockSnapshot,
  commands: readonly StockDelta[]
): UpdateResult {
  if (
    !Number.isSafeInteger(snapshot.version) ||
    snapshot.version < 0 ||
    snapshot.version === Number.MAX_SAFE_INTEGER
  ) {
    return { ok: false, reason: "invalid_snapshot" };
  }

  // work exists only inside this call; never exported.
  const work = new Map<string, number>();

  for (const row of snapshot.rows) {
    if (
      typeof row.sku !== "string" ||
      row.sku.trim() === "" ||
      row.sku !== row.sku.trim() ||
      !Number.isSafeInteger(row.available) ||
      row.available < 0 ||
      work.has(row.sku)
    ) {
      return {
        ok: false,
        reason: "invalid_snapshot",
        sku: row.sku,
      };
    }
    work.set(row.sku, row.available);
  }

  for (const command of commands) {
    if (
      typeof command.sku !== "string" ||
      command.sku.trim() === "" ||
      command.sku !== command.sku.trim() ||
      !Number.isSafeInteger(command.change) ||
      command.change === 0
    ) {
      return {
        ok: false,
        reason: "invalid_command",
        sku: command.sku,
      };
    }

    const before = work.get(command.sku);
    if (before === undefined) {
      return {
        ok: false,
        reason: "unknown_sku",
        sku: command.sku,
      };
    }

    const after = before + command.change;

    if (!Number.isSafeInteger(after)) {
      return {
        ok: false,
        reason: "overflow",
        sku: command.sku,
      };
    }

    if (after < 0) {
      return {
        ok: false,
        reason: "insufficient_stock",
        sku: command.sku,
      };
    }

    // Controlled mutation on work, never touching snapshot.
    work.set(command.sku, after);
  }

  // Publish only when the entire batch is valid.
  const rows: readonly StockRow[] = Object.freeze(
    Array.from(work, ([sku, available]) =>
      Object.freeze({ sku, available })
    )
  );

  const next: StockSnapshot = Object.freeze({
    version: snapshot.version + 1,
    rows,
  });

  return { ok: true, next };
}
```

The `work` region is a mutable `Map`, yet **is never passed outside**. All errors return **before creating the output snapshot**. The input snapshot is not modified. Upon completion, the function creates a new snapshot and uses `Object.freeze` to protect the outer object, array, and each row. This freezing suffices for the example's structure because each `StockRow` contains only a string and a number, with no child objects needing further protection.

This function provides **in-memory computation all-or-nothing**: if one command fails, the caller does not receive a partially updated state. It does **not** by itself guarantee atomicity for databases or other effects.

**Function assumption:** arguments are properly shaped objects already validated by a boundary. Checks inside the function mainly protect arithmetic invariants and domain identifiers; they do not replace a parser for `unknown` data, limits on input row count, or checks on nested JSON structure. Applications may also need to cap batch size to avoid excessive memory consumption.

### 7.3. Testing results and isolation

```typescript
import { strict as assert } from "node:assert";

const original: StockSnapshot = {
  version: 7,
  rows: [
    { sku: "BOOK-1", available: 10 },
    { sku: "PEN-2", available: 4 },
  ],
};

const success = applyStockDeltas(original, [
  { sku: "BOOK-1", change: -3 },
  { sku: "PEN-2", change: 2 },
]);

assert.equal(success.ok, true);
if (success.ok) {
  assert.equal(success.next.version, 8);
  assert.deepEqual(success.next.rows, [
    { sku: "BOOK-1", available: 7 },
    { sku: "PEN-2", available: 6 },
  ]);
}

assert.equal(original.version, 7);
assert.equal(original.rows[0].available, 10);

const rejected = applyStockDeltas(original, [
  { sku: "BOOK-1", change: -3 },
  { sku: "PEN-2", change: -10 }, // exceeds stock
]);

assert.deepEqual(rejected, {
  ok: false,
  reason: "insufficient_stock",
  sku: "PEN-2",
});

assert.equal(original.rows[0].available, 10);
assert.equal(original.rows[1].available, 4);
```

The last test proves that a failure on the second command **does not modify** the source object even though the first command updated `work` inside the function.

### 7.4. Rules so implementations do not break contracts

- Do not directly return `work` or child objects that other components could still write to.
- Do not let mid-flight callbacks receive mutable references and retain them for later edits.
- Do not mix API calls or database writes into the middle of the computation loop if atomicity is required.
- Avoid using global state to reuse `work` if multiple requests can run concurrently.
- Specify clearly whether inputs can be modified by the caller during processing. In multithreaded shared-memory environments, isolate or synchronize before taking data into the workspace.

This separation is also easy to test: the function can be called with sample snapshots and commands without needing a database or mock gateway.

## 8. Performance: Why Not Create a Snapshot After Every Element?

Suppose there are one million inventory rows and a batch containing 10,000 changes. Copying the entire one-million-row array on every change can incur huge copy overhead. An alternative is copying the working structure **once**, updating 10,000 elements, and publishing the result once.

This is the difference between:

```text
Per command:
  snapshot → create new snapshot
  snapshot → create new snapshot
  ... repeated 10,000 times
```

and:

```text
One batch:
  snapshot → private workspace
           → apply 10,000 updates in place
           → validate
           → single new snapshot
```

This **does not guarantee** the workspace version is always faster. Performance depends on structure, change count, data layout, `Map` construction cost, copy cost, and runtime caches. For small datasets, simply creating new objects can be clearer and fast enough.

### 8.1. Common options

| Option | Characteristics | Suitable when | Watch out for |
| --- | --- | --- | --- |
| **Copy on entry** | Copies when processing step starts | Need source data isolation, single-copy cost is acceptable | Can elevate peak memory |
| **Copy on write** | Copies only when writes actually happen | Read-heavy, write-rare | Needs proper sharing/ownership management |
| **Structural sharing** | New snapshot reuses immutable parts | Trees, persistent maps, large UI state | If shared parts remain mutable, both snapshots can break |
| **Exclusive mutable workspace** | One task holds write access to workspace | Batch processing or multi-pass iterative algorithms | Never leak mutable aliases |
| **Transfer ownership** | Transfers buffer ownership instead of copying | Workers or processes supporting transfer | Sender must not reuse handed-off region |
| **Persistent data structure** | Updates create new versions with structural sharing | Undo/history, many concurrent snapshots | Has its own structure and access overhead |

**Structural sharing** does not mean a shared array becomes safe if one place still mutates it. Two snapshots should share references only to parts **committed not to change across any relevant write path**.

### 8.2. Do not turn "fewer allocations" into a standalone goal

An optimization that saves a few microseconds yet makes ownership hard to verify can increase long-term bug risk. Evaluate together:

- Execution time and throughput on representative volumes.
- Peak memory and garbage collection frequency.
- Unnecessary copies and unnecessary memory accesses.
- Testing and debugging cost, plus traceability of who has write access.
- Error risk when rolling back a batch, retrying, or handling concurrency.

Performance should be **measured in real environments and workloads**, not inferred solely from a technique's name.

## 9. Numeric Buffers, SoA, Batching, and SIMD

Computations over large sets of numeric values often fit **Structure of Arrays (SoA)**: each attribute is a contiguous array. We can keep an exclusively owned buffer during a processing step and then return an independent result.

### 9.1. Copy into private buffer, update, publish snapshot

```typescript
type PositionSnapshot = Readonly<{
  x: readonly number[];
  velocityX: readonly number[];
}>;

function advance(
  snapshot: PositionSnapshot,
  deltaTime: number
): readonly number[] {
  if (
    snapshot.x.length !== snapshot.velocityX.length ||
    !Number.isFinite(deltaTime)
  ) {
    throw new Error("Invalid position data or deltaTime");
  }

  // New workspace owned solely by this function.
  const working = Float64Array.from(snapshot.x);

  for (let i = 0; i < working.length; i++) {
    working[i] += snapshot.velocityX[i] * deltaTime;
  }

  // Publish an array copy without exposing the mutable typed array.
  return Object.freeze(Array.from(working));
}
```

The function illustrates using a contiguous `Float64Array` region for computation; the result is converted back to a numeric array and frozen before returning. The function assumes input positions and velocities have already been validated as **finite numbers**; the example checks only lengths and duration to stay focused on ownership. A production version needs additional checks for finite outputs, overflow, and total size limits.

This is not necessarily the fastest approach: converting back to a JavaScript array at the end incurs allocation cost. If the recipient needs to continue large-scale numeric processing, a **buffer ownership handoff** contract or a dedicated read-only API may be more appropriate.

### 9.2. Why is `Readonly<...>` not enough to protect `TypedArray`?

Typed arrays support element writes and content-mutating methods. Type annotations alone create no real byte-level protection at runtime. Do not expose a still-mutable typed array and treat it as an immutable snapshot merely because TypeScript shows a `readonly` wrapper type.

When results must be shared, you can:

- Copy data into a structure genuinely protected by contract.
- Keep the buffer inside an internal manager and expose only read operations that do not leak writable references.
- Transfer buffer ownership to the recipient, with an explicit rule that the sender stops modifying or using the transferred region.
- Use versioned private snapshots and permit only one processing step to produce the next version.

### 9.3. SIMD does not replace ownership

**SIMD (Single Instruction, Multiple Data)** helps hardware apply the same operation to multiple elements when compiler/runtime and data layout support it. Contiguous data, low branching, and clear write permissions help organize batch computations.

However, **SoA does not automatically guarantee SIMD**; nor does SIMD automatically guarantee data safety when shared. A program can run vectorized very fast and still be wrong if two tasks write to the same region without synchronization.

### 9.4. ECS and component ownership

In **Entity–Component–System (ECS)**, systems access specific component sets, such as `Position` and `Velocity`. A design can specify:

- `MovementSystem` has write permission on `Position` during an update phase.
- `RenderSystem` reads only the completed `Position` snapshot.
- Systems with overlapping write permissions on the same component must be scheduled or synchronized properly.
- Entity ID/generation controls slot lifecycles; indices in component arrays can change.

This organization allows mutating components in batches while maintaining **clear phase boundaries and access permissions**. ECS is only one example: transactional apps, image processing, or data analytics can apply similar ownership principles.

## 10. Ownership Transfer: The "Hand Off, Do Not Retain" Model

In a multi-worker system, there are two ways to hand off data:

1. **Copy:** sender and recipient have two independent copies.
2. **Transfer:** buffer ownership moves to the recipient, and the sender gives up the ability to use the old region.

For an `ArrayBuffer` transferable via supported JavaScript runtime mechanisms, an illustrative browser Worker example:

```javascript
// On the main thread:
const buffer = new ArrayBuffer(1024);
const view = new Uint8Array(buffer);
view[0] = 7;

worker.postMessage({ buffer }, [buffer]);

// A transferred ArrayBuffer is typically detached on the sender side.
// Any access after transfer must follow the contract and
// must not assume the old view remains usable.
```

After a successful transfer, the source buffer is **detached**, so the sender should no longer access it. Not every data type is transferable; nor should copying or transferring be assumed to guarantee message processing order, durability, or business atomicity.

A useful mental model is **handing off write permission**. If one side can no longer use the memory region, the chance of concurrent modification through aliases drops as well. Conversely, when using `SharedArrayBuffer`, threads genuinely access the same memory; `Atomics`/synchronization and proper access design are required, and a "single owner" rule cannot be enforced by wishful promises.

## 11. Rust: Read Borrows and Write Borrows Checked by the Compiler

Rust is a prime example of enforcing ownership rules at the language level. A function takes `&[f32]` to read and `&mut [f32]` to write:

```rust
fn advance(
    positions: &mut [f32],
    velocities: &[f32],
    delta_time: f32,
) {
    assert_eq!(positions.len(), velocities.len());

    for (position, velocity) in
        positions.iter_mut().zip(velocities.iter())
    {
        *position += *velocity * delta_time;
    }
}

fn main() {
    let mut positions = vec![0.0, 5.0, 10.0];
    let velocities = vec![2.0, 0.5, -1.0];

    advance(&mut positions, &velocities, 0.5);

    assert_eq!(positions, vec![1.0, 5.25, 9.5]);
}
```

Within borrow scopes checked by the borrow checker, Rust restricts having a mutable reference coexist with incompatible references to the same data. This prevents many aliasing bugs at compile time.

However, Rust **does not replace** database transactions or concurrency protocols in distributed systems. Valid in-process write access to an array differs from two machines concurrently updating a record from two stale snapshots.

In TypeScript, we generally have to build the equivalent through **APIs, modules, wrapper classes, and test discipline**; you cannot take a `Readonly` annotation and assume strong borrow-checker guarantees.

## 12. Immutability Does Not Mean Zero Race Conditions

Suppose two requests concurrently read an inventory record at version 7:

```text
Request A reads (version=7, stock=10)
Request B reads (version=7, stock=10)

A computes new immutable snapshot: stock=7, version=8
B computes new immutable snapshot: stock=6, version=8

If both overwrite unconditionally:
  only one result survives; one change is lost.
```

Both requests may have used **functions that never mutate their inputs**, yet a *lost update* still occurs.

### 12.1. Checking version on write

At storage, optimistic concurrency control can be used: accept the update only if the current version matches the read version.

```sql
-- SQL illustrating the idea; exact syntax depends on the database:
UPDATE inventory
SET available = :new_available,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version;
```

If the updated row count is 0, distinguish whether the record does not exist or a conflict occurred, then apply the reload-and-recompute policy. This step is separate from freezing an object.

For a batch touching **multiple SKUs**, row-by-row `UPDATE` statements do not automatically guarantee all succeed together; transactions, locking/conditional rules, and rollback handling are needed for whole-batch atomicity. In multi-process systems, deadlock handling or retries must also be designed.

### 12.2. Stable snapshots in memory do not replace database snapshots

Even when objects in the application are immutable, two database queries executed at two different times can still observe different state. Transaction *isolation levels* and consistent snapshot reads depend on the database.

Immutability helps reason about **values already read and retained**, while transactions and synchronization determine **which values are accepted as shared state**.

### 12.3. External effects still need separate management

A successful computation batch can lead to persisting to a data store and sending notifications. If the notification was sent yet the database write fails, you cannot assume the send action will automatically roll back.

Consider **transactional outbox**, idempotency keys, and recovery state if the application interacts with queues, email, or external services. Separating mutable workspaces from immutable snapshots makes decisions clearer, but does not provide "exactly-once" guarantees for out-of-process effects.

## 13. Immutability Boundaries in APIs and Multi-Layered Systems

An example architecture:

```mermaid
flowchart TD
    A["JSON from API"] --> B["Parse + validate"]
    B --> C["Normalized input DTO"]
    C --> D["Read domain snapshot V7"]
    D --> E["Create private workspace"]
    E --> F["Apply commands in place"]
    F --> G{"Success?"}
    G -->|No| H["Return error; discard workspace"]
    G -->|Yes| I["Create stable snapshot V8"]
    I --> J["Write with transaction + expectedVersion=7"]
    J --> K{"Commit?"}
    K -->|Conflict| L["Re-read / return conflict"]
    K -->|Success| M["Emit persisted event / read new snapshot"]
```

A **common mistake** is letting a controller receive a domain object, mutate it directly, and then send the exact same reference to a cache, logger, and database adapter. Instead, define:

- **Input DTO:** validated, normalized by rules, and not arbitrarily mutated by handlers.
- **Domain snapshot:** represents values at a determined version.
- **Mutable workspace:** scoped strictly to one processing run, never passed directly across the API.
- **Result DTO / event:** built from accepted snapshots, contracted not to change after publication.
- **Persistence adapter:** responsible for version checks, transactions, and write error handling.

A data layer marked immutable at input **does not mean** downstream adapters cannot write internal metadata during execution; what matters is that effects stay behind the designated boundary.

## 14. Error-Prone Choices

### 14.1. Freezing the outer object while exposing child arrays

```typescript
const snapshot = Object.freeze({
  rows: [{ sku: "BOOK-1", available: 10 }],
});

// Outer object is frozen, yet child array/object remain mutable:
snapshot.rows[0].available = 7;
```

If a genuinely stable runtime snapshot is needed, protect relevant child levels or prevent writable aliases. For large structures, recursive "deep freeze" must handle circular references, special types, and traversal cost; it is not an unconditional cure-all.

### 14.2. Using `Readonly<T>` to protect JSON input

```typescript
const parsed = JSON.parse(raw) as Readonly<{
  stock: number;
}>;
```

An `as` cast only changes how TypeScript views the data; it **does not validate values at runtime** and does not prevent other references from mutating it. External input must be parsed/validated per contract and then have appropriate write-access isolation.

### 14.3. Reusing a mutable workspace across multiple requests

```typescript
// Risky design if multiple requests share this Map:
const sharedWork = new Map<string, number>();

function processOneRequest() {
  sharedWork.clear();
  // ... load data and compute ...
}
```

If two tasks share the map, one task's data can overwrite the other's, especially with async execution. If using an object pool to reduce allocations, ensure an **exclusive lending** mechanism, state reset, and never return the resource while aliases remain in use.

### 14.4. Publishing a buffer and continuing to mutate from the old owner

```typescript
const working = new Uint8Array([1, 2, 3]);
const published = working; // merely an alias

working[0] = 99;
console.log(published[0]); // 99
```

Reference assignment does not transfer ownership at runtime. If publishing as a snapshot, copy/encapsulate or use a reliable transfer/write-restriction protocol.

### 14.5. Creating deep copies at every small step

```text
Processing 10,000 commands:
command 1: clone entire dataset
command 2: clone entire dataset
...
command 10,000: clone entire dataset
```

This approach can protect input state yet incurs major cost when data is large. Consider a private workspace and publishing once per batch with a clear business boundary.

### 14.6. Assuming internal mutation automatically makes a function impure

A function can use local variables and mutable temporary arrays to compute a result, provided it does not mutate input data, does not leak mutable aliases, does not read unpassed external state, and produces no observable effects. Purity is a property **of observable interface behavior**, not a ban on every assignment statement.

## 15. Policy for Receiving, Updating, and Publishing Data

A short **ownership contract** is often more helpful than scattered comments:

| Phase | Owner | Write status | Phase transition condition |
| --- | --- | --- | --- |
| Receive data | Input adapter | Untrusted raw data | Parse, check structure and bounds |
| Normalize | Adapter / validator | May build new local structures | Data contract satisfied |
| Prepare processing | Use case / task | Create workspace detached from source snapshot | Holds ownership of workspace |
| Compute | Current task | Permitted to edit within declared scope | Intermediate invariants maintained |
| Finalize | Current task | Stop editing, package result | Validate all post-batch constraints |
| Publish | Caller / consumer | Read-only snapshot by contract | No writable aliases remain |
| Persist | Persistence adapter | Write inside transaction | Commit and version check succeed |

Questions to include during review:

- When receiving data, does the function **retain input references** to mutate later?
- When returning data, can the caller **retrieve the buffer used as a workspace**?
- Is there an actual business **commit/rollback** step, or merely "returning a new object"?
- When changing versions, are old snapshots still usable and accurately representing history?
- If multiple workers exist, who decides **when write ownership is handed off**?
- If components read the same cache, can any party mutate the cached snapshot through an alias?

## 16. Choosing a Strategy by Workload Shape

| Scenario | Strategy to prioritize | Why |
| --- | --- | --- |
| API receives JSON, returns lookup result | Validate → return stable DTO | Easy to test and prevents leaking mutations across layers |
| Many config readers, rare updates | Versioned immutable snapshots; swap reference to new version | Readers keep stable values |
| Order updates under contention | Pure snapshot/decision + transaction/expectedVersion | Keeps clarity and prevents lost updates |
| Import batch requiring all-or-nothing | Private workspace → validate full batch → commit | Easy to discard failed calculations |
| Arithmetic over millions of elements | Private buffers, typed arrays, SoA, batch loops | Increases opportunity for efficient sequential access |
| ECS with multiple systems | Phased or scheduler-managed component read/write permissions | Updates fast while controlling conflicts |
| Handing work to another worker | Copy or transfer ownership | Reduces writable aliases across tasks |
| Undo/history with many versions | Persistent structure, structural sharing, or snapshots | Avoids copying everything each time when suitable |

Do not pick a strategy based on data size alone. Inspect **access patterns**, reader count, update frequency, consistency requirements, and memory cost, then measure effectiveness.

## 17. Practice Exercises

### Exercise 1: Find the alias that breaks the snapshot

Given code:

```typescript
const original = {
  rows: [{ id: "A", count: 5 }],
};
const newState = { ...original };

newState.rows[0].count = 8;
```

**Question:** What is the value of `original.rows[0].count` after the last line? Why? How can mutating the source object be avoided?

**Hint:** The value is 8 because spread only copies shallowly. You can create new rows on changed parts, copy data into a private workspace, or use an immutable sharing structure with a clear contract.

### Exercise 2: Design an atomic in-memory batch

You have an inventory snapshot of 10 SKUs and three shipment commands. The first command is valid, the second is valid, and the third requests shipping more than available stock.

**Requirement:** Write an algorithm using a local mutable `Map` without leaking the first two changes into the old snapshot.

**Hint:** Copy into `work`, iterate over commands, and check sufficient stock; on error return `Rejected` without publishing `work`; if all succeed, build a new snapshot.

### Exercise 3: Compare two strategies for one million elements

A problem has one million pixels and needs several consecutive color adjustments applied.

**Requirement:** Propose how to organize buffers, when to copy/publish, and which metrics to measure.

**Hint:** Consider a dedicated buffer for the processing pass, update in batches via loops over elements, and publish one result version. Measure time, allocations, peak memory, and output accuracy; do not assume SIMD always happens automatically.

### Exercise 4: Transferring a buffer between workers

Worker A creates an `ArrayBuffer` and sends it to worker B via transfer. Worker A still holds a `Uint8Array` view created before sending.

**Question:** Can worker A continue using that view to modify bytes of the transferred buffer? What conditions differ if A and B use `SharedArrayBuffer`?

**Hint:** Upon successful transfer, the source `ArrayBuffer` is detached; the old view can no longer serve as a valid write region. `SharedArrayBuffer` is true sharing and therefore requires synchronization and access management; it does not have the same ownership-transfer semantics.

### Exercise 5: Immutable snapshots and lost updates

Two requests both read stock as 10 at version 4. Request A ships 2; request B ships 3. Each request uses a pure function to produce a new snapshot.

**Question:** Does this guarantee final stock equals 5? If not, describe an appropriate persistence approach.

**Hint:** No. Use version checks on write and transaction/conflict handling; when B hits a conflict, reload state and re-evaluate the operation rather than overwriting with results from a stale snapshot.

### Exercise 6: Review a function's contract

Given signature:

```typescript
function transform(data: Uint8Array): Uint8Array;
```

**Requirement:** Propose documentation needed to answer: does the function mutate input, does output share a buffer with input, who owns the result, can it be used across threads, and when is memory freed?

**Hint:** Add contracts such as `transformCopy` (does not mutate input; returns a new buffer), `transformInPlace` (accepts only a buffer exclusively owned by the caller), or an ownership-transfer API. **Function names and TypeScript types alone are not enough** to enforce runtime guarantees.

## 18. Key Takeaways

- **Immutability at boundaries** keeps shared data versions stable so readers and tests rely on a single meaningful version.
- **Mutability with clear ownership** allows algorithms to update a private workspace in place without causing side effects for other readers.
- **Copying, structural sharing, freezing, and ownership transfer** are distinct mechanisms; each has its own applicability conditions and costs.
- **A correctly computed new snapshot is not yet a committed transaction.** If there are concurrent updates or external effects, version checks, transactions, and error-handling policies are still required.
- **Data optimization and clear contracts can coexist.** SoA, ECS, batching, and SIMD can use controlled mutation inside a processing step while APIs and other components still work with stable data.

The most important mindset in **DATA_ORIENTED_PROGRAMMING** is determining **who owns the data, who is allowed to modify it, within what scope it may change, and when results qualify for publication**. When those questions have explicit answers, you can reconcile ease of reasoning with performance demands without choosing an extreme between "everything is immutable" and "every component mutates data."
