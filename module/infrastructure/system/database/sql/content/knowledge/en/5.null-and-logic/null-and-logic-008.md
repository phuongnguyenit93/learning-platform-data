# NULLIF to Normalize Values and Handle Zero Denominators

In real-world data, the same meaning—"no usable value"—can be recorded in several ways: `NULL`, an empty string `''`, a whitespace-only string, the marker `'N/A'`, or the number `0` used as a "not measured" sentinel. In another scenario, when computing `doanh_thu / so_don_hang`, a denominator of `0` can cause the SQL query to fail with a division-by-zero error.

The **`NULLIF`** function handles both situations with a single rule: **if two expressions are equal, return `NULL`; otherwise return the first expression**. However, converting a value to `NULL` is only valid when there is a clear business meaning. The number `0` is sometimes valid data, whereas `NULL` indicates no defined value.

This lesson belongs to **Database SQL → NULL and Logic**, explaining how `NULLIF` interacts with three-valued logic, how to normalize missing data, and how to compute ratios without division-by-zero errors. Hands-on exercises use **PostgreSQL**; differences across DBMSs are noted explicitly.

## 1. Syntax and Meaning of `NULLIF`

Basic syntax:

```sql
NULLIF(expression_1, expression_2)
```

Evaluation rules:

- When `expression_1 = expression_2` evaluates to **TRUE**, `NULLIF` returns `NULL`.
- When the comparison evaluates to **FALSE** or **UNKNOWN**, `NULLIF` returns the value of `expression_1`.
- Both expressions must have data types compatible with equality comparison in the DBMS in use.

You can understand the standard semantics via `CASE`:

```sql
CASE
    WHEN expression_1 = expression_2 THEN NULL
    ELSE expression_1
END
```

This illustrates the **logical result**, not a guarantee that every DBMS evaluates each expression strictly once or produces the same execution plan. Be especially cautious with expressions containing functions with side effects or volatile values.

### Basic Result Table

| Expression | Result | Reason |
| --- | --- | --- |
| `NULLIF(5, 5)` | `NULL` | The two values are equal |
| `NULLIF(5, 7)` | `5` | The two values differ |
| `NULLIF(0, 0)` | `NULL` | Value `0` matches the target to replace |
| `NULLIF(0, 1)` | `0` | `0` is kept when it does not match |
| `NULLIF('N/A', 'N/A')` | `NULL` | Strings match |
| `NULLIF('active', 'N/A')` | `'active'` | Strings differ |

With `NULL` literals, specify an explicit type when needed:

```sql
-- PostgreSQL
SELECT NULLIF(NULL::INTEGER, 0) AS missing_left,
       NULLIF(5, NULL::INTEGER) AS missing_right,
       NULLIF(NULL::INTEGER, NULL::INTEGER) AS both_missing;
```

The results are `NULL`, `5`, and `NULL`, respectively. The case where both inputs are `NULL` must be understood properly: `NULL = NULL` is **not TRUE**; the `NULLIF` result is still `NULL` simply because the first expression was already `NULL`.

## 2. Connection to SQL Three-Valued Logic

In SQL, ordinary comparisons such as `=`, `<>`, `<`, and `>` can return **TRUE**, **FALSE**, or **UNKNOWN** if `NULL` is involved.

```sql
-- PostgreSQL
SELECT (5 = 5)                AS comparison_true,
       (5 = 7)                AS comparison_false,
       (5 = NULL::INTEGER)    AS comparison_unknown,
       (NULL::INTEGER = NULL::INTEGER) AS nulls_equal_unknown;
```

The last two columns produce `NULL`, representing the logical state **UNKNOWN**, not `FALSE`. In a `WHERE` clause, only rows whose condition is `TRUE` are retained.

With `NULLIF(a, b)`, the branch returning `NULL` executes only when `a = b` is strictly `TRUE`. If the comparison is `UNKNOWN`, the "keep `a`" branch applies; `a` itself may happen to be `NULL`.

Do not use the following syntax to check the result:

```sql
-- Semantically wrong: comparison with NULL is indeterminate
SELECT NULLIF(0, 0) = NULL;
```

Instead use the `NULL` predicate operators:

```sql
SELECT NULLIF(0, 0) IS NULL     AS is_missing,
       NULLIF(5, 0) IS NOT NULL AS has_value;
```

Key rule: **`NULLIF` produces `NULL`; `IS NULL` and `IS NOT NULL` test for `NULL`**.

## 3. Data Normalization: When a Sentinel Value Means "Absent"

Suppose an ingestion system has a `phone_extension` column where an empty string means "no extension". When generating reports, you can normalize it to `NULL`:

```sql
-- PostgreSQL
SELECT NULLIF(''::TEXT, '')      AS empty_value,
       NULLIF('123'::TEXT, '')   AS valid_extension;
```

Result: the first column is `NULL` and the second is `'123'`.

This is useful because many SQL operators and functions follow clear `NULL` rules: `COUNT(column)` ignores `NULL`, `AVG(column)` ignores `NULL`, and `COALESCE` supplies a fallback value when an expression is `NULL`.

### 3.1. Empty Strings and Whitespace-Only Strings

`NULLIF(column, '')` detects only an **exact empty string**. Strings like `'   '` or `'  A01  '` containing spaces do not match `''`.

You can trim whitespace with `TRIM` first:

```sql
-- PostgreSQL
SELECT NULLIF(TRIM(''::TEXT), '')       AS empty_to_null,
       NULLIF(TRIM('   '::TEXT), '')    AS spaces_to_null,
       NULLIF(TRIM('  A01  '::TEXT), '') AS trimmed_code;
```

The results are `NULL`, `NULL`, and `'A01'`, respectively.

The order here matters:

```text
Input value: "   "
       │
       ▼
TRIM(...)       → ""
       │
       ▼
NULLIF(..., '') → NULL
```

This is **value normalization within a query expression**; it does not automatically modify data stored in the table.

Note: `TRIM` by default strips whitespace characters defined by the SQL syntax/DBMS. It does not necessarily strip all Unicode whitespace, control characters, or hidden delimiters. If incoming data arrives from multiple sources, character-cleaning rules must be explicitly specified.

### 3.2. Normalizing Markers Such as `'N/A'` and `'UNKNOWN'`

Suppose `'N/A'` means "not applicable". You can use `NULLIF` after normalizing case:

```sql
-- PostgreSQL
SELECT NULLIF(UPPER(TRIM(' n/a '::TEXT)), 'N/A') AS normalized_value;
```

The result is `NULL`.

To handle `'UNKNOWN'` markers as well, you can nest `NULLIF` calls:

```sql
WITH source_values(raw_code) AS (
    VALUES
        (' A12 '::TEXT),
        (' n/a '::TEXT),
        ('Unknown'::TEXT),
        ('   '::TEXT),
        (NULL::TEXT)
),
prepared AS (
    SELECT raw_code,
           UPPER(TRIM(raw_code)) AS cleaned_code
    FROM source_values
)
SELECT raw_code,
       NULLIF(
           NULLIF(
               NULLIF(cleaned_code, ''),
               'N/A'
           ),
           'UNKNOWN'
       ) AS normalized_code
FROM prepared;
```

| Raw Value | Normalized Value |
| --- | --- |
| `' A12 '` | `'A12'` |
| `' n/a '` | `NULL` |
| `'Unknown'` | `NULL` |
| `'   '` | `NULL` |
| `NULL` | `NULL` |

This snippet assumes codes are case-insensitive. If `'Ab1'` and `'AB1'` are two distinct codes, do not arbitrarily apply `UPPER`.

When there are many special sentinel codes, a `CASE` expression, a mapping lookup table, or a dedicated cleaning step can be clearer than nesting many layers of `NULLIF`.

### 3.3. Are `0` or `-1` Missing Data?

In a legacy sensor system, `-1` might be an error sentinel. In that case:

```sql
SELECT NULLIF(sensor_value, -1) AS valid_reading
FROM sensor_data;
```

This statement is strictly an **illustrative pattern**, assuming `sensor_data` and `sensor_value` exist.

Conversely, do not turn `0` into `NULL` merely because a column has many zeros. For example:

- `temperature = 0` can be a valid temperature reading.
- `discount_percent = 0` means no discount—a defined value.
- `number_of_orders = 0` can be an actual order count.
- `blood_pressure = 0` might be an invalid measurement in a specific system, yet interpreting it as missing data must be grounded in source rules.

**`NULLIF` does not know business rules**. You must explicitly determine which values represent "missing markers" before applying it.

## 4. Why Does `NULLIF` Solve Zero Denominators?

Division takes the form:

\[
\text{ratio} = \frac{\text{numerator}}{\text{denominator}}
\]

When the denominator is `0`, the quotient is undefined under standard division. In PostgreSQL and many DBMSs, dividing directly by `0` raises an error:

```sql
-- PostgreSQL: raises division by zero error
SELECT 10::NUMERIC / 0::NUMERIC;
```

To express that the ratio is undefined when the denominator is 0:

```sql
-- PostgreSQL: does not perform division by zero
SELECT 10::NUMERIC / NULLIF(0::NUMERIC, 0::NUMERIC) AS safe_ratio;
```

`NULLIF(0, 0)` produces `NULL`. When the denominator is `NULL`, the standard arithmetic division result is also `NULL`; division by zero is never executed.

The fundamental formula:

```sql
numerator / NULLIF(denominator, 0)
```

This formula handles three states:

| Numerator | Denominator | Principle Result |
| ---: | ---: | --- |
| `10` | `2` | `5` |
| `10` | `0` | `NULL` (undefined) |
| `10` | `NULL` | `NULL` (missing denominator) |
| `NULL` | `2` | `NULL` (missing numerator) |
| `0` | `2` | `0` (valid ratio equal to 0) |
| `0` | `0` | `NULL` (not 0) |

Runnable example in PostgreSQL:

```sql
SELECT 10::NUMERIC / NULLIF(2::NUMERIC, 0) AS ratio_ok,
       10::NUMERIC / NULLIF(0::NUMERIC, 0) AS ratio_zero_denominator,
       0::NUMERIC  / NULLIF(2::NUMERIC, 0) AS zero_numerator;
```

The results are `5`, `NULL`, and `0`. Note that `0 / 0` **is not treated as 0**.

### 4.1. Pay Attention to Division Data Types

`NULLIF` protects the denominator, yet it **does not automatically turn integer division into decimal division**.

In PostgreSQL:

```sql
SELECT 5 / NULLIF(2, 0) AS integer_result;

SELECT 5::NUMERIC / NULLIF(2, 0) AS decimal_result;
```

The first result is `2` because both operands are treated as integers. The second result is `2.5` because the numerator is cast to `NUMERIC` before division.

When calculating ratios or percentages, pick a type capable of representing fractional digits clearly:

```sql
SELECT ROUND(
           5::NUMERIC / NULLIF(2, 0),
           2
       ) AS decimal_ratio;
```

`ROUND` only controls the number of decimal digits when an appropriate type is used; it does not replace protecting the denominator.

### 4.2. Use `COALESCE` Only When You Truly Want a Default Value

Some UIs always require displaying a number—for example, a dashboard showing `0` when there are no orders yet:

```sql
SELECT COALESCE(
           10::NUMERIC / NULLIF(0::NUMERIC, 0),
           0
       ) AS display_ratio;
```

The result is `0`, though this is a **chosen display convention**, not the true mathematical ratio of `10 / 0`. If `NULL` means "insufficient data", replacing it with `0` destroys the distinction between "no ratio" and "a ratio of 0".

Compare the two placements of `COALESCE`:

```sql
-- Protect against division by zero, then optionally replace NULL
COALESCE(numerator / NULLIF(denominator, 0), 0)

-- Not an equivalent safeguard: when denominator = 0,
-- COALESCE still returns 0 and division can still error
numerator / COALESCE(denominator, 0)
```

In PostgreSQL, the second approach **does not protect** against division by zero and additionally turns a `NULL` denominator into `0`.

## 5. Practicing on a Small Table

This section uses **PostgreSQL** and a temporary table so no permanent table is left behind. Run it in a practice database connection. Create the temporary table only once per table name in a session.

### Step 1: Create the Raw Data Table

```sql
CREATE TEMP TABLE nullif_lab (
    row_id        INTEGER PRIMARY KEY,
    external_code TEXT,
    revenue       NUMERIC(12, 2),
    order_count   INTEGER
);

INSERT INTO nullif_lab (row_id, external_code, revenue, order_count)
VALUES
    (1, ' A01 ', 100.00, 5),
    (2, '   ',    50.00, 0),
    (3, 'N/A',    20.00, NULL),
    (4, ' b02 ',   0.00, 4),
    (5, NULL,     NULL, 2);
```

The data is intentionally designed to include whitespace, a no-code marker, a `0` denominator, and `NULL` fields.

### Step 2: Normalize Codes Without Modifying Source Data

```sql
SELECT row_id,
       external_code,
       NULLIF(TRIM(external_code), '') AS normalized_code
FROM nullif_lab
ORDER BY row_id;
```

| `row_id` | `external_code` | `normalized_code` |
| ---: | --- | --- |
| 1 | `' A01 '` | `'A01'` |
| 2 | `'   '` | `NULL` |
| 3 | `'N/A'` | `'N/A'` |
| 4 | `' b02 '` | `'b02'` |
| 5 | `NULL` | `NULL` |

`NULLIF(TRIM(external_code), '')` only turns blank codes into `NULL`. It **has not handled** `'N/A'` yet, because that is a value different from `''`.

To handle both blank strings and `'N/A'`:

```sql
SELECT row_id,
       NULLIF(
           NULLIF(TRIM(external_code), ''),
           'N/A'
       ) AS normalized_code
FROM nullif_lab
ORDER BY row_id;
```

The normalized code column is now `'A01'`, `NULL`, `NULL`, `'b02'`, `NULL`. If real data includes variants like `'n/a'` or `' N/A '`, case-normalization rules must be incorporated into the expression according to business requirements.

### Step 3: Compute Average Revenue per Order

```sql
SELECT row_id,
       revenue,
       order_count,
       revenue / NULLIF(order_count, 0) AS revenue_per_order
FROM nullif_lab
ORDER BY row_id;
```

Because `revenue` is `NUMERIC`, division in PostgreSQL preserves decimal precision. Meaningful results:

| `row_id` | `revenue` | `order_count` | `revenue_per_order` |
| ---: | ---: | ---: | ---: |
| 1 | 100.00 | 5 | 20 |
| 2 | 50.00 | 0 | `NULL` |
| 3 | 20.00 | `NULL` | `NULL` |
| 4 | 0.00 | 4 | 0 |
| 5 | `NULL` | 2 | `NULL` |

There are three different reasons for `NULL`: zero denominator (row 2), missing denominator (row 3), and missing numerator (row 5). A single `NULL` result column does not state the reason on its own, so data or additional query columns must retain source info if status classification is needed.

### Step 4: Return Both the Ratio and a Status Explaining the Result

```sql
SELECT row_id,
       CASE
           WHEN order_count IS NULL THEN 'missing_denominator'
           WHEN order_count = 0 THEN 'zero_denominator'
           WHEN revenue IS NULL THEN 'missing_numerator'
           ELSE 'valid'
       END AS ratio_status,
       revenue / NULLIF(order_count, 0) AS revenue_per_order
FROM nullif_lab
ORDER BY row_id;
```

This approach still uses `NULLIF` to guard division while using `CASE` when you need to **explain the reason**:

- Rows 1 and 4: `valid`.
- Row 2: `zero_denominator`.
- Row 3: `missing_denominator`.
- Row 5: `missing_numerator`.

For reports and APIs, a `ratio_status` field can be far more helpful than silently turning every `NULL` result into `0`.

## 6. How Do `NULLIF`, `COALESCE`, and `CASE` Work Together?

The three expressions answer different questions:

| Expression | Question Solved | Example |
| --- | --- | --- |
| `NULLIF(a, b)` | Does `a` equal a sentinel/value to treat as missing? | `NULLIF(order_count, 0)` |
| `COALESCE(a, b)` | If `a` is `NULL`, what fallback value should be used? | `COALESCE(note, 'Not available')` |
| `CASE WHEN ...` | Do we need multiple conditional branches with distinct outputs? | Distinguish missing denominator, zero denominator, and valid ratio |

Example combining all three:

```sql
SELECT row_id,
       COALESCE(
           NULLIF(TRIM(external_code), ''),
           '(no code)'
       ) AS code_display,
       CASE
           WHEN order_count = 0 THEN 'Cannot compute: 0 orders'
           WHEN order_count IS NULL THEN 'Unknown order count'
           WHEN revenue IS NULL THEN 'Unknown revenue'
           ELSE 'Calculable'
       END AS explanation,
       ROUND(revenue / NULLIF(order_count, 0), 2) AS average_revenue
FROM nullif_lab
ORDER BY row_id;
```

Here `COALESCE` handles only the display label; `CASE` explains the status; `NULLIF` isolates the zero-denominator guard. Because each component serves a distinct purpose, this is easier to maintain than an undocumented deeply nested expression.

## 7. `NULLIF` Changes Aggregate Function Results

Many SQL aggregate functions ignore `NULL` in input columns:

- `COUNT(*)` counts all rows.
- `COUNT(expression)` counts rows where the expression is not `NULL`.
- `SUM(expression)` and `AVG(expression)` ignore `NULL` values.
- If a group has no non-`NULL` values for `SUM` or `AVG`, the result is normally `NULL` (while `COUNT` equals `0`).

Therefore, `NULLIF` can change statistical meaning:

```sql
WITH readings(value) AS (
    VALUES (0::NUMERIC), (50::NUMERIC), (100::NUMERIC)
)
SELECT COUNT(*)                   AS row_count,
       COUNT(value)               AS all_non_null_values,
       COUNT(NULLIF(value, 0))    AS non_zero_values,
       AVG(value)                 AS avg_including_zero,
       AVG(NULLIF(value, 0))      AS avg_excluding_zero
FROM readings;
```

Result:

| `row_count` | `all_non_null_values` | `non_zero_values` | `avg_including_zero` | `avg_excluding_zero` |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 3 | 2 | 50 | 75 |

Both averages are right **under their respective assumptions**:

- `AVG(value)` is right if `0` is a valid measurement.
- `AVG(NULLIF(value, 0))` is right if `0` is a "no measurement" sentinel and must be excluded from the statistical sample.

If you unconditionally turn every `0` into `NULL`, you can accidentally inflate the average or shrink the sample size. Conversely, if a sentinel `0` is left representing missing data, reports can be pulled artificially toward zero.

## 8. Using `NULLIF` for Ratios After `SUM`

A common scenario is computing an overall ratio:

```sql
SELECT SUM(revenue) / NULLIF(SUM(order_count), 0)
       AS overall_revenue_per_order
FROM nullif_lab;
```

`NULLIF(SUM(order_count), 0)` protects the **denominator after aggregation**. This is the proper order when business logic asks for `total revenue / total orders`.

Do not confuse these two formulas:

```sql
-- Ratio of totals
SUM(revenue) / NULLIF(SUM(order_count), 0)

-- Average of per-row ratios
AVG(revenue / NULLIF(order_count, 0))
```

They measure two different quantities. To see why, consider sample data:

```sql
WITH groups(revenue, orders) AS (
    VALUES
        (10::NUMERIC, 2),
        (30::NUMERIC, 0),
        (20::NUMERIC, 4)
)
SELECT SUM(revenue) / NULLIF(SUM(orders), 0)
           AS ratio_of_totals,
       AVG(revenue / NULLIF(orders, 0))
           AS average_row_ratio
FROM groups;
```

`ratio_of_totals` = `60 / 6 = 10`; `average_row_ratio` = `AVG(5, NULL, 5) = 5`.

Why do they differ? The row `revenue = 30` and `orders = 0` produces no per-row ratio (converted to `NULL`), yet **revenue 30 still enters the total revenue**. If a row with `orders = 0` and `revenue > 0` is invalid data under business rules, address that row's validity rather than assuming `NULLIF` automatically excludes it from all aggregates.

In PostgreSQL, you can sum only rows meeting the business condition:

```sql
WITH groups(revenue, orders) AS (
    VALUES
        (10::NUMERIC, 2),
        (30::NUMERIC, 0),
        (20::NUMERIC, 4)
)
SELECT SUM(revenue) FILTER (WHERE orders > 0)
       / NULLIF(SUM(orders) FILTER (WHERE orders > 0), 0)
       AS valid_rows_ratio
FROM groups;
```

Result: `30 / 6 = 5`. The `FILTER` syntax is supported in PostgreSQL, though support varies across DBMSs. Whether using `FILTER` or `CASE`, the key point is that **numerator and denominator must follow the same row-selection policy**.

### Denominator from a Count

Another example is average spend per valid customer:

```sql
WITH customers(customer_id, spend) AS (
    VALUES
        (1, 120::NUMERIC),
        (2, 80::NUMERIC),
        (3, NULL::NUMERIC)
)
SELECT SUM(spend)
       / NULLIF(COUNT(spend), 0) AS average_known_spend
FROM customers;
```

`COUNT(spend)` counts only customers with known spend values. When all `spend` values are `NULL`, `COUNT(spend)` equals 0 and `NULLIF` turns the denominator into `NULL`, preventing division by zero.

If you simply want the average of non-`NULL` values, `AVG(spend)` already implements that rule and is usually clearer. The formula above is useful when getting comfortable guarding an aggregated denominator.

## 9. `NULLIF` in `WHERE` Conditions

Suppose you want rows that have a genuinely usable code:

```sql
SELECT row_id, external_code
FROM nullif_lab
WHERE NULLIF(TRIM(external_code), '') IS NOT NULL
ORDER BY row_id;
```

This excludes `NULL`, empty strings, and whitespace-only strings. It **does not yet exclude `'N/A'`** unless a corresponding rule is added.

To find rows with missing codes under the empty-string convention:

```sql
SELECT row_id
FROM nullif_lab
WHERE NULLIF(TRIM(external_code), '') IS NULL
ORDER BY row_id;
```

With the temporary table created earlier, the result is rows 2 and 5. `NULL` passing through `TRIM` and `NULLIF` remains `NULL`.

`WHERE NULLIF(column, sentinel) IS NULL` is a convenient way to find both native `NULL`s and sentinel codes. However, wrapping a column in functions can hinder the use of standard indexes. On large tables, check the execution plan and consider write-time normalization, computed columns, or expression indexes if supported by your DBMS.

## 10. Normalizing in `SELECT` vs. Modifying Stored Data

Distinguish two situations:

**Normalize on read:**

```sql
SELECT NULLIF(TRIM(external_code), '') AS code
FROM nullif_lab;
```

The query output is normalized, while source values in the table **remain unchanged**.

**Normalize and store into a target column:**

```sql
-- Structural example, assuming target_table has already been prepared:
INSERT INTO target_table (external_code)
SELECT NULLIF(TRIM(external_code), '')
FROM source_table;
```

In the second approach, the normalized expression becomes the stored data in the target table, provided column constraints allow `NULL`. `target_table` and `source_table` here are merely illustrative names, not tables created in the lab.

A reliable ingestion pipeline typically preserves **raw values** for auditability, defines **normalized values** for processing, and documents **transformation rules**. Do not bulk-update `0`, `'N/A'`, or `''` to `NULL` on production business data before confirming the meaning of each field.

### Table Constraints Can Enforce Data Policy

If a column requires a non-blank code, you can reject bad data on write—for example in PostgreSQL:

```sql
CREATE TEMP TABLE valid_codes (
    id   INTEGER PRIMARY KEY,
    code TEXT NOT NULL
         CHECK (TRIM(code) <> '')
);
```

Here `NOT NULL` blocks `NULL` values and `CHECK` blocks empty or whitespace-only strings. Validation rules must cover the `NULL` case because in SQL, a `CHECK` expression evaluating to `UNKNOWN` does not reject the row by itself. The example above combines `NOT NULL` and `CHECK` to express the policy unambiguously.

## 11. Limitations and Edge Cases to Watch Out For

### 11.1. Data Types and Comparison Rules

`NULLIF(a, b)` must be able to compare the two expressions. Do not assume all strings, numbers, and dates/times can be compared directly or coerced to the same type identically across every DBMS.

PostgreSQL example:

```sql
SELECT NULLIF(0::INTEGER, 0::INTEGER) AS integer_result,
       NULLIF(0.00::NUMERIC, 0::NUMERIC) AS numeric_result;
```

The return type of `NULLIF` depends on the DBMS's operator resolution and casting mechanism. PostgreSQL may promote the first expression's type to find a matching `=` operator; SQL Server documents that `NULLIF` returns the type of the first expression. For predictable control, specify types explicitly when mixing integers, decimals, floating-point numbers, and strings.

### 11.2. String Comparison Depends on Normalization and Collation

Two strings that look alike do not necessarily compare as equal: they may differ in whitespace, letter case, Unicode normalization, or collation.

```sql
-- PostgreSQL: strings do not match without TRIM
SELECT NULLIF(' N/A '::TEXT, 'N/A') AS still_has_spaces;

-- Normalize whitespace before comparing
SELECT NULLIF(TRIM(' N/A '::TEXT), 'N/A') AS missing_marker;
```

The first example preserves `' N/A '`; the second returns `NULL`. When normalizing codes, write out the required transformations explicitly instead of relying implicitly on collation.

### 11.3. Numbers Very Close to Zero Are Not Equal to Zero

`NULLIF(denominator, 0)` tests for **exact equality to 0**. With floating-point data, a denominator like `0.00000000001` does not equal 0 yet can produce an enormous ratio.

If business rules treat values below a magnitude threshold as unreliable, use a different rule:

```sql
-- PostgreSQL: threshold is purely illustrative
WITH measurements(numerator, denominator) AS (
    VALUES (10.0::NUMERIC, 0.000001::NUMERIC)
)
SELECT CASE
           WHEN denominator IS NULL THEN NULL
           WHEN ABS(denominator) < 0.001 THEN NULL
           ELSE numerator / denominator
       END AS ratio_with_threshold
FROM measurements;
```

A threshold like `0.001` should only be used when grounded in units, measurement error, and business requirements. This is separate from `NULLIF`'s check for a denominator **exactly equal to 0**.

### 11.4. DBMSs Can Handle Division by Zero Differently

- **PostgreSQL**: direct division by 0 typically raises an error; `NULLIF` is the standard way to turn a 0 denominator into `NULL` prior to division.
- **SQL Server**: division by 0 typically raises an error; use `NULLIF` to prevent errors and `CAST` when decimal results are required.
- **MySQL**: error, warning, or `NULL` result on division by 0 depends on context and SQL mode; `NULLIF` states intent clearly instead of relying on implicit environment settings.
- **SQLite**: division by 0 normally yields `NULL` rather than an error; using `NULLIF` still makes business rules explicit.
- **Oracle Database**: division by 0 can raise an error; also note that Oracle currently treats zero-length character strings as `NULL` in many contexts, so `NULLIF(text_col, '')` can behave differently from PostgreSQL.

These differences make testing SQL on the exact target DBMS essential, especially when migrating queries between systems.

### 11.5. `NULLIF` Does Not Catch Every Kind of Invalid Data

`NULLIF` does not replace numeric validation, access checks, key constraints, conversion errors, or input validation. For instance, a string denominator `'abc'` cannot be treated as a valid number simply by writing `NULLIF(denominator, 0)`.

Validate and convert data to proper types before computing. In systems with messy input, you may need a `CASE` classification step or DBMS-appropriate safe-casting mechanism to avoid conversion errors.

## 12. Common Mistakes When Using `NULLIF`

| Symptom | Cause | Solution |
| --- | --- | --- |
| Query still raises division by zero | Placed `NULLIF` in the wrong place or used `COALESCE(denominator, 0)` | Guard the **denominator itself** with `numerator / NULLIF(denominator, 0)` |
| Result is `2` instead of `2.5` | Integer division | Cast one operand to decimal before dividing |
| `AVG` rises unexpectedly after normalization | Turned valid `0` values into `NULL` so they were ignored in the average | Determine whether `0` is a valid measurement or sentinel before normalizing |
| `NULLIF(code, '')` does not change `'  '` | Whitespace string differs from empty string | Use `NULLIF(TRIM(code), '')` if policy permits |
| `'n/a'` is not recognized as `'N/A'` | Letter-case mismatch | Normalize case if codes are case-insensitive |
| `NULL` ratio is displayed as `0` | `COALESCE` or UI layer supplies a default | Keep a separate status so "undefined" is not confused with 0 |
| `NULLIF(NULL, NULL)` returns `NULL`, leading to assuming `NULL = NULL` is TRUE | Misunderstanding three-valued logic | Remember `NULL = NULL` is UNKNOWN; result is `NULL` because first argument was `NULL` |
| Ratio of `SUM`s differs from average of row ratios | Two aggregations have different meanings; zero-denominator rows may still add to total numerator | Pick the formula and filtering rule matching business intent |

## 13. Practice Exercises

The exercises below use PostgreSQL. You can use the `nullif_lab` temporary table from Section 5.

### Exercise 1: Predict `NULLIF` Results

Predict each expression's result, then run:

```sql
SELECT NULLIF(0, 0)                              AS a,
       NULLIF(10, 0)                             AS b,
       NULLIF(NULL::INTEGER, 0)                  AS c,
       NULLIF(10, NULL::INTEGER)                 AS d,
       NULLIF(NULL::INTEGER, NULL::INTEGER)      AS e;
```

Explain why `c` and `e` both return `NULL` without concluding that `NULL = NULL` is true.

### Exercise 2: Normalize String Codes

In `nullif_lab`, produce a `clean_code` result column following these rules:

1. Trim leading and trailing whitespace.
2. Treat empty strings and `'N/A'` as `NULL`.
3. Preserve letter case for all remaining codes.

Use `TRIM` and `NULLIF`. Do not update the base table.

### Exercise 3: Safe Ratio Calculation

Compute `revenue_per_order` according to these rules:

- If `order_count` is `0` or `NULL`, result is `NULL`.
- If `revenue` is `NULL`, result is `NULL`.
- If both are valid and `order_count > 0`, return `revenue / order_count`.

Use `NULLIF` in the denominator. Identify which row has a ratio equal to `0`.

### Exercise 4: Normalizing Sentinel Measurements

A measurement table contains three values: `0`, `25`, and `75`. Compute two averages: (a) treating `0` as a valid measurement; (b) treating `0` as a missing-data sentinel. Explain why the results differ.

### Exercise 5: Spotting Loss of `NULL` Meaning

A report currently uses:

```sql
COALESCE(revenue / NULLIF(order_count, 0), 0)
```

In what situations could the displayed `0` be misinterpreted? Propose returning an additional `ratio_status` column to distinguish "zero revenue", "zero orders", and "missing data".

### Exercise 6: Choosing the Aggregation Formula

Given `(revenue, orders)` pairs `(10, 2)`, `(30, 0)`, and `(20, 4)`, compute:

- `SUM(revenue) / NULLIF(SUM(orders), 0)`
- `AVG(revenue / NULLIF(orders, 0))`

Then try including only rows with `orders > 0`. Explain the meaning of each number.

### Suggested Answers

**Exercise 1:** `a = NULL`, `b = 10`, `c = NULL`, `d = 10`, `e = NULL`. When the first value is `NULL`, the final result is also `NULL`; no rule claiming "two `NULL`s are equal" applies here.

**Exercise 2:**

```sql
SELECT row_id,
       NULLIF(
           NULLIF(TRIM(external_code), ''),
           'N/A'
       ) AS clean_code
FROM nullif_lab
ORDER BY row_id;
```

**Exercise 3:**

```sql
SELECT row_id,
       revenue / NULLIF(order_count, 0) AS revenue_per_order
FROM nullif_lab
ORDER BY row_id;
```

Row 4 has `revenue_per_order = 0` because the numerator is genuinely 0 and the denominator is 4. Rows 2, 3, and 5 yield `NULL` because either denominator or numerator is insufficient to compute.

**Exercise 4:**

```sql
WITH readings(value) AS (
    VALUES (0::NUMERIC), (25::NUMERIC), (75::NUMERIC)
)
SELECT AVG(value) AS treating_zero_as_valid,
       AVG(NULLIF(value, 0)) AS treating_zero_as_missing
FROM readings;
```

The results are `100/3` (approximately `33.33`) and `50`, respectively. Which result to choose depends on the real meaning of 0.

**Exercise 5:** `0` could be a valid ratio or a fallback replacing `NULL` caused by a zero denominator, missing denominator, or missing numerator. Use `CASE` to return labels `valid`, `zero_denominator`, `missing_denominator`, and `missing_numerator` while keeping the ratio itself `NULL` when undefined.

**Exercise 6:** The ratio of totals is `60/6 = 10`; the average of row ratios is `AVG(5, NULL, 5) = 5`; if the `orders = 0` row is excluded from **both numerator and denominator**, the ratio of totals is `(10+20)/(2+4) = 5`. The numbers differ because the aggregation and row-selection policies differ.

`NULLIF` is concise yet strongly influences data meaning: it can convert "missing" sentinels into `NULL` for consistent SQL handling, or turn a zero denominator into `NULL` to express undefined division. When using it in reports, always verify whether `0` is a real value or a missing marker, and whether you need to preserve the reason an outcome became `NULL`.
