# Reconciling Two Datasets to Find Added, Missing, or Changed Rows

A routine task in data management is **reconciling two versions**: yesterday's product catalog vs. today's, source data vs. warehouse data, or two report outputs before and after an adjustment. The question is rarely just “are the two tables identical?”, and usually breaks into three parts:

- **Added rows:** present in the **after** set, absent from the **before** set.
- **Missing rows (removed from the new set):** present in the **before** set, no longer in the **after** set.
- **Changed rows:** existing in **both sets under the same key**, yet one or more attributes no longer match.

In SQL, set operators such as `EXCEPT`, `INTERSECT`, and `UNION` are direct tools for finding **row-set differences**. However, when the goal is classifying **records with the same identifier whose data has changed**, we also need key-based matching, typically via `JOIN` and a `NULL`-safe comparison.

This lesson belongs to **Database SQL → Set Operations**. Examples use **PostgreSQL** for consistent syntax and output; differences in MySQL, SQL Server, SQLite, and Oracle are covered separately.

## 1. Clearly identify the “before set”, “after set”, and comparison target

Suppose an application stores two snapshots of a product catalog:

~~~text
                 BEFORE TIMESTAMP                  AFTER TIMESTAMP

                snapshot_before                  snapshot_after
                 /      |     \                   /      |     \
            P01, P02, P03, ...              P01, P02, P03, ...
                        |                              |
                        +-------- RECONCILE -----------+
                                     |
                          +----------+----------+
                          |          |          |
                       ADDED      REMOVED     CHANGED
                     (newly     (no longer   (same key,
                     present)    present)    different attrs)
~~~

Before writing SQL, answer three business questions:

1. **What is the comparison direction?** Running `after EXCEPT before` yields rows present only in **after**, not rows that disappeared.
2. **What is the record-identifying key?** For example, `sku` is a stable product code. If the same `sku` has a different price, that is **one product whose price changed**, not two distinct products.
3. **Which attributes should be compared?** Perhaps only price and stock; or also name, status, and category. Two sets are “identical” with respect to the **selected columns**, not necessarily every physical column.

A general classification formula:

| Category | Condition on key `K` and attributes `A` |
| --- | --- |
| **ADDED** | `K` appears in `after` but not in `before` |
| **REMOVED** | `K` appears in `before` but not in `after` |
| **CHANGED** | `K` is in both; at least one value in `A` differs |
| **UNCHANGED** | `K` is in both; all compared values in `A` are equivalent |

Defining **CHANGED** by **key** is the biggest difference from applying `EXCEPT` to **entire rows**.

## 2. Preparing two sample tables with added, missing, and changed data

Run the initialization below **once** on a practice PostgreSQL database without existing tables of the same names. Never run it on production tables. The data is intentionally kept small so discrepancies are easy to spot.

~~~sql
CREATE TABLE lab_set210_before (
    sku VARCHAR(12) PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    stock_count INTEGER CHECK (stock_count >= 0),
    product_status VARCHAR(12) NOT NULL
        CHECK (product_status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TABLE lab_set210_after (
    sku VARCHAR(12) PRIMARY KEY,
    product_name VARCHAR(80) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    stock_count INTEGER CHECK (stock_count >= 0),
    product_status VARCHAR(12) NOT NULL
        CHECK (product_status IN ('ACTIVE', 'INACTIVE'))
);

INSERT INTO lab_set210_before
    (sku, product_name, unit_price, stock_count, product_status)
VALUES
    ('P01', 'So tay',        120.00,  5,    'ACTIVE'),
    ('P02', 'But',            10.00, 10,    'ACTIVE'),
    ('P03', 'Ba lo',         350.00,  2,    'ACTIVE'),
    ('P04', 'Chuot',         200.00, NULL,  'ACTIVE'),
    ('P05', 'Giay note',      45.00,  3,    'ACTIVE'),
    ('P06', 'Ban phim',      280.00,  4,    'ACTIVE');

INSERT INTO lab_set210_after
    (sku, product_name, unit_price, stock_count, product_status)
VALUES
    ('P01', 'So tay',        120.00,  5,    'ACTIVE'),
    ('P02', 'But',            12.00, 10,    'ACTIVE'),
    ('P03', 'Ba lo',         350.00,  0,    'INACTIVE'),
    ('P04', 'Chuot',         200.00, NULL,  'ACTIVE'),
    ('P06', 'Ban phim',      280.00,  4,    'ACTIVE'),
    ('P07', 'Tai nghe',      400.00,  5,    'ACTIVE'),
    ('P08', 'Sac du phong',  250.00, NULL,  'ACTIVE');
~~~

`sku` is declared `PRIMARY KEY` in **each table**: within a snapshot, each product code appears at most once and is non-`NULL`. This constraint ensures key-based row matching will not produce unintended Cartesian pairs.

Inspect the data:

~~~sql
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_before
ORDER BY sku;

SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_after
ORDER BY sku;
~~~

| sku | Before: price | Before: stock | Before: status | After: price | After: stock | After: status |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| P01 | 120.00 | 5 | ACTIVE | 120.00 | 5 | ACTIVE |
| P02 | 10.00 | 10 | ACTIVE | 12.00 | 10 | ACTIVE |
| P03 | 350.00 | 2 | ACTIVE | 350.00 | 0 | INACTIVE |
| P04 | 200.00 | `NULL` | ACTIVE | 200.00 | `NULL` | ACTIVE |
| P05 | 45.00 | 3 | ACTIVE | — | — | — |
| P06 | 280.00 | 4 | ACTIVE | 280.00 | 4 | ACTIVE |
| P07 | — | — | — | 400.00 | 5 | ACTIVE |
| P08 | — | — | — | 250.00 | `NULL` | ACTIVE |

A **—** in the descriptive table means **no row exists** in that snapshot, not a row whose columns are all `NULL`.

On the sample data, the expected classification is:

| Status | Product codes | Count |
| --- | --- | ---: |
| **ADDED** | P07, P08 | 2 |
| **REMOVED** | P05 | 1 |
| **CHANGED** | P02, P03 | 2 |
| **UNCHANGED** | P01, P04, P06 | 3 |

The queries below compute these groups dynamically from the data rather than hardcoding SKU lists.

## 3. EXCEPT: difference between two row sets

In PostgreSQL, `EXCEPT` returns rows from the **left** query that do not appear in the **right** query:

~~~sql
SELECT cot_1, cot_2 FROM tap_A
EXCEPT
SELECT cot_1, cot_2 FROM tap_B;
~~~

You can read this as **A minus B**. Operand order is part of the meaning:

\[
A \setminus B \ne B \setminus A
\]

in the general case.

### 3.1. Finding all rows present only in the after snapshot

~~~sql
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_after
EXCEPT
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_before
ORDER BY sku;
~~~

The result has **4 rows**:

| sku | unit_price | stock_count | product_status | Explanation |
| --- | ---: | ---: | --- | --- |
| P02 | 12.00 | 10 | ACTIVE | Differs from old row because price changed |
| P03 | 350.00 | 0 | INACTIVE | Differs from old row because stock and status changed |
| P07 | 400.00 | 5 | ACTIVE | Code present only in after snapshot |
| P08 | 250.00 | `NULL` | ACTIVE | Code present only in after snapshot |

**Note:** full-column `after EXCEPT before` does not return only **key-new rows**. It also includes the **new versions of changed rows** like `P02` and `P03`. `EXCEPT` only knows whether an entire column tuple matches identically; it **does not pair two versions sharing the same `sku`**.

### 3.2. Reversing direction: rows present only in the before snapshot

~~~sql
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_before
EXCEPT
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_after
ORDER BY sku;
~~~

The result has **3 rows**: `P02` at price **10.00**, `P03` with stock **2** and status `ACTIVE`, plus `P05` (the vanished code).

Thus:

~~~text
AFTER EXCEPT BEFORE (all columns) = P02-new, P03-new, P07, P08
BEFORE EXCEPT AFTER (all columns) = P02-old, P03-old, P05
~~~

Two-way `EXCEPT` identifies **row versions lacking an identical counterpart**. However, when the requirement is “added, missing, changed by product”, we must match **keys first** and then compare attributes.

### 3.3. Default EXCEPT behaves as a set: removing duplicate rows

In PostgreSQL, `EXCEPT` without `ALL` deduplicates result rows. If a source table contains identical rows multiple times, ordinary `EXCEPT` does not reflect differences in **occurrence counts** of each row.

We will practice the `EXCEPT ALL` case in Section 11.

## 4. EXCEPT on keys: finding codes truly added or missing

When `sku` is the product-identifying key, select only the key column in the difference to distinguish **appearing** from **disappearing**.

### 4.1. ADDED: codes in after but not in before

~~~sql
SELECT sku
FROM lab_set210_after
EXCEPT
SELECT sku
FROM lab_set210_before
ORDER BY sku;
~~~

Result:

| sku |
| --- |
| P07 |
| P08 |

Here `P02` and `P03` **do not appear**, because those codes already existed in the before snapshot. Price or stock changes do not affect the question of **whether the key exists**.

### 4.2. REMOVED: codes in before that are no longer in after

~~~sql
SELECT sku
FROM lab_set210_before
EXCEPT
SELECT sku
FROM lab_set210_after
ORDER BY sku;
~~~

Result contains only:

| sku |
| --- |
| P05 |

In the context of two snapshots, “REMOVED” means **this code is absent from the after set**. It does not necessarily prove the product was deleted from all source tables: it could have been excluded by a filter, a different date range, missing upstream input, or changed extraction rules. Confirm both sets share the same scope before interpreting discrepancies as real business changes.

### 4.3. INTERSECT: keys present in both sets

`INTERSECT` takes the intersection, i.e., rows appearing on both sides:

~~~sql
SELECT sku
FROM lab_set210_before
INTERSECT
SELECT sku
FROM lab_set210_after
ORDER BY sku;
~~~

Result includes **P01, P02, P03, P04, P06**.

| Operation on key lists | Sample result | Meaning |
| --- | --- | --- |
| `after EXCEPT before` | P07, P08 | Added codes |
| `before EXCEPT after` | P05 | Codes missing in after |
| `before INTERSECT after` | P01, P02, P03, P04, P06 | Codes present in both, **unknown whether attributes changed** |

**Key-list intersection does not mean “unchanged rows”.** `P02` and `P03` belong to the key intersection even though their attributes changed.

## 5. INTERSECT on full rows: finding completely identical rows

If the goal is rows that are **identical across all selected columns**, use `INTERSECT` on the full record:

~~~sql
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_before
INTERSECT
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_after
ORDER BY sku;
~~~

Result:

| sku | product_name | unit_price | stock_count | product_status |
| --- | --- | ---: | ---: | --- |
| P01 | So tay | 120.00 | 5 | ACTIVE |
| P04 | Chuot | 200.00 | `NULL` | ACTIVE |
| P06 | Ban phim | 280.00 | 4 | ACTIVE |

These are precisely the three **UNCHANGED** rows across **all five columns** in this exercise.

Notable detail: `P04` has `stock_count = NULL` in both tables, yet it still appears in `INTERSECT`. In SQL set operations, rows are compared under set duplicate semantics; two `NULL` values at corresponding positions are treated as **indistinct** for row-matching purposes. This **differs** from the ordinary comparison `NULL = NULL`, which evaluates to `UNKNOWN`.

Standalone example:

~~~sql
-- PostgreSQL: zero rows, because two NULL rows are considered duplicates
-- under EXCEPT semantics.
SELECT NULL::integer
EXCEPT
SELECT NULL::integer;
~~~

Never rely on `a = b` to check whether two nullable values are identical. The next section uses explicit `NULL`-safe comparisons.

## 6. Key-based join to find CHANGED: same code, differing attributes

To find **CHANGED** rows, we need both the before and after records on **the same comparison row**. Use an `INNER JOIN` on the key:

~~~sql
SELECT
    b.sku,
    b.product_name AS old_name,
    a.product_name AS new_name,
    b.unit_price AS old_price,
    a.unit_price AS new_price,
    b.stock_count AS old_stock,
    a.stock_count AS new_stock,
    b.product_status AS old_status,
    a.product_status AS new_status
FROM lab_set210_before AS b
JOIN lab_set210_after AS a
    ON a.sku = b.sku
WHERE b.product_name IS DISTINCT FROM a.product_name
   OR b.unit_price IS DISTINCT FROM a.unit_price
   OR b.stock_count IS DISTINCT FROM a.stock_count
   OR b.product_status IS DISTINCT FROM a.product_status
ORDER BY b.sku;
~~~

Result contains only **P02 and P03**:

| sku | old_price | new_price | old_stock | new_stock | old_status | new_status |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| P02 | 10.00 | 12.00 | 10 | 10 | ACTIVE | ACTIVE |
| P03 | 350.00 | 350.00 | 2 | 0 | ACTIVE | INACTIVE |

These two codes appear in **both tables**, with at least one differing attribute. `P04` is excluded because it has price 200, stock `NULL`, and status `ACTIVE` at both snapshots.

### 6.1. Why use IS DISTINCT FROM instead of <>?

For two **non-`NULL`** values, `x IS DISTINCT FROM y` behaves much like `x <> y`. With `NULL`, however, the two comparisons diverge:

| `x` | `y` | `x <> y` | `x IS DISTINCT FROM y` |
| --- | --- | --- | --- |
| 10 | 12 | TRUE | TRUE |
| 10 | 10 | FALSE | FALSE |
| `NULL` | `NULL` | UNKNOWN | FALSE |
| `NULL` | 0 | UNKNOWN | TRUE |
| 0 | `NULL` | UNKNOWN | TRUE |

In PostgreSQL, `IS DISTINCT FROM` always returns **TRUE/FALSE**, even with `NULL`:

- Both `NULL` → **not distinct**.
- One `NULL`, the other a value → **distinct**.
- Two non-`NULL` equal values → **not distinct**.
- Two non-`NULL` unequal values → **distinct**.

If you only write:

~~~sql
-- Easily misses cases where one side is NULL and the other has a value.
WHERE b.stock_count <> a.stock_count
~~~

then transitions like “`NULL` → 0” or “5 → `NULL`” go undetected because the comparison yields `UNKNOWN`. `IS DISTINCT FROM` solves nullable column comparison directly.

### 6.2. Shorthand via row comparison in PostgreSQL

PostgreSQL allows using `ROW(...)` with `IS DISTINCT FROM`:

~~~sql
SELECT b.sku
FROM lab_set210_before AS b
JOIN lab_set210_after AS a
    ON a.sku = b.sku
WHERE ROW(
        b.product_name,
        b.unit_price,
        b.stock_count,
        b.product_status
    ) IS DISTINCT FROM ROW(
        a.product_name,
        a.unit_price,
        a.stock_count,
        a.product_status
    )
ORDER BY b.sku;
~~~

The result is still **P02, P03**. This form is neat when comparing **the exact same tuple of attributes** in the same order on both sides, though listing individual `IS DISTINCT FROM` predicates can be easier to audit and adjust when adding/removing columns.

Never replace a structured value comparison by arbitrarily concatenating an entire row into a string with delimiters or hashing it without defining normalization rules for `NULL`, data types, datetime formats, and delimiter collisions.

## 7. FULL OUTER JOIN: classifying all four states in one query

`FULL OUTER JOIN` retains:

- Rows with **matching keys** on both sides.
- Rows present only in the **before** table, with after-side columns set to `NULL`.
- Rows present only in the **after** table, with before-side columns set to `NULL`.

This lets you label **ADDED**, **REMOVED**, **CHANGED**, or **UNCHANGED** in a single `CASE`.

~~~sql
SELECT
    COALESCE(b.sku, a.sku) AS sku,
    CASE
        WHEN b.sku IS NULL THEN 'ADDED'
        WHEN a.sku IS NULL THEN 'REMOVED'
        WHEN b.product_name IS DISTINCT FROM a.product_name
          OR b.unit_price IS DISTINCT FROM a.unit_price
          OR b.stock_count IS DISTINCT FROM a.stock_count
          OR b.product_status IS DISTINCT FROM a.product_status
            THEN 'CHANGED'
        ELSE 'UNCHANGED'
    END AS change_type,
    b.unit_price AS old_price,
    a.unit_price AS new_price,
    b.stock_count AS old_stock,
    a.stock_count AS new_stock
FROM lab_set210_before AS b
FULL OUTER JOIN lab_set210_after AS a
    ON a.sku = b.sku
ORDER BY sku;
~~~

Classification result:

| sku | change_type | old_price | new_price | old_stock | new_stock |
| --- | --- | ---: | ---: | ---: | ---: |
| P01 | UNCHANGED | 120.00 | 120.00 | 5 | 5 |
| P02 | CHANGED | 10.00 | 12.00 | 10 | 10 |
| P03 | CHANGED | 350.00 | 350.00 | 2 | 0 |
| P04 | UNCHANGED | 200.00 | 200.00 | `NULL` | `NULL` |
| P05 | REMOVED | 45.00 | `NULL` | 3 | `NULL` |
| P06 | UNCHANGED | 280.00 | 280.00 | 4 | 4 |
| P07 | ADDED | `NULL` | 400.00 | `NULL` | 5 |
| P08 | ADDED | `NULL` | 250.00 | `NULL` | `NULL` |

Reading the `CASE` properly:

1. `b.sku IS NULL` means **no before row** exists for an after-side key → `ADDED`.
2. `a.sku IS NULL` means **no after row** exists for a before-side key → `REMOVED`.
3. When both keys exist, compare the four attributes to detect `CHANGED`.
4. If no attribute differs, conclude `UNCHANGED`.

`sku` in both tables is declared **`PRIMARY KEY NOT NULL`**. Therefore, checking `b.sku IS NULL` or `a.sku IS NULL` after `FULL JOIN` is a reliable signal that the **corresponding side has no match**. If the indicator column itself allowed `NULL`, you could not draw that conclusion mechanically.

`COALESCE(b.sku, a.sku)` picks the key from whichever side exists, allowing `P05`, `P07`, and `P08` to display even when the opposite side is absent.

### 7.1. Filtering to only the three change types, excluding UNCHANGED

To produce a changelog list, wrap the classification query in a CTE:

~~~sql
WITH comparison AS (
    SELECT
        COALESCE(b.sku, a.sku) AS sku,
        CASE
            WHEN b.sku IS NULL THEN 'ADDED'
            WHEN a.sku IS NULL THEN 'REMOVED'
            WHEN ROW(
                b.product_name, b.unit_price, b.stock_count, b.product_status
            ) IS DISTINCT FROM ROW(
                a.product_name, a.unit_price, a.stock_count, a.product_status
            ) THEN 'CHANGED'
            ELSE 'UNCHANGED'
        END AS change_type,
        b.unit_price AS old_price,
        a.unit_price AS new_price
    FROM lab_set210_before AS b
    FULL OUTER JOIN lab_set210_after AS a
        ON a.sku = b.sku
)
SELECT sku, change_type, old_price, new_price
FROM comparison
WHERE change_type <> 'UNCHANGED'
ORDER BY sku;
~~~

Result contains **P02, P03, P05, P07, P08**: 2 `CHANGED`, 1 `REMOVED`, and 2 `ADDED`. In the outer query, `change_type` is a **computed column from the CTE**, so `WHERE` can filter on it without repeating the `CASE` expression.

### 7.2. Quickly counting rows in each state

~~~sql
WITH comparison AS (
    SELECT
        CASE
            WHEN b.sku IS NULL THEN 'ADDED'
            WHEN a.sku IS NULL THEN 'REMOVED'
            WHEN b.product_name IS DISTINCT FROM a.product_name
              OR b.unit_price IS DISTINCT FROM a.unit_price
              OR b.stock_count IS DISTINCT FROM a.stock_count
              OR b.product_status IS DISTINCT FROM a.product_status
                THEN 'CHANGED'
            ELSE 'UNCHANGED'
        END AS change_type
    FROM lab_set210_before AS b
    FULL OUTER JOIN lab_set210_after AS a
        ON a.sku = b.sku
)
SELECT change_type, COUNT(*) AS product_count
FROM comparison
GROUP BY change_type
ORDER BY change_type;
~~~

| change_type | product_count |
| --- | ---: |
| ADDED | 2 |
| CHANGED | 2 |
| REMOVED | 1 |
| UNCHANGED | 3 |

When each snapshot has unique non-`NULL` keys, the total number of codes in the **union of both key sets** is **8**. The four classification buckets must also sum to **8**. The before table has **6 codes** (`1 REMOVED + 2 CHANGED + 3 UNCHANGED`), and the after table has **7 codes** (`2 ADDED + 2 CHANGED + 3 UNCHANGED`).

## 8. Finding out specifically which columns changed

A `CHANGED` label alone may not tell operators what happened. When reconciling for inventory audits or data entry, you often need **old values, new values, and the names of differing columns**.

~~~sql
SELECT
    b.sku,
    CONCAT_WS(', ',
        CASE WHEN b.product_name IS DISTINCT FROM a.product_name
            THEN 'product_name' END,
        CASE WHEN b.unit_price IS DISTINCT FROM a.unit_price
            THEN 'unit_price' END,
        CASE WHEN b.stock_count IS DISTINCT FROM a.stock_count
            THEN 'stock_count' END,
        CASE WHEN b.product_status IS DISTINCT FROM a.product_status
            THEN 'product_status' END
    ) AS changed_columns,
    b.unit_price AS old_price,
    a.unit_price AS new_price,
    b.stock_count AS old_stock,
    a.stock_count AS new_stock,
    b.product_status AS old_status,
    a.product_status AS new_status
FROM lab_set210_before AS b
JOIN lab_set210_after AS a
    ON a.sku = b.sku
WHERE b.product_name IS DISTINCT FROM a.product_name
   OR b.unit_price IS DISTINCT FROM a.unit_price
   OR b.stock_count IS DISTINCT FROM a.stock_count
   OR b.product_status IS DISTINCT FROM a.product_status
ORDER BY b.sku;
~~~

Result:

| sku | changed_columns | Explanation |
| --- | --- | --- |
| P02 | unit_price | Price changed from 10.00 to 12.00 |
| P03 | stock_count, product_status | Stock changed from 2 to 0; ACTIVE became INACTIVE |

PostgreSQL's `CONCAT_WS` concatenates non-`NULL` arguments with the separator `', '` between them. Unmatched `CASE WHEN ... THEN ... END` branches return `NULL`, so unchanged column names are omitted from the string.

This is a **report presentation technique**, not necessarily the optimal schema for a long-term audit system. For precise audit trails, consider generating **one row per changed column** or storing before/after value pairs in a dedicated audit structure.

## 9. Using NOT EXISTS and LEFT JOIN to find added and missing rows

`EXCEPT` on keys is concise, yet not the only way to check **codes absent from the other set**. Two common alternatives are `NOT EXISTS` and outer joins.

### 9.1. ADDED using NOT EXISTS

~~~sql
SELECT a.sku, a.product_name
FROM lab_set210_after AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_set210_before AS b
    WHERE b.sku = a.sku
)
ORDER BY a.sku;
~~~

Result: **P07, P08**.

Semantically, `NOT EXISTS` asks: “Is there **no row** in before carrying this same `sku`?”. It is especially useful when the match condition involves **multiple columns** or additional business predicates.

### 9.2. REMOVED using LEFT JOIN

~~~sql
SELECT b.sku, b.product_name
FROM lab_set210_before AS b
LEFT JOIN lab_set210_after AS a
    ON a.sku = b.sku
WHERE a.sku IS NULL
ORDER BY b.sku;
~~~

Result: **P05**.

Because `a.sku` is a non-`NULL` key whenever a real row exists, `a.sku IS NULL` after `LEFT JOIN` proves no matching row was found in the after snapshot.

### 9.3. Why can NOT IN cause confusion with NULL?

On our two sample tables, `sku` is a non-`NULL` primary key, so `NOT IN (SELECT sku ...)` can yield the same result under those constraints. Yet if the subquery list contains even one `NULL`, `NOT IN` can evaluate to **`UNKNOWN`** and drop rows that appear “not in the list”.

Standalone example:

~~~sql
SELECT
    'P99'::text NOT IN (
        SELECT 'P01'::text
        UNION ALL
        SELECT NULL::text
    ) AS not_in_result;
~~~

`not_in_result` evaluates to **`NULL`** (`UNKNOWN`), not `TRUE`. Therefore, for “no related row exists”, `NOT EXISTS` is clearer and far safer when lists may contain missing values.

## 10. Combining with UNION ALL to build a labeled discrepancy list

`UNION ALL` stacks results **vertically** and **preserves row occurrences**. We can use it to merge `ADDED`, `REMOVED`, and `CHANGED` sets into one unified report list.

~~~sql
WITH added AS (
    SELECT a.sku, 'ADDED'::text AS change_type
    FROM lab_set210_after AS a
    WHERE NOT EXISTS (
        SELECT 1
        FROM lab_set210_before AS b
        WHERE b.sku = a.sku
    )
),
removed AS (
    SELECT b.sku, 'REMOVED'::text AS change_type
    FROM lab_set210_before AS b
    WHERE NOT EXISTS (
        SELECT 1
        FROM lab_set210_after AS a
        WHERE a.sku = b.sku
    )
),
changed AS (
    SELECT b.sku, 'CHANGED'::text AS change_type
    FROM lab_set210_before AS b
    JOIN lab_set210_after AS a
        ON a.sku = b.sku
    WHERE ROW(
        b.product_name, b.unit_price, b.stock_count, b.product_status
    ) IS DISTINCT FROM ROW(
        a.product_name, a.unit_price, a.stock_count, a.product_status
    )
)
SELECT sku, change_type FROM added
UNION ALL
SELECT sku, change_type FROM removed
UNION ALL
SELECT sku, change_type FROM changed
ORDER BY sku;
~~~

Result:

| sku | change_type |
| --- | --- |
| P02 | CHANGED |
| P03 | CHANGED |
| P05 | REMOVED |
| P07 | ADDED |
| P08 | ADDED |

The subqueries in these three CTEs define **key-disjoint** sets whenever predicates are right and keys are unique per snapshot. Thus `UNION ALL` is the clearest choice: **stack the change groups** without needing deduplication. Using `UNION` would produce the same sample output, yet adds a deduplication step and can mask logic bugs where branches were supposed to be mutually exclusive.

`ORDER BY sku` sits at the **end of the union** to sort the combined output. Never assume branch read order or `UNION ALL` listing order guarantees output order.

## 11. Distinguishing DISTINCT and ALL set operations when duplicates exist

`lab_set210_before` and `lab_set210_after` have primary keys, so neither contains two products with the same code. Yet data imported from **CSV files**, **logs**, **`JOIN` outputs**, **staging tables**, or **undeduped reports** can contain identical repeated rows.

In those situations, distinguish:

- **Set:** cares only whether a row **appears or not**.
- **Multiset (*bag*):** also cares **how many times a row appears**.

### 11.1. EXCEPT and EXCEPT ALL are not the same

Example with two inline multisets:

~~~sql
WITH
old_rows(code) AS (
    VALUES ('A'), ('A'), ('B')
),
new_rows(code) AS (
    VALUES ('A'), ('B')
)
SELECT code FROM old_rows
EXCEPT
SELECT code FROM new_rows;
~~~

The result has **zero rows** because as **sets of distinct values**, both before and after consist of `A` and `B`.

However, if the goal is “detect that **one occurrence of A is missing**”, use PostgreSQL's `EXCEPT ALL`:

~~~sql
WITH
old_rows(code) AS (
    VALUES ('A'), ('A'), ('B')
),
new_rows(code) AS (
    VALUES ('A'), ('B')
)
SELECT code FROM old_rows
EXCEPT ALL
SELECT code FROM new_rows;
~~~

Result:

| code |
| --- |
| A |

`EXCEPT ALL` preserves the **occurrence-count difference**: `A` appeared 2 times before and 1 time after, leaving 1 in the difference; `B` appeared once on each side, leaving 0.

| Operation | Duplicate handling |
| --- | --- |
| `UNION` | Combines two sets and removes duplicate rows |
| `UNION ALL` | Appends both inputs, keeping all occurrences |
| `INTERSECT` | Takes intersection, each distinct row at most once |
| `INTERSECT ALL` | Takes intersection using the smaller occurrence count across both sides |
| `EXCEPT` | Takes difference of distinct rows |
| `EXCEPT ALL` | Takes difference by remaining excess occurrence count |

In PostgreSQL, these `ALL` variants are supported. Support for `EXCEPT ALL` and `INTERSECT ALL` varies across SQL dialects and versions; never use them verbatim if your target DBMS lacks them.

### 11.2. “A changed row” is hard to define without a key

Suppose before had two rows named `A`, and after has one `A` and one `B`. Set operations can report **one fewer A and one added B**, yet cannot prove which `A` was **edited into `B`** without a key identifying individual records.

To label a record **CHANGED**, you need a **stable business key**, surrogate key, or explicit matching rule. When data lacks reliable keys, report only **value or occurrence-count discrepancies**, without asserting one-to-one identity between before and after rows.

## 12. Prerequisites for accurate reconciliation

### 12.1. Both SELECTs in a set operation must be compatible

For `UNION`, `INTERSECT`, and `EXCEPT`, both sides must have the **same number of columns**, and columns at corresponding positions must have **combinable/comparable data types** per DBMS rules.

Valid example:

~~~sql
SELECT sku, unit_price, stock_count
FROM lab_set210_before
EXCEPT
SELECT sku, unit_price, stock_count
FROM lab_set210_after;
~~~

Semantically wrong example:

~~~sql
-- Right column count, but wrong order and incompatible data types.
SELECT sku, unit_price, stock_count
FROM lab_set210_before
EXCEPT
SELECT unit_price, sku, stock_count
FROM lab_set210_after;
~~~

SQL **matches columns by position**, never aligning by column name automatically. Pairing a string code column with a numeric column at the same position triggers a type error. Even when types happen to match, misaligned positions produce meaningless diffs.

List columns **explicitly** in the exact same order instead of using `SELECT *`. If a source schema adds a column, `SELECT *` can shift reconciliation scope, break the query, or flag rows as “changed” due to an attribute the business does not care to track.

### 12.2. Select identical data scope

Both snapshots must share the same definition of:

- Capture timestamp and **completed batch cutoff**.
- Filters for status, business unit, tenant, region, or date window.
- Row visibility permissions (e.g., row-level access policies).
- Rules for soft-deleted records, archived data, and pending states.

If before contains **all products** while after contains only **ACTIVE products**, `INACTIVE` codes will be falsely flagged as missing even though they were never deleted. Mismatched filters create **false discrepancies**.

### 12.3. Normalize data before comparing if business rules require it

Two values can differ in representation while being business-equivalent:

| Source data | Target data | Question to clarify |
| --- | --- | --- |
| `'But'` | `'but'` | Are product names case-sensitive? |
| `'But '` | `'But'` | Is trailing whitespace meaningful or an entry artifact? |
| `12.0` | `12.00` | Comparing **numeric values** or formatted strings? |
| `NULL` | `''` | Are missing data and empty strings treated as identical? |
| A UTC timestamp | Same instant in another timezone | Comparing **instants in time** or display strings? |

For example, to compare names ignoring leading/trailing whitespace and letter casing in PostgreSQL, normalize on **both sides**:

~~~sql
SELECT sku, LOWER(BTRIM(product_name)) AS normalized_name
FROM lab_set210_before
EXCEPT
SELECT sku, LOWER(BTRIM(product_name)) AS normalized_name
FROM lab_set210_after;
~~~

Normalization rules must be **agreed upon upfront**, because normalization can erase discrepancies the system actually wants to catch. Never silently turn `NULL` into `0`, or collapse distinct product codes together, without an explicit requirement.

### 12.4. Keys must be stable and complete

This lesson uses a globally unique `sku` within the practice database. In multi-tenant systems where multiple companies share code `P01`, the real key may be **`(tenant_id, sku)`**. Then:

~~~sql
-- Illustrative example with two hypothetical tables keyed by (tenant_id, sku).
SELECT ...
FROM inventory_before AS b
FULL OUTER JOIN inventory_after AS a
    ON a.tenant_id = b.tenant_id
   AND a.sku = b.sku;
~~~

Joining solely on `sku` can match tenant A's `P01` with tenant B's `P01`, causing false diffs, row multiplication, or attributing changes to the wrong owner.

Conversely, if an **identifier key is renamed** between snapshots, key-based reconciliation reports one `REMOVED` row and one `ADDED` row, **without knowing it was a renamed entity**. Detecting “key renames” requires another **immutable ID** or a business-verified mapping table.

## 13. Building a reconciliation report: from results to decisions

A report typically needs both **detailed rows** and **summary counts**:

~~~text
Comparing before snapshot and after snapshot

Before keys: 6                After keys: 7
Union keys:  8

ADDED:       2  (P07, P08)
REMOVED:     1  (P05)
CHANGED:     2  (P02, P03)
UNCHANGED:   3  (P01, P04, P06)
~~~

These numbers balance cleanly by key:

~~~text
Before = REMOVED + CHANGED + UNCHANGED = 1 + 2 + 3 = 6
After  = ADDED   + CHANGED + UNCHANGED = 2 + 2 + 3 = 7
Union  = ADDED   + REMOVED + CHANGED + UNCHANGED = 8
~~~

This is the logical interpretation of the sample data, not a STEP technical validation mechanism or an action that updates the database.

### 13.1. Distinguish discrepancy reporting from data synchronization

A `SELECT` query only **reads and highlights changes**. It does not `INSERT` `ADDED` codes, `DELETE` `REMOVED` codes, or `UPDATE` `CHANGED` rows. **Synchronizing** two live tables requires additional decisions:

- Which snapshot is the **source of truth**?
- Does `REMOVED` mean **hard delete**, **soft delete**, or merely a transient gap in an upstream load?
- Which columns should `CHANGED` update? Must history or audit logs be preserved?
- Are there foreign keys, triggers, constraints, or concurrent transactions on the target table that must be protected?

Because these actions affect live data, this lesson focuses on **detection and classification**, rather than providing batch delete/update statements to run unchecked. Finding a `REMOVED` row is **not automatically a reason to delete it**.

### 13.2. Point-in-time consistency

If the before and after tables are **actively receiving writes**, reading them at inconsistent timestamps can produce phantom diffs. In PostgreSQL, MVCC and isolation levels such as `REPEATABLE READ` help a single transaction read multiple queries against one consistent snapshot, depending on data-collection design.

Reconciling across **two separate databases or systems** also requires coordinating export timestamps and batch watermarks per source; a transaction in one database does not synchronize two independent systems.

## 14. Performance when comparing two large sets

Reconciling a handful of rows runs instantaneously. With millions of records, `EXCEPT`, `INTERSECT`, `JOIN`, and sorts can consume heavy memory, CPU, and temp space.

Choices to consider:

1. **Limit columns strictly to what must be compared.** Comparing wide rows with unnecessary long text columns inflates intermediate data.
2. **Use reliable reconciliation keys.** Primary keys or unique indexes enable clean key joins and prevent duplicate-key fanout.
3. **Leverage natural data partitions.** On huge systems, reconcile per tenant, time partition, or bounded range while ensuring no rows fall through the cracks.
4. **Inspect query plans.** PostgreSQL may pick hash join, merge join, or hash/sort set operations depending on statistics and table sizes.
5. **Never draw speed conclusions from tiny test tables.** A few-row lesson dataset only verifies semantic correctness.
6. **Never use hash functions as an absolute substitute for value comparison.** If using hashes to filter candidate differences, account for hash collisions, type/NULL normalization, and clear business rules.

Example inspecting a key-reconciliation plan:

~~~sql
EXPLAIN
SELECT a.sku
FROM lab_set210_after AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_set210_before AS b
    WHERE b.sku = a.sku
);
~~~

PostgreSQL's `EXPLAIN` prints the estimated plan without modifying data. Both sample tables have primary key indexes on `sku`, yet the optimizer may still pick sequential scans on tiny tables. Never create redundant indexes duplicating a primary key just for these examples.

## 15. Differences across SQL DBMSs

The concepts of row-set **difference – intersection – union** and **key-based joining** are universal, yet **operator names** and **`JOIN` support** vary across engines:

| DBMS | Set difference | Set intersection | Two-sided join for classification |
| --- | --- | --- | --- |
| **PostgreSQL** | `EXCEPT`, `EXCEPT ALL` | `INTERSECT`, `INTERSECT ALL` | `FULL OUTER JOIN`, `IS DISTINCT FROM` |
| **SQL Server** | `EXCEPT` | `INTERSECT` | `FULL OUTER JOIN`; `NULL`-safe syntax depends on version, with `IS DISTINCT FROM` in supporting recent versions |
| **SQLite** | `EXCEPT` | `INTERSECT` | No `FULL OUTER JOIN` in older versions; newer versions support it (check version); `IS DISTINCT FROM` provides appropriate `NULL`-safe comparison |
| **MySQL** | `EXCEPT` in supporting versions | `INTERSECT` in supporting versions | Typically no direct `FULL OUTER JOIN`; can combine `LEFT JOIN` branches with `UNION ALL`; `NULL`-safe equality operator `<=>` |
| **Oracle Database** | `MINUS` in traditional syntax; modern versions may also support equivalent names | `INTERSECT` | `FULL OUTER JOIN` and `NULL` comparison approaches depend on version/features |

Do not take a PostgreSQL query using `EXCEPT ALL`, `FULL OUTER JOIN`, and `IS DISTINCT FROM` expecting it to run unchanged on every DBMS. Always consult documentation for your **specific SQL dialect and version** to confirm syntax.

### 15.1. If the DBMS lacks FULL OUTER JOIN

You can classify using **three branches**: `ADDED` (after keys absent in before), `REMOVED` (before keys absent in after), and `CHANGED` (`INNER JOIN` by key comparing attributes). Then **`UNION ALL`** the branches as in Section 10.

This avoids relying on a single `FULL OUTER JOIN`, though you still need **`NULL`-aware comparisons** in that DBMS's syntax. For instance, MySQL has the `<=>` null-safe equality operator: for nullable columns, inequality can be written as `NOT (b.stock_count <=> a.stock_count)`.

### 15.2. If you prefer not to write EXCEPT

`NOT EXISTS` as in Section 9 expresses **key difference**:

~~~sql
SELECT a.sku
FROM lab_set210_after AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_set210_before AS b
    WHERE b.sku = a.sku
);
~~~

This is especially convenient when finding rows **lacking a matching key** and joining on composite keys. However, key-based `NOT EXISTS` **does not detect attribute changes** on existing keys; you still need a separate `CHANGED` check.

## 16. Common mistakes when reconciling two datasets

| Practice or assumption | Problem | Better approach |
| --- | --- | --- |
| Calling every row of `after EXCEPT before` a “new record” | Rows with the same key whose price, status, or stock changed also appear | Reconcile **keys** first, then compare attributes on shared keys |
| Using `before INTERSECT after` on keys alone to conclude “unchanged” | Keys still match even when attributes changed | Compare all tracked attributes |
| Reversing `EXCEPT` direction | “Only in before” differs from “only in after” | Name before/after clearly and verify direction |
| Using `SELECT *` on two tables with different column orders | Set operations compare columns positionally | List columns explicitly, matching order and types |
| Using `<>` to compare nullable columns | `NULL ↔ value` transitions are missed | Use `IS DISTINCT FROM` or equivalent `NULL`-safe comparison |
| Using `COALESCE(stock, 0)` to compare `NULL` with `0` | Conflates “unknown stock” with “zero stock”, hiding real changes | Preserve the distinction using `NULL`-safe comparison |
| Using `EXCEPT` when needing excess/missing duplicate counts | `EXCEPT` deduplicates | Use `EXCEPT ALL` if supported, or aggregate occurrence counts |
| Same code appearing multiple times in one snapshot | `FULL JOIN` multiplies pairs and distorts conclusions | Ensure unique keys, check duplicates, and define matching rules |
| Joining solely by `sku` in multi-tenant systems | Cross-matches products sharing a code across tenants | Join on the full composite key `(tenant_id, sku)` |
| Using `DISTINCT` to “fix” multiplied `JOIN` rows | Masks key/relationship or duplicate-data bugs | Fix grain, keys, and multiplicity first |
| Reconciling two snapshots with differing filter scopes | Generates phantom `ADDED`/`REMOVED` rows | Align identical filters and time cutoffs |
| Labeling a SKU rename as `CHANGED` without an immutable ID | Old key disappears and new key appears with no proof of identity | Use an immutable ID or verified mapping table |
| Automatically running `DELETE` on `REMOVED` rows | “Absent from after” is not always a valid deletion | Validate sync rules and downstream impact before writing |
| Assuming `EXCEPT` output is pre-sorted | Set operations make no ordering guarantee | Place `ORDER BY` on the final query |

## 17. Practice exercises with answers

These exercises use `lab_set210_before` and `lab_set210_after` created in Section 2. They use only read-only `SELECT` statements or CTEs. Try classifying manually first, then run the queries to verify.

### Exercise 1 — Finding newly added products with EXCEPT

**Requirement:** retrieve codes appearing only in the after snapshot.

**Answer:**

~~~sql
SELECT sku FROM lab_set210_after
EXCEPT
SELECT sku FROM lab_set210_before
ORDER BY sku;
~~~

Result: **P07, P08**. This runs `after EXCEPT before` on the **key column**, not on full rows.

### Exercise 2 — Finding products missing in the after snapshot

**Requirement:** retrieve product codes present in before that are absent in after.

**Answer:**

~~~sql
SELECT sku FROM lab_set210_before
EXCEPT
SELECT sku FROM lab_set210_after
ORDER BY sku;
~~~

Result: **P05**. Swapping the two queries asks the opposite question.

### Exercise 3 — Finding shared keys

**Requirement:** use intersection to retrieve codes existing in both before and after.

**Answer:**

~~~sql
SELECT sku FROM lab_set210_before
INTERSECT
SELECT sku FROM lab_set210_after
ORDER BY sku;
~~~

Result: **P01, P02, P03, P04, P06**. Note that `P02` and `P03` **still had attribute changes**, so not all five codes can be called `UNCHANGED`.

### Exercise 4 — Finding completely unchanged rows

**Requirement:** find rows where **all five columns** have identical values across both snapshots.

**Answer:**

~~~sql
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_before
INTERSECT
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_after
ORDER BY sku;
~~~

Result: **P01, P04, P06**. `P04` has `stock_count = NULL` in both tables and still belongs to the row intersection.

### Exercise 5 — Why does full-row EXCEPT also return price-changed records?

Run:

~~~sql
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_after
EXCEPT
SELECT sku, product_name, unit_price, stock_count, product_status
FROM lab_set210_before
ORDER BY sku;
~~~

**Question:** why does the result contain **P02** and **P03**, even though both codes existed before?

**Answer:** `EXCEPT` compares the **entire row**, including price, stock, and status. `P02` has a different price, and `P03` has different stock/status, so their after-row versions do not match their before-row versions. To get only `ADDED` codes, apply `EXCEPT` on **`sku`**.

### Exercise 6 — Finding CHANGED using NULL-safe comparison

**Requirement:** return only products present in both snapshots where at least one of the four attributes changed.

**Answer:**

~~~sql
SELECT b.sku
FROM lab_set210_before AS b
JOIN lab_set210_after AS a
    ON a.sku = b.sku
WHERE b.product_name IS DISTINCT FROM a.product_name
   OR b.unit_price IS DISTINCT FROM a.unit_price
   OR b.stock_count IS DISTINCT FROM a.stock_count
   OR b.product_status IS DISTINCT FROM a.product_status
ORDER BY b.sku;
~~~

Result: **P02, P03**.

### Exercise 7 — Distinguishing NULL and 0 in reconciliation

Suppose in another new snapshot, product `P04` has `stock_count = 0` instead of `NULL` as in the before table. Then:

~~~sql
SELECT
    NULL::integer <> 0 AS ordinary_compare,
    NULL::integer IS DISTINCT FROM 0 AS safe_compare,
    NULL::integer IS DISTINCT FROM NULL::integer AS both_missing;
~~~

**Answer:** `ordinary_compare = NULL` (`UNKNOWN`), `safe_compare = TRUE`, and `both_missing = FALSE`. A missing value and a zero value must remain distinct unless the business explicitly equates them.

### Exercise 8 — Classifying in one FULL OUTER JOIN query

**Requirement:** display one row per `sku` labeled `ADDED`, `REMOVED`, `CHANGED`, or `UNCHANGED`.

**Answer:**

~~~sql
SELECT
    COALESCE(b.sku, a.sku) AS sku,
    CASE
        WHEN b.sku IS NULL THEN 'ADDED'
        WHEN a.sku IS NULL THEN 'REMOVED'
        WHEN ROW(
            b.product_name, b.unit_price, b.stock_count, b.product_status
        ) IS DISTINCT FROM ROW(
            a.product_name, a.unit_price, a.stock_count, a.product_status
        ) THEN 'CHANGED'
        ELSE 'UNCHANGED'
    END AS change_type
FROM lab_set210_before AS b
FULL OUTER JOIN lab_set210_after AS a
    ON a.sku = b.sku
ORDER BY sku;
~~~

Result in SKU order: **P01 UNCHANGED, P02 CHANGED, P03 CHANGED, P04 UNCHANGED, P05 REMOVED, P06 UNCHANGED, P07 ADDED, P08 ADDED**.

### Exercise 9 — Counting each state

**Requirement:** from Exercise 8's query, produce a summary count by `change_type`.

**Answer:**

~~~sql
WITH changes AS (
    SELECT
        CASE
            WHEN b.sku IS NULL THEN 'ADDED'
            WHEN a.sku IS NULL THEN 'REMOVED'
            WHEN ROW(
                b.product_name, b.unit_price, b.stock_count, b.product_status
            ) IS DISTINCT FROM ROW(
                a.product_name, a.unit_price, a.stock_count, a.product_status
            ) THEN 'CHANGED'
            ELSE 'UNCHANGED'
        END AS change_type
    FROM lab_set210_before AS b
    FULL OUTER JOIN lab_set210_after AS a
        ON a.sku = b.sku
)
SELECT change_type, COUNT(*) AS item_count
FROM changes
GROUP BY change_type
ORDER BY change_type;
~~~

Result: **ADDED 2, CHANGED 2, REMOVED 1, UNCHANGED 3**.

### Exercise 10 — Difference between EXCEPT and EXCEPT ALL

Two sets with occurrence counts:

~~~text
Before: A, A, B, C
After:  A, B, C
~~~

**Question:** what does `before EXCEPT after` return? What does `before EXCEPT ALL after` return?

**Answer:** ordinary `EXCEPT` returns **zero rows** because both sets contain the same distinct values A, B, C. `EXCEPT ALL` returns **one A**, because before had two `A`s while after has only one.

### Exercise 11 — Detecting only price changes, ignoring stock and status

**Requirement:** retrieve codes present in both snapshots whose `unit_price` changed. Other attributes must not affect the result.

**Answer:**

~~~sql
SELECT
    b.sku,
    b.unit_price AS old_price,
    a.unit_price AS new_price
FROM lab_set210_before AS b
JOIN lab_set210_after AS a
    ON a.sku = b.sku
WHERE b.unit_price IS DISTINCT FROM a.unit_price
ORDER BY b.sku;
~~~

Result contains only **P02**, price **10.00 → 12.00**. `P03` does not appear because its price stayed `350.00`, even though other columns changed. This demonstrates that the compared column list defines the **business meaning of CHANGED**.

### Exercise 12 — Explaining key renames

Suppose product `P05` was not discontinued, but merely **renamed from `P05` to `P09`** in the after snapshot. When reconciling by `sku`, how will it be classified?

**Answer:** `P05` is classified as **REMOVED** and `P09` is classified as **ADDED**. Two tables keyed solely by `sku` **lack sufficient information** to tell that both codes refer to the same renamed entity. You need an immutable ID, a mapping table, or a verified rule to detect key renames.

## 18. Key takeaways

| What you want to know | Typical approach | Key point to remember |
| --- | --- | --- |
| Codes present only in after | `SELECT key FROM after EXCEPT SELECT key FROM before` | Direction `after - before` |
| Codes present only in before | `SELECT key FROM before EXCEPT SELECT key FROM after` | Direction `before - after` |
| Codes present on both sides | `INTERSECT` on key | Does not tell whether attributes match |
| Completely identical rows | `INTERSECT` on **the same column list** | Matches by values and selected columns |
| Same key, changed attributes | `INNER JOIN` on key + `IS DISTINCT FROM` | Compares values safely with `NULL` |
| Full `ADDED`/`REMOVED`/`CHANGED`/`UNCHANGED` | `FULL OUTER JOIN` + `CASE` | Indicator key for missing rows must be reliable |
| No `FULL OUTER JOIN` available | Three branches `ADDED`/`REMOVED`/`CHANGED` + `UNION ALL` | Keep key and comparison logic consistent |
| Occurrence-count changes for duplicate rows | `EXCEPT ALL` if supported | Plain `EXCEPT` deduplicates |
| Rows lacking a matching key | `NOT EXISTS` | Usually clearer than `NOT IN` when `NULL`s exist |

When reconciling two datasets, always separate two questions: **“Which keys are present or absent on each side?”** and **“For shared keys, which values changed?”**. `EXCEPT` and `INTERSECT` solve **set difference and intersection across rows**; key-based `JOIN` with `NULL`-safe comparison identifies **changes to the same entity**. Choosing the right scope, key, and comparison direction lets you detect changes reliably without mistaking a price-updated item for a brand-new product.
