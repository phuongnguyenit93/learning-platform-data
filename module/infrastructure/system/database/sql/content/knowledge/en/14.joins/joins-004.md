# FULL OUTER JOIN and Alternatives When Unsupported by the DBMS

In **SQL databases**, the `JOIN` operation combines data from multiple tables based on a linking condition. When reconciling two data sources, we sometimes need to see **all records from both sides**, not just those that find a partner. `FULL OUTER JOIN` meets that need: it keeps matching rows, rows **only in the left table**, and rows **only in the right table**.

Some database management systems directly support `FULL OUTER JOIN` syntax; others, notably mainstream versions of MySQL/MariaDB, do not provide an equivalent syntax. In that case, you can construct the exact semantics using **`LEFT JOIN` combined with a branch finding rows only on the right side and `UNION ALL`**.

This lesson explains the meaning of a full outer join, how to distinguish matched and unmatched records, the impact of `NULL`, duplicate keys, `WHERE`/`ON`, and proper alternatives across different DBMSs. Hands-on examples use two independent customer tables to illustrate data reconciliation.

## 1. What Problem Does FULL OUTER JOIN Solve?

Suppose an enterprise has two customer sources:

- **CRM** manages customer profiles and segments.
- **Billing** manages invoicing details and balances.

Not every customer in CRM has a Billing profile yet; conversely, some Billing profiles may not have been synced back to CRM. The reconciliation report's job is to display **both sources**, including customers present on only one side.

Example data:

**CRM Table — `sql_full_crm`**

| customer_key | crm_name | crm_segment |
| --- | --- | --- |
| C01 | An | VIP |
| C02 | Bình | STANDARD |
| C04 | Dũng | STANDARD |
| C05 | Hạnh | VIP |

**Billing Table — `sql_full_billing`**

| customer_key | billing_name | billing_balance |
| --- | --- | ---: |
| C01 | An | 50.00 |
| C03 | Chi | 70.00 |
| C04 | Dung | 90.00 |
| C06 | Khoa | 0.00 |

The join key in this example is `customer_key`. From the two tables, the result can be divided into three groups:

```text
                 CRM                 Billing
           ┌──────────────────────────────────────┐
           │             ┌────────┐               │
           │  CRM ONLY   │  BOTH  │ BILLING ONLY  │
           │  C02        │ C01    │   C03         │
           │  C05        │ C04    │   C06         │
           │             └────────┘               │
           └──────────────────────────────────────┘

FULL OUTER JOIN = CRM-only + matched + Billing-only
```

Each source has **4 records**; there are **2 matching keys** (`C01`, `C04`). `FULL OUTER JOIN` produces **6 rows**:

| customer_key | crm_name | billing_name | Status |
| --- | --- | --- | --- |
| C01 | An | An | Both |
| C02 | Bình | `NULL` | CRM only |
| C03 | `NULL` | Chi | Billing only |
| C04 | Dũng | Dung | Both |
| C05 | Hạnh | `NULL` | CRM only |
| C06 | `NULL` | Khoa | Billing only |

Note `C04`: the two sources share the **same key** but have different names (`Dũng` and `Dung`). `FULL OUTER JOIN` still treats this as **a matched row pair** because the join condition only compares `customer_key`. Checking whether the contents of the two name columns are identical is **an additional reconciliation step**, not the default condition of a FULL JOIN.

## 2. Distinguishing INNER, LEFT, RIGHT, and FULL OUTER JOIN

Given the same condition `ON a.customer_key = b.customer_key`, the different JOIN types preserve different rows.

| JOIN type | Rows matching on both sides | Rows only on the left | Rows only on the right |
| --- | --- | --- | --- |
| `INNER JOIN` | Yes | No | No |
| `LEFT [OUTER] JOIN` | Yes | Yes | No |
| `RIGHT [OUTER] JOIN` | Yes | No | Yes |
| `FULL [OUTER] JOIN` | Yes | Yes | Yes |

The `[OUTER]` brackets in the table indicate that the **`OUTER` keyword is optional** in dialects that support it; square brackets here are just syntax notation, not SQL to type literally.

With the dataset above:

- `INNER JOIN` yields keys **C01, C04**.
- `LEFT JOIN`, with CRM on the left, yields **C01, C02, C04, C05**.
- `RIGHT JOIN`, with CRM on the left, yields **C01, C03, C04, C06**.
- `FULL OUTER JOIN` yields **C01, C02, C03, C04, C05, C06**.

**FULL OUTER JOIN is not CROSS JOIN.** It only forms row pairs **satisfying the `ON` condition**; rows that find no partner still appear with `NULL` in the columns of the missing side. `CROSS JOIN`, by contrast, forms every row combination between two tables and usually produces a huge row count, not a proper reconciliation mechanism.

### Every JOIN Always Has a "Left Side" and a "Right Side"

In:

```sql
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
```

table `c` is on the **left**, and table `b` is on the **right**. In a FULL JOIN, both are preserved. If you swap the positions of the two tables, the matched/unmatched reconciliation semantics remain symmetric, though column names and how you write `CASE`/source classification must be adjusted.

## 3. FULL OUTER JOIN Syntax

General form on supporting DBMSs:

```sql
SELECT
    a.column_1,
    b.column_2
FROM table_a AS a
FULL OUTER JOIN table_b AS b
  ON a.join_key = b.join_key;
```

You can write `FULL JOIN` instead of `FULL OUTER JOIN` in systems supporting the shorthand.

Example with the two customer sources:

```sql
-- PostgreSQL, SQL Server, Oracle, and SQLite 3.39.0+ support FULL JOIN.
SELECT
    c.customer_key AS crm_key,
    b.customer_key AS billing_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY c.customer_key, b.customer_key;
```

For **CRM-only** records, `billing_key` and `b`'s columns will be `NULL`. For **Billing-only** records, `crm_key` and `c`'s columns will be `NULL`.

When you only want to output **one unified key column**, use `COALESCE`:

```sql
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name,
    c.crm_segment,
    b.billing_balance
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY customer_key;
```

`COALESCE(x, y)` returns its first non-`NULL` argument. With a primary key that forbids `NULL` in each table as in this example, a FULL JOIN result row always has at least one non-null `customer_key`, so `COALESCE` returns the common key.

**`COALESCE` in the SELECT list does not replace the JOIN condition.** Whether two rows are paired together is still decided by `ON c.customer_key = b.customer_key`.

## 4. Three States: BOTH, LEFT_ONLY, and RIGHT_ONLY

Reconciliation reports usually need to classify cases rather than merely printing columns with `NULL`. Because `customer_key` is declared as **PRIMARY KEY** on each side, we know a real row's key column can **never be `NULL`**. That allows checking which side lacks a partner using `CASE`:

```sql
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name,
    CASE
        WHEN c.customer_key IS NULL THEN 'ONLY_BILLING'
        WHEN b.customer_key IS NULL THEN 'ONLY_CRM'
        ELSE 'BOTH'
    END AS match_status
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY customer_key;
```

Expected result:

| customer_key | crm_name | billing_name | match_status |
| --- | --- | --- | --- |
| C01 | An | An | BOTH |
| C02 | Bình | `NULL` | ONLY_CRM |
| C03 | `NULL` | Chi | ONLY_BILLING |
| C04 | Dũng | Dung | BOTH |
| C05 | Hạnh | `NULL` | ONLY_CRM |
| C06 | `NULL` | Khoa | ONLY_BILLING |

Explanation of branch order:

1. `c.customer_key IS NULL`: the row has no corresponding CRM record, but has a Billing record.
2. `b.customer_key IS NULL`: the row has no corresponding Billing record, but has a CRM record.
3. If both keys are non-`NULL`, this is a matched pair under `ON`.

### Why Should a Non-NULL Key Determine the Missing Side?

Do not use a **validly nullable** column to conclude whether a row matched. For instance, `c.crm_segment IS NULL` can occur even when a CRM profile exists. Using `WHEN c.crm_segment IS NULL THEN 'ONLY_BILLING'` would **misclassify** CRM customers that exist without an assigned segment yet.

Similarly, `b.billing_balance = 0` is a **known zero**, not an indication that Billing does not exist. The missing-side detection condition should rely on each source's **primary key or guaranteed non-`NULL` identifier column**.

## 5. FULL JOIN Does Not Automatically Deduplicate Keys

A common misconception is that each key appears **only once** after a FULL JOIN. That is true only if the join condition corresponds to a **one-to-one** relationship, such as both sides having a `PRIMARY KEY` on the same key.

Suppose table `a` has **2 rows** with key `X` and table `b` has **3 rows** with key `X`. Under the condition:

```sql
ON a.code = b.code
```

`FULL OUTER JOIN` creates **2 × 3 = 6 matched pairs**, not one row and not five rows.

```text
Table A: X (a1), X (a2)
Table B: X (b1), X (b2), X (b3)

Matched result:
(a1, b1) (a1, b2) (a1, b3)
(a2, b1) (a2, b2) (a2, b3)
= 6 rows
```

In general, for a key `k`:

- If side A has `m` rows and side B has `n` rows, with `m > 0` and `n > 0`, a standard equality JOIN can generate **`m × n` pairs** for that key.
- If only A has `m` rows and B lacks key `k`, FULL JOIN keeps **`m` unmatched left rows**.
- If only B has `n` rows, FULL JOIN keeps **`n` unmatched right rows**.

### How to Limit Row Multiplication

If the business requirement is **each code appears once per source**, then:

- Declare `PRIMARY KEY`/`UNIQUE` on the business key when the model allows it.
- Or aggregate/deduplicate each table **before joining**, using a clearly defined record-selection rule (such as latest record by `updated_at` and a unique tie-breaker key).
- Or accept multiple rows if the relationship is inherently one-to-many and the output needs all combinations.

**Do not blindly add `DISTINCT` to a FULL JOIN result just to hide duplicate rows.** `DISTINCT` deduplicates **across the selected columns**, without knowing which rows represent the same business object or which record should be kept.

## 6. Alternative Without FULL OUTER JOIN: LEFT JOIN + Anti-Join + UNION ALL

This is the most important formulation when using a DBMS that **does not support FULL OUTER JOIN directly**.

We split the result into two **non-overlapping** parts:

1. **`A LEFT JOIN B`:** contains all matched pairs and all rows **only in A**.
2. **`B LEFT JOIN A WHERE a.id IS NULL`:** takes only rows **present in B with no partner in A**.

Combine both parts with `UNION ALL`:

```text
                  FULL OUTER JOIN
                         |
             +-----------+-----------+
             |                       |
       A LEFT JOIN B           B LEFT JOIN A
     (matched + A-only)       WHERE A.id IS NULL
                                 (B-only)
             |                       |
             +--------- UNION ALL ---+
```

### Complete Replacement SQL Query

This example uses basic syntax available on **MySQL/MariaDB**, and also runs on PostgreSQL and SQLite; it does not require `RIGHT JOIN`:

```sql
SELECT
    result.customer_key,
    result.crm_name,
    result.billing_name,
    result.match_status
FROM (
    -- Branch 1: all CRM rows, with Billing if found.
    SELECT
        COALESCE(c.customer_key, b.customer_key) AS customer_key,
        c.crm_name,
        b.billing_name,
        CASE
            WHEN b.customer_key IS NULL THEN 'ONLY_CRM'
            ELSE 'BOTH'
        END AS match_status
    FROM sql_full_crm AS c
    LEFT JOIN sql_full_billing AS b
      ON c.customer_key = b.customer_key

    UNION ALL

    -- Branch 2: take only Billing rows without a matching CRM row.
    SELECT
        COALESCE(c.customer_key, b.customer_key) AS customer_key,
        c.crm_name,
        b.billing_name,
        'ONLY_BILLING' AS match_status
    FROM sql_full_billing AS b
    LEFT JOIN sql_full_crm AS c
      ON c.customer_key = b.customer_key
    WHERE c.customer_key IS NULL
) AS result
ORDER BY result.customer_key;
```

With non-nullable `customer_key` keys, this query returns **the exact same six rows** as the native `FULL OUTER JOIN` query in Section 4.

### Why Must Branch 2 Have WHERE c.customer_key IS NULL?

Without this condition, both branches would return the **matched** rows such as C01 and C04. Because `UNION ALL` preserves all rows, matched pairs would be **counted twice**.

`WHERE c.customer_key IS NULL` selects only Billing rows that `LEFT JOIN` failed to match with CRM. Because `customer_key` is a **non-NULL primary key**, if a CRM row actually matched, `c.customer_key` is guaranteed non-`NULL` and is excluded from branch 2.

**Key takeaway:** branch 2 must find **B rows for which no A row satisfies the full `ON` condition**, not merely rows where some arbitrary attribute of A happens to be `NULL`.

### Why Use UNION ALL Instead of UNION?

- `UNION ALL` **keeps every row**, matching how standard SQL JOINs preserve duplicates (bag/multiset semantics).
- `UNION` (without `ALL`) performs **deduplication across all output columns**, which can drop valid rows that happen to share identical displayed values.

The two branches above are already designed to be **disjoint in row provenance**: the first branch has matched + A-only; the second has B-only. Thus `UNION` is unnecessary for deduplication.

An example of data loss from `UNION`:

```text
A has two distinct source rows:
(id=1, code='X', name='Same name')
(id=2, code='X', name='Same name')

B does not have code X.

If SELECT picks only code, name:
FULL JOIN needs to keep 2 rows ('X', 'Same name').
UNION of the two branches can collapse them into 1 row.
UNION ALL preserves both 2 rows.
```

If a report genuinely requires **one row per key**, there must be an explicit **aggregation or representative-row selection step** according to business rules; do not replace the goal with `UNION` and assume duplicate keys are handled.

## 7. Variant: LEFT JOIN + RIGHT JOIN + UNION ALL

On a DBMS that has `RIGHT JOIN` but **no FULL JOIN**, you can use a form closer to the set-oriented definition:

```sql
-- MySQL/MariaDB support LEFT JOIN and RIGHT JOIN.
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
LEFT JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key

UNION ALL

SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
RIGHT JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
WHERE c.customer_key IS NULL;
```

The `RIGHT JOIN` branch keeps all Billing rows; `WHERE c.customer_key IS NULL` takes only the **unmatched-in-CRM** portion.

This variant and the **table-swapping `LEFT JOIN`** approach in Section 6 share the same idea. Using **two `LEFT JOIN`s** is usually more portable across DBMSs, because `RIGHT JOIN` is also unsupported in older SQLite versions.

You can wrap the `UNION ALL` query inside a derived table and apply `ORDER BY` once on the outside, as done in Section 6, to clearly express final ordering across all branches.

## 8. Variant Using NOT EXISTS for the Right-Only Portion

Instead of `LEFT JOIN ... WHERE a.id IS NULL`, the branch finding rows only in B can also be expressed as an **anti-semi-join** with `NOT EXISTS`:

```sql
SELECT
    c.customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
LEFT JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key

UNION ALL

SELECT
    b.customer_key,
    NULL AS crm_name,
    b.billing_name
FROM sql_full_billing AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM sql_full_crm AS c
    WHERE c.customer_key = b.customer_key
);
```

`NOT EXISTS` checks whether any CRM row **satisfies the match condition with the current Billing row**. It does not depend on selecting a column from CRM to detect a synthetic JOIN row. When the JOIN condition is complex or A lacks a guaranteed `NOT NULL` column, `NOT EXISTS` can be clearer.

However, in the second branch you **must copy the exact linking condition** from the first branch. If the first branch uses both `tenant_id` and `customer_key`, the `NOT EXISTS` branch must use both too; dropping a part makes the result no longer equivalent to FULL JOIN.

### When Does NOT EXISTS Not Automatically Fix NULL Semantics?

In standard `=` joins:

```sql
ON a.key = b.key
```

two `NULL` values **do not match**. `NOT EXISTS` using the same `=` condition treats a row with `b.key IS NULL` as having **no partner**, even when A also has a row with `a.key IS NULL`. That matches a FULL JOIN using `=`.

If the business wants two `NULL` keys to be treated as equal, you must replace the **join condition in both branches** with a dialect-appropriate NULL-safe comparison rule (Section 11). `NOT EXISTS` does not infer that rule on its own.

## 9. Why Can't You Simply UNION Two LEFT JOINs?

An easy-to-make mistake is:

```sql
-- INCORRECT replacement for FULL JOIN because both branches preserve only A:
SELECT ...
FROM a LEFT JOIN b ON ...

UNION ALL

SELECT ...
FROM a LEFT JOIN b ON ...;
```

Both branches start from A, so **rows only in B can never be retrieved**. To construct a FULL JOIN, the second branch must **swap table positions**, i.e., `B LEFT JOIN A`, and then filter to B-only.

Another approach:

```sql
-- DO NOT use as a general replacement formula:
SELECT ... FROM a LEFT JOIN b ON ...
UNION
SELECT ... FROM b LEFT JOIN a ON ...;
```

looks similar to FULL JOIN in terms of value sets sometimes, but:

1. `UNION` can **drop distinct source rows** if they share the same values across the selected columns.
2. Not every query aligns output columns in the exact same order; both branches must list columns strictly in matching order.
3. `UNION` incurs deduplication cost and can accidentally hide multiple rows matching the same key.
4. Replacing it with `UNION ALL` without **filtering the second branch** causes matched pairs to appear twice.

Therefore, the formulation easy to prove correct is:

```text
(A LEFT JOIN B)
UNION ALL
(B LEFT JOIN A, keeping only B rows that found no A)
```

With this structure, matched rows come from **one branch only**, and each unmatched side appears cleanly in its designated branch.

## 10. ON and WHERE Conditions: Special Differences in OUTER JOIN

`ON` defines **which row pairs count as matched**. `WHERE` filters **result rows after the JOIN has been produced**, including rows padded with `NULL`.

With `FULL OUTER JOIN`, arbitrarily moving a condition from `ON` to `WHERE` can completely wipe out rows that needed to be preserved.

### Filtering After JOIN Can Drop One-Sided Rows

```sql
-- PostgreSQL:
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_balance
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
WHERE b.billing_balance > 60;
```

`WHERE b.billing_balance > 60` does not keep **CRM-only** rows because their `b.billing_balance` is `NULL`, so the comparison returns UNKNOWN and `WHERE` drops them. Billing rows with balance 0 or 50 are also filtered out. The query **is no longer a full report of both sources**; it is a report of FULL JOIN rows whose Billing balance exceeds 60.

### Putting a Condition in ON Is Not the Same as Pre-Filtering a Table

```sql
-- PostgreSQL:
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
 AND b.billing_balance > 60;
```

For C01, whose Billing balance is 50, the `ON` condition prevents CRM C01 from matching Billing C01. Because FULL JOIN **keeps both sides**, it can produce **two separate rows** for C01: one CRM-only row and one Billing-only row. That is not the result of "consider only Billing rows with balance over 60".

If the intent is to **filter the Billing source separately before reconciling**, pre-filter using a subquery/CTE:

```sql
-- PostgreSQL; reconcile all of CRM against only Billing rows with balance > 60.
WITH filtered_billing AS (
    SELECT customer_key, billing_name, billing_balance
    FROM sql_full_billing
    WHERE billing_balance > 60
)
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
FULL OUTER JOIN filtered_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY customer_key;
```

Now only Billing rows selected upfront enter the JOIN; CRM C01 becomes CRM-only, while Billing C01 with balance 50 **does not appear** in the filtered reconciliation set. This is a different rule from placing `balance > 60` in `ON`.

**Rule:** clarify three questions before writing conditions: do you need to **filter a source before JOIN**, **change the matching criteria in `ON`**, or **filter the post-JOIN result**? They are not equivalent in an OUTER JOIN.

## 11. FULL JOIN and NULL in Join Keys

Suppose two tables have nullable key columns:

```text
A: (key = NULL, value = 'a')
B: (key = NULL, value = 'b')
```

With the condition:

```sql
ON a.key = b.key
```

SQL uses three-valued logic: `NULL = NULL` does not return `TRUE`. The two rows above **are not considered a match**, so FULL JOIN produces **two unmatched rows**, one from A and one from B.

This is the proper behavior for standard equality, though it can cause confusion if the business uses `NULL` as a special marker meaning "same unknown group".

### If the Business Truly Wants NULL to Match NULL

Some DBMSs provide a **NULL-safe** comparison operator. For example, PostgreSQL:

```sql
-- PostgreSQL: NULL is treated as not distinct from NULL under this operator.
SELECT
    a.source_id,
    b.source_id
FROM source_a AS a
FULL OUTER JOIN source_b AS b
  ON a.external_key IS NOT DISTINCT FROM b.external_key;
```

`IS NOT DISTINCT FROM` returns `TRUE` when both values are `NULL`; when both are non-`NULL`, it evaluates like standard equality under the corresponding semantics.

Logically equivalent in many systems:

```sql
ON (
    a.external_key = b.external_key
    OR (a.external_key IS NULL AND b.external_key IS NULL)
)
```

Yet **do not default to matching missing values**: if many rows in A and B have `NULL` keys, NULL-safe comparison can produce a **Cartesian product of many pairs** outside business intent. When a key merely means "unidentified", it is usually more accurate to treat them as **unlinked** or use a different identifier.

### Detecting the Missing Side When the Join Key Can Be NULL

If A's join key column can be `NULL`, the condition:

```sql
WHERE a.join_key IS NULL
```

**is no longer safe enough** to assert "there is no row in A", because a real row in A can also carry `join_key = NULL`.

Use another **non-NULL identifier column**, such as primary key `a.row_id`:

```sql
-- Illustrative pattern:
SELECT ...
FROM b
LEFT JOIN a ON a.join_key = b.join_key
WHERE a.row_id IS NULL;
```

The filter for the right-only branch relies on **a.row_id IS NULL**, not on the nullable join key. For every real row in A, `row_id` is non-`NULL`; when no partner exists, A's columns are padded with `NULL` by the JOIN. Thus absence detection is unambiguous.

If no non-NULL identifier column exists, you can use **`NOT EXISTS` with the exact JOIN condition** (Section 8) or adjust the model/expression to distinguish real rows from padded rows. This is why **well-designed identifier keys** are so valuable for reconciliation.

### Do Not Arbitrarily Use COALESCE as a NULL-Safe Comparison

Example:

```sql
-- PRONE TO FALSE MATCHES if 'UNKNOWN' can be a real value:
ON COALESCE(a.code, 'UNKNOWN') = COALESCE(b.code, 'UNKNOWN')
```

If A has `code = NULL` and B has a real `code = 'UNKNOWN'`, the two rows are joined **incorrectly**. Wrapping columns in functions can also hurt index usage. Use a NULL-safe operator or explicit boolean logic when genuinely needed, rather than picking an arbitrary sentinel value that risks collisions.

## 12. Multi-Column FULL JOIN: Do Not Match Only Part of a Key

Some codes are unique only within each organization. For example:

```text
CRM:     (tenant_id, customer_key)
Billing: (tenant_id, customer_key)
```

If two tenants both have `customer_key = 'C01'`, a condition comparing only:

```sql
-- Business BUG if customer_key is only unique per tenant.
ON c.customer_key = b.customer_key
```

can pair **tenant 10's** CRM profile with **tenant 20's** Billing record.

The right condition joins on **the complete business key**:

```sql
SELECT
    COALESCE(c.tenant_id, b.tenant_id) AS tenant_id,
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name
FROM crm_by_tenant AS c
FULL OUTER JOIN billing_by_tenant AS b
  ON c.tenant_id = b.tenant_id
 AND c.customer_key = b.customer_key;
```

When implementing the **`UNION ALL` + two `LEFT JOIN`s** alternative, you must **keep both conditions in both branches**, never writing the B-only branch with only `customer_key`:

```sql
-- Condition pattern that must be identical in all branches.
ON c.tenant_id = b.tenant_id
AND c.customer_key = b.customer_key
```

Reconciling by `(tenant_id, customer_key)` is consistent only if both sources follow the same tenant and customer key encoding rules.

## 13. FULL OUTER JOIN with USING and NATURAL JOIN

Some DBMSs support the concise `USING` syntax when join column names match:

```sql
-- PostgreSQL:
SELECT
    customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
USING (customer_key)
ORDER BY customer_key;
```

With `USING (customer_key)`, `SELECT *` projects **one shared `customer_key` column** rather than two separate key columns. In a FULL JOIN, that shared key column's value behaves like coalescing the key present from whichever side is non-null.

However:

- `USING` is convenient only when **column names match in both tables** and the system supports it.
- If you need to inspect `c.customer_key` and `b.customer_key` distinctly to classify reconciliation status, explicit `ON` can be easier to read and verify.
- Column projection of `SELECT *`/`USING` and column ordering vary by dialect, so stable reports should **list output columns explicitly**.
- For conditions more complex than equality on identically named columns, `ON` is normally more expressive.

**Avoid `NATURAL FULL JOIN` in critical application code.** `NATURAL JOIN` automatically picks **every shared column name** between two tables as the join condition. Adding a new column to both tables can silently change the join rule and break reconciliation. Always write key pairs explicitly in `ON` or `USING`.

## 14. FULL OUTER JOIN for Data Reconciliation Reports

Full outer join is especially useful for listing **missing rows** and **content differences** between two sources.

### 14.1. Finding Rows Present in Only One Source

```sql
-- PostgreSQL:
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
WHERE c.customer_key IS NULL
   OR b.customer_key IS NULL
ORDER BY customer_key;
```

On the sample dataset, the query returns **4 keys not synced to both sides**: C02, C03, C05, C06.

### 14.2. Finding Rows Present on Both Sides with Differing Content

Matching on a key does not mean the contents of two rows are equal. In PostgreSQL, `IS DISTINCT FROM` performs a **NULL-safe** comparison between content fields:

```sql
SELECT
    c.customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
WHERE c.crm_name IS DISTINCT FROM b.billing_name
ORDER BY c.customer_key;
```

In this example, **C04** has name `Dũng` in CRM but `Dung` in Billing, so it is detected. If both names are `NULL`, `IS DISTINCT FROM` does not consider them different; if one side is `NULL` and the other has a value, it considers them different.

Not all DBMSs support `IS DISTINCT FROM` with the same syntax or version. An equivalent logical expression for two text columns in many systems is:

```sql
WHERE c.crm_name <> b.billing_name
   OR (c.crm_name IS NULL AND b.billing_name IS NOT NULL)
   OR (c.crm_name IS NOT NULL AND b.billing_name IS NULL)
```

Still, name comparison results depend on **collation**, case rules, and diacritic sensitivity. If the requirement is "differs at the byte/string level" rather than "differs under collation", choose the appropriate DBMS comparison mechanism.

### 14.3. Counting Rows by Reconciliation Status

In PostgreSQL, you can count each group using `FILTER`:

```sql
WITH compared AS (
    SELECT
        c.customer_key AS crm_key,
        b.customer_key AS billing_key
    FROM sql_full_crm AS c
    FULL OUTER JOIN sql_full_billing AS b
      ON c.customer_key = b.customer_key
)
SELECT
    COUNT(*) AS all_join_rows,
    COUNT(*) FILTER (
        WHERE crm_key IS NOT NULL AND billing_key IS NOT NULL
    ) AS matched_rows,
    COUNT(*) FILTER (
        WHERE crm_key IS NOT NULL AND billing_key IS NULL
    ) AS crm_only_rows,
    COUNT(*) FILTER (
        WHERE crm_key IS NULL AND billing_key IS NOT NULL
    ) AS billing_only_rows
FROM compared;
```

Example result: **6 result rows**, of which **2 matched**, **2 CRM-only**, **2 Billing-only**.

`FILTER (WHERE ...)` syntax is not present in every DBMS. Writing `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` is a portable alternative; if the result set could be empty, consider `COALESCE(SUM(...), 0)` because `SUM` over an empty set returns `NULL`, whereas `COUNT(*)` returns 0.

**Warning on interpreting results:** if either source has duplicate keys, those numbers are **post-JOIN row counts**, not necessarily distinct business key counts. To count unique keys, define deduplication rules or appropriate `COUNT(DISTINCT ...)`.

## 15. FULL OUTER JOIN Support by Database Management System

Syntax and version support vary:

| DBMS | Direct FULL OUTER JOIN support | Approach |
| --- | --- | --- |
| **PostgreSQL** | Yes | Use `FULL [OUTER] JOIN ... ON ...`; can inspect `EXPLAIN` |
| **SQL Server** | Yes | Use `FULL [OUTER] JOIN` in T-SQL |
| **Oracle Database** | Yes | Use `FULL OUTER JOIN`; watch data types and comparison conditions |
| **SQLite 3.39.0 and later** | Yes | Supports `RIGHT JOIN` and `FULL OUTER JOIN`; verify actual SQLite version |
| **SQLite prior to 3.39.0** | No | Use `LEFT JOIN + UNION ALL + LEFT anti-join` |
| **MySQL** | No direct `FULL OUTER JOIN` in mainstream versions | Use two `LEFT JOIN` branches with `UNION ALL`, or a `RIGHT JOIN` variant |
| **MariaDB** | No direct `FULL OUTER JOIN` in mainstream versions | Use two-sided combination like MySQL; check features for running version |

### PostgreSQL

```sql
SELECT
    COALESCE(a.id, b.id) AS id,
    a.left_value,
    b.right_value
FROM source_a AS a
FULL OUTER JOIN source_b AS b
  ON a.id = b.id;
```

To inspect performance, PostgreSQL provides `EXPLAIN` to view how the JOIN is executed. On small datasets, the planner may pick a very different plan than on large tables.

### SQL Server

```sql
-- SQL Server:
SELECT
    COALESCE(a.id, b.id) AS id,
    a.left_value,
    b.right_value
FROM dbo.source_a AS a
FULL OUTER JOIN dbo.source_b AS b
  ON a.id = b.id;
```

SQL Server supports `FULL OUTER JOIN`, though string comparisons are affected by collation; if string IDs between two systems differ in type, padding, or casing rules, match results may differ from expectations.

### Oracle Database

```sql
-- Oracle:
SELECT
    COALESCE(a.id, b.id) AS id,
    a.left_value,
    b.right_value
FROM source_a a
FULL OUTER JOIN source_b b
  ON a.id = b.id;
```

Oracle treats empty strings as `NULL` in many character-string contexts. Therefore, if a linking key could be `''`, matching/non-matching behavior can differ from PostgreSQL or MySQL. For business keys, enforce normalized data and proper constraints.

### SQLite

Check the version:

```sql
SELECT sqlite_version();
```

On **SQLite 3.39.0+**, you can use `FULL OUTER JOIN`. For older SQLite releases or embedded apps bundling a different SQLite library than the system binary, use the `LEFT JOIN`/`UNION ALL` alternative.

### MySQL and MariaDB

Check the version:

```sql
SELECT VERSION();
```

In mainstream MySQL/MariaDB versions without direct FULL JOIN support, this statement:

```sql
-- Not supported syntax in mainstream MySQL/MariaDB versions:
-- SELECT * FROM a FULL OUTER JOIN b ON a.id = b.id;
```

cannot be replaced by `INNER JOIN` or `LEFT JOIN` if the requirement is still to preserve all rows on **both sides**. Use the `UNION ALL` with anti-join branch approach from Section 6. If the query has `ORDER BY`, `LIMIT`, or aggregates, wrap the `UNION ALL` in a derived table/CTE and apply subsequent steps **to the entire combined result**, not just one branch.

## 16. Performance: Indexes, Scan Counts, and Result Size

A FULL OUTER JOIN may process large data volumes because it preserves unmatched rows on both sides. Performance depends on:

- Each table's size and the number of matching rows.
- Degree of key duplication in the JOIN (a repeatedly duplicated key can produce a **product of rows**).
- Data types, collations, and index usability on key columns.
- Whether `WHERE` filters/subqueries apply before or after the JOIN.
- Execution strategy chosen by the DBMS: hash join, merge join, or another engine-supported plan.
- Number of columns and width of data returned, plus any final `ORDER BY` requirement.

### Creating Appropriate Indexes

If two tables join on `customer_key` and those columns are **PRIMARY KEY**s, the DBMS already creates or manages supporting structures for key lookups. There is no need to add a duplicate index just to "speed up FULL JOIN" without checking metadata first.

For source tables lacking indexes:

```sql
-- PostgreSQL, general example; choose based on actual data and workload:
CREATE INDEX ix_source_a_customer_key ON source_a(customer_key);
CREATE INDEX ix_source_b_customer_key ON source_b(customer_key);
```

In our concrete practice exercise, both tables have a PK on `customer_key`, so supporting indexes already exist. On very small tables, the planner may pick a sequential scan even when an index exists; that is normal.

### Two UNION ALL Branches May Read Tables Multiple Times

The alternative:

```text
A LEFT JOIN B
UNION ALL
B LEFT JOIN A WHERE A.id IS NULL
```

may need to read or access **both tables across both branches**. It is not guaranteed to have the same execution plan or cost as a native FULL JOIN. Some optimizers handle it well; other scenarios can incur high cost due to two joins and a final sort.

For large datasets, use the query plan tool for your dialect: `EXPLAIN` on PostgreSQL/MySQL/SQLite, or the execution plan in SQL Server or Oracle. Compare approaches **on realistic data**, not just a ten-row table.

### Avoid Accidentally Bloating the JOIN Set with Incomplete Conditions

If the true key is `(tenant_id, customer_key)` yet the query joins only on `customer_key`, records across multiple tenants can **multiply erroneously**, hurting both accuracy and performance. Designing keys and `ON` conditions to fit the business matters more than tuning indexes after writing a wrong JOIN.

### Do Not Transform Keys Arbitrarily in ON

For example:

```sql
ON LOWER(a.customer_key) = LOWER(b.customer_key)
```

may fit if the business wants case-insensitive matching, yet applying a function to a column can prevent normal index usage and collapse two distinct keys into one. If code normalization is needed, establish rules at the data layer or via supporting indexed/generated columns, rather than placing `LOWER` into every FULL JOIN by default.

## 17. Snapshots and Consistency of Reconciliation Reports

If CRM and Billing are updated continuously, the reconciliation output reflects **the state observed by the query at execution time**, not necessarily a single "immutable truth" across both systems.

Especially when emulating FULL JOIN with two branches:

- Combine them in **a single `UNION ALL` SQL query**, rather than running two queries at different times and merging results in application code.
- When running two independent `SELECT`s with `INSERT`/`DELETE` happening between them, the two branches may no longer reflect the same point in time.
- A single query on a DBMS using appropriate statement-level snapshots gives both branches a more consistent view; specifics depend on the engine and isolation level.
- If reconciling between **two independent databases/systems**, even a `FULL JOIN` cannot automatically create a consistent distributed transaction snapshot. You need conventions around cutoff timestamps, batch IDs, staging data, or synchronization.

For instance, if Billing data was loaded into a staging table at 08:00 while CRM is a 09:00 snapshot, "CRM-only" rows might simply be **not yet present in the Billing snapshot**, not necessarily data errors.

When a reconciliation report carries audit weight, record **source extraction timestamps**, filter conditions, data versions, join keys, and row counts per status. Do not equate "FULL JOIN runs valid SQL" with "both sources were reconciled at the exact same business point in time".

## 18. PostgreSQL Practice: From Raw Data to a Complete Report

The following statements are for **PostgreSQL in a practice database**. Use `sql_full_...` names to avoid colliding with business tables. If tables with these names already exist, do not overwrite them with `CREATE TABLE`; pick another practice schema/table name.

### 18.1. Creating Two Independent Tables

```sql
CREATE TABLE sql_full_crm (
    customer_key VARCHAR(12) PRIMARY KEY,
    crm_name     VARCHAR(100) NOT NULL,
    crm_segment  VARCHAR(30)
);

CREATE TABLE sql_full_billing (
    customer_key    VARCHAR(12) PRIMARY KEY,
    billing_name    VARCHAR(100) NOT NULL,
    billing_balance NUMERIC(12, 2) NOT NULL
);
```

The two tables **declare no FOREIGN KEY** referencing each other, because the goal is to simulate two sources that may have customers **absent from the other source**. If Billing were forced to reference CRM via a strict FK, we could not insert a Billing-only row like C03 into the same constrained database.

### 18.2. Inserting the Test Dataset

```sql
INSERT INTO sql_full_crm (customer_key, crm_name, crm_segment)
VALUES
    ('C01', 'An',   'VIP'),
    ('C02', 'Bình', 'STANDARD'),
    ('C04', 'Dũng', 'STANDARD'),
    ('C05', 'Hạnh', 'VIP');

INSERT INTO sql_full_billing
    (customer_key, billing_name, billing_balance)
VALUES
    ('C01', 'An',   50.00),
    ('C03', 'Chi',  70.00),
    ('C04', 'Dung', 90.00),
    ('C06', 'Khoa',  0.00);
```

Count each source:

```sql
SELECT COUNT(*) AS crm_count FROM sql_full_crm;
SELECT COUNT(*) AS billing_count FROM sql_full_billing;
```

Each table has **4 rows**.

### 18.3. INNER, LEFT, and FULL: Comparing Row Counts

```sql
-- Only matching keys: C01, C04.
SELECT
    c.customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
INNER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY c.customer_key;

-- Keep all of CRM: C01, C02, C04, C05.
SELECT
    c.customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
LEFT JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY c.customer_key;

-- Keep all of both sources: C01 through C06.
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY customer_key;
```

The row counts are **2**, **4**, and **6**, respectively.

### 18.4. Adding Reconciliation Status

```sql
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    c.crm_name,
    b.billing_name,
    CASE
        WHEN c.customer_key IS NULL THEN 'ONLY_BILLING'
        WHEN b.customer_key IS NULL THEN 'ONLY_CRM'
        ELSE 'BOTH'
    END AS match_status
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
ORDER BY customer_key;
```

Note: C04 is **BOTH** despite differing names, because the `ON` condition only compares the key. This is key proof that **having a partner** differs from **having identical content**.

### 18.5. Running the UNION ALL Alternative

On the same two PostgreSQL practice tables, run the replacement SQL from Section 6:

```sql
SELECT
    result.customer_key,
    result.crm_name,
    result.billing_name,
    result.match_status
FROM (
    SELECT
        c.customer_key AS customer_key,
        c.crm_name,
        b.billing_name,
        CASE WHEN b.customer_key IS NULL
             THEN 'ONLY_CRM' ELSE 'BOTH' END AS match_status
    FROM sql_full_crm AS c
    LEFT JOIN sql_full_billing AS b
      ON c.customer_key = b.customer_key

    UNION ALL

    SELECT
        b.customer_key AS customer_key,
        c.crm_name,
        b.billing_name,
        'ONLY_BILLING' AS match_status
    FROM sql_full_billing AS b
    LEFT JOIN sql_full_crm AS c
      ON c.customer_key = b.customer_key
    WHERE c.customer_key IS NULL
) AS result
ORDER BY result.customer_key;
```

With non-NULL, unique keys in each table, the output has the exact same **six keys and three status groups** as native FULL OUTER JOIN. This query does not require `FULL JOIN`, so the same idea can be applied on MySQL/MariaDB or older SQLite (with dialect-appropriate table definitions).

### 18.6. Comparing Name Discrepancies

```sql
-- PostgreSQL:
SELECT
    c.customer_key,
    c.crm_name,
    b.billing_name
FROM sql_full_crm AS c
INNER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
WHERE c.crm_name IS DISTINCT FROM b.billing_name
ORDER BY c.customer_key;
```

Expected result: **C04**, because `'Dũng'` and `'Dung'` differ. If the active collation uses accent-insensitive rules that consider the two values equivalent, clarify the comparison requirement to choose an appropriate collation or operator.

### 18.7. Counting by Category and Finding Single-Source Keys

```sql
WITH compared AS (
    SELECT
        COALESCE(c.customer_key, b.customer_key) AS customer_key,
        CASE
            WHEN c.customer_key IS NULL THEN 'ONLY_BILLING'
            WHEN b.customer_key IS NULL THEN 'ONLY_CRM'
            ELSE 'BOTH'
        END AS match_status
    FROM sql_full_crm AS c
    FULL OUTER JOIN sql_full_billing AS b
      ON c.customer_key = b.customer_key
)
SELECT match_status, COUNT(*) AS row_count
FROM compared
GROUP BY match_status
ORDER BY match_status;
```

Each group has **2 rows**. To list only keys that are not yet synced:

```sql
SELECT
    COALESCE(c.customer_key, b.customer_key) AS customer_key,
    CASE
        WHEN c.customer_key IS NULL THEN 'ONLY_BILLING'
        ELSE 'ONLY_CRM'
    END AS missing_side
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
WHERE c.customer_key IS NULL
   OR b.customer_key IS NULL
ORDER BY customer_key;
```

The result includes C02, C03, C05, C06.

### 18.8. Testing Filter Effects

Run these three queries separately:

```sql
-- (A) Post-JOIN filter: keep only results with balance > 60.
SELECT COALESCE(c.customer_key, b.customer_key) AS customer_key
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
WHERE b.billing_balance > 60
ORDER BY customer_key;

-- (B) Condition added to ON: different row count, since B and C rows are still kept.
SELECT
    c.customer_key AS crm_key,
    b.customer_key AS billing_key
FROM sql_full_crm AS c
FULL OUTER JOIN sql_full_billing AS b
  ON c.customer_key = b.customer_key
 AND b.billing_balance > 60
ORDER BY crm_key, billing_key;

-- (C) Pre-filter Billing table before JOIN:
WITH b_filtered AS (
    SELECT *
    FROM sql_full_billing
    WHERE billing_balance > 60
)
SELECT COALESCE(c.customer_key, b.customer_key) AS customer_key
FROM sql_full_crm AS c
FULL OUTER JOIN b_filtered AS b
  ON c.customer_key = b.customer_key
ORDER BY customer_key;
```

In query A, the resulting keys are **C03, C04**. In query B, key C01 appears in **two separate rows** (one CRM and one Billing), because the balance condition prevents the C01 pair from matching while one-sided rows are still preserved. In query C, Billing passes only C03 and C04 into the JOIN; the resulting keys are **C01, C02, C03, C04, C05**. The three queries have different meanings despite all containing `billing_balance > 60`.

### 18.9. Cleaning Up Practice Tables

Run only when you created these two tables yourself for the lesson:

```sql
DROP TABLE sql_full_billing;
DROP TABLE sql_full_crm;
```

Do not run `DROP TABLE` on a real database or shared tables.

## 19. Common Mistakes and Fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| MySQL throws syntax error at `FULL OUTER JOIN` | Engine/version lacks direct support | Use two `LEFT JOIN`s + anti-join branch + `UNION ALL` |
| Only rows present in both sources appear | Used `INNER JOIN`, or `WHERE` accidentally dropped outer rows | Use FULL JOIN or proper alternative; inspect `WHERE` |
| Only CRM rows and matched rows appear | Used a single `LEFT JOIN` | Add the B-only branch or use FULL |
| `UNION ALL` output repeats matched rows | Second branch failed to filter B-only rows | Add `WHERE a.id IS NULL` on a non-NULL identifier column of A |
| `UNION` returns too few rows | `UNION` deduplicates across all SELECT columns | Use `UNION ALL` with two non-overlapping branches |
| One customer code appears 6 times | Join key repeats on both sides, multiplying pairs | Review business key, `UNIQUE`, deduplicate sources if needed |
| Key exists in A and B but does not match | Type mismatch, whitespace, collation, or wrong `ON` condition | Compare key data and comparison rules |
| Report misclassifies BOTH/ONLY | Used a nullable data column to detect missing side | Use each side's guaranteed `NOT NULL` PK/ID |
| Rows with `NULL` keys treated as unmatched | `NULL = NULL` does not evaluate to TRUE | Clarify business rule; use NULL-safe comparison only when needed |
| Multi-tenant query pairs wrong customers | `ON` uses only `customer_key`, omitting `tenant_id` | Match all composite key columns in all branches |
| Putting filter in `ON` creates extra only-rows | In FULL JOIN, `ON` controls matching, not source filtering | Pre-filter source in CTE/subquery if that is the goal |
| CRM-only/Billing-only differs from reality | Sources updated on mismatched snapshots or sync schedules | Record extraction timestamps and reconciliation rules |
| `COUNT(*)` exceeds number of customers | Multiple matches due to duplicate keys | Count at the right business unit; handle duplicate keys |
| FULL JOIN on large tables runs slowly | Missing indexes, complex JOIN conditions, row explosion, large sort | Inspect execution plan, indexes, filters, and match counts |

## 20. Self-Practice Exercises

### Exercise 1 — Predict Result Sets

Table A has keys `1, 2, 4`; table B has keys `2, 3, 4, 5`, each key unique and non-`NULL`. List the keys in the result of:

1. `INNER JOIN`.
2. `A LEFT JOIN B`.
3. `A RIGHT JOIN B`.
4. `A FULL OUTER JOIN B`.

For FULL JOIN, identify the BOTH, ONLY_A, and ONLY_B groups.

### Exercise 2 — Write a Reconciliation FULL JOIN

Two tables `inventory_expected(sku, expected_qty)` and `inventory_actual(sku, actual_qty)` have unique, non-`NULL` `sku` keys. Write SQL returning the unified `sku`, expected quantity, actual quantity, and label `BOTH`/`ONLY_EXPECTED`/`ONLY_ACTUAL`.

### Exercise 3 — Port to MySQL

Based on Exercise 2, write an alternative **without using `FULL OUTER JOIN`**, using `LEFT JOIN`, `UNION ALL`, and filtering rows only in the actual table. Explain why the second branch needs an anti-join condition.

### Exercise 4 — Spot an Incorrect UNION

Table A has two rows with different IDs but identical `sku='X'`, `name='Áo'`; table B does not have `X`. If the query only SELECTs `sku` and `name`, why can using `UNION` between the two branches collapse two rows into one? Which keyword should the FULL JOIN replacement formula use to preserve the row count?

### Exercise 5 — NULL and Unmatched Row Detection

The `external_key` column of two tables can be `NULL`, while each table has `row_id` as a non-`NULL` PK. With `ON a.external_key = b.external_key`, do two rows with `external_key = NULL` match each other? Why should filtering B-only rows use `WHERE a.row_id IS NULL` instead of `WHERE a.external_key IS NULL`?

### Exercise 6 — ON Conditions vs. Source Filtering

Table A has key 1; table B also has key 1 with `b.active = FALSE`. Compare:

```sql
A FULL JOIN B ON A.id = B.id AND B.active = TRUE
```

against a FULL JOIN between A and `(SELECT * FROM B WHERE active = TRUE)`. Which query can produce **two separate rows** involving key 1? Why?

### Exercise 7 — Multi-Column Keys

Two multi-tenant tables have business key `(tenant_id, sku)`. Write the proper `ON` condition and explain why using only `ON a.sku=b.sku` can match rows across different tenants.

### Exercise 8 — Count Reconciliation Statuses

On the CRM/Billing dataset from the practice section:

1. How many BOTH rows are there?
2. How many ONLY_CRM rows are there?
3. How many ONLY_BILLING rows are there?
4. How many rows appear in only one of the two sources?
5. Which key is present on both sides with differing names?

Write SQL or explain how to obtain each result.

### Exercise 9 — Choose Implementation by DBMS

One app uses SQLite 3.38, another uses SQLite 3.40, and internal reporting runs on PostgreSQL. Which environments can use FULL JOIN directly? Which need the alternative form? Why should you check the SQLite version **inside the app** instead of checking the `sqlite3` CLI version on another machine?

### Exercise 10 — High-Reliability Reconciliation

A reconciliation batch runs at 09:00; CRM data is cut off at 09:00 while Billing has only synced up to 08:30. If 200 `ONLY_CRM` rows appear, can you immediately conclude there are 200 data errors? What metadata should be recorded to explain the report?

### Suggested Answers

**Exercise 1:** INNER: `2,4`; LEFT: `1,2,4`; RIGHT: `2,3,4,5`; FULL: `1,2,3,4,5`. BOTH: `2,4`; ONLY_A: `1`; ONLY_B: `3,5`.

**Exercise 2:**

```sql
SELECT
    COALESCE(e.sku, a.sku) AS sku,
    e.expected_qty,
    a.actual_qty,
    CASE
        WHEN e.sku IS NULL THEN 'ONLY_ACTUAL'
        WHEN a.sku IS NULL THEN 'ONLY_EXPECTED'
        ELSE 'BOTH'
    END AS match_status
FROM inventory_expected AS e
FULL OUTER JOIN inventory_actual AS a
  ON e.sku = a.sku;
```

**Exercise 3:**

```sql
SELECT
    e.sku AS sku,
    e.expected_qty,
    a.actual_qty,
    CASE WHEN a.sku IS NULL
         THEN 'ONLY_EXPECTED' ELSE 'BOTH' END AS match_status
FROM inventory_expected AS e
LEFT JOIN inventory_actual AS a ON e.sku = a.sku

UNION ALL

SELECT
    a.sku AS sku,
    e.expected_qty,
    a.actual_qty,
    'ONLY_ACTUAL' AS match_status
FROM inventory_actual AS a
LEFT JOIN inventory_expected AS e ON e.sku = a.sku
WHERE e.sku IS NULL;
```

Branch 2 takes only `a` rows without a corresponding `e`; without filtering, every matched pair would appear a second time. This assumes `e.sku` is declared non-`NULL`.

**Exercise 4:** `UNION` deduplicates across output columns, so two rows with different IDs but identical `sku`/`name` can be collapsed. Use `UNION ALL` and design the B-only branch to be disjoint so multiset semantics are preserved.

**Exercise 5:** Two `NULL` keys do not match under `=`. `a.external_key IS NULL` can be true for a real row in A; `a.row_id IS NULL` occurs only when **no row from A** exists in the LEFT JOIN result, assuming `row_id` is a non-`NULL` PK.

**Exercise 6:** Using `FULL JOIN ... ON A.id=B.id AND B.active=TRUE` can produce two separate rows when B is inactive: A does not match and B does not match, yet both are preserved. Filtering B in a subquery before the JOIN excludes inactive B rows from the input set, leaving only unmatched A.

**Exercise 7:** `ON a.tenant_id = b.tenant_id AND a.sku = b.sku`. Comparing only `sku` can wrongly match data sharing a SKU across different tenants or multiply rows.

**Exercise 8:** BOTH = **2** (C01, C04); ONLY_CRM = **2** (C02, C05); ONLY_BILLING = **2** (C03, C06); single source only = **4**; matching key with differing name = **C04**.

**Exercise 9:** PostgreSQL and SQLite **3.40** can use FULL JOIN directly; SQLite **3.38** needs the two-LEFT-JOIN and UNION ALL alternative. An app may bundle its own embedded SQLite library version different from the `sqlite3` binary installed on the OS.

**Exercise 10:** You cannot conclude all 200 rows are errors because the two sources have **different data cutoff timestamps**. Record each source's cutoff timestamp, batch/job ID, filter scope, join keys, input record counts, row counts per reconciliation group, and query version/definition.

## 21. Conclusion

`FULL OUTER JOIN` keeps **three groups**: matched on both sides, left-only, and right-only. It is well suited for system reconciliation, detecting unsynced data, and comparing two independent sources. When a DBMS does not support it directly, the reliable replacement formula is **`A LEFT JOIN B` combined with `B LEFT JOIN A` taking only rows without A, joined via `UNION ALL`**.

To use it properly in practice, keep four more points in mind: **join on complete keys**, **distinguish `ON` from `WHERE`**, **use a non-`NULL` identifier column to detect the absent side**, and **do not use `UNION`/`DISTINCT` to hide source data duplication**. A syntactically valid FULL JOIN query is only the first step; report quality also depends on key definitions, data cutoff timestamps, and content comparison criteria between the two sources.
