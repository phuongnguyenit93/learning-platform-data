# Distinguishing SQL Functions, Procedural Functions, and Stored Procedures in SQL Databases

An order management application typically performs three kinds of tasks: **calculating a discounted price** from input parameters, **classifying orders** according to multiple rules, and **confirming an order** by modifying data in the database. All three can be packaged as a named object in the database, but they should not all be called “stored procedures”.

At the SQL level, at least three concepts need to be distinguished:

1. **SQL function** (*SQL-language function*): a function defined using SQL statements, for example PostgreSQL `CREATE FUNCTION ... LANGUAGE SQL`; usually suited for expressing calculations or queries that return a value or a set of rows.
2. **Procedural function** (*procedural-language function*): still a **function**, but its body is written in a procedural language such as **PL/pgSQL**, **PL/SQL**, **T-SQL**, or another procedural language supported by the DBMS. It has local variables, `IF`, loops, exception handling, and typically returns a result via `RETURN`.
3. **Stored procedure**: a business-operation object invoked by a mechanism such as `CALL` or `EXEC`; typically coordinates multiple steps, has `IN`/`OUT`/`INOUT` parameters depending on the DBMS, can modify data, and under **certain conditions** can perform transaction control. A stored procedure **is not automatically an independent transaction**, nor does it implicitly auto-commit.

**Core point:** “SQL” and “procedural” in the first two function groups describe the **language used for the body**, whereas “function” and “procedure” describe the **object kind and invocation/return contract**. Therefore, a **function written in PL/pgSQL is still a stored function**, and does not become a stored procedure just because it contains `IF` or `LOOP`.

This lesson belongs to **Database SQL → Procedures and Functions**. The primary examples use PostgreSQL, followed by comparisons with MySQL/MariaDB, SQL Server, Oracle, and SQLite to avoid carrying a syntax or limitation from one DBMS over to another.

## 1. Concept Map: Three Things Easily Confused

~~~mermaid
flowchart TD
    A["Encapsulating logic at the database layer"] --> B["Function"]
    A --> C["Stored procedure"]
    B --> D["SQL-language function\nExample: LANGUAGE SQL"]
    B --> E["Procedural-language function\nExample: LANGUAGE plpgsql"]
    D --> F["Used in expressions\nor FROM when returning a table"]
    E --> F
    C --> G["Called with CALL / EXEC\nExecutes multi-step workflows"]
~~~

In PostgreSQL:

~~~sql
-- Function written in SQL:
CREATE FUNCTION ... RETURNS numeric
LANGUAGE sql AS $$ SELECT ... $$;

-- Function written in procedural language PL/pgSQL:
CREATE FUNCTION ... RETURNS text
LANGUAGE plpgsql AS $$
BEGIN
    IF ... THEN
        RETURN ...;
    END IF;
END;
$$;

-- Stored procedure written in PL/pgSQL:
CREATE PROCEDURE ...
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE ...;
END;
$$;
~~~

The patterns above only illustrate **syntactic shape**. The hands-on sections provide complete runnable statements.

### 1.1. Quick Comparison Table

| Criterion | SQL Function | Procedural Function | Stored Procedure |
| --- | --- | --- | --- |
| Object kind | **Function** | **Function** | **Procedure** |
| Body language | SQL | PL/pgSQL, PL/SQL, T-SQL… depending on DBMS | Procedure language supported by the DBMS |
| Common purpose | Calculations, encapsulating SELECT, returning scalar or row set | Multi-branch calculations, logic with variables, can read/write depending on DBMS | Coordinating workflows and multiple operations |
| PostgreSQL invocation | `SELECT f(...)`, in expressions, or `FROM f(...)` | Same as function | `CALL p(...)` |
| Returning results | Type declared in `RETURNS` | Type declared in `RETURNS` | Can use `OUT`/`INOUT` or DBMS-specific mechanisms |
| Built-in `IF`, `LOOP` | Not used directly as in PL/pgSQL; typically uses `CASE`, CTEs | Yes | Yes |
| Writing data | **Depends on DBMS and function properties**; does not imply read-only | **Depends on DBMS**; PostgreSQL VOLATILE function can write | Commonly used for multi-step DML |
| `COMMIT`/`ROLLBACK` inside | Not allowed in a PostgreSQL function | Not allowed in a PostgreSQL function | Only under conditions permitted by the DBMS |
| Suitable in `WHERE`/`SELECT` | Yes, when it is a function returning a valid value | Yes, when it is a function returning a valid value | **Cannot** be used directly like a regular SQL expression |

This table describes **design orientation**, not a fixed standard SQL restriction across every system. For example, SQL Server restricts UDFs from modifying database state; PostgreSQL allows certain functions to perform DML; Oracle places restrictions on functions called from SQL queries.

### 1.2. “Stored function” and “procedural function” are not opposing objects

A stored function is a function **defined and stored in the database catalog**. It can have an SQL body or a procedural body. Therefore:

~~~text
Stored function
├── PostgreSQL LANGUAGE SQL
├── PostgreSQL LANGUAGE plpgsql
├── Oracle PL/SQL FUNCTION
├── SQL Server scalar/table-valued function
└── MySQL stored FUNCTION
~~~

These forms all belong to the **function** family, though they differ in capabilities, syntax, and limitations. A **stored procedure** belongs to a different object family, even though both are “stored” in the database.

## 2. From the Caller's Perspective: Functions Participate in Expressions, Procedures Are Task Calls

### 2.1. Function in SELECT

~~~sql
SELECT
    id,
    tong_tien,
    round(tong_tien * 0.9, 2) AS sau_giam_10_phan_tram
FROM don_hang;
~~~

If the discount calculation formula is encapsulated in a function:

~~~sql
SELECT
    id,
    tong_tien,
    tinh_gia_sau_giam(tong_tien, 10) AS sau_giam
FROM don_hang;
~~~

Syntactically, the function appears **inside SELECT**, much like a value-returning expression. It can also be used in `ORDER BY`, `WHERE`, or other SQL positions where allowed, depending on its return type and constraints.

### 2.2. A Procedure Is a Standalone Call

~~~sql
CALL xac_nhan_don(101);
~~~

You cannot treat a PostgreSQL stored procedure as a scalar function:

~~~sql
-- Invalid if xac_nhan_don is a PROCEDURE:
-- SELECT xac_nhan_don(101);
-- SELECT * FROM don_hang WHERE id = xac_nhan_don(101);
~~~

The `CALL` syntax instructs the DBMS to execute **the procedure as an action**. If a procedure needs to return data, the DBMS provides dedicated mechanisms: OUT/INOUT parameters, result sets, cursors, or intermediate objects, rather than automatically returning a single value like a scalar function.

### 2.3. Table-Returning Functions Can Appear in FROM

Not every function returns only **a single cell**. PostgreSQL and other systems support **table-valued/set-returning functions**:

~~~sql
SELECT *
FROM tim_don_theo_trang_thai('MOI');
~~~

Here the function participates as a data source in `FROM`. It is still a function, not a procedure merely because it returns multiple rows.

## 3. PostgreSQL Hands-On Dataset

To keep the examples self-contained, create a separate schema in a **test database**. Appropriate `CREATE` privileges are required. Do not run on a production database unless object names and permissions are controlled.

~~~sql
CREATE SCHEMA bai335;

CREATE TABLE bai335.don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ten_khach TEXT NOT NULL,
    tong_tien NUMERIC(12,2) NOT NULL CHECK (tong_tien >= 0),
    trang_thai TEXT NOT NULL DEFAULT 'MOI'
        CHECK (trang_thai IN ('MOI', 'DA_XAC_NHAN', 'DA_HUY')),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO bai335.don_hang (ten_khach, tong_tien, trang_thai)
VALUES
    ('An',   250000, 'MOI'),
    ('Bình', 780000, 'MOI'),
    ('Chi', 1450000, 'DA_XAC_NHAN'),
    ('Dung', 90000, 'MOI');

SELECT id, ten_khach, tong_tien, trang_thai
FROM bai335.don_hang
ORDER BY id;
~~~

The IDs are generated by the database; **do not assume the sequence starts at 1** when running on a database with prior history or a different sequence. When run from a fresh schema with the default identity, they are typically 1–4.

| Column | Role |
| --- | --- |
| `id` | Primary key generated by the database |
| `ten_khach` | Input data |
| `tong_tien` | Value computed/checked by functions |
| `trang_thai` | Value that a procedure can update |
| `tao_luc` | Timestamp assigned by the database default |

The hands-on section uses the fully qualified name `bai335.don_hang` so it does not depend on `search_path`.

**Cleanup after the lesson:** on a test database, and after confirming this schema contains only demo data, you can run `DROP SCHEMA bai335 CASCADE;` to remove all lesson objects. That command **deletes data**; do not run it on any schema outside this exercise.

## 4. SQL Functions: Encapsulating Expressions with LANGUAGE SQL

The first function computes the discounted price from a percentage rate.

~~~sql
CREATE FUNCTION bai335.tinh_gia_sau_giam(
    p_gia NUMERIC,
    p_ty_le NUMERIC
)
RETURNS NUMERIC
LANGUAGE sql
IMMUTABLE
STRICT
AS $$
    SELECT round(p_gia * (1 - p_ty_le / 100), 2);
$$;
~~~

Test calls:

~~~sql
SELECT bai335.tinh_gia_sau_giam(500000, 10) AS gia_moi;

SELECT
    id,
    ten_khach,
    tong_tien,
    bai335.tinh_gia_sau_giam(tong_tien, 15) AS gia_sau_giam_15
FROM bai335.don_hang
ORDER BY id;
~~~

The result of the first calculation is **450000.00**; the row results depend on each order's `tong_tien`.

### 4.1. Breaking Down Each Part

- `CREATE FUNCTION bai335.tinh_gia_sau_giam(...)` creates a function in schema `bai335`.
- `p_gia NUMERIC, p_ty_le NUMERIC` are the two input parameters.
- `RETURNS NUMERIC` declares the return type.
- `LANGUAGE sql` specifies that **the body uses the SQL language**.
- `AS $$ ... $$` wraps the body in a dollar-quoted string, avoiding excessive escaping of single quotes.
- `IMMUTABLE` informs the planner that identical inputs always yield the same output and do not depend on external data or volatility.
- `STRICT` in PostgreSQL causes the function **not to execute its body when any argument is NULL**; the result is NULL.

This function **does not automatically validate the 0–100 rate**. It only evaluates the formula. If the application needs to reject negative prices or invalid rates, validation rules must be added, for example using a procedural function with `RAISE EXCEPTION`.

### 4.2. A Function Does Not Need Variables or IF If an Expression Suffices

For a pricing calculation with a simple formula, writing `LANGUAGE sql` is usually concise and close to standard SQL:

~~~sql
SELECT round(500000 * (1 - 10 / 100.0), 2);
~~~

A function helps with **reuse, naming business rules, and granting appropriate permissions**. However, a function carries a maintenance obligation: changing the formula requires version management and checking every call site.

### 4.3. IMMUTABLE, STABLE, and VOLATILE Are Promises to the PostgreSQL Planner

| Classification | General Meaning | Example |
| --- | --- | --- |
| `IMMUTABLE` | Same parameters always produce the same result, independent of external changes | Pure arithmetic operations |
| `STABLE` | Result may depend on database state but remains stable within the appropriate statement snapshot | Reading a reference table inside a function |
| `VOLATILE` | Result/effect can change on each call; must be evaluated carefully | Random number generators, DML, sequence calls |

**Do not declare IMMUTABLE just to force optimization.** If the function actually reads a price table that can change over time, misdeclaring it can cause the planner to cache or fold results in ways that are no longer business-correct.

### 4.4. SQL-Language Function Does Not Mean Every Function Is Always Read-Only

In PostgreSQL, a `LANGUAGE SQL` function can contain multiple SQL statements under valid conditions, and a function declared `VOLATILE` can perform write operations within the DBMS's limits. The **SQL-language** label only indicates **how the body is written**, not “guaranteed pure with no side effects”.

Conversely, a function written in `plpgsql` can also be **completely pure**, merely computing a number and returning a result. Do not equate **language** with **state-mutation capability**.

## 5. SQL Functions Returning a Set of Rows: RETURNS TABLE

PostgreSQL supports `RETURNS TABLE(...)`, which is well suited for encapsulating queries that return multiple rows.

~~~sql
CREATE FUNCTION bai335.tim_don_theo_trang_thai(
    p_trang_thai TEXT
)
RETURNS TABLE (
    id BIGINT,
    ten_khach TEXT,
    tong_tien NUMERIC,
    tao_luc TIMESTAMPTZ
)
LANGUAGE sql
STABLE
AS $$
    SELECT
        d.id,
        d.ten_khach,
        d.tong_tien,
        d.tao_luc
    FROM bai335.don_hang AS d
    WHERE d.trang_thai = p_trang_thai;
$$;
~~~

How to call it:

~~~sql
SELECT *
FROM bai335.tim_don_theo_trang_thai('MOI')
ORDER BY id;
~~~

The initial output includes orders with status MOI (An, Bình, Dung); row ordering is determined by the **outer ORDER BY**.

### 5.1. Why Use FROM?

The function returns **multiple rows and multiple columns**. `FROM bai335.tim_don_theo_trang_thai('MOI')` lets the DBMS treat the function output as a row source:

~~~sql
SELECT ten_khach, tong_tien
FROM bai335.tim_don_theo_trang_thai('MOI')
WHERE tong_tien >= 200000
ORDER BY tong_tien DESC;
~~~

Some SQL-language functions can be **inlined** by the planner into the calling query when conditions are met, enabling optimization across the function boundary. However, **not every function is guaranteed to be inlined**, especially when its attributes, structure, or behavior do not qualify. You must inspect the actual execution plan.

### 5.2. A Table-Returning Function Is Not the Same as a View

A `VIEW` typically fixes a query structure and is queried like a table:

~~~sql
SELECT * FROM bai335.view_don_moi;
~~~

A table-valued function can **accept parameters**:

~~~sql
SELECT * FROM bai335.tim_don_theo_trang_thai('MOI');
SELECT * FROM bai335.tim_don_theo_trang_thai('DA_XAC_NHAN');
~~~

It is closer to a “parameterized query”. If you do not need reusable logic or parameters, a view or direct SQL may be simpler.

## 6. Procedural Functions: Functions Written in PL/pgSQL

Suppose we need to classify orders by amount:

- Under 200,000: `THUONG`.
- From 200,000 to under 1,000,000: `TIEU_CHUAN`.
- From 1,000,000 and above: `VIP`.
- If the parameter is NULL: return NULL.
- Reject negative prices.

PL/pgSQL expresses conditional logic using variables, `IF`, `ELSIF`, and `RAISE EXCEPTION`:

~~~sql
CREATE FUNCTION bai335.xep_hang_don(
    p_tong_tien NUMERIC
)
RETURNS TEXT
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    IF p_tong_tien IS NULL THEN
        RETURN NULL;
    ELSIF p_tong_tien < 0 THEN
        RAISE EXCEPTION 'Total amount cannot be negative: %', p_tong_tien;
    ELSIF p_tong_tien >= 1000000 THEN
        RETURN 'VIP';
    ELSIF p_tong_tien >= 200000 THEN
        RETURN 'TIEU_CHUAN';
    ELSE
        RETURN 'THUONG';
    END IF;
END;
$$;
~~~

Calls:

~~~sql
SELECT bai335.xep_hang_don(1500000) AS xep_hang;

SELECT
    id,
    ten_khach,
    tong_tien,
    bai335.xep_hang_don(tong_tien) AS nhom_don
FROM bai335.don_hang
ORDER BY id;
~~~

### 6.1. Why Is This Still a Function?

The object is created with `CREATE FUNCTION`, has `RETURNS TEXT`, and is called inside `SELECT`. It **does not become a stored procedure** just because it contains `BEGIN ... END` or `IF`.

The following pair shows the boundary:

~~~sql
SELECT bai335.xep_hang_don(500000); -- Function.
-- CALL bai335.xep_hang_don(500000); -- Wrong object kind.
~~~

### 6.2. Local Variables with DECLARE

Example calculating a discount by customer type:

~~~sql
CREATE FUNCTION bai335.tinh_thanh_tien(
    p_gia NUMERIC,
    p_loai_khach TEXT
)
RETURNS NUMERIC
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
    v_ty_le NUMERIC := 0;
    v_ket_qua NUMERIC;
BEGIN
    IF p_gia IS NULL THEN
        RETURN NULL;
    END IF;

    IF p_gia < 0 THEN
        RAISE EXCEPTION 'Price must be >= 0';
    END IF;

    IF p_loai_khach = 'VIP' THEN
        v_ty_le := 15;
    ELSIF p_loai_khach = 'THAN_THIET' THEN
        v_ty_le := 5;
    ELSE
        v_ty_le := 0;
    END IF;

    v_ket_qua := round(p_gia * (1 - v_ty_le / 100), 2);
    RETURN v_ket_qua;
END;
$$;
~~~

Examples:

~~~sql
SELECT bai335.tinh_thanh_tien(800000, 'VIP');        -- 680000.00
SELECT bai335.tinh_thanh_tien(800000, 'THAN_THIET'); -- 760000.00
SELECT bai335.tinh_thanh_tien(800000, 'KHAC');      -- 800000.00
~~~

**Key keywords:** `DECLARE` declares variables; `:=` assigns values; `IF/ELSIF/ELSE` handles conditions; `RETURN` exits and returns the function's value.

### 6.3. Can It Be Written with CASE in SQL?

Many simple branching rules can also be written in a LANGUAGE SQL function using `CASE`:

~~~sql
CREATE FUNCTION bai335.xep_hang_don_sql(
    p_tong_tien NUMERIC
)
RETURNS TEXT
LANGUAGE sql
IMMUTABLE
AS $$
    SELECT CASE
        WHEN p_tong_tien IS NULL THEN NULL
        WHEN p_tong_tien >= 1000000 THEN 'VIP'
        WHEN p_tong_tien >= 200000 THEN 'TIEU_CHUAN'
        ELSE 'THUONG'
    END;
$$;
~~~

This example **does not throw an error for negative prices**, unlike the PL/pgSQL function above. Two functions may have the same output shape yet **different business contracts**. Choose LANGUAGE SQL when an SQL expression expresses the logic clearly; use PL/pgSQL when you need error checking, variables, loops, or multiple steps.

## 7. PL/pgSQL Functions Reading Tables: SELECT ... INTO

A function can read database data and return a result:

~~~sql
CREATE FUNCTION bai335.lay_tong_don(
    p_don_id BIGINT
)
RETURNS NUMERIC
LANGUAGE plpgsql
STABLE
AS $$
DECLARE
    v_tong NUMERIC;
BEGIN
    SELECT d.tong_tien
      INTO v_tong
    FROM bai335.don_hang AS d
    WHERE d.id = p_don_id;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    RETURN v_tong;
END;
$$;
~~~

Call:

~~~sql
SELECT bai335.lay_tong_don(1);
~~~

For a nonexistent ID, the example returns NULL. However, keep these points clear:

- In PL/pgSQL, `SELECT ... INTO v_tong` **assigns the SELECT result to a variable**, unlike the table-creation `SELECT INTO` syntax in other SQL contexts.
- `FOUND` reflects the status of the most recent SQL operation according to PL/pgSQL rules.
- `STABLE` is appropriate when the function only reads data using the statement snapshot and does not write; it does **not** mean the table cannot change between transactions.
- Querying a table one ID at a time via a function across millions of rows can incur repeated overhead; for set-based reporting, a direct JOIN is usually clearer and easier to optimize.

### 7.1. SELECT INTO and Handling Multiple Rows

If a SELECT can return multiple rows, a scalar function needs an explicit row-selection rule: `ORDER BY ... LIMIT 1`, a UNIQUE constraint, or `SELECT ... INTO STRICT` to require exactly one row where appropriate. Never let it arbitrarily pick a row and call that a business result.

## 8. Procedural Functions with Loops and RETURN NEXT

PL/pgSQL supports loops and returning multiple rows:

~~~sql
CREATE FUNCTION bai335.tao_day_so(
    p_tu INTEGER,
    p_den INTEGER
)
RETURNS SETOF INTEGER
LANGUAGE plpgsql
IMMUTABLE
AS $$
DECLARE
    v_i INTEGER;
BEGIN
    IF p_tu IS NULL OR p_den IS NULL THEN
        RETURN;
    END IF;

    IF p_den - p_tu > 100 THEN
        RAISE EXCEPTION 'Range too large';
    END IF;

    FOR v_i IN p_tu..p_den LOOP
        RETURN NEXT v_i;
    END LOOP;

    RETURN;
END;
$$;
~~~

Call:

~~~sql
SELECT *
FROM bai335.tao_day_so(3, 6);
~~~

Result: **3, 4, 5, 6** per the example rule. `RETURN NEXT` appends a row to the result set; `RETURN` finishes the function.

**Design note:** this example only teaches procedural function syntax. If you only need to generate a number sequence, PostgreSQL provides `generate_series(3,6)`, which is more efficient and clearer. Do not convert a set-based operation already built into SQL into a manual loop without good reason.

## 9. Stored Procedures: Encapsulating Multi-Step Workflows

Let's define a procedure that confirms an order from `MOI` to `DA_XAC_NHAN`. The workflow is valid only when exactly one order is currently in status MOI.

~~~sql
CREATE PROCEDURE bai335.xac_nhan_don(
    IN p_don_id BIGINT
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_so_hang BIGINT;
BEGIN
    UPDATE bai335.don_hang
    SET trang_thai = 'DA_XAC_NHAN'
    WHERE id = p_don_id
      AND trang_thai = 'MOI';

    GET DIAGNOSTICS v_so_hang = ROW_COUNT;

    IF v_so_hang <> 1 THEN
        RAISE EXCEPTION
            'Order % does not exist or is not in MOI status',
            p_don_id;
    END IF;
END;
$$;
~~~

Calling it in PostgreSQL:

~~~sql
CALL bai335.xac_nhan_don(1);

SELECT id, trang_thai
FROM bai335.don_hang
WHERE id = 1;
~~~

If ID 1 is an order in MOI, the CALL statement transitions its status to DA_XAC_NHAN. If called again with the same ID, `WHERE ... trang_thai='MOI'` no longer matches, so the procedure raises an error.

### 9.1. Why Use CREATE PROCEDURE?

The operation's contract is to **perform a business state transition**, not to “compute a value that can be nested in a SELECT”. The caller requests an action:

~~~sql
CALL bai335.xac_nhan_don(1);
~~~

Instead of:

~~~sql
SELECT bai335.xac_nhan_don(1); -- Wrong: the object is a PROCEDURE.
~~~

A procedure can read, validate, write across multiple tables, write audit logs, or invoke other routines. However, a PostgreSQL PL/pgSQL function **can** also execute DML; the main distinction lies in **the object kind / invocation contract and transaction-control capability under permitted conditions**, not “functions never write, procedures always write”.

### 9.2. Atomicity Does Not Automatically Come from the Name PROCEDURE

The procedure above **contains no COMMIT**. If the application runs:

~~~sql
BEGIN;

CALL bai335.xac_nhan_don(2);

-- Additional checks can happen here.
ROLLBACK;
~~~

then confirming order 2 is **canceled**. If ROLLBACK is replaced with COMMIT, the operation is persisted.

**CALL does not implicitly COMMIT when executed inside a caller's explicit transaction.** In autocommit mode, completing a CALL statement successfully may result in a commit according to client/server transaction management. The actual boundary depends on the calling context and the DBMS.

### 9.3. GET DIAGNOSTICS and Affected Row Count

`GET DIAGNOSTICS v_so_hang = ROW_COUNT` in PL/pgSQL retrieves the number of rows affected by the preceding SQL statement according to PostgreSQL semantics. It helps detect calls with an invalid ID or wrong status.

Failing to check the row count can cause a procedure to report “success” even when UPDATE modified zero rows. In business workflows, **0 affected rows** must have a defined meaning: an error, a no-op, or idempotent success.

## 10. Returning an ID from a Procedure Using INOUT in PostgreSQL

It is not true that a procedure “can never return data”. PostgreSQL supports parameter modes, including `INOUT`.

~~~sql
CREATE PROCEDURE bai335.them_don(
    IN p_ten_khach TEXT,
    IN p_tong_tien NUMERIC,
    INOUT p_id BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_tong_tien IS NULL OR p_tong_tien < 0 THEN
        RAISE EXCEPTION 'Invalid total amount';
    END IF;

    INSERT INTO bai335.don_hang (ten_khach, tong_tien)
    VALUES (p_ten_khach, p_tong_tien)
    RETURNING id INTO p_id;
END;
$$;
~~~

Calling in a PostgreSQL session that supports this syntax:

~~~sql
CALL bai335.them_don('Hà', 350000, NULL);
~~~

The CALL statement can return a row containing the newly generated `p_id`. `INOUT` is a parameter that both receives an input value and can be assigned an output value; here the initial input is NULL and is replaced with the new ID.

**Distinction:**

- A scalar function has `RETURNS BIGINT`; typically called via `SELECT f(...)`.
- A procedure uses `INOUT p_id` (or `OUT` depending on version/mechanism), invoked via `CALL`.
- SQL Server, Oracle, and MySQL bind OUTPUT/OUT parameters differently.

If you want an API to “insert an order and return the ID”, in PostgreSQL you often **do not need any routine at all**:

~~~sql
INSERT INTO bai335.don_hang (ten_khach, tong_tien)
VALUES ('Khanh', 350000)
RETURNING id;
~~~

This is usually the simplest solution when the operation is just a single INSERT that needs the generated key.

## 11. Functions Can Also Write Data in PostgreSQL

A rigid misconception is “function = SELECT only, procedure = UPDATE”. That **is not true across every DBMS**.

For example, PostgreSQL allows a `VOLATILE` PL/pgSQL function to insert an order and return the ID:

~~~sql
CREATE FUNCTION bai335.them_don_function(
    p_ten TEXT,
    p_tong NUMERIC
)
RETURNS BIGINT
LANGUAGE plpgsql
VOLATILE
AS $$
DECLARE
    v_id BIGINT;
BEGIN
    INSERT INTO bai335.don_hang (ten_khach, tong_tien)
    VALUES (p_ten, p_tong)
    RETURNING id INTO v_id;

    RETURN v_id;
END;
$$;
~~~

Call:

~~~sql
SELECT bai335.them_don_function('Lan', 410000) AS id_moi;
~~~

This is still a **function** despite performing DML. However, it carries important consequences:

1. Calling it from SELECT **has side effects**; readers of the SQL statement might not expect it to insert rows.
2. Calling it per row in a large SELECT can execute many write operations.
3. A function performing DML must never be marked `IMMUTABLE` or `STABLE`.
4. Errors raised must be handled within the caller's transaction; the function does not independently COMMIT.
5. SQL Server UDFs have different restrictions on modifying database state; do not port this PostgreSQL example to T-SQL.

**Design recommendation:** when the primary behavior is **commanding a state change**, a procedure or explicit DML statement is usually clearer. Just because PostgreSQL *allows* functions to write data does not mean you *should* implement state-changing business logic as SELECT functions.

## 12. RETURN in Functions vs. Procedure Outputs

### 12.1. Scalar Function

~~~sql
SELECT bai335.xep_hang_don(1500000);
~~~

The function is declared `RETURNS TEXT`, so a valid evaluation returns a single TEXT value (or NULL).

### 12.2. Set-Returning / Table-Valued Function

~~~sql
SELECT *
FROM bai335.tim_don_theo_trang_thai('MOI');
~~~

The function returns a relation with **multiple rows and multiple columns**. This result still belongs to the function category.

### 12.3. Procedure with OUT/INOUT Parameters

~~~sql
CALL bai335.them_don('Hải', 225000, NULL);
~~~

The output can live in declared parameters received by the client via the CALL/driver mechanism. A procedure can also complete a task without returning any rows.

### 12.4. “No RETURNS” Does Not Mean No Output

A SQL Server procedure can return multiple result sets via SELECT statements inside its body and provide OUTPUT parameters or a return status. An Oracle procedure has OUT parameters/cursors. A PostgreSQL procedure does not return arbitrary result sets from bare SELECT statements the way SQL Server does; it uses OUT/INOUT and mechanisms such as cursors under its own rules.

Do not rely on the `RETURN` keyword alone to decide whether a routine is a function or a procedure. Inspect the **object definition** (`CREATE FUNCTION` vs. `CREATE PROCEDURE`), **result contract**, and **invocation mechanism**.

## 13. Multi-Operation Workflows: Procedural Function or Stored Procedure?

Imagine a business workflow for **creating an order and writing an audit log**. It needs to:

1. Verify that the amount is non-negative.
2. Insert the order.
3. Insert the order-creation log entry.
4. Return the newly created order ID.
5. If any mandatory step fails, leave no partial data persisted.

A PostgreSQL procedure can be used:

~~~sql
CREATE TABLE bai335.nhat_ky_don (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    don_hang_id BIGINT NOT NULL REFERENCES bai335.don_hang(id),
    hanh_dong TEXT NOT NULL,
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE PROCEDURE bai335.tao_don_co_nhat_ky(
    IN p_ten TEXT,
    IN p_tong NUMERIC,
    INOUT p_id BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    IF p_ten IS NULL OR btrim(p_ten) = ''
       OR p_tong IS NULL OR p_tong < 0 THEN
        RAISE EXCEPTION 'Invalid order data';
    END IF;

    INSERT INTO bai335.don_hang (ten_khach, tong_tien)
    VALUES (p_ten, p_tong)
    RETURNING id INTO p_id;

    INSERT INTO bai335.nhat_ky_don (don_hang_id, hanh_dong)
    VALUES (p_id, 'TAO_DON');
END;
$$;
~~~

Running inside a transaction:

~~~sql
BEGIN;
CALL bai335.tao_don_co_nhat_ky('Mai', 620000, NULL);

-- Observe the changes within this transaction.
SELECT id, ten_khach, tong_tien
FROM bai335.don_hang
WHERE ten_khach = 'Mai';

SELECT n.id, n.don_hang_id, n.hanh_dong
FROM bai335.nhat_ky_don AS n
JOIN bai335.don_hang AS d ON d.id = n.don_hang_id
WHERE d.ten_khach = 'Mai';

ROLLBACK;
~~~

Because there is no COMMIT, both INSERTs performed by the procedure are rolled back. If replaced by COMMIT after verification, both the order and the log entry are committed in a single transaction.

### 13.1. Why Not Write a Scalar Function to Do Everything?

In PostgreSQL, you could write a similar `VOLATILE` function and `SELECT` the ID. However, using a procedure for a workflow that mutates multiple tables makes the **operational intent** explicit. If such a function were used inside a SELECT expression over multiple rows, its side effects could surprise readers or execute multiple times unexpectedly.

Still, this is a **style/architecture recommendation**, not a rule forbidding PL/pgSQL functions from writing data in PostgreSQL.

### 13.2. Does a Procedure Automatically Guarantee Atomicity Between Two INSERTs?

The two INSERT statements run inside the **same transaction** as the CALL; if an unhandled error causes the statement/transaction to fail, there should not be a “half-success” committed silently. However, a stored procedure **does not automatically guarantee safety across all DBMSs** if it contains exception handling, explicit COMMITs, autonomous transactions, or external operations outside the database. You must examine the specific transaction definitions and error-handling behavior.

## 14. Transaction Control: A Key Difference with Conditions

No universal statement like “procedures can always COMMIT” or “functions always open a new transaction” holds across all DBMSs. Each engine must be examined individually.

### 14.1. PostgreSQL Functions Cannot Use COMMIT/ROLLBACK Inside

A normal PostgreSQL `LANGUAGE plpgsql` function **cannot arbitrarily terminate the caller's transaction** using `COMMIT` or `ROLLBACK`. The function executes inside the transaction containing the SQL statement that called it.

Therefore:

~~~sql
BEGIN;
SELECT bai335.them_don_function('Nhã', 500000);
ROLLBACK;
~~~

does not persist the new row permanently: the INSERT inside the function is rolled back along with the transaction.

### 14.2. PostgreSQL Procedures Can Control Transactions Under Suitable Conditions

PostgreSQL supports transaction control inside a procedure invoked via `CALL` (and in DO blocks) **only when invocation-context constraints are satisfied**. Typically, it must be a **top-level CALL permitted to control transactions**, not nested inside an explicit transaction block started by the client; nested CALL/DO chains must also satisfy restrictions. Procedures defined with `SECURITY DEFINER` or attached `SET` clauses have transaction-control restrictions; transactions also cannot be ended inside a block with an active subtransaction from an `EXCEPTION` clause.

Example **illustrating the behavior**—do not run concurrently with the transaction examples above:

~~~sql
-- Run only when top-level CALL is allowed and permitted by the DBMS:
CREATE PROCEDURE bai335.moc_giao_dich_demo()
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO bai335.don_hang (ten_khach, tong_tien)
    VALUES ('GiaoDichTuThuTuc', 100000);

    COMMIT;
END;
$$;

-- Call at top-level, NOT inside an explicit BEGIN ... COMMIT:
-- CALL bai335.moc_giao_dich_demo();
~~~

**Do not execute this illustrative CALL inside an already-open transaction** if you expect the internal COMMIT to work. And do not design procedures that self-COMMIT when the caller needs a multi-step update sequence to be atomic; doing so breaks the caller's transaction control.

### 14.3. MySQL Procedures and SQL Server Procedures

MySQL stored procedures can use appropriate transaction-control statements in supported contexts; MySQL **stored functions** are restricted with respect to transaction control and several other operations.

SQL Server stored procedures typically execute within the caller's transaction or manage BEGIN TRANSACTION/COMMIT/ROLLBACK if designed to do so. When a stored procedure is called inside a caller's transaction, performing COMMIT/ROLLBACK inside must account for `@@TRANCOUNT`, `XACT_STATE()`, and the transaction ownership contract. Never assume every procedure automatically self-commits.

### 14.4. Oracle

Oracle PL/SQL procedures and functions have their own transaction syntax and capabilities. A function called from an SQL query is subject to important restrictions on DML/transaction side effects. Oracle also has **autonomous transactions**, which are a special mechanism, not the default behavior of functions or procedures.

### 14.5. Summary Table to Remember

| Question | Accurate Answer |
| --- | --- |
| Can a PostgreSQL function independently COMMIT? | No, not via regular COMMIT/ROLLBACK inside the function body. |
| Can a PostgreSQL procedure always COMMIT? | **No**; it depends on the CALL context and definition constraints. |
| Can calling a procedure inside BEGIN followed by ROLLBACK undo its changes? | **Yes**, if the procedure does not and cannot independently terminate the transaction. |
| Does a procedure automatically start a new transaction? | **Not a general rule**. |
| Does an OUT parameter make data durable? | No; it is only a mechanism for returning results. |
| Can a MySQL stored function use transaction control like a procedure? | No; restricted under MySQL stored function rules. |

## 15. Error Handling: IF, EXCEPTION, and Transaction State

One advantage of a procedural language is conditional branching and error handling:

~~~sql
CREATE FUNCTION bai335.chia_an_toan(
    p_tu_so NUMERIC,
    p_mau_so NUMERIC
)
RETURNS NUMERIC
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    IF p_mau_so IS NULL OR p_mau_so = 0 THEN
        RAISE EXCEPTION 'Denominator must be non-zero';
    END IF;

    RETURN p_tu_so / p_mau_so;
END;
$$;
~~~

This function enables explicit error rules, though calling it in a SELECT over many rows can cause **the entire statement to fail** if any row triggers the exception. That is part of the function's contract.

### 15.1. EXCEPTION Blocks and PostgreSQL Subtransactions

In PL/pgSQL, a block with an `EXCEPTION` clause uses a subtransaction mechanism to roll back changes made inside that block when an error is caught. Illustrative example:

~~~sql
CREATE PROCEDURE bai335.thu_ghi_nhat_ky(
    IN p_don_id BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    BEGIN
        INSERT INTO bai335.nhat_ky_don (don_hang_id, hanh_dong)
        VALUES (p_don_id, 'THU_NHAT_KY');
    EXCEPTION WHEN foreign_key_violation THEN
        RAISE NOTICE 'Could not write log: order does not exist';
    END;
END;
$$;
~~~

If `p_don_id` does not exist, the INSERT violates the FK constraint, the inner block is rolled back, and a NOTICE is emitted; the outer transaction can continue. However, **catching and discarding an error** is valid only if the business rules genuinely allow skipping the log step. If logging is mandatory, let the error propagate so the caller rolls back the transaction.

### 15.2. Do Not Use EXCEPTION as an Unconditional Catch-All try/catch

- Do not swallow connection losses, critical timeouts, or errors leaving the transaction in an invalid state.
- Do not return a fake success value when DML did not actually succeed.
- Do not use exceptions for normal control flow when a simple `IF` condition suffices.
- If retries are needed, evaluate idempotency and transaction isolation.
- In PostgreSQL, every EXCEPTION block carries overhead; do not create millions of subtransactions when a workload can be handled set-based.

## 16. Functions in WHERE and ORDER BY: Correctness First, Optimization Second

A function can be used inside a predicate:

~~~sql
SELECT id, tong_tien
FROM bai335.don_hang
WHERE bai335.xep_hang_don(tong_tien) = 'VIP';
~~~

However, the `tong_tien` column is wrapped in a **function expression**. A standard B-tree index on `tong_tien` will not necessarily be leveraged the same way as writing:

~~~sql
SELECT id, tong_tien
FROM bai335.don_hang
WHERE tong_tien >= 1000000;
~~~

If the VIP requirement always matches that rule, the direct predicate is clearer and can leverage an index on `tong_tien`.

### 16.1. An Expression Index May Be Appropriate

PostgreSQL supports expression indexes:

~~~sql
CREATE INDEX idx_don_hang_xep_hang
ON bai335.don_hang (
    bai335.xep_hang_don(tong_tien)
);
~~~

Because `xep_hang_don` is declared `IMMUTABLE` and truly depends only on its input, creating an expression index can be appropriate. However, indexes add write overhead; often `WHERE tong_tien >= 1000000` with a regular B-tree index is simpler.

If a function **reads other tables**, varies over time, or has side effects, **never falsely declare it IMMUTABLE** just to use it in an index.

### 16.2. A Function May Be Called Multiple Times

A scalar function in SELECT can be evaluated across many rows. Do not assume the engine calls it **only once** simply because the SQL statement writes the function name once. The planner may inline, fold, skip, or reorder evaluation of valid expressions according to SQL semantics.

For functions with side effects, never rely on call counts or evaluation order based solely on how the SQL is written:

~~~sql
SELECT bai335.them_don_function('Single call', 100000)
FROM bai335.don_hang;
~~~

If the source query has multiple rows, this example risks inserting multiple orders. That is an important reason to **place write operations in explicit DML or procedures** rather than scattering side-effecting functions inside SELECT.

## 17. Security: EXECUTE Privileges and SECURITY DEFINER

A routine can act as an authorization boundary: the application is granted permission to **invoke a specific operation** rather than updating arbitrary tables directly.

### 17.1. PostgreSQL EXECUTE Privilege

Example:

~~~sql
-- Illustration using a hypothetical app_role, not created in this lesson.
GRANT EXECUTE ON FUNCTION bai335.xep_hang_don(NUMERIC)
TO app_role;

GRANT EXECUTE ON PROCEDURE bai335.xac_nhan_don(BIGINT)
TO app_role;
~~~

The grant syntax must match the routine kind and signature. The `EXECUTE` privilege **does not automatically** ensure the caller has access to underlying tables if the routine runs with invoker rights; nor does it automatically bypass row-level security mechanisms.

### 17.2. SECURITY INVOKER and SECURITY DEFINER

PostgreSQL functions/procedures have execution-privilege attributes such as `SECURITY INVOKER` (a sensible default) and `SECURITY DEFINER`. With definer rights, the code can run with the privileges of the routine owner, which is highly sensitive when accessing multi-tenant data.

Common risks:

- Using unqualified table names that `search_path` can redirect to unintended objects.
- Dynamic SQL concatenating input data without safe quoting/binding.
- Procedures failing to verify `to_chuc_id` or record ownership.
- Granting EXECUTE too broadly on routines capable of modifying sensitive data.

With SECURITY DEFINER in PostgreSQL, lock down `search_path` per security best practices, control user-writable schemas, use schema-qualified object names, and avoid interpolating input as raw strings in SQL.

### 17.3. Dynamic SQL and SQL Injection

In PL/pgSQL, when dynamic SQL is genuinely required:

~~~sql
-- Conceptual PL/pgSQL example, not a complete function:
EXECUTE format(
    'SELECT count(*) FROM %I.%I',
    p_schema,
    p_table
)
INTO v_count;
~~~

`format('%I', ...)` quotes identifiers. Meanwhile, **data values** should be passed as parameters via `USING` whenever possible rather than string concatenation:

~~~sql
EXECUTE format('SELECT count(*) FROM %I.%I WHERE id = $1',
               p_schema, p_table)
INTO v_count
USING p_id;
~~~

You must still verify **permissions on the selected table**, not merely quote identifiers. SQL injection is prevented through input interface constraints, proper type-safe quoting/binding, and the principle of least privilege—not merely by moving all SQL into stored procedures.

### 17.4. Other DBMSs

- MySQL has `SQL SECURITY DEFINER`/`INVOKER` for routines.
- SQL Server supports EXECUTE permissions, ownership chaining, and `EXECUTE AS` contexts.
- Oracle has definer/invoker rights via `AUTHID DEFINER`/`CURRENT_USER`.
- SQLite UDFs are typically registered by the application and follow the application/connection permission model rather than SQL-stored routines like PostgreSQL.

## 18. Stored Routines Do Not Replace Application Validation and Transaction Management

Encapsulating logic in the DB **does not absolve the application of responsibility**:

- Authenticating users and tenant scope;
- Validating input before sending it;
- Binding parameters instead of concatenating strings;
- Handling errors and transaction/connection lifecycle;
- Writing appropriate business logs;
- Preventing duplicate calls that cause repeated side effects;
- Checking returned data and affected row counts.

For example, the `xac_nhan_don` procedure checks only status, not **whether the caller is authorized to confirm orders for that organization**. A multi-tenant system requires permission enforcement at the DB layer or verified context checks, rather than blindly trusting an ID supplied by the client.

### 18.1. Idempotency for Write Operations

If the same create-order request is retried after a timeout, a routine that simply performs an INSERT can create **two orders**:

~~~sql
CALL bai335.them_don('Hà', 350000, NULL);
CALL bai335.them_don('Hà', 350000, NULL);
~~~

Those are two calls creating new data, not automatically safe retries. A unique idempotency/business key and a duplicate-request handling policy are required, regardless of whether the logic lives in a procedure or in application code.

## 19. Performance: Set-Based SQL vs. Procedural Row-by-Row

A core principle in relational databases is to **prefer set-based processing** whenever the problem permits.

### 19.1. A Single Set-Based UPDATE

~~~sql
UPDATE bai335.don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE trang_thai = 'MOI'
  AND tong_tien >= 500000;
~~~

The SQL statement expresses the entire set of rows to update. The planner can choose an index/scan and optimize across the set.

### 19.2. Row-by-Row Update Loop

~~~sql
-- Illustrative PL/pgSQL pattern, not the default choice:
FOR v_id IN
    SELECT id
    FROM bai335.don_hang
    WHERE trang_thai = 'MOI'
      AND tong_tien >= 500000
LOOP
    UPDATE bai335.don_hang
    SET trang_thai = 'DA_XAC_NHAN'
    WHERE id = v_id;
END LOOP;
~~~

This snippet must live inside a PL/pgSQL routine body. It can generate **many DML statements** and per-iteration overhead, whereas the problem can be solved by a single UPDATE.

**Not every loop is bad:** some workflows genuinely need per-step decisions, complex logic calls, or per-unit stop/recovery handling. Yet when merely transitioning statuses based on a predicate, set-based SQL is usually clearer and offers better performance potential.

### 19.3. SQL Functions Can Be Inlined; Procedural Functions Are Harder to Optimize Across Layers

PostgreSQL can inline certain SQL-language functions when constraints are satisfied, enabling predicate pushdown and join optimizations. A complex PL/pgSQL function is generally invoked as a separate routine, and the outer query planner cannot inspect all internal conditions in the same way.

However, **not every SQL function is inlined**, and procedural functions still have their own plan-caching and optimization mechanisms. Conclusions should be grounded in `EXPLAIN (ANALYZE, BUFFERS)` and a representative workload.

### 19.4. N+1 Routine Calls

If application code calls a table-querying function once per ID across a list of 100,000 IDs, the network round-trips or internal SQL executions can become costly. A single JOIN query against an input/staging table is typically far cheaper than 100,000 separate calls.

**Count the invocations and data volume**, rather than looking only at how fast a single function call runs.

## 20. MySQL/MariaDB: STORED FUNCTION and STORED PROCEDURE

MySQL distinguishes `CREATE FUNCTION` and `CREATE PROCEDURE`; both use MySQL's stored program syntax. It **does not share PostgreSQL's exact LANGUAGE SQL vs. LANGUAGE plpgsql semantics**.

### 20.1. MySQL Stored Function

Example:

~~~sql
CREATE FUNCTION tinh_gia_sau_giam(
    p_gia DECIMAL(12,2),
    p_ty_le DECIMAL(5,2)
)
RETURNS DECIMAL(12,2)
DETERMINISTIC
NO SQL
RETURN ROUND(p_gia * (1 - p_ty_le / 100), 2);
~~~

Call:

~~~sql
SELECT tinh_gia_sau_giam(500000, 10);
~~~

`DETERMINISTIC` describes result consistency for identical inputs; `NO SQL` declares the function's SQL-access characteristic. These are characteristics declared by the author to MySQL, not an automated check proving every function marked deterministic is genuinely pure.

MySQL stored functions have specific restrictions on transaction control, dynamic SQL, returning result sets, and modifying a table already being used by the calling statement; do not copy a PostgreSQL DML function into MySQL expecting it to work.

### 20.2. MySQL Stored Procedure

In tools such as the MySQL command-line client, `DELIMITER` is a **client command** that allows entering a multi-statement routine; it is not an SQL server keyword.

~~~sql
DELIMITER $$

CREATE PROCEDURE xac_nhan_don(IN p_id BIGINT)
BEGIN
    UPDATE don_hang
    SET trang_thai = 'DA_XAC_NHAN'
    WHERE id = p_id
      AND trang_thai = 'MOI';

    IF ROW_COUNT() <> 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Invalid order';
    END IF;
END$$

DELIMITER ;

CALL xac_nhan_don(101);
~~~

Differences from PostgreSQL:

- MySQL does not write `LANGUAGE plpgsql`.
- Procedures use `CALL`.
- Functions are typically called inside `SELECT`.
- Stored procedures support `IN`/`OUT`/`INOUT`.
- Transaction semantics and stored function/procedure restrictions depend on version and storage engine.
- `DELIMITER` is an input directive for the **client**; driver APIs usually send the routine definition as a single statement without DELIMITER syntax.

### 20.3. Returning an OUT Parameter in MySQL

~~~sql
DELIMITER $$

CREATE PROCEDURE dem_don_theo_trang_thai(
    IN p_trang_thai VARCHAR(30),
    OUT p_so_don INT
)
BEGIN
    SELECT COUNT(*)
      INTO p_so_don
    FROM don_hang
    WHERE trang_thai = p_trang_thai;
END$$

DELIMITER ;

CALL dem_don_theo_trang_thai('MOI', @so_don);
SELECT @so_don AS so_don;
~~~

This is a **MySQL** pattern. The user variable `@so_don` is session-scoped; in applications, use the corresponding driver's OUT parameter binding mechanism. Do not use a MySQL OUT parameter like a scalar function by writing `WHERE id = dem_don_theo_trang_thai(...)`.

## 21. SQL Server: Scalar UDFs, Table-Valued UDFs, and Stored Procedures

SQL Server uses **T-SQL**. User-defined functions are commonly divided into **scalar user-defined functions** and **table-valued functions**; procedures are invoked with `EXEC` or `EXECUTE`.

### 21.1. Scalar T-SQL Function

~~~sql
CREATE OR ALTER FUNCTION dbo.XepHangDon(
    @TongTien DECIMAL(18,2)
)
RETURNS NVARCHAR(20)
AS
BEGIN
    DECLARE @KetQua NVARCHAR(20);

    SET @KetQua = CASE
        WHEN @TongTien IS NULL THEN NULL
        WHEN @TongTien >= 1000000 THEN N'VIP'
        WHEN @TongTien >= 200000 THEN N'TIEU_CHUAN'
        ELSE N'THUONG'
    END;

    RETURN @KetQua;
END;
~~~

Call:

~~~sql
SELECT dbo.XepHangDon(1500000) AS XepHang;
~~~

This syntax is for SQL Server and does not run verbatim on PostgreSQL.

### 21.2. Inline Table-Valued Function

~~~sql
CREATE OR ALTER FUNCTION dbo.TimDonTheoTrangThai(
    @TrangThai NVARCHAR(30)
)
RETURNS TABLE
AS
RETURN
(
    SELECT Id, TenKhach, TongTien
    FROM dbo.DonHang
    WHERE TrangThai = @TrangThai
);
~~~

Call:

~~~sql
SELECT *
FROM dbo.TimDonTheoTrangThai(N'MOI');
~~~

Inline TVFs can be integrated cleanly into the query plan by the optimizer; multi-statement TVFs can have different estimation and execution characteristics depending on version. Do not assume every table-valued function is as fast as a direct SELECT.

### 21.3. SQL Server Stored Procedure

~~~sql
CREATE OR ALTER PROCEDURE dbo.XacNhanDon
    @Id BIGINT,
    @SoDong INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.DonHang
    SET TrangThai = N'DA_XAC_NHAN'
    WHERE Id = @Id
      AND TrangThai = N'MOI';

    SET @SoDong = @@ROWCOUNT;
END;
~~~

Call:

~~~sql
DECLARE @DaDoi INT;

EXEC dbo.XacNhanDon
    @Id = 101,
    @SoDong = @DaDoi OUTPUT;

SELECT @DaDoi AS SoDongDaCapNhat;
~~~

A T-SQL procedure can return **result sets** from SELECT, use OUTPUT parameters, and return a status via RETURN. None of this makes it a function that can be placed inside a SELECT expression.

### 21.4. SQL Server UDFs Are Restricted Against Side Effects

You cannot freely UPDATE regular tables inside a T-SQL UDF as you can in a PostgreSQL VOLATILE function. SQL Server UDFs restrict modifying database state, dynamic SQL, and certain error/transaction control mechanisms. Procedures are more appropriate for DML workflows.

SQL Server includes **scalar UDF inlining** in supported versions and conditions, which helps optimize some scalar functions. Do not conclude “scalar UDFs are always slow” or “always inlined”; inspect the actual plan.

## 22. Oracle: FUNCTION and PROCEDURE in PL/SQL

Oracle commonly defines routines in **PL/SQL**. Both FUNCTION and PROCEDURE can use variables, `IF`, loops, and exception handling.

### 22.1. Oracle FUNCTION

~~~sql
CREATE OR REPLACE FUNCTION xep_hang_don(
    p_tong_tien IN NUMBER
)
RETURN VARCHAR2
IS
BEGIN
    IF p_tong_tien IS NULL THEN
        RETURN NULL;
    ELSIF p_tong_tien >= 1000000 THEN
        RETURN 'VIP';
    ELSIF p_tong_tien >= 200000 THEN
        RETURN 'TIEU_CHUAN';
    ELSE
        RETURN 'THUONG';
    END IF;
END;
/
~~~

Calling when the function is valid for SQL usage:

~~~sql
SELECT xep_hang_don(1500000) AS xep_hang
FROM dual;
~~~

The `/` is a block execution delimiter in Oracle clients like SQL*Plus/SQLcl, not a standard SQL keyword belonging to the FUNCTION definition itself.

### 22.2. Oracle PROCEDURE with OUT

~~~sql
CREATE OR REPLACE PROCEDURE dem_don(
    p_trang_thai IN VARCHAR2,
    p_so_don OUT NUMBER
)
IS
BEGIN
    SELECT COUNT(*)
      INTO p_so_don
    FROM don_hang
    WHERE trang_thai = p_trang_thai;
END;
/
~~~

Inside a PL/SQL block:

~~~sql
DECLARE
    v_so_don NUMBER;
BEGIN
    dem_don('MOI', v_so_don);
    DBMS_OUTPUT.PUT_LINE(v_so_don);
END;
/
~~~

Oracle procedures are typically invoked from PL/SQL or via a driver's CALL/OUT bind mechanism, not used as functions directly in WHERE. Oracle also provides **packages** to group routines and separate interface from implementation.

### 22.3. Oracle Functions and Side Effects in SELECT

An Oracle PL/SQL function can contain DML in certain contexts, but when **called from an SQL query**, side-effect/transaction rules apply; for instance, you may encounter `ORA-14551: cannot perform a DML operation inside a query`. Do not copy the PostgreSQL “SELECT a function that performs INSERT” pattern into Oracle.

Oracle supports `DETERMINISTIC` on functions for certain optimizations, which is likewise a contract the developer must uphold. Autonomous transactions are a separate mechanism, **not a default recommendation** for bypassing DML restrictions inside functions called from SELECT.

## 23. SQLite: SQL Functions Are Not Necessarily Stored Functions

SQLite provides many built-in functions such as `lower()`, `substr()`, `round()`, and `coalesce()`. Applications can also **register user-defined functions** on a connection via its API (e.g., sqlite3_create_function in C or equivalent interfaces in other languages).

However, SQLite does not provide **CREATE PROCEDURE/CREATE FUNCTION statements in the SQL schema** equivalent to PostgreSQL or MySQL. Thus:

~~~sql
-- Not standard SQLite stored procedure syntax:
-- CREATE PROCEDURE xac_nhan_don(...)
-- BEGIN ... END;
~~~

With SQLite, multi-step logic can be implemented via:

- Direct SQL and **transactions** coordinated by the application;
- **TRIGGER**s for DML-driven reactions within supported limits;
- **User-defined functions** registered by the application;
- Service layers or application code.

A trigger **is not the same as a procedure**: triggers fire automatically on data events, whereas procedures are invoked intentionally via CALL/EXEC. Avoid claiming “every DBMS has stored procedures”.

## 24. Systematic Dialect Comparison

| Feature | PostgreSQL | MySQL/MariaDB | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| User-defined function in database | `CREATE FUNCTION` | `CREATE FUNCTION` | `CREATE FUNCTION` | `CREATE FUNCTION` | Usually registered as application UDF |
| Common body language | SQL, PL/pgSQL, and other supported languages | Stored program SQL | T-SQL | PL/SQL | Application callback |
| Stored procedure | `CREATE PROCEDURE` | `CREATE PROCEDURE` | `CREATE PROCEDURE` | `CREATE PROCEDURE` | No equivalent built-in syntax |
| Calling a procedure | `CALL` | `CALL` | `EXEC`/`EXECUTE` | PL/SQL invocation/CALL depending on context | Application executes SQL statements |
| Scalar function in SELECT | Yes | Yes | Yes | Yes when valid | Built-in/UDF |
| Table-valued function | `RETURNS TABLE`/SETOF | Not generally isomorphic to PostgreSQL | Inline/multi-statement TVF | Table/pipelined function per Oracle syntax | Table-valued extensions/virtual tables depending on API |
| Can function write to regular tables? | Yes in valid VOLATILE cases | Significant restrictions; not PG-equivalent | UDFs cannot mutate DB state like procedures | Heavily restricted when called from SELECT | Application UDFs have their own reentrancy/rules |
| Can procedure self-COMMIT? | Only in permitted CALL contexts | Per transaction control/context | Per BEGIN/COMMIT and transaction owner | Per logic and transaction context | No procedures |
| OUT/INOUT | Routine parameters per version/syntax | IN/OUT/INOUT | OUTPUT parameters | IN/OUT/IN OUT | Application API |

**Check the exact DBMS and version** before applying syntax from this table. Sharing the word `FUNCTION` does not imply identical invocation rules, side effects, or result-set shapes.

## 25. Choosing Between a Function and a Procedure by Need

| Need | Typically Reasonable Choice | Reason |
| --- | --- | --- |
| Compute discounted price from two numbers | SQL-language function or SQL expression | Concise, usable in SELECT |
| Classify with conditions / error checks | Procedural function or SQL CASE | Returns one value, needs branching |
| Return orders by status | SQL table-valued function or direct SQL | Output is a relation |
| Reusable string validation/normalization | Function with clear semantics | Usable in SELECT, independently testable |
| Confirm order with status check | Stored procedure or conditional UPDATE | Contract is a mutating action |
| Insert order and mandatory log entry | Transaction with DML; procedure if encapsulation needed | Multiple atomic steps |
| Transfer funds between two accounts | Tightly designed transaction, procedure/service per architecture | Business invariants and concurrency |
| Aggregate reporting over millions of orders | Set-based SELECT/view/TVF as appropriate | Avoids row-by-row loops |
| Long-running background job taking minutes | Worker/job orchestration; procedure only if appropriate | Long transactions/side effects carry risk |
| Compatibility across SQLite and PostgreSQL | Consider application logic or abstraction layer | SQLite lacks equivalent stored procedures |

### 25.1. When NO Routine Is Needed

Do not create a stored routine merely to wrap a trivial SQL statement if there is no real need for reuse, permissions, encapsulation, or an explicit data contract. For example:

~~~sql
UPDATE bai335.don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101 AND trang_thai = 'MOI'
RETURNING id, trang_thai;
~~~

A direct DML statement may be enough. If a workflow involves multiple steps, cross-table consistency protection, or multiple calling applications, encapsulating it in a procedure can be worthwhile.

### 25.2. When NOT to Use a Function in SELECT

Do not write a DML function with side effects and call it from an aggregate or multi-row query merely for “convenience”. Potential issues include: evaluation count, query re-optimization, mid-query failures, locking, cost, and violated expectations for SELECT readers.

## 26. Testing Workflow for a Routine

A good routine requires testing its **contract**, not just seeing it succeed once with one set of arguments.

### 26.1. Calculation Function

For `tinh_gia_sau_giam`:

~~~sql
SELECT bai335.tinh_gia_sau_giam(100000, 0);   -- 100000.00
SELECT bai335.tinh_gia_sau_giam(100000, 10);  --  90000.00
SELECT bai335.tinh_gia_sau_giam(NULL, 10);    -- NULL because of STRICT
~~~

Decide explicitly on negative rates, rates over 100, negative prices, rounding, and numeric types. **The sample SQL function does not actively reject those rates**.

### 26.2. Procedural Function

~~~sql
SELECT bai335.xep_hang_don(100000);   -- THUONG
SELECT bai335.xep_hang_don(300000);   -- TIEU_CHUAN
SELECT bai335.xep_hang_don(1500000);  -- VIP
SELECT bai335.xep_hang_don(NULL);     -- NULL
~~~

Testing a negative price will trigger `RAISE EXCEPTION`. Run it in an appropriate transaction context so intentionally raising an error does not disrupt another PostgreSQL exercise.

### 26.3. DML Procedure

~~~sql
BEGIN;

CALL bai335.xac_nhan_don(4);

SELECT id, trang_thai
FROM bai335.don_hang
WHERE id = 4;

ROLLBACK;
~~~

If order 4 was still MOI beforehand, inside the transaction it becomes DA_XAC_NHAN; after ROLLBACK it reverts to its prior state. If ID 4 already changed state in another exercise, reset the test data.

### 26.4. Testing Bad Inputs

Scenarios to decide and verify:

- Nonexistent ID;
- Disallowed status transition;
- Negative amounts, NULL, out-of-range values;
- Function called with different argument types / implicit casts;
- Insufficient EXECUTE privileges;
- Deadlock / serialization failure;
- Duplicate replay of the same request;
- Secondary log failure after the primary change.

Do not label a routine “safe” just because one CALL returned without error.

## 27. Exercises with Solutions

The exercises below primarily use the PostgreSQL `bai335` schema; other dialects are noted explicitly. Exercises involving DML should be practiced on a **test database** using transactions/ROLLBACK to restore data when needed.

### Exercise 1. Object Classification

**Question:** Is `CREATE FUNCTION ... LANGUAGE sql` a function or a procedure?

**Answer:** It is a **function**. `LANGUAGE sql` only specifies the body language.

### Exercise 2. Does PL/pgSQL Turn an Object into a Procedure?

**Question:** How is a function with `CREATE FUNCTION ... RETURNS TEXT LANGUAGE plpgsql` and `IF ... RETURN` invoked?

**Answer:** It is still a **function**, typically invoked with `SELECT ten_ham(...)` or inside a compatible SQL expression.

### Exercise 3. Choosing a Routine for a Pure Calculation

**Task:** Compute a 15% discount on 800000 and write the function call.

~~~sql
SELECT bai335.tinh_gia_sau_giam(800000, 15);
~~~

**Answer:** **680000.00**. For a simple formula, an SQL-language function is appropriate.

### Exercise 4. Classifying VIP Orders

**Task:** Retrieve ID, total amount, and classification using the procedural function.

~~~sql
SELECT
    id,
    tong_tien,
    bai335.xep_hang_don(tong_tien) AS xep_hang
FROM bai335.don_hang
ORDER BY id;
~~~

**Solution:** The PL/pgSQL function can be used inside SELECT because it has `RETURNS TEXT`. Orders with totals of 1,000,000 or more return VIP.

### Exercise 5. Table-Returning Function

**Question:** Which statement retrieves rows from `tim_don_theo_trang_thai('MOI')`?

~~~sql
SELECT *
FROM bai335.tim_don_theo_trang_thai('MOI')
ORDER BY id;
~~~

**Answer:** Place the function in `FROM` because it returns a multi-row, multi-column relation.

### Exercise 6. Functions with Variables

**Task:** Name two PL/pgSQL constructs not directly available in a simple SQL body.

**Answer:** `DECLARE` for local variables, `IF/ELSIF/ELSE` or `FOR LOOP`, and `EXCEPTION` handling. Many simple branches can still be replaced by SQL `CASE`.

### Exercise 7. How Are Procedures Invoked?

**Task:** Confirm order ID 2 in PostgreSQL and roll back for testing.

~~~sql
BEGIN;
CALL bai335.xac_nhan_don(2);
ROLLBACK;
~~~

**Answer:** Use `CALL`, not `SELECT bai335.xac_nhan_don(2)`, because it is a procedure.

### Exercise 8. Does a Procedure Auto-Commit?

**Question:** In `BEGIN; CALL xac_nhan_don(2); ROLLBACK;`, is the confirmation persisted?

**Answer:** **No**, assuming the procedure has no internal transaction control. CALL executes DML inside the caller's transaction, and the full ROLLBACK undoes it.

### Exercise 9. Procedure Accepting and Returning an ID

**Task:** Insert an order and receive the ID via an INOUT parameter.

~~~sql
CALL bai335.them_don('Thảo', 275000, NULL);
~~~

**Answer:** This is a `CALL` to a procedure with `INOUT p_id`; the output value is assigned from `INSERT ... RETURNING id INTO p_id`. Receiving the output does not make the DML automatically durable before commit.

### Exercise 10. DML Does Not Always Need a Routine

**Task:** Insert an order and return the ID without creating a new procedure or function.

~~~sql
INSERT INTO bai335.don_hang (ten_khach, tong_tien)
VALUES ('Thủy', 200000)
RETURNING id;
~~~

**Answer:** PostgreSQL `INSERT ... RETURNING` fulfills this simply and clearly.

### Exercise 11. Data-Writing Function

**Question:** Why is `them_don_function` a function even though it INSERTs into a table?

**Answer:** It is created via `CREATE FUNCTION ... RETURNS BIGINT LANGUAGE plpgsql VOLATILE` and called in SELECT. PostgreSQL permits write behavior in suitable functions, whereas SQL Server UDFs and Oracle functions called from queries have different restrictions.

### Exercise 12. Limits of IMMUTABLE

**Question:** Should a function that reads the current price table and returns today's price be declared IMMUTABLE just to create an expression index?

**Answer:** No. Its output depends on data outside its parameters. Declare volatility accurately and design appropriate indexes/lookups; falsely using IMMUTABLE can produce wrong results.

### Exercise 13. Function in WHERE

**Task:** Write two ways to find VIP orders at the 1,000,000 threshold.

~~~sql
SELECT id
FROM bai335.don_hang
WHERE bai335.xep_hang_don(tong_tien) = 'VIP';

SELECT id
FROM bai335.don_hang
WHERE tong_tien >= 1000000;
~~~

**Answer:** Under the current rule, the second query can naturally leverage a B-tree index on `tong_tien`. If the classification logic changes, both queries must be kept consistent.

### Exercise 14. Function Called Multiple Times

**Question:** Does `SELECT ham_ghi_du_lieu(...) FROM bang_1000_hang` always write exactly once?

**Answer:** No. The function may be evaluated per row and according to the plan. Do not use SELECT with side effects when you need a “execute exactly once” contract.

### Exercise 15. MySQL Functions

**Question:** In MySQL, is a function returning DECIMAL typically called with `CALL` or `SELECT`?

**Answer:** Typically with `SELECT ten_ham(...)`. `CALL` is for stored procedures.

### Exercise 16. What Is DELIMITER?

**Question:** Is `DELIMITER $$` in the MySQL example an SQL command sent to the server or a client command for entering scripts?

**Answer:** It is a **command in many MySQL clients** that facilitates entering a multi-statement definition; it is not server stored-procedure syntax used across all drivers.

### Exercise 17. SQL Server Scalar UDFs Writing to Tables?

**Question:** Can you copy a PostgreSQL VOLATILE function containing INSERT to SQL Server CREATE FUNCTION to modify regular tables?

**Answer:** No. SQL Server UDFs restrict modifying database state; use a stored procedure or direct DML instead.

### Exercise 18. SQL Server OUTPUT Parameter

**Task:** Receive the updated row count from a T-SQL procedure.

~~~sql
DECLARE @n INT;
EXEC dbo.XacNhanDon @Id = 101, @SoDong = @n OUTPUT;
SELECT @n AS SoDong;
~~~

**Answer:** The procedure uses `@SoDong OUTPUT`, not a `RETURNS INT` scalar UDF.

### Exercise 19. Oracle Functions in SELECT

**Question:** Should you use a PL/SQL function that INSERTs data from an Oracle SELECT expecting it to behave like a PostgreSQL VOLATILE function?

**Answer:** No. Oracle restricts DML/side effects in functions called from SQL queries; you may hit `ORA-14551`. Design according to Oracle semantics.

### Exercise 20. SQLite

**Question:** Does SQLite support stored procedures defined with `CREATE PROCEDURE` like PostgreSQL?

**Answer:** No equivalent built-in syntax exists. Logic typically lives in application SQL/transactions, triggers, or user-defined functions registered from code.

### Exercise 21. Stored Procedure Security

**Question:** A procedure has `SECURITY DEFINER` and accepts `p_to_chuc_id` from the client. Can you trust the client to pass the right organization?

**Answer:** No. Authenticate context, enforce permissions/tenant checks, restrict `search_path`/dynamic SQL, and grant EXECUTE following least privilege. Stored procedures do not automatically eliminate authorization bugs.

### Exercise 22. Set-Based vs. LOOP

**Task:** Confirm MOI orders with total amount 500,000 or more.

~~~sql
UPDATE bai335.don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE trang_thai = 'MOI'
  AND tong_tien >= 500000;
~~~

**Answer:** A single set-based UPDATE is usually clearer than a FOR loop running many per-ID UPDATEs, unless per-row business logic is required.

### Exercise 23. Choosing Architecture for Reporting

**Scenario:** Need to return orders filtered by status and date, consumed by multiple dashboards, without modifying data.

**Hint:** Consider direct SQL, a VIEW, or a parameterized SQL-language table-valued function. Do not automatically choose a stored procedure just because the logic “lives in the database”. Measure the execution plan and ensure appropriate indexes.

### Exercise 24. Creating Order and Log

**Scenario:** Creating an order and writing the log are both mandatory steps. What should happen if logging fails?

**Answer:** Do not commit half a transaction. In a normal transaction, an unhandled error should lead to an appropriate rollback. If logic catches and ignores log errors, that **changes the business contract** and must be decided upfront, not treated as a default procedure side effect.

### Exercise 25. Distinguishing Returned Results from Durability

**Question:** Calling a procedure returns `p_id` successfully, but the transaction later executes ROLLBACK. Does the order necessarily exist?

**Answer:** No. OUT/INOUT reflects the execution value at CALL time, not confirmation that the data was committed. Generated sequence values may still remain consumed despite rollback.

## 28. Common Mistakes to Avoid

| Mistake | Why It Is Wrong | Correct Understanding / Design |
| --- | --- | --- |
| “A procedural function is a stored procedure.” | A PL/pgSQL function is still a function. | Check CREATE FUNCTION vs. CREATE PROCEDURE. |
| “LANGUAGE SQL means a function never writes.” | PostgreSQL SQL functions can contain DML under valid conditions. | Separate language from volatility/side effects. |
| “Having IF/LOOP means I must use a procedure.” | Procedural functions also support conditionals and loops. | Choose based on invocation and return contract. |
| “Procedures cannot return results.” | OUT/INOUT, result sets, and cursors may be supported. | Check DBMS mechanisms. |
| “Functions always return a single cell.” | Table-valued/set-returning functions return multiple rows/columns. | Check RETURNS/RETURNS TABLE. |
| “SELECTing a data-writing function works everywhere.” | SQL Server UDFs and Oracle have different restrictions than PostgreSQL. | Check DBMS rules. |
| “CALL auto-COMMITs.” | Usually belongs to the caller's transaction; transaction control has conditions. | Manage COMMIT/ROLLBACK explicitly. |
| “PostgreSQL procedures can COMMIT anywhere.” | Restricted by CALL context, transaction blocks, SECURITY DEFINER/SET, and EXCEPTION. | Use only under permitted conditions. |
| “An OUT parameter means COMMIT.” | It is only a channel to return values. | Wait for the transaction to succeed. |
| “IMMUTABLE helps performance, so always add it.” | Misdeclaring it can produce incorrect results. | Declare volatility honestly. |
| “A function in WHERE always uses the column index.” | Functions/casts can alter the access expression. | Check EXPLAIN and expression indexes where appropriate. |
| “More LOOPs means faster.” | Row-by-row DML carries overhead. | Prefer set-based operations whenever possible. |
| “Procedures guarantee no SQL injection.” | Dynamic SQL can still concatenate unsafe input. | Bind parameters, quote identifiers, enforce least privilege. |
| “EXECUTE privilege alone is secure enough.” | A routine may access data beyond the caller's scope. | Check permissions, RLS/tenant scope, SECURITY DEFINER. |
| “One routine call always equals one body evaluation.” | Query optimizers can evaluate expressions per plan. | Avoid relying on call counts with side effects. |
| “Every simple operation needs a stored routine.” | Increases deployment and maintenance overhead. | Consider direct SQL/views. |
| “SQLite has CREATE PROCEDURE like PostgreSQL.” | SQLite lacks equivalent built-in SQL stored procedures. | Use API UDFs/transactions/triggers where appropriate. |
| “A stored procedure replaces application transactions.” | Workflows can span multiple operations and external side effects. | Define transaction ownership and idempotency. |

## 29. Pre-Creation Checklist for Project Routines

1. **Is the goal computing a value or executing a task?** If computing or returning a row set, consider a function; if coordinating DML, consider a procedure or direct SQL.
2. **Is the logic an SQL expression or control flow?** Would a CASE/SELECT suffice?
3. **Which DBMS and version?** PostgreSQL, MySQL, SQL Server, Oracle, and SQLite differ.
4. **Are inputs and outputs clear?** Types, NULLs, OUT/INOUT, result tables, multiple rows or single row?
5. **Does the routine have side effects?** If yes, would calling it from SELECT be surprising or execute multiple times?
6. **Who is the transaction owner?** Caller or routine? Is internal COMMIT allowed?
7. **How should 0 affected rows from a DML statement be handled?**
8. **If an error occurs mid-workflow, are earlier changes properly rolled back?**
9. **Is volatility/determinism declared truthfully?**
10. **Are EXECUTE privileges, SECURITY DEFINER/INVOKER, search_path, and tenant scope locked down?**
11. **Is dynamic SQL properly bound/quoted?**
12. **Can the problem be handled set-based instead of with a LOOP?**
13. **Does the routine prevent the optimizer from pushing down predicates or using indexes?**
14. **Are N+1 calls and non-rollbackable logs/side effects avoided?**
15. **Have valid inputs, NULLs, constraint errors, concurrency, retries, and permissions been tested?**
16. **Is there a deployment plan for versioning/signature changes and migration rollback?**
17. **Is the contract documented so other applications do not confuse functions with procedures?**

## 30. Official References

Capabilities and syntax can vary across versions. When implementing, consult the documentation for your server/driver:

- **PostgreSQL:** [CREATE FUNCTION](https://www.postgresql.org/docs/current/sql-createfunction.html), [CREATE PROCEDURE](https://www.postgresql.org/docs/current/sql-createprocedure.html), [CALL](https://www.postgresql.org/docs/current/sql-call.html), [PL/pgSQL](https://www.postgresql.org/docs/current/plpgsql.html), [Volatility Categories](https://www.postgresql.org/docs/current/xfunc-volatility.html), [Transaction Management in PL/pgSQL](https://www.postgresql.org/docs/current/plpgsql-transactions.html).
- **MySQL:** [CREATE PROCEDURE and CREATE FUNCTION](https://dev.mysql.com/doc/refman/8.4/en/create-procedure.html), [Stored Program Restrictions](https://dev.mysql.com/doc/refman/8.4/en/stored-program-restrictions.html).
- **SQL Server:** [CREATE FUNCTION](https://learn.microsoft.com/en-us/sql/t-sql/statements/create-function-transact-sql), [CREATE PROCEDURE](https://learn.microsoft.com/en-us/sql/t-sql/statements/create-procedure-transact-sql), [Scalar UDF Inlining](https://learn.microsoft.com/en-us/sql/relational-databases/user-defined-functions/scalar-udf-inlining).
- **Oracle:** [PL/SQL Language Reference](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/index.html), [CREATE FUNCTION](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/CREATE-FUNCTION.html), [CREATE PROCEDURE](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/CREATE-PROCEDURE.html).
- **SQLite:** [Application-Defined SQL Functions](https://www.sqlite.org/appfunc.html), [SQL CREATE TRIGGER](https://www.sqlite.org/lang_createtrigger.html).

## 31. Conclusion

To distinguish **SQL functions, procedural functions, and stored procedures**, ask the right two questions:

**(1) Is this object a FUNCTION or a PROCEDURE?** A function has a contract to return a value or set of rows and is typically used in expressions/SELECT/FROM. A procedure has a contract to invoke a task via CALL/EXEC and can return OUT/INOUT parameters or result sets depending on the DBMS.

**(2) If it is a FUNCTION, what language is its body written in?** PostgreSQL `LANGUAGE SQL` suits encapsulated expressions/queries; `LANGUAGE plpgsql` suits variables, conditionals, loops, and error handling. **Both are functions**.

Practical takeaways:

- Do not equate “SQL function” with “always read-only”, or “procedural function” with “stored procedure”.
- Do not assert that every procedure self-COMMITs; transaction semantics depend on the DBMS and caller.
- Prefer **set-based SQL** for data operations that can be expressed set-based; use procedural loops only when justified.
- Declare **volatility/determinism** accurately, and avoid unexpected side effects in functions called inside SELECT.
- Keep **permissions, validation, transactions, idempotency, and security** boundaries explicit.
- When migrating DBMSs, translate the **semantics**, not just `CALL` to `EXEC`.

**Key takeaway:** SQL functions and procedural functions are two ways of writing a **function**; a stored procedure is a **different routine type**. Choose the right tool by examining **the expected output, data-mutation behavior, calling context, and transaction-control ownership**.
