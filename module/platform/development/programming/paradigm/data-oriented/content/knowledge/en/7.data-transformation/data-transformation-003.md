# Flattening Nested Data and Joining Multiple Sources

In **Data-Oriented Programming (DOP)**, input data often does not arrive in the shape most convenient for processing. An order contains a nested list of items; customer details reside in another service; product prices come from a separately versioned price table. To aggregate revenue, calculate totals, or export reports, a program must **flatten** (*flatten*) nested structures and **join/enrich multiple sources** (*join/enrich*).

These two tasks look straightforward but involve many business decisions: what does one output row represent, which keys are used for matching, how is missing data handled, is record duplication allowed, and which source provides the value at calculation time. A pipeline with clear contracts reduces mutable state and separates processing algorithms from storage sources; when optimization is needed, memory layouts or batch processing can be swapped in while preserving the same semantics.

This lesson belongs to the **Data Transformation** chapter of the `DATA_ORIENTED_PROGRAMMING` module. After this lesson, you will be able to:

1. Distinguish flattening child lists from merging all attributes into one large object.
2. Identify **grain** (*grain*) and row-identifying keys in the output.
3. Choose join types, protect uniqueness, and detect unintended row multiplication.
4. Design validation, normalization, flattening, joining, calculation, and aggregation as separate steps.
5. Handle missing data, version mismatches, and performance on large datasets.

## 1. Define What One Output Row Represents

Suppose there are three sources:

| Source | Primary Shape | Key | Required Data |
| --- | --- | --- | --- |
| `Orders` | An order containing a `lines` array | `orderId` | `customerId`, `sku`, `quantity` |
| `Customers` | Each customer is one record | `customerId` | `city` |
| `Products` | Each product has one unit price in the snapshot | `sku` | `unitPriceVnd` |

An order can have multiple lines, yet each line only needs to join with **one** customer and **one** corresponding product. The output can choose two different grains:

- **One row per order line:** suitable for computing line totals, finding top-selling products, and aggregating by city.
- **One row per order:** suitable for revenue per order, line count per order, and total spend per customer.

These are datasets of **different grains**. Mixing them into the same structure without documenting what one row means easily causes double-counting of revenue.

### 1.1. Nested Input Data

Example order JSON:

```json
[
  {
    "orderId": "DH-101",
    "customerId": "KH-01",
    "lines": [
      { "sku": "BUT", "quantity": 2 },
      { "sku": "SACH", "quantity": 1 }
    ]
  },
  {
    "orderId": "DH-102",
    "customerId": "KH-02",
    "lines": [{ "sku": "BUT", "quantity": 3 }]
  }
]
```

The input has **2 orders** but **3 order lines**. If the goal is "one row per order line," expand (*explode*) the `lines` array and retain the required parent fields.

### 1.2. Result After Flattening, Before Joining

| orderId | lineNo | customerId | sku | quantity |
| --- | ---: | --- | --- | ---: |
| DH-101 | 1 | KH-01 | BUT | 2 |
| DH-101 | 2 | KH-01 | SACH | 1 |
| DH-102 | 1 | KH-02 | BUT | 3 |

Each row now has an independent contract: `{ orderId, lineNo, customerId, sku, quantity }`. The pair `(orderId, lineNo)` identifies a line within **this input snapshot**, provided line numbers are unique within each order.

**Note:** `lineNo` derived from array position is not a durable key if users can insert or reorder lines. For long-term storage, updates, or deduplication, use a stable `lineId` from the source when available. In short-lived analytical outputs, `lineNo` may suffice if input order is guaranteed.

## 2. Three Operations Easily Lumped Together as "Flattening"

The word "flatten" can refer to different transformations. State **inputs, outputs, and cardinality** rather than just writing "flatten JSON."

| Transformation | Input | Output | Row Count |
| --- | --- | --- | --- |
| **Object flattening** | `{id, address: {city, district}}` | `{id, addressCity, addressDistrict}` | Usually unchanged. |
| **Array expansion** (*explode/unnest*) | `{orderId, lines: [a, b]}` | Two rows: `{orderId, ...a}`, `{orderId, ...b}` | Can increase. |
| **Aggregation** (*group/reduce*) | Multiple flattened lines | One row per `orderId` | Usually decreases. |
| **Joining with another source** (*join/enrich*) | Order line + product table | Line enriched with unit price | Unchanged, increases, or decreases depending on join type and key uniqueness. |

For multi-level structures, flatten level by level. For instance, an order containing multiple packages, each containing multiple items: expand packages first, then items. However, if two child arrays are **independent** (such as `lines` and `coupons`), expanding both simultaneously can create a **Cartesian product**: 3 items × 2 coupon codes becomes 6 rows. This result is valid only if the business truly requires every item–coupon pair.

### Empty Arrays, Missing Fields, and `null`

Suppose:

```json
{
  "orderId": "DH-103",
  "customerId": "KH-03",
  "lines": []
}
```

If array expansion only emits rows for existing elements, order `DH-103` produces **0 rows**. That does not mean the order does not exist. If a report needs to count orders without items as well, keep a **separate orders set** or use an expansion that preserves parent rows under a defined policy.

Do not arbitrarily replace `lines: null`, missing `lines`, and `lines: []` with the same value:

- **Missing field:** data violates the contract or comes from an older schema version.
- **`null`:** may represent "unknown/not applicable," if allowed by the contract.
- **Empty array:** a valid list currently containing no elements, if business rules allow.

In the running example, an order must have **at least one line**. Therefore an empty array, missing field, or `null` is returned as a **data error**, rather than being silently omitted from revenue.

## 3. Joining Multiple Sources: Keys, Relationships, and Join Types

After flattening order lines, we want to add:

- `city` by matching `customerId` with `Customers`.
- `unitPriceVnd` by matching `sku` with `Products`.
- `amountVnd = quantity × unitPriceVnd` by computing on the joined values.

### 3.1. Determine Cardinality Before Joining

An order line has **one** product code; however, there is no guarantee the price table has only one row per `sku` if it holds multiple versions or price tiers. Depending on the data:

| Relationship | Example | Consequence on Join |
| --- | --- | --- |
| N:1 (*many-to-one*) | Many order lines reference one product having a single price in the snapshot | Each input line matches at most one price record. |
| 1:1 | One order ID matches one shipping record | Usually preserves row count if both sides are complete and unique. |
| 1:N | One order matches multiple delivery events | Each order can appear multiple times. |
| N:M | Many items match many eligible promotions | Matched pair count can grow very rapidly. |

For instance, if one `BUT` order line joins with **two** `BUT` prices (current price and old price) without filtering by version, the result has two line-amount rows. A subsequent `SUM(amountVnd)` would **double-count**. Therefore, if the contract requires one price per `sku`, validate key uniqueness **before joining**; never arbitrarily pick "the first record."

### 3.2. Join Types

| Join Type | Meaning | When to Use |
| --- | --- | --- |
| **Inner join** | Keep only rows matching on both sides | When only complete references matter and dropping unmatched rows is acceptable. |
| **Left join** | Keep all rows from the left source; unmatched side has optional fields | When you also need rows missing enrichment details. |
| **Full outer join** | Keep unmatched rows from both sides | When reconciling or detecting "orphan" records from either source. |
| **Semi join** | Keep a left row if at least one match exists; do not multiply rows by match count | When checking existence, e.g., whether a product exists in the catalog. |
| **Anti join** | Keep only left rows with no match | When listing missing product or customer codes. |

In the lesson's **billing pipeline**, we choose a **strict** policy: a missing customer or product **returns an error**, rather than computing a revenue report with incomplete data. In a **data quality monitoring** pipeline, left/anti joins can summarize missing rows and route them to a remediation queue. Same data, different goal → different join policy.

### 3.3. Normalize Keys Before Matching

Keys can have formatting discrepancies between sources: `"BUT"` vs. `"but"`, trailing spaces, internal vs. public IDs, or types like `"0012"` vs. number `12`. Do not normalize ad hoc:

- Choose a **canonical type and encoding rule** at source boundaries; for codes with leading zeros, keep them as strings.
- Only `trim`, change case, or normalize Unicode when business rules confirm those variants represent the same identifier.
- If sources use different codes, maintain a **controlled mapping table**; avoid joining on mutable display names.
- For composite keys, represent the composite key explicitly, e.g., `(sku, priceVersion)`; avoid ambiguous string concatenation that could collide.

## 4. Pipeline with Explicit Contracts

Split each step into a single-purpose transformation:

```mermaid
flowchart TD
    A[Raw Orders] --> D[Decode and validate]
    B[Customers from another source] --> E[Decode and index]
    C[Products / price table] --> E
    D --> F[Expand lines into rows]
    E --> G[Join on customerId and sku]
    F --> G
    G --> H[Compute amountVnd]
    H --> I[Aggregate by orderId]
    H --> J[Export order lines table]
    I --> K[Export order totals table]
```

At each boundary, check whether inputs are validated, whether ordering matters, whether references are shared, and whether outputs retain sufficient traceability.

| Step | Input | Output / Key Invariant |
| --- | --- | --- |
| Source decoding | JSON, DB rows, or events | Records with required fields and domain-valid values. |
| Normalization | Codes, timestamps, units, prices | Consistent types: `sku` is string, amounts are integer VND, timestamps share a reference frame. |
| Uniqueness check | Customer / product data | One value per key per contract, or structured error. |
| Flattening | One order with many lines | Each line keeps `orderId`, line sequence, and reference keys. |
| Joining | Lines + customer/product index | No unexpected row multiplication; unmatched keys detected. |
| Calculation | Lines with all values present | Valid line totals, no safe-integer overflow. |
| Aggregation | Lines per order | One total per `orderId`, no double-counting. |
| Output | Report or API | Includes units, keys, version, and stable ordering if required. |

The DOP principle here is: **well-defined data flows through functions with explicit inputs and outputs**; database reads, HTTP calls, or event delivery live in adapters, not mixed into pricing formulas.

## 5. End-to-End TypeScript Example

The following code uses three **snapshots already decoded and validated at I/O boundaries**: `orders`, `customers`, and `products`. To focus on flattening and joining, the example expresses data with TypeScript types; in a real application, data arriving from `unknown`/JSON needs a runtime parser checking nested structure, types, and bounds before passing it in.

Business conventions:

- Each order has a unique ID and **at least one line**.
- Each `customerId` and each `sku` appears at most once in its respective catalog snapshot.
- `quantity` is a positive safe integer; `unitPriceVnd` is a non-negative safe integer.
- Missing customer or product is an **error**, not a skipped line.
- Each line retains `lineNo` starting at 1; output order follows input order of orders and lines.
- Computed in **Vietnamese Dong**, checking for safe-integer overflow.

### 5.1. Data Types and Structured Results

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type Order = Readonly<{
  orderId: string;
  customerId: string;
  lines: readonly OrderLine[];
}>;

type Customer = Readonly<{
  customerId: string;
  city: string;
}>;

type Product = Readonly<{
  sku: string;
  unitPriceVnd: number;
}>;

type FlatLine = Readonly<{
  orderId: string;
  lineNo: number;
  customerId: string;
  city: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
  amountVnd: number;
}>;

type OrderTotal = Readonly<{
  orderId: string;
  lineCount: number;
  totalVnd: number;
}>;

type Report = Readonly<{
  lines: readonly FlatLine[];
  totals: readonly OrderTotal[];
}>;

type ErrorCode =
  | "INVALID_KEY"
  | "DUPLICATE_KEY"
  | "INVALID_ORDER"
  | "MISSING_CUSTOMER"
  | "MISSING_PRODUCT"
  | "INVALID_PRICE"
  | "OVERFLOW";

type TransformError = Readonly<{ code: ErrorCode; message: string }>;
type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: TransformError }>;

function fail(code: ErrorCode, message: string):
    Readonly<{ ok: false; error: TransformError }> {
  return { ok: false, error: { code, message } };
}
```

Output `FlatLine` has one row per order line; `OrderTotal` has one row per order. Separating the two tables avoids confusing "per line" with "per order" during aggregation or reporting.

### 5.2. Building Unique Indexes for Joined Sources

Instead of scanning the entire product table for each order line, build two local `Map` indexes. In the example, the `Map` lives only inside the call; it is not exposed for external mutation.

```ts
function uniqueIndex<T>(
  rows: readonly T[],
  keyOf: (row: T) => string,
  source: string,
): Result<Map<string, T>> {
  const index = new Map<string, T>();

  for (const row of rows) {
    const key = keyOf(row);
    if (typeof key !== "string" || key.trim() === "") {
      return fail("INVALID_KEY", source + ": empty or invalid key");
    }
    if (index.has(key)) {
      return fail("DUPLICATE_KEY", source + ": duplicate key " + key);
    }
    index.set(key, row);
  }

  return { ok: true, value: index };
}
```

This function checks uniqueness on the **exact key string received**, rather than deciding on its own whether `"but"` equals `"BUT"`. If business rules require normalization, perform it before building the index. `Customer` and `Product` values must have their structure and value ranges validated in the adapter; indexing does not replace decoding.

### 5.3. Flattening, Joining, Calculating, and Aggregating

```ts
function buildReport(
  orders: readonly Order[],
  customers: readonly Customer[],
  products: readonly Product[],
): Result<Report> {
  const customersResult = uniqueIndex(
    customers, row => row.customerId, "Customers",
  );
  if (!customersResult.ok) return customersResult;

  const productsResult = uniqueIndex(
    products, row => row.sku, "Products",
  );
  if (!productsResult.ok) return productsResult;

  const customerById = customersResult.value;
  const productBySku = productsResult.value;
  const seenOrders = new Set<string>();
  const flatLines: FlatLine[] = [];
  const orderTotals: OrderTotal[] = [];

  for (const order of orders) {
    if (typeof order.orderId !== "string" ||
        order.orderId.trim() === "" ||
        typeof order.customerId !== "string" ||
        order.customerId.trim() === "" ||
        !Array.isArray(order.lines) ||
        order.lines.length === 0) {
      return fail("INVALID_ORDER", "Order missing key or line list");
    }
    if (seenOrders.has(order.orderId)) {
      return fail("DUPLICATE_KEY", "Duplicate orderId: " + order.orderId);
    }
    seenOrders.add(order.orderId);

    const customer = customerById.get(order.customerId);
    if (customer === undefined) {
      return fail("MISSING_CUSTOMER", "Missing customer: " + order.customerId);
    }

    let totalVnd = 0;
    for (let i = 0; i < order.lines.length; i++) {
      const line = order.lines[i];
      if (typeof line.sku !== "string" ||
          line.sku.trim() === "" ||
          !Number.isSafeInteger(line.quantity) ||
          line.quantity <= 0) {
        return fail("INVALID_ORDER", "Invalid line in " + order.orderId);
      }

      const product = productBySku.get(line.sku);
      if (product === undefined) {
        return fail("MISSING_PRODUCT", "Missing product: " + line.sku);
      }
      if (!Number.isSafeInteger(product.unitPriceVnd) ||
          product.unitPriceVnd < 0) {
        return fail("INVALID_PRICE", "Invalid price: " + line.sku);
      }

      const amountVnd = line.quantity * product.unitPriceVnd;
      const nextTotal = totalVnd + amountVnd;
      if (!Number.isSafeInteger(amountVnd) ||
          !Number.isSafeInteger(nextTotal)) {
        return fail("OVERFLOW", "Amount exceeds safe integer in " + order.orderId);
      }

      flatLines.push({
        orderId: order.orderId,
        lineNo: i + 1,
        customerId: order.customerId,
        city: customer.city,
        sku: line.sku,
        quantity: line.quantity,
        unitPriceVnd: product.unitPriceVnd,
        amountVnd,
      });
      totalVnd = nextTotal;
    }

    orderTotals.push({
      orderId: order.orderId,
      lineCount: order.lines.length,
      totalVnd,
    });
  }

  return { ok: true, value: { lines: flatLines, totals: orderTotals } };
}
```

The code uses **local** variables `totalVnd`, `flatLines`, and `Map`s to avoid unnecessary allocations in the loop. This is mutation scoped strictly inside the function; inputs are not modified, and no database connection or cache is silently called during computation. A system needing to protect outputs from caller mutation after return can create an immutable snapshot or explicitly define output ownership.

### 5.4. Running the Example on Normalized Data

```ts
const orders: readonly Order[] = [
  {
    orderId: "DH-101",
    customerId: "KH-01",
    lines: [
      { sku: "BUT", quantity: 2 },
      { sku: "SACH", quantity: 1 },
    ],
  },
  {
    orderId: "DH-102",
    customerId: "KH-02",
    lines: [{ sku: "BUT", quantity: 3 }],
  },
];

const customers: readonly Customer[] = [
  { customerId: "KH-01", city: "Hanoi" },
  { customerId: "KH-02", city: "Da Nang" },
];

const products: readonly Product[] = [
  { sku: "BUT", unitPriceVnd: 5000 },
  { sku: "SACH", unitPriceVnd: 120000 },
];

const result = buildReport(orders, customers, products);
if (!result.ok) {
  throw new Error(result.error.code + ": " + result.error.message);
}

console.log(result.value.lines.length); // 3.
console.log(result.value.totals);        // DH-101: 130000; DH-102: 15000.
```

Order lines table after joining and computing line amounts:

| orderId | lineNo | city | sku | quantity | unitPriceVnd | amountVnd |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| DH-101 | 1 | Hanoi | BUT | 2 | 5,000 | 10,000 |
| DH-101 | 2 | Hanoi | SACH | 1 | 120,000 | 120,000 |
| DH-102 | 1 | Da Nang | BUT | 3 | 5,000 | 15,000 |

Order totals table:

| orderId | lineCount | totalVnd |
| --- | ---: | ---: |
| DH-101 | 2 | 130,000 |
| DH-102 | 1 | 15,000 |

Total revenue across both orders is **145,000 VND**. The `city` field repeats per line because the table's grain is **order line**. Intentional repetition can be convenient for analytics, but it must not be misinterpreted as representing distinct customers.

### 5.5. When to Use `flatMap()`?

If the input is already validated and the task only needs to expand child lists, the flattening step can be written with `flatMap()` instead of an explicit loop:

```ts
const flattened = orders.flatMap(order =>
  order.lines.map((line, index) => ({
    orderId: order.orderId,
    lineNo: index + 1,
    customerId: order.customerId,
    sku: line.sku,
    quantity: line.quantity,
  })),
);
console.log(flattened.length); // 3.
```

`flatMap()` returns a new array with child elements spread out one level and does not mutate the input array. However, it does not validate values, solve joins or missing data, and can allocate large intermediate arrays. For pipelines that must stop immediately on error or stream large volumes, explicit loops or iterators/generators provide better control over memory and error flow.

### 5.6. Limitations of the Example

The code above illustrates a **pre-validated snapshot** that is not mutated during the function call. TypeScript's `readonly` signature does not lock objects at runtime: if an adapter hands the same arrays to another mutating component, the function could observe changing data. With real data, adapters must validate structure from `unknown`, create stable copies/versions, or enforce equivalent ownership rules.

The function assumes `city` is already valid under `Customers`' contract; if city is required, the decoder must verify it is a valid string. Similarly, a `Product` record needs a price and a **defined price version**. Do not use the current price to recalculate a historical order if the contract requires the price at the time the order was placed.

## 6. Joining Data Is More Than Matching Keys

Real-world sources often differ in update timing, format, ownership, and reliability. Even when join keys match, results can still be **wrong in timing or semantics**.

| Issue | Example | Boundary Design Approach |
| --- | --- | --- |
| **Different point in time** | Order placed at 9:00, price table read at 10:00 | Use `priceVersion` or price effective at `orderedAt` per business rules. |
| **Late-arriving data** | Delivery event arrives after report closed | Use event time, windows, and a report adjustment/recomputation policy. |
| **Duplicate records** | Event source retries delivery | Use event ID / idempotency key and a time-bounded deduplication rule. |
| **Attribute conflict** | Two sources provide different `city` values | Define the authoritative source, effective time, and conflict recording. |
| **Missing foreign key** | Order references `KH-99` not yet in customer table | Block, hold for enrichment, or output a reconciliation list depending on goal. |
| **Schema mismatch** | Source A uses `customer_id`, Source B uses `customerId` | Adapters convert to a canonical contract and manage schema versions. |
| **Unit mismatch** | Source A prices in VND, Source B in USD cents | Specify currency codes, unit systems, exchange-rate versions, and rounding before summing. |
| **Access control mismatch** | Customer table contains personal data unneeded for reports | Project only required columns; do not flatten and broadcast the entire customer object. |

### 6.1. Consistent Snapshots and Source of Truth

If three sources are read at three different points in time, the result does not automatically form a "system-wide snapshot." Choose one of these approaches:

- **Shared snapshot / transaction**, when infrastructure supports a common consistency boundary.
- **Join by version or effective timestamp**, such as product price at order placement time.
- **Eventual consistency** with explicit pending, adjustment, or recomputation states.
- **Stamp sources and read timestamps** so consumers know which data the result reflects.

Especially for prices, taxes, exchange rates, and promotional policies, **effective time** usually matters more than "the latest record in the database."

### 6.2. Key Types and Reproducibility

A repeated aggregation over the same snapshot must yield the same values. To achieve that:

1. Have stable keys for orders, order lines, events, and reference records.
2. Deduplicate before computing if sources have retry mechanisms that re-emit records.
3. Do not depend on arbitrary database return order; if output is ordered, specify explicit sort keys.
4. Do not read system clock or current price implicitly inside transformation functions; pass the chosen timestamp/version.
5. When writing processed results, use an idempotency key or upsert on the appropriate business key.

Note: sorting is not deduplication, and deduplication should not blindly "keep the first record" without a rule for selecting the valid record.

## 7. Performance: Row Count, Indexes, and Memory Bounds

With `N` orders, `L` total nested lines, `C` customers, and `P` products, building hash indexes and iterating over lines has expected time complexity **`O(C + P + N + L)`**, assuming `Map` operations take near-constant average time. Memory for indexes is **`O(C + P)`** and the flattened output is **`O(L)`**, excluding source data, totals table, and runtime overhead.

Scanning all of `Products` with `find()` per line can increase product matching to **`O(L × P)`**. Thus, simply changing lookup to key indexing yields major gains without complex data structures.

### 7.1. Watch Out for Unexpected Row Growth

Suppose 20,000 order lines join with a promotions table having **three matching rows per `sku`**. A join without cardinality control can produce **60,000 rows**. If line amounts are summed afterward without defining promotion rules, revenue gets multiplied erroneously.

Before every join, document:

- Which side is unique by key?
- How many rows may one input row match?
- Is dropping or multiplying rows allowed?
- What are the expected minimum and maximum total row counts?
- On no match or multiple matches, do we return an error, keep a missing state, or apply a selection rule?

### 7.2. Batching, Streaming, and Keeping the Working Set Small

You do not always need to flatten the entire history into an array in RAM. You can:

- Read `Orders` incrementally, emit child rows gradually (*streaming flatten*), and aggregate after each order.
- Keep only lookup indexes that truly fit in memory; for very large reference tables, use database joins, partitioning, or batched lookup services.
- Project needed fields **before joining**, avoiding pulling unneeded data into the working set.
- With batching, bound rows or bytes per batch; monitor peak memory, queue depth, and backpressure.
- For late data, use windows / event time and result-update mechanisms rather than appending to an uncorrectable counter.

Batch size is a trade-off: too small causes orchestration overhead; too large increases memory and result-publication latency. Measure with realistic record size distributions and key skew.

### 7.3. How Do AoS, SoA, ECS, and SIMD Relate?

After joining, an **Array of Structures (AoS)** output of `FlatLine` records is easy to understand and suited for APIs. If only computing `amountVnd` across millions of rows, a processing kernel might convert to **Structure of Arrays (SoA)**: separate `quantity[]` and `unitPriceVnd[]` columns aligned by row index. However, conversion cost, memory, and `orderId` traceability requirements must be weighed.

In **ECS**, each entity has data components, while systems iterate groups possessing the required components. That is also selecting and combining data by presence, though **not identical** to relational joins; adding/removing components, archetypes, and read/write schedules require separate management.

**SIMD** can help in uniform arithmetic loops over contiguous arrays after data is joined. It does not directly solve string key lookup, missing-record checks, or many-to-many joins. For currency requiring exactness, maintain safe integers/decimals or appropriate rules; never convert money to 32-bit floats merely to facilitate vectorization.

## 8. Testing: Verify Both Data and Row Counts

A pipeline can compute `quantity × price` accurately for every line and still produce the wrong total because a join duplicated or dropped rows. Tests must cover **cardinality, correctness, and error policies**.

| Test Case | Expectation |
| --- | --- |
| Two orders, three lines from example | Exactly 3 flat rows; totals `DH-101 = 130000`, `DH-102 = 15000`. |
| Order with missing `lines` or empty array | Data error per strict contract; order not silently lost. |
| `sku` absent from product table | `MISSING_PRODUCT`, does not default to price 0. |
| `customerId` absent | `MISSING_CUSTOMER`, does not invent a dummy customer. |
| Price table has two rows with same `sku` | `DUPLICATE_KEY` before calculation, avoiding row multiplication. |
| Duplicate `orderId` | `DUPLICATE_KEY`; does not double-count the same order. |
| `quantity = 0`, negative, non-integer, or unsafe | `INVALID_ORDER`. |
| Negative or non-safe-integer unit price | `INVALID_PRICE`. |
| Multiplication or addition exceeds safe integer | `OVERFLOW`, does not emit inaccurate report. |
| Permuting input order/line order | Per-order total values unchanged; line table follows input order if contract specifies. |
| Reference table changes after snapshot taken | In-progress computation still relies on the chosen snapshot. |
| Joining with multi-version price table | Selects version or returns error per policy, never accidentally multiplies rows. |

Add **property-based invariant checks**:

- Every `FlatLine` has an `orderId` pointing to an order in the input snapshot.
- When all references are valid and line arrays are non-empty, output row count equals the **sum of line counts across orders**.
- For each order, `totalVnd` equals the sum of `amountVnd` for lines sharing that `orderId`.
- No two output rows share the same `(orderId, lineNo)` pair in the snapshot.
- All amounts are in VND, never mixed with other currencies.

## 9. Analysis Template Before Flattening and Joining Sources

```text
Output goal and grain (what each row represents):
Data sources, nested structure, timestamp/version of each source:
Required fields, null/missing/empty semantics, and data types:
Keys of parent record, child record, and join keys to other sources:
Key normalization rules and duplicate-record handling:
Expected cardinality for each relationship:
Join type and policy for unmatched / multi-matched records:
Measurement unit, currency, and effective-time rules:
Source fields and lineage paths to retain in output:
Pipeline ordering and determinism:
Steps for decoding, flatten, join, calculation, group, and export:
Capacity limits, working set, batch size, and backpressure:
Ownership contracts, snapshots, and mutable state boundaries:
Tests for row counts, monetary totals, missing data, and late data:
```

**Practice Exercise.** An order `DH-201` has two lines: `BUT` quantity 2 and `SACH` quantity 1. The price table has two versions for `BUT`: 5,000 VND effective before **2026-12-01** and 6,000 VND effective from **2026-12-01**; `SACH` costs 120,000 VND. The order was created on **2026-12-05**. Tasks:

1. Design inputs containing `orderedAt` and a rule for selecting price by effective time; specify the time zone or Instant used in comparisons.
2. Flatten the two lines with key `(orderId, lineNo)`, then join exactly **one** price version per line.
3. Compute the total amount and compare against a buggy join matching both `BUT` versions to observe the row-multiplication bug.
4. Specify policies when price effective intervals overlap, no price matches, or an order event arrives late.
5. Propose a batch-processing approach for millions of orders without losing `orderId`, price version, or traceability metadata.

Flattening nested data and joining multiple sources are truly safe only when **grain, keys, cardinality, effective time, and error policies** are made explicit. When each step is a transformation with a clear contract, you keep an understandable design with minimal shared state while laying the groundwork to optimize indexes, memory layout, batching, or arithmetic loops when measurements show it is necessary.
