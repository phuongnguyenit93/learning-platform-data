# IF, CASE, Loops, and Termination Conditions

## 1. Why Do SQL Procedures and Functions Need Flow Control?

SQL is usually learned through **declarative** queries: the author specifies *what result to retrieve or what data to modify*, while the database decides how to execute it.

~~~sql
SELECT order_id, total_amount
FROM sales_orders
WHERE total_amount >= 500;
~~~

However, when writing a **function**, a **procedure**, or a procedural SQL block, you often need multiple conditional steps:

- If an order has already been paid, reject processing it a second time; if it is still new, proceed.
- If the amount is large, route it to a manual-review queue; otherwise route it to standard processing.
- Retry up to a number of attempts, stopping once the target is reached or the limit is exceeded.
- Iterate over a set of records to perform a specific action per record.
- Exit a loop, skip the current iteration, or return from the entire function.

These requirements call for **flow-control structures**.

In this lesson, we distinguish the following constructs:

| Construct | Question It Answers | Typical Scope |
| --- | --- | --- |
| `IF ... THEN ... ELSIF ... ELSE ... END IF` | Should this branch of statements execute? | PL/pgSQL and procedural languages |
| `CASE ... WHEN ... THEN ... END CASE` | Which statement group should execute among several cases? | Procedural `CASE` statement |
| `CASE ... WHEN ... THEN ... END` | What **value** does this expression return? | SQL `SELECT`, `UPDATE`, `ORDER BY`, etc. |
| `LOOP ... END LOOP` | Loop unconditionally until an internal exit executes | Procedural languages |
| `WHILE ... LOOP` | Loop while a condition remains true | Procedural languages |
| `FOR ... LOOP` | Iterate over an integer range or query result | Procedural languages |
| `FOREACH ... IN ARRAY` | Iterate over array elements | PL/pgSQL |
| `EXIT [label] [WHEN ...]` | Leave a loop or labeled block | PL/pgSQL |
| `CONTINUE [label] [WHEN ...]` | Skip the rest of the current iteration and proceed to the next | PL/pgSQL |
| `RETURN` | Terminate a function/procedure or return a result | Function/procedure |
| `RAISE EXCEPTION` | Abort processing with an error | PL/pgSQL |

**Goal:** understand the semantics, write runnable examples, control termination conditions, and avoid misusing loops to replace set-based SQL operations.

This lesson belongs to **Database SQL → Procedures and Functions**. The primary reference is **PostgreSQL PL/pgSQL**, followed by comparisons with MySQL stored routines, SQL Server T-SQL, Oracle PL/SQL, and SQLite.

## 2. Distinguishing Declarative SQL from Procedural PL/pgSQL

### 2.1. A SELECT Statement Can Use CASE Without a Procedure

~~~sql
SELECT
    order_id,
    total_amount,
    CASE
        WHEN total_amount >= 500 THEN 'HIGH'
        WHEN total_amount > 0 THEN 'NORMAL'
        ELSE 'ZERO'
    END AS amount_band
FROM sales_orders;
~~~

`CASE ... END` in this example is an **SQL expression**: it returns a **value** for the `amount_band` column of each row.

There is no `IF ... END IF`, no programmer-driven loop, and no need to create a function or procedure.

### 2.2. IF and Loops Are Procedural-Language Statements

PostgreSQL supports the **PL/pgSQL** language with blocks:

~~~sql
DO $$
DECLARE
    v_amount NUMERIC(12, 2) := 120.00;
    v_band   TEXT;
BEGIN
    IF v_amount >= 500 THEN
        v_band := 'HIGH';
    ELSIF v_amount > 0 THEN
        v_band := 'NORMAL';
    ELSE
        v_band := 'ZERO';
    END IF;

    RAISE NOTICE 'Amount band: %', v_band;
END;
$$ LANGUAGE plpgsql;
~~~

The output notice is `Amount band: NORMAL`.

This block **executes statements** conditionally. It uses variable `v_amount`, assignment `:=`, `IF`, and `RAISE NOTICE`—constructs that do not belong to standard SQL `SELECT` syntax.

### 2.3. DO, FUNCTION, and PROCEDURE Differ

| Kind | Declaration | Invocation | When to Use |
| --- | --- | --- | --- |
| Anonymous block | `DO $$ ... $$ LANGUAGE plpgsql;` | Run directly | Experiments or one-off tasks |
| Function | `CREATE FUNCTION ... RETURNS ... LANGUAGE plpgsql AS $$...$$` | `SELECT function_name(...)` or inside compatible SQL | Computing and returning a value or row set |
| Procedure | `CREATE PROCEDURE ... LANGUAGE plpgsql AS $$...$$` | `CALL procedure_name(...)` | Multi-step workflows, mutating data, or side effects |
| Plain SQL | `SELECT`, `UPDATE`, `INSERT`, etc. | Submit SQL statement | Set-based data operations, usually first choice |

Not every DBMS has `DO` or the same function/procedure distinction. `CALL` syntax, transaction-control permissions, and row-set return support vary by system.

### 2.4. BEGIN...END in PL/pgSQL Is Not BEGIN TRANSACTION

~~~sql
DO $$
BEGIN
    RAISE NOTICE 'Inside procedural block';
END;
$$;
~~~

`BEGIN` and `END` here **delimit a procedural statement block**. They **do not automatically start or commit a transaction** in the sense of:

~~~sql
BEGIN;        -- Start SQL transaction
UPDATE ...;   -- Operation within transaction
COMMIT;       -- End transaction
~~~

Separate **program structure** from **transaction boundaries**. In PostgreSQL, functions cannot arbitrarily control transactions with `COMMIT`/`ROLLBACK`; procedures/DO blocks permit transaction control only in specific contexts under strict conditions, such as top-level calls without other restrictions. This lesson does not execute `COMMIT` inside functions or procedures.

### 2.5. Semicolons, Dollar Quoting, and Variable Names

Common elements:

~~~sql
DO $body$
DECLARE
    v_count INTEGER := 0;
BEGIN
    v_count := v_count + 1;
    RAISE NOTICE 'v_count=%', v_count;
END;
$body$ LANGUAGE plpgsql;
~~~

- `$body$ ... $body$` (or `$$ ... $$`) is a **dollar-quoted string holding the block body**; it avoids excessive single-quote escaping.
- `DECLARE` declares variables inside the block.
- `:=` assigns a value to a PL/pgSQL variable.
- Semicolons `;` terminate statements inside the block.
- `END;` ends the block. The `;` after the body string terminates the outer SQL `DO`/`CREATE FUNCTION` statement.

Prefixes like `v_` for variables and `p_` for parameters are **readability conventions**, not syntax requirements. They help prevent ambiguity between PL/pgSQL variables and SQL column names.

## 3. Running Sample Dataset

Create an orders table for the status-management and loop examples. The SQL below uses PostgreSQL.

### 3.1. Create the Table

~~~sql
CREATE TABLE sales_orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL,
    total_amount  NUMERIC(12, 2) NOT NULL,
    order_status  VARCHAR(20) NOT NULL DEFAULT 'NEW',
    attempts      INTEGER NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at  TIMESTAMPTZ,

    CONSTRAINT chk_sales_amount
        CHECK (total_amount >= 0),
    CONSTRAINT chk_sales_attempts
        CHECK (attempts >= 0),
    CONSTRAINT chk_sales_status
        CHECK (
            order_status IN (
                'NEW', 'PROCESSING', 'REVIEW',
                'PAID', 'CANCELLED'
            )
        )
);
~~~

Status definitions **for this example** (not a production payment workflow):

- `NEW`: new order, not yet triaged for processing.
- `PROCESSING`: claimed for further processing, **does not mean payment has been collected**.
- `REVIEW`: requires manual review.
- `PAID`: recorded as payment completed by the authoritative system.
- `CANCELLED`: cancelled order.

`attempts` illustrates a processing-attempt counter. In a real system, clarify idempotency, retries, auditing, and the exact role of each status.

### 3.2. Insert Eight Sample Orders

~~~sql
INSERT INTO sales_orders (
    order_id, customer_id, total_amount, order_status, attempts
)
VALUES
    (101, 10, 120.00, 'NEW',       0),
    (102, 10, 800.00, 'NEW',       0),
    (103, 20,   0.00, 'NEW',       0),
    (104, 20, 250.00, 'PAID',      1),
    (105, 30,  75.00, 'CANCELLED', 0),
    (106, 30, 600.00, 'NEW',       1),
    (107, 40, 300.00, 'REVIEW',    2),
    (108, 40,  50.00, 'NEW',       0);
~~~

| order_id | total_amount | order_status | attempts |
| ---: | ---: | --- | ---: |
| 101 | 120.00 | NEW | 0 |
| 102 | 800.00 | NEW | 0 |
| 103 | 0.00 | NEW | 0 |
| 104 | 250.00 | PAID | 1 |
| 105 | 75.00 | CANCELLED | 0 |
| 106 | 600.00 | NEW | 1 |
| 107 | 300.00 | REVIEW | 2 |
| 108 | 50.00 | NEW | 0 |

This lesson uses the dataset to:

- Classify amounts with `IF` and `CASE`;
- Perform valid status transitions;
- Iterate over `NEW` orders;
- Control loop execution and termination conditions;
- Compare loops against a single set-based `UPDATE`.

### 3.3. Practicing Inside Test Transactions

For data-modifying examples, use:

~~~sql
BEGIN;

-- Call a procedure or run DO/UPDATE against the sample table.

SELECT order_id, order_status, attempts
FROM sales_orders
ORDER BY order_id;

ROLLBACK;
~~~

In PostgreSQL, `ROLLBACK` undoes transactional data changes in the example. If a statement fails and the transaction enters an aborted state, execute `ROLLBACK` (or roll back to a savepoint) before continuing.

**Never run arbitrary bulk-update blocks on production.** Examples are explained relative to the initial dataset, so run sections one by one and roll back or reset data between runs so results stay easy to compare.

## 4. IF ... THEN ... ELSIF ... ELSE ... END IF

### 4.1. Simple IF

PostgreSQL PL/pgSQL syntax:

~~~sql
IF condition THEN
    statements;
END IF;
~~~

Example:

~~~sql
DO $$
DECLARE
    v_amount NUMERIC(12, 2) := 800.00;
BEGIN
    IF v_amount >= 500 THEN
        RAISE NOTICE 'Manual review required';
    END IF;
END;
$$ LANGUAGE plpgsql;
~~~

Since `v_amount >= 500` is `TRUE`, the notice is emitted.

`IF` decides **whether to run or skip a group of statements**, rather than returning a value directly like an SQL `CASE` expression.

### 4.2. IF...ELSE: Exactly One of Two Branches

~~~sql
DO $$
DECLARE
    v_stock INTEGER := 0;
BEGIN
    IF v_stock > 0 THEN
        RAISE NOTICE 'In stock';
    ELSE
        RAISE NOTICE 'Out of stock';
    END IF;
END;
$$;
~~~

Output: `Out of stock`.

`ELSE` handles every case that **does not enter the IF branch**. For conditions that can evaluate to `NULL`, pay attention to three-valued logic in Section 5.

### 4.3. IF...ELSIF...ELSE: Multiple Conditions with Priority Order

~~~sql
DO $$
DECLARE
    v_amount NUMERIC := 120.00;
    v_band TEXT;
BEGIN
    IF v_amount >= 500 THEN
        v_band := 'HIGH';
    ELSIF v_amount >= 100 THEN
        v_band := 'MEDIUM';
    ELSIF v_amount > 0 THEN
        v_band := 'LOW';
    ELSE
        v_band := 'ZERO_OR_UNKNOWN';
    END IF;

    RAISE NOTICE 'Band=%', v_band;
END;
$$;
~~~

Output: `Band=MEDIUM`.

Conditions are evaluated **in order**, and the first branch whose condition is true executes. If `v_amount = 600`, the HIGH branch runs and subsequent branches are skipped.

In **PostgreSQL PL/pgSQL**, the keyword is **`ELSIF`**. Some other languages/DBMSs use `ELSEIF`; do not copy syntax blindly between systems.

### 4.4. Common Bug: Ordering Broad Conditions Before Narrow Ones

~~~sql
-- Logically flawed example.
IF v_amount > 0 THEN
    v_band := 'POSITIVE';
ELSIF v_amount >= 500 THEN
    v_band := 'HIGH';
ELSE
    v_band := 'ZERO';
END IF;
~~~

With `v_amount = 800`, `v_amount > 0` already matches, so the HIGH branch **is never reached**. This is a logic error, not a syntax error.

When conditions overlap, place **more specific / higher-priority cases first** and document the branch-selection policy.

### 4.5. Nested IF

~~~sql
DO $$
DECLARE
    v_status TEXT := 'NEW';
    v_amount NUMERIC := 600.00;
BEGIN
    IF v_status = 'NEW' THEN
        IF v_amount >= 500 THEN
            RAISE NOTICE 'New order needs review';
        ELSE
            RAISE NOTICE 'New order routed to normal processing';
        END IF;
    ELSE
        RAISE NOTICE 'Order is not in NEW status';
    END IF;
END;
$$;
~~~

Nesting is appropriate when the second condition only makes sense **after the first condition holds**. Too many levels of IF become hard to read; when every branch just returns a value, consider `CASE`, a configuration table, or extracting a small function.

## 5. NULL and Three-Valued Logic in IF

### 5.1. TRUE, FALSE, and UNKNOWN

In SQL, comparisons involving `NULL` normally produce **UNKNOWN/NULL** rather than `TRUE` or `FALSE`.

~~~sql
SELECT
    NULL = 0      AS null_equals_zero,
    NULL <> 0     AS null_not_equal_zero,
    NULL IS NULL  AS null_is_missing;
~~~

The first two comparison expressions evaluate to `NULL`, while `NULL IS NULL` is `TRUE`.

### 5.2. IF Enters THEN Only When the Condition Is TRUE

In PL/pgSQL:

~~~sql
DO $$
DECLARE
    v_amount NUMERIC := NULL;
BEGIN
    IF v_amount >= 500 THEN
        RAISE NOTICE 'HIGH';
    ELSE
        RAISE NOTICE 'Does not satisfy HIGH condition';
    END IF;
END;
$$;
~~~

The ELSE branch runs because `v_amount >= 500` evaluates to `NULL`, not TRUE.

**However, entering ELSE does not prove the value is under 500!** It also covers **unknown/missing** values. If business logic must distinguish missing data, check `IS NULL` first.

~~~sql
DO $$
DECLARE
    v_amount NUMERIC := NULL;
BEGIN
    IF v_amount IS NULL THEN
        RAISE NOTICE 'Missing amount';
    ELSIF v_amount >= 500 THEN
        RAISE NOTICE 'HIGH';
    ELSE
        RAISE NOTICE 'BELOW_HIGH';
    END IF;
END;
$$;
~~~

### 5.3. Never Use = NULL

~~~sql
-- Wrong intent:
IF v_amount = NULL THEN
    RAISE NOTICE 'Missing';
END IF;
~~~

Use:

~~~sql
IF v_amount IS NULL THEN
    RAISE NOTICE 'Missing';
END IF;
~~~

To compare two potentially NULL values safely in PostgreSQL:

~~~sql
IF v_old_value IS DISTINCT FROM v_new_value THEN
    RAISE NOTICE 'Value changed';
END IF;
~~~

`IS DISTINCT FROM` always returns TRUE or FALSE even when NULLs are involved, detecting transitions between NULL and a concrete value.

### 5.4. AND and OR Do Not Replace Explicit Input Guards

An expression:

~~~sql
IF p_amount IS NOT NULL AND p_amount > 0 THEN
    ...
END IF;
~~~

means “amount is present and positive”. Yet with side-effecting functions or error-prone operations, do not assume **every expression in SQL/PL/pgSQL is always evaluated strictly left-to-right**. The SQL optimizer and expression evaluator have their own rules.

When guarding against division by zero or unsafe casts, use explicit branching or safe expressions:

~~~sql
IF p_denominator IS NULL OR p_denominator = 0 THEN
    RAISE EXCEPTION 'Denominator must be non-zero and non-NULL';
END IF;

v_result := p_numerator / p_denominator;
~~~

This snippet sits inside a function/procedure assuming `p_denominator`, `p_numerator`, and `v_result` are declared.

## 6. Writing a Function Using IF

### 6.1. Function Returning an Amount Band Label

~~~sql
CREATE OR REPLACE FUNCTION classify_amount(
    p_amount NUMERIC
)
RETURNS TEXT
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_amount IS NULL THEN
        RETURN 'UNKNOWN';
    ELSIF p_amount < 0 THEN
        RAISE EXCEPTION 'Negative amount: %', p_amount;
    ELSIF p_amount >= 500 THEN
        RETURN 'HIGH';
    ELSIF p_amount >= 100 THEN
        RETURN 'MEDIUM';
    ELSIF p_amount > 0 THEN
        RETURN 'LOW';
    ELSE
        RETURN 'ZERO';
    END IF;
END;
$$;
~~~

Usage:

~~~sql
SELECT
    classify_amount(NULL)   AS missing_band,
    classify_amount(0)      AS zero_band,
    classify_amount(50)     AS low_band,
    classify_amount(120)    AS medium_band,
    classify_amount(800)    AS high_band;
~~~

| missing_band | zero_band | low_band | medium_band | high_band |
| --- | --- | --- | --- | --- |
| UNKNOWN | ZERO | LOW | MEDIUM | HIGH |

Calling `classify_amount(-5)` makes the function raise an exception per the example's policy. The `sales_orders.total_amount` column already has a non-negative constraint, but the function can also be called standalone from applications or on other values, so validating the parameter still makes sense.

### 6.2. RETURN Immediately Exits the Function

When executing:

~~~sql
IF p_amount >= 500 THEN
    RETURN 'HIGH';
END IF;
~~~

a `RETURN` statement **terminates the function at that point**, skipping any subsequent statements in the routine.

In a value-returning function, ensure every execution path either returns a valid value or raises an error. Never rely on “falling off the end of the function body” to produce an expected value.

### 6.3. The Same Requirement Can Use SQL CASE

If you only need expression-level classification, PL/pgSQL may not be necessary:

~~~sql
SELECT
    order_id,
    total_amount,
    CASE
        WHEN total_amount >= 500 THEN 'HIGH'
        WHEN total_amount >= 100 THEN 'MEDIUM'
        WHEN total_amount > 0 THEN 'LOW'
        ELSE 'ZERO'
    END AS amount_band
FROM sales_orders
ORDER BY order_id;
~~~

Because `total_amount` in the sample table is `NOT NULL` and non-negative, the ELSE branch corresponds to 0. This is usually **simpler and easier to optimize** when transforming a data set in a single SELECT.

A PL/pgSQL function becomes useful when you want to reuse the rule by name, perform rich error validation, or coordinate stateful multi-step control flow.

## 7. SQL CASE Expression vs. PL/pgSQL CASE Statement

Both constructs are named `CASE`, yet they **differ in where they are used and what they produce**.

### 7.1. CASE Expression in SQL

Searched `CASE` structure:

~~~sql
CASE
    WHEN condition_1 THEN value_1
    WHEN condition_2 THEN value_2
    ELSE fallback_value
END
~~~

Example:

~~~sql
SELECT
    order_id,
    order_status,
    CASE
        WHEN order_status = 'PAID' THEN 'Paid'
        WHEN order_status = 'CANCELLED' THEN 'Cancelled'
        ELSE 'Incomplete'
    END AS status_label
FROM sales_orders;
~~~

`CASE ... END` returns **a single value** for `status_label`. It can appear in `SELECT`, `ORDER BY`, or expressions inside `UPDATE SET`.

The simple `CASE` form compares one expression against candidate values:

~~~sql
SELECT
    order_id,
    CASE order_status
        WHEN 'NEW'        THEN 'New'
        WHEN 'PROCESSING' THEN 'Processing'
        WHEN 'REVIEW'     THEN 'Needs review'
        WHEN 'PAID'       THEN 'Paid'
        WHEN 'CANCELLED'  THEN 'Cancelled'
        ELSE 'Unknown'
    END AS status_label
FROM sales_orders;
~~~

### 7.2. CASE Statement in PL/pgSQL

Inside a procedural block, `CASE` chooses **which statement group to execute**, rather than just returning a value:

~~~sql
DO $$
DECLARE
    v_status TEXT := 'NEW';
    v_message TEXT;
BEGIN
    CASE v_status
        WHEN 'NEW' THEN
            v_message := 'Awaiting intake';
        WHEN 'PROCESSING' THEN
            v_message := 'Processing';
        WHEN 'REVIEW' THEN
            v_message := 'Needs approval';
        WHEN 'PAID' THEN
            v_message := 'Completed';
        WHEN 'CANCELLED' THEN
            v_message := 'Cancelled';
        ELSE
            v_message := 'Invalid status';
    END CASE;

    RAISE NOTICE '%', v_message;
END;
$$;
~~~

**How to tell them apart:** the PL/pgSQL statement ends with **`END CASE;`**, whereas the SQL expression ends with **`END`** followed by the surrounding SQL clause.

### 7.3. Searched CASE Statement

~~~sql
DO $$
DECLARE
    v_amount NUMERIC := 800;
    v_review BOOLEAN;
BEGIN
    CASE
        WHEN v_amount IS NULL THEN
            RAISE EXCEPTION 'Missing amount';
        WHEN v_amount >= 500 THEN
            v_review := TRUE;
        ELSE
            v_review := FALSE;
    END CASE;

    RAISE NOTICE 'Review required: %', v_review;
END;
$$;
~~~

Each branch can execute **multiple statements**, such as variable assignments, notices, or SQL queries, as needed.

### 7.4. What Happens Without ELSE?

This is a critical distinction:

| Scenario | SQL `CASE` Expression | PL/pgSQL `CASE` Statement |
| --- | --- | --- |
| A WHEN branch matches | Returns that branch's value | Executes that branch's statements |
| No branch matches, ELSE present | Returns the ELSE expression | Executes the ELSE statements |
| No branch matches, **no ELSE** | Expression evaluates to **NULL** | PL/pgSQL raises **`CASE_NOT_FOUND`** |
| Closing keyword | `END` | `END CASE;` |

SQL example:

~~~sql
SELECT CASE
    WHEN 1 = 2 THEN 'MATCH'
END AS result;
-- result = NULL
~~~

PL/pgSQL example that raises an error at runtime:

~~~sql
DO $$
DECLARE
    v_status TEXT := 'UNKNOWN';
BEGIN
    CASE v_status
        WHEN 'PAID' THEN
            RAISE NOTICE 'Paid';
        WHEN 'NEW' THEN
            RAISE NOTICE 'New';
    END CASE;
END;
$$;
-- PL/pgSQL: CASE_NOT_FOUND
~~~

If a `CASE` statement is expected to cover every valid value, add an `ELSE` branch to handle unexpected states, for example:

~~~sql
ELSE
    RAISE EXCEPTION 'Unsupported status: %', v_status;
~~~

In MySQL and Oracle, `CASE` statements follow a similar concept for unmatched branches, though exact error codes and syntax differ; do not extrapolate SQL CASE expression behavior to procedural CASE statements.

### 7.5. Simple CASE and NULL

A simple CASE:

~~~sql
CASE v_status
    WHEN NULL THEN
        v_message := 'Missing';
    ELSE
        v_message := 'Other';
END CASE;
~~~

**is not the right way to check for NULL**: equality comparison against NULL does not evaluate to TRUE as intended. Use a searched CASE or IF:

~~~sql
CASE
    WHEN v_status IS NULL THEN
        v_message := 'Missing';
    ELSE
        v_message := 'Other';
END CASE;
~~~

### 7.6. CASE Inside UPDATE Often Replaces Loops

Requirement: classify `NEW` orders with amount `>= 500` as `REVIEW`, and the rest as `PROCESSING`. In PostgreSQL:

~~~sql
BEGIN;

UPDATE sales_orders
SET order_status = CASE
    WHEN total_amount >= 500 THEN 'REVIEW'
    ELSE 'PROCESSING'
END
WHERE order_status = 'NEW'
RETURNING
    order_id, total_amount, order_status;

ROLLBACK;
~~~

On the sample data, the five NEW orders are 101, 102, 103, 106, and 108. Results:

| order_id | amount | new status |
| ---: | ---: | --- |
| 101 | 120 | PROCESSING |
| 102 | 800 | REVIEW |
| 103 | 0 | PROCESSING |
| 106 | 600 | REVIEW |
| 108 | 50 | PROCESSING |

**This is a set-based UPDATE**, usually clearer and more efficient than writing a FOR loop to UPDATE one row at a time when every row simply computes a `CASE` expression.

## 8. LOOP and EXIT: Loops Without a Leading Condition

### 8.1. Basic LOOP Syntax

~~~sql
LOOP
    statements;
    EXIT WHEN exit_condition;
END LOOP;
~~~

A `LOOP` with no condition at the top can run **indefinitely** unless an exit path is actually reached.

Example counting from 1 to 5:

~~~sql
DO $$
DECLARE
    v_counter INTEGER := 0;
BEGIN
    LOOP
        v_counter := v_counter + 1;
        RAISE NOTICE 'Counter: %', v_counter;

        EXIT WHEN v_counter >= 5;
    END LOOP;
END;
$$;
~~~

Emitted notices:

~~~text
Counter: 1
Counter: 2
Counter: 3
Counter: 4
Counter: 5
~~~

Statement order matters: **increment → print → check exit**.

### 8.2. Placing the Exit Condition Before vs. After Changes Results

Two versions:

~~~sql
LOOP
    v_counter := v_counter + 1;
    EXIT WHEN v_counter >= 5;
    RAISE NOTICE '%', v_counter;
END LOOP;
~~~

Starting from 0, this prints only **1, 2, 3, 4**. On the iteration where `v_counter = 5`, it exits before `RAISE NOTICE`.

Compare with:

~~~sql
LOOP
    v_counter := v_counter + 1;
    RAISE NOTICE '%', v_counter;
    EXIT WHEN v_counter >= 5;
END LOOP;
~~~

which prints **1, 2, 3, 4, 5**.

This is a very common *off-by-one* bug when handling retry counts, pagination, or iterative tasks.

### 8.3. EXIT WHEN Acting as a Guard Condition in LOOP

~~~sql
DO $$
DECLARE
    v_attempt INTEGER := 0;
    v_max_attempt INTEGER := 3;
BEGIN
    LOOP
        EXIT WHEN v_attempt >= v_max_attempt;

        v_attempt := v_attempt + 1;
        RAISE NOTICE 'Attempt %', v_attempt;
    END LOOP;
END;
$$;
~~~

Result: **three iterations**, with no infinite loop because the counter increments monotonically toward a fixed bound.

Every sound loop must define:

1. **Initial state**.
2. **Termination condition**.
3. **Progress step** moving toward the termination condition.
4. **Safety bound** in case external state never changes.
5. **Exhaustion behavior**: success, error, or pending status?

### 8.4. Never Use LOOP to “Wait Forever” on External State

Dangerous pattern:

~~~sql
-- Dangerous idea; do not run:
LOOP
    SELECT order_status
    INTO v_status
    FROM sales_orders
    WHERE order_id = 101;

    EXIT WHEN v_status = 'PAID';
END LOOP;
~~~

Risks:

- If the status never transitions to PAID, the loop never terminates.
- Tightly polling in a loop hammers CPU and database resources.
- The transaction may hold an older snapshot and never observe external commits as expected.
- Keeping a transaction open for a long time holds locks, blocks vacuum/cleanup, and increases contention.
- If no row is found, `v_status` becomes NULL and `EXIT WHEN v_status = 'PAID'` is never TRUE.

Instead, wait via **queues, schedulers, or notifications**, or application-level polling with backoff, timeouts, and clean transaction boundaries—never an infinite busy-wait SQL loop.

## 9. WHILE: Checking the Condition Before Each Iteration

### 9.1. Syntax

~~~sql
WHILE boolean_condition LOOP
    statements;
END LOOP;
~~~

Example:

~~~sql
DO $$
DECLARE
    v_counter INTEGER := 1;
BEGIN
    WHILE v_counter <= 5 LOOP
        RAISE NOTICE 'Counter %', v_counter;
        v_counter := v_counter + 1;
    END LOOP;
END;
$$;
~~~

Output sequence: 1, 2, 3, 4, 5.

The condition `v_counter <= 5` is checked **before entering each iteration**. If `v_counter` starts at 6, the loop body runs zero times.

### 9.2. How WHILE Differs from LOOP + EXIT WHEN

These two patterns have equivalent intent here:

~~~sql
WHILE v_counter < 5 LOOP
    v_counter := v_counter + 1;
END LOOP;
~~~

and:

~~~sql
LOOP
    EXIT WHEN v_counter >= 5;
    v_counter := v_counter + 1;
END LOOP;
~~~

Both stop once `v_counter` reaches at least 5, assuming valid initialization and no other mutations.

**WHILE** is convenient when the continuation condition is clear upfront. **LOOP + EXIT WHEN** is convenient when at least one step must execute before deciding whether to stop, or when multiple exit points exist.

### 9.3. You Must Advance the Control Variable

Wrong:

~~~sql
-- DO NOT RUN: infinite loop.
DO $$
DECLARE
    v_counter INTEGER := 1;
BEGIN
    WHILE v_counter <= 5 LOOP
        RAISE NOTICE 'Counter %', v_counter;
        -- Missing v_counter := v_counter + 1;
    END LOOP;
END;
$$;
~~~

Because `v_counter` stays 1 forever, the condition remains TRUE and the loop never ends.

A version with clear progress:

~~~sql
WHILE v_counter <= 5 LOOP
    RAISE NOTICE '%', v_counter;
    v_counter := v_counter + 1;
END LOOP;
~~~

### 9.4. WHILE with a NULL Condition

If the `WHILE` condition evaluates to NULL/UNKNOWN rather than TRUE, PL/pgSQL does not execute the loop body. Example:

~~~sql
DO $$
DECLARE
    v_limit INTEGER := NULL;
    v_counter INTEGER := 0;
BEGIN
    WHILE v_counter < v_limit LOOP
        v_counter := v_counter + 1;
    END LOOP;

    RAISE NOTICE 'Counter=%', v_counter;
END;
$$;
~~~

Output: `Counter=0`. However, silently skipping the loop because of `NULL` may violate business intent. If `v_limit` is mandatory, validate and reject it:

~~~sql
IF p_limit IS NULL OR p_limit < 0 THEN
    RAISE EXCEPTION 'p_limit must be non-NULL and non-negative';
END IF;
~~~

### 9.5. Bounded Retry Pattern (Not for Catching Arbitrary Errors)

~~~sql
DO $$
DECLARE
    v_attempt INTEGER := 0;
    v_max_attempt INTEGER := 3;
    v_done BOOLEAN := FALSE;
BEGIN
    WHILE v_attempt < v_max_attempt AND NOT v_done LOOP
        v_attempt := v_attempt + 1;

        -- Purely illustrates a completion condition:
        IF v_attempt = 2 THEN
            v_done := TRUE;
        END IF;

        RAISE NOTICE 'Attempt %, done=%', v_attempt, v_done;
    END LOOP;

    IF NOT v_done THEN
        RAISE NOTICE 'Maximum attempts exhausted';
    END IF;
END;
$$;
~~~

This block finishes after iteration 2. **Do not turn this snippet into a blanket production error-retry loop**: deadlocks, serialization failures, timeouts, business conflicts, and bad data require distinct policies. Retries often require rolling back the entire transaction; holding a long transaction inside a function/DO loop is rarely the right solution.

## 10. FOR Over Integer Ranges

### 10.1. FOR i IN lower..upper

PostgreSQL:

~~~sql
DO $$
BEGIN
    FOR i IN 1..5 LOOP
        RAISE NOTICE 'i=%', i;
    END LOOP;
END;
$$;
~~~

The loop variable `i` is implicitly declared for the integer `FOR` loop; you do not need `i INTEGER` in `DECLARE` to use it here.

The output is 1, 2, 3, 4, 5. **Both endpoints are inclusive**, unlike half-open upper bounds in many other programming languages.

### 10.2. REVERSE and BY Step

Counting down:

~~~sql
DO $$
BEGIN
    FOR i IN REVERSE 5..1 LOOP
        RAISE NOTICE '%', i;
    END LOOP;
END;
$$;
~~~

Sequence: 5, 4, 3, 2, 1.

Step of 2:

~~~sql
DO $$
BEGIN
    FOR i IN 1..9 BY 2 LOOP
        RAISE NOTICE '%', i;
    END LOOP;
END;
$$;
~~~

Sequence: 1, 3, 5, 7, 9.

Watch dialect syntax: MySQL stored routines do not have PostgreSQL's `FOR i IN 1..9 BY 2 LOOP` form (typically using `WHILE` or `LOOP`), and Oracle PL/SQL integer FOR loops use different step syntax.

### 10.3. Bounds Are Evaluated Once Upon Loop Entry

Example:

~~~sql
DO $$
DECLARE
    v_upper INTEGER := 3;
BEGIN
    FOR i IN 1..v_upper LOOP
        RAISE NOTICE 'i=%', i;

        v_upper := 10;
    END LOOP;
END;
$$;
~~~

In PostgreSQL PL/pgSQL, integer `FOR` bounds are evaluated once when entering the loop, so reassigning `v_upper` inside the body does not extend the running loop to 10. Output: 1, 2, 3.

If the stop condition must be re-evaluated every iteration against changing state, use `WHILE` or `LOOP + EXIT WHEN` instead of expecting `FOR` to re-read its upper bound.

### 10.4. Zero Iterations When Bounds Do Not Match Direction

~~~sql
DO $$
BEGIN
    FOR i IN 5..1 LOOP
        RAISE NOTICE '%', i;
    END LOOP;
END;
$$;
~~~

With default ascending iteration, lower bound 5 exceeds upper bound 1, so the loop executes zero times. To count down, write `REVERSE 5..1`.

### 10.5. FOR Fits When Iteration Count Is Known Upfront

Use integer `FOR` for:

- A bounded, known number of iterations;
- Generating test data or testing a small algorithm;
- Iterating over indices 1 to N inside a procedural block;
- Cases **not easily expressed in set-based SQL**.

Never use `FOR` to fire millions of individual single-row UPDATEs when one set-based statement can do the same job.

## 11. FOR ... IN SELECT: Iterating Over Query Results

### 11.1. Iterating Row by Row with a RECORD Variable

~~~sql
DO $$
DECLARE
    r RECORD;
BEGIN
    FOR r IN
        SELECT
            order_id,
            total_amount,
            order_status
        FROM sales_orders
        WHERE order_status = 'NEW'
        ORDER BY order_id
    LOOP
        RAISE NOTICE
            'Order %, amount %, status %',
            r.order_id,
            r.total_amount,
            r.order_status;
    END LOOP;
END;
$$;
~~~

The sample data has five NEW orders: `101, 102, 103, 106, 108`. With `ORDER BY order_id`, notices appear in ascending ID order matching the SELECT result.

`r` is a `RECORD` variable receiving one row's columns per iteration. You can access fields such as `r.order_id` and `r.total_amount`.

### 11.2. A FOR Query Does Not Outlive the Statement Block

The loop's scope is the **procedural block**, and the source query executes while the block runs. Once the `DO` block finishes, `r` no longer exists for a standalone SQL SELECT to reference.

In PL/pgSQL, a query `FOR` loop iterates over the rows produced by the query per its execution mechanism. Do not assume it “re-runs a fresh SELECT after every iteration” to pick up your own mid-loop changes or concurrent sessions' commits.

### 11.3. Iterating Rows to Apply Custom Per-Row Handling

~~~sql
BEGIN;

DO $$
DECLARE
    r RECORD;
    v_affected INTEGER;
BEGIN
    FOR r IN
        SELECT
            order_id,
            total_amount
        FROM sales_orders
        WHERE order_status = 'NEW'
        ORDER BY order_id
    LOOP
        IF r.total_amount >= 500 THEN
            UPDATE sales_orders
            SET
                order_status = 'REVIEW',
                attempts = attempts + 1
            WHERE order_id = r.order_id
              AND order_status = 'NEW';
        ELSE
            UPDATE sales_orders
            SET
                order_status = 'PROCESSING',
                attempts = attempts + 1
            WHERE order_id = r.order_id
              AND order_status = 'NEW';
        END IF;

        GET DIAGNOSTICS v_affected = ROW_COUNT;

        RAISE NOTICE
            'Order %, affected rows %',
            r.order_id,
            v_affected;
    END LOOP;
END;
$$;

SELECT order_id, total_amount, order_status, attempts
FROM sales_orders
ORDER BY order_id;

ROLLBACK;
~~~

Without concurrent writers and starting from the baseline data:

| order_id | amount | status after | attempts after |
| ---: | ---: | --- | ---: |
| 101 | 120 | PROCESSING | 1 |
| 102 | 800 | REVIEW | 1 |
| 103 | 0 | PROCESSING | 1 |
| 106 | 600 | REVIEW | 2 |
| 108 | 50 | PROCESSING | 1 |

Orders not in `NEW` remain unchanged.

**Note:** in a system with multiple concurrent workers, selecting a set of rows and updating them one by one can introduce contention. Adding `AND order_status = 'NEW'` reduces the risk of overwriting an already-transitioned row, though you still must consider isolation, locking, idempotency, and affected-row checks. Section 19 shows a better batch pattern.

### 11.4. Zero Rows: The FOR Loop Body Does Not Run

If the `SELECT` in `FOR r IN SELECT ... LOOP` returns 0 rows, the loop body executes zero times. That is not an error by itself.

If business rules require at least one row, add an explicit check or different logic. Never assume `r.order_id` was populated if the loop never ran.

## 12. FOREACH Over Arrays in PL/pgSQL

PostgreSQL supports `FOREACH` to iterate over array elements.

~~~sql
DO $$
DECLARE
    v_status TEXT;
    v_statuses TEXT[] :=
        ARRAY['NEW', 'REVIEW', 'PAID'];
BEGIN
    FOREACH v_status IN ARRAY v_statuses LOOP
        RAISE NOTICE 'Status: %', v_status;
    END LOOP;
END;
$$;
~~~

Emitted notices: NEW, REVIEW, PAID.

`FOREACH` is useful when:

- A procedure or function accepts an array parameter;
- You need per-element validation or procedural actions;
- Working with a small parameter collection inside a block.

Example skipping status `REVIEW`:

~~~sql
DO $$
DECLARE
    v_status TEXT;
BEGIN
    FOREACH v_status IN ARRAY
        ARRAY['NEW', 'REVIEW', 'PAID']
    LOOP
        CONTINUE WHEN v_status = 'REVIEW';
        RAISE NOTICE 'Processing: %', v_status;
    END LOOP;
END;
$$;
~~~

Emits only NEW and PAID.

Do not assume every DBMS has PL/pgSQL-style `FOREACH ... IN ARRAY`. In SQL Server or MySQL, array-like data is represented differently; set-based operations or table-valued parameters are often more idiomatic.

## 13. EXIT, CONTINUE, and RETURN: Three Different Ways to Stop

### 13.1. EXIT Leaves the Loop

~~~sql
DO $$
DECLARE
    v_i INTEGER := 0;
BEGIN
    LOOP
        v_i := v_i + 1;

        EXIT WHEN v_i > 3;
        RAISE NOTICE 'i=%', v_i;
    END LOOP;

    RAISE NOTICE 'Exited the loop';
END;
$$;
~~~

The loop emits 1, 2, 3, and execution continues at `RAISE NOTICE 'Exited the loop'`.

`EXIT` **does not terminate the entire function**. It only exits the enclosing loop or the specified labeled block.

### 13.2. CONTINUE Skips the Remainder of One Iteration

~~~sql
DO $$
BEGIN
    FOR i IN 1..6 LOOP
        CONTINUE WHEN i % 2 = 0;
        RAISE NOTICE 'Odd number %', i;
    END LOOP;
END;
$$;
~~~

Notices: 1, 3, 5. Even iterations are still visited, yet `CONTINUE` skips the rest of the loop body and advances to the next iteration.

### 13.3. RETURN Terminates the Function

~~~sql
CREATE OR REPLACE FUNCTION first_positive(
    p_numbers INTEGER[]
)
RETURNS INTEGER
LANGUAGE plpgsql
AS $$
DECLARE
    v_number INTEGER;
BEGIN
    IF p_numbers IS NULL THEN
        RETURN NULL;
    END IF;

    FOREACH v_number IN ARRAY p_numbers LOOP
        IF v_number > 0 THEN
            RETURN v_number;
        END IF;
    END LOOP;

    RETURN NULL;
END;
$$;
~~~

Test:

~~~sql
SELECT
    first_positive(ARRAY[-3, 0, 7, 9]) AS first_value,
    first_positive(ARRAY[-3, 0]) AS not_found;
~~~

Results: `first_value = 7` and `not_found = NULL`.

`RETURN v_number` exits **the entire function** immediately upon finding the first positive number, without finishing the FOREACH loop. By contrast, `EXIT` leaves the FOREACH loop and continues executing statements after the loop.

### 13.4. Comparison Table

| Statement | Effect | Where Execution Continues |
| --- | --- | --- |
| `EXIT;` | Exits the innermost loop | Immediately after that loop's `END LOOP` |
| `EXIT WHEN condition;` | Exits only if condition is TRUE | After the loop when satisfied |
| `CONTINUE;` | Skips the rest of the current iteration | Next iteration of the innermost loop |
| `CONTINUE WHEN condition;` | Skips iteration only if condition is TRUE | Next iteration when satisfied |
| `EXIT loop_label;` | Exits the labeled loop | After the labeled loop |
| `CONTINUE loop_label;` | Jumps to the next iteration of the labeled loop | Next iteration of the labeled loop |
| `RETURN value;` | Ends a scalar function and returns a value | Returns to the caller |
| `RETURN;` | Ends a procedure or compatible function | Returns to the caller |
| `RAISE EXCEPTION;` | Raises an error, catchable by an appropriate handler | Aborts or transfers control to exception handling |

### 13.5. Labeling Nested Loops

With nested loops, an unlabeled `EXIT` exits only the innermost loop. To exit an outer loop, attach a label:

~~~sql
DO $$
BEGIN
    <<outer_loop>>
    FOR i IN 1..3 LOOP
        FOR j IN 1..3 LOOP
            RAISE NOTICE 'i=%, j=%', i, j;

            EXIT outer_loop WHEN i * j >= 4;
        END LOOP;
    END LOOP outer_loop;

    RAISE NOTICE 'Exited outer_loop';
END;
$$;
~~~

Execution trace:

~~~text
i=1, j=1
i=1, j=2
i=1, j=3
i=2, j=1
i=2, j=2  ← condition 2*2 >= 4, exits outer_loop
Exited outer_loop
~~~

Labels clarify exit scope. Avoid deeply nested labeled loops when you can extract the inner logic into a readable function.

### 13.6. CONTINUE Targeting an Outer Loop

Example:

~~~sql
DO $$
BEGIN
    <<outer_loop>>
    FOR i IN 1..3 LOOP
        FOR j IN 1..3 LOOP
            CONTINUE outer_loop WHEN j = 2;
            RAISE NOTICE 'i=%, j=%', i, j;
        END LOOP;
    END LOOP outer_loop;
END;
$$;
~~~

Whenever the inner loop reaches `j = 2`, execution skips the rest of the **outer loop iteration for `i`** and advances to the next `i`. It does **not** merely skip `j = 2` in the inner loop.

Labels must target the intended loop. Always verify `CONTINUE label` semantics carefully in nested algorithms.

## 14. Choosing a Loop Construct by Termination Condition

| Need | Suggested Construct | Why |
| --- | --- | --- |
| Known 5 iterations | `FOR i IN 1..5 LOOP` | Clear bounds, avoids forgetting counter increments |
| Loop while variable is below threshold | `WHILE condition LOOP` | Condition sits right at the loop header |
| Must execute at least one step before checking stop | `LOOP ... EXIT WHEN ...` | Condition is evaluated after the action |
| Iterate over SELECT results | `FOR r IN SELECT ... LOOP` | No manual cursor management needed for simple cases |
| Iterate over array elements | `FOREACH ... IN ARRAY` | Direct PL/pgSQL array traversal |
| Skip non-matching items | `CONTINUE WHEN ...` | Explicitly skips one iteration |
| Stop function once result is found | `RETURN` | Avoids running remaining steps |
| Break out of all nested loops | `EXIT outer_label` or `RETURN` | Explicit exit scope |

**The key question is not merely “which loop runs?”, but “by what mechanism is this loop guaranteed to terminate?”**

### 14.1. Termination Argument Using a Progress Variable

For example, processing at most `p_max_attempts` attempts:

~~~text
Invariant:   0 <= v_attempt <= p_max_attempts
Init:        v_attempt = 0
Progress:    v_attempt increases by exactly 1 per iteration
Condition:   continue while v_attempt < p_max_attempts
Termination: after at most p_max_attempts iterations
~~~

If `v_attempt` fails to increase, or if the threshold grows unboundedly alongside it, the termination argument breaks.

### 14.2. Never Depend on Unchanging State in the Condition

Wrong:

~~~sql
-- Do not run in production: if status never changes, loops forever.
WHILE v_status = 'NEW' LOOP
    RAISE NOTICE 'Waiting for processing';
END LOOP;
~~~

Nothing inside the loop updates `v_status`, so the condition can never become FALSE. If status is updated by another process, you would need variable refresh, transaction snapshot management, timeouts, and iteration caps.

### 14.3. Stopping on Success vs. Stopping on Limit Are Different Outcomes

A search function might stop because:

- It found the result;
- It scanned the entire source without finding a match;
- It hit the maximum iteration limit;
- The user cancelled;
- An unexpected error occurred.

Do not lump all of these together as “completed successfully”. If the function returns a status, distinguish `FOUND`, `NOT_FOUND`, `LIMIT_REACHED`, or raise an exception per contract.

## 15. SELECT INTO, FOUND, and GET DIAGNOSTICS for Branching

### 15.1. SELECT INTO Assigns Query Results to Variables in PL/pgSQL

Example function reading an order's status:

~~~sql
CREATE OR REPLACE FUNCTION describe_order(
    p_order_id INTEGER
)
RETURNS TEXT
LANGUAGE plpgsql
AS $$
DECLARE
    v_status TEXT;
BEGIN
    SELECT o.order_status
    INTO v_status
    FROM sales_orders AS o
    WHERE o.order_id = p_order_id;

    IF NOT FOUND THEN
        RETURN 'NOT_FOUND';
    END IF;

    CASE v_status
        WHEN 'NEW' THEN
            RETURN 'Awaiting triage';
        WHEN 'PROCESSING' THEN
            RETURN 'Processing';
        WHEN 'REVIEW' THEN
            RETURN 'Needs review';
        WHEN 'PAID' THEN
            RETURN 'Paid';
        WHEN 'CANCELLED' THEN
            RETURN 'Cancelled';
        ELSE
            RAISE EXCEPTION
                'Invalid status: %', v_status;
    END CASE;
END;
$$;
~~~

Call:

~~~sql
SELECT
    describe_order(101) AS new_order,
    describe_order(104) AS paid_order,
    describe_order(999) AS missing_order;
~~~

Results:

| new_order | paid_order | missing_order |
| --- | --- | --- |
| Awaiting triage | Paid | NOT_FOUND |

**Syntax distinction:** `SELECT ... INTO variable` **inside PL/pgSQL** assigns query results to variables. It is completely different from `SELECT ... INTO new_table` table-creation syntax in other SQL contexts/dialects; never confuse the two.

### 15.2. FOUND Is a Special Boolean Variable

In PL/pgSQL, `FOUND` reflects the status of the most recently executed qualifying statement per language rules, such as `SELECT INTO`, `PERFORM`, or `UPDATE`.

~~~sql
DO $$
DECLARE
    v_amount NUMERIC;
BEGIN
    SELECT o.total_amount
    INTO v_amount
    FROM sales_orders AS o
    WHERE o.order_id = 999;

    IF FOUND THEN
        RAISE NOTICE 'Found amount %', v_amount;
    ELSE
        RAISE NOTICE 'Order not found';
    END IF;
END;
$$;
~~~

Because `order_id = 999` does not exist, the ELSE branch runs.

**Read `FOUND` immediately after the operation you want to check.** Subsequent PL/pgSQL SQL statements overwrite it; never run intermediate queries and assume `FOUND` still refers to the first SELECT.

### 15.3. SELECT INTO STRICT When Expecting Exactly One Row

~~~sql
DO $$
DECLARE
    v_status TEXT;
BEGIN
    SELECT o.order_status
    INTO STRICT v_status
    FROM sales_orders AS o
    WHERE o.order_id = 101;

    RAISE NOTICE 'Status=%', v_status;
END;
$$;
~~~

`INTO STRICT` requires the query to return **exactly one row**:

- 0 rows → raises `NO_DATA_FOUND`.
- More than 1 row → raises `TOO_MANY_ROWS`.
- Exactly 1 row → assigns the variable.

With a `PRIMARY KEY` lookup on a valid schema, multiple rows cannot occur; however, this check is vital when querying without uniqueness guarantees.

Without `STRICT`, `SELECT INTO` takes the first row on multi-row results per PL/pgSQL rules; **never rely on an arbitrary “first row”** without an `ORDER BY` and explicit criteria.

### 15.4. GET DIAGNOSTICS ROW_COUNT After UPDATE

~~~sql
DO $$
DECLARE
    v_affected BIGINT;
BEGIN
    UPDATE sales_orders
    SET order_status = 'PROCESSING'
    WHERE order_id = 101
      AND order_status = 'NEW';

    GET DIAGNOSTICS v_affected = ROW_COUNT;

    IF v_affected = 1 THEN
        RAISE NOTICE 'Updated 1 order';
    ELSIF v_affected = 0 THEN
        RAISE NOTICE 'Order is no longer NEW or does not exist';
    ELSE
        RAISE EXCEPTION 'Unexpected row count: %', v_affected;
    END IF;
END;
$$;
~~~

This verifies **how many rows were actually updated**. Since `order_id` is a primary key, at most 1 row should match.

`GET DIAGNOSTICS ... = ROW_COUNT` is PL/pgSQL syntax, not a table SELECT. Place it **immediately after the DML statement being measured**, before any other SQL statement alters diagnostic state.

### 15.5. Avoid Race-Prone CHECK-THEN-ACT Patterns

An unsafe pattern under concurrent sessions:

~~~sql
-- Race-prone idea:
SELECT order_status INTO v_status
FROM sales_orders
WHERE order_id = p_order_id;

IF v_status = 'NEW' THEN
    UPDATE sales_orders
    SET order_status = 'PAID'
    WHERE order_id = p_order_id;
END IF;
~~~

Another session could change the status between SELECT and UPDATE. The UPDATE then **no longer verifies the source status** and risks an unintended overwrite.

A safer approach folds the condition into the DML statement:

~~~sql
UPDATE sales_orders
SET
    order_status = 'PAID',
    processed_at = CURRENT_TIMESTAMP
WHERE order_id = p_order_id
  AND order_status = 'NEW';
~~~

Then inspect `ROW_COUNT` or `FOUND`. This performs a **conditional update at write time**, rather than relying solely on a previously read status.

## 16. PROCEDURE with IF and UPDATE Result Checking

Create a procedure that transitions an order from `NEW` to `PAID` only if its status is still `NEW`. This is a technical state-transition example, not a substitute for a real payment integration.

~~~sql
CREATE OR REPLACE PROCEDURE mark_order_paid(
    p_order_id INTEGER
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_affected BIGINT;
BEGIN
    IF p_order_id IS NULL THEN
        RAISE EXCEPTION 'order_id cannot be NULL';
    END IF;

    UPDATE sales_orders
    SET
        order_status = 'PAID',
        processed_at = CURRENT_TIMESTAMP
    WHERE order_id = p_order_id
      AND order_status = 'NEW';

    GET DIAGNOSTICS v_affected = ROW_COUNT;

    IF v_affected = 0 THEN
        RAISE EXCEPTION
            'Cannot transition order %: not found or no longer NEW',
            p_order_id;
    END IF;

    RAISE NOTICE 'Transitioned order % to PAID', p_order_id;
END;
$$;
~~~

Safe test:

~~~sql
BEGIN;

CALL mark_order_paid(101);

SELECT order_id, order_status, processed_at
FROM sales_orders
WHERE order_id = 101;

ROLLBACK;
~~~

On the initial dataset, the procedure updates order 101 from NEW to PAID. Thanks to `WHERE order_status = 'NEW'`, a second call when the order is already PAID **updates zero rows** and raises an exception per policy.

When an exception occurs inside an open transaction, roll back the failed transaction before continuing. Applications may choose to return a status code instead of raising an exception; what matters is **never reporting success when zero rows transitioned**.

### 16.1. Why Not Use IF Instead of the UPDATE Condition?

The outer `IF` validates parameters, directs control flow, and interprets the outcome. Yet the “order is still NEW” check belongs inside the **UPDATE's WHERE clause** to preserve correctness under concurrent writes.

A well-structured procedure typically combines:

- `IF`: validate inputs and control flow;
- Guarded SQL DML: apply the state change atomically;
- `GET DIAGNOSTICS`: inspect the result;
- `IF`: decide whether to report success or raise an error.

Never split a race-sensitive transition into separate `SELECT` and `UPDATE` statements merely because `IF` is available.

### 16.2. PROCEDURE vs. FUNCTION in Purpose and Invocation

Testing the function:

~~~sql
SELECT classify_amount(120.00);
~~~

Calling the procedure:

~~~sql
CALL mark_order_paid(101);
~~~

In PostgreSQL, a procedure does not declare a return value via `RETURNS TEXT` like a scalar function. It can have `IN`/`OUT`/`INOUT` parameters depending on capabilities and version, but its usage differs from calling a function inside SELECT. Never copy PostgreSQL `CALL` verbatim to MySQL, SQL Server, or Oracle without checking dialect rules.

## 17. RETURN NEXT and RETURN QUERY in Set-Returning Functions

### 17.1. RETURN QUERY: Appending Multiple Rows from a SELECT

A function can return orders needing review:

~~~sql
CREATE OR REPLACE FUNCTION list_review_orders(
    p_min_amount NUMERIC
)
RETURNS TABLE (
    out_order_id INTEGER,
    out_amount NUMERIC
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_min_amount IS NULL OR p_min_amount < 0 THEN
        RAISE EXCEPTION 'Invalid amount threshold';
    END IF;

    RETURN QUERY
        SELECT
            o.order_id,
            o.total_amount
        FROM sales_orders AS o
        WHERE o.total_amount >= p_min_amount
          AND o.order_status IN ('NEW', 'REVIEW')
        ORDER BY o.order_id;

    RETURN;
END;
$$;
~~~

Call:

~~~sql
SELECT *
FROM list_review_orders(500);
~~~

On the sample table, the output includes orders 102 and 106 with amounts 800 and 600.

`RETURN QUERY` appends rows from the SELECT into the set-returning function's output. **It does not necessarily end the function immediately**; more statements can follow before `RETURN;`.

### 17.2. RETURN NEXT: Appending Rows One at a Time

PL/pgSQL example:

~~~sql
CREATE OR REPLACE FUNCTION first_n_numbers(
    p_n INTEGER
)
RETURNS SETOF INTEGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_n IS NULL OR p_n < 0 OR p_n > 1000 THEN
        RAISE EXCEPTION 'p_n must be in [0,1000]';
    END IF;

    FOR i IN 1..p_n LOOP
        RETURN NEXT i;
    END LOOP;

    RETURN;
END;
$$;
~~~

Call:

~~~sql
SELECT *
FROM first_n_numbers(4);
~~~

Results: 1, 2, 3, 4.

Differences:

- `RETURN NEXT i` **appends one row** to the output; the loop keeps running.
- `RETURN QUERY SELECT ...` appends **a set of rows** from a SELECT.
- `RETURN;` finishes the function.
- `RETURN value;` in a scalar function finishes and returns **one value**.

### 17.3. Prefer Set-Based SQL When You Only Need a Number Sequence

In PostgreSQL, if you just need the numbers `1..N`, write:

~~~sql
SELECT n
FROM generate_series(1, 4) AS g(n);
~~~

No FOR-loop function is needed. The `RETURN NEXT` example teaches control flow, **not that it is the most efficient way** to generate number sequences or set-returning queries.

For functions returning very large row sets, PL/pgSQL materializes/buffers output rows internally, incurring memory/disk overhead. Never assume `RETURN NEXT` streams infinitely with zero memory cost.

## 18. Exception Handling in PL/pgSQL Blocks

### 18.1. RAISE NOTICE vs. RAISE EXCEPTION

~~~sql
RAISE NOTICE 'Order % requires review', p_order_id;
~~~

`NOTICE` sends diagnostic messages to the client/log per configuration and normally **does not abort the transaction**.

~~~sql
RAISE EXCEPTION 'Order % is invalid', p_order_id;
~~~

`EXCEPTION` raises an error. Unless caught by an appropriate handler block, the statement/transaction fails per PostgreSQL rules.

Do not abuse `NOTICE` as an official audit system: notices may not be persisted, may be filtered out by log settings, and lack structured business correlation.

### 18.2. EXCEPTION WHEN Handles an Anticipated Error Type

Illustrative error-handling block:

~~~sql
DO $$
DECLARE
    v_status TEXT;
BEGIN
    BEGIN
        SELECT o.order_status
        INTO STRICT v_status
        FROM sales_orders AS o
        WHERE o.order_id = 999;

        RAISE NOTICE 'Status %', v_status;

    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE NOTICE 'Order 999 does not exist';
    END;
END;
$$;
~~~

`SELECT INTO STRICT` throws `NO_DATA_FOUND` when no row exists. The `EXCEPTION WHEN NO_DATA_FOUND` handler catches that specific error class.

In PL/pgSQL, an `EXCEPTION` block uses an internal subtransaction; when an error occurs, persistent data changes made **inside the failing block** are rolled back, while local variables follow their own retention rules. Never think catching an exception simply “ignores the error while keeping prior DML changes inside that block”.

### 18.3. Never Use WHEN OTHERS THEN NULL to Swallow All Errors

An anti-pattern:

~~~sql
-- NOT RECOMMENDED:
EXCEPTION
    WHEN OTHERS THEN
        NULL;
~~~

This silently hides:

- `NOT NULL`, `CHECK`, and `FOREIGN KEY` violations;
- Dynamic SQL syntax errors;
- Permission denied errors;
- Bad input data errors;
- Concurrency errors requiring retry;
- Unforeseen programming bugs.

If per-row error handling is genuinely needed, specify the exact allowed error types, record the context and execution state, and enforce a clear rollback/savepoint policy. Never turn every exception into “handled successfully”.

### 18.4. Error Handling and Loops Must Be Bounded

A dangerous pattern:

~~~text
LOOP
    TRY processing
    CATCH any error
        CONTINUE
END LOOP
~~~

If the error stems from missing data or bad SQL, the loop runs forever. When retries are needed:

- Retry only recoverable error classes;
- Enforce an explicit `max_attempts`;
- Use proper backoff and transaction boundaries;
- Use idempotency keys to prevent re-applying already-committed effects;
- Report or record failure once attempts are exhausted.

Worker/service retry orchestration at the application layer is usually far better than holding an SQL transaction open in an indefinite loop.

## 19. Multi-Row Processing Loops and Concurrent Contention

### 19.1. A FOR Loop May Be Logically Right Yet Poor for Performance

Suppose one million `NEW` orders must be grouped by amount. Writing:

~~~sql
FOR r IN
    SELECT order_id, total_amount
    FROM sales_orders
    WHERE order_status = 'NEW'
LOOP
    -- UPDATE one row by r.order_id.
END LOOP;
~~~

generates huge numbers of individual DML operations, raising statement overhead, lock contention, WAL logging, and error-handling complexity. Batch commits and retries also become harder.

When all rows follow the same rule, prefer **a single set-based UPDATE**:

~~~sql
BEGIN;

UPDATE sales_orders
SET
    order_status = CASE
        WHEN total_amount >= 500 THEN 'REVIEW'
        ELSE 'PROCESSING'
    END,
    attempts = attempts + 1
WHERE order_status = 'NEW'
RETURNING order_id, order_status, attempts;

ROLLBACK;
~~~

The statement is shorter, states intent clearly, and avoids manual loop management. PostgreSQL picks the set-based execution plan.

### 19.2. Batching Work Across Multiple Concurrent Workers

PostgreSQL offers `FOR UPDATE SKIP LOCKED` to coordinate claiming eligible rows in queue-like workloads. Test claiming at most two NEW orders:

~~~sql
BEGIN;

WITH picked AS (
    SELECT o.order_id
    FROM sales_orders AS o
    WHERE o.order_status = 'NEW'
    ORDER BY o.order_id
    FOR UPDATE SKIP LOCKED
    LIMIT 2
)
UPDATE sales_orders AS o
SET
    order_status = CASE
        WHEN o.total_amount >= 500 THEN 'REVIEW'
        ELSE 'PROCESSING'
    END,
    attempts = o.attempts + 1
FROM picked AS p
WHERE o.order_id = p.order_id
RETURNING o.order_id, o.order_status, o.attempts;

ROLLBACK;
~~~

Without contention on the baseline data, orders 101 and 102 are claimed, transitioning to PROCESSING and REVIEW respectively.

The idea behind `SKIP LOCKED`: a worker skips rows currently locked by another worker and claims other available rows instead. It is a useful tool for queue-style access, **not** a mechanism for full snapshot consistency or strict fairness/ordering guarantees. Keep transactions short, recover stalled jobs, and ensure idempotency.

**Do not blindly reuse PostgreSQL's `FOR UPDATE SKIP LOCKED` syntax verbatim in MySQL, SQL Server, Oracle, or SQLite.** Other engines support similar ideas with different syntax and semantics.

### 19.3. When Loops Are Truly Necessary

PL/pgSQL loops earn their keep when:

- Step N+1 depends sequentially on step N's outcome in a procedural algorithm;
- A separate function/procedure must be invoked per item;
- Stopping criteria depend on per-step feedback;
- Cursor/stream logic is dictated by DBMS rules;
- The algorithm has no clean, simple, accurate set-based formulation.

Even then, ask whether the logic belongs in the database or in the application tier. For network calls, external APIs, or I/O waits, a database procedure is usually **the wrong place to hold a transaction open**.

## 20. Recursive Loops and Recursive CTEs: Replacing Loops When Appropriate

A common question: can pure SQL generate `1..5` without `FOR`?

In PostgreSQL and other systems supporting `WITH RECURSIVE`:

~~~sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM numbers
    WHERE n < 5
)
SELECT n
FROM numbers
ORDER BY n;
~~~

Result:

~~~text
1
2
3
4
5
~~~

The `WHERE n < 5` condition in the recursive term is the **termination condition stopping row generation**. If written incorrectly or omitted, the query can generate excessive rows or fail to terminate as intended, subject to DBMS limits/guards.

### 20.1. Recursive CTEs vs. Procedural Loops

- `WITH RECURSIVE` builds a **result relation** from an anchor query and a recursive term.
- `FOR/WHILE/LOOP` executes **imperative statements** inside a procedural block with mutable state variables and exit control.
- Recursive CTEs fit trees/hierarchies, graph paths, sequences, and recursive query computations.
- Procedural loops fit stateful step-by-step mutations with side effects or procedural constructs.

Never force a PL/pgSQL loop to walk a million-node tree if a set-based recursive query expresses the problem cleanly and optimizes well.

### 20.2. Termination Must Also Be Proven in Recursive Queries

In the example above:

- The anchor produces `n = 1`.
- The recursive step produces `n + 1` only when `n < 5`.
- `n` increases by exactly 1 and never exceeds 5.
- Thus the result is finite (5 rows).

On cyclic graphs, add cycle prevention, depth limits, and/or the DBMS's cycle-detection clauses; bare `UNION ALL` without cycle checks can expand indefinitely.

## 21. Comparing Syntax Across DBMSs

Procedural constructs **are not uniformly supported standard SQL across every DBMS**. When porting code between PostgreSQL, MySQL, SQL Server, Oracle, and SQLite, identify the target execution language.

### 21.1. PostgreSQL PL/pgSQL

~~~sql
DO $$
DECLARE
    v_i INTEGER := 0;
BEGIN
    IF v_i = 0 THEN
        RAISE NOTICE 'Start';
    ELSIF v_i > 0 THEN
        RAISE NOTICE 'Positive';
    ELSE
        RAISE NOTICE 'Negative';
    END IF;

    WHILE v_i < 3 LOOP
        v_i := v_i + 1;
        CONTINUE WHEN v_i = 2;
        RAISE NOTICE '%', v_i;
    END LOOP;
END;
$$;
~~~

Key keywords:

- `IF ... ELSIF ... END IF;`
- `CASE ... END CASE;` (statement)
- `LOOP ... END LOOP;`, `WHILE ... LOOP ... END LOOP;`
- `FOR i IN 1..5 LOOP ... END LOOP;`
- `FOR r IN SELECT ... LOOP ... END LOOP;`
- `FOREACH ... IN ARRAY ... LOOP ... END LOOP;`
- `EXIT [label] [WHEN ...];`, `CONTINUE [label] [WHEN ...];`
- `RETURN`, `RAISE EXCEPTION`, `GET DIAGNOSTICS`.

### 21.2. MySQL Stored Procedures

MySQL uses **`ELSEIF`** (not PL/pgSQL's `ELSIF`) and `WHILE ... DO ... END WHILE`:

~~~sql
-- MySQL: DELIMITER is a command in certain SQL clients.
DELIMITER //

CREATE PROCEDURE demo_count()
BEGIN
    DECLARE v_i INT DEFAULT 0;

    WHILE v_i < 3 DO
        SET v_i = v_i + 1;
    END WHILE;

    IF v_i = 3 THEN
        SELECT 'DONE' AS result, v_i AS count_value;
    ELSEIF v_i > 3 THEN
        SELECT 'OVER' AS result, v_i AS count_value;
    ELSE
        SELECT 'EARLY' AS result, v_i AS count_value;
    END IF;
END //

DELIMITER ;

CALL demo_count();
~~~

Expected result: `DONE`, `3`.

MySQL specifics:

- `DELIMITER //` is an **SQL client delimiter directive**, not standard SQL sent verbatim to the database server across all drivers.
- `DECLARE` must appear at the **top of the BEGIN...END block** per MySQL stored-routine syntax.
- `SET v_i = ...` assigns variables.
- Supports `LOOP`, `WHILE`, and `REPEAT ... UNTIL ... END REPEAT`.
- Uses labels with `LEAVE` to exit a loop/block and `ITERATE` to jump to the next iteration of a labeled loop.
- `CASE` expressions and `CASE` statements are distinct; ELSE handling and closing syntax follow MySQL rules.

Example `REPEAT` checking its condition at the bottom:

~~~sql
-- Inside a MySQL stored routine:
REPEAT
    SET v_i = v_i + 1;
UNTIL v_i >= 3
END REPEAT;
~~~

`REPEAT` executes its body at least once whenever reached, unlike `WHILE` which checks upfront. Do not run this outside a block/routine where `v_i` is declared.

Label example:

~~~sql
-- Inside a MySQL stored routine:
my_loop: LOOP
    SET v_i = v_i + 1;

    IF v_i >= 3 THEN
        LEAVE my_loop;
    END IF;
END LOOP my_loop;
~~~

Do not mechanically substitute PostgreSQL's `EXIT` for `LEAVE` in MySQL.

### 21.3. SQL Server T-SQL

SQL Server uses `IF ... ELSE`, `BEGIN...END`, `WHILE`, `BREAK`, and `CONTINUE`:

~~~sql
-- SQL Server / T-SQL:
DECLARE @i INT = 0;

WHILE @i < 5
BEGIN
    SET @i = @i + 1;

    IF @i = 3
        CONTINUE;

    IF @i = 5
        BREAK;

    PRINT CONCAT('i=', @i);
END;
~~~

Printed output: 1, 2, 4.

Specifics:

- T-SQL variables start with `@`.
- `BEGIN...END` groups statements inside IF/WHILE.
- `BREAK` exits the `WHILE` loop; `CONTINUE` advances to the next iteration.
- T-SQL has `CASE` as an **expression** in SELECT/UPDATE, but **does not use `CASE` as a direct multi-statement control-flow statement** like PL/pgSQL's CASE statement.
- No exact equivalent to `FOR i IN 1..5 LOOP`; use `WHILE`, set-based SQL, or cursors when truly needed.
- Provides `TRY...CATCH` and `THROW`/`RAISERROR` with their own rules.

Example guarded T-SQL procedure:

~~~sql
CREATE OR ALTER PROCEDURE dbo.MarkOrderPaid
    @order_id INT
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.sales_orders
    SET order_status = 'PAID'
    WHERE order_id = @order_id
      AND order_status = 'NEW';

    DECLARE @affected INT = @@ROWCOUNT;

    IF @affected = 0
    BEGIN
        THROW 50001, 'Order not found or not NEW', 1;
    END
END;
~~~

This is a **SQL Server pattern**, assuming a corresponding `dbo.sales_orders` table exists. Capture `@@ROWCOUNT` immediately after the target statement; never run an intervening statement that overwrites it beforehand.

### 21.4. Oracle PL/SQL

Oracle PL/SQL shares similar syntax with PL/pgSQL for `IF ... ELSIF`, `CASE`, `LOOP`, `WHILE`, and `FOR`, though the language and standard packages differ.

~~~sql
-- Oracle PL/SQL:
DECLARE
    v_i PLS_INTEGER := 0;
BEGIN
    LOOP
        v_i := v_i + 1;
        EXIT WHEN v_i >= 3;
    END LOOP;

    IF v_i = 3 THEN
        DBMS_OUTPUT.PUT_LINE('DONE');
    ELSE
        DBMS_OUTPUT.PUT_LINE('NOT_DONE');
    END IF;
END;
/
~~~

Notes:

- The trailing `/` is a client directive (e.g., in SQL*Plus) to execute the PL/SQL block, not part of every SQL API.
- `DBMS_OUTPUT.PUT_LINE` requires client-side output configuration to display, unlike PostgreSQL `RAISE NOTICE`.
- Supports cursor FOR loops and additional control structures.
- Uses `RAISE_APPLICATION_ERROR` / Oracle exception handling rather than PL/pgSQL's `RAISE EXCEPTION`.
- `BOOLEAN` handling, variable scoping, transaction control, and compilation differ.

### 21.5. SQLite

SQLite supports **SQL `CASE` expressions**, `WITH RECURSIVE`, and triggers with `WHEN` conditions, yet **does not provide a general PL/pgSQL-style stored procedure language** with `IF ... END IF` or `WHILE ... LOOP` in SQL like PostgreSQL.

Valid SQLite example:

~~~sql
SELECT
    order_id,
    CASE
        WHEN total_amount >= 500 THEN 'HIGH'
        ELSE 'NORMAL'
    END AS band
FROM sales_orders;
~~~

If a multi-step loop is needed with SQLite, implement it in the **host application language** (Java, Python, etc.) or reformulate it with `WITH RECURSIVE` / set-based SQL where appropriate. Never write `DO $$ BEGIN ... END $$` expecting SQLite to execute it.

### 21.6. Comparison Table

| Concept | PostgreSQL PL/pgSQL | MySQL Stored Routines | SQL Server T-SQL | Oracle PL/SQL | SQLite |
| --- | --- | --- | --- | --- | --- |
| Conditional branching | `IF...ELSIF...END IF` | `IF...ELSEIF...END IF` | `IF...ELSE` + `BEGIN...END` | `IF...ELSIF...END IF` | Handled in app or limited triggers |
| Value-selecting expression | SQL `CASE...END` | SQL `CASE...END` | SQL `CASE...END` | SQL `CASE...END` | SQL `CASE...END` |
| Procedural CASE statement | `CASE...END CASE` | `CASE...END CASE` | No direct PL/pgSQL equivalent | `CASE...END CASE` | No general stored CASE statement |
| Unconditional loop | `LOOP` | `LOOP` | Typically `WHILE` | `LOOP` | App / recursive CTE |
| Condition-first loop | `WHILE...LOOP` | `WHILE...DO` | `WHILE...BEGIN` | `WHILE...LOOP` | App / recursive CTE |
| Numeric range loop | `FOR i IN 1..n` | Typically `WHILE` | Typically `WHILE` | `FOR i IN 1..n` | App / recursive CTE |
| Exit loop | `EXIT [WHEN]` | `LEAVE` | `BREAK` | `EXIT [WHEN]` | App syntax |
| Skip iteration | `CONTINUE [WHEN]` | `ITERATE` | `CONTINUE` | `CONTINUE [WHEN]` | App syntax |
| Return from function | `RETURN` | `RETURN` in function | `RETURN` has specific rules; scalar UDF differs | `RETURN` | Per app/extension |
| Exception handling | `EXCEPTION WHEN` | Handlers | `TRY...CATCH` | `EXCEPTION WHEN` | Per driver/app error codes |

This table is a guide only. Always check the exact **version, routine kind, and execution context**. Similar syntax does not guarantee identical transaction or error-handling semantics.

## 22. Choosing IF, CASE, or Set-Based SQL?

### 22.1. IF Suits Controlling Multiple Statements

Example:

~~~sql
IF p_order_id IS NULL THEN
    RAISE EXCEPTION 'Missing order_id';
END IF;

UPDATE sales_orders
SET order_status = 'PROCESSING'
WHERE order_id = p_order_id
  AND order_status = 'NEW';
~~~

`IF` validates the parameter before allowing the DML step to proceed.

### 22.2. CASE Expressions Suit Choosing Values Across Many Rows

~~~sql
UPDATE sales_orders
SET order_status = CASE
    WHEN total_amount >= 500 THEN 'REVIEW'
    ELSE 'PROCESSING'
END
WHERE order_status = 'NEW';
~~~

No per-order loop is needed to assign different statuses.

### 22.3. CASE Statements Suit Dispatching Distinct Statement Groups by State

~~~sql
CASE v_status
    WHEN 'NEW' THEN
        v_action := 'TRIAGE';
    WHEN 'PROCESSING' THEN
        v_action := 'CONTINUE';
    WHEN 'PAID' THEN
        v_action := 'NO_ACTION';
    ELSE
        RAISE EXCEPTION 'Unsupported status: %', v_status;
END CASE;
~~~

`v_status` and `v_action` represent variables declared in a PL/pgSQL block. This structure fits when each branch requires distinct procedural actions.

### 22.4. LOOP Suits Step-Dependent Logic

For instance, finding the first valid item in an array or running a bounded iterative algorithm. When the goal is **updating thousands of rows with a uniform rule**, prefer set-based SQL.

### 22.5. Do Not Pick Procedural Code Because It Feels “More Powerful Than SQL”

A procedure executing thousands of tiny statements can hinder optimization, increase overhead, prolong transactions, and scatter business rules inside the database.

Before adding a loop, ask yourself:

> Can a single `SELECT`, `UPDATE ... CASE`, `INSERT ... SELECT`, `MERGE`, or `WITH RECURSIVE` statement solve this accurately instead of a loop?

If yes, the declarative set-based option is almost always clearer and faster. If not, a procedural loop with an explicit termination condition is justified.

## 23. Common Bugs and Misconceptions

| Bug / Misconception | Consequence | Correct Approach |
| --- | --- | --- |
| Using `IF` directly inside PostgreSQL SELECT | Syntax error since IF is a PL/pgSQL statement | Use SQL `CASE`/`COALESCE` |
| Writing `CASE...END CASE` as an SQL expression | Syntax error | SQL expressions end with `END` |
| Writing `CASE...END` as a PL/pgSQL statement | Statement syntax error | End with `END CASE;` |
| Omitting ELSE in a PL/pgSQL CASE statement | May raise `CASE_NOT_FOUND` | Add an intentional ELSE branch |
| Thinking SQL CASE without ELSE throws CASE_NOT_FOUND | Misunderstanding | SQL CASE expressions return NULL when unmatched |
| Writing `ELSEIF` in PostgreSQL PL/pgSQL | Syntax error | Use `ELSIF` |
| Writing `= NULL` in IF/CASE | Condition never evaluates to TRUE | Use `IS NULL` |
| Putting broad IF before narrow IF | Narrow branch becomes unreachable | Order conditions by specificity/priority |
| Forgetting to increment loop variable in WHILE | Infinite loop | Guarantee progress and stopping condition |
| Placing EXIT WHEN before the intended action | Off-by-one bug | Verify condition check ordering |
| Confusing `EXIT` and `RETURN` | Execution continues after the loop | Use `RETURN` to exit the function |
| Confusing `CONTINUE` and `EXIT` | Skips wrong scope | `CONTINUE` advances iteration; `EXIT` leaves loop |
| Using wrong label in nested loops | Exits or skips the wrong loop | Name labels clearly, reduce nesting |
| Thinking integer FOR re-evaluates bounds each iteration | Unexpected iteration count | FOR bounds are evaluated once on entry |
| Thinking FOR r IN SELECT re-runs SELECT per iteration | Misses expected data changes | Understand snapshot/query execution |
| Using LOOP to poll external state indefinitely | CPU waste, long-held transactions | Polling/scheduler with timeout and backoff |
| Ignoring `FOUND` or ROW_COUNT | Reports updated even on 0 rows | Check DML results |
| Reading `FOUND` several SQL statements later | Misinterprets earlier query result | Check immediately after the relevant statement |
| Unprotected SELECT → IF → UPDATE | Race condition | Put preconditions in UPDATE WHERE |
| `WHEN OTHERS THEN NULL` | Swallows critical errors | Catch specific exceptions only |
| Looping FOR UPDATE over millions of rows | Slow and lock-heavy | Prefer set-based UPDATE |
| Calling a procedure thinking it auto-commits | Wrong transaction boundaries | Manage transactions at the caller |
| Assuming MySQL/SQL Server/Oracle share identical syntax | Fails to run or behaves differently | Write per target dialect |
| Thinking `RETURN NEXT` ends a set-returning function | Missing rows or confusion | `RETURN NEXT` appends a row; `RETURN` ends it |
| Writing an unbounded retry loop | Can loop forever | Set max attempts and failure state |

## 24. Practice Exercises with Solutions

Exercises use the `sales_orders` table from Section 3. Run snippets containing `UPDATE` inside a transaction and roll back afterward, or reset the sample data. Non-modifying `DO` blocks can be run directly.

### Exercise 1 — Simple IF

Declare `v_amount = 600`. Print `REVIEW` if the amount is 500 or greater.

**Answer:**

~~~sql
DO $$
DECLARE
    v_amount NUMERIC := 600;
BEGIN
    IF v_amount >= 500 THEN
        RAISE NOTICE 'REVIEW';
    END IF;
END;
$$;
~~~

Since the condition is TRUE, the notice appears.

### Exercise 2 — IF/ELSIF Priority Order

An amount of 120 must be classified as HIGH if >= 500, MEDIUM if >= 100, LOW if > 0, and ZERO if 0. Write the branches in the correct order.

**Answer:**

~~~sql
DO $$
DECLARE
    v_amount NUMERIC := 120;
    v_band TEXT;
BEGIN
    IF v_amount >= 500 THEN
        v_band := 'HIGH';
    ELSIF v_amount >= 100 THEN
        v_band := 'MEDIUM';
    ELSIF v_amount > 0 THEN
        v_band := 'LOW';
    ELSE
        v_band := 'ZERO';
    END IF;

    RAISE NOTICE '%', v_band;
END;
$$;
~~~

Output: MEDIUM.

### Exercise 3 — IF and NULL

If `v_amount = NULL`, does `IF v_amount >= 500` enter the THEN branch?

**Answer:** No. The expression evaluates to UNKNOWN/NULL, not TRUE. To detect missing data, check `IF v_amount IS NULL THEN ...` first.

### Exercise 4 — Distinguishing CASE Expression and Statement

Two snippets:

~~~sql
-- A: SQL expression
SELECT CASE WHEN 1 = 2 THEN 'YES' END AS label;

-- B: PL/pgSQL statement inside a block
CASE v_status
    WHEN 'PAID' THEN
        RAISE NOTICE 'Paid';
END CASE;
~~~

Suppose `v_status = 'NEW'`. What happens?

**Answer:** A returns `NULL`. B raises `CASE_NOT_FOUND` because it has no ELSE and no branch matches in the PL/pgSQL CASE statement. Snippet B is valid only inside a PL/pgSQL block where `v_status` is declared.

### Exercise 5 — Simple CASE on Status

Create English labels: NEW → New, PAID → Paid, CANCELLED → Cancelled, others → Other.

**Answer:**

~~~sql
SELECT
    order_id,
    CASE order_status
        WHEN 'NEW' THEN 'New'
        WHEN 'PAID' THEN 'Paid'
        WHEN 'CANCELLED' THEN 'Cancelled'
        ELSE 'Other'
    END AS status_label
FROM sales_orders;
~~~

This is an SQL expression evaluated per row, not a PL/pgSQL CASE statement.

### Exercise 6 — LOOP with EXIT WHEN

Count from 1 to 4, printing the number on each iteration and exiting upon reaching 4.

**Answer:**

~~~sql
DO $$
DECLARE
    v_i INTEGER := 0;
BEGIN
    LOOP
        v_i := v_i + 1;
        RAISE NOTICE '%', v_i;
        EXIT WHEN v_i >= 4;
    END LOOP;
END;
$$;
~~~

Prints 1, 2, 3, 4.

### Exercise 7 — Off-by-One

Snippet:

~~~sql
LOOP
    v_i := v_i + 1;
    EXIT WHEN v_i >= 4;
    RAISE NOTICE '%', v_i;
END LOOP;
~~~

starting with `v_i = 0`: what does it print?

**Answer:** 1, 2, 3; on `v_i = 4` it exits **before** `RAISE NOTICE`.

### Exercise 8 — WHILE

Print numbers from 1 to 5 using WHILE.

**Answer:**

~~~sql
DO $$
DECLARE
    v_i INTEGER := 1;
BEGIN
    WHILE v_i <= 5 LOOP
        RAISE NOTICE '%', v_i;
        v_i := v_i + 1;
    END LOOP;
END;
$$;
~~~

Stops when `v_i` reaches 6 and the condition becomes FALSE.

### Exercise 9 — Infinite WHILE

Why is this snippet dangerous?

~~~sql
v_i := 1;
WHILE v_i <= 5 LOOP
    RAISE NOTICE '%', v_i;
END LOOP;
~~~

**Answer:** There is no increment or mutation of `v_i`, so the condition stays TRUE forever. Add `v_i := v_i + 1` or replace it with `FOR` when bounds are known.

### Exercise 10 — Integer FOR and REVERSE

Print 5, 4, 3, 2, 1.

**Answer:**

~~~sql
DO $$
BEGIN
    FOR i IN REVERSE 5..1 LOOP
        RAISE NOTICE '%', i;
    END LOOP;
END;
$$;
~~~

### Exercise 11 — FOR BY 2

Print 2, 4, 6, 8.

**Answer:**

~~~sql
DO $$
BEGIN
    FOR i IN 2..8 BY 2 LOOP
        RAISE NOTICE '%', i;
    END LOOP;
END;
$$;
~~~

### Exercise 12 — CONTINUE WHEN

Print odd numbers from 1 to 7 using FOR, skipping even numbers.

**Answer:**

~~~sql
DO $$
BEGIN
    FOR i IN 1..7 LOOP
        CONTINUE WHEN i % 2 = 0;
        RAISE NOTICE '%', i;
    END LOOP;
END;
$$;
~~~

Output: 1, 3, 5, 7.

### Exercise 13 — EXIT and RETURN

A function searches an array for the first positive number. Once found, should it use `EXIT` or `RETURN`?

**Answer:** Use `RETURN value` if you want to **return the result and exit the entire function**. `EXIT` only exits the loop, after which remaining statements run and another `RETURN` is still needed.

### Exercise 14 — FOR r IN SELECT

Iterate over `NEW` orders in ascending ID order and log each order ID and amount.

**Answer:**

~~~sql
DO $$
DECLARE
    r RECORD;
BEGIN
    FOR r IN
        SELECT order_id, total_amount
        FROM sales_orders
        WHERE order_status = 'NEW'
        ORDER BY order_id
    LOOP
        RAISE NOTICE
            'Order %, amount %',
            r.order_id, r.total_amount;
    END LOOP;
END;
$$;
~~~

On the sample data, this logs IDs 101, 102, 103, 106, 108.

### Exercise 15 — When FOR SELECT Returns No Rows

If the query `FOR` loop finds zero orders in `NEW` status, how many times does the loop body run?

**Answer:** **0 times**. That is not an error by itself. If business rules require at least one order, add an explicit check or return an appropriate status.

### Exercise 16 — FOUND After SELECT INTO

Write a block reading the status of `order_id = 999` and logging a notice if not found.

**Answer:**

~~~sql
DO $$
DECLARE
    v_status TEXT;
BEGIN
    SELECT o.order_status
    INTO v_status
    FROM sales_orders AS o
    WHERE o.order_id = 999;

    IF NOT FOUND THEN
        RAISE NOTICE 'NOT_FOUND';
    ELSE
        RAISE NOTICE '%', v_status;
    END IF;
END;
$$;
~~~

Output: NOT_FOUND.

### Exercise 17 — Conditional UPDATE and ROW_COUNT

Transition order 101 from NEW to PROCESSING, only if it is currently still NEW. Then check the affected row count.

**Answer:**

~~~sql
BEGIN;

DO $$
DECLARE
    v_affected BIGINT;
BEGIN
    UPDATE sales_orders
    SET order_status = 'PROCESSING'
    WHERE order_id = 101
      AND order_status = 'NEW';

    GET DIAGNOSTICS v_affected = ROW_COUNT;

    IF v_affected = 1 THEN
        RAISE NOTICE 'UPDATED';
    ELSE
        RAISE NOTICE 'NOT_UPDATED';
    END IF;
END;
$$;

ROLLBACK;
~~~

From the baseline state, one row transitions. Placing the status predicate **directly inside UPDATE** avoids a stale-read race condition.

### Exercise 18 — CASE Instead of a Loop

Classify **all NEW orders**: amounts >= 500 become REVIEW, others become PROCESSING.

**Answer:**

~~~sql
BEGIN;

UPDATE sales_orders
SET order_status = CASE
    WHEN total_amount >= 500 THEN 'REVIEW'
    ELSE 'PROCESSING'
END
WHERE order_status = 'NEW'
RETURNING order_id, total_amount, order_status;

ROLLBACK;
~~~

On the sample data: orders 102 and 106 become REVIEW; 101, 103, and 108 become PROCESSING. No FOR loop required.

### Exercise 19 — FOREACH

Iterate over `['NEW','PAID','REVIEW']` and skip `PAID`.

**Answer:**

~~~sql
DO $$
DECLARE
    v_status TEXT;
BEGIN
    FOREACH v_status IN ARRAY
        ARRAY['NEW', 'PAID', 'REVIEW']
    LOOP
        CONTINUE WHEN v_status = 'PAID';
        RAISE NOTICE '%', v_status;
    END LOOP;
END;
$$;
~~~

Emits only NEW and REVIEW.

### Exercise 20 — When Are FOR Bounds Evaluated?

`v_upper = 3`. Inside `FOR i IN 1..v_upper LOOP`, the body assigns `v_upper := 10`. Does it run up to 10?

**Answer:** No. In PL/pgSQL, numeric bounds are evaluated upon loop entry; it still iterates 1, 2, 3. If the limit changes dynamically per iteration, use `WHILE` or `LOOP` with an explicit condition.

### Exercise 21 — Nested Loops

You have two nested FOR loops and want to exit **both loops** when `i * j >= 4`. What should you write?

**Answer:** Add a label:

~~~sql
DO $$
BEGIN
    <<outer_loop>>
    FOR i IN 1..3 LOOP
        FOR j IN 1..3 LOOP
            EXIT outer_loop WHEN i * j >= 4;
        END LOOP;
    END LOOP outer_loop;
END;
$$;
~~~

An unlabeled `EXIT` exits only the inner loop.

### Exercise 22 — RETURN NEXT and RETURN QUERY

A `RETURNS SETOF INTEGER` function executes `RETURN NEXT i` inside a FOR loop. Does that statement immediately end the function?

**Answer:** No. It **appends one row** to the result set and lets the function continue. `RETURN QUERY SELECT...` appends rows from a SELECT; `RETURN;` ends the set-returning function.

### Exercise 23 — Exceptions Are Not an Error-Swallowing Loop

Someone wraps all order processing in `EXCEPTION WHEN OTHERS THEN NULL`. Why is that dangerous?

**Answer:** It hides constraint violations, data errors, broken SQL, connection losses, and transaction failures. Catch **only recoverable exception types**, record the root cause, roll back the proper scope, and cap retries. Never equate “no exception reached the client” with “succeeded”.

### Exercise 24 — Comparing PostgreSQL and MySQL

Fill in the corresponding keywords:

- PostgreSQL: `IF ... ____ ... END IF`.
- MySQL: `IF ... ____ ... END IF`.
- PostgreSQL: exit a loop with `____`.
- MySQL: exit a labeled loop with `____`.
- SQL Server: exit WHILE with `____`.

**Answer:** PostgreSQL `ELSIF`; MySQL `ELSEIF`; PostgreSQL `EXIT`; MySQL `LEAVE`; SQL Server `BREAK`.

### Exercise 25 — Proposing a Flow-Control Solution

Every night, a system must classify 100,000 new orders by amount using the exact same rule for every order. Should you use a PL/pgSQL FOR loop updating one order at a time, or a single SQL UPDATE with CASE?

**Answer:** Start with a **set-based UPDATE using CASE** and an explicit WHERE filter, then measure performance and transaction impact. Use a loop only when each order genuinely requires sequential per-row workflow control. If distributing work across concurrent workers, use proper queue/batch/locking patterns rather than infinite polling loops inside the database.

## 25. Pre-Deployment Checklist for Procedures and Functions

1. **Purpose:** Does this logic truly need a procedure, or is a set-based SQL statement enough?
2. **Language:** Are you targeting PL/pgSQL, MySQL routines, T-SQL, or PL/SQL? Are keywords dialect-accurate?
3. **Branches:** Which conditions take priority? Are narrower branches shadowed by broader ones?
4. **NULLs:** Did you distinguish FALSE from UNKNOWN/NULL and check `IS NULL`?
5. **CASE:** Do you need a **value** (`CASE expression`) or a **statement group** (`CASE statement`)?
6. **ELSE:** If no branch matches, what does the code return or raise?
7. **Loops:** Are initial state, stopping condition, and progress step explicit?
8. **Bounds:** What is the maximum retry count, and what happens when retries are exhausted?
9. **Off-by-one:** Is `EXIT WHEN` placed before or after the intended action?
10. **Labels:** Which loop do `EXIT`/`CONTINUE` target when nested?
11. **RETURN:** Does the function return a valid result or raise an error on every path?
12. **Source queries:** Does `FOR ... IN SELECT` make any invalid assumptions about ordering or snapshots?
13. **ROW_COUNT/FOUND:** Are they checked immediately after the target statement, distinguishing 0, 1, and unexpected counts?
14. **Concurrency:** Are business preconditions enforced inside the UPDATE's WHERE clause at write time?
15. **Transactions:** Does a loop hold transactions open too long? Are there external side effects?
16. **Exceptions:** Are errors categorized properly while avoiding `WHEN OTHERS THEN NULL`?
17. **Volume:** Are you firing thousands of tiny DML calls instead of one set-based statement?
18. **Portability:** Which constructs must be rewritten when targeting another DBMS?
19. **Privileges:** Does the routine execute with caller or owner privileges as declared?
20. **Observability:** Is logging/metrics sufficient without spamming NOTICEs or leaking sensitive data?

## 26. Summary

In stored functions and procedures, **flow control** makes execution order and conditions explicit:

- **`IF`** decides which branch executes when a condition is TRUE. `ELSIF` evaluates conditions in order; in PostgreSQL, NULL in a condition is not treated as TRUE.
- **SQL `CASE` expressions** pick a **value** and end with `END`; without ELSE they return NULL when unmatched. **PL/pgSQL `CASE` statements** run **statement groups**, end with `END CASE;`, and raise `CASE_NOT_FOUND` if unmatched.
- **`LOOP`** requires an explicit exit; **`WHILE`** checks its condition before each iteration; **`FOR`** iterates over integer ranges or query result sets; **`FOREACH`** iterates over arrays.
- **`EXIT`** leaves a loop, **`CONTINUE`** skips the rest of the current iteration, and **`RETURN`** exits a function or procedure as appropriate. Labels clarify target scope in nested loops.
- **`FOUND`** and **`GET DIAGNOSTICS ROW_COUNT`** guide decisions after queries and DML, provided they are inspected immediately.
- A safe loop requires **progress, a termination condition, and an upper bound**. Concurrent workflows require proper transactions and guarded DML predicates rather than bare SELECT-then-IF checks.

**Most important rule:** use procedural flow control only when step-by-step logic is genuinely required; whenever the same rule applies across many rows, prefer **set-based SQL** such as `UPDATE ... CASE` or CTEs. Sound flow control is not just knowing `IF` or `LOOP` syntax—it is knowing **when execution stops, what outcome is returned, and what data can change concurrently**.
