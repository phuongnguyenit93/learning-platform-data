# NULL in DISTINCT, GROUP BY, ORDER BY, and UNIQUE Constraints

In SQL, `NULL` represents a value that is **absent or undetermined** according to each column's semantics. Therefore, it is not the number `0`, the empty string `''`, or an ordinary value that can be compared using `=`. What often causes confusion is that **for the exact same `NULL`, different SQL operations follow different rules**:

- `DISTINCT` removes duplicate rows and retains only one representative for corresponding `NULL` values.
- `GROUP BY` places rows with `NULL` grouping keys into the same group.
- `ORDER BY` still sorts rows with `NULL`, though whether the default position is first or last depends on the DBMS.
- `UNIQUE` prevents duplicate keys in stored data, yet rules for allowing multiple `NULL`s vary across DBMSs and even include options that change that behavior.

This lesson explains the reasoning behind each behavior, provides concrete tables and queries, and highlights common mistakes when designing reports and data constraints.

> Primary illustrative queries use **PostgreSQL**. `SELECT DISTINCT` and `GROUP BY` follow general SQL principles; for default `NULL` ordering and `UNIQUE` behavior, always check your exact DBMS, version, and configuration when applying them.

## 1. Foundation: `NULL` Does Not Compare Like an Ordinary Value

In SQL, comparing with `NULL` usually yields **UNKNOWN**, not `TRUE` or `FALSE`:

| Expression | Result in SQL Logic | Meaning |
|---|---|---|
| `5 = 5` | `TRUE` | Two defined values are equal |
| `5 = NULL` | `UNKNOWN` | Cannot conclude equality |
| `NULL = NULL` | `UNKNOWN` | Cannot conclude two missing values are equal |
| `NULL <> NULL` | `UNKNOWN` | Cannot conclude they differ either |
| `NULL IS NULL` | `TRUE` | Checks whether a value is missing |
| `5 IS NULL` | `FALSE` | Value `5` is not `NULL` |
| `NULL IS NOT DISTINCT FROM NULL` | `TRUE` | "Not distinct" comparison, treating two corresponding `NULL`s as in the same group |
| `5 IS DISTINCT FROM NULL` | `TRUE` | A defined value and a `NULL` are treated as distinct |

The two operators `IS DISTINCT FROM` and `IS NOT DISTINCT FROM` are supported in PostgreSQL and exist in other SQL environments, though support and syntax vary by DBMS.

PostgreSQL example:

```sql
SELECT
    CAST(NULL AS INTEGER) = CAST(NULL AS INTEGER) AS equal_result,
    CAST(NULL AS INTEGER) IS NOT DISTINCT FROM CAST(NULL AS INTEGER)
        AS not_distinct_result;
```

Result: `equal_result` is SQL `NULL` (representing `UNKNOWN`), whereas `not_distinct_result` is `TRUE`.

Key takeaway: **duplicate detection in `DISTINCT`, grouping in `GROUP BY`, and `UNIQUE` policies do not simply evaluate `a = b` per row**. Consequently, there is no contradiction between `NULL = NULL` not returning `TRUE` and two rows with `NULL` still belonging to the same group.

## 2. Running Sample Dataset

Create a sample employees table. The `department` column contains unknown departments; `email` contains unprovided addresses; `bonus` contains undetermined bonuses. The temporary table below exists only for the current PostgreSQL session:

```sql
CREATE TEMP TABLE demo_employees (
    employee_id INTEGER PRIMARY KEY,
    department VARCHAR(30),
    email VARCHAR(255),
    bonus NUMERIC(12, 2)
);

INSERT INTO demo_employees (employee_id, department, email, bonus)
VALUES
    (1, 'Sales', 'alice@example.test',   1000.00),
    (2, 'Sales', NULL,                   NULL),
    (3, 'HR',    'bob@example.test',      800.00),
    (4, NULL,    NULL,                   200.00),
    (5, NULL,    NULL,                   NULL),
    (6, 'IT',    'charlie@example.test',  900.00),
    (7, 'Sales', 'diana@example.test',   1000.00),
    (8, 'HR',    NULL,                    800.00);
```

Data:

| employee_id | department | email | bonus |
|---:|---|---|---:|
| 1 | Sales | alice@example.test | 1000.00 |
| 2 | Sales | `NULL` | `NULL` |
| 3 | HR | bob@example.test | 800.00 |
| 4 | `NULL` | `NULL` | 200.00 |
| 5 | `NULL` | `NULL` | `NULL` |
| 6 | IT | charlie@example.test | 900.00 |
| 7 | Sales | diana@example.test | 1000.00 |
| 8 | HR | `NULL` | 800.00 |

There are **8 rows**, including **2 rows with `department IS NULL`**, **4 rows with `email IS NULL`**, and **2 rows with `bonus IS NULL`**. The intentional repeated values let us observe each operation clearly.

One basic operation before diving deeper:

```sql
-- Returns employees whose department is undetermined.
SELECT employee_id
FROM demo_employees
WHERE department IS NULL
ORDER BY employee_id;
-- 4, 5

-- Semantically wrong: = NULL yields UNKNOWN so WHERE selects no rows.
SELECT employee_id
FROM demo_employees
WHERE department = NULL;
```

In `WHERE`, only rows whose condition evaluates to `TRUE` are kept; both `FALSE` and `UNKNOWN` are excluded.

## 3. `DISTINCT`: Multiple `NULL`s Collapse into One Representative

`DISTINCT` in `SELECT` removes **duplicate result rows** after evaluating the expressions in the select list. When detecting duplicates for this purpose, two `NULL` values in the same position are treated as **not distinct** from each other.

### 3.1. Single Column

```sql
SELECT DISTINCT department
FROM demo_employees
ORDER BY department NULLS LAST;
```

There are **4 result rows**: `HR`, `IT`, `Sales`, and **one** `NULL` row. Although the source table has two employees with unknown departments, `DISTINCT` does not return two identical `NULL` rows.

Do not interpret this as `NULL = NULL` having become `TRUE`. The two mechanisms have different semantics: `=` uses three-valued logic; `DISTINCT` uses a duplicate-detection rule to eliminate redundant rows.

### 3.2. Multiple Columns: Evaluates the Entire Tuple

```sql
SELECT DISTINCT department, bonus
FROM demo_employees;
```

There are **6 distinct combinations**:

| department | bonus | Source Rows |
|---|---:|---|
| Sales | 1000.00 | 1, 7 |
| Sales | `NULL` | 2 |
| HR | 800.00 | 3, 8 |
| `NULL` | 200.00 | 4 |
| `NULL` | `NULL` | 5 |
| IT | 900.00 | 6 |

Two rows are collapsed only if **all selected expressions** in corresponding positions are not distinct. For example, the two `(Sales, 1000)` rows produce one result row, whereas `(NULL, 200)` and `(NULL, NULL)` remain two distinct combinations because their `bonus` values differ.

If you add `employee_id` to `SELECT DISTINCT`, all 8 rows remain because every employee's identifier is distinct.

### 3.3. `DISTINCT` and `COUNT(DISTINCT ...)` Yield Different Results

The two queries below answer **two different questions**:

```sql
-- Department values that appear, including the unknown case.
SELECT DISTINCT department
FROM demo_employees;

-- Count the number of NON-NULL department values that appear.
SELECT COUNT(DISTINCT department) AS known_department_count
FROM demo_employees;
```

The first query returns **4 rows** because it includes one `NULL` representative. The second query returns **3** because `COUNT(expression)` ignores `NULL`; by the same rule, `COUNT(DISTINCT expression)` counts **non-`NULL`** values after deduplication.

Compare the counts:

```sql
SELECT
    COUNT(*) AS all_rows,
    COUNT(department) AS known_department_rows,
    COUNT(DISTINCT department) AS known_department_values,
    COUNT(bonus) AS known_bonus_rows,
    COUNT(DISTINCT bonus) AS known_bonus_values
FROM demo_employees;
```

| all_rows | known_department_rows | known_department_values | known_bonus_rows | known_bonus_values |
|---:|---:|---:|---:|---:|
| 8 | 6 | 3 | 6 | 4 |

When writing reports, distinguish "**how many known departments**" (`COUNT(DISTINCT department) = 3`) from "**how many distinct outcomes if unknown is treated as its own group**" (4). Do not substitute one for the other.

If you need to count groups including `NULL`, count the rows of a `SELECT DISTINCT` subquery:

```sql
SELECT COUNT(*) AS department_groups_including_null
FROM (
    SELECT DISTINCT department
    FROM demo_employees
) AS d;
-- 4
```

## 4. `GROUP BY`: `NULL` Grouping Keys Belong to the Same Group

`GROUP BY` groups rows whose grouping keys are **not distinct** before computing aggregate functions. If a column is used as a grouping key and has multiple `NULL` rows, those rows share one group rather than creating a separate group per `NULL`.

```sql
SELECT
    department,
    COUNT(*) AS employees,
    COUNT(bonus) AS employees_with_known_bonus,
    SUM(bonus) AS total_known_bonus
FROM demo_employees
GROUP BY department
ORDER BY department NULLS LAST;
```

| department | employees | employees_with_known_bonus | total_known_bonus |
|---|---:|---:|---:|
| HR | 2 | 2 | 1600.00 |
| IT | 1 | 1 | 900.00 |
| Sales | 3 | 2 | 2000.00 |
| `NULL` | 2 | 1 | 200.00 |

The `NULL` group contains two employees (IDs 4 and 5). `COUNT(*)` counts both; `COUNT(bonus)` counts only rows with a non-`NULL` bonus; `SUM(bonus)` skips `NULL` bonus values when summing.

**Important note on aggregates:** `SUM`/`AVG`/`MIN`/`MAX` ignore `NULL` when processing non-missing values; if no non-`NULL` values exist to aggregate, `SUM` and `AVG` return `NULL`, not `0` by default. Meanwhile, `COUNT(*)` counts rows and `COUNT(col)` counts non-`NULL` values.

### 4.1. Grouping by Multiple Columns

```sql
SELECT department, bonus, COUNT(*) AS employees
FROM demo_employees
GROUP BY department, bonus;
```

The query produces **6 groups**, matching the 6 combinations in the `SELECT DISTINCT department, bonus` example. When grouping by multiple columns, every corresponding position is compared under grouping rules. Thus:

- `(Sales, 1000)` has 2 rows.
- `(Sales, NULL)` has 1 row.
- `(HR, 800)` has 2 rows.
- `(NULL, 200)` and `(NULL, NULL)` are **two distinct groups**.
- `(IT, 900)` has 1 row.

`GROUP BY` groups rows for aggregation; `DISTINCT` merely drops duplicate result rows. They can produce the same number of groups/distinct values in simple cases, yet they are not completely interchangeable syntax.

### 4.2. Filtering `NULL` Groups

Use `IS NULL` in `WHERE` if you only want to aggregate rows with unknown departments:

```sql
SELECT COUNT(*) AS unknown_department_employees
FROM demo_employees
WHERE department IS NULL;
-- 2
```

Or keep all groups and filter groups after aggregation:

```sql
SELECT department, COUNT(*) AS employees
FROM demo_employees
GROUP BY department
HAVING COUNT(*) >= 2
ORDER BY department NULLS LAST;
```

The result includes `HR`, `Sales`, and the `NULL` group because each has at least 2 employees. `HAVING` applies to groups; `WHERE` filters rows **before** grouping.

### 4.3. `COALESCE` for Labeling, and How It Can Conflate Data

`COALESCE(department, 'Undetermined')` returns a fallback label when `department` is `NULL`:

```sql
SELECT
    COALESCE(department, 'Undetermined') AS department_label,
    COUNT(*) AS employees
FROM demo_employees
GROUP BY COALESCE(department, 'Undetermined')
ORDER BY department_label;
```

This is convenient for report display. However, if the source table actually has a department named **"Undetermined"**, rows belonging to that department get merged with `NULL` rows. To preserve exact semantics, **group by the raw column** and apply the label only in the result:

```sql
SELECT
    COALESCE(department, 'Undetermined') AS department_label,
    COUNT(*) AS employees
FROM demo_employees
GROUP BY department
ORDER BY department NULLS LAST;
```

Even then, two distinct groups can display the same label if real data contains the fallback string. When the UI or API needs to tell them apart, return an extra `department IS NULL` flag or preserve the raw value.

### 4.4. Advanced Case: `ROLLUP` Subtotal Rows Also Display `NULL`

In a query with `ROLLUP`, a `NULL` cell in the grouping column can have two causes: missing data in source rows, or a summary row without that grouping key. PostgreSQL supports `GROUPING(...)` to tell them apart:

```sql
SELECT
    department,
    GROUPING(department) AS is_grand_total,
    COUNT(*) AS employees
FROM demo_employees
GROUP BY ROLLUP (department)
ORDER BY GROUPING(department), department NULLS LAST;
```

On the sample table, there will be **one `department IS NULL` group row from real data** (`is_grand_total = 0`, 2 employees) and **one grand total row across all employees** (`is_grand_total = 1`, 8 employees). Never assume every `NULL` cell from `ROLLUP` represents missing data.

## 5. `ORDER BY`: Whether `NULL` Comes First or Last Depends on the DBMS

`ORDER BY` determines output ordering; `NULL` can still appear in the sorted column. **SQL does not guarantee the same default position for `NULL` across all DBMSs.** In particular, never assume "`ASC` always pushes `NULL` to the end".

PostgreSQL example:

```sql
-- NULLs last, non-NULL bonuses ascending.
SELECT employee_id, bonus
FROM demo_employees
ORDER BY bonus ASC NULLS LAST, employee_id ASC;

-- NULLs first, non-NULL bonuses descending.
SELECT employee_id, bonus
FROM demo_employees
ORDER BY bonus DESC NULLS FIRST, employee_id ASC;
```

The first query yields `employee_id` ordered by `bonus`: **4, 3, 8, 6, 1, 7, 2, 5**. Equal bonus values are ordered further by `employee_id`, guaranteeing deterministic ordering in this case.

### 5.1. Common Defaults Across DBMSs

| DBMS | Default `ORDER BY col ASC` | Default `ORDER BY col DESC` | `NULLS FIRST/LAST` in `ORDER BY` |
|---|---|---|---|
| PostgreSQL | `NULL` last | `NULL` first | Supported |
| Oracle Database | `NULL` last | `NULL` first | Supported |
| MySQL | `NULL` first | `NULL` last | Does not use PostgreSQL syntax directly; typically uses sort expressions |
| SQL Server | `NULL` first | `NULL` last | Typically uses a `CASE` expression to specify placement |
| SQLite | `NULL` first | `NULL` last | Supports `NULLS FIRST/LAST` since version 3.30.0 |

The entries in the table reflect **common default behavior**, while syntax support must be verified per version. If a query runs across multiple DBMSs, make sort intent explicit rather than relying on defaults.

### 5.2. Portable Approach to Sorting `NULL` Last

You can build a sort key using a `CASE` expression:

```sql
SELECT employee_id, bonus
FROM demo_employees
ORDER BY
    CASE WHEN bonus IS NULL THEN 1 ELSE 0 END ASC,
    bonus ASC,
    employee_id ASC;
```

The first expression returns `0` for known bonuses and `1` for `NULL`, so all known values appear first; the second part sorts the numeric bonuses; the third breaks ties. This is more portable than DBMS-specific syntax, though you should evaluate its performance and index usage.

Using `COALESCE(bonus, -1)` to force `NULL` first can break if a negative bonus `-1` actually exists or if the value domain changes. Using `CASE WHEN ... IS NULL` states intent clearly without sentinel values.

### 5.3. Why Is a Secondary Tie-Breaker Key Needed?

If two employees both have `bonus = 1000`, `ORDER BY bonus` alone does not specify which employee comes first. Similarly, rows with `bonus IS NULL` tie under the sort key. When paginating with `LIMIT/OFFSET`, unstable ordering can cause duplicate or skipped records across pages. Adding a unique key such as `employee_id` makes ordering predictable for a given data snapshot.

Moreover, **without `ORDER BY`, row order in SQL is never guaranteed**, even if a table has a primary key or test output happens to look ordered.

## 6. `UNIQUE` Constraint: Do Not Confuse with `SELECT DISTINCT`

`UNIQUE` is a rule **preventing storage of keys considered duplicates**, unlike `SELECT DISTINCT` which **deduplicates query output**. DBMSs differ in how they treat `NULL` in unique keys.

### 6.1. PostgreSQL Defaults to Allowing Multiple `NULL`s in a `UNIQUE` Column

```sql
CREATE TEMP TABLE demo_contacts (
    contact_id INTEGER PRIMARY KEY,
    email VARCHAR(255) UNIQUE
);

-- PostgreSQL: valid, because both emails are NULL.
INSERT INTO demo_contacts (contact_id, email)
VALUES
    (1, NULL),
    (2, NULL),
    (3, 'anna@example.test');
```

If you subsequently run:

```sql
-- PostgreSQL: rejected due to duplicate non-NULL email.
INSERT INTO demo_contacts (contact_id, email)
VALUES (4, 'anna@example.test');
```

The final statement raises a `UNIQUE` violation. Under PostgreSQL's default, multiple rows missing an email are accepted, whereas two **known and identical** emails are not. This behavior is also standard in MySQL and SQLite, but **does not apply in the same way to SQL Server's default UNIQUE constraint**.

**Business meaning:** if email is optional yet each provided email may belong to at most one contact, the "multiple `NULL`s; known values unique" rule is usually appropriate.

### 6.2. `NOT NULL` and `UNIQUE` Answer Different Questions

- `NOT NULL`: every record **must have** a value for the column.
- `UNIQUE`: keys considered duplicates **cannot coexist**.
- `NOT NULL UNIQUE`: the value is both **mandatory** and **unique**.

```sql
CREATE TABLE user_accounts (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(60) NOT NULL UNIQUE,
    email VARCHAR(255)
);
```

Here, every account must have a `username` and no two accounts may share one; `email` is allowed to be missing because `NOT NULL` is not required, and the example adds no uniqueness rule for email yet.

If business logic requires email to be mandatory as well, add `NOT NULL` and pick the appropriate `UNIQUE` constraint. You cannot use `UNIQUE` alone in place of `NOT NULL` on systems that allow multiple `NULL`s.

### 6.3. PostgreSQL 15+: `UNIQUE NULLS NOT DISTINCT`

Starting in version 15, PostgreSQL allows treating `NULL`s as **not distinct** during uniqueness checks:

```sql
-- PostgreSQL 15 and later syntax.
CREATE TABLE demo_registry (
    registry_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_code TEXT,
    CONSTRAINT uq_registry_external_code
        UNIQUE NULLS NOT DISTINCT (external_code)
);
```

With this definition, one row with `external_code IS NULL` may exist, yet a **second row with `external_code IS NULL` violates the constraint**, just like two identical non-`NULL` values. The same policy can be applied to `UNIQUE` indexes when designing accordingly.

The "at most one unknown value in the whole table" policy is not always sensible. If many records do not yet have an assigned code, the default multiple-`NULL` behavior may reflect the business better; if the code is **always mandatory**, `NOT NULL UNIQUE` expresses the requirement even more clearly.

### 6.4. Composite `UNIQUE` Keys Containing `NULL`

Consider external reference codes partitioned by `tenant`:

```sql
CREATE TEMP TABLE demo_external_refs (
    record_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    external_ref TEXT,
    CONSTRAINT uq_tenant_external_ref
        UNIQUE (tenant_id, external_ref)
);

-- PostgreSQL default: both rows are accepted.
INSERT INTO demo_external_refs (record_id, tenant_id, external_ref)
VALUES
    (1, 10, NULL),
    (2, 10, NULL),
    (3, 10, 'EXT-001'),
    (4, 20, 'EXT-001');
```

The two `(tenant_id = 10, external_ref = NULL)` rows are accepted under PostgreSQL's default `UNIQUE` rule. `(10, 'EXT-001')` and `(20, 'EXT-001')` do not conflict either because `tenant_id` differs. However, inserting another `(10, 'EXT-001')` row violates `UNIQUE (tenant_id, external_ref)`.

If business rules require **at most one undetermined code per tenant**, PostgreSQL 15+ allows declaring:

```sql
CREATE TABLE strict_external_refs (
    record_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    external_ref TEXT,
    CONSTRAINT uq_strict_tenant_external_ref
        UNIQUE NULLS NOT DISTINCT (tenant_id, external_ref)
);
```

Then `(10, NULL)` can appear only once, while `(20, NULL)` can still appear once because the key combination differs. **Do not extrapolate PostgreSQL's composite-key `NULL` rules to Oracle or SQL Server**, as those products differ substantially.

### 6.5. `UNIQUE` Behavior by DBMS

| DBMS | Single-Column `UNIQUE` Allows Multiple `NULL`s? | Notes |
|---|---|---|
| PostgreSQL (default) | Yes | PostgreSQL 15+ adds `NULLS NOT DISTINCT` to change behavior |
| MySQL | Yes | Multiple `NULL` values are allowed in `UNIQUE` indexes, including composite keys |
| SQLite | Yes | `NULL`s are treated as distinct when enforcing `UNIQUE` |
| Oracle Database | Yes | Composite keys with `NULL` elements have specific rules: identical non-`NULL` key parts can conflict |
| SQL Server | Typically no | Single-column `UNIQUE` constraints usually allow only one `NULL`; a **filtered unique index** can be used to allow multiple `NULL`s |

For example, in SQL Server, if email is optional yet known emails must be unique, you can use a filtered index instead of a full-column `UNIQUE` constraint:

```sql
-- SQL Server syntax; table dbo.contacts must exist
-- and have no other UNIQUE constraint forbidding multiple NULLs on email.
CREATE UNIQUE INDEX ux_contacts_email_when_present
ON dbo.contacts (email)
WHERE email IS NOT NULL;
```

This index enforces uniqueness for rows with a known email. Rows with `email IS NULL` fall outside the filtered index, so multiple such rows are allowed. Across other DBMSs, conditional index syntax and support vary.

**Uniqueness constraints are also affected by string comparison rules:** collation, case sensitivity, whitespace, and data normalization determine whether `'Alice@example.test'` and `'alice@example.test'` count as duplicates. This is an additional consideration beyond `NULL`.

## 7. Comparing All Four Operations Side by Side

Using `demo_employees`, consider a `department` column containing `Sales`, `HR`, `IT`, and `NULL` with duplicates:

| Statement | Actual Question | Behavior with `NULL` |
|---|---|---|
| `SELECT DISTINCT department` | Which department values appear in the output? | Displays only **one** `NULL` representative |
| `SELECT COUNT(DISTINCT department)` | How many **known** department values exist? | Ignores `NULL`, result is **3** |
| `GROUP BY department` | How many employees are in each department? | Forms **one `NULL` group** containing 2 employees |
| `ORDER BY department` | How are results ordered by department? | `NULL` placement depends on DBMS or explicit specification |
| `UNIQUE (department)` | Can multiple employees share a department? | Storage rule forbidding duplicate known values; usually **inappropriate** for a department shared by many employees |
| `UNIQUE (email)` | Can two contacts share the same email? | Non-`NULL` emails are checked for duplicates; whether multiple `NULL`s are allowed depends on DBMS/policy |

In particular, **do not add `UNIQUE` to mimic `SELECT DISTINCT`**. An employee table must allow multiple employees in the same department; a unique constraint on `department` would block valid data, whereas `DISTINCT` simply returns a deduplicated department list in a query.

## 8. Common Reporting and Design Scenarios

### 8.1. Reporting "Unknown Department"

If a report needs to display the missing-data group too, keep `NULL` during grouping and attach a display label:

```sql
SELECT
    department,
    CASE
        WHEN department IS NULL THEN 'Undetermined'
        ELSE department
    END AS department_label,
    COUNT(*) AS employees
FROM demo_employees
GROUP BY department
ORDER BY
    CASE WHEN department IS NULL THEN 1 ELSE 0 END,
    department;
```

Keeping both the raw column and the label lets the application know which group is truly `NULL`.

### 8.2. Measuring Missing-Data Rates

Sometimes what matters is not only whether a `NULL` group exists, but also the missing-data percentage:

```sql
SELECT
    COUNT(*) AS total_employees,
    COUNT(*) - COUNT(department) AS unknown_department_count,
    100.0 * (COUNT(*) - COUNT(department))
        / NULLIF(COUNT(*), 0) AS unknown_department_percentage
FROM demo_employees;
```

The sample table has **2/8 = 25%** of employees without an assigned department. `NULLIF(COUNT(*), 0)` avoids division by zero when the table has zero rows. This expression is well suited for data quality metrics, rather than silently replacing `NULL` with a fake department.

### 8.3. Translating Business Requirements into Constraints

For an email field, clarify each case:

- **Mandatory and unique:** `email NOT NULL UNIQUE`.
- **Optional, provided emails must be unique:** use default `UNIQUE` on PostgreSQL/MySQL/SQLite; use an appropriate filtered unique index on SQL Server.
- **Optional, at most one missing row allowed:** consider `UNIQUE NULLS NOT DISTINCT` on PostgreSQL 15+, if that requirement truly makes sense.
- **Emails may repeat because accounts share a contact address:** do not declare `UNIQUE` just because emails are often identifiers; understand the business domain first.

Before adding `UNIQUE` to an existing table with data, check for existing duplicates and verify `NULL` behavior on your exact DBMS. If violating values exist, adding the constraint/index will fail or data must be cleaned up first.

## 9. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| `WHERE col = NULL` | Comparison returns `UNKNOWN`, fails to filter missing values | `WHERE col IS NULL` |
| Thinking `DISTINCT` returns one row per `NULL` | `DISTINCT` collapses corresponding `NULL`s during deduplication | Treat `NULL` as one representative in the distinct result set |
| Treating `COUNT(DISTINCT col)` as the row count of `SELECT DISTINCT col` | `COUNT(DISTINCT col)` skips `NULL` | Decide whether the missing-data group should be counted |
| Thinking `GROUP BY` splits `NULL` rows individually | `NULL` grouping keys are grouped together | Use `COUNT(*)` and `COUNT(col)` to measure total rows vs. known values |
| Assuming `ORDER BY ASC` puts `NULL` last on all DBMSs | Defaults differ across engines | Specify `NULLS FIRST/LAST` if supported, or use `CASE` |
| Sorting only by a column with ties | Order among tied rows is not fixed | Add a unique tie-breaker key when stable order is needed |
| Thinking `UNIQUE` implies `NOT NULL` | Many DBMSs permit multiple `NULL`s in a unique key | Declare `NOT NULL` when a value is required |
| Thinking `UNIQUE` allows multiple `NULL`s in every DBMS | SQL Server behaves differently | Pick constraints/indexes per product and version |
| Grouping via `COALESCE` with a label that could appear in real data | Can merge two distinct categories | Group by raw values; generate labels only for display |
| Habitually storing `0` or `''` instead of `NULL` | Sentinel values can carry different meaning and skew stats | Define missing-data semantics and pick the right representation |

## 10. Self-Practice Exercises with Explained Answers

**Exercise 1.** Using `demo_employees`, how many rows or values do the two statements below return?

```sql
SELECT DISTINCT bonus FROM demo_employees;

SELECT COUNT(DISTINCT bonus) FROM demo_employees;
```

**Answer:** the first query returns **5 rows** (`200`, `800`, `900`, `1000`, and one `NULL`); the second returns **4** because `COUNT(DISTINCT bonus)` does not count `NULL`.

**Exercise 2.** Why does `GROUP BY department` produce only one result row for `department IS NULL`, even though two employees have unknown departments?

**Answer:** `GROUP BY` groups rows using a not-distinct rule on grouping keys, so two `NULL`s belong to the same group. This does not make the comparison `NULL = NULL` evaluate to `TRUE`.

**Exercise 3.** Sort employees by bonus descending, with `NULL`s last and employees with equal bonuses ordered by ID ascending, without relying on DBMS defaults.

**Answer:**

```sql
SELECT employee_id, bonus
FROM demo_employees
ORDER BY
    CASE WHEN bonus IS NULL THEN 1 ELSE 0 END,
    bonus DESC,
    employee_id ASC;
```

**Exercise 4.** Under PostgreSQL defaults, why does `demo_contacts` accept both `(1, NULL)` and `(2, NULL)` in the `email UNIQUE` column?

**Answer:** under a default `UNIQUE` constraint, `NULL` values are considered distinct when checking for uniqueness violations. `UNIQUE` does not require email to be present. If email is mandatory, declare `NOT NULL`; if `NULL` should be treated as duplicate, PostgreSQL 15+ provides `UNIQUE NULLS NOT DISTINCT`.

**Exercise 5.** Can you rely on `ORDER BY department ASC` to always show employees with unknown departments at the bottom in both PostgreSQL and SQL Server?

**Answer:** no. PostgreSQL defaults to putting `NULL` last when sorting ascending; SQL Server defaults to putting `NULL` first. Use `NULLS LAST` when supported by the DBMS, or use a `CASE WHEN department IS NULL THEN 1 ELSE 0 END` sort key to make the intent explicit.

## Conclusion

`NULL` signals a missing or undetermined value and must be interpreted by **operation context**: `DISTINCT` displays one `NULL` representative, `GROUP BY` groups `NULL`s together, `ORDER BY` placement depends on the DBMS, and `UNIQUE` duplicate policies for `NULL` differ across engines.

When designing queries, state clearly whether you want to **keep, exclude, count, group, or sort** records with `NULL`. When designing tables, combine `NULL`/`NOT NULL` and `UNIQUE` to match business rules and verify behavior on your target DBMS. That way, reports do not miss incomplete data and constraints do not accidentally reject valid records.
