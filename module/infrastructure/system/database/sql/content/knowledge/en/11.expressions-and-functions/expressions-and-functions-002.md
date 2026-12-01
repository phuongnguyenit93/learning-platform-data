# Integer Division, Decimal Division, and Modulo Remainder

Division appears frequently in SQL queries: calculating completion rates, average price per item, number of full boxes packed, leftover items, or checking whether an ID is even or odd. However, similar-looking statements can produce very different results depending on the **operand data types**, **operator used**, and **database management system**.

In PostgreSQL, the expression `5 / 2` returns **2** because both operands are integers, whereas `5.0 / 2` returns **2.5** because the calculation uses a decimal type. If you want the remainder, use `5 % 2` to get **1**. Those are the three core ideas of this **Database SQL → Expressions and Functions** lesson.

This lesson uses **PostgreSQL** consistently for practice. DBMSs such as MySQL, SQL Server, SQLite, and Oracle have notable differences, which are contrasted at the end. When porting examples to another system, do not assume the `/` operator always returns the same type and result.

## 1. Three Result Types to Distinguish

For two positive integers `a = 11` and `b = 4`:

| Need | PostgreSQL Example | Value | Interpretation |
| --- | --- | ---: | --- |
| Get **integer quotient** | `11 / 4` | 2 | There are 2 full groups of 4 units each |
| Get **decimal quotient** | `11::numeric / 4` | 2.75 | Exact ratio via decimal division |
| Get **remainder** | `11 % 4` | 3 | After 2 full groups, 3 units remain |

The **integer quotient** and **remainder** are related by the identity:

\[
11 = 4 \times 2 + 3
\]

In this positive-number example, we also have `0 <= 3 < 4`. Knowing both the integer quotient and remainder answers "how many full boxes can be packed and how many items are left over?". The decimal quotient answers a different question: "what is the ratio of 11 to 4?".

**Key takeaway:** in many DBMSs, the `/` symbol alone does not determine whether the result is an integer or a decimal. **The data types involved in the division** also affect the result.

## 2. Preparing Practice Data

In a dedicated PostgreSQL practice database, create the table `lab_division_batches_138`. The following snippet is for the **first run**, when the table does not yet exist:

~~~sql
CREATE TABLE lab_division_batches_138 (
    batch_id INTEGER PRIMARY KEY,
    finished_count INTEGER NOT NULL CHECK (finished_count >= 0),
    planned_count INTEGER NOT NULL CHECK (planned_count >= 0),
    item_count INTEGER NOT NULL CHECK (item_count >= 0),
    box_capacity INTEGER NOT NULL CHECK (box_capacity >= 0)
);

INSERT INTO lab_division_batches_138
    (batch_id, finished_count, planned_count, item_count, box_capacity)
VALUES
    (1, 3, 8, 11, 4),
    (2, 5, 5, 18, 6),
    (3, 0, 0,  0, 0),
    (4, 2, 3,  9, 4),
    (5, 1, 2,  5, 2);
~~~

The columns have the following meanings:

- `finished_count`: number of completed tasks in a batch.
- `planned_count`: number of planned tasks in that batch.
- `item_count`: number of items to be packed.
- `box_capacity`: capacity of one box, in number of items.

The table intentionally includes a row `batch_id = 3` with `planned_count = 0` and `box_capacity = 0` to illustrate a **zero denominator**. In a real packaging system, a capacity of 0 is usually invalid data and requires a rule such as `CHECK (box_capacity > 0)`. In this lesson, that row is allowed solely to observe how SQL handles it.

Inspect the initial data:

~~~sql
SELECT
    batch_id,
    finished_count,
    planned_count,
    item_count,
    box_capacity
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

| batch_id | finished_count | planned_count | item_count | box_capacity |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 8 | 11 | 4 |
| 2 | 5 | 5 | 18 | 6 |
| 3 | 0 | 0 | 0 | 0 |
| 4 | 2 | 3 | 9 | 4 |
| 5 | 1 | 2 | 5 | 2 |

All examples below only read data. No `UPDATE` or `DELETE` operations are needed to understand division.

## 3. Integer Division in PostgreSQL

### 3.1. Two Integer Operands Produce an Integer Quotient

~~~sql
SELECT
    11 / 4 AS a,
    10 / 2 AS b,
    3 / 8 AS c;
~~~

Results:

| a | b | c |
| ---: | ---: | ---: |
| 2 | 5 | 0 |

PostgreSQL selects division operators based on operand types. When both operands are integers such as `INTEGER`, integer division **discards the fractional part of the quotient via truncation toward zero**.

Therefore:

- `11 / 4 = 2`, not 2.75.
- `10 / 2 = 5`, because it divides evenly.
- `3 / 8 = 0`, because the true quotient lies between 0 and 1.

This is not a display rounding bug. **The fractional part was discarded during the calculation itself**.

### 3.2. Inspecting an Expression's Type

PostgreSQL provides the `pg_typeof(...)` function to inspect the result type:

~~~sql
SELECT
    pg_typeof(11 / 4) AS int_expression_type,
    pg_typeof(11.0 / 4) AS decimal_expression_type;
~~~

In this example, `11 / 4` has type `integer` and `11.0 / 4` has type `numeric`. The `pg_typeof` function is a PostgreSQL feature, not standard SQL syntax shared across all DBMSs.

Note: very large integers may be `BIGINT` or another numeric type; do not assume every division between columns named `count` has type `INTEGER`. Check the actual types of columns and expressions.

### 3.3. Negative Quotients

In PostgreSQL, integer division truncates **toward zero**, rather than always rounding down along the number line:

~~~sql
SELECT
    -5 / 2  AS negative_left,
     5 / -2 AS negative_right,
    -5 / -2 AS both_negative;
~~~

| negative_left | negative_right | both_negative |
| ---: | ---: | ---: |
| -2 | -2 | 2 |

For example, `-5 / 2` has a mathematical quotient of `-2.5`; truncating toward zero yields `-2`, whereas `FLOOR(-2.5)` yields `-3`. These two operations **differ** when the result is negative.

Do not call `FLOOR(a / b)` on an expression that has already undergone integer division to "recover" the fraction: by the time `FLOOR` is called, the fraction is already gone.

## 4. Decimal Division: Preserving Fractions for Ratios

### 4.1. Convert at Least One Operand to NUMERIC

In PostgreSQL, having at least one operand of an appropriate decimal type is enough for the division to use decimal arithmetic:

~~~sql
SELECT
    11.0 / 4 AS literal_decimal,
    CAST(11 AS NUMERIC) / 4 AS cast_function,
    11::numeric / 4 AS postgres_cast,
    11 / 4.0 AS decimal_denominator;
~~~

All four expressions have the **mathematical value 2.75**. The displayed digit formatting may vary depending on type, precision, and SQL client tool.

Two common ways to cast:

~~~sql
-- CAST: standard SQL syntax.
CAST(11 AS NUMERIC)

-- :: is PostgreSQL's shorthand cast syntax.
11::numeric
~~~

`NUMERIC` (or `DECIMAL` in many contexts) is suited for calculations requiring controlled decimal fractions, such as ratios and currency. `DOUBLE PRECISION` also supports fractional division, but it is a binary floating-point type and can introduce representation error for certain decimal fractions.

### 4.2. CAST Must Happen **Before** Division

Compare two easily confused expressions:

~~~sql
SELECT
    CAST(11 / 4 AS NUMERIC(10, 2)) AS cast_after_division,
    CAST(11 AS NUMERIC(10, 2)) / 4 AS cast_before_division;
~~~

Values:

| cast_after_division | cast_before_division |
| ---: | ---: |
| 2.00 | 2.75 |

The first expression evaluates `11 / 4` to **2** and only then converts **2** to a decimal type. The second converts `11` to a decimal before dividing, preserving the fractional part.

Diagram:

~~~text
CAST(11 / 4 AS NUMERIC)       CAST(11 AS NUMERIC) / 4
      |                                  |
      v                                  v
  11 / 4 -> 2                      11.0 / 4 -> 2.75
      |                                  |
      v                                  v
  2 -> 2.00                           2.75

Once integer division drops the fraction, CAST cannot recover it.
~~~

### 4.3. Writing Numbers with a Decimal Point

In a PostgreSQL example:

~~~sql
SELECT 3 / 8 AS integer_result,
       3.0 / 8 AS decimal_result;
~~~

`3 / 8` returns **0**; `3.0 / 8` returns **0.375**.

In PostgreSQL, the literal `3.0` is inferred as `NUMERIC`. For applications sending parameters from Java/JDBC or an ORM, the **actual parameter type** is what must be checked. Do not merely change UI number formatting and assume the database used decimal division.

### 4.4. Calculating Percentages

A common mistake:

~~~sql
SELECT 100 * 3 / 8 AS percent_wrong;
~~~

In PostgreSQL, all three operands are integers. The multiplication produces `300`, and then `300 / 8` performs integer division to yield **37**. The mathematically accurate ratio is **37.5%**.

Write:

~~~sql
SELECT
    100.0 * 3 / 8 AS percent_decimal,
    ROUND(100.0 * 3 / 8, 2) AS percent_rounded;
~~~

Both have value **37.5**, and `percent_rounded` is rounded to two decimal places (commonly displayed as `37.50`).

When computing ratios, move the calculation into the decimal domain **before the first division**.

## 5. Modulo Remainder with the % Operator and MOD Function

### 5.1. What Is a Remainder?

In positive integer division, the integer quotient `q` and remainder `r` satisfy:

\[
a = b \times q + r,\quad 0 \le r < b \;(b>0)
\]

Example:

\[
11 = 4 \times 2 + 3
\]

In PostgreSQL:

~~~sql
SELECT
    11 / 4 AS whole_groups,
    11 % 4 AS remaining_items;
~~~

The result is **2 full groups** and **3 remaining units**.

The `%` operator returns the **remainder**, not a percent sign in SQL. To convert a ratio to a percentage, multiply by `* 100`; writing `%` in SQL is an entirely different operation.

### 5.2. Using MOD

PostgreSQL also has the `mod(a, b)` function:

~~~sql
SELECT
    11 % 4 AS remainder_operator,
    MOD(11, 4) AS remainder_function;
~~~

Both return **3**. With `NUMERIC`, PostgreSQL also supports remainders with fractional parts:

~~~sql
SELECT MOD(11.5::numeric, 4::numeric) AS decimal_remainder;
~~~

The result is **3.5**, because `11.5 = 4 × 2 + 3.5`. Not every DBMS allows `%` to behave identically across all decimal types; use syntax supported by that DBMS's documentation.

### 5.3. Checking Even/Odd

For non-negative integer IDs:

~~~sql
SELECT
    12 % 2 AS even_remainder,
    13 % 2 AS odd_remainder;
~~~

Results: `12 % 2 = 0`, `13 % 2 = 1`. From there:

~~~sql
SELECT batch_id, item_count
FROM lab_division_batches_138
WHERE item_count % 2 = 0
ORDER BY batch_id;
~~~

The batches with even `item_count` are **2** (18 items) and **3** (0 items). Zero is mathematically even because it is divisible by 2.

### 5.4. Grouping Work into Cycles

If you want to assign a cycle index from `0` to `3` for positive `batch_id` values, you can use:

~~~sql
SELECT
    batch_id,
    (batch_id - 1) % 4 AS cycle_index
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

| batch_id | cycle_index |
| ---: | ---: |
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 0 |

The cycle repeats every four IDs. Modulo-based bucketing is a **technical technique**, and does not guarantee equal actual workload or equal row counts per bucket when data distribution is uneven.

## 6. Remainder with Negative Numbers: Watch the Result Sign

In PostgreSQL, integer division **truncates toward zero** and the remainder keeps the **sign of the dividend** (when non-zero). Example:

~~~sql
SELECT
    -5 / 2 AS q1,
    -5 % 2 AS r1,
     5 / -2 AS q2,
     5 % -2 AS r2,
    -5 / -2 AS q3,
    -5 % -2 AS r3;
~~~

PostgreSQL results:

| Division | Integer Quotient | Remainder | Check |
| --- | ---: | ---: | --- |
| `-5 / 2` and `-5 % 2` | -2 | -1 | `(-2) × 2 + (-1) = -5` |
| `5 / -2` and `5 % -2` | -2 | 1 | `(-2) × (-2) + 1 = 5` |
| `-5 / -2` and `-5 % -2` | 2 | -1 | `2 × (-2) + (-1) = -5` |

This differs from some programming languages or mathematical modulo definitions that always require a non-negative remainder. If you use remainder to compute array indices or cyclic buckets, check whether negative numbers can appear.

For a **positive divisor** `b`, when you want to normalize the remainder into `0 ... b-1` in PostgreSQL, you can use:

~~~sql
SELECT MOD(MOD(-5, 4) + 4, 4) AS normalized_remainder;
~~~

The result is **3**. This is an explicit **normalization rule**, not the direct output of `-5 % 4` in PostgreSQL, which is `-1`.

## 7. Zero Denominator: Errors and Handling with NULLIF

In PostgreSQL, division by 0 raises an error:

~~~sql
-- WRONG: cannot divide by 0.
SELECT 5 / 0;
~~~

Similarly, modulo with a zero divisor is invalid:

~~~sql
-- WRONG: divisor of MOD is 0.
SELECT 5 % 0;
~~~

In practice, the denominator may come from a data column. If even a single row has a 0 denominator, a `SELECT` computing division across the entire table can fail, preventing you from receiving any of the remaining results.

### 7.1. Using NULLIF to Avoid Division by Zero

`NULLIF(x, y)` returns `NULL` if `x` equals `y`; otherwise it returns `x`. Therefore:

~~~sql
SELECT
    5 / NULLIF(0, 0) AS safe_integer_division,
    5.0 / NULLIF(0, 0) AS safe_decimal_division,
    5 % NULLIF(0, 0) AS safe_remainder;
~~~

All three expressions return **`NULL`** instead of raising a division-by-zero error. When the denominator is non-zero, `NULLIF(denominator, 0)` returns the denominator so division proceeds normally.

**Important:** `NULLIF` only prevents zero-denominator errors. It **does not automatically turn integer division into decimal division**:

~~~sql
SELECT
    3 / NULLIF(8, 0) AS still_integer,
    3.0 / NULLIF(8, 0) AS decimal_result;
~~~

The corresponding results are **0** and **0.375**. If a ratio is needed, handle both **data type** and **zero denominator**.

### 7.2. Should NULL Be Replaced with 0?

You can use `COALESCE` to replace `NULL` in the result:

~~~sql
SELECT
    COALESCE(5.0 / NULLIF(0, 0), 0) AS fallback_value;
~~~

The result is **0**, but this does not mean the true ratio is 0. Mathematically and in many business domains, division by 0 is **undefined**. If the application establishes a convention like "display 0% when data is insufficient," document that convention clearly; otherwise, keeping `NULL` or displaying a label like "Undefined" avoids conflating missing data with a zero outcome.

### 7.3. Preventing Zero Denominators at Table Design Time

If business rules state that box capacity **must always be positive**, define:

~~~sql
box_capacity INTEGER NOT NULL CHECK (box_capacity > 0)
~~~

This is a **column definition fragment**, not a complete SQL statement. It can be placed inside an appropriate `CREATE TABLE`. The practice table in Section 2 intentionally used `box_capacity >= 0` to observe bad data; production tables may need stricter constraints.

Only tighten constraints after inspecting and cleaning existing invalid rows. Do not blindly change 0 to 1 if "capacity of 1 item" is not factually valid for the business.

## 8. Applying to Packaging: Quotient, Remainder, and Boxes Needed

Suppose each box holds at most `box_capacity` items. We need to distinguish:

- **Full boxes**: integer quotient of `item_count / box_capacity`.
- **Leftover items**: remainder `item_count % box_capacity`.
- **Total boxes needed to hold everything**: if there are leftover items, an extra box is needed, meaning you must **round up** the decimal quotient.

### 8.1. Full Boxes and Leftover Items

~~~sql
SELECT
    batch_id,
    item_count,
    box_capacity,
    item_count / NULLIF(box_capacity, 0) AS full_boxes,
    item_count % NULLIF(box_capacity, 0) AS leftover_items
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

Results:

| batch_id | item_count | box_capacity | full_boxes | leftover_items |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 11 | 4 | 2 | 3 |
| 2 | 18 | 6 | 3 | 0 |
| 3 | 0 | 0 | `NULL` | `NULL` |
| 4 | 9 | 4 | 2 | 1 |
| 5 | 5 | 2 | 2 | 1 |

For batch 1, `11 / 4 = 2` and `11 % 4 = 3`: **2 full boxes** can be packed, with **3 items** left over. Batch 2 divides evenly, so there are no leftover items. Batch 3 has capacity 0 and no valid packing can be determined, so the expressions return `NULL`.

### 8.2. When Total Boxes Are Needed, Round Up

If leftover items are packed into one final box, the number of boxes required differs from the number of **full** boxes:

~~~sql
SELECT
    batch_id,
    item_count,
    box_capacity,
    CEIL(item_count::numeric / NULLIF(box_capacity, 0)) AS required_boxes
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

Expected results:

| batch_id | required_boxes |
| ---: | ---: |
| 1 | 3 |
| 2 | 3 |
| 3 | `NULL` |
| 4 | 3 |
| 5 | 3 |

`CEIL(...)` (*ceiling*) rounds **up to the nearest integer** on the decimal quotient. For example, `11 / 4` has a real quotient of 2.75, so 3 boxes are needed. If you compute `11 / 4` using integer division first and then call `CEIL`, the result remains 2 and you will **be short a box**.

Note: the formula above assumes items are of the same kind, up to `box_capacity` items fit per box, and there are no other dimension/weight constraints. Real-world packing problems can be more complex.

## 9. Applying to Completion Rates

A completion rate takes the form:

\[
\text{Completion Rate (\%)} =
\frac{\text{completed tasks}}{\text{planned tasks}} \times 100
\]

If both columns are `INTEGER` and you write:

~~~sql
SELECT
    batch_id,
    finished_count / NULLIF(planned_count, 0) AS ratio_wrong
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

The integer quotient for batch 1 is **0**, even though 3/8 of the work is actually complete. Batch 4 is `2 / 3 = 0`; batch 5 is `1 / 2 = 0`. Only batch 2 returns 1, because 5/5 divides evenly.

### 9.1. Move the Calculation to Decimal from the Start

~~~sql
SELECT
    batch_id,
    finished_count,
    planned_count,
    ROUND(
        100.0 * finished_count / NULLIF(planned_count, 0),
        2
    ) AS completion_percent
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

Results:

| batch_id | finished_count | planned_count | completion_percent |
| ---: | ---: | ---: | ---: |
| 1 | 3 | 8 | 37.50 |
| 2 | 5 | 5 | 100.00 |
| 3 | 0 | 0 | `NULL` |
| 4 | 2 | 3 | 66.67 |
| 5 | 1 | 2 | 50.00 |

Explanation:

1. `100.0` is a `NUMERIC` literal in PostgreSQL, so subsequent multiplication/division uses decimal arithmetic.
2. `NULLIF(planned_count, 0)` returns `NULL` for batch 3, avoiding a zero-denominator error.
3. `ROUND(..., 2)` rounds the decimal result to two digits after the decimal point.
4. For batch 4, `2 / 3` is `0.6666...`; multiplying by 100 gives `66.6666...`, which rounds to **66.67%**.

If you want the column as a `0...1` ratio instead of a percentage, omit multiplying by 100:

~~~sql
SELECT
    batch_id,
    ROUND(
        finished_count::numeric / NULLIF(planned_count, 0),
        4
    ) AS completion_ratio
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

For batch 1, the result is **0.3750**; for batch 4, **0.6667**. Percentage formatting rules in the UI must be consistent: do not multiply by 100 in SQL and then multiply by 100 again in the UI layer.

### 9.2. Aggregated Rate: SUM First or AVG of Individual Rates?

If you want the completion rate **across all tasks combined**, divide total completed tasks by total planned tasks:

~~~sql
SELECT
    ROUND(
        100.0 * SUM(finished_count)
        / NULLIF(SUM(planned_count), 0),
        2
    ) AS overall_completion_percent
FROM lab_division_batches_138;
~~~

With the sample data, total completed is `3 + 5 + 0 + 2 + 1 = 11`, and total planned is `8 + 5 + 0 + 3 + 2 = 18`. The overall rate is **61.11%**.

This differs from taking a simple average of each batch's rate: each batch has a different planned task count, so a small batch should not automatically carry the same weight as a large batch when the question asks for the **rate across all work**.

Another mistake is casting after summing and **already performing integer division**:

~~~sql
-- WRONG if a decimal ratio is needed:
SELECT CAST(SUM(finished_count) / SUM(planned_count) AS NUMERIC)
FROM lab_division_batches_138;
~~~

`SUM` of integer columns can produce a large integer type; dividing two integer-typed values in PostgreSQL still discards the fraction. Cast one side to `NUMERIC` before dividing or multiply by a `100.0` literal as shown in the rate query above.

## 10. ROUND, TRUNC, FLOOR, and CEIL Differ from Integer Division

A quotient with a fractional part does not always need to be displayed in full. PostgreSQL provides result-processing functions:

~~~sql
SELECT
    11::numeric / 4 AS exact_quotient,
    ROUND(11::numeric / 4, 1) AS rounded_one_digit,
    TRUNC(11::numeric / 4, 1) AS truncated_one_digit,
    FLOOR(11::numeric / 4) AS floor_value,
    CEIL(11::numeric / 4) AS ceiling_value;
~~~

| Expression | Result | Meaning |
| --- | ---: | --- |
| `11::numeric / 4` | 2.75 | Decimal quotient |
| `ROUND(11::numeric / 4, 1)` | 2.8 | Round to 1 decimal place |
| `TRUNC(11::numeric / 4, 1)` | 2.7 | Truncate to 1 decimal place |
| `FLOOR(11::numeric / 4)` | 2 | Largest integer not greater than 2.75 |
| `CEIL(11::numeric / 4)` | 3 | Smallest integer not less than 2.75 |

With negative numbers, the difference is even clearer:

~~~sql
SELECT
    -5 / 2 AS integer_division,
    TRUNC(-5::numeric / 2) AS truncate_decimal,
    FLOOR(-5::numeric / 2) AS floor_decimal,
    CEIL(-5::numeric / 2) AS ceiling_decimal;
~~~

| integer_division | truncate_decimal | floor_decimal | ceiling_decimal |
| ---: | ---: | ---: | ---: |
| -2 | -2 | -3 | -2 |

**Integer division** is the behavior of the `/` operator with two integer operands in PostgreSQL; `ROUND`, `TRUNC`, `FLOOR`, and `CEIL` are separate operations applied to an already-computed value. Do not mix them up when requirements specify "round to nearest", "round down", or "count full groups".

### NUMERIC Precision and Floating-Point Numbers

`NUMERIC`/`DECIMAL` is used when controlled decimal calculation is needed. Even so, non-terminating divisions like `1 / 3` still require finite precision when stored or displayed; `ROUND(..., 2)` sets the rounding level for reporting.

`REAL` and `DOUBLE PRECISION` are binary floating-point types. They are fast and useful in many scientific computations, but may not represent some decimal fractions like 0.1 exactly. For currency and reporting rates requiring explicit rounding rules, prefer data types and operations matching business precision requirements.

A practical note: multiplication or addition **between large integers** can overflow before the result is converted to decimal. For example, a percentage formula should use `100.0 * finished_count` or cast the counter early, rather than assuming `100 * finished_count` always fits within the integer range.

## 11. Operator Precedence and Parentheses Affect Results

The `*`, `/`, and `%` operators have higher precedence than `+` and `-` in basic arithmetic expressions; use **parentheses** whenever you need to make intent explicit.

Example of two different calculations in PostgreSQL:

~~~sql
SELECT
    5 / 2 * 2 AS divide_then_multiply,
    5 * 2 / 2 AS multiply_then_divide;
~~~

The results are **4** and **5**, respectively. In the first expression, `5 / 2` becomes **2** before multiplying by 2. In the second, `5 * 2` becomes **10** before dividing by 2, leaving no fraction to lose.

If the goal is a fractional expression, a clearer approach is:

~~~sql
SELECT
    (5::numeric / 2) * 2 AS preserved_fraction;
~~~

The result is **5**, because the division runs in decimal arithmetic.

Similarly, revenue-per-item formulas may need parentheses:

~~~sql
-- Average price for an order totaling 120 with 3 items.
SELECT
    120::numeric / 3 AS unit_price,
    (120::numeric + 30) / 3 AS unit_price_including_fee;
~~~

The corresponding results are **40** and **50**. If the fee of 30 applies **to the entire order**, placing it inside the numerator differs from adding a fee of 30 **per item**. An arithmetically valid SQL result is only meaningful if the formula reflects the real business rule.

## 12. Division and NULL

`NULL` in SQL represents a missing or unknown value. Most ordinary arithmetic expressions with a `NULL` operand return `NULL`:

~~~sql
SELECT
    8 / NULL::integer AS divided_by_null,
    NULL::integer / 2 AS null_numerator,
    8 % NULL::integer AS remainder_with_null;
~~~

All three columns evaluate to `NULL`. This is not a division-by-zero error: **0** is a concrete numeric value, whereas `NULL` is an absence of value.

With the sample expression:

~~~sql
SELECT
    finished_count::numeric / NULLIF(planned_count, 0) AS ratio
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

If `planned_count = 0`, the expression returns `NULL`. If `planned_count` allows `NULL` in another schema, the result can also be `NULL`, but for a **different business reason**: one is a zero denominator, the other is a missing denominator. To display specific messages for each case, use `CASE`:

~~~sql
SELECT
    batch_id,
    CASE
        WHEN planned_count = 0 THEN 'Not planned yet'
        ELSE 'Planned'
    END AS plan_status
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

The `CASE` example above only handles 0 because the sample column is declared `NOT NULL`. On real tables with nullable columns, add a `WHEN planned_count IS NULL` branch to separate unknown data.

## 13. Differences Across SQL DBMSs

There is no single rule for the `/` division operator across all DBMSs:

| DBMS | `5 / 2` typically yields | To get integer quotient | To get remainder | Notes |
| --- | ---: | --- | --- | --- |
| **PostgreSQL** | 2 if both operands are `INTEGER` | `5 / 2` | `5 % 2` or `MOD(5, 2)` | `5.0 / 2` gives 2.5; `::numeric` is PostgreSQL-specific cast syntax |
| **MySQL** | 2.5 (regular `/` division) | `5 DIV 2` | `5 % 2` or `MOD(5, 2)` | `DIV` is dedicated to integer quotient; types and rounding depend on operands |
| **SQL Server** | 2 if both operands are integers | Integer division via `/` with integer operands | `5 % 2` | Cast at least one operand to `DECIMAL` to keep the fraction |
| **SQLite** | 2 if both operands are integers | `5 / 2` | `5 % 2` | `5.0 / 2` gives 2.5; `%` operates using SQLite integer conversion |
| **Oracle Database** | 2.5 | Use `TRUNC(5 / 2)` to drop the fraction | `MOD(5, 2)` | `NUMBER` and `/` have semantics distinct from PostgreSQL integer division |

Example in **MySQL**:

~~~sql
SELECT
    5 / 2 AS decimal_quotient,
    5 DIV 2 AS integer_quotient,
    MOD(5, 2) AS remainder_value;
~~~

The resulting values are **2.5**, **2**, and **1**, respectively.

Example in **SQL Server**:

~~~sql
SELECT
    5 / 2 AS integer_quotient,
    CAST(5 AS DECIMAL(10, 2)) / 2 AS decimal_quotient,
    5 % 2 AS remainder_value;
~~~

The corresponding values are **2**, **2.5**, and **1**; displayed decimal precision depends on the result type.

The statements in the two examples just above are for **dialect comparison**, not to be combined into a script run on this lesson's PostgreSQL database. Additionally, some DBMSs have specific rules for division by zero, warnings, SQL modes, implicit casts, and remainder signs. Verify the specific DBMS's behavior before using results in reports or business logic.

## 14. Common Pitfalls

| Mistake or Misconception | Consequence | Fix |
| --- | --- | --- |
| `3 / 8` to compute a ratio in PostgreSQL | Returns 0 due to integer division | `3::numeric / 8` or `3.0 / 8` |
| `CAST(3 / 8 AS NUMERIC)` | Converts **0** to numeric; cannot recover 0.375 | Cast **before** dividing |
| `100 * finished_count / planned_count` with integers | Percentage has its fractional part truncated | `100.0 * finished_count / NULLIF(planned_count, 0)` |
| `item_count / box_capacity` to count **total** boxes needed | Misses the box holding leftover items | `CEIL(item_count::numeric / capacity)` when capacity > 0 |
| `item_count % 0` | Error because divisor is 0 | Validate data and use `NULLIF` if needed |
| `COALESCE(a / NULLIF(b, 0), 0)` then treating 0 as a true ratio | Masks invalid denominators | Only use a fallback value when business rules explicitly define it |
| Expecting `-5 % 2` to be 1 | Wrong in PostgreSQL: result is -1 | Check remainder sign conventions |
| Assuming `FLOOR(-5::numeric / 2)` equals integer division | `FLOOR(-2.5) = -3`, unlike `-5 / 2 = -2` | Distinguish flooring from truncation toward zero |
| `ROUND(5 / 2, 2)` to get 2.50 | Fraction is already lost before `ROUND`; may also fail function signature | `ROUND(5::numeric / 2, 2)` |
| Thinking `%` is a "percentage" operator | Returns remainder instead of ratio | Multiply by `* 100` after decimal division |
| Applying `5 / 2 = 2` to MySQL/Oracle | Different results across DBMSs | Check the SQL dialect, types, and appropriate syntax |

## 15. Practice Exercises

The exercises below use the `lab_division_batches_138` data from Section 2. Predict the results before checking the answers and running them on your practice database.

### Exercise 1 — Compare Division Results

Predict the four values:

~~~sql
SELECT
    9 / 4 AS a,
    9.0 / 4 AS b,
    9 % 4 AS c,
    CAST(9 / 4 AS NUMERIC(10, 2)) AS d;
~~~

**Answer:** `a = 2`, `b = 2.25`, `c = 1`, `d = 2.00`. Column `d` computed the integer quotient before casting.

### Exercise 2 — Preserve the Decimal Part of a Ratio

Write the division of `7` by `8` to obtain **0.875** instead of 0.

**Reference answer:**

~~~sql
SELECT 7::numeric / 8 AS ratio;
~~~

Or use `CAST(7 AS NUMERIC) / 8`.

### Exercise 3 — Full Boxes and Remainder

A batch has 23 items, and each box holds 5 items. How many full boxes are there and how many items remain?

**Answer:**

~~~sql
SELECT
    23 / 5 AS full_boxes,
    23 % 5 AS leftover_items;
~~~

The result is **4 full boxes** and **3 leftover items** because `23 = 5 × 4 + 3`. To hold all 23 items, **5 boxes** are needed.

### Exercise 4 — Completion Rate and Rounding

Write a query computing the completion percentage of each batch, rounded to two decimal places, handling `planned_count = 0`.

**Answer:**

~~~sql
SELECT
    batch_id,
    ROUND(
        100.0 * finished_count / NULLIF(planned_count, 0),
        2
    ) AS completion_percent
FROM lab_division_batches_138
ORDER BY batch_id;
~~~

The results are **37.50**, **100.00**, **NULL**, **66.67**, **50.00** for IDs 1–5.

### Exercise 5 — Why Is NULLIF Not Enough?

Someone writes:

~~~sql
SELECT 3 / NULLIF(8, 0) AS ratio;
~~~

The query runs without error, yet `ratio` is 0. Why? How do you fix it?

**Answer:** `NULLIF(8, 0)` returns integer 8; `3 / 8` is still PostgreSQL integer division. Convert one operand to decimal:

~~~sql
SELECT 3.0 / NULLIF(8, 0) AS ratio;
~~~

The result is **0.375**.

### Exercise 6 — Compare FLOOR, TRUNC, and Negative Integer Division

Predict:

~~~sql
SELECT
    -7 / 3 AS integer_result,
    TRUNC(-7::numeric / 3) AS truncated_result,
    FLOOR(-7::numeric / 3) AS floor_result,
    -7 % 3 AS remainder_result;
~~~

**Answer:** integer division **-2**, `TRUNC` **-2**, `FLOOR` **-3**, remainder **-1**. Check: `-7 = 3 × (-2) + (-1)`.

### Exercise 7 — Compute Overall Rate, Avoid Wrong Averaging

Using the sample table, calculate the completion rate across **all batches combined**, rather than averaging each batch's rate. Handle a zero total planned count.

**Answer:**

~~~sql
SELECT
    ROUND(
        100.0 * SUM(finished_count)
        / NULLIF(SUM(planned_count), 0),
        2
    ) AS overall_percent
FROM lab_division_batches_138;
~~~

The result is **61.11%**, because total completed is 11 out of total planned 18.

### Exercise 8 — Find Batches Needing an Extra Partial Box

Requirement: list batches where `box_capacity > 0` and at least one item remains after dividing by box capacity.

**Answer:**

~~~sql
SELECT batch_id, item_count, box_capacity
FROM lab_division_batches_138
WHERE box_capacity > 0
  AND item_count % box_capacity <> 0
ORDER BY batch_id;
~~~

The results are batches **1, 4, 5**. Batch 2 divides evenly, and batch 3 has no valid capacity. In production, if the division condition is nested inside a complex expression, using `NULLIF(box_capacity, 0)` or schema-level validation avoids relying on assumptions about predicate evaluation order.

### Exercise 9 — Distinguish Integer Quotient from Boxes Required

For batch 4 (9 items, 4 items/box), which result is appropriate when you need to know **how many boxes to prepare**?

~~~sql
SELECT
    9 / 4 AS whole_boxes,
    CEIL(9::numeric / 4) AS required_boxes;
~~~

**Answer:** `whole_boxes = 2` is the number of **full** boxes; `required_boxes = 3` is the number of boxes **needed** to hold all 9 items. The difference comes from business requirements, not a "syntax error" in SQL.

## 16. Quick Reference for Writing Division in SQL

| Goal | PostgreSQL Pattern | Meaning |
| --- | --- | --- |
| Integer quotient | `a / b` (both integers) | Truncates fractional part of quotient toward 0 |
| Decimal quotient | `a::numeric / b` | Preserves fractional part |
| Remainder | `a % b` or `MOD(a, b)` | Remainder after division |
| Avoid division by 0 | `a::numeric / NULLIF(b, 0)` | Returns NULL if b is 0 |
| Round ratio | `ROUND(a::numeric / NULLIF(b, 0), 2)` | Rounds to two decimal places |
| Number of full groups | `a / b` with non-negative integers a, b and positive b | Number of groups with full b units |
| Groups needed to hold all | `CEIL(a::numeric / NULLIF(b, 0))` | Rounds up, including a partial final group |
| Percentage | `100.0 * a / NULLIF(b, 0)` | Converts ratio to percentage units |

When writing division in SQL, ask yourself: **"What types are the operands? Do I want an integer quotient, a decimal quotient, or a remainder? Can the denominator be 0 or NULL? Does the result need rounding under a specific business rule?"** Answering these four questions in order prevents silent calculation bugs, especially in ratios, reports, unit prices, and data bucketing.
