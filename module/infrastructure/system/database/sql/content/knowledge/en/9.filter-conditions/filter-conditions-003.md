# BETWEEN, Inclusive Bounds, and Half-Open Intervals

When writing filter conditions in SQL, many questions are phrased around a **range of values**: orders from 100,000 to 500,000 VND, products rated from 7 to 9, or events occurring in June. The query may look very simple, yet a single `<=` instead of `<` can slip an extra record into the result or cause two daily reports to double-count the same event.

This lesson focuses on three ideas:

- `BETWEEN` tests whether a value lies **between two bounds, inclusive of both bounds**.
- A range can be written with several pairs of comparison operators; the syntax you choose must accurately reflect **which bound is included and which bound is excluded**.
- **Half-open intervals**, usually written `>= lower_bound AND < upper_bound`, are especially well suited for filtering time ranges, partitioning adjacent intervals, and preventing overlap at boundaries.

The examples use standard SQL syntax and PostgreSQL to illustrate time types, `NULL`, and time zones. When another DBMS has distinct behavior or syntax, the lesson will point it out explicitly.

## 1. What are the components of a data range?

An interval consists of a **lower bound**, an **upper bound**, and a rule for whether each bound belongs to the interval.

With the two numbers `100` and `200`, there are four ways to express a range:

| Mathematical notation | SQL condition | Includes `100`? | Includes `200`? |
|---|---|---|---|
| `[100, 200]` | `value >= 100 AND value <= 200` | Yes | Yes |
| `[100, 200)` | `value >= 100 AND value < 200` | Yes | No |
| `(100, 200]` | `value > 100 AND value <= 200` | No | Yes |
| `(100, 200)` | `value > 100 AND value < 200` | No | No |

Square brackets `[` or `]` mean **inclusive bound**; parentheses `(` or `)` mean **exclusive bound**. In standard SQL, this mathematical notation translates into comparison operators.

```text
Closed interval [100, 200]:
             ●================●
            100              200

Half-open interval [100, 200):
             ●================○
            100              200

● = boundary value is included in the interval
○ = boundary value is excluded from the interval
```

The difference only happens right at the boundary, yet boundary points are the most common source of bugs. For instance, the two groups `[0, 100]` and `[100, 200]` **both contain 100**, whereas `[0, 100)` and `[100, 200)` **do not overlap**.

## 2. `BETWEEN`: syntax and both inclusive bounds

### 2.1. Basic syntax

```sql
expression BETWEEN lower_bound AND upper_bound
```

Logical equivalent:

```sql
expression >= lower_bound
AND expression <= upper_bound
```

Because both comparisons include equality (`=`), `BETWEEN` expresses the **closed interval** `[lower_bound, upper_bound]`.

Example:

```sql
SELECT
    100 BETWEEN 100 AND 200 AS at_lower_bound,
    150 BETWEEN 100 AND 200 AS inside_range,
    200 BETWEEN 100 AND 200 AS at_upper_bound,
    201 BETWEEN 100 AND 200 AS outside_range;
```

In column order, the results are `TRUE`, `TRUE`, `TRUE`, `FALSE` in PostgreSQL.

Boundary cases:

| Value | `value BETWEEN 100 AND 200` | `value >= 100 AND value < 200` |
|---:|---|---|
| 99 | `FALSE` | `FALSE` |
| 100 | `TRUE` | `TRUE` |
| 150 | `TRUE` | `TRUE` |
| 199 | `TRUE` | `TRUE` |
| 200 | `TRUE` | `FALSE` |
| 201 | `FALSE` | `FALSE` |

Therefore, "orders from 100,000 to 200,000 VND, **inclusive of both amounts**" fits `BETWEEN`. "From 100,000 but **under 200,000**" must use `< 200000` rather than `BETWEEN`.

### 2.2. Sales data example

Consider a hypothetical `orders` table:

| order_id | total_amount | placed_at | status |
|---:|---:|---|---|
| 101 | 99999.99 | 2026-05-31 23:59:59 | PAID |
| 102 | 100000.00 | 2026-06-01 00:00:00 | PAID |
| 103 | 150000.00 | 2026-06-01 09:15:00 | PAID |
| 104 | 200000.00 | 2026-06-15 12:30:00 | PENDING |
| 105 | 200000.01 | 2026-06-30 23:59:59.500000 | PAID |
| 106 | 180000.00 | 2026-07-01 00:00:00 | PAID |

`total_amount` is assumed to be `NUMERIC(12,2)` and `placed_at` is `TIMESTAMP WITHOUT TIME ZONE`; these two types are used throughout the examples before the time zone section.

Requirement: "Retrieve orders with a total amount from **100,000 to 200,000**, inclusive of both bounds."

```sql
SELECT order_id, total_amount
FROM orders
WHERE total_amount BETWEEN 100000 AND 200000
ORDER BY total_amount, order_id;
```

Result on the sample table: orders `102` (`100000.00`), `103` (`150000.00`), `106` (`180000.00`), and `104` (`200000.00`). This condition **does not check order status**; to retrieve only `PAID` orders, you must add a `status` condition.

```sql
SELECT order_id, total_amount
FROM orders
WHERE total_amount BETWEEN 100000 AND 200000
  AND status = 'PAID'
ORDER BY total_amount, order_id;
```

Adding the `PAID` status leaves `102`, `103`, `106`. No time condition appears in the query yet, so the July order can still appear.

### 2.3. The `AND` inside `BETWEEN` is not a separate condition

In the clause:

```sql
WHERE total_amount BETWEEN 100000 AND 200000
  AND status = 'PAID'
```

The first `AND` is part of the `BETWEEN ... AND ...` syntax; the second `AND` appends the status condition. You can use parentheses when combining complex conditions to make intent clear:

```sql
WHERE (total_amount BETWEEN 100000 AND 200000)
  AND (status = 'PAID' OR status = 'PENDING')
```

If you shift the parentheses to:

```sql
WHERE (total_amount BETWEEN 100000 AND 200000 AND status = 'PAID')
   OR status = 'PENDING'
```

then **every** `PENDING` order passes the `OR` branch regardless of whether its total amount is outside the range. Whenever both `AND` and `OR` are present, add parentheses to prevent misinterpretation.

## 3. The two bounds of `BETWEEN` are ordered

In standard SQL, `BETWEEN` **does not automatically reorder** the two bounds. The first bound is the lower bound, and the second bound is the upper bound.

```sql
SELECT
    150 BETWEEN 100 AND 200 AS ascending_bounds,
    150 BETWEEN 200 AND 100 AS reversed_bounds;
-- TRUE and FALSE.
```

With normal numeric comparison, `x BETWEEN 200 AND 100` simultaneously requires `x >= 200` **and** `x <= 100`, so no numeric value satisfies it.

If the two bounds are freely entered by users, define clear handling rules:

1. **Reject invalid ranges**: validate `lower_bound <= upper_bound` before running the query.
2. **Normalize the two bounds** if the business allows unordered user input, such as computing `LEAST(a,b)` and `GREATEST(a,b)` on appropriate types.
3. **Use `BETWEEN SYMMETRIC`** if you are working on PostgreSQL and genuinely want to allow reversed bounds.

PostgreSQL example:

```sql
SELECT
    150 BETWEEN SYMMETRIC 200 AND 100 AS symmetrical_range;
-- TRUE.
```

`BETWEEN SYMMETRIC` is not a choice to default to in SQL meant to run consistently across all DBMSs. For a reporting API, **validating input** is usually easier to understand than silently swapping the two bounds without the user realizing it.

When both bounds are equal:

```sql
SELECT
    150 BETWEEN 150 AND 150 AS closed_one_point,
    (150 >= 150 AND 150 < 150) AS half_open_empty;
-- TRUE and FALSE.
```

The closed interval `[150,150]` contains exactly one value; the half-open interval `[150,150)` is empty. This is a useful property when building algorithms that split adjacent ranges.

## 4. `NOT BETWEEN`: retrieving values outside a range

`NOT BETWEEN` negates the `BETWEEN` condition:

```sql
SELECT order_id, total_amount
FROM orders
WHERE total_amount NOT BETWEEN 100000 AND 200000
ORDER BY total_amount, order_id;
```

With the sample data, the result is orders `101` (`99999.99`) and `105` (`200000.01`). Orders equal to `100000.00` or `200000.00` are **not** outside the closed interval.

For non-`NULL` values and bounds, the logical equivalent is:

```sql
WHERE total_amount < 100000
   OR total_amount > 200000
```

Range negation also follows SQL's three-valued logic when `NULL` is present; do not assume `NULL` counts as "outside the range." The next section explains this in detail.

## 5. `NULL`, data types, and three-valued logic

### 5.1. `NULL` does not automatically become inside or outside the range

In SQL, comparisons can evaluate to `TRUE`, `FALSE`, or `UNKNOWN`. `WHERE` **only keeps** rows where the condition is `TRUE`; `FALSE` and `UNKNOWN` are not kept.

```sql
SELECT
    CAST(NULL AS INTEGER) BETWEEN 100 AND 200 AS null_value,
    150 BETWEEN CAST(NULL AS INTEGER) AND 200 AS null_lower,
    150 NOT BETWEEN 100 AND CAST(NULL AS INTEGER) AS null_upper;
```

All three expressions above return `NULL` (representing `UNKNOWN`) in PostgreSQL. However, understand this precisely: a `NULL` bound **does not guarantee that every `BETWEEN` returns UNKNOWN**, because the other side of the `AND` may already be clearly false.

```sql
SELECT 300 BETWEEN CAST(NULL AS INTEGER) AND 200 AS result;
-- FALSE: 300 <= 200 is already FALSE even though 300 >= NULL is UNKNOWN.
```

Therefore, do not memorize "any `NULL` makes `BETWEEN` return `NULL`." The accurate rule is to read it as two comparisons combined via three-valued logic.

If the business requirement has a specific rule for rows missing a value, write it explicitly:

```sql
-- Example: select orders with an amount in the range or an unknown amount.
SELECT order_id, total_amount
FROM orders
WHERE total_amount BETWEEN 100000 AND 200000
   OR total_amount IS NULL;
```

Only add `OR ... IS NULL` when required, because **unknown amount** is different from **amount within range**.

### 5.2. Both bounds must be comparable with the value

`BETWEEN` relies on `>=` and `<=` comparisons. Operands must have compatible types according to the DBMS's rules.

```sql
-- Numeric type:
SELECT 10 BETWEEN 2 AND 20 AS numeric_range;

-- Date type:
SELECT DATE '2026-06-15'
       BETWEEN DATE '2026-06-01' AND DATE '2026-06-30' AS date_range;
```

Do not rely on implicit conversion between `TEXT`, numbers, and dates across all DBMSs:

```sql
-- PostgreSQL: cast a string whose numeric format has already been validated.
SELECT CAST('150000.00' AS NUMERIC(12,2))
       BETWEEN 100000 AND 200000 AS within_amount;
```

If the input string is `N/A` or uses invalid number separators, casting can throw an error. Input rules must be validated before casting.

### 5.3. `BETWEEN` on strings is not a numeric range

```sql
SELECT '10' BETWEEN '2' AND '9' AS lexical_test;
```

Strings are compared according to the DBMS's string/collation rules, **not** by the numeric values 10, 2, 9. The result depends on type and collation; in many common alphabetical orderings, `'10'` comes before `'2'`.

Questions like "codes from A to M" can work well with string ranges **if** the business understands the collation and how uppercase, diacritics, and special characters are handled. For quantities, monetary amounts, or scores, store them in numeric types; for dates/times, store them in temporal types.

## 6. Why is `BETWEEN` often a trap when filtering `TIMESTAMP`?

### 6.1. `DATE` and `TIMESTAMP` are not the same

- `DATE` represents **a calendar date**, without a time of day.
- `TIMESTAMP` represents **date and time**, potentially with fractional seconds.
- PostgreSQL distinguishes `TIMESTAMP WITHOUT TIME ZONE` from `TIMESTAMP WITH TIME ZONE` (`TIMESTAMPTZ`), where `TIMESTAMPTZ` represents a specific instant and displays according to the session time zone.

With a `DATE` column, the question "from June 1 **through** June 30" can use:

```sql
SELECT *
FROM daily_reports
WHERE report_date BETWEEN DATE '2026-06-01' AND DATE '2026-06-30';
```

Both bounds are **dates**, so June 30 is counted completely because the column has no time component.

But if the column is `TIMESTAMP`, this condition:

```sql
SELECT order_id, placed_at
FROM orders
WHERE placed_at BETWEEN TIMESTAMP '2026-06-01 00:00:00'
                    AND TIMESTAMP '2026-06-30 00:00:00';
```

only captures up to **the exact start of June 30**. Orders at `2026-06-30 10:00:00`, `2026-06-30 23:59:59`, or `2026-06-30 23:59:59.500000` are all excluded.

Reason: `TIMESTAMP '2026-06-30 00:00:00'` is **one specific instant**, not a representation of "every instant on June 30."

### 6.2. Half-open intervals: start included, end excluded

Write:

```sql
SELECT order_id, placed_at
FROM orders
WHERE placed_at >= TIMESTAMP '2026-06-01 00:00:00'
  AND placed_at <  TIMESTAMP '2026-07-01 00:00:00'
ORDER BY placed_at, order_id;
```

This is the interval `[2026-06-01 00:00:00, 2026-07-01 00:00:00)`. It selects:

- Orders at exactly **00:00:00 on June 1** (start bound included).
- All orders from then until **before** 00:00:00 on July 1.
- Does not select orders at **00:00:00 on July 1** (end bound excluded).

In the sample data, the results are orders `102`, `103`, `104`, `105`. Order `101` occurred before June; order `106` occurred right at the start of July and lies outside the range.

Visualized on a timeline:

```text
June:
2026-06-01 00:00:00                   2026-07-01 00:00:00
          ●=====================================○
          │         EVERY INSTANT IN JUNE       │
          └ included                           └ excluded
```

### 6.3. Do not guess "the last second" of the day

A commonly seen pattern:

```sql
-- Should not be used as a general rule:
WHERE placed_at BETWEEN TIMESTAMP '2026-06-01 00:00:00'
                    AND TIMESTAMP '2026-06-30 23:59:59'
```

This condition misses events with fractional seconds such as `23:59:59.500000`. Even if changed to `23:59:59.999`, a system storing microseconds or nanoseconds can still hold timestamps later than that cutoff.

Do not depend on the column's current precision or on adding "23 hours 59 minutes ..." to the final date. **The start bound of the next interval** is a cleaner boundary:

```sql
WHERE placed_at >= :start_of_month
  AND placed_at <  :start_of_next_month
```

The `:start_of_month` syntax here illustrates a **named parameter** from certain frameworks/SQL clients, not a literal that can be sent verbatim to every DBMS. In code, the application binds the two parameters with the right type using the driver's API.

## 7. Half-open intervals join consecutive periods without double-counting

Consider partitioning data by month:

```text
May:  [2026-05-01, 2026-06-01)
June: [2026-06-01, 2026-07-01)
July: [2026-07-01, 2026-08-01)
```

Two adjacent intervals **share the same boundary value**, yet that point belongs only to the interval **starting at it**. An event at exactly `2026-06-01 00:00:00` belongs to June, not May. Therefore, data can be partitioned by month without being counted twice at boundaries.

If you use closed intervals for each month:

```text
May:  [2026-05-01, 2026-06-01]
June: [2026-06-01, 2026-07-01]
```

an event right on June 1 is counted **in both months**. For periodic reports, an exclusive upper bound solves this naturally.

### 7.1. Query counting orders for a single day

For one day's time-series data, you can compute:

```sql
SELECT COUNT(*) AS orders_on_june_1
FROM orders
WHERE placed_at >= TIMESTAMP '2026-06-01 00:00:00'
  AND placed_at <  TIMESTAMP '2026-06-02 00:00:00';
```

In the sample data, orders `102` and `103` fall on June 1; the result is 2.

### 7.2. Query counting orders per month from sample data

```sql
SELECT
    COUNT(*) FILTER (
        WHERE placed_at >= TIMESTAMP '2026-05-01'
          AND placed_at <  TIMESTAMP '2026-06-01'
    ) AS may_count,
    COUNT(*) FILTER (
        WHERE placed_at >= TIMESTAMP '2026-06-01'
          AND placed_at <  TIMESTAMP '2026-07-01'
    ) AS june_count,
    COUNT(*) FILTER (
        WHERE placed_at >= TIMESTAMP '2026-07-01'
          AND placed_at <  TIMESTAMP '2026-08-01'
    ) AS july_count
FROM orders;
```

The expected results are `1`, `4`, `1`. The `COUNT(*) FILTER (WHERE ...)` syntax is supported by PostgreSQL and is part of modern standard SQL, though not every DBMS supports it identically. It can be replaced with `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` if the target engine does not support `FILTER`.

### 7.3. Half-open intervals are not just for time

Many systems partition numeric ranges into consecutive buckets:

| Bucket | Numeric range |
|---|---|
| Under 100 | `value < 100` |
| From 100 to under 200 | `value >= 100 AND value < 200` |
| From 200 to under 500 | `value >= 200 AND value < 500` |
| 500 and above | `value >= 500` |

These buckets do not overlap, even when values equal exactly 100, 200, or 500. When defining lookup tables for price tiers, age groups, measurements, or data partitions, half-open intervals avoid adding special exceptions at each boundary.

However, this style is a **grouping rule chosen by the domain**. For instance, "maximum score 100" on an exam may require `[0,100]` because 100 must be included. No rule forces every problem to use a half-open interval.

## 8. Filtering `TIMESTAMPTZ`: defining the time zone of the business day

When a column is `TIMESTAMPTZ` in PostgreSQL, "transactions on June 1" is ambiguous if users span multiple time zones. An instant can fall on June 1 in Vietnam while still being May 31 in UTC.

### 8.1. UTC interval

If the report is defined in UTC, specify the two instants explicitly:

```sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= TIMESTAMPTZ '2026-06-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-06-02 00:00:00+00';
```

Both bounds include the `+00` offset, so the semantics are independent of the session's display time zone. This example assumes an `events(event_id, occurred_at TIMESTAMPTZ)` table exists.

### 8.2. Calendar-day interval in Vietnam

If the report is based on Vietnam calendar dates, use **midnight boundaries in `Asia/Ho_Chi_Minh`**:

```sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-06-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-06-02 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

In PostgreSQL, `TIMESTAMP AT TIME ZONE 'Asia/Ho_Chi_Minh'` interprets local wall-clock time as a `TIMESTAMPTZ` instant. The query above means the same thing whether the SQL session uses UTC or another time zone.

An equivalent time check for this date:

```text
2026-06-01 00:00 in Vietnam = 2026-05-31 17:00 UTC
2026-06-02 00:00 in Vietnam = 2026-06-01 17:00 UTC
```

Do not take the starting UTC instant and **blindly add 24 hours** to derive the end bound for all regions and dates: regions observing daylight saving time can have local days that are 23 or 25 hours long. Convert **each local date boundary separately** according to the business time zone as shown above.

### 8.3. Why not just `CAST(occurred_at AS DATE)`?

The query:

```sql
-- PostgreSQL: the resulting date depends on the session's TimeZone.
SELECT event_id
FROM events
WHERE CAST(occurred_at AS DATE) = DATE '2026-06-01';
```

can return different results if `SET TIME ZONE` changes, because casting `TIMESTAMPTZ` to `DATE` first evaluates the date in the session's time zone.

If the target is **a date in Vietnam**, the condition must specify that region:

```sql
SELECT event_id
FROM events
WHERE CAST(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS DATE)
      = DATE '2026-06-01';
```

The query above expresses the intent clearly, but places a computed expression over the column. When filtering a large dataset with a regular index on `occurred_at`, two boundary conditions using `>=` and `<` are usually easier for the index to leverage. The next section explains why.

## 9. Impact on indexes and performance

A good practical rule: **make range boundaries explicit and keep the column in its original type whenever possible**.

Suppose the `orders` table has a B-tree index on `placed_at TIMESTAMP`:

```sql
CREATE INDEX idx_orders_placed_at ON orders(placed_at);
```

These two conditions can be handled differently by the optimizer:

```sql
-- Approach 1: cast each column value before comparing.
SELECT order_id
FROM orders
WHERE CAST(placed_at AS DATE) = DATE '2026-06-01';
```

```sql
-- Approach 2: use a half-open interval with the column's own TIMESTAMP type.
SELECT order_id
FROM orders
WHERE placed_at >= TIMESTAMP '2026-06-01'
  AND placed_at <  TIMESTAMP '2026-06-02';
```

In many cases, the second approach lets the B-tree index on `placed_at` support a range scan directly. The first approach may require an expression index on `CAST(placed_at AS DATE)` or special optimizer handling, depending on the DBMS.

`BETWEEN` on a properly typed numeric column also typically exposes range bounds clearly to the optimizer:

```sql
SELECT order_id
FROM orders
WHERE total_amount BETWEEN 100000 AND 200000;
```

Do not conclude "`BETWEEN` is always faster than two comparisons" or "half-open intervals are always faster than `BETWEEN`." **The core difference is boundary semantics**, while performance depends on column types, indexes, data distribution, statistics, and the execution plan. When tuning an actual query, inspect `EXPLAIN` or the equivalent tool.

### 9.1. Avoid converting columns to text to filter dates

PostgreSQL example:

```sql
-- Usually unsuitable as a filter condition in large systems:
SELECT order_id
FROM orders
WHERE TO_CHAR(placed_at, 'YYYY-MM-DD') = '2026-06-01';
```

`TO_CHAR` returns a **formatted string**, turning the comparison into a text comparison on a value computed per row. Whenever possible, filter the temporal column directly using two properly typed bounds; save date formatting for output or the presentation layer.

## 10. Filter parameter sets: controlling input values

Applications often let users pick **From date** and **To date**. Those two labels become ambiguous if the column also stores time.

Define a clear contract:

1. Users choose **calendar dates**, e.g. start `2026-06-01` and end `2026-06-30`, where "to date" **includes that day**.
2. The application converts them into **the start instant of the start day** and **the start instant of the day after the end day**, in the business time zone.
3. The query executes `event_at >= start_inclusive AND event_at < end_exclusive_instant`.

```text
Displayed input:
  From date: 2026-06-01    Through end of date: 2026-06-30
               │
               ▼
Interval to query:
  start_inclusive = 2026-06-01 00:00 in business time zone
  end_exclusive   = 2026-07-01 00:00 in business time zone
               │
               ▼
SQL: event_at >= start_inclusive AND event_at < end_exclusive
```

If the application already receives **two exact instants** (rather than two calendar dates), do not automatically add one day to the end bound; ask about or define whether the end bound is **inclusive** or **exclusive** directly in the API contract.

### 10.1. Input validation

- If the lower bound exceeds the upper bound, consistently return an input validation error or normalize intentionally; do not silently return an empty report that misleads users into thinking no data exists.
- With half-open intervals, `start = end` is an **empty interval**, which is usually sensible for timestamp range filters.
- If one bound is left blank, specify clearly whether that means **unbounded on that side** or an error. Do not pass `NULL` straight into `BETWEEN` expecting it to mean "all values."
- Bind parameters with the right type using the driver or data-access library; avoid concatenating user-supplied values into SQL strings.
- Know the unit of values: 100,000 VND differs from 100,000 cents; a range "from 1 to 2" on integers differs from one on decimals.

### 10.2. Optional bounds

When filtering on only one side, write a single-sided condition:

```sql
-- Lower bound only:
SELECT order_id
FROM orders
WHERE total_amount >= 100000;

-- Exclusive upper bound only:
SELECT order_id
FROM orders
WHERE total_amount < 200000;
```

In queries using optional parameters, you may encounter:

```sql
-- Conceptual example with framework-style placeholders:
WHERE (:min_amount IS NULL OR total_amount >= :min_amount)
  AND (:max_amount IS NULL OR total_amount < :max_amount)
```

This expression works when a `NULL` **parameter** is defined by convention to mean "no limit set." It does not mean a `NULL` `total_amount` automatically satisfies every range; if both bounds are omitted, that expression can keep `NULL` rows, whereas if one bound has a value, comparing with `NULL` still is not `TRUE`. If the business requires a specific rule for rows missing an amount, add a condition on the column.

Depending on the DBMS and parameter count, using `OR :param IS NULL` can also affect the execution plan; you can build the matching SQL for the active filters using parameterized queries in the application.

## 11. Combined example: filtering amount and time ranges accurately

Requirement: "Retrieve `PAID` orders whose amount is **from 100,000 to under 200,000 VND**, placed **in June 2026** on a `TIMESTAMP` column without time zone."

Before writing SQL, split the meaning into three conditions:

- `status = 'PAID'`.
- `total_amount >= 100000 AND total_amount < 200000`: inclusive lower bound, exclusive upper bound.
- `placed_at >= '2026-06-01 00:00:00' AND placed_at < '2026-07-01 00:00:00'`: all of June, excluding the start of July.

```sql
SELECT
    order_id,
    total_amount,
    placed_at,
    status
FROM orders
WHERE status = 'PAID'
  AND total_amount >= 100000
  AND total_amount < 200000
  AND placed_at >= TIMESTAMP '2026-06-01 00:00:00'
  AND placed_at <  TIMESTAMP '2026-07-01 00:00:00'
ORDER BY placed_at, order_id;
```

On the sample table, the result is orders `102` and `103`. Order `106` has amount `180000.00` and status `PAID` but is in July; order `104` has price `200000.00` and status `PENDING`; order `105` exceeds the upper price bound; order `101` is below the lower bound.

Changing a single word in the prompt can change how it is written. If the requirement becomes "from 100,000 **up to and including** 200,000", the amount filter must be:

```sql
AND total_amount BETWEEN 100000 AND 200000
```

Yet the two June time-filtering conditions should still remain a half-open interval to cover the entire month accurately without overlapping July's boundary.

## 12. Common mistakes

| Pattern or assumption | Risk | Proper phrasing |
|---|---|---|
| Thinking `BETWEEN a AND b` takes only middle values, excluding `a`/`b` | Wrong at both bounds | Remember it equals `>= a AND <= b` |
| `BETWEEN '2026-06-01' AND '2026-06-30'` on a `TIMESTAMP` column | Misses almost all of June 30 if upper bound is midnight | Use `>= 06-01 00:00` and `< 07-01 00:00` |
| Ending a day with `23:59:59` | Misses final milli/microseconds of the day | Use start of the next day as exclusive bound |
| Using `[date A, date B]` for two adjacent periods | Same boundary instant gets counted twice | Use `[A,B)` and `[B,C)` |
| Writing `BETWEEN 200 AND 100` | Reversed range, usually matches no values | Validate bounds; normalize if domain allows |
| Using `NOT BETWEEN` expecting it to include `NULL` | Comparisons with `NULL` can be `UNKNOWN` | Add `IS NULL` if required by domain |
| Using `BETWEEN` on numeric strings | String comparison by collation, not numeric order | Store or cast to proper type after validation |
| `CAST(timestamp_col AS DATE)` for every large report | Depends on session time zone if `TIMESTAMPTZ`; may hinder regular index use | Define time zone and filter with two typed bounds |
| Always using `BETWEEN` because it looks short | Accidentally includes an end bound meant to be excluded | Choose syntax based on the boundary contract |
| Assuming `ORDER BY` happens automatically when filtering a range | SQL does not guarantee unrequested ordering | Add `ORDER BY` when stable ordering matters |

## 13. Practice with PostgreSQL

The following script creates a **temporary** table with the lesson's sample data. Run it on a test database where you have permission to create temporary tables. The table disappears automatically when the session ends.

```sql
CREATE TEMP TABLE orders (
    order_id INTEGER PRIMARY KEY,
    total_amount NUMERIC(12, 2) NOT NULL,
    placed_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
);

INSERT INTO orders (order_id, total_amount, placed_at, status) VALUES
    (101,  99999.99, TIMESTAMP '2026-05-31 23:59:59',        'PAID'),
    (102, 100000.00, TIMESTAMP '2026-06-01 00:00:00',        'PAID'),
    (103, 150000.00, TIMESTAMP '2026-06-01 09:15:00',        'PAID'),
    (104, 200000.00, TIMESTAMP '2026-06-15 12:30:00',        'PENDING'),
    (105, 200000.01, TIMESTAMP '2026-06-30 23:59:59.500000', 'PAID'),
    (106, 180000.00, TIMESTAMP '2026-07-01 00:00:00',        'PAID');

-- All orders in the closed monetary range.
SELECT order_id, total_amount
FROM orders
WHERE total_amount BETWEEN 100000 AND 200000
ORDER BY order_id;

-- All orders in June using a half-open time interval.
SELECT order_id, placed_at
FROM orders
WHERE placed_at >= TIMESTAMP '2026-06-01 00:00:00'
  AND placed_at <  TIMESTAMP '2026-07-01 00:00:00'
ORDER BY placed_at, order_id;

-- Inspect the difference at the month boundary.
SELECT
    order_id,
    placed_at,
    placed_at BETWEEN TIMESTAMP '2026-06-01 00:00:00'
                  AND TIMESTAMP '2026-06-30 00:00:00' AS between_midnights,
    (
        placed_at >= TIMESTAMP '2026-06-01 00:00:00'
        AND placed_at < TIMESTAMP '2026-07-01 00:00:00'
    ) AS full_june
FROM orders
ORDER BY order_id;
```

If an existing `orders` table already exists in your environment, a temporary table with the same name can shadow the real table inside your PostgreSQL session. Use an isolated practice connection or name it `range_lab_orders` and update the queries accordingly. There is no need to modify real project tables to understand this lesson.

## 14. Self-practice exercises

Use the sample table from section 13. Before each query, identify **which bound is inclusive and which is exclusive**.

### Exercise 1 — Closed interval

Retrieve orders with total amount **from 100,000 to 200,000, inclusive of both amounts**, regardless of status or placement date. Predict the list of order IDs.

### Exercise 2 — Half-open monetary interval

Retrieve orders whose `total_amount` falls in `[100000, 200000)`. Compare the order count with Exercise 1 and explain why the upper-boundary order differs.

### Exercise 3 — Two consecutive days

Write a query to retrieve orders on **June 1, 2026** using a `>=` and `<` pair. Write a similar query for **June 2, 2026**. Do the two intervals overlap at 00:00 on June 2?

### Exercise 4 — Spotting an end-of-month bug

Consider the condition:

```sql
WHERE placed_at BETWEEN TIMESTAMP '2026-06-01'
                    AND TIMESTAMP '2026-06-30 23:59:59'
```

In the sample data, which June order does this condition miss? Rewrite it properly without guessing fractional-second precision.

### Exercise 5 — `NOT BETWEEN` and missing values

If `total_amount` can be `NULL`, does `WHERE total_amount NOT BETWEEN 100000 AND 200000` automatically include rows with `NULL`? How must you write it if you want rows outside the range **and** rows missing an amount?

### Exercise 6 — Vietnam-date range with `TIMESTAMPTZ`

Suppose `events(event_id, occurred_at TIMESTAMPTZ)` exists. Write a query for events occurring on calendar day `2026-06-01` in `Asia/Ho_Chi_Minh`, independent of the SQL session's `TimeZone`. Explain why converting two local boundaries into two instants is preferable to casting every `occurred_at` value to `DATE` if you want to use an index on the column.

### Exercise 7 — Price bucket boundaries

Define three non-overlapping price buckets: **under 100,000**, **from 100,000 to under 200,000**, and **200,000 and above**. Write a query using `CASE` to label each order's price bucket, then predict the buckets for orders `102` and `104`.

<details>
<summary>Answer hints and reasoning</summary>

**Exercise 1:** `102`, `103`, `104`, `106`.

```sql
SELECT order_id
FROM orders
WHERE total_amount BETWEEN 100000 AND 200000
ORDER BY order_id;
```

**Exercise 2:** `102`, `103`, `106`; order `104` equals `200000.00` and is excluded when using `< 200000`.

```sql
SELECT order_id
FROM orders
WHERE total_amount >= 100000
  AND total_amount < 200000
ORDER BY order_id;
```

**Exercise 3:** June 1:

```sql
SELECT order_id
FROM orders
WHERE placed_at >= TIMESTAMP '2026-06-01'
  AND placed_at <  TIMESTAMP '2026-06-02';
```

June 2:

```sql
SELECT order_id
FROM orders
WHERE placed_at >= TIMESTAMP '2026-06-02'
  AND placed_at <  TIMESTAMP '2026-06-03';
```

Exactly 00:00 on June 2 **does not belong** to June 1, yet **belongs** to June 2. The two intervals do not overlap.

**Exercise 4:** Order `105` at `2026-06-30 23:59:59.500000` is missed. Fix to:

```sql
WHERE placed_at >= TIMESTAMP '2026-06-01'
  AND placed_at <  TIMESTAMP '2026-07-01'
```

**Exercise 5:** No; a condition on a `NULL` amount usually evaluates to `UNKNOWN`, so `WHERE` does not keep it. To include missing rows too:

```sql
WHERE total_amount NOT BETWEEN 100000 AND 200000
   OR total_amount IS NULL
```

**Exercise 6:**

```sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-06-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-06-02 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

Each local boundary is converted into a session-independent instant; direct range comparisons on `occurred_at` are friendlier to a standard B-tree index.

**Exercise 7:**

```sql
SELECT
    order_id,
    total_amount,
    CASE
        WHEN total_amount < 100000 THEN 'below_100k'
        WHEN total_amount < 200000 THEN '100k_to_under_200k'
        ELSE '200k_or_more'
    END AS price_group
FROM orders
ORDER BY order_id;
```

Because `CASE` branches are evaluated in order, order `102` (`100000`) belongs to `100k_to_under_200k`; order `104` (`200000`) belongs to `200k_or_more`. If the column can be `NULL`, add a `WHEN total_amount IS NULL` branch before the numeric branches, because `NULL` does not automatically belong to "200k or more."

</details>

## 15. Mental checklist when using ranges in SQL

Before writing `BETWEEN` or a pair of comparisons, ask yourself:

1. **What is the data type?** `INTEGER`, `NUMERIC`, `DATE`, `TIMESTAMP`, `TIMESTAMPTZ`, or string?
2. **Does the prompt truly include both bounds?** If yes, `BETWEEN` is a clear way to write it.
3. **Should the upper bound be excluded?** For time periods and consecutive buckets, consider `[start, end)`.
4. **Is "through end of day" a calendar date or a specific instant?** For `TIMESTAMP`, use the start of the next day as the exclusive bound.
5. **If `TIMESTAMPTZ`, which time zone defines the date?** State the business region clearly and build the two boundary instants accordingly.
6. **If `NULL`, reversed bounds, or blank parameters occur, is the result what you expect?** Have explicit input rules.
7. **Are index usage and display order needed?** Filter using the column's proper type; add `ORDER BY` if result ordering matters.

`BETWEEN` has no issues when a **closed interval** is truly what you want. Bugs typically arise when authors treat "end of day" as a single timestamp value or forget that `BETWEEN` includes **the upper bound as well**. Using half-open intervals in the right places gives time filters and consecutive data buckets clean boundaries—avoiding missed end-of-period values and double-counting at period transitions.
