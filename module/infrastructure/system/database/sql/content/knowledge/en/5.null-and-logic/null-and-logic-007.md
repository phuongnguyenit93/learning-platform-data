# COALESCE to Pick a Non-NULL Value in SQL

When querying a database, you will frequently encounter columns that **do not yet have a value**: a customer has not provided an email, an employee has no nickname, an order has no discount applied, or an aggregation has no rows to compute over. SQL represents this "no value" situation with `NULL`.

The **`COALESCE`** function/expression selects the **first non-`NULL` value** from a list of expressions. It is an essential tool for presenting reports, combining information across multiple columns, and supplying a sensible fallback value. However, the fallback value must reflect the true meaning of the data: **"unknown" does not automatically mean zero or an empty string**.

This lesson belongs to the **NULL and Logic** topic in SQL. The practical examples use PostgreSQL; basic `COALESCE` usage is also broadly supported in DBMSs such as MySQL, SQL Server, Oracle Database, and SQLite.

## 1. Reviewing NULL and Three-Valued Logic

`NULL` is not a number, a string, or a special label. It typically represents a value that is **unknown, not provided, or not applicable**, depending on the column's convention.

| Expression | Meaning |
|---|---|
| `NULL` | No defined value |
| `0` | A defined numeric value equal to zero |
| `''` | Character string of length zero |
| `' '` | String containing a single space |
| `FALSE` | Boolean false value |
| `'NULL'` | String consisting of the four characters N, U, L, L |

The values in the last five rows are all **not `NULL`**, even though application UIs sometimes render them as looking "blank".

In SQL, ordinary comparisons with `NULL` generally yield **UNKNOWN** instead of `TRUE` or `FALSE`:

```sql
SELECT
    NULL = NULL AS compare_two_nulls,
    NULL = 0 AS compare_with_zero,
    NULL IS NULL AS check_is_null,
    0 IS NOT NULL AS zero_has_value;
```

In PostgreSQL, the two `NULL = ...` comparison expressions above return an unknown logical value, typically displayed as a blank cell or `NULL`; the `IS NULL` and `IS NOT NULL` checks return `TRUE`. This is why you should use `IS NULL` and `IS NOT NULL` when checking for missing data:

```sql
-- Correct: find records without an email.
SELECT *
FROM customers
WHERE email IS NULL;
```

```sql
-- Semantically wrong: cannot find NULL using the = operator.
SELECT *
FROM customers
WHERE email = NULL;
```

The `WHERE` clause only retains rows whose condition evaluates to `TRUE`; both `FALSE` and `UNKNOWN` results are excluded. `COALESCE` is commonly used when you want to **turn a potentially NULL value into a meaningful fallback value**, but it does not replace the rule of checking `IS NULL`.

## 2. Syntax and Value-Selection Rules of COALESCE

General syntax:

```sql
COALESCE(expression_1, expression_2, ..., expression_n)
```

The DBMS evaluates the expressions in order and returns the value of the **first expression that is not `NULL`**. If **all** expressions evaluate to `NULL`, the result is also `NULL`.

Simple example:

```sql
SELECT
    COALESCE(NULL, 10, 20) AS first_non_null,
    COALESCE(NULL, NULL, 20) AS second_example,
    COALESCE(0, 10, 20) AS zero_is_not_null,
    COALESCE('', 'Fallback value') AS empty_is_not_null,
    COALESCE(NULL, NULL) AS still_null;
```

Expected results:

| Result Column | Value |
|---|---|
| `first_non_null` | `10` |
| `second_example` | `20` |
| `zero_is_not_null` | `0` |
| `empty_is_not_null` | `''` (empty string in PostgreSQL) |
| `still_null` | `NULL` |

You can picture `COALESCE` as a fallback chain:

```text
COALESCE(A, B, C, D)
     |
     +-- A is not NULL? Yes --> take A
     |                   No
     +-- B is not NULL? Yes --> take B
     |                   No
     +-- C is not NULL? Yes --> take C
     |                   No
     +-- D is not NULL? Yes --> take D
                         No --> NULL
```

**Argument order determines priority.** For instance, `COALESCE(work_email, personal_email, 'No email')` prioritizes the work email first, then personal email, and only uses the message last.

### 2.1. COALESCE Does Not Pick a "True", "Non-Empty", or "Non-Zero" Value

Consider these examples:

```sql
SELECT
    COALESCE(FALSE, TRUE) AS boolean_result,
    COALESCE(0, 99) AS numeric_result,
    COALESCE('   ', 'Not entered') AS whitespace_result,
    COALESCE('N/A', 'Other value') AS text_result;
```

The results are `FALSE`, `0`, a three-space string, and `'N/A'`, respectively. Reason: all of those first arguments are **not NULL**.

If business rules dictate treating empty or whitespace-only strings as "not entered", **normalize the data before calling `COALESCE`**, such as combining `NULLIF` with `TRIM`; this is demonstrated below.

### 2.2. COALESCE Differs from Modifying Stored Data

The following statement only substitutes values **in the query result set**:

```sql
SELECT COALESCE(email, 'No email') AS email_display
FROM customers;
```

It **does not write** `'No email'` back into the `email` column. If you want to modify data stored in the table, you need an appropriate `UPDATE` or `INSERT` statement, while considering the loss of information that the field was originally unprovided.

## 3. Creating Practice Data

To practice hands-on, use a member profiles table. The statements below are written for PostgreSQL and should only be run in a **practice database** where you have permission to create tables.

```sql
CREATE TABLE member_profiles (
    member_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    nickname VARCHAR(100),
    work_email VARCHAR(150),
    personal_email VARCHAR(150),
    phone VARCHAR(30),
    city VARCHAR(80),
    discount_percent NUMERIC(5, 2)
);

INSERT INTO member_profiles (
    member_id,
    full_name,
    nickname,
    work_email,
    personal_email,
    phone,
    city,
    discount_percent
)
VALUES
    (
        1, 'Nguyễn An', 'An',
        'an@company.example', NULL,
        '0901000001', 'Hanoi', 0.00
    ),
    (
        2, 'Trần Bình', NULL,
        NULL, 'binh@example.net',
        NULL, NULL, NULL
    ),
    (
        3, 'Lê Chi', '',
        NULL, NULL,
        '', 'Da Nang', 10.00
    ),
    (
        4, 'Phạm Dũng', NULL,
        NULL, NULL,
        NULL, 'Ho Chi Minh City', NULL
    );
```

The `example` domains and phone numbers in the example are purely illustrative. Re-running `CREATE TABLE` or `INSERT` on the same data may cause table-already-exists or primary-key conflict errors. Run the data setup once.

The table created intentionally includes several cases: `NULL`, empty string `''`, and the number `0`. This allows us to observe how `COALESCE` actually chooses values.

## 4. Using COALESCE in SELECT to Display Data

### 4.1. Displaying Name with Nickname Priority

Suppose a member screen wants to show `nickname` if available, and fall back to `full_name` otherwise:

```sql
SELECT
    member_id,
    COALESCE(nickname, full_name) AS display_name
FROM member_profiles
ORDER BY member_id;
```

Result:

| member_id | display_name |
|---|---|
| 1 | An |
| 2 | Trần Bình |
| 3 | `''` (empty string) |
| 4 | Phạm Dũng |

Lê Chi's row has `nickname = ''`, which is an empty string rather than **`NULL`**, so `COALESCE` immediately picks that string. To exclude this case, normalize the string first:

```sql
SELECT
    member_id,
    COALESCE(NULLIF(TRIM(nickname), ''), full_name) AS display_name
FROM member_profiles
ORDER BY member_id;
```

How `NULLIF(TRIM(nickname), '')` processes the value:

1. `TRIM(nickname)` strips leading and trailing spaces. If `nickname` is `NULL`, the result remains `NULL`.
2. `NULLIF(value, '')` returns `NULL` if `value` equals the empty string; otherwise, it returns `value`.
3. `COALESCE(..., full_name)` picks `full_name` if the previous step returned `NULL`.

As a result, Lê Chi's row displays `Lê Chi`.

**Note:** `TRIM` and `NULLIF` are widely supported, though DBMSs can differ on default trimmed characters and empty-string handling. Notably, in Oracle Database, empty character strings are generally treated as `NULL` for common string types.

### 4.2. Prioritizing Emails in an Agreed Order

```sql
SELECT
    member_id,
    full_name,
    COALESCE(
        work_email,
        personal_email,
        '(no email provided)'
    ) AS preferred_email
FROM member_profiles
ORDER BY member_id;
```

With the sample data:

| Member | preferred_email |
|---|---|
| Nguyễn An | `an@company.example` |
| Trần Bình | `binh@example.net` |
| Lê Chi | `(no email provided)` |
| Phạm Dũng | `(no email provided)` |

The query does not create a new email; it only decides the **value shown in the output**. If an address is present yet malformed or no longer active, `COALESCE` still picks it because it is not `NULL`. Email validation is a separate rule.

You can also chain multiple fallbacks:

```sql
SELECT
    member_id,
    COALESCE(
        NULLIF(TRIM(work_email), ''),
        NULLIF(TRIM(personal_email), ''),
        '(no email)'
    ) AS email_display
FROM member_profiles;
```

### 4.3. Using Fallback Values in String Concatenation

In PostgreSQL, the `||` concatenation operator typically yields `NULL` if an operand is `NULL`:

```sql
SELECT
    full_name || ' - ' || city AS description
FROM member_profiles
WHERE member_id = 2;
```

Because Trần Bình's `city` is `NULL`, the entire concatenation expression can evaluate to `NULL`. Use `COALESCE` to produce a display label:

```sql
SELECT
    full_name || ' - ' || COALESCE(city, 'Unknown city')
        AS description
FROM member_profiles
WHERE member_id = 2;
```

Result: `Trần Bình - Unknown city`.

Some DBMSs provide string-joining functions with varying `NULL` handling, such as `CONCAT` having DBMS-specific rules. Using `COALESCE` explicitly to state your intent when joining strings makes the query easier to read and less reliant on implicit behavior.

## 5. Using COALESCE with Numbers and Calculations

Suppose a report needs to display discount percentages, while the `discount_percent` column may not have been entered yet:

```sql
SELECT
    member_id,
    full_name,
    COALESCE(discount_percent, 0.00) AS discount_for_display
FROM member_profiles
ORDER BY member_id;
```

In the sample table, Nguyễn An has a **stored discount rate of 0%**, whereas Trần Bình and Phạm Dũng have **undetermined** discount rates. All three may display `0` in `discount_for_display`, yet the underlying data is not the same.

The key decision is **business meaning**:

- If no discount means **0%**, using `COALESCE(discount_percent, 0)` makes sense for computing amounts.
- If `NULL` means **discount policy not yet approved**, substituting `0` can hide incomplete records.
- If you need to preserve completeness vs. absence, select an extra status column or include the raw column alongside the display value.

Example displaying both:

```sql
SELECT
    member_id,
    discount_percent AS stored_discount,
    COALESCE(discount_percent, 0.00) AS display_discount,
    CASE
        WHEN discount_percent IS NULL THEN 'Undetermined'
        ELSE 'Determined'
    END AS discount_status
FROM member_profiles
ORDER BY member_id;
```

### 5.1. COALESCE in Multiplication and Division

If business logic defines `NULL` in the discount column as no discount, you can compute the discounted price:

```sql
SELECT
    member_id,
    100000.00
        * (1 - COALESCE(discount_percent, 0.00) / 100)
        AS payable_amount
FROM member_profiles
ORDER BY member_id;
```

With a hypothetical base price of `100000.00`, Lê Chi's row receives a 10% discount, while the other members are computed at 0% for display. In a real sales system, you also need rounding rules and a policy for handling undetermined discounts.

Another scenario: prevent division by zero with `NULLIF`, then decide whether to supply a fallback value.

```sql
SELECT
    100.0 / NULLIF(0, 0) AS undefined_ratio,
    COALESCE(100.0 / NULLIF(0, 0), 0) AS fallback_ratio;
```

In PostgreSQL, `NULLIF(0, 0)` is `NULL`; dividing by `NULL` yields `NULL`, and `COALESCE(..., 0)` picks `0`. Even so, **an undefined ratio due to a zero denominator does not necessarily mean the ratio equals 0**. If a report needs to distinguish missing data from a real zero, keep `NULL` or show a status instead of defaulting to 0.

## 6. COALESCE and Aggregate Functions: Avoiding Statistical Distortion

Aggregate functions such as `SUM` and `AVG` generally **ignore `NULL` values** in input rows. This creates an important difference between placing `COALESCE` *inside* versus *outside* the aggregate function.

### 6.1. Summing with NULL Values

```sql
SELECT
    SUM(discount_percent) AS raw_sum,
    COALESCE(SUM(discount_percent), 0) AS display_sum,
    SUM(COALESCE(discount_percent, 0)) AS row_fallback_sum
FROM member_profiles;
```

On the sample data, `SUM(discount_percent)` is `10.00` because it adds the two known values: `0.00` and `10.00`. Both `COALESCE` placements also return 10 in this case.

However, the results can **differ** when the input set is empty:

```sql
SELECT
    COALESCE(SUM(discount_percent), 0) AS sum_fallback_after_aggregate,
    SUM(COALESCE(discount_percent, 0)) AS sum_fallback_per_row
FROM member_profiles
WHERE member_id < 0;
```

Because no rows match the condition, `SUM` returns `NULL`:

- `COALESCE(SUM(...), 0)` returns **0** for the empty group.
- `SUM(COALESCE(..., 0))` still returns **NULL**, because there are no rows on which to evaluate the inner expression.

If the requirement is "display a total of 0 when there are no transactions", place `COALESCE` **outside** `SUM`. If the requirement is "each NULL row is treated as 0 prior to computation", place `COALESCE` inside. The two placements express two different intentions.

### 6.2. Averages: NULL Does Not Equal Zero

Consider `member_profiles`:

- Nguyễn An: `discount_percent = 0.00`.
- Trần Bình: `discount_percent = NULL`.
- Lê Chi: `discount_percent = 10.00`.
- Phạm Dũng: `discount_percent = NULL`.

Compare:

```sql
SELECT
    AVG(discount_percent) AS average_known_values,
    AVG(COALESCE(discount_percent, 0)) AS average_treat_null_as_zero
FROM member_profiles;
```

Result:

| Formula | Calculation | Result |
|---|---|---|
| `AVG(discount_percent)` | `(0 + 10) / 2` | `5.00` |
| `AVG(COALESCE(discount_percent, 0))` | `(0 + 0 + 10 + 0) / 4` | `2.50` |

These are **two different business metrics**. The first averages known values; the second assumes every missing value is zero. Do not wrap a column in `COALESCE` before `AVG` just to "remove NULLs", because `AVG` already ignores them.

### 6.3. COUNT and COALESCE

`COUNT(*)` counts rows; `COUNT(column)` counts non-`NULL` values; `COUNT(COALESCE(column, fallback))` will also count previously `NULL` rows if the fallback is non-NULL.

```sql
SELECT
    COUNT(*) AS total_members,
    COUNT(work_email) AS members_with_work_email,
    COUNT(COALESCE(work_email, personal_email)) AS members_with_any_email
FROM member_profiles;
```

With the sample data, the results are `4`, `1`, and `2`. Counting "has at least one email" can use `COALESCE(work_email, personal_email)` provided input data clearly separates `NULL` from empty strings.

## 7. COALESCE in WHERE, GROUP BY, and ORDER BY

### 7.1. Filtering with COALESCE: Do So Only Intentionally

For example, suppose a business rule states that members without a declared discount **temporarily receive a 0% discount**. Then:

```sql
SELECT
    member_id,
    full_name,
    discount_percent
FROM member_profiles
WHERE COALESCE(discount_percent, 0) = 0
ORDER BY member_id;
```

This query returns both members with `discount_percent = 0` and those with `discount_percent IS NULL`. If your sole goal is finding rows without data, the right query is:

```sql
SELECT
    member_id,
    full_name
FROM member_profiles
WHERE discount_percent IS NULL;
```

Whereas if you want rows explicitly assigned a discount of 0, **excluding NULL**, write:

```sql
SELECT
    member_id,
    full_name
FROM member_profiles
WHERE discount_percent = 0;
```

The three queries above ask three **distinct** questions. Do not use `COALESCE` in place of `IS NULL` when the question is simply checking for missing data.

### 7.2. Grouping NULL Values Under One Label

Example report of member counts by city:

```sql
SELECT
    COALESCE(city, '(undetermined)') AS city_label,
    COUNT(*) AS member_count
FROM member_profiles
GROUP BY COALESCE(city, '(undetermined)')
ORDER BY city_label;
```

In the sample table, Trần Bình is grouped under `(undetermined)`. This technique is handy for reports, though it carries a risk: **if real data contains a city named identically to the fallback label**, the two groups merge. To preserve the distinction between real data and missing data, group by the raw column and apply the display label only in `SELECT`:

```sql
SELECT
    city,
    COALESCE(city, '(undetermined)') AS city_label,
    COUNT(*) AS member_count
FROM member_profiles
GROUP BY city
ORDER BY city;
```

The second approach preserves the original `city` value so users or applications know which group is truly `NULL`.

### 7.3. Sorting by a Fallback Value

```sql
SELECT
    member_id,
    full_name,
    city
FROM member_profiles
ORDER BY COALESCE(city, 'ZZZ'), member_id;
```

Here `'ZZZ'` is merely a substitute sort key; the actual ordering also depends on the DBMS's **collation** (string comparison rules). PostgreSQL supports expressing this directly:

```sql
SELECT
    member_id,
    full_name,
    city
FROM member_profiles
ORDER BY city NULLS LAST, member_id;
```

`NULLS LAST` is cleaner when the goal is "place rows missing a city at the end" **without altering values to sort**. `NULLS FIRST/LAST` syntax is not supported uniformly across all DBMSs.

### 7.4. Performance: Expressions on Columns Can Affect Index Usage

The condition:

```sql
WHERE COALESCE(discount_percent, 0) = 0
```

wraps the `discount_percent` column inside an expression. With a standard B-tree index on that column, some DBMSs or execution plans may struggle to use the index optimally. If the condition genuinely needs **NULL or 0**, you can write it explicitly:

```sql
WHERE discount_percent = 0
   OR discount_percent IS NULL
```

Writing it this way clarifies intent, though it is **not guaranteed to always be faster**. Performance depends on data volume, statistics, indexes, DBMS, and the full query. For critical queries, inspect the execution plan (`EXPLAIN` or equivalent) before drawing conclusions.

## 8. COALESCE in JOIN: Avoid Creating Wrong Matches

Suppose two tables have customer ID columns and some rows lack an ID:

```sql
-- Be cautious with this join pattern.
SELECT *
FROM orders AS o
JOIN customers AS c
    ON COALESCE(o.customer_id, 0)
     = COALESCE(c.customer_id, 0);
```

This pattern can treat both `NULL` values as the number `0` and join them together. Worse, if `0` is a real customer ID, rows missing an ID would also get joined to that customer. This can produce incorrect results or unwanted Cartesian matches.

If `NULL` means **unknown customer**, a standard relationship should use:

```sql
SELECT *
FROM orders AS o
JOIN customers AS c
    ON o.customer_id = c.customer_id;
```

If the requirement genuinely calls for **comparing two values treating NULL as equal to NULL**, some DBMSs provide safer operators or constructs. For example, PostgreSQL:

```sql
-- Used when comparing two values while accounting for NULL;
-- still verify whether NULL-NULL truly fits the data relationship.
SELECT *
FROM table_a AS a
JOIN table_b AS b
    ON a.optional_code IS NOT DISTINCT FROM b.optional_code;
```

`IS NOT DISTINCT FROM` treats two `NULL`s as equal in a "null-safe" comparison. Even so, it is **not automatically suitable for foreign keys**; two unknown values do not imply they belong to the same entity.

A much more common and useful `COALESCE` pattern with `LEFT JOIN` is placing `COALESCE` in the `SELECT` list for display:

```sql
SELECT
    o.order_id,
    COALESCE(c.customer_name, '(unidentified customer)') AS customer_display
FROM orders AS o
LEFT JOIN customers AS c
    ON o.customer_id = c.customer_id;
```

This example assumes two tables `orders` and `customers` exist with the mentioned columns. `LEFT JOIN` keeps every order; if no customer matches, columns from `customers` can be `NULL` and `COALESCE` renders the fallback label.

## 9. Data Types of COALESCE Arguments

Arguments must have data types that **the DBMS can infer or convert to a compatible result type**. Not every combination of text and numbers is valid.

PostgreSQL example:

```sql
SELECT
    COALESCE(NULL::INTEGER, 100) AS numeric_fallback,
    COALESCE(NULL::VARCHAR, 'Not available') AS text_fallback,
    COALESCE(NULL::DATE, DATE '2026-11-14') AS date_fallback;
```

`::` is PostgreSQL's cast syntax. You can use `CAST(expression AS type)` for greater portability across DBMSs:

```sql
SELECT
    COALESCE(CAST(NULL AS INTEGER), 100) AS numeric_fallback,
    COALESCE(CAST(NULL AS VARCHAR(100)), 'Not available') AS text_fallback;
```

In PostgreSQL, the following expression is **not a valid fallback** for a numeric column:

```sql
-- May fail with a type conversion error: numeric and text types are incompatible.
SELECT COALESCE(discount_percent, 'Not available')
FROM member_profiles;
```

If you need a **display string**, explicitly cast the number to text first:

```sql
SELECT
    member_id,
    COALESCE(
        CAST(discount_percent AS VARCHAR(40)),
        'Not available'
    ) AS discount_display
FROM member_profiles
ORDER BY member_id;
```

This works well for the **presentation layer**; if further calculation is needed, it is better to return separate numeric and status columns and let the application format them.

Nor should you cast a date/time value to a string just to display `'Undetermined'` in the same column. When doing date math or sending data through an API, keeping the proper date/time type is usually far more useful:

```sql
-- Valid example: if no delivery date exists, fall back to expected date.
SELECT
    COALESCE(
        CAST(NULL AS DATE),
        DATE '2026-11-20'
    ) AS relevant_date;
```

**DBMS differences:** `COALESCE`'s type-resolution rules can depend on data type precedence and implicit conversion rules. In SQL Server, `COALESCE` is generally rewritten similarly to `CASE` and differs from `ISNULL` in how the return type is chosen. Inspect your schema and cast intentionally, especially when the result feeds into a column with bounded length or precision.

## 10. COALESCE vs. CASE, NULLIF, and Similar Functions

### 10.1. COALESCE Can Be Expressed with CASE

Conceptually, the expression:

```sql
COALESCE(work_email, personal_email, '(none)')
```

is logically equivalent to:

```sql
CASE
    WHEN work_email IS NOT NULL THEN work_email
    WHEN personal_email IS NOT NULL THEN personal_email
    ELSE '(none)'
END
```

When you only need the **first non-NULL value**, `COALESCE` is shorter and more direct. When you want more complex conditions such as "choose work email only if verified", `CASE` expresses it more clearly:

```sql
-- Hypothetical example assuming an extra work_email_verified column.
CASE
    WHEN work_email IS NOT NULL
         AND work_email_verified = TRUE
        THEN work_email
    WHEN personal_email IS NOT NULL
        THEN personal_email
    ELSE '(none)'
END
```

`COALESCE` only checks **whether a value is NULL**; it does not evaluate validity, verification, or priority based on other conditions.

### 10.2. NULLIF Does Nearly the Opposite

`NULLIF(a, b)` returns `NULL` if `a` and `b` are equal; otherwise it returns `a`. Combining `NULLIF` and `COALESCE` is very useful when input data uses sentinel values to mean "blank":

```sql
SELECT
    member_id,
    COALESCE(
        NULLIF(TRIM(phone), ''),
        '(no phone number)'
    ) AS phone_display
FROM member_profiles
ORDER BY member_id;
```

`NULLIF(TRIM(phone), '')` turns empty or whitespace-only strings into `NULL`, and `COALESCE` then selects the fallback text. For numeric columns, you can use `NULLIF(value, 0)` to convert `0` to `NULL` **if and only if** `0` signals missing data under business conventions. Do not apply that rule mechanically.

### 10.3. Equivalent Functions Across DBMSs

| Syntax | Common DBMSs | Meaning and Notes |
|---|---|---|
| `COALESCE(a, b, c, ...)` | Standard SQL; PostgreSQL, MySQL, SQL Server, Oracle, SQLite | Returns first non-`NULL` argument; supports multiple arguments |
| `IFNULL(a, b)` | MySQL, SQLite | Picks `a` if non-NULL, otherwise `b`; two arguments only |
| `ISNULL(a, b)` | SQL Server | Two-argument NULL replacement function; type/length resolution differs from `COALESCE` |
| `NVL(a, b)` | Oracle Database | Two-argument NULL replacement function; differs in casting and expression evaluation |
| `CASE WHEN ...` | Standard SQL; many DBMSs | Expresses arbitrary conditions, not limited to NULL handling |
| `NULLIF(a, b)` | Standard SQL; many DBMSs | Returns `NULL` when two expressions are equal |

Important note: in **SQL Server**, `ISNULL` is a **two-argument function**, whereas **MySQL** also has a single-argument `ISNULL(expr)` to **test whether an expression is NULL**; same name, different usage. For portable SQL, `COALESCE` is generally the more consistent choice.

### 10.4. Argument Evaluation and Side Effects

Semantically, `COALESCE` selects the first expression whose value is not `NULL`. Do not assume that **every DBMS guarantees evaluating each argument strictly once**, especially when arguments involve subqueries, functions with side effects, or error-prone expressions:

- PostgreSQL generally does not evaluate expressions after an argument already known to be non-`NULL`, though the optimizer may pre-evaluate certain constant expressions.
- SQL Server documents `COALESCE` as rewritten to `CASE`; certain expressions, such as subqueries, may be evaluated multiple times.
- Vendor-specific functions like `NVL` do not necessarily share the same argument-evaluation behavior as `COALESCE`.

When a fallback expression is expensive or depends on mutable state, extract the work into a subquery/CTE or suitable structure and verify your DBMS's rules. `COALESCE` is a value-selection tool, not a mechanism for controlling side effects.

## 11. COALESCE Is Not the Same as DEFAULT in Table Definitions

In column definitions, `DEFAULT` specifies the value used when an `INSERT` statement **omits the column** or uses the `DEFAULT` keyword; it does not ensure every `NULL` is automatically converted to the default.

PostgreSQL example:

```sql
CREATE TABLE practice_preferences (
    preference_id INTEGER PRIMARY KEY,
    notification_count INTEGER DEFAULT 0
);

INSERT INTO practice_preferences (preference_id)
VALUES (1);

INSERT INTO practice_preferences (preference_id, notification_count)
VALUES (2, NULL);

SELECT
    preference_id,
    notification_count,
    COALESCE(notification_count, 0) AS display_count
FROM practice_preferences
ORDER BY preference_id;
```

Explanation:

- Row `1` omits `notification_count`, so the database applies the default value `0`.
- Row `2` **explicitly passes `NULL`**; because the column allows NULL, `NULL` is stored.
- `COALESCE(notification_count, 0)` during `SELECT` displays `0` for both rows, without changing the stored data.

If business rules state a column **must never be missing**, combining `NOT NULL` with `DEFAULT` and validating writes is usually better than relying on `COALESCE` in every read query.

## 12. Common Mistakes

### Mistake 1: Assuming NULL Equals 0 or an Empty String

```sql
SELECT
    COALESCE(0, 9) AS number_value,
    COALESCE('', 'Fallback') AS text_value;
```

The results are not `9` or `'Fallback'`. The first arguments are already non-`NULL`.

**What to do:** verify data conventions; use `NULLIF` to turn "blank" sentinel values into `NULL` when appropriate.

### Mistake 2: Replacing NULL with 0 Before Every Statistical Calculation

```sql
-- Can alter the average's denominator and skew results.
SELECT AVG(COALESCE(discount_percent, 0))
FROM member_profiles;
```

If the question is "average of known discount rates", use:

```sql
SELECT AVG(discount_percent)
FROM member_profiles;
```

### Mistake 3: Using COALESCE in a Filter When You Only Want NULL

```sql
-- Matches both NULL and 0.
WHERE COALESCE(discount_percent, 0) = 0
```

```sql
-- Finds only missing values.
WHERE discount_percent IS NULL
```

### Mistake 4: Incompatible Type Casting

```sql
-- For a NUMERIC column in PostgreSQL, this is not a valid fallback value.
SELECT COALESCE(discount_percent, 'Unknown')
FROM member_profiles;
```

**What to do:** keep the output numeric with a numeric fallback, or explicitly cast to text **if the goal is truly display formatting**.

### Mistake 5: Believing COALESCE Modifies Source Data

`COALESCE` in `SELECT` only changes query output. If the system needs non-NULL source data, enforce constraints or sanitize data during ingestion.

### Mistake 6: Using COALESCE to Join Missing Keys

Joining on `COALESCE(a.id, 0) = COALESCE(b.id, 0)` can join rows that lack keys or accidentally join them to an actual key `0`. Use "null-safe" comparison logic only when business rules genuinely demand it.

### Mistake 7: Ordering Fallback Arguments Against Priority Rules

```sql
-- Prioritizes personal email.
COALESCE(personal_email, work_email)

-- Prioritizes work email.
COALESCE(work_email, personal_email)
```

Both are syntactically valid, yet return different results when both emails are provided. Make sure the order reflects business rules.

## 13. Worked Practice Exercises

The exercises below use the `member_profiles` table created in Section 3.

### Exercise 1: Predict Expression Results

Without running the query immediately, predict the results:

```sql
SELECT
    COALESCE(NULL, 7, 9) AS a,
    COALESCE(0, 7) AS b,
    COALESCE('', 'Hello') AS c,
    COALESCE(NULL, NULL, 'SQL') AS d;
```

**Answer:** `a = 7`, `b = 0`, `c = ''`, and `d = 'SQL'`. In PostgreSQL, an empty string is a non-`NULL` value.

### Exercise 2: Display Priority Email

Requirement: for each member, take work email if available; otherwise take personal email; if both are missing, display `'Not reachable'`.

```sql
SELECT
    member_id,
    full_name,
    COALESCE(
        work_email,
        personal_email,
        'Not reachable'
    ) AS contact_email
FROM member_profiles
ORDER BY member_id;
```

On the sample data, the results in order are: `an@company.example`, `binh@example.net`, `Not reachable`, `Not reachable`.

### Exercise 3: Fix Empty Nickname Not Falling Back

Requirement: if `nickname` is empty or whitespace-only, display `full_name`.

```sql
SELECT
    member_id,
    COALESCE(
        NULLIF(TRIM(nickname), ''),
        full_name
    ) AS display_name
FROM member_profiles
ORDER BY member_id;
```

**Explanation:** `TRIM` removes extra whitespace; `NULLIF(..., '')` turns empty strings into `NULL`; `COALESCE` picks `full_name` as the fallback.

### Exercise 4: How Do Two Ways of Averaging Differ?

Run the query:

```sql
SELECT
    AVG(discount_percent) AS known_average,
    AVG(COALESCE(discount_percent, 0)) AS zero_filled_average
FROM member_profiles;
```

**Answer:** `known_average = 5.00` and `zero_filled_average = 2.50`, because the first divides by **2 known values**, whereas the second divides by **4 rows after replacing NULL with 0**.

Follow-up question: In which report should the second value be used? Only when business rules **explicitly specify** that undeclared discounts count as 0% before averaging.

### Exercise 5: Count Members Missing Both Email Columns

Requirement: retrieve only members whose `work_email` and `personal_email` are both `NULL`.

Direct approach:

```sql
SELECT
    member_id,
    full_name
FROM member_profiles
WHERE work_email IS NULL
  AND personal_email IS NULL
ORDER BY member_id;
```

An equivalent way on the sample data:

```sql
SELECT
    member_id,
    full_name
FROM member_profiles
WHERE COALESCE(work_email, personal_email) IS NULL
ORDER BY member_id;
```

For these columns, the result is **Lê Chi** and **Phạm Dũng**. If the database treats empty strings as "no email" by business convention, normalize strings before checking.

### Exercise 6: Distinguishing Raw Data from Fallback Values

Requirement: display `0` if discount is not entered, while including a `has_discount_value` column indicating whether a discount was declared.

```sql
SELECT
    member_id,
    COALESCE(discount_percent, 0) AS display_discount,
    CASE
        WHEN discount_percent IS NULL THEN FALSE
        ELSE TRUE
    END AS has_discount_value
FROM member_profiles
ORDER BY member_id;
```

In PostgreSQL, the status column can be written concisely:

```sql
SELECT
    member_id,
    COALESCE(discount_percent, 0) AS display_discount,
    discount_percent IS NOT NULL AS has_discount_value
FROM member_profiles
ORDER BY member_id;
```

Nguyễn An's row has `display_discount = 0` and `has_discount_value = TRUE`; Trần Bình and Phạm Dũng have `display_discount = 0` yet `has_discount_value = FALSE`. This distinction is critical when producing data quality reports.

## 14. Key Reminders for Using COALESCE Semantically

| Question | Suggested Syntax | Note |
|---|---|---|
| What is the first non-`NULL` value? | `COALESCE(a, b, c)` | Evaluated left to right |
| What label should appear if missing? | `COALESCE(email, '(none)')` | Changes display output only |
| Should empty strings be treated as missing? | `COALESCE(NULLIF(TRIM(name), ''), fallback)` | Check data conventions and DBMS |
| Should an empty sum show 0? | `COALESCE(SUM(amount), 0)` | Place outside the aggregate |
| Find rows that are truly NULL? | `column IS NULL` | No need to coerce to a fallback |
| Keep unknown separate from 0? | Raw column + display/status column | Prevents losing information |
| Incompatible data types? | `CAST` or separate display column | Do not assume DBMS casts as desired |

**`COALESCE` does not "erase NULL" in the database.** It picks a non-`NULL` value for use in the current expression. Clarify the purpose of the fallback value: **readable display, business calculation rule, or prioritized data selection**. Only when that intent is clear will `COALESCE` make your queries both concise and accurate.
