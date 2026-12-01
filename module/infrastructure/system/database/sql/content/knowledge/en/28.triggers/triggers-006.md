# Execution Order, Recursion, and Cascading Triggers

A simple SQL statement can trigger multiple operations that the application never invoked directly:

~~~sql
UPDATE products
SET quantity = quantity + 5
WHERE product_id = 101;
~~~

When a table has **triggers**, the DBMS may normalize data before writing, record history after writing, insert an event into another table, and subsequently fire triggers on that event table. If a trigger **modifies the very row that fired it**, a recursive loop can emerge.

Therefore, understanding triggers goes beyond knowing how to write `CREATE TRIGGER`. We need to answer:

1. **When does a trigger run?** What do `BEFORE`, `AFTER`, `INSTEAD OF`, and `ROW`/`STATEMENT` levels mean?
2. **If multiple triggers are attached to one table, in what order do they run?**
3. **If operation A triggers operation B, and B triggers operation C**, what happens to the data and execution order?
4. **When do direct or indirect recursion** happen, and how should stopping conditions be designed?
5. When the final trigger **errors**, what happens to earlier operations in the transaction?
6. Why can PostgreSQL, MySQL, SQL Server, Oracle, and SQLite behave differently?

This lesson belongs to **Database SQL → Trigger**, with hands-on examples in **PostgreSQL and PL/pgSQL**. Other DBMS dialects are covered separately.

## 1. Trigger Execution Map

A DML trigger has the following core attributes:

| Attribute | Example | Meaning |
| --- | --- | --- |
| **Event** | `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE` | Which operation can fire it |
| **Timing** | `BEFORE`, `AFTER`, `INSTEAD OF` | At which stage it executes |
| **Level** | `FOR EACH ROW` or `FOR EACH STATEMENT` | Per-row or per-statement processing |
| **Condition** | `WHEN (OLD.qty IS DISTINCT FROM NEW.qty)` | Whether to invoke the trigger function in this case |
| **Action** | `EXECUTE FUNCTION some_function()` | Function invoked when the trigger fires |

Conceptual flow of an `UPDATE` statement in PostgreSQL:

~~~text
Application: UPDATE items SET qty = ...
                     |
                     v
             BEFORE STATEMENT
                     |
                     v
            BEFORE ROW per row
                     |
                     v
                 Write row
                     |
                     v
           AFTER ROW (later stage)
                     |
                     v
              AFTER STATEMENT
                     |
                     v
            Complete statement
~~~

This diagram illustrates basic ordering, **not a guarantee of total global ordering across every possible trigger**. PostgreSQL queues AFTER ROW events to execute at statement end, constraint triggers can be deferred, and foreign key actions or nested DML can introduce additional execution paths.

### 1.1. BEFORE, AFTER, and INSTEAD OF

**BEFORE ROW** allows validating or modifying `NEW` before the row is written. **AFTER ROW** can write audits, emit events, or touch other tables after the row operation; the `RETURN` value from an AFTER trigger is not used to alter the written row.

**INSTEAD OF** on a view in PostgreSQL handles operations in place of direct DML on the view. It is not an arbitrary option for ordinary tables.

### 1.2. FOR EACH ROW and FOR EACH STATEMENT

~~~sql
-- PostgreSQL row-level template:
CREATE TRIGGER example_row
AFTER UPDATE ON some_table
FOR EACH ROW
EXECUTE FUNCTION some_row_function();

-- PostgreSQL statement-level template:
CREATE TRIGGER example_statement
AFTER UPDATE ON some_table
FOR EACH STATEMENT
EXECUTE FUNCTION some_statement_function();
~~~

These two snippets **only illustrate syntax**; corresponding tables and functions must exist before running them.

For an `UPDATE` statement modifying 5 rows:

- A `FOR EACH ROW` trigger can fire **5 times** if conditions match.
- A `FOR EACH STATEMENT` trigger fires **once** for that statement.
- When an `UPDATE` matches **0 rows**, the statement trigger can still fire, while the row trigger has no rows to process.

`WHEN` conditions, `RETURN NULL` from BEFORE ROW, special statement types, and other execution paths can affect actual invocation counts.

### 1.3. OLD, NEW, and TG_* Variables

Inside a PostgreSQL trigger function:

| Event | `OLD` | `NEW` |
| --- | --- | --- |
| INSERT | No old row | Proposed row to insert |
| UPDATE | Row before update | Row after update / about to be written |
| DELETE | Row before deletion | No new row |

Common special variables:

- `TG_OP`: event name `INSERT`/`UPDATE`/`DELETE`/`TRUNCATE`.
- `TG_WHEN`: `BEFORE`/`AFTER`/`INSTEAD OF`.
- `TG_LEVEL`: `ROW` or `STATEMENT`.
- `TG_NAME`: name of the trigger calling the function.
- `TG_TABLE_NAME`: name of the table/view the trigger is attached to.
- `pg_trigger_depth()`: current trigger nesting depth, used for inspection.

`OLD` and `NEW` describe **one row**, so you cannot assume they hold meaningful values in a statement trigger. When a statement's row set is needed, PostgreSQL offers **transition tables** in supported cases.

## 2. Practice Dataset

Only create the following objects in a **separate practice PostgreSQL database** where no conflicting `lab_t354_*` names exist. Never test recursive loops on a production database.

### 2.1. Products Table

~~~sql
CREATE TABLE lab_t354_items (
    item_id INTEGER PRIMARY KEY,
    item_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    item_label TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO lab_t354_items
    (item_id, item_code, quantity, item_label)
VALUES
    (101, 'PEN',   3, 'PEN:3'),
    (102, 'NOTE',  5, 'NOTE:5'),
    (103, 'MOUSE', 2, 'MOUSE:2');
~~~

### 2.2. Trace Table

~~~sql
CREATE TABLE lab_t354_trace (
    trace_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_id INTEGER,
    trigger_name TEXT NOT NULL,
    trigger_when TEXT NOT NULL,
    trigger_op TEXT NOT NULL,
    observed_code TEXT,
    observed_label TEXT,
    note TEXT,
    traced_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
~~~

`trace_id` helps observe **log insertion order within one test run**, not an absolute clock across concurrent transactions. PostgreSQL **does not return sequence numbers** allocated prior to a `ROLLBACK`.

Check:

~~~sql
SELECT item_id, item_code, quantity, item_label
FROM lab_t354_items
ORDER BY item_id;
~~~

| item_id | item_code | quantity | item_label |
| ---: | --- | ---: | --- |
| 101 | PEN | 3 | PEN:3 |
| 102 | NOTE | 5 | NOTE:5 |
| 103 | MOUSE | 2 | MOUSE:2 |

**Practice rule:** create the tables and triggers once as instructed. Wrap each subsequent update example in `BEGIN ... ROLLBACK` so the initial dataset remains intact for later examples.

## 3. Ordering Between Two Interdependent BEFORE Triggers

We have two tasks:

1. Normalize `item_code` to uppercase and trim leading/trailing spaces.
2. Compute `item_label` from the **normalized code** and `quantity`.

If step 2 runs before step 1, the label may use the unnormalized code. Hence **trigger order matters**.

### 3.1. Function A: Normalize Code

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_normalize_code()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    NEW.item_code := UPPER(BTRIM(NEW.item_code));

    INSERT INTO lab_t354_trace (
        item_id, trigger_name, trigger_when, trigger_op,
        observed_code, observed_label, note
    )
    VALUES (
        NEW.item_id, TG_NAME, TG_WHEN, TG_OP,
        NEW.item_code, NEW.item_label, 'Normalized code'
    );

    RETURN NEW;
END;
$fn$;
~~~

This function **assigns to `NEW.item_code`** rather than issuing another `UPDATE lab_t354_items` statement. That is the right approach for normalizing columns on **the row currently being written**.

### 3.2. Function B: Build Label

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_build_label()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    NEW.item_label := NEW.item_code || ':' || NEW.quantity::TEXT;

    INSERT INTO lab_t354_trace (
        item_id, trigger_name, trigger_when, trigger_op,
        observed_code, observed_label, note
    )
    VALUES (
        NEW.item_id, TG_NAME, TG_WHEN, TG_OP,
        NEW.item_code, NEW.item_label, 'Built label'
    );

    RETURN NEW;
END;
$fn$;
~~~

### 3.3. Attaching Both Triggers

~~~sql
CREATE TRIGGER lab_t354_a_normalize
BEFORE INSERT OR UPDATE ON lab_t354_items
FOR EACH ROW
EXECUTE FUNCTION lab_t354_normalize_code();

CREATE TRIGGER lab_t354_b_label
BEFORE INSERT OR UPDATE ON lab_t354_items
FOR EACH ROW
EXECUTE FUNCTION lab_t354_build_label();
~~~

**PostgreSQL rule:** when multiple triggers **of the same type** are eligible to fire on the same object, they execute in **alphabetical order by trigger name**.

Here `lab_t354_a_normalize` comes before `lab_t354_b_label`—**not because `CREATE TRIGGER a` ran before `CREATE TRIGGER b`**.

~~~text
lab_t354_a_normalize
          |
          v
       NEW.item_code = "MOUSE"
          |
          v
lab_t354_b_label
          |
          v
       NEW.item_label = "MOUSE:4"
~~~

### 3.4. Testing a Single-Row Update

~~~sql
BEGIN;

UPDATE lab_t354_items
SET
    item_code = '  mOuSe  ',
    quantity = 4,
    item_label = 'ignored'
WHERE item_id = 101
RETURNING item_id, item_code, quantity, item_label;

SELECT
    trace_id,
    trigger_name,
    trigger_when,
    observed_code,
    observed_label
FROM lab_t354_trace
ORDER BY trace_id;

ROLLBACK;
~~~

Temporary result for row 101:

| item_id | item_code | quantity | item_label |
| ---: | --- | ---: | --- |
| 101 | MOUSE | 4 | MOUSE:4 |

Trace inside the transaction:

| Order | trigger_name | observed_code | observed_label |
| ---: | --- | --- | --- |
| 1 | lab_t354_a_normalize | MOUSE | ignored |
| 2 | lab_t354_b_label | MOUSE | MOUSE:4 |

Trigger B sees `NEW.item_code` already modified by A. `item_label='ignored'` from the UPDATE statement is overwritten on `NEW` by B. `ROLLBACK` reverts both the product row changes and the trace rows.

### 3.5. Avoid Hidden Dependencies When Possible

For transformations where B **always depends on** A's output, a combined BEFORE function:

~~~sql
NEW.item_code := UPPER(BTRIM(NEW.item_code));
NEW.item_label := NEW.item_code || ':' || NEW.quantity::TEXT;
RETURN NEW;
~~~

is usually much easier to maintain than two separate triggers. Name-based ordering can break when renaming triggers or migrating DBMSs. Splitting triggers makes sense for independent responsibilities, not for creating fragile name-dependent chains.

## 4. BEFORE ROW Returning NEW or NULL

In PostgreSQL:

- `RETURN NEW;` in `BEFORE INSERT/UPDATE FOR EACH ROW` lets processing proceed for the row with the modified `NEW` values.
- `RETURN OLD;` is normally used in `BEFORE DELETE FOR EACH ROW` to allow deletion.
- `RETURN NULL;` in **BEFORE ROW** **skips the operation for that row**. Subsequent row triggers for that operation are not invoked.
- `RETURN` values from **AFTER triggers** and statement triggers are ignored; `RETURN NULL;` there does not suppress rows as in BEFORE ROW.

### 4.1. Example: BEFORE Filtering Rows

~~~sql
CREATE TABLE lab_t354_gate (
    id INTEGER PRIMARY KEY,
    flag TEXT NOT NULL
);

CREATE OR REPLACE FUNCTION lab_t354_gate_before_insert()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    IF NEW.flag = 'SKIP' THEN
        RETURN NULL;
    END IF;

    RETURN NEW;
END;
$fn$;

CREATE TRIGGER lab_t354_gate_filter
BEFORE INSERT ON lab_t354_gate
FOR EACH ROW
EXECUTE FUNCTION lab_t354_gate_before_insert();
~~~

~~~sql
BEGIN;

INSERT INTO lab_t354_gate(id, flag)
VALUES (1, 'KEEP'), (2, 'SKIP'), (3, 'KEEP')
RETURNING id, flag;

ROLLBACK;
~~~

`RETURNING` yields only **1 and 3**, omitting 2. Row 2 was skipped by the BEFORE trigger without failing the statement.

**Warning:** if invalid data should **raise an error**, `RAISE EXCEPTION` is much better than silently skipping rows. Never return `RETURN NULL` just because "the function doesn't need to return a business value."

## 5. Adding AFTER ROW and AFTER STATEMENT for Full Observation

Let's add:

- A `BEFORE UPDATE` trigger updating the timestamp when business attributes actually change.
- An `AFTER INSERT/UPDATE/DELETE FOR EACH ROW` trigger writing logs.
- An `AFTER UPDATE FOR EACH STATEMENT` trigger recording one marker per statement.

### 5.1. Trigger C: Timestamp When Code or Quantity Changes

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_touch_timestamp()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    NEW.updated_at := clock_timestamp();

    INSERT INTO lab_t354_trace (
        item_id, trigger_name, trigger_when, trigger_op,
        observed_code, observed_label, note
    )
    VALUES (
        NEW.item_id, TG_NAME, TG_WHEN, TG_OP,
        NEW.item_code, NEW.item_label, 'Changed updated_at'
    );

    RETURN NEW;
END;
$fn$;

CREATE TRIGGER lab_t354_c_timestamp
BEFORE UPDATE ON lab_t354_items
FOR EACH ROW
WHEN (
    OLD.item_code IS DISTINCT FROM NEW.item_code
    OR OLD.quantity IS DISTINCT FROM NEW.quantity
)
EXECUTE FUNCTION lab_t354_touch_timestamp();
~~~

In PostgreSQL, a BEFORE ROW trigger's `WHEN` clause is evaluated **right before that function is called**. Because name C comes after A and B, it sees `NEW` **already modified by A and B**.

### 5.2. AFTER ROW Recording Final Values

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_after_item_row()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        INSERT INTO lab_t354_trace (
            item_id, trigger_name, trigger_when, trigger_op,
            observed_code, observed_label, note
        )
        VALUES (
            OLD.item_id, TG_NAME, TG_WHEN, TG_OP,
            OLD.item_code, OLD.item_label, 'Row deleted'
        );
    ELSE
        INSERT INTO lab_t354_trace (
            item_id, trigger_name, trigger_when, trigger_op,
            observed_code, observed_label, note
        )
        VALUES (
            NEW.item_id, TG_NAME, TG_WHEN, TG_OP,
            NEW.item_code, NEW.item_label, 'Row written'
        );
    END IF;

    RETURN NULL;
END;
$fn$;

CREATE TRIGGER lab_t354_after_row
AFTER INSERT OR UPDATE OR DELETE ON lab_t354_items
FOR EACH ROW
EXECUTE FUNCTION lab_t354_after_item_row();
~~~

In AFTER ROW, `RETURN NULL` does not cancel the INSERT/UPDATE/DELETE; the function's return value is ignored. This function **only writes to the trace table**, never updating the products table again.

### 5.3. AFTER STATEMENT Recording the UPDATE Statement

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_after_update_statement()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    INSERT INTO lab_t354_trace (
        item_id, trigger_name, trigger_when, trigger_op,
        observed_code, observed_label, note
    )
    VALUES (
        NULL, TG_NAME, TG_WHEN, TG_OP,
        NULL, NULL, 'One UPDATE statement completed'
    );

    RETURN NULL;
END;
$fn$;

CREATE TRIGGER lab_t354_after_statement
AFTER UPDATE ON lab_t354_items
FOR EACH STATEMENT
EXECUTE FUNCTION lab_t354_after_update_statement();
~~~

This is a **statement trigger**, so it has no single `NEW`/`OLD` record to log.

## 6. Execution Order in a Single-Row UPDATE Example

~~~sql
BEGIN;

UPDATE lab_t354_items
SET item_code = '  pen-blue  ',
    quantity = 7,
    item_label = 'overridden'
WHERE item_id = 101
RETURNING item_id, item_code, quantity, item_label;

SELECT
    trace_id,
    trigger_name,
    trigger_when,
    trigger_op,
    observed_code,
    observed_label
FROM lab_t354_trace
ORDER BY trace_id;

ROLLBACK;
~~~

With the triggers created above, the trace follows this order:

| Order | Trigger | Type |
| ---: | --- | --- |
| 1 | `lab_t354_a_normalize` | BEFORE UPDATE ROW |
| 2 | `lab_t354_b_label` | BEFORE UPDATE ROW |
| 3 | `lab_t354_c_timestamp` | BEFORE UPDATE ROW, WHEN true |
| 4 | `lab_t354_after_row` | AFTER UPDATE ROW |
| 5 | `lab_t354_after_statement` | AFTER UPDATE STATEMENT |

Temporary product values: **PEN-BLUE, 7, PEN-BLUE:7**. After rollback, the original values **PEN, 3, PEN:3** are restored.

### 6.1. Zero-Row UPDATE Still Fires Statement Triggers

~~~sql
BEGIN;

UPDATE lab_t354_items
SET quantity = 99
WHERE item_id = -999;

SELECT trigger_name, note
FROM lab_t354_trace
ORDER BY trace_id;

ROLLBACK;
~~~

There is no row with ID -999, so **no BEFORE/AFTER ROW triggers** run. Still, `lab_t354_after_statement` inserts a row for the UPDATE statement.

**A statement log entry does not prove any row actually changed.**

### 6.2. UPDATE Assigning the Same Old Value

~~~sql
BEGIN;

UPDATE lab_t354_items
SET quantity = quantity
WHERE item_id = 101;

SELECT trigger_name, trigger_when
FROM lab_t354_trace
ORDER BY trace_id;

ROLLBACK;
~~~

In this example:

- A and B still run because they are BEFORE UPDATE ROW triggers.
- C does not run if `OLD.item_code` and `OLD.quantity` **do not differ from `NEW` after A/B**.
- AFTER ROW and AFTER STATEMENT still run because the UPDATE matched a row.

**An `UPDATE` command is an UPDATE event even when the post-write column value equals the old value.** To act only on real changes, compare `OLD` and `NEW`.

### 6.3. Row Processing Order Differs from Trigger Firing Order

With:

~~~sql
UPDATE lab_t354_items
SET quantity = quantity + 1
WHERE item_id IN (101, 102, 103);
~~~

PostgreSQL guarantees ordering **among triggers of the same kind** by name, but **does not guarantee row processing order** as 101 → 102 → 103. Never build business logic assuming row triggers fire in primary-key order.

If a specific business processing order is needed, design explicit keys, statements, and interfaces; an `ORDER BY` on a query inspecting results proves nothing about the order in which triggers ran.

## 7. PostgreSQL Ordering Rules to Understand Precisely

**Multiple triggers of the same type** on the same object, event, timing, and level are fired by PostgreSQL in **alphabetical order by trigger name**.

Do not overgeneralize this into:

~~~text
A trigger starting with "a" always runs before
a trigger starting with "b" on every table and stage.
~~~

**BEFORE** and **AFTER** are distinct stages; **ROW** and **STATEMENT** are distinct levels; nested DML creates inner statements. Furthermore, constraint triggers can have deferred execution timing.

### 7.1. When Should You Consolidate into One Function?

If a rule **strictly requires** sequential steps—such as normalizing a code and then building a label—consider placing both inside **one BEFORE ROW function** so the dependency is expressed directly by statement order.

When two triggers have independent responsibilities, keeping them separate aids maintainability. Still, remember that **renaming a trigger in PostgreSQL can change execution order** among triggers of the same kind.

### 7.2. BEFORE Triggers Can Affect Subsequent Triggers

In PostgreSQL, a BEFORE ROW trigger returns a modified `NEW`; the next BEFORE ROW trigger on that row receives those updated `NEW` values. That is why function B in our lesson sees the code normalized by A.

Do not assume every DBMS works identically: some use `FOLLOWS`/`PRECEDES`, while others make no ordering guarantees across multiple triggers.

## 8. Cascading Triggers: One INSERT Spawning Three Subsequent Steps

An order system might do:

~~~text
INSERT orders
    |
    v
AFTER INSERT trigger A
    | INSERT reservations
    v
AFTER INSERT trigger B
    | INSERT outbox
    v
AFTER INSERT trigger C
    | INSERT chain_trace
    v
Finish C, return to B, then A
~~~

In this lesson, `reservations` records **an intent to reserve stock**, **not deducting stock directly**. A real system also needs inventory locking, duplicate-event prevention, transaction management, and an outbox worker.

### 8.1. Tables for the Chain

~~~sql
CREATE TABLE lab_t354_orders (
    order_id INTEGER PRIMARY KEY,
    customer_code TEXT NOT NULL,
    requested_qty INTEGER NOT NULL CHECK (requested_qty > 0)
);

CREATE TABLE lab_t354_reservations (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES lab_t354_orders(order_id),
    reserved_qty INTEGER NOT NULL CHECK (reserved_qty > 0),
    source_event TEXT NOT NULL,
    UNIQUE (order_id, source_event)
);

CREATE TABLE lab_t354_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id BIGINT NOT NULL UNIQUE
        REFERENCES lab_t354_reservations(event_id),
    order_id INTEGER NOT NULL REFERENCES lab_t354_orders(order_id),
    payload TEXT NOT NULL
);

CREATE TABLE lab_t354_chain_trace (
    trace_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stage TEXT NOT NULL,
    order_id INTEGER NOT NULL,
    trigger_depth INTEGER NOT NULL
);
~~~

### 8.2. Trigger A: orders → reservations

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_order_to_event()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    RAISE NOTICE 'A %, depth %', TG_NAME, pg_trigger_depth();

    INSERT INTO lab_t354_reservations (
        order_id, reserved_qty, source_event
    )
    VALUES (
        NEW.order_id, NEW.requested_qty, 'ORDER_CREATED'
    );

    INSERT INTO lab_t354_chain_trace (
        stage, order_id, trigger_depth
    )
    VALUES (
        'A finished', NEW.order_id, pg_trigger_depth()
    );

    RETURN NULL;
END;
$fn$;

CREATE TRIGGER lab_t354_orders_after_insert
AFTER INSERT ON lab_t354_orders
FOR EACH ROW
EXECUTE FUNCTION lab_t354_order_to_event();
~~~

`pg_trigger_depth()` normally returns **1** when A is invoked directly by the application's `INSERT orders`.

### 8.3. Trigger B: reservations → outbox

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_event_to_outbox()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    RAISE NOTICE 'B %, depth %', TG_NAME, pg_trigger_depth();

    INSERT INTO lab_t354_outbox (
        event_id, order_id, payload
    )
    VALUES (
        NEW.event_id,
        NEW.order_id,
        format(
            'order_id=%s;reserved_qty=%s',
            NEW.order_id, NEW.reserved_qty
        )
    );

    INSERT INTO lab_t354_chain_trace (
        stage, order_id, trigger_depth
    )
    VALUES (
        'B finished', NEW.order_id, pg_trigger_depth()
    );

    RETURN NULL;
END;
$fn$;

CREATE TRIGGER lab_t354_reservations_after_insert
AFTER INSERT ON lab_t354_reservations
FOR EACH ROW
EXECUTE FUNCTION lab_t354_event_to_outbox();
~~~

Trigger B runs when A calls `INSERT reservations`, so the observed depth on this path is **2**.

### 8.4. Trigger C: outbox → trace

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_outbox_to_trace()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    INSERT INTO lab_t354_chain_trace (
        stage, order_id, trigger_depth
    )
    VALUES (
        'C finished', NEW.order_id, pg_trigger_depth()
    );

    RETURN NULL;
END;
$fn$;

CREATE TRIGGER lab_t354_outbox_after_insert
AFTER INSERT ON lab_t354_outbox
FOR EACH ROW
EXECUTE FUNCTION lab_t354_outbox_to_trace();
~~~

In the A → B → C chain with no other nested triggers, C observes **depth = 3**.

## 9. Observing the Chain and Explaining the C → B → A Order

~~~sql
BEGIN;

INSERT INTO lab_t354_orders(
    order_id, customer_code, requested_qty
)
VALUES (5001, 'C001', 2);

SELECT order_id, requested_qty
FROM lab_t354_orders
WHERE order_id = 5001;

SELECT order_id, reserved_qty, source_event
FROM lab_t354_reservations
WHERE order_id = 5001;

SELECT order_id, payload
FROM lab_t354_outbox
WHERE order_id = 5001;

SELECT stage, trigger_depth
FROM lab_t354_chain_trace
WHERE order_id = 5001
ORDER BY trace_id;

ROLLBACK;
~~~

Even though the user only executed `INSERT` on `orders`, inside the transaction there is one new row in **orders**, one in **reservations**, one in **outbox**, and three rows in **chain_trace**.

Trace output:

| stage | trigger_depth |
| --- | ---: |
| C finished | 3 |
| B finished | 2 |
| A finished | 1 |

**Why is the completion order C → B → A while the start order is A → B → C?**

Function A inserts `'A finished'` **only after** `INSERT reservations` returns. However, that INSERT fires B; B in turn waits for `INSERT outbox` which fires C. Hence C finishes first, then B resumes and finishes, and finally A finishes.

~~~text
Call starts:  A -> B -> C
Unwinds:      C -> B -> A
~~~

This is **nested synchronous execution**, not an asynchronous queue running later.

### 9.1. Triggers Share the Same Transaction

After `ROLLBACK`, the order, reservation event, outbox entry, and trace entries are all reverted. A standard trigger never commits its own work as an independent transaction.

### 9.2. Outbox Does Not Mean the Message Was Sent

The outbox is a **database record** created inside the transaction; an application worker reads and dispatches it **after commit**. Sending emails or HTTP requests directly from a trigger cannot be undone by a database `ROLLBACK`, so a transactional outbox keeps persisted state and outbound messages consistent.

### 9.3. Do Not Infer Ordering Across All Rows from trace_id

`trace_id` increments per sequence allocation and helps observe a single test run. Across concurrent transactions or multi-row triggers, never treat it as a **strict global business order**, and never assume contiguous IDs mean no rollbacks occurred.

## 10. Direct Recursion: Re-Updating the Same Row

Direct recursion happens when a trigger executes an operation that causes **the exact same trigger** to fire again:

~~~text
UPDATE items
    -> AFTER UPDATE trigger
        -> UPDATE items
            -> AFTER UPDATE trigger
                -> UPDATE items
                    -> ...
~~~

### 10.1. Dangerous Pattern — Never Run

~~~sql
-- DO NOT RUN: illustrates recursive trigger design.
CREATE OR REPLACE FUNCTION lab_t354_bad_self_update()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    UPDATE lab_t354_items
    SET updated_at = clock_timestamp()
    WHERE item_id = NEW.item_id;

    RETURN NULL;
END;
$fn$;

-- DO NOT CREATE the following trigger:
-- CREATE TRIGGER lab_t354_bad_recursive
-- AFTER UPDATE ON lab_t354_items
-- FOR EACH ROW
-- EXECUTE FUNCTION lab_t354_bad_self_update();
~~~

Each inner `UPDATE items` fires AFTER UPDATE again on the same row. PostgreSQL does not know you only wanted to "bump the timestamp once." Such a chain can keep looping until hitting stack or resource limits instead of stopping cleanly.

### 10.2. The Fix: Modify NEW in BEFORE ROW

To simply set `updated_at` on the row being written:

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_good_timestamp()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    NEW.updated_at := clock_timestamp();
    RETURN NEW;
END;
$fn$;
~~~

This function is an **alternative pattern**; do not attach another trigger if you already installed `lab_t354_c_timestamp` in Section 5. `BEFORE UPDATE` assigns `NEW`, avoiding opening **a second UPDATE on the same table** just to modify the same row.

### 10.3. AFTER Does Not Use RETURN NEW to Modify Rows

In PostgreSQL, an AFTER trigger's return value is ignored. To modify fields of **the row about to be written**, use BEFORE ROW with `RETURN NEW`. To write audits or events to **other tables**, AFTER ROW is usually clearer.

## 11. Indirect Recursion: Cycle A → B → A

A trigger does not need to update its own table directly to cause recursion. A cycle across **two or more tables** is equally hazardous:

~~~text
UPDATE orders
    |
    v
trigger orders -> INSERT order_events
                      |
                      v
                trigger order_events -> UPDATE orders
                                            |
                                            v
                                      trigger orders
                                            |
                                           ...
~~~

Example:

- AFTER UPDATE on `orders` emits an event on every status change.
- AFTER INSERT on `order_events` updates `orders` status back.
- The second UPDATE still fires AFTER UPDATE even if status didn't change.
- The event-emitting chain repeats endlessly.

### 11.1. Stopping Conditions Must Have Business Meaning

Effective safeguards:

1. **One-way data flow**: orders → events → outbox; avoid having the outbox update `orders` back in the same chain unless strictly required.
2. **React only when state actually changes**: `OLD.status IS DISTINCT FROM NEW.status`.
3. **Idempotency keys**: each business event has a unique code and is recorded only once.
4. **Processed state guards**: proceed only when a clear milestone has not already completed.
5. **End-to-end path testing**: audit triggers on table A, table B, and any related constraints/cascades.

Not every A → B → A path is infinite when valid stopping conditions exist, yet missing a stop condition makes indirect recursion harder to diagnose than direct recursion.

## 12. WHEN and UPDATE OF: Two Very Different Filters

### 12.1. Firing Audits Only When Values Actually Differ

PostgreSQL template:

~~~sql
-- Illustrative; do not create if another AFTER row logger is active.
CREATE TRIGGER lab_t354_qty_audit_only
AFTER UPDATE ON lab_t354_items
FOR EACH ROW
WHEN (OLD.quantity IS DISTINCT FROM NEW.quantity)
EXECUTE FUNCTION lab_t354_after_item_row();
~~~

The `WHEN` clause evaluates inequality between `OLD` and `NEW`. Do not attach this **alongside** an existing unconditional audit trigger unless duplicate logs are intended.

### 12.2. UPDATE OF Checks Columns Listed in SET

~~~sql
-- Syntax illustration:
CREATE TRIGGER lab_t354_qty_targeted
AFTER UPDATE OF quantity ON lab_t354_items
FOR EACH ROW
EXECUTE FUNCTION lab_t354_after_item_row();
~~~

When running:

~~~sql
UPDATE lab_t354_items
SET quantity = quantity
WHERE item_id = 101;
~~~

`quantity` appears in `SET`, so `UPDATE OF quantity` fires **even though the value didn't change**. It does not test value difference.

| Mechanism | Question actually evaluated |
| --- | --- |
| `UPDATE OF quantity` | Did the UPDATE command **name `quantity` in `SET`**? |
| `WHEN (OLD.quantity IS DISTINCT FROM NEW.quantity)` | Does `quantity` **differ at evaluation time**? |

Additionally, a BEFORE ROW trigger modifying `NEW.quantity` does not turn an `UPDATE` that omitted `quantity` into an `UPDATE OF quantity` match. When emitting events based on changed values, prefer `OLD`/`NEW` comparisons.

### 12.3. WHEN Is Not Enough If Every Trigger Invocation Mutates Data

A trigger checking only `OLD.updated_at IS DISTINCT FROM NEW.updated_at` can still loop if every pass assigns a fresh timestamp. Stopping conditions must rely on **business state**, not any column that changes on each update.

## 13. pg_trigger_depth(): A Diagnostic Tool

PostgreSQL provides:

~~~sql
SELECT pg_trigger_depth() AS outside_depth;
~~~

Outside any trigger, the result is **0**. Inside a trigger:

~~~sql
RAISE NOTICE
    'name=%, op=%, depth=%',
    TG_NAME, TG_OP, pg_trigger_depth();
~~~

In our lesson's A → B → C chain, observed depths are **1, 2, 3** respectively.

### 13.1. Do Not Use Depth as Your Sole Policy

A common shortcut:

~~~sql
-- Illustrative only, not a general solution.
IF pg_trigger_depth() > 1 THEN
    RETURN NEW;
END IF;
~~~

is unreliable as a general policy because:

- **Valid nested triggers** also have depth > 1.
- Adding an intermediate trigger shifts depth even when business logic didn't change.
- Depth does not know **whether `event_id` was already processed**, whether data changed, or which path caused a cycle.
- `RETURN NEW` does not apply uniformly to AFTER, DELETE, and statement triggers.

Use depth for **observation and diagnostics**, while basing stopping rules on data invariants, state transitions, unique keys, and idempotency.

## 14. Transactions: An Error in the Final Trigger Affects the Whole Chain

Suppose:

~~~text
INSERT orders
  -> trigger A INSERT reservations
     -> trigger B INSERT outbox
        -> trigger C RAISE EXCEPTION
~~~

If the exception in C is not caught and handled properly, the initiating statement **fails**, and no database changes from the statement commit partially. Inside an explicit PostgreSQL transaction, the transaction enters an **aborted** state requiring `ROLLBACK` before continuing.

### 14.1. Constraint Errors

~~~sql
BEGIN;

-- INTENTIONAL CHECK ERROR, NOT A VALID ORDER.
INSERT INTO lab_t354_orders(
    order_id, customer_code, requested_qty
)
VALUES (5002, 'C002', -1);

-- After the PostgreSQL error, run ROLLBACK on this connection.
~~~

A row with `requested_qty < 0` is rejected. To exit the aborted transaction:

~~~sql
ROLLBACK;
~~~

Never view a trigger as an independent transaction persisting its own results. If the caller rolls back, log/reservation/outbox rows created in the same transaction roll back too.

### 14.2. Sequences Are Not Guaranteed Gapless After Rollback

Trace and outbox tables use identity columns. PostgreSQL may allocate an ID before the statement fails; **the sequence does not reclaim that value**. Therefore, non-contiguous audit IDs do not indicate missing business records.

### 14.3. External Side Effects Do Not Automatically Roll Back

If a trigger directly sends an email or HTTP request, a database rollback **cannot recall** the sent message. An outbox writing **one row inside the transaction**, dispatched by a worker after commit, provides far better consistency. The worker must handle retries, deduplication, and acknowledgments.

## 15. Triggers on Foreign Key CASCADE

Another cascading effect is **foreign key actions**:

~~~sql
CREATE TABLE lab_t354_parent (
    parent_id INTEGER PRIMARY KEY
);

CREATE TABLE lab_t354_child (
    child_id INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL
        REFERENCES lab_t354_parent(parent_id)
        ON DELETE CASCADE
);

INSERT INTO lab_t354_parent(parent_id) VALUES (1);
INSERT INTO lab_t354_child(child_id, parent_id)
VALUES (10, 1), (11, 1);
~~~

~~~sql
BEGIN;

DELETE FROM lab_t354_parent
WHERE parent_id = 1;

SELECT COUNT(*) AS children_left
FROM lab_t354_child
WHERE parent_id = 1;

ROLLBACK;
~~~

Inside the transaction, `children_left = 0` because both child rows were removed via CASCADE. After rollback, both parent and children return.

In PostgreSQL, foreign keys are enforced via **constraint/internal triggers**; cascades issue DML changes on related tables and fire applicable **user triggers** on child tables. You must account for:

- Triggers on the parent table.
- `ON DELETE CASCADE`/`SET NULL`/`RESTRICT`/`NO ACTION` rules.
- Triggers on child tables and any further tables they touch.

**Never assume a DELETE affects only the table directly named.** At the same time, **do not assume MySQL, PostgreSQL, and SQLite fire user triggers identically during FK cascades**; behavior differs across DBMSs.

## 16. Constraint Triggers Can Execute Deferred

PostgreSQL supports `DEFERRABLE` AFTER ROW **constraint triggers**:

~~~sql
-- Declaration template; requires real names/table/function to run:
CREATE CONSTRAINT TRIGGER constraint_name
AFTER INSERT OR UPDATE ON some_table
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW
EXECUTE FUNCTION some_constraint_function();
~~~

When deferred, execution is postponed until constraint checking—for instance, **just before COMMIT**—rather than strictly at statement end like standard AFTER triggers.

~~~text
BEGIN
  INSERT/UPDATE
  ... other statements ...
  SET CONSTRAINTS ... IMMEDIATE (if requested)
  or COMMIT
       -> evaluate deferred constraint triggers
~~~

**Important detail:** a constraint trigger's `WHEN` clause in PostgreSQL is evaluated **at the moment the row event occurs** to decide whether to queue the trigger; the `WHEN` check itself is not deferred to COMMIT.

Do not extend the same-kind alphabetical trigger rule into an assumption that a **deferred constraint trigger** must run before an `AFTER STATEMENT` trigger in the same transaction.

## 17. Statement-Level Triggers with Transition Tables

A `FOR EACH ROW` trigger logging every row can become costly during large updates. PostgreSQL supports **transition tables** for eligible AFTER triggers to inspect the statement's old and new row sets.

### 17.1. Price Table and Audit Table

~~~sql
CREATE TABLE lab_t354_prices (
    item_id INTEGER PRIMARY KEY,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);

INSERT INTO lab_t354_prices(item_id, price)
VALUES (101, 100.00), (102, 200.00), (103, 300.00);

CREATE TABLE lab_t354_price_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    item_id INTEGER NOT NULL,
    old_price NUMERIC(12, 2) NOT NULL,
    new_price NUMERIC(12, 2) NOT NULL
);
~~~

### 17.2. Set-Based Audit Function

~~~sql
CREATE OR REPLACE FUNCTION lab_t354_audit_price_statement()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    INSERT INTO lab_t354_price_audit (
        item_id, old_price, new_price
    )
    SELECT
        n.item_id,
        o.price,
        n.price
    FROM new_rows AS n
    JOIN old_rows AS o USING (item_id)
    WHERE o.price IS DISTINCT FROM n.price;

    RETURN NULL;
END;
$fn$;

CREATE TRIGGER lab_t354_price_after_update
AFTER UPDATE ON lab_t354_prices
REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION lab_t354_audit_price_statement();
~~~

`old_rows` and `new_rows` are **transition relations provided by PostgreSQL** to the trigger, not permanent tables you create yourself.

### 17.3. Testing a Two-Row UPDATE

~~~sql
BEGIN;

UPDATE lab_t354_prices
SET price = price + 10
WHERE item_id IN (101, 103);

SELECT item_id, old_price, new_price
FROM lab_t354_price_audit
ORDER BY audit_id;

ROLLBACK;
~~~

Output inside the transaction:

| item_id | old_price | new_price |
| ---: | ---: | ---: |
| 101 | 100.00 | 110.00 |
| 103 | 300.00 | 310.00 |

The trigger function runs **once** for the statement, while `INSERT ... SELECT` inserts multiple audit rows.

### 17.4. Limitations to Know

- Transition tables follow rules limiting them to eligible **AFTER** triggers in PostgreSQL; they are not universal syntax across all DBMSs.
- An `AFTER UPDATE` using transition relations **cannot be combined** with an `UPDATE OF ...` column list per PostgreSQL restrictions.
- Statement triggers still run when a statement affects **0 rows**; the transition tables are simply empty.
- `JOIN USING(item_id)` in this example relies on **`item_id` remaining unchanged**. If a composite/mutable key is updated, old and new may fail to match; design another correlation strategy.
- Special rules apply to foreign key actions, partitions, and complex statements; do not extrapolate from three sample rows to every structure.

## 18. INSERT ON CONFLICT, MERGE, and TRUNCATE

### 18.1. INSERT ... ON CONFLICT DO UPDATE

~~~sql
-- PostgreSQL template:
INSERT INTO some_table(id, value_col)
VALUES (101, 'new value')
ON CONFLICT (id) DO UPDATE
SET value_col = EXCLUDED.value_col;
~~~

Never infer from the leading `INSERT` keyword that **only INSERT triggers fire**. In PostgreSQL, `ON CONFLICT DO UPDATE` can fire **both INSERT and UPDATE triggers** at corresponding phases, including statement-level triggers. `BEFORE INSERT ROW` can modify the proposed row, affecting values seen in `EXCLUDED` inside the UPDATE branch.

### 18.2. MERGE

`MERGE` executes INSERT/UPDATE/DELETE branches based on matching conditions. Fired triggers depend on **which action branches actually execute**, statement level, and DBMS version. Never count trigger executions simply by counting `WHEN` clauses in SQL.

### 18.3. TRUNCATE Differs from DELETE

PostgreSQL `TRUNCATE` **does not fire per-row DELETE ROW triggers**. It has its own `TRUNCATE` event with statement-level triggers. Thus:

~~~sql
TRUNCATE TABLE lab_t354_gate;
~~~

is not equivalent to `DELETE FROM lab_t354_gate` if the business relies on per-row DELETE auditing. **Never run TRUNCATE on critical data** just to test triggers; review its locking and transaction semantics.

## 19. Inspecting Metadata, Logs, and Depth

### 19.1. Listing Existing User Triggers

~~~sql
SELECT
    tgname AS trigger_name,
    tgenabled AS enabled_mode,
    pg_get_triggerdef(oid) AS trigger_definition
FROM pg_trigger
WHERE tgrelid = 'lab_t354_items'::regclass
  AND NOT tgisinternal
ORDER BY tgname;
~~~

`pg_trigger` is a PostgreSQL system catalog. `NOT tgisinternal` filters out internal triggers; FK rules and internal triggers still affect execution even when excluded from this list.

### 19.2. RAISE NOTICE with Trigger Context

~~~sql
RAISE NOTICE
    'trigger=%, event=%, level=%, depth=%',
    TG_NAME, TG_OP, TG_LEVEL, pg_trigger_depth();
~~~

Useful for inspection in test environments. Avoid logging huge volumes per row or printing sensitive data uncontrollably in production.

### 19.3. EXPLAIN ANALYZE Executes the Command

~~~sql
BEGIN;

EXPLAIN ANALYZE
UPDATE lab_t354_items
SET quantity = quantity + 1
WHERE item_id = 101;

ROLLBACK;
~~~

`EXPLAIN ANALYZE UPDATE` **actually executes the UPDATE and all triggers**; wrapping in a transaction reverts changes in the test database. Plain `EXPLAIN` without `ANALYZE` only displays the estimated plan.

### 19.4. Cascading Triggers Can Cause Lock Waits and Deadlocks

Transaction A updates table X, whose trigger writes to Y. Transaction B updates Y, whose trigger writes to X. Acquiring locks in opposite orders can cause them to **wait on each other**, resulting in a deadlock.

Reduce risk by:

- Mapping all tables touched by triggers, not only tables written directly by the application.
- Keeping transactions short.
- Enforcing consistent lock/update ordering where needed.
- Avoiding heavy per-row queries inside triggers.
- Implementing proper rollback and retry logic for deadlock/serialization errors.

PostgreSQL exposes `pg_stat_activity`, `pg_locks`, and `pg_blocking_pids(...)` to investigate blocked sessions given appropriate privileges.

### 19.5. Temporarily Disabling Triggers Is Not a Design Fix

~~~sql
-- ILLUSTRATIVE ONLY; DO NOT RUN IN PRODUCTION.
ALTER TABLE lab_t354_items
DISABLE TRIGGER lab_t354_after_row;

ALTER TABLE lab_t354_items
ENABLE TRIGGER lab_t354_after_row;
~~~

Disabling audit triggers creates **gaps in change history**; disabling internal/constraint triggers carries privilege restrictions and data-integrity hazards. If recursion occurs, fix **its root cause and stopping condition** rather than disabling triggers to hide symptoms and risking forgetting to re-enable them.

## 20. Differences Across SQL Dialects

**Ordering, granularity, and recursion rules** are where cross-DBMS migrations easily break. Never translate PL/pgSQL line-by-line into other engines assuming identical behavior.

### 20.1. PostgreSQL

PostgreSQL supports:

- `BEFORE` and `AFTER` triggers at **ROW** or **STATEMENT** level.
- `INSTEAD OF` on views in permitted contexts.
- Multiple triggers **of the same kind** invoked **in alphabetical order by name**.
- `OLD`, `NEW`, `TG_OP`, `TG_NAME`, `TG_WHEN`, `TG_LEVEL`, and `pg_trigger_depth()`.
- `WHEN`, `UPDATE OF`, transition tables, and deferrable constraint triggers under applicable rules.
- Nested DML inside trigger functions can fire further triggers and cause recursion without stopping conditions.

### 20.2. MySQL

MySQL provides `BEFORE`/`AFTER` DML triggers for `INSERT`/`UPDATE`/`DELETE` **per row**; standard versions have no PostgreSQL-equivalent `FOR EACH STATEMENT` DML trigger.

~~~sql
-- MySQL illustration; DELIMITER is a client command.
DELIMITER //
CREATE TRIGGER demo_mysql_before_update
BEFORE UPDATE ON items
FOR EACH ROW
BEGIN
    SET NEW.item_code = UPPER(TRIM(NEW.item_code));
END//
DELIMITER ;
~~~

MySQL supports multiple triggers with the same timing/event, using **`FOLLOWS`/`PRECEDES`** in supporting versions; default ordering relates to **creation order** rather than PostgreSQL's alphabetical rule.

MySQL enforces an important restriction: triggers/stored functions cannot **modify a table currently used by the triggering statement** in certain scenarios; self-updating patterns are rejected rather than looping infinitely like PostgreSQL.

**FOREIGN KEY CASCADE actions do not fire user triggers in MySQL** under standard FK cascade mechanics. Do not apply PostgreSQL cascade trigger assumptions to MySQL.

### 20.3. SQL Server

SQL Server DML triggers are **statement-level**. Old/new row sets are exposed through the `deleted` and `inserted` virtual tables, not a single `NEW` record.

~~~sql
-- SQL Server/T-SQL illustration.
CREATE OR ALTER TRIGGER dbo.demo_items_audit
ON dbo.Items
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.ItemAudit(
        item_id, old_qty, new_qty
    )
    SELECT
        i.item_id, d.quantity, i.quantity
    FROM inserted AS i
    JOIN deleted AS d ON d.item_id = i.item_id
    WHERE i.quantity <> d.quantity;
END;
~~~

If a statement updates 50 rows, `inserted`/`deleted` contain 50 rows; triggers must never assume only one row exists.

SQL Server provides `AFTER`/`INSTEAD OF` triggers and allows setting **FIRST/LAST** for some triggers via `sp_settriggerorder`, while ordering among unspecified triggers should not be relied upon. Nested/recursive triggers are governed by settings like `RECURSIVE_TRIGGERS`, `nested triggers`, and SQL Server's nesting depth limit.

### 20.4. Oracle Database

Oracle PL/SQL supports row-level and statement-level triggers, `BEFORE`/`AFTER`, and **compound triggers**:

~~~sql
-- Oracle PL/SQL illustration.
CREATE OR REPLACE TRIGGER demo_oracle_before_update
BEFORE UPDATE ON items
FOR EACH ROW
BEGIN
    :NEW.item_code := UPPER(TRIM(:NEW.item_code));
END;
/
~~~

Oracle uses `:OLD`/`:NEW` in row triggers. Ordering among multiple triggers of the same kind can be defined via **`FOLLOWS`** where supported; do not assume alphabetical order as in PostgreSQL.

Oracle has the **mutating-table** issue: a row trigger attempting to read or modify the table currently undergoing DML in restricted contexts can raise `ORA-04091`. Compound triggers or statement-level handling help redesign around it.

`PRAGMA AUTONOMOUS_TRANSACTION` creates an independent transaction context when used appropriately; it is not the default behavior of Oracle triggers. Misusing it can break expected all-or-nothing rollback behavior.

### 20.5. SQLite

SQLite supports `BEFORE`, `AFTER`, and `INSTEAD OF` on views where eligible; DML triggers execute **per row**, with no PostgreSQL-equivalent statement trigger model.

~~~sql
-- SQLite illustration.
CREATE TRIGGER demo_sqlite_items_audit
AFTER UPDATE ON items
FOR EACH ROW
WHEN OLD.quantity IS NOT NEW.quantity
BEGIN
    INSERT INTO item_audit(
        item_id, old_qty, new_qty
    )
    VALUES(
        NEW.item_id, OLD.quantity, NEW.quantity
    );
END;
~~~

SQLite has `PRAGMA recursive_triggers` governing recursive triggers and depth limits. There is no general guarantee that **"triggers of the same kind run alphabetically"** as in PostgreSQL.

BEFORE trigger operations attempting to alter/delete rows targeted by the outer statement carry specific restrictions and behaviors; never use PL/pgSQL `NEW.column := ...` assignments expecting SQLite to behave identically.

### 20.6. Comparison Table

| Aspect | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Row-level DML trigger | Yes | Yes | `inserted`/`deleted` sets; not PG row trigger | Yes | Yes |
| Statement-level DML trigger | Yes | No equivalent | **Yes** | Yes | No equivalent |
| Same-kind ordering | **Alphabetical name** | `FOLLOWS`/`PRECEDES`, creation order by default | Limited FIRST/LAST, otherwise unspecified | `FOLLOWS` where supported | Do not rely on creation/name order |
| Old/new records | OLD/NEW | OLD/NEW | Set-based `deleted`/`inserted` | `:OLD`/`:NEW` | OLD/NEW |
| Recursion | Nested DML, `pg_trigger_depth` | Self-table modification restrictions | Controlled by recursive/nested settings | Mutating-table restrictions | `recursive_triggers` pragma |
| FK cascade and triggers | Can fire related user triggers | Cascades do not fire user triggers | Per SQL Server rules | Per Oracle rules | Per SQLite rules; verify |
| Statement-set auditing | Transition tables | No equivalent syntax | `inserted`/`deleted` | Compound/statement logic | No equivalent mechanism |

**Translate business requirements first, then write triggers using the target DBMS's native mechanisms**—never merely swap keywords.

## 21. Common Mistakes

| Symptom | Root cause | Fix |
| --- | --- | --- |
| Label uses unnormalized code | Label trigger ran before normalization trigger | Control order; better yet, combine dependent steps |
| Assuming CREATE TRIGGER order sets PostgreSQL order | PostgreSQL uses alphabetical name order for same-kind triggers | Understand naming and kind rules |
| Assuming all triggers across all tables run globally alphabetically | Differing timings, levels, and nested statements | Map the actual impact graph |
| Log created despite 0-row UPDATE | Statement trigger runs once | Distinguish statement event from affected rows |
| `UPDATE SET qty = qty` still calls row trigger | UPDATE is still an event even with unchanged values | Use `WHEN` comparing OLD and NEW |
| Using `UPDATE OF col` to check value changes | `UPDATE OF` checks columns listed in `SET` | Use `WHEN` with `IS DISTINCT FROM` |
| BEFORE ROW unknowingly returning NULL | PostgreSQL skips the row | Return `NEW` when saving |
| AFTER ROW returning NEW expecting to edit the row | AFTER return value is ignored | Modify `NEW` in BEFORE |
| AFTER UPDATE re-updating the same row | Direct recursion | Modify `NEW` in BEFORE instead of issuing a second UPDATE |
| Trigger cycle A → B → A | Indirect recursion lacking a stop condition | Clear states, unique event IDs, one-way flow |
| Skipping nested triggers whenever depth > 1 | Blocks legitimate chains too | Use depth for debugging, business state for guards |
| Final trigger fails yet expecting prior logs to persist | Shared transaction | Handle rollbacks/exceptions properly |
| Gaps in trace IDs after rollback | Sequences do not roll back | Never use contiguous IDs to count successful events |
| Sending email directly inside a trigger | HTTP/email cannot roll back | Write to outbox, send after commit |
| Using TRUNCATE instead of DELETE and losing row audits | TRUNCATE does not fire DELETE row triggers | Use the proper event |
| Overlooking FK CASCADE | DML on other tables fires downstream triggers | Map the FK and trigger graph |
| Assuming multi-row processing follows ascending ID | No guaranteed row traversal order | Write set-based logic |
| Row trigger running a large SELECT per row | N+1 cost | Transition tables / statement processing |
| Joining old/new on a modified key | Fails to match both versions | Choose an immutable identifier |
| Disabling triggers to hide recursion | Risks losing audits/FK logic | Fix design; strictly govern disable/enable |
| Porting alphabetical ordering to MySQL/Oracle | Other DBMSs have different ordering rules | Use `FOLLOWS`/`PRECEDES` or merge logic |
| Reading one row from `inserted` in SQL Server | `inserted`/`deleted` are sets | Write multi-row SQL |
| Oracle row trigger modifying the mutating table | `ORA-04091` error can occur | Redesign / use compound triggers |
| Copying PL/pgSQL `NEW.column :=` into SQLite | Different syntax/semantics | Write idiomatic SQLite and check pragmas |

## 22. Practice Exercises with Answers

Exercises use the `lab_t354_*` tables created above. Each data-modifying exercise uses `BEGIN ... ROLLBACK` to preserve initial data. Snippets marked **do not run** are for analysis only, not to be executed on important data.

### Exercise 1 — BEFORE Trigger Ordering

**Task:** Update row 101 to code `'  note-x  '` and quantity 6. Which trigger runs first? What is the final label?

**Answer:** A normalizes to **NOTE-X**, B builds label **NOTE-X:6**, and C updates the timestamp because values changed.

~~~sql
BEGIN;
UPDATE lab_t354_items
SET item_code = '  note-x  ', quantity = 6
WHERE item_id = 101
RETURNING item_code, quantity, item_label;
ROLLBACK;
~~~

### Exercise 2 — ROW vs. STATEMENT

**Task:** One UPDATE modifies three rows. There is one BEFORE UPDATE ROW, one AFTER UPDATE ROW, and one AFTER UPDATE STATEMENT trigger, with no restrictive WHEN clauses.

**Answer:** BEFORE ROW **3 times**, AFTER ROW **3 times**, AFTER STATEMENT **1 time** in standard execution. Never infer row processing order from primary key values.

### Exercise 3 — Zero-Row UPDATE

~~~sql
BEGIN;
UPDATE lab_t354_items SET quantity = 9 WHERE item_id = -999;
SELECT trigger_name FROM lab_t354_trace ORDER BY trace_id;
ROLLBACK;
~~~

**Answer:** zero row triggers run because no rows matched; `lab_t354_after_statement` still inserts one log entry.

### Exercise 4 — BEFORE RETURN NULL

**Task:** On `lab_t354_gate`, insert three rows: KEEP, SKIP, KEEP.

**Answer:** only **the two KEEP rows** are saved; the SKIP row triggers `RETURN NULL` in BEFORE ROW and is not inserted.

### Exercise 5 — Why Is Self-Updating in AFTER Dangerous?

~~~sql
-- DO NOT RUN.
-- Inside an AFTER UPDATE trigger:
UPDATE lab_t354_items
SET updated_at = clock_timestamp()
WHERE item_id = NEW.item_id;
~~~

**Answer:** the inner UPDATE **re-fires the same AFTER UPDATE trigger**, creating a recursive loop. Set `NEW.updated_at` in an appropriate BEFORE ROW trigger instead of issuing a new UPDATE.

### Exercise 6 — Auditing Only When Quantity Actually Changes

**Task:** Write the WHEN condition.

**Answer:**

~~~sql
WHEN (OLD.quantity IS DISTINCT FROM NEW.quantity)
~~~

Do not use `UPDATE OF quantity` thinking it tests value inequality.

### Exercise 7 — Trigger Chain A → B → C

~~~sql
BEGIN;
INSERT INTO lab_t354_orders(
    order_id, customer_code, requested_qty
) VALUES (5001, 'C001', 2);

SELECT stage, trigger_depth
FROM lab_t354_chain_trace
WHERE order_id = 5001
ORDER BY trace_id;
ROLLBACK;
~~~

**Answer:** A creates the reservation, B creates the outbox row, and C writes the trace. **Start** order is A → B → C; completion markers appear as **C (depth 3), B (2), A (1)**.

### Exercise 8 — pg_trigger_depth

**Task:** What are the depths of direct trigger A and nested trigger C?

**Answer:** A is **1**, C is **3** in our chain, while `SELECT pg_trigger_depth()` outside any trigger is **0**. Depth alone does not prove an event is valid or already processed.

### Exercise 9 — Indirect Recursion

**Scenario:** AFTER UPDATE on A inserts into B, and AFTER INSERT on B updates A back, even when no values change.

**Answer:** Risk of an A → B → A loop. Prevent it using **real state-transition conditions**, unique event IDs, one-way flow, or proper idempotency—not merely disabling trigger B.

### Exercise 10 — Chain Rollback

**Task:** An `INSERT orders` produces reservation, outbox, and trace rows, followed by ROLLBACK.

**Answer:** none of the new rows across the entire chain **are persisted**. Identity sequences keep allocated numbers, so subsequent IDs need not be contiguous.

### Exercise 11 — TRUNCATE vs. DELETE

**Question:** Does PostgreSQL `TRUNCATE` fire AFTER DELETE FOR EACH ROW for every row?

**Answer:** **no**. TRUNCATE has its own statement-level trigger event; it is not equivalent to DELETE when per-row auditing is required.

### Exercise 12 — Transition Tables

**Task:** Audit price changes across many rows using a single AFTER statement trigger.

**Answer:** use:

~~~sql
-- Syntax template; requires real function/table:
AFTER UPDATE ON some_table
REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows
FOR EACH STATEMENT
~~~

Inside the function, run `INSERT ... SELECT` over `old_rows`/`new_rows`, join on an immutable key, and filter for prices that actually changed. Full runnable example is in Section 17.

### Exercise 13 — UPDATE OF

**Question:** Can `AFTER UPDATE OF quantity` fire on `SET quantity = quantity`?

**Answer:** **yes**, because `quantity` is named in `SET`. To check actual changes, use `OLD.quantity IS DISTINCT FROM NEW.quantity`.

### Exercise 14 — Deferred Constraint Triggers

**Question:** Must a `DEFERRABLE INITIALLY DEFERRED` constraint trigger run immediately before AFTER STATEMENT in the same command?

**Answer:** **no**. It can be deferred until constraints are checked later, such as right before COMMIT. Its `WHEN` clause is evaluated at event time to decide whether to queue it.

### Exercise 15 — Listing Triggers

~~~sql
SELECT tgname, pg_get_triggerdef(oid)
FROM pg_trigger
WHERE tgrelid = 'lab_t354_items'::regclass
  AND NOT tgisinternal
ORDER BY tgname;
~~~

**Answer:** returns the names and definitions of user triggers on the sample table so previously created triggers aren't overlooked.

### Exercise 16 — Do MySQL and PostgreSQL Share the Same Ordering?

**Answer:** **no**. PostgreSQL orders same-kind triggers alphabetically by name. MySQL defaults to creation order and supports `FOLLOWS`/`PRECEDES` by version. Never rely on alphabetical names when porting to MySQL.

### Exercise 17 — SQL Server 50-Row UPDATE

**Question:** Is a SQL Server AFTER UPDATE trigger invoked 50 times, once per row?

**Answer:** **no** in the SQL Server DML trigger model. It executes **once at statement level**, and `inserted`/`deleted` virtual tables hold 50 rows. The function must be set-based.

### Exercise 18 — Oracle Mutating Tables

**Question:** What risk does an Oracle row trigger face when reading or modifying the same table currently being updated by DML?

**Answer:** it can throw **ORA-04091** (mutating table) in disallowed contexts. Consider compound triggers, statement-level logic, or another Oracle-appropriate design.

### Exercise 19 — Why Use an Outbox?

**Scenario:** A trigger sends an email successfully, and the database transaction subsequently rolls back.

**Answer:** the sent email **cannot be recalled**. Inserting an outbox row in the same transaction and having a worker send after commit is much safer; the worker must support retries and idempotency.

### Exercise 20 — Choosing a Trigger

| Task | PostgreSQL choice |
| --- | --- |
| Normalize code before write | `BEFORE INSERT/UPDATE FOR EACH ROW`, edit `NEW` |
| Audit OLD/NEW values after UPDATE | `AFTER UPDATE FOR EACH ROW` with WHEN as needed |
| Audit entire statement row set | `AFTER UPDATE FOR EACH STATEMENT` + transition tables |
| Replace writes on a view | `INSTEAD OF` row trigger on view in eligible contexts |

## 23. Quick Reference

| Question | Principle |
| --- | --- |
| What can BEFORE ROW do? | Edit `NEW`; `RETURN NULL` skips the row |
| Does AFTER ROW use RETURN NEW to edit rows? | **No**, AFTER return values are ignored |
| Do STATEMENT triggers run on 0-row UPDATEs? | **Yes, they can**, without matching rows |
| How are same-kind triggers ordered in PostgreSQL? | **Alphabetically by name**, not CREATE order |
| Is multi-row processing order guaranteed? | **No** |
| Does UPDATE OF mean the column value changed? | **No**, it only checks columns named in SET |
| What does AFTER re-updating the same row risk? | **Direct recursion** |
| What is A → B → A? | **Indirect recursion** |
| How do you prevent recursion? | State-transition checks, one-way flow, event/idempotency keys, BEFORE NEW |
| What is `pg_trigger_depth()` for? | Observing **nesting depth**, not a general stopping rule |
| Does a failure at chain end fail the root command? | It can **roll back the entire statement/transaction** |
| Does TRUNCATE fire DELETE ROW triggers? | **No** in PostgreSQL |
| Do FK CASCADEs involve triggers? | Possibly, and **behavior differs across DBMSs** |
| Do deferred constraint triggers run immediately? | Execution can be **deferred** until constraint checking |
| How to do set-based auditing? | Transition tables in PostgreSQL AFTER STATEMENT when suitable |
| Does SQL Server have a single-row NEW? | Uses set-based **`inserted`/`deleted`** |
| Does MySQL use alphabetical ordering like PostgreSQL? | **No** |
| What must Oracle watch out for? | **Mutating tables** and trigger ordering |
| Does SQLite have recursion? | Controlled by `recursive_triggers` and specific rules |

**Conclusion:** view any SQL statement with triggers as an **impact graph**, not merely a single-table operation. Identify **each trigger's timing and level**, ordering dependencies, **A → B → C** cascades, any cycle back to A, and **business-meaningful stopping conditions**. Well-designed triggers automate work and preserve consistency under tight control; misunderstanding ordering, recursion, and transactions turns them into elusive sources of SQL bugs.
