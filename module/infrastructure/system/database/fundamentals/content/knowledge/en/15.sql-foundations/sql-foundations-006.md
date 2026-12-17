# Expressions, Aliases, and Type Conversion in Queries

In a sales system, the database stores `quantity = 2`, `unit_price = 125000`, and `discount_percent = 10`. Users do not only want to see these three raw values; they also want to know **the discounted subtotal**, **order status in readable labels**, **expected processing date**, or a display label like “An (#101)”. To answer these questions, SQL uses **expressions**, **aliases**, and **type conversions** right inside the query.

These three tools are related yet do different jobs:

- **Expressions** compute or test a value from columns, constants, operators, and functions.
- **Aliases** assign temporary names to result columns, expressions, tables, or subqueries so SQL stays readable and easy to reference.
- **Type conversions** transform a value into the needed type for accurate calculation, comparison, and presentation.

This lesson belongs to the **SQL Foundations** chapter in the **DATABASE_FUNDAMENTALS** module. Its goal is to build a solid foundation for writing accurate queries on relational databases, while understanding the consequences of `NULL`, numeric precision, date/time types, the optimizer, and SQL portability across management systems.

> **Example scope:** Practice syntax is primarily tailored for **PostgreSQL**. `CAST(... AS ...)`, `CASE`, and `COALESCE` are common SQL constructs; `::type`, `ILIKE`, `TO_CHAR`, and certain type/alias behaviors are specific to or influenced by individual RDBMSs. Do not assume every example runs verbatim on MySQL, SQL Server, Oracle, and SQLite.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Identify SQL expression categories: arithmetic, comparison, logical, string, date/time, conditional, and aggregate.
2. Write calculations on data columns without modifying the source data.
3. Use `AS` to name results and table aliases; distinguish display names from actual column names.
4. Understand why a `SELECT` alias cannot be used directly in `WHERE` at the same PostgreSQL query level.
5. Use `CAST` and PostgreSQL's `::type` syntax, explaining explicit casting vs. implicit conversion.
6. Distinguish integer division from decimal division, and `NUMERIC` from floating-point types.
7. Handle `NULL` with `IS NULL`, `COALESCE`, `NULLIF`, and `CASE`.
8. Write safe, unambiguous queries, avoiding losing index usage via careless column casting and avoiding using type conversion to mask bad data.

## 2. What Is an Expression?

An **SQL expression** is a construct evaluated to produce **a value or logical result**. An expression may contain:

- **Constants:** `100`, `12.5`, `'PAID'`, `DATE '2026-12-01'`.
- **Column references:** `quantity`, `i.unit_price`, `o.ordered_on`.
- **Operators:** `+`, `-`, `*`, `/`, `=`, `>`, `AND`, `OR`, `||`.
- **Functions:** `ROUND(...)`, `UPPER(...)`, `COALESCE(...)`, `EXTRACT(...)`.
- **Conditional expressions:** `CASE ... END`.
- **Type casts:** `CAST(... AS NUMERIC)`.

Example:

```sql
SELECT
    2 + 3 AS total_number,
    125000 * 2 AS gross_amount,
    CAST('2026-12-01' AS DATE) AS order_date;
```

The results are `5`, `250000`, and a `DATE` value, respectively.

Expressions can appear in many places:

| Position | Purpose | Example |
|---|---|---|
| `SELECT` | Compute result column | `quantity * unit_price` |
| `WHERE` | Filter rows before aggregation | `unit_price > 100000` |
| `JOIN ... ON` | Determine matching rows | `o.customer_id = c.customer_id` |
| `GROUP BY` | Determine grouping key | `EXTRACT(YEAR FROM ordered_on)` |
| `HAVING` | Filter aggregated groups | `COUNT(*) >= 2` |
| `ORDER BY` | Sort result order | `quantity * unit_price DESC` |
| `UPDATE ... SET` | Produce new value on write | `quantity = quantity + 1` |

**Note:** An expression in `SELECT` only computes returned data; it **does not update** source rows. Only write statements like `INSERT`, `UPDATE`, or `DELETE` change stored data when executed successfully.

## 3. Preparing a Practice Dataset

So examples can be verified against consistent data, use three tables: customers, orders, and order items. The following commands are for **an empty practice PostgreSQL database** without existing tables of the same names.

### 3.1. Creating the Schema

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    note TEXT
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0
        CHECK (discount_percent BETWEEN 0 AND 100),
    PRIMARY KEY (order_id, line_no),
    CHECK (line_no > 0)
);
```

Each line item has a composite identifier `(order_id, line_no)`. Type `NUMERIC(p, s)` is suited for illustrating money and percentages because it represents decimal values accurately within declared bounds; `p` is total significant digits and `s` is fractional digits per PostgreSQL rules.

### 3.2. Inserting Sample Data

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi');

INSERT INTO orders
    (order_id, customer_id, ordered_on, status, note)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID', 'Giao giờ hành chính'),
    (1002, 101, DATE '2026-12-02', 'NEW', NULL),
    (1003, 102, DATE '2026-12-03', 'PAID', '');

INSERT INTO order_items
    (order_id, line_no, quantity, unit_price, discount_percent)
VALUES
    (1001, 1, 2, 125000, 10),
    (1001, 2, 1,  80000,  0),
    (1002, 1, 3,  20000,  0),
    (1003, 1, 1, 250000,  5);
```

Figures to remember:

| Order | Line | Quantity | Unit Price | Discount | Net Amount |
|---:|---:|---:|---:|---:|---:|
| 1001 | 1 | 2 | 125,000 | 10% | 225,000 |
| 1001 | 2 | 1 | 80,000 | 0% | 80,000 |
| 1002 | 1 | 3 | 20,000 | 0% | 60,000 |
| 1003 | 1 | 1 | 250,000 | 5% | 237,500 |

Customer **Chi** has no orders yet. Order 1002 is still in `NEW` status, so it should not be added to **paid** revenue if a report only sums `PAID` orders.

## 4. Arithmetic Expressions: Computing Values from Columns

Common arithmetic operators:

| Operator | Meaning | Example |
|---|---|---|
| `+` | Addition | `quantity + 1` |
| `-` | Subtraction | `gross_amount - discount_amount` |
| `*` | Multiplication | `quantity * unit_price` |
| `/` | Division | `total_amount / 2` |
| `%` | Remainder/modulo, in supporting systems | `7 % 2` |

### 4.1. Computing Amounts Before and After Discount

```sql
SELECT
    order_id,
    line_no,
    quantity,
    unit_price,
    discount_percent,
    quantity * unit_price AS gross_amount,
    ROUND(
        quantity * unit_price
        * (1 - discount_percent / 100.0),
        2
    ) AS net_amount
FROM order_items
ORDER BY order_id, line_no;
```

`gross_amount` is the pre-discount total. `net_amount` is the post-discount value:

```text
gross_amount = quantity × unit_price
net_amount   = gross_amount × (1 - discount_percent / 100)
```

For line `(1001, 1)`:

```text
gross_amount = 2 × 125000 = 250000
net_amount   = 250000 × (1 - 10/100) = 225000
```

Parentheses in the formula are critical. Writing `quantity * unit_price * 1 - discount_percent / 100.0` causes SQL to follow operator precedence and compute something **completely different** from a percentage discount.

### 4.2. Operator Precedence

In standard arithmetic expressions, **multiplication/division have higher precedence than addition/subtraction**. Use parentheses to clarify intent:

```sql
SELECT
    2 + 3 * 4 AS result_a,
    (2 + 3) * 4 AS result_b;
```

Results: `result_a = 14` and `result_b = 20`.

For complex business formulas, **place explicit parentheses** even when you remember precedence order. It helps teammates read the code and reduces the chance of mis-editing formulas later.

### 4.3. Beware of Integer Division

In PostgreSQL:

```sql
SELECT
    7 / 2 AS integer_division,
    7 / 2.0 AS decimal_division,
    CAST(7 AS NUMERIC) / 2 AS casted_division;
```

Results:

| integer_division | decimal_division | casted_division |
|---:|---:|---:|
| 3 | 3.500000... | 3.500000... |

When both operands are **integers**, `7 / 2` uses integer division and **truncates the fractional part**. When one operand has an appropriate decimal type, division preserves the fractional remainder.

This is a common mistake when computing percentages:

```sql
-- Easily wrong when both operands are integers.
SELECT 1 / 4 * 100 AS wrong_percentage;

-- Correct with desired decimal arithmetic.
SELECT 1::NUMERIC / 4 * 100 AS correct_percentage;
```

The results are `0` and `25` respectively in PostgreSQL.

**Practical rule:** When calculating ratios, averages, or percentages, know **the exact type of every operand**, not just the printed numbers.

## 5. Comparison and Logical Expressions in WHERE

A query often needs to keep rows matching specific conditions.

### 5.1. Comparison Operators

| Operator | Meaning | Example |
|---|---|---|
| `=` | Equal | `status = 'PAID'` |
| `<>` | Not equal | `status <> 'CANCELLED'` |
| `>`, `>=` | Greater than, greater than or equal | `quantity >= 2` |
| `<`, `<=` | Less than, less than or equal | `unit_price < 100000` |
| `BETWEEN ... AND ...` | Within range **inclusive of both endpoints** | `discount_percent BETWEEN 0 AND 100` |
| `IN (...)` | Belongs to a value set | `status IN ('NEW', 'PAID')` |
| `LIKE` | Matches string pattern | `full_name LIKE 'A%'` |
| `IS NULL` / `IS NOT NULL` | Checks for missing value | `note IS NULL` |

Example:

```sql
SELECT order_id, customer_id, status, ordered_on
FROM orders
WHERE status = 'PAID'
  AND ordered_on >= DATE '2026-12-01'
  AND ordered_on < DATE '2027-01-01'
ORDER BY ordered_on, order_id;
```

The result is paid orders `1001` and `1003` in December 2026.

### 5.2. AND, OR, and NOT

```sql
SELECT order_id, status
FROM orders
WHERE status = 'PAID'
   OR status = 'NEW'
ORDER BY order_id;
```

`AND` generally has higher precedence than `OR`. Thus:

```text
A OR B AND C
```

is interpreted as:

```text
A OR (B AND C)
```

not:

```text
(A OR B) AND C
```

In business logic, use parentheses rather than relying on memory of operator precedence:

```sql
SELECT order_id, status
FROM orders
WHERE (status = 'PAID' OR status = 'NEW')
  AND customer_id = 101
ORDER BY order_id;
```

The query returns An's two orders: 1001 and 1002.

### 5.3. SQL Uses Three-Valued Logic

When an expression involves `NULL`, comparison results are usually **`UNKNOWN`** instead of TRUE or FALSE:

```sql
SELECT
    NULL = NULL AS equal_unknown,
    NULL IS NULL AS is_null_true;
```

In PostgreSQL, `NULL = NULL` returns `NULL` (representing UNKNOWN); `NULL IS NULL` returns `TRUE`.

In `WHERE`, only rows whose condition is **TRUE** are kept. Rows evaluating to FALSE or UNKNOWN are excluded.

Do not write:

```sql
-- Semantically wrong when searching for NULL values.
SELECT order_id FROM orders WHERE note = NULL;
```

Write:

```sql
SELECT order_id
FROM orders
WHERE note IS NULL;
```

Only order 1002 matches. Order 1003 has `note = ''` (empty string), which is **different** from `NULL`.

## 6. String Expressions: Concatenation, Normalization, and Search

### 6.1. String Concatenation

In PostgreSQL, the `||` operator concatenates strings:

```sql
SELECT
    c.customer_id,
    c.full_name || ' (#'
        || CAST(c.customer_id AS TEXT)
        || ')' AS customer_label
FROM customers AS c
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_label |
|---:|---|
| 101 | An (#101) |
| 102 | Bình (#102) |
| 103 | Chi (#103) |

`CAST(c.customer_id AS TEXT)` converts the number to text so concatenation has explicit types.

PostgreSQL also offers `CONCAT(...)`:

```sql
SELECT CONCAT('Đơn ', 1001, ' đang xử lý') AS message;
```

PostgreSQL's `CONCAT` ignores `NULL` arguments, whereas ordinary `||` typically returns `NULL` if an operand is `NULL`. Because behaviors differ, decide when a missing value should become an empty string versus preserving a “no data” signal.

### 6.2. Some Common String Functions

```sql
SELECT
    UPPER('sql') AS upper_text,
    LOWER('PostgreSQL') AS lower_text,
    TRIM('  dữ liệu  ') AS trimmed_text,
    CHAR_LENGTH('SQL') AS character_count;
```

- `UPPER`: converts to uppercase per letter and collation rules.
- `LOWER`: converts to lowercase.
- `TRIM`: strips default whitespace characters from both ends in typical usage.
- `CHAR_LENGTH`: counts **characters**, not UTF-8 byte length.

To find customer names starting with letter A:

```sql
SELECT customer_id, full_name
FROM customers
WHERE full_name LIKE 'A%';
```

`%` represents any string, including empty; `_` represents one character in a `LIKE` pattern. Case sensitivity depends on the DBMS and collation. PostgreSQL provides `ILIKE` for **case-insensitive** pattern matching under applicable rules, though `ILIKE` is not portable SQL across all systems.

### 6.3. Empty String Differs from NULL

In the dataset:

- Order 1002 has `note IS NULL`.
- Order 1003 has `note = ''`.

To treat both as “no note”, you can write:

```sql
SELECT
    order_id,
    COALESCE(NULLIF(BTRIM(note), ''), '(không có ghi chú)')
        AS display_note
FROM orders
ORDER BY order_id;
```

Explanation:

1. `BTRIM(note)` strips ordinary whitespace from both ends; if `note` is `NULL`, the result is `NULL`.
2. `NULLIF(..., '')` returns `NULL` when the trimmed string equals the empty string.
3. `COALESCE(..., '(không có ghi chú)')` picks the fallback value when the prior result is `NULL`.

Handling Unicode whitespace, control characters, or name-normalization rules can be subtler; do not treat `TRIM`/`BTRIM` as a complete text-sanitization mechanism.

## 7. CASE: Turning Conditions into Result Values

`CASE` is a **conditional expression**, not an application control-flow statement. It returns a single value depending on conditions.

### 7.1. Searched CASE

```sql
SELECT
    order_id,
    status,
    CASE
        WHEN status = 'PAID' THEN 'Đã thanh toán'
        WHEN status = 'NEW' THEN 'Mới tạo'
        WHEN status = 'CANCELLED' THEN 'Đã hủy'
        ELSE 'Không xác định'
    END AS status_label
FROM orders
ORDER BY order_id;
```

Result:

| order_id | status | status_label |
|---:|---|---|
| 1001 | PAID | Đã thanh toán |
| 1002 | NEW | Mới tạo |
| 1003 | PAID | Đã thanh toán |

`CASE` evaluates `WHEN` branches in logical order and picks the first matching branch, or `ELSE` if none match. If `ELSE` is omitted and no branch matches, the result is normally `NULL`.

### 7.2. Simple CASE

You can compare one expression against multiple values:

```sql
SELECT
    order_id,
    CASE status
        WHEN 'PAID' THEN 'Đã thanh toán'
        WHEN 'NEW' THEN 'Mới tạo'
        ELSE 'Trạng thái khác'
    END AS status_label
FROM orders;
```

`Simple CASE` suits equality checks on one expression. `Searched CASE` is more flexible for conditions like `quantity >= 5` or combinations with `AND` and `OR`.

### 7.3. Classifying Data Using Numeric Expressions

```sql
SELECT
    order_id,
    line_no,
    quantity,
    CASE
        WHEN quantity >= 3 THEN 'Số lượng lớn'
        WHEN quantity = 2 THEN 'Hai sản phẩm'
        ELSE 'Một sản phẩm'
    END AS quantity_group
FROM order_items
ORDER BY order_id, line_no;
```

Key lesson: `THEN`/`ELSE` branches must produce values of **compatible types** so the RDBMS can determine the result type. For example, do not mix a branch returning `NUMERIC` with one returning a non-numeric string unless explicitly casting all branches to a compatible type.

Also, do not treat `CASE` as a catch-all error handler: some constant expressions may be evaluated during query planning. For division that might encounter zero, `NULLIF` or properly typed validation is clearer.

## 8. NULLIF and COALESCE: Two Tools for Controlling Missing Values

### 8.1. COALESCE: Choosing the First Non-NULL Value

```sql
SELECT
    order_id,
    COALESCE(note, '(chưa nhập)') AS note_for_display
FROM orders
ORDER BY order_id;
```

`COALESCE(a, b, c)` returns **the first non-`NULL` argument** under expression typing rules. If all arguments are `NULL`, the result is `NULL`.

Do not blindly write `COALESCE(amount, 0)` if **`NULL` means “not yet calculated”** whereas 0 means “calculated and nothing owed”. Fallback expressions must reflect business meaning; otherwise they mask missing data.

### 8.2. NULLIF: Turning a Special Value into NULL

`NULLIF(a, b)` returns `NULL` when `a = b` is TRUE, otherwise it returns `a`.

```sql
SELECT
    NULLIF('', '') AS empty_becomes_null,
    NULLIF('PAID', '') AS status_remains;
```

Useful for normalizing empty strings or **preventing division by 0**:

```sql
SELECT
    10::NUMERIC / NULLIF(0, 0) AS safe_ratio,
    10::NUMERIC / NULLIF(4, 0) AS normal_ratio;
```

The results are `NULL` and `2.5`. `NULLIF` does not decide whether missing data should turn into 0; if a fallback value is required, combine with `COALESCE` after checking business meaning.

### 8.3. Missing Values Can Turn Arithmetic Expressions into NULL

```sql
SELECT
    100 + NULL AS unknown_sum,
    COALESCE(NULL::INTEGER, 0) + 100 AS defaulted_sum;
```

In PostgreSQL, the results are `NULL` and `100`. Arithmetic with `NULL` should not automatically default to 0: in financial data, “unknown” and “zero” can have very different meanings.

## 9. Column Aliases: Giving Results Meaningful Names

A **column alias** changes **the display name of an expression in the result set**. It does not rename the column stored in the table.

```sql
SELECT
    order_id AS ma_don,
    quantity AS so_luong,
    quantity * unit_price AS thanh_tien_truoc_giam
FROM order_items
ORDER BY order_id, line_no;
```

Aliases help:

- Result column names reflect business meaning.
- Expressions have names for dashboards, APIs, or reports.
- Same-named columns from multiple tables stay distinct.
- `ORDER BY` can reference certain output aliases per RDBMS rules.

### 9.1. Is AS Mandatory?

In many places, PostgreSQL lets you omit `AS`:

```sql
SELECT quantity * unit_price gross_amount
FROM order_items;
```

However, writing `AS gross_amount` explicitly is easier to read, especially for long expressions.

### 9.2. Aliases with Spaces

You can quote output labels using double quotes in PostgreSQL:

```sql
SELECT
    order_id AS "Mã đơn",
    quantity * unit_price AS "Thành tiền trước giảm"
FROM order_items;
```

Double quotes `"..."` in SQL denote **identifiers**, whereas single quotes `'...'` denote **string literals**.

Aliases containing spaces, uppercase letters, or special characters typically must be quoted when referenced. For APIs and reusable SQL, short stable `snake_case` names are usually easier to work with.

### 9.3. Aliases Are Not Data Constraints

Renaming a result column from `unit_price` to `price_vnd` does not mean SQL performed currency conversion. An alias is purely a **label**, not a unit or type transformation.

If currency conversion is needed, you need an explicit formula, exchange rate, effective date, rounding rule, and rate source—and only then name the output column accordingly.

## 10. Table Aliases and Subqueries

### 10.1. Table Aliases Make JOINs Clear

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.ordered_on
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Here:

- `c` is the alias for `customers`.
- `o` is the alias for `orders`.
- `c.customer_id` and `o.customer_id` clearly disambiguate the two same-named columns.

Once a table has an alias in PostgreSQL, within the same `FROM` scope you generally must refer to it via its alias instead of the original table name:

```sql
-- Invalid after assigning alias c to customers.
SELECT customers.full_name FROM customers AS c;

-- Valid.
SELECT c.full_name FROM customers AS c;
```

Avoid single-letter aliases when large queries involve many tables and readability suffers; names like `ord`, `cust`, or `item` can be clearer.

### 10.2. Aliases in Self-JOINs

An employees table might hold `manager_id` referencing `employee_id`. Two aliases represent two **roles**:

```sql
-- Syntax illustration assuming an employees table exists.
SELECT
    e.full_name AS employee_name,
    m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
  ON m.employee_id = e.manager_id;
```

Alias `e` is the employee row and `m` is the manager row. This is a standalone syntax illustration; do not run it on the three order tables from section 3 without creating `employees`.

### 10.3. Aliases for Derived Tables

```sql
SELECT
    t.order_id,
    t.gross_amount
FROM (
    SELECT
        order_id,
        quantity * unit_price AS gross_amount
    FROM order_items
) AS t
WHERE t.gross_amount > 100000
ORDER BY t.order_id;
```

A subquery in `FROM` creates a **derived table**. Alias `t` lets the outer query reference the subquery's output columns.

**Key distinction:** `gross_amount` was created in the **inner query**, so it is already a valid input column for the **outer query**. This differs from attempting to use a `SELECT` alias in `WHERE` at the **same** query level.

## 11. Alias Scope and the Logical Processing Order of SELECT

A common SQL mistake is writing:

```sql
-- Invalid in PostgreSQL: same-level WHERE does not see SELECT aliases.
SELECT
    quantity * unit_price AS gross_amount
FROM order_items
WHERE gross_amount > 100000;
```

Why? When picturing a query's **logical processing order**, `WHERE` filters rows before the stage that produces the `SELECT` expression list at the same level. Thus `gross_amount` is not yet in `WHERE`'s scope.

### 11.1. Logical Order, Not Physical Execution Order

A basic learning model:

```text
FROM / JOIN / ON
    ↓
WHERE
    ↓
GROUP BY
    ↓
HAVING
    ↓
SELECT
    ↓
DISTINCT
    ↓
ORDER BY
    ↓
LIMIT / OFFSET
```

This is a **logical model for understanding result scope and filtering**, not a claim that the RDBMS executes every step sequentially in this exact order. The optimizer may reorder physical computations as long as semantics are preserved.

### 11.2. Option 1: Repeat the Expression in WHERE

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price AS gross_amount
FROM order_items
WHERE quantity * unit_price > 100000
ORDER BY order_id, line_no;
```

This is clear when the expression is short. Results include `(1001,1)` and `(1003,1)`.

### 11.3. Option 2: Use a CTE to Express the Computation Once

```sql
WITH item_values AS (
    SELECT
        order_id,
        line_no,
        quantity * unit_price AS gross_amount
    FROM order_items
)
SELECT order_id, line_no, gross_amount
FROM item_values
WHERE gross_amount > 100000
ORDER BY order_id, line_no;
```

A **CTE (Common Table Expression)** names an intermediate result. The outer query can filter by `gross_amount` as an input column.

However, do not claim that a CTE **forces** PostgreSQL to compute the expression once in memory or materialize a table. Depending on version and query shape, the optimizer may inline or materialize a CTE. It is a **query-structuring** tool; performance must be measured.

### 11.4. ORDER BY Can Usually Use Output Aliases

```sql
SELECT
    order_id,
    line_no,
    quantity * unit_price AS gross_amount
FROM order_items
ORDER BY gross_amount DESC, order_id, line_no;
```

In PostgreSQL, `ORDER BY` can reference output column name `gross_amount`. That is one difference from `WHERE`.

### 11.5. GROUP BY and HAVING Require Special Care

PostgreSQL allows using **output column names** in `GROUP BY` in certain cases, but when an alias collides with an input column name, resolution rules can differ from `ORDER BY`. For portability and readability, **write out the grouping expression explicitly or reference via a CTE** when queries get complex.

Example counting orders by status:

```sql
SELECT
    status AS order_status,
    COUNT(*) AS order_count
FROM orders
GROUP BY status
HAVING COUNT(*) >= 1
ORDER BY order_count DESC, order_status;
```

In PostgreSQL, same-level `HAVING` **cannot directly use the alias `order_count` in its filter condition**, so you must write `HAVING COUNT(*) >= 1`, or compute counts in a CTE and filter in the outer query:

```sql
WITH status_counts AS (
    SELECT status, COUNT(*) AS order_count
    FROM orders
    GROUP BY status
)
SELECT status, order_count
FROM status_counts
WHERE order_count >= 1
ORDER BY order_count DESC;
```

### 11.6. Aliases Do Not Automatically Become Physical Columns

Writing `SELECT quantity * unit_price AS gross_amount` does not add a `gross_amount` column to `order_items`. Persisting a derived value requires a deliberate design such as a **generated column**, materialized view, or column maintained by write logic, weighing redundancy, transactions, and synchronization. This lesson focuses strictly on **computing and naming values inside queries**.

## 12. Type Conversion: Why Is It Needed?

SQL has a type system. A value can be `INTEGER`, `BIGINT`, `NUMERIC`, `TEXT`, `DATE`, `TIMESTAMP`, `BOOLEAN`, etc. Types determine:

- Which operations are valid.
- Which rules govern comparison and sorting.
- Whether fractional digits are preserved.
- Whether a string value can be interpreted as a date or number.
- How indexes and the optimizer can handle expressions.

For example, `'125000'` is a **value written as a string** in an appropriate context, whereas `125000` is a **numeric constant**. Whether the management system accepts a comparison or operation between them can depend on **type inference / implicit casting**, not proof that the two types are always equivalent.

### 12.1. Explicit Casting

Standard portable SQL style:

```sql
CAST(expression AS target_type)
```

Example:

```sql
SELECT
    CAST('123' AS INTEGER) AS text_to_int,
    CAST('125000.50' AS NUMERIC(12, 2)) AS text_to_money_number,
    CAST('2026-12-15' AS DATE) AS text_to_date;
```

PostgreSQL also provides the operator:

```sql
SELECT
    '123'::INTEGER AS text_to_int,
    7::NUMERIC / 2 AS exact_ratio,
    DATE '2026-12-15'::TEXT AS date_as_text;
```

`CAST(... AS ...)` is usually more portable across RDBMSs; `::type` is concise but is not portable SQL across every engine.

### 12.2. Implicit Conversion

An RDBMS may infer a common type when evaluating expressions, such as in arithmetic mixing integers and decimals, or comparing an untyped string literal against a `DATE` column.

For instance, PostgreSQL allows:

```sql
SELECT *
FROM orders
WHERE ordered_on = '2026-12-01';
```

The system can infer literal `'2026-12-01'` to the matching type from `ordered_on`. However, writing:

```sql
SELECT *
FROM orders
WHERE ordered_on = DATE '2026-12-01';
```

makes it clearer that this is a **date**, not arbitrary text.

**Do not rely blindly on implicit conversions:** mechanisms differ across DBMSs, and even across operand types, versions, and contexts. Use properly typed parameters in applications and `CAST` when conversion is intentional.

## 13. Distinguishing NUMERIC, INTEGER, and Floating-Point Types

### 13.1. Integers

`SMALLINT`, `INTEGER`, and `BIGINT` represent integers with type-dependent value ranges. They suit quantities and integer IDs when ranges fit.

Dividing two `INTEGER`s in PostgreSQL **drops the remainder**, as in `7 / 2 = 3`. To compute ratios, convert at least one operand to an appropriate decimal type.

### 13.2. NUMERIC/DECIMAL

`NUMERIC(p, s)` and `DECIMAL` are used when exact decimal representation up to the declared digit counts is needed, such as unit prices and rates.

```sql
SELECT
    CAST(12.345 AS NUMERIC(6, 2)) AS rounded_value,
    CAST(125000.00 AS NUMERIC(12, 2)) AS amount;
```

In PostgreSQL, `12.345` cast to `NUMERIC(6,2)` rounds to `12.35`. If a value cannot be represented within `NUMERIC(p,s)` bounds, conversion raises an error instead of silently turning into a valid value.

Do not assume infinite precision: decimal division, scale, rounding, and storing back into fixed-scale columns all require explicit rules.

### 13.3. REAL and DOUBLE PRECISION

Floating-point types fit many scientific measurements or numerical models, but **do not accurately represent every decimal fraction**. For instance, a decimal like 0.1 has no finite binary representation in standard floating-point formats.

For money requiring accuracy to the smallest unit, evaluate:

- `NUMERIC/DECIMAL` with sufficient digits; or
- Integers representing the **smallest currency unit** (such as đồng or cents), if business rules and value ranges permit.

Avoid `FLOAT` for monetary amounts merely for concise syntax or apparent speed. Precision requirements must be derived from business rules.

## 14. CAST Can Fail: Do Not Treat Dirty Data as Valid Numbers

Not every string can turn into a number or date.

```sql
-- Expected to fail: string contains non-numeric character for INTEGER.
SELECT CAST('12x' AS INTEGER);

-- Expected to fail: non-existent calendar date.
SELECT CAST('2026-02-30' AS DATE);
```

Run failing statements separately in a practice environment. In PostgreSQL, an error inside an explicit transaction requires `ROLLBACK` before continuing.

### 14.1. Identifiers Should Not Always Be Converted to Numbers

Code `'00101'` may mean something different from `'101'` in the business domain, even though both cast to integer 101 via `INTEGER`.

```sql
SELECT
    CAST('00101' AS INTEGER) AS as_number,
    '00101'::TEXT AS as_code;
```

If postal codes, product codes, employee IDs, or phone numbers allow **leading zeros**, they should usually be stored as **text strings** rather than cast to numbers for arithmetic.

### 14.2. Validating Data Before CAST

For data imported from CSV files or external systems, a safe workflow is:

1. Load raw values into a staging area with suitable types, typically `TEXT` while data is unvalidated.
2. Validate format, value domain, units, decimal separators, time zones, and length limits.
3. Cast only validated values, catching/logging any errors (including numeric overflow).
4. Move into target tables protected by `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY`.

A regular-expression check only proves **string shape**; it does not guarantee a number fits in `BIGINT`, a date actually exists, or a format matches session locale settings.

The example below illustrates preliminary checking before casting:

```sql
WITH raw_inputs(raw_amount) AS (
    VALUES ('123.45'), ('abc'), ('-5.00')
)
SELECT
    raw_amount,
    CASE
        WHEN raw_amount ~ '^[0-9]+(\.[0-9]{1,2})?$'
            THEN raw_amount::NUMERIC(12, 2)
        ELSE NULL
    END AS parsed_amount
FROM raw_inputs;
```

In PostgreSQL, `~` checks regex matching. Sample data returns 123.45, `NULL`, and `NULL`. **This is purely illustrative**, not a complete fault-proof parser: overly long digit strings can still overflow `NUMERIC(12,2)`, and other currency formats need dedicated handling. Never return `NULL` to hide invalid rows in audited ingestion pipelines.

## 15. Date/Time Expressions and Temporal Type Conversions

### 15.1. DATE and Adding Days

Column `orders.ordered_on` has type `DATE`. In PostgreSQL, adding an integer to a `DATE` adds that number of days:

```sql
SELECT
    order_id,
    ordered_on,
    ordered_on + 7 AS followup_on
FROM orders
ORDER BY order_id;
```

For order 1001, `followup_on` is **2026-12-08**.

This expression illustrates calendar-day arithmetic, **not** a “7 business days” delivery rule. Business-day logic must account for weekends, holidays, time zones, and specific calendars.

### 15.2. Extracting Date Parts

```sql
SELECT
    order_id,
    EXTRACT(YEAR FROM ordered_on) AS order_year,
    EXTRACT(MONTH FROM ordered_on) AS order_month
FROM orders
ORDER BY order_id;
```

In PostgreSQL, `EXTRACT` returns an appropriate numeric type; if you need an integer for API output, cast deliberately:

```sql
SELECT
    order_id,
    EXTRACT(MONTH FROM ordered_on)::INTEGER AS month_number
FROM orders;
```

### 15.3. Creating Date Labels Differs from Storing DATE

```sql
SELECT
    order_id,
    TO_CHAR(ordered_on, 'DD/MM/YYYY') AS display_date
FROM orders
ORDER BY order_id;
```

`TO_CHAR` is a PostgreSQL formatting function returning a **display string**. Once formatted, `'15/12/2026'` is no longer a `DATE` value; alphabetical sorting of DD/MM/YYYY strings can differ from chronological sorting.

**Principle:** Keep `DATE` or `TIMESTAMP` types for storage, calculations, and filtering; format as strings only at the presentation layer or when exporting with specific formatting requirements.

### 15.4. TIMESTAMP and Time Zones

PostgreSQL distinguishes:

- `TIMESTAMP WITHOUT TIME ZONE`: date and time **without time-zone context**.
- `TIMESTAMP WITH TIME ZONE` (short form `TIMESTAMPTZ`): represents an **instant in time**; display is affected by session time zone, and inputs containing offsets are converted accordingly.

Converting between the two can depend on the session time zone. A `::DATE` cast on a `TIMESTAMPTZ` can yield **different calendar dates** under different session time zones.

Therefore, do not cast timestamps just to “strip the time” without defining **which time zone defines the calendar day**. For daily reports, pick the business time zone explicitly before grouping or filtering.

## 16. Expressions in JOIN, GROUP BY, and HAVING

Expressions do not belong solely to `SELECT`. They affect joining, grouping, and filtering results.

### 16.1. Conditional Expressions in JOIN

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id |
|---:|---|---:|
| 101 | An | 1001 |
| 102 | Bình | 1003 |
| 103 | Chi | *NULL* |

Condition `o.status = 'PAID'` sits inside `ON`, so only `PAID` orders qualify as **matching partners**. Because of `LEFT JOIN`, Chi still appears with `NULL` on the order side.

If `o.status = 'PAID'` were moved to `WHERE`, Chi would drop out of the result. This is an important difference between conditions **defining the join match** and conditions **filtering after an outer join**.

### 16.2. Summing Expressions

```sql
SELECT
    i.order_id,
    SUM(
        ROUND(
            i.quantity * i.unit_price
            * (1 - i.discount_percent / 100.0),
            2
        )
    ) AS order_net_total
FROM order_items AS i
GROUP BY i.order_id
ORDER BY i.order_id;
```

Under the rule **round each line to two decimal places, then sum**, the results are:

| order_id | order_net_total |
|---:|---:|
| 1001 | 305000.00 |
| 1002 | 60000.00 |
| 1003 | 237500.00 |

Note that **`SUM(ROUND(line_amount, 2))`** can differ from **`ROUND(SUM(line_amount), 2)`** when small fractional cents accumulate across lines. Accounting rules must specify where rounding happens; never casually swap function order during optimization.

### 16.3. Filtering Groups with HAVING

```sql
SELECT
    o.customer_id,
    COUNT(*) AS paid_order_count
FROM orders AS o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
HAVING COUNT(*) >= 1
ORDER BY o.customer_id;
```

- `WHERE` keeps only **paid orders** before grouping.
- `GROUP BY` groups by `customer_id`.
- `COUNT(*)` counts orders in each group.
- `HAVING` filters **groups** having at least one order.

To **include customers with zero `PAID` orders showing count 0**, you must start from `customers` and use `LEFT JOIN` with `COUNT(o.order_id)`, or an equivalent query structure. `HAVING COUNT(*) >= 1` here merely illustrates an aggregate expression and will not show customers with zero orders.

## 17. Type Conversions Affect Index Usage

An RDBMS can typically use an index on a column when filter predicates compare directly against values of **the matching type**. Wrapping a column inside a function or cast **may prevent ordinary B-tree indexes on the raw column from being applied the same way**.

Query you should write:

```sql
SELECT order_id, ordered_on
FROM orders
WHERE ordered_on >= DATE '2026-12-01'
  AND ordered_on < DATE '2027-01-01';
```

Instead of casting the `DATE` column to text to filter:

```sql
-- Do not do this as a habit for query optimization.
SELECT order_id, ordered_on
FROM orders
WHERE CAST(ordered_on AS TEXT) LIKE '2026-12%';
```

The second approach has issues:

- Converts dates into strings just to check a time range directly comparable as `DATE`.
- Date text format depends on relevant settings and formatting rules.
- Conditions on a **column expression** may fail to utilize an index on the original column the way a range predicate does.

PostgreSQL supports **expression indexes** for suitable cases, though that does not mean you should cast every column arbitrarily. Write predicates in the natural data domain first, then measure with `EXPLAIN` and real data.

### 17.1. Parameter Types in Applications

If `customer_id` is `BIGINT`, the application should pass a parameter of matching numeric type rather than splicing arbitrary strings into SQL text.

Conceptual example with a parameterized query in an application:

```sql
-- $1 is a parameter in a PostgreSQL prepared/parameterized query context,
-- not syntax for replacing values via string concatenation.
SELECT order_id
FROM orders
WHERE customer_id = $1;
```

**Never concatenate user data directly into SQL strings** to build queries. Casting via `CAST` is not an SQL injection defense; you need **parameterization** alongside type/domain input validation.

## 18. Common Mistakes and Misconceptions

| Mistake | Consequence | Better Approach / Understanding |
|---|---|---|
| Using `7 / 2` expecting `3.5` | Integer division yields `3` in PostgreSQL | Use `7::NUMERIC / 2` or a decimal operand |
| Missing parentheses in discount formulas | Operator precedence breaks the formula | `gross * (1 - percent / 100.0)` |
| Using a `SELECT` alias directly in same-level `WHERE` | Name-resolution error in PostgreSQL | Repeat expression or use derived table/CTE |
| Thinking an alias renames the physical column | Misunderstands output vs. schema | Aliases exist only within query scope |
| Using `= NULL` | Evaluates to UNKNOWN, misses NULL rows | `IS NULL` |
| Replacing every `NULL` with 0 | Hides unknown data | Use `COALESCE` only when business rules allow |
| Treating `''` as always equal to `NULL` | Confuses empty string with missing value | Check target DBMS and normalize intentionally |
| `CAST('12x' AS INTEGER)` | Type-cast runtime error | Validate raw input before casting |
| Casting code `'00101'` to integer | Loses leading zeros, corrupts identifier | Keep text types for text-structured codes |
| Storing money in floats without accounting for error | Decimal precision discrepancies possible | `NUMERIC` or integer smallest currency units |
| Using `TO_CHAR` then sorting chronologically | Alphabetical string order, not chronological | Sort by `DATE/TIMESTAMP` before formatting |
| Casting columns in `WHERE` carelessly | Can hinder index utilization | Compare in native types, inspect query plan |
| Using `LEFT JOIN` then filtering right column in `WHERE` | Drops unmatched left rows | Put matching criteria in `ON` when keeping left rows |
| Treating `CASE` as a cure-all for errors | Still fails on invalid expressions or incompatible branch types | Design compatible branches, validate data and errors |
| Assuming `::type` syntax works on every SQL engine | Non-portable queries | Use `CAST(... AS ...)` when broader SQL portability is needed |

## 19. Self-Check Exercises

### Exercise 1. Evaluating Arithmetic Expressions

An order line has `quantity = 4`, `unit_price = 50000`, and `discount_percent = 15`.

**Requirement:** Write SQL expressions computing amounts before and after discount.

**Suggested answer:**

```sql
SELECT
    4 * 50000 AS gross_amount,
    4 * 50000 * (1 - 15 / 100.0) AS net_amount;
```

Results: `gross_amount = 200000` and `net_amount = 170000`.

### Exercise 2. Fixing Integer Division

A query calculates a percentage:

```sql
SELECT 2 / 5 * 100 AS percentage;
```

**Question:** Why is the result 0 in PostgreSQL? Rewrite it to yield 40.

**Answer:**

```sql
SELECT 2::NUMERIC / 5 * 100 AS percentage;
```

Because `2 / 5` is integer division, the fractional remainder is discarded before multiplying by 100.

### Exercise 3. Using Aliases in the Right Scope

This SQL is invalid:

```sql
SELECT quantity * unit_price AS gross_amount
FROM order_items
WHERE gross_amount > 100000;
```

**Requirement:** Fix it using a CTE.

**One answer:**

```sql
WITH items AS (
    SELECT
        order_id,
        line_no,
        quantity * unit_price AS gross_amount
    FROM order_items
)
SELECT *
FROM items
WHERE gross_amount > 100000;
```

Column `gross_amount` is valid in the outer query because it is already an output column of the CTE.

### Exercise 4. CASE for Displaying Status

Write a query displaying `status` `'PAID'` → “Đã thanh toán”, `'NEW'` → “Mới”, and everything else → “Khác”.

**One answer:**

```sql
SELECT
    order_id,
    CASE
        WHEN status = 'PAID' THEN 'Đã thanh toán'
        WHEN status = 'NEW' THEN 'Mới'
        ELSE 'Khác'
    END AS display_status
FROM orders;
```

### Exercise 5. Distinguishing NULL and Empty String

Sample data has order 1002 with `note = NULL` and order 1003 with `note = ''`.

**Question:** Which order does `WHERE note IS NULL` match? Which does `WHERE note = ''` match?

**Answer:** The first matches `1002`, the second matches `1003`. To treat both as missing notes, define explicit normalization using `NULLIF`/`COALESCE`.

### Exercise 6. Handling Failing Type Conversions

External input contains three codes: `'001'`, `'002'`, and `'ABC'`. The system must preserve product codes as text.

**Question:** Should you use `CAST(code AS INTEGER)`?

**Answer:** **No.** `'ABC'` will error on cast; `'001'` will lose leading zeros. Storing codes as strings with appropriate format constraints is better.

### Exercise 7. Reading GROUP BY and Alias Output

Three orders have `status` values `PAID`, `NEW`, and `PAID`.

**Question:** What does this query return?

```sql
SELECT status AS order_status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY order_status;
```

**Answer:** Two groups: `NEW → 1` and `PAID → 2`. Alias `order_status` sorts the result; grouping still operates on source column `status`.

### Exercise 8. Identifying a LEFT JOIN Bug

A query wants to keep **all customers** and show `PAID` orders if any:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

**Question:** Why do customers without `PAID` orders disappear? How do you fix it?

**One answer:**

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
```

Moving the `status` condition into `ON` defines matching partners while keeping all left-side customers.

### Exercise 9. Choose the Accurate Statement

Which statement is most accurate?

A. A `SELECT` alias can always be used in `WHERE` of the same query level.

B. `CAST` can convert any arbitrary text to `INTEGER` without errors.

C. When calculating ratios, choosing integer vs. decimal types can change the result.

D. Aliasing `AS total_amount` automatically creates a physical column with that name in the table.

**Answer:** **C**. A is false regarding alias scoping in PostgreSQL; B is false because casting can fail; D is false because aliases only name result columns.

### Exercise 10. Comprehensive Exercise

From the practice tables, return `order_id`, order date, customer name, Vietnamese status label, and **discounted total amount** per order. Data may include orders with no lines, whose total in that case should be displayed as 0.

**One answer:**

```sql
WITH totals AS (
    SELECT
        i.order_id,
        SUM(
            ROUND(
                i.quantity * i.unit_price
                * (1 - i.discount_percent / 100.0),
                2
            )
        ) AS net_total
    FROM order_items AS i
    GROUP BY i.order_id
)
SELECT
    o.order_id,
    o.ordered_on,
    c.full_name AS customer_name,
    CASE o.status
        WHEN 'PAID' THEN 'Đã thanh toán'
        WHEN 'NEW' THEN 'Mới'
        ELSE 'Đã hủy'
    END AS status_label,
    COALESCE(t.net_total, 0)::NUMERIC(14, 2) AS order_net_total
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
LEFT JOIN totals AS t
  ON t.order_id = o.order_id
ORDER BY o.order_id;
```

Result on sample data: An's order 1001 totals **305000**; An's order 1002 totals **60000**; Bình's order 1003 totals **237500**. The example uses a CTE to prevent row multiplication when summing by order, aliases to disambiguate columns, `CASE` for labels, and `COALESCE` for empty orders.

## 20. Summary

- **SQL expressions** produce values from columns, constants, operators, and functions; expressions can be used in `SELECT`, `WHERE`, `ON`, `GROUP BY`, `HAVING`, and `ORDER BY`.
- **Aliases (`AS`)** name result columns, tables, or derived tables without altering physical schemas. In PostgreSQL, same-level `WHERE` cannot immediately use a newly defined `SELECT` alias; CTEs or derived tables let you reuse expressions.
- **Type conversions** via `CAST(... AS ...)` or `::type` (PostgreSQL) make intent explicit. Operand types determine division behavior, precision, comparisons, and error handling.
- **`NULL` is neither 0 nor an empty string**. Understand three-valued logic and use `IS NULL`, `COALESCE`, `NULLIF`, or `CASE` according to business rules.
- **Preserve native data types when filtering and computing** wherever possible; string formatting belongs to presentation. Avoid careless column casting and measure index impact using DBMS query tools.
- **Effective SQL practice begins with correctness:** explicitly define formulas, units, instants, data types, join conditions, and rounding rules before optimizing.

Mastering expressions, aliases, and type conversions enables learners to construct queries that are **readable, semantically accurate, and verifiable**, laying the groundwork for advanced SQL, aggregation, transactions, and database design.
