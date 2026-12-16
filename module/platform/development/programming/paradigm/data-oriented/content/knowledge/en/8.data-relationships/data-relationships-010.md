# In-Memory Relationship Models and Database Boundaries

## Learning Objectives

After this lesson, you can:

1. Distinguish **relationships in the domain model**, **links across in-memory data**, and **database constraints**; never confuse object references with foreign keys.
2. Choose representations for **one-to-one**, **one-to-many**, and **many-to-many** relationships using IDs, link tables, edge lists, nested records, or in-memory indexes.
3. Build task-specific **read models** using `Map`, `ReadonlyMap`, and key-grouped collections; establish data ownership and protect referential integrity.
4. Create testable **joins** and data transformations without forcing domain code to query the database directly.
5. Identify boundaries around **snapshots, transactions, foreign keys, concurrency, caches, and versions**; understand why pure in-memory updates never replace storage transactions.
6. Evaluate trade-offs across **memory, locality, N+1 queries, index costs, AoS/SoA, ECS, and batch processing** on real data.

## 1. A Data Relationship Has Three Distinct Perspectives

Suppose a commerce system has **customers**, **orders**, **order lines**, and **products**:

- A customer can place many orders.
- An order has many order lines.
- Each order line references a product.
- A product can appear across many different orders.

These are **business relationships**. Moving from those relationships to storage and processing involves separate decisions:

| Perspective | Question | Example |
|---|---|---|
| **Domain model** | Which concepts relate to which? What are the invariants and lifecycles? | An order must belong to a customer; order lines belong to an order |
| **Database** | How are relationships persisted, indexed, and protected via constraints/transactions? | `orders.customer_id` is a foreign key to `customers.id` |
| **Application memory** | Which data does an operation need, and how should it be joined efficiently? | `Map<OrderId, Order>` and `Map<OrderId, OrderLine[]>` |

**There is no requirement** that in-memory structures mirror physical database tables. A reporting request might need only an aggregated DTO; an order-edit use case needs status and version; a revenue job needs numeric columns processed in batches.

In **Data-Oriented Programming (DOP)**, we express data contracts and transformations explicitly rather than letting business logic accidentally depend on how an ORM loads tables, a mutable object graph, or hidden database fetches.

### 1.1. General Data Flow

```mermaid
flowchart LR
    DB["Database<br/>Tables + foreign keys + transactions"] --> AD["Repository / query adapter<br/>Read and validate"]
    AD --> SNAP["In-memory snapshot / read model<br/>IDs + indexes + needed data"]
    SNAP --> CALC["Pure transformations<br/>join, sum, filter"]
    CALC --> OUT["DTO / result"]
    OUT -.-> USE["Application use case"]
    USE -.-> AD
```

The diagram illustrates **separation of responsibilities**, not a mandatory pipeline for every operation. Some aggregate queries belong in the database rather than pulling every record into RAM; some operations require immediate transactional writes in the repository.

## 2. Describe Relationships Before Picking Structures

### 2.1. Cardinality: One-to-One, One-to-Many, Many-to-Many

| Relationship | Description | Common Representation |
|---|---|---|
| **1:1** | Each account has at most one separate profile | `profiles.account_id` unique and referencing account |
| **1:N** | One customer has many orders; each order belongs to one customer | `orders.customer_id` |
| **N:1** | Many order lines point to one product | `order_lines.product_id` |
| **N:M** | An order has many products and a product appears in many orders | `order_lines` as a link table with its own attributes |
| **Optional relationship** | An order may not yet have an assigned staff member | `assigned_to_id` nullable per contract |
| **Recursive relationship** | A category may have a parent category | `categories.parent_id`, requiring cycle checks |

A **many-to-many** relationship is rarely just "ID arrays on both ends." There are often **link attributes**, such as quantity, price at placement, line number, join date, or role.

In the order example, an order line carries its own semantics:

```text
Order O-101
    |-- Line 1: Product P-BOOK, quantity = 2, unitPriceVnd = 50000
    |-- Line 2: Product P-PEN,  quantity = 3, unitPriceVnd = 5000

Order O-102
    |-- Line 1: Product P-BOOK, quantity = 1, unitPriceVnd = 52000
```

Product `P-BOOK` appears in multiple orders, yet **each line's price** is the price recorded for that order. Never default to current catalog prices to recompute historical revenue.

### 2.2. A Relationship Is More Than an Arrow

When specifying a link, answer:

1. **Is it mandatory?** Can an order line exist without an order?
2. **How many items on each end?** Can the same SKU appear twice in one order?
3. **Who owns the lifecycle?** When an order is deleted, are lines deleted, archived, or transitioned?
4. **Who may alter the link?** Who has permission to assign an order to a customer?
5. **Which invariants must hold?** Can lines on a confirmed order still be modified?
6. **Must history be saved?** Must product price and name at purchase time be snapshotted?
7. **Where is the consistency boundary?** On write, must the whole order and all lines validate together?

These answers are **domain-modeling** decisions; they cannot be deduced simply from a column named `*_id`.

## 3. Stable IDs or Object References?

There are two ways to envision the link between an order and a customer.

### 3.1. Holding Direct Object References

```typescript
type CustomerObject = {
  id: string;
  name: string;
};

type OrderObject = {
  id: string;
  customer: CustomerObject;
};

const customer = { id: "C-1", name: "Lan" };
const orderA: OrderObject = { id: "O-1", customer };
const orderB: OrderObject = { id: "O-2", customer };

customer.name = "Recently changed name";
console.log(orderA.customer.name); // Recently changed name
console.log(orderB.customer.name); // Recently changed name
```

This is convenient inside a tightly managed object graph. However, it introduces **aliasing**: multiple branches hold references to the same mutable object. Updating in one place makes changes appear elsewhere without explicit state propagation.

Adding a reverse link `customer.orders` can introduce cycles. Cycles are not inherently wrong, yet complicate serialization, deep cloning, hashing, equality checks, and data authorization.

### 3.2. Holding IDs and Looking Up Relationships When Needed

```typescript
type Customer = Readonly<{
  id: string;
  name: string;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
}>;

const customers = new Map<string, Customer>([
  ["C-1", { id: "C-1", name: "Lan" }]
]);

const order: Order = { id: "O-1", customerId: "C-1" };
const owner = customers.get(order.customerId);
```

Advantages:

- Data has clear **identity boundaries**, avoiding cyclic object graphs.
- A record can be replaced with a new version while keeping link keys intact.
- Easy to build distinct projections per use case.
- IDs serialize explicitly, convenient for APIs and events.
- Clear distinction between fields **currently in RAM** and fields requiring external fetches.

**Drawbacks:** ID references require a lookup source; missing target records produce **dangling references**. Integrity must be protected when building or restoring read models. Multiple `Map`s also carry memory overhead and index maintenance cost.

### 3.3. When Should Data Be Embedded?

An `OrderLine` is commonly **embedded in the order** in memory when:

- Lines belong to the order's lifecycle.
- Use cases typically read/write all lines of an order together.
- Order-level invariants must be protected, such as line count limits or finalized state.

Conversely, a system-wide shared `Product` should typically be referenced by `productId`; there is no need to embed the entire catalog inside every order.

Here is the hybrid approach:

```typescript
type OrderWithEmbeddedLines = Readonly<{
  id: string;
  customerId: string;
  lines: ReadonlyArray<{
    productId: string;
    quantity: number;
    unitPriceVnd: number;
  }>;
}>;
```

**There is no universal rule that "everything must use IDs" or "everything must be embedded."** Choose based on **invariants, lifecycles, access patterns, and ownership**.

## 4. Three In-Memory Relationship Representations

| Representation | Example | Advantages | Limitations |
|---|---|---|---|
| **Object graph** | `order.customer.name` | Intuitive for a small use case | Aliasing, cycles, hidden loading, hard to isolate snapshots |
| **Records by ID** | `ordersById.get(id)`, `order.customerId` | Independent identity, easy indexing and projection | Requires joins and missing-key checks |
| **Index / adjacency list** | `linesByOrder.get(orderId)` | Fast access to items along a relationship | Extra memory; updates must sync indexes |

Records by ID and secondary indexes are not two equal sources of truth. Designate a **canonical data source** and treat indexes as **derived data** that can be rebuilt or updated by contract.

### 4.1. Adjacency Lists and Secondary Indexes

Suppose there are 100,000 order lines. To fetch lines for order `O-12`, scanning:

```typescript
const linesForOrder = allLines.filter(
  line => line.orderId === "O-12"
);
```

iterates over all of `allLines`: \(O(N)\) work per query.

Building an index once:

```typescript
const linesByOrder = new Map<string, OrderLine[]>();

for (const line of allLines) {
  const group = linesByOrder.get(line.orderId) ?? [];
  group.push(line);
  linesByOrder.set(line.orderId, group);
}

const selected = linesByOrder.get("O-12") ?? [];
```

costs roughly \(O(N)\) to build, after which key lookups take near \(O(1)\) expected time plus iterating the group's items. This reflects average hash-map complexity models, not an absolute runtime guarantee.

**Note:** the snippet uses a mutable `Map` and arrays during the **index-building phase**. Once published as an immutable read model, external code must never mutate these arrays arbitrarily. Expose `ReadonlyMap`/`ReadonlyArray` in public APIs, restrict access via factories, or freeze/manage ownership as appropriate for your environment.

### 4.2. Reverse Indexes

If business workflows need to find which orders use product `P-BOOK`, build an additional index:

```text
linesByOrder:
  O-101 -> [line1, line2]
  O-102 -> [line1]

linesByProduct:
  P-BOOK -> [O-101/line1, O-102/line1]
  P-PEN  -> [O-101/line2]
```

Reverse indexes accelerate one query pattern yet **increase memory and update work**. Do not build indexes in every direction just because you can: measure which use cases actually need them, or let the database serve those queries via appropriate indexes.

## 5. What Do Databases Guarantee That `Map` Does Not?

Relational databases provide mechanisms to enforce and persist links between records: **primary keys**, **foreign keys**, **unique constraints**, **check constraints**, **transactions**, **isolation**, **indexes**, and deletion rules.

In memory, `Map` provides only a lookup structure. For example:

```typescript
const orders = new Map([
  ["O-1", { id: "O-1", customerId: "C-NOT-FOUND" }]
]);
// Map has no awareness that customerId lacks a target record.
```

A database with foreign keys rejects writing a missing `customerId`. Yet databases also **do not automatically understand every business invariant** such as "cannot add lines to a paid order" unless constraints, transactions, triggers, or application logic enforce that rule.

### 5.1. Illustrative SQL Schema

The example below uses PostgreSQL-like types and syntax; other DBMSs may differ.

```sql
CREATE TABLE customers (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL
);

CREATE TABLE products (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  active BOOLEAN NOT NULL,
  current_price_vnd BIGINT NOT NULL
    CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
  id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL
    REFERENCES customers(id) ON DELETE RESTRICT,
  status TEXT NOT NULL
    CHECK (status IN ('draft', 'submitted')),
  version BIGINT NOT NULL DEFAULT 0
    CHECK (version >= 0)
);

CREATE TABLE order_lines (
  order_id TEXT NOT NULL
    REFERENCES orders(id) ON DELETE CASCADE,
  line_no INTEGER NOT NULL
    CHECK (line_no >= 1),
  product_id TEXT NOT NULL
    REFERENCES products(id) ON DELETE RESTRICT,
  quantity INTEGER NOT NULL
    CHECK (quantity > 0),
  unit_price_vnd BIGINT NOT NULL
    CHECK (unit_price_vnd >= 0),
  PRIMARY KEY (order_id, line_no)
);

CREATE INDEX idx_orders_customer
  ON orders(customer_id);

CREATE INDEX idx_order_lines_product
  ON order_lines(product_id);
```

Meaning:

- `orders.customer_id` preserves the customer–order link.
- Pair `(order_id, line_no)` uniquely identifies each line of an order.
- `order_lines.product_id` ensures referenced products exist.
- `unit_price_vnd` is the **price snapshotted at line creation**, never using `products.current_price_vnd` to recompute history.
- Foreign keys and `CHECK`s guard certain invariants across **all write paths** into the database.

**Deletion note:** `ON DELETE CASCADE` is a policy choice, not a default recommendation. In real commerce systems, confirmed orders and lines are often barred from physical deletion; archiving, audit trails, and data retention policies are usually required. This schema only illustrates basic constraint enforcement.

### 5.2. SQL Can Return a Projection Directly

Not every request needs all orders and products loaded into RAM. To display an order:

```sql
SELECT
  o.id AS order_id,
  o.version,
  c.name AS customer_name,
  l.line_no,
  l.product_id,
  p.name AS current_product_name,
  l.quantity,
  l.unit_price_vnd
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
JOIN order_lines AS l ON l.order_id = o.id
JOIN products AS p ON p.id = l.product_id
WHERE o.id = :order_id
ORDER BY l.line_no;
```

This join returns one SQL row per order line, repeating some order fields. Adapters can group them into a DTO, or the database can use suitable aggregations depending on the goal.

For orders with zero lines, this `INNER JOIN` returns no row for that order. If a use case must return empty orders, choose `LEFT JOIN` and handle `NULL` carefully.

Both **database joins** and **in-memory joins** are valid depending on purpose. Choose execution placement based on data volume read, query counts, freshness, indexes, mutability, and network cost.

## 6. TypeScript Example: Building an In-Memory Relational Read Model

We illustrate a read-only model that validates integrity when constructed from received data. Code snippets in Sections 6–8 are designed to assemble into one TypeScript file.

### 6.1. Domain Records and Reference Keys

```typescript
type Customer = Readonly<{
  id: string;
  name: string;
}>;

type Product = Readonly<{
  id: string;
  name: string;
  active: boolean;
  currentPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: "draft" | "submitted";
  version: number;
}>;

type OrderLine = Readonly<{
  orderId: string;
  lineNo: number;
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type RelationalRows = Readonly<{
  customers: ReadonlyArray<Customer>;
  products: ReadonlyArray<Product>;
  orders: ReadonlyArray<Order>;
  orderLines: ReadonlyArray<OrderLine>;
}>;

type MemoryView = Readonly<{
  customersById: ReadonlyMap<string, Customer>;
  productsById: ReadonlyMap<string, Product>;
  ordersById: ReadonlyMap<string, Order>;
  linesByOrder: ReadonlyMap<string, ReadonlyArray<OrderLine>>;
}>;
```

This is an **in-memory data model**, not ORM objects with `save()` methods or lazy properties firing SQL queries.

Assume `RelationalRows` has already passed an external decoding layer. TypeScript `Readonly` restricts assignment at compile time only; it does not validate JSON, verify target existence, or prevent `Map` mutation at runtime.

An API receiving network payloads as `unknown` must parse and run basic type checks before invoking the functions below. The example further checks key invariants to demonstrate safe index construction.

### 6.2. Returning Errors as Data

```typescript
type RelationErrorCode =
  | "INVALID_RECORD"
  | "DUPLICATE_KEY"
  | "MISSING_REFERENCE"
  | "INVALID_AMOUNT"
  | "ORDER_NOT_FOUND"
  | "PRODUCT_NOT_FOUND"
  | "ORDER_CLOSED"
  | "PRODUCT_INACTIVE"
  | "VERSION_OVERFLOW"
  | "LINE_NUMBER_OVERFLOW";

type RelationError = Readonly<{
  code: RelationErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: RelationError }>;

function fail(
  code: RelationErrorCode,
  path: string,
  message: string
): Result<never> {
  return { ok: false, error: { code, path, message } };
}

function validId(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function nonNegativeSafeInt(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value >= 0;
}

function positiveSafeInt(value: unknown): value is number {
  return nonNegativeSafeInt(value) && value > 0;
}
```

Separating `code` and `path` from human-readable messages helps clients and tests pinpoint causes reliably. Larger systems may also distinguish user input errors from corrupted internal data, database timeouts, or version conflicts.

### 6.3. Validating and Building Indexes

For simplicity, the function is **fail-fast**: upon finding the first integrity error, it returns an error rather than publishing a `MemoryView` with broken links.

```typescript
function buildMemoryView(rows: RelationalRows): Result<MemoryView> {
  const customers = new Map<string, Customer>();
  const products = new Map<string, Product>();
  const orders = new Map<string, Order>();

  // 1. Build ID lookup tables for parent entities.
  for (const customer of rows.customers) {
    if (!validId(customer.id) || typeof customer.name !== "string") {
      return fail("INVALID_RECORD", "customers", "Invalid customer data");
    }
    if (customers.has(customer.id)) {
      return fail("DUPLICATE_KEY", "customers.id", "Duplicate customer ID");
    }
    customers.set(customer.id, customer);
  }

  for (const product of rows.products) {
    if (!validId(product.id) ||
        typeof product.name !== "string" ||
        typeof product.active !== "boolean" ||
        !nonNegativeSafeInt(product.currentPriceVnd)) {
      return fail("INVALID_RECORD", "products", "Invalid product data");
    }
    if (products.has(product.id)) {
      return fail("DUPLICATE_KEY", "products.id", "Duplicate product ID");
    }
    products.set(product.id, product);
  }

  // 2. Orders may reference only existing customers.
  for (const order of rows.orders) {
    if (!validId(order.id) ||
        !validId(order.customerId) ||
        !nonNegativeSafeInt(order.version) ||
        (order.status !== "draft" && order.status !== "submitted")) {
      return fail("INVALID_RECORD", "orders", "Invalid order data");
    }
    if (orders.has(order.id)) {
      return fail("DUPLICATE_KEY", "orders.id", "Duplicate order ID");
    }
    if (!customers.has(order.customerId)) {
      return fail(
        "MISSING_REFERENCE",
        "orders.customerId",
        "Order references non-existent customer"
      );
    }
    orders.set(order.id, order);
  }

  // 3. Group lines by orderId. Use nested Maps to catch
  //    duplicate lineNo per order without string key concatenation.
  const groups = new Map<string, Map<number, OrderLine>>();

  for (const line of rows.orderLines) {
    if (!validId(line.orderId) ||
        !validId(line.productId) ||
        !positiveSafeInt(line.lineNo) ||
        !positiveSafeInt(line.quantity) ||
        !nonNegativeSafeInt(line.unitPriceVnd)) {
      return fail("INVALID_RECORD", "orderLines", "Invalid order line data");
    }

    if (!orders.has(line.orderId) ||
        !products.has(line.productId)) {
      return fail(
        "MISSING_REFERENCE",
        "orderLines",
        "Order line references non-existent order or product"
      );
    }

    let byLineNo = groups.get(line.orderId);
    if (byLineNo === undefined) {
      byLineNo = new Map<number, OrderLine>();
      groups.set(line.orderId, byLineNo);
    }
    if (byLineNo.has(line.lineNo)) {
      return fail(
        "DUPLICATE_KEY",
        "orderLines.lineNo",
        "Duplicate line number within an order"
      );
    }

    byLineNo.set(line.lineNo, line);
  }

  // 4. Convert locally built indexes into a read-only contracted view.
  const linesByOrder = new Map<string, ReadonlyArray<OrderLine>>();

  for (const [orderId, byLineNo] of groups) {
    const lines = Array.from(byLineNo.values())
      .sort((a, b) => a.lineNo - b.lineNo);
    linesByOrder.set(orderId, lines);
  }

  return {
    ok: true,
    value: {
      customersById: customers,
      productsById: products,
      ordersById: orders,
      linesByOrder
    }
  };
}
```

Thanks to this model-building step, downstream operations can rely on:

- Every parent ID is unique within the loaded dataset.
- Every order references a customer present in the snapshot.
- Every order line references an order and product present in the snapshot.
- Pairs `(orderId, lineNo)` never duplicate.
- Quantities, prices, and versions are safe integers per contract.
- Each order's lines are sorted by `lineNo`.

**Important limitation:** the function checks only declared structural relationships; it does not prove data **was read from the same consistent point in time**. If an adapter loads customers, orders, and lines via three separate queries while data mutates, a "skewed/hybrid" snapshot can result. When consistency is required, use read transactions, snapshot versions, or appropriate database queries.

### 6.4. Why Not Publish Mutable `Map`s Directly Everywhere?

`ReadonlyMap` blocks `set`/`delete` calls under ordinary TypeScript typing, yet the underlying runtime object is still a `Map`. Anyone holding a mutable reference can mutate it.

Hence **ownership** rules are needed:

1. `buildMemoryView` keeps index-building maps strictly local.
2. View consumers perform lookups only, never casting back to mutate.
3. State-transition functions construct new maps/arrays or use privately owned drafts.
4. When ingesting untrusted inputs or isolating runtime plugins, apply proper encapsulation or copying rather than relying on `ReadonlyMap` alone.

The same principle applies to `Customer`, `Order`, and `OrderLine` instances placed into maps: if callers retain mutable aliases, true immutability does not exist.

## 7. In-Memory Joins: Building Purpose-Fit Projections

An "order detail" use case needs:

- Order ID and version.
- Customer name.
- Lines with SKU/product name, quantity, line unit price, and line total.
- Order subtotal.

This is a **projection**, not a verbatim copy of all tables.

### 7.1. Output Data Types

```typescript
type OrderDetailLine = Readonly<{
  lineNo: number;
  productId: string;
  currentProductName: string;
  quantity: number;
  unitPriceVnd: number;
  lineTotalVnd: number;
}>;

type OrderDetail = Readonly<{
  orderId: string;
  version: number;
  customerName: string;
  currency: "VND";
  lines: ReadonlyArray<OrderDetailLine>;
  subtotalVnd: number;
}>;
```

The `currentProductName` field highlights that this name comes from the **current catalog in the snapshot**, not a guarantee of the name at placement time. If historical invoices require the name as of purchase time, snapshot the name onto `OrderLine` or query a versioned historical source.

### 7.2. Pure Join and Calculation Function

```typescript
function getOrderDetail(
  view: MemoryView,
  orderId: string
): Result<OrderDetail> {
  const order = view.ordersById.get(orderId);
  if (order === undefined) {
    return fail("ORDER_NOT_FOUND", "orderId", "Order not found");
  }

  const customer = view.customersById.get(order.customerId);
  if (customer === undefined) {
    return fail(
      "MISSING_REFERENCE",
      "orders.customerId",
      "Snapshot missing referenced customer"
    );
  }

  const sourceLines = view.linesByOrder.get(orderId) ?? [];
  const lines: OrderDetailLine[] = [];
  let subtotalVnd = 0;

  for (const line of sourceLines) {
    const product = view.productsById.get(line.productId);
    if (product === undefined) {
      return fail(
        "MISSING_REFERENCE",
        "orderLines.productId",
        "Snapshot missing referenced product"
      );
    }

    const lineTotalVnd = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotalVnd) ||
        !Number.isSafeInteger(subtotalVnd + lineTotalVnd)) {
      return fail(
        "INVALID_AMOUNT",
        "orderLines",
        "Subtotal exceeds safe integer range"
      );
    }

    subtotalVnd += lineTotalVnd;
    lines.push({
      lineNo: line.lineNo,
      productId: line.productId,
      currentProductName: product.name,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd,
      lineTotalVnd
    });
  }

  return {
    ok: true,
    value: {
      orderId: order.id,
      version: order.version,
      customerName: customer.name,
      currency: "VND",
      lines,
      subtotalVnd
    }
  };
}
```

`getOrderDetail` makes no database calls, reads no system clock, and never mutates `view`. Given the **same stable snapshot** and `orderId`, it returns identical results—ideal for unit testing.

Note the result is solely a **subtotal from line snapshot prices**; it excludes taxes, shipping, promotions, or payment eligibility.

### 7.3. Sample Data and Output

```typescript
const rows: RelationalRows = {
  customers: [
    { id: "C-1", name: "Lan" }
  ],
  products: [
    {
      id: "P-BOOK", name: "Book",
      active: true, currentPriceVnd: 52_000
    },
    {
      id: "P-PEN", name: "Pen",
      active: true, currentPriceVnd: 5_000
    }
  ],
  orders: [
    {
      id: "O-101", customerId: "C-1",
      status: "draft", version: 3
    }
  ],
  orderLines: [
    {
      orderId: "O-101", lineNo: 1,
      productId: "P-BOOK",
      quantity: 2, unitPriceVnd: 50_000
    },
    {
      orderId: "O-101", lineNo: 2,
      productId: "P-PEN",
      quantity: 3, unitPriceVnd: 5_000
    }
  ]
};

const built = buildMemoryView(rows);

if (built.ok) {
  const detail = getOrderDetail(built.value, "O-101");

  if (detail.ok) {
    console.log(detail.value.subtotalVnd); // 115000
    console.log(detail.value.customerName); // "Lan"
  }
}
```

Product `P-BOOK` has `currentPriceVnd = 52,000` in the catalog, while the order line records `unitPriceVnd = 50,000`, yielding subtotal \(2\times50,000 + 3\times5,000=115,000\) VND. **This demonstrates the boundary between historical and current data.**

## 8. Updating a Relationship: New In-Memory Version, Conditional Database Write

Suppose a use case must "add a line to a draft order." DOP splits this into two parts:

1. **In-memory decision and state transition:** validate data, compute new state, zero I/O.
2. **Safe persistence guarantee:** repository verifies the expected version still holds and executes an atomic write.

### 8.1. In-Memory State Transition

```typescript
type AddLineCommand = Readonly<{
  orderId: string;
  productId: string;
  quantity: number;
}>;

function addLineToDraft(
  view: MemoryView,
  command: AddLineCommand
): Result<MemoryView> {
  if (!validId(command.orderId) ||
      !validId(command.productId) ||
      !positiveSafeInt(command.quantity)) {
    return fail(
      "INVALID_RECORD",
      "command",
      "Missing ID or invalid quantity"
    );
  }

  const order = view.ordersById.get(command.orderId);
  if (order === undefined) {
    return fail("ORDER_NOT_FOUND", "orderId", "Order not found");
  }
  if (order.status !== "draft") {
    return fail("ORDER_CLOSED", "status", "Order no longer editable");
  }
  if (order.version >= Number.MAX_SAFE_INTEGER) {
    return fail(
      "VERSION_OVERFLOW",
      "orders.version",
      "Version exceeds safe limit"
    );
  }

  const product = view.productsById.get(command.productId);
  if (product === undefined) {
    return fail("PRODUCT_NOT_FOUND", "productId", "Product not found");
  }
  if (!product.active) {
    return fail(
      "PRODUCT_INACTIVE",
      "productId",
      "Product is not available for sale"
    );
  }

  const oldLines = view.linesByOrder.get(order.id) ?? [];
  const lastNo = oldLines.length === 0
    ? 0
    : oldLines[oldLines.length - 1].lineNo;

  if (lastNo >= Number.MAX_SAFE_INTEGER) {
    return fail(
      "LINE_NUMBER_OVERFLOW",
      "lineNo",
      "Cannot generate next line number"
    );
  }

  const nextLine: OrderLine = {
    orderId: order.id,
    lineNo: lastNo + 1,
    productId: product.id,
    quantity: command.quantity,
    unitPriceVnd: product.currentPriceVnd
  };

  // Copy only modified containers.
  const ordersById = new Map(view.ordersById);
  ordersById.set(order.id, {
    ...order,
    version: order.version + 1
  });

  const linesByOrder = new Map(view.linesByOrder);
  linesByOrder.set(order.id, [...oldLines, nextLine]);

  return {
    ok: true,
    value: {
      ...view,
      ordersById,
      linesByOrder
    }
  };
}
```

Key observations:

- Does not mutate input `view.ordersById` or `view.linesByOrder`.
- Customer and product maps are **shared** across versions since they did not change.
- Only the modified order record, its line list, and necessary outer containers are newly created.
- `(orderId, lineNo)` remains unique if the initial read model was valid and all updates follow this rule.
- `version` increments once for the in-memory update.

**Limitations:** the function does not verify caller authorization to edit the order, reserve inventory, confirm the price is still valid at write time, or persist to a database. Those belong to use cases/repositories and broader business contracts.

Additionally, `new Map(view.linesByOrder)` copies the top-level lookup table; for massive datasets, that incurs \(O(N)\) cost in indexed orders. For high-frequency updates, use persistent maps, partitioned indexes, privately owned drafts, or load/update only the targeted aggregate instead of copying a system-wide read model.

### 8.2. Preventing Lost Updates with Versioning

Two requests both read order version 3:

```text
Request A reads version 3 -> builds version 4 with line X
Request B reads version 3 -> builds version 4 with line Y

A writes first, succeeds.
B overwrites without checking version -> line X may be lost.
```

A `saveIfVersionMatches` operation must check and write **atomically**. SQL pseudocode for adding a line:

```sql
BEGIN;

UPDATE orders
SET version = version + 1
WHERE id = :order_id
  AND version = :expected_version
  AND status = 'draft';

-- If updated row count != 1: ROLLBACK and report conflict,
-- do not proceed to INSERT.

INSERT INTO order_lines (
  order_id, line_no, product_id, quantity, unit_price_vnd
)
SELECT
  :order_id, :line_no, p.id, :quantity, p.current_price_vnd
FROM products AS p
WHERE p.id = :product_id
  AND p.active = TRUE;

-- If INSERT does not create exactly one row, or FK/unique error,
-- or domain check fails: ROLLBACK.

COMMIT;
```

This is **pseudocode** illustrating the concept rather than standalone SQL runnable verbatim across all drivers. The application/repository must check row counts, roll back when needed, and handle exceptions and constraint violations. Locking prices from a versioned policy or reserving inventory requires additional transactional/workflow mechanisms.

**Critical condition:** foreign keys keep links valid, yet do not automatically enforce "add lines only when draft," "sufficient stock," or "customer authorized." Enforce checks at the right boundary with suitable isolation.

### 8.3. In-Memory Atomicity vs. Database Transactions

| Property | In-Memory Snapshot Function | Database Transaction |
|---|---|---|
| Scope protected | Input and output values within function call | Persisted data and concurrent transactions |
| Failure before publish | Discard draft; never return new data | Roll back transactional work |
| Concurrent requests | Cannot resolve alone if reading stale version | Provides isolation, locks, constraints, CAS per design |
| Multiple external services | Not guaranteed | A single DB transaction does not span external systems automatically |
| Durability | Lost on process restart | Managed by database durability mechanisms |

**Copy-on-write never replaces foreign keys, transactions, or concurrency control.** Conversely, a database transaction does not make a mutable in-memory object safe for callers holding shared aliases.

## 9. In-Memory Snapshots Can Be Stale or Inconsistent

In live systems, databases change constantly. An in-memory snapshot may be:

- **Consistent snapshot:** data fetched from a guaranteed transactional/versioned snapshot.
- **Versioned projection:** built from events or records with offsets/versions; may lag, yet traceable.
- **Cache:** holds data to cut I/O; needs expiration or invalidation policies.
- **Transient query result:** valid only for one request; never treat permanently as source of truth.

### 9.1. The Hybrid Snapshot Problem

If an adapter executes:

1. Read `orders` table.
2. Another transaction transitions the order to `submitted` and inserts another line.
3. Adapter reads `order_lines` table.

The in-memory result mixes data from **different points in time**. Referential checks prove only that links look structurally plausible, not that the combined state ever existed atomically at one moment.

When point-in-time consistency matters:

- Use **a single SQL query** or a read transaction with appropriate isolation.
- Read by published **version** or checkpoint.
- Re-verify state at **write time**.
- Treat read models as **eventually consistent** and use them only where lag is acceptable.

Never assume all reads inside a transaction automatically see the same snapshot at every isolation level. Check your specific database's semantics.

### 9.2. Caches and Invalidation

If product snapshots are cached, updating names or prices in the database does not automatically update in-memory Maps. Choose a policy:

| Approach | Strength | Risk |
|---|---|---|
| TTL | Easy to implement | Stale data during TTL window |
| Explicit invalidation | Data refreshes quickly | Must emit signals reliably; handle dropped events |
| Versioned cache | Ties entries to versions | Requires version source and sync rules |
| Read-through cache | Adapter loads automatically on miss | Slow cold requests; cache stampede |
| No cache | Simple freshness | Higher I/O and latency |

Never treat cached data as final proof for **inventory, authorization, or money** when business rules require consistency at write time.

### 9.3. Read Models Need Not Match Write Models

A display read model may contain pre-joined customer names, line totals, and product names. The write model needs invariants: which customer owns the order, its status, its version, and whether edits are allowed.

Having two perspectives does not mandate full CQRS architecture. Two DTOs/projections inside the same application may suffice. When read volume scales or requires independent scaling, consider dedicated read models synced via events, while specifying **lag bounds, event ordering, replay, and sync failure handling**.

## 10. N+1 Queries: When Object Graphs Hide Data Boundaries

A common performance bug occurs when loading 100 orders and then, for **each order**, hitting the database again for its lines:

```text
1 query: SELECT 100 orders
100 queries: SELECT lines WHERE order_id = ...
= 101 database round-trips
```

This is the **N+1 query problem**. An ORM with lazy-loading properties like `order.lines` makes hidden queries invisible, fooling business code into thinking it is reading in-memory objects.

Remedies:

- **Batch fetch:** load lines for all needed orders via one or a few `WHERE order_id IN (...)` queries, respecting driver limits and batch sizes.
- **Join/projection:** select needed fields via appropriate SQL.
- **Controlled eager loading:** preload needed relationships without pulling the entire object graph.
- **Query-matched indexes:** e.g., an index on `order_lines.order_id` (already supported by a primary key starting with `order_id` in the example schema), verified against real query plans.
- **Pagination and streaming:** never load all orders and lines if clients need only one page.
- **Reasonable caching:** when data is reusable and update lag is tolerable.

A single JOIN query is not always fastest. Joining across multiple 1:N relationships multiplies returned rows; batch fetching can outperform it depending on sizes and access patterns. Measure **round-trips, bytes transferred, query plans, row counts, latency, and peak memory**.

## 11. Index Complexity and Memory Costs

Assume:

- \(C\) customers.
- \(P\) products.
- \(O\) orders.
- \(L\) order lines.

For the build algorithm in Section 6:

- Building customer, product, and order maps: expected \(O(C+P+O)\) work.
- Grouping lines by order: expected \(O(L)\) work with average hash-map lookups.
- Sorting lines per order: total cost \(O(\sum_i L_i \log L_i)\), at most \(O(L \log L)\) overall.
- Fetching one order and looking up its customer: near \(O(1)\) average key lookup.
- Building detail for an order with \(k\) lines: \(O(k)\) for per-line computations and lookups, assuming average hash-map behavior.

Extra memory comes from **maps, entries, group arrays, and DTO records**. Indexes speed up access but are not free. They can also retain references, keeping objects alive longer than expected.

### 11.1. Never Hold the Whole Database in RAM Just to Build Indexes

If a service handles one order per request, loading millions of orders into Maps every time wastes memory and invites staleness. Instead:

- Repository loads a single **aggregate** or projection by order ID.
- Database filters using its indexes.
- In-memory transformations receive only the data needed for the use case.

Conversely, if an offline job iterates repeatedly over a 100,000-line snapshot, building an in-memory index once beats repeated database queries.

### 11.2. Purposeful Normalization and Denormalization

**Data normalization** cuts duplication and preserves relationships in databases. For instance, current product names live in one place in `products`. However, **price at placement time** must be stored on every line as a historical fact/choice distinct from current price; that is not simple "bad duplication."

**Intentional denormalization** in read models reduces queries and joins, such as storing `customerName` for display. In return, account for:

- Values going stale when source records change.
- Which fields are historical snapshots vs. which must track current sources.
- Who is responsible for refreshing or rebuilding projections.
- Which entity owns invariants and write permissions.

Never blindly follow slogans like "normalize everything" or "embed everything" without separating **identity, history, and read needs**.

## 12. Boundaries Across Bounded Contexts and Services

In multi-domain systems, `ProductId` in Shipping may reference Catalog data rather than being a foreign key in the same database. Data-ownership boundaries become crucial.

For example:

- **Ordering** owns orders and order lines.
- **Catalog** owns products, current names, and sellable status.
- **Inventory** owns stock reservations and deductions.
- **Billing** owns receivables and payment states.

An Ordering read model can consume **product snapshots delivered via APIs/events**, rather than reading Catalog's internal tables directly. That avoids coupling bounded contexts to shared schemas or synchronized deployments.

Questions to settle:

1. **Where is the source of truth?** Who can edit prices and active statuses?
2. **How stale can data be?** Catalog pages may tolerate seconds of lag; payment capture needs stricter policies.
3. **How are IDs verified across services?** Not every link can rely on a single database FK.
4. **On deletion or ID changes, who gets notified?** Use versioned event contracts or API requests.
5. **When a service temporarily fails, how do we cope?** Design timeouts, retries, outboxes, caches, and pending states.

An in-memory `productIds` array does not by itself tell you whether the source data is **fresh, authorized, or still extant in another service**.

## 13. Connecting Data Relationships to Locality, AoS, SoA, ECS, and Batching

Most models above prioritize **business correctness and clarity**. At large workloads, relationship structures also affect memory access and throughput.

### 13.1. AoS and SoA at the Computation Layer

To sum millions of lines, a record-oriented layout (*Array of Structures — AoS*) might look like:

```typescript
type MoneyLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

const lines: ReadonlyArray<MoneyLine> = [
  { productId: "A", quantity: 2, unitPriceVnd: 50_000 },
  { productId: "B", quantity: 3, unitPriceVnd: 5_000 }
];
```

In a numeric pipeline with suitable types, a columnar layout (*Structure of Arrays — SoA*) can look like:

```typescript
type MoneyColumns = Readonly<{
  quantities: Int32Array;
  unitPricesVnd: Float64Array;
}>;

function totalColumns(data: MoneyColumns): number {
  if (data.quantities.length !== data.unitPricesVnd.length) {
    throw new Error("Columns have mismatched lengths");
  }

  let total = 0;
  for (let i = 0; i < data.quantities.length; i++) {
    const lineTotal = data.quantities[i] * data.unitPricesVnd[i];
    if (!Number.isSafeInteger(lineTotal) ||
        !Number.isSafeInteger(total + lineTotal)) {
      throw new Error("Total amount exceeds safe integer range");
    }
    total += lineTotal;
  }
  return total;
}
```

This snippet **illustrates columnar layout**, not a recommended currency format for all systems. `Float64Array` stores IEEE-754 doubles and cannot accurately represent integers beyond `Number.MAX_SAFE_INTEGER`; `Int32Array` is bounded to signed 32-bit integers. Financial apps should pick appropriate integer/decimal representations, track units, and never store money in `Float32Array`.

SoA can help when scanning only `quantity` and `unitPriceVnd`, though the cost of converting from object graphs to columns and back must also be measured. For a single order with a handful of lines, AoS is far simpler.

### 13.2. ECS-Style Relationships

In **Entity–Component–System (ECS)**, entities are typically IDs; components hold data like `Position` and `Velocity`; systems fetch matching entities and update in batches.

Links between entities can use IDs, reference components, or separate graphs. For example, "which player fired this projectile" can use `ownerEntityId`. Yet ECS **does not automatically enforce referential integrity** when entities are deleted or IDs reused; manage lifecycles and consider generational/versioned entity handles.

ECS can improve locality when storage and iteration are designed carefully. However, not every CRUD or transactional relationship problem belongs in ECS.

### 13.3. Batching and SIMD

When processing millions of rows under the same formula:

- **Batching** reduces per-item overhead and I/O round trips.
- **Projections** load only needed columns.
- **SoA/locality** avoids pulling unrelated data into CPU caches.
- **SIMD** can boost throughput for certain independent numeric ops when supported by platform, compiler, or runtime.

Never assume an approach is faster merely from its buzzword. If the bottleneck is a database query or network hop, switching to SoA won't help. If the bottleneck is scattered joins across an object graph, proper indexing matters more than SIMD. Profile and benchmark on representative workloads before changing designs.

## 14. Common Design Mistakes

| Mistake | Why It Causes Trouble | Fix |
|---|---|---|
| Passing raw ORM objects across every layer | Hidden lazy I/O, mutable state, schema coupling | Use repositories/adapters and use-case DTOs/snapshots |
| Storing relationships on both sides without a source of truth | Child and parent lists easily drift | Pick canonical IDs/references; derive indexes |
| Skipping dangling-reference checks | Missing join data silently drops results | DB foreign keys; validation when building snapshots |
| Assuming `ReadonlyMap` is runtime-immutable | Mutable aliases still modify it | Ownership, factories, encapsulation, runtime protection |
| Loading entire tables into RAM for one request | Wastes memory, slow startup, stale data | Query projections, pagination, aggregate loading |
| Joining objects one by one with separate queries | N+1 network/DB round trips | Batch fetch, joins, or controlled preloading |
| Copying an entire graph for one tiny edit | Heavy allocation/GC | Structural sharing, versioned aggregates, safe local drafts |
| Using current catalog prices on old invoices | Corrupts price history | Store snapshot prices on lines and explicit pricing policies |
| Treating FK checks as complete business protection | FKs do not check order status or permissions | Domain invariants + transaction/application checks |
| Treating RAM snapshots as guaranteed write outcomes | Lost updates / concurrent conflicts | CAS/versions, transactions, or proper sync protocols |
| Treating multiple queries as one consistent snapshot | Can mix data from different timestamps | Appropriate isolation, versions, or single SQL query |
| Forcing cross-service links into shared FKs | Breaks ownership and deployment boundaries | Service contracts, events, versioned snapshots |
| Forcing ECS/SIMD onto small CRUD apps | Adds complexity off the real bottleneck | Measure load; tune queries and indexes first |

## 15. Practice Exercises

### Exercise 1 — Classify Relationships

A learning platform has `Student`, `Course`, `Enrollment`, and `Instructor`.

**Task:** identify student–course and instructor–course relationships; state where `enrolledAt` and `progressPercent` belong.

**Hint:** student–course is typically N:M via `Enrollment`. Enrollment timestamp and progress belong to the **enrollment link**, not standalone Student or Course records. Instructor–course depends on business rules: a course may have one or many instructors.

### Exercise 2 — Detect Missing References

Given:

```typescript
const inputRows: RelationalRows = {
  customers: [{ id: "C-1", name: "Lan" }],
  products: [],
  orders: [{
    id: "O-1", customerId: "C-404",
    status: "draft", version: 0
  }],
  orderLines: []
};
```

**Question:** what error must `buildMemoryView` return? If adding a line referencing product `P-404`, at which boundaries must checks occur?

**Hint:** `MISSING_REFERENCE` from `orders.customerId`. `orderLines.productId` must also check existence; databases enforce via foreign keys, while RAM checks during model construction and state transitions.

### Exercise 3 — Historical Price vs. Current Name

The catalog prices `P-BOOK` at 52,000 VND; an old order line records 50,000 VND with quantity 2.

**Task:** calculate the line subtotal and explain why the current price is not used. To display the product name as of placement time, how must the model change?

**Hint:** \(2\times 50,000=100,000\) VND. Snapshot price belongs to the order line; historical name requires its own snapshot field or a reproducible versioned history source.

### Exercise 4 — Solving N+1

A screen renders 200 orders. The app runs one query for the order list and one query for lines **per order**.

**Task:** compute total round trips, list three ways to reduce them, and note the risk of JOINs across multiple 1:N relationships.

**Hint:** 201 round trips. Use batch fetching, joins/projections, or controlled preloading. Joining multiple child relations multiplies rows; inspect query plans and returned volumes.

### Exercise 5 — Write Boundaries and Versioning

Two requests read order version 9; each adds a different line and produces version 10.

**Task:** if both overwrite without checking version, what happens? What is the right protection?

**Hint:** an update can be lost. Use conditional updates `version = 9` inside a transaction alongside line inserts; failed requests reload and re-evaluate intent. Retries require idempotency if requests can resend.

### Exercise 6 — Building Indexes

A job reads 500,000 `OrderLine`s and needs to look up lines by `orderId` thousands of times.

**Task:** compare scanning `allLines.filter` each time against pre-building `Map<orderId, lines[]>`. Analyze build time, lookup time, and memory.

**Hint:** filtering each time scans \(O(L)\); building the index takes roughly \(O(L)\) followed by near-\(O(1)\) average key lookups plus returned lines. The index increases memory and must update or rebuild when source data changes.

### Exercise 7 — Snapshot Synchronization

An adapter sequentially queries orders, customers, and order lines in three separate queries while data can mutate in between.

**Task:** describe how a hybrid snapshot occurs, how to mitigate the risk, and when eventual consistency is acceptable.

**Hint:** use a read transaction with appropriate isolation, a single projection query, or versioned/checkpointed reads when point-in-time consistency is needed. Overview dashboards can tolerate lag; write decisions must recheck state at commit time.

### Exercise 8 — Choosing AoS, SoA, or Database

You have two use cases:

- An API fetching details for one 5-line order.
- A job computing quantity stats across 20 million order lines.

**Task:** for each use case, which queries, in-memory layout, and optimization techniques would you pick first? What metrics should be measured?

**Hint:** small APIs prioritize proper queries/projections, domain rules, and I/O latency. Large jobs consider streaming, projections, batching, indexes, and columnar layouts once profiling confirms CPU/memory bottlenecks; measure bytes read, throughput, peak RAM, allocations, and correctness.

## 16. Workflow for Selecting a Relationship Model

When designing a new data relationship, review:

1. **Domain meaning:** what are the link's cardinality, ownership, and invariants?
2. **Identity and lifecycle:** are IDs stable; how do deletes/status changes propagate?
3. **Source of truth:** which table/service owns writes to source data?
4. **Memory contract:** use IDs, embedded objects, indexes, or projections; who owns mutability?
5. **Integrity:** where are foreign keys, uniqueness, validation, and business rules enforced?
6. **Snapshots:** do reads require the same version and point in time?
7. **Write control:** what transactions, versions, CAS, locks, and idempotency are needed?
8. **Access patterns:** do use cases fetch one aggregate, paginated lists, or scan millions of rows?
9. **Performance:** measure N+1, query count, result size, RAM, caches, locality, and CPU before optimizing.
10. **Scalability:** will caches/read models, schema evolution, or bounded-context boundaries change?

## 17. Summary

A **data relationship** can be represented by foreign keys in a database, IDs and indexes in RAM, or aggregated DTOs tailored to a single use case. Each serves a distinct responsibility:

- **Databases** manage persistence, relational constraints, and transactions within the engine's capabilities.
- **Domain models** define what links mean, valid lifecycles, and protected rules.
- **In-memory read models** organize data so processing stays clear, contracted, and suited to needed queries.
- **Data-oriented transformations** operate on explicitly supplied snapshots and relationships to join, filter, compute, or produce new state, without hiding I/O inside object methods.

The crux is **never confusing "data residing in RAM" with "data being the source of truth."** A `Map` does not replace foreign keys; an immutable snapshot does not replace transactions; an ORM object graph does not automatically solve N+1 queries or consistency. Once these boundaries are clear, you can combine readable designs with indexes, batching, projections, locality, SoA, ECS, or SIMD wherever measurements prove real value.
