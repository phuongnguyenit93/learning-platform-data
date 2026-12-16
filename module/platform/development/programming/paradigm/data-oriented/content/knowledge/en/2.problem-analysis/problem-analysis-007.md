# Identifying Ownership Relationships and Shared Data References

## Lesson Objectives

In **Data Oriented Programming**, describing data with clean structures and separating processing functions from data is only part of the design. Before choosing immutable data, copying, row-oriented storage (AoS), columnar storage (SoA), or splitting into ECS components, an essential question must be answered:

> **Who is responsible for a piece of data, which places hold references to it, and which places are allowed to modify it?**

This lesson belongs to the **Problem Analysis** chapter. We focus on **ownership** and **aliasing** as an analysis step prior to choosing code and memory organization. After this lesson, you will be able to:

1. Distinguish **data with equal values**, **the same object**, and **independent copies**.
2. Map reference paths across stores, UIs, and processing functions.
3. Identify where write permission lives, where reads occur, and when data is created, replaced, or retired.
4. Choose soundly among contract-level immutability, deliberate copying, ownership transfer, and shared buffers for efficient processing.
5. Spot risks when multiple places alias data—especially in nested structures, numeric arrays, and asynchronous tasks.

## 1. Three Concepts to Separate

**Data** consists of the values a program processes: order IDs, quantities, prices, statuses. A **reference** is how a variable or another structure accesses an object with identity in memory. **Ownership** in this lesson is the responsibility and authority defined by application design: which component may create, replace, or mutate data, and which components receive shared read access.

In JavaScript/TypeScript, memory management is handled primarily by the garbage collector; the language **does not automatically enforce a "single owner" model** like languages with compile-time ownership checking. Therefore, "owner" here is an **architectural contract** expressed through API boundaries and usage conventions.

| Term | Meaning | Analysis Question |
| --- | --- | --- |
| **Owner (logical owner)** | Component assigned responsibility for coordinating state and write authority | Who is the authoritative source of data? |
| **Alias (reference alias)** | Two or more access paths to **the same object/memory region** | Who sees the change if the object is mutated? |
| **Reader** | Component that observes data without modifying it | Does it need live updates or a fixed snapshot? |
| **Writer** | Component authorized to mutate or replace data | Are multiple writers mutating without coordination? |
| **Snapshot** | Point-in-time capture of data along defined copy boundaries | Have nested references been separated? |
| **Lifetime** | Time span during which data remains accessible | Which references outlive the business validity of the data? |

Two objects can share identical contents without being the same object:

```ts
const a = { quantity: 2 };
const b = a;                  // same reference as a
const c = { quantity: 2 };    // independent object, initially same value as a

console.log(a === b); // true
console.log(a === c); // false

b.quantity = 5;
console.log(a.quantity); // 5: a observes the mutation via the same object
console.log(c.quantity); // 2: c is unaffected
```

Mutating **an object through a reference** differs from **reassigning a variable holding a reference**. Reassigning a `let` variable to a new object does not redirect existing aliases pointing to the old object. This distinction is vital when designing state updates.

## 2. Running Scenario: An Order Shared Across Multiple Features

Suppose a retail app has three features: an order screen, a revenue report, and a quantity adjustment task. All three need to read an order object held in cache.

Initial data:

```ts
type OrderStatus = "draft" | "confirmed";

type Line = {
  sku: string;
  quantity: number;
  unitPriceVnd: number;
};

type Order = {
  id: string;
  status: OrderStatus;
  lines: Line[];
};

const cachedOrder: Order = {
  id: "O-201",
  status: "draft",
  lines: [
    { sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const uiOrder = cachedOrder;
const reportOrder = cachedOrder;

uiOrder.lines[0].quantity = 3;
console.log(reportOrder.lines[0].quantity); // 3
```

No line in the reporting code asked to increase the quantity, yet the report sees `3`: both `uiOrder` and `reportOrder` alias `cachedOrder`.

```mermaid
flowchart LR
    C["cachedOrder"] --> O["Order #A"]
    U["uiOrder"] --> O
    R["reportOrder"] --> O
    O --> L["lines: Array #B"]
    L --> X["Line P-01: Object #C"]
    L --> Y["Line P-02: Object #D"]
```

In this graph, three variables point to **Order #A**. **Order #A** itself holds a reference to **Array #B**, and the array holds references to individual line items. A write into **Object #C** becomes visible along every path reaching that object.

What needs analysis is not only `uiOrder === reportOrder`, but **every nested level of references**: order → line-item array → line item. Copying only the outer layer still leaves inner levels shared.

### Ownership Table to Clarify Design Decisions

Assume **OrderStore** is the authoritative holder of order state. The table below documents a target design rather than permissions enforced automatically by TypeScript:

| Data | Logical Owner | Readers | Allowed Mutators | Sharing Policy |
| --- | --- | --- | --- | --- |
| Current order | `OrderStore` | UI, reporting, export layer | `OrderStore` after validating commands | Provide read-only snapshots |
| Line items | Same lifecycle as order | UI, total calculator | `OrderStore` updates by SKU | Never let UI mutate directly |
| Order total | Computed function from snapshot | UI, reporting | No separate writer | Recompute or cache by version |
| Quantity buffer for analytics | Batch processing job | Quantity-scanning system | Designated job | Clarify buffer owner and expiration |

For data loaded from an API or database, the "logical owner" may be an external service or data store outside the process; `OrderStore` owns only the **in-memory application representation**. Identify the right ownership tier so local caches are never confused with system-wide authoritative sources.

## 3. Tracing Where Data Is Aliased

When reading existing code, trace **object paths**, not merely variable names. An object can be retained indirectly inside:

- **Fields of other objects:** `session.currentOrder`, `cart.lines[0]`, `state.orders[3]`.
- **Storage containers:** `Map`, arrays, caches, singletons, or a state store.
- **Function arguments and return values:** passing an object into a function does not create a copy by default.
- **Closures and callbacks:** functions saved for deferred execution still access objects they captured.
- **UI/event subscriptions:** multiple components, subscribers, or tasks may hold the same reference.
- **Memory views:** `TypedArray.subarray()` creates a view sharing the underlying buffer with the original array.

The example below shows an easily missed alias:

```ts
const source = {
  id: "O-202",
  lines: [{ sku: "P-01", quantity: 2 }],
};

const copiedOuter = { ...source };
console.log(copiedOuter === source);             // false
console.log(copiedOuter.lines === source.lines); // true

copiedOuter.lines[0].quantity = 7;
console.log(source.lines[0].quantity); // 7
```

The spread operator `{ ...source }` copies only **top-level properties**. `lines` still points to the same array, and array elements still point to the same line-item objects. Similarly, `array.slice()`, `[...array]`, and `array.map(x => x)` create a **new array** without cloning inner objects automatically.

Conversely, sharing **immutable primitive values** such as strings and numbers does not create object-mutation hazards. Two orders sharing the same `sku` string is normal; what requires tracking are mutable objects or memory buffers.

### Checklist When Analyzing a Data Flow

For each key structure, document:

1. **Where is it created?** Parsed from JSON, read from DB, or computed?
2. **Who holds the authoritative copy?** Which store, module, job, or service owns the source?
3. **Where does it travel?** Which APIs return raw references; which callbacks retain them; which caches store them?
4. **Who can write?** Which functions mutate a field directly, assign array elements, or write into buffers?
5. **How long is it read?** Does the reader need live state or a snapshot fixed at start time?
6. **Is there nested sharing?** Are inner arrays, Maps, child objects, and views copied?
7. **If there are multiple writers, how are writes coordinated?** Are there transactions, queues, locks, versioning, or system orchestration?

## 4. Designing Write Authority: Data Into Functions, Results Out of Functions

When analysis shows multiple readers need the same order, a clear option is: **the owner produces snapshots, compute functions only read snapshots, and update commands return new data**.

```ts
type ReadonlyLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type OrderSnapshot = Readonly<{
  id: string;
  status: OrderStatus;
  lines: ReadonlyArray<ReadonlyLine>;
}>;

function totalVnd(order: OrderSnapshot): number {
  return order.lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceVnd,
    0
  );
}

// Creating a snapshot isolates the array and line objects
// because the Line model here holds only primitive fields.
function snapshotOf(order: Order): OrderSnapshot {
  return {
    id: order.id,
    status: order.status,
    lines: order.lines.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd,
    })),
  };
}

const originalOrder: Order = {
  id: "O-203",
  status: "draft",
  lines: [{ sku: "P-01", quantity: 2, unitPriceVnd: 150_000 }],
};

const readerSnapshot = snapshotOf(originalOrder);
originalOrder.lines[0].quantity = 6;

console.log(totalVnd(readerSnapshot)); // 300000
console.log(originalOrder.lines[0].quantity); // 6
```

`readerSnapshot` still reflects the order when quantity was `2`. It is not silently mutated by changes to `originalOrder`.

A **copy-on-write** update creates a new version instead of mutating data held by readers:

```ts
function changeQuantity(
  previous: OrderSnapshot,
  sku: string,
  nextQuantity: number
): OrderSnapshot {
  if (!Number.isSafeInteger(nextQuantity) || nextQuantity <= 0) {
    throw new Error("Quantity must be a safe positive integer");
  }
  if (!previous.lines.some((line) => line.sku === sku)) {
    throw new Error("SKU not found");
  }

  return {
    ...previous,
    lines: previous.lines.map((line) =>
      line.sku === sku ? { ...line, quantity: nextQuantity } : line
    ),
  };
}

const nextSnapshot = changeQuantity(readerSnapshot, "P-01", 4);
console.log(totalVnd(readerSnapshot)); // 300000
console.log(totalVnd(nextSnapshot));   // 600000
```

`changeQuantity` creates a new order object, a new lines array, and a new object for the modified line. **Unchanged** lines can be reused by reference to save memory, provided **all parties obey the contract never to mutate shared lines**. `ReadonlyLine` here has only primitive properties; if an object `metadata` field is added later, nested aliasing must be re-analyzed.

A typical data-flow model:

```text
API / DB
   │ untrusted data
   ▼
Validate and normalize
   │
   ▼
State-owning Store ── read-only snapshot ──► UI / reporting
   ▲
   │ new update
   └──────────── transform function (snapshot, command) ◄── validated command
```

This is a design choice, not a mandate that every program must clone all data. For very large datasets, you can share immutable structures, update by version, or grant exclusive write access during a processing phase.

## 5. "Read-Only" and "Copy" Have Multiple Levels

Some API names sound like they guarantee safety, yet in practice restrict behavior only up to a certain boundary.

| Technique | Primary Guarantee | Limitations to Remember |
| --- | --- | --- |
| `const object = ...` | Variable `object` cannot be reassigned | Inner properties remain mutable |
| `Readonly<T>` | Compile-time check against top-level property assignment in TypeScript | Enforced only during type checking; no runtime lock, not deeply immutable |
| `ReadonlyArray<T>` | Disallows mutating array methods through the read-only type | If `T` is a mutable object, element objects remain mutable |
| `{ ...object }` | Creates a new top-level object | Nested references are preserved |
| `array.slice()` (regular object array) | Creates a new array | Element objects remain shared |
| Level-by-level copying as needed | Separates the levels defined by the app | Must be updated when the data model evolves |
| `structuredClone(data)` | Deep clones many compatible data types | Carries overhead; some types cannot be cloned; does not automatically preserve custom prototypes/methods |
| `Object.freeze(object)` | Prevents mutating properties of the frozen object at runtime | Shallow freeze; nested objects must be frozen separately |

Example showing `const` does not make objects immutable:

```ts
const line = { quantity: 2 };
line.quantity = 5; // valid: variable line is not reassigned
```

In TypeScript, `Readonly` is great for **expressing intent in APIs**, yet can still be bypassed via mutable aliases, type casts, or runtime JavaScript code. Therefore, ownership analysis must examine **who holds the original reference**, not stop at a function accepting a `Readonly` parameter.

**Choose copying based on observation needs:** an edit screen may need an isolated snapshot so users can cancel changes; an end-of-day report needs a consistent version of data; an immediate read-only function may share data if writes are controlled. Deep-cloning every input can inflate memory and latency without adding value in those cases.

## 6. Ownership When Optimizing Memory Layout: AoS, SoA, and Views

In an **Array of Structures (AoS)** representation, each order holds all its fields. In **Structure of Arrays (SoA)**, values for the same field sit in their own array. For loops scanning millions of values, SoA and `TypedArray` can improve memory locality, support batch processing, or leverage SIMD in suitable environments.

However, switching data layouts **changes the unit of ownership**: instead of asking "who owns the order object?", ask "who owns each column array and its underlying buffer?".

```ts
const quantities = new Uint32Array([2, 3, 1, 4]);

// subarray creates a view without copying elements.
const firstBatch = quantities.subarray(0, 2);
firstBatch[0] = 9;
console.log(quantities[0]); // 9

// TypedArray.slice creates independent element data.
const isolatedBatch = quantities.slice(0, 2);
isolatedBatch[0] = 7;
console.log(quantities[0]); // still 9
```

Noticeably, `TypedArray.prototype.slice()` **copies elements**, whereas `Array.prototype.slice()` on an object array copies only the outer array. Meanwhile, `TypedArray.prototype.subarray()` shares the same buffer and creates a view over a sub-range of indices. For example:

```text
ArrayBuffer #M
  ├─ quantities:  view [0 .. 3]  ── write rights belong to batch owner
  └─ firstBatch:  view [0 .. 1]  ── shares memory region with quantities
```

If concurrent processing groups receive overlapping views with write access, they can corrupt each other's outputs. Analysis must specify **assigned index ranges**, read/write permissions, view lifetimes, and who merges results. In standard JavaScript, `await` can interleave tasks over time; with workers or shared memory, evaluate matching synchronization mechanisms.

When working with SoA, enforce another critical invariant: **columns at the same index must belong to the same entity**. Filtering, sorting, or deleting from one column without updating sibling columns corrupts entity alignment even without aliasing bugs.

### Connection to ECS

In an **Entity–Component–System (ECS)** architecture, entities are typically identified by ID, components store data, and systems process required components. During ownership analysis, you can build a table:

| Data Group | Readers | Designated Writer | Coordination Boundary |
| --- | --- | --- | --- |
| `Position` | Renderer, collision system | MovementSystem | Per frame update phase |
| `Velocity` | MovementSystem, diagnostic tools | PhysicsSystem | By system execution order or dependency schedule |
| `Health` | UI, end-condition system | DamageSystem | Collect change events before applying |

The table above is an **illustrative assignment**: real systems may choose differently. The key idea is that component data can be read by multiple systems while enforcing **clear rules on writers and write ordering**, especially under parallel execution. ECS's advantages depend on access profiles and component layouts—not merely renaming classes to entities and systems.

SIMD processes multiple elements with one operation; it does not resolve write-ownership conflicts. Batch processing works the same way: splitting data into batches helps control memory regions and throughput, yet requires avoiding overlapping write slices or inconsistent aggregation.

## 7. Risks When Multiple Places Write

### Risk 1: UI Directly Mutates Shared Data

```ts
function editQuantityDirectly(order: Order, next: number): void {
  order.lines[0].quantity = next;
}
```

This function produces a side effect on its input object. If `order` is also held by a cache, report, or callback, changes leak unexpectedly elsewhere. The fix is designating a **single owner receiving update commands**, validating the new quantity, producing a new version or writing within authorized bounds, and notifying readers of the new state.

### Risk 2: Async Tasks Acting on Stale Read Values

Suppose inventory has one unit left. Two checkout requests both read stock before awaiting payment verification:

```ts
type Stock = { available: number };

async function reserveUnsafely(
  stock: Stock,
  checkPayment: () => Promise<void>
): Promise<void> {
  if (stock.available <= 0) throw new Error("Out of stock");
  await checkPayment(); // Both calls can pass the check together.
  stock.available -= 1;
}
```

If two calls start when `available = 1` and both pass the guard before `await`, they decrement it down to `0` and then `-1`. This is a **shared-state coordination bug**, even though single-threaded JavaScript on an event loop does not run two statements at the exact same instant.

For real inventory, "check stock + decrement stock" must be **atomic at the authoritative data source**, such as a conditional update in a database transaction or a coordinated allocator. Using `Readonly`, cloning objects, or having a single in-process writer does not protect across multiple processes or servers.

### Risk 3: Holding a Reference Too Long

A report exporter holds a reference to a mutable cached object. While generating the report, the store updates several line items. The output can mix data from different points in time. Decide on **point-in-time consistency**: freeze a snapshot, use versioned data, take a very brief write lock, or read from a snapshot-capable source.

## 8. How to Build an Ownership Map for a New Problem

Before writing classes, functions, or picking structures, walk through this sequence:

1. **List entities and data:** orders, line items, totals, report snapshots, analytics buffers. Every item needs clear scope.
2. **Mark creation points and authoritative stores:** API, DB, local store, compute function, or worker.
3. **Draw the reference graph:** edges from variables, fields, array slots, caches, closures, or views to concrete objects/buffers. For nested types, expand down to every mutable level.
4. **Assign read and write permissions:** flag existing writers; where multiple writers exist, decide how to coordinate or narrow write access.
5. **Determine observation timing:** must readers see updates immediately, or do they need a stable snapshot for a task?
6. **Choose data boundaries:** `Readonly` parameters, on-demand copies, update commands/messages, isolated buffers, or convention-enforced read-only views.
7. **Measure when optimization is needed:** switch to SoA, batching, or SIMD only when measurements show benefits outweigh conversion costs and reference-tracking complexity.

The analysis output should be an **ownership table** reviewable in code reviews:

| Structure | Owner / Authoritative Source | Aliases and Readers | Writer | Data Lifetime | Rules |
| --- | --- | --- | --- | --- | --- |
| `OrderSnapshot` | Store creates snapshots | UI, reporting | None via snapshot | Until reader finishes | Never mutate input; updates produce new versions |
| `Inventory.available` | Inventory service / DB | API, checkout service | Checkout transaction | Per inventory record | Check and decrement atomically |
| `quantities: Uint32Array` | Analytics task | Batch views | Designated write phase | Per processing cycle | Assign index ranges, forbid overlapping views |

## 9. Practice Exercises

**Exercise 1 – Finding Aliases.** Given the snippet:

```ts
const o1 = { lines: [{ quantity: 1 }] };
const o2 = { ...o1 };
const o3 = { lines: o1.lines.map((line) => ({ ...line })) };

o2.lines[0].quantity = 4;
console.log(o1.lines[0].quantity);
console.log(o3.lines[0].quantity);
```

Predict both outputs and explain **which levels were copied**. Check answers: `4` and `1`.

**Exercise 2 – Ownership Table.** An app has a product cache, detail page, shopping cart, and price-update service. Build a table showing owner, readers, writers, lifecycle, and sync policy. Decide whether the cart stores **price at time of addition** or always uses **current price**, then explain how that affects snapshots and shared data.

**Exercise 3 – Choosing How to Copy.** An order object has `lines: { sku, quantity }[]` and `shippingAddress: { city, district }`. Write a copy function allowing the UI to edit address and quantities while letting users cancel changes without affecting the stored copy. Verify `copy.lines[0] !== original.lines[0]` and `copy.shippingAddress !== original.shippingAddress`.

**Exercise 4 – Partitioning Batch Work.** You have a `Uint32Array` of one million elements. Split it into four non-overlapping views for four tasks updating indices in each slice. Describe how to guarantee no two tasks write to the same index and how to determine completion before reading the combined result.

## Key Takeaways

- **Ownership is about responsibility and write authority; aliasing is about access paths to the same object or memory region.**
- Copying the outer shell does not isolate nested structures; `Readonly` does not make data immutable at runtime.
- Concurrent **reads** can be safe when data is stable; concurrent **writes** require clear authority and coordination.
- AoS, SoA, ECS, batching, and SIMD can change the unit of data sharing; always trace down to the actual array, component, or buffer accessed.
- Before optimizing memory and performance, clarify **owner → alias/reader → writer → lifecycle → consistency boundary** to prevent subtle bugs and keep designs understandable.
