# ABS, ROUND, CEILING, FLOOR, and Common Numeric Functions

In SQL, mathematical expressions are not just for addition, subtraction, multiplication, and division. They also help compute **absolute deviation**, **monetary rounding**, **converting item counts into container quantities**, **threshold checks**, **determining positive/negative direction**, and handling calculations with square roots or exponentiation.

For example, an order has 23 items and each box holds 6 items. Division yields roughly 3.83 boxes, yet the business needs **4 whole boxes** to pack everything. The `CEILING` function fits that rule. In another report, when computing average totals, you must decide whether to round **each line before summing** or **only round the final total**; the two approaches can produce different results. And when measuring deviation from a target, the positive or negative sign might not matter: `ABS` returns the magnitude of the deviation.

This lesson belongs to **Database SQL → Expressions and Functions**. The practice SQL statements use **PostgreSQL**, while distinguishing key differences in functions, numeric types, and rounding rules across DBMSs.

## 1. Map of Common Numeric Functions

| Function | Meaning | PostgreSQL Example | Result |
| --- | --- | --- | --- |
| `ABS(x)` | Absolute value of `x` | `ABS(-12.5)` | `12.5` |
| `ROUND(x)` | Round to nearest integer | `ROUND(12.6::NUMERIC)` | `13` |
| `ROUND(x, d)` | Round to `d` decimal places for `NUMERIC` | `ROUND(12.345::NUMERIC, 2)` | `12.35` |
| `CEILING(x)` or `CEIL(x)` | Smallest integer **greater than or equal to** `x` | `CEIL(12.1)` | `13` |
| `FLOOR(x)` | Largest integer **less than or equal to** `x` | `FLOOR(12.9)` | `12` |
| `TRUNC(x, d)` | Truncate excess decimal digits of `NUMERIC` toward 0 | `TRUNC(12.349::NUMERIC, 2)` | `12.34` |
| `MOD(a,b)` | Remainder of division | `MOD(17, 5)` | `2` |
| `SIGN(x)` | Sign of number: negative, 0, positive | `SIGN(-8::NUMERIC)` | `-1` |
| `POWER(a,b)` | Exponentiation `a` to the power of `b` | `POWER(2::NUMERIC, 3)` | `8` |
| `SQRT(x)` | Non-negative square root | `SQRT(81::NUMERIC)` | `9` |
| `EXP(x)` | Exponential function base `e` | `EXP(0::NUMERIC)` | `1` |
| `LN(x)` | Natural logarithm, for `x > 0` | `LN(1::NUMERIC)` | `0` |
| `LOG(x)` | In PostgreSQL, base-10 logarithm with one argument | `LOG(100::NUMERIC)` | `2` |

Function names may look similar across DBMSs, but **argument types, argument counts, rounding rules, result types, and valid value domains** do not always match.

### Numeric Functions in SELECT Expressions

A function can accept constants, columns, or expressions as arguments:

```sql
SELECT
    ABS(-7)                AS magnitude,
    ROUND(15.678::NUMERIC, 2) AS rounded_value,
    CEILING(15.1)          AS rounded_up,
    FLOOR(15.9)            AS rounded_down;
```

In PostgreSQL, a `SELECT` without `FROM` can return a single row containing the results above. When a table column name is passed as an argument, the function is applied to each matching row's value in the query.

## 2. Preparing Data to Observe Results

Use a **PostgreSQL practice database** and run the following statements in the same session. The `numeric_functions_lab` table is a **temporary table** and exists only for the session. If a table with the same name already exists, start a new session or rename the table before re-running.

```sql
CREATE TEMP TABLE numeric_functions_lab (
    sample_id     INTEGER PRIMARY KEY,
    measured      NUMERIC(12, 4),
    target_value  NUMERIC(12, 4),
    label         TEXT NOT NULL
);

INSERT INTO numeric_functions_lab (
    sample_id, measured, target_value, label
)
VALUES
    (1, -12.3450, -10.0000, 'Negative value'),
    (2,   8.1550,  10.0000, 'Near target'),
    (3,  -0.2500,   0.0000, 'Small negative'),
    (4,   0.0000,   0.0000, 'Zero'),
    (5,  23.5000,  20.0000, 'Half unit'),
    (6,   0.0050,   0.0000, 'Very small number'),
    (7,      NULL,  15.0000, 'Missing measurement'),
    (8, 1234.5670, 1200.0000, 'Large value');

SELECT sample_id, label, measured, target_value
FROM numeric_functions_lab
ORDER BY sample_id;
```

The dataset includes negative numbers, positive numbers, zero, an exact half-unit value, a tiny decimal fraction, and `NULL`. This lets you observe how functions behave in both typical and boundary cases.

## 3. ABS: Getting the Absolute Value

**`ABS(x)`** returns the magnitude of `x` without retaining a negative sign. For ordinary real numbers:

\[
|x| =
\begin{cases}
-x & \text{when } x < 0\\
x & \text{when } x \ge 0
\end{cases}
\]

Example:

```sql
SELECT ABS(-9::NUMERIC) AS negative_input,
       ABS(9::NUMERIC)  AS positive_input,
       ABS(0::NUMERIC)  AS zero_input;
```

The results are `9`, `9`, and `0`, respectively.

### Computing Absolute Deviation from Target

In the practice table, `measured - target_value` retains the direction of deviation. `ABS(measured - target_value)` retains only the **numerical distance** between the two values:

```sql
SELECT sample_id,
       measured,
       target_value,
       measured - target_value AS signed_difference,
       ABS(measured - target_value) AS absolute_difference
FROM numeric_functions_lab
ORDER BY sample_id;
```

Selected rows:

| `sample_id` | `measured` | `target_value` | Signed difference | Absolute difference |
| ---: | ---: | ---: | ---: | ---: |
| 1 | -12.3450 | -10.0000 | -2.3450 | 2.3450 |
| 2 | 8.1550 | 10.0000 | -1.8450 | 1.8450 |
| 3 | -0.2500 | 0.0000 | -0.2500 | 0.2500 |
| 4 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| 5 | 23.5000 | 20.0000 | 3.5000 | 3.5000 |
| 7 | `NULL` | 15.0000 | `NULL` | `NULL` |

If the system requires measurements to differ from the target by at most 2 units:

```sql
SELECT sample_id, measured, target_value
FROM numeric_functions_lab
WHERE ABS(measured - target_value) <= 2
ORDER BY sample_id;
```

With the sample data, the matching rows are **2, 3, 4, and 6**. Row 7 is not selected because `ABS(NULL)` returns `NULL`; comparing with `NULL` yields UNKNOWN, so `WHERE` filters the row out.

Using `ABS` is appropriate when the business cares about **magnitude of deviation regardless of direction**. If you need to distinguish "above target" from "below target", keep the signed difference expression as well.

### Absolute Value Does Not Give Integer Types Infinite Range

For signed integer types, the most negative value has a larger magnitude than the largest positive value of the same type. In PostgreSQL, a 32-bit `INTEGER` ranges from `-2147483648` to `2147483647`.

The following example **intentionally causes an overflow error**:

```sql
-- Do not run inside the same transaction as other practice statements:
SELECT ABS('-2147483648'::INTEGER);
```

The magnitude `2147483648` does not fit in `INTEGER`. If that result is needed, widen the operand type before calling the function:

```sql
SELECT ABS('-2147483648'::INTEGER::BIGINT) AS magnitude;
```

The result is `2147483648`. Casting **after** `ABS` overflows does not prevent the error. The same principle applies to multiplications or additions whose intermediate type is too narrow.

## 4. ROUND: Rounding to Desired Precision

**`ROUND`** picks a value close to the original number according to the rounding level. In PostgreSQL, for `NUMERIC` you can use:

```sql
ROUND(number)
ROUND(number, decimal_places)
```

Where `decimal_places` specifies the rounding position:

- `2`: keep two digits after the decimal point.
- `1`: keep one digit after the decimal point.
- `0`: round to the units place.
- `-1`: round to the tens place.
- `-2`: round to the hundreds place.

Example:

```sql
SELECT
    ROUND(1234.567::NUMERIC,  2) AS two_decimals,
    ROUND(1234.567::NUMERIC,  1) AS one_decimal,
    ROUND(1234.567::NUMERIC,  0) AS whole_number,
    ROUND(1234.567::NUMERIC, -1) AS nearest_ten,
    ROUND(1234.567::NUMERIC, -2) AS nearest_hundred;
```

The results are `1234.57`, `1234.6`, `1235`, `1230`, and `1200`, respectively.

### ROUND per Row

```sql
SELECT sample_id,
       measured,
       ROUND(measured, 2) AS rounded_to_2,
       ROUND(measured, 0) AS rounded_to_0
FROM numeric_functions_lab
ORDER BY sample_id;
```

Key results:

| `measured` | `ROUND(measured,2)` | `ROUND(measured,0)` |
| ---: | ---: | ---: |
| -12.3450 | -12.35 | -12 |
| 8.1550 | 8.16 | 8 |
| -0.2500 | -0.25 | 0 |
| 0.0000 | 0.00 | 0 |
| 23.5000 | 23.50 | 24 |
| 0.0050 | 0.01 | 0 |
| `NULL` | `NULL` | `NULL` |
| 1234.5670 | 1234.57 | 1235 |

### Midpoint Rounding Rules

When a value lies **exactly halfway between two candidate results**, the DBMS needs a tie-breaking rule.

For **`NUMERIC` in PostgreSQL**, the rule is **round half away from zero**.

```sql
SELECT
    ROUND(2.5::NUMERIC)        AS positive_half, -- 3
    ROUND(-2.5::NUMERIC)       AS negative_half, -- -3
    ROUND(1.245::NUMERIC, 2)   AS positive_tie,  -- 1.25
    ROUND(-1.245::NUMERIC, 2)  AS negative_tie;  -- -1.25
```

Other rules exist, such as *round half to even* (preferring an even last digit) and *round half toward zero*. Therefore, do not assume every DBMS, numeric type, and environment rounds the same way as PostgreSQL `NUMERIC`.

### ROUND Is Not the Same as Display Formatting

The `ROUND` function produces **an expression value** according to mathematical rules. By contrast, a UI showing only two decimal places may change **presentation** without changing the stored value.

Example:

```sql
SELECT ROUND(12.345::NUMERIC, 2) AS rounded_result;
```

When storing into a `NUMERIC(p,2)` column, the DBMS also applies precision/scale checks on the target type. `ROUND(number,2)` only picks the value rounded to two digits; it does not verify that the value fits the storage column's range.

## 5. CEILING and FLOOR: Always Taking the Upper or Lower Bound

These two functions use **order on the number line**, not decimal truncation:

- **`CEILING(x)`** (or `CEIL(x)`): smallest integer **≥ x**.
- **`FLOOR(x)`**: largest integer **≤ x**.

Visual intuition:

```text
             -3         -2         -1          0          1          2          3
──────────────┼──────────┼──────────┼───────────┼──────────┼──────────┼──────────
                 ↑ -2.3
             FLOOR = -3, CEIL = -2

                                                          ↑ 1.2
                                                   FLOOR = 1, CEIL = 2
```

Example:

```sql
SELECT
    CEILING(12.1::NUMERIC) AS positive_ceiling,
    FLOOR(12.9::NUMERIC)   AS positive_floor,
    CEILING(-12.9::NUMERIC) AS negative_ceiling,
    FLOOR(-12.1::NUMERIC)   AS negative_floor;
```

Results: `13`, `12`, `-12`, `-13`.

### Comparing on the Same Set of Numbers

| Value `x` | `FLOOR(x)` | `CEILING(x)` | `ROUND(x::NUMERIC)` |
| ---: | ---: | ---: | ---: |
| 2.1 | 2 | 3 | 2 |
| 2.5 | 2 | 3 | 3 |
| 2.9 | 2 | 3 | 3 |
| -2.1 | -3 | -2 | -2 |
| -2.5 | -3 | -2 | -3 |
| -2.9 | -3 | -2 | -3 |
| 0 | 0 | 0 | 0 |

Common confusion: for negative numbers, **`CEILING(-2.9) = -2`**, because `-2` is the smallest integer greater than or equal to `-2.9`. And **`FLOOR(-2.1) = -3`**, because `-3` is the largest integer less than or equal to `-2.1`.

### Application 1: Computing Boxes Required

A box holds at most 6 items, and an order has 23 items. Minimum boxes:

\[
\text{boxes} = \left\lceil \frac{23}{6} \right\rceil = 4
\]

In PostgreSQL:

```sql
SELECT CEILING(23::NUMERIC / 6) AS required_boxes;
```

The result is **4**.

If you write `CEILING(23 / 6)`, PostgreSQL performs integer division first to get `3`; then `CEILING(3)` remains `3`. **You must convert at least one operand to a decimal-preserving type before dividing**.

If the order has 0 items, `CEILING(0::NUMERIC / 6) = 0`. This formula works when quantity is non-negative and capacity per box is positive. Validate these conditions in the application or input data.

### Application 2: Rounding Up or Down to a Step Size

Suppose a value must be rounded **up to the nearest multiple of 50**:

\[
\text{rounded\_up} = \left\lceil \frac{x}{50} \right\rceil \times 50
\]

```sql
SELECT CEILING(123::NUMERIC / 50) * 50 AS rounded_up; -- 150
```

To round **down to the nearest multiple of 50**:

```sql
SELECT FLOOR(123::NUMERIC / 50) * 50 AS rounded_down; -- 100
```

Both formulas follow **number-line mathematical ordering**. For negative numbers, `CEILING` moves toward positive infinity and `FLOOR` moves toward negative infinity; if business logic requires "drop the fraction toward zero", use a different rule.

## 6. TRUNC: Truncating Decimal Digits Instead of Nearest Rounding

**`TRUNC`** drops digits beyond the requested position; for negative numbers, it moves **toward 0**, not toward negative infinity.

In PostgreSQL:

```sql
SELECT
    TRUNC(12.987::NUMERIC, 2)    AS positive_trunc, -- 12.98
    TRUNC(-12.987::NUMERIC, 2)   AS negative_trunc, -- -12.98
    TRUNC(12.987::NUMERIC)       AS positive_int,   -- 12
    TRUNC(-12.987::NUMERIC)      AS negative_int;   -- -12
```

Comparing on the same value:

```sql
SELECT
    ROUND(-2.79::NUMERIC, 0) AS rounded,  -- -3
    TRUNC(-2.79::NUMERIC, 0) AS truncated, -- -2
    CEIL(-2.79::NUMERIC)     AS ceiling,   -- -2
    FLOOR(-2.79::NUMERIC)    AS floored;   -- -3
```

| Function | `2.79` | `-2.79` |
| --- | ---: | ---: |
| `ROUND(x)` | 3 | -3 |
| `TRUNC(x)` | 2 | -2 |
| `CEILING(x)` | 3 | -2 |
| `FLOOR(x)` | 2 | -3 |

In short:

- `ROUND`: chooses the nearest level per rounding rules.
- `TRUNC`: drops unwanted digits, moving toward 0.
- `CEILING`: moves toward the upper level on the number line.
- `FLOOR`: moves toward the lower level on the number line.

Truncating decimals can be a valid business requirement, but **do not substitute `TRUNC` for `ROUND`** when nearest rounding is required.

### TRUNC with Negative Digit Counts

PostgreSQL supports truncating to tens or hundreds for `NUMERIC`:

```sql
SELECT
    TRUNC(1234.567::NUMERIC, -1) AS truncated_tens,     -- 1230
    TRUNC(1234.567::NUMERIC, -2) AS truncated_hundreds, -- 1200
    TRUNC(-1234.567::NUMERIC, -2) AS negative_hundreds; -- -1200
```

Truncation syntax and function names differ by DBMS: MySQL has `TRUNCATE(x,d)`, Oracle has `TRUNC`, while SQL Server commonly uses `ROUND(x,d,1)` for truncation.

## 7. SIGN: Determining Negative, Positive, or Zero

**`SIGN(x)`** returns:

- `-1` when `x < 0`;
- `0` when `x = 0`;
- `1` when `x > 0`.

```sql
SELECT
    SIGN(-10::NUMERIC) AS negative_sign,
    SIGN(0::NUMERIC)   AS zero_sign,
    SIGN(10::NUMERIC)  AS positive_sign;
```

Results: `-1`, `0`, `1`.

Application on the measurement table:

```sql
SELECT sample_id,
       measured - target_value AS difference,
       SIGN(measured - target_value) AS direction
FROM numeric_functions_lab
ORDER BY sample_id;
```

The convention might be: `-1` means below target, `0` means on target, `1` means above target. If either value is missing, `SIGN(NULL)` returns `NULL`; the system should not default an unknown deviation to "on target".

When you want text labels instead of `-1/0/1`:

```sql
SELECT sample_id,
       CASE
           WHEN measured IS NULL OR target_value IS NULL
               THEN 'Insufficient data'
           WHEN measured < target_value THEN 'Lower'
           WHEN measured > target_value THEN 'Higher'
           ELSE 'On target'
       END AS comparison_label
FROM numeric_functions_lab
ORDER BY sample_id;
```

`CASE` fits explicit business branches, while `SIGN` is useful when a compact numeric indicator is needed for downstream processing.

## 8. MOD: Modulo Division

**`MOD(a,b)`** returns the remainder after dividing `a` by `b` for numeric types supported by the DBMS. In PostgreSQL:

```sql
SELECT
    MOD(17, 5) AS remainder_17_5, -- 2
    MOD(12, 4) AS remainder_12_4, -- 0
    MOD(-7, 3) AS remainder_neg_7; -- -1
```

For integers in PostgreSQL, the `%` operator also performs modulo division:

```sql
SELECT 17 % 5 AS remainder;
```

### Application: Checking Even and Odd Numbers

```sql
SELECT sample_id,
       CASE
           WHEN MOD(sample_id, 2) = 0 THEN 'Even'
           ELSE 'Odd'
       END AS parity
FROM numeric_functions_lab
ORDER BY sample_id;
```

If `sample_id` is always a non-`NULL` integer, checking whether the remainder equals 0 classifies rows into even/odd groups.

### Application: Distributing Work Evenly

Suppose 17 records are split into batches of 5 records:

```sql
SELECT
    17 / 5 AS full_groups,
    MOD(17, 5) AS remaining_records;
```

In PostgreSQL, integer division `17 / 5` gives `3`, and the remainder is `2`. If another batch must be allocated for the remaining two records, total batches needed is `CEIL(17::NUMERIC / 5) = 4`.

**Note:** the sign of the remainder with negative operands can be confusing, and rules vary across languages and systems. If an application needs a cyclic index strictly in `0..n-1`, design an expression to handle negative remainders rather than assuming `MOD(negative,n)` is always non-negative.

The divisor of `MOD` must be non-zero. `MOD(17,0)` is also invalid; when the divisor can be 0, validate it or use `NULLIF` per business intent.

## 9. POWER, SQRT, EXP, and LOG: Advanced Mathematical Functions

These functions appear in finance, statistics, growth calculations, measurement models, and scientific analytics.

### POWER: Exponentiation

```sql
SELECT
    POWER(2::NUMERIC, 3) AS two_cubed,
    POWER(10::NUMERIC, 2) AS ten_squared,
    POWER(1.05::NUMERIC, 3) AS growth_factor;
```

Results are `8`, `100`, and `1.157625`, respectively.

Example of a quantity growing by 5% per period over 3 periods:

\[
\text{future\_value} = \text{initial\_value}\times(1+0.05)^3
\]

```sql
SELECT ROUND(
           1000::NUMERIC * POWER(1.05::NUMERIC, 3),
           2
       ) AS value_after_three_periods;
```

The result is `1157.63`.

This is an **illustrative growth model**, not a universal formula for every interest rate type or compounding schedule. Define the periods and rounding rules for the specific problem.

### SQRT: Square Root

```sql
SELECT SQRT(81::NUMERIC) AS exact_square_root,
       ROUND(SQRT(2::NUMERIC), 4) AS approximate_square_root;
```

Results are `9` and approximately `1.4142` after rounding.

In the real number domain, the square root of a negative number is undefined. In PostgreSQL, `SQRT` on a negative number raises a domain error. If data can be negative, define a policy: reject, skip, or return `NULL` as required.

Domain-guarding example:

```sql
SELECT sample_id,
       measured,
       CASE
           WHEN measured >= 0 THEN SQRT(measured)
           ELSE NULL
       END AS square_root_if_valid
FROM numeric_functions_lab
ORDER BY sample_id;
```

If `measured IS NULL`, `measured >= 0` evaluates to UNKNOWN; `CASE` returns `NULL` via `ELSE`. For negative numbers, the result is also `NULL` but for a different reason. If you need to distinguish "missing value" from "out-of-domain value", include an extra status column.

### LN, LOG, and EXP

In PostgreSQL:

```sql
SELECT
    LN(1::NUMERIC) AS natural_log_of_one,
    LOG(100::NUMERIC) AS base10_log_of_hundred,
    EXP(0::NUMERIC) AS exponential_of_zero;
```

Results are `0`, `2`, and `1`, respectively.

- `LN(x)`: natural logarithm base `e`.
- `LOG(x)` with one argument in PostgreSQL: base-10 logarithm.
- `EXP(x)`: value of `e^x`.

PostgreSQL also supports `LOG(base, value)` for appropriate numeric types:

```sql
SELECT LOG(2::NUMERIC, 8::NUMERIC) AS logarithm_base_two;
```

The result is `3`.

**Valid domain:** real logarithms require positive arguments; `LN(0)`, `LN(-1)`, and `LOG(0)` are invalid in the standard real domain. Exponentials and powers can also produce values too large, causing overflow or exceeding numeric limits. Do not assume every numeric input is valid for every function.

**DBMS difference:** the name `LOG` is especially prone to confusion. In SQL Server, `LOG(x)` is the natural logarithm while base 10 uses `LOG10`; PostgreSQL uses `LN` for natural logarithm and single-argument `LOG` for base 10. Consult your DBMS documentation before porting formulas.

## 10. Computing Per-Row Columns and Multi-Row Aggregates

Numeric functions in `SELECT` can apply to **each row**, or combine with aggregate functions such as `SUM`, `AVG`, `MIN`, and `MAX`.

### Rounding Each Row

```sql
SELECT sample_id,
       measured,
       ROUND(measured, 2) AS rounded_measurement
FROM numeric_functions_lab
ORDER BY sample_id;
```

This computes one `ROUND` result per row, keeping the same number of rows (unless filtered by `WHERE`).

### Rounding After Aggregation

```sql
SELECT ROUND(AVG(measured), 2) AS rounded_average
FROM numeric_functions_lab;
```

`AVG(measured)` computes the average of non-`NULL` `measured` values, and then `ROUND` rounds the overall result. This produces a **single aggregated summary row**, not one result per input row.

### Rounding Before Aggregation

```sql
SELECT AVG(ROUND(measured, 2)) AS average_of_rounded_values
FROM numeric_functions_lab;
```

Here each value is rounded before `AVG` computes the mean. This differs from `ROUND(AVG(measured),2)` because execution order and intermediate digit counts differ.

An example clearly showing the difference:

```sql
WITH amounts(amount) AS (
    VALUES
        (1.005::NUMERIC),
        (1.005::NUMERIC)
)
SELECT
    ROUND(SUM(amount), 2) AS round_after_sum,
    SUM(ROUND(amount, 2)) AS sum_after_round
FROM amounts;
```

PostgreSQL results:

| `round_after_sum` | `sum_after_round` |
| ---: | ---: |
| 2.01 | 2.02 |

The value `1.005` rounds to `1.01` when rounded per line. Summing the raw values first yields `2.010`, which rounds to `2.01`. For invoices, taxes, and monetary amounts, specify **line-level vs. total-level rounding**, rather than changing order arbitrarily.

## 11. Practical Applications: Quantities, Currency, and Error Margins

### 11.1. Computing Box Counts with CEILING

Suppose a shipment line table has `quantity` and `units_per_box`:

```sql
WITH shipments(quantity, units_per_box) AS (
    VALUES (23, 6), (12, 6), (0, 6), (7, 4)
)
SELECT quantity,
       units_per_box,
       CEIL(
           quantity::NUMERIC / NULLIF(units_per_box, 0)
       ) AS required_boxes
FROM shipments;
```

The `required_boxes` results are `4`, `2`, `0`, `2`, respectively.

`NULLIF(units_per_box, 0)` turns a 0 denominator into `NULL` to avoid division by zero. However, a box capacity of 0 is invalid data; `NULL` merely signals "cannot compute", rather than fixing the bad input. Production applications should enforce `units_per_box > 0`.

### 11.2. Rounding Unit Prices and Line Totals

```sql
WITH line_items(unit_price, quantity) AS (
    VALUES
        (19.995::NUMERIC, 2),
        (12.345::NUMERIC, 3)
)
SELECT unit_price,
       quantity,
       ROUND(unit_price, 2) AS unit_price_rounded,
       ROUND(unit_price * quantity, 2) AS total_rounded
FROM line_items;
```

In the first row, rounding unit price first gives `20.00`, which multiplied by `2` yields `40.00`; whereas multiplying `19.995 × 2 = 39.990` and rounding the total yields `39.99`. Identical source data produces different totals under the two strategies.

Do not assume you must round at every intermediate step. Business rules may require keeping full precision on unit prices and rounding taxes or grand totals last; follow the defined rounding points.

### 11.3. Monitoring Deviation Within Tolerance

Example detecting measurements differing by more than 5% from target **when target is non-zero**:

```sql
SELECT sample_id,
       measured,
       target_value,
       ABS(measured - target_value)
           / NULLIF(ABS(target_value), 0) AS relative_error
FROM numeric_functions_lab
WHERE measured IS NOT NULL
  AND target_value IS NOT NULL
  AND target_value <> 0
ORDER BY sample_id;
```

Formula:

\[
\text{relative\_error}
= \frac{|\text{measured} - \text{target}|}{|\text{target}|}
\]

Using `ABS(target_value)` keeps the denominator positive even when target is negative. When target is 0, **relative error per this formula is undefined**; do not replace it with 0. A separate absolute-error rule can be used when target is 0 if allowed by business logic.

To retrieve measurements with relative error greater than 5%:

```sql
SELECT sample_id, measured, target_value
FROM numeric_functions_lab
WHERE measured IS NOT NULL
  AND target_value IS NOT NULL
  AND ABS(target_value) > 0
  AND ABS(measured - target_value)
          / NULLIF(ABS(target_value), 0) > 0.05
ORDER BY sample_id;
```

Keeping `NULLIF` ensures the expression never divides by 0 even if conditions or query plans are reorganized. The `0.05` threshold is illustrative only; select it according to measurement units and real requirements.

### 11.4. Rounding Days or Durations into Billing Blocks

A system may bill in 15-minute blocks, where **any positive fraction counts as a full block**. Assume duration is a non-negative number of minutes:

```sql
WITH usages(minutes_used) AS (
    VALUES (0), (1), (15), (16), (30), (31)
)
SELECT minutes_used,
       CEIL(minutes_used::NUMERIC / 15) AS billable_blocks
FROM usages
ORDER BY minutes_used;
```

The `billable_blocks` results are `0`, `1`, `1`, `2`, `2`, `3`, respectively. If policy enforces a minimum of one block even with zero usage, the formula changes; `CEILING` merely implements upward rounding for the chosen formula.

## 12. NULL, Data Types, and Out-of-Domain Values

### Numeric Functions and NULL

Most ordinary mathematical functions return `NULL` if a required argument is `NULL`:

```sql
SELECT
    ABS(NULL::NUMERIC) AS absolute_null,
    ROUND(NULL::NUMERIC, 2) AS round_null,
    CEIL(NULL::NUMERIC) AS ceil_null,
    FLOOR(NULL::NUMERIC) AS floor_null;
```

All return `NULL`.

A `NULL` column does not automatically become 0 when passed into `ABS` or `ROUND`. If missing values must be replaced with a business default, write:

```sql
SELECT sample_id,
       COALESCE(ROUND(measured, 2), 0) AS display_value
FROM numeric_functions_lab
ORDER BY sample_id;
```

However, for row 7, this displays `0` even though **no measurement exists**. When that distinction matters, keeping `NULL` and returning a status column is clearer.

### NUMERIC and DOUBLE PRECISION Follow Different Rules

The `ROUND(x,2)` examples in this lesson use `NUMERIC` because exact decimals behave more predictably when specific decimal digits are required.

In PostgreSQL, `ROUND(double precision)` has a single-argument variant, whereas `ROUND(double precision, integer)` is not provided in the same way as `ROUND(numeric, integer)`. When two decimal places are needed:

```sql
SELECT ROUND(12.345::NUMERIC, 2) AS exact_numeric_round;

-- Convert a FLOAT value to NUMERIC before passing the second argument:
SELECT ROUND(12.345::DOUBLE PRECISION::NUMERIC, 2)
       AS converted_float_round;
```

Converting from floating point to numeric does not recover the exact original decimal value if binary representation error already occurred. When exact monetary calculation is needed, use `NUMERIC`/`DECIMAL` consistently for inputs and related operations.

At exact midpoints between rounding levels, PostgreSQL `ROUND(numeric)` rounds away from 0; `ROUND(double precision)` typically follows system library rounding and may break ties differently. When SQL runs across environments, specify argument types and rounding policies explicitly, especially at boundary values.

### Overflow and Valid Domains

Cases to check before calling functions or casting:

- `ABS` on the minimum negative integer can overflow if the result remains in the same integer type.
- `POWER` and `EXP` can return values too large for the result type.
- `SQRT` on negative numbers and `LN`/`LOG` on non-positive numbers are invalid in the standard real domain.
- `MOD(a, 0)` and division by 0 are invalid.
- Rounded values can still exceed a `NUMERIC(p,s)` column's range when stored.

For example, in a `NUMERIC(5,2)` column, the largest positive storable value is normally `999.99`. The value `999.995` rounds to `1000.00` when coerced to scale 2 and overflows the column range in PostgreSQL. To handle this, decide whether the value is business-valid before choosing to widen precision or reject the input.

## 13. Numeric Function Comparison Across SQL DBMSs

| Need | PostgreSQL | MySQL | SQL Server | Oracle Database | SQLite |
| --- | --- | --- | --- | --- | --- |
| Absolute value | `ABS(x)` | `ABS(x)` | `ABS(x)` | `ABS(x)` | `ABS(x)` |
| Round | `ROUND(x,d)` for `NUMERIC` | `ROUND(x,d)` | `ROUND(x,d)` | `ROUND(x,d)` | `ROUND(x,d)` |
| Round up | `CEIL(x)` / `CEILING(x)` | `CEIL(x)` / `CEILING(x)` | `CEILING(x)` | `CEIL(x)` | `ceil(x)` / `ceiling(x)` when math functions are enabled |
| Round down | `FLOOR(x)` | `FLOOR(x)` | `FLOOR(x)` | `FLOOR(x)` | `floor(x)` when math functions are enabled |
| Truncate decimals | `TRUNC(x,d)` for `NUMERIC` | `TRUNCATE(x,d)` | `ROUND(x,d,1)` | `TRUNC(x,d)` | `trunc(x)` may exist when math functions are enabled; check build support |
| Remainder | `MOD(a,b)` or `a % b` | `MOD(a,b)` or `a % b` | `a % b` | `MOD(a,b)` | `a % b` |
| Natural logarithm | `LN(x)` | `LN(x)` | `LOG(x)` | `LN(x)` | `ln(x)` when math functions are enabled |
| Base-10 logarithm | `LOG(x)` | `LOG10(x)` | `LOG10(x)` | `LOG(10,x)` or `LOG(10, x)` per version/syntax | `log10(x)` or `log(x)` when math functions are enabled |

This table highlights that **you cannot port function names and parameters verbatim across all DBMSs**. Specifics depend on version, data types, SQL configuration, and installed extensions.

A few notable details:

- **PostgreSQL** supports both `CEIL` and `CEILING`; `ROUND(numeric,d)` uses exact decimals and rounds ties away from 0.
- **MySQL** supports `ROUND`, `TRUNCATE`, and `CEIL`; rounding behavior can depend on exact vs. approximate numeric types.
- **SQL Server** uses `CEILING` and provides `ROUND(value, decimals, 1)` to truncate rather than round by default. Single-argument `LOG` denotes the natural logarithm.
- **Oracle** uses `CEIL` and `TRUNC` for numbers; distinguish `TRUNC(number)` from the `TRUNC(date)` variant when passing dates.
- **SQLite** uses dynamic typing. Extra math functions like `ceil`, `floor`, `ln`, and `log` depend on whether SQLite was compiled with math functions enabled; not all builds include them. SQLite's `ROUND` handles numbers differently from PostgreSQL's exact `NUMERIC`.

Another difference outside function names: **integer division**. For example, in PostgreSQL `23 / 6` yields `3`, so wrapping it in `CEIL` afterward cannot yield `4`. Cast before dividing or design an integer division formula suited to the DBMS.

## 14. Diagnosing Common Calculation Bugs

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `CEILING(23 / 6)` returns 3 instead of 4 | Integer division dropped the decimal part | Cast one operand to `NUMERIC` before dividing |
| `FLOOR(-2.1)` returns -3 instead of -2 | `FLOOR` moves toward negative infinity, not decimal truncation | Use `TRUNC` if moving toward 0 is required |
| `ROUND(-2.5::NUMERIC)` returns -3 | PostgreSQL `NUMERIC` rounds ties away from 0 | Choose the right type and verify business rounding rules |
| `ROUND(double precision, 2)` fails in PostgreSQL | No two-argument overload exists for `double precision` | Cast to `NUMERIC` when appropriate; understand prior precision error |
| `ABS` overflows on the most negative integer | Absolute value exceeds signed integer max | Widen operand type before calling `ABS` |
| `SQRT(x)` or `LN(x)` raises an error | Input is outside the valid domain | Validate inputs and define handling |
| Ratio is `NULL` after `NULLIF` | Zero denominator or missing input | Determine the cause; do not default `NULL = 0` |
| Monetary total is off by one cent | Line-level rounding differs from total-level rounding | Define rounding policy and apply consistently |
| `MOD(a,0)` raises an error | Modulo divisor is 0 | Validate condition or use `NULLIF` if `NULL` is appropriate |
| Logarithm differs from legacy system | `LOG` base varies across DBMSs | Choose `LN`, `LOG`, or `LOG10` per DBMS |
| SQL behaves differently on PostgreSQL vs. SQLite | SQLite has dynamic typing and build-dependent math functions | Verify types and available functions in the runtime environment |

## 15. Practice Exercises

Use the `numeric_functions_lab` temporary table from Section 2 to practice in PostgreSQL. Predict the results before running.

### Exercise 1. Absolute Value

Write a query returning `sample_id`, `measured`, `target_value`, and `absolute_difference = ABS(measured - target_value)`. Filter rows with absolute deviation **not exceeding 2**, ordered by `sample_id`.

Question: is the row with `measured IS NULL` returned? Why?

### Exercise 2. Rounding to Different Levels

For each row, generate three columns:

- `rounded_2`: `ROUND(measured,2)`.
- `rounded_0`: `ROUND(measured,0)`.
- `rounded_tens`: `ROUND(measured,-1)`.

Predict the results for `measured = -12.3450` and `1234.5670`.

### Exercise 3. Distinguishing CEILING, FLOOR, and TRUNC

Use the numbers `2.9`, `-2.9`, `0.1`, `-0.1` and compare:

```sql
SELECT
    value,
    CEIL(value) AS ceiling_value,
    FLOOR(value) AS floor_value,
    TRUNC(value) AS truncated_value
FROM (
    VALUES
        (2.9::NUMERIC),
        (-2.9::NUMERIC),
        (0.1::NUMERIC),
        (-0.1::NUMERIC)
) AS v(value);
```

Explain why the three functions are not interchangeable for negative numbers.

### Exercise 4. Calculating Required Boxes

Each box holds 8 items. Compute required boxes for quantities `0`, `1`, `8`, `9`, `17`. Choose the right function and ensure division does not truncate fractions first.

### Exercise 5. Even/Odd Check

Write a query returning `sample_id` and a `number_group` column set to `'even'` if `sample_id` is even, `'odd'` if odd. Use `MOD`.

### Exercise 6. Line-Level vs. Total-Level Rounding

Given two values `1.005` and `1.005`:

1. Compute `ROUND(SUM(amount), 2)`.
2. Compute `SUM(ROUND(amount,2))`.
3. Explain why the results differ despite identical inputs.

### Exercise 7. Sign of Deviation

Use `SIGN(measured - target_value)` to produce a `direction` column. Then create a label column using `CASE`: `'below'`, `'equal'`, `'above'`, or `'unknown'` if data is missing.

### Exercise 8. Square Root and Logarithms

Compute:

```sql
SELECT SQRT(49::NUMERIC),
       POWER(3::NUMERIC, 4),
       LOG(1000::NUMERIC),
       LN(1::NUMERIC);
```

Identify which functions require positive (or non-negative) arguments in the real domain.

### Exercise 9. Rounding Prices to Multiples

A price `123` needs to be converted to:

- Nearest multiple of **50 above**.
- Nearest multiple of **50 below**.

Write two expressions using `CEIL` and `FLOOR`. Then test with `100` to verify a value that is already a multiple is not shifted incorrectly.

### Exercise 10. Numeric Types and Error Margins

Explain two differences:

1. `CEIL(23 / 6)` vs. `CEIL(23::NUMERIC / 6)` in PostgreSQL.
2. `ROUND(1.245::NUMERIC, 2)` vs. rounding a value stored as binary floating point.

For monetary data, which type would you choose and what rules would you specify for rounding timing?

## 16. Suggested Solutions

### Exercise 1

```sql
SELECT sample_id,
       measured,
       target_value,
       ABS(measured - target_value) AS absolute_difference
FROM numeric_functions_lab
WHERE ABS(measured - target_value) <= 2
ORDER BY sample_id;
```

The results include `sample_id` **2, 3, 4, 6**. `NULL` does not satisfy `<= 2` because the comparison evaluates to UNKNOWN.

### Exercise 2

```sql
SELECT sample_id,
       measured,
       ROUND(measured, 2) AS rounded_2,
       ROUND(measured, 0) AS rounded_0,
       ROUND(measured, -1) AS rounded_tens
FROM numeric_functions_lab
ORDER BY sample_id;
```

For `-12.3450`: results are `-12.35`, `-12`, `-10`. For `1234.5670`: results are `1234.57`, `1235`, `1230`.

### Exercise 3

`CEILING(2.9) = 3`, `FLOOR(2.9) = 2`, `TRUNC(2.9) = 2`. For `-2.9`: `CEILING = -2`, `FLOOR = -3`, `TRUNC = -2`. For `0.1`: `CEILING = 1`, `FLOOR = 0`, `TRUNC = 0`. For `-0.1`: `CEILING = 0`, `FLOOR = -1`, `TRUNC = 0`.

### Exercise 4

```sql
WITH quantities(quantity) AS (
    VALUES (0), (1), (8), (9), (17)
)
SELECT quantity,
       CEILING(quantity::NUMERIC / 8) AS boxes
FROM quantities
ORDER BY quantity;
```

Box counts: `0, 1, 1, 2, 3`.

### Exercise 5

```sql
SELECT sample_id,
       CASE
           WHEN MOD(sample_id, 2) = 0 THEN 'even'
           ELSE 'odd'
       END AS number_group
FROM numeric_functions_lab
ORDER BY sample_id;
```

### Exercise 6

```sql
WITH amounts(amount) AS (
    VALUES (1.005::NUMERIC), (1.005::NUMERIC)
)
SELECT ROUND(SUM(amount), 2) AS round_after_sum,
       SUM(ROUND(amount, 2)) AS sum_after_round
FROM amounts;
```

Results are `2.01` and `2.02`. Which choice is appropriate depends on the business rounding policy.

### Exercise 7

```sql
SELECT sample_id,
       SIGN(measured - target_value) AS direction,
       CASE
           WHEN measured IS NULL OR target_value IS NULL
               THEN 'unknown'
           WHEN measured < target_value THEN 'below'
           WHEN measured > target_value THEN 'above'
           ELSE 'equal'
       END AS direction_label
FROM numeric_functions_lab
ORDER BY sample_id;
```

### Exercise 8

The results are `7`, `81`, `3`, `0`. `SQRT` requires a **non-negative** input for a real square root; `LN` and `LOG` require **positive** inputs. `POWER` has specific domain rules for negative bases and non-integer exponents, as well as overflow risk for very large values.

### Exercise 9

```sql
SELECT CEIL(123::NUMERIC / 50) * 50 AS upper_multiple,
       FLOOR(123::NUMERIC / 50) * 50 AS lower_multiple;
```

Results are `150` and `100`. Replacing `123` with `100` returns `100` for both.

### Exercise 10

`23 / 6` in PostgreSQL uses integer division to yield `3`; `CEIL(3)` remains `3`. `23::NUMERIC / 6` keeps the fraction so `CEIL` returns `4`. `NUMERIC` is the appropriate choice when exact decimal representation and explicit digit/rounding rules are needed; binary floating point can carry approximation errors. For currency, you also need rules specifying **when to round, to how many decimal places, and how to break ties**.

When choosing a numeric function in SQL, first determine **the meaning of the result**: do you need absolute distance, nearest rounding, upper integer bound, lower integer bound, or simple digit truncation? Next check **data types, NULL values, negative signs, valid domains, and order of operations**. These details determine whether an expression produces accurate results on real-world data, not just on simple positive examples.
