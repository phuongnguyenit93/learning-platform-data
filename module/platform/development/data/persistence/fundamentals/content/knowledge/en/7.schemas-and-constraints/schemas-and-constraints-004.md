# Primary Keys, Foreign Keys, and Check Conditions

A system can write valid `INSERT` and `UPDATE` statements yet still store bad data: two orders with duplicate codes, an order referencing a non-existent customer, or an order line with a negative quantity. **Data constraints** enforce mandatory conditions directly at the storage boundary, helping protect data even when multiple programs, threads, or transaction sessions write concurrently.

In the **Schemas and Constraints** chapter of `DATA_PERSISTENCE_FUNDAMENTALS`, this lesson focuses on three foundational pillars of relational databases: **primary keys (`PRIMARY KEY`)** that identify records, **foreign keys (`FOREIGN KEY`)** that protect relationships between records, and **check conditions (`CHECK`)** that restrict valid values. These constraints must be designed alongside data types, `NOT NULL`, `UNIQUE`, transactions, indexes, and the persistence boundary in Java applications.

SQL examples use **PostgreSQL** for concrete illustration. The concepts apply broadly to relational databases, though syntax, deferrable constraint checking, `NULL` handling, and schema alteration operations can differ across PostgreSQL, MySQL, SQL Server, Oracle, or SQLite.

## Learning Objectives

After this lesson, you can:

- Explain the meaning and guarantee scope of `PRIMARY KEY`, `FOREIGN KEY`, `CHECK`, `UNIQUE`, and `NOT NULL`.
- Choose natural, surrogate, or composite keys suited to the data and access patterns.
- Define parent–child relationships, parent delete/update behaviors, and required indexes.
- Write `CHECK` constraints correctly under SQL three-valued logic, especially when fields allow `NULL`.
- Distinguish single-row invariants from cross-row/cross-table invariants requiring transactions or additional mechanisms.
- Translate constraint errors into safe business responses in Java and roll out schema changes on live data.

## 1. Why Validate Data Inside the Database?

Suppose an API checks whether a customer exists before creating an order:

```text
Request A: SELECT customer WHERE id = 42  → customer exists
Request B: DELETE customer WHERE id = 42  → deletes customer
Request A: INSERT order(customer_id = 42) → orphan data without an FK
```

"Check-then-write" logic in the application has a **concurrency gap** (*time-of-check to time-of-use*). Another service, import job, or parallel transaction session can change the data between the two steps. Relying solely on DTO or ORM validation does not guarantee data remains valid across all write paths.

Database constraints help protect **data integrity** within the scope supported by the DBMS, even under concurrent updates. However, they do not replace all business rules, authorization checks, multi-service integration correctness, or connection-loss recovery strategies.

Think in terms of core questions:

| Constraint | Question It Answers | Example |
|---|---|---|
| `PRIMARY KEY` | **Which** record is this, and does its identifier collide? | `orders.order_id` |
| `FOREIGN KEY` | Does the referenced record **validly exist**? | `orders.customer_id → customers.customer_id` |
| `CHECK` | Do the values on **this row** satisfy validity conditions? | `order_items.quantity > 0` |
| `NOT NULL` | Has the required field been given a value? | `orders.customer_id IS NOT NULL` |
| `UNIQUE` | Is the value or combination of values duplicated? | `products.sku` |

## 2. Primary Keys (PRIMARY KEY): Identifying a Row

A **primary key** is a column or group of columns whose values uniquely identify each row in a table. In standard relational systems, a primary key guarantees both **uniqueness** and **non-`NULL`** values. Each table has at most one `PRIMARY KEY` constraint, though that key may span multiple columns.

```sql
CREATE TABLE customers (
    customer_id bigint GENERATED ALWAYS AS IDENTITY,
    email       text NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email),
    CONSTRAINT ck_customers_email_nonblank CHECK (btrim(email) <> '')
);
```

In this example, `customer_id` is a DBMS-generated primary key, while `email` is a **candidate key / business identifier required to be unique**. A customer changing their email retains the same `customer_id`, so existing orders do not need referencing keys updated. The example intentionally simplifies email normalization policy; case sensitivity, internationalized addresses, and email collision rules are separate business decisions and cannot be inferred solely from `UNIQUE(email)`.

### Natural, Surrogate, and Composite Keys

| Key Style | Example | Strengths | Notes |
|---|---|---|---|
| Natural key | Stable business-managed SKU code | Easy to understand, carries business meaning | Can change, be reused, or require complex normalization rules |
| Surrogate key | Auto-increment `customer_id`, UUID | Stable, decoupled from business attributes | Still needs `UNIQUE` on business values that cannot collide |
| Composite key | `(order_id, line_no)` | Expresses uniqueness **within a parent scope** | Every reference to child rows may require multiple columns |

A surrogate key **does not automatically prevent business duplicates**. For example, you could create two products with different `product_id`s but the same `sku` unless you add a `UNIQUE(sku)` constraint.

Composite keys are useful when a value is unique only within a context. Line 1 of order A and line 1 of order B are distinct records; the key `(order_id, line_no)` captures that accurately.

### Primary Keys and Indexes

In PostgreSQL, declaring a `PRIMARY KEY` creates a unique B-tree index to enforce the constraint. This speeds up key lookups, but **does not mean every query is optimized**. Queries frequently filtering by `customer_id` and sorting by `created_at` may need a separate index. Nor should primary key order be equated with fixed physical row ordering on disk.

## 3. Foreign Keys (FOREIGN KEY): Protecting Referential Integrity

A **foreign key** is a column or group of columns in a child table referencing an eligible key in a parent table, typically a `PRIMARY KEY` or `UNIQUE`. When the referencing value is **non-`NULL`** and the constraint is enforced, the DBMS forbids relationships pointing to invalid parent rows.

In an ordering system:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "has orders"
    ORDERS ||--o{ ORDER_ITEMS : "has order lines"
    PRODUCTS ||--o{ ORDER_ITEMS : "ordered in"
    CUSTOMERS {
        bigint customer_id PK
        text email UK
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
    }
```

One customer can have many orders, one order can have many lines, and one product can appear in many lines across many orders. The `PK,FK` notation on `order_id` in `ORDER_ITEMS` shows that the same column can serve as both **part of a composite primary key** and a **foreign key**.

### Behavior When Deleting or Updating a Parent Record

A foreign key constraint needs a policy when a parent row is `DELETE`d or a parent key is `UPDATE`d:

| Behavior | Meaning | When to Consider |
|---|---|---|
| `NO ACTION` | Disallows referential violations at check time; in PostgreSQL can be deferred if declared `DEFERRABLE` | Reasonable default when controlling relationships inside a transaction |
| `RESTRICT` | Blocks operations breaking the reference; in PostgreSQL this cannot be deferred | Prevent deleting a customer who still has orders to retain |
| `CASCADE` | Propagates parent key delete/update to matching child rows | Child data depends entirely on parent lifecycle and deletion is intentional |
| `SET NULL` | Sets child foreign key columns to `NULL` after parent delete/update | Relationship is optional and the column permits `NULL` |
| `SET DEFAULT` | Sets child foreign key to its default value | The default value must still satisfy the referential relationship |

**Be cautious with `ON DELETE CASCADE` on business data.** Deleting a customer should not silently erase order history or invoices just for SQL convenience. Retention policies and audit requirements must be decided beforehand. `SET NULL` is invalid if `customer_id` is declared `NOT NULL`. For invoiced or paid data, many systems cancel or hide via status rather than physically deleting.

In PostgreSQL, a foreign key can use `NO ACTION DEFERRABLE INITIALLY DEFERRED` when checks must wait until transaction end. This capability has product-specific limits: do not assume every constraint type or every `ON DELETE` action is deferrable.

### Does Having a Foreign Key Mean the Child Table Has an Index?

**Not necessarily.** PostgreSQL requires the referenced parent key to meet uniqueness requirements and have a supporting structure, yet **does not automatically create an index on foreign key columns in the child table**. When deleting/updating parents, or when `JOIN`ing and filtering by the foreign key, missing child indexes can force the DBMS to scan many rows.

For example, if you frequently look up orders by customer and timestamp, an index `(customer_id, created_at DESC)` on `orders` helps. For `order_items`, the primary key `(order_id, line_no)` already leads with `order_id`, so an extra index solely on `order_id` may be redundant; filtering by `product_id`, however, may need its own index. Inspect execution plans and write impact before adding indexes.

## 4. CHECK: Restricting Valid Conditions on a Row

`CHECK` enforces that a condition expression satisfies SQL rules when rows are inserted or updated. In PostgreSQL, a row is rejected when the `CHECK` expression evaluates to **FALSE**; **TRUE** or **UNKNOWN** (`NULL` in comparisons) does not violate `CHECK`.

```sql
CREATE TABLE products (
    product_id    bigint GENERATED ALWAYS AS IDENTITY,
    sku           text NOT NULL,
    list_price    numeric(14, 2) NOT NULL,
    available_qty integer NOT NULL DEFAULT 0,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_list_price CHECK (list_price >= 0),
    CONSTRAINT ck_products_available_qty CHECK (available_qty >= 0)
);
```

`CHECK (available_qty >= 0)` ensures a product row cannot store negative stock. `numeric(14,2)` represents exact decimals suitable for storing money with two decimal places in the example; the application must define its own currency, tax, rounding, and range rules.

### Pitfall: `CHECK` Is Not Synonymous with `NOT NULL`

Consider this table:

```sql
CREATE TABLE check_demo (
    quantity integer,
    CONSTRAINT ck_quantity_positive CHECK (quantity > 0)
);

-- This statement is accepted in PostgreSQL:
INSERT INTO check_demo (quantity) VALUES (NULL);
```

Because `NULL > 0` evaluates to **UNKNOWN**, `CHECK` does not block that row. If quantity is required, you must write:

```sql
quantity integer NOT NULL CHECK (quantity > 0)
```

Also distinguish `0`, `NULL`, empty strings, and omitted values; they carry different meanings depending on data type and business rules. For instance, `CHECK (status IN ('DRAFT', 'PAID'))` also permits `NULL` unless `status` is `NOT NULL`.

### What CHECK Does Well—and Does Not Do Well

`CHECK` excels at **single-row** invariants, such as positive quantities, non-negative prices, `started_at < ended_at`, or status within an allowed set. It is **not a direct tool** for verifying that an order's total equals the sum of other order lines, checking seats sold across multiple rows, or validating key existence in another table.

In PostgreSQL, `CHECK` expressions are designed to depend on the current row's data; do not use subqueries to inspect other rows. Avoid depending on arbitrary functions whose results vary over time or external data: PostgreSQL assumes check expressions are immutable/stable for the same row data, and existing rows are not automatically re-checked when function behavior changes.

For example, an appointment schedule ensuring `starts_at < ends_at` uses `CHECK` appropriately; however, the rule **no two appointments overlap in the same room** needs another mechanism, such as PostgreSQL's `EXCLUDE` constraint over time ranges if suitable, or locking/transaction strategies. Using `CHECK` on start/end times alone will not prevent overlapping schedules across rows.

## 5. Designing a Complete Order Schema

Suppose an application requires: a customer places many orders; each order contains many lines; lines record product, quantity, and price at purchase time. Use surrogate keys for `customers`, `products`, `orders`, and composite key `(order_id, line_no)` for `order_items`. We already created `customers` and `products` above; next come `orders` and `order_items`:

```sql
CREATE TABLE orders (
    order_id     bigint GENERATED ALWAYS AS IDENTITY,
    customer_id  bigint NOT NULL,
    status       text NOT NULL DEFAULT 'DRAFT',
    created_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id) ON DELETE RESTRICT,
    CONSTRAINT ck_orders_status CHECK (
        status IN ('DRAFT', 'PLACED', 'PAID', 'CANCELLED')
    )
);

CREATE TABLE order_items (
    order_id    bigint NOT NULL,
    line_no     integer NOT NULL,
    product_id  bigint NOT NULL,
    quantity    integer NOT NULL,
    unit_price  numeric(14, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_order_items_order FOREIGN KEY (order_id)
        REFERENCES orders (order_id) ON DELETE RESTRICT,
    CONSTRAINT fk_order_items_product FOREIGN KEY (product_id)
        REFERENCES products (product_id) ON DELETE RESTRICT,
    CONSTRAINT ck_order_items_line_no CHECK (line_no > 0),
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_unit_price CHECK (unit_price >= 0)
);

CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC);

CREATE INDEX idx_order_items_product
    ON order_items (product_id);
```

Key decisions:

1. `orders.order_id` is a stable identifier, independent of customer and order date.
2. `orders.customer_id NOT NULL` paired with `fk_orders_customer` requires every order to belong to a valid customer. If guest orders are permitted, model an explicit owner or optional relationship deliberately rather than dropping `NOT NULL` carelessly.
3. `order_items` uses a **composite primary key**: one order cannot have two lines with the same `line_no`, while multiple orders can each have line number 1.
4. `unit_price` captures a **snapshot of the line's selling price**. `products.list_price` can change after ordering; the product foreign key does not replace this historical data.
5. `ON DELETE RESTRICT` reflects the decision to preserve history. Deleting an order with lines or a previously purchased product is blocked; deletion, hiding, or archiving workflows must be built separately.

`CHECK` on `orders.status` only restricts the **set of values**, not the transition order. For instance, `PAID → DRAFT` could still be accepted by the database if this is the only constraint. State transition rules require conditional business commands, triggers, or another consistency mechanism.

### Outcomes When Constraints Are Violated

Assume order `order_id = 100` and product `product_id = 20` already exist in test data:

```sql
-- Fails CHECK: quantity must be positive.
INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (100, 1, 20, -2, 750000.00);

-- Fails FK if product_id = 999999 does not exist.
INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (100, 2, 999999, 1, 750000.00);

-- Fails PK if (100, 1) already exists.
INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES (100, 1, 20, 1, 750000.00);
```

These three statements are **independent test cases**, not a script to run sequentially without error handling. PostgreSQL puts a transaction into an aborted state after a failed statement inside a transaction, requiring `ROLLBACK` or `ROLLBACK TO SAVEPOINT` before trying the next statement. The third statement only violates the primary key if `(100,1)` already has a row; error check ordering may depend on existing data.

## 6. Multi-Column Relationships and Multi-Tenant Data

In an application where multiple organizations share a database, each project might use a `project_id` that is unique only within its organization. Defining an FK solely on `project_id` could mistakenly reference another organization's project, even if that project exists.

```sql
CREATE TABLE tenant_projects (
    tenant_id  bigint NOT NULL,
    project_id bigint NOT NULL,
    name       text NOT NULL,
    PRIMARY KEY (tenant_id, project_id)
);

CREATE TABLE tenant_tasks (
    tenant_id  bigint NOT NULL,
    task_id    bigint NOT NULL,
    project_id bigint NOT NULL,
    title      text NOT NULL,
    PRIMARY KEY (tenant_id, task_id),
    CONSTRAINT fk_task_project_within_tenant
        FOREIGN KEY (tenant_id, project_id)
        REFERENCES tenant_projects (tenant_id, project_id)
);
```

With the **composite** foreign key `(tenant_id, project_id)`, a task in organization A cannot point to a project belonging only to organization B. Still, the FK **does not verify whether a user is authorized to access organization A**. Authorization must still be enforced in the API/queries and, where appropriate, via row-level policies such as PostgreSQL Row Level Security.

For nullable composite foreign keys, PostgreSQL defaults to `MATCH SIMPLE`: if any referencing key column is `NULL`, the row may skip full matching against the parent row. Hence the example uses `NOT NULL` on both components; optional relationships need explicit rules, possibly considering `MATCH FULL` depending on the model.

## 7. Constraint Boundaries and the Role of Transactions

A constraint only protects what it declares. For example, `CHECK (available_qty >= 0)` prevents negative inventory, but does not by itself ensure an order reserved the right quantity or did not deduct stock twice.

### Conditional Inventory Update

The application receives a request to buy 3 units of a product. Avoid "read quantity 5 into Java, subtract 3, and write back 2" when multiple threads order concurrently, because both threads could read 5 and overwrite each other. Use a single SQL statement that checks and updates the same row:

```sql
-- Illustrative statement; 42 is an example product_id.
UPDATE products
SET available_qty = available_qty - 3
WHERE product_id = 42
  AND available_qty >= 3;
```

The application must check the **updated row count**: `0` means the product was not found or remaining stock is insufficient; `1` means the operation succeeded on that row. In a relational DBMS supporting proper transactions, conditional updates synchronize with concurrent changes via the engine's locking/MVCC mechanisms. When ordering also creates an order and order lines, keep the steps needing consistency **in the same transaction**, with deadlock, timeout, and retry handling appropriate to the command.

### Invariants That Cannot Be Expressed with a Single-Row CHECK

| Business Rule | Why Simple PK/FK/CHECK Is Insufficient | Mechanisms Usually Needed |
|---|---|---|
| Order total = sum of line price × quantity | Compares data across multiple rows | Compute inside transaction, lock/version, or consistency trigger |
| A room cannot have two overlapping bookings | Must compare intervals across multiple rows | Appropriate exclusion constraint (PostgreSQL) or locking/transaction strategy |
| `PAID` order cannot revert to `DRAFT` | `CHECK` on current state does not know prior state | `UPDATE ... WHERE status = ...`, state machine, concurrency control |
| Prevent overselling inventory | Concurrent transactions decrementing stock | Conditional quantity update or reservation with proper locking |
| An order must have at least one line when confirmed | Parent row must check child row set | Confirmation workflow inside transaction; trigger if truly needed |

`UNIQUE` is also an important constraint for eliminating another concurrency bug: two sessions both checking "email does not exist" and then both running `INSERT`. A database unique index/constraint prevents duplicates, while **pre-check** logic in the application remains useful for early error messages without replacing `UNIQUE`.

In distributed systems, an FK in one database does not automatically span two independent services or databases. When orders live in service A and customers in service B, define source identity, reference validation rules, update/delete event handling, and reconciliation mechanisms for late-arriving data. A local FK cannot prove external state is always consistent.

## 8. Java Integration: Let the Database Enforce, Let the Application Explain Errors

In Java, API and domain validation remain useful for catching simple errors early, such as quantity equal to 0. However, the database write outcome is the final arbiter when multiple actors operate concurrently. **Never treat an existence `SELECT` as a substitute for FK/UNIQUE**.

JDBC example with PostgreSQL, assuming `customers` and `products` already contain valid records. The method below creates a draft order and one line in **a single transaction**:

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

final class OrderWriter {
    private final DataSource dataSource;

    OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    long createDraftOrder(
        long customerId, long productId, int quantity, BigDecimal unitPrice
    ) throws SQLException {
        // Early check for clear messaging; DB still enforces CHECK/FK last.
        if (quantity <= 0 || unitPrice == null || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order line");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                long orderId;
                try (PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO orders (customer_id, status) " +
                    "VALUES (?, 'DRAFT') RETURNING order_id"
                )) {
                    statement.setLong(1, customerId);
                    try (ResultSet rows = statement.executeQuery()) {
                        if (!rows.next()) {
                            throw new SQLException("Did not receive order_id");
                        }
                        orderId = rows.getLong(1);
                    }
                }

                try (PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO order_items " +
                    "(order_id, line_no, product_id, quantity, unit_price) " +
                    "VALUES (?, ?, ?, ?, ?)"
                )) {
                    statement.setLong(1, orderId);
                    statement.setInt(2, 1);
                    statement.setLong(3, productId);
                    statement.setInt(4, quantity);
                    statement.setBigDecimal(5, unitPrice);
                    statement.executeUpdate();
                }

                connection.commit();
                return orderId;
            } catch (SQLException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

This snippet uses PostgreSQL's `RETURNING order_id`; when switching databases, replace with the supported key-returning syntax or generated-keys API. `PreparedStatement` binds typed parameters, avoiding SQL concatenation from user input. The transaction is committed when both `INSERT`s succeed; on SQL error, it rolls back so no draft order is created without its line. Production applications also need user authentication, quantity bounds, timeouts, controlled retries, and connection pool state management.

### Translating Constraint Errors into Business Errors

PostgreSQL provides **SQLSTATE** codes for integrity error categories:

| SQLSTATE | Error Type | Typical Business Response |
|---|---|---|
| `23505` | `UNIQUE` or `PRIMARY KEY` violation | Code/value already exists; handle duplicate or conflict |
| `23503` | `FOREIGN KEY` violation | Referenced entity does not exist or parent cannot be deleted |
| `23514` | `CHECK` violation | Value outside valid domain |
| `23502` | `NOT NULL` violation | Missing required information |

In Java you can read `SQLException.getSQLState()` to categorize, then inspect the **constraint name** or operation context to map accurately to the field and error; the same SQLSTATE `23503` can occur when creating an order with a non-existent customer or deleting a customer who still has orders. Some drivers expose structured metadata about the constraint; avoid fragile substring parsing on database error text. Return safe messages to the API without leaking SQL or sensitive data to customers.

Not all JDBC errors are retryable: `CHECK`, `UNIQUE`, and `NOT NULL` errors caused by bad data will not be fixed by resending the exact same request. Deadlock/serialization errors or connection losses require separate rules; if the client does not know whether the prior write committed, use an idempotency key or status lookup before re-issuing side-effecting operations.

## 9. Schema Evolution on Live Data

Creating constraints on a brand-new table is straightforward; adding constraints to a table with millions of rows requires a dedicated plan. If existing data violates the rule, adding the constraint can fail or scan data for a very long time.

The change process should include:

1. **Survey current data.** Look for duplicate keys, orphan foreign keys, `NULL` fields, out-of-range values, or unexpected statuses. Quantify and classify root causes rather than fixing blindly.
2. **Agree on the new contract.** Specify from which application version valid data will be written; align configuration, validation, and migrations.
3. **Choose an engine-appropriate constraint rollout.** For large tables, weigh lock duration, write load, and safe re-runnability.
4. **Clean up legacy data.** Use a logged, verifiable, and recoverable process; preserve history where the business requires it.
5. **Verify and monitor.** Confirm the constraint is validated and common queries do not slow unexpectedly; monitor post-deployment errors.

### PostgreSQL Example: Two-Step CHECK Addition

Suppose a new business limit caps each order line at 1,000 units, while `order_items` already holds data. You can use `NOT VALID` for `CHECK` to add the constraint first, clean old rows, and then validate:

```sql
ALTER TABLE order_items
ADD CONSTRAINT ck_order_items_quantity_upper_bound
CHECK (quantity <= 1000) NOT VALID;

-- Find legacy rows violating the new policy.
SELECT order_id, line_no, quantity
FROM order_items
WHERE quantity > 1000;

-- After resolving legacy cases per business rules:
ALTER TABLE order_items
VALIDATE CONSTRAINT ck_order_items_quantity_upper_bound;
```

In PostgreSQL, a `CHECK ... NOT VALID` constraint still applies to **new or updated** rows immediately after creation; `VALIDATE CONSTRAINT` checks legacy rows and fails if any still violate it. This approach also applies to **certain foreign keys**; do not assume `NOT VALID` applies identically to every constraint type. In particular, adding `UNIQUE`/`PRIMARY KEY` on existing data requires resolving duplicates and using dedicated rollout steps, which may involve index creation and lock windows.

For FKs on large tables, check indexes on the **referencing table** and actual queries, and manage the rollout ordering of application and data changes properly. Never disable constraints casually during imports and leave invalid data sitting in a live system.

## 10. Common Design Mistakes

| Design or Assumption | What Can Happen | Remedy |
|---|---|---|
| Only using auto-generated `id`, omitting `UNIQUE` on business codes | Two products share an SKU or two requests create the same code | Declare uniqueness on business identifiers that must not duplicate |
| `CHECK (quantity > 0)` while allowing `NULL` | A row with `quantity = NULL` passes the check | Combine `NOT NULL` with `CHECK` |
| Assuming an FK always creates an index on the child table | Slow `JOIN`s or parent deletes when child has many rows | Check execution plans and create helpful indexes on FK columns |
| `ON DELETE CASCADE` on historical data | Deleting a parent unexpectedly erases orders/invoices | Choose lifecycle policy, typically `RESTRICT` or soft-archiving |
| Checking existence or duplicates with `SELECT` before `INSERT` | Two concurrent transactions pass the check | Use constraints, error handling, and proper transactions |
| Using `CHECK` to protect multi-row figures | Totals, stock, or room schedules still break | Use transaction/locking mechanisms and appropriate constraints |
| FK solely on `project_id` in a multi-tenant system | Can point to a project belonging to another tenant | Use composite referencing keys like `(tenant_id, project_id)` |
| Changing constraints directly without checking legacy data | Migration fails or locks the table too long | Survey data, roll out in phases, measure impact |

## 11. Applied Exercise

A meeting-room management system needs to store `rooms`, `bookings`, and `users`. Each room belongs to an office, and each booking records the booker, room, start/end timestamps, attendee count, and status. Requirements:

- Each booking has its own ID; each room has a room code unique **within the same office**.
- A booking must reference a valid booker and room.
- `starts_at` must precede `ends_at`; `attendee_count` must be positive.
- No two active bookings may overlap in time for the same room.
- When an employee leaves the company, the system must still retain booking history for audit purposes.

Complete the following steps:

1. Propose a `PRIMARY KEY` for each table, one or more needed `UNIQUE` constraints, and your rationale for natural vs. surrogate keys.
2. Write `FOREIGN KEY` constraints from `bookings` to `rooms` and `users`; choose `ON DELETE` behaviors and explain why.
3. Write `NOT NULL` and `CHECK` constraints for the time interval, attendee count, and status.
4. State whether the **non-overlapping booking** rule can be solved with a simple `CHECK`. Propose an appropriate additional mechanism using PostgreSQL or concurrency-controlled transactions.
5. Assuming the table already has 20 million bookings, describe how to add a new rule `attendee_count <= 100` while controlling legacy data and system load.

**Self-check hints:** `(office_id, room_code)` is a `UNIQUE` candidate for room code per office. `CHECK (starts_at < ends_at)` only compares fields on **one** booking. Preserving booker history may require `ON DELETE RESTRICT`, account deactivation, or snapshot fields, depending on data policy. When selecting an overlap-prevention solution, always test the case where **two people book simultaneously**.

## Key Takeaways

`PRIMARY KEY` uniquely identifies a row, `FOREIGN KEY` keeps referential relationships valid, and `CHECK` bounds valid values per row. `NOT NULL` and `UNIQUE` provide essential guarantees that those three constraints do not always replace. They form part of the **persistence contract**: choose keys by business semantics, understand parent-delete consequences, protect cross-row invariants with transactions or suitable mechanisms, handle violations clearly in Java, and roll out schema changes verifiably on live data.
