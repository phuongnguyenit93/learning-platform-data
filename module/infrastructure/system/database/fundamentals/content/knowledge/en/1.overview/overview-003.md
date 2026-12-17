# Core Problems: Storing, Searching, Updating, and Sharing Data

An application may start with a few variables in memory or a single data file. Yet when data must survive across restarts, be searched quickly, change accurately, and serve multiple users simultaneously, that management approach soon hits limits. A **Database Management System (DBMS)** provides mechanisms to solve four foundational problem areas: **storing, searching, updating, and sharing data**.

These four areas are tightly coupled. Storing data without being able to find the needed record makes an application hard to use; finding it but updating it incorrectly under concurrent user actions makes results untrustworthy; updating accurately in one place while other components see inconsistent data still causes system incidents.

After this lesson, learners will be able to:

- Identify the technical requirements hidden behind everyday data operations.
- Explain the roles of tables, keys, constraints, queries, indexes, and transactions in a relational DBMS.
- Analyze scenarios where multiple users read and write the same data and the consequences of lacking concurrency control.
- Ask fundamental questions when choosing a data model, connection approach, and how to operate a shared data store.

## 1. Running Scenario: An Online Store

Suppose a store has an ordering website, a warehouse admin screen, and a reporting system. A product has code `SP-101`, costs 250.000 VND, and has **only one unit left in stock**. Two customers click Buy within a very short interval.

On the surface, the application only needs to display the product and create an order. Underneath, the system must answer a series of questions:

| Problem | Practical question | If handled poorly |
|---|---|---|
| **Storing** | Where are product, customer, and order details kept, and do they survive a server restart? | Data loss, incomplete orders, contradictory data. |
| **Searching** | How to look up products by code, filter orders for a customer, and compute revenue? | Slow page loads, resource-heavy reports, or wrong records retrieved. |
| **Updating** | When two customers buy the last item simultaneously, who gets it and how does stock decrease? | Overselling stock, half-created orders, overwriting each other's changes. |
| **Sharing** | How do the website, warehouse staff, and reporting team use the same data? | Each party holds a different version; unauthorized access or stale displayed data. |

These are not four isolated features. **A single order placement typically exercises all four**: looking up the stored product, updating inventory and orders, and sharing the new state with related screens.

## 2. Storing: Keeping Data Durable, Structured, and Meaningful

### 2.1. Storing Is Not Just Writing to Disk

For business data, solid storage typically needs to satisfy these requirements:

1. **Durability:** successfully recorded data does not vanish simply because the application process stops. Exact guarantees depend on configuration, write mechanisms, and the failure mode encountered.
2. **Organizability:** it is possible to identify what entity each record represents and how it relates to other records.
3. **Integrity:** data does not violate basic rules, such as non-negative stock quantities or an order line item belonging to a valid order.
4. **Recoverability and evolvability:** there is a plan for backups, recovery, and updating data structures as the application evolves.

A JSON or CSV file can also store data durably if written and managed properly. The standout value of a DBMS is providing built-in mechanisms for querying, constraints, and coordinating multi-step data operations; in return, the system must manage database connections, configuration, and operations.

### 2.2. From Business Objects to Tables and Relationships

In the relational model, store information can be divided into tables:

| Table | Typical columns | Role |
|---|---|---|
| `customers` | `customer_id`, `email` | Stores customer identities. |
| `products` | `product_id`, `sku`, `name`, `price`, `stock` | Stores products, current prices, and inventory. |
| `orders` | `order_id`, `customer_id`, `created_at`, `status` | Stores each order and who placed it. |
| `order_items` | `order_id`, `product_id`, `quantity`, `unit_price_at_sale` | Stores each product in an order, quantity, and price at sale time. |

Tables relate to one another via **keys**:

- **Primary key** uniquely identifies a record, e.g., `products.product_id`.
- **Foreign key** links a record to a record in another table, e.g., `orders.customer_id` references `customers.customer_id`.
- **Unique constraint** prevents duplication of values that must be business-unique, e.g., product `sku`.
- **`NOT NULL` and `CHECK`** help prevent missing required data or invalid values.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears_in"
```

For example, the `products` table can be created with SQL as follows:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0)
);
```

The SQL here illustrates common relational database syntax; exact data types, auto-generated IDs, and syntax may vary across DBMSs. The `CHECK (stock >= 0)` constraint protects an important rule directly at the storage layer, even when multiple programs write to the table.

Splitting information into `orders` and `order_items` is a simple example of **organizing and normalizing data**: general order details do not need to be repeated on every product line, and a product can appear in multiple orders. However, `unit_price_at_sale` still belongs on the order line item to record the **price at sale time**; if it only referenced `products.price`, old orders could end up displaying new prices.

### 2.3. Relational and Non-Relational Data

Not all data needs to be represented across multiple tables. For example, a product catalog entry may contain attributes that vary by category and be stored as a JSON document in a document database. A key-value store suits reading or writing values by known keys, such as certain session data or caches.

The relational model is particularly advantageous when there are many relationships, join queries, and strict constraints. Non-relational models can be convenient for flexible data or specialized access patterns. **One cannot conclude that all non-relational databases lack transactions or consistency**: actual capabilities depend on the product and configuration. Selection must start from business requirements and data access patterns.

## 3. Searching: Retrieving the Right Data at the Right Cost

With a few dozen records, scanning all data sequentially may still be acceptable. With millions of orders, scanning the entire dataset on every operation slows down the application and increases server load.

### 3.1. Different Queries Need Different Access Paths

An application may need:

- **Exact lookup:** find a product by `sku`.
- **Filtering and sorting:** display a customer's 20 most recent orders.
- **Joining data:** retrieve product names and quantities for each line in an order.
- **Aggregating:** compute total units sold or revenue over a period.

For example, finding a product by code:

```sql
SELECT product_id, name, price, stock
FROM products
WHERE sku = :sku;
```

Retrieving a customer's most recent orders:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 20;
```

Retrieving line details of an order using a **table join (`JOIN`)**:

```sql
SELECT p.name, oi.quantity, oi.unit_price_at_sale
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.order_id = :order_id;
```

The symbols `:sku`, `:customer_id`, and `:order_id` denote parameters passed by the application. Exact placeholder syntax depends on the connection driver; use **parameterized queries** rather than concatenating user input strings to reduce SQL injection risk.

### 3.2. What Do Indexes Do and What Are Their Trade-offs?

An **index** is a structure that helps a DBMS locate matching records without always scanning the entire table. Think of the index at the back of a book: to find which page covers a topic, you check the index instead of flipping through every page.

For the order query above, a composite index can help:

```sql
CREATE INDEX idx_orders_customer_created_at
ON orders (customer_id, created_at DESC);
```

In many relational DBMSs, primary keys and unique constraints are already backed by indexes; hence there is no need to add another identical index for `sku` by default. How a DBMS chooses an index also depends on row counts, selectivity, statistics, and execution plans.

Indexes **are not free**: they occupy extra storage, add work during inserts/updates/deletes, and do not guarantee every query will run faster. Measure actual queries and check execution plans (e.g., `EXPLAIN` if supported by the DBMS) before deciding which indexes to create. A query that returns the right data yet takes 30 seconds is still a problem when users are waiting for a response.

## 4. Updating: Keeping Changes Accurate, Complete, and Conflict-Free

In an application, updating data is not limited to the `UPDATE` command. The set of operations commonly called **CRUD** comprises `CREATE`, `READ`, `UPDATE`, and `DELETE`. Each operation must respect business rules and account for other users operating concurrently.

### 4.1. The Problem of Two Customers Buying the Last Unit

Suppose the current stock is `1`:

1. Customer A reads `stock = 1` and begins ordering.
2. Almost simultaneously, Customer B also reads `stock = 1`.
3. If both requests trust the earlier read and create orders, the system can **sell two units when only one exists**.

The issue lies in the gap between **checking** and **writing the change**. Checking inventory in the UI before submitting an order request improves user experience, but cannot serve as the final safeguard.

A common approach in relational databases is combining the check and stock deduction into **one conditional update statement**:

```sql
UPDATE products
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
```

The application must check the **number of rows actually updated**. If `0`, the product does not exist or stock is insufficient; the application must report failure and not confirm order creation. With a DBMS supporting standard row locking and transactional updates, a conditional update on the same row prevents two requests from both successfully deducting from one unit of stock. Behavior should be tested for the specific DBMS and transaction isolation level in use.

### 4.2. Transactions Keep a Workflow Consistent

A successful order requires **deducting stock, creating the order, and creating order items**. If stock is deducted and the application crashes before creating the order, the data becomes wrong. A **transaction** groups multiple operations into a single unit of work.

Below is a simplified transaction flow, assuming `orders`, `order_items`, and foreign keys are defined as in the data model section:

```sql
BEGIN;

UPDATE products
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;

-- Application checks updated row count:
--   0 rows: ROLLBACK and return insufficient stock error.
--   1 row: proceed to create order and order items.

INSERT INTO orders (order_id, customer_id, created_at, status)
VALUES (:order_id, :customer_id, CURRENT_TIMESTAMP, 'PLACED');

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price_at_sale)
VALUES (:order_id, :product_id, :quantity, :unit_price_at_sale);

COMMIT;
```

This is **illustrative code with branching logic in the application layer**, not a standalone SQL block that checks row counts by itself. Real code must execute `ROLLBACK` on insufficient stock or any statement failure, ensure `:quantity` is positive, and resolve a trusted selling price before writing. Input data must be validated and constrained directly in the database where appropriate.

The **ACID** properties summarize key goals of a transaction:

| Property | Meaning for orders |
|---|---|
| **Atomicity** | Stock deduction and order creation both succeed or are both rolled back. |
| **Consistency** | A valid transaction transitions data from a state satisfying constraints to another state satisfying them; the application must also enforce business rules properly. |
| **Isolation** | Concurrent transactions are controlled per the configured isolation level; levels of protection against specific conflict types may vary. |
| **Durability** | After a successful `COMMIT`, the DBMS ensures results are persisted according to its configured durability mechanisms. |

**Transactions do not automatically solve every business error.** If a customer clicks the order button again due to a dropped connection, the application may receive two identical requests. To prevent duplicate orders, systems typically use an **idempotency key**, unique constraints, and logic to detect already-processed requests.

## 5. Sharing: Multiple Users and Services Looking at the Same Data Source

The website is not the only component that needs to know order status. Warehouse staff need a packing list; support needs to look up history; reporting needs to aggregate data. The sharing problem arises when parties must use shared information while still **respecting access permissions, freshness, and data semantics**.

```mermaid
flowchart TD
    W["Ordering website"] --> A["Application service / API"]
    M["Warehouse staff screen"] --> A
    C["Customer support"] --> A
    A --> D[("Database")]
    D --> R["Reporting aggregation pipeline"]
```

The diagram illustrates one common architecture: applications go through an API to enforce business checks and authorization; the reporting pipeline has a permitted data read path. Depending on the system, reporting may also use read replicas, an analytical warehouse, or batch-synced data.

### 5.1. Proper Sharing Does Not Mean Everyone Can View or Edit

Protective layers typically include:

- **Authentication:** identify which user or service is requesting access.
- **Authorization:** customers only view their own orders; warehouse staff only access needed operations; reporting services do not have stock-editing rights by default.
- **Limiting shared fields:** the API returns only necessary fields, avoiding exposure of personal data or internal columns.
- **Auditing and operational protection:** track sensitive changes, manage connection secrets, use encrypted connections when needed, and apply least privilege to DBMS accounts.

The DBMS itself can manage permissions on connection accounts, but **application user permissions** usually still need to be checked in the service layer. Having both the website and warehouse connect to the same DBMS does not automatically make data usage secure.

### 5.2. Different Parties May See Data at Different Points in Time

Right after a transaction executes `COMMIT`, reading directly from the primary database usually observes the committed data according to the DBMS's isolation rules. However, a **read replica** or asynchronously synced reporting system can lag by seconds or longer. Therefore:

- An order confirmation screen right after checkout should rely on the result of the transaction just executed, or a source with appropriate freshness.
- Revenue reports can accept minute-level lag if users are clearly informed.
- Checking inventory before finalizing an order must rely on a source and write mechanism that guarantees correctness, not merely cached data or potentially lagging replicas.

**Backup and replication serve different roles.** Replicas can improve availability or read scaling, yet can also replicate an accidental delete. Replicas do not replace backups with tested restore capability. This is an important part of sharing and operating data long-term.

## 6. Combining the Four Problems into One Business Flow

Follow a request to **order 1 product** from the moment the customer clicks the button until the UI displays the outcome:

1. **Receive request and check permissions:** the API identifies the customer, validates input data, and checks a request identifier to prevent duplicate processing.
2. **Search:** the system looks up the product, determines the applicable selling price, and checks required rules. Data used for transaction decisions must be read or confirmed in an appropriately consistent context.
3. **Update in a transaction:** the system decrements stock using a conditional update, checks affected rows, inserts the order and line items, and then runs `COMMIT`, or `ROLLBACK` on failure.
4. **Store:** product and order records, along with key/relationship constraints, persist the outcome for later lookup.
5. **Share the result:** the API returns the order ID and status to the customer; warehouse screens or reporting systems receive the update through appropriate queries or sync mechanisms.
6. **Monitor operations:** the system logs events and metrics to spot transaction errors, slow queries, connection exhaustion, or replication lag.

An important detail: **sending a confirmation email or calling an external service is not automatically undone when a DB transaction fails**. Applications must design how external actions coordinate with `COMMIT` results (for instance, sending only after transaction success, or using the *transactional outbox* pattern in high-reliability systems).

### Translating Business Requirements into Technical Decisions

| Design question | What needs to be defined |
|---|---|
| Which data must persist long-term? | Entities, required fields, keys, retention period, backup, and recovery. |
| How do users typically search? | Query patterns, frequency, data volume, pagination, indexes, and response time targets. |
| Which changes must succeed together? | Transaction boundaries, integrity rules, error handling, and duplicate-request protection. |
| Who has read/write access, and how fresh must data be? | APIs, authentication, authorization, cross-system synchronization, and acceptable latency. |
| What are the data's structure and relationships? | Relational vs. non-relational model, normalization, schema evolution, and primary access patterns. |
| What happens when the database is overloaded or down? | Connection management, monitoring, backup/recovery plans, scalability, and service restoration. |

No single database choice fits every application. For an ordering system with strict constraints and concurrent updates, a relational DBMS supporting transactions is usually a sensible starting point. For a massive append-mostly log store for later analysis, or document data whose structure changes frequently, another data model and tool may fit better. **Selection criteria are storage requirements, query patterns, consistency needs, sharing capabilities, and real-world operational cost**, not just technology brand names.

## 7. Self-Check with Realistic Scenarios

**Scenario A – Library Borrowing System:** two students simultaneously request to borrow the last copy of a book. If both read the status as "available" before either updates it, is `if (available > 0)` in the application safe enough?

**Hint:** Not enough. Checking and changing the available count must use a concurrency-safe mechanism, and the loan record must be written in an appropriate transaction.

**Scenario B – Order Lookup:** the `orders` table has several million rows; a feature that frequently fetches a customer's 20 latest orders is slow. What is a sensible first diagnostic step?

**Hint:** Inspect the actual query and its execution plan, and check indexes covering `customer_id` along with `created_at`; do not create indexes across the board without evidence.

**Scenario C – Report Lagging by a Few Minutes:** a customer just placed an order successfully, yet the summary report does not show it immediately. Is this definitely a data-loss bug?

**Hint:** No. Distinguish a committed source transaction from read-replica or aggregation pipeline lag; verify the data source and the freshness SLA promised by the reporting feature.

## Conclusion

**Storing** answers how data is persisted and protected. **Searching** answers how the right information is retrieved and at what cost. **Updating** answers how data stays valid even amid failures or concurrent requests. **Sharing** answers who can use the data, via which paths, and with what freshness.

From these four problems, core database concepts gain a clear purpose: **tables and keys** organize data, **constraints and normalization** preserve meaning, **SQL and indexes** support querying, **transactions and concurrency control** keep mutations accurate, and **connectivity, authorization, backups, and monitoring** allow data to reliably serve multiple components.
