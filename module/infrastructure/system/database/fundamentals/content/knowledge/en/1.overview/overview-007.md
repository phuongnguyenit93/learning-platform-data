# Foundational Knowledge Scope and Learning Sequence from Modeling to Operations

A software system typically needs to store data long-term, support querying, protect correctness under concurrent user activity, and recover from failures. Writing a few `SELECT` statements is not enough to achieve that: developers need to understand **how data is modeled**, **which rules a Database Management System (DBMS) enforces**, and **how the system is accessed, optimized, and operated**.

This lesson is the learning map for **DATABASE_FUNDAMENTALS**. The scope spans from DBMSs, relational and non-relational models, tables, keys, integrity constraints, normalization, and foundational SQL to transactions, concurrent access, indexes, technology selection, connectivity, and data warehouse operations. Each part addresses a distinct set of questions, yet all parts are tightly connected. We will use a bookstore example to walk from business requirements to technical decisions.

## 1. The Big Picture: From Requirements to Reliable Data

**Data** consists of stored or processed values (customers, products, orders). A **database** is an organized collection of data for management and use. A **DBMS** is the software managing the database: providing ways to define structure, read/write, control permissions, coordinate concurrent access, and support recovery. Applications send requests to the DBMS; applications should not default to managing every low-level storage and disk-synchronization detail themselves.

A data decision can be viewed across multiple layers:

| Layer | Question to answer | Bookstore example |
| --- | --- | --- |
| Business | Which events and rules must be remembered? | One customer orders multiple products; never sell beyond available stock. |
| Conceptual model | Which entities and relationships exist? | Customers, products, orders, order items. |
| Logical model | Which structures represent entities? | Tables linked by primary and foreign keys, or JSON documents per order. |
| Data constraints | Which values and references must be valid? | Positive purchase quantity; every line item references an existing order. |
| Access | How must data be written and read? | Create order; view purchase history; compute revenue by customer. |
| Execution & concurrency | When many requests happen at once, is the outcome right? | Two users simultaneously buying a product with one copy left. |
| Performance & operations | How does the system respond, recover, and scale? | Indexes for order history; backups, monitoring, connection management. |
| Analytics | How to aggregate data over time? | Revenue by month, category, and region in a data warehouse. |

Two workload categories commonly appear:

- **OLTP (Online Transaction Processing):** handles day-to-day business transactions, many small operations, requiring consistency and fast response; e.g., placing orders, updating inventory.
- **OLAP (Online Analytical Processing):** analyzes large volumes of data across multiple dimensions, summarizing history; e.g., comparing quarterly revenue. A **data warehouse** typically optimizes for this workload, with organization and update patterns that may differ from operational databases.

Not every application needs a separate data warehouse from day one. Distinguishing OLTP from OLAP clarifies when a transactional database suffices and when analytical workloads should be separated.

## 2. Why Learn in Order from Modeling to Operations?

```mermaid
flowchart TD
    A["Business requirements and data usage"] --> B["Relational / non-relational models"]
    B --> C["Tables, keys, and integrity constraints"]
    C --> D["Normalization and schema design"]
    D --> E["SQL and data access"]
    E --> F["Transactions and concurrent access"]
    F --> G["Indexes and query plans"]
    G --> H["Connectivity, security, backups, operations"]
    H --> I["Data warehouses and analytics"]
    I -. "New requirements, real measurements" .-> A
```

This sequence reflects **knowledge dependencies**, not a strictly one-way software process. Without understanding which entities make up an order, it is hard to choose appropriate keys; without knowing which queries run frequently, it is hard to pick indexes; without understanding transactions, it is hard to diagnose lost-update bugs under concurrency. Conversely, performance measurements or changing business needs can send us back to adjust the schema.

Each stage should yield a small verifiable artifact: an entity diagram, a table schema, a correct query, a transaction experiment, a query plan, or a recovery procedure. Do not pick complex technologies before knowing what data needs to be stored and read.

## 3. Walking Through an Example: An Online Bookstore

### 3.1. Starting from Events and Business Invariants

Suppose the store has these requirements:

1. Each customer has an email used to identify their account in the system.
2. Each product has a unique SKU, a current selling price, and a non-negative stock quantity.
3. An order belongs to one customer and may contain many products; a product may appear in many orders.
4. Recorded prices on each line item must reflect the time of ordering, even if the list price changes later.
5. When confirming a purchase, stock must never be decremented below available quantity; order creation and stock deduction must be coordinated consistently.

Here, an **invariant** is a condition that must hold true across operations, such as `stock_qty >= 0`. Some invariants depend on a single column and can use `CHECK`; others span multiple records or steps, requiring transaction design and concurrency control.

Before picking structures, write down **anticipated queries** as well: viewing a customer's orders over time, looking up products by SKU, aggregating revenue. These feed into schema and index design in later steps.

### 3.2. Identifying Data Models and Storage Choices

The **relational model** organizes data in relations typically presented as tables; each row represents a record, and columns describe attributes. Keys and constraints express identity, relationships, and validity conditions. This is a strong starting point for order workflows because customer–order–product relationships are explicit, consistency matters, and multi-table join queries are common.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "has_items"
    PRODUCTS ||--o{ ORDER_ITEMS : "purchased_in"
    CUSTOMERS {
        bigint customer_id PK
        text email UK
        text full_name
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        numeric price
        int stock_qty
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamp created_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        bigint product_id PK,FK
        int quantity
        numeric unit_price
    }
```

`ORDERS` and `PRODUCTS` have a many-to-many relationship implemented via `ORDER_ITEMS`: each line item belongs to one order and one product. The diagram depicts structural links; rules such as "a confirmed order must have at least one line item" still require appropriate business/transaction logic, since foreign keys alone do not guarantee minimum row counts.

**Non-relational models (NoSQL)** comprise several technology families with distinct organization approaches:

| Common type | How data is viewed | When worth considering |
| --- | --- | --- |
| Key–value | Retrieve value via key | Simple state lookups, sessions, key-driven data access. |
| Document | Each object is a document, often JSON-like | Nested structures, flexible attribute sets, mostly document-level reads/writes. |
| Wide-column | Data organized by partition key and column families | High write scale and pre-designed query patterns. |
| Graph | Vertices and edges represent entities and relationships | Multi-hop network traversals, such as finding indirect connections. |

For example, an order in a document system might be bundled as:

```json
{
  "order_id": "o-1001",
  "customer_id": "c-17",
  "status": "pending",
  "items": [
    { "sku": "BK-01", "quantity": 2, "unit_price": 120000 }
  ]
}
```

This grouping is convenient if whole orders are routinely read together. On the flip side, shared data like product names or customer details may be duplicated or require extra queries, and cross-document consistency rules must be evaluated against the specific DBMS's capabilities. **Do not equate "NoSQL" with "no transactions" or "always faster than SQL"**: many non-relational systems provide transactions, indexes, and dedicated query languages. Decisions must rest on access patterns, data relationships, consistency, scale, and operational capability.

### 3.3. Turning the Model into Tables, Keys, and Constraints

In the relational model, several concepts are essential before writing queries:

- **Primary key (PK):** uniquely identifies each row and does not accept `NULL`; e.g., `orders.order_id`.
- **Foreign key (FK):** references a matching key in another table, protecting referential integrity; e.g., `orders.customer_id` references `customers.customer_id`.
- **Unique key/constraint:** prevents duplicate values per declared rules; e.g., `products.sku`. `NULL` handling requires separate attention; here `NOT NULL` is also declared.
- **Domain constraints:** `NOT NULL`, `CHECK`, data types, default values; e.g., purchase quantity greater than 0. Constraints should express conditions genuinely belonging to the data, rather than relying solely on the application UI.

The DDL example below uses **PostgreSQL**; syntax such as `GENERATED ... AS IDENTITY`, `TIMESTAMPTZ`, and how query plans are inspected may differ in other DBMSs.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku          TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    price        NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock_qty    INTEGER NOT NULL CHECK (stock_qty >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status      TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

The composite primary key `(order_id, product_id)` on `order_items` stipulates that a product appears only once per order; the product quantity resides in the `quantity` column. If business rules allow multiple lines for the same product due to promotions or split shipments, the key and line-item model must be redesigned.

`NUMERIC(12,2)` is used for illustrative prices to avoid binary floating-point rounding errors in monetary calculations. Production applications must also agree on **currency units**, rounding rules, taxes, discounts, and total calculations. Foreign keys prevent references to non-existent records, yet do not automatically guarantee cross-table rules (such as order total equaling the sum of line items).

### 3.4. Normalization: Placing Every Fact in Its Right Spot

If everything were stored in one `sales` table with `order_id`, `customer_name`, `customer_email`, `product_name`, `product_price`, and `quantity`, customer and product details would repeat across many rows. Changing an email or product name would require editing many rows; missing one row would leave contradictory data. That is an example of an **update anomaly**. Only being able to add a product once an order occurs, or losing product info when deleting an order, are **insertion/deletion anomalies** that can arise in overly merged designs.

Normalization helps reduce unnecessary dependencies:

| Commonly studied form | Practical idea | Application to the example |
| --- | --- | --- |
| **1NF** | Each cell holds one value per the designed domain; no repeating columns like `product_1`, `product_2`. | Split order item lists into rows in `order_items`. |
| **2NF** | Meets 1NF and non-key attributes do not depend on **part** of a composite key. | With key `(order_id, product_id)`, customer name does not belong on the line item; it depends on customer/order. |
| **3NF** | Meets 2NF and avoids transitive dependencies of non-key attributes on the key. | Do not duplicate `customer_email` in `orders` when `customer_id` already points to `customers`. |

Normalization is a **reasoning tool about data dependencies**, not a rule saying "more tables is always better". The `order_items.unit_price` column is still necessary even though `products.price` exists: one is the **locked-in price at purchase time**, and the other is the **current list price**. They carry different business meanings. Once a system is running, denormalizing to accelerate reads must have measurable targets and a plan to keep data consistent.

### 3.5. SQL: Turning Questions into Controlled Reads and Writes

SQL has basic operation groups: **DDL** defines schemas (`CREATE`, `ALTER`), **DML** works with data (`SELECT`, `INSERT`, `UPDATE`, `DELETE`), plus transaction/permission commands depending on the DBMS. Beginners should first master filter predicates, table joins, grouping, aggregation, and result ordering.

Example: finding a customer's paid orders and the total value of each order:

```sql
SELECT
    o.order_id,
    o.created_at,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.customer_id = 1
  AND o.status = 'paid'
GROUP BY o.order_id, o.created_at
ORDER BY o.created_at DESC;
```

Here `JOIN` links line items to orders via the foreign key; `WHERE` restricts target orders; `GROUP BY` groups lines per order so `SUM` calculates totals; `ORDER BY` sets result ordering. This query returns orders that have line items; to include orders without lines yet, consider `LEFT JOIN` and how `NULL` values are handled.

A few rules to adopt immediately when practicing:

- SQL is **set-oriented**: a single `UPDATE`/`DELETE` can affect many rows; always verify `WHERE` conditions and affected row counts.
- **Without `ORDER BY`, never assume return order**, even if rows happen to appear in primary key order.
- `NULL` denotes missing/unknown values depending on context; standard comparisons against `NULL` do not evaluate to `TRUE`. Use `IS NULL`/`IS NOT NULL` when needed.
- Applications must use **query parameters / prepared statements** when passing user values into SQL; never concatenate input strings into statements due to SQL injection risk.

### 3.6. Transactions and Concurrent Access: Staying Correct Under Multiple Requests

An order typically involves multiple related changes: checking stock, deducting stock, creating the order, and writing line items. If creating the order succeeds while deducting stock fails, data falls into a hard-to-handle state. A **transaction** groups operations into a unit of work that can `COMMIT` on success or `ROLLBACK` on failure.

ACID describes key properties of transactions:

| Property | Meaning in the example |
| --- | --- |
| **Atomicity** | Changes in a transaction are confirmed together; on rollback, uncommitted changes are discarded. |
| **Consistency** | A valid transaction transitions the database from a constraint-satisfying state to a constraint-satisfying state; business rules must be designed and enforced clearly. |
| **Isolation** | Concurrent transactions are coordinated per the chosen isolation level; lower levels may allow certain read/write anomalies. |
| **Durability** | After a successful commit, the DBMS must preserve the result per configured durability guarantees, even under failures covered by the system's fault model. |

Suppose product `101` has two copies left and customer `1` exists. The PostgreSQL example below illustrates **conditional stock deduction** followed by creating an order only if inventory was secured. The advanced `WITH` clause links results across steps in one SQL statement; memorizing this syntax is not necessary on a first pass:

```sql
BEGIN;

WITH reserved AS (
    UPDATE products
    SET stock_qty = stock_qty - 2
    WHERE product_id = 101 AND stock_qty >= 2
    RETURNING product_id, price
), new_order AS (
    INSERT INTO orders (customer_id)
    SELECT 1 FROM reserved
    RETURNING order_id
)
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT o.order_id, p.product_id, 2, p.price
FROM new_order AS o CROSS JOIN reserved AS p
RETURNING order_id;

-- Application layer checks that the final INSERT returns exactly 1 row.
-- If 0 rows or an error occurs: ROLLBACK.
-- Only on success: COMMIT.
COMMIT;
```

The snippet assumes the customer and product records above already exist. In production deployments, **never execute `COMMIT` unconditionally**: the application must inspect the `INSERT` result, handle errors, and decide `COMMIT` or `ROLLBACK` on **the same connection** holding the transaction. The `stock_qty >= 2` predicate in `UPDATE` prevents deducting into negative stock when competing transactions update the same row; locking and predicate re-evaluation are handled by the DBMS. This is only a sample rule; payments and order cancellations also require explicit business workflows.

Distinguish **atomicity** from **isolation**: a transaction does not automatically mean every read sees an identical snapshot. Study lost updates, non-repeatable reads, phantom reads, row locks, deadlocks, timeouts, and isolation levels (e.g., `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`). Stronger isolation levels may increase wait overhead or require retrying transactions on conflict; exact behavior varies by DBMS.

### 3.7. Indexes and Query Plans: Optimizing for Real Needs

If the `orders` table is large and the application frequently shows a customer's 20 latest orders, a common query is:

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 1
ORDER BY created_at DESC
LIMIT 20;
```

An index suited to this filter and sort pattern:

```sql
CREATE INDEX idx_orders_customer_created_at
    ON orders (customer_id, created_at DESC);

EXPLAIN
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 1
ORDER BY created_at DESC
LIMIT 20;
```

`EXPLAIN` shows the plan PostgreSQL **intends** to use. To measure actual execution time and row counts, learn `EXPLAIN ANALYZE` on read queries in an appropriate environment. The DBMS may choose a sequential table scan when row counts are small or when estimates show the index is not beneficial; creating an index **does not guarantee** every query gets faster.

An index is an auxiliary structure aiding lookups under specific conditions, yet consumes storage and adds work during `INSERT`/`UPDATE`/`DELETE`. Column order in composite indexes, selectivity, filtering/sorting predicates, row counts, and data statistics all affect efficiency. Primary keys and `UNIQUE` constraints are usually backed by appropriate indexes in the DBMS; check existing indexes before adding redundant ones.

Hence learn **query pattern → execution plan → measurement → index decision** after knowing SQL, table structure, and actual usage patterns. Do not begin by indexing every column.

### 3.8. Connectivity, Data Protection, and DBMS Operations

An application can have a good schema and still suffer incidents from holding too many connections, losing backups, or deploying incompatible table changes. Core operational topics include:

| Topic | What to understand | Minimum practice |
| --- | --- | --- |
| **Connections and pools** | Connections are finite resources; a transaction must stay on the same connection until completion. | Use bounded pools, return connections to the pool, configure timeouts, handle dropped-connection errors. |
| **Permissions and secrets** | App accounts only need permissions matching their features; credentials must be protected. | Apply least privilege, store secrets in secure secret managers, use encrypted connections when needed. |
| **Schema migrations** | Changing columns/keys can break running code and old data. | Version-control migrations, test in staging, design backward-compatible transitions. |
| **Backup and recovery** | Backups are useful only when restores are accurate and complete. | Schedule backups, practice restores, state RPO/RTO targets. |
| **Monitoring** | Latency, errors, deadlocks, lock contention, storage, and connections affect user experience. | Monitor slow queries, resource utilization, alerts, and appropriate logs. |
| **Scalability** | Data volume, read/write throughput, and availability needs change over time. | Measure real load, understand benefits/limits of replicas, partitioning, caches, and scaling options. |

**RPO (Recovery Point Objective)** is the maximum acceptable data loss measured in time; **RTO (Recovery Time Objective)** is the target time to restore service. Replicating data to replicas helps with certain availability or read-scaling needs, yet **does not replace backups**: accidental deletes or corrupted data can replicate along.

Understanding operations does not mean learners must become database administrators immediately. The initial goal is knowing the right questions to ask when selecting a DBMS, configuring connections, and releasing applications: which data is critical, how much loss is tolerable, how it will be restored, how the system behaves on errors, and what evidence proves a query is slow.

### 3.9. From Transactional Data to Data Warehouses

Over time, the store wants revenue reports by day, product, category, and region. Running heavy aggregation queries regularly on the OLTP system can contend for resources with checkout operations. Once scale and demand warrant it, an **ETL/ELT** pipeline can extract, transform, or stage data into a **data warehouse**.

For example, a star-schema analytical model includes a **fact table** `fact_order_item` holding measures such as `quantity` and `net_amount`, and **dimension tables** such as `dim_date`, `dim_product`, and `dim_customer`. The fact table uses keys linking to dimensions to aggregate amounts by month or product group. Because this design serves analytical queries, it may be **intentionally denormalized**, differing from the transactional system's priority of limiting duplication.

A high-level path:

```text
Retail application
    → OLTP database (orders, products, customers)
    → extraction / transformation / data quality checks
    → OLAP data warehouse (facts, dimensions, history)
    → dashboards, reports, analytics
```

When implementing, determine sync frequency, handling of updated/canceled records, late-arriving data, duplicates, access permissions, and data freshness. Warehouse reports may **lag behind source transactions**; never use slowly synced analytical figures as the sole source of truth for deciding remaining stock at checkout time.

## 4. Capability-Driven Learning Roadmap

The stages below can be studied sequentially on the same ordering example. Move to the next stage only after you can explain the decisions in the previous stage and produce a small practical artifact.

| Order | Focus | Practical artifact for self-verification |
| --- | --- | --- |
| **1. DBMS Fundamentals** | Data, database, DBMS, OLTP/OLAP; functional and non-functional requirements. | Write 5 business rules and 3 anticipated queries for a small system. |
| **2. Data Modeling** | Entities, attributes, relationships; relational vs. document/key–value/graph. | Draw a customer–order–product diagram; explain why you chose the storage model. |
| **3. Keys and Normalization** | PK, FK, `UNIQUE`, `NOT NULL`, `CHECK`; data dependencies, 1NF–3NF. | Design tables without unreasonable duplication and state which invariants the DBMS enforces. |
| **4. Foundational SQL** | DDL, CRUD, filtering, joins, aggregates, `GROUP BY`, `ORDER BY`, `NULL`. | Create tables and write queries for order history and per-order totals. |
| **5. Transactions** | ACID, `COMMIT`/`ROLLBACK`, race conditions, locking, and isolation. | Describe and test a scenario where two sessions order low-stock items simultaneously. |
| **6. Performance** | Indexes, query plans, statistics, and write overhead. | Compare query plans before and after adding an index on sufficiently large data. |
| **7. Access and Operations** | Connection pools, permissions, migrations, backup/restore, monitoring. | Sketch how the app connects; write a restore drill checklist and key metrics to watch. |
| **8. Analytics and Tech Selection** | OLTP/OLAP, ETL/ELT, data warehouse, relational vs. non-relational trade-offs. | Propose a revenue report, its data source, and acceptable update-lag limits. |

You can practice immediately on a popular relational DBMS to focus on principles; once schemas, transactions, and queries are solid, compare specific features across other DBMSs. Choosing PostgreSQL for SQL examples in this lesson is a **syntactic illustration choice**, not a conclusion that every problem must use PostgreSQL.

## 5. Misconceptions That Commonly Derail the Roadmap

| Misconception | Accurate understanding |
| --- | --- |
| "Knowing SQL means knowing database design." | SQL expresses operations; data quality also depends on models, keys, constraints, and business rules. |
| "Having foreign keys means all data is valid." | FKs only enforce one form of referential integrity; inventory, totals, payment flows, and multi-step conditions need other mechanisms. |
| "Normalization means never duplicating data anywhere." | Historical data means something different from current data; denormalization sometimes has performance or analytical justification, provided consistency is managed. |
| "Transactions automatically prevent all concurrency bugs." | You must understand isolation levels, conditional updates, locking, conflict handling, and retry logic. |
| "Having an index makes queries fast." | The DBMS selects plans by cost; indexes add write overhead and must match queries and data distribution. |
| "NoSQL always has no schema or guarantees no consistency." | Schema checking and consistency levels depend on the product, configuration, and usage model. |
| "Having a replica means having a backup." | Replicas can replicate logical errors too; backups, restore drills, and recovery targets are still needed. |
| "A data warehouse is where apps should read stock at checkout." | Warehouses optimize for analytics and may receive delayed data; transaction confirmation needs a source matching consistency requirements. |

## 6. Post-Overview Self-Assessment Milestones

After this lesson, learners should be able to **explain verbally and with a small example**, without yet memorizing advanced syntax details:

1. Identify entities, relationships, and at least three invariants of a simple data system.
2. Explain clearly why `orders` and `order_items` should be separate tables, and what primary/foreign keys protect.
3. Describe the path from data model to schema, SQL queries, and transaction control.
4. Explain the case of two customers competing for the last unit and the roles of conditional updates, transactions, and locks.
5. Name a scenario where you should inspect a query plan before adding an index.
6. Distinguish an operational transactional database from an analytical data warehouse; understand why backup/restore, connection management, and monitoring are required.

The core principle of the roadmap is **moving from data semantics to ensuring data correctness, and only then optimizing and operating**. Every design decision should answer three questions: which rules must the data obey, which operations will access that data, and what evidence or mechanisms ensure the system maintains this in practice.
