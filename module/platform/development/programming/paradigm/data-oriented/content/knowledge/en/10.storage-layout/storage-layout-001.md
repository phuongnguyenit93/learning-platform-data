# Arrays, Lists, Sets, and Hash Tables by Access Pattern

## Learning Objectives

After this lesson, you will be able to:

1. Choose a storage structure starting from the **data access pattern**, rather than relying on the structure's name or a gut feeling that "this structure is faster."
2. Compare arrays, linked lists, sets, and hash tables in terms of **lookup, iteration, insertion/deletion, ordering, complexity, memory, and locality**.
3. Distinguish the properties of **JavaScript `Array`, `Map`, `Set`** and typed arrays such as `Float32Array`, `Int32Array`; avoid assuming `Array` is always a contiguous numeric buffer.
4. Design **derived indexes** such as `byId`, `byCategory`, seen-ID sets, and bounded ring queues with clear ownership boundaries.
5. Understand why **expected \(O(1)\)** hash lookup does not mean "always faster than scanning an array," and why memory layout, CPU cache, and allocations affect real-world performance.
6. Apply **batching, projection, SoA, locality, and SIMD** when data is large and profiling identifies the real bottleneck, while preserving business contracts and invariants.

## 1. Starting from the Question "How Is the Data Accessed?"

In **Data-Oriented Programming (DOP)**, the goal is to represent data clearly, organize transformations transparently, and limit uncontrolled mutable state. To achieve performance, we need to add a question from **Data-Oriented Design (DOD)**: **by what pattern** is data read and written?

Suppose an inventory management application holds 100,000 products. There are the following operations:

- Display a page of 30 products in order.
- Quickly look up a product by SKU when processing an order.
- Check whether an SKU has already been processed in a batch.
- List all products belonging to the `books` category.
- Enqueue inventory events into a bounded queue.
- Scan millions of quantities to compute statistics.

These requirements do not necessarily call for the same storage structure:

| Dominant access pattern | Structure to consider first | Reason |
|---|---|---|
| Sequential traversal, accessing the \(i\)-th element | **Array / vector** | Convenient for ordered storage and index-based access |
| Repeated exact lookups by unique key | **Hash table / `Map`** | Expected near-\(O(1)\) key lookup under suitable conditions |
| Checking presence, deduplication | **Set / `Set`** | Clearly expresses uniqueness and membership operations |
| Frequent insertions/deletions at a position where a **node handle** is already held | **Linked list** | Can relink in \(O(1)\); finding the node still costs work |
| Continuous append at tail, pop at head with bounded memory | **Ring queue over an array** | Avoids shifting elements toward the front on every dequeue |
| Querying by group such as category | **Index `Map<key, items[]>`** | Build the index once, then access by group |
| Scanning a few numeric fields across many elements | **Typed array / SoA** | Numeric buffer with explicit layout, favorable for locality |

> **Principle:** a good structure is one that fits the **most critical processing path**, not one with a single isolated operation advertised as the fastest.

We will examine each structure in turn, then combine them in a practical example.

## 2. Questions You Must Answer Before Choosing a Structure

A storage model is evaluated against the **workload** and **data contract**. At a minimum, document:

1. **Size:** dozens, thousands, or millions of elements? Is there an upper bound?
2. **Read/write ratio:** read many times, or continuously inserted, updated, and deleted?
3. **Query type:** by index, exact key lookup, range query, attribute filter, or full scan?
4. **Ordering:** must it preserve insertion order, chronological order, sorted order, or does order not matter at all?
5. **Uniqueness:** can a key have only one record? Are duplicate records allowed?
6. **Unit of update:** a single element, a whole group, a batch, or an immutable snapshot?
7. **Memory:** how much live data, secondary indexes, temporary buffers, and RAM budget are there?
8. **Concurrency:** does a single owner perform all mutations, or do multiple threads/workers read and write concurrently?
9. **Data freshness:** is the in-memory index a versioned snapshot, or must it reflect updates just written to the database?
10. **Correctness requirements:** do calculations require exact integers, deterministic ordering, or overflow checks?

Two algorithms with the same \(O(N)\) complexity can still differ significantly due to the number of passes, cache misses, number of allocations, and data conversion costs. Big-O analysis is **part** of the decision, not a substitute for measurement.

### 2.1. Separate "Build Cost" from "Usage Cost"

For example, a single SKU lookup in a 20-element array may be more sensible than building a `Map` first and then looking up. If a 100,000-element list is queried by SKU 10,000 times, building a `Map` once can yield major benefits.

A simple cost model:

\[
T_{\text{linear-search}} \sim Q \cdot O(N)
\]

\[
T_{\text{indexed}} \sim O(N) + Q \cdot O(1)_{\text{expected}}
\]

Where \(N\) is the number of records and \(Q\) is the number of queries. The formula **does not** tell you the actual constant factors or RAM cost; it only shows why query repetition affects the choice.

## 3. Comparison Table of Arrays, Lists, Sets, and Hash Tables

Assuming \(N\) elements, considering only common implementations and ignoring load factor, GC, and cache effects in this first table.

| Operation | Dynamic array | Singly linked list | Hash set | Key → value hash table |
|---|---|---|---|---|
| Access element by index \(i\) | \(O(1)\) | \(O(N)\) | Not a primary interface | Not a primary interface |
| Full traversal | \(O(N)\) | \(O(N)\) | \(O(N)\) | \(O(N)\) |
| Find an arbitrary value | \(O(N)\) without an index | \(O(N)\) | Expected \(O(1)\) for membership | Not directly applicable when searching by value |
| Lookup by key | \(O(N)\) if scanning | \(O(N)\) if scanning | Expected \(O(1)\) when key is the element value | Expected \(O(1)\) |
| Append to tail | Amortized \(O(1)\) | \(O(1)\) if tail is tracked | Expected \(O(1)\) | Expected \(O(1)\) |
| Insert in middle at known position | \(O(N)\) due to shifting elements | \(O(1)\) if previous node is held | No index-based position | No index-based position |
| Remove element by index/handle | \(O(N)\) in the general case | \(O(1)\) if previous node is held | Expected \(O(1)\) removal by key | Expected \(O(1)\) removal by key |
| Preserves meaningful order | By index | By links | Implementation-dependent; JS `Set` iterates in insertion order | Implementation-dependent; JS `Map` iterates in insertion order |
| Space overhead | Spare capacity, copying on resize | Nodes and pointers/references | Buckets/metadata, load factor, and resizing | Buckets/entries, keys, values, resizing |

**Important notes:**

- A hash table's \(O(1)\) is **expected/average-case with a suitable hash function and distribution**; collisions or implementation details can make some operations slow. Worst-case behavior must not be assumed to always be \(O(1)\).
- JavaScript **does not mandate** that `Map` or `Set` use one specific hash table implementation; the specification requires sublinear average access characteristics, leaving exact details to the engine. The table uses a **typical hash table** model for reasoning.
- A linked list only inserts/deletes in \(O(1)\) **once you already hold the appropriate node position**. If you must traverse \(N\) elements to find the node, total cost is still \(O(N)\).
- For JavaScript `Array`, performance and memory layout depend on the engine, element types, and array state. The complexities above are a common model, **not an implementation guarantee of ECMAScript**.
- Choosing a structure must also account for **data freshness, update ownership, and reproducibility of results**.

## 4. Arrays: When Order and Sequential Access Are Central

An **array** is well suited when you typically work with an ordered sequence of elements and need to iterate over all of them or access by position.

```typescript
type MetricEvent = Readonly<{
  id: string;
  value: number;
}>;

const events: ReadonlyArray<MetricEvent> = [
  { id: "E-1", value: 10 },
  { id: "E-2", value: 20 },
  { id: "E-3", value: 30 }
];

console.log(events[1].id); // "E-2"

const total = events.reduce((sum, event) => sum + event.value, 0);
console.log(total); // 60
```

Arrays offer several benefits:

- Easy representation of **business order**, such as line-item order, event order, or result pages.
- Easy traversal with `for`, `for...of`, `map`, `filter`, `reduce`.
- Easy batch processing when data is already in an array.
- With contiguous numeric arrays / typed arrays, sequential access can leverage **spatial locality**.

### 4.1. Operations to Watch Out For

```typescript
const values = [10, 20, 30];

values.push(40);           // Append to end.
values.pop();              // Remove from end.
values.splice(1, 0, 15);   // Insert in middle: trailing elements shift.
values.splice(2, 1);       // Remove from middle: trailing elements shift.

console.log(values);       // [10, 15, 30]
```

For large arrays, inserting or deleting at the front or middle may move many elements. Doing this once is normal, but doing it millions of times on a hot path can be expensive.

**Do not default to `shift()` for a very large queue.** Repeatedly removing from the front of an array can incur index maintenance or element-shifting overhead depending on the engine. If queuing is central to the problem, use a head index or ring buffer.

### 4.2. JavaScript Arrays Differ from Typed Arrays

An `Array<number>` in JavaScript can hold mixed types, empty slots (*holes*), and have an internal layout chosen by the engine:

```typescript
const mixed = [1, 2, 3];
mixed.push(4);
// A regular Array; must not be assumed to be a buffer of 4 int32s
// guaranteed to be contiguous in memory.

const numbers = new Float32Array([1, 2, 3, 4]);
// Four float32 elements in a typed array with an explicit numeric layout.
```

`Float32Array` uses 32-bit floating-point numbers, which have limited precision. Do not use it for currency if integer/decimal exactness is required. With typed arrays, choose `Int32Array`, `Float64Array`, `BigInt64Array`, or another representation based on **value domain and contract**, not just byte count.

### 4.3. Dynamic Arrays and Allocation

In languages/systems with expandable-capacity vectors, appending to the end usually has **amortized \(O(1)\)** cost: most appends do not copy the whole array, while occasional capacity expansions move many elements. In JavaScript, allocation/capacity mechanics are an engine detail.

If a large size is known up front, some languages provide `reserve(capacity)`; in JS, different array kinds and construction patterns perform differently. Do not assume `new Array(1_000_000)` is a reliable optimization across all engines; benchmark and check for "holey array" behavior.

## 5. Linked Lists: Advantageous When You Already Hold a Node Position

A **linked list** stores elements in nodes, each pointing to the next node (and possibly the previous node in a doubly linked list).

```mermaid
flowchart LR
    H["head"] --> A["Node A"]
    A --> B["Node B"]
    B --> C["Node C"]
    C --> N["null"]
```

Inserting a node right after `Node B` may only require updating a few links, **without shifting all trailing elements**.

### 5.1. Minimal Singly Linked List Example

```typescript
type LinkedNode<T> = {
  value: T;
  next: LinkedNode<T> | null;
};

function insertAfter<T>(
  previous: LinkedNode<T>,
  value: T
): LinkedNode<T> {
  const inserted: LinkedNode<T> = {
    value,
    next: previous.next
  };
  previous.next = inserted;
  return inserted;
}

function removeAfter<T>(previous: LinkedNode<T>): T | undefined {
  const victim = previous.next;
  if (victim === null) return undefined;

  previous.next = victim.next;
  victim.next = null;
  return victim.value;
}
```

Given a **valid `previous` reference**, both operations take a bounded number of link updates. However, to insert after the node containing a particular SKU, you must first **traverse from head to find the node**; search cost remains linear.

The example also assumes the caller owns the list and nothing else is iterating or mutating it concurrently. If the list also tracks `tail`, removing the last element must update `tail`; otherwise the structure becomes corrupted. When writing a complete library, you must cover head, tail, nodes not belonging to the list, and concurrent operations.

### 5.2. Why Are Linked Lists Not Faster Than Arrays by Default?

- Nodes are often scattered objects in memory, increasing **pointer chasing** and cache misses.
- Each node carries metadata/extra references; memory overhead can exceed the raw payload.
- There is no \(O(1)\) indexed access; reaching the 50,000th node requires following many links.
- Many small nodes can increase allocations and garbage collector pressure.
- When most of the work is **full traversal**, arrays or typed arrays usually have a locality advantage.

**When it fits:** the system already holds node handles and frequently inserts/deletes at those positions, or uses a specialized structure with specific lifecycle requirements. In JavaScript/TypeScript, there is no built-in standard `LinkedList` like `Array`; for most business problems, an array, map, set, or custom deque is easier to maintain.

## 6. Sets: Membership Checks and Deduplication

A **set** represents a collection of unique values. Core operation pattern:

- `add(value)`: add if not already present.
- `has(value)`: check membership.
- `delete(value)`: remove by value.

Example processing event IDs:

```typescript
const seenIds = new Set<string>();
const incomingIds = ["E-1", "E-2", "E-1", "E-3", "E-2"];

const uniqueIds: string[] = [];

for (const id of incomingIds) {
  if (seenIds.has(id)) continue;
  seenIds.add(id);
  uniqueIds.push(id);
}

console.log(uniqueIds); // ["E-1", "E-2", "E-3"]
```

Why use both `Set` and `Array`?

- `Set` handles **membership and deduplication**.
- `Array` records **first-seen order** for the output.

In JavaScript, `Set` happens to iterate in insertion order so `Array.from(seenIds)` could be used, but this example illustrates **two independent responsibilities**. In other languages, do not assume every set preserves order.

### 6.1. Comparing `includes` with `has`

If for every incoming element you use:

```typescript
const unique: string[] = [];
for (const id of incomingIds) {
  if (!unique.includes(id)) unique.push(id);
}
```

each `includes` call performs a linear search through the accumulated list; with \(N\) distinct IDs, total work can reach \(O(N^2)\).

With a `Set` providing average-case hash lookup properties, total work is expected to be near \(O(N)\). Still, for 5 elements the difference is negligible; for millions of elements, measure the set's memory footprint as well.

### 6.2. Equality Semantics in JavaScript

`Map` and `Set` use the **SameValueZero** key-comparison rule:

- Two strings with identical content are treated as the same value.
- `NaN` compares equal to `NaN` in keys/sets.
- `+0` and `-0` are treated as the same.
- Two objects with identical structure but **different references** are still two distinct values.

```typescript
const byObject = new Set([
  { sku: "BOOK" },
  { sku: "BOOK" }
]);

console.log(byObject.size); // 2

const bySku = new Set(["BOOK", "BOOK"]);
console.log(bySku.size); // 1

const numberSet = new Set([NaN, NaN, +0, -0]);
console.log(numberSet.size); // 2
```

If the business domain identifies a product by `sku`, put **`sku`** in the `Set` rather than putting two product objects in and hoping `Set` compares their full contents.

### 6.3. A Set Does Not Equal Durable Idempotency

An in-memory `seenIds` set can prevent duplicate processing **within a single batch**. However, after a process restart that set is lost; when running multiple instances, each instance holds a different set.

To prevent reprocessing a financial transaction or an event with persistent side effects, you need **persistently stored idempotency keys** and an appropriate atomic check-and-write operation. Do not treat a local `Set` as a system-wide "exactly once" guarantee.

## 7. Hash Tables and `Map`: Querying by Key

A **hash table** uses a key hash to locate where a record is stored or found. With an appropriate hash function, collision-resolution mechanism, and load factor, lookup/insertion/deletion has **expected near-\(O(1)\)** cost.

A real-world hash table must handle:

1. **Hashing:** converting a key into a representation for partitioning/locating.
2. **Collision:** different keys can map to the same slot; actual keys must be compared, not just hashes.
3. **Load factor:** as the table fills, collision costs can rise; a resize/rehash strategy is needed.
4. **Resize:** can cost \(O(N)\) on a single expansion, though amortized across operations in some designs.
5. **Equality:** what counts as "two equal keys" must be defined.
6. **Memory overhead:** buckets, metadata, keys, values, and empty slots.

### 7.1. Using `Map` to Look Up Products by SKU

```typescript
type Product = Readonly<{
  sku: string;
  title: string;
  unitPriceVnd: number;
  active: boolean;
}>;

const products: ReadonlyArray<Product> = [
  { sku: "BOOK-1", title: "Book", unitPriceVnd: 50_000, active: true },
  { sku: "PEN-1", title: "Pen", unitPriceVnd: 5_000, active: true }
];

const bySku = new Map<string, Product>();

for (const product of products) {
  if (bySku.has(product.sku)) {
    throw new Error("Duplicate SKU");
  }
  bySku.set(product.sku, product);
}

console.log(bySku.get("BOOK-1")?.title); // "Book"
console.log(bySku.has("NOT-FOUND"));     // false
```

Instead of scanning `products.find(p => p.sku === sku)` on every lookup, we build the index once and reuse `Map` many times. The trade-off is **index memory and maintenance work when the source changes**.

### 7.2. How `Map` Differs from a Plain Object

You can use `Record<string, T>` or a plain object for a controlled string-keyed dictionary, whereas `Map` is better suited when:

- Keys are added/removed dynamically.
- Keys may not be strings.
- You need explicit `size`, `has`, `get`, `set`, `delete` APIs.
- You want to avoid prototype/inherited-property pitfalls common with plain dictionary objects.

```typescript
const counts = new Map<string, number>();

for (const category of ["books", "pens", "books"]) {
  counts.set(category, (counts.get(category) ?? 0) + 1);
}

console.log(counts.get("books")); // 2
```

**Do not use `if (map.get(key))` to check if a key exists** when valid values can be `0`, `false`, `""`, or `undefined`. Use `map.has(key)`, or check against `undefined` if the contract forbids that value.

When using an object as a dictionary for untrusted keys, watch out for prototype properties and prototype pollution risks; `Map` or a null-prototype object (`Object.create(null)`) can be safer, though you must still validate key length and validity.

### 7.3. Hash Tables Cannot Replace Ordered Queries

If a requirement says "find 100 orders with total amount between A and B in ascending order," a hash table keyed by `orderId` does not support **range** queries well. You may need:

- A sorted array with binary search.
- A balanced search tree or B-tree.
- An appropriate database index.
- A structure supporting range queries.

That JavaScript's `Map` iterates in **insertion order** does not mean `Map` is sorted by key. **Insertion order ≠ ascending key order**.

## 8. Queues: Array with Head Index or Ring Buffer

A FIFO queue performs **enqueue at tail, dequeue from head**. Using an `Array` with repeated `shift` calls can introduce undesirable overhead, especially for long queues. If you need a bound on concurrent items, a **ring buffer** is worth considering.

### 8.1. Bounded Ring Buffer Example

```typescript
type TakeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false }>;

class RingQueue<T> {
  private readonly slots: Array<T | undefined>;
  private head = 0;
  private lengthValue = 0;

  constructor(private readonly capacity: number) {
    if (!Number.isSafeInteger(capacity) || capacity <= 0) {
      throw new Error("Capacity must be a positive integer");
    }
    this.slots = new Array<T | undefined>(capacity);
  }

  get length(): number {
    return this.lengthValue;
  }

  enqueue(value: T): boolean {
    if (this.lengthValue === this.capacity) return false;

    const tail = (this.head + this.lengthValue) % this.capacity;
    this.slots[tail] = value;
    this.lengthValue++;
    return true;
  }

  dequeue(): TakeResult<T> {
    if (this.lengthValue === 0) return { ok: false };

    const value = this.slots[this.head] as T;
    this.slots[this.head] = undefined; // Release consumed reference.
    this.head = (this.head + 1) % this.capacity;
    this.lengthValue--;
    return { ok: true, value };
  }
}

const queue = new RingQueue<string>(2);
console.log(queue.enqueue("A")); // true
console.log(queue.enqueue("B")); // true
console.log(queue.enqueue("C")); // false: full
console.log(queue.dequeue());    // { ok: true, value: "A" }
console.log(queue.enqueue("C")); // true
```

This design has:

- `enqueue` and `dequeue` execute in a bounded number of steps (\(O(1)\) model).
- No shifting of all elements on every dequeue.
- **Bounded capacity**, preventing unbounded queue growth.
- A slot's reference is cleared on dequeue to reduce retained memory.

**Limitation:** this is a **single-owner** illustrative structure, not thread-safe. If multiple threads/workers operate on shared memory, synchronization under the specific memory model is required. In TypeScript, the `as T` cast on read is safe because of the internal invariant "only dequeue when length > 0"; any implementation change must continue to uphold that invariant.

### 8.2. A Queue Is Also a Backpressure Contract

When `enqueue` returns `false`, the caller must decide:

- Reject the work.
- Wait until capacity is available.
- Throttle the input rate.
- Spool to durable storage.
- Drop work under an **explicitly documented** policy.

Never silently lose orders or payments just because a queue is full. A "bounded queue" protects memory, whereas **data-loss/retry semantics** belong to the use-case contract.

## 9. End-to-End Example: Reading a Catalog Across Multiple Access Patterns

A product needs to support several workloads:

1. **Ordered reads** for display or export.
2. **Lookup by SKU** thousands of times when building quotes.
3. **Filtering by category** repeatedly.
4. **Checking duplicate SKUs** in a purchase request list.

With only an array and calling `find`/`filter` every time, many redundant scans occur. We can keep **one canonical data source** and **derived indexes**.

### 9.1. Data Contract

```typescript
type CatalogProduct = Readonly<{
  sku: string;
  title: string;
  category: string;
  active: boolean;
  unitPriceVnd: number;
}>;

type CatalogIndex = Readonly<{
  ordered: ReadonlyArray<CatalogProduct>;
  bySku: ReadonlyMap<string, CatalogProduct>;
  byCategory: ReadonlyMap<
    string,
    ReadonlyArray<CatalogProduct>
  >;
}>;

type CatalogErrorCode =
  | "INVALID_PRODUCT"
  | "DUPLICATE_SKU"
  | "INVALID_REQUEST"
  | "DUPLICATE_REQUEST_SKU"
  | "PRODUCT_NOT_FOUND"
  | "PRODUCT_INACTIVE"
  | "AMOUNT_OVERFLOW";

type CatalogError = Readonly<{
  code: CatalogErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: CatalogError }>;

function fail(
  code: CatalogErrorCode,
  path: string,
  message: string
): Result<never> {
  return { ok: false, error: { code, path, message } };
}

function validKey(value: unknown): value is string {
  return typeof value === "string" &&
    value.trim() !== "" &&
    value === value.trim();
}

function safePositiveInt(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value > 0;
}

function safeMoney(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0;
}
```

The model has both arrays and maps, yet it does not create three independent copies of every record. The indexes can **share references to unmutated `CatalogProduct` records**, while each index's container remains separate.

`Readonly` and `ReadonlyMap` restrict mutation at the TypeScript type level; they **do not freeze data at runtime**. Callers must still respect ownership; for untrusted data sources, parse at runtime before building indexes.

### 9.2. Building Indexes Once

```typescript
function buildCatalogIndex(
  source: ReadonlyArray<CatalogProduct>
): Result<CatalogIndex> {
  const ordered: CatalogProduct[] = [];
  const bySku = new Map<string, CatalogProduct>();
  const groups = new Map<string, CatalogProduct[]>();

  for (let i = 0; i < source.length; i++) {
    const raw = source[i];

    if (!raw ||
        !validKey(raw.sku) ||
        typeof raw.title !== "string" ||
        !validKey(raw.category) ||
        typeof raw.active !== "boolean" ||
        !safeMoney(raw.unitPriceVnd)) {
      return fail(
        "INVALID_PRODUCT",
        "$[" + i + "]",
        "Product does not meet the data contract"
      );
    }

    if (bySku.has(raw.sku)) {
      return fail(
        "DUPLICATE_SKU",
        "$[" + i + "].sku",
        "SKU must be unique within the catalog"
      );
    }

    // New snapshot containing only validated primitive fields.
    const product: CatalogProduct = {
      sku: raw.sku,
      title: raw.title,
      category: raw.category,
      active: raw.active,
      unitPriceVnd: raw.unitPriceVnd
    };

    ordered.push(product);
    bySku.set(product.sku, product);

    let group = groups.get(product.category);
    if (group === undefined) {
      group = [];
      groups.set(product.category, group);
    }
    group.push(product);
  }

  // Do not expose builder arrays via mutable types.
  const byCategory = new Map<
    string,
    ReadonlyArray<CatalogProduct>
  >();

  for (const [category, items] of groups) {
    byCategory.set(category, items.slice());
  }

  return {
    ok: true,
    value: { ordered, bySku, byCategory }
  };
}
```

The function does several deliberate things:

- Detects **duplicate keys** before indexing (avoiding silent overwrite by `Map.set`).
- Preserves **source order** in `ordered`.
- Maps `SKU → product` via `bySku`.
- Maps `category → products[]` via `byCategory`.
- Creates a product snapshot from the required primitive fields, reducing the risk that a caller mutates a source object and corrupts the index.

This is a **point-in-time build snapshot**, not automatically synchronized with a database or source file. When the catalog updates, you must rebuild the index or apply coordinated updates across all indexes and publish a consistent version.

### 9.3. Querying by Need While Preserving Semantics

```typescript
function findProduct(
  index: CatalogIndex,
  sku: string
): CatalogProduct | undefined {
  return index.bySku.get(sku);
}

function listCategory(
  index: CatalogIndex,
  category: string
): ReadonlyArray<CatalogProduct> {
  return index.byCategory.get(category) ?? [];
}

function listFirstPage(
  index: CatalogIndex,
  pageSize: number
): ReadonlyArray<CatalogProduct> {
  if (!Number.isSafeInteger(pageSize) || pageSize < 0) {
    throw new Error("Invalid pageSize");
  }
  return index.ordered.slice(0, pageSize);
}
```

Three queries represent **three distinct access patterns**. Do not force everything through `bySku`: a SKU-keyed map is not a pagination structure sorted by time or name.

### 9.4. Combining `Map` and `Set` for a Quote Batch

```typescript
type BasketItem = Readonly<{
  sku: string;
  quantity: number;
}>;

type QuoteLine = Readonly<{
  sku: string;
  quantity: number;
  lineTotalVnd: number;
}>;

type BasketQuote = Readonly<{
  currency: "VND";
  lines: ReadonlyArray<QuoteLine>;
  totalVnd: number;
}>;

function quoteBasket(
  index: CatalogIndex,
  items: ReadonlyArray<BasketItem>
): Result<BasketQuote> {
  const seen = new Set<string>();
  const lines: QuoteLine[] = [];
  let totalVnd = 0;

  for (let i = 0; i < items.length; i++) {
    const item = items[i];

    if (!item ||
        !validKey(item.sku) ||
        !safePositiveInt(item.quantity)) {
      return fail(
        "INVALID_REQUEST",
        "$.items[" + i + "]",
        "Invalid SKU or quantity"
      );
    }

    if (seen.has(item.sku)) {
      return fail(
        "DUPLICATE_REQUEST_SKU",
        "$.items[" + i + "].sku",
        "Each SKU may appear on only one line in the request"
      );
    }
    seen.add(item.sku);

    const product = index.bySku.get(item.sku);
    if (product === undefined) {
      return fail(
        "PRODUCT_NOT_FOUND",
        "$.items[" + i + "].sku",
        "SKU not found"
      );
    }

    if (!product.active) {
      return fail(
        "PRODUCT_INACTIVE",
        "$.items[" + i + "].sku",
        "Product is discontinued"
      );
    }

    const lineTotalVnd = item.quantity * product.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotalVnd) ||
        !Number.isSafeInteger(totalVnd + lineTotalVnd)) {
      return fail(
        "AMOUNT_OVERFLOW",
        "$.items[" + i + "]",
        "Total amount exceeds safe integer range"
      );
    }

    totalVnd += lineTotalVnd;
    lines.push({
      sku: item.sku,
      quantity: item.quantity,
      lineTotalVnd
    });
  }

  return {
    ok: true,
    value: { currency: "VND", lines, totalVnd }
  };
}
```

In a single pass:

- The `items` `Array` preserves the order of lines in the request.
- The `seen` `Set` ensures each SKU appears only once.
- The `bySku` `Map` looks up the product by key.
- The `lines` `Array` holds computed results in input order.

**Do not automatically "skip duplicate SKUs"** if the business contract requires returning an error. Choosing `Set` is a structural choice; business semantics remain the function's responsibility.

### 9.5. Running the Full Example

```typescript
const source: ReadonlyArray<CatalogProduct> = [
  {
    sku: "BOOK-1", title: "Book",
    category: "books", active: true,
    unitPriceVnd: 50_000
  },
  {
    sku: "PEN-1", title: "Pen",
    category: "stationery", active: true,
    unitPriceVnd: 5_000
  },
  {
    sku: "BOOK-2", title: "Another Book",
    category: "books", active: false,
    unitPriceVnd: 80_000
  }
];

const built = buildCatalogIndex(source);

if (built.ok) {
  console.log(listCategory(built.value, "books").length); // 2

  const quote = quoteBasket(built.value, [
    { sku: "BOOK-1", quantity: 2 },
    { sku: "PEN-1", quantity: 3 }
  ]);

  if (quote.ok) {
    console.log(quote.value.totalVnd); // 115000
    console.log(quote.value.lines.length); // 2
  }
}
```

This example only computes a **preliminary quote on a catalog snapshot**; it does not confirm stock availability, tax, discount policies, or price locks at checkout. In a real system, placing an order must verify state at write time and apply proper concurrency control.

### 9.6. Is the Index Build Cost Worth It?

With \(N\) products, `buildCatalogIndex` scans the data and builds the auxiliary structures in expected \(O(N)\) work. Calling `listCategory` afterward simply looks up the group and returns an existing array; however, if you **only call it once** and discard the index, building multiple maps may not pay off.

Conversely, with thousands of SKU or category lookups on the same snapshot, indexing avoids repeated \(O(N)\) scans. Therefore, the decision must consider **how many times the snapshot is reused**, not only the element count.

## 10. Keeping the Source of Truth and Indexes Synchronized

When a system maintains `ordered`, `bySku`, and `byCategory` together, there is a risk of **the three views diverging** if someone modifies one structure independently:

```typescript
// Counter-example only:
const items = [{ sku: "A", category: "books" }];
const byKey = new Map([["A", items[0]]]);

items.push({ sku: "B", category: "books" });
// byKey does not automatically gain key "B".
```

To prevent bugs, design:

1. **Canonical source:** define which records are the source of truth.
2. **Derived indexes:** maps and groupings are built from the canonical source.
3. **Ownership:** a single module/use case owns mutation operations.
4. **Publish boundary:** only publish a new snapshot when all corresponding indexes are valid together.
5. **Versioning:** when needed, attach a catalog/snapshot version so clients know which data was used.
6. **Rebuild strategy:** be able to regenerate indexes on data load, recovery, or schema changes.
7. **Consistency with storage:** if data comes from a database, know whether the read snapshot is consistent.

**Immutability at boundaries, local mutation inside a builder** is a practical choice: use `push` and `Map.set` inside the builder function, then return a read-only API. You do not have to copy the entire array after every element during initial index construction.

### 10.1. Updating a Single SKU

There are two options:

- **Full rebuild:** simple, easy to verify, \(O(N)\) cost when the source changes.
- **Incremental update:** add/remove/replace the record in `ordered` and the related indexes; must handle category changes, ordering, duplicate keys, and rollback on failure.

If the catalog is very large and updates continuously, rebuilding every time may not fit. In that case, consider persistent maps, partitioned snapshots, exclusively owned mutable indexes, or a database/read model with an explicit sync strategy. Base this on the real workload.

## 11. Data Locality: Big-O Does Not Tell the Whole Story

Two structures with \(O(N)\) traversal time can perform very differently on real hardware because **not all memory accesses have the same cost**.

### 11.1. Spatial and Temporal Locality

- **Spatial locality:** accessing one element is often followed closely by accessing adjacent elements in memory.
- **Temporal locality:** recently accessed data is likely to be accessed again soon.

CPUs typically move data between cache levels in units such as **cache lines**. A loop over a contiguous numeric buffer can benefit from loading multiple values at once. A list of scattered nodes can cause repeated pointer chasing, cache misses, and unpredictable memory access.

```text
Contiguous numeric sequence:
[0.1][0.2][0.3][0.4][0.5][0.6] ...  -> sequential access

Scattered node list:
Node A -> Node B -> Node C -> ...   -> reference-chasing access
```

This is why scanning an array can beat a linked list even though both are \(O(N)\). However, you cannot conclude this from a diagram alone: profile or benchmark on the actual runtime and data size.

### 11.2. AoS and SoA

**Array of Structures (AoS)** stores data record by record:

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: ReadonlyArray<Particle> = [
  { x: 1, y: 2, vx: 0.5, vy: 0.1 },
  { x: 3, y: 4, vx: 0.2, vy: 0.3 }
];
```

**Structure of Arrays (SoA)** splits each field into its own column:

```typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

const columns: ParticleColumns = {
  x: new Float32Array([1, 3]),
  y: new Float32Array([2, 4]),
  vx: new Float32Array([0.5, 0.2]),
  vy: new Float32Array([0.1, 0.3])
};
```

If a system only updates `x` from `vx`, it can scan two numeric columns without reading `y` and `vy`. Conversely, if a use case frequently needs **all fields of a single record**, AoS may be simpler to use.

**Note:** an array of objects in JS does not guarantee contiguous struct layout. SoA using typed arrays gives numeric data a more explicit storage region; you must maintain matching lengths, aligned indexes, and buffer lifecycles.

### 11.3. ECS and Batch Processing

**Entity–Component–System (ECS)** typically uses entity IDs and component collections. A system retrieves entities having the required components and iterates over that group to update them. Component or archetype layouts can avoid scanning unused attributes and improve locality.

However:

- ECS is not the default way to handle product/order lists.
- You do not automatically get SIMD benefits if the operations are unsuitable or the runtime does not vectorize.
- Entity IDs may need **generations/versions** to prevent dangling references to deleted entities whose slots were reused.
- For business relationships, foreign keys and database transactions still have their own essential role.

**Batching** reduces per-operation overhead for many small operations, at the cost of batch-collection latency and temporary memory. Weigh it based on latency, throughput, and memory budget, not CPU alone.

## 12. Real-World Performance: Measure, Compare, and Preserve Correctness

### 12.1. Defining Benchmark Workloads

Instead of asking "Is `Map` faster than `Array`?", measure concrete scenarios:

| Workload | Options compared | Metrics |
|---|---|---|
| 10 lookups in 20 products | `Array.find` / `Map.get` | Total time including index build |
| 10,000 lookups in 100,000 products | Linear scan / build Map then lookup | Throughput, build time, peak RAM |
| 1,000,000 IDs with many duplicates | `Array.includes` / `Set.has` | Time, result count, memory |
| 100,000 FIFO operations | `Array.shift` / ring buffer | Time, GC, queue length |
| Scanning 10 million numbers | Number array / typed array / SoA | CPU, bandwidth, allocations, correctness |
| Grouping queries | `filter` each time / `Map<category, items[]>` | Total time and index memory |

Test random data, skewed data, hit/miss cases, varying sizes, and read/write ratios. Verify **identical results** before declaring a winner.

### 12.2. Illustrative Microbenchmark

```typescript
type Row = Readonly<{ id: string; value: number }>;

function benchmarkLookup(
  rows: ReadonlyArray<Row>,
  wantedIds: ReadonlyArray<string>
): Readonly<{
  arrayMs: number;
  indexedMs: number;
  checksumArray: number;
  checksumIndexed: number;
}> {
  let checksumArray = 0;
  const startArray = performance.now();

  for (const id of wantedIds) {
    checksumArray += rows.find(row => row.id === id)?.value ?? 0;
  }

  const arrayMs = performance.now() - startArray;

  const startIndexed = performance.now();
  const byId = new Map(rows.map(row => [row.id, row] as const));

  let checksumIndexed = 0;
  for (const id of wantedIds) {
    checksumIndexed += byId.get(id)?.value ?? 0;
  }

  const indexedMs = performance.now() - startIndexed;

  return { arrayMs, indexedMs, checksumArray, checksumIndexed };
}
```

Here `indexedMs` **includes the cost of building the Map**, comparing an entire unit of work rather than omitting setup costs that favor one approach.

Conditions for the checksums to match: `id` is unique in `rows`, `value` numbers sum with acceptable precision, and both approaches use the same `wantedIds` order. If two rows share an `id`, `Array.find` picks the first while `Map` built via constructor keeps the last; forbid duplicates or specify overwrite rules explicitly.

This is only a **benchmark skeleton**, not pre-measured data. In practice, you need JIT warm-up, multiple iterations, identical inputs, timing distributions, GC observation, CPU-throttling control, and protection against dead-code elimination by the optimizer. Never rely on a single run to claim a structure is fastest on every machine.

### 12.3. Choosing Within a Memory Budget

A `Map` or `Set` holding millions of entries can consume substantial RAM for keys, values, metadata, backing tables, and spare capacity. An inverted index `Map<category, items[]>` also retains references to records, extending object lifetimes.

Estimation model:

\[
M_{\text{peak}} \approx
M_{\text{base}} + M_{\text{records}} +
M_{\text{indexes}} + M_{\text{buffers}} +
M_{\text{temporary}} + M_{\text{runtime}}
\]

There is no single bytes-per-entry number valid across all JS engines; measure heap, RSS, and retained size in the target environment. For very large files or streams, building an in-memory `Map` of **all data** can be architecturally wrong. Consider streaming, chunking, database indexes, or disk-backed storage.

## 13. Boundaries with Databases and Distributed Systems

An in-memory `Map` provides fast access, but does not by itself solve:

- **Durability:** is data lost when the process stops?
- **Consistency:** do other instances see the same version?
- **Atomicity:** do updates to a record and multiple indexes happen together?
- **Transactions:** are business invariants protected against concurrent writes?
- **Authorization:** who is allowed to access each product, order, or account?
- **Pagination/ranges:** do we need to handle millions of records without loading everything?

### 13.1. N+1 Queries Are Not Solved by an "Imaginary" Map

An ORM may cause `order.customer.name` to trigger a database call because the relation was not loaded. That is not an in-memory `Map` lookup. Doing this for 100 orders can result in one list query plus 100 extra queries.

Solutions include **joins/projections**, **batch fetches**, **controlled preloading**, or building a scoped read model for loaded data. Measure round-trips and bytes returned; not every large join beats a batch fetch.

### 13.2. Snapshots Can Become Stale

If `bySku` is built at 10:00 and a product price changes at 10:05, the in-memory index does not update itself. Document rebuild/invalidation policies, versioning, and expiration times. For payments, amounts and inventory must be finalized at the proper business boundary, not based on a stale cache.

### 13.3. IDs in a Map Are Not Foreign Keys

`bySku.set("P-1", product)` only ensures the index has an entry. It does not ensure every order line referencing an SKU exists, nor does it check lifecycle or permissions. Relational integrity may require:

- Validation when building a read model.
- Foreign keys and unique constraints in the database.
- Domain invariants on every write path.
- Transactions or conditional updates for multi-step operations.
- Concurrency control, versioning, and idempotency.

The boundary between **memory, database, and business logic** must remain clear even when processing code is very fast.

## 14. Common Design Mistakes

| Mistake | Why it is wrong or costly | Improvement |
|---|---|---|
| Choosing `LinkedList` solely for \(O(1)\) insertion | Finding the node is \(O(N)\); cache and node overhead | Measure the full operation chain; use array/deque when appropriate |
| Scanning an array thousands of times for the same key | Repeated \(O(QN)\) work | Build a `Map` index when reused |
| Building a `Map` for a single lookup in 5 elements | Extra allocation/indexing cost with unclear benefit | Use simple `find`; measure at larger scale |
| Using `Set<object>` to deduplicate by content | Objects with different references are not equal | Deduplicate by normalized ID/key |
| Using `map.get(key)` as a truthiness check | Drops `0`, `false`, and empty string values | Use `has` or explicit checks per contract |
| Letting multiple mutable indexes update independently | Category and SKU views can drift out of sync | Single owner, controlled snapshot build/commit |
| Treating `ReadonlyMap` as runtime-immutable | Underlying objects can still be mutated via aliases | Encapsulation, boundary copies, clear ownership |
| Growing queues unboundedly | Backlog increases RAM and latency | Bounded queue and backpressure |
| Assuming Map lookup is always \(O(1)\) | Collisions, resizing, engine, and workload effects | Treat \(O(1)\) as expected; benchmark realistically |
| Using regular `Array` as a contiguous binary buffer | JS Array can have dynamic internal layout | Use typed arrays when explicit numeric representation is needed |
| Using `Float32Array` for money | Precision loss, business errors | Use proper money types and overflow checks |
| Sorting or reordering elements "to optimize" | May alter domain semantics | Preserve order or prove operations commute |
| Loading an entire database table into a giant Map | RAM, stale data, startup, and GC overhead | Query projections, pagination, streaming |
| Applying ECS/SIMD to small CRUD workloads | Added complexity off the real bottleneck | Prioritize contracts, SQL/indexes, and measurement |

## 15. Process for Choosing a Structure for a Use Case

1. **Name the operations:** iterate, key lookup, deduplicate, group, queue, or numeric scan?
2. **Determine frequencies and ratios:** \(N\) elements, \(Q\) queries, update rate, and batch size.
3. **Document the contract:** uniqueness, ordering, missing/null, permissions, and data freshness.
4. **Pick the simplest structure meeting the contract:** array for sequences; set for membership; map for lookup; ring queue when FIFO is a bottleneck.
5. **Separate source of truth and derived indexes:** do not let two copies be mutated independently out of sync.
6. **Evaluate total complexity:** including index build, updates, lookups, scans, and deallocation.
7. **Evaluate memory:** records, indexes, batches, queues, retained references, and headroom.
8. **Identify I/O boundaries:** is data in RAM or database, and is the snapshot versioned?
9. **Test with a representative workload:** hit/miss mixes, skewed keys, concurrent load, and realistic scale.
10. **Re-measure after changes:** throughput, p95/p99, CPU, allocations, GC, peak memory, and correctness.

## 16. Practice Exercises

### Exercise 1 — Choosing a Structure

Four requirements:

1. Display the 20 latest comments in chronological order.
2. Check whether IDs from one million events have appeared in a batch.
3. Look up products by SKU 50,000 times on the same catalog.
4. Simulate 500,000 particles, scanning position `x` and velocity `vx` every frame.

**Question:** Which structure or combination of structures would you choose? What conditions might make you change your choice?

**Hint:** Ordered sequence/array (possibly paginated query); `Set` for membership; `Map` by SKU with a reused index; typed arrays/SoA for numeric per-frame scans. If data exceeds RAM, database/streaming may fit better.

### Exercise 2 — Comparing Total Cost

Given \(N=100,000\) products and \(Q=10,000\) SKU lookups.

**Question:** If scanning an array for every lookup, roughly what is the upper bound on element checks under a linear model? If building a Map first then looking up, what is the total expected complexity?

**Hint:** \(NQ=1,000,000,000\) comparisons as an upper bound under full scans; indexing takes roughly \(O(N)\) to build and expected \(O(Q)\) for lookups, trading off RAM and update cost.

### Exercise 3 — Finding the Bug with `Set`

```typescript
const uniqueProducts = new Set([
  { sku: "A" },
  { sku: "A" }
]);
console.log(uniqueProducts.size);
```

**Question:** What is the output? How do you fix it if the goal is to deduplicate by `sku` while keeping the first record?

**Hint:** Output is 2 because the objects have distinct references. Use a `Set<string>` to track SKUs and an output array to keep the first matching record.

### Exercise 4 — Bounded Queue

A queue receives 2,000 jobs/s, while workers sustainably process 1,500 jobs/s.

**Question:** If the arrival rate stays constant, how does the queue grow? Why doesn't a capacity-10,000 ring buffer solve the root cause? What mechanisms are needed when the queue is full?

**Hint:** Backlog grows by about 500 jobs/s on average during steady load (before other mitigations kick in). A ring buffer only caps RAM; you need backpressure, load shedding, scaling if downstream has headroom, or durable persistence per contract.

### Exercise 5 — Comparing Arrays and Linked Lists

You must insert 1,000 elements into the middle of a 100,000-element list.

**Question:** Why is "linked lists insert in \(O(1)\)" not enough reason to pick one? What changes if the system already holds node handles for every insertion site?

**Hint:** Finding each position can cost \(O(N)\) per insert. If node handles and safe ownership are held, relinking can be \(O(1)\), though cache, metadata, traversal, and GC must still be evaluated.

### Exercise 6 — Handling Drifted Indexes

Suppose a catalog changes an SKU's `category` from `books` to `stationery`, but the code only updates `bySku`.

**Question:** How can `listCategory` results go wrong? Propose two ways to fix this.

**Hint:** `byCategory` still holds the stale entry or misses the new entry. Either rebuild the entire snapshot and publish atomically, or incrementally update all indexes within an appropriate ownership/transaction scope.

### Exercise 7 — Evaluating Benchmarks

One team concludes "`Map` is faster than `Array`" from a benchmark measuring only `Map.get` vs `Array.find` without Map construction time. Another team measures one lookup and concludes "Array is faster than Map."

**Question:** What factors are missing from both conclusions? Design a fair benchmark for 1 lookup and 10,000 lookups.

**Hint:** Include setup cost, reuse count, memory, hit/miss distribution, JIT/GC, and data size. The winner can change depending on workload.

### Exercise 8 — Choosing Where Joins Happen

An API renders 25 orders per page and needs the customer name and line-item count. Currently the app makes 51 SQL calls: 1 for the orders, plus 2 queries per order.

**Question:** Should you load the entire database into RAM and build a Map? What approaches reduce round-trips while keeping memory bounded?

**Hint:** Query projections, controlled joins, batch fetches by the 25 IDs, or appropriate SQL aggregates. Inspect query plans, bytes transferred, and latency rather than building a full cache by default.

## 17. Key Takeaways

- **Arrays** suit ordered sequences, indexed access, and sequential scans; middle insertions/deletions typically shift elements.
- **Linked lists** allow local insertion/deletion when holding a node handle; searching for nodes and pointer chasing can be costly.
- **Sets** express uniqueness and membership; in JavaScript `Set`, objects are compared by reference.
- **Hash tables / Maps** fit key-based lookup, but incur index, metadata, and resize costs and require duplicate-key policies.
- **Structure selection must consider the whole lifecycle:** build → read → write → delete → publish; not just one Big-O figure.
- **Canonical source and indexes must stay consistent**; TypeScript `Readonly` does not enforce runtime immutability.
- **Locality and memory layout** matter for large data loops; typed arrays, SoA, batching, ECS, and SIMD should only be used when the workload justifies them.
- **RAM does not replace a database:** snapshots, transactions, foreign keys, versioning, authorization, and idempotency still require dedicated design.

When designing a processing step, do not start by asking **"Should I use Array, LinkedList, Set, or Map?"**. Start by asking **"What data is read, by what access pattern, how often, where is it updated, and under what contract must it stay correct?"**. From those answers, choose the structure simple enough to understand and well-matched to your performance goals.
