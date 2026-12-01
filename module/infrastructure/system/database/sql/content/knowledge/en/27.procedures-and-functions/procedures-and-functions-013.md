# Creating, Altering, Dropping, and Testing Routines Across Dialects

In a sales system, the same discounted-amount formula may be used by APIs, data import jobs, and reports. Another workflow needs to **approve an invoice**, transition its status, update the payable amount, and write an audit entry. Many SQL database engines allow packaging this logic into named **routines**: typically **functions** or **stored procedures**.

However, a routine's lifecycle does not end at its `CREATE` statement. When formulas change, developers must know whether to use **`CREATE OR REPLACE`**, **`ALTER`**, or **`DROP` followed by `CREATE`**; when dropping routines, they must understand **parameter signatures** and dependent objects; when testing, they must verify **return values, table state, error paths, privileges, and transactions**.

This lesson **"Creating, Altering, Dropping, and Testing Routines Across Dialects"** belongs to the **Procedures and Functions** chapter of the **Database SQL** module. Primary practice uses **PostgreSQL 15+**, alongside standalone examples for **MySQL 8.0, SQL Server, Oracle Database, and SQLite**.

> **Practice note:** The `CREATE TABLE/SCHEMA/FUNCTION/PROCEDURE` statements below target a **learning database**. They alter schema objects and must never be run in production. Cleanup steps appear near the end; avoid `DROP ... CASCADE` without inspecting dependencies first.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **functions**, **procedures**, and **triggers** along with how each is invoked.
2. Create and invoke PostgreSQL functions using **`CREATE FUNCTION`** and `SELECT`.
3. Replace function bodies via **`CREATE OR REPLACE FUNCTION`** when parameter signatures and return types are compatible.
4. Understand **signatures**, **overloading**, **default parameters**, and dropping routines accurately.
5. Create PostgreSQL procedures, invoke them via `CALL`, and verify DML/audit effects.
6. Test happy paths, boundaries, `NULL` inputs, invalid inputs, missing rows, repeated calls, and rollbacks.
7. Use `ALTER` to modify routine attributes while recognizing the limits of `ALTER`.
8. Inspect metadata, dependencies, and `EXECUTE` privileges; understand `SECURITY INVOKER`/`DEFINER`.
9. Compare creating, modifying, and dropping routines across MySQL, SQL Server, and Oracle.
10. Understand why SQLite lacks an equivalent core SQL `CREATE PROCEDURE` and uses host-registered UDFs instead.
11. Design routine migrations that do not break application contracts.

## 2. Functions and Procedures Are Two Routine Kinds

A **routine** is a named unit of logic with a calling interface. In SQL engines, the main kinds are:

| Kind | Typical role | PostgreSQL usage |
| --- | --- | --- |
| **Scalar function** | Accepts arguments and returns one value usable in expressions | `SELECT schema.function(...)` |
| **Set-returning / table function** | Returns a set of rows to a query | `SELECT ... FROM schema.function(...)` |
| **Stored procedure** | Executes a multi-step workflow, often modifying tables | `CALL schema.procedure(...)` |
| **Trigger function / trigger** | Fires automatically on table DML events | Invoked by the database, not a substitute for general procedures |

A pure calculation function looks like:

~~~text
net_amount(subtotal, discount_percent)
    → amount after discount
~~~

A procedure with side effects looks like:

~~~text
approve_invoice(invoice_id)
    → read invoice status
    → compute amount via net_amount
    → update invoice table
    → insert audit row
~~~

**Never assume functions are pure on every DBMS or that every procedure commits automatically.** Data access, result sets, and transaction management depend on the RDBMS, routine language, and call context.

### 2.1. Four Workstreams in a Routine Lifecycle

~~~text
    Design contract
            |
            v
    CREATE routine
            |
            v
    Call and test
            |
            v
    REPLACE / ALTER
            |
            v
    Regression tests
            |
            v
    Deploy migration
            |
            v
    Deprecate and DROP
~~~

**`CREATE`/`ALTER`/`DROP`** are DDL statements managing code stored in the database; **`SELECT`/`CALL`/`EXEC`** execute the routine.

## 3. Quick Cross-Dialect Syntax Comparison

| DBMS | Create function | Create procedure | Modify routine body | Drop routine | Invoke procedure |
| --- | --- | --- | --- | --- | --- |
| **PostgreSQL** | `CREATE FUNCTION` | `CREATE PROCEDURE` | `CREATE OR REPLACE` when compatible | `DROP FUNCTION` / `DROP PROCEDURE`, mind signature | `CALL` |
| **MySQL 8.0** | `CREATE FUNCTION` | `CREATE PROCEDURE` | Usually `DROP` then `CREATE`; `ALTER` modifies supported attributes only | `DROP FUNCTION` / `DROP PROCEDURE` | `CALL` |
| **SQL Server** | `CREATE FUNCTION` | `CREATE PROCEDURE` | `ALTER` or `CREATE OR ALTER` on supported versions | `DROP FUNCTION` / `DROP PROCEDURE` | `EXEC`/`EXECUTE` |
| **Oracle** | `CREATE OR REPLACE FUNCTION` | `CREATE OR REPLACE PROCEDURE` | `CREATE OR REPLACE`, including package bodies when used | `DROP FUNCTION` / `DROP PROCEDURE` | PL/SQL call or `CALL` where appropriate |
| **SQLite core** | No equivalent stored `CREATE FUNCTION` in core SQL | No native `CREATE PROCEDURE` | Register/update UDFs via host API or extensions | No equivalent core SQL `DROP` routine | No native procedure `CALL` |

Keywords like **`OR REPLACE`**, **`ALTER`**, **`CALL`**, and even **`FUNCTION`** do not share identical syntax or capabilities across engines. Directives such as MySQL's **`DELIMITER`** and SQL Server's **`GO`** are client tool directives, not standard server SQL.

## 4. Example Design: Amount-Calculation Function and Invoice-Approval Procedure

The function takes **subtotal amount** and **discount percentage**:

\[
\operatorname{net}(s,d)
=\operatorname{round}\left(s\left(1-\frac{d}{100}\right),2\right).
\]

Rules:

- **`subtotal`** must be non-negative.
- **`discount_pct`** lies in the range **0–100**.
- Returns a **`NUMERIC`** rounded to two decimal places.
- On `NULL` input, this lesson's PostgreSQL function policy is to **return `NULL`**.
- Out-of-range inputs cause the function to **raise an error**, never silently clamping to 0.

Procedure **`approve_invoice(invoice_id)`**:

1. Look up the invoice by primary key.
2. Accept only **`NEW`** invoices.
3. Compute net amount via the function.
4. `UPDATE` the invoice to **`APPROVED`**.
5. Assert exactly one row was updated.
6. Insert one audit row in the same transaction.

Later we also update the procedure so repeated calls on an already-`APPROVED` invoice **do not emit duplicate audit rows**.

## 5. PostgreSQL: Preparing an Isolated Schema

To persist routines across multiple invocations and demonstrate dependencies, this section uses a regular **schema and tables** in a learning database rather than `TEMP` tables.

~~~sql
CREATE SCHEMA lab347;

CREATE TABLE lab347.invoices (
    invoice_id      INTEGER PRIMARY KEY,
    customer_code   TEXT NOT NULL,
    subtotal_vnd    NUMERIC(14,2) NOT NULL
        CHECK (subtotal_vnd >= 0),
    discount_pct    NUMERIC(5,2) NOT NULL
        CHECK (discount_pct BETWEEN 0 AND 100),
    net_amount_vnd  NUMERIC(14,2),
    status          TEXT NOT NULL
        CHECK (status IN ('NEW', 'APPROVED', 'CANCELLED'))
);

CREATE TABLE lab347.invoice_audit (
    audit_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    invoice_id   INTEGER NOT NULL
        REFERENCES lab347.invoices(invoice_id),
    action_name  TEXT NOT NULL,
    amount_vnd   NUMERIC(14,2),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

INSERT INTO lab347.invoices
    (invoice_id, customer_code, subtotal_vnd,
     discount_pct, net_amount_vnd, status)
VALUES
    (1001, 'C-001', 120000, 10, NULL, 'NEW'),
    (1002, 'C-002',  50000,  0, NULL, 'NEW'),
    (1003, 'C-003',  80000,  5, NULL, 'CANCELLED'),
    (1004, 'C-004', 200000, 15, 170000, 'APPROVED');
~~~

Verify:

~~~sql
SELECT
    invoice_id,
    subtotal_vnd,
    discount_pct,
    net_amount_vnd,
    status
FROM lab347.invoices
ORDER BY invoice_id;
~~~

| invoice_id | subtotal_vnd | discount_pct | net_amount_vnd | status |
| ---: | ---: | ---: | ---: | --- |
| 1001 | 120000 | 10 | NULL | NEW |
| 1002 | 50000 | 0 | NULL | NEW |
| 1003 | 80000 | 5 | NULL | CANCELLED |
| 1004 | 200000 | 15 | 170000 | APPROVED |

**Do not execute `CREATE SCHEMA lab347` if that schema already holds other data.** Use a clean sandbox database or rename the schema consistently throughout. Only drop these tables once certain they belong solely to this practice exercise.

## 6. PostgreSQL: First `CREATE FUNCTION`

Create a scalar function using **`LANGUAGE SQL`**:

~~~sql
CREATE FUNCTION lab347.net_amount(
    p_subtotal NUMERIC,
    p_discount_pct NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
RETURNS NULL ON NULL INPUT
AS $$
    SELECT ROUND(
        p_subtotal * (1 - p_discount_pct / 100),
        2
    );
$$;
~~~

Breakdown of each clause:

- **`lab347.net_amount`**: schema-qualified name, avoiding reliance on `search_path`.
- **`p_subtotal`**, **`p_discount_pct`**: input parameters.
- **`RETURNS NUMERIC`**: return-type contract.
- **`LANGUAGE SQL`**: function body written as SQL.
- **`IMMUTABLE`**: declares identical inputs always yield identical outputs; appropriate for pure math, inappropriate for routines reading mutable tables or current timestamps.
- **`RETURNS NULL ON NULL INPUT`**: also written **`STRICT`**, returns `NULL` automatically if any input is `NULL` without executing the body.
- **`$$ ... $$`**: dollar-quoting for the routine body, distinct from any transaction statement.

Call the function with `SELECT`:

~~~sql
SELECT
    lab347.net_amount(120000, 10) AS a,
    lab347.net_amount(50000, 0) AS b,
    lab347.net_amount(50000, 100) AS c;
~~~

Results are **108000**, **50000**, and **0**.

It works directly over table columns too:

~~~sql
SELECT
    invoice_id,
    subtotal_vnd,
    discount_pct,
    lab347.net_amount(subtotal_vnd, discount_pct)
        AS expected_net_vnd
FROM lab347.invoices
ORDER BY invoice_id;
~~~

That is a major benefit of functions: multiple queries reuse one named formula consistently.

### 6.1. Version 1 Lacks Validation

~~~sql
SELECT lab347.net_amount(100000, 120);
~~~

Pure arithmetic returns a negative number because a 120% discount is never rejected. Business rules restrict discounts to 0–100. Next we **replace the body** without changing the signature.

## 7. PostgreSQL: `CREATE OR REPLACE FUNCTION`

~~~sql
CREATE OR REPLACE FUNCTION lab347.net_amount(
    p_subtotal NUMERIC,
    p_discount_pct NUMERIC
)
RETURNS NUMERIC
LANGUAGE plpgsql
IMMUTABLE
STRICT
AS $$
BEGIN
    IF p_subtotal < 0 THEN
        RAISE EXCEPTION
            'Subtotal must be nonnegative: %', p_subtotal
            USING ERRCODE = '22023';
    END IF;

    IF p_discount_pct < 0 OR p_discount_pct > 100 THEN
        RAISE EXCEPTION
            'Discount must be from 0 to 100: %',
            p_discount_pct
            USING ERRCODE = '22023';
    END IF;

    RETURN ROUND(
        p_subtotal * (1 - p_discount_pct / 100),
        2
    );
END;
$$;
~~~

Updated definition:

- Still accepts **`(NUMERIC, NUMERIC)`** and returns **`NUMERIC`**.
- Body switched to **`PL/pgSQL`** to use `IF`, `RAISE EXCEPTION`, and `RETURN`.
- **`STRICT`** preserves the `NULL`-input contract.
- **`22023`** is the SQLSTATE for **`invalid_parameter_value`**, signaling out-of-range inputs explicitly.
- `(120000, 10)` still evaluates to `108000`.

### 7.1. Why Is REPLACE Usually Better Than DROP/CREATE?

For compatible changes, `CREATE OR REPLACE` preserves the existing database object along with ownership and granted privileges. Dropping and recreating:

- Revokes `EXECUTE` privileges that must then be re-granted.
- Can break dependent views, constraints, or routines.
- Creates a window where the routine is missing if deployment is non-atomic.
- Replaces the internal object OID referenced by the catalog.

**Even so, `CREATE OR REPLACE` does not guarantee semantic changes won't break callers.** Discount 120 now raises an error instead of returning a negative number—that is a behavioral contract change requiring regression tests.

### 7.2. Do Not Arbitrarily Change `RETURNS`

In PostgreSQL, **`CREATE OR REPLACE FUNCTION` refuses to change the return type** of an existing function (such as switching `RETURNS NUMERIC` to `RETURNS TEXT`). That constitutes an interface change.

To return JSON, `TEXT`, or a different record shape, follow a safe migration path:

1. Create a newly named routine or **`v2` version**.
2. Migrate callers.
3. Verify dependencies and grants.
4. Drop the legacy routine only after all consumers have moved off it.

**Changing parameter names/types/order or switching between function and procedure must be managed as API changes**, not casual body edits.

## 8. Signatures and Function Overloading in PostgreSQL

The **signature** distinguishes routines in the catalog. PostgreSQL supports **overloading**: multiple functions sharing the same name with different **input parameter counts or types**.

Currently defined:

~~~text
lab347.net_amount(NUMERIC, NUMERIC)
~~~

Create an overload taking only subtotal and assuming zero discount:

~~~sql
CREATE FUNCTION lab347.net_amount(
    p_subtotal NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
STRICT
AS $$
    SELECT lab347.net_amount(p_subtotal, 0::NUMERIC);
$$;
~~~

Test both:

~~~sql
SELECT
    lab347.net_amount(50000::NUMERIC) AS no_discount,
    lab347.net_amount(50000::NUMERIC, 10::NUMERIC) AS discounted;
~~~

Results are **50000** and **45000**. Both functions share the same name yet are **distinct objects**.

### 8.1. `DROP` Must Specify the Exact Signature

~~~sql
-- Syntax illustration; do not execute mid-lesson yet:
DROP FUNCTION lab347.net_amount(NUMERIC);
DROP FUNCTION lab347.net_amount(NUMERIC, NUMERIC);
~~~

The first drops the **one-argument overload**, while the second drops the **two-argument overload**. The argument type list is crucial; supplying only the name is ambiguous when overloads exist.

### 8.2. Parameter Names and Named Arguments

PostgreSQL callers can invoke with named notation:

~~~sql
SELECT lab347.net_amount(
    p_subtotal => 120000,
    p_discount_pct => 10
);
~~~

Parameter names alone do not create a separate overload when argument count and types match. However, **renaming public parameters** breaks callers passing **named arguments**, and PostgreSQL restricts renaming input parameters via `CREATE OR REPLACE`.

### 8.3. `DEFAULT` and Overloading

Default parameter values can make multiple overloads ambiguous for the same call site. Avoid building piles of overloads mixing types and defaults loosely. Use **explicit schema qualification**, explicit type casts, and test both positional and named calls used by clients.

## 9. PostgreSQL: `CREATE PROCEDURE` for Approving Invoices

Create a procedure calling **`lab347.net_amount`**:

~~~sql
CREATE PROCEDURE lab347.approve_invoice(
    IN p_invoice_id INTEGER
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_subtotal NUMERIC(14,2);
    v_discount NUMERIC(5,2);
    v_status TEXT;
    v_net NUMERIC(14,2);
    v_rows BIGINT;
BEGIN
    SELECT
        i.subtotal_vnd,
        i.discount_pct,
        i.status
    INTO STRICT
        v_subtotal,
        v_discount,
        v_status
    FROM lab347.invoices AS i
    WHERE i.invoice_id = p_invoice_id
    FOR UPDATE;

    IF v_status <> 'NEW' THEN
        RAISE EXCEPTION
            'Invoice % has status %, expected NEW',
            p_invoice_id, v_status;
    END IF;

    v_net := lab347.net_amount(v_subtotal, v_discount);

    UPDATE lab347.invoices AS i
    SET
        net_amount_vnd = v_net,
        status = 'APPROVED'
    WHERE i.invoice_id = p_invoice_id
      AND i.status = 'NEW';

    GET DIAGNOSTICS v_rows = ROW_COUNT;

    IF v_rows <> 1 THEN
        RAISE EXCEPTION
            'Expected one invoice update; got %', v_rows;
    END IF;

    INSERT INTO lab347.invoice_audit
        (invoice_id, action_name, amount_vnd)
    VALUES
        (p_invoice_id, 'APPROVE', v_net);
END;
$$;
~~~

Key components:

1. **`IN p_invoice_id INTEGER`** defines the input parameter.
2. **`SELECT INTO STRICT`** requires exactly one row; zero rows raises `NO_DATA_FOUND`.
3. **`FOR UPDATE`** locks the target row within the active PostgreSQL transaction.
4. **`IF`** enforces valid state transitions.
5. **Calls the function** to apply the shared formula.
6. **`UPDATE`** plus **`GET DIAGNOSTICS ROW_COUNT`** verifies exactly one row changed.
7. **`INSERT` audit** records the trail within the same transaction.

### 9.1. Invoking via `CALL`

~~~sql
CALL lab347.approve_invoice(1001);
~~~

Functions are invoked with `SELECT`; PostgreSQL procedures are invoked with **`CALL`**. Never invoke a procedure with `SELECT`.

### 9.2. `BEGIN...END` Is Not `BEGIN TRANSACTION`

In PL/pgSQL, `BEGIN...END` opens a **procedural block**, never a standalone transaction. This procedure **does not commit itself**, leaving `COMMIT`/`ROLLBACK` to the caller. PostgreSQL restricts transaction control inside procedures/`DO` blocks depending on `CALL`/`DO` nesting and context—never assume any procedure can commit inside an explicit caller transaction.

### 9.3. Why Check `ROW_COUNT`?

A syntactically valid `UPDATE` can match **0 rows** without raising an SQL error. For an operation meant to "approve exactly one invoice," affecting 0 or multiple rows indicates a bug or concurrency conflict. Seeing `UPDATE` complete without error **never proves a row was actually updated**.

## 10. Writing a Function Test Matrix

Tests require explicit **inputs**, **expected outputs**, and **verification assertions**.

| Case | subtotal | discount_pct | Expected | Type |
| --- | ---: | ---: | --- | --- |
| F01 | 120000 | 10 | 108000 | Normal |
| F02 | 50000 | 0 | 50000 | No discount |
| F03 | 50000 | 100 | 0 | Full discount |
| F04 | 0 | 10 | 0 | Lower boundary |
| F05 | 1000.01 | 0 | 1000.01 | Fractional cents |
| F06 | NULL | 10 | NULL | `NULL` input |
| F07 | 120000 | NULL | NULL | `NULL` input |
| F08 | -1 | 5 | Error 22023 | Negative subtotal |
| F09 | 100000 | -1 | Error 22023 | Negative discount |
| F10 | 100000 | 101 | Error 22023 | Discount > 100 |

### 10.1. Querying Expected Values

~~~sql
SELECT
    lab347.net_amount(120000, 10) AS f01,
    lab347.net_amount(50000, 0) AS f02,
    lab347.net_amount(50000, 100) AS f03,
    lab347.net_amount(0, 10) AS f04,
    lab347.net_amount(1000.01, 0) AS f05;
~~~

Outputs in order: **108000, 50000, 0, 0, 1000.01**.

### 10.2. Assertions Inside a `DO` Block

~~~sql
DO $$
BEGIN
    IF lab347.net_amount(120000, 10)
       IS DISTINCT FROM 108000::NUMERIC THEN
        RAISE EXCEPTION 'F01 failed';
    END IF;

    IF lab347.net_amount(50000, 100)
       IS DISTINCT FROM 0::NUMERIC THEN
        RAISE EXCEPTION 'F03 failed';
    END IF;

    IF lab347.net_amount(NULL::NUMERIC, 10::NUMERIC)
       IS NOT NULL THEN
        RAISE EXCEPTION 'F06 failed';
    END IF;

    RAISE NOTICE 'Function cases passed';
END;
$$;
~~~

**`IS DISTINCT FROM`** compares values safely even when `NULL`s appear, avoiding `UNKNOWN` outcomes from `=`.

### 10.3. Verifying Rejection of Invalid Inputs

~~~sql
DO $$
BEGIN
    BEGIN
        PERFORM lab347.net_amount(100000, 101);

        -- If the call fails to raise, the test must fail.
        RAISE EXCEPTION 'F10 failed: expected invalid input error';
    EXCEPTION
        WHEN SQLSTATE '22023' THEN
            RAISE NOTICE 'F10 passed: invalid discount rejected';
    END;
END;
$$;
~~~

**Never use `WHEN OTHERS` to pass every possible exception.** A missing privilege error, nonexistent function error, or unrelated bug is not proof that input validation works.

**These SQL test blocks illustrate SQL-level routine testing**, not an external QA pipeline step.

## 11. Testing Procedures With Side Effects

Procedure tests must inspect **both target tables and audit tables**, then clean up changes.

### 11.1. Happy Path Inside a Transaction

~~~sql
BEGIN;

CALL lab347.approve_invoice(1001);

SELECT invoice_id, status, net_amount_vnd
FROM lab347.invoices
WHERE invoice_id = 1001;

SELECT invoice_id, action_name, amount_vnd
FROM lab347.invoice_audit
WHERE invoice_id = 1001;

ROLLBACK;
~~~

Inside the transaction, invoice 1001 becomes **`APPROVED`**, net = **`108000`**, and **one audit row `APPROVE`/`108000`** exists. After `ROLLBACK`, uncommitted test mutations vanish and invoice 1001 reverts to `NEW`.

### 11.2. Assertions on State and Row Counts

~~~sql
BEGIN;

CALL lab347.approve_invoice(1001);

DO $$
DECLARE
    v_status TEXT;
    v_net NUMERIC;
    v_audit_count BIGINT;
BEGIN
    SELECT status, net_amount_vnd
    INTO STRICT v_status, v_net
    FROM lab347.invoices
    WHERE invoice_id = 1001;

    SELECT COUNT(*)
    INTO v_audit_count
    FROM lab347.invoice_audit
    WHERE invoice_id = 1001
      AND action_name = 'APPROVE'
      AND amount_vnd = 108000;

    IF v_status IS DISTINCT FROM 'APPROVED'
       OR v_net IS DISTINCT FROM 108000::NUMERIC
       OR v_audit_count <> 1 THEN
        RAISE EXCEPTION 'Procedure assertion failed';
    END IF;

    RAISE NOTICE 'Procedure happy path passed';
END;
$$;

ROLLBACK;
~~~

### 11.3. Do Not Assert Contiguous `IDENTITY` Values

PostgreSQL sequences/identities **do not roll back alongside table rows**. After one `INSERT` followed by `ROLLBACK`, the next `audit_id` may skip numbers. Never assert `audit_id = 1, 2, 3`; assert on `invoice_id`, `action_name`, and business payloads instead.

## 12. Testing Procedure Error Paths

| Case | Input | Expected |
| --- | --- | --- |
| P01 | 1001, NEW | Approved, net 108000, one audit row |
| P02 | 1002, NEW | Approved, net 50000, one audit row |
| P03 | 1003, CANCELLED | Raises error, no audit row added |
| P04 | 1004, APPROVED | V1 raises error |
| P05 | 9999, missing | `NO_DATA_FOUND` from `SELECT INTO STRICT` |
| P06 | Calling twice on same invoice | V1 rejects the second call |

### 12.1. Testing Errors With PostgreSQL Savepoints

~~~sql
BEGIN;
SAVEPOINT before_expected_error;

-- Intentional error: invoice is CANCELLED.
CALL lab347.approve_invoice(1003);

-- Must recover the aborted transaction after the error.
ROLLBACK TO SAVEPOINT before_expected_error;

SELECT status, net_amount_vnd
FROM lab347.invoices
WHERE invoice_id = 1003;

SELECT COUNT(*) AS audit_count
FROM lab347.invoice_audit
WHERE invoice_id = 1003;

ROLLBACK;
~~~

Invoice 1003 stays **`CANCELLED`** with `NULL` net and `audit_count = 0`. Because PostgreSQL marks an explicit transaction **aborted** after an unhandled error, you cannot run further `SELECT` statements before **`ROLLBACK TO SAVEPOINT`** or full rollback.

Some SQL GUI scripts abort execution on error; in those tools, execute `ROLLBACK TO SAVEPOINT` **manually on the same connection** before running the verification queries.

### 12.2. Testing Missing Invoice

~~~sql
BEGIN;
SAVEPOINT before_missing_invoice;

-- Intentionally triggers NO_DATA_FOUND.
CALL lab347.approve_invoice(9999);

ROLLBACK TO SAVEPOINT before_missing_invoice;

SELECT COUNT(*) AS count_after_error
FROM lab347.invoices
WHERE invoice_id = 9999;

ROLLBACK;
~~~

Count is 0. The procedure never fabricates a row for a nonexistent key.

### 12.3. Never Test External Side Effects Against Production

Procedures may emit events, make HTTP requests, write external logs, or touch non-transactional resources. **Rolling back SQL tables never unsends emails or reverses external API calls.** Test side-effecting routines using sandboxes, mocks, idempotency keys, and isolated environments.

## 13. Updating a Procedure With `CREATE OR REPLACE`

New business rule: re-approving an already **`APPROVED`** invoice must be a **no-op** emitting no duplicate audit row, while `CANCELLED` invoices remain rejected.

~~~sql
CREATE OR REPLACE PROCEDURE lab347.approve_invoice(
    IN p_invoice_id INTEGER
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_subtotal NUMERIC(14,2);
    v_discount NUMERIC(5,2);
    v_status TEXT;
    v_net NUMERIC(14,2);
    v_rows BIGINT;
BEGIN
    SELECT i.subtotal_vnd, i.discount_pct, i.status
    INTO STRICT v_subtotal, v_discount, v_status
    FROM lab347.invoices AS i
    WHERE i.invoice_id = p_invoice_id
    FOR UPDATE;

    IF v_status = 'APPROVED' THEN
        RAISE NOTICE
            'Invoice % already approved; no new audit',
            p_invoice_id;
        RETURN;
    END IF;

    IF v_status <> 'NEW' THEN
        RAISE EXCEPTION
            'Invoice % cannot be approved from status %',
            p_invoice_id, v_status;
    END IF;

    v_net := lab347.net_amount(v_subtotal, v_discount);

    UPDATE lab347.invoices AS i
    SET net_amount_vnd = v_net, status = 'APPROVED'
    WHERE i.invoice_id = p_invoice_id
      AND i.status = 'NEW';

    GET DIAGNOSTICS v_rows = ROW_COUNT;
    IF v_rows <> 1 THEN
        RAISE EXCEPTION 'Expected one updated invoice';
    END IF;

    INSERT INTO lab347.invoice_audit
        (invoice_id, action_name, amount_vnd)
    VALUES (p_invoice_id, 'APPROVE', v_net);
END;
$$;
~~~

The new version clearly distinguishes:

- **`NEW`:** updates once and inserts an audit entry.
- **`APPROVED`:** treated as an idempotent repeat, adding no audit entry.
- **`CANCELLED`:** raises an error.

### 13.1. Testing Idempotency

~~~sql
BEGIN;

CALL lab347.approve_invoice(1001);
CALL lab347.approve_invoice(1001);

SELECT invoice_id, status, net_amount_vnd
FROM lab347.invoices
WHERE invoice_id = 1001;

SELECT COUNT(*) AS approve_events
FROM lab347.invoice_audit
WHERE invoice_id = 1001
  AND action_name = 'APPROVE';

ROLLBACK;
~~~

**`approve_events = 1`**, not 2. This tests **idempotent repeat behavior**, not just a return code.

Note: skipping already-`APPROVED` invoices is valid only when that matches the desired business contract. If an invoice's prior `net_amount` could be wrong or inputs changed, a reconciliation policy is required instead.

## 14. How `ALTER FUNCTION`/`PROCEDURE` Differs from `CREATE OR REPLACE`

In PostgreSQL, **`CREATE OR REPLACE`** alters the routine body; **`ALTER FUNCTION`** and **`ALTER PROCEDURE`** adjust **attributes and metadata** such as name, owner, schema, volatility, or planner cost where supported.

Example altering estimated planner cost:

~~~sql
ALTER FUNCTION lab347.net_amount(NUMERIC, NUMERIC)
COST 50;
~~~

This **never alters the formula**. `COST` guides the query planner's cost estimate for calling the function; set it based on measured performance rather than treating it as a magic speed dial.

Other attribute examples (illustrative only—no need to execute mid-lesson):

~~~sql
-- ALTER FUNCTION lab347.net_amount(NUMERIC, NUMERIC)
-- RENAME TO net_amount_revised;

-- ALTER PROCEDURE lab347.approve_invoice(INTEGER)
-- RENAME TO approve_invoice_revised;
~~~

Renaming breaks existing `SELECT`/`CALL` consumers. Audit all callers and dependencies before migrating names.

### 14.1. `ALTER` Targets a Signature

Because `lab347.net_amount` has two overloads, writing:

~~~sql
ALTER FUNCTION lab347.net_amount(NUMERIC, NUMERIC)
COST 50;
~~~

modifies only the **two-parameter overload**. The single-parameter `(NUMERIC)` function is an independent catalog object.

## 15. Metadata: Inspecting Created Routines

PostgreSQL stores routine definitions in the **`pg_proc`** catalog. Inspect them with:

~~~sql
SELECT
    n.nspname AS schema_name,
    p.proname AS routine_name,
    p.prokind AS routine_kind,
    pg_get_function_identity_arguments(p.oid) AS identity_args
FROM pg_proc AS p
JOIN pg_namespace AS n
    ON n.oid = p.pronamespace
WHERE n.nspname = 'lab347'
ORDER BY p.proname, identity_args;
~~~

In modern PostgreSQL, **`prokind = 'f'`** indicates an ordinary function and **`'p'`** indicates a procedure (aggregates and window functions have distinct values). This query cleanly separates both `net_amount` overloads.

Retrieve the full source definition:

~~~sql
SELECT pg_get_functiondef(
    'lab347.net_amount(NUMERIC, NUMERIC)'::REGPROCEDURE
) AS current_definition;
~~~

You can also query standard `information_schema`:

~~~sql
SELECT
    routine_schema,
    routine_name,
    routine_type,
    data_type
FROM information_schema.routines
WHERE routine_schema = 'lab347'
ORDER BY routine_name;
~~~

**Catalog metadata confirms existence and signatures; it never proves logic produces right answers.** Automated tests remain essential.

## 16. `DROP FUNCTION` and `DROP PROCEDURE`

PostgreSQL syntax:

~~~sql
-- Sample only; DO NOT execute until completing practice steps.
DROP PROCEDURE IF EXISTS lab347.approve_invoice(INTEGER);
DROP FUNCTION IF EXISTS lab347.net_amount(NUMERIC);
DROP FUNCTION IF EXISTS lab347.net_amount(NUMERIC, NUMERIC);
~~~

### 16.1. Why Are Signatures Needed?

**`lab347.net_amount(NUMERIC)`** and **`lab347.net_amount(NUMERIC, NUMERIC)`** are distinct overloads. Specifying input argument types tells PostgreSQL unambiguously which routine to drop.

### 16.2. `IF EXISTS` Does Not Suppress Every Error

**`IF EXISTS`** prevents errors when an object is absent, yet **does not bypass missing privileges** or blocking dependencies.

### 16.3. `RESTRICT` vs. `CASCADE`

In PostgreSQL, **`DROP ... RESTRICT`** (the default) aborts if any dependent object references the routine; **`CASCADE`** drops dependent objects automatically too. Never blindly append `CASCADE` just to silence error messages.

Safe deprecation sequence:

1. Identify all callers and dependent database objects.
2. Migrate and repoint callers.
3. Inspect database dependencies.
4. Revoke `EXECUTE` privileges if phasing out access before deletion.
5. `DROP` the exact routine and signature.

**Dropping a routine never undoes past committed DML** executed by that routine. `DROP` deletes stored DDL code, not historical table mutations.

## 17. `EXECUTE` Privileges and Security

Every routine has an owner, execute grants, and an execution security context. Assuming a hypothetical role **`app_invoice_operator`**:

~~~sql
GRANT USAGE ON SCHEMA lab347 TO app_invoice_operator;

GRANT EXECUTE ON FUNCTION
    lab347.net_amount(NUMERIC, NUMERIC)
TO app_invoice_operator;

GRANT EXECUTE ON PROCEDURE
    lab347.approve_invoice(INTEGER)
TO app_invoice_operator;
~~~

**These `GRANT` statements target an illustrative role** and need not be run unless that role exists. Grant only necessary privileges per **least privilege**.

### 17.1. `SECURITY INVOKER` vs. `SECURITY DEFINER`

PostgreSQL provides two modes:

- **`SECURITY INVOKER`:** executes with the privileges of the caller.
- **`SECURITY DEFINER`:** executes with the privileges of the routine's owner.

`SECURITY DEFINER` helps when applications should call a controlled procedure without receiving direct `UPDATE` rights on underlying tables. However, it introduces serious risks when:

- Dynamic SQL concatenates untrusted strings.
- **`search_path`** includes schemas writable by untrusted users.
- The owner holds excessive superuser/admin roles.
- `EXECUTE` remains granted to `PUBLIC` or unintended roles.

With `SECURITY DEFINER`, always **schema-qualify every table/function**, lock down `search_path` safely (e.g., `SET search_path = pg_catalog, lab347` or `SET search_path = ''`), limit owner privileges, avoid unparameterized dynamic SQL, and test under the exact application role.

### 17.2. Default Privileges

In PostgreSQL, newly created functions/procedures inherit **default privileges**; under typical defaults, `EXECUTE` on new functions is granted to `PUBLIC` unless explicitly configured otherwise. For sensitive routines, manage **`REVOKE`/`GRANT` inside the same migration script** to prevent accidental exposure.

Never slap `SECURITY DEFINER` onto a routine merely to "make permission denied go away" without assessing security impact.

## 18. Evolving Routines in Production Systems

A routine API has multiple contract layers:

| Layer | Contract to preserve or migrate carefully | Example |
| --- | --- | --- |
| **Name & schema** | Callers must resolve the right object | `lab347.net_amount` |
| **Signature** | Arg count/types; parameter names for named calls | `(NUMERIC, NUMERIC)` |
| **Return type** | Callers may add, sort, or cast outputs | `RETURNS NUMERIC` |
| **Semantics** | `NULL`s, rounding, validation, error codes | Discount 101 throws `22023` |
| **Side effects** | Table writes, audits, outbox rows, states | `APPROVED` + audit row |
| **Privileges** | Which roles can invoke | `EXECUTE` |
| **Transactions** | Failure handling, rollback scope, retry safety | Atomic all-or-nothing step |

### 18.1. Backward-Compatible Changes

When optimizing body logic while keeping signature and behavior intact, **`CREATE OR REPLACE`** in PostgreSQL works cleanly. Always run regression tests anyway: even subtle changes to rounding or `NULL` behavior while keeping the return type can break downstream reports.

### 18.2. Breaking Contract Changes

If `net_amount` must return JSON instead of `NUMERIC`, follow a non-breaking migration:

~~~text
net_amount(NUMERIC, NUMERIC) → kept for legacy callers
net_amount_detail_v2(...)    → new API with revised shape
~~~

Deploy `v2`, test thoroughly, migrate callers incrementally, verify zero usage of `v1`, and only then drop `v1`. Never issue breaking changes on an existing name without coordinating callers.

### 18.3. Treat DDL as Versioned Code

Keep routine definitions in source-controlled migration scripts alongside:

- Input/output contracts.
- Expected error paths.
- Tests on representative data.
- Privilege, owner, and dependency adjustments.
- Deployment and rollback plans.

Never hot-patch routines directly in production and let environments drift out of sync.

## 19. PostgreSQL: Cleaning Up the Practice Schema

**Once practice is complete** and you verify `lab347` contains only lesson objects:

~~~sql
DROP PROCEDURE IF EXISTS lab347.approve_invoice(INTEGER);

DROP FUNCTION IF EXISTS lab347.net_amount(NUMERIC);
DROP FUNCTION IF EXISTS lab347.net_amount(NUMERIC, NUMERIC);

DROP TABLE IF EXISTS lab347.invoice_audit;
DROP TABLE IF EXISTS lab347.invoices;

DROP SCHEMA IF EXISTS lab347;
~~~

Order matters:

1. Drop the procedure referencing the function and tables.
2. Drop the single-arg overload, then the two-arg function.
3. Drop the audit table holding an FK to `invoices`.
4. Drop `invoices`.
5. Drop the empty schema.

**Never add `CASCADE` reflexively.** If an unexpected dependency blocks cleanup, inspect it rather than wiping unrelated objects.

If you plan to keep experimenting with the PostgreSQL exercises, **defer cleanup** until after completing them.

## 20. MySQL 8.0: `CREATE FUNCTION`

These MySQL examples are **standalone** and do not run in PostgreSQL. In the `mysql` CLI, **`DELIMITER`** lets you submit multi-statement routine bodies cleanly.

~~~sql
DELIMITER //

CREATE FUNCTION lab347_mysql_net_amount(
    p_subtotal DECIMAL(14,2),
    p_discount_pct DECIMAL(5,2)
)
RETURNS DECIMAL(14,2)
DETERMINISTIC
NO SQL
BEGIN
    IF p_subtotal < 0
       OR p_discount_pct < 0
       OR p_discount_pct > 100 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Invalid amount or discount';
    END IF;

    RETURN ROUND(
        p_subtotal * (1 - p_discount_pct / 100),
        2
    );
END//

DELIMITER ;
~~~

Invoke:

~~~sql
SELECT lab347_mysql_net_amount(120000, 10) AS net_vnd;
~~~

Outputs **`108000.00`**. Notable MySQL elements:

- **`DETERMINISTIC`** declares identical inputs always produce identical outputs.
- **`NO SQL`** states the routine reads/writes no tables via SQL.
- **`SIGNAL SQLSTATE '45000'`** raises an application-defined exception.
- **`RETURN`** returns the scalar value.
- PostgreSQL's **`STRICT`** clause cannot be copied directly into MySQL.

**`DELIMITER //` and `DELIMITER ;` are client tool directives, not SQL sent raw over JDBC**. Drivers submit single `CREATE FUNCTION` statements directly without client delimiter commands.

## 21. MySQL: `CREATE PROCEDURE` and `OUT`

~~~sql
DELIMITER //

CREATE PROCEDURE lab347_mysql_calc_net(
    IN p_subtotal DECIMAL(14,2),
    IN p_discount_pct DECIMAL(5,2),
    OUT p_result DECIMAL(14,2)
)
BEGIN
    SET p_result = lab347_mysql_net_amount(
        p_subtotal, p_discount_pct
    );
END//

DELIMITER ;
~~~

Invoke:

~~~sql
SET @lab347_result = NULL;

CALL lab347_mysql_calc_net(
    120000, 10, @lab347_result
);

SELECT @lab347_result AS net_vnd;
~~~

**`@lab347_result`** is a MySQL **session user variable**, not a local `DECLARE` variable inside the procedure. Session variables persist on the connection after the procedure returns—keep connection pooling in mind.

### 21.1. Modifying Routine Bodies in MySQL

MySQL 8.0 **has no PostgreSQL-style `CREATE OR REPLACE PROCEDURE`/`FUNCTION`** to swap a routine body in place. **`ALTER PROCEDURE`/`FUNCTION`** only edits supported characteristics, not the body itself.

To modify a routine body, the standard workflow is:

1. Back up the current definition via `SHOW CREATE`.
2. Verify callers, grants, and definer attributes.
3. `DROP` the routine.
4. `CREATE` the updated definition.
5. Restore privileges and test.

~~~sql
SHOW CREATE FUNCTION lab347_mysql_net_amount;
SHOW CREATE PROCEDURE lab347_mysql_calc_net;
~~~

### 21.2. Testing and Dropping in MySQL

~~~sql
SELECT lab347_mysql_net_amount(50000, 100)
    AS full_discount;

SET @lab347_result = NULL;
CALL lab347_mysql_calc_net(50000, 0, @lab347_result);
SELECT @lab347_result = 50000 AS test_passed;
~~~

Cleanup when finished:

~~~sql
DROP PROCEDURE IF EXISTS lab347_mysql_calc_net;
DROP FUNCTION IF EXISTS lab347_mysql_net_amount;
~~~

MySQL performs an **implicit commit** on DDL statements, so never assume `BEGIN...ROLLBACK` reverts `DROP`/`CREATE` routine changes as in PostgreSQL.

## 22. SQL Server: `CREATE OR ALTER FUNCTION`

On SQL Server versions supporting **`CREATE OR ALTER`** (SQL Server 2016 SP1+), you can create or update routines idempotently:

~~~sql
CREATE OR ALTER FUNCTION dbo.lab347_net_amount (
    @subtotal DECIMAL(14,2),
    @discount_pct DECIMAL(5,2)
)
RETURNS DECIMAL(14,2)
AS
BEGIN
    RETURN CONVERT(
        DECIMAL(14,2),
        ROUND(
            @subtotal * (1 - @discount_pct / 100.0),
            2
        )
    );
END;
GO

SELECT dbo.lab347_net_amount(120000, 10) AS net_vnd;
GO
~~~

**`GO`** is a client **batch separator used by SSMS, `sqlcmd`, and compatible tools**—not a T-SQL statement executed by SQL Server. Over JDBC or application APIs, execute each batch separately without sending `GO`.

### 22.1. SQL Server `CREATE OR ALTER PROCEDURE`

~~~sql
CREATE OR ALTER PROCEDURE dbo.lab347_calc_net
    @subtotal DECIMAL(14,2),
    @discount_pct DECIMAL(5,2),
    @result DECIMAL(14,2) OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    SET @result = dbo.lab347_net_amount(
        @subtotal, @discount_pct
    );
END;
GO
~~~

Invoke:

~~~sql
DECLARE @actual DECIMAL(14,2);

EXEC dbo.lab347_calc_net
    @subtotal = 120000,
    @discount_pct = 10,
    @result = @actual OUTPUT;

SELECT
    @actual AS actual_net,
    CASE WHEN @actual = 108000
        THEN 'PASS' ELSE 'FAIL'
    END AS test_result;
GO
~~~

T-SQL procedures run via **`EXEC`/`EXECUTE`**, and `OUT` parameters require **`OUTPUT`** in both the declaration and the call site.

### 22.2. `ALTER FUNCTION`/`PROCEDURE`

SQL Server also provides **`ALTER FUNCTION`** and **`ALTER PROCEDURE`**. Unlike PostgreSQL, SQL Server `ALTER` can replace the entire routine body directly.

~~~sql
ALTER FUNCTION dbo.lab347_net_amount (
    @subtotal DECIMAL(14,2),
    @discount_pct DECIMAL(5,2)
)
RETURNS DECIMAL(14,2)
AS
BEGIN
    RETURN CONVERT(
        DECIMAL(14,2),
        ROUND(@subtotal * (1 - @discount_pct / 100.0), 2)
    );
END;
GO
~~~

Running `CREATE`/`ALTER FUNCTION` and `PROCEDURE` requires respecting **batch rules**. Never bundle multiple statements plus `GO` into a single JDBC string expecting the server to split it.

### 22.3. Metadata and Dropping

~~~sql
SELECT
    s.name AS schema_name,
    o.name AS routine_name,
    o.type_desc
FROM sys.objects AS o
JOIN sys.schemas AS s
    ON s.schema_id = o.schema_id
WHERE s.name = 'dbo'
  AND o.name IN ('lab347_net_amount', 'lab347_calc_net');
~~~

SQL Server exposes **`sys.sql_modules`** and **`OBJECT_DEFINITION()`** to inspect definitions when permitted.

Cleanup on builds supporting `IF EXISTS`:

~~~sql
DROP PROCEDURE IF EXISTS dbo.lab347_calc_net;
DROP FUNCTION IF EXISTS dbo.lab347_net_amount;
~~~

### 22.4. Transactions When Testing SQL Server DML Procedures

Wrap DML procedure tests in transactions. In SQL Server, use **`TRY...CATCH`** and **`XACT_STATE()`** to check whether the transaction remains committable. `BEGIN...END` groups statements—**it is not `BEGIN TRANSACTION`**—and uncommittable transactions cannot be salvaged with savepoints.

## 23. Oracle: `CREATE OR REPLACE FUNCTION`

In Oracle PL/SQL:

~~~sql
CREATE OR REPLACE FUNCTION lab347_net_amount(
    p_subtotal IN NUMBER,
    p_discount_pct IN NUMBER
)
RETURN NUMBER
IS
BEGIN
    IF p_subtotal < 0
       OR p_discount_pct < 0
       OR p_discount_pct > 100 THEN
        RAISE_APPLICATION_ERROR(
            -20001,
            'Invalid amount or discount'
        );
    END IF;

    RETURN ROUND(
        p_subtotal * (1 - p_discount_pct / 100),
        2
    );
END;
/
~~~

A **`/`** on its own line tells SQL*Plus/SQLcl to execute the PL/SQL buffer; it is **not a universal SQL command across drivers**.

Call the function:

~~~sql
SELECT lab347_net_amount(120000, 10) AS net_vnd
FROM dual;
~~~

### 23.1. Oracle `CREATE OR REPLACE PROCEDURE`

~~~sql
CREATE OR REPLACE PROCEDURE lab347_calc_net(
    p_subtotal IN NUMBER,
    p_discount_pct IN NUMBER,
    p_result OUT NUMBER
)
AS
BEGIN
    p_result := lab347_net_amount(
        p_subtotal, p_discount_pct
    );
END;
/
~~~

Invoke and test in PL/SQL:

~~~sql
DECLARE
    v_result NUMBER;
BEGIN
    lab347_calc_net(120000, 10, v_result);

    IF v_result <> 108000 THEN
        RAISE_APPLICATION_ERROR(
            -20002, 'Unexpected net amount'
        );
    END IF;

    DBMS_OUTPUT.PUT_LINE('PASS: ' || v_result);
END;
/
~~~

Clients must enable/read **`DBMS_OUTPUT`** to see output lines. Not seeing `PUT_LINE` output alone does not prove the routine failed to execute.

### 23.2. Verify `VALID` Status After `REPLACE`

In Oracle, a `CREATE OR REPLACE` with compile errors can still create/update the catalog object in an **`INVALID`** state. Always verify:

~~~sql
SELECT object_name, object_type, status
FROM user_objects
WHERE object_name IN (
    'LAB347_NET_AMOUNT',
    'LAB347_CALC_NET'
);

SELECT name, type, line, position, text
FROM user_errors
WHERE name IN (
    'LAB347_NET_AMOUNT',
    'LAB347_CALC_NET'
)
ORDER BY name, sequence;
~~~

A routine appearing in the catalog **never proves its body compiled cleanly or passed tests**.

### 23.3. Packages and Signatures

Oracle also uses **`PACKAGE` specifications and bodies** to group procedures/functions, overload names, and declare public APIs. Modifying a packaged routine requires maintaining compatibility across the specification, body, and dependent objects.

### 23.4. Oracle Cleanup

~~~sql
DROP PROCEDURE lab347_calc_net;
DROP FUNCTION lab347_net_amount;
~~~

In Oracle, DDL executes an **implicit `COMMIT`**, so do not rely on `ROLLBACK` to undo routine `CREATE`/`DROP` statements as in PostgreSQL.

## 24. SQLite: Host-Registered UDFs

Core SQLite SQL **has no `CREATE PROCEDURE`** stored routines like PostgreSQL, MySQL, SQL Server, or Oracle, nor does it store procedural functions via a core SQL `CREATE FUNCTION` DDL command.

Applications register **user-defined functions (UDFs)** via host APIs:

- **`sqlite3_create_function_v2()`** in the C API.
- **`Connection.create_function()`** in Python `sqlite3`.
- Corresponding driver/language APIs or loadable extensions.

### 24.1. Standalone Python Example

This example uses integer VND and integer discount percentages to avoid floating-point money issues in the sample:

~~~python
import sqlite3

conn = sqlite3.connect(":memory:")

def net_vnd(subtotal_vnd, discount_pct):
    if subtotal_vnd is None or discount_pct is None:
        return None
    if subtotal_vnd < 0 or not (0 <= discount_pct <= 100):
        raise ValueError("Invalid amount or discount")
    # For non-negative values, round half-up to nearest VND.
    return (subtotal_vnd * (100 - discount_pct) + 50) // 100

conn.create_function(
    "lab347_net_vnd", 2, net_vnd, deterministic=True
)

result = conn.execute(
    "SELECT lab347_net_vnd(?, ?)",
    (120000, 10)
).fetchone()[0]

print(result)  # 108000
conn.close()
~~~

**Lifecycle difference:** registered UDFs are bound to the **connection**, not stored persistently inside the SQLite database file for other connections to call. Closing the connection discards its UDF registrations; pooled setups must register UDFs on every connection that uses them.

Note this integer-VND example differs slightly from PostgreSQL's two-decimal `NUMERIC` function. If fractional discounts or cents are needed, use `Decimal` or integer minor units with explicit rounding rules.

### 24.2. No Core SQL `DROP FUNCTION` Equivalent

Do not copy:

~~~sql
-- Not core SQLite SQL for unregistering a host UDF:
DROP FUNCTION lab347_net_vnd;
~~~

Host code manages function/extension registration lifetimes instead. Similarly, core SQLite provides no `CREATE PROCEDURE`/`CALL` equivalent to server RDBMSs.

### 24.3. When No UDF Is Necessary

Pure SQL calculations can use a CTE:

~~~sql
WITH params(subtotal_vnd, discount_pct) AS (
    VALUES (120000, 10.0)
)
SELECT
    ROUND(
        subtotal_vnd * (1 - discount_pct / 100.0),
        2
    ) AS net_vnd
FROM params;
~~~

A CTE is not a stored routine; it names a query subexpression within **a single statement**. In SQLite applications, workflows generally belong in host code driving set-based SQL inside transactions.

## 25. Testing Routines from Java/JDBC

To invoke a PostgreSQL scalar function from Java, use **`PreparedStatement`**:

~~~java
String sql = "SELECT lab347.net_amount(?, ?) AS net_vnd";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new BigDecimal("120000"));
    ps.setBigDecimal(2, new BigDecimal("10"));

    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            throw new IllegalStateException("Missing result");
        }

        BigDecimal actual = rs.getBigDecimal("net_vnd");
        if (actual.compareTo(new BigDecimal("108000")) != 0) {
            throw new AssertionError("Unexpected amount");
        }
    }
}
~~~

This **illustrative snippet** assumes an open `connection` and standard `java.sql`/`BigDecimal` imports. Always use **`BigDecimal`** rather than `float`/`double` for `NUMERIC` money values, and compare using `compareTo` when scale differences should not fail numeric equality.

### 25.1. Testing a Procedure Inside a JDBC Transaction

~~~java
connection.setAutoCommit(false);

try (PreparedStatement ps = connection.prepareStatement(
        "CALL lab347.approve_invoice(?)")) {
    ps.setInt(1, 1001);
    ps.execute();

    // Tests can SELECT invoices and invoice_audit to assert state.
    // Undo fixture mutations for this test case:
    connection.rollback();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
~~~

In production applications, once all steps succeed, commit instead of rolling back. **In tests**, roll back to preserve fixture data cleanly. Whenever a PostgreSQL procedure fails, rolling back also ensures a pooled connection is never returned in an aborted transaction state.

### 25.2. `CallableStatement` Varies by Driver

JDBC also provides **`CallableStatement`** for stored procedures and `OUT` parameters. However, JDBC escape syntax, function result handling, and `OUT` binding vary across drivers:

- PostgreSQL distinguishes functions from procedures.
- MySQL uses `CALL` and its own `OUT` conventions.
- SQL Server uses `EXEC`/`EXECUTE`.
- Oracle supports PL/SQL procedures/functions and packages.

Never assume a single JDBC call string behaves identically across all four engines.

## 26. Tests Must Be Independent and Repeatable

One test case must never depend on data mutated by an earlier test:

~~~text
Test A approves invoice 1001.
Test B implicitly assumes Test A already approved it.
Test C implicitly assumes audit_id = 2.
~~~

Running Test B in isolation or running tests in parallel produces flaky failures.

Instead:

1. Give every test an explicit **initial fixture state**.
2. Run DML tests inside dedicated transactions.
3. Assert state immediately inside the transaction.
4. **`ROLLBACK`/clean up** after every case.
5. Never assert sequential gapless identity IDs.
6. Use sandboxes, mocks, or compensation for external side effects.
7. Test with the exact **application role, schema/`search_path`**, and calling signature used in production.

### 26.1. Deadlocks, Retries, and Idempotency

Pure calculation functions are straightforward to test compared to procedures with concurrent writers. Production procedures require checking:

- Two transactions racing on the same invoice.
- Row status changing right before the call arrives.
- Deadlocks or serialization failures needing full transaction retries.
- Dropped responses right at `COMMIT`, leaving the client **uncertain whether the commit succeeded**.
- Repeated invocations creating duplicate audits or external side effects.

Version 2 of `approve_invoice` avoids duplicate audits when status is already `APPROVED`, though distributed systems still need **request idempotency keys** and reconciliation mechanisms for complete safety.

## 27. Cross-Dialect Routine Testing Summary

| Goal | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Test function return | `SELECT f(...)` | `SELECT f(...)` | `SELECT schema.f(...)` | `SELECT f(...) FROM dual` | `SELECT registered_udf(...)` |
| Test `OUT` procedure | `CALL` with parameters | `CALL` + `OUT`/`@session` var or driver | `EXEC` + `OUTPUT` | PL/SQL block/`OUT` | No native procedures |
| Raise business error | `RAISE EXCEPTION` | `SIGNAL SQLSTATE` | `THROW` | `RAISE_APPLICATION_ERROR` | Host UDF exception / SQL constraint |
| Check affected rows | `GET DIAGNOSTICS ROW_COUNT` | `ROW_COUNT()` | `@@ROWCOUNT` | `SQL%ROWCOUNT` | Driver rows affected / `changes()` |
| Clean up test DML | Transaction `ROLLBACK` | `ROLLBACK` on transactional tables | `ROLLBACK` when valid; `XACT_STATE()` | `ROLLBACK` | `ROLLBACK` via SQL/API |
| DDL rolls back like PostgreSQL? | Most DDL transactional | Many DDL statements implicitly commit | Specific rules apply | Many DDL statements implicitly commit | DDL often transactional per SQLite rules |
| Inspect source code | `pg_get_functiondef`/`pg_proc` | `SHOW CREATE` routine | `sys.sql_modules` | `USER_OBJECTS`/`USER_ERRORS` | Host/extension source |

This table is a quick map—**never a substitute for reading your target DBMS version's docs** on transactions, privileges, and routine constraints.

## 28. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating routines without defining return contract | Unstable caller expectations | Specify name, inputs, and output upfront |
| Confusing functions with procedures | Wrong `SELECT`/`CALL`/`EXEC` invocation | Match dialect invocation rules |
| Thinking PostgreSQL `REPLACE` freely changes return type | Migration fails | Introduce `v2` contract and migrate callers |
| Renaming parameters without checking named calls | Breaks existing callers | Inspect consumers and signatures |
| Dropping overloaded functions without argument types | Ambiguous target / error | Specify schema and arg types |
| Adding `DROP ... CASCADE` blindly | Deletes unrelated dependent objects | Inspect dependencies first |
| Testing only happy-path inputs | Misses `NULL`/boundary bugs | Build full test matrix |
| Passing procedure tests just because `CALL` didn't throw | Audit or table data may be wrong | Assert every table mutation and side effect |
| Skipping rollback in DML tests | Pollutes test fixtures | Isolate inside transactions/fixtures |
| Asserting contiguous audit identity IDs | Sequences leave gaps on rollback | Assert business keys and payloads |
| Running `SELECT` right after an unhandled PostgreSQL error | Fails with `25P02` aborted transaction | Use `ROLLBACK TO SAVEPOINT` or `ROLLBACK` |
| Retrying non-idempotent routines after timeout | Duplicate audits or charges | Implement idempotency and retries |
| Assuming MySQL has PostgreSQL `CREATE OR REPLACE` for routines | Syntax failure | Script controlled `DROP`/`CREATE` migrations |
| Sending `DELIMITER` over JDBC to MySQL | Syntax error (client-only directive) | Use only in supported CLI/Workbench tools |
| Sending `GO` inside SQL Server JDBC strings | Syntax error (client batch separator) | Split batches at client/driver layer |
| Ignoring status after Oracle `CREATE OR REPLACE` | Routine stays `INVALID` | Query `USER_OBJECTS`/`USER_ERRORS` |
| Trying `CREATE PROCEDURE` in SQLite | Unsupported in core SQL | Use host APIs and transactions |
| Registering SQLite UDF only on connection A | Connection B fails with unknown function | Register on every connection |
| Using floats for money and asserting exact totals | Binary rounding drift | Use `DECIMAL`/`BigDecimal`/integer minor units |
| Testing routines only as admin | Misses missing `EXECUTE`/table grants | Test under actual application roles |
| Leaving `search_path` open in `SECURITY DEFINER` | Privilege-escalation vulnerability | Schema-qualify, lock `search_path`, least privilege |
| Editing routines directly in production | Environment drift | Manage all DDL in versioned migrations |
| Expecting `DROP` routine to revert committed DML | Historical data remains modified | Separate DDL code lifecycle from DML rollback |

## 29. Practice Exercises

For PostgreSQL exercises, use schema `lab347` from Section 5. Run DML procedure tests inside **`BEGIN ... ROLLBACK`**; dialect-specific exercises require their respective DBMSs.

1. Contrast functions, procedures, and triggers by execution mechanism and purpose.
2. Create `invoices` and `invoice_audit` in schema `lab347` and insert the four sample rows.
3. Write a `CREATE FUNCTION ... LANGUAGE SQL` computing net amount from subtotal and discount.
4. Invoke it with `(120000, 10)`, `(50000, 0)`, and `(50000, 100)` and record expected results.
5. Test `NULL` behavior when declared with `RETURNS NULL ON NULL INPUT`.
6. Update the body via `CREATE OR REPLACE FUNCTION` in PL/pgSQL adding 0–100 discount validation.
7. Write a test verifying discount `101` throws SQLSTATE `22023`, without treating arbitrary exceptions as passing.
8. Explain why switching `RETURNS NUMERIC` to `RETURNS TEXT` requires a contract migration.
9. Create the `net_amount(NUMERIC)` overload defaulting discount to 0.
10. Write two separate `DROP FUNCTION` statements targeting the one-arg and two-arg overloads.
11. Invoke the function using named arguments and discuss implications of renaming parameters.
12. Create `approve_invoice` with `SELECT INTO STRICT`, `FOR UPDATE`, `UPDATE`, `ROW_COUNT`, and audit `INSERT`.
13. Run `CALL approve_invoice(1001)` inside a transaction, inspect net and audit rows, then `ROLLBACK`.
14. Write a `DO` block asserting `net = 108000` and exactly one audit entry.
15. Use a `SAVEPOINT` to test rejecting `CANCELLED` invoice `1003`.
16. Test missing invoice `9999` and explain `NO_DATA_FOUND`.
17. Call V1 of the procedure twice in one transaction and describe what happens on the second call.
18. Replace the procedure so re-approving `APPROVED` invoices inserts no extra audit; verify with two calls.
19. Use `ALTER FUNCTION` to update `COST`, distinguishing it from replacing the body.
20. Query `pg_proc` to inspect signatures and routine kinds for `net_amount` and `approve_invoice`.
21. Retrieve the current function source via `pg_get_functiondef`.
22. Design a complete test checklist covering normal, boundary, `NULL`, invalid input, missing row, and side effects.
23. Explain why `audit_id` need not stay sequential after rollback tests.
24. Propose a safe routine `DROP` workflow without using `CASCADE`.
25. Test `EXECUTE` permissions under a non-admin application role and note differences from admin tests.
26. List security hardening steps for a `SECURITY DEFINER` function.
27. Write MySQL `CREATE FUNCTION` and explain why `mysql` CLI needs `DELIMITER`.
28. Is `ALTER PROCEDURE` sufficient to rewrite a procedure body in MySQL 8.0?
29. Write a MySQL procedure with `IN`/`OUT` parameters and read output via an `@user_variable`.
30. Write a SQL Server `CREATE OR ALTER FUNCTION` and call it in `SELECT`.
31. Write a SQL Server procedure with `OUTPUT` and call it via `EXEC`.
32. Explain why `GO` is not T-SQL server syntax.
33. Write an Oracle `CREATE OR REPLACE FUNCTION` and a PL/SQL block calling an `OUT` procedure.
34. What do Oracle's `USER_ERRORS` and `USER_OBJECTS` check?
35. Register a SQLite UDF via Python `create_function` and invoke it via `SELECT`.
36. Why is a SQLite UDF registered on connection A unavailable on connection B?
37. Plan a migration when `net_amount` must start returning JSON while legacy callers still expect `NUMERIC`.
38. Describe how to test email/HTTP side effects safely without sending real messages.
39. Why shouldn't you rely on the exact same DDL rollback strategy across PostgreSQL, MySQL, and Oracle?
40. Identify risks when a client retries `CALL approve_invoice` after losing the `COMMIT` acknowledgment.

### Self-Check Questions

**Question 1.** Are PostgreSQL scalar functions normally invoked with `CALL` just like procedures?

**Answer:** **No.** Functions run in `SELECT`/expressions; procedures run via `CALL`.

**Question 2.** Can PostgreSQL `CREATE OR REPLACE FUNCTION` change `RETURNS NUMERIC` to `TEXT` while keeping the same signature?

**Answer:** **No.** That changes the public return interface and requires a migration or a newly named routine.

**Question 3.** Are `net_amount(NUMERIC)` and `net_amount(NUMERIC, NUMERIC)` the same database object?

**Answer:** **No.** They are two distinct overloaded functions with different signatures.

**Question 4.** Why are argument types needed in PostgreSQL `DROP FUNCTION`?

**Answer:** To identify unambiguously which overload is being dropped.

**Question 5.** Does `CALL procedure` completing without error prove the test passed?

**Answer:** **Not on its own.** You must verify modified tables, audit rows, and side effects.

**Question 6.** Does `ROLLBACK` during a test guarantee identity/sequence counters reset to previous values?

**Answer:** **No.** Sequences retain gaps after rollback.

**Question 7.** Immediately after an unhandled error inside a PostgreSQL transaction, can you issue another `SELECT` right away?

**Answer:** **Usually no.** You must run `ROLLBACK` or `ROLLBACK TO SAVEPOINT` first.

**Question 8.** Does MySQL `ALTER PROCEDURE` replace the routine body like PostgreSQL `CREATE OR REPLACE`?

**Answer:** **No.** Replacing a routine body in MySQL generally requires `DROP` and `CREATE`.

**Question 9.** Is SQL Server's `GO` a server-executed SQL command?

**Answer:** **No.** It is a client-tool batch separator.

**Question 10.** Does Oracle `CREATE OR REPLACE` completing without transport error guarantee the routine is `VALID`?

**Answer:** **No.** Always check compilation status and `USER_ERRORS`.

**Question 11.** Is a SQLite UDF registered on one connection persisted inside the database file like a stored procedure?

**Answer:** **No.** Host-registered UDFs live on the connection.

**Question 12.** Does dropping a procedure roll back data committed by past runs?

**Answer:** **No.** `DROP` removes routine code, never reverting historical DML.

## 30. Core Takeaways

**Routines are contract-bound code inside your database.** Design names, schemas, parameters, return types, `NULL` rules, error modes, and side effects before writing `CREATE`/`ALTER`/`DROP`.

In **PostgreSQL**, use **`CREATE FUNCTION`/`PROCEDURE`**, update bodies compatibly via **`CREATE OR REPLACE`**, adjust supported attributes via **`ALTER`**, and **`DROP` with exact signatures** after reviewing dependencies. Overloading means a name alone does not uniquely identify a routine.

Testing means far more than seeing a statement execute cleanly:

~~~text
Function:
  input → expected output
  normal / boundary / NULL / invalid

Procedure:
  fixture → CALL → assert table data + audit → ROLLBACK
  valid / missing / wrong status / repeat call / concurrency

Migration:
  signature → dependencies → privileges → REPLACE or new version
  → regression tests → migrate callers → DROP legacy
~~~

**MySQL** generally uses `DROP`/`CREATE` to replace stored-routine bodies; **SQL Server** provides `ALTER` or `CREATE OR ALTER` with `EXEC`; **Oracle** supports `CREATE OR REPLACE` while requiring `VALID` status checks; **SQLite** favors host-registered UDFs or CTEs/SQL over native stored procedures.

Finally, **a `CREATE` statement executing cleanly never guarantees a routine is correct or safe to ship**. What matters most are compatible contracts, least-privilege `EXECUTE` grants, explicit transaction boundaries, controlled side effects, and repeatable tests.
