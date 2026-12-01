# Atomic UPSERT and DBMS Syntax Dependencies

In database applications, a common operation is **creating a record if it does not exist, or updating it if it already exists**. This pattern is commonly called UPSERT, a portmanteau of `UPDATE` and `INSERT`.

For example, a product synchronization service receives data from an external system. If the SKU is not yet in the `Product` table, the service must insert a new row. If that SKU already exists, it must update the name and price. When only one process writes data, checking first and deciding between INSERT or UPDATE seems straightforward. However, when multiple transactions run concurrently, that approach can create a race condition.

Atomic UPSERT lets the DBMS handle contention between INSERT and UPDATE in a single SQL operation using the engine's mechanisms. Yet syntax and several rules differ across PostgreSQL, MySQL, SQLite, SQL Server, and Oracle. Using it properly requires understanding uniqueness constraints, the scope of atomicity, and each syntax's limitations.

## 1. Why Is Atomic UPSERT Needed?

Suppose the `Product` table has a `sku` column for the product code. The application must ensure each SKU has only one row.

A naive implementation is:

```sql
SELECT product_id
FROM Product
WHERE sku = 'SKU-100';

-- If not found:
INSERT INTO Product (sku, name, price)
VALUES ('SKU-100', 'Keyboard', 500000);

-- If found:
UPDATE Product
SET name = 'Keyboard', price = 500000
WHERE sku = 'SKU-100';
```

The problem lies between the `SELECT` step and the write step. Two transactions A and B can both check when the SKU does not exist yet:

```text
Transaction A                    Transaction B
     |                                 |
     | SELECT SKU-100                  |
     | not found                       |
     |                                 | SELECT SKU-100
     |                                 | not found
     | INSERT SKU-100                  |
     | succeeds                        |
     |                                 | INSERT SKU-100
     |                                 | UNIQUE key collision
```

This is a check-then-act race condition. Without a uniqueness constraint, both transactions can create two rows with the same SKU. With a `UNIQUE` constraint, data is protected, yet one transaction receives a duplicate-key error instead of automatically switching to UPDATE.

Atomic UPSERT moves the INSERT-or-UPDATE decision into a single statement that the DBMS coordinates with its constraint and locking mechanisms. Competing transactions targeting the same unique key are coordinated by the DBMS; one operation inserts the row, while the other updates the newly created row or receives a conflict outcome depending on syntax and DBMS.

## 2. UNIQUE Constraints Are the Foundation of UPSERT

UPSERT needs a criterion to determine whether two records represent the same entity. That criterion is usually a primary key (`PRIMARY KEY`) or a uniqueness constraint (`UNIQUE`).

Example:

```sql
CREATE TABLE Product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    CONSTRAINT uq_product_sku UNIQUE (sku)
);
```

In this example, `sku` is the business key. The DBMS rejects creating two rows with the same SKU. If multiple tenants can share the same SKU, the business key may need to include the tenant:

```sql
UNIQUE (tenant_id, sku)
```

This matters because the UPSERT statement must target the exact constraint representing record identity. Using a non-unique column by mistake allows two transactions to still create two rows. If a table has multiple unique constraints, an input value might collide with a different row via an unexpected constraint.

### UNIQUE and NULL

Do not assume every DBMS treats `NULL` in a unique key the same way. PostgreSQL, MySQL, and SQLite normally allow multiple rows with `NULL` in a unique column; SQL Server has different unique index rules; Oracle also has its own null-handling rules. For mandatory business keys, declaring `NOT NULL` avoids these differences.

If uniqueness applies only to a subset of rows, such as records that are not soft-deleted, you may need a partial unique index or filtered unique index. Syntax and conflict-target inference depend on the DBMS.

## 3. What Does Atomic UPSERT Mean?

An atomic UPSERT statement combines conflict detection and the corresponding action into one SQL operation. The DBMS uses the unique index/constraint together with its concurrency control to decide whether a row is inserted or updated.

Atomicity here means the statement's write operation leaves no half-finished state: if the statement fails under DBMS transaction rules, the statement's changes are handled as a unit. It does not mean an entire business workflow involving API calls, sending emails, publishing messages, and updating multiple systems becomes a single atomic transaction.

UPSERT also does not automatically enforce all business rules. For instance, a statement updating a row by SKU does not automatically enforce "total quantity across all warehouses must not exceed a limit." Rules spanning multiple rows still require appropriate constraints, isolation levels, locks, or transaction design.

### How Does UPSERT Differ from MERGE?

`UPSERT` is typically the term for insert-or-update behavior. There is no single UPSERT syntax usable verbatim across all DBMSs. Many engines have dedicated syntax such as `ON CONFLICT`, `ON DUPLICATE KEY UPDATE`, or `MERGE`.

`MERGE` is a statement that joins source data with target data and performs actions when matched or not matched. It can support UPDATE, INSERT, and in some DBMSs DELETE. `MERGE` is more flexible for multi-row synchronization, but you should not assume every `MERGE` implementation provides the same concurrency guarantees or identical behavior as specialized UPSERT syntax.

## 4. PostgreSQL: INSERT ... ON CONFLICT

PostgreSQL supports `INSERT ... ON CONFLICT` to handle conflicts on a unique constraint or unique index.

### 4.1. ON CONFLICT DO UPDATE

Example updating a product by SKU:

```sql
INSERT INTO product (sku, name, price)
VALUES ('SKU-100', 'Keyboard', 500000)
ON CONFLICT (sku)
DO UPDATE SET
    name = EXCLUDED.name,
    price = EXCLUDED.price;
```

Explanation:

- `ON CONFLICT (sku)` specifies the unique key used to detect conflicts.
- `DO UPDATE` requests updating the conflicting existing row.
- `EXCLUDED` represents the row proposed for insertion that was excluded due to the conflict.
- `product.name` or `product.price` refers to existing values in the target row; `EXCLUDED.name` and `EXCLUDED.price` are the new values from the INSERT statement.

If the SKU does not exist yet, the DBMS inserts the row. If the SKU already exists, the DBMS updates that row. PostgreSQL guarantees an atomic insert-or-update outcome for this operation, even when concurrent transactions compete on the same unique key.

### 4.2. ON CONFLICT DO NOTHING

If the record already exists and the application does not need to update it, conflicts can be ignored:

```sql
INSERT INTO product (sku, name, price)
VALUES ('SKU-100', 'Keyboard', 500000)
ON CONFLICT (sku) DO NOTHING;
```

This is useful for idempotent creation such as "ensure record exists." However, `DO NOTHING` does not return the existing row via `RETURNING`; if the application needs the ID of the existing record, it needs an additional query or an SQL pattern tailored to that requirement.

### 4.3. RETURNING and Conditional Updates

PostgreSQL supports `RETURNING` to retrieve inserted or updated row data:

```sql
INSERT INTO product (sku, name, price)
VALUES ('SKU-100', 'Keyboard', 500000)
ON CONFLICT (sku)
DO UPDATE SET
    name = EXCLUDED.name,
    price = EXCLUDED.price
RETURNING product_id, sku, name, price;
```

A `WHERE` clause can be added to `DO UPDATE` to update only when a condition holds:

```sql
INSERT INTO product (sku, name, price, source_version)
VALUES ('SKU-100', 'Keyboard', 500000, 12)
ON CONFLICT (sku)
DO UPDATE SET
    name = EXCLUDED.name,
    price = EXCLUDED.price,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > product.source_version;
```

This example prevents overwriting newer data with an older sync message. If the `WHERE` condition is false, the conflicting row is not updated and does not appear in the update branch's `RETURNING` output.

### 4.4. Conflict Target and Unique Indexes

The conflict target can specify columns or expressions of a unique index. With a partial unique index, the index predicate may need to be stated so PostgreSQL infers the right index:

```sql
CREATE UNIQUE INDEX uq_active_product_sku
ON product (sku)
WHERE deleted_at IS NULL;

INSERT INTO product (sku, name, deleted_at)
VALUES ('SKU-100', 'Keyboard', NULL)
ON CONFLICT (sku) WHERE deleted_at IS NULL
DO UPDATE SET name = EXCLUDED.name;
```

When using `ON CONFLICT DO UPDATE`, PostgreSQL does not allow a single statement to affect/update the same target row multiple times. If source data contains two rows with the same conflict key, the statement can fail with a cardinality violation. For multi-row UPSERT, deduplicate or merge source rows before sending them into the statement.

PostgreSQL also has a `MERGE` statement, yet `MERGE` and `INSERT ... ON CONFLICT` cannot be treated as fully interchangeable syntaxes. When the specific goal is unique-key insert-or-update requiring atomic insert/update under contention, `ON CONFLICT` is usually the more direct choice.

## 5. MySQL: INSERT ... ON DUPLICATE KEY UPDATE

MySQL uses `ON DUPLICATE KEY UPDATE`:

```sql
INSERT INTO product (sku, name, price)
VALUES ('SKU-100', 'Keyboard', 500000)
AS incoming
ON DUPLICATE KEY UPDATE
    name = incoming.name,
    price = incoming.price;
```

In MySQL 8.0.19 and later, an alias for the proposed row can be declared after the `VALUES` list and referenced in the UPDATE branch. This syntax cleanly references incoming values.

In older versions, examples commonly used the `VALUES(column)` function:

```sql
INSERT INTO product (sku, name, price)
VALUES ('SKU-100', 'Keyboard', 500000)
ON DUPLICATE KEY UPDATE
    name = VALUES(name),
    price = VALUES(price);
```

In MySQL, `VALUES(column)` in this context has been deprecated since MySQL 8.0.20. For new code on supported versions, use row aliases according to version documentation. MariaDB has its own syntax history and support; do not assume all MariaDB and MySQL versions share the same status for aliases or `VALUES()`.

### 5.1. Key Difference: No Conflict Target Specification

Unlike PostgreSQL, MySQL's `ON DUPLICATE KEY UPDATE` does not accept a column list as a conflict target. The UPDATE branch triggers whenever the INSERT violates any `PRIMARY KEY` or `UNIQUE` key.

This is especially important if a table has multiple unique indexes. An input row could match row A on `sku` while matching row B on `external_id`. In that case, MySQL can update the row identified by whichever unique key collided; such designs easily cause surprising results. MySQL documentation advises caution on tables with multiple unique indexes when using this syntax.

If business rules only intend to upsert by `sku`, ensure the unique key design and inputs cannot produce unintended cross-key collisions. You cannot write `ON DUPLICATE KEY UPDATE` to specify "only when `sku` collides" as in PostgreSQL's conflict target.

### 5.2. Affected Row Count

MySQL's affected-rows count differs by execution branch and client options:

- Row inserted: typically 1.
- Existing row updated: typically 2.
- UPDATE branch reassigns current values without changing anything: typically 0; may report 1 if the client enables `CLIENT_FOUND_ROWS`.

Therefore, do not use affected rows as a universal rule of thumb assuming "1 means insert, 2 means update" when drivers or client settings can alter semantics. If exact business status is needed, design a returning query or inspect results according to the DBMS/driver.

## 6. SQLite: INSERT ... ON CONFLICT

SQLite supports UPSERT with syntax close to PostgreSQL:

```sql
INSERT INTO product (sku, name, price)
VALUES ('SKU-100', 'Keyboard', 500000)
ON CONFLICT (sku)
DO UPDATE SET
    name = excluded.name,
    price = excluded.price;
```

`excluded` represents the row proposed for insertion. `DO NOTHING` can be used if you only want to skip duplicate records.

SQLite UPSERT triggers on conflicts against a `PRIMARY KEY`, `UNIQUE` constraint, or unique index. It is not a handler for all constraint failures: `NOT NULL`, `CHECK`, or foreign key errors do not automatically route to the UPSERT branch in the same way.

SQLite allows multiple `ON CONFLICT` clauses in newer versions, though exact syntax and capabilities depend on the SQLite version embedded in the application. Verify the actual runtime version, especially for mobile or desktop applications bundling SQLite.

## 7. SQL Server: MERGE and the UPDATE-then-INSERT Pattern

SQL Server lacks PostgreSQL-style `INSERT ... ON CONFLICT` syntax. Two common approaches are `MERGE` or combining `UPDATE` and `INSERT` inside a transaction with appropriate locking.

### 7.1. Using MERGE

Example:

```sql
MERGE dbo.Product WITH (HOLDLOCK) AS target
USING (VALUES ('SKU-100', 'Keyboard', 500000))
    AS source (sku, name, price)
ON target.sku = source.sku
WHEN MATCHED THEN
    UPDATE SET
        name = source.name,
        price = source.price
WHEN NOT MATCHED BY TARGET THEN
    INSERT (sku, name, price)
    VALUES (source.sku, source.name, source.price);
```

`MERGE` compares source to target using the `ON` condition. If matched, `WHEN MATCHED` executes; if no corresponding target row exists, `WHEN NOT MATCHED BY TARGET` can insert the row.

In the example, `HOLDLOCK` on the target requests `SERIALIZABLE`-equivalent locking semantics for that reference, protecting the key range and reducing race conditions when two sessions simultaneously see no SKU and attempt to insert. However, `MERGE` has many subtleties regarding triggers, duplicate sources, concurrent actions, and SQL Server versions. Test under your workload and read the version-specific documentation.

If the source contains multiple rows matching the same target row, SQL Server can raise an error because one target row cannot be updated multiple times within a single `MERGE` statement. Deduplicate source keys beforehand.

### 7.2. Using UPDATE then INSERT in a Transaction

For a simple single-key upsert, an often easier-to-control pattern is UPDATE first, and INSERT if no row was affected. The critical requirement is that the transaction locks the search range so two transactions do not both pass the "not found" check.

```sql
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @updated int;

    UPDATE dbo.Product WITH (UPDLOCK, SERIALIZABLE)
    SET name = @name,
        price = @price
    WHERE sku = @sku;

    SET @updated = @@ROWCOUNT;

    IF @updated = 0
    BEGIN
        INSERT INTO dbo.Product (sku, name, price)
        VALUES (@sku, @name, @price);
    END;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
```

`UPDLOCK` acquires update locks while reading/locating the resource, while `SERIALIZABLE` protects the search range within the transaction. With an appropriate index on `sku`, the DBMS can protect the key range when the row does not exist yet. A `UNIQUE (sku)` constraint is still necessary as the final data guardrail.

Without a suitable index, the lock range can widen and reduce concurrency. Also note that this pattern must be tested with actual isolation, indexes, triggers, and execution plans. `@@ROWCOUNT` must be captured immediately after the UPDATE because subsequent statements overwrite it.

### 7.3. Choosing MERGE vs. UPDATE/INSERT

`MERGE` fits synchronizing a source dataset with multiple action branches based on match status. For a single-row upsert, an UPDATE/INSERT pattern inside a transaction with explicit locking can be easier to understand and control. Do not pick `MERGE` solely because the keyword sounds expressive; consider concurrency, triggers, duplicate sources, SQL Server version, and testability.

## 8. Oracle: MERGE INTO

Oracle supports `MERGE` to combine source data with a target table:

```sql
MERGE INTO product target
USING (
    SELECT :sku AS sku,
           :name AS name,
           :price AS price
    FROM dual
) source
ON (target.sku = source.sku)
WHEN MATCHED THEN
    UPDATE SET
        target.name = source.name,
        target.price = source.price
WHEN NOT MATCHED THEN
    INSERT (sku, name, price)
    VALUES (source.sku, source.name, source.price);
```

`:sku`, `:name`, and `:price` are bind variables supplied by the driver. `dual` is a special table commonly used in Oracle to construct a single-row source from bind values.

Oracle `MERGE` has specific rules:

- The `ON` condition determines which target row matches the source.
- A single `MERGE` statement cannot update the same target row multiple times. Duplicate keys in the source can trigger errors such as `ORA-30926` in unstable cases.
- Columns referenced in the `ON` condition have restrictions if modified in the UPDATE branch; check Oracle syntax documentation when modifying match keys.
- `MERGE` is a single DML statement, yet concurrent transactions can still hit unique constraint conflicts if two sessions both observe no existing row and attempt to insert. Unique constraints and error handling/retries remain important.

Do not copy Oracle `MERGE` syntax verbatim to SQL Server or vice versa simply by changing table names. Alias details, bind syntax, hints, predicates, and action clauses are DBMS-specific.

## 9. Comparing Syntax and Differences

| DBMS | Common syntax | Selecting conflict key | Input row values in UPDATE branch |
|---|---|---|---|
| PostgreSQL | `INSERT ... ON CONFLICT ... DO UPDATE/NOTHING` | Can specify columns/index or constraint | `EXCLUDED.column` |
| MySQL | `INSERT ... ON DUPLICATE KEY UPDATE` | No conflict target specified; any violated PRIMARY/UNIQUE key can trigger | Row alias in newer versions; `VALUES(column)` in older code (deprecated as of 8.0.20) |
| SQLite | `INSERT ... ON CONFLICT ... DO UPDATE/NOTHING` | Specify columns or unique index target | `excluded.column` |
| SQL Server | `MERGE` or UPDATE/INSERT in a transaction | `ON` condition of MERGE or locked UPDATE predicate | Source alias such as `source.column` |
| Oracle | `MERGE INTO ... USING ... ON ...` | `ON` condition | Source alias such as `source.column` |

Key points when porting applications across DBMSs:

- Conflict target syntax differs. MySQL does not let you pick a specific unique key in `ON DUPLICATE KEY UPDATE`.
- Aliases for proposed values differ: `EXCLUDED`, `excluded`, source aliases, or version-specific expressions.
- Mechanisms for returning inserted/updated IDs or rows (`RETURNING`, `OUTPUT`, `RETURNING INTO`, or follow-up queries) differ.
- Affected row counts and how drivers report them can differ.
- Behavior with multiple duplicate-key source rows differs across DBMSs.
- Isolation levels, range locking, triggers, and concurrency errors are not standardized merely by calling it UPSERT.

## 10. Multi-Row UPSERT and Duplicate Keys in Source Data

UPSERT is often used to ingest a batch of records:

```sql
INSERT INTO product (sku, name, price)
VALUES
    ('SKU-100', 'Keyboard', 500000),
    ('SKU-200', 'Mouse', 250000),
    ('SKU-300', 'Monitor', 3000000)
-- conflict handling clause depends on DBMS
;
```

Before sending a batch, decide what happens if the source contains the same key multiple times—for instance, two rows both having `sku = 'SKU-100'` with different prices. The application must decide whether to keep the latest record, aggregate values, reject the batch, or sort by timestamp.

Never let accidental ordering of source data dictate business results. PostgreSQL can throw a cardinality violation if one `ON CONFLICT DO UPDATE` statement attempts to modify the same target row multiple times. SQL Server `MERGE` can similarly fail if multiple source rows match one target row. Other DBMSs have their own handling rules.

A safe approach is normalizing the source first:

1. Validate that business keys are non-empty.
2. Group by the unique key.
3. Apply a clear precedence rule, such as highest timestamp or highest version.
4. Reject cases where two records have the same version but conflicting content if business rules forbid it.
5. Pass at most one row per key into the UPSERT.

## 11. UPSERT, Idempotency, and Overwrite Policies

An UPSERT statement can be atomic without necessarily being idempotent.

Example:

```sql
-- Assigning an absolute value: resending the same payload usually yields the same final state.
INSERT INTO inventory (sku, quantity)
VALUES ('SKU-100', 10)
ON CONFLICT (sku)
DO UPDATE SET quantity = EXCLUDED.quantity;
```

If the same payload is sent again, the quantity remains 10. This is typical for state synchronization.

Conversely:

```sql
-- Adding to quantity: resending the payload can double-count.
INSERT INTO inventory (sku, quantity)
VALUES ('SKU-100', 10)
ON CONFLICT (sku)
DO UPDATE SET quantity = inventory.quantity + EXCLUDED.quantity;
```

If a request times out after the DB commits and the application retries, the quantity increases again. This is an addition, not idempotent by payload. If business rules require applying an event exactly once, store the event ID with a unique constraint and apply the update within the same transaction, or use an equivalent idempotency mechanism.

### Last Writer Wins and Stale Data

`DO UPDATE SET column = incoming.column` typically carries "last writer wins" semantics. This may be unsuitable if a sync pipeline receives out-of-order events. A version/timestamp guard may be needed:

```sql
INSERT INTO product (sku, name, source_version)
VALUES ('SKU-100', 'Keyboard', 12)
ON CONFLICT (sku)
DO UPDATE SET
    name = EXCLUDED.name,
    source_version = EXCLUDED.source_version
WHERE EXCLUDED.source_version > product.source_version;
```

The version policy must be clearly defined: whether versions increase monotonically per source or globally per entity, how concurrent writers are handled, and what happens when versions match but payloads differ.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| No unique constraint on business key | Two transactions can insert two duplicate rows | Create a PRIMARY KEY or UNIQUE index matching business scope |
| SELECT then INSERT without concurrency control | Race condition between check and write | Use appropriate UPSERT or proper transaction/locking |
| MySQL table has multiple unique keys assuming only one triggers | Can update the wrong row due to collision on another key | Redesign keys or check all unique constraints that may collide |
| Using `VALUES(column)` on newer MySQL without checking version | Deprecated syntax or warnings | Use row aliases per supported version |
| Using `MERGE` with duplicate keys in source | Error or unintended outcomes | Deduplicate and validate source before MERGE |
| Overwriting with new values without checking version | Overwrites newer data with stale payload | Use explicit version or timestamp conditions |
| Retrying non-idempotent additive updates | Accumulates data multiple times | Use event ID/unique constraint or idempotency design |
| Using UPSERT for multi-row rules | Can violate cross-row invariants | Use appropriate constraints, transactions, isolation, or locks |

## 13. Process for Choosing UPSERT Syntax

When implementing UPSERT, follow this sequence:

1. **Identify record identity:** choose the primary key or genuinely unique business key.
2. **Enforce constraints in the DBMS:** declare appropriate `PRIMARY KEY`, `UNIQUE`, and `NOT NULL`. Do not rely on application-layer checks as the sole barrier.
3. **Define duplicate handling policy:** ignore, overwrite, conditionally update by version, accumulate, or reject.
4. **Choose syntax for the DBMS:** PostgreSQL/SQLite `ON CONFLICT`, MySQL `ON DUPLICATE KEY UPDATE`, SQL Server/Oracle `MERGE`, or an engine-specific pattern.
5. **Determine required return values:** ID, new row, affected row count, or insert/update status.
6. **Validate batch data:** ensure each target key has at most one source row after normalization.
7. **Test under contention:** run concurrent transactions with identical and distinct keys; verify no duplicate records occur and overwrite policy works properly.
8. **Design retries:** classify unique conflicts, deadlocks, serialization failures, and connection errors; retry only retryable errors and ensure operations are idempotent.

Atomic UPSERT resolves contention between creation and update on a single unique key, yet correctness still begins with the business key model and DBMS constraints. When migrating across DBMSs, review conflict targets, input value aliases, return mechanisms, multi-row rules, and concurrency behavior. Choosing the right syntax for the running DBMS prevents race conditions while preserving the update policy required by the business.
