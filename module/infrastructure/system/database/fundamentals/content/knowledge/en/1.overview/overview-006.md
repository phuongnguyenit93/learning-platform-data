# From Business Requirements to Stored Data and Exploitable Results

A useful database system must answer two questions: **what does the business need to remember?** and **once remembered, what results can the system produce for operations or decision-making?** Between those two ends lies a chain of choices about data modeling, constraints, write mechanisms, querying, and result interpretation.

In **DATABASE_FUNDAMENTALS**, we examine that entire journey from the perspective of a Database Management System (DBMS): translating business language into entities, tables, keys, and relationships; using SQL to write and read data; preserving consistency with transactions; and delivering data to applications, reports, or analytical data warehouses. The running example is a simple online retail system.

## 1. From a Business Statement to Verifiable Requirements

Suppose the store requests:

> "Customers can order multiple products. Save the purchase history and tell me each day how many orders were paid, how many customers bought, and the total merchandise value paid."

This is a **goal**, not yet sufficient to build tables or write queries. An analyst must turn it into verifiable requirements:

| Requirement category | Question to answer | Decision in the example |
| --- | --- | --- |
| Entities | What needs to be tracked? | Customers, products, orders, order line items. |
| Relationships | How do entities connect? | One customer has many orders; one order has many lines; one product can appear in many orders. |
| Rules | When is data valid? | Quantity greater than 0; product and customer must exist; paid orders must have a payment timestamp. |
| Lifecycle | When is an order counted as paid? | When status is `PAID` and `paid_at` is present. `PENDING` or `CANCELLED` orders are excluded. |
| Metric | What is "total value" actually? | Sum of `quantity × unit price at order time` for `PAID` orders, before discounts, fees, and refunds. |
| Time | "Each day" in which time zone? | Payment date in the `Asia/Ho_Chi_Minh` time zone. |
| Non-functional | Who can view data, and what speed/reliability are needed? | Protect customer data, support concurrent order writes, provide backup and recovery. |

**Distinguish business metrics from accounting concepts.** The metric in this example is close to *paid merchandise value* (a simple form of GMV), **not automatically net revenue or accounting revenue**. Computing net revenue requires adding and agreeing on rules for discounts, taxes, fees, returns, and refunds. Metric definition is part of data requirements, not a detail to guess while building reports.

One way to write clear requirements:

- **Write scenario:** When a customer confirms an order, the system stores one order and at least one line item; when payment succeeds, the system updates the status and payment timestamp.
- **Read scenario:** Customers view their own order history; authorized staff view order details.
- **Analytical scenario:** Managers select a date range and view the count of `PAID` orders, distinct paying customers, and total merchandise value.
- **Acceptance criteria:** Updating a product's current price does not alter the value of previously stored orders; a two-line order is counted **once** in order counts; canceled orders do not increment paid metrics.

This process identifies the **minimum data to store** and the **meaning of the data** before writing SQL.

## 2. The Flow from Business to Results

```mermaid
flowchart LR
    A["Business needs and rules"] --> B["Entities, attributes, relationships"]
    B --> C["Schema: tables, keys, constraints"]
    C --> D["Write data with transactions"]
    D --> E["Store and manage via DBMS"]
    E --> F["Query and process"]
    F --> G["APIs, screens, reports"]
    G --> H["Operations and decision-making"]
    H -. "New requirements / feedback" .-> A
```

Viewed by responsibility:

1. **Business** confirms concepts such as "paid order", "buying customer", and "reporting date".
2. **Data design** decides tables, keys, relationships, data types, and constraints to represent those concepts.
3. **Application and DBMS** accept operations, validate conditions, execute transactions, persist durably, and handle concurrent access.
4. **Exploitation layer** queries, joins, and aggregates data into usable outputs; metrics must adhere strictly to definitions from step 1.
5. **Operations** monitor quality, performance, security, backups, and evolving requirements.

The output of each step becomes input for the next. An inaccurate report may originate from vague business definitions, tables missing required fields, or a query aggregating data incorrectly; not every bug lies in SQL.

## 3. Modeling: From Concepts to Related Tables

### 3.1. Identifying Entities and Attributes

For the problem above, a minimal relational model has four entities:

| Entity / Table | Key attributes | Role |
| --- | --- | --- |
| `customers` | `customer_id`, `full_name`, `email` | Identifies buyers. |
| `products` | `product_id`, `sku`, `product_name`, `current_price_vnd` | Product catalog and **current** selling price. |
| `orders` | `order_id`, `customer_id`, `created_at`, `paid_at`, `status` | An order placement and its status. |
| `order_items` | `order_id`, `product_id`, `quantity`, `unit_price_vnd` | Each product in an order, including the **unit price locked at order time**. |

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains (business rule)"
    PRODUCTS ||--o{ ORDER_ITEMS : "purchased_in"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
        text email UK
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        text product_name
        bigint current_price_vnd
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz created_at
        timestamptz paid_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        bigint product_id PK,FK
        integer quantity
        bigint unit_price_vnd
    }
```

A **primary key (PK)** identifies a record. A **foreign key (FK)** enforces that data links to a valid record in another table. In this simple model, the pair `(order_id, product_id)` is the primary key of `order_items`: a product appears at most once per order; if the business needs to split the same product across multiple lines, line-item identification must change.

### 3.2. Why Not Cram Everything into One Table?

If every order line repeated the customer's name, email, and product name, a three-product order would duplicate many values. This causes redundancy and invites inconsistency: updating an email on one line while missing another, losing customer info when deleting the last line, or needing to create an order just to store a customer.

Separating `customers`, `products`, `orders`, and `order_items` is a basic step of **normalization**: information about an entity is managed in its proper place, while tables link by keys. When a listing needs customer and product names, use `JOIN`.

However, **`unit_price_vnd` in `order_items` must be stored as a historical fact**. It is the actual unit price of that purchase, distinct from `current_price_vnd` in the catalog. If you only referenced current price, changing today's price list would corrupt last month's numbers. Storing the locked-in price is not arbitrary duplication; these are two distinct business facts.

### 3.3. Designing Data Types and Validity Conditions

- VND amounts use integer `BIGINT` to avoid floating-point rounding errors; systems with fractional currencies can use an appropriate `NUMERIC(p,s)`.
- Timestamps use `TIMESTAMPTZ` to store an unambiguous instant; convert to the business time zone when displaying or grouping by day.
- Order status has an allowed set of values, such as `PENDING`, `PAID`, `CANCELLED`. This is an illustrative model; production systems may also need shipping, return, and refund statuses.
- `NOT NULL`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` constraints block bad data at the DBMS level, even across multiple write paths.

**Note:** the diagram requires each order to have at least one line. Having only a foreign key from `order_items` to `orders` is **not sufficient** to prevent an empty order. The application must create the order and lines in the same transaction and verify completeness before committing; if database-level enforcement is strictly required, additional control mechanisms must be designed.

## 4. Implementing the Schema in SQL

The example below uses **PostgreSQL** syntax. Other DBMSs may use slightly different syntax for auto-generated IDs, timestamps, or constraints.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku               TEXT NOT NULL UNIQUE,
    product_name      TEXT NOT NULL,
    current_price_vnd BIGINT NOT NULL CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    paid_at     TIMESTAMPTZ,
    status      TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    CONSTRAINT paid_order_has_time
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

Here, `orders.customer_id` represents a **many orders → one customer** relationship; `order_items` captures the **many orders ↔ many products** relationship via line items. With foreign keys, the DBMS rejects a line item referencing a non-existent order or product. With `CHECK` constraints, negative quantities or unlisted statuses are rejected.

IDs are auto-assigned by the DBMS; specific numeric IDs in the upcoming sample data are **hypothetical values** for readability, not hardcoded numbers to type into `INSERT` statements.

## 5. Where and How Is Data Written?

Suppose the store already has two customers and two products:

| Customer ID | Name |
| --- | --- |
| 101 | Lan |
| 102 | Minh |

| Product ID | Product | Catalog price at example time |
| --- | --- | ---: |
| 201 | Insulated tumbler | 120.000 VND |
| 202 | Notebook | 45.000 VND |

When orders arrive, the application inserts a record into `orders` and corresponding rows into `order_items`. Assume the recorded state is:

| Order | Customer | Status | Payment timestamp (UTC+07) |
| --- | --- | --- | --- |
| 1001 | Lan (101) | `PAID` | 01/12/2026 09:00 |
| 1002 | Minh (102) | `PAID` | 01/12/2026 12:00 |
| 1003 | Lan (101) | `CANCELLED` | None |

| Order | Product | Quantity | Locked unit price | Line total |
| --- | --- | ---: | ---: | ---: |
| 1001 | Insulated tumbler (201) | 2 | 120.000 | 240.000 |
| 1001 | Notebook (202) | 1 | 45.000 | 45.000 |
| 1002 | Notebook (202) | 3 | 45.000 | 135.000 |
| 1003 | Insulated tumbler (201) | 1 | 120.000 | 120.000 |

Order 1001 has a merchandise value of 285.000 VND; order 1002 has a value of 135.000 VND. The line for order 1003 can still be retained for history, yet **must not be counted** in paid-order metrics.

### Writing Across Multiple Tables in One Transaction

Creating an order and its line items is a single **business unit**. If inserting the order succeeds while inserting line items fails, the database would contain an empty order, violating requirements. Transactions let the system either commit the entire group of changes or roll back.

```sql
BEGIN;

-- Assume customer 101 and product 201 already exist.
INSERT INTO orders (customer_id, status)
VALUES (101, 'PENDING')
RETURNING order_id;

-- Assume the statement above returns order_id = 1004.
-- The application uses that returned ID for the next statement.
INSERT INTO order_items (order_id, product_id, quantity, unit_price_vnd)
VALUES (1004, 201, 1, 120000);

COMMIT;
```

In a real application, `order_id` must be taken from the `RETURNING` result and passed forward as a parameter, not guessed as 1004. If any step fails, the application runs `ROLLBACK` and handles the error; never `COMMIT` an order lacking valid data.

After the payment gateway reports payment success, the application can perform a conditional update:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = NOW()
WHERE order_id = 1004
  AND status = 'PENDING'
RETURNING order_id, status, paid_at;
```

Updating only when current status is `PENDING` prevents certain duplicate or out-of-order updates; the application still needs to check the returned row count and verify payment events from a trusted source. In production systems, handling duplicate payment notifications also requires an **idempotency** mechanism (preventing an event from being applied multiple times), especially when money, inventory, or loyalty points are involved.

### Why Do Transactions and Concurrency Matter?

DBMSs typically provide **ACID** properties:

- **Atomicity:** either the entire transaction is accepted, or its changes are rolled back.
- **Consistency:** a transaction must not violate defined constraints.
- **Isolation:** concurrent transactions are coordinated per an appropriate isolation level.
- **Durability:** committed data persists across failures per the DBMS guarantees and storage configuration.

For example, if an inventory-backed ordering feature is added later, two customers may concurrently order a nearly sold-out product. Conditional stock updates, locking, or suitable isolation levels are needed to prevent overselling; checking inventory in the UI alone is insufficient. This is a **concurrency** issue, separate from whether the table has a primary key.

## 6. Turning Raw Data into Meaningful Results

The orders table stores *events*; reports need *aggregated metrics*. For the requirement "each day how many orders were paid, how many customers bought, and total merchandise value", four things must be done right:

1. Filter orders with `status = 'PAID'` and a valid payment timestamp.
2. Join orders with line items to compute each order's value using the **locked unit price**.
3. Convert payment timestamps to dates in the business time zone.
4. Group by date, count orders, count distinct customers, and sum values.

PostgreSQL query:

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        DATE(o.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
            AS payment_date,
        SUM(oi.quantity * oi.unit_price_vnd) AS order_value_vnd
    FROM orders AS o
    JOIN order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status = 'PAID'
      AND o.paid_at IS NOT NULL
    GROUP BY
        o.order_id,
        o.customer_id,
        DATE(o.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
)
SELECT
    payment_date,
    COUNT(*) AS paid_order_count,
    COUNT(DISTINCT customer_id) AS paying_customer_count,
    SUM(order_value_vnd) AS paid_goods_value_vnd
FROM paid_order_totals
GROUP BY payment_date
ORDER BY payment_date;
```

With the sample dataset, the result is:

| payment_date | paid_order_count | paying_customer_count | paid_goods_value_vnd |
| --- | ---: | ---: | ---: |
| 2026-12-01 | 2 | 2 | 420000 |

**Why is the intermediate step `paid_order_totals` necessary?** Counting `COUNT(o.order_id)` directly after joining with `order_items` would cause order 1001 to appear on two rows and be counted as two orders. The intermediate step produces **one row per order** before aggregating by day. `COUNT(DISTINCT customer_id)` solves a different problem: one person placing two orders on the same day counts as **one buying customer**.

Also distinguish:

- `created_at` answers "when did the customer place the order?".
- `paid_at` answers "when was the order paid?".
- `current_price_vnd` answers "what is the current catalog price?".
- `unit_price_vnd` answers "what unit price was locked for the customer on that order line?".

Choosing the wrong timestamp or price column can produce a report that runs valid SQL yet is **business-wrong**.

Larger systems may maintain daily summary tables or move data to a data warehouse for faster reporting. Even then, the agreed formula, time zone, refund policy, and refresh schedule must remain consistent.

## 7. Through Which Paths Is Data Exploited?

The same source data can serve multiple outputs:

| Need | Exploitation path | Characteristics |
| --- | --- | --- |
| Customer views order details | Application / API queries by `order_id` and checks ownership | Needs near-instant result, narrow scope. |
| Staff searches orders by status | Filtered and paginated queries | Typically uses indexes on search criteria. |
| Manager views daily reports | `JOIN`, `GROUP BY`, metric aggregation | Reads many rows; requires consistent metric definitions. |
| Long-term trend analysis | ETL/ELT to a data warehouse and BI tools (when needed) | May run in batches, with lag and historical tracking. |

Regarding workload characteristics:

- **OLTP (Online Transaction Processing):** prioritizes short transactions, reading/writing specific records, consistency, and low latency; e.g., creating orders, confirming payments.
- **OLAP (Online Analytical Processing):** prioritizes analysis, broad aggregations, history, and multi-dimensional comparisons; e.g., monthly or category purchase trends.

Not every small application needs a dedicated data warehouse. You can start with reporting queries on the transactional database, then separate workloads as volume, complexity, or operational demands grow. If reports pass through ETL/ELT, inform viewers **as of when the data is current**, since metrics may lag behind the newest transactions.

## 8. Factors Determining Whether Results Are Trustworthy

### 8.1. Integrity Constraints and Validation at the Right Layer

Multiple defensive layers should work together:

- **UI/API:** validate input formats, operation permissions, and valid state transitions.
- **Database:** enforce keys, `NOT NULL`, `UNIQUE`, `CHECK`, foreign keys, and transactions; protect data across all write paths.
- **Business checks:** orders must have line items, locked prices must follow sales policies, payment statuses must match records, and refunds must follow defined workflows.
- **Analytical checks:** detect duplicate records, missing reference keys, late-arriving payment events, or formula mismatches across reports.

For example, the `UNIQUE(email)` constraint in the design above ensures no two identical email strings exist, yet **does not automatically handle** rules such as case normalization or one customer using multiple emails. Those rules must be confirmed by the business and implemented explicitly.

### 8.2. Indexes and Performance

Primary keys usually carry an index for fast lookup by ID. New requirements may call for additional indexes, such as querying many `PAID` orders over a time range:

```sql
CREATE INDEX idx_orders_paid_at
    ON orders (paid_at)
    WHERE status = 'PAID';
```

This is a PostgreSQL **partial index**, well suited when most queries read paid orders by `paid_at`. It does not mean every query speeds up: gains depend on data distribution, filter predicates, and execution plans. Systems should use `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate test environment to evaluate; adding indexes also increases storage and write costs.

When pulling a date-range report, filtering with explicit timestamp bounds on `paid_at` can utilize indexes better than applying a date-conversion function to every row. Bounds should be calculated in the **reporting time zone** and converted to corresponding instants to avoid off-by-day errors near midnight.

### 8.3. Permissions, Data Protection, and Recovery

Emails and transaction histories require restricted access. Apply the **least privilege** principle, separating customer, staff, and reporting process roles; check authorization before returning data; use parameterized queries to mitigate SQL injection; protect connections and sensitive data at rest. Do not log or expose unnecessary customer details in summary reports.

Backups, restore testing, and error monitoring are required, because data only has real value when it can be accessed and recovered after an incident. Backups do not replace integrity constraints, and integrity constraints do not replace backups.

### 8.4. Provenance and Metric Definitions

A good metric should have a clear "contract":

| Component | Example value |
| --- | --- |
| Metric name | Merchandise value of paid orders |
| Source | `orders` joined with `order_items` |
| Conditions | `status = 'PAID'`, `paid_at` is non-null |
| Unit | VND |
| Formula | `SUM(quantity × unit_price_vnd)`, aggregated per order then per day |
| Time axis | Date of `paid_at` in `Asia/Ho_Chi_Minh` |
| Exclusions | Pending and canceled orders; excludes discounts, fees, refunds |
| Limitations | Not suitable for reporting accounting net revenue |

When requirements change—for example, refunds are introduced—adjust the model and metrics deliberately: add refund events, statuses, or a payment/refund table per business rules; decide whether refunds affect **purchase date** or **refund date**; and re-verify historical reports. Never silently tweak formulas.

## 9. Common Mistakes Along This Journey

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Building tables before defining "paid" | Reports use different statuses or timestamps | Lock rules and acceptance criteria upfront. |
| Putting everything into one wide table | Redundancy, skewed updates, weak integrity | Separate entities and link via PK/FK. |
| Calculating totals from current product prices | Past sales shift when prices update | Store transaction unit price on order lines. |
| Writing order and items in independent operations | Empty orders or partial data on error | Use transactions and check conditions before `COMMIT`. |
| `COUNT(order_id)` after multi-row `JOIN` | Double-counts orders | Aggregate one row per order or count distinct targets properly. |
| Ignoring time zones in daily reports | Orders near midnight land on wrong day | Define time zone and use time-zone-aware timestamps. |
| Mixing heavy analytical reports with peak traffic | Checkout query latency, higher load | Optimize queries/indexes or separate analytical workloads when needed. |
| Failing to track late data or refunds | Viewers assume numbers are final | Publish data lag, adjustment policy, and cut-off times. |

## 10. Self-Check with a Business Change

Suppose the store adds a requirement: "Managers want **net revenue after refunds**, by the date the refund occurred." Before writing new SQL, ask yourself:

1. Does the current four-table model store **refund amount, refund timestamp, and original order**?
2. Can an order be refunded multiple times or only once? Are partial refunds allowed?
3. Does daily net revenue deduct refunded amounts on the **refund date** or retroactively adjust the **purchase date**?
4. When two reporting requirements exist, how do readers know which formula they are viewing?

**Approach:** the current model **lacks sufficient data** to compute refunds accurately; clarify rules first, then consider adding a payment/refund transaction entity linked to orders. Only then design the corresponding constraints, update transactions, and queries. This is the ongoing loop of **requirements → data → results** as a system evolves.

## 11. Takeaways

**A DBMS does not understand business meaning on its own.** Designers must translate that meaning into models, keys, constraints, transactions, and verifiable queries. Data stored in the right structure still yields wrong answers under the wrong formula; conversely, the right formula cannot compensate for missing or inconsistent source data.

When moving from a new requirement to a solution, determine in order: **(1) who needs what result, (2) how the result is defined precisely, (3) which events and relationships must be stored, (4) how data is written safely, (5) whether queries accurately reproduce the result, and (6) how outputs are protected, operated, and verified.** This chain of questions forms the foundation for studying relational/non-relational models, normalization, SQL, indexes, transactions, concurrent access, and data warehouses.
