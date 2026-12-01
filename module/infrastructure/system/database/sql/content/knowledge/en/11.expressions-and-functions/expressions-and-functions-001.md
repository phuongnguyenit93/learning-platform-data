# Arithmetic Expressions and Data Type Effects in SQL

In SQL, arithmetic expressions appear everywhere: calculating a line item total, computing discount rates, converting units, calculating averages, splitting product quantities into batches, or generating revenue reports. An operation as simple-looking as `5 / 2` can produce **different results depending on the data types of the operands and the database management system (DBMS)**.

This lesson explains how SQL handles **addition, subtraction, multiplication, division, remainder (modulo), operator precedence, NULL, rounding, numeric limits, and type conversion**, while guiding how to choose data types for currency, quantities, and statistical metrics. The primary practical examples target **PostgreSQL**; the comparison section at the end highlights notable differences in MySQL, SQL Server, and SQLite.

> Overarching rule: **inspect both the input data types and the result data type**. Looking only at the numeric digits in a SQL statement is not enough to infer how the DBMS will perform the calculation.

## 1. What Is an Arithmetic Expression?

An **expression** is a combination of values, columns, operators, or functions that the DBMS can evaluate to produce a value. For example:

```sql
SELECT
    10 + 3 AS addition,
    10 - 3 AS subtraction,
    10 * 3 AS multiplication,
    10 / 3 AS division,
    10 % 3 AS remainder;
```

In **PostgreSQL**, the example results are:

| Expression | Value | Meaning |
|---|---:|---|
| `10 + 3` | 13 | Addition |
| `10 - 3` | 7 | Subtraction |
| `10 * 3` | 30 | Multiplication |
| `10 / 3` | 3 | **Integer division** yielding the integer quotient |
| `10 % 3` | 1 | Remainder |

The symbols `+`, `-`, `*`, and `/` are common across many DBMSs. For the remainder operation, PostgreSQL supports `%` and the `MOD` function; some other DBMSs have their own syntax or rules.

Expressions can be used in many places within a query:

```sql
SELECT
    product_id,
    quantity,
    unit_price,
    quantity * unit_price AS line_total
FROM order_items
WHERE quantity * unit_price >= 100000
ORDER BY line_total DESC;
```

The query above **assumes the existence of a table** `order_items(product_id, quantity, unit_price)`. It computes `line_total` in `SELECT`, uses the same calculation to filter in `WHERE`, and then sorts by the alias in `ORDER BY`.

When the data types are numeric, arithmetic operators generally produce numeric results. However, numeric types fall into several categories with **different magnitudes, precisions, and conversion rules**.

## 2. Numeric Type Categories That Affect Calculations

DBMSs use slightly different type names, but generally fall into three main categories:

| Category | Examples in PostgreSQL | Characteristics | Best Suited For |
|---|---|---|---|
| **Integers** | `SMALLINT`, `INTEGER`/`INT`, `BIGINT` | No fractional part; fixed range limits | Quantities, sequence numbers, counts |
| **Exact decimals** | `NUMERIC(p, s)`, `DECIMAL(p, s)` | Stores decimal numbers with defined precision; useful when controlled decimal arithmetic is required | Currency, taxes, rates, business metrics |
| **Approximate floating-point numbers** | `REAL`, `DOUBLE PRECISION` | Approximate binary representation, wide range, but cannot represent every decimal fraction exactly | Measurements, scientific data, values accepting rounding error |

### 2.1. Integers Are Not Floating-Point Numbers with a Hidden “.0”

In PostgreSQL, `5` and `2` are usually inferred as integers. Therefore:

```sql
SELECT
    5 / 2 AS integer_division,
    5.0 / 2 AS decimal_division,
    CAST(5 AS NUMERIC) / 2 AS explicit_decimal_division;
```

The corresponding results are **2**, **2.5**, **2.5**. Changing **one operand** to `NUMERIC` changes the division operation used.

You cannot assume every DBMS returns the same result for `5 / 2`; the DBMS comparison section at the end of this lesson contrasts them.

### 2.2. Exact Numbers vs. Approximate Numbers

PostgreSQL example:

```sql
SELECT
    0.1::NUMERIC + 0.2::NUMERIC AS exact_decimal_sum,
    0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
        AS approximate_binary_sum;
```

In `NUMERIC` representation, the decimal addition `0.1 + 0.2` yields the exact decimal value `0.3` at the active precision. In binary `DOUBLE PRECISION` representation, the values `0.1` and `0.2` **cannot be represented with absolute exactness**, so the result may carry a tiny error depending on how it is displayed.

For comparisons requiring absolute exactness, you should not use `DOUBLE PRECISION` and expect separately computed values to be bit-for-bit equal. For scientific measurements, differences are usually evaluated within an **acceptable tolerance** rather than forcing two floating-point values to be strictly equal.

### 2.3. Data Types Are Part of Business Design

All represent the number `100`, yet:

- `quantity INTEGER` means **100 units**, with no fractional part.
- `weight_kg NUMERIC(12, 3)` means **100.000 kg**, preserving three digits after the decimal point by design.
- `unit_price NUMERIC(12, 2)` means **100.00 currency units**.
- `sensor_temperature DOUBLE PRECISION` means a measurement that may carry an approximation error.

If the wrong type is chosen, display formatting or calculations may yield results contrary to business intent even when the SQL statement executes without error.

## 3. Operator Precedence and Parentheses

Most SQL calculations follow familiar precedence rules: **multiplication/division/modulo are generally evaluated before addition/subtraction**; operators of the same precedence are evaluated according to the DBMS's rules.

In PostgreSQL:

```sql
SELECT
    2 + 3 * 4 AS without_parentheses,
    (2 + 3) * 4 AS with_parentheses;
```

The results are `14` and `20`.

An order amount calculation example:

```sql
SELECT
    3 * 120000 - 20000 AS correct_amount,
    3 * (120000 - 20000) AS different_amount;
```

- `3 * 120000 - 20000` = **340000**, because 20000 is discounted from the **entire order**.
- `3 * (120000 - 20000)` = **300000**, because 20000 is discounted from **each product** before multiplying by quantity.

Both expressions are valid, but they have completely different meanings. Parentheses are not merely for formatting: they define **how operations are grouped**.

### 3.1. Unary Minus and Negative Numbers

In PostgreSQL, `-` also acts as a unary negation operator:

```sql
SELECT
    -5 AS negative_number,
    -(-5) AS positive_number,
    10 + (-3) AS add_negative,
    10 - (-3) AS subtract_negative;
```

The results are `-5`, `5`, `7`, and `13` respectively.

For complex expressions involving exponentiation, division, data types, or DBMS-specific operators, **use explicit parentheses** instead of relying on memorizing every precedence level.

### 3.2. Why Formatting Also Helps Verify Intent

```sql
SELECT
    order_id,
    quantity * unit_price
        - COALESCE(discount_amount, 0) AS net_amount
FROM order_items;
```

If the business requires a **percentage discount rate** rather than a direct discount amount, the expression changes:

```sql
SELECT
    order_id,
    quantity * unit_price
        * (1 - COALESCE(discount_percent, 0) / 100.0)
        AS net_amount
FROM order_items;
```

Here `100.0` is chosen intentionally so the division does not fall back to integer division in PostgreSQL. Both the column name and the placement of parentheses help readers recognize the pricing rule.

## 4. Integer Division Is a Common Source of Bugs

In PostgreSQL, two integer operands perform integer division:

```sql
SELECT
    7 / 2 AS positive_quotient,
    -7 / 2 AS negative_quotient,
    7 / -2 AS negative_divisor;
```

The corresponding results are `3`, `-3`, `-3`: the fractional part is truncated **toward zero**, not always rounded down toward negative infinity.

The difference between integer division and flooring becomes clear with negative numbers:

| Operation | PostgreSQL Result |
|---|---:|
| `7 / 2` (integer) | 3 |
| `-7 / 2` (integer) | -3 |
| `FLOOR(-7.0 / 2)` | -4 |
| `CEIL(-7.0 / 2)` | -3 |

`FLOOR` and `CEIL` operate on a numeric value with a fractional part; they are not synonymous with integer division for all negative numbers.

### 4.1. Cast **Before** Dividing

To preserve the fractional part, cast at least one operand before the division:

```sql
SELECT
    CAST(7 AS NUMERIC) / 2 AS ratio_a,
    7::NUMERIC / 2 AS ratio_b,
    7 / 2.0 AS ratio_c;
```

In PostgreSQL, all three evaluate to the numeric value `3.5`. The `::NUMERIC` notation is PostgreSQL-specific casting syntax; `CAST(... AS NUMERIC)` is standard SQL syntax.

**Placing the cast after the division is too late:**

```sql
SELECT
    CAST(7 / 2 AS NUMERIC) AS cast_after_division,
    CAST(7 AS NUMERIC) / 2 AS cast_before_division;
```

- `CAST(7 / 2 AS NUMERIC)`: integer division already produced `3`, and only then is `3` converted to `NUMERIC`.
- `CAST(7 AS NUMERIC) / 2`: `7` is converted to `NUMERIC` first, so the division yields `3.5`.

This is a frequent mistake when calculating **completion rates, conversion rates, averages, or percentages**.

### 4.2. Percentage Example

Suppose `successful_requests = 83` and `total_requests = 200`:

```sql
SELECT
    83 / 200 * 100 AS wrong_percent,
    83::NUMERIC / 200 * 100 AS correct_percent,
    100.0 * 83 / 200 AS also_correct;
```

In PostgreSQL:

- `83 / 200 * 100` = **0**, because `83 / 200` undergoes integer division to `0` before multiplying by `100`.
- The other two expressions evaluate to **41.5**.

A reusable formula:

```sql
SELECT
    successful_requests,
    total_requests,
    100.0 * successful_requests
        / NULLIF(total_requests, 0) AS success_percent
FROM request_statistics;
```

The table `request_statistics` is assumed to contain the columns shown above. `NULLIF(total_requests, 0)` prevents division-by-zero errors by turning a zero denominator into `NULL`. When the denominator is 0, the rate result is `NULL`, representing **undefined** rather than defaulting to 0%.

## 5. NUMERIC/DECIMAL Types: Precision and Scale

In PostgreSQL, `NUMERIC(p, s)` or `DECIMAL(p, s)` declares:

- **Precision (`p`):** the total count of significant decimal digits allowed to be stored.
- **Scale (`s`):** the count of digits retained after the decimal point as declared.

Example:

```sql
CREATE TABLE lesson137_prices (
    product_id INTEGER PRIMARY KEY,
    unit_price NUMERIC(10, 2) NOT NULL,
    quantity INTEGER NOT NULL,
    discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0
);
```

`NUMERIC(10, 2)` holds up to **10 digits total**, with **2 digits after the decimal point**; for ordinary finite values, the integer part can hold up to 8 digits. `NUMERIC(5, 2)` is suitable for representing percentages like 12.50 or 100.00, though if used for actual discount percentages, you should also add a `CHECK (discount_percent BETWEEN 0 AND 100)` constraint if required by business rules.

### 5.1. Values Are Rounded to Scale on Storage

In PostgreSQL, casting or writing a value with more decimal digits into `NUMERIC(10,2)` **rounds it to 2 decimal places** before checking whether it fits within the precision.

Executable example:

```sql
SELECT
    CAST(12.345 AS NUMERIC(10, 2)) AS rounded_for_scale,
    CAST(12.344 AS NUMERIC(10, 2)) AS another_rounded_value;
```

The corresponding values are **12.35** and **12.34** according to PostgreSQL `NUMERIC` rounding rules.

A crucial point: **the column's scale affects the stored value**, but **it does not mean every expression involving that column will retain only two digits after the decimal point**.

```sql
SELECT
    12.35::NUMERIC(10, 2) / 3 AS division_result,
    ROUND(12.35::NUMERIC(10, 2) / 3, 2) AS rounded_result;
```

`NUMERIC` division can produce many decimal digits; `ROUND(..., 2)` explicitly rounds the result for display or business use.

### 5.2. When a Value Exceeds the Declared Range

An integer can exceed the bounds of `INTEGER`; a decimal value can exceed `NUMERIC(p,s)`. PostgreSQL raises an error instead of silently expanding the column type to store an invalid value.

Example demonstrating column type limits:

```sql
-- The value 123456789.12 has 9 integer digits;
-- it cannot fit in NUMERIC(10,2), which holds at most 8 integer digits.
SELECT CAST(123456789.12 AS NUMERIC(10, 2));
```

The snippet above **intentionally triggers a numeric overflow error**, so run it separately only when you want to observe the error message. If larger values are needed, choose an appropriate precision during design rather than relying on implicit casts to bypass limits.

### 5.3. Currency: Consider When Rounding Happens

Suppose an order has 3 items, where the exact unit price allows more than two decimal digits or where tax and discounts apply:

- Rounding the **unit price before multiplying** can differ from rounding the **total after multiplying**.
- Rounding **each line item then summing** can differ from rounding the **grand total**.
- You must define the minimum currency unit, rounding policy, and discrepancy allocation rules according to business requirements.

PostgreSQL example:

```sql
SELECT
    3 * ROUND(1.005::NUMERIC, 2) AS rounded_unit_first,
    ROUND(3 * 1.005::NUMERIC, 2) AS rounded_total_last;
```

Here:

- Rounding each unit price first: `1.005` becomes `1.01`; multiplying by 3 yields **3.03**.
- Multiplying first: `3 * 1.005 = 3.015`; rounding to two digits yields **3.02**.

Both approaches can be appropriate in their own contexts, but **they cannot be swapped while preserving the exact same monetary total**. The rounding rule must come from specific accounting/billing requirements, not an arbitrary developer choice.

## 6. ROUND, TRUNC, FLOOR, CEIL: Ways to Modify Numeric Values

Common functions in PostgreSQL:

| Function | Primary Meaning | Example | Result |
|---|---|---|---|
| `ROUND(x, n)` | Rounds to `n` decimal places (for `NUMERIC`) | `ROUND(12.345::NUMERIC, 2)` | 12.35 |
| `TRUNC(x, n)` | Truncates after `n` decimal places without rounding | `TRUNC(12.345::NUMERIC, 2)` | 12.34 |
| `FLOOR(x)` | Largest integer not greater than `x` | `FLOOR(-2.3)` | -3 |
| `CEIL(x)` / `CEILING(x)` | Smallest integer not less than `x` | `CEIL(-2.3)` | -2 |
| `ABS(x)` | Absolute value | `ABS(-25)` | 25 |

Runnable PostgreSQL example:

```sql
SELECT
    ROUND(123.456::NUMERIC, 2) AS round_two_digits,
    TRUNC(123.456::NUMERIC, 2) AS trunc_two_digits,
    FLOOR(-2.3::NUMERIC) AS floor_negative,
    CEIL(-2.3::NUMERIC) AS ceil_negative,
    ABS(-25) AS absolute_value;
```

Several notes:

1. In PostgreSQL, the **`ROUND(value, digits)`** form is defined for `NUMERIC`. If the input is `DOUBLE PRECISION` and you need to pass a digit count, you may have to `CAST(... AS NUMERIC)`; do not assume all overloads exist.
2. `ROUND` and `TRUNC` differ, especially when the discarded digit is ≥ 5.
3. `FLOOR(-2.3) = -3`, whereas integer division `-7 / 2 = -3` in PostgreSQL; for other negative inputs, the rounding behavior of these two mechanisms should not be treated as the same operation.
4. Rules for handling exact midpoint values like `2.5` and `-2.5` can differ between `NUMERIC` and floating-point types. PostgreSQL typically rounds `NUMERIC` midpoints **away from zero**, whereas floating-point rounding depends on the underlying platform rules, commonly "ties to even". Do not infer a universal rule from one type to another.

### 6.1. Rounding in SELECT Differs from Rounding on Storage

```sql
SELECT ROUND(unit_price * quantity, 2) AS display_total
FROM lesson137_prices;
```

This rounds **the value returned by the query**. It does not update the stored value in the `unit_price` column. Conversely, when a result is `INSERT`ed into a `NUMERIC(p,2)` column, the DBMS may coerce the scale to match the storage column's type.

## 7. Remainder, Divisibility, and Sign Rules

Modulo/remainder helps group items cyclically, determine even/odd parity, bucket data into batches, or check leftovers during packaging.

In PostgreSQL:

```sql
SELECT
    10 % 3 AS remainder_operator,
    MOD(10, 3) AS remainder_function,
    10 % 2 AS even_check,
    11 % 2 AS odd_check;
```

The corresponding results are `1`, `1`, `0`, `1`.

Application to checking even/odd numbers:

```sql
SELECT
    number_value,
    CASE
        WHEN number_value % 2 = 0 THEN 'Even'
        ELSE 'Odd'
    END AS parity
FROM (
    VALUES (2), (5), (8), (11)
) AS numbers(number_value);
```

With negative numbers, **the remainder is not non-negative across all DBMSs**. PostgreSQL example results:

```sql
SELECT
    -10 % 3 AS negative_dividend,
    10 % -3 AS negative_divisor;
```

The results are `-1` and `1`. This reflects a remainder rule tied to integer division; if business logic requires a result in `[0, n)` for `n > 0` (for example, wrapping array indices), you can normalize it:

```sql
SELECT MOD(MOD(-10, 3) + 3, 3) AS nonnegative_modulo;
```

The result is `2` in PostgreSQL. The add-and-modulo-again technique is useful for positive `n`; do not apply it blindly for a `0` divisor or inputs with different properties.

## 8. NULL and Arithmetic Operations

`NULL` generally means **unknown or not applicable**. In standard arithmetic expressions, if one operand is `NULL`, the result is also `NULL`:

```sql
SELECT
    100 + NULL AS addition_with_null,
    100 * NULL AS multiplication_with_null,
    100 / NULL AS division_with_null;
```

This is not a division-by-zero error: `NULL` is an **unknown** value, distinct from the number `0`.

### 8.1. Use COALESCE Only When NULL Has a Clear Fallback Meaning

Suppose `discount_amount` is a discount amount and the business convention is **no discount entered means no discount**:

```sql
SELECT
    quantity * unit_price
        - COALESCE(discount_amount, 0) AS payable_amount
FROM order_items;
```

`COALESCE(discount_amount, 0)` returns the discount amount if present, or `0` if `NULL`.

However, if `NULL` means "discount level not yet approved," replacing it with 0 can cause reports to misinterpret the data. In that case, keeping the `NULL` result, adding a status column, or handling it in the business layer is more appropriate.

### 8.2. Division by Zero: Use NULLIF When the Denominator Can Be 0

In PostgreSQL, standard numeric division by `0` raises an error:

```sql
-- Intentionally triggers an error; run separately only to observe.
SELECT 100 / 0;
```

If the denominator can be zero, use `NULLIF`:

```sql
SELECT
    100::NUMERIC / NULLIF(0, 0) AS safe_ratio,
    100::NUMERIC / NULLIF(4, 0) AS valid_ratio;
```

`NULLIF(0,0)` becomes `NULL`, so `safe_ratio` returns `NULL`; `NULLIF(4,0)` stays `4`, so `valid_ratio` = `25`.

Do not automatically treat a ratio with a `0` denominator as `0%`; mathematically, that ratio is **undefined**. If the UI wants to display "N/A", SQL can return `NULL` and the application can format it. If a reporting rule strictly requires converting it to 0, make that explicit:

```sql
SELECT
    COALESCE(100::NUMERIC / NULLIF(0, 0), 0) AS fallback_zero;
```

The result is 0, but **due to a fallback rule**, not as the result of a valid division.

## 9. Numeric Overflow and Data Type Width

The `SMALLINT`, `INTEGER`, and `BIGINT` types have **range limits**. In PostgreSQL, typical ranges are:

| Type | Integer Range |
|---|---|
| `SMALLINT` | -32,768 to 32,767 |
| `INTEGER` | -2,147,483,648 to 2,147,483,647 |
| `BIGINT` | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |
| `NUMERIC` | Can represent exact values with much wider range/precision, though still subject to implementation and column declaration limits |

The following expression overflows the range of `INTEGER` in PostgreSQL:

```sql
-- Intentionally triggers an integer out-of-range error.
SELECT 2000000000::INTEGER * 2::INTEGER;
```

To compute this value, promote at least one operand to a sufficiently large type **before multiplying**:

```sql
SELECT
    2000000000::BIGINT * 2 AS bigint_result,
    2000000000::NUMERIC * 2 AS numeric_result;
```

Both have the mathematical value **4000000000**.

**Do not cast after the operation has already overflowed:**

```sql
-- Does not fix the error if INTEGER multiplication executes first.
SELECT CAST(2000000000::INTEGER * 2::INTEGER AS BIGINT);
```

This follows the same principle as integer division: **convert types before any operation that risks data loss or overflow**.

### 9.1. The Result Type of SUM Can Differ from the Input Column Type

PostgreSQL has type promotion rules for aggregate functions. Common examples:

- `SUM` on `INTEGER` returns `BIGINT`.
- `SUM` on `BIGINT` returns `NUMERIC`.
- `SUM` on `NUMERIC` returns `NUMERIC`.
- `AVG` on `INTEGER` usually returns `NUMERIC` to preserve the fractional part.

Verify with PostgreSQL:

```sql
SELECT
    PG_TYPEOF(SUM(quantity)) AS sum_quantity_type,
    PG_TYPEOF(AVG(quantity)) AS avg_quantity_type
FROM lesson137_prices;
```

With column `quantity INTEGER`, the two result types are `bigint` and `numeric`. However, this does not guarantee that **every expression nested inside `SUM` avoids overflow**. For example, `SUM(quantity * unit_price)` is evaluated using the types of **each multiplication** before aggregation; choose column types and pre-multiplication casts carefully if the range might be insufficient.

## 10. Arithmetic Expressions in Reporting: Aggregates and Input Types

Let's create practice data in PostgreSQL:

```sql
INSERT INTO lesson137_prices (
    product_id,
    unit_price,
    quantity,
    discount_percent
)
VALUES
    (1, 125000.50, 2, 10.00),
    (2, 49999.99, 3, 0.00),
    (3, 10000.00, 0, 5.00),
    (4, 79900.00, 1, 12.50);
```

The sample table contains decimal unit prices, integer quantities, and percentage discount rates.

### 10.1. Calculating Line Totals

```sql
SELECT
    product_id,
    quantity,
    unit_price,
    quantity * unit_price AS gross_amount,
    ROUND(
        quantity * unit_price
            * (1 - discount_percent / 100.0),
        2
    ) AS net_amount
FROM lesson137_prices
ORDER BY product_id;
```

Meaning:

1. `quantity * unit_price` is the pre-discount amount.
2. `discount_percent / 100.0` converts percentage to a ratio.
3. `1 - ratio` is the fraction the customer pays.
4. `ROUND(..., 2)` applies the two-decimal-place rounding rule to the expression result in this example.

In production implementations, clearly specify **rounding order**, **whether tax applies before or after discounts**, multi-tier discount handling, and **currency units**. SQL cannot automatically determine the right accounting rules for every business.

### 10.2. Calculating Totals and Averages

```sql
SELECT
    COUNT(*) AS line_count,
    SUM(quantity) AS total_quantity,
    SUM(quantity * unit_price) AS gross_total,
    AVG(unit_price) AS average_unit_price
FROM lesson137_prices;
```

Here:

- `COUNT(*)` counts rows, including rows with quantity 0.
- `SUM(quantity)` sums quantities.
- `SUM(quantity * unit_price)` sums the gross amount of each row.
- `AVG(unit_price)` is the **average unit price across rows**, not the average selling price **per item**.

To calculate the **quantity-weighted average unit price**, the expression is:

```sql
SELECT
    SUM(quantity * unit_price)
        / NULLIF(SUM(quantity), 0) AS weighted_average_price
FROM lesson137_prices;
```

The denominator is **total quantity**, not row count. Because `unit_price` is `NUMERIC`, the numerator `SUM(quantity * unit_price)` has an appropriate decimal type in PostgreSQL; `NULLIF` prevents division by zero if total quantity is 0.

### 10.3. Counting the Percentage of Rows Matching a Condition

Suppose you want the percentage of rows with quantity greater than 0:

```sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(*) FILTER (WHERE quantity > 0) AS positive_quantity_rows,
    100.0 * COUNT(*) FILTER (WHERE quantity > 0)
        / NULLIF(COUNT(*), 0) AS positive_percentage
FROM lesson137_prices;
```

`FILTER (WHERE ...)` is PostgreSQL syntax and supported by systems with SQL aggregate filter support. With the 4 sample rows, there are **3 rows with positive quantity**, so `positive_percentage` is **75**. If the DBMS does not support `FILTER`, you can sum a `CASE` expression:

```sql
SELECT
    100.0 * SUM(
        CASE WHEN quantity > 0 THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(*), 0) AS positive_percentage
FROM lesson137_prices;
```

The key in both queries is **multiplying by 100.0 before dividing or casting to a decimal type**, avoiding integer division in DBMSs with rules like PostgreSQL.

## 11. Type Inference and CAST in Expressions

Every arithmetic operation is resolved by the DBMS using an **operator matching the operand types**. When operands have different types, the DBMS may perform an implicit cast or require an explicit cast.

PostgreSQL example:

```sql
SELECT
    PG_TYPEOF(5 / 2) AS type_of_integer_division,
    PG_TYPEOF(5.0 / 2) AS type_of_decimal_division,
    PG_TYPEOF(5::DOUBLE PRECISION / 2) AS type_of_float_division;
```

The resulting types are `integer`, `numeric`, and `double precision`, respectively.

### 11.1. CAST Helps SQL Express Intent

Example:

```sql
SELECT
    CAST(5 AS NUMERIC) / 2 AS exact_decimal_ratio,
    CAST(5 AS DOUBLE PRECISION) / 2 AS floating_ratio,
    CAST(5 AS BIGINT) * 1000000000 AS wide_integer_product;
```

- `NUMERIC` is suitable for decimal calculations requiring exactness.
- `DOUBLE PRECISION` provides approximate representation over a wide range.
- `BIGINT` is suitable for large integer multiplication, though still bounded.

There is no "always best" type: you must weigh precision, range, storage, driver compatibility, and data semantics.

### 11.2. Numeric Literals Also Affect Type Inference

In PostgreSQL, when you write:

```sql
SELECT
    5 / 2 AS integer_case,
    5 / 2.0 AS decimal_case,
    5 / 2e0 AS approximate_case;
```

`2.0` is generally inferred as `NUMERIC`, and `2e0` can also be treated as a `NUMERIC` literal by PostgreSQL under its numeric constant inference mechanism; **scientific notation does not guarantee automatic conversion to `DOUBLE PRECISION`**.

When you need to be certain approximate floating-point arithmetic is used, specify the type explicitly:

```sql
SELECT
    5 / CAST(2 AS DOUBLE PRECISION) AS explicit_float_case;
```

When exact arithmetic is required, explicitly using `NUMERIC` is also a clearer habit than relying on literal inference across multiple DBMSs.

### 11.3. Strings Containing Digits Are Not Numeric Types

The value `'100'` is a string/unknown literal depending on context. Some DBMSs may implicitly convert it to a number; others raise an error or apply their own conversion rules.

```sql
-- Explicitly state the target type when the input is actually numeric text.
SELECT CAST('100' AS NUMERIC(10, 2)) + 25 AS parsed_amount;
```

When data may be invalid (e.g., `'100abc'`, empty strings, thousands separators), you must **validate and parse according to the input format**, rather than assuming `CAST` will always succeed. In Java applications, prefer passing properly typed numeric parameters rather than concatenating user-input strings into SQL.

## 12. Common Mathematical Functions and Cross-DBMS Semantics

Beyond basic operators, SQL provides many mathematical functions. PostgreSQL example:

```sql
SELECT
    ABS(-7) AS absolute_value,
    POWER(2, 3) AS eight,
    SQRT(81::NUMERIC) AS nine,
    ROUND(12.345::NUMERIC, 2) AS rounded,
    CEIL(4.2::NUMERIC) AS ceiling_value,
    FLOOR(4.8::NUMERIC) AS floor_value,
    MOD(17, 5) AS remainder_value;
```

A few expressions to watch out for:

- `POWER(base, exponent)` computes exponentiation. Value range, result type, and behavior for negative bases or fractional exponents depend on the DBMS.
- `SQRT(x)` computes the square root, usually requiring `x >= 0` in the real domain; DBMSs may raise an error for out-of-domain inputs.
- `ABS(x)` returns absolute value, but **can still overflow** on the minimum negative value of certain signed integer types.
- `ROUND` performs rounding; midpoint rules and result types vary across DBMSs or between exact and approximate numbers.
- `MOD(a, b)` computes remainder; check for `b = 0` and negative sign behavior.

### 12.1. Do Not Assume `^` Means Exponentiation or XOR Across All DBMSs

In PostgreSQL, the `^` operator is used for **exponentiation** in numeric contexts:

```sql
SELECT 2 ^ 3 AS power_result;
```

The mathematical result is **8**. However, in **SQL Server** and **MySQL**, `^` is used for **bitwise XOR**, not PostgreSQL's exponentiation operation. When exponentiation is needed across multiple DBMSs, prefer `POWER(2, 3)` (along with each DBMS's type rules) instead of the `^` operator.

### 12.2. Special Numbers, Infinity, and NaN

Some floating-point types and some `NUMERIC` implementations support special values such as `NaN` (not a number) or infinity. How these values are passed, compared, sorted, and stored is **inconsistent across DBMSs**.

In financial data and many business fields, the safe approach is usually to **disallow** special values if they have no meaning in the domain. Enforce input validation and constraints per business rules; do not assume division-by-zero expressions will return a special value, since standard SQL division typically raises an error.

## 13. Notable Differences Between PostgreSQL, MySQL, SQL Server, and SQLite

Addition or multiplication of small integers usually yields the same value across many DBMSs. Prominent differences arise with **integer division, result type selection, rounding, and overflow**.

| Topic | PostgreSQL | MySQL | SQL Server | SQLite |
|---|---|---|---|---|
| `5 / 2` with integer literals | **2** | Usually **2.5** with `/` | **2** | **2** when both are integer |
| Dedicated integer division | `INTEGER / INTEGER` yields integer quotient | `DIV` operator, e.g., `5 DIV 2` | `INTEGER / INTEGER` yields integer quotient | `INTEGER / INTEGER` yields integer quotient |
| Exact decimal type | `NUMERIC` / `DECIMAL` | `DECIMAL` | `DECIMAL` / `NUMERIC` | No standard fixed-point decimal like the three above |
| Approximate numbers | `REAL` / `DOUBLE PRECISION` | `FLOAT` / `DOUBLE` | `real` / `float` | Typically `REAL` |
| Remainder | `%`, `MOD` | `%`, `MOD` | `%` | `%` |
| `^` operator | Exponentiation in PostgreSQL | Bitwise XOR | Bitwise XOR | Not a universal power operator |
| Common type casting | `CAST`, `::` | `CAST` | `CAST`, `CONVERT` | `CAST` |

This table summarizes common rules and does not replace version-specific documentation. Actual calculations also depend on whether real columns use `INT`, `DECIMAL`, `FLOAT`, or other specific types.

### 13.1. PostgreSQL

```sql
SELECT
    5 / 2 AS integer_division,
    5.0 / 2 AS numeric_division,
    5::DOUBLE PRECISION / 2 AS floating_division;
```

This is the primary DBMS demonstrated in this lesson, so **cast before dividing** in percentage and ratio queries.

PostgreSQL provides decimal-exact `NUMERIC` and functions such as `ROUND(numeric, scale)` and `TRUNC(numeric, scale)`. Keep in mind that `INTEGER * INTEGER` can still overflow before aggregation or casting to `BIGINT`.

### 13.2. MySQL

In MySQL, `/` typically performs fractional division even when both operands are integers:

```sql
SELECT
    5 / 2 AS decimal_quotient,
    5 DIV 2 AS integer_quotient,
    5 % 2 AS remainder_value;
```

The resulting values are typically `2.5`, `2`, `1` (the displayed number of decimal digits may depend on type/precision).

MySQL provides `DECIMAL(p,s)` for exact decimal values, and SQL mode settings can affect error handling, division by zero, or out-of-range values. Do not assume error behavior matches PostgreSQL.

### 13.3. SQL Server

In SQL Server:

```sql
SELECT
    5 / 2 AS integer_division,
    CAST(5 AS decimal(10, 2)) / 2 AS decimal_division,
    5 % 2 AS remainder_value;
```

The numeric values are `2`, `2.5`, and `1`, though displayed decimal digits and result types follow `decimal` precision/scale rules.

In SQL Server, arithmetic on `decimal(p,s)` follows **specific rules to determine the precision and scale of the result expression**, depending on addition, multiplication, or division. A long chained expression may have its scale adjusted due to engine precision limits. When storing currency or rates into columns, determine input/output precision and scale using SQL Server rules rather than applying PostgreSQL assumptions directly.

### 13.4. SQLite

SQLite uses a flexible type system with **storage classes** and **type affinity**. With integers:

```sql
SELECT
    5 / 2 AS integer_division,
    5 / 2.0 AS real_division,
    5 % 2 AS remainder_value;
```

Typically the results are `2`, `2.5`, and `1`. `/` and `%` in SQLite apply behavior based on the value types at **runtime**, not solely on declared column type names.

SQLite does not provide a standard fixed-point decimal equivalent to PostgreSQL's `NUMERIC(p,s)` for exact financial arithmetic. A common practical option is **storing monetary amounts in the smallest currency unit as an integer**, such as cents/dong per system rules, or using a decimal library/extension with appropriate arithmetic. When storing and computing in integers, still account for **overflow limits** and how fractional taxes or discounts are handled.

## 14. Performance of Arithmetic Expressions in Queries

Arithmetic expressions in `SELECT` are evaluated per row. When placing an expression on a column inside `WHERE` or `JOIN`, the DBMS may have a harder time utilizing a **standard B-tree index**.

Example:

```sql
-- Expression on column; may prevent using a normal index on quantity.
SELECT product_id
FROM lesson137_prices
WHERE quantity * 2 > 10;
```

For non-negative `quantity` of an appropriate numeric type, this can be rewritten equivalently as:

```sql
SELECT product_id
FROM lesson137_prices
WHERE quantity > 5;
```

The second condition is generally much friendlier to an index on `quantity`. **However, do not blindly rewrite expressions without considering NULL, overflow, signs, or rounding**. For example, integer division `quantity / 2 > 5` is not simply equivalent to `quantity > 10` for all values. Always verify exact semantics.

PostgreSQL supports **expression indexes** for indexable expressions:

```sql
-- Illustrative example: only create if the workload genuinely filters by this expression.
CREATE INDEX lesson137_prices_extended_idx
    ON lesson137_prices ((quantity * unit_price));
```

Expression indexes incur write-maintenance overhead; on small practice tables, adding an index usually does not speed up queries. When performance matters, inspect `EXPLAIN` and statistics on realistic data.

## 15. Computing in Java Applications: SQL vs. Java Data Types

Java applications often read numbers over JDBC and perform further calculations. Understand that **a calculation may have already lost its fractional part before reaching Java**.

### 15.1. Cast in SQL from the Start

If you write:

```sql
SELECT 5 / 2 AS result;
```

PostgreSQL returns an `INTEGER` with value `2`. If Java calls `getBigDecimal("result")`, the received value is still **2**—the `0.5` discarded in SQL cannot be "recovered".

The right approach is to express decimal division directly in SQL:

```sql
SELECT CAST(5 AS NUMERIC) / 2 AS result;
```

Java can then read it via `ResultSet.getBigDecimal("result")` as supported by the driver.

### 15.2. Use BigDecimal for Currency

In Java, `BigDecimal` is usually appropriate for exact decimal monetary calculations:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("120000.50");
BigDecimal quantity = BigDecimal.valueOf(3);

BigDecimal gross = unitPrice.multiply(quantity);
BigDecimal taxRate = new BigDecimal("0.08");

BigDecimal totalWithTax = gross
        .multiply(BigDecimal.ONE.add(taxRate))
        .setScale(2, RoundingMode.HALF_UP);

System.out.println(totalWithTax);
```

The example above uses an **illustrative rounding policy** (`HALF_UP`) and does not replace specific accounting rules. When reading/writing SQL `NUMERIC` via JDBC, `BigDecimal` helps avoid passing through approximate `double` values when exact decimal arithmetic is needed.

Do not construct `BigDecimal` from a `double` literal without understanding binary floating-point error; use decimal strings or appropriate conversion methods.

### 15.3. When to Compute in SQL vs. Java?

- Computing in **SQL** fits filtering, aggregation, and transformations over large datasets close to storage, provided data types and formulas are controlled.
- Computing in **Java** fits business logic requiring complex structures, reuse across services, or centralized rounding policies in application code.
- If both SQL and Java compute the same metric, align **data types, order of operations, and rounding**, avoiding discrepancies between the two layers.

There is no rule forcing all computation onto one side; what matters is that a calculation is **consistently defined** across the system.

## 16. Common Pitfalls and How to Fix Them

### Pitfall 1. Dividing Two Integers When a Decimal Ratio Is Needed

```sql
-- PostgreSQL: result is 0.
SELECT 3 / 10 * 100 AS percentage;
```

```sql
-- Result is 30.
SELECT 3::NUMERIC / 10 * 100 AS percentage;
```

### Pitfall 2. Casting After Division

```sql
-- Already integer-divided to 2 before CAST.
SELECT CAST(5 / 2 AS NUMERIC);
```

```sql
-- CAST first; result is 2.5.
SELECT CAST(5 AS NUMERIC) / 2;
```

### Pitfall 3. Assuming DECIMAL(10,2) Keeps Every Calculation to Two Digits

```sql
SELECT 10.00::NUMERIC(10, 2) / 3;
```

Division can produce many additional decimal places; to round per business rules, use `ROUND(..., 2)` at the appropriate step.

### Pitfall 4. Using Float Types for Monetary Amounts Requiring Exactness

```sql
SELECT
    0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION;
```

Approximate binary results can introduce error. For currency requiring exact decimal arithmetic, choose `NUMERIC`/`DECIMAL` or store the smallest unit as an integer with clear design.

### Pitfall 5. Failing to Handle a Zero Denominator

```sql
-- Intentionally causes an error in PostgreSQL.
SELECT total_amount / 0
FROM order_items;
```

```sql
-- Returns NULL when denominator = 0.
SELECT total_amount / NULLIF(item_count, 0) AS average_amount
FROM order_summaries;
```

The tables in these examples are hypothetical; choose denominators and `NULL` semantics appropriate to your business logic.

### Pitfall 6. Applying Rounding in the Wrong Order

```sql
SELECT
    3 * ROUND(1.005::NUMERIC, 2) AS each_item_first,
    ROUND(3 * 1.005::NUMERIC, 2) AS total_first;
```

The two results are **3.03** and **3.02**. Standardize the rule across invoices and reports.

### Pitfall 7. Treating NULL as 0 in Every Problem

```sql
SELECT
    AVG(score) AS average_known,
    AVG(COALESCE(score, 0)) AS average_zero_filled
FROM exam_scores;
```

The two metrics can differ: one averages only known scores, while the other treats missing scores as 0. `NULL` does not inherently mean failing or zero points.

### Pitfall 8. Ignoring Overflow in Intermediate Expressions

```sql
-- Can overflow INTEGER before aggregation or before CAST.
SELECT 2000000000::INTEGER * 2::INTEGER;
```

```sql
-- Widen the type before multiplication.
SELECT 2000000000::BIGINT * 2;
```

### Pitfall 9. Assuming `^` Means the Same Thing Across All DBMSs

In PostgreSQL, `2 ^ 3` is exponentiation. In MySQL and SQL Server, `^` is bitwise XOR. Prefer `POWER(2,3)` when you want recognizable exponentiation.

## 17. Practice Exercises with Solutions

Exercises use PostgreSQL unless another DBMS is explicitly stated. You can run standalone `SELECT` expressions directly in a SQL tool without tables. For exercises using `lesson137_prices`, create and populate the table from Section 5 and Section 10 first.

### Exercise 1. Predict Integer Division Results

```sql
SELECT
    11 / 4 AS a,
    11.0 / 4 AS b,
    -11 / 4 AS c;
```

**Answer:** `a = 2`; `b = 2.75`; `c = -2`. The fractional part of `INTEGER` division is truncated toward zero.

### Exercise 2. Fix a Completion Rate Calculation

The following query is wrong when a percentage result is needed:

```sql
SELECT 7 / 20 * 100 AS completion_percent;
```

**Suggested answer:**

```sql
SELECT 100.0 * 7 / 20 AS completion_percent;
```

The result is **35**. Multiplying by `100.0` first avoids integer division.

### Exercise 3. Choose the Right Rounding Function

Predict the results:

```sql
SELECT
    ROUND(9.876::NUMERIC, 2) AS a,
    TRUNC(9.876::NUMERIC, 2) AS b,
    FLOOR(-1.2::NUMERIC) AS c,
    CEIL(-1.2::NUMERIC) AS d;
```

**Answer:** `a = 9.88`; `b = 9.87`; `c = -2`; `d = -1`.

### Exercise 4. Total Quantity and Gross Revenue

Given the table:

```text
product_id | quantity | unit_price
-----------+----------+-----------
1          | 2        | 125000.50
2          | 3        | 49999.99
3          | 0        | 10000.00
4          | 1        | 79900.00
```

**Task:** Calculate the **total quantity** and **gross revenue**.

```sql
SELECT
    SUM(quantity) AS total_quantity,
    SUM(quantity * unit_price) AS gross_revenue
FROM lesson137_prices;
```

**Answer:** total quantity is **6**; gross revenue is:

```text
2 × 125000.50 = 250001.00
3 ×  49999.99 = 149999.97
0 ×  10000.00 =      0.00
1 ×  79900.00 =  79900.00
--------------------------
Total          = 479900.97
```

### Exercise 5. Quantity-Weighted Average Price

**Task:** Calculate the weighted average unit price from the data in Exercise 4.

```sql
SELECT
    ROUND(
        SUM(quantity * unit_price)
            / NULLIF(SUM(quantity), 0),
        2
    ) AS weighted_average_unit_price
FROM lesson137_prices;
```

**Answer:** `479900.97 / 6 = 79983.495`, rounded as `NUMERIC` to 2 decimal places yields **79983.50**.

Do not use `AVG(unit_price)` if the requirement is the average across **six items**, because `AVG(unit_price)` divides by **four data rows**.

### Exercise 6. When NULLIF Helps

Consider:

```sql
SELECT
    15::NUMERIC / NULLIF(3, 0) AS a,
    15::NUMERIC / NULLIF(0, 0) AS b;
```

**Answer:** `a = 5`; `b = NULL`. The second expression avoids division by zero by turning the denominator into `NULL`. The `NULL` itself must still be interpreted properly: no defined ratio exists.

### Exercise 7. Remainder and Negative Numbers

```sql
SELECT
    14 % 5 AS a,
    -14 % 5 AS b,
    MOD(MOD(-14, 5) + 5, 5) AS c;
```

**PostgreSQL answer:** `a = 4`; `b = -4`; `c = 1`. The third expression normalizes the remainder into the range from 0 up to but excluding 5.

### Exercise 8. Compare Result Types

```sql
SELECT
    PG_TYPEOF(8 / 3) AS a_type,
    PG_TYPEOF(8.0 / 3) AS b_type,
    PG_TYPEOF(8::DOUBLE PRECISION / 3) AS c_type;
```

**Answer:** `integer`, `numeric`, `double precision`. With the same input digits, changing operand types changes how the DBMS computes the expression.

### Exercise 9. Choose Business Data Types

A system needs the following columns:

1. `units_in_stock`: integer product count, potentially reaching billions.
2. `unit_price`: selling price in currency units with two decimal places.
3. `sensor_measurement`: approximate physical measurement requiring a wide range.
4. `conversion_rate`: ratio requiring high decimal precision for financial reporting.

**Suggested PostgreSQL answer:** `BIGINT` or a sufficiently wide integer type for (1), `NUMERIC(p,2)` for (2), `DOUBLE PRECISION` for (3), and `NUMERIC(p,s)` with an appropriate scale for (4). Values of `p` and `s` must be determined from actual ranges, required decimal digits, and downstream calculations.

### Exercise 10. Explain the Difference Between Two Rounding Approaches

```sql
SELECT
    3 * ROUND(1.005::NUMERIC, 2) AS round_first,
    ROUND(3 * 1.005::NUMERIC, 2) AS multiply_first;
```

**Answer:** `round_first = 3.03` and `multiply_first = 3.02`. The difference comes from **when rounding occurs**, not a bug in `NUMERIC`. Applications need a consistent business rule.

## 18. Cheat Sheet

| Problem | Suggested Solution |
|---|---|
| Need fractional part when dividing two integers | Cast **before dividing**: `CAST(a AS NUMERIC) / b` |
| Need exact decimal currency | Use `NUMERIC`/`DECIMAL` with appropriate precision and scale |
| Need measurements accepting approximation error | Consider `REAL`/`DOUBLE PRECISION` |
| Need rounding to two decimal places | `ROUND(expression::NUMERIC, 2)` in PostgreSQL |
| Need truncation without rounding | `TRUNC(expression::NUMERIC, 2)` in PostgreSQL |
| Denominator can be 0 | `numerator / NULLIF(denominator, 0)`; define what `NULL` means |
| Missing numeric value | Use `COALESCE(value, 0)` only if `NULL` genuinely means 0 |
| Intermediate calculation may overflow | Convert to `BIGINT`/`NUMERIC` **before** the operation |
| Calculate percentage | `100.0 * numerator / NULLIF(denominator, 0)` using appropriate SQL types |
| Inconsistent monetary totals | Standardize order of operations, rounding timing, and currency units |
| Migrating queries to another DBMS | Re-verify integer division, result types, `ROUND`, and special operators like `^` |

**When an arithmetic expression returns an unexpected result, check in order:** the data type of each operand; operator precedence and parentheses; integer division and casting rules; effects of `NULL`/division by zero; precision/scale and rounding rules; and range limits of the result type. SQL can execute successfully yet still produce results that violate business intent if these factors are not clearly defined.

## References

- [PostgreSQL — Mathematical Functions and Operators](https://www.postgresql.org/docs/current/functions-math.html): operators, mathematical functions, rounding, and remainder.
- [PostgreSQL — Numeric Types](https://www.postgresql.org/docs/current/datatype-numeric.html): integers, `NUMERIC`, `DECIMAL`, approximate numbers, precision, and scale.
- [PostgreSQL — Type Conversion](https://www.postgresql.org/docs/current/typeconv.html): type inference and operator resolution mechanisms.
- [MySQL — Arithmetic Operators](https://dev.mysql.com/doc/refman/8.4/en/arithmetic-functions.html): `/`, `DIV`, `MOD`, and numeric operation differences.
- [SQLite — Expressions](https://www.sqlite.org/lang_expr.html): division, remainder, and value type rules in expressions.
