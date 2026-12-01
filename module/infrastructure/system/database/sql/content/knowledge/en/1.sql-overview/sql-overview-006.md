# Roles of DDL, DML, Querying, Transaction Control, and Access Control in SQL

SQL (Structured Query Language) is the language used to work with relational database management systems (RDBMS) such as PostgreSQL, MySQL, SQL Server, and Oracle Database. When mentioning SQL, many people immediately think of the `SELECT` statement. In reality, an application needs SQL to **define data structures, insert and modify data, read information, ensure multiple changes succeed together, and control who can perform which operations**.

Five functional categories are commonly used to explain these roles: DDL, DML, Querying (often called DQL), Transaction Control Language (TCL), and Data Control Language (DCL). This classification serves educational purposes; some references group `SELECT` into DML or classify administrative commands differently depending on the DBMS. **What matters is understanding the effect of each command, not merely memorizing category names.**

## 1. Five Command Categories Solving Five Different Needs

| Category | Full Name | Question Solved | Representative Commands |
| --- | --- | --- | --- |
| **DDL** | Data Definition Language | How is data structured and constrained? | `CREATE`, `ALTER`, `DROP`, `TRUNCATE` |
| **DML** | Data Manipulation Language | How is data inside tables inserted, changed, or deleted? | `INSERT`, `UPDATE`, `DELETE` |
| **Querying / DQL** | Data Query Language | How do we retrieve needed rows, columns, and aggregated results? | `SELECT` (with `WHERE`, `JOIN`, `GROUP BY`, ...) |
| **TCL** | Transaction Control Language | How should multiple changes succeed or fail together? | `BEGIN` / `START TRANSACTION`, `COMMIT`, `ROLLBACK`, `SAVEPOINT` |
| **DCL** | Data Control Language | Which user or role may read or modify which object? | `GRANT`, `REVOKE` |

You can picture the lifecycle of a retail application:

1. Developers use **DDL** to create product and order tables along with data integrity rules.
2. The application uses **queries** to display in-stock products, search, and compute statistics.
3. When a customer buys, the application uses **DML** to decrease inventory and insert an order.
4. **TCL** wraps those changes in a transaction to avoid deducting inventory without saving the order.
5. **DCL** grants the application the operational privileges it needs, while a reporting account gets read-only permissions.

These categories work together; they are not five separate kinds of databases.

## 2. DDL: Defining Data Structure and Rules

DDL primarily acts on the **schema**: tables, columns, data types, keys, constraints, indexes, and other database objects.

### 2.1. Creating Tables with CREATE

The following examples use **PostgreSQL** syntax consistently throughout the lesson. Table and column names omit diacritics so the statements work cleanly across tools. Certain details like `GENERATED ALWAYS AS IDENTITY`, `TIMESTAMPTZ`, and permission management syntax may differ in MySQL, SQL Server, or Oracle.

~~~sql
CREATE TABLE san_pham (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten VARCHAR(120) NOT NULL,
    gia NUMERIC(12, 2) NOT NULL CHECK (gia >= 0),
    ton_kho INTEGER NOT NULL DEFAULT 0 CHECK (ton_kho >= 0)
);

CREATE TABLE don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    san_pham_id BIGINT NOT NULL REFERENCES san_pham(id),
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    thoi_diem TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

This statement does more than create storage space. It also expresses rules:

- `PRIMARY KEY`: each product or order has a unique identifier.
- `NOT NULL`: the column must have a non-`NULL` value.
- `CHECK (gia >= 0)`, `CHECK (ton_kho >= 0)`: disallows storing negative prices or inventory.
- `DEFAULT`: supplies a default value when an insert omits that column.
- `REFERENCES san_pham(id)`: an order must reference an existing product (*foreign key*).

These constraints are checked directly by the database, so they still hold when data is written from another application, an import script, or an administration tool.

### 2.2. Modifying and Removing Structure

~~~sql
-- Add a selling status column to an existing table.
ALTER TABLE san_pham
ADD COLUMN dang_ban BOOLEAN NOT NULL DEFAULT TRUE;

-- Example of dropping a table when it is genuinely no longer needed.
-- DROP TABLE don_hang;
~~~

`ALTER TABLE` updates an existing structure; `DROP TABLE` removes the table itself. A `DROP` command can destroy data and break objects depending on the table, so structural changes in production applications are usually managed via **versioned migrations**, dependency checks, and proper backups.

`TRUNCATE TABLE san_pham` serves a different purpose: it deletes all rows of a table while preserving its structure. Do not treat `TRUNCATE` as a conditional `DELETE`, because it does not support `WHERE` and has its own rules regarding locks, foreign keys, identity sequences, and transactions depending on the DBMS.

**Boundary of DDL:** DDL determines *what shape data may be stored in*; DDL itself is not the operation of creating a new order or displaying a product list.

## 3. DML: Modifying Data Rows

Once a table is defined, DML handles the records inside it. The three basic operations are inserting, updating, and deleting.

### 3.1. INSERT: Adding Data

~~~sql
INSERT INTO san_pham (ten, gia, ton_kho)
VALUES
    ('Ban phim', 450000.00, 12),
    ('Chuot', 250000.00, 20);
~~~

Each tuple of values creates a new row. The `id` column uses auto-generation, while `dang_ban` and other columns with `DEFAULT` receive default values if omitted. The examples below assume these are the first two products in a freshly created table, corresponding to `id = 1` and `id = 2`. In real applications, retrieve the identifier returned by the database instead of assuming sequence counter values.

### 3.2. UPDATE: Changing Existing Data

~~~sql
UPDATE san_pham
SET gia = 430000.00
WHERE id = 1;
~~~

`UPDATE` can change multiple columns or multiple rows. The `WHERE` condition decides **which rows** get updated. If you omit `WHERE`, every row in the table can have its price changed. A safe practice is verifying the condition and affected row count, especially for high-impact operations.

### 3.3. DELETE: Removing Rows

~~~sql
-- Delete a specific order by identifier, if that order exists.
DELETE FROM don_hang
WHERE id = 42;
~~~

`DELETE` removes rows matching the condition while keeping the table and its column definitions intact. If `WHERE` is omitted, the command can delete all rows. Foreign keys can prevent deleting a product still referenced by an order, unless the relationship design specifies an appropriate cascading delete behavior.

### 3.4. Distinguishing INSERT, UPDATE, DELETE from DDL

| Purpose | Appropriate Command | What Is Affected |
| --- | --- | --- |
| Create table `san_pham` | `CREATE TABLE` | Structure |
| Add a new product | `INSERT INTO` | Data rows |
| Update a product's price | `UPDATE ... WHERE` | Data rows |
| Delete an order | `DELETE ... WHERE` | Data rows |
| Add column `dang_ban` | `ALTER TABLE` | Structure |
| Remove the entire table and its definition | `DROP TABLE` | Table structure and data |

In essence, DML changes **data state**. A syntactically successful statement is not necessarily business-valid; for instance, subtracting inventory without checking remaining stock can still cause discrepancies. We must combine DML with constraints, conditions, and transactions.

## 4. Querying: Turning Stored Data into Usable Information

Queries typically begin with `SELECT`. It allows picking columns, filtering rows, joining tables, sorting, and computing aggregates. At an introductory level, `SELECT` is a **read** operation; not every statement containing `SELECT` is completely side-effect free, such as queries locking rows with `FOR UPDATE` or calling functions with side effects.

### 4.1. Selecting Columns, Filtering, and Sorting

~~~sql
SELECT id, ten, gia, ton_kho
FROM san_pham
WHERE dang_ban = TRUE
  AND ton_kho > 0
ORDER BY gia DESC, id ASC;
~~~

Meaning of each clause:

- `SELECT`: specifies the columns or expressions to return.
- `FROM`: specifies the data source.
- `WHERE`: keeps only rows satisfying the condition.
- `ORDER BY`: specifies result order—here price descending, then ID ascending.

Without `ORDER BY`, **never assume row ordering** will stay consistent, even if repeated test runs appear to return the same order.

### 4.2. Combining Tables with JOIN

~~~sql
SELECT
    dh.id AS ma_don_hang,
    sp.ten AS ten_san_pham,
    dh.so_luong,
    dh.thoi_diem
FROM don_hang AS dh
JOIN san_pham AS sp
    ON sp.id = dh.san_pham_id
ORDER BY dh.thoi_diem DESC, dh.id DESC;
~~~

The `don_hang` table stores the product ID; the `san_pham` table stores the product name. `JOIN` uses the foreign key relationship to present information from both tables in one result. `INNER JOIN` (shortened to `JOIN`) returns only pairs of rows matching the join condition; `LEFT JOIN` can preserve left-side rows that do not yet have a matching right-side row.

### 4.3. Aggregating with GROUP BY and HAVING

~~~sql
SELECT
    sp.id,
    sp.ten,
    SUM(dh.so_luong) AS tong_so_luong_dat
FROM san_pham AS sp
JOIN don_hang AS dh
    ON dh.san_pham_id = sp.id
GROUP BY sp.id, sp.ten
HAVING SUM(dh.so_luong) >= 2
ORDER BY tong_so_luong_dat DESC, sp.id ASC;
~~~

`GROUP BY` groups orders by product; `SUM` totals quantities within each group; `HAVING` filters **after aggregation**. Meanwhile, `WHERE` filters input rows **before grouping**. With the `JOIN` in this example, products that have never been ordered will not appear; to include unsold products, design an appropriate `LEFT JOIN` query.

Queries are also used for pagination, checking data before updates, powering dashboards, and serving reports. Picking the right columns, creating appropriate indexes, reading execution plans, and limiting returned data volume become vital as tables grow; SQL describes **the desired result**, while the DBMS optimizer decides how to execute it.

## 5. Transaction Control: Keeping Related Changes Consistent

A **transaction** is a unit of work consisting of one or more statements. When placed inside the same transaction, the management system can either confirm all changes with `COMMIT` or discard uncommitted changes with `ROLLBACK`.

### 5.1. Why Does an Order Need a Transaction?

When a customer buys two keyboards, the system must **reduce inventory** and **insert an order**. If only the first operation succeeds, inventory has been deducted with no corresponding order. A transaction ensures both operations are confirmed together.

~~~sql
BEGIN;

UPDATE san_pham
SET ton_kho = ton_kho - 2
WHERE id = 1
  AND ton_kho >= 2;

-- The application MUST check the UPDATE row count: it must be exactly 1.
-- If 0 (product does not exist or insufficient stock): ROLLBACK.
-- Proceed only when it is 1:

INSERT INTO don_hang (san_pham_id, so_luong)
VALUES (1, 2);

COMMIT;
~~~

The snippet above illustrates **application control flow**, not a SQL block that decides on its own when to skip `INSERT`. The software runs the `UPDATE` statement, reads the affected row count returned by the driver, and then decides whether to run `INSERT` and `COMMIT` or run `ROLLBACK`. If `INSERT` fails, the application must also `ROLLBACK`. Because `ton_kho >= 2` is right inside the `UPDATE`, the stock check and deduction happen atomically under the database's concurrency locking, rather than reading stock and deducting arbitrarily across two separate statements.

`COMMIT` cannot fix business logic that is inherently wrong. For example, if the application forgets to check the updated row count and still saves the order when out of stock, the transaction can still commit validly from the database's perspective. **TCL guarantees transaction boundaries, while business conditions and constraints ensure only valid content is written.**

### 5.2. COMMIT, ROLLBACK, and SAVEPOINT

- `BEGIN` (or `START TRANSACTION` depending on the DBMS): opens an explicit transaction.
- `COMMIT`: confirms changes in the transaction; other sessions will see them according to the applicable isolation rules.
- `ROLLBACK`: discards uncommitted changes in the transaction.
- `SAVEPOINT`: sets a marker to partially roll back operations before deciding whether to commit the whole transaction.

~~~sql
BEGIN;

UPDATE san_pham
SET gia = gia + 10000
WHERE id = 1;

SAVEPOINT truoc_thu_nghiem;

UPDATE san_pham
SET ton_kho = ton_kho + 5
WHERE id = 2;

ROLLBACK TO SAVEPOINT truoc_thu_nghiem;
-- The inventory increase for product 2 is undone;
-- the price increase for product 1 remains in the transaction.

COMMIT;
~~~

After `COMMIT`, calling `ROLLBACK` in a new transaction cannot automatically undo an already committed change. Reversing a confirmed change requires a compensating transaction, data restoration, or an appropriate recovery mechanism.

### 5.3. ACID Explains Transaction Reliability

| Property | Meaning | Connection to Example |
| --- | --- | --- |
| **Atomicity** | Changes in a transaction are committed together or rolled back together. | Prevents a state where inventory is deducted without saving the order when errors are handled properly. |
| **Consistency** | A transaction moves data from one valid state to another according to defined constraints. | Foreign keys and `CHECK` constraints remain satisfied; business rules still must be coded correctly. |
| **Isolation** | Concurrent transactions interact according to the isolation level provided by the DBMS. | Two customers ordering simultaneously must not read stale inventory and overwrite each other carelessly. |
| **Durability** | Committed data is preserved persistently by the DBMS according to its storage guarantees and configuration. | Confirmed orders remain intact after crashes supported by the DBMS recovery mechanism. |

Commonly cited isolation levels include `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE` (and `READ UNCOMMITTED` in standard SQL). Higher isolation levels can reduce certain concurrency anomalies but typically incur waiting, locking, or retry costs. Exact behavior varies across management systems.

**Operational note:** many connections run in *autocommit* mode, meaning each statement commits automatically unless an explicit transaction is opened. Additionally, some management systems automatically commit before or after certain DDL commands; for example, PostgreSQL supports rolling back many common DDL commands, whereas MySQL has many DDL commands that trigger an implicit commit. Never assume all statement types roll back identically across all DBMSs.

## 6. Access Control: Limiting Who Can Do What

If DDL defines what the structure allows and DML defines how data changes, **DCL determines which principal is allowed to perform operations on each object**. Principals are typically users or roles; privileges can include `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `REFERENCES`, and DBMS-specific permissions.

### 6.1. GRANT and REVOKE

In PostgreSQL, assuming an administrator already has privileges to create and manage roles:

~~~sql
-- Create a shared role for reading reports.
CREATE ROLE vai_tro_bao_cao;

-- Allow access to the schema containing the table (when needed).
GRANT USAGE ON SCHEMA public TO vai_tro_bao_cao;

-- Grant read access on the products table, without write privileges.
GRANT SELECT ON TABLE san_pham TO vai_tro_bao_cao;

-- When revoking a directly granted read privilege:
REVOKE SELECT ON TABLE san_pham FROM vai_tro_bao_cao;
~~~

`CREATE ROLE` is an administrative/security-object definition command, while the `GRANT`–`REVOKE` pair clearly illustrates DCL's role. The role in the example cannot log in on its own; for an account to actually use those privileges, an administrator must assign the role to the account using the DBMS's mechanism. Effective permissions can come from multiple roles, ownership, or other grants, so `REVOKE` on a directly granted privilege **does not guarantee** the principal no longer holds that privilege from another source.

A common permission model:

| Principal | Responsibility | Privileges to Consider |
| --- | --- | --- |
| Retail application account | Read products, insert orders, update inventory | `SELECT` and necessary DML privileges on the exact tables |
| Reporting account | Read data to compute metrics | `SELECT` on permitted tables or views |
| Migration tool | Controlled schema upgrades | Appropriate DDL privileges within deployment scope |
| Database administrator | Manage roles, configuration, and operations | Required administrative privileges, used under strict control |

The **least privilege** principle limits damage if credentials leak or an application has bugs. Database permissions do not replace application-layer user checks, row-level access controls (when needed), or parameterized queries against SQL injection. Grant syntax in other DBMSs may differ from PostgreSQL; commands must also be executed by a principal holding the corresponding grant/revoke authority.

## 7. Which Command Category Fits Which Moment in a Real Requirement?

Consider the "customer places an order for a product" feature:

~~~mermaid
flowchart TD
    A["Design product and order tables"] --> B["DDL: CREATE TABLE, constraints"]
    B --> C["DCL: grant necessary privileges to app"]
    C --> D["Query: SELECT in-stock products"]
    D --> E["TCL: BEGIN"]
    E --> F["DML: conditional UPDATE on inventory"]
    F --> G{"Updated exactly 1 row?"}
    G -->|No| H["TCL: ROLLBACK"]
    G -->|Yes| I["DML: INSERT order"]
    I --> J{"Order insert succeeded?"}
    J -->|No| H
    J -->|Yes| K["TCL: COMMIT"]
    K --> L["Query: SELECT order details"]
~~~

The diagram shows each command category's role by **when it is used**:

- **Designing or changing the data model:** use DDL, typically in migrations.
- **Fetching data for screens, APIs, reports:** use queries.
- **Creating, updating, deleting records from business events:** use DML.
- **Coordinating multiple write commands that must succeed together:** use TCL and error handling.
- **Allowing each account or role to perform just the right tasks:** use DCL during security/operations configuration.

DDL and DCL usually appear during deployment/administration, whereas queries and DML appear continuously in runtime application flows. TCL mainly wraps units of work requiring atomicity. This is a design convention, not a hard limitation of SQL.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "SQL is just SELECT." | SQL also defines schemas, modifies data, controls transactions, and manages access permissions. |
| "SELECT is always a completely separate group from DML." | "DQL" is helpful for learning, though some references classify `SELECT` within DML. |
| "DELETE and DROP TABLE are the same." | `DELETE` removes rows; `DROP TABLE` removes the table object itself. |
| "UPDATE without WHERE only modifies one row." | Without a condition, `UPDATE` can affect every row in the table. |
| "Using transactions makes business logic automatically right." | Transactions enforce commit/rollback boundaries; the application must still check conditions and constraints. |
| "Even after COMMIT you can ROLLBACK anytime." | `ROLLBACK` only undoes uncommitted work in the active transaction. |
| "GRANT SELECT gives an account all privileges." | `SELECT` is only one privilege on an object; write privileges and schema privileges can be separate. |
| "Transaction/DDL rules are identical across all DBMSs." | Autocommit, implicit commit, isolation behavior, and syntax vary by DBMS. |

## 9. Self-Check Your Understanding

Try identifying the main command category before checking the answers:

1. Need to add a `mo_ta` column to the products table.
2. Need to display the five highest-priced products.
3. Need to increase a product's inventory by ten units.
4. Need to insert an invoice and its invoice line items together; if either step fails, cancel both.
5. Need to let an analytics account view the revenue table without being able to delete data.

**Suggested answers:**

1. **DDL** — `ALTER TABLE ... ADD COLUMN`.
2. **Query** — `SELECT ... ORDER BY gia DESC LIMIT 5` (PostgreSQL syntax example).
3. **DML** — `UPDATE ... SET ton_kho = ton_kho + 10 WHERE ...`.
4. **TCL combined with DML** — open a transaction, write to the tables using DML, `COMMIT` when all succeed or `ROLLBACK` on error.
5. **DCL** — grant `SELECT` on the appropriate reporting table/view to the analytics role; do not grant `DELETE`.

The key point is that each SQL category is responsible for **a different dimension of system correctness**: DDL creates structure and constraints; DML changes data; queries turn data into readable results; TCL controls confirmation boundaries for changes; DCL restricts access privileges. A reliable relational application usually needs all five working together.
