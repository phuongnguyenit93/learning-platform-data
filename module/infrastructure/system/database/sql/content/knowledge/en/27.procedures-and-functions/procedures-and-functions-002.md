# Command Blocks, Local Variables, and Assignment Across Dialects

In pure SQL, a statement typically describes the **set of data to read or modify**. However, when building **functions**, **procedures**, **triggers**, or one-off command blocks, we also need procedural programming constructs: **local variables**, **value assignment**, **branching**, **loops**, and **variable scope**.

For example, a procedure that confirms an order might need to:

1. Receive an **order ID** as a parameter.
2. Read the **pre-discount subtotal** from a table.
3. Compute the **discount amount** and the **net amount due**.
4. Verify that the order is still in a status eligible for confirmation.
5. Update the orders table, write an audit log entry, and return a result.

The pseudocode can be very simple:

~~~text
amount := fetch order subtotal
discount := amount * percent / 100
net_amount := amount - discount

IF order is valid THEN
    UPDATE orders
END IF
~~~

However, when moving to an actual DBMS, syntax differs significantly:

- **PostgreSQL PL/pgSQL:** DECLARE at the top of the block; assignment with **:=** (or = in PL/pgSQL assignment contexts); **SELECT ... INTO variable**; **DO $$ ... $$**.
- **MySQL stored programs:** **BEGIN ... END**, DECLARE before executable statements; **SET variable = expression**, **SELECT ... INTO variable**; **DELIMITER** is a client command.
- **SQL Server T-SQL:** **DECLARE @var**, **SET @var = ...**, **SELECT @var = ...**; BEGIN...END groups statements without creating the same kind of variable scope as PL/pgSQL.
- **Oracle PL/SQL:** **DECLARE ... BEGIN ... EXCEPTION ... END;**; assignment with **:=**, SELECT ... INTO normally must return **exactly one row**.
- **SQLite:** core SQL **does not have local variables and general procedural blocks like the four systems above**; instead it typically uses application-bound parameters, CTEs, or triggers.

This lesson belongs to the **Procedures and Functions** chapter of the **Database SQL** module. The detailed hands-on examples use **PostgreSQL 15+**, while dialect-specific examples are kept separate to avoid mistakenly assuming one syntax runs across every database.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **declarative SQL** from **procedural languages** embedded in a DBMS.
2. Explain **command blocks**, **local scope**, **parameters**, **variables**, **constants**, and **assignment**.
3. Write a **PL/pgSQL DO block** containing DECLARE, BEGIN...END, IF, SELECT INTO, and UPDATE.
4. Distinguish **:=**, **SELECT INTO**, **PERFORM**, **FOUND**, and **GET DIAGNOSTICS** in PL/pgSQL.
5. Recognize **record**, **%TYPE**, **%ROWTYPE**, nullable variables, and variables with DEFAULT.
6. Avoid confusing **SELECT INTO variable in PL/pgSQL** with **table-creating SELECT INTO** in SQL dialects that support it.
7. Write a MySQL stored procedure with **DECLARE**, **SET**, and **SELECT ... INTO**, distinguishing local variables from **@user_variable**.
8. Compare **SET @v = ...** and **SELECT @v = ...** in SQL Server, along with batch scope and the difference between BEGIN...END and BEGIN TRANSACTION.
9. Write an Oracle PL/SQL block and understand **NO_DATA_FOUND**, **TOO_MANY_ROWS**, and SQL%ROWCOUNT.
10. Use parameters and CTEs instead of procedural variables when working with **SQLite**.
11. Apply naming conventions, NULL handling, row-count checks, and transaction handling to avoid common bugs.

## 2. Three Distinct Layers: SQL, Procedural Language, and Calling Application

Picture three layers:

~~~text
Java / Python / Node.js Application
          |
          | sends SQL or CALL procedure
          v
    Database server
          |
    +-----+-------------------+
    |                         |
 Declarative SQL        Procedural language
 SELECT/INSERT          DECLARE/IF/LOOP
 UPDATE/DELETE          variables/params/assignment
    |                         |
    +-----------+-------------+
                |
            Data tables
~~~

**Declarative SQL** expresses *what result is needed*, for example:

~~~sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001;
~~~

A **procedural language** lets you organize *execution order and conditions*:

~~~text
read order status
IF status = NEW THEN
    compute amount
    UPDATE order
ELSE
    raise error
END IF
~~~

The **application** can perform the same logic with multiple SQL statements inside a transaction, or call a procedure for the database to execute. Choosing where to place the logic depends on architecture, transaction control requirements, permissions, performance, and maintainability.

### 2.1. Not Every Expression Needs a Variable

A simple set-based calculation rarely needs a procedural block:

~~~sql
SELECT
    order_id,
    subtotal_vnd,
    discount_pct,
    ROUND(subtotal_vnd * (1 - discount_pct / 100), 2) AS net_vnd
FROM orders;
~~~

If declarative SQL expresses the work clearly and efficiently, there is no need to create a procedure merely to hold intermediate variables. Variables are useful when you need **conditional checks, multi-step orchestration, error responses, or local state** within an execution scope.

## 3. Terminology to Distinguish

| Term | Meaning | Example |
| --- | --- | --- |
| **Block** | Group of declarations and statements executed within a scope | DECLARE ... BEGIN ... END |
| **Local variable** | Storage location for a value belonging to an execution scope | v_subtotal |
| **Parameter** | Value passed into or out of a function/procedure | p_order_id |
| **Constant** | Value disallowed from reassignment by the language | v_rate CONSTANT NUMERIC |
| **Assignment** | Storing an expression's result into a variable | v_total := v_price * v_qty |
| **Initialization** | Setting a value when the variable is created or the block starts | v_count INTEGER := 0 |
| **Scope** | Code region where a variable can be accessed | inside a block |
| **Shadowing** | Inner-scope variable sharing the same name as an outer variable | v_count in an inner block |
| **Session variable** | Variable tied to the connection rather than a single procedure call | MySQL's @x |
| **Bind parameter** | Placeholder receiving a value from a program or client | ? or :name |

An important mistake is treating a **procedure local variable** as identical to a **table column** or **connection session variable**. They have different lifecycles, syntaxes, and access scopes.

### 3.1. Typical Lifecycle of a Variable

~~~text
Call procedure / enter block
            |
            v
     Declare variable
            |
            v
     Initialize value
            |
            v
   Assign/read inside block
            |
            v
        Exit scope
            |
            v
  Local variable ceases to exist
~~~

Never rely on local variables to preserve state across two connections or two separate procedure calls. To persist state durably, use tables or a purpose-built storage mechanism.

## 4. Quick Syntax Comparison Table

| Task | PostgreSQL PL/pgSQL | MySQL stored program | SQL Server T-SQL | Oracle PL/SQL |
| --- | --- | --- | --- | --- |
| Basic block | DECLARE ... BEGIN ... END | BEGIN ... END | BEGIN ... END | DECLARE ... BEGIN ... END |
| Declare numeric | v_sum NUMERIC; | DECLARE v_sum DECIMAL(12,2); | DECLARE @sum DECIMAL(12,2); | v_sum NUMBER; |
| Assign from expression | v_sum := 100; | SET v_sum = 100; | SET @sum = 100; | v_sum := 100; |
| Assign from 1-row query | SELECT col INTO v_sum ... | SELECT col INTO v_sum ... | SELECT @sum = col ... | SELECT col INTO v_sum ... |
| Parameter | p_id INTEGER | IN p_id INT | @id INT | p_id IN NUMBER |
| Emit debug message | RAISE NOTICE | SELECT or log/diagnostics mechanism | PRINT/SELECT | DBMS_OUTPUT.PUT_LINE |
| Variable outside procedure | No PL/pgSQL DECLARE syntax in plain SQL | @session_var | @local within batch | Client bind variable :name, not local |

**Do not copy syntax directly from one column to another system.** In particular, the phrase **SELECT INTO** carries multiple meanings depending on context, as analyzed below.

## 5. Self-Contained PostgreSQL Dataset Setup

The running example is approving an invoice currently in status NEW. We need to read subtotal and discount, compute the net amount, transition status to APPROVED, and write an audit log entry.

Create two temporary tables:

~~~sql
CREATE TEMP TABLE lab_blocks_invoices (
    invoice_id      INTEGER PRIMARY KEY,
    customer_code   TEXT NOT NULL,
    subtotal_vnd    NUMERIC(12,2) NOT NULL CHECK (subtotal_vnd >= 0),
    discount_pct    NUMERIC(5,2) NOT NULL
        CHECK (discount_pct BETWEEN 0 AND 100),
    net_amount_vnd  NUMERIC(12,2),
    status          TEXT NOT NULL
        CHECK (status IN ('NEW', 'APPROVED', 'CANCELLED'))
);

CREATE TEMP TABLE lab_blocks_audit (
    audit_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id     INTEGER NOT NULL REFERENCES lab_blocks_invoices(invoice_id),
    action_name    TEXT NOT NULL,
    amount_vnd     NUMERIC(12,2),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

INSERT INTO lab_blocks_invoices
    (invoice_id, customer_code, subtotal_vnd, discount_pct,
     net_amount_vnd, status)
VALUES
    (1001, 'C-001', 120000, 10, NULL, 'NEW'),
    (1002, 'C-002',  50000,  0, NULL, 'NEW'),
    (1003, 'C-003', 200000, 15, 170000, 'APPROVED'),
    (1004, 'C-004',  80000,  5, NULL, 'CANCELLED');
~~~

Expected computed values:

| invoice_id | subtotal_vnd | discount_pct | net amount if calculated | initial status |
| ---: | ---: | ---: | ---: | --- |
| 1001 | 120000 | 10 | 108000 | NEW |
| 1002 | 50000 | 0 | 50000 | NEW |
| 1003 | 200000 | 15 | 170000 | APPROVED |
| 1004 | 80000 | 5 | 76000 | CANCELLED |

We **only approve NEW invoices**, so already-approved invoice 1003 or cancelled invoice 1004 must not be altered.

## 6. PostgreSQL: DO Block with DECLARE, BEGIN, END

A PostgreSQL **DO block** executes an anonymous code block once. With PL/pgSQL:

~~~sql
DO $$
DECLARE
    v_message TEXT := 'Hello from PL/pgSQL';
BEGIN
    RAISE NOTICE '%', v_message;
END;
$$ LANGUAGE plpgsql;
~~~

Here:

- **DO** executes an anonymous block without creating a named function.
- **$$ ... $$** is **dollar-quoting** for the code body, avoiding excessive single-quote escaping; it is not a transaction-start marker.
- **DECLARE** holds local variable declarations.
- **BEGIN ... END** in PL/pgSQL is a **statement block**, not equivalent to **BEGIN TRANSACTION**.
- **RAISE NOTICE** emits a notice in PostgreSQL rather than storing a row in a table.
- **LANGUAGE plpgsql** specifies the language; PL/pgSQL is the standard choice for PostgreSQL procedural code.

### 6.1. Complete Anonymous Block: Approving Invoice 1001

~~~sql
DO $$
DECLARE
    v_invoice_id   INTEGER := 1001;
    v_subtotal     NUMERIC(12,2);
    v_discount_pct NUMERIC(5,2);
    v_net_amount   NUMERIC(12,2);
    v_status       TEXT;
    v_updated      INTEGER := 0;
BEGIN
    SELECT
        i.subtotal_vnd,
        i.discount_pct,
        i.status
    INTO STRICT
        v_subtotal,
        v_discount_pct,
        v_status
    FROM lab_blocks_invoices AS i
    WHERE i.invoice_id = v_invoice_id
    FOR UPDATE;

    IF v_status <> 'NEW' THEN
        RAISE EXCEPTION
            'Invoice % is not in NEW status: %',
            v_invoice_id, v_status;
    END IF;

    v_net_amount :=
        ROUND(v_subtotal * (1 - v_discount_pct / 100), 2);

    UPDATE lab_blocks_invoices AS i
    SET
        net_amount_vnd = v_net_amount,
        status = 'APPROVED'
    WHERE i.invoice_id = v_invoice_id
      AND i.status = 'NEW';

    GET DIAGNOSTICS v_updated = ROW_COUNT;

    IF v_updated <> 1 THEN
        RAISE EXCEPTION
            'Could not update exactly one invoice: %',
            v_invoice_id;
    END IF;

    INSERT INTO lab_blocks_audit
        (invoice_id, action_name, amount_vnd)
    VALUES
        (v_invoice_id, 'APPROVE', v_net_amount);

    RAISE NOTICE
        'Invoice %, net amount %, affected rows %',
        v_invoice_id, v_net_amount, v_updated;
END;
$$ LANGUAGE plpgsql;
~~~

Logical flow:

1. **SELECT INTO STRICT** fetches exactly one invoice and locks the row with **FOR UPDATE**.
2. IF enforces status **NEW**.
3. Assignment **:=** computes **108,000 VND**.
4. UPDATE writes `net_amount_vnd` and updates the status.
5. **GET DIAGNOSTICS ... ROW_COUNT** confirms one row was updated.
6. INSERT into audit records the action.
7. RAISE NOTICE reports the execution result.

Inspect after running:

~~~sql
SELECT invoice_id, net_amount_vnd, status
FROM lab_blocks_invoices
WHERE invoice_id = 1001;

SELECT invoice_id, action_name, amount_vnd
FROM lab_blocks_audit
ORDER BY audit_id;
~~~

Invoice 1001 now has `net_amount_vnd = 108000.00`, status **APPROVED**, and one audit record for the APPROVE action.

### 6.2. DO Does Not Automatically Make a Long Workflow an Independent Transaction

DO is a single statement sent to the server. If the application needs multiple SQL statements to COMMIT or ROLLBACK together, it must manage an appropriate **transaction boundary**. In PostgreSQL, DML statements inside a single DO run within that statement's transaction context, but do not confuse **PL/pgSQL's BEGIN** with starting an SQL transaction.

Inside an explicit transaction:

~~~sql
BEGIN;

-- One or more DO/SELECT/UPDATE statements.
SELECT invoice_id, status
FROM lab_blocks_invoices
WHERE invoice_id = 1001;

ROLLBACK;
~~~

The outer **BEGIN;** is a transaction command. The inner **BEGIN ... END;** inside DO is the PL/pgSQL block delimiter pair. The two constructs share the same English keyword yet serve **different functions**.

## 7. DECLARE in PL/pgSQL: Variables, Types, DEFAULT, Constants

Declaration template:

~~~sql
DO $$
DECLARE
    v_count       INTEGER := 0;
    v_total       NUMERIC(12,2) DEFAULT 100000;
    v_customer    TEXT;
    v_tax_rate    CONSTANT NUMERIC := 0.08;
    v_label       TEXT NOT NULL := 'READY';
BEGIN
    v_count := v_count + 1;
    v_total := v_total * (1 + v_tax_rate);
    v_customer := 'C-001';

    RAISE NOTICE
        'count=%, total=%, customer=%, label=%',
        v_count, v_total, v_customer, v_label;
END;
$$ LANGUAGE plpgsql;
~~~

Meaning:

- **INTEGER, NUMERIC, TEXT** are variable data types.
- **:= expression** and **DEFAULT expression** in declarations provide initializers.
- **v_customer TEXT** has no initializer, so it starts as **NULL**.
- **CONSTANT** prevents reassigning the constant under PL/pgSQL rules.
- A **NOT NULL** variable must be initialized with a valid value because the default NULL is invalid for it.

### 7.1. Assignment Inside the Block Body

~~~sql
v_count := 5;
v_count := v_count + 1;
v_customer := UPPER('c-001');
~~~

In PL/pgSQL, **:=** is the preferred assignment operator so it stands out clearly from **=** used in SQL comparisons. PostgreSQL PL/pgSQL also accepts **=** as an assignment operator in appropriate contexts, but writing **:=** makes assignments immediately recognizable to readers.

**Do not confuse the procedural assignment operator with the comparison operator in WHERE**:

~~~sql
IF v_count = 6 THEN
    RAISE NOTICE 'Condition is true';
END IF;
~~~

Here **=** tests equality. Never use **:=** in a WHERE clause to compare a column.

### 7.2. Numeric Types for Money

For monetary values, **NUMERIC(12,2)** is preferable to FLOAT/DOUBLE when exact decimal arithmetic is needed within type bounds. When writing:

~~~sql
v_net_amount := ROUND(v_subtotal * (1 - v_discount_pct / 100), 2);
~~~

it is critical to **specify explicit rounding rules and value domains**. Using an assignment statement does not guarantee every numeric division automatically matches business rounding rules.

### 7.3. NULL in Variables

~~~sql
DO $$
DECLARE
    v_value NUMERIC;
BEGIN
    RAISE NOTICE 'value is null? %', v_value IS NULL;

    v_value := COALESCE(v_value, 0) + 100;

    RAISE NOTICE 'value=%', v_value;
END;
$$;
~~~

Because an uninitialized variable is NULL, the direct expression **v_value + 100** also evaluates to NULL. **COALESCE** explicitly defaults missing values to 0, though only use it when 0 makes sense for the business logic.

## 8. Variable Scope: Inner Blocks and Outer Blocks

PL/pgSQL supports **nested blocks**. A variable declared inside an inner block is scoped from entry into that block until that block ends.

~~~sql
DO $$
DECLARE
    v_step INTEGER := 1;
    v_message TEXT := 'outer';
BEGIN
    RAISE NOTICE
        'Before inner: step=%, message=%',
        v_step, v_message;

    DECLARE
        v_message TEXT := 'inner';
        v_local_only INTEGER := 99;
    BEGIN
        v_step := v_step + 1;

        RAISE NOTICE
            'Inside inner: step=%, message=%, local=%',
            v_step, v_message, v_local_only;
    END;

    RAISE NOTICE
        'After inner: step=%, message=%',
        v_step, v_message;
END;
$$;
~~~

In this example:

- **v_step** is declared in the outer block but read and modified in the inner block, so afterward it becomes 2.
- **v_message** shares the same name in both scopes. The inner variable **shadows** the outer variable while inside the inner block.
- **v_local_only** lives only inside the inner block; referencing it outside is invalid.

### 8.1. Avoid Unnecessary Shadowing

Giving variables the same names as columns or outer-block variables makes queries harder to read. A practical naming convention:

~~~text
p_...  → function/procedure parameter
v_...  → local variable
r_...  → record/row variable
c_...  → local constant, if the team adopts that convention
~~~

This is a **naming convention**, not mandatory PostgreSQL syntax.

### 8.2. Scope Does Not Mean Transaction

Exiting an inner block ends the lifetime of its local variables, **without automatically rolling back** UPDATEs executed inside that block. Transactions are a separate mechanism. Only exception-handling blocks have special subtransaction rollback behavior upon catching an error, as shown later.

## 9. SELECT ... INTO Variables in PL/pgSQL

One way to load table data into variables:

~~~sql
DO $$
DECLARE
    v_subtotal NUMERIC(12,2);
    v_status TEXT;
BEGIN
    SELECT
        i.subtotal_vnd,
        i.status
    INTO
        v_subtotal,
        v_status
    FROM lab_blocks_invoices AS i
    WHERE i.invoice_id = 1002;

    RAISE NOTICE 'subtotal=%, status=%', v_subtotal, v_status;
END;
$$;
~~~

**INTO v_subtotal, v_status** here does not create a new table. It assigns the columns of one query row to **the declared variables**.

### 9.1. Non-STRICT SELECT INTO

In PL/pgSQL, a non-STRICT SELECT INTO behaves as follows:

- If a row is found, assigns **one row's** values to the variables; if multiple rows match, picks one row (without a deterministic ORDER BY, never rely on which row).
- If no row is found, the target variables are set to **NULL**.
- **FOUND** reflects whether the SELECT INTO statement retrieved a row.

Example:

~~~sql
DO $$
DECLARE
    v_status TEXT := 'BEFORE';
BEGIN
    SELECT status
    INTO v_status
    FROM lab_blocks_invoices
    WHERE invoice_id = 9999;

    IF NOT FOUND THEN
        RAISE NOTICE 'Invoice 9999 not found';
    END IF;

    RAISE NOTICE 'status after SELECT INTO = %', v_status;
END;
$$;
~~~

Because invoice 9999 does not exist, **v_status becomes NULL**, rather than keeping `'BEFORE'`.

### 9.2. SELECT INTO STRICT

When business logic requires exactly one row:

~~~sql
SELECT subtotal_vnd, status
INTO STRICT v_subtotal, v_status
FROM lab_blocks_invoices
WHERE invoice_id = v_invoice_id;
~~~

With **STRICT**:

- **0 rows** → **NO_DATA_FOUND** error in PL/pgSQL.
- **More than 1 row** → **TOO_MANY_ROWS** error.
- **Exactly 1 row** → assigns the values.

If WHERE filters on a valid **PRIMARY KEY(invoice_id)**, two rows cannot share the same `invoice_id` in that table. However, a JOIN query can multiply rows, or a non-key filter can match multiple rows; STRICT remains useful for enforcing your assumption.

### 9.3. Intentionally Catching STRICT Errors

~~~sql
DO $$
DECLARE
    v_customer TEXT;
BEGIN
    BEGIN
        SELECT customer_code
        INTO STRICT v_customer
        FROM lab_blocks_invoices
        WHERE invoice_id = 9999;

        RAISE NOTICE 'customer=%', v_customer;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE NOTICE 'Invoice does not exist';
        WHEN TOO_MANY_ROWS THEN
            RAISE NOTICE 'Result had more than one row';
    END;
END;
$$;
~~~

The EXCEPTION block lets you handle both cases by policy. **Never catch all exceptions silently**, as that can hide type errors, permission failures, or corrupted data that the application needs to know about.

## 10. Warning: SELECT INTO Means Different Things by Context

This is a classic trap when learning multiple SQL dialects:

| Context | Example | Meaning |
| --- | --- | --- |
| **PostgreSQL PL/pgSQL** | SELECT amount INTO v_amount FROM ... | Assigns one query result to a PL/pgSQL variable |
| **PostgreSQL SQL outside PL/pgSQL** | SELECT ... INTO new_table FROM ... | Legacy syntax creating a result table; CREATE TABLE AS is generally preferred |
| **MySQL stored program** | SELECT amount INTO v_amount FROM ... | Assigns to a local variable |
| **Oracle PL/SQL** | SELECT amount INTO v_amount FROM ... | Assigns; requires exactly one row |
| **SQL Server T-SQL** | SELECT amount INTO new_table FROM ... | Creates a new table from the SELECT result |
| **SQL Server variable assignment** | SELECT @amount = amount FROM ... | Assigns a variable using T-SQL syntax |

In PostgreSQL, when creating a table from a SELECT, prefer the explicit form:

~~~sql
CREATE TEMP TABLE lab_subtotal_snapshot AS
SELECT invoice_id, subtotal_vnd
FROM lab_blocks_invoices;
~~~

This **creates a table containing the results**, completely different from `SELECT ... INTO v_subtotal` in PL/pgSQL.

**You cannot look at the keywords SELECT INTO alone and know their meaning without knowing the dialect and execution context.**

## 11. SELECT INTO, PERFORM, FOUND, and ROW_COUNT

### 11.1. SELECT INTO When You Need a Value

~~~sql
SELECT subtotal_vnd
INTO v_subtotal
FROM lab_blocks_invoices
WHERE invoice_id = v_invoice_id;
~~~

Retrieves a value to use in a variable.

### 11.2. PERFORM When Discarding the Return Value

In PL/pgSQL, if you want to execute a SELECT or function for its side effects while **discarding the result**:

~~~sql
PERFORM pg_sleep(0.01);
~~~

This is a syntax illustration, not a business reason to sleep while processing invoices. **PERFORM** is a PL/pgSQL construct; it is not a standalone SQL statement accepted by arbitrary SQL clients.

With a plain SELECT returning rows but lacking INTO inside a PL/pgSQL block, PostgreSQL typically raises **query has no destination for result data**; if you only want to run it and discard results, use PERFORM.

### 11.3. FOUND

**FOUND** is a special PL/pgSQL BOOLEAN variable reflecting the status of certain recently executed statements. After SELECT INTO, it indicates whether a row was found. After a qualifying UPDATE/DELETE/INSERT, it can indicate whether any rows were affected.

~~~sql
DO $$
DECLARE
    v_status TEXT;
BEGIN
    SELECT status INTO v_status
    FROM lab_blocks_invoices
    WHERE invoice_id = 1002;

    IF FOUND THEN
        RAISE NOTICE 'Invoice exists: %', v_status;
    ELSE
        RAISE NOTICE 'Invoice missing';
    END IF;
END;
$$;
~~~

**Note:** FOUND can be overwritten by subsequent statements. If logic depends on the outcome of a statement, check or store it **immediately after that statement**, rather than checking several steps later and assuming it still holds the old meaning.

### 11.4. GET DIAGNOSTICS ... ROW_COUNT

If you need the count of affected rows:

~~~sql
DO $$
DECLARE
    v_rows BIGINT;
BEGIN
    UPDATE lab_blocks_invoices
    SET status = status
    WHERE status = 'NEW';

    GET DIAGNOSTICS v_rows = ROW_COUNT;

    RAISE NOTICE 'Rows affected=%', v_rows;
END;
$$;
~~~

This is solely an illustration of reading row counts; **UPDATE status = status** is still an UPDATE operation and can incur write cost or fire triggers on a real schema, even though the value appears unchanged. Do not use this technique just to count rows in production; **SELECT COUNT(*)** is appropriate if you only want a count.

## 12. %TYPE, %ROWTYPE, and RECORD in PL/pgSQL

When working with many table columns, manually repeating types can get out of sync if the schema changes.

### 12.1. %TYPE

~~~sql
DO $$
DECLARE
    v_subtotal lab_blocks_invoices.subtotal_vnd%TYPE;
BEGIN
    SELECT subtotal_vnd
    INTO STRICT v_subtotal
    FROM lab_blocks_invoices
    WHERE invoice_id = 1002;

    RAISE NOTICE 'Subtotal=%', v_subtotal;
END;
$$;
~~~

**lab_blocks_invoices.subtotal_vnd%TYPE** inherits the column's defined type so the variable stays aligned with the column rather than manually retyping `NUMERIC(12,2)`.

### 12.2. %ROWTYPE

~~~sql
DO $$
DECLARE
    r_invoice lab_blocks_invoices%ROWTYPE;
BEGIN
    SELECT *
    INTO STRICT r_invoice
    FROM lab_blocks_invoices
    WHERE invoice_id = 1002;

    RAISE NOTICE
        'invoice=%, subtotal=%, status=%',
        r_invoice.invoice_id,
        r_invoice.subtotal_vnd,
        r_invoice.status;
END;
$$;
~~~

**%ROWTYPE** declares a record variable matching the row structure of a table or compatible composite type. Fields are accessed with dot notation.

### 12.3. RECORD

~~~sql
DO $$
DECLARE
    r_result RECORD;
BEGIN
    SELECT
        invoice_id,
        subtotal_vnd * (1 - discount_pct / 100) AS computed_net
    INTO STRICT r_result
    FROM lab_blocks_invoices
    WHERE invoice_id = 1002;

    RAISE NOTICE
        'invoice=%, computed=%',
        r_result.invoice_id, r_result.computed_net;
END;
$$;
~~~

**RECORD** takes its structure from whichever query assigns to it. Unlike a table-bound `%ROWTYPE`, a record can hold different column sets across different SELECT statements, so be careful not to access a nonexistent field.

**Do not use SELECT * just because RECORD is available** in an API or report with a strict contract; schema changes can alter the meaning and number of returned columns.

## 13. How IF, CASE, and LOOP Use Variables

Procedural languages combine variables with branching:

~~~sql
DO $$
DECLARE
    v_subtotal NUMERIC := 120000;
    v_tier TEXT;
BEGIN
    IF v_subtotal >= 200000 THEN
        v_tier := 'LARGE';
    ELSIF v_subtotal >= 100000 THEN
        v_tier := 'MEDIUM';
    ELSE
        v_tier := 'SMALL';
    END IF;

    RAISE NOTICE 'Tier=%', v_tier;
END;
$$;
~~~

PostgreSQL PL/pgSQL uses **ELSIF**, not **ELSE IF** as in some other languages' syntax.

A simple loop:

~~~sql
DO $$
DECLARE
    v_n INTEGER;
    v_sum INTEGER := 0;
BEGIN
    FOR v_n IN 1..5 LOOP
        v_sum := v_sum + v_n;
    END LOOP;

    RAISE NOTICE 'Sum=%', v_sum;
END;
$$;
~~~

The result is `v_sum = 15`. When summing numbers across a table of millions of rows, set-based **SUM(column)** in SQL is typically far better than looping row by row; use LOOP only when the task genuinely requires step-by-step procedural logic.

### 13.1. Expression CASE vs. Procedural IF

In a SELECT statement, CASE returns an **expression value**:

~~~sql
SELECT
    invoice_id,
    CASE
        WHEN subtotal_vnd >= 100000 THEN 'HIGH'
        ELSE 'LOW'
    END AS amount_group
FROM lab_blocks_invoices;
~~~

In PL/pgSQL, **IF...THEN...END IF** controls **which statements execute**. The two constructs serve different needs, even though both express branching.

## 14. Parameters of PostgreSQL Functions and Procedures

Local variables are scoped to a block, whereas **parameters** form the routine's interface with its caller.

### 14.1. Pure Calculation Function

~~~sql
-- Creates a function in the current schema, not a TEMP table.
-- Use a dedicated learning environment and DROP FUNCTION after practicing.
CREATE OR REPLACE FUNCTION lab_net_amount(
    p_subtotal NUMERIC,
    p_discount_pct NUMERIC
)
RETURNS NUMERIC
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
    v_net NUMERIC;
BEGIN
    IF p_subtotal IS NULL OR p_discount_pct IS NULL THEN
        RETURN NULL;
    END IF;

    IF p_subtotal < 0
       OR p_discount_pct < 0
       OR p_discount_pct > 100 THEN
        RAISE EXCEPTION 'Invalid values';
    END IF;

    v_net :=
        ROUND(p_subtotal * (1 - p_discount_pct / 100), 2);

    RETURN v_net;
END;
$$;

SELECT lab_net_amount(120000, 10) AS net_vnd;
~~~

Result: **108000.00**. The function uses **p_** for parameters and **v_** for variables. **RETURN** sends a value back to the caller.

**IMMUTABLE** suits a pure calculation where identical inputs always yield identical outputs; never mark a function IMMUTABLE if it reads mutable tables, reads the current time, or has side effects. The function created here is a **permanent object in the current schema**, and does not vanish automatically with TEMP tables.

Clean up afterward if desired:

~~~sql
DROP FUNCTION IF EXISTS lab_net_amount(NUMERIC, NUMERIC);
~~~

### 14.2. Procedures and CALL

PostgreSQL supports **CREATE PROCEDURE** and **CALL**. A procedure performs a business action and can accept IN/OUT/INOUT parameters according to version rules.

~~~sql
-- Illustrating PostgreSQL structure:
CREATE OR REPLACE PROCEDURE lab_print_invoice_id(
    IN p_invoice_id INTEGER
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_label TEXT := 'Invoice';
BEGIN
    RAISE NOTICE '% %', v_label, p_invoice_id;
END;
$$;

CALL lab_print_invoice_id(1001);
~~~

Functions are invoked via SELECT or valid expression positions; procedures are invoked via **CALL**. They differ in how results are returned and how transactions are managed, so the two terms should not be used interchangeably.

### 14.3. BEGIN...END Does Not Start a New Transaction

Inside a function or procedure:

~~~sql
BEGIN
    -- PL/pgSQL statements.
END;
~~~

merely opens and closes a **PL/pgSQL block**. By contrast:

~~~sql
BEGIN;
UPDATE ...;
COMMIT;
~~~

at the SQL level is a transaction. In PostgreSQL, transaction control inside procedures/DO blocks has **restrictions based on CALL/DO context, call stack, and explicit transactions**. Never assume every function or procedure can freely COMMIT or ROLLBACK at will.

## 15. Exception Handling in PostgreSQL Blocks

A PL/pgSQL block can include an **EXCEPTION** section:

~~~sql
DO $$
DECLARE
    v_inserted INTEGER := 0;
BEGIN
    BEGIN
        INSERT INTO lab_blocks_invoices
            (invoice_id, customer_code, subtotal_vnd,
             discount_pct, status)
        VALUES
            (1001, 'C-X', 1000, 0, 'NEW');

        v_inserted := 1;
    EXCEPTION
        WHEN unique_violation THEN
            RAISE NOTICE 'Invoice 1001 already exists';
    END;

    RAISE NOTICE 'Inserted flag=%', v_inserted;
END;
$$;
~~~

Since `invoice_id = 1001` already exists, the INSERT violates the PRIMARY KEY. The inner block catches the error and emits a notice.

A PL/pgSQL block with EXCEPTION uses a **subtransaction**: when an error is caught, SQL changes made inside the failing block are rolled back to the start of that block, whereas PL/pgSQL variables follow their own assignment retention rules. **Do not equate SQL data rollback with “reverting every variable assignment”**.

### 15.1. Do Not Catch unique_violation Too Broadly

An INSERT can violate multiple distinct UNIQUE constraints. If business logic only intends to ignore “invoice_id already exists”, catching all `unique_violation` errors without checking which constraint failed can mask another critical error.

If you simply want to insert if missing on a unique key, **INSERT ... ON CONFLICT** with a specific conflict target is often preferable to exception-driven flow.

### 15.2. Do Not Use Exceptions to Replace Explicit Data Checks

If you need to know an order's status:

~~~sql
SELECT status INTO STRICT v_status
FROM lab_blocks_invoices
WHERE invoice_id = v_invoice_id;
~~~

and then using IF to check **status = 'NEW'** is a clear policy. Do not intentionally trigger a CHECK constraint failure just to infer what status an order had.

## 16. MySQL: DECLARE and BEGIN...END in Stored Procedures

MySQL stored procedures have variable declaration syntax **different from PostgreSQL**. A local variable must be declared with **DECLARE ... DEFAULT ...** inside a BEGIN...END block.

### 16.1. Creating a Sample Procedure

The following standalone example targets **MySQL 8.0/InnoDB**, assuming an `invoices` table with columns `invoice_id`, `subtotal_vnd`, `discount_pct`, `net_amount_vnd`, and `status`.

~~~sql
-- Run in mysql CLI or a client that understands DELIMITER.
DELIMITER //

CREATE PROCEDURE lab_mysql_approve_invoice(
    IN p_invoice_id INT
)
BEGIN
    DECLARE v_subtotal DECIMAL(12,2) DEFAULT NULL;
    DECLARE v_discount DECIMAL(5,2) DEFAULT NULL;
    DECLARE v_status VARCHAR(20) DEFAULT NULL;
    DECLARE v_net DECIMAL(12,2) DEFAULT NULL;

    SELECT
        subtotal_vnd,
        discount_pct,
        status
    INTO
        v_subtotal,
        v_discount,
        v_status
    FROM invoices
    WHERE invoice_id = p_invoice_id;

    IF v_status IS NULL THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Invoice not found';
    END IF;

    IF v_status <> 'NEW' THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Invoice is not NEW';
    END IF;

    SET v_net = ROUND(v_subtotal * (1 - v_discount / 100), 2);

    UPDATE invoices
    SET net_amount_vnd = v_net,
        status = 'APPROVED'
    WHERE invoice_id = p_invoice_id
      AND status = 'NEW';
END//

DELIMITER ;
~~~

Call:

~~~sql
CALL lab_mysql_approve_invoice(1001);
~~~

**DELIMITER //** and **DELIMITER ;** are commands for the **mysql CLI or compatible client tools**, telling the client where the entire CREATE PROCEDURE ends. They are **not raw SQL sent verbatim to the server** across arbitrary JDBC drivers.

### 16.2. MySQL SET

Local assignment:

~~~sql
SET v_net = ROUND(v_subtotal * 0.9, 2);
~~~

In some MySQL contexts, variables can participate in expressions with specific syntax; however, **SET var = expression** is the clearest assignment form inside stored programs. Do not port PL/pgSQL's **v_net := ...** directly and assume it works identically everywhere.

### 16.3. DECLARE Must Appear at the Top of the Block

MySQL requires local DECLAREs to appear **before executable statements** inside BEGIN...END. The standard order is:

1. Variables and conditions.
2. Cursors.
3. Handlers.
4. Executable statements such as SET, SELECT, IF, UPDATE.

Invalid example:

~~~sql
-- Invalid in MySQL:
BEGIN
    SET @x = 1;
    DECLARE v_total INT DEFAULT 0;
END;
~~~

You cannot place a variable DECLARE after executing SET in the same MySQL block. If a new variable is needed later, wrap it in a **nested sub-block** with its own DECLARE section at the top.

## 17. MySQL: Local Variables vs. @user_variable

This distinction is critical:

| Characteristic | MySQL Local Variable | User-Defined Variable |
| --- | --- | --- |
| Example name | v_total | @total |
| Declaration | DECLARE v_total DECIMAL(...) | Not typed/declared via DECLARE like locals |
| Scope | Stored program block | Session / connection |
| Lifecycle | Ends when leaving the block | Persists until the session ends or it is reassigned |
| Typing | Explicitly declared type | Dynamic type/value per user-variable rules |
| Explicit assignment | SET v_total = ... | SET @total = ... |

Example in a MySQL client:

~~~sql
SET @session_count = 0;
SET @session_count = @session_count + 1;
SELECT @session_count;
~~~

**@session_count** is bound to the connection. If an application uses a connection pool without resetting state, one request can inherit session variables left behind by an earlier request on the same connection.

**Never use @user_variable to hold persistent business state or replace local procedure variables merely to avoid DECLARE.**

### 17.1. Assignment := with User Variables

MySQL supports `:=` assignment for user variables in certain expressions, though **SET @x = ...** is generally easier to read. Reading and assigning the same user variable within a complex SELECT statement can have an evaluation order not guaranteed in the way the author expects; avoid coding patterns that depend on that order.

## 18. MySQL: SELECT ... INTO and Row Counts

Inside a MySQL stored program:

~~~sql
SELECT subtotal_vnd
INTO v_subtotal
FROM invoices
WHERE invoice_id = p_invoice_id;
~~~

Outcomes:

- **One row:** assigns successfully.
- **Zero rows:** raises a NOT FOUND condition/warning; target variables may **retain their previous values**, differing from non-STRICT PL/pgSQL SELECT INTO.
- **Multiple rows:** raises *Result consisted of more than one row* (typically error **1172**).

Therefore, do not port from PostgreSQL to MySQL assuming:

~~~text
SELECT INTO with zero rows → variable is definitely set to NULL
~~~

To detect “no row found”, initialize variables explicitly and use a unique-key condition, handler, or appropriate check. Note that if the column itself is nullable, **checking `v_subtotal IS NULL` alone** cannot distinguish “row not found” from “row found with a NULL value”.

### 18.1. NOT FOUND Handlers and Cursors

In procedures using cursors, MySQL commonly declares:

~~~sql
DECLARE v_done BOOLEAN DEFAULT FALSE;
DECLARE CONTINUE HANDLER FOR NOT FOUND SET v_done = TRUE;
~~~

A **NOT FOUND** handler can also be triggered by a zero-row SELECT ... INTO, not just a cursor FETCH. Therefore, when combining cursors and SELECT INTO in one stored program, design handler scope carefully so an unrelated SELECT does not set `v_done` unintentionally.

### 18.2. ROW_COUNT()

After an UPDATE or INSERT in MySQL, you can use:

~~~sql
SET v_rows = ROW_COUNT();
~~~

inside a stored program with `v_rows` properly declared. Read it immediately after the DML statement being measured; subsequent statements can alter the reported affected-row count. Understand how MySQL reports affected vs. matched rows on UPDATE under your client configuration.

## 19. SQL Server T-SQL: Variables Prefixed with @

In SQL Server, local variables start with **@**:

~~~sql
DECLARE @invoice_id INT = 1001;
DECLARE @subtotal DECIMAL(12,2);
DECLARE @discount DECIMAL(5,2) = 10;
DECLARE @net DECIMAL(12,2);

SET @subtotal = 120000;
SET @net = ROUND(@subtotal * (1 - @discount / 100.0), 2);

SELECT
    @invoice_id AS invoice_id,
    @subtotal AS subtotal_vnd,
    @net AS net_vnd;
~~~

Result: `net = 108000.00`. A BEGIN...END block is not required to declare `@invoice_id` in a T-SQL batch. T-SQL variables live for the scope of the **batch, stored procedure, or execution unit**, rather than PL/pgSQL's block-scoped DECLARE inside BEGIN...END.

### 19.1. T-SQL BEGIN...END Does Not Create PostgreSQL-Style Nested Variable Scope

~~~sql
DECLARE @counter INT = 0;

BEGIN
    SET @counter = @counter + 1;
END;

SELECT @counter AS result;
~~~

The result is **1**; a variable declared before the block remains usable after END within the same batch.

Adding a **BEGIN...END** block does not create a fresh variable scope allowing redeclaration of the same name like PL/pgSQL. Do not expect to re-DECLARE `@counter` in an inner block to shadow an outer variable.

### 19.2. GO Is Not a Server SQL Command

In SSMS/sqlcmd, **GO** normally separates **client-side batches**:

~~~sql
DECLARE @x INT = 10;
SELECT @x AS x;
GO

-- New batch: @x from the previous batch is no longer in scope.
-- SELECT @x;  -- errors because @x is undeclared.
~~~

**GO is a client tool separator**, not a standard SQL statement sent over JDBC. Nor is it equivalent to COMMIT transaction. Do not place GO between a DECLARE and statements referencing that variable if they must share the same batch.

## 20. SQL Server: SET @v vs. SELECT @v = col

Two ways to assign:

~~~sql
SET @subtotal = 120000;
SELECT @subtotal = subtotal_vnd
FROM dbo.invoices
WHERE invoice_id = @invoice_id;
~~~

The second form reads from a table. The difference becomes clear when the SELECT does not return exactly one row:

| Scenario | SET @v = (SELECT ...) | SELECT @v = col FROM ... |
| --- | --- | --- |
| Exactly 1 row | Assigns the value | Assigns the value |
| Zero rows | Scalar subquery returns NULL, variable is set to NULL | Variable **retains its previous value** |
| Multiple rows | Scalar subquery raises an error for returning more than one value | Variable may be assigned across rows; final value must not be relied upon without a deterministic rule |

Example:

~~~sql
DECLARE @a INT = 99;
DECLARE @b INT = 99;

SELECT @a = value_col
FROM dbo.some_table
WHERE 1 = 0;

SET @b = (
    SELECT value_col
    FROM dbo.some_table
    WHERE 1 = 0
);

SELECT @a AS a, @b AS b;
~~~

Given a hypothetical `dbo.some_table`:

~~~text
@a = 99
@b = NULL
~~~

**Never assume `SELECT @v = col` sets the variable to NULL on zero rows the way `SET` with a scalar subquery does.**

### 20.1. Assigning Multiple Variables

~~~sql
DECLARE @subtotal DECIMAL(12,2);
DECLARE @discount DECIMAL(5,2);

SELECT
    @subtotal = subtotal_vnd,
    @discount = discount_pct
FROM dbo.invoices
WHERE invoice_id = 1001;
~~~

When using this pattern, guarantee that the WHERE filter matches at most one unique row, or actively validate the row count. If the SELECT returns multiple rows, treating the final variable value as a record selection strategy is unreliable.

### 20.2. SELECT ... INTO in SQL Server Creates a Table

~~~sql
-- Creates a new table from the query result; does NOT assign a variable.
SELECT invoice_id, subtotal_vnd
INTO #invoice_snapshot
FROM dbo.invoices;
~~~

Here **#invoice_snapshot** is a SQL Server temporary table. That is a completely different meaning from **SELECT ... INTO v_variable** in MySQL, PostgreSQL PL/pgSQL, or Oracle PL/SQL.

## 21. SQL Server: @@ROWCOUNT, OUTPUT Parameters, TRY...CATCH

After DML, retrieve the row count using **@@ROWCOUNT**:

~~~sql
DECLARE @rows INT;

UPDATE dbo.invoices
SET status = 'APPROVED'
WHERE invoice_id = 1001
  AND status = 'NEW';

SET @rows = @@ROWCOUNT;

IF @rows <> 1
    THROW 50001, 'Expected exactly one invoice update', 1;
~~~

This illustrates the pattern on a **hypothetical `dbo.invoices` table**. **@@ROWCOUNT** reflects the row count of the immediately preceding statement under T-SQL rules, so capture it right away; intervening SET, PRINT, or SELECT statements overwrite it.

### 21.1. OUTPUT Parameters

SQL Server can use **OUTPUT** to pass results out of a stored procedure:

~~~sql
-- SQL Server, pure calculation procedure.
CREATE OR ALTER PROCEDURE dbo.lab_calc_net
    @subtotal DECIMAL(12,2),
    @discount_pct DECIMAL(5,2),
    @net DECIMAL(12,2) OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET @net = ROUND(
        @subtotal * (1 - @discount_pct / 100.0),
        2
    );
END;
~~~

Calling in a separate batch:

~~~sql
DECLARE @result DECIMAL(12,2);

EXEC dbo.lab_calc_net
    @subtotal = 120000,
    @discount_pct = 10,
    @net = @result OUTPUT;

SELECT @result AS net_vnd;
~~~

Notice how declaring **OUTPUT** in a SQL Server procedure and passing it at EXEC time differs significantly from PostgreSQL's `RETURNS NUMERIC` on a function. They are different interfaces.

### 21.2. TRY...CATCH and Transactions

~~~sql
BEGIN TRY
    BEGIN TRANSACTION;

    -- Required DML statements and row-count checks.

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
~~~

In SQL Server, **BEGIN...END** groups statements, while **BEGIN TRANSACTION** starts a transaction. An exception can leave a transaction in an uncommittable state; inspect **XACT_STATE()** rather than assuming BEGIN...END manages transaction state.

## 22. Oracle PL/SQL: DECLARE, BEGIN, EXCEPTION, END

In Oracle, an anonymous PL/SQL block has the structure:

~~~sql
DECLARE
    v_subtotal NUMBER(12,2) := 120000;
    v_discount NUMBER(5,2) := 10;
    v_net NUMBER(12,2);
BEGIN
    v_net := ROUND(
        v_subtotal * (1 - v_discount / 100),
        2
    );

    DBMS_OUTPUT.PUT_LINE('Net amount = ' || v_net);
END;
/
~~~

In tools like SQL*Plus/SQLcl, the **/** on its own line is a client command instructing the tool to execute the entered PL/SQL block; it is **not a division operator** inside the block and is not necessarily sent that way through every driver.

Differences from PostgreSQL DO:

- An Oracle anonymous block starts with **DECLARE** if there are declarations, followed by **BEGIN**.
- Assignment uses **:=**.
- Output uses **DBMS_OUTPUT.PUT_LINE**, and the client must enable/read DBMS_OUTPUT depending on the tool.
- An **EXCEPTION** section can appear between BEGIN and END for error handling.

### 22.1. Oracle SELECT ... INTO Requires Exactly One Row

~~~sql
DECLARE
    v_subtotal NUMBER(12,2);
BEGIN
    SELECT subtotal_vnd
    INTO v_subtotal
    FROM invoices
    WHERE invoice_id = 1001;

    DBMS_OUTPUT.PUT_LINE(v_subtotal);
EXCEPTION
    WHEN NO_DATA_FOUND THEN
        DBMS_OUTPUT.PUT_LINE('Invoice not found');
    WHEN TOO_MANY_ROWS THEN
        DBMS_OUTPUT.PUT_LINE('More than one invoice');
END;
/
~~~

This snippet requires an `invoices` table in Oracle. With PL/SQL SELECT INTO:

- **Zero rows** → NO_DATA_FOUND.
- **Multiple rows** → TOO_MANY_ROWS.
- **One row** → assigns the variable.

This rule differs from **PostgreSQL's non-STRICT SELECT INTO**.

### 22.2. Declaring with %TYPE and %ROWTYPE

~~~sql
DECLARE
    v_subtotal invoices.subtotal_vnd%TYPE;
    r_invoice invoices%ROWTYPE;
BEGIN
    SELECT *
    INTO r_invoice
    FROM invoices
    WHERE invoice_id = 1001;

    v_subtotal := r_invoice.subtotal_vnd;
    DBMS_OUTPUT.PUT_LINE(v_subtotal);
END;
/
~~~

Oracle PL/SQL also provides **%TYPE and %ROWTYPE**, though type semantics, scoping, and RECORD handling follow Oracle PL/SQL rules rather than being a literal clone of PostgreSQL.

### 22.3. SQL%ROWCOUNT

After DML in Oracle PL/SQL:

~~~sql
BEGIN
    UPDATE invoices
    SET status = 'APPROVED'
    WHERE invoice_id = 1001
      AND status = 'NEW';

    DBMS_OUTPUT.PUT_LINE(
        'Rows affected = ' || SQL%ROWCOUNT
    );
END;
/
~~~

**SQL%ROWCOUNT** is a PL/SQL implicit cursor attribute read immediately after the relevant SQL statement. Do not confuse it with SQL Server's **@@ROWCOUNT** or PostgreSQL's **GET DIAGNOSTICS ... ROW_COUNT**.

### 22.4. Scope and Assignment

PL/SQL allows nested blocks and local declarations with PL/SQL scoping rules. Inner variables can shadow outer names. Use distinct names and avoid colliding with column names.

Oracle also supports **IN, OUT, IN OUT** parameters in procedures and functions, distinct from SQL Server's **@var** syntax or MySQL's `@session` variables.

## 23. SQLite: No General Procedural Blocks Like PL/pgSQL

SQLite is a capable embedded SQL DBMS, but **SQLite's core SQL does not provide DECLARE/BEGIN/END blocks and general procedural local variables like PostgreSQL, MySQL, SQL Server, or Oracle** for arbitrary standalone execution.

You cannot simply port:

~~~sql
-- This is NOT valid standard SQLite SQL syntax:
DECLARE v_total NUMERIC;
SET v_total = 100;
~~~

### 23.1. Application-Bound Parameters

SQLite supports placeholders in prepared statements:

~~~sql
SELECT
    invoice_id,
    ROUND(subtotal_vnd * (1 - ? / 100.0), 2) AS net_amount
FROM invoices
WHERE invoice_id = ?;
~~~

The application binds two values, such as **10** and **1001**, via the SQLite API/driver. Supported parameter forms in SQLite include **?**, **?NNN**, **:name**, **@name**, and **$name**; these are **bind parameters**, not local variable declarations inside a procedure.

### 23.2. CTEs as Named Intermediate Results Within a Statement

~~~sql
WITH params(invoice_id, discount_pct) AS (
    VALUES (1001, 10.0)
)
SELECT
    i.invoice_id,
    i.subtotal_vnd,
    p.discount_pct,
    ROUND(
        i.subtotal_vnd * (1 - p.discount_pct / 100.0),
        2
    ) AS net_amount_vnd
FROM invoices AS i
JOIN params AS p
    ON p.invoice_id = i.invoice_id;
~~~

In SQLite, **params** here is a **CTE**, not a session variable or permanent table. It exists only for the duration of that SELECT statement.

### 23.3. Trigger BEGIN...END Is Not a General Variable Block

SQLite supports trigger bodies:

~~~sql
-- SQLite example, assuming an invoices table exists.
CREATE TRIGGER prevent_negative_subtotal
BEFORE UPDATE OF subtotal_vnd ON invoices
FOR EACH ROW
WHEN NEW.subtotal_vnd < 0
BEGIN
    SELECT RAISE(ABORT, 'subtotal must be non-negative');
END;
~~~

**BEGIN...END in an SQLite trigger** groups the trigger's SQL statements; it does not turn SQLite into a PL/pgSQL interpreter with general local DECLARE variables. SQLite uses **NEW.column/OLD.column** in trigger context rather than arbitrary `v_` procedural variables.

### 23.4. Why You Should Not Emulate Every Procedure with Triggers

Triggers execute in response to INSERT/UPDATE/DELETE events. If the task is an on-demand calculation or coordinating a multi-decision workflow, it is usually better to:

- Let the application manage transactions and variables in the host language.
- Use set-based SQL UPDATE, CASE, CTEs, or RETURNING.
- Reserve triggers strictly for rules genuinely tied to data-modification events.

Never abuse triggers merely to get a BEGIN...END block resembling other DBMSs.

## 24. One Problem, Five Approaches

Pure calculation goal:

~~~text
subtotal = 120000
discount = 10%
net = round(subtotal * (1 - discount/100), 2)
Result = 108000
~~~

### PostgreSQL PL/pgSQL

~~~sql
DO $$
DECLARE
    v_subtotal NUMERIC := 120000;
    v_discount NUMERIC := 10;
    v_net NUMERIC;
BEGIN
    v_net := ROUND(v_subtotal * (1 - v_discount / 100), 2);
    RAISE NOTICE 'net=%', v_net;
END;
$$;
~~~

### MySQL Stored Procedure

~~~sql
-- Only the BEGIN...END body of a MySQL procedure.
BEGIN
    DECLARE v_subtotal DECIMAL(12,2) DEFAULT 120000;
    DECLARE v_discount DECIMAL(5,2) DEFAULT 10;
    DECLARE v_net DECIMAL(12,2);

    SET v_net = ROUND(
        v_subtotal * (1 - v_discount / 100),
        2
    );
    SELECT v_net AS net_amount;
END;
~~~

**The MySQL block above is a routine body**, not a standalone block you can submit arbitrarily like DO in PostgreSQL. It must reside inside CREATE PROCEDURE/FUNCTION or a supported stored-program context.

### SQL Server T-SQL

~~~sql
DECLARE @subtotal DECIMAL(12,2) = 120000;
DECLARE @discount DECIMAL(5,2) = 10;
DECLARE @net DECIMAL(12,2);

SET @net = ROUND(
    @subtotal * (1 - @discount / 100.0),
    2
);

SELECT @net AS net_amount;
~~~

### Oracle PL/SQL

~~~sql
DECLARE
    v_subtotal NUMBER(12,2) := 120000;
    v_discount NUMBER(5,2) := 10;
    v_net NUMBER(12,2);
BEGIN
    v_net := ROUND(
        v_subtotal * (1 - v_discount / 100),
        2
    );
    DBMS_OUTPUT.PUT_LINE(v_net);
END;
/
~~~

### SQLite: SELECT Without Procedural Variables

~~~sql
SELECT ROUND(120000 * (1 - 10.0 / 100), 2) AS net_amount;
~~~

This example shows a calculation can be solved without any procedural block. SQLite fits best with application-bound parameters when values are not known constants.

## 25. Trap: Variable Name Colliding with Column Name

Inside a procedure:

~~~sql
DECLARE
    status TEXT;
~~~

when the table also has a `status` column, a statement like:

~~~sql
SELECT status INTO status
FROM invoices
WHERE invoice_id = invoice_id;
~~~

can be **ambiguous** or perform an unintended comparison depending on the dialect and name-resolution settings. Specifically, `invoice_id = invoice_id` can compare a column to itself, completely disabling the key filter.

### 25.1. Naming Rules and Column Qualification

For PostgreSQL:

~~~sql
SELECT i.status
INTO v_status
FROM lab_blocks_invoices AS i
WHERE i.invoice_id = v_invoice_id;
~~~

In functions:

~~~text
p_invoice_id  → input parameter
v_status      → local variable
i.status      → table column via alias i
~~~

This makes it unambiguous where every identifier originates.

### 25.2. Do Not Rely on Variable/Column Precedence Settings

PL/pgSQL has configuration settings controlling variable-vs-column resolution precedence; other engines have their own precedence rules. Never write an ambiguous SQL statement and hope every database resolves it the same way. **Distinct prefixes and qualified columns** are the durable way to keep code portable.

## 26. NULL, DEFAULT, and Variable State

Three cases frequently confused:

~~~text
Unassigned variable         → typically starts as NULL
Variable assigned NULL      → current value is NULL
Variable with DEFAULT 0     → current value is 0
~~~

**NULL is not 0, an empty string, or FALSE.**

PL/pgSQL example:

~~~sql
DO $$
DECLARE
    v_price NUMERIC;
    v_qty INTEGER := 2;
    v_total NUMERIC;
BEGIN
    v_total := v_price * v_qty;

    RAISE NOTICE 'v_total is NULL? %', v_total IS NULL;

    v_price := 10000;
    v_total := v_price * v_qty;

    RAISE NOTICE 'v_total=%', v_total;
END;
$$;
~~~

The result is initially NULL, and then 20,000.

### 26.1. Do Not Pick a DEFAULT That Masks Input Errors

If a price from a table is missing due to invalid data, automatically doing:

~~~sql
v_price := COALESCE(v_price, 0);
~~~

can silently turn a missing-price invoice into a zero-price invoice. For financial data, distinguish clearly between:

- **Actual value equal to 0**.
- **Unknown/missing value**.
- **No row found**.
- **Multiple rows found**.

These cases may require completely different error branches.

### 26.2. Type Conversion During Assignment

DBMSs may perform implicit casts or require an explicit CAST. For example:

~~~sql
v_discount_pct := '10';
~~~

may be accepted or depend on context-specific casting rules, yet you should never rely on arbitrary string-to-number coercion from source data. When writing procedures accepting file/API input, **validate format and domain**, declare proper parameter types, and perform controlled CASTs.

## 27. Variables Do Not Replace Transactions and Concurrency Locks

Suppose two concurrent processes both run:

~~~text
SELECT balance INTO v_balance
v_balance := v_balance - amount
UPDATE accounts SET balance = v_balance
~~~

If two transactions read the same balance and update based on the stale value without a proper concurrency strategy, a **lost update** or corrupted balance can occur. A variable merely holds a value inside the block; **it does not lock rows**.

### 27.1. Prefer Atomic UPDATEs When Appropriate

Some updates can be expressed directly in DML:

~~~sql
UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1
  AND balance >= 100000;
~~~

Afterward, check the **affected row count** using the dialect's mechanism. If 0 rows were updated, either the account does not exist or the balance is insufficient. Decide how to distinguish those cases if business rules require it.

This is generally much easier to reason about than selecting a balance into a variable and writing back a value computed from a stale snapshot.

### 27.2. SELECT ... FOR UPDATE

When you must read multiple columns, compute, and make multi-step decisions, row locking can be used:

~~~sql
SELECT subtotal_vnd, discount_pct, status
INTO STRICT v_subtotal, v_discount_pct, v_status
FROM lab_blocks_invoices
WHERE invoice_id = v_invoice_id
FOR UPDATE;
~~~

That is PostgreSQL syntax inside PL/pgSQL. In SQL Server, MySQL, Oracle, and SQLite, equivalent locking/isolation uses different syntax and rules. Locking is a transaction mechanism, not an inherent property of variable assignment.

### 27.3. Mandatory Step Failures Must Trigger Transaction Handling

If a procedure updates the invoices table and inserts an audit entry, and the audit insert fails, **never proceed to COMMIT by default** when both belong to the same mandatory business operation. Transaction behavior after errors varies by DBMS; local variables and BEGIN...END do not solve atomicity on their own.

## 28. Dynamic SQL and Bind Parameters

Sometimes a table name or filter condition is chosen at runtime. Never build dynamic SQL by concatenating raw user input directly:

~~~text
sql := 'SELECT ... WHERE customer_code = ''' + input + '''';
~~~

That breaks on quotes and introduces **SQL injection** vulnerabilities. Use static parameterized queries whenever possible. When dynamic SQL is truly necessary, use the dialect's parameter-binding mechanism.

### 28.1. PostgreSQL EXECUTE ... USING

~~~sql
DO $$
DECLARE
    v_invoice_id INTEGER := 1002;
    v_subtotal NUMERIC(12,2);
BEGIN
    EXECUTE
        'SELECT subtotal_vnd
         FROM lab_blocks_invoices
         WHERE invoice_id = $1'
    INTO v_subtotal
    USING v_invoice_id;

    RAISE NOTICE 'Subtotal=%', v_subtotal;
END;
$$;
~~~

**USING** passes values as bound parameters rather than interpolating raw values into the query string. Here dynamic SQL is unnecessary since a static query works, but the example illustrates proper binding.

### 28.2. Object Names Are a Separate Case

Value parameters cannot generally substitute directly for **table/column names** in SQL syntax. When dynamic object names are required, PostgreSQL can use **format with %I** to quote identifiers safely alongside **USING** for values. Still, never let user input pick arbitrary table names outside an explicit allowlist.

### 28.3. MySQL, SQL Server, Oracle

- **MySQL:** prepared statements and stored-program restrictions; use parameters or supported value-passing mechanisms rather than concatenating arbitrary input strings.
- **SQL Server:** **sp_executesql** with parameters is the right choice when SQL must be dynamic.
- **Oracle:** **EXECUTE IMMEDIATE ... USING** supports binding values in dynamic SQL in appropriate contexts.
- **SQLite:** bind via host-language APIs; never interpolate user data into SQL strings.

The universal principle is **separating SQL text from data**, even though syntax varies per system.

## 29. Deeper Differences in Scope and Assignment

### 29.1. Where Is Scope Bounded?

| Scenario | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Local variables in procedural block | Yes, block DECLARE | Yes, DECLARE inside BEGIN...END | T-SQL local variables, scoped to batch/proc rather than PL/pgSQL nested blocks | Yes, block DECLARE | No general local variable blocks |
| Nested block creates new local scope | Yes | Yes | Plain BEGIN...END does not create that kind of variable scope | Yes | No equivalent |
| Session variables with @ | Not local syntax | Has @user_variable | @ is local, not a MySQL session user variable | Client bind variables differ from locals | @name can be a bind parameter |
| Procedure parameters | Yes | IN/OUT/INOUT | Yes, OUTPUT | IN/OUT/IN OUT | No equivalent core stored procedures |
| Zero-row SELECT INTO local | Non-STRICT typically sets NULL | May retain old value and raise NOT FOUND | SELECT @v=col retains old value | NO_DATA_FOUND | No local SELECT INTO |

**Crucially:** the **@x** symbol in MySQL, SQL Server, and SQLite **does not mean the same thing**. In MySQL it is typically a session user variable; SQL Server uses `@` for local variables; SQLite can use `@name` as a host-supplied bind parameter.

### 29.2. Default Initialization on Block Entry

PostgreSQL and Oracle use **:=** in declarations; MySQL commonly uses **DEFAULT**; SQL Server allows inline initialization with **DECLARE @x INT = 0**. Default expressions and when they are evaluated follow each system's semantics, especially when calling time functions or reading session state.

### 29.3. OUT/INOUT Is Not the Same as RETURN

A function can return a value via **RETURN**. A procedure can return data via **OUT/INOUT/OUTPUT parameters** depending on the dialect. Some engines also allow procedures to return result sets via SELECT.

Do not design interfaces based solely on keywords: determine **whether you need a single value, multiple rows, output parameters, or just a side effect**, then pick the supported construct.

## 30. Naming Rules and Maintainable Block Structure

A suggested style:

~~~text
p_invoice_id     input parameter
v_status         local variable
v_subtotal       local variable
v_net_amount     local variable
v_affected       DML affected row count
r_invoice        a record/row
invoice_table    clear table alias or identifier
~~~

For a business procedure:

1. **Declare inputs**, protecting types and valid domains.
2. **Declare variables** named for their role, avoiding column-name collisions.
3. **Read exactly one row** by a clear key, using strict/single-row checks where needed.
4. **Check preconditions**, such as `status = NEW`.
5. **Compute values** with explicit types and rounding rules.
6. **Write data set-based**; avoid row-by-row loops when SQL can process the whole set.
7. **Check row counts**, never assuming an error-free UPDATE actually changed rows.
8. **Write audit records** in the appropriate transaction.
9. **Handle exceptions/rollbacks** at the business unit level.
10. **Return results** via RETURN, OUT parameter, or SELECT according to the dialect.

### 30.1. Avoid Overly Long Blocks

If a procedure has dozens of variables and deeply nested IF/LOOP layers, consider extracting calculations or queries into well-defined components. Just avoid splitting arbitrarily in ways that obscure transactions, permissions, or side effects.

### 30.2. Do Not Use Variables to Replace Every CTE

If an SQL query can aggregate directly:

~~~sql
SELECT customer_code, SUM(subtotal_vnd)
FROM lab_blocks_invoices
GROUP BY customer_code;
~~~

do not open a cursor, FETCH rows one by one into variables, and sum them manually just to showcase procedural syntax. Set-based SQL is far more natural for set operations.

## 31. Common Mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Using `DECLARE v INT` at the top of plain PostgreSQL SQL | Local DECLARE belongs to PL/pgSQL blocks, not plain SQL | Use DO/function/procedure in the right context |
| Confusing PL/pgSQL BEGIN with BEGIN TRANSACTION | Same keyword, two distinct roles | Separate procedural blocks from transactions |
| Confusing PL/pgSQL SELECT INTO with table-creating SELECT INTO | Different context/dialect | Distinguish variable SELECT INTO vs. CREATE TABLE AS |
| Using non-STRICT SELECT INTO expecting an error on zero rows | PostgreSQL sets variables to NULL by default | Use STRICT or check FOUND |
| Using multi-row non-STRICT SELECT INTO and trusting the chosen row | No guaranteed ORDER BY | Use unique keys, STRICT, explicit criteria |
| Checking FOUND several statements later | FOUND may already have been overwritten | Check immediately after the target statement |
| Forgetting GET DIAGNOSTICS ROW_COUNT | Unknown whether UPDATE affected any rows | Read row count and handle 0 or <> 1 |
| Declaring variables with the same names as columns | Ambiguity or wrong column comparison | Use p_/v_ prefixes, aliases, and column qualification |
| Thinking local variables persist across CALLs | Scope lasts only for one execution | Persist durable state in tables |
| Treating NULL as 0 | Corrupts arithmetic logic | Apply IS NULL / COALESCE according to rules |
| Placing MySQL DECLARE after SET/SELECT | Violates block declaration ordering | Move DECLARE to the top of the block |
| Passing DELIMITER in JDBC SQL to the server | DELIMITER is a client-side command | Use only in supporting CLIs |
| Using MySQL @session_variable instead of local variables | State can leak across connection pools | Use local DECLARE when appropriate |
| Assuming MySQL SELECT INTO zero rows always assigns NULL | Variables may retain prior values | Initialize explicitly and handle NOT FOUND |
| MySQL cursor NOT FOUND handler triggered by another SELECT INTO | Handler shares the same block scope | Design block/handler scopes cleanly |
| Using SQL Server @variable after GO | GO ends the batch | Keep in the same batch or redeclare |
| Expecting SQL Server BEGIN...END to shadow variables | Does not scope locals like PL/pgSQL | Do not redeclare the same name |
| Assuming SQL Server SELECT @v=col assigns NULL on zero rows | Actually retains previous value | Use SET with scalar subquery or check row count |
| Interpreting SQL Server SELECT ... INTO as variable assignment | Creates a new table | Use SELECT @v = col |
| Overwriting SQL Server @@ROWCOUNT before reading it | Intervening statement resets it | Capture immediately after DML |
| Leaving Oracle SELECT INTO zero rows unhandled | Raises NO_DATA_FOUND | Catch the exception or redesign the query |
| Expecting Oracle SELECT INTO multi-row to take the first row | Raises TOO_MANY_ROWS | Filter by key and match the right grain |
| DBMS_OUTPUT not appearing | Client has not enabled/fetched output | Configure client output appropriately |
| Writing SQLite DECLARE/SET like SQL Server | SQLite lacks equivalent general procedural blocks | Use bind params, CTEs, or host code |
| Confusing SQLite @name with MySQL session variables | `@name` is a bind parameter syntax | Bind values through the API |
| Relying on variable assignment to prevent lost updates | Variables do not acquire locks | Use atomic DML, transactions, or locks |
| Concatenating raw input into dynamic SQL | SQL injection and quoting bugs | Use prepared/bound values |
| Catching all exceptions and then COMMITting | Can persist partial business state | Enforce a clear rollback policy |

## 32. Practice Exercises

PostgreSQL exercises use the **lab_blocks_invoices** and **lab_blocks_audit** temporary tables from Section 5. Dialect-specific exercises assume an equivalent schema on the respective DBMS; do not paste MySQL/Oracle/SQL Server scripts verbatim into PostgreSQL since their syntax is incompatible.

1. Create both temporary tables and load the sample data. Verify invoice 1001 has subtotal 120000, discount 10%, and status NEW.
2. Write a DO block declaring **v_invoice_id = 1002**, SELECT subtotal/discount into variables, calculate net amount 50000, and emit RAISE NOTICE.
3. Write a DO block updating invoice 1002 from NEW to APPROVED, recording `net_amount_vnd` and an audit entry similar to Section 6.
4. Write `SELECT INTO STRICT` for `invoice_id = 9999` and observe `NO_DATA_FOUND`. Wrap it in an `EXCEPTION` block to handle the error intentionally.
5. Remove `STRICT`, run `SELECT INTO` for a nonexistent `invoice_id`, and inspect **FOUND** and the variable's value after the SELECT.
6. Write a non-STRICT `SELECT INTO` filtering only `status = 'NEW'` while multiple orders exist. Why must you never rely on an arbitrary row?
7. Use **%TYPE** for subtotal and **%ROWTYPE** for an entire invoice row, reading invoice 1001.
8. Use a `RECORD` variable to fetch `invoice_id` and a `computed_net` expression, then access both fields on the record.
9. Create an inner block declaring **v_message** with the same name as an outer variable. Observe its values inside and after the block.
10. Declare `v_amount NUMERIC` without a `DEFAULT`. Evaluate `v_amount * 2` and explain why the result is NULL.
11. Write an `IF/ELSIF/ELSE` classifying total amounts into `SMALL`, `MEDIUM`, and `LARGE` using consistent thresholds.
12. Write a `FOR` loop summing 1 through 10; then propose how to use SQL `SUM` if the numbers reside in a table.
13. During an invoice `UPDATE`, use `GET DIAGNOSTICS` to read the affected row count; handle the 0-row case.
14. Write function `lab_net_amount(p_subtotal, p_discount_pct)` using `RETURN` instead of `RAISE NOTICE`. Execute it with `(120000, 10)` and `(50000, 0)`.
15. Explain why a pure calculation function can be `IMMUTABLE`, whereas a function reading a mutable invoices table should not carry that label.
16. Write a procedure that only emits `RAISE NOTICE` for an `invoice_id` passed as a parameter, and invoke it with `CALL`.
17. Compare the `BEGIN` of a `DO` block with `BEGIN; ... COMMIT;` of an SQL transaction.
18. Write an exception block catching `unique_violation` when trying to insert invoice 1001 again. Why should you avoid catching every `UNIQUE` violation indiscriminately?
19. Write a MySQL procedure with `DECLARE` at the top, `SELECT ... INTO`, `SET v_net`, and `UPDATE`.
20. Explain why **DELIMITER //** cannot be sent directly as SQL through JDBC.
21. Compare MySQL local `v_total` with session `@total`. What can happen when an application reuses connections?
22. In MySQL, handle a zero-row `SELECT INTO`. Why might the local variable retain its previous value?
23. Write T-SQL `DECLARE @subtotal/@discount/@net` and `SET` to compute `108000`. Does SQL Server require `BEGIN...END` for this snippet?
24. On SQL Server, compare `SET @x = (SELECT ...)` and `SELECT @x = col FROM ...` when zero rows match.
25. Explain why `GO` makes a SQL Server `@variable` declared in an earlier batch unavailable.
26. Write a SQL Server `UPDATE` and save `@@ROWCOUNT` immediately afterward; explain the risk of putting `PRINT` before reading it.
27. Write a SQL Server procedure with an `OUTPUT` parameter returning the net amount.
28. Write an Oracle PL/SQL block using `DECLARE`, `:=`, `SELECT INTO`, and `DBMS_OUTPUT`, including a `NO_DATA_FOUND` handler.
29. Compare Oracle `SQL%ROWCOUNT` with SQL Server `@@ROWCOUNT` and PostgreSQL `GET DIAGNOSTICS ROW_COUNT`.
30. On SQLite, compute net amount via `SELECT` with placeholders or a `params` CTE without `DECLARE`.
31. Write an SQLite trigger preventing negative subtotals; explain why `BEGIN...END` in a trigger does not mean SQLite supports general local variables.
32. Describe how to prevent lost updates when two transactions concurrently read `balance` into a variable and write it back.
33. Write PostgreSQL `EXECUTE ... USING` binding `invoice_id`, and explain why raw input must not be concatenated into dynamic SQL.
34. Given a procedure snippet where a column `status` and variable `status` collide, rewrite it using a table alias, `p_`, and `v_`.
35. Choose one real-world case that needs local variables and one case that is shorter with set-based SQL; justify your choices.

### Self-Check Questions

**Question 1.** In PostgreSQL, can `DECLARE v_amount NUMERIC;` be run directly as a normal SQL statement from any client?

**Answer:** **No.** That is a variable declaration inside a **PL/pgSQL** block, function, or procedure. Plain declarative SQL does not support local variables with that syntax.

**Question 2.** Does `BEGIN...END` of a PL/pgSQL block automatically open a new transaction like SQL `BEGIN;`?

**Answer:** **No.** `BEGIN...END` is block structure; transaction boundaries are a separate mechanism.

**Question 3.** Does non-STRICT PostgreSQL `SELECT INTO` with 0 rows preserve the variable's previous value?

**Answer:** **No.** Target variables are set to NULL, and `FOUND = FALSE`.

**Question 4.** How does `SELECT INTO STRICT` behave with 0 or more than one row?

**Answer:** **0 rows → NO_DATA_FOUND**, **multiple rows → TOO_MANY_ROWS** in PL/pgSQL.

**Question 5.** Is `SELECT INTO` in SQL Server the syntax for assigning to variable `@amount`?

**Answer:** **No.** `SELECT ... INTO` normally creates a new table. Assign variables with `SET @amount = ...` or `SELECT @amount = column`.

**Question 6.** Can MySQL local `DECLARE` appear after an `UPDATE` inside the same block?

**Answer:** **No.** `DECLARE` statements must appear in the declaration section at the top of the block per MySQL ordering rules.

**Question 7.** Does MySQL `@count` have the same lifecycle as `v_count` declared inside a stored procedure?

**Answer:** **No.** `@count` is a user-defined session variable; local `v_count` belongs to block scope.

**Question 8.** In SQL Server, after `DECLARE @x` and `GO`, can the next batch still use `@x`?

**Answer:** **No.** `GO` terminates the batch on the client; local variables lose scope in the next batch.

**Question 9.** Does Oracle `SELECT INTO` with no matching row default the variable to NULL and continue?

**Answer:** **No.** PL/SQL raises **NO_DATA_FOUND**, which must be handled appropriately.

**Question 10.** Does SQLite support procedural `DECLARE/SET` local variables like SQL Server?

**Answer:** **No** in core SQL. Use bind parameters, CTEs, or application logic.

**Question 11.** Does using variable `v_balance` automatically prevent two transactions from overwriting each other's updates?

**Answer:** **No.** Atomic DML, appropriate locking/isolation levels, and transaction policies are required.

**Question 12.** When dynamic SQL is necessary, should raw input values be concatenated directly into the query string?

**Answer:** **No.** Use prepared/bound parameters; in PostgreSQL PL/pgSQL use **EXECUTE ... USING**.

## 33. Core Takeaways

**Command blocks, local variables, and assignment belong to each DBMS's procedural language**, not a single unified SQL syntax across all databases.

For **PostgreSQL PL/pgSQL**, remember:

~~~text
DO $$                  -- Run an anonymous block
DECLARE                -- Declare local variables
    v_x INTEGER := 0;
BEGIN                  -- Start PL/pgSQL statements
    v_x := v_x + 1;    -- Assignment
    SELECT col INTO v_x FROM ...;
END;
$$;
~~~

In MySQL, `DECLARE` belongs at the top of a stored program's **BEGIN...END**, and **SET** is usually the clearest assignment. In SQL Server, local variables use **@**, are assigned with **SET @v** or **SELECT @v = col**, are scoped to the batch/procedure, and **GO** is handled by the client. In Oracle PL/SQL, use **DECLARE/BEGIN/EXCEPTION/END**, **:=**, and `SELECT INTO` requiring exactly one row. In SQLite, rely on **bind parameters and CTEs**, without assuming equivalent stored-program variables.

**Distinguishing SELECT INTO by context** is essential: it assigns variables in PL/pgSQL, MySQL, and Oracle, but creates tables in T-SQL and plain PostgreSQL SQL. You also need to know the differences when queries return **0 rows or multiple rows**.

Finally, local variables **never replace transactions, unique constraints, concurrency locks, or row-count checks**. Name variables clearly, qualify table columns, handle NULLs and errors within proper scope, prefer set-based SQL when appropriate, and bind parameters safely instead of concatenating raw data into dynamic SQL.
