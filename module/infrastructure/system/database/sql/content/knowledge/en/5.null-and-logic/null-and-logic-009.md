# Null-Safe Comparisons and SQL Portability

## 1. Why Does Comparing with NULL Require a Different Mindset?

In SQL, `NULL` indicates a value that is **unknown, absent, or not yet provided**, depending on the column's semantics. It is not the number `0`, the empty string `''`, the string `'NULL'`, or a special value that can be compared with `=` like ordinary data.

Consider the requirement: "Find customers whose primary email and backup email are the same, including when both have no email yet." If you write:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email = backup_email;
~~~

then two columns both being `NULL` **do not make the equality expression evaluate to `TRUE`**. Under standard SQL logic, `NULL = NULL` produces `UNKNOWN`. Because the `WHERE` clause only keeps rows where the condition is `TRUE`, rows where both emails are `NULL` are excluded.

This lesson focuses on choosing the right comparison when data may be missing and writing queries that are portable across database management systems (DBMSs). The key questions are:

1. Do you need to find **missing values** (`IS NULL`) or **compare two potentially missing values** (null-safe equality)?
2. Are two values both being `NULL` considered "equivalent" by business rules?
3. Must the expression return an **explicit `TRUE`/`FALSE`**, or does it only need to filter properly in `WHERE` / `JOIN ON`?
4. Which SQL engine will run the statement, and is that comparison feature supported in the version in use?

## 2. Example Table

The primary examples use standard SQL syntax supported by PostgreSQL. If running on another DBMS, you may need to adjust data type declarations or date literals, while the comparison concepts remain the same.

~~~sql
CREATE TABLE contacts (
    contact_id       INTEGER PRIMARY KEY,
    primary_email    VARCHAR(100),
    backup_email     VARCHAR(100),
    region_code      VARCHAR(5),
    deactivated_at   DATE
);

INSERT INTO contacts (
    contact_id, primary_email, backup_email, region_code, deactivated_at
)
VALUES
    (1, 'an@example.test',   'an@example.test',   'VN', NULL),
    (2, 'binh@example.test', NULL,                'VN', NULL),
    (3, NULL,                NULL,                'SG', NULL),
    (4, 'chi@example.test',  'oldchi@example.test', NULL, DATE '2026-08-01'),
    (5, NULL,                'ha@example.test',   'VN', NULL),
    (6, 'lan@example.test',  'lan@example.test',   NULL, NULL);
~~~

Both `primary_email` and `backup_email` allow `NULL`. This table covers every case:

| contact_id | primary_email | backup_email | Value Relationship |
| ---: | --- | --- | --- |
| 1 | `an@example.test` | `an@example.test` | Same known value |
| 2 | `binh@example.test` | `NULL` | Missing on one side only |
| 3 | `NULL` | `NULL` | Missing on both sides |
| 4 | `chi@example.test` | `oldchi@example.test` | Two different known values |
| 5 | `NULL` | `ha@example.test` | Missing on one side only |
| 6 | `lan@example.test` | `lan@example.test` | Same known value |

In the data table, `NULL` is a way to **represent** a missing value, not a text string stored in the column.

## 3. Three-Valued Logic: TRUE, FALSE, UNKNOWN

With ordinary comparison operators `=`, `<>`, `<`, `>`, `<=`, and `>=`, if either operand is `NULL`, the result is usually `UNKNOWN`. SQL uses **three-valued logic** (3VL) for conditional expressions.

| Left Side | Right Side | `a = b` | `a <> b` |
| --- | --- | --- | --- |
| `'a'` | `'a'` | TRUE | FALSE |
| `'a'` | `'b'` | FALSE | TRUE |
| `'a'` | `NULL` | UNKNOWN | UNKNOWN |
| `NULL` | `'a'` | UNKNOWN | UNKNOWN |
| `NULL` | `NULL` | UNKNOWN | UNKNOWN |

The following two expressions **do not find rows with `NULL` values**:

~~~sql
-- Wrong if the goal is finding missing values:
SELECT contact_id FROM contacts WHERE primary_email = NULL;

-- Wrong if the goal is finding populated values:
SELECT contact_id FROM contacts WHERE primary_email <> NULL;
~~~

In standard SQL, neither query returns any rows: every comparison against the `NULL` literal here evaluates to `UNKNOWN`.

Three-valued logic also affects `AND`, `OR`, and `NOT`:

| Expression | Result |
| --- | --- |
| `TRUE AND UNKNOWN` | UNKNOWN |
| `FALSE AND UNKNOWN` | FALSE |
| `TRUE OR UNKNOWN` | TRUE |
| `FALSE OR UNKNOWN` | UNKNOWN |
| `NOT UNKNOWN` | UNKNOWN |

Example:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email = backup_email
   OR contact_id = 3
ORDER BY contact_id;
~~~

The query returns `1, 3, 6`. For row 3, `primary_email = backup_email` is `UNKNOWN`, yet `contact_id = 3` is `TRUE`, so `UNKNOWN OR TRUE` becomes `TRUE`. The `WHERE` clause only accepts `TRUE`; both `FALSE` and `UNKNOWN` are excluded.

**Important distinction:** a condition can work properly as a filter even though its logical value is sometimes `UNKNOWN`. When you need to output a strict two-valued flag column or pass the result somewhere requiring a definite boolean, handle the `NULL` case explicitly.

## 4. Testing Whether a Value Is NULL: IS NULL and IS NOT NULL

When you want to know whether a column **is missing a value or not**, use the `IS NULL` / `IS NOT NULL` predicates:

~~~sql
-- Contacts without a primary email: IDs 3 and 5.
SELECT contact_id
FROM contacts
WHERE primary_email IS NULL
ORDER BY contact_id;

-- Contacts with a primary email: IDs 1, 2, 4, and 6.
SELECT contact_id
FROM contacts
WHERE primary_email IS NOT NULL
ORDER BY contact_id;
~~~

`IS NULL` and `IS NOT NULL` return deterministic results (`TRUE` or `FALSE`) to test absence vs. presence. They are part of standard SQL and broadly supported across mainstream DBMSs.

In business scenarios, the absence of a date is often used to signify a state:

~~~sql
-- Contacts without a deactivation date.
SELECT contact_id
FROM contacts
WHERE deactivated_at IS NULL
ORDER BY contact_id;
-- 1, 2, 3, 5, 6
~~~

However, **`NULL` does not automatically mean "active"**: interpret it that way only when the data model and business rules explicitly define it. A deactivation date might simply not have been recorded due to a data error, not only because the entity is still active.

## 5. Null-Safe Equality Comparisons

### 5.1. Standard Comparison: Equal Only When Both Values Are Known

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email = backup_email
ORDER BY contact_id;
-- 1, 6
~~~

On row 3, both emails are missing, so the comparison evaluates to `UNKNOWN` and the row does not appear.

### 5.2. IS NOT DISTINCT FROM: Two NULLs Are Treated as Not Distinct

Standard SQL defines a null-aware comparison predicate:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email IS NOT DISTINCT FROM backup_email
ORDER BY contact_id;
-- 1, 3, 6
~~~

`a IS NOT DISTINCT FROM b` returns:

- `TRUE` if both values are known and equal.
- `TRUE` if both are `NULL`.
- `FALSE` if only one side is `NULL`, or both values are known and unequal.

It is a **null-aware equivalence comparison** that produces a two-valued result (`TRUE` or `FALSE`), never `UNKNOWN` like `=` does when encountering `NULL`.

| a | b | `a = b` | `a IS NOT DISTINCT FROM b` |
| --- | --- | --- | --- |
| `'x'` | `'x'` | TRUE | TRUE |
| `'x'` | `'y'` | FALSE | FALSE |
| `'x'` | `NULL` | UNKNOWN | FALSE |
| `NULL` | `'x'` | UNKNOWN | FALSE |
| `NULL` | `NULL` | UNKNOWN | TRUE |

**Semantic note:** two unknown emails do not mean they actually refer to the same address. This comparison merely states that under the **null-aware comparison rule chosen by the author**, two missing cells are treated as not distinct. Do not apply that rule if the business requires proof that the two emails genuinely match.

### 5.3. IS DISTINCT FROM: Null-Safe Inequality

The dual predicate is:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email IS DISTINCT FROM backup_email
ORDER BY contact_id;
-- 2, 4, 5
~~~

`a IS DISTINCT FROM b` returns `TRUE` when exactly one side is `NULL` or two known values differ; it returns `FALSE` when both are `NULL` or both hold the same known value.

By contrast, `a <> b` finds only cases where **both are non-NULL and different**:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email <> backup_email;
-- 4
~~~

### 5.4. Portable Equivalent Patterns Across Multiple SQL Engines

Not every DBMS supports `IS [NOT] DISTINCT FROM` directly in every version. Within `WHERE` or `JOIN ON`, you can express a condition that **selects the exact same row pairs** using standard operators:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email = backup_email
   OR (primary_email IS NULL AND backup_email IS NULL)
ORDER BY contact_id;
-- 1, 3, 6
~~~

Both columns being `NULL` makes the second branch `TRUE`. Both columns having equal values makes the first branch `TRUE`. If only one side is `NULL`, the overall expression may be `UNKNOWN`, yet `WHERE` still excludes that row as desired. Therefore this is an **equivalent filter substitution**, though it does not necessarily yield a two-valued boolean on every row.

Similarly, to filter pairs considered distinct:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email <> backup_email
   OR (primary_email IS NULL AND backup_email IS NOT NULL)
   OR (primary_email IS NOT NULL AND backup_email IS NULL)
ORDER BY contact_id;
-- 2, 4, 5
~~~

This is also a filter pattern and can return `UNKNOWN` in certain combinations if used as a standalone expression. When you need a **completely deterministic result column**, use `CASE`:

~~~sql
SELECT
    contact_id,
    CASE
        WHEN primary_email IS NULL AND backup_email IS NULL THEN 1
        WHEN primary_email IS NULL OR backup_email IS NULL THEN 0
        WHEN primary_email = backup_email THEN 1
        ELSE 0
    END AS emails_equal_null_safe
FROM contacts
ORDER BY contact_id;
~~~

Result:

| contact_id | emails_equal_null_safe |
| ---: | ---: |
| 1 | 1 |
| 2 | 0 |
| 3 | 1 |
| 4 | 0 |
| 5 | 0 |
| 6 | 1 |

`1`/`0` is used as the result in this example to accommodate DBMSs that do not allow returning a boolean type directly in the `SELECT` list. The first branch handles two `NULL`s, the next branch handles one `NULL`, and the remaining logic compares known values.

## 6. Choosing Syntax by DBMS and Version

All DBMSs support `IS NULL` / `IS NOT NULL`, while syntax for **null-safe comparison of two potentially NULL values** is not uniform:

| DBMS | Common Null-Safe Equality Syntax | Notes |
| --- | --- | --- |
| PostgreSQL | `a IS NOT DISTINCT FROM b` | Also supports `IS DISTINCT FROM` |
| MySQL / MariaDB | `a <=> b` | Null-safe equality operator specific to these engines; negate for "distinct" as needed |
| SQL Server 2022 and later | `a IS NOT DISTINCT FROM b` | Older versions need `OR ... IS NULL` filter patterns or `CASE` |
| SQLite | `a IS b`, or `a IS NOT DISTINCT FROM b` in supporting versions | `IS`/`IS NOT` have SQLite-specific semantics; be careful when operands are boolean literals |
| Other engines or versions | Check DBMS documentation; use portable predicate patterns when needed | Standard SQL syntax is not guaranteed to be implemented in all versions |

MySQL example:

~~~sql
-- MySQL/MariaDB:
SELECT contact_id
FROM contacts
WHERE primary_email <=> backup_email;
~~~

SQLite example comparing two email columns:

~~~sql
-- SQLite:
SELECT contact_id
FROM contacts
WHERE primary_email IS backup_email;
~~~

Do not copy `<=>` directly into PostgreSQL or SQL Server. Conversely, if an application targets multiple DBMSs, detect the dialect in the data-access layer and use the corresponding syntax, or choose a portable conditional expression suited to the context.

**Portability is not just syntax.** String comparison results also depend on **collation** and data types: some systems are case-sensitive by default while others are not; handling of Unicode characters, Vietnamese diacritics, and trailing spaces can also differ. Porting syntactically valid SQL does not guarantee identical result sets if collation changes.

## 7. Common Traps When NULL Appears in Conditions

### 7.1. NOT IN Can Exclude Every Row When the Subquery Contains NULL

Consider a blocked-emails table:

~~~sql
CREATE TABLE blocked_emails (
    email VARCHAR(100)
);

INSERT INTO blocked_emails (email)
VALUES ('chi@example.test'), (NULL);
~~~

A seemingly reasonable query:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email NOT IN (
    SELECT email
    FROM blocked_emails
)
ORDER BY contact_id;
~~~

On the sample data, this query **returns zero rows**. `NOT IN` is logically equivalent to requiring the value to differ from every element; a `NULL` element causes the comparison to become `UNKNOWN`, and `WHERE` drops the row. Rows with genuinely blocked emails are excluded as well.

To find contacts **not matching any known email** in the blocklist, use `NOT EXISTS`:

~~~sql
SELECT c.contact_id
FROM contacts AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_emails AS b
    WHERE b.email = c.primary_email
)
ORDER BY c.contact_id;
-- 1, 2, 3, 5, 6
~~~

`NOT EXISTS` checks whether any row satisfies the correlated condition; the `b.email = NULL` row never produces a `TRUE` match. This query **keeps** contacts whose `primary_email` is `NULL` (IDs 3 and 5), because no matching email was found in the blocklist. If business rules allow only contacts with a known email, add:

~~~sql
SELECT c.contact_id
FROM contacts AS c
WHERE c.primary_email IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM blocked_emails AS b
      WHERE b.email = c.primary_email
  )
ORDER BY c.contact_id;
-- 1, 2, 6
~~~

If the blocking policy treats `NULL` as matching `NULL`, write a null-aware comparison inside the subquery. **The right choice depends on business rules, not syntax alone.**

### 7.2. JOIN with NULL Keys

Standard join condition:

~~~sql
SELECT a.contact_id AS left_id, b.contact_id AS right_id
FROM contacts AS a
JOIN contacts AS b
    ON a.region_code = b.region_code
WHERE a.contact_id < b.contact_id
ORDER BY left_id, right_id;
~~~

Rows with `region_code = NULL` do not match each other. On the sample data, rows 4 and 6 both lack a region yet form no joined pair under `=`.

If the task **genuinely intends to group both unknown region values into the same match**, you can write:

~~~sql
-- Supported in PostgreSQL and DBMSs with IS NOT DISTINCT FROM:
SELECT a.contact_id AS left_id, b.contact_id AS right_id
FROM contacts AS a
JOIN contacts AS b
    ON a.region_code IS NOT DISTINCT FROM b.region_code
WHERE a.contact_id < b.contact_id
ORDER BY left_id, right_id;
~~~

Portable alternative `ON` pattern:

~~~sql
ON a.region_code = b.region_code
   OR (a.region_code IS NULL AND b.region_code IS NULL)
~~~

Check **semantic correctness**: two contacts with undetermined regions do not mean they share the same region. Running a null-safe join on a sparsely populated column can cause many `NULL` rows to cross-join into huge pair counts, skewing business results and increasing query cost.

### 7.3. COALESCE Is Not a Default Null-Safe Equality Operator

`COALESCE(x, default_value)` replaces `NULL` with a fallback value, which is useful for display or calculation when backed by a clear rule. Turning it into a comparison shortcut:

~~~sql
-- Error-prone if the fallback value can appear in real data:
WHERE COALESCE(primary_email, 'unknown@example.test')
    = COALESCE(backup_email,  'unknown@example.test')
~~~

can confuse `NULL` with an actual email equal to `'unknown@example.test'`. On numeric, string, or date/time columns, this also risks **sentinel collision** or unwanted type conversions.

A `COALESCE` expression can also hinder standard index usage if it transforms the filtered column directly. Depending on the DBMS, the optimizer may use a functional/expression index, so inspect the execution plan rather than assuming this pattern is fast.

When you need a null-aware comparison, prefer `IS NOT DISTINCT FROM` or explicit filter patterns; use `COALESCE` when the business truly defines a default value.

### 7.4. NULL with NOT, BETWEEN, and Arithmetic

~~~sql
-- If backup_email is NULL, the condition below evaluates to UNKNOWN:
SELECT contact_id
FROM contacts
WHERE NOT (primary_email = backup_email);
-- Only ID 4; does not automatically include IDs 2, 3, 5.
~~~

`NOT UNKNOWN` remains `UNKNOWN`, so negating standard equality is **not** equivalent to null-safe inequality.

In arithmetic, addition or multiplication with a `NULL` operand normally returns `NULL`; with `BETWEEN`, `LIKE`, and many other comparisons, `NULL` generally yields `UNKNOWN`. `NULLIF(x, 0)` is commonly used to turn a zero denominator into `NULL` before division:

~~~sql
-- Illustrating the pattern to avoid direct division by 0:
SELECT 100.0 / NULLIF(0, 0) AS result_value;
-- In DBMSs supporting this expression, result_value is NULL.
~~~

The `NULL` result must be handled appropriately by the application or outer expressions; it does not mean "the division result is 0".

## 8. NULL in Aggregation, Sorting, and Constraints

### 8.1. COUNT and GROUP BY

Aggregate functions generally ignore `NULL` in their **arguments**: `COUNT(col)` counts only non-`NULL` values, whereas `COUNT(*)` counts all rows. Functions like `SUM` and `AVG` also skip `NULL` values; if no valid values remain, the result may be `NULL` rather than `0`.

~~~sql
SELECT
    COUNT(*) AS total_contacts,
    COUNT(primary_email) AS contacts_with_primary_email,
    COUNT(backup_email) AS contacts_with_backup_email
FROM contacts;
-- total_contacts = 6
-- contacts_with_primary_email = 4
-- contacts_with_backup_email = 4
~~~

`GROUP BY region_code` places rows with `region_code IS NULL` into one shared group for aggregation, even though `NULL = NULL` is not `TRUE`. `SELECT DISTINCT region_code` likewise returns a single `NULL` row for records missing a region. These are **grouping and deduplication rules**, not proof that `=` has changed.

### 8.2. NULL Ordering Differs Across DBMSs

With `ORDER BY region_code ASC`, a SQL engine may place `NULL` before or after known values. Some DBMSs support `NULLS FIRST` / `NULLS LAST`, though not all versions share the same syntax. When you want **NULLs at the end** and need a relatively portable pattern, use an auxiliary sort expression:

~~~sql
SELECT contact_id, region_code
FROM contacts
ORDER BY
    CASE WHEN region_code IS NULL THEN 1 ELSE 0 END ASC,
    region_code ASC,
    contact_id ASC;
~~~

All known values receive sort key `0` and `NULL` values receive `1`; thus `NULL`s appear last regardless of DBMS defaults. `contact_id` acts as a tie-breaker to keep output stable for identical `region_code` values.

### 8.3. UNIQUE and CHECK Do Not Automatically Replace NOT NULL

`UNIQUE` on a column can allow multiple `NULL` rows in some DBMSs, while other systems enforce stricter limits. Therefore **never infer NULL rules from the word UNIQUE alone**; check your exact DBMS, version, and index/constraint configuration. If a column must have a value, declare `NOT NULL` explicitly.

For `CHECK` constraints, standard SQL considers a constraint satisfied whenever the condition is not `FALSE` (including `UNKNOWN`), so:

~~~sql
CREATE TABLE payments (
    payment_id INTEGER PRIMARY KEY,
    amount DECIMAL(12, 2) CHECK (amount > 0)
);
~~~

may still accept `amount = NULL` despite `CHECK (amount > 0)`. If the amount must be mandatory and positive:

~~~sql
CREATE TABLE payments_strict (
    payment_id INTEGER PRIMARY KEY,
    amount DECIMAL(12, 2) NOT NULL CHECK (amount > 0)
);
~~~

Combining `NOT NULL` and `CHECK` expresses both **data presence** and **value validity**.

## 9. Comparing NULL When Parameters Come from an Application

In an application, a parameter value might be missing: a user has not entered an email, data is unsynced, or a filter lets users select "no email yet". Passing `NULL` into an `=` placeholder does not turn it into an `IS NULL` check.

JDBC example:

~~~java
String sql = "SELECT contact_id FROM contacts WHERE primary_email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setNull(1, java.sql.Types.VARCHAR);
    // The expression primary_email = NULL is UNKNOWN;
    // the query returns no rows where primary_email IS NULL.
}
~~~

To design an **email filter with a nullable parameter**, there are two approaches:

**Approach 1 — Branch in the application layer according to filter semantics**, which is readable and highly portable:

~~~java
String sql = (email == null)
        ? "SELECT contact_id FROM contacts WHERE primary_email IS NULL"
        : "SELECT contact_id FROM contacts WHERE primary_email = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    if (email != null) {
        statement.setString(1, email);
    }

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            int id = rs.getInt("contact_id");
            System.out.println(id);
        }
    }
}
~~~

Here, Java `null` is **defined** as a request to find missing emails. In another API, `null` might mean "do not apply this filter", in which case `WHERE primary_email IS NULL` should not be generated. Define parameter semantics before choosing syntax.

**Approach 2 — Null-safe comparison with a parameter**, if supported by the DBMS:

~~~sql
-- PostgreSQL, SQL Server 2022+, and DBMSs supporting this syntax:
SELECT contact_id
FROM contacts
WHERE primary_email IS NOT DISTINCT FROM ?;
~~~

This example uses `?` as a JDBC-style placeholder, where the driver binds a nullable value. Actual placeholder syntax depends on the library/DBMS (such as named parameters, `$1`, or `@p1`). MySQL can use `primary_email <=> ?`. In DBMSs lacking a null-safe operator, the application can branch as in Approach 1 or build the equivalent `IS NULL` and `=` condition.

**Query safety:** parameterization separates data from SQL syntax, reducing SQL injection risk. Never concatenate user-supplied values directly into SQL strings, even if you add single quotes yourself. Placeholders represent **values** only, never table/column names or keywords.

## 10. Subtle Portability Differences Often Overlooked

| Topic | Difference That Can Affect Behavior | Mitigation |
| --- | --- | --- |
| Null-safe operators | `IS NOT DISTINCT FROM`, `<=>`, `IS` vary | Choose by dialect, version, or `OR/IS NULL` pattern |
| Boolean representation | `TRUE`/`FALSE`, `BOOLEAN`, `BIT`, and comparisons differ | Use DBMS-supported types/syntax, or `CASE` returning `1`/`0` |
| Empty strings | Some systems (notably Oracle for empty character strings) treat `''` as `NULL` | Define "empty" vs. "absent" clearly and test on target DBMS |
| NULL ordering | `ORDER BY` places NULLs first or last differently | Write `CASE WHEN col IS NULL THEN 1 ELSE 0 END` when consistency is required |
| Collation | Case sensitivity, accents, and character rules differ | Configure collation and normalize data per business rules |
| UNIQUE and NULL | Number of allowed NULLs varies | Declare `NOT NULL` when required; check index/constraint docs |
| Date/time literals | `DATE 'YYYY-MM-DD'` and casts are non-uniform | Use typed driver parameters or verified syntax |
| Types and casting | Cross-type comparisons may implicitly cast or error | Declare column/parameter types explicitly, avoid implicit casting |

To migrate an application safely to another DBMS, check **SQL statements, schema, data types, collation, constraints, driver, and version** together. A query executing without errors does not prove its results match in every `NULL` scenario.

Regarding performance, `IS NULL` is not inherently "slow" or "unable to use indexes". Index usage depends on the DBMS, statistics, data distribution, and index type. Expressions like `COALESCE(column, ...)` or `OR` branches can influence optimizer plan choices; check `EXPLAIN` / the execution plan and measure on representative data when performance matters.

## 11. Practice Exercises

Use the `contacts` table from Section 2. Exercises can be executed in SQL on your engine; if your DBMS does not support `IS NOT DISTINCT FROM`, use the fallback patterns in Section 5.

### Exercise 1 — Predict the Output

Given the conditions:

~~~sql
-- A
WHERE primary_email = backup_email

-- B
WHERE primary_email IS NOT DISTINCT FROM backup_email

-- C
WHERE primary_email IS DISTINCT FROM backup_email

-- D
WHERE primary_email IS NULL
~~~

List the `contact_id`s matching each condition.

**Answer:**

| Condition | contact_id |
| --- | --- |
| A | 1, 6 |
| B | 1, 3, 6 |
| C | 2, 4, 5 |
| D | 3, 5 |

The difference between A and B comes from row 3, where both emails are `NULL`.

### Exercise 2 — Write Portable SQL

Without using `IS NOT DISTINCT FROM`, filter contacts whose two emails match under the rule that **two `NULL`s are considered equivalent**.

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email = backup_email
   OR (primary_email IS NULL AND backup_email IS NULL)
ORDER BY contact_id;
~~~

The query returns `1, 3, 6`. Explain why the filter expression can evaluate to `UNKNOWN` on row 2 or 5 while still selecting the right rows.

### Exercise 3 — Do Not Confuse "Distinct" with "Not Equal"

Find contacts whose primary email **differs** from their backup email, including cases where only one email has data. Why is `primary_email <> backup_email` insufficient?

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email <> backup_email
   OR (primary_email IS NULL AND backup_email IS NOT NULL)
   OR (primary_email IS NOT NULL AND backup_email IS NULL)
ORDER BY contact_id;
-- 2, 4, 5
~~~

The `<>` operator does not return `TRUE` when one side is `NULL`, so missing-data cases must be handled separately.

### Exercise 4 — Spot the NOT IN Bug

Predict the output when `blocked_emails` contains `'chi@example.test'` and `NULL`:

~~~sql
SELECT contact_id
FROM contacts
WHERE primary_email NOT IN (SELECT email FROM blocked_emails);
~~~

Why are zero rows returned? Fix the query to filter known emails that are not blocked. One solution uses `primary_email IS NOT NULL` combined with `NOT EXISTS` as shown in Section 7.

### Exercise 5 — Choose the Business-Appropriate Solution

A system should mark "email confirmed" only when **both columns hold the same actual email address**, never accepting both being `NULL` as confirmed. Choose between:

~~~sql
-- Option A
WHERE primary_email = backup_email

-- Option B
WHERE primary_email IS NOT DISTINCT FROM backup_email
~~~

**Answer:** Option A fits the requirement that at least one matching email exists: when both columns are `NULL`, A does not select the row. To make the requirement "an actual email must be provided" even clearer, write:

~~~sql
WHERE primary_email IS NOT NULL
  AND primary_email = backup_email
~~~

The extra predicate helps readers understand the business intent and simplifies maintenance.

## 12. Conclusion

Null-safe comparisons begin by separating three goals: **checking for missing data** with `IS NULL`, **comparing known values** with `=`/`<>`, and **comparing two potentially missing values** with `IS [NOT] DISTINCT FROM` or an equivalent pattern. Inside a `WHERE` filter, conditions using `OR` and `IS NULL` can select the right rows even when intermediate results are sometimes `UNKNOWN`; when a strictly two-valued flag is needed, handle it explicitly with `CASE`.

To keep SQL portable, pay attention to dialect and version, empty string vs. `NULL` behavior, collation, sort order, constraints, and parameter binding. Before writing syntax, answer the business question: **should two unknown values truly be treated as equal in this operation?**
