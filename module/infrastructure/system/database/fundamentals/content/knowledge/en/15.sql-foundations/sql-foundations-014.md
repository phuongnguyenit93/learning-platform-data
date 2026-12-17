# SQL Standards, Dialects, and Portability Limits

A development team built a sales application using PostgreSQL. Familiar queries like `SELECT`, `JOIN`, and `GROUP BY` worked fine. Later, the business wanted to deploy a lightweight version on SQLite, integrate a client using SQL Server, and consider migrating part of the system to MySQL. The team tried copying all the SQL code verbatim to the new DBMSs and ran into issues:

- `LIMIT 20` works on some systems, but it is not the pagination syntax SQL Server uses.
- A `TIMESTAMP` column in PostgreSQL and SQL Server does not mean the same thing.
- PostgreSQL's `ON CONFLICT DO UPDATE` cannot be replaced with an identical statement in MySQL.
- Two strings differing only in letter case may be treated as **duplicates** on one system yet **distinct** on another due to collation.
- Constraints, foreign-key enforcement timing, and `ROLLBACK` behavior around DDL can differ.

The issue is not that SQL "has no standard," but that **the SQL standard, implemented feature subsets, and each DBMS's dialect do not overlap completely**. Even when two systems accept the exact same SQL statement, they can still differ in **data types, comparison rules, transactions, indexes, and operations**.

This lesson belongs to the **SQL Foundations** chapter in module `DATABASE_FUNDAMENTALS`. It establishes a practical approach: understanding what the SQL standard guarantees, identifying DBMS-specific parts, and verifying portability across database systems **without sacrificing correctness or data integrity**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the role of the **ISO/IEC 9075 (SQL)** standard and distinguish the standard from specific DBMS products.
- Recognize the **relatively portable core** of SQL vs. syntax specific to PostgreSQL, MySQL, SQLite, SQL Server, and Oracle.
- Classify differences into **syntax**, **data semantics**, **constraints/transactions**, **performance**, and **operations**.
- Write simple queries with portability in mind, while knowing when DBMS-specific SQL is warranted to meet a requirement.
- Compare approaches to pagination, ID generation, UPSERT, returning newly inserted IDs, date/time types, strings, booleans, and `NULL` comparisons.
- Assess subtle risks when switching DBMSs: collations and unique keys, currency precision, foreign-key enforcement, and transaction defaults.
- Build a **compatibility matrix**, an SQL layering strategy, and a cross-DBMS regression test suite.

## 2. What Is the SQL Standard?

### 2.1. SQL Is a Declarative Language

SQL is commonly described as a **declarative language**: the author specifies **the desired data result**, while the DBMS selects an appropriate execution plan.

Example:

```sql
SELECT customer_id, display_name
FROM customers
WHERE customer_id = 101;
```

The author does not specify which disk pages the DBMS must read first or how to traverse an index tree. The query optimizer decides based on data, statistics, indexes, and product capabilities.

However, SQL is not solely for reading data. It is also used to:

- **Define structure**: `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`.
- **Modify data rows**: `INSERT`, `UPDATE`, `DELETE`.
- **Establish integrity**: `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`.
- **Control transactions and privileges**: transaction mechanisms, `GRANT`, and `REVOKE` within DBMS scope.

### 2.2. ISO/IEC 9075 and Its Editions

**ISO/IEC 9075** is the international standard family specifying SQL. The standard has evolved through multiple editions, often cited by milestones such as **SQL-92, SQL:1999, SQL:2003, SQL:2011, SQL:2016, and SQL:2023**. Revisions added or refined capabilities including advanced querying, XML/JSON processing, analytics, and other components.

An important point to understand: **having a standard does not mean every DBMS must implement every feature of the latest edition**. SQL consists of many parts and feature packages, some optional; standards conformance must be evaluated by **specific features and support levels**, not just "SQL compliant" marketing claims.

The phrase **"ANSI SQL"** is widely used in technical discussions to refer to standard SQL or common SQL syntax, yet when verifying compatibility, you should state precisely: **which feature**, **under which standard or syntax**, and **which DBMS and version**.

### 2.3. Standard SQL Differs from What a DBMS Accepts

Each DBMS may:

1. Implement features specified in the SQL standard.
2. Implement only part of the standard, or only in newer releases.
3. Add **proprietary syntax, functions, or data types** for convenience or performance.
4. Apply different default rules, sometimes for backward compatibility.
5. Be configured with modes that alter behavior.

For example, `LIMIT` is widespread in PostgreSQL, MySQL, and SQLite; meanwhile, **standard SQL pagination** uses clauses like `OFFSET` and `FETCH`, with varying levels of support across products.

**SQL dialects are not inherently design flaws.** Many dialect-specific features are genuinely useful. Problems arise only when applications **depend on them without recognizing or testing for it**.

## 3. "Portability" Has Multiple Levels

Saying an application "runs on multiple databases" can mean very different things.

| Level | Verification Question | Example |
|---|---|---|
| **Syntax** | Does the parser accept the SQL statement? | Does `LIMIT` run on SQL Server? |
| **Data Types** | Are values stored and read back with the same meaning? | Do `TIMESTAMP` or `BOOLEAN` mean the same thing? |
| **Query Semantics** | Does identical data yield equivalent results? | Do strings `An` and `an` compare equal? |
| **Constraints & Transactions** | Is invalid data rejected at the same time? | Are FKs enforced and can they be deferred? |
| **Performance** | Does the query still meet latency and load targets? | Does the new DBMS use an index for `ORDER BY`? |
| **Operations** | Are migrations, backups, restores, replication, and permissions equivalent? | Does `ALTER TABLE` auto-commit or hold a table lock? |

A `SELECT` statement can be **syntactically valid** on two DBMSs yet still **non-portable semantically**. For instance, string filtering might return different row counts due to default collations; `DECIMAL(12,2)` might behave differently regarding type checking and precision across engines with different storage models.

Therefore, portability should be defined as a **verifiable contract**:

> Given the same business model, the same test dataset, and the same operations, results and critical integrity conditions must remain equivalent; any accepted differences must be explicitly documented.

## 4. Separating Relatively Portable SQL from Areas Requiring Inspection

### 4.1. A Practical "Common Core"

Constructs widely found across relational DBMSs:

- `SELECT ... FROM ... WHERE ...` for reading and filtering rows.
- `INNER JOIN`, `LEFT JOIN`, and `ON` predicates.
- `GROUP BY`, `HAVING`, `COUNT`, `SUM`, `MIN`, `MAX`.
- `CASE WHEN`, `COALESCE`, `NULLIF`, `IS NULL`.
- `INSERT`, `UPDATE`, `DELETE`, and basic `CREATE TABLE` forms.
- `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `FOREIGN KEY`, `CHECK` within the product's supported feature set.

Even when common, every construct has **compatibility edges**. For example, `CHECK` was historically un-enforced in older MySQL versions, and SQLite requires an explicit per-connection setting to actually enforce foreign keys.

### 4.2. Areas Where Differences Frequently Appear

| Topic | Why Differences Readily Emerge |
|---|---|
| Pagination | `LIMIT`, `TOP`, `OFFSET ... FETCH` have differing syntax and `ORDER BY` requirements. |
| ID Generation | `IDENTITY`, `AUTO_INCREMENT`, sequences, rowid. |
| UPSERT | `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, `MERGE`, and conflict rules. |
| Returning Inserted IDs | `RETURNING`, `OUTPUT`, connection-scoped driver APIs/variables. |
| Boolean Types | `BOOLEAN`, `BIT`, integers, and true/false representation. |
| Date/Time | Temporal types, time zones, precision, and date functions. |
| Strings | Concatenation, Unicode characters, collations, trailing spaces, and empty strings. |
| DDL | Column/type alterations, constraints, indexes, and transactional schema changes. |
| Locking/Concurrency | `SELECT ... FOR UPDATE`, isolation levels, and row-locking semantics. |
| Extensions | JSON, arrays, full-text search, spatial types, window functions, specialized indexes. |

**Never assume identical keyword names mean identical full behavior.** Labels like `TIMESTAMP`, `SERIALIZABLE`, or `UNIQUE` may have practical meanings that must be evaluated individually.

## 5. Building a Minimal Dataset to Test Portability

Instead of comparing purely in theory, let us use a small store example consisting of customers, orders, and order line items.

### 5.1. Dialect-Light Illustrative DDL

```sql
-- Relatively portable SQL; verify and adapt on the target DBMS.
-- IDs are supplied explicitly to avoid picking an auto-increment mechanism yet.
CREATE TABLE customers (
    customer_id BIGINT NOT NULL,
    customer_code VARCHAR(30) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE (customer_code)
);

CREATE TABLE orders (
    order_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    created_on DATE NOT NULL,
    PRIMARY KEY (order_id),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CHECK (order_status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CHECK (quantity > 0),
    CHECK (unit_price >= 0)
);
```

The schema uses `DATE` instead of `TIMESTAMP` to avoid a notorious type discrepancy in SQL Server. Yet **this is only a lower-dependency design, not a guarantee of identical enforcement on every DBMS**:

- SQLite applies **type affinity** and flexible storage classes; declaring `DECIMAL(12,2)` does not automatically enforce PostgreSQL-like precision/scale rules.
- MySQL requires checking version, storage engine, and SQL mode to confirm constraints are enforced as expected.
- Character sets and collations for `customer_code` may differ.
- ID allocation, privileges, and schema validation checks still must be configured separately.

### 5.2. Sample Data Including a Zero-Relation Row

```sql
INSERT INTO customers (customer_id, customer_code, display_name)
VALUES
    (1, 'KH-001', 'Nguyễn An'),
    (2, 'KH-002', 'Trần Bình'),
    (3, 'KH-003', 'Lê Chi');

INSERT INTO orders (order_id, customer_id, order_status, created_on)
VALUES
    (101, 1, 'PAID', '2026-12-10'),
    (102, 1, 'NEW', '2026-12-11'),
    (103, 2, 'PAID', '2026-12-12');

INSERT INTO order_items (order_id, line_no, quantity, unit_price)
VALUES
    (101, 1, 2, 150000.00),
    (101, 2, 1, 50000.00),
    (102, 1, 1, 200000.00),
    (103, 1, 3, 100000.00);
```

The date literals here are inserted into a `DATE` column; converting ISO-formatted strings like `'2026-12-10'` into dates must be verified with the driver and DBMS. In application code, **typed date parameters** are usually safer and clearer than concatenating date literals into SQL.

### 5.3. A Query Close to the Common SQL Core

Retrieve each customer's count of paid orders, including customers without orders:

```sql
SELECT c.customer_id,
       c.display_name,
       COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.order_status = 'PAID'
GROUP BY c.customer_id, c.display_name
ORDER BY c.customer_id;
```

**Expected result:**

| customer_id | display_name | paid_order_count |
|---:|---|---:|
| 1 | Nguyễn An | 1 |
| 2 | Trần Bình | 1 |
| 3 | Lê Chi | 0 |

This is a good example of portability because:

- `LEFT JOIN` retains customers without orders.
- Filtering status inside `ON` avoids discarding customers who have no orders.
- `COUNT(o.order_id)` counts matched order IDs without counting null-extended rows on the right side.
- `GROUP BY` explicitly lists all unaggregated columns in `SELECT`, avoiding reliance on how a DBMS infers grouping dependencies.

If `o.order_status = 'PAID'` were placed in `WHERE`, customer `3` would vanish because filtering eliminates rows where the order side is `NULL`. That is a **query semantics bug**, not a dialect issue.

### 5.4. A Shared Query Does Not Guarantee Identical Data Behavior

Test two codes `'KH-A'` and `'kh-a'` in a `UNIQUE` column. One DBMS/collation may treat them as distinct; another DBMS/collation may reject them as duplicates. Unless code comparison rules are defined upfront, the schema above can enforce **two different uniqueness rules** across two systems.

Lesson: **writing dialect-neutral SQL is only one step; confirming an equivalent data contract is the real goal**.

## 6. Difference 1: Pagination and Row Limits

An application needs to retrieve **the 10 newest orders**, sorted by timestamp and ID so ordering is unambiguous.

### 6.1. PostgreSQL, MySQL, and SQLite

```sql
-- PostgreSQL / MySQL / SQLite: common LIMIT syntax.
SELECT order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC
LIMIT 10 OFFSET 20;
```

This retrieves at most 10 rows after skipping the first 20 rows in the specified order.

### 6.2. SQL Server

```sql
-- SQL Server: pagination using OFFSET ... FETCH.
SELECT order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

For retrieving just the top 10 rows, SQL Server also has its own syntax:

```sql
-- SQL Server
SELECT TOP (10) order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC;
```

### 6.3. Standard-Oriented Syntax and Oracle

`FETCH FIRST ... ROWS ONLY` belongs to the row-limiting feature family in modern SQL standard editions; support varies by DBMS:

```sql
-- Modern PostgreSQL and Oracle support this form;
-- do not assume every other DBMS supports it verbatim.
SELECT order_id, customer_id, created_on
FROM orders
ORDER BY created_on DESC, order_id DESC
FETCH FIRST 10 ROWS ONLY;
```

A **"standards-aligned" SQL query is not guaranteed to run on every product**. For instance, MySQL commonly uses `LIMIT`; SQL Server commonly uses `TOP` or `OFFSET ... FETCH` with `ORDER BY`.

**More important than syntax:** an unambiguous `ORDER BY` is required. Without sorting, the database **does not guarantee which 10 rows the "first 10 rows" are**. With continuously changing data, `OFFSET` pagination still risks duplicates or skipped rows across pages; consider **keyset pagination** where appropriate.

## 7. Difference 2: Auto-Generating Primary Keys

DBMSs use several mechanisms to generate IDs, even though the goal is always assigning an identifier to a record.

| DBMS | Example ID Column Definition | Key Notes |
|---|---|---|
| PostgreSQL | `id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | Uses identity or sequence, with specific rules for explicit ID inserts. |
| MySQL (InnoDB) | `id BIGINT AUTO_INCREMENT PRIMARY KEY` | Number allocation and sequence metadata depend on the product. |
| SQLite | `id INTEGER PRIMARY KEY` | On normal rowid tables, this is an alias for rowid; `AUTOINCREMENT` is not needed for every table. |
| SQL Server | `id BIGINT IDENTITY(1,1) PRIMARY KEY` | Identity values are not guaranteed to be gapless. |
| Modern Oracle | `id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY` | Depends on version and the chosen identity variant. |

Points to align on:

- **Primary keys are not auto-generated by default.** Plain `BIGINT PRIMARY KEY` does not specify where IDs come from.
- **Auto-increment IDs are not guaranteed gap-free**: rollbacks, caches, errors, and sequence allocations can leave gaps.
- **IDs do not provide access control on their own**; knowing a numeric ID does not grant a user permission to view that row.
- If IDs must be generated offline or across multiple nodes, UUIDs or another ID-generation strategy can be used, though storage type and generator behavior must be verified separately.

### 7.1. Why Can't You Just Rename the Keyword?

The difference is not merely `IDENTITY` vs. `AUTO_INCREMENT`:

- PostgreSQL sequences can be queried and managed through dedicated functions and objects.
- MySQL maintains auto-increment state tied to the table and connection.
- SQLite `INTEGER PRIMARY KEY` has a special relationship with `rowid`; `INT PRIMARY KEY` columns or `WITHOUT ROWID` tables behave differently.
- SQL Server provides `IDENTITY_INSERT` to insert explicit IDs under appropriate permissions and settings.

When migrating DBMSs, verify **existing ID values**, new ID allocation, value ranges, post-import sequence alignment, and referencing child tables. Do not just do search-and-replace in DDL files.

## 8. Difference 3: UPSERT on Unique Key Conflicts

**UPSERT** generally means: insert if the row does not exist; if a row with the specified key already exists, update or ignore it. This pattern is common in API data ingestion and catalog synchronization.

Suppose a `products` table has `sku` as a unique key and needs its name updated when a SKU already exists.

### 8.1. PostgreSQL

```sql
-- PostgreSQL: assumes products(sku UNIQUE, product_name).
INSERT INTO products (sku, product_name)
VALUES ('SP-001', 'Bình giữ nhiệt')
ON CONFLICT (sku)
DO UPDATE SET product_name = EXCLUDED.product_name;
```

`EXCLUDED` represents the proposed row values in the conflict branch.

### 8.2. SQLite

```sql
-- Modern SQLite supports similar UPSERT syntax.
INSERT INTO products (sku, product_name)
VALUES ('SP-001', 'Bình giữ nhiệt')
ON CONFLICT (sku)
DO UPDATE SET product_name = excluded.product_name;
```

SQLite has version-specific parser rules; do not assume all older SQLite builds support the exact same syntax.

### 8.3. MySQL

```sql
-- MySQL: illustrated with explicit update value.
INSERT INTO products (sku, product_name)
VALUES ('SP-001', 'Bình giữ nhiệt')
ON DUPLICATE KEY UPDATE
    product_name = 'Bình giữ nhiệt';
```

MySQL does not use the `ON CONFLICT (sku)` syntax shown above. More importantly, `ON DUPLICATE KEY UPDATE` triggers on conflicts across any matching `PRIMARY KEY` or `UNIQUE` key on the table, so it **does not necessarily isolate a single conflict target the way PostgreSQL does**. When a table has multiple unique keys, you must understand exactly which conflict triggers an update.

### 8.4. SQL Server

SQL Server offers `MERGE` and other patterns for combining insert/update, yet lacks PostgreSQL-like `INSERT ... ON CONFLICT` syntax. A safe workflow may use a **conditional `UPDATE` followed by `INSERT` inside a transaction**, paired with `UNIQUE` constraints and SQL Server-appropriate conflict/locking handling. `MERGE` has concurrency/race conditions and behavioral caveats that must be verified when used.

**Never port UPSERT via simple text replacement.** Test concurrent duplicate requests, conflicts across multiple unique keys, zero-row updates, transaction errors, and retry logic. Ultimately, the DBMS's unique constraint is the final guardrail against duplicate records.

## 9. Difference 4: Returning Newly Inserted IDs or Rows

An application inserts a new order and needs `order_id` to create related line items. DBMSs provide different APIs and syntax.

### 9.1. PostgreSQL and Modern SQLite

```sql
-- PostgreSQL; SQLite versions supporting RETURNING.
INSERT INTO orders (order_id, customer_id, order_status, created_on)
VALUES (104, 1, 'NEW', '2026-12-13')
RETURNING order_id;
```

For tables with auto-generated IDs, the `order_id` column is typically **omitted from the INSERT column list**, and `RETURNING` returns the DBMS-allocated value. In Section 5's shared schema, we explicitly supplied IDs to avoid generator differences.

### 9.2. SQL Server

```sql
-- SQL Server: OUTPUT emits inserted row values.
INSERT INTO orders (order_id, customer_id, order_status, created_on)
OUTPUT INSERTED.order_id
VALUES (104, 1, 'NEW', '2026-12-13');
```

In SQL Server, `OUTPUT INSERTED...` has its own syntax and constraints, especially when triggers exist or `OUTPUT ... INTO` is used. You cannot simply rename `RETURNING` to `OUTPUT` while keeping every clause in the exact same position.

### 9.3. MySQL and Driver APIs

With `AUTO_INCREMENT` tables, a MySQL application can read the generated ID exposed by the driver or inspect `LAST_INSERT_ID()` on **the same connection** within appropriate scope. Never query `MAX(id)` from the table to deduce a newly inserted ID: another transaction could insert concurrently, making that approach unreliable.

**Data-access layer design principle:** expose domain methods like `createOrder() -> orderId`; keep the specific ID-retrieval mechanism encapsulated inside the corresponding SQL adapter. Application logic should never pick between `RETURNING`, `OUTPUT`, and connection APIs across UI handlers.

## 10. Difference 5: Data Types Sharing a Name Without Sharing Meaning

### 10.1. `BOOLEAN` Does Not Always Have the Same Underlying Storage

| DBMS | Common Representation | What to Check |
|---|---|---|
| PostgreSQL | `BOOLEAN` with `TRUE`/`FALSE`. | Driver binding/decoding, `NULL`, comparison expressions. |
| MySQL | `BOOLEAN`/`BOOL` is usually an alias for `TINYINT(1)`. | Does not restrict values strictly to 0 and 1 without an explicit constraint. |
| SQLite | No dedicated boolean storage class in the common type-affinity model. | `TRUE`/`FALSE` map to 1/0; check constraints if strict two-state values are required. |
| SQL Server | `BIT`, commonly using 0/1/`NULL`. | Literal syntax and parameter binding differ from PostgreSQL. |

Therefore, a clause like:

```sql
WHERE is_active = TRUE
```

may be accepted as-is or need a different form depending on DBMS and column type. In SQL Server, a common equivalent for a `BIT` column is `WHERE is_active = 1`.

If an application manages states with more than two values—such as `DRAFT`, `ACTIVE`, `SUSPENDED`—do not try to force everything into a boolean column. That is a **domain modeling problem**, not purely a dialect issue.

### 10.2. `TIMESTAMP` Is Especially Prone to Misinterpretation

A critical example:

- In **PostgreSQL**, `TIMESTAMP` is a date-time type **without a time zone**; `TIMESTAMPTZ` represents an instant managed and displayed by PostgreSQL using session time zone settings.
- In **SQL Server**, `TIMESTAMP` is a historical name/alias for **`ROWVERSION`**, a binary value used for row versioning—**not a date/time type**. To store timestamps, SQL Server typically uses `DATETIME2` or `DATETIMEOFFSET` depending on requirements.
- In **MySQL**, `TIMESTAMP` and `DATETIME` differ in time zone conversion and representable range; do not assume they are interchangeable.
- In **SQLite**, timestamps are commonly stored as ISO text, integers, or floats alongside date functions and application conventions.

Generating DDL by blindly keeping the name `TIMESTAMP` via string replacement can **completely destroy column semantics**.

### 10.3. `DATE`, Absolute Instants, and Time Zones

A class scheduled for `2027-01-10` is a **calendar date**, not necessarily a UTC instant. A payment event at 10:30 Vietnam time is a **specific point in time**, requiring time-zone conversion and display rules.

When designing for portability, distinguish:

1. **Calendar dates**: use date types/semantics without arbitrarily attaching a time zone.
2. **Absolute instants**: store/exchange with an explicit convention, such as UTC or an offset-aware type.
3. **Future local wall-clock times**: require zone rules and Daylight Saving Time handling where applicable.

Avoid passing untyped date strings into every query hoping every DBMS interprets them alike. Prefer **typed parameter binding** via the driver and test boundary cases around time zones, DST, and microsecond/millisecond precision.

### 10.4. `DECIMAL`/`NUMERIC` Does Not Guarantee Identical Storage Behavior Everywhere

`DECIMAL(12,2)` or `NUMERIC(12,2)` generally expresses intent to store exact decimal numbers with bounded digits and scale. However:

- PostgreSQL, MySQL, and SQL Server have precision/scale rules and limits that must be verified.
- SQLite with standard type affinity does not enforce fixed-decimal precision/scale by default like systems with dedicated decimal types; monetary arithmetic may need a separate model or application layer.
- Rounding behavior on write or during calculation can vary by product and configuration.

For money, never pick `FLOAT`/`DOUBLE` simply to dodge numeric type analysis. When migrating financial data, run **tests covering extreme values, fractional values, negative numbers if allowed by business rules, addition/subtraction/multiplication, and rounding**. Storing integer minor units can be considered when currency rules fit, provided scale and bounds are strictly defined.

## 11. Difference 6: Strings, Unicode, Diacritics, and Collation

### 11.1. The Same `VARCHAR` Does Not Guarantee the Same Character Set

DBMSs offer different encodings and column types:

- PostgreSQL commonly uses `UTF8` database encoding when configured accordingly, along with client-encoding conversion.
- MySQL uses charsets like `utf8mb4` plus per-database/table/column collations; avoid legacy restricted character-set names.
- SQL Server provides `NVARCHAR` for Unicode under its storage model; UTF-8 options for `VARCHAR` depend on version and collation.
- SQLite stores text according to engine encoding settings and type affinity; built-in collations have specific language limitations.

**Encoding** answers "how are characters represented as bytes?", whereas **collation** answers "how are two strings compared and sorted?". Those are two independent questions.

### 11.2. Business Code Uniqueness Depends on Comparison Semantics

Consider customer codes `'KH-An'` and `'KH-an'`:

| Policy | Expected Behavior |
|---|---|
| Case-sensitive codes | Two distinct values. |
| Case-insensitive codes | Two duplicate values. |
| Codes restricted to uppercase ASCII letters and digits | Normalize or reject invalid input before checking duplicates. |

`UNIQUE (customer_code)` enforces the right rule only when **collation, allowed character set, and normalization rules** match business policy. Moving from MySQL to PostgreSQL or SQL Server by merely porting `CREATE TABLE` can cause previously distinct codes to become duplicates, or vice versa.

### 11.3. `NULL`, Empty Strings, and Trailing Spaces

Differences requiring dedicated testing:

- Empty string `''` differs from `NULL` in many DBMSs, whereas **traditional Oracle Database** treats empty character strings identically to `NULL` in common character contexts.
- Comparing strings with trailing spaces may depend on `CHAR`/`VARCHAR` type, collation, and DBMS.
- Accent-sensitive vs. accent-insensitive, case-sensitive vs. case-insensitive, and Unicode equivalence handling can differ.
- `LOWER()` does not mean "strip all accents" or "perform full Unicode normalization."

Vietnamese text needs dedicated test cases: `An`/`an`, `Hoa`/`Hòa`, `d`/`đ`, precomposed characters, and combining diacritics. **Never infer from a collation name alone that all characters will behave identically across every engine.**

### 11.4. String Concatenation and String Functions

In standard SQL, string concatenation commonly uses `||`:

```sql
-- PostgreSQL / SQLite / Oracle: standard concatenation form.
SELECT 'Ma: ' || customer_code AS label
FROM customers;
```

In default MySQL configuration, `||` is typically interpreted as a logical OR operator unless an appropriate SQL mode is enabled; `CONCAT` can be used instead:

```sql
-- MySQL
SELECT CONCAT('Ma: ', customer_code) AS label
FROM customers;
```

In SQL Server, `CONCAT` is also available in modern versions; `+` is used for string concatenation in certain contexts with specific type and `NULL` propagation rules.

Do not swap `||` for `CONCAT` while forgetting to test `NULL`: **behavior when one argument is `NULL` can vary across functions and DBMSs**. For nullable data, decide the intended display output explicitly and use `COALESCE` when needed.

## 12. Difference 7: `NULL` and Three-Valued Logic

### 12.1. Widely Shared Baseline Rules

In standard SQL, `NULL` represents the absence of a value at that position. Ordinary comparison with `NULL` generally yields `UNKNOWN`:

```sql
SELECT customer_id
FROM customers
WHERE display_name = NULL;
```

That condition is not how you find missing names. The right query is:

```sql
SELECT customer_id
FROM customers
WHERE display_name IS NULL;
```

`WHERE` retains only rows where the predicate evaluates to `TRUE`. `FALSE` and `UNKNOWN` are discarded.

### 12.2. Null-Safe Comparison Treating Two `NULL`s as Matching

Sometimes an application needs to treat **two missing values as equivalent**. Syntax is not entirely uniform:

| DBMS | Illustrative Syntax |
|---|---|
| PostgreSQL | `a IS NOT DISTINCT FROM b` |
| MySQL | `a <=> b` |
| SQLite | `a IS b` for matching comparison semantics, or `IS NOT DISTINCT FROM` on supporting versions. |
| SQL Server 2022+ | `a IS NOT DISTINCT FROM b` |

Never assume `a = b` treats `NULL = NULL` as `TRUE`. On older SQL Server versions or where no dedicated operator exists, you can express it via compound predicates, while checking types, `NULL`, and index plans.

### 12.3. `NULL` in `UNIQUE` and `CHECK`

Even where `UNIQUE`/`CHECK` syntax exists across engines, specific rules differ:

- **`UNIQUE` and multiple `NULL` rows:** PostgreSQL permits multiple `NULL`s by default in many unique-key cases; SQL Server behaves differently for `UNIQUE` constraints containing `NULL`; SQLite and MySQL have their own rules. PostgreSQL also supports `NULLS NOT DISTINCT` in newer versions.
- **`CHECK` and `UNKNOWN`:** under standard SQL semantics, `CHECK (quantity > 0)` does not forbid `quantity = NULL`, because `NULL > 0` evaluates to `UNKNOWN`, not `FALSE`. Add `NOT NULL` when required.
- **Validation timing:** some DBMSs allow deferring certain constraints until `COMMIT`, while others do not.

**Portability is not just whether `CREATE TABLE` succeeds**; test whether invalid data is rejected in the exact same manner.

## 13. Difference 8: `GROUP BY` and Aggregate Functions

A query prone to incompatibility:

```sql
-- Unsafe if customer_id has multiple display_name values or
-- the DBMS rejects columns outside GROUP BY.
SELECT customer_id, display_name, COUNT(*)
FROM customers
GROUP BY customer_id;
```

Some DBMSs implement functional-dependency recognition or SQL modes that accept such a query; others reject it. In SQLite, selecting an ungrouped/unaggregated column can be allowed more permissively and yield non-deterministic or unclear values; MySQL behavior varies depending on `ONLY_FULL_GROUP_BY`.

**A more portable pattern** explicitly groups by every unaggregated output expression:

```sql
SELECT customer_id, display_name, COUNT(*) AS row_count
FROM customers
GROUP BY customer_id, display_name;
```

Likewise, `COUNT(*)` differs from `COUNT(column)`: the former counts rows, while the latter ignores `NULL` values. This is semantic behavior that must be preserved during migration, not merely a performance detail.

### 13.1. Conditional Counting Instead of Dialect-Specific Syntax

For instance, count paid orders per customer. A broadly portable pattern is:

```sql
SELECT c.customer_id,
       SUM(
           CASE
               WHEN o.order_status = 'PAID' THEN 1
               ELSE 0
           END
       ) AS paid_count
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
```

For each customer, `LEFT JOIN` emits at least one row, so `ELSE 0` gives customers with zero orders a count of 0. Check `NULL` logic carefully when predicate columns can be missing.

PostgreSQL supports conditional aggregates like `COUNT(*) FILTER (WHERE ...)`; several other DBMSs lack equivalent syntax. **Do not forbid useful features solely because they aren't universal**, yet keep adapters or query layers aware of how to express equivalents.

## 14. Difference 9: DDL, Foreign Keys, and Transactions

### 14.1. Similar Table Definitions Can Have Different Enforcement Timing

Four major DBMSs exhibit important differences:

| Topic | PostgreSQL | MySQL (InnoDB) | SQLite | SQL Server |
|---|---|---|---|---|
| Foreign keys enforced | Yes, per valid constraint configuration. | Yes, with InnoDB and proper declarations. | Requires enabling FK enforcement per connection and verifying settings. | Yes, though constraints may be disabled/untrusted depending on administration. |
| Deferrable FK until COMMIT | Supported via `DEFERRABLE`. | No standard deferred FK mode equivalent. | Supported for deferred FKs / supported modes when FK enforcement is enabled. | No equivalent `DEFERRABLE INITIALLY DEFERRED` syntax. |
| Deferred UNIQUE/PK | Supported for constraints declared deferrable. | No equivalent mechanism. | No PostgreSQL-equivalent mechanism for UNIQUE/PK. | No equivalent mechanism. |
| DDL inside transactions | Most DDL supports rollback, with exceptions. | Many DDL statements cause implicit commit. | DDL can generally participate in transactions, depending on command. | Many DDL statements participate in transactions within product limits. |

For SQLite, a baseline verification sequence is:

```sql
-- SQLite: enable and verify per connection before BEGIN.
PRAGMA foreign_keys = ON;
PRAGMA foreign_keys;
```

If the application uses a connection pool, **every connection** must be configured as needed. Never enable it on one connection and assume the entire pool inherits it.

In MySQL, **disabling `foreign_key_checks` is not equivalent to deferring FKs until commit**; invalid data inserted while checks are off is not automatically revalidated in full when re-enabled. Distinguish the two mechanisms clearly.

### 14.2. Transactional DDL vs. Implicit Commit

A PostgreSQL migration can commonly run:

```sql
-- PostgreSQL: example transactional schema change.
BEGIN;
ALTER TABLE orders ADD COLUMN source_channel VARCHAR(20);
ROLLBACK;
```

For DDL statements supporting transactions, `ROLLBACK` reverts the schema change. Still, not all PostgreSQL DDL can run inside a transaction block; `CREATE INDEX CONCURRENTLY`, for example, has explicit restrictions.

In MySQL, many DDL commands trigger an **implicit commit**, meaning `BEGIN ... ROLLBACK` does not roll them back like `INSERT`. Features such as **atomic DDL** preserve catalog consistency upon failure, rather than rolling back earlier DDL inside the same application transaction.

**Mandatory migration test:** if the second command fails, was the first command already committed? Can the application keep running with half-old, half-new schema?

### 14.3. `ALTER TABLE` Syntax Also Varies

Examples:

- PostgreSQL: `ALTER TABLE products ALTER COLUMN product_name TYPE VARCHAR(200)`.
- MySQL: often `ALTER TABLE products MODIFY COLUMN product_name VARCHAR(200)`.
- SQL Server: `ALTER TABLE products ALTER COLUMN product_name VARCHAR(200) NOT NULL` matching the desired nullability.
- SQLite: some alterations require **creating a new table and copying/transforming rows**, rather than changing column types in place via `ALTER COLUMN`.

Beyond syntax, verify **locking duration, table rewrites, compatibility with indexes/triggers/views, and rollback paths**. Two statements producing the same final structure can carry vastly different operational costs.

## 15. Difference 10: Transactions, Isolation Levels, and Write Locking

### 15.1. Matching Isolation Level Names Do Not Guarantee Identical Behavior

Isolation names such as `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` appear in the SQL standard and DBMS manuals. Actual behavior depends on each product's **MVCC, locking, snapshots, and conflict-detection architecture**.

For example:

- PostgreSQL implements isolation levels via MVCC and feature-specific conflict detection.
- MySQL InnoDB uses distinct locking and consistent-read mechanisms alongside transaction isolation semantics.
- SQL Server offers locking-based isolation and snapshot / read-committed-snapshot options by configuration.
- SQLite uses its own transaction and single-writer coordination model, not directly equivalent to every server-DBMS isolation level name.

**When porting an application, concurrency tests matter more than checking whether `SET TRANSACTION ISOLATION LEVEL ...` parses without error.**

### 15.2. Row Locking Uses Different Syntax

In PostgreSQL and MySQL InnoDB, a common pattern is:

```sql
-- PostgreSQL / MySQL InnoDB: DBMS-appropriate row lock.
SELECT available
FROM inventory
WHERE product_id = :product_id
FOR UPDATE;
```

SQL Server does not use `FOR UPDATE` in ordinary queries; it provides locking hints such as `UPDLOCK` in specific contexts, with different interaction alongside isolation levels and the optimizer.

SQLite likewise has its own write-locking model, with options like `BEGIN IMMEDIATE`; you cannot swap in `FOR UPDATE` expecting identical semantics.

### 15.3. Expressing Rules via Conditional Updates Can Be More Portable

For inventory, instead of issuing a plain `SELECT` and assuming the balance holds at write time, use a conditional update:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
```

The application must:

- Validate `:quantity > 0`.
- Check the **actual affected row count** (1 means success; 0 means insufficient stock or missing product).
- Execute in the same transaction as order creation per DBMS mechanics.
- Handle conflicts, deadlocks, timeouts, and retries.

The SQL looks nearly identical across multiple DBMSs, yet **transaction semantics and locking behavior** still require testing. If an order has multiple product lines, every stock deduction must either succeed together or roll back together.

## 16. Difference 11: Parameter Styles and Data-Access APIs

SQL documentation often writes `:customer_id` or `:from_date` to denote **parameters**. This is **illustrative notation**, not literal syntax accepted by every SQL console.

| Context | Typical Form | Notes |
|---|---|---|
| PostgreSQL server-side / prepared commands | `$1`, `$2` in appropriate APIs/syntax. | Drivers and ORMs may expose different placeholders client-side. |
| MySQL prepared statements / drivers | `?` or library-specific binding. | Never concatenate user input into SQL strings. |
| SQLite prepared statements | `?`, `?1`, or named parameters per API. | Binding rules depend on the library used. |
| SQL Server | `@customer_id` in T-SQL and driver parameters. | Declaration and type mapping depend on the API. |

**Never build SQL via string concatenation from user input**:

```text
Unsafe SQL:
  "SELECT * FROM customers WHERE customer_code = '" + input + "'"
```

Instead, use prepared statements with **properly typed bound parameters**. That prevents SQL injection on input values while eliminating quote, encoding, and conversion bugs.

**Limitation:** parameters typically substitute for **values**, not safely for table names, column names, or `ORDER BY` keywords. If an application lets users pick a sort column, map through an **allowlist of permitted column names** rather than interpolating raw input into SQL.

Thus, portability commonly requires separating layers:

```mermaid
flowchart TD
    A["Business rules and relational model"] --> B["Repository / Query API"]
    B --> C["PostgreSQL Adapter"]
    B --> D["MySQL Adapter"]
    B --> E["SQL Server / SQLite Adapter"]
    C --> F[("PostgreSQL")]
    D --> G[("MySQL")]
    E --> H[("Target DBMS")]
    I["Shared behavioral test suite"] --> B
```

The idea is **one shared business contract, multiple technical representations**. You do not need to build a completely separate adapter for every SQL statement; only genuine differences need isolation.

## 17. Powerful Extensions That Reduce Portability

### 17.1. JSON, Arrays, Full-Text, and Spatial Data

Modern DBMSs provide capabilities well beyond traditional tabular SQL:

- PostgreSQL: `JSONB`, arrays, specialized types and operators, GIN/GiST indexes for suitable workloads.
- MySQL: `JSON` type and dedicated JSON query functions, plus version-dependent indexing options.
- SQL Server: JSON functions and related types/features by version.
- SQLite: JSON functions in supporting builds and distinct storage characteristics.
- Oracle: version-specific JSON, analytics, and custom data types.

You cannot simply rename `JSONB` to `JSON` and assume **identical comparison behavior, operators, indexing support, and data guarantees**.

### 17.2. Indexes Are Not a "Completely Uniform" Part of All SQL

Although `CREATE INDEX` exists across many DBMSs, **index types and options** vary widely: B-tree, hash, full-text, functional/expression indexes, partial/filtered indexes, covering indexes, clustered indexes, spatial indexes, and more.

For example, in PostgreSQL:

```sql
CREATE INDEX idx_orders_paid_recent
ON orders (created_on DESC, order_id DESC)
WHERE order_status = 'PAID';
```

This is a **partial index**. SQL Server has **filtered indexes** with different syntax; MySQL and SQLite have their own capabilities. Do not drop a dialect-specific index into a shared script assuming every DBMS supports it.

**Balanced approach:** keep the logical schema and query contract consistent at the business level; **tailor index strategies to each DBMS and workload**. Expected outputs must match, while physical execution plans do not have to match.

### 17.3. Views, Procedures, Triggers, and Procedural Languages

A stored procedure written in PL/pgSQL, T-SQL, or PL/SQL cannot be assumed to port verbatim between PostgreSQL, SQL Server, and Oracle. Triggers likewise differ in syntax, firing timing, and how old/new rows are accessed.

If a system relies on triggers to maintain totals, enforce cross-row rules, or write audit logs, **migrating DBMSs means migrating business logic too**, not just tables.

Moving all logic into application code is not always ideal; sometimes DBMS constraints, triggers, or stored procedures are the safest and most efficient solution. Just make sure that dependency is **recorded explicitly as an architectural decision**.

## 18. Migration Case Study: PostgreSQL to MySQL

Suppose an application currently runs on PostgreSQL and the business wants to deploy on MySQL InnoDB. Verification should begin from the **data contract and workload**, not by hunting down every keyword to replace.

### 18.1. Migration Matrix

| PostgreSQL Component | What to Verify in MySQL | Risk If Ignored |
|---|---|---|
| `GENERATED ... AS IDENTITY` | `AUTO_INCREMENT` and existing ID allocation. | Duplicate/shifted IDs on import, FK failures. |
| `BOOLEAN` | `BOOLEAN` is a tiny-integer alias. | Values outside 0/1 allowed without proper constraint. |
| `TIMESTAMPTZ` | `TIMESTAMP`/`DATETIME` and time-zone rules. | Shifted timestamps, inaccurate daily reports. |
| `ON CONFLICT ...` | `ON DUPLICATE KEY UPDATE` with potentially different conflict targets. | Updating the wrong row when multiple unique keys exist. |
| `RETURNING` | Driver and connection-scoped ID mechanism. | Failing to retrieve the newly allocated key reliably. |
| `CREATE INDEX ... WHERE ...` | Alternative index design and capabilities. | DDL failure or slow queries. |
| `DEFERRABLE` on certain constraints | InnoDB lacks equivalent deferred FKs. | Child-before-parent insert workflows break. |
| Transactional DDL | Many MySQL DDL statements auto-commit. | Migrations fail to roll back as expected. |
| Default collation | Chosen `utf8mb4` charset and collation. | `UNIQUE` or `ORDER BY` semantics silently change. |
| `CHECK` | Verify MySQL version actually enforces it (e.g., 8.0.16+), not just parses it. | Invalid data allowed into older versions. |

### 18.2. A Controlled Migration Strategy

1. **Freeze the business specification:** which keys must be unique, whether case sensitivity applies, and how amounts and timestamps are interpreted.
2. **Extract the schema and dialect-specific features in use:** identity, triggers, procedures, views, indexes, JSON, transactions, and permissions.
3. **Design a semantically equivalent MySQL schema:** do not merely match identically named data types.
4. **Migrate targeted sample data:** Vietnamese characters, `NULL`s, timestamps, boundary monetary amounts, potential code collisions, and foreign keys.
5. **Run read/write test suites:** `SELECT`, `JOIN`, totals, constraint failures, concurrent operations, UPSERT, and retries.
6. **Measure performance:** query plans, index footprint, transaction duration, and peak load.
7. **Test migrations and rollbacks:** table creation/alteration, locking, implicit commits, and restore procedures.
8. **Reconcile post-deployment:** row counts, key values, monetary sums, orphaned rows, API error rates, and report discrepancies.

Never claim "the system supports two DBMSs" solely after executing `CREATE TABLE` and a single `SELECT`.

## 19. Strategies for Designing Portable SQL

### 19.1. Do Not Make "Portability" the Only Goal

Valid architectural options exist:

| Strategy | Approach | When Appropriate |
|---|---|---|
| **Common SQL Core** | Favor widespread constructs, minimal extensions. | Small apps, multiple target DBMSs, simple queries. |
| **Per-DBMS Adapters** | Isolate pagination, UPSERT, DDL, JSON, locking, returning. | Genuine multi-DBMS support required. |
| **ORM / Query Builder** | Generates SQL per dialect; still inspect emitted SQL. | Heavy CRUD workloads where teams want less repetitive SQL. |
| **Standardize on One DBMS** | Leverage chosen DBMS deeply while documenting switching cost. | Large systems needing specialized tuning and correctness guarantees. |
| **Hybrid** | Portable business core; use dialect features where measured value justifies it. | Most real-world applications with mixed requirements. |

ORMs help with routine syntax yet **do not eliminate differences** in collations, `NULL` in `UNIQUE`, transactions, monetary types, DDL, performance, or driver behavior. If an ORM supports multiple dialects, you must still test against **every actual target DBMS**.

### 19.2. Partition "Permitted Dependencies" by Code Layer

One organizational layout:

```text
domain/
  Customer, order, and inventory rules

repository-interface/
  createOrder(), findOrders(), reserveStock()

database-adapters/
  postgres/
    PostgreSQL queries and migrations
  mysql/
    MySQL queries and migrations

tests/
  Shared contract tests executed against every adapter
```

This directory tree is illustrative, not a mandate for a single architecture. The key takeaway is that **business logic should not interleave DBMS conditionals inside every query**.

### 19.3. Maintain a "Difference Registry" Instead of Hiding Differences

Example:

| Difference | Architectural Decision | Required Tests |
|---|---|---|
| Pagination | Adapter emits `LIMIT` or `OFFSET ... FETCH`. | 0, 1, many rows; tied timestamps; deep pages. |
| ID Generation | DBMS allocates; repository API returns assigned ID. | Concurrent inserts, retries, legacy ID imports. |
| Strings | Fixed ASCII/Unicode, normalization, and collation rules. | Upper/lower case, Vietnamese diacritics, spaces, `NULL`. |
| Date/Time | Explicit timestamp and time-zone transfer protocol. | Midnight crossings, time zones, DST where applicable. |
| Currency | Exact numeric types/classes and unit scales. | Rounding, extremes, quantity multiplication. |
| UPSERT | Explicit conflict key and update policy. | Concurrent duplicate requests, multiple unique keys. |
| FK / DDL | Per-DBMS migrations, data verification, and rollback. | FK violations, bulk loads, mid-migration errors. |
| Inventory | Conditional updates inside transactions. | Two buyers racing for last unit, deadlocks, timeouts. |

**The fewer undocumented differences you carry, the more trustworthy portability becomes.**

## 20. Minimum Compatibility Test Suite

A serious test suite validates not only rows returned, but also **rejected inputs**, ordering, exceptions, and consistency.

### 20.1. Syntax and Data Tests

- Build schemas from scratch on every DBMS without manually editing away errors.
- Insert `NULL`s, empty strings, Vietnamese Unicode text, fractional currency values, and valid dates.
- Run `LEFT JOIN` queries involving customers with zero orders.
- Verify `GROUP BY` does not rely on ungrouped columns.
- Paginate over multiple rows sharing identical sort keys.
- Compare `COUNT(*)` and `COUNT(column)`.

### 20.2. Integrity Constraint Tests

- Duplicate primary keys and business keys.
- Foreign-key values pointing to non-existent parent rows.
- `quantity = 0` or negative values; `quantity = NULL`.
- Duplicate codes differing only in case, diacritics, or Unicode representation.
- Out-of-range dates/times and numbers.
- Restoring/bulk-loading with constraints properly enabled.

A negative test passes only when **the DBMS rejects the exact scenario required by contract**, not simply when an arbitrary command fails.

### 20.3. Transaction and Concurrency Tests

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as DBMS
    participant B as Transaction B
    A->>DB: UPDATE inventory if available >= 1
    DB-->>A: 1 row updated
    B->>DB: UPDATE same product_id if available >= 1
    Note over DB: Lock/wait or conflict handling per DBMS
    A->>DB: COMMIT
    DB-->>A: Confirmed
    DB-->>B: 0 rows or conflict error per mechanism
```

This is a **test scenario**, not an exact prediction of every DBMS's lock schedule. Tests must verify that **no two confirmed orders ever reserve the same last unit**, while confirming the application properly handles zero-row updates, concurrency errors, and retries.

Additional tests:

- Concurrent UPSERT on the same key.
- Transaction failure after modifying one table and before modifying another.
- Mid-migration DDL failure.
- Committed transaction whose network response is lost.
- Read-after-write under replica lag.

### 20.4. Performance and Operations Tests

Beyond functional correctness:

- Use datasets with representative size and distribution.
- Measure query counts, p50/p95/p99 latency, CPU/I/O, and lock waits.
- Inspect execution plans via each DBMS's tools (e.g., `EXPLAIN` or execution plan output).
- Measure latency of index creation/changes, backups, restores, and replication.
- Re-evaluate performance after changing collations or data types.

Practical portability includes **maintaining quality of service**, not just getting SQL to run.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "SQL is standardized, so every SQL statement runs the same." | The standard defines many features; DBMSs implement subsets and extensions differently. |
| "If a query runs on two DBMSs, results are guaranteed identical." | Types, collations, NULLs, dates/times, and isolation behavior can still differ. |
| "Using an ORM eliminates worrying about dialects." | ORMs translate syntax, not all data, constraint, or transaction differences. |
| "Using standard SQL means never changing code." | A standard feature may be unsupported on a target DBMS or behave differently by configuration. |
| "`TIMESTAMP` stores date/time everywhere." | In SQL Server, `TIMESTAMP`/`ROWVERSION` is not a temporal type. |
| "`BOOLEAN` only ever stores TRUE/FALSE." | Some engines use numeric types or type affinity, requiring extra constraints. |
| "`LIMIT` is a universal pagination clause." | SQL Server uses `TOP` or `OFFSET ... FETCH`. |
| "`UPSERT` always updates on the exact same unique key." | Conflict resolution differs, especially with multiple `UNIQUE` keys. |
| "`UNIQUE` guarantees identical string duplicate detection across DBMSs." | Collation and `NULL` rules can differ. |
| "In SQLite, declaring a FK enforces it on every connection automatically." | FK enforcement must be enabled and verified per connection. |
| "`ROLLBACK` undoes every DDL statement in MySQL." | Many DDL commands trigger implicit commits. |
| "Porting `CREATE TABLE` is all it takes to migrate a system." | Data, SQL logic, transactions, indexes, migrations, and operations must all be migrated. |
| "Using fewer DBMS-specific features is always better." | Dialect features can boost correctness/performance; manage dependencies intentionally. |

## 22. Case Study Exercises

**Scenario 1 — Orders Pagination:** An application uses `LIMIT 20 OFFSET 40` in PostgreSQL. When moving to SQL Server, what must be considered?

**Hint:** convert syntax to `ORDER BY ... OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY` or use `TOP` where appropriate; ensure deterministic ordering and retest pagination under concurrent inserts.

**Scenario 2 — Temporal Types:** A migration creates `updated_at TIMESTAMP` in PostgreSQL. The team wants to run it unchanged on SQL Server. Is that safe?

**Hint:** no. SQL Server's `TIMESTAMP` is `ROWVERSION`, not a timestamp. Choose `DATETIME2` or `DATETIMEOFFSET` per time-zone rules and run round-trip tests.

**Scenario 3 — Duplicate Strings:** On the old database, `'KH-An'` and `'KH-an'` could coexist. On the new database, importing into a `UNIQUE` column fails. What could be the cause?

**Hint:** differing collations or case-sensitivity policies. Finalize code rules, detect collisions prior to migration, and never delete or merge rows arbitrarily.

**Scenario 4 — BOOLEAN:** A MySQL application had a `BOOLEAN` column into which `2` slipped in. How should this be handled when migrating to PostgreSQL?

**Hint:** normalize the data, clarify true/false rules, and add constraints. MySQL `BOOLEAN` is typically a `TINYINT(1)` alias that does not automatically block values outside 0/1.

**Scenario 5 — Multi-Unique-Key UPSERT:** A products table has `UNIQUE(sku)` and `UNIQUE(barcode)`. The application relies on `ON CONFLICT (sku)`. Can this be ported straight to MySQL `ON DUPLICATE KEY UPDATE`?

**Hint:** avoid doing so blindly. MySQL can trigger updates on conflicts across any matching unique key; ensure you identify which row may be updated and test cases where barcodes collide across distinct SKUs.

**Scenario 6 — Retrieving Inserted IDs:** After inserting a new order, a developer runs `SELECT MAX(order_id)` to fetch the ID. Why is that dangerous?

**Hint:** another transaction may insert concurrently. Use `RETURNING`, `OUTPUT`, or the DBMS's connection-scoped driver ID API.

**Scenario 7 — CHECK:** A table has `CHECK(quantity > 0)`, yet `quantity = NULL` is accepted. Is this an engine bug or a modeling bug?

**Hint:** under standard `CHECK` semantics, `UNKNOWN` is not treated as a violation. If quantity is mandatory, add `NOT NULL`, while also verifying whether the DBMS enforces `CHECK`.

**Scenario 8 — SQLite and FKs:** An application executes `CREATE TABLE` with an FK on SQLite yet can still insert child rows pointing to non-existent parents. What must be inspected?

**Hint:** `PRAGMA foreign_keys` state on that connection, SQLite version/build, enabling it before transactions start, the FK definition, and parent data.

**Scenario 9 — Grouping:** `SELECT customer_id, display_name, COUNT(*) GROUP BY customer_id` runs in one environment yet fails in another. How should it be rewritten to reduce dependency?

**Hint:** list required unaggregated columns in `GROUP BY` or redesign the query; never rely on the engine picking an arbitrary value.

**Scenario 10 — DDL Rollback:** A team running MySQL executes `BEGIN; ALTER TABLE ...; ROLLBACK;` expecting the schema change to disappear. Is that valid?

**Hint:** no. Many MySQL DDL commands trigger implicit commits; test reverse migrations and backups per DBMS rather than assuming `BEGIN` covers DDL.

**Scenario 11 — Currency and SQLite:** PostgreSQL uses `NUMERIC(12,2)` for prices. Moving to SQLite, is identical precision/scale enforcement and rounding guaranteed?

**Hint:** no. SQLite has flexible type affinity; define explicit storage conventions, limits, arithmetic libraries, and reconciliation tests for decimals and extremes.

**Scenario 12 — Same `SERIALIZABLE` Name:** An application sets the identically named isolation level on two DBMSs. Can concurrency tests be skipped?

**Hint:** no. Isolation implementations, conflict handling, locking, and retries can differ. Test business correctness under concurrent contention.

**Scenario 13 — Porting a Reporting JOIN:** A report joins `orders` with `order_items` and `payments`, and after switching DBMSs the total doubles. Is that definitely a dialect bug?

**Hint:** not necessarily. The query may have multiplied rows via a one-to-many join and mis-summed all along. Identify what one row represents, aggregate at the right grain, and reconcile against source data first.

**Scenario 14 — Needed Dialect Feature:** PostgreSQL uses a partial index supporting a critical query. Should it be removed merely because another DBMS lacks identical syntax?

**Hint:** not by default. Design per-DBMS indexes in adapters/migrations; keep query output contracts identical while measuring performance.

**Scenario 15 — Multi-Database Product:** A team uses an ORM supporting PostgreSQL, MySQL, and SQL Server. Can the product be declared "multi-DBMS" before running tests?

**Hint:** no. Test behavior with sample data, constraints, collations, currency/temporal types, transactions, migrations, and performance across every officially supported DBMS version.

## 23. Pre-Release Checklist for Claiming Multi-DBMS Support

1. **Lock the support list:** state exact DBMSs, minimum versions, storage engines, and required settings.
2. **Define the data contract:** keys, `NULL`s, monetary types, dates/times, Unicode/collations, and business code domains.
3. **Classify SQL:** identify which statements belong in the shared core and which require dialect adapters.
4. **Verify DDL:** fresh schema creation, migrations from older schemas, and rollback/recovery.
5. **Verify constraints:** PK/FK/UNIQUE/CHECK/NOT NULL and enforcement timing, including negative/invalid-data cases.
6. **Verify queries:** `JOIN`, `GROUP BY`, `ORDER BY`, `LIMIT`/`OFFSET`, aggregates, and `NULL` outcomes.
7. **Verify write operations:** auto-generated IDs, UPSERT, `RETURNING`/`OUTPUT`, triggers/procedures if any.
8. **Verify transactions:** write contention, deadlocks, rollbacks, retries, and `COMMIT` timeouts.
9. **Verify external data:** file imports/exports, encodings, dates/times, connections/drivers, and privileges.
10. **Verify performance:** query plans, matching indexes, realistic load, and tail latency.
11. **Document differences:** accepted edge divergences and how the application handles them.
12. **Maintain continuous testing:** re-run compatibility tests on every schema change or DBMS upgrade.

## Summary

**The SQL standard provides a common language, not a promise that all database systems behave identically.** DBMSs overlap across core constructs like `SELECT`, `JOIN`, `GROUP BY`, keys, and constraints, while differing on `LIMIT`/`FETCH`, key generation, UPSERT, data types, strings, collations, DDL, and transactions.

**True portability** means preserving the exact same business rules across DBMSs: data is interpreted consistently, invalid data is blocked, queries return equivalent results, transactions preserve integrity, and performance is verified. Getting an SQL string to execute is not enough.

An effective approach is **building on a clear SQL core**, **isolating dialect dependencies intentionally**, **specifying supported DBMSs and versions**, and **testing across systems with normal data, boundary cases, and concurrent operations**. When a dialect feature delivers major value, use it deliberately instead of avoiding it dogmatically. That is the foundation for designing databases that are both domain-accurate and sustainable to evolve.
