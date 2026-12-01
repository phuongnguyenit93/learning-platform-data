# UPSERT, MERGE, RETURNING, and OUTPUT

In data-driven applications, you often need to **insert a record if it does not exist, or update the existing record if it already does**. This pattern is commonly called **UPSERT** (*UPDATE + INSERT*). It appears in data synchronization, event ingestion, inventory updates, payment status recording, cache synchronization, and handling duplicate deliveries.

SQL database management systems offer different mechanisms:

- **PostgreSQL:** `INSERT ... ON CONFLICT DO UPDATE`, `MERGE`, and `RETURNING`.
- **MySQL:** `INSERT ... ON DUPLICATE KEY UPDATE`; MySQL has no equivalent `MERGE` statement.
- **SQL Server:** `MERGE` or a transactional `UPDATE`-then-`INSERT` pattern; `OUTPUT` returns affected rows.
- **Oracle Database:** `MERGE`; `RETURNING INTO` works with certain standalone DML statements, not as a row-returning clause on `MERGE`.
- **SQLite:** `INSERT ... ON CONFLICT DO UPDATE`, plus `RETURNING` in supported versions.

These keywords solve related problems yet are not interchangeable:

- **UPSERT/MERGE** defines how incoming data is applied to target data.
- **RETURNING/OUTPUT** returns information about the affected rows.
- **Unique constraints/indexes** are essential for identifying matching records and preventing duplicate rows.
- **Transactions and concurrency control** ensure simultaneous operations do not break invariants.

This lesson belongs to **Database SQL → Cross-Database SQL → UPSERT, MERGE, RETURNING, and OUTPUT**. Its goal is to clarify each dialect's semantics, choose safe write patterns, return results cleanly to applications, and handle concurrent transactions.

---

## 1. The UPSERT Problem

Suppose an inventory table allows each SKU to appear only once:

```sql
CREATE TABLE inventory (
    sku       VARCHAR(40) PRIMARY KEY,
    quantity  INTEGER NOT NULL CHECK (quantity >= 0),
    updated_at TIMESTAMP NOT NULL
);
```

The application receives:

```text
sku = "BK-01"
quantity = 25
```

Desired outcome:

- If `BK-01` does not exist: `INSERT` a new row.
- If `BK-01` already exists: `UPDATE` `quantity` according to business rules.

This is an UPSERT operation.

### 1.1. Why Not Write a Naive SELECT Followed by INSERT/UPDATE?

An intuitive approach:

```text
SELECT whether SKU exists
       │
       ├── Yes   → UPDATE
       │
       └── No    → INSERT
```

With a single client, this appears to work. Yet two transactions can run concurrently:

```text
Transaction A                    Transaction B
-------------                    -------------
SELECT SKU X: not found          SELECT SKU X: not found
                                 
INSERT SKU X                     INSERT SKU X
COMMIT                           UNIQUE error
```

Without a unique constraint, both insert duplicate rows. With a constraint, one transaction fails; the application must retry or use an atomic DBMS UPSERT mechanism.

**Checking existence before writing does not create atomicity.** A unique constraint remains mandatory even when using UPSERT.

### 1.2. Identify the Conflict Key

UPSERT needs a rule identifying target rows:

- A primary key such as `sku`.
- A unique key such as `(tenant_id, external_id)`.
- A partial/filtered unique index when uniqueness applies only to a specific subset.

Example:

```sql
CREATE UNIQUE INDEX uq_customer_external
ON customer_import (tenant_id, external_id);
```

When incoming data shares the same key pair, the DBMS recognizes a conflict to update.

Never pick an accidentally matching column as the UPSERT key. The key must represent the row's **business identity**.

---

## 2. UPSERT Can Follow Different Update Policies

Even with the same conflict key, update policies vary:

| Policy | Behavior When Row Exists |
| --- | --- |
| Replace | Overwrite specified columns with incoming values |
| Increment | Add incoming quantity onto existing quantity |
| Update if newer | Update only if incoming version/timestamp is newer |
| Update non-null | Overwrite only columns where incoming input is non-null |
| Ignore | Keep existing row unchanged |
| Compare-and-set | Update only when current version matches expected value |

Inventory example:

```sql
-- Replace policy:
quantity = incoming_quantity

-- Increment policy:
quantity = current_quantity + incoming_quantity
```

These are two distinct business rules. Never swap one policy for another merely because the UPSERT syntax looks similar.

### 2.1. What Does NULL Mean?

Suppose an upstream payload sends:

```json
{"sku":"BK-01","quantity":null}
```

This could mean:

- Overwrite `quantity` with `NULL` (if the schema permits).
- Leave the existing `quantity` untouched.
- Invalid input that must be rejected.

Do not blindly write `COALESCE(incoming.quantity, current.quantity)` without defining the `NULL` contract. Distinguish **omitted property**, **JSON `null`**, and **SQL `NULL`** whenever the pipeline assigns distinct meanings to them.

---

## 3. What Are RETURNING and OUTPUT?

After writing, the application often needs to know:

- Was the row inserted or updated?
- What primary key did the database generate?
- What are the final values after `DEFAULT`s, triggers, or update expressions?
- What is the new version number?
- Which rows in a batch succeeded?
- What were the before and after values?

This is the purpose of **RETURNING** and **OUTPUT**.

### 3.1. RETURNING

Some DBMSs provide a `RETURNING` clause:

```sql
INSERT INTO products (sku, name)
VALUES ('BK-01', 'Notebook')
RETURNING product_id, sku, name;
```

The statement writes data and returns columns of the affected rows in a single round-trip.

### 3.2. OUTPUT

SQL Server uses `OUTPUT`:

```sql
INSERT INTO dbo.Products (sku, name)
OUTPUT inserted.product_id, inserted.sku, inserted.name
VALUES (N'BK-01', N'Notebook');
```

SQL Server also exposes before/after images via `deleted` and `inserted` in supported DML statements.

### 3.3. Not Every Engine Supports Both

| DBMS | UPSERT/MERGE | Returning Affected Rows |
| --- | --- | --- |
| PostgreSQL | `ON CONFLICT`; `MERGE` since v15 | `RETURNING`; `MERGE RETURNING` since v17 |
| MySQL | `ON DUPLICATE KEY UPDATE` | No general DML `RETURNING` equivalent in 8.0/8.4 series |
| SQL Server | `MERGE` or `UPDATE`/`INSERT` | `OUTPUT` |
| Oracle | `MERGE` | `RETURNING INTO` for standalone `INSERT`/`UPDATE`/`DELETE`; no `MERGE RETURNING` |
| SQLite | `ON CONFLICT DO UPDATE` | `RETURNING` since 3.35.0 |

**Versions matter greatly.** PostgreSQL introduced `MERGE` in v15 and `MERGE ... RETURNING` in v17. SQLite added `RETURNING` in 3.35.0. Verify the exact engine version and runtime before adopting these features.

---

## 4. PostgreSQL: INSERT ... ON CONFLICT

PostgreSQL implements UPSERT with `ON CONFLICT`, relying on a unique constraint or unique index as the arbiter.

General syntax:

```sql
INSERT INTO target_table (...)
VALUES (...)
ON CONFLICT (conflict_column [, ...])
DO UPDATE SET
    column = expression
[WHERE condition]
RETURNING ...;
```

Or:

```sql
ON CONFLICT (...) DO NOTHING
```

### 4.1. Creating a Lab Table

Use a dedicated lab schema/database:

```sql
CREATE TABLE lab_inventory_406 (
    sku        TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    version    INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Insert initial rows:

```sql
INSERT INTO lab_inventory_406 (
    sku, product_name, quantity
)
VALUES
    ('BK-01', 'Notebook', 10),
    ('PEN-02', 'Blue pen', 30);
```

### 4.2. INSERT If Missing, UPDATE on Conflict

```sql
INSERT INTO lab_inventory_406 (
    sku, product_name, quantity
)
VALUES (
    'BK-01', 'Notebook', 25
)
ON CONFLICT (sku)
DO UPDATE SET
    quantity = EXCLUDED.quantity,
    product_name = EXCLUDED.product_name,
    version = lab_inventory_406.version + 1,
    updated_at = CURRENT_TIMESTAMP
RETURNING sku, product_name, quantity, version, updated_at;
```

Explanation:

- `ON CONFLICT (sku)` designates the unique key triggering conflict handling.
- `EXCLUDED` represents the proposed row that could not be inserted normally due to conflict.
- `lab_inventory_406.quantity` refers to the existing value in the target row.
- `EXCLUDED.quantity` refers to the incoming value.
- `RETURNING` returns the inserted or updated row.

Running this for SKU `BK-01` sets `quantity` to 25 and increments `version` from 1 to 2.

### 4.3. DO NOTHING

To silently skip conflicting rows:

```sql
INSERT INTO lab_inventory_406 (
    sku, product_name, quantity
)
VALUES ('BK-01', 'Notebook', 99)
ON CONFLICT (sku) DO NOTHING
RETURNING sku, quantity;
```

Because `BK-01` already exists, no row is inserted; `RETURNING` yields **0 rows**.

Do not assume `DO NOTHING` returns the existing row. It returns only rows actually modified or inserted and eligible for `RETURNING`.

### 4.4. RETURNING After UPSERT

```sql
INSERT INTO lab_inventory_406 (sku, product_name, quantity)
VALUES ('PEN-02', 'Blue pen', 35)
ON CONFLICT (sku)
DO UPDATE SET
    quantity = EXCLUDED.quantity
RETURNING sku, quantity, version;
```

In the `UPDATE` branch, `RETURNING` returns the post-update row image under PostgreSQL semantics.

If a `BEFORE` trigger alters column values, `RETURNING` reflects the modified row per PostgreSQL rules.

### 4.5. WHERE Inside DO UPDATE

You can update conditionally:

```sql
INSERT INTO lab_inventory_406 (sku, product_name, quantity, version)
VALUES ('BK-01', 'Notebook', 20, 5)
ON CONFLICT (sku)
DO UPDATE SET
    quantity = EXCLUDED.quantity,
    version = EXCLUDED.version
WHERE EXCLUDED.version > lab_inventory_406.version
RETURNING sku, quantity, version;
```

If the incoming version is not greater than the existing version, the conflicting row is locked for checking yet **not updated and omitted from `RETURNING`**.

This implements an "accept only newer versions" pattern. In sync pipelines, versions or sequence numbers must come from an authoritative source with well-defined ordering.

### 4.6. Choosing the Conflict Target

PostgreSQL allows specifying columns:

```sql
ON CONFLICT (tenant_id, external_id) DO UPDATE ...
```

or naming a constraint explicitly:

```sql
ON CONFLICT ON CONSTRAINT uq_external_record DO UPDATE ...
```

The conflict target must match a unique index or constraint. PostgreSQL uses index inference; not all constraint types can arbitrate `DO UPDATE` (for example, exclusion constraints have specific restrictions).

Omitting the conflict target in `ON CONFLICT DO NOTHING` ignores conflicts on any matching unique/exclusion constraint, which may be broader than business logic intends.

---

## 5. PostgreSQL: Concurrency and Atomic UPSERT

A major benefit of `INSERT ... ON CONFLICT DO UPDATE` is PostgreSQL's atomic conflict handling backed by unique indexes/constraints. Two concurrent transactions writing the same key are serialized on the unique index and row lock; one waits for the other to commit or abort.

Even so, verify:

- Does the unique key accurately model business identity?
- Do updated columns affect multi-row invariants?
- Do triggers or foreign keys acquire additional locks?
- Can multi-key updates in different orders trigger deadlocks?
- Does the application retry serialization or deadlock errors per policy?

### 5.1. Atomic Increment

Incrementing quantity:

```sql
INSERT INTO lab_inventory_406 (sku, product_name, quantity)
VALUES ('BK-01', 'Notebook', 5)
ON CONFLICT (sku)
DO UPDATE SET
    quantity = lab_inventory_406.quantity + EXCLUDED.quantity
RETURNING sku, quantity;
```

If inventory is 25, the result is 30. Addition happens inside the database update rather than reading 25 in the app and writing back 30 while another transaction increments concurrently.

### 5.2. Does Not Automatically Enforce All Business Invariants

For example, total inventory across a warehouse must not exceed a limit in another table. A separate pre-check before UPSERT can still race between two transactions. Enforce cross-row invariants with proper constraints, locks, isolation levels, or transaction design.

### 5.3. INSERT ... ON CONFLICT Is Not General MERGE

`ON CONFLICT` targets unique/exclusion conflicts on `INSERT`. It is not a general tool for applying multiple `UPDATE`/`DELETE`/`INSERT` branches against a source relation. When reconciling two datasets with multiple conditional actions, `MERGE` fits better.

---

## 6. PostgreSQL: MERGE

PostgreSQL introduced `MERGE` in version 15. It matches a source relation against a target table and executes branches for matched and unmatched rows.

Pattern:

```sql
MERGE INTO target AS t
USING source AS s
ON (t.key = s.key)
WHEN MATCHED THEN
    UPDATE SET ...
WHEN NOT MATCHED THEN
    INSERT (...) VALUES (...);
```

### 6.1. Example

Create source data:

```sql
CREATE TEMP TABLE incoming_inventory_406 (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL
);

INSERT INTO incoming_inventory_406
VALUES
    ('BK-01', 'Notebook', 40),
    ('MUG-01', 'Coffee mug', 12);
```

MERGE:

```sql
MERGE INTO lab_inventory_406 AS t
USING incoming_inventory_406 AS s
ON (t.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET
        product_name = s.product_name,
        quantity = s.quantity,
        version = t.version + 1,
        updated_at = CURRENT_TIMESTAMP
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, quantity)
    VALUES (s.sku, s.product_name, s.quantity);
```

Outcome:

- `BK-01` already exists: `quantity` updates to 40.
- `MUG-01` is new: inserts a new row.

### 6.2. Multiple WHEN Branches

PostgreSQL `MERGE` supports multiple conditional clauses:

```sql
MERGE INTO lab_inventory_406 AS t
USING incoming_inventory_406 AS s
ON (t.sku = s.sku)
WHEN MATCHED AND s.quantity = 0 THEN
    DELETE
WHEN MATCHED AND s.quantity > 0 THEN
    UPDATE SET quantity = s.quantity
WHEN NOT MATCHED AND s.quantity > 0 THEN
    INSERT (sku, product_name, quantity)
    VALUES (s.sku, s.product_name, s.quantity)
WHEN NOT MATCHED THEN
    DO NOTHING;
```

Clauses are evaluated in order within their group; once an action executes for a source row, later clauses do not run for that row. Write conditions carefully to prevent unintended branch overlaps.

### 6.3. RETURNING on MERGE

PostgreSQL added `RETURNING` support to `MERGE` in **PostgreSQL 17**:

```sql
MERGE INTO lab_inventory_406 AS t
USING incoming_inventory_406 AS s
ON (t.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET quantity = s.quantity
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, quantity)
    VALUES (s.sku, s.product_name, s.quantity)
RETURNING t.sku, t.quantity;
```

This returns affected rows per PostgreSQL 17 `RETURNING` capabilities. PostgreSQL 15 and 16 support `MERGE`, not `MERGE ... RETURNING`.

When deploying across multiple major versions, check the target version and test queries on that exact engine.

### 6.4. Duplicate Keys in Source

If multiple source rows match the same target row, PostgreSQL `MERGE` raises a cardinality error because one target row cannot be modified multiple times in a single `MERGE`. Deduplicate the source on the business key beforehand.

Example:

```sql
SELECT DISTINCT ON (sku)
    sku, product_name, quantity
FROM incoming_raw
ORDER BY sku, received_at DESC;
```

This selects the newest record per SKU in PostgreSQL; ensure tie-breaker criteria are clear and deterministic.

### 6.5. MERGE and Concurrency

PostgreSQL `MERGE` does not share the same concurrent unique-conflict retry semantics as `INSERT ... ON CONFLICT DO UPDATE`. Another transaction may insert a key after `MERGE` chooses `WHEN NOT MATCHED`, causing the `INSERT` branch to fail with a unique violation. For straightforward single-key UPSERTs, `ON CONFLICT` is usually the more direct choice.

`MERGE` shines when reconciling source and target with multiple conditional branches, while still requiring proper unique constraints, isolation, retries, and source deduplication.

---

## 7. MySQL: INSERT ... ON DUPLICATE KEY UPDATE

MySQL does not have a `MERGE` statement matching SQL Server, Oracle, or PostgreSQL syntax. Its standard UPSERT construct is:

```sql
INSERT INTO target (...)
VALUES (...)
ON DUPLICATE KEY UPDATE
    column = value;
```

This triggers whenever `INSERT` hits a `PRIMARY KEY` or `UNIQUE KEY` conflict.

### 7.1. Example

```sql
CREATE TABLE lab_inventory_mysql_406 (
    sku VARCHAR(40) NOT NULL PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    quantity INT NOT NULL,
    version INT NOT NULL DEFAULT 1
) ENGINE = InnoDB;

INSERT INTO lab_inventory_mysql_406
    (sku, product_name, quantity)
VALUES
    ('BK-01', 'Notebook', 10);
```

UPSERT:

```sql
INSERT INTO lab_inventory_mysql_406 (
    sku, product_name, quantity
)
VALUES (
    'BK-01', 'Notebook', 25
) AS incoming
ON DUPLICATE KEY UPDATE
    quantity = incoming.quantity,
    product_name = incoming.product_name,
    version = lab_inventory_mysql_406.version + 1;
```

Row alias syntax after `VALUES` was introduced in MySQL 8.0.19 and references the proposed `INSERT` row inside the `UPDATE` clause.

### 7.2. Legacy VALUES(column) vs. Row Aliases

Legacy pattern:

```sql
ON DUPLICATE KEY UPDATE
    quantity = VALUES(quantity);
```

Using `VALUES(column)` in `ON DUPLICATE KEY UPDATE` was deprecated in MySQL 8.0.20. In modern MySQL, prefer row aliases:

```sql
INSERT INTO lab_inventory_mysql_406 (sku, quantity, product_name)
VALUES ('BK-01', 25, 'Notebook') AS incoming
ON DUPLICATE KEY UPDATE
    quantity = incoming.quantity,
    product_name = incoming.product_name;
```

Verify syntax and deployed MySQL versions, especially if code must remain compatible with older branches.

### 7.3. No Explicit Conflict Target Like PostgreSQL

MySQL does not allow `ON DUPLICATE KEY UPDATE(sku)` to target one specific unique constraint. A conflict on *any* `PRIMARY KEY` or `UNIQUE KEY` triggers the update branch.

If a table has multiple unique indexes, an `INSERT` can conflict with multiple rows; MySQL updates one matching row based on the first conflicting index encountered. MySQL documentation warns against relying carelessly on `ON DUPLICATE KEY UPDATE` on tables with multiple unique keys.

Design unique keys carefully and never assume the statement conflicts only on the single column you had in mind.

### 7.4. Increment

```sql
INSERT INTO lab_inventory_mysql_406 (sku, product_name, quantity)
VALUES ('BK-01', 'Notebook', 5) AS incoming
ON DUPLICATE KEY UPDATE
    quantity = lab_inventory_mysql_406.quantity + incoming.quantity;
```

Addition runs atomically inside the database, avoiding application read-modify-write races.

### 7.5. Conditional Updates

Conditional logic can be written inside the `UPDATE` expressions, though MySQL syntax differs from PostgreSQL `DO UPDATE WHERE`. Typically you use `CASE`/`IF` inside `SET` assignments or separate DML statements. Be aware of MySQL's column assignment evaluation order and expression semantics.

---

## 8. MySQL: Affected Row Counts and Returning Keys

MySQL 8.0/8.4 has no general `RETURNING` clause for `INSERT ... ON DUPLICATE KEY UPDATE` like PostgreSQL or SQLite. Applications usually rely on affected row counts or re-querying by business key.

### 8.1. Affected Rows

For a single-row `INSERT ... ON DUPLICATE KEY UPDATE`, typical affected row counts are:

- `1` if a new row was inserted.
- `2` if an existing row was updated and values actually changed.
- `0` if an existing row matched and assigned values equaled existing values.

If the client enables `CLIENT_FOUND_ROWS`, an unchanged match reports `1` instead of `0`. Therefore, never treat affected rows as an immutable `1=insert, 2=update` contract across every driver and connection configuration.

### 8.2. LAST_INSERT_ID

On tables with `AUTO_INCREMENT`, MySQL can expose the row's ID via `LAST_INSERT_ID()`. A common technique is:

```sql
INSERT INTO lab_customer_mysql_406 (
    external_key, display_name
)
VALUES (
    'EXT-101', 'An'
) AS incoming
ON DUPLICATE KEY UPDATE
    id = LAST_INSERT_ID(id),
    display_name = incoming.display_name;

SELECT LAST_INSERT_ID();
```

On conflict, `id = LAST_INSERT_ID(id)` sets the session's `LAST_INSERT_ID` to the existing row's ID without changing `id`, letting the application read it back. This is a MySQL-specific trick; test carefully with your driver, multi-row upserts, and connection pooling.

It is not a general `RETURNING` clause and cannot return arbitrary before/after columns.

### 8.3. Re-Querying by Unique Key

When final row values are needed:

1. Execute the UPSERT.
2. `SELECT` by the unique key inside the same transaction/connection under appropriate isolation.
3. Return the stored row.

Never `SELECT` by a non-unique column, which can fetch the wrong record. Account for triggers and concurrent writes with appropriate locking and isolation.

---

## 9. SQL Server: MERGE

SQL Server supports `MERGE` to match a source against a target and execute `INSERT`/`UPDATE`/`DELETE` branches.

Example:

```sql
CREATE TABLE dbo.lab_inventory_406 (
    sku NVARCHAR(40) NOT NULL PRIMARY KEY,
    product_name NVARCHAR(100) NOT NULL,
    quantity INT NOT NULL,
    version INT NOT NULL DEFAULT 1
);
```

```sql
MERGE dbo.lab_inventory_406 WITH (HOLDLOCK) AS target
USING (
    VALUES
        (N'BK-01', N'Notebook', 25),
        (N'MUG-01', N'Coffee mug', 12)
) AS source (sku, product_name, quantity)
ON target.sku = source.sku
WHEN MATCHED THEN
    UPDATE SET
        product_name = source.product_name,
        quantity = source.quantity,
        version = target.version + 1
WHEN NOT MATCHED BY TARGET THEN
    INSERT (sku, product_name, quantity, version)
    VALUES (source.sku, source.product_name, source.quantity, 1)
OUTPUT
    $action AS action_name,
    inserted.sku,
    deleted.quantity AS old_quantity,
    inserted.quantity AS new_quantity;
```

Explanation:

- `USING` defines the source relation.
- `ON` specifies the match predicate.
- `WHEN MATCHED` handles target rows matching source rows.
- `WHEN NOT MATCHED BY TARGET` handles source rows absent from target.
- `OUTPUT` returns the executed action and row images.

SQL Server requires terminating `MERGE` statements with a semicolon.

### 9.1. OUTPUT $action

Inside `MERGE`, `$action` returns the action taken per row: `'INSERT'`, `'UPDATE'`, or `'DELETE'`.

`inserted` contains the post-operation (or newly inserted) image; `deleted` contains the pre-operation (or deleted) image. For `INSERT`, `deleted` columns are `NULL`; for `DELETE`, `inserted` columns are `NULL`.

### 9.2. Source Must Be Unique on Match Keys

If multiple source rows match the same target row for `UPDATE` or `DELETE`, SQL Server throws an error because the same target row cannot be updated multiple times. Deduplicate the source on match keys prior to `MERGE`.

If a source batch contains two rows for the same SKU while the target has one, decide upfront which record wins or aggregate them before running `MERGE`.

### 9.3. HOLDLOCK and Concurrency

`HOLDLOCK` applies `SERIALIZABLE` semantics on the target table for the duration of the statement. It is commonly paired with `MERGE` UPSERTs to reduce races when two sessions both see a missing key and attempt to insert simultaneously. Unique constraints remain the final safeguard; stronger locks can also increase blocking and deadlocks.

Never add `HOLDLOCK` blindly without analyzing access paths, indexes, and concurrency workloads. Test for deadlocks, blocking, and retries.

---

## 10. SQL Server: OUTPUT in INSERT, UPDATE, and DELETE

`OUTPUT` is not limited to `MERGE`.

### 10.1. INSERT OUTPUT

```sql
INSERT INTO dbo.lab_inventory_406 (
    sku, product_name, quantity
)
OUTPUT
    inserted.sku,
    inserted.quantity
VALUES (
    N'PEN-02', N'Blue pen', 30
);
```

### 10.2. UPDATE OUTPUT

```sql
UPDATE dbo.lab_inventory_406
SET quantity = quantity + 5
OUTPUT
    deleted.sku,
    deleted.quantity AS old_quantity,
    inserted.quantity AS new_quantity
WHERE sku = N'BK-01';
```

### 10.3. DELETE OUTPUT

```sql
DELETE FROM dbo.lab_inventory_406
OUTPUT
    deleted.sku,
    deleted.quantity AS deleted_quantity
WHERE sku = N'PEN-02';
```

### 10.4. OUTPUT INTO

You can direct output into an audit or staging table:

```sql
DECLARE @changes TABLE (
    action_name NVARCHAR(10),
    sku NVARCHAR(40),
    old_quantity INT NULL,
    new_quantity INT NULL
);

UPDATE dbo.lab_inventory_406
SET quantity = quantity + 1
OUTPUT
    N'UPDATE',
    inserted.sku,
    deleted.quantity,
    inserted.quantity
INTO @changes (
    action_name, sku, old_quantity, new_quantity
)
WHERE sku = N'BK-01';

SELECT * FROM @changes;
```

`OUTPUT INTO` helps when you need to join, aggregate, or log changes afterward. Note that `OUTPUT INTO` has restrictions regarding target tables with triggers, foreign keys, or constraints; check exact rules before writing to constrained tables.

### 10.5. OUTPUT Is Not Proof of COMMIT

SQL Server can stream `OUTPUT` rows to a client or table variable even if the statement or transaction later fails and rolls back. Never trigger external side effects solely because an `OUTPUT` row was received.

Applications must verify that both the statement and `COMMIT` succeeded before sending emails, calling external APIs, or emitting events. A transactional outbox pattern is ideal for post-commit events.

---

## 11. SQL Server: UPSERT via UPDATE Then INSERT

Some teams avoid `MERGE` and write two statements inside a transaction with explicit locking:

```sql
CREATE OR ALTER PROCEDURE dbo.lab_upsert_inventory_406
    @sku NVARCHAR(40),
    @product_name NVARCHAR(100),
    @quantity INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRY
        BEGIN TRANSACTION;

        UPDATE dbo.lab_inventory_406 WITH (UPDLOCK, SERIALIZABLE)
        SET product_name = @product_name,
            quantity = @quantity,
            version = version + 1
        WHERE sku = @sku;

        IF @@ROWCOUNT = 0
        BEGIN
            INSERT INTO dbo.lab_inventory_406 (
                sku, product_name, quantity, version
            )
            VALUES (
                @sku, @product_name, @quantity, 1
            );
        END;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;
        THROW;
    END CATCH;
END;
```

Explanation:

- `UPDLOCK` acquires update locks while locating the row.
- `SERIALIZABLE` holds range locks until transaction end to protect non-existent keys when an appropriate index exists.
- A unique index/PK on `sku` remains mandatory.
- `@@ROWCOUNT` must be read immediately after `UPDATE`; any intermediate statement overwrites it.
- `XACT_ABORT ON` and `TRY/CATCH` keep transaction error handling clean.

Evaluate this pattern against your real indexes and workloads; it does not eliminate the need to test deadlocks and blocking. To return affected rows, add `OUTPUT` on each branch or `SELECT` afterward inside the transaction.

---

## 12. Oracle: MERGE

Oracle supports `MERGE` to combine `UPDATE` and `INSERT` based on a match condition.

Example:

```sql
MERGE INTO lab_inventory_406 t
USING (
    SELECT
        'BK-01' AS sku,
        'Notebook' AS product_name,
        25 AS quantity
    FROM dual
) s
ON (t.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET
        t.product_name = s.product_name,
        t.quantity = s.quantity,
        t.version = t.version + 1
WHEN NOT MATCHED THEN
    INSERT (sku, product_name, quantity, version)
    VALUES (s.sku, s.product_name, s.quantity, 1);
```

The Oracle table must be created in an Oracle schema with Oracle data types; this example illustrates Oracle `MERGE` syntax, not code runnable on PostgreSQL or SQL Server.

### 12.1. Multiple Branches and DELETE WHERE

Oracle `MERGE` can update matched rows, insert unmatched rows, and in appropriate configurations delete updated rows satisfying `DELETE WHERE`:

```sql
MERGE INTO inventory t
USING incoming_inventory s
ON (t.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET
        t.quantity = s.quantity
    DELETE WHERE (s.quantity = 0)
WHEN NOT MATCHED THEN
    INSERT (sku, quantity)
    VALUES (s.sku, s.quantity);
```

Important detail: `DELETE WHERE` in Oracle `MERGE` applies only to rows already processed by the `UPDATE` clause, evaluated against post-update values per Oracle semantics; it is not an arbitrary delete branch for unmatched rows.

### 12.2. Duplicate Source Matches

If the source causes a target row to be updated multiple times in one `MERGE`, Oracle raises `ORA-30926: unable to get a stable set of rows in the source tables`. Ensure the source has at most one row per match key or deduplicate/aggregate beforehand.

### 12.3. MERGE Has No Equivalent RETURNING Clause

Oracle supports `RETURNING INTO` on standalone `INSERT`/`UPDATE`/`DELETE` statements, yet `MERGE` has no row-by-row `RETURNING` clause like PostgreSQL or SQLite. After `MERGE`, `SQL%ROWCOUNT` reports total affected rows:

```sql
MERGE INTO inventory t
USING incoming_inventory s
ON (t.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET t.quantity = s.quantity
WHEN NOT MATCHED THEN
    INSERT (sku, quantity)
    VALUES (s.sku, s.quantity);

DBMS_OUTPUT.PUT_LINE('Affected rows: ' || SQL%ROWCOUNT);
```

`SQL%ROWCOUNT` gives only the total row count; it does not distinguish inserts from updates or return old/new column values.

If row-level details are required, consider:
- Audit logging via an appropriate trigger.
- Staging tables with separate `INSERT`/`UPDATE` statements using `RETURNING INTO`.
- Re-querying by business key after `MERGE`.
- Row-by-row API calls if volume and latency allow.

---

## 13. Oracle: RETURNING INTO for Standalone DML

`INSERT` example:

```sql
DECLARE
    v_id inventory.id%TYPE;
BEGIN
    INSERT INTO inventory (sku, quantity)
    VALUES ('BK-01', 25)
    RETURNING id INTO v_id;

    DBMS_OUTPUT.PUT_LINE(v_id);
END;
/
```

`UPDATE` example:

```sql
DECLARE
    v_new_quantity inventory.quantity%TYPE;
BEGIN
    UPDATE inventory
    SET quantity = quantity + 5
    WHERE sku = 'BK-01'
    RETURNING quantity INTO v_new_quantity;

    DBMS_OUTPUT.PUT_LINE(v_new_quantity);
END;
/
```

`RETURNING INTO` in PL/SQL has limits based on DML type, affected row count, and target variable types. For multi-row DML, use `BULK COLLECT INTO` collections rather than scalar variables.

### SQL%ROWCOUNT and RETURNING Serve Different Purposes

- `SQL%ROWCOUNT`: total number of rows affected by the statement.
- `RETURNING INTO`: captures specified column values.
- `MERGE`: exposes total affected rows via `SQL%ROWCOUNT`, without a row-level `MERGE RETURNING` clause.

---

## 14. SQLite: UPSERT and RETURNING

SQLite supports UPSERT with syntax closely matching PostgreSQL:

```sql
CREATE TABLE lab_inventory_sqlite_406 (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    version INTEGER NOT NULL DEFAULT 1
);
```

UPSERT:

```sql
INSERT INTO lab_inventory_sqlite_406 (
    sku, product_name, quantity
)
VALUES (
    'BK-01', 'Notebook', 25
)
ON CONFLICT(sku)
DO UPDATE SET
    product_name = excluded.product_name,
    quantity = excluded.quantity,
    version = lab_inventory_sqlite_406.version + 1
RETURNING sku, product_name, quantity, version;
```

- `ON CONFLICT(sku)` identifies the unique key.
- `excluded` represents the proposed `INSERT` row.
- `RETURNING` returns inserted or updated rows.

SQLite introduced UPSERT in version 3.24.0 and `RETURNING` in 3.35.0. If an app bundles an older SQLite runtime, statements with `RETURNING` will fail.

### 14.1. DO NOTHING

```sql
INSERT INTO lab_inventory_sqlite_406 (sku, product_name, quantity)
VALUES ('BK-01', 'Notebook', 99)
ON CONFLICT(sku) DO NOTHING
RETURNING sku, quantity;
```

If a conflict skips insertion, `RETURNING` yields 0 rows.

### 14.2. REPLACE Is Not Equivalent to UPSERT

SQLite has `INSERT OR REPLACE`/`REPLACE`, yet `REPLACE` deletes conflicting rows and inserts new ones under its own semantics. This can impact:

- Foreign keys (`ON DELETE CASCADE`, FK errors).
- `DELETE`/`INSERT` triggers.
- `rowid` / identity values.
- Defaults and omitted columns.
- Audit trails and dependent relationships.

When you want to update an existing row in place, prefer `ON CONFLICT DO UPDATE` instead of treating `REPLACE` as shorthand.

### 14.3. SQLite RETURNING Has Limitations

`RETURNING` streams results to the caller rather than serving as a general subquery/CTE input inside the same statement. Output row order is not guaranteed. SQLite also restricts `RETURNING` inside triggers and certain statement forms.

Never depend on `RETURNING` row order; if deterministic ordering is required, re-query with `ORDER BY` on an appropriate key.

---

## 15. RETURNING/OUTPUT and Trigger-Modified Data

A row may be modified by triggers or `DEFAULT` expressions during DML execution. `RETURNING`/`OUTPUT` behavior depends on the DBMS:

- PostgreSQL `RETURNING` reflects row state after `BEFORE` triggers; `AFTER` triggers may perform secondary writes elsewhere.
- SQLite `RETURNING` has limits and does not reflect all indirect modifications performed by triggers as part of the original row output.
- SQL Server `OUTPUT` captures `inserted`/`deleted` images per statement semantics and has documented restrictions with triggers on the target table.
- Oracle `RETURNING INTO` reads target columns from DML; account for trigger timing and statement type.
- MySQL lacks general DML `RETURNING` in 8.0/8.4; applications typically re-query or use ID retrieval mechanisms.

Never assume `RETURNING`/`OUTPUT` represents a complete snapshot of every side-effect table modified by triggers. If dependent data matters, query explicitly or build dedicated return contracts.

---

## 16. UPSERT, Versioning, and Preventing Stale Overwrites

Sync pipelines often receive records from multiple sources or message queues. The same key can arrive multiple times, even out of order.

Example:

```text
external_id = X
version 10 arrives
version 9 arrives later
```

If UPSERT unconditionally replaces values, version 9 overwrites version 10.

### 16.1. PostgreSQL Conditional Version Check

```sql
INSERT INTO synced_records (
    external_id, payload, source_version
)
VALUES (
    'X', '{"state":"new"}', 10
)
ON CONFLICT (external_id)
DO UPDATE SET
    payload = EXCLUDED.payload,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > synced_records.source_version
RETURNING external_id, source_version;
```

If the incoming version is less than or equal to the stored version, no update happens and `RETURNING` emits nothing.

### 16.2. Compare-and-Set

Another pattern updates only when the stored version matches what the client last read:

```sql
UPDATE documents
SET payload = :new_payload,
    version = version + 1
WHERE document_id = :id
  AND version = :expected_version;
```

If affected rows equals 0, either the row changed concurrently or it does not exist. The application must distinguish those two cases via a query or explicit API logic.

### 16.3. Idempotency Keys

For retriable payment requests or events, enforce a unique idempotency key so replayed requests do not duplicate side effects. State UPSERTs by key are part of the design, though they do not automatically guard external non-database side effects.

---

## 17. Multi-Row UPSERT and Source Deduplication

A batch may contain:

```text
BK-01, quantity=10
BK-02, quantity=5
BK-01, quantity=12
```

Two source rows share SKU `BK-01`. Engines behave differently or raise errors depending on statement type. Never rely on input order to guess which row wins.

Before running UPSERT/MERGE, choose a deterministic policy:

- Pick the newest record by timestamp/sequence.
- Sum quantities if each row is a delta.
- Reject batches containing duplicate keys.
- Process individual events in a defined sequence.

PostgreSQL example picking the newest record:

```sql
WITH source_dedup AS (
    SELECT DISTINCT ON (sku)
        sku, product_name, quantity, received_at
    FROM incoming_inventory
    ORDER BY sku, received_at DESC, source_event_id DESC
)
INSERT INTO inventory (sku, product_name, quantity)
SELECT sku, product_name, quantity
FROM source_dedup
ON CONFLICT (sku)
DO UPDATE SET
    product_name = EXCLUDED.product_name,
    quantity = EXCLUDED.quantity;
```

The tie-breaker `source_event_id` keeps selection deterministic when `received_at` ties. Align keys and deduplication criteria with real upstream semantics.

### PostgreSQL MERGE and SQL Server/Oracle MERGE

All three can raise errors when multiple source rows match a single target row. Deduplicating the source before `MERGE` is a safe, predictable rule.

---

## 18. UPSERT Does Not Replace Transaction Design

A single UPSERT statement is atomic as a statement, yet a business workflow often spans:

1. Writing order status.
2. Decrementing inventory.
3. Recording a payment row.
4. Creating an outbox event.

When steps are separate statements, wrap them in a transaction so they succeed or roll back together.

### 18.1. Never Emit External Events Before COMMIT

If `OUTPUT`/`RETURNING` emits a row and the transaction subsequently rolls back, the application must not have already sent an email or called an external API for that row.

A transactional outbox design:

```text
BEGIN
  UPSERT business row
  INSERT outbox event
COMMIT
        │
        ▼
Worker reads committed events
        │
        ▼
Send message / call service
        │
        ▼
Mark event processed
```

The outbox row is written in the same transaction as business data. Workers read only committed events and handle retries idempotently.

### 18.2. RETURNING/OUTPUT Is Not a Commit Hook

It reports statement execution results, not confirmation that the enclosing transaction committed. Perform external side effects only after transaction commit succeeds.

---

## 19. Comprehensive Syntax Comparison

| Engine | Insert-if-new / Update-if-exists | No-op on conflict | Returning Rows |
| --- | --- | --- | --- |
| PostgreSQL | `ON CONFLICT DO UPDATE` | `DO NOTHING` | `RETURNING` |
| MySQL | `ON DUPLICATE KEY UPDATE` | No dedicated `DO NOTHING` branch; no-op update possible with careful affected-rows handling | Re-query / ID trick; no general DML `RETURNING` |
| SQL Server | `MERGE` or `UPDATE`/`INSERT` transaction | `WHEN MATCHED`/`NOT MATCHED` with conditions | `OUTPUT` |
| Oracle | `MERGE` | Omit unneeded branches or add conditions | `SQL%ROWCOUNT`; `RETURNING INTO` for standalone DML, not `MERGE` |
| SQLite | `ON CONFLICT DO UPDATE` | `DO NOTHING` | `RETURNING` |

### Referencing Proposed Incoming Values

| DBMS | How Incoming Data Is Referenced in Update Branch |
| --- | --- |
| PostgreSQL | `EXCLUDED.column` |
| MySQL | Row alias after `VALUES`, e.g., `incoming.column`; legacy `VALUES(column)` deprecated in 8.0.20 |
| SQL Server `MERGE` | Source alias, e.g., `source.column` |
| Oracle `MERGE` | Source alias, e.g., `s.column` |
| SQLite | `excluded.column` |

Never reuse a keyword like `EXCLUDED` across every engine blindly.

---

## 20. Selection Guidelines

| Requirement | Typical Choice |
| --- | --- |
| `INSERT` by unique key, `UPDATE` on collision | PostgreSQL `ON CONFLICT`; MySQL `ON DUPLICATE KEY`; SQLite `ON CONFLICT` |
| Reconcile source relation vs. target with multiple `INSERT`/`UPDATE`/`DELETE` branches | `MERGE` where supported and semantics fit |
| SQL Server returning action and old/new values | `OUTPUT` paired with `MERGE` or standalone DML |
| PostgreSQL returning rows after UPSERT | `RETURNING` |
| SQLite returning written rows | `RETURNING` (3.35.0+) |
| MySQL retrieving new ID | `AUTO_INCREMENT`/`LAST_INSERT_ID` per design, or re-query by unique key |
| Oracle total row count after `MERGE` | `SQL%ROWCOUNT` |
| Oracle returning values from standalone `INSERT`/`UPDATE`/`DELETE` | `RETURNING INTO` where supported |
| Emitting events after commit | Transactional outbox |
| Preventing stale version overwrites | Version condition in update branch |
| Handling batches with duplicate keys | Deduplicate or reject source beforehand |

---

## 21. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `SELECT` then `INSERT` without transaction/locks | Race conditions | Atomic UPSERT or proper locks/range locks |
| Missing `UNIQUE` constraint | Duplicate rows still appear | Add PK/`UNIQUE` on business key |
| Wrong conflict key | Updates wrong entity | Verify identity and unique index |
| Using PostgreSQL `EXCLUDED` in MySQL | Dialect syntax error | Use MySQL row alias (`incoming`) |
| Using `VALUES(column)` in modern MySQL | Deprecated | Use row alias syntax |
| Assuming MySQL has PostgreSQL-style conflict targets | Cannot isolate conflict to one unique key | Design unique indexes carefully and audit all conflicts |
| Running `MERGE` with duplicate source keys | Multiple source rows hit one target row, causing errors or bad state | Deduplicate source first |
| Assuming PostgreSQL `MERGE` always replaces `ON CONFLICT` | Different concurrent unique-conflict semantics | Prefer `ON CONFLICT` for simple atomic unique-key UPSERTs |
| Assuming SQL Server `MERGE` is lock-free safe | Races and unique errors under concurrency | Keep unique constraints, `HOLDLOCK`/transaction, or locked `UPDATE`-`INSERT` |
| Treating `OUTPUT` as proof of commit | Side effects fire even on rollback | Wait for commit; use an outbox |
| Assuming Oracle `MERGE` supports `RETURNING` | Syntax/capability error | Use `SQL%ROWCOUNT`, audit/re-query, or standalone DML `RETURNING INTO` |
| Using `SQL%ROWCOUNT` for per-action Oracle `MERGE` counts | Only gives total count | Use audit/staging or separate DML |
| Assuming `DO NOTHING RETURNING` returns existing rows | Zero rows inserted → 0 rows returned | `SELECT` by unique key if existing row is needed |
| Using SQLite `REPLACE` as `ON CONFLICT DO UPDATE` | Deletes then inserts, breaking FKs/triggers/rowid | Use `ON CONFLICT DO UPDATE` |
| Relying rigidly on MySQL affected row counts | Client flags and no-op updates change counts | Use explicit app logic/`SELECT` or strict driver contracts |
| Unconditional version updates | Stale versions overwrite newer ones | Compare version/sequence numbers |
| Batch UPSERT without deduplication | One key appears multiple times in source | Pick latest, aggregate, or reject |
| Ignoring empty source datasets | Broken queries or accidental deletes | Define empty-input semantics |
| Ignoring trigger edits with `RETURNING` | Returned image misses trigger side effects | Verify trigger timing/DBMS and re-query if needed |
| Sending emails from `OUTPUT`/`RETURNING` before commit | Notifications sent for rolled-back changes | Transactional outbox |
| Testing with only one client | Race conditions stay hidden | Run concurrent multi-session tests |
| Not checking engine version | `RETURNING`/`MERGE` syntax unsupported | Pin and test target DBMS versions |

---

## 22. Practice Exercises

Exercises 1–8 use PostgreSQL and the lab table from Section 4. Remaining exercises test cross-dialect translation. Predict the exact action and `RETURNING`/`OUTPUT` row count before checking the solutions.

### Exercise 1. PostgreSQL UPSERT

`lab_inventory_406` already has `BK-01` with quantity 10. Write an `INSERT` with quantity 25 using `ON CONFLICT (sku) DO UPDATE`, returning `sku` and `quantity`.

### Exercise 2. EXCLUDED

In PostgreSQL `DO UPDATE`, what two values do `EXCLUDED.quantity` and `lab_inventory_406.quantity` represent?

### Exercise 3. DO NOTHING RETURNING

If `BK-01` already exists and `INSERT` uses `ON CONFLICT DO NOTHING RETURNING sku`, how many rows return? Why doesn't it return the existing row?

### Exercise 4. Version Gate

Write a PostgreSQL condition that updates only when `EXCLUDED.version` is greater than the existing version. If the condition is false, does `RETURNING` emit a row?

### Exercise 5. Atomic Increment

Write a PostgreSQL UPSERT adding incoming `quantity` onto existing `quantity`. Why is this safer than reading `quantity` with `SELECT` and adding in the application?

### Exercise 6. MERGE Source Duplicates

A source has two rows for SKU `BK-01` and the target has one row for `BK-01`. Why must you deduplicate before `MERGE`? Name one selection criterion.

### Exercise 7. PostgreSQL Versions

Which PostgreSQL version introduced `MERGE`? Which introduced `MERGE RETURNING`? Why must you check target versions?

### Exercise 8. MERGE vs. ON CONFLICT

An API only needs to insert by unique key and update a few columns on collision. Which PostgreSQL construct should you choose and why?

### Exercise 9. MySQL Row Alias

Write a MySQL 8.0.19+ `INSERT ... ON DUPLICATE KEY UPDATE` using row alias `incoming` to update `quantity`. Why should `VALUES(quantity)` be avoided in MySQL 8.0.20+?

### Exercise 10. MySQL Affected Rows

State the typical affected row counts for `INSERT`, changed `UPDATE`, and unchanged `UPDATE` in `ON DUPLICATE KEY UPDATE`. Which client flag alters the no-op count?

### Exercise 11. Multiple Unique Keys in MySQL

A table has `UNIQUE(email)` and `UNIQUE(external_id)`. Why must you be cautious with `ON DUPLICATE KEY UPDATE`? Does MySQL support an explicit conflict target like PostgreSQL?

### Exercise 12. SQL Server OUTPUT

Write an `UPDATE` increasing `quantity` by 5 and `OUTPUT` `sku`, old `quantity` from `deleted`, and new `quantity` from `inserted`.

### Exercise 13. SQL Server MERGE

Write a `MERGE` with a source row `BK-01` quantity 20: `UPDATE` when matched, `INSERT` when not matched, and `OUTPUT $action`.

### Exercise 14. SQL Server Source Duplicates

What happens if multiple source rows match the same target row for `UPDATE` in `MERGE`? What must you do beforehand?

### Exercise 15. SQL Server Concurrency

Explain the role of `HOLDLOCK` in `MERGE` UPSERTs and why a unique constraint is still mandatory.

### Exercise 16. SQL Server OUTPUT Rollback

Why shouldn't an application send an email immediately upon receiving an `OUTPUT` row from a statement inside a transaction?

### Exercise 17. SQL Server UPDATE-INSERT

Explain the roles of `UPDLOCK`, `SERIALIZABLE`, `@@ROWCOUNT`, and a unique index in the `UPDATE`-then-`INSERT` pattern.

### Exercise 18. Oracle MERGE

Write an Oracle `MERGE` updating `quantity` when matched and inserting when not matched.

### Exercise 19. Oracle RETURNING

Does Oracle `MERGE` support `RETURNING INTO` like standalone `INSERT`/`UPDATE`? If you only need total rows affected by `MERGE`, what should you check?

### Exercise 20. Oracle ORA-30926

What commonly causes `ORA-30926` in `MERGE` and how do you fix the source?

### Exercise 21. SQLite UPSERT

Write a SQLite `INSERT ... ON CONFLICT(sku) DO UPDATE` using `excluded.quantity` and `RETURNING sku, quantity`. State the minimum SQLite version for `RETURNING`.

### Exercise 22. SQLite REPLACE

Why is `REPLACE` not equivalent to `ON CONFLICT DO UPDATE`? Name at least two potential side effects.

### Exercise 23. MySQL ID Retrieval

Describe the `LAST_INSERT_ID(id)` trick in the duplicate update branch and one limitation of it.

### Exercise 24. Batch Deduplication

A batch contains `BK-01` twice with different timestamps. State two valid handling policies and explain why you should not rely on arbitrary input order.

### Exercise 25. Outbox

Design a flow that UPSERTs an order and writes an outbox event in the same transaction. When should the worker dispatch the event?

### Exercise 26. Comparing Row-Returning Mechanisms

Create a table listing what PostgreSQL `RETURNING`, SQL Server `OUTPUT`, Oracle `SQL%ROWCOUNT`/`RETURNING INTO`, and MySQL re-query/ID tricks can return.

### Exercise 27. Concurrency Test

Propose a test where two sessions simultaneously UPSERT a nonexistent SKU. Which invariants and outcomes must be verified?

---

## 23. Suggested Solutions

### Exercise 1

```sql
INSERT INTO lab_inventory_406 (sku, product_name, quantity)
VALUES ('BK-01', 'Notebook', 25)
ON CONFLICT (sku)
DO UPDATE SET quantity = EXCLUDED.quantity
RETURNING sku, quantity;
```

If `BK-01` exists, returns one row with quantity 25.

### Exercise 2

`EXCLUDED.quantity` is the value from the proposed `INSERT` row that hit a conflict; `lab_inventory_406.quantity` is the current value already stored in the target row.

### Exercise 3

Returns **0 rows**. `DO NOTHING` performs no `INSERT`, and `RETURNING` does not read pre-existing untouched rows.

### Exercise 4

```sql
ON CONFLICT (sku)
DO UPDATE SET
    quantity = EXCLUDED.quantity,
    version = EXCLUDED.version
WHERE EXCLUDED.version > lab_inventory_406.version
RETURNING sku, version;
```

If the condition evaluates to false, the row is not updated and does not appear in `RETURNING`.

### Exercise 5

```sql
INSERT INTO lab_inventory_406 (sku, product_name, quantity)
VALUES ('BK-01', 'Notebook', 5)
ON CONFLICT (sku)
DO UPDATE SET
    quantity = lab_inventory_406.quantity + EXCLUDED.quantity
RETURNING sku, quantity;
```

The addition executes atomically inside the database under statement locking, preventing client read-modify-write races from overwriting concurrent increments.

### Exercise 6

Multiple source rows matching the same target row cause `MERGE` to fail with a cardinality/unstable-source error or yield nondeterministic results. Deduplicate by key first—for example, picking the newest `received_at` with an event ID tie-breaker.

### Exercise 7

PostgreSQL added `MERGE` in **v15** and `MERGE ... RETURNING` in **v17**. The target version determines parser/feature support; code targeting v15/v16 cannot assume `MERGE ... RETURNING` works.

### Exercise 8

Choose **`INSERT ... ON CONFLICT DO UPDATE`**. It targets unique-key UPSERTs directly and includes atomic concurrent unique-conflict handling built for that exact case. `MERGE` is meant for multi-branch source-to-target reconciliation.

### Exercise 9

```sql
INSERT INTO inventory (sku, quantity)
VALUES ('BK-01', 25) AS incoming
ON DUPLICATE KEY UPDATE
    quantity = incoming.quantity;
```

`VALUES(column)` was deprecated in MySQL 8.0.20; row aliases are the modern syntax for referencing the incoming row.

### Exercise 10

Normally: `1` for insert, `2` for update with changes, `0` for update with no value changes. The `CLIENT_FOUND_ROWS` flag changes the no-op report to `1`. Check both driver and connection settings.

### Exercise 11

MySQL triggers the duplicate branch on *any* `PRIMARY KEY` or `UNIQUE KEY` collision; there is no explicit conflict target like PostgreSQL. If multiple unique keys match different rows, behavior can diverge from intent. Design keys cleanly and avoid ambiguous multi-key conflicts.

### Exercise 12

```sql
UPDATE dbo.Inventory
SET quantity = quantity + 5
OUTPUT
    inserted.sku,
    deleted.quantity AS old_quantity,
    inserted.quantity AS new_quantity
WHERE sku = N'BK-01';
```

### Exercise 13

```sql
MERGE dbo.Inventory AS target
USING (VALUES (N'BK-01', 20))
    AS source(sku, quantity)
ON target.sku = source.sku
WHEN MATCHED THEN
    UPDATE SET quantity = source.quantity
WHEN NOT MATCHED BY TARGET THEN
    INSERT (sku, quantity)
    VALUES (source.sku, source.quantity)
OUTPUT $action, inserted.sku, deleted.quantity, inserted.quantity;
```

Real tables must include all required `NOT NULL` columns such as `product_name` per schema.

### Exercise 14

SQL Server raises an error if multiple source rows attempt to update the same target row in a single `MERGE`. Deduplicate or aggregate the source so each target key maps to at most one source row.

### Exercise 15

`HOLDLOCK` applies `SERIALIZABLE` semantics to the target for that statement, protecting the key range when no row exists yet. A unique constraint remains mandatory as the final data integrity guard and identity enforcer; locks do not replace constraints.

### Exercise 16

`OUTPUT` can emit rows before the enclosing transaction commits; the statement or transaction may still roll back afterward. Sending email is an external side effect that cannot roll back. Write to an outbox inside the transaction and dispatch only after commit.

### Exercise 17

`UPDLOCK` acquires an update lock when searching for the row; `SERIALIZABLE` holds range locks to guard absent keys; `@@ROWCOUNT` detects whether `UPDATE` matched a row; the unique index prevents duplicate key insertion.

### Exercise 18

```sql
MERGE INTO inventory t
USING (
    SELECT 'BK-01' AS sku, 20 AS quantity
    FROM dual
) s
ON (t.sku = s.sku)
WHEN MATCHED THEN
    UPDATE SET t.quantity = s.quantity
WHEN NOT MATCHED THEN
    INSERT (sku, quantity)
    VALUES (s.sku, s.quantity);
```

### Exercise 19

Oracle `MERGE` has no row-by-row `RETURNING INTO` clause like standalone DML. Use `SQL%ROWCOUNT` for total affected rows; if per-row details are needed, use audit tables, re-querying, staging, or separate DML statements.

### Exercise 20

Multiple source rows matching the same target row for update prevent Oracle from obtaining a stable source set, raising `ORA-30926`. Deduplicate or aggregate the source so each target key matches at most one source row.

### Exercise 21

```sql
INSERT INTO inventory (sku, quantity)
VALUES ('BK-01', 25)
ON CONFLICT(sku)
DO UPDATE SET quantity = excluded.quantity
RETURNING sku, quantity;
```

SQLite added `RETURNING` in **3.35.0** and UPSERT in 3.24.0.

### Exercise 22

`REPLACE` deletes conflicting rows and inserts new ones. This can trigger foreign key cascades/errors, fire `DELETE`+`INSERT` triggers, change `rowid`/identity values, and overwrite omitted columns with defaults. `ON CONFLICT DO UPDATE` updates the existing row in place.

### Exercise 23

```sql
INSERT INTO customer (external_key, display_name)
VALUES ('EXT-101', 'An') AS incoming
ON DUPLICATE KEY UPDATE
    id = LAST_INSERT_ID(id),
    display_name = incoming.display_name;

SELECT LAST_INSERT_ID();
```

It sets the session's `LAST_INSERT_ID` to the existing row's ID when the duplicate branch runs. Watch out for connection pooling and multi-row behavior; it is not a full-row `RETURNING` substitute.

### Exercise 24

Pick the latest record by timestamp with an event ID tie-breaker, or sum quantities if rows represent deltas. Never rely on input order because batching and order can shift across runs and DBMSs do not guarantee execution order as a business contract.

### Exercise 25

Inside one transaction: UPSERT the order; `INSERT` an outbox event with an event ID / idempotency key; `COMMIT`. The worker reads only committed events, dispatches the message with safe retries, and marks it processed. Never publish prior to commit.

### Exercise 26

| Mechanism | Returned Information |
| --- | --- |
| PostgreSQL `RETURNING` | Selected columns of `INSERT`/`UPDATE`/`DELETE` rows; `MERGE RETURNING` since v17 |
| SQL Server `OUTPUT` | `inserted`/`deleted` row images and `$action` in `MERGE` |
| Oracle `SQL%ROWCOUNT` | Total affected row count; `RETURNING INTO` for standalone DML |
| MySQL | Affected row counts and ID trick/re-query; no general DML `RETURNING` in MySQL 8.0/8.4 |

### Exercise 27

Run two connections executing the same UPSERT for a nonexistent SKU concurrently using a barrier. Verify:
- Exactly one row exists for that SKU afterward (unique constraint holds).
- No increments are lost if using delta addition.
- Newer versions are never overwritten by older versions.
- Transaction successes/failures are handled and retried properly.
- External side effects do not fire twice for the same idempotency key.
- Monitor deadlocks, blocking, and wait times.

---

## 24. Safe Implementation Checklist for UPSERT/MERGE

Before shipping, confirm:

1. **Identity:** which unique key identifies a business row?
2. **Source cardinality:** at most one source row per key, or deduplicated beforehand?
3. **Update policy:** replace, increment, update-if-newer, ignore, or compare-and-set?
4. **NULL semantics:** does `NULL` mean clear, skip, or error?
5. **Atomicity:** single statement or multi-step transaction?
6. **Concurrency:** how are two sessions writing the same key coordinated?
7. **Returned data:** do callers need keys, new values, old values, action names, or just row counts?
8. **Versioning:** are stale writes and duplicate events rejected?
9. **Side effects:** is a transactional outbox used for post-commit dispatch?
10. **DBMS/version:** do the syntax and features exist on the deployed engine version?
11. **Performance:** is the source deduplicated/indexed, and do locks cause excessive contention?
12. **Observability:** how are actions, row counts, conflicts/retries, and errors logged?

## 25. Summary

UPSERT, `MERGE`, `RETURNING`, and `OUTPUT` handle distinct parts of a data write pipeline:

- **UPSERT** fits unique-key writes: PostgreSQL and SQLite use `ON CONFLICT`; MySQL uses `ON DUPLICATE KEY UPDATE`.
- **MERGE** fits multi-branch source-to-target reconciliation (`INSERT`/`UPDATE`/`DELETE`). PostgreSQL added it in v15; SQL Server and Oracle use their own dialects.
- **RETURNING** returns affected row columns in PostgreSQL and SQLite; MySQL has no general DML `RETURNING` in the versions covered.
- **OUTPUT** in SQL Server returns `$action` and `inserted`/`deleted` row images; Oracle uses `SQL%ROWCOUNT` or `RETURNING INTO` on standalone DML.
- **Unique constraints, source deduplication, transactions, and concurrency control** remain the foundation of data integrity.
- **Never treat `RETURNING`/`OUTPUT` as proof of `COMMIT`**; dispatch external side effects via a transactional outbox after commit.

When porting SQL across engines, preserve the business contract first: which key identifies rows, how conflicts update, how duplicate batch rows resolve, and what results the app needs back. Only then select the UPSERT/`MERGE` and `RETURNING`/`OUTPUT` syntax matching your target DBMS and version.
