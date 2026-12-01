# COUNT(*), COUNT(column), and COUNT(DISTINCT expression)

In **Database SQL**, the `COUNT` function answers "how many?", but you must specify clearly whether you are **counting rows, existing values, or distinct values**. The three common forms:

```sql
COUNT(*)
COUNT(column_name)
COUNT(DISTINCT expression)
```

can return **different results on the same table**, especially when a column contains `NULL`, data is duplicated, or the query includes `JOIN` or `GROUP BY`. Used incorrectly, a report can count an order multiple times, omit customers without an email, or confuse registration events with unique users.

This lesson belongs to **Data Aggregation**: it focuses on SQL's counting mechanics, placing expressions inside `COUNT`, combining with `WHERE`/`GROUP BY`/`HAVING`, handling `NULL`, counting across multi-table relationships, and key differences across DBMSs.

## 1. How Do the Three COUNT Forms Differ?

Keep this core rule in mind:

| Expression | What is counted | Ignores `NULL`? | Removes duplicates? |
| --- | --- | --- | --- |
| `COUNT(*)` | **All rows** in the post-filter input set | Does not drop rows just because a column is `NULL` | No |
| `COUNT(email)` | **Non-`NULL` `email` values** across the rows | Yes | No |
| `COUNT(DISTINCT email)` | **Distinct, non-`NULL` `email` values** | Yes | Yes |

Suppose a query receives six rows:

| Row | `email` |
| ---: | --- |
| 1 | `an@example.test` |
| 2 | `binh@example.test` |
| 3 | `an@example.test` |
| 4 | `NULL` |
| 5 | `chi@example.test` |
| 6 | `NULL` |

We get:

- `COUNT(*) = 6`: six rows, regardless of `email` content.
- `COUNT(email) = 4`: four rows have a non-`NULL` email; An's email appears twice, so it is counted **twice**.
- `COUNT(DISTINCT email) = 3`: three distinct email values: `an@example.test`, `binh@example.test`, and `chi@example.test`.

Reasoning diagram:

```text
Result set:         an, binh, an, NULL, chi, NULL

COUNT(*)            6 rows

COUNT(email)        an, binh, an, chi
                    4 non-NULL values

COUNT(DISTINCT ...) an, binh, chi
                    3 non-NULL, unique values
```

**The phrase "input set" is critical:** `COUNT` does not necessarily count the entire physical table. If the SQL query has `WHERE`, `JOIN`, `GROUP BY`, or a subquery/CTE, it counts **the rows entering the aggregation at that point**.

## 2. COUNT(*) Counts Rows, Requiring No Specific Column

Syntax:

```sql
SELECT COUNT(*) AS total_rows
FROM customers;
```

`COUNT(*)` counts the number of `customers` rows visible to the query under SQL semantics and the current snapshot/transaction. A row where **every nullable column is `NULL`** is still counted as **one row**.

Example:

```sql
SELECT COUNT(*) AS total_orders
FROM orders
WHERE status = 'PAID';
```

This query counts **order rows with `status = 'PAID'`**, not the number of orders that have an email, total amount, or note filled in.

### COUNT(*) vs. SELECT *

The asterisk symbol appears in two different contexts:

```sql
-- Returns a list of all columns for the rows:
SELECT *
FROM customers;

-- Returns a single value representing the row count:
SELECT COUNT(*)
FROM customers;
```

`COUNT(*)` does not mean "read every value in every column and add them up." Here, `*` is the **row-counting** syntax of the aggregate function. Do not replace it with an arbitrary column if that column can be `NULL`.

### Is COUNT(1) Equivalent to COUNT(*)?

In standard SQL, `COUNT(1)` also counts all rows because the literal `1` is never `NULL`:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(1) AS count_constant_one
FROM customers;
```

Both values are equal in this case. On modern DBMSs, there is no general rule that `COUNT(1)` is faster than `COUNT(*)`. Prefer **`COUNT(*)` when the goal is to count rows**, as it expresses intent clearly and is easier to read.

Conversely, `COUNT(NULL)` counts zero rows because the expression always evaluates to `NULL`:

```sql
-- PostgreSQL:
SELECT
    COUNT(*) AS all_rows,
    COUNT(NULL::integer) AS no_non_null_values
FROM customers;
```

`::integer` is PostgreSQL's cast syntax so the expression has an explicit type. `COUNT(NULL::integer)` returns 0 regardless of how many rows are in the table. In cross-engine SQL, you can write `COUNT(CAST(NULL AS INTEGER))`.

## 3. COUNT(column) Counts Provided Values

Form:

```sql
SELECT COUNT(email) AS customers_with_email
FROM customers;
```

returns the number of rows where `email IS NOT NULL`. Conceptually similar to:

```sql
SELECT COUNT(*) AS customers_with_email
FROM customers
WHERE email IS NOT NULL;
```

These two queries yield the same number for an otherwise untransformed row set, though in a more complex query their meaning can diverge if moving the filter outward alters groups or `JOIN` results.

### Empty Strings, Zero, and FALSE Are All Not NULL

In PostgreSQL, MySQL, SQLite, and SQL Server, the following values **are counted** by `COUNT(column)` when they belong to the appropriate column type:

| Column value | Counted by COUNT(column)? | Reason |
| --- | --- | --- |
| `0` | Yes | Zero is still a value |
| `''` | Yes | Empty string is distinct from `NULL` in these DBMSs |
| `' '` | Yes | String containing one space |
| `FALSE` | Yes | Boolean false is not `NULL` |
| `'NULL'` | Yes | Four-character string |
| `NULL` | No | No value |

**Oracle Database note:** Oracle treats the empty string `''` as `NULL` in many character-type contexts. Therefore, `COUNT(text_column)` in Oracle may skip data that an application on another DBMS considers a populated empty string. Always verify engine rules rather than copying assumptions from PostgreSQL to Oracle.

### Counting Conditionally "Actually Entered" Values

If the business requirement is "email is not `NULL`, not empty, and not whitespace-only," `COUNT(email)` is insufficient on engines that distinguish empty strings from `NULL`. You can apply an explicit normalization policy:

```sql
-- PostgreSQL:
SELECT COUNT(NULLIF(TRIM(email), '')) AS filled_email_count
FROM customers;
```

- `TRIM(email)` removes leading/trailing spaces according to the function's rules.
- `NULLIF(..., '')` turns a post-trim empty string into `NULL`.
- `COUNT(...)` ignores `NULL` results.

This is **a business-specific definition of "entered,"** not the default behavior of `COUNT(email)`. For emails containing Unicode characters, special whitespace, or other normalization policies, standard `TRIM` may not cover every case; data validation rules should be designed at the appropriate layer.

## 4. COUNT(DISTINCT expression) Counts Unique Values

Form:

```sql
SELECT COUNT(DISTINCT email) AS unique_email_count
FROM customers;
```

returns the number of **distinct, non-`NULL` result values** of the `email` expression.

What counts as "distinct" is affected by **data types and the DBMS's comparison/collation rules**. In a string column with a case-insensitive collation, `'Lan'` and `'lan'` may be treated as the same value for `DISTINCT`; in a case-sensitive environment, they may be treated as different.

### DISTINCT Belongs Inside COUNT, Not as a Separate Command

Compare two queries:

```sql
SELECT DISTINCT email
FROM customers;

SELECT COUNT(DISTINCT email)
FROM customers;
```

The first returns **a list of distinct email values**, typically including one `NULL` row if at least one email is `NULL`. The second returns **a single number**, and **does not count `NULL`**.

Thus, the row count of:

```sql
SELECT DISTINCT email FROM customers;
```

can be greater than `COUNT(DISTINCT email)` by exactly **one** when at least one email is `NULL`.

You can write:

```sql
-- PostgreSQL:
SELECT
    COUNT(DISTINCT email) AS unique_known_emails,
    COUNT(DISTINCT email)
        + CASE WHEN COUNT(*) > COUNT(email) THEN 1 ELSE 0 END
        AS unique_values_including_one_null_bucket
FROM customers;
```

The second column illustrates a count **including `NULL` as its own bucket** per a business definition, rather than changing the semantics of `COUNT(DISTINCT email)`. Avoid this pattern when the goal is simply to count valid emails.

### DISTINCT on a Computed Expression

The argument does not have to be a bare column name. It can be an expression:

```sql
-- PostgreSQL:
SELECT
    COUNT(DISTINCT LOWER(email)) AS distinct_lowercase_emails,
    COUNT(DISTINCT NULLIF(TRIM(email), '')) AS distinct_nonblank_emails
FROM customers;
```

`LOWER(email)` transforms values **before checking distinctness**. However, `LOWER` is not equivalent to stripping accents, Unicode normalization, or provider-specific email canonicalization. Apply it only when it aligns with business policy.

`COUNT(DISTINCT expression)` can also count **distinct months** with data, provided the expression includes both year and month rather than only the month number:

```sql
-- PostgreSQL:
SELECT COUNT(DISTINCT DATE_TRUNC('month', created_at))
       AS months_with_orders
FROM orders;
```

This counts distinct month-start timestamps for non-`NULL` `created_at` values. If you only write `COUNT(DISTINCT EXTRACT(MONTH FROM created_at))`, the maximum count is typically 12 and **merges April across multiple years** into a single value; that is not the count of distinct calendar months across multiple years.

## 5. A Small Dataset to Observe All Three COUNT Forms

The example below is for **PostgreSQL**, using a dedicated learning table. The name `sql_count_customers` is chosen to avoid colliding with any business customer table.

### 5.1. Creating the Table

```sql
CREATE TABLE sql_count_customers (
    customer_id   INTEGER PRIMARY KEY,
    region        VARCHAR(20),
    email         VARCHAR(100),
    referral_code VARCHAR(20)
);

INSERT INTO sql_count_customers
    (customer_id, region, email, referral_code)
VALUES
    (1, 'Bắc',   'an@example.test',   'REF-A'),
    (2, 'Bắc',   'binh@example.test', NULL),
    (3, 'Nam',   'an@example.test',   'REF-A'),
    (4, 'Nam',   NULL,                'REF-B'),
    (5, 'Nam',   'chi@example.test',  NULL),
    (6, 'Trung', NULL,                'REF-B'),
    (7, 'Trung', 'dung@example.test', 'REF-C'),
    (8, NULL,    'dung@example.test', NULL);
```

The created data:

| customer_id | region | email | referral_code |
| ---: | --- | --- | --- |
| 1 | Bắc | an@example.test | REF-A |
| 2 | Bắc | binh@example.test | `NULL` |
| 3 | Nam | an@example.test | REF-A |
| 4 | Nam | `NULL` | REF-B |
| 5 | Nam | chi@example.test | `NULL` |
| 6 | Trung | `NULL` | REF-B |
| 7 | Trung | dung@example.test | REF-C |
| 8 | `NULL` | dung@example.test | `NULL` |

This learning dataset **deliberately allows duplicate emails** to demonstrate `DISTINCT`. In a real application, whether email must be a unique key depends on business policy; do not infer that email columns in every system are allowed to have duplicates.

### 5.2. Counting Across the Entire Table

```sql
SELECT
    COUNT(*) AS all_customers,
    COUNT(region) AS customers_with_region,
    COUNT(email) AS customers_with_email,
    COUNT(DISTINCT email) AS different_emails,
    COUNT(referral_code) AS customers_with_referral,
    COUNT(DISTINCT referral_code) AS different_referral_codes,
    COUNT(DISTINCT region) AS different_known_regions
FROM sql_count_customers;
```

Result:

| Result column | Value | Why? |
| --- | ---: | --- |
| `all_customers` | 8 | Eight rows total |
| `customers_with_region` | 7 | Row 8 is missing region |
| `customers_with_email` | 6 | Rows 4 and 6 are missing email |
| `different_emails` | 4 | an, binh, chi, dung |
| `customers_with_referral` | 5 | Rows 1, 3, 4, 6, 7 have referral |
| `different_referral_codes` | 3 | REF-A, REF-B, REF-C |
| `different_known_regions` | 3 | Bắc, Nam, Trung |

On this dataset:

```text
COUNT(*)                = 8
COUNT(email)            = 6
COUNT(DISTINCT email)   = 4
```

The three numbers **8, 6, 4** do not contradict one another: each answers a different question.

## 6. WHERE Applies Before Aggregation

`WHERE` selects **which rows enter the count**. For example:

```sql
SELECT COUNT(*) AS customers_in_nam
FROM sql_count_customers
WHERE region = 'Nam';
```

The result is **3** because the `Nam` region has rows 3, 4, and 5.

```sql
SELECT
    COUNT(*) AS rows_in_nam,
    COUNT(email) AS filled_emails_in_nam,
    COUNT(DISTINCT email) AS unique_emails_in_nam
FROM sql_count_customers
WHERE region = 'Nam';
```

The results are **3, 2, 2**, respectively.

The condition `WHERE region = 'Nam'` does not mean "pass a filter variable into the count function"; it **removes rows from other regions from the query's entire input set**.

### Counting NULL Columns with WHERE

The query:

```sql
SELECT COUNT(*)
FROM sql_count_customers
WHERE email IS NULL;
```

returns **2**: rows 4 and 6. If you write:

```sql
SELECT COUNT(email)
FROM sql_count_customers
WHERE email IS NULL;
```

the result is **0**, because every row passing `WHERE` has `email = NULL`, and `COUNT(email)` does not count `NULL` values.

To count **missing values** without filtering out the other rows, you can use:

```sql
SELECT
    COUNT(*) - COUNT(email) AS missing_email_rows
FROM sql_count_customers;
```

This formula works on the selected row set because every row has either a non-`NULL` `email` or `email IS NULL`.

## 7. GROUP BY Creates Multiple Groups, Each with Its Own COUNT

When using `GROUP BY region`, the DBMS splits rows into groups by `region` and computes `COUNT` **within each group**.

```sql
-- PostgreSQL:
SELECT
    region,
    COUNT(*) AS total_rows,
    COUNT(email) AS emails_present,
    COUNT(DISTINCT email) AS unique_emails
FROM sql_count_customers
GROUP BY region
ORDER BY region NULLS LAST;
```

Result (region order may depend on collation):

| region | total_rows | emails_present | unique_emails |
| --- | ---: | ---: | ---: |
| Bắc | 2 | 2 | 2 |
| Nam | 3 | 2 | 2 |
| Trung | 2 | 1 | 1 |
| `NULL` | 1 | 1 | 1 |

In SQL, rows with `region IS NULL` are placed together into **one `NULL` group** by `GROUP BY`; this differs from `NULL = NULL` comparisons, which evaluate to the logical state UNKNOWN.

### A Table-Wide DISTINCT Count Does Not Equal the Sum of Group DISTINCT Counts

From the table above, the sum of `unique_emails` across the four groups is:

```text
2 + 2 + 1 + 1 = 6
```

Whereas `COUNT(DISTINCT email)` across the **entire table** is only **4**.

Reason: a single value can appear in **multiple groups**. `an@example.test` is in Bắc and Nam; `dung@example.test` is in Trung and the `NULL` region group. Each group computes uniqueness **within its own scope**; summing group-level unique counts can count the same entity multiple times.

This is a common reporting bug when summing "distinct customers per region" to deduce "distinct customers nationwide." To get a global count, you must run `COUNT(DISTINCT ...)` over the **global set**, never sum unique counts unless the groups are strictly disjoint by identifier.

### Grouping by Multiple Columns

```sql
SELECT
    region,
    referral_code,
    COUNT(*) AS row_count
FROM sql_count_customers
GROUP BY region, referral_code
ORDER BY region NULLS LAST, referral_code NULLS LAST;
```

Each group is defined by the **combination** `(region, referral_code)`. `COUNT(*)` returns the number of rows in that combination. Do not confuse `GROUP BY region, referral_code` with `COUNT(DISTINCT region, referral_code)` — the two operations serve different purposes, and multi-column `DISTINCT` support depends on the SQL dialect.

## 8. HAVING Filters Groups After COUNT Is Computed

`WHERE` cannot directly reference aggregate functions from the same query level to select groups, because `WHERE` runs **before** grouping/aggregation. When you need to keep only groups with a sufficiently large row or value count, use `HAVING`.

```sql
SELECT
    region,
    COUNT(*) AS total_rows
FROM sql_count_customers
GROUP BY region
HAVING COUNT(*) >= 2
ORDER BY region;
```

The result contains Bắc (2), Nam (3), and Trung (2); the `NULL` region group has 1 row and is excluded.

You can place `COUNT(DISTINCT ...)` in `HAVING`:

```sql
SELECT
    region,
    COUNT(DISTINCT email) AS unique_emails
FROM sql_count_customers
GROUP BY region
HAVING COUNT(DISTINCT email) >= 2
ORDER BY region;
```

The result contains Bắc and Nam.

### WHERE and HAVING Are Not Arbitrarily Interchangeable

```sql
SELECT
    region,
    COUNT(*) AS paid_row_count
FROM transactions
WHERE status = 'PAID'
GROUP BY region
HAVING COUNT(*) >= 10;
```

This SQL query:

1. Filters for paid transactions.
2. Groups by region.
3. Counts paid rows in each group.
4. Keeps regions with at least 10 paid transactions.

If you omit `WHERE`, `COUNT(*)` counts other statuses as well. Confusing `HAVING` with `WHERE` can completely change the meaning of the report.

## 9. Conditional COUNT: FILTER and CASE WHEN

Sometimes you need to compute **multiple conditional counts in a single report row** instead of running separate `WHERE` queries.

### PostgreSQL: FILTER Syntax

PostgreSQL supports `FILTER (WHERE ...)` for aggregates:

```sql
SELECT
    COUNT(*) AS all_customers,
    COUNT(*) FILTER (WHERE region = 'Nam') AS customers_in_nam,
    COUNT(*) FILTER (WHERE email IS NULL) AS missing_emails,
    COUNT(email) FILTER (WHERE region = 'Nam') AS filled_emails_in_nam,
    COUNT(DISTINCT email) FILTER (WHERE region = 'Nam')
        AS unique_emails_in_nam
FROM sql_count_customers;
```

The results are **8, 3, 2, 2, 2**, respectively.

`FILTER` filters only **the input to that specific aggregate function**, rather than excluding rows from the entire query like `WHERE`. This lets you place multiple conditions in a single `SELECT`.

### A More Portable Approach Across DBMSs: COUNT(CASE WHEN ...)

Many DBMSs support a `CASE` expression inside `COUNT`:

```sql
SELECT
    COUNT(*) AS all_customers,
    COUNT(CASE WHEN region = 'Nam' THEN 1 END)
        AS customers_in_nam,
    COUNT(CASE WHEN email IS NULL THEN 1 END)
        AS missing_emails,
    COUNT(CASE WHEN region = 'Nam' THEN email END)
        AS filled_emails_in_nam,
    COUNT(DISTINCT CASE WHEN region = 'Nam' THEN email END)
        AS unique_emails_in_nam
FROM sql_count_customers;
```

How it works:

- `CASE WHEN condition THEN 1 END` returns `1` when true, and `NULL` otherwise because there is no `ELSE`.
- `COUNT(...)` counts only non-`NULL` values, behaving like a conditional count.
- `THEN email` counts only non-`NULL` emails within the matching rows; `NULL` emails are still ignored.
- `DISTINCT CASE WHEN ...` counts distinct emails among rows matching the condition.

**A very common mistake:**

```sql
-- Wrong if the goal is to count only region = 'Nam':
SELECT COUNT(CASE WHEN region = 'Nam' THEN 1 ELSE 0 END)
FROM sql_count_customers;
```

This query returns **8**, not 3, because both `1` and `0` are non-`NULL`, so all eight rows are counted.

If you use `CASE ... ELSE 0`, use `SUM` instead:

```sql
SELECT
    SUM(CASE WHEN region = 'Nam' THEN 1 ELSE 0 END)
        AS customers_in_nam
FROM sql_count_customers;
```

On a non-empty table, the result is 3. However, when **the input set is completely empty**, `SUM(...)` typically returns `NULL`, whereas `COUNT(CASE WHEN ... THEN 1 END)` returns **0**. If you need 0 in all cases, you can use `COALESCE(SUM(...), 0)` according to engine rules.

### Counting Two Independent Statuses in One Query

```sql
SELECT
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_count,
    COUNT(*) FILTER (WHERE status = 'CANCELLED') AS cancelled_count,
    COUNT(*) FILTER (WHERE status IS NULL) AS missing_status_count
FROM orders;
```

This is **PostgreSQL** syntax; in SQL Server or MySQL, you can write the corresponding `COUNT(CASE ...)` expressions. When reading the numbers, remember that other statuses may exist besides the two specified, so the sum of conditional counts **does not necessarily equal** `COUNT(*)`.

## 10. COUNT and JOIN: Why It Is Easy to Miscount Entities

When joining tables with a **one-to-many** relationship, a parent row can appear multiple times in the result. `COUNT(*)` counts **rows in the post-JOIN result**, not automatically the number of parent entities.

For example, an order can contain multiple line items.

### 10.1. Creating PostgreSQL Practice Data

```sql
CREATE TABLE sql_count_orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
);

CREATE TABLE sql_count_items (
    item_id   INTEGER PRIMARY KEY,
    order_id  INTEGER NOT NULL
        REFERENCES sql_count_orders(order_id),
    sku       VARCHAR(30) NOT NULL
);

INSERT INTO sql_count_orders (order_id, customer_id)
VALUES
    (101, 1),
    (102, 1),
    (103, 3),
    (104, 5);

INSERT INTO sql_count_items (item_id, order_id, sku)
VALUES
    (1001, 101, 'SKU-A'),
    (1002, 101, 'SKU-B'),
    (1003, 102, 'SKU-A'),
    (1004, 102, 'SKU-C'),
    (1005, 104, 'SKU-C'),
    (1006, 104, 'SKU-D'),
    (1007, 104, 'SKU-D');
```

There are **4 orders**, **7 item rows**, and order `103` has no items yet.

### 10.2. LEFT JOIN Preserves Orders Without Items

```sql
SELECT
    o.order_id,
    i.item_id,
    i.sku
FROM sql_count_orders AS o
LEFT JOIN sql_count_items AS i
    ON i.order_id = o.order_id
ORDER BY o.order_id, i.item_id;
```

The result has **8 rows**:

- Order 101 produces 2 rows (2 items).
- Order 102 produces 2 rows.
- Order 103 produces **1 row** with `i` columns as `NULL` because it has no items.
- Order 104 produces 3 rows.

If you write:

```sql
SELECT
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS order_ids_after_join,
    COUNT(i.item_id) AS actual_item_rows,
    COUNT(DISTINCT o.order_id) AS distinct_orders,
    COUNT(DISTINCT o.customer_id) AS distinct_customers
FROM sql_count_orders AS o
LEFT JOIN sql_count_items AS i
    ON i.order_id = o.order_id;
```

the result is:

| Column | Result | Meaning |
| --- | ---: | --- |
| `joined_rows` | 8 | All rows after LEFT JOIN |
| `order_ids_after_join` | 8 | Left-side order IDs repeated per item |
| `actual_item_rows` | 7 | Actual items; the itemless row has `i.item_id = NULL` |
| `distinct_orders` | 4 | Four distinct orders |
| `distinct_customers` | 3 | Three customers with orders: 1, 3, 5 |

**Easy rule to remember:** after a `LEFT JOIN`, `COUNT(*)` includes rows where "no right-side match was found"; `COUNT(right_table.primary_key)` counts only rows that actually have a right-side record when that primary key is non-`NULL`; `COUNT(DISTINCT left_table.id)` counts unique left-side entities in the result.

### 10.3. Counting Items per Order

```sql
SELECT
    o.order_id,
    COUNT(i.item_id) AS item_count,
    COUNT(DISTINCT i.sku) AS different_sku_count
FROM sql_count_orders AS o
LEFT JOIN sql_count_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Result:

| order_id | item_count | different_sku_count |
| ---: | ---: | ---: |
| 101 | 2 | 2 |
| 102 | 2 | 2 |
| 103 | 0 | 0 |
| 104 | 3 | 2 |

Order 104 has two items with `SKU-D`, so `COUNT(i.item_id) = 3` while `COUNT(DISTINCT i.sku) = 2`.

If you wrote `COUNT(*)` instead of `COUNT(i.item_id)` in the `LEFT JOIN` query, order 103 would show **1** even though it has no items. This is one of the most common `COUNT` bugs in parent-child reporting.

### 10.4. INNER JOIN Can Drop Parents Without Children

```sql
SELECT COUNT(DISTINCT o.order_id)
FROM sql_count_orders AS o
JOIN sql_count_items AS i
    ON i.order_id = o.order_id;
```

The result drops to **3** because `INNER JOIN` excludes order 103. If the question is "how many orders have at least one item?", 3 is right. If the question is "how many orders exist in total?", count directly on `sql_count_orders` or use an appropriate `LEFT JOIN`.

**Fixing counts with DISTINCT does not always fit every goal.** `COUNT(DISTINCT order_id)` can mask JOIN row multiplication, but if the goal is to **count items**, event records, or total quantities, you must choose the right key/expression rather than slapping `DISTINCT` on arbitrarily.

### 10.5. Joining Multiple One-to-Many Relationships Can Cause Multiplicative Expansion

Suppose each order has multiple line items and multiple payment records. Joining both child tables directly means an order with 3 items and 2 payments generates **6 joined rows**. In that case:

```sql
-- Query structure illustration; do not run without creating the payments table.
SELECT
    o.order_id,
    COUNT(i.item_id) AS item_rows_after_join,
    COUNT(p.payment_id) AS payment_rows_after_join
FROM orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.order_id
LEFT JOIN payments AS p ON p.order_id = o.order_id
GROUP BY o.order_id;
```

could count **each item twice** and **each payment three times**. If the IDs are unique, `COUNT(DISTINCT i.item_id)` and `COUNT(DISTINCT p.payment_id)` can solve **two distinct counts**; however, if you also need `SUM(amount)` or complex multi-table logic, a safer approach is usually to **aggregate each child table first, then JOIN the results**:

```sql
WITH item_counts AS (
    SELECT order_id, COUNT(*) AS item_count
    FROM order_items
    GROUP BY order_id
),
payment_counts AS (
    SELECT order_id, COUNT(*) AS payment_count
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.item_count, 0) AS item_count,
    COALESCE(p.payment_count, 0) AS payment_count
FROM orders AS o
LEFT JOIN item_counts AS i ON i.order_id = o.order_id
LEFT JOIN payment_counts AS p ON p.order_id = o.order_id;
```

Each CTE produces **one row per `order_id`** before joining to the parent table, avoiding the Cartesian product caused by joining child tables prior to counting.

## 11. Multi-Column COUNT(DISTINCT): Syntax Is Not Fully Portable

When counting **distinct combinations of two columns**, such as `(region, referral_code)` pairs, you must distinguish **a single expression** from **multiple expressions**.

`COUNT(DISTINCT expression)` generally accepts a single expression; different DBMSs extend it differently:

| DBMS | Common way to count multi-column combinations |
| --- | --- |
| **PostgreSQL** | `COUNT(DISTINCT (col_a, col_b))` uses **a single row-value expression**; watch out for its `NULL` semantics |
| **MySQL / MariaDB** | `COUNT(DISTINCT col_a, col_b)` is a dialect-specific **multi-expression** syntax; combinations with `NULL` components are typically not counted |
| **SQL Server** | `COUNT(DISTINCT expression)` takes one expression; use a `SELECT DISTINCT col_a, col_b` subquery to count pairs |
| **SQLite** | `COUNT(DISTINCT expression)` takes one expression; use a `SELECT DISTINCT col_a, col_b` subquery |
| **Oracle Database** | For portable multi-column counting, use a `SELECT DISTINCT col_a, col_b` subquery |

### Portable Approach Across Engines: SELECT DISTINCT in a Subquery

If you want to count **every `(region, referral_code)` combination, including `NULL` as a distinct group value**, you can write:

```sql
SELECT COUNT(*) AS distinct_pairs
FROM (
    SELECT DISTINCT region, referral_code
    FROM sql_count_customers
) AS pairs;
```

In the PostgreSQL sample dataset, the pairs are:

```text
('Bắc',   'REF-A')
('Bắc',    NULL)
('Nam',   'REF-A')
('Nam',   'REF-B')
('Nam',    NULL)
('Trung', 'REF-B')
('Trung', 'REF-C')
(NULL,     NULL)
```

Result: `distinct_pairs = 8`. This counts **the rows in the set of unique pairs**, including pairs containing `NULL` per SQL's `DISTINCT` rules.

If the goal is to **count only complete pairs where both values are present**, filter out `NULL` **before `DISTINCT`**:

```sql
SELECT COUNT(*) AS distinct_complete_pairs
FROM (
    SELECT DISTINCT region, referral_code
    FROM sql_count_customers
    WHERE region IS NOT NULL
      AND referral_code IS NOT NULL
) AS pairs;
```

The result is **5** on the sample dataset: `(Bắc, REF-A)`, `(Nam, REF-A)`, `(Nam, REF-B)`, `(Trung, REF-B)`, `(Trung, REF-C)`.

Both queries are correct, yet they answer **two different definitions** of a "valid combination."

### PostgreSQL Row Expressions and NULL

PostgreSQL allows a **row expression** inside `COUNT(DISTINCT ...)`:

```sql
-- PostgreSQL:
SELECT COUNT(DISTINCT (region, referral_code)) AS distinct_pairs
FROM sql_count_customers;
```

Here, parentheses `(region, referral_code)` construct a **row/composite value**, not two separate arguments like MySQL syntax. A row value containing a `NULL` component has specific rules for when it evaluates as `NULL` and how it aggregates, so **do not assume** `COUNT(DISTINCT (a,b))` behaves like `COUNT(DISTINCT a)` or automatically drops every row with a `NULL` field.

When learning or writing cross-engine SQL, the clearest approach is a **`SELECT DISTINCT` subquery** with `IS NOT NULL` filters if the business requires complete key tuples.

### MySQL/MariaDB Multi-Argument Form

```sql
-- MySQL / MariaDB:
SELECT COUNT(DISTINCT region, referral_code) AS complete_pairs
FROM sql_count_customers;
```

In MySQL/MariaDB, the multi-argument distinct count typically counts only tuples **with no `NULL` components**. Thus, this example is closer in meaning to the subquery that **excludes `NULL` in both columns**, not the subquery that counts `NULL` buckets.

**Do not copy `COUNT(DISTINCT a, b)` directly to PostgreSQL, SQL Server, or SQLite** assuming identical behavior.

### Avoid Concatenating Two Columns to Fake a Key Tuple

The following approach is semantically unsafe:

```sql
-- DO NOT use this to count pairs:
SELECT COUNT(DISTINCT col_a || col_b)
FROM some_table;
```

For example, `('ab','c')` and `('a','bc')` both concatenate to `'abc'`, so they get counted as **one** even though they are two different pairs. Adding a separator does not fully solve it if data can contain the separator itself, or when `NULL` and collation alter the result. Use `SELECT DISTINCT col_a, col_b` in a subquery to preserve column boundaries and types.

## 12. COUNT(DISTINCT) Is Affected by Data Types and Collation

`DISTINCT` must decide when **two expression results are considered equal**. Several factors matter:

- **Collation:** string comparison rules can be case-sensitive or case-insensitive, accent-sensitive or accent-insensitive, or language-specific.
- **Data type:** the number `1` and string `'1'` are not necessarily treated as the same value; check the expression's post-conversion type.
- **Text normalization:** `'Café'` and `'cafe'` may be considered equal or distinct depending on collation/processing policy.
- **Expressions inside `COUNT`:** `LOWER(name)`, `TRIM(name)`, or `CAST(value AS ...)` transform values **before** the distinct step.
- **NULL:** `COUNT(DISTINCT expression)` ignores any row where the *expression result* is `NULL`.

Example:

```sql
-- PostgreSQL:
SELECT
    COUNT(DISTINCT email) AS raw_distinct,
    COUNT(DISTINCT LOWER(TRIM(email))) AS normalized_distinct
FROM sql_count_customers;
```

On the sample dataset, all emails are already lowercase without extra whitespace, so both numbers are equal. On real data, they can differ.

**Do not blindly apply lossy normalization.** For case-sensitive business codes, `LOWER` can merge genuinely distinct identifiers. For accented names or places, stripping accents or accent-insensitive comparison may suit search, but not necessarily **counting unique entities**.

If the goal is to count **unique users**, it is best to use a **user identifier key** with well-defined semantics (such as `user_id`) rather than mutable or colliding fields like display names or emails.

## 13. Empty Sets, GROUP BY, and COUNT Return Types

### No Rows Match WHERE

```sql
SELECT
    COUNT(*) AS total,
    COUNT(email) AS known_email,
    COUNT(DISTINCT email) AS different_emails
FROM sql_count_customers
WHERE customer_id < 0;
```

Because no row has `customer_id < 0`, an aggregate query **without `GROUP BY`** returns **one row** with all three values equal to **0**.

This is characteristic of `COUNT`. By contrast, functions like `SUM`, `AVG`, `MIN`, and `MAX` on an empty set normally return `NULL`, not 0.

```sql
-- PostgreSQL:
SELECT
    COUNT(*) AS row_count,
    SUM(customer_id) AS sum_of_ids
FROM sql_count_customers
WHERE customer_id < 0;
```

Result: `row_count = 0`, `sum_of_ids = NULL`.

### GROUP BY on an Empty Set

```sql
SELECT region, COUNT(*) AS total
FROM sql_count_customers
WHERE customer_id < 0
GROUP BY region;
```

This query returns **0 rows**, not one row with `region = NULL` and `total = 0`. No groups are generated from data completely filtered out by `WHERE`.

Distinguish **a group with rows where all emails are NULL** from **no group at all**:

- Group with 5 rows, all emails `NULL`: `COUNT(*) = 5`, `COUNT(email) = 0`.
- No rows belonging to a group: when running `GROUP BY` directly on that data, the group simply **does not appear**.

When you want to show categories with no data, put the catalog table on the left with a `LEFT JOIN`, and count **the right-side data key**, not `*`.

### Return Numeric Types and Limits

`COUNT` returns an integer, though the **return type** varies:

- **PostgreSQL:** `COUNT(*)` and `COUNT(expression)` return `bigint`.
- **SQL Server:** `COUNT` returns `int` (limit roughly 2.1 billion); `COUNT_BIG` returns `bigint` for larger counts. Overflow behavior of `COUNT` can depend on session settings.
- **MySQL/MariaDB:** `COUNT` returns a large-capacity integer type per the engine.
- **SQLite:** `COUNT` returns an integer, bounded by SQLite's integer representation.
- **Oracle:** `COUNT` returns a numeric type per Oracle rules (e.g., `NUMBER`).

When mapping `COUNT` results to Java/JDBC or an API, use a sufficiently wide numeric type such as `long`/`Long` when data may grow large, especially if the DBMS returns `bigint`.

## 14. COUNT(*) Is Not Always Constant-Time

A query like `SELECT COUNT(*) FROM large_table` looks simple, yet on many DBMSs there is no precomputed "exact visible row count" ready to return instantly.

### Why Reading Data or Indexes Is Needed

In DBMSs with **MVCC (multiversion concurrency control)** such as PostgreSQL, different transactions can see different snapshots. A newly inserted or deleted row may be **visible to one transaction but not yet visible to another**. Consequently, counting exact rows for a snapshot often requires checking which rows are **visible** within the query's scope.

`COUNT(*)` can be optimized using indexes, index-only scans, or statistics depending on the engine and conditions, but you should not assume it always returns straight from metadata like `SELECT 42`.

### COUNT(DISTINCT) Usually Has Extra Cost

`COUNT(DISTINCT email)` must identify distinct values. The engine may use:

- **Hash aggregate** to track seen values.
- **Sort/unique aggregate** to sort or deduplicate.
- An index matching the expression and filters, if optimizable.
- Temporary memory or disk spill space when the distinct set is very large.

The exact plan depends on the DBMS, statistics, data distribution, cardinality, and query shape. Never claim `COUNT(DISTINCT col)` is always slower or always faster than `COUNT(*)` — the two operations do different work, and cost depends on context.

### EXPLAIN in PostgreSQL

```sql
EXPLAIN
SELECT COUNT(*)
FROM sql_count_customers;

EXPLAIN
SELECT COUNT(DISTINCT email)
FROM sql_count_customers;

EXPLAIN
SELECT region, COUNT(*)
FROM sql_count_customers
GROUP BY region;
```

Since our learning table has eight rows, the planner will likely choose a sequential scan, which is normal. On large tables, inspect `EXPLAIN (ANALYZE, BUFFERS)` on **`SELECT` queries** in an appropriate environment to understand execution time and memory buffer accesses; remember `ANALYZE` **actually executes the query**.

Exact counting can be slow with large `JOIN`s, complex `WHERE` predicates, or `DISTINCT` on unindexed expressions. When you only need to know **whether at least one matching row exists**, `EXISTS` usually expresses the intent better than computing a full `COUNT(*)`:

```sql
-- PostgreSQL:
SELECT EXISTS (
    SELECT 1
    FROM sql_count_customers
    WHERE email = 'an@example.test'
) AS email_exists;
```

`EXISTS` only needs to verify that at least one matching row exists; many engines can short-circuit early. If the goal is a **full count**, keep using `COUNT`.

## 15. COUNT in a Window Function: Keeping Detail Rows

`COUNT` can also be used with `OVER (...)` to return counts **on each detail row**, rather than collapsing into a summary row.

```sql
-- PostgreSQL:
SELECT
    customer_id,
    region,
    email,
    COUNT(*) OVER () AS total_rows_in_result,
    COUNT(*) OVER (PARTITION BY region) AS rows_in_region,
    COUNT(email) OVER (PARTITION BY region) AS filled_emails_in_region
FROM sql_count_customers
ORDER BY customer_id;
```

In this example:

- There are still **eight result rows**, each corresponding to one customer.
- `COUNT(*) OVER ()` shows 8 on every row (since there is no `WHERE`).
- `COUNT(*) OVER (PARTITION BY region)` shows 2, 3, 2, or 1 by region.
- `COUNT(email) OVER (PARTITION BY region)` counts non-`NULL` emails within each partition.

**Do not confuse window COUNT with GROUP BY:** `GROUP BY` collapses multiple rows into one row per group; `OVER` preserves detail rows and attaches the window calculation.

`COUNT(DISTINCT email) OVER (...)` **is not supported uniformly across all DBMSs** (for instance, PostgreSQL does not support `DISTINCT` inside an aggregate used directly as a window function). To attach the distinct email count per region to each row, you can typically aggregate in a subquery/CTE and `JOIN` it back.

### COUNT(*) OVER() Combined with LIMIT/OFFSET

A common pattern is:

```sql
-- PostgreSQL:
SELECT
    customer_id,
    email,
    COUNT(*) OVER () AS total_filtered_rows
FROM sql_count_customers
WHERE region = 'Nam'
ORDER BY customer_id
LIMIT 2 OFFSET 0;
```

This returns the first two rows in `Nam`, while `total_filtered_rows` on each row is **3**, not 2: window functions are evaluated on the row set after `WHERE` and before `LIMIT/OFFSET` slices the page at that query level.

However, if `OFFSET` goes past the end of the set and the page returns **0 rows**, there will be no row to carry `total_filtered_rows`. If an API always needs the total even on an empty page, a separate `COUNT` query or another strategy may be needed.

Additionally, computing a window total can force the DBMS to process more rows than a query that only fetches the first page; check the execution plan on large datasets.

## 16. Syntax Differences Across DBMSs

Most DBMSs support the three basic forms:

```sql
COUNT(*)
COUNT(column_name)
COUNT(DISTINCT expression)
```

However, extended syntax and value rules require attention:

| DBMS | Key points to remember |
| --- | --- |
| **PostgreSQL** | `COUNT` returns `bigint`; supports `FILTER (WHERE ...)`, `OVER` aggregates, and row expressions `COUNT(DISTINCT (a,b))`; `DISTINCT` in window `COUNT` is not directly supported |
| **MySQL/MariaDB** | Supports `COUNT(DISTINCT a,b)` for non-`NULL` multi-expression tuples; string comparison rules depend on collation |
| **SQL Server** | Provides `COUNT_BIG` for very large row counts; `COUNT(DISTINCT expression)` takes a single expression; multi-column counting uses a `SELECT DISTINCT` subquery |
| **SQLite** | `COUNT(*)` and `COUNT(x)`; `COUNT(DISTINCT x)` takes a single expression; use a subquery to count pairs |
| **Oracle Database** | Supports `COUNT(*)`/`COUNT(expr)`/`COUNT(DISTINCT expr)`; empty strings are typically treated as `NULL`, affecting `COUNT` on text columns |

### SQL Server: COUNT_BIG

```sql
-- SQL Server:
SELECT
    COUNT(*) AS row_count_int,
    COUNT_BIG(*) AS row_count_bigint
FROM dbo.customers;
```

When a table may exceed the `int` limit, `COUNT_BIG` explicitly requests the wider return type.

### MySQL/MariaDB: Multiple Expressions with DISTINCT

```sql
-- MySQL / MariaDB:
SELECT COUNT(DISTINCT region, referral_code) AS complete_unique_pairs
FROM sql_count_customers;
```

Do not assume this counts groups containing `NULL` as valid pairs; it follows the engine's multi-expression semantics. SQL Server and SQLite do not accept this syntax for counting two-column tuples.

### SQLite: Subquery for Multiple Columns

```sql
-- SQLite:
SELECT COUNT(*) AS distinct_pairs
FROM (
    SELECT DISTINCT region, referral_code
    FROM sql_count_customers
) AS pairs;
```

This clearly respects each column's boundaries. If you do not want to count pairs with `NULL`, add `WHERE region IS NOT NULL AND referral_code IS NOT NULL` inside the subquery.

### Oracle: NULL and Empty Strings

```sql
-- Oracle (FROM DUAL required in many versions for tableless queries):
SELECT COUNT(*) AS total_rows
FROM some_table;
```

In Oracle, `VARCHAR2` columns containing empty strings are generally treated as `NULL`. Therefore, a system migrating data containing many `''` values from PostgreSQL or SQL Server to Oracle may observe different `COUNT(text_column)` results. Do not tweak the `COUNT` formula to "fix" numbers before thoroughly understanding the data and engine rules.

## 17. Designing COUNT Reports to Match Business Questions

A request like "how many customers?" can have multiple interpretations:

| Business question | Suggested expression | What to clarify |
| --- | --- | --- |
| How many customer records exist? | `COUNT(*)` from customers table | Does one row truly correspond to one customer? |
| How many records have an email entered? | `COUNT(email)` | Are empty strings or whitespace considered "entered"? |
| How many different emails exist? | `COUNT(DISTINCT email)` | How should case, normalization, and collation behave? |
| How many **unique** customers made purchases? | `COUNT(DISTINCT customer_id)` from orders | Does `customer_id` accurately represent a single customer? |
| How many orders have items? | `COUNT(DISTINCT o.order_id)` after INNER JOIN to items, or `EXISTS` | Do you want orders with at least one item, or total items? |
| How many items are in each order, including empty orders? | `COUNT(i.item_id)` on LEFT JOIN then `GROUP BY order_id` | Is the item key `NOT NULL`? |
| How many statuses are missing? | `COUNT(*) - COUNT(status)` or `COUNT(CASE WHEN status IS NULL THEN 1 END)` | Should empty strings count as missing? |
| How many distinct tenant–project code pairs exist? | Subquery `SELECT DISTINCT tenant_id, project_code` then `COUNT(*)` | Should tuples with `NULL` components be counted? |

If the counted column belongs to the child table of a `LEFT JOIN`, choose `COUNT(child.primary_key)` when you want to **count actually existing child records**, rather than reaching for `COUNT(*)` by reflex.

If you are counting "unique entities," use **the business identifier key**. `DISTINCT` is a value-deduplication mechanism, not a tool that automatically knows which two rows represent the same person, product, or transaction.

## 18. Self-Practice Exercises on PostgreSQL

The exercises below use the two table sets `sql_count_customers` and `sql_count_orders`/`sql_count_items` from Sections 5 and 10. If you dropped the tables, recreate them before practicing.

### Exercise 1 — Distinguish the Three Counting Forms

On `sql_count_customers`, predict the result:

```sql
SELECT
    COUNT(*) AS a,
    COUNT(email) AS b,
    COUNT(DISTINCT email) AS c
FROM sql_count_customers;
```

Explain the three numbers using the provided rows and values.

### Exercise 2 — Count People Without an Email

Write **two ways** to count customers with `email IS NULL`: one using `WHERE`, and one using only two `COUNT` functions over the entire table.

### Exercise 3 — Count by Region

Write a query returning `region`, row count, non-`NULL` email count, and distinct email count. Explain why summing distinct emails per region can exceed the table-wide distinct email count.

### Exercise 4 — Pick the Right COUNT After LEFT JOIN

Using `sql_count_orders` and `sql_count_items`, predict:

```sql
SELECT
    COUNT(*) AS a,
    COUNT(o.order_id) AS b,
    COUNT(i.item_id) AS c,
    COUNT(DISTINCT o.order_id) AS d
FROM sql_count_orders AS o
LEFT JOIN sql_count_items AS i
    ON i.order_id = o.order_id;
```

Why do neither `a` nor `b` represent the **number of distinct orders** in this example?

### Exercise 5 — Orders Without Items

Write a SQL query to find orders with **0 line items**, without losing orders due to an `INNER JOIN`. You can use `LEFT JOIN + GROUP BY + HAVING COUNT(i.item_id) = 0` or `NOT EXISTS`.

### Exercise 6 — Multi-Column COUNT(DISTINCT)

Count two types of combinations on `sql_count_customers`:

1. Total distinct `(region, referral_code)` pairs, **including pairs with NULL**.
2. Distinct pairs **with both values present**.

Write portable SQL using a subquery and clearly explain why the two numbers differ.

### Exercise 7 — Conditional COUNT

Write a query returning simultaneously the number of customers in the `Nam` region, the number of customers with `NULL` email, and the number of unique emails in `Nam`. Try both `FILTER` (PostgreSQL) and `COUNT(CASE WHEN ...)`. What happens if you add `ELSE 0` inside `COUNT(CASE ...)`?

### Exercise 8 — Counting Active Days

An `events` table has a nullable `occurred_at TIMESTAMP` column. The requirement is the **number of distinct calendar days** with events, based on the timestamp stored in the column. Write a PostgreSQL query and explain why `COUNT(DISTINCT EXTRACT(DAY FROM occurred_at))` is wrong when data spans multiple months.

### Exercise 9 — Evaluating COUNT and Performance

A dashboard has two indicators: "is there at least one failed transaction?" and "exactly how many failed transactions are there?" Choose `EXISTS` or `COUNT(*)` for each question and explain why. On a large table, how might the query plans differ?

### Answer Hints

**Exercise 1:** `a=8`, `b=6`, `c=4`. `COUNT(*)` counts rows; `COUNT(email)` skips the two `NULL` rows; `COUNT(DISTINCT email)` additionally removes two duplicate occurrences of known emails.

**Exercise 2:**

```sql
SELECT COUNT(*) AS missing_emails
FROM sql_count_customers
WHERE email IS NULL;

SELECT COUNT(*) - COUNT(email) AS missing_emails
FROM sql_count_customers;
```

Both return **2**.

**Exercise 3:**

```sql
SELECT
    region,
    COUNT(*) AS rows_in_region,
    COUNT(email) AS emails_present,
    COUNT(DISTINCT email) AS unique_emails
FROM sql_count_customers
GROUP BY region;
```

One email can appear across multiple regions; each region counts it separately, whereas the table-wide count includes that value only once.

**Exercise 4:** `a=8`, `b=8`, `c=7`, `d=4`. After `LEFT JOIN`, orders with multiple items produce multiple rows, while an order without items still produces one row with `i` columns set to `NULL`.

**Exercise 5:**

```sql
SELECT o.order_id
FROM sql_count_orders AS o
LEFT JOIN sql_count_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id
HAVING COUNT(i.item_id) = 0;
```

Result: **order_id = 103**.

**Exercise 6:**

```sql
-- Including pairs with NULL components:
SELECT COUNT(*)
FROM (
    SELECT DISTINCT region, referral_code
    FROM sql_count_customers
) AS pairs;

-- Only pairs with both values present:
SELECT COUNT(*)
FROM (
    SELECT DISTINCT region, referral_code
    FROM sql_count_customers
    WHERE region IS NOT NULL AND referral_code IS NOT NULL
) AS pairs;
```

The two results are **8** and **5**, respectively.

**Exercise 7:** PostgreSQL approach:

```sql
SELECT
    COUNT(*) FILTER (WHERE region = 'Nam') AS nam_rows,
    COUNT(*) FILTER (WHERE email IS NULL) AS missing_emails,
    COUNT(DISTINCT email) FILTER (WHERE region = 'Nam') AS nam_unique_emails
FROM sql_count_customers;
```

Results: **3, 2, 2**. If `COUNT(CASE WHEN ... THEN 1 END)` is changed to `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)`, non-matching rows also return a non-`NULL` value and get counted.

**Exercise 8:**

```sql
-- PostgreSQL: count calendar dates represented in TIMESTAMP.
SELECT COUNT(DISTINCT occurred_at::date) AS days_with_events
FROM events;
```

`EXTRACT(DAY FROM occurred_at)` returns only the day of the month from `1` to `31`, so it merges the 5th of multiple months together.

**Exercise 9:** Use `EXISTS` for whether a failed transaction exists, and `COUNT(*)` for the exact count. `EXISTS` can stop as soon as one matching row is found; `COUNT(*)` must verify the exact count of all rows visible to the query.

### Cleaning Up Practice Data

Run only after finishing the lesson and confirming that you created these tables yourself in a test database:

```sql
DROP TABLE sql_count_items;
DROP TABLE sql_count_orders;
DROP TABLE sql_count_customers;
```

Drop the items table before the orders table because items has a foreign key referencing orders. Never run `DROP` on a production database or shared tables.

## 19. Summary: Choosing COUNT Based on the Question

Before writing a count, verify:

1. **What unit are you counting?** SQL rows, entered emails, unique users, orders, or items?
2. **What does `NULL` mean?** Should a missing value be counted, and is an empty string considered missing?
3. **Do duplicate values represent the same entity?** If you need "unique," choose the right business identifier key/expression.
4. **How is the input set formed?** Are `WHERE`, `GROUP BY`, and `JOIN` increasing or reducing the row count?
5. **Is the counting scope global or per group?** Do not sum `COUNT(DISTINCT ...)` across groups if an entity can appear in multiple groups.
6. **Do you need multiple conditions in one query?** Use `FILTER` where supported or `COUNT(CASE WHEN ... THEN ... END)`.
7. **Is the dataset large or concurrently modified?** Check the query plan and snapshot behavior; never assume `COUNT` is always free or time-invariant.

**Quick rule of thumb:** `COUNT(*)` counts **rows**; `COUNT(column)` counts **non-`NULL` values**; `COUNT(DISTINCT expression)` counts **distinct non-`NULL` values**. Whenever a result looks unexpected, first check the row set **after JOIN/WHERE**, the `NULL` policy, and how equality is defined for a value.
