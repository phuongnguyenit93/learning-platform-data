# Combining Functions and Objects While Keeping Data Boundaries Clear

In **Data-Oriented Programming (DOP)**, separating data from processing does not mean a program cannot use classes or objects. Many applications still need objects to manage database connections, configuration, caches, service lifecycles, and communication with external systems. The key questions are **what the object is responsible for, which data the processing function receives, and whether the boundary between the two is testable**.

A pragmatic way to combine them is:

- **Business data:** structured values representing input and output contracts using records, lists, or suitable structures.
- **Processing functions:** take explicit data and parameters, compute or transform, and return new data; prefer no dependency on external state.
- **Orchestration and integration objects:** manage resources, call services, read/write data, execute side effects, and decide when to invoke processing functions.

This lesson belongs to the **Separating Data and Processing** chapter of the `DATA_ORIENTED_PROGRAMMING` module: the focus is keeping contracts and data flow transparent and reducing hard-to-control mutable state, while still leaving room for memory layout, batch processing, ECS, and SIMD when the problem genuinely calls for them.

## 1. Looking from Responsibilities Rather Than Choosing "Functions or Objects"

Consider the requirement: "When an order arrives, fetch current product prices, calculate the total, and save the receipt." There are three distinct groups of work:

1. **Reading external information:** receive HTTP requests, load the price catalog from storage.
2. **Computing by business rules:** multiply quantity by unit price, check amount limits, sum totals.
3. **Performing side effects:** persist the receipt, emit events, or respond to the caller.

If everything lives inside `Order.calculateAndSave()` and the `Order` object itself queries the database, mutates properties, looks up prices, and writes the result, then testing the formula depends on the entire storage system and object state. A connection change can impact the calculation part, which should not even need to know that connection exists.

We can set the boundaries as follows:

```mermaid
flowchart TD
    A[HTTP / CLI / background job] --> C[CheckoutService object]
    C --> B[parseCheckout function: validate input data]
    B -->|Command or error| C
    C --> D[CatalogPort: fetch price list snapshot]
    D --> C
    C --> E[calculateReceipt function]
    E -->|Result or business error| C
    C --> F[ReceiptStore: save receipt]
    F --> C
    C --> G[Returned result]
```

This diagram does not require every object to be stateless. For example, `CheckoutService` may hold dependencies, and an adapter may hold a connection pool. What must be protected is that **the receipt-calculation function does not secretly read global variables, call the database, or mutate an order shared by many places**.

## 2. Concrete Roles: Data, Functions, and Objects

| Component | Appropriate responsibility | Data crossing the boundary | Signs of a blurred boundary |
| --- | --- | --- | --- |
| Data record (DTO/value) | Express inputs, outputs, error codes, and invariants | Fields, types, units, lists | Data object opens connections, calls APIs, or writes to the database itself. |
| Business processing function | Check rules, calculate, filter, aggregate, transform | Inputs and dependencies as **values** passed explicitly | Function accesses singletons, system time, or hidden config to compute results. |
| Orchestration object (*service*) | Direct step ordering, obtain snapshots, call functions, manage results | Command → reference data → receipt | All business formulas and temporary state are stuffed into many mutable properties. |
| I/O adapter | Read/write, paginate, retry, cache, translate protocols | HTTP/DB data → contracted values | Returns live database records or ORM entities for the domain to mutate directly. |
| Resource-managing object | Manage lifecycle of sockets, transactions, pools, buffers | Handles and bounded operations | Object becomes the holder of both business state and calculation logic. |

This division is based on **dependency scope and data ownership**, not syntax. A method on an immutable value object can also be a clear calculation; a standalone function can still cause side effects if it reads/writes global state. Do not treat `class` as automatically wrong or `function` as automatically pure.

### What Must a Contract Disclose?

For every boundary, describe at least:

- **Types and meanings:** what fields the data has and what units are used (Vietnamese Dong, milliseconds, meters, etc.).
- **Validity:** which values are allowed, and whether missing, empty, duplicate, or out-of-range values are permitted.
- **Ownership:** who may mutate data; whether the receiver may retain references after the call.
- **Stability:** whether data is a point-in-time snapshot or can change mid-calculation.
- **Errors and side effects:** how business errors are represented; which steps may access the network, write data, or emit events.
- **Ordering and repeatability:** whether outputs depend on input order; whether calling again with the same data produces the same result.

When contracts are explicit, you can swap adapter layers, change persistence mechanisms, or replace algorithms without forcing other parts to guess how an object behaves internally.

## 3. Running Example: Calculating and Saving a Receipt

Suppose each order consists of an order ID and `{ sku, quantity }` lines. Unit prices come from a trusted source, not from client-submitted data. Money is counted in integer **VND**, with no tax or shipping fees within this example's scope.

To avoid miscalculations using JavaScript's `number` type, the contract requires all unit prices, line amounts, and totals to be safe integers; if exceeded, the function returns an error. Prices are treated as a stable snapshot for a single order calculation.

### 3.1. Defining Data Structures

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type CheckoutCommand = Readonly<{
  orderId: string;
  lines: readonly OrderLine[];
}>;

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

type Result<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

const fail = (error: string): Result<never> => ({ ok: false, error });
```

`Readonly` and `readonly` indicate intent not to mutate received data. However, they are TypeScript-level constraints, **not runtime deep-freezing mechanisms**. If an array or `Map` is still held and mutated elsewhere, the function can observe changing data. Real boundaries also need conventions for **snapshots, copying, or ownership transfer**.

### 3.2. Validating External Data at the Boundary

Data from JSON has the actual type `unknown`. Its structure must be validated before entering business functions; casting `as CheckoutCommand` does not validate values at runtime.

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function parseCheckout(raw: unknown): Result<CheckoutCommand> {
  if (!isRecord(raw)) return fail("Order must be a record");
  if (typeof raw.orderId !== "string" || raw.orderId.trim() === "") {
    return fail("orderId must be a non-empty string");
  }
  if (!Array.isArray(raw.lines) || raw.lines.length === 0) {
    return fail("lines must be a list with at least one item");
  }

  const lines: OrderLine[] = [];
  for (let index = 0; index < raw.lines.length; index++) {
    const row: unknown = raw.lines[index];
    if (!isRecord(row)) return fail(`lines[${index}] is invalid`);
    if (typeof row.sku !== "string" || row.sku.trim() === "") {
      return fail(`lines[${index}].sku must be a non-empty string`);
    }
    if (typeof row.quantity !== "number" ||
        !Number.isSafeInteger(row.quantity) || row.quantity <= 0) {
      return fail(`lines[${index}].quantity must be a positive integer`);
    }
    lines.push({ sku: row.sku, quantity: row.quantity });
  }

  // Create fresh data without retaining references to the external array.
  return { ok: true, value: { orderId: raw.orderId, lines } };
}
```

The decoder function **does not call the database** and does not mutate the payload. It validates and produces a new data structure. In production systems, a schema validation library can be used, while still defining the same business constraints and appropriate error messages.

### 3.3. Placing the Calculation in an Independent Processing Function

```ts
function calculateReceipt(
  command: CheckoutCommand,
  prices: ReadonlyMap<string, number>,
): Result<Receipt> {
  const lines: ReceiptLine[] = [];
  let totalVnd = 0;

  for (const line of command.lines) {
    const unitPriceVnd = prices.get(line.sku);
    if (unitPriceVnd === undefined) {
      return fail(`Price not found for product ${line.sku}`);
    }
    if (!Number.isSafeInteger(unitPriceVnd) || unitPriceVnd < 0) {
      return fail(`Invalid unit price for product ${line.sku}`);
    }

    const amountVnd = line.quantity * unitPriceVnd;
    const nextTotal = totalVnd + amountVnd;
    if (!Number.isSafeInteger(amountVnd) ||
        !Number.isSafeInteger(nextTotal)) {
      return fail("Line amount or total exceeds safe integer limit");
    }

    lines.push({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd,
      amountVnd,
    });
    totalVnd = nextTotal;
  }

  return {
    ok: true,
    value: { orderId: command.orderId, lines, totalVnd },
  };
}
```

This function only performs calculations with the passed-in data. **Preconditions:** `command` has passed through `parseCheckout` (or an equivalent validator) and `prices` is a stable snapshot during the call; if exporting this function as a standalone API for untrusted callers, re-validate the corresponding constraints at that boundary. `lines` and `totalVnd` are local variables mutated during computation; **DOP does not require eliminating all local variables**, but prioritizes limiting mutable state shared externally. The function does not modify `command`, update `prices`, decide where to fetch prices from, or save the receipt.

Example input:

```json
{
  "orderId": "DH-208",
  "lines": [
    { "sku": "SACH", "quantity": 2 },
    { "sku": "BUT", "quantity": 3 }
  ]
}
```

If the price snapshot has `SACH = 120000` and `BUT = 5000`, the output from the calculation function is:

```json
{
  "orderId": "DH-208",
  "lines": [
    { "sku": "SACH", "quantity": 2, "unitPriceVnd": 120000, "amountVnd": 240000 },
    { "sku": "BUT", "quantity": 3, "unitPriceVnd": 5000, "amountVnd": 15000 }
  ],
  "totalVnd": 255000
}
```

### 3.4. Using an Orchestration Object and Adapters to Handle I/O

The orchestration layer only holds dependencies. Two interfaces (*ports*) make permitted external operations explicit:

```ts
interface CatalogPort {
  // Returns a price snapshot stable for the duration of one calculation.
  findPrices(skus: readonly string[]): Promise<ReadonlyMap<string, number>>;
}

interface ReceiptStore {
  save(receipt: Receipt): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly catalog: CatalogPort,
    private readonly receipts: ReceiptStore,
  ) {}

  async checkout(raw: unknown): Promise<Result<Receipt>> {
    const parsed = parseCheckout(raw);
    if (!parsed.ok) return { ok: false, error: parsed.error };

    const skus = [...new Set(parsed.value.lines.map(line => line.sku))];
    const prices = await this.catalog.findPrices(skus);

    const calculated = calculateReceipt(parsed.value, prices);
    if (!calculated.ok) return calculated;

    await this.receipts.save(calculated.value);
    return calculated;
  }
}
```

One concrete adapter can implement `CatalogPort` using SQL, HTTP, or a cache. Another adapter implements `ReceiptStore` using a database transaction. **The `calculateReceipt` function does not need to change when swapping adapters**, as long as incoming data satisfies the same contract.

The example deliberately separates business errors (missing price, invalid data) from infrastructure errors (network disconnect, failed write). In a deployed system, adapters or higher-level orchestrators need dedicated policies for infrastructure errors, logging, retries, and transactions. Retried requests also need an **idempotency** mechanism keyed by request/order ID to avoid saving duplicate receipts; the illustrative snippet does not guarantee this property on its own.

## 4. Protecting Data Boundaries When Objects Have State

Clear boundaries do not come solely from function signatures. You must know which object owns data, when data changes, and who can observe those changes.

| Risk | Example | How to handle |
| --- | --- | --- |
| Sharing mutable references | Adapter returns a `Map` concurrently updated by a cache; function reads prices from two points in time | Return an independent snapshot or stable data version for the entire calculation. |
| Leaking infrastructure entities | Domain receives an ORM object attached to a session whose getters can query the DB | Convert into plain data records before the domain boundary. |
| Hidden state | Calculation function reads `globalDiscount` or `Date.now()` | Pass discounts and effective timestamps as explicit parameters. |
| Sharing result objects | Service hands an internal array to caller and keeps mutating it | Create a new result; freeze or transfer ownership when runtime guarantees are needed. |
| Unsynchronized multiple copies | Saving receipt from one price snapshot while responding to customer using newly updated prices | Return data from the calculated receipt itself, recording timestamp/price version. |
| Side effects mixed with calculation | Summation function saves each line as it loops and errors midway | Finish validation and calculation first; control persistence at a separate boundary. |

`readonly` is no substitute for concurrency control, ownership protocols, or transactions. In particular, an object may wrap shared memory: a wrapper with no mutating methods can still observe mutations made by another component.

### Pass Only the Data a Function Needs

Instead of passing an `ApplicationContext` containing databases, caches, loggers, users, and configuration, the receipt calculation function only needs `CheckoutCommand` and a price snapshot. This makes the contract reflect true business dependencies and reduces the chance of accidentally pulling I/O into processing.

For time-dependent calculations, pass `effectiveAt` or a snapshot of rules active at a specific point in time. For configuration-dependent calculations, pass a `PricingPolicy` with meaningful fields. If a policy is complex, it can be represented as an injected function, provided its side effects and determinism are clearly documented.

## 5. When to Use Functions vs. Objects?

Frame the question around *responsibilities and lifecycles* rather than programming paradigm labels.

| Scenario | Usually sensible choice | Why |
| --- | --- | --- |
| Format conversion, filtering, or aggregating data | Function taking and returning values | Simple to experiment with, test, and run in batches. |
| Business formula with clear inputs | Pure function or side-effect-free method on a value object | Keeps results predictable, reduces hidden state. |
| Managing connection pools, sockets, file handles | Object with lifecycle | Needs to acquire and release resources. |
| Calling multiple data sources then saving results | Service/orchestration object with ports | Separates I/O management from calculation logic. |
| Object representing an entity with long-lived identity | Object or handle with explicit access contract | Identity and lifecycle matter, though not every operation belongs inside the entity. |
| Processing millions of elements with one formula | Batch-processing function over suitable arrays/buffers | Can improve memory locality; benchmark to choose actual structure. |

There is no need to write a service class for every small function. If the application only needs to transform one list into another, a standalone function suffices. Conversely, when dependencies need orchestration, using an object as a lifecycle boundary often makes the system easier to manage.

## 6. Testing at Boundaries Instead of Booting the Whole System

Separation enables testing at two levels:

**Testing calculation rules:** supply fixed data and a price snapshot, then verify the result. No database, HTTP, or service object is needed.

```ts
const command: CheckoutCommand = {
  orderId: "DH-208",
  lines: [
    { sku: "SACH", quantity: 2 },
    { sku: "BUT", quantity: 3 },
  ],
};

const prices = new Map([
  ["SACH", 120000],
  ["BUT", 5000],
]);

const result = calculateReceipt(command, prices);
if (!result.ok || result.value.totalVnd !== 255000) {
  throw new Error("Incorrect receipt calculation");
}
```

**Testing orchestration:** build fake adapters that count calls and store data in memory. Verify that invalid data is rejected before calling the catalog, missing prices never call `save`, and valid data calls `save` once with the computed receipt. Also test adapter exceptions and verify transaction or retry mechanisms match policy.

Worthwhile test cases:

1. Valid data: `2 × 120000 + 3 × 5000 = 255000` VND.
2. `quantity = 0`, `NaN`, or missing price: structured error and no receipt persisted.
3. Integer values exceeding safe limits: function reports an error before any side effect occurs.
4. Reordered lines: output preserves line order and total remains correct.
5. Adapter supplies a consistent price snapshot throughout the calculation.
6. Same request resent: verify idempotency at the storage or orchestration boundary according to actual policy.

Specifically, do not mock deep inside `calculateReceipt`: input and output data are enough to verify the formula. Mocks are useful at **infrastructure ports**, where external interactions need verification.

## 7. Extending to Data-Oriented Optimizations: AoS, SoA, ECS, Batch, and SIMD

Separating functions and objects also helps when scaling up to large problems: business data can remain simple at the API boundary while the processing core uses a more optimal layout without leaking storage details across the whole app.

Suppose a simulation has millions of entities with coordinates `x`, `y` and velocities `vx`, `vy`:

```ts
// Easy to exchange and read: Array of Structures (AoS).
type Motion = Readonly<{ x: number; y: number; vx: number; vy: number }>;
const motions: readonly Motion[] = [
  { x: 1, y: 2, vx: 0.5, vy: 0 },
  { x: 3, y: 4, vx: 0.2, vy: -0.1 },
];

// Columnar processing form: Structure of Arrays (SoA).
type MotionBuffers = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

function advanceX(buffers: MotionBuffers, dt: number): Float32Array {
  if (buffers.x.length !== buffers.vx.length) {
    throw new Error("Arrays x and vx must have the same length");
  }
  const nextX = new Float32Array(buffers.x.length);
  for (let i = 0; i < nextX.length; i++) {
    nextX[i] = buffers.x[i] + buffers.vx[i] * dt;
  }
  return nextX;
}
```

An adapter can convert AoS records into SoA buffers at the processing boundary. `advanceX` takes only the required arrays and produces a new result; another orchestration object decides when to update simulation state. Contiguous numeric arrays can support sequential memory access, batch processing, and on suitable platforms, vectorization/SIMD. Even so, **benchmarking is mandatory**: JavaScript does not guarantee every loop over `Float32Array` is SIMD-vectorized, and `Float32Array` has floating-point precision error.

With **ECS (Entity Component System)**, an object/handle may represent an entity ID or hold system lifecycle; components are data, and systems process entity groups possessing the required components. Clear boundaries allow a system to process `Position` together with `Velocity` without embedding update methods inside each entity object.

Account for the cost of AoS ↔ SoA conversions, buffer allocations, state synchronization, and writing results back. When processing only a few records, conversion steps can cost more than memory locality gains. The goal remains **getting the contract right first, measuring real bottlenecks, and then optimizing processing and data layout**.

## 8. Design Mistakes to Spot

| Symptom | Consequence | How to adjust |
| --- | --- | --- |
| `Order` loads price lists, calculates totals, and saves receipts itself | Hard to test independently; infrastructure dependencies leak into business logic | Order data is a record; calculation function uses price snapshot; service orchestrates I/O. |
| A function takes an entire service container | Hidden dependencies, easy to introduce unintended side effects | Pass only the exact values the operation needs. |
| All calculation state is held in service properties | Concurrent requests easily interfere with one another | Use local variables per invocation; keep the service primarily for dependencies. |
| `Readonly<T>` is treated as deep immutability | Other code still mutates nested arrays, `Map`s, or objects | Agree on ownership, create snapshots, copy/freeze when needed. |
| Domain receives ORM entities directly | Reading fields may trigger queries or depend on sessions | Convert entities to DTOs/values in adapters. |
| SoA optimizations exposed across every API | Many parts of the system depend on internal memory layout | Place conversion adapters at boundaries; keep business interfaces meaningful. |
| Creating a class just to wrap a simple addition | Increases component count and boilerplate calls | Use functions directly when there is no lifecycle or state to manage. |

## 9. A Reusable Design Template

Before implementing a business flow combining functions and objects, fill in these questions:

```text
Business flow name and expected outcome:
External inputs, source, and trust level:
Validated DTO/value: fields, units, constraints:
Business function: inputs -> outputs and error branches:
Explicit dependency values to pass (prices, timestamps, policies):
Required objects/adapters and resources they own:
Which steps may read/write network, DB, files, or emit events:
Data ownership, snapshots, and mutation policy:
Infrastructure error handling, transactions, retries, idempotency:
Pure business test cases and orchestration test cases:
Data volume, working set, and reason for optimization (if any):
```

**Practice exercise.** Extend the receipt example with a time-limited discount campaign. Design `PricingPolicy` as explicit data containing policy ID, effective period, and discount amount; pass the policy snapshot into `calculateReceipt`, or write a separate post-discount calculation function. Decide where validity is checked, where time is read, where the receipt is saved, how expired-policy errors are represented, and how to guarantee a single calculation uses **one policy version**. Then write test cases with fixed timestamps, invalid policies, and retried requests.

When combining functions and objects along these boundaries, programs still benefit from object-oriented encapsulation and resource management while keeping data processing transparent, easy to test, and easy to change representations. This provides a solid foundation to start with an understandable design, then adopt batch processing, memory layout optimization, ECS, or SIMD when measurements prove they help.
