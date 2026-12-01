# Checking Invariants Before and After INSERT, UPDATE, DELETE

A DML statement can execute without errors and still corrupt data. For example, an `INSERT` creates an order without its detail lines; an `UPDATE` decrements inventory into negative stock; a `DELETE` removes a customer while leaving orphan invoices; or a trigger logs an audit record twice.

To catch such bugs, verify **data invariants** and before/after state:

- Before DML: does the data satisfy input preconditions and existing invariants?
- During DML: does the statement touch the exact right records, row count, and scope?
- After DML: do all invariants still hold, and did the state change exactly as required?
- On failure: does the transaction roll back so no partial state remains?

This lesson belongs to the **Database SQL** module, **Testing and Debugging** chapter, topic **"Checking Invariants Before and After INSERT, UPDATE, DELETE"**. PostgreSQL is used for primary examples; later sections compare MySQL, SQL Server, Oracle, and SQLite.

> **DML success is not merely the absence of exceptions. Verify that post-operation data state obeys the business contract and still satisfies all invariants.**

## 1. What Is a Data Invariant?

An **invariant** is a condition that must always hold within a defined scope. It describes a valid state of data regardless of whether that state came from `INSERT`, `UPDATE`, or `DELETE`.

Examples in a sales system:

- Product prices are non-negative.
- Inventory quantities are non-negative.
- SKUs never duplicate.
- Every order line references an existing order.
- Order totals equal the sum of detail lines per rounding rules.
- Paid orders cannot be deleted arbitrarily.
- A funds transfer debits the source account and credits the destination account by the exact same amount.

Invariants span multiple scopes:

| Scope | Example | Typical Mechanism |
|---|---|---|
| Single column | `quantity` non-negative | `NOT NULL`, `CHECK` |
| Single row | `start_date` not after `end_date` | `CHECK` |
| Multiple rows in table | Unique email | `UNIQUE` |
| Across tables | `order_item` must have an `order` | `FOREIGN KEY` |
| Whole table/group | Total allocated quantity within stock limit | Transactions, appropriate constraints, triggers, or app logic |
| Whole transaction | Total debits equal total credits | Transactions and aggregate checks |
| Over time | Order status only follows permitted transitions | State transition rules, triggers/services, audits |

**Not every invariant can be written as a single CHECK constraint.** `CHECK` normally evaluates an expression over the current row; it is not a general tool for querying other rows or summing whole tables.

## 2. Before/After DML Model

An operation can be modeled with three elements:

- `S`: data state before the operation.
- `C`: the DML command.
- `S'`: data state after the operation.

A solid test demonstrates:

1. Initial state `S` is valid.
2. Input preconditions for `C` hold.
3. `C` mutates only the intended data.
4. New state `S'` satisfies all relevant invariants.
5. Observable outputs (row count, IDs, returned values, audit events) match the contract.
6. If any condition fails, the transaction leaves no partial mutation behind.

Formally:

\[
I(S) \land Pre(C,S)
\Rightarrow
Post(C,S,S') \land I(S')
\]

Where:

- `I` is the set of invariants.
- `Pre` is the precondition.
- `Post` is the postcondition.

Example inventory `UPDATE`:

- Precondition: product exists, deduction is positive, stock is sufficient.
- Postcondition: new stock equals old stock minus deduction.
- Invariant: stock is non-negative.

### 2.1. Checking Before and After Does Not Mean Always SELECTing Twice

An error-prone pattern:

```sql
SELECT quantity
FROM inventory
WHERE product_id = 10;

-- Application checks quantity >= 5

UPDATE inventory
SET quantity = quantity - 5
WHERE product_id = 10;
```

If another transaction updates inventory after the `SELECT` but before the `UPDATE`, the check is stale. That is a **race condition**.

For conditions needing atomic enforcement, put the precondition directly into the `UPDATE`:

```sql
UPDATE inventory
SET quantity = quantity - :amount
WHERE product_id = :product_id
  AND :amount > 0
  AND quantity >= :amount;
```

Then check affected row counts per driver/DBMS semantics and verify the final state. A `CHECK` constraint `quantity >= 0` remains an essential safeguard.

## 3. Distinguishing Invariants, Preconditions, and Postconditions

These three concepts are related yet distinct.

| Concept | Question | Example |
|---|---|---|
| Invariant | What must always hold? | Balance is non-negative |
| Precondition | What must hold before this operation? | Source account exists with sufficient balance |
| Postcondition | What must hold after this operation? | Source decreases by 100, destination increases by 100 |
| Side-effect contract | Which side effects must appear? | Exactly one audit record exists |
| Failure contract | When the operation fails, what is preserved? | No account changes balance |

A transaction can start from a valid state while violating the precondition of a specific action. For instance, an account balance of 50 is valid, yet fails the precondition to transfer 100.

Conversely, a statement can satisfy preconditions yet yield a corrupt state without proper postconditions or invariants.

## 4. Placing Invariants in the Right Layer

Place rules as close to the data as possible whenever the DBMS can enforce them accurately.

| Rule Type | Preferred Location |
|---|---|
| Required column | `NOT NULL` |
| Value within domain | `CHECK` |
| Uniqueness | `UNIQUE` or `PRIMARY KEY` |
| Valid reference | `FOREIGN KEY` |
| Concurrent condition needing atomicity | DML predicate + constraint + transaction |
| Multi-table rule | Transaction, trigger, or service per design |
| State workflow | Service/domain logic, optionally reinforced with triggers/constraints |
| History/audit | Audit table, trigger, or event/outbox |
| Reporting/reconciliation rules | Verification queries and reconciliation jobs |

### 4.1. Constraints and Tests Serve Different Roles

Constraints are **enforcement barriers**: invalid data is rejected at write time.

Tests are **behavioral proof**: verifying that statements, triggers, transactions, and business rules behave properly.

`CHECK` example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

Tests must prove both cases:

- `UPDATE` from 10 to 7 succeeds.
- `UPDATE` from 7 to -1 is rejected, and the value remains 7 after rollback / statement failure per transaction semantics.

Do not merely test that the constraint exists in the schema.

### 4.2. CHECK Does Not Replace UNIQUE or FOREIGN KEY

Never write `CHECK` to manually scan for duplicates across rows. Use `UNIQUE` constraints/indexes.

Never put subqueries to other tables inside `CHECK` to emulate foreign keys. Use `FOREIGN KEY` or proper transactional mechanisms.

### 4.3. Aggregate Invariants Require Care

Example:

```text
Total quantity allocated across all orders
must not exceed warehouse stock.
```

This is a cross-row / cross-table rule. A row-level `CHECK` is insufficient. You may need:

- A data model holding an atomically updated counter.
- Locking the inventory row during allocation.
- Transactions with appropriate isolation/locking.
- Triggers designed for multi-row operations and concurrency.
- A periodic reconciliation job to detect drift.

Never run a simple `SELECT SUM(...)` followed by a separate `UPDATE` when concurrent transactions can consume the remaining stock simultaneously.

## 5. Practice Dataset

We use an inventory example to demonstrate `INSERT`, `UPDATE`, `DELETE`, and before/after state checks.

### 5.1. Create Tables

Main syntax below is PostgreSQL:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL
        CHECK (quantity >= 0),
    version INTEGER NOT NULL DEFAULT 0
        CHECK (version >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE inventory_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL,
    old_quantity INTEGER,
    new_quantity INTEGER,
    action_name TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Explanation:

- `sku` is unique and required.
- Price is non-negative.
- Inventory quantity is non-negative.
- Every `inventory` row references an existing product.
- `version` increments on updates to support optimistic concurrency.
- Audit records old/new quantities and action names.

The audit table here has no foreign key to `products` so history can survive product deletion per retention policy. Real systems may use business keys, soft deletes, or dedicated history tables.

### 5.2. Initial Data

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES
    ('SKU-100', 'Keyboard', 50.00),
    ('SKU-200', 'Mouse', 25.00);

INSERT INTO inventory (product_id, quantity)
SELECT product_id, 10
FROM products
WHERE sku = 'SKU-100';

INSERT INTO inventory (product_id, quantity)
SELECT product_id, 20
FROM products
WHERE sku = 'SKU-200';
```

Inspect state:

```sql
SELECT
    p.product_id,
    p.sku,
    p.product_name,
    p.unit_price,
    i.quantity,
    i.version
FROM products AS p
JOIN inventory AS i
    ON i.product_id = p.product_id
ORDER BY p.product_id;
```

Initial logical state:

| SKU | Price | Stock | Version |
|---|---:|---:|---:|
| SKU-100 | 50.00 | 10 | 0 |
| SKU-200 | 25.00 | 20 | 0 |

## 6. Writing Assertions for SQL Tests

SQL has no single standard `ASSERT` statement supported identically across all five DBMSs. Testing techniques depend on the environment.

A test harness can:

1. Execute DML inside a transaction.
2. Execute assertion queries.
3. Read results and compare expected vs. actual.
4. On mismatch, throw an error and roll back.
5. On pass, roll back the fixture or commit depending on test goal.

Pseudocode example:

```text
BEGIN TRANSACTION

    create fixture data
    verify initial invariants

    execute DML

    read post-operation state
    assert expected state
    assert all relevant invariants

ROLLBACK
```

For integration tests, each test should have isolated data and remain independent of execution order.

### 6.1. Assertions Must Check State, Not Just Row Count

An `UPDATE` returning `rowcount = 1` does not prove the new value is right. Read the row back or use `RETURNING`/`OUTPUT` to verify.

Conversely, `rowcount = 0` can have several causes:

- Key not found.
- Precondition failed.
- Optimistic version was stale.
- Driver/DBMS reports changed rows instead of matched rows.
- Specific `UPDATE` semantics vary across engines.

Define your rowcount contract per DBMS/driver and always verify resulting state when needed.

## 7. Checking Before and After INSERT

`INSERT` adds a new entity. Checks should cover:

### Before INSERT

- Required fields are present.
- Types, lengths, and formats are valid.
- Business key does not yet exist, or conflict policy is defined.
- Referenced parent records exist.
- Caller is authorized to create the record.
- Related data is already in a valid state.

Application-level pre-checks give user-friendly errors, yet **never replace constraints**, because another transaction can insert the same key immediately after the check.

### After INSERT

- Exactly one new entity was created.
- Primary key generated validly.
- Default values are right.
- Foreign keys are valid.
- Auxiliary / audit / outbox rows were created per contract.
- Related invariants still hold.
- No unexpected rows were created.

### 7.1. Valid INSERT and Postcondition Check

PostgreSQL:

```sql
BEGIN;

INSERT INTO products (sku, product_name, unit_price)
VALUES ('SKU-300', 'Monitor', 180.00)
RETURNING product_id, sku, unit_price;

SELECT COUNT(*) AS matching_rows
FROM products
WHERE sku = 'SKU-300';

SELECT unit_price >= 0 AS price_is_valid
FROM products
WHERE sku = 'SKU-300';

ROLLBACK;
```

In the test harness, verify:

- `RETURNING` emits one row.
- `matching_rows = 1`.
- `price_is_valid = TRUE`.
- After `ROLLBACK`, `SKU-300` is gone from the table.

`ROLLBACK` at the end keeps fixtures clean. In commit-durability tests, commit explicitly and clean up per your test strategy.

### 7.2. INSERT Violating UNIQUE

```sql
BEGIN;

INSERT INTO products (sku, product_name, unit_price)
VALUES ('SKU-100', 'Duplicate Keyboard', 55.00);

ROLLBACK;
```

The `INSERT` must be rejected because `SKU-100` already exists. Tests should verify:

- The corresponding unique violation error is raised.
- The original `SKU-100` row is untouched.
- No partial inventory/audit row was left behind.
- The transaction is rolled back or its error state is handled properly per DBMS.

Do not catch and ignore the error while leaving the transaction aborted; PostgreSQL requires rolling back the transaction or rolling back to a savepoint before issuing another statement.

### 7.3. INSERT Violating CHECK

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('SKU-BAD', 'Invalid', -1.00);
```

Must be rejected due to negative `unit_price`. Afterward, querying `SKU-BAD` must return zero rows.

### 7.4. INSERT Referencing a Nonexistent Foreign Key

```sql
INSERT INTO inventory (product_id, quantity)
VALUES (999999, 5);
```

Without product `999999`, `FOREIGN KEY` rejects the write. Postcondition: no orphan inventory row exists.

### 7.5. Checking Defaults

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES ('SKU-400', 'Webcam', 70.00)
RETURNING active;
```

Expected `active` is `TRUE` via `DEFAULT`. Verify actual persisted defaults rather than merely checking that DDL contains `DEFAULT`.

### 7.6. Multi-Row INSERT

```sql
INSERT INTO products (sku, product_name, unit_price)
VALUES
    ('SKU-501', 'Cable A', 5.00),
    ('SKU-502', 'Cable B', 6.00),
    ('SKU-503', 'Cable C', 7.00)
RETURNING product_id, sku;
```

Verify three rows were created and the returned SKU set matches the input set. Do not depend on generated ID ordering without an `ORDER BY` when reading back.

An error on one row can fail the entire statement or behave according to a conflict clause. Verify batch `INSERT` atomicity per DBMS and driver.

## 8. Checking Before and After UPDATE

`UPDATE` mutates existing state. Checks must cover both old and new values.

### Before UPDATE

- Target record exists.
- Caller is authorized to modify it.
- Current state permits the transition.
- New values are valid.
- Version or concurrency token matches if used.
- Dependent relationships will not be broken.

### After UPDATE

- Only the intended rows were updated.
- Expected columns changed accurately.
- Unrelated columns remained untouched.
- Invariants still hold.
- Version/timestamp/audit updated accurately.
- Related rows remain consistent.

### 8.1. Inventory UPDATE with Atomic Precondition

Suppose we deduct 3 units of `SKU-100`:

```sql
BEGIN;

UPDATE inventory AS i
SET
    quantity = i.quantity - 3,
    version = i.version + 1,
    updated_at = CURRENT_TIMESTAMP
FROM products AS p
WHERE p.product_id = i.product_id
  AND p.sku = 'SKU-100'
  AND i.quantity >= 3
RETURNING
    p.sku,
    i.quantity AS new_quantity,
    i.version;

SELECT quantity >= 0 AS invariant_holds
FROM inventory AS i
JOIN products AS p USING (product_id)
WHERE p.sku = 'SKU-100';

ROLLBACK;
```

Expected result: stock drops from 10 to 7, version rises from 0 to 1. Afterward, verify `quantity` is non-negative.

In the application, if `UPDATE` returns zero rows, do not blindly assume a single cause. Either the SKU was missing or stock was insufficient. Return the right business error after determining the cause per policy.

### 8.2. UPDATE Must Not Touch Unintended Rows

Tests should inspect both target rows and out-of-scope rows:

```sql
SELECT sku, quantity
FROM inventory AS i
JOIN products AS p USING (product_id)
WHERE sku IN ('SKU-100', 'SKU-200')
ORDER BY sku;
```

After deducting 3 from `SKU-100`, expected:

- `SKU-100`: 7.
- `SKU-200`: still 20.

Checking only `SKU-100` would miss an `UPDATE` lacking a `WHERE` filter that decremented multiple rows.

### 8.3. Price UPDATE and Checking Old/New Values

```sql
UPDATE products
SET unit_price = 55.00
WHERE sku = 'SKU-100'
RETURNING sku, unit_price;
```

Postconditions:

- `SKU-100` has exactly one row.
- New price equals `55.00`.
- `SKU-200` remains `25.00`.
- No negative prices exist.
- If auditing is required, exactly one price-change event exists per design.

### 8.4. Optimistic Concurrency with Version

An application reads version 4, then sends `UPDATE`:

```sql
UPDATE inventory
SET
    quantity = 8,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = :product_id
  AND version = :expected_version;
```

If rowcount is 0, the record changed concurrently or no longer exists. Never overwrite newer updates silently.

Postconditions on success:

- `quantity = 8`.
- `version = expected_version + 1`.
- Exactly one version transition occurred.
- Invariant `quantity >= 0` still holds.

To keep stock non-negative, still retain `CHECK` constraints and quantity predicates; `version` does not replace business invariants.

### 8.5. No-Op UPDATE Without Value Change

Some DBMSs/drivers report affected rows as matched rows; some configurations report actually modified rows. Never rely solely on rowcount to conclude "whether a value actually changed."

If business rules require auditing only when the value differs, state the condition explicitly:

```sql
UPDATE products
SET unit_price = :new_price
WHERE sku = :sku
  AND unit_price IS DISTINCT FROM :new_price;
```

`IS DISTINCT FROM` is PostgreSQL syntax and supported by some peers, though not universally portable verbatim. Use dialect-appropriate null-safe predicates or read and compare inside an appropriately locked transaction.

## 9. Checking Before and After DELETE

`DELETE` removes data, so postconditions extend beyond "row is gone."

### Before DELETE

- Record exists.
- Caller is authorized to delete.
- Current state permits deletion.
- No child records block deletion under business rules.
- FK policy is clear: `RESTRICT`, `CASCADE`, or `SET NULL`.
- Audit/retention requirements are defined.

### After DELETE

- Target row is gone.
- Related rows reflect the exact FK policy.
- No orphans remain.
- Audit or tombstone recorded properly if required.
- Unrelated rows remain intact.
- Multiple rows were not deleted accidentally.

### 9.1. Conditional DELETE Checking Status

```sql
DELETE FROM products
WHERE sku = 'SKU-400'
  AND active = FALSE
RETURNING product_id, sku;
```

Deletes only inactive products. If `SKU-400` is active, zero rows are deleted.

### 9.2. DELETE and ON DELETE RESTRICT

In the sample schema, `inventory` references `products` with `ON DELETE RESTRICT`. Because `SKU-100` still has an inventory row:

```sql
DELETE FROM products
WHERE sku = 'SKU-100';
```

must be rejected. Tests verify:

- Product remains.
- Inventory remains.
- Quantity is unchanged.
- No partial delete audit/event exists.

### 9.3. DELETE and ON DELETE CASCADE

If a relationship declares `ON DELETE CASCADE`, deleting the parent automatically deletes children. Tests must verify that policy, e.g.:

```sql
SELECT COUNT(*)
FROM order_items
WHERE order_id = :order_id;
```

After deleting the order, related item rows must equal 0 when cascade is intended.

Do not inspect only the parent table and declare victory; child-table side effects belong to the postcondition.

### 9.4. DELETE and ON DELETE SET NULL

If an FK declares `SET NULL`, after deleting the parent:

- Child rows remain.
- The FK column becomes NULL.
- Other child invariants still hold.

If the FK column is also `NOT NULL`, `SET NULL` cannot satisfy the schema; redesign the relationship.

### 9.5. Hard Delete vs. Soft Delete

Soft delete typically runs:

```sql
UPDATE products
SET
    active = FALSE,
    deleted_at = CURRENT_TIMESTAMP
WHERE product_id = :product_id
  AND deleted_at IS NULL;
```

This is an `UPDATE`, not a physical `DELETE`. Postconditions must check:

- Row still exists.
- `deleted_at` is set.
- Row no longer appears in default active-only queries.
- FKs and audit records remain intact.
- Restore rules are defined.

Do not describe soft delete as "deleted from the database" when the row remains stored.

## 10. Cross-Table Invariants: Funds Transfer Example

A funds transfer clearly illustrates checking before and after state across multiple rows.

### 10.1. Schema

```sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO accounts(account_id, balance)
VALUES (1, 1000.00), (2, 300.00);
```

### 10.2. Contract for Transferring 100

Before:

- Account 1 has 1000.
- Account 2 has 300.
- Sum of both accounts is 1300.
- Transfer amount > 0.
- Source and destination accounts differ.

After commit:

- Account 1 has 900.
- Account 2 has 400.
- Sum remains 1300.
- Neither account is negative.
- Exactly one transfer/audit event exists per design.

### 10.3. Executing Inside One Transaction

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100.00
WHERE account_id = 1
  AND balance >= 100.00;

UPDATE accounts
SET balance = balance + 100.00
WHERE account_id = 2;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id;

ROLLBACK;
```

This illustrates the statements; in a test harness, assert that **both** `UPDATE`s affected exactly one row. If either affects zero rows, roll back instead of committing half a transfer.

### 10.4. Why Checking Only Before/After Totals Is Insufficient

A bug can move funds between the wrong two accounts while preserving the sum of 1300. You must verify:

- Balance of each individual account.
- Total balance.
- Affected row counts.
- Exact source and destination.
- Transaction/audit records.
- Zero out-of-scope mutations.

A total invariant is necessary yet insufficient to prove business postconditions.

## 11. Concrete Assertions in PostgreSQL

PostgreSQL lacks a general SQL `ASSERT` statement, yet PL/pgSQL can use `DO` blocks and `RAISE EXCEPTION` to turn failed invariants into test errors.

Example:

```sql
BEGIN;

INSERT INTO products (sku, product_name, unit_price)
VALUES ('TEST-ASSERT-1', 'Test Item', 12.50);

DO $$
DECLARE
    v_count INTEGER;
    v_price NUMERIC(12, 2);
BEGIN
    SELECT COUNT(*), MAX(unit_price)
    INTO v_count, v_price
    FROM products
    WHERE sku = 'TEST-ASSERT-1';

    IF v_count <> 1 THEN
        RAISE EXCEPTION
            'Expected exactly one product, got %', v_count;
    END IF;

    IF v_price IS DISTINCT FROM 12.50 THEN
        RAISE EXCEPTION
            'Unexpected price: %', v_price;
    END IF;
END;
$$;

ROLLBACK;
```

If an assertion fails, the test throws an error. Roll back the transaction afterward so fixtures do not persist.

### 11.1. Table-Wide Invariant Assertion

```sql
DO $$
DECLARE
    v_invalid_count BIGINT;
BEGIN
    SELECT COUNT(*)
    INTO v_invalid_count
    FROM inventory
    WHERE quantity < 0;

    IF v_invalid_count <> 0 THEN
        RAISE EXCEPTION
            'Inventory invariant violated: % invalid rows',
            v_invalid_count;
    END IF;
END;
$$;
```

Even when `quantity` has a `CHECK` constraint, this query remains helpful when auditing legacy data or special bulk imports.

### 11.2. Multi-Table Sum Verification

Suppose every `order` has `total_amount` and `order_items` has `quantity * unit_price`:

```sql
SELECT
    o.order_id,
    o.total_amount,
    COALESCE(
        SUM(oi.quantity * oi.unit_price),
        0
    ) AS calculated_total
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount <>
       COALESCE(SUM(oi.quantity * oi.unit_price), 0);
```

If zero rows return, totals match under the expression and rounding rules used. For money, agree on line-level vs. order-level rounding; this raw expression applies no automatic business rounding rule.

### 11.3. Never Reconcile Outside a Transaction Without Accounting for Concurrency

If concurrent writers are active, a reconciliation query can observe a valid snapshot at one point while another transaction is midway through a multi-step flow. Specify isolation level and reconciliation timing.

## 12. Triggers and Before/After DML Invariants

Triggers can modify data or write audit rows during `INSERT`/`UPDATE`/`DELETE`. DML tests must observe side effects as well.

### 12.1. Audit Trigger for UPDATE

PostgreSQL:

```sql
CREATE OR REPLACE FUNCTION audit_inventory_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO inventory_audit (
        product_id,
        old_quantity,
        new_quantity,
        action_name
    )
    VALUES (
        OLD.product_id,
        OLD.quantity,
        NEW.quantity,
        'UPDATE'
    );

    RETURN NEW;
END;
$$;

CREATE TRIGGER inventory_update_audit
AFTER UPDATE OF quantity ON inventory
FOR EACH ROW
EXECUTE FUNCTION audit_inventory_change();
```

Test:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = :product_id;

SELECT COUNT(*)
FROM inventory_audit
WHERE product_id = :product_id
  AND action_name = 'UPDATE';

ROLLBACK;
```

Verify the exact number of audit rows matches the number of inventory rows actually updated. For row-level triggers, updating 10 rows creates 10 audit rows.

### 12.2. Verify Triggers Do Not Fire When UPDATE Matches Nothing

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = -999;

SELECT COUNT(*)
FROM inventory_audit
WHERE product_id = -999;

ROLLBACK;
```

Expected: zero inventory rows updated and zero audit rows. However, statement-level triggers can still fire once even when zero rows changed; understand your DBMS trigger model.

### 12.3. Triggers Must Handle Multiple Rows

SQL Server triggers fire per statement; the `inserted` and `deleted` tables can hold multiple rows. Never write SQL Server triggers assuming only one row exists.

PostgreSQL, Oracle, MySQL, and SQLite differ in row/statement trigger timing and transition tables. Test with multi-row `UPDATE`/`DELETE`, not just single rows.

### 12.4. Avoid Side Effects That Cannot Roll Back

Audit tables in the same database and transaction roll back with the DML. However, if a trigger calls an external service or emits a non-transactional message, rolling back the database will not undo that external side effect.

The outbox pattern is safer: write an event to an outbox table within the same transaction, then let a worker publish it after commit.

## 13. Testing Multi-Row UPDATE and DELETE

A DML statement can affect multiple rows even if the author intended one.

### 13.1. Controlled Multi-Row UPDATE

```sql
UPDATE inventory
SET
    quantity = quantity + 5,
    version = version + 1
WHERE product_id IN (101, 102, 103)
RETURNING product_id, quantity, version;
```

Tests must compare the actual set of returned `product_id`s against the expected set, not merely count rows.

If one ID does not exist, only two rows return. Depending on the contract, that may be success or failure. Define explicitly whether all IDs are required to exist.

### 13.2. Multi-Row DELETE

```sql
DELETE FROM inventory
WHERE product_id IN (101, 102)
RETURNING product_id;
```

Verify:

- Deleted ID set is exact.
- Other IDs untouched.
- FK side effects are right.
- Audit counts match.
- Target rows no longer exist afterward.

### 13.3. Comparing Result Sets

In application tests, convert returned IDs into a set and compare against the expected set. Do not rely on `RETURNING`/`OUTPUT` ordering without supporting `ORDER BY` rules.

## 14. Transactions, Savepoints, and Rollback on Assertion Failure

A DML test should isolate data and clean up safely.

### 14.1. General Transaction Pattern

```text
BEGIN TRANSACTION

    prepare fixture
    verify initial state

    run INSERT / UPDATE / DELETE
    verify row count and returned values
    verify post-operation invariants

    if all pass:
        ROLLBACK or COMMIT per test goal
    if any assertion fails:
        ROLLBACK and report test failure
```

In unit/integration tests, rollback usually keeps the database clean. Commit-durability tests must commit and inspect from a separate transaction/connection.

### 14.2. Savepoints

Use savepoints to test an expected failure while continuing inside an outer transaction:

```sql
BEGIN;

SAVEPOINT before_invalid_update;

UPDATE inventory
SET quantity = -10
WHERE product_id = 1;

-- If the constraint rejects it, roll back to savepoint.
ROLLBACK TO SAVEPOINT before_invalid_update;

SELECT quantity
FROM inventory
WHERE product_id = 1;

ROLLBACK;
```

Error-state handling and syntax differ. PostgreSQL requires rolling back to a savepoint after an error before continuing; never assume all DBMSs silently skip a failed statement identically.

### 14.3. Testing Failure Paths Is Mandatory

Do not test only the happy path. Test:

- `UNIQUE` violation.
- `CHECK` violation.
- `FK` violation.
- Insufficient stock.
- Stale version.
- Nonexistent target.
- Trigger raising an error.
- Timeout / deadlock.
- Mid-flight failure in a multi-step transaction.

After every failure, verify data is never left half-written.

## 15. Testing Concurrency and Race Conditions

Before/after checks on a single connection do not prove safety under concurrent transactions.

### 15.1. Race Condition in Stock Checks

Current stock is 5. Two transactions both read 5:

- Transaction A wants to deduct 4.
- Transaction B wants to deduct 4.
- Both see sufficient stock.
- With plain `SELECT` then unconditional `UPDATE`, both proceed on stale state.

Use an `UPDATE` with an atomic predicate:

```sql
UPDATE inventory
SET quantity = quantity - :amount
WHERE product_id = :product_id
  AND :amount > 0
  AND quantity >= :amount;
```

With `CHECK (quantity >= 0)`, the DBMS protects state. Under contention, one operation waits or fails the predicate once the lock releases. The application must handle the outcome cleanly.

### 15.2. Two-Connection Test

A concurrency test should:

1. Create one product with stock 5.
2. Open two independent connections.
3. Simultaneously request each connection to deduct 4.
4. Commit/rollback per result.
5. Assert at most one deduction succeeded.
6. Assert final stock is non-negative.
7. Assert audit/order allocations exist only for the winning operation.

You cannot prove race-condition safety with a sequential single-connection test.

### 15.3. Unique Constraints Are Concurrency Barriers

Unsafe pattern:

```sql
SELECT COUNT(*)
FROM products
WHERE sku = 'SKU-900';

-- If count = 0 then INSERT
```

Two transactions can both read `count = 0` and both `INSERT`. Only a `UNIQUE` constraint provides the final guarantee. The application should map unique conflicts according to business rules.

### 15.4. Isolation Levels Do Not Replace Constraints

`SERIALIZABLE` can detect/surface serialization errors requiring retries, yet `UNIQUE`/`FK`/`CHECK` remain the proper way to declare schema invariants. Never drop constraints just because a high isolation level is used.

### 15.5. Retries Must Be Safe

When retrying after a deadlock or serialization failure:

- The failed transaction must roll back.
- The entire transaction logic must re-execute per contract.
- Never dispatch external side effects before commit.
- Use idempotency keys when clients may retry.
- Never assume every database error is retryable.

## 16. Testing Idempotency and Repeated Operations

A request may be re-sent due to timeouts or network drops. Tests must verify the effects of repeated `INSERT`/`UPDATE`/`DELETE`.

### 16.1. INSERT with an Idempotency Key

Example request table:

```sql
CREATE TABLE payment_requests (
    request_key TEXT PRIMARY KEY,
    account_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`UNIQUE`/`PRIMARY KEY` on `request_key` blocks recording the same request twice. Conflict handling must still verify whether a retried payload matches the original request rather than silently ignoring every duplicate.

### 16.2. Repeated UPDATE

This statement:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 10;
```

is not idempotent: running it twice deducts two units.

Whereas setting an absolute state:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = 100
  AND status = 'PENDING';
```

is safer to retry, though you must check rowcounts and prior state. A retry can return 0 rows because the status already transitioned.

### 16.3. Repeated DELETE

`DELETE` on the same key deletes one row the first time and zero rows the second time. APIs should specify whether the second call returns idempotent success or not-found.

## 17. Before/After Checks by Operation Type

| DML | Before | After |
|---|---|---|
| `INSERT` | Business key non-conflicting, parent FKs exist, valid input, authorized | One new row, valid ID/defaults, expected side effects, invariants hold |
| `UPDATE` | Target exists, state allows transition, version matches, valid input | Right new values, out-of-scope rows unchanged, version/audit right |
| `DELETE` | Target exists, deletion allowed, FK dependents handled | Target gone, cascade/restrict/set-null right, zero orphans, audit right |
| Batch DML | Input key set defined, partial-success policy clear | Right row set affected, none missing/extra, batch invariants hold |
| Multi-table transaction | All initial preconditions and permissions satisfied | All tables transition together; no partial commit |

## 18. Comparing Testing Approaches Across Five DBMSs

Invariant principles stay identical, while assertion syntax, DML output, transactions, and constraints differ.

### 18.1. PostgreSQL

Strengths:

- `RETURNING` for `INSERT`/`UPDATE`/`DELETE`.
- `CHECK`/`UNIQUE`/`FK` constraints and `DEFERRABLE` constraints for supported types.
- `DO` blocks / PL/pgSQL for assertions via `RAISE EXCEPTION`.
- Transactional DDL for many commands.
- MVCC and isolation levels.

Post-check example:

```sql
UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 1
RETURNING product_id, quantity;
```

PL/pgSQL assertion:

```sql
DO $$
DECLARE
    v_count INTEGER;
BEGIN
    SELECT COUNT(*)
    INTO v_count
    FROM inventory
    WHERE quantity < 0;

    IF v_count > 0 THEN
        RAISE EXCEPTION 'Negative inventory detected';
    END IF;
END;
$$;
```

Note: when a statement errors inside a transaction, the transaction enters an aborted state until full rollback or rollback to a savepoint.

### 18.2. MySQL

In MySQL, use InnoDB when OLTP transactions, foreign keys, and row locking are needed.

```sql
START TRANSACTION;

UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 1
  AND quantity >= 2;

SELECT product_id, quantity
FROM inventory
WHERE product_id = 1;

ROLLBACK;
```

MySQL 8.x lacks general DML `RETURNING` like PostgreSQL; applications re-`SELECT` inside the same transaction or inspect generated keys / affected rows as applicable.

`CHECK` constraints are enforced starting in MySQL 8.0.16; older versions parse and silently ignore `CHECK`. Always check your actual version.

Complex assertions are typically done in the test harness or stored procedures with `SIGNAL`:

```sql
DELIMITER //

CREATE PROCEDURE assert_inventory_nonnegative()
BEGIN
    IF EXISTS (
        SELECT 1
        FROM inventory
        WHERE quantity < 0
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Negative inventory detected';
    END IF;
END//

DELIMITER ;
```

`SIGNAL` works in stored programs per MySQL rules; it is not portable syntax.

Many DDL statements trigger an implicit commit. Never place `ALTER TABLE` mid-transaction and expect `ROLLBACK` to revert the schema.

### 18.3. SQL Server

SQL Server uses T-SQL, `OUTPUT`, and `TRY/CATCH/THROW`:

```sql
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.inventory
    SET quantity = quantity - 2
    OUTPUT
        deleted.quantity AS old_quantity,
        inserted.quantity AS new_quantity
    WHERE product_id = 1
      AND quantity >= 2;

    IF @@ROWCOUNT <> 1
        THROW 51000, 'Expected one inventory row', 1;

    IF EXISTS (
        SELECT 1
        FROM dbo.inventory
        WHERE quantity < 0
    )
        THROW 51001, 'Negative inventory detected', 1;

    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
```

`OUTPUT` `inserted`/`deleted` can return before/after state. When `OUTPUT` runs with triggers, understand what state `OUTPUT` reflects relative to `AFTER` trigger mutations; if post-trigger final state is needed, re-`SELECT` after the statement.

SQL Server does not support deferrable constraints like PostgreSQL or Oracle. Constraints are checked per engine rules during statement execution.

### 18.4. Oracle

Oracle uses PL/SQL for assertions:

```sql
DECLARE
    v_count NUMBER;
BEGIN
    UPDATE inventory
    SET quantity = quantity - 2
    WHERE product_id = 1
      AND quantity >= 2;

    IF SQL%ROWCOUNT <> 1 THEN
        RAISE_APPLICATION_ERROR(
            -20001,
            'Expected one inventory row'
        );
    END IF;

    SELECT COUNT(*)
    INTO v_count
    FROM inventory
    WHERE quantity < 0;

    IF v_count > 0 THEN
        RAISE_APPLICATION_ERROR(
            -20002,
            'Negative inventory detected'
        );
    END IF;

    ROLLBACK;
END;
/
```

Oracle provides `SQL%ROWCOUNT` for DML affected counts in PL/SQL and `RETURNING INTO` for retrieving values.

DDL triggers implicit commits; DML transaction tests must not mix DDL mid-transaction and expect full rollback. Oracle supports `DEFERRABLE` constraints when explicitly declared and configured.

### 18.5. SQLite

SQLite supports transactions and `CHECK`/`UNIQUE`/`FOREIGN KEY`, though foreign key enforcement must be enabled per connection:

```sql
PRAGMA foreign_keys = ON;

BEGIN IMMEDIATE;

UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 1
  AND quantity >= 2;

SELECT product_id, quantity
FROM inventory
WHERE product_id = 1;

ROLLBACK;
```

SQLite 3.35+ supports `RETURNING`:

```sql
UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 1
RETURNING product_id, quantity;
```

SQLite has no native stored procedures or PL/SQL / T-SQL assertion blocks. Assertions usually live in the application test harness; you can also use temporary tables with `CHECK` constraints to turn test failures into constraint errors.

SQLite allows multiple readers yet only one concurrent writer at a time. `BEGIN IMMEDIATE` acquires the write lock upfront to avoid read-to-write upgrade failures; it does not turn SQLite into a parallel multi-writer engine.

## 19. Constraint and Transaction Feature Matrix

| Feature | PostgreSQL | MySQL/InnoDB | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| `CHECK` | Yes | Enforced from 8.0.16 | Yes | Yes | Yes |
| `UNIQUE` | Yes | Yes | Yes | Yes | Yes |
| `FOREIGN KEY` | Yes | Yes with InnoDB | Yes | Yes | Yes, must enable enforcement |
| `DEFERRABLE` constraints | Several types | Not generally | No | Yes for supported types | FKs can be deferred |
| Transactional DML | Yes | Yes with InnoDB | Yes | Yes | Yes |
| Transactional DDL | Many DDL | Many DDL implicit commit | Many DDL, with exceptions | DDL implicit commit | Many DDL transactional |
| DML output | `RETURNING` | Not general like PG | `OUTPUT` | `RETURNING INTO` | `RETURNING` from 3.35 |
| Assertion block | PL/pgSQL `DO` | Stored program/`SIGNAL` or harness | T-SQL `THROW` | PL/SQL `raise_application_error` | Test harness |

This is a directional guide. Verify each constraint type, DDL command, engine, and version.

## 20. Testing Multi-Row Triggers and Side-Effect Order

DML tests should include both single-row and multi-row statements.

### 20.1. Why Single-Row Tests Are Insufficient

Triggers or stored routines often accidentally assume a single row:

- A SQL Server trigger reads a scalar value from `inserted`.
- A trigger skips rows in a batch.
- An audit writes one event even when `UPDATE` modifies multiple rows.
- An accumulation variable gets overwritten per row.
- A trigger runs at statement level while tests assumed row level.

### 20.2. Batch Test

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity + 1
WHERE product_id IN (1, 2, 3)
RETURNING product_id, quantity;

SELECT COUNT(*)
FROM inventory_audit
WHERE action_name = 'UPDATE'
  AND product_id IN (1, 2, 3);

ROLLBACK;
```

If the audit trigger is row-level and all three rows meet its condition, expect 3 audit events. If designed as statement-level, the contract differs; test accordingly.

### 20.3. Do Not Assume Trigger Order Unless Guaranteed by the DBMS

When multiple triggers share the same timing and event, execution order may differ or require explicit configuration. Never write invariants relying on trigger order not guaranteed by DBMS docs.

## 21. Testing Invariants Across Order State Transitions

Another example is a state workflow:

```text
DRAFT -> CONFIRMED -> PAID -> SHIPPED -> COMPLETED
                 \-> CANCELLED (if permitted by policy)
```

Not every transition is valid. For example:

- `DRAFT -> CONFIRMED`: valid when at least one order line exists.
- `CONFIRMED -> PAID`: valid when payment is confirmed.
- `PAID -> CANCELLED`: requires a refund workflow.
- `SHIPPED -> DRAFT`: normally invalid.

### 21.1. Update with Precondition

```sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id
  AND status = 'DRAFT'
  AND EXISTS (
      SELECT 1
      FROM order_items
      WHERE order_items.order_id = orders.order_id
  );
```

Postconditions:

- Only a `DRAFT` order with at least one item transitions.
- An itemless order remains unchanged.
- `PAID`/`SHIPPED` orders are not rolled backward.
- If auditing is required, exactly one transition event is recorded.

### 21.2. State Transition Table

You can store valid transitions in a table:

```sql
CREATE TABLE allowed_order_transitions (
    from_status TEXT NOT NULL,
    to_status TEXT NOT NULL,
    PRIMARY KEY (from_status, to_status)
);
```

Services or triggers can check state pairs. Tests must cover both valid and invalid transitions, including NULL or unrecognized prior states.

### 21.3. Do Not Test Only the Final State

If an order jumps directly from `DRAFT -> PAID`, the final status `PAID` looks valid to a `CHECK` constraint while skipping `CONFIRMED` and payment rules. Verify **transitions**, not just value domains.

## 22. Checking Invariants on Monetary Data

Money requires explicit precision and rounding rules.

Example order total:

\[
Total = \sum_i Quantity_i \times UnitPrice_i
\]

Questions to lock down:

- Round per line or only at the total?
- Tax calculated before or after discount?
- Can lines use different currencies?
- How many decimal places per currency?
- Price snapshotted at order creation or read live?
- Does updating an order item update the order total in the same transaction?

Tests should use fractional values that expose rounding differences rather than easy-to-compute integers.

### 22.1. Checking Aggregates After UPDATE

```sql
SELECT
    o.order_id,
    o.total_amount,
    ROUND(
        COALESCE(
            SUM(oi.quantity * oi.unit_price),
            0
        ),
        2
    ) AS expected_total
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = :order_id
GROUP BY o.order_id, o.total_amount;
```

This illustrates a two-decimal rounding rule; real systems must apply the exact agreed tax and currency rules.

## 23. Checking Audits, Outbox, and Events

When `INSERT`/`UPDATE`/`DELETE` must emit an audit or event, that belongs to the postcondition.

### 23.1. Audit Rows

For example, after a price `UPDATE`:

- Exactly one audit event exists for the change.
- `old_value` matches the prior price.
- `new_value` matches the updated price.
- `actor_id` and timestamp are populated.
- Event links to the right `product_id`.

Do not only assert `COUNT(*) = 1`; inspect event contents.

### 23.2. Outbox Event in the Same Transaction

A transaction can update an order and insert an event:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id
  AND status = 'DRAFT';

INSERT INTO outbox_events (
    aggregate_type,
    aggregate_id,
    event_type,
    payload
)
VALUES (
    'Order',
    :order_id,
    'OrderConfirmed',
    :payload
);

COMMIT;
```

Tests must verify:

- If `UPDATE` fails, no outbox event exists.
- If `INSERT` into outbox fails, `UPDATE` also rolls back.
- On commit, both the new status and the event exist.
- Consumers handle duplicate deliveries idempotently.

Never call an external API directly from a trigger and assume a transaction rollback will undo the network call.

## 24. Designing Test Fixtures and Data Isolation

### 24.1. Use Isolated Data per Test

Avoid hardcoded SKUs that collide with other tests on a shared database. Use namespaces, `test_run_id`s, or unique per-test keys.

### 24.2. Do Not Rely on Contiguous Generated IDs

Identities and sequences leave gaps after rollbacks or caching. Never assert `next_id == prev_id + 1`. Verify that the ID exists, is unique, and links properly.

### 24.3. Fixture Rollback

When every operation in a test runs on the same connection/transaction, rollback cleans up data. However:

- Some DDL triggers implicit commits.
- Commit-durability tests must commit.
- External side effects do not roll back.
- Connection pools can reuse connections carrying stale session state.

Define transaction boundaries clearly and reset session state.

### 24.4. Parallel Tests

Two tests sharing a fixed SKU or account collide. Use isolated fixtures or dedicated schemas/databases rather than relying on test execution order.

## 25. Comparing DML Testing Across Five DBMSs

| Aspect | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Old/new rows in DML | `RETURNING` for after state; trigger `OLD`/`NEW` | Trigger `OLD`/`NEW`; `SELECT` after DML | `OUTPUT deleted`/`inserted` | `RETURNING INTO`; trigger `:OLD`/`:NEW` | `RETURNING` after state; trigger `OLD`/`NEW` |
| Procedural assertions | `DO`/PLpgSQL `RAISE` | Procedure + `SIGNAL` | `IF`/`THROW` | PL/SQL `raise_application_error` | Test harness |
| Rowcount check | Driver rowcount / `GET DIAGNOSTICS` | `ROW_COUNT()` / driver | `@@ROWCOUNT` | `SQL%ROWCOUNT` | `changes()` / driver |
| Rollback testing | `BEGIN`/`ROLLBACK`, `SAVEPOINT` | `START TRANSACTION`/`ROLLBACK` | `BEGIN TRAN`/`ROLLBACK` | DML transactions, `COMMIT`/`ROLLBACK` | `BEGIN`/`ROLLBACK`/`SAVEPOINT` |
| Multi-row triggers | Row/statement triggers | Row triggers | Statement triggers, `inserted`/`deleted` sets | Row/statement/compound triggers | Row triggers |
| DDL rollback | Many DDL transactional | Many DDL implicit commit | Many DDL transactional with exceptions | DDL implicit commit | Many DDL transactional |

**Rowcounts do not share identical semantics across every DBMS and driver.** Inspect final state and use `OUTPUT`/`RETURNING` or in-transaction `SELECT` where needed.

## 26. Common Testing Pitfalls

1. **Checking only that the statement threw no error.** It can update the wrong rows or wrong values.
2. **Checking only rowcount.** Row counts do not prove post-operation values are right.
3. **SELECT-check then unlocked UPDATE.** Introduces race conditions.
4. **Ignoring out-of-scope rows.** A missing `WHERE` filter can corrupt rows en masse.
5. **Testing only single rows.** Batch/trigger bugs surface only on multi-row changes.
6. **Ignoring FK side effects.** `CASCADE`/`SET NULL`/`RESTRICT` can mutate or block related records.
7. **Skipping negative paths.** `CHECK`/`UNIQUE`/`FK`/triggers can fail unexpectedly.
8. **Swallowing exceptions.** Tests report green despite aborted transactions.
9. **Rolling back the wrong transaction.** Fixtures leak or changes commit prematurely.
10. **Putting DDL in a transaction and assuming every DB rolls back DDL.** MySQL/Oracle have implicit commits.
11. **Asserting contiguous IDs as an invariant.** Sequences legitimately have gaps.
12. **Skipping concurrency tests.** Two writers can break invariants while single-threaded tests pass.
13. **Not verifying version increments.** Lost updates go unnoticed.
14. **Checking only audit row count.** `old`/`new`/`actor` contents can still be wrong.
15. **Not testing multi-row triggers.** SQL Server triggers can mishandle multi-row `inserted`/`deleted` sets.
16. **Treating `rowcount = 0` as always an error.** It may be an already-applied idempotent operation.
17. **Confusing hard delete with soft delete.** Data may still remain in storage.
18. **Checking only totals.** Two individual rows can be wrong while their sum cancels out.
19. **Skipping rounding checks.** Totals drift on fractional edge cases.
20. **Running tests on SQLite and extrapolating to server DBMSs.** Locking, types, constraints, and SQL semantics differ.
21. **Not isolating fixtures.** Parallel tests collide.
22. **Emitting events before commit.** Consumers receive events for rolled-back transactions.
23. **Using `SELECT COUNT(*)` to guard uniqueness.** Only `UNIQUE` constraints protect under concurrency.
24. **Skipping authorization checks.** DML succeeds technically while the caller lacked permission to modify/delete.
25. **Not checking data after triggers.** Final persisted values can differ from raw DML inputs.

## 27. Sample Test Suite for INSERT, UPDATE, DELETE

This suite uses a simple table to show how to structure tests.

### 27.1. Schema

```sql
CREATE TABLE test_items (
    item_id INTEGER PRIMARY KEY,
    item_code TEXT NOT NULL UNIQUE,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

### 27.2. Test INSERT

**Arrange:**

```sql
BEGIN;

INSERT INTO test_items(item_id, item_code, quantity)
VALUES (1, 'ITEM-1', 10);
```

**Act:**

```sql
INSERT INTO test_items(item_id, item_code, quantity)
VALUES (2, 'ITEM-2', 5);
```

**Assert:**

```sql
SELECT COUNT(*) FROM test_items WHERE item_id = 2;
SELECT quantity FROM test_items WHERE item_id = 2;
```

Expected: count = 1, quantity = 5. Then roll back fixture.

Negative case: try inserting a duplicate `item_code` and verify the original row is unchanged.

### 27.3. Test UPDATE

**Arrange:** item 1 has `quantity = 10`.

**Act:**

```sql
UPDATE test_items
SET quantity = quantity - 3
WHERE item_id = 1
  AND quantity >= 3;
```

**Assert:**

```sql
SELECT quantity
FROM test_items
WHERE item_id = 1;
```

Expected: `quantity = 7`; item 2 stays 5; no negative quantities exist.

Negative case: try subtracting 100 and verify zero rows updated or constraint rejects per test design.

### 27.4. Test DELETE

**Arrange:** item 2 exists.

**Act:**

```sql
DELETE FROM test_items
WHERE item_id = 2;
```

**Assert:**

```sql
SELECT COUNT(*)
FROM test_items
WHERE item_id = 2;
```

Expected: count = 0; item 1 still exists with `quantity = 10` in independent tests.

### 27.5. Check Full-Table Invariants After Every Operation

```sql
SELECT COUNT(*) AS invalid_rows
FROM test_items
WHERE item_code IS NULL
   OR quantity IS NULL
   OR quantity < 0;
```

Expected `invalid_rows = 0`. Even with `CHECK`/`NOT NULL` in place, this query serves as an extra check in tests and reconciliations.

## 28. Organizing Tests at the Application Layer

SQL tests can be driven from Java/JUnit, Python/pytest, or equivalent frameworks.

### 28.1. Arrange – Act – Assert

A readable test has three sections:

- **Arrange:** create fixtures and confirm initial state.
- **Act:** execute one DML operation.
- **Assert:** verify postconditions, invariants, and side effects.

Pseudo-Java example:

```java
@Test
void decrementInventoryPreservesNonNegativeInvariant() {
    // Arrange
    long productId = insertProductWithStock(10);

    // Act
    int affected = repository.decrementStock(productId, 3);

    // Assert
    assertEquals(1, affected);
    assertEquals(7, repository.findStock(productId));
    assertTrue(repository.countNegativeStock() == 0);
}
```

In practice, tests use proper transaction/fixture cleanup and verify repository behavior against the real DBMS.

### 28.2. Testing Expected Errors

Example:

```java
assertThrows(
    DataIntegrityViolationException.class,
    () -> repository.insertDuplicateSku("SKU-100")
);
```

After the exception, verify original data remains intact. Do not check only the wrapper exception class; drivers/frameworks wrap exceptions, so inspect `SQLSTATE`/vendor codes when precise classification is needed.

### 28.3. Property-Based Testing

For quantity invariants:

```text
For all initial stock q >= 0
and deduction d > 0:

if d <= q:
    operation succeeds and new stock = q - d
if d > q:
    operation never makes stock negative
```

Property-based tests generate many `(q, d)` pairs across the domain—especially 0, 1, large numbers, and integer/decimal limits.

### 28.4. Mutation Testing

Check test-suite strength by intentionally injecting bugs into experimental code/queries:

- Drop the `WHERE` condition.
- Flip `-` to `+`.
- Stop incrementing `version`.
- Skip writing the audit row.
- Change `ON DELETE RESTRICT` to `CASCADE` in a test schema.

If tests still pass, the test suite does not observe enough behavior.

## 29. Investigation Workflow When an Invariant Breaks

When you discover corrupted state, do not merely patch the row and ignore the cause.

1. Record the record key and related transaction/request IDs.
2. Identify which invariant broke.
3. Compare before/after state from audits or logs if available.
4. Inspect the DML statement and predicates.
5. Inspect triggers, cascades, and stored procedures.
6. Inspect transaction boundaries and commit/rollback behavior.
7. Inspect concurrent writers, retries, and isolation levels.
8. Identify which connection or replica served reads and writes.
9. Build a minimal reproducible fixture test.
10. Fix the root cause and add a regression test.
11. Reconcile affected data through an approved remediation procedure.

Never treat application logs as sole proof of database state; a transaction may have rolled back after the application logged "processed."

## 30. Quick Reference Table

| Term | Remember |
|---|---|
| Invariant | Condition that must always hold |
| Precondition | Condition required before the operation |
| Postcondition | Expected state after the operation |
| `INSERT` | Check uniqueness, FKs, defaults, new row, and side effects |
| `UPDATE` | Check old/new values, target scope, version, and invariants |
| `DELETE` | Check permissions, FK policy, orphans, audit, and remaining rows |
| `CHECK` | Row-level invariant |
| `UNIQUE` | No duplicate keys |
| `FOREIGN KEY` | Valid references |
| Transaction | Group of changes committing/rolling back atomically |
| Savepoint | Local rollback point inside a transaction |
| `RETURNING` | Returns DML data in supporting PostgreSQL/SQLite |
| `OUTPUT` | Returns `inserted`/`deleted` in SQL Server |
| `RETURNING INTO` | Captures DML values in PL/SQL |
| Rowcount | Useful yet varies in semantics across drivers/DBMSs |
| Trigger | Side effects must be tested |
| Multi-row DML | Test row sets, not just single rows |
| Concurrency | Test with multiple connections |
| Optimistic version | Detects lost updates |
| Idempotency | Handles repeated requests safely |
| Reconciliation | Queries auditing invariants |
| Fixture | Isolated test data with cleanup |
| Negative test | Proves invalid actions are rejected cleanly with no partial state |

## 31. Exercises with Solutions

Exercises use PostgreSQL syntax unless another DBMS is named. When running on another engine, substitute its corresponding DML output/transaction syntax.

### Exercise 1. Distinguish Invariant and Precondition

**Question:** What are "balance is non-negative" and "source account has at least 100 before transfer"?

**Answer:** non-negative balance is an invariant; having at least 100 before transferring is a precondition of that specific operation.

### Exercise 2. Checking Unique SKU Before INSERT

**Answer:**

```sql
SELECT COUNT(*)
FROM products
WHERE sku = 'SKU-300';
```

The pre-insert count should be 0, yet a `UNIQUE` constraint must still guard against race conditions between the check and `INSERT`.

### Exercise 3. Checking INSERT Postconditions

**Answer:** after insert, verify exactly one row exists for the business key, ID/defaults are right, FKs are valid, and contracted side effects exist.

### Exercise 4. Why Does SELECT-Then-INSERT Race?

**Answer:** two transactions can both read "not found" and both insert. Only a `UNIQUE` constraint prevents duplicates.

### Exercise 5. Checking CHECK on Quantity

**Answer:**

```sql
quantity INTEGER NOT NULL CHECK (quantity >= 0)
```

Test both valid values and negative values; after rejection, verify no negative state was saved.

### Exercise 6. UPDATE Subtracting 3 from Stock

**Answer:**

```sql
UPDATE inventory
SET quantity = quantity - 3
WHERE product_id = :id
  AND quantity >= 3;
```

Then verify the new value, unrelated rows, and invariants.

### Exercise 7. What Does UPDATE Returning Rowcount 0 Mean?

**Answer:** the row was not found, the precondition failed, the version was stale, or it reflects driver rowcount semantics. Define the contract and inspect the cause.

### Exercise 8. Testing Optimistic Concurrency

**Answer:**

```sql
UPDATE inventory
SET quantity = :new_quantity,
    version = version + 1
WHERE product_id = :id
  AND version = :expected_version;
```

Success must affect one row, increment `version` by one, and never overwrite a newer version.

### Exercise 9. Why Is Rowcount = 1 Not Enough?

**Answer:** the statement could have written the wrong value or hit the wrong record. Verify postconditions and out-of-scope rows.

### Exercise 10. DELETE RESTRICT While Inventory Exists

**Answer:** deleting the product is rejected; both product and inventory remain intact.

### Exercise 11. What Must DELETE CASCADE Tests Verify?

**Answer:** parent row disappears, all expected child rows are deleted, unrelated rows remain untouched, and audit side effects are accurate.

### Exercise 12. What Schema Condition Does DELETE SET NULL Require?

**Answer:** the FK column must be nullable; after deleting the parent, child rows remain with the FK set to NULL.

### Exercise 13. Which DML Implements Soft Delete?

**Answer:** typically an `UPDATE` setting `deleted_at`/`active`, not a physical `DELETE`. Tests must verify the row still exists and is excluded from default queries.

### Exercise 14. Which Invariants Apply to a Funds Transfer?

**Answer:** each account balance stays non-negative; total funds are conserved; exact source, destination, and amount; both updates commit or roll back atomically.

### Exercise 15. Why Is a Matching Total Balance Insufficient?

**Answer:** two accounts could receive wrong amounts while summing to the same total. Verify every individual postcondition.

### Exercise 16. What Must Audit Trigger Tests Check After UPDATE?

**Answer:** event count, `product_id`, `old_value`, `new_value`, actor, and timestamp per contract.

### Exercise 17. Can an UPDATE Matching Zero Rows Fire a Trigger?

**Answer:** row-level triggers have no rows to fire on; statement-level triggers can still fire. Depends on DBMS and trigger type.

### Exercise 18. How Must SQL Server Triggers Handle inserted/deleted?

**Answer:** treat them as sets that can contain multiple rows; never assign a scalar from `inserted`/`deleted` as if only one row ever existed.

### Exercise 19. Why Test Batch DML?

**Answer:** bugs in triggers, audits, aggregations, and `WHERE` scopes often appear only when multiple rows change at once.

### Exercise 20. How Does PostgreSQL Signal Assertion Failures?

**Answer:** PL/pgSQL `RAISE EXCEPTION` inside a `DO` block or function.

### Exercise 21. How Does SQL Server Signal Assertion Failures?

**Answer:** `THROW` in T-SQL, combined with `TRY/CATCH` and transaction rollback.

### Exercise 22. How Does Oracle Signal Assertion Failures?

**Answer:** `RAISE_APPLICATION_ERROR` inside a PL/SQL block.

### Exercise 23. How Does MySQL Raise Custom Errors in Procedures?

**Answer:** `SIGNAL SQLSTATE` inside a stored program.

### Exercise 24. Where Do SQLite Assertions Usually Live?

**Answer:** in the application test harness; SQLite has no native stored procedures or PL/SQL / T-SQL assertion blocks.

### Exercise 25. Does DDL Rollback Behave Identically Across All Five DBMSs?

**Answer:** No. Many MySQL DDL and Oracle DDL statements trigger implicit commits; PostgreSQL/SQLite/SQL Server support more transactional DDL, though every command should still be verified.

### Exercise 26. How Do You Test Two Transactions Deducting Stock Concurrently?

**Answer:** use two concurrent connections, initial stock 5, each deducting 4; verify at most one succeeds and final stock is non-negative.

### Exercise 27. Why Doesn't SELECT COUNT Then INSERT Prevent Duplicates?

**Answer:** race condition. A `UNIQUE` constraint must enforce uniqueness in the database.

### Exercise 28. What Must Transaction Retries Watch Out For?

**Answer:** roll back the failed transaction, re-run the entire transaction logic properly, never emit external side effects before commit, and use idempotency keys when needed.

### Exercise 29. Is Checking COUNT(*) = 1 Enough for Audits?

**Answer:** No. Verify old/new contents, actor, entity ID, and event type.

### Exercise 30. Outline Arrange–Act–Assert for Inventory UPDATE

**Answer:**
1. Arrange: create a product with stock 10.
2. Act: deduct 3 using an `UPDATE` with predicate `quantity >= 3`.
3. Assert: exactly one row updated, new stock is 7, version incremented properly, no negative rows exist, and other products remain unchanged.
4. Roll back / clean up fixtures per test strategy.

## 32. Conclusion

Checking invariants before and after `INSERT`, `UPDATE`, and `DELETE` proves data is not merely "writable," but **domain-valid and consistent after every mutation**.

A trustworthy test suite observes:

- Initial state and preconditions.
- Exact rows affected.
- Old/new values and postconditions.
- Constraints, foreign keys, triggers, and side effects.
- Transactions, rollbacks, and mid-operation failures.
- Concurrency, versioning, and repeated operations.
- Out-of-scope rows and tables remaining untouched.

Let constraints enforce the rules the database can guard, use transactions to group atomic changes, and write assertions verifying both postconditions and side effects. For multi-table or multi-writer workloads, test with real transactions and concurrent connections rather than running a sequential `SELECT` followed by an `UPDATE`.

**A DML operation is only valid when the resulting state satisfies all invariants, fulfills postconditions, and leaves zero partial mutations behind on failure.**

## References

- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): `CHECK`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and constraint deferral.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): `BEGIN`, `COMMIT`, `ROLLBACK`, and transactions.
- [PostgreSQL — RETURNING](https://www.postgresql.org/docs/current/dml-returning.html): retrieving data from `INSERT`/`UPDATE`/`DELETE`.
- [PostgreSQL — PL/pgSQL Errors and Messages](https://www.postgresql.org/docs/current/plpgsql-errors-and-messages.html): `RAISE` and error handling.
- [MySQL — InnoDB Transaction Model](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-model.html): transactions and concurrency.
- [MySQL — CHECK Constraints](https://dev.mysql.com/doc/refman/8.4/en/create-table-check-constraints.html): `CHECK` constraints and version support.
- [MySQL — SIGNAL Statement](https://dev.mysql.com/doc/refman/8.4/en/signal.html): raising errors in stored programs.
- [Microsoft Learn — OUTPUT Clause](https://learn.microsoft.com/en-us/sql/t-sql/queries/output-clause-transact-sql): `inserted`/`deleted` values from DML.
- [Microsoft Learn — TRY...CATCH](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/try-catch-transact-sql): error handling in T-SQL.
- [Oracle — Constraints](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/constraint.html): constraints and deferrable behavior.
- [Oracle — DML RETURNING Clause](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/INSERT.html): `RETURNING INTO` and DML.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): transaction modes and locking.
- [SQLite — Foreign Key Support](https://www.sqlite.org/foreignkeys.html): enabling and testing foreign key enforcement.
- [SQLite — RETURNING](https://www.sqlite.org/lang_returning.html): `RETURNING` clause and limitations.
- [OWASP — Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html): least privilege, data protection, and database security practices.
