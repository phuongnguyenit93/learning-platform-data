# UPDATE JOIN, DELETE JOIN, and Alternative Syntax

In applications, data needed for an update often lives across multiple tables. For example, order statuses reside in `orders`, while the latest shipping statuses arrive in `shipment_updates`. You want to synchronize `orders.status` from the shipping table, or after a successful import, delete processed staging rows without deleting core business data.

These operations are commonly called **UPDATE JOIN** and **DELETE JOIN**: updating or deleting rows in one table based on join conditions against another table. However, database management systems do not share the same syntax. MySQL uses `UPDATE ... JOIN`; SQL Server uses `UPDATE ... FROM`; PostgreSQL uses `UPDATE ... FROM` and `DELETE ... USING`; SQLite added `UPDATE ... FROM` in newer versions yet lacks a direct `DELETE JOIN`; Oracle typically uses `MERGE` or correlated subqueries.

This lesson, **"UPDATE JOIN, DELETE JOIN, and Alternative Syntax,"** belongs to the **Cross-Database SQL** chapter of the **Database SQL** module. It explains both the shared mental model and each DBMS's specific syntax, while highlighting differences that can cause queries to fail or update/delete unintended rows.

After this lesson, you will be able to:

- Identify the target table, source table, join condition, and filter predicate.
- Write `UPDATE JOIN` and `DELETE JOIN` in MySQL, SQL Server, PostgreSQL, SQLite, and Oracle.
- Choose alternative syntax using `EXISTS`, correlated subqueries, CTEs, or `MERGE`.
- Avoid updating one target row from multiple nondeterministic source rows.
- Predict the effects of `INNER JOIN`, `LEFT JOIN`, `NULL`, `NOT EXISTS`, and foreign keys.
- Run previews, wrap work in transactions, inspect row counts, and roll back or commit safely.

> **Core principle:** Always establish **which table is the target**, **which table supplies data or conditions**, and **how many source rows can match each target row**. Syntax varies across DBMSs, yet these three questions always matter.

## 1. What Are UPDATE JOIN and DELETE JOIN?

Suppose you have two tables:

```text
orders
┌──────────┬─────────────┬─────────┐
│ order_id │ customer_id │ status  │
├──────────┼─────────────┼─────────┤
│ 1001     │ 10          │ PENDING │
│ 1002     │ 20          │ PENDING │
│ 1003     │ 10          │ PAID    │
└──────────┴─────────────┴─────────┘

shipment_updates
┌──────────┬──────────────┬────────────┐
│ order_id │ new_status   │ shipped_at │
├──────────┼──────────────┼────────────┤
│ 1001     │ SHIPPED      │ ...        │
│ 1002     │ DELIVERED    │ ...        │
└──────────┴──────────────┴────────────┘
```

To update `orders.status` from shipment data, you need to:

1. Designate `orders` as the **target**.
2. Join with `shipment_updates` on `order_id`.
3. Update only `PENDING` orders.
4. Assign the new status and shipping timestamp.

Conceptually:

```sql
UPDATE orders
SET status = shipment_updates.new_status
FROM/JOIN shipment_updates
WHERE orders.order_id = shipment_updates.order_id;
```

This is only a **conceptual sketch**, not valid syntax across all DBMSs. Placement of `FROM`, `JOIN`, aliases, and target names varies by engine.

### 1.1. UPDATE JOIN

`UPDATE JOIN` refers to statements that update a target table using columns joined from one or more source tables. Common uses include syncing statuses, recalculating totals/taxes/quantities, updating customer tiers from aggregates, or applying validated staging data.

### 1.2. DELETE JOIN

`DELETE JOIN` refers to statements that delete target rows when matching source rows satisfy a join condition. Common uses include purging imported staging rows, cleaning up temporary records, deduplicating rows, or removing expired data.

**The phrase "DELETE JOIN" is not a universal SQL syntax standard.** You must write the appropriate syntax for your target DBMS.

## 2. Distinguishing Target and Source

| Concept | Meaning | Example |
|---|---|---|
| Target table | Table being modified | `orders` |
| Source table | Table providing data or conditions | `shipment_updates` |
| Join key | Column linking rows | `order_id` |
| Join condition | Predicate matching source to target | `o.order_id = s.order_id` |
| Update assignment | Target column receiving new value | `o.status = s.new_status` |
| Filter condition | Restricts which rows are modified | `o.status = 'PENDING'` |

```text
orders o                    shipment_updates s
┌──────────┬─────────┐      ┌──────────┬─────────────┐
│ order_id │ status  │      │ order_id │ new_status  │
├──────────┼─────────┤      ├──────────┼─────────────┤
│ 1001     │ PENDING │ ───► │ 1001     │ SHIPPED     │
│ 1002     │ PENDING │ ───► │ 1002     │ DELIVERED   │
│ 1003     │ PAID    │      │          │             │
└──────────┴─────────┘      └──────────┴─────────────┘
        Target                         Source
```

In SQL Server:

```sql
UPDATE o
SET status = s.new_status
FROM dbo.orders AS o
INNER JOIN dbo.shipment_updates AS s
    ON s.order_id = o.order_id;
```

The target is `o` (`orders`). `shipment_updates` only supplies `new_status`. Even though the join pairs rows from both tables, the statement modifies only the designated target (aside from MySQL's dedicated multi-table update syntax).

## 3. Practice Dataset

Examples model orders and shipment updates. Run them in an isolated test database. The DDL below is close to PostgreSQL; adjust numeric types, timestamps, identity, and Booleans when testing on other DBMSs.

### 3.1. Creating Tables

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    customer_tier VARCHAR(20) NOT NULL DEFAULT 'STANDARD'
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL,
    shipped_at TIMESTAMP NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),
    CONSTRAINT ck_orders_status
        CHECK (status IN (
            'PENDING', 'PAID', 'SHIPPED',
            'DELIVERED', 'CANCELLED'
        )),
    CONSTRAINT ck_orders_amount
        CHECK (total_amount >= 0)
);

CREATE TABLE shipment_updates (
    order_id BIGINT PRIMARY KEY,
    new_status VARCHAR(20) NOT NULL,
    new_shipped_at TIMESTAMP NULL,
    received_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_shipment_update_order
        FOREIGN KEY (order_id)
        REFERENCES orders(order_id)
);

CREATE TABLE import_stage (
    stage_id BIGINT PRIMARY KEY,
    batch_id VARCHAR(40) NOT NULL,
    order_id BIGINT NOT NULL,
    imported BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Making `shipment_updates.order_id` the primary key guarantees at most one source row per order in this baseline example. That design constraint prevents `UPDATE` from having to guess when multiple source rows match.

### 3.2. Loading Data

```sql
INSERT INTO customers
    (customer_id, customer_name, customer_tier)
VALUES
    (10, 'An', 'STANDARD'),
    (20, 'Binh', 'STANDARD'),
    (30, 'Chi', 'STANDARD');

INSERT INTO orders
    (order_id, customer_id, status, total_amount)
VALUES
    (1001, 10, 'PENDING', 150.00),
    (1002, 20, 'PENDING', 320.00),
    (1003, 10, 'PAID',     90.00),
    (1004, 30, 'CANCELLED', 50.00),
    (1005, 20, 'PENDING', 500.00);

INSERT INTO shipment_updates
    (order_id, new_status, new_shipped_at)
VALUES
    (1001, 'SHIPPED',   TIMESTAMP '2026-11-10 09:00:00'),
    (1002, 'DELIVERED', TIMESTAMP '2026-11-11 10:30:00'),
    (1005, 'SHIPPED',   TIMESTAMP '2026-11-12 15:00:00');

INSERT INTO import_stage
    (stage_id, batch_id, order_id, imported)
VALUES
    (1, 'BATCH-A', 1001, TRUE),
    (2, 'BATCH-A', 1002, TRUE),
    (3, 'BATCH-A', 1003, FALSE),
    (4, 'BATCH-B', 1004, TRUE),
    (5, 'BATCH-B', 1005, FALSE);
```

### 3.3. Inspecting Data

```sql
SELECT * FROM customers ORDER BY customer_id;
SELECT * FROM orders ORDER BY order_id;
SELECT * FROM shipment_updates ORDER BY order_id;
SELECT * FROM import_stage ORDER BY stage_id;
```

Orders `1001`, `1002`, and `1005` are `PENDING` and have new shipment updates. Order `1003` is `PAID`; order `1004` is `CANCELLED`. `BATCH-A` has two rows with `imported=TRUE`.

## 4. Safety Rules Before Running UPDATE JOIN or DELETE JOIN

Before mutating data, run a `SELECT` using the exact same join and filter conditions to see precisely which rows will be affected.

### 4.1. Previewing UPDATE

```sql
SELECT
    o.order_id,
    o.status AS old_status,
    s.new_status,
    o.shipped_at AS old_shipped_at,
    s.new_shipped_at
FROM orders AS o
INNER JOIN shipment_updates AS s
    ON s.order_id = o.order_id
WHERE o.status = 'PENDING'
ORDER BY o.order_id;
```

Expected output: orders `1001`, `1002`, and `1005`.

### 4.2. Previewing DELETE

```sql
SELECT
    st.stage_id, st.batch_id, st.order_id, st.imported
FROM import_stage AS st
JOIN shipment_updates AS s
    ON s.order_id = st.order_id
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND s.new_status IN ('SHIPPED', 'DELIVERED')
ORDER BY st.stage_id;
```

The preview returns two rows, `stage_id=1` and `stage_id=2`, matching the new shipment statuses that will be applied to those orders.

### 4.3. Keep Conditions Tight Enough

A statement like:

```sql
UPDATE orders
SET status = 'CANCELLED';
```

without a `WHERE` clause updates **every row** in the table. In join-based updates and deletes, join predicates can also be too broad or miss part of a composite key.

Verify:

- Does the join include all identifying key columns?
- Should a tenant, company, or account ID predicate be included for isolation?
- Should the current status be filtered to avoid overwriting newer updates?
- Can the source match multiple rows per target row?
- Should the operation be bounded by batch, date range, or partition?

### 4.4. A Preview Does Not Lock Data

A `SELECT COUNT(*)` before `UPDATE` is helpful for previewing, yet data can still change between the preview and execution. When stronger invariants are needed, use transactions, appropriate isolation/locking, and check post-statement row counts.

## 5. UPDATE JOIN in MySQL

MySQL places `JOIN` directly after the target table in `UPDATE`.

### 5.1. General Syntax

```sql
UPDATE target_table AS t
JOIN source_table AS s
    ON s.join_key = t.join_key
SET
    t.target_column = s.source_column
WHERE condition;
```

`JOIN` can be `INNER JOIN`, `LEFT JOIN`, or any join type supported by MySQL in `table_references`.

### 5.2. Updating Order Statuses

```sql
UPDATE orders AS o
INNER JOIN shipment_updates AS s
    ON s.order_id = o.order_id
SET
    o.status = s.new_status,
    o.shipped_at = s.new_shipped_at,
    o.updated_at = CURRENT_TIMESTAMP
WHERE o.status = 'PENDING';
```

With the sample data, orders `1001`, `1002`, and `1005` are updated.

### 5.3. Multi-Table UPDATE JOIN

```sql
UPDATE orders AS o
JOIN shipment_updates AS s
    ON s.order_id = o.order_id
JOIN customers AS c
    ON c.customer_id = o.customer_id
SET
    o.status = s.new_status,
    o.updated_at = CURRENT_TIMESTAMP
WHERE c.customer_tier = 'GOLD'
  AND o.status = 'PENDING';
```

Updates only `PENDING` orders belonging to `GOLD`-tier customers.

### 5.4. UPDATE with LEFT JOIN

To examine all `PENDING` orders, even those without a shipment update:

```sql
UPDATE orders AS o
LEFT JOIN shipment_updates AS s
    ON s.order_id = o.order_id
SET o.shipped_at = s.new_shipped_at
WHERE o.status = 'PENDING';
```

Unmatched orders receive `NULL` in `shipped_at`, potentially wiping out existing timestamps unintentionally. To preserve existing values:

```sql
SET o.shipped_at =
    COALESCE(s.new_shipped_at, o.shipped_at)
```

`COALESCE` is valid only if `NULL` from the source means "no new value supplied." If `NULL` means "clear the timestamp," `COALESCE` is wrong.

### 5.5. Updating Multiple Tables in MySQL

MySQL supports multi-table updates:

```sql
UPDATE orders AS o
JOIN shipment_updates AS s
    ON s.order_id = o.order_id
SET
    o.status = s.new_status,
    s.received_at = CURRENT_TIMESTAMP
WHERE o.status = 'PENDING';
```

Both `orders` and `shipment_updates` are targets. This is a MySQL-specific feature, not portable SQL. When updates across multiple tables depend on each other, separate statements inside a transaction are usually easier to reason about.

### 5.6. UPDATE JOIN with an Aggregated Source

Compute total paid orders first, producing one row per customer:

```sql
UPDATE customers AS c
JOIN (
    SELECT
        customer_id,
        SUM(total_amount) AS paid_total
    FROM orders
    WHERE status IN ('PAID', 'SHIPPED', 'DELIVERED')
    GROUP BY customer_id
) AS totals
    ON totals.customer_id = c.customer_id
SET c.customer_tier =
    CASE
        WHEN totals.paid_total >= 1000 THEN 'GOLD'
        WHEN totals.paid_total >= 300 THEN 'SILVER'
        ELSE 'STANDARD'
    END;
```

The `totals` subquery has at most one row per `customer_id` thanks to `GROUP BY`, preventing duplicate source matches against any target row.

## 6. DELETE JOIN in MySQL

MySQL specifies the target alias to delete immediately after `DELETE`.

### 6.1. General Syntax

```sql
DELETE t
FROM target_table AS t
JOIN source_table AS s
    ON s.join_key = t.join_key
WHERE condition;
```

### 6.2. Deleting Imported Staging Rows

```sql
DELETE st
FROM import_stage AS st
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = TRUE;
```

When joining another table:

```sql
DELETE st
FROM import_stage AS st
INNER JOIN orders AS o
    ON o.order_id = st.order_id
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND o.status IN ('SHIPPED', 'DELIVERED');
```

Only `import_stage` rows are deleted; `orders` remains untouched.

### 6.3. Deleting From Multiple Tables at Once

```sql
DELETE st, audit
FROM import_stage AS st
JOIN import_audit AS audit
    ON audit.stage_id = st.stage_id
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = TRUE;
```

Both `st` and `audit` are deleted. Use this only when you genuinely intend to delete from both and understand foreign key interactions.

### 6.4. DELETE with LEFT JOIN for Unmatched Rows

```sql
DELETE st
FROM import_stage AS st
LEFT JOIN orders AS o
    ON o.order_id = st.order_id
WHERE o.order_id IS NULL;
```

Deletes staging rows lacking a matching order. Checking `o.order_id IS NULL` is safe because `order_id` is a primary key and can never be `NULL` when matched. Never test a nullable column like `o.shipped_at IS NULL` to infer that no source row matched.

## 7. UPDATE FROM and DELETE in SQL Server

SQL Server specifies the target after `UPDATE`, then places source and joined tables in `FROM`.

### 7.1. UPDATE FROM

```sql
UPDATE t
SET
    target_column = s.source_column
FROM dbo.target_table AS t
INNER JOIN dbo.source_table AS s
    ON s.join_key = t.join_key
WHERE condition;
```

### 7.2. Updating Order Statuses

```sql
UPDATE o
SET
    status = s.new_status,
    shipped_at = s.new_shipped_at,
    updated_at = SYSUTCDATETIME()
FROM dbo.orders AS o
INNER JOIN dbo.shipment_updates AS s
    ON s.order_id = o.order_id
WHERE o.status = 'PENDING';
```

`UPDATE o` designates the target alias. `FROM` defines the joined row set. `SYSUTCDATETIME()` returns SQL Server's current UTC timestamp.

### 7.3. Multi-Table UPDATE JOIN

```sql
UPDATE o
SET status = s.new_status
FROM dbo.orders AS o
INNER JOIN dbo.shipment_updates AS s
    ON s.order_id = o.order_id
INNER JOIN dbo.customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_tier = 'GOLD'
  AND o.status = 'PENDING';
```

### 7.4. OUTPUT to Inspect Changed Rows

```sql
UPDATE o
SET
    status = s.new_status,
    updated_at = SYSUTCDATETIME()
OUTPUT
    inserted.order_id,
    deleted.status AS old_status,
    inserted.status AS new_status
FROM dbo.orders AS o
INNER JOIN dbo.shipment_updates AS s
    ON s.order_id = o.order_id
WHERE o.status = 'PENDING';
```

- `deleted` holds values before the update.
- `inserted` holds values after the update.

`OUTPUT` is useful for auditing or returning modified rows in the same statement. If recording external audits, tie them properly to the transaction; observing `OUTPUT` rows does not prove the transaction committed.

### 7.5. DELETE JOIN in SQL Server

```sql
DELETE st
FROM dbo.import_stage AS st
INNER JOIN dbo.orders AS o
    ON o.order_id = st.order_id
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = 1
  AND o.status IN ('SHIPPED', 'DELIVERED');
```

Alias `st` identifies the target to delete.

### 7.6. DELETE OUTPUT

```sql
DELETE st
OUTPUT
    deleted.stage_id,
    deleted.batch_id,
    deleted.order_id
FROM dbo.import_stage AS st
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = 1;
```

SQL Server uses `deleted` to expose removed rows. `OUTPUT ... INTO` can log deleted rows into an audit table inside the database.

### 7.7. Beware Multiple Matching Source Rows

SQL Server warns that `UPDATE` results are nondeterministic if `FROM` does not guarantee a single source value per updated target column. Ensure the source has a unique key or aggregate/deduplicate beforehand.

## 8. UPDATE FROM and DELETE USING in PostgreSQL

PostgreSQL supports `UPDATE ... FROM`. The target comes after `UPDATE`; source tables appear in `FROM`.

### 8.1. UPDATE FROM

```sql
UPDATE target_table AS t
SET target_column = s.source_column
FROM source_table AS s
WHERE s.join_key = t.join_key
  AND condition;
```

Example:

```sql
UPDATE orders AS o
SET
    status = s.new_status,
    shipped_at = s.new_shipped_at,
    updated_at = CURRENT_TIMESTAMP
FROM shipment_updates AS s
WHERE s.order_id = o.order_id
  AND o.status = 'PENDING'
RETURNING
    o.order_id,
    o.status,
    o.shipped_at;
```

Syntax notes:

- `orders AS o` is the target.
- `shipment_updates AS s` is in `FROM`.
- Join predicates go in `WHERE`.
- On the left side of `SET`, write the bare target column name—do not qualify it with the target alias in PostgreSQL.
- `RETURNING` emits the updated rows.

### 8.2. UPDATE FROM with Multiple Sources

```sql
UPDATE orders AS o
SET status = src.new_status
FROM (
    SELECT
        s.order_id,
        s.new_status
    FROM shipment_updates AS s
    JOIN orders AS source_order
        ON source_order.order_id = s.order_id
    JOIN customers AS c
        ON c.customer_id = source_order.customer_id
    WHERE c.customer_tier = 'GOLD'
) AS src
WHERE src.order_id = o.order_id
  AND o.status = 'PENDING';
```

A subquery clarifies the qualified source set before updating.

### 8.3. DELETE USING

PostgreSQL uses `USING` instead of placing `JOIN` directly after the target:

```sql
DELETE FROM import_stage AS st
USING orders AS o
WHERE o.order_id = st.order_id
  AND st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND o.status IN ('SHIPPED', 'DELIVERED')
RETURNING st.stage_id, st.order_id;
```

`USING` introduces source tables for the delete condition. The target is `import_stage`.

### 8.4. Deleting with NOT EXISTS

```sql
DELETE FROM import_stage AS st
WHERE st.batch_id = 'BATCH-A'
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.order_id = st.order_id
  )
RETURNING st.stage_id, st.order_id;
```

### 8.5. RETURNING

PostgreSQL supports `RETURNING` on both `UPDATE` and `DELETE`, helping inspect changed rows, capture keys for auditing, or return DTOs in one statement. `RETURNING` does not commit the transaction by itself.

### 8.6. Warning on Multiple Source Rows

If a target row joins to multiple source rows in `UPDATE ... FROM`, PostgreSQL applies one source row to update the target **with no guarantee of which source row is chosen**. Never depend on accidental execution-plan ordering.

## 9. UPDATE FROM and DELETE in SQLite

SQLite added `UPDATE FROM` in version **3.33.0**.

### 9.1. UPDATE FROM

```sql
UPDATE orders AS o
SET
    status = s.new_status,
    shipped_at = s.new_shipped_at,
    updated_at = CURRENT_TIMESTAMP
FROM shipment_updates AS s
WHERE s.order_id = o.order_id
  AND o.status = 'PENDING';
```

The target follows `UPDATE`; sources appear in `FROM`. For self-joins, alias the source table instance separately per SQLite rules.

If a source join produces multiple matches for one target row, SQLite picks an arbitrary source row; which row is picked can change across runs or versions. Ensure a 1-to-1 source or aggregate beforehand.

### 9.2. No Direct DELETE JOIN

SQLite has neither `DELETE target FROM ... JOIN ...` (MySQL/SQL Server) nor `DELETE ... USING` (PostgreSQL). The standard alternative is `EXISTS`:

```sql
DELETE FROM import_stage AS st
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = 1
  AND EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.order_id = st.order_id
        AND o.status IN ('SHIPPED', 'DELIVERED')
  );
```

Starting in version **3.35.0**, SQLite supports `RETURNING` on DML statements:

```sql
DELETE FROM import_stage AS st
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = 1
RETURNING stage_id, order_id;
```

Verify the SQLite library version bundled in your application, not just the system CLI tool.

## 10. Oracle: Correlated UPDATE, EXISTS, and MERGE

Oracle uses `UPDATE ... SET ...` and `DELETE ... WHERE ...`; when referencing other tables, standard idioms are scalar/correlated subqueries, `EXISTS`, or `MERGE`.

### 10.1. UPDATE with a Correlated Subquery

```sql
UPDATE orders o
SET
    (status, shipped_at) = (
        SELECT
            s.new_status,
            s.new_shipped_at
        FROM shipment_updates s
        WHERE s.order_id = o.order_id
    )
WHERE EXISTS (
    SELECT 1
    FROM shipment_updates s
    WHERE s.order_id = o.order_id
)
AND o.status = 'PENDING';
```

`EXISTS` ensures only orders with a matching source row are updated. Omitting `EXISTS` causes unmatched rows to receive `NULL` from the scalar subquery.

### 10.2. Scalar Subqueries Must Return at Most One Row

If the subquery returns multiple rows for a single target row, Oracle raises a single-row subquery error (typically `ORA-01427`). This catches non-unique sources immediately; enforce uniqueness or aggregate first.

### 10.3. UPDATE with MERGE

```sql
MERGE INTO orders o
USING shipment_updates s
ON (o.order_id = s.order_id)
WHEN MATCHED THEN
    UPDATE SET
        o.status = s.new_status,
        o.shipped_at = s.new_shipped_at,
        o.updated_at = CURRENT_TIMESTAMP
    WHERE o.status = 'PENDING';
```

`MERGE` matches target and source on `ON`, then runs the matched update branch. Add `WHEN NOT MATCHED THEN INSERT` if upsert behavior is required.

### 10.4. Notes on MERGE

- Normalize the source so multiple source rows never compete to update one target row.
- Oracle restricts updating columns referenced in the `ON` condition.
- `MERGE` does not eliminate all race conditions or duplicate issues; unique constraints remain essential.
- `MERGE` syntax and capabilities vary between Oracle versions and other DBMSs.

### 10.5. DELETE with EXISTS

```sql
DELETE FROM import_stage st
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = 1
  AND EXISTS (
      SELECT 1
      FROM orders o
      WHERE o.order_id = st.order_id
        AND o.status IN ('SHIPPED', 'DELIVERED')
  );
```

### 10.6. MERGE DELETE Is Not a General DELETE JOIN

In supported versions, Oracle `MERGE` includes an optional `DELETE WHERE` clause inside `WHEN MATCHED`, yet it deletes only target rows **that were updated by that `MERGE`** and satisfy the delete predicate. It is not a general delete-on-match syntax. When the goal is simply deleting target rows based on existence in another table, `DELETE ... WHERE EXISTS` is much clearer.

## 11. Cross-DBMS Syntax Comparison Table

| DBMS | Join-Based UPDATE | Join-Based DELETE | Common Alternatives |
|---|---|---|---|
| MySQL | `UPDATE t JOIN s ON ... SET ...` | `DELETE t FROM t JOIN s ...` | `EXISTS`, subqueries |
| SQL Server | `UPDATE t SET ... FROM t JOIN s ...` | `DELETE t FROM t JOIN s ...` | `EXISTS`, CTEs, `MERGE` |
| PostgreSQL | `UPDATE t SET ... FROM s WHERE ...` | `DELETE FROM t USING s WHERE ...` | `EXISTS`, CTEs |
| SQLite 3.33+ | `UPDATE t SET ... FROM s WHERE ...` | No direct `DELETE JOIN` | `DELETE ... WHERE EXISTS` |
| Oracle | Correlated subquery or `MERGE` | `DELETE ... WHERE EXISTS` | `MERGE` for upsert/matched update |

There is no single portable `UPDATE JOIN` syntax:

```sql
UPDATE t JOIN s ON ... SET ...;   -- MySQL
UPDATE t SET ... FROM t JOIN s;  -- SQL Server
UPDATE t SET ... FROM s WHERE;   -- PostgreSQL / SQLite
UPDATE t SET col = (SELECT ...); -- Oracle and many DBMSs
```

In multi-DBMS applications, never hardcode one `UPDATE JOIN` SQL string in a shared repository expecting every driver to run it.

## 12. Alternative 1 — Correlated Subqueries

When a DBMS lacks your preferred `UPDATE JOIN` syntax, correlated subqueries are a solid option:

```sql
UPDATE orders o
SET status = (
    SELECT s.new_status
    FROM shipment_updates s
    WHERE s.order_id = o.order_id
)
WHERE EXISTS (
    SELECT 1
    FROM shipment_updates s
    WHERE s.order_id = o.order_id
)
AND o.status = 'PENDING';
```

If you write only:

```sql
UPDATE orders o
SET status = (
    SELECT s.new_status
    FROM shipment_updates s
    WHERE s.order_id = o.order_id
);
```

then target rows lacking a matching source row receive `NULL` from the scalar subquery. If the column is `NOT NULL`, the statement fails; if nullable, existing data gets wiped out. `WHERE EXISTS` restricts updates strictly to matched rows.

A scalar subquery is expected to return at most one value. If it returns multiple rows, standard DBMSs fail rather than picking one randomly—helpful for catching non-unique sources early.

PostgreSQL and Oracle support multi-column tuple assignments with their respective syntax:

```sql
UPDATE orders o
SET (status, shipped_at) = (
    SELECT s.new_status, s.new_shipped_at
    FROM shipment_updates s
    WHERE s.order_id = o.order_id
)
WHERE EXISTS (
    SELECT 1
    FROM shipment_updates s
    WHERE s.order_id = o.order_id
);
```

Do not assume tuple assignment is universally portable; other DBMSs require separate `col = (SELECT ...)` assignments in `SET`.

## 13. Alternative 2 — EXISTS and NOT EXISTS

`EXISTS` tests whether a subquery returns at least one row. It fits when **no source column values need to be copied**, only existence matters.

### 13.1. DELETE When a Source Match Exists

```sql
DELETE FROM import_stage st
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND EXISTS (
      SELECT 1
      FROM orders o
      WHERE o.order_id = st.order_id
        AND o.status IN ('SHIPPED', 'DELIVERED')
  );
```

This expression is broadly portable across engines.

### 13.2. DELETE When No Source Match Exists

```sql
DELETE FROM import_stage st
WHERE NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.order_id = st.order_id
);
```

### 13.3. Why NOT EXISTS Is Safer Than NOT IN

```sql
DELETE FROM import_stage
WHERE order_id NOT IN (
    SELECT order_id FROM orders
);
```

If the subquery returns even a single `NULL`, `NOT IN` evaluates to `UNKNOWN` and deletes nothing. `NOT EXISTS` directly expresses "no matching row exists" and avoids the `NOT IN` `NULL` trap.

### 13.4. NOT EXISTS Does Not Fix Dirty NULL Keys

If `import_stage.order_id` is `NULL`, `NOT EXISTS` evaluates to `TRUE` because `o.order_id = NULL` never matches. If rows missing IDs should also be deleted, state it explicitly:

```sql
WHERE st.order_id IS NULL
   OR NOT EXISTS (...)
```

If `order_id` should never be `NULL`, enforce `NOT NULL` in the schema.

## 14. Alternative 3 — CTEs to Clarify the Source

CTEs (`WITH`) separate computing the source dataset from performing the update or delete. DML-with-CTE syntax varies by DBMS and version; examples below use PostgreSQL.

### 14.1. Building an Aggregated Source

```sql
WITH totals AS (
    SELECT
        customer_id,
        SUM(total_amount) AS paid_total
    FROM orders
    WHERE status IN ('PAID', 'SHIPPED', 'DELIVERED')
    GROUP BY customer_id
)
UPDATE customers AS c
SET customer_tier =
    CASE
        WHEN t.paid_total >= 1000 THEN 'GOLD'
        WHEN t.paid_total >= 300 THEN 'SILVER'
        ELSE 'STANDARD'
    END
FROM totals AS t
WHERE t.customer_id = c.customer_id
RETURNING c.customer_id, c.customer_tier;
```

Advantages:

- Source logic is named and easy to read.
- The CTE can be tested standalone via `SELECT`.
- Aggregation guarantees one source row per customer.
- Extra filtering or calculations fit cleanly before the update.

A CTE is a query-structuring construct; it does not automatically create a materialized temp table or lock rows. Concurrency guarantees still require proper isolation and locking.

### 14.2. CTEs with DELETE

```sql
WITH old_rows AS (
    SELECT stage_id
    FROM import_stage
    WHERE batch_id = 'BATCH-A'
      AND imported = TRUE
)
DELETE FROM import_stage AS st
USING old_rows AS x
WHERE x.stage_id = st.stage_id
RETURNING st.stage_id;
```

When a simple `DELETE ... WHERE EXISTS` suffices, avoid adding unnecessary CTEs.

## 15. Alternative 4 — MERGE

`MERGE` combines actions based on match status between target and source. Depending on the DBMS, it supports `UPDATE`, `INSERT`, and sometimes `DELETE` in one statement.

```text
Source ─────┐
            ├── MATCH against target
Target ─────┘
               │
       ┌───────┴────────┐
       ▼                ▼
    MATCHED          NOT MATCHED
       │                │
       ▼                ▼
     UPDATE           INSERT
```

### 15.1. PostgreSQL 15+

PostgreSQL added `MERGE` in version 15:

```sql
MERGE INTO orders AS o
USING shipment_updates AS s
ON (o.order_id = s.order_id)
WHEN MATCHED AND o.status = 'PENDING' THEN
    UPDATE SET
        status = s.new_status,
        shipped_at = s.new_shipped_at,
        updated_at = CURRENT_TIMESTAMP;
```

### 15.2. SQL Server and Oracle

SQL Server and Oracle also support `MERGE`, though grammars, restrictions, and concurrency behaviors differ. In particular, SQL Server `MERGE` demands care around concurrency, triggers, and constraints; in some systems, separate transactional `UPDATE`/`INSERT` statements are easier to control.

### 15.3. MySQL

MySQL lacks a full `MERGE INTO` equivalent matching Oracle/SQL Server/PostgreSQL syntax. Typically you use:

```sql
INSERT ... ON DUPLICATE KEY UPDATE
```

for unique/primary-key upserts, or separate `UPDATE JOIN` / `INSERT` statements as needed.

### 15.4. MERGE Is Not a General DELETE JOIN

`MERGE` targets source-to-target synchronization. Delete branches exist only in certain DBMSs and are constrained by match/update rules. When the requirement is simply "delete target rows matching a source predicate," `DELETE ... WHERE EXISTS` is usually clearer.

## 16. One Source Matching Many Targets vs. Many Sources Matching One Target

This is the single most critical correctness issue.

### 16.1. One Source Updating Multiple Targets

One source row legitimately updating multiple target rows—such as a discount applied to multiple products—is completely valid when business rules call for it.

### 16.2. Multiple Sources Matching One Target

Example:

```text
orders
order_id = 1001

shipment_updates
order_id = 1001, new_status = SHIPPED
order_id = 1001, new_status = DELIVERED
```

If `UPDATE` assigns `status` from the source, two candidate values exist. The outcome is nondeterministic or raises an error depending on DBMS.

| DBMS / Syntax | Multiple Sources Matching One Target |
|---|---|
| PostgreSQL `UPDATE FROM` | Uses one source row with no guarantee which one |
| SQLite `UPDATE FROM` | Picks an arbitrary source row |
| SQL Server `UPDATE FROM` | Nondeterministic result if multiple source values match an updated column |
| Oracle scalar subquery | Fails with single-row subquery error |
| MySQL `UPDATE JOIN` | Target row updated once; never rely on arbitrary match order to pick values |

Practical rule: **never write logic that relies on the database happening to pick one source row**.

### 16.3. Enforce Uniqueness When Business Rules Are One-to-One

```sql
ALTER TABLE shipment_updates
ADD CONSTRAINT pk_shipment_updates
PRIMARY KEY (order_id);
```

If history requires storing multiple shipment events per order, `order_id` cannot be unique there. Instead, explicitly pick **one representative event**.

### 16.4. Picking the Latest Source with ROW_NUMBER

Suppose you have:

```sql
shipment_history (
    shipment_event_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    new_status VARCHAR(20) NOT NULL,
    event_time TIMESTAMP NOT NULL
)
```

Produce one source row per order:

```sql
WITH ranked AS (
    SELECT
        h.order_id,
        h.new_status,
        h.event_time,
        ROW_NUMBER() OVER (
            PARTITION BY h.order_id
            ORDER BY h.event_time DESC, h.shipment_event_id DESC
        ) AS rn
    FROM shipment_history AS h
),
latest AS (
    SELECT order_id, new_status, event_time
    FROM ranked
    WHERE rn = 1
)
UPDATE orders AS o
SET
    status = l.new_status,
    shipped_at = l.event_time
FROM latest AS l
WHERE l.order_id = o.order_id;
```

This is PostgreSQL syntax. `ROW_NUMBER` works across modern DBMSs, while the outer CTE+DML syntax must be adapted per engine. `ORDER BY event_time DESC, shipment_event_id DESC` includes a tie-breaker so simultaneous events have deterministic ordering.

### 16.5. Aggregate the Source When Summarizing

```sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS total_amount
    FROM order_items
    GROUP BY order_id
)
UPDATE orders AS o
SET total_amount = t.total_amount
FROM item_totals AS t
WHERE t.order_id = o.order_id;
```

`GROUP BY order_id` guarantees one source row per order.

## 17. INNER JOIN, LEFT JOIN, and NULLs in UPDATE

The join type determines which target rows are touched.

### 17.1. INNER JOIN

Only target rows with a matching source row are updated:

```sql
-- MySQL
UPDATE orders o
JOIN shipment_updates s ON s.order_id = o.order_id
SET o.status = s.new_status;
```

### 17.2. LEFT JOIN

Keeps all target rows even without a source match. Unmatched source columns evaluate to `NULL`:

```sql
-- MySQL
UPDATE orders o
LEFT JOIN shipment_updates s ON s.order_id = o.order_id
SET o.shipped_at = s.new_shipped_at;
```

This can write `NULL` into the target. To update only when a source row exists:

```sql
WHERE s.order_id IS NOT NULL
```

Adding that filter makes the updated target set match an inner join.

### 17.3. COALESCE Is Not Always Right

```sql
SET o.shipped_at = COALESCE(s.new_shipped_at, o.shipped_at)
```

preserves the old timestamp when the source value is `NULL`. However, it prevents intentionally clearing a timestamp. Distinguish three states:

- No source row exists.
- Source row exists with `new_shipped_at IS NULL`.
- Source row exists with a real timestamp.

If those three cases mean different things, check source existence separately.

### 17.4. Avoid Faulty Predicates on Nullable Source Keys

When writing an anti-join:

```sql
LEFT JOIN source s ON ...
WHERE s.some_column IS NULL
```

it is safe only if `some_column` can never be `NULL` on a matched row. Always test the source's primary key.

## 18. DELETE JOIN and Foreign Keys

Target deletions can be blocked by foreign keys. Example:

```text
orders(order_id PRIMARY KEY)
order_items(order_id REFERENCES orders(order_id))
```

Deleting from `orders` while `order_items` rows still reference them triggers a foreign-key violation.

### 18.1. Do Not Use DELETE JOIN to Bypass Data Relationships

```sql
DELETE o
FROM orders AS o
JOIN shipment_updates AS s
    ON s.order_id = o.order_id;
```

If `order_items` references those orders, the delete fails. Depending on schema design:

- Delete child rows before parent rows inside the same transaction.
- Use `ON DELETE CASCADE` only when cascading deletion is genuinely desired by business rules.
- Avoid physical deletion and use soft deletes instead.

### 18.2. ON DELETE CASCADE

```sql
FOREIGN KEY (order_id)
REFERENCES orders(order_id)
ON DELETE CASCADE
```

Deleting a parent automatically deletes children. This is a powerful rule; never enable cascade solely to make a `DELETE JOIN` execute without errors.

### 18.3. Soft Deletes

Instead of physical deletion:

```sql
UPDATE orders
SET deleted_at = CURRENT_TIMESTAMP,
    status = 'CANCELLED'
WHERE order_id = 1001;
```

Soft deletes preserve history and relationships. However, every read query must filter `deleted_at IS NULL` consistently, and retention/archival policies must be defined.

### 18.4. Retention-Based Deletion

```sql
DELETE FROM import_stage
WHERE imported = TRUE
  AND created_at < TIMESTAMP '2026-01-01 00:00:00';
```

On very large tables, delete in batches or drop partitions rather than issuing one massive `DELETE`.

## 19. Transactions and Locking in UPDATE/DELETE JOIN

`UPDATE` and `DELETE` are write operations; the database protects modified rows according to DBMS isolation and locking rules.

### 19.1. Previewing and Executing Inside a Transaction

PostgreSQL:

```sql
BEGIN;

SELECT
    o.order_id,
    o.status AS old_status,
    s.new_status
FROM orders AS o
JOIN shipment_updates AS s
    ON s.order_id = o.order_id
WHERE o.status = 'PENDING'
ORDER BY o.order_id;

UPDATE orders AS o
SET status = s.new_status,
    updated_at = CURRENT_TIMESTAMP
FROM shipment_updates AS s
WHERE s.order_id = o.order_id
  AND o.status = 'PENDING'
RETURNING o.order_id, o.status;

-- Inspect results.
-- If wrong: ROLLBACK;
-- If correct: COMMIT;
```

Wrapping in a transaction groups the preview and update, though under `READ COMMITTED` the `SELECT` and `UPDATE` still see separate statement snapshots. When stronger invariants are needed, use explicit locks, stricter isolation, or atomic conditional predicates in the update.

### 19.2. SQL Server

```sql
BEGIN TRANSACTION;

UPDATE o
SET status = s.new_status
FROM dbo.orders AS o
JOIN dbo.shipment_updates AS s
    ON s.order_id = o.order_id
WHERE o.status = 'PENDING';

SELECT @@ROWCOUNT AS affected_rows;

-- COMMIT TRANSACTION;
-- ROLLBACK TRANSACTION;
```

### 19.3. MySQL/InnoDB

```sql
START TRANSACTION;

UPDATE orders AS o
JOIN shipment_updates AS s
    ON s.order_id = o.order_id
SET o.status = s.new_status
WHERE o.status = 'PENDING';

SELECT ROW_COUNT() AS affected_rows;

-- COMMIT;
-- ROLLBACK;
```

### 19.4. SQLite

```sql
BEGIN;

UPDATE orders AS o
SET status = s.new_status
FROM shipment_updates AS s
WHERE s.order_id = o.order_id
  AND o.status = 'PENDING';

-- Check changes() or application result.
-- COMMIT;
-- ROLLBACK;
```

SQLite uses its own write-locking model; do not assume concurrency matches PostgreSQL or MySQL.

### 19.5. Oracle

```sql
SAVEPOINT before_sync;

MERGE INTO orders o
USING shipment_updates s
ON (o.order_id = s.order_id)
WHEN MATCHED THEN
    UPDATE SET o.status = s.new_status;

-- COMMIT;
-- ROLLBACK TO before_sync;
```

Oracle starts a transaction implicitly on DML; `SAVEPOINT` creates a rollback point within it.

## 20. Checking Affected Row Counts

After DML, compare the actual affected count against expectations.

| DBMS | Common Mechanism |
|---|---|
| MySQL | JDBC `executeUpdate()`, SQL `ROW_COUNT()` |
| SQL Server | JDBC update count, `@@ROWCOUNT`, `OUTPUT` |
| PostgreSQL | JDBC update count, `RETURNING` |
| SQLite | JDBC update count, `changes()`, or `RETURNING` per version |
| Oracle | JDBC update count, `SQL%ROWCOUNT` in PL/SQL |

### 20.1. An Update Count of 0 Has Multiple Meanings

- No matching target row exists.
- No matching source row exists.
- Target matched source, yet failed the status filter.
- Data was already updated earlier.

Never treat an update count of 0 automatically as a "database error." Define clearly whether the API treats 0 as not found, no-op, or a concurrency conflict.

### 20.2. Update Count Larger Than Expected

If you expected 3 orders updated and see 30,000 rows:

- Do not commit.
- Inspect join keys and filters.
- Roll back if inside an open transaction.
- Check for missing tenant IDs, date bounds, or status filters.

### 20.3. Update Count Does Not Always Mean Values Changed

Some drivers/DBMSs count matched rows while some configurations count only rows whose values actually changed. Setting a column to its existing value can yield different counts across configurations. Check driver documentation and never rely on row count as a value-diff check.

## 21. UPDATE JOIN with Historical Data: Picking the Latest Row

A shipment history table can hold multiple events per order:

```text
shipment_history
┌───────────────────┬──────────┬────────────┬─────────────────────┐
│ shipment_event_id │ order_id │ new_status │ event_time          │
├───────────────────┼──────────┼────────────┼─────────────────────┤
│ 1                 │ 1001     │ SHIPPED    │ 2026-11-10 09:00:00 │
│ 2                 │ 1001     │ DELIVERED  │ 2026-11-11 12:00:00 │
│ 3                 │ 1002     │ SHIPPED    │ 2026-11-12 08:00:00 │
└───────────────────┴──────────┴────────────┴─────────────────────┘
```

You cannot join `orders` directly to `shipment_history` and read `new_status` if you need the latest status. Define "latest" using a timestamp plus a unique tie-breaker.

### 21.1. Window Function

```sql
WITH ranked AS (
    SELECT
        shipment_event_id,
        order_id,
        new_status,
        event_time,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY event_time DESC, shipment_event_id DESC
        ) AS rn
    FROM shipment_history
),
latest AS (
    SELECT order_id, new_status, event_time
    FROM ranked
    WHERE rn = 1
)
UPDATE orders AS o
SET status = l.new_status,
    shipped_at = l.event_time
FROM latest AS l
WHERE l.order_id = o.order_id;
```

This uses PostgreSQL syntax. `ROW_NUMBER` is supported across modern DBMSs, while the outer CTE+DML syntax must match the target engine.

### 21.2. Oracle

```sql
MERGE INTO orders o
USING (
    SELECT order_id, new_status, event_time
    FROM (
        SELECT
            h.order_id,
            h.new_status,
            h.event_time,
            ROW_NUMBER() OVER (
                PARTITION BY h.order_id
                ORDER BY h.event_time DESC,
                         h.shipment_event_id DESC
            ) AS rn
        FROM shipment_history h
    )
    WHERE rn = 1
) latest
ON (latest.order_id = o.order_id)
WHEN MATCHED THEN
    UPDATE SET
        o.status = latest.new_status,
        o.shipped_at = latest.event_time;
```

A tie-breaker is essential whenever timestamps can collide; `ORDER BY event_time DESC` alone leaves equal-timestamp ordering undefined.

## 22. UPDATE JOIN with Aggregates and Line Items

Recalculating order totals from line items:

```sql
WITH totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS calculated_total
    FROM order_items
    GROUP BY order_id
)
UPDATE orders AS o
SET total_amount = t.calculated_total
FROM totals AS t
WHERE t.order_id = o.order_id;
```

### 22.1. Why Aggregate First?

If an order has 5 items, joining directly yields 5 rows per order. Aggregating the source first produces exactly one `calculated_total` row per order.

### 22.2. Orders Without Line Items

An `INNER JOIN` against `totals` updates only orders with at least one item. To reset `total_amount` to 0 for orders with zero items, express it explicitly via a correlated subquery:

```sql
UPDATE orders AS o
SET total_amount = COALESCE((
    SELECT SUM(i.quantity * i.unit_price)
    FROM order_items AS i
    WHERE i.order_id = o.order_id
), 0);
```

`SUM` over an empty set returns `NULL`, so `COALESCE(..., 0)` sets the total to 0. Do this only if business rules define empty orders as having total 0.

## 23. Deleting Duplicates with EXISTS

An import table may contain duplicate records:

```text
customer_import
┌─────────┬───────────┬─────────────────────┐
│ row_id  │ email     │ imported_at         │
├─────────┼───────────┼─────────────────────┤
│ 1       │ a@x.test  │ 2026-11-01 09:00:00 │
│ 2       │ a@x.test  │ 2026-11-02 09:00:00 │
│ 3       │ b@x.test  │ 2026-11-01 10:00:00 │
└─────────┴───────────┴─────────────────────┘
```

To retain the newest row per `imported_at`, select older rows for deletion.

### 23.1. Preview

```sql
SELECT old.row_id, old.email, old.imported_at
FROM customer_import AS old
WHERE EXISTS (
    SELECT 1
    FROM customer_import AS newer
    WHERE newer.email = old.email
      AND (
          newer.imported_at > old.imported_at
          OR (
              newer.imported_at = old.imported_at
              AND newer.row_id > old.row_id
          )
      )
);
```

### 23.2. DELETE

```sql
DELETE FROM customer_import AS old
WHERE EXISTS (
    SELECT 1
    FROM customer_import AS newer
    WHERE newer.email = old.email
      AND (
          newer.imported_at > old.imported_at
          OR (
              newer.imported_at = old.imported_at
              AND newer.row_id > old.row_id
          )
      )
);
```

This syntax is relatively portable. It keeps the row with the newest `imported_at`, breaking ties by keeping the larger `row_id`.

If `email` is nullable, `newer.email = old.email` does not match two `NULL` emails. Decide whether `NULL`s belong to the same group; use `IS NOT DISTINCT FROM` where supported, or write:

```sql
newer.email = old.email
OR (newer.email IS NULL AND old.email IS NULL)
```

If email is required, enforce `NOT NULL` and a unique constraint after deduplication.

## 24. Anti-Join DELETE Syntax

Deleting orphan staging rows lacking a parent order:

```sql
DELETE FROM import_stage AS st
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.order_id = st.order_id
);
```

In MySQL or SQL Server, you can also write:

```sql
DELETE st
FROM import_stage AS st
LEFT JOIN orders AS o
    ON o.order_id = st.order_id
WHERE o.order_id IS NULL;
```

This is an anti-join. Always check the source primary key (`o.order_id`), never a nullable column.

## 25. Indexes for UPDATE JOIN and DELETE JOIN

Join-based DML often scans or joins many source and target rows. Proper indexes speed up matching.

### 25.1. Index Join Keys

```sql
CREATE INDEX idx_shipment_updates_order
    ON shipment_updates(order_id);
```

If `order_id` is already the primary key, an index already exists; avoid redundant indexes.

### 25.2. Index Filter Columns

```sql
CREATE INDEX idx_orders_status
    ON orders(status);

CREATE INDEX idx_import_stage_batch_imported
    ON import_stage(batch_id, imported);
```

Order composite index columns by predicate patterns, selectivity, and workload—do not blindly index every `WHERE` column.

### 25.3. Indexes for History Lookups

```sql
CREATE INDEX idx_shipment_history_order_time
    ON shipment_history(order_id, event_time DESC, shipment_event_id DESC);
```

This can speed up latest-event-per-order lookups depending on the planner and DBMS.

### 25.4. Indexes Add Write Overhead

`UPDATE` and `DELETE` must maintain affected indexes; excessive indexing slows DML and inflates storage and WAL/redo logs. Index based on real queries and verify execution plans.

### 25.5. Inspect Execution Plans

PostgreSQL:

```sql
EXPLAIN
UPDATE orders AS o
SET status = s.new_status
FROM shipment_updates AS s
WHERE s.order_id = o.order_id
  AND o.status = 'PENDING';
```

Never run `EXPLAIN ANALYZE` on production DML merely to view the plan: `ANALYZE` **actually executes** the statement. When measuring on test data, wrap in a rolled-back transaction and account for triggers/side effects.

SQL Server uses execution plans / `SET SHOWPLAN...`; MySQL supports `EXPLAIN` on DML depending on version; SQLite provides `EXPLAIN QUERY PLAN`. Syntax differs across engines.

## 26. UPDATE/DELETE JOIN on Large Tables

A single DML statement touching millions of rows can:

- Hold row locks for a long time.
- Generate massive WAL/redo volume.
- Bloat transaction logs.
- Cause replication lag.
- Create vacuum or undo pressure.
- Block concurrent traffic.
- Take a long time to roll back if aborted.

### 26.1. Batching in PostgreSQL

```sql
WITH batch AS (
    SELECT o.order_id
    FROM orders AS o
    JOIN shipment_updates AS s
        ON s.order_id = o.order_id
    WHERE o.status = 'PENDING'
    ORDER BY o.order_id
    LIMIT 500
    FOR UPDATE OF o SKIP LOCKED
)
UPDATE orders AS o
SET status = s.new_status,
    updated_at = CURRENT_TIMESTAMP
FROM batch AS b
JOIN shipment_updates AS s
    ON s.order_id = b.order_id
WHERE o.order_id = b.order_id
RETURNING o.order_id;
```

Workers repeat until zero rows remain. This PostgreSQL pattern requires transactions; `SKIP LOCKED` lets parallel workers skip rows already locked by other workers.

### 26.2. Batched DELETE in PostgreSQL

```sql
WITH batch AS (
    SELECT st.stage_id
    FROM import_stage AS st
    WHERE st.batch_id = 'BATCH-A'
      AND st.imported = TRUE
    ORDER BY st.stage_id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
DELETE FROM import_stage AS st
USING batch AS b
WHERE st.stage_id = b.stage_id
RETURNING st.stage_id;
```

### 26.3. Batching Alone Does Not Guarantee Zero Skips

If filter criteria shift between batches or new rows arrive, establish clear range rules: fixed batch IDs, upper timestamp/ID watermarks, conditional state transitions, checkpoints, and idempotency.

### 26.4. Do Not Commit Every Single Row Unnecessarily

Per-row commits increase round-trips and transaction overhead, whereas huge single transactions hurt concurrency and logs. Size batches according to throughput, rollback cost, lock duration, and atomicity requirements.

## 27. PreparedStatement and SQL Injection

Bind filter values as parameters:

```java
String sql = """
    UPDATE orders AS o
    SET status = s.new_status
    FROM shipment_updates AS s
    WHERE s.order_id = o.order_id
      AND o.status = ?
      AND o.customer_id = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, "PENDING");
    statement.setLong(2, customerId);
    int updated = statement.executeUpdate();
}
```

This example uses PostgreSQL syntax. Parameterization protects **values**; it cannot substitute table/column names or SQL keywords. When dynamic column or table selection is needed, allowlist identifiers from a fixed map—never concatenate raw user input.

`PreparedStatement` does not make an `UPDATE` safe from business logic bugs. You still must verify join keys, tenant scoping, status predicates, and affected row counts.

## 28. Safe DML Execution Workflow

1. Identify target and source tables.
2. Verify the source is unique or aggregated per target key.
3. Run a preview `SELECT` with the exact same join and filter conditions.
4. Check row counts and sample rows.
5. Check foreign keys, triggers, cascades, and side effects.
6. Open a transaction or use appropriate batching.
7. Execute DML with tightly scoped predicates.
8. Verify update counts / `RETURNING` / `OUTPUT`.
9. Roll back if unexpected; commit if verified.
10. Record audit logs/metrics and monitor locks, replication lag, and transaction logs.

A preview `SELECT` does not stop another transaction from modifying rows afterward. When stability is critical, use transaction isolation, row locks, optimistic version checks, or atomic conditional predicates inside DML.

Before bulk deletes, verify backup/PITR recoverability, staging/audit copies, whether soft-delete is safer first, and whether batching allows verifying progress incrementally.

## 29. Comparing Alternative Approaches

| Requirement | Typical Best Fit | Notes |
|---|---|---|
| Update target from a single source row | `UPDATE JOIN`/`FROM` | Ensure one source row per target |
| Only test whether a matching source exists | `EXISTS` | No join needed when not copying columns |
| Delete targets with a matching source | `DELETE JOIN`/`USING` or `EXISTS` | Confirm target table carefully |
| Delete targets lacking a source match | `NOT EXISTS` | Avoids `NOT IN` `NULL` trap |
| Source has multiple rows to summarize | Aggregate subquery/CTE | `GROUP BY` target key |
| Pick newest source row | `ROW_NUMBER()`/subquery | Include a deterministic tie-breaker |
| Upsert source into target | `MERGE` or DB-specific upsert | Major differences across DBMSs |
| Portable conditional single-table update | `UPDATE` with `WHERE EXISTS` | Very portable |
| Retention-based cleanup | Batched/ranged/partitioned `DELETE` | Watch logs and locks |
| Soft delete preserving history | `UPDATE deleted_at` | Read queries must filter consistently |

### 29.1. When to Choose EXISTS Over JOIN

When you do not need source column values and only need an existence check:

```sql
UPDATE orders AS o
SET status = 'READY'
WHERE o.status = 'PENDING'
  AND EXISTS (
      SELECT 1
      FROM shipment_updates AS s
      WHERE s.order_id = o.order_id
  );
```

This states the intent clearly: "update orders having at least one shipment update." Optimizers routinely turn `EXISTS` into an efficient semi-join.

### 29.2. When Do Correlated Subqueries Fit?

When assigning one or a few scalar values from a source and you want the database to error if multiple source rows match. Pair with `WHERE EXISTS` so unmatched targets are not overwritten with `NULL`.

### 29.3. When Does MERGE Fit?

When business logic genuinely performs match-based synchronization/upsert and the target DBMS supports the required version and semantics. Never choose `MERGE` merely because it looks "more powerful than `UPDATE`."

## 30. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using MySQL `UPDATE ... JOIN` on PostgreSQL | Syntax error | Switch to `UPDATE ... FROM` |
| Using `DELETE t FROM` on PostgreSQL | Syntax error | Use `DELETE FROM t USING ...` |
| Using `DELETE JOIN` on SQLite/Oracle | Unsupported grammar | Use `EXISTS` |
| Confusing target alias | Updates/deletes wrong table | Verify target alias immediately after `UPDATE`/`DELETE` |
| Incomplete join condition | Updates too many wrong rows | Include full unique/tenant keys |
| Multiple sources matching one target | Nondeterministic values or error | Aggregate, enforce unique keys, or use `ROW_NUMBER` |
| Using `LEFT JOIN` and assigning `NULL` | Overwrites target data unintentionally | Check source existence or `NULL` policy |
| Checking a nullable column for anti-join | Misclassifies matched rows as unmatched | Check source primary key `IS NULL` |
| Using `NOT IN` when subquery has `NULL` | Deletes nothing unexpectedly | Use `NOT EXISTS` |
| Deleting parents while children exist | Foreign-key violation | Delete children, deliberate cascade, or soft delete |
| Skipping preview | Unknown blast radius | Run `SELECT` with identical joins/filters first |
| Assuming preview `SELECT` locks rows | Data changes before DML | Use transactions, locks, or version checks |
| Ignoring update count | Silent no-ops or massive over-updates | Compare against expected counts |
| Assuming matched count equals changed count | Misreads counts on unchanged rows | Check driver/DBMS counting semantics |
| Updating millions of rows in one transaction | Lock/log/replication strain | Batch or partition |
| Treating `MERGE` as portable syntax | Syntax/semantics failures | Write dialect adapters |
| Running `MERGE` on duplicate source keys | Duplicate/ambiguous match errors | Deduplicate source first |
| Thinking CTEs lock data automatically | Concurrency races still happen | Choose explicit isolation and locks |
| Binding column names as parameters | Fails or evaluates as constant | Allowlist identifiers |
| Enabling `ON DELETE CASCADE` just to silence FK errors | Unintended cascading data loss | Design FKs around business rules |

## 31. Self-Practice Exercises

Exercises use the `customers`, `orders`, `shipment_updates`, and `import_stage` schema from Section 3. Run SQL only in a matching test database; never run sample `DELETE`/`UPDATE` queries on production.

### Exercise 1 — Identify the Target

In "update `orders.status` from `shipment_updates.new_status`," which table is the target, which is the source, and what is the join key?

### Exercise 2 — MySQL UPDATE JOIN

Write a MySQL query updating `status` and `shipped_at` for `PENDING` orders from `shipment_updates`.

### Exercise 3 — SQL Server UPDATE FROM

Rewrite Exercise 2 for SQL Server using aliases `o` and `s`. Add `OUTPUT` returning ID and old/new statuses.

### Exercise 4 — PostgreSQL UPDATE FROM

Rewrite Exercise 2 for PostgreSQL and use `RETURNING` to return updated rows.

### Exercise 5 — SQLite UPDATE FROM

Write the SQLite 3.33+ equivalent. What is the key syntactic difference regarding source placement?

### Exercise 6 — Oracle Correlated UPDATE

Write an Oracle query updating `status` and `shipped_at` via a scalar subquery. Why is `WHERE EXISTS` required?

### Exercise 7 — Oracle MERGE

Write `MERGE INTO orders` from `shipment_updates` updating matched `PENDING` orders.

### Exercise 8 — MySQL DELETE JOIN

Write a MySQL query deleting imported `BATCH-A` staging rows whose orders are `SHIPPED` or `DELIVERED`.

### Exercise 9 — SQL Server DELETE JOIN

Write the SQL Server equivalent. Which alias is the deleted target?

### Exercise 10 — PostgreSQL DELETE USING

Write the PostgreSQL equivalent adding `RETURNING stage_id`.

### Exercise 11 — SQLite/Oracle DELETE EXISTS

Write the portable `DELETE ... WHERE EXISTS` alternative.

### Exercise 12 — Anti-Join

Delete staging rows with no matching order using `NOT EXISTS`. Why is this safer than `NOT IN`?

### Exercise 13 — Duplicate Source Rows

If `shipment_updates` contains two rows with `order_id=1001` and different `new_status` values, what can happen in PostgreSQL `UPDATE FROM`? Propose two fixes.

### Exercise 14 — Aggregated Source

Write a CTE summing `order_items.quantity * unit_price` by `order_id`, then update `orders.total_amount` in PostgreSQL.

### Exercise 15 — LEFT JOIN and NULL

In MySQL, write an `UPDATE` using `LEFT JOIN` that preserves existing `shipped_at` when the source lacks a timestamp. When is `COALESCE` semantically wrong?

### Exercise 16 — MySQL Multi-Table UPDATE

Write a MySQL query updating both `orders.status` and `shipment_updates.received_at`. Why should you not assume this syntax is portable?

### Exercise 17 — SQL Server OUTPUT

Explain `deleted.status` and `inserted.status` inside `UPDATE ... OUTPUT`.

### Exercise 18 — PostgreSQL RETURNING

What can `RETURNING` return after `UPDATE`/`DELETE`? Does it commit the transaction automatically?

### Exercise 19 — Preview Check

Write a `SELECT` preview showing exact rows to be deleted from `import_stage` for `BATCH-A`, `imported=TRUE`, and shipped/delivered orders. Then write the PostgreSQL `DELETE`.

### Exercise 20 — NOT IN and NULL

Explain why a single `NULL` in a subquery can cause `NOT IN` to match zero rows unexpectedly.

### Exercise 21 — Oracle Scalar Subquery

What happens if an Oracle scalar subquery returns two rows for one target row? How do you guarantee a single-row source?

### Exercise 22 — ROW_NUMBER

Write a query selecting the newest shipment event per order using `ROW_NUMBER()`. Why is a tie-breaker needed?

### Exercise 23 — MERGE Syntax

Name the DBMSs in this lesson supporting `MERGE`, and explain why MySQL does not share the same `MERGE INTO` syntax as Oracle/PostgreSQL.

### Exercise 24 — Foreign Keys

Delete an order referenced by `order_items`. List three handling approaches and the risk of `ON DELETE CASCADE`.

### Exercise 25 — Row Counts

An `UPDATE` expected to touch 3 rows reports a JDBC update count of 30,000. What do you do before committing?

### Exercise 26 — Concurrency

Why does a preview `SELECT` before `UPDATE` fail to prevent concurrent transactions from changing rows? Name protective mechanisms.

### Exercise 27 — Batched DML

A `DELETE` must remove 10 million staging rows. List benefits and risks of batching 500 rows per transaction.

### Exercise 28 — Syntax Matching

Match each DBMS to its corresponding syntax:

| DBMS | Syntax |
|---|---|
| MySQL | ? |
| SQL Server | ? |
| PostgreSQL | ? |
| SQLite | ? |
| Oracle | ? |

<details>
<summary>Suggested Answers and Solutions</summary>

**Exercise 1:** `orders` is the target; `shipment_updates` is the source; `order_id` is the join key.

**Exercise 2 — MySQL:**

```sql
UPDATE orders AS o
JOIN shipment_updates AS s
    ON s.order_id = o.order_id
SET
    o.status = s.new_status,
    o.shipped_at = s.new_shipped_at,
    o.updated_at = CURRENT_TIMESTAMP
WHERE o.status = 'PENDING';
```

**Exercise 3 — SQL Server:**

```sql
UPDATE o
SET
    status = s.new_status,
    shipped_at = s.new_shipped_at,
    updated_at = SYSUTCDATETIME()
OUTPUT
    inserted.order_id,
    deleted.status AS old_status,
    inserted.status AS new_status
FROM dbo.orders AS o
JOIN dbo.shipment_updates AS s
    ON s.order_id = o.order_id
WHERE o.status = 'PENDING';
```

`o` is the target; `deleted` holds pre-update values and `inserted` holds post-update values.

**Exercise 4 — PostgreSQL:**

```sql
UPDATE orders AS o
SET status = s.new_status,
    shipped_at = s.new_shipped_at,
    updated_at = CURRENT_TIMESTAMP
FROM shipment_updates AS s
WHERE s.order_id = o.order_id
  AND o.status = 'PENDING'
RETURNING o.order_id, o.status, o.shipped_at;
```

**Exercise 5 — SQLite 3.33+:**

```sql
UPDATE orders AS o
SET status = s.new_status,
    shipped_at = s.new_shipped_at,
    updated_at = CURRENT_TIMESTAMP
FROM shipment_updates AS s
WHERE s.order_id = o.order_id
  AND o.status = 'PENDING';
```

The target follows `UPDATE`; source tables appear in `FROM`.

**Exercise 6 — Oracle:**

```sql
UPDATE orders o
SET (status, shipped_at) = (
    SELECT s.new_status, s.new_shipped_at
    FROM shipment_updates s
    WHERE s.order_id = o.order_id
)
WHERE o.status = 'PENDING'
  AND EXISTS (
      SELECT 1 FROM shipment_updates s
      WHERE s.order_id = o.order_id
  );
```

`EXISTS` prevents unmatched target rows from being overwritten with `NULL` by the scalar subquery.

**Exercise 7 — Oracle MERGE:**

```sql
MERGE INTO orders o
USING shipment_updates s
ON (o.order_id = s.order_id)
WHEN MATCHED THEN
    UPDATE SET
        o.status = s.new_status,
        o.shipped_at = s.new_shipped_at
    WHERE o.status = 'PENDING';
```

**Exercise 8 — MySQL:**

```sql
DELETE st
FROM import_stage AS st
JOIN orders AS o
    ON o.order_id = st.order_id
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND o.status IN ('SHIPPED', 'DELIVERED');
```

**Exercise 9 — SQL Server:**

```sql
DELETE st
FROM dbo.import_stage AS st
JOIN dbo.orders AS o
    ON o.order_id = st.order_id
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = 1
  AND o.status IN ('SHIPPED', 'DELIVERED');
```

`st` is the deleted target.

**Exercise 10 — PostgreSQL:**

```sql
DELETE FROM import_stage AS st
USING orders AS o
WHERE o.order_id = st.order_id
  AND st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND o.status IN ('SHIPPED', 'DELIVERED')
RETURNING st.stage_id;
```

**Exercise 11 — SQLite/Oracle:**

```sql
DELETE FROM import_stage st
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = 1
  AND EXISTS (
      SELECT 1
      FROM orders o
      WHERE o.order_id = st.order_id
        AND o.status IN ('SHIPPED', 'DELIVERED')
  );
```

**Exercise 12:** `NOT EXISTS` expresses absence of matching rows directly. `NOT IN` with a `NULL` in the subquery evaluates to `UNKNOWN`, failing `WHERE`'s `TRUE` requirement.

**Exercise 13:** PostgreSQL applies an unspecified matching source row to the target. Fixes: enforce a unique constraint if 1-to-1, or aggregate/`ROW_NUMBER()` with a deterministic tie-breaker to leave one source row.

**Exercise 14:**

```sql
WITH totals AS (
    SELECT order_id,
           SUM(quantity * unit_price) AS total
    FROM order_items
    GROUP BY order_id
)
UPDATE orders AS o
SET total_amount = t.total
FROM totals AS t
WHERE t.order_id = o.order_id;
```

**Exercise 15 — MySQL:**

```sql
UPDATE orders AS o
LEFT JOIN shipment_updates AS s
    ON s.order_id = o.order_id
SET o.shipped_at = COALESCE(s.new_shipped_at, o.shipped_at)
WHERE o.status = 'PENDING';
```

Do not use `COALESCE` if a `NULL` from the source means clearing the old timestamp or if you must distinguish missing source rows from source rows carrying `NULL`.

**Exercise 16 — MySQL:**

```sql
UPDATE orders AS o
JOIN shipment_updates AS s
    ON s.order_id = o.order_id
SET o.status = s.new_status,
    s.received_at = CURRENT_TIMESTAMP
WHERE o.status = 'PENDING';
```

MySQL supports multi-table `UPDATE`; other DBMSs normally update only a single designated target.

**Exercise 17:** `deleted` is the pre-`UPDATE` row image; `inserted` is the post-`UPDATE` row image.

**Exercise 18:** PostgreSQL `RETURNING` emits columns/expressions from modified rows; it does not auto-commit. Transaction boundaries remain managed by the caller.

**Exercise 19:**

```sql
SELECT st.stage_id, st.order_id
FROM import_stage st
JOIN orders o ON o.order_id = st.order_id
WHERE st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND o.status IN ('SHIPPED', 'DELIVERED');

DELETE FROM import_stage st
USING orders o
WHERE o.order_id = st.order_id
  AND st.batch_id = 'BATCH-A'
  AND st.imported = TRUE
  AND o.status IN ('SHIPPED', 'DELIVERED')
RETURNING st.stage_id;
```

**Exercise 20:** Comparing against a set containing `NULL` via `NOT IN` evaluates to `UNKNOWN`. Because `WHERE` keeps only `TRUE`, intended rows drop out. `NOT EXISTS` avoids this trap.

**Exercise 21:** Oracle raises a single-row subquery error (typically `ORA-01427`). Enforce unique keys, aggregate, or filter `ROW_NUMBER() ... WHERE rn=1`.

**Exercise 22:**

```sql
SELECT *
FROM (
    SELECT h.*,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY event_time DESC, shipment_event_id DESC
           ) AS rn
    FROM shipment_history h
) ranked
WHERE rn = 1;
```

A tie-breaker guarantees deterministic ordering when timestamps match.

**Exercise 23:** Oracle, SQL Server, and PostgreSQL 15+ support `MERGE`; MySQL uses `INSERT ... ON DUPLICATE KEY UPDATE` and separate `UPDATE`/`INSERT` syntax rather than `MERGE INTO`.

**Exercise 24:** Delete children before parents in a transaction; use `ON DELETE CASCADE` if cascading deletion matches business rules; or use soft deletes. `ON DELETE CASCADE` risks unexpectedly wiping large dependent subtrees if misapplied.

**Exercise 25:** Do not commit. Check target/source tables, join/filter conditions, tenant keys, and previews; roll back if the transaction is still open and scope is wrong.

**Exercise 26:** Preview `SELECT` does not lock rows; concurrent transactions can mutate data before DML runs. Use row locks, stricter isolation, optimistic versioning, or atomic conditional update predicates.

**Exercise 27:** Smaller batches reduce lock duration, log spikes, and per-transaction rollback cost, yet increase transaction count and round-trips while requiring checkpoints to avoid skips. 500 is a starting point to benchmark, not a fixed optimum.

**Exercise 28:**

| DBMS | Syntax |
|---|---|
| MySQL | `UPDATE t JOIN s ON ... SET ...`; `DELETE t FROM t JOIN s ...` |
| SQL Server | `UPDATE t SET ... FROM t JOIN s ...`; `DELETE t FROM t JOIN s ...` |
| PostgreSQL | `UPDATE t SET ... FROM s WHERE ...`; `DELETE FROM t USING s WHERE ...` |
| SQLite | `UPDATE t SET ... FROM s WHERE ...`; `DELETE` via `WHERE EXISTS` |
| Oracle | `UPDATE` via correlated subquery/`MERGE`; `DELETE` via `WHERE EXISTS` |

</details>

## 32. Cross-DBMS Syntax Selection Checklist

Before writing DML for a multi-database application, determine:

1. Which DBMS and exact version are targeted?
2. Which table is the target?
3. Is the source table unique on the target key?
4. Do you need to copy source values or merely test existence?
5. Can `EXISTS` express the logic more clearly?
6. If multiple source rows exist, how should they be aggregated or ranked to one latest row?
7. Does the engine use `JOIN`, `FROM`, `USING`, `MERGE`, or correlated subqueries?
8. Is `RETURNING`/`OUTPUT` available to inspect modified rows?
9. Does a source `NULL` mean keep, clear, or invalid?
10. What foreign keys, triggers, cascades, and side effects apply?
11. Do expected row counts match actual update counts?
12. Are transactions, row locks, optimistic versions, or batching needed?
13. Which indexes support the join keys and filters?
14. Are integration tests running on the real target DBMS and driver?

### 32.1. Quick Mnemonic

- **MySQL:** `UPDATE target JOIN source ... SET ...`; `DELETE target_alias FROM ... JOIN ...`.
- **SQL Server:** `UPDATE alias SET ... FROM target alias JOIN source`; `DELETE alias FROM ... JOIN ...`.
- **PostgreSQL:** `UPDATE target SET ... FROM source WHERE ...`; `DELETE FROM target USING source WHERE ...`.
- **SQLite:** `UPDATE target SET ... FROM source WHERE ...` (3.33+); `DELETE` via `EXISTS`.
- **Oracle:** `UPDATE` via correlated subquery or `MERGE`; `DELETE` via `EXISTS`.

## 33. Conclusion

`UPDATE JOIN` and `DELETE JOIN` modify one table based on data in another, making them essential for status synchronization, rollups, imports, and cleanup. Yet syntax varies widely across engines:

```text
MySQL       UPDATE ... JOIN ... SET ...
SQL Server  UPDATE ... SET ... FROM ... JOIN ...
PostgreSQL  UPDATE ... SET ... FROM ...
SQLite      UPDATE ... SET ... FROM ...   (3.33+)
Oracle      UPDATE ... SET (subquery) / MERGE

MySQL       DELETE target FROM ... JOIN ...
SQL Server  DELETE target FROM ... JOIN ...
PostgreSQL  DELETE FROM target USING ...
SQLite      DELETE FROM target WHERE EXISTS (...)
Oracle      DELETE FROM target WHERE EXISTS (...)
```

Remember four principles:

1. **Identify target and source explicitly:** make it unambiguous which table mutates and which supplies values or filters.
2. **Guarantee one matching source row per target when assigning values:** use unique keys, aggregation, or `ROW_NUMBER()` with a tie-breaker; never depend on an arbitrary match.
3. **Use DBMS-appropriate syntax:** when portability matters, prefer `EXISTS`, `NOT EXISTS`, or correlated subqueries where semantics fit; never assume `UPDATE JOIN`/`DELETE JOIN` is universal SQL.
4. **Preview and control transactions:** verify affected rows, row counts, foreign keys, locks, and side effects; roll back if scope is wrong, and commit only once verified.

A solid `UPDATE`/`DELETE` is not merely syntactically valid. It modifies **the right table, the right rows, the right values, and the right row count**, while remaining verifiable and recoverable if anything goes wrong.
