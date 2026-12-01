# Results When Input Is Empty or All NULL

A SQL report may find **no records at all**, or find multiple records where **every value in the summed column is `NULL`**. These two distinct situations often produce the same `NULL` result from `SUM` or `AVG`, while `COUNT(*)` and `COUNT(column)` help tell them apart.

For example, a store with zero transactions in a day is different from a store that had transactions whose monetary amounts have not yet synced. If the system automatically turns both cases into a total of `0`, report readers may mistakenly think every transaction was reconciled and the true total was zero.

This lesson belongs to **Database SQL → Data Aggregation**, focusing on the semantics of aggregate functions (`COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, and others) when input data is empty, all `NULL`, or contains zeros. Practice examples use **PostgreSQL**; key differences in other DBMSs are noted separately.

## 1. Three Situations to Distinguish

When someone says a dataset "has nothing to calculate," determine which exact case applies:

| Situation | Data rows | Values in `amount` | Possible meaning |
| --- | ---: | --- | --- |
| **Empty input** | 0 rows | No values exist | No transactions in the selected period |
| **Rows exist, all NULL** | 2 rows | `NULL`, `NULL` | Transactions exist, but amounts are missing |
| **Rows exist, values are 0** | 2 rows | `0`, `0` | Transactions exist with confirmed zero value |

These three situations are not equivalent:

- **No rows**: after `FROM` and `WHERE`, the source query produces zero records to aggregate.
- **All `NULL` in the measured column**: the source set has rows, yet every expression fed into the aggregate is `NULL`.
- **Value `0`**: zero is a known numeric value, not missing data.

We can illustrate with three sets of numbers:

```text
A: []                  -- no rows
B: [NULL, NULL]        -- two rows, both missing amount
C: [0, 0]              -- two rows, both amount = 0
```

With standard SQL functions:

| Aggregate | A: empty | B: all NULL | C: two zeros |
| --- | ---: | ---: | ---: |
| `COUNT(*)` | `0` | `2` | `2` |
| `COUNT(amount)` | `0` | `0` | `2` |
| `SUM(amount)` | `NULL` | `NULL` | `0` |
| `AVG(amount)` | `NULL` | `NULL` | `0` |
| `MIN(amount)` | `NULL` | `NULL` | `0` |
| `MAX(amount)` | `NULL` | `NULL` | `0` |

**Core rule:** for these functions, `COUNT` returns `0` when there are no values to count; `SUM`, `AVG`, `MIN`, and `MAX` return `NULL` when there are no **non-`NULL` input values** to compute over.

The table above applies to **whole-dataset aggregation without `GROUP BY`**, so each query still emits one result row. With `GROUP BY`, **the output row count** follows an additional rule.

## 2. How Does Aggregation Handle NULL?

Standard SQL aggregate functions generally **ignore `NULL` inputs** in the aggregated expression:

```sql
SELECT
    COUNT(amount),
    SUM(amount),
    AVG(amount),
    MIN(amount),
    MAX(amount)
FROM some_table;
```

Here:

- `COUNT(*)` counts **all rows**, regardless of individual column values.
- `COUNT(amount)` counts rows where `amount` is **not `NULL`**.
- `SUM(amount)` adds non-`NULL` values.
- `AVG(amount)` averages non-`NULL` values, rather than dividing by the total row count.
- `MIN(amount)` and `MAX(amount)` find extrema among non-`NULL` values.

Thus, for `[10, NULL, 20]`:

```text
COUNT(*)      = 3
COUNT(amount) = 2
SUM(amount)   = 30
AVG(amount)   = 15
MIN(amount)   = 10
MAX(amount)   = 20
```

**Ignoring `NULL` does not mean replacing `NULL` with `0`.** If you substitute 0 before computing `AVG`, the denominator changes and the result shifts.

### COUNT(*) and COUNT(expression) Are Not the Same

```sql
-- PostgreSQL: two NULL values across two rows
WITH source_rows(amount) AS (
    VALUES (NULL::NUMERIC), (NULL::NUMERIC)
)
SELECT COUNT(*)      AS total_rows,
       COUNT(amount) AS known_amounts
FROM source_rows;
```

Result:

| `total_rows` | `known_amounts` |
| ---: | ---: |
| 2 | 0 |

`COUNT(*)` does not inspect a specific column. `COUNT(amount)` checks the value of the `amount` expression on each row.

A non-`NULL` constant expression also counts as present on every row:

```sql
SELECT COUNT(1) AS row_count_equivalent
FROM source_rows;
```

`COUNT(1)` also counts rows because `1` is not `NULL`. Still, when the intent is **counting rows**, `COUNT(*)` is clearer and more idiomatic.

## 3. Creating PostgreSQL Practice Tables

Use two temporary tables: a sales data table and a segment catalog table. Run this in a **practice PostgreSQL connection**. Temporary tables exist only for the session; if tables with these names already exist, open a new session or pick different names.

```sql
CREATE TEMP TABLE aggregation_null_lab (
    sale_id     INTEGER PRIMARY KEY,
    segment     TEXT NOT NULL,
    amount      NUMERIC(12, 2),
    description TEXT
);

INSERT INTO aggregation_null_lab
    (sale_id, segment, amount, description)
VALUES
    (1, 'A', 100.00, 'Recorded amount'),
    (2, 'A', NULL,   'Amount not synced'),
    (3, 'A',   0.00, 'Valid zero amount'),
    (4, 'B', NULL,   'Amount missing'),
    (5, 'B', NULL,   'Still missing amount'),
    (6, 'C',   0.00, 'No charge incurred'),
    (7, 'C',   0.00, 'No charge incurred');

CREATE TEMP TABLE aggregation_segments_lab (
    segment TEXT PRIMARY KEY
);

INSERT INTO aggregation_segments_lab (segment)
VALUES ('A'), ('B'), ('C'), ('D');

SELECT sale_id, segment, amount, description
FROM aggregation_null_lab
ORDER BY sale_id;
```

Meaning of the dataset:

| Segment | Rows in sales table | `amount` values |
| --- | ---: | --- |
| A | 3 | `100.00`, `NULL`, `0.00` |
| B | 2 | `NULL`, `NULL` |
| C | 2 | `0.00`, `0.00` |
| D | 0 | No sales rows |

Segment **D** exists in the **catalog table**, yet has no sales records. This lets us practice both "a group with rows but missing amounts" and "a group with zero rows."

## 4. Whole-Table Aggregation: COUNT Differs from SUM and AVG

Run:

```sql
SELECT
    COUNT(*)       AS total_rows,
    COUNT(amount)  AS known_amounts,
    SUM(amount)    AS total_amount,
    AVG(amount)    AS average_amount,
    MIN(amount)    AS minimum_amount,
    MAX(amount)    AS maximum_amount
FROM aggregation_null_lab;
```

Result on the sample table:

| `total_rows` | `known_amounts` | `total_amount` | `average_amount` | `minimum_amount` | `maximum_amount` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 7 | 4 | 100.00 | 25.00 | 0.00 | 100.00 |

Step-by-step explanation:

1. The table has **7 rows**, so `COUNT(*) = 7`.
2. **4 rows** have a non-`NULL` `amount`, so `COUNT(amount) = 4`.
3. Valid values are `100`, `0`, `0`, `0`, so `SUM(amount) = 100`.
4. `AVG(amount) = 100 / 4 = 25`, not `100 / 7`.
5. The minimum valid value is `0`; the maximum is `100`.

If you need to know **how many rows are missing `amount`**, compute:

```sql
SELECT COUNT(*) - COUNT(amount) AS missing_amount_rows
FROM aggregation_null_lab;
```

Result: **3**. This works cleanly when each row has a single `amount` value that is either present or missing.

## 5. Empty Input: Zero Rows Can Still Return One Summary Row

A filter may eliminate every row:

```sql
SELECT
    COUNT(*)      AS total_rows,
    COUNT(amount) AS known_amounts,
    SUM(amount)   AS total_amount,
    AVG(amount)   AS average_amount,
    MIN(amount)   AS minimum_amount,
    MAX(amount)   AS maximum_amount
FROM aggregation_null_lab
WHERE segment = 'Z';
```

There is no `segment = 'Z'` in the sample table. The result is **one row**:

| `total_rows` | `known_amounts` | `total_amount` | `average_amount` | `minimum_amount` | `maximum_amount` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | `NULL` | `NULL` | `NULL` | `NULL` |

Why is there still one row?

When a `SELECT` uses **aggregate functions without `GROUP BY`**, the DBMS creates a single global aggregate group over the source rows. Even when the source set has zero rows, that global aggregate group still emits one result row, unless filtered out by `HAVING`.

This differs from an ordinary row-reading query:

```sql
-- No aggregate functions: returns 0 rows
SELECT sale_id, amount
FROM aggregation_null_lab
WHERE segment = 'Z';

-- Global aggregation: returns 1 row with COUNT(*) = 0
SELECT COUNT(*) AS total_rows
FROM aggregation_null_lab
WHERE segment = 'Z';
```

**An empty input does not mean an empty query output.** Always check whether the SQL uses global aggregation, `GROUP BY`, or `HAVING`.

### How to Test Without Creating a Table

PostgreSQL lets you produce an empty source via `WHERE FALSE`:

```sql
SELECT
    COUNT(*) AS row_count,
    SUM(x)   AS sum_value
FROM (
    SELECT 5::NUMERIC AS x
    WHERE FALSE
) AS empty_source;
```

Result: one row with `row_count = 0` and `sum_value = NULL`.

## 6. Rows Exist, All NULL: Looks Like an Empty Set to Many Functions

Segment B has two rows, yet both have `amount = NULL`:

```sql
SELECT
    COUNT(*)       AS total_rows,
    COUNT(amount)  AS known_amounts,
    SUM(amount)    AS total_amount,
    AVG(amount)    AS average_amount,
    MIN(amount)    AS minimum_amount,
    MAX(amount)    AS maximum_amount
FROM aggregation_null_lab
WHERE segment = 'B';
```

Result:

| `total_rows` | `known_amounts` | `total_amount` | `average_amount` | `minimum_amount` | `maximum_amount` |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 0 | `NULL` | `NULL` | `NULL` | `NULL` |

Compared with empty input:

- `COUNT(*)` differs: **2** instead of **0**.
- `COUNT(amount)` is **0** in both.
- `SUM`, `AVG`, `MIN`, and `MAX` are all **`NULL`**.

Therefore, **checking `SUM(amount) IS NULL` alone is not enough to tell whether there are zero rows or rows with all missing values**.

### Why Doesn't SUM Return 0?

A helpful way to think about it:

- `SUM(0, 0) = 0` because there are two known numbers and their sum is 0.
- `SUM(NULL, NULL) = NULL` because there are no known numbers to produce a result.
- `SUM` over **zero rows** is also `NULL` under standard SQL semantics.

Many people think "the sum of an empty set is 0" from algebraic convention, yet you should not project that convention onto SQL's default `SUM` behavior. If a report needs 0 when there are no transactions, apply an explicit **result transformation rule**, such as `COALESCE` or `CASE` shown later.

### Case with Actual Zeros

Segment C has two rows with `amount = 0`:

```sql
SELECT
    COUNT(*)      AS total_rows,
    COUNT(amount) AS known_amounts,
    SUM(amount)   AS total_amount,
    AVG(amount)   AS average_amount
FROM aggregation_null_lab
WHERE segment = 'C';
```

Result: `total_rows = 2`, `known_amounts = 2`, `total_amount = 0`, and `average_amount = 0`.

Here `0` is a defined value. SQL does not skip it like `NULL`.

## 7. GROUP BY Changes Result Row Count on Empty Sources

Alongside individual function values, this is the most critical distinction.

### Without GROUP BY: One Result for the Entire Set

```sql
SELECT COUNT(*) AS row_count,
       SUM(amount) AS total_amount
FROM aggregation_null_lab
WHERE segment = 'Z';
```

Returns **one row**: `(0, NULL)`.

### With GROUP BY on a Column: Only Groups That Actually Form

```sql
SELECT segment,
       COUNT(*) AS row_count,
       SUM(amount) AS total_amount
FROM aggregation_null_lab
WHERE segment = 'Z'
GROUP BY segment;
```

Returns **0 rows**. With no input rows, no `segment` groups are formed.

If you remove `WHERE`:

```sql
SELECT segment,
       COUNT(*) AS row_count,
       COUNT(amount) AS known_amounts,
       SUM(amount) AS total_amount
FROM aggregation_null_lab
GROUP BY segment
ORDER BY segment;
```

Result:

| `segment` | `row_count` | `known_amounts` | `total_amount` |
| --- | ---: | ---: | ---: |
| A | 3 | 2 | 100.00 |
| B | 2 | 0 | `NULL` |
| C | 2 | 2 | 0.00 |

**Segment D does not appear in the output** because the source table has no rows with `segment = 'D'`.

### Comparison Diagram

```text
Empty input: []

SELECT COUNT(*), SUM(x)
  without GROUP BY
    └─ 1 global aggregate group
         └─ 1 row: (0, NULL)

SELECT category, COUNT(*), SUM(x)
  GROUP BY category
    └─ no category values from source rows
         └─ 0 groups
              └─ 0 rows
```

PostgreSQL also supports the empty grouping set `GROUP BY ()` to explicitly request a global aggregate group:

```sql
SELECT COUNT(*) AS row_count
FROM aggregation_null_lab
WHERE segment = 'Z'
GROUP BY ();
```

This produces **one row** with `row_count = 0`. Distinguish **a global aggregate group** from grouping by a column's values.

## 8. Showing Groups Without Transactions: Use a Catalog Table and LEFT JOIN

If a report must show A, B, C, **and D**, grouping directly on the sales table is not enough. Start from a **catalog table of all required reporting groups**, then use `LEFT JOIN` to keep groups with no transactions yet.

```sql
SELECT
    d.segment,
    COUNT(f.sale_id) AS sale_rows,
    COUNT(f.amount)  AS known_amount_rows,
    SUM(f.amount)    AS total_amount,
    AVG(f.amount)    AS average_amount
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

Result:

| `segment` | `sale_rows` | `known_amount_rows` | `total_amount` | `average_amount` |
| --- | ---: | ---: | ---: | ---: |
| A | 3 | 2 | 100.00 | 50.00 |
| B | 2 | 0 | `NULL` | `NULL` |
| C | 2 | 2 | 0.00 | 0.00 |
| D | 0 | 0 | `NULL` | `NULL` |

Segment D appears because `aggregation_segments_lab` has a row D, while `aggregation_null_lab` has no matching rows.

### Why Can COUNT(*) Mislead After LEFT JOIN?

Consider this query:

```sql
SELECT d.segment,
       COUNT(*)         AS joined_rows,
       COUNT(f.sale_id) AS actual_sale_rows
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

For segment D:

- `COUNT(*) = 1` because `LEFT JOIN` still emits **one joined output row** for D with `NULL`s on the right side.
- `COUNT(f.sale_id) = 0` because there is no real sales record; `f.sale_id` is the non-`NULL` primary key of the sales table, so a `NULL` after joining signifies no match.

When the business wants to count **actual transactions**, count a right-side column that cannot be `NULL` on real rows, such as the primary key `f.sale_id`, rather than counting all joined rows.

### Distinguishing No Transactions, All NULL, and Zero Total

```sql
SELECT d.segment,
       COUNT(f.sale_id) AS sale_rows,
       COUNT(f.amount) AS known_amount_rows,
       SUM(f.amount) AS total_amount,
       CASE
           WHEN COUNT(f.sale_id) = 0 THEN 'no_sales'
           WHEN COUNT(f.amount) = 0 THEN 'all_amounts_missing'
           WHEN SUM(f.amount) = 0 THEN 'known_total_zero'
           ELSE 'known_total_nonzero'
       END AS data_status
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

Status results:

| Segment | `data_status` |
| --- | --- |
| A | `known_total_nonzero` |
| B | `all_amounts_missing` |
| C | `known_total_zero` |
| D | `no_sales` |

The branches are ordered carefully so segments D and B are not conflated:

1. No real sales rows → `no_sales`.
2. Rows exist, yet zero numeric values → `all_amounts_missing`.
3. Numeric values exist and sum to 0 → `known_total_zero`.
4. All other cases → `known_total_nonzero`.

Segment A has a `NULL` as well, yet two known numbers exist; its status simply reflects that the computed sum so far is 100. If a report requires **every record to have an amount** before accepting a total as complete, add a check `COUNT(f.amount) = COUNT(f.sale_id)` before accepting the sum.

## 9. What Does COALESCE(SUM(...), 0) Mean?

`COALESCE(expression, fallback)` returns the first non-`NULL` argument. Therefore:

```sql
SELECT COALESCE(SUM(amount), 0) AS total_display
FROM aggregation_null_lab
WHERE segment = 'Z';
```

Returns **0** instead of `SUM(amount) = NULL` when the input is empty.

For segment B (all `NULL`), this expression also returns **0**:

```sql
SELECT COALESCE(SUM(amount), 0) AS total_display
FROM aggregation_null_lab
WHERE segment = 'B';
```

This is acceptable **if business rules specify displaying 0 when no sum exists**. However, if amounts have not synced yet and the report displays 0 as if it were a confirmed total, readers can be misled.

### COALESCE(SUM(amount), 0) Differs from SUM(COALESCE(amount, 0))

These two look similar yet act at **different points in evaluation**:

```sql
-- Replace NULL in the aggregate result
COALESCE(SUM(amount), 0)

-- Replace NULL per row before summing
SUM(COALESCE(amount, 0))
```

Compare three input cases:

| Input source | `COALESCE(SUM(amount),0)` | `SUM(COALESCE(amount,0))` |
| --- | ---: | ---: |
| 0 rows | 0 | `NULL` |
| 2 rows all `NULL` | 0 | 0 |
| 2 rows: `NULL` and `10` | 10 | 10 |

Why does the second still return `NULL` when the source is empty? Because there is **not a single row** on which to run `COALESCE(amount,0)`, so `SUM` still receives an empty set and returns `NULL`.

You can observe this directly in PostgreSQL:

```sql
SELECT
    COALESCE(SUM(amount), 0) AS fallback_after_sum,
    SUM(COALESCE(amount, 0)) AS fallback_before_sum
FROM aggregation_null_lab
WHERE segment = 'Z';
```

Result: `0` and `NULL`.

### COALESCE Inside AVG Changes the Denominator

```sql
SELECT
    AVG(amount) AS avg_known_only,
    AVG(COALESCE(amount, 0)) AS avg_treat_missing_as_zero
FROM aggregation_null_lab
WHERE segment = 'A';
```

For segment A: `amount = [100, NULL, 0]`.

- `AVG(amount) = (100 + 0) / 2 = 50`.
- `AVG(COALESCE(amount, 0)) = (100 + 0 + 0) / 3 ≈ 33.33`.

Thus, placing `COALESCE` **before** an aggregate function alters statistical meaning. Apply it only when business rules confirm that a missing value should count as zero.

### A More Nuanced Display Policy

Suppose the requirement is:

- Groups **with no transactions**: display **0** total.
- Groups **with transactions whose amounts are all missing**: keep `NULL` to flag incomplete data.
- Groups with at least one known amount: display the sum of known amounts.

You can write:

```sql
SELECT d.segment,
       CASE
           WHEN COUNT(f.sale_id) = 0 THEN 0::NUMERIC
           ELSE SUM(f.amount)
       END AS report_amount
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

Result: A = 100, B = `NULL`, C = 0, D = 0. This is an **explicit reporting policy**, not an implicit rule of `SUM`.

## 10. COUNT(DISTINCT), SUM(DISTINCT), and NULL Values

The `DISTINCT` keyword in eligible aggregates avoids counting or summing duplicate values:

```sql
SELECT
    COUNT(amount) AS known_count,
    COUNT(DISTINCT amount) AS distinct_known_count,
    SUM(amount) AS sum_all,
    SUM(DISTINCT amount) AS sum_distinct_values
FROM aggregation_null_lab;
```

In our sample data, non-`NULL` `amount` values are `100, 0, 0, 0`:

- `COUNT(amount) = 4`.
- `COUNT(DISTINCT amount) = 2`, because there are only two distinct values: 100 and 0.
- `SUM(amount) = 100`.
- `SUM(DISTINCT amount) = 100`.

`COUNT(DISTINCT amount)` **does not treat `NULL` as a countable value**. On an empty set or an all-`NULL` set, `COUNT(DISTINCT amount)` is still `0`.

Meanwhile, `SUM(DISTINCT amount)` in both cases remains `NULL`, not 0. `DISTINCT` does not change `SUM`'s behavior when there are no valid numeric values to sum.

**Business note:** `SUM(DISTINCT amount)` sums **distinct monetary values**, not distinct transactions. If two transactions share the same amount of 100, both normally belong in revenue; using `DISTINCT` to "deduplicate transactions" corrupts reports.

## 11. FILTER: A Predicate Can Empty an Individual Aggregate's Input

In PostgreSQL, `FILTER (WHERE condition)` feeds only matching rows into **that specific aggregate function**.

```sql
SELECT
    COUNT(*) FILTER (WHERE amount > 1000)
        AS number_of_large_sales,
    SUM(amount) FILTER (WHERE amount > 1000)
        AS large_sales_total,
    AVG(amount) FILTER (WHERE amount > 1000)
        AS large_sales_average
FROM aggregation_null_lab;
```

No row has `amount > 1000`. All three aggregates receive an empty input:

| `number_of_large_sales` | `large_sales_total` | `large_sales_average` |
| ---: | ---: | ---: |
| 0 | `NULL` | `NULL` |

**A non-empty table can still produce an empty input for an individual aggregate** because `FILTER` applies per function call.

### Per-Group FILTER

```sql
SELECT segment,
       COUNT(*) AS all_rows,
       COUNT(*) FILTER (WHERE amount > 0) AS positive_rows,
       SUM(amount) FILTER (WHERE amount > 0) AS positive_total
FROM aggregation_null_lab
GROUP BY segment
ORDER BY segment;
```

Result:

| Segment | `all_rows` | `positive_rows` | `positive_total` |
| --- | ---: | ---: | ---: |
| A | 3 | 1 | 100.00 |
| B | 2 | 0 | `NULL` |
| C | 2 | 0 | `NULL` |

Segment C has two real zeros, yet `amount > 0` filters both out. `SUM` over the "positive values" subset becomes `NULL`, even though `SUM(amount)` for all of segment C is 0.

When analyzing a report, always ask **"which aggregate's input is empty?"**, not only "is the table empty?".

### Conditional COUNT and SUM with CASE

A portable way across DBMSs to perform conditional counting is:

```sql
SELECT
    COUNT(CASE WHEN amount > 0 THEN 1 END) AS positive_by_count,
    SUM(CASE WHEN amount > 0 THEN 1 ELSE 0 END) AS positive_by_sum
FROM aggregation_null_lab;
```

Both evaluate to **1** on the current table. However, when the source has **0 rows**:

```sql
SELECT
    COUNT(CASE WHEN amount > 0 THEN 1 END) AS positive_by_count,
    SUM(CASE WHEN amount > 0 THEN 1 ELSE 0 END) AS positive_by_sum
FROM aggregation_null_lab
WHERE segment = 'Z';
```

The results are `0` and `NULL`.

Reason:

- `COUNT(...)` returns 0 when there are no non-`NULL` results.
- `SUM(...)` returns `NULL` when there are no input rows to add, **even when `CASE` has `ELSE 0`**.

Wrap `SUM` in an outer `COALESCE` if reporting policy requires 0 on an empty input:

```sql
SELECT COALESCE(
    SUM(CASE WHEN amount > 0 THEN 1 ELSE 0 END),
    0
) AS positive_rows
FROM aggregation_null_lab
WHERE segment = 'Z';
```

Result: `0`. Still, `COUNT(*) FILTER (WHERE amount > 0)` expresses conditional counting more clearly in PostgreSQL.

Another mistake:

```sql
-- Wrong if the goal is counting rows with amount > 0
COUNT(CASE WHEN amount > 0 THEN 1 ELSE 0 END)
```

Because both `1` and `0` are non-`NULL`, this counts **all source rows**, not only matching ones.

## 12. HAVING Can Eliminate the Global Summary Row

`WHERE` filters **source rows** before aggregation; `HAVING` filters **groups after aggregation**.

This query returns one row with `COUNT(*) = 0`:

```sql
SELECT COUNT(*) AS row_count
FROM aggregation_null_lab
WHERE segment = 'Z';
```

Adding a `HAVING` clause:

```sql
SELECT COUNT(*) AS row_count
FROM aggregation_null_lab
WHERE segment = 'Z'
HAVING COUNT(*) > 0;
```

The query returns **0 rows**, because the global aggregate group has `COUNT(*) = 0`, which fails `HAVING`.

Similarly:

```sql
SELECT segment, SUM(amount) AS total_amount
FROM aggregation_null_lab
GROUP BY segment
HAVING SUM(amount) > 0
ORDER BY segment;
```

Only segment A remains:

- Segment A has `SUM(amount) = 100`, condition TRUE.
- Segment B has `SUM(amount) = NULL`, `NULL > 0` is UNKNOWN, so it is dropped.
- Segment C has `SUM(amount) = 0`, condition FALSE, so it is dropped.

If you want groups **that have rows yet zero recorded amounts**, write:

```sql
SELECT segment, COUNT(*) AS sale_rows
FROM aggregation_null_lab
GROUP BY segment
HAVING COUNT(amount) = 0
ORDER BY segment;
```

Result: segment **B**. Segment D still does not appear because `GROUP BY` on the sales table never generates a D group. To include groups without transactions, start from the catalog table and `LEFT JOIN`.

## 13. NULL in a Grouping Key Does Not Mean "No Group"

A common confusion: `NULL` in a **`GROUP BY` column** does not make rows disappear. Rows with a `NULL` grouping key are placed into **one shared group**.

```sql
WITH events(category, amount) AS (
    VALUES
        (NULL::TEXT, 10::NUMERIC),
        (NULL::TEXT, NULL::NUMERIC),
        ('known'::TEXT, 5::NUMERIC)
)
SELECT category,
       COUNT(*) AS row_count,
       COUNT(amount) AS known_count,
       SUM(amount) AS total
FROM events
GROUP BY category
ORDER BY category NULLS LAST;
```

The result has two groups:

| `category` | `row_count` | `known_count` | `total` |
| --- | ---: | ---: | ---: |
| `known` | 1 | 1 | 5 |
| `NULL` | 2 | 1 | 10 |

`NULL` keys are grouped together in `GROUP BY`, even though ordinary `NULL = NULL` comparisons do not yield TRUE. This is a grouping rule, not a change to equality comparisons in `WHERE`.

**Two separate behaviors:**

- `GROUP BY category` when `category IS NULL` still creates a group.
- `SUM(amount)` inside that group still ignores `amount IS NULL` when summing.

Thus, "a group with a `NULL` key" does not mean "an empty group input" or "all measures are `NULL`."

## 14. Other Aggregates Have Distinct Behaviors

Not every aggregate function treats an **all-`NULL` set** the same way. Distinguish functions that **ignore `NULL`** from functions that **collect `NULL` as an element**.

### STRING_AGG: Concatenating Non-NULL Strings

In PostgreSQL:

```sql
SELECT STRING_AGG(description, ' | ' ORDER BY sale_id) AS notes
FROM aggregation_null_lab
WHERE segment = 'A';
```

`STRING_AGG` joins non-`NULL` text values. When there are no valid text values (empty set or every expression is `NULL`), the result is typically `NULL`.

Testing an empty source:

```sql
SELECT STRING_AGG(description, ', ') AS combined
FROM aggregation_null_lab
WHERE segment = 'Z';
```

The result is `NULL`, not an empty string `''`.

### ARRAY_AGG: Can Retain NULL Elements

PostgreSQL `ARRAY_AGG` collects values into an array. If two rows both have `NULL`, the resulting array contains **two `NULL` elements**:

```sql
SELECT ARRAY_AGG(amount ORDER BY sale_id) AS amounts
FROM aggregation_null_lab
WHERE segment = 'B';
```

The result is a two-element array of `NULL`s, displayed by PostgreSQL clients as something like `{NULL,NULL}`.

However, on a source with zero rows:

```sql
SELECT ARRAY_AGG(amount) AS amounts
FROM aggregation_null_lab
WHERE segment = 'Z';
```

The result is **`NULL`**, not an empty array by PostgreSQL default.

To get an empty array on an empty source, write:

```sql
SELECT COALESCE(
           ARRAY_AGG(amount),
           ARRAY[]::NUMERIC[]
       ) AS amounts
FROM aggregation_null_lab
WHERE segment = 'Z';
```

The result is an empty array. For segment B, because `ARRAY_AGG` already returned a non-`NULL` array containing two `NULL`s, `COALESCE` **does not** turn it into an empty array.

To exclude `NULL` elements from the array:

```sql
SELECT COALESCE(
           ARRAY_AGG(amount ORDER BY sale_id)
               FILTER (WHERE amount IS NOT NULL),
           ARRAY[]::NUMERIC[]
       ) AS known_amounts
FROM aggregation_null_lab
WHERE segment = 'B';
```

The result is an empty array because both `amount` values are missing and the filter drops them.

### JSON_AGG: NULL Can Become a JSON Element

PostgreSQL also provides `JSON_AGG`, which collects SQL `NULL` values into JSON `null` elements inside a JSON array:

```sql
SELECT JSON_AGG(amount ORDER BY sale_id) AS amounts_json
FROM aggregation_null_lab
WHERE segment = 'B';
```

The result looks like `[null, null]`. With zero source rows, `JSON_AGG` returns SQL `NULL`. **An array containing `null` elements** and **SQL `NULL`** are not the same thing.

Newer JSON functions or variants with `NULL`-skipping clauses vary in syntax across DBMSs and versions. Never assume from `SUM` that every aggregate ignores `NULL` identically.

### BOOL_AND and BOOL_OR in PostgreSQL

Over booleans, PostgreSQL supports `BOOL_AND` and `BOOL_OR`. They ignore `NULL` values whenever known booleans exist:

```sql
WITH checks(ok) AS (
    VALUES (TRUE), (NULL::BOOLEAN), (FALSE)
)
SELECT BOOL_AND(ok) AS all_ok,
       BOOL_OR(ok)  AS any_ok
FROM checks;
```

Result: `all_ok = FALSE` and `any_ok = TRUE`.

If the input has **no non-`NULL` booleans** (all `NULL` or zero rows), both functions return `NULL` in PostgreSQL. Do not assume `BOOL_AND` on an empty set returns TRUE or `BOOL_OR` returns FALSE under a different mathematical convention.

## 15. Window Aggregates and Empty Input

Aggregate functions can appear as **window functions**, such as `SUM(amount) OVER ()`:

```sql
SELECT sale_id,
       amount,
       COUNT(*) OVER () AS all_rows,
       SUM(amount) OVER () AS grand_total
FROM aggregation_null_lab
ORDER BY sale_id;
```

The output still has **7 rows**; each row carries the total row count 7 and the known total 100.

If `WHERE` removes every row:

```sql
SELECT sale_id,
       COUNT(*) OVER () AS all_rows,
       SUM(amount) OVER () AS grand_total
FROM aggregation_null_lab
WHERE segment = 'Z';
```

The query returns **0 rows**, with no "single 0/NULL summary row" like global aggregation. Because **window functions evaluate over surviving result rows**, when there are no rows to attach window values to, there are no output rows.

Similarly, for a partition that has rows where `amount` is all `NULL`:

```sql
SELECT sale_id,
       segment,
       amount,
       COUNT(amount) OVER (PARTITION BY segment)
           AS known_values_in_segment,
       SUM(amount) OVER (PARTITION BY segment)
           AS segment_total
FROM aggregation_null_lab
WHERE segment = 'B'
ORDER BY sale_id;
```

Returns **2 rows**: each row shows `known_values_in_segment = 0` and `segment_total = NULL`.

Distinguish **regular aggregate functions that collapse result rows** from **window functions that attach metrics to existing rows**.

## 16. Averages and Ratios: Avoiding Division by Zero When Values Are Absent

For a set with non-`NULL` numbers, `AVG(amount)` corresponds semantically to:

\[
\operatorname{AVG}(amount)
=
\frac{\operatorname{SUM}(amount)}
{\operatorname{COUNT}(amount)}
\]

However, when `COUNT(amount) = 0`, division is undefined. In SQL, **`AVG(amount)` returns `NULL`** for all-`NULL` or empty sets. If writing the formula manually, protect the denominator:

```sql
SELECT
    AVG(amount) AS built_in_average,
    SUM(amount) / NULLIF(COUNT(amount), 0)
        AS average_with_safe_division
FROM aggregation_null_lab
WHERE segment = 'B';
```

Both return `NULL`. `NULLIF(COUNT(amount), 0)` turns a zero count into `NULL`, preventing division-by-zero errors.

For monetary figures requiring decimals, watch numeric types in division. In PostgreSQL, `AVG` of `NUMERIC` returns `NUMERIC`; dividing two integers manually can truncate fractional parts via integer division.

### Avoid Substituting COUNT(*) for COUNT(amount) Without Reason

```sql
SELECT
    SUM(amount) / NULLIF(COUNT(*), 0)
        AS average_per_record,
    AVG(amount)
        AS average_of_known_amounts
FROM aggregation_null_lab
WHERE segment = 'A';
```

For segment A:

- `average_per_record = 100 / 3 ≈ 33.33`.
- `average_of_known_amounts = 100 / 2 = 50`.

The two formulas answer different questions:

- **Average across all records**: if missing-`amount` records contribute nothing to the numerator yet belong in the denominator, define that business rule explicitly.
- **Average of known amounts**: use `AVG(amount)`; rows with `amount = NULL` stay out of the denominator.

If missing data means "not yet synced," neither number alone may justify signing off on an official financial KPI. Include data-completeness metrics such as `COUNT(amount)` vs. `COUNT(*)`.

## 17. Report Design: Preserving NULL Semantics While Supporting Display

A reliable report separates **computed values** from **data status**. Consider returning:

- `sale_rows`: actual transaction count.
- `known_amount_rows`: transactions with known amounts.
- `total_amount`: sum of known amounts, possibly `NULL`.
- `data_status`: completeness level or reason a total is missing.
- `display_amount`: UI fallback value, if required by business rules.

Example:

```sql
SELECT
    d.segment,
    COUNT(f.sale_id) AS sale_rows,
    COUNT(f.amount) AS known_amount_rows,
    SUM(f.amount) AS total_amount,
    CASE
        WHEN COUNT(f.sale_id) = 0 THEN 'no_sales'
        WHEN COUNT(f.amount) = 0 THEN 'all_amounts_missing'
        WHEN COUNT(f.amount) < COUNT(f.sale_id)
            THEN 'partially_missing'
        ELSE 'complete'
    END AS data_status,
    COALESCE(SUM(f.amount), 0) AS display_amount
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

Semantic result:

| Segment | `sale_rows` | `known_amount_rows` | `total_amount` | `data_status` | `display_amount` |
| --- | ---: | ---: | ---: | --- | ---: |
| A | 3 | 2 | 100 | partially_missing | 100 |
| B | 2 | 0 | `NULL` | all_amounts_missing | 0 |
| C | 2 | 2 | 0 | complete | 0 |
| D | 0 | 0 | `NULL` | no_sales | 0 |

**`display_amount` does not replace `total_amount` and `data_status`.** By keeping all three, the application knows segment C's 0 is a confirmed figure, segment D's 0 is a display fallback for zero transactions, and segment B's 0 is merely a placeholder while monetary data is entirely missing.

### Business Interpretation

- **Segment A:** 100 is recorded, yet one transaction lacks an amount; this total is **not guaranteed complete**.
- **Segment B:** two transactions exist with unknown amounts; do not conclude true revenue is zero.
- **Segment C:** two transactions have recorded amounts of 0; the total is 0.
- **Segment D:** no transactions exist in source data; if reporting rules dictate, inactive groups can display 0.

An API should consider returning `null` for undetermined figures alongside a status field rather than forcing every case to 0.

## 18. Key Differences Across DBMSs

The behavior of `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX` when no valid numeric inputs exist is standard SQL semantics. Still, certain functions and return representations vary across database engines.

| Topic | PostgreSQL | Cross-engine notes |
| --- | --- | --- |
| `COUNT(*)` with empty source, no `GROUP BY` | `0` | Universal foundational SQL behavior |
| `COUNT(column)` when all `NULL` | `0` | `NULL` values are skipped |
| `SUM/AVG/MIN/MAX` with no non-`NULL` inputs | `NULL` | Standard behavior; distinguish from engine-specific functions |
| `GROUP BY category` with empty source | 0 rows | No groups formed from non-existent rows |
| `FILTER (WHERE ...)` | Supported | Not every DBMS/version supports the same syntax; `CASE` is portable |
| `ARRAY_AGG`, `JSON_AGG` | Can collect `NULL` elements | Array/JSON rules vary by DBMS and function variant |
| Sum function returning 0 even when empty | `SUM` does not do this by default | **SQLite has a proprietary `total(x)` function** returning `0.0` when no non-`NULL` values exist; SQLite's `sum(x)` still returns `NULL` |
| `NULL` in GROUP BY key | `NULL` keys form one shared group | Grouping equality semantics differ from standard `WHERE` comparisons |

Specifically in SQLite:

```sql
-- SQLite
SELECT SUM(x), TOTAL(x)
FROM (SELECT 1 AS x WHERE 1 = 0);
```

`SUM(x)` returns `NULL`, whereas `TOTAL(x)` returns `0.0`. `TOTAL` is a SQLite extension, **not** a reason to think SQL `SUM` generally returns 0.

Return types also differ: `COUNT` in SQL Server typically returns `int` in many contexts with its own range limit; PostgreSQL `COUNT` returns `bigint`. `AVG` over integer types also returns different types across engines. When reading results via drivers, check numeric type metadata and overflow rules for your DBMS.

## 19. Common Mistakes

| Pattern or symptom | Actual problem | How to handle |
| --- | --- | --- |
| `SUM(amount)` returns `NULL` despite table having rows | All `amount` values in query scope may be `NULL` | Inspect `COUNT(*)` and `COUNT(amount)` |
| `SUM(amount)` returns `NULL` with zero transactions | SQL does not default empty-set sums to 0 | Use `COALESCE(SUM(amount),0)` if business rules permit |
| `AVG(amount)` differs from `SUM(amount)/COUNT(*)` | `AVG` counts only non-`NULL` values | Pick the denominator matching business meaning |
| `SUM(COALESCE(amount,0))` still returns `NULL` | Zero rows exist on which to run `COALESCE` | Wrap outer `SUM` in `COALESCE` if needed |
| `COALESCE(SUM(amount),0)` turns missing amounts into 0 | Conflates empty set with all-`NULL` set | Keep `COUNT(*)`, `COUNT(amount)`, or a status field |
| `GROUP BY segment` omits segment D | D has no transactions to form a group | Use a catalog table and `LEFT JOIN` |
| `COUNT(*)` after `LEFT JOIN` counts segment D as 1 | Left-side row is preserved after join | Use `COUNT(f.primary_key)` to count real child rows |
| `SUM(...) FILTER (...)` returns `NULL` despite group having rows | The function's filter excluded all qualifying rows | Check the `FILTER` predicate |
| `COUNT(CASE WHEN p THEN 1 ELSE 0 END)` overcounts | Both 0 and 1 are non-`NULL` | Use `COUNT(CASE WHEN p THEN 1 END)` or `COUNT(*) FILTER (WHERE p)` |
| `HAVING SUM(amount) > 0` drops all-`NULL` groups | `NULL > 0` is UNKNOWN | Write predicate to match intent, e.g., check `COUNT(amount)` |
| `ARRAY_AGG` produces an array with `NULL`s | Function collects `NULL` elements | Add `FILTER (WHERE x IS NOT NULL)` to drop them |
| Window aggregate returns no summary row on empty source | No output rows exist to attach window values to | Use global aggregation if one summary row is needed |
| Counting missing data with `COUNT(column)` | `COUNT(column)` counts **present** values, not **missing** ones | Use `COUNT(*) - COUNT(column)` or `COUNT(*) FILTER (WHERE column IS NULL)` |

## 20. Self-Practice Exercises

These exercises use PostgreSQL and the two temporary tables `aggregation_null_lab` and `aggregation_segments_lab` from Section 3. Predict the output **row count before** predicting each column's value.

### Exercise 1: Aggregating an Empty Source

With `segment = 'Z'`, compute:

- `COUNT(*)`;
- `COUNT(amount)`;
- `SUM(amount)`;
- `AVG(amount)`.

Does the query have `GROUP BY`? How many rows does it return?

### Exercise 2: Aggregating an All-NULL Group

Filter `segment = 'B'`. Why is `COUNT(*) = 2` while `COUNT(amount) = 0`? What do `SUM(amount)` and `AVG(amount)` return?

### Exercise 3: Aggregating a Group Containing Zeros

Filter `segment = 'C'`. Compare `SUM(amount)` with segment B. Explain why one returns 0 and the other returns `NULL`.

### Exercise 4: GROUP BY with Zero Rows

Compare the row counts of these two queries:

```sql
SELECT COUNT(*) FROM aggregation_null_lab WHERE segment = 'Z';

SELECT segment, COUNT(*)
FROM aggregation_null_lab
WHERE segment = 'Z'
GROUP BY segment;
```

Why do the two queries differ despite sharing the same filter?

### Exercise 5: Showing Segment D Too

Write a `LEFT JOIN` query returning A, B, C, and D with `sale_rows` and `known_amount_rows`. Why is `COUNT(f.sale_id)` needed instead of `COUNT(*)`?

### Exercise 6: Assigning Data Status

Return `segment` and `data_status` with these rules:

- No transactions: `no_sales`.
- Transactions exist, all `amount` are `NULL`: `all_missing`.
- Transactions exist, known amounts exist and sum to 0: `total_zero`.
- Otherwise: `total_nonzero`.

Use `CASE` with `COUNT` and `SUM`.

### Exercise 7: COALESCE Inside or Outside?

On an empty source (`segment = 'Z'`), predict both expressions:

```sql
COALESCE(SUM(amount), 0)
SUM(COALESCE(amount, 0))
```

Explain why the results differ.

### Exercise 8: Average of Segment A

Compute `AVG(amount)` and `AVG(COALESCE(amount,0))` for segment A. Which result fits if `NULL` means "amount not synced yet"?

### Exercise 9: Conditional COUNT vs. SUM

On an empty input set, compare:

```sql
COUNT(CASE WHEN amount > 0 THEN 1 END)

SUM(CASE WHEN amount > 0 THEN 1 ELSE 0 END)
```

Which returns `0`, and which returns `NULL`? Write how to make `SUM` return 0 if reporting rules require it.

### Exercise 10: All-NULL ARRAY_AGG

For segment B, what structure does `ARRAY_AGG(amount)` return? For `segment = 'Z'`, what does it return? Write an expression returning an empty array when there are no non-`NULL` values.

### Exercise 11: Data Completeness Ratio

For each segment A, B, C, D, compute the ratio of known amounts to actual transactions. Requirements:

- If there are no transactions, the ratio is `NULL` (no denominator).
- If transactions exist yet all amounts are missing, the ratio is 0.
- If all transactions have amounts, the ratio is 1.

Pick the right denominator with `LEFT JOIN` and use `NULLIF` to avoid division by zero.

### Exercise 12: HAVING and All-NULL Groups

Write a query retrieving segments that have transactions yet `COUNT(amount) = 0`. Why does segment D not appear when running `GROUP BY` solely on the sales table?

## 21. Answer Hints

**Exercise 1:**

```sql
SELECT COUNT(*) AS rows_count,
       COUNT(amount) AS known_count,
       SUM(amount) AS amount_sum,
       AVG(amount) AS amount_average
FROM aggregation_null_lab
WHERE segment = 'Z';
```

One result row: `0`, `0`, `NULL`, `NULL`.

**Exercise 2:** Segment B has two real rows, both with `NULL` `amount`. Result: `COUNT(*) = 2`, `COUNT(amount) = 0`, `SUM(amount) = NULL`, `AVG(amount) = NULL`.

**Exercise 3:** Segment C has two known values of 0, so `SUM(amount) = 0` and `COUNT(amount) = 2`. Segment B has zero non-`NULL` values, so `SUM(amount) = NULL`.

**Exercise 4:** The query without `GROUP BY` returns one row `COUNT(*) = 0`; the `GROUP BY segment` query returns zero rows because no `segment` groups were created.

**Exercise 5:**

```sql
SELECT d.segment,
       COUNT(f.sale_id) AS sale_rows,
       COUNT(f.amount) AS known_amount_rows
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

Segment D has one `LEFT JOIN` output row yet zero real sales rows, so `COUNT(*)` would be 1 while `COUNT(f.sale_id)` is 0.

**Exercise 6:**

```sql
SELECT d.segment,
       CASE
           WHEN COUNT(f.sale_id) = 0 THEN 'no_sales'
           WHEN COUNT(f.amount) = 0 THEN 'all_missing'
           WHEN SUM(f.amount) = 0 THEN 'total_zero'
           ELSE 'total_nonzero'
       END AS data_status
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

Results: A = `total_nonzero`, B = `all_missing`, C = `total_zero`, D = `no_sales`.

**Exercise 7:** `COALESCE(SUM(amount),0) = 0`, while `SUM(COALESCE(amount,0)) = NULL` on an empty source because there are no rows to produce 0 inside `SUM`.

**Exercise 8:**

```sql
SELECT AVG(amount) AS known_average,
       AVG(COALESCE(amount,0)) AS missing_as_zero_average
FROM aggregation_null_lab
WHERE segment = 'A';
```

`known_average = 50`, whereas `missing_as_zero_average ≈ 33.33`. If `NULL` means unsynced amount, the average of known values is 50, though you should note that data is still incomplete rather than treating missing values as 0.

**Exercise 9:** `COUNT(CASE WHEN ... THEN 1 END) = 0`; `SUM(CASE ... ELSE 0 END) = NULL` on an empty source. If rules require 0 on empty input:

```sql
SELECT COALESCE(
    SUM(CASE WHEN amount > 0 THEN 1 ELSE 0 END),
    0
) AS positive_count
FROM aggregation_null_lab
WHERE segment = 'Z';
```

**Exercise 10:** For B, `ARRAY_AGG(amount)` returns an array with two `NULL` elements. For Z, it returns SQL `NULL`. To collect **only known values**, defaulting to an empty array when none exist:

```sql
SELECT COALESCE(
    ARRAY_AGG(amount ORDER BY sale_id)
        FILTER (WHERE amount IS NOT NULL),
    ARRAY[]::NUMERIC[]
) AS known_amounts
FROM aggregation_null_lab
WHERE segment = 'B';
```

**Exercise 11:**

```sql
SELECT d.segment,
       COUNT(f.sale_id) AS sale_rows,
       COUNT(f.amount) AS known_amount_rows,
       COUNT(f.amount)::NUMERIC
           / NULLIF(COUNT(f.sale_id), 0) AS completeness_ratio
FROM aggregation_segments_lab AS d
LEFT JOIN aggregation_null_lab AS f
  ON f.segment = d.segment
GROUP BY d.segment
ORDER BY d.segment;
```

Results: A = `2/3`, B = `0`, C = `1`, D = `NULL`. The denominator is `COUNT(f.sale_id)` because we want actual transactions, not post-`LEFT JOIN` rows.

**Exercise 12:**

```sql
SELECT segment
FROM aggregation_null_lab
GROUP BY segment
HAVING COUNT(amount) = 0
ORDER BY segment;
```

Result is B. D has no rows in the transactions table to form a group; to include D, join from the catalog table.

## 22. Choosing Results That Match Business Requirements

When designing an aggregate metric, decide in this order:

1. **Can the source have 0 rows?** For example, no transactions in a day, month, or for a customer.
2. **Can rows exist while the measured column is all `NULL`?** For example, unsynced data or unconfirmed amounts.
3. **Is `0` a valid value?** If so, distinguish it from missing data.
4. **Does the report need one summary row or one row per group?** If every group must appear, use a catalog source to emit empty groups.
5. **Which metrics should stay `NULL` and which may default to 0?** Set explicit semantic rules, typically at the presentation layer.
6. **Should data completeness be reported?** `COUNT(*)`, `COUNT(expression)`, and a status column are key indicators.
7. **Are `FILTER`, `HAVING`, `LEFT JOIN`, or window functions involved?** They can alter input sets or output row counts.

The key takeaway is: **a `NULL` result from `SUM` or `AVG` does not prove the table had zero rows; a `0` result does not prove the source data was complete.** To tell them apart cleanly, inspect the actual row count, non-`NULL` value count, and aggregate together, then express display policies aligned with business requirements.
