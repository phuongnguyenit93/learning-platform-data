# Returning a Single Value, a Table, or Multiple Result Sets in SQL

When creating a **function** or **stored procedure** in a database, you must decide not only *what to compute* but also **what shape the result takes**. A total-revenue calculation may return **a single number**; an order list is **a multi-row table**; a report with an overview and line-item details may require **two result sets with different schemas**.

Three common ways to return data:

~~~text
Single scalar value               Single row set               Multiple result sets
┌───────────────────┐            ┌─────────────────────┐      ┌──────────────────────┐
│ paid_total        │            │ order_id | amount   │      │ Result set 1: orders │
│ 430000.00         │            │ 101      | 100000   │      │ id | date | amount   │
└───────────────────┘            │ 103      | 150000   │      └──────────────────────┘
                                 │ 110      | 180000   │      ┌──────────────────────┐
                                 └─────────────────────┘      │ Result set 2: items  │
                                                              │ order | sku | qty    │
                                                              └──────────────────────┘
~~~

Be careful to distinguish:

- **A scalar result**: e.g., the number `430000` of type `NUMERIC`.
- **A multi-row result set**: e.g., a 3-row table of orders—**still a single result set**.
- **Multiple result sets**: e.g., an orders table and an order-items table, each with its own columns, returned as separate results.

You cannot assume a PostgreSQL `RETURNS TABLE` function automatically returns *multiple result sets*. `RETURNS TABLE` describes **a single set of rows**, even when that set has many rows and many columns. The DBMS and application API determine how multiple distinct results are emitted and consumed.

This lesson belongs to the **Database SQL** module, chapter **Procedures and Functions**, topic **“Returning a Single Value, a Table, or Multiple Result Sets”**. Primary examples use **PostgreSQL**; comparison sections cover SQL Server, MySQL/MariaDB, Oracle, SQLite, and Java/JDBC.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Choose an output shape based on requirements: scalar, single-row record, multi-row table, or multiple result sets.
2. Create PostgreSQL `RETURNS INTEGER`, `RETURNS NUMERIC`, and `RETURNS TEXT` functions using `LANGUAGE SQL` or `PL/pgSQL`.
3. Distinguish `RETURN expression`, `RETURN QUERY`, and `RETURN NEXT`.
4. Create `RETURNS TABLE(...)` and `RETURNS SETOF ...` functions; invoke them with `SELECT * FROM func(...)`.
5. Distinguish `IN`, `OUT`, `INOUT` parameters and returning **one multi-column row** vs. **multiple rows**.
6. Invoke PostgreSQL procedures with `CALL` and understand why `OUT`/`INOUT` outputs differ from multiple independent result sets.
7. Understand the `refcursor` pattern for multiple differently structured data sets in PostgreSQL, along with transaction and `FETCH` requirements.
8. Handle empty sets, `NULL` values, `COUNT/SUM` aggregates, and missing-result errors.
9. Read scalars, a single result set, and multiple result sets in Java/JDBC.
10. Compare `SELECT` inside SQL Server/MySQL stored procedures, Oracle `SYS_REFCURSOR`, and SQLite's limitations.
11. Design stable, testable APIs without conflating data shape with transport performance.

## 2. Four Easily Confused Output Shapes

| Shape | Example Meaning | Typical PostgreSQL Mechanism | How Caller Reads It |
|---|---|---|---|
| **Single scalar value** | Total paid for An: 430000 | `RETURNS NUMERIC` function | `SELECT func(...)`, 1 cell |
| **Single multi-column record** | PAID order count and total amount | Function with multiple `OUT`s; composite record | `SELECT * FROM func(...)`, 1 row |
| **Multi-row table** | An's orders | `RETURNS TABLE(...)` or `RETURNS SETOF` | `SELECT * FROM func(...)`, 0..N rows |
| **Multiple independent result sets** | Orders list and line-items list | PostgreSQL: cursors/`refcursor` + `FETCH`; other DBMSs may return directly from procedures | Read each set with the appropriate API |

These two SQL snippets do not mean the same thing in terms of output:

~~~sql
-- A single result set, each row having multiple columns:
SELECT order_id, amount
FROM some_order_table;

-- Two independent SELECTs:
SELECT ... FROM some_order_table;
SELECT ... FROM some_item_table;
~~~

In an SQL client, two independent SELECTs may appear as two separate grids. Yet that **does not** mean every function in every DBMS can directly return two independent sets that way. Support depends on context and DBMS.

### 2.1. One Column and One Row Does Not Necessarily Mean a Scalar Function

A query `SELECT SUM(amount) ...` normally returns one row containing one value. Yet a `RETURNS TABLE(total NUMERIC)` function can also return one row with one column. **Visual presentation in an SQL client may look identical**, while the function contracts differ: returning a scalar vs. returning a relation of 0..N rows.

### 2.2. One JSON Row Is Still a Scalar at the SQL Type Level

A `RETURNS JSONB` function can bundle both an order list and summary statistics inside one JSON value. In SQL terms, it is still **a single value of type JSONB**, not two independent result sets. That approach has its own strengths and trade-offs.

## 3. How Functions Differ from Procedures

Both functions and procedures encapsulate database-side logic, but their invocation and return rules differ.

| Feature | PostgreSQL Function | PostgreSQL Procedure |
|---|---|---|
| Invocation | Inside `SELECT func(...)` or `FROM func(...)` expressions | `CALL proc_name(...)` |
| Return value | Declares `RETURNS ...`; scalar, composite, TABLE/SETOF | No function-style `RETURNS ...` |
| OUT/INOUT parameters | Can produce scalar/composite results | `CALL` can return one row containing OUT/INOUT values |
| Usable in JOINs | Table-valued functions can appear in FROM/LATERAL | Procedures cannot be joined directly as tables |
| Transaction control | Cannot freely self-`COMMIT`/`ROLLBACK` | Procedures have specific transaction-control rules and context limits |
| Multiple result sets | Can return cursor references to FETCH each set | Can use refcursor parameters; multiple bare SELECTs in body do not emit multiple result sets |

This table applies **specifically to PostgreSQL**. SQL Server and MySQL stored procedures can emit result sets directly from SELECT statements inside the procedure body; do not apply that mechanism verbatim to PostgreSQL.

### 3.1. Do Not Confuse a TABLE-Returning Function with a Physical Table

A `RETURNS TABLE(...)` function lets the application read a **row set generated by the function**. It does not create persistent storage like `CREATE TABLE`.

For example:

~~~sql
SELECT *
FROM some_table_function(1);
~~~

the result looks like querying a table, but the rows are computed from parameters and data at execution time.

## 4. Setting Up PostgreSQL Practice Data

We will use four customers, ten orders, and ten order line items. The tables are **TEMP TABLE**s in the active PostgreSQL practice session, prefixed with `lab340_` to avoid colliding with your application tables.

Later sections create functions in the temporary schema `pg_temp` and call them **prefixed with `pg_temp.`** so they stay scoped to the practice session. PostgreSQL has no `CREATE TEMP FUNCTION` syntax; this pattern targets the session's temporary schema. If your SQL client or DB policy forbids creating functions in `pg_temp`, use a dedicated test schema with appropriate privileges and drop the objects afterward.

### 4.1. Create Customers Table

~~~sql
CREATE TEMP TABLE lab340_customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

INSERT INTO lab340_customers (id, name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng');
~~~

### 4.2. Create Orders Table

~~~sql
CREATE TEMP TABLE lab340_orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lab340_customers(id),
    order_date DATE NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    amount NUMERIC(12,2) NOT NULL
        CHECK (amount >= 0)
);

INSERT INTO lab340_orders
    (id, customer_id, order_date, status, amount)
VALUES
    (101, 1, DATE '2026-10-01', 'PAID',      100000),
    (102, 1, DATE '2026-10-03', 'NEW',       200000),
    (103, 1, DATE '2026-10-10', 'PAID',      150000),
    (104, 2, DATE '2026-10-02', 'PAID',       50000),
    (105, 2, DATE '2026-10-05', 'CANCELLED',  80000),
    (106, 2, DATE '2026-10-14', 'PAID',      300000),
    (107, 3, DATE '2026-10-04', 'NEW',       120000),
    (108, 3, DATE '2026-10-06', 'PAID',       90000),
    (109, 3, DATE '2026-11-02', 'PAID',      220000),
    (110, 1, DATE '2026-11-09', 'PAID',      180000);
~~~

### 4.3. Create Order Items Table

~~~sql
CREATE TEMP TABLE lab340_order_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL
        REFERENCES lab340_orders(id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL
        CHECK (unit_price >= 0)
);

INSERT INTO lab340_order_items
    (id, order_id, sku, quantity, unit_price)
VALUES
    (1001, 101, 'BOOK_SQL', 2,  50000),
    (1002, 102, 'BOOK_JAVA',1, 200000),
    (1003, 103, 'BOOK_SQL', 3,  50000),
    (1004, 104, 'NOTE',     1,  50000),
    (1005, 105, 'PEN',      2,  40000),
    (1006, 106, 'COURSE',   3, 100000),
    (1007, 107, 'BOOK_SQL', 2,  60000),
    (1008, 108, 'NOTE',     3,  30000),
    (1009, 109, 'COURSE',   2, 110000),
    (1010, 110, 'COURSE',   3,  60000);
~~~

Each order in this simplified dataset has one line item whose total equals `quantity * unit_price`. Real systems typically have multiple line items per order; we will not write logic that relies on a one-item-per-order assumption as a general rule.

### 4.4. Inspect Baseline Data

~~~sql
SELECT
    c.id,
    c.name,
    COUNT(o.id) AS order_count,
    COUNT(o.id) FILTER (WHERE o.status = 'PAID')
        AS paid_order_count,
    COALESCE(
        SUM(o.amount) FILTER (WHERE o.status = 'PAID'),
        0
    ) AS paid_total
FROM lab340_customers AS c
LEFT JOIN lab340_orders AS o
    ON o.customer_id = c.id
GROUP BY c.id, c.name
ORDER BY c.id;
~~~

Expected result:

| Customer | Total Orders | PAID Orders | PAID Total |
|---|---:|---:|---:|
| An (1) | 4 | 3 | 430000 |
| Bình (2) | 3 | 2 | 350000 |
| Chi (3) | 3 | 2 | 310000 |
| Dũng (4) | 0 | 0 | 0 |

Overall: **10 orders**, of which **7 are PAID**, **2 NEW**, and **1 CANCELLED**. Customer Dũng has zero orders to test empty result sets.

> Statements in the following sections can be run sequentially in the same session. Functions use `CREATE OR REPLACE` for easy body iteration; if you change the output data type, PostgreSQL may require dropping the old function and recreating it because `OR REPLACE` cannot arbitrarily alter return types.

## 5. Returning a Single Value with an SQL Function

Problem: compute the **total amount of PAID orders** for a customer.

Input: `customer_id`. Output: a single `NUMERIC`.

### 5.1. Defining a RETURNS NUMERIC Function

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_paid_total(
    p_customer_id INTEGER
)
RETURNS NUMERIC
LANGUAGE SQL
STABLE
AS $fn$
    SELECT COALESCE(SUM(o.amount), 0)
    FROM lab340_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.status = 'PAID';
$fn$;
~~~

Explanation:

- `CREATE FUNCTION` defines a function.
- `p_customer_id` is an `INTEGER` input parameter.
- `RETURNS NUMERIC`: output interface is **a single numeric value**.
- `LANGUAGE SQL`: the body is a plain SQL query.
- `STABLE`: declares volatility appropriate for reading table data here; never mark a function reading mutable tables `IMMUTABLE`.
- `SUM` totals the PAID order amounts.
- `COALESCE(..., 0)` converts a NULL sum into 0.

### 5.2. Calling the Function

~~~sql
SELECT pg_temp.lab340_paid_total(1) AS paid_total;
~~~

Result:

| paid_total |
|---:|
| 430000 |

Calling for other customers:

~~~sql
SELECT
    pg_temp.lab340_paid_total(2) AS binh_total,
    pg_temp.lab340_paid_total(3) AS chi_total,
    pg_temp.lab340_paid_total(4) AS dung_total;
~~~

Results are **350000**, **310000**, and **0** respectively.

### 5.3. Using a Scalar Function in a SELECT Over Another Table

~~~sql
SELECT
    c.id,
    c.name,
    pg_temp.lab340_paid_total(c.id) AS paid_total
FROM lab340_customers AS c
ORDER BY c.id;
~~~

Each customer row gets one total value. This is still one SELECT returning one result set; the inner function returns a scalar per row.

**Performance note:** calling a `SUM`-computing function repeatedly across many customers can force the database to execute repeated lookups/aggregations. For large reports, a single `JOIN + GROUP BY` or pre-aggregated customer summary is often better. Wrapping logic in a function for interface convenience does not automatically make it fast.

## 6. Returning a Scalar in PL/pgSQL: RETURN and SELECT INTO

Simple SQL functions are concise. When you need multi-step checks, local variables, or conditional branches, use `LANGUAGE plpgsql`.

### 6.1. Returning an Expression

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_order_level(
    p_amount NUMERIC
)
RETURNS TEXT
LANGUAGE plpgsql
IMMUTABLE
AS $fn$
BEGIN
    IF p_amount IS NULL THEN
        RETURN 'UNKNOWN';
    ELSIF p_amount >= 200000 THEN
        RETURN 'HIGH';
    ELSIF p_amount >= 100000 THEN
        RETURN 'MEDIUM';
    ELSE
        RETURN 'LOW';
    END IF;
END;
$fn$;
~~~

Call:

~~~sql
SELECT
    pg_temp.lab340_order_level(300000) AS high_value,
    pg_temp.lab340_order_level(150000) AS medium_value,
    pg_temp.lab340_order_level(50000) AS low_value,
    pg_temp.lab340_order_level(NULL) AS unknown_value;
~~~

Results respectively: `HIGH`, `MEDIUM`, `LOW`, `UNKNOWN`.

`RETURN 'HIGH'` **immediately exits the scalar function**, returning the value. Because this function depends solely on its parameter and pure expressions, `IMMUTABLE` is appropriate here. Unlike `lab340_paid_total` which reads tables, never mark functions querying mutable data as `IMMUTABLE`.

### 6.2. SELECT INTO Variable

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_paid_total_pl(
    p_customer_id INTEGER
)
RETURNS NUMERIC
LANGUAGE plpgsql
STABLE
AS $fn$
DECLARE
    v_total NUMERIC;
BEGIN
    SELECT COALESCE(SUM(o.amount), 0)
    INTO v_total
    FROM lab340_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.status = 'PAID';

    RETURN v_total;
END;
$fn$;
~~~

Call:

~~~sql
SELECT pg_temp.lab340_paid_total_pl(1);
~~~

Result: **430000**.

Inside **PL/pgSQL**, `SELECT ... INTO v_total` stores the result in a variable rather than meaning “create a new table” as in some top-level SQL `SELECT INTO` usage. If a non-`STRICT` SELECT returns multiple rows, row selection must be handled carefully; here `SUM` without `GROUP BY` produces exactly one aggregate row.

### 6.3. SELECT INTO STRICT When Exactly One Row Is Required

If business rules require an order ID to exist:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_order_amount_strict(
    p_order_id INTEGER
)
RETURNS NUMERIC
LANGUAGE plpgsql
STABLE
AS $fn$
DECLARE
    v_amount NUMERIC;
BEGIN
    SELECT o.amount
    INTO STRICT v_amount
    FROM lab340_orders AS o
    WHERE o.id = p_order_id;

    RETURN v_amount;
END;
$fn$;
~~~

Calling `pg_temp.lab340_order_amount_strict(101)` returns 100000. For a nonexistent ID, `INTO STRICT` throws `NO_DATA_FOUND`; if multiple rows match, it throws `TOO_MANY_ROWS`. Here `id` is the PRIMARY KEY, so at most one row can exist for a given ID.

**Distinction:** an aggregate function with zero input rows still typically returns one row with `SUM = NULL` / `COALESCE = 0`; a lookup by ID using `INTO STRICT` raises an error when the ID is missing.

## 7. NULL, Zero Rows, and Zero Value

These are three states to distinguish when designing functions:

| Case | Example | Meaning |
|---|---|---|
| Scalar equal to `NULL` | `SUM` over an empty set without COALESCE | No defined total value |
| Scalar equal to `0` | `COALESCE(SUM(...),0)` | Convention mapping empty-set sum to 0 |
| Table function returns **0 rows** | Customer Dũng has no orders | No matching records exist |
| Table function returns **1 row with NULL columns** | `LEFT JOIN` query where right-hand row is missing | Result row exists, while some columns are NULL |

### 7.1. COUNT Differs from SUM on an Empty Set

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(amount) AS raw_sum,
    COALESCE(SUM(amount), 0) AS normalized_sum
FROM lab340_orders
WHERE customer_id = 4;
~~~

Result: `order_count = 0`, `raw_sum = NULL`, `normalized_sum = 0`.

Normalizing to 0 helps an API display “no revenue”, though business rules sometimes need to distinguish **no data yet** from **actual revenue equal to 0**. Document the return type and meaning of NULL explicitly in the function contract.

### 7.2. NULL Parameters

Calling Section 5's scalar function with `p_customer_id = NULL`:

~~~sql
SELECT pg_temp.lab340_paid_total(NULL);
~~~

is defined to return 0 because `WHERE o.customer_id = NULL` matches no rows and `COALESCE` turns the NULL sum into 0. Yet a business API might prefer to **reject NULL** instead of returning 0. You can add validation in PL/pgSQL or validate at the calling layer.

**Do not attach `STRICT` mechanically:** a PostgreSQL function declared `STRICT` automatically returns NULL when given any NULL argument before its body runs, which would alter the behavior relative to the return-0 rule above.

## 8. Returning a Table with RETURNS TABLE

Problem: find orders for a customer from a given date onward and return **clearly named columns**.

### 8.1. Creating a Table-Valued Function with LANGUAGE SQL

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_customer_orders(
    p_customer_id INTEGER,
    p_from_date DATE DEFAULT DATE '2026-10-01'
)
RETURNS TABLE (
    order_id INTEGER,
    order_date DATE,
    order_status TEXT,
    amount NUMERIC
)
LANGUAGE SQL
STABLE
AS $fn$
    SELECT
        o.id,
        o.order_date,
        o.status,
        o.amount
    FROM lab340_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.order_date >= p_from_date;
$fn$;
~~~

`RETURNS TABLE(...)` defines the **output column names and types**. A single call can return **0, 1, or many rows**, all sharing the same four-column schema.

### 8.2. Calling with SELECT * FROM

~~~sql
SELECT *
FROM pg_temp.lab340_customer_orders(1)
ORDER BY order_date DESC, order_id DESC;
~~~

Result:

| order_id | order_date | order_status | amount |
|---:|---|---|---:|
| 110 | 2026-11-09 | PAID | 180000 |
| 103 | 2026-10-10 | PAID | 150000 |
| 102 | 2026-10-03 | NEW | 200000 |
| 101 | 2026-10-01 | PAID | 100000 |

When omitting the date argument, the default is `2026-10-01`. Calling with a different date:

~~~sql
SELECT *
FROM pg_temp.lab340_customer_orders(
    1, DATE '2026-11-01'
)
ORDER BY order_id;
~~~

Result contains only order **110**.

### 8.3. An Empty Set Is a Valid Result

~~~sql
SELECT *
FROM pg_temp.lab340_customer_orders(4);
~~~

Returns **0 rows**, because Dũng has no orders. It does not emit a fake row with `order_id = NULL`. If an application reads a `ResultSet`, the `while (rs.next())` loop simply executes zero times.

### 8.4. Do Not Confuse SELECT func with SELECT * FROM func

~~~sql
SELECT pg_temp.lab340_customer_orders(1);
~~~

This invokes a set-returning function inside the SELECT target list, returning composite rows packed into a single record column—inconvenient for normal relational querying.

To work with individual columns, JOIN, filter, or sort, write:

~~~sql
SELECT order_id, order_status, amount
FROM pg_temp.lab340_customer_orders(1)
WHERE order_status = 'PAID'
ORDER BY amount DESC;
~~~

**A table-valued function still returns a single result set**, not multiple result sets merely because it emits multiple rows.

## 9. RETURNS TABLE in PL/pgSQL: RETURN QUERY

When you need conditional validation or multi-step logic, PL/pgSQL lets you append query rows using `RETURN QUERY`.

### 9.1. Example Filtering PAID Orders by Amount Threshold

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_paid_orders_min(
    p_min_amount NUMERIC DEFAULT 0
)
RETURNS TABLE (
    order_id INTEGER,
    customer_id INTEGER,
    order_date DATE,
    amount NUMERIC
)
LANGUAGE plpgsql
STABLE
AS $fn$
BEGIN
    IF p_min_amount IS NULL OR p_min_amount < 0 THEN
        RAISE EXCEPTION
            'p_min_amount must be a non-negative number';
    END IF;

    RETURN QUERY
    SELECT
        o.id,
        o.customer_id,
        o.order_date,
        o.amount
    FROM lab340_orders AS o
    WHERE o.status = 'PAID'
      AND o.amount >= p_min_amount;

    RETURN;
END;
$fn$;
~~~

Call:

~~~sql
SELECT *
FROM pg_temp.lab340_paid_orders_min(200000)
ORDER BY amount DESC, order_id;
~~~

Result:

| order_id | customer_id | order_date | amount |
|---:|---:|---|---:|
| 106 | 2 | 2026-10-14 | 300000 |
| 109 | 3 | 2026-11-02 | 220000 |

**Note:** order 110 has 180000 so it is excluded; order 102 is NEW despite having 200000 so it is also excluded.

### 9.2. RETURN QUERY Does Not End the Function Immediately

In a set-returning function, `RETURN QUERY` **appends all rows from the query into the result set being built**, rather than returning immediately like a scalar function's `RETURN value`.

After `RETURN QUERY`, PL/pgSQL can run more statements or append rows via `RETURN NEXT`. Bare `RETURN;` ends the set-returning function; at the very end of the body, it may also be omitted depending on style.

### 9.3. Output Types Must Be Compatible

`RETURNS TABLE` in PL/pgSQL requires `RETURN QUERY` output to match in **column count, position, and type**. A `VARCHAR(n)` or `BIGINT` column does not always coerce automatically to `TEXT` or `INTEGER` the way you might expect.

When needed, cast explicitly:

~~~sql
SELECT
    o.id::INTEGER,
    o.customer_id::INTEGER,
    o.order_date::DATE,
    o.amount::NUMERIC
FROM lab340_orders AS o;
~~~

This is an illustrative `SELECT` showing data types, not a full function body. When you see `structure of query does not match function result type`, compare **every column in `RETURNS TABLE` against every `SELECT` expression**.

## 10. RETURN NEXT: Returning Rows Step by Step

A PL/pgSQL set-returning function can examine items individually and emit rows one by one via `RETURN NEXT`.

### 10.1. Example Returning Two Summary Metrics for a Customer

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_customer_metrics(
    p_customer_id INTEGER
)
RETURNS TABLE (
    metric TEXT,
    metric_value NUMERIC
)
LANGUAGE plpgsql
STABLE
AS $fn$
DECLARE
    v_count NUMERIC;
    v_total NUMERIC;
BEGIN
    SELECT
        COUNT(*)::NUMERIC,
        COALESCE(SUM(o.amount), 0)
    INTO v_count, v_total
    FROM lab340_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.status = 'PAID';

    metric := 'PAID_COUNT';
    metric_value := v_count;
    RETURN NEXT;

    metric := 'PAID_TOTAL';
    metric_value := v_total;
    RETURN NEXT;

    RETURN;
END;
$fn$;
~~~

Call:

~~~sql
SELECT *
FROM pg_temp.lab340_customer_metrics(1);
~~~

Result consists of two rows:

| metric | metric_value |
|---|---:|
| PAID_COUNT | 3 |
| PAID_TOTAL | 430000 |

### 10.2. RETURN NEXT vs. RETURN Expression

In a `RETURNS TABLE` function, output column names act as PL/pgSQL variables. We assign `metric` and `metric_value`, then call `RETURN NEXT` with no arguments to **append one row**.

`RETURN NEXT` does not end the function; two `RETURN NEXT` calls produce **two rows in one result set**. They **do not create two result sets**.

### 10.3. RETURN QUERY and RETURN NEXT Can Be Combined

A PL/pgSQL set-returning function can:

- Call `RETURN QUERY SELECT ...` to append multiple rows.
- Call `RETURN NEXT` to append a manually constructed row.
- Call `RETURN;` to finish.

However, packing unrelated record shapes into a generic `metric` / `metric_value` table sacrifices type clarity. If two datasets have completely different schemas, multiple cursors or JSON may be a better fit.

## 11. RETURNS SETOF: Returning Multiple Rows Using an Existing Type

`RETURNS TABLE(...)` is great when defining custom output columns. If you want to return full rows matching an existing table's row type, PostgreSQL lets you use `RETURNS SETOF type_name`.

### 11.1. SETOF a Table's Row Type

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_paid_order_rows(
    p_customer_id INTEGER
)
RETURNS SETOF lab340_orders
LANGUAGE SQL
STABLE
AS $fn$
    SELECT o.*
    FROM lab340_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.status = 'PAID';
$fn$;
~~~

Call:

~~~sql
SELECT id, customer_id, order_date, status, amount
FROM pg_temp.lab340_paid_order_rows(1)
ORDER BY order_date, id;
~~~

Result: An's three PAID orders: **101, 103, 110**.

### 11.2. SETOF vs. TABLE

| Aspect | `RETURNS SETOF lab340_orders` | `RETURNS TABLE(...)` |
|---|---|---|
| Typical use | Return rows matching an existing table type | Design custom output columns |
| Column list | Coupled to the table's row type | Declared in the function signature |
| Adding/removing source columns | Can ripple into the function interface | Keeps the external contract more stable |
| Aggregations/renamed columns | Less flexible when tied to table type | Flexible |
| Number of result sets | One | One |

Do not pick `SETOF table_name` merely to write fewer lines if a public API needs schema stability across table migrations. Exposing `SELECT *` directly couples your API contract to internal storage layout.

### 11.3. SETOF Scalar Is Still a Row Set

PostgreSQL also supports `RETURNS SETOF INTEGER`: multiple rows, one integer per row. Conceptually, “returning a list of IDs” is completely different from `RETURNS INTEGER`, which returns a single ID.

Calling `SELECT * FROM func_returning_setof_integer(...)` still reads a single one-column result set, not multiple scalar values sent as separate response messages.

## 12. Returning a Single Multi-Column Record via OUT Parameters

Sometimes an application needs **a single summary record**, not an arbitrary multi-row table—for instance, the PAID order count and PAID total revenue for one customer.

### 12.1. Function with Two OUT Parameters

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_paid_summary(
    IN p_customer_id INTEGER,
    OUT paid_count BIGINT,
    OUT paid_total NUMERIC
)
LANGUAGE SQL
STABLE
AS $fn$
    SELECT
        COUNT(*)::BIGINT,
        COALESCE(SUM(o.amount), 0)
    FROM lab340_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.status = 'PAID';
$fn$;
~~~

Call:

~~~sql
SELECT *
FROM pg_temp.lab340_paid_summary(1);
~~~

Result: **one row, two columns**:

| paid_count | paid_total |
|---:|---:|
| 3 | 430000 |

### 12.2. Why Is This Not Multiple Result Sets?

Two OUT parameters create two **fields** in one result record, not “two separate tables”. Here the SQL client receives **one result set containing one row with two columns**.

Calling:

~~~sql
SELECT pg_temp.lab340_paid_summary(1);
~~~

displays a single composite column containing tuple `(3,430000)` instead of two separate columns. Use `SELECT * FROM` when you want individually named columns.

### 12.3. RETURNS TABLE and OUT Are Related

`RETURNS TABLE(col1 type1, col2 type2)` in PostgreSQL can be understood as OUT-style output columns combined with **set-returning** (`SETOF`) semantics. When declaring two OUT parameters without `SETOF`, `lab340_paid_summary` above returns **one record**.

**Do not confuse:** multiple OUT columns **do not mean** multiple rows; multiple `RETURNS TABLE` rows **do not mean** multiple result sets.

### 12.4. INOUT

An `INOUT` parameter supplies an input value and receives an updated output value. Exact declaration and call syntax vary by DBMS. In PostgreSQL, a procedure with INOUT can return a row of output parameter values from `CALL`, as illustrated next.

## 13. PostgreSQL Procedures: CALL and INOUT Parameters

A PostgreSQL procedure cannot be called as an expression inside `SELECT`. It is invoked using `CALL`.

### 13.1. Creating a Procedure Returning Total via INOUT

~~~sql
CREATE OR REPLACE PROCEDURE pg_temp.lab340_paid_total_proc(
    IN p_customer_id INTEGER,
    INOUT p_total NUMERIC
)
LANGUAGE plpgsql
AS $proc$
BEGIN
    SELECT COALESCE(SUM(o.amount), 0)
    INTO p_total
    FROM lab340_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.status = 'PAID';
END;
$proc$;
~~~

Call:

~~~sql
CALL pg_temp.lab340_paid_total_proc(1, NULL);
~~~

The result is one row with column `p_total = 430000` in PostgreSQL versions supporting these `CALL`/`INOUT` semantics. Passing `NULL` in the second position provides the initial INOUT argument; the procedure overwrites it before returning.

### 13.2. Why Not SELECT a Procedure?

Never call:

~~~sql
-- Invalid way to invoke a PostgreSQL PROCEDURE:
SELECT pg_temp.lab340_paid_total_proc(1, NULL);
~~~

In PostgreSQL, `SELECT` invokes **functions**, while procedures are invoked via `CALL`. Using the right object type keeps application code and access permissions transparent.

### 13.3. OUT/INOUT from CALL Does Not Create Two Result Sets

If a procedure has multiple OUT/INOUT parameters, `CALL` returns **a single row containing those output columns**. That differs from a SQL Server procedure running two SELECT statements and emitting two independent metadata/result sets.

PostgreSQL procedures also have specific rules around `COMMIT`/`ROLLBACK`: not every procedure, in every `CALL` or transaction context, can terminate transactions internally. Never introduce transaction control into a procedure merely because you need to return results.

## 14. Table-Returning Functions Can Be Joined with Other Tables

A major strength of table-valued functions is that they can appear in `FROM` like any relational data source.

### 14.1. Filtering Function Output Further

~~~sql
SELECT
    order_id,
    order_date,
    amount
FROM pg_temp.lab340_customer_orders(1)
WHERE order_status = 'PAID'
ORDER BY amount DESC;
~~~

Result: An's PAID orders sorted by descending amount.

### 14.2. Using LATERAL to Pass Parameters from Each Outer Row

Suppose you want orders for customers 1 and 4:

~~~sql
SELECT
    c.id AS customer_id,
    c.name,
    t.order_id,
    t.order_date,
    t.order_status
FROM lab340_customers AS c
LEFT JOIN LATERAL
    pg_temp.lab340_customer_orders(c.id) AS t
    ON TRUE
WHERE c.id IN (1, 4)
ORDER BY c.id, t.order_id;
~~~

- For An, the table function returns four rows, so An appears in four rows.
- For Dũng, the function returns **0 rows**; `LEFT JOIN LATERAL` still preserves one row for Dũng with NULL values for `t`'s columns.

This clearly highlights the difference between an **empty function output** and a **NULL-padded row produced by LEFT JOIN**.

### 14.3. Using a Function Does Not Automatically Mean Good Performance

Calling a table-valued function per customer row can repeat substantial work. On large datasets, check whether the planner can inline/optimize the function, inspect statistics, and check `EXPLAIN` rather than assuming a function outperforms a direct JOIN.

Some `LANGUAGE SQL` functions can be inlined by the optimizer under qualifying conditions; `PL/pgSQL` is usually more opaque to cross-boundary optimizations. Factor that in when structuring queries.

## 15. Returning Two Differently Structured Tables: Understanding “Multiple Result Sets”

A report might need:

1. **Result set 1 — Orders:** `order_id, order_date, status, amount`.
2. **Result set 2 — Items:** `order_id, sku, quantity, unit_price`.

These two sets have different metadata. Combining them via `UNION` is usually inappropriate because `UNION` requires matching column counts and compatible types, and headers and details represent distinct entities.

### 15.1. Two Independent SELECTs in a Client

~~~sql
SELECT id, order_date, status, amount
FROM lab340_orders
WHERE customer_id = 1
ORDER BY id;

SELECT
    i.order_id,
    i.sku,
    i.quantity,
    i.unit_price
FROM lab340_order_items AS i
JOIN lab340_orders AS o
    ON o.id = i.order_id
WHERE o.customer_id = 1
ORDER BY i.order_id, i.id;
~~~

Many SQL tools display two separate result grids when running this script. Those are **two SELECT statements**, not one function directly returning two result sets.

### 15.2. Why Can't You Simply Write Two SELECTs Inside a PostgreSQL Function?

In PL/pgSQL, a `SELECT` statement that returns rows without a destination raises an error such as:

~~~text
query has no destination for result data
~~~

To discard results, use `PERFORM`; to capture one row into variables, use `SELECT ... INTO`; to return rows, use `RETURN QUERY`. PostgreSQL **does not automatically stream each bare SELECT in a function/procedure body as a separate JDBC ResultSet** the way some other DBMSs do.

## 16. PostgreSQL: Multiple refcursors for Multiple Result Sets

One way to handle multiple differently structured result sets in PostgreSQL is to **open multiple cursors**, return *cursor names/references*, and let the caller **FETCH** each cursor's data.

### 16.1. Function Opening Two Cursors

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_open_customer_report(
    IN p_customer_id INTEGER,
    OUT orders_cur REFCURSOR,
    OUT items_cur REFCURSOR
)
LANGUAGE plpgsql
AS $fn$
BEGIN
    orders_cur := 'lab340_orders_cur';

    OPEN orders_cur FOR
        SELECT
            o.id AS order_id,
            o.order_date,
            o.status,
            o.amount
        FROM lab340_orders AS o
        WHERE o.customer_id = p_customer_id
        ORDER BY o.id;

    items_cur := 'lab340_items_cur';

    OPEN items_cur FOR
        SELECT
            i.order_id,
            i.sku,
            i.quantity,
            i.unit_price
        FROM lab340_order_items AS i
        JOIN lab340_orders AS o
            ON o.id = i.order_id
        WHERE o.customer_id = p_customer_id
        ORDER BY i.order_id, i.id;
END;
$fn$;
~~~

This function has two `OUT` parameters of type `REFCURSOR`. It returns **one row containing two cursor names**; the actual data resides in the two open cursors in the session.

### 16.2. Calling Inside a Transaction

~~~sql
BEGIN;

SELECT *
FROM pg_temp.lab340_open_customer_report(1);

-- Two datasets with different schemas:
FETCH ALL FROM lab340_orders_cur;

FETCH ALL FROM lab340_items_cur;

CLOSE lab340_orders_cur;
CLOSE lab340_items_cur;

COMMIT;
~~~

Results:

- `SELECT * FROM ...`: one row with `orders_cur` and `items_cur`, containing `'lab340_orders_cur'` and `'lab340_items_cur'`.
- `FETCH ALL FROM lab340_orders_cur`: **An's 4 orders**.
- `FETCH ALL FROM lab340_items_cur`: **4 matching order item rows**.

### 16.3. Why Is BEGIN Essential?

PostgreSQL cursors opened as above normally exist only within the **current transaction**. If an SQL client is in autocommit mode and executes `SELECT * FROM function(...)` standalone, the implicit transaction ends immediately afterward and the cursors close before you can run FETCH.

Therefore, you must:

1. Start a transaction.
2. Call the cursor-opening function.
3. `FETCH` each result set **on the same connection, before COMMIT/ROLLBACK**.
4. Close the cursors or end the transaction.

`WITH HOLD` gives different cursor lifetime semantics, yet it is **not the default** for this refcursor pattern; do not rely on holdable cursors unless specifically designed for them.

### 16.4. Watch Cursor Names and Repeated Calls

This example uses two fixed names `lab340_orders_cur` and `lab340_items_cur` in the same session. Calling the function again while portals with those names are still open causes a name collision. Always **CLOSE before reopening**, or use unique application-managed cursor names.

Never concatenate user-supplied cursor names straight into a `FETCH` command via unvalidated string concatenation. SQL object identifiers must be validated and properly quoted; regular data parameters cannot substitute for arbitrary identifier positions.

### 16.5. refcursor Does Not Send Two Result Sets Simultaneously

The function returns only references. The caller must `FETCH` to retrieve rows; each `FETCH` produces **its own separate SELECT result**. Thus, over the wire and at the API level, reading differs from SQL Server/MySQL procedures that stream multiple result sets directly from a single `CALL/EXEC`.

Some drivers provide ergonomic refcursor helpers; check the exact driver version and ResultSet mapping rules you are using.

## 17. PostgreSQL: RETURNS SETOF REFCURSOR

Besides using two named OUT cursors, PostgreSQL can define a function returning a **set of refcursor values**:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_open_cursor_list(
    p_customer_id INTEGER
)
RETURNS SETOF REFCURSOR
LANGUAGE plpgsql
AS $fn$
DECLARE
    c_orders REFCURSOR := 'lab340_orders_list_cur';
    c_items  REFCURSOR := 'lab340_items_list_cur';
BEGIN
    OPEN c_orders FOR
        SELECT o.id, o.order_date, o.amount
        FROM lab340_orders AS o
        WHERE o.customer_id = p_customer_id
        ORDER BY o.id;

    RETURN NEXT c_orders;

    OPEN c_items FOR
        SELECT i.order_id, i.sku, i.quantity
        FROM lab340_order_items AS i
        JOIN lab340_orders AS o ON o.id = i.order_id
        WHERE o.customer_id = p_customer_id
        ORDER BY i.order_id, i.id;

    RETURN NEXT c_items;

    RETURN;
END;
$fn$;
~~~

Practice:

~~~sql
BEGIN;

SELECT *
FROM pg_temp.lab340_open_cursor_list(2);

FETCH ALL FROM lab340_orders_list_cur;
FETCH ALL FROM lab340_items_list_cur;

CLOSE lab340_orders_list_cur;
CLOSE lab340_items_list_cur;

COMMIT;
~~~

The first SELECT returns **two REFCURSOR rows**, each holding a cursor name—not the orders and items tables directly. Fetching each cursor yields two differently structured datasets.

### 17.1. When to Use OUT Cursors vs. SETOF refcursor?

- **Two named OUT cursors** fit when the interface knows upfront there are exactly two sets: “orders” and “items”.
- **SETOF refcursor** fits when the number of cursors varies dynamically or callers iterate over a cursor list.

Both approaches add transaction, cursor-lifetime, and connection-management complexity. When only one table is needed, `RETURNS TABLE` is far simpler.

## 18. A Single JSONB Value Containing Both Summary and Details

Sometimes a web application wants one self-contained payload without managing multiple cursors or result sets. PostgreSQL can return a `JSONB` value bundling multiple data blocks.

### 18.1. RETURNS JSONB Function

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab340_customer_report_json(
    p_customer_id INTEGER
)
RETURNS JSONB
LANGUAGE SQL
STABLE
AS $fn$
    SELECT jsonb_build_object(
        'customer_id', p_customer_id,
        'paid_total', pg_temp.lab340_paid_total(p_customer_id),
        'orders',
            COALESCE(
                (
                    SELECT jsonb_agg(
                        jsonb_build_object(
                            'order_id', o.id,
                            'order_date', o.order_date,
                            'status', o.status,
                            'amount', o.amount
                        )
                        ORDER BY o.id
                    )
                    FROM lab340_orders AS o
                    WHERE o.customer_id = p_customer_id
                ),
                '[]'::JSONB
            )
    );
$fn$;
~~~

Call:

~~~sql
SELECT pg_temp.lab340_customer_report_json(1)
    AS report_json;
~~~

The output is **one JSONB value** containing `customer_id`, `paid_total`, and an `orders` array.

### 18.2. Advantages

- Single nested value convenient for JSON APIs.
- No need to hold cursors open across multiple statements.
- Empty lists cleanly serialize as `[]`.
- Easy to attach response-version metadata when designing contracts.

### 18.3. Limitations

- No longer separate SQL result sets with simple column metadata.
- The application must parse JSON and govern the JSON schema.
- Payload size can grow huge; packing millions of orders into one giant JSON object incurs heavy memory and network cost.
- Wrapping everything into one JSON scalar does not make the underlying query faster.

**Conclusion:** JSONB is *one structured value holding multiple data groups*, not “multiple result sets” in the JDBC/SQL protocol sense.

## 19. Can One Result Set Hold Multiple Record Types via UNION ALL?

If two datasets can be normalized into **the exact same column structure**, `UNION ALL` can combine them into a single result set.

For example, combining two metrics into a “metric name + value” table:

~~~sql
SELECT 'PAID_COUNT'::TEXT AS metric,
       COUNT(*)::NUMERIC AS value
FROM lab340_orders
WHERE customer_id = 1
  AND status = 'PAID'

UNION ALL

SELECT 'PAID_TOTAL'::TEXT AS metric,
       COALESCE(SUM(amount), 0)::NUMERIC AS value
FROM lab340_orders
WHERE customer_id = 1
  AND status = 'PAID';
~~~

Result: two rows in one result set:

| metric | value |
|---|---:|
| PAID_COUNT | 3 |
| PAID_TOTAL | 430000 |

### 19.1. When Not to Use UNION?

Do not cram order headers and line items into one wide table full of NULL columns merely to avoid reading two sets when the application needs two clean schemas.

`UNION ALL` requires matching column counts and compatible types across SELECTs; it **does not** make the database emit two independent result schemas. Use it only when the goal genuinely is **one unified table sharing one schema**.

## 20. SQL Server: Stored Procedures with Multiple SELECTs and Multiple Result Sets

SQL Server allows a stored procedure to emit multiple result sets from multiple SELECT statements in its body.

T-SQL example, assuming `dbo.Orders` and `dbo.OrderItems` tables exist:

~~~sql
CREATE OR ALTER PROCEDURE dbo.usp_CustomerReport
    @CustomerId INT
AS
BEGIN
    SET NOCOUNT ON;

    -- Result set 1: order list.
    SELECT
        o.Id,
        o.OrderDate,
        o.Amount
    FROM dbo.Orders AS o
    WHERE o.CustomerId = @CustomerId
    ORDER BY o.Id;

    -- Result set 2: order item list.
    SELECT
        i.OrderId,
        i.Sku,
        i.Quantity,
        i.UnitPrice
    FROM dbo.OrderItems AS i
    JOIN dbo.Orders AS o
        ON o.Id = i.OrderId
    WHERE o.CustomerId = @CustomerId
    ORDER BY i.OrderId, i.Id;
END;
~~~

Call:

~~~sql
EXEC dbo.usp_CustomerReport @CustomerId = 1;
~~~

In supporting drivers/clients, calling this procedure emits **two independent result sets**:

1. Set with `Id, OrderDate, Amount`.
2. Set with `OrderId, Sku, Quantity, UnitPrice`.

### 20.1. SET NOCOUNT ON

`SET NOCOUNT ON` suppresses row-count messages in SQL Server procedures. Those update-count messages can affect how clients iterate over returned results; even with it on, write JDBC/client code capable of handling both result sets and update counts rather than assuming the first item is always a table.

### 20.2. SQL Server Functions vs. Procedures

SQL Server has scalar user-defined functions and table-valued functions, whereas stored procedures can return **multiple result sets** from multiple SELECTs. Never conflate procedure capabilities with table-valued function interfaces; they differ in `FROM` usage, side effects, and optimization.

## 21. MySQL/MariaDB: CALL Procedure Returning Multiple Sets

MySQL and MariaDB can also use multiple SELECTs inside a stored procedure to emit multiple result sets.

MySQL client syntax example, assuming `orders` and `order_items` tables exist:

~~~sql
DELIMITER //

CREATE PROCEDURE sp_customer_report(
    IN p_customer_id INT
)
BEGIN
    SELECT id, order_date, amount
    FROM orders
    WHERE customer_id = p_customer_id
    ORDER BY id;

    SELECT
        i.order_id,
        i.sku,
        i.quantity,
        i.unit_price
    FROM order_items AS i
    JOIN orders AS o
        ON o.id = i.order_id
    WHERE o.customer_id = p_customer_id
    ORDER BY i.order_id, i.id;
END//

DELIMITER ;

CALL sp_customer_report(1);
~~~

`DELIMITER` is a **command for certain SQL clients** (allowing entry of procedure bodies containing semicolons), not an SQL statement executed identically across all drivers. In applications, send DDL through JDBC using the driver's supported mechanism without embedding `DELIMITER` in SQL strings.

### 21.1. MySQL Stored Functions vs. Stored Procedures

MySQL stored functions typically return **a single value** and appear in SQL expressions. Stored procedures are invoked via `CALL`, can return **multiple result sets**, and support OUT/INOUT parameters.

MariaDB is conceptually similar, though version-specific syntax and driver support should be checked. Never assume PostgreSQL's `RETURNS TABLE` syntax works in MySQL.

### 21.2. Clients Must Consume All Results

When a procedure emits multiple result sets, some drivers require the client to consume or close all results before sending the next statement on the same connection. In JDBC, `execute` and `getMoreResults` form the standard API for iterating through them.

## 22. Oracle: OUT SYS_REFCURSOR and Multiple Cursors

Oracle commonly uses `SYS_REFCURSOR` to return row sets from PL/SQL procedures, especially when multiple differently structured sets are needed.

Illustrative example on an Oracle schema with `ORDERS` and `ORDER_ITEMS`:

~~~sql
CREATE OR REPLACE PROCEDURE customer_report (
    p_customer_id IN NUMBER,
    p_orders OUT SYS_REFCURSOR,
    p_items  OUT SYS_REFCURSOR
)
AS
BEGIN
    OPEN p_orders FOR
        SELECT id, order_date, amount
        FROM orders
        WHERE customer_id = p_customer_id
        ORDER BY id;

    OPEN p_items FOR
        SELECT i.order_id, i.sku, i.quantity, i.unit_price
        FROM order_items i
        JOIN orders o ON o.id = i.order_id
        WHERE o.customer_id = p_customer_id
        ORDER BY i.order_id, i.id;
END;
/
~~~

On the client side, register the output parameters as refcursors and read each corresponding ResultSet/cursor per driver instructions.

### 22.1. PL/SQL Scalar Functions

Oracle function syntax looks like:

~~~sql
CREATE OR REPLACE FUNCTION double_amount(
    p_amount IN NUMBER
)
RETURN NUMBER
AS
BEGIN
    RETURN p_amount * 2;
END;
/
~~~

Here `RETURN NUMBER` declares the return type; `RETURN p_amount * 2` returns the scalar. This is Oracle syntax, **not PostgreSQL `RETURNS NUMERIC LANGUAGE plpgsql`**.

### 22.2. Other Options

Oracle also offers pipelined table functions and implicit statement results in supported versions. Depending on the use case, multiple `OUT SYS_REFCURSOR` parameters can be very clear; however, the application must properly manage and close cursors and transactions per driver rules.

## 23. SQLite: No CREATE PROCEDURE Like PostgreSQL/MySQL

SQLite provides no standard syntax for creating database-side stored procedures or SQL stored functions like the PostgreSQL/SQL Server/MySQL patterns above.

Applications can:

- Execute one or more separate SELECT statements.
- Register **user-defined functions** through the binding library's API if application-implemented scalars or aggregates are needed.
- Use views, CTEs, or JSON functions for structured queries.

Therefore, never copy `CREATE PROCEDURE ... CALL` to SQLite. An API returning multiple datasets on SQLite is built from multiple queries/ResultSets at the application layer rather than a server-side stored procedure.

## 24. JDBC: Reading a Scalar Function

With PostgreSQL JDBC, invoke a scalar function with `SELECT` and read one cell from the `ResultSet`.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public static BigDecimal paidTotal(
        Connection conn,
        int customerId
) throws SQLException {

    String sql =
        "SELECT pg_temp.lab340_paid_total(?) AS total";

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setInt(1, customerId);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException(
                    "Scalar function did not return a row"
                );
            }

            BigDecimal result = rs.getBigDecimal("total");

            if (rs.next()) {
                throw new SQLException(
                    "Scalar function returned more than one row"
                );
            }

            return result;
        }
    }
}
~~~

### 24.1. Why BigDecimal?

PostgreSQL's `NUMERIC` pairs cleanly with Java `BigDecimal` for exact decimal monetary math. `double` introduces binary floating-point rounding error; never call `getDouble` and treat the result as exact money.

`getBigDecimal` can return `null` if the SQL column is NULL. The lesson's function uses `COALESCE` so totals are non-NULL today, yet repository code must understand the function contract in case the definition changes.

### 24.2. Scalar Does Not Mean JDBC Returns a Raw BigDecimal Directly

JDBC `executeQuery()` returns a **ResultSet**, even when the SELECT contains a single cell. The application must call `rs.next()` and extract the value. “Scalar function” is the SQL contract; the JDBC interface for reading `SELECT` is still `ResultSet`.

## 25. JDBC: Reading a Table-Valued Function

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void printCustomerOrders(
        Connection conn,
        int customerId
) throws SQLException {

    String sql = """
        SELECT order_id, order_date, order_status, amount
        FROM pg_temp.lab340_customer_orders(?)
        ORDER BY order_date DESC, order_id DESC
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setInt(1, customerId);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                int id = rs.getInt("order_id");
                Date date = rs.getDate("order_date");
                String status = rs.getString("order_status");
                BigDecimal amount = rs.getBigDecimal("amount");

                System.out.printf(
                    "%d | %s | %s | %s%n",
                    id, date, status, amount
                );
            }
        }
    }
}
~~~

For customer 4 with no orders, `rs.next()` returns `false` on the very first call. Never fabricate a dummy “id = 0” row to represent an empty set; returning an **empty list** at the application layer is standard.

### 25.1. PreparedStatement Uses the Same Temporary Session Connection

Functions and tables in `pg_temp/lab340` belong to the same practice session; another `Connection` will not see them. In real applications, functions and procedures are deployed to permanent schemas managed via migrations so pooled connections share them.

## 26. JDBC: Reading Multiple Result Sets from a Stored Procedure

With SQL Server/MySQL and JDBC drivers supporting multi-result-set procedures, calling `executeQuery()` and reading only one `ResultSet` drops subsequent sets.

The JDBC API provides:

- `CallableStatement.execute()`: starts execution and returns a boolean indicating **whether the first result is a ResultSet**.
- `getResultSet()`: retrieves the current result set if available.
- `getUpdateCount()`: retrieves the current update count, returning `-1` when no more update counts exist.
- `getMoreResults()`: advances to the next result.

### 26.1. Loop Pattern to Consume All Results

~~~java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public static void readAllProcedureResults(
        Connection conn,
        int customerId
) throws SQLException {

    // JDBC CALL escape syntax; driver handling may vary.
    String callSql = "{ call sp_customer_report(?) }";

    try (CallableStatement cs = conn.prepareCall(callSql)) {
        cs.setInt(1, customerId);

        boolean isResultSet = cs.execute();
        int resultSetNo = 0;

        while (true) {
            if (isResultSet) {
                resultSetNo++;

                try (ResultSet rs = cs.getResultSet()) {
                    ResultSetMetaData md = rs.getMetaData();
                    int columnCount = md.getColumnCount();

                    System.out.println(
                        "Result set #" + resultSetNo
                    );

                    while (rs.next()) {
                        for (int c = 1; c <= columnCount; c++) {
                            System.out.print(
                                md.getColumnLabel(c) + "="
                                + rs.getObject(c) + " "
                            );
                        }
                        System.out.println();
                    }
                }

            } else {
                int updateCount = cs.getUpdateCount();

                if (updateCount == -1) {
                    break;
                }

                System.out.println(
                    "Update count = " + updateCount
                );
            }

            isResultSet = cs.getMoreResults();
        }
    }
}
~~~

### 26.2. Why Must Update Counts Be Handled?

A procedure can run DML before, between, or after SELECT statements. The driver may emit an **update count** instead of a `ResultSet` at some position in the result stream. Writing:

~~~java
if (!cs.execute()) {
    return;
}
~~~

drops all subsequent result sets whenever the first result is an update count. The `getMoreResults/getUpdateCount` loop handles the full sequence properly.

### 26.3. Do Not Assume Result Set Order Can Change Arbitrarily

If a procedure's contract states “Result set 1 = orders; Result set 2 = items”, applications rely on that **exact order**. Adding a debug SELECT inside the procedure causes the application to read the wrong result set.

Treat the **count, order, column names, and column types** of returned result sets as part of the API contract. Keep procedure edits backward-compatible with clients.

### 26.4. Do Not Apply This Loop Directly to PostgreSQL refcursors

The refcursor function in Section 16 returns **one row containing two cursor names**, after which you must `FETCH` each cursor. It does not emit two sequential result sets directly from `SELECT function(...)` in the SQL Server/MySQL style shown here.

PostgreSQL JDBC does offer ways to consume refcursors via `CallableStatement`/`ResultSet` depending on driver version, while still obeying transaction, cursor-lifetime, and driver API rules.

## 27. PostgreSQL JDBC with refcursor: Proper Access Flow

If an application uses the Section 16 pattern, the minimal lifecycle is:

~~~text
Connection A, autoCommit = false
    │
    ├── SELECT * FROM pg_temp.lab340_open_customer_report(?)
    │        → cursor names orders_cur, items_cur
    │
    ├── FETCH ALL FROM orders_cur
    │        → orders ResultSet
    │
    ├── FETCH ALL FROM items_cur
    │        → order items ResultSet
    │
    ├── CLOSE cursors
    │
    └── commit / rollback per business logic
~~~

**Key points:**

1. Use the same `Connection` to open the cursors and `FETCH` them.
2. Keep the transaction open until all `FETCH`es complete.
3. Never treat cursor names as raw user strings concatenated directly into SQL.
4. Always close `ResultSet`, `Statement`, and cursors.
5. Avoid holding cursors/transactions open while waiting on UI interaction.
6. For very large datasets, consider batched fetching and driver streaming instead of `FETCH ALL` at once.

For reports of only a few dozen rows, a `RETURNS TABLE` function or two explicit SQL queries is usually far simpler than managing multiple cursors.

## 28. Choosing Output Shape by API Requirement

Common scenarios and recommended choices:

| Requirement | Appropriate Output | Why |
|---|---|---|
| Compute total PAID revenue for a customer | Scalar `NUMERIC` | Single well-defined quantity |
| Return PAID count and total in one row | Composite / OUT | Single multi-column summary record |
| Customer's order list | `RETURNS TABLE` | Uniform schema, 0..N rows; works with JOIN/WHERE |
| Return full order rows matching table type | `RETURNS SETOF table_name` | Minimal declaration, though strongly coupled to schema |
| Independent orders table and items table | Multiple result sets/cursors or two SELECTs | Each set has its own schema and meaning |
| API returning nested JSON report | Scalar `JSONB` | Easy response packaging, requires JSON parsing |
| Multiple metric groups sharing name/value columns | Single `UNION ALL` set | Unified schema combines cleanly |
| Needs to act like a table inside a larger query | Table-valued function in FROM/LATERAL | Supports further filtering, JOINs, aggregation |
| SQL Server/MySQL procedure returning orders + items | Two SELECTs in procedure | Driver can iterate over multiple ResultSets |
| Oracle procedure returning orders + items | Two `OUT SYS_REFCURSOR` | Client reads each cursor cleanly |

### 28.1. Design the Contract Before Coding

A solid contract specifies:

- Input types, required vs. default parameters.
- Whether output is scalar, single-row, 0..N rows, or multiple result sets.
- Which columns are NOT NULL vs. nullable.
- Whether row ordering is guaranteed, and by which ORDER BY.
- Whether 0 rows or an empty result set is valid.
- How missing data is represented: NULL, 0, empty set, or exception?
- Whether data is modified and whether a transaction is required.
- Table read privileges and function/procedure execution grants.
- Versioning strategy when changing column counts, names, or result-set order.

A result set containing accurate data that violates the expected contract will still break the application.

## 29. Common Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| Using `RETURNS NUMERIC` while returning multiple columns | Result type mismatch | Choose scalar vs. composite/TABLE |
| Thinking `RETURNS TABLE` creates a physical table | Misunderstands storage semantics | It is a function's computed row set |
| Thinking a 100-row table equals 100 result sets | Confuses rows with result sets | One multi-row table is still one result set |
| Using `RETURN expr` like `RETURN QUERY` | Confuses scalar and set-returning functions | Match `RETURNS` declaration |
| Writing PL/pgSQL `SELECT` without INTO/PERFORM/RETURN QUERY | Raises “no destination” error | Specify result destination |
| `RETURNS TABLE` function returning wrong column count/types | Structure mismatch error | Verify each type and position |
| Writing `SELECT f()` expecting separate columns | Returns one composite column | Use `SELECT * FROM f()` |
| Failing to handle customers with zero orders | NULL vs. empty set misread | Define NULL/0/empty contract |
| Marking a table-reading function IMMUTABLE | Planner makes invalid assumptions | Use accurate volatility category |
| Creating permanent functions referencing TEMP TABLEs and forgetting cleanup | Breaks in other sessions | Use test schema/session temp and clean up |
| Expecting PostgreSQL procedures to emit multiple result sets from bare SELECTs | Wrong mechanism | Use refcursor/FETCH, table functions, or JSON |
| Fetching a cursor after autocommit | Cursor already closed | Wrap open and FETCH inside `BEGIN ... COMMIT` |
| Reusing fixed cursor names without closing | Portal name collision | `CLOSE` or use unique names |
| Concatenating request-supplied cursor names into FETCH | SQL injection / invalid identifier risk | Validate and quote identifiers properly |
| Treating JSONB as multiple result sets | Application parses wrong shape | JSONB is one structured scalar |
| Using UNION to force different header/detail schemas together | Awkward columns and semantics | Use multiple sets, JSON, or clean relational queries |
| Reading only the first ResultSet in JDBC | Drops subsequent sets | Use `execute/getMoreResults/getUpdateCount` |
| Ignoring JDBC update counts | Exits result loop prematurely | Handle update counts too |
| Reordering SELECTs inside a procedure | Clients read the wrong set | Preserve API contract/version |
| Holding cursors/transactions open too long | Wastes resources/locks/sessions | Bound results and manage lifetimes |
| Calling functions per customer without measuring | Hidden N+1 queries | Compare with JOIN/GROUP BY and EXPLAIN |
| Assuming every DBMS shares identical `CREATE PROCEDURE` capabilities | Syntax/feature errors | Read docs for exact DBMS and version |

## 30. Practice Exercises with Solutions

Exercises below use `lab340_customers`, `lab340_orders`, and `lab340_order_items` from Section 4; all PostgreSQL examples must run in the same session with functions created in `pg_temp`. SQL Server/MySQL/Oracle snippets are standalone syntax illustrations—**do not run them** on the PostgreSQL temp tables.

### Exercise 1. Scalar PAID Total Revenue for Customer An

**Task:** call the total-amount function created earlier.

~~~sql
SELECT pg_temp.lab340_paid_total(1) AS paid_total;
~~~

**Answer:** single value **430000**.

### Exercise 2. Scalar for a Customer with No Orders

~~~sql
SELECT pg_temp.lab340_paid_total(4) AS paid_total;
~~~

**Answer:** **0** because the function uses `COALESCE(SUM(...),0)`. Without COALESCE, `SUM` over an empty set returns NULL.

### Exercise 3. Single Two-Column Record

~~~sql
SELECT *
FROM pg_temp.lab340_paid_summary(2);
~~~

**Answer:** **one row**, `paid_count = 2` and `paid_total = 350000`. This is not two result sets.

### Exercise 4. RETURNS TABLE for Customer Chi

~~~sql
SELECT *
FROM pg_temp.lab340_customer_orders(3)
ORDER BY order_id;
~~~

**Answer:** 3 rows with IDs **107, 108, 109**; statuses NEW, PAID, PAID respectively; 4 columns.

### Exercise 5. Filtering by Date via Second Parameter

~~~sql
SELECT *
FROM pg_temp.lab340_customer_orders(
    1, DATE '2026-11-01'
);
~~~

**Answer:** one row for order **110**, because An's other three orders were placed in October.

### Exercise 6. Distinguishing Zero Rows from One NULL Row

**Question:** What does `SELECT * FROM pg_temp.lab340_customer_orders(4)` return?

**Answer:** **0 rows**, not a row with `order_id = NULL`. If you use `LEFT JOIN LATERAL` from customer Dũng to that function, the JOIN produces one row for Dũng with NULL order columns.

### Exercise 7. PL/pgSQL RETURN QUERY

~~~sql
SELECT *
FROM pg_temp.lab340_paid_orders_min(200000)
ORDER BY order_id;
~~~

**Answer:** IDs **106** and **109**. Order 102 is excluded because its status is NEW.

### Exercise 8. How Many Result Sets Does RETURN NEXT Emit?

~~~sql
SELECT *
FROM pg_temp.lab340_customer_metrics(1);
~~~

**Answer:** **one result set with two rows**: `PAID_COUNT = 3` and `PAID_TOTAL = 430000`. Two `RETURN NEXT` calls do not create two result sets.

### Exercise 9. How Do RETURN and RETURN QUERY Differ?

**Question:** A `RETURNS NUMERIC` function uses `RETURN v_total`; a `RETURNS TABLE` function uses `RETURN QUERY SELECT ...`. Which one ends the function immediately?

**Answer:** `RETURN v_total` exits the scalar function immediately and returns the value. `RETURN QUERY` appends rows to the result set without terminating immediately; more `RETURN QUERY`/`RETURN NEXT` calls can follow, ending with `RETURN;`.

### Exercise 10. SETOF Full Order Rows

~~~sql
SELECT id, status, amount
FROM pg_temp.lab340_paid_order_rows(1)
ORDER BY id;
~~~

**Answer:** An's 3 PAID orders: IDs 101 (100000), 103 (150000), 110 (180000).

### Exercise 11. Valid Procedure Invocation

~~~sql
CALL pg_temp.lab340_paid_total_proc(1, NULL);
~~~

**Answer:** one row returning INOUT parameter `p_total = 430000`. Do not invoke this procedure via `SELECT pg_temp.lab340_paid_total_proc(...)`.

### Exercise 12. Two Result Sets in PostgreSQL

**Task:** retrieve both the order list and line-item list for customer 2 using refcursors.

~~~sql
BEGIN;

SELECT *
FROM pg_temp.lab340_open_customer_report(2);

FETCH ALL FROM lab340_orders_cur;
FETCH ALL FROM lab340_items_cur;

CLOSE lab340_orders_cur;
CLOSE lab340_items_cur;

COMMIT;
~~~

**Answer:** the first FETCH returns 3 orders (**104, 105, 106**); the second FETCH returns the 3 corresponding line items. The initial `SELECT` from the function returns only **the two cursor names**.

### Exercise 13. Why Do Cursors Need a Transaction?

**Task:** call the refcursor-opening function in an autocommit statement, then run FETCH in a separate statement.

**Answer:** the cursors have already closed when the first implicit transaction ended. Opening and FETCHing must run inside the same transaction, on the same connection, before COMMIT.

### Exercise 14. Is JSONB Multiple Result Sets?

~~~sql
SELECT pg_temp.lab340_customer_report_json(1);
~~~

**Answer:** no. The SQL result is **a single JSONB value** containing `paid_total` and an `orders` array; the application must parse JSON to access its fields.

### Exercise 15. SQL Server Procedure with Two SELECTs

**Question:** A SQL Server procedure has two independent SELECTs—one for orders and one for items—invoked via EXEC. How many result sets can it emit?

**Answer:** up to **two independent result sets**, depending on execution path and driver. Java/JDBC must handle `getMoreResults()` and potential update counts rather than reading only the first set.

### Exercise 16. Update Count Preceding a Result Set

**Question:** JDBC `CallableStatement.execute()` returns `false` because the first result is an update count. Should the loop stop?

**Answer:** no. Inspect `getUpdateCount()`, then call `getMoreResults()` to continue. Stop only when there are no more result sets and `getUpdateCount() == -1` per the API loop pattern.

### Exercise 17. Spotting a RETURN QUERY Data Type Mismatch

**Question:** A function declares `RETURNS TABLE(order_id INTEGER, amount NUMERIC)` while its SELECT returns `order_id, status TEXT`.

**Answer:** the second column is incompatible with `NUMERIC`; the function breaks its contract. Select the actual `amount` expression or redesign `RETURNS TABLE`, never forcing a meaningless cast.

### Exercise 18. Choosing Function vs. Procedure

**Question:** should you use a scalar in a SELECT over a customer list, or run a multi-step mutating workflow that reports results?

**Answer:** read-only scalar calculations fit a `RETURNS NUMERIC` function. Multi-step mutating workflows with side effects fit a procedure or service transaction depending on the DBMS. Never use data-returning convenience as an excuse to bypass transaction/permission boundaries.

### Exercise 19. Why Do SUM and COUNT Differ on an Empty Set?

~~~sql
SELECT
    COUNT(*) AS cnt,
    SUM(amount) AS total
FROM lab340_orders
WHERE customer_id = 4;
~~~

**Answer:** `cnt = 0`, `total = NULL`. `SUM` does not default to 0 automatically. Wrap in `COALESCE` if your contract defines empty totals as 0.

### Exercise 20. Designing a Reporting API

**Question:** An API needs customer An's total PAID revenue, order list, and line-item list. Suggest two options and their trade-offs.

**Suggested Answer:**

- **Option A:** a scalar total, a table function for orders, and a query for line items (or a function returning two refcursors). Preserves explicit SQL typing, at the cost of multiple reads/result sets and cursor/transaction lifecycle management when using refcursors.
- **Option B:** one `JSONB` containing the total and two arrays. Easy JSON API packaging, but requires JSON parsing, payload size limits, and JSON schema governance.
- In both options, define a stable output contract, access permissions, deterministic ordering, and benchmark real performance.

## 31. Checklist When Designing Function/Procedure Outputs

1. **Is the output one value or a table?** Do not guess from how an SQL client displays it.
2. **Does the table always have one row or 0..N rows?**
3. **Do multiple OUT columns mean one record or multiple result sets?**
4. **Do two datasets have different schemas?** If so, consider multiple result sets, cursors, or JSON.
5. **Do `RETURNS` and `RETURN`/`RETURN QUERY`/`RETURN NEXT` match?**
6. **Do output columns match in count, position, name, and data type?**
7. **Is missing data represented by NULL, 0, an empty set, or an exception?**
8. **Does the result set require a deterministic ORDER BY?**
9. **Should you expose an entire table type via SETOF, or define a dedicated contract with RETURNS TABLE?**
10. **Are data-reading functions marked with accurate volatility?**
11. **If a procedure returns multiple result sets, are their count and order stable?**
12. **If using refcursors, is the transaction kept open until FETCH finishes?**
13. **Are cursors closed and named without collision?**
14. **Does your driver version support the chosen OUT/REF_CURSOR mechanism?**
15. **Does JDBC consume both ResultSets and update counts?**
16. **Is the schema/metadata standardized at the API tier for safe versioning?**
17. **Are payload sizes reasonably bounded?**
18. **Are functions called per row causing N+1 queries?**
19. **Do functions/procedures have appropriate execute and underlying table read privileges?**
20. **Have you accounted for dialect differences across PostgreSQL, SQL Server, MySQL, Oracle, and SQLite?**

## 32. Summary

SQL functions and procedures can deliver data in vastly different shapes; picking the right shape is fundamental to database-application interface design.

- **A single value** is typically returned via a `RETURNS NUMERIC/TEXT/INTEGER/...` function using `RETURN expression` or a valid SQL query.
- **A multi-column single record** can be expressed with multiple `OUT` parameters, yet it remains **one row**, not multiple result sets.
- **A 0..N row table** is expressed with `RETURNS TABLE(...)` or `RETURNS SETOF ...`; in PL/pgSQL, use `RETURN QUERY` or `RETURN NEXT` to build the row set.
- **Multiple independent result sets** are not the same as a multi-row table. PostgreSQL can use **multiple refcursors fetched within the same transaction**; SQL Server/MySQL can emit result sets directly from multiple SELECTs inside a procedure; Oracle can use multiple `OUT SYS_REFCURSOR` parameters.
- **JSONB** can bundle multiple groups into one value, yet it remains **a single SQL scalar holding structured JSON**, not separate ResultSets.
- In **JDBC**, scalar and table functions invoked via SELECT are read through `ResultSet`; stored procedures returning multiple results require an `execute() / getResultSet() / getMoreResults() / getUpdateCount()` loop.
- Data types, empty sets, NULLs, row ordering, cursor lifetimes, read privileges, and contract versioning must all be designed explicitly.

Always start by asking **whether the application needs one value, one record, one multi-row table, or multiple independent tables**. Then pick `RETURNS`, `RETURN`, `RETURNS TABLE/SETOF`, `OUT/INOUT`, `refcursor`, or multi-result-set mechanisms tailored to **your exact DBMS and driver**, rather than forcing one syntax onto every output shape.
