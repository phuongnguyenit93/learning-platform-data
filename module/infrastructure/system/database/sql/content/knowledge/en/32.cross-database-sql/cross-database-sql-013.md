# Comparison Matrix: PostgreSQL, MySQL, SQL Server, Oracle, and SQLite

SQL shares a common foundation, yet each database management system (DBMS) adds its own data types, syntax, functions, transaction semantics, and optimization behavior. A simple SELECT query can often move across systems with minimal changes, whereas a migration creating an auto-increment key, an UPSERT statement, a pagination query, or a stored procedure may require substantial rewriting.

This lesson builds a comparison matrix across five widely used DBMSs:

- **PostgreSQL**: an open-source relational DBMS with rich data types and extensions.
- **MySQL**: a popular relational DBMS in web applications; pay close attention to storage engines, especially InnoDB.
- **Microsoft SQL Server**: Microsoft's relational DBMS, using T-SQL and its own data types and functions.
- **Oracle Database**: an enterprise DBMS with SQL, PL/SQL, and deep administrative features.
- **SQLite**: an embedded, single-file database with a different deployment and concurrency model from server DBMSs.

The goal is not to memorize five separate syntax sets. The goal is to know **what is similar, what differs, what can be written portably, and what requires dialect adapters or separate migrations**.

> A SQL statement that parses and runs on all five DBMSs does not necessarily share the same semantics, numeric precision, transactional guarantees, or performance across all five. When comparing systems, verify both **results and behavior**.

## 1. Overview Map

| Topic | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Procedural extension | PL/pgSQL and other languages | SQL/PSM-like stored program syntax | T-SQL | PL/SQL | No native stored procedures |
| Auto-increment key | IDENTITY, sequence | AUTO_INCREMENT | IDENTITY | IDENTITY or sequence | INTEGER PRIMARY KEY / rowid |
| Boolean | BOOLEAN | BOOLEAN is an alias for TINYINT(1) | BIT | SQL BOOLEAN from 23c/23ai; older releases use alternatives | No dedicated BOOLEAN storage class |
| String concatenation | ||, concat | CONCAT; || is usually OR unless SQL mode changes | +, CONCAT | ||, CONCAT | || |
| Pagination | LIMIT/OFFSET, FETCH | LIMIT/OFFSET | ORDER BY + OFFSET/FETCH, TOP | OFFSET/FETCH from 12c; ROWNUM in older releases | LIMIT/OFFSET |
| UPSERT | ON CONFLICT | ON DUPLICATE KEY UPDATE | MERGE or UPDATE/INSERT pattern | MERGE | ON CONFLICT from 3.24 |
| Returning affected rows | RETURNING | No general DML RETURNING like PostgreSQL | OUTPUT | RETURNING INTO | RETURNING from 3.35 |
| JSON | json, jsonb | Native JSON | JSON typically stored in string types; JSON functions | JSON; native JSON from 21c | JSON functions; internal JSONB from 3.45 |
| Transactions | Strong support; many DDL statements transactional | InnoDB; many DDL statements cause implicit commit | Explicit/implicit transactions | DDL typically causes implicit commit | Transactions; one writer at a time |
| Stored procedures | Yes | Yes | Yes | Yes | No native support |
| Notable indexes | B-tree, GIN, GiST, BRIN | B-tree, FULLTEXT, SPATIAL | Clustered/nonclustered, columnstore, filtered | B-tree, bitmap, function-based, domain | B-tree, partial, expression |
| Quoted identifiers | "name" | \`name\` | [name] or "name" when configured appropriately | "name" | "name", plus several compatibility forms |

Table cells provide orientation. Specific versions, editions, extensions, settings, and storage engines can alter concrete capabilities.

## 2. Versions and Scope to Establish First

Never say “Oracle supports this type” or “MySQL has that syntax” without specifying the version.

Notable version milestones:

| DBMS | Key milestones to watch |
|---|---|
| PostgreSQL | Features evolve per major version; extensions carry their own versions |
| MySQL | Examples in this lesson target MySQL 8.0/8.4; UPSERT row alias syntax requires 8.0.19+ |
| SQL Server | T-SQL and feature availability depend on version and compatibility level |
| Oracle | IDENTITY from 12c; native SQL BOOLEAN and native JSON depend on newer generations |
| SQLite | UPSERT from 3.24; generated columns from 3.31; RETURNING from 3.35; JSONB from 3.45 |

Before writing production SQL, record at minimum:

- DBMS and server version.
- Driver and ORM version.
- SQL mode, collation, and timezone.
- MySQL storage engine.
- SQL Server compatibility level.
- Extensions installed on PostgreSQL or SQLite.
- Oracle edition and feature availability.

Never rely on the client version instead of the server version when checking feature support.

## 3. Data Types and Storage Rules

### 3.1. Integers and decimals

| Need | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Small integer | SMALLINT | SMALLINT | SMALLINT | NUMBER(p,0) | INTEGER storage class |
| Standard integer | INTEGER | INT | INT | NUMBER(p,0) | INTEGER |
| Large integer | BIGINT | BIGINT | BIGINT | NUMBER(19,0) commonly used | 64-bit INTEGER |
| Exact decimal | NUMERIC/DECIMAL | DECIMAL | DECIMAL/NUMERIC | NUMBER(p,s) | NUMERIC affinity, flexible storage |
| Approximate numeric | REAL/DOUBLE PRECISION | FLOAT/DOUBLE | REAL/FLOAT | BINARY_FLOAT/BINARY_DOUBLE | REAL |

**Currency values should use exact decimal types**, never floating-point types when accounting requires exact decimal arithmetic. SQLite uses dynamic type affinity and storage classes; declaring DECIMAL does not provide the same fixed-scale storage guarantees as DECIMAL in server DBMSs.

PostgreSQL example:

```sql
CREATE TABLE invoice_lines (
    line_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quantity NUMERIC(12, 3) NOT NULL,
    unit_price NUMERIC(18, 2) NOT NULL
);
```

In SQLite, if exact monetary amounts are required, consider storing the **smallest currency unit as an INTEGER** (such as cents or minor units) with a clearly defined application-level scale, rather than expecting DECIMAL affinity to behave like a fixed decimal engine.

### 3.2. String types

| DBMS | Variable-length string | Unicode/multi-byte string | Notes |
|---|---|---|---|
| PostgreSQL | TEXT, VARCHAR(n) | Database encoding, typically UTF-8 | TEXT needs no length limit n unless domain rules require one |
| MySQL | VARCHAR(n), TEXT | Charset/collation such as utf8mb4 | Choose charset and collation explicitly |
| SQL Server | VARCHAR(n), NVARCHAR(n) | NVARCHAR uses Unicode | VARCHAR supports UTF-8 with an appropriate collation/code page |
| Oracle | VARCHAR2(n), CLOB | Database/national character set | Length n semantics may be BYTE or CHAR |
| SQLite | TEXT | Internal UTF-8/UTF-16 per configuration | Declared length does not enforce limits like server DBMSs |

Do not assume `VARCHAR(100)` means the same byte or character count everywhere. Oracle supports BYTE or CHAR length semantics; SQL Server `NVARCHAR(n)` counts n UTF-16 code units; MySQL depends on the character set; SQLite does not enforce `VARCHAR(n)` maximum lengths the way server DBMSs do.

### 3.3. Boolean

PostgreSQL has a true `BOOLEAN` type:

```sql
CREATE TABLE feature_flags (
    flag_name TEXT PRIMARY KEY,
    enabled BOOLEAN NOT NULL DEFAULT FALSE
);
```

MySQL accepts `BOOLEAN`/`BOOL` as an alias for `TINYINT(1)`; it is not an independent Boolean storage type like PostgreSQL's.

SQL Server uses `BIT` for 0, 1, or NULL.

Oracle has long had `BOOLEAN` in PL/SQL, whereas a native SQL `BOOLEAN` column type arrived only in newer releases such as Oracle Database 23c/23ai. On older versions such as 19c, `NUMBER(1)` or `CHAR(1)` with a `CHECK` constraint is typically used.

SQLite has no dedicated `BOOLEAN` storage class; booleans are typically stored as 0 or 1 in `INTEGER`:

```sql
CREATE TABLE settings (
    setting_name TEXT PRIMARY KEY,
    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1))
);
```

When porting between systems, inspect NULL handling, defaults, and how the driver maps Booleans.

### 3.4. Dates and times

| DBMS | Common types | Characteristics |
|---|---|---|
| PostgreSQL | DATE, TIME, TIMESTAMP, TIMESTAMPTZ | TIMESTAMPTZ represents an absolute point in time; displayed in the session timezone |
| MySQL | DATE, TIME, DATETIME, TIMESTAMP | TIMESTAMP converts via session timezone; DATETIME carries no timezone |
| SQL Server | DATE, TIME, DATETIME2, DATETIMEOFFSET | DATETIMEOFFSET stores offset; DATETIME2 provides high fractional precision |
| Oracle | DATE, TIMESTAMP, TIMESTAMP WITH TIME ZONE, LOCAL TIME ZONE | DATE includes both calendar date and time down to seconds |
| SQLite | TEXT, REAL, INTEGER | No dedicated date/time storage type; uses conventions and date/time functions |

SQLite can store timestamps as ISO-8601 text, Julian day REAL, or Unix time INTEGER. Applications must standardize on one storage format and timezone convention.

For multi-region systems:

- Store instants in UTC or in a type with clear point-in-time semantics.
- Store the IANA timezone separately when local wall-clock timezone is needed, because a numeric offset lacks full DST history.
- Do not assume every type named `TIMESTAMP` carries a timezone.
- Test round-trip conversions through your database driver.

### 3.5. JSON

| DBMS | Storage / characteristics |
|---|---|
| PostgreSQL | `json` stores parsed input text; `jsonb` stores decomposed binary optimized for querying and indexing |
| MySQL | Native `JSON`, with validation and internal binary representation |
| SQL Server | JSON is typically stored in `NVARCHAR`; queried with `ISJSON`, `JSON_VALUE`, `OPENJSON`, and related functions |
| Oracle | Supports JSON in character/binary columns; native `JSON` data type in newer releases such as 21c |
| SQLite | JSON functions; values are typically TEXT, and SQLite's internal JSONB from 3.45 is its own binary format |

**PostgreSQL `JSONB` and SQLite `JSONB` are not binary-compatible for direct byte exchange.** Likewise, JSON in SQL Server does not imply the same native JSON column type as PostgreSQL or MySQL.

When migrating JSON data, exchange standard JSON text or use application protocols rather than copying raw binary JSON representations across DBMSs.

## 4. Auto-Increment Primary Keys and Sequences

### 4.1. Identity syntax

PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_name TEXT NOT NULL
);
```

MySQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL
) ENGINE = InnoDB;
```

SQL Server:

```sql
CREATE TABLE dbo.customers (
    customer_id BIGINT IDENTITY(1,1) PRIMARY KEY,
    customer_name NVARCHAR(200) NOT NULL
);
```

Oracle 12c+:

```sql
CREATE TABLE customers (
    customer_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_name VARCHAR2(200) NOT NULL
);
```

SQLite:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL
);
```

In SQLite, `INTEGER PRIMARY KEY` is typically an alias for `ROWID`. The `AUTOINCREMENT` keyword carries special semantics preventing reuse of previously assigned ROWIDs, yet it adds overhead and is unnecessary for most workloads. `AUTOINCREMENT` applies only to the appropriate `INTEGER PRIMARY KEY` form.

### 4.2. ALWAYS vs. BY DEFAULT in PostgreSQL and Oracle

PostgreSQL:

- `GENERATED ALWAYS AS IDENTITY`: prevents applications from supplying explicit values normally unless an explicit override clause is specified.
- `GENERATED BY DEFAULT AS IDENTITY`: allows supplying explicit values.

Oracle offers identity options with similar intent, though exact syntax and override rules differ. When importing data with existing IDs, plan to synchronize sequences or identity generators afterward.

### 4.3. Standalone sequences

PostgreSQL:

```sql
CREATE SEQUENCE order_number_seq START WITH 1000;

SELECT nextval('order_number_seq');
```

Oracle:

```sql
CREATE SEQUENCE order_number_seq START WITH 1000 INCREMENT BY 1;

SELECT order_number_seq.NEXTVAL FROM dual;
```

SQL Server has a `SEQUENCE` object:

```sql
CREATE SEQUENCE dbo.order_number_seq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1;

SELECT NEXT VALUE FOR dbo.order_number_seq;
```

MySQL typically uses `AUTO_INCREMENT` rather than an equivalent standalone sequence object of this form. SQLite typically uses `INTEGER PRIMARY KEY`/`ROWID`.

Sequences and identity columns do not guarantee gap-free numbering. Rollbacks, caching, errors, or ID generation before commit can leave gaps. Never use contiguous IDs as proof that no transactions failed.

## 5. String Concatenation and NULL Handling

### 5.1. String concatenation

| DBMS | Common approach |
|---|---|
| PostgreSQL | `a || b` or `concat(a, b)` |
| MySQL | `CONCAT(a, b)`; `||` defaults to logical OR unless SQL mode overrides it |
| SQL Server | `a + b` or `CONCAT(a, b)` |
| Oracle | `a || b` or `CONCAT(a, b)` |
| SQLite | `a || b` |

PostgreSQL/Oracle/SQLite example:

```sql
SELECT first_name || ' ' || last_name AS full_name
FROM people;
```

MySQL:

```sql
SELECT CONCAT(first_name, ' ', last_name) AS full_name
FROM people;
```

SQL Server:

```sql
SELECT CONCAT(first_name, ' ', last_name) AS full_name
FROM dbo.people;
```

### 5.2. NULL behavior in concatenation

Do not assume identical rules:

- In PostgreSQL, the `||` operator returns NULL if either operand is NULL; the `concat` function has its own rules and ignores NULL arguments.
- In MySQL, `CONCAT` returns NULL if any argument is NULL; `CONCAT_WS` skips NULL values.
- In SQL Server, `+` depends on `CONCAT_NULL_YIELDS_NULL` (always ON in modern releases); `CONCAT` treats NULL as an empty string.
- Oracle treats empty strings as NULL in SQL; concatenation has special rules so concatenating NULL with a string typically yields the non-null string.
- In SQLite, `||` returns NULL if an operand is NULL.

To make behavior explicit, write it out:

```sql
SELECT
    COALESCE(first_name, '') || ' ' ||
    COALESCE(last_name, '') AS full_name
FROM people;
```

This form works on PostgreSQL/Oracle/SQLite; MySQL and SQL Server can use `CONCAT`/`CONCAT_WS` per desired semantics. If empty strings and NULL must remain distinct, do not normalize both to the same value.

## 6. Identifiers, Quoting, and Case Sensitivity

Table and column names can be quoted, yet quoting syntax and identifier storage differ across DBMSs.

| DBMS | Common quoting | Unquoted identifier rule |
|---|---|---|
| PostgreSQL | "order" | Folded to lowercase |
| MySQL | \`order\` | Table name case may depend on OS and `lower_case_table_names` |
| SQL Server | [order] or "order" when `QUOTED_IDENTIFIER` is ON | Typically governed by collation |
| Oracle | "Order" | Folded to uppercase |
| SQLite | "order" | Case-insensitive identifier matching |

Example:

```sql
SELECT "customerName"
FROM customers;
```

Avoid creating case-sensitive quoted identifiers unless truly necessary. A name like `"CustomerName"` forces every query on PostgreSQL or Oracle to quote the identifier with exact casing.

### 6.1. Reserved words

Avoid naming columns `ORDER`, `USER`, `GROUP`, `KEY`, or other common keywords whenever possible. Use clear domain names such as `order_status`, `user_id`, or `group_code`.

Quoting identifiers does not replace allowlisting in dynamic SQL. If a user can choose a column name, map the input value to a fixed allowlisted identifier.

### 6.2. Schema naming

PostgreSQL commonly uses schemas such as `public`; SQL Server uses `dbo`; Oracle schemas correspond to users; MySQL treats `database` and `schema` nearly synonymously; SQLite uses `main`, `temp`, and attached databases.

Do not assume a uniform database/schema hierarchy when writing migrations or access grants.

## 7. Pagination: LIMIT, OFFSET, FETCH, and TOP

PostgreSQL, MySQL, and SQLite support `LIMIT`/`OFFSET`:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
LIMIT 20 OFFSET 40;
```

SQL Server:

```sql
SELECT product_id, product_name
FROM dbo.products
ORDER BY product_id
OFFSET 40 ROWS
FETCH NEXT 20 ROWS ONLY;
```

SQL Server requires `ORDER BY` when using `OFFSET`/`FETCH`.

Oracle 12c+:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
OFFSET 40 ROWS
FETCH NEXT 20 ROWS ONLY;
```

Older Oracle releases typically use `ROWNUM` or analytic functions for pagination.

### 7.1. Always use a deterministic ORDER BY

Pagination without `ORDER BY` makes no ordering guarantee. Ordering by a non-unique column can also cause rows to jump between pages as data changes.

Include a unique key as a tie-breaker:

```sql
ORDER BY created_at DESC, product_id DESC
```

### 7.2. Large OFFSET values can be expensive

To reach very deep pages, the DBMS may have to scan and discard many rows. For large datasets with stable sort order, consider keyset pagination:

```sql
SELECT product_id, created_at, product_name
FROM products
WHERE
    created_at < :last_created_at
    OR (
        created_at = :last_created_at
        AND product_id < :last_product_id
    )
ORDER BY created_at DESC, product_id DESC
FETCH FIRST 20 ROWS ONLY;
```

The `FETCH FIRST` clause shown works on modern PostgreSQL and Oracle; adjust the row-limiting syntax for MySQL, SQLite, or SQL Server. The keyset predicate and supporting index are the core mechanism.

## 8. UPSERT: Insert or Update

UPSERT is a common operation whose syntax varies noticeably across DBMSs.

### 8.1. PostgreSQL: ON CONFLICT

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('A-001', 'Phone Alpha', 120.00)
ON CONFLICT (sku)
DO UPDATE SET
    product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price
RETURNING product_id, sku, unit_price;
```

`EXCLUDED` represents the proposed row that could not be inserted due to a conflict. PostgreSQL supports `RETURNING` to inspect the post-operation row.

### 8.2. MySQL: ON DUPLICATE KEY UPDATE

MySQL 8.0.19+ supports row aliases in `INSERT`:

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('A-001', 'Phone Alpha', 120.00) AS incoming
ON DUPLICATE KEY UPDATE
    product_name = incoming.product_name,
    unit_price = incoming.unit_price;
```

The older syntax referencing `VALUES(column)` in the UPDATE clause was deprecated in MySQL 8.0.20, though it remains in several releases. Pick syntax according to your target server version.

In MySQL, a conflict can occur on any matching unique key; understand every unique index on the table and verify the intended target behavior.

### 8.3. SQL Server: MERGE or UPDATE/INSERT pattern

MERGE example:

```sql
MERGE dbo.products AS target
USING (
    SELECT
        N'A-001' AS sku,
        N'Phone Alpha' AS product_name,
        CAST(120.00 AS DECIMAL(12,2)) AS unit_price
) AS source
ON target.sku = source.sku
WHEN MATCHED THEN
    UPDATE SET
        product_name = source.product_name,
        unit_price = source.unit_price
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, unit_price)
    VALUES (source.sku, source.product_name, source.unit_price);
```

`MERGE` has subtle semantics and historical concurrency considerations that must be evaluated carefully. Under high write concurrency, you can use a transaction and an UPDATE-then-INSERT pattern with appropriate locking and unique constraints; never copy `MERGE` blindly while ignoring race conditions.

### 8.4. Oracle: MERGE

```sql
MERGE INTO products target
USING (
    SELECT
        'A-001' AS sku,
        'Phone Alpha' AS product_name,
        120.00 AS unit_price
    FROM dual
) source
ON (target.sku = source.sku)
WHEN MATCHED THEN
    UPDATE SET
        target.product_name = source.product_name,
        target.unit_price = source.unit_price
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, unit_price)
    VALUES (source.sku, source.product_name, source.unit_price);
```

Oracle uses `DUAL` for a single-row literal SELECT in this example. Oracle's `MERGE` has specific rules, such as prohibiting updating the same target row multiple times in one `MERGE` operation.

### 8.5. SQLite: ON CONFLICT

SQLite 3.24+ supports UPSERT:

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('A-001', 'Phone Alpha', 120.00)
ON CONFLICT(sku) DO UPDATE SET
    product_name = excluded.product_name,
    unit_price = excluded.unit_price;
```

`excluded` refers to the proposed row for insertion. Do not confuse `ON CONFLICT` UPSERT with `INSERT OR REPLACE`: `REPLACE` can delete the existing row and insert a new one under conflict resolution rules, affecting triggers, foreign keys, and row identity.

### 8.6. UPSERT does not replace a unique constraint

You need a unique constraint or index defining the business key. Without appropriate uniqueness enforcement, the DBMS cannot identify which two rows represent the same entity.

Concurrent UPSERTs also require reviewing concurrency behavior, triggers, auditing, and side effects. Never assume “one statement” behaves identically across every engine.

## 9. Returning Rows Affected by INSERT/UPDATE/DELETE

| DBMS | Mechanism |
|---|---|
| PostgreSQL | `RETURNING` |
| MySQL | No equivalent general DML `RETURNING` in MySQL 8.x; use generated keys or transaction-scoped SELECT |
| SQL Server | `OUTPUT inserted/deleted` |
| Oracle | `RETURNING INTO` in PL/SQL/DML |
| SQLite | `RETURNING` from 3.35 |

PostgreSQL:

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('B-002', 'Tablet', 300.00)
RETURNING product_id, sku;
```

SQL Server:

```sql
INSERT INTO dbo.products (sku, product_name, unit_price)
OUTPUT inserted.product_id, inserted.sku
VALUES ('B-002', N'Tablet', 300.00);
```

Oracle PL/SQL:

```sql
DECLARE
    v_id products.product_id%TYPE;
BEGIN
    INSERT INTO products (sku, product_name, unit_price)
    VALUES ('B-002', 'Tablet', 300.00)
    RETURNING product_id INTO v_id;

    DBMS_OUTPUT.PUT_LINE(v_id);
END;
/
```

SQLite:

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('B-002', 'Tablet', 300.00)
RETURNING product_id, sku;
```

MySQL commonly uses JDBC `getGeneratedKeys()` or `LAST_INSERT_ID()` on the same connection when appropriate. For complex updates, re-query the row by its unique key within the appropriate transaction and consistency model.

Never replace a key-based SELECT with a global variable or a different connection; generated keys are scoped to the current session/connection.

## 10. Transactions and DDL: Crucial Differences

### 10.1. DML transactions

Every DBMS supports transactions, though exact guarantees depend on engine and configuration:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 2;

COMMIT;
```

Transaction-start syntax varies: SQL Server commonly uses `BEGIN TRANSACTION`; Oracle starts transactions implicitly on DML and uses `COMMIT`/`ROLLBACK`; MySQL uses `START TRANSACTION` or `BEGIN`; SQLite uses `BEGIN [DEFERRED|IMMEDIATE|EXCLUSIVE]`.

### 10.2. DDL and implicit commit

| DBMS | Key characteristic |
|---|---|
| PostgreSQL | Many DDL statements can run inside a transaction and roll back; exceptions/limits exist per statement |
| MySQL | Many DDL statements cause an implicit commit; never assume rollback undoes schema changes |
| SQL Server | Many DDL statements support transactions, though not all administrative/DDL actions are equally transactional |
| Oracle | DDL typically performs an implicit commit before and after the statement |
| SQLite | DDL can participate in transactions; exact behavior depends on the command and connection |

MySQL and Oracle should not be treated like PostgreSQL when writing migrations:

```sql
BEGIN;

ALTER TABLE products ADD COLUMN note VARCHAR(100);

ROLLBACK;
```

Never assume `ROLLBACK` will remove the newly added column on MySQL or Oracle. Consult the target DBMS documentation for each specific statement.

### 10.3. Savepoints

All five systems provide savepoints with varying levels of support:

```sql
SAVEPOINT before_optional_step;

-- Secondary operation

ROLLBACK TO SAVEPOINT before_optional_step;
```

Syntax for rolling back to a savepoint, releasing a savepoint, and behavior on error vary. SQL Server uses `SAVE TRANSACTION` and `ROLLBACK TRANSACTION savepoint_name`; Oracle lacks a universal `RELEASE SAVEPOINT`; SQLite, PostgreSQL, and MySQL share similar `SAVEPOINT`/`ROLLBACK TO` syntax with distinct transaction semantics.

### 10.4. Isolation levels

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` appear in multiple systems, yet their implementation semantics are not uniform.

- PostgreSQL uses MVCC with its own snapshot semantics.
- MySQL InnoDB uses MVCC plus gap/next-key locking in several query modes.
- SQL Server combines locking isolation with row-versioning modes such as `READ_COMMITTED_SNAPSHOT` and `SNAPSHOT`.
- Oracle uses read consistency/MVCC with its own semantics.
- SQLite uses transactions and snapshot/read locking per journal mode, allowing only one writer at a time.

Never infer that matching isolation-level names guarantee identical anomalies, lock footprints, or concurrency behavior.

## 11. Stored Procedures, Functions, and Triggers

| DBMS | Language / capabilities |
|---|---|
| PostgreSQL | Functions and procedures; PL/pgSQL; procedures can manage transactions under appropriate conditions |
| MySQL | Stored procedures, functions, triggers; routine restrictions |
| SQL Server | Stored procedures, functions, triggers in T-SQL |
| Oracle | Procedures, functions, packages, triggers in PL/SQL |
| SQLite | No native stored procedures; supports triggers, views, and application/extension-registered functions |

### 11.1. Procedures and functions are not the same

A procedure is typically called to perform an action; a function usually returns a value and can participate in query expressions. Exact boundaries and rules differ across DBMSs.

PostgreSQL:

```sql
CREATE OR REPLACE FUNCTION add_tax(amount NUMERIC)
RETURNS NUMERIC
LANGUAGE SQL
AS $$
    SELECT amount * 1.1;
$$;

SELECT add_tax(100);
```

SQL Server:

```sql
CREATE FUNCTION dbo.add_tax(@amount DECIMAL(12,2))
RETURNS DECIMAL(12,2)
AS
BEGIN
    RETURN @amount * 1.1;
END;
```

Oracle:

```sql
CREATE OR REPLACE FUNCTION add_tax(p_amount NUMBER)
RETURN NUMBER
IS
BEGIN
    RETURN p_amount * 1.1;
END;
/
```

You cannot copy function bodies verbatim across engines because procedural languages, variable declarations, exception handling, and transaction rules all differ.

### 11.2. SQLite has no native stored procedures

You can use triggers and application-registered user-defined functions, yet those are not stored procedures saved inside and invoked from the database like PL/SQL or T-SQL routines.

When migrating from Oracle or SQL Server to SQLite, procedure logic generally moves up to the application/service layer or gets redesigned around bounded triggers and views.

## 12. Date/Time Functions and Current Timestamp

Function names differ:

| Goal | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Current timestamp | `CURRENT_TIMESTAMP`, `now()` | `CURRENT_TIMESTAMP`, `NOW()` | `CURRENT_TIMESTAMP`, `SYSDATETIME()` | `CURRENT_TIMESTAMP`, `SYSTIMESTAMP` | `datetime('now')`, `CURRENT_TIMESTAMP` |
| Add days | `interval` | `DATE_ADD` | `DATEADD` | `date + number` or `INTERVAL` | `date()`/`datetime()` modifiers |
| Extract year | `EXTRACT(YEAR FROM d)` | `YEAR(d)` | `YEAR(d)` | `EXTRACT(YEAR FROM d)` | `strftime('%Y', d)` |
| Type cast | `CAST` | `CAST`/`CONVERT` | `CAST`/`CONVERT` | `CAST`/`TO_DATE`/`TO_TIMESTAMP` | `CAST` constrained by storage classes |

PostgreSQL example:

```sql
SELECT CURRENT_TIMESTAMP,
       CURRENT_TIMESTAMP + INTERVAL '7 days';
```

MySQL:

```sql
SELECT CURRENT_TIMESTAMP,
       DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 7 DAY);
```

SQL Server:

```sql
SELECT SYSDATETIME(),
       DATEADD(day, 7, SYSDATETIME());
```

Oracle:

```sql
SELECT SYSTIMESTAMP,
       SYSTIMESTAMP + INTERVAL '7' DAY
FROM dual;
```

SQLite:

```sql
SELECT CURRENT_TIMESTAMP,
       datetime('now', '+7 days');
```

Watch precision, timezone, and return types carefully. `CURRENT_TIMESTAMP` does not necessarily have the same precision or timezone semantics across DBMSs.

## 13. NULL-Handling and Conditional Functions

Common functions:

| Purpose | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Fallback when NULL | `COALESCE` | `COALESCE`, `IFNULL` | `COALESCE`, `ISNULL` | `COALESCE`, `NVL` | `COALESCE`, `IFNULL` |
| Conditional branching | `CASE` | `CASE`, `IF()` | `CASE`, `IIF()` | `CASE`, `DECODE` | `CASE`, `iif()` depending on version |
| Type casting | `CAST`, `::` | `CAST`, `CONVERT` | `CAST`, `CONVERT` | `CAST`, `TO_CHAR`/`TO_NUMBER` | `CAST` with affinity |

`COALESCE` is a relatively portable choice:

```sql
SELECT COALESCE(phone_number, 'Not provided')
FROM customers;
```

Avoid vendor-specific functions when a portable expression already fits. Note that `ISNULL`, `IFNULL`, and `NVL` can differ in return-type resolution, argument count, or implicit conversions.

### 13.1. NULL and comparisons

In SQL, NULL represents a missing or unknown value; it does not equal 0 and is not equal to an empty string in most DBMSs. Use `IS NULL`/`IS NOT NULL`:

```sql
SELECT *
FROM customers
WHERE phone_number IS NULL;
```

Never write `phone_number = NULL`. Oracle treats empty strings as NULL in SQL, which is a major difference when porting data.

## 14. CTEs, Window Functions, and Modern Query Syntax

CTEs generally share similar syntax:

```sql
WITH customer_totals AS (
    SELECT
        customer_id,
        SUM(amount) AS total_amount
    FROM orders
    GROUP BY customer_id
)
SELECT *
FROM customer_totals
WHERE total_amount > 1000;
```

Window function:

```sql
SELECT
    customer_id,
    order_id,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY order_date DESC, order_id DESC
    ) AS row_num
FROM orders;
```

All five modern DBMSs support CTEs and window functions, though older versions may lack specific capabilities. SQL Server supports CTEs and window functions; Oracle, PostgreSQL, MySQL, and SQLite also support them, though frame clauses, recursive CTEs, materialization hints, and function details vary.

Never treat a CTE as always being a materialized temporary table. Planners can inline or materialize CTEs depending on DBMS, version, and query structure.

## 15. Indexes and Optimization Strategies

| DBMS | Notable index types | When used |
|---|---|---|
| PostgreSQL | B-tree, GIN, GiST, BRIN, hash, partial/expression | Equality/range, JSON/array, spatial, large physically ordered data |
| MySQL InnoDB | B-tree, FULLTEXT, SPATIAL, functional key parts | Equality/range, text search, spatial |
| SQL Server | Clustered/nonclustered, filtered, included columns, columnstore, spatial | OLTP, covering queries, analytics, spatial |
| Oracle | B-tree, bitmap, function-based, domain, partitioned indexes | OLTP, analytic/warehouse, expressions, specialized domains |
| SQLite | B-tree, partial, expression, covering | Embedded apps, schema-aligned filtering/sorting |

### 15.1. Indexes are not a free speedup button

Indexes increase:

- Storage consumption.
- `INSERT`/`UPDATE`/`DELETE` overhead.
- Maintenance and vacuum/rebuild work depending on DBMS.
- Planner search complexity.

Create indexes strictly based on actual workloads and execution plans.

### 15.2. Partial and filtered indexes

PostgreSQL:

```sql
CREATE INDEX active_users_email_idx
ON users(email)
WHERE is_active = TRUE;
```

SQL Server filtered index:

```sql
CREATE INDEX active_users_email_idx
ON dbo.users(email)
WHERE is_active = 1;
```

SQLite also supports partial indexes:

```sql
CREATE INDEX active_users_email_idx
ON users(email)
WHERE is_active = 1;
```

MySQL and Oracle do not provide general partial indexes with this exact syntax; generated or function-based columns or alternative index designs can be used depending on requirements.

### 15.3. Expression and function-based indexes

PostgreSQL:

```sql
CREATE INDEX users_lower_email_idx
ON users (LOWER(email));
```

Oracle:

```sql
CREATE INDEX users_lower_email_idx
ON users (LOWER(email));
```

SQLite supports expression indexes; SQL Server can index persisted/deterministic computed columns under appropriate conditions; MySQL supports functional indexes in modern releases. Deterministic rules, collation, and precision details differ.

## 16. JOIN Types and Foreign Keys

Support for `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, and `FULL OUTER JOIN` varies by DBMS and version. Modern SQLite supports `RIGHT` and `FULL OUTER JOIN` in newer releases; older releases did not.

A relatively portable `LEFT JOIN` query:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

Foreign keys and `ON DELETE`/`UPDATE CASCADE` are widespread across DBMSs, yet storage engine and configuration matter. In MySQL, use InnoDB to obtain expected transaction and foreign key behavior; never infer behavior from legacy engines with partial support.

SQLite provides `PRAGMA foreign_keys`; applications must ensure enforcement is enabled on each connection according to deployment conventions. Never assume every connection enforces foreign keys just because DDL declares `FOREIGN KEY`.

## 17. Parameter Placeholders by Driver

Server-side SQL placeholders and application library placeholders are not always identical.

| Environment | Common placeholders |
|---|---|
| PostgreSQL native prepared statements | `$1, $2` |
| JDBC PreparedStatement | `?` |
| MySQL prepared statement protocol/driver | `?` |
| SQL Server T-SQL procedures / `sp_executesql` | `@parameter` |
| Oracle SQL/PLSQL bind | `:parameter` |
| SQLite DB-API / drivers | `?`, `?1`, `:name`, or driver-supported forms |

Python DB-API, for instance, defines multiple paramstyles: `qmark`, `named`, `format`, `pyformat`, and `numeric`. Never copy placeholders from one driver to another without verifying the adapter.

**Never concatenate values into SQL to work around placeholder differences.** Let the driver or ORM manage binding and implement dialect-specific adapters.

## 18. Error Handling and Error Codes

Each DBMS has its own exception model:

- PostgreSQL: `SQLSTATE`, `EXCEPTION` in PL/pgSQL.
- MySQL: handlers in stored programs, `SIGNAL`/`RESIGNAL`.
- SQL Server: `TRY`/`CATCH`, `THROW`, `ERROR_*` functions.
- Oracle: `EXCEPTION`, `RAISE`, `SQLCODE`/`SQLERRM`.
- SQLite: result codes / extended result codes via the API; no stored PL/SQL-like exception blocks.

Do not build applications around parsing error message strings. Use `SQLSTATE`, vendor error codes, or driver-provided exception types, and map them to business errors.

PostgreSQL example:

```sql
DO $$
BEGIN
    INSERT INTO products(sku, product_name)
    VALUES ('A-001', 'Duplicate');
EXCEPTION
    WHEN unique_violation THEN
        RAISE NOTICE 'SKU already exists';
END;
$$;
```

SQL Server:

```sql
BEGIN TRY
    INSERT INTO dbo.products(sku, product_name)
    VALUES ('A-001', N'Duplicate');
END TRY
BEGIN CATCH
    SELECT
        ERROR_NUMBER() AS error_number,
        ERROR_MESSAGE() AS error_message;
    THROW;
END CATCH;
```

Oracle:

```sql
BEGIN
    INSERT INTO products(sku, product_name)
    VALUES ('A-001', 'Duplicate');
EXCEPTION
    WHEN DUP_VAL_ON_INDEX THEN
        DBMS_OUTPUT.PUT_LINE('SKU already exists');
END;
/
```

Never swallow transaction errors without checking transaction state afterward. Several DBMSs place the transaction or subtransaction into an error state requiring rollback before further work can proceed.

## 19. Side-by-Side Syntax Matrix for Common Operations

This section places examples side by side to highlight where adapters are required.

### 19.1. Fetch the first 10 rows

PostgreSQL/MySQL/SQLite:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
LIMIT 10;
```

SQL Server:

```sql
SELECT TOP (10) product_id, product_name
FROM dbo.products
ORDER BY product_id;
```

Oracle 12c+:

```sql
SELECT product_id, product_name
FROM products
ORDER BY product_id
FETCH FIRST 10 ROWS ONLY;
```

### 19.2. Current timestamp

PostgreSQL:

```sql
SELECT CURRENT_TIMESTAMP;
```

MySQL:

```sql
SELECT CURRENT_TIMESTAMP;
```

SQL Server:

```sql
SELECT SYSDATETIME();
```

Oracle:

```sql
SELECT SYSTIMESTAMP FROM dual;
```

SQLite:

```sql
SELECT CURRENT_TIMESTAMP;
```

All express “current point in time,” yet return types, precision, and timezone semantics differ.

### 19.3. Fallback value for NULL

Portable:

```sql
SELECT COALESCE(phone, 'Unknown')
FROM customers;
```

This is a strong example of shared syntax usable across all five DBMSs, provided the argument data types are compatible.

### 19.4. Insert a row and retrieve its ID

No single DML statement works verbatim across all five systems:

- PostgreSQL: `INSERT ... RETURNING`.
- MySQL: generated keys via driver or `LAST_INSERT_ID()` on the same connection.
- SQL Server: `INSERT ... OUTPUT inserted.id`.
- Oracle: `INSERT ... RETURNING id INTO variable`.
- SQLite 3.35+: `INSERT ... RETURNING`.

Define an interface at the repository layer — such as `createProduct` returning a `Product` with its ID — and implement DBMS-specific adapters. Business services do not need to know differing SQL dialects.

## 20. Notable Engine Quirks to Remember

### 20.1. Oracle treats empty strings as NULL

This is an impactful difference. An application writing an empty string into an Oracle `VARCHAR2` column receives `NULL` semantics, whereas PostgreSQL, MySQL, SQL Server, and SQLite store an empty string as a distinct non-NULL value.

Migrations must decide:

- Are empty strings valid domain values?
- Should they be normalized to NULL?
- Do unique constraints behave differently with NULL?
- Do search predicates need adjustment?

### 20.2. SQLite uses type affinity

SQLite does not strictly enforce column types in ordinary tables the way many server DBMSs do. A column declared `VARCHAR(20)` can still hold values of another storage class or strings longer than 20 characters.

SQLite introduced `STRICT` tables in 3.37, yet its type set and rules still differ from server relational DBMSs. If an application relies on `CHECK`, `STRICT`, or schema validation, test it on the exact target version.

### 20.3. MySQL engine affects semantics

InnoDB supports transactions and foreign keys. Other engines have different capabilities. Therefore, `CREATE TABLE` statements on MySQL should specify `ENGINE=InnoDB` explicitly when the application depends on transactional DML and foreign keys.

### 20.4. SQL Server collations can be case-sensitive

Column names, string data, and `LIKE` comparisons can all depend on collation. Never assume SQL Server is always case-insensitive simply because one common instance uses a case-insensitive default.

### 20.5. PostgreSQL extensions vastly expand SQL capabilities

PostgreSQL offers extensions such as PostGIS, `pg_trgm`, `hstore`, and many others. Extensions must be installed and enabled at compatible versions; not every PostgreSQL deployment includes the same extensions.

## 21. Designing Portable SQL and Vendor-Specific Boundaries

Do not force every query into the lowest common denominator. Split data access into three layers.

### 21.1. Portable SQL layer

Prefer portable SQL for common logic:

- `SELECT`, `INSERT`, `UPDATE`, `DELETE`.
- `INNER`/`LEFT JOIN`.
- `GROUP BY`, `HAVING`.
- `CASE`, `COALESCE`.
- `EXISTS`, subqueries, basic CTEs.
- Standard window functions when the minimum supported versions provide them.
- Primary keys, unique constraints, foreign keys, and `CHECK` constraints where supported.

### 21.2. Per-DBMS adapter layer

Isolate inside repository/dialect implementations:

- Identity and generated keys.
- UPSERT.
- `RETURNING`/`OUTPUT`.
- Pagination.
- JSON operators.
- Date arithmetic.
- Bulk inserts.
- Locking syntax.
- Error code mapping.

Example interface:

```java
public interface ProductRepository {
    Product create(ProductInput input);
    Product findBySku(String sku);
    Product upsert(ProductInput input);
    List<Product> search(String text, PageRequest page);
}
```

Implementations can use DBMS-specific SQL while honoring the exact same business contract.

### 21.3. Vendor-specific layer that should not pretend to be portable

Capabilities such as:

- PostgreSQL GIN/GiST/PostGIS.
- SQL Server columnstore, temporal tables, and specialized T-SQL.
- Oracle packages, partitioning, and advanced enterprise features.
- MySQL full-text/spatial engine behavior.
- SQLite FTS5, R-tree, and embedded deployment patterns.

should be treated as vendor-specific capabilities. When switching DBMSs, entire features may need redesign rather than simple SQL translation.

## 22. Migration Strategy Across DBMSs

A sound migration plan clarifies schema, data, and runtime behavior.

### 22.1. Schema inventory

Collect:

- Tables, columns, and data types.
- Primary, foreign, unique, and check constraints.
- Defaults and generated expressions.
- Identities and sequences.
- Indexes and partial/functional indexes.
- Views, procedures, functions, and triggers.
- Grants, roles, and policies.
- Extensions and vendor-specific objects.

### 22.2. Data type mapping

Create a mapping table with explicit decision owners:

| Source | Target | Questions to resolve |
|---|---|---|
| BOOLEAN | TINYINT/BIT/NUMBER/INTEGER | Are NULLs and defaults preserved? |
| NUMERIC(p,s) | DECIMAL/NUMBER/INTEGER cents | Are precision and rounding equivalent? |
| TIMESTAMPTZ | DATETIMEOFFSET/TIMESTAMP WITH TZ/TEXT | Are instant and timezone preserved? |
| JSONB | JSON/TEXT/native JSON | Which indexes and operators must be rewritten? |
| ARRAY | JSON/join table/vendor type | How do relationships and queries change? |
| UUID | UUID/BINARY/CHAR/TEXT | Byte ordering, canonical formatting, and indexing? |
| ENUM | CHECK/lookup table/native enum | How are new values added and migrated? |

### 22.3. Data migration

- Lock down encoding and collation.
- Perform timezone conversions deliberately.
- Normalize empty strings vs. NULL where needed.
- Handle precision limits and overflow.
- Synchronize sequences/identities after bulk loading.
- Validate foreign keys and uniqueness.
- Transfer JSON as canonical text.
- Reconcile row counts, checksums, and business aggregates.

### 22.4. Translating database logic

Procedures, triggers, and views cannot be translated mechanically by renaming functions. Analyze:

- Side effects.
- Transaction boundaries.
- Exception behavior.
- Locking and concurrency.
- Security context and definer rights.
- Dynamic SQL.
- Generated keys.
- Trigger firing order and multi-row semantics.

### 22.5. Parallel runs and reconciliation

Where the system permits, run read-only comparisons or dual-runs during cutover:

- Compare business query results.
- Compare aggregate totals.
- Compare timestamps and rounding.
- Compare NULL handling.
- Compare pagination ordering.
- Compare unique conflict behavior.
- Compare rollback and failure paths.

Never cut over production traffic solely because the DDL schema executed without syntax errors.

## 23. Cross-DBMS Testing

A portable test suite separates behavioral semantics tests from syntax tests.

### 23.1. Contract tests

Run the same business contract against every supported backend:

- Create a record and return its ID.
- Look up by unique key.
- UPSERT on conflict.
- Deterministic pagination ordering.
- Money-transfer transaction: both updates commit or roll back atomically.
- NULL vs. empty string behavior.
- Timestamps and timezones.
- Unique constraints under two concurrent writers.
- Foreign keys and cascades.

### 23.2. Testing specific versions and features

Do not just test “PostgreSQL”; test the exact supported PostgreSQL version. The same holds for MySQL, SQL Server, Oracle, and SQLite.

An internal feature matrix can document:

| Feature | PostgreSQL baseline | MySQL baseline | SQL Server baseline | Oracle baseline | SQLite baseline |
|---|---|---|---|---|---|
| UPSERT | `ON CONFLICT` | `ON DUPLICATE KEY` | `MERGE`/adapter | `MERGE` | `ON CONFLICT` |
| RETURNING | Yes | Not general | `OUTPUT` | `RETURNING INTO` | 3.35+ |
| JSON | `json`/`jsonb` | `JSON` | functions on text | version-dependent native | JSON functions |
| Partial index | Yes | Not general | Filtered index | No identical syntax | Yes |

Fill in your project's exact versions before adopting this table as a release gate.

### 23.3. Integration tests require real DBMSs

SQLite is not a faithful substitute for PostgreSQL, MySQL, or SQL Server in tests when production runs those servers. Type affinity, locking, SQL dialect, JSON, collation, and transaction behavior all differ.

Use test containers or real database instances matching the target engine and version for critical integration tests. In-memory SQLite is great for fast unit feedback, yet it does not prove cross-DBMS SQL portability.

### 23.4. Concurrency testing

Run tests with two concurrent transactions:

- Simultaneous INSERTs of the same unique key.
- Simultaneous balance updates.
- Read-modify-write under optimistic vs. pessimistic locking.
- Concurrent UPSERTs on the same key.
- Deadlocks and retries.
- Pagination while rows are actively inserted.

SQL that passes sequentially can fail under concurrent writers.

## 24. Quick Selection Guide by Requirement

| Requirement | Key priority |
|---|---|
| Transactional multi-user server apps | PostgreSQL / MySQL InnoDB / SQL Server / Oracle depending on workload |
| In-app embedded database | SQLite |
| Portable SQL across multiple DBMSs | Keep core SQL simple, put differences in dialect adapters |
| Complex JSON querying and indexing | Evaluate specific operators, index types, and versions |
| Full-text search | Engine-specific full-text or trigram indexes |
| Spatial data | PostGIS, MySQL Spatial, SQL Server geography, Oracle Spatial, SpatiaLite |
| Logic-heavy stored procedures | PL/pgSQL, T-SQL, PL/SQL, or MySQL routines; move logic to app for SQLite |
| Analytical workloads | Evaluate columnstore, bitmap, BRIN, and partitioning per DBMS |
| Offline / local-first apps | SQLite is often a strong fit, with application-level sync |
| Long-term migrations | Type mapping, transactions, identity, collation, and feature matrix |

No single DBMS is “best” for every application. Choose based on workload, operations team expertise, ecosystem, licensing, HA/backup requirements, data guarantees, and cost.

## 25. Common Mistakes When Porting SQL

1. **Replacing LIMIT with TOP while forgetting ORDER BY.** Results become non-deterministic.
2. **Changing AUTO_INCREMENT to IDENTITY without syncing sequences.** Key collisions can occur after import.
3. **Converting BOOLEAN to INT without adding CHECK.** Columns may accumulate values outside 0/1.
4. **Switching JSONB to TEXT while dropping indexes/operators.** Queries slow down or change semantics.
5. **Treating DATETIME and TIMESTAMPTZ as equivalent.** Timestamps shift across timezones.
6. **Assuming DDL rolls back everywhere.** MySQL and Oracle commonly issue implicit commits.
7. **Using REPLACE as an UPSERT.** Delete/insert side effects replace in-place updates.
8. **Using MERGE without checking concurrency.** Race conditions, duplicates, or surprising semantics can arise.
9. **Using LAST_INSERT_ID on another connection.** Generated keys belong to the current session/connection.
10. **Copying PL/SQL functions into T-SQL.** Procedural syntax, exceptions, and transactions differ.
11. **Testing solely on SQLite and assuming production server SQL works.** SQLite has different type affinity and locking.
12. **Assuming empty strings match between Oracle and PostgreSQL.** Oracle SQL treats empty strings as NULL.
13. **Quoting column names inconsistently.** Identifiers can turn case-sensitive or difficult to port.
14. **Concatenating strings with || on default MySQL.** It evaluates as logical OR.
15. **Ignoring collations.** `LIKE`, equality, and sorting results can change.
16. **Assuming every index is a B-tree.** Engines implement GIN, GiST, bitmap, columnstore, R-tree, and distinct strategies.
17. **Testing syntax without verifying output semantics.** Identical syntax can yield different semantics.
18. **Using an ORM and assuming DBMS differences vanish.** ORMs still carry dialects, generated SQL quirks, and portability limits.
19. **Skipping concurrency tests.** UPSERTs and transactions diverge under multiple writers.
20. **Escaping strings instead of parameterizing against SQL injection.** String concatenation remains risky.

## 26. Exercises with Solutions

### Exercise 1. Which DBMS uses AUTO_INCREMENT?

**Answer:** MySQL. SQL Server typically uses `IDENTITY`, PostgreSQL and Oracle provide `IDENTITY`/sequences, and SQLite typically uses `INTEGER PRIMARY KEY`/`ROWID`.

### Exercise 2. Does SQLite have a dedicated BOOLEAN type?

**Answer:** No dedicated Boolean storage class exists. Values are commonly stored as 0/1 with a `CHECK` constraint when strict enforcement is needed.

### Exercise 3. Does Oracle 19c have a PostgreSQL-style SQL BOOLEAN column?

**Answer:** No. Oracle 19c has `BOOLEAN` in PL/SQL, not as a standard SQL table column type; `NUMBER(1)` or `CHAR(1)` is typically used. Native SQL `BOOLEAN` arrived in newer generations such as 23c/23ai.

### Exercise 4. Is string concatenation with || portable to default MySQL?

**Answer:** No. MySQL defaults to treating `||` as logical OR unless SQL mode is altered. Use `CONCAT`.

### Exercise 5. Fetch 20 rows starting at offset 40 in PostgreSQL?

```sql
SELECT *
FROM products
ORDER BY product_id
LIMIT 20 OFFSET 40;
```

**Answer:** Use `LIMIT`/`OFFSET`.

### Exercise 6. How does SQL Server paginate?

**Answer:** `ORDER BY ... OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`, or `TOP` for the initial N rows.

### Exercise 7. PostgreSQL UPSERT?

```sql
INSERT INTO products(sku, product_name)
VALUES ('A-001', 'Phone')
ON CONFLICT(sku)
DO UPDATE SET product_name = EXCLUDED.product_name;
```

**Answer:** `ON CONFLICT` with `EXCLUDED` representing the proposed row.

### Exercise 8. MySQL UPSERT?

**Answer:** `INSERT ... ON DUPLICATE KEY UPDATE`. Note row aliases from MySQL 8.0.19+ and `VALUES(column)` deprecation from 8.0.20.

### Exercise 9. Since which version has SQLite supported ON CONFLICT DO UPDATE?

**Answer:** SQLite 3.24.0 and newer.

### Exercise 10. How does SQL Server return newly inserted rows?

**Answer:** `OUTPUT inserted.column`.

### Exercise 11. How does Oracle return newly inserted values in PL/SQL?

**Answer:** `RETURNING column INTO variable`.

### Exercise 12. Since which version has SQLite supported RETURNING?

**Answer:** SQLite 3.35.0 and newer.

### Exercise 13. Does MySQL support general RETURNING like PostgreSQL?

**Answer:** Not in MySQL 8.x. Use generated keys/`LAST_INSERT_ID` or a keyed SELECT as appropriate.

### Exercise 14. Can PostgreSQL DDL roll back?

**Answer:** Many PostgreSQL DDL statements can run inside transactions and roll back, though per-command exceptions exist. Verify each specific command.

### Exercise 15. Does Oracle DDL typically perform an implicit commit?

**Answer:** Yes. Never assume `ROLLBACK` after DDL undoes preceding changes.

### Exercise 16. Does MySQL InnoDB support transactions?

**Answer:** Yes. Never generalize that to mean every MySQL storage engine shares identical transactional behavior.

### Exercise 17. Does SQLite have native stored procedures?

**Answer:** No. Put multi-step logic in the application layer or use triggers, views, and user-defined functions within their limits.

### Exercise 18. Can PostgreSQL JSONB binary bytes be copied directly to SQLite JSONB?

**Answer:** No. They are distinct internal formats. Exchange canonical JSON text or use application protocols.

### Exercise 19. Does Oracle handle empty strings the same as PostgreSQL?

**Answer:** No. Oracle SQL treats empty strings as NULL; PostgreSQL stores an empty string as a valid non-null string value.

### Exercise 20. Does SQLite enforce VARCHAR(20) lengths like SQL Server?

**Answer:** Not under standard table rules. SQLite uses type affinity; add `CHECK` constraints or `STRICT`/application validation if strict length or type enforcement is required.

### Exercise 21. Are SQL Server BIT and PostgreSQL BOOLEAN completely identical?

**Answer:** No. Check driver mapping, NULL handling, literals, and constraints. SQL Server `BIT` represents 0, 1, or NULL.

### Exercise 22. Does MySQL DATETIME convert across timezones automatically like TIMESTAMP?

**Answer:** No. `DATETIME` carries no timezone; `TIMESTAMP` converts according to session timezone.

### Exercise 23. Does PostgreSQL TIMESTAMPTZ preserve the original timezone name?

**Answer:** No. It stores an absolute instant and displays it using the session timezone; store the original timezone separately if needed.

### Exercise 24. Which types does SQLite use to store dates and times?

**Answer:** It has no dedicated date/time storage class; `TEXT`, `REAL`, or `INTEGER` are used by convention.

### Exercise 25. How are identifiers quoted in MySQL?

**Answer:** Backticks are standard. Double quotes depend on the `ANSI_QUOTES` SQL mode.

### Exercise 26. How are unquoted identifiers folded in PostgreSQL?

**Answer:** To lowercase. Oracle folds unquoted identifiers to uppercase.

### Exercise 27. Do both PostgreSQL and SQLite support partial indexes?

**Answer:** Yes. SQL Server offers filtered indexes with its own syntax. MySQL and Oracle do not offer identical general partial-index syntax.

### Exercise 28. Why can large OFFSET values be slow?

**Answer:** The DBMS may need to read and discard many preceding rows. Keyset pagination often suits deep pages better.

### Exercise 29. Can SQLite replace PostgreSQL in all integration tests?

**Answer:** No. Type affinity, locking, SQL dialect, JSON, collation, and transactions differ. Test against your production engine.

### Exercise 30. Three core principles when building multi-DBMS applications?

**Answer:**
1. Keep core SQL portable wherever feasible.
2. Encapsulate dialect-specific SQL in repository/dialect adapters.
3. Run contract and integration tests against every supported DBMS and version.

## 27. Checklist Before Declaring SQL Portable

- [ ] Document target DBMSs and baseline versions.
- [ ] Verify data type mappings and precision.
- [ ] Verify Boolean, NULL, and empty-string behavior.
- [ ] Verify timezone and date arithmetic semantics.
- [ ] Verify identity/sequence and generated key retrieval.
- [ ] Verify UPSERT, conflict targets, and concurrency.
- [ ] Verify RETURNING/OUTPUT and driver support.
- [ ] Verify LIMIT/OFFSET/FETCH and deterministic ORDER BY.
- [ ] Verify DDL transaction and implicit commit behavior.
- [ ] Verify stored procedures, functions, and triggers.
- [ ] Verify JSON storage formats and indexes.
- [ ] Verify identifier quoting, casing, and collations.
- [ ] Inspect indexes and execution plans.
- [ ] Verify foreign key enforcement and storage engines.
- [ ] Verify error codes and retry logic.
- [ ] Run integration tests against exact target engines/versions.
- [ ] Test concurrency, rollbacks, and failure paths.
- [ ] Reconcile data after migration.

## 28. Conclusion

All five DBMSs implement SQL, yet they are not five drop-in interchangeable syntaxes. Crucial differences live in **data types, identity generation, NULLs, strings, date/time, JSON, UPSERT, returning written rows, transactions/DDL, procedural languages, indexing, and concurrency**.

A durable approach is:

1. Use portable SQL for foundational relational logic wherever practical.
2. Explicitly document target versions and required semantics.
3. Isolate engine-specific syntax in dialect adapters, repositories, or per-DBMS migrations.
4. Never substitute SQLite tests for server-DBMS integration tests.
5. Verify data integrity, transactions, and concurrency after porting rather than checking syntax parsing alone.

A clear comparison matrix tells your team **what can be shared, what must be specialized, and where dedicated testing is essential**. That forms the foundation for developing multi-DBMS applications without compromising data correctness.

## References

- [PostgreSQL Documentation](https://www.postgresql.org/docs/current/): SQL syntax, data types, transactions, indexes, JSON, and procedural languages.
- [MySQL 8.4 Reference Manual](https://dev.mysql.com/doc/refman/8.4/en/): data types, InnoDB, SQL statements, transactions, and JSON.
- [Microsoft SQL Server Documentation](https://learn.microsoft.com/en-us/sql/sql-server/): T-SQL, data types, transactions, indexing, and JSON.
- [Oracle Database 19c SQL Language Reference](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/): SQL syntax, data types, DML, MERGE, and transaction-related statements.
- [Oracle Database 23ai Documentation](https://docs.oracle.com/en/database/oracle/oracle-database/23/): next-generation SQL capabilities such as native Boolean and JSON.
- [SQLite Documentation](https://www.sqlite.org/docs.html): SQL syntax, datatypes, transactions, UPSERT, RETURNING, and JSON.
- [SQLite Datatypes](https://www.sqlite.org/datatype3.html): storage classes, affinity, and STRICT tables.
- [SQLite UPSERT](https://www.sqlite.org/lang_upsert.html): ON CONFLICT syntax and semantics.
- [SQLite RETURNING](https://www.sqlite.org/lang_returning.html): RETURNING clause and limitations.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries and safe dynamic SQL.
