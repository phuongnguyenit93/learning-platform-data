# Distinguishing UPSERT from a SELECT Followed by INSERT or UPDATE Sequence

When an application wants to create a record if it does not exist yet, or update it if it already exists, an intuitive approach is reading first with `SELECT` and then deciding whether to run `INSERT` or `UPDATE`. That approach can work in a single thread, yet it easily introduces race conditions when multiple transactions run concurrently: two transactions can both read "not found" and both insert, or both read an old value and overwrite each other's updates.

**UPSERT** combines the insert intent and conflict handling into a single database operation. When built on an appropriate unique key and syntax supported by the DBMS, it allows the engine to coordinate inserting or updating at the point of conflict, eliminating the unprotected gap between check and write.

UPSERT is not a single standard SQL statement with identical syntax across all DBMSs. PostgreSQL, MySQL, SQLite, SQL Server, and Oracle use different mechanisms. You must understand semantics, unique constraints, behavior under contention, and product-specific differences before choosing an implementation.

## 1. The Insert-If-Absent, Update-If-Present Problem

Suppose an application syncs customers from a CRM system. Each customer has a unique external code `external_id`. When receiving data:

- If `external_id` is not yet in the table, create a new customer.
- If `external_id` already exists, update the display name and sync timestamp.

A simple table:

```sql
CREATE TABLE customer (
    customer_id  BIGINT PRIMARY KEY,
    external_id  VARCHAR(80) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    updated_at   TIMESTAMP NOT NULL
);
```

The critical element is that `external_id` has a `UNIQUE` constraint. This is the data rule ensuring each external ID maps to at most one customer. Without a uniqueness constraint, two transactions can still insert two rows with the same code, even if the application tries to check beforehand.

UPSERT typically relies on a primary key, unique constraint, or unique index to detect conflicts. It does not automatically infer that two rows are "the same customer" merely because some columns share values. The application and schema must explicitly define the identifying key.

## 2. How Does a SELECT-then-INSERT Sequence Have a Race Condition?

A common manual implementation:

```sql
SELECT customer_id
FROM customer
WHERE external_id = 'crm-17';

-- If not found:
INSERT INTO customer (
    customer_id, external_id, display_name, updated_at
)
VALUES (
    101, 'crm-17', 'Lan', CURRENT_TIMESTAMP
);
```

Between `SELECT` and `INSERT`, another transaction can modify the data. Two separate statements create an unprotected window where a decision relies on a read result.

### 2.1. Two Transactions Both See the Record Does Not Exist

Suppose `external_id = 'crm-17'` does not exist yet. T1 and T2 both run the logic above:

```text
Time ---------------------------------------------------->

T1: SELECT crm-17 -> no row
                         |
T2:                     SELECT crm-17 -> no row
                         |
T1:                     INSERT crm-17 -> succeeds
                         |
T2:                     INSERT crm-17 -> conflict
```

The outcome depends on the schema:

- Without a unique constraint, both `INSERT`s can succeed and create two customers for the same external ID. Data is duplicated.
- With a unique constraint, only one transaction can create that unique key. The other typically receives a duplicate key/unique violation error or must re-handle it per application strategy.

The unique constraint protects data correctness, yet a `SELECT`-then-`INSERT` sequence can still cause the second request to fail. The application needs to catch the right error type, re-read, or retry if business rules require "ensuring one record exists after the operation."

### 2.2. SELECT First Then UPDATE Can Also Overwrite Newer Data

If the row already exists, two transactions can read the same value and compute from it:

```text
Initial: stock = 10

T1: SELECT stock -> 10
T2: SELECT stock -> 10

T1: computes new stock = 10 - 2 = 8
T2: computes new stock = 10 - 3 = 7

T1: UPDATE stock = 8 -> COMMIT
T2: UPDATE stock = 7 -> COMMIT
```

The final result is 7. T1's deduction of 2 is overwritten; if business rules require both stock deductions to be reflected, the correct value is 5. This is a form of lost update caused by updating based on a previously read value.

An `UPDATE` computing directly against the current database value avoids this overwrite:

```sql
UPDATE inventory
SET stock = stock - 2
WHERE sku = 'A';
```

When multiple transactions update concurrently, the DBMS coordinates writes on the row and evaluates the expression against the appropriate version per its mechanism. If business rules require a condition such as `stock >= quantity`, put the condition directly into the statement and check the updated row count:

```sql
UPDATE inventory
SET stock = stock - :quantity
WHERE sku = :sku
  AND stock >= :quantity;
```

If zero rows are updated, the application knows either the SKU does not exist or stock is insufficient, and can distinguish those cases with a follow-up read if needed. This shows not every problem needs UPSERT; sometimes a conditional `UPDATE` directly expresses the business operation.

## 3. What Is UPSERT?

UPSERT combines two intents:

1. Attempt to insert a new record.
2. If the insert hits a conflict on a specified or DBMS-recognized unique key, resolve the conflict by updating the existing record, skipping the operation, or taking another action per DBMS syntax.

Conceptual flow:

```text
Application sends an UPSERT
          |
          v
DBMS checks unique key
          |
          +---- No conflict --------> INSERT
          |                              |
          |                              v
          |                           COMMIT
          |
          +---- Conflict -----------> Handle conflict
                                         |
                                         +--> UPDATE
                                         |      or
                                         +--> DO NOTHING
                                                 |
                                                 v
                                              COMMIT
```

The crucial difference is that deciding whether to insert or resolve a conflict happens inside the database's write mechanism, tied to the unique constraint/index. The application does not split a check read and a write into two separate unprotected operations.

UPSERT is often called atomic upsert, though you must understand the exact scope of atomicity: a single statement executes under DBMS transaction semantics; it does not automatically protect all business rules in other tables, does not automatically turn multiple statements into one transaction, and does not automatically prevent all forms of lost update.

## 4. UPSERT in PostgreSQL

PostgreSQL supports `INSERT ... ON CONFLICT`. Applications can specify which unique constraint/index serves as the conflict target.

### 4.1. ON CONFLICT DO UPDATE

```sql
INSERT INTO customer (
    external_id, display_name, updated_at
)
VALUES (
    'crm-17', 'Lan', CURRENT_TIMESTAMP
)
ON CONFLICT (external_id)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    updated_at = EXCLUDED.updated_at;
```

If `external_id = 'crm-17'` does not exist yet, PostgreSQL inserts a new row. If the unique constraint on `external_id` conflicts, it updates the existing row. `EXCLUDED` represents the row proposed for insertion that could not be inserted due to the conflict.

The inserted or updated row can be returned:

```sql
INSERT INTO customer (
    external_id, display_name, updated_at
)
VALUES (
    :external_id, :display_name, CURRENT_TIMESTAMP
)
ON CONFLICT (external_id)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    updated_at = EXCLUDED.updated_at
RETURNING customer_id, external_id, display_name;
```

### 4.2. ON CONFLICT DO NOTHING

If the requirement is simply creating a record when absent and ignoring duplicates:

```sql
INSERT INTO customer (external_id, display_name, updated_at)
VALUES ('crm-17', 'Lan', CURRENT_TIMESTAMP)
ON CONFLICT (external_id) DO NOTHING;
```

This statement does not update existing data. If you need to know which row was inserted, you can use `RETURNING`; when a conflict triggers `DO NOTHING`, no row is returned by that operation.

### 4.3. Conditional Updates

You can update only if incoming data is genuinely newer:

```sql
INSERT INTO customer (
    external_id, display_name, source_version, updated_at
)
VALUES (
    :external_id, :display_name, :source_version, CURRENT_TIMESTAMP
)
ON CONFLICT (external_id)
DO UPDATE SET
    display_name = EXCLUDED.display_name,
    source_version = EXCLUDED.source_version,
    updated_at = EXCLUDED.updated_at
WHERE customer.source_version < EXCLUDED.source_version;
```

The predicate in `DO UPDATE ... WHERE` prevents late-arriving events from overwriting higher-version data. When the condition is false, the conflicting row is not updated; in that case, the row also does not appear in the command's `RETURNING` output.

With `INSERT ... ON CONFLICT DO UPDATE` without a filter on the update branch, PostgreSQL handles each proposed row by either inserting or updating, barring an independent error. With `DO UPDATE ... WHERE`, a conflicting row may remain un-updated when the condition is false; in that case it is also omitted from `RETURNING`. This mechanism is built to handle contention on the unique constraint/index, even when another transaction is concurrently creating the same key.

## 5. UPSERT in MySQL and InnoDB

MySQL uses `INSERT ... ON DUPLICATE KEY UPDATE`:

```sql
INSERT INTO customer (
    external_id, display_name, updated_at
)
VALUES (
    'crm-17', 'Lan', CURRENT_TIMESTAMP
)
ON DUPLICATE KEY UPDATE
    display_name = 'Lan',
    updated_at = CURRENT_TIMESTAMP;
```

If the insert violates `PRIMARY KEY` or a `UNIQUE` index, MySQL executes the `UPDATE` section. If there is no conflict, it inserts a new row.

Starting in MySQL 8.0.19, a row alias can be used after `INSERT ... VALUES` to reference proposed insert values without repeating literals:

```sql
INSERT INTO customer (
    external_id, display_name, updated_at
)
VALUES (
    :external_id, :display_name, CURRENT_TIMESTAMP
) AS incoming
ON DUPLICATE KEY UPDATE
    display_name = incoming.display_name,
    updated_at = incoming.updated_at;
```

The row alias in the example requires a MySQL version supporting this syntax. Using `VALUES(column)` in the update clause has been deprecated since MySQL 8.0.20; on older systems, verify syntax against the deployed version.

### 5.1. Key Difference Regarding Conflict Target

Unlike PostgreSQL, `ON DUPLICATE KEY UPDATE` does not let you specify a single conflict target such as `(external_id)`. It reacts whenever an insert conflicts with any primary key or unique index. If a table has multiple unique indexes, be careful because a conflict can happen on a different key than the business key the application intended to identify the record.

For example, a table has both `UNIQUE(external_id)` and `UNIQUE(email)`. Incoming data has a new `external_id` but an email already belonging to another customer. `ON DUPLICATE KEY UPDATE` can update the row that triggered the unique conflict, meaning the application could modify the wrong record unless unique keys and inputs are designed unambiguously.

Ensure unique constraints on the table represent identifying relationships that can safely update under the same rule, or handle distinct conflict cases in separate flows.

### 5.2. Return Values and Auto-Increment

MySQL has specific affected-rows rules for inserts, updates, and updates that change no values; drivers can also affect how the application receives affected row counts. An UPSERT operation can consume an auto-increment value even when it ultimately takes the update branch. Do not rely on contiguous ID numbers or a single cross-driver interpretation of affected rows.

## 6. UPSERT in SQLite

SQLite supports UPSERT with `ON CONFLICT` syntax:

```sql
INSERT INTO customer (
    external_id, display_name, updated_at
)
VALUES (
    'crm-17', 'Lan', CURRENT_TIMESTAMP
)
ON CONFLICT(external_id)
DO UPDATE SET
    display_name = excluded.display_name,
    updated_at = excluded.updated_at;
```

`excluded` refers to values from the proposed insert row. SQLite also supports `DO NOTHING`:

```sql
INSERT INTO customer (external_id, display_name, updated_at)
VALUES ('crm-17', 'Lan', CURRENT_TIMESTAMP)
ON CONFLICT(external_id) DO NOTHING;
```

SQLite also has legacy `INSERT OR REPLACE` syntax, yet **REPLACE is not synonymous with an UPSERT update**. On conflict, `REPLACE` can delete the old row and insert a new row. That can affect foreign keys, triggers, row identity, and columns omitted in the new row. If your intent is updating specific columns on an existing row, use `ON CONFLICT ... DO UPDATE` rather than defaulting to `OR REPLACE`.

## 7. SQL Server: MERGE and the Protected UPDATE-then-INSERT Pattern

SQL Server lacks PostgreSQL-equivalent `ON CONFLICT` syntax. Two commonly considered approaches are `MERGE` or a transaction containing `UPDATE` followed by `INSERT` if no row exists.

### 7.1. MERGE

`MERGE` lets you describe a data source and match condition to choose the update or insert branch:

```sql
MERGE dbo.Customer AS target
USING (
    SELECT
        @ExternalId AS ExternalId,
        @DisplayName AS DisplayName
) AS source
ON target.ExternalId = source.ExternalId
WHEN MATCHED THEN
    UPDATE SET
        DisplayName = source.DisplayName,
        UpdatedAt = SYSUTCDATETIME()
WHEN NOT MATCHED BY TARGET THEN
    INSERT (ExternalId, DisplayName, UpdatedAt)
    VALUES (source.ExternalId, source.DisplayName, SYSUTCDATETIME());
```

`MERGE` can express insert/update logic in one statement, yet you should not assume every `MERGE` usage automatically eliminates all race conditions or fits every workload. You need a unique constraint on the identifying key, careful review of locking/isolation, testing with concurrent transactions, and reviewing guidance for your SQL Server version. Competing inserts on the same key may still require a locking strategy or duplicate-key error handling.

### 7.2. UPDATE Then INSERT in the Same Transaction

A widely used pattern locks the search range when finding the row, then inserts if absent:

```sql
BEGIN TRANSACTION;

UPDATE dbo.Customer WITH (UPDLOCK, HOLDLOCK)
SET
    DisplayName = @DisplayName,
    UpdatedAt = SYSUTCDATETIME()
WHERE ExternalId = @ExternalId;

IF @@ROWCOUNT = 0
BEGIN
    INSERT INTO dbo.Customer (
        ExternalId, DisplayName, UpdatedAt
    )
    VALUES (
        @ExternalId, @DisplayName, SYSUTCDATETIME()
    );
END;

COMMIT TRANSACTION;
```

`UPDLOCK` requests an update lock during the search; `HOLDLOCK` requests `SERIALIZABLE`-equivalent semantics for the table reference, holding appropriate range locks until transaction end. An appropriate index on `ExternalId` helps SQL Server protect the required range. A unique constraint is still needed to prevent duplicate keys if another code path or logic bug exists.

This pattern differs from an unprotected `SELECT`-then-`INSERT` sequence: the lookup and insert decision execute within one transaction under appropriate locks. However, lock hints can increase lock waits or deadlocks; measure and implement retries when SQL Server chooses a transaction as a deadlock victim.

## 8. Oracle: MERGE

Oracle supports `MERGE` to synchronize source data into a target table:

```sql
MERGE INTO customer target
USING (
    SELECT
        :external_id AS external_id,
        :display_name AS display_name
    FROM dual
) source
ON (target.external_id = source.external_id)
WHEN MATCHED THEN
    UPDATE SET
        target.display_name = source.display_name,
        target.updated_at = SYSTIMESTAMP
WHEN NOT MATCHED THEN
    INSERT (external_id, display_name, updated_at)
    VALUES (source.external_id, source.display_name, SYSTIMESTAMP);
```

`MERGE` fits source-driven synchronization. However, if two sessions concurrently observe no existing key and both enter the insert branch, the unique constraint remains the final barrier. One session can hit a unique violation when the other inserts first. If business logic requires guaranteed completion, the application must handle the error and retry/re-read per an appropriate strategy.

## 9. Comparing Syntax Across DBMSs

| DBMS | Common syntax | Conflict target specification | Key considerations |
|---|---|---|---|
| PostgreSQL | `INSERT ... ON CONFLICT ... DO UPDATE/DO NOTHING` | Can specify matching constraint or columns/index | `EXCLUDED` holds proposed values; supports `RETURNING`; coordinates contention on arbiter constraint/index |
| MySQL/InnoDB | `INSERT ... ON DUPLICATE KEY UPDATE` | Cannot pick a single target like PostgreSQL | Any primary/unique key conflict can trigger the update branch |
| SQLite | `INSERT ... ON CONFLICT ... DO UPDATE/DO NOTHING` | Yes | Uses `excluded`; avoid confusing `OR REPLACE` with in-place update |
| SQL Server | `MERGE` or `UPDATE` + `INSERT` transaction with proper locks | `ON` condition in `MERGE` or locked `UPDATE` predicate | Needs unique constraint, concurrency and locking review; do not rely on `MERGE` mechanically |
| Oracle | `MERGE` | `ON` condition | Concurrent inserts can still hit unique violations; handle errors per business rules |

The label UPSERT describes a general intent, not a promise that all DBMSs share identical syntax, conflict target selection, return values, or behavior when multiple unique indexes exist.

## 10. Does UPSERT Automatically Solve Lost Updates?

Not always. UPSERT resolves contention between an insert and a unique conflict, yet the `UPDATE` part must still express the intended business transformation.

Suppose a table tracks daily event counts. The application receives a new event and wants to increment `event_count` by 1:

```sql
INSERT INTO daily_counter (counter_date, event_count)
VALUES (CURRENT_DATE, 1)
ON CONFLICT (counter_date)
DO UPDATE SET
    event_count = daily_counter.event_count + EXCLUDED.event_count;
```

In PostgreSQL, the update branch adds to the target row's current value. Two concurrent events do not read an old count in the application and overwrite each other with precomputed totals. Each UPSERT updates the target value using an in-database expression.

Conversely, if written as:

```sql
ON CONFLICT (counter_date)
DO UPDATE SET event_count = EXCLUDED.event_count;
```

then each event replaces the counter with the incoming value rather than incrementing it. The statement is still valid UPSERT, yet wrong for counter semantics.

If business logic requires version-based replacement, use a version/timestamp condition like the `source_version` example earlier. If you need to apply an addition, subtraction, or state transition, write the transformation relative to the current target value and include necessary guard conditions.

## 11. UPSERT Does Not Replace All Transactions or Constraints

UPSERT resolves one write decision on one unique key. It does not automatically enforce all invariants spanning multiple rows or multiple tables.

For instance, a business rule states a customer may have at most three active addresses. Upserting an address by `(customer_id, address_code)` does not automatically protect the customer's total address count. Two transactions could both see two addresses and insert two different new addresses. Protecting aggregate rules requires transaction design, appropriate constraints, locks on a coordinating entity, or an isolation level that prevents the anomaly.

Cases requiring separate handling:

- **Non-unique identifying key:** if the conflict key lacks a unique constraint/index, UPSERT has no reliable synchronization point.
- **Multiple tables:** if an operation must update customer, address, and audit records together, wrap the necessary statements in a single transaction.
- **Business conditions:** update only when prior state permits, e.g., `WHERE status = 'PENDING'`; check affected row counts.
- **Stale versions:** use reliable versions, sequences, or timestamps to prevent older events from overwriting newer ones.
- **Phantoms and set-based rules:** an UPSERT on one unique key does not protect a general predicate across multiple rows.
- **Side effects:** triggers, audit logs, messages, or external service calls may behave differently across insert vs. update branches; understand DBMS semantics and avoid emitting events before commit.

## 12. Unique Keys, NULLs, and Conflict Key Design

Unique constraints are the basis for the DBMS to detect conflicts, yet `NULL` handling in unique indexes varies across products and configurations.

In PostgreSQL, unique constraints by default treat `NULL` values as distinct, allowing multiple rows with `NULL` in a unique column; newer PostgreSQL versions offer `NULLS NOT DISTINCT` to change this behavior. MySQL also allows multiple `NULL` values in a unique index per its rules. Therefore, if an identifying key is mandatory, declare `NOT NULL`.

For composite keys, identify the exact pair or tuple of columns representing one entity:

```sql
CREATE TABLE product_price (
    tenant_id  BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    currency   CHAR(3) NOT NULL,
    price      DECIMAL(12, 2) NOT NULL,
    CONSTRAINT uq_product_price
        UNIQUE (tenant_id, product_id, currency)
);
```

Upserting on `(tenant_id, product_id, currency)` ensures each tenant has at most one price per product and currency. Omitting `tenant_id` from the conflict key could cause two tenants' data to overwrite the same row.

Unique keys are also affected by collation, string comparison rules, and normalization. For example, `ABC` and `abc` may be considered equal or distinct depending on collation. Standardize how external IDs/emails are normalized before writing and have the unique index enforce that same rule.

## 13. UPSERT, Idempotency, and Handling Duplicate Requests

UPSERT is often useful in synchronization and data ingestion because a request may be retried after a timeout. However, UPSERT does not automatically make every operation idempotent.

For example, if every received request runs:

```sql
ON CONFLICT (counter_date)
DO UPDATE SET event_count = daily_counter.event_count + 1;
```

then resending the same request increments the counter again. That is a repeatable addition, not an idempotent operation.

To prevent duplicate processing, you can use a unique `idempotency_key` per request/event:

```sql
CREATE TABLE processed_event (
    idempotency_key VARCHAR(100) PRIMARY KEY,
    event_type      VARCHAR(80) NOT NULL,
    processed_at    TIMESTAMP NOT NULL
);
```

Within one transaction, the application records the idempotency key via an insert with conflict handling. Only when the key is newly inserted does it apply side effects in the database. If the key already exists, the request is treated as already processed and the application returns the appropriate response.

PostgreSQL example:

```sql
BEGIN;

INSERT INTO processed_event (idempotency_key, event_type, processed_at)
VALUES (:key, :event_type, CURRENT_TIMESTAMP)
ON CONFLICT (idempotency_key) DO NOTHING
RETURNING idempotency_key;

-- If RETURNING yields a row: first-time processing, proceed with business updates.
-- If no row returned: key was already processed, skip duplicate side effects.

COMMIT;
```

Checking the `RETURNING` result and performing business updates must sit inside the same transaction so that if business updates fail, the processed marker rolls back too. For side effects outside the database, consider a transactional outbox and consumer-side idempotency.

## 14. Choosing UPSERT vs. SELECT Then INSERT/UPDATE

| Requirement | Typically suitable approach |
|---|---|
| Create if absent, update if present on one unique key | Native DBMS UPSERT |
| Create only if absent, ignore duplicate records | UPSERT with `DO NOTHING` or equivalent mechanism |
| Update a counter via addition/subtraction | Atomic `UPDATE` statement or UPSERT with expression based on target value |
| Make business decisions from broad data and write multiple tables | Explicit transaction, appropriate constraints/locks/isolation; do not rely solely on a standalone UPSERT |
| Detect data changed since it was read | Optimistic version check or appropriate lock |
| DBMS lacks the desired UPSERT syntax | Transaction with locking/range protection and unique constraint |
| Prevent reprocessing the same request | Unique idempotency key recorded in the same transaction as data side effects |

A `SELECT`-then-`INSERT` or `UPDATE` sequence still has valid uses, such as when the application must read extensive data to drive a complex workflow. Yet when using that sequence to implement insert-if-absent/update-if-present, protect the gap between read and write with a transaction and appropriate locks or isolation level, while keeping a unique constraint as the final guardrail.

## 15. How to Design a Safe UPSERT Operation

When designing a sync or write operation that may arrive concurrently, answer each in turn:

1. Which business key uniquely identifies a record: internal ID, external code, email, or composite key?
2. Does that key have appropriate `PRIMARY KEY`/`UNIQUE` and `NOT NULL` constraints?
3. Which UPSERT syntax does the DBMS use and how is the conflict target selected?
4. Will the update branch replace values, accumulate, conditionally update by version, or simply ignore?
5. If data arrives out of order, is there a version/timestamp to prevent old payloads from overwriting new data?
6. If multiple unique indexes exist, could an unintended conflict cause the update branch to modify the wrong row?
7. Are there multi-row/multi-table invariants requiring a transaction or higher isolation level?
8. Does the application need returned IDs/rows via `RETURNING`, `OUTPUT`, or another DBMS-specific mechanism?
9. How are retries handled for duplicate keys, deadlocks, serialization failures, or timeouts?
10. Could retried requests produce duplicate side effects or require an idempotency key?

## 16. Conclusion

A `SELECT`-then-`INSERT` or `UPDATE` sequence separates decision from action into multiple steps. Without locks or isolation protecting the window between steps, concurrent transactions can observe the same stale state and act on outdated assumptions. Unique constraints prevent duplicate data, yet the application must still handle contention errors; updating from previously read values can cause lost updates.

UPSERT pushes insertion and unique-conflict handling into the DBMS write mechanism, making insert-if-absent/update-if-present safer for a specific identifying key. Still, you must pick the right conflict key, write the right update expression, understand DBMS syntax differences, and use transactions/constraints for broader rules. When requests can be retried, combine with an idempotency key rather than assuming UPSERT guarantees idempotency on its own.
