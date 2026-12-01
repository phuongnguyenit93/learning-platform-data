# Input Parameters, Output Parameters, and Return Types

When writing a `SELECT` statement, we place filters and formulas directly inside the query. In a larger application, however, many operations need to be **named, reused, and accept external inputs**: calculating a discounted price, returning a customer's total order count, listing orders above a threshold, or replenishing inventory.

**Stored procedures** and **functions** encapsulate these operations inside the database. To use them properly, you must first answer:

1. **What are the inputs?** Which parameters must the caller supply, and with what data types?
2. **Where are the outputs?** Are results returned via `RETURN`, `OUT`/`INOUT` parameters, or a set of rows?
3. **What is the result shape?** A single number, a text value, multiple columns in a single row, multiple rows, or no meaningful value?
4. **Which statement invokes it?** In PostgreSQL, a function is typically called via `SELECT`; a procedure is called via `CALL`.

Examples:

~~~sql
-- Function: takes price and discount percentage, returns one value.
SELECT lab_r337_final_price(200.00, 15);

-- Table-returning function: takes customer ID, returns multiple order rows.
SELECT *
FROM lab_r337_paid_orders(1);

-- Procedure: takes SKU, increment quantity, and returns new stock via INOUT.
CALL lab_r337_add_stock('PEN', 3, NULL);
~~~

The functions and procedure in these three lines will be **fully created** in subsequent sections; do not run them before creating the sample tables and routines.

This lesson belongs to **Database SQL → Procedures and Functions**, focusing on **input parameters, output parameters, bidirectional parameters, and return types**. The main examples use **PostgreSQL with PL/pgSQL and SQL**. At the end, we compare MySQL, SQL Server, Oracle, and SQLite dialects to avoid mistaking one dialect's syntax for a universal rule across all DBMSs.

## 1. Distinguishing Parameter, Argument, and Return Value

When **defining** a routine, you declare **parameters**. When **calling** a routine, you pass **arguments**.

~~~sql
-- p_price, p_discount_pct are PARAMETERS in the definition.
CREATE FUNCTION some_function(
    p_price NUMERIC,
    p_discount_pct NUMERIC
)
RETURNS NUMERIC
...

-- 200.00, 15 are ARGUMENTS at the call site.
SELECT some_function(200.00, 15);
~~~

The snippet above only illustrates structure and **is not a complete runnable `CREATE FUNCTION` statement** because it lacks an executable body.

| Concept | Meaning |
| --- | --- |
| **Parameter** | Name and data type declared in the function/procedure signature |
| **Argument** | Value/expression supplied at the call site |
| **Parameter mode** | How a parameter is used: `IN`, `OUT`, `INOUT`, and sometimes `VARIADIC` depending on dialect |
| **Return type** | Data type the function declares it will return |
| **Return value** | Actual value emitted by the function |
| **Result set** | Set of returned rows; may contain one, many, or zero rows |
| **Signature** | Routine identifier metadata, primarily the name and input argument types per DBMS rules |

**Do not confuse an “OUT parameter” with a “RETURN expression”.** Both can deliver results, but they are two distinct mechanisms. A PostgreSQL function can return a number via `RETURN 42`, return multiple fields via `OUT` parameters, or return multiple rows via `RETURNS TABLE`.

## 2. Three Key Parameter Modes: IN, OUT, INOUT

In PostgreSQL, the basic modes are:

| Mode | Passes data in on call? | Routine sends result out? | Meaning |
| --- | --- | --- | --- |
| **`IN`** | **Yes** | Not through that parameter itself | Receives an input value |
| **`OUT`** | Does not accept an input value in the business sense | **Yes** | Defines an output field |
| **`INOUT`** | **Yes** | **Yes** | Both receives an initial value and returns the final value |

Diagram:

~~~text
CALLER                     FUNCTION / PROCEDURE

value -------- IN --------> read and use

result <------ OUT -------- assign value inside routine

initial ----- INOUT ------> read, compute, reassign
final <------ INOUT ------- return value after processing
~~~

### 2.1. IN: Input Used Only for Computation or Filtering

For example, calculating a discounted price needs two inputs: base price and discount percentage.

~~~sql
-- Conceptual:
IN p_price NUMERIC
IN p_discount_pct NUMERIC
~~~

The caller passes `200.00` and `15`. The routine uses both values to compute **170.00**, rather than returning the result by “mutating `p_price` on the caller's side”.

In PL/pgSQL, an input parameter name can be used like a local variable inside the routine per language rules; even if internal logic reassigns it, that **does not make an IN parameter an output of the call**. A routine's interface must still be read from its parameter modes and return type.

### 2.2. OUT: Defining Named Outputs

A function computing customer statistics might need to return **two values**: number of PAID orders and total PAID amount.

~~~sql
OUT p_order_count BIGINT
OUT p_total NUMERIC
~~~

When creating a PostgreSQL function with two `OUT` parameters, the return type is inferred from those output fields. The caller supplies **inputs** such as customer ID, while the output appears as **a row with named columns**.

### 2.3. INOUT: One Parameter for Both Input and Output

Suppose a routine takes `7`, doubles it, and returns `14` through the same parameter:

~~~sql
INOUT p_number INTEGER
~~~

This is a **bidirectional interface**. With a PostgreSQL function, the caller passes a value via `SELECT function_name(7)` and receives the function's result; it does not directly mutate an external SQL variable. With `CALL` in PL/pgSQL, an `INOUT` argument can be a **variable** that receives the returned value when the procedure finishes.

### 2.4. Which Mode Is the Default?

In PostgreSQL, if you declare:

~~~sql
p_customer_id INTEGER
~~~

the function/procedure parameter defaults to **`IN`**. Writing `IN p_customer_id INTEGER` makes the intent clearer, though it is not required in every definition.

Do not assume this syntax means the exact same thing in every SQL dialect: MySQL, SQL Server, and Oracle have different rules for declaring outputs.

## 3. Setting Up the Hands-On Dataset

This lesson uses two tables:

- `lab_r337_orders` to practice **functions with input parameters, output parameters, and multiple return shapes**.
- `lab_r337_inventory` to practice **procedures that update inventory and return values via INOUT**.

Run the following script **once in a dedicated PostgreSQL practice database** when these two tables do not yet exist. All routines created in this lesson use the `lab_r337_` prefix for easy identification. Do not run data-modification exercises on a production database.

### 3.1. Orders Table

~~~sql
CREATE TABLE lab_r337_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    order_status VARCHAR(12) NOT NULL
        CHECK (order_status IN ('PAID', 'PENDING', 'CANCELLED'))
);

INSERT INTO lab_r337_orders
    (order_id, customer_id, amount, order_status)
VALUES
    (1001, 1, 120.00, 'PAID'),
    (1002, 1,  80.00, 'PAID'),
    (1003, 1,  40.00, 'CANCELLED'),
    (1004, 2, 250.00, 'PAID'),
    (1005, 2,  50.00, 'PENDING'),
    (1006, 3,  90.00, 'PAID'),
    (1007, 1, 200.00, 'PAID'),
    (1008, 2,  75.00, 'PAID');
~~~

Verify:

~~~sql
SELECT order_id, customer_id, amount, order_status
FROM lab_r337_orders
ORDER BY order_id;
~~~

| Customer | PAID Orders | PAID Total | Non-PAID Orders |
| ---: | --- | ---: | --- |
| 1 | 1001, 1002, 1007 | 400.00 | 1003 CANCELLED |
| 2 | 1004, 1008 | 325.00 | 1005 PENDING |
| 3 | 1006 | 90.00 | None |
| 4 | None | 0.00 per aggregation rule | None |

**Amounts in this lesson are illustrative units** without currency conversion. Summary functions will count only rows with `order_status = 'PAID'`.

### 3.2. Inventory Table

~~~sql
CREATE TABLE lab_r337_inventory (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    stock_qty INTEGER NOT NULL CHECK (stock_qty >= 0)
);

INSERT INTO lab_r337_inventory (sku, product_name, stock_qty)
VALUES
    ('PEN', 'Blue ballpoint pen', 12),
    ('NOTE', 'Notebook', 5),
    ('MOUSE', 'Computer mouse', 0);
~~~

~~~sql
SELECT sku, product_name, stock_qty
FROM lab_r337_inventory
ORDER BY sku;
~~~

| sku | product_name | stock_qty |
| --- | --- | ---: |
| MOUSE | Computer mouse | 0 |
| NOTE | Notebook | 5 |
| PEN | Blue ballpoint pen | 12 |

In inventory-modifying examples, we will use **`BEGIN ... ROLLBACK`** to test safely without altering the baseline data for later exercises.

## 4. Function with IN Parameters Returning a Single Value

Goal: accept a base price and discount percentage; return the discounted price.

### 4.1. PostgreSQL Function Definition

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_final_price(
    IN p_price NUMERIC,
    IN p_discount_pct NUMERIC
)
RETURNS NUMERIC
LANGUAGE plpgsql
IMMUTABLE
AS $fn$
BEGIN
    IF p_price IS NULL OR p_discount_pct IS NULL THEN
        RETURN NULL;
    END IF;

    IF p_price < 0 THEN
        RAISE EXCEPTION 'Price must not be negative';
    END IF;

    IF p_discount_pct < 0 OR p_discount_pct > 100 THEN
        RAISE EXCEPTION 'Discount must be between 0 and 100';
    END IF;

    RETURN ROUND(
        p_price * (1 - p_discount_pct / 100),
        2
    );
END;
$fn$;
~~~

Explanation:

| Component | Meaning |
| --- | --- |
| `CREATE OR REPLACE FUNCTION` | Creates the function or updates its body/attributes when one with the same signature already exists |
| `IN p_price NUMERIC` | Input parameter for price |
| `IN p_discount_pct NUMERIC` | Input parameter for discount percentage |
| `RETURNS NUMERIC` | Function declares a `NUMERIC` return type |
| `LANGUAGE plpgsql` | Body written in PostgreSQL's PL/pgSQL procedural language |
| `IMMUTABLE` | Declares that output depends solely on inputs under deterministic conditions, reading no table state or clock |
| `AS $fn$ ... $fn$` | Dollar-quoted body, avoiding escaping single quotes inside the body |
| `RETURN expression;` | Exits the function and returns a scalar value |

`RETURN` must match `RETURNS NUMERIC`. In this example, the calculation and `ROUND(..., 2)` return a compatible numeric value.

### 4.2. Calling the Function in SELECT

~~~sql
SELECT lab_r337_final_price(200.00, 15) AS final_amount;
~~~

Result:

| final_amount |
| ---: |
| 170.00 |

Because `200 × (1 − 15/100) = 170`.

Another call:

~~~sql
SELECT lab_r337_final_price(125.50, 20) AS final_amount;
~~~

Result: **100.40**.

### 4.3. Using the Function with Table Columns

A function can be called inside a `SELECT` expression:

~~~sql
SELECT
    order_id,
    amount,
    lab_r337_final_price(amount, 10) AS after_10_pct_discount
FROM lab_r337_orders
WHERE order_status = 'PAID'
ORDER BY order_id;
~~~

The function takes each row's `amount` and computes the price after a 10% discount. This lets you **reuse logic** without duplicating the formula across every query.

Do not assume that because a function is written in PL/pgSQL it is automatically faster than a direct SQL expression. Function calls have distinct overhead and optimization behavior; evaluate performance after ensuring business correctness.

### 4.4. What Does Passing NULL Mean?

~~~sql
SELECT lab_r337_final_price(100.00, NULL) AS final_amount;
~~~

The function above **deliberately returns `NULL`** if either argument is missing. Do not treat `NULL` as 0 or as “please use the default parameter”.

In a real application, the policy may differ: raise an error on missing discount, apply 0% discount, or return NULL. What matters is **designing and documenting the rule**, rather than letting behavior stay implicit.

## 5. Default Values for IN Parameters: DEFAULT

Not every parameter needs to be supplied on every call. If the discount percentage defaults to **0%**, you can declare:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_price_with_default(
    IN p_price NUMERIC,
    IN p_discount_pct NUMERIC DEFAULT 0
)
RETURNS NUMERIC
LANGUAGE plpgsql
IMMUTABLE
AS $fn$
BEGIN
    IF p_price IS NULL OR p_discount_pct IS NULL THEN
        RETURN NULL;
    END IF;

    IF p_price < 0
       OR p_discount_pct < 0
       OR p_discount_pct > 100 THEN
        RAISE EXCEPTION 'Invalid price or discount';
    END IF;

    RETURN ROUND(
        p_price * (1 - p_discount_pct / 100),
        2
    );
END;
$fn$;
~~~

When calling:

~~~sql
SELECT lab_r337_price_with_default(200.00) AS no_discount;

SELECT lab_r337_price_with_default(200.00, 15) AS with_discount;
~~~

Results are **200.00** and **170.00**, respectively.

### 5.1. DEFAULT Only Applies When the Argument Is Omitted

Compare:

~~~sql
SELECT lab_r337_price_with_default(200.00);
-- p_discount_pct = 0 via DEFAULT

SELECT lab_r337_price_with_default(200.00, 0);
-- p_discount_pct = 0 explicitly passed by caller

SELECT lab_r337_price_with_default(200.00, NULL);
-- p_discount_pct = NULL passed by caller; function returns NULL
~~~

These three calls **do not share the same interface meaning**, even though the first two produce the same output value. When an argument is explicitly passed as `NULL`, PostgreSQL **does not substitute DEFAULT**.

### 5.2. Parameters with DEFAULT Usually Follow Required Parameters

An ergonomic declaration:

~~~sql
CREATE FUNCTION example(
    p_required INTEGER,
    p_optional INTEGER DEFAULT 10
)
RETURNS INTEGER ...
~~~

In PostgreSQL, **input** parameters appearing after an input parameter with a default value must also obey appropriate default rules. Placing **required parameters first and optional parameters last** keeps the signature readable and easy to call positionally.

The `example` snippet only illustrates signature layout; `...` is not a valid runnable body.

## 6. Positional Notation and Named Notation

### 6.1. Positional Notation

~~~sql
SELECT lab_r337_price_with_default(200.00, 15);
~~~

PostgreSQL maps:

~~~text
200.00 --> p_price
15     --> p_discount_pct
~~~

If you swap the two values, the statement may still **type-check as numbers** while producing the wrong business result:

~~~sql
-- Syntactically valid numbers, but NOT 15% off 200:
SELECT lab_r337_price_with_default(15, 200);
~~~

In our sample function, `200` exceeds the percentage range and raises an error. In a function without range validation, swapping parameters of the same type can silently return wrong results without the database noticing.

### 6.2. Named Notation

PostgreSQL supports passing arguments by name using `=>`:

~~~sql
SELECT lab_r337_price_with_default(
    p_discount_pct => 15,
    p_price => 200.00
) AS final_amount;
~~~

The result is still **170.00**, even though the written order was reversed. Named notation is especially helpful when a routine has several parameters of the same type or multiple optional parameters.

You can also write:

~~~sql
SELECT lab_r337_price_with_default(
    p_price => 200.00
) AS final_amount;
~~~

Since `p_discount_pct` is omitted, it receives `DEFAULT 0`.

### 6.3. Mixed Notation

PostgreSQL allows mixing positional and named arguments under specific rules, provided **all positional arguments appear before any named arguments** to avoid ambiguity. For maintainability, prefer either pure positional calls when simple or named calls when many optional fields exist.

### 6.4. Parameter Names Are Part of the API Contract for Named Calls

If an application calls:

~~~sql
SELECT lab_r337_price_with_default(
    p_discount_pct => 15,
    p_price => 200.00
);
~~~

renaming `p_discount_pct` in the signature can **break** existing named calls, even though the parameter count and types did not change. Treat parameter names as part of the API contract whenever callers depend on named notation.

## 7. Functions with OUT: Returning Multiple Result Columns

Requirement: given `customer_id`, return **count of PAID orders** and **total PAID amount**.

In PostgreSQL, two `OUT` parameters can describe the returned record shape.

### 7.1. Function Definition

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_paid_summary(
    IN p_customer_id INTEGER,
    OUT p_order_count BIGINT,
    OUT p_total NUMERIC
)
LANGUAGE plpgsql
STABLE
AS $fn$
BEGIN
    SELECT
        COUNT(*),
        COALESCE(SUM(o.amount), 0)
    INTO
        p_order_count,
        p_total
    FROM lab_r337_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.order_status = 'PAID';
END;
$fn$;
~~~

Notice this function **does not explicitly write `RETURNS RECORD`**. PostgreSQL infers the result type from the **two `OUT` parameters**. With two output fields, the result has a composite/record shape containing `p_order_count` and `p_total`.

In PL/pgSQL, when a function has `OUT` parameters, those parameters act as **output variables**. Here `SELECT ... INTO ...` assigns the query results into them. Reaching the end of the body returns the assigned output values.

**Note on `SELECT ... INTO`:** inside **PL/pgSQL**, this syntax **assigns query results into variables**, unlike SQL-level `SELECT INTO` used to create tables in certain engines or contexts. Always identify the execution language when writing routines.

### 7.2. Calling a Function with OUT

~~~sql
SELECT *
FROM lab_r337_paid_summary(1);
~~~

Result:

| p_order_count | p_total |
| ---: | ---: |
| 3 | 400.00 |

For customer 2:

~~~sql
SELECT *
FROM lab_r337_paid_summary(2);
~~~

| p_order_count | p_total |
| ---: | ---: |
| 2 | 325.00 |

The caller passes **one argument** `p_customer_id`. The two `OUT` parameters **are not input arguments to supply** when calling the function via `SELECT`.

### 7.3. What If the Customer Has No PAID Orders?

~~~sql
SELECT *
FROM lab_r337_paid_summary(4);
~~~

Result:

| p_order_count | p_total |
| ---: | ---: |
| 0 | 0.00 |

Because `COUNT(*)` over an empty set yields **0**, `SUM(amount)` over an empty set yields **NULL**, and `COALESCE(..., 0)` converts the total to **0 per the reporting rule in this lesson**.

The function **returns one summary row containing zeros**, not “an empty result set”. The difference from a `RETURNS TABLE` function when no orders exist is explained below.

### 7.4. How OUT Differs from a RETURN Expression

In a scalar function:

~~~sql
RETURN ROUND(..., 2);
~~~

the return payload is **the expression's value**. In a function with `OUT`:

~~~sql
p_order_count := 3;
p_total := 400;
RETURN;
~~~

`RETURN;` (with no expression) returns the **current OUT variables**. In PL/pgSQL, `RETURN expression;` **is not valid** for a function whose output is declared via `OUT`/`INOUT`.

You do not have to write `RETURN;` at the end of `lab_r337_paid_summary` because a function with OUT parameters can simply reach the end of its body and emit the OUT variables. Writing `RETURN;` explicitly can still make early-exit control flow clearer.

## 8. INOUT Functions: Receiving and Returning the Same Parameter

Create a small function:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_double(
    INOUT p_number INTEGER
)
LANGUAGE plpgsql
IMMUTABLE
AS $fn$
BEGIN
    IF p_number IS NOT NULL THEN
        p_number := p_number * 2;
    END IF;
END;
$fn$;
~~~

Call:

~~~sql
SELECT lab_r337_double(7) AS doubled;
~~~

Result:

| doubled |
| ---: |
| 14 |

`p_number` initially receives **7**, is reassigned to **14**, and the final value of the `INOUT` parameter becomes the function's return value.

### 8.1. Does INOUT Mutate Variables in the SQL Editor?

No. When writing:

~~~sql
SELECT lab_r337_double(7);
~~~

`7` is a literal; PostgreSQL returns **14** to the query. It cannot “mutate the literal 7” or automatically modify an external variable. `INOUT` describes the routine's bidirectional interface; how the result is received depends on **function vs. procedure** and the **calling context**.

### 8.2. What If the Input Is NULL?

~~~sql
SELECT lab_r337_double(NULL::INTEGER) AS doubled;
~~~

The function above skips the multiplication and returns **NULL**. Writing `::INTEGER` specifies the argument type explicitly; this also helps when overloaded functions share a name and an untyped `NULL` cannot determine the target signature.

### 8.3. When Should INOUT Be Used?

`INOUT` can be convenient for transforming an existing value. For a **pure scalar function**, however, the interface:

~~~sql
CREATE FUNCTION double_number(p_number INTEGER)
RETURNS INTEGER ...
~~~

is usually clearer to SQL callers than `INOUT` when the output is simply a numeric result. `INOUT` shines in procedures, where variables passed into `CALL` can receive updated values inside a procedural block.

## 9. RETURNS: Functions Must Declare an Appropriate Return Type

In PostgreSQL, functions can declare several result shapes:

| Declaration | Result Shape | Example |
| --- | --- | --- |
| `RETURNS INTEGER` | A single integer value | Scalar count |
| `RETURNS NUMERIC` | A single decimal value | Price calculation |
| `RETURNS TEXT` | A string | Code normalization/formatting |
| `RETURNS BOOLEAN` | A TRUE/FALSE/NULL value | Condition check |
| `RETURNS DATE` / `TIMESTAMP` | A date/timestamp | Due-date calculation |
| `RETURNS VOID` | No business value to retrieve | Permitted side-effect function |
| `RETURNS RECORD` | A record whose structure is determined at call time | Returning multiple fields without OUT |
| `RETURNS TABLE (c1 type, ...)` | **Set of rows** with named columns | List of orders |
| `RETURNS SETOF INTEGER` | **Set of integer values** | List of order IDs |
| `RETURNS SETOF some_composite_type` | **Set of rows matching a composite type** | Rows of a declared table/type |

A **single-value result** differs from a **multi-row result**. A regular function declared `RETURNS NUMERIC` does not automatically turn into a list just because it executes a multi-row query internally.

### 9.1. Data Types Must Match RETURN

Example:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_plus_one(
    IN p_number INTEGER
)
RETURNS INTEGER
LANGUAGE sql
IMMUTABLE
AS $sql$
    SELECT p_number + 1;
$sql$;
~~~

~~~sql
SELECT lab_r337_plus_one(9) AS result;
~~~

Result: **10**.

If the body returns a value incompatible with the declared type, PostgreSQL may reject it at **function creation time or at runtime**, depending on the language and check involved. Even when an implicit cast exists, relying on it is no excuse for an ambiguous interface.

### 9.2. Financial Figures: Prefer NUMERIC

In pricing examples, `NUMERIC` represents exact decimal numbers according to decimal rules, making it well suited for monetary math. `REAL`/`DOUBLE PRECISION` use binary floating-point representation, which can introduce representation inaccuracies and require explicit rounding handling.

Returning `NUMERIC` does not solve every financial requirement by itself: you still need rules for currency units, calculation timing, taxes, rounding policies, and exception handling.

### 9.3. OUT Parameters and RETURNS TABLE Cannot Be Arbitrarily Combined

In PostgreSQL, `RETURNS TABLE (column_name type, ...)` declares the **output columns** of a set-returning function, with semantics equivalent to an output schema for the result set. Therefore, you cannot mix `RETURNS TABLE(...)` with a separate `OUT`/`INOUT` parameter list as if there were two independent output schemas.

Choose one consistent form:

- Need **one row with multiple fields**: `OUT` parameters are a clean choice.
- Need **a set of rows with named columns**: `RETURNS TABLE(...)`.
- Need **a set of scalars of one type**: `RETURNS SETOF type`.

## 10. RETURNS TABLE: Multi-Row, Multi-Column Output

Suppose we need all PAID orders for a customer, optionally filtered by a **minimum amount**.

### 10.1. Table-Returning Function Definition

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_paid_orders(
    IN p_customer_id INTEGER,
    IN p_min_amount NUMERIC DEFAULT 0
)
RETURNS TABLE (
    order_id INTEGER,
    paid_amount NUMERIC
)
LANGUAGE plpgsql
STABLE
AS $fn$
BEGIN
    RETURN QUERY
    SELECT
        o.order_id,
        o.amount
    FROM lab_r337_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.order_status = 'PAID'
      AND o.amount >= p_min_amount
    ORDER BY o.order_id;
END;
$fn$;
~~~

Components:

- `p_customer_id`: **required IN** parameter.
- `p_min_amount`: **optional IN** parameter defaulting to 0.
- `RETURNS TABLE(order_id INTEGER, paid_amount NUMERIC)`: output has **two columns** with defined names and types.
- `RETURN QUERY SELECT ...`: appends **rows from the query** to the PL/pgSQL function's result set.

In this function, `order_id` in `RETURNS TABLE` is also an **output variable name** in PL/pgSQL, so the `SELECT` explicitly qualifies `o.order_id` with a table alias. This avoids ambiguity between the table column and the function's output variable.

### 10.2. Calling the Table-Returning Function

~~~sql
SELECT *
FROM lab_r337_paid_orders(1)
ORDER BY order_id;
~~~

Result:

| order_id | paid_amount |
| ---: | ---: |
| 1001 | 120.00 |
| 1002 | 80.00 |
| 1007 | 200.00 |

Calling with a threshold:

~~~sql
SELECT *
FROM lab_r337_paid_orders(1, 100)
ORDER BY order_id;
~~~

| order_id | paid_amount |
| ---: | ---: |
| 1001 | 120.00 |
| 1007 | 200.00 |

Order 1002 has amount 80, so it falls below the 100 threshold. Order 1003 is CANCELLED, so it is excluded even though it belongs to customer 1.

### 10.3. What Is Returned When No Rows Match?

~~~sql
SELECT *
FROM lab_r337_paid_orders(4);
~~~

The result is an **empty set, 0 rows**. It **does not automatically return a row of two NULLs**, nor does it return a zero-sum row.

Compare with:

~~~sql
SELECT *
FROM lab_r337_paid_summary(4);
~~~

the aggregation function using `COUNT/SUM` with `OUT` returns **one row `(0, 0)`**. One is a **list of orders**, and the other is a **summary record**; they are two distinct output contracts.

### 10.4. RETURNS TABLE Can Be Used Directly in FROM / JOINs

~~~sql
SELECT
    p.order_id,
    p.paid_amount
FROM lab_r337_paid_orders(2) AS p
WHERE p.paid_amount >= 100
ORDER BY p.order_id;
~~~

Customer 2 has two PAID orders: 250 and 75. After filtering for `>= 100`, only **order_id 1004** with amount **250.00** remains.

A table-returning function can appear in `FROM` as a row source, though that does not make it a permanent stored table. Its rows are produced according to function execution semantics at call time.

## 11. RETURNS SETOF: Returning Multiple Values or Multiple Rows

`SETOF` indicates that a function can return **multiple elements** of the same type.

### 11.1. SETOF INTEGER

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_paid_order_ids(
    IN p_customer_id INTEGER
)
RETURNS SETOF INTEGER
LANGUAGE sql
STABLE
AS $sql$
    SELECT o.order_id
    FROM lab_r337_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.order_status = 'PAID'
    ORDER BY o.order_id;
$sql$;
~~~

Calling in `FROM`:

~~~sql
SELECT id.order_id
FROM lab_r337_paid_order_ids(2) AS id(order_id)
ORDER BY id.order_id;
~~~

The result is **1004** and **1008**, one ID per row.

### 11.2. SETOF Is Not an ARRAY

Two distinct contracts:

| Declaration | Meaning |
| --- | --- |
| `RETURNS SETOF INTEGER` | Returns multiple **rows**, each containing one integer |
| `RETURNS INTEGER[]` | Returns **one value of integer array type**; the array may hold multiple elements |

In SQL, a set-returning function integrates naturally with `FROM`, `JOIN`, `WHERE`, and relational operations. An array fits when the caller specifically wants **a single array-valued column**. Never choose between them merely because both “hold multiple numbers”.

### 11.3. SETOF Composite Type

PostgreSQL can also return a set of rows matching a table's row type:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_customer_order_rows(
    IN p_customer_id INTEGER
)
RETURNS SETOF lab_r337_orders
LANGUAGE sql
STABLE
AS $sql$
    SELECT o.*
    FROM lab_r337_orders AS o
    WHERE o.customer_id = p_customer_id
    ORDER BY o.order_id;
$sql$;
~~~

~~~sql
SELECT order_id, amount, order_status
FROM lab_r337_customer_order_rows(1)
ORDER BY order_id;
~~~

The result includes orders **1001, 1002, 1003, 1007** for customer 1, including the CANCELLED order because this function **does not filter `order_status`**. Unlike `lab_r337_paid_orders`, it returns **every column of the source table's row type**.

**Trade-off:** tying the return type directly to a table type means schema changes to the table can impact dependent routines. `RETURNS TABLE(...)` with explicitly selected columns usually provides a more stable API if you do not want to expose the entire internal table schema.

## 12. How RETURN, RETURN NEXT, and RETURN QUERY Differ

These three constructs are easily confused in PL/pgSQL:

| Syntax | Used With | Effect |
| --- | --- | --- |
| `RETURN expression;` | Function returning **one value** without OUT | Ends the function and returns that value |
| `RETURN;` | Function with OUT/INOUT, or set-returning function when finishing | Ends execution, returning current OUT values or finishing the result set |
| `RETURN NEXT expression;` | `RETURNS SETOF ...` function | Appends **one element/row** to the result set |
| `RETURN QUERY SELECT ...;` | Set-returning function | Appends **multiple rows from a query** to the result set |

### 12.1. Scalar RETURN Example

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_is_large(
    IN p_amount NUMERIC
)
RETURNS BOOLEAN
LANGUAGE plpgsql
IMMUTABLE
AS $fn$
BEGIN
    IF p_amount IS NULL THEN
        RETURN NULL;
    END IF;

    RETURN p_amount >= 100;
END;
$fn$;
~~~

~~~sql
SELECT
    lab_r337_is_large(120.00) AS large_120,
    lab_r337_is_large(80.00) AS large_80,
    lab_r337_is_large(NULL) AS large_null;
~~~

Logical results: **TRUE**, **FALSE**, **NULL**.

### 12.2. RETURN NEXT Example

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_sequence(
    IN p_max INTEGER
)
RETURNS SETOF INTEGER
LANGUAGE plpgsql
IMMUTABLE
AS $fn$
DECLARE
    v_num INTEGER;
BEGIN
    IF p_max IS NULL OR p_max < 1 THEN
        RETURN;
    END IF;

    FOR v_num IN 1..p_max LOOP
        RETURN NEXT v_num;
    END LOOP;

    RETURN;
END;
$fn$;
~~~

~~~sql
SELECT number_value
FROM lab_r337_sequence(4) AS s(number_value);
~~~

The result has four rows: **1, 2, 3, 4**. `RETURN NEXT` **does not terminate the entire function immediately**; it appends an element to the result set so the loop can continue. The final `RETURN;` finishes the function.

With `p_max = 0`, the example returns an **empty set**, not a row containing 0.

### 12.3. RETURN QUERY Example

The function `lab_r337_paid_orders` already used:

~~~sql
RETURN QUERY
SELECT o.order_id, o.amount
FROM lab_r337_orders AS o
WHERE ...;
~~~

`RETURN QUERY` appends all rows returned by the query to the result set. When needed, a PL/pgSQL function can execute multiple `RETURN QUERY` statements or combine them with `RETURN NEXT` to accumulate rows cleanly.

**Never write `RETURN QUERY` inside a function declared only as `RETURNS INTEGER` expecting it to return multiple rows.** The declared return type and the `RETURN` mechanism must agree.

## 13. RETURNS RECORD: Flexible Record Type Requiring Output Description

`RECORD` is a record type whose structure is not fixed to a named composite type when the function is declared.

Example:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_one_order_record(
    IN p_order_id INTEGER
)
RETURNS RECORD
LANGUAGE sql
STABLE
AS $sql$
    SELECT
        o.order_id,
        o.amount
    FROM lab_r337_orders AS o
    WHERE o.order_id = p_order_id;
$sql$;
~~~

So PostgreSQL knows the **column names and types** when calling a `RECORD`-returning function without fixed OUT parameters, the caller can provide a column-definition list:

~~~sql
SELECT r.order_id, r.amount
FROM lab_r337_one_order_record(1001)
    AS r(order_id INTEGER, amount NUMERIC);
~~~

Result: **1001, 120.00**.

### 13.1. Why Is RECORD Harder to Use Than RETURNS TABLE?

Compare:

~~~sql
-- RETURNS TABLE already specifies column metadata:
SELECT * FROM lab_r337_paid_orders(1);

-- RECORD does not declare its structure when used in FROM:
SELECT * FROM lab_r337_one_order_record(1001)
    AS r(order_id INTEGER, amount NUMERIC);
~~~

With `RETURNS TABLE`, the interface already declares the columns. With generic `RETURNS RECORD`, callers often must declare the exact structure and keep it synchronized with the actual output.

**Prefer concrete output types whenever the data contract is stable.** `RECORD` is handy in certain dynamic routines, but it does not automatically make schema changes safe.

### 13.2. Multi-Column OUT Parameters Also Produce a Record

The function `lab_r337_paid_summary` has **two OUT parameters**, so it implicitly defines a named-column composite/record output interface. Do not confuse PostgreSQL inferring a result shape from `OUT` parameters with a generic `RETURNS RECORD` function that declares no output shape.

## 14. RETURNS VOID: No Business Value, Yet Still a FUNCTION

A function can declare `RETURNS VOID`:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_debug_notice(
    IN p_message TEXT
)
RETURNS VOID
LANGUAGE plpgsql
VOLATILE
AS $fn$
BEGIN
    RAISE NOTICE 'Debug: %', p_message;
END;
$fn$;
~~~

Call:

~~~sql
SELECT lab_r337_debug_notice('Hello SQL');
~~~

PostgreSQL emits a `NOTICE` message, which client tools typically show in Messages/Logs. The function returns type **`VOID`** and carries no business value like a monetary amount or order list.

### 14.1. VOID Does Not Turn a FUNCTION into a PROCEDURE

| Declaration | PostgreSQL Invocation |
| --- | --- |
| `CREATE FUNCTION ... RETURNS VOID` | `SELECT function_name(...)` |
| `CREATE PROCEDURE ...` | `CALL procedure_name(...)` |

A `RETURNS VOID` function **is still a function**. Conversely, a PostgreSQL procedure **does not declare `RETURNS VOID`**: `CREATE PROCEDURE` syntax has no `RETURNS` clause like `CREATE FUNCTION`.

### 14.2. Should VOID Functions Replace All Procedures?

No. Choose routines based on:

- Required invocation syntax.
- Ability to return values or result sets.
- Allowed side effects.
- Transaction management rules.
- Application API and SQL dialect design.

PostgreSQL functions can perform certain data modifications when properly defined and marked, yet **cannot call `COMMIT`/`ROLLBACK` to terminate the caller's transaction**, unlike transaction control in suitably invoked procedures.

## 15. PROCEDURE: Using CALL Instead of SELECT

PostgreSQL has supported **stored procedures** since version **11**. Declaration structure:

~~~sql
CREATE PROCEDURE procedure_name(...)
LANGUAGE plpgsql
AS $body$
BEGIN
    -- SQL and business logic
END;
$body$;
~~~

Unlike functions, PostgreSQL procedures **have no `RETURNS type` clause**. Procedures are invoked with `CALL`:

~~~sql
CALL procedure_name(...);
~~~

Procedures can have `IN`, `INOUT`, and, in supported PostgreSQL versions, `OUT` parameters. Output from `CALL` can appear as a single result row containing the OUT/INOUT columns.

### 15.1. PROCEDURE Is Not Just a “Void Function by Another Name”

| Characteristic | PostgreSQL FUNCTION | PostgreSQL PROCEDURE |
| --- | --- | --- |
| Definition | `CREATE FUNCTION` | `CREATE PROCEDURE` |
| Typical invocation | Inside `SELECT` or compatible SQL expressions | `CALL` |
| Return type declaration | `RETURNS type`, `RETURNS TABLE`, `SETOF`, or inferred from OUT | No function `RETURNS` clause |
| Can return row sets as a `FROM` source? | Yes, if it is a set-returning function | Not via `SELECT * FROM procedure(...)` |
| OUT/INOUT | Yes | Yes depending on version and syntax |
| Transaction control | Cannot independently `COMMIT`/`ROLLBACK` | Permitted under **restricted invocation conditions** |
| Best suited for | Calculations, queries with result interfaces | Multi-statement business actions, returning outputs via parameters if needed |

A procedure **is not** a guarantee that everything inside automatically commits. Transactions are still governed by PostgreSQL's calling context and rules.

## 16. IN and INOUT Procedures: Increasing Stock and Returning New Quantity

Let's create a procedure with three parameters:

1. `IN p_sku TEXT`: product SKU to update.
2. `IN p_increase INTEGER`: quantity increment, must be positive.
3. `INOUT p_new_stock INTEGER`: accepts an argument at call time and returns the **new stock quantity** after the update; in this example, the incoming value of this parameter is unused.

### 16.1. Definition

~~~sql
CREATE OR REPLACE PROCEDURE lab_r337_add_stock(
    IN p_sku TEXT,
    IN p_increase INTEGER,
    INOUT p_new_stock INTEGER
)
LANGUAGE plpgsql
AS $proc$
BEGIN
    IF p_sku IS NULL OR p_sku = '' THEN
        RAISE EXCEPTION 'SKU is required';
    END IF;

    IF p_increase IS NULL OR p_increase <= 0 THEN
        RAISE EXCEPTION 'Increase must be positive';
    END IF;

    UPDATE lab_r337_inventory AS inv
    SET stock_qty = inv.stock_qty + p_increase
    WHERE inv.sku = p_sku
    RETURNING inv.stock_qty INTO p_new_stock;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'SKU % does not exist', p_sku;
    END IF;
END;
$proc$;
~~~

Explanation:

- `UPDATE ... SET stock_qty = stock_qty + p_increase` modifies the table.
- `RETURNING ... INTO p_new_stock` captures the new stock quantity and assigns it to the `INOUT` parameter.
- `IF NOT FOUND` raises an error if no product matches the supplied SKU.
- The body **has no `RETURNS INTEGER`** and does not execute `RETURN p_new_stock`; the result is emitted via the procedure's `INOUT` parameter.

### 16.2. Invoking CALL and Observing the Result

~~~sql
BEGIN;

CALL lab_r337_add_stock('PEN', 3, NULL);

SELECT sku, stock_qty
FROM lab_r337_inventory
WHERE sku = 'PEN';

ROLLBACK;
~~~

Initially, `PEN` has stock 12. `CALL` adds 3 and returns a result row with `p_new_stock = 15`. The subsequent `SELECT` inside the same transaction also observes `stock_qty = 15`.

After `ROLLBACK`, `PEN` returns to **12**.

**Why does `CALL` pass `NULL` as the third argument?** Because `p_new_stock` is `INOUT`, SQL `CALL` syntax requires a corresponding argument; since the example needs no initial input value, it passes `NULL`, and the procedure overwrites it with the new stock. That does not stop PostgreSQL from returning a result: the `CALL` output row still contains the updated `p_new_stock`.

### 16.3. Calling the Same Procedure with a PL/pgSQL Variable

Inside a PL/pgSQL block, the `INOUT` argument must be a variable capable of receiving the returned value:

~~~sql
BEGIN;

DO $do$
DECLARE
    v_new_stock INTEGER := NULL;
BEGIN
    CALL lab_r337_add_stock('NOTE', 2, v_new_stock);
    RAISE NOTICE 'New stock is %', v_new_stock;
END;
$do$;

ROLLBACK;
~~~

Here `NOTE` increases temporarily from 5 to **7**; `v_new_stock` receives 7, and then the outer transaction rolls back so stock returns to 5.

Comparing the two call sites:

| Call Site | Argument for INOUT | How Value Is Received |
| --- | --- | --- |
| Direct SQL | `CALL ... (..., NULL)` | Result row from `CALL` |
| PL/pgSQL block | `CALL ... (..., v_new_stock)` | Variable `v_new_stock` receives the returned value |

Do not confuse a literal `NULL` in an SQL call with an assignable variable inside PL/pgSQL.

### 16.4. Affected Row Counts Do Not Replace OUT Parameters

A procedure can update rows without declaring any OUT/INOUT parameters. In that case, `CALL` may return no data rows at all. If the application needs the updated stock quantity, design explicit **OUT/INOUT** parameters or re-read within the transaction. Never guess the new stock by adding quantities in application code while ignoring whether the update succeeded.

## 17. Procedures with OUT: Returning Statistics Without Bidirectional Input Variables

PostgreSQL **14 and later** supports `OUT` parameters on procedures. On earlier versions, use `INOUT` or an alternative approach.

### 17.1. OUT Procedure Definition

~~~sql
CREATE OR REPLACE PROCEDURE lab_r337_get_paid_stats(
    IN p_customer_id INTEGER,
    OUT p_paid_count BIGINT,
    OUT p_paid_total NUMERIC
)
LANGUAGE plpgsql
AS $proc$
BEGIN
    SELECT
        COUNT(*),
        COALESCE(SUM(o.amount), 0)
    INTO
        p_paid_count,
        p_paid_total
    FROM lab_r337_orders AS o
    WHERE o.customer_id = p_customer_id
      AND o.order_status = 'PAID';
END;
$proc$;
~~~

This is a **procedure**, not a function, even though it runs an aggregate query internally. It does not use `RETURNS TABLE`; its outputs are two `OUT` parameters.

### 17.2. Calling from SQL

~~~sql
CALL lab_r337_get_paid_stats(2, NULL, NULL);
~~~

In PostgreSQL SQL `CALL` syntax, an argument position must be supplied for `OUT` parameters that have no default; common practice uses `NULL` as a **placeholder**. Those `OUT` arguments **are not evaluated as input values**. The `CALL` returns one row:

| p_paid_count | p_paid_total |
| ---: | ---: |
| 2 | 325.00 |

Inside PL/pgSQL, it looks different:

~~~sql
DO $do$
DECLARE
    v_count BIGINT;
    v_total NUMERIC;
BEGIN
    CALL lab_r337_get_paid_stats(1, v_count, v_total);
    RAISE NOTICE 'Paid orders: %, total: %', v_count, v_total;
END;
$do$;
~~~

Variables `v_count` and `v_total` receive **3** and **400.00**.

### 17.3. Function OUT vs. Procedure OUT: Similar Purpose, Different Call Syntax

| Routine | Output Declaration | Call Statement |
| --- | --- | --- |
| `lab_r337_paid_summary` (function) | Two `OUT` parameters | `SELECT * FROM lab_r337_paid_summary(1);` |
| `lab_r337_get_paid_stats` (procedure) | Two `OUT` parameters | `CALL lab_r337_get_paid_stats(1, NULL, NULL);` |

Never write `CALL lab_r337_paid_summary(...)` or `SELECT * FROM lab_r337_get_paid_stats(...)`: PostgreSQL distinguishes routine types during parsing and invocation.

## 18. How Functions and Procedures Differ on Transactions

A major reason to choose a procedure is **context-dependent transaction control**. In PostgreSQL:

- A **function** cannot call `COMMIT`/`ROLLBACK` to end the transaction of the SQL statement that invoked it.
- A **procedure** can perform transaction control under **conditions permitted by PostgreSQL**, such as a top-level `CALL` not wrapped in an explicit transaction block that forbids internal transaction control.
- When `CALL` runs inside an application-opened `BEGIN ... COMMIT` block, **the procedure cannot arbitrarily COMMIT/ROLLBACK that transaction**.
- Certain procedure attributes, such as `SECURITY DEFINER` or routine-level `SET` clauses, restrict transaction control.

### 18.1. The Lesson's Sample Procedure Does Not Self-Commit

~~~sql
BEGIN;

CALL lab_r337_add_stock('PEN', 3, NULL);

-- Without COMMIT, the change still belongs to this transaction.
ROLLBACK;
~~~

`lab_r337_add_stock` contains no `COMMIT`, so executing its `UPDATE` **does not permanently persist the change** while the outer transaction remains uncommitted.

### 18.2. Do Not Create Procedures Just to Call COMMIT

If a task only needs to compute a value, a function is usually the natural interface. If it needs multi-step writes with transaction management, a procedure can fit—though not every procedure should contain commit commands. Transaction rules must be designed together with the application and error handling.

Avoid abusing `COMMIT` inside routines when an application expects to treat **multiple operations as a single atomic transaction** and cannot allow a routine to split the transaction internally.

## 19. NULL, DEFAULT, and Unassigned Outputs

### 19.1. NULL Is a Real Argument

~~~sql
SELECT lab_r337_price_with_default(100.00, NULL);
~~~

Here the second parameter receives `NULL`; it is not replaced with the default 0. In your definition, explicitly decide the outcome:

- Return `NULL`.
- Use `COALESCE` to map to a fallback value.
- Call `RAISE EXCEPTION` if a missing input is an error.

There is no automatic rule substituting a default value merely because a caller passed `NULL`.

### 19.2. Unassigned OUT Parameters Can Be NULL

In PL/pgSQL, `OUT` parameters have data types and initial state like PL/pgSQL variables; if the body never assigns a value before returning, they can return **`NULL`**.

Therefore:

~~~sql
-- Pseudocode:
IF condition THEN
    p_result := 10;
END IF;
-- If condition is false, what happens to p_result?
~~~

If `p_result` was never initialized or assigned, the result can be NULL. For mandatory outputs, ensure **every code path assigns a valid value** or enforces an error rule.

### 19.3. STRICT for Functions

PostgreSQL lets you mark a function `STRICT` (equivalent to `RETURNS NULL ON NULL INPUT`) so that whenever **any input argument is NULL**, the function immediately returns NULL without executing its body:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_plus_one_strict(
    IN p_number INTEGER
)
RETURNS INTEGER
LANGUAGE sql
IMMUTABLE
STRICT
AS $sql$
    SELECT p_number + 1;
$sql$;
~~~

~~~sql
SELECT
    lab_r337_plus_one_strict(9) AS value_9,
    lab_r337_plus_one_strict(NULL::INTEGER) AS value_null;
~~~

Results: **10** and **NULL**.

**Do not use STRICT when you need NULL inputs to produce a non-NULL output**, such as returning 0 or a structured error message. `STRICT` is a **contract for how the function handles NULL**, not a safety flag to enable blindly.

### 19.4. Empty Row Set Output vs. NULL

Three calls:

~~~sql
SELECT lab_r337_price_with_default(100.00, NULL);
SELECT * FROM lab_r337_paid_summary(4);
SELECT * FROM lab_r337_paid_orders(4);
~~~

mean respectively:

1. **One scalar NULL**.
2. **One row** containing order count 0 and total 0.
3. **Zero rows**.

These are distinct contracts that calling applications must handle accurately.

## 20. Parameter Types and Casting: Do Not Rely on Implicit Coercion

PostgreSQL routines have **parameter signatures**; types are used to resolve matching functions or procedures. Some values coerce implicitly; others fail or create ambiguous calls.

### 20.1. Integer and Decimal Types

~~~sql
SELECT lab_r337_plus_one(9);
~~~

`9` matches the `INTEGER` parameter in the example. For the pricing function:

~~~sql
SELECT lab_r337_final_price(200.00::NUMERIC, 15::NUMERIC);
~~~

Types are stated explicitly. In application code, preparing parameterized queries with exact types—such as `BigDecimal` for monetary values in JDBC—is far safer than concatenating numeric strings.

### 20.2. NULL Can Make Overloads Ambiguous

Suppose two overloads share a name with different parameter types:

~~~sql
-- Illustration; no need to create for this exercise:
-- f(IN value INTEGER)
-- f(IN value TEXT)
~~~

Calling `f(NULL)` does not always indicate which overload to pick. Adding an explicit cast:

~~~sql
-- Illustration of explicit typing:
-- f(NULL::INTEGER)
-- f(NULL::TEXT)
~~~

tells the routine resolver your intent. When applications run parameterized queries, likewise specify **explicit parameter types** rather than forcing the database to guess from an untyped `NULL`.

### 20.3. Never Concatenate Input Strings into Arbitrary Dynamic SQL

Passing a name, price, or customer code into a routine **does not mean** the routine should build SQL via string concatenation:

~~~sql
-- UNSAFE IDEA:
-- EXECUTE 'SELECT ... WHERE name = ''' || p_name || '''';
~~~

In PL/pgSQL, static SQL referencing parameters/variables treats values safely as data. If dynamic SQL is genuinely needed for **table/column names**, distinguish **identifiers** from **data values**, using identifier quoting/`format('%I', ...)` and `EXECUTE ... USING` properly rather than concatenating untrusted text.

## 21. Overloading: Same Name, Different Input Types

PostgreSQL allows multiple functions with the same name as long as they differ in their **input parameter type lists**.

Example:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_add(
    IN p_a INTEGER,
    IN p_b INTEGER
)
RETURNS INTEGER
LANGUAGE sql
IMMUTABLE
AS $sql$
    SELECT p_a + p_b;
$sql$;

CREATE OR REPLACE FUNCTION lab_r337_add(
    IN p_a NUMERIC,
    IN p_b NUMERIC
)
RETURNS NUMERIC
LANGUAGE sql
IMMUTABLE
AS $sql$
    SELECT p_a + p_b;
$sql$;
~~~

Two calls:

~~~sql
SELECT lab_r337_add(3, 4) AS int_sum;

SELECT lab_r337_add(
    3.5::NUMERIC,
    4.2::NUMERIC
) AS numeric_sum;
~~~

Results: **7** and **7.7**.

### 21.1. Cannot Overload Solely by Return Type

You cannot create two PostgreSQL functions with the **same name and same input types** differing only in:

~~~text
RETURNS INTEGER
RETURNS TEXT
~~~

expecting SQL to choose an overload from how the result is consumed. **Return type alone does not define an independent overload signature** the way input parameter types do.

### 21.2. OUT Parameters Do Not Differentiate a Function Call Signature

Example:

~~~sql
-- Illustration:
-- foo(IN p_id INTEGER, OUT p_name TEXT)
-- foo(IN p_id INTEGER, OUT p_amount NUMERIC)
~~~

Two functions differing only in `OUT` parameter types while sharing the same `INTEGER` input type are not valid independent overloads resolvable by `foo(1)`. PostgreSQL identifies a function primarily by its **input** parameter types (including the input side of `INOUT`), not by pure `OUT` parameters.

### 21.3. DEFAULT Can Make Calls Ambiguous

If you create overloads sharing a name where one has default parameters, a call omitting optional arguments can match multiple signatures. When designing APIs, avoid overlapping overloads/defaults that are hard to resolve; when needed, give functions distinct descriptive names.

## 22. Table-Querying Functions and IMMUTABLE, STABLE, VOLATILE

In PostgreSQL, a function declares a **volatility** category to inform the optimizer how strongly it depends on external state. This is **not a parameter mode**, yet it directly governs the consistency contract of what the function returns.

| Marker | General Meaning | Example |
| --- | --- | --- |
| `IMMUTABLE` | With the same arguments, result is independent of database state across qualifying calls | Pure calculations such as addition |
| `STABLE` | Result does not change within a single statement for the same inputs per snapshot rules and does not modify the database | Reading data for summary calculations |
| `VOLATILE` | Can change on every call, reads mutable state, or has side effects | Random values, permitted data-modifying operations |

Comparison:

~~~sql
-- Computes price from two inputs without reading tables:
-- IMMUTABLE matches the declared logic.

-- Counts PAID orders from lab_r337_orders:
-- STABLE fits because the function only reads data.

-- Function with side effects or values changing per call:
-- VOLATILE fits.
~~~

### 22.1. Declaring Wrong Volatility Can Produce Wrong Results

Never mark a function that reads a changing business table as `IMMUTABLE` just hoping PostgreSQL will optimize faster. The optimizer makes strong assumptions about immutable functions; if the function actually depends on changing data, results or behavior may stop reflecting intent.

Choose the attribute based on the routine's **true semantics**, not to force optimizations.

### 22.2. Table-Reading Functions vs. Table-Modifying Procedures

`lab_r337_paid_summary` and `lab_r337_paid_orders` only read source data to return results, so they are declared `STABLE`. Procedure `lab_r337_add_stock` performs an `UPDATE`; procedures do not declare volatility via `RETURNS`/`STABLE` on the function interface. Recognize this as a **function attribute**, not an output-passing mode.

## 23. Return Values vs. Row Counts: Two Different Contracts

Consider four interface forms:

~~~sql
-- One scalar:
SELECT lab_r337_final_price(200.00, 15);

-- One row with multiple OUT columns:
SELECT * FROM lab_r337_paid_summary(1);

-- Multiple rows:
SELECT * FROM lab_r337_paid_orders(1);

-- Procedure with OUT/INOUT results:
CALL lab_r337_get_paid_stats(1, NULL, NULL);
~~~

| Case | Expected Row Count | Shape |
| --- | ---: | --- |
| Price function | 1 | 1 NUMERIC column |
| OUT summary function | 1 | 2 columns: count, total |
| Table function listing orders | 3 for customer 1 | 2 columns: order_id, paid_amount |
| OUT summary procedure | 1 CALL result row | 2 OUT columns |

**“Having multiple OUT parameters” does not mean “returning multiple rows”.** Two OUT parameters normally describe **multiple columns of one record**. To return a row set, use a set-returning interface such as `RETURNS TABLE` or `SETOF`.

### 23.1. Scalar Function Returning NULL vs. Empty Set-Returning Function

If a function returns `INTEGER` and a branch returns `NULL`, the caller receives one row holding a NULL value. If a `RETURNS SETOF INTEGER` function yields no elements, the caller receives **0 rows** in `FROM`. Applications must distinguish “no rows returned” from “one NULL value”.

### 23.2. Table-Returning Functions Are Not Physical Tables

`RETURNS TABLE(...)` declares the **result-set shape of a function**; it does not execute `CREATE TABLE` or persist those rows across calls. If you need session caching or durable storage, that calls for **temporary tables, staging tables, or materialized results**, not `RETURNS TABLE`.

## 24. Error Checking: Return Types, Column Counts, and Row Counts

### 24.1. Returning the Wrong Type

Illustrative error example:

~~~sql
-- Do not run: invalid design, RETURNS INTEGER returning an unconvertible string.
-- CREATE FUNCTION bad() RETURNS INTEGER AS $$
-- BEGIN
--     RETURN 'not a number';
-- END;
-- $$ LANGUAGE plpgsql;
~~~

If the returned value cannot be converted to the declared type, the database rejects it at the appropriate stage. Do not rely on undocumented implicit conversions outside the contract.

### 24.2. RETURN QUERY Mismatching RETURNS TABLE Structure

Suppose:

~~~sql
RETURNS TABLE(order_id INTEGER, paid_amount NUMERIC)
~~~

then `RETURN QUERY` must output **two compatible columns in order**. Returning only `order_id` or swapping column positions so types mismatch will trigger an error.

Especially in PL/pgSQL, PostgreSQL can require returned column types to **match more strictly** than casual implicit-cast expectations. When necessary, use `CAST`/`::type` in the `SELECT` list to match the declared types exactly.

### 24.3. Multi-Row Scalar Subquery Is Invalid

A scalar function can execute multiple statements internally, yet its **return value** must still be a single value matching `RETURNS`. Never write:

~~~sql
-- Pseudocode:
-- RETURN (SELECT amount FROM orders WHERE customer_id = 1);
~~~

if that query can return **more than one row**. Redefine the business rule:

- Want a **total** → `SUM` or an aggregate.
- Want **one latest order** → specify `ORDER BY ... LIMIT 1` with a tie-breaker.
- Want a **list of orders** → `RETURNS TABLE` or `SETOF`.

### 24.4. Unassigned OUT Parameters and Status Checking

In a data-modifying procedure, if `UPDATE ... RETURNING INTO` finds no matching row, OUT/INOUT parameters will not carry valid values. Procedure `lab_r337_add_stock` explicitly uses `IF NOT FOUND THEN RAISE EXCEPTION` so it never returns a meaningless stock figure. That is an essential part of the output contract: **never pretend to succeed when the write failed**.

## 25. Output Parameters and Transactions in Applications

In an application, there are two ways to receive results from the database:

1. **Function returning a value or row set:** the application reads the result of a `SELECT` statement.
2. **Procedure with OUT/INOUT:** the application invokes the routine via its driver's API or `CALL` and reads the corresponding output columns/values.

### 25.1. PostgreSQL and JDBC

With PostgreSQL/JDBC, applications can use `PreparedStatement` for `SELECT function(...)`, or procedure invocation / `CallableStatement` depending on JDBC driver support. Never assume `{? = call ...}` escape syntax is handled identically across all drivers for both functions and procedures.

Conceptual example with a scalar function, **never concatenating user input directly into SQL**:

~~~java
String sql = "SELECT lab_r337_final_price(?, ?) AS final_price";

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setBigDecimal(1, new BigDecimal("200.00"));
    ps.setBigDecimal(2, new BigDecimal("15"));

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            BigDecimal result = rs.getBigDecimal("final_price");
            System.out.println(result);
        }
    }
}
~~~

This Java snippet is **illustrative**, assuming `conn` is already a valid JDBC connection and required imports are present; it is not a standalone program. Its key strength is passing typed parameters rather than string-concatenating inputs into SQL.

### 25.2. Choose Stable Output Types for APIs

Functions returning flexible `RECORD` types complicate drivers and ORMs because callers must know the structure dynamically. For stable APIs, `RETURNS TABLE(order_id INTEGER, paid_amount NUMERIC)` or a named composite type is far easier to integrate.

Changes such as switching `NUMERIC` to `TEXT`, renaming OUT columns, or changing column counts in `RETURNS TABLE` must be treated as **breaking contract changes**, not harmless internal edits.

## 26. Routine Versioning, CREATE OR REPLACE, and Dependencies

In PostgreSQL, `CREATE OR REPLACE FUNCTION` is useful for updating a **function body** or supported attributes for the **same function identity**. However, do not assume you can freely change an existing function's **return type** with `CREATE OR REPLACE`.

For example, changing:

~~~text
function f(INTEGER) RETURNS INTEGER
           |
           v
function f(INTEGER) RETURNS TABLE(...)
~~~

is a breaking interface change; PostgreSQL generally requires **dropping/renaming the routine appropriately and recreating it**, while accounting for dependent views, functions, triggers, and permissions.

### 26.1. DROP FUNCTION Uses Input Argument Types

Example **strictly illustrating cleanup syntax**:

~~~sql
-- Run only when you genuinely intend to drop the practice function.
DROP FUNCTION lab_r337_final_price(NUMERIC, NUMERIC);
~~~

For functions with OUT parameters, `DROP FUNCTION` identifies them by **input parameter types**, not by pure OUT parameter types:

~~~sql
-- Run only if you want to drop the summary function.
DROP FUNCTION lab_r337_paid_summary(INTEGER);
~~~

Be careful with dependencies and grants; **never use `CASCADE` casually** for “quick cleanup” without knowing what dependent objects will be dropped.

### 26.2. Parameter Names Can Be Part of a Named-Notation Contract

If callers invoke `p_customer_id => 1`, renaming the parameter can break them. When an API is shared across teams, use versioning or planned migrations rather than uncoordinated interface edits.

### 26.3. Functions and Procedures Sharing Names Cause Confusion

PostgreSQL resolves routines by kind, signature, and context. Descriptive names such as `get_paid_orders` for a function and `add_stock` for a procedure keep code readable. Do not try to use `RETURNS` or `OUT` modes to overload routines that differ only in outputs while sharing identical input signatures.

## 27. Access Privileges and Safety

Routines may access sensitive data or perform writes. Callers granted **EXECUTE** on a routine should not necessarily have direct unrestricted read/write access to underlying tables.

In PostgreSQL, understand:

- **`SECURITY INVOKER`** (normally the default): internal operations execute under the caller's privileges per database rules.
- **`SECURITY DEFINER`**: the routine runs with the routine owner's privileges, suitable for controlled APIs yet carrying privilege-escalation risks if implemented carelessly.
- `search_path`, schema names, and dynamic SQL must be handled carefully in elevated-privilege routines; schema-qualify referenced objects.
- Input parameters still require validation and must never be concatenated directly into dynamic SQL.

For example, `lab_r337_add_stock` validates that the increment is positive and the SKU exists. Production applications may also need user authorization checks, audit logging, idempotency protection against duplicate calls, and transaction coordination across related tables.

**Valid inputs, clear outputs, and proper execution privileges are three parts of a single routine contract.**

## 28. Differences Across SQL Dialects

The concepts `IN`, `OUT`, and `INOUT` are common across stored routines, but **not every DBMS supports the same routine kinds or output mechanisms**.

### 28.1. PostgreSQL

PostgreSQL provides:

~~~sql
-- Scalar function:
CREATE FUNCTION f(IN x INTEGER)
RETURNS INTEGER LANGUAGE sql
AS $sql$ SELECT x + 1; $sql$;

-- Multi-column output function:
CREATE FUNCTION g(IN x INTEGER, OUT y INTEGER, OUT z TEXT)
LANGUAGE plpgsql
AS $fn$
BEGIN
    y := x + 1;
    z := 'OK';
END;
$fn$;

-- Multi-row output function:
CREATE FUNCTION h(IN x INTEGER)
RETURNS TABLE(value INTEGER)
LANGUAGE sql
AS $sql$ SELECT x; $sql$;
~~~

Names `f`, `g`, and `h` are supplementary syntax examples; create them only in a practice database without name collisions. In PostgreSQL:

- Functions are called via `SELECT`.
- Procedures are called via `CALL`.
- `IN`, `OUT`, `INOUT` follow clear rules; `VARIADIC` is an additional option for some functions.
- Functions can return scalar, composite, `RECORD`, `TABLE`, `SETOF`, or `VOID`.
- Procedures have no `RETURNS`; pure `OUT` on procedures requires a supporting version (PostgreSQL 14+).

### 28.2. MySQL: FUNCTION and PROCEDURE Have Different Interfaces

MySQL has stored functions with `RETURNS type` and stored procedures with `IN`, `OUT`, `INOUT`. Unlike PostgreSQL, parameters of a **stored FUNCTION in MySQL are input-only**; `OUT`/`INOUT` modes apply to **procedures**, and MySQL does not define table-returning functions with PostgreSQL's `RETURNS TABLE` syntax.

MySQL procedure example:

~~~sql
-- MySQL command-line client: DELIMITER is a client command,
-- not part of server SQL syntax.
DELIMITER //

CREATE PROCEDURE demo_mysql_add(
    IN p_increment INT,
    INOUT p_total INT
)
BEGIN
    SET p_total = p_total + p_increment;
END//

DELIMITER ;

SET @total = 10;
CALL demo_mysql_add(5, @total);
SELECT @total AS result;
~~~

Result: **15**. `@total` is a **MySQL session variable** used to receive the INOUT result. Using `DELIMITER` depends on the client: when executing via JDBC or certain GUIs, you may not need or cannot send `DELIMITER` directives.

A MySQL stored function:

~~~sql
-- MySQL illustration:
DELIMITER //
CREATE FUNCTION demo_mysql_double(p_number INT)
RETURNS INT
DETERMINISTIC
BEGIN
    RETURN p_number * 2;
END//
DELIMITER ;

SELECT demo_mysql_double(7);
~~~

Do not apply PostgreSQL's `RETURNS SETOF` or `RETURNS TABLE` syntax to a MySQL stored function.

### 28.3. SQL Server: OUTPUT Parameters and RETURN Codes

SQL Server uses T-SQL with procedure parameters such as:

~~~sql
@ParameterName INT OUTPUT
~~~

Example:

~~~sql
-- T-SQL illustration, assuming dbo.Orders has customer_id,
-- amount, and order_status columns.
CREATE OR ALTER PROCEDURE dbo.demo_get_paid_total
    @CustomerId INT,
    @Total DECIMAL(12, 2) OUTPUT
AS
BEGIN
    SELECT @Total = COALESCE(SUM(amount), 0)
    FROM dbo.Orders
    WHERE customer_id = @CustomerId
      AND order_status = 'PAID';
END;
~~~

Call:

~~~sql
DECLARE @Result DECIMAL(12, 2);

EXEC dbo.demo_get_paid_total
    @CustomerId = 1,
    @Total = @Result OUTPUT;

SELECT @Result AS paid_total;
~~~

Note that **`RETURN` in a T-SQL procedure** is normally used for an **integer status code**, not as a general mechanism for returning a table or arbitrary monetary amount like `RETURNS NUMERIC` in a PostgreSQL function. SQL Server also has scalar-valued and table-valued functions with their own syntax.

Do not copy PostgreSQL's `INOUT` or `OUT p INTEGER` into T-SQL expecting SQL Server to recognize them.

### 28.4. Oracle: IN, OUT, IN OUT in PL/SQL

Oracle PL/SQL supports `IN`, `OUT`, `IN OUT` for routine parameters, and functions use `RETURN type`.

Procedure example:

~~~sql
-- Oracle PL/SQL illustration:
CREATE OR REPLACE PROCEDURE demo_oracle_tax(
    p_amount IN NUMBER,
    p_tax_rate IN NUMBER,
    p_total OUT NUMBER
)
AS
BEGIN
    p_total := p_amount * (1 + p_tax_rate);
END;
/
~~~

Calling inside a PL/SQL block:

~~~sql
DECLARE
    v_total NUMBER;
BEGIN
    demo_oracle_tax(100, 0.10, v_total);
    DBMS_OUTPUT.PUT_LINE(v_total);
END;
/
~~~

The result is **110**. The `/` on its own line is a command in certain Oracle clients to submit/execute the PL/SQL block, not part of the procedure body on the server.

Oracle also provides `REF CURSOR` to stream cursor results back to applications; its row-set return types and SQL-call rules differ from PostgreSQL `RETURNS TABLE`. `IN OUT NOCOPY` is a PL/SQL parameter-passing optimization hint, not an absolute guarantee against copying or external variable rollback behavior.

### 28.5. SQLite: No Native SQL Stored Procedures Like PostgreSQL

SQLite has no server-side `CREATE PROCEDURE` or `CREATE FUNCTION ... LANGUAGE plpgsql` syntax like PostgreSQL. An application can:

- Send SQL queries with **bound parameters**.
- Register **user-defined functions** from a host language such as Python/C/Java via the SQLite library API.
- Use CTEs, views, triggers, and transactions to organize appropriate operations.

Plain SQL example:

~~~sql
-- SQLite: direct formula with application bind parameters.
SELECT ROUND(?1 * (1 - ?2 / 100.0), 2) AS final_price;
~~~

`?1` and `?2` are positional bind placeholders supplied by the application, **not IN parameters of a stored procedure created inside SQLite**.

### 28.6. Comparison Table

| Feature | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Stored function | Yes, many return shapes | Yes, typically scalar | Yes, scalar / table-valued | Yes via PL/SQL | Via host API; no equivalent native CREATE FUNCTION |
| Stored procedure | `CREATE PROCEDURE` / `CALL` | `CREATE PROCEDURE` / `CALL` | `CREATE PROCEDURE` / `EXEC` | `CREATE PROCEDURE` / PL/SQL call | No native SQL CREATE PROCEDURE |
| IN | Yes | Yes | Input parameters via `@name` | `IN` | SQL query bind parameters |
| OUT | Yes | Procedure `OUT` | `OUTPUT` | `OUT` | No native stored-routine interface |
| INOUT | Yes | Procedure `INOUT` | `OUTPUT` params can accept an initial value and return a final value | `IN OUT` | No |
| Set-returning function | `RETURNS TABLE`, `SETOF` | Not the same stored-function mechanism | Table-valued function | Table/pipelined function/cursor depending on context | Query/view/host UDF per design |
| Transaction control in procedure | Restricted by CALL context | Per MySQL rules | Per T-SQL rules | Per PL/SQL rules | Controlled by application/SQL |

When migrating between systems, compare **routine capabilities, how outputs reach drivers, data types, and transaction rules** rather than merely swapping keywords.

## 29. Common Mistakes

| Pattern or Assumption | Problem | Correct Approach |
| --- | --- | --- |
| Calling a PostgreSQL function with `CALL` | FUNCTION and PROCEDURE are different routine kinds | Functions use `SELECT`; procedures use `CALL` |
| Calling a procedure with `SELECT procedure(...)` | A procedure is not an SQL expression function | Use `CALL` |
| Thinking `OUT` must be passed as a function input | OUT defines function output | Pass only IN/INOUT arguments; read OUT columns from the result |
| Thinking procedure OUT always takes the same argument count as function OUT | PostgreSQL SQL `CALL` requires placeholders for OUT per version rules | For the sample procedure: `CALL ... (1, NULL, NULL)` |
| Writing `RETURNS NUMERIC` in `CREATE PROCEDURE` | PostgreSQL procedures lack function-style RETURNS | Declare OUT/INOUT if results are needed |
| Assuming two OUT parameters mean multiple rows | Two OUT parameters usually form multiple columns of one row | Use `RETURNS TABLE`/`SETOF` for row sets |
| Using `RETURN expression` in a function with OUT | Return payload comes from the OUT variables | Assign OUTs then `RETURN;` or reach end of body |
| Using `RETURN NEXT` in a scalar function | `RETURN NEXT` builds a result set | Declare `RETURNS SETOF`/`TABLE` |
| Using `RETURN QUERY` with a column count differing from RETURNS TABLE | Output mismatches the declared interface | Match column count, order, and types (cast if needed) |
| Calling a `RECORD` function in `FROM` without column definitions | PostgreSQL cannot infer generic RECORD columns | Provide `AS alias(col type, ...)` or use RETURNS TABLE |
| Passing NULL and expecting DEFAULT to activate | NULL is an explicit argument | Omit the argument to trigger DEFAULT, or handle NULL explicitly |
| Swapping two same-typed parameters | SQL accepts the types while business logic breaks | Use named notation / verify argument order |
| Overloading solely by RETURNS type | Does not distinguish PostgreSQL signatures | Vary input types or use distinct names |
| Assuming different OUT types allow overloading | Pure OUT parameters do not participate in overload resolution | Use distinct input signatures or routine names |
| Changing return type via CREATE OR REPLACE ignoring dependencies | PostgreSQL may reject the change | Plan drop-and-recreate migrations, checking dependencies |
| Marking a table-reading pricing function IMMUTABLE | Declaration misrepresents data dependencies | Use STABLE or VOLATILE appropriately |
| Updating stock in a procedure without erroring on missing SKU | OUT may hold no valid value | Check FOUND/row count and RAISE EXCEPTION |
| Assuming CALL self-commits inside BEGIN | Outer transaction has not ended yet | Manage COMMIT/ROLLBACK explicitly |
| Using FLOAT for all monetary values ignoring precision | Binary floating-point rounding errors | Prefer NUMERIC and explicit rounding rules |
| Concatenating user input into dynamic SQL | SQL injection and quoting bugs | Use parameterized queries and `EXECUTE ... USING` |
| Porting PostgreSQL `RETURNS TABLE` to a MySQL function | Feature mismatch | Review stored-function limits and use a procedure/result set |
| Expecting SQLite to run `CREATE PROCEDURE` | No native stored procedures | Implement in host application / transactions / triggers |

## 30. Practice Exercises with Solutions

Exercises use the two tables and routines created earlier. Exercises invoking data-modifying procedures use **`BEGIN ... ROLLBACK`** to preserve the sample dataset. If a routine does not exist yet because you skipped its definition, create it before running the corresponding call.

### Exercise 1 — Identifying IN, OUT, and Return Shape

Given the definition:

~~~sql
CREATE FUNCTION sample(
    IN p_customer_id INTEGER,
    OUT p_count BIGINT,
    OUT p_total NUMERIC
) ...
~~~

**Question:** How many input parameters and how many output parameters are there? How many arguments do you pass when calling this PostgreSQL function?

**Answer:** There is **one IN** (`p_customer_id`) and **two OUT** (`p_count`, `p_total`). When calling the function via `SELECT`, pass **one argument**. The two OUT parameters describe **the result columns** of the function, not input arguments.

### Exercise 2 — Function with Two IN Parameters

**Task:** Use the created function to compute a 20% discount off 150.

**Answer:**

~~~sql
SELECT lab_r337_final_price(150.00, 20) AS final_price;
~~~

Result: **120.00**.

### Exercise 3 — DEFAULT vs. NULL

**Task:** Predict both outputs:

~~~sql
SELECT lab_r337_price_with_default(120.00) AS a;
SELECT lab_r337_price_with_default(120.00, NULL) AS b;
~~~

**Answer:** `a = 120.00` because omitting the second argument applies the default 0%. `b = NULL` because the second argument **was explicitly passed as NULL**, and the sample function returns NULL if either input is NULL.

### Exercise 4 — Reordered Named Arguments

**Task:** Compute the price of 250 with a 10% discount, writing the discount name before the price name.

**Answer:**

~~~sql
SELECT lab_r337_price_with_default(
    p_discount_pct => 10,
    p_price => 250.00
) AS final_price;
~~~

Result: **225.00**. PostgreSQL matches by **parameter name**, regardless of the order in a named call.

### Exercise 5 — OUT Function for Customer 1

**Task:** Retrieve the PAID order count and total amount for customer 1 using the OUT function.

**Answer:**

~~~sql
SELECT *
FROM lab_r337_paid_summary(1);
~~~

Result: **p_order_count = 3** and **p_total = 400.00**.

### Exercise 6 — Customer with No Orders: One Row or Zero Rows?

**Task:** Compare the outputs:

~~~sql
SELECT * FROM lab_r337_paid_summary(4);
SELECT * FROM lab_r337_paid_orders(4);
~~~

**Answer:** The summary function returns **one row `(0, 0)`** because it uses aggregates. The table-returning function `lab_r337_paid_orders` returns **0 rows** because customer 4 has no PAID orders. These two output contracts are not equivalent.

### Exercise 7 — INOUT Doubling Function

**Task:** Use an INOUT function to double 9.

**Answer:**

~~~sql
SELECT lab_r337_double(9) AS result;
~~~

Result: **18**. `p_number` both receives 9 and returns 18; the external literal is not mutated.

### Exercise 8 — RETURNS TABLE Function with Threshold

**Task:** List customer 1's PAID orders with `amount >= 100`.

**Answer:**

~~~sql
SELECT order_id, paid_amount
FROM lab_r337_paid_orders(1, 100)
ORDER BY order_id;
~~~

Result: two rows **1001 — 120.00** and **1007 — 200.00**. The function returns a two-column row set.

### Exercise 9 — SETOF INTEGER

**Task:** Retrieve the PAID order IDs for customer 2.

**Answer:**

~~~sql
SELECT x.order_id
FROM lab_r337_paid_order_ids(2) AS x(order_id)
ORDER BY x.order_id;
~~~

Results: **1004** and **1008**. `RETURNS SETOF INTEGER` emits result rows rather than a single integer array.

### Exercise 10 — RETURN NEXT

**Task:** Use `lab_r337_sequence` to generate numbers from 1 to 5.

**Answer:**

~~~sql
SELECT n.value
FROM lab_r337_sequence(5) AS n(value);
~~~

Result: five rows **1, 2, 3, 4, 5**. `RETURN NEXT` appends each element to the result set; `RETURN;` finishes after the loop.

### Exercise 11 — INOUT Procedure Updating Stock

**Task:** Add 4 units of PEN, retrieve the new stock, and then roll back.

**Answer:**

~~~sql
BEGIN;

CALL lab_r337_add_stock('PEN', 4, NULL);

SELECT stock_qty
FROM lab_r337_inventory
WHERE sku = 'PEN';

ROLLBACK;
~~~

`CALL` returns `p_new_stock = 16`, and `SELECT` inside the transaction observes stock 16. After rollback, stock returns to **12**.

### Exercise 12 — OUT Summary Procedure

**Task:** Use `CALL` to retrieve PAID totals for customer 3.

**PostgreSQL 14+ Answer:**

~~~sql
CALL lab_r337_get_paid_stats(3, NULL, NULL);
~~~

Result: **p_paid_count = 1**, **p_paid_total = 90.00**. The two `NULL`s are placeholders for the OUT parameters in PostgreSQL SQL `CALL` syntax, not input values used in calculation.

### Exercise 13 — Distinguishing SELECT for FUNCTION vs. CALL for PROCEDURE

**Task:** Pick the valid call statements:

~~~sql
-- A:
CALL lab_r337_paid_summary(1);

-- B:
SELECT * FROM lab_r337_paid_summary(1);

-- C:
SELECT * FROM lab_r337_add_stock('PEN', 2, NULL);

-- D:
CALL lab_r337_add_stock('PEN', 2, NULL);
~~~

**Answer:** **B** correctly calls the function; **D** correctly calls the procedure. A uses CALL on a function; C uses SELECT FROM on a procedure, which is invalid in PostgreSQL. When practicing D, wrap it in `BEGIN ... ROLLBACK` because the procedure modifies inventory.

### Exercise 14 — When Is RECORD Used?

**Task:** Call `lab_r337_one_order_record` for order 1004 and specify the column shape.

**Answer:**

~~~sql
SELECT r.order_id, r.amount
FROM lab_r337_one_order_record(1004)
    AS r(order_id INTEGER, amount NUMERIC);
~~~

Result: **1004, 250.00**. Because the routine declares a generic `RETURNS RECORD`, the caller supplies the column definition list. If the interface is fixed and shared by many consumers, consider `RETURNS TABLE` with an explicit schema.

### Exercise 15 — Fixing an Incompatible Return Contract

Someone wrote (illustrative only, **do not run**):

~~~sql
CREATE FUNCTION bad_paid_ids(p_customer_id INTEGER)
RETURNS INTEGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    RETURN QUERY
    SELECT order_id
    FROM lab_r337_orders
    WHERE customer_id = p_customer_id;
END;
$fn$;
~~~

**Question:** What is the design flaw, and how should the declaration be changed?

**Answer:** `RETURN QUERY` is for **set-returning** functions, whereas the function declares a scalar `INTEGER`. If you want a list of multiple IDs, change the declaration to `RETURNS SETOF INTEGER` and keep `RETURN QUERY`. If you only want one ID, define a clear rule selecting **a single row** and use `RETURN expression`. Do not solve it by picking an arbitrary row.

### Exercise 16 — Comparing DATE/TEXT/NUMERIC Outputs

**Task:** A function returns a total amount for the application to compute tax next. Should it declare `RETURNS TEXT` or `RETURNS NUMERIC`?

**Answer:** Prefer **`RETURNS NUMERIC`** when the result is genuinely a number used for arithmetic. `TEXT` fits when the responsibility is **display formatting**, such as adding currency symbols. Separating raw numeric data from presentation formatting avoids parsing formatted currency strings back into numbers downstream.

### Exercise 17 — Overloading by Input Types

**Task:** Explain why `lab_r337_add(INTEGER, INTEGER)` and `lab_r337_add(NUMERIC, NUMERIC)` can coexist, whereas changing only the `RETURNS` type cannot create a new overload for the same two INTEGER parameters.

**Answer:** PostgreSQL resolves function signatures by **name and input parameter types** per DBMS rules. The parameter type lists `(INTEGER, INTEGER)` and `(NUMERIC, NUMERIC)` differ, so both can coexist. `RETURNS` or pure `OUT` types cannot disambiguate identical calls with identical input types.

### Exercise 18 — Guarding Against a Nonexistent SKU

**Scenario:** The application executes:

~~~sql
BEGIN;
CALL lab_r337_add_stock('UNKNOWN', 3, NULL);
~~~

**Question:** Should the routine return new stock as 0 or raise an error? What must happen after a PostgreSQL error?

**Answer:** Per the sample procedure's contract, when `UPDATE` finds no matching row, `IF NOT FOUND` raises an **EXCEPTION** rather than returning a fabricated stock level. In PostgreSQL, a failing transaction enters an aborted state; you must run **`ROLLBACK`** before executing other operations. Never treat a missing SKU as success just because an output might be NULL or 0.

## 31. Key Takeaways

| Practical Question | Answer |
| --- | --- |
| “What inputs does the function need?” | Declare **`IN`** parameters with specific types |
| “One parameter for both input and output?” | **`INOUT`** |
| “Want to name multiple output fields?” | Function with **`OUT`**, or procedure with OUT/INOUT |
| “Function returning one number?” | `RETURNS NUMERIC`/`INTEGER` and `RETURN expression;` |
| “Function returning TRUE/FALSE?” | `RETURNS BOOLEAN` |
| “Function with no business return value?” | `RETURNS VOID`; it is still a FUNCTION |
| “Need a list of IDs?” | `RETURNS SETOF INTEGER` |
| “Need a multi-row, multi-column table?” | `RETURNS TABLE(column type, ...)` and `RETURN QUERY` |
| “Need a flexible record?” | `RETURNS RECORD`, requiring structural description at call sites |
| “Parameter that can be omitted?” | `DEFAULT`, distinct from passing `NULL` |
| “Worried about swapping same-typed arguments?” | Use named notation `p_name => value` when supported |
| “Calling a PostgreSQL function?” | `SELECT function_name(...)` or inside a compatible expression |
| “Calling a PostgreSQL procedure?” | `CALL procedure_name(...)` |
| “Does a procedure have RETURNS?” | **No** in PostgreSQL syntax; use OUT/INOUT when needed |
| “Do function OUT params count as arguments in SELECT?” | **No**; only input parameters take arguments |
| “Calling a procedure with OUT from SQL?” | Supported PostgreSQL versions: supply placeholders; read output from `CALL` |
| “No matching orders: NULL, 0, or empty?” | Depends on **scalar, aggregate, or set-returning contract** |
| “Is changing return type a simple edit?” | It can be a **breaking API change requiring migration**, not just a body edit |
| “Can exact syntax transfer across MySQL/SQL Server/Oracle/SQLite?” | **No**; match parameter modes and invocation mechanisms per dialect |

A summary example of a value-returning function:

~~~sql
CREATE OR REPLACE FUNCTION lab_r337_add_tax(
    IN p_amount NUMERIC,
    IN p_rate NUMERIC DEFAULT 0.08
)
RETURNS NUMERIC
LANGUAGE sql
IMMUTABLE
AS $sql$
    SELECT ROUND(p_amount * (1 + p_rate), 2);
$sql$;

SELECT lab_r337_add_tax(100.00) AS amount_with_default_tax;
~~~

Result: **108.00**. In a real system, tax rates and rounding rules are business data managed over time; `0.08` here is purely a **default value to illustrate parameters**.

**Core takeaway of the lesson:** `IN` parameters tell a routine **what data to process**, `OUT` parameters tell callers **which fields deliver results**, `INOUT` combines both directions, and a function's `RETURNS` clause defines **the shape and data type of the returned value or row set**. Distinguishing these concepts clearly lets you design functions and procedures with intuitive interfaces, fewer bugs, strict type safety, and long-term maintainability as your system grows.
