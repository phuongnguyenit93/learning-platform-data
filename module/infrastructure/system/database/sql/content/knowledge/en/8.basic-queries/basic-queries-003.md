# Creating Result Columns with Constants and Expressions

When querying data with SQL, you are not forced to return the columns stored in a table verbatim. The `SELECT` clause can generate **new result columns** from a constant, a calculation, string concatenation, a function, or a conditional expression. These columns turn source data into readable information right inside the query result.

For example, a table may only store `unit_price`, `quantity`, and `discount_rate`; the query can compute `gross_amount` (subtotal before discount), `discount_amount` (discount value), and `net_amount` (total after discount). Those output names are created when `SELECT` runs; they do not automatically become new columns stored in the table.

This lesson is in **Database SQL → Basic Queries** and primarily uses **PostgreSQL** syntax for hands-on practice. The final section highlights differences to watch for when applying these concepts in MySQL, SQL Server, Oracle, or SQLite.

## 1. How Is a Result Column Created in `SELECT`?

Common structure:

```sql
SELECT
    expression_1 AS result_column_1,
    expression_2 AS result_column_2
FROM table_name;
```

Where:

- `expression` is an evaluable expression, such as `unit_price * quantity`, `'online'`, or `quantity > 0`.
- `AS result_column` assigns an **output display name / identifier** to the expression. In many DBMSs, the `AS` keyword can be omitted, though writing `AS` explicitly improves readability.
- `FROM` supplies the source rows and columns. Each processed row produces corresponding values in the result columns.
- If an expression does not reference any source column, it can yield the same value on every row, such as the label `'demo'`.

PostgreSQL example without a source table:

```sql
SELECT 2 + 3 AS sum_result,
       10 * 4 AS multiplied_result,
       'SQL' AS topic_name;
```

The result has **one row**:

| `sum_result` | `multiplied_result` | `topic_name` |
| ---: | ---: | --- |
| 5 | 40 | SQL |

In PostgreSQL, a `SELECT` without `FROM` can still return a single row containing expressions. Some DBMSs or versions have different rules (for instance, older Oracle versions commonly use `FROM DUAL`), so this example should be understood in light of the target DBMS.

### Source Columns vs. Computed Columns

Suppose a row has:

```text
unit_price = 12.50
quantity   = 4
```

When you write:

```sql
SELECT unit_price,
       quantity,
       unit_price * quantity AS gross_amount
FROM line_items;
```

The DBMS reads the two source values and computes an additional **result value** `gross_amount = 50.00` for that row. `gross_amount` exists only in the statement's result. Persisting computed results long-term requires a separate design choice, such as a stored column, a generated/computed column, or another DBMS mechanism.

## 2. Creating Practice Data

So that the following examples share the same dataset, open a connection to **PostgreSQL** and run the block below in a test database. The `lesson_line_items` table is a **temporary table** that exists only for the current session. If a table with the same name already exists in that session, start a new session or pick a different temporary name before re-running.

```sql
CREATE TEMP TABLE lesson_line_items (
    item_id       INTEGER PRIMARY KEY,
    product_name  TEXT NOT NULL,
    unit_price    NUMERIC(10, 2) NOT NULL,
    quantity      INTEGER NOT NULL,
    discount_rate NUMERIC(5, 2) NOT NULL,
    note          TEXT,
    order_date    DATE NOT NULL
);

INSERT INTO lesson_line_items
    (item_id, product_name, unit_price, quantity,
     discount_rate, note, order_date)
VALUES
    (1, 'Bút bi',     12.50, 4, 0.10, NULL,         DATE '2026-01-15'),
    (2, 'Sổ tay',     45.00, 2, 0.00, 'Hàng mới',    DATE '2026-01-16'),
    (3, 'Tẩy',         8.00, 0, 0.05, '',           DATE '2026-01-17'),
    (4, 'Bìa hồ sơ',  30.00, 3, 0.20, 'Khuyến mãi', DATE '2026-01-18');

SELECT * FROM lesson_line_items ORDER BY item_id;
```

The dataset contains four product lines. `discount_rate` is stored as a **decimal ratio**: `0.10` means a 10% discount and `0.20` means a 20% discount, not 0.10% or 0.20%.

The practice table includes a row with `quantity = 0` to illustrate the difference between an arithmetic result of zero and an undefined calculation.

## 3. Creating Result Columns with Constants

A **constant (literal)** is a value written directly in SQL rather than read from a table column.

PostgreSQL examples:

```sql
SELECT
    100             AS integer_constant,
    12.50           AS decimal_constant,
    'Hello'         AS text_constant,
    TRUE            AS boolean_constant,
    DATE '2026-01-15' AS date_constant,
    NULL::TEXT      AS missing_constant;
```

Common literal forms:

| Constant | Example | Meaning |
| --- | --- | --- |
| Integer | `100`, `-5` | Numeric value with no fractional part |
| Decimal | `12.50`, `0.25` | Numeric value with a fractional part; exact type depends on DBMS and context |
| String | `'Hello'` | Text value, enclosed in single quotes |
| Boolean | `TRUE`, `FALSE` | Logical value in DBMSs that support a boolean type |
| Date | `DATE '2026-01-15'` | Date literal in syntax supported by the DBMS |
| Missing value | `NULL` | Unknown/absent value; sometimes needs `CAST` to specify its type |

In this lesson, the literals `TRUE`, `DATE '...'`, and the `::` cast syntax follow PostgreSQL. Some DBMSs lack an independent SQL boolean type, or use different date literal and cast syntax.

### Constants Appear on Every Row

```sql
SELECT item_id,
       product_name,
       'online' AS sales_channel,
       2026     AS report_year
FROM lesson_line_items
ORDER BY item_id;
```

The `sales_channel` column has the same value `'online'` and `report_year` has the same value `2026` across all four rows. This is how you add **fixed labels to a result**, often used to tag a source, report version, or known business parameter.

This **does not add** `sales_channel` or `report_year` columns to the `lesson_line_items` table.

### Constants vs. Dynamic Expressions

`CURRENT_DATE` in PostgreSQL is an expression that provides the current date from the DBMS context; it is not a hardcoded literal like `DATE '2026-01-15'`:

```sql
SELECT CURRENT_DATE AS query_date,
       DATE '2026-01-15' AS fixed_example_date;
```

Do not confuse "a value not read from a table column" with "an immutable value". Time functions or random number generators can produce values that vary by timestamp, session, or evaluation.

## 4. Computing Numeric Columns with Operators

An arithmetic expression can combine source columns, constants, and operators:

| Operator | Description | Example |
| --- | --- | --- |
| `+` | Addition | `unit_price + 5` |
| `-` | Subtraction | `unit_price - 5` |
| `*` | Multiplication | `unit_price * quantity` |
| `/` | Division | `unit_price / 2` |
| `%` | Modulo (remainder) in many DBMSs | `quantity % 2` |

Not every DBMS uses the same operator for modulo or specialized operations. The examples below are written for PostgreSQL.

### Gross Amount Before Discount

```sql
SELECT item_id,
       product_name,
       unit_price,
       quantity,
       unit_price * quantity AS gross_amount
FROM lesson_line_items
ORDER BY item_id;
```

| `item_id` | `product_name` | `unit_price` | `quantity` | `gross_amount` |
| ---: | --- | ---: | ---: | ---: |
| 1 | Bút bi | 12.50 | 4 | 50.00 |
| 2 | Sổ tay | 45.00 | 2 | 90.00 |
| 3 | Tẩy | 8.00 | 0 | 0.00 |
| 4 | Bìa hồ sơ | 30.00 | 3 | 90.00 |

A calculation does not need to be added to the table to be used in `SELECT`. The DBMS generates the value for each returned row.

### Net Amount After Discount

Because the discount rate is stored as a decimal ratio, the net amount after discount is calculated as:

\[
\text{net\_amount}
=
\text{unit\_price}
\times
\text{quantity}
\times
(1-\text{discount\_rate})
\]

In SQL:

```sql
SELECT item_id,
       product_name,
       unit_price * quantity AS gross_amount,
       unit_price * quantity * discount_rate AS discount_amount,
       unit_price * quantity * (1 - discount_rate) AS net_amount
FROM lesson_line_items
ORDER BY item_id;
```

Result on the sample data:

| Product | `gross_amount` | `discount_amount` | `net_amount` |
| --- | ---: | ---: | ---: |
| Bút bi | 50.00 | 5.0000 | 45.0000 |
| Sổ tay | 90.00 | 0.0000 | 90.0000 |
| Tẩy | 0.00 | 0.0000 | 0.0000 |
| Bìa hồ sơ | 90.00 | 18.0000 | 72.0000 |

Columns computed from `NUMERIC` can carry a larger scale than the input columns; how many decimal places are displayed can vary by client or result type. When you need explicit rounding to two decimal places, you can use `ROUND`:

```sql
SELECT item_id,
       ROUND(
           unit_price * quantity * (1 - discount_rate),
           2
       ) AS net_amount
FROM lesson_line_items
ORDER BY item_id;
```

`ROUND(..., 2)` explicitly states the rule to keep two digits after the decimal point in the PostgreSQL query result. It does not alter the stored `unit_price` or `discount_rate` values.

### Operator Precedence and Parentheses

Just as in mathematics, multiplication/division normally has higher precedence than addition/subtraction:

```sql
SELECT 10 + 2 * 3     AS without_parentheses, -- 16
       (10 + 2) * 3   AS with_parentheses;    -- 36
```

When an expression is long or encodes a business rule, use parentheses so readers never have to guess the evaluation order:

```sql
-- Price after discount: subtract a fraction of the subtotal
SELECT unit_price * quantity * (1 - discount_rate) AS net_amount
FROM lesson_line_items;
```

SQL arithmetic is also affected by **data types**; parentheses alone cannot guarantee that division keeps a fractional part.

## 5. Data Types Affect Expression Results

### Integer Division vs. Decimal Division

PostgreSQL performs integer division on two integers in this example:

```sql
SELECT 5 / 2 AS integer_division; -- 2
```

If you want `2.5`, cast at least one operand to a decimal type before dividing:

```sql
SELECT 5::NUMERIC / 2 AS decimal_division,
       CAST(5 AS NUMERIC) / 2 AS decimal_division_standard_cast;
```

The `::NUMERIC` syntax is PostgreSQL's shorthand cast; `CAST(... AS NUMERIC)` is closer to standard SQL and generally more portable.

Applying `CAST` **after** a division that already truncated the fractional part cannot recover lost precision:

```sql
SELECT (5 / 2)::NUMERIC AS cast_too_late;  -- 2, not 2.5
```

### Numeric Strings and Real Numbers Differ

`'25'` is a string literal, whereas `25` is a numeric literal. Some DBMSs implicitly convert types during comparisons or arithmetic; others reject it or behave differently.

To express conversion intent explicitly:

```sql
SELECT CAST('25' AS INTEGER) + 5 AS converted_sum;
```

If the string is not a valid numeric representation (for example `'twenty-five'`), casting can fail with an error. Validate data before conversion in the application or ingestion pipeline.

### Exact Numbers vs. Floating-Point Numbers

`NUMERIC`/`DECIMAL` are used for exact decimal arithmetic within DBMS limits. `REAL`/`DOUBLE PRECISION` are approximate floating-point types where many decimal fractions cannot be represented with absolute precision.

```sql
-- PostgreSQL: illustrative monetary calculation using NUMERIC
SELECT ROUND(12.50::NUMERIC * 4, 2) AS monetary_result;
```

For currency and calculations requiring exactness down to the smallest unit, define a consistent decimal type and rounding rule rather than using arbitrary binary floating point.

## 6. Creating Text Columns with String Concatenation

A result column can also be a string assembled from multiple parts.

In PostgreSQL, the `||` operator concatenates two strings:

```sql
SELECT product_name || ' - ID ' || item_id::TEXT AS product_label
FROM lesson_line_items
ORDER BY item_id;
```

Example output:

```text
Bút bi - ID 1
Sổ tay - ID 2
Tẩy - ID 3
Bìa hồ sơ - ID 4
```

Notice `item_id` is an integer. In the example, `item_id::TEXT` converts it to text before concatenating. Some DBMSs implicitly cast numbers to strings, but explicit casting avoids relying on implicit conversion rules.

### Combining String Functions

`TRIM` strips leading/trailing whitespace per DBMS rules; `UPPER` converts to uppercase; `LOWER` converts to lowercase.

```sql
SELECT item_id,
       UPPER(product_name) AS uppercase_name,
       LOWER(product_name) AS lowercase_name,
       '[' || TRIM(product_name) || ']' AS bracketed_name
FROM lesson_line_items
ORDER BY item_id;
```

Casing results can depend on locale/collation and the DBMS's Unicode handling. With Vietnamese names, do not assume Unicode behavior is identical across every environment.

### Concatenating Strings Containing `NULL`

In PostgreSQL, the `||` operator returns `NULL` if either operand is `NULL`:

```sql
SELECT 'Note: ' || NULL::TEXT AS result_with_null;
```

To replace `NULL` with a default label, use `COALESCE`:

```sql
SELECT item_id,
       'Note: ' ||
       COALESCE(NULLIF(TRIM(note), ''), 'None')
           AS note_label
FROM lesson_line_items
ORDER BY item_id;
```

Explanation:

1. `TRIM(note)` removes leading/trailing whitespace.
2. `NULLIF(..., '')` turns an empty string into `NULL`.
3. `COALESCE(..., 'None')` supplies a default label if the value is `NULL`.
4. `||` joins the label into the result string.

`NULLIF` and `COALESCE` here **only affect the output expression**; they do not modify the `note` column in the table.

Some other DBMSs use `CONCAT`, `+`, or different concatenation rules. PostgreSQL also has a `CONCAT` function, though its handling of `NULL` differs from `||`; choose according to the desired behavior.

## 7. Creating Boolean Columns with Comparisons

Expressions in `SELECT` can return true/false results. PostgreSQL example:

```sql
SELECT item_id,
       product_name,
       quantity,
       quantity > 0      AS has_quantity,
       discount_rate > 0 AS has_discount
FROM lesson_line_items
ORDER BY item_id;
```

| Product | `quantity` | `has_quantity` | `has_discount` |
| --- | ---: | --- | --- |
| Bút bi | 4 | true | true |
| Sổ tay | 2 | true | false |
| Tẩy | 0 | false | true |
| Bìa hồ sơ | 3 | true | true |

These columns express simple rules without mutating source data. PostgreSQL has a dedicated `BOOLEAN` type; some DBMSs represent comparison results as numeric types or another representation.

### Logical Results When `NULL` Is Present

An expression like `note = 'Hàng mới'` evaluates to **UNKNOWN** when `note` is `NULL`:

```sql
SELECT item_id,
       note,
       note = 'Hàng mới' AS is_new_note,
       note IS NULL      AS note_missing
FROM lesson_line_items
ORDER BY item_id;
```

In PostgreSQL, `UNKNOWN` is displayed as `NULL` in a boolean column. To check for missing values, use `IS NULL` or `IS NOT NULL`; do not use `= NULL`.

Do not automatically turn every `NULL` boolean result into `FALSE` when the two states carry distinct business meanings.

## 8. Using `CASE` to Create Conditional Columns

A simple arithmetic expression is not enough to express every business rule. A `CASE` expression selects a value based on conditions:

```sql
SELECT item_id,
       product_name,
       quantity,
       CASE
           WHEN quantity = 0 THEN 'Out of stock'
           WHEN quantity < 3 THEN 'Low quantity'
           ELSE 'Sufficient quantity'
       END AS quantity_status
FROM lesson_line_items
ORDER BY item_id;
```

Result:

| Product | Quantity | `quantity_status` |
| --- | ---: | --- |
| Bút bi | 4 | Sufficient quantity |
| Sổ tay | 2 | Low quantity |
| Tẩy | 0 | Out of stock |
| Bìa hồ sơ | 3 | Sufficient quantity |

General syntax:

```sql
CASE
    WHEN condition_1 THEN result_1
    WHEN condition_2 THEN result_2
    ELSE default_result
END
```

Branches are evaluated in the logical order of `CASE`; the first matching branch determines the result value. If no branch matches and no `ELSE` is written, the result is `NULL`.

The `THEN`/`ELSE` results must have compatible types according to the DBMS's type-resolution rules. In the example above, all results are text.

### Classifying Discount Tiers

```sql
SELECT product_name,
       discount_rate,
       CASE
           WHEN discount_rate = 0 THEN 'No discount'
           WHEN discount_rate < 0.15 THEN 'Small discount'
           ELSE 'Large discount'
       END AS discount_group
FROM lesson_line_items
ORDER BY item_id;
```

The thresholds `0.15` and `0` are merely **illustrative rules**. When building real reports, confirm rate classification rules with the business stakeholder.

### Combining `CASE` with Calculations

```sql
SELECT item_id,
       CASE
           WHEN quantity = 0 THEN 0::NUMERIC
           ELSE unit_price * quantity * (1 - discount_rate)
       END AS calculated_amount
FROM lesson_line_items;
```

Here `CASE` returns a **numeric value**, not a string label. The example enforces a dedicated rule for zero-quantity rows; in the sample data, multiplying by `quantity = 0` already yields 0. What matters is that `CASE` expresses business branching logic clearly when needed.

Do not rely on `CASE` to mask every error in expressions with invalid constants: the optimizer may evaluate certain constant expressions before choosing a branch. For division, guard the divisor or validate conditions appropriately.

## 9. Creating Date Columns and Using Functions

Date values can also be used inside expressions.

In PostgreSQL, adding an integer to a `DATE` shifts it by that many days:

```sql
SELECT item_id,
       order_date,
       order_date + 7 AS review_date
FROM lesson_line_items
ORDER BY item_id;
```

| `item_id` | `order_date` | `review_date` |
| ---: | --- | --- |
| 1 | 2026-01-15 | 2026-01-22 |
| 2 | 2026-01-16 | 2026-01-23 |
| 3 | 2026-01-17 | 2026-01-24 |
| 4 | 2026-01-18 | 2026-01-25 |

`review_date` is a date computed from `order_date`; it does not automatically become a new column in the table.

### Calculating Date Differences

```sql
SELECT item_id,
       order_date,
       DATE '2026-01-31' - order_date AS days_until_end_of_month
FROM lesson_line_items
ORDER BY item_id;
```

In PostgreSQL, subtracting two `DATE` values gives the difference in days. Other DBMSs may require `DATEDIFF`, `INTERVAL`, or dialect-specific syntax; therefore, do not copy this statement verbatim to another system without checking.

### Functions as Expressions

In addition to operators, `SELECT` accepts values returned by functions. Examples:

```sql
SELECT item_id,
       LENGTH(product_name)      AS name_length,
       ROUND(unit_price, 0)      AS rounded_price,
       ABS(quantity - 3)         AS distance_from_three
FROM lesson_line_items
ORDER BY item_id;
```

- `LENGTH` counts string length according to DBMS rules.
- `ROUND` rounds a number to the desired precision.
- `ABS` takes the absolute value.

Functions can accept columns or expressions as arguments; their results can be aliased just like constants and arithmetic operations.

## 10. Naming Result Columns with `AS`

Aliases provide clearer names for expressions:

```sql
SELECT
    product_name AS display_name,
    unit_price * quantity AS gross_amount,
    ROUND(unit_price * quantity * (1 - discount_rate), 2)
        AS net_amount
FROM lesson_line_items
ORDER BY item_id;
```

The names `display_name`, `gross_amount`, and `net_amount` belong to the **query result**. Aliasing does not rename `product_name` or add columns to the table.

### Omitting `AS`

In PostgreSQL, you can write:

```sql
SELECT unit_price * quantity gross_amount
FROM lesson_line_items;
```

However, this is easy to misread in long expressions. Use `AS` to mark the boundary between the expression and its output name clearly.

### Aliases Containing Spaces or Mixed Case

You can use double-quoted identifiers in PostgreSQL:

```sql
SELECT product_name AS "Product Name",
       unit_price * quantity AS "Amount"
FROM lesson_line_items;
```

Names with spaces are supported when quoted according to DBMS rules; however, in applications and APIs, stable `snake_case` names like `product_name` and `gross_amount` are usually easier to work with.

Single quotes `'Product Name'` denote a **string value**, not standard column naming. Identifier quoting differs across DBMSs (for example, MySQL commonly uses backticks, and SQL Server also supports `[Column Name]`).

### Avoiding Duplicate Output Names

```sql
SELECT item_id AS id,
       quantity AS id
FROM lesson_line_items;
```

A DBMS may allow the statement above and produce two columns both labeled `id`, causing trouble for result readers, object mapping, and outer queries. Assign unique, meaningful aliases such as `item_id` and `ordered_quantity`.

## 11. Where in a Query Can an Alias Be Used?

An important point: an output alias in `SELECT` **does not automatically take effect in every clause of the same query block**.

PostgreSQL example:

```sql
-- Valid: ORDER BY can use result aliases
SELECT product_name,
       unit_price * quantity AS gross_amount
FROM lesson_line_items
ORDER BY gross_amount DESC, product_name;
```

Conversely:

```sql
-- Invalid in PostgreSQL:
-- WHERE cannot reference an alias just declared in SELECT
SELECT product_name,
       unit_price * quantity AS gross_amount
FROM lesson_line_items
WHERE gross_amount > 50;
```

The reason is that `WHERE` filters source rows within the same query block; `gross_amount` is the name of an output expression. The valid way is to repeat the source expression:

```sql
SELECT product_name,
       unit_price * quantity AS gross_amount
FROM lesson_line_items
WHERE unit_price * quantity > 50
ORDER BY gross_amount DESC;
```

Or put the computed column inside a **subquery block**, then use the alias as a source column of the outer block:

```sql
SELECT calculated.product_name,
       calculated.gross_amount
FROM (
    SELECT product_name,
           unit_price * quantity AS gross_amount
    FROM lesson_line_items
) AS calculated
WHERE calculated.gross_amount > 50
ORDER BY calculated.gross_amount DESC;
```

The inner block creates the `gross_amount` column. The outer block sees it as a column of the derived table `calculated`, so `WHERE calculated.gross_amount > 50` is valid.

### Using a CTE to Name Intermediate Results

```sql
WITH priced_items AS (
    SELECT item_id,
           product_name,
           unit_price * quantity AS gross_amount,
           ROUND(unit_price * quantity * (1 - discount_rate), 2)
               AS net_amount
    FROM lesson_line_items
)
SELECT product_name,
       gross_amount,
       net_amount,
       gross_amount - net_amount AS saved_amount
FROM priced_items
WHERE net_amount >= 50
ORDER BY net_amount DESC;
```

The `priced_items` CTE lets a long expression be written only once in the query logic. The names `gross_amount` and `net_amount` in the outer `SELECT` are columns exposed by the CTE. They remain query output data and are not persisted into `lesson_line_items`.

DBMSs have certain exceptions regarding aliases in `GROUP BY`, `HAVING`, or other clauses. In PostgreSQL, output aliases can be used in `ORDER BY` and certain forms of `GROUP BY`, but not in `WHERE`; avoid relying on dialect exceptions when portability matters.

## 12. Is a New Expression Computed Per Row or for the Whole Table?

Not every expression in `SELECT` operates at the same evaluation level.

### Row-Level Expressions

```sql
SELECT item_id,
       unit_price * quantity AS gross_amount
FROM lesson_line_items
ORDER BY item_id;
```

`gross_amount` is determined from the columns of **each individual row**. If the table has four rows, an unfiltered query produces four result rows.

### Aggregate Expressions

```sql
SELECT SUM(unit_price * quantity) AS total_gross_amount
FROM lesson_line_items;
```

`SUM` adds `unit_price * quantity` values across **multiple rows**; with the sample data, the total is `50 + 90 + 0 + 90 = 230`.

When using `SUM` without `GROUP BY`, the query returns a single aggregate row. You cannot arbitrarily place an unaggregated source column alongside `SUM(...)` in `SELECT` because that column is undefined for the aggregated result row.

Example grouping by date:

```sql
SELECT order_date,
       SUM(unit_price * quantity) AS daily_gross_amount
FROM lesson_line_items
GROUP BY order_date
ORDER BY order_date;
```

Each date is one group. The `daily_gross_amount` column is the result of `SUM` over rows sharing the same date, unlike a per-row calculation.

### Conditional Aggregation Inside an Expression

```sql
SELECT
    SUM(CASE
            WHEN quantity > 0 THEN unit_price * quantity
            ELSE 0::NUMERIC
        END) AS positive_quantity_total
FROM lesson_line_items;
```

`CASE` decides each row's contribution, and `SUM` totals those contributions. This demonstrates layering expressions; you still need to understand how the query groups rows before using it in reports.

## 13. Edge Cases: `NULL`, Division by Zero, and Overflow

### Expressions Containing `NULL`

In standard arithmetic expressions, if an operand is `NULL`, the result is usually `NULL`:

```sql
SELECT 10::NUMERIC + NULL::NUMERIC AS unknown_sum;
```

This is neither `10` nor `0`. `NULL` means an unknown or missing value, not the number 0.

If data policy allows substituting a missing value with 0, you can write:

```sql
SELECT item_id,
       COALESCE(unit_price, 0) * quantity AS gross_amount
FROM lesson_line_items;
```

In the practice table, `unit_price` has a `NOT NULL` constraint, so `COALESCE` here merely illustrates syntax. In other tables, substituting 0 for missing values must be justified by business semantics.

### Guarding Against Division by Zero

For example, computing the average amount per unit in a line item:

```sql
SELECT item_id,
       unit_price * quantity
           / NULLIF(quantity, 0) AS amount_per_unit
FROM lesson_line_items
ORDER BY item_id;
```

`NULLIF(quantity, 0)` returns `NULL` when `quantity = 0`; consequently, the `Tẩy` row yields `amount_per_unit = NULL` instead of raising a division-by-zero error in PostgreSQL. For rows with `quantity > 0`, the result equals unit price in the sample data.

Even though the query avoids an error, understand that a **`NULL` ratio** indicates an undefined calculation; do not assume it equals 0. You can add `CASE` for an explanatory status:

```sql
SELECT item_id,
       CASE
           WHEN quantity = 0 THEN 'Undefined'
           ELSE 'Valid'
       END AS calculation_status,
       unit_price * quantity / NULLIF(quantity, 0) AS amount_per_unit
FROM lesson_line_items;
```

### Overflow and Loss of Precision

An addition or multiplication can exceed the intermediate type's range before being assigned to the result. In PostgreSQL:

```sql
-- Risks 32-bit integer overflow error
-- SELECT 2147483647::INTEGER + 1::INTEGER;

-- Promote operand types before adding
SELECT 2147483647::BIGINT + 1::BIGINT AS safe_result;
```

Furthermore, placing `ROUND` or `CAST` at the end of an expression does not fix an operation that already overflowed or lost precision earlier. Choose types for both operands and results based on actual value ranges.

## 14. Keeping Query Results Readable and Maintainable

When building multiple columns from expressions, several guidelines help:

1. **Use meaningful aliases.** `gross_amount` is clearer than `col3`; `has_discount` is clearer than `flag`.
2. **Clarify units and ratios.** `discount_rate = 0.10` means 10% if stored as a fraction; do not write formulas as if it were 10.
3. **Use parentheses for business formulas.** `unit_price * quantity * (1 - discount_rate)` clearly expresses the discount factor.
4. **Cast before operations when needed.** `5::NUMERIC / 2` preserves the fractional part, whereas `5 / 2` performs integer division in PostgreSQL.
5. **Handle `NULL` according to data semantics.** Only use `COALESCE` when a default value is valid.
6. **Extract long expressions into CTEs when reused.** Intermediate names make formulas easier to verify and reduce duplication.
7. **Use `ORDER BY` when result order matters.** Without `ORDER BY`, row order is not guaranteed.

### Computed Columns in `SELECT` vs. Stored Columns

| Approach | Result | Source Table Data |
| --- | --- | --- |
| `SELECT unit_price * quantity AS amount` | Creates a query result column | Unchanged |
| `SELECT ... FROM (SELECT ...) AS x` | Lets the outer query use intermediate result columns | Unchanged |
| `WITH x AS (...) SELECT ... FROM x` | Names intermediate results within one SQL statement | Unchanged |
| `CREATE VIEW ...` | Stores query definition for reuse; specific behavior depends on DBMS | Does not automatically mean physical storage of each result value |
| `ALTER TABLE ... ADD ...` or generated columns | Alters table structure per DBMS syntax and capabilities | Modifies schema, requires separate management |

Within the scope of this lesson, we **only create query result columns**, without altering schemas or persisting computed values long-term.

### Performance Note

The database typically must evaluate expressions for the returned rows. At large scale, complex functions and repeated computations can consume resources. Expressions on columns inside `WHERE` can also affect index usage, depending on the DBMS and existing indexes.

However, do not omit expressions out of vague concern. Design the semantics clearly first, then inspect the query plan and performance on realistic data when needed.

## 15. Syntax Differences Across DBMSs

| Topic | PostgreSQL | Common Differences |
| --- | --- | --- |
| `SELECT` without `FROM` | Supports `SELECT 2 + 3` | Some older Oracle versions require `FROM DUAL` |
| String concatenation | `a || b` | SQL Server commonly uses `+` or `CONCAT`; MySQL has `CONCAT` and `||` semantics depend on configuration |
| Type casting | `value::NUMERIC` or `CAST(value AS NUMERIC)` | `CAST` is generally more portable; target type names and limits vary |
| Boolean in `SELECT` | `quantity > 0 AS has_quantity` | DBMSs without a matching boolean type or direct conditional output in `SELECT` may need `CASE` |
| Date + days | `order_date + 7` | Other DBMSs may use `DATEADD`, `INTERVAL`, or dedicated functions |
| Rounding function | `ROUND(numeric, 2)` | Argument types, rounding rules, and return types can differ |
| Aliases with spaces | `AS "Amount"` | MySQL commonly uses backticks; SQL Server also supports square brackets |
| `NULL` in concatenation | `a || NULL` usually returns `NULL` | `CONCAT` and other DBMSs may handle `NULL` differently |

If you are working on a specific DBMS, keep the **meaning of the calculation** intact and adapt the syntax to that system; do not assume every PostgreSQL example runs verbatim elsewhere.

## 16. Practice Exercises

The exercises below use the **temporary table `lesson_line_items`** created in section 2 on PostgreSQL. Try writing the `SELECT` statement before checking the hints.

### Exercise 1. Add Two Constant Columns

Write a query returning `item_id`, `product_name`, and two result columns:

- `data_source` always having the value `'practice'`.
- `report_version` always having the numeric value `1`.

Sort by `item_id` ascending.

### Exercise 2. Compute Net Amount After Discount

Return `product_name`, `gross_amount`, and `net_amount`:

- `gross_amount = unit_price * quantity`;
- `net_amount = gross_amount * (1 - discount_rate)`;
- Round `net_amount` to two decimal places.

You can write the full formula directly in `SELECT`.

### Exercise 3. Build a Product Display Label

Return `product_name` and `product_label` matching the format:

```text
Bút bi (ID: 1)
Sổ tay (ID: 2)
```

Use the string concatenation operator and cast `item_id` to text.

### Exercise 4. Classify Quantity

Return `product_name` and `quantity_status` according to the rules:

- `quantity = 0`: `'Out of stock'`;
- `quantity < 3` and greater than 0: `'Low'`;
- All others: `'Sufficient'`.

Use `CASE`.

### Exercise 5. Filter by a Computed Column

Filter products with `net_amount >= 70`, sorted by `net_amount` descending. Do this in two ways: repeating the expression in `WHERE`, and using a `priced_items` CTE.

### Exercise 6. Compute a Review Date

Return `product_name`, `order_date`, and `review_date` equal to `order_date + 14`. Explain why `review_date` does not exist in the table structure.

### Exercise 7. Distinguish `NULL` from Empty Strings

Create a `note_display` column:

- When `note` is `NULL` or contains only an empty string / whitespace, display `'No note'`.
- Otherwise preserve the trimmed content.

Use `TRIM`, `NULLIF`, and `COALESCE`.

### Exercise 8. Aggregate Expressions

Compute `SUM(unit_price * quantity)` and `SUM(ROUND(unit_price * quantity * (1 - discount_rate), 2))` across the whole table. Describe the difference between per-row evaluation and aggregation.

## 17. Answer Hints

**Exercise 1:**

```sql
SELECT item_id,
       product_name,
       'practice' AS data_source,
       1 AS report_version
FROM lesson_line_items
ORDER BY item_id;
```

**Exercise 2:**

```sql
SELECT product_name,
       unit_price * quantity AS gross_amount,
       ROUND(unit_price * quantity * (1 - discount_rate), 2)
           AS net_amount
FROM lesson_line_items
ORDER BY item_id;
```

The `net_amount` values are `45.00`, `90.00`, `0.00`, `72.00` in `item_id` order.

**Exercise 3:**

```sql
SELECT product_name,
       product_name || ' (ID: ' || item_id::TEXT || ')'
           AS product_label
FROM lesson_line_items
ORDER BY item_id;
```

**Exercise 4:**

```sql
SELECT product_name,
       CASE
           WHEN quantity = 0 THEN 'Out of stock'
           WHEN quantity < 3 THEN 'Low'
           ELSE 'Sufficient'
       END AS quantity_status
FROM lesson_line_items
ORDER BY item_id;
```

**Exercise 5, repeating the expression:**

```sql
SELECT product_name,
       ROUND(unit_price * quantity * (1 - discount_rate), 2)
           AS net_amount
FROM lesson_line_items
WHERE ROUND(unit_price * quantity * (1 - discount_rate), 2) >= 70
ORDER BY net_amount DESC;
```

**Exercise 5, using a CTE:**

```sql
WITH priced_items AS (
    SELECT product_name,
           ROUND(unit_price * quantity * (1 - discount_rate), 2)
               AS net_amount
    FROM lesson_line_items
)
SELECT product_name, net_amount
FROM priced_items
WHERE net_amount >= 70
ORDER BY net_amount DESC;
```

The two qualifying products are `Sổ tay` (`90.00`) and `Bìa hồ sơ` (`72.00`).

**Exercise 6:**

```sql
SELECT product_name,
       order_date,
       order_date + 14 AS review_date
FROM lesson_line_items
ORDER BY item_id;
```

`review_date` is a **computed result column** in `SELECT`, not a column added to the table.

**Exercise 7:**

```sql
SELECT item_id,
       COALESCE(
           NULLIF(TRIM(note), ''),
           'No note'
       ) AS note_display
FROM lesson_line_items
ORDER BY item_id;
```

**Exercise 8:**

```sql
SELECT SUM(unit_price * quantity) AS total_gross_amount,
       SUM(
           ROUND(unit_price * quantity * (1 - discount_rate), 2)
       ) AS total_net_amount
FROM lesson_line_items;
```

Result on the sample data: `total_gross_amount = 230.00`, `total_net_amount = 207.00`. The multiplication expression is evaluated per row; `SUM` totals those values across all matching rows. When calculations span multiple rows and require rounding, distinguish between "round each row then sum" and "sum first then round", as the two approaches can yield different results.

Whenever you read a `SELECT` statement, ask: **which columns come directly from a table, which use constants, which are computed from expressions, what data type does each expression produce, and in what scope can a result alias be used?** Answering these five questions lets you craft meaningful result columns while keeping your source data intact.
