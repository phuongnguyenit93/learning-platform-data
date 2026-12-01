# Raising Errors, Rollbacks, and Interactions with Constraints

A SQL trigger does more than automatically log history, normalize data, or update related tables. It can also **reject an operation** by raising an error. When that happens, you must understand three interacting layers of rules:

1. **The DML statement** the application sends to the database, such as `INSERT`, `UPDATE`, or `DELETE`.
2. **Triggers** fired by that statement, which can inspect `NEW`/`OLD`, write to other tables, or raise errors.
3. **Database constraints** such as `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY`, responsible for protecting valid data state.

If a trigger raises an error partway through updating multiple rows, do previously processed rows survive? Does an audit row inserted by a trigger remain? Does a trigger error behave differently from a `CHECK` or `FOREIGN KEY` error regarding rollback? If a constraint is deferred until `COMMIT`, what happens?

This lesson in the **Trigger** chapter of the Database SQL module clarifies those questions. Hands-on examples use **PostgreSQL**, which supports row/statement triggers, `RAISE EXCEPTION` in PL/pgSQL, `SAVEPOINT`, `DEFERRABLE` constraints, and *constraint triggers*. Other DBMSs have distinct syntax and support levels, compared at the end.

**Core idea:** triggers run inside the transaction context of the calling statement. In PostgreSQL, if an unhandled error causes a statement to fail, transactional changes made by both the statement and its triggers are reverted. A trigger never automatically spawns an "independent sub-transaction" to retain partial updates when its parent statement fails.

## 1. Three Validation Layers

Consider the command:

```sql
INSERT INTO orders (order_id, customer_id, amount, status)
VALUES (101, 1, 120, 'new');
```

A system can validate at three layers:

| Layer | Example | Strengths | Limitations |
| --- | --- | --- | --- |
| Application | Disallow negative amounts in the UI form | Early feedback, good UX | Does not protect data across other clients or write paths |
| Database constraint | `CHECK (amount > 0)`, `FOREIGN KEY` | Protects data right in the database across all applications | Cannot easily express state transitions or multi-table rules |
| Trigger | Reject `paid → new` transition, write audit | Can compare `OLD`/`NEW` and coordinate multiple actions | Complex, engine-dependent, potential performance/surprise costs |

All three layers can coexist. However, whenever a rule can be expressed cleanly as a **declarative constraint**, prefer the constraint.

For example:

```sql
amount NUMERIC(12,2) NOT NULL CHECK (amount > 0)
```

is clearer and usually safer than writing a custom trigger just to check `NEW.amount > 0`. The database natively understands and enforces constraints via internal mechanisms, whereas triggers are procedural code developers must maintain.

Triggers fit better for rules such as:

- Preventing status transitions from `paid` back to `new`.
- Normalizing an input value before saving, if permitted by the business contract.
- Writing an audit record in the same transaction.
- Reacting to table events that declarative SQL cannot directly describe.

## 2. When Does a Trigger Execute?

PostgreSQL defines these key timings:

- `BEFORE`: before the corresponding row operation.
- `AFTER`: after the row operation has been processed, per PostgreSQL trigger mechanics.
- `INSTEAD OF`: typically used on views to execute replacement logic.

There are also two granularities:

- `FOR EACH ROW`: executes once for **each affected row**.
- `FOR EACH STATEMENT`: executes per **statement**, even when the statement affects 0 rows, subject to trigger-type rules.

### 2.1. Conceptual Flow of an INSERT

```mermaid
flowchart TD
  A["Application sends INSERT"] --> B["Applicable BEFORE trigger"]
  B --> C{"Did trigger raise an error?"}
  C -- Yes --> X["Statement fails; transactional changes reverted"]
  C -- No --> D["Check constraints and apply change"]
  D --> E{"Constraint or operation error?"}
  E -- Yes --> X
  E -- No --> F["Applicable AFTER trigger"]
  F --> G{"Did AFTER trigger raise an error?"}
  G -- Yes --> X
  G -- No --> H["Statement completes"]
  H --> I{"Transaction COMMITted?"}
  I -- No / ROLLBACK --> J["Revert transaction changes"]
  I -- Yes --> K["Changes are durable"]
```

This diagram illustrates the mental model, **not an exhaustive ordering of every internal step**. PostgreSQL has multiple constraint types, triggers, post-statement checks, and deferred triggers. In particular, `FOREIGN KEY` and certain constraints may be enforced via internal triggers, while `DEFERRABLE` constraints wait until transaction end.

The core rule holds: **a statement succeeds only when all required checks for that point pass**; the transaction commits only when any deferred checks also pass.

### 2.2. BEFORE ROW Triggers Can Modify NEW

For `INSERT` or `UPDATE` in PostgreSQL:

```sql
-- Inside a BEFORE ROW trigger:
NEW.some_column := ...;
RETURN NEW;
```

`RETURN NEW` allows the row to proceed with the updated values. Returning `NULL` from a `BEFORE ROW` trigger **skips the operation for that row**. This differs completely from raising an error and can make DML appear to "succeed" while silently skipping rows, so use it cautiously.

For `DELETE`, the relevant row variable is `OLD`; a `BEFORE DELETE` trigger normally returns `OLD` to permit deletion.

For `AFTER ROW` triggers, the function's return value is ignored. Functions commonly return `NULL` to indicate they do not replace a row, yet **`RAISE EXCEPTION` inside an AFTER trigger still aborts the entire statement**.

### 2.3. Do Not Rely on Trigger Order to Salvage Failed Logic

A table can have multiple triggers on the same event and timing. PostgreSQL runs same-kind triggers in alphabetical order by name, yet you must never build business logic assuming "the audit trigger already committed before the validation trigger"—both still live in the same transaction.

With internal constraints, `BEFORE`/`AFTER`, statement triggers, and deferred triggers, exact execution order can be intricate. Focus on **final invariants and atomicity**, not on trying to "log early to keep audit rows" inside a transaction that fails later.

## 3. Setting Up the PostgreSQL Practice Dataset

The examples use a dedicated schema `demo_trigger_356`. **Only run on a learning or sandbox database**, never in production or a shared schema.

### 3.1. Creating the Schema and Customers Table

```sql
CREATE SCHEMA demo_trigger_356;

CREATE TABLE demo_trigger_356.customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    customer_state TEXT NOT NULL
        CHECK (customer_state IN ('active', 'blocked'))
);

INSERT INTO demo_trigger_356.customers (
    customer_id, customer_name, customer_state
)
VALUES
    (1, 'An', 'active'),
    (2, 'Binh', 'blocked');
```

The table has two customers; the `blocked` status simply illustrates room for business-rule expansion and is not enforced against order creation in the main examples.

### 3.2. Creating the Orders Table with Declarative Constraints

```sql
CREATE TABLE demo_trigger_356.orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    order_state TEXT NOT NULL DEFAULT 'new',
    note TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_demo356_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES demo_trigger_356.customers(customer_id),

    CONSTRAINT ck_demo356_order_amount
        CHECK (amount > 0),

    CONSTRAINT ck_demo356_order_state
        CHECK (order_state IN ('new', 'paid', 'void'))
);
```

Protection rules:

- `PRIMARY KEY(order_id)`: no two orders may share an ID.
- `NOT NULL`: customer key, amount, and state cannot be omitted.
- `FOREIGN KEY`: each order's `customer_id` must reference an existing customer.
- `CHECK (amount > 0)`: positive amount.
- `CHECK (order_state IN (...))`: state must belong to the allowed set.

Notably, `CHECK` on amount and state are **declarative constraints**, needing no custom trigger.

### 3.3. Creating the Audit Table

```sql
CREATE TABLE demo_trigger_356.order_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id INTEGER NOT NULL,
    action_name TEXT NOT NULL,
    old_state TEXT,
    new_state TEXT,
    old_amount NUMERIC(12,2),
    new_amount NUMERIC(12,2),
    logged_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

The audit table intentionally omits a `FOREIGN KEY` to `orders` so it can log successful `DELETE` operations too. Audit records written by triggers still share **the same transaction** as the order modification.

**Do not use contiguous `audit_id` increments as proof that every event committed.** PostgreSQL sequences/identities do not guarantee gapless numbers when transactions roll back.

## 4. BEFORE Trigger Raising an Error with Details

Suppose we add sample rules:

- An order cannot have `amount > 1000` in this practice API.
- Transitioning order status from `paid` back to `new` is forbidden.

These are **rules specific to this sample dataset**, not universal SQL rules or rules for every e-commerce system.

### 4.1. Creating the Trigger Function

```sql
CREATE OR REPLACE FUNCTION demo_trigger_356.validate_order()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.amount > 1000 THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'ORDER_AMOUNT_LIMIT_EXCEEDED',
            DETAIL = format(
                'order_id=%s, amount=%s, max_allowed=1000',
                NEW.order_id, NEW.amount
            ),
            HINT = 'Split the transaction or use a separate approval workflow.';
    END IF;

    IF TG_OP = 'UPDATE'
       AND OLD.order_state = 'paid'
       AND NEW.order_state = 'new'
    THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'PAID_ORDER_CANNOT_RETURN_TO_NEW',
            DETAIL = format('order_id=%s', NEW.order_id);
    END IF;

    RETURN NEW;
END;
$$;
```

In this function:

- `NEW` is the row about to be saved after `INSERT` or `UPDATE`.
- `OLD` is available when `TG_OP='UPDATE'`.
- `TG_OP` identifies the operation kind.
- `RAISE EXCEPTION` raises an error, halting normal execution.
- `ERRCODE='P0001'` is the default SQLSTATE commonly used for PL/pgSQL `RAISE EXCEPTION` calls without a custom code.
- `MESSAGE`, `DETAIL`, and `HINT` help callers diagnose and handle the failure.

In the sample, checking `TG_OP='UPDATE'` first avoids accessing `OLD` during `INSERT`.

### 4.2. Attaching the BEFORE ROW Trigger

```sql
CREATE TRIGGER trg_demo356_validate_order
BEFORE INSERT OR UPDATE
ON demo_trigger_356.orders
FOR EACH ROW
EXECUTE FUNCTION demo_trigger_356.validate_order();
```

Now every order `INSERT`/`UPDATE` passes through this function. For `DELETE`, this validation trigger is not invoked.

**Why BEFORE?** We want to reject invalid rows early before performing the write operation. Even so, "early" does not mean earlier rows in the same statement survive: if any row fails the statement, PostgreSQL reverts transactional changes across **the entire statement**.

### 4.3. Why Not Use AFTER to Validate State Transitions?

`AFTER` can also raise errors and trigger rollbacks. However, when a rule only inspects a single row's `OLD`/`NEW`, `BEFORE ROW` clearly expresses **rejecting before saving**.

Conversely, `AFTER` fits writing audits, maintaining related tables, or checking conditions requiring the post-write state. Choose trigger timing based on semantic intent—never on a false belief that AFTER triggers commit independently.

## 5. AFTER Trigger Writing an Audit Can Still Cause Rollback

We will add an audit trigger for `INSERT`, `UPDATE`, and `DELETE`. To test an error occurring **after the audit row is written**, our example intentionally includes a marker `note='SIMULATE_AFTER_ERROR'`: if that marker appears on the new row, the function inserts the audit and then raises an exception.

This marker is strictly for **rollback experiments**; never put note-driven error simulation into production applications.

### 5.1. Creating the Audit Function

```sql
CREATE OR REPLACE FUNCTION demo_trigger_356.audit_order()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO demo_trigger_356.order_audit (
            order_id, action_name, new_state, new_amount
        )
        VALUES (
            NEW.order_id, TG_OP, NEW.order_state, NEW.amount
        );

    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO demo_trigger_356.order_audit (
            order_id, action_name,
            old_state, new_state, old_amount, new_amount
        )
        VALUES (
            NEW.order_id, TG_OP,
            OLD.order_state, NEW.order_state,
            OLD.amount, NEW.amount
        );

    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO demo_trigger_356.order_audit (
            order_id, action_name, old_state, old_amount
        )
        VALUES (
            OLD.order_id, TG_OP, OLD.order_state, OLD.amount
        );
    END IF;

    IF TG_OP IN ('INSERT', 'UPDATE')
       AND NEW.note = 'SIMULATE_AFTER_ERROR'
    THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'SIMULATED_AFTER_TRIGGER_FAILURE',
            DETAIL = format('order_id=%s', NEW.order_id);
    END IF;

    RETURN NULL;
END;
$$;
```

### 5.2. Attaching the AFTER ROW Trigger

```sql
CREATE TRIGGER trg_demo356_audit_order
AFTER INSERT OR UPDATE OR DELETE
ON demo_trigger_356.orders
FOR EACH ROW
EXECUTE FUNCTION demo_trigger_356.audit_order();
```

On a successful `INSERT`, the audit function adds one row. On a successful `UPDATE`, it adds one row carrying old/new state. On a successful `DELETE`, it adds an audit of the deleted row.

Inside an `AFTER ROW` trigger, `RETURN NULL` does not skip the order operation; the return value is ignored.

### 5.3. A Valid INSERT

```sql
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state, note
)
VALUES (101, 1, 120, 'new', 'Sample order');

SELECT order_id, customer_id, amount, order_state
FROM demo_trigger_356.orders
ORDER BY order_id;
```

Result: order 101 with amount 120.

```sql
SELECT
    order_id,
    action_name,
    old_state,
    new_state,
    old_amount,
    new_amount
FROM demo_trigger_356.order_audit
ORDER BY audit_id;
```

One audit row for `order_id=101` with `action_name='INSERT'` and `new_amount=120`. In an autocommit client, the `INSERT` committed on success; inside an explicit transaction, the audit becomes durable only when that transaction commits.

### 5.4. Valid UPDATE with Audit

```sql
UPDATE demo_trigger_356.orders
SET amount = 130,
    order_state = 'paid'
WHERE order_id = 101;
```

This succeeds because it doesn't exceed 1000 and doesn't transition `paid → new`. The audit logs `UPDATE` with `old_amount=120`, `new_amount=130`, `old_state='new'`, and `new_state='paid'`.

Now `orders` has order 101 in state `paid` with amount 130.

## 6. CHECK, FOREIGN KEY, UNIQUE, and Trigger Errors

Our dataset now has four distinct error sources. The examples below should be **run individually**, as each intentionally triggers an error; do not paste them all into one transaction without handling rollbacks.

### 6.1. CHECK Error

```sql
-- INTENTIONAL ERROR: amount must be positive.
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (201, 1, 0, 'new');
```

PostgreSQL rejects this due to `ck_demo356_order_amount`. `0 > 0` is false.

Even if the `BEFORE trigger` did not raise an error, the DBMS still evaluates `CHECK` and rejects the row. You don't need a redundant trigger just to enforce `CHECK(amount>0)`.

### 6.2. FOREIGN KEY Error

```sql
-- INTENTIONAL ERROR: customer_id = 999 does not exist.
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (202, 999, 50, 'new');
```

Because `customers` has no customer 999, `fk_demo356_order_customer` rejects the operation.

In PostgreSQL, FKs use internal constraint triggers to enforce referential integrity. Even if an audit trigger happened to execute before the FK error was raised in some execution path, **any audit row written in that statement rolls back** when the statement fails. Never rely on internal ordering to preserve audits of uncommitted changes.

### 6.3. PRIMARY KEY / UNIQUE Error

```sql
-- INTENTIONAL ERROR: order_id=101 already exists.
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (101, 1, 50, 'new');
```

`PRIMARY KEY(order_id)` requires unique identifiers. PostgreSQL's SQLSTATE for `unique_violation` is `23505`.

### 6.4. Error from BEFORE Trigger

```sql
-- INTENTIONAL ERROR: 1500 exceeds the sample trigger limit of 1000.
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (203, 1, 1500, 'new');
```

This row **does not violate `CHECK(amount>0)`**, yet `validate_order()` rejects it with message `ORDER_AMOUNT_LIMIT_EXCEEDED`.

This shows how an operation can satisfy every simple constraint and still fail a trigger rule.

### 6.5. Error from State Transition Rule

Order 101 is currently `paid`. Try:

```sql
-- INTENTIONAL ERROR: cannot revert paid back to new.
UPDATE demo_trigger_356.orders
SET order_state = 'new'
WHERE order_id = 101;
```

`CHECK(order_state IN (...))` **allows the value `new`**, but the trigger sees `OLD.order_state='paid'` and `NEW.order_state='new'`, so it raises an exception.

Row 101 remains `paid` after statement rollback.

### 6.6. Common SQLSTATE Codes to Know

| PostgreSQL SQLSTATE | Common error name | Example |
| --- | --- | --- |
| `23502` | `not_null_violation` | Missing required column |
| `23503` | `foreign_key_violation` | Referencing non-existent customer |
| `23505` | `unique_violation` | Duplicate `order_id` |
| `23514` | `check_violation` | `amount <= 0` violates CHECK |
| `P0001` | `raise_exception` | Trigger explicitly called `RAISE EXCEPTION` |
| `40001` | `serialization_failure` | Transaction must retry due to serializable conflict |
| `40P01` | `deadlock_detected` | Database detected a lock cycle |
| `25P02` | `in_failed_sql_transaction` | Issuing SQL inside an already-aborted PostgreSQL transaction |

Not every `P0001` error represents the same business error. When applications need error classification, design stable error codes/messages and distinguish SQLSTATE, constraint names, and error locations as needed. Never rely solely on string-matching translated or arbitrarily formatted text.

## 7. What Happens When One Row in a Multi-Row INSERT Fails?

Suppose two orders are inserted in **the same statement**:

```sql
-- INTENTIONAL ERROR: the second row is rejected by the trigger.
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES
    (211, 1, 60,   'new'),
    (212, 1, 1500, 'new');
```

Row 211 is valid; row 212 violates the trigger limit. Outcome in PostgreSQL:

- The **entire statement fails**.
- Order 211 is not kept merely because it may have been processed before 212.
- Order 212 does not exist.
- No transactional audit rows generated for this statement are committed.
- Unless an enclosing handler catches/recovers from the error, the transaction enters an aborted state requiring rollback or rolling back to a savepoint.

This is **statement atomicity**. Never treat `INSERT ... VALUES (...), (...)` as a loop of individually auto-committing inserts.

### 7.1. Checking After the Failed Statement

In a `psql` client with autocommit, each statement is its own transaction; after the error you can run:

```sql
SELECT order_id
FROM demo_trigger_356.orders
WHERE order_id IN (211, 212)
ORDER BY order_id;
```

The result is **0 rows**.

Inside an explicit `BEGIN` block, PostgreSQL requires `ROLLBACK` before running another SELECT:

```sql
ROLLBACK;

SELECT order_id
FROM demo_trigger_356.orders
WHERE order_id IN (211, 212);
```

The result is still **0 rows**.

### 7.2. Did the BEFORE Trigger Already Run for Row 211?

Internal processing order, triggers, and constraint checks across multiple rows depend on statement and plan details; never build application logic assuming row 211 "definitely ran before" row 212 in every case.

What is guaranteed is: **no transactional changes from the failed statement persist**.

## 8. AFTER Trigger Writes Audit Then Raises an Error: Both Roll Back

We programmed the `SIMULATE_AFTER_ERROR` marker in `audit_order()`. Test it:

```sql
-- INTENTIONAL ERROR AFTER AUDIT INSERT.
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state, note
)
VALUES
    (221, 1, 80, 'new', 'SIMULATE_AFTER_ERROR');
```

Logically:

1. The BEFORE trigger sees amount 80 is valid and permits it.
2. The `orders` row is processed.
3. The AFTER trigger inserts a row into `order_audit`.
4. The AFTER trigger executes `RAISE EXCEPTION`.
5. Both the `orders` insert and the `order_audit` insert in this statement are rolled back.

After handling the failed transaction, inspect:

```sql
SELECT *
FROM demo_trigger_356.orders
WHERE order_id = 221;

SELECT *
FROM demo_trigger_356.order_audit
WHERE order_id = 221;
```

Neither table has **any committed row**.

### 8.1. Two Rows, Error in One Row's AFTER Trigger

```sql
-- INTENTIONAL ERROR:
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state, note
)
VALUES
    (222, 1, 40, 'new', 'Normal'),
    (223, 1, 70, 'new', 'SIMULATE_AFTER_ERROR');
```

Even though audits for 222 and 223 were inserted as triggers ran, an error from the AFTER trigger fails **the entire statement**. Order 222 is not saved individually.

### 8.2. Why Are Audits of Failed Operations Not Retained?

The audit writes via `INSERT` into a normal PostgreSQL table inside the same transaction. On rollback, both transactional changes are reverted together.

This is **desirable for auditing committed changes**, keeping the audit table free of entries describing updates that never actually existed.

If business rules require **recording every failed attempt**, even when the data transaction rolls back, use application logs, a deliberately independent logging service/channel, or a suitable observability pipeline. You cannot insert a row into a same-transaction audit table and expect it to survive that transaction's rollback.

## 9. Statement Rollback and Transaction Rollback Are Two Different Scopes

Distinguish between:

- **Rollback of a failed statement**: changes produced by that statement are discarded.
- **Rollback of the entire transaction**: reverts all transactional changes in the uncommitted transaction.
- **Rollback to a savepoint**: reverts only changes after the savepoint, keeping earlier work in the transaction if recovery is valid.
- **Commit**: makes changes durable once all required checks, including deferred constraints, succeed.

### 9.1. A Transaction with Two Statements Where the Second Fails

Example:

```sql
BEGIN;

INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (231, 1, 40, 'new');

-- INTENTIONAL ERROR:
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (232, 1, 1500, 'new');

-- Cannot continue normal PostgreSQL commands after an error.
ROLLBACK;
```

Insert 231 **succeeded provisionally inside the transaction**, not yet committed. When statement 232 fails, the PostgreSQL transaction enters an aborted state. After `ROLLBACK`, neither 231 nor 232 exists.

If you replace `ROLLBACK` with a naive `COMMIT` in an aborted PostgreSQL transaction, the database cannot commit unhandled failures; never think "COMMIT after an error" saves order 231.

### 9.2. What Happens If You SELECT After a Statement Error?

Inside an aborted transaction:

```text
ERROR: current transaction is aborted,
commands ignored until end of transaction block
SQLSTATE 25P02
```

This is standard PostgreSQL behavior. You must run `ROLLBACK` or roll back to a savepoint created **before the failing statement** to restore a valid state.

### 9.3. Autocommit Affects Error Scope

When a client/driver runs in autocommit mode, each statement executes and commits as its own transaction:

```text
Valid INSERT order 241 → statement commits
Failed INSERT order 242 → only this statement fails
```

Already-committed order 241 **is not rolled back** when a later statement in a separate transaction fails.

Thus, placing the exact same two `INSERT` statements **inside vs. outside `BEGIN...COMMIT`** changes how much work survives when the second fails. Never read SQL lines without checking client transaction boundaries.

### 9.4. Deleting an Order Then Rolling Back

With existing order 101:

```sql
BEGIN;

DELETE FROM demo_trigger_356.orders
WHERE order_id = 101;

-- Inside this transaction, row 101 is deleted and the DELETE audit is recorded.
ROLLBACK;
```

After rollback, order 101 still exists and the temporary DELETE audit is gone. This illustrates that audit triggers do not commit independently.

## 10. SAVEPOINT: Keeping Work Before an Error

`SAVEPOINT` sets a marker inside a transaction. If a later statement fails, you can roll back to that marker and keep earlier work.

### 10.1. Example: Recovering from a Trigger Error

```sql
BEGIN;

INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (301, 1, 50, 'new');

SAVEPOINT before_risky_insert;

-- INTENTIONAL ERROR: amount exceeds trigger limit.
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (302, 1, 2000, 'new');

-- After the error, roll back to the savepoint.
ROLLBACK TO SAVEPOINT before_risky_insert;

INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (303, 1, 70, 'new');

RELEASE SAVEPOINT before_risky_insert;

COMMIT;
```

Outcome after commit:

- Order **301 exists**.
- Order **302 does not exist**.
- Order **303 exists**.
- Audits for 301 and 303 exist; audit for 302 does not.

`ROLLBACK TO SAVEPOINT` restores transaction state to right before insert 302 **without ending the entire transaction**. The transaction can then proceed.

### 10.2. SAVEPOINT Is Not an Independent Commit

`RELEASE SAVEPOINT` **does not commit** work performed inside the savepoint. If you run `ROLLBACK` on the outer transaction after releasing, all uncommitted changes—including orders 301 and 303—are reverted.

SAVEPOINT defines a **recoverable rollback scope**, not independent durability.

### 10.3. Nested Savepoints

```sql
BEGIN;

SAVEPOINT sp_outer;
-- Work A

SAVEPOINT sp_inner;
-- Work B

ROLLBACK TO SAVEPOINT sp_inner;
-- Reverts B, keeps A.

RELEASE SAVEPOINT sp_inner;
RELEASE SAVEPOINT sp_outer;

COMMIT;
```

This is a syntax skeleton; comments perform no DML. When designing pipelines, use savepoints intentionally for steps allowed to fail independently—never to silently swallow all data violations.

### 10.4. Is Continuing After an Error Right for Business Logic?

Keeping orders 301 and 303 when 302 fails is not always right. If a batch must **succeed all-or-nothing**, the correct action is to roll back the entire transaction and fail the batch.

SAVEPOINT fits when the business contract **permits skipping individual failing rows** while reporting rejections. When full-batch atomicity is required, never use savepoints to mask bad data.

## 11. PL/pgSQL EXCEPTION: Recovery via Internal Subtransaction

Inside a PL/pgSQL block containing an `EXCEPTION` section, PostgreSQL uses an internal subtransaction to roll back persistent changes made **within that block** when a matching error is caught.

### 11.1. Example DO Block Catching a Specific Error

```sql
DO $$
BEGIN
    BEGIN
        INSERT INTO demo_trigger_356.orders (
            order_id, customer_id, amount, order_state
        )
        VALUES (321, 1, 1500, 'new');

    EXCEPTION
        WHEN SQLSTATE 'P0001' THEN
            RAISE NOTICE
                'Order 321 was rejected by trigger rule';
    END;

    INSERT INTO demo_trigger_356.orders (
        order_id, customer_id, amount, order_state
    )
    VALUES (322, 1, 80, 'new');
END;
$$;
```

In an autocommit client with no other errors:

- Inserting 321 is rejected by the trigger, and changes inside the `EXCEPTION` block are rolled back.
- `RAISE NOTICE` emits a notice—**not a `RAISE EXCEPTION`**—so the `DO` block itself does not fail.
- Inserting 322 after the `EXCEPTION` block executes normally.
- When the transaction containing `DO` commits, order 322 and its audit are saved.

### 11.2. Why Catch a Specific SQLSTATE?

`WHEN SQLSTATE 'P0001'` catches errors with that SQLSTATE, which in our example could cover multiple trigger messages. In a real API, assign distinct custom error codes and classify errors cleanly in the caller per contract.

Catching all errors via `WHEN OTHERS` and acting as if "nothing went wrong" is dangerous: it can swallow unique violations, FK errors, broken business invariants, or programming bugs.

### 11.3. What Gets Rolled Back in an EXCEPTION Block?

Table modifications made inside `BEGIN ... EXCEPTION` are rolled back when the handler runs. **PL/pgSQL variables** may retain values assigned before the error depending on block semantics; never confuse in-function variable state with committed database state.

`RAISE NOTICE` does not write an independent transactional audit row. Client notices or server logs are not durable, transactional records.

### 11.4. EXCEPTION Does Not Allow COMMIT Inside Triggers

A PostgreSQL trigger function cannot arbitrarily `COMMIT` or `ROLLBACK` its enclosing transaction. An `EXCEPTION` block creates an **internal** error-handling scope, not an auto-committing independent transaction.

If an application needs to decide "continue or roll back the batch," place that decision at the caller transaction layer or in procedures permitted to manage transactions in supported PostgreSQL contexts—never try to COMMIT inside a trigger.

## 12. Rollback of Audits, Sequences, and External Side Effects

Not everything occurring during trigger execution rolls back like a regular PostgreSQL table row.

### 12.1. Regular Table Writes Are Transactional

```sql
INSERT INTO demo_trigger_356.order_audit (...);
```

When executed by a trigger inside a transaction that later rolls back, the audit row rolls back together with the business data.

That ensures audits of **committed changes** are never polluted by failed statements.

### 12.2. Sequences and Identities Can Skip Numbers

`audit_id` is an identity column backed by a sequence. An audit insert consumes the next sequence value **even if the statement later fails**.

Consequently, audit IDs can contain gaps:

```text
audit_id: 1, 2, 5, 8, ...
```

This does not necessarily indicate unauthorized audit deletion. In PostgreSQL, sequences are not gapless transactional counters.

**Never use sequence ID numbers to infer exact counts of successful transactions or committed rows.**

### 12.3. Sending Emails, Calling HTTP, or Writing to External Systems

If a trigger (directly or indirectly via an extension) fires external side effects—such as sending emails or HTTP requests—a database `ROLLBACK` **cannot guarantee** the external system can undo that effect.

```text
BEGIN
  INSERT order
  trigger calls email API
  another trigger raises error
ROLLBACK database
  → order does not exist
  → email may have already been sent
```

This is a dangerous design. Use the **transactional outbox** pattern instead:

1. Write both the order and an outbox row in **the same transaction**.
2. Only after commit, an independent worker reads the outbox to call external services.
3. The worker uses idempotency keys and retries because message delivery can also fail or repeat.

If the transaction rolls back, both order and outbox row roll back, so the worker never sees an unconfirmed event.

### 12.4. PostgreSQL NOTIFY Is Commit-Coupled

PostgreSQL `NOTIFY` delivers notifications to listeners only when the issuing transaction **commits**; if the transaction rolls back, notifications from it are not delivered.

This is helpful, yet **does not turn NOTIFY into a durable queue**. Listeners can disconnect, and payload/channel sizes are limited. For critical financial or order workflows requiring recovery, store events in an outbox table or a proper durable message broker.

### 12.5. Logging Errors Requires Separate Protection

An application needing to record **rejected attempts** can write a log after catching the error and rolling back the transaction, or send telemetry to a dedicated observability store built to retain failures. This is distinct from auditing **successfully committed changes**.

Separate the requirements:

| Log type | Goal | Design suggestion |
| --- | --- | --- |
| Committed-change audit | Who changed what, from old value to new value | Audit table in the same transaction |
| Failed-operation log | Why and in what context a command was rejected | Application log / controlled separate write path |
| External integration events | Trigger downstream services after commit | Transactional outbox + worker |
| Operational metrics | Count errors/latency without altering business state | Independent monitoring/telemetry |

Do not try to make one single transactional audit table solve all four goals without analyzing rollback behavior.

## 13. Which Fires First: Triggers or Constraints?

When a row undergoes `INSERT` or `UPDATE`, PostgreSQL executes user triggers alongside internal checks.

A practical map:

| Component | Purpose | On error |
| --- | --- | --- |
| `BEFORE ROW` trigger | Modify `NEW` or reject early | `RAISE EXCEPTION` fails the statement |
| `NOT NULL` and `CHECK` | Enforce row attributes declaratively | Statement is rejected |
| `PRIMARY KEY` / `UNIQUE` | Enforce uniqueness | Statement is rejected; if deferrable, may check at deferred point |
| `FOREIGN KEY` | Enforce parent–child references | Can fail at statement or deferred check time |
| `AFTER ROW` trigger | Audit or react after row operation | Errors also fail the statement |
| `AFTER STATEMENT` trigger | React to the whole statement | Errors fail the statement |
| Deferred constraints / constraint triggers | Check rules at a later milestone | Can fail `SET CONSTRAINTS IMMEDIATE` or `COMMIT` |

**Do not read this table as a rigid, fixed event schedule** for all triggers and constraints. PostgreSQL implements some constraints with internal triggers, supports deferred triggers, allows `BEFORE` triggers to alter `NEW`, and has complex DML edge cases.

### 13.1. There Is No Rule That "Triggers Always Beat Constraints"

For an order with `amount=0`, our trigger doesn't complain because `0 > 1000` is false, while `CHECK(amount>0)` rejects it.

For an order with `amount=1500`, `CHECK(amount>0)` passes, while our trigger rejects it.

For an order missing customer `customer_id=999`, the FK rejects it. When one statement simultaneously violates multiple rules, **which error surfaces first can depend on execution details**; never treat error precedence as a guaranteed business contract.

### 13.2. CHECK with NULL

An easily overlooked detail: in SQL semantics, `CHECK` accepts expressions evaluating to **TRUE or UNKNOWN (NULL)**. Hence:

```sql
CHECK (amount > 0)
```

**does not prohibit `amount` from being NULL**. In our table, we also declare:

```sql
amount NUMERIC(12,2) NOT NULL
```

to require a value.

Similarly, standard `UNIQUE` constraints in PostgreSQL have specific rules for `NULL`. When a column is part of a mandatory identifier, `NOT NULL` prevents ambiguous states; PostgreSQL also supports `NULLS NOT DISTINCT` when NULLs should intentionally collide in uniqueness checks.

### 13.3. BEFORE Triggers Can Normalize Before CHECK

To see this mechanism without affecting `orders`:

```sql
CREATE TABLE demo_trigger_356.product_codes (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    CONSTRAINT ck_demo356_sku_normalized
        CHECK (sku = UPPER(BTRIM(sku)))
);

CREATE OR REPLACE FUNCTION demo_trigger_356.normalize_product_sku()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.sku := UPPER(BTRIM(NEW.sku));
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_demo356_normalize_sku
BEFORE INSERT OR UPDATE
ON demo_trigger_356.product_codes
FOR EACH ROW
EXECUTE FUNCTION demo_trigger_356.normalize_product_sku();
```

Test it:

```sql
INSERT INTO demo_trigger_356.product_codes (product_id, sku)
VALUES (1, ' ab-01 ');

SELECT * FROM demo_trigger_356.product_codes;
-- sku has been normalized to AB-01.
```

The `BEFORE ROW` trigger edits `NEW.sku` before the row is validated and stored against `CHECK` and `UNIQUE`.

Continue:

```sql
-- INTENTIONAL unique ERROR: after normalization both have sku AB-01.
INSERT INTO demo_trigger_356.product_codes (product_id, sku)
VALUES (2, 'Ab-01');
```

The trigger normalizes to `AB-01`; `UNIQUE(sku)` rejects it. **Triggers do not replace constraints**: one layer normalizes data, and the other enforces uniqueness after normalization.

**Warning:** uppercasing/trimming only makes sense if your SKU contract permits it. Never normalize case-sensitive IDs automatically. In multilingual systems, collations and Unicode rules must also be specified clearly.

## 14. DEFERRABLE: When Constraints Can Wait Until Transaction End

Some constraints do not need to hold immediately after every individual statement. This helps when a transaction performs multiple intermediate steps where validity holds only **at the end of the transaction**.

For instance, adding an employee referencing department 10, while inserting the employee first and the department second in the same transaction.

### 14.1. Immediate FK Constraints Check Early

With a default non-deferred FK:

```sql
CREATE TABLE demo_trigger_356.departments_immediate (
    department_id INTEGER PRIMARY KEY
);

CREATE TABLE demo_trigger_356.members_immediate (
    member_id INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL
        REFERENCES demo_trigger_356.departments_immediate(department_id)
);
```

Command:

```sql
-- INTENTIONAL ERROR if department 10 does not exist yet.
INSERT INTO demo_trigger_356.members_immediate
    (member_id, department_id)
VALUES (1, 10);
```

is rejected because the departments table lacks key 10, even if the application planned to insert the department in the very next statement.

You can fix this by inserting the department **before** the member. Many applications should prefer this clean write order rather than using deferred constraints unnecessarily.

### 14.2. FK DEFERRABLE INITIALLY DEFERRED

Create another pair of tables:

```sql
CREATE TABLE demo_trigger_356.departments_deferred (
    department_id INTEGER PRIMARY KEY,
    department_name TEXT NOT NULL
);

CREATE TABLE demo_trigger_356.members_deferred (
    member_id INTEGER PRIMARY KEY,
    department_id INTEGER NOT NULL,
    CONSTRAINT fk_demo356_member_department
        FOREIGN KEY (department_id)
        REFERENCES demo_trigger_356.departments_deferred(department_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

Now:

```sql
BEGIN;

INSERT INTO demo_trigger_356.members_deferred (
    member_id, department_id
)
VALUES (1, 10);

-- Temporarily inside the transaction, department 10 does not exist yet.
INSERT INTO demo_trigger_356.departments_deferred (
    department_id, department_name
)
VALUES (10, 'Engineering');

COMMIT;
```

The transaction **commits successfully**: by the deferred check point, department 10 exists.

### 14.3. If You Forget the Parent Row, COMMIT Fails

```sql
BEGIN;

INSERT INTO demo_trigger_356.members_deferred (
    member_id, department_id
)
VALUES (2, 20);

-- INTENTIONAL ERROR AT COMMIT: department 20 does not exist.
COMMIT;
```

The `INSERT` statement completes because the FK is deferred, yet `COMMIT` cannot confirm a transaction violating the FK. The transaction fails and **member 2 is not committed**.

This highlights an important distinction between:

- "`INSERT` hasn't errored yet."
- "Data is valid to `COMMIT`."

**Statement success does not guarantee transaction commit**, especially when deferred checks are pending.

### 14.4. SET CONSTRAINTS IMMEDIATE Forces Early Checking

`SET CONSTRAINTS` controls constraints declared `DEFERRABLE` within a transaction:

```sql
BEGIN;

INSERT INTO demo_trigger_356.members_deferred
    (member_id, department_id)
VALUES (3, 30);

SAVEPOINT before_check;

-- INTENTIONAL ERROR: pending FK references non-existent department 30.
SET CONSTRAINTS ALL IMMEDIATE;

-- Recover from the check failure to continue.
ROLLBACK TO SAVEPOINT before_check;

INSERT INTO demo_trigger_356.departments_deferred
    (department_id, department_name)
VALUES (30, 'Finance');

COMMIT;
```

When switching from deferred to immediate, PostgreSQL checks pending changes; if invalid, `SET CONSTRAINTS ... IMMEDIATE` fails on the spot. `SAVEPOINT` lets you recover from that error and finish the transaction.

Here, after rolling back to the savepoint, the FK returns to deferred mode for the transaction, allowing department 30 to be inserted and committed.

**Not every constraint can be deferred.** `SET CONSTRAINTS ALL DEFERRED` only affects eligible constraints declared `DEFERRABLE`.

### 14.5. Constraints That Can Be Deferred in PostgreSQL

| Constraint type | Deferrable in PostgreSQL? | Notes |
| --- | --- | --- |
| `FOREIGN KEY` | Yes | `NO ACTION` supports deferral; `RESTRICT` has check-timing restrictions |
| `UNIQUE` | Yes, in eligible constraint syntax | Affects `ON CONFLICT` and checking overhead |
| `PRIMARY KEY` | Yes, in eligible constraint syntax | Primary keys are not deferred by default |
| `EXCLUDE` | Yes | Useful for specialized exclusion conditions |
| `CHECK` | No | Cannot make CHECK deferred via `SET CONSTRAINTS` |
| `NOT NULL` | Not via `DEFERRABLE` constraint mode | Cannot insert NULL and fix later expecting deferral |
| User-created constraint trigger | Yes, when declared appropriately | Supports `DEFERRABLE INITIALLY DEFERRED` |

Verify syntax and limits for your **exact PostgreSQL version**, especially when porting patterns to another DBMS.

### 14.6. NO ACTION and RESTRICT Are Not Identical When Deferred

For foreign keys, `NO ACTION` allows the referential check to be deferred if declared deferrable. `RESTRICT` enforces immediate rejection of the referenced action in applicable contexts and lacks `NO ACTION`'s deferral capability.

Never assume "both reject deleting a referenced parent row" means they behave identically when temporary mid-transaction violations are needed.

## 15. Constraint Triggers: Triggers That Can Be Deferred

PostgreSQL provides a special trigger form:

```sql
CREATE CONSTRAINT TRIGGER ...
AFTER ...
ON ...
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION ...;
```

This is a **constraint trigger**, differing from ordinary triggers in its ability to defer execution timing. In PostgreSQL, it is an `AFTER ROW` trigger on regular tables under supported conditions.

### 15.1. Example Rule: At Least One Doctor On Call

Create table:

```sql
CREATE TABLE demo_trigger_356.doctor_shifts (
    doctor_id INTEGER PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO demo_trigger_356.doctor_shifts (
    doctor_id, on_call
)
VALUES (10, TRUE), (20, TRUE);
```

Business rule:

> In this sample shift table, after every update transaction, **at least one doctor** must remain `on_call=TRUE`.

A standard per-row `CHECK` constraint cannot inspect the total count of matching rows across the table.

### 15.2. Writing the Validation Function

```sql
CREATE OR REPLACE FUNCTION demo_trigger_356.ensure_doctor_on_call()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM demo_trigger_356.doctor_shifts
        WHERE on_call
    ) THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0001',
            MESSAGE = 'AT_LEAST_ONE_DOCTOR_MUST_BE_ON_CALL';
    END IF;

    RETURN NULL;
END;
$$;
```

### 15.3. Attaching the Deferred Constraint Trigger

```sql
CREATE CONSTRAINT TRIGGER trg_demo356_at_least_one_oncall
AFTER INSERT OR UPDATE OR DELETE
ON demo_trigger_356.doctor_shifts
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION demo_trigger_356.ensure_doctor_on_call();
```

Suppose a transaction swaps who is on call:

```sql
BEGIN;

UPDATE demo_trigger_356.doctor_shifts
SET on_call = FALSE
WHERE doctor_id = 10;

UPDATE demo_trigger_356.doctor_shifts
SET on_call = TRUE
WHERE doctor_id = 20;

COMMIT;
```

At the end, someone is still on call, so it succeeds. Suppose another transaction turns both off:

```sql
BEGIN;

UPDATE demo_trigger_356.doctor_shifts
SET on_call = FALSE;

-- INTENTIONAL ERROR at deferred check time:
COMMIT;
```

When the constraint trigger runs and finds zero doctors on call, it raises an exception. The transaction fails to commit, preserving the prior state.

### 15.4. Constraint Triggers Do Not Automatically Guarantee Concurrency Safety

This is a **critical limitation**.

Suppose two transactions concurrently read the table where both A and B are on call:

```text
T1                              T2
------------------------------  ------------------------------
Reads: A, B both on call        Reads: A, B both on call
UPDATE A = FALSE                UPDATE B = FALSE
At check, T1 sees B still       At check, T2 sees A still
TRUE under its valid snapshot   TRUE under its valid snapshot
COMMIT                          COMMIT
```

Under insufficient isolation or locking, each transaction sees the other's row as unchanged/uncommitted at check time. Both pass a trigger using plain `SELECT NOT EXISTS`, leaving the final state with **nobody on call**.

An aggregate-checking trigger **does not automatically turn a check into a concurrency-safe invariant across transactions**.

For table-wide invariants like this, add:

- `SERIALIZABLE` isolation with proper serialization-failure handling and full-transaction retries.
- Locking a shared group/parent row before deciding, serializing writers in the same group.
- Alternative declarative data-model constraints if possible.
- Consistent transactional workflows enforced across all write paths.

**Never rely on a custom constraint trigger just because "it checks at COMMIT" while ignoring concurrent write races.**

### 15.5. Constraint Trigger WHEN Clauses Are Not Deferred the Same Way

For a constraint trigger with `WHEN (...)` in PostgreSQL, the `WHEN` condition is evaluated at the moment the row event fires; only if it evaluates true is the trigger queued for deferred execution.

Do not assume the `WHEN` expression itself is re-evaluated at commit against the final state. For rules inspecting **final table-wide state**, put the check inside the trigger function itself alongside proper concurrency controls.

### 15.6. A Trigger Can Execute Multiple Times in One Transaction

A `FOR EACH ROW` constraint trigger can be queued for multiple rows/events. A transaction updating 1,000 rows can trigger many validation calls—especially costly if each re-scans the whole table.

Thus, constraint triggers are not a free way to validate large aggregates. Weigh cost, concurrency mechanics, and group-level optimizations.

## 16. Which Rules Should Be Declarative vs. Triggers?

Examples:

| Rule | Preferred option | Why |
| --- | --- | --- |
| `amount > 0` | `CHECK` and `NOT NULL` | Single-row dependency, cleanly declarative |
| Unique `order_id` | `PRIMARY KEY` / `UNIQUE` | Database enforces uniqueness under write contention |
| `customer_id` exists in customers | `FOREIGN KEY` | Database manages references and required locks |
| Status belongs to fixed set | `CHECK` or suitable type | No procedural code required |
| Disallow `paid → new` | `BEFORE UPDATE` trigger or suitable DML/stored procedure predicate | Needs `OLD` vs. `NEW` comparison |
| Audit committed changes | `AFTER` trigger in transaction, or CDC with proper contract | Bound to committed changes |
| At least one doctor on call in shift group | Specialized concurrency/constraint model, optionally paired with constraint trigger | Multi-row rule needing race protection |
| Send email only after order commits | Outbox + worker | External side effects don't roll back |
| Block data from a specific API | API validation + DB constraints | Rules may vary by source |
| Prevent source version from decreasing | `UPDATE ... WHERE version < incoming`, UNIQUE, and proper transaction | Atomic check-and-write beats a trigger running SELECT first |

### 16.1. Pre-Write Trigger Checks Do Not Replace UNIQUE

A trigger check:

```sql
-- Conceptual anti-pattern: DO NOT use to guarantee uniqueness.
IF EXISTS (
    SELECT 1
    FROM demo_trigger_356.orders
    WHERE order_id = NEW.order_id
) THEN
    RAISE EXCEPTION 'Duplicate order';
END IF;
```

cannot prevent two concurrent transactions from both seeing "no order yet" and both inserting.

`PRIMARY KEY` / `UNIQUE` handles lock contention and must be the authoritative uniqueness guard. Triggers can add business messaging, never replace unique constraints.

### 16.2. Reference Checks via SELECT Do Not Replace FK

A trigger running:

```sql
SELECT 1 FROM customers WHERE customer_id = NEW.customer_id;
```

can race with another transaction deleting or altering the customer. `FOREIGN KEY` integrates the engine's locking and referential checks reliably.

### 16.3. Do Not Use AFTER Triggers to Self-Edit the Newly Written Row

In PostgreSQL, `AFTER` triggers cannot edit the processed row via `RETURN NEW`. To adjust values on the row currently being inserted/updated, use `BEFORE ROW` to modify `NEW`, avoiding a redundant second `UPDATE`.

An AFTER trigger issuing an `UPDATE` back onto the triggering table risks **trigger recursion**, loops, redundant audits, and extra lock overhead. If modifying the same or another table is genuinely needed, define explicit stopping conditions and analyze ordering and concurrency.

## 17. How Do ON CONFLICT and MERGE Interact with Triggers?

### 17.1. PostgreSQL UPSERT Can Fire Multiple Trigger Paths

With:

```sql
INSERT INTO demo_trigger_356.orders (
    order_id, customer_id, amount, order_state
)
VALUES (101, 1, 140, 'paid')
ON CONFLICT (order_id)
DO UPDATE SET
    amount = EXCLUDED.amount,
    order_state = EXCLUDED.order_state;
```

Because 101 already exists, PostgreSQL enters the `DO UPDATE` branch.

In PostgreSQL, `INSERT ... ON CONFLICT DO UPDATE` can run **row-level BEFORE INSERT** triggers on the proposed insert row and then **row-level BEFORE UPDATE** triggers on the conflicting row. Values modified by BEFORE INSERT triggers can affect `EXCLUDED`.

Therefore, **never assume an UPSERT fires strictly one single trigger type**. This matters whenever BEFORE triggers normalize keys, increment counters, or produce side effects.

In our dataset, `validate_order()` validates amount 140, and `audit_order()` logs the actual UPDATE action per trigger semantics. If any trigger raises an error, the upsert fails and no transactional changes persist.

### 17.2. DO NOTHING Does Not Mean No Triggers Run

An `INSERT ... ON CONFLICT DO NOTHING` can still invoke `BEFORE INSERT` triggers for proposed rows before the conflict is resolved. Hence, never treat "the BEFORE trigger ran" as proof that a row was inserted.

To audit changes **actually persisted**, use post-operation events and inspect commit outcomes rather than counting BEFORE trigger calls as successful inserts.

### 17.3. MERGE Has Multiple Action Branches

`MERGE` can execute `INSERT`, `UPDATE`, or `DELETE` branches based on match conditions. Row and statement triggers fire per executed action and DBMS/version rules; do not assume identical behavior to `INSERT...ON CONFLICT`.

If any `MERGE` branch hits a constraint or trigger error, `MERGE` must not leave partial transactional changes behind. Statement atomicity remains fundamental.

### 17.4. DEFERRABLE UNIQUE and ON CONFLICT

In PostgreSQL, a **deferrable** unique constraint cannot serve as the *conflict arbiter* for `INSERT ... ON CONFLICT DO UPDATE` the way a standard non-deferrable unique index can.

Choose uniqueness policies carefully: deferred uniqueness checks and key-based UPSERTs interact with restrictions. Never convert all unique constraints to `DEFERRABLE` without checking existing UPSERT/MERGE flows.

## 18. DELETE, CASCADE, and TRUNCATE Follow Different Trigger Paths

### 18.1. DELETE Fires DELETE Triggers

In our dataset, `audit_order()` handles `TG_OP='DELETE'`. Example:

```sql
BEGIN;

DELETE FROM demo_trigger_356.orders
WHERE order_id = 101;

-- DELETE audit is recorded provisionally in the same transaction.
ROLLBACK;
```

After rollback, order 101 remains and that transaction's DELETE audit disappears.

### 18.2. ON DELETE CASCADE Can Trigger Child-Table DML

When an FK specifies `ON DELETE CASCADE`, deleting a parent row causes the DBMS to delete matching child rows. In PostgreSQL, child modifications caused by referential actions fire applicable triggers on the child table.

If a child trigger raises an error, the parent deletion fails and transactional changes roll back.

**Never think deleting one parent row touches only one table.** Depending on FKs and triggers, one statement can ripple across multiple relations.

Our sample `orders` table uses an FK without CASCADE, so do not expect `ON DELETE CASCADE` behavior on this schema automatically.

### 18.3. TRUNCATE Is Not Equivalent to Row-by-Row DELETE

In PostgreSQL, `TRUNCATE` has its own trigger event:

```sql
CREATE TRIGGER some_trigger
AFTER TRUNCATE ON some_table
FOR EACH STATEMENT
EXECUTE FUNCTION some_trigger_function();
```

This is a **structural example** and cannot run on our lesson schema because `some_table` and the function do not exist.

`TRUNCATE` **does not fire `ON DELETE FOR EACH ROW` triggers** as though deleting row by row. An audit listening only to row-level DELETE misses `TRUNCATE`. Restrict TRUNCATE privileges and design auditing for all permitted data-modification paths.

### 18.4. Bulk Loads Also Require Trigger Awareness

When applications load data via bulk paths corresponding to `INSERT`, triggers execute per engine rules. Never assume all import utilities, replication streams, session modes, or admin tools follow identical normal trigger paths.

In PostgreSQL, firing mode and `session_replication_role` settings influence which triggers execute. For critical integrity rules, prefer constraints and privilege controls rather than relying solely on custom triggers never being bypassed.

## 19. Errors in Statement-Level Triggers and Multi-Row Operations

Row-level triggers run per row. Statement-level triggers run per statement and can aggregate or check the impact of an entire DML batch.

### 19.1. FOR EACH STATEMENT Does Not Mean "Only When Rows Match"

PostgreSQL example:

```sql
CREATE OR REPLACE FUNCTION demo_trigger_356.notice_order_update()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE NOTICE 'UPDATE statement sent to orders';
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_demo356_notice_update
AFTER UPDATE
ON demo_trigger_356.orders
FOR EACH STATEMENT
EXECUTE FUNCTION demo_trigger_356.notice_order_update();
```

Then:

```sql
UPDATE demo_trigger_356.orders
SET amount = amount
WHERE order_id = -999;
```

Zero rows match `-999`, yet the statement-level UPDATE trigger still emits `NOTICE` because the UPDATE statement executed.

A `NOTICE` does not abort the transaction. Replacing `RAISE NOTICE` with `RAISE EXCEPTION` would fail the statement even though zero rows were updated.

### 19.2. Statement Triggers Can Roll Back the Entire Batch

If an `AFTER STATEMENT` trigger checks/aggregates state and raises an error, it rolls back all rows modified earlier by that statement.

This upholds statement atomicity. Never think "because the statement trigger ran afterwards, the row updates are already finalized."

### 19.3. Transition Tables for Batch Logic

PostgreSQL allows eligible `AFTER` triggers to reference the statement's new/old row sets via **transition relations**, such as `REFERENCING NEW TABLE AS ...` in supported trigger forms.

They help execute batch logic instead of one query per row:

```sql
-- Structural example: function must exist and implement business logic.
CREATE TRIGGER trg_example_batch
AFTER INSERT ON some_table
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION process_batch_function();
```

This skeleton will not run directly because the table and function are placeholders. When applying in practice, verify transition relation restrictions, row vs. statement choice, and PostgreSQL version syntax.

Statement-level logic can reduce row-by-row loops while still requiring proper grain, concurrency, and rollback handling.

## 20. Recursive Triggers and Cascading Errors

Trigger A can modify table B; trigger B can modify table A back.

```text
UPDATE table A
  → trigger A UPDATEs table B
      → trigger B UPDATEs table A
          → trigger A ...
```

Without a stopping condition, this risks unintended recursion, stack-depth errors, or intricate locking.

**Never fix this by swallowing all exceptions** just to "let the query finish." Review the design instead:

- Can `BEFORE ROW` edit `NEW` instead of re-updating the same row?
- Can derived values use views or generated expressions instead of ping-pong triggers?
- Can the trigger fire only when relevant columns actually change?
- Are there deterministic stopping keys/conditions?
- Can aggregates be maintained in one explicit business workflow rather than hidden triggers?

### 20.1. Unchanged-Value UPDATEs Can Still Fire Triggers

```sql
UPDATE demo_trigger_356.orders
SET amount = amount
WHERE order_id = 101;
```

Business-wise, `amount` did not change. Yet the `UPDATE` touches the row, so UPDATE triggers run and write another audit entry.

To audit **only when meaningful data changes**, use a `WHEN` condition on the trigger or check inside the function:

```sql
IF ROW(OLD.order_state, OLD.amount)
   IS DISTINCT FROM
   ROW(NEW.order_state, NEW.amount)
THEN
    -- Write audit only when tracked attributes actually changed.
END IF;
```

`IS DISTINCT FROM` compares safely when `NULL` is involved. Choose the right attributes to audit depending on column nullability and types.

Do not alter the sample audit trigger mid-experiment if you want to verify exact sample audit counts; apply this refinement when building real systems.

### 20.2. UPDATE OF Only Inspects the Statement's Column List

A PostgreSQL `BEFORE UPDATE OF amount` trigger is considered only when `amount` is targeted in the statement's column list per engine rules; do not assume it will run when an earlier BEFORE trigger edits `NEW.amount` if the original UPDATE omitted `amount`.

When an invariant truly depends on post-change row values, choose an appropriate trigger/constraint form and test all real update paths.

## 21. Concurrent Transactions: A Trigger SELECT Cannot Lock an Invariant by Itself

This is one of the hardest pitfalls when writing triggers.

Suppose a table caps total pending order amounts:

```text
Customer A limit: 1,000
Current pending orders sum: 800
Two transactions both want to insert a pending order of 150
```

A simple trigger:

```sql
-- Pseudocode inside trigger:
SELECT SUM(amount)
FROM orders
WHERE customer_id = NEW.customer_id
  AND order_state = 'new';
```

rejecting if the new total exceeds 1,000 sounds reasonable. Yet both transactions can concurrently read 800, each see `800 + 150 <= 1,000`, and both commit. The actual total becomes **1,100**, breaching the limit.

### 21.1. Why Does Transaction Isolation Matter?

If two transactions do not serialize or lock against each other's decision, `SUM` in each transaction may not see uncommitted changes from the other.

Running `SELECT SUM(...)` inside a trigger does not turn the order set into a locked per-customer resource serializing concurrent writers.

### 21.2. Safer Design Patterns

Depending on business rules and DBMS:

- Maintain **a per-customer limit/balance row** updated via atomic `UPDATE ... WHERE remaining >= amount`, checking affected row counts.
- Lock a representative customer/limit row with `SELECT ... FOR UPDATE` before computing and writing, provided **every writer follows** the locking protocol.
- Use `SERIALIZABLE` isolation with full-transaction retries for multi-row checks.
- Use a constrained reservation/ledger table or dedicated concurrency control.
- Ensure checks and writes happen inside **the same transaction** under a unified policy.

For money or inventory, an arbitrary trigger checking an aggregate and calling `RAISE EXCEPTION` is insufficient proof of concurrency safety. Always test with **two independent connections** under concurrent interleavings.

### 21.3. Deadlocks and Retries

A trigger updating extra tables makes lock ordering harder to predict. When two transactions acquire locks in opposite orders, deadlocks can occur—typically SQLSTATE `40P01` in PostgreSQL.

Best practices:

- Keep transactions short.
- Maintain a consistent lock order whenever possible.
- Optimize queries inside triggers to avoid unnecessary scans and locks.
- Perform bounded full-transaction retries for retryable concurrency errors.
- Never blindly retry deterministic validation errors like `23514` or `P0001` with identical data.

### 21.4. ROLLBACK Does Not Undo External Side Effects

Even when a deadlock aborts a transaction, an email already sent or HTTP call already made may persist. That is why external side effects should stay out of triggers and move to post-commit outboxes.

## 22. Handling Trigger Errors from Java JDBC

In Java, triggers and constraints raise errors in the database; the JDBC driver wraps them into a `SQLException` (or appropriate subclass).

The application does not invoke triggers explicitly: it simply executes `INSERT`, `UPDATE`, or `DELETE`, and the database fires applicable triggers.

### 22.1. Java Transaction Example with Rollback

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public class OrderWriter {
    private final DataSource ds;

    public OrderWriter(DataSource ds) {
        this.ds = ds;
    }

    public void createOrder(
            int orderId, int customerId, BigDecimal amount
    ) throws SQLException {
        try (Connection conn = ds.getConnection()) {
            conn.setAutoCommit(false);

            String sql = """
                INSERT INTO demo_trigger_356.orders (
                    order_id, customer_id, amount, order_state
                )
                VALUES (?, ?, ?, 'new')
                """;

            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                ps.setInt(1, orderId);
                ps.setInt(2, customerId);
                ps.setBigDecimal(3, amount);
                ps.executeUpdate();

                conn.commit();
            } catch (SQLException error) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

The example uses a Java text block (Java 15+) for the SQL string. On older Java versions, use standard string concatenation.

Behavior:

- When amount, FK, and uniqueness are valid, the statement creates the order and audit, committing both.
- When the trigger raises `ORDER_AMOUNT_LIMIT_EXCEEDED`, `executeUpdate()` throws; the application rolls back the transaction.
- If earlier statements succeeded in the same transaction on that connection, rollback reverts them too.
- `SQLException` must be propagated or mapped to a controlled business exception—never swallowed.

### 22.2. SQLSTATE Helps Classify Errors

```java
static String classify(SQLException e) {
    String state = e.getSQLState();

    if ("23505".equals(state)) {
        return "DUPLICATE_KEY";
    }
    if ("23503".equals(state)) {
        return "MISSING_REFERENCE";
    }
    if ("23514".equals(state)) {
        return "CHECK_VIOLATION";
    }
    if ("23502".equals(state)) {
        return "REQUIRED_FIELD_MISSING";
    }
    if ("P0001".equals(state)) {
        return "BUSINESS_TRIGGER_ERROR";
    }
    if ("40001".equals(state) || "40P01".equals(state)) {
        return "RETRYABLE_TRANSACTION_CONFLICT";
    }
    return "DATABASE_ERROR";
}
```

This is a simple classifier for PostgreSQL, not an exhaustive list. A trigger may intentionally use a different SQLSTATE; applications should rely on a **stable error code contract** rather than fragile message parsing.

Never expose raw `DETAIL` and `HINT` strings from the database directly to end users: they can leak internal identifiers or sensitive data. Map them to safe messages and log details securely.

### 22.3. Do Not Retry Every Error

`23505` can indicate valid duplicate submission or an idempotency race; never blindly retry the exact `INSERT` when the key already exists.

`23503` and `23514` usually require fixing input data or operation order. `P0001` in our sample represents a business-rule rejection.

`40001` and `40P01` are candidates for **bounded full-transaction retries** with backoff, re-reading state and re-executing business logic on each attempt.

### 22.4. JDBC Savepoints

```java
import java.sql.Connection;
import java.sql.Savepoint;
import java.sql.SQLException;

// Assumes conn.setAutoCommit(false) and a transaction is open:
Savepoint sp = conn.setSavepoint("before_optional_step");

try {
    // An optional SQL operation that a trigger might reject.
    // executeOptionalInsert(conn);
    conn.releaseSavepoint(sp);
} catch (SQLException ex) {
    conn.rollback(sp);
    // Continue only if business rules allow skipping the optional step.
}
```

This is a transaction-control template omitting `executeOptionalInsert`. Calling `rollback(sp)` preserves work before the savepoint within the transaction, yet **does not commit** it; the caller must still commit or roll back at the end.

With connection pools, always finish the transaction cleanly before returning the connection. Never assume closing a pooled connection resets every session setting across all drivers/pools.

## 23. Inspecting Existing Triggers and Constraints in PostgreSQL

When an `INSERT` unexpectedly fails, you need to know where the error originated. In schemas maintained by multiple teams, guessing from an error message without checking catalogs leads to misdiagnosis.

### 23.1. Listing Triggers on the orders Table

```sql
SELECT
    t.tgname AS trigger_name,
    pg_get_triggerdef(t.oid) AS trigger_definition,
    t.tgenabled AS enabled_state
FROM pg_trigger AS t
WHERE t.tgrelid = 'demo_trigger_356.orders'::regclass
  AND NOT t.tgisinternal
ORDER BY t.tgname;
```

`pg_trigger` is a PostgreSQL catalog. `NOT t.tgisinternal` filters out engine-internal triggers so you can focus on user-declared triggers.

Interpret `tgenabled` according to PostgreSQL rules, especially regarding replication/session modes. Never casually disable or drop a trigger just because it raised an error: it may be protecting a vital invariant.

### 23.2. Listing Table Constraints

```sql
SELECT
    conname,
    contype,
    condeferrable,
    condeferred,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'demo_trigger_356.orders'::regclass
ORDER BY conname;
```

On our `orders` table, this shows primary key, foreign key, and check constraints. `condeferrable` and `condeferred` indicate which constraints can be deferred or default to deferred checking.

Classic PostgreSQL `NOT NULL` constraints may be represented in column metadata, with catalog details varying across PostgreSQL versions; do not rely solely on `pg_constraint` as a complete list of every column rule across all versions.

### 23.3. Diagnosing Errors by Constraint Name

PostgreSQL normally returns SQLSTATE, constraint name, table name, and error details over the driver/protocol. When `fk_demo356_order_customer` is reported, you can locate the constraint in the schema immediately and check the referenced customer.

For custom `RAISE EXCEPTION` calls, standardize stable error codes/descriptions. Our sample trigger uses distinct `MESSAGE` strings under SQLSTATE `P0001`; if applications need strict programmatic classification, define custom SQLSTATEs or a centrally managed business error code scheme.

### 23.4. When to Use EXPLAIN with Triggers

`EXPLAIN (ANALYZE, BUFFERS)` can display trigger timing breakdown when measuring PostgreSQL DML statements.

However:

> **`EXPLAIN ANALYZE` actually executes the statement**.

Therefore, never run `EXPLAIN ANALYZE INSERT/UPDATE/DELETE` in production merely to inspect plans. It inserts/updates/deletes data, fires triggers, writes audits, and causes side effects. Only run it in test environments or under carefully controlled transaction/rollback safeguards.

Plain `EXPLAIN` **without `ANALYZE`** shows the estimated plan without executing DML, though it omits actual trigger call counts and execution times.

## 24. Comparing Trigger Error Handling Across DBMSs

The concept "when a trigger raises an error, DML can be rejected" exists across DBMSs, yet syntax, trigger levels, rollback rules, and constraint check timings differ.

### 24.1. PostgreSQL: RAISE EXCEPTION

In PL/pgSQL:

```sql
IF NEW.amount > 1000 THEN
    RAISE EXCEPTION USING
        ERRCODE = 'P0001',
        MESSAGE = 'ORDER_AMOUNT_LIMIT_EXCEEDED';
END IF;
```

PostgreSQL supports `BEFORE`/`AFTER` triggers, `FOR EACH ROW`/`FOR EACH STATEMENT`, `SAVEPOINT`, PL/pgSQL `EXCEPTION`, and deferrable constraint triggers.

Inside an explicit transaction, an unhandled statement error puts the transaction into an **aborted** state until rolled back or restored to an earlier savepoint.

### 24.2. MySQL / InnoDB: SIGNAL SQLSTATE

MySQL syntax example for a before-insert trigger:

```sql
-- MySQL, run in a client supporting DELIMITER.
DELIMITER //

CREATE TRIGGER trg_check_amount
BEFORE INSERT ON orders
FOR EACH ROW
BEGIN
    IF NEW.amount > 1000 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'ORDER_AMOUNT_LIMIT_EXCEEDED';
    END IF;
END//

DELIMITER ;
```

`SIGNAL SQLSTATE '45000'` is commonly used for application-defined errors.

For tables using a transactional engine like **InnoDB**, DML and trigger changes within the transaction follow the engine's rollback mechanics. However, MySQL historically supported non-transactional engines with different outcomes; never generalize InnoDB's atomicity across every engine.

MySQL has `FOR EACH ROW` triggers without PostgreSQL's `FOR EACH STATEMENT` triggers for general DML events. Design multi-row trigger logic accordingly.

### 24.3. SQL Server: inserted/deleted and THROW

In SQL Server, DML triggers are written at the **statement level**, reading the `inserted` and `deleted` logical tables which may hold **multiple rows**.

```sql
-- SQL Server, illustrative structure; dbo.orders must exist.
CREATE TRIGGER dbo.trg_check_amount
ON dbo.orders
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM inserted
        WHERE amount > 1000
    )
    BEGIN
        THROW 50001, 'ORDER_AMOUNT_LIMIT_EXCEEDED', 1;
    END
END;
```

`THROW` raises an error; transaction behavior depends on context, settings, and SQL Server mechanics. Inside SQL Server triggers, account for `XACT_ABORT`, transaction nesting, and error handling—never copy PostgreSQL `RAISE EXCEPTION` verbatim.

**Common mistake:** writing a SQL Server trigger reading a scalar variable from `inserted` assuming each statement touches only one row. A statement can insert/update thousands of rows, so validate **the full row set**.

### 24.4. Oracle Database: RAISE_APPLICATION_ERROR

In Oracle PL/SQL:

```sql
-- Oracle, orders table must exist.
CREATE OR REPLACE TRIGGER trg_check_amount
BEFORE INSERT OR UPDATE ON orders
FOR EACH ROW
BEGIN
    IF :NEW.amount > 1000 THEN
        RAISE_APPLICATION_ERROR(
            -20001,
            'ORDER_AMOUNT_LIMIT_EXCEEDED'
        );
    END IF;
END;
/
```

Oracle uses `:NEW` and `:OLD` in row triggers, and `RAISE_APPLICATION_ERROR` supports application error codes in the designated range.

A specific risk of Oracle row-level triggers is the **mutating-table error** when a trigger reads/edits the same table currently undergoing mutation (e.g., `ORA-04091`), so you cannot port PostgreSQL triggers that query the target table directly to Oracle without redesigning.

Oracle also supports autonomous transactions. Logging inside an autonomous transaction survives parent DML rollback; this is an **intentional behavioral difference**, not a safe default audit pattern. If used, explicitly reconcile logs of attempted actions against actually committed data.

### 24.5. SQLite: RAISE(ABORT), FAIL, ROLLBACK, IGNORE

SQLite raises errors from triggers via:

```sql
-- SQLite, orders table must exist.
CREATE TRIGGER trg_check_amount
BEFORE INSERT ON orders
FOR EACH ROW
WHEN NEW.amount > 1000
BEGIN
    SELECT RAISE(ABORT, 'ORDER_AMOUNT_LIMIT_EXCEEDED');
END;
```

SQLite distinguishes several behaviors:

| SQLite RAISE form | Typical meaning |
| --- | --- |
| `RAISE(ABORT, 'message')` | Aborts the statement and reverts changes from that statement while keeping prior successful statements in the transaction |
| `RAISE(FAIL, 'message')` | Stops the statement with an error while potentially retaining changes made before the failure point in the same statement per SQLite rules |
| `RAISE(ROLLBACK, 'message')` | Raises an error and rolls back the entire transaction |
| `RAISE(IGNORE)` | Skips the operation under special semantics without acting like an aborting error |

Hence, you cannot take PostgreSQL's rule ("every trigger error atomically rolls back the whole statement") and apply it uniformly to all SQLite `RAISE` variants. `FAIL` and `IGNORE` serve different purposes from `ABORT`.

When porting across DBMSs, check specifically **which changes are reverted and which survive**, especially on multi-row batches.

### 24.6. Summary Table

| Engine | Common trigger error mechanism | Things to note |
| --- | --- | --- |
| PostgreSQL | `RAISE EXCEPTION` (PL/pgSQL) | Transaction aborted state, savepoints, deferrable constraints |
| MySQL/InnoDB | `SIGNAL SQLSTATE` | Rollback behavior tied to transactional storage engines |
| SQL Server | `THROW`, T-SQL DML triggers | Statement-level, multi-row `inserted`/`deleted` sets, transaction context |
| Oracle | `RAISE_APPLICATION_ERROR` | Row triggers, mutating-table rules, autonomous transactions as a special exception |
| SQLite | `RAISE(ABORT/FAIL/ROLLBACK/IGNORE)` | Each variant has distinct rollback/skip scope |

**Never equate syntax, transaction semantics, and error codes across engines just because they all use triggers.**

## 25. Test Scenarios for Observing Errors and Rollbacks

Practice these cases in a sandbox database. Several statements below **intentionally error**; use autocommit or `ROLLBACK`/`ROLLBACK TO SAVEPOINT` before running the next case if inside an open transaction.

| # | Action | Expected result |
| ---: | --- | --- |
| 1 | INSERT order 101 amount 120 | Succeeds, INSERT audit written |
| 2 | UPDATE order 101 from 120 to 130 and `paid` | Succeeds, UPDATE audit written |
| 3 | INSERT order amount 0 | CHECK error, order not added |
| 4 | INSERT order customer 999 | FK error, order not added |
| 5 | INSERT duplicate order_id 101 | Unique/PK error |
| 6 | INSERT order amount 1500 | BEFORE trigger error |
| 7 | UPDATE `paid → new` | BEFORE trigger error |
| 8 | INSERT row with note `SIMULATE_AFTER_ERROR` | AFTER writes audit then errors; both order and audit roll back |
| 9 | INSERT two rows in one statement, one errors | Entire statement fails |
| 10 | Two INSERT statements in one transaction, second fails | Transaction does not auto-commit the first; needs rollback/savepoint |
| 11 | SAVEPOINT before failing INSERT | Can roll back to savepoint, preserving prior work |
| 12 | DO block with `EXCEPTION` catching `P0001` | Failing block rolls back internally; work after block continues |
| 13 | Deferred FK: insert child then insert parent in transaction | COMMIT succeeds |
| 14 | Deferred FK: insert child missing parent then COMMIT | Fails at COMMIT; child not persisted |
| 15 | Deferred constraint trigger turning off all on-call | COMMIT rejected in single-transaction test |
| 16 | Two concurrent transactions running multi-row rule | Must verify locking/serializable protection against races |
| 17 | Query again in aborted transaction without rollback | PostgreSQL reports `25P02` |
| 18 | Successful DELETE then ROLLBACK | Both row and audit revert to pre-transaction state |
| 19 | UPDATE assigning identical values | UPDATE trigger still fires; filter if unwanted |
| 20 | `ON CONFLICT DO UPDATE` | Understand BEFORE INSERT/UPDATE flow and audit the applied branch |

### 25.1. Reconciling Committed Orders and Audits

After completing the successful steps, inspect:

```sql
SELECT
    order_id,
    customer_id,
    amount,
    order_state
FROM demo_trigger_356.orders
ORDER BY order_id;

SELECT
    audit_id,
    order_id,
    action_name,
    old_state,
    new_state,
    old_amount,
    new_amount
FROM demo_trigger_356.order_audit
ORDER BY audit_id;
```

Do not hardcode an exact final audit count when students might re-run an `UPDATE`, as triggers generate new audit events. Compare **which actions committed** against corresponding audit rows.

### 25.2. Verifying Rejected Data Does Not Exist

```sql
SELECT order_id
FROM demo_trigger_356.orders
WHERE order_id IN (
    201, 202, 203, 211, 212,
    221, 222, 223, 232, 302, 321
)
ORDER BY order_id;
```

If you ran only the instructed error/rollback scenarios (without modifying them into passing tests), the expected output is **0 rows**. Order 231 is also absent if the Section 9.1 transaction rolled back completely.

### 25.3. Which Orders Survive from Valid Cases?

If you ran the successful examples sequentially:

- Order 101 exists with `amount=130` and `order_state='paid'`, unless you also ran the Section 17.1 UPSERT changing amount to 140.
- Orders 301 and 303 exist after the savepoint transaction.
- Order 322 exists after the `DO` block with exception handling.
- Orders 211/212 and 221/222/223 do not exist because those statements failed.

Verification queries should always be interpreted **relative to the examples you actually executed**, not as a single rigid state across all practice paths.

## 26. Exercises with Solutions

### Exercise 1 — Which Constraint Should Be Used?

Column `amount` is required and must be greater than 0. Should you write a trigger or a declarative constraint?

**Answer:** Use `NOT NULL` combined with `CHECK(amount > 0)`. A trigger is unnecessary just to repeat that simple condition.

### Exercise 2 — Negative or Zero Order

`INSERT` an order with `amount=0` in the sample table. Does the 1000-limit trigger error first? Which layer rejects it?

**Answer:** The trigger condition `0 > 1000` is false; `CHECK(amount>0)` rejects the statement with a check-violation error.

### Exercise 3 — Referencing a Non-Existent Customer

`INSERT` a new order for `customer_id=999` and amount 50. What is the result?

**Answer:** `FOREIGN KEY` violation because customer 999 does not exist. The statement inserts no order.

### Exercise 4 — Duplicate Order Key

Two INSERTs share `order_id=101`; which constraint protects it? Can a trigger using SELECT replace it?

**Answer:** `PRIMARY KEY`/`UNIQUE` protects it. A trigger running `SELECT` before writing suffers race conditions under concurrency and cannot replace a unique constraint.

### Exercise 5 — Trigger Rejecting Amount 1500

Does `CHECK(amount>0)` allow 1500? Why does it still fail?

**Answer:** CHECK allows it, but the BEFORE trigger enforces the 1000 cap and explicitly calls `RAISE EXCEPTION`.

### Exercise 6 — State Transition Rule

Order 101 has `order_state='paid'`. Does an UPDATE changing it back to `new` violate the status CHECK?

**Answer:** No, `new` is in CHECK's allowed set. It violates the state-transition rule in the BEFORE trigger because `OLD='paid'` and `NEW='new'`.

### Exercise 7 — Multi-Row INSERT with One Failing Row

A single statement inserts 211 with amount 60 and 212 with amount 1500. Is order 211 saved?

**Answer:** Not in PostgreSQL: the statement fails, so transactional changes for the entire statement are rolled back.

### Exercise 8 — AFTER Trigger Already Wrote the Audit

An AFTER trigger inserts an audit row and then calls `RAISE EXCEPTION`. Does the audit survive after rollback?

**Answer:** No. The audit insert targets a normal table in the same transaction, so it rolls back together with the order.

### Exercise 9 — Why Do Audit IDs Have Gaps?

A statement tries to insert an audit and rolls back. Next time, `audit_id` jumps from 2 to 4. Were committed records lost?

**Answer:** Not necessarily. PostgreSQL sequences/identities do not revert like table rows, so allocations during failed attempts create gaps.

### Exercise 10 — Multi-Statement Transaction

Inside `BEGIN`, INSERT 231 succeeds, INSERT 232 is rejected by a trigger, then `ROLLBACK`. Does 231 exist?

**Answer:** No. It was uncommitted and rolled back along with the entire transaction.

### Exercise 11 — SAVEPOINT

`INSERT 301`; `SAVEPOINT`; INSERT 302 fails; `ROLLBACK TO SAVEPOINT`; INSERT 303; `COMMIT`. Which orders exist?

**Answer:** 301 and 303; 302 does not exist.

### Exercise 12 — RELEASE SAVEPOINT

After `RELEASE SAVEPOINT`, if the outer transaction executes `ROLLBACK`, do changes after the savepoint survive?

**Answer:** No. RELEASE is not an independent COMMIT.

### Exercise 13 — RAISE NOTICE vs. RAISE EXCEPTION

How do they differ in PL/pgSQL?

**Answer:** `RAISE NOTICE` emits a message without raising a transaction-halting error. `RAISE EXCEPTION` raises an error; if unhandled, the statement fails.

### Exercise 14 — DO Block with EXCEPTION

A block inside `DO` catches `P0001` when inserting 321, then inserts 322 successfully. Why does 322 survive while 321 does not?

**Answer:** The `EXCEPTION` block uses a subtransaction to roll back changes inside the failing block, then continues after the handler. 322 is inserted afterward and can commit.

### Exercise 15 — Can You COMMIT Inside a Trigger?

A trigger encountering an error wants to write an error audit and `COMMIT` just that audit row. Should you do this?

**Answer:** In PostgreSQL, triggers cannot arbitrarily commit enclosing transactions. To log failed attempts, use an independent logging path or application logging; same-transaction audits will roll back.

### Exercise 16 — DEFERRABLE FK

`members_deferred` has an FK `DEFERRABLE INITIALLY DEFERRED`. Insert a member referencing department 10, then insert department 10, then COMMIT. Is this valid?

**Answer:** Yes. Referential state is valid by the deferred check milestone at transaction end.

### Exercise 17 — Missing Parent Row at COMMIT

Insert a member referencing non-existent department 20 without inserting department 20, then COMMIT. Where does the error occur?

**Answer:** At `COMMIT` because the deferred FK remains unsatisfied; the transaction fails to commit and the member does not persist.

### Exercise 18 — Can CHECK Be Deferred?

You want to insert a negative amount and fix it to positive before COMMIT; can `SET CONSTRAINTS ALL DEFERRED` defer `CHECK(amount>0)` in PostgreSQL?

**Answer:** No. PostgreSQL does not support deferrable CHECK constraints under this mechanism. Adjust the workflow so each statement satisfies CHECK, or use a staging design.

### Exercise 19 — Table-Wide Constraint Trigger

A deferred constraint trigger checks `EXISTS(on_call=TRUE)` at transaction end. Does it guarantee zero doctors on call can never happen under two concurrent transactions?

**Answer:** Not by itself. Write skew/races can occur; use `SERIALIZABLE`, a locked representative row, or an alternative invariant design with retries.

### Exercise 20 — Multiple Row Triggers in UPSERT

Can PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` execute `BEFORE INSERT` and then `BEFORE UPDATE` for the same row on conflict?

**Answer:** Yes. Do not count BEFORE trigger invocations as committed inserts; evaluate the actual upsert branch and atomicity.

### Exercise 21 — DO NOTHING and Triggers

Does `ON CONFLICT DO NOTHING` guarantee no BEFORE triggers run for conflicting rows?

**Answer:** No. `BEFORE INSERT` row triggers may execute before the conflict is resolved; never treat them as proof a row was persisted.

### Exercise 22 — TRUNCATE and DELETE Audits

Does `TRUNCATE` fire all `AFTER DELETE FOR EACH ROW` triggers in PostgreSQL?

**Answer:** No. PostgreSQL provides statement-level `ON TRUNCATE` triggers. Control TRUNCATE privileges and design separate auditing if TRUNCATE is allowed.

### Exercise 23 — UPDATE Trigger Running When Values Don't Change

Can `UPDATE orders SET amount=amount WHERE order_id=101` generate an UPDATE audit entry?

**Answer:** Yes. UPDATE row triggers run even when values don't change. To audit only real changes, compare `OLD` and `NEW` via `IS DISTINCT FROM` or a matching condition.

### Exercise 24 — External Side Effects

A trigger calls an email API, and then another constraint forces a rollback. Is the email guaranteed to be recalled?

**Answer:** No. Database transactions do not automatically roll back external side effects. Use a transactional outbox and a post-commit worker.

### Exercise 25 — Distinguishing Retryable Errors

Two errors: `23514` (CHECK) and `40001` (serialization failure). Should both be retried identically?

**Answer:** No. `23514` requires fixing input data; `40001` calls for bounded full-transaction retries that re-read state and handle concurrency.

### Exercise 26 — MySQL SIGNAL

What does MySQL use to raise business errors from a trigger?

**Answer:** Commonly `SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT=...` inside the trigger, with transaction rollback depending on transactional engines like InnoDB.

### Exercise 27 — SQL Server inserted Table

In SQL Server, can the `inserted` logical table in a DML trigger contain multiple rows?

**Answer:** Yes. Triggers normally execute per statement, so always validate the entire `inserted` set rather than assuming one row.

### Exercise 28 — SQLite RAISE(FAIL) vs. RAISE(ABORT)

Do both variants have the same statement-rollback effect in SQLite?

**Answer:** Not quite. `ABORT` reverts the statement's changes; `FAIL` can preserve changes made before the failure point within that statement. Never apply PostgreSQL semantics blindly to all SQLite `RAISE` forms.

### Exercise 29 — Trigger Fails Despite Valid CHECK

A row satisfies CHECK, FK, and UNIQUE, yet a trigger explicitly calls `RAISE EXCEPTION`. Can it commit if the error isn't handled?

**Answer:** No. Passing declarative constraints is insufficient if a trigger also enforces a rejection rule. Unhandled errors fail the statement.

### Exercise 30 — Enforcing Limits Across Multiple Orders

Two transactions concurrently check `SUM(amount)` of pending orders inside a trigger and insert a new order. Why is `SELECT SUM` alone insufficient?

**Answer:** Both transactions can read the same snapshot before seeing each other's writes, insert simultaneously, and exceed the limit. Lock/update a summary row atomically, use `SERIALIZABLE` with retries, and design proper synchronization.

## 27. Safe Trigger Design Checklist

Before using triggers to raise errors or write secondary data, confirm:

1. **Can the rule be a declarative constraint?** Prefer PK, UNIQUE, FK, NOT NULL, and CHECK whenever suitable.
2. **Does the trigger use the right BEFORE/AFTER/INSTEAD OF timing?** Decide whether to edit `NEW`, validate, or audit.
3. **FOR EACH ROW or FOR EACH STATEMENT?** Never assume DML affects only one row.
4. **Does the trigger return the right value?** BEFORE ROW normally returns `NEW`/`OLD` to proceed; AFTER return values are ignored.
5. **Do errors have clear SQLSTATEs/business codes?** Do not rely solely on message text.
6. **Does one failing row fail the whole statement?** Know your running DBMS's semantics.
7. **Does the transaction need full-batch atomicity?** Never skip failing rows via savepoints if the business requires all-or-nothing.
8. **When is SAVEPOINT appropriate?** Only to recover sub-steps explicitly allowed to fail independently.
9. **Are EXCEPTION blocks catching too broadly?** Never swallow system errors or constraint violations.
10. **Should audits record committed changes only?** If failures must be logged, separate the write channel.
11. **Are there external side effects?** Avoid direct email/HTTP calls before commit; consider an outbox.
12. **Are sequences understood properly?** ID gaps do not prove data loss.
13. **Are any constraints DEFERRABLE?** Distinguish statement-time checks from COMMIT-time checks.
14. **Does SET CONSTRAINTS apply to the chosen constraint type?** CHECK and NOT NULL are not deferrable in PostgreSQL.
15. **Are multi-row constraint triggers protected against races?** Deferring checks alone does not ensure concurrency safety.
16. **Are triggers replacing UNIQUE/FK via SELECT?** That introduces race conditions and weakens integrity.
17. **Can UPDATE/DELETE propagate via FK CASCADE?** Check child-table triggers too.
18. **Are there TRUNCATE, COPY, replication, or bulk-load paths?** Verify which triggers actually fire.
19. **Which trigger branches can ON CONFLICT/MERGE fire?** Never count trigger calls as committed rows.
20. **Can the trigger recurse/update its own triggering table?** Define explicit stopping conditions.
21. **Do no-op UPDATEs produce redundant audits?** Compare OLD/NEW when needed.
22. **Does the trigger scan large tables per row?** Consider statement-level logic, indexes, or batch processing.
23. **Are privileges to disable/bypass triggers tightly controlled?**
24. **Do logs or DETAIL fields leak sensitive data?** Restrict privileges and sanitize client messages.
25. **Have multi-row rules been tested across at least two concurrent transactions?**
26. **Have rollbacks of orders, audits, and deferred constraints been tested?**
27. **Do all application call paths commit/roll back cleanly?** JDBC/pools must return clean connections.
28. **Is there a retry policy for serialization/deadlock errors without endlessly retrying data errors?**
29. **Are cross-DBMS trigger/rollback differences understood?** Never translate syntax while ignoring semantics.
30. **Are business boundaries documented?** No single trigger is a silver bullet for all data integrity.

## 28. Cleaning Up the Practice Environment

Once experiments are complete, you can drop the lesson's dedicated schema **strictly on the sandbox database where you created it**:

```sql
DROP SCHEMA demo_trigger_356 CASCADE;
```

`CASCADE` deletes dependent objects in the schema, including its tables, functions, and triggers. **Do not run** if the schema was shared or contains non-lesson data. If you want to keep the dataset to re-test, you don't need to drop it immediately.

## 29. Summary

A trigger can **raise errors in BEFORE or AFTER**, and unhandled errors cause the DML statement to fail. Transactional changes performed by the statement—including audit rows inserted by triggers—**do not survive rollback**. To preserve work prior to a failing step in PostgreSQL, structure transactions with `SAVEPOINT` or scoped PL/pgSQL `EXCEPTION` blocks; when an entire batch is an indivisible unit, roll back the entire batch.

`NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` constraints should guard foundational rules at the database layer. Certain constraints can be `DEFERRABLE`, meaning violations appear only at end-of-transaction checks; **`COMMIT` can still fail even when prior statements succeeded**. Constraint triggers can validate final state at an appropriate point, yet **do not eliminate race conditions between concurrent transactions**.

Reliable trigger engineering requires understanding **trigger timing, error sources, rollback scope, constraint deferral, locking, and external side effects** together. Favor declarative constraints for core invariants, reserve triggers for genuinely procedural rules, and always test failure paths inside real transactions rather than testing only the happy path.
