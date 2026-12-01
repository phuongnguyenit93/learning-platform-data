# NULL in Set Operation Row Comparisons

One of the most common points of confusion when learning SQL is the question: **are two rows both containing `NULL` considered duplicates?** When tested with `=`, `NULL = NULL` evaluates to **`UNKNOWN`**, not `TRUE`. Yet when combining two result sets with `UNION`, finding overlap with `INTERSECT`, or taking a difference with `EXCEPT`, SQL needs a rule to identify **duplicate rows**. In that context, positions that both contain `NULL` are treated as **not distinct** when determining duplicate rows.

For example, if two queries both return the row `('A', NULL)`, then:

- `UNION` keeps only **one** `('A', NULL)` row.
- `INTERSECT` returns **one** `('A', NULL)` row because this row appears on both sides.
- `EXCEPT` removes `('A', NULL)` from the left side if the right side also has a corresponding row.
- `UNION ALL` keeps both rows because it **does not deduplicate**.

This principle differs from ordinary equality comparisons in `WHERE` or `JOIN ... ON`. This lesson will help you understand that distinction, use `UNION`, `INTERSECT`, `EXCEPT` along with `ALL` variants, and handle records containing one or more `NULL` values when reconciling data.

The hands-on examples use **PostgreSQL** so both `INTERSECT ALL` and `EXCEPT ALL` can be fully demonstrated. Supported features, operator names, or `ALL` variants may differ across SQL database management systems.

## 1. Two kinds of comparison that must not be conflated

In SQL there are at least two contexts involving whether rows are “equal”.

### 1.1. Equality comparison in conditional expressions

An ordinary comparison:

```sql
SELECT NULL = NULL AS comparison_result;
-- PostgreSQL: NULL (representing UNKNOWN in three-valued logic)
```

The result is not `TRUE`. SQL uses **three-valued logic**:

| Expression | Logical result |
|---|---|
| `3 = 3` | `TRUE` |
| `3 = 4` | `FALSE` |
| `NULL = 3` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `NULL <> NULL` | `UNKNOWN` |
| `NULL IS NULL` | `TRUE` |

In `WHERE`, only conditions evaluating to `TRUE` retain rows; both `FALSE` and `UNKNOWN` exclude rows. In `INNER JOIN ... ON`, only row pairs whose join predicate evaluates to `TRUE` form matched pairs.

### 1.2. Identifying duplicate rows in set operations

When executing `UNION`, `INTERSECT`, or `EXCEPT` in their default form **without `ALL`**, SQL must determine which result rows are considered duplicates for deduplication or set comparison.

In the context of **row comparison for set operations**:

- Two **non-`NULL`** values at the same position are compared according to the equality rules of their data type and DBMS.
- Two positions that are **both `NULL`** are treated as **not distinct** for duplicate-record detection.
- One side `NULL` and the other a known value are **distinct**.
- For multi-column rows, **all selected columns** must be evaluated, not just a single column.

Consequently, two `('A', NULL)` rows are treated as **the same row in `UNION`** even though `NULL = NULL` does not yield `TRUE`.

**Rule of thumb:** `=` is a **three-valued logical expression**; deduplication in set operations relies on the **“not distinct”** relation between rows. These are two different mechanisms.

## 2. Review of UNION, INTERSECT, and EXCEPT

The three core set operators are:

| Operator | Question it answers | Default without `ALL` |
|---|---|---|
| `UNION` | Which rows appear in **at least one** side? | Combines both sides and removes duplicates |
| `INTERSECT` | Which rows appear in **both** sides? | Takes the overlap, each row once |
| `EXCEPT` | Which rows are on the **left side but not on the right side**? | Takes the difference, each row once |

Forms:

```sql
SELECT cot_a, cot_b FROM tap_trai
UNION
SELECT cot_a, cot_b FROM tap_phai;

SELECT cot_a, cot_b FROM tap_trai
INTERSECT
SELECT cot_a, cot_b FROM tap_phai;

SELECT cot_a, cot_b FROM tap_trai
EXCEPT
SELECT cot_a, cot_b FROM tap_phai;
```

Combined queries must have the **same number of columns**, columns at matching positions must have **compatible data types**, and comparisons/set operations must be valid in the DBMS. Result column names are typically taken from the first query. Rows are matched **by column position**, not by column name or name meaning.

`EXCEPT` is **directional**: `A EXCEPT B` differs from `B EXCEPT A`. `UNION` and `INTERSECT` are commutative as sets, even though display order may vary without `ORDER BY`.

**Important:** none of these three operators automatically sorts results in a reliable order. When deterministic ordering is needed for viewing or pagination, add an appropriate `ORDER BY` to the **entire final result**.

## 3. Sample dataset with NULLs and duplicate records

To clearly observe the difference between default and `ALL`, we create **two datasets** with duplicate value pairs, many containing `NULL`. The `row_id` columns are separate keys distinguishing individual source records; they **must not be included in set operations when reconciling on the two business columns**.

Create two tables in a **dedicated practice database**:

```sql
CREATE TABLE left_rows (
    row_id INTEGER PRIMARY KEY,
    code VARCHAR(10),
    shade VARCHAR(10)
);

CREATE TABLE right_rows (
    row_id INTEGER PRIMARY KEY,
    code VARCHAR(10),
    shade VARCHAR(10)
);

INSERT INTO left_rows (row_id, code, shade)
VALUES
    (1,  'A',  'red'),
    (2,  'A',  'red'),
    (3,  'A',  NULL),
    (4,  'A',  NULL),
    (5,  NULL, 'red'),
    (6,  NULL, 'red'),
    (7,  NULL, NULL),
    (8,  'B',  'blue'),
    (9,  'C',  NULL),
    (10, 'L',  'only');

INSERT INTO right_rows (row_id, code, shade)
VALUES
    (101, 'A',  'red'),
    (102, 'A',  NULL),
    (103, 'A',  NULL),
    (104, NULL, 'red'),
    (105, NULL, NULL),
    (106, NULL, NULL),
    (107, 'B',  'blue'),
    (108, 'R',  'only'),
    (109, 'B',  NULL),
    (110, 'A',  'green');
```

### 3.1. Left-side data

| row_id | code | shade |
|---:|---|---|
| 1 | A | red |
| 2 | A | red |
| 3 | A | `NULL` |
| 4 | A | `NULL` |
| 5 | `NULL` | red |
| 6 | `NULL` | red |
| 7 | `NULL` | `NULL` |
| 8 | B | blue |
| 9 | C | `NULL` |
| 10 | L | only |

### 3.2. Right-side data

| row_id | code | shade |
|---:|---|---|
| 101 | A | red |
| 102 | A | `NULL` |
| 103 | A | `NULL` |
| 104 | `NULL` | red |
| 105 | `NULL` | `NULL` |
| 106 | `NULL` | `NULL` |
| 107 | B | blue |
| 108 | R | only |
| 109 | B | `NULL` |
| 110 | A | green |

Each table has **10 physical rows**, with repeated business values. For instance, `('A', 'red')` has **two** records on the left and **one** on the right; `('A', NULL)` has **two** records on each side; `(NULL, NULL)` has **one** on the left and **two** on the right.

We will compare results solely on **`(code, shade)`**. A row `(NULL, 'red')` is not conflated with `(NULL, NULL)`, because `shade` is `'red'` on one side and `NULL` on the other.

## 4. UNION: two rows containing NULL can still collapse into one

### 4.1. UNION removes duplicates by default

```sql
SELECT code, shade FROM left_rows
UNION
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result has **10 distinct rows** across the two selected columns:

| code | shade |
|---|---|
| A | green |
| A | red |
| A | `NULL` |
| B | blue |
| B | `NULL` |
| C | `NULL` |
| L | only |
| R | only |
| `NULL` | red |
| `NULL` | `NULL` |

Explanation of key rows:

- `('A', 'red')` appears twice on the left and once on the right, yet `UNION` displays it only **once**.
- `('A', NULL)` appears four times across both sides, yet the output contains only **one row**.
- `(NULL, 'red')` appears three times, output has **one row**.
- `(NULL, NULL)` appears three times, output has **one row**.
- `('A', NULL)` and `(NULL, NULL)` remain **distinct**, because the `code` position differs.

For deduplication, `NULL` at the same position is treated as **not distinct**. SQL does **not** turn `NULL = NULL` into `TRUE`; instead it applies a dedicated rule for comparing rows in a set.

`UNION` is not “joining rows by a key predicate” like `JOIN`. It **stacks** two identically shaped results, then removes rows considered duplicates across the **entire column list**.

### 4.2. Minimal example with NULL only

```sql
SELECT CAST(NULL AS VARCHAR(10)) AS code,
       CAST(NULL AS VARCHAR(10)) AS shade
UNION
SELECT CAST(NULL AS VARCHAR(10)),
       CAST(NULL AS VARCHAR(10));
```

The result is just **one `(NULL, NULL)` row**. This directly illustrates that `UNION` deduplicates rows that both contain `NULL`.

### 4.3. UNION ALL does not deduplicate

```sql
SELECT code, shade FROM left_rows
UNION ALL
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

`UNION ALL` returns **20 rows**: 10 from the left and 10 from the right. `(NULL, NULL)`, `('A', NULL)`, and `('A', 'red')` retain their exact occurrence counts across both inputs. `ALL` does not mean “treat `NULL`s as different”; it simply **skips `UNION`'s deduplication step**.

To inspect occurrence counts without reading 20 rows:

```sql
WITH combined AS (
    SELECT code, shade FROM left_rows
    UNION ALL
    SELECT code, shade FROM right_rows
)
SELECT code, shade, COUNT(*) AS occurrences
FROM combined
GROUP BY code, shade
ORDER BY code NULLS LAST, shade NULLS LAST;
```

| code | shade | occurrences |
|---|---|---:|
| A | green | 1 |
| A | red | 3 |
| A | `NULL` | 4 |
| B | blue | 2 |
| B | `NULL` | 1 |
| C | `NULL` | 1 |
| L | only | 1 |
| R | only | 1 |
| `NULL` | red | 3 |
| `NULL` | `NULL` | 3 |

`GROUP BY code, shade` also creates **one group** for rows sharing the same positional `NULL` pattern; this parallels how grouping and set-operation duplicate detection align.

## 5. INTERSECT: NULLs at matching positions still belong to the intersection

`INTERSECT` keeps only rows **appearing on both sides**. In its default form, each shared row appears once in the output.

```sql
SELECT code, shade FROM left_rows
INTERSECT
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result has **5 rows**:

| code | shade | Why is it in the intersection? |
|---|---|---|
| A | red | Present in both tables |
| A | `NULL` | Both have `('A', NULL)` |
| B | blue | Present in both tables |
| `NULL` | red | Both have `(NULL, 'red')` |
| `NULL` | `NULL` | Both have `(NULL, NULL)` |

Meanwhile:

- `('C', NULL)` appears only on the left.
- `('L', 'only')` appears only on the left.
- `('R', 'only')`, `('B', NULL)`, and `('A', 'green')` appear only on the right.

Rows appearing on only one side are excluded from the intersection.

### 5.1. Single-row NULL-only example

```sql
SELECT CAST(NULL AS INTEGER) AS marker
INTERSECT
SELECT CAST(NULL AS INTEGER);
```

Result: **one `NULL` row**. Under ordinary equality comparison:

```sql
SELECT CAST(NULL AS INTEGER) = CAST(NULL AS INTEGER) AS ordinary_equality;
-- NULL (UNKNOWN), not TRUE
```

The two answers do not contradict each other: **`INTERSECT` tests whether rows are not distinct under set operations**, while `=` evaluates an ordinary logical expression.

### 5.2. INTERSECT is not INNER JOIN

If you write:

```sql
SELECT l.code, l.shade
FROM left_rows AS l
INNER JOIN right_rows AS r
    ON l.code = r.code
   AND l.shade = r.shade;
```

pairs with `NULL` in either column **fail to match** via `=`: `NULL = NULL` evaluates to `UNKNOWN`. Only pairs with all non-`NULL` equal values match in the sample data:

- `('A', 'red')`.
- `('B', 'blue')`.

Furthermore, `JOIN` emits a row for **every matched pair**, so `('A', 'red')` repeats because two left-side rows match one right-side row. Both the output and multiplicity of `JOIN` are **not equivalent to `INTERSECT`**.

If the goal is simply to find **common value tuples** between two query results while accepting `NULL` rows, `INTERSECT` expresses the intent directly.

## 6. EXCEPT: removing rows that have the same NULL pattern on the right

`EXCEPT` returns **rows appearing on the left side that do not appear on the right side**.

```sql
SELECT code, shade FROM left_rows
EXCEPT
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result has **2 rows**:

| code | shade |
|---|---|
| C | `NULL` |
| L | only |

Why is `('A', NULL)` gone?

Because the right side also has `('A', NULL)`; in the context of `EXCEPT`, those two rows are **not distinct**, so the left-side row is eliminated. Likewise, `(NULL, 'red')` and `(NULL, NULL)` are both eliminated because corresponding rows exist on the right.

`EXCEPT` performs comparison across **both columns**:

- `('C', NULL)` **differs** from `('A', NULL)` because `code` differs.
- `(NULL, 'red')` **differs** from `(NULL, NULL)` because `shade` differs.
- Two rows must be indistinct at **every corresponding position** to be treated as the same value by a set operation.

### 6.1. Swapping the two sets changes the result

```sql
SELECT code, shade FROM right_rows
EXCEPT
SELECT code, shade FROM left_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result has **3 rows**:

| code | shade |
|---|---|
| A | green |
| B | `NULL` |
| R | only |

The original right side has three patterns exclusive to it. Thus `A EXCEPT B` and `B EXCEPT A` mean different things; during reconciliation, always state clearly “records **exclusive to which source**”.

### 6.2. Minimal example

```sql
SELECT CAST(NULL AS INTEGER) AS marker
EXCEPT
SELECT CAST(NULL AS INTEGER);
```

The result has **zero rows**, because the `NULL` row on the left has an indistinct match on the right.

If you instead used `WHERE x <> y` on those same rows, the condition with `NULL` evaluates to `UNKNOWN`, yielding different behavior. Never replace `EXCEPT` with an ordinary `<>` predicate assuming equivalence.

## 7. Distinguishing default DISTINCT from ALL variants

So far, the examples used default `UNION`, `INTERSECT`, and `EXCEPT` — operating on **sets of distinct rows**. Yet SQL frequently operates on **multisets/bags**, where the same row can appear multiple times. PostgreSQL supports `ALL` variants to preserve or compute **occurrence counts**.

Suppose a row pattern `x` appears:

- `m` times on the left side.
- `n` times on the right side.

For `ALL` operations supported by PostgreSQL:

| Operation | Occurrence count of pattern `x` |
|---|---:|
| `UNION ALL` | `m + n` |
| `INTERSECT ALL` | `min(m, n)` |
| `EXCEPT ALL` (left minus right) | `max(m - n, 0)` |

Operations **without `ALL`** keep at most **one** row if the pattern belongs to the result, or **zero** rows if it does not.

Key emphasis: the notion of **row pattern** here still uses **not distinct** rules — corresponding `NULL` positions count as the same pattern when calculating frequencies.

### 7.1. Two-sided frequency table

With the sample data:

| Row pattern `(code, shade)` | Left count `m` | Right count `n` | `INTERSECT ALL`: min | `EXCEPT ALL` left−right |
|---|---:|---:|---:|---:|
| `('A', 'red')` | 2 | 1 | 1 | 1 |
| `('A', NULL)` | 2 | 2 | 2 | 0 |
| `(NULL, 'red')` | 2 | 1 | 1 | 1 |
| `(NULL, NULL)` | 1 | 2 | 1 | 0 |
| `('B', 'blue')` | 1 | 1 | 1 | 0 |
| `('C', NULL)` | 1 | 0 | 0 | 1 |
| `('L', 'only')` | 1 | 0 | 0 | 1 |
| `('R', 'only')` | 0 | 1 | 0 | 0 |
| `('B', NULL)` | 0 | 1 | 0 | 0 |
| `('A', 'green')` | 0 | 1 | 0 | 0 |

When applying `ALL`:

- `INTERSECT ALL` yields **6 rows** total.
- `EXCEPT ALL` (left minus right) yields **4 rows** total.
- `UNION ALL` yields **20 rows** total.

### 7.2. INTERSECT ALL retains minimum occurrence counts

```sql
SELECT code, shade FROM left_rows
INTERSECT ALL
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result contains **6 rows** by occurrence count:

| code | shade | Count in result |
|---|---|---:|
| A | red | 1 |
| A | `NULL` | 2 |
| B | blue | 1 |
| `NULL` | red | 1 |
| `NULL` | `NULL` | 1 |

For example, `('A', NULL)` has two records on each side, so `INTERSECT ALL` returns **two** `('A', NULL)` rows, whereas default `INTERSECT` returns only **one**. Thus `INTERSECT ALL` still identifies rows with `NULL` as the same pattern for **counting**, without stripping all copies.

### 7.3. EXCEPT ALL subtracts occurrence counts

```sql
SELECT code, shade FROM left_rows
EXCEPT ALL
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result has **4 rows**:

| code | shade | Count in result |
|---|---|---:|
| A | red | 1 |
| C | `NULL` | 1 |
| L | only | 1 |
| `NULL` | red | 1 |

Because the left has **two** `('A', 'red')` rows while the right has **one**, **one** copy remains after `EXCEPT ALL`. Similarly, `(NULL, 'red')` retains one copy. Conversely:

- `('A', NULL)`: `2 - 2 = 0`, none remain.
- `(NULL, NULL)`: left `1`, right `2`; `max(1 - 2, 0) = 0`.

Crucial distinction:

- Default `EXCEPT` only asks **does the row pattern appear on the right**; if so, it removes that pattern completely from the left result.
- `EXCEPT ALL` subtracts **copy counts**, so a pattern can remain if the left side has more occurrences than the right side.

### 7.4. EXCEPT ALL in the reverse direction

```sql
SELECT code, shade FROM right_rows
EXCEPT ALL
SELECT code, shade FROM left_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result has **4 rows**: `('A', 'green')`, `('B', NULL)`, `('R', 'only')`, and **one** excess `(NULL, NULL)` because the original right side had two copies while the left had only one.

This example is valuable when reconciling two sources that must check **duplicate-record discrepancies**, not just distinct pattern differences.

**Dialect note:** not every DBMS provides `INTERSECT ALL` or `EXCEPT ALL`. Do not assume an `ALL` variant works simply because `UNION ALL` is supported. If your engine lacks it, check version documentation and choose an alternative frequency-counting or reconciliation method.

## 8. Differences from DISTINCT and GROUP BY

Two other SQL constructs that commonly draw attention to `NULL` are `DISTINCT` and `GROUP BY`.

### 8.1. SELECT DISTINCT collapses identical NULL patterns

```sql
SELECT DISTINCT code, shade
FROM left_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

The result has **7 distinct rows**, even though the source has 10 rows:

```text
('A', 'red')
('A', NULL)
('B', 'blue')
('C', NULL)
('L', 'only')
(NULL, 'red')
(NULL, NULL)
```

The two `('A', NULL)` rows on the left do not become two separate results. The same holds for `(NULL, 'red')` and `('A', 'red')`.

`SELECT DISTINCT code, shade FROM left_rows` retrieves the list of distinct row patterns within one table. `UNION`, meanwhile, combines and deduplicates **across two queries**.

### 8.2. GROUP BY groups rows sharing NULL at the same positions

```sql
SELECT code, shade, COUNT(*) AS row_count
FROM left_rows
GROUP BY code, shade
ORDER BY code NULLS LAST, shade NULLS LAST;
```

| code | shade | row_count |
|---|---|---:|
| A | red | 2 |
| A | `NULL` | 2 |
| B | blue | 1 |
| C | `NULL` | 1 |
| L | only | 1 |
| `NULL` | red | 2 |
| `NULL` | `NULL` | 1 |

`GROUP BY` creates **one group** for rows that are not distinct on the grouping keys, even when key components are `NULL`. `COUNT(*)` counts rows within each group.

This aligns with how set operations recognize patterns, while **differing** from `WHERE code = NULL`. To find rows with missing values in a predicate, you must write `code IS NULL`.

### 8.3. COUNT(DISTINCT column) has its own rule for NULL

A frequent source of faulty reasoning:

```sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(code) AS known_codes,
    COUNT(DISTINCT code) AS distinct_known_codes
FROM left_rows;
```

On the left-side data:

| all_rows | known_codes | distinct_known_codes |
|---:|---:|---:|
| 10 | 7 | 4 |

Explanation:

- `COUNT(*)` counts every row: **10**.
- `COUNT(code)` counts only rows where `code` is **not `NULL`**: **7**.
- `COUNT(DISTINCT code)` counts distinct **non-`NULL`** `code` values: **A, B, C, L = 4**.

Meanwhile:

```sql
SELECT DISTINCT code
FROM left_rows
ORDER BY code NULLS LAST;
```

returns **5 rows**: `A`, `B`, `C`, `L`, and **one** `NULL` row. Therefore, **the row count of `SELECT DISTINCT code` does not necessarily equal `COUNT(DISTINCT code)`** when `NULL` is present. Never use that aggregate function's rule to assume `UNION` will drop rows containing `NULL`.

## 9. Why doesn't JOIN with = accurately emulate INTERSECT?

Suppose you want to reconcile **which `(code, shade)` patterns exist in both tables**. An error-prone attempt:

```sql
SELECT DISTINCT l.code, l.shade
FROM left_rows AS l
JOIN right_rows AS r
    ON l.code = r.code
   AND l.shade = r.shade
ORDER BY l.code NULLS LAST, l.shade NULLS LAST;
```

The result contains only:

| code | shade |
|---|---|
| A | red |
| B | blue |

Patterns `('A', NULL)`, `(NULL, 'red')`, and `(NULL, NULL)` fail to join because at least one `=` comparison returns `UNKNOWN`. `DISTINCT` on the output only deduplicates **already-joined pairs**; it cannot resurrect pairs dropped due to `NULL`.

Meanwhile:

```sql
SELECT code, shade FROM left_rows
INTERSECT
SELECT code, shade FROM right_rows;
```

returns **all 5 shared patterns**, including all three patterns containing `NULL`.

### 9.1. NULL-safe comparison with IS NOT DISTINCT FROM

PostgreSQL supports the comparison:

```sql
value_a IS NOT DISTINCT FROM value_b
```

Its behavior is:

| a | b | `a = b` | `a IS NOT DISTINCT FROM b` |
|---|---|---|---|
| 5 | 5 | `TRUE` | `TRUE` |
| 5 | 7 | `FALSE` | `FALSE` |
| 5 | `NULL` | `UNKNOWN` | `FALSE` |
| `NULL` | `NULL` | `UNKNOWN` | `TRUE` |

If you genuinely need a `JOIN` using not-distinct semantics on both columns:

```sql
SELECT DISTINCT l.code, l.shade
FROM left_rows AS l
JOIN right_rows AS r
    ON l.code IS NOT DISTINCT FROM r.code
   AND l.shade IS NOT DISTINCT FROM r.shade
ORDER BY l.code NULLS LAST, l.shade NULLS LAST;
```

On the sample data, this produces the exact **5 shared patterns** as `INTERSECT`. However, the `JOIN` itself before `DISTINCT` can still generate **multiple pairs** from repeated copies in both tables, consuming resources or multiplying rows if additional columns are selected.

**Do not blindly turn every `=` into a NULL-safe comparison.** For entity identifiers, two unknown values often **should not** match in business logic. Set operations need deduplication rules, whereas relational joins between customers and orders may require completely different semantics.

### 9.2. Two-column patterns differing in one position

A two-column row match is not an `OR`:

```sql
-- CORRECT for full-row matching:
ON l.code IS NOT DISTINCT FROM r.code
AND l.shade IS NOT DISTINCT FROM r.shade
```

Writing `OR` between the two conditions would allow `('A', 'red')` to match `('A', 'green')` just because `code = 'A'`. That tests **at least one matching column**, not **full-row matching**. Every column participating in a set operation matters.

## 10. Why can NOT EXISTS with = also differ from EXCEPT?

`NOT EXISTS` is commonly used to find unmatched records. Yet when the matching key contains `NULL`, writing it with `=` is not always equivalent to `EXCEPT`.

### 10.1. Example of NOT EXISTS without NULL handling

```sql
SELECT DISTINCT l.code, l.shade
FROM left_rows AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM right_rows AS r
    WHERE r.code = l.code
      AND r.shade = l.shade
)
ORDER BY l.code NULLS LAST, l.shade NULLS LAST;
```

The subquery finds a match only when both `=` predicates evaluate to `TRUE`. For patterns containing `NULL`, it finds no match even when the right side has a row that is “not distinct” under set rules.

Thus the output contains **5 patterns**:

| code | shade |
|---|---|
| A | `NULL` |
| C | `NULL` |
| L | only |
| `NULL` | red |
| `NULL` | `NULL` |

Whereas `left_rows EXCEPT right_rows` has only **2 patterns**: `('C', NULL)` and `('L', 'only')`. The three patterns `('A', NULL)`, `(NULL, 'red')`, and `(NULL, NULL)` are eliminated by `EXCEPT` because they exist on the right side.

**The difference is not a bug in `NOT EXISTS`**; it happens because `=` in the subquery's `WHERE` uses three-valued logic rather than set-operation not-distinct semantics.

### 10.2. Using not-distinct predicates to emulate EXCEPT

If the goal is to emulate **default `EXCEPT`** across two columns using `NOT EXISTS` in PostgreSQL:

```sql
SELECT DISTINCT l.code, l.shade
FROM left_rows AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM right_rows AS r
    WHERE r.code IS NOT DISTINCT FROM l.code
      AND r.shade IS NOT DISTINCT FROM l.shade
)
ORDER BY l.code NULLS LAST, l.shade NULLS LAST;
```

The result is **2 patterns** `('C', NULL)` and `('L', 'only')` — matching default `EXCEPT`.

Two factors are both essential:

1. `IS NOT DISTINCT FROM` on **every column** ensures rows with `NULL` at matching positions match.
2. `SELECT DISTINCT` ensures **one row per pattern**, like default `EXCEPT`, even when the left table has duplicates.

If you need to emulate **`EXCEPT ALL`**, the `NOT EXISTS` technique above is **insufficient**, because it only checks existence/non-existence without subtracting copy counts. For that, you must work with frequencies or an appropriate occurrence-numbering method.

## 11. Select only the columns you want to compare

This is a very common bug in data reconciliation.

In our sample tables, `row_id` was generated separately on each side: the left uses 1–10 and the right uses 101–110. If you write:

```sql
SELECT row_id, code, shade FROM left_rows
INTERSECT
SELECT row_id, code, shade FROM right_rows;
```

The result is **empty**, because no row matches across **all three: `row_id`, `code`, and `shade`**. Even though both sides contain `('A', NULL)` in the two business columns, the record IDs differ.

Whereas:

```sql
SELECT code, shade FROM left_rows
INTERSECT
SELECT code, shade FROM right_rows;
```

returns 5 shared patterns.

**Rule:** set operations compare the **entire selected column tuple**. When reconciling on a business key like `(code, shade)`, never accidentally include internal IDs, ingestion timestamps, or metadata columns that vary per import.

Similarly, if two rows share `code` yet differ in `shade`, comparing both columns shows **two distinct rows**. If you only want to compare the list of `code` values, select only that column — though recognize you are answering a different question and collapsing distinct shades.

### 11.1. Same column count in wrong order is still semantically wrong

Example:

```sql
-- Wrong intent if you want to compare code with code, shade with shade:
SELECT code, shade FROM left_rows
INTERSECT
SELECT shade, code FROM right_rows;
```

Both queries still have two compatible text columns, yet `code` on the left is compared with `shade` on the right, and vice versa. SQL does not pair columns by name; it compares **position one with position one, position two with position two**.

## 12. Real NULL, the string 'NULL', and sentinel values

When data arrives from CSV, JSON, or external systems, different representations of “missing data” frequently appear:

- A true SQL `NULL` in a column.
- The character string `'NULL'`.
- The empty string `''`.
- Strings `'N/A'` or `'unknown'`.
- Sentinel defaults like `0` or `'-'`.

These representations are **not automatically equivalent** in set operations.

PostgreSQL example:

```sql
SELECT CAST(NULL AS TEXT) AS v
UNION
SELECT 'NULL' AS v;
```

The result has **two rows**: one SQL `NULL` and one literal string `'NULL'`. Single quotes make `'NULL'` **plain text**, not a missing-data marker.

Similarly:

```sql
SELECT CAST(NULL AS TEXT) AS v
UNION
SELECT '' AS v;
```

In PostgreSQL, the result has **two rows**: `NULL` and an empty string. In Oracle Database, handling of empty strings in many character contexts differs significantly (often treated as `NULL`); check your dialect before assuming.

### 12.1. COALESCE can alter equality rules

If you want to display `NULL` as a readable label, you can write:

```sql
SELECT COALESCE(code, '[missing]') AS displayed_code
FROM left_rows;
```

However, using `COALESCE` **directly inside reconciled columns** changes the comparison criteria. Rows with a `NULL` code and rows whose actual text is `'[missing]'` become identical after the expression, even though they differed in the raw data.

For accurate reconciliation, clearly separate:

- **Raw values** used to decide whether rows match.
- **Display values** solely for helping readers understand missing data.
- **Normalized values** (if any) following verified business rules.

Never arbitrarily turn `NULL` into `0`, an empty string, or a placeholder code just to “make `UNION` behave nicely”. SQL already defines how `NULL` works in set operations.

## 13. Ordering, parentheses, and operator precedence

### 13.1. ORDER BY does not change deduplication rules

`ORDER BY ... NULLS FIRST` or `NULLS LAST` controls only the **display position** of `NULL`; it does not alter whether a row is considered a duplicate in `UNION` or a match in `INTERSECT`.

```sql
SELECT code, shade FROM left_rows
INTERSECT
SELECT code, shade FROM right_rows
ORDER BY code NULLS FIRST, shade NULLS FIRST;
```

The result is still the **5 shared patterns**, differing only in display placement compared to `ORDER BY ... NULLS LAST` earlier.

In PostgreSQL, `NULLS FIRST/LAST` can be appended directly after each sort key. Other DBMSs differ in default `NULL` placement and syntax support. For multi-copy outputs from `ALL`, `ORDER BY` also creates no separate identity among identical copies.

### 13.2. Use parentheses when combining multiple operations

When chaining multiple set operators in one query, DBMSs apply their own associativity and precedence rules. In PostgreSQL, `INTERSECT` has higher precedence than `UNION` and `EXCEPT`; `UNION` and `EXCEPT` associate left-to-right unless parenthesized.

So readers never have to memorize precedence, use explicit parentheses:

```sql
-- Structural example: (A UNION B) then subtract C
(
    SELECT code, shade FROM left_rows
    UNION
    SELECT code, shade FROM right_rows
)
EXCEPT
SELECT code, shade
FROM left_rows
WHERE code = 'A';
```

Especially when using `ALL`, changing operator order can alter **occurrence counts**, not just which patterns are selected. Before writing complex reconciliation queries, specify which operation applies to which intermediate dataset at each step.

### 13.3. Do not rely on ORDER BY inside individual branches

If you only need the **final result** sorted, place `ORDER BY` after the entire set operation:

```sql
SELECT code, shade FROM left_rows
UNION
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

Sorting each source separately does not guarantee that order survives `UNION` or `INTERSECT`. When a branch needs `ORDER BY` paired with `LIMIT` prior to the set operation, wrap that branch in parentheses/subquery syntax suited to your DBMS and recognize that the **input set is being limited upfront**.

## 14. Practical data reconciliation: choose DISTINCT or ALL?

Suppose a system ingests result tables from two feeds. A tester asks: “Do both sources have the same item codes?” There are two interpretations:

### 14.1. Reconciling distinct record patterns

If you only need to know whether each **value pattern** appears in source A and source B, regardless of repetition count:

```sql
-- Patterns exclusive to left:
SELECT code, shade FROM left_rows
EXCEPT
SELECT code, shade FROM right_rows;

-- Patterns exclusive to right:
SELECT code, shade FROM right_rows
EXCEPT
SELECT code, shade FROM left_rows;
```

With the sample data:

- Left only: `('C', NULL)`, `('L', 'only')`.
- Right only: `('A', 'green')`, `('B', NULL)`, `('R', 'only')`.

Patterns `('A', 'red')`, `('A', NULL)`, `(NULL, 'red')`, `(NULL, NULL)`, and `('B', 'blue')` appear in **both sources**, even though copy counts differ.

### 14.2. Reconciling occurrence counts

If the requirement is that both sources have **identical data including duplicate counts**, checking default `EXCEPT` alone is insufficient. For example, left has two `('A', 'red')` rows while right has only one. Both sources contain that pattern, so default `EXCEPT` **reports no discrepancy**; `EXCEPT ALL` reveals **one excess copy** on the left.

In PostgreSQL, one reconciliation approach checks both directions:

```sql
-- Excess copies in left source:
SELECT code, shade FROM left_rows
EXCEPT ALL
SELECT code, shade FROM right_rows;

-- Excess copies in right source:
SELECT code, shade FROM right_rows
EXCEPT ALL
SELECT code, shade FROM left_rows;
```

To conclude two sources **match completely as row multisets**, both `EXCEPT ALL` results must be empty. This is stronger than merely comparing two `DISTINCT` lists.

### 14.3. Checking frequencies when the DBMS lacks EXCEPT ALL

If `EXCEPT ALL` is unavailable, build frequency summary tables by reconciliation key. In PostgreSQL:

```sql
WITH left_counts AS (
    SELECT code, shade, COUNT(*) AS n_left
    FROM left_rows
    GROUP BY code, shade
),
right_counts AS (
    SELECT code, shade, COUNT(*) AS n_right
    FROM right_rows
    GROUP BY code, shade
)
SELECT
    l.code AS left_code,
    l.shade AS left_shade,
    r.code AS right_code,
    r.shade AS right_shade,
    COALESCE(l.n_left, 0) AS count_left,
    COALESCE(r.n_right, 0) AS count_right
FROM left_counts AS l
FULL OUTER JOIN right_counts AS r
    ON l.code IS NOT DISTINCT FROM r.code
   AND l.shade IS NOT DISTINCT FROM r.shade
WHERE l.n_left IS DISTINCT FROM r.n_right
ORDER BY
    COALESCE(l.code, r.code) NULLS LAST,
    COALESCE(l.shade, r.shade) NULLS LAST;
```

This query performs **three steps**:

1. `GROUP BY` on each source to count copies of every row pattern, including patterns with `NULL`.
2. `FULL OUTER JOIN` the two count tables using **NULL-safe** matching on each column.
3. Keep only patterns whose copy counts differ, treating missing sides as 0 via `COALESCE`.

The example uses PostgreSQL's `IS NOT DISTINCT FROM`/`IS DISTINCT FROM`; when porting to another DBMS, substitute its supported null-safe comparison syntax or an equivalent approach. You cannot simply join on `l.code = r.code AND l.shade = r.shade` if patterns with `NULL` must match properly.

**Presentation note:** for a pattern where `code` or `shade` is genuinely `NULL`, both `left_code` and `right_code` in the output can show `NULL` even when rows exist on both sides. Therefore read **`count_left` and `count_right`** to see how many records exist on each side, rather than guessing match status solely from `NULL` cells.

### 14.4. Choosing granularity and comparison columns

In practice, answer these before reconciling:

- Does each row represent a **transaction, product, invoice line, or customer**?
- Which columns form the **business key** identifying a pattern?
- Does `NULL` mean **unknown**, **not applicable**, or an input error?
- Do you need to match **unique patterns** or **occurrence counts**?
- Must types, whitespace, letter casing, timezones, or currency units be normalized before comparing?
- Are there metadata columns like ingestion timestamps or internal IDs that **should not** enter the comparison?

Technical reconciliation is more than picking an SQL keyword. If two sources use different normalization rules, the same transaction can appear different; conversely, over-normalizing can falsely merge genuinely different transactions.

## 15. Differences across SQL dialects

The principle of **treating matching rows as not distinct when deduplicating or computing intersections/differences** is central to SQL set operations. However, operator support and `ALL` variants vary across DBMSs and versions.

| DBMS | `UNION` / `UNION ALL` | `INTERSECT` / `EXCEPT` | `INTERSECT ALL`, `EXCEPT ALL` variants |
|---|---|---|---|
| PostgreSQL | Supported | Supported | Supported |
| SQL Server | Supported | Supports `INTERSECT`, `EXCEPT` | No `ALL` syntax for these two in standard versions |
| SQLite | Supported | Supported | No corresponding `ALL` variants in standard compound `SELECT` syntax |
| MySQL | Supported | Version-dependent; recent MySQL 8.0 releases added support | Verify exact version and documentation |
| Oracle Database | Supported | Has `INTERSECT` and difference `MINUS` in many versions; additional names may be added | Verify version; do not assume uniformity |

Some systems use **`MINUS`** instead of or alongside `EXCEPT`. Beyond syntax, also watch:

- **Text comparison and collation:** systems may use different rules for case, diacritics, trailing spaces, or Unicode characters.
- **Data types:** corresponding positions across both queries must be compatible; `NULL` does not fix two incompatible column types.
- **Empty strings:** Oracle has specific behavior treating empty strings as `NULL` in many character contexts; PostgreSQL distinguishes `''` from `NULL`.
- **Output formatting and ordering:** systems differ on `NULLS FIRST`/`NULLS LAST` syntax and default `NULL` placement; sort order **never determines** whether a row counts as a duplicate in a set.
- **`ALL` variants:** distinguish deduplicating operators from multiplicity-counting operators. Never emulate `INTERSECT ALL`/`EXCEPT ALL` using default `INTERSECT`/`EXCEPT`.

If a statement fails as unsupported, check documentation for the **exact DBMS and version** before switching algorithms. When reconciling rows with `NULL`, make sure any alternative preserves **NULL-safe matching** semantics.

## 16. Common mistakes

### Mistake 1 — “NULL does not equal NULL, so UNION must keep two NULL rows”

False. `UNION` deduplicates using **not distinct** row semantics; two rows with `NULL` at matching positions are treated as duplicates. `NULL = NULL` does not evaluate to `TRUE` in ordinary predicates, which is a different context.

### Mistake 2 — “INTERSECT cannot return rows containing NULL”

False. If both inputs contain the same `('A', NULL)` or `(NULL, NULL)` pattern, `INTERSECT` returns that pattern.

### Mistake 3 — “EXCEPT ignores rows with NULL”

False. `EXCEPT` evaluates rows containing `NULL` when computing the difference. A row with `NULL` is excluded if the right side has an indistinct row; otherwise it remains in the output.

### Mistake 4 — “UNION ALL must also collapse NULLs since they are duplicates”

False. `UNION ALL` **skips the deduplication step entirely**, regardless of whether rows contain `NULL`.

### Mistake 5 — “INTERSECT ALL is identical to INTERSECT, just ordered differently”

False. `INTERSECT ALL` keeps each pattern **as many times as the smaller frequency across both sides**, so it can return multiple identical copies. Default `INTERSECT` returns at most one copy of each shared pattern.

### Mistake 6 — “EXCEPT ALL also deletes the whole pattern if it appears on the right”

False. `EXCEPT ALL` **subtracts occurrence counts**, so excess copies on the left remain.

### Mistake 7 — “JOIN with = is just another way to write INTERSECT”

False in two ways: `JOIN ... ON l.a = r.a` fails to match corresponding `NULL` pairs, and `JOIN` can multiply rows across matching pairs. Default `INTERSECT` matches patterns null-safely and deduplicates.

### Mistake 8 — “NOT EXISTS with = is always equivalent to EXCEPT”

Not true when `NULL`s exist. `NOT EXISTS` tests rows satisfying a correlated condition, and `=` with `NULL` yields `UNKNOWN`. To emulate `EXCEPT`, use not-distinct predicates and appropriate deduplication.

### Mistake 9 — “Adding an ID to SELECT does not affect the result set”

False. Set operations compare **all selected columns**. If both sides have different IDs, rows identical on business columns cease to be treated as duplicates.

### Mistake 10 — “GROUP BY groups NULL, so COUNT(DISTINCT col) must count one NULL”

Not necessarily. `SELECT DISTINCT col` can display a `NULL` row; `COUNT(DISTINCT col)` under standard aggregate semantics counts only **non-`NULL`** values. Separate row deduplication from how aggregate counts treat missing values.

### Mistake 11 — “COALESCE(NULL, 0) is safe in every reconciliation”

No. Replacing `NULL` with `0` erases the distinction between **unknown** and **actual zero**; if real zeros exist in the source, rows can be falsely merged.

### Mistake 12 — “Omitting ORDER BY means the set will be sorted by the first column”

No. Set operations provide no ordering guarantee; the DBMS may choose various execution strategies. Add `ORDER BY` at the end of the query whenever stable ordering is required.

## 17. Self-practice exercises

Use the `left_rows` and `right_rows` tables from Section 3. **Predict the result before executing.**

### Exercise 1 — Two NULLs in UNION

```sql
SELECT CAST(NULL AS INTEGER) AS x
UNION
SELECT CAST(NULL AS INTEGER);
```

**Answer:** **one** `NULL` row. Explain why this does not contradict `NULL = NULL` returning `UNKNOWN`.

### Exercise 2 — UNION ALL

```sql
SELECT CAST(NULL AS INTEGER) AS x
UNION ALL
SELECT CAST(NULL AS INTEGER);
```

**Answer:** **two** rows, both `NULL`, because `ALL` does not deduplicate.

### Exercise 3 — Intersection with NULL

```sql
SELECT code, shade FROM left_rows
INTERSECT
SELECT code, shade FROM right_rows
ORDER BY code NULLS LAST, shade NULLS LAST;
```

**Answer:** **5 patterns**: `('A','red')`, `('A',NULL)`, `('B','blue')`, `(NULL,'red')`, `(NULL,NULL)`.

### Exercise 4 — Two-way set differences

```sql
SELECT code, shade FROM left_rows
EXCEPT
SELECT code, shade FROM right_rows;
```

```sql
SELECT code, shade FROM right_rows
EXCEPT
SELECT code, shade FROM left_rows;
```

**Answer:** left minus right yields **2** patterns `('C',NULL)`, `('L','only')`; right minus left yields **3** patterns `('A','green')`, `('B',NULL)`, `('R','only')`.

### Exercise 5 — INTERSECT ALL and EXCEPT ALL

Without running yet, based on copy counts of `('A', NULL)` and `(NULL, 'red')`:

1. How many copies of these two patterns does `INTERSECT ALL` return?
2. How many remain in left minus right `EXCEPT ALL`?

**Answer:** `('A',NULL)` has 2 on the left and 2 on the right → `INTERSECT ALL` keeps **2**, `EXCEPT ALL` leaves **0**. `(NULL,'red')` has 2 on the left and 1 on the right → `INTERSECT ALL` keeps **1**, `EXCEPT ALL` leaves **1**.

### Exercise 6 — Where does replacing INTERSECT with INNER JOIN go wrong?

```sql
SELECT DISTINCT l.code, l.shade
FROM left_rows AS l
JOIN right_rows AS r
  ON l.code = r.code
 AND l.shade = r.shade;
```

**Answer:** returns only **2 patterns** `('A','red')` and `('B','blue')`. Fix it using `IS NOT DISTINCT FROM` on **both columns** to get all **5 shared patterns** like default `INTERSECT`.

### Exercise 7 — NOT EXISTS with and without NULL-safe comparison

Run both queries:

```sql
-- A: standard equality comparison.
SELECT DISTINCT l.code, l.shade
FROM left_rows AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM right_rows AS r
    WHERE r.code = l.code
      AND r.shade = l.shade
);

-- B: NULL-safe comparison.
SELECT DISTINCT l.code, l.shade
FROM left_rows AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM right_rows AS r
    WHERE r.code IS NOT DISTINCT FROM l.code
      AND r.shade IS NOT DISTINCT FROM l.shade
);
```

**Answer:** A yields **5 patterns** because patterns containing `NULL` fail to match via `=`; B yields **2 patterns** and matches default `EXCEPT` across both columns.

### Exercise 8 — Effect of adding row_id

```sql
SELECT row_id, code, shade FROM left_rows
INTERSECT
SELECT row_id, code, shade FROM right_rows;
```

**Answer:** **0 rows**, because the ID ranges of the two tables do not overlap. Why must `row_id` be omitted from comparison columns when comparing solely on `(code, shade)`?

### Exercise 9 — COUNT(DISTINCT) and SELECT DISTINCT

```sql
SELECT COUNT(DISTINCT code) FROM left_rows;

SELECT DISTINCT code
FROM left_rows
ORDER BY code NULLS LAST;
```

**Answer:** the first returns **4** (`A, B, C, L`); the second returns **5 rows** (`A, B, C, L, NULL`). Explain why `COUNT(DISTINCT code)` excludes `NULL`.

### Exercise 10 — Practical reconciliation scenario

Source A has two copies of `('A','red')`, source B has one copy of `('A','red')`; all other patterns match identically. Requirements:

1. Check whether **both sources have the same distinct pattern set**.
2. Check whether **both sources have the same copy count for each pattern**.

**Guided answer:** requirement 1 can use two-way `EXCEPT`; both results are empty in this scenario. Requirement 2 needs two-way `EXCEPT ALL` or a frequency count table; it will reveal A has **one** excess `('A','red')`. Explain why default `UNION`/`INTERSECT` cannot detect copy-count discrepancies.

## 18. Quick reference table

| Scenario | Behavior to remember |
|---|---|
| `NULL = NULL` in `WHERE` | `UNKNOWN`, not `TRUE` |
| Two `(NULL, NULL)` rows in `UNION` | Treated as duplicates; keeps one copy |
| Two `('A', NULL)` rows on both sides of `INTERSECT` | Treated as same pattern; appears in intersection |
| `('A', NULL)` on both left and right in `EXCEPT` | Removed from left result |
| `('A', NULL)` vs. `(NULL, 'A')` | Two distinct patterns |
| `UNION ALL` | Does not deduplicate |
| `INTERSECT ALL` | Keeps min(left count, right count) |
| `EXCEPT ALL` | Keeps max(left count − right count, 0) |
| `SELECT DISTINCT` / `GROUP BY` | Patterns with `NULL` at matching positions are grouped or deduplicated |
| `COUNT(DISTINCT col)` | Does not count `NULL` among counted values |
| `JOIN ON a = b` when both are `NULL` | Does not match because condition is `UNKNOWN` |
| `a IS NOT DISTINCT FROM b` | NULL-safe comparison syntax when supported by the DBMS |
| `ORDER BY ... NULLS LAST` | Affects display order only |
| `EXCEPT` on business columns | Does not automatically compare by IDs omitted from `SELECT` |

## Conclusion

In SQL, separate **ordinary logical comparisons** from **row comparisons used to evaluate set operations**:

- `NULL = NULL` does not yield `TRUE` in `WHERE` and `JOIN ... ON`; it yields `UNKNOWN`.
- When identifying duplicate rows in `UNION`, taking overlaps with `INTERSECT`, or subtracting with `EXCEPT`, **two positions that are both `NULL` are treated as not distinct**. This rule evaluates **all selected columns**.
- Default forms operate on **distinct patterns**; supported `ALL` forms account for **occurrence counts**.
- `JOIN` or `NOT EXISTS` is equivalent to set operations only under specific conditions; emulating row matching with `NULL` requires **NULL-safe comparisons** and appropriate duplicate handling.
- When reconciling data, decide whether to **compare patterns or copy counts**, select the exact business columns, and never conflate SQL `NULL` with the string `'NULL'` or `0`.

If you remember a single principle, remember: **“`NULL` does not equal `NULL` under ordinary `=`, yet two rows with `NULL` at the same positions can still be the same row pattern in `UNION`, `INTERSECT`, and `EXCEPT`.”** Distinguishing these two contexts is essential for writing accurate set queries, especially when real-world data contains unknown fields.
