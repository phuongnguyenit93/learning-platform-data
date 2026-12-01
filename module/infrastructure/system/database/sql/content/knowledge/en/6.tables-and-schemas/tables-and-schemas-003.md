# Creating Tables from Queries and Structure-Copying Limitations

A `SELECT` statement can produce a result set containing the columns and rows we want to analyze. When you want to **persist that result as a new physical table**, many database management systems support `CREATE TABLE ... AS SELECT ...`, commonly referred to as **CTAS** (*Create Table As Select*).

However, creating a table from a query **does not mean copying the complete structure of the source table**. The new table typically receives the columns and data produced by the `SELECT` result, but many important properties—such as primary keys, foreign keys, `UNIQUE`, `CHECK`, default values, auto-generated columns, indexes, and triggers—may not be carried over.

This lesson belongs to the topic **Database SQL → Tables and Schemas**. The main focus is executing CTAS, reading the resulting schema accurately, identifying what is not copied, and choosing the right table-creation method when structure must be preserved.

The practical examples use **PostgreSQL** for a consistent syntax and output set. The final section outlines notable differences in MySQL, SQL Server, and SQLite.

## 1. Distinguishing a query result from a new table

Consider the following three statements:

~~~sql
-- 1. Read data only: does not create a table.
SELECT sku, price
FROM lab_products;

-- 2. Create a new table and store the query result in it.
CREATE TABLE lab_product_prices AS
SELECT sku, price
FROM lab_products;

-- 3. Create a table with an explicitly declared structure.
CREATE TABLE lab_product_prices_manual (
    sku VARCHAR(20) NOT NULL,
    price NUMERIC(10, 2) NOT NULL
);
~~~

These are **three independent illustrative scenarios**, not a ready-to-run script: the `lab_products` table must exist beforehand, and the two target-table creation statements would collide on table names if executed together in one database. Section 2 prepares the source table before running CTAS.

| Approach | Creates a physical table? | Inserts data immediately? | Where does the column structure come from? |
| --- | --- | --- | --- |
| `SELECT ...` | No | No | Temporary query result |
| `CREATE TABLE ... AS SELECT ...` | Yes | Yes, unless specified not to load data | Column/type list of the `SELECT` result |
| `CREATE TABLE ... (column definitions)` | Yes | No | Column declarations and constraints defined by the author |

CTAS combines two ideas: **creating a table object** and **loading data from a query**. The new table is an independent object that can be queried, updated, or granted permissions separately. It does not automatically stay synchronized with the source table.

## 2. Preparing a source table with constraints for practice

In a test PostgreSQL database, create a product table named `lab_products`. Run this setup snippet **only once on a database that does not already have a table with that name**:

~~~sql
CREATE TABLE lab_products (
    product_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(20) NOT NULL UNIQUE,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
    status VARCHAR(12) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE INDEX lab_products_price_idx
    ON lab_products (price);

INSERT INTO lab_products (sku, price, stock, status)
VALUES
    ('BOOK-01', 120000.00, 5, 'ACTIVE'),
    ('PEN-02',   10000.00, 0, 'ACTIVE'),
    ('BAG-03',  350000.00, 2, 'INACTIVE'),
    ('NOTE-04',  45000.00, 3, 'ACTIVE');
~~~

This snippet creates a table with properties we will inspect after copying:

- `product_id`: auto-generated integer column via `IDENTITY`, and also the **primary key**.
- `sku`: product code string, required and **unique** via `NOT NULL UNIQUE`.
- `price`: number with two decimal places, non-negative via `CHECK (price >= 0)`.
- `stock`: integer, non-negative, defaulting to `0` when omitted.
- `status`: defaults to `ACTIVE`, allowing only `ACTIVE` or `INACTIVE`.
- `lab_products_price_idx`: an explicit index declared on the price column.

Inspect the source table:

~~~sql
SELECT product_id, sku, price, stock, status
FROM lab_products
ORDER BY product_id;
~~~

If created fresh from scratch, the `IDENTITY`-assigned IDs will be 1 through 4:

| product_id | sku | price | stock | status |
| ---: | --- | ---: | ---: | --- |
| 1 | BOOK-01 | 120000.00 | 5 | ACTIVE |
| 2 | PEN-02 | 10000.00 | 0 | ACTIVE |
| 3 | BAG-03 | 350000.00 | 2 | INACTIVE |
| 4 | NOTE-04 | 45000.00 | 3 | ACTIVE |

The source contains four products, but only two are both `ACTIVE` and have positive stock.

## 3. Creating a table directly from SELECT with CTAS

### 3.1. General syntax

Common syntax pattern:

~~~sql
CREATE TABLE ten_bang_moi AS
SELECT cot_1, cot_2, bieu_thuc AS cot_moi
FROM ten_bang_nguon
WHERE dieu_kien;
~~~

The table name after `CREATE TABLE` is the object to be created; everything after `AS` is the query determining the **column list and initial row set** of that table.

### 3.2. An example with filtering and a computed column

Run:

~~~sql
CREATE TABLE lab_active_inventory AS
SELECT
    product_id,
    sku,
    price,
    stock,
    status,
    price * stock AS inventory_value
FROM lab_products
WHERE status = 'ACTIVE'
  AND stock > 0;
~~~

Then read the new table:

~~~sql
SELECT
    product_id,
    sku,
    price,
    stock,
    status,
    inventory_value
FROM lab_active_inventory
ORDER BY product_id;
~~~

Expected result:

| product_id | sku | price | stock | status | inventory_value |
| ---: | --- | ---: | ---: | --- | ---: |
| 1 | BOOK-01 | 120000.00 | 5 | ACTIVE | 600000.00 |
| 4 | NOTE-04 | 45000.00 | 3 | ACTIVE | 135000.00 |

Four observations stand out from this result:

1. **Only rows matching `WHERE` are inserted** into the new table. PEN-02 and BAG-03 are absent from the target table.
2. **Only columns returned by `SELECT` appear** in the target table. If you omit `status` from the select list, the new table will not have that column.
3. The expression `price * stock AS inventory_value` creates a new column named `inventory_value`, whose data type is inferred by the DBMS from the expression. It is the **value calculated when the query ran**, not a formula that recalculates automatically when `price` changes.
4. `product_id` in the target table receives values 1 and 4 from the source **data**. That does **not** mean the new table retains the primary key definition or automatic ID generation.

Diagram:

~~~text
lab_products (4 rows)
  product_id, sku, price, stock, status
                 |
                 | SELECT ... WHERE status='ACTIVE' AND stock>0
                 |          + (price * stock) AS inventory_value
                 v
lab_active_inventory (2 rows)
  product_id, sku, price, stock, status, inventory_value

=> SELECT result is written to a new table at execution time.
=> Structural rules of the source table do not automatically carry over.
~~~

## 4. What does CTAS copy, and what does it not copy?

With **PostgreSQL `CREATE TABLE AS SELECT`**, the target table receives **the columns, inferred data types, and data** of the query result. It is not a full schema copy of the source table.

| Component | `lab_products` (source) | `lab_active_inventory` created by CTAS | Key takeaway |
| --- | --- | --- | --- |
| Column names and order | Per source `CREATE TABLE` | Per expression list in `SELECT` | You can pick fewer columns, rename, or reorder them |
| Column types | Declared by source DDL | Inferred from each expression's result type | Computed columns derive types from expressions, having no single "source column" |
| Data | Four initial rows | Two rows matching `WHERE` | Can filter, join, group, or transform data |
| `PRIMARY KEY` | `product_id` | **None** | Current values looking unique do not make it a primary key |
| `UNIQUE` | `sku` | **None** | Target table can accept duplicate SKUs |
| `NOT NULL` | Multiple columns | **Not carried over** | Target columns do not automatically inherit required-value enforcement |
| `CHECK` | Price, stock, and status | **None** | Does not automatically block negative prices or out-of-list statuses |
| `DEFAULT` | `stock = 0`, `status = 'ACTIVE'` | **None** | Omitting columns on `INSERT` may yield `NULL` unless redeclared |
| `IDENTITY` | Auto-generated `product_id` | **None** | Selecting ID values only copies **values** |
| Explicit indexes | `lab_products_price_idx` | **Does not have this index** | Query plans and performance may change |
| Foreign keys, triggers, permissions | Dependent on source table | **Not automatically copied in full** | Must be configured according to target table needs |

The most important takeaway: **matching column names and matching current data are not enough to say two tables have the same structure**. Constraints and indexes are table metadata, not rows returned by `SELECT`.

### 4.1. Verifying with a test insert and ROLLBACK

In the source table, you cannot insert a negative price because of `CHECK (price >= 0)`, nor can `product_id` be `NULL` due to primary key/identity constraints. In the CTAS target table, those constraints do not exist.

You can verify this in a **PostgreSQL test database** inside a transaction so no bad row is left behind:

~~~sql
BEGIN;

INSERT INTO lab_active_inventory
    (product_id, sku, price, stock, status, inventory_value)
VALUES
    (NULL, 'INVALID-TEST', -5.00, -1, NULL, 5.00);

SELECT product_id, sku, price, stock, status
FROM lab_active_inventory
WHERE sku = 'INVALID-TEST';

ROLLBACK;
~~~

Inside the transaction, the `INSERT` succeeds: the values still fit the **column data types**, while the `PRIMARY KEY`, `NOT NULL`, and `CHECK` rules of the source table are absent on the target table. `ROLLBACK` discards the uncommitted test row. On other DBMSs, DDL/transaction behavior may differ; this example is for PostgreSQL.

This example illustrates that **data types** and **data constraints** are two separate layers of validation. A price column accepting a negative number is still a valid numeric type; only `CHECK` enforces the rule "price is non-negative."

### 4.2. Inspecting metadata instead of guessing from column names

You can compare column metadata of both tables in PostgreSQL:

~~~sql
SELECT
    table_name,
    ordinal_position,
    column_name,
    data_type,
    is_nullable,
    column_default,
    is_identity
FROM information_schema.columns
WHERE table_schema = current_schema()
  AND table_name IN ('lab_products', 'lab_active_inventory')
ORDER BY table_name, ordinal_position;
~~~

The output shows the columns, nullability, default values, and identity attributes. Simply inspecting `SELECT *` on both tables cannot reveal these differences completely.

To inspect indexes in PostgreSQL:

~~~sql
SELECT tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = current_schema()
  AND tablename IN ('lab_products', 'lab_active_inventory')
ORDER BY tablename, indexname;
~~~

The source table will show indexes for the primary key, the `sku` unique constraint, and the explicitly created price index. The CTAS target table does not automatically have those indexes.

In `psql`, the meta-commands `\d lab_products` and `\d lab_active_inventory` also inspect structure, though `\d` is a **`psql` client command**, not SQL runnable across all tools.

## 5. Creating a table with only the SELECT column structure, inserting no rows

PostgreSQL allows appending `WITH NO DATA` to CTAS:

~~~sql
CREATE TABLE lab_active_inventory_empty AS
SELECT
    product_id,
    sku,
    price,
    stock,
    status,
    price * stock AS inventory_value
FROM lab_products
WHERE status = 'ACTIVE'
  AND stock > 0
WITH NO DATA;
~~~

Verify:

~~~sql
SELECT COUNT(*) AS so_hang
FROM lab_active_inventory_empty;
~~~

The result is **0**. The new table still has the columns from the `SELECT` list, but contains no data yet. The name `WITH NO DATA` can mislead readers into thinking it means "copy the original schema"; in reality, it only means **do not populate query rows when creating the table**. Constraints, defaults, identity, and indexes from `lab_products` still do not carry over.

A common pattern in DBMSs without `WITH NO DATA` for CTAS is choosing an always-false predicate:

~~~sql
-- A common pattern, though you still need to check the SQL dialect.
CREATE TABLE lab_products_empty_query AS
SELECT product_id, sku, price, stock, status
FROM lab_products
WHERE 1 = 0;
~~~

This creates an empty table in many DBMSs; it likewise **copies only the structure of the SELECT result** and does not guarantee preserving all source table attributes.

## 6. When you want to preserve the schema, use an alternative to CTAS

### 6.1. Create the table with explicit DDL, then insert data

If the new table needs its own rules enforced, define them first:

~~~sql
CREATE TABLE lab_active_inventory_checked (
    product_id INTEGER PRIMARY KEY,
    sku VARCHAR(20) NOT NULL UNIQUE,
    price NUMERIC(10, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL CHECK (stock >= 0),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('ACTIVE', 'INACTIVE')),
    inventory_value NUMERIC(20, 2) NOT NULL
);

INSERT INTO lab_active_inventory_checked
    (product_id, sku, price, stock, status, inventory_value)
SELECT
    product_id,
    sku,
    price,
    stock,
    status,
    price * stock
FROM lab_products
WHERE status = 'ACTIVE'
  AND stock > 0;
~~~

With this approach, the **target table's DDL** is responsible for structure and constraints; `INSERT ... SELECT` is solely responsible for loading data. We can choose `NUMERIC(20, 2)` for inventory value because multiplying price by quantity may require a larger range than the unit price column.

The target table in the example is designed to keep `product_id` matching the source data. If the goal is to generate new IDs for each record, adjust the declaration and `INSERT` column list according to the design rather than copying IDs mechanically.

### 6.2. PostgreSQL CREATE TABLE ... LIKE ... INCLUDING ALL

When you need to create a table whose structure closely resembles an existing table, PostgreSQL supports:

~~~sql
CREATE TABLE lab_products_like (
    LIKE lab_products INCLUDING ALL
);
~~~

Unlike CTAS, `LIKE` is a mechanism for **copying column definitions and many schema attributes**. With `INCLUDING ALL`, PostgreSQL copies supported attribute groups such as default values, `CHECK` constraints, identity/generated definitions, indexes, and related column properties. `NOT NULL` constraints are also copied. Notably, an identity column in the new table gets its own separate sequence.

However, `INCLUDING ALL` **is not an absolute clone of the entire object**: foreign keys, triggers, access privileges, dependencies, and several related objects are not automatically replicated by this syntax alone. In particular, legacy sequence-backed defaults like `SERIAL` may require checking to avoid unintentionally sharing a sequence.

After creating the table, use `INSERT ... SELECT` to load data:

~~~sql
-- Omit product_id so the new table's IDENTITY generates values.
INSERT INTO lab_products_like (sku, price, stock, status)
SELECT sku, price, stock, status
FROM lab_products;
~~~

Here the target table generates new `product_id` values. With freshly created test data, the values might coincidentally match the source IDs, but **that should not be treated as a guarantee of identity preservation**. If original IDs must be preserved, design explicit insert handling and manage the sequence/identity accordingly.

Quick comparison:

| Goal | Approach |
| --- | --- |
| Quickly save a result set, possibly changing columns/calculations/aggregations | `CREATE TABLE ... AS SELECT ...` |
| Create an empty table with the columns of a query result | CTAS `WITH NO DATA` (PostgreSQL) |
| Create a table with explicitly designed constraints, indexes, types, and defaults | `CREATE TABLE` with column definitions, then `INSERT ... SELECT` |
| Clone many schema attributes from a source table in PostgreSQL | `CREATE TABLE ... (LIKE ... INCLUDING ALL)`, then insert data if needed |
| Copy nearly the whole object including foreign keys, triggers, permissions, and related config | Use explicit DDL/migrations or schema-dump tools designed for the specific DBMS; verify each object |

## 7. CTAS from expressions, JOIN, and GROUP BY

CTAS does not restrict the query to plain columns from a single table. Any valid `SELECT` query returning a well-defined set of columns can serve as the source for creating a table, within the DBMS's capabilities.

### 7.1. Aggregating data into a summary table

For example, to create a table summarizing inventory by status:

~~~sql
CREATE TABLE lab_inventory_by_status AS
SELECT
    status,
    COUNT(*) AS product_count,
    SUM(price * stock) AS total_inventory_value
FROM lab_products
GROUP BY status;
~~~

Read in deterministic order:

~~~sql
SELECT status, product_count, total_inventory_value
FROM lab_inventory_by_status
ORDER BY status;
~~~

Expected result:

| status | product_count | total_inventory_value |
| --- | ---: | ---: |
| ACTIVE | 3 | 735000.00 |
| INACTIVE | 1 | 700000.00 |

`product_count` comes from `COUNT(*)`, and `total_inventory_value` comes from `SUM(price * stock)`. These two columns take types from the **aggregate function** results, not necessarily matching the type of any single column in the source table.

This is a **materialized summary table at creation time**, not a live report definition that updates automatically whenever prices or quantities change.

### 7.2. Creating a table from JOIN and duplicate column names

In multi-table queries, `SELECT *` can return multiple columns with the same name such as `id` or `status`. A target table must have **valid, unique column names**; PostgreSQL can reject CTAS if the result contains duplicate names.

The proper pattern when joining tables is to select and alias columns explicitly:

~~~sql
-- Illustrative example when orders and customers tables exist in the database.
CREATE TABLE lab_order_customer_report AS
SELECT
    o.order_id,
    o.customer_id,
    c.full_name AS customer_name,
    o.amount AS order_amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id;
~~~

This example **only runs if the environment already has `orders` and `customers` tables with the listed columns**; it is independent of the lesson's `lab_products` table. The key lesson is to use clearly named columns, control target table structure, and avoid `SELECT *` in long-lived reporting tables.

Even without name collisions, using `SELECT *` causes the target table structure to shift with whatever columns the source query returns at creation time. Explicitly listing columns prevents unexpected drift from later source schema changes.

## 8. Does a CTAS table update automatically with source data?

**No.** CTAS copies data according to the query result **at the moment the statement is executed**. It is an independent copy of the data.

After creating `lab_active_inventory`, test in PostgreSQL using a transaction:

~~~sql
BEGIN;

UPDATE lab_products
SET price = 130000.00
WHERE sku = 'BOOK-01';

SELECT sku, price
FROM lab_products
WHERE sku = 'BOOK-01';

SELECT sku, price, inventory_value
FROM lab_active_inventory
WHERE sku = 'BOOK-01';

ROLLBACK;
~~~

Within the transaction, querying the source shows `130000.00`, while `lab_active_inventory` still holds the old price `120000.00` and `inventory_value = 600000.00`. `ROLLBACK` restores the source price; the copy was untouched.

This differs from a **view**:

~~~sql
CREATE VIEW lab_active_inventory_view AS
SELECT
    product_id,
    sku,
    price,
    stock,
    status,
    price * stock AS inventory_value
FROM lab_products
WHERE status = 'ACTIVE'
  AND stock > 0;
~~~

A regular view stores a **query definition**. When reading the view, the database executes the query logic against current source data (subject to transaction/isolation semantics), rather than reading a pre-frozen CTAS snapshot.

PostgreSQL also has **materialized views**: data is stored physically, but requires an explicit mechanism such as `REFRESH MATERIALIZED VIEW` to update. CTAS, views, and materialized views serve different needs; do not assume a CTAS table comes with built-in refresh behavior.

If a reporting table must be regenerated on a schedule, design a controlled load or replacement pipeline handling errors, locking, and consistency. Running `CREATE TABLE ... AS SELECT` again with the **same table name** normally fails with "relation already exists"; adding `IF NOT EXISTS` (if supported by the dialect) does not update the existing table either.

## 9. Syntax and copying differences across DBMSs

The technical name CTAS is widely used in database literature, but syntax and execution details are **not uniform**.

| DBMS | How to create a table from query results | Notes |
| --- | --- | --- |
| **PostgreSQL** | `CREATE TABLE new_table AS SELECT ...;` | Supports `WITH NO DATA`; CTAS does not carry over source indexes/constraints/defaults/identity. PostgreSQL has a historical `SELECT ... INTO new_table` form, though documentation generally prefers CTAS. |
| **MySQL** | `CREATE TABLE new_table AS SELECT ...;` or `CREATE TABLE new_table SELECT ...;` | Many attributes like indexes, keys, `AUTO_INCREMENT`, defaults, and source table rules are not preserved the way `CREATE TABLE ... LIKE ...` preserves them; check documentation for your exact version. `CREATE TABLE ... LIKE source_table` is useful when many schema attributes are needed, followed by `INSERT ... SELECT` to load data. |
| **SQL Server** | `SELECT col1, col2 INTO new_table FROM source_table;` | Common way to create a new table from a query in SQL Server Database Engine. Does not automatically copy indexes, keys, or triggers; the `IDENTITY` property may transfer in certain direct-column selections depending on query form. |
| **SQLite** | `CREATE TABLE new_table AS SELECT ...;` | A CTAS-created table lacks column constraints such as `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, and `CHECK`; declared types are determined by query result affinity. If explicit rules are needed, define the target table first and then run `INSERT ... SELECT`. |

For instance, in **SQL Server**:

~~~sql
SELECT product_id, sku, price
INTO product_prices
FROM products;
~~~

This is syntax specific to SQL Server, not a statement to run directly in this lesson's PostgreSQL database. Conversely, in PostgreSQL, `SELECT ... INTO` inside PL/pgSQL functions usually assigns results to variables. Also do not confuse MySQL's `SELECT ... INTO OUTFILE` with table creation: that exports data to a file.

In MySQL, a common way to separate structure definition from data loading looks like:

~~~sql
CREATE TABLE products_copy LIKE products;
INSERT INTO products_copy SELECT * FROM products;
~~~

This MySQL pattern assumes both tables have compatible column order; in production work, **list columns explicitly**. `LIKE` in MySQL also does not guarantee cloning all related objects, such as foreign key constraints; verify before treating the target table as equivalent to the source.

**Important:** compare dialects to choose the right statement for the DBMS you are using. Do not take a script mixing `WITH NO DATA`, `LIKE INCLUDING ALL`, `SELECT INTO`, and `AUTO_INCREMENT` and expect it to run unchanged across every database.

## 10. Common pitfalls when creating tables from queries

### 10.1. Confusing "same data" with "same schema"

Suppose a CTAS table has a `product_id` column containing unique values. That is a fact about the **current data**, not a primary key constraint. When future data must be protected, declare and verify the appropriate keys, indexes, and constraints.

### 10.2. Assuming DEFAULT values are copied

Selecting a `stock` column whose value is `0` from the source only copies **the number 0 in the selected rows**. It does not create a `DEFAULT 0` rule for future rows inserted into the target table.

### 10.3. Assuming SELECT expressions become auto-computed columns

`price * stock AS inventory_value` computes the value during CTAS execution. If you later update `price` in **the target table itself**, the stored `inventory_value` will not change automatically. To maintain a formula, use a generated column, view, or appropriate update logic depending on the DBMS.

### 10.4. Treating row order as permanent

Even if the table-creating query includes `ORDER BY` and initial rows look sorted, **SQL tables make no promise to return rows in physical storage order**. When reading results for users, always include `ORDER BY` on the reading `SELECT`.

### 10.5. Forgetting permissions, schemas, and existing table names

CTAS is a real DDL statement: the account needs permission to create tables in the target schema and read permission on the source. If the table name already exists, the statement normally fails. In multi-schema databases, an unqualified name may create or look up an object somewhere unexpected. In shared environments, specify the target schema explicitly and follow naming conventions.

### 10.6. Assuming every DBMS handles transactions the same way

PostgreSQL supports many DDL statements inside transactions; for example, creating a table can be undone before commit. MySQL has many DDL statements that trigger an implicit commit. Wrapping a table-creation script in `BEGIN` and `ROLLBACK` is **not a universal guarantee** across all DBMSs. Rely on the documentation of your target system, especially when running operations near data you need to keep.

## 11. Practice exercises

The exercises below assume `lab_products` from Section 2 and the CTAS tables created by each example. If re-running exercises yourself, create a fresh test database or use different table names to avoid collisions with existing objects.

### Exercise 1 — Create a table from a query with a renamed column

Requirement: create a table `lab_affordable_products` containing only `sku` and `listed_price` (sourced from `price`) for products with `price < 50000`.

**Reference solution:**

~~~sql
CREATE TABLE lab_affordable_products AS
SELECT
    sku,
    price AS listed_price
FROM lab_products
WHERE price < 50000;
~~~

The initial dataset yields PEN-02 and NOTE-04. The target table has two columns `sku` and `listed_price`; it does not automatically inherit `UNIQUE` on `sku`.

### Exercise 2 — Create an empty table with a query's columns

Requirement: create a table `lab_inventory_draft` with columns `product_id`, `sku`, and `inventory_value = price * stock`, without copying any initial rows.

**Reference solution (PostgreSQL):**

~~~sql
CREATE TABLE lab_inventory_draft AS
SELECT
    product_id,
    sku,
    price * stock AS inventory_value
FROM lab_products
WITH NO DATA;
~~~

`SELECT COUNT(*) FROM lab_inventory_draft;` returns 0. Even though the table is empty, it still lacks the original primary key/`UNIQUE` constraints.

### Exercise 3 — Distinguish copying data from copying constraints

Suppose `lab_active_inventory` was created using CTAS. Which of the following statements are true?

1. The selected `product_id` values can match the source IDs.
2. The `product_id` column of the new table automatically becomes a primary key.
3. `lab_active_inventory` can have an extra `inventory_value` column that did not exist in the source table.
4. If price changes in `lab_products`, `inventory_value` in the CTAS table recalculates immediately.
5. You can create the target table structure with explicit DDL and then run `INSERT ... SELECT` when constraints are needed.

**Answer:** 1, 3, and 5 are true; 2 and 4 are false. **Data values**, **constraint definitions**, and **update rules** are three separate concerns.

### Exercise 4 — Choose the right table-creation method for each requirement

| Requirement | Suitable choice |
| --- | --- |
| Quickly save a point-in-time sales report | CTAS from an aggregate query |
| Want an empty table with computed result columns, no data needed | CTAS `WITH NO DATA` in PostgreSQL |
| Want an independent transactional table with approved foreign keys, indexes, and data rules | Define full DDL, then populate with `INSERT ... SELECT` |
| Want results that always reflect source data on query | An appropriate view, if physical storage is not required |
| Want to copy common schema attributes in PostgreSQL | `CREATE TABLE ... (LIKE source INCLUDING ALL)`, then verify and add anything not copied |

## 12. Takeaways

**CTAS creates a new table from the result of a `SELECT`.** It can select columns, alias them, filter rows, evaluate expressions, join tables, and aggregate data. The resulting table stores its own data snapshot from query execution time.

**CTAS is not a full-schema cloning tool.** In PostgreSQL, primary keys, foreign keys, `UNIQUE`, `CHECK`, `NOT NULL`, `DEFAULT`, identity, indexes, triggers, and related attributes/permissions from the source table do not automatically carry over to a CTAS target table. When those rules are required, explicitly define them or use an appropriate schema-copying mechanism and verify the outcome.

Before deciding how to create a table, ask yourself: **"Do I want a data snapshot of a query, an empty table with result columns, or a data object that must preserve full schema constraints and behaviors?"** The answer determines whether to use `CREATE TABLE AS SELECT`, `WITH NO DATA`, `CREATE TABLE ... LIKE`, or explicit `CREATE TABLE` combined with `INSERT ... SELECT`.
