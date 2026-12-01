# Comparing the Same Problem Across Two Database Management Systems

## 1. Goal: Comparing Through a Real Problem

When learning multiple database management systems, simply listing syntax differences is not enough. Two statements can look nearly identical while differing in data types, transactions, collations, timezones, indexes, or post-error behavior.

A better approach is to take **one fixed business problem**, implement it on two DBMSs, and compare both the outcomes and the guarantees the application receives.

This lesson uses **PostgreSQL 15+** and **MySQL 8.0+ with InnoDB** to build a small store system. A customer places an order; each order has multiple product lines; inventory decreases when the order is confirmed.

We will compare:

- Schemas and data types.
- CRUD, JOINs, aggregations, and pagination.
- Generated IDs and upserts.
- Transactions, row locks, isolation, and deadlocks.
- Money, booleans, NULLs, Unicode, JSON, and date/time types.
- Indexes, query plans, and migrations.
- Java/JDBC, exception mapping, and integration tests.

The goal is not to crown one DBMS winner in every scenario. The goal is to prove that **the same business domain can have distinct SQL implementations, and those differences must be understood before going to production**.

## 2. Business Problem and Data Contract

The store needs to manage:

- Customers with email and display name.
- Products with unique SKU, name, and price.
- Current inventory per product.
- Orders belonging to a customer.
- Multiple product line items per order.
- Quantity and unit price recorded on each line item at order time.
- Order status and creation timestamp.
- When confirming an order, the system must deduct inventory; if stock is insufficient, the entire confirmation fails.

Invariants:

1. SKUs are unique.
2. Prices and inventory are non-negative; ordered quantity must be greater than 0.
3. Every order must reference an existing customer.
4. Every order item must reference an existing order and product.
5. `unit_price` on an order item is a snapshot at order time, never automatically mutating when catalog prices change.
6. Inventory must not be deducted when stock is insufficient.
7. Order confirmation must be atomic: status, inventory, and related writes succeed together.
8. Money uses exact decimal numbers.
9. Stored timestamps follow an explicit timezone convention.
10. Display names support Unicode; technical codes follow consistent comparison rules.

### 2.1. Relational Model

```text
customers 1 -------- n orders
orders    1 -------- n order_items
products  1 -------- n order_items
products  1 -------- 1 inventory
```

| Table | Role | Primary Key |
| --- | --- | --- |
| `customers` | Customers | `customer_id` |
| `products` | Product catalog | `product_id` |
| `inventory` | Inventory stock | `product_id` |
| `orders` | Orders | `order_id` |
| `order_items` | Order line items | `(order_id, product_id)` |

The composite key on `order_items` assumes a product appears at most once per order. If the business allows multiple lines for the same SKU with different prices or discounts, add `order_item_id` and redesign the key.

## 3. Pin Versions and Configuration Before Comparing

Never compare a modern PostgreSQL against an outdated MySQL and conclude the difference is inherent to the two engines.

PostgreSQL:

```sql
SELECT version();
SHOW server_encoding;
SHOW TimeZone;
SHOW transaction_isolation;
```

MySQL:

```sql
SELECT VERSION();
SELECT @@sql_mode;
SELECT @@character_set_server;
SELECT @@collation_server;
SELECT @@time_zone;
SELECT @@system_time_zone;
SELECT @@transaction_isolation;
```

Also record:

- PostgreSQL JDBC driver and MySQL Connector/J versions.
- Storage engine of the MySQL tables.
- Autocommit and isolation levels.
- Charset/collation at database, table, and column levels.
- JVM, session, and server timezones.
- MySQL SQL mode.
- Statistics and index configurations.

Examples assume PostgreSQL 15+ and MySQL 8.0+ using InnoDB. Certain features vary by minor version or configuration; verify against your actual environment.

## 4. Choosing Data Types by Business Meaning

| Meaning | PostgreSQL | MySQL |
| --- | --- | --- |
| Auto-increment ID | `BIGINT IDENTITY` | `BIGINT AUTO_INCREMENT` |
| Unicode string | `VARCHAR`/`TEXT` in UTF8 database | `VARCHAR`/`TEXT` with `utf8mb4` |
| Money | `NUMERIC`/`DECIMAL` | `DECIMAL` |
| Boolean | True `BOOLEAN` | `BOOLEAN` alias for `TINYINT(1)` |
| Timestamp | `TIMESTAMPTZ` or `TIMESTAMP` | `TIMESTAMP` or `DATETIME` |
| JSON | `JSON` or `JSONB` | `JSON` |
| Foreign key | `FOREIGN KEY` | `FOREIGN KEY` with InnoDB |

Similar type names do not guarantee identical semantics. PostgreSQL `BOOLEAN` is a distinct native type; MySQL `BOOLEAN` is an alias for `TINYINT(1)`. PostgreSQL `TIMESTAMPTZ` and MySQL `DATETIME` also interpret timezones differently.

Before writing DDL, settle the domain model:

- IDs are 64-bit integers.
- Prices are `BigDecimal` with defined precision and scale.
- Names and emails are Unicode text.
- Order statuses belong to a bounded vocabulary.
- `created_at` represents a UTC instant.
- Flexible metadata can use JSON, while fields requiring JOINs/constraints belong in relational columns.

## 5. PostgreSQL DDL

Create a dedicated schema:

```sql
CREATE SCHEMA shop;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(14,2) NOT NULL
        CHECK (unit_price >= 0),
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE shop.inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES shop.products(product_id),
    quantity_on_hand INTEGER NOT NULL
        CHECK (quantity_on_hand >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES shop.customers(customer_id),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'CONFIRMED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE shop.order_items (
    order_id BIGINT NOT NULL
        REFERENCES shop.orders(order_id) ON DELETE CASCADE,
    product_id BIGINT NOT NULL
        REFERENCES shop.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

### 5.1. Schemas Are Separate Namespaces

In PostgreSQL, a database contains multiple schemas. `shop.products` and `reporting.products` can share the same table name in different namespaces.

In applications, schema-qualify important tables to avoid relying on unintended `search_path` resolution.

### 5.2. Identity

`GENERATED ALWAYS AS IDENTITY` requires the database to assign values. When explicit IDs must be imported, use syntax such as `OVERRIDING SYSTEM VALUE` and restrict it to controlled import workflows.

### 5.3. Constraints

`CHECK`, `NOT NULL`, `UNIQUE`, and `FOREIGN KEY` protect invariants inside the database. Java validation remains necessary for API UX, while the database protects data against every possible writer.

## 6. MySQL DDL

Create the database with explicit charset and collation:

```sql
CREATE DATABASE shop
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;

USE shop;
```

Create tables on InnoDB:

```sql
CREATE TABLE customers (
    customer_id BIGINT NOT NULL AUTO_INCREMENT,
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customers_email (email)
) ENGINE = InnoDB;

CREATE TABLE products (
    product_id BIGINT NOT NULL AUTO_INCREMENT,
    sku VARCHAR(64) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    unit_price DECIMAL(14,2) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (product_id),
    UNIQUE KEY uq_products_sku (sku),
    CONSTRAINT ck_products_price CHECK (unit_price >= 0)
) ENGINE = InnoDB;

CREATE TABLE inventory (
    product_id BIGINT NOT NULL,
    quantity_on_hand INT NOT NULL,
    updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (product_id),
    CONSTRAINT fk_inventory_product
        FOREIGN KEY (product_id) REFERENCES products(product_id),
    CONSTRAINT ck_inventory_quantity CHECK (quantity_on_hand >= 0)
) ENGINE = InnoDB;

CREATE TABLE orders (
    order_id BIGINT NOT NULL AUTO_INCREMENT,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (order_id),
    KEY ix_orders_customer_created (customer_id, created_at),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT ck_orders_status
        CHECK (status IN ('NEW', 'CONFIRMED', 'CANCELLED'))
) ENGINE = InnoDB;

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(14,2) NOT NULL,
    PRIMARY KEY (order_id, product_id),
    CONSTRAINT fk_items_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id) ON DELETE CASCADE,
    CONSTRAINT fk_items_product
        FOREIGN KEY (product_id) REFERENCES products(product_id),
    CONSTRAINT ck_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_items_price CHECK (unit_price >= 0)
) ENGINE = InnoDB;
```

### 6.1. AUTO_INCREMENT

MySQL uses `AUTO_INCREMENT` for auto-incrementing IDs, differing from PostgreSQL's `IDENTITY` syntax.

### 6.2. InnoDB Is Essential

This workload uses transactions, foreign keys, and row-level locking. Specify `InnoDB` explicitly or verify the default storage engine. Never assume other MySQL storage engines share InnoDB semantics.

### 6.3. CHECK and Versions

MySQL versions prior to 8.0.16 do not enforce `CHECK` constraints the way 8.0.16+ does. When relying on this invariant, verify the actual version and add appropriate validation/triggers on legacy versions.

### 6.4. Database and Schema

In MySQL, `DATABASE` and `SCHEMA` are synonyms. In PostgreSQL, a database holds multiple schemas. This difference affects migrations and object qualification.

## 7. Schema Comparison

| Topic | PostgreSQL | MySQL | What to Test |
| --- | --- | --- | --- |
| ID | `IDENTITY` | `AUTO_INCREMENT` | Generated keys, explicit IDs |
| Decimal | `NUMERIC` | `DECIMAL` | Precision, scale, rounding |
| Boolean | `BOOLEAN` | `TINYINT(1)` alias | `true`/`false`/`null` mapping |
| Unicode | UTF8 server encoding | `utf8mb4` | Emoji, combining marks |
| JSON | `JSON`/`JSONB` | `JSON` | Operators and indexes |
| Date-time | `TIMESTAMPTZ`/`TIMESTAMP` | `TIMESTAMP`/`DATETIME` | Session timezone, ranges |
| Namespace | Database + schema | Database/schema synonymous | Qualified names |
| `CHECK` | Enforced | Enforced from 8.0.16+ | Version |
| Index | Default B-tree + many other types | InnoDB B-tree + supported types | Plans / workload |

Sharing the same business contract does not require sharing the exact same DDL. Maintain two dialect-specific migrations preserving identical data semantics.

## 8. Loading Sample Data

PostgreSQL:

```sql
INSERT INTO shop.customers(email, full_name)
VALUES
    ('an@example.test', 'Nguyễn An'),
    ('binh@example.test', 'Trần Bình');

INSERT INTO shop.products(sku, product_name, unit_price)
VALUES
    ('KB-001', 'Mechanical Keyboard', 1250000.00),
    ('MS-002', 'Wireless Mouse', 450000.00);

INSERT INTO shop.inventory(product_id, quantity_on_hand)
SELECT product_id,
       CASE sku
           WHEN 'KB-001' THEN 10
           WHEN 'MS-002' THEN 25
       END
FROM shop.products;
```

MySQL:

```sql
INSERT INTO customers(email, full_name)
VALUES
    ('an@example.test', 'Nguyễn An'),
    ('binh@example.test', 'Trần Bình');

INSERT INTO products(sku, product_name, unit_price)
VALUES
    ('KB-001', 'Mechanical Keyboard', 1250000.00),
    ('MS-002', 'Wireless Mouse', 450000.00);

INSERT INTO inventory(product_id, quantity_on_hand)
SELECT product_id,
       CASE sku
           WHEN 'KB-001' THEN 10
           WHEN 'MS-002' THEN 25
       END
FROM products;
```

Use identical fixture data for meaningful comparisons. Use dummy test email domains rather than real personal data.

## 9. Problem 1: Finding a Product by SKU

PostgreSQL:

```sql
SELECT product_id, sku, product_name, unit_price
FROM shop.products
WHERE sku = ?;
```

MySQL:

```sql
SELECT product_id, sku, product_name, unit_price
FROM products
WHERE sku = ?;
```

JDBC:

```java
String sql = """
    SELECT product_id, sku, product_name, unit_price
    FROM products
    WHERE sku = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, sku);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("product_id");
            String name = rs.getString("product_name");
            BigDecimal price = rs.getBigDecimal("unit_price");
        }
    }
}
```

In PostgreSQL, qualify `shop.products` unless `search_path` is explicitly managed. In MySQL, use the active database or qualify `database.products`.

Both schemas have a unique index on `sku`. Equality lookups can leverage that index when bind types and collations match. Verify with `EXPLAIN` rather than assuming.

## 10. Problem 2: Filtering Orders by Customer and Time

Requirement: fetch a customer's orders within a time range, newest first.

PostgreSQL:

```sql
SELECT order_id, status, created_at
FROM shop.orders
WHERE customer_id = ?
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at DESC, order_id DESC;
```

MySQL:

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = ?
  AND created_at >= ?
  AND created_at < ?
ORDER BY created_at DESC, order_id DESC;
```

Use the half-open interval `[start, end)` to avoid boundary bugs across differing timestamp precisions.

Suggested PostgreSQL index:

```sql
CREATE INDEX orders_customer_created_idx
ON shop.orders(customer_id, created_at DESC, order_id DESC);
```

Suggested MySQL index:

```sql
CREATE INDEX ix_orders_customer_created
ON orders(customer_id, created_at DESC, order_id DESC);
```

Support for descending index scans and optimizer choices depends on version. An older two-column index may still be helpful; measure on real workloads.

Include `order_id` in `ORDER BY` because multiple orders can share `created_at`. The tie-breaker key keeps ordering deterministic.

## 11. Problem 3: Pagination

Both PostgreSQL and MySQL support `LIMIT`/`OFFSET`:

PostgreSQL:

```sql
SELECT order_id, status, created_at
FROM shop.orders
ORDER BY created_at DESC, order_id DESC
LIMIT ? OFFSET ?;
```

MySQL:

```sql
SELECT order_id, status, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT ? OFFSET ?;
```

JDBC binds `pageSize` and `offset` using appropriate integer setters.

### 11.1. Cost of Deep Pages

With large offsets, the database still traverses and skips many rows before returning the target page. For large tables, keyset pagination is usually preferable.

### 11.2. Keyset Pagination

Suppose the previous page ended at `lastCreatedAt` and `lastOrderId`:

```sql
WHERE created_at < ?
   OR (created_at = ? AND order_id < ?)
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
```

This predicate works on both engines when columns are `NOT NULL` and types are bound accurately. If `created_at` were nullable, separate NULL ordering logic would be required; keeping order creation timestamps `NOT NULL` is cleaner.

### 11.3. Pagination and Concurrent Writes

`OFFSET` can skip or repeat rows when data mutates between requests. Keyset reduces boundary drift, though neither creates an automatic snapshot across multiple HTTP requests. Define consistency requirements before choosing.

## 12. Problem 4: Fetching Orders and Totals

Requirement: display each order with line count, total quantity, and total amount.

The query is nearly identical:

```sql
SELECT
    o.order_id,
    o.status,
    COUNT(oi.product_id) AS line_count,
    COALESCE(SUM(oi.quantity), 0) AS total_quantity,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total_amount
FROM orders o
LEFT JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.customer_id = ?
GROUP BY o.order_id, o.status
ORDER BY o.order_id DESC;
```

PostgreSQL uses `shop.orders`/`shop.order_items` or schema qualification. MySQL uses the active database or equivalent qualification.

`COUNT(oi.product_id)` returns `0` for orders with no items; `COUNT(*)` would count the left-side row and return `1` for an empty order.

Read `total_amount` with `BigDecimal`. Never convert to `double` just to compute or format money.

PostgreSQL requires non-aggregated `SELECT` columns to appear in `GROUP BY` or be functionally dependent under its rules. MySQL with `ONLY_FULL_GROUP_BY` enabled enforces similar `GROUP BY`/functional dependency checks. Never disable that mode just to let an under-grouped query run.

## 13. Problem 5: Creating an Order and Retrieving the Generated ID

PostgreSQL supports `RETURNING`:

```sql
INSERT INTO shop.orders(customer_id, status)
VALUES (?, 'NEW')
RETURNING order_id, created_at;
```

PostgreSQL JDBC:

```java
String sql = """
    INSERT INTO shop.orders(customer_id, status)
    VALUES (?, 'NEW')
    RETURNING order_id, created_at
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, customerId);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            long orderId = rs.getLong("order_id");
            OffsetDateTime createdAt =
                rs.getObject("created_at", OffsetDateTime.class);
        }
    }
}
```

MySQL commonly retrieves generated keys via JDBC:

```java
String sql = """
    INSERT INTO orders(customer_id, status)
    VALUES (?, 'NEW')
    """;

try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {

    ps.setLong(1, customerId);
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long orderId = keys.getLong(1);
        }
    }
}
```

Practical differences:

- PostgreSQL `RETURNING` can return multiple columns directly from `INSERT`/`UPDATE`/`DELETE`.
- MySQL Connector/J supports `getGeneratedKeys` for `AUTO_INCREMENT`.
- Never assume PostgreSQL `RETURNING` syntax works across all MySQL versions.
- To read default values generated on insert in MySQL, re-query by the generated key in the same connection/transaction.

Never use `SELECT MAX(order_id)`. Concurrent requests can interleave inserts and `MAX` may return another request's ID.

## 14. Problem 6: Upserting Products by SKU

Requirement: insert if the SKU does not exist; update name and price if it already exists.

PostgreSQL:

```sql
INSERT INTO shop.products(sku, product_name, unit_price, active)
VALUES (?, ?, ?, TRUE)
ON CONFLICT (sku)
DO UPDATE SET
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price;
```

MySQL:

```sql
INSERT INTO products(sku, product_name, unit_price, active)
VALUES (?, ?, ?, TRUE)
ON DUPLICATE KEY UPDATE
    product_name = ?,
    unit_price = ?;
```

MySQL JDBC re-binds values for the `UPDATE` clause:

```java
ps.setString(1, sku);
ps.setString(2, name);
ps.setBigDecimal(3, price);
ps.setString(4, name);
ps.setBigDecimal(5, price);
```

PostgreSQL lets you specify the conflict target `(sku)` explicitly and reference the proposed row via `EXCLUDED`.

MySQL `ON DUPLICATE KEY UPDATE` triggers on a conflict against any unique key or primary key; the syntax does not target a single named constraint the same way. If a table has multiple unique keys, know which key can trigger the update.

Older MySQL examples use `VALUES(column)` inside the update clause; that syntax is deprecated as of MySQL 8.0.20. Use version-appropriate row aliases or bind update values explicitly as shown above.

Upserts do not automatically make every business operation idempotent. If an update increments inventory by 1, a retry will add 1 twice. Use request IDs / idempotency keys for operations with cumulative side effects.

## 15. Problem 7: Conditional Inventory Update

Requirement: deduct the requested quantity only if current stock is sufficient.

The `UPDATE` statement is identical:

```sql
UPDATE inventory
SET quantity_on_hand = quantity_on_hand - ?,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = ?
  AND quantity_on_hand >= ?;
```

JDBC:

```java
ps.setInt(1, requestedQuantity);
ps.setLong(2, productId);
ps.setInt(3, requestedQuantity);

int changed = ps.executeUpdate();

if (changed != 1) {
    throw new InsufficientInventoryException(productId);
}
```

### 15.1. Why Put the Predicate Inside UPDATE?

Naive read-then-write pattern:

1. `SELECT` quantity.
2. Java sees sufficient stock.
3. Another transaction also reads sufficient stock.
4. Both deduct inventory.

A conditional `UPDATE` evaluates the predicate and applies the change in one statement. The database coordinates locking so both transactions cannot deduct beyond available stock under engine semantics.

### 15.2. One Atomic Statement Is Not Enough for the Whole Workflow

A single inventory `UPDATE` is atomic on its own, yet confirming an order involves checking the order, updating order status, and handling multiple products. Wrap the entire workflow in a transaction.

## 16. Problem 8: Confirming an Order in One Transaction

Workflow:

1. Start transaction.
2. Read order lines.
3. Conditionally deduct inventory for each product.
4. If any line lacks stock, roll back.
5. Update order status to `CONFIRMED`.
6. Commit.

Java/JDBC pseudocode:

```java
connection.setAutoCommit(false);

try {
    List<OrderLine> lines = loadOrderLines(connection, orderId);

    if (lines.isEmpty()) {
        throw new IllegalStateException("Order has no items");
    }

    for (OrderLine line : lines) {
        int changed = decrementInventory(
            connection,
            line.productId(),
            line.quantity()
        );

        if (changed != 1) {
            throw new InsufficientInventoryException(line.productId());
        }
    }

    int changed = confirmOrder(connection, orderId);

    if (changed != 1) {
        throw new IllegalStateException("Order cannot be confirmed");
    }

    connection.commit();
} catch (Exception ex) {
    connection.rollback();
    throw ex;
}
```

This is illustrative pseudocode. Production code must handle `SQLException`, transaction managers, restoring autocommit per connection ownership, and classifying retryable errors.

### 16.1. Preventing Double Confirmation of the Same Order

You can lock the order row:

```sql
SELECT order_id, status
FROM orders
WHERE order_id = ?
FOR UPDATE;
```

After acquiring the lock, verify `status` is `NEW`. Both PostgreSQL and InnoDB support locking reads inside transactions.

A complementary option is a conditional update:

```sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = ?
  AND status = 'NEW';
```

Verify the update count equals 1.

### 16.2. Lock Ordering and Deadlocks

If two orders contain the same products in opposite order, one transaction might lock product A then B while the other locks B then A, causing a deadlock.

Reduce risk by processing products in ascending `product_id` order, keeping transactions short, and retrying the entire transaction on deadlock errors.

## 17. Isolation Levels: Same Name Does Not Mean Identical Behavior

PostgreSQL and MySQL InnoDB both offer `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`. Yet their actual semantics and defaults differ.

- PostgreSQL defaults to `READ COMMITTED`.
- MySQL InnoDB defaults to `REPEATABLE READ`.
- Server or session configurations can change defaults.
- Locking reads and consistent reads do not necessarily observe the same snapshot.

### 17.1. PostgreSQL READ COMMITTED

Each statement inside a transaction sees a fresh snapshot as of statement start. Two consecutive `SELECT`s can observe rows committed in between by another transaction.

### 17.2. PostgreSQL REPEATABLE READ

Uses a stable snapshot for the entire transaction per PostgreSQL semantics. Write conflicts can trigger serialization failures.

### 17.3. MySQL InnoDB REPEATABLE READ

Standard consistent reads in a transaction use a snapshot per InnoDB rules. Locking reads such as `SELECT ... FOR UPDATE` follow different semantics and may acquire record, gap, or next-key locks.

### 17.4. Test Each Read Type Separately

Test independently:

- Plain `SELECT`.
- `SELECT FOR UPDATE`.
- Predicated `UPDATE`.
- Range scans.
- Inserts into locked ranges.
- Two transactions updating the same row.

Never match isolation level names and assume both engines behave identically.

## 18. Locking Reads: SELECT FOR UPDATE

PostgreSQL:

```sql
BEGIN;

SELECT quantity_on_hand
FROM shop.inventory
WHERE product_id = ?
FOR UPDATE;

-- Validate and update within the same transaction

COMMIT;
```

MySQL InnoDB:

```sql
START TRANSACTION;

SELECT quantity_on_hand
FROM inventory
WHERE product_id = ?
FOR UPDATE;

-- Validate and update within the same transaction

COMMIT;
```

Row locks are typically held until `COMMIT`/`ROLLBACK`. Never acquire locks and then call external APIs or wait for user input while the transaction stays open.

Lock scope can differ. InnoDB may use record locks, gap locks, or next-key locks depending on isolation, indexes, and predicates. PostgreSQL uses row-level lock modes and MVCC. Execution plans influence which rows get locked or waited on.

If `WHERE` lacks a supporting index, the engine may scan many rows and cause broader lock contention than expected. Indexes are part of concurrency design.

## 19. Deadlocks and Retries

A deadlock occurs when transactions wait on each other in a cycle. The database typically detects the cycle and aborts one transaction as the victim.

- PostgreSQL `SQLSTATE` `40P01`: deadlock detected.
- PostgreSQL `SQLSTATE` `40001`: serialization failure.
- MySQL/InnoDB commonly returns error `1213` for deadlock and `1205` for lock wait timeout; check `SQLState` and driver mappings.

### 19.1. Retry the Entire Transaction

When a transaction rolls back due to deadlock, start a brand-new transaction and re-run the entire workflow. Never resume from just the failed statement as if prior steps were still intact.

### 19.2. Retry Only Appropriate Errors

Never retry validation errors, foreign key violations, or insufficient inventory. Those require changing input or business state.

### 19.3. Idempotency When Responses Are Lost

If a client cannot tell whether `COMMIT` succeeded due to a dropped connection, retrying could create a duplicate order. Use a unique request ID / idempotency key with a unique constraint to look up committed outcomes.

## 20. Problem 9: NULL and Optional Filters

Requirement: filter customers by email, where email filter may be omitted.

Clarify what null means:

- Filter omitted: skip the email predicate.
- Find customers with no email: use `IS NULL`.
- Empty string: a distinct value if the DBMS distinguishes it from NULL.

Both PostgreSQL and MySQL follow SQL NULL semantics: `email = NULL` never matches rows where `email` is NULL.

Optional filter pattern:

```sql
WHERE (? IS NULL OR email = ?)
```

Binding `NULL` to both placeholders makes the first branch TRUE, disabling the filter. Binding an email makes the first branch FALSE and compares the second. Verify placeholder type inference and query plans on your target driver and DBMS.

Explicitly querying NULLs:

```sql
WHERE email IS NULL
```

Never bind `NULL` into `email = ?` expecting the same behavior.

PostgreSQL and MySQL both distinguish empty strings from SQL NULL. Traditional Oracle SQL follows different rules; do not generalize from these two engines.

## 21. Problem 10: Date/Time and Timezones

Orders need `created_at` representing an instant.

PostgreSQL:

```sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
```

MySQL:

```sql
created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
```

### 21.1. PostgreSQL TIMESTAMPTZ

PostgreSQL stores instants and formats output according to the session `TimeZone`. It does not store the original timezone name/offset as a property of the value.

### 21.2. MySQL TIMESTAMP

MySQL `TIMESTAMP` converts between session timezone and UTC on write/read per server rules. Display depends on session `time_zone`. Supported date ranges for `TIMESTAMP` are bounded by version.

### 21.3. MySQL DATETIME

`DATETIME` stores calendar/clock components without timezone conversion like `TIMESTAMP`. If using `DATETIME` to store UTC, the application must enforce UTC consistently and never interpret values as local time.

### 21.4. JDBC Mapping

For PostgreSQL `TIMESTAMPTZ`, `OffsetDateTime` is generally an appropriate driver mapping.

For MySQL Connector/J, check `Timestamp`, `LocalDateTime`, `OffsetDateTime`, `serverTimezone`, and driver properties for your exact version. Never assume both drivers map every `java.time` type identically.

### 21.5. Testing Timezones

Insert a fixed instant, such as `2026-11-14T02:00:00Z`, and read it back under both `UTC` and `Asia/Ho_Chi_Minh` session timezones. Compare instants per contract. Test midnight boundaries, microsecond precision, and DST transitions if serving DST regions.

## 22. Problem 11: Booleans

PostgreSQL has a true `BOOLEAN` type:

```sql
active BOOLEAN NOT NULL DEFAULT TRUE
```

MySQL `BOOLEAN` is an alias for `TINYINT(1)`. Values are typically `0`/`1`, yet `TINYINT(1)` does not automatically constrain values strictly to `0` and `1`.

JDBC uses `setBoolean`/`getBoolean` once mapping is verified. For nullable columns, primitive `boolean` cannot represent SQL NULL; use `wasNull` or the `Boolean` wrapper.

Never bind strings `"true"`/`"false"` as `VARCHAR` for boolean columns. Use typed setters.

## 23. Problem 12: JSON Metadata for Orders

Sample metadata:

```json
{
  "channel": "mobile",
  "campaign": "summer",
  "gift": true
}
```

PostgreSQL:

```sql
ALTER TABLE shop.orders
ADD COLUMN metadata JSONB;
```

MySQL:

```sql
ALTER TABLE orders
ADD COLUMN metadata JSON;
```

### 23.1. PostgreSQL JSONB

`JSONB` stores decomposed binary JSON optimized for operations and indexing; it does not preserve raw whitespace or original key order like plain JSON text.

```sql
SELECT order_id
FROM shop.orders
WHERE metadata ->> 'channel' = 'mobile';
```

### 23.2. MySQL JSON

MySQL provides a native `JSON` type that validates JSON on write and exposes JSON functions:

```sql
SELECT order_id
FROM orders
WHERE JSON_UNQUOTE(JSON_EXTRACT(metadata, '$.channel')) = 'mobile';
```

### 23.3. Indexing JSON

PostgreSQL offers GIN indexes for broad `JSONB` queries and expression indexes for specific keys. MySQL typically uses generated columns or functional indexes on JSON expressions depending on version and query.

Do not copy PostgreSQL JSON indexes verbatim to MySQL. Design indexes around actual operators and queries.

If a field is frequently joined, filtered, sorted, constrained unique, or governed by business rules, make it a dedicated relational column. JSON fits flexible metadata, not replacing relational schemas for everything.

## 24. Problem 13: Creating Indexes and Reading Query Plans

Query to optimize:

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = ?
  AND created_at >= ?
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Suggested composite index:

```sql
CREATE INDEX ix_orders_customer_created
ON orders(customer_id, created_at DESC, order_id DESC);
```

PostgreSQL requires table qualification:

```sql
CREATE INDEX orders_customer_created_idx
ON shop.orders(customer_id, created_at DESC, order_id DESC);
```

### 24.1. PostgreSQL EXPLAIN

```sql
EXPLAIN
SELECT order_id, status, created_at
FROM shop.orders
WHERE customer_id = 10
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+00'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` executes the query to measure actual timing and row counts. Never run it casually on write statements without understanding side effects; DML actually modifies data unless safely rolled back.

### 24.2. MySQL EXPLAIN

```sql
EXPLAIN
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 10
  AND created_at >= '2026-01-01 00:00:00'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

MySQL 8.0.18+ provides `EXPLAIN ANALYZE` for supported queries, executing the `SELECT` and reporting runtime statistics in MySQL format.

### 24.3. What to Compare?

- Estimated rows vs. actual rows.
- Selected index.
- Rows examined.
- Sort / filesort operations.
- Residual filters.
- Loop counts.
- I/O and elapsed time.
- Index-only / covering access where applicable.

On a 100-row table, a full scan can beat an index scan. Use representative data volumes and distributions, update statistics, and then compare.

## 25. Composite Indexes and Column Order

Index `(customer_id, created_at)` is typically effective when filtering `customer_id` plus a `created_at` range. Index `(created_at, customer_id)` may not serve that same workload efficiently.

### 25.1. Leftmost Prefix in MySQL

MySQL B-tree composite indexes generally work along leftmost prefixes. Index `(a,b,c)` serves predicates starting with `a` or `a, b`, but does not automatically optimize queries filtering only `c`.

### 25.2. PostgreSQL Multicolumn Indexes

PostgreSQL B-tree multicolumn indexes also perform best when leading columns are constrained. While the planner has bitmap/index scan options, column order still matters.

### 25.3. PostgreSQL Partial Indexes

PostgreSQL supports partial indexes:

```sql
CREATE INDEX orders_new_customer_idx
ON shop.orders(customer_id, created_at)
WHERE status = 'NEW';
```

MySQL lacks partial indexes with the same general syntax/feature set. Consider generated columns, composite indexes, or alternative designs.

### 25.4. Indexes Add Write Overhead

Every index consumes storage and slows `INSERT`/`UPDATE`/`DELETE`. Never index every column merely because someone might filter on it.

## 26. DDL and Migrations: Differences with Direct Operational Impact

PostgreSQL supports transactional DDL for many common schema operations:

```sql
BEGIN;

ALTER TABLE shop.products
ADD COLUMN description TEXT;

ROLLBACK;
```

Normally, the added column is cleanly rolled back.

In MySQL, many DDL statements trigger an implicit commit. MySQL 8.0 introduced atomic DDL for many supported statements, yet that does not make `ALTER TABLE` roll back inside a user transaction.

### 26.1. Migration Runners Do Not Erase Engine Differences

A migration framework may wrap scripts in a transaction, yet MySQL server still implicitly commits on corresponding DDL statements.

### 26.2. Separate Migrations by Dialect

- PostgreSQL: most DDL is transactional; `CREATE INDEX CONCURRENTLY` is an exception that cannot run inside a transaction block.
- MySQL: DDL causes implicit commits; check algorithm/lock clauses, version, and recovery state on partial failures.

### 26.3. Recovery

If a MySQL migration runs `ALTER TABLE` and then fails on an index step, inspect the actual schema state before re-running. Never assume a rollback removed the column.

## 27. Namespaces, Quoting, and Identifiers

PostgreSQL:

```sql
SELECT *
FROM shop.products;
```

MySQL:

```sql
SELECT *
FROM shop.products;
```

The syntax looks identical, yet namespace meaning differs: in PostgreSQL `shop` is a schema inside a database; in MySQL `shop` is the selected database/schema.

PostgreSQL quotes identifiers with double quotes:

```sql
SELECT "productName"
FROM shop.products;
```

MySQL uses backticks:

```sql
SELECT `productName`
FROM products;
```

MySQL can accept double quotes for identifiers when `ANSI_QUOTES` is enabled; never assume that is the default.

Use lowercase ASCII `snake_case` for schemas, tables, and columns. Avoid accented characters, spaces, reserved keywords, or mixed-case identifiers requiring constant quoting.

`PreparedStatement` binds values, not identifiers. Dynamic table/column selection requires a fixed code allowlist and dialect-appropriate quoting.

## 28. MySQL SQL Mode and Strictness

SQL mode governs data handling and syntax strictness—for example `ONLY_FULL_GROUP_BY`, strict mode, and `ANSI_QUOTES`.

```sql
SELECT @@sql_mode;
```

Never rely on a permissive local developer mode when production enforces strict mode.

If an insert fails due to overly long strings or bad types, fix validation, schema, or inputs rather than relaxing SQL mode to let the database silently truncate or coerce values.

PostgreSQL enforces strict typing and constraints natively without an equivalent global `sql_mode` toggle.

## 29. JDBC: Shared API, Separate SQL Dialect

Java can use the same JDBC API patterns across both DBMSs:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT product_id, product_name, unit_price FROM products WHERE sku = ?")) {

    ps.setString(1, sku);

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            long id = rs.getLong("product_id");
            String name = rs.getString("product_name");
            BigDecimal price = rs.getBigDecimal("unit_price");
        }
    }
}
```

However, connection URLs, drivers, schema qualification, and dialect queries differ.

PostgreSQL JDBC URL:

```text
jdbc:postgresql://localhost:5432/shopdb
```

MySQL Connector/J URL:

```text
jdbc:mysql://localhost:3306/shop
```

Configure timezone, TLS, credentials, and pool settings per environment; never hardcode passwords in source code.

### 29.1. Money Types

Use `BigDecimal` and `setBigDecimal` for `NUMERIC`/`DECIMAL`. Read with `getBigDecimal`. Never use `double` for prices or totals.

### 29.2. Temporal Types

Use `OffsetDateTime`/`Instant` per domain contract, writing dialect mappers if driver/DBMS behaviors differ. Never let the host machine's default timezone dictate business logic.

### 29.3. Booleans

Use `setBoolean`/`getBoolean` after verifying mappings. Nullable columns require the `Boolean` wrapper or `wasNull`.

### 29.4. Generated Keys

PostgreSQL can use `RETURNING`. MySQL typically uses `Statement.RETURN_GENERATED_KEYS` and `getGeneratedKeys`.

### 29.5. Exception Mapping

Both drivers throw `SQLException`, though `SQLState`, vendor error codes, and messages differ. Map constraint violations, deadlocks, and connection errors by structured error category; avoid parsing human-readable message text as a contract.

## 30. Repository Pattern and Dialect Boundaries

Do not scatter database `if` branches across business services. Extract an interface:

```java
interface OrderRepository {
    long createOrder(long customerId);
    List<OrderSummary> findOrders(long customerId);
    boolean reserveInventory(long productId, int quantity);
}
```

Two implementations:

- `PostgresOrderRepository`: `RETURNING`, schema qualification, and PostgreSQL idioms where beneficial.
- `MySqlOrderRepository`: generated keys, database qualification, and MySQL syntax.

Business services call only the interface and manage transactions through an appropriate abstraction.

### 30.1. When Can SQL Be Shared?

Basic CRUD, filters, JOINs, and most transactional DML can share SQL if schemas and types align.

### 30.2. When Should Dialects Be Separated?

- Upserts.
- Generated key retrieval.
- JSON operators and indexing.
- DDL and migrations.
- Date/time functions.
- Locking / optimizer hints.
- Full-text search.
- Specialized indexes.
- Complex pagination.

### 30.3. Avoid Premature Abstraction

Forcing every SQL feature behind one lowest-common-denominator interface hides crucial differences. Separate by use case and isolate dialect-specific SQL where it can be thoroughly tested.

## 31. Testing the Same Contract Across Both Databases

Both implementations must pass the exact same test cases and fixture data.

Behaviors to verify:

- Creating an order for an existing customer.
- Rejecting a nonexistent customer.
- Exact decimal persistence.
- Half-open timestamp range filtering.
- Preventing inventory overselling.
- Rolling back when order confirmation fails mid-way.
- Retrieving generated IDs accurately.
- Upserting SKUs per contract.
- Lossless Unicode round-trips.

Use an abstract contract test class or test factory to run identical assertions against both repositories.

### 31.1. Running Against Real Databases

- PostgreSQL container + PostgreSQL JDBC driver.
- MySQL container + MySQL Connector/J.
- Identical seed data.
- Identical business assertions.
- Explicit timezone and isolation assumptions.
- Pinned versions in CI.

Mocked JDBC confirms setter calls yet cannot simulate SQL dialects, locking, transactions, collations, or query plans.

### 31.2. Concurrency Tests

Launch two concurrent transactions ordering nearly depleted stock. Assert total successful ordered quantity never exceeds initial inventory.

Use barriers or latches to synchronize contention deterministically; never use random `sleep` calls for synchronization.

## 32. Test Case: Preventing Overselling

Suppose 5 units remain. Two concurrent requests each try to buy 4.

Valid outcomes:

- One request succeeds and one fails; or
- One completes first, the second sees 1 unit left and fails.

Invalid outcome: both succeed, leaving negative inventory or 8 ordered units.

SQL:

```sql
UPDATE inventory
SET quantity_on_hand = quantity_on_hand - 4
WHERE product_id = 1
  AND quantity_on_hand >= 4;
```

Each transaction checks the affected row count. Only one can decrement 5 down to 1; after waiting, the other fails the predicate.

Also test rollback: if inventory decremented yet updating order status failed, rollback must restore inventory within the same transaction.

Record wait times, deadlocks, and timeouts. A complete test checks not only that final stock is non-negative, but also how the application handles retries and failed requests.

## 33. Test Case: Exact Money Math

Create a product priced at `0.10` with quantity `3`:

```sql
SELECT unit_price * 3
FROM products
WHERE sku = 'TEST-DECIMAL';
```

Expected result is `0.30` under `NUMERIC`/`DECIMAL`.

Java:

```java
BigDecimal expected = new BigDecimal("0.30");
BigDecimal actual = rs.getBigDecimal(1);

assertEquals(0, expected.compareTo(actual));
```

Use `compareTo` for numeric equality when scale might vary. If exact scale is part of the contract, assert `actual.scale()` explicitly too.

## 34. Test Case: Unicode and Collations

Seed two values:

- `Nguyễn An`
- `Nguyen An`

Test independently:

- Exact round-trip preservation.
- Equality under the configured collation.
- Accent-insensitive search per product policy.
- Whether a unique constraint accepts or rejects both.
- Locale-based `ORDER BY`.
- JDBC retrieval with zero mojibake.

Never expect PostgreSQL and MySQL to share identical equality or sort rules merely because both columns are `VARCHAR`. Specify charsets, collations, and expected semantics explicitly.

## 35. Test Case: NULL and Empty Strings

Exercise these inputs:

| Input | Meaning to Verify |
| --- | --- |
| Java `null` | SQL `NULL` |
| Empty string | Empty string value |
| Single space | Whitespace string |
| String `"NULL"` | Literal text |
| Unicode text | Text value |
| NFD string | Decomposed Unicode form |

PostgreSQL and MySQL both distinguish empty strings from `NULL`. Test the contract so the application never conflates them.

## 36. Test Case: Date/Time

Use a fixed instant such as `2026-11-14T02:00:00Z`, then:

1. Insert from Java.
2. Read under a `UTC` session timezone.
3. Read under an `Asia/Ho_Chi_Minh` session timezone.
4. Compare instants per contract.
5. Verify `[start, end)` boundary queries.
6. Test microsecond precision and driver rounding/truncation.

PostgreSQL `TIMESTAMPTZ` and MySQL `TIMESTAMP`/`DATETIME` cannot be treated as drop-in equivalents. Test both session timezones and driver configuration.

## 37. Test Case: Upsert and Retries

Send the same SKU twice with the same payload:

- First call inserts.
- Second call updates per contract.

Verify a single row exists with the right values.

Then test retried requests with cumulative side effects, such as incrementing inventory or creating orders. `UPSERT` on a unique key does not replace idempotency keys for operations susceptible to retries.

## 38. Test Case: Errors and Constraints

Intentionally trigger errors in a test database:

- Insert duplicate email.
- Insert order referencing nonexistent customer.
- Insert negative quantity.
- Insert negative price.
- Update inventory with insufficient stock.
- Insert `NULL` into `NOT NULL`.

Record:

- `SQLState`.
- Vendor error code.
- Constraint name if exposed by the driver.
- Whether the transaction remains usable.
- Whether full transaction rollback is required.
- Whether the error is retryable.

Never assert full localized error message strings, as wording varies across versions and locales.

## 39. Comparison Matrix by Task

| Task | PostgreSQL | MySQL 8.0+/InnoDB | What to Test |
| --- | --- | --- | --- |
| Generate ID | `IDENTITY` | `AUTO_INCREMENT` | Generated keys |
| Find SKU | Equality + schema | Equality + database | Collation / index |
| Order total | `NUMERIC` | `DECIMAL` | `BigDecimal` / scale |
| Boolean | `BOOLEAN` | `TINYINT(1)` alias | Null / mapping |
| Timestamp | `TIMESTAMPTZ` | `TIMESTAMP`/`DATETIME` | Timezone / precision |
| JSON | `JSONB`/`JSON` | `JSON` | Operators / indexes |
| Upsert | `ON CONFLICT` | `ON DUPLICATE KEY UPDATE` | Conflict targets |
| Fetch insert ID | `RETURNING` | `getGeneratedKeys` | JDBC driver |
| Lock row | `FOR UPDATE` | `FOR UPDATE` | Isolation / lock scope |
| DDL rollback | Many DDLs transactional | Many DDLs implicit commit | Migration recovery |
| Unicode | `UTF8` + collation | `utf8mb4` + collation | Equality / sorting |
| Partial index | Supported | No general equivalent syntax/feature | Alternative design |
| Namespace | Database/schema | Database/schema synonymous | Qualified names |

## 40. End-to-End Hands-on Workflow

1. Record exact DBMS, version, and driver.
2. Write down the business contract and invariants.
3. Choose data types by semantic meaning.
4. Write separate DDL for each DBMS.
5. Load identical fixtures.
6. Write queries with identical expected outputs.
7. Bind parameters via JDBC.
8. Test `NULL`, Unicode, decimals, and timestamps.
9. Test transactions and two concurrent requests.
10. Add indexes driven by workload.
11. Compare `EXPLAIN` / query plans.
12. Test migrations and failure recovery in test databases.
13. Run the shared contract test suite against both engines.
14. Document differences kept inside the dialect layer.

Experimental comparison log:

| Item | PostgreSQL | MySQL | Conclusion |
| --- | --- | --- | --- |
| Version | Fill in when running | Fill in when running | Reproducible |
| DDL | Observed result | Observed result | Dialect |
| Transactions | Observed result | Observed result | Atomicity |
| Unicode | Observed result | Observed result | Charset/collation |
| Query plan | Observed result | Observed result | Indexes/optimizer |
| JDBC mapping | Observed result | Observed result | Driver |
| Concurrency | Observed result | Observed result | Locks/isolation |

Never fabricate benchmark numbers. Measure on identical hardware, identical data, and identical workloads with documented configurations.

## 41. Mistakes When Comparing Two DBMSs

**Comparing syntax without comparing semantics.** Two SQL queries can look alike while differing in timezone, collation, `NULL`, or transaction behavior.

**Sharing identical DDL across both.** Keep the same logical contract while allowing dialect-specific migrations for identity, JSON, namespaces, and timestamps.

**Testing only happy paths.** Test constraint violations, deadlocks, rollbacks, Unicode normalization, `NULL`s, and dropped connections after commit.

**Drawing performance conclusions from tiny datasets.** Indexes are often skipped on a few dozen rows. Use representative volumes and distributions.

**Assuming one transaction wraps all DDL everywhere.** PostgreSQL and MySQL differ on transactional DDL vs. implicit commits. Migration runners do not erase that difference.

**Leaking dialect differences into service layers.** Business services should stay free of scattered SQL dialects. Isolate repositories and dialects cleanly.

**Testing only one driver.** JDBC provides a common API, yet mappings, generated keys, timezones, and error codes vary by driver and version.

## 42. When to Pick One DBMS vs. Supporting Both

Choose a database based on product requirements and operational maturity:

- Team skills and ecosystem.
- Query patterns and required extensions.
- Read/write workload and concurrency profile.
- HA, backup, replication, and recovery needs.
- Operations, monitoring, and migration tooling.
- Hosting and licensing costs.
- Cloud platform and tooling integrations.
- Portability requirements and future strategy.

When deploying a single DBMS, tailoring to that engine's semantics is simpler.

If a product must support both DBMSs, define a shared contract, isolate dialect-specific implementations, and run contract/integration tests against both. Never force every feature into portable SQL if doing so sacrifices correctness or performance.

## 43. Checklist Before Concluding Two DBMSs Behave Equivalently

- [ ] Identical schema contract and business constraints.
- [ ] Identical fixture data and expected outputs.
- [ ] Exact monetary types and `BigDecimal` mapping.
- [ ] Booleans and `NULL`s preserve exact meaning.
- [ ] Timezones and precisions defined and tested.
- [ ] Charset/collation and Unicode behavior tested.
- [ ] Generated keys retrieved safely.
- [ ] Upserts cause no unintended side effects on retries.
- [ ] Transactions roll back the entire unit of work on failure.
- [ ] Concurrency tests prevent overselling and double confirmation.
- [ ] Isolation levels and lock behaviors verified.
- [ ] Indexes and query plans measured on representative data.
- [ ] Migration recovery accounts for transactional DDL vs. implicit commits.
- [ ] JDBC drivers and versions pinned and tested.
- [ ] `SQLState`/vendor error codes mapped intentionally.
- [ ] No reliance on features unsupported in production versions.

## 44. Practice Exercises with Solutions

Exercises reuse the store problem. Run in dedicated test databases and record exact versions/drivers.

### Exercise 1. Creating the `products` Table on Both DBMSs

**Task:** Auto-incrementing product ID, unique SKU, non-negative price.

**Answer:** PostgreSQL uses `IDENTITY` and `NUMERIC`; MySQL uses `AUTO_INCREMENT`, `DECIMAL`, `InnoDB`, and `CHECK` on versions that enforce `CHECK`.

### Exercise 2. Why Does MySQL Need InnoDB?

**Answer:** The workload uses transactions, foreign keys, and row-level locking. Do not assume other storage engines offer equivalent semantics.

### Exercise 3. Finding SKU via PreparedStatement

**Answer:** Both use `WHERE sku = ?` and `setString(1, sku)`. Table/schema qualification depends on the DBMS.

### Exercise 4. Calculating Order Totals

**Answer:** Use `SUM(quantity * unit_price)` and read with `BigDecimal`. Use `LEFT JOIN` if orders with zero lines must appear.

### Exercise 5. Why Use `DECIMAL`/`NUMERIC` for Money?

**Answer:** Both store exact base-10 decimals at defined precision/scale; `float`/`double` suffer binary floating-point rounding errors.

### Exercise 6. Fetching Inserted IDs in PostgreSQL

**Answer:** Use `INSERT ... RETURNING order_id` and read from the `ResultSet`.

### Exercise 7. Fetching Inserted IDs in MySQL JDBC

**Answer:** Prepare the statement with `Statement.RETURN_GENERATED_KEYS`, call `executeUpdate`, then read `getGeneratedKeys`.

### Exercise 8. Why Not Use `SELECT MAX(order_id)`?

**Answer:** Concurrent transactions can interleave inserts; `MAX` may return another request's ID.

### Exercise 9. Upserting by SKU in PostgreSQL

**Answer:** `ON CONFLICT (sku) DO UPDATE`, referencing proposed values via `EXCLUDED`.

### Exercise 10. Upserting by SKU in MySQL

**Answer:** `ON DUPLICATE KEY UPDATE`. MySQL triggers on any unique/primary key conflict rather than naming a conflict target the PostgreSQL way.

### Exercise 11. Preventing Overselling

**Answer:** Update inventory conditioned on `quantity_on_hand >= requested`, check affected row count, and execute inside the order-confirmation transaction.

### Exercise 12. Why Is Separate `SELECT` Then `UPDATE` Risky?

**Answer:** Two transactions can both read sufficient stock before either deducts it. Use locking reads or conditional atomic updates.

### Exercise 13. Two Transactions Confirming the Same Order

**Answer:** Lock the order row via `SELECT FOR UPDATE` or run a conditional `UPDATE` checking `status = 'NEW'`; assert affected row count so only one transition succeeds.

### Exercise 14. Do PostgreSQL and MySQL Share the Same Default Isolation?

**Answer:** No. PostgreSQL defaults to `READ COMMITTED`; InnoDB defaults to `REPEATABLE READ`. Configuration can change defaults.

### Exercise 15. How Should Deadlocks Be Retried?

**Answer:** Roll back and re-run the entire transaction with bounded retries and backoff. Never re-run only the failing statement.

### Exercise 16. Does MySQL DDL Roll Back Like PostgreSQL?

**Answer:** Many MySQL DDL statements trigger implicit commits. Atomic DDL does not equal transactional DDL. Design separate migrations and inspect state after failures.

### Exercise 17. Does PostgreSQL `TIMESTAMPTZ` Store a Timezone Name?

**Answer:** No. It stores an instant; session timezone controls display formatting. Store a separate zone ID if the business requires preserving the original zone.

### Exercise 18. How Do MySQL `TIMESTAMP` and `DATETIME` Differ?

**Answer:** `TIMESTAMP` converts using session timezone on write/read; `DATETIME` stores calendar/clock fields without automatic timezone conversion.

### Exercise 19. Is MySQL `BOOLEAN` a Distinct Native Type Like PostgreSQL?

**Answer:** No. `BOOLEAN` is an alias for `TINYINT(1)`. Add validation or constraints if only `0`/`1` are allowed.

### Exercise 20. Is `utf8mb4` Required for Emoji in MySQL?

**Answer:** Yes, `utf8mb4` covers full Unicode code points outside the BMP; `utf8mb3` is insufficient.

### Exercise 21. Are PostgreSQL `JSONB` and MySQL `JSON` Identical?

**Answer:** No. Storage formats, operators, indexing, and query syntax differ; isolate JSON queries inside dialect repositories.

### Exercise 22. Do Identical Indexes Produce Identical Query Plans?

**Answer:** No. Optimizers, statistics, data distributions, and implementations differ. Compare `EXPLAIN` under matching workloads.

### Exercise 23. Why Must MySQL Composite Indexes Consider Leftmost Prefixes?

**Answer:** B-tree composite indexes generally serve predicates matching leading leftmost columns; column order must match query patterns.

### Exercise 24. PostgreSQL Has Partial Indexes; Does MySQL Have the Same Syntax?

**Answer:** No general partial index with matching syntax/features; consider composite indexes, generated columns, or alternative designs.

### Exercise 25. Can Basic CRUD Share the Same SQL?

**Answer:** Many queries can be shared, whereas schema qualification, generated keys, upserts, JSON, DDL, and date functions often need dialect implementations.

### Exercise 26. Why Not Disable `ONLY_FULL_GROUP_BY`?

**Answer:** It catches nondeterministic `GROUP BY` queries. Fix the query to aggregate/group properly rather than relaxing SQL mode to hide bugs.

### Exercise 27. How Should a Contract Test Suite Run on Both DBMSs?

**Answer:** Use identical fixtures and business assertions, backed by separate databases/containers and drivers per engine, recording exact versions and configs.

### Exercise 28. Why Do Concurrency Tests Need Barriers or Latches?

**Answer:** To force two transactions to overlap deterministically. Arbitrary sleeps cannot reliably reproduce race conditions.

### Exercise 29. If a Client Loses Connection Right After `COMMIT`, Should It Immediately Retry Inserting the Order?

**Answer:** Never retry blindly. Use an idempotency key / operation ID and check committed state before re-creating anything.

### Exercise 30. What Conditions Allow Concluding Two Databases Are Business-Equivalent?

**Answer:** Identical contract, identical outcomes and constraints, verified transactions and concurrency, accurate type mappings, clear migration recovery, and integration tests passing on exact target versions/drivers.

## 45. Conclusion

Comparing two database management systems must start from the same problem and the same business contract. In our store example, both PostgreSQL and MySQL can manage customers, products, orders, line items, and inventory, yet ID generation, namespaces, booleans, JSON, timestamps, upserts, generated keys, and DDL transactions all differ.

Practices to keep:

- Design the contract and invariants before writing DDL.
- Keep schemas semantically equivalent while allowing dialect-specific migrations.
- Use `NUMERIC`/`DECIMAL` and `BigDecimal` for money.
- Choose timestamp types by timezone semantics; test with real drivers and sessions.
- Use conditional `UPDATE`s or locks inside transactions to guard inventory.
- Understand default isolation levels and deadlock behavior instead of assuming engines match.
- Use `RETURNING` in PostgreSQL and `getGeneratedKeys` in MySQL.
- Write upserts in each engine's syntax and add idempotency for retries.
- Measure query plans on representative data instead of inferring performance from syntax.
- Run identical contract tests on both DBMSs and verify migration failure recovery.

**A meaningful comparison answers one core question: given identical inputs and initial state, do both DBMSs guarantee identical business outcomes across success, failure, and concurrent contention?** Only when proven through schemas, queries, transactions, execution plans, and integration tests can you choose a database or support multiple engines with confidence.
