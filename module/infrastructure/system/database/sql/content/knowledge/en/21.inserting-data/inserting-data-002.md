# Multi-Row INSERT and Syntax Limits Across DBMSs

When adding data to an SQL table, the first example usually inserts only **a single row**:

```sql
INSERT INTO products (sku, product_name, price)
VALUES ('SKU-001', 'Mouse', 350.00);
```

In real applications, however, a user might submit dozens of products from a single form, a system might receive thousands of events from a queue, or a program might need to move an entire dataset from a staging table to a target table. Sending a separate `INSERT` statement for every row is not always the best choice. SQL allows you to **insert multiple rows in a single operation** using `INSERT ... VALUES (...), (...)`, `INSERT ... SELECT`, or each DBMS's bulk-load mechanisms.

However, syntax and limits **are not identical across DBMSs**. PostgreSQL, MySQL, SQL Server, and SQLite all support multiple value tuples in `VALUES`; older Oracle versions typically require `INSERT ALL` or `INSERT ... SELECT`, whereas Oracle Database 23ai adds multi-row `VALUES` syntax. SQL Server enforces a **1,000-row value limit** for direct `INSERT ... VALUES`, yet does not apply that exact same limit when `VALUES` is used as a derived table in `FROM`. Beyond syntax limits, bind-parameter limits, statement size, network packet size, transaction logs, and data constraints also determine practical batch sizes.

This lesson explains how to write a multi-row insert statement correctly, when to apply it, dialect differences, error handling, transactions, and how to choose among multi-row insert, JDBC batching, `INSERT ... SELECT`, and bulk loading.

> The initial full examples use **PostgreSQL**. Snippets for SQL Server, MySQL/MariaDB, Oracle, and SQLite are labeled with their respective dialects; they will not necessarily run verbatim on PostgreSQL. Column names, ID types, and syntax for returning auto-generated keys also differ across DBMSs.

## 1. Three Multi-Row Insertion Models to Distinguish

| Model | Idea | When to Use |
|---|---|---|
| `INSERT ... VALUES (r1), (r2), ...` | Write multiple value tuples in **one SQL statement** | Moderate row count; data is already in the application |
| `INSERT ... SELECT ...` | Insert the result of a query into a target table | Transforming data from a source/staging table; filtering and normalizing in SQL |
| **Batch / bulk API** | Driver or tool loads many rows in batches | Large record counts from applications/files; reducing round-trips or high-volume imports |

A JDBC batch consisting of multiple `PreparedStatement.addBatch()` calls **is not guaranteed** to be sent by the driver as a single **multi-row** `INSERT ... VALUES` SQL statement. The driver may send multiple prepared statements, or optimize by rewriting several rows into a multi-row statement. Therefore, distinguish between:

- **Rows in a single SQL statement**.
- **SQL statements sent in a single driver batch/round-trip**.
- **Statements inside a single transaction**.

These three numbers can all differ. Full rollback capability depends on **transaction boundaries**, not merely on the application calling `executeBatch()` once.

## 2. Sample Data for PostgreSQL Practice

We will use a products table with an auto-generated key, a unique business key `sku`, price/quantity constraints, and two columns with default values.

```sql
-- PostgreSQL: TEMP tables exist for the current connected session.
CREATE TEMP TABLE demo_products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    price NUMERIC(12,2) NOT NULL CHECK (price >= 0),
    stock_qty INTEGER NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Meaning of each column:

| Column | Type / Constraint | Rules on INSERT |
|---|---|---|
| `product_id` | `BIGINT IDENTITY`, PK | Let the DBMS generate it; normally **excluded** from the insert column list |
| `sku` | `TEXT NOT NULL UNIQUE` | Required and must not duplicate |
| `product_name` | `TEXT NOT NULL` | Required |
| `price` | `NUMERIC(12,2) CHECK(price >= 0)` | Required, non-negative |
| `stock_qty` | `INTEGER NOT NULL DEFAULT 0` | Can be omitted to use default 0 |
| `note` | `TEXT` nullable | Receives `NULL` if omitted and no other default exists |
| `created_at` | `TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP` | Can be omitted so the DBMS records the timestamp automatically |

During practice, you can insert three initial products:

```sql
INSERT INTO demo_products (sku, product_name, price, stock_qty)
VALUES
    ('SKU-101', 'Mouse',      350.00, 10),
    ('SKU-102', 'Keyboard',   900.00,  5),
    ('SKU-103', 'USB Cable',  120.00,  0);

SELECT
    product_id, sku, product_name, price, stock_qty, note
FROM demo_products
ORDER BY sku;
```

Logical result:

| sku | product_name | price | stock_qty | note |
|---|---|---:|---:|---|
| SKU-101 | Mouse | 350.00 | 10 | `NULL` |
| SKU-102 | Keyboard | 900.00 | 5 | `NULL` |
| SKU-103 | USB Cable | 120.00 | 0 | `NULL` |

The `product_id` values are assigned by the DBMS, so **do not hardcode ID numbers** in answers. The result typically shows three generated IDs, but ID order and spacing should not be used to correlate back to source rows if the application requires reliable proof.

## 3. Basic Syntax: One INSERT, Multiple Value Tuples

Common general form:

```sql
INSERT INTO table_name (column_1, column_2, column_3)
VALUES
    (value_1a, value_2a, value_3a),
    (value_1b, value_2b, value_3b),
    (value_1c, value_2c, value_3c);
```

Parts to understand:

1. The `(column_1, column_2, column_3)` list specifies the **target columns**.
2. Each parenthesized tuple `(value_1a, value_2a, value_3a)` is **one row to be inserted**.
3. Commas between parenthesized tuples separate **rows**, not just columns.
4. The trailing semicolon terminates **one INSERT statement**.
5. Every value tuple must contain the **exact number of expressions** matching the column list.
6. Values are assigned **by position** in the column list, not by name or inferred type.

### 3.1. Three Rows in One Statement vs. Three INSERT Statements

**One statement, three rows:**

```sql
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-201', 'Notebook',  70.00),
    ('SKU-202', 'Pen',       15.00),
    ('SKU-203', 'Folder',    25.00);
```

**Three statements, one row each:**

```sql
INSERT INTO demo_products (sku, product_name, price)
VALUES ('SKU-301', 'Paper', 40.00);

INSERT INTO demo_products (sku, product_name, price)
VALUES ('SKU-302', 'Clip', 10.00);

INSERT INTO demo_products (sku, product_name, price)
VALUES ('SKU-303', 'Marker', 55.00);
```

Both approaches put three records into the table, but they differ in **SQL statement count**, round-trip cost, where failures occur, and potentially transaction scope when autocommit is enabled.

In many cases, a single multi-row `VALUES` reduces statement round-trips and parsing overhead compared to individual single-row `INSERT`s. That **does not** mean cramming a million rows into one SQL string is always optimal.

### 3.2. Right and Wrong Value Counts

```sql
-- RIGHT: each row has three values for three columns.
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-A', 'Item A', 100),
    ('SKU-B', 'Item B', 200);
```

```sql
-- WRONG: the second row is missing price.
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-A', 'Item A', 100),
    ('SKU-B', 'Item B');
```

```sql
-- WRONG: this is one row with six expressions, not two rows.
INSERT INTO demo_products (sku, product_name, price)
VALUES ('SKU-A', 'Item A', 100, 'SKU-B', 'Item B', 200);
```

The DBMS does not infer a new row boundary just because three extra values appear. To add another row, you must provide **a separate parenthesized tuple**.

### 3.3. Column Order Can Change, But Positions Must Match

```sql
INSERT INTO demo_products (price, product_name, sku)
VALUES
    (180.00, 'Cable 2m', 'SKU-X1'),
    (220.00, 'Adapter',  'SKU-X2');
```

This statement is valid because the values in each tuple are ordered as **`price, product_name, sku`**, regardless of the table's physical column order.

Semantically wrong order might not even throw an error:

```sql
-- If both columns are TEXT, wrong positions may still execute.
INSERT INTO demo_products (sku, product_name, price)
VALUES ('Mouse', 'SKU-X3', 350);
```

The row will store `sku = 'Mouse'` and `product_name = 'SKU-X3'`, contrary to intent. Always **list columns explicitly**, keep the column list in a consistent order, and use named parameters or application objects to map values to the right columns.

## 4. DEFAULT, NULL, and Omitted Columns

Inserting multiple rows does not alter the fundamental rules of `DEFAULT` and `NULL`.

### 4.1. Omitting Columns from the INSERT List

```sql
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-D1', 'Sample D1',  99.00),
    ('SKU-D2', 'Sample D2', 149.00);
```

In both rows:

- `stock_qty` receives the default **0**.
- `created_at` receives the DBMS default expression.
- `note` receives SQL `NULL` since it is nullable with no default defined.
- `product_id` is generated via identity.

**`NOT NULL` columns without an appropriate default**, such as `sku`, `product_name`, and `price`, cannot be arbitrarily omitted.

### 4.2. Using DEFAULT for a Specific Cell

In PostgreSQL, you can insert multiple rows where specific cells request the default value:

```sql
INSERT INTO demo_products
    (sku, product_name, price, stock_qty, note)
VALUES
    ('SKU-D3', 'Sample D3', 199.00, DEFAULT, 'Initial import'),
    ('SKU-D4', 'Sample D4', 249.00,       8, NULL),
    ('SKU-D5', 'Sample D5', 299.00,       0, 'Stock verified');
```

The three values for `stock_qty` mean:

- `DEFAULT`: the DBMS uses the default value (0 in the sample table).
- `8`: stores the number 8.
- `0`: explicitly writes 0; equal in value to the default here, but not the default-application syntax.

For `note`, `NULL` is an **explicit** missing value. If a column has a non-`NULL` default, passing `NULL` does not request the default; it may violate `NOT NULL`.

### 4.3. DEFAULT VALUES Normally Creates One Row

PostgreSQL has the syntax:

```sql
CREATE TEMP TABLE demo_import_marks (
    mark_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO demo_import_marks DEFAULT VALUES;
```

This creates **one row using all default values**. Do not infer from `DEFAULT VALUES` that it is a portable syntax to generate **multiple** default rows in every DBMS.

In PostgreSQL, you can write multiple `VALUES` tuples where the listed column takes `DEFAULT`:

```sql
-- Two rows; mark_id is still generated automatically.
INSERT INTO demo_import_marks (created_at)
VALUES (DEFAULT), (DEFAULT);
```

However, if you want multiple rows in Oracle, SQL Server, MySQL, or SQLite, check each system's syntax rather than copying this pattern blindly. In SQL Server, `DEFAULT` has specific restrictions when used directly with `IDENTITY` columns.

### 4.4. Do Not Rely on the Same Timestamp to Determine Insert Order

If two rows receive `created_at DEFAULT CURRENT_TIMESTAMP`, they **can have the exact same timestamp value**. In PostgreSQL, `CURRENT_TIMESTAMP` returns the start time of the current transaction, so even multiple `INSERT` statements within the same transaction can carry identical timestamps.

Do not rely on that column as a unique ordering key for rows in a batch. If import order matters, store `source_line_no` or a meaningful sequence key.

## 5. IDENTITY/AUTO_INCREMENT Columns and Multiple Rows

Many tables use DBMS-generated IDs. Declarations vary across systems:

| DBMS | Common ID Mechanism | Rule When Inserting Multiple Rows |
|---|---|---|
| PostgreSQL | `GENERATED ... AS IDENTITY`, legacy `SERIAL` | Usually omit the ID column from the list |
| MySQL/MariaDB | `AUTO_INCREMENT` | Usually omit the ID column or use the appropriate generation mechanism |
| SQL Server | `IDENTITY(seed, increment)` | Usually omit the identity column; explicit ID insertion requires a dedicated setting |
| Oracle Database | Identity columns or sequences | Omit identity column if generated by default; sequences follow system rules |
| SQLite | `INTEGER PRIMARY KEY`, optionally `AUTOINCREMENT` | Omit key column so the engine assigns an appropriate rowid/ID |

When inserting multiple rows, **never predict** that IDs will be `100,101,102` contiguously with no gaps and always matching the written `VALUES` order one-to-one. Sequences/identities can have gaps due to rollbacks, conflicts, caching, triggers, concurrent transactions, or DBMS allocation policies.

If you need to map generated IDs back to source rows, keep the business key `sku` or a temporary correlation key in the record and **retrieve results from the DBMS properly**. Never compute the second ID as “first ID + 1” just because the batch had two rows.

## 6. INSERT ... SELECT: Inserting All Rows from a Query

Not all new data originates as literals in application code. When data is already in a staging table or needs filtering/transformation in SQL, `INSERT ... SELECT` is usually more natural.

General syntax:

```sql
INSERT INTO target_table (target_col_1, target_col_2, ...)
SELECT source_expression_1, source_expression_2, ...
FROM source_table
WHERE condition;
```

The **column count and data types** of the `SELECT` output must match the target column list, following the same positional rules as `VALUES`. `SELECT` may return 0, 1, or thousands of rows.

### 6.1. Setting Up a Staging Table

```sql
CREATE TEMP TABLE demo_product_stage (
    source_line_no INTEGER PRIMARY KEY,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    price NUMERIC(12,2) NOT NULL,
    stock_qty INTEGER NOT NULL,
    eligible BOOLEAN NOT NULL
);

INSERT INTO demo_product_stage
    (source_line_no, sku, product_name, price, stock_qty, eligible)
VALUES
    (201, 'SKU-104', 'USB Hub',       500.00, 8, TRUE),
    (202, 'SKU-105', 'Monitor',      4200.00, 2, TRUE),
    (203, 'SKU-106', 'Debug Product',  10.00, 1, FALSE),
    (204, 'SKU-101', 'Old Mouse',     350.00, 7, TRUE);
```

Here:

- Lines 201 and 202 are valid new products.
- Line 203 is marked `eligible = FALSE` and should not be imported.
- Line 204 duplicates an `sku` already present in the target table.

### 6.2. Inserting Eligible Rows That Do Not Yet Exist

```sql
INSERT INTO demo_products (sku, product_name, price, stock_qty)
SELECT
    s.sku,
    s.product_name,
    s.price,
    s.stock_qty
FROM demo_product_stage AS s
WHERE s.eligible = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM demo_products AS p
      WHERE p.sku = s.sku
  );
```

On the sample dataset with no concurrent writes, lines 201 and 202 are inserted; 203 is excluded for being ineligible; 204 is excluded because `sku` already exists.

**However, `NOT EXISTS` alone does not replace `UNIQUE` under concurrent writes.** Two transactions could simultaneously conclude an SKU does not exist yet and both attempt to insert it. A `UNIQUE(sku)` constraint on the target table remains essential and can be paired with the DBMS's conflict-handling strategy.

### 6.3. INSERT ... SELECT Can Return 0 Rows

If the source `SELECT` returns no rows, a plain `INSERT ... SELECT` inserts nothing. This differs from `INSERT INTO ... DEFAULT VALUES`, which can generate a single default row.

```sql
-- PostgreSQL: inserts zero rows.
INSERT INTO demo_products (sku, product_name, price)
SELECT sku, product_name, price
FROM demo_product_stage
WHERE source_line_no = -1;
```

This is useful when source data is not ready; applications should still check the **actual number of rows inserted** rather than assuming every successful `INSERT` added at least one record.

### 6.4. ORDER BY in INSERT ... SELECT Does Not Guarantee Generated IDs

```sql
INSERT INTO demo_products (sku, product_name, price, stock_qty)
SELECT sku, product_name, price, stock_qty
FROM demo_product_stage
WHERE eligible
ORDER BY source_line_no;
```

`ORDER BY` can determine the input order of `SELECT` rows per DBMS rules, yet **you should not build a contract assuming generated identity/sequence numbers will permanently map to that ordering** across all dialects, versions, triggers, or concurrent scenarios.

For reconciliation, keep `source_line_no` in staging and use `sku`/a correlation key, or a return mechanism that guarantees deterministic association by design.

## 7. Inserting CTE Results: Transforming Data Directly in SQL

`WITH` can organize staging data and normalization rules prior to insertion:

```sql
-- PostgreSQL
WITH normalized AS (
    SELECT
        TRIM(sku) AS sku,
        TRIM(product_name) AS product_name,
        price,
        stock_qty
    FROM demo_product_stage
    WHERE eligible = TRUE
)
INSERT INTO demo_products (sku, product_name, price, stock_qty)
SELECT
    sku, product_name, price, stock_qty
FROM normalized
ON CONFLICT (sku) DO NOTHING;
```

This is still **one INSERT statement**, even though the source dataset is defined by a CTE. `ON CONFLICT (sku) DO NOTHING` is PostgreSQL's unique-conflict syntax, explained further below.

Do not assume from `WITH` that the data is necessarily materialized into a separate physical table before insertion. The optimizer may inline it or buffer intermediates according to engine mechanics; `WITH` primarily improves query readability.

## 8. Is Multi-Row Insertion Atomic?

**Atomicity** means an operation can be treated as a single consistent unit of success or failure according to the transaction contract of the DBMS and storage engine.

In PostgreSQL, a regular `INSERT` statement is atomic at the statement level: if one row in `VALUES` violates a constraint and causes the statement to fail, **other rows from that same `INSERT` statement are not partially committed**.

Example assuming `SKU-101` already exists:

```sql
-- PostgreSQL: the entire statement fails due to one row violating UNIQUE.
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-NEW-1', 'New item', 50.00),
    ('SKU-101',   'Duplicate mouse', 350.00);
```

This statement has no conflict handler, so `UNIQUE(sku)` throws an error. `SKU-NEW-1` **is not kept as a separate successful row** from the failed statement.

However, do not conclude from this that:

- A **JDBC batch** containing multiple `INSERT` statements is automatically atomic as a whole.
- Multiple `INSERT` statements executed with **autocommit enabled** will roll back together.
- MySQL with every storage engine, SQL mode, and `INSERT IGNORE` behaves identically to PostgreSQL.
- `IDENTITY`/sequences will not increment or leave gaps when a statement rolls back.

### 8.1. Multiple INSERT Statements in One Transaction

```sql
-- PostgreSQL
BEGIN;

INSERT INTO demo_products (sku, product_name, price)
VALUES ('SKU-T1', 'First batch item', 100.00);

INSERT INTO demo_products (sku, product_name, price)
VALUES ('SKU-T2', 'Second batch item', 200.00);

-- To keep both:
COMMIT;

-- To discard all changes before committing, use ROLLBACK
-- INSTEAD OF COMMIT—do not run both commands sequentially.
```

If an error occurs inside a PostgreSQL transaction, the transaction enters an aborted state until you issue `ROLLBACK` or roll back to an appropriate savepoint. Do not assume subsequent statements will run normally without handling the transaction error first.

### 8.2. Batching and Rollback

If you need to import 10,000 rows across 20 batches of 500 rows each:

- **One transaction wrapping all 20 batches:** an unhandled error can roll back the entire import.
- **One transaction per batch:** previously committed batches remain stored if a later batch fails.
- **Autocommit per statement:** statements that succeeded before the error may already be persisted.

Choose boundaries based on requirements: does importing a file require **all-or-nothing**, or does the pipeline allow **incremental progress with checkpoints and retries**? Account for long-transaction overhead, locks, logs, and downstream impact.

### 8.3. Triggers, FKs, and CHECK Constraints Still Run

Multi-row inserts do not bypass:

- `PRIMARY KEY` and `UNIQUE`.
- `NOT NULL`.
- `CHECK`.
- `FOREIGN KEY`.
- Database triggers and business rules.
- Field type and length limits.

For example, if one row has `stock_qty = -1`, the `CHECK(stock_qty >= 0)` constraint on the sample table causes the insert statement to fail in PostgreSQL (unless explicitly overridden by custom adjustment logic).

Using bulk APIs or batching must not be mistaken for bypassing data integrity. Some bulk tools expose options for constraint/trigger checking; configure them deliberately rather than sacrificing correctness for speed.

## 9. Key Conflicts During Multi-Row Insertion

A re-imported batch may contain SKUs that already exist. Duplicate handling is a **business policy**, not a built-in property of `VALUES` syntax.

Possible policies include:

1. **Fail the entire batch:** reject the file/batch if any key duplicates.
2. **Skip duplicate rows:** insert new rows, keep existing ones untouched.
3. **Update existing rows:** perform an *upsert* by key.
4. **Route invalid rows to a reconciliation table:** do not silently overwrite values.

### 9.1. PostgreSQL: ON CONFLICT DO NOTHING

```sql
INSERT INTO demo_products (sku, product_name, price, stock_qty)
VALUES
    ('SKU-101', 'Mouse imported again', 350.00, 10),
    ('SKU-901', 'New Charger',         480.00,  4)
ON CONFLICT (sku) DO NOTHING;
```

If `SKU-101` already exists and `SKU-901` does not, PostgreSQL skips the conflicting row and inserts the new one. **The actual number of inserted rows may be less than the number of rows in `VALUES`**.

`DO NOTHING` does not swallow every error: a row with an invalid data type or violating `CHECK`/`NOT NULL` will not be skipped just because you specified conflict handling on `sku`.

### 9.2. PostgreSQL: ON CONFLICT DO UPDATE

```sql
INSERT INTO demo_products (sku, product_name, price, stock_qty)
VALUES
    ('SKU-101', 'Mouse updated', 370.00, 12),
    ('SKU-902', 'Webcam',        890.00,  3)
ON CONFLICT (sku) DO UPDATE
SET product_name = EXCLUDED.product_name,
    price = EXCLUDED.price,
    stock_qty = EXCLUDED.stock_qty;
```

`EXCLUDED` in PostgreSQL refers to the row values **proposed for insertion**. If the key already exists, the DBMS updates the specified columns. If it does not exist, the row is inserted normally.

**Critical trap when the source batch contains internal duplicate keys:** if a single `INSERT ... ON CONFLICT DO UPDATE` proposes two rows with the same `sku` attempting to update **the same target row twice**, PostgreSQL raises a cardinality error rather than arbitrarily picking the “last” value. You must **deduplicate the source by an explicit rule before upserting**, such as keeping the row with the highest `source_line_no`.

Source deduplication example:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY sku
            ORDER BY source_line_no DESC
        ) AS rn
    FROM demo_product_stage AS s
    WHERE eligible = TRUE
)
INSERT INTO demo_products (sku, product_name, price, stock_qty)
SELECT sku, product_name, price, stock_qty
FROM ranked
WHERE rn = 1
ON CONFLICT (sku) DO UPDATE
SET product_name = EXCLUDED.product_name,
    price = EXCLUDED.price,
    stock_qty = EXCLUDED.stock_qty;
```

**The rule “highest `source_line_no` wins” is only one example.** Production pipelines may require source version numbers, controlled timestamps, or system precedence rules. Never assume file order is authoritative for all duplicate records.

### 9.3. Other Conflict-Handling Approaches by DBMS

| DBMS | Common Mechanism | Caution |
|---|---|---|
| PostgreSQL | `ON CONFLICT (...) DO NOTHING/DO UPDATE` | Conflict target requires a matching unique constraint/index |
| SQLite | `ON CONFLICT DO ...` in supported versions, or `INSERT OR IGNORE` | Conflict clauses can apply to multiple constraint types; do not assume all errors are ignored |
| MySQL/MariaDB | `INSERT IGNORE`, `ON DUPLICATE KEY UPDATE` | `IGNORE` can convert data errors into warnings/adjustments; not strictly duplicate-skipping |
| SQL Server | `UNIQUE` handling; locked check/insert patterns, or carefully designed merge/upsert | Do not assume `MERGE` is concurrency-safe by default |
| Oracle | `MERGE` or duplicate-key exception catching / data sync logic | Syntax, locking, and semantics depend on version |

Do not equate `INSERT IGNORE` with `ON CONFLICT DO NOTHING`, or `REPLACE` with `DO UPDATE`. For example, MySQL's `REPLACE` can **delete the old row and insert a new one**, affecting foreign keys, triggers, and IDs; it is not a normal in-place update.

## 10. RETURNING, OUTPUT, and Generated IDs for Multi-Row Inserts

Applications often want to retrieve newly inserted rows without issuing a separate query.

### 10.1. PostgreSQL: RETURNING

```sql
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-R1', 'Router', 1500.00),
    ('SKU-R2', 'Switch', 2100.00)
RETURNING product_id, sku, created_at;
```

`RETURNING` returns data for the affected rows under PostgreSQL semantics. In this example, it returns the DBMS-generated IDs and corresponding SKUs.

**Do not rely on the row order of `RETURNING` to infer which ID matches the first or second position in `VALUES`.** To map back to application objects, match by `sku`/correlation key or an explicit API contract. With `ON CONFLICT DO NOTHING`, the number of `RETURNING` rows may be fewer than the rows proposed for insertion.

### 10.2. SQL Server: OUTPUT INSERTED

T-SQL uses `OUTPUT INSERTED.column`:

```sql
-- SQL Server: assumes dbo.products has IDENTITY.
INSERT INTO dbo.products (sku, product_name, price)
OUTPUT INSERTED.product_id, INSERTED.sku
VALUES
    ('SKU-R1', N'Router', 1500.00),
    ('SKU-R2', N'Switch', 2100.00);
```

`OUTPUT` has specific rules and limitations when tables have triggers or certain data types. Do not treat it as identical to PostgreSQL's `RETURNING`. More importantly, **do not assume `OUTPUT` row order matches input row order** when reconciling records.

### 10.3. MySQL/MariaDB and SQLite

MySQL provides `LAST_INSERT_ID()` and driver APIs for auto-increment IDs. However, it **does not guarantee a complete per-row ID list for every multi-row insert**. How drivers return generated keys during batching depends on version, driver settings, and `INSERT` form.

Modern SQLite (since 3.35.0) supports `RETURNING`:

```sql
-- SQLite 3.35.0+, assuming products has matching columns.
INSERT INTO products (sku, product_name, price)
VALUES ('SKU-R1', 'Router', 1500),
       ('SKU-R2', 'Switch', 2100)
RETURNING product_id, sku;
```

MariaDB also supports `INSERT ... RETURNING` in applicable versions. Do not assume **MySQL** supports the exact same `RETURNING` syntax as PostgreSQL or MariaDB. Choose the statement/API for your exact DBMS and **verify the returned row count**.

## 11. PostgreSQL: Multi-Row Syntax and Practical Limits

On PostgreSQL, the common form is:

```sql
INSERT INTO products (sku, product_name, price)
VALUES
    ('SKU-1', 'Mouse', 350),
    ('SKU-2', 'Keyboard', 900),
    ('SKU-3', 'Cable', 120);
```

PostgreSQL supports multiple `VALUES` tuples, `INSERT ... SELECT`, `DEFAULT` inside a tuple, `RETURNING`, and `ON CONFLICT`. Still, **never assume you can put an unlimited number of rows in a single statement**.

Limits to consider:

- **Bind parameter count** supported by the protocol and driver for a single prepared statement.
- **SQL text and payload size** sent to the server.
- Parsing, planning, and memory allocation cost when building huge `VALUES` statements.
- Data/transaction log (WAL) volume, locks, index updates, and triggers.
- Transaction duration and the rollback cost of huge chunks.
- Efficiency gains from using `COPY` instead of thousands of `VALUES` tuples.

For large row counts from files, `COPY FROM STDIN` or streaming/bulk mechanisms in PostgreSQL client libraries are usually far better than concatenating millions of literals into one SQL string.

### 11.1. PostgreSQL COPY Is Not INSERT ... VALUES

`COPY` is a row/stream loading mechanism with its own syntax and permissions. Conceptual example:

```sql
-- PostgreSQL; illustrative sample using a server-side file path
-- requiring appropriate permissions/workflow, not a statement to run blindly.
COPY products (sku, product_name, price)
FROM '/path/on/database/server/products.csv'
WITH (FORMAT csv, HEADER true);
```

`COPY FROM 'file'` reads a file on the server host and carries specific path and privilege requirements. Applications generally prefer **`COPY FROM STDIN`** via the driver to stream data from the client, avoiding assumptions that the server can read local user paths. Validate formatting, escaping, encoding, and data constraints before importing.

## 12. MySQL and MariaDB: Multi-Row VALUES

MySQL/MariaDB supports the standard syntax:

```sql
-- MySQL / MariaDB
INSERT INTO products (sku, product_name, price)
VALUES
    ('SKU-1', 'Mouse', 350.00),
    ('SKU-2', 'Keyboard', 900.00),
    ('SKU-3', 'Cable', 120.00);
```

MySQL also has an `INSERT ... SET` form, typically used for **one row**:

```sql
-- MySQL: example of SET syntax for a single row.
INSERT INTO products
SET sku = 'SKU-4',
    product_name = 'Adapter',
    price = 250.00;
```

Do not replace multi-tuple `VALUES` with a list of `SET` assignments expecting each assignment group to create a row. MySQL has version-specific `VALUE`/`VALUES` and row constructor variations; stick to standard `VALUES (...), (...)` for readability and cross-DBMS portability.

### 12.1. Statement Size Limits and max_allowed_packet

MySQL is constrained by **`max_allowed_packet`**, which limits the maximum size of a received packet/message and certain intermediate strings. An `INSERT` with too many values or large text/BLOB payloads can exceed this limit, get rejected, or drop the connection depending on circumstances.

Do not interpret “no 1,000-row cap like SQL Server” as permission to send arbitrary multi-hundred-megabyte statements. Batch size is still bounded by network limits, the SQL parser, driver behavior, server memory, and transaction logs.

### 12.2. INSERT IGNORE Can Produce Unexpected Results

```sql
-- MySQL / MariaDB: example depending on business policy.
INSERT IGNORE INTO products (sku, product_name, price)
VALUES
    ('SKU-1', 'Existing item', 350),
    ('SKU-5', 'New item', 750);
```

For duplicate keys, `IGNORE` skips the row. However, MySQL can also **downgrade certain data errors into warnings and silently coerce values** depending on SQL mode and storage engine. If incoming data has invalid prices, dates, or quantities, do not treat `IGNORE` as “strictly safe duplicate skipping.”

Inspect the actual inserted row count, warnings, and any coerced fields. For critical systems, log rejected rows and their causes instead of assuming every tuple in `VALUES` was faithfully stored.

### 12.3. ON DUPLICATE KEY UPDATE

```sql
-- MySQL / MariaDB: illustrates a fixed update policy.
INSERT INTO products (sku, product_name, price)
VALUES
    ('SKU-1', 'Mouse updated', 370),
    ('SKU-5', 'Webcam', 850)
ON DUPLICATE KEY UPDATE
    product_name = 'Updated by import';
```

This is a **syntax illustration**, not a complete upsert strategy because every conflicting row receives the same fixed string. Real applications need update expressions referencing the proposed row values for their specific MySQL/MariaDB version.

Unlike PostgreSQL's `ON CONFLICT (sku)`, `ON DUPLICATE KEY UPDATE` triggers on conflicts across any unique index on the table. When a table has multiple unique constraints, verify which row gets updated and what that means for business logic. Never merge unrelated customer or organization records just because a secondary unique key collided.

### 12.4. MySQL/MariaDB Bulk Loading

For large files, use `LOAD DATA`/`LOAD DATA LOCAL INFILE` in properly permitted and securely configured environments rather than constructing gigantic SQL statements. File permissions, `LOCAL` policies, CSV escaping, character encoding, strict mode, and bad-row handling must be managed per deployment requirements.

## 13. SQL Server: The 1,000-Row Limit on INSERT ... VALUES

SQL Server (T-SQL) supports table value constructors:

```sql
-- SQL Server
INSERT INTO dbo.products (sku, product_name, price)
VALUES
    ('SKU-1', N'Mouse', 350.00),
    ('SKU-2', N'Keyboard', 900.00),
    ('SKU-3', N'Cable', 120.00);
```

**Critical limit:** when `VALUES` is used **directly** as part of `INSERT ... VALUES`, SQL Server permits **at most 1,000 rows** in a single constructor. Exceeding that threshold raises an error (commonly error 10738). This limit does **not** mean “a table can only insert 1,000 rows” nor “a transaction can only have 1,000 rows.”

### 13.1. More Than 1,000 Rows: Split into Multiple INSERTs

Conceptual example:

```sql
-- SQL Server: each direct statement must have <= 1000 VALUES tuples.
BEGIN TRANSACTION;

INSERT INTO dbo.products (sku, product_name, price)
VALUES ('SKU-A', N'Item A', 100),
       ('SKU-B', N'Item B', 200);
-- ... additional batches, each at most 1000 rows ...

INSERT INTO dbo.products (sku, product_name, price)
VALUES ('SKU-C', N'Item C', 300),
       ('SKU-D', N'Item D', 400);

COMMIT TRANSACTION;
```

In production, wrap this in `TRY/CATCH` with `ROLLBACK` on error rather than expecting the minimal script above to handle all failures automatically. Placing multiple statements inside one transaction defines the commit scope, while incurring the corresponding lock and transaction log overhead.

### 13.2. Table Value Constructor in a Derived Table Lacks the Same 1,000-Row Cap

SQL Server has an easy-to-miss nuance: `VALUES` used **in `FROM` as a derived table** is not subject to the **1,000-row limit imposed on direct `INSERT ... VALUES`**.

```sql
-- SQL Server: this is INSERT ... SELECT FROM (VALUES ...).
INSERT INTO dbo.products (sku, product_name, price)
SELECT src.sku, src.product_name, src.price
FROM (
    VALUES
        ('SKU-1', N'Mouse',    CAST(350.00 AS DECIMAL(12,2))),
        ('SKU-2', N'Keyboard', CAST(900.00 AS DECIMAL(12,2))),
        ('SKU-3', N'Cable',    CAST(120.00 AS DECIMAL(12,2)))
) AS src(sku, product_name, price);
```

This form can contain more than 1,000 rows inside the derived table as documented by Microsoft. **However**, it does not remove other limits such as parameter counts, batch size, query plan compilation resources, memory, transaction log space, or execution time. Do not use it to embed hundreds of thousands of literals in a single query when dedicated bulk loading tools fit better.

### 13.3. Warning About Type Inference in VALUES

When `VALUES` acts as a derived table, SQL Server must resolve a common data type for each column across all rows:

```sql
-- SQL Server: mixed data types may be coerced by
-- data type precedence, causing errors if a string is non-numeric.
SELECT src.value
FROM (VALUES (1), ('ABC')) AS src(value);
```

A conversion error occurs because integer type precedence takes priority during resolution. Cast explicitly if you want a mixed alphanumeric code column:

```sql
SELECT src.code
FROM (
    VALUES
        (CAST(1 AS VARCHAR(30))),
        (CAST('ABC' AS VARCHAR(30)))
) AS src(code);
```

This applies equally to `INSERT ... SELECT FROM (VALUES...)`: align the meaning and data type of every slot before inserting into the target table.

### 13.4. SQL Server Parameter Limits

SQL Server also imposes parameter limits at the T-SQL/driver layer; a well-known limit documented for SQL Server is **2,100 parameters** for stored procedures/functions, and parameterized query execution paths face corresponding ceilings.

For example, suppose an application builds a query with **4 parameters per row**:

```text
INSERT INTO products (sku, product_name, price, stock_qty)
VALUES (?, ?, ?, ?), (?, ?, ?, ?), ...
```

Building 700 rows requires `700 × 4 = 2800` placeholders, exceeding the common 2,100-parameter threshold **even though 700 < 1000**. Consequently, your practical limit may hit the **parameter ceiling before reaching the 1,000-row direct VALUES limit**. A batch may also include other fixed parameters, which must be subtracted from the budget.

Standard options for large volumes on SQL Server include **table-valued parameters (TVPs)**, `SqlBulkCopy`, `BULK INSERT`, `bcp`, or staging tables with `INSERT ... SELECT`. Choose based on application architecture and operational permissions.

## 14. Oracle Database: Differences by Version

Oracle is an important case when porting SQL across database engines.

### 14.1. Oracle 19c/21c: No Direct PostgreSQL-Style Multi-Row Comma VALUES

This form is familiar from PostgreSQL, MySQL, and SQL Server:

```sql
-- Not valid direct multi-row INSERT syntax
-- on Oracle 19c/21c:
INSERT INTO products (sku, product_name, price)
VALUES
    ('SKU-1', 'Mouse', 350),
    ('SKU-2', 'Keyboard', 900);
```

In older Oracle versions like 19c/21c, you typically use **`INSERT ALL`**, `INSERT ... SELECT`, or multiple individual insert statements for this task.

### 14.2. Oracle INSERT ALL

```sql
-- Oracle Database: example of multitable INSERT ALL syntax.
INSERT ALL
    INTO products (sku, product_name, price)
    VALUES ('SKU-1', 'Mouse', 350)
    INTO products (sku, product_name, price)
    VALUES ('SKU-2', 'Keyboard', 900)
    INTO products (sku, product_name, price)
    VALUES ('SKU-3', 'Cable', 120)
SELECT 1 FROM dual;
```

`INSERT ALL` is Oracle's **multi-table insert** mechanism. In this example, every `INTO` clause targets **the same table**, so one statement creates three rows. `SELECT 1 FROM dual` supplies one source row so each `INTO` branch executes.

This is not merely alternate syntax for `VALUES (r1), (r2)` in every respect: `INSERT ALL` has its own rules and capabilities for multiple target tables, `WHEN` conditions, sequences, and expression evaluation. In particular, do not assume a sequence call in each `INTO` branch always increments independently per branch when driven by a single source row. If the table uses identity or key generation, verify the exact version contract.

### 14.3. Oracle Database 23ai Supports Multi-Row VALUES

Oracle Database **23ai** added the familiar multi-value `INSERT` syntax:

```sql
-- Oracle Database 23ai:
INSERT INTO products (sku, product_name, price)
VALUES
    ('SKU-1', 'Mouse', 350),
    ('SKU-2', 'Keyboard', 900),
    ('SKU-3', 'Cable', 120);
```

Thus, the statement “Oracle does not support multi-row `INSERT ... VALUES`” is **only true for older releases**, not for all modern Oracle versions. When building multi-DBMS libraries, check the **server version** before choosing syntax.

### 14.4. Oracle INSERT ... SELECT

Oracle also supports inserting from a source query:

```sql
-- Oracle: assumes PRODUCT_STAGE contains compatible types.
INSERT INTO products (sku, product_name, price)
SELECT sku, product_name, price
FROM product_stage
WHERE eligible = 1;
```

This example assumes `eligible` is a numeric flag where 1 means eligible. On other systems, Boolean columns and literals differ. Never blindly copy `TRUE` or `1` across dialects.

For very large datasets, Oracle provides SQL*Loader, external tables, or direct-path inserts with specific options/plans. Review logging, undo/redo, triggers, constraints, and operational requirements before using them.

## 15. SQLite: Multi-Row VALUES and Bind Variable Limits

Modern SQLite supports:

```sql
-- SQLite: assumes products has matching columns.
INSERT INTO products (sku, product_name, price)
VALUES
    ('SKU-1', 'Mouse', 350),
    ('SKU-2', 'Keyboard', 900),
    ('SKU-3', 'Cable', 120);
```

A particularly important limit for SQLite applications is the **number of host parameters** (`?`, `?NNN`, or named parameters).

Per SQLite's published default limits:

- **Before SQLite 3.32.0:** default maximum of **999** host parameters in one SQL statement.
- **From SQLite 3.32.0 onward:** default maximum of **32,766** host parameters.
- This value can be configured at compile time or lowered via `sqlite3_limit(..., SQLITE_LIMIT_VARIABLE_NUMBER, ...)`.

### 15.1. Example Calculating the Limit by Column Count

If each row has 4 placeholders:

```text
INSERT INTO products (sku, product_name, price, stock_qty)
VALUES (?, ?, ?, ?), (?, ?, ?, ?), ...
```

With the older default limit of 999:

```text
floor(999 / 4) = 249 rows
```

With the modern default limit of 32,766:

```text
floor(32766 / 4) = 8191 rows
```

These numbers only calculate the **placeholder budget**; they are not recommendations to insert at the absolute ceiling. Practical limits also depend on SQL size, memory, statement/column limits, large payloads, and performance. If the SQL statement contains other placeholders, the maximum row count must be reduced accordingly.

### 15.2. Warning About ?NNN

SQLite allows numbered placeholders like `?1` and `?2`, which follow specific parameter-slot allocation rules. Do not write a parameter like `?1000000000` assuming it only uses **one** variable: the engine considers the **largest parameter index** when allocating bind slots and enforces the limit to avoid excessive allocation.

To keep things predictable when generating multi-row statements, use consecutive placeholders or suitable binding APIs rather than arbitrary parameter numbers.

### 15.3. Transactions and Bulk Inserts in SQLite

SQLite typically gains substantial throughput when grouping multiple prepared `INSERT` calls inside **one reasonable transaction**, rather than committing every row. For large files, reusing a single prepared statement inside a transaction can be less expensive than generating an enormous multi-`VALUES` literal query.

Also, **verify foreign-key enforcement** on each SQLite connection; never assume every runtime enables it by default when relying on FKs to guard imported data.

## 16. Quick DBMS Comparison Table

| DBMS | Direct `VALUES (r1),(r2)`? | Notable Limits / Mechanisms | Alternatives for Large Datasets |
|---|---|---|---|
| **PostgreSQL** | Yes | Bind count, query/plan size, WAL/resources | `COPY FROM STDIN`, `INSERT ... SELECT`, JDBC batch |
| **MySQL** | Yes | `max_allowed_packet`, engine/SQL mode, bind/resource limits | `LOAD DATA`, batching, `INSERT ... SELECT` |
| **MariaDB** | Yes | Similar concepts to MySQL, but features/versions differ | `LOAD DATA`, batching, `INSERT ... SELECT` |
| **SQL Server** | Yes | **Max 1,000 rows** in direct `INSERT ... VALUES`; also parameter limits | Derived `VALUES` in `FROM`, TVP, `SqlBulkCopy`, `BULK INSERT` |
| **Oracle 19c/21c** | No (not the familiar comma syntax) | `INSERT ALL`, `INSERT ... SELECT` | SQL*Loader, external tables, direct-path mechanisms |
| **Oracle 23ai** | Yes | Requires 23ai+ supporting multi-value insert | `INSERT ... SELECT`, Oracle bulk mechanisms |
| **SQLite** | Yes on modern versions | Default **999** binds before 3.32.0; **32,766** from 3.32.0+, configurable | Reused prepared statement + transaction |

This is not an “absolute maximum row count” chart for every engine. Some engines do not enforce a fixed direct-row cap like SQL Server; in those cases, **resource and parameter limits** are the real constraints.

Also distinguish derivative products: Azure Synapse Analytics does not support all table value constructor forms identically to SQL Server Database Engine. Never assume every service bearing “SQL” or “Azure” in its name supports the exact same syntax.

## 17. Rows × Columns = Bind Parameters

When an application generates a parameterized `INSERT` statement, calculate the **placeholder budget** before constructing the SQL.

Suppose each row binds `C` columns and a single statement inserts `R` rows:

\[
P = R \times C + P_{\text{other}}
\]

Where:

- `P`: total placeholders.
- `P_other`: any other placeholders in the same SQL statement (e.g., extra clauses or subexpressions).
- If a DBMS/driver enforces limit `P_max`, you need `P <= P_max`.

Solving for the parameter-bounded row limit:

\[
R_{\max} = \left\lfloor
\frac{P_{\max} - P_{\text{other}}}{C}
\right\rfloor
\]

This is an **engineering safety check formula**, not the optimal batch size.

### 17.1. SQL Server Example: 4 Columns, 700 Rows

```text
4 placeholders/row × 700 rows = 2,800 placeholders
```

If the execution path has a 2,100-parameter budget, this statement fails even though **700 is below the 1,000-row direct VALUES cap**.

With 4 columns and no other placeholders, the mathematical threshold for 2,100 is:

```text
floor(2100 / 4) = 525 rows
```

In production, leave safety headroom instead of riding the exact limit, and ensure you still stay below the **1,000-tuple direct VALUES limit**.

### 17.2. Older SQLite Example: 5 Columns

```text
floor(999 / 5) = 199 rows
```

An application supporting SQLite versions older than 3.32.0 might cap batches at 199 rows when each row needs five placeholders and no other placeholders exist. Even when targeting newer engines, **verify effective limits** rather than blindly assuming 32,766 based on version numbers alone.

### 17.3. Batch Size Selection Algorithm Example

Suppose an application has these configuration parameters:

```text
columns_per_row      = 5
max_bind_parameters  = 2100
fixed_parameters     = 10
max_direct_values    = 1000
preferred_batch_rows = 300

max_rows_by_params = floor((2100 - 10) / 5)
                   = 418

chosen_rows = min(300, 418, 1000)
            = 300
```

A 300-row batch satisfies all example budgets without pushing the statement to any limit. **This merely illustrates configuration-based batch sizing**—not a universal recommendation of 300 rows for all systems.

If using driver `addBatch()` with single-row statements instead of manually building multi-row `VALUES`, the “rows in a JDBC batch” does not necessarily follow the same parameter multiplication as a **single SQL statement**. Examine how your driver executes batches and whether it rewrites statements.

## 18. JDBC: Prepared Statements and Multi-Row Batching

In Java applications, when data comes from a list of objects, the best practice is usually **using `PreparedStatement` with bound parameters**, avoiding direct literal concatenation into SQL.

Sample pattern, assuming a collection `products` with `sku()`, `name()`, `price()`, `stockQty()` methods and a configured `DataSource dataSource`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

// products and dataSource are existing variables in the application.
String sql = """
    INSERT INTO products (sku, product_name, price, stock_qty)
    VALUES (?, ?, ?, ?)
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        int pending = 0;

        for (Product p : products) {
            ps.setString(1, p.sku());
            ps.setString(2, p.name());
            ps.setBigDecimal(3, p.price());
            ps.setInt(4, p.stockQty());
            ps.addBatch();

            if (++pending >= 500) {
                ps.executeBatch();
                ps.clearBatch();
                pending = 0;
            }
        }

        if (pending > 0) {
            ps.executeBatch();
            ps.clearBatch();
        }

        connection.commit();
    } catch (SQLException ex) {
        connection.rollback();
        throw ex;
    }
}
```

*Explanation*: The snippet uses Java text blocks and a `Product` type representing an application DTO; adapt it to your real codebase. If `products` is a large stream, read and flush in chunks without holding the entire dataset in RAM.

Key points:

- `PreparedStatement` avoids concatenating user values directly into SQL and enforces proper types.
- `addBatch()` queues parameter sets for the same prepared statement.
- `executeBatch()` sends the batch via the JDBC driver; it does not promise conversion into a single multi-row `VALUES` query.
- `setAutoCommit(false)` and `commit()`/`rollback()` define the transaction scope in this example.
- `clearBatch()` clears queued client-side calls when needed.
- `500` is an **illustrative** chunk size; benchmark it against your actual DBMS, driver, and data volume.

If rollback fails or the connection drops, the application must also handle exceptions and connection state per policy. This snippet shows the basic flow, not a complete production transaction/retry framework.

### 18.1. Do Not Insert Data via String-Concatenated SQL

Avoid doing this:

```java
// Unsafe: user-supplied values are concatenated directly into SQL.
String sql = "INSERT INTO products (sku, product_name) VALUES ('"
        + userSku + "', '" + userName + "')";
```

Quotes in a product name break syntax; untrusted input opens SQL injection vulnerabilities. Inserting multiple rows by concatenating thousands of strings makes the problem even harder to control.

Use placeholders/drivers or bulk loaders with proper protocol escaping/serialization.

### 18.2. Retrieving Generated Keys After a JDBC Batch

JDBC offers mechanisms like `Statement.RETURN_GENERATED_KEYS` and `getGeneratedKeys()`, yet support for **batch inserts**, returned key order, and driver query rewriting varies widely.

If the application needs exact ID-to-source mapping, rely on business keys, reliable output mapping, or staging imports followed by key joins; **never add sequential offsets** starting from the last returned ID.

### 18.3. Do Not Blindly Retry a Partially Committed Batch

If a transaction commits on the server but the client loses connectivity before receiving the acknowledgment, the application **cannot be certain** whether the operation succeeded. Retrying the entire batch can create duplicate records if business keys or idempotency keys are missing.

Define appropriate `UNIQUE` constraints, apply controlled upsert/ignore policies, and track processed batch markers when needed. That is how you make imports **retry-safe**—it is not an automatic property of multi-row `INSERT`.

## 19. Choosing Batch Sizes: There Is No One-Size-Fits-All Number

For example, 100,000 products can be processed as 100 batches × 1,000 rows, 200 batches × 500 rows, or a bulk stream. Weigh the trade-offs:

| Factor | When Batches Are Too Small | When Batches Are Too Large |
|---|---|---|
| Network round-trips | Many sends | Fewer sends |
| SQL parse/plan | Repeated per-statement overhead | SQL can become huge/expensive to plan |
| Client/server memory | Typically lower | Can spike sharply |
| Transaction log | Many tiny entries | One batch can generate large log bursts |
| Locks and concurrency | Usually holds fewer locks per batch | Can hold more locks for longer |
| When one row fails | Easy to isolate failing batch/row | Hard to pinpoint the bad row in a giant batch |
| Retries | Can retry individual small batches | Retrying a large batch is costly |
| DBMS/driver limits | Easy to stay under caps | Easy to exceed bind, packet, or 1,000-VALUES limits |

When deciding, separate **execution batch size** from **transaction size**. You can run 20 batches inside one transaction or one transaction per batch depending on requirements.

Practical workflow:

1. Identify the **exact DBMS, version, and driver**.
2. Identify any row, parameter, or packet limits to respect.
3. Start with a **conservative** batch size.
4. Measure import duration, round-trips, CPU, log activity, lock contention, memory, and failure rate.
5. Tune batch size based on evidence rather than folklore “magic numbers.”
6. For very large files, evaluate dedicated bulk APIs.

## 20. Dirty Data: Validate Before Inserting

An import file commonly contains:

- Blank or duplicate SKUs.
- Non-numeric or negative prices.
- Negative quantities.
- Strings exceeding column length.
- Invalid dates or wrong time zones.
- Non-existent foreign reference codes.
- A row with the wrong number of columns.

If you send everything in one multi-row `INSERT`, a single bad row fails the entire statement in engines with statement-level atomicity. While great for consistency, it makes it hard to tell the user **which row needs fixing**.

### 20.1. Staging Enables Line-by-Line Reconciliation

You can load raw data into a staging table alongside `source_line_no`, filename/batch ID, and validation status, then classify rows:

```sql
-- PostgreSQL: checks values already typed as NUMERIC/INTEGER.
SELECT
    source_line_no,
    sku,
    CASE
        WHEN BTRIM(sku) = '' THEN 'EMPTY_SKU'
        WHEN price < 0 THEN 'NEGATIVE_PRICE'
        WHEN stock_qty < 0 THEN 'NEGATIVE_STOCK'
        ELSE 'VALID'
    END AS validation_status
FROM demo_product_stage
ORDER BY source_line_no;
```

In our example, `demo_product_stage` already declared `price NUMERIC`, so malformed price strings **cannot even enter that staging table**. If you want to capture unparsed price text to report errors, use a staging table with `raw_price TEXT` and perform controlled casting afterward. Do not blindly `CAST` arbitrary CSV fields and expect every bad row to be cleanly reported individually.

### 20.2. Check Intra-Batch Duplicates First

```sql
SELECT
    sku,
    COUNT(*) AS occurrences
FROM demo_product_stage
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY sku;
```

In our current sample, there are no duplicate SKUs inside staging, yet `SKU-101` **already exists in the target table**. These are two distinct conflict types:

- **Intra-batch duplicates:** multiple source lines share the same key.
- **Target conflicts:** a new record uses a key already stored previously.

A solid import pipeline defines policies for both. `UNIQUE` on the target table is the final safeguard, not a substitute for actionable error reporting to the user.

### 20.3. Shrinking Batch Size Does Not Fix Bad Data

If a file contains a row with `price = -100`, reducing batch size from 1,000 to 100 merely makes the error surface in a smaller batch. Classify errors and decide how to skip, reject, or repair individual rows per contract—do not just “retry with a smaller batch” hoping errors vanish.

## 21. Common Misconceptions When Comparing Multi-Row INSERTs

### 21.1. One SQL Statement Does Not Mean One Row

`VALUES (1), (2), (3)` inserts three rows in one statement. `INSERT ... SELECT` can insert huge numbers of rows even when the query text is only a few lines long.

### 21.2. One Statement Does Not Mean One Workflow-Wide Transaction

Three consecutive statements might auto-commit individually or share a transaction. Workflow-wide atomicity exists only when transaction boundaries and the storage engine support it by design.

### 21.3. Same Column Count Does Not Guarantee Same Meaning

Two `TEXT` expressions can be swapped between `sku` and `product_name` without raising an error. Verify the column order in the `INSERT` list and every `VALUES` tuple.

### 21.4. DEFAULT Is Not the Same as NULL

`DEFAULT` uses the column's default value where syntax permits; `NULL` explicitly inserts a missing value. With `NOT NULL`, passing `NULL` fails even when the column has a default.

### 21.5. Never Treat Generated IDs as Guaranteed Contiguous Sequences

Identities and sequences can have gaps from rollbacks, caching, or concurrent allocation. Reconcile using business keys or correlation keys.

### 21.6. Requested Rows Need Not Equal Inserted Rows

`ON CONFLICT DO NOTHING` and ignore modes can skip rows. Always inspect affected row counts, `RETURNING`, `OUTPUT`, or DBMS warnings.

### 21.7. Not Every Oracle Version Lacks Multi-Row VALUES

Older Oracle releases such as 19c/21c use `INSERT ALL`/`INSERT ... SELECT`; Oracle 23ai added direct multi-value `INSERT` syntax.

### 21.8. SQL Server's 1,000-Row Limit Does Not Apply to Every INSERT Form

The 1,000 limit is for **direct `INSERT ... VALUES`**; `INSERT ... SELECT FROM (VALUES ...)` follows different rules, and bulk import uses separate mechanisms.

### 21.9. JDBC Batching Does Not Default to One SQL Statement

Driver settings, rewrite options, and prepared statement handling govern how many SQL statements hit the server. Measure and inspect your driver behavior if tuning performance.

### 21.10. Faster Bulk Loading Does Not Mean Dropping Data Controls

FKs, `UNIQUE`, `CHECK`, triggers, logging, and isolation choices are part of the design. Never turn off critical safeguards just to import faster.

## 22. Choosing the Right Approach for Your Requirements

| Scenario | Recommendation | Reason |
|---|---|---|
| User creates 3–20 rows in one form | Parameterized multi-row `INSERT ... VALUES` | Concise syntax, single statement |
| Application generates a few thousand rows in Java | JDBC batch or chunked multi-row `VALUES` | Reduces round-trips and keeps parameter counts controlled |
| Moving data between two tables in the same DB | `INSERT ... SELECT` | Filters and transforms directly inside the DB |
| Need to skip/update duplicate SKUs on import | Staging + validation + DBMS-appropriate upsert/ignore | Ensures idempotency and data integrity |
| Very large CSV file into PostgreSQL | `COPY FROM STDIN` or suitable bulk tool | High-throughput streaming load |
| Large file into MySQL/MariaDB | `LOAD DATA` where permitted | Dedicated file-loading mechanism |
| High-volume load into SQL Server | TVP, `SqlBulkCopy`, or `BULK INSERT` | Exceeds 1,000-row direct `VALUES` limits |
| High-volume load into Oracle | SQL*Loader, external tables, direct-path, or bulk API | Avoids thousands of manual statements |
| Embedded SQLite with many rows | Reused prepared statement + transaction | Eliminates repeated prepare/commit overhead |
| Need line-level error feedback for users to fix | Staging table with source line key | Easy reconciliation and recovery |
| Need all-or-nothing for an entire file | Transaction wrapping all batches + error handling | Prevents partial, half-imported state |

**There is no universal “always use 1,000-row batches” rule across all DBMSs.** Choose based on concrete engine limits and data requirements, not syntax alone.

## 23. Practice Exercises

### Exercise 1. Write a Multi-Row INSERT

**Task:** Using PostgreSQL, insert three products `('SKU-Q1','Notebook',70)`, `('SKU-Q2','Pen',15)`, `('SKU-Q3','Folder',25)` into `demo_products`; omit `product_id` and `stock_qty`.

**Solution:**

```sql
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-Q1', 'Notebook', 70),
    ('SKU-Q2', 'Pen', 15),
    ('SKU-Q3', 'Folder', 25);
```

Each tuple supplies three values; `product_id` is generated and `stock_qty` defaults to 0.

### Exercise 2. Predict the Value-Count Error

```sql
INSERT INTO demo_products (sku, product_name, price)
VALUES ('SKU-Q4', 'Mouse', 350),
       ('SKU-Q5', 'Cable');
```

**Question:** Why is this invalid?

**Solution:** The second `VALUES` tuple has only **two values**, whereas the target column list has **three columns**. You must supply `price` or adjust the column list consistently across all rows while still respecting `NOT NULL` constraints.

### Exercise 3. Distinguish NULL and DEFAULT

**Task:** Let the first row use the default stock, and let the second row use stock 7 and note `NULL`.

**PostgreSQL Solution:**

```sql
INSERT INTO demo_products
    (sku, product_name, price, stock_qty, note)
VALUES
    ('SKU-Q6', 'Tape',     30, DEFAULT, 'New import'),
    ('SKU-Q7', 'Stapler', 110,       7, NULL);
```

`DEFAULT` pulls 0 from `stock_qty`'s definition; `NULL` for `note` is an explicit missing value.

### Exercise 4. Calculate SQL Server Limits

**Question:** Can SQL Server execute a single direct `INSERT ... VALUES` with 1,200 value tuples? What alternatives exist?

**Solution:** No, because a direct table value constructor in `INSERT ... VALUES` is capped at **1,000 rows**. You can split it into two `INSERT` statements, use `INSERT ... SELECT FROM (VALUES ...)` as a derived table, or use bulk/TVP mechanisms. Every option must still respect parameter and resource limits.

### Exercise 5. Calculate Placeholder Count

**Question:** A parameterized statement has 5 columns per row, and an older SQLite environment has the default 999 host-parameter limit. What is the maximum number of rows based solely on parameter limits, assuming no other placeholders?

**Solution:**

```text
floor(999 / 5) = 199 rows
```

The figure 199 does not mean you should always use batches that large; other technical and performance limits still apply.

### Exercise 6. Oracle 19c

**Task:** Write a single statement inserting two products on Oracle 19c without using comma-separated multi-row `VALUES` syntax.

**Solution:**

```sql
INSERT ALL
    INTO products (sku, product_name, price)
    VALUES ('SKU-Q8', 'Mouse', 350)
    INTO products (sku, product_name, price)
    VALUES ('SKU-Q9', 'Keyboard', 900)
SELECT 1 FROM dual;
```

Adjust table names, types, and key generation to match your actual schema. Oracle 23ai already supports direct multi-row `VALUES`.

### Exercise 7. INSERT ... SELECT

**Task:** From `demo_product_stage`, import all rows with `eligible = TRUE` into `demo_products`; if `sku` collides, skip using PostgreSQL syntax.

**Solution:**

```sql
INSERT INTO demo_products (sku, product_name, price, stock_qty)
SELECT sku, product_name, price, stock_qty
FROM demo_product_stage
WHERE eligible = TRUE
ON CONFLICT (sku) DO NOTHING;
```

`UNIQUE(sku)` remains the safeguard against duplicates. `DO NOTHING` does not mean every input row was inserted; inspect the actual row count.

### Exercise 8. Atomicity

**Scenario:** A PostgreSQL `INSERT` statement contains two rows; the first row is valid, while the second duplicates an existing `sku`. No `ON CONFLICT` clause is used.

**Solution:** The entire `INSERT` fails due to statement-level atomicity—the first row is not committed individually. If the error occurs inside a PostgreSQL transaction, you must roll back or roll back to an appropriate savepoint before proceeding.

### Exercise 9. IDENTITY and RETURNING

**Task:** Insert two products on PostgreSQL and retrieve the newly generated `product_id` and `sku`.

**Solution:**

```sql
INSERT INTO demo_products (sku, product_name, price)
VALUES
    ('SKU-Q10', 'Monitor', 4200),
    ('SKU-Q11', 'Webcam',  890)
RETURNING product_id, sku;
```

Correlate results back to source records using `sku` or a matching key; do not assume returned rows match input order or yield contiguous IDs.

### Exercise 10. Choosing Tools for 500,000 Rows

**Scenario:** A Java application reads a 500,000-product CSV and needs to load it into PostgreSQL, with a unique SKU constraint and some malformed rows.

**Suggested Solution:** Do not concatenate 500,000 literal rows into one `VALUES` statement. Stream the CSV via `COPY FROM STDIN` into a **staging** table, validate formats/duplicates by `source_line_no`, and then run `INSERT ... SELECT` backed by constraints and conflict-handling policies. Alternatively, use chunked JDBC batches if data volume and application needs fit. Define transaction boundaries and retry/idempotency logic clearly.

### Exercise 11. Is a JDBC Batch One SQL Statement?

**Question:** A program calls `ps.addBatch()` 500 times and then `ps.executeBatch()` once. Can you guarantee that the DBMS received exactly one 500-row `INSERT ... VALUES` and that the transaction is automatically all-or-nothing?

**Solution:** No. How the driver dispatches statements and whether it rewrites them depends on the driver and configuration. Batch-wide atomicity depends on transaction mode, error handling, and storage engine. When all-or-nothing commit/rollback is required, manage transactions explicitly.

### Exercise 12. Retrying a CSV Import

**Scenario:** An application sends a 300-row batch and loses its connection before receiving the response; it does not know whether the server committed. Should it blindly resend the whole batch?

**Solution:** Only if the import mechanism is designed to be **idempotent** or after safe reconciliation confirms its state. You need business-level unique keys, batch identifiers, or controlled upsert/ignore policies to prevent duplicates and lost updates. Never rely on identity IDs to infer whether the prior batch executed.

## 24. Summary and Principles for Production Systems

`INSERT ... VALUES (r1), (r2), ...` is a clean way to add multiple rows in a single SQL statement. Each parenthesized tuple represents one row, and every tuple must match the **same column list**, types, and constraints. When source data already lives in a database table, `INSERT ... SELECT` lets you filter and transform directly inside the DB; when data comes from applications or large files, JDBC batching or bulk mechanisms are usually better suited.

**DBMS limits must be understood in their exact scope:**

- **PostgreSQL:** supports multi-row `VALUES`, `RETURNING`, and `ON CONFLICT`; watch bind limits, plan size, and WAL volume, and consider `COPY` for large imports.
- **MySQL/MariaDB:** supports multi-row `VALUES`; watch packet size, SQL mode, storage engine, and the behavioral differences of `INSERT IGNORE`/`ON DUPLICATE KEY UPDATE`.
- **SQL Server:** caps direct `INSERT ... VALUES` at **1,000 rows**, though derived-table `VALUES` in `FROM` and bulk/TVP offer alternatives; parameter limits still apply.
- **Oracle:** 19c/21c typically use `INSERT ALL`/`INSERT ... SELECT`; 23ai supports direct multi-row `VALUES`.
- **SQLite:** supports multi-row `VALUES` with version/config-dependent host-parameter limits; reusing prepared statements inside transactions is effective.

Finally, throughput is never the sole objective. Define **transaction atomicity, data constraints, row-level error reporting, duplicate handling, ordering/correlation keys, and retry safety**. A strong multi-row insertion strategy is not only fast—it produces accurate, reconcilable results and operates safely in production.
