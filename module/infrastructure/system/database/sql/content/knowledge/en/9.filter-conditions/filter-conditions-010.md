# Avoiding Contradictory, Redundant, and Mis-Prioritized Conditions in SQL

Filter conditions decide **which rows are retained** in query output or **which rows are affected** by an update or delete statement. A small mistake in `WHERE`, such as missing parentheses when combining `AND` with `OR`, can cause a query to return customers from another organization; meanwhile, a self-contradictory condition can return **0 rows** even when data exists. Redundant conditions usually make SQL harder to read, obscure intent, and occasionally affect query optimization.

This lesson focuses on three categories of mistakes:

1. **Contradiction:** conditions that can never be simultaneously true for any row.
2. **Redundancy:** a condition already implied by another condition, so removing it preserves meaning in the proper context.
3. **Wrong precedence:** `AND`, `OR`, and `NOT` combined differently than intended due to missing parentheses or incorrect negation.

To understand and fix these three classes of errors, you also need SQL's three-valued logic with `NULL`, range conditions, `IN`/`NOT IN`, the impact of `JOIN`, and how to verify business requirements. Examples run on **PostgreSQL** except where marked as illustrative syntax; `AND`/`OR`/`NOT` logical handling is fundamentally common across relational DBMSs.

## 1. A filter condition is a logical expression

A condition in `WHERE` can contain:

- Comparisons: `=`, `<>`, `<`, `<=`, `>`, `>=`;
- Set checks: `IN (...)`, `NOT IN (...)`;
- Range checks: `BETWEEN ... AND ...`;
- String pattern checks: `LIKE`, `ILIKE` (PostgreSQL), DBMS-specific regular expressions;
- Missing-value checks: `IS NULL`, `IS NOT NULL`;
- Related-row existence checks: `EXISTS (...)`, `NOT EXISTS (...)`;
- Logical operators joining conditions: `AND`, `OR`, `NOT`.

Example:

~~~sql
SELECT id, trang_thai, tong_tien
FROM don_hang_loc
WHERE tong_tien >= 100000
  AND trang_thai = 'DA_THANH_TOAN';
~~~

A row is returned only when **both** conditions hold. However, when `NULL` is involved, a SQL expression can also take the state **`UNKNOWN`**, not merely `TRUE`/`FALSE`. In `WHERE`, only rows whose final result is `TRUE` are kept; `FALSE` and `UNKNOWN` are both discarded.

Reading SQL accurately means not just glancing at individual comparisons, but understanding the **complete logical expression** and missing-value cases.

## 2. Running illustrative dataset

Suppose a sales application serves multiple organizations. Each order has `to_chuc_id`, status, total amount, creation timestamp, sales channel, and a soft-delete flag.

The example below creates a temporary table in one PostgreSQL session; if you open a new session, recreate the table and data.

~~~sql
CREATE TEMP TABLE don_hang_loc (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL,
    to_chuc_id INTEGER NOT NULL,
    trang_thai TEXT,
    tong_tien NUMERIC(12, 2) NOT NULL CHECK (tong_tien >= 0),
    thoi_diem_tao TIMESTAMPTZ NOT NULL,
    kenh_ban TEXT NOT NULL,
    da_xoa BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO don_hang_loc
    (id, khach_hang_id, to_chuc_id, trang_thai,
     tong_tien, thoi_diem_tao, kenh_ban, da_xoa)
VALUES
    (101, 1, 10, 'MOI',          80000, '2026-10-01 09:00:00+07', 'WEB', FALSE),
    (102, 1, 10, 'DA_THANH_TOAN',220000, '2026-10-03 10:00:00+07', 'APP', FALSE),
    (103, 2, 10, 'DA_HUY',      150000, '2026-10-05 08:00:00+07', 'WEB', FALSE),
    (104, 3, 10, NULL,          300000, '2026-10-07 14:00:00+07', 'APP', FALSE),
    (105, 4, 20, 'DA_THANH_TOAN',250000, '2026-10-08 11:00:00+07', 'WEB', FALSE),
    (106, 5, 20, 'MOI',          30000, '2026-10-09 16:00:00+07', 'APP', FALSE),
    (107, 6, 10, 'DA_THANH_TOAN',110000, '2026-10-12 09:30:00+07', 'WEB', TRUE),
    (108, 7, 10, 'MOI',         450000, '2026-11-01 00:00:00+07', 'WEB', FALSE);
~~~

For convenience, key columns are summarized below:

| id | to_chuc_id | trang_thai | tong_tien | da_xoa |
| ---: | ---: | --- | ---: | --- |
| 101 | 10 | `MOI` | 80,000 | `FALSE` |
| 102 | 10 | `DA_THANH_TOAN` | 220,000 | `FALSE` |
| 103 | 10 | `DA_HUY` | 150,000 | `FALSE` |
| 104 | 10 | `NULL` | 300,000 | `FALSE` |
| 105 | 20 | `DA_THANH_TOAN` | 250,000 | `FALSE` |
| 106 | 20 | `MOI` | 30,000 | `FALSE` |
| 107 | 10 | `DA_THANH_TOAN` | 110,000 | `TRUE` |
| 108 | 10 | `MOI` | 450,000 | `FALSE` |

The flag `da_xoa = TRUE` indicates a soft-deleted order kept for history. Row 104 intentionally has status `NULL` to illustrate how SQL handles unknown data. This is practice data; production systems typically add appropriate constraints and business rules.

## 3. Precedence order: NOT, AND, OR

When logical operators appear in the same expression without parentheses, **`NOT` has higher precedence than `AND`, and `AND` has higher precedence than `OR`** in standard SQL:

| Precedence | Operator | Meaning |
| --- | --- | --- |
| Highest among the three | `NOT` | Negates a condition |
| Next | `AND` | Both conditions must hold simultaneously |
| Lowest | `OR` | Only one condition needs to hold |

Parentheses `(...)` clarify condition grouping and can change how an expression is interpreted.

### 3.1. An OR bug leaks out-of-scope data

Suppose the requirement is: **"Retrieve only orders for organization 10, not soft-deleted, with status MOI or DA_THANH_TOAN."**

An easy-to-write wrong query:

~~~sql
SELECT id, to_chuc_id, trang_thai
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND trang_thai = 'MOI'
  OR trang_thai = 'DA_THANH_TOAN';
~~~

SQL interprets this equivalently to:

~~~sql
WHERE (to_chuc_id = 10 AND trang_thai = 'MOI')
   OR trang_thai = 'DA_THANH_TOAN'
~~~

On the sample data, the query returns IDs `101`, `102`, `105`, `107`, `108`. Notably:

- `105` belongs to **organization 20** yet slips through via the `trang_thai = 'DA_THANH_TOAN'` branch;
- `107` is **soft-deleted**, because the query also omitted the `da_xoa` check.

In multi-tenant applications, misplacing parentheses can cause **data leaks across access boundaries**. Do not rely on intuition when reading SQL: write conditions grouped cleanly by business scope.

The right query:

~~~sql
SELECT id, to_chuc_id, trang_thai
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND (
      trang_thai = 'MOI'
      OR trang_thai = 'DA_THANH_TOAN'
  )
ORDER BY id;
~~~

The correct output for the requirement is `101`, `102`, `108`. This can be written more concisely with `IN`:

~~~sql
SELECT id, trang_thai
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND trang_thai IN ('MOI', 'DA_THANH_TOAN')
ORDER BY id;
~~~

Both correct queries produce the same result set on this dataset. Using `IN` when checking multiple values of **the same column** is usually easier to read than repeated `OR` clauses.

### 3.2. Parentheses must reflect the exact intent

Compare:

~~~sql
-- Meaning A: organization 10, and (new or paid orders).
WHERE to_chuc_id = 10
  AND (trang_thai = 'MOI' OR trang_thai = 'DA_THANH_TOAN')
~~~

with:

~~~sql
-- Meaning B: (new orders in organization 10) or
-- (all paid orders, regardless of organization).
WHERE (to_chuc_id = 10 AND trang_thai = 'MOI')
   OR trang_thai = 'DA_THANH_TOAN'
~~~

Both expressions share the exact same keywords and values, yet **differ completely in the scope of rows retained**. Parentheses are part of the meaning, not mere decoration.

### 3.3. Does NOT negate a group or one condition?

~~~sql
-- Not in MOI status, and belonging to organization 10.
WHERE to_chuc_id = 10
  AND NOT (trang_thai = 'MOI')
~~~

differs from:

~~~sql
-- Negates the entire combination of conditions inside parentheses.
WHERE NOT (to_chuc_id = 10 AND trang_thai = 'MOI')
~~~

In the second clause, rows **not belonging to organization 10** can be retained. When combining `NOT` with multiple conditions, wrap parentheses tightly around **the exact part to negate**.

## 4. Contradictory conditions: no row can ever satisfy them

Two or more conditions are **contradictory** if no valid value can make their `AND` expression evaluate to `TRUE`.

Example:

~~~sql
SELECT *
FROM don_hang_loc
WHERE trang_thai = 'MOI'
  AND trang_thai = 'DA_THANH_TOAN';
~~~

A single `trang_thai` value cannot simultaneously equal two distinct strings. Rows with `trang_thai = NULL` do not match either, because comparisons with `NULL` produce `UNKNOWN`. This query always returns **0 rows** under standard semantics, regardless of table data.

### 4.1. Common contradiction patterns

| Condition | Why can no value satisfy it? | Potentially right phrasing if intent is... |
| --- | --- | --- |
| `id = 101 AND id = 102` | One ID cannot equal two different numbers | Pick either ID: `id IN (101, 102)` |
| `tong_tien >= 200000 AND tong_tien < 100000` | Lower bound exceeds upper bound | Fix the range bounds to match the requirement |
| `tong_tien > 100000 AND tong_tien <= 100000` | Both bounds exclude each other at the same point | Choose `>=`, `>`, `<=`, `<` properly |
| `trang_thai = 'MOI' AND trang_thai <> 'MOI'` | One value cannot both equal and differ from the same string | Decide whether an affirmative or negative filter is wanted |
| `id IS NULL AND id IS NOT NULL` | No value is simultaneously missing and present | Keep only one condition |
| `trang_thai IN ('MOI') AND trang_thai IN ('DA_HUY')` | Two disjoint value sets | Use the intended set, or `OR` if selecting both |

An example prone to bugs when building dynamic filters:

~~~sql
-- Default search part requires status MOI.
-- An extra filter forces status DA_HUY.
WHERE trang_thai = 'MOI'
  AND trang_thai = 'DA_HUY'
~~~

If the true requirement is "status MOI **or** DA_HUY", you need:

~~~sql
WHERE trang_thai IN ('MOI', 'DA_HUY')
~~~

However, **do not automatically replace every `AND` between two statuses with `OR`**. The business may want to detect an impossible filter setup and warn the user about conflicting options; the choice must follow the requirement's intent.

### 4.2. Single-row contradiction vs. multi-row requirement

Consider the question: "Find customers **who have had a MOI order and also have had a DA_THANH_TOAN order**." That is completely possible because **each status lives on a different order**.

Wrong if written on **a single row**:

~~~sql
SELECT khach_hang_id
FROM don_hang_loc
WHERE trang_thai = 'MOI'
  AND trang_thai = 'DA_THANH_TOAN';
~~~

A correct way is checking two related row sets:

~~~sql
SELECT DISTINCT d1.khach_hang_id
FROM don_hang_loc AS d1
WHERE EXISTS (
    SELECT 1
    FROM don_hang_loc AS d_moi
    WHERE d_moi.khach_hang_id = d1.khach_hang_id
      AND d_moi.trang_thai = 'MOI'
)
AND EXISTS (
    SELECT 1
    FROM don_hang_loc AS d_paid
    WHERE d_paid.khach_hang_id = d1.khach_hang_id
      AND d_paid.trang_thai = 'DA_THANH_TOAN'
)
ORDER BY d1.khach_hang_id;
~~~

In the sample data, customer `1` has a MOI order (101) and a DA_THANH_TOAN order (102). Here, the two `EXISTS` clauses can be satisfied by **two different rows**, so there is no contradiction. This query illustrates history across the whole table; if business rules scope by organization or exclude soft-deleted orders, apply that scope inside each appropriate branch.

**Rule:** when two states cannot coexist on **a single row**, verify whether the business wants **one row**, **multiple rows of the same entity**, or **current state vs. history**.

### 4.3. "No results" does not always mean a contradiction

`WHERE tong_tien > 1000000000` may return 0 rows because **current data** lacks amounts that large, even though the condition is logically satisfiable in the future. By contrast, `WHERE tong_tien > 200000 AND tong_tien < 100000` is **mathematically impossible** for a numeric value.

Therefore, distinguish:

- **Logically unsatisfiable:** the expression can never evaluate to `TRUE`.
- **No match in current data:** the expression can be true, yet no row in the table currently meets it.
- **Filtered out by `NULL`:** the expression yields `UNKNOWN`, so `WHERE` drops the row.
- **Filtered at another stage:** `JOIN`, `HAVING`, pagination, or access-control rules alter the result set.

Never assume a SQL query is contradictory merely because a test run returned 0 rows.

## 5. Redundant conditions: repeating meaning without extra filtering

A **redundant** condition can be removed without changing the selected row set under the given context and evaluation rules. Removing redundancy makes SQL clearer; however, not every seemingly repetitive expression is safe to delete, especially when `NULL`, type casting, collation, or functions with side effects are involved.

### 5.1. A stronger condition already implies a weaker one

~~~sql
WHERE tong_tien >= 100000
  AND tong_tien >= 200000
~~~

For a numeric column, if `tong_tien >= 200000` is true then `tong_tien >= 100000` is also true. Hence the expression is equivalent to:

~~~sql
WHERE tong_tien >= 200000
~~~

Similarly:

~~~sql
-- Two conditions:
WHERE tong_tien < 500000
   OR tong_tien < 800000
~~~

under normal numeric comparison keeps the same rows as:

~~~sql
WHERE tong_tien < 800000
~~~

The `< 500000` branch adds no rows to the `OR` beyond `< 800000`.

### 5.2. Equality already implies set membership

~~~sql
WHERE trang_thai = 'MOI'
  AND trang_thai IN ('MOI', 'DA_THANH_TOAN')
~~~

If a row has `trang_thai = 'MOI'`, it is already in the `IN` set. The expression retains the same rows in `WHERE` as:

~~~sql
WHERE trang_thai = 'MOI'
~~~

Conversely, with `OR`:

~~~sql
WHERE trang_thai = 'MOI'
   OR trang_thai IN ('MOI', 'DA_THANH_TOAN')
~~~

`= 'MOI'` is subsumed by `IN`, making the first `OR` branch redundant.

### 5.3. IS NOT NULL is often implied by comparison predicates

~~~sql
WHERE tong_tien IS NOT NULL
  AND tong_tien > 0
~~~

In `WHERE`, `tong_tien > 0` evaluates to `TRUE` only when `tong_tien` is non-`NULL`. You can therefore write:

~~~sql
WHERE tong_tien > 0
~~~

This simplification applies to **the row set filtered by `WHERE`**. Do not generalize that "every expression with `NULL` behaves the same" in all contexts; `NULL` can alter outcomes when fed into `NOT`, `OR`, assignments, `CHECK` constraints, or calculations.

### 5.4. Conditions that look redundant but are not

| Condition | Can one side be dropped? | Reason |
| --- | --- | --- |
| `tong_tien >= 100000 AND tong_tien <= 300000` | **No** | Both sides form a range with lower and upper bounds. |
| `to_chuc_id = 10 AND da_xoa = FALSE` | **No** | Each side filters a different attribute. |
| `trang_thai = 'MOI' OR trang_thai = 'DA_THANH_TOAN'` | **No** | Both sides cover different value sets. |
| `trang_thai <> 'DA_HUY' OR trang_thai IS NULL` | **No** | The second side preserves `NULL` dropped by `<>` in `WHERE`. |
| `tong_tien > 100000 AND tong_tien < 300000` | **No** | Both bounds are necessary. |
| `thoi_diem_tao >= moc_a AND thoi_diem_tao < moc_b` | **No** | Both bounds define a half-open time range. |

### 5.5. Simplify by logic, not by coincidental data

Suppose in current data every order for organization 10 has `da_xoa = FALSE`. That **does not mean**:

~~~sql
WHERE to_chuc_id = 10 AND da_xoa = FALSE
~~~

can be permanently simplified to `WHERE to_chuc_id = 10`. Tomorrow an order might be soft-deleted. Drop a clause only if a **true invariant** is guaranteed by the data model, constraints, or business rules—not merely from observing sample rows.

Likewise, two conditions that coincide under **assumptions outside the DB** may diverge on dirty data or during migrations. Verify the guarantee source before simplifying.

## 6. Three-valued logic: TRUE, FALSE, and UNKNOWN

SQL uses three-valued logic in ordinary conditional expressions:

- `TRUE`: condition holds;
- `FALSE`: condition fails;
- `UNKNOWN`: truth cannot be determined, typically when comparing with `NULL`.

Example:

~~~sql
SELECT
    NULL = 'MOI' AS so_sanh_bang,
    NULL <> 'MOI' AS so_sanh_khac,
    NULL IS NULL AS kiem_tra_null;
~~~

Both `=` and `<>` return `UNKNOWN` (usually displayed as `NULL`), while `NULL IS NULL` returns `TRUE`.

### 6.1. Truth table for AND and OR

Notation `T = TRUE`, `F = FALSE`, `U = UNKNOWN`:

| A | B | A AND B | A OR B |
| --- | --- | --- | --- |
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

`NOT TRUE = FALSE`, `NOT FALSE = TRUE`, and **`NOT UNKNOWN = UNKNOWN`**. Thus negating a comparison involving `NULL` does not turn it into `TRUE`.

### 6.2. NOT does not mean "include unknown values"

Retrieve non-soft-deleted orders in organization 10 with status other than `DA_HUY`:

~~~sql
SELECT id, trang_thai
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND trang_thai <> 'DA_HUY'
ORDER BY id;
~~~

Result: `101`, `102`, `108`. Row `104` has `trang_thai = NULL` and is excluded, because `NULL <> 'DA_HUY'` is `UNKNOWN`.

If the business says **"allow orders with unknown status too, only exclude DA_HUY"**, write it explicitly:

~~~sql
SELECT id, trang_thai
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND (
      trang_thai <> 'DA_HUY'
      OR trang_thai IS NULL
  )
ORDER BY id;
~~~

Now the result includes `101`, `102`, `104`, `108`.

PostgreSQL also provides a null-safe comparison:

~~~sql
SELECT id, trang_thai
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND trang_thai IS DISTINCT FROM 'DA_HUY'
ORDER BY id;
~~~

`IS DISTINCT FROM` yields `TRUE`/`FALSE` under the rule that two `NULL`s are not distinct, and **`NULL` is distinct from any non-`NULL` value**. It cleanly expresses the intent to include missing statuses when filtering "different from DA_HUY." Support and syntax for null-safe comparison can differ across DBMSs.

### 6.3. Negation and De Morgan's Laws

For standard SQL logical expressions, De Morgan's transformations remain valid under three-valued logic:

~~~sql
NOT (A OR B)  -- equivalent to: (NOT A) AND (NOT B)
NOT (A AND B) -- equivalent to: (NOT A) OR (NOT B)
~~~

Example:

~~~sql
WHERE NOT (
    trang_thai = 'MOI'
    OR trang_thai = 'DA_HUY'
)
~~~

is logically equivalent to:

~~~sql
WHERE trang_thai <> 'MOI'
  AND trang_thai <> 'DA_HUY'
~~~

**Both exclude `NULL` rows** from `WHERE`, because comparisons yield `UNKNOWN`. Do not attach "other statuses including unknown" implicitly to negation; if `NULL` should stay, add `IS NULL` or an appropriate comparison explicitly.

## 7. NOT IN and the NULL trap

`IN` conveniently condenses multiple `OR` conditions on the same expression:

~~~sql
WHERE trang_thai IN ('MOI', 'DA_THANH_TOAN')
~~~

Yet `NOT IN` carries a major trap when **the list or subquery result contains `NULL`**.

~~~sql
-- Intended to get orders with status other than MOI and DA_HUY:
SELECT id, trang_thai
FROM don_hang_loc
WHERE trang_thai NOT IN ('MOI', 'DA_HUY', NULL);
~~~

For any status other than `MOI`/`DA_HUY`, comparing against `NULL` yields `UNKNOWN`. Because `NOT IN` logically negates set membership, the query above **returns no rows** on the sample data. For `MOI` or `DA_HUY`, `NOT IN` is `FALSE`; for all other statuses, it is `UNKNOWN`.

### 7.1. NOT IN (subquery) can be neutralized by a single NULL

Suppose there is a blocklist of customers where one row lacks a customer ID:

~~~sql
CREATE TEMP TABLE khach_bi_chan (
    khach_hang_id INTEGER
);

INSERT INTO khach_bi_chan (khach_hang_id)
VALUES (2), (NULL);

SELECT id, khach_hang_id
FROM don_hang_loc
WHERE khach_hang_id NOT IN (
    SELECT khach_hang_id
    FROM khach_bi_chan
);
~~~

The result has **zero rows**, even though only customer `2` is listed with an explicit ID. The `NULL` in the subquery turns `NOT IN` for every non-`2` ID into `UNKNOWN`.

If the requirement is "no blocked row matches the customer ID", `NOT EXISTS` is usually more accurate and predictable:

~~~sql
SELECT d.id, d.khach_hang_id
FROM don_hang_loc AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM khach_bi_chan AS b
    WHERE b.khach_hang_id = d.khach_hang_id
)
ORDER BY d.id;
~~~

This query returns orders for customers **other than 2**, unaffected by the `NULL` row in `khach_bi_chan`. When the outer key can be `NULL`, define the exact intent: `NOT EXISTS` depends on the row-matching condition, whereas `NOT IN` uses three-valued logic. The two are **not automatically equivalent** in every scenario.

If you still use `NOT IN`, ensure the subquery cannot produce `NULL` via schema design (`NOT NULL`) or explicit filtering, and handle `NULL` on the outer column explicitly. Never use `COALESCE` with a dummy value arbitrarily, as it can collide with valid data.

## 8. Range conditions: BETWEEN, closed bounds, and open bounds

Incorrect range conditions can cause **contradiction**, **redundancy**, or **boundary data loss**.

### 8.1. BETWEEN includes both endpoints

~~~sql
SELECT id, tong_tien
FROM don_hang_loc
WHERE tong_tien BETWEEN 100000 AND 300000
ORDER BY id;
~~~

For non-`NULL` values, the expression:

~~~sql
tong_tien BETWEEN 100000 AND 300000
~~~

is generally equivalent to:

~~~sql
tong_tien >= 100000 AND tong_tien <= 300000
~~~

Both `100000` and `300000` are included. On the sample data, matching IDs are `102`, `103`, `104`, `105`, `107`. If the business requires **strictly less than 300000**, `BETWEEN` is wrong; use `< 300000`.

### 8.2. Contradictory ranges and empty ranges

~~~sql
WHERE tong_tien >= 300000
  AND tong_tien < 100000
~~~

can never be true. `BETWEEN 300000 AND 100000` also never evaluates to `TRUE` for normal numeric values because the lower bound exceeds the upper bound. Never silently swap bounds supplied by a user filter without an explicit application policy: some systems must **report a "from greater than to" error**, while others normalize after confirmation.

### 8.3. Time ranges should use an exclusive upper bound

Suppose you want **every order in October 2026 in Vietnam time (UTC+07)**. An error-prone way to write it:

~~~sql
-- Does not cover all of Oct 31:
WHERE thoi_diem_tao BETWEEN
      '2026-10-01 00:00:00+07'::timestamptz
  AND '2026-10-31 00:00:00+07'::timestamptz
~~~

`BETWEEN` includes both bounds, yet the upper bound is set to the **start of Oct 31**, dropping all orders placed after 00:00 on that day.

A clean pattern for timestamps:

~~~sql
SELECT id, thoi_diem_tao
FROM don_hang_loc
WHERE thoi_diem_tao >= '2026-10-01 00:00:00+07'::timestamptz
  AND thoi_diem_tao <  '2026-11-01 00:00:00+07'::timestamptz
ORDER BY thoi_diem_tao, id;
~~~

This is a **half-open** interval `[start, end)`: keeping every instant from the start of October up to **before** the start of November. It includes orders `101` through `107` in the sample data while excluding `108` right at `11/01 00:00`. Add organization, soft-delete, or status filters with `AND` per business scope.

In time zones with Daylight Saving Time, compute **local day boundaries** in the right time zone and convert to instants for comparison; do not always assume a day is exactly 24 hours long. When a column is indexed, direct range comparisons against typed bounds are typically friendlier than wrapping the column in `DATE(thoi_diem_tao)`, though final performance depends on the execution plan.

## 9. AND and OR in multi-choice filters

A UI filter typically has two kinds of selections:

- **Across different attribute groups:** usually combined with `AND`, e.g. *belongs to organization 10* **and** *not soft-deleted* **and** *within amount range*.
- **Among acceptable values of the same attribute:** usually combined with `OR` or `IN`, e.g. status *MOI or DA_THANH_TOAN*.

Example requirement: "Organization 10, not soft-deleted, created in October, and (channel WEB or total at least 200,000)."

~~~sql
SELECT id, kenh_ban, tong_tien
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND thoi_diem_tao >= '2026-10-01 00:00:00+07'::timestamptz
  AND thoi_diem_tao <  '2026-11-01 00:00:00+07'::timestamptz
  AND (
      kenh_ban = 'WEB'
      OR tong_tien >= 200000
  )
ORDER BY id;
~~~

The result on the sample table is `101`, `102`, `103`, `104`. Row `107` is excluded because it is soft-deleted, `105` because it belongs to organization 20, and `108` because it falls at the start of November; the other rows fail the remaining checks.

If you omit the final parentheses:

~~~sql
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND thoi_diem_tao >= '2026-10-01 00:00:00+07'::timestamptz
  AND thoi_diem_tao <  '2026-11-01 00:00:00+07'::timestamptz
  AND kenh_ban = 'WEB'
  OR tong_tien >= 200000
~~~

`tong_tien >= 200000` sits **outside the entire preceding `AND` chain**. Orders from other organizations, soft-deleted rows, or out-of-range dates can then slip in if their amount is high enough. **Parentheses protect filter scope** whenever `OR` is present.

### 9.1. Excluding multiple values

To require status to **differ from both MOI and DA_HUY**:

~~~sql
WHERE trang_thai <> 'MOI'
  AND trang_thai <> 'DA_HUY'
~~~

or:

~~~sql
WHERE trang_thai NOT IN ('MOI', 'DA_HUY')
~~~

Both have equivalent semantics for normal values when the list contains no `NULL`; both exclude `trang_thai = NULL` rows in `WHERE`. Using `OR` here is wrong:

~~~sql
-- Wrong meaning for "different from both":
WHERE trang_thai <> 'MOI'
   OR trang_thai <> 'DA_HUY'
~~~

For any **non-`NULL`** status, at least one of the two `<>` checks holds, because no status can equal both `MOI` and `DA_HUY` at once. This buggy expression excludes almost no known status.

This is a classic logic mistake: when **excluding multiple values**, join inequalities with `AND`; when **accepting multiple values**, join equalities with `OR`.

## 10. Optional filters and application-built SQL

Applications often allow entering status, minimum amount, sales channel, and date range without requiring all of them. Dynamic filter assembly must guarantee that **mandatory scope filters always remain active**.

Illustrative example with **application/ORM-layer named parameters** (not a standalone PostgreSQL statement runnable verbatim in `psql`):

~~~sql
SELECT id, to_chuc_id, trang_thai, tong_tien
FROM don_hang_loc
WHERE to_chuc_id = :to_chuc_id
  AND da_xoa = FALSE
  AND (:trang_thai IS NULL OR trang_thai = :trang_thai)
  AND (:tong_tien_tu IS NULL OR tong_tien >= :tong_tien_tu);
~~~

Example convention: when `:trang_thai` is `NULL`, the app treats it as **no status filter applied**; when non-`NULL`, it must match `trang_thai`. Parentheses ensure each `OR` belongs strictly to **one optional filter**, never relaxing `to_chuc_id` or `da_xoa`.

Important caveats:

- Using a `NULL` parameter to **skip a filter** differs from searching for **rows where the column is `NULL`**. Finding unknown statuses requires a separate option/filter using `IS NULL`.
- Queries shaped like `(:p IS NULL OR col = :p)` can be harder to optimize for some data distributions and DBMSs; sometimes emitting SQL containing only the active optional filters is better. Either way, always bind **values via parameters**, never concatenate user input directly.
- If the app builds dynamic `OR` conditions, wrap branches in parentheses as you construct the expression. Avoid gluing `AND ... OR ...` strings together and hoping precedence works out.
- Tenant/organization scope filters must be enforced according to system authorization design; adding proper parentheses in one query does not replace the full access-control layer.

## 11. WHERE, ON, and HAVING: at which stage are conditions applied?

A syntactically valid condition can still produce the wrong result if placed in the **wrong clause** of a SQL query.

### 11.1. ON in LEFT JOIN vs. WHERE

Add a payments table:

~~~sql
CREATE TEMP TABLE thanh_toan_loc (
    id INTEGER PRIMARY KEY,
    don_hang_id INTEGER NOT NULL REFERENCES don_hang_loc(id),
    ket_qua TEXT NOT NULL
);

INSERT INTO thanh_toan_loc (id, don_hang_id, ket_qua)
VALUES
    (201, 102, 'THANH_CONG'),
    (202, 105, 'THANH_CONG'),
    (203, 107, 'THAT_BAI');
~~~

To retrieve **all non-soft-deleted orders for organization 10**, displaying a successful payment ID **if one exists**:

~~~sql
SELECT d.id AS don_hang_id, t.id AS thanh_toan_thanh_cong_id
FROM don_hang_loc AS d
LEFT JOIN thanh_toan_loc AS t
    ON t.don_hang_id = d.id
   AND t.ket_qua = 'THANH_CONG'
WHERE d.to_chuc_id = 10
  AND d.da_xoa = FALSE
ORDER BY d.id;
~~~

Here `t.ket_qua = 'THANH_CONG'` sits in **`ON`**, so orders **without** a successful payment still appear with `t.id = NULL`.

If you move that condition into `WHERE`:

~~~sql
SELECT d.id AS don_hang_id, t.id AS thanh_toan_thanh_cong_id
FROM don_hang_loc AS d
LEFT JOIN thanh_toan_loc AS t
    ON t.don_hang_id = d.id
WHERE d.to_chuc_id = 10
  AND d.da_xoa = FALSE
  AND t.ket_qua = 'THANH_CONG'
ORDER BY d.id;
~~~

orders without payments are dropped because `t.ket_qua = NULL` evaluates to `UNKNOWN`; only order `102` remains. Thus **putting a condition on the right table of a LEFT JOIN inside WHERE** can defeat `LEFT JOIN`'s preservation of unmatched rows.

There is no blind rule like "put everything in ON" or "put everything in WHERE" for all joins. Decide whether you want to **filter primary-table rows**, **restrict which right-table rows match**, or **keep only matched relationships**.

### 11.2. WHERE filters rows; HAVING filters groups

Requirement: "Find customers with **at least two non-soft-deleted orders** in organization 10."

~~~sql
SELECT
    khach_hang_id,
    COUNT(*) AS so_don
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
GROUP BY khach_hang_id
HAVING COUNT(*) >= 2
ORDER BY khach_hang_id;
~~~

`WHERE` passes only in-scope orders into grouping. `HAVING` selects groups whose order count meets the threshold. On the sample data, customer `1` has two orders (101 and 102) and qualifies.

If the business asks for "at least two **paid** orders", add the status condition **before counting**, or use conditional aggregation:

~~~sql
SELECT
    khach_hang_id,
    COUNT(*) AS so_don_da_thanh_toan
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND trang_thai = 'DA_THANH_TOAN'
GROUP BY khach_hang_id
HAVING COUNT(*) >= 2;
~~~

This query returns no rows on the sample data. Do not count a customer's total orders and mistake that for their paid order count.

## 12. Optimizing conditions while preserving semantics

Logical rewrites can make SQL clearer or help the optimizer use indexes, yet **performance tuning only matters when the result remains accurate**.

### 12.1. Write conditions directly on columns when possible

~~~sql
-- Illustrating date filtering via an expression on the column:
SELECT id
FROM don_hang_loc
WHERE thoi_diem_tao::date = DATE '2026-10-03';
~~~

In PostgreSQL, casting `TIMESTAMPTZ` to `DATE` also depends on the session's time zone; a range condition makes the time boundaries explicit when the business fixes a time zone:

~~~sql
SELECT id
FROM don_hang_loc
WHERE thoi_diem_tao >= '2026-10-03 00:00:00+07'::timestamptz
  AND thoi_diem_tao <  '2026-10-04 00:00:00+07'::timestamptz;
~~~

Comparing the column directly against two bounds is also typically friendlier to regular B-tree indexes than applying a function to the column. Still, if the DBMS has an expression index or a small table, the execution plan may vary; never equate "written differently" with "always faster."

### 12.2. OR can be rewritten, but do not switch to UNION blindly

Example:

~~~sql
WHERE to_chuc_id = 10
  AND (trang_thai = 'MOI' OR trang_thai = 'DA_THANH_TOAN')
~~~

on a single `trang_thai` column can be written:

~~~sql
WHERE to_chuc_id = 10
  AND trang_thai IN ('MOI', 'DA_THANH_TOAN')
~~~

However, replacing `OR` with two `SELECT ... UNION ALL ...` queries can cause a row satisfying **both branches** to appear twice. Plain `UNION` deduplicates rows across both branches, which can change multiplicity semantics. When rewriting at the set-operation level, verify **duplicates, `NULL`, `ORDER BY`, and column counts**.

### 12.3. Do not assume SQL evaluates conditions with short-circuiting

In some programming languages, when the left side of `AND` is `FALSE`, the right side is skipped. SQL **does not guarantee a fixed physical evaluation order for `WHERE` expressions**: the optimizer may reorder predicates or evaluate parts earlier or later for optimization.

Therefore, do not rely on:

~~~sql
-- Do not treat AND order as a guaranteed measure
-- preventing cast errors in every DBMS:
WHERE chuoi_du_lieu ~ '^[0-9]+$'
  AND CAST(chuoi_du_lieu AS INTEGER) > 100
~~~

assuming `CAST` will **certainly** run only on valid data. In PostgreSQL, safer options include controlled `CASE` expressions, cleaning data, storing proper column types from the start, or using safe conversion functions supported by the DBMS. Never use predicate ordering in `WHERE` as an error-handling mechanism.

### 12.4. Impure expressions can make simplifications unsafe

The simplifications shown earlier apply to **pure comparisons on ordinary columns and values**. If an expression calls state-mutating functions, random generators, time-dependent functions, or error-prone casts, merging or moving predicates can alter runtime behavior. For complex SQL predicates, verify function properties and optimizer behavior rather than transforming purely by symbolic algebra.

## 13. Process for designing clear filter conditions

When writing a new query, structure requirements into independent groups:

1. **Mandatory scope:** organization, access permissions, soft-delete flag, active records.
2. **Time or numeric range:** lower/upper bounds, open/closed boundaries, time zone.
3. **Alternative choices:** accepted statuses, sales channels, or transaction types; group with `IN` or parenthesized `OR`.
4. **`NULL` exceptions:** should missing values be kept, excluded, or flagged as incomplete?
5. **Granularity:** do conditions apply to the same row, to a group of rows, or require `EXISTS` across multiple related rows?

From the requirement "non-soft-deleted orders in organization 10, in October, status MOI or DA_THANH_TOAN, total at least 100,000", we build:

~~~sql
SELECT id, to_chuc_id, trang_thai, tong_tien
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND thoi_diem_tao >= '2026-10-01 00:00:00+07'::timestamptz
  AND thoi_diem_tao <  '2026-11-01 00:00:00+07'::timestamptz
  AND trang_thai IN ('MOI', 'DA_THANH_TOAN')
  AND tong_tien >= 100000
ORDER BY id;
~~~

On the sample data, this returns **only order 102**: order 101 is MOI but under 100,000, order 107 is soft-deleted, order 108 is outside October, and the rest fail the other checks.

Viewed as a flowchart:

~~~mermaid
flowchart TD
    A["Source order set"] --> B{"Correct organization and not soft-deleted?"}
    B -->|No| X["Exclude row"]
    B -->|Yes| C{"Within half-open time range?"}
    C -->|No| X
    C -->|Yes| D{"Status in selected set?"}
    D -->|No or UNKNOWN| X
    D -->|Yes| E{"Meets amount condition?"}
    E -->|No| X
    E -->|Yes| F["Keep row in result"]
~~~

This diagram illustrates logical meaning for learning; the DBMS does not necessarily execute checks in top-to-bottom physical order.

## 14. Distinguishing contradiction, redundancy, and wrong precedence

| Symptom | Example | Main consequence | Solution |
| --- | --- | --- | --- |
| **Contradiction** | `gia >= 200 AND gia < 100` | Logically no row can match | Re-verify the right bounds |
| **Status contradiction** | `status = 'MOI' AND status = 'DA_HUY'` | No row holds two different values simultaneously | Decide between `OR` or two rows/`EXISTS` |
| **Redundancy** | `gia > 100 AND gia > 200` | One branch adds no further filtering | Keep `gia > 200` |
| **Set redundancy** | `status = 'MOI' AND status IN ('MOI','DA_HUY')` | `IN` is already implied by `=` | Keep the sharpest condition |
| **Wrong precedence** | `tenant = 10 AND status = 'MOI' OR status = 'PAID'` | Can leak data outside tenant 10 | `tenant = 10 AND status IN (...)` |
| **Wrong negation** | `status <> 'MOI' OR status <> 'DA_HUY'` | Nearly every known status passes | Use `AND` between the two `<>` checks |
| **Unexpected NULL** | `status <> 'DA_HUY'` | Drops `status IS NULL` rows too | Decide whether to add `OR status IS NULL` |
| **NOT IN with NULL** | `id NOT IN (1, NULL)` | Non-1 IDs also evaluate to `UNKNOWN` | Use `NOT EXISTS` or handle NULL explicitly |
| **Wrong boundary** | `BETWEEN dau_thang AND dau_ngay_cuoi` | Misses most of the final day | Use a half-open time range |
| **Wrong filter clause** | `LEFT JOIN ... WHERE bang_phai.col = ...` | Drops unmatched right-table rows | Choose `ON` vs. `WHERE` by intent |

## 15. Practice exercises with solutions

The exercises below use `don_hang_loc` from section 2 unless stated otherwise. Predict the results from the logic of each condition rather than merely running them and reading the row count.

### Exercise 1: AND/OR precedence

~~~sql
SELECT id
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND trang_thai = 'MOI'
  OR trang_thai = 'DA_THANH_TOAN'
ORDER BY id;
~~~

**Question:** Which IDs does this query retain? How do you fix it to retrieve only organization 10, status MOI or DA_THANH_TOAN, and not soft-deleted?

**Solution:** Currently it keeps `101`, `102`, `105`, `107`, `108` because `AND` takes precedence over `OR`. Fix:

~~~sql
SELECT id
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND trang_thai IN ('MOI', 'DA_THANH_TOAN')
ORDER BY id;
~~~

Result: `101`, `102`, `108`.

### Exercise 2: Spotting contradictory conditions

~~~sql
SELECT id
FROM don_hang_loc
WHERE tong_tien > 250000
  AND tong_tien <= 100000;
~~~

**Solution:** No numeric value is simultaneously greater than 250,000 and at most 100,000. The query is logically unsatisfiable. If the actual requirement is amount **less than or equal to 100,000 or greater than 250,000**, use:

~~~sql
WHERE tong_tien <= 100000
   OR tong_tien > 250000
~~~

However, switching to `OR` is only right if that truly matches the user's requirement.

### Exercise 3: Simplifying redundant conditions

~~~sql
WHERE tong_tien >= 50000
  AND tong_tien >= 100000
  AND tong_tien > 200000
~~~

**Solution:** On a normal numeric column, `tong_tien > 200000` implies both other conditions. You can write `WHERE tong_tien > 200000`. If you add `AND tong_tien < 300000`, the new clause is **not redundant** because it sets an upper bound.

### Exercise 4: NOT with two excluded values

~~~sql
SELECT id, trang_thai
FROM don_hang_loc
WHERE trang_thai <> 'MOI'
   OR trang_thai <> 'DA_HUY'
ORDER BY id;
~~~

**Question:** Does this expression exclude both MOI and DA_HUY?

**Solution:** No. Every known status differs from **at least one** of the two strings, so it passes. Use:

~~~sql
WHERE trang_thai <> 'MOI'
  AND trang_thai <> 'DA_HUY'
~~~

or `WHERE trang_thai NOT IN ('MOI', 'DA_HUY')`. Both continue to **exclude `NULL`**; to retain unknown statuses, add `OR trang_thai IS NULL` with proper parentheses.

### Exercise 5: Including NULL intentionally

Requirement: "Only organization 10 orders, not soft-deleted, **not DA_HUY**, including orders with unknown status." Write the condition.

**Solution:**

~~~sql
SELECT id
FROM don_hang_loc
WHERE to_chuc_id = 10
  AND da_xoa = FALSE
  AND (
      trang_thai <> 'DA_HUY'
      OR trang_thai IS NULL
  )
ORDER BY id;
~~~

Result: `101`, `102`, `104`, `108`. Omitting `OR trang_thai IS NULL` drops row 104.

### Exercise 6: NOT IN with NULL in the set

~~~sql
SELECT id
FROM don_hang_loc
WHERE khach_hang_id NOT IN (2, NULL);
~~~

**Solution:** Returns zero rows on the sample table. For customer ID 2, the condition is `FALSE`; for all other customers, it evaluates to `UNKNOWN` due to the `NULL` element. If the requirement is simply to exclude customer `2`, write `WHERE khach_hang_id <> 2` (here `khach_hang_id` is declared `NOT NULL`). When the exclusion list comes from another table, `NOT EXISTS` is usually right for testing non-existence of a relation.

### Exercise 7: Time ranges

Requirement: retrieve all orders placed in October 2026 in UTC+07, including Oct 31 and excluding Nov 1. What is the clearest condition?

**Solution:**

~~~sql
WHERE thoi_diem_tao >= '2026-10-01 00:00:00+07'::timestamptz
  AND thoi_diem_tao <  '2026-11-01 00:00:00+07'::timestamptz
~~~

The half-open range misses no instants on the final day and avoids guessing the column's maximum sub-second precision for `23:59:59.999...`.

### Exercise 8: One row or multiple rows?

Requirement: find customers who have had at least one MOI order **and** at least one DA_THANH_TOAN order. Can you write `trang_thai = 'MOI' AND trang_thai = 'DA_THANH_TOAN'` on the same row?

**Solution:** No, because one row cannot hold two different statuses simultaneously. Use two `EXISTS` checks correlated on `khach_hang_id`, each looking for an **order with the respective status**, as shown in section 4. On the sample data, customer `1` qualifies.

### Exercise 9: Dynamic filters

Suppose an application library uses parameters `:trang_thai` and `:to_chuc_id`. Fix this error-prone snippet:

~~~sql
WHERE to_chuc_id = :to_chuc_id
  AND :trang_thai IS NULL
  OR trang_thai = :trang_thai
~~~

**Solution:** Use:

~~~sql
WHERE to_chuc_id = :to_chuc_id
  AND (:trang_thai IS NULL OR trang_thai = :trang_thai)
~~~

When the status parameter has a value, every returned row must still belong to the right organization. Production systems should also enforce authorization and soft-delete filters per system design; this example illustrates operator precedence only.

### Exercise 10: Filtering in a JOIN

A report must display all non-soft-deleted orders for organization 10, along with a **successful payment ID if one exists**. Should `t.ket_qua = 'THANH_CONG'` go in `LEFT JOIN ... ON` or `WHERE`?

**Solution:** Place it in `LEFT JOIN ... ON` to keep orders without a successful payment. Putting it in `WHERE` turns unmatched rows' `t.ket_qua` into `NULL` and discards them. If the report **only wants orders with successful payments**, placing it in `WHERE` or using `INNER JOIN` may be right.

## 16. Takeaways for designing and reading filter conditions

A correct SQL filter expression must simultaneously satisfy **requirement logic**, **`NULL` semantics**, **data scope**, and **row granularity**.

- **Precedence:** `NOT` binds tighter than `AND`, and `AND` binds tighter than `OR`. Use parentheses to group alternatives and keep organization, authorization, and soft-delete scope outside `OR` groups.
- **Contradictions:** one column cannot hold two distinct values simultaneously, nor can a number lie in a range whose lower bound exceeds its upper bound. For "same customer had both statuses", check across **multiple rows**, not with `AND` on one row.
- **Redundancy:** a stronger condition can subsume a weaker one; simplify only when semantics are guaranteed, not from coincidental current data.
- **`NULL`:** `NOT` does not turn `UNKNOWN` into `TRUE`; `NOT IN` with a `NULL` in the set can wipe out all results. Use `IS NULL`/`IS NOT NULL`, `NOT EXISTS`, and null-safe comparisons where appropriate.
- **Ranges:** `BETWEEN` includes both bounds. For timestamps, `>= start AND < end` usually expresses boundaries more cleanly.
- **Clause placement:** `ON`, `WHERE`, and `HAVING` serve distinct roles, especially with `LEFT JOIN` and grouped queries.

Whenever a SQL result unexpectedly returns 0 rows or leaks unwanted rows, read **the entire parenthesized filter expression**, then trace whether each row yields `TRUE`, `FALSE`, or `UNKNOWN`. That habit catches contradictions, redundancies, and precedence mistakes before they become production data bugs.
