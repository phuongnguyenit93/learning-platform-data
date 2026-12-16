# Normalized Storage Representations and Read Views

## Lesson Objectives

A sales system needs to store customers, orders, line items, and payment amounts. To write data accurately, we usually separate entities and relationships into tables with clear responsibilities: customer details live in the customers table, an order has multiple line items, and each line stores the price and quantity at transaction time. However, an order-list UI wants to display **customer name, total amount, line count, and status** directly on each card without recomputing complex joins and aggregations across thousands of reads.

These two needs do not have to share the exact same physical representation:

- A **normalized storage model** emphasizes the source of truth, relationships, and correct write constraints.
- A **read view** (*read model / read projection*) arranges data for specific queries and may hold precomputed sums or intentional copies.
- An **explicit, verifiable transformation** connects the two models.

Within the **Storage and Queries** chapter of **Data Oriented Programming (DOP)**, this design illustrates **data with explicit contracts**, **transformation functions separated from storage models**, and **mutable state managed by ownership**. It also connects to batch processing, memory locality, columnar layouts, ECS, and SIMD: a structure optimal for one read/write operation is not necessarily optimal for every other.

After this lesson, you will be able to:

1. Explain what **normalization** protects and why read models may be **intentionally denormalized**.
2. Distinguish the **source of truth**, relational tables, `JOIN` operations, regular views, materialized views, and separately maintained projection tables.
3. Design an order model with **accurate historical prices**, primary/foreign keys, constraints, and aggregate queries.
4. Build a **demand-driven read model** without arbitrarily duplicating every field.
5. Explain **in-transaction** vs. **asynchronous outbox** projection updates, including read lag and duplicate delivery.
6. Protect projections using **aggregate versions**, idempotency keys, conditional updates, tombstones, and rebuild mechanisms.
7. Write pure TypeScript to project order records into summaries, combine with customer views, and keep monetary amounts exact.
8. Weigh indexes, pagination, fan-out when sources change, extra storage, latency, and cross-source consistency.
9. Know when querying normalized data directly beats creating projections, and how to measure and test that decision.

> **Note:** SQL examples use PostgreSQL syntax for illustration. Features like `NUMERIC`, `TIMESTAMPTZ`, `ON CONFLICT`, or materialized view behavior may differ in other DBMSs. TypeScript examples use `bigint` for integer VND amounts to avoid integer precision loss, without implying every financial system needs only integer addition for its business rules.

## 1. Framing the Problem Around Two Access Patterns

Suppose the system handles these operations:

- **Writes:** create customers, create orders, add lines, confirm orders, change statuses.
- **Detail reads:** view individual line items, unit prices at order time, SKUs, and related metadata.
- **List reads:** fetch the 50 newest confirmed orders, showing customer name, total amount, line count, and status for each.
- **Analytics:** compute daily revenue, order counts by status, average values, and customer cohort checks.

Each access pattern has different **data shapes and consistency levels**.

| Access | Key fields needed | Priority |
| --- | --- | --- |
| Confirm an order | `orderId`, `status`, `version`, lines | Correct writes, state validation |
| View one order | Lines, historical prices, customer name | Accuracy, traceability |
| List page | ID, customer name, status, total, timestamp | Fast queries, stable pagination |
| Dashboard | Date, totals, status | Large-scale aggregation, possibly batch/columnar |
| Rename a customer | Single customer record | Avoid erroneous writes or unnecessary mass duplication |

If you optimize the **source model** for the list page by storing everything inside each order, you must handle repeating customer names across thousands of orders. If you serve **every query** via dynamic JOINs, large aggregations can create heavy load. Good design picks **one sound storage contract**, then builds **only needed read views with explicit costs**.

## 2. Normalization: Which Data Is an Independent Fact?

A simple relational model:

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_LINES : contains
    PRODUCTS ||--o{ ORDER_LINES : referenced_by
    CUSTOMERS {
        bigint id PK
        text display_name
        bigint version
    }
    PRODUCTS {
        bigint id PK
        text sku
        text title
        bigint current_list_price_vnd
    }
    ORDERS {
        bigint id PK
        bigint customer_id FK
        text status
        bigint version
        timestamptz created_at
    }
    ORDER_LINES {
        bigint order_id FK
        int line_no PK
        bigint product_id FK
        int quantity
        bigint unit_price_vnd
    }
~~~

A **customer** is an independent entity; customer name is not an attribute determined by order ID in the sense of needing a fresh independent value per order. An **order** holds status and customer relationship. An **order line** holds quantity and **the price locked in when the order was placed**.

### Distinguishing Repeated Values from Historical Facts

Suppose product P-01 is currently listed at **150,000 VND**, yet an older order locked in **120,000 VND** per unit. Storing `unit_price_vnd = 120000` on `order_lines` is not necessarily "bad denormalization"; it is the **historical fact of that transaction**.

If you stored only `product_id` and looked up `products.current_list_price_vnd` every time you summed an old order, changing a product's list price would alter totals of confirmed orders—violating the historical contract.

Therefore:

- `products.current_list_price_vnd`: current catalog list price of the product.
- `order_lines.unit_price_vnd`: price of **that specific line in that specific order**.
- `order_summary.total_vnd`: value **derived** from order lines under the summation definition.

These three concepts differ. Normalization does not forbid storing any values that look alike; it means **distinguishing sources of truth from data dependencies**.

### Thinking in Dependencies Rather Than Counting Tables

Simple functional dependencies:

~~~text
customer_id -> customer.display_name, customer.version
order_id -> customer_id, status, order.version, created_at
(order_id, line_no) -> product_id, quantity, unit_price_vnd
product_id -> sku, title, current_list_price_vnd
~~~

A single wide table containing every field repeats `display_name` on every order line. That creates *update anomalies*: renaming a customer requires updating many rows, and missing one row leaves conflicting names for the same customer. Normalization curbs these anomalies by storing each fact at its **rightful owner**.

Relational normalization (e.g., 1NF/2NF/3NF) has formal rules; **do not assume splitting into more tables automatically gives 3NF**, or that storing derived values is always forbidden. Inspect keys, functional dependencies, domain constraints, and version management.

## 3. Normalized Storage Schema: SQL and Invariants

PostgreSQL DDL example:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0)
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    current_list_price_vnd BIGINT NOT NULL
        CHECK (current_list_price_vnd >= 0)
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status TEXT NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

**What the DB enforces:**

- `PRIMARY KEY` guarantees an ID or `(order_id, line_no)` pair never duplicates.
- `FOREIGN KEY` prevents order lines from referencing nonexistent orders/products per foreign-key rules.
- `CHECK` constrains value ranges and valid statuses.
- `NOT NULL` distinguishes required fields from SQL NULL.

**What the DB does not automatically enforce in this example:**

- Under what policy can `status` transition from `draft → confirmed`?
- Can lines of a `confirmed` order still be edited after confirmation?
- Is the order total strictly sum of price × quantity, or are taxes/fees/discounts involved?
- Is `orders.version` guaranteed to increment whenever an order line changes?
- Can one customer view another customer's orders? Authorization/tenant checks are still needed.
- Are historical prices and foreign currencies stored with full units and conversion rules?

These rules must be enforced via **transaction/service policies, triggers, or additional constraints**, not assumed from the DDL alone.

### Sample Data

| Table | Row | Values |
| --- | --- | --- |
| `customers` | 101 | Name "Lan", version 4 |
| `customers` | 102 | Name "Minh", version 2 |
| `products` | 201 | P-01, current list price 150,000 VND |
| `products` | 202 | P-02, list price 80,000 VND |
| `orders` | 9001 | Customer 101, confirmed, version 3 |
| `orders` | 9002 | Customer 102, confirmed, version 7 |
| `order_lines` | (9001, 1) | Product 201, quantity 2, **historical price 120,000** |
| `order_lines` | (9001, 2) | Product 202, quantity 1, historical price 80,000 |
| `order_lines` | (9002, 1) | Product 201, quantity 3, **historical price 50,000** |

Under the example rule:

\[
\text{totalVnd}(o)
=
\sum_{\ell\in\text{lines}(o)}
\ell.\text{quantity}\times\ell.\text{unitPriceVnd}.
\]

Results:

\[
\text{order 9001} = 2\times120{,}000+80{,}000=320{,}000.
\]

\[
\text{order 9002} = 3\times50{,}000=150{,}000.
\]

The sum across both confirmed orders is **470,000 VND**, excluding taxes, discounts, shipping, or refunds. Never compute with current list prices in place of each line's `unit_price_vnd`.

## 4. Querying Source Data Directly with JOIN and Aggregation

One way to serve the list query computes results directly:

~~~sql
SELECT
    o.id AS order_id,
    o.customer_id,
    c.display_name AS customer_name,
    o.status,
    o.created_at,
    COUNT(ol.line_no) AS line_count,
    COALESCE(
        SUM(
            ol.quantity::NUMERIC * ol.unit_price_vnd::NUMERIC
        ),
        0
    ) AS total_vnd
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
LEFT JOIN order_lines AS ol ON ol.order_id = o.id
WHERE o.status = 'confirmed'
GROUP BY
    o.id, o.customer_id, c.display_name,
    o.status, o.created_at
ORDER BY o.created_at DESC, o.id DESC
LIMIT 50;
~~~

Points to note:

- `JOIN customers` fetches the current customer name from the source record.
- `LEFT JOIN order_lines` lets orders with zero lines still appear if the domain allows them.
- `COUNT(ol.line_no)` counts actual **lines**, avoiding counting a NULL-padded `LEFT JOIN` placeholder as a real line.
- `SUM(quantity::NUMERIC * unit_price_vnd::NUMERIC)` uses `NUMERIC` to avoid relying on `BIGINT` multiplication/sums that might overflow at huge totals. When returning to the application, still choose domain bounds and numeric representation carefully.
- `COALESCE(..., 0)` is a **valid default for the sum of an empty line set in this definition**; it does not mean every business `NULL` should become zero.
- `ORDER BY created_at DESC, id DESC` adds a tie-break key so orders sharing the same timestamp have a stable pagination order.

**Advantages:** reads straight from the source of truth, minimizing drift risk from stale caches/projections.

**Potential limitations:** the query must JOIN, group, and SUM many lines; as traffic grows or filters, sorts, and aggregates multiply, the DB spends CPU, I/O, memory, and may need indexes. Not every query on normalized data is slow—cost depends on statistics, indexes, scale, the query planner, and system load.

### Consistency Depends on Transactions

A single query runs under the DB's isolation level and snapshot semantics. If a screen fires **three separate queries** at three different times, they can observe three different versions. When reporting must reflect **one consistent point in time**, choose an appropriate isolation level/snapshot or transaction rather than assuming all read calls are consistent across time.

## 5. Read Model: Another View Derived from the Same Truth

An order list page typically needs only:

~~~ts
type OrderCard = Readonly<{
  orderId: string;
  customerName: string;
  status: "draft" | "confirmed" | "cancelled";
  createdAtMs: number;
  lineCount: number;
  totalVnd: string; // Decimal integer string in JSON API.
}>;
~~~

This is a **read contract**, not necessarily the primary storage structure for orders. `totalVnd` can be precomputed for fast list reads. `customerName` can be joined at read time from a customer projection or copied onto each card, depending on goals.

One architecture:

~~~mermaid
flowchart LR
    A["Normalized write store"] --> B["Order summary projection"]
    A --> C["Customer card projection"]
    B --> D["Read-side JOIN / API"]
    C --> D
    D --> E["OrderCard DTO"]
    A --> F["Order details / audit"]
~~~

In this example, we choose **two separate projections**:

- `order_summary`: one row per order, storing status, customer ID, date, total amount, line count, and `order_version`.
- `customer_card`: one row per customer, storing display name and `customer_version`.

When a customer renames themselves, only `customer_card` updates rather than rewriting thousands of copied names across orders. In exchange, the list query still performs a small JOIN between the two projections. **Optimizing for reads does not mean eliminating every JOIN.**

### Views, Materialized Views, and Projection Tables Differ

| Mechanism | How data is produced | Freshness and cost |
| --- | --- | --- |
| **Regular SQL view** | Stores a logical query; DB computes from source tables on read | Reflects query snapshot; still pays JOIN/aggregate cost |
| **Materialized view** | Stores precomputed query results | Fast for certain queries; needs refreshes, can go stale |
| **Read projection table** | Application or job maintains a separate table | Can update incrementally; must manage sync, versions, rebuilds |
| **Cache** | Stores results for reuse, usually with TTL/invalidation | Can be very fast yet needs stale and miss policies |
| **Search index / analytics store** | Transforms data for filters, full-text, aggregation | Data shipping cost and index lag, often eventual |

Each mechanism has different semantics. For example, a PostgreSQL materialized view does not refresh automatically on every write to source tables; a refresh policy is needed. Likewise, a consumer-maintained projection table will not stay accurate if consumers drop or double-process events.

## 6. Designing Read Projections Without Over-Duplication

Illustrative PostgreSQL design:

~~~sql
CREATE TABLE order_summary (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_version BIGINT NOT NULL CHECK (order_version > 0),
    status TEXT NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL,
    line_count INTEGER NOT NULL CHECK (line_count >= 0),
    total_vnd NUMERIC(24, 0) NOT NULL CHECK (total_vnd >= 0),
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE customer_card (
    customer_id BIGINT PRIMARY KEY,
    customer_version BIGINT NOT NULL CHECK (customer_version > 0),
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX order_summary_status_created_idx
    ON order_summary (status, created_at DESC, order_id DESC);
~~~

**Important:** this is a **derived schema**, not a replacement for the constraints on `orders`/`order_lines`/`customers`. A read-side DB might not even define foreign keys to the write store if the two databases reside in different processes or systems. Projection accuracy must be guaranteed by update pipelines, checks, and reconciliation.

### List-Serving Query

~~~sql
SELECT
    s.order_id,
    s.status,
    s.created_at,
    s.line_count,
    s.total_vnd,
    c.display_name AS customer_name
FROM order_summary AS s
JOIN customer_card AS c
    ON c.customer_id = s.customer_id
WHERE s.status = 'confirmed'
ORDER BY s.created_at DESC, s.order_id DESC
LIMIT 50;
~~~

Compared to the source query in Section 4, this read path **does not SUM order lines** on every request. It reads only order summaries and customer cards. Still, you pay the cost of building/updating projections and need a policy if `customer_card` is missing or behind in version.

### When Should `customer_name` Be Stored Directly in `order_summary`?

It can make sense if a read API handles massive traffic and the JOIN between the two projections is measured as a bottleneck. Yet when a customer renames themselves:

- If there are 10,000 orders, 10,000 copies of the name may need updating.
- You must manage update fan-out, retries, progress tracking, and mixed "some orders new name, some old name" states.
- If the old name is intentionally kept as a **snapshot at order placement time**, that is a distinct business field and should be named explicitly, e.g., `customer_name_at_order_time`.

**Never conflate "current customer name" with "customer name at transaction time."** Historical rules decide which facts are sources of truth and must survive renames.

## 7. Defining Versions and Change Scopes

A projection needs to know **which source version it reflects**.

In the example:

- `orders.version` increments whenever **status or any order line affecting the summary** changes. This is a **business contract that write transactions must enforce**; the DDL in Section 3 does not do it automatically.
- `customers.version` increments when customer attributes copied into `customer_card` change.
- `order_summary.order_version` records the projected **order aggregate** version.
- `customer_card.customer_version` records the projected customer version.

With this split, **the two sources have independent versions**. Never use one shared version number to compare customer name updates against order total updates.

~~~text
Order 9001:
  orders.version = 8
  order_summary.order_version = 7
  → Summary lags one order change behind.

Customer 101:
  customers.version = 5
  customer_card.customer_version = 5
  → Customer card has caught up with customer source.
~~~

A page could read the **new customer name** alongside an **older order total** while the order projection lags. If the endpoint accepts eventual consistency, document that explicitly. If business rules require one consistent snapshot across both aggregates, read via a fitting mechanism: source transactions/snapshots, controlled watermarks, or custom version/commit tokens.

### Why `eventId` Does Not Replace Version Numbers

`eventId` identifies **redelivery of the exact same event**. `aggregateVersion` expresses **source state ordering**. They solve two different problems:

- Deduplicate events: was event E-1 already processed?
- Prevent stale overwrites: can order snapshot v7 overwrite v8?

An event with a brand-new ID carrying an older snapshot can still regress data if version checks are omitted. Conversely, two different event IDs claiming the same version may indicate a bug; define aggregate ownership and source rules clearly.

## 8. Two Approaches to Updating Read Views

### 8.1. Synchronous Within the Same Transaction

If the projection lives in the same DB and strong read-after-write guarantees are needed, one transaction can update both source and projection before committing.

~~~text
BEGIN TRANSACTION
  - Verify order version and status.
  - Modify lines/status.
  - Increment orders.version.
  - Recompute total/lineCount within transaction snapshot.
  - Update order_summary in the same transaction.
COMMIT
~~~

**Advantages:** a single commit can keep source and projection at the same version when proper isolation/locking and constraints are used. **Trade-off:** write transactions do extra work, may hold locks longer, increase contention, and make moving the read model to a separate database harder.

Do not assume "updating inside a transaction" is automatically safe if two concurrent transactions edit different lines while computing summaries from incompatible snapshots. Aggregate locking, proper isolation, or version-conditional writes are still needed to serialize summary updates.

### 8.2. Asynchronous: Update Source First, Projection Follows

A write/read split architecture:

~~~mermaid
flowchart TD
    C["Confirm order command"] --> T["Write store transaction"]
    T --> W["Write orders / order_lines"]
    T --> O["Write outbox event in same transaction"]
    O --> P["Outbox publisher"]
    P --> Q["Broker / queue"]
    Q --> R["Projection worker"]
    R --> S["order_summary"]
    Q --> K["Retry / quarantine"]
    S --> A["Read API"]
~~~

**Outbox pattern:** inside the same source write transaction, insert an **outbox record** describing the committed change. A relay publishes those records to a broker. This closes the "DB committed, process crashed before sending message" gap, yet **does not automatically give exactly-once delivery**. A publisher can emit a record twice if it crashes after publishing yet before marking it sent.

Projection consumers must be **idempotent**: processing order v8 snapshot twice must leave the read model reflecting v8 only once in effect.

**Trade-off:** write commands can finish faster by not computing read models inline, yet readers can see **lagging** projections. Monitor lag, retries, dead-letter/quarantine queues, and maintain rebuild paths for drift.

## 9. Protecting Read Projections with Versioned UPSERTs

Suppose the consumer receives a **full snapshot** of order summary v8 (not a delta "+10,000 VND"). It can write conditionally, accepting only newer versions:

~~~sql
INSERT INTO order_summary (
    order_id,
    customer_id,
    order_version,
    status,
    created_at,
    line_count,
    total_vnd,
    updated_at
)
VALUES (
    :order_id,
    :customer_id,
    :order_version,
    :status,
    :created_at,
    :line_count,
    :total_vnd,
    CURRENT_TIMESTAMP
)
ON CONFLICT (order_id) DO UPDATE SET
    customer_id   = EXCLUDED.customer_id,
    order_version = EXCLUDED.order_version,
    status        = EXCLUDED.status,
    created_at    = EXCLUDED.created_at,
    line_count    = EXCLUDED.line_count,
    total_vnd     = EXCLUDED.total_vnd,
    updated_at    = EXCLUDED.updated_at
WHERE order_summary.order_version < EXCLUDED.order_version;
~~~

If `order_summary` is already at v9, a late v8 event **cannot roll the summary backward**. If v8 is redelivered after v8 was stored, `<` skips rewriting. Notice this statement does not automatically detect same-version events with differing contents; add a payload hash/signature or source/consumer conflict check when integrity checks require it.

**Key prerequisite:** every event must carry a **complete, valid snapshot** for `order_summary` at that version, or the consumer must **re-read the whole aggregate in a consistent snapshot**. If messages only say "added a 20,000 line" and the consumer sees v10 before v9, arbitrary ordering cannot yield correct totals without dedicated delta/version-gap logic.

### Re-Querying the Source to Build a Full Snapshot

A safe worker pattern:

1. Receive event `OrderChanged(orderId, version)`.
2. Read `orders` and `order_lines` inside a consistent transaction/snapshot.
3. Compute the full `OrderSummary` for the **version actually read**, never mislabeling it with the event's version if the source moved ahead.
4. `UPSERT` the summary conditioned on accepting only newer versions.
5. ACK the event per policy once the update/checkpoint commits.

If the source reached v11 by the time the worker handles event v9, the worker computes and stores snapshot v11; later v10/v11 events will not regress the projection. Ensure the read transaction observes rows from a single version—never mixing v11 status with v9 lines.

### Customer Projection Has Its Own Version

~~~sql
INSERT INTO customer_card (
    customer_id, customer_version, display_name, updated_at
)
VALUES (
    :customer_id, :customer_version, :display_name,
    CURRENT_TIMESTAMP
)
ON CONFLICT (customer_id) DO UPDATE SET
    customer_version = EXCLUDED.customer_version,
    display_name     = EXCLUDED.display_name,
    updated_at       = EXCLUDED.updated_at
WHERE customer_card.customer_version < EXCLUDED.customer_version;
~~~

When a customer renames themselves, only `customer_card` updates. `order_summary` rows keep pointing to the same `customer_id`. This **avoids fan-out**, though it is not a free cross-customer/order consistency guarantee.

## 10. TypeScript Example: Pure Data Transformation Core

Separating the **storage model** from **read projections** lets us test aggregation without a database. Here all monetary values are **non-negative integer VND**; we use `bigint` so `number` never loses precision.

### Source Data Types

~~~ts
type OrderStatus = "draft" | "confirmed" | "cancelled";

type OrderRow = Readonly<{
  orderId: string;
  customerId: string;
  status: OrderStatus;
  version: number;
  createdAtMs: number;
}>;

type OrderLineRow = Readonly<{
  orderId: string;
  lineNo: number;
  productId: string;
  quantity: number;
  unitPriceVnd: bigint;
}>;

type CustomerCard = Readonly<{
  customerId: string;
  customerVersion: number;
  displayName: string;
}>;

type OrderSummary = Readonly<{
  orderId: string;
  customerId: string;
  orderVersion: number;
  status: OrderStatus;
  createdAtMs: number;
  lineCount: number;
  totalVnd: bigint;
}>;

type OrderCardDto = Readonly<{
  orderId: string;
  customerName: string;
  status: OrderStatus;
  createdAtMs: number;
  lineCount: number;
  totalVnd: string;
}>;

function requirePositiveId(id: string, field: string): void {
  if (typeof id !== "string" || id.length === 0 ||
      id.trim().length === 0) {
    throw new Error(field + " is invalid");
  }
}

function requirePositiveSafeInt(value: number, field: string): void {
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new Error(field + " must be a positive safe integer");
  }
}
~~~

These input validators are a small guard layer; real products also enforce string length bounds, tenant/authorization checks, currency units, state transitions, and snapshot freshness. `bigint` alone does not enforce tax, fee, or refund rules.

### Building a Summary from One Order and Its Lines

~~~ts
function buildOrderSummary(
  order: OrderRow,
  lines: readonly OrderLineRow[]
): OrderSummary {
  requirePositiveId(order.orderId, "orderId");
  requirePositiveId(order.customerId, "customerId");
  requirePositiveSafeInt(order.version, "orderVersion");

  if (!Number.isSafeInteger(order.createdAtMs) ||
      order.createdAtMs < 0) {
    throw new Error("Invalid createdAtMs");
  }
  if (
    order.status !== "draft" &&
    order.status !== "confirmed" &&
    order.status !== "cancelled"
  ) {
    throw new Error("Invalid order status");
  }

  const lineNos = new Set<number>();
  let totalVnd = 0n;

  for (const line of lines) {
    if (line.orderId !== order.orderId) {
      throw new Error("Line does not belong to target order");
    }
    requirePositiveSafeInt(line.lineNo, "lineNo");
    requirePositiveSafeInt(line.quantity, "quantity");
    requirePositiveId(line.productId, "productId");

    if (line.unitPriceVnd < 0n) {
      throw new Error("Unit price must not be negative");
    }
    if (lineNos.has(line.lineNo)) {
      throw new Error("Duplicate lineNo in order");
    }

    lineNos.add(line.lineNo);
    totalVnd += BigInt(line.quantity) * line.unitPriceVnd;
  }

  return Object.freeze({
    orderId: order.orderId,
    customerId: order.customerId,
    orderVersion: order.version,
    status: order.status,
    createdAtMs: order.createdAtMs,
    lineCount: lines.length,
    totalVnd,
  });
}
~~~

`buildOrderSummary`:

- Reads inputs **without mutating** the order or lines.
- Rejects lines belonging to another order, duplicate line numbers, invalid quantities, and negative prices.
- Sums using each line's historical unit price.
- Returns a summary holding only fields needed by the read model.
- Knows nothing about SQL, event buses, caches, or APIs.

**This is summation per the illustrative definition.** If confirmed orders require at least one line, or taxes/discounts apply at confirmation, add those rules to the business contract rather than silently altering the formula.

### Verifying Against Sample Data

~~~ts
const firstOrder: OrderRow = {
  orderId: "9001",
  customerId: "101",
  status: "confirmed",
  version: 3,
  createdAtMs: 1_780_000_000_000,
};

const firstLines: readonly OrderLineRow[] = [
  {
    orderId: "9001", lineNo: 1, productId: "201",
    quantity: 2, unitPriceVnd: 120_000n,
  },
  {
    orderId: "9001", lineNo: 2, productId: "202",
    quantity: 1, unitPriceVnd: 80_000n,
  },
];

const secondOrder: OrderRow = {
  orderId: "9002",
  customerId: "102",
  status: "confirmed",
  version: 7,
  createdAtMs: 1_780_000_000_001,
};

const secondLines: readonly OrderLineRow[] = [
  {
    orderId: "9002", lineNo: 1, productId: "201",
    quantity: 3, unitPriceVnd: 50_000n,
  },
];

const s1 = buildOrderSummary(firstOrder, firstLines);
const s2 = buildOrderSummary(secondOrder, secondLines);

console.log(s1.totalVnd.toString()); // "320000"
console.log(s2.totalVnd.toString()); // "150000"
console.log((s1.totalVnd + s2.totalVnd).toString()); // "470000"
~~~

Notice the same `productId` appears across multiple lines with different historical unit prices. Replacing `unitPriceVnd` with the current price from `products` breaks correctness.

## 11. Joining Read Projections into DTOs Without Pulling Full Object Graphs

A read view can join `OrderSummary` with `CustomerCard` by key. This logic can also be written as a pure testable function.

~~~ts
function makeOrderCard(
  order: OrderSummary,
  customer: CustomerCard
): OrderCardDto {
  if (order.customerId !== customer.customerId) {
    throw new Error("Order and customer keys do not match");
  }
  requirePositiveSafeInt(customer.customerVersion, "customerVersion");

  if (customer.displayName.trim().length === 0) {
    throw new Error("Invalid customer name");
  }

  return Object.freeze({
    orderId: order.orderId,
    customerName: customer.displayName,
    status: order.status,
    createdAtMs: order.createdAtMs,
    lineCount: order.lineCount,
    totalVnd: order.totalVnd.toString(),
  });
}

const customer101: CustomerCard = {
  customerId: "101",
  customerVersion: 4,
  displayName: "Lan",
};

const card = makeOrderCard(s1, customer101);
console.log(card);
// {
//   orderId: "9001",
//   customerName: "Lan",
//   status: "confirmed",
//   createdAtMs: 1780000000000,
//   lineCount: 2,
//   totalVnd: "320000"
// }
~~~

The DTO converts `bigint` to a **decimal string** because `JSON.stringify` does not serialize `bigint` by default. Consumers must know `totalVnd` is an **integer VND string**, not a formatted display string with thousands separators.

If customer 101's `customer_card` has not been projected yet, do not fill in an empty name and treat the result as complete. By contract, the API can:

- Fall back to reading the customer source if explicitly permitted;
- Return an error/partial response stating the missing data status;
- Wait for the projection to reach a version milestone up to a timeout;
- Or serve a valid cached snapshot with freshness metadata.

**Never blindly write `customerName ?? "Unknown"`** if the missing customer is due to pipeline lag/failure rather than a valid empty field.

## 12. Versions, Out-of-Order Events, and Idempotent Reducers

A read-model consumer must never assume the broker always delivers events **exactly once and strictly in order**. We can model an idempotent layer receiving **full summaries** by version.

~~~ts
type ApplyStatus =
  | "applied"
  | "duplicate"
  | "stale";

class InMemoryOrderReadStore {
  private readonly summaries = new Map<string, OrderSummary>();

  apply(next: OrderSummary): ApplyStatus {
    requirePositiveId(next.orderId, "orderId");
    requirePositiveSafeInt(next.orderVersion, "orderVersion");

    const current = this.summaries.get(next.orderId);

    if (current !== undefined) {
      if (current.orderVersion > next.orderVersion) {
        return "stale";
      }
      if (current.orderVersion === next.orderVersion) {
        // Same version with different payload must raise a conflict,
        // never silently ignore and mask data corruption.
        if (
          current.customerId !== next.customerId ||
          current.status !== next.status ||
          current.createdAtMs !== next.createdAtMs ||
          current.lineCount !== next.lineCount ||
          current.totalVnd !== next.totalVnd
        ) {
          throw new Error("VERSION_PAYLOAD_CONFLICT");
        }
        return "duplicate";
      }
    }

    this.summaries.set(next.orderId, next);
    return "applied";
  }

  get(orderId: string): OrderSummary | undefined {
    return this.summaries.get(orderId);
  }
}

const readStore = new InMemoryOrderReadStore();

console.log(readStore.apply(s1)); // "applied"
console.log(readStore.apply(s1)); // "duplicate"

const older = Object.freeze({ ...s1, orderVersion: 2 });
console.log(readStore.apply(older)); // "stale"

const newer = Object.freeze({
  ...s1,
  orderVersion: 4,
  totalVnd: 340_000n,
});
console.log(readStore.apply(newer)); // "applied"
console.log(readStore.get("9001")?.totalVnd.toString()); // "340000"
~~~

This example illustrates **version semantics**, not proof that version 4 has valid business contents. Production consumers must receive data from trusted sources, validate schemas, and scope `(aggregateId, aggregateVersion)`. The `Map` in the example lives only in one process and is lost on restart. A DB projection needs atomic conditional writes such as the `UPSERT` in Section 9.

### Why Are Deltas Easier to Break Than Full Snapshots?

If an event says "add 20,000 VND":

- Duplicate delivery adds twice without deduplication.
- Missing one event leaves totals short.
- Out-of-order delivery corrupts non-commutative operations or state-dependent events.

A **full snapshot** at the new version lets consumers **replace** with complete state, easily resisting stale events. In return, payloads are larger and building snapshots can cost more. If deltas are required to save bandwidth, maintain log offsets/version gaps, per-event idempotency, and replay/rebuild mechanisms.

### Deletion / Tombstone Rules

If an order is hard-deleted from the read model at version 10 and an older v9 event arrives late, a plain `INSERT` unaware of the deleted version can **resurrect the order**. Systems with physical deletes must retain **tombstones** or deletion versions:

~~~text
order_id = 9001
last_seen_version = 10
deleted = true

If snapshot v9 arrives → ignore.
If duplicate delete v10 arrives → no-op.
If valid v11 operation occurs → recreate per new policy.
~~~

Never purge tombstones too early while queues can still deliver old events. Retention of tombstones must align with replay windows and identity rules; for legally mandated erasure, separate minimal retained metadata from personal data that must be purged.

## 13. Consistency: What Do Readers See Before Projections Catch Up?

Read models typically have **update lag**. During that window, results may reflect a valid **but not yet latest** version.

### Three Read Contract Choices

| Contract | Common implementation | Cost/limitation |
| --- | --- | --- |
| **Strong/current read** | Read source in appropriate transaction/snapshot, or update projection synchronously | Extra load on write/read stores; requires suitable infrastructure/transactions |
| **Eventual read** | Return latest committed projection data | Can be stale; monitor lag and state expectations clearly |
| **Read-your-writes** | Return snapshot from write path after command, or wait for projection version token | Needs correlation/version tokens, timeouts, and fallbacks |

An API can return metadata:

~~~json
{
  "orderId": "9001",
  "orderVersion": 4,
  "totalVnd": "340000",
  "projectionUpdatedAt": "2026-12-13T04:00:00Z"
}
~~~

`projectionUpdatedAt` tells only **when the projection was updated**; it does not prove it caught up with all source changes. To measure lag accurately, track source `aggregateVersion`, sequence/commit offsets, or watermarks, and define what counts as "fresh."

### Avoid Expecting "A JOIN of Two Projections Is One Source Snapshot"

`order_summary` and `customer_card` may be updated by two independent event streams. A JOIN might combine order v8 with customer v5 while the source is already at order v9 and customer v6. That is a **composite view** with per-component versions, not automatically a single point-in-time snapshot of the write DB.

If a financial report needs an exact cutoff, you can:

- Query a **transaction snapshot** of the source or an analytical store with committed snapshots.
- Build read models by **batch/epoch** and publish only after all components reach the watermark.
- Store dataset versions/commit tokens and serve only tuples meeting the designed sync guarantee.

Each option adds complexity; skip them if a list page tolerates acceptable eventual consistency.

## 14. Query Shape, Indexes, and Stable Pagination

Creating a projection is not enough. Read models also need **indexes matching real filters and sorts**.

Example confirmed-orders list page:

~~~sql
SELECT
    s.order_id, s.status, s.created_at,
    s.line_count, s.total_vnd, c.display_name
FROM order_summary AS s
JOIN customer_card AS c
    ON c.customer_id = s.customer_id
WHERE s.status = 'confirmed'
  AND (
      :cursor_created_at IS NULL
      OR (s.created_at, s.order_id) <
         (:cursor_created_at, :cursor_order_id)
  )
ORDER BY s.created_at DESC, s.order_id DESC
LIMIT 50;
~~~

When sorting **descending** on both keys, the next cursor selects `(created_at, order_id)` pairs **strictly less than** the previous page's last pair. This is **keyset pagination**, which avoids large offset skips and offset drift in many workloads.

Requirements: the cursor must preserve both values at the **exact same format/precision**, filters must stay constant across pages, and snapshot policies must be stated. If orders are created or deleted between requests, keyset still does not turn multiple HTTP requests into one immutable snapshot.

### Factors Affecting Performance

- An index on `(status, created_at DESC, order_id DESC)` fits this filter+sort shape; it does not automatically serve unrelated queries.
- Indexes speed up reads yet **increase write costs and storage footprint**.
- A narrow projection reads fewer bytes per row than a wide source table, though keeping an extra copy may not save total RAM.
- Value distributions, status selectivity, result sizes, and JOIN strategies affect query plans.
- When customer names are needed, joining on `customer_id` still costs work; measure before copying names into every order.

Run `EXPLAIN (ANALYZE, BUFFERS)` in a proper test environment, and measure p50/p95/p99 under representative load. Never run heavy `EXPLAIN ANALYZE` queries indiscriminately in production because it **actually runs the query** and adds load.

## 15. Rebuilding, Backfilling, and Detecting Broken Projections

Projections are **derived data**; ideally they must always be **rebuildable** from the source of truth or a complete event log.

Reasons to rebuild:

- A bug is found in an earlier `totalVnd` formula.
- A new field is added to the read model.
- A consumer dropped events during an outage.
- Projection data is lost or migrating to new storage.
- Grouping rules or units change while preserving history.

### Safe Snapshot/Epoch Rebuild

~~~text
1. Define projection_v2 schema and new formula.
2. Pin source at snapshot/offset S for backfill scan.
3. Build separate projection_v2 table from data up to S.
4. Continue capturing changes after S into a versioned stream.
5. Catch up via idempotent replay; handle duplicate events.
6. Verify counts, totals, sample rows, versions, and lag.
7. Switch read API to projection_v2 via controlled cutover.
8. Monitor post-cutover; drop old projection only when rollback is no longer needed.
~~~

Scanning a mutating source without pinning a snapshot/offset or capturing concurrent changes can **drop records or overwrite newer state with older state**. Enforce per-aggregate version guards and tail-replay rules after the snapshot mark.

### Correctness Reconciliation

| Check | Purpose |
| --- | --- |
| Source order count vs. summary count | Catch missing/extra records, accounting for deletions |
| Source `order_version` vs. projection | Detect lag or stale records |
| Per-order totals | Compare `SUM(quantity×price)` from source against projection |
| Daily/status totals | Catch large-scale discrepancies |
| NULL/0 values and empty orders | Protect semantic defaults |
| Customer key references | Detect missing `customer_card` rows |
| Calculation formula version | Avoid mixing summaries from two formulas |
| Tombstones/deletes | Prevent old events from resurrecting deleted records |
| Error/DLQ/retry counts | Detect incomplete pipelines |
| Rebuild cost and latency | Know recovery time during incidents |

Do not compare large amounts by casting `NUMERIC` to JavaScript `number`; use decimal strings/`bigint` or an exact numeric type. When mismatches appear, distinguish **lag** from **logic bugs** before bulk-overwriting projections.

## 16. DOP, AoS/SoA, ECS, and Columnar Analytics

A **read model** can be a simple relational table, JSON document, search index, or columnar dataset. This ties directly to **access patterns**, not just storage technology.

### AoS: Convenient for Reading Complete Records

An API returning `OrderCardDto[]` is record-structured (logical *Array of Structures – AoS*). UIs typically need every attribute of each card, so records are straightforward to inspect and serialize.

### SoA: Convenient for Certain Scans

Suppose a report only needs to sum totals of `confirmed` orders. After obtaining validated data, you can build:

~~~ts
type OrderColumns = Readonly<{
  totalsVnd: readonly bigint[];
  confirmed: Uint8Array;
}>;

function toOrderColumns(
  summaries: readonly OrderSummary[]
): OrderColumns {
  const totalsVnd: bigint[] = new Array(summaries.length);
  const confirmed = new Uint8Array(summaries.length);

  for (let i = 0; i < summaries.length; i++) {
    const summary = summaries[i]!;
    if (summary.totalVnd < 0n) {
      throw new Error("Total must not be negative");
    }

    totalsVnd[i] = summary.totalVnd;
    confirmed[i] = summary.status === "confirmed" ? 1 : 0;
  }

  return { totalsVnd: Object.freeze(totalsVnd), confirmed };
}

function sumConfirmed(columns: OrderColumns): bigint {
  if (columns.totalsVnd.length !== columns.confirmed.length) {
    throw new Error("Columns must have the same length");
  }

  let result = 0n;

  for (let i = 0; i < columns.confirmed.length; i++) {
    const marker = columns.confirmed[i];
    if (marker !== 0 && marker !== 1) {
      throw new Error("Invalid status code");
    }
    if (marker === 1) result += columns.totalsVnd[i]!;
  }

  return result;
}

const columns = toOrderColumns([s1, s2]);
console.log(sumConfirmed(columns).toString()); // "470000"
~~~

This is a **logical columnar representation**, yet JavaScript `bigint[]` remains a runtime array of boxed/tagged values—**not a packed fixed-width 64-bit array like `BigInt64Array`**. Use `BigInt64Array` only if the contract guarantees sums fit in **signed 64-bit** range; `NUMERIC(24,0)` can exceed that. Never silently cast huge money amounts to `Float64Array` where precision is lost. Notice `confirmed` is still a **mutable `Uint8Array`**: `Readonly<OrderColumns>` does not freeze its buffer. Processing assumes one owner holds the projection unmodified during reads; if shared across workers/readers, enforce snapshots, read-only wrappers, or proper ownership/synchronization.

**Trade-off:** projecting summaries into columns costs allocations and a pass. For summing a few orders once, scanning `OrderSummary[]` directly is simpler and faster. With repeated analytics or already-columnar storage, trade-offs shift. Measure conversion, query, allocations, and memory footprint.

### ECS: Each System Reads Exact Components

In ECS, the equivalent of `order_summary` is a derived dataset read by a specific system. For instance, `ReportSystem` reads only `TotalVnd` and `Status`, skipping customer fields or order lines. Still, `reads/writes` access rules, component versions, and column alignment must stay explicit; a system must never mix an old status with a new total.

### Batching, SIMD, and Analytical Storage

Batch processing cuts I/O overhead and groups similar operations. Columnar storage formats (such as analytical column stores or Parquet files) avoid reading unused fields and exploit compression. SIMD can accelerate uniform numeric arrays when the CPU/runtime and algorithm allow. However, **designing a read model does not automatically produce SIMD**, and `bigint` summation does not vectorize identically to `Float32Array` addition.

Separate three questions: **where does the source of truth live**, **what do queries read**, and **which memory layout processes those fields best**. Never pick every layer from a single slogan.

## 17. Measuring Trade-Offs: Read, Write, and Sync Costs

A projection table optimizes reads by **paying work upfront** when data updates. We can sketch total work as:

\[
T_{\text{total}}
\approx N_r\,T_r + N_w\,T_w + T_{\text{projection}} + T_{\text{rebuild}},
\]

where:

- `N_r`: read count; `T_r`: cost per read.
- `N_w`: write count; `T_w`: cost per source write.
- `T_projection`: cost of updating and syncing read views.
- `T_rebuild`: cost of recovery/reconciliation over the observation window.

This is a **total work model**, not an exact wall-clock equation when tasks run concurrently. Also weigh storage, RAM, bandwidth, tail latency, and operational burden.

| Scenario | Model to try | What to verify |
| --- | --- | --- |
| Small dataset, low query rate | JOIN/aggregate source directly | Fewer derived states and lower complexity |
| Heavy list-page traffic | Indexed `order_summary` | Avoids repeated SUMs over order lines |
| Frequent customer renames | Separate `customer_card` + JOIN | Avoids name-update fan-out across orders |
| Large daily reports | Daily aggregates or analytical store | Avoids full transaction scans per request |
| Strict consistency on payments | Source/transaction query or sync projection | Eventual consistency may violate contracts |
| Near real-time, small lag OK | Async projection via outbox | Separates write/read load, tracks lag |
| Many workers, heavy numeric math | Domain-scoped batch/columnar | Improves locality; measure transfer and sync |

**Do not measure only one query "after caches are warm."** Test and record:

1. Source INSERT/UPDATE latency and lock contention.
2. Source JOIN/aggregate query latency under real DB load.
3. Projection query latency and index footprint.
4. Lag from source commit to read model (`p50/p95/p99`).
5. Retry/duplicate event counts, backlogs, and consumer errors.
6. Rebuild duration, duplicated storage size, and GC/storage costs.
7. Per-order and grouped-total accuracy after mutations.
8. Read-after-write behavior against API contracts.
9. Correctness when customers rename, orders change status, lines edit, or orders delete.
10. Query distributions across tenants, statuses, time ranges, and order sizes.

## 18. Common Design Mistakes

1. **Putting everything in one wide table and calling it read optimization.** Causes update anomalies on customer renames and inconsistent copies.
2. **Normalizing so strictly that all read projections are forbidden.** Forces every page to JOIN/SUM and can overload the write store at scale.
3. **Confusing current product price with locked-in transaction price.** Product price updates retroactively alter historical orders.
4. **Treating the read model as the new source of truth.** Consumer failures can leave projections lagging or corrupted.
5. **Storing current customer name in every order without counting fan-out.** Renames trigger mass writes and mixed old/new names.
6. **Assuming one shared version covers all entities.** Orders and customers mutate independently; version each scope.
7. **Consumer applying deltas twice on duplicates.** Without idempotency, totals inflate silently.
8. **Old events overwriting newer full snapshots.** Missing `aggregateVersion` or conditional `UPSERT`s.
9. **Physical deletes without tombstones/deletion versions.** Late events resurrect deleted records.
10. **Reading source via multiple queries without a snapshot.** Totals, statuses, and lines reflect mixed versions.
11. **Replacing `NULL` or missing data blindly with 0.** A valid default for an empty line sum does not mean every missing value is 0.
12. **Using JS `number` for money beyond safe integers.** Silent precision loss despite clean-looking math.
13. **Backfilling without pinning a source snapshot/offset.** Interleaved old/new events overwrite or drop updates.
14. **Measuring only fast reads while ignoring writer/outbox costs.** Fast reads hide total system overhead.
15. **Equating read projections with mandatory two-database CQRS.** Separating read/write contracts can start inside one DB and scale only as needed.
16. **Treating `readonly` as deep buffer immutability.** External aliases can still mutate arrays/TypedArrays without explicit ownership.

## 19. Practice Exercises

**Exercise 1 — Designing a normalized source.** Sketch `customers → orders → order_lines` and `products → order_lines`; list keys and functional dependencies. Why must `unit_price_vnd` on order lines exist independently from current list prices?

**Exercise 2 — Summing by contract.** Order 9001 has two lines: 2×120,000 and 1×80,000; order 9002 has one line 3×50,000. Compute each order's total and the combined total. If the first product changes its list price to 200,000, what is allowed to change in those old orders?

**Exercise 3 — Direct JOIN.** Write an SQL query returning the 50 newest `confirmed` orders with customer name, line count, and total amount. Explain `LEFT JOIN`, `COUNT(ol.line_no)`, and `COALESCE(SUM(...),0)`. When should this approach be preferred over projections?

**Exercise 4 — Designing two read models.** Design `order_summary` and `customer_card` following Section 6. If customer 101 renames from "Lan" to "Lan Anh," which rows must update? Compare against copying names into every order.

**Exercise 5 — Versions and duplicates.** The read store already holds order 9001 at version 8; the consumer receives snapshot events v7, v8 (duplicate), and v9. Describe the `UPSERT` outcome for each. If two v8 payloads differ, how should the system react?

**Exercise 6 — Full snapshot vs. delta.** An event "add 10,000 to total" is delivered twice. Calculate the wrong outcome if added twice. Propose an idempotency key and explain why a full v9 snapshot handles out-of-order delivery more easily.

**Exercise 7 — Outbox and crashes.** The source DB commits an order change, then the process crashes before publishing. Without an outbox, how can the projection break? With an outbox where the publisher sends twice, what must the consumer guarantee? Distinguish at-least-once delivery from idempotent writes.

**Exercise 8 — Read-your-writes.** A client just confirmed order version 12, yet querying the projection returns version 11. Design an API that returns the snapshot straight from the command or waits for the read model to reach version 12 with a timeout and fallback. Name cases where eventual reads are insufficient.

**Exercise 9 — Rebuilding without losing updates.** While backfilling millions of orders up to source offset S, orders keep mutating. Sketch the sequence of snapshotting, capturing post-S events, versioned UPSERTs, reconciliation, and read-API cutover. How can data be lost if offsets are not pinned?

**Exercise 10 — SQL indexes and pagination.** For a query filtering `status='confirmed'` and sorting `created_at DESC, order_id DESC`, propose an index and keyset cursor. Explain why using `created_at` alone fails when orders share timestamps.

**Exercise 11 — Money types and columnar data.** Using TypeScript `buildOrderSummary`/`toOrderColumns`, verify the total of both orders is 470,000 VND. Why must `bigint` convert to a decimal string in JSON DTOs? Why might `BigInt64Array` not fit every `NUMERIC(24,0)` total?

**Exercise 12 — Choosing architecture by load.** One service sees 50 writes/day and 100 reads/day. Another sees 10,000 writes/sec and 100,000 reads/sec. Propose a starting point for each, metrics to measure, and when projections/analytical stores justify operational cost.

**Exercise 13 — Cross-source consistency.** `order_summary` is at v10 while `customer_card` is still at v3. A dashboard needs end-of-day totals on a consistent snapshot. Explain why joining the two projections may fall short and propose watermarked/batch snapshots or querying the source in an appropriate snapshot.

## Takeaways

**Normalized representations protect the source of truth and update correctness; read views shape data for queries.** Do not force every read and write onto a single representation, yet never duplicate data without recording its owner, the transformation producing it, when it updates, and how to rebuild it when wrong.

The **Data Oriented Programming** workflow is: **define source contracts → identify queries to serve → design minimal projections → write explicit transformations → manage versions and idempotency → measure freshness, speed, and full-pipeline cost**. When optimizing further with SoA, ECS, batching, or SIMD, protect cross-column consistency, units, historical prices, ownership, and publication boundaries. **A fast but wrong read model is not an optimization.**
