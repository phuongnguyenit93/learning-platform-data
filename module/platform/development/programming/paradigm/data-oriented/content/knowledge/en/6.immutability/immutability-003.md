# Reference Aliasing and Unintended Data Mutation

In **Data-Oriented Programming (DOP)**, a clear data contract does not only specify fields and value types. The contract must also state **who owns the data, who is allowed to modify the data, and whether the data can change while a function is processing it**. When multiple variables or multiple components point to the same mutable object, an operation in one place can silently cause the result in another place to differ. This phenomenon is one of the primary reasons programs become hard to reason about, hard to test, and prone to execution-order-dependent bugs.

This lesson belongs to the **Immutability** chapter of the `DATA_ORIENTED_PROGRAMMING` module. The goal is not to forbid every assignment, but to recognize **reference aliasing**, keep processing operations separate from shared mutable state, and choose copying or memory layouts only when the trade-offs between correctness and performance are clear.

After this lesson, you will be able to:

1. Distinguish assigning the same reference from creating an independent copy.
2. Explain why shallow copying, `readonly`, or single-layer freezing may fail to protect nested data.
3. Establish clear ownership boundaries between input data, processing functions, caches, and orchestrators.
4. Design snapshots and computation functions that do not depend on unintended mutations.
5. Recognize aliasing in `ArrayBuffer`, typed arrays, ECS, and asynchronous execution flows.

## 1. What Is Reference Aliasing?

**Aliasing** happens when two or more access paths lead to **the same mutable data region**. In JavaScript/TypeScript, variables holding an object, array, or `Map` typically hold a reference to that value; assigning that reference to another variable does not automatically create a copy.

```ts
const order = {
  id: "DH-301",
  lines: [{ sku: "SACH", quantity: 2 }],
};

const alias = order;                     // Does not copy the object.
alias.lines[0].quantity = 8;             // Modifies the same order line.

console.log(order.lines[0].quantity);    // 8, no longer 2.
console.log(alias === order);            // true.
```

From the name `alias`, one might get the impression that it is separate data. In reality, both `alias` and `order` lead to a single shared object.

```mermaid
flowchart LR
    A[Variable order] --> O[Order object]
    B[Variable alias] --> O
    O --> L[lines array]
    L --> E[Line item object]
    C[Processing function receiving order] --> O
```

If one function uses `order` to compute a total while another component modifies `alias.lines[0].quantity`, the result can depend on the timing and order of operations. **The same reference does not mean two copies; two names do not mean two independent ownerships.**

### How do primitive values and objects differ?

```ts
let first = 2;
let second = first;
second = 8;
console.log(first); // 2: numbers are passed by value.

const firstLine = { quantity: 2 };
const secondLine = firstLine;
secondLine.quantity = 8;
console.log(firstLine.quantity); // 8: both variables reference the same object.
```

`string`, `number`, `boolean`, `bigint`, `symbol`, `null`, and `undefined` are JavaScript's primitive values; they do not have mutable properties like objects do. However, a **variable** holding them can still be reassigned to another value if declared with `let`. For objects, `const` only prevents reassigning the *variable* to a different reference; it does **not** prevent modifying properties of the referenced object.

Another point: two objects with identical contents can still have different references. `({x:1} === {x:1})` is `false`. If business logic needs content equality, you must define value-based comparison rather than assuming reference equality.

## 2. Where Does Unintended Data Mutation Appear?

Not every mutation is dangerous. Risk increases when **the reader does not know that another party has write permission**, especially when data passes through multiple processing steps or is retained after a call.

| Scenario | Who shares the data? | Potential bug |
| --- | --- | --- |
| Passing an API object into a function | Adapter and business function | The function mutates the payload itself, causing logging or another step to see altered data. |
| Cache returning a mutable reference | Cache and multiple requests | One request modifies data read by another request. |
| Nested lists | Original object and shallow copy | Modifying an element of the copy alters the original object. |
| Domain receiving ORM entities | Domain and persistence context | An operation thought to be pure computation triggers change tracking or writes to the database. |
| Async function holding a reference | Steps before and after `await` | The input changes while the function is suspended. |
| Typed array or ECS | Two views or two systems | Writing to a shared buffer causes another system to see unexpected new values. |

Example of a function that looks like a calculation but mutates its input data:

```ts
type Line = { sku: string; quantity: number };

function incorrectNormalize(lines: Line[]): Line[] {
  for (const line of lines) {
    if (line.quantity < 1) line.quantity = 1;
  }
  return lines;
}

const input = [{ sku: "BUT", quantity: 0 }];
const result = incorrectNormalize(input);
console.log(input[0].quantity); // 1: input has been mutated.
console.log(result === input);   // true: result is still the same array.
```

If a later step needs to know the original `quantity = 0` to report an error, that information is lost. A cleaner separation of responsibilities is to **report an error for invalid data** or return new records after normalization, rather than mutating the input without saying so.

## 3. Shallow Copying Does Not Eliminate All Aliases

A *shallow copy* only creates a new outer shell. Nested values that are references still typically lead to the old objects.

```ts
const original = {
  id: "DH-302",
  customer: { city: "Hà Nội" },
  lines: [{ sku: "SACH", quantity: 2 }],
};

const shallow = { ...original };
console.log(shallow === original);                // false.
console.log(shallow.customer === original.customer); // true.
console.log(shallow.lines === original.lines);       // true.

shallow.customer.city = "Đà Nẵng";
shallow.lines[0].quantity = 9;
console.log(original.customer.city);          // "Đà Nẵng".
console.log(original.lines[0].quantity);      // 9.
```

Even when also copying the array layer, the element objects may still be shared:

```ts
const copy = { ...original, lines: [...original.lines] };
console.log(copy.lines === original.lines);      // false.
console.log(copy.lines[0] === original.lines[0]); // true.
```

Therefore, you must distinguish three questions: **is the outer object new, is the nested array new, and is each inner element new?** To create an independent copy for a specific structure, copy down to the exact layers that can mutate:

```ts
const detached = {
  ...original,
  customer: { ...original.customer },
  lines: original.lines.map(line => ({ ...line })),
};

detached.lines[0].quantity = 4;
console.log(original.lines[0].quantity); // 9, not changed to 4.
```

The example above has a fixed data schema, so it is easy to know which layers need copying. For deeply nested or cyclic structures, use an appropriate copying tool and explicitly control supported value types; do not write an ad-hoc "deep clone" function and assume it works for every object.

## 4. `readonly`, `Object.freeze`, and Snapshots: Three Different Levels of Protection

| Technique | What does it actually do? | Limitations |
| --- | --- | --- |
| `const` | Disallows reassigning the variable | Properties and elements of the object can still change. |
| TypeScript `Readonly<T>` / `readonly` | Restricts write operations during type checking | Does not create a copy, no runtime protection, usually not deeply immutable. |
| `Object.freeze(object)` | Prevents modifying direct properties of a plain object at runtime | Does not automatically freeze nested objects; does not stop `Map`/`Set` from mutating via methods. |
| Structurally independent copy | Separates references owned by other parties | Costs allocations and memory; does not by itself prevent the recipient from mutating the copy. |
| Validated immutable snapshot | Copies necessary parts, validates the contract, and locks write permissions per policy | Requires defining snapshot scope, special data types, and capture timing. |
| Immutable data structure with structural sharing | Creates only new nodes along the update path, sharing immutable parts | Requires an appropriate library or algorithm, and shared parts must truly not change. |

A straightforward example of `Object.freeze`'s limitation:

```ts
const state = Object.freeze({
  user: { name: "Mai" },
  items: ["SACH"],
});

state.user.name = "Linh"; // Valid: user has not been frozen.
state.items.push("BUT"); // Valid: items array has not been frozen.
```

Recursively freezing every layer can be useful for *plain data* records, but **is not a universal solution** for all structures. `Object.freeze(new Map())` does not prevent `map.set(...)`; many objects with internal state such as `Date`, I/O resources, and typed arrays have their own rules. With non-empty typed arrays, `Object.freeze` can even throw a `TypeError` in JavaScript. An arbitrary deep-freeze function should not be applied to these types.

### Where does `structuredClone` help?

In supported environments, `structuredClone(value)` can clone many structured data types such as objects, arrays, `Map`, `Set`, `Date`, `ArrayBuffer`, and typed arrays, while also handling circular references among supported types. **However, copying does not mean immutability**: both the original and the copy can still be modified independently. Some types like functions cannot be cloned by this mechanism; prototype semantics or internal data of custom classes should also not be assumed to be preserved. Clearly define the data-type contract before using it.

```ts
const originalCart = { lines: [{ sku: "SACH", quantity: 2 }] };
const clonedCart = structuredClone(originalCart);
clonedCart.lines[0].quantity = 7;
console.log(originalCart.lines[0].quantity); // 2.
```

If a system has many large objects, copying everything at every step can consume CPU, RAM, and put pressure on the garbage collector. In that case, **clear ownership, boundary snapshots, and copying only what changes** are usually better balanced than blind deep cloning.

## 5. Designing Ownership Boundaries in DOP

An easily testable function usually has the shape:

```text
validated input values + policy snapshot
          -> computation function
          -> new result or structured error
```

Stability does not come solely from the `Readonly` type. It also depends on the **data ownership contract**:

1. **Who creates the data?** An API adapter, a cache, a database, or a previous transformation?
2. **Who is allowed to modify the data?** Is there one exclusive owner or multiple concurrent writers?
3. **When does the data become a snapshot?** Before calling the function, before `await`, before enqueueing, or before logging?
4. **Does the result share references with the input?** If so, are the shared parts truly immutable?
5. **Can the recipient retain the data?** Is the result's lifetime longer than the lifetime or stability window of the underlying buffer?

Common policies:

| Policy | Rule | Example |
| --- | --- | --- |
| **Read-only view** | Recipient does not actively modify | Computation function reads records guaranteed unchanged by the caller. |
| **Exclusive ownership** | Only one component has write permission | A worker processes and reuses a private buffer in a batch. |
| **Immutable after creation** | Published values do not change | Order snapshot consisting of primitive fields and locked arrays. |
| **Copy-on-write** | Creates new regions when changing shared parts | Updating one branch of an immutable data structure. |
| **Ownership transfer** | Sender no longer uses the buffer after transfer | Sending an `ArrayBuffer` via `postMessage` with a transfer list on supported platforms. |

**Note:** "read-only" does not mean "stable." A `ReadonlyMap` on the receiving function's side does not prevent another place from mutating the underlying `Map`; the function may observe data from different points in time. When determinism is needed, require a **stable snapshot for the entire call**, not merely an interface named `Readonly`.

### Are mutable local variables forbidden?

No. For example, a `calculateTotal` function can use `let total = 0` to accumulate and then return the result. That variable belongs exclusively to a single invocation and is not accessed externally; the aliasing risk is far lower than updating `globalTotal`, a shared array, or a property on a singleton. For batch processing or SIMD, mutating an **exclusively owned buffer** may make more sense than continually creating copies. What must be explicit is the **side-effect boundary**.

## 6. End-to-End Example: Calculating Order Totals from a Snapshot Protected Against Silent Mutation

Suppose a service receives an order from HTTP and a price table from a cache. Business requirements:

- Each order has an `orderId` and at least one `{ sku, quantity }` line; `quantity` is a positive safe integer.
- Prices are in **Vietnamese Dong (VND)**, as non-negative safe integers; duplicate `sku` entries in the price table are rejected.
- The output consists of line amounts and the total amount; return an error if a price is missing or multiplication/addition exceeds the safe integer range.
- **The price table and quantities used in one calculation must be a stable snapshot**: another request cannot mutate data mid-calculation.

### 6.1. Value types and snapshot decoders

The following TypeScript code creates **new objects for each line**, freezes those new objects and their containing array, and only then passes them to business logic. It does not freeze objects owned by external callers.

```ts
type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: string }>;

type OrderLine = Readonly<{ sku: string; quantity: number }>;
type OrderSnapshot = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;
type PriceRow = Readonly<{ sku: string; unitPriceVnd: number }>;

type ReceiptLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  amountVnd: number;
}>;
type Receipt = Readonly<{
  orderId: string;
  lines: readonly ReceiptLine[];
  totalVnd: number;
}>;

function fail(error: string): Readonly<{ ok: false; error: string }> {
  return { ok: false, error };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseOrderSnapshot(raw: unknown): Result<OrderSnapshot> {
  if (!isRecord(raw)) return fail("Order must be a record");
  const orderId = raw.orderId;
  if (typeof orderId !== "string" || orderId.trim() === "") {
    return fail("orderId must be a non-empty string");
  }
  if (!Array.isArray(raw.lines) || raw.lines.length === 0) {
    return fail("lines must be a non-empty array");
  }

  const lines: OrderLine[] = [];
  for (const item of raw.lines as unknown[]) {
    if (!isRecord(item)) return fail("Order line is not a record");
    const { sku, quantity } = item;
    if (typeof sku !== "string" || sku.trim() === "") {
      return fail("sku must be a non-empty string");
    }
    if (typeof quantity !== "number" ||
        !Number.isSafeInteger(quantity) || quantity <= 0) {
      return fail("quantity must be a positive safe integer");
    }
    lines.push(Object.freeze({ sku, quantity }));
  }

  return {
    ok: true,
    value: Object.freeze({ orderId, lines: Object.freeze(lines) }),
  };
}

function parsePriceSnapshot(raw: unknown): Result<readonly PriceRow[]> {
  if (!Array.isArray(raw)) return fail("Price table must be an array");

  const seen = new Set<string>();
  const rows: PriceRow[] = [];
  for (const item of raw as unknown[]) {
    if (!isRecord(item)) return fail("Price row is not a record");
    const { sku, unitPriceVnd } = item;
    if (typeof sku !== "string" || sku.trim() === "") {
      return fail("Invalid product SKU");
    }
    if (typeof unitPriceVnd !== "number" ||
        !Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      return fail("Invalid VND unit price");
    }
    if (seen.has(sku)) return fail(`Duplicate sku in price table: ${sku}`);
    seen.add(sku);
    rows.push(Object.freeze({ sku, unitPriceVnd }));
  }
  return { ok: true, value: Object.freeze(rows) };
}
```

The two decoder functions perform validation at the boundary while also detaching data from external references. Within this contract, records contain only strings, numbers, and newly frozen arrays/records; thus the snapshot has no overlooked deeply nested mutable objects. If a `metadata` object field is later added, **the copying and ownership rules must be extended**, not silently assumed to remain valid.

### 6.2. Business function reads only snapshots and produces a new result

```ts
function calculateReceipt(
  order: OrderSnapshot,
  prices: readonly PriceRow[],
): Result<Receipt> {
  // The index is local state, never shared externally.
  const priceBySku = new Map<string, number>();
  for (const row of prices) priceBySku.set(row.sku, row.unitPriceVnd);

  const lines: ReceiptLine[] = [];
  let totalVnd = 0;
  for (const line of order.lines) {
    const unitPriceVnd = priceBySku.get(line.sku);
    if (unitPriceVnd === undefined) {
      return fail(`No price found for sku ${line.sku}`);
    }

    const amountVnd = line.quantity * unitPriceVnd;
    const nextTotal = totalVnd + amountVnd;
    if (!Number.isSafeInteger(amountVnd) ||
        !Number.isSafeInteger(nextTotal)) {
      return fail("Monetary amount exceeds safe integer limit");
    }
    lines.push(Object.freeze({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd,
      amountVnd,
    }));
    totalVnd = nextTotal;
  }

  return {
    ok: true,
    value: Object.freeze({
      orderId: order.orderId,
      lines: Object.freeze(lines),
      totalVnd,
    }),
  };
}
```

`priceBySku`, `lines`, and `totalVnd` are local to one calculation, so they can be mutated while constructing the result without creating external side effects. The function does not update `order`, does not modify the price table, does not call the cache, and does not save the receipt. **Precondition:** both parameters must be produced by the snapshot decoders (or an equivalent mechanism); the `readonly` signature alone does not guarantee the caller won't modify the original data.

### 6.3. Proving source mutations do not alter the result

```ts
const incomingOrder = {
  orderId: "DH-301",
  lines: [
    { sku: "SACH", quantity: 2 },
    { sku: "BUT", quantity: 1 },
  ],
};
const livePriceFeed = [
  { sku: "SACH", unitPriceVnd: 100000 },
  { sku: "BUT", unitPriceVnd: 5000 },
];

const orderResult = parseOrderSnapshot(incomingOrder);
const priceResult = parsePriceSnapshot(livePriceFeed);
if (!orderResult.ok || !priceResult.ok) {
  throw new Error("Could not create valid snapshots");
}

// External code mutates the data after snapshots were taken.
incomingOrder.lines[0].quantity = 99;
livePriceFeed[0].unitPriceVnd = 1;

const receipt = calculateReceipt(orderResult.value, priceResult.value);
if (!receipt.ok || receipt.value.totalVnd !== 205000) {
  throw new Error("Result does not match snapshot");
}
// 2 × 100000 + 1 × 5000 = 205000 VND.
```

The result **205,000 VND** uses data from the moment the snapshots were created, independent of subsequent edits to `incomingOrder` and `livePriceFeed`. If live arrays were passed directly into the function, a legitimate cache update between two processing steps could cause the calculation to mix values from different versions.

A stable price snapshot within a single request still does not automatically solve the problem of prices changing **at order placement time**. A real system may need `priceVersion`, effective timestamps, idempotency keys, and database transactions when saving receipts; those are separate business/infrastructure policies, not something implicitly derived from `Object.freeze`.

## 7. Asynchronous Interactions: Mutations Can Happen Between Two `await`s

Even in single-threaded JavaScript, async code can observe mutations to a shared object across suspension points:

```ts
const sharedPolicy = { discountPercent: 10 };

async function inspectPolicy(): Promise<[number, number]> {
  const before = sharedPolicy.discountPercent;
  await Promise.resolve();
  const after = sharedPolicy.discountPercent;
  return [before, after];
}

const pending = inspectPolicy();
sharedPolicy.discountPercent = 20;
// await pending returns [10, 20] in this illustrative sequence.
```

You do not need a multithreaded *data race* to hit bugs: as soon as a function yields execution, another party has the opportunity to mutate data the function assumed would stay consistent. If processing requires a fixed policy, **read a snapshot before `await`**, or use a system that provides consistent versioning.

```ts
async function priceWithStablePolicy(policy: Readonly<{ discountPercent: number }>) {
  const discountPercent = policy.discountPercent; // Capture a primitive value.
  await Promise.resolve();
  return 100000 * (100 - discountPercent) / 100;
}
```

In the example above, only a `number` is captured, so it carries no mutable reference. If the policy includes a list of discount tiers, an exchange-rate table, or nested objects, you must capture **all fields that need to stay consistent**, not just the outermost variable.

In environments with workers or threads genuinely sharing a `SharedArrayBuffer`, proper synchronization mechanisms such as `Atomics` or designs without shared writable regions are also required; a `readonly` in TypeScript does not replace these mechanisms.

## 8. Aliasing in Typed Arrays, Contiguous Memory, and ECS

Data-Oriented Design often focuses on data placement in memory, cache locality, batch processing loops, and SIMD. Here, **aliasing still exists, but may live at the byte/buffer level**, not just in ordinary objects.

### 8.1. `subarray()` is a view; `slice()` creates a data copy

```ts
const positions = new Float32Array([10, 20, 30, 40]);

const view = positions.subarray(1, 3); // Shares the ArrayBuffer.
const copy = positions.slice(1, 3);    // Allocates a new backing store.

view[0] = 99;
console.log(positions[1]); // 99, because view is an alias into the buffer.
console.log(copy[0]);      // 20, the copy was not altered.
```

Similarly, `new Float32Array(existing.buffer)` creates a view over the existing buffer, whereas `new Float32Array(existing)` creates a copy of the elements. For views with different `byteOffset` or lengths, watch out for **partially overlapping** memory regions; two views do not have to be completely identical to affect each other.

**Do not use `Object.freeze` as a general protection for typed arrays.** In JavaScript, freezing a non-empty typed array can throw an error; moreover, freezing an object holding a reference to a buffer does not make the bytes inside the buffer immutable. To take a snapshot, copy the needed slice of data or transfer ownership of the buffer and commit not to write from the old side.

### 8.2. ECS and intentional read/write access

Suppose a simulation system has two processing groups:

- `MovementSystem` reads `Velocity`, writes `Position`.
- `RenderSystem` reads `Position` to build a frame.

If both access the same component arrays, that is an intentional data-sharing relationship. There is no need to forbid all writes, but **ordering and phases** must be specified: update positions first and draw afterward, or render using a committed frame's position snapshot. If running in parallel, systems need a scheduler aware of read/write datasets, double buffering, or appropriate synchronization.

```mermaid
flowchart LR
    P[Position at frame n] --> M[MovementSystem]
    V[Velocity] --> M
    M --> Q[Position at frame n+1]
    Q --> R[RenderSystem]
    R --> O[Rendered frame]
```

**Performance note:** copying millions of components every frame can be very expensive. A system with clear ownership can write in place into an exclusive buffer and publish the result after updating, or alternate between two buffers. With SIMD, transformations over contiguous arrays are easier when it is known whether input and output regions overlap. Do not assume every piece of code using typed arrays will be automatically vectorized; benchmark on the target platform.

## 9. Choosing an Immutability Strategy for Data Volume

| Strategy | When worth using | Trade-offs and limits |
| --- | --- | --- |
| Create a new result record per transformation | Small to medium business data; reasoning prioritized | May incur additional allocations. |
| Snapshot at I/O boundaries or before `await` | Need consistency across a processing pass | Incurs snapshot capture cost; requires defining timing and scope. |
| Selectively copy changed branches | Deeply nested structures where only a small part changes | Requires discipline not to mutate parts still shared. |
| Persistent data structures | Multiple logical versions must coexist | Has node-management and access overhead; evaluate against actual operations. |
| Local mutation within an exclusive batch | Processing large datasets, hot loops | Must protect ownership and never leak the writable reference outside. |
| Double buffering / per-frame snapshots | Simulation, graphics, or cyclic processing | Costs an extra buffer; needs clear publish and buffer-swap rules. |
| Transferring `ArrayBuffer` | Isolating workers and avoiding copies when platform supports transfer | Sender's buffer may become detached and cannot continue to be used as before. |

Do not pick deep-clone for every call just because it feels "safe," and do not pick mutate-in-place just because it feels "fast." Measure the **working set, allocated objects, copy time, GC pressure, and cache miss cost**; then weigh them against the complexity of the ownership model. Sometimes a small snapshot before entering the domain is both easy to understand and fast enough. In hot paths, an exclusive buffer may be the better choice.

## 10. Testing Aliasing Bugs and Stability

To verify that a function truly preserves data boundaries, do not test only normal output values. Test whether **data is modified unintentionally or changes after taking a snapshot**.

| Test case | What it proves |
| --- | --- |
| Pass a valid order and snapshot the original | The calculation function does not alter input data. |
| After taking a snapshot, mutate quantity on the source object | Snapshot-based result does not change. |
| After taking a snapshot, mutate the price table in cache | A calculation pass still uses the locked price version. |
| Create a shallow copy and mutate a nested property | Test detects that original data is still affected, avoiding false assumptions about spread. |
| Use `subarray()` and write through the view | Explicitly confirms mutation of the underlying buffer. |
| Use `slice()` on a typed array and write through the copy | Confirms original data remains unchanged. |
| Call the function again with the same snapshot and policy | Result is equivalent by value, independent of hidden state. |
| Invalid data, missing price, or integer overflow | Returns an error before side effects occur. |
| Simulate a change between two `await`s | Function does not accidentally read policies from multiple versions. |

In JavaScript/TypeScript, `Object.freeze` can be used on **plain records owned by the test** to catch certain accidental mutations when running in strict mode. Note clearly: this is a **testing/defensive technique**, not a substitute for ownership design or dedicated buffer control.

### Signs to look for during code review

- A function accepts `Readonly<T>` yet directly returns a nested object from its input.
- An adapter passes an ORM entity or a `Map` directly from a cache into business logic.
- Multiple paths call `.push()`, `.sort()`, `.set()`, or assign properties on the same object without specifying who owns it.
- A copy only uses `{...obj}` or `[...array]` while elements are still mutable objects.
- A function reads the same configuration before and after an `await` without taking a snapshot.
- Multiple typed-array views share an `ArrayBuffer` while the author thinks they are independent arrays.
- An ECS system writes to a buffer that another system is reading, without a read/write schedule or frame commit.

## 11. Data Ownership Contract Template

When designing an API or a step in a processing pipeline, document:

```text
Input values and nested structure:
Data source (HTTP / cache / DB / buffer / another system):
Which fields can change and at what times:
Who owns the data and who has write permission:
May references be retained after the call:
Is a snapshot taken? When, what scope, is it versioned:
Do objects and buffers share memory regions:
Can the function modify inputs? If so, why and under what limits:
Does the result reference back into input data:
Invariants to guarantee before / after await or across workers:
Expected memory, allocation, copy, and GC costs:
Test cases for input preservation and preventing unintended aliasing:
```

**Practice exercise.** A service receives a `Cart` containing `lines`, `shippingAddress`, and `discountRules`. The data comes from a cache and is processed concurrently by two requests. One function uses `{ ...cart }` and then mutates `copy.lines[0].quantity` and `copy.shippingAddress.city`; another function performs an `await` before calculating discounts from `discountRules`. Identify every alias, write test cases demonstrating that original data is affected or can change during the wait, and then design a new version with **valid boundary snapshots and a dedicated computation function**. Measure and discuss whether to copy the entire cart or only the mutable branches the call will need. If `lines` is replaced by a typed array in batch processing, compare `.subarray()` and `.slice()` in terms of data ownership.

Immutability is not just a keyword or a freeze call. It is a **commitment to ownership and stability of data across processing boundaries**. When unintended writable aliases are eliminated, functions become easier to reason about, easier to test, and able to change representation without breaking business contracts. Meanwhile, in large loops, ECS, batches, or SIMD, mutation can still be appropriate if buffers have a clear owner, explicit publication timing, and no unexpected sharing.
