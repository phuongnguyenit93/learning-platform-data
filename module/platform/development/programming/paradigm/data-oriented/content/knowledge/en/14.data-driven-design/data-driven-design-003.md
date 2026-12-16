# Organizing Data to Serve the Task Instead of Copying Business Class Shapes

In **DATA_ORIENTED_PROGRAMMING**, design questions do not stop at "which business classes exist in the system?"—they continue with "**which data does a specific task need to read, transform, and write, and in what order?**" A business model may represent customers, orders, products, and their relationships very well. Yet copying that entire object tree into every computation step, every message, and every processing buffer can force the program to carry unused fields, follow many references, and struggle to define data ownership.

**Task-oriented data design** starts from the processing operation and output contract. Each task can use a **data projection**, a compact record set, or a memory layout that differs from the shape of the original business classes. The goal is not to abandon the domain model, but to **separate a representation convenient for understanding the domain from a representation convenient for executing a specific job**.

This lesson belongs to the **Data-Driven Design** chapter. We will use a retail system with shopping carts and a product catalog to design two independent processing paths: **calculating cart prices** and **detecting products needing inventory replenishment**. From the same data source, the two tasks require different fields, transformations, access orders, and outputs. From there, we connect contracts, invariants, snapshots, memory locality, batch processing, ECS, and SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish the **domain model**, **storage model**, **API contract**, and **task-optimized representation**; never assume these four layers are identical.
- Identify the read/write field set and access pattern of a processing path before deciding whether data should be nested, normalized, packed into small records, or converted to columnar arrays.
- Design the transformation `domain snapshot → task projection → result` without letting computation functions access I/O or accidentally mutate source state.
- Analyze the harm of repeating full object structures, multi-level dereferencing, copying cold data, and creating caches without a refresh policy.
- Write and test a TypeScript example using the same input data while creating **two representations serving two distinct tasks**.
- Evaluate when AoS/SoA, ID indices, batching, ECS, or SIMD are needed; measure benefits across the whole processing path rather than only a single loop's cost.

## 2. The Mistake of Starting by Copying the Class Tree

Suppose a store's business model consists of:

```text
Customer
  ├── customerId
  ├── displayName
  ├── addresses[]
  └── preferences

Cart
  ├── cartId
  ├── customer -> Customer
  └── lines[]
        ├── product -> Product
        │     ├── sku
        │     ├── title
        │     ├── category
        │     ├── warehouse
        │     ├── price
        │     ├── stockOnHand
        │     └── reorderPoint
        └── quantity
```

A seemingly natural approach is passing the whole `Cart` and nested objects into every function: `calculateCartTotal(cart)`, `exportInventoryReport(carts)`, `buildPromotionPreview(cart)`... Yet here:

- **Calculating cart totals** needs only cart ID, quantity, product SKU, and the unit price valid at the snapshot under consideration. Display titles, product images, warehouse descriptions, and customer addresses play no role in multiplication.
- **Detecting replenishment needs** needs only product SKU, warehouse location, stock on hand, and reorder threshold. There is no need to traverse carts or customers.
- **Displaying product details** needs title, images, description, and category labels, yet usually does not need to scan millions of transaction rows.

If every step receives a large object, function signatures hide true dependencies. That also creates opportunities to **access unrelated data**, leading to multiple dereferences and making it harder to test a single calculation step independently.

**Key point:** not every large object causes problems. With a few dozen records, passing objects with clear field names can be simple, maintainable, and fast enough. Only when we know **which task runs frequently** and **what it needs** do we have grounds to design a dedicated representation.

## 3. Four Ways of Viewing the Same Data

| Perspective | Primary Question | Suitable Example | What Not to Assume |
|---|---|---|---|
| **Domain model** | Which entities/rules are meaningful? | Cart, Product, Customer, payment state | Every algorithm must follow that exact object tree |
| **Storage model** | How to manage source of truth, keys, transactions, and indexes? | Product, CartLine, Inventory tables; index by SKU | Storage tables must be the data type in every loop |
| **Exchange contract** (*API/DTO*) | Which fields must callers send/receive? | Nested cart JSON for UI rendering | A UI-friendly response is the optimal layout for CPU |
| **Task representation** (*task projection*) | Which fields does this step frequently read/write? | Price and quantity; SKU and stock level | Must copy all fields of the business class |

One product can simultaneously exist in **normalized storage**, in a screen's **nested DTO**, and in **contiguous numeric arrays** for a pricing task. There is no contradiction if conversion boundaries are clearly designed and data comes from consistent snapshots.

Every choice carries a cost: building a projection requires reading/validating data; storing multiple views requires version management; switching to columnar data can raise complexity for inserts/deletes or single-record lookups. Therefore, task-oriented design **does not mean creating a new copy for every function**.

## 4. Start with a Read/Write Table and Access Paths

Before writing data structures, list the actual processing paths:

| Task | Input Set | Fields Actually Needed | Main Operations | Result |
|---|---|---|---|---|
| Estimate cart total | CartLine + price table at a snapshot | `cartId`, `sku`, `quantity`, `unitPriceMinor` | Look up price by SKU, multiply, group by cart | Total amount per cart |
| Restock alerts | Inventory per SKU/warehouse | `sku`, `warehouseId`, `stockOnHand`, `reorderPoint` | Compare threshold, filter, sort | Out-of-stock/low-stock list |
| Product detail page | Product, Category, Media | `title`, description, images, labels | Look up by ID, build nested view | UI-friendly DTO |
| Finalized sales report | Historical OrderLine | `saleId`, `unitPriceAtSale`, `quantity`, timestamp | Group, sum, reconcile | Historical report |

Questions that must be answered:

1. Does the task scan **an entire column**, fetch a few records by ID, or traverse many relationships?
2. Does the data **change during processing**? If so, how is the snapshot defined?
3. Does the output require **deterministic ordering**, measurement units, and specific arithmetic rules?
4. Who may mutate buffers? Are results shared across multiple consumers or retained as history?
5. Does this path run once an hour or millions of times per minute? Is the projection creation cost paid back?

If these questions are left unanswered, converting every class to SoA or creating per-class DTOs is merely **changing representational form**, not proving a task-serving design.

## 5. Architecture: Source of Truth and Independent Projections

```mermaid
flowchart LR
    A["Authoritative data source<br/>Cart / Product / Inventory"] --> B["Read consistent snapshot<br/>validate contract"]
    B --> C["Pricing projection<br/>cartId, SKU, quantity, price"]
    B --> D["Inventory projection<br/>SKU, warehouse, stock, threshold"]
    B --> E["UI detail DTO<br/>title, images, attributes"]
    C --> F["Total per cart"]
    D --> G["Replenishment list"]
    E --> H["User screen"]
```

What the branches share is **contracted inputs with an explicit point-in-time/version**. Each branch retains only the fields sufficient for its job and does not need the same object shape.

Here we must distinguish:

- **A projection is a derived result**, not necessarily a new persisted replica. It can be created in memory for one request, used for a batch, or cached against a snapshot.
- **The source of truth** and constraint enforcement still belong to the storage/domain system. A small `PriceRow` does not replace `Product` with all its attributes and lifecycle rules.
- **Conversion count** is an important decision. A projection only pays off if it substantially reduces work or clarifies contracts; it should not be built and discarded repeatedly without reason.
- **Determinism** requires explicit key policies, duplicate handling, arithmetic, and output ordering—never relying on accidental memory layout of objects.

## 6. TypeScript Example: One Snapshot, Two Tasks

The illustrative example considers only **one primary warehouse per SKU** and current prices of a single snapshot. This is an intentionally minimal model; real systems may separate `Product`, `PriceVersion`, and `InventoryByWarehouse` into distinct sets. The pricing task below is a **current cart estimate**, not recalculating historical revenue using today's prices.

### 6.1. Source Data Types

```ts
type Product = Readonly<{
  sku: string;
  title: string;            // for UI, unnecessary in price calculation
  categoryId: string;       // unnecessary in both illustrative tasks
  warehouseId: string;
  unitPriceMinor: number;   // agreed smallest integer currency unit
  stockOnHand: number;
  reorderPoint: number;
}>;

type CartLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type Cart = Readonly<{
  cartId: string;
  customerId: string;       // unnecessary in price multiplication
  lines: readonly CartLine[];
}>;

type SourceSnapshot = Readonly<{
  snapshotId: string;
  products: readonly Product[];
  carts: readonly Cart[];
}>;
```

`SourceSnapshot` is a **data contract already decoded at the boundary**, not permission to cast arbitrary JSON directly via `as SourceSnapshot`. External data must be read from `unknown` and checked for required fields and runtime types before constructing a snapshot. The example below also checks duplicate keys, references, and numeric ranges relevant to both tasks.

**Arithmetic units:** `unitPriceMinor` is a non-negative integer in the system's smallest currency unit, avoiding floating-point representations for fractional currency. We use `bigint` for multiplication and summation so precision is not lost when many lines have large values. When returning JSON, `bigint` must be converted to a decimal string or a currency format defined at the boundary.

### 6.2. Validation and Indexing by SKU

```ts
function compareId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function validateAndIndex(
  snapshot: SourceSnapshot
): ReadonlyMap<string, Product> {
  const idPattern = /^[A-Z0-9-]{1,32}$/;
  if (snapshot.snapshotId.trim().length === 0) {
    throw new Error("Missing snapshotId");
  }

  const productsBySku = new Map<string, Product>();
  for (const product of snapshot.products) {
    if (
      !idPattern.test(product.sku) ||
      !idPattern.test(product.warehouseId)
    ) {
      throw new Error("Invalid SKU or warehouseId");
    }
    if (productsBySku.has(product.sku)) {
      throw new Error("Duplicate SKU: " + product.sku);
    }
    for (const value of [
      product.unitPriceMinor,
      product.stockOnHand,
      product.reorderPoint,
    ]) {
      if (!Number.isSafeInteger(value) || value < 0) {
        throw new Error("Price or quantity must be a non-negative integer");
      }
    }
    productsBySku.set(product.sku, product);
  }

  const seenCartIds = new Set<string>();
  for (const cart of snapshot.carts) {
    if (!idPattern.test(cart.cartId) || seenCartIds.has(cart.cartId)) {
      throw new Error("Invalid or duplicate cartId");
    }
    seenCartIds.add(cart.cartId);
    for (const line of cart.lines) {
      if (!productsBySku.has(line.sku)) {
        throw new Error("SKU not in catalog: " + line.sku);
      }
      if (!Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
        throw new Error("Cart line quantity must be a positive integer");
      }
    }
  }
  return productsBySku;
}
```

The `Map` here enables SKU lookups instead of rescanning the entire catalog for each cart line. The `Map` itself is a **temporary index for one snapshot**; it is not an independent price table and does not replace source consistency. A `ReadonlyMap` restricts operations only at the TypeScript type level, without making source objects immutable at runtime. Callers must ensure the snapshot is not mutated concurrently while projections are built, or create a **defensive copy/transactional read** at the boundary prior to this step.

If the real source has multiple warehouses per SKU, the inventory entity key usually must be `(sku, warehouseId)`. Then you cannot use a `Map<string, Product>` as though each SKU had only a single stock count; the schema must change according to the business contract.

### 6.3. Projection Serving the Pricing Task

The pricing path does not need `title`, `categoryId`, `stockOnHand`, `reorderPoint`, or customer information. We transform cart lines into small records containing only the fields used for calculation:

```ts
type PricingRow = Readonly<{
  cartId: string;
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type PricingBatch = Readonly<{
  snapshotId: string;
  cartIds: readonly string[];
  rows: readonly PricingRow[];
}>;

function buildPricingBatch(
  snapshot: SourceSnapshot,
  productsBySku: ReadonlyMap<string, Product>
): PricingBatch {
  const rows: PricingRow[] = [];

  for (const cart of snapshot.carts) {
    for (const line of cart.lines) {
      const product = productsBySku.get(line.sku);
      if (product === undefined) {
        throw new Error("Missing validated SKU: " + line.sku);
      }
      rows.push(Object.freeze({
        cartId: cart.cartId,
        sku: line.sku,
        quantity: line.quantity,
        unitPriceMinor: product.unitPriceMinor,
      }));
    }
  }

  // Keep empty carts so the result includes total = 0.
  const cartIds = snapshot.carts
    .map((cart) => cart.cartId)
    .sort(compareId);

  return Object.freeze({
    snapshotId: snapshot.snapshotId,
    cartIds: Object.freeze(cartIds),
    rows: Object.freeze(rows),
  });
}

type CartTotal = Readonly<{
  cartId: string;
  totalMinor: bigint;
}>;

function totalsByCart(batch: PricingBatch): readonly CartTotal[] {
  const totals = new Map<string, bigint>(
    batch.cartIds.map((id) => [id, 0n] as const)
  );

  for (const row of batch.rows) {
    const subtotal =
      BigInt(row.quantity) * BigInt(row.unitPriceMinor);
    const previous = totals.get(row.cartId);
    if (previous === undefined) {
      throw new Error("Pricing row references non-existent cart");
    }
    totals.set(row.cartId, previous + subtotal);
  }

  const result = [...totals].map(([cartId, totalMinor]) =>
    Object.freeze({ cartId, totalMinor })
  );
  result.sort((a, b) => compareId(a.cartId, b.cartId));
  return Object.freeze(result);
}
```

Because `PricingRow` fields are all primitive numbers and strings, creating new records and freezing objects/arrays protects results from mutations via input references. If mutable nested fields are added, copying must be revisited; shallow `Object.freeze` does not freeze an entire object graph.

`cartIds` is kept separately so an **empty cart** still produces a total of `0n`. Avoid letting the absence of cart lines accidentally make a cart disappear from the report. We also sort results by `cartId` instead of implicitly relying on `Map` insertion order; in this example, IDs use technical ASCII characters so `<` comparison is stable under the chosen rule.

### 6.4. Independent Projection Serving Inventory Alerts

The inventory path does not need to loop over `Cart` and does not use unit price at all:

```ts
type ReorderRow = Readonly<{
  warehouseId: string;
  sku: string;
  stockOnHand: number;
  shortfall: number;
}>;

function buildReorderRows(
  snapshot: SourceSnapshot
): readonly ReorderRow[] {
  const rows: ReorderRow[] = [];

  for (const product of snapshot.products) {
    if (product.stockOnHand < product.reorderPoint) {
      rows.push(Object.freeze({
        warehouseId: product.warehouseId,
        sku: product.sku,
        stockOnHand: product.stockOnHand,
        shortfall: product.reorderPoint - product.stockOnHand,
      }));
    }
  }

  rows.sort(
    (a, b) =>
      compareId(a.warehouseId, b.warehouseId) ||
      compareId(a.sku, b.sku)
  );
  return Object.freeze(rows);
}
```

The two projections **are not two identical shrunken copies**. `PricingRow` has `cartId`, `quantity`, and unit price; `ReorderRow` has `warehouseId`, stock on hand, and shortfall. They are designed from **the task's questions**, not by copying `Product` fields into one shared DTO.

In this example, `shortfall` is the amount needed to reach the **`reorderPoint` threshold**, not automatically the optimal purchase order quantity. If the business requires factoring in lead time, incoming stock, MOQ, or an order-up-to target different from the reorder point, corresponding contracts and data must be added.

### 6.5. Running Both on the Same Snapshot

```ts
const snapshot: SourceSnapshot = {
  snapshotId: "SNAP-7",
  products: [
    {
      sku: "A-01", title: "Mouse", categoryId: "ACCESSORY",
      warehouseId: "W-1", unitPriceMinor: 12_500,
      stockOnHand: 3, reorderPoint: 5,
    },
    {
      sku: "B-02", title: "Keyboard", categoryId: "ACCESSORY",
      warehouseId: "W-1", unitPriceMinor: 25_000,
      stockOnHand: 12, reorderPoint: 4,
    },
  ],
  carts: [
    {
      cartId: "C-01", customerId: "U-01",
      lines: [
        { sku: "A-01", quantity: 2 },
        { sku: "B-02", quantity: 1 },
      ],
    },
    {
      cartId: "C-02", customerId: "U-02",
      lines: [{ sku: "A-01", quantity: 1 }],
    },
    { cartId: "C-03", customerId: "U-03", lines: [] },
  ],
};

const productIndex = validateAndIndex(snapshot);
const pricing = buildPricingBatch(snapshot, productIndex);
const totals = totalsByCart(pricing);
const reorder = buildReorderRows(snapshot);

console.log(totals.map((row) => [
  row.cartId, row.totalMinor.toString(),
]));
// [["C-01", "50000"], ["C-02", "12500"], ["C-03", "0"]]

console.log(reorder);
// [{ warehouseId: "W-1", sku: "A-01", stockOnHand: 3, shortfall: 2 }]

console.log(pricing.rows[0]);
// { cartId: "C-01", sku: "A-01", quantity: 2, unitPriceMinor: 12500 }
```

To send `totals` over JSON, the example uses `row.totalMinor.toString()` under a decimal-string contract. Calling `JSON.stringify(totals)` directly fails because `bigint` is not supported in JSON by default. In a real system, **currency code**, tax, discounts, rounding, and transitions across price-table versions must also be specified.

## 7. Transformations Have Both Benefits and Costs

There is no rule saying "always build a projection." Examine the total processing path:

```text
Total cost ≈ fetch data + decode/validate + build index/projection
           + main processing + serialize output + memory management
```

In the example above, let `P` be the number of products, `C` the number of carts, `L` the total cart lines, and `R` the number of SKUs needing replenishment:

| Step | Estimated Time | Extra Memory | Notes |
|---|---|---|---|
| Validate and build `Map<sku, product>` | Expected `O(P + C + L)` | `O(P + C)` for index/set | Assumes stable average hash lookup cost |
| Build `PricingBatch` | `O(L + C log C)` | `O(L + C)` | Includes sorting cart IDs |
| Sum per cart | Expected `O(L + C log C)` | `O(C)` | `bigint` addition also depends on bit width |
| Filter and sort inventory alerts | `O(P + R log R)` | `O(R)` | Emits only low-stock records |

These formulas are for **preliminary comparison**, not a substitute for real measurement. A pipeline running the same computation once on 50 rows may run best on the original objects. If computing hundreds of reports from a snapshot with millions of rows, building an index/projection **once and reusing it in a controlled manner** can pay off compared to re-traversing relationships repeatedly.

An easily overlooked cost is **copying unused fields**. If `Product` has images, descriptions, price history, and large metadata, carrying all those fields into each pricing row duplicates cold data, raising allocations and the volume GC must manage. A projection extracting only required fields is cleaner; at larger scales, it can evolve further into columnar representation.

## 8. When to Sort, Group, and Index?

Structural choices are only effective when matched to usage:

- **Looking up a product by SKU repeatedly:** build a `Map<sku, product>` index for the snapshot instead of scanning the whole catalog per cart line.
- **Scanning all products to find shortages:** a single pass over records suffices; building an extra hash map just to scan every item rarely pays off.
- **Summing across many carts:** group by `cartId` or iterate per cart if already grouped; avoid grouping and re-sorting repeatedly when order is unneeded.
- **Returning decision lists:** if results need stable ordering, specify the sort key explicitly and sort only within the necessary scope.
- **Joining multiple sets:** consider indexing once on the shared key; avoid running `find` over the entire product array inside each cart loop, which can push cost near `O(L×P)`.

A good data-oriented transformation not only "reads data fast" but also expresses **validity conditions and output semantics**. If duplicate `sku`s appear in the catalog, letting a `Map` silently keep the last record without error can cause pricing discrepancies. Therefore, the example checks for duplicate keys rather than relying on input-order details.

## 9. Task-Oriented Design Does Not Mean Losing the Domain Model

Certain rules must be governed at the **authoritative source**, not copied piecemeal into every projection:

1. **Identity and relationships:** which product an SKU represents, which cart a `cartId` belongs to, how discontinued products are handled.
2. **Lifecycle:** when a price takes effect, which warehouse and timestamp inventory belongs to, whether a cart is finalized.
3. **Transactions:** deducting inventory, creating orders, and recording payments may require atomic updates across multiple entities.
4. **Access control:** a projection missing security fields does not automatically become safe to expose to every caller.
5. **Business rules:** taxes, promotions, refunds, and rounding require dedicated contracts; a minimal `PriceRow` cannot infer all those rules on its own.

This leads to a practical separation:

> The domain model holds **semantics and invariants**; task projections hold **fields and layouts needed for computation**; the orchestration layer handles **I/O, transactions, versioning, and result authorization**.

They connect via testable transformations. If a task is a simple read, a projection layer might not need to exist at all. **The number of models should reflect actual needs**, not grow by a mechanical architectural template.

## 10. Consistency Between Snapshots and Derived Data

When multiplying a cart line by product price, we combine **two pieces of information**. If the cart comes from time `t1` while the price comes from `t2`, is that the desired result?

In the example above, `snapshotId` is assumed to identify **the entire dataset read consistently**. Merely adding an ID field to an object does not make reads atomic: the data-fetching layer must guarantee a shared snapshot/transaction or equivalent versioning policy. If prices and inventory have independent version sources, you may need both `catalogRevision` and `inventoryRevision`, plus valid pairing rules.

| Case | Risk | Design Consideration |
|---|---|---|
| Price changes mid-total calculation | Lines in the same cart use two different price tables | Read prices from the same revision or frozen snapshot |
| Inventory changes after alerts are built | Shortage list becomes stale | Attach timestamp/version, refresh, or accept approximation |
| Projection cache lives too long | Users see results differing from current source | TTL, version key, or event-driven invalidation |
| Paid orders recalculated with today's prices | Historical reports corrupted | Persist `unitPriceAtSale` and business-finalized data |
| Two workers mutate one derived buffer | Readers see half-old, half-new values | Exclusive ownership, immutable snapshots, or synchronization |

**A projection can be versioned derived data**; it should not be treated as a "new source of truth" simply because it has fewer fields and processes quickly. If source updates are required, the orchestration layer must re-enforce business rules and appropriate transactions.

## 11. Choosing AoS, SoA, or Hybrid Structures

`PricingRow[]` in the example is an **array of objects**, convenient for explanation and testing. Yet when multiplying price × quantity across millions of lines, the hot path might not need per-row objects.

A form of **SoA (Structure of Arrays)** could be used:

```ts
type PriceColumns = Readonly<{
  cartIndex: Int32Array;
  quantity: Float64Array;
  unitPriceMinor: Float64Array;
}>;

function toPriceColumns(
  rows: readonly PricingRow[],
  cartIdToIndex: ReadonlyMap<string, number>
): PriceColumns {
  const cartIndex = new Int32Array(rows.length);
  const quantity = new Float64Array(rows.length);
  const unitPriceMinor = new Float64Array(rows.length);

  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    const index = cartIdToIndex.get(row.cartId);
    if (index === undefined || !Number.isInteger(index) ||
        index < 0 || index > 0x7FFF_FFFF) {
      throw new Error("Invalid cartIndex");
    }
    cartIndex[i] = index;
    quantity[i] = row.quantity;
    unitPriceMinor[i] = row.unitPriceMinor;
  }
  return { cartIndex, quantity, unitPriceMinor };
}
```

Here, `cartIdToIndex` is an ID mapping built against the **same version of the cart list**, and cannot be reused after sorting or deleting carts without updating the mapping. Columns must have equal element counts, and index `i` across the three columns must describe **the same pricing row**.

A `Float64Array` stores integers within JavaScript's safe integer range accurately, yet **floating-point multiplication/addition** can still lose precision when results exceed limits. If the contract demands exact currency math for large values, retain `bigint` addition, use integer columns within proven safe ranges, or use overflow-checked currency representations. This SoA example illustrates **layout only** and does not replace the chosen `bigint` calculation.

| Representation | Suitable When | Trade-offs |
|---|---|---|
| **Object/AoS**: `PricingRow[]` | Per-row manipulation, easy debugging, moderate volume | Objects and references have overhead; data may be scattered |
| **SoA**: numeric columns | Scanning a few fields on large datasets, batch processing | Must keep aligned indices, schema, and buffer ownership |
| **Flat interleaved array** | Usually need all numeric fields of one row together | Manual offset math; single-field scans have stride |
| **Index + data regions** | Need both ID lookups and column scans | Index memory cost, more complex updates/sync |
| **Nested view for API** | Interface reading a complete entity | Not necessarily good for large numeric scans |

A practical program can use **objects to ingest and model business rules**, **row-shaped projections for validation**, and convert only **a few hot batches** to primitive columns. What must be measured is net benefit after including conversion and allocation costs.

## 12. Relation to ECS and SIMD

**ECS (Entity Component System)** also reflects organizing data around **processing systems** rather than necessarily an object class tree. A movement system needs `Position` and `Velocity`, not `DisplayName`, `Inventory`, or `QuestHistory`; therefore, grouping components needed for an update loop can reduce cold data access.

Even so, ECS carries its own responsibilities:

- Maintaining the mapping between entity IDs and component storage locations.
- Handling component additions/removals and archetype or chunk migrations.
- Coordinating read/write permissions across parallel systems.
- Maintaining business invariants that do not live inside a single system.

**SIMD** can help with uniform operations over contiguous numeric columns, such as calibrated temperature or coordinate updates in a batch. Yet SIMD does not solve every kind of task: string SKU lookups, version conflict checks, heavily branched promotion rules, and database transactions do not automatically become faster merely by switching to SoA.

The goal is to **separate data dependencies and complex conditionals before entering the hot loop**, when doing so preserves semantics. The preparation step may be expensive yet runs once; the processing loop over a snapshot then has an opportunity to leverage locality and vectorization. Whether the compiler/runtime actually uses SIMD must be confirmed via measurements and appropriate tools.

## 13. Testing a Task-Oriented Design

Testing asks not only "are the numbers right?" but also "**does the projection preserve the source's semantics without corrupting state?**"

| Scenario | Condition to Verify |
|---|---|
| Two products with the same SKU in snapshot | Rejected; does not pick one arbitrarily by input order |
| Cart line referencing a missing SKU | Clear error returned; does not silently price at `0` |
| `quantity = 0`, negative, fractional, or beyond safe integers | Rejected per contract |
| Price, stock, or reorder point negative or non-safe-integer | Rejected |
| Empty cart (no lines) | Still produces total `0n` |
| A cart has two lines with the same SKU | Total sums both lines per defined policy |
| Cart list permuted with identical valid data | Totals by ID remain unchanged |
| Product with stock below threshold | Alert has exact `shortfall = reorderPoint - stockOnHand` |
| Product with stock equal to threshold | Does not appear in alerts |
| Caller mutates a product after projection completes | Created projection records remain unchanged |
| Two datasets share `snapshotId` with different content | Source system must prevent version conflict; ID string alone does not verify content |
| JSON boundary returning `bigint` totals | Converted to string or explicit currency format |

A few short checks using the functions from section 6:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const totalsText = totals.map(
  (row) => [row.cartId, row.totalMinor.toString()]
);
assert(
  JSON.stringify(totalsText) ===
    JSON.stringify([
      ["C-01", "50000"], ["C-02", "12500"], ["C-03", "0"],
    ]),
  "Cart totals or order incorrect"
);

assert(reorder.length === 1, "Must have exactly one alert");
assert(reorder[0].sku === "A-01" && reorder[0].shortfall === 2,
  "Shortfall quantity incorrect");

const firstPrice = pricing.rows[0].unitPriceMinor;
// Projection owns its objects; original input may change at another time.
(snapshot.products as Product[])[0] = {
  ...snapshot.products[0],
  unitPriceMinor: 1,
};
assert(pricing.rows[0].unitPriceMinor === firstPrice,
  "Projection must not retain aliases to source objects");
```

The final snippet intentionally shows that **the produced output is an independent snapshot for the fields used**; it does not encourage mutating the source while multiple projections are being built. With truly immutable snapshots, tests can instead build **a new snapshot** and compare old vs. new outputs, avoiding write casts.

Additional property-based tests can check: each cart's total equals the sum of its lines, input permutation does not alter value-based results, alerts contain only below-threshold products, and `PricingBatch.snapshotId` matches the source version. Currently `buildReorderRows` returns only a row list; **if caching or publishing inventory alerts independently**, wrap that list in a result carrying `snapshotId` and test the accompanying version. When a full transactional pipeline exists, add integration tests for source versioning and read consistency.

## 14. When Should You Not Create Another Representation?

Signs that task-oriented design should be applied with restraint:

1. **Rarely executed task:** building indexes/SoA just to process a few records per hour complicates code without improving user experience.
2. **Constantly changing source:** projection caches must be refreshed so often that consistency cost outweighs benefits.
3. **Task needs the whole object:** if nearly every field is used, a projection merely duplicates the source shape and adds allocations.
4. **I/O-bound path:** network/database time dominates CPU; eliminate N+1 queries, batch I/O, or adjust storage indexes before optimizing in-RAM layout.
5. **Hard to preserve contracts:** many self-managed columns and mappings can cause entity mismatch bugs; richer semantic types may be safer.
6. **No measured bottleneck:** without a baseline, mass data-type conversions may optimize an unimportant part.

A projection **should be stored long-term only with good reason**: multiple tasks read it repeatedly, snapshot/version policies are clear, and measurements show gains. If used once, build local data and discard after processing; if shared, use immutable structures or appropriate ownership transfer.

## 15. Step-by-Step Decision Guide

| Step | Question | Deliverable |
|---|---|---|
| 1. Define the job | What are the goal and pass/fail conditions? | Output contract, input/output examples |
| 2. List fields | Which fields are actually read/written? | Read/write set matrix |
| 3. Specify access | Sequential scan, ID lookup, group by key, or join? | Access patterns and expected costs |
| 4. Pick boundaries | Which snapshot, who owns writes, where is I/O? | Separate preparation and processing APIs |
| 5. Pick simplest representation | Small object, compact record, Map, or numeric columns? | Just-enough data structure for the task |
| 6. Test invariants | Duplicate keys, missing refs, invalid ranges, ordering, errors? | Contract-based test suite |
| 7. Measure on real load | Prep cost, processing, allocations, GC, cache? | Basis for optimization decisions |
| 8. Optimize deliberately | Need batching, SoA, ECS/SIMD, or caching? | New version and comparative measurements |

This sequence avoids two extremes: **designing only business classes while neglecting hot paths**, or **rushing everything into numeric buffers and losing semantics, safety, and maintainability**.

## 16. Applied Exercise

An online learning platform has **Courses**, **Students**, **Enrollments**, **Lessons**, and **ActivityEvents**. Two tasks must run:

- **Task A:** every hour, compute the completion rate of each course for display on a dashboard.
- **Task B:** when a student logs in, list the next 10 lessons the student has not yet completed.

Perform the following:

1. Sketch a typical domain object tree that might be used for both tasks. Point out which references or fields each task actually needs, and which fields are cold data.
2. Design **two distinct task projections**, each holding only sufficient fields to produce results without copying all of `Course`, `Student`, and `Lesson`.
3. For Task A, choose a representation relating `courseId`, `studentId`, `lessonId`, and completion records. Weigh `Map`, key grouping, bitsets, or numeric arrays; state applicability conditions.
4. For Task B, specify how to find the next lessons and result ordering (e.g., `position`, then `lessonId`), handling hidden or locked lessons.
5. Choose the source of truth and versioning for each projection. If completion status changes while the dashboard is computing, does the contract require a snapshot or allow approximate results?
6. Write transformations with clear inputs/outputs, separating I/O from computation, and create tests for missing references, duplicate keys, out-of-range values, result ordering, and consistency.
7. Suppose there are 2 million activity events per day; compare: traversing the object tree per event; indexing by ID; preparing columnar batches; using completion bitmaps. Provide a benchmark including projection creation time, allocations, and query latency.
8. Identify one scenario where **creating a new projection is unnecessary**; explain based on usage frequency, data scale, and API simplicity.

**Self-check:** a proper design must state explicitly which data is authoritative, which is derived, which version is in use, what processing may modify, and the rules governing result ordering and calculation. "Fewer objects" is only one possible optimization, **not the definition of data-oriented design**.

**Takeaway:** organizing data to serve the task means starting from **the work and access patterns** and choosing a representation just sufficient to perform that transformation. The domain model preserves semantics and invariants; projections clarify dependencies, reduce redundant work, and open opportunities to improve locality. Combine ownership contracts, snapshots, and whole-pipeline measurements to decide when indexes, columnar data, ECS, batching, or SIMD are warranted—instead of copying business class shapes across every stage.
