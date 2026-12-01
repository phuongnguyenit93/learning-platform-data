# EXCEPT and the MINUS Variant Across SQL Dialects

> **Module:** Database SQL  
> **Chapter:** Set Operations  
> **Lesson:** EXCEPT and the MINUS Variant Across Dialects

In SQL, many questions ask not only for rows that **exist** in a result set, but for rows that **appear in set A yet do not appear in set B**. For example: “Which customers are in the registration list but have never placed an order?”, “Which product codes exist in the legacy system but not in the new system?”, “Which permissions have been granted that are not in the allowed permissions list?”.

The set operator **EXCEPT** (and the name **MINUS** in some dialects, especially traditional Oracle Database) directly expresses the **difference of two result sets**. However, to use it correctly, learners must understand deduplication rules, how rows containing `NULL` are compared, column ordering, data type compatibility, and syntax support across different DBMSs.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain the **set difference A − B** and correctly read **SELECT ... EXCEPT SELECT ...** expressions.
- Distinguish **default EXCEPT** from **EXCEPT ALL**, and predict results when inputs contain duplicate rows.
- Understand that SQL set difference evaluates **the entire tuple of values in the SELECTed row**, rather than relying on table names, primary keys, or columns omitted from the `SELECT` list.
- Grasp how **NULL** is handled in set operations, as opposed to the standard **=** operator in `WHERE` and `JOIN`.
- Know the requirement that **both sides must have the same number of columns** and corresponding columns must have compatible data types.
- Use **MINUS** in traditional Oracle and appropriately convert between `EXCEPT` and `MINUS` across DBMSs.
- Understand the differences among **EXCEPT**, **NOT EXISTS**, **NOT IN**, **LEFT JOIN ... IS NULL**, and **EXCEPT ALL**.
- Combine `EXCEPT` with **UNION**, **INTERSECT**, **WHERE**, **CTEs**, and **ORDER BY** without misinterpreting operator precedence.
- Choose suitable query patterns for auditing, synchronization, detecting missing data, and comparing data across versions.
- Write test cases covering duplicates, `NULL`s, mismatched values, multiple columns, and special data types.

## 2. Mathematical idea: A minus B

Suppose:

~~~text
Set A = {1, 2, 3, 4}
Set B = {2, 4, 5}

A - B = {1, 3}
B - A = {5}
~~~

**A − B** consists of elements in A that are **not in B**.

Key points:

- Set difference is **directional**: A − B usually differs from B − A.
- It does **not** return elements that exist only in B.
- Elements appearing in both sets are removed from A − B.
- The result of a standard set difference contains no duplicate copies of the same element.

In SQL, set difference can be expressed as:

~~~sql
SELECT ma_san_pham
FROM san_pham_he_thong_cu

EXCEPT

SELECT ma_san_pham
FROM san_pham_he_thong_moi;
~~~

Meaning: product codes (`ma_san_pham`) appearing in the legacy system table (`san_pham_he_thong_cu`) that do not appear in the new system table (`san_pham_he_thong_moi`).

Some dialects use a different keyword:

~~~sql
SELECT ma_san_pham
FROM san_pham_he_thong_cu

MINUS

SELECT ma_san_pham
FROM san_pham_he_thong_moi;
~~~

**EXCEPT** and **MINUS**, in their default deduplicating form, share the same concept of **set difference**. However, they are **not freely interchangeable keywords on every DBMS**, and `ALL` variants also have differing levels of support.

## 3. Illustrative dataset

To cover all tricky cases, suppose we have two sources recording product codes:

**nguon_a** — list from system A

| stt | ma_san_pham |
|---:|---|
| 1 | P01 |
| 2 | P01 |
| 3 | P02 |
| 4 | P03 |
| 5 | NULL |
| 6 | NULL |
| 7 | P04 |

**nguon_b** — list from system B

| stt | ma_san_pham |
|---:|---|
| 101 | P01 |
| 102 | P03 |
| 103 | P03 |
| 104 | NULL |
| 105 | P05 |

The data is intentionally designed:

- **P01** appears twice in A but once in B.
- **P02** and **P04** appear only in A.
- **P03** appears once in A but twice in B.
- Both sources contain **NULL**; A has two `NULL`s, B has one `NULL`.
- **P05** appears only in B.

The **stt** column is solely to identify each source record. When taking the difference on **ma_san_pham**, we will **not** include `stt` in the `SELECT` list. If we selected `stt` too, the difference would compare **(stt, ma_san_pham)** pairs and produce a different result.

### 3.1. Sample table structure

~~~sql
CREATE TABLE nguon_a (
    stt INTEGER PRIMARY KEY,
    ma_san_pham VARCHAR(20)
);

CREATE TABLE nguon_b (
    stt INTEGER PRIMARY KEY,
    ma_san_pham VARCHAR(20)
);
~~~

To load data on DBMSs supporting multi-row `VALUES` in `INSERT` (such as PostgreSQL, modern MySQL, SQL Server, and SQLite), you can use:

~~~sql
INSERT INTO nguon_a (stt, ma_san_pham) VALUES
    (1, 'P01'),
    (2, 'P01'),
    (3, 'P02'),
    (4, 'P03'),
    (5, NULL),
    (6, NULL),
    (7, 'P04');

INSERT INTO nguon_b (stt, ma_san_pham) VALUES
    (101, 'P01'),
    (102, 'P03'),
    (103, 'P03'),
    (104, NULL),
    (105, 'P05');
~~~

**Oracle Database 19c** uses different multi-row loading syntax, such as `INSERT ALL` or individual `INSERT` statements; the script above is provided as a logical dataset rather than a guarantee to run verbatim on every Oracle version.

The following queries illustrate general SQL semantics. Specific syntax and support levels are compared in the dialect section.

## 4. Default EXCEPT: returning values in A that are not in B

~~~sql
SELECT ma_san_pham
FROM nguon_a

EXCEPT

SELECT ma_san_pham
FROM nguon_b;
~~~

We have the distinct values:

~~~text
A: {P01, P02, P03, P04, NULL}
B: {P01, P03, P05, NULL}

A EXCEPT B: {P02, P04}
~~~

Result:

| ma_san_pham |
|---|
| P02 |
| P04 |

**P01** and **P03** are eliminated because they appear on both sides. **NULL** also disappears from the result because both sources contain `NULL`, under set-operation row comparison rules. `P05` does not appear because it only exists on the **right side**.

The default `EXCEPT` result contains **each distinct row at most once**, so two `P01` records in A do not keep `P01` in the result.

### 4.1. EXCEPT is directional

Swap the two `SELECT`s:

~~~sql
SELECT ma_san_pham
FROM nguon_b

EXCEPT

SELECT ma_san_pham
FROM nguon_a;
~~~

Result:

| ma_san_pham |
|---|
| P05 |

This is the set **present in B but missing from A**.

These two differences generally return different results:

~~~text
A EXCEPT B != B EXCEPT A
~~~

If the requirement is **“all differences between the two sources”**, one direction of `EXCEPT` is not enough. You need both directions, or a reconciliation pattern with source labels.

### 4.2. What does EXCEPT DISTINCT mean?

In many systems, `EXCEPT` defaults to **DISTINCT** semantics. On DBMSs supporting the explicit syntax, you may see:

~~~sql
SELECT ma_san_pham FROM nguon_a
EXCEPT DISTINCT
SELECT ma_san_pham FROM nguon_b;
~~~

In set-theoretic meaning, the result is identical to `EXCEPT` without `ALL`. However, **not every DBMS allows writing `DISTINCT` immediately after `EXCEPT`**, even though they still deduplicate by default.

To write portable SQL, use **EXCEPT** or **MINUS** according to the target product's syntax without forcing `DISTINCT` unnecessarily.

## 5. EXCEPT is not row-by-row WHERE filtering

Consider:

~~~sql
SELECT ma_san_pham
FROM nguon_a
WHERE ma_san_pham <> 'P01';
~~~

This `WHERE` only removes **P01**. It still returns **P03**, drops **NULL** due to `UNKNOWN`, and keeps **P02** and **P04**.

Meanwhile:

~~~sql
SELECT ma_san_pham FROM nguon_a
EXCEPT
SELECT ma_san_pham FROM nguon_b;
~~~

removes **every value present in B**, including `P01`, `P03`, and `NULL` under set semantics.

**WHERE** applies a predicate row-by-row to a single source. **EXCEPT** takes the difference between **two `SELECT` results**. They can solve related problems, but are not automatically equivalent.

### 5.1. Two different physical tables are not required

`EXCEPT` can be used between:

- Two base tables.
- Two subqueries over the same table with different filters.
- Two CTEs.
- Two aggregated results.
- Two data snapshots.
- Two sets of values constructed within the same query.

Example: “Customers who placed orders before March but had no orders in March”:

~~~sql
SELECT ma_khach_hang
FROM don_hang
WHERE ngay_dat < DATE '2026-03-01'
  AND ma_khach_hang IS NOT NULL

EXCEPT

SELECT ma_khach_hang
FROM don_hang
WHERE ngay_dat >= DATE '2026-03-01'
  AND ngay_dat < DATE '2026-04-01'
  AND ma_khach_hang IS NOT NULL;
~~~

The query above is illustrative for DBMSs accepting **`DATE 'YYYY-MM-DD'`** syntax. SQL Server typically requires binding a date parameter or using a corresponding expression/cast.

Notice an important detail: the right-hand `SELECT` only excludes customers **with orders in March**; a customer who ordered in April but not in March can still appear in the result. Filters must match the exact business requirement.

## 6. EXCEPT ALL: set difference by occurrence count

SQL normally processes query results under **multiset** (*bag/multiset*) semantics. A value can appear multiple times. The **EXCEPT ALL** form (when supported by the DBMS) does not automatically strip all remaining copies of an element the way default `EXCEPT` does.

For each value $v$:

\[
\operatorname{count}_{A\ \mathrm{EXCEPT\ ALL}\ B}(v)
=
\max(\operatorname{count}_{A}(v)-\operatorname{count}_{B}(v),\,0)
\]

Meaning:

1. Count how many times value $v$ appears on the left.
2. Count how many times value $v$ appears on the right.
3. Subtract the right count from the left count.
4. If the result is negative, use 0; if positive, keep that exact difference in copies.

With the dataset from Section 3:

| Value | Count in A | Count in B | Default EXCEPT | EXCEPT ALL |
|---|---:|---:|---:|---:|
| P01 | 2 | 1 | 0 | 1 |
| P02 | 1 | 0 | 1 | 1 |
| P03 | 1 | 2 | 0 | 0 |
| P04 | 1 | 0 | 1 | 1 |
| P05 | 0 | 1 | 0 | 0 |
| NULL | 2 | 1 | 0 | 1 |

Query:

~~~sql
SELECT ma_san_pham
FROM nguon_a

EXCEPT ALL

SELECT ma_san_pham
FROM nguon_b;
~~~

The result has **four rows**, treated as a multiset:

| ma_san_pham |
|---|
| P01 |
| P02 |
| P04 |
| NULL |

No result ordering is guaranteed without `ORDER BY`.

### 6.1. Why do P01 and NULL appear in EXCEPT ALL?

- A has **two P01s**, B has **one P01**, leaving **one P01**.
- A has **two NULLs**, B has **one NULL**, leaving **one NULL**.
- A has one P03, B has two P03s, leaving **0 P03s**.

This is the major difference between **“does it exist in B?”** and **“does B have enough copies to cancel out A?”**.

### 6.2. Reversing EXCEPT ALL

~~~sql
SELECT ma_san_pham FROM nguon_b
EXCEPT ALL
SELECT ma_san_pham FROM nguon_a;
~~~

On the sample data, the multiset result is:

| ma_san_pham |
|---|
| P03 |
| P05 |

B has two `P03`s and A has one `P03`, so one remains on B's side; `P05` is only in B.

### 6.3. EXCEPT ALL is not supported in every DBMS

- PostgreSQL supports `EXCEPT ALL`.
- MySQL starting from 8.0.31 supports `EXCEPT` and the `ALL` syntax in set operations.
- Oracle Database in newer generations such as 23ai adds `ALL` variants for set operators, including `EXCEPT`/`MINUS` per release documentation.
- SQL Server and SQLite in standard editions/versions provide `EXCEPT` with deduplication semantics, **without direct `EXCEPT ALL` support**.

**Do not write `EXCEPT ALL` in cross-DBMS SQL assuming every server accepts it.** If your problem requires preserving copy counts and the target product lacks `ALL`, you must write an emulation query or handle it in the application layer.

## 7. Why doesn't EXCEPT depend on primary keys?

`EXCEPT` compares **only the columns actually returned by `SELECT`**; it does not inspect or automatically use the source table's primary key for comparison.

Example:

~~~sql
SELECT stt, ma_san_pham
FROM nguon_a

EXCEPT

SELECT stt, ma_san_pham
FROM nguon_b;
~~~

In our sample dataset, **stt in A** is `1–7`, while **stt in B** is `101–105`. No `(stt, ma_san_pham)` pair matches across the two sides. Therefore, the result above contains **all 7 rows from A** (not just `P02`/`P04`).

### 7.1. Choosing the right comparison key

When you want **product codes present only in A**, `SELECT` **`ma_san_pham`**, not the source record ID.

When you want **records with the same code but differing content**, `EXCEPT` on a single code column is **not enough**. You must include relevant attributes or `JOIN` by code to identify changes.

For example, if two sources contain:

~~~text
A: (ma = P01, gia = 100000)
B: (ma = P01, gia = 120000)
~~~

Then:

~~~sql
SELECT ma FROM a
EXCEPT
SELECT ma FROM b;
~~~

does not return `P01` because the code exists in both.

However:

~~~sql
SELECT ma, gia FROM a
EXCEPT
SELECT ma, gia FROM b;
~~~

returns **(P01, 100000)** because the `(ma, gia)` pair in A does not exist in B.

**Choosing columns defines what “two identical rows” means in the problem you are solving.**

## 8. Both sides must have the same number of columns

Set operations cannot combine two `SELECT` lists with different column counts.

Invalid example:

~~~sql
-- Left has 2 columns, right has 1 column.
SELECT ma_san_pham, ten_san_pham
FROM san_pham_a

EXCEPT

SELECT ma_san_pham
FROM san_pham_b;
~~~

To fix it, both sides must return the same number of columns, in the same semantic order:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham_a

EXCEPT

SELECT ma_san_pham, ten_san_pham
FROM san_pham_b;
~~~

Having matching column **names** is not what matters; SQL compares columns **by position**.

### 8.1. Column order determines comparison semantics

Suppose both tables have `ma_san_pham` and `ten_san_pham` as string columns. The following query may execute while failing its intended purpose:

~~~sql
SELECT ma_san_pham, ten_san_pham
FROM san_pham_a

EXCEPT

SELECT ten_san_pham, ma_san_pham
FROM san_pham_b;
~~~

The first column on the left is compared against **name**, and the second column on the left against **code**. Because both are strings, the DBMS may raise no data type error.

When using set operations, always verify:

1. Both sides have equal column counts.
2. The *i*-th column on both sides carries the **same business meaning**.
3. Corresponding data types are compatible.
4. **`NULL` semantics**, collation, and normalization follow the same rules.
5. No accidental extra column alters the comparison definition.

### 8.2. Where do output column names come from?

In many DBMSs, the result column names of a set expression are taken from the **left-hand `SELECT`**.

~~~sql
SELECT ma_san_pham AS ma
FROM nguon_a

EXCEPT

SELECT ma_san_pham AS ma_khac
FROM nguon_b;
~~~

The result column name is typically **`ma`**, not `ma_khac`. However, how aliases behave in `ORDER BY` and name scoping can vary by dialect; when certainty is needed, wrap the entire difference in a CTE or derived table and assign explicit names.

## 9. Data types must be compatible

Corresponding columns must not only occupy the same position, they must also belong to data types the DBMS allows comparing in a set operation.

Sensible example:

~~~sql
SELECT ma_khach_hang FROM khach_hang_he_cu
EXCEPT
SELECT ma_khach_hang FROM khach_hang_he_moi;
~~~

If both columns share the same `INTEGER` type, semantics and comparison are unambiguous.

Risks arise when:

- One side is **INTEGER** and the other is **VARCHAR** storing numbers as text.
- One side is **DATE** and the other is **TIMESTAMP**.
- One side is **DECIMAL(12,2)** and the other is **FLOAT/DOUBLE**.
- Both sides use different collations for string codes.
- One side is a specialized text/binary type that does not support set comparison.
- Both sides differ in length/precision and the DBMS coerces types via its own rules.

SQL Server, PostgreSQL, MySQL, Oracle, and SQLite have distinct type systems and coercion rules. For instance, never expect every system to directly compare a `VARCHAR` column with an `INTEGER` column in the same way.

### 9.1. Normalize types explicitly before subtracting

If a code is numeric while another source stores it as text:

~~~sql
SELECT CAST(ma_khach_hang AS VARCHAR(30)) AS ma
FROM khach_hang_a

EXCEPT

SELECT ma_khach_hang_text AS ma
FROM khach_hang_b;
~~~

This illustrates only one casting direction; **casting to string can also be semantically wrong** if values have leading zeros like `00123`, whitespace, or locale formatting. Choosing the comparison domain must be based on code semantics rather than merely “making the SQL run”.

### 9.2. For temporal data

If you want to compare **calendar dates**, cast/convert both sources to the same `DATE` unit with proper DBMS and timezone handling. If you want to compare **exact points in time**, unify timezones and timestamp types before `EXCEPT`. Two values displaying the same date at different timestamps may not be equivalent.

### 9.3. For monetary data

If one source stores `100000.00` as `DECIMAL` and another stores a computed `FLOAT`, exact price comparisons can suffer floating-point precision errors. When reconciling money, specify **currency, precision, scale, and rounding** first rather than subtracting results of arbitrary numeric types.

## 10. NULL in EXCEPT is not like NULL in WHERE

This is one of the most important concepts.

In ordinary SQL comparisons:

~~~sql
NULL = NULL
~~~

evaluates to **UNKNOWN**, not `TRUE`.

However, in set operations **EXCEPT/INTERSECT** and **DISTINCT** processing, two rows with `NULL` at the same corresponding position can be treated as **not distinct** when determining whether a row appears in both sets.

Consider:

~~~text
A contains: NULL, NULL, P02
B contains: NULL
~~~

When computing **A EXCEPT B** with `DISTINCT` semantics:

~~~text
Result: P02
~~~

`NULL` is not retained because a matching `NULL` row exists on the right side.

When computing **A EXCEPT ALL B** on a supporting DBMS:

~~~text
Result: NULL, P02
~~~

A has two `NULL`s and B has one `NULL`, leaving one copy of `NULL`.

### 10.1. Do not extrapolate from NULL = NULL

A beginner might reason:

> “`NULL` does not equal `NULL`, so `NULL` in A must remain when subtracting B.”

That conclusion is **false** for `EXCEPT`. Set operations use **row matching and deduplication semantics**, distinct from three-valued comparison logic in `WHERE`.

Intuitive rule:

- Two rows have the same column count.
- At each position, values match under set-operation comparison rules, including when both positions are `NULL`.
- When all corresponding positions are indistinct, the two rows are considered duplicates for `EXCEPT DISTINCT`.

### 10.2. NULL in multiple columns

Suppose:

~~~text
A:
(P01, NULL)
(P02, NULL)
(P03, 10)

B:
(P01, NULL)
(P02, 10)
(P03, NULL)
~~~

**A EXCEPT B** returns:

~~~text
(P02, NULL)
(P03, 10)
~~~

Because:

- **(P01, NULL)** appears on both sides and is eliminated.
- **(P02, NULL)** differs from **(P02, 10)**, so it stays.
- **(P03, 10)** differs from **(P03, NULL)**, so it stays.

A row matches when **all SELECTed columns** match correspondingly, not merely because the code column matches.

### 10.3. Empty strings can alter results

Traditional Oracle Database treats empty strings **''** as `NULL` in many contexts, whereas many other DBMSs distinguish `NULL` from zero-length strings. When comparing text data between an Oracle source and another source, verify how empty values are represented before running `MINUS`/`EXCEPT`.

## 11. EXCEPT vs. NOT EXISTS

A common problem is:

> “Get product codes in A that are not yet in B.”

Using `EXCEPT`:

~~~sql
SELECT ma_san_pham FROM nguon_a
EXCEPT
SELECT ma_san_pham FROM nguon_b;
~~~

Using `NOT EXISTS`:

~~~sql
SELECT a.ma_san_pham
FROM nguon_a a
WHERE NOT EXISTS (
    SELECT 1
    FROM nguon_b b
    WHERE b.ma_san_pham = a.ma_san_pham
);
~~~

These two queries are **not equivalent in every situation**.

### 11.1. First difference: duplicate rows

`EXCEPT` removes duplicates by default. `NOT EXISTS` filters the **original rows of A**, so it preserves duplicates whenever none of them have a match.

Example:

~~~text
A: P02, P02, P03
B: P03
~~~

- **A EXCEPT B** → one row `P02`.
- **NOT EXISTS** with equality → two rows `P02`.

If you need a list of distinct codes from `NOT EXISTS`, you must write:

~~~sql
SELECT DISTINCT a.ma_san_pham
FROM nguon_a a
WHERE NOT EXISTS (
    SELECT 1
    FROM nguon_b b
    WHERE b.ma_san_pham = a.ma_san_pham
);
~~~

### 11.2. Second difference: NULL in the key

In our sample data, B has `NULL`, and A also has `NULL`. Default `EXCEPT` removes `NULL` from `A EXCEPT B`.

However:

~~~sql
WHERE NOT EXISTS (
    SELECT 1 FROM nguon_b b
    WHERE b.ma_san_pham = a.ma_san_pham
)
~~~

**does not match A's `NULL` against B's `NULL`**. Because **`NULL = NULL`** evaluates to `UNKNOWN`, the subquery yields no matching row for a `NULL` `a.ma_san_pham`. Consequently, `NULL` rows from A remain in the `NOT EXISTS` result.

On the sample data, `NOT EXISTS` returns (as a multiset) **P02, P04, NULL, NULL**; adding `DISTINCT` returns **P02, P04, NULL**. Meanwhile, `EXCEPT DISTINCT` returns **P02, P04**.

### 11.3. How to emulate EXCEPT DISTINCT using NOT EXISTS

When you need set-like `NULL` matching and your DBMS supports it, you can write:

~~~sql
SELECT DISTINCT a.ma_san_pham
FROM nguon_a a
WHERE NOT EXISTS (
    SELECT 1
    FROM nguon_b b
    WHERE b.ma_san_pham IS NOT DISTINCT FROM a.ma_san_pham
);
~~~

**IS NOT DISTINCT FROM** treats two `NULL`s as equivalent in the comparison.

If your DBMS does not support this syntax, for a single column you can write:

~~~sql
SELECT DISTINCT a.ma_san_pham
FROM nguon_a a
WHERE NOT EXISTS (
    SELECT 1
    FROM nguon_b b
    WHERE b.ma_san_pham = a.ma_san_pham
       OR (b.ma_san_pham IS NULL AND a.ma_san_pham IS NULL)
);
~~~

With multiple columns, every position must be compared using **corresponding null-safe semantics**, and `SELECT DISTINCT` must include the **entire tuple of columns being subtracted**. Moreover, collation and data type differences can alter results; do not treat this as a blind drop-in replacement for every `EXCEPT` involving special types.

### 11.4. When is NOT EXISTS more convenient?

- You need to return **many columns from A**, while testing existence by **one key** or relationship.
- You intentionally want to **keep duplicate rows** from A.
- You need correlation conditions between A and B beyond full-row equality.
- The DBMS lacks `EXCEPT`, or you need explicit business-driven `NULL` control.
- You want to clearly express **“no related record exists”**.

`EXCEPT` is more convenient when the requirement is literally the **difference of two row sets with identical structure**.

## 12. EXCEPT vs. NOT IN

Consider:

~~~sql
SELECT ma_san_pham
FROM nguon_a
WHERE ma_san_pham NOT IN (
    SELECT ma_san_pham
    FROM nguon_b
);
~~~

This query looks like set difference, yet **NOT IN** carries a huge `NULL` trap.

Because `nguon_b` contains `NULL`, for `P02` or `P04`:

~~~text
P02 <> P01  -> TRUE
P02 <> P03  -> TRUE
P02 <> P05  -> TRUE
P02 <> NULL -> UNKNOWN
~~~

Semantically, `NOT IN` requires inequality against every element. When even one comparison yields `UNKNOWN` and no element matches with certainty, the entire condition evaluates to `UNKNOWN`, and `WHERE` discards the row.

On the sample data, the **`NOT IN`** query above returns neither `P02` nor `P04`, whereas `EXCEPT` returns both.

### 12.1. Is filtering NULL in the subquery enough?

You could write:

~~~sql
SELECT DISTINCT a.ma_san_pham
FROM nguon_a a
WHERE a.ma_san_pham IS NOT NULL
  AND a.ma_san_pham NOT IN (
      SELECT b.ma_san_pham
      FROM nguon_b b
      WHERE b.ma_san_pham IS NOT NULL
  );
~~~

On the sample data, this returns `P02, P04`. Yet it actively **filters out `NULL` from A**; therefore, it only matches `EXCEPT` in the specific case where B also happens to contain `NULL` and business rules agree. If B contains no `NULL`, **A EXCEPT B can preserve a `NULL` row**, whereas the query above still discards `NULL`.

Hence, you cannot claim that simply adding **IS NOT NULL** emulates `EXCEPT` across all datasets.

### 12.2. Choosing when data may contain NULL

- If you want **exact set difference over the SELECTed columns**: use `EXCEPT`/`MINUS` where supported.
- If you want **no related record**: use `NOT EXISTS` with properly designed comparison predicates.
- If you still use `NOT IN`: prove the subquery values cannot be `NULL` and explicitly define the policy for outer `NULL` values.

## 13. EXCEPT vs. LEFT JOIN ... IS NULL

A common anti-join pattern:

~~~sql
SELECT a.ma_san_pham
FROM nguon_a a
LEFT JOIN nguon_b b
    ON b.ma_san_pham = a.ma_san_pham
WHERE b.ma_san_pham IS NULL;
~~~

This pattern finds values in A that do not match B via **=**, but has two differences from `EXCEPT`:

1. **Does not automatically deduplicate** rows from A.
2. `NULL` in A does not match `NULL` in B via `=`, so it stays.

On the sample data, the result may include **P02, P04, NULL, NULL**, similar to `NOT EXISTS` with `=`.

If you use a **null-safe** `JOIN` condition allowing `NULL` to match `NULL`:

~~~sql
SELECT DISTINCT a.ma_san_pham
FROM nguon_a a
LEFT JOIN nguon_b b
    ON b.ma_san_pham = a.ma_san_pham
    OR (b.ma_san_pham IS NULL AND a.ma_san_pham IS NULL)
WHERE b.stt IS NULL;
~~~

You must test **b.stt**, assuming it is table B's `NOT NULL` primary key, **not** **`b.ma_san_pham`**. With the null-safe join condition, a real B row with a `NULL` `ma_san_pham` can match, so checking `b.ma_san_pham IS NULL` would falsely treat it as unmatched.

This is a critical point when emulating `EXCEPT` with `LEFT JOIN`: **the unmatched check must inspect a column of B guaranteed to be non-NULL on every real row of B** or use an explicit anti-join construct.

### 13.1. Comparison of results across approaches

With A/B data from Section 3:

| Approach | Result by value (ignoring order) |
|---|---|
| `A EXCEPT B` | P02, P04 |
| `A EXCEPT ALL B` | P01, P02, P04, NULL |
| `NOT EXISTS` with `b.k = a.k` | P02, P04, NULL, NULL |
| `SELECT DISTINCT` + `NOT EXISTS` with `b.k = a.k` | P02, P04, NULL |
| `NOT IN` when B contains `NULL` | Typically zero rows |
| `SELECT DISTINCT` + `NOT EXISTS` with null-safe matching | P02, P04 |

The table above pinpoints the exact **set**, **bag**, and **NULL** differences. In production code, pick the approach matching the **intended semantics**, not just the easiest syntax to remember.

## 14. Emulating EXCEPT ALL when the DBMS lacks support

When you need to subtract copy counts, one way to emulate it on a DBMS supporting **`ROW_NUMBER()`** is to **number each occurrence within the same value group**, then exclude sequence numbers already present on B's side.

For a single `ma_san_pham` column:

~~~sql
WITH a AS (
    SELECT
        ma_san_pham,
        ROW_NUMBER() OVER (
            PARTITION BY ma_san_pham
            ORDER BY stt
        ) AS lan
    FROM nguon_a
),
b AS (
    SELECT
        ma_san_pham,
        ROW_NUMBER() OVER (
            PARTITION BY ma_san_pham
            ORDER BY stt
        ) AS lan
    FROM nguon_b
)
SELECT
    a.ma_san_pham
FROM a
LEFT JOIN b
    ON a.lan = b.lan
   AND (
       a.ma_san_pham = b.ma_san_pham
       OR (a.ma_san_pham IS NULL AND b.ma_san_pham IS NULL)
   )
WHERE b.lan IS NULL;
~~~

Explanation:

- For `P01`, A has **`lan = 1, 2`**, B has **`lan = 1`**. The `lan = 1` pair cancels out, leaving `lan = 2`.
- For `P03`, A has `lan = 1`, B has `lan = 1, 2`, leaving no `P03` from A.
- For `NULL`, A has `lan = 1, 2`, B has `lan = 1`, leaving one `NULL`.
- For `P02`/`P04`, B has no matching value, so each keeps one row.

The multiset result matches our **`EXCEPT ALL`** example: **P01, P02, P04, NULL**.

### 14.1. Conditions for this emulation to be accurate

- You must compare **all columns of the row** that `EXCEPT ALL` is subtracting. With two or three columns, `PARTITION BY` and the `ON` condition must cover all of them.
- You must handle **`NULL` in a null-safe manner** inside the join predicate.
- **`ROW_NUMBER`** must number every duplicate; `ORDER BY` should use a stable source key if available. When rows are identical across all subtracted columns, their relative ordering does not alter the **remaining multiset of values**, though it still cannot arbitrarily determine “which physical source record” should be deleted in business terms.
- The pattern above uses **`b.lan IS NULL`** as the unmatched indicator because `lan` is a non-`NULL` sequence number on every real row of B.
- For special data types/collations or large data volumes, thoroughly verify semantic equivalence and performance.

Do not copy this emulation blindly to a multi-table comparison without clearly defining the **unit of subtraction**.

## 15. EXCEPT and MINUS across SQL dialects

Actual capabilities depend on DBMS version. Here is the broad landscape across popular database engines.

| DBMS | Deduplicating difference | Multiplicity-preserving difference | Notes |
|---|---|---|---|
| **PostgreSQL** | **EXCEPT** | **EXCEPT ALL** | Does not use `MINUS` as a standard set operator keyword |
| **MySQL 8.0.31+** | **EXCEPT** | **EXCEPT ALL** | Older MySQL 8.0 releases lack `EXCEPT`; verify exact version |
| **SQL Server** | **EXCEPT** | No direct **EXCEPT ALL** in standard versions | Uses `EXCEPT` with `DISTINCT` semantics |
| **Oracle Database 19c** | **MINUS** | No `MINUS ALL`/`EXCEPT ALL` in the 19c generation | `EXCEPT` is not traditional 19c set-difference syntax |
| **Oracle Database 23ai / modern** | **MINUS** and **EXCEPT** (per release docs) | Adds corresponding `ALL` variants in newer generations | Verify exact release and syntax rules |
| **SQLite** | **EXCEPT** | No direct `EXCEPT ALL` | Does not use `MINUS` as a standard set operator |

This table is a syntax orientation guide. Product names, versions, and patch levels evolve over time. When porting SQL between systems, check the documentation for the **exact DBMS and version**, rather than searching for `EXCEPT` on a generic overview page.

### 15.1. PostgreSQL

PostgreSQL supports:

~~~sql
SELECT ma_san_pham FROM nguon_a
EXCEPT
SELECT ma_san_pham FROM nguon_b;
~~~

And:

~~~sql
SELECT ma_san_pham FROM nguon_a
EXCEPT ALL
SELECT ma_san_pham FROM nguon_b;
~~~

PostgreSQL provides `UNION`, `INTERSECT`, and `EXCEPT` per SQL set operations. In complex queries, use parentheses when combining multiple operators to avoid misreading precedence.

### 15.2. MySQL

In **MySQL 8.0.31 and later**, you can use `EXCEPT` and `EXCEPT ALL` per version syntax support.

~~~sql
SELECT ma_san_pham FROM nguon_a
EXCEPT
SELECT ma_san_pham FROM nguon_b;
~~~

On MySQL releases prior to `EXCEPT` support, rewrite using `NOT EXISTS`, `LEFT JOIN` anti-join, or other techniques. Do not confuse **MySQL** with **MariaDB**, as the two products have different histories of adding set-operation syntax despite sharing roots.

If a project claims “we run MySQL 8” without specifying **8.0.xx**, that is insufficient to conclude `EXCEPT` is accepted.

### 15.3. SQL Server (Transact-SQL)

SQL Server supports `EXCEPT`:

~~~sql
SELECT ma_san_pham FROM dbo.nguon_a
EXCEPT
SELECT ma_san_pham FROM dbo.nguon_b;
~~~

In standard SQL Server releases, `EXCEPT` deduplicates and has no direct `EXCEPT ALL` support. If copy counts are needed, consider queries using `ROW_NUMBER` or key-based counting.

Certain special SQL Server data types are disallowed directly in `EXCEPT`/`INTERSECT` comparisons; consult data-type documentation whenever columns are outside ordinary numeric/string/date types.

### 15.4. Oracle Database 19c and MINUS

In Oracle 19c and traditional generations, write:

~~~sql
SELECT ma_san_pham
FROM nguon_a

MINUS

SELECT ma_san_pham
FROM nguon_b;
~~~

`MINUS` returns the **deduplicated** difference by default.

When checking whether codes from system A exist in table B, remember Oracle traditionally treats empty character strings as `NULL`. This can affect set comparisons on text data, especially if one source was migrated from a system that distinguishes `NULL` from `''`.

Do not blindly replace `MINUS` with `EXCEPT` in applications targeting Oracle 19c without verifying syntax support.

### 15.5. Modern Oracle Database and EXCEPT

Newer generations of Oracle Database such as **23ai** expanded set operator capabilities; documentation for those releases describes **EXCEPT** as the corresponding set-difference keyword, along with `ALL` variants.

When upgrading from Oracle 19c to newer generations, verify:

- The actual running version/compatibility setting.
- Whether `MINUS`, `EXCEPT`, and `ALL` variants are supported.
- Data type, `NULL` grouping, and collation rules.
- Whether difference is combined with `UNION`/`INTERSECT`.
- Any nuances with `ORDER BY`, aliases, and parentheses in statements.

Never claim that all Oracle versions support `EXCEPT ALL` or `MINUS ALL`.

### 15.6. SQLite

SQLite supports `EXCEPT` with deduplication semantics:

~~~sql
SELECT ma_san_pham FROM nguon_a
EXCEPT
SELECT ma_san_pham FROM nguon_b;
~~~

Standard SQLite does not support `EXCEPT ALL` or `MINUS`. Data type comparison in SQLite relies on dynamic typing/type affinity and collation; results across two columns storing values with different storage classes may require dedicated analysis rather than assuming numeric strings automatically equal integers.

### 15.7. FAQ: can MINUS be used in PostgreSQL/MySQL/SQL Server?

Do not assume so. In those DBMSs, the standard keyword on supported versions is **EXCEPT**. `MINUS` is the traditional Oracle keyword, not a universal SQL keyword that can replace `EXCEPT` everywhere.

## 16. Combining UNION, INTERSECT, and EXCEPT

The three core set operators:

| Operator | Meaning |
|---|---|
| **UNION** | Rows appearing in **A or B** (deduplicated by default) |
| **INTERSECT** | Rows appearing in **both A and B** |
| **EXCEPT/MINUS** | Rows appearing in **A but not B** |

Examples with our A/B data:

~~~sql
-- All distinct codes across both sources:
SELECT ma_san_pham FROM nguon_a
UNION
SELECT ma_san_pham FROM nguon_b;
~~~

Set result includes **P01, P02, P03, P04, P05, NULL**.

~~~sql
-- Codes present in both sources:
SELECT ma_san_pham FROM nguon_a
INTERSECT
SELECT ma_san_pham FROM nguon_b;
~~~

Set result includes **P01, P03, NULL**.

~~~sql
-- Codes present only in A:
SELECT ma_san_pham FROM nguon_a
EXCEPT
SELECT ma_san_pham FROM nguon_b;
~~~

Result: **P02, P04**.

### 16.1. Non-commutativity of EXCEPT

`UNION` and `INTERSECT` are symmetric in set semantics, whereas `EXCEPT` is not:

~~~text
A UNION B = B UNION A
A INTERSECT B = B INTERSECT A
A EXCEPT B usually differs from B EXCEPT A
~~~

Therefore, when reading a long `EXCEPT` query, always clearly identify the **left side** and the **right side**.

## 17. Operator precedence when chaining multiple set operations

Consider:

~~~sql
SELECT ma FROM a
UNION
SELECT ma FROM b
EXCEPT
SELECT ma FROM c;
~~~

Readers might interpret this in two ways:

~~~text
(A UNION B) EXCEPT C
~~~

or:

~~~text
A UNION (B EXCEPT C)
~~~

The two interpretations can yield different results. DBMSs differ in precedence/associativity rules, especially when **INTERSECT** and extended syntax are involved.

In PostgreSQL and SQL Server, **INTERSECT** typically has higher precedence than **UNION/EXCEPT**, while the remaining operators associate according to grammar rules. Traditional Oracle had its own historical set-operator precedence and documented notices about changing `INTERSECT` precedence in future versions. MySQL also defines precedence rules in releases supporting set operations.

**Least error-prone practice:** whenever a query has two or more set operations whose meaning depends on order, **group explicitly using CTEs or subqueries**. Direct parenthesis syntax around branches can vary across DBMSs, making CTEs easier to read.

### 17.1. Example using CTEs for clarity

~~~sql
WITH hop_a_b AS (
    SELECT ma_san_pham FROM nguon_a
    UNION
    SELECT ma_san_pham FROM nguon_b
),
nguon_cam AS (
    SELECT ma_san_pham FROM danh_sach_cam
)
SELECT ma_san_pham FROM hop_a_b
EXCEPT
SELECT ma_san_pham FROM nguon_cam;
~~~

Clear intent: **take the union A∪B, then subtract the blocklist (`danh_sach_cam`)**.

If you want **A ∪ (B−C)**, write a different query:

~~~sql
WITH b_tru_c AS (
    SELECT ma_san_pham FROM nguon_b
    EXCEPT
    SELECT ma_san_pham FROM danh_sach_cam
)
SELECT ma_san_pham FROM nguon_a
UNION
SELECT ma_san_pham FROM b_tru_c;
~~~

These are two different problems; clear CTE naming avoids relying on memory for operator precedence.

### 17.2. When duplicates must be preserved

**UNION ALL** and **EXCEPT ALL** operate as multisets; mixing `ALL` and `DISTINCT` can alter copy counts. Never automatically switch operators from default to `ALL` just for “performance”, as business results can change drastically.

## 18. ORDER BY applies to the entire difference result

An `EXCEPT` query **does not guarantee row order**. To display sorted ascending:

~~~sql
SELECT ma_san_pham
FROM nguon_a

EXCEPT

SELECT ma_san_pham
FROM nguon_b

ORDER BY ma_san_pham;
~~~

On DBMSs supporting this syntax, a trailing `ORDER BY` sorts the **entire result after `EXCEPT`**, not just the second branch.

A common mistake is expecting:

~~~sql
SELECT ma_san_pham FROM nguon_a
ORDER BY ma_san_pham
EXCEPT
SELECT ma_san_pham FROM nguon_b;
~~~

to run and preserve the first branch's order. Many DBMSs forbid `ORDER BY` directly in the first branch like that, or allow it only inside subqueries with specific limit clauses/features.

### 18.1. Wrapping externally with a CTE for clear sorting

~~~sql
WITH chi_co_o_a AS (
    SELECT ma_san_pham FROM nguon_a
    EXCEPT
    SELECT ma_san_pham FROM nguon_b
)
SELECT ma_san_pham
FROM chi_co_o_a
ORDER BY ma_san_pham;
~~~

This approach is especially useful when adding display conditions or handling `NULL`s:

~~~sql
WITH chi_co_o_a AS (
    SELECT ma_san_pham FROM nguon_a
    EXCEPT
    SELECT ma_san_pham FROM nguon_b
)
SELECT ma_san_pham
FROM chi_co_o_a
ORDER BY
    CASE WHEN ma_san_pham IS NULL THEN 1 ELSE 0 END,
    ma_san_pham;
~~~

Default `NULL` placement in `ORDER BY` varies across DBMSs; `CASE` explicitly pushes `NULL`s to the end instead of relying on defaults.

### 18.2. EXCEPT is not a way to select “the latest row”

`EXCEPT` returns a set difference; it does not define first/latest rows. If a requirement depends on timestamps or ordering, select the right row within each source using **ROW_NUMBER**, **MAX + JOIN**, or an appropriate mechanism before taking a difference if needed.

## 19. EXCEPT and full-row comparison

Suppose two systems both have a price table:

**bang_gia_a**

| ma_san_pham | gia |
|---|---:|
| P01 | 100000 |
| P02 | 200000 |
| P03 | 300000 |

**bang_gia_b**

| ma_san_pham | gia |
|---|---:|
| P01 | 100000 |
| P02 | 250000 |
| P04 | 400000 |

Query:

~~~sql
SELECT ma_san_pham, gia
FROM bang_gia_a

EXCEPT

SELECT ma_san_pham, gia
FROM bang_gia_b;
~~~

Result:

| ma_san_pham | gia |
|---|---:|
| P02 | 200000 |
| P03 | 300000 |

B has `P02` but with a **different price (`gia`)**, so the pair **(P02, 200000)** does not exist in B. `P01` matches on both code and price and is removed. `P03` is absent from B and remains.

Reverse direction:

~~~sql
SELECT ma_san_pham, gia FROM bang_gia_b
EXCEPT
SELECT ma_san_pham, gia FROM bang_gia_a;
~~~

Result:

| ma_san_pham | gia |
|---|---:|
| P02 | 250000 |
| P04 | 400000 |

### 19.1. Do not label every result row a “deleted product”

In `A − B`:

- `P03` is a code only in A, possibly a record missing from sync.
- `P02` also appears because of a **price change**, not because the code is missing in B.

If you want to classify **deleted codes**, **new codes**, and **existing codes with changed prices**, reconcile by product code key first and then compare attributes, rather than just subtracting entire column pairs.

### 19.2. Classifying via key-based JOIN

Example on a DBMS supporting `LEFT JOIN`:

~~~sql
SELECT
    a.ma_san_pham,
    a.gia AS gia_a,
    b.gia AS gia_b,
    CASE
        WHEN b.ma_san_pham IS NULL THEN 'CHI_CO_O_A'
        WHEN a.gia IS DISTINCT FROM b.gia THEN 'GIA_KHAC'
        ELSE 'GIA_GIONG'
    END AS tinh_trang
FROM bang_gia_a a
LEFT JOIN bang_gia_b b
    ON b.ma_san_pham = a.ma_san_pham
ORDER BY a.ma_san_pham;
~~~

**IS DISTINCT FROM** compares safely with `NULL`s, though it is not uniformly supported in every DBMS. When tables have a unique non-`NULL` code key, `JOIN` + `CASE` classifies business states more clearly than full-row `EXCEPT`.

## 20. Two-way reconciliation using EXCEPT

When you need to find all row-level differences between two sources, take both differences and combine them with source labels.

~~~sql
WITH chi_o_a AS (
    SELECT ma_san_pham FROM nguon_a
    EXCEPT
    SELECT ma_san_pham FROM nguon_b
),
chi_o_b AS (
    SELECT ma_san_pham FROM nguon_b
    EXCEPT
    SELECT ma_san_pham FROM nguon_a
)
SELECT 'CHI_O_A' AS nguon, ma_san_pham
FROM chi_o_a

UNION ALL

SELECT 'CHI_O_B' AS nguon, ma_san_pham
FROM chi_o_b

ORDER BY nguon, ma_san_pham;
~~~

Result on the sample data:

| nguon | ma_san_pham |
|---|---|
| CHI_O_A | P02 |
| CHI_O_A | P04 |
| CHI_O_B | P05 |

Here we use **UNION ALL** because the two sides already have distinct labels (`CHI_O_A`, `CHI_O_B`) and results from both directions must be preserved. Even without labels, `A − B` and `B − A` are disjoint by value; adding the source label tells readers what corrective action is needed.

### 20.1. Copy-count mismatches cannot be detected with EXCEPT DISTINCT alone

In our sample data, `P01` has **two copies in A** and **one in B**, yet two-way reconciliation with `EXCEPT DISTINCT` does not flag `P01` because both sources contain `P01`.

If synchronization requires **copy counts to match as well**, you need:

- Two-way `EXCEPT ALL` where supported by the DBMS, or
- Comparing **`COUNT(*)` `GROUP BY` across all row-defining columns**, with null-safe matching.

Example:

~~~sql
WITH dem_a AS (
    SELECT ma_san_pham, COUNT(*) AS so_lan
    FROM nguon_a
    GROUP BY ma_san_pham
),
dem_b AS (
    SELECT ma_san_pham, COUNT(*) AS so_lan
    FROM nguon_b
    GROUP BY ma_san_pham
)
SELECT
    a.ma_san_pham,
    a.so_lan AS so_lan_a,
    b.so_lan AS so_lan_b
FROM dem_a a
LEFT JOIN dem_b b
    ON a.ma_san_pham = b.ma_san_pham
    OR (a.ma_san_pham IS NULL AND b.ma_san_pham IS NULL)
WHERE b.so_lan IS NULL OR a.so_lan <> b.so_lan;
~~~

This only checks groups appearing in **A**; to detect codes **present only in B** such as `P05`, you must also reconcile from B's side or use a DBMS-appropriate null-safe `FULL OUTER JOIN`. Never treat a single `LEFT JOIN` as a **complete two-way** discrepancy report.

### 20.2. Comparing counts in both directions

A cleaner approach builds both counters and uses `FULL OUTER JOIN` if supported by the DBMS:

~~~sql
WITH dem_a AS (
    SELECT ma_san_pham, COUNT(*) AS so_lan_a
    FROM nguon_a
    GROUP BY ma_san_pham
),
dem_b AS (
    SELECT ma_san_pham, COUNT(*) AS so_lan_b
    FROM nguon_b
    GROUP BY ma_san_pham
)
SELECT
    a.ma_san_pham AS ma_a,
    b.ma_san_pham AS ma_b,
    COALESCE(a.so_lan_a, 0) AS so_lan_a,
    COALESCE(b.so_lan_b, 0) AS so_lan_b
FROM dem_a a
FULL OUTER JOIN dem_b b
    ON a.ma_san_pham = b.ma_san_pham
    OR (a.ma_san_pham IS NULL AND b.ma_san_pham IS NULL)
WHERE COALESCE(a.so_lan_a, 0) <> COALESCE(b.so_lan_b);
~~~

This query illustrates multiset reconciliation. Do not use `FULL OUTER JOIN` verbatim on standard MySQL because it lacks direct support; also verify groups are counted at the right grain. For `NULL`, `ma_a` and `ma_b` can both be `NULL` even when matched, so use a separate `CASE` if a readable label is desired.

## 21. EXCEPT for customer and access-permission data

### 21.1. Registered customers with no orders yet

Suppose:

~~~text
khach_hang(ma_khach_hang PRIMARY KEY, ten_khach_hang)
don_hang(ma_don_hang PRIMARY KEY, ma_khach_hang)
~~~

Using `EXCEPT`:

~~~sql
SELECT ma_khach_hang
FROM khach_hang

EXCEPT

SELECT ma_khach_hang
FROM don_hang
WHERE ma_khach_hang IS NOT NULL;
~~~

The result contains customer IDs present in `khach_hang` that have not appeared in `don_hang`.

If `khach_hang.ma_khach_hang` is a `NOT NULL` `PRIMARY KEY`, filtering `NULL` on the right mainly clarifies intent; under `EXCEPT` semantics, `NULL` on the right will not match non-`NULL` keys on the left anyway. With `NOT IN`, filtering `NULL` on the right is critical.

An alternative:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

`NOT EXISTS` is convenient when you want to return **customer names** and other attributes from `khach_hang` without bringing them into the set comparison.

### 21.2. Granted permissions not in the allowed list

Suppose tables **quyen_duoc_cap** and **quyen_cho_phep** both have **ma_nguoi_dung** and **ma_quyen**.

~~~sql
SELECT ma_nguoi_dung, ma_quyen
FROM quyen_duoc_cap

EXCEPT

SELECT ma_nguoi_dung, ma_quyen
FROM quyen_cho_phep;
~~~

This query finds **user–permission pairs** present in the actually granted list but absent from the allowed list. This is an example where two columns must be compared simultaneously.

**Business note:** in authorization systems, there may also be tenant, resource scope, validity window, and inherited roles. If part of the permission identifier is omitted, `EXCEPT` may collapse or miscompare permissions with different meanings. Include all columns that define “a granted permission” in your security model.

### 21.3. Avoiding row-multiplication bugs from JOIN

If a customer has multiple order rows, `JOIN`ing from customers to orders can multiply customer rows. When you only need the list of customer IDs with no orders, default `EXCEPT` inherently returns **distinct IDs**, avoiding row multiplication. However, if per-order details or frequency stats are needed, default deduplication can lose important information.

## 22. WHERE before or after EXCEPT?

There are two distinct operations:

1. **Filter input data** in each branch before subtracting.
2. **Subtract first**, then filter the difference result.

Example:

~~~sql
SELECT ma_san_pham
FROM nguon_a
WHERE ma_san_pham LIKE 'P0%'

EXCEPT

SELECT ma_san_pham
FROM nguon_b
WHERE ma_san_pham LIKE 'P0%';
~~~

Both sides contain only codes starting with `P0`.

If the requirement is “only display difference results matching pattern `P0`”, you can wrap the difference:

~~~sql
WITH hieu AS (
    SELECT ma_san_pham FROM nguon_a
    EXCEPT
    SELECT ma_san_pham FROM nguon_b
)
SELECT ma_san_pham
FROM hieu
WHERE ma_san_pham LIKE 'P0%';
~~~

Both ways **can yield equivalent results** when the filter applies identically to the compared columns, though not every filter or transformation can be freely pushed across `EXCEPT`. If the right side filters **more narrowly or more broadly** than the left side, the set difference changes.

### 22.1. Error example from filtering asymmetrically

Suppose the requirement is: “Product codes in the Electronics category present in A but not in B, regardless of their category in B”.

If the left branch filters for Electronics and the right branch *also* filters only for Electronics, a product code existing in B under a **different category** would be omitted from the subtracted set and erroneously appear in the result.

Clarify explicitly:

- Are you checking whether **the code exists in B at all**?
- Or checking whether **the `(code, category)` pair exists in B**?
- Or comparing subsets selected by the exact same filter on both sides?

`WHERE` placement must follow the business question.

## 23. EXCEPT with aggregated results

`EXCEPT` can compare aggregated metrics, provided both sides return the same structure.

Example: “Which **(category ID, product count)** pairs in system A do not match system B?”:

~~~sql
SELECT
    ma_danh_muc,
    COUNT(*) AS so_san_pham
FROM san_pham_a
GROUP BY ma_danh_muc

EXCEPT

SELECT
    ma_danh_muc,
    COUNT(*) AS so_san_pham
FROM san_pham_b
GROUP BY ma_danh_muc;
~~~

If both systems share a category ID with different product counts, the `(code, count)` pair from A appears in the result.

### 23.1. Aggregated EXCEPT vs. record-level EXCEPT

- `EXCEPT` on **ma_danh_muc** asks which categories exist only in A.
- `EXCEPT` on **(ma_danh_muc, COUNT(*))** asks which **category–count pairs** differ.
- `EXCEPT` on individual **ma_san_pham** asks which product codes are missing.
- `EXCEPT ALL` on product codes also compares **copy counts** per code.

An aggregated query can mask offsetting changes. For instance, if A loses one product and gains another in the same category, `COUNT(*)` remains unchanged. Thus, count reconciliation is a **high-level check**, not a substitute for key-level reconciliation.

## 24. EXCEPT, INTERSECT, and NULL in data testing

When building a test suite for `EXCEPT`, include all of the following cases:

| Scenario | Example | EXCEPT DISTINCT A−B |
|---|---|---|
| Only in A | A has P02, B does not | Keeps P02 |
| Only in B | B has P05, A does not | Does not keep P05 |
| In both | Both have P03 | Removes P03 |
| Duplicate in A | A has P02 twice, B does not | Keeps one P02 |
| Duplicate in B | A has P03 once, B twice | Removes P03 |
| `NULL` in both | Both A and B have `NULL` | Removes `NULL` |
| `NULL` only in A | A has `NULL`, B does not | Keeps one `NULL` |
| `NULL` only in B | B has `NULL`, A does not | Does not add `NULL` |
| Two columns, one differs | A has (P01,100), B has (P01,200) | Keeps (P01,100) |
| Swapped column positions | `SELECT (ma,ten)` vs `(ten,ma)` | Wrong semantics, may still execute |
| Number vs. string | A has `1`, B has `'1'` | Depends on DBMS types/coercion |
| Different collations | `'ABC'` and `'abc'` | Depends on comparison/collation |

Test suites should assert the **expected row set**, not just row counts. For `EXCEPT ALL`, verify the **occurrence count of each tuple**.

## 25. Performance: is EXCEPT always faster than NOT EXISTS?

There is no universal rule. DBMSs can execute `EXCEPT` using:

- **Sort + deduplication/comparison**.
- **Hash aggregate / hash anti-semi join** or variants.
- Leveraging **indexes** and data statistics.
- Parallel plans, intermediate materialization, or disk spill for large datasets.

Cost depends on:

- Row counts on both sides.
- Number of columns and row width.
- Duplicate/distinct ratio.
- Data types and collations.
- Appropriate indexes on compared columns.
- `NULL` ratio.
- DBMS version, optimizer, and statistics.
- Whether `DISTINCT` or `ALL` is required.

### 25.1. EXCEPT may require deduplication

`EXCEPT` returns distinct rows by default. If table A has millions of rows with heavy duplication, deduplication adds cost. Meanwhile, if the task only finds rows in A lacking references in B, `NOT EXISTS` can be advantageous when good indexes exist and deduplication is unnecessary.

Conversely, `EXCEPT` can be clear and well optimized for two sets with identical shapes. Never rewrite `EXCEPT` into a complex `JOIN` based on guesswork alone.

### 25.2. Inspecting execution plans

When a query is slow, measure on the real DBMS:

- PostgreSQL: **EXPLAIN**, **EXPLAIN ANALYZE**.
- SQL Server: execution plan in the appropriate tooling.
- MySQL: **EXPLAIN** and version-specific profiling tools.
- Oracle Database: execution plan / `DBMS_XPLAN`.
- SQLite: **EXPLAIN QUERY PLAN**.

Verify semantic correctness before tuning. A faster `NOT EXISTS` query that handles **`NULL`/duplicates differently from `EXCEPT`** is not an equivalent optimization.

### 25.3. Do not add pointless ORDER BY inside branches

`EXCEPT` does not preserve ordering from either source. Attempting to sort individual branches before subtracting rarely produces ordered output and can complicate plans. Sort only the **final result** when consumers or downstream steps need ordering.

### 25.4. Very large reconciliations

If each source has hundreds of millions of rows, you may need to partition by time/tenant, pre-compare via checksums or aggregates, and then inspect details. However, checksums are only a **suspicion signal for discrepancies**, never absolute proof that two row sets match, due to hash collisions and normalization differences.

When using `EXCEPT` to detect differences in live mutable data, pay attention to **transaction isolation/snapshots** so concurrent writes are not mistaken for sync errors.

## 26. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking `EXCEPT` filters values of a single arbitrary column | Ignores row structure of the two `SELECT`s | Define the exact tuple of columns being subtracted |
| Swapping A and B | Returns the opposite set | Write explicitly “in A but not in B” |
| Including source IDs | Two rows with the same code become distinct | Only `SELECT` columns defining the element to compare |
| Forgetting `EXCEPT` deduplicates by default | Loses important copy-count information | Use `EXCEPT ALL` where supported or reconcile `COUNT` |
| Thinking `EXCEPT ALL` behaves like `EXCEPT` | Wrong copy count | Apply `max(countA - countB, 0)` |
| Thinking `NULL` cannot match because `NULL = NULL` is `UNKNOWN` | Mispredicts output | `EXCEPT` compares `NULL` under set semantics |
| Replacing `EXCEPT` with `NOT EXISTS` using `=` and assuming full equivalence | Differs on `NULL` and duplicates | Use null-safe comparison + `DISTINCT` when emulating |
| Replacing `EXCEPT` with `NOT IN` when B contains `NULL` | Can return an empty result | Use `EXCEPT` or `NOT EXISTS` appropriately |
| Null-safe `LEFT JOIN` checking `b.k IS NULL` | Falsely flags B rows with real `NULL` keys as unmatched | Check a guaranteed `NOT NULL` identifier column on B |
| Using `EXCEPT ALL` on SQL Server/SQLite | Syntax error | Use a supporting version or emulate |
| Using `MINUS` on PostgreSQL/SQL Server | Syntax error | Use `EXCEPT` per DBMS |
| Using `EXCEPT` on Oracle 19c | Invalid under traditional syntax | Use `MINUS` |
| Assuming “every MySQL 8 supports `EXCEPT`” | Older 8.0 releases do not | Verify 8.0.31+ |
| Two `SELECT`s with differing column counts | Syntax/data-type error | Align output structure |
| Same column names in swapped positions | Returns wrong data while SQL may still run | Match columns positionally |
| Differing data types/collations | Error or unexpected comparisons | Normalize types to the proper domain |
| Mixing `UNION`/`INTERSECT`/`EXCEPT` without explicit grouping | Output depends on precedence | Use CTEs/subqueries to express intent |
| Putting `ORDER BY` in a branch expecting final sort | Ordering not guaranteed | Put `ORDER BY` on the outermost result |
| Using full-row `EXCEPT` to find “deleted codes” | Same code with changed price also shows up | Compare by key first, then classify attributes |
| Assuming `EXCEPT` verifies complete consistency | `DISTINCT` misses copy-count mismatches | Reconcile with `ALL`/`COUNT` in both directions |
| Treating checksums as absolute proof | Collision or normalization mismatch risks | Confirm discrepancies with row-level comparison |
| Comparing live mutable data without a consistent snapshot | False diffs due to read timing skew | Establish consistent isolation when reconciling |

## 27. Choosing the right tool for business requirements

| Requirement | Initial recommendation | Notes |
|---|---|---|
| Distinct rows in A but not in B | **EXCEPT** / **MINUS** | Compares full column tuple, deduplicates |
| Excess copies in A over copies in B | **EXCEPT ALL** | Only where supported; can emulate with `ROW_NUMBER` |
| Records in A with no matching relation in B | **NOT EXISTS** | Design correlation and `NULL` predicates carefully |
| List of customers with orders | **EXISTS** | Avoids row multiplication from one-to-many `JOIN` |
| Codes present in both sources | **INTERSECT** | Deduplicates by default |
| All codes in at least one source | **UNION** | Deduplicates by default |
| Reconciling all two-way discrepancies | **A EXCEPT B + B EXCEPT A** | Attach source labels |
| Classifying inserts/updates/deletes by key | **JOIN/FULL JOIN + CASE** or CTE | Do not run full-row `EXCEPT` and call everything “deleted” |
| Comparing record counts per code | **GROUP BY COUNT + two-way compare** | Handle `NULL`s and duplicate keys |
| Finding unmatched rows while keeping all columns of A | **NOT EXISTS** or anti-join | Adding columns to `EXCEPT` changes comparison semantics |

There is no single “best” syntax for every problem. Start by **defining what constitutes an element/row to compare**, and only then choose the operator.

## 28. Practice exercises

### Exercise 1 — Simple set difference

Given:

~~~text
A = {A, B, C, D}
B = {B, D, E}
~~~

What is `A EXCEPT B`? What is `B EXCEPT A`?

<details>
<summary>Suggested answer</summary>

**A EXCEPT B = {A, C}** and **B EXCEPT A = {E}**. Set difference is directional.

</details>

### Exercise 2 — Duplicate rows and default EXCEPT

Given:

~~~text
A: X, X, Y, Z
B: X, Z
~~~

Which values does default `EXCEPT` return?

<details>
<summary>Suggested answer</summary>

**Only Y**. `X` is removed because it appears in B even though A has two copies; `Z` is also in B. Default `EXCEPT` returns distinct values.

</details>

### Exercise 3 — EXCEPT ALL

Still given:

~~~text
A: X, X, Y, Z
B: X, Z
~~~

How many rows and which values does `EXCEPT ALL` return?

<details>
<summary>Suggested answer</summary>

**Two rows: X and Y**. A has two `X`s and B has one `X`, leaving one `X`; `Y` is absent from B; `Z` is completely subtracted out.

</details>

### Exercise 4 — NULL in both sources

Given:

~~~text
A: NULL, NULL, 10
B: NULL
~~~

Predict `A EXCEPT B` and `A EXCEPT ALL B`.

<details>
<summary>Suggested answer</summary>

- **Default EXCEPT:** only **10**.
- **EXCEPT ALL:** **10** and **one `NULL`**.

`NULL` is processed under set-operation semantics, not `NULL = NULL` in `WHERE`.

</details>

### Exercise 5 — Choosing comparison columns

Two sources contain:

~~~text
A: (stt=1, ma=P01)
B: (stt=101, ma=P01)
~~~

Why does:

~~~sql
SELECT stt, ma FROM a
EXCEPT
SELECT stt, ma FROM b;
~~~

return one row from A, while `EXCEPT` on `ma` alone does not?

<details>
<summary>Suggested answer</summary>

The pair **(1, P01)** does not exist in B because `stt` differs. When selecting only **`ma`**, both A and B contain `P01`, so `P01` is removed from the difference.

</details>

### Exercise 6 — Two columns, one differs

Given:

~~~text
A: (P01, 100), (P02, 200)
B: (P01, 100), (P02, 250)
~~~

What does two-column `A − B` via `EXCEPT` return?

<details>
<summary>Suggested answer</summary>

Returns **(P02, 200)**. The `P01` pair matches; `P02` has a different price, so the two-column tuple does not match. You must not conclude code `P02` is completely absent from B.

</details>

### Exercise 7 — NOT EXISTS and NULL

A has two `NULL`s, B has one `NULL`. Why does:

~~~sql
SELECT a.k
FROM a
WHERE NOT EXISTS (
    SELECT 1 FROM b WHERE b.k = a.k
);
~~~

still keep two `NULL` rows from A, whereas `EXCEPT` removes `NULL`?

<details>
<summary>Suggested answer</summary>

Inside the subquery, **`NULL = NULL`** evaluates to `UNKNOWN`, so no row in `b` satisfies equality for a `NULL` `a.k`; `NOT EXISTS` evaluates to `TRUE`. `EXCEPT` uses set-operation row comparison semantics, treating corresponding `NULL` rows as indistinct and thus eliminating `NULL`.

</details>

### Exercise 8 — Using NOT EXISTS to emulate EXCEPT DISTINCT

Write an SQL query emulating the deduplicated difference of a nullable single column from A minus B.

<details>
<summary>Suggested answer</summary>

~~~sql
SELECT DISTINCT a.k
FROM a
WHERE NOT EXISTS (
    SELECT 1
    FROM b
    WHERE b.k = a.k
       OR (b.k IS NULL AND a.k IS NULL)
);
~~~

Ensure types and collations are compatible. If your DBMS supports **IS NOT DISTINCT FROM**, you can use it for a shorter null-safe comparison.

</details>

### Exercise 9 — NOT IN trap

If B contains **NULL**, what can happen with:

~~~sql
SELECT a.k
FROM a
WHERE a.k NOT IN (SELECT b.k FROM b);
~~~

<details>
<summary>Suggested answer</summary>

Values of `a.k` that match no concrete element in B can still yield `NOT IN` = `UNKNOWN` because of a `NULL` element in B. `WHERE` drops `UNKNOWN`, causing the query to return none of the expected rows. Use `EXCEPT` or `NOT EXISTS` with appropriate conditions.

</details>

### Exercise 10 — Oracle dialect

A system runs **Oracle Database 19c**. Which common keyword should be used to take the default deduplicating difference of two `SELECT`s?

<details>
<summary>Suggested answer</summary>

Use **MINUS**:

~~~sql
SELECT ma_san_pham FROM nguon_a
MINUS
SELECT ma_san_pham FROM nguon_b;
~~~

Do not assume Oracle 19c supports `EXCEPT` like Oracle 23ai/newer generations.

</details>

### Exercise 11 — Older MySQL versions

An application runs MySQL **8.0.28**. Can you use `EXCEPT` directly as in MySQL 8.0.31+?

<details>
<summary>Suggested answer</summary>

No. `EXCEPT` was added to MySQL in 8.0.31; on 8.0.28 you need alternatives such as `NOT EXISTS`/anti-join, handling duplicates and `NULL`s per requirements.

</details>

### Exercise 12 — Two-way discrepancies

Write a query finding codes present in A but missing in B **and** codes present in B but missing in A, labeled `'A'`/`'B'`.

<details>
<summary>Suggested answer</summary>

~~~sql
WITH chi_a AS (
    SELECT ma FROM a EXCEPT SELECT ma FROM b
),
chi_b AS (
    SELECT ma FROM b EXCEPT SELECT ma FROM a
)
SELECT 'A' AS nguon, ma FROM chi_a
UNION ALL
SELECT 'B' AS nguon, ma FROM chi_b;
~~~

In Oracle 19c, replace `EXCEPT` with `MINUS` and check CTE syntax accordingly.

</details>

### Exercise 13 — Column order

Why can the following query be wrong even though both tables have two `VARCHAR` columns?

~~~sql
SELECT ma, ten FROM a
EXCEPT
SELECT ten, ma FROM b;
~~~

<details>
<summary>Suggested answer</summary>

SQL compares **by position**: `ma` from A against `ten` from B, and `ten` from A against `ma` from B. The SQL may not raise a type error yet compares wrong meanings. Both sides must use the same order **`ma, ten`**.

</details>

### Exercise 14 — EXCEPT and JOIN

If the requirement is “for every customer without orders, display ID, name, and address”, which approach can be clearer than `EXCEPT` on customer ID alone?

<details>
<summary>Suggested answer</summary>

**NOT EXISTS**:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang, k.dia_chi
FROM khach_hang k
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
);
~~~

Because you only need to check existence by ID while returning descriptive columns outside the comparison key.

</details>

### Exercise 15 — Copy-count discrepancy

A has three `P01` rows; B has two `P01` rows. How many `P01` rows do default `EXCEPT` and `EXCEPT ALL` return?

<details>
<summary>Suggested answer</summary>

- **Default EXCEPT:** 0.
- **EXCEPT ALL:** 1.

</details>

### Exercise 16 — ORDER BY

Write an `EXCEPT` query sorting code results ascending, explicitly pushing `NULL`s to the end.

<details>
<summary>Suggested answer</summary>

~~~sql
WITH hieu AS (
    SELECT ma FROM a
    EXCEPT
    SELECT ma FROM b
)
SELECT ma
FROM hieu
ORDER BY
    CASE WHEN ma IS NULL THEN 1 ELSE 0 END,
    ma ASC;
~~~

</details>

### Exercise 17 — Operator precedence

Why should you use CTEs when a query combines `UNION`, `INTERSECT`, and `EXCEPT`/`MINUS`?

<details>
<summary>Suggested answer</summary>

Because grouping changes the result and precedence/associativity rules are not completely identical across dialects or versions. CTEs or explicitly grouped branches state unambiguously whether you want the difference of a union, a union with a difference, or an intersection with a difference.

</details>

### Exercise 18 — Price reconciliation problem

Two tables share code `P01` with different prices. Will `EXCEPT` on code alone detect the change? If you need to detect price differences, what should you do?

<details>
<summary>Suggested answer</summary>

`EXCEPT` on code alone **will not detect it** because `P01` exists on both sides. You can run `EXCEPT` on the **(ma, gia)** pair to spot differing rows, or `JOIN` by code and compare prices with null-safe predicates to classify “new code”, “missing code”, and “price changed”.

</details>

### Exercise 19 — Detecting data import counts

If A and B share the exact same set of distinct codes yet have different row counts per code, what will a two-way `EXCEPT DISTINCT` query report?

<details>
<summary>Suggested answer</summary>

It may **report zero discrepancies** because the distinct sets of codes on both sides match. You need two-way `EXCEPT ALL` or a comparison of `COUNT(*) GROUP BY ma` to verify copy counts.

</details>

### Exercise 20 — Summary selection

Choose `EXCEPT`, `EXCEPT ALL`, or `NOT EXISTS` for each requirement:

1. Codes present only in source A, once per code.
2. Excess copies in A after subtracting the exact number of occurrences in B.
3. Every customer row with no orders, needing name/address returned too.

<details>
<summary>Suggested answer</summary>

1. **EXCEPT** (or `MINUS` in traditional Oracle).
2. **EXCEPT ALL** when supported by the DBMS; otherwise emulate with counts or `ROW_NUMBER`.
3. **NOT EXISTS** correlated on customer ID, preserving descriptive columns from the customer table.

</details>

## 29. Capstone scenario: migration data reconciliation

Suppose we need to audit product data between a legacy system and a new system. Questions must be kept distinct:

**Question 1: Which product codes are missing from the new system?**

~~~sql
SELECT ma_san_pham FROM san_pham_cu
EXCEPT
SELECT ma_san_pham FROM san_pham_moi;
~~~

**Question 2: Which product codes exist in the new system but not in the old one?**

~~~sql
SELECT ma_san_pham FROM san_pham_moi
EXCEPT
SELECT ma_san_pham FROM san_pham_cu;
~~~

**Question 3: Which (code, price) pairs no longer match?**

~~~sql
SELECT ma_san_pham, gia_ban FROM san_pham_cu
EXCEPT
SELECT ma_san_pham, gia_ban FROM san_pham_moi;
~~~

**Question 4: Were copies lost or duplicated?**

If each table is supposed to have **one unique code**, check duplicate key constraints:

~~~sql
SELECT ma_san_pham, COUNT(*) AS so_dong
FROM san_pham_moi
GROUP BY ma_san_pham
HAVING COUNT(*) > 1;
~~~

If valid data allows multiple rows with identical columns, run two-way **EXCEPT ALL** or `COUNT` over all row-defining columns.

**Question 5: Are there NULL values in the code?**

~~~sql
SELECT COUNT(*) AS so_ma_thieu
FROM san_pham_moi
WHERE ma_san_pham IS NULL;
~~~

Even though `EXCEPT` has clear `NULL` semantics, a `NULL` product code may violate business rules and require dedicated handling rather than merely inferring from difference output.

**Question 6: Are results consistent between two reads?**

If sources receive concurrent writes, two reads can observe different points in time. Use appropriate snapshots, watermarks, or synchronization windows to avoid false discrepancy alerts.

A thorough reconciliation workflow can include:

1. Confirming **identical business keys**, types, and normalization rules.
2. Checking **NULL/duplicates** in each source.
3. Computing **A EXCEPT B** and **B EXCEPT A** on keys.
4. Comparing **attributes** for keys present in both.
5. Reconciling **copy counts** if applicable.
6. Producing a discrepancy report with **source ID, values, error category, and snapshot timestamp**.
7. Validating on edge-case samples covering `NULL`, collation, decimals, and datetimes.
8. Executing updates/inserts/deletes only after classifying root causes.

## 30. Key takeaways

1. **EXCEPT** returns rows present in the **left** result that are absent from the **right** result. Swapping sides can change the output.
2. **Default EXCEPT** has **DISTINCT** semantics: it removes duplicates and does not retain excess copies.
3. **EXCEPT ALL** computes multiplicity difference: **max(countA − countB, 0)** per row, including `NULL` groups under set semantics.
4. SQL compares the **entire SELECT column list by position**, without automatically using primary keys or column names to determine subtracted elements.
5. Both sides must have the **same number of columns** and **compatible data types**. Identical column names in swapped positions will still produce wrong results.
6. **NULL in EXCEPT** follows **not distinct** row matching; never assume `NULL`s across two sets cannot match merely because `NULL = NULL` is `UNKNOWN`.
7. **`NOT EXISTS` with `=`** keeps unmatched `NULL`-keyed rows from A and does not automatically deduplicate. Hence it is not a fully equivalent substitute for `EXCEPT`.
8. **`NOT IN`** can produce surprising results when the subquery contains `NULL`. For finding unrelated records, `NOT EXISTS` is usually clearer.
9. **MINUS** is traditional Oracle syntax; Oracle 19c commonly uses `MINUS`. **PostgreSQL, SQL Server, SQLite, and MySQL 8.0.31+** use `EXCEPT` per system support.
10. **EXCEPT ALL is not uniformly supported**. Do not use it on standard SQL Server/SQLite without an emulation strategy.
11. When combining **UNION/INTERSECT/EXCEPT**, express grouping clearly using CTEs/subqueries; apply **ORDER BY** at the final output if ordering is needed.
12. `EXCEPT` on **code** finds missing codes; `EXCEPT` on **(code, price)** finds differing rows. Those are two different questions.
13. Reconciling two systems should inspect **both directions**, **`NULL`s**, **duplicate keys**, **types/collations**, **copy counts**, and **data snapshots**, not just a single `EXCEPT`.
14. Syntactically valid queries are not enough: accurate results must align with **row definitions**, **missing-data policies**, and **business requirements**.

### Recommended references

When applying this in production, consult official documentation on **Set Operations**, **EXCEPT**, **MINUS**, **UNION/INTERSECT**, **NULL handling**, **data type compatibility**, and **query execution plans**:

- **PostgreSQL Documentation:** *Combining Queries (UNION, INTERSECT, EXCEPT)*, *SELECT*, *Aggregate Functions*.
- **MySQL Reference Manual:** *Set Operations with UNION, INTERSECT, and EXCEPT*; verify **version 8.0.31+** when using `EXCEPT`.
- **Microsoft Learn — Transact-SQL:** *Set Operators — EXCEPT and INTERSECT*, *Query Processing*, *Data Type Precedence*.
- **Oracle Database SQL Language Reference:** *The Set Operators* and *MINUS/EXCEPT*, checking **19c** separately from **23ai or newer generations**.
- **SQLite Documentation:** *SELECT — Compound Select Statements*, *NULL Handling*.

**The single most important checklist question before writing EXCEPT/MINUS:** **“Which columns must match for two rows to be considered equal, must copy counts be distinguished, and what `NULL`/data-type rules does this DBMS follow?”**. Answering those three points accurately ensures set difference reflects your exact reconciliation intent.
