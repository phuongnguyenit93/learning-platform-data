# Choosing Representations by Usage Contract Instead of Habit

## Objective

When starting a feature, we often pick data types out of habit: every entity is a class, every collection is an array, every field goes into one object—or conversely, everything is converted into numeric arrays to "optimize." Those habits may work on small examples yet quickly reveal limits as reading, updating, and processing requirements evolve.

In **Data Oriented Programming**, the question that precedes data structures is:

> **What usage contracts must the data satisfy, who will access it, which operations happen frequently, and what correctness properties must be maintained?**

This lesson belongs to the **Data Representation** chapter. We will choose representations from practical requirements—starting with order data, then organizing for reading a single record, updating a line item, batch aggregation, and leveraging memory locality. This also bridges understandable designs with minimal mutable state to choices like **AoS, SoA, ECS, batch processing, and SIMD** when performance becomes a justified requirement.

After completing this lesson, you should be able to:

- Write a **usage contract** before picking a class, object, array, map, or buffer.
- Distinguish **business domain models**, **query representations**, **fast-processing representations**, and **data interchange representations**.
- Select structures based on operations, frequency, scale, and invariant rules rather than a blanket rule of "use structure X everywhere."
- Recognize costs of conversion, syncing multiple representations, copying, ownership, and numeric buffer limits.
- Verify that multiple representations yield the exact same business result before comparing performance.

## 1. What Does a "Usage Contract" Include?

A usage contract is the set of conditions that data and access patterns must satisfy. It is broader than type definitions in a programming language.

| Contract Component | Questions to Answer | Order Example |
| --- | --- | --- |
| **Semantics** | What does a field mean, what unit applies, and which rules hold? | `unitPriceVnd` is the line price at order creation; amounts use VND |
| **Structure and invariants** | Which fields are required, and which values are invalid? | `quantity` is a positive integer; each `lineId` is unique within an order |
| **Read operations** | Lookup by ID, full scan, filter by status, or lookup by customer? | Detail page fetches one `orderId`; report scans `paid` orders |
| **Write operations** | Edit one field or produce a new version? Who can write? | Order processor updates quantity; reports are read-only |
| **Scale and frequency** | How many elements, how often read, and in which environment? | Few thousand orders in UI, millions of lines in aggregation batches |
| **Consistency** | Do readers need the same version, same order, or instant updates? | Reports must read a consistent snapshot |
| **Integration** | Through which JSON, database, worker, or API does data travel? | JSON returns plain data; `Map` is used internally for lookups |

**Semantic contracts always come before layout optimization.** If unit price means the price at sale time, switching to a column of current catalog prices just to save memory will corrupt historical reports. No matter how fast access is, a wrong result is an unacceptable design.

### Running Scenario

A sales system must serve four needs:

1. Open an order's details by order ID, including its line items.
2. Update a line item's quantity after validating an update command.
3. Compute the total value of paid orders.
4. Once data grows large, run multiple analytical passes over quantities and unit prices.

Let us state the assumptions of this example explicitly:

- The `paid` status counts toward the **paid order total metric in this example**; `pending` and `cancelled` are excluded. This is not a formal accounting revenue-recognition rule.
- An order contains one or more line items. Line total equals `quantity × unitPriceVnd`; order total equals the sum of its lines. Taxes, shipping, refunds, discounts, and foreign currencies are excluded.
- Monetary values are integers in **Vietnamese Dong**. In JavaScript, both products and accumulated sums must stay within `Number.isSafeInteger`; applications with larger values need a more suitable numeric type.
- `lineId` is unique within an order, and `id` is unique across the order set. These constraints must be checked upon receiving data, not inferred solely from TypeScript declarations.

## 2. Canonical Representation Aligned with Business Meaning

For a detail page needing every line item, an **object containing an array of lines** is natural and readable:

```ts
type OrderStatus = "pending" | "paid" | "cancelled";

type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

const orders: readonly Order[] = [
  {
    id: "O-301",
    customerId: "C-01",
    status: "paid",
    lines: [
      { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
      { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
    ],
  },
  {
    id: "O-302",
    customerId: "C-02",
    status: "pending",
    lines: [
      { lineId: "L-3", sku: "P-03", quantity: 1, unitPriceVnd: 250_000 },
    ],
  },
  {
    id: "O-303",
    customerId: "C-01",
    status: "paid",
    lines: [
      { lineId: "L-4", sku: "P-04", quantity: 3, unitPriceVnd: 120_000 },
    ],
  },
  {
    id: "O-304",
    customerId: "C-03",
    status: "paid",
    lines: [
      { lineId: "L-5", sku: "P-05", quantity: 1, unitPriceVnd: 200_000 },
    ],
  },
];
```

The `Order` record groups fields sharing the **same semantics and lifecycle**. Each `OrderLine` retains the `unitPriceVnd` locked in for that line; changing prices in the product catalog later will not alter historical orders.

| Order | Status | Line Totals (VND) | Order Total (VND) | Counted in Report? |
| --- | --- | --- | ---: | --- |
| O-301 | paid | 2 × 150,000; 1 × 80,000 | **380,000** | Yes |
| O-302 | pending | 1 × 250,000 | 250,000 | No |
| O-303 | paid | 3 × 120,000 | **360,000** | Yes |
| O-304 | paid | 1 × 200,000 | **200,000** | Yes |
| **Calculated Total** | | | **940,000** | 3 orders |

A computation function over pure data:

```ts
function orderAmountVnd(order: Order): number {
  let total = 0;

  for (const line of order.lines) {
    const lineAmount = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineAmount)) {
      throw new Error("Giá trị dòng vượt giới hạn số nguyên an toàn");
    }

    total += lineAmount;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Giá trị đơn vượt giới hạn số nguyên an toàn");
    }
  }

  return total;
}

function sumPaidOrdersVnd(data: readonly Order[]): number {
  let total = 0;

  for (const order of data) {
    if (order.status !== "paid") continue;

    total += orderAmountVnd(order);
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng báo cáo vượt giới hạn số nguyên an toàn");
    }
  }

  return total;
}

console.log(sumPaidOrdersVnd(orders)); // 940000
```

These functions do not mutate passed-in data. `Readonly` and `readonly OrderLine[]` only express and check contracts at **compile time**; they do not freeze JavaScript objects at runtime. When data comes from an API, validate field presence, types, bounds, and uniqueness before treating it as valid `Order` values.

**Initial choice:** this nested representation fits "fetch one order and display its lines" because all needed info sits in one data tree without assembling from multiple tables or buffers.

## 3. A New Requirement May Call for Another Representation

The detail page needs a full order object. However, **looking up an order by `id`** calls for direct querying rather than scanning an array every time:

```ts
function indexOrdersById(data: readonly Order[]): ReadonlyMap<string, Order> {
  const index = new Map<string, Order>();

  for (const order of data) {
    if (index.has(order.id)) {
      throw new Error(`Trùng mã đơn hàng: ${order.id}`);
    }
    index.set(order.id, order);
  }

  return index;
}

const ordersById = indexOrdersById(orders);
console.log(ordersById.get("O-303")?.customerId); // C-01
```

With `n` orders, a `find` scan over an array has **O(n)** worst-case complexity. Building an index takes roughly **O(n)** extra time and memory; `Map.get` has **expected O(1)** cost under normal conditions. If a user searches only once across a few orders, index construction may be unnecessary. If a lookup page runs repeatedly, an index makes sense.

Points to clarify:

- The `Map<string, Order>` above is a **derived auxiliary representation**: values still point to existing `Order` objects. It neither copies nor makes them immutable.
- `ReadonlyMap` helps type-checked API consumers avoid calling `set`/`delete` via that reference; it does not block a writable alias or untyped runtime JavaScript.
- If the `orders` collection is replaced with a new version, the old index must be **rebuilt or updated in a controlled manner**. Using a stale index with new data causes consistency bugs.
- `Map` is not a standard JSON exchange format; when returning from an API, convert to an object or array per the API contract.

**There is no conflict when one business domain uses multiple representations**: `Order[]` is convenient for iteration, `Map` is convenient for lookup, and JSON is convenient for network transport. Each serves a specific contract.

### Avoid Confusing Storage Data with Presentation Data

For example, an order detail API may only need specific fields:

```ts
function toOrderDetail(order: Order) {
  return {
    orderId: order.id,
    status: order.status,
    items: order.lines.map(({ sku, quantity, unitPriceVnd }) => ({
      sku,
      quantity,
      unitPriceVnd,
    })),
    amountVnd: orderAmountVnd(order),
  };
}

console.log(toOrderDetail(orders[0]!));
// orderId: "O-301", status: "paid", items: [...], amountVnd: 380000
```

`toOrderDetail` is a **data projection**: it shapes output to match the receiver's contract. The receiver need not know about `lineId` or internal `Map` structures if those are outside the API contract. Conversely, if the UI must act on individual lines, expose a stable line identifier in the API rather than relying on mutable array positions.

## 4. Update Contracts Govern Representation and Sharing

A read-only view and an edit screen have different needs. Both may use `Order`, yet must agree on **who holds write rights**, which data is a snapshot, and which references may be retained.

Example of an update function **returning a new order**:

```ts
function withLineQuantity(
  previous: Order,
  lineId: string,
  nextQuantity: number
): Order {
  if (!Number.isSafeInteger(nextQuantity) || nextQuantity <= 0) {
    throw new Error("Số lượng phải là số nguyên dương an toàn");
  }

  if (!previous.lines.some((line) => line.lineId === lineId)) {
    throw new Error("Không tìm thấy dòng hàng");
  }

  return {
    ...previous,
    lines: previous.lines.map((line) =>
      line.lineId === lineId
        ? { ...line, quantity: nextQuantity }
        : line
    ),
  };
}

const changed = withLineQuantity(orders[0]!, "L-1", 4);

console.log(orderAmountVnd(orders[0]!)); // 380000
console.log(orderAmountVnd(changed));    // 680000
```

The function allocates a new order object, a new lines array, and a new line object at the modified item. Unchanged lines can be **reused by reference**, provided all consumers obey the contract not to mutate shared data. This is **controlled structural sharing**, not deep-copying everything.

If another layer holds a mutable reference to an old line item and modifies `quantity`, both versions can be corrupted. Therefore, choosing immutable representations must go hand in hand with ownership rules and data-exposure boundaries. `const`, `Readonly<T>`, top-level spread, or shallow `Object.freeze` do not substitute for alias analysis.

| Scenario | Representation and Policy to Consider |
| --- | --- |
| UI edits an order and allows canceling | Separate draft copy, controlled updates, never mutate stored objects directly |
| Multiple screens read the same snapshot | Immutable objects may be shared per contract |
| Very large task with a single exclusive writer | In-place updates inside an owned buffer can cut copying |
| Two services concurrently update inventory | Enforce atomic updates at the authoritative store; cloning a local object is insufficient |

The goal of Data Oriented Programming is **making state, boundaries, and transformation flows explicit**, not banning every local variable or in-place write. A loop writing into a buffer it exclusively owns can still be clean and efficient.

## 5. Shifting Access Requirements: Scanning Many Lines with AoS and SoA

The nested `Order` records in Section 2 resemble **Array of Structures (AoS)**: data is grouped per order and per line. If a report only needs quantities, unit prices, and a paid flag, traversing many objects can be less suitable than placing matching fields side by side in memory.

**Structure of Arrays (SoA)** shifts the view from "which fields does each line have?" to "where are all the quantities, and where are all the unit prices?" It is a **scan-oriented representation**, not an automatic replacement for the domain model.

```text
AoS (logical): [line 1: quantity, price, paid]
               [line 2: quantity, price, paid]
               [line 3: quantity, price, paid] ...

SoA (logical): quantity  -> [2, 1, 1, 3, 1]
               priceVnd  -> [150000, 80000, 250000, 120000, 200000]
               paidFlag  -> [1, 1, 0, 1, 1]
```

Each position `i` across the three columns must represent **the exact same line item**. Here, `paidFlag` is duplicated for every line belonging to a paid order. To compute the revenue total, the projection does not need `id`, `customerId`, or `sku`; if per-customer reporting is needed later, add a customer ID column or mapping.

### Building Columnar Representations from Validated Data

```ts
type RevenueColumns = Readonly<{
  quantity: Float64Array;
  unitPriceVnd: Float64Array;
  paidFlag: Uint8Array;
}>;

function toRevenueColumns(data: readonly Order[]): RevenueColumns {
  const lineCount = data.reduce(
    (count, order) => count + order.lines.length,
    0
  );

  const quantity = new Float64Array(lineCount);
  const unitPriceVnd = new Float64Array(lineCount);
  const paidFlag = new Uint8Array(lineCount);

  let i = 0;
  for (const order of data) {
    for (const line of order.lines) {
      quantity[i] = line.quantity;
      unitPriceVnd[i] = line.unitPriceVnd;
      paidFlag[i] = order.status === "paid" ? 1 : 0;
      i++;
    }
  }

  return { quantity, unitPriceVnd, paidFlag };
}

function sumRevenueColumns(data: RevenueColumns): number {
  const n = data.quantity.length;

  if (
    data.unitPriceVnd.length !== n ||
    data.paidFlag.length !== n
  ) {
    throw new Error("Các cột phải có cùng số phần tử");
  }

  let total = 0;
  for (let i = 0; i < n; i++) {
    if (data.paidFlag[i] !== 1) continue;

    const value = data.quantity[i]! * data.unitPriceVnd[i]!;
    if (!Number.isSafeInteger(value)) {
      throw new Error("Giá trị dòng không an toàn");
    }

    total += value;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng báo cáo không an toàn");
    }
  }

  return total;
}

const revenueColumns = toRevenueColumns(orders);
console.log(sumRevenueColumns(revenueColumns)); // 940000
console.log(sumPaidOrdersVnd(orders));           // 940000
```

**Important condition:** `toRevenueColumns` assumes input has already been validated so `quantity` and `unitPriceVnd` are safe non-negative integers (with quantity > 0), and `lines` is a valid array. `Float64Array` stores integers within JavaScript's **safe integer** range accurately, yet does not automatically verify business validity. Here `Float64Array` is used for both quantity and price to avoid `Uint32Array` silently truncating/wrapping values exceeding 32-bit bounds.

`toRevenueColumns` traverses orders once to count lines and again to populate columns. With `n` orders and `m` line items, conversion takes **O(n + m)** time plus **O(m)** extra memory for three arrays. When running only a single report, conversion can make total runtime **slower** than scanning AoS directly. If one dataset is scanned repeatedly to compute many metrics, columnar organization has a chance to pay off.

Element storage in the three `TypedArray` buffers above is roughly **8 + 8 + 1 = 17 bytes per line** (excluding buffer headers, objects, and alignment); this covers only the numeric data of **the projection**, not full order memory.

### Why Can Columnar Layouts Be Fast?

CPUs typically fetch memory in cache lines. Sequentially scanning numeric elements in a single array can utilize cache lines efficiently. With AoS as scattered JavaScript objects, a loop may chase references across disparate memory locations; actual cost depends on how the runtime optimizes object layouts.

Comparison table:

| Criterion | AoS / Nested Objects | SoA / Numeric Columns |
| --- | --- | --- |
| Reading or editing a whole order | Convenient | Requires reconstructing an order from multiple columns and mappings |
| Repeated scans over a few fields | May traverse many objects | Suitable candidate for optimizing sequential access |
| Maintaining `id`, customer, lines, status | Clear within one data tree | Requires columns/mappings and alignment invariants |
| Changing status or adding/removing lines | Relatively easy to express | Must update all columns synchronously |
| Converting from JSON API | Close to interchange format | Needs a projection and allocation step |
| Working with SIMD | Unnatural for per-column numeric math | More favorable if tooling/runtime supports it |

**Never assume SoA is always faster than AoS.** Efficiency depends on size, scan count, branches, JIT, allocations, conversion overhead, and execution platform. Claims of speedup must be verified with representative benchmarks.

### Watch Out for "Views" and Buffer Ownership

One `TypedArray` can have multiple views into the same backing memory:

```ts
const data = new Float64Array([10, 20, 30, 40]);
const view = data.subarray(1, 3);

view[0] = 99;
console.log(data[1]); // 99: subarray does not copy

const isolated = data.slice(1, 3);
isolated[0] = 77;
console.log(data[1]); // 99: TypedArray.slice copies elements
```

Therefore, write access is not tied solely to the variable name `data`; check who holds **views** and the underlying **ArrayBuffer**. Partitioning batch work can assign non-overlapping slice views. If multiple workers write to shared memory, apply proper synchronization rules. `Readonly<RevenueColumns>` does not make `TypedArray` elements immutable at runtime.

## 6. When Should You Think About ECS, Batching, and SIMD?

**ECS (Entity–Component–System)** commonly fits games or simulations: very many entities share sets of components, and systems read/write specific components. For example, a system needing only position and velocity can scan `Position` and `Velocity` columns without reading each entity's name, sprite, or history.

```text
Entity ID    Position    Velocity    Health
    1        (2, 3)      (1, 0)        90
    2        (4, 6)      (0, 1)        75
    3        (8, 1)     (-1, 0)       100

MovementSystem: reads Position + Velocity, writes Position
HealthSystem:   reads and updates Health by its own rules
```

ECS is an **organization of components and systems** that enables cache-friendly storage. It is not a prescription for every sales system: if modeling orders in ECS makes business operations harder with no measurable gain, keep the simpler model.

**Batch processing** fits when operations can be grouped into batches or streams of many records. For instance, reading 10,000 rows at once from a source, validating, computing local totals, and merging results. A batch contract must state whether batches are idempotent/retryable, whether duplicates are allowed, and at what point data must be consistent.

**SIMD (Single Instruction, Multiple Data)** executes one operation across multiple elements in vector lanes. Contiguous numeric columns are more conducive to vectorization, yet using `TypedArray` in TypeScript **does not guarantee** the JavaScript engine will emit SIMD instructions. Consider tooling, runtime environment, data types, and measure actual results.

These three options share one principle: **access contracts determine useful representations**. There is no need to adopt ECS, SIMD, or batching just to follow a style.

## 7. A Verifiable Selection Workflow

To avoid choosing by habit or preference, follow a short workflow with clear outputs.

### Step 1 — List What Actually Needs to Be Done with the Data

Instead of vague requirements like "process orders fast," list operations and expected volumes:

| Operation | Inputs Read | Example Frequency | Decision Requirement |
| --- | --- | --- | --- |
| Order detail by ID | ID, status, line items | Frequent during user actions | Fast lookup of one complete order |
| Update line quantity | Order ID, `lineId`, quantity | When user submits command | Do not corrupt snapshots currently held by readers |
| Paid orders total | Status, quantity, price | Occasional for dashboard | Accurate, consistent snapshot version |
| Multi-metric line analytics | Numeric columns of millions of lines | Very many passes | Measure scan throughput, cache behavior, and build cost |

*Frequencies in the table are hypothetical scenarios, not benchmark figures.*

### Step 2 — Document Invariants and Responsibility Boundaries

Clearly document currency units, status meanings, ID uniqueness, write permissions, data versions, and schema evolution. For `TypedArray`, also document index alignment across columns, value range bounds, and buffer ownership.

### Step 3 — Pick the Minimal Representation Meeting the Contract

A design can start with `readonly Order[]` for testability and display, add a `Map` when ID lookups become frequent, and project into SoA at the analytics boundary if warranted. Do not stuff every field into every projection "just in case"; every extra field adds cost, coupling, and inconsistency risk.

```mermaid
flowchart TD
    A["API/DB Data"] --> B["Validate & normalize"]
    B --> C["Order records in business domain"]
    C --> D["JSON detail per API contract"]
    C --> E["ID Map index when lookups are frequent"]
    C --> F["Columnar projection for numeric scans"]
    C --> G["Transformations producing new versions"]
    F --> H["Analytics / batch / numeric computations"]
```

Each branch represents **representations serving concrete use cases**. If multiple long-lived cached representations are maintained, define when they are rebuilt or invalidated to avoid stale data.

### Step 4 — Verify Semantics Before Performance

Before optimizing, run both implementations on the exact same inputs:

```ts
const fromObjects = sumPaidOrdersVnd(orders);
const fromColumns = sumRevenueColumns(toRevenueColumns(orders));

if (fromObjects !== fromColumns) {
  throw new Error("Hai biểu diễn cho kết quả khác nhau");
}
```

Include edge cases: empty arrays, no `paid` orders, multiple lines per order, duplicate IDs, invalid quantities or prices, totals exceeding safe integers, and version changes while a reader holds a snapshot. With generated datasets across scales, compare results before and after conversion to catch column-alignment bugs.

### Step 5 — Measure True End-to-End Cost

A useful comparison measures:

- **Conversion time** from real data sources into the new representation.
- **Processing time** per query and how many queries run.
- **Additional memory**, allocated objects/buffers, and garbage collector pressure.
- **Update/synchronization cost**, especially if data coexists in `Order[]`, `Map`, and SoA.
- **Maintainability:** does added complexity justify the measured benefit?

Test with representative sizes and distributions after warmup, over multiple runs, under identical conditions. Timing only a `for` loop on pre-built SoA data omits conversion costs if the real application always receives JSON.

## 8. Signs of Habit-Driven Choices

| Habit | Why It Can Be Wrong | How to Reframe the Question |
| --- | --- | --- |
| "Everything is a class with methods." | Mixes behavior, data, and lifecycle; increases object indirection | Which operations do users actually need? Are pure functions and records enough? |
| "Just use an array because it's simple." | Repeated ID lookups may scan the entire collection | Does lookup frequency justify building an index? |
| "Always use a Map for O(1)." | Costs memory, building, and maintenance; awkward for some APIs | How many lookups happen, and how often does source data change? |
| "Deep-copy everything for safety." | Increases allocations and breaks useful structural sharing | Who actually writes, and to what depth do readers need a snapshot? |
| "SoA is always faster than AoS." | Adds conversion cost, harder per-record edits, column drift risks | Does the real workload run repeated numeric scans? |
| "ECS/SIMD is modern." | Adds complexity that may not help the main workload | What access patterns and benchmarks prove a benefit? |
| "One model for DB, API, and UI." | Different boundaries need different fields, types, and lifecycles | Which projections are needed at each boundary? |

## 9. Applied Exercises

**Exercise 1 — Choosing by Task.** A dataset has 50,000 orders and a search page queries `orderId` continuously. Compare keeping `Order[]` versus also building `Map<string, Order>`. Describe when to rebuild the index if orders are updated. Explain the complexity difference without needing a benchmark, yet note why measurements decide production optimization.

**Exercise 2 — Preserving Semantics.** Catalog product `P-01` changes price from 150,000 to 170,000 VND after order `O-301` was paid. If orders only stored `sku` and `quantity`, and reports read current catalog prices, how would reports break? Specify where historical unit price must be stored.

**Exercise 3 — Extending a Projection.** A new requirement asks for **paid order totals grouped by `customerId`**. Is the current `RevenueColumns` representation sufficient? Design a customer ID column or lookup table preserving row mapping. State alignment conditions and test on sample data: **C-01 = 740,000 VND**, **C-03 = 200,000 VND**.

**Exercise 4 — Data Ownership.** One stats task receives `subarray(0, 100)` of the quantity column, another receives `subarray(50, 150)`, and both write to them. Identify the overlapping range and propose non-overlapping partitions or an update coordination step. Explain why `const` does not prevent this bug.

**Exercise 5 — Cost Estimation.** A dataset has 2 million lines. The projection consists of two `Float64Array` buffers and one `Uint8Array`, excluding overhead. Compute element memory: `2,000,000 × 17 = 34,000,000` bytes (roughly **32.4 MiB**). Discuss when that memory cost is worth trading for faster scans and when column-construction cost outweighs the gain.

## Key Takeaway

**Data representation is a usage-contract decision.** Start with semantics and invariants, then examine **who reads, who writes, what needs to be accessed, how often, and at what scale**. Nested records, `Map`, JSON, AoS, SoA, and ECS components each have their place when serving the right operations. Keep processing separate from data models, control mutation and ownership, verify that different representations yield identical results, and only then optimize memory, batching, or SIMD based on measurements.
