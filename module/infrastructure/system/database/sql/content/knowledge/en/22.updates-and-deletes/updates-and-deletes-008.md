# RETURNING or OUTPUT to Inspect Modified Data

## 1. Why Should UPDATE/DELETE Return Affected Rows?

A data-modification statement can succeed without **touching any rows**, or accidentally affect far more rows than expected.

Example:

```sql
UPDATE orders
SET status = 'PAID'
WHERE customer_id = 2;
```

The statement above lacks an initial-status condition. It can overwrite shipped, canceled, or otherwise ineligible orders. Even when the application receives "2 rows affected," that number **does not tell you which two orders** were changed.

Similarly:

```sql
DELETE FROM orders
WHERE status = 'CANCELLED';
```

If an operator deletes the wrong orders, seeing only the count of deleted rows makes it hard to identify which records must be restored.

Several SQL DBMSs provide ways to **directly return the rows affected by DML**:

- **PostgreSQL:** `RETURNING` clause.
- **SQL Server:** `OUTPUT` clause and logical tables `INSERTED`, `DELETED`.
- **Supporting SQLite versions:** `RETURNING`.
- **Oracle:** `RETURNING ... INTO` binding into variables, with usage semantics differing from PostgreSQL.

Using these capabilities lets you:

1. Know the **exact IDs** of rows just updated or deleted.
2. See **post-UPDATE values**, or **pre-DELETE row values**.
3. In SQL Server, receive **both before and after UPDATE values in the same statement**.
4. Verify affected row counts against expectations.
5. Collect data for audit logs or business events.
6. Reduce the risk of running a separate `SELECT` after modifying data.

However, **returning rows does not mean the transaction committed successfully**. An `UPDATE ... RETURNING` statement can run inside a transaction that later executes `ROLLBACK`. Returned results reflect the statement's effect in its execution context, not proof that data was durably persisted.

**Lesson objectives:** Write and interpret `RETURNING`/`OUTPUT` accurately for `UPDATE` and `DELETE`; use results for verification, avoid row-count traps, pick the right before/after image, manage transactions, and compare dialects.

---

## 2. Three Concepts to Distinguish When Saying "Changed"

One `UPDATE` statement involves three easily confused concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Rows matching condition** | Which rows satisfied `WHERE` to be processed by UPDATE? | Customer 2's two `NEW` orders |
| **Values actually changed** | Did any column differ between before and after? | `NEW` → `PAID`, or `PAID` → `PAID` |
| **Committed change** | Did the transaction containing UPDATE finish successfully? | `COMMIT` succeeded without rollback |

An `UPDATE` such as:

```sql
UPDATE orders
SET status = status
WHERE order_id = 101;
```

still counts as a row **touched by UPDATE** even though `status` did not change. In PostgreSQL, the statement still returns that row via `RETURNING`. SQL Server also emits `OUTPUT` data for the processed row.

Therefore:

> **The number of rows processed by UPDATE is not necessarily the number of rows whose values actually changed.**

If business rules mean "transition only from `NEW` to `PAID`," include the **expected prior status** in `WHERE`; never infer backward that every returned row actually changed a value.

Another point: `RETURNING`/`OUTPUT` reports the result of the **DML statement**, not necessarily the final state after all **triggers, other statements in the transaction, or concurrent operations**. Know each DBMS's exact observation point.

## 3. Sample Dataset for Safe Practice

Main examples use an orders table in a **test** database, not production.

### 3.1. PostgreSQL: Creating the Table

```sql
CREATE TABLE lesson_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN (
            'NEW', 'PAID', 'SHIPPED', 'CANCELLED'
        )),
    amount NUMERIC(12, 2) NOT NULL
        CHECK (amount >= 0),
    updated_at TIMESTAMP NOT NULL
);
```

Inserting data:

```sql
INSERT INTO lesson_orders (
    order_id, customer_id, status, amount, updated_at
)
VALUES
    (101, 1, 'NEW',       120, '2026-10-01 09:00:00'),
    (102, 1, 'PAID',      200, '2026-10-02 10:00:00'),
    (103, 2, 'NEW',       150, '2026-10-03 11:00:00'),
    (104, 2, 'NEW',       180, '2026-10-04 12:00:00'),
    (105, 3, 'SHIPPED',   300, '2026-10-05 13:00:00'),
    (106, 3, 'CANCELLED',  90, '2026-10-06 14:00:00'),
    (107, 4, 'NEW',        75, '2026-10-07 15:00:00');
```

Base dataset:

| order_id | customer_id | status | amount | updated_at |
| ---: | ---: | --- | ---: | --- |
| 101 | 1 | NEW | 120 | 2026-10-01 |
| 102 | 1 | PAID | 200 | 2026-10-02 |
| 103 | 2 | NEW | 150 | 2026-10-03 |
| 104 | 2 | NEW | 180 | 2026-10-04 |
| 105 | 3 | SHIPPED | 300 | 2026-10-05 |
| 106 | 3 | CANCELLED | 90 | 2026-10-06 |
| 107 | 4 | NEW | 75 | 2026-10-07 |

When doing exercises, **each example is assumed to start from the base dataset**, unless sequential execution is stated. Many examples wrap statements in `BEGIN ... ROLLBACK` so you can re-test without reloading data.

### 3.2. SQL Server: Equivalent Table

In SQL Server, `timestamp` **is not a date/time type**—it is an alias related to `rowversion`. Therefore, T-SQL examples use `datetime2`.

```sql
CREATE TABLE dbo.lesson_orders (
    order_id int NOT NULL PRIMARY KEY,
    customer_id int NOT NULL,
    status varchar(16) NOT NULL
        CHECK (status IN (
            'NEW', 'PAID', 'SHIPPED', 'CANCELLED'
        )),
    amount decimal(12,2) NOT NULL
        CHECK (amount >= 0),
    updated_at datetime2(0) NOT NULL
);
```

```sql
INSERT INTO dbo.lesson_orders (
    order_id, customer_id, status, amount, updated_at
)
VALUES
    (101, 1, 'NEW',       120, '2026-10-01T09:00:00'),
    (102, 1, 'PAID',      200, '2026-10-02T10:00:00'),
    (103, 2, 'NEW',       150, '2026-10-03T11:00:00'),
    (104, 2, 'NEW',       180, '2026-10-04T12:00:00'),
    (105, 3, 'SHIPPED',   300, '2026-10-05T13:00:00'),
    (106, 3, 'CANCELLED',  90, '2026-10-06T14:00:00'),
    (107, 4, 'NEW',        75, '2026-10-07T15:00:00');
```

**Practice rule:** Never run illustrative DML on live tables just to inspect output. Use a test schema/database, transactions, and appropriately scoped accounts.

## 4. PostgreSQL: Basic UPDATE ... RETURNING

Suppose the requirement is:

> Move customer 2's two `NEW` orders to `PAID`, and return their IDs, post-update status, and order amounts.

```sql
BEGIN;

UPDATE lesson_orders
SET
    status = 'PAID',
    updated_at = TIMESTAMP '2026-10-16 10:00:00'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING
    order_id,
    customer_id,
    status AS new_status,
    amount,
    updated_at;

ROLLBACK;
```

`RETURNING` returns two rows with the following **set of values**:

| order_id | customer_id | new_status | amount | updated_at |
| ---: | ---: | --- | ---: | --- |
| 103 | 2 | PAID | 150 | 2026-10-16 10:00 |
| 104 | 2 | PAID | 180 | 2026-10-16 10:00 |

**The order of the two rows is not guaranteed** if relying solely on `RETURNING` without an outer query using `ORDER BY`. The table above is sorted by ID for readability.

### 4.1. Breaking Down the Statement

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING order_id, status;
```

- `UPDATE lesson_orders`: target table.
- `SET ...`: values to write.
- `WHERE ...`: **filter selecting rows allowed to be modified**.
- `RETURNING ...`: columns and expressions to read from rows affected by DML.

In PostgreSQL, `RETURNING` sits **after `WHERE`** in `UPDATE`.

### 4.2. Why Use RETURNING Instead of SELECT After UPDATE?

A separate `SELECT`:

```sql
SELECT order_id, status
FROM lesson_orders
WHERE customer_id = 2;
```

can return other rows of customer 2 **that were not updated this time** if other statuses exist, or reflect states altered by other operations afterward.

`RETURNING` is bound directly to **the exact row set modified by that UPDATE command**. It returns the exact IDs processed by that statement, not whatever happens to match a filter at a later query time.

### 4.3. RETURNING Does Not Create a Persistent Table

Returned data can be consumed by the application as a result set, but it **is not saved as a table** for querying in another statement.

To reuse DML output within a single PostgreSQL SQL statement, use a **data-modifying CTE** where supported—covered later.

---

## 5. RETURNING Only Returns Affected Rows

Example from the base dataset:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 99
RETURNING order_id, status;
```

Customer 99 does not exist in the orders table, so:

- The statement executes validly.
- **Zero rows are returned.**
- No orders are modified.

This is **not a SQL error**. However, in a workflow expecting "exactly one order updated," receiving 0 rows is an **application event that must be handled**.

### 5.1. No Match vs. Unchanged Value Are Two Different Things

Consider:

```sql
-- Base data: order 102 is already PAID.
UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 102
RETURNING order_id, status;
```

The statement can return:

| order_id | status |
| ---: | --- |
| 102 | PAID |

even though `status` was already `PAID` before execution.

If you only want to process new orders:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 102
  AND status = 'NEW'
RETURNING order_id, status;
```

This time **0 rows**, because the current status is no longer `NEW`.

Hence `RETURNING` answers:

> **Which rows were processed by this DML statement?**

rather than automatically answering:

> **How many column values actually changed between before and after?**

### 5.2. Ensuring "Actual Change" via a Value-Difference Predicate

In PostgreSQL, use `IS DISTINCT FROM` to handle `NULL` cleanly as well:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 102
  AND status IS DISTINCT FROM 'PAID'
RETURNING order_id, status;
```

No rows are updated if the status is already `PAID`.

`IS DISTINCT FROM` differs from `<>` in always returning a definite Boolean even when one side is `NULL`. In the sample table `status` cannot be `NULL`, but for nullable columns this avoids `UNKNOWN` in `WHERE`.

## 6. PostgreSQL: RETURNING Multiple Columns and Expressions

`RETURNING` is not limited to a single ID column. It can include columns and expressions valid in the statement's context.

For example, increase customer 1's order amounts by 10%:

```sql
BEGIN;

UPDATE lesson_orders
SET amount = ROUND(amount * 1.10, 2)
WHERE customer_id = 1
RETURNING
    order_id,
    amount AS updated_amount,
    amount * 0.05 AS five_percent_of_updated_amount;

ROLLBACK;
```

From the base data:

- Order 101: `120 → 132.00`.
- Order 102: `200 → 220.00`.

`RETURNING amount` reflects the **post-update value** in standard PostgreSQL usage.

### 6.1. Never Arbitrarily Back-Calculate Old Values from New Expressions

If you see:

```sql
SET amount = amount + 10
RETURNING amount, amount - 10 AS presumed_old_amount
```

`amount - 10` is only an **inference** from the update formula. It is not a general old-row image mechanism when triggers, rounding, complex update conditions, or other column mutations exist.

When you truly need **both before and after UPDATE values**:

- SQL Server provides `DELETED.column` and `INSERTED.column` in `OUTPUT`.
- In PostgreSQL, check OLD/NEW support in your **exact PostgreSQL version**, or use appropriate triggers/audits. Do not assume PL/pgSQL trigger names `OLD`/`NEW` are universal syntax in every `RETURNING` clause.
- If you only need to enforce a valid business transition, put `WHERE status = 'NEW'` in the filter and return the post-UPDATE `status`.

### 6.2. Avoid RETURNING * When Data Is Sensitive

`RETURNING *` is convenient while learning, yet in real applications it can expose phone numbers, addresses, tokens, internal notes, or unused fields.

Prefer:

```sql
RETURNING order_id, status, updated_at
```

over:

```sql
RETURNING *
```

if the application only needs the ID and new status.

## 7. PostgreSQL: DELETE ... RETURNING to Capture Rows Before Deletion

With `DELETE`, rows no longer exist in the target table afterward. This is one reason `RETURNING` is so valuable.

Requirement:

> Delete `CANCELLED` orders in the test dataset and return their ID, amount, and prior status for inspection.

```sql
BEGIN;

DELETE FROM lesson_orders
WHERE status = 'CANCELLED'
  AND updated_at < TIMESTAMP '2026-10-10 00:00:00'
RETURNING
    order_id,
    customer_id,
    status AS deleted_status,
    amount,
    updated_at;

ROLLBACK;
```

Result from base data:

| order_id | customer_id | deleted_status | amount |
| ---: | ---: | --- | ---: |
| 106 | 3 | CANCELLED | 90 |

These are **values of the deleted row**, not a row remaining in the table after `DELETE` finishes.

### 7.1. How Does DELETE RETURNING Help Recovery?

Returned data helps identify:

- Deleted IDs.
- Referenced keys.
- Fields needed for auditing.
- Exactly which records were processed.

Yet `RETURNING` **does not create a durable backup automatically**. If data must be recoverable, design:

- Archiving into an archive/audit table inside the same transaction.
- Retention and backup policies.
- Access controls and storage durations.

Printing results to a console and exiting is not a reliable recovery strategy.

### 7.2. A Non-Matching DELETE Returns an Empty Set

```sql
DELETE FROM lesson_orders
WHERE status = 'CANCELLED'
  AND order_id = 999
RETURNING order_id, status;
```

Zero rows are returned. When business rules require deleting one specific order and you get 0 rows, distinguish "already deleted earlier," "wrong ID," "ineligible," or status changed.

### 7.3. DELETE Carries Higher Risk Than UPDATE

Because `DELETE` removes rows from the main table, before deleting real rows consider:

- Foreign key constraints and cascades.
- Triggers and downstream effects.
- Legal retention obligations.
- Soft delete instead of hard delete.
- Backups and recovery plans.

`RETURNING` improves visibility, **but does not make a wrong `WHERE` clause safe**.

## 8. PostgreSQL: INSERT ... RETURNING to Retrieve Generated IDs and Defaults

Although this chapter is "Updates and Deletes," note that `RETURNING` is equally useful on **inserts**.

Suppose an events table has an auto-generated ID:

```sql
CREATE TABLE lesson_order_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id INTEGER NOT NULL,
    event_type VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Insert an event and retrieve database-generated values:

```sql
BEGIN;

INSERT INTO lesson_order_events (
    order_id, event_type
)
VALUES (103, 'PAYMENT_CONFIRMED')
RETURNING
    event_id,
    order_id,
    event_type,
    created_at;

ROLLBACK;
```

`RETURNING` lets the application receive `event_id` and `created_at` without **guessing** the generated ID.

### 8.1. Why Not Use MAX(id)?

The pattern:

```sql
SELECT MAX(event_id)
FROM lesson_order_events;
```

is **unreliable** for identifying the newly inserted ID under concurrent writers. Another transaction may have inserted a newer row.

`INSERT ... RETURNING event_id` binds directly to **the application's exact INSERT**, making it the right choice.

### 8.2. Multi-Row INSERT

```sql
INSERT INTO lesson_order_events (order_id, event_type)
VALUES
    (103, 'PAYMENT_CONFIRMED'),
    (104, 'PAYMENT_CONFIRMED')
RETURNING event_id, order_id;
```

`RETURNING` can return **multiple rows** matching the inserted rows. Do not assume returned row order always matches `VALUES` order if the app needs to correlate by a business identifier—match using the returned keys.

## 9. UPDATE RETURNING and Multi-Row Operations

Suppose we need to mark all `NEW` orders of customer 2 as `PAID`:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING order_id, amount;
```

Returned row count = **2** on the base data.

If you forget `customer_id = 2`:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE status = 'NEW'
RETURNING order_id, amount;
```

It affects orders `101, 103, 104, 107` — **4 rows**.

If you forget `WHERE` completely:

```sql
UPDATE lesson_orders
SET status = 'PAID'
RETURNING order_id, amount;
```

it can affect **all 7 rows** unless constraints block it.

**Thus the returned row count is a verification signal, but you must handle deviations before committing.** Looking at the output and still calling `COMMIT` does not prevent business bugs.

## 10. SQL Server: OUTPUT Instead of RETURNING

SQL Server uses `OUTPUT` to return data from DML statements.

Two common logical tables:

- `INSERTED`: row version **after INSERT/UPDATE** in OUTPUT context.
- `DELETED`: row version **before DELETE/UPDATE** in OUTPUT context.

For `UPDATE`, both `INSERTED` and `DELETED` can be queried to obtain **new values** and **old values**.

### 10.1. Action Mapping Table

| DML | `INSERTED` | `DELETED` |
| --- | --- | --- |
| `INSERT` | Newly inserted row | No corresponding old row |
| `UPDATE` | Post-update values | Pre-update values |
| `DELETE` | No post-delete row | Pre-delete row |

**Crucial detail:** With `AFTER` triggers in SQL Server, `OUTPUT INSERTED...` reflects the state after the base DML statement **before subsequent AFTER trigger effects**. Never treat it as absolute proof of final post-trigger or post-transaction state.

## 11. SQL Server: UPDATE ... OUTPUT with Old and New States

On `dbo.lesson_orders` created in section 3.2:

```sql
BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET
    status = 'PAID',
    updated_at = CONVERT(
        datetime2(0), '2026-10-16T10:00:00'
    )
OUTPUT
    DELETED.order_id,
    DELETED.status AS old_status,
    INSERTED.status AS new_status,
    DELETED.updated_at AS old_updated_at,
    INSERTED.updated_at AS new_updated_at
WHERE customer_id = 2
  AND status = 'NEW';

ROLLBACK TRANSACTION;
```

Returned rows:

| order_id | old_status | new_status | old_updated_at | new_updated_at |
| ---: | --- | --- | --- | --- |
| 103 | NEW | PAID | 2026-10-03 11:00 | 2026-10-16 10:00 |
| 104 | NEW | PAID | 2026-10-04 12:00 | 2026-10-16 10:00 |

**In this T-SQL UPDATE form, `OUTPUT` sits after `SET` and before `WHERE`.**

### 11.1. How Do PostgreSQL and SQL Server Differ?

Basic PostgreSQL example:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING order_id, status AS new_status;
```

SQL Server:

```sql
UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status AS old_status,
    INSERTED.status AS new_status
WHERE customer_id = 2
  AND status = 'NEW';
```

In SQL Server, `DELETED` and `INSERTED` directly expose **both before and after images of updated rows**, which is very handy for auditing and transition checks.

In PostgreSQL, `RETURNING` is traditionally taught as returning **post-UPDATE rows** and **pre-DELETE rows**; newer versions expand OLD/NEW access. Verify your **exact PostgreSQL version** before using version-specific old/new syntax, and never copy T-SQL's `DELETED`/`INSERTED` into PostgreSQL.

### 11.2. Multi-Column OUTPUT

```sql
UPDATE dbo.lesson_orders
SET amount = amount + 10
OUTPUT
    INSERTED.order_id,
    DELETED.amount AS old_amount,
    INSERTED.amount AS new_amount,
    INSERTED.amount - DELETED.amount AS amount_delta
WHERE order_id = 101;
```

From base data:

| order_id | old_amount | new_amount | amount_delta |
| ---: | ---: | ---: | ---: |
| 101 | 120 | 130 | 10 |

No need to back-calculate the "old value" from the new number; `DELETED.amount` gives the exact pre-UPDATE value directly.

## 12. SQL Server: DELETE ... OUTPUT DELETED

Requirement to delete a canceled order:

```sql
BEGIN TRANSACTION;

DELETE FROM dbo.lesson_orders
OUTPUT
    DELETED.order_id,
    DELETED.customer_id,
    DELETED.status,
    DELETED.amount
WHERE status = 'CANCELLED'
  AND order_id = 106;

ROLLBACK TRANSACTION;
```

Result:

| order_id | customer_id | status | amount |
| ---: | ---: | --- | ---: |
| 106 | 3 | CANCELLED | 90 |

After `DELETE` inside the transaction, row 106 no longer exists in the target table for the current transaction; `OUTPUT DELETED...` returns its values **prior to deletion**.

If `ROLLBACK TRANSACTION` runs, the row is restored by transaction semantics. `OUTPUT` emitted to the application **does not indicate a committed state**.

### 12.1. No Matching Row

```sql
DELETE FROM dbo.lesson_orders
OUTPUT DELETED.order_id
WHERE order_id = 999;
```

Returns **0 rows** when order `999` does not exist.

For "delete one specific order," the application must decide whether 0 rows is a normal idempotent outcome or a "not found" error.

## 13. SQL Server: INSERT ... OUTPUT INSERTED

Create an identity table in a SQL Server test environment:

```sql
CREATE TABLE dbo.lesson_order_events (
    event_id bigint IDENTITY(1,1) PRIMARY KEY,
    order_id int NOT NULL,
    event_type varchar(30) NOT NULL,
    created_at datetime2(0) NOT NULL
        DEFAULT SYSDATETIME()
);
```

Insert an event:

```sql
BEGIN TRANSACTION;

INSERT INTO dbo.lesson_order_events (
    order_id, event_type
)
OUTPUT
    INSERTED.event_id,
    INSERTED.order_id,
    INSERTED.event_type,
    INSERTED.created_at
VALUES (103, 'PAYMENT_CONFIRMED');

ROLLBACK TRANSACTION;
```

`OUTPUT INSERTED.event_id` retrieves the identity generated by **that exact INSERT**.

### 13.1. Identity and Rollback

An identity can **consume numbers** even when a transaction rolls back; never assume generated identities form a gapless sequence.

Both PostgreSQL sequences/identities and SQL Server identities share generation behaviors that must not be confused with "committed transaction sequence numbers."

### 13.2. OUTPUT and Tables with Triggers

SQL Server imposes specific restrictions when using `OUTPUT` **to return results directly** on a target table that has an enabled trigger for that DML action. In some scenarios, you must use `OUTPUT ... INTO` instead of returning directly to the client.

Never copy a direct `OUTPUT` example onto a production table with triggers without checking SQL Server rules and testing safely inside a transaction.

---

## 14. SQL Server: OUTPUT ... INTO to Capture Changed Rows

`OUTPUT` can either:

- Return a result set to the client application.
- Or **insert the returned values into a suitable table variable / target table** using `OUTPUT ... INTO`.

Example inspecting both old and new statuses of transitioned orders:

```sql
DECLARE @changed TABLE (
    order_id int NOT NULL,
    old_status varchar(16) NOT NULL,
    new_status varchar(16) NOT NULL,
    amount decimal(12,2) NOT NULL
);

BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status,
    INSERTED.status,
    INSERTED.amount
INTO @changed (
    order_id, old_status, new_status, amount
)
WHERE customer_id = 2
  AND status = 'NEW';

SELECT
    order_id,
    old_status,
    new_status,
    amount
FROM @changed
ORDER BY order_id;

ROLLBACK TRANSACTION;
```

The `SELECT` from `@changed` returns orders `103` and `104`.

### 14.1. Why Use OUTPUT INTO?

- Reuse DML-affected rows in a subsequent SQL step.
- Check row counts with `SELECT COUNT(*) FROM @changed`.
- Summarize old/new deltas.
- Display results sorted with `ORDER BY` after capture.
- Feed an auditing step when architecture permits.

### 14.2. A Table Variable Is Not a Durable Audit Table

`@changed` is a **T-SQL table variable**, not a shared durable audit table. SQL Server has specific transaction rules for table variables: modifications to table variables **are not rolled back like normal transactional tables** in many cases.

Therefore:

> Seeing rows remain in `@changed` after `ROLLBACK` **does not prove the UPDATE committed**.

Never treat rows left in a table variable as "proof of persisted write." It is an **observation record**, not durable transaction confirmation.

### 14.3. OUTPUT INTO Does Not Accept Arbitrary Target Tables

SQL Server restricts targets of `OUTPUT INTO` regarding triggers, constraints, and certain table types. When writing directly into a production audit table, check those restrictions first.

An alternative pattern is:

1. `OUTPUT INTO` an appropriate table variable or staging table.
2. Verify row count and values.
3. `INSERT` into the audit table with controlled logic.
4. `COMMIT` both business changes and audit records in one transaction.

This separates DML responsibilities from audit table constraints and lets you add extra validation.

## 15. Checking Affected Row Counts and Guarding Transactions

A business system may require:

> Confirm payment for **exactly one** order in `NEW` status.

If `UPDATE` affects 0 or more than one row, **never commit blindly**.

### 15.1. PostgreSQL: Reading RETURNING Row Count in the Application

SQL pattern:

```sql
BEGIN;

UPDATE lesson_orders
SET
    status = 'PAID',
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = 103
  AND status = 'NEW'
RETURNING order_id, status;

-- Application counts returned rows and decides:
-- exactly 1 row -> continue processing and COMMIT;
-- otherwise -> ROLLBACK and report business error.
```

When using a driver:

1. Execute `UPDATE ... RETURNING`.
2. Consume **the entire result set**.
3. Verify the exact expected count.
4. `COMMIT` only once all checks pass.
5. Otherwise `ROLLBACK`.

`RETURNING` alone cannot act as an automatic constraint "forbidding modifying more than N rows."

### 15.2. SQL Server: @@ROWCOUNT

T-SQL provides `@@ROWCOUNT` for the number of rows affected by the immediately preceding statement.

```sql
BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
WHERE order_id = 103
  AND status = 'NEW';

DECLARE @affected int = @@ROWCOUNT;

IF @affected <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Expected exactly one order', 1;
END;

COMMIT TRANSACTION;
```

**Important:** capture `@@ROWCOUNT` **immediately after the DML statement** into a variable. Any subsequent SQL statement overwrites it.

When old/new values are also needed, use `OUTPUT ... INTO @changed` and check `COUNT(*)` on the target table variable, alongside standard application `TRY/CATCH` and transaction handling.

### 15.3. SQL Server: Capture OUTPUT Then Check

```sql
DECLARE @changed TABLE (
    order_id int PRIMARY KEY,
    old_status varchar(16),
    new_status varchar(16)
);

BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status,
    INSERTED.status
INTO @changed (
    order_id, old_status, new_status
)
WHERE order_id = 103
  AND status = 'NEW';

IF (SELECT COUNT(*) FROM @changed) <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50002, 'Expected one changed row', 1;
END;

COMMIT TRANSACTION;
```

This illustrates the success-path logic; production code also needs `TRY/CATCH`, `XACT_STATE()` checks, deadlock handling, and application-layer transaction management.

## 16. Do RETURNING and OUTPUT Replace a Pre-Check SELECT?

An operational workflow sometimes does:

```text
SELECT ... WHERE ...
Inspect a few rows
UPDATE ... WHERE ...
SELECT ... WHERE ...
```

This helps operators understand scope, yet **a pre-check SELECT does not lock future state**. Between two SQL statements, another transaction can alter the data.

### 16.1. TOCTOU Risk

`TOCTOU` = *time of check to time of use*.

Example:

1. Transaction A reads order 103 and sees `status = NEW`.
2. Transaction B moves order 103 to `CANCELLED` and commits.
3. Transaction A runs `UPDATE ... WHERE order_id = 103` without checking `status = NEW`.
4. A overwrites the canceled status to `PAID`.

Having "checked beforehand" failed to prevent the bug.

### 16.2. Put Expected State in the UPDATE Itself

Write:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 103
  AND status = 'NEW'
RETURNING order_id, status;
```

Now the DML mutates the row only if the order is still in an allowed state within the DBMS transaction context.

If the order is no longer `NEW`, **0 rows** are returned, signaling a conflict or already-processed state.

### 16.3. RETURNING Does Not Eliminate All Race Conditions

`RETURNING` belongs to the DML statement, yet:

- Other statements inside the transaction can still race.
- Isolation levels and locking affect concurrent behavior.
- Triggers, constraints, and transactions can introduce side effects.
- The application must decide how to handle 0 updated rows.

It is **one part** of a safe update workflow, not a replacement for full transaction control.

---

## 17. Using RETURNING in Optimistic Concurrency Workflows

**Optimistic concurrency control** allows updates only if the row's version still matches the version previously read.

Suppose the table has a `version_no` column:

```sql
ALTER TABLE lesson_orders
ADD COLUMN version_no INTEGER NOT NULL DEFAULT 1;
```

Here the update requires:

- `order_id = 103`.
- `version_no = 1` (the version read by the app).
- `status = 'NEW'`.

```sql
UPDATE lesson_orders
SET
    status = 'PAID',
    version_no = version_no + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE order_id = 103
  AND version_no = 1
  AND status = 'NEW'
RETURNING
    order_id,
    status,
    version_no;
```

**On success:** returns one row with `version_no = 2`.

**If another transaction already incremented the version:** 0 rows. The app can re-read to detect the conflict and ask the user to retry.

### 17.1. RETURNING Does Not Create Version Control on Its Own

The condition:

```sql
WHERE version_no = :expected_version
```

combined with the increment:

```sql
SET version_no = version_no + 1
```

is what implements optimistic locking. `RETURNING` simply tells the app **which row was written and what the new version is**.

### 17.2. Do Not Rely on updated_at Without Guaranteed Resolution

Some systems use `updated_at` as an optimistic lock token. Beware of timestamp resolution, clock drift, triggers, and multiple updates within the same tick. Dedicated integer versions or concurrency tokens are far clearer.

In SQL Server, `rowversion` is a dedicated concurrency token type (not wall-clock time); `OUTPUT INSERTED.rowversion_column` can return the new token per T-SQL rules.

## 18. Audit Logs: Recording What Changed

A minimal audit log for UPDATE typically needs:

- Row ID.
- Action type: `UPDATE`/`DELETE`.
- Old values if needed.
- New values if applicable.
- Timestamp.
- Acting user or service.
- Request/transaction/correlation ID if designed.
- Business reason.

`RETURNING` and `OUTPUT` help **capture affected row data**. Still, audit design must also ensure **atomicity**: business writes and audit records must commit or roll back together as required.

### 18.1. PostgreSQL: DELETE and Move to Archive in One Statement

Create a sample archive table:

```sql
CREATE TABLE lesson_deleted_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status VARCHAR(16) NOT NULL,
    amount NUMERIC(12,2) NOT NULL,
    deleted_at TIMESTAMP NOT NULL
);
```

Use a **data-modifying CTE** in PostgreSQL:

```sql
BEGIN;

WITH deleted AS (
    DELETE FROM lesson_orders
    WHERE order_id = 106
      AND status = 'CANCELLED'
    RETURNING
        order_id,
        customer_id,
        status,
        amount
)
INSERT INTO lesson_deleted_orders (
    order_id,
    customer_id,
    status,
    amount,
    deleted_at
)
SELECT
    order_id,
    customer_id,
    status,
    amount,
    CURRENT_TIMESTAMP
FROM deleted
RETURNING order_id, deleted_at;

ROLLBACK;
```

Meaning:

1. `DELETE` removes only eligible rows.
2. `DELETE ... RETURNING` streams the just-deleted rows.
3. `INSERT ... SELECT FROM deleted` writes them to the archive.
4. Everything sits in one transaction and rolls back together if needed.

**Advantage:** no need to rely on two separate "SELECT old then DELETE" statements to capture removed rows.

### 18.2. Data-Modifying CTEs Are Dialect-Specific

Never copy verbatim:

```sql
WITH deleted AS (
    DELETE ... RETURNING ...
)
INSERT ...
```

into SQLite, MySQL, or SQL Server assuming every engine behaves like PostgreSQL.

PostgreSQL supports DML inside `WITH` under its own rules and limits. SQLite supports `RETURNING` yet does not allow using a `... RETURNING` DML statement as a CTE/table source the PostgreSQL way.

### 18.3. What If Archiving Fails?

Suppose `INSERT INTO lesson_deleted_orders` hits a primary key conflict; the error aborts the statement/transaction. With proper transaction design, deleting from the main table will not commit independently while archiving fails.

This is a major advantage over "delete first, then try logging on a separate connection."

## 19. SQL Server: Auditing OLD/NEW with OUTPUT INTO

T-SQL handles state-transition capture cleanly:

```sql
DECLARE @audit_changes TABLE (
    order_id int,
    old_status varchar(16),
    new_status varchar(16),
    old_amount decimal(12,2),
    new_amount decimal(12,2)
);

BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status,
    INSERTED.status,
    DELETED.amount,
    INSERTED.amount
INTO @audit_changes (
    order_id,
    old_status,
    new_status,
    old_amount,
    new_amount
)
WHERE customer_id = 2
  AND status = 'NEW';

SELECT *
FROM @audit_changes
ORDER BY order_id;

ROLLBACK TRANSACTION;
```

Illustrative result:

| order_id | old_status | new_status | old_amount | new_amount |
| ---: | --- | --- | ---: | ---: |
| 103 | NEW | PAID | 150 | 150 |
| 104 | NEW | PAID | 180 | 180 |

Here only `status` changed while `amount` stayed the same. In SQL Server, `DELETED`/`INSERTED` make that immediately visible.

### 19.1. Durable Audit Requires Writing to a Real Audit Table

You can run `INSERT INTO dbo.order_audit ... SELECT ... FROM @audit_changes` inside the **same transaction**, adding actor, operation, timestamp, and request ID columns.

`@audit_changes` alone is **not a durable audit**, and rows surviving `ROLLBACK` inside it do not mean business changes committed.

### 19.2. When Database-Level Auditing Is Required

If every write path—app, batch, admin, scripts—must be logged, consider:

- Carefully designed triggers.
- Built-in DBMS temporal tables / audit features.
- Change Data Capture (CDC).
- Transactional outbox for post-commit events.
- Strict DML permissions and centralized logging policies.

`OUTPUT` is an observation/collection tool inside a DML statement; it does not establish a **system-wide audit policy** by itself.

## 20. RETURNING, OUTPUT, and Soft Delete

**Hard delete**:

```sql
DELETE FROM lesson_orders
WHERE order_id = 106
RETURNING order_id, status;
```

The row is removed from the table.

**Soft delete**: instead of deleting, mark the row:

```sql
-- PostgreSQL: assumes table has a deleted_at column.
UPDATE lesson_orders
SET deleted_at = CURRENT_TIMESTAMP
WHERE order_id = 106
  AND deleted_at IS NULL
RETURNING order_id, deleted_at;
```

With soft delete:

- The row remains in the table.
- Normal queries must filter `WHERE deleted_at IS NULL` for active records.
- `RETURNING` can report which rows were just marked.
- Records can be restored via UPDATE if business rules allow.

### 20.1. RETURNING Does Not Decide Hard vs. Soft Delete

Those are **two data-modeling choices**, independent of `RETURNING`. Even with soft delete, a wrong `WHERE` clause still risks updating too many rows.

### 20.2. DELETE and Cascade Constraints

If deleting a parent row deletes child rows via `ON DELETE CASCADE`, `DELETE ... RETURNING` on the parent returns **only rows directly deleted from the parent table**, **not a detailed list of all cascaded child rows**.

To audit an entire deletion chain, design appropriate mechanisms across child tables, triggers, or database logs. Never treat the parent's `RETURNING` row count as the total rows deleted across the whole schema.

---

## 21. Important Warning: OUTPUT and Triggers in SQL Server

SQL Server defines `INSERTED`/`DELETED` in `OUTPUT` as reflecting the base DML statement's state **before AFTER trigger actions**.

Hypothetical sequence:

1. `UPDATE` sets `status = PAID`.
2. `OUTPUT INSERTED.status` returns `PAID`.
3. An `AFTER UPDATE` trigger modifies another column or applies further business logic.

`OUTPUT` does not necessarily reflect **all final post-trigger changes**.

### 21.1. Direct OUTPUT Has Restrictions on Tables with Triggers

When a target table has an enabled trigger for the DML action, SQL Server may disallow `OUTPUT` **without `INTO`** under specific rules.

The typical workaround is `OUTPUT ... INTO` into an eligible target, still keeping in mind that captured values reflect the snapshot at **the moment `OUTPUT` is evaluated**.

### 21.2. Never Treat OUTPUT as Proof of Commit

SQL Server also warns that a DML statement with `OUTPUT` can stream rows to the client **even if an error later occurs and the statement/transaction rolls back** in certain cases.

Therefore, applications must:

- Check **DML execution success**.
- Handle exceptions and transactions properly.
- Discard `OUTPUT` rows if the command errors.
- Trigger irreversible external actions (such as external notifications) only post-commit or via a transactional outbox.

### 21.3. PostgreSQL Also Requires Transaction Discipline

Receiving `RETURNING` rows in PostgreSQL before `COMMIT` does not guarantee the subsequent commit will succeed. Deferred constraints, serialization conflicts, connection drops, or rollbacks can prevent persistence.

`RETURNING` and `OUTPUT` provide DML output, **not durability guarantees**.

## 22. Pre-Check Scope with SELECT, Still Keep Full WHERE in UPDATE

Practical multi-row workflow:

**Step 1 — Predict the target set:**

```sql
SELECT
    order_id,
    customer_id,
    status,
    amount
FROM lesson_orders
WHERE customer_id = 2
  AND status = 'NEW'
ORDER BY order_id;
```

Predicted result from base data: orders `103` and `104`.

**Step 2 — Run DML and capture the exact affected set:**

```sql
BEGIN;

UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING order_id, status, amount;

ROLLBACK;
```

**Step 3 — Reconcile:**

- Do the returned IDs match the two predicted IDs?
- Is the new status right?
- Did concurrent activity cause any row to stop matching?
- Does the transaction roll back if expectations fail?

### 22.1. A Preview SELECT Does Not Replace Constraints or State-Transition Filters

A preview `SELECT` reflects one point in time. In concurrent apps, never drop `status = 'NEW'` from `UPDATE` just because the preview checked it.

### 22.2. When Rows Must Be Locked Before Modifying

PostgreSQL provides `SELECT ... FOR UPDATE` to lock rows inside a transaction when appropriate. SQL Server offers lock hints and transaction isolation levels.

Lock purposefully to protect business invariants, never locking broadly just to "feel safe," as that risks blocking, deadlocks, and reduced throughput.

### 22.3. DML Output Has No Default Ordering Guarantee

Rows from `RETURNING` or `OUTPUT` carry no guarantee of matching `order_id` or physical storage order.

When ordered display is needed, capture into a valid table/CTE and run **`SELECT ORDER BY`** in the consuming layer rather than guessing from scan order.

## 23. PostgreSQL: Sorting RETURNING Output with a CTE

Example retrieving an ordered list of IDs after updating:

```sql
BEGIN;

WITH changed AS (
    UPDATE lesson_orders
    SET
        status = 'PAID',
        updated_at = TIMESTAMP '2026-10-16 10:00:00'
    WHERE customer_id = 2
      AND status = 'NEW'
    RETURNING order_id, status, amount
)
SELECT
    order_id,
    status,
    amount
FROM changed
ORDER BY order_id;

ROLLBACK;
```

Here:

- `UPDATE ... RETURNING` determines the modified row set.
- CTE `changed` exposes DML result columns to the outer `SELECT`.
- `ORDER BY order_id` sorts the **result set returned by the outer SELECT**.

Not all DBMSs support **data-modifying CTEs** like this. This is a PostgreSQL pattern, not portable SQL.

### 23.1. Do Not Put ORDER BY Directly on RETURNING

Do not write:

```sql
-- Invalid PostgreSQL syntax:
UPDATE lesson_orders
SET status = 'PAID'
RETURNING order_id
ORDER BY order_id;
```

To sort output, wrap in a query layer with `ORDER BY` or sort in the application.

## 24. SQL Server: Sorting OUTPUT Data with a Follow-Up SELECT

`OUTPUT INTO` paired with a table variable supports sorting and aggregating results.

```sql
DECLARE @changed TABLE (
    order_id int PRIMARY KEY,
    old_status varchar(16),
    new_status varchar(16)
);

BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status,
    INSERTED.status
INTO @changed (
    order_id, old_status, new_status
)
WHERE customer_id = 2
  AND status = 'NEW';

SELECT
    order_id,
    old_status,
    new_status
FROM @changed
ORDER BY order_id;

ROLLBACK TRANSACTION;
```

Do not rely on the raw emission order of `UPDATE ... OUTPUT`. Insertion order into a table variable is not a guaranteed business ordering.

## 25. UPDATE ... FROM: When a Source Table Has Multiple Matching Rows

A common pattern:

> Update order status based on a payment events table.

Suppose `payment_events` exists. One order may have **multiple events**: retries, callbacks, status history.

If you write `UPDATE ... FROM payment_events` and one order matches multiple source rows, it is easy to:

- Miss the one-to-many join expansion.
- Write a nondeterministic value if `SET` reads directly from multiple source rows.
- Confuse joined row counts with actually updated order counts.

### 25.1. Pick One Unique Target Key or Use EXISTS

If you only need to know **a successful event exists**:

```sql
-- PostgreSQL: assumes payment_events has
-- order_id and event_status.
UPDATE lesson_orders AS o
SET status = 'PAID'
WHERE o.status = 'NEW'
  AND EXISTS (
      SELECT 1
      FROM payment_events AS p
      WHERE p.order_id = o.order_id
        AND p.event_status = 'SUCCESS'
  )
RETURNING o.order_id, o.status;
```

`EXISTS` expresses "at least one valid event exists" cleanly without picking a specific event row.

If you must copy a value from `payment_events`, ensure the source provides **exactly one intentionally chosen row per order_id**, via aggregation or `ROW_NUMBER` with deterministic ordering.

### 25.2. RETURNING Does Not Catch Every JOIN Bug

If `UPDATE` grabs an arbitrary value from an ambiguous source set, `RETURNING` still returns the updated row and makes everything look fine.

Design the **source–target relationship** properly first; `RETURNING` only observes the statement's output.

### 25.3. SQL Server OUTPUT in UPDATE JOIN

T-SQL supports `UPDATE ... FROM` forms with its own syntax:

```sql
-- SQL Server; assumes dbo.payment_events exists.
UPDATE o
SET o.status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status AS old_status,
    INSERTED.status AS new_status
FROM dbo.lesson_orders AS o
WHERE o.status = 'NEW'
  AND EXISTS (
      SELECT 1
      FROM dbo.payment_events AS p
      WHERE p.order_id = o.order_id
        AND p.event_status = 'SUCCESS'
  );
```

What matters here is the `EXISTS` predicate rather than forcing a `JOIN`. Source data must be structured so updates are deterministic.

---

## 26. Conditional DELETE Across Tables: Combining EXISTS and RETURNING

Example problem:

> Delete canceled orders **only if there is no related successful payment transaction**.

Assuming `payment_events` as above:

```sql
-- PostgreSQL
DELETE FROM lesson_orders AS o
WHERE o.status = 'CANCELLED'
  AND NOT EXISTS (
      SELECT 1
      FROM payment_events AS p
      WHERE p.order_id = o.order_id
        AND p.event_status = 'SUCCESS'
  )
RETURNING
    o.order_id,
    o.customer_id,
    o.status,
    o.amount;
```

Meaning:

- `NOT EXISTS` enforces the business check.
- `DELETE` removes qualifying rows.
- `RETURNING` lists **the orders actually deleted**.

Never convert mechanically to:

```sql
DELETE ... WHERE order_id NOT IN (
    SELECT order_id FROM payment_events
);
```

when `payment_events.order_id` can be `NULL`: `NOT IN` suffers from three-valued logic traps. `NOT EXISTS` is clearer for missing related records.

## 27. Batch UPDATE/DELETE and Limiting Row Counts

In large systems, updating or deleting millions of rows at once creates long transactions, heavy locking, large logs, and throughput spikes.

A common approach is **batch processing**.

### 27.1. PostgreSQL: Selecting At Most N Keys in a CTE

Example picking at most two `NEW` orders to mark `PAID`—syntax illustration only, not a real payment workflow:

```sql
BEGIN;

WITH selected AS (
    SELECT order_id
    FROM lesson_orders
    WHERE status = 'NEW'
    ORDER BY order_id
    LIMIT 2
    FOR UPDATE SKIP LOCKED
)
UPDATE lesson_orders AS o
SET status = 'PAID'
FROM selected AS s
WHERE o.order_id = s.order_id
  AND o.status = 'NEW'
RETURNING o.order_id, o.status;

ROLLBACK;
```

On the base data, with no lock contention, the selected keys are `101` and `103`.

`FOR UPDATE SKIP LOCKED` is often used in queue/worker models to skip rows locked by other transactions. However, it also means **there is no guarantee of strictly grabbing the two lowest IDs if leading rows are locked**.

### 27.2. Do Not Assume RETURNING Preserves Batch Order

`ORDER BY order_id LIMIT 2` inside `selected` governs which keys are picked. It **does not guarantee the output order of `RETURNING` rows** from `UPDATE`.

If sorted output is needed for display or export, add `SELECT ORDER BY` afterward.

### 27.3. Batching and Idempotence

If a worker reprocesses the same batch:

- `status = 'NEW'` prevents re-updating rows already moved to `PAID`.
- `RETURNING` shows exactly which rows that worker handled on that attempt.
- Transactions and locks must be designed so concurrent workers do not double-process the same row improperly.

`LIMIT` or `TOP` alone does not eliminate race conditions or guarantee once-only processing.

## 28. Checking Whether UPDATE Changed Values

In SQL Server, `OUTPUT` shows both old and new:

```sql
UPDATE dbo.lesson_orders
SET amount = amount
OUTPUT
    INSERTED.order_id,
    DELETED.amount AS old_amount,
    INSERTED.amount AS new_amount
WHERE order_id = 101;
```

Without a trigger altering `amount`, both values equal `120`. The row still appears in `OUTPUT`.

### 28.1. PostgreSQL: Skipping No-Ops Directly in WHERE

```sql
UPDATE lesson_orders
SET amount = 120
WHERE order_id = 101
  AND amount IS DISTINCT FROM 120
RETURNING order_id, amount;
```

From the base data, returns **0 rows**.

Changing it to `SET amount = 130` and `WHERE amount IS DISTINCT FROM 130` returns one row with `amount = 130`.

### 28.2. NULL Must Be Handled Properly

If a column is nullable:

```sql
WHERE some_column <> :new_value
```

skips rows where `some_column = NULL` because the comparison yields `UNKNOWN`.

PostgreSQL:

```sql
WHERE some_column IS DISTINCT FROM :new_value
```

is the proper NULL-safe comparison.

SQL Server 2022+ supports `IS DISTINCT FROM`, whereas older versions need an equivalent NULL-handling predicate.

---

## 29. Verifying Business State Transitions

A business rule might be:

```text
NEW -> PAID -> SHIPPED
  \-> CANCELLED

Disallowed:
CANCELLED -> SHIPPED
SHIPPED -> NEW
```

Diagram:

```mermaid
flowchart LR
    N["NEW"] --> P["PAID"]
    N --> C["CANCELLED"]
    P --> S["SHIPPED"]
```

An SQL statement filtering solely by ID:

```sql
UPDATE lesson_orders
SET status = 'SHIPPED'
WHERE order_id = 106
RETURNING order_id, status;
```

can violate business intent because order 106 is `CANCELLED`.

Replace with:

```sql
UPDATE lesson_orders
SET status = 'SHIPPED'
WHERE order_id = 106
  AND status = 'PAID'
RETURNING order_id, status;
```

which returns **0 rows** and prevents the invalid state transition.

### 29.1. 0 Rows Can Have Multiple Causes

- The ID does not exist.
- The ID exists, yet its status is not `PAID`.
- Another transaction just changed the status.
- The record was already processed on a previous call.

If the app must distinguish these, read current state under an appropriate transaction/isolation strategy. Never broaden `WHERE` just because a call returned 0 rows.

### 29.2. When to Use Constraints or Triggers?

Application `WHERE` clauses protect a single write path. When multiple apps have write access, complex transition rules may also require:

- Constraints restricting valid values.
- Triggers or stored procedures enforcing transitions.
- Restricted write privileges.
- Concurrency and auditing controls.

`RETURNING` only reveals what the operation did; **it does not enforce state diagrams on its own**.

## 30. Distinguishing RETURNING/OUTPUT from Affected-Row Count

Across database APIs, you encounter:

- Affected-row count (*affected rows*).
- Result set of `RETURNING`/`OUTPUT` rows.
- Driver-provided identity/generated keys.
- Commit/rollback outcomes.

These are related, yet not synonymous.

| Question | Tool |
| --- | --- |
| How many rows did the statement process? | Affected-row count or counting `RETURNING`/`OUTPUT` rows |
| Which specific IDs? | `RETURNING order_id` or `OUTPUT INSERTED/DELETED.order_id` |
| What was the pre-UPDATE status? | `OUTPUT DELETED.status` (SQL Server); DBMS-appropriate old-row/audit mechanism |
| What is the post-UPDATE status? | `RETURNING status` or `OUTPUT INSERTED.status` |
| What values did a deleted row hold? | `DELETE ... RETURNING ...` or `OUTPUT DELETED...` |
| Has the database committed? | Transaction/commit result, not merely returned DML rows |
| Did the operation satisfy business rules? | `WHERE` predicates, constraints, and application checks |
| Were there trigger/cascade side effects? | Trigger/cascade/audit design, not just parent row count |

### 30.1. A Post-UPDATE SELECT Can Still Be Useful

A follow-up query may still be needed to:

- Verify final state after subsequent operations in the same transaction.
- Read related data across multiple tables.
- Verify a global invariant such as total balances.
- Read committed state according to system consistency rules.

Still, that `SELECT` must fit the transaction/snapshot design. `RETURNING` mainly avoids re-reading **the exact modified row itself**, not all forms of verification.

## 31. JDBC: Reading UPDATE RETURNING Results in Java

In Java with PostgreSQL JDBC, an `UPDATE ... RETURNING` statement can be read using `executeQuery()`, because the SQL returns a result set.

Illustrative example:

```java
String sql = """
    UPDATE lesson_orders
    SET status = ?, updated_at = CURRENT_TIMESTAMP
    WHERE order_id = ?
      AND status = ?
    RETURNING order_id, status, updated_at
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, "PAID");
        statement.setInt(2, 103);
        statement.setString(3, "NEW");

        int returnedRows = 0;

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                returnedRows++;
                long orderId = rs.getLong("order_id");
                String status = rs.getString("status");

                System.out.println(
                    "Changed order " + orderId
                    + " -> " + status
                );
            }
        }

        if (returnedRows != 1) {
            connection.rollback();
            throw new IllegalStateException(
                "Expected exactly one updated order"
            );
        }

        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
```

### 31.1. Key Takeaways in the JDBC Example

- `PreparedStatement` uses `?` placeholders for values, never concatenating raw input into SQL.
- `setAutoCommit(false)` leaves commit control with the application.
- `executeQuery()` runs PostgreSQL `UPDATE ... RETURNING`.
- Read the **entire result set** and count rows.
- If the count is not exactly one, roll back.
- On any SQL/runtime error, roll back.
- Commit only after verification passes.

### 31.2. Do Not Blindly Call executeUpdate and Ignore the Result Set

For SQL returning `RETURNING`, driver behavior with `executeUpdate()` varies and may fail when the driver expects result-set consumption. With PostgreSQL JDBC, reading `RETURNING` via `executeQuery()` is clean and explicit.

With SQL Server `OUTPUT`, use the driver API suited to the statement and output shape; T-SQL statements with triggers or multiple result sets may require `execute()`/`getResultSet()` per driver conventions.

### 31.3. Never Trigger External Side Effects Before Commit

Anti-pattern:

```text
UPDATE ... RETURNING
send email "Order paid"
COMMIT
```

if the email goes out and `COMMIT` then fails. When external actions are required, use a **transactional outbox** or post-commit event publishing with appropriate retries and idempotency.

---

## 32. SQL Dialect Comparison

Never copy `RETURNING` from PostgreSQL to SQL Server or `OUTPUT INSERTED` to MySQL expecting them to run.

| DBMS | Related Mechanism | Notes |
| --- | --- | --- |
| **PostgreSQL** | `INSERT/UPDATE/DELETE ... RETURNING` | Returns columns/expressions of DML-affected rows; old/new features depend on version |
| **SQL Server** | `OUTPUT INSERTED...`, `OUTPUT DELETED...`, `OUTPUT ... INTO` | T-SQL syntax; direct access to before/after images on UPDATE |
| **SQLite 3.35.0+** | `RETURNING` on INSERT/UPDATE/DELETE | Restrictions apply: cannot use DML RETURNING as a subquery/CTE like PostgreSQL |
| **Oracle Database** | `RETURNING ... INTO` | Assigns values into PL/SQL or host variables, unlike PostgreSQL result sets |
| **MySQL 8.0 / 8.4** | No general `RETURNING` clause equivalent to PostgreSQL for standard DML | Typically uses affected rows, generated keys, and transactional re-SELECT |
| **MariaDB** | Supports `RETURNING` for certain DML depending on version | Support differs from MySQL and varies across `INSERT`, `UPDATE`, `DELETE` |
| **Other engines** | May have proprietary before/after mechanisms | Consult documentation for the exact DBMS and version |

### 32.1. SQL Standard vs. Dialects

The business goal **"know the exact data just modified"** is universal, yet DML result-returning keywords and mechanisms differ across engines.

In multi-DBMS codebases, build a data-access layer with a clear **business contract**, for example:

```text
confirmPayment(orderId, expectedStatus)
    -> UPDATED(orderId, oldStatus, newStatus)
    -> NO_MATCH
    -> ERROR
```

The underlying SQL varies by driver/dialect while upper layers consume consistent domain outcomes.

## 33. SQLite: Where Is RETURNING Similar, Where Different?

SQLite supports `RETURNING` starting in version **3.35.0**.

Example:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING order_id, status;
```

Conceptually it closely resembles PostgreSQL: returning rows modified by the DML statement.

Delete:

```sql
DELETE FROM lesson_orders
WHERE order_id = 106
RETURNING order_id, status, amount;
```

### 33.1. Do Not Treat SQLite RETURNING as an Arbitrary Table Source

Never write the PostgreSQL pattern:

```sql
WITH deleted AS (
    DELETE FROM lesson_orders
    WHERE order_id = 106
    RETURNING order_id
)
SELECT * FROM deleted;
```

assuming SQLite supports it. SQLite restricts `RETURNING`: DML statements with `RETURNING` cannot be used inside subqueries or CTEs as table sources like PostgreSQL.

### 33.2. Result Order Is Not Guaranteed

Never rely on `RETURNING` order for workflow sequencing. If ordering is required, read results and sort in the application or use an appropriate DBMS strategy.

### 33.3. AFTER Triggers and Returned Values

SQLite has specific rules regarding `RETURNING` output before subsequent changes applied by AFTER triggers. Never treat `RETURNING` as an absolute post-all-triggers table snapshot.

### 33.4. Test Table Syntax Note

SQLite does not support every PostgreSQL data type, `CHECK`, `TIMESTAMP`, or syntax identically. SQLite examples here illustrate **DML statements** against an already SQLite-compatible `lesson_orders` table, not running PostgreSQL DDL unmodified.

## 34. Oracle: RETURNING ... INTO

Oracle Database provides **`RETURNING ... INTO`** syntax in appropriate DML contexts. Rather than streaming a PostgreSQL-style result set, Oracle binds returned values into **PL/SQL variables or host variables**.

Single-row illustrative example:

```sql
-- Oracle PL/SQL, assuming lesson_orders has
-- order_id, status.
DECLARE
    v_order_id lesson_orders.order_id%TYPE;
    v_status   lesson_orders.status%TYPE;
BEGIN
    UPDATE lesson_orders
    SET status = 'PAID'
    WHERE order_id = 103
      AND status = 'NEW'
    RETURNING order_id, status
    INTO v_order_id, v_status;

    DBMS_OUTPUT.PUT_LINE(
        'Updated: ' || v_order_id || ' -> ' || v_status
    );

    ROLLBACK;
END;
/
```

**Key points:**

- `RETURNING order_id, status INTO ...` writes values into variables.
- For DML affecting **multiple rows**, use multi-row collection syntax such as `BULK COLLECT INTO` in PL/SQL where supported; never expect scalar variables to hold multiple rows.
- Oracle syntax varies by version, DML statement, object type, and row count.
- Visibility of `DBMS_OUTPUT` depends on client tooling having output enabled.

### 34.1. Oracle Does Not Use SQL Server's OUTPUT INSERTED/DELETED

`INSERTED`/`DELETED` are T-SQL logical pseudo-table names. Never copy them into Oracle `RETURNING INTO`.

### 34.2. No-Match in Oracle Requires Explicit Checks

If `UPDATE`/`DELETE` affects zero rows, check row counts via `SQL%ROWCOUNT` or appropriate PL/SQL logic. Never inspect an unassigned variable and conclude the update succeeded.

## 35. MySQL: Working Without Universal RETURNING

In mainstream MySQL, applications commonly use:

- `UPDATE ... WHERE ...`.
- Affected-row count via driver/API.
- `LAST_INSERT_ID()` or generated-keys APIs for inserts.
- Follow-up `SELECT` inside a transaction when current state must be read, with appropriate locking and isolation.

Example:

```sql
START TRANSACTION;

UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 103
  AND status = 'NEW';

-- Application reads affected-row count from driver.
-- If as expected, optionally SELECT the row inside
-- the transaction for further inspection.

SELECT order_id, status
FROM lesson_orders
WHERE order_id = 103;

-- COMMIT or ROLLBACK per business outcome.
ROLLBACK;
```

### 35.1. Matched Rows vs. Changed Rows Can Differ by Configuration

In MySQL, whether the driver/connection reports **matched** rows or **actually changed** rows can depend on client/protocol flags. Never treat a single integer as synonymous with PostgreSQL's `RETURNING`.

To enforce state transitions, `WHERE status = 'NEW'` and proper transactions remain essential.

### 35.2. MariaDB Does Not Share Identical Syntax with MySQL

MariaDB supports `RETURNING` on certain statements and versions, yet support is not necessarily identical to PostgreSQL or uniform across `INSERT`, `DELETE`, and `UPDATE`.

If an application targets both MySQL and MariaDB, verify syntax for each explicitly instead of guessing from engine lineage.

---

## 36. RETURNING/OUTPUT Can Return Multiple Rows: Consume Everything

A common application bug is assuming `UPDATE` returns only one row, reading **just the first row**, and ignoring the rest.

Example:

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING order_id, status;
```

Returns two rows: `103` and `104`.

If the app calls `rs.next()` only once, it silently misses order 104 even though the database updated both.

### 36.1. When Business Rules Allow Only One Row

You should:

- Filter by primary key `order_id = ?`.
- Add expected status/version predicates.
- Read and assert **exactly one row**.
- Roll back if the count differs from expectations.

### 36.2. When Business Rules Allow Multiple Rows

You should:

- Consume the entire result set.
- Reconcile count against batch size or business criteria.
- Record returned IDs in the app or an appropriate staging/audit table.
- Never assume ordering.

### 36.3. The 0-Row Case

An empty result set is completely valid. Applications must distinguish:

- **Intended no-op:** idempotent command already processed earlier.
- **Not found:** key does not exist.
- **Conflict:** status/version no longer matches.
- **Validation error:** business criteria unmet.

`RETURNING`/`OUTPUT` gives the 0-row signal; interpreting it belongs to the **business contract**.

## 37. Designing API Contracts Around DML Results

An order-confirmation service might model outcomes as:

```text
ConfirmOrderResult

UPDATED
    order_id
    previous_status
    current_status
    version_no

NO_MATCH
    order_id
    reason_unknown_without_followup

FAILED
    error_code
    error_message
```

If a caller submits the same request twice:

- Call 1: `NEW -> PAID`, returns `UPDATED`.
- Call 2: `WHERE status = 'NEW'` no longer matches, returns 0 rows.

The system must decide on Call 2:

- Return "already processed" if `PAID` and the idempotency key matches.
- Or return "conflict" if each call is strictly allowed to transition once.

Never guess caller intent from `RETURNING` alone. Reliable APIs combine **idempotency keys, transactions, concurrency tokens, and explicit domain result codes**.

## 38. Security Checks and Limiting Returned Data

A statement like:

```sql
DELETE FROM customers
WHERE ...
RETURNING *;
```

can inadvertently expose personal data. Even if intended only for auditing, returned fields can leak into:

- Application logs.
- Consoles/terminals.
- Monitoring/tracing systems.
- Error messages.
- Message queues.

Return only the columns genuinely required, enforce read permissions, mask/minimize sensitive fields, and apply retention policies.

### 38.1. RETURNING Does Not Bypass Column/Data Permissions

Privileges for running DML and reading returned columns follow DBMS-specific rules. Especially when returning sensitive columns, verify execution-role permissions and row/column policies.

### 38.2. Never Dump Tokens or Secrets into Audit Logs

For audit logs, prefer:

- Record IDs.
- Changed column names where appropriate.
- Properly managed hashes/tokens only if verification genuinely needs them.
- Timestamps and actors.

Never copy passwords, access tokens, or full PII into audit tables merely because `RETURNING *` is convenient.

## 39. Testing Transactions with ROLLBACK: Standard Practice Script

Low-risk way to test DML in a development environment:

**PostgreSQL:**

```sql
BEGIN;

SELECT order_id, status
FROM lesson_orders
WHERE order_id IN (103, 104)
ORDER BY order_id;

UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id IN (103, 104)
  AND status = 'NEW'
RETURNING order_id, status;

SELECT order_id, status
FROM lesson_orders
WHERE order_id IN (103, 104)
ORDER BY order_id;

ROLLBACK;

SELECT order_id, status
FROM lesson_orders
WHERE order_id IN (103, 104)
ORDER BY order_id;
```

**Expected:**

1. Before UPDATE: both are `NEW`.
2. `RETURNING`: both are `PAID`.
3. `SELECT` inside transaction: both are `PAID`.
4. After `ROLLBACK`: both revert to `NEW`.

**SQL Server:**

```sql
BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status AS old_status,
    INSERTED.status AS new_status
WHERE order_id IN (103, 104)
  AND status = 'NEW';

SELECT order_id, status
FROM dbo.lesson_orders
WHERE order_id IN (103, 104)
ORDER BY order_id;

ROLLBACK TRANSACTION;

SELECT order_id, status
FROM dbo.lesson_orders
WHERE order_id IN (103, 104)
ORDER BY order_id;
```

This exercise contrasts **DML output** with **committed data state**.

### 39.1. Do Not Assume ROLLBACK Reverts Every Side Effect

External side effects such as sending emails, calling external APIs, or logging to external systems are generally not undone by a database `ROLLBACK`.

Sequences/identities may still advance. Certain logging, notification, or temporary-object behaviors follow DBMS-specific rules.

Transactions are indispensable, yet you must know **the exact boundary** of what rolls back.

---

## 40. Common Mistakes and How to Spot Them

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Forgetting `WHERE` | Updates/deletes far too many rows | Check predicates, transactions, row-count limits |
| Filtering only by ID, omitting expected status | Overwrites an invalid state | Include status/version predicates |
| Assuming `RETURNING` rows mean committed | Wrong conclusion when transaction rolls back | Verify commit succeeded |
| Assuming a returned row means a value changed | `SET col = col` still touches the row | Inspect old/new or filter `IS DISTINCT FROM` |
| Using `RETURNING *` everywhere | Exposes or logs excessive data | Return only needed columns |
| Using post-UPDATE `SELECT` as proof of modified rows | Can read rows outside the update scope | Use DML `RETURNING`/`OUTPUT` |
| Reading only the first row of the result set | Misses additional updated rows | Drain entire result set and check cardinality |
| Assuming `OUTPUT` is ordered | Breaks order-sensitive downstream steps | `OUTPUT INTO` + `SELECT ORDER BY` |
| Copying `RETURNING` into SQL Server | Syntax error | Use `OUTPUT INSERTED/DELETED` |
| Copying `OUTPUT` into PostgreSQL | Syntax error | Use appropriate `RETURNING` |
| Using `DELETED` in PostgreSQL | Confuses T-SQL pseudo-table syntax | Use PostgreSQL version-appropriate old/new or audit mechanisms |
| Ignoring SQL Server triggers | `OUTPUT` misses post-trigger mutations | Understand `OUTPUT` timing and trigger mechanics |
| Treating rows left in a table variable after `ROLLBACK` as committed | Misunderstands table variable lifecycle | Track transaction status explicitly |
| Using `RETURNING` for audit without persisting | Data lost once result set is discarded | Write durable audit rows inside transaction |
| Joining source table with multiple rows per key | Nondeterministic UPDATE result | Deduplicate/pick one source row by rule |
| Treating 0 rows as a SQL syntax error | Mishandles no-match / idempotence | Classify domain outcomes cleanly |
| Using `MAX(id)` to find newly inserted ID | Race condition under concurrency | Use `INSERT ... RETURNING/OUTPUT` |
| Deleting parent assuming `RETURNING` includes cascades | Missing audit trail for child tables | Design full-chain delete auditing |
| Using direct `OUTPUT` on table with incompatible enabled triggers | Rejected by SQL Server | Check restrictions; use `OUTPUT INTO` when appropriate |
| Emitting external events before `COMMIT` | Phantom events when transaction fails | Publish post-commit / transactional outbox |
| Skipping transactions across multi-table changes | Broken business consistency | Wrap in one transaction with auditing and error handling |

## 41. Practice Exercises and Solutions

Exercises use the base dataset from section 3 unless noted otherwise. Practice on a **training database**. Mutating commands should run inside transactions with `ROLLBACK` to preserve the base data.

### Exercise 1. UPDATE Customer 2's Two Orders and Inspect Output

**Requirement:** change customer 2's `NEW` orders to `PAID`, returning `order_id`, `status`, and `amount`.

```sql
BEGIN;

UPDATE lesson_orders
SET status = 'PAID'
WHERE customer_id = 2
  AND status = 'NEW'
RETURNING
    order_id,
    status,
    amount;

ROLLBACK;
```

**Answer:** orders 103 (`150`) and 104 (`180`), both with new status `PAID`. The order of the two rows is not guaranteed using `RETURNING` alone.

### Exercise 2. What Does a Non-Matching UPDATE Return?

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 999
RETURNING order_id, status;
```

**Answer:** empty result set, **0 rows**. No SQL error occurs merely because zero rows matched.

### Exercise 3. Is an UPDATE with the Same Value Returned?

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 102
RETURNING order_id, status;
```

**Answer:** yes, it can return order 102 even though status was already `PAID`. `RETURNING` reports rows processed by DML, not whether a value actually changed.

### Exercise 4. Preventing No-Op Updates

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 102
  AND status IS DISTINCT FROM 'PAID'
RETURNING order_id, status;
```

**Answer:** 0 rows because the order is already `PAID`.

### Exercise 5. DELETE Canceled Order While Capturing Old Data

```sql
BEGIN;

DELETE FROM lesson_orders
WHERE order_id = 106
  AND status = 'CANCELLED'
RETURNING
    order_id,
    customer_id,
    status,
    amount;

ROLLBACK;
```

**Answer:** one row `(106, 3, CANCELLED, 90)`. After rollback, order 106 remains in the test table.

### Exercise 6. SQL Server: Return Status Before and After UPDATE

```sql
BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status AS old_status,
    INSERTED.status AS new_status
WHERE order_id = 103
  AND status = 'NEW';

ROLLBACK TRANSACTION;
```

**Answer:** one row `(103, NEW, PAID)`.

### Exercise 7. SQL Server: DELETE OUTPUT

```sql
BEGIN TRANSACTION;

DELETE FROM dbo.lesson_orders
OUTPUT
    DELETED.order_id,
    DELETED.amount
WHERE order_id = 106
  AND status = 'CANCELLED';

ROLLBACK TRANSACTION;
```

**Answer:** one row `(106, 90)`.

### Exercise 8. What Happens If You Forget the Customer Filter?

Base data has `NEW` orders `101,103,104,107`.

```sql
UPDATE lesson_orders
SET status = 'PAID'
WHERE status = 'NEW'
RETURNING order_id;
```

**Answer:** **4 IDs** are returned; the rule "update only customer 2's two orders" was violated. `RETURNING` exposes the mistake, yet will not auto-rollback unless the application checks it.

### Exercise 9. Why Is MAX(order_id) Unsafe for INSERT?

**Question:** an app inserts an event, then calls `SELECT MAX(event_id)`. Is it guaranteed to be the newly inserted event's ID?

**Answer:** no. Another transaction may insert another event concurrently. Use `INSERT ... RETURNING event_id` in PostgreSQL or `OUTPUT INSERTED.event_id` in SQL Server.

### Exercise 10. A Row Returned by RETURNING, Then Rolled Back

**Question:** `UPDATE ... RETURNING` returns order 103 with `status=PAID`, then the transaction rolls back. What is the final stored status?

**Answer:** from the base data, order 103 reverts to `NEW`. `RETURNING` output **does not mean committed**.

### Exercise 11. Reading Multiple Rows in JDBC

**Question:** customer 2's `UPDATE ... RETURNING` returns two rows. Java calls `rs.next()` only once and commits. What is the risk?

**Answer:** the app misses order 104 in its returned results even though the database updated both. Consume the entire result set and validate row counts against the business contract.

### Exercise 12. Difference Between Touched Row and Changed Value

```sql
-- SQL Server
UPDATE dbo.lesson_orders
SET amount = amount
OUTPUT
    DELETED.order_id,
    DELETED.amount AS before_amount,
    INSERTED.amount AS after_amount
WHERE order_id = 101;
```

**Answer:** returns one row with both `before_amount` and `after_amount` equal to 120. The UPDATE touched the row without changing the amount.

### Exercise 13. Designing UPDATE with Expected State

**Requirement:** move order 105 to `SHIPPED` only if it is currently `PAID`.

```sql
UPDATE lesson_orders
SET status = 'SHIPPED'
WHERE order_id = 105
  AND status = 'PAID'
RETURNING order_id, status;
```

**Answer:** 0 rows because order 105 in the base data is already `SHIPPED`. Never drop `status = 'PAID'` just to force the statement to return a row.

### Exercise 14. Comparing DELETE Audit vs. Post-DELETE SELECT

**Question:** After deleting order 106, can `SELECT * FROM lesson_orders WHERE order_id=106` return the deleted order's data?

**Answer:** inside the same transaction after DELETE, it will not see row 106 in the target table. `DELETE ... RETURNING` or `OUTPUT DELETED...` directly captures the deleted row's values during the operation.

### Exercise 15. Does SQL Server OUTPUT INTO Mean Committed?

**Question:** After an UPDATE inside a transaction, `@changed` holds two rows. The transaction rolls back. Can you use `@changed`'s row count as proof the orders permanently changed?

**Answer:** no. Table variables follow separate transaction rules, and captured rows are not commit confirmation.

### Exercise 16. Returning RETURNING Rows Ordered by ID

```sql
BEGIN;

WITH changed AS (
    UPDATE lesson_orders
    SET status = 'PAID'
    WHERE customer_id = 2
      AND status = 'NEW'
    RETURNING order_id, status
)
SELECT order_id, status
FROM changed
ORDER BY order_id;

ROLLBACK;
```

**Answer:** two rows `103`, `104` in ascending order because `ORDER BY` is on the outer `SELECT`, not because `RETURNING` itself is ordered.

### Exercise 17. Modifying Amount and Computing Delta in SQL Server

```sql
BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET amount = amount + 15
OUTPUT
    INSERTED.order_id,
    DELETED.amount AS before_amount,
    INSERTED.amount AS after_amount,
    INSERTED.amount - DELETED.amount AS delta
WHERE order_id = 101;

ROLLBACK TRANSACTION;
```

**Answer:** `(101, 120, 135, 15)`.

### Exercise 18. Does RETURNING Replace Auditing?

**Question:** An app runs `DELETE ... RETURNING *` and prints rows to the console. Is this a durable audit?

**Answer:** no. Console/stdout logs may be lost, are outside the database transaction, and lack proper access control and retention. Use a properly designed audit/archive table or dedicated audit mechanism.

### Exercise 19. Can SQLite Use DELETE RETURNING in a CTE Like PostgreSQL?

**Answer:** not with the same syntax/mechanism. SQLite supports `RETURNING` starting in 3.35.0, yet does not allow using a DML `RETURNING` statement as a CTE table source like PostgreSQL. Choose an approach compatible with SQLite.

### Exercise 20. Matching the Right Tool to Each Requirement

Match each requirement with its appropriate SQL mechanism:

| Requirement | Appropriate Approach |
| --- | --- |
| Retrieve new ID after INSERT in PostgreSQL | `INSERT ... RETURNING id` |
| Inspect old and new status of UPDATE in SQL Server | `OUTPUT DELETED.status, INSERTED.status` |
| Archive deleted rows in one statement in PostgreSQL | `WITH deleted AS (DELETE ... RETURNING ...) INSERT ...` |
| Read deleted row before DELETE in SQL Server | `OUTPUT DELETED...` |
| Update only if version hasn't changed | `WHERE version_no = expected` and check result |
| Confirm transaction persisted durably | `COMMIT` result and transaction mechanics |
| Maintain audit across all write paths | Proper audit/trigger/CDC/outbox policy, not just RETURNING |

## 42. Ready-to-Use Safe Operation Checklist

Before writing any critical `UPDATE` or `DELETE`, ask yourself:

1. **What is the target key?** One unique `order_id` or a conditional set?
2. **What must the prior state be?** Do you need `WHERE status = 'NEW'` / `version_no = ?`?
3. **What is the expected row count?** 0, 1, exactly N, or at most N?
4. **Which columns must be returned?** ID, new status, old/new amounts, updated_at, or audit fields?
5. **Which DBMS?** PostgreSQL `RETURNING`, SQL Server `OUTPUT`, Oracle `RETURNING INTO`, or supported SQLite?
6. **Are there triggers or cascades?** Will DML output include those secondary changes?
7. **Is the transaction protected?** If row count is wrong or auditing fails, will it roll back?
8. **Are no-match and idempotence handled?** How should 0 rows be interpreted?
9. **Does output need sorting?** If so, use `SELECT ... ORDER BY` in the consuming layer; never trust natural OUTPUT/RETURNING order.
10. **Is sensitive data involved?** Never return/log `*` unnecessarily.
11. **Are there out-of-database side effects?** Avoid firing events/emails before commit when consistency matters.
12. **What post-commit verification is needed?** Final state reads, invariant/constraint checks, or durable logging?

### PostgreSQL Pattern to Remember

```sql
BEGIN;

UPDATE lesson_orders
SET status = 'PAID'
WHERE order_id = 103
  AND status = 'NEW'
RETURNING order_id, status, amount;

-- Inspect result set and business rules.
-- COMMIT when authorized; otherwise ROLLBACK.
ROLLBACK;
```

### SQL Server Pattern to Remember

```sql
BEGIN TRANSACTION;

UPDATE dbo.lesson_orders
SET status = 'PAID'
OUTPUT
    DELETED.order_id,
    DELETED.status AS old_status,
    INSERTED.status AS new_status
WHERE order_id = 103
  AND status = 'NEW';

-- Check results and transaction outcome.
ROLLBACK TRANSACTION;
```

**Conclusion:** `RETURNING` and `OUTPUT` connect **a data-modification action** directly to **the exact rows it affected**. PostgreSQL uses `UPDATE/DELETE ... RETURNING`; SQL Server uses `OUTPUT INSERTED/DELETED` to expose both before and after images on UPDATE. Both are indispensable for verifying IDs, row counts, transitions, auditing, and database-driven feedback. Yet a DML result set **never replaces proper `WHERE` conditions, constraints, transactions, concurrency control, or `COMMIT` confirmation**. Safe design validates **the right rows, the right states, the right counts, the right observation timing, and the right transaction lifecycle**.
