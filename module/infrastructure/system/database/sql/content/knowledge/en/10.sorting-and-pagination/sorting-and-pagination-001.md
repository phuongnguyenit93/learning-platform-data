# ORDER BY with Single and Multiple Columns

In SQL, a table stores rows of data but **does not guarantee the order in which rows are read**. To view a list from highest score to lowest, from oldest date to newest, or grouped by region and sorted within each group, we use the `ORDER BY` clause in a `SELECT` statement.

Sorting by a **single column** answers questions like “Who has the highest score?”. Sorting by **multiple columns** handles situations where multiple rows tie on the first criterion, such as “Higher scores come first; if scores are tied, earlier joiners come first; if still tied, use the member ID to determine the order”. The second mechanism is especially important when **paginating** with `LIMIT` and `OFFSET`, because an unstable order can cause pages to contain duplicate or missing rows.

This lesson belongs to **Database SQL → Sorting and Pagination**. The examples use PostgreSQL; differences in `NULL` handling and pagination syntax across several other database management systems are clearly explained at the end.

## 1. How Does ORDER BY Determine Result Order?

Common syntax:

~~~sql
SELECT cot_1, cot_2
FROM ten_bang
WHERE dieu_kien
ORDER BY cot_1 ASC;
~~~

`ORDER BY` appears after `WHERE`, `GROUP BY`, and `HAVING` when those clauses are present. In a standard query, it determines **the order in which rows are returned**:

| Component | Meaning |
| --- | --- |
| `ORDER BY` | Starts the list of sorting criteria |
| `cot_1` | Column or expression used as a sort key |
| `ASC` | Ascending sort; usually the default if no direction is specified |
| `DESC` | Descending sort |
| `, cot_2 ...` | Next criterion used when preceding criteria tie |
| `NULLS FIRST` / `NULLS LAST` | Controls the placement of `NULL` values on systems that support it, such as PostgreSQL |

Importantly, `ORDER BY` **does not change the physical storage order of the table** and does not update data values. It is a way to instruct the database engine to **present the result set** in the desired order.

### Why Shouldn't You Rely on Natural Order?

~~~sql
SELECT member_id, full_name
FROM lab_order_members_126;
~~~

Without `ORDER BY`, the result might look like `INSERT` order, primary key order, or some other order. Those appearances **are not an SQL guarantee**. Index structure, the query optimizer, update operations, row counts, or parallel execution plans can all change the order.

Even if a run returns “the exact order you expected”, the query still needs `ORDER BY` if users or downstream processes depend on that order.

## 2. Preparing Practice Data

Let's use a test PostgreSQL database and create the `lab_order_members_126` table. The snippet below is for the **first run**, when the table does not yet exist:

~~~sql
CREATE TABLE lab_order_members_126 (
    member_id INTEGER PRIMARY KEY,
    full_name VARCHAR(80) NOT NULL,
    region VARCHAR(20) NOT NULL,
    score INTEGER CHECK (score BETWEEN 0 AND 100),
    joined_on DATE NOT NULL
);

INSERT INTO lab_order_members_126
    (member_id, full_name, region, score, joined_on)
VALUES
    (1,  'An',    'North',   90, DATE '2026-08-02'),
    (2,  'Binh',  'North',   90, DATE '2026-07-20'),
    (3,  'Chi',   'South',   75, DATE '2026-07-21'),
    (4,  'Dung',  'North',   75, DATE '2026-08-01'),
    (5,  'Ha',    'South',   90, DATE '2026-08-02'),
    (6,  'Lan',   'South',   75, DATE '2026-08-03'),
    (7,  'Minh',  'North', NULL, DATE '2026-07-28'),
    (8,  'Nga',   'South', NULL, DATE '2026-07-29'),
    (9,  'Phuc', 'Central',  95, DATE '2026-08-02'),
    (10, 'Trang','Central',  90, DATE '2026-07-20');
~~~

The table has **10 people**; scores can be duplicated, and two rows do not have scores yet (`NULL`). `member_id` is the primary key, so no two people share an ID. The join date column `joined_on` stores an actual `DATE` type, making it convenient to demonstrate chronological sorting.

To view the data in a deterministic order:

~~~sql
SELECT member_id, full_name, region, score, joined_on
FROM lab_order_members_126
ORDER BY member_id ASC;
~~~

| member_id | full_name | region | score | joined_on |
| ---: | --- | --- | ---: | --- |
| 1 | An | North | 90 | 2026-08-02 |
| 2 | Binh | North | 90 | 2026-07-20 |
| 3 | Chi | South | 75 | 2026-07-21 |
| 4 | Dung | North | 75 | 2026-08-01 |
| 5 | Ha | South | 90 | 2026-08-02 |
| 6 | Lan | South | 75 | 2026-08-03 |
| 7 | Minh | North | `NULL` | 2026-07-28 |
| 8 | Nga | South | `NULL` | 2026-07-29 |
| 9 | Phuc | Central | 95 | 2026-08-02 |
| 10 | Trang | Central | 90 | 2026-07-20 |

Throughout the lesson, the result tables describe the **initial dataset shown above**. If you modify or add rows during practice, the results will change accordingly.

## 3. Single-Column ORDER BY: ASC and DESC

### 3.1. Ascending with ASC

Example fetching members from smallest ID to largest:

~~~sql
SELECT member_id, full_name
FROM lab_order_members_126
ORDER BY member_id ASC;
~~~

The result has `member_id` values in order: **1, 2, 3, 4, 5, 6, 7, 8, 9, 10**. Because the member ID is unique, there are no ties on this sort key.

In SQL, `ASC` can usually be omitted:

~~~sql
SELECT member_id, full_name
FROM lab_order_members_126
ORDER BY member_id;
~~~

The query above has the same ascending direction on `member_id`.

### 3.2. Descending with DESC

~~~sql
SELECT member_id, full_name
FROM lab_order_members_126
ORDER BY member_id DESC;
~~~

The result has the IDs: **10, 9, 8, 7, 6, 5, 4, 3, 2, 1**.

`ASC` and `DESC` apply to the column or expression immediately preceding them, without modifying the column's contents.

### 3.3. Sorting Scores by a Single Column

~~~sql
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY score DESC NULLS LAST;
~~~

On PostgreSQL, this puts higher scores first and places `NULL` at the end:

| Score group in order | member_ids in the group |
| --- | --- |
| 95 | 9 |
| 90 | 1, 2, 5, 10 |
| 75 | 3, 4, 6 |
| `NULL` | 7, 8 |

**The order among IDs within the same score group cannot be predicted yet.** For instance, `1, 2, 5, 10` all scored 90, so the database engine can return those four rows in several different orders while still satisfying `ORDER BY score DESC NULLS LAST`.

If you want a unique order for every row, you need to add another sort key (Section 4).

### 3.4. Sorting Dates

~~~sql
SELECT member_id, full_name, joined_on
FROM lab_order_members_126
ORDER BY joined_on ASC;
~~~

Older dates come before newer dates. Two people with the same date `2026-07-20` (Binh, Trang) can still swap positions, because there is only one sort key. If you want the most recent date at the top, change it to `ORDER BY joined_on DESC`.

For a column of type `DATE`, the database compares by date value. If dates are stored as inconsistent strings like `'2/8/2026'` and `'10/7/2026'`, text sorting may not match chronological order. You should use proper `DATE` or `TIMESTAMP` types instead of expecting `ORDER BY` to understand arbitrary string formats.

## 4. Multi-Column ORDER BY: Left-to-Right Priority

Syntax:

~~~sql
SELECT ...
FROM ...
ORDER BY cot_1 ASC, cot_2 DESC, cot_3 ASC;
~~~

The database engine evaluates **`cot_1` first**. Only when two rows have the same value on the first sort key (or both belong to the `NULL` group under the sort rules) is `cot_2` used. If two rows still tie on the second criterion, `cot_3` is evaluated, and so on.

Think of it as ordering a list by priority:

~~~text
1. Compare cot_1
   |-- different --> order determined immediately
   +-- equal     --> compare cot_2
                      |-- different --> order determined
                      +-- equal     --> compare cot_3
                                         ...
~~~

Later criteria **never override** earlier criteria. This is the single most important principle of multi-column `ORDER BY`.

### 4.1. Descending Score, Then Ascending Member ID

~~~sql
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY
    score DESC NULLS LAST,
    member_id ASC;
~~~

Result:

| Position | member_id | full_name | score |
| ---: | ---: | --- | ---: |
| 1 | 9 | Phuc | 95 |
| 2 | 1 | An | 90 |
| 3 | 2 | Binh | 90 |
| 4 | 5 | Ha | 90 |
| 5 | 10 | Trang | 90 |
| 6 | 3 | Chi | 75 |
| 7 | 4 | Dung | 75 |
| 8 | 6 | Lan | 75 |
| 9 | 7 | Minh | `NULL` |
| 10 | 8 | Nga | `NULL` |

Explanation:

- Member 9 has a score of **95**, the highest, so they rank first.
- The **90** score group is broken by `member_id ASC`: 1, 2, 5, 10.
- The **75** score group is ordered 3, 4, 6.
- The two `score IS NULL` rows are placed last and ordered 7, 8 by member ID.

Because `member_id` is a **unique key** and appears last in the sort list, this query determines the exact order of every row in the sample dataset, including tied rows.

### 4.2. Highest Score First; If Tied, Earliest Joiner First

~~~sql
SELECT member_id, full_name, score, joined_on
FROM lab_order_members_126
ORDER BY
    score DESC NULLS LAST,
    joined_on ASC,
    member_id ASC;
~~~

ID order:

~~~text
9, 2, 10, 1, 5, 3, 4, 6, 7, 8
~~~

Explanation of key positions:

- ID **9** scored 95, so they still rank first even though they did not join the earliest.
- Within the **90-point** group, IDs 2 and 10 both joined on `2026-07-20`, so they are placed before IDs 1 and 5 (`2026-08-02`).
- IDs 2 and 10 have the same score and same date, so `member_id ASC` decides the order **2 before 10**.
- The **75-point** group has dates `2026-07-21` (ID 3), `2026-08-01` (ID 4), and `2026-08-03` (ID 6).
- The `NULL` score group comes last; ID 7 has date `2026-07-28`, placing it before ID 8 (`2026-07-29`).

Here, `joined_on` is **not** compared between someone with 90 points and someone with 75 points. Even if the 75-point member joined earlier, the **score** criterion takes precedence, so the 90-point member still comes first.

### 4.3. Grouping by Region, Then Sorting by Score Within Each Region

~~~sql
SELECT member_id, full_name, region, score
FROM lab_order_members_126
ORDER BY
    region ASC,
    score DESC NULLS LAST,
    member_id ASC;
~~~

With the English labels `Central`, `North`, `South` in the sample dataset, the group order under standard alphabetical rules is:

| Region group | ID order within group |
| --- | --- |
| Central | 9 (95), 10 (90) |
| North | 1 (90), 2 (90), 4 (75), 7 (`NULL`) |
| South | 5 (90), 3 (75), 6 (75), 8 (`NULL`) |

Note: `ORDER BY region, score DESC` does **not** mean “sort everyone by score and then group by region”. The primary criterion is `region`, so **everyone** in the Central group appears before the North group in this example's alphabetical order, even if someone in North scored higher than someone in Central.

Text ordering also depends on the **collation** of the database, column, or query. In databases using specific collations, the ordering of accented characters, uppercase/lowercase letters, or certain strings may differ from intuition. When exact reproducible comparison results across environments are required, specify the collation requirement explicitly and verify the database engine in use.

## 5. ASC and DESC Are Per-Criterion Options

In a multi-column list, each column can have its own sort direction:

~~~sql
ORDER BY region ASC, score DESC, member_id ASC
~~~

This means: ascending region; **within the same region**, descending score; **within the same region and score**, ascending ID.

Several similar-looking clauses produce different results:

| Clause | Interpretation |
| --- | --- |
| `ORDER BY score ASC, member_id ASC` | Lowest score first; ties broken by smaller ID first |
| `ORDER BY score DESC, member_id ASC` | Highest score first; ties broken by smaller ID first |
| `ORDER BY score DESC, member_id DESC` | Highest score first; ties broken by larger ID first |
| `ORDER BY joined_on ASC, score DESC` | Earliest joiner first; within the same date, highest score first |
| `ORDER BY score DESC, joined_on ASC` | Highest score first; within the same score, oldest date first |

**The listing order of columns is part of the query's semantics.** Swapping `joined_on` and `score` can produce a different list, even when both use the right `ASC` and `DESC`.

If `ASC`/`DESC` is omitted for a criterion, that criterion defaults to `ASC`:

~~~sql
-- Equivalent in standard SQL.
ORDER BY region, score DESC, member_id;

ORDER BY region ASC, score DESC, member_id ASC;
~~~

Do not misread `ORDER BY region, score DESC, member_id` as “all three columns descending”: `DESC` applies only to `score`.

## 6. Handling NULL When Sorting

`NULL` represents a missing or unknown value. When sorting, you must decide whether rows missing a score should appear at the beginning or the end.

In **PostgreSQL**, the default rules are:

| Syntax | Default `NULL` position in PostgreSQL |
| --- | --- |
| `ORDER BY score ASC` | `NULL` last (`NULLS LAST`) |
| `ORDER BY score DESC` | `NULL` first (`NULLS FIRST`) |
| `ORDER BY score ASC NULLS FIRST` | `NULL` first, explicitly requested |
| `ORDER BY score DESC NULLS LAST` | `NULL` last, explicitly requested |

Example:

~~~sql
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY score DESC;
~~~

In PostgreSQL, **Minh and Nga** with `NULL` scores appear at the very top of the result, before score 95. The order between these two rows is undefined when sorting by only one column.

If the requirement is “highest score first, unscored members last”, **write it explicitly**:

~~~sql
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY score DESC NULLS LAST, member_id ASC;
~~~

In a multi-column query, `NULLS FIRST` or `NULLS LAST` is attached to **each expression**:

~~~sql
ORDER BY region ASC,
         score DESC NULLS LAST,
         joined_on ASC,
         member_id ASC
~~~

Here, rows with `NULL` scores appear last **within each region**, while the overall order still depends on `region`.

### 6.1. What If the DBMS Does Not Support NULLS FIRST/LAST?

A portable way to control placement based on data semantics, supported by many database engines, is to sort with a `CASE` expression:

~~~sql
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY
    CASE WHEN score IS NULL THEN 1 ELSE 0 END ASC,
    score DESC,
    member_id ASC;
~~~

The `CASE` expression returns `0` for known scores and `1` for `NULL` scores; therefore rows with scores come first. Next, `score DESC` puts higher scores first among scored rows. `member_id ASC` breaks any remaining ties.

Do not assume every database puts `NULL` on the same side: PostgreSQL generally treats `NULL` as larger than non-NULL values for default `ORDER BY` sorting, whereas MySQL, SQL Server, and SQLite typically place `NULL` first when sorting ascending. Support for the `NULLS FIRST/LAST` syntax also varies across engines.

### 6.2. Is COALESCE Always the Right Way to Replace NULL When Sorting?

You could write:

~~~sql
ORDER BY COALESCE(score, -1) DESC, member_id ASC
~~~

Because the example has `CHECK (score BETWEEN 0 AND 100)`, `-1` falls below every valid score. However, this turns `NULL` into a **sentinel dummy value in the sort expression**. If the value domain can contain negative numbers or changes later, that substitution can cause incorrect ordering.

When you want to clearly separate missing values from real values, `NULLS LAST` (where supported) or `CASE WHEN score IS NULL ...` usually expresses the intent more cleanly.

## 7. Sorting by Expressions, Hidden Columns, and Aliases

`ORDER BY` does not have to use a base column name. It can reference an expression or a result column alias.

### 7.1. Sorting by a Computed Expression

Suppose you want to prioritize higher scores, while viewing scores multiplied by 10:

~~~sql
SELECT
    member_id,
    full_name,
    score,
    score * 10 AS weighted_score
FROM lab_order_members_126
ORDER BY score * 10 DESC NULLS LAST, member_id ASC;
~~~

When `score IS NULL`, the expression `score * 10` is also `NULL`. With a uniform positive multiplier across all rows, the order by `score * 10` matches the order by `score`; this merely shows that **an expression can serve as a sort key**.

### 7.2. Sorting by a Result Column Alias

~~~sql
SELECT
    member_id,
    full_name,
    score * 10 AS weighted_score
FROM lab_order_members_126
ORDER BY weighted_score DESC NULLS LAST, member_id ASC;
~~~

In PostgreSQL, `ORDER BY` can use the alias `weighted_score` declared in the `SELECT` list. This avoids repeating the expression `score * 10` in the sort clause.

A **result column alias** differs from a **table alias**:

~~~sql
SELECT m.member_id, m.full_name, m.score AS exam_score
FROM lab_order_members_126 AS m
ORDER BY exam_score DESC NULLS LAST, m.member_id ASC;
~~~

`m` is a temporary name for the **table**, whereas `exam_score` is the name of the **result column**. They have different scopes and usages.

### 7.3. Sorting by a Column Not Included in SELECT

In a standard `SELECT` on PostgreSQL:

~~~sql
SELECT member_id, full_name
FROM lab_order_members_126
ORDER BY joined_on DESC, member_id ASC;
~~~

`joined_on` is not displayed, yet it still participates in determining the order. This keeps the output clean when viewers do not need to see every sorting criterion.

Cases involving `SELECT DISTINCT`, set operations such as `UNION`, or dialect-specific SQL rules place restrictions on which `ORDER BY` expressions are permitted. For example, PostgreSQL requires sort expressions in `SELECT DISTINCT` to appear in the `SELECT` list. Do not generalize simple-query hidden-column sorting to all query forms.

### 7.4. Sorting by Column Position: Readable but Fragile

PostgreSQL and many other engines support `ORDER BY 2 DESC, 1 ASC` to refer to the **second and first** columns in the `SELECT` list:

~~~sql
SELECT member_id, score
FROM lab_order_members_126
ORDER BY 2 DESC NULLS LAST, 1 ASC;
~~~

Here `2` means result column `score` and `1` means column `member_id`. However, simply reordering columns in `SELECT` silently changes the sorting semantics. In lessons and maintainable queries, prefer **meaningful column names or aliases**.

## 8. Combining ORDER BY with WHERE, GROUP BY, and LIMIT

### 8.1. Filter First, Sort the Result Set After

Requirement: view only members in the North region, highest score first:

~~~sql
SELECT member_id, full_name, region, score
FROM lab_order_members_126
WHERE region = 'North'
ORDER BY score DESC NULLS LAST, member_id ASC;
~~~

The result contains IDs **1, 2, 4, 7**. `WHERE` selects only the North region rows; `ORDER BY` sorts **the selected row set** by score and ID.

A common misconception is that “ORDER BY only returns the rows at the top of the table”. That is not true: `ORDER BY` only orders rows; it **does not limit the row count**. To take only the first few rows, you need `LIMIT`, `FETCH`, or `TOP` depending on the SQL dialect.

### 8.2. Sorting Groups After GROUP BY

Example counting members per region and ranking regions with more members first:

~~~sql
SELECT
    region,
    COUNT(*) AS member_count
FROM lab_order_members_126
GROUP BY region
ORDER BY member_count DESC, region ASC;
~~~

Result:

| region | member_count |
| --- | ---: |
| North | 4 |
| South | 4 |
| Central | 2 |

`COUNT(*)` produces one value per `region` group. `ORDER BY member_count DESC` puts larger groups first; `region ASC` breaks the tie between North and South when both have four members.

Here, `ORDER BY` is applied to the **post-aggregation result**, because the query has a `GROUP BY`. If sorting by another aggregate expression, you can write it directly such as `ORDER BY COUNT(*) DESC` where the dialect supports it.

## 9. ORDER BY and Pagination: A Deterministic Order Is Required

Pagination retrieves a slice of a larger list. For example, a user views three rows per page. In PostgreSQL, you can use `LIMIT` and `OFFSET`:

~~~sql
SELECT member_id, full_name, score, joined_on
FROM lab_order_members_126
ORDER BY
    score DESC NULLS LAST,
    joined_on ASC,
    member_id ASC
LIMIT 3 OFFSET 0;
~~~

**Page 1** contains IDs: **9, 2, 10**.

The next page skips the first three rows of that same ordering:

~~~sql
SELECT member_id, full_name, score, joined_on
FROM lab_order_members_126
ORDER BY
    score DESC NULLS LAST,
    joined_on ASC,
    member_id ASC
LIMIT 3 OFFSET 3;
~~~

**Page 2** contains IDs: **1, 5, 3**.

For page 3, `LIMIT 3 OFFSET 6` returns IDs **4, 6, 7**. Page 4 (`OFFSET 9`) has the remaining ID **8**.

| Page | `LIMIT` | `OFFSET` | IDs in order |
| ---: | ---: | ---: | --- |
| 1 | 3 | 0 | 9, 2, 10 |
| 2 | 3 | 3 | 1, 5, 3 |
| 3 | 3 | 6 | 4, 6, 7 |
| 4 | 3 | 9 | 8 |

Formula for 1-based page numbering:

~~~text
OFFSET = (page_number - 1) * page_size
~~~

This example illustrates how `ORDER BY` and pagination work together. In applications, `page_size` and `page_number` must be bounds-checked; unreasonable page sizes or offsets should not be permitted.

### 9.1. Why Must a Unique Key Be Added at the End of ORDER BY?

Suppose you only use:

~~~sql
ORDER BY score DESC NULLS LAST
LIMIT 3 OFFSET 3
~~~

Several members share a score of 90. If the order among them shifts across executions, a row can appear on one page during the first query and on another page during the next query. Appending `member_id ASC` at the end makes the order **deterministic for a fixed data state**, because `member_id` is unique.

Even with `joined_on` as a second criterion, it is still not enough: IDs 2 and 10 both scored 90 on `2026-07-20`; IDs 1 and 5 also both scored 90 on `2026-08-02`. The `member_id` key resolves these remaining ties.

**Important note:** adding a unique key eliminates **arbitrary ordering among tied rows**, but **does not freeze the dataset across page loads**. When a new member is added, deleted, or has their score updated between viewing page 1 and page 2, `OFFSET` pagination can still duplicate or skip rows because row positions shift. Systems need appropriate mechanisms such as a shared transaction snapshot or **keyset/cursor pagination** (*keyset pagination*) when strong consistency is required.

### 9.2. Limiting Rows Does Not Make Arbitrary Order Acceptable

~~~sql
-- May return 3 rows, without specifying what 'first 3 rows' means.
SELECT member_id, full_name
FROM lab_order_members_126
LIMIT 3;
~~~

With `LIMIT` and no `ORDER BY`, there is no basis for calling the three returned rows the “newest three members” or “top three scores”. You must define the sort criteria clearly before slicing pages.

## 10. ORDER BY in Subqueries and Final Output Scope

To request a **final output order**, place `ORDER BY` at the query level that returns results to the caller:

~~~sql
SELECT m.member_id, m.full_name, m.score
FROM (
    SELECT member_id, full_name, score
    FROM lab_order_members_126
    WHERE score IS NOT NULL
) AS m
ORDER BY m.score DESC, m.member_id ASC;
~~~

Writing `ORDER BY` inside a subquery is not a general guarantee that any outer query will automatically preserve that order. When the outer query performs further `JOIN`s, aggregations, or processing, the required order for the **final output** must still be specified in the outer `ORDER BY`.

Another case is a subquery with `ORDER BY ... LIMIT` to **select** “top N” rows before the outer query uses them. In that case, sorting in the subquery matters for **row selection**, while the final display order should still be declared separately.

## 11. Performance Considerations When Sorting by Multiple Columns

On small datasets, `ORDER BY` rarely causes trouble. With millions of rows, however, the database may have to gather many rows, sort in memory, or spill to temporary disk space. Combining multiple criteria, complex computations, and large `OFFSET` values can increase query latency.

In PostgreSQL, an index matching the key order can **assist** certain sorting queries:

~~~sql
-- Illustrates an index whose order matches the score / date / ID query.
CREATE INDEX lab_members_126_sort_idx
ON lab_order_members_126 (
    score DESC NULLS LAST,
    joined_on ASC,
    member_id ASC
);
~~~

The index above is a **real structural change** if executed. It can support a query such as:

~~~sql
SELECT member_id, full_name, score, joined_on
FROM lab_order_members_126
ORDER BY
    score DESC NULLS LAST,
    joined_on ASC,
    member_id ASC
LIMIT 20;
~~~

However, creating an index **does not guarantee** the optimizer will always use it. The execution plan also depends on filters, row counts, statistics, table-read costs, index type, and per-column sort directions. Each index also consumes storage and incurs write-maintenance overhead. On a 10-row practice table, PostgreSQL may well choose a sequential scan plus sort instead of using the index.

To inspect the plan without executing a side-effecting statement, PostgreSQL supports:

~~~sql
EXPLAIN
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY score DESC NULLS LAST, joined_on ASC, member_id ASC
LIMIT 3;
~~~

The plan is diagnostic information; it does not alter the ordering rules requested by `ORDER BY`. Note that `EXPLAIN ANALYZE` actually executes the query; only use it on operations permitted to run.

## 12. Differences Across SQL Database Systems

The idea of `ORDER BY cot_1 ASC, cot_2 DESC` is universal, but pagination syntax and default `NULL` placement can vary:

| DBMS | Multi-column sorting | Common pagination | Default NULL under ASC |
| --- | --- | --- | --- |
| PostgreSQL | `ORDER BY a ASC, b DESC` | `LIMIT n OFFSET m` or `OFFSET ... FETCH` | Usually last |
| MySQL | `ORDER BY a ASC, b DESC` | `LIMIT n OFFSET m` | Usually first |
| SQLite | `ORDER BY a ASC, b DESC` | `LIMIT n OFFSET m` | Usually first |
| SQL Server | `ORDER BY a ASC, b DESC` | `ORDER BY ... OFFSET m ROWS FETCH NEXT n ROWS ONLY` | Usually first |
| Oracle Database | `ORDER BY a ASC, b DESC` | `OFFSET m ROWS FETCH NEXT n ROWS ONLY` (modern versions) | Usually last |

PostgreSQL, SQLite, and modern Oracle support `NULLS FIRST` / `NULLS LAST` in appropriate sort contexts; mainstream MySQL and SQL Server versions do not support that syntax directly. Therefore, the `NULLS LAST` examples in this lesson must be adapted when switching database engines.

Pagination example in **SQL Server**:

~~~sql
SELECT member_id, full_name, score
FROM dbo.members
ORDER BY score DESC, member_id ASC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
~~~

The SQL Server snippet above illustrates syntax only and assumes a corresponding `dbo.members` table; it is **not** meant to be run directly against the PostgreSQL `lab_order_members_126` table.

In **MySQL**, an example typically looks like:

~~~sql
SELECT member_id, full_name, score
FROM members
ORDER BY score DESC, member_id ASC
LIMIT 3 OFFSET 3;
~~~

Check each system's table names, data characteristics, and `NULL` sorting behavior. To achieve identical behavior across engines, you can add an explicit `CASE WHEN ... IS NULL ...` expression as a sort criterion.

## 13. Common Mistakes

| Mistake or misconception | Why it is a problem | Better approach |
| --- | --- | --- |
| Querying without `ORDER BY` while relying on `INSERT` order | SQL makes no row-order guarantee on reads | Write `ORDER BY` matching display requirements |
| `ORDER BY score DESC` and assuming tied rows have a stable order | Tied keys are not disambiguated | Add secondary criteria, ending with a unique key when needed |
| `ORDER BY joined_on, score DESC` when “highest score first” is requested | Date criterion takes priority over score | `ORDER BY score DESC, joined_on ASC` |
| `ORDER BY region, score DESC` and thinking all columns are descending | `DESC` applies only to `score` | Specify direction explicitly for each criterion |
| `ORDER BY score DESC` and assuming `NULL` is last on PostgreSQL | `DESC` defaults to putting `NULL` first | `ORDER BY score DESC NULLS LAST` |
| `LIMIT 10` without ordering and calling it “top 10” | “Top” is undefined without criteria | Pair with an explicit `ORDER BY` |
| Using `LIMIT/OFFSET` with an order that has many ties | Pages can be unstable even on static data | Append a unique key to `ORDER BY` |
| Sorting date strings as free-form text | Alphabetical order may differ from chronological order | Store and sort using proper date/time types |
| Using `ORDER BY 2` in queries whose `SELECT` list changes often | Reordering columns silently alters the sort | Use column names or aliases |
| Putting `ORDER BY` only in a subquery and trusting the outer output keeps it | The outer query is free to re-process or reorder rows | Put `ORDER BY` in the outer query when final order matters |

## 14. Practice Exercises

Each exercise uses the 10 sample rows from Section 2. Write the SQL yourself and predict the resulting order or groups before checking the answer.

### Exercise 1 — Single Column Descending

Requirement: list `member_id` and `full_name` from largest ID to smallest ID.

**Answer:**

~~~sql
SELECT member_id, full_name
FROM lab_order_members_126
ORDER BY member_id DESC;
~~~

IDs in order: **10, 9, 8, 7, 6, 5, 4, 3, 2, 1**.

### Exercise 2 — Highest Score First, NULL Last, and No Ties

Requirement: highest score first, unscored members last, and smaller ID first if scores tie.

**Answer (PostgreSQL):**

~~~sql
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY score DESC NULLS LAST, member_id ASC;
~~~

IDs in order: **9, 1, 2, 5, 10, 3, 4, 6, 7, 8**.

### Exercise 3 — Three Criteria in Priority Order

Requirement: highest score first; if tied on score, earliest join date first; if tied on both score and date, smaller ID first; `NULL` last.

**Answer:**

~~~sql
SELECT member_id, full_name, score, joined_on
FROM lab_order_members_126
ORDER BY
    score DESC NULLS LAST,
    joined_on ASC,
    member_id ASC;
~~~

IDs in order: **9, 2, 10, 1, 5, 3, 4, 6, 7, 8**.

### Exercise 4 — Does Swapping Two Criteria Matter?

Compare:

~~~sql
-- Query A
SELECT member_id
FROM lab_order_members_126
ORDER BY score DESC NULLS LAST, joined_on ASC, member_id ASC;

-- Query B
SELECT member_id
FROM lab_order_members_126
ORDER BY joined_on ASC, score DESC NULLS LAST, member_id ASC;
~~~

**Answer:** the two queries can return rows in different orders. A prioritizes **score**, while B prioritizes **join date**. For instance, B places someone from `2026-07-20` ahead of someone from `2026-08-02` even if their score is lower. Merely changing the position of criteria changes the meaning.

### Exercise 5 — Paginating Three Rows per Page

Requirement: use the descending score, ascending date, ascending ID ordering from Exercise 3. Retrieve page 2 (1-based) with three rows per page.

**Answer:**

~~~sql
SELECT member_id, full_name, score
FROM lab_order_members_126
ORDER BY score DESC NULLS LAST, joined_on ASC, member_id ASC
LIMIT 3 OFFSET 3;
~~~

Resulting IDs: **1, 5, 3**. `OFFSET 3` skips the first three rows of the same ordering, then `LIMIT 3` takes three rows.

### Exercise 6 — Sorting Within Each Region

Requirement: ascending region; within the same region, descending score with `NULL` last; if tied on score, ascending ID.

**Answer:**

~~~sql
SELECT member_id, full_name, region, score
FROM lab_order_members_126
ORDER BY region ASC, score DESC NULLS LAST, member_id ASC;
~~~

The Central group has IDs 9, 10; the North group has 1, 2, 4, 7; the South group has 5, 3, 6, 8 (under the sample dataset's region name sort rules).

### Exercise 7 — Counting and Sorting Groups

Requirement: count members in each region, putting regions with more members first; if tied on member count, ascending region name.

**Answer:**

~~~sql
SELECT region, COUNT(*) AS member_count
FROM lab_order_members_126
GROUP BY region
ORDER BY member_count DESC, region ASC;
~~~

Result: North (4), South (4), Central (2). The second criterion breaks the tie between North and South when both have four members.

### Exercise 8 — Spotting the Bug in “Newest Date First”

Someone wrote:

~~~sql
SELECT member_id, joined_on
FROM lab_order_members_126
ORDER BY joined_on ASC, member_id ASC;
~~~

The actual requirement is “**newest** join date first; same date puts smaller ID first”.

**Answer:** change the direction of `joined_on` to `DESC`:

~~~sql
SELECT member_id, joined_on
FROM lab_order_members_126
ORDER BY joined_on DESC, member_id ASC;
~~~

The top ID is **6** (`2026-08-03`), followed by **1, 5, 9** (all on `2026-08-02`, ordered by ID), and then older dates.

## 15. Takeaways When Writing ORDER BY

- `ORDER BY cot ASC` sorts ascending; `ORDER BY cot DESC` sorts descending. If the direction is omitted, the default is usually ascending.
- With **multiple columns**, read criteria from **left to right**. Use the second column only when the first ties; use the third only when the first two tie.
- Commas separate criteria; each criterion can choose `ASC` or `DESC` independently.
- Account for **`NULL`**, as default placement and control syntax can differ across database systems.
- When results need a completely deterministic order, especially before `LIMIT`/`OFFSET`, add a unique key like `member_id` as the final criterion if earlier criteria can still tie.
- `ORDER BY` determines **how results are returned**, without physically reordering data or automatically limiting the row count.

When reading a query with multi-column `ORDER BY`, phrase it as a single sentence: **“Which column takes priority first, which column breaks ties next, and if they still tie, what determines the final order?”** Answering these three parts helps you write accurate SQL, explain results clearly, and build more reliable pagination.
