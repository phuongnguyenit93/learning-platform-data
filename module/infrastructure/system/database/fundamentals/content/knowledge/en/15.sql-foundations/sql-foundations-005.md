# SELECT, FROM, and WHERE: Choosing Data to Read

A course management application stores student details in a database. Staff need to answer questions such as:

- “Show me the **names and cities** of all students.”
- “Which students are **active and aged 21 or older**?”
- “Which students live in **Hà Nội or Huế**?”
- “Who **has not provided a city yet**?”
- “Get students enrolled in **course SQL101**, without exposing all personal details.”

The three foundational clauses of an SQL statement that answer most of these requests are:

- **`SELECT`:** chooses which information appears in the result.
- **`FROM`:** specifies which table or data source to read from.
- **`WHERE`:** keeps only rows satisfying a condition.

This forms the bedrock for learning SQL querying, table joins, aggregation, indexing, pagination, and access control. This lesson belongs to the **SQL Foundations** chapter of the **DATABASE_FUNDAMENTALS** module and focuses on **selecting data to read**—do not confuse read queries with data-modifying statements such as `INSERT`, `UPDATE`, or `DELETE`.

After this lesson, you will be able to:

1. Write accurate `SELECT ... FROM ... WHERE ...` queries from business questions.
2. Choose specific columns to read instead of blindly using `SELECT *`.
3. Use comparison operators, `AND`, `OR`, `NOT`, `IN`, `BETWEEN`, `LIKE`, and `IS NULL` with accurate semantics.
4. Distinguish **row filtering**, **column selection**, **deduplication**, and **result sorting**.
5. Understand the **logical** processing order of a query and why column aliases generally cannot be used directly in `WHERE`.
6. Write parameterized queries, avoid reading unnecessary data, and recognize common mistakes when translating requirements into SQL.

## 1. Basic Shape of a Query

Common structure:

```sql
SELECT column_1, column_2
FROM table_name
WHERE condition;
```

Read it as:

> **From** table `table_name`, **keep rows** satisfying `condition`, then **display columns** `column_1` and `column_2`.

Example:

```sql
SELECT full_name, city
FROM students
WHERE is_active = TRUE;
```

Meaning: find active students and return their **full names** and **cities**.

| Component | Role | Required in a Single-Table Example? |
| --- | --- | --- |
| `SELECT full_name, city` | Chooses columns/expressions in the result. | `SELECT` is the core component; the column list can contain expressions. |
| `FROM students` | Names the data source. | Usually present when reading tables; some DBMSs allow `SELECT` of constants without `FROM`. |
| `WHERE is_active = TRUE` | Filters rows by condition. | **No**: omitting `WHERE` means no row-filtering condition from this clause is applied. |
| `;` | SQL statement terminator in tools/scripts. | Often recommended to separate statements; some APIs do not require it. |

**Note:** Writing order is `SELECT → FROM → WHERE`, whereas when **reasoning logically about the result**, we read source from `FROM`, filter from `WHERE`, and column list from `SELECT`. The database optimizer may choose a different physical execution plan.

## 2. Sample Data Used Throughout

This lesson uses **PostgreSQL** to illustrate syntax. Core concepts apply broadly across SQL, though certain data types, functions, and syntax vary among DBMSs.

Suppose the `students` table contains:

| student_id | full_name | city | age | is_active |
| ---: | --- | --- | ---: | --- |
| 1 | An | Hà Nội | 20 | true |
| 2 | Bình | Đà Nẵng | 22 | true |
| 3 | Chi | Hà Nội | 20 | false |
| 4 | Dung | Huế | 25 | true |
| 5 | Hà | Hà Nội | 22 | true |
| 6 | Lan | Huế | 20 | false |
| 7 | Mai | `NULL` | 21 | true |

In this example:

- `student_id` is a unique identifier; never substitute names when identifying students.
- `city` can be `NULL`, meaning **no city value is present yet**.
- `age` is an integer for convenient illustration of comparison conditions; real systems usually store **date of birth** rather than precomputed age because age changes over time.
- `is_active` is a Boolean value and does not allow `NULL` in this sample schema.
- `registered_at` (not shown in the summary table) represents **account registration timestamp**.

### 2.1. Creating the PostgreSQL Table

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    city VARCHAR(100),
    age SMALLINT NOT NULL CHECK (age >= 0),
    is_active BOOLEAN NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL
);
```

### 2.2. Loading Sample Data

```sql
INSERT INTO students
    (student_id, full_name, city, age, is_active, registered_at)
VALUES
    (1, 'An',   'Hà Nội',   20, TRUE,  '2026-01-08 09:15:00+07:00'),
    (2, 'Bình', 'Đà Nẵng',  22, TRUE,  '2026-01-09 10:05:00+07:00'),
    (3, 'Chi',  'Hà Nội',   20, FALSE, '2026-01-10 08:00:00+07:00'),
    (4, 'Dung', 'Huế',      25, TRUE,  '2026-01-11 16:30:00+07:00'),
    (5, 'Hà',   'Hà Nội',   22, TRUE,  '2026-01-12 12:20:00+07:00'),
    (6, 'Lan',  'Huế',      20, FALSE, '2026-01-13 13:45:00+07:00'),
    (7, 'Mai',  NULL,       21, TRUE,  '2026-01-15 00:00:00+07:00');
```

**Important:** `NULL` in the last row is not enclosed in quotes. `'NULL'` is a **text string**, not the SQL marker for a missing value.

Examples below are evaluated against these exact **seven rows**. If you run arbitrary extra `INSERT` or `UPDATE` commands, actual row counts will differ.

## 3. `FROM`: Specifying Where Data Is Read From

The `FROM` clause names the input data source for the query. That source can be:

- A base table, such as `students`.
- A **view** already defined in the DBMS.
- A subquery returning a tabular result set.
- Multiple tables linked via `JOIN` or another combination form.
- Table sources supported by the DBMS such as CTEs or table-returning functions.

Starting with a simple example:

```sql
SELECT student_id, full_name
FROM students;
```

The query reads from `students` and takes two columns. Without `WHERE`, **no row-filtering condition** is applied at this query level: all seven students belong to the result.

### 3.1. Aliasing the Data Source

```sql
SELECT s.student_id, s.full_name
FROM students AS s;
```

`s` is a **table alias**. It keeps queries concise and unambiguous, especially when multiple tables share column names like `id` or `name`.

In PostgreSQL, once a table is given an alias at a query level, prefixed column references in that scope generally must use **that alias**, e.g., `s.full_name` instead of continuing to write `students.full_name`.

### 3.2. An Alias Does Not Create a New Table

The clause:

```sql
FROM students AS s
```

does not rename the table, copy data, or alter the schema. It merely assigns a temporary name to **the data source within the current query**.

### 3.3. Avoid Confusing Table Names with the Actual Input Data

A query can run successfully yet read the **wrong table**—for example `student_accounts` instead of `students`—if both share similar column names. So the first step when writing SQL is determining:

1. What entity does each row in the source table represent?
2. Does the data include drafts, soft-deleted records, or historical entries?
3. Is the querying user permitted to read that entire row set?
4. Do other tables need to be linked to answer the question?

`FROM` is not merely syntax; it is a decision about the **source of truth** for the answer.

## 4. `SELECT`: Choosing Which Columns to Display

The `SELECT` clause determines which **columns or expressions** appear in the output.

```sql
SELECT student_id, full_name, city
FROM students;
```

The result has seven rows and three columns. Data for `age`, `is_active`, and `registered_at` still exists in the table; it is simply omitted from this query's output.

### 4.1. Explicit Column Lists

In applications, usually list the exact columns you need to read:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE;
```

Advantages:

- Readers know exactly what data the result contains.
- Reduces unnecessary data transmitted over the connection.
- Reduces risk of accidentally returning sensitive information if columns are added to the table later.
- Keeps the contract between backend and application more stable across schema changes.

### 4.2. What Is `SELECT *`?

```sql
SELECT *
FROM students;
```

`*` requests **all columns** of the source according to the SQL implementation. It is handy when **exploring a table in a safe environment**, but is a poor default for production APIs.

If `private_note` or `internal_flag` is added to the table, a `SELECT *` query can start returning new columns the developer never intended. Moreover, reading large text columns increases I/O and network payload.

**`SELECT *` does not mean “just fetch all students”.** It refers to **columns**; whether all rows are kept depends on clauses like `WHERE`.

### 4.3. `SELECT` Does Not Alter Values Stored in the Table

```sql
SELECT full_name, age + 1 AS age_next_year
FROM students;
```

The expression `age + 1` is computed in **the query result**, without updating the table's `age` column. Nor is this the standard way to compute “age on this date next year” in all cases; it merely illustrates an **arithmetic expression** in a `SELECT` list.

## 5. Column Aliases with `AS` and Computed Expressions

`AS` in a `SELECT` list is commonly used to assign **display names for result columns**.

```sql
SELECT
    student_id AS id,
    full_name AS student_name,
    age AS student_age
FROM students;
```

The `students` table does not have its column names altered. Only **the query output** carries the labels `id`, `student_name`, and `student_age`.

### 5.1. Expressions in `SELECT`

You can perform calculations:

```sql
SELECT
    student_id,
    full_name,
    age,
    age + 1 AS age_plus_one,
    age >= 21 AS is_at_least_21
FROM students;
```

For student An, `age_plus_one = 21` and `is_at_least_21 = FALSE`. For Bình, the corresponding values are `23` and `TRUE`.

### 5.2. Branching Output Values with `CASE`

```sql
SELECT
    student_id,
    full_name,
    CASE
        WHEN age >= 21 THEN '21+'
        ELSE 'Dưới 21'
    END AS age_group
FROM students;
```

`CASE` produces **a result expression** based on conditions. It does not modify data and is not equivalent to `WHERE`: `CASE` can still return **one row per student**, whereas `WHERE` removes rows.

### 5.3. Expressions Must Have Valid Data Types

`age + 1` makes sense because `age` is numeric. Do not write `city + 1` expecting the DBMS to invent a new city string.

Automatic type-conversion rules vary among DBMSs. For date/time, currency, or identifier columns, use proper data types to avoid flawed comparisons and calculations.

## 6. `WHERE`: Keeping Only Rows Satisfying a Predicate

The `WHERE` clause takes a condition (*predicate*) and keeps only rows for which the condition evaluates to **`TRUE`** in SQL.

Example:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city = 'Hà Nội';
```

Result:

| student_id | full_name | city |
| ---: | --- | --- |
| 1 | An | Hà Nội |
| 3 | Chi | Hà Nội |
| 5 | Hà | Hà Nội |

Students Bình, Dung, and Lan are not in Hà Nội. Mai has `city = NULL` and is therefore **not** kept by `= 'Hà Nội'`.

### 6.1. Filtering by Number

```sql
SELECT student_id, full_name, age
FROM students
WHERE age >= 21;
```

The result includes **Bình (22)**, **Dung (25)**, **Hà (22)**, and **Mai (21)** — **4 rows** total.

### 6.2. Filtering by Boolean

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE;
```

The result is **An, Bình, Dung, Hà, Mai** — **5 rows**.

In PostgreSQL, a Boolean column can be used directly:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active;
```

However, Boolean syntax and representation vary across DBMSs. For clarity of comparison, subsequent examples continue to use `= TRUE`.

### 6.3. What Happens Without `WHERE`?

```sql
SELECT student_id, full_name
FROM students;
```

The query does not filter by city, age, or status, so it returns all seven students—assuming access permissions and DBMS-layer security controls do not restrict which rows the user can read.

**Warning:** When working with real data, omitting `WHERE` can cause an application to read huge volumes of data. For `UPDATE` or `DELETE`, omitting `WHERE` can affect many rows; however, those are **different data-modifying commands**, not the behavior of `SELECT`.

## 7. Common Comparison Operators in `WHERE`

| Operator | Meaning | Example |
| --- | --- | --- |
| `=` | Equal. | `age = 20` |
| `<>` | Not equal. | `city <> 'Huế'` |
| `!=` | Not equal in some DBMSs, including PostgreSQL. | `age != 20` |
| `<` | Less than. | `age < 21` |
| `<=` | Less than or equal. | `age <= 21` |
| `>` | Greater than. | `age > 21` |
| `>=` | Greater than or equal. | `age >= 21` |

Prefer `<>` when portable standard-SQL “not equal” syntax is desired; `!=` may be supported, though not universally compatible everywhere.

### 7.1. Numbers Must Be Compared as Numbers

```sql
SELECT student_id, full_name
FROM students
WHERE age = 20;
```

In the sample data, this returns **An, Chi, Lan**. Do not rely on the DBMS implicitly coercing string `'20'` into a number: implicit conversions vary and cause subtle errors.

### 7.2. Strings Use Single Quotes

```sql
WHERE city = 'Huế'
```

`'Huế'` is a **string value**. In SQL, double quotes normally relate to **identifiers** (table/column names with case sensitivity or special characters); do not casually swap single quotes for double quotes.

### 7.3. String Comparisons Depend on Collation Rules

Whether `'Hà Nội'` and `'hà nội'` are considered equal can depend on **collation**, data type, and the DBMS. Case-insensitive search must be an **explicitly defined requirement**, not an assumption that every system behaves alike.

## 8. Combining Conditions with `AND`, `OR`, and `NOT`

Many business queries evaluate more than one condition.

### 8.1. `AND`: All Conditions Must Be True

“Active **and** at least 21 years old”:

```sql
SELECT student_id, full_name, age
FROM students
WHERE is_active = TRUE
  AND age >= 21;
```

The result includes **Bình (2)**, **Dung (4)**, **Hà (5)**, and **Mai (7)**.

### 8.2. `OR`: At Least One Condition Is True

“In Hà Nội **or** Huế”:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city = 'Hà Nội'
   OR city = 'Huế';
```

The result includes **An, Chi, Dung, Hà, Lan** — **5 rows** total.

### 8.3. `NOT`: Negating a Condition

“Not in Huế”:

```sql
SELECT student_id, full_name, city
FROM students
WHERE NOT (city = 'Huế');
```

The result is **An, Bình, Chi, Hà** — **4 rows**, **excluding** Mai because Mai's `city` is `NULL` and negating `UNKNOWN` remains `UNKNOWN`, not `TRUE`.

### 8.4. Use Parentheses Because `AND` and `OR` Have Different Precedence

The following two queries are **not equivalent**:

```sql
-- A: active AND (in Hà Nội OR Huế).
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND (city = 'Hà Nội' OR city = 'Huế');
```

Result A: **An, Dung, Hà**.

```sql
-- B: (active AND in Hà Nội) OR in Huế.
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND city = 'Hà Nội'
   OR city = 'Huế';
```

Result B: **An, Dung, Hà, Lan**. Lan is inactive yet kept because the branch `OR city = 'Huế'` is true.

In SQL, `AND` is generally evaluated with higher precedence than `OR`. **Use parentheses** so expressions mirror the business question and avoid ambiguity during maintenance.

## 9. `IN`: Comparing Against a List of Values

When selecting rows whose value lies in a set:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city IN ('Hà Nội', 'Huế');
```

For this example, the result matches:

```sql
WHERE city = 'Hà Nội' OR city = 'Huế'
```

— consisting of **An, Chi, Dung, Hà, Lan**.

### 9.1. `IN` Does Not Create Duplicate Rows Because of Repeated List Values

```sql
WHERE city IN ('Huế', 'Huế')
```

does not cause a student in Huế to appear twice. `IN` tests **whether a row matches**, without multiplying rows by the list's length.

### 9.2. `NOT IN` and `NULL`

Take special care:

```sql
WHERE city NOT IN ('Hà Nội', 'Huế')
```

The result contains only **Bình in Đà Nẵng**; Mai with `city = NULL` does not satisfy the condition.

Even more dangerously, an expression such as:

```sql
WHERE student_id NOT IN (1, NULL)
```

**does not select `student_id`s different from 1** the way beginners often expect. For `student_id` other than 1, comparing against `NULL` makes `NOT IN` evaluate to `UNKNOWN`. Because `WHERE` drops `UNKNOWN`, the query returns zero rows on the sample dataset.

In subqueries, if the right-hand set of `NOT IN` can contain `NULL`, you should usually consider `NOT EXISTS` or explicitly filter `NULL` per business semantics.

### 9.3. Large Lists Should Be Passed via Parameters

Do not manually concatenate SQL strings like `IN ('...')` from free-form inputs. Drivers provide parameter-binding mechanisms; PostgreSQL also has array types and `= ANY(...)`. Choose list-passing approaches according to the DBMS and data-access library.

## 10. `BETWEEN` and Range Conditions

Syntax:

```sql
WHERE age BETWEEN 20 AND 22
```

is nearly equivalent to:

```sql
WHERE age >= 20 AND age <= 22
```

**`BETWEEN` is inclusive of both endpoints.**

With the sample data, students aged 20, 21, or 22 are **An, Bình, Chi, Hà, Lan, Mai** — **6 people**. Dung, age 25, does not satisfy it.

### 10.1. Closed vs. Half-Open Ranges

| Condition | Meaning |
| --- | --- |
| `age BETWEEN 20 AND 22` | Age from 20 to 22, **inclusive of both 20 and 22**. |
| `age >= 20 AND age < 22` | Age from 20 up to **before 22**. |
| `age > 20 AND age <= 22` | Greater than 20 and not greater than 22. |
| `age > 22` | Accepts only numbers greater than 22. |

Avoid using `BETWEEN` out of habit when business rules require **excluding the upper endpoint**.

### 10.2. Be Careful When Filtering Date/Time Values

With timestamps, the condition:

```sql
WHERE registered_at BETWEEN
      TIMESTAMPTZ '2026-01-15 00:00:00+07:00'
  AND TIMESTAMPTZ '2026-01-15 23:59:59+07:00'
```

can **miss** events after `23:59:59` yet before midnight, because timestamps can contain fractional seconds.

When wanting the entirety of **one local calendar day**, prefer a **half-open** range:

```sql
WHERE registered_at >=
      TIMESTAMPTZ '2026-01-15 00:00:00+07:00'
  AND registered_at <
      TIMESTAMPTZ '2026-01-16 00:00:00+07:00'
```

Sample data has **Mai (7)** right at the start of Jan 15 so she is included. Both bounds have offset `+07:00`, matching the Vietnam example. For regions observing Daylight Saving Time, determine **both day boundaries in that region's time zone**, rather than simply adding 24 hours to an instant.

## 11. `LIKE`: Matching Character Patterns

`LIKE` compares strings against a **pattern**. Two important wildcards are:

- `%`: matches **zero or more characters**.
- `_`: matches **exactly one character**.

Example:

```sql
-- Name starting with letter A.
SELECT student_id, full_name
FROM students
WHERE full_name LIKE 'A%';
```

On sample data in PostgreSQL under typical matching rules, the result is **An**.

```sql
-- Name with exactly three characters per DBMS/collation matching rules.
SELECT student_id, full_name
FROM students
WHERE full_name LIKE '___';
```

In the example, is it **Bình? No**: “Bình” has four letters under ordinary counting, and “Dung” also has four. Pattern `'___'` matches three-character names like “Lan” if system matching behaves accordingly. Note that Unicode characters may have combining representations; `_` is not a universal guarantee of “one user-perceived grapheme” across all DBMSs.

### 11.1. `LIKE` Is Not Ordinary Equality Comparison

```sql
WHERE full_name = 'An'
```

requires the value to equal `'An'` per string comparison rules.

```sql
WHERE full_name LIKE 'A%'
```

requires the name to **start with A**, which can match many other values as the table grows.

### 11.2. Case-Insensitive Matching

PostgreSQL supports the **`ILIKE`** operator:

```sql
SELECT student_id, full_name
FROM students
WHERE full_name ILIKE 'a%';
```

`ILIKE` is a PostgreSQL feature, **not portable SQL syntax across all DBMSs**. Elsewhere you may need collations or normalized expressions/values. Behavior with Vietnamese text, diacritics, and Unicode also depends on configuration.

### 11.3. `%` and `_` Entered by Users

If a user wants to search for a **literal percent sign `%`**, do not put it into `LIKE` without an escaping rule, because `%` will act as a wildcard. SQL provides `ESCAPE` syntax, and DBMSs offer differing behavior/utilities.

**Principle:** distinguish **search patterns constructed intentionally by the application** from **raw user input strings**; control escaping and pass parameters safely.

## 12. `NULL`: Missing Data Is Neither Empty String Nor Zero

In the sample table, Mai has `city = NULL`. That does not mean Mai lives in a city named “NULL”, nor in a known empty city.

Use:

```sql
SELECT student_id, full_name
FROM students
WHERE city IS NULL;
```

The result is **Mai (7)**.

To find students **who already have a city value**:

```sql
SELECT student_id, full_name
FROM students
WHERE city IS NOT NULL;
```

The result includes **the remaining 6 people**.

### 12.1. Why Is `city = NULL` Wrong?

In SQL, ordinary comparisons with `NULL` normally return **`UNKNOWN`**, not `TRUE` or `FALSE`.

```sql
SELECT student_id, full_name
FROM students
WHERE city = NULL;
```

This statement **does not find Mai**. Always use `IS NULL`.

### 12.2. `WHERE` Uses Three-Valued Logic

| Row's `city` | `city = 'Hà Nội'` | Keep Row? |
| --- | --- | --- |
| `'Hà Nội'` | `TRUE` | Yes |
| `'Huế'` | `FALSE` | No |
| `NULL` | `UNKNOWN` | No |

`WHERE` keeps only rows where the condition evaluates to **`TRUE`**.

Specifically:

```sql
WHERE city <> 'Hà Nội'
```

does **not** keep Mai, because `NULL <> 'Hà Nội'` is also `UNKNOWN`.

If the requirement is “not in Hà Nội **or city unknown**”, write it explicitly:

```sql
WHERE city <> 'Hà Nội' OR city IS NULL
```

### 12.3. `NULL` in Selected Expressions

```sql
SELECT student_id, full_name, COALESCE(city, 'Chưa cung cấp') AS display_city
FROM students;
```

`COALESCE` returns the first non-`NULL` value, so Mai gets `display_city = 'Chưa cung cấp'`.

This is a **display value computed in the query**, and does not update `city` in the table. Avoid storing display strings in place of `NULL` in source data when they carry different meanings.

## 13. `DISTINCT`: Selecting Distinct Result Values

Standard SQL uses **multiset (bag)** semantics in many query results: rows can duplicate when selecting a subset of columns.

```sql
SELECT city
FROM students;
```

The result has **7 rows**:

```text
Hà Nội
Đà Nẵng
Hà Nội
Huế
Hà Nội
Huế
NULL
```

To get “the list of distinct cities stored”, use:

```sql
SELECT DISTINCT city
FROM students;
```

The result has **4 distinct values**: **Hà Nội**, **Đà Nẵng**, **Huế**, and one **`NULL`**. When deduplicating, SQL generally treats multiple `NULL` values as belonging to the same result group, even though `NULL = NULL` is not `TRUE` in `WHERE`.

If only **known** cities are wanted, write:

```sql
SELECT DISTINCT city
FROM students
WHERE city IS NOT NULL;
```

The result has **3 rows**.

### 13.1. `DISTINCT` Across Multiple Columns

```sql
SELECT DISTINCT city, is_active
FROM students;
```

`DISTINCT` evaluates **the entire `(city, is_active)` pair**:

| city | is_active |
| --- | --- |
| Hà Nội | true |
| Hà Nội | false |
| Đà Nẵng | true |
| Huế | true |
| Huế | false |
| `NULL` | true |

There are **6 distinct pairs**. Students An and Hà both have `(Hà Nội, true)`, so only one row remains for that pair.

### 13.2. When Not to Use `DISTINCT`?

If the task is **listing individual students**, do not project just `full_name` and add `DISTINCT`, because two different students can share the same name. Retain **`student_id`** to distinguish individuals.

`DISTINCT` also does not substitute for investigating **why duplicates appeared after `JOIN`**, does not fix duplicate table rows, and does not replace a `UNIQUE` constraint.

## 14. Logical Processing Order: Why Can't `SELECT` Aliases Be Used Directly in `WHERE`?

A simple model to understand basic read queries:

```mermaid
flowchart TD
    A["FROM: locate data sources"]
    B["WHERE: keep matching rows"]
    C["SELECT: compute result columns/expressions"]
    D["DISTINCT: remove duplicate result tuples if requested"]
    E["ORDER BY: sort if present"]
    F["LIMIT/OFFSET or FETCH: limit result if present"]
    A --> B --> C --> D --> E --> F
```

This is a **logical order for understanding semantics**, not a claim that the DBMS physically executes step by step as boxes in the diagram. Queries with `GROUP BY` and `HAVING` add further logical stages.

### 14.1. Column Aliases Are Created in `SELECT`

Valid example:

```sql
SELECT full_name, age + 1 AS next_age
FROM students
WHERE age >= 21;
```

Typically **invalid** in PostgreSQL:

```sql
SELECT full_name, age + 1 AS next_age
FROM students
WHERE next_age >= 22;
```

At the logical `WHERE` stage, the output alias `next_age` from `SELECT` does not yet exist as a source column.

The right fix is filtering by the original expression:

```sql
SELECT full_name, age + 1 AS next_age
FROM students
WHERE age + 1 >= 22;
```

Or creating an intermediate table via a subquery:

```sql
SELECT q.full_name, q.next_age
FROM (
    SELECT full_name, age + 1 AS next_age
    FROM students
) AS q
WHERE q.next_age >= 22;
```

In the outer query, `q.next_age` is **a column of source `q`**, so it can be used in `WHERE`.

### 14.2. Table Aliases Can Be Used in `WHERE`

Unlike result column aliases, the source alias `s` is introduced in `FROM`:

```sql
SELECT s.full_name
FROM students AS s
WHERE s.age >= 21;
```

This is valid because `s.age` is an existing column of source `students AS s`.

## 15. `ORDER BY` and `LIMIT`: Related, But Not Substitutes for the Three Core Clauses

The query:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE;
```

does not guarantee row order. Even though rows were inserted in ascending `student_id` order, the DBMS may return results in another order depending on execution plans.

To sort:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id ASC;
```

The result has order **1, 2, 4, 5, 7**.

### 15.1. Taking Only a Subset of Rows

In PostgreSQL:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id
LIMIT 3;
```

Returns **An, Bình, Dung** — the three active students with the smallest `student_id`.

**Do not** rely on `LIMIT 3` without `ORDER BY` to fetch a stable “first three rows”. The concept of “first” requires a sort rule.

### 15.2. Stable Pagination

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id
LIMIT 3 OFFSET 3;
```

On the sample dataset, the result is **Hà (5)** and **Mai (7)**. `LIMIT/OFFSET` syntax is not uniform across all DBMSs; some use `FETCH FIRST`/`OFFSET ... FETCH`.

In systems where data is continuously inserted/updated/deleted, `OFFSET` can cause pages to duplicate or skip items as the set shifts. Key-based pagination (*keyset pagination*) is often a good fit for large datasets needing stability and performance, though selection depends on business requirements.

## 16. `FROM` with Multiple Tables: Introducing `JOIN` and `WHERE`

A query may require information from multiple tables. That is why `FROM` can contain **joins** rather than a single table.

To illustrate, create courses and enrollments tables:

```sql
CREATE TABLE courses (
    course_code VARCHAR(12) PRIMARY KEY,
    course_title VARCHAR(200) NOT NULL
);

CREATE TABLE enrollments (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    course_code VARCHAR(12) NOT NULL REFERENCES courses(course_code),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled')),
    PRIMARY KEY (student_id, course_code)
);

INSERT INTO courses (course_code, course_title)
VALUES
    ('SQL101', 'Nhập môn SQL'),
    ('DB201', 'Mô hình dữ liệu'),
    ('AI301', 'Nhập môn AI');

INSERT INTO enrollments (student_id, course_code, status)
VALUES
    (1, 'SQL101', 'active'),
    (1, 'DB201',  'cancelled'),
    (2, 'SQL101', 'active'),
    (4, 'SQL101', 'active'),
    (5, 'DB201',  'active'),
    (6, 'DB201',  'cancelled');
```

Each row of `enrollments` is a student–course link. Student An has two enrollment records for two different courses.

### 16.1. Selecting Information After Joining

Requirement: **“Retrieve student name and course title for active enrollments.”**

```sql
SELECT s.student_id,
       s.full_name,
       c.course_title
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
JOIN courses AS c
  ON c.course_code = e.course_code
WHERE e.status = 'active'
ORDER BY s.student_id, c.course_code;
```

Result:

| student_id | full_name | course_title |
| ---: | --- | --- |
| 1 | An | Nhập môn SQL |
| 2 | Bình | Nhập môn SQL |
| 4 | Dung | Nhập môn SQL |
| 5 | Hà | Mô hình dữ liệu |

**Role of each part:**

- `FROM` with `JOIN ... ON` defines how tables are linked.
- `WHERE e.status = 'active'` keeps only active enrollment rows.
- `SELECT` decides which columns go into the output.
- `ORDER BY` presents the result in order.

### 16.2. Avoiding Accidental Cartesian Products

Putting multiple tables in `FROM` without an appropriate join condition can generate huge numbers of row combinations:

```sql
-- Risk illustration; NOT the way to find enrolled students.
SELECT s.full_name, c.course_title
FROM students AS s
CROSS JOIN courses AS c;
```

With 7 students and 3 courses, there are **21 combinations** despite only six enrollment records. `CROSS JOIN` is valid when all combinations are truly desired, never as a replacement for an enrollment relationship.

## 17. `WHERE` vs. `ON` Differ in `LEFT JOIN`

A common error is wanting to keep **all students**, including those without an active enrollment, yet putting the enrollment filter in the wrong place.

### 17.1. A Condition in `WHERE` Can Drop Unmatched Rows

```sql
SELECT s.student_id, s.full_name, e.course_code
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE e.status = 'active';
```

`LEFT JOIN` creates rows with `e.* = NULL` for students **without matching enrollment rows**. However, `WHERE e.status = 'active'` eliminates those rows because `NULL = 'active'` is not `TRUE`.

The actual output keeps only `active` enrollments, losing the full list of students.

### 17.2. Place Matching Conditions in `ON` to Keep the Left Side

```sql
SELECT s.student_id, s.full_name, e.course_code
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'active'
ORDER BY s.student_id;
```

Now **every student** remains present:

- An, Bình, Dung, and Hà have their corresponding `active` course.
- Chi, Lan, and Mai have `e.course_code = NULL` in the output because they have **no matching active enrollment**, even though Lan has a `cancelled` enrollment.

### 17.3. Finding Students Without an `active` Enrollment

```sql
SELECT s.student_id, s.full_name
FROM students AS s
LEFT JOIN enrollments AS e
  ON e.student_id = s.student_id
 AND e.status = 'active'
WHERE e.student_id IS NULL
ORDER BY s.student_id;
```

Result: **Chi (3), Lan (6), Mai (7)**.

This is an important example: a condition in `ON` defines which right-side rows **count as matches**, whereas a `WHERE` condition afterward decides which rows of the **join result** are kept. With `INNER JOIN`, many conditions can move between `ON` and `WHERE` without changing output; with **`OUTER JOIN`**, you cannot move them arbitrarily.

## 18. `EXISTS`: Filtering by Existence Instead of Multiplying Rows

Requirement: “List each student **once** if they have at least one active enrollment.”

If you `JOIN` with `enrollments`, a student with multiple `active` enrollments can appear multiple times. When you only need the condition **“at least one related row exists”**, `EXISTS` expresses the intent clearly:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
)
ORDER BY s.student_id;
```

With the sample data: **An, Bình, Dung, Hà**.

Explanation:

- For each student, the subquery describes **the existence of an `active` enrollment**.
- `EXISTS` is true if the subquery produces **at least one row**.
- `SELECT 1` inside the subquery is a readable convention: `EXISTS` cares **whether rows exist**, not the specific value of the selected expression.
- Each student appears only once because the outer query reads one `students` row per student without multiplying rows via `JOIN`.

If the requirement is “students **without** an `active` enrollment”, you can use `NOT EXISTS`:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
)
ORDER BY s.student_id;
```

Result: **Chi, Lan, Mai**.

`EXISTS` is an extension topic, yet it illustrates that `WHERE` can accept **a complex condition**, not only comparing a column against a constant.

## 19. `COUNT`, `GROUP BY`, and Counting Rows vs. Reading Rows

`SELECT` can also select **aggregate expressions** instead of individual row columns.

```sql
SELECT COUNT(*) AS student_count
FROM students;
```

The result is **7**, because `COUNT(*)` counts every row.

```sql
SELECT COUNT(city) AS known_city_count
FROM students;
```

The result is **6**, because `COUNT(city)` ignores rows where `city = NULL`.

```sql
SELECT COUNT(DISTINCT city) AS distinct_known_cities
FROM students;
```

The result is **3**, because there are three **distinct, non-`NULL`** cities.

**Note:** `SELECT DISTINCT city` returns **4 rows**, including one `NULL` row, whereas `COUNT(DISTINCT city)` returns **3** because the counting function ignores `NULL`. No contradiction: these are two operations with different rules.

### 19.1. Counting by City Group

```sql
SELECT city, COUNT(*) AS student_count
FROM students
GROUP BY city
ORDER BY city;
```

Are there five? **No**: there are **4 groups**: Hà Nội (3), Đà Nẵng (1), Huế (2), and the `NULL` group (1). Ordering among groups in `ORDER BY city` depends on the DBMS's comparison/NULL-ordering rules, while **each group's count** stays the same.

### 19.2. Distinguishing `WHERE` and `HAVING`

- `WHERE` filters **input rows** before grouping/aggregation.
- `HAVING` (when used) filters **groups** after grouping/aggregation.

Example counting **active** students per city:

```sql
SELECT city, COUNT(*) AS active_student_count
FROM students
WHERE is_active = TRUE
GROUP BY city;
```

Result: Hà Nội 2, Đà Nẵng 1, Huế 1, `NULL` 1. To keep only groups with two or more `active` students, add:

```sql
HAVING COUNT(*) >= 2
```

after `GROUP BY`; then only **Hà Nội (2)** remains.

Do not use `WHERE COUNT(*) >= 2` to filter group aggregates: `WHERE` is not the stage for checking aggregated group values.

## 20. Security: Pass Parameters, Do Not Concatenate Input into SQL Strings

A query with user-supplied conditions is easily written unsafely:

```text
-- UNSAFE: concatenating input strings directly into SQL.
sql = "SELECT student_id, full_name FROM students WHERE city = '"
    + user_input + "'"
```

If `user_input` contains quotes or SQL syntax, the query can change meaning or lead to **SQL injection**.

### 20.1. Using Driver Parameters

PostgreSQL example with `$1`-style placeholders:

```sql
SELECT student_id, full_name, city
FROM students
WHERE city = $1;
```

The application sends `$1` as **the parameter value** `'Hà Nội'` through the driver API, instead of concatenating it verbatim into the SQL string. The DBMS and driver handle the value according to the proper data type.

With two conditions:

```sql
SELECT student_id, full_name
FROM students
WHERE city = $1
  AND age >= $2;
```

Example bound values: `$1 = 'Hà Nội'` and `$2 = 21`. The query returns **Hà (5)**.

Placeholder syntax varies by driver: some use `?` or `:name`. This is a **data-passing mechanism**, not manual text substitution of `$1` before sending SQL.

### 20.2. Parameters Normally Cannot Replace Column/Table Names

If users can choose a sort field or search column, **never** concatenate column-name strings directly from the client into SQL. Map a permitted set of values (*allowlist*) to developer-controlled SQL identifiers.

For instance, `sort_by = 'name'` maps to `ORDER BY full_name`, and `sort_by = 'id'` maps to `ORDER BY student_id`. Avoid letting free-form input become SQL syntax.

### 20.3. `WHERE` Does Not Replace Authorization

The clause:

```sql
WHERE student_id = $1
```

only filters by the passed ID. If `$1` comes straight from the client, someone can probe other student IDs. The application must rely on **authenticated identity and permissions**, enforce access policies, and use DBMS row-level security when appropriate.

**SQL injection**, **access control checks**, and **integrity constraints** are separate concerns; parameterized queries protect syntax/values, without deciding whether a user is allowed to view a record.

## 21. Performance: Reading the Right Rows and Right Columns

The goal of `SELECT` and `WHERE` is not only returning the right answer, but also **avoiding reading excessively** on large tables.

Key principles:

- **Select only needed columns:** avoid returning large or sensitive data not required by the feature.
- **Filter with specific conditions:** apply the criteria the user actually requested.
- **Use suitable keys and indexes:** `student_id` is PK; queries by city or timestamp may need other indexes.
- **Do not scan all rows and filter in the app** if the DBMS can filter safely inside SQL.
- **Do not overuse `DISTINCT`:** deduplication has cost and sometimes masks a faulty `JOIN`.
- **Inspect execution plans** on sufficiently representative data instead of guessing every query uses an index.

### 21.1. Index Creation Example

```sql
CREATE INDEX idx_students_city
ON students(city);
```

The query:

```sql
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội';
```

can use index `idx_students_city` if the optimizer sees a benefit. With seven sample rows, a **table scan** can be cheaper, so you cannot assume the index will be used.

### 21.2. Index-Friendly Conditions

A direct condition:

```sql
WHERE registered_at >= $1
  AND registered_at <  $2
```

is usually well suited for searching a B-tree index on `registered_at`, when `$1` and `$2` are properly typed, time-zone-aware timestamps.

Conversely:

```sql
WHERE registered_at::date = DATE '2026-01-15'
```

may struggle to leverage an ordinary index on `registered_at` because an expression must be evaluated on the column; furthermore, when the column is `TIMESTAMPTZ`, casting `::date` in PostgreSQL depends on **the session time zone**.

When the requirement is “January 15 in Vietnam time”, it is better to determine **both instant boundaries** (start of local day and start of next day) as shown in section 10.

### 21.3. `EXPLAIN`

PostgreSQL supports:

```sql
EXPLAIN
SELECT student_id, full_name
FROM students
WHERE city = 'Hà Nội';
```

Regular `EXPLAIN` shows the **estimated plan**. `EXPLAIN ANALYZE` also runs the query to measure actual execution, so be cautious when using it with data-modifying statements; in this lesson, only understand its meaning for read queries.

## 22. Differences Across Management Systems

The basics of `SELECT`, `FROM`, and `WHERE` are widely shared, yet never assume every DBMS has completely identical syntax.

| Topic | What to Watch Out For |
| --- | --- |
| **Boolean** | PostgreSQL has a `BOOLEAN` type and `TRUE`, `FALSE` literals; other DBMSs may use different representations/types. |
| **Row limiting** | PostgreSQL/MySQL often use `LIMIT`; SQL Server commonly uses `TOP` or `OFFSET ... FETCH`; syntax varies by version. |
| **Case-insensitive search** | PostgreSQL has `ILIKE`; others typically use collations, functions, or different mechanisms. |
| **Column aliases** | Output names from `SELECT` generally cannot be used directly in `WHERE` at the same level; usage in `ORDER BY`/`GROUP BY` has system-specific details. |
| **Date/time and time zones** | Timestamp types and conversions differ significantly; do not infer solely from display strings. |
| **`NULL` and comparisons** | Three-valued logic is SQL's foundation, though features like `IS DISTINCT FROM` or specialized functions vary. |
| **Strings and collation** | Case sensitivity, accented characters, and whitespace can vary by configuration and data type. |
| **`SELECT` without `FROM`** | PostgreSQL supports `SELECT 42 AS answer`; other systems have conventions like a `DUAL` table or version-dependent support. |

**Do not port SQL among PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite simply by renaming data types.** For queries using system-specific features, check the documentation of the target DBMS version and test the results.

## 23. Common Mistakes and How to Spot Them

| Common Mistake | Example | Why It Is Wrong / How to Fix |
| --- | --- | --- |
| Using `=` to find `NULL` | `WHERE city = NULL` | Comparison returns `UNKNOWN`; use `IS NULL`. |
| Forgetting string quotes | `WHERE city = Hà Nội` | String values must be represented properly, e.g., `'Hà Nội'` or a parameter. |
| Confusing column with string | `WHERE 'city' = 'Huế'` | `'city'` is a string literal, not column `city`. |
| Confusing `SELECT *` with “all rows” | `SELECT * FROM students WHERE age > 20` | `*` selects columns; `WHERE` still filters rows. |
| Forgetting `WHERE` when filtering is needed | `SELECT * FROM students` | Returns all visible rows from the source, not just matching students. |
| Wrong `AND`/`OR` parentheses | `active AND city='Hà Nội' OR city='Huế'` | Can include inactive Huế residents; parenthesize to match intent. |
| Using a `SELECT` alias in `WHERE` | `SELECT age+1 AS x ... WHERE x>21` | `x` is not yet a source column at that level; use original expression or subquery. |
| Forgetting `DISTINCT` when distinct values are desired | `SELECT city FROM students` | SQL can retain duplicate values. |
| Using `DISTINCT` to “fix” two people with the same name | `SELECT DISTINCT full_name` | Can merge two students with different IDs; keep IDs when identifying individuals. |
| Using `BETWEEN` on timestamps up to `23:59:59` | Filtering one day | Can miss final sub-seconds; use a half-open range. |
| Using `NOT IN` on a set containing `NULL` | `NOT IN (1, NULL)` | Result can unexpectedly evaluate to `UNKNOWN`; consider `NOT EXISTS`. |
| Reading multiple tables without a join condition | Accidental `CROSS JOIN` | Produces many combinations not reflecting real relationships. |
| Placing right-side `LEFT JOIN` filter in `WHERE` | `WHERE e.status='active'` | Can drop unmatched rows; consider putting match filter in `ON`. |
| Relying on default ordering | `LIMIT 3` without `ORDER BY` | “First three rows” is unstable; specify an explicit order. |
| Concatenating user values into SQL | SQL string built from input | SQL injection risk; use driver parameters. |
| Believing `WHERE student_id=$1` suffices for security | Client-supplied ID | Must verify access permissions; filtering by ID does not replace authorization. |

## 24. Workflow for Writing a Query from a Business Requirement

Suppose the requirement is:

> “Give me the IDs and names of students who are **active**, live in **Hà Nội**, and are **21 or older**, in ascending order of ID.”

Follow these steps:

1. **Determine the unit to list:** one **student**, not one enrollment or one city.
2. **Choose the source:** table `students`.
3. **Choose columns:** `student_id`, `full_name`.
4. **Translate conditions:** `is_active = TRUE`, `city = 'Hà Nội'`, `age >= 21`.
5. **Combine conditions:** since all three must hold, use `AND`.
6. **Specify ordering:** `ORDER BY student_id ASC`.
7. **Check `NULL`, duplicates, and access rights:** `city = NULL` does not match; `student_id` distinguishes individuals.
8. **Use parameters when values are user-supplied:** avoid string concatenation in the application.

SQL statement:

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND city = 'Hà Nội'
  AND age >= 21
ORDER BY student_id ASC;
```

Result:

| student_id | full_name |
| ---: | --- |
| 5 | Hà |

**Verifying set by set:**

- Active: An, Bình, Dung, Hà, Mai.
- In Hà Nội: An, Chi, Hà.
- Age 21+: Bình, Dung, Hà, Mai.
- Intersection of all three sets: only **Hà (5)**.

Checking set intersections catches condition bugs when queries grow long or have multiple `AND`/`OR` branches.

### Short Pre-Flight Checklist Before Using SQL

- [ ] `FROM` reads the right data source and permitted scope.
- [ ] `SELECT` fetches the exact columns/expressions; avoids `*` unless needed.
- [ ] `WHERE` accurately reflects **and/or/not** semantics of the requirement.
- [ ] Complex `AND`/`OR` combinations use **parentheses**.
- [ ] `NULL`, empty strings, and zero are properly distinguished.
- [ ] `DISTINCT` is chosen intentionally based on result grain.
- [ ] Range conditions use right endpoints, especially for timestamps.
- [ ] If using `JOIN`, join keys, multiplicity, and `ON`/`WHERE` placement are verified.
- [ ] If ordering or pagination is needed, `ORDER BY` uses a stable key.
- [ ] User-provided values are **bound as parameters**, never concatenated.
- [ ] Indexes/execution plans are considered when working with large tables.

## 25. Exercises and Solutions

Use the seven-row `students` table from section 2. Later exercises also use `courses` and `enrollments` from section 16. Results are listed in ascending ID order for easy checking, without implying a query missing `ORDER BY` sorts that way automatically.

### Exercise 1 — Selecting Columns

Write a query retrieving **ID, full name, and age** of all students.

**Solution:**

```sql
SELECT student_id, full_name, age
FROM students;
```

There are **7 rows**, each with three columns.

### Exercise 2 — Filtering with One Numeric Condition

Get students **over 22 years old**.

**Solution:**

```sql
SELECT student_id, full_name, age
FROM students
WHERE age > 22;
```

Result: **Dung (4), age 25**.

### Exercise 3 — Combining with `AND`

Get students who are **active and at least 21 years old**.

**Solution:**

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
  AND age >= 21;
```

Result: **Bình (2), Dung (4), Hà (5), Mai (7)**.

### Exercise 4 — Combining with `OR`

Get students in **Hà Nội or Huế**.

**Solution:**

```sql
SELECT student_id, full_name, city
FROM students
WHERE city IN ('Hà Nội', 'Huế');
```

Result: **An, Chi, Dung, Hà, Lan**.

### Exercise 5 — Analyzing Condition Precedence

Are these two requirements identical?

```text
A: active AND (in Hà Nội OR Huế)
B: (active AND in Hà Nội) OR Huế
```

**Solution:** No.

- A returns **An, Dung, Hà**.
- B returns **An, Dung, Hà, Lan** because Lan lives in Huế even though inactive.

Use parentheses matching intent in `WHERE`.

### Exercise 6 — `NULL`

Find students who **have not provided a city**.

**Solution:**

```sql
SELECT student_id, full_name
FROM students
WHERE city IS NULL;
```

Result: **Mai (7)**.

### Exercise 7 — Not Equal to a City

Does `WHERE city <> 'Hà Nội'` return Mai?

**Solution:** **No.** Mai has `city = NULL`, so the comparison evaluates to `UNKNOWN`. The query returns only **Bình, Dung, Lan**. To include missing data:

```sql
WHERE city <> 'Hà Nội' OR city IS NULL
```

adds **Mai** to the result.

### Exercise 8 — Age Range

How many rows does `WHERE age BETWEEN 20 AND 22` return?

**Solution:** **6 rows**, consisting of An, Bình, Chi, Hà, Lan, Mai. `BETWEEN` includes both endpoints.

### Exercise 9 — Name Starting with a Letter

Write SQL to find names starting with `A`.

**Solution:**

```sql
SELECT student_id, full_name
FROM students
WHERE full_name LIKE 'A%';
```

In the sample data and PostgreSQL under typical matching rules: **An (1)**.

### Exercise 10 — `DISTINCT`

How many rows does `SELECT DISTINCT city FROM students` return? What about `SELECT DISTINCT city FROM students WHERE city IS NOT NULL`?

**Solution:** **4** (Hà Nội, Đà Nẵng, Huế, `NULL`) and **3** (the three known cities), respectively.

### Exercise 11 — Column Aliases

Why is the following query invalid in PostgreSQL?

```sql
SELECT full_name, age + 1 AS age_next
FROM students
WHERE age_next > 22;
```

**Solution:** `age_next` is an alias in `SELECT`, not an attribute available to `WHERE` at the same query level. Rewrite as:

```sql
SELECT full_name, age + 1 AS age_next
FROM students
WHERE age + 1 > 22;
```

Result: **Bình, Dung, Hà** since their current ages are 22, 25, and 22.

### Exercise 12 — Ordering and Limiting

Get **the two active students with the smallest IDs**.

**Solution:**

```sql
SELECT student_id, full_name
FROM students
WHERE is_active = TRUE
ORDER BY student_id
LIMIT 2;
```

Result: **An (1)** and **Bình (2)**. `ORDER BY` is needed for “smallest” to have a clear meaning.

### Exercise 13 — Date and Time

Find students who registered on **2026-01-15 in Vietnam time**, given sample timestamps with offsets.

**Solution:**

```sql
SELECT student_id, full_name
FROM students
WHERE registered_at >=
      TIMESTAMPTZ '2026-01-15 00:00:00+07:00'
  AND registered_at <
      TIMESTAMPTZ '2026-01-16 00:00:00+07:00';
```

Result: **Mai (7)**. The half-open interval includes the start of the day and excludes the start of the next day.

### Exercise 14 — `JOIN` and `WHERE`

Find students with an **active SQL101 enrollment**.

**Solution:**

```sql
SELECT s.student_id, s.full_name
FROM students AS s
JOIN enrollments AS e
  ON e.student_id = s.student_id
WHERE e.course_code = 'SQL101'
  AND e.status = 'active'
ORDER BY s.student_id;
```

Result: **An (1), Bình (2), Dung (4)**.

### Exercise 15 — `NOT EXISTS`

Find students **with no active enrollments at all**.

**Solution:**

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
)
ORDER BY s.student_id;
```

Result: **Chi (3), Lan (6), Mai (7)**. Lan has a `cancelled` enrollment but no `active` enrollment.

### Exercise 16 — `COUNT(*)` and `COUNT(city)`

What do these three queries return?

```sql
SELECT COUNT(*) FROM students;
SELECT COUNT(city) FROM students;
SELECT COUNT(DISTINCT city) FROM students;
```

**Solution:** **7**, **6**, **3**. `COUNT(*)` counts all rows; `COUNT(city)` ignores `NULL`; `COUNT(DISTINCT city)` counts distinct non-`NULL` cities.

### Exercise 17 — SQL Injection

An app takes a city from an input box. Should SQL be built by concatenating that value directly into `WHERE city = '...'`?

**Solution:** **No.** Use driver parameters:

```sql
SELECT student_id, full_name
FROM students
WHERE city = $1;
```

Add user-account authorization checks as needed; parameters do not replace access control.

### Exercise 18 — Fixing a Semantically Wrong Query

Requirement: “list each student once if they have at least one active enrollment.” A `JOIN` query can return the same student multiple times if they have multiple enrollments. Write a version that does not multiply rows.

**Solution:**

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.status = 'active'
);
```

The query returns **An, Bình, Dung, Hà**. `EXISTS` expresses the existence condition, while the outer query retains each source row of `students` once.

---

**Key takeaway:** **`FROM` selects the source**, **`WHERE` filters rows**, and **`SELECT` chooses result columns and expressions**. Distinguish `SELECT *` from selecting all rows, `DISTINCT` from entity identity, and `NULL` from a known value. Use parenthesized `AND`/`OR`, filter time ranges using clear boundary instants, preserve exact `ON`/`WHERE` semantics when joining tables, pass parameters instead of concatenating input into SQL, and read only data the user has both permission and need to access. These three core clauses form the foundation for more complex SQL queries.
