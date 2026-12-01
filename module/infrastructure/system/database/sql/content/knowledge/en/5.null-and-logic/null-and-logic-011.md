# Special Cases of NULL in IN and NOT IN

In SQL, the `IN` and `NOT IN` expressions check whether a value belongs to a set of values. The syntax looks simple:

```sql
WHERE status IN ('ACTIVE', 'PENDING')

WHERE customer_id NOT IN (SELECT customer_id FROM blocked_customers)
```

Yet when **`NULL`** appears, the outcome can contradict intuition. In particular, a `NOT IN` query can **return zero rows** even when values are clearly absent from the list. This is a consequence of **three-valued logic** in SQL.

This lesson focuses on the special cases of `NULL` with `IN` and `NOT IN`: when the left-hand value is `NULL`, when a right-hand element is `NULL`, when a subquery returns `NULL`, empty lists, and how to use `NOT EXISTS` when testing for non-existence. The SQL snippets use standard syntax; PostgreSQL-specific casts like `NULL::integer` are noted explicitly.

## 1. Reviewing the Meaning of NULL and Three-Valued Logic

In SQL, `NULL` indicates **no defined value** at the time data is evaluated; depending on context, it can mean unknown, unentered, or not applicable. It is **not synonymous** with the number `0`, the empty string `''`, or the word `'NULL'` inside a character string.

Most standard comparisons with `NULL` do not yield `TRUE` or `FALSE`, returning **`UNKNOWN`** instead. In query output, the logical value `UNKNOWN` is typically represented by SQL `NULL`.

```sql
SELECT
    2 = 2       AS bang_nhau,       -- TRUE
    2 = 3       AS khac_nhau,      -- FALSE
    2 = NULL    AS so_sanh_null,   -- NULL/UNKNOWN
    NULL = NULL AS hai_null;       -- NULL/UNKNOWN
```

Therefore, you cannot use `= NULL` to find missing values:

```sql
-- Wrong intent: condition cannot be TRUE when value is NULL.
SELECT *
FROM customers
WHERE email = NULL;

-- Correct: test whether a value is present or absent.
SELECT *
FROM customers
WHERE email IS NULL;
```

SQL has **three logical outcomes**, not just two:

| Logical Value | Meaning |
| --- | --- |
| `TRUE` | The condition is satisfied. |
| `FALSE` | The condition is not satisfied. |
| `UNKNOWN` | Truth or falsehood cannot be determined from current values, usually due to `NULL`. |

### 1.1. NOT Does Not Turn UNKNOWN into TRUE

| `p` | `NOT p` |
| --- | --- |
| `TRUE` | `FALSE` |
| `FALSE` | `TRUE` |
| `UNKNOWN` | `UNKNOWN` |

This is the key to understanding `NOT IN`: if `IN` evaluates to `UNKNOWN`, wrapping it in `NOT` still produces `UNKNOWN`, **not `TRUE`**.

### 1.2. AND and OR with UNKNOWN

| `p` | `q` | `p OR q` | `p AND q` |
| --- | --- | --- | --- |
| `TRUE` | `UNKNOWN` | `TRUE` | `UNKNOWN` |
| `FALSE` | `UNKNOWN` | `UNKNOWN` | `FALSE` |
| `UNKNOWN` | `UNKNOWN` | `UNKNOWN` | `UNKNOWN` |

This explains why a single definitely true comparison can decide `IN`, while a single unknown comparison can leave `NOT IN` indeterminate.

### 1.3. WHERE Keeps Only Rows Evaluating to TRUE

In `SELECT ... WHERE predicate`, a row enters the result only if `predicate` evaluates to **`TRUE`**. Neither `FALSE` nor `UNKNOWN` passes the filter.

```sql
SELECT 1 AS value
WHERE 2 NOT IN (1, NULL);
-- No result rows: the condition is UNKNOWN, not TRUE.
```

A query returning "no rows" does not necessarily mean the comparison returned `FALSE`. It may have returned `UNKNOWN` and been excluded by `WHERE`.

## 2. How Does IN Behave When NULL Is Present?

For a finite non-empty list, checking a value `x` can be understood as:

```sql
x IN (a, b, c)
```

Logically equivalent to:

```sql
x = a OR x = b OR x = c
```

This is a **semantic explanation**, not a promise that the DBMS evaluates each comparison in exact order or uses a physical OR during query optimization.

Example:

```sql
SELECT
    1 IN (1, 3)      AS a,  -- TRUE
    2 IN (1, 3)      AS b,  -- FALSE
    1 IN (1, NULL)   AS c,  -- TRUE
    2 IN (1, NULL)   AS d,  -- UNKNOWN/NULL
    NULL IN (1, 3)   AS e,  -- UNKNOWN/NULL
    NULL IN (NULL)   AS f;  -- UNKNOWN/NULL
```

### 2.1. An Element Matches: Result Is TRUE

```text
1 IN (1, NULL)

⇔ (1 = 1) OR (1 = NULL)
⇔ TRUE OR UNKNOWN
⇔ TRUE
```

A `NULL` in the list **does not erase a known match**. If at least one comparison returns `TRUE`, `IN` returns `TRUE`.

### 2.2. No Element Matches, but NULL Is Present: Result Is UNKNOWN

```text
2 IN (1, NULL)

⇔ (2 = 1) OR (2 = NULL)
⇔ FALSE OR UNKNOWN
⇔ UNKNOWN
```

The result is **not `FALSE`** because the `NULL` value is unknown; SQL cannot conclude with certainty that `2` does not belong to that set.

### 2.3. The Left-Hand Value Is NULL

```text
NULL IN (1, 3)

⇔ (NULL = 1) OR (NULL = 3)
⇔ UNKNOWN OR UNKNOWN
⇔ UNKNOWN
```

Even:

```sql
SELECT NULL IN (NULL);
-- UNKNOWN/NULL, not TRUE.
```

The reason is that `NULL = NULL` also evaluates to `UNKNOWN`. If the goal is to find rows where a column is missing a value, use `IS NULL`, not `IN (NULL)`.

### 2.4. Summary Result Table for IN

| Value of `x` | `x IN (1, 3)` | `x IN (1, NULL)` | Interpretation |
| --- | --- | --- | --- |
| `1` | `TRUE` | `TRUE` | A matching element exists. |
| `2` | `FALSE` | `UNKNOWN` | No match; the second list contains `NULL`. |
| `NULL` | `UNKNOWN` | `UNKNOWN` | Left side has no defined value. |

**Filtering consequence:** `WHERE x IN (1, NULL)` selects only rows where `x = 1`; it **does not select rows where `x IS NULL`**.

If you want both ID `1` and missing values:

```sql
SELECT *
FROM sample_data
WHERE x = 1 OR x IS NULL;
```

Writing `OR x IS NULL` expresses the business intent far more clearly than placing `NULL` inside an `IN` list.

## 3. NOT IN and the "NULL Trap"

`NOT IN` is commonly read as "not in the set". For a non-empty list:

```sql
x NOT IN (a, b, c)
```

Semantically equivalent to:

```sql
x <> a AND x <> b AND x <> c
```

And also equivalent to:

```sql
NOT (x IN (a, b, c))
```

**AND is what creates the `NULL` trap**: an `UNKNOWN` condition never turns into `TRUE` on its own.

### 3.1. Simple Example

```sql
SELECT
    1 NOT IN (1, 3)     AS a,  -- FALSE
    2 NOT IN (1, 3)     AS b,  -- TRUE
    1 NOT IN (1, NULL)  AS c,  -- FALSE
    2 NOT IN (1, NULL)  AS d,  -- UNKNOWN/NULL
    NULL NOT IN (1, 3)  AS e,  -- UNKNOWN/NULL
    NULL NOT IN (NULL)  AS f;  -- UNKNOWN/NULL
```

Look closely at one case:

```text
2 NOT IN (1, NULL)

⇔ (2 <> 1) AND (2 <> NULL)
⇔ TRUE AND UNKNOWN
⇔ UNKNOWN
```

The number `2` differs from `1`, yet SQL **cannot confirm it differs from the unknown value `NULL`**. Hence the expression fails to produce `TRUE` and cannot pass `WHERE`.

### 3.2. Comparison Table for IN and NOT IN

| Value of `x` | `x IN (1, NULL)` | `x NOT IN (1, NULL)` |
| --- | --- | --- |
| `1` | `TRUE` | `FALSE` |
| `2` | `UNKNOWN` | `UNKNOWN` |
| `NULL` | `UNKNOWN` | `UNKNOWN` |

When the list contains `NULL`, even a defined value `x` that matches no element **fails to produce TRUE for `NOT IN`**.

In a non-empty list containing at least one `NULL`:

- If `x` matches a known value, `x NOT IN (...)` is `FALSE`.
- If no known value matches, `x NOT IN (...)` is generally `UNKNOWN`, including when `x` is `NULL`.
- Therefore **`WHERE x NOT IN (..., NULL)` can return zero rows**.

This does not only happen with a literal `NULL`; a `NULL` coming from a **subquery** is even riskier because data can change over time.

## 4. Practical Example: NOT IN with a Subquery Containing NULL

Suppose an application has a customers table and an orders table. The `orders.customer_id` column can be `NULL` while a record is awaiting reconciliation with a customer.

To test it yourself, create two sample tables:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NULL
);

INSERT INTO customers (customer_id, full_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO orders (order_id, customer_id)
VALUES
    (101, 1),
    (102, 3),
    (103, NULL);
```

Data:

**`customers`**

| customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dung |

**`orders`**

| order_id | customer_id |
| ---: | ---: |
| 101 | 1 |
| 102 | 3 |
| 103 | `NULL` |

To find "customers with no orders", beginners often write:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
)
ORDER BY c.customer_id;
```

It looks like the result should be **Bình (2)** and **Dung (4)**. Yet the query above **returns zero rows** because the subquery returns `(1, 3, NULL)`.

Tracing customer Bình:

```text
2 NOT IN (1, 3, NULL)

⇔ 2 <> 1 AND 2 <> 3 AND 2 <> NULL
⇔ TRUE AND TRUE AND UNKNOWN
⇔ UNKNOWN
```

Customer Dung is the same. Customers An and Chi match a value, so `NOT IN` returns `FALSE`. No customer evaluates to `TRUE`.

### 4.1. What Happens with IN on the Same Query?

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM orders AS o
)
ORDER BY c.customer_id;
```

Result:

| customer_id | full_name |
| ---: | --- |
| 1 | An |
| 3 | Chi |

`IN` still finds the **actual matching** values `1` and `3`. For `2` and `4`, the expression may yield `UNKNOWN`, yet `WHERE` aims to select only true matches; thus non-matching rows are excluded as expected.

### 4.2. How This Bug Surfaces in Production Systems

Initially, if `orders.customer_id` only contains `1` and `3`, the `NOT IN` query returns `2` and `4` properly. Later, once an `orders` record with `customer_id = NULL` is inserted, the query **suddenly returns empty**.

Thus, behavior depends not only on referenced values but also on whether the subquery **contains any `NULL` at all**.

For queries checking non-existence, decide clearly what `NULL` in child data means before choosing a query pattern.

## 5. Two Ways to Express "Non-Existence": Filtering NULL or NOT EXISTS

### 5.1. Approach 1: Exclude NULL from the Subquery

Because `customers.customer_id` is a primary key, it is always non-`NULL`. In this example, you can filter out undetermined customer IDs from the comparison set:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
    WHERE o.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
```

Result:

| customer_id | full_name |
| ---: | --- |
| 2 | Bình |
| 4 | Dung |

The right-hand set becomes `(1, 3)`. Since the left side is a `NOT NULL` primary key, `2 NOT IN (1, 3)` and `4 NOT IN (1, 3)` both return `TRUE`.

**When this applies:** this approach works if `NULL` values in the child table should genuinely be **ignored** and the left-hand expression is known to be **non-`NULL`**. If the left-hand column can also be `NULL`, define its handling separately.

### 5.2. Approach 2: Using NOT EXISTS

`NOT EXISTS` verifies that **no row** in the subquery satisfies the correlated condition:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Also returns:

| customer_id | full_name |
| ---: | --- |
| 2 | Bình |
| 4 | Dung |

For each customer, the subquery asks "is there any order whose customer ID equals the current customer ID?". If at least one row matches, `EXISTS` is `TRUE` and `NOT EXISTS` is `FALSE`; if no row matches, `EXISTS` is `FALSE` and `NOT EXISTS` is `TRUE`.

`EXISTS` **does not care what value is selected**, only whether the subquery returns rows. Therefore `SELECT 1`, `SELECT NULL`, or selecting a column all share the same row-existence semantics, provided the rest of the query is unchanged.

### 5.3. Why Is NOT EXISTS Not "Poisoned" by NULL in Child Data?

For customer Bình, the correlated condition is:

```sql
o.customer_id = 2
```

Checking each order row:

- `1 = 2` → `FALSE`.
- `3 = 2` → `FALSE`.
- `NULL = 2` → `UNKNOWN`.

No condition evaluates to `TRUE`, so the subquery **returns no rows**, `EXISTS` is `FALSE`, and `NOT EXISTS` is `TRUE`.

The key difference lies in the test:

- `NOT IN` requires **every comparison against the set** to be confirmed unequal.
- `NOT EXISTS` only requires **finding no row satisfying the match condition**.

When the business goal is "no related record exists", `NOT EXISTS` usually expresses that intent more directly.

## 6. NOT EXISTS Is Not Always Equivalent to NOT IN

Do not mechanically replace every `NOT IN` with `NOT EXISTS`. The two expressions can differ when the **left-hand column is `NULL`**, when the **right-hand column has `NULL`**, or when the **subquery is empty**.

Suppose we have a table:

```sql
CREATE TABLE requests (
    request_id INTEGER PRIMARY KEY,
    referred_customer_id INTEGER NULL
);

INSERT INTO requests (request_id, referred_customer_id)
VALUES
    (201, 1),
    (202, 2),
    (203, NULL);
```

To find requests not referencing a customer with orders, you can write:

```sql
SELECT r.request_id
FROM requests AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = r.referred_customer_id
)
ORDER BY r.request_id;
```

The result is `202` **and `203`**:

- Request `202` references customer `2`, who has no orders.
- Request `203` has `referred_customer_id = NULL`; comparing against every order's customer ID is never `TRUE`, so no matching record is found.

If the business wants only requests **that have a defined customer ID yet no orders**, add a predicate:

```sql
SELECT r.request_id
FROM requests AS r
WHERE r.referred_customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.customer_id = r.referred_customer_id
  )
ORDER BY r.request_id;
-- Returns only request_id = 202.
```

### 6.1. When You Want Two NULLs to "Match"

Under standard equality, `NULL = NULL` yields `UNKNOWN`, so a `NOT EXISTS` query using `=` **does not treat two missing values as a matching pair**.

If **actual business rules** require treating two `NULL`s as equivalent when matching data, some DBMSs support null-safe comparison semantics:

```sql
-- PostgreSQL: treat NULL and NULL as not distinct.
SELECT
    NULL IS NOT DISTINCT FROM NULL AS null_khop_null,
    10 IS NOT DISTINCT FROM NULL   AS so_khac_null;
-- TRUE, FALSE
```

This can be applied in a correlated subquery:

```sql
-- PostgreSQL: treat two NULLs as matching under this rule.
SELECT r.request_id
FROM requests AS r
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id IS NOT DISTINCT FROM r.referred_customer_id
)
ORDER BY r.request_id;
```

Because the sample `orders` table has a row with `customer_id = NULL`, request `203` is considered to **have a matching row** and will not appear in this `NOT EXISTS` result.

That is a **different semantic decision**: do not assume by default that every `NULL` represents the same customer. Only use this comparison when backed by a clear business reason. Syntax support varies by DBMS; for instance, MySQL has the null-safe equality operator `<=>`.

### 6.2. When Can NOT IN and NOT EXISTS Be Considered Equivalent?

For a single-column comparison set and standard equality, the two forms generally yield the same rows when:

1. The left-hand value is **never `NULL`**.
2. Right-hand values are **never `NULL`**, enforced by `NOT NULL` or explicitly filtered out.
3. The subquery condition expresses the exact `=` comparison over the same dataset.

When these assumptions are uncertain, analyze each case individually. Adding `IS NOT NULL` to both sides is a **business choice**, not a universal "bug fix" for every situation.

## 7. Special Case: Empty Subquery

One critical exception: **`IN` and `NOT IN` against a subquery returning zero rows** produce deterministic results, even when the left-hand value is `NULL`.

Under SQL semantics:

- `x IN (empty set)` → `FALSE`.
- `x NOT IN (empty set)` → `TRUE`.

PostgreSQL example:

```sql
SELECT
    5 IN (
        SELECT o.customer_id
        FROM orders AS o
        WHERE 1 = 0
    ) AS in_empty,
    5 NOT IN (
        SELECT o.customer_id
        FROM orders AS o
        WHERE 1 = 0
    ) AS not_in_empty;

-- in_empty = FALSE
-- not_in_empty = TRUE
```

Even with a `NULL` left-hand value:

```sql
-- PostgreSQL: cast NULL to integer for clarity.
SELECT
    NULL::integer IN (
        SELECT customer_id FROM orders WHERE 1 = 0
    ) AS null_in_empty,
    NULL::integer NOT IN (
        SELECT customer_id FROM orders WHERE 1 = 0
    ) AS null_not_in_empty;

-- null_in_empty     = FALSE
-- null_not_in_empty = TRUE
```

Why does it not return `UNKNOWN`? Because **there is no right-hand row against which to perform a comparison that produces `UNKNOWN`**. Under quantified logic, no element satisfies "there exists an element equal to x" so `IN` is false; at the same time, no element violates "every element differs from x" so `NOT IN` is true.

### 7.1. Do Not Confuse an Empty Set with a Set Containing Only NULL

| Right-Hand Set | `2 IN (...)` | `2 NOT IN (...)` |
| --- | --- | --- |
| No rows | `FALSE` | `TRUE` |
| One row containing `NULL` | `UNKNOWN` | `UNKNOWN` |
| Two rows `1` and `3` | `FALSE` | `TRUE` |
| Two rows `1` and `NULL` | `UNKNOWN` | `UNKNOWN` |
| One row `2` and one row `NULL` | `TRUE` | `FALSE` |

An **empty set** and a **set containing a missing value** are completely different cases.

### 7.2. IN () Is Not Valid Syntax for an Empty Set

Writing `WHERE id IN ()` is generally **syntactically invalid** in mainstream DBMSs like PostgreSQL. It is not a portable way to represent an empty set.

When an application builds queries with variable-length parameter lists, handle **empty lists in the application / query-builder layer** (for instance, emitting `FALSE` for an empty `IN` filter, or `TRUE` for an empty `NOT IN` filter when that genuinely matches business semantics). Never concatenate `IN ()` and assume every DBMS accepts it.

## 8. IN and NOT IN with Lists from Application Parameters

Applications often receive a filter list from the UI:

```text
selectedStatuses = ["ACTIVE", "PENDING"]
```

And execute the query using **bound parameters** instead of unsafe SQL string concatenation:

```sql
-- Illustration of SQL after driver/ORM expands the list
SELECT *
FROM tasks
WHERE status IN (?, ?);
```

Three scenarios require separate handling:

### 8.1. List Contains NULL

If the application supplies:

```text
selectedStatuses = ["ACTIVE", NULL]
```

Then the condition corresponds to:

```sql
WHERE status IN ('ACTIVE', NULL)
```

**It does not retrieve rows where `status IS NULL`.** If the user selects both "ACTIVE" and "No status yet", the query must state this explicitly:

```sql
SELECT *
FROM tasks
WHERE status = 'ACTIVE'
   OR status IS NULL;
```

With multi-value lists, the application can **separate concrete values from the NULL selection flag**: use `IN` for non-`NULL` values, and append `OR status IS NULL` when rows missing a status should be included.

### 8.2. Exclusion List Contains NULL

`WHERE status NOT IN ('CANCELLED', NULL)` can fail to match even statuses other than `CANCELLED`.

If the user wants to **exclude CANCELLED and also exclude rows missing a status**, write:

```sql
WHERE status IS NOT NULL
  AND status NOT IN ('CANCELLED')
```

If the user wants to **exclude CANCELLED while still keeping rows missing a status**, the intent differs:

```sql
WHERE status IS NULL
   OR status NOT IN ('CANCELLED')
```

For each requirement, pick the right predicate instead of putting `NULL` into `NOT IN` and expecting it to behave like an ordinary element.

### 8.3. Empty List

If the user has selected no statuses at all, the application must decide whether that means:

- **Do not apply the filter** → omit the filter predicate and return rows per remaining criteria.
- **No statuses selected so match nothing** → emit an always-`FALSE` condition.
- **Empty exclusion list** → set-wise excludes no known values, though there may still be a separate rule for `NULL`.

These business meanings are **not equivalent**. Empty-list handling must be designed at the API / query-builder layer.

## 9. Subqueries, EXISTS, and Row-Selection Rules

`IN`/`NOT IN` with a subquery tests **values**, whereas `EXISTS`/`NOT EXISTS` tests **row existence**.

```sql
-- Check whether customer_id is in the returned set of values.
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM orders AS o
);

-- Check whether at least one matching orders row exists.
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

With `customers.customer_id` as a non-`NULL` primary key in this example, both queries return customers who have orders (`1` and `3`). However, the reasoning differs:

- `IN`: needs just **one matching value** to be `TRUE`; if none matches and an `UNKNOWN` comparison occurs, the result can be `UNKNOWN`.
- `EXISTS`: if the subquery produces **at least one row**, returns `TRUE`; if zero rows, returns `FALSE`. `EXISTS` itself never evaluates to `UNKNOWN`.
- `NOT IN`: is `TRUE` only when the value can be confirmed unequal to **every element** in the set.
- `NOT EXISTS`: returns `TRUE` when **no matching row exists**, even if some comparisons in the inner condition evaluate to `UNKNOWN` and thus produce no matching rows.

### 9.1. EXISTS Does Not Inspect the SELECTed Value

```sql
SELECT EXISTS (
    SELECT NULL
);
-- TRUE: the subquery returns one row, even though the selected value is NULL.
```

```sql
SELECT EXISTS (
    SELECT NULL
    WHERE 1 = 0
);
-- FALSE: the subquery returns no rows.
```

Do not confuse `EXISTS (SELECT NULL)` with `NULL IN (...)`. One asks **whether a row exists**, while the other asks **whether values match under SQL equality**.

### 9.2. No Need to Rely on Ordering or Duplicate Counts

For `IN` and `EXISTS` in existence checks, how many times a matching value appears does not alter truth value; a value `1` repeated multiple times still only provides evidence that "at least one matching record exists".

There is no need for `ORDER BY` inside a subquery solely checking set membership or existence. Row order does not affect the semantics of `IN`, `NOT IN`, or `EXISTS`.

## 10. Advanced Case: IN/NOT IN with Multiple Columns

Some DBMSs, including PostgreSQL, support comparing **row values (tuples)**:

```sql
SELECT (1, 2) IN ((1, 2), (3, 4));
-- TRUE
```

When comparing two row values with `=`, if **at least one pair of components is definitely unequal**, the entire equality can be determined as `FALSE`; if all known components match while a `NULL` component remains undetermined, the result can be `UNKNOWN`.

PostgreSQL example:

```sql
SELECT
    (3, 8) IN ((3, NULL))     AS a,
    (9, 8) IN ((3, NULL))     AS b,
    (3, 8) NOT IN ((3, NULL)) AS c,
    (9, 8) NOT IN ((3, NULL)) AS d;

-- a = NULL/UNKNOWN
-- b = FALSE
-- c = NULL/UNKNOWN
-- d = TRUE
```

Explanation:

- `(3, 8) = (3, NULL)`: the first component matches, the second is unknown → `UNKNOWN`.
- `(9, 8) = (3, NULL)`: the first component is definitely different (`9 <> 3`) → `FALSE` even though the second component contains `NULL`.
- Negating those two results yields `UNKNOWN` and `TRUE`, respectively.

Thus, you cannot mechanically apply "any `NULL` in a `NOT IN` list always yields zero rows" to **every row-value comparison**. That rule applies to the common trap with a **single column and scalar list**; with multiple columns, a component that is definitely unequal can make the whole row comparison `FALSE`.

When working with composite keys containing nullable fields, analyze row-comparison semantics and the business definition of "two keys match" separately.

## 11. NULL in CASE, CHECK, and JOIN Conditions Related to IN

These cases show why `UNKNOWN` can lead to unexpected outcomes.

### 11.1. CASE WHEN Treats UNKNOWN as an Unselected Branch

```sql
SELECT CASE
    WHEN 2 NOT IN (1, NULL) THEN 'not in set'
    WHEN 2 IN (1, NULL) THEN 'in set'
    ELSE 'undetermined'
END AS ket_luan;

-- undetermined
```

Both `WHEN` conditions evaluate to `UNKNOWN`, so neither is chosen; the query falls through to `ELSE`.

You can check the state explicitly using truth-value tests supported by your DBMS, or write `IS NULL` on input data depending on requirements.

### 11.2. CHECK Does Not Reject UNKNOWN the Way WHERE Does

In SQL, a `CHECK` constraint rejects a row when its condition evaluates to **`FALSE`**; conditions evaluating to `TRUE` or `UNKNOWN` are typically accepted. This differs from `WHERE`, which keeps only `TRUE`.

PostgreSQL example:

```sql
CREATE TABLE sample_checks (
    value INTEGER,
    CONSTRAINT value_allowed CHECK (value IN (1, 2))
);

INSERT INTO sample_checks (value) VALUES (1);    -- Succeeds
INSERT INTO sample_checks (value) VALUES (NULL); -- Succeeds
-- INSERT ... VALUES (3);                       -- Violates CHECK
```

If the column must have a value, add `NOT NULL`. Similarly, a `CHECK` using `NOT IN (..., NULL)` generally fails to express the intended value restriction.

### 11.3. JOIN Does Not Treat UNKNOWN as a Match Either

When writing:

```sql
SELECT *
FROM requests AS r
JOIN orders AS o
  ON r.referred_customer_id = o.customer_id;
```

Rows with `NULL` in both columns **do not match each other** under `=`. In a standard join condition, only pairs evaluating to `TRUE` match; `UNKNOWN` forms no pair.

This is the exact same logical principle that prevents `IN (NULL)` from finding rows with `NULL`.

## 12. How to Diagnose and Prevent Bugs

When a `NOT IN` query returns fewer rows than expected—especially returning empty—inspect the data sources and business meaning step by step.

### 12.1. Check Whether the Subquery Contains NULL

```sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END)
        AS null_customer_ids
FROM orders;
```

On the sample data:

| total_rows | null_customer_ids |
| ---: | ---: |
| 3 | 1 |

This reveals that `SELECT customer_id FROM orders` contains one `NULL`. A `NOT IN` that does not filter out this element risks returning `UNKNOWN` for every left-hand value lacking an exact match.

### 12.2. Check Whether the Left-Hand Column Can Be NULL

If the left-hand column is a `PRIMARY KEY` or has a `NOT NULL` constraint, you have grounds to rule out one source of indeterminacy. If the left-hand column can be `NULL`, decide:

- Should missing values be excluded from the result?
- Should missing values be kept?
- Or should missing values be handled as a separate business category?

No single `NOT IN` formula fits all three answers.

### 12.3. Use Data Constraints When Business Rules Permit

If every order **must** belong to a known customer, design it as:

```sql
CREATE TABLE strict_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES customers(customer_id)
);
```

A `NOT NULL` constraint eliminates the possibility of `NULL` in the foreign key column. However, **do not add `NOT NULL` arbitrarily** if the business genuinely needs to record orders whose customer is not yet identified.

### 12.4. Choose the Query According to Intent

| Goal | Usually Appropriate Pattern |
| --- | --- |
| Find rows whose ID is in a known list with no `NULL`s | `WHERE id IN (...)` |
| Find IDs in a list while also including missing IDs | `WHERE id IN (...) OR id IS NULL` |
| Exclude an ID list guaranteed to have no `NULL`s; left column also non-`NULL` | `WHERE id NOT IN (...)` |
| Find rows with **no** corresponding record in another table | `WHERE NOT EXISTS (SELECT 1 ... WHERE inner.id = outer.id)` |
| Keep rows with a `NULL` foreign key when no matching record exists | `NOT EXISTS` with `=`, if that matches business intent |
| Exclude rows with a `NULL` foreign key from "no matching record" output | Add `outer.id IS NOT NULL AND NOT EXISTS (...)` |
| Treat two `NULL`s as equivalent | Null-safe comparison supported by DBMS, e.g., PostgreSQL `IS NOT DISTINCT FROM` |
| `NOT IN` subquery may return `NULL`s that should be ignored | Filter `IS NOT NULL` in subquery, while verifying left-column semantics |

### 12.5. Inspect Execution Plans After Choosing the Right Semantics

`NOT IN`, `NOT EXISTS`, and outer-join anti-join patterns can be optimized differently by a DBMS depending on data, indexes, and statistics. **There is no universal rule that "`NOT EXISTS` is always faster than `NOT IN`"**.

Priority one is producing the **right result when `NULL` is present**. Afterward, on real data, examine the query plan (such as `EXPLAIN` in PostgreSQL), relevant indexes, and data volume to tune if needed.

## 13. Practice Exercises and Solutions

Try predicting the logical values before running the SQL. In the answer table, `UNKNOWN` corresponds to SQL `NULL` when displaying a Boolean expression.

### Exercise 1. Evaluate Each Expression

| Expression | Result |
| --- | --- |
| `3 IN (1, 3, NULL)` | `TRUE` |
| `3 NOT IN (1, 3, NULL)` | `FALSE` |
| `4 IN (1, 3, NULL)` | `UNKNOWN` |
| `4 NOT IN (1, 3, NULL)` | `UNKNOWN` |
| `NULL IN (1, 3)` | `UNKNOWN` |
| `NULL NOT IN (1, 3)` | `UNKNOWN` |
| `4 NOT IN (1, 3)` | `TRUE` |

Run it yourself:

```sql
SELECT
    3 IN (1, 3, NULL)     AS q1,
    3 NOT IN (1, 3, NULL) AS q2,
    4 IN (1, 3, NULL)     AS q3,
    4 NOT IN (1, 3, NULL) AS q4,
    NULL IN (1, 3)        AS q5,
    NULL NOT IN (1, 3)    AS q6,
    4 NOT IN (1, 3)       AS q7;
```

### Exercise 2. Why Does NOT IN Return Empty?

Given an `orders` table containing `customer_id = 1`, `customer_id = 3`, and one row with `customer_id = NULL`, what does this query return?

```sql
SELECT customer_id
FROM customers
WHERE customer_id NOT IN (
    SELECT customer_id
    FROM orders
);
```

**Answer:** Returns zero rows. IDs `1` and `3` match a value, so `NOT IN` is `FALSE`; IDs `2` and `4` match no known ID yet encounter `NULL`, so `NOT IN` is `UNKNOWN`. `WHERE` excludes both `FALSE` and `UNKNOWN`.

### Exercise 3. Rewrite the Query Finding Customers Without Orders

**Solution with `NOT EXISTS`:**

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Result:** Bình (`2`) and Dung (`4`).

**Solution with `NOT IN` after filtering `NULL`:**

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
    WHERE o.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
```

Both queries return the same result on the sample data because the primary key `customers.customer_id` cannot be `NULL`.

### Exercise 4. What Does an Empty Subquery Return?

```sql
SELECT
    9 IN (
        SELECT customer_id FROM orders WHERE 1 = 0
    ) AS a,
    9 NOT IN (
        SELECT customer_id FROM orders WHERE 1 = 0
    ) AS b;
```

**Answer:** `a = FALSE` and `b = TRUE`. A subquery **with zero rows** differs from a subquery **with one `NULL` row**.

### Exercise 5. Choosing Conditions for Undetermined Statuses

Suppose `tasks` has a nullable `status` column. Write conditions for these three requirements:

1. Rows with status `'NEW'` or no status yet.
2. Rows with a defined status other than `'CANCELLED'`.
3. Rows other than `'CANCELLED'`, **including** rows with no status yet.

**Solution:**

```sql
-- 1. NEW or NULL
WHERE status = 'NEW' OR status IS NULL

-- 2. Has a value and is not CANCELLED
WHERE status IS NOT NULL AND status <> 'CANCELLED'

-- 3. Not CANCELLED, keeping NULL as well
WHERE status <> 'CANCELLED' OR status IS NULL
```

### Exercise 6. Explaining the Difference When the Left-Hand Column Is NULL

Given a row with `requests.referred_customer_id = NULL` and a non-empty `orders` table, compare:

```sql
-- Expression A
WHERE referred_customer_id NOT IN (
    SELECT customer_id FROM orders
)

-- Expression B (correlated with the current requests row)
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = requests.referred_customer_id
)
```

**Answer:** If subquery `A` is non-empty, `A` evaluates to `UNKNOWN` for the `NULL` left-hand value and is excluded by `WHERE`. In `B`, every equality comparison against `NULL` fails to be `TRUE`, so no matching row is found, `NOT EXISTS` returns `TRUE`, and the row is kept. This is why you must specify how **left-side `NULL`** should be handled when rewriting queries.

## 14. Principles to Keep in Mind When Reading IN and NOT IN

- `NULL` does not compare as `TRUE` or `FALSE` under ordinary `=` and `<>`; comparisons can yield `UNKNOWN`.
- `IN` returns `TRUE` when a definite match exists, even if the list contains `NULL`. If nothing matches and an `UNKNOWN` comparison occurs, the result can be `UNKNOWN`.
- `NOT IN` is the logical negation of `IN`; `NOT UNKNOWN` remains `UNKNOWN`. With a non-empty scalar list containing `NULL`, values matching no known element usually **fail to pass `WHERE`**.
- `NOT EXISTS` asks "does a matching row exist?", making it a clear choice when looking for records with **no corresponding relation**, though you must still decide how to handle `NULL` keys in the outer table.
- An **empty subquery** yields `IN = FALSE` and `NOT IN = TRUE`, even with a `NULL` left-hand value; it is not the same as a set containing only `NULL`.
- `IS NULL`, `IS NOT NULL`, and null-safe comparisons when needed are the right tools to express missing-data intent. The decision to include or exclude `NULL` rows must come from business requirements.

Mastering the three truth values `TRUE`, `FALSE`, and `UNKNOWN` enables you to read `IN` and `NOT IN` outcomes accurately, catch `NULL`-in-subquery traps, and write SQL conditions consistent with real-world data.
