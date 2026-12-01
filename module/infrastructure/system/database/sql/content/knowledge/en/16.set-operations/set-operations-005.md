# Duplicate Semantics with ALL Variants When Supported

In set mathematics, an element either **belongs to a set** or **does not belong to a set**; writing that element three times does not give the set three distinct elements. In SQL, however, query results can contain **multiple identical rows**. For example, a customer buying the same product three times can produce three rows carrying the same product code; this is not necessarily erroneous data.

The difference between a **set** and a **multiset** (or *bag*) determines the output of set operations in SQL:

- `UNION`, `INTERSECT`, and `EXCEPT` by default generally have **`DISTINCT`** semantics: removing duplicate copies in the result.
- `UNION ALL` **keeps all occurrences** from both sides.
- `INTERSECT ALL` **keeps the shared copies**, according to the smaller occurrence count across the two sides, on supporting DBMSs.
- `EXCEPT ALL` **subtracts the right-hand copy count** from the left-hand side without allowing negative counts, on supporting DBMSs.

This is not merely about performance tuning. Adding or omitting `ALL` can change **report semantics**, **reconciliation row counts**, and **monetary totals**.

This lesson belongs to the **Set Operations** chapter of Database SQL. The hands-on examples use **PostgreSQL** because it directly supports `UNION ALL`, `INTERSECT ALL`, and `EXCEPT ALL`. For SQL Server, SQLite, and certain other DBMS versions, verify variant support; this lesson provides window-function emulations for `ALL` operations when needed.

## 1. From SET to BAG: counting how many times a row appears

A mathematical set can be written as:

```text
A = {1, 2, 3}
B = {1, 2, 4}
```

Here there is no notion of “the number 1 appearing three times”. Yet an SQL row set can be described as:

```text
A = [1, 1, 1, 2, 2, 3, NULL, NULL]
B = [1, 1, 2, 2, 2, 4, NULL]
```

Square brackets here are merely a notation to illustrate a **multiset**; they do not imply SQL guarantees row ordering.

We define the **multiplicity** of a value `v` in multiset `A` as:

\[
m_A(v) = \text{number of times value }v\text{ appears in }A
\]

For the data above:

| Value `v` | `m_A(v)` | `m_B(v)` |
| --- | ---: | ---: |
| 1 | 3 | 2 |
| 2 | 2 | 3 |
| 3 | 1 | 0 |
| 4 | 0 | 1 |
| `NULL` | 2 | 1 |
| **Total rows** | **8** | **7** |

From here, every `ALL` operation can be explained via **arithmetic on occurrence counts**, rather than guessing output from the operator name.

### 1.1. Why can SQL retain multiple duplicate rows?

In theoretical relational algebra, a relation is a set of tuples. In practical SQL, many query operations default to **bag** semantics.

Example:

```sql
SELECT category
FROM products;
```

If the table has 50 products in `Books`, the result can contain 50 rows with the value `'Books'`. SQL does **not** automatically collapse them into one row.

If you want a list of **distinct product categories**, write:

```sql
SELECT DISTINCT category
FROM products;
```

For a regular `SELECT`, `ALL` is the default for retaining duplicates; semantically:

```sql
SELECT ALL category FROM products;
```

behaves identically in keeping rows as `SELECT category FROM products`. However, **set operations** such as `UNION` default to deduplicating, so you must pay close attention to where the `ALL` keyword goes.

### 1.2. “Duplicate rows” are duplicate across which columns?

Two rows are considered duplicates in a set operation when **all column values selected into the output** are equivalent under the operation's duplicate-comparison rules.

Example:

```text
SELECT product_id         → two rows with the same product_id can be duplicates
SELECT product_id, price  → both product_id and price must match
SELECT sale_id, product_id → distinct sale_id values keep rows from being duplicates
```

A transaction row with a unique `sale_id` can become a “duplicate” of another transaction if the query **omits `sale_id`** and selects only attributes that happen to match. That is a decision about **output shape**, not the database deleting or modifying the underlying transaction.

## 2. Creating two sample multisets in PostgreSQL

The following examples use temporary tables existing within the current PostgreSQL session.

```sql
CREATE TEMP TABLE bag_a (
    row_id INTEGER PRIMARY KEY,
    value_key INTEGER
);

CREATE TEMP TABLE bag_b (
    row_id INTEGER PRIMARY KEY,
    value_key INTEGER
);

INSERT INTO bag_a (row_id, value_key) VALUES
    (1, 1),
    (2, 1),
    (3, 1),
    (4, 2),
    (5, 2),
    (6, 3),
    (7, NULL),
    (8, NULL);

INSERT INTO bag_b (row_id, value_key) VALUES
    (1, 1),
    (2, 1),
    (3, 2),
    (4, 2),
    (5, 2),
    (6, 4),
    (7, NULL);
```

Here, `row_id` uniquely identifies each **source row**, while the set operations will select only `value_key` to intentionally allow duplicates.

Inspecting the multiplicity in each table:

```sql
SELECT value_key, COUNT(*) AS occurrences
FROM bag_a
GROUP BY value_key
ORDER BY value_key NULLS LAST;

SELECT value_key, COUNT(*) AS occurrences
FROM bag_b
GROUP BY value_key
ORDER BY value_key NULLS LAST;
```

These counts match the `m_A` and `m_B` table in the previous section. We use `COUNT(*)` because we must count **rows where `value_key IS NULL` too**.

**Note:** `COUNT(value_key)` ignores `NULL`. Using it to count multiplicity in the `NULL` group would mistakenly yield 0 instead of 2 or 1. This is a critical pitfall when verifying `ALL` variants.

## 3. Formula table for every variant

For each value or tuple `v`, the two sides have occurrence counts `m_A(v)` and `m_B(v)`. The operations have these semantics:

| Operation | Multiplicity of `v` in result |
| --- | --- |
| `A UNION ALL B` | \(m_A(v)+m_B(v)\) |
| `A UNION DISTINCT B` | \(1\) if `v` is on at least one side, otherwise \(0\) |
| `A INTERSECT ALL B` | \(\min(m_A(v),m_B(v))\) |
| `A INTERSECT DISTINCT B` | \(1\) if `v` is on both sides, otherwise \(0\) |
| `A EXCEPT ALL B` | \(\max(m_A(v)-m_B(v),0)\) |
| `A EXCEPT DISTINCT B` | \(1\) if `v` is in A and not in B, otherwise \(0\) |

In the table, `DISTINCT` can be written explicitly for clarity. For `UNION`, `INTERSECT`, and `EXCEPT` in PostgreSQL, omitting `ALL` defaults to deduplication like `DISTINCT`.

Applying the formulas to the sample data:

| Value | A | B | `UNION ALL` | `INTERSECT ALL` | `A EXCEPT ALL B` | `B EXCEPT ALL A` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 2 | 5 | 2 | 1 | 0 |
| 2 | 2 | 3 | 5 | 2 | 0 | 1 |
| 3 | 1 | 0 | 1 | 0 | 1 | 0 |
| 4 | 0 | 1 | 1 | 0 | 0 | 1 |
| `NULL` | 2 | 1 | 3 | 1 | 1 | 0 |
| **Total rows** | **8** | **7** | **15** | **5** | **3** | **2** |

This is the “answer key” to verify against the SQL queries in the following sections.

## 4. UNION and UNION ALL: stack rows, then deduplicate or not?

### 4.1. UNION deduplicates by default

```sql
SELECT value_key FROM bag_a
UNION
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST;
```

The result has **5 distinct values**:

```text
1
2
3
4
NULL
```

Even though `1` appears three times in A and twice in B, default `UNION` keeps only **one** `1`. Likewise, all three `NULL` rows across both sides collapse into **one** `NULL` row under set-operator deduplication.

Explicit syntax:

```sql
SELECT value_key FROM bag_a
UNION DISTINCT
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST;
```

### 4.2. UNION ALL preserves all copies

```sql
SELECT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST;
```

The result has **15 rows**:

```text
1     (5 times)
2     (5 times)
3     (1 time)
4     (1 time)
NULL  (3 times)
```

`UNION ALL` does not remove duplicates **within A**, **within B**, or **between A and B**. It simply combines rows from both results under multiset semantics.

### 4.3. Verifying with COUNT(*)

Since reading 15 repeated rows on screen is error-prone, count per value:

```sql
WITH combined AS (
    SELECT value_key FROM bag_a
    UNION ALL
    SELECT value_key FROM bag_b
)
SELECT value_key, COUNT(*) AS occurrences
FROM combined
GROUP BY value_key
ORDER BY value_key NULLS LAST;
```

Result:

| `value_key` | `occurrences` |
| --- | ---: |
| 1 | 5 |
| 2 | 5 |
| 3 | 1 |
| 4 | 1 |
| `NULL` | 3 |

This verification step does not alter `UNION ALL`'s meaning; it merely **summarizes the output** so multiplicities are clear.

### 4.4. UNION ALL is not JOIN

`UNION ALL` stacks **rows from two queries** with matching column counts. It does not pair an A row with a B row by key:

```text
UNION ALL: A rows + B rows  → stacks two row sets into the same structure
JOIN:      A row × B row   → forms row pairs matching a join condition
```

If A has 3 rows of `1` and B has 2 rows of `1`:

- `UNION ALL` produces **5** rows of `1`.
- `INNER JOIN` on `A.value_key = B.value_key` can produce **3 × 2 = 6** row pairs.
- `INTERSECT ALL` produces **min(3, 2) = 2** rows of `1`.

The three operations answer three distinct questions. Looking at the same two tables does not make them interchangeable.

## 5. INTERSECT and INTERSECT ALL: common elements under set or multiset semantics

`INTERSECT` selects rows appearing on **both sides**.

### 5.1. INTERSECT defaults to DISTINCT

```sql
SELECT value_key FROM bag_a
INTERSECT
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST;
```

Result:

```text
1
2
NULL
```

There are **3 rows**, each value appearing once. `3` belongs only to A; `4` belongs only to B, so neither is in the intersection. Both sides contain `NULL`, so `INTERSECT` treats it as a shared value for duplicate-row purposes.

### 5.2. INTERSECT ALL preserves shared copy counts

PostgreSQL supports:

```sql
SELECT value_key FROM bag_a
INTERSECT ALL
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST;
```

The result has **5 rows**:

```text
1     (2 times)
2     (2 times)
NULL  (1 time)
```

Reason:

- `1` has 3 copies in A and 2 in B → keeps **2**.
- `2` has 2 copies in A and 3 in B → keeps **2**.
- `NULL` has 2 copies in A and 1 in B → keeps **1**.
- `3`/`4` are not on both sides → keeps **0**.

Formula:

\[
m_{A\ \mathrm{INTERSECT\ ALL}\ B}(v)
=\min(m_A(v),m_B(v))
\]

### 5.3. Verifying occurrence counts

```sql
WITH common_rows AS (
    SELECT value_key FROM bag_a
    INTERSECT ALL
    SELECT value_key FROM bag_b
)
SELECT value_key, COUNT(*) AS occurrences
FROM common_rows
GROUP BY value_key
ORDER BY value_key NULLS LAST;
```

| `value_key` | Row count |
| --- | ---: |
| 1 | 2 |
| 2 | 2 |
| `NULL` | 1 |

`INTERSECT ALL` does **not** return all matching pairs like `JOIN`. It keeps the **maximum number of one-to-one pairings** between the two multisets, i.e., the smaller of the two multiplicities.

### 5.4. When does INTERSECT ALL make sense?

One example is reconciling two files where duplicate lines are valid:

```text
List A: [SKU10, SKU10, SKU10, SKU20]
List B: [SKU10, SKU10, SKU20, SKU20]

INTERSECT DISTINCT: [SKU10, SKU20]
INTERSECT ALL:      [SKU10, SKU10, SKU20]
```

If you need to know **which codes appear in both files**, `INTERSECT` suffices. If you need to know **how many occurrences can be paired up** between the two files, `INTERSECT ALL` fits better.

However, do not confuse how many times a SKU appears with **actual physical inventory quantity**. If each row also carries a `quantity` column, determine whether each row represents one unit or a transaction with its own quantity before treating row copies as item counts.

## 6. EXCEPT and EXCEPT ALL: subtracting rows by existence vs. copy count

`EXCEPT` is directional: `A EXCEPT B` asks which rows in A **are not in B**. `EXCEPT ALL` asks **how many copies of each row** remain in A after subtracting B's copies.

### 6.1. EXCEPT defaults to DISTINCT

```sql
SELECT value_key FROM bag_a
EXCEPT
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST;
```

The result contains only:

```text
3
```

Why is `1` gone even though A has three copies and B only has two? Because `EXCEPT` **without `ALL`** thinks in sets: as long as `1` appears anywhere in B, `1` is **completely** removed from the output.

Likewise, `2` and `NULL` appear in B and are eliminated from `A EXCEPT B`. Only `3` exists in A without appearing in B.

### 6.2. EXCEPT ALL subtracts multiplicities, not values unconditionally

```sql
SELECT value_key FROM bag_a
EXCEPT ALL
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST;
```

The result has **3 rows**:

```text
1     (1 time)
3     (1 time)
NULL  (1 time)
```

Explanation:

- `1`: A has 3, B has 2 → `3 − 2 = 1` remains.
- `2`: A has 2, B has 3 → `max(2 − 3, 0) = 0` remains.
- `3`: A has 1, B has 0 → 1 remains.
- `NULL`: A has 2, B has 1 → 1 remains.

Formula:

\[
m_{A\ \mathrm{EXCEPT\ ALL}\ B}(v)
=\max(m_A(v)-m_B(v),0)
\]

**`EXCEPT ALL` never produces negative copy counts.** Having 100 copies of `v` in B does not leave A with “−99 copies”; the minimum count is 0.

### 6.3. Swapping sides produces a different result

```sql
SELECT value_key FROM bag_b
EXCEPT ALL
SELECT value_key FROM bag_a
ORDER BY value_key NULLS LAST;
```

Result:

```text
2
4
```

Because B has one more copy of `2` than A, and one copy of `4` that A lacks.

Comparison:

| Direction | Result of `EXCEPT ALL` |
| --- | --- |
| A minus B | `[1, 3, NULL]` |
| B minus A | `[2, 4]` |

`EXCEPT` and `EXCEPT ALL` are **non-commutative**: swapping the two sides changes the meaning.

### 6.4. Verifying with an aggregate query

```sql
WITH leftover AS (
    SELECT value_key FROM bag_a
    EXCEPT ALL
    SELECT value_key FROM bag_b
)
SELECT value_key, COUNT(*) AS occurrences
FROM leftover
GROUP BY value_key
ORDER BY value_key NULLS LAST;
```

Result:

| Value | Copies remaining |
| --- | ---: |
| 1 | 1 |
| 3 | 1 |
| `NULL` | 1 |

### 6.5. EXCEPT ALL differs from a NOT EXISTS anti-join

This is a vital distinction in SQL set operations vs. table joins.

Suppose A has **3** copies of `1`; B has **2** copies of `1`.

- `A EXCEPT ALL B` retains **1** copy of `1`.
- `A EXCEPT B` retains **0** copies of `1`.
- `WHERE NOT EXISTS` checking for a B row with the same `1` eliminates **all A rows equal to 1** because at least one matching B row exists.

`NOT EXISTS` asks “**is there any match?**”, whereas `EXCEPT ALL` asks “**how many copies remain after subtraction?**”.

The two operations produce markedly different results on duplicated data. Never replace `EXCEPT ALL` with an anti-join when business logic requires subtracting **occurrence counts**.

## 7. How is NULL treated in set operations?

In ordinary SQL predicates:

```sql
SELECT NULL::integer = NULL::integer AS equals_null;
```

The result is `NULL` (equivalent to `UNKNOWN`), not `TRUE`. However, **set-operator duplicate detection rules differ from `=` comparisons in `WHERE`**.

In PostgreSQL, rows containing `NULL` at the same positions are treated as **indistinct** when deduplicating or matching copy counts for set operations.

With our two sample tables:

| Operation on `value_key` | Number of `NULL` rows in result |
| --- | ---: |
| `UNION` | 1 |
| `UNION ALL` | 3 |
| `INTERSECT` | 1 |
| `INTERSECT ALL` | 1 |
| `A EXCEPT B` | 0 |
| `A EXCEPT ALL B` | 1 |
| `B EXCEPT ALL A` | 0 |

This is not an arbitrary exception. Whenever an operation must determine **which rows are duplicates**, it uses SQL's duplicate-equivalence semantics rather than applying a `WHERE col = NULL` filter.

### 7.1. GROUP BY NULL to verify copy counts

```sql
SELECT value_key, COUNT(*) AS occurrences
FROM bag_a
GROUP BY value_key
ORDER BY value_key NULLS LAST;
```

`GROUP BY` gathers all rows with `value_key = NULL` into **one group** with `COUNT(*) = 2`. This aligns with how duplicate groups are identified when explaining `UNION`/`INTERSECT`/`EXCEPT`.

### 7.2. COUNT(DISTINCT col) does not always equal the row count of SELECT DISTINCT col

In PostgreSQL:

```sql
SELECT COUNT(DISTINCT value_key) AS count_non_null_distinct
FROM bag_a;
-- 3: values 1, 2, 3

SELECT COUNT(*) AS count_distinct_rows
FROM (
    SELECT DISTINCT value_key FROM bag_a
) AS d;
-- 4: rows 1, 2, 3, NULL
```

`COUNT(DISTINCT value_key)` ignores `NULL`, while `SELECT DISTINCT value_key` can return a `NULL` row. When verifying set-operation results, to count **rows**, run `COUNT(*)` over a result subquery instead of substituting `COUNT(DISTINCT col)` if the column can be `NULL`.

### 7.3. Using IS NOT DISTINCT FROM in comparison emulations

PostgreSQL provides:

```sql
SELECT
    NULL::integer IS NOT DISTINCT FROM NULL::integer
        AS nulls_match;
-- TRUE
```

This expression is handy when writing a **same value or both `NULL`** comparison inside an `ALL` emulation query. However, syntax and availability vary by DBMS; the emulation section below also shows an explicit predicate for `NULL` comparisons.

## 8. Operations compare the entire ROW, not just one column

Consider two tuples:

```text
A: (customer_id=1, status='paid')
B: (customer_id=1, status='pending')
```

If you select only `customer_id`, both rows share value `1`. If you select both `customer_id` and `status`, they are **two distinct rows** because status differs.

PostgreSQL example:

```sql
WITH left_rows(customer_id, status) AS (
    VALUES
        (1, 'paid'::text),
        (1, 'paid'::text),
        (1, 'pending'::text),
        (2, 'paid'::text)
),
right_rows(customer_id, status) AS (
    VALUES
        (1, 'paid'::text),
        (1, 'cancelled'::text),
        (2, 'paid'::text)
)
SELECT customer_id, status FROM left_rows
INTERSECT ALL
SELECT customer_id, status FROM right_rows
ORDER BY customer_id, status;
```

Result:

| `customer_id` | `status` | Copy count |
| ---: | --- | ---: |
| 1 | paid | 1 |
| 2 | paid | 1 |

`(1, pending)` does not appear in B and is dropped. `(1, paid)` appears twice in A and once in B, so the multiset intersection retains one copy.

### 8.1. A unique ID column can make duplicates “disappear”

If you include `row_id` from `bag_a` and `bag_b`:

```sql
SELECT row_id, value_key FROM bag_a
UNION
SELECT row_id, value_key FROM bag_b;
```

deduplication operates on the pair `(row_id, value_key)`, not just `value_key`. Identical `row_id` values across two tables can accidentally collide into a duplicate pair; conversely, two rows sharing `value_key` with different `row_id`s remain **two distinct result rows**.

Thus, you cannot broadly claim “`UNION` removes all duplicate products” if the query also selects columns that keep rows unique. Always examine the exact **column list of the operation**.

### 8.2. Column count, data types, and positional alignment

Both branches of a set operation must have **matching column counts** and data types that the DBMS can resolve per corresponding position.

```sql
-- Valid: single INTEGER column on both sides.
SELECT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b;
```

```sql
-- INTENTIONALLY INVALID: two columns vs. one column.
SELECT row_id, value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b;
```

The second statement is rejected because column counts differ. Automatic type coercion between branches depends on the DBMS; casting can alter what counts as “the same row”. For example, comparing string code `'001'` with integer `1` should not be left to implicit casting when those codes have different business meanings.

### 8.3. Result column names generally come from the first branch

In PostgreSQL:

```sql
SELECT value_key AS item_code FROM bag_a
UNION ALL
SELECT value_key AS other_name FROM bag_b
ORDER BY item_code;
```

The output column name of a set operator follows the first branch's structure; `other_name` in the second branch does not rename the combined column. Use consistent aliases or wrap the set expression in a CTE for readability and so APIs do not break if one branch is later refactored.

## 9. Which operator does ALL belong to? Placement matters greatly

Compare:

```sql
SELECT DISTINCT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b;
```

against:

```sql
SELECT value_key FROM bag_a
UNION
SELECT value_key FROM bag_b;
```

The first query:

1. Deduplicates **only inside branch A** due to `SELECT DISTINCT`.
2. Keeps all copies in branch B.
3. Uses `UNION ALL` to append both outputs **without deduplicating across branches**.

On our sample data, A after `DISTINCT` has 4 rows (`1, 2, 3, NULL`); B has 7 rows; `UNION ALL` yields **11 rows**.

The second query uses `UNION` to deduplicate across **the entire combined result of both branches** and yields only **5 rows**.

Putting `DISTINCT` inside an inner `SELECT` and choosing `ALL`/`DISTINCT` on a set operator are **two decisions at two different levels**.

### 9.1. ALL does not automatically merge inner aggregations

```sql
SELECT customer_id, SUM(amount) AS total
FROM sales_a
GROUP BY customer_id

UNION ALL

SELECT customer_id, SUM(amount) AS total
FROM sales_b
GROUP BY customer_id;
```

If a customer appears in both source tables, the result contains **two summary rows for that customer** (one for A, one for B) rather than summing them into one total. `UNION ALL` merely stacks the two already-aggregated results.

To compute a combined total per customer:

```sql
WITH combined AS (
    SELECT customer_id, amount FROM sales_a
    UNION ALL
    SELECT customer_id, amount FROM sales_b
)
SELECT customer_id, SUM(amount) AS total_amount
FROM combined
GROUP BY customer_id;
```

This pattern is right when **every transaction row from both sources should contribute**. If both sources can contain **replicated copies of the same transaction**, summing like this double-counts; you then need business keys or deduplication at the **transaction level**, rather than blindly switching `UNION ALL` to `UNION` over columns that do not uniquely identify transactions.

## 10. Operator precedence and parentheses

When mixing `UNION`, `INTERSECT`, and `EXCEPT`, parentheses can change the result. In PostgreSQL:

- `INTERSECT` has higher precedence than `UNION` and `EXCEPT`.
- `UNION` and `EXCEPT` associate left-to-right unless parentheses alter grouping.
- `ALL`/`DISTINCT` keywords belong strictly to the **adjacent set operator** per syntax, never applying automatically across a compound chain.

### 10.1. Example where parentheses change the outcome

For value `1`:

- A has 3 copies.
- B has 2 copies.

Consider a query written without parentheses:

```sql
SELECT value_key FROM bag_a WHERE value_key = 1
UNION ALL
SELECT value_key FROM bag_b WHERE value_key = 1
INTERSECT
SELECT value_key FROM bag_b WHERE value_key = 1;
```

In PostgreSQL, `INTERSECT` binds tighter, so it means:

```text
A(1)
UNION ALL
(
    B(1) INTERSECT B(1)
)
```

`B(1) INTERSECT B(1)` with default `DISTINCT` yields only **one** row `1`. Thus the overall result has **3 + 1 = 4 rows of `1`**.

If you intentionally want to intersect after combining A and B, group the left side:

```sql
WITH combined AS (
    SELECT value_key FROM bag_a WHERE value_key = 1
    UNION ALL
    SELECT value_key FROM bag_b WHERE value_key = 1
),
common AS (
    SELECT value_key FROM combined
    INTERSECT
    SELECT value_key FROM bag_b WHERE value_key = 1
)
SELECT value_key
FROM common;
```

The result has only **one** row `1`: the default `INTERSECT` deduplicates the intersection.

### 10.2. CTEs make multi-stage operations clearer

For queries chaining multiple operators, name each intermediate result:

```sql
WITH
a_values AS (
    SELECT value_key FROM bag_a
),
b_values AS (
    SELECT value_key FROM bag_b
),
common_with_duplicates AS (
    SELECT value_key FROM a_values
    INTERSECT ALL
    SELECT value_key FROM b_values
)
SELECT value_key, COUNT(*) AS occurrences
FROM common_with_duplicates
GROUP BY value_key
ORDER BY value_key NULLS LAST;
```

CTEs communicate intent far better than an unparenthesized chain of `UNION`/`INTERSECT`/`EXCEPT`, especially when one operator uses `ALL` and another defaults to `DISTINCT`.

### 10.3. EXCEPT ALL is neither commutative nor generally associative

We already know:

```text
A EXCEPT ALL B ≠ B EXCEPT ALL A
```

Nor is it associative in general:

```text
(A EXCEPT ALL B) EXCEPT ALL C
can differ from
A EXCEPT ALL (B EXCEPT ALL C)
```

Example for a single value `v` with counts A=2, B=2, C=1:

```text
(A - B) - C = max(max(2-2,0)-1,0) = 0
A - (B - C) = max(2-max(2-1,0),0) = 1
```

Never move parentheses around `EXCEPT ALL` in a reconciliation query without re-verifying copy counts.

## 11. Which result do ORDER BY and LIMIT apply to?

Set operations produce a logical result set; final row order is **never guaranteed** without an `ORDER BY` at the desired level.

### 11.1. A trailing ORDER BY sorts the entire combined result

```sql
SELECT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b
ORDER BY value_key DESC NULLS LAST;
```

The trailing `ORDER BY` applies to the **combined result**, not just `bag_b`. Never assume `UNION ALL` always outputs all A rows before B rows in insertion order. Execution engines can alter emission order.

In PostgreSQL, an `ORDER BY` placed directly at the end of a set expression generally must reference **output column names** or column positions, rather than new computed expressions absent from the select list. To sort by complex expressions, wrap the set result in a subquery:

```sql
SELECT value_key
FROM (
    SELECT value_key FROM bag_a
    UNION ALL
    SELECT value_key FROM bag_b
) AS u
ORDER BY
    CASE WHEN value_key IS NULL THEN 1 ELSE 0 END,
    value_key;
```

### 11.2. A trailing LIMIT caps the entire result

```sql
SELECT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b
ORDER BY value_key NULLS LAST
LIMIT 5;
```

This query takes **at most 5 rows from the combined result**. It does not mean “take 5 rows from A and 5 rows from B”.

To take a specific number of rows from each source before combining, wrap each branch:

```sql
SELECT value_key
FROM (
    SELECT value_key
    FROM bag_a
    ORDER BY row_id
    LIMIT 3
) AS first_three_a

UNION ALL

SELECT value_key
FROM (
    SELECT value_key
    FROM bag_b
    ORDER BY row_id
    LIMIT 2
) AS first_two_b;
```

Then, if a deterministic final order is required, add `ORDER BY` to the **outermost set expression** or wrap it in an outer query. `ORDER BY` inside branch-limiting subqueries does not guarantee the final presentation order.

### 11.3. Do not use LIMIT to “quick-test” duplicate semantics

Without known ordering, `LIMIT 10` can give the misleading impression of fewer or more copies because you are viewing only a slice of the output. When studying set operators:

1. Count inputs by value.
2. Predict multiplicities using the formulas.
3. Run the full set expression.
4. Check `COUNT(*)` and `GROUP BY` on the result.
5. Add `LIMIT` only once display requirements are clear.

## 12. Business example: merging and reconciling two transaction feeds

Suppose a system receives two files listing transactions by **reference code**. The same code can appear multiple times due to legitimate repeated events or duplicate imports.

Let us create a separate dataset so it does not mix with `bag_a`/`bag_b`:

```sql
CREATE TEMP TABLE import_a (
    source_row INTEGER PRIMARY KEY,
    reference_code TEXT NOT NULL
);

CREATE TEMP TABLE import_b (
    source_row INTEGER PRIMARY KEY,
    reference_code TEXT NOT NULL
);

INSERT INTO import_a VALUES
    (1, 'INV-A'),
    (2, 'INV-A'),
    (3, 'INV-A'),
    (4, 'INV-B'),
    (5, 'INV-C');

INSERT INTO import_b VALUES
    (1, 'INV-A'),
    (2, 'INV-A'),
    (3, 'INV-B'),
    (4, 'INV-B'),
    (5, 'INV-D');
```

Input counts:

| Code | Count in A | Count in B |
| --- | ---: | ---: |
| INV-A | 3 | 2 |
| INV-B | 1 | 2 |
| INV-C | 1 | 0 |
| INV-D | 0 | 1 |

### 12.1. Codes present in both files

```sql
SELECT reference_code FROM import_a
INTERSECT
SELECT reference_code FROM import_b
ORDER BY reference_code;
```

Result contains only **INV-A** and **INV-B**.

If asking **how many rows can be matched per code**:

```sql
WITH matched AS (
    SELECT reference_code FROM import_a
    INTERSECT ALL
    SELECT reference_code FROM import_b
)
SELECT reference_code, COUNT(*) AS matched_occurrences
FROM matched
GROUP BY reference_code
ORDER BY reference_code;
```

Result:

| Code | `matched_occurrences` |
| --- | ---: |
| INV-A | 2 |
| INV-B | 1 |

### 12.2. Copies missing in B

```sql
WITH leftover AS (
    SELECT reference_code FROM import_a
    EXCEPT ALL
    SELECT reference_code FROM import_b
)
SELECT reference_code, COUNT(*) AS missing_in_b
FROM leftover
GROUP BY reference_code
ORDER BY reference_code;
```

Result:

| Code | Excess occurrences in A over B |
| --- | ---: |
| INV-A | 1 |
| INV-C | 1 |

This is an **occurrence-count reconciliation**. By contrast, plain `EXCEPT` only yields `INV-C`, because `INV-A` is present in B and therefore not completely absent.

### 12.3. Extra copies in B

```sql
WITH leftover AS (
    SELECT reference_code FROM import_b
    EXCEPT ALL
    SELECT reference_code FROM import_a
)
SELECT reference_code, COUNT(*) AS extra_in_b
FROM leftover
GROUP BY reference_code
ORDER BY reference_code;
```

Result:

| Code | Excess occurrences in B over A |
| --- | ---: |
| INV-B | 1 |
| INV-D | 1 |

Two-way reconciliation distinguishes **what A has missing in B** from **what B has extra compared to A**. Running `EXCEPT ALL` in only one direction misses discrepancies in the opposite direction.

### 12.4. Occurrence count does not replace transaction keys

Suppose `INV-A` represents **a single unique invoice**, and the three rows in A were actually three retries caused by network errors. In that case, normalize/deduplicate by **invoice key** before treating row occurrences as transaction counts.

Conversely, if each occurrence of `INV-A` represents a distinct event to reconcile, `EXCEPT ALL` captures count discrepancies more accurately than `EXCEPT`.

Therefore, before choosing `ALL`, answer:

> “Are two identical rows **two valid events**, or **one event accidentally duplicated**?”

No SQL operator knows the business answer on its own.

## 13. How to emulate INTERSECT ALL or EXCEPT ALL when unsupported

Some DBMSs support `UNION ALL` while lacking full `INTERSECT ALL` and `EXCEPT ALL` support in the running version. You can emulate them by **numbering each copy per value**.

Idea:

1. Partition each table by the value(s) being compared.
2. Number each copy of a value using `ROW_NUMBER()`: 1, 2, 3, ...
3. Pair each copy from A with the copy having the **same value and same sequence number** from B.
4. Paired copies form the multiset intersection; unpaired copies from A form the multiset difference A minus B.

### 13.1. Numbering copies

```sql
WITH
a_numbered AS (
    SELECT
        row_id,
        value_key,
        ROW_NUMBER() OVER (
            PARTITION BY value_key
            ORDER BY row_id
        ) AS occurrence_no
    FROM bag_a
),
b_numbered AS (
    SELECT
        row_id,
        value_key,
        ROW_NUMBER() OVER (
            PARTITION BY value_key
            ORDER BY row_id
        ) AS occurrence_no
    FROM bag_b
)
SELECT *
FROM a_numbered
ORDER BY value_key NULLS LAST, occurrence_no;
```

For `value_key = 1`, A is numbered `1, 2, 3`; B is numbered `1, 2`. For `value_key = NULL`, A gets `1, 2`; B gets `1`.

`ORDER BY row_id` here merely **picks a deterministic numbering across equivalent copies**. When emulating an operation that only returns `value_key`, which physical copy gets 1 or 2 does not affect the multiset result. If you need to know **which exact source row remains**, business logic must specify pairing order, keys, or attributes rather than relying solely on duplicate values.

### 13.2. Emulating INTERSECT ALL with INNER JOIN on occurrence number

```sql
WITH
a_numbered AS (
    SELECT
        value_key,
        ROW_NUMBER() OVER (
            PARTITION BY value_key ORDER BY row_id
        ) AS occurrence_no
    FROM bag_a
),
b_numbered AS (
    SELECT
        value_key,
        ROW_NUMBER() OVER (
            PARTITION BY value_key ORDER BY row_id
        ) AS occurrence_no
    FROM bag_b
)
SELECT a.value_key
FROM a_numbered AS a
JOIN b_numbered AS b
    ON a.occurrence_no = b.occurrence_no
   AND (
       a.value_key = b.value_key
       OR (a.value_key IS NULL AND b.value_key IS NULL)
   )
ORDER BY a.value_key NULLS LAST;
```

Result: two `1` rows, two `2` rows, and one `NULL` row — matching `INTERSECT ALL` in our example.

Why write the `NULL` check explicitly? Because `a.value_key = b.value_key` does not match when both are `NULL`. In PostgreSQL you can write concisely:

```sql
AND a.value_key IS NOT DISTINCT FROM b.value_key
```

This compares two values as **not distinct, even when both are `NULL`**. Null-safe syntax must be adapted to your target DBMS when porting.

### 13.3. Emulating EXCEPT ALL with LEFT JOIN keeping unmatched copies

```sql
WITH
a_numbered AS (
    SELECT
        value_key,
        ROW_NUMBER() OVER (
            PARTITION BY value_key ORDER BY row_id
        ) AS occurrence_no
    FROM bag_a
),
b_numbered AS (
    SELECT
        value_key,
        ROW_NUMBER() OVER (
            PARTITION BY value_key ORDER BY row_id
        ) AS occurrence_no
    FROM bag_b
)
SELECT a.value_key
FROM a_numbered AS a
LEFT JOIN b_numbered AS b
    ON a.occurrence_no = b.occurrence_no
   AND (
       a.value_key = b.value_key
       OR (a.value_key IS NULL AND b.value_key IS NULL)
   )
WHERE b.occurrence_no IS NULL
ORDER BY a.value_key NULLS LAST;
```

Result: `1`, `3`, and `NULL` — matching `A EXCEPT ALL B`.

Key points to read:

- The first two copies of `1` in A (`occurrence_no = 1, 2`) pair with B and are excluded.
- The third copy of `1` in A (`occurrence_no = 3`) finds no match in B and is kept.
- B has three copies of `2`; A only has two, so both of A's copies pair up, leaving zero `2`s.
- `3` exists only in A and is kept.
- For `NULL`, one of A's two copies pairs with B's copy; the remaining copy is kept.

Because `ROW_NUMBER()` always generates non-`NULL` sequence numbers, `WHERE b.occurrence_no IS NULL` reliably signals **no matching right-hand row**, avoiding confusion with `b.value_key IS NULL` which could be an actual data value.

### 13.4. Benefits and limitations of this emulation

Benefits:

- Works on any DBMS with window functions and standard `JOIN` syntax.
- Makes one-to-one copy pairing explicit.
- Allows preserving A's `row_id` metadata when needed, **once pairing rules are defined**.

Limitations:

- Can incur sorting/partitioning overhead to compute `ROW_NUMBER`.
- With multiple columns, you must compare **all value columns**, including per-column `NULL` rules.
- If data types have special collations or comparison semantics, partitioning, ordering, and join predicates must match the desired set operator's exact rules.
- Do not assume identical performance or edge-case behavior to a native engine's `ALL` implementation.

When your DBMS directly supports `EXCEPT ALL`/`INTERSECT ALL` and meets requirements, native syntax is usually **clearer**.

## 14. Emulating via count tables: formulas at the multiplicity level

Another approach is to **count first**, then compute min/max formulas. This is easy to inspect visually and handy for discrepancy reports.

```sql
WITH
count_a AS (
    SELECT value_key, COUNT(*) AS count_a
    FROM bag_a
    GROUP BY value_key
),
count_b AS (
    SELECT value_key, COUNT(*) AS count_b
    FROM bag_b
    GROUP BY value_key
),
counts AS (
    SELECT
        a.value_key,
        a.count_a,
        COALESCE(b.count_b, 0) AS count_b
    FROM count_a AS a
    LEFT JOIN count_b AS b
      ON a.value_key IS NOT DISTINCT FROM b.value_key
)
SELECT
    value_key,
    count_a,
    count_b,
    LEAST(count_a, count_b) AS intersect_all_count,
    GREATEST(count_a - count_b, 0) AS except_all_count
FROM counts
ORDER BY value_key NULLS LAST;
```

The result lists only values present in A:

| Value | A | B | `min(A,B)` | `max(A-B,0)` |
| --- | ---: | ---: | ---: | ---: |
| 1 | 3 | 2 | 2 | 1 |
| 2 | 2 | 3 | 2 | 0 |
| 3 | 1 | 0 | 0 | 1 |
| `NULL` | 2 | 1 | 1 | 1 |

Value `4` is absent from A, so it does not appear in `count_a`; it does not affect `A EXCEPT ALL B` or `A INTERSECT ALL B`. To report **all values from both A and B along with two-way differences**, use a `FULL OUTER JOIN` over both count tables with null-safe comparison.

### 14.1. Counting discrepancies vs. returning expanded rows

The query above returns **one row per value with copy counts**. It does not expand repeated rows like `EXCEPT ALL`. If a multiset row output is required, expand rows by `except_all_count`, for instance using `generate_series` in PostgreSQL:

```sql
WITH
count_a AS (
    SELECT value_key, COUNT(*) AS count_a
    FROM bag_a GROUP BY value_key
),
count_b AS (
    SELECT value_key, COUNT(*) AS count_b
    FROM bag_b GROUP BY value_key
),
remaining AS (
    SELECT
        a.value_key,
        GREATEST(a.count_a - COALESCE(b.count_b, 0), 0)
            AS copies_left
    FROM count_a AS a
    LEFT JOIN count_b AS b
      ON a.value_key IS NOT DISTINCT FROM b.value_key
)
SELECT r.value_key
FROM remaining AS r
CROSS JOIN LATERAL generate_series(1::bigint, r.copies_left) AS g(n)
ORDER BY r.value_key NULLS LAST;
```

This is a PostgreSQL illustration. For outputs with millions of copies, **expanding** back into physical rows can consume substantial resources; if the goal is merely a missing/excess count report, keeping `value_key, copies_left` is sufficient and usually more useful.

## 15. Empty sets vs. sets with duplicates

When one side has zero rows, `ALL` variants still behave distinctly:

Suppose A is `[1,1,2]` and E is an empty set.

| Operation | Result |
| --- | --- |
| `A UNION ALL E` | `[1,1,2]` |
| `A UNION E` | `[1,2]` |
| `A INTERSECT ALL E` | Empty |
| `A INTERSECT E` | Empty |
| `A EXCEPT ALL E` | `[1,1,2]` |
| `A EXCEPT E` | `[1,2]` |

**Surprising fact:** default `DISTINCT` `UNION` and `EXCEPT` still eliminate **internal duplicates inside A**, even when the other side is empty. Never conclude “if the right side is empty, `EXCEPT` preserves all copies of A”; that holds true only for `EXCEPT ALL`.

PostgreSQL example:

```sql
WITH empty_values(value_key) AS (
    SELECT NULL::integer WHERE FALSE
)
SELECT value_key FROM bag_a
EXCEPT ALL
SELECT value_key FROM empty_values;
```

The result has all **8 rows**, preserving bag A's multiplicities.

If changed to `EXCEPT`, the result drops to **4 distinct rows**: `1, 2, 3, NULL`.

## 16. ALL when combining more than two sources

Real problems often involve three files, three tables, or three time periods.

### 16.1. Combining three sources with UNION ALL

```sql
WITH
source_a(value_key) AS (
    VALUES (1), (1), (2)
),
source_b(value_key) AS (
    VALUES (1), (3)
),
source_c(value_key) AS (
    VALUES (2), (2), (4)
)
SELECT value_key FROM source_a
UNION ALL
SELECT value_key FROM source_b
UNION ALL
SELECT value_key FROM source_c
ORDER BY value_key;
```

Result:

```text
1, 1, 1, 2, 2, 2, 3, 4
```

Each value's multiplicity equals the **sum of multiplicities across all sources**. When all sources are genuinely independent, `UNION ALL` is natural. If sources can re-emit the same event, you need an event-identity reconciliation strategy.

### 16.2. Intersecting multiple sources

For three multisets A, B, C, the shared copy count of a value is:

\[
m_{\mathrm{INTERSECT\ ALL}}(v)
=\min(m_A(v),m_B(v),m_C(v))
\]

You can chain `INTERSECT ALL` on supporting systems; still use parentheses whenever the query mixes other operators to preserve exact intent.

### 16.3. Subtracting multiple sources requires clear direction

If the goal is “copies of A remaining after subtracting both B and C”, you likely need:

```text
(A EXCEPT ALL B) EXCEPT ALL C
```

In terms of multiplicity, this equals:

\[
\max(m_A(v)-m_B(v)-m_C(v),0)
\]

However, this is **not generally equivalent** to:

```text
A EXCEPT ALL (B EXCEPT ALL C)
```

Therefore, in multi-source reconciliations, specify *which sources are progressively subtracted from which* before assembling operators.

## 17. Performance: is ALL always faster than DISTINCT?

`UNION ALL` generally has an advantage when merely stacking results because it avoids the **global deduplication** work required by `UNION DISTINCT`. However, never conclude every `ALL` expression is always faster than every `DISTINCT` expression.

### 17.1. UNION ALL vs. UNION DISTINCT

Logically:

- `UNION ALL` appends outputs and keeps all rows.
- `UNION DISTINCT` must ensure duplicate rows appear only once, usually requiring a sort/unique or hash aggregate step depending on the optimizer.

Example:

```sql
EXPLAIN
SELECT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b;
```

and:

```sql
EXPLAIN
SELECT value_key FROM bag_a
UNION
SELECT value_key FROM bag_b;
```

PostgreSQL may display different plans for the two queries. On a few-row dataset, timing differences are negligible; on huge sets, deduplication cost can be substantial.

### 17.2. INTERSECT ALL and EXCEPT ALL still must track multiplicities

`INTERSECT ALL` does not merely concatenate rows; it must determine **which values appear on both sides and how many times**. `EXCEPT ALL` must likewise compute multiplicity differences. Hence they can still require hashing/sorting, counting, or intermediate structures.

Never deduce that adding `ALL` eliminates all comparison or row-grouping work. Real gains depend on copy counts, row sizes and types, execution plans, and resources.

### 17.3. Checking plans with EXPLAIN

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT value_key FROM bag_a
EXCEPT ALL
SELECT value_key FROM bag_b;
```

In PostgreSQL, `EXPLAIN ANALYZE` actually executes the query to measure timings and row counts. For read-only `SELECT`s on temporary tables like our examples, that is safe for practice; for data-modifying statements, do not run `EXPLAIN ANALYZE` carelessly in production.

Things to inspect: input row counts, post-operation row counts, sorts/hashes, memory, I/O, and timings. Never switch `EXCEPT ALL` to `EXCEPT` just because a plan looks faster — as shown, the two operations can return **different business results**.

### 17.4. Avoid expanding copies when a summary table suffices

In reconciliation systems, instead of returning millions of rows from `EXCEPT ALL`, sometimes a report showing **each code and its missing/extra count** is enough:

```text
reference_code | count_a | count_b | missing_in_b | extra_in_b
---------------+---------+---------+--------------+-----------
INV-A          | 3       | 2       | 1            | 0
INV-B          | 1       | 2       | 0            | 1
INV-C          | 1       | 0       | 1            | 0
INV-D          | 0       | 1       | 0            | 1
```

Keeping multiplicities in a summary table is easier to transmit via APIs, easier to log, and far cheaper in storage than materializing a new row for every leftover copy. Only “expand” output when business consumers strictly need individual rows.

## 18. DBMS support levels: do not assume every ALL variant exists

Distinguish the universal availability of `UNION ALL` from the support status of `INTERSECT ALL`/`EXCEPT ALL`.

| DBMS | `UNION ALL` | `INTERSECT ALL` / `EXCEPT ALL` | Notes |
| --- | --- | --- | --- |
| **PostgreSQL** | Yes | Yes | Directly supports all three `ALL` variants; examples here use PostgreSQL |
| **SQL Server** | Yes | No in standard T-SQL syntax | `INTERSECT`/`EXCEPT` use deduplicating semantics; `ALL` can be emulated with window functions |
| **SQLite** | Yes | No direct support in standard set syntax | Has `UNION ALL`; `INTERSECT`/`EXCEPT` deduplicate |
| **MySQL** | Yes | Version-dependent | MySQL 8.0.31+ added `INTERSECT`/`EXCEPT`; verify specific `ALL` variant support on your exact version |
| **Oracle Database** | Yes | Version/syntax-dependent | Many releases use `MINUS` for set difference; newer releases add `ALL` variants and corresponding operator names |
| **Other analytical engines** | Usually yes | Varies widely | Check exact engine/version documentation rather than extrapolating from standard SQL |

For instance, a PostgreSQL query:

```sql
SELECT value_key FROM bag_a
EXCEPT ALL
SELECT value_key FROM bag_b;
```

may fail to run verbatim on SQL Server or SQLite. In that case, choose between **emulating multiplicities** with `ROW_NUMBER`/count tables as in Sections 13–14, or **changing the requirement** to `EXCEPT DISTINCT` if the business genuinely only cares about completely absent values.

Never replace `EXCEPT ALL` with `EXCEPT` and treat them as equivalent merely to make the query compile on the target DBMS.

### 18.1. Different keywords do not imply different semantics

In traditional Oracle, `MINUS` is normally used for distinct set difference, corresponding to `EXCEPT DISTINCT` in many other engines. Newer versions and extended syntax may provide `MINUS ALL`/`EXCEPT ALL`, so check documentation for your exact release.

Operator naming is only one piece; also verify **duplicate semantics**, supported data types, and precedence when combining with other operators.

## 19. Common mistakes and how to handle them

| Common mistake or assumption | Consequence | Correct reasoning |
| --- | --- | --- |
| “`UNION` just stacks two tables.” | Drops rows with identical value tuples | `UNION` deduplicates by default; use `UNION ALL` when all rows must stay |
| “`INTERSECT ALL` is like `JOIN`.” | Predicts row count as product of both multiplicities | `INTERSECT ALL` uses **min**; `JOIN` can multiply **m_A × m_B** |
| “`EXCEPT ALL` removes every value present in B.” | Misses excess copies in A | `EXCEPT ALL` subtracts multiplicities via **max(A−B,0)** |
| “`EXCEPT` and `EXCEPT ALL` only differ in performance.” | Different reconciliation outputs | Distinguish set difference from copy-count subtraction |
| “`NOT EXISTS` equals `EXCEPT ALL`.” | Loses every A row that has at least one B match | Anti-join tests existence, not copy subtraction |
| “`NULL` cannot match `NULL`.” | Mispredicts copy counts in set operators | For set-operator duplicate matching, corresponding `NULL`s are treated as indistinct |
| “`COUNT(col)` counts all copies.” | Skips rows where `col IS NULL` | Use `COUNT(*)` when counting rows |
| “`SELECT DISTINCT` in A turns `UNION ALL` into `UNION`.” | Still keeps B duplicates and cross-branch duplicates | Branch `DISTINCT` affects only that branch |
| “Matching product codes alone make two rows duplicates.” | Other selected columns may still differ | Evaluate all output columns |
| “`ALL` orders output as A followed by B.” | Relies on unguaranteed ordering | Use `ORDER BY` when order is needed |
| “A trailing `LIMIT` limits each branch.” | Wrong row count from individual sources | Wrap each branch if per-branch `LIMIT` is needed |
| “`EXCEPT ALL` works in every DBMS.” | Syntax errors or silent semantic changes | Verify engine/version; emulate if necessary |
| “`UNION DISTINCT` is always better because it cleans duplicates.” | Can delete legitimate identical transactions | Establish business grain/keys before deduplicating |
| “Summing copy counts across aggregation levels is always valid.” | Risks double counting | Choose a clear partition level or source totals |

## 20. Practice exercises with answers

Exercises below use `bag_a` and `bag_b` from Section 2, unless `import_a`/`import_b` is specified.

### Exercise 1 — How many rows does UNION DISTINCT return?

```sql
SELECT value_key FROM bag_a
UNION
SELECT value_key FROM bag_b;
```

**Answer:** **5 rows** containing `1, 2, 3, 4, NULL`. Each value appears once in the result.

### Exercise 2 — How many rows and NULLs does UNION ALL return?

```sql
SELECT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b;
```

**Answer:** **15 rows**, including **3 `NULL` rows**; multiplicity of `1` is 5 and `2` is 5.

### Exercise 3 — How does INTERSECT differ from INTERSECT ALL?

```sql
SELECT value_key FROM bag_a
INTERSECT
SELECT value_key FROM bag_b;
```

and:

```sql
SELECT value_key FROM bag_a
INTERSECT ALL
SELECT value_key FROM bag_b;
```

**Answer:** `INTERSECT` returns **3 rows**: `1, 2, NULL`. `INTERSECT ALL` returns **5 rows**: two `1`s, two `2`s, one `NULL`.

### Exercise 4 — Does A EXCEPT B keep the number 1?

```sql
SELECT value_key FROM bag_a
EXCEPT
SELECT value_key FROM bag_b;
```

**Answer:** No. `EXCEPT` defaults to `DISTINCT` and eliminates all `1`s because B contains `1`. The result contains only **3**.

### Exercise 5 — What remains in A EXCEPT ALL B?

```sql
SELECT value_key FROM bag_a
EXCEPT ALL
SELECT value_key FROM bag_b;
```

**Answer:** `[1, 3, NULL]`, each appearing once. **3 rows** total.

### Exercise 6 — Reversing EXCEPT ALL

```sql
SELECT value_key FROM bag_b
EXCEPT ALL
SELECT value_key FROM bag_a;
```

**Answer:** `[2, 4]`, **2 rows** total. `EXCEPT ALL` is non-commutative.

### Exercise 7 — What if both sides have many copies?

Suppose A has 8 copies of `'X'` and B has 5 copies of `'X'`. Predict the multiplicity of `'X'` across all six variants.

| Operation | Copies of `X` |
| --- | ---: |
| `UNION ALL` | 13 |
| `UNION` | 1 |
| `INTERSECT ALL` | 5 |
| `INTERSECT` | 1 |
| `A EXCEPT ALL B` | 3 |
| `A EXCEPT B` | 0 |

**Explanation:** Apply sum, existence, and `min/max` formulas from Section 3 respectively.

### Exercise 8 — COUNT(DISTINCT) with NULL

```sql
SELECT COUNT(DISTINCT value_key) FROM bag_a;
```

and:

```sql
SELECT COUNT(*)
FROM (SELECT DISTINCT value_key FROM bag_a) AS d;
```

**Answer:** The first query returns **3** because `COUNT(DISTINCT col)` ignores `NULL`. The second returns **4** because `SELECT DISTINCT value_key` includes the `NULL` row.

### Exercise 9 — SELECT DISTINCT before UNION ALL

```sql
SELECT DISTINCT value_key FROM bag_a
UNION ALL
SELECT value_key FROM bag_b;
```

**Answer:** **11 rows** (A after `DISTINCT` has 4 rows; B has 7 rows). `UNION ALL` does not deduplicate across the two branches.

### Exercise 10 — INTERSECT ALL or JOIN for duplicated data?

A has three rows of `1`; B has two rows of `1`. How many pairs does an equality `INNER JOIN` produce, vs. how many `1` rows does `INTERSECT ALL` produce?

**Answer:** `JOIN` can produce **6 pairs**, while `INTERSECT ALL` produces **2 rows**. `JOIN` multiplies matches; multiset intersection takes the maximum common copy count.

### Exercise 11 — Reconciling two files with repeated codes

Given `import_a`/`import_b`:

- A: INV-A×3, INV-B×1, INV-C×1.
- B: INV-A×2, INV-B×2, INV-D×1.

Predict `A EXCEPT ALL B` and `B EXCEPT ALL A`.

**Answer:** `A − B` leaves `INV-A×1` and `INV-C×1`. `B − A` leaves `INV-B×1` and `INV-D×1`.

### Exercise 12 — What happens when ALL is missing?

A DBMS only supports default `DISTINCT` `EXCEPT`. An analyst changes `A EXCEPT ALL B` to `A EXCEPT B` so it runs. Does it preserve the reconciliation accurately?

**Answer:** No. On the sample data, `A EXCEPT ALL B` retains the excess copies of `1` and `NULL`, whereas `A EXCEPT B` keeps only `3`. You must emulate multiplicities using `ROW_NUMBER` or count tables if occurrence-count subtraction is genuinely required.

### Exercise 13 — Adding an ID column to the operation

Two different transactions share `product_code` but have distinct `sale_id`s. Compare:

```sql
SELECT product_code FROM source_a
UNION
SELECT product_code FROM source_b;
```

against:

```sql
SELECT sale_id, product_code FROM source_a
UNION
SELECT sale_id, product_code FROM source_b;
```

**Answer:** The first deduplicates by **product code**. The second deduplicates by **transaction ID–product code pair**, so it can retain more rows. Table names in this exercise are illustrative, not part of the initial temporary dataset.

### Exercise 14 — Verifying EXCEPT ALL with GROUP BY

Write a query counting remaining copies by `value_key`.

**Answer:**

```sql
WITH diff AS (
    SELECT value_key FROM bag_a
    EXCEPT ALL
    SELECT value_key FROM bag_b
)
SELECT value_key, COUNT(*) AS copies_left
FROM diff
GROUP BY value_key
ORDER BY value_key NULLS LAST;
```

Result: `1 → 1`, `3 → 1`, `NULL → 1`.

### Exercise 15 — Copy counts when the right side is empty

Suppose A = `[1,1,2]`, B = empty.

**Answer:** `A EXCEPT ALL B = [1,1,2]`; `A EXCEPT B = [1,2]`. `DISTINCT` still eliminates duplicates within A even when B has zero rows.

### Exercise 16 — Combining operators with parentheses

A has three copies of `1`, B has two copies of `1`. Calculate the row count for:

```text
A UNION ALL (B INTERSECT B)
```

and:

```text
(A UNION ALL B) INTERSECT B
```

where `INTERSECT` does not have `ALL`.

**Answer:** The first expression yields **4** copies of `1` (A has 3 and `B INTERSECT B` yields only 1). The second yields **1** copy of `1` because the outer `INTERSECT` deduplicates. Operator precedence and parentheses alter the result.

## 21. Reasoning checklist before using ALL

Whenever combining, intersecting, or subtracting SQL results, answer these questions:

1. **What does a single output row represent?** A transaction, an identifier, or a value combination?
2. **Can identical rows legitimately represent multiple real events?** If yes, `DISTINCT` may erase meaningful data.
3. **Which columns are compared?** Set operators examine all selected columns at their corresponding positions.
4. **Do you want existence or occurrence counts?** Existence only → `DISTINCT`; multiplicities needed → evaluate `ALL`.
5. **Is the right operation union, intersection, or difference?** `UNION`, `INTERSECT`, and `EXCEPT` serve different goals.
6. **If using `ALL`, which formula applies?** `UNION ALL: A+B`; `INTERSECT ALL: min(A,B)`; `EXCEPT ALL: max(A−B,0)`.
7. **Are there `NULL`s in the data?** Set-operator duplicate detection differs from `= NULL`; use `COUNT(*)` when counting rows.
8. **Are operator precedence and parentheses explicit?** `INTERSECT` may bind tighter than `UNION`/`EXCEPT`; with `EXCEPT ALL`, parentheses are especially critical.
9. **Are you aggregating before or after the set operation?** `UNION ALL` of per-customer totals does not automatically collapse into one row per customer.
10. **Is result ordering needed?** Put `ORDER BY` at the final level; `LIMIT` does not substitute for ordering.
11. **Do your DBMS and version support the needed variant?** If not, emulate multiplicities or clarify a business change; never silently switch to `DISTINCT`.
12. **Have you tested with 0, 1, and multiple copies?** Cover cases where A > B, B > A, and `NULL`s exist.

The core takeaway of this lesson is that **SQL can treat rows as a multiset where occurrence counts carry information**. `UNION ALL` preserves the sum of copies, `INTERSECT ALL` preserves shared overlap at minimum multiplicity, and `EXCEPT ALL` preserves leftover copies after subtracting multiplicity. Understanding this accurately prevents dropping valid events, reconciles copy discrepancies properly, and guides choosing the right set operation for your DBMS.
