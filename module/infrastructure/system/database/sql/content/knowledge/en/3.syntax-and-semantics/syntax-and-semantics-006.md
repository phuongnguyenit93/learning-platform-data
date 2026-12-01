# Table Aliases, Column Aliases, and When They Can Be Used in SQL

> **Topic:** Database SQL → Syntax and Semantics  
> **Focus:** Understand the two kinds of aliases in SQL, their visibility scope, and why an alias works in one clause yet may be rejected in another.

## 1. Lesson Objectives

After completing this lesson, you will be able to:

- Distinguish **table aliases** from **column aliases** and know whether they change the underlying data structure.
- Define aliases using clear syntax and use them in JOINs, self-joins, subqueries, and reports.
- Explain **when** and **in which scope** an alias can be referenced: `FROM`, `JOIN ... ON`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, and `ORDER BY`.
- Recognize errors caused by using column aliases too early, name collisions, out-of-scope aliases, and SQL dialect differences.
- Rewrite queries using the base expression, a subquery, or a CTE when you need to reuse a named result.
- Distinguish the **logical processing order** of a query from the physical execution order a query optimizer may choose.

## 2. What Is an Alias?

An **alias** is a temporary name given by an SQL author to a table, intermediate data source, or column expression **within the scope of a single query**.

Imagine a table stored in the database named **khach_hang**, which you want to refer to concisely as **k** when joining multiple tables. Or suppose **tong_tien** is computed into a reporting metric named **doanh_thu**. Those are two distinct uses of an alias.

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang AS ten_hien_thi
FROM khach_hang AS k;
~~~

Here:

- **k** is a table alias for **khach_hang**.
- **ten_hien_thi** is a column alias for the expression **k.ten_khach_hang**.
- **AS** explicitly expresses the intent to assign an alias.
- The query does not rename the **khach_hang** table or the **ten_khach_hang** column in the database.

**An alias differs from physically renaming data.** Renaming tables or columns in a schema generally requires DDL such as `ALTER TABLE`, with DBMS-specific syntax; an alias has meaning only inside the SQL statement or query object where it is defined.

### 2.1. Data Model Used Throughout

Suppose a sales database contains:

**Table khach_hang**

| ma_khach_hang | ten_khach_hang | thanh_pho |
|---:|---|---|
| 1 | An | Hà Nội |
| 2 | Bình | TP.HCM |
| 3 | Chi | Đà Nẵng |

**Table don_hang**

| ma_don_hang | ma_khach_hang | trang_thai | tong_tien |
|---:|---:|---|---:|
| 101 | 1 | PAID | 200000 |
| 102 | 1 | CANCELLED | 900000 |
| 103 | 2 | PAID | 300000 |
| 104 | 2 | PAID | 100000 |

These values are for illustration only; you do not need to create data in a real DBMS to follow this lesson. Customer Chi has no orders yet.

## 3. Table Aliases: Naming a Data Source in FROM

### 3.1. Basic Syntax

Two common ways to write it are:

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang AS k;
~~~

~~~sql
SELECT k.ma_khach_hang, k.ten_khach_hang
FROM khach_hang k;
~~~

When querying multiple tables, authors typically pick short, intuitive aliases:

~~~sql
SELECT
    k.ten_khach_hang,
    d.ma_don_hang,
    d.tong_tien
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

**k** refers to the current row from the customer table; **d** refers to the row from the order table. Writing **d.ma_khach_hang = k.ma_khach_hang** clearly indicates that two identically named columns belong to different sources.

Some DBMSs differ regarding the `AS` keyword on table aliases. For example, traditional Oracle Database versions use **FROM khach_hang k**; PostgreSQL, MySQL, SQL Server, and SQLite generally accept **FROM khach_hang AS k** as well. When writing cross-DBMS SQL, always check your target DBMS and version, especially for DDL or DML syntax.

### 3.2. Using the Original Table Name After Assigning an Alias?

Examine this query:

~~~sql
SELECT khach_hang.ten_khach_hang
FROM khach_hang k;
~~~

In many DBMSs, this query fails because **khach_hang** in `FROM` was declared under the reference name **k**. From that point onward, the rest of the query block must reference that source via **k**.

The correct and consistent form:

~~~sql
SELECT k.ten_khach_hang
FROM khach_hang k;
~~~

This does not mean the physical table was renamed. Only the **name used to reference the source within the query block** has changed.

**Practical rule:** once you declare an alias for a table, use that alias consistently to qualify every column that needs disambiguation.

### 3.3. When to Use Table Aliases?

Table aliases are especially helpful when:

- Joining multiple tables that share column names, such as **ma_khach_hang** appearing in both tables.
- You want concise SQL while keeping each column's source explicit.
- A table appears multiple times in the same query, such as an employee table joined to itself.
- Using derived tables, CTEs, or correlated subqueries.

Even when reading a single table, using an alias is still valid:

~~~sql
SELECT k.*
FROM khach_hang k
WHERE k.thanh_pho = 'Hà Nội';
~~~

**k.\*** selects all columns from source `k`. In real projects, explicitly listing needed columns is usually easier to maintain than `SELECT *` because table schemas can evolve.

## 4. Column Aliases: Naming Result Values

### 4.1. Renaming Output Column Headers

~~~sql
SELECT
    ma_khach_hang AS ma,
    ten_khach_hang AS ho_ten,
    thanh_pho AS dia_chi_thanh_pho
FROM khach_hang;
~~~

The output columns will be named **ma**, **ho_ten**, and **dia_chi_thanh_pho**. The original columns in the table keep their existing names.

Many DBMSs allow omitting `AS`:

~~~sql
SELECT
    ma_khach_hang ma,
    ten_khach_hang ho_ten
FROM khach_hang;
~~~

However, **AS** helps readers distinguish an alias from other parts of an expression and is generally the clearer choice for column aliases.

### 4.2. Naming Computed Expressions

~~~sql
SELECT
    d.ma_don_hang,
    d.tong_tien,
    d.tong_tien * 0.10 AS phi_dich_vu,
    d.tong_tien * 1.10 AS tong_sau_phi
FROM don_hang d;
~~~

The names **phi_dich_vu** and **tong_sau_phi** are column names in the result set. No physical columns are added to the **don_hang** table.

### 4.3. Naming Aggregate Values

~~~sql
SELECT
    d.ma_khach_hang,
    COUNT(*) AS so_don_hang,
    SUM(d.tong_tien) AS tong_gia_tri
FROM don_hang d
WHERE d.trang_thai = 'PAID'
GROUP BY d.ma_khach_hang;
~~~

Result based on the sample data:

| ma_khach_hang | so_don_hang | tong_gia_tri |
|---:|---:|---:|
| 1 | 1 | 200000 |
| 2 | 2 | 400000 |

Assigning aliases to aggregate expressions makes results easier for the application layer or reporting screens to consume. However, **an output name does not automatically become a variable callable in every clause within the same query block**.

## 5. What Does "When It Can Be Used" Mean?

SQL is a **declarative language**: the author describes the desired result, and the DBMS decides how to fetch the data. Consequently, textual order in a statement does not equal logical processing order.

For example, **SELECT** appears first in the statement, yet in the logical model, the DBMS must identify data sources and filter rows before producing the output column list.

A common mental model for this sequence is:

~~~text
1. FROM: identify data sources and table aliases
2. JOIN / ON: combine sources and evaluate join conditions
3. WHERE: filter individual rows before grouping
4. GROUP BY: form groups
5. HAVING: filter groups
6. SELECT: evaluate expressions and output column names
7. DISTINCT: eliminate duplicate result rows (if present)
8. ORDER BY: sort results
9. OFFSET / FETCH or LIMIT: skip and limit row count (if present)
~~~

This is a **logical processing model for understanding reference scope**, not a step-by-step description of physical query-engine operations. Window functions, set operations like `UNION`, subqueries, and individual dialects have their own detailed rules; the optimizer can reorder internal computations as long as statement semantics are preserved.

**Key consequences:**

- **Table aliases** are declared in `FROM`, so they can be referenced in subsequent clauses within that source's scope, such as `ON`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, and `ORDER BY`.
- **Column aliases** are created for `SELECT` output. Within the same query block, they are usually usable in `ORDER BY`, but **cannot be assumed usable in `WHERE`, `JOIN ... ON`, `GROUP BY`, `HAVING`, or another `SELECT` expression**.
- Some DBMSs offer **extensions** allowing column aliases in earlier clauses. Treat these extensions as dialect-specific behavior and avoid them when portability is required.

### 5.1. Quick Reference Table

| Clause | Can Use Declared In-Scope Table Aliases? | Can Use Column Aliases from the Same SELECT? |
|---|---|---|
| FROM | Declared here; special rules apply across sibling sources in FROM | No |
| JOIN ... ON | Yes, for sources in scope of the current JOIN | Typically no |
| WHERE | Yes | Typically no |
| GROUP BY | Yes | Depends on DBMS/version; do not assume |
| HAVING | Yes | Depends on DBMS; do not assume |
| SELECT | Yes | Typically cannot use a newly declared alias to compute another column in the same list |
| ORDER BY | Yes | Yes, if the output name causes no conflict and matches DBMS syntax |
| Outer query wrapping a subquery | Sees only columns/sources projected by the subquery | Can be used like normal column names of the subquery source |

Notice the phrase **"within the same query block"**. A column alias unusable in its own `SELECT`'s `WHERE` works normally in an **outer query's** `WHERE`, once the inner query's result becomes a data source.

## 6. Why Are Column Aliases Usually Disallowed in WHERE?

This is a very common error:

~~~sql
-- Usually fails: tong_sau_phi is not yet an input column name for WHERE.
SELECT
    d.ma_don_hang,
    d.tong_tien * 1.10 AS tong_sau_phi
FROM don_hang d
WHERE tong_sau_phi >= 330000;
~~~

In the logical model, **WHERE** filters rows before `SELECT` output aliases are defined. PostgreSQL, MySQL, SQL Server, and Oracle Database normally forbid referencing `SELECT` aliases in `WHERE`.

There are at least three valid ways to rewrite this as intended.

### Approach 1: Repeat the Expression in WHERE

~~~sql
SELECT
    d.ma_don_hang,
    d.tong_tien * 1.10 AS tong_sau_phi
FROM don_hang d
WHERE d.tong_tien * 1.10 >= 330000;
~~~

Easy to read for short expressions. However, if the expression is complex, repeating it hurts maintainability; in particular, never blindly repeat non-deterministic expressions or expressions with side effects.

### Approach 2: Use a Derived Table

~~~sql
SELECT
    x.ma_don_hang,
    x.tong_sau_phi
FROM (
    SELECT
        d.ma_don_hang,
        d.tong_tien * 1.10 AS tong_sau_phi
    FROM don_hang d
) x
WHERE x.tong_sau_phi >= 330000;
~~~

In the **inner** query block, **tong_sau_phi** is an output column alias. Once the entire inner result becomes source **x** in the **outer** query block's `FROM`, **x.tong_sau_phi** is a valid input column for the outer `WHERE`.

### Approach 3: Use a CTE (Common Table Expression)

~~~sql
WITH gia_tri_sau_phi AS (
    SELECT
        d.ma_don_hang,
        d.tong_tien * 1.10 AS tong_sau_phi
    FROM don_hang d
)
SELECT
    g.ma_don_hang,
    g.tong_sau_phi
FROM gia_tri_sau_phi g
WHERE g.tong_sau_phi >= 330000;
~~~

A CTE names an intermediate result set, which helps when queries have multiple steps. The **CTE name** and **column aliases inside the CTE** are related but distinct concepts: the CTE defines a data source that subsequent query blocks can reference.

**Do not assume a CTE always executes or materializes intermediate data before the outer query.** The optimizer may inline, materialize, or plan it differently depending on the DBMS and version. Here, the CTE primarily makes name scoping clear.

### A Confusing Exception: SQLite

SQLite permits referencing `SELECT` aliases in `WHERE` and certain `ON` expressions as an extension, but this is not highly portable SQL. If an alias shares the same name as a base column, name-resolution rules can also yield unexpected results. For cross-DBMS SQL, repeat the base expression or use a subquery/CTE as shown above.

## 7. GROUP BY: Can Column Aliases Be Used?

Consider grouping orders into two value tiers and counting orders per tier.

A readable yet **dialect-dependent** way to write this is:

~~~sql
SELECT
    CASE
        WHEN d.tong_tien >= 300000 THEN 'LON'
        ELSE 'NHO'
    END AS nhom_gia,
    COUNT(*) AS so_don
FROM don_hang d
GROUP BY nhom_gia;
~~~

Some DBMSs, such as common versions of PostgreSQL and MySQL, accept `GROUP BY` on a column alias. However, SQL Server and older Oracle Database versions such as Oracle 19c do not allow this reference in `GROUP BY`. Newer Oracle releases added certain support; check your actual version.

To reduce dialect dependency, repeat the **grouping expression**:

~~~sql
SELECT
    CASE
        WHEN d.tong_tien >= 300000 THEN 'LON'
        ELSE 'NHO'
    END AS nhom_gia,
    COUNT(*) AS so_don
FROM don_hang d
GROUP BY
    CASE
        WHEN d.tong_tien >= 300000 THEN 'LON'
        ELSE 'NHO'
    END;
~~~

When the expression is long, compute it in an inner query block first and group in the outer query block:

~~~sql
WITH don_duoc_phan_nhom AS (
    SELECT
        d.ma_don_hang,
        CASE
            WHEN d.tong_tien >= 300000 THEN 'LON'
            ELSE 'NHO'
        END AS nhom_gia
    FROM don_hang d
)
SELECT
    x.nhom_gia,
    COUNT(*) AS so_don
FROM don_duoc_phan_nhom x
GROUP BY x.nhom_gia
ORDER BY x.nhom_gia;
~~~

With the sample data, tier **LON** has two orders (102, 103); tier **NHO** has two orders (101, 104). To count only paid orders, add a `WHERE` filter for status **PAID** inside the CTE; that condition is a business requirement, not an alias rule.

### GROUP BY by Column Position

Some DBMSs allow:

~~~sql
SELECT
    d.ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang d
GROUP BY 1;
~~~

Here, `1` can be interpreted as the first expression in the `SELECT` list, but **not every engine** permits this, and positional semantics can vary by product. Beyond portability, adding or reordering `SELECT` columns easily breaks positional `GROUP BY`. For maintainable SQL, prefer explicit column names or expressions.

## 8. HAVING: Aggregate Aliases Are Not Always Usable

In the logical model, **HAVING** filters **groups** after `GROUP BY`. A frequent question is whether alias **so_don** can be referenced in `HAVING`.

~~~sql
-- DBMS-dependent: some engines reject so_don in HAVING.
SELECT
    d.ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang d
GROUP BY d.ma_khach_hang
HAVING so_don >= 2;
~~~

MySQL and SQLite have cases where output aliases are allowed in `HAVING`. PostgreSQL, SQL Server, and many Oracle versions reject this in a standard query.

For broader compatibility, write the aggregate function directly:

~~~sql
SELECT
    d.ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang d
GROUP BY d.ma_khach_hang
HAVING COUNT(*) >= 2;
~~~

If business logic requires multi-step filtering on aggregated results, place the grouping inside a CTE and filter the alias in the outer query block's `WHERE`:

~~~sql
WITH thong_ke_khach AS (
    SELECT
        d.ma_khach_hang,
        COUNT(*) AS so_don
    FROM don_hang d
    GROUP BY d.ma_khach_hang
)
SELECT t.ma_khach_hang, t.so_don
FROM thong_ke_khach t
WHERE t.so_don >= 2;
~~~

In both approaches, the condition of 2 or more orders must be understood as filtering after counting; they differ only in where the expression sits and how names are scoped.

**Distinguish WHERE and HAVING:**

- `WHERE` selects **input rows** entering the grouping step.
- `HAVING` selects **output groups** after grouping.
- `SELECT` output column aliases in the same query block do not alter that rule.

## 9. ORDER BY: Where Column Aliases Are Most Commonly Used

Example:

~~~sql
SELECT
    d.ma_don_hang,
    d.tong_tien * 1.10 AS tong_sau_phi
FROM don_hang d
ORDER BY tong_sau_phi DESC;
~~~

Because `ORDER BY` sorts output rows, most DBMSs allow **tong_sau_phi** directly in the `ORDER BY` clause of the query block that defines it.

Similarly with aggregate functions:

~~~sql
SELECT
    d.ma_khach_hang,
    SUM(d.tong_tien) AS tong_chi
FROM don_hang d
WHERE d.trang_thai = 'PAID'
GROUP BY d.ma_khach_hang
ORDER BY tong_chi DESC, d.ma_khach_hang ASC;
~~~

Here, **tong_chi** is the result column alias of `SUM`. `ORDER BY` remains valid even when `GROUP BY` disallows that alias, because the two clauses follow different rules.

### 9.1. Aliases Inside Complex ORDER BY Expressions

Some DBMSs allow an output alias only as a standalone name in `ORDER BY`, not embedded inside a new expression. For example, in PostgreSQL, distinguish:

~~~sql
-- Valid:
SELECT d.tong_tien * 1.10 AS tong_sau_phi
FROM don_hang d
ORDER BY tong_sau_phi;
~~~

~~~sql
-- Can fail in PostgreSQL:
SELECT d.tong_tien * 1.10 AS tong_sau_phi
FROM don_hang d
ORDER BY tong_sau_phi + 1000;
~~~

If you need to sort by a further expression on an alias, compute it in a derived table or CTE and reference the outer input column, or write out the full expression explicitly in `ORDER BY`.

### 9.2. When an Alias Shares a Name with an Input Column

Suppose a table has base column **tong_tien**, yet the query assigns alias **tong_tien** to a different expression:

~~~sql
SELECT
    d.tong_tien * 1.10 AS tong_tien
FROM don_hang d
ORDER BY tong_tien;
~~~

In some DBMSs, **ORDER BY tong_tien** resolves preferentially to the output column, whereas in `GROUP BY`, the same name may resolve preferentially to the input column. This causes bugs or inconsistent behavior across engines.

To avoid ambiguity, **do not reuse an existing column name as an alias for a differently computed expression**. Choose a fresh alias like **tong_sau_phi** and qualify the original column as **d.tong_tien** when needed.

### 9.3. ORDER BY Is Not Deterministic Without a Tie-Breaker

If multiple orders have equal **tong_sau_phi**, their relative order can still vary. For reports or pagination requiring deterministic ordering:

~~~sql
SELECT
    d.ma_don_hang,
    d.tong_tien * 1.10 AS tong_sau_phi
FROM don_hang d
ORDER BY tong_sau_phi DESC, d.ma_don_hang ASC;
~~~

**ma_don_hang** acts as a tie-breaker sort key, assuming it is a unique key.

## 10. Can a Column Alias Be Reused Immediately Inside the Same SELECT?

Try writing:

~~~sql
-- Usually invalid: tien_cong_phi is not yet a defined name to reference.
SELECT
    d.tong_tien * 0.10 AS tien_cong_phi,
    d.tong_tien + tien_cong_phi AS can_thanh_toan
FROM don_hang d;
~~~

Many DBMSs do not evaluate the `SELECT` list as a left-to-right sequence of variable assignments. The alias **tien_cong_phi** does not become a variable usable in the next `SELECT` expression.

Simple solution:

~~~sql
SELECT
    d.tong_tien * 0.10 AS tien_cong_phi,
    d.tong_tien + d.tong_tien * 0.10 AS can_thanh_toan
FROM don_hang d;
~~~

If the expression is long, compute it as a column in an inner query:

~~~sql
WITH gia_tri_phi AS (
    SELECT
        d.ma_don_hang,
        d.tong_tien,
        d.tong_tien * 0.10 AS tien_cong_phi
    FROM don_hang d
)
SELECT
    g.ma_don_hang,
    g.tien_cong_phi,
    g.tong_tien + g.tien_cong_phi AS can_thanh_toan
FROM gia_tri_phi g;
~~~

Language extensions differ in behavior. When writing portable SQL across systems, **do not rely on reusing a column alias within the same `SELECT` that defines it**.

## 11. Scope of Table Aliases

### 11.1. Table Aliases Do Not Exist Outside Their Declaring Query

~~~sql
SELECT k.ma_khach_hang
FROM khach_hang k;
~~~

A subsequent standalone `SELECT` statement does not know what **k** is:

~~~sql
-- There is no FROM khach_hang k, so k is not declared in this query block.
SELECT k.ten_khach_hang
FROM khach_hang;
~~~

Think of an alias as a **local name inside one query block**, not a global variable or permanent table rename.

### 11.2. Aliases in JOINs Must Be Declared on In-Scope Sources

~~~sql
SELECT
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

The `ON` condition can reference **k** and **d** because both are inputs to the JOIN being evaluated.

Do not reference an alias of a table that is not yet in scope for the current `JOIN` expression:

~~~sql
-- Broken example: in the first ON, p has not been joined yet.
SELECT
    k.ten_khach_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = p.ma_khach_hang
JOIN phieu_van_chuyen p
    ON p.ma_don_hang = d.ma_don_hang;
~~~

Assume table **phieu_van_chuyen** exists with the columns above. **p** is declared in the second `JOIN`, so it is not among the two sources of the first `JOIN`. The fix is to move conditions to the matching `JOIN` and sources:

~~~sql
SELECT
    k.ten_khach_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
JOIN phieu_van_chuyen p
    ON p.ma_don_hang = d.ma_don_hang
WHERE p.ma_khach_hang = k.ma_khach_hang;
~~~

This example illustrates name scoping, not a schema recommendation that **phieu_van_chuyen** must store **ma_khach_hang**.

### 11.3. Self-Joining a Table: Distinguishing Two Roles Is Mandatory

Suppose table **nhan_vien(ma_nhan_vien, ho_ten, ma_quan_ly)** has `ma_quan_ly` referencing `ma_nhan_vien`.

~~~sql
SELECT
    nv.ho_ten AS nhan_vien,
    ql.ho_ten AS quan_ly
FROM nhan_vien nv
LEFT JOIN nhan_vien ql
    ON nv.ma_quan_ly = ql.ma_nhan_vien;
~~~

Table **nhan_vien** appears twice, playing two different roles:

- **nv** represents the employee row under inspection.
- **ql** represents the linked manager row.
- **nv.ho_ten** and **ql.ho_ten** come from the same physical column, yet belong to **two distinct table references**.

Without distinct aliases, SQL has no unambiguous way to tell these two roles apart in the `JOIN` condition.

### 11.4. Correlated Subqueries: Referencing Outer Aliases

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang
FROM khach_hang k
WHERE EXISTS (
    SELECT 1
    FROM don_hang d
    WHERE d.ma_khach_hang = k.ma_khach_hang
      AND d.trang_thai = 'PAID'
);
~~~

The subquery can reference **k.ma_khach_hang** from the outer query block. This is a **correlated subquery**: the inner condition references each row of the outer query.

- **k** belongs to the outer query block and is visible inside the subquery where permitted.
- **d** is declared inside the subquery and cannot automatically be referenced from the outer `SELECT`.
- Both aliases are **table aliases**, distinct from output column aliases.

Avoid reusing the same table alias across nesting levels unless truly necessary, because shadowing the outer source name can easily mislead readers about the correlation condition.

### 11.5. Subqueries in FROM: Distinguish from Correlated Subqueries

A derived table declared in `FROM` normally requires an alias so the outer query can reference it:

~~~sql
SELECT
    t.ma_khach_hang,
    t.tong_chi
FROM (
    SELECT
        d.ma_khach_hang,
        SUM(d.tong_tien) AS tong_chi
    FROM don_hang d
    WHERE d.trang_thai = 'PAID'
    GROUP BY d.ma_khach_hang
) t
WHERE t.tong_chi >= 300000;
~~~

Here:

- Table alias **d** exists only inside the subquery.
- Column alias **tong_chi** becomes a column in the subquery's output.
- Table alias **t** brings the subquery result into the outer query's scope.
- The outer query uses **t.tong_chi**, and cannot use **d.tong_tien** because `d` is out of scope.

One deeper point: a subquery sitting in `FROM` is **not automatically** allowed to reference aliases of sibling sources in the same `FROM` across all DBMSs. That kind of cross-reference typically uses **LATERAL** or **APPLY**, with varying syntax and support. Do not confuse it with subqueries inside `WHERE ... EXISTS`, where correlated references to the outer query block are standard.

## 12. CTEs, Table Names, and Aliases: Three Distinct Naming Layers

Consider this example:

~~~sql
WITH don_da_thanh_toan AS (
    SELECT
        d.ma_khach_hang,
        SUM(d.tong_tien) AS tong_chi
    FROM don_hang d
    WHERE d.trang_thai = 'PAID'
    GROUP BY d.ma_khach_hang
)
SELECT
    k.ten_khach_hang,
    t.tong_chi AS doanh_so
FROM khach_hang k
JOIN don_da_thanh_toan t
    ON t.ma_khach_hang = k.ma_khach_hang
ORDER BY doanh_so DESC, k.ma_khach_hang;
~~~

Distinctions:

| Name | Kind | Meaning and Scope |
|---|---|---|
| **don_hang** | Physical table name | Actual stored data source in the database |
| **d** | Table alias | Reference name for `don_hang` in the CTE's query block |
| **tong_chi** | Column alias | Output column name of `SUM` inside the CTE |
| **don_da_thanh_toan** | CTE name | Intermediate result-set name usable in the query block following `WITH` |
| **t** | CTE source alias | Reference name for the CTE source in the outer `FROM` |
| **doanh_so** | Column alias | Output name of `t.tong_chi` in the outer `SELECT` |

In the outer query's `WHERE` (if added), **t.tong_chi** is valid because it is an **input column coming from source `t`**; by contrast, **doanh_so** should not be used in the outer query's own `WHERE` because it is only an alias defined in the outer `SELECT` list.

Many beginners wonder: "If column aliases cannot be used in `WHERE`, why does `t.tong_chi` work?" Those are two different query blocks: **tong_chi already became an output column of the inner result before the outer query referenced it**.

## 13. Dialect Differences in Column Alias Usage

The following table reflects **typical behavior in a standard query block** where the alias does not collide with an input column name. It helps with reading and porting statements across DBMSs, not as a substitute for version-specific documentation.

| DBMS | SELECT Alias in WHERE | SELECT Alias in GROUP BY | SELECT Alias in HAVING | SELECT Alias in ORDER BY |
|---|---|---|---|---|
| PostgreSQL | No | Yes, with name-resolution limits | No | Yes |
| MySQL | No | Yes | Yes | Yes |
| SQL Server (T-SQL) | No | No | No | Yes |
| Oracle Database 19c | No | No | No | Yes |
| SQLite | Yes, as an extension | Yes | Yes in applicable contexts | Yes |

**Notes on versions and special cases:**

1. **Oracle Database** changed `GROUP BY` alias reference capabilities in newer releases such as the 23c/23ai line. When studying or maintaining applications, consult documentation for your exact deployed Oracle version rather than extrapolating from Oracle 19c.
2. **SQLite** accepts aliases in `WHERE` as a convenient extension, which can cause portability issues when migrating to another DBMS.
3. **MySQL** permits `SELECT` aliases in `HAVING`, but not in ordinary `WHERE`. Do not infer from `HAVING` support that an alias works in every clause.
4. Precedence rules between **input column names vs. output alias names** differ by clause and DBMS, especially in `GROUP BY`, `ORDER BY`, and `HAVING`.
5. Constructs involving **window functions, `DISTINCT`, set queries, and delimited identifiers** carry additional constraints.

**More portable writing style:** use `FROM`/`JOIN` to declare table aliases; define column aliases in `SELECT`; use column aliases in `ORDER BY` when unambiguous; and in `WHERE`, `GROUP BY`, and `HAVING`, use input columns/expressions or move computed values into an inner query block.

## 14. Common Name-Resolution Errors

### 14.1. Failing to Qualify Shared Column Names Across Two Tables

~~~sql
-- Error-prone: ma_khach_hang exists in both tables.
SELECT ma_khach_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

Fix:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

### 14.2. Duplicate Alias Names

~~~sql
-- Two sources sharing alias k in one FROM cause ambiguity/errors.
SELECT k.ma_khach_hang
FROM khach_hang k
JOIN don_hang k
    ON k.ma_khach_hang = k.ma_khach_hang;
~~~

Fix with two distinct aliases:

~~~sql
SELECT k.ma_khach_hang, d.ma_don_hang
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

Similarly, giving two output columns the same alias may be accepted by some DBMSs, yet makes results awkward to consume and can make `ORDER BY` ambiguous:

~~~sql
-- Avoid because output names collide:
SELECT
    d.ma_don_hang AS gia_tri,
    d.tong_tien AS gia_tri
FROM don_hang d;
~~~

### 14.3. Column Aliases Colliding with Keywords or Containing Spaces

~~~sql
-- Display column names with spaces may require DBMS-specific quotes.
SELECT d.tong_tien AS "Total Amount"
FROM don_hang d;
~~~

Double quotes are part of standard SQL identifier syntax, though DBMSs have their own conventions: PostgreSQL/Oracle typically use double quotes; SQL Server can also use square brackets; MySQL defaults to backticks and has an `ANSI_QUOTES` mode.

When writing SQL for multiple DBMSs, prefer simple aliases such as:

~~~sql
SELECT d.tong_tien AS tong_tien_hien_thi
FROM don_hang d;
~~~

For user-friendly display labels like "Total Amount", the application can format labels in the UI layer instead of relying on special SQL identifiers.

### 14.4. Treating an Alias Like a Reusable Variable Everywhere

~~~sql
-- Non-portable, usually fails:
SELECT
    tong_tien * 1.10 AS tong_sau_phi
FROM don_hang
WHERE tong_sau_phi >= 300000
GROUP BY tong_sau_phi
HAVING tong_sau_phi > 500000;
~~~

This query is also inconsistent in selecting row-level values while applying `GROUP BY`/`HAVING` without a clear aggregation requirement. Determine whether you are **filtering individual rows or filtering groups**, then choose the proper expression or query block. Adding `AS` cannot fix a structural mismatch.

### 14.5. Using an Alias Inside a Window Function's ORDER BY

~~~sql
-- Usually cannot use alias tong_sau_phi inside OVER(...) in the same SELECT:
SELECT
    d.tong_tien * 1.10 AS tong_sau_phi,
    ROW_NUMBER() OVER (
        ORDER BY tong_sau_phi DESC
    ) AS thu_hang
FROM don_hang d;
~~~

**ORDER BY inside OVER(...)** defines ordering for a window function; it is **not** the final `ORDER BY` of the entire query. Do not assume final `ORDER BY` alias rules apply inside every `OVER` expression.

Clearer version:

~~~sql
WITH don_sau_phi AS (
    SELECT
        d.ma_don_hang,
        d.tong_tien * 1.10 AS tong_sau_phi
    FROM don_hang d
)
SELECT
    x.ma_don_hang,
    x.tong_sau_phi,
    ROW_NUMBER() OVER (
        ORDER BY x.tong_sau_phi DESC, x.ma_don_hang ASC
    ) AS thu_hang
FROM don_sau_phi x;
~~~

If the final result also needs to be returned in rank order, append **ORDER BY thu_hang** at the end of the outer `SELECT`; ordering inside `OVER` does not guarantee final query output order.

## 15. Aliases with UNION and Set Queries

Suppose you need to combine customer IDs appearing in two sources:

~~~sql
SELECT
    k.ma_khach_hang AS ma
FROM khach_hang k
WHERE k.thanh_pho = 'Hà Nội'

UNION

SELECT
    d.ma_khach_hang AS ma_don
FROM don_hang d
WHERE d.trang_thai = 'PAID'

ORDER BY ma;
~~~

In many DBMSs, **result column names of a `UNION` are determined by the first `SELECT` branch**, so the trailing `ORDER BY` generally references output name **ma**, not **ma_don** from the second branch. Some engines also restrict `ORDER BY` expressions after `UNION`.

When complex calculations or filters must be applied to the combined result, wrap the entire set query inside a CTE:

~~~sql
WITH danh_sach_ma AS (
    SELECT k.ma_khach_hang AS ma
    FROM khach_hang k
    WHERE k.thanh_pho = 'Hà Nội'

    UNION

    SELECT d.ma_khach_hang AS ma
    FROM don_hang d
    WHERE d.trang_thai = 'PAID'
)
SELECT ds.ma
FROM danh_sach_ma ds
WHERE ds.ma >= 1
ORDER BY ds.ma;
~~~

Output aliases of individual `SELECT` branches and column names of the set-operation result must be understood in their proper scopes; never blindly apply single-`SELECT` `ORDER BY` rules to every set query.

## 16. Choosing Readable, Maintainable Aliases

| Scenario | Preferred Naming | Reason |
|---|---|---|
| Simple two-table JOIN | **k** for `khach_hang`, **d** for `don_hang` | Short yet clear roles in small queries |
| Multiple tables with similar names | **don**, **ct**, **sp**, or fuller names | Reduces abbreviation confusion |
| Self-join on employees | **nv**, **ql** | Reflects each reference's role |
| Fee calculation expression | **tien_phi**, **tong_sau_phi** | Expresses business meaning, distinct from raw data |
| Aggregation | **so_don**, **doanh_thu** | Aids reading results and `ORDER BY` |
| Aggregated subquery | **thong_ke**, **tong_theo_khach** | Easy to understand in the outer query block |
| Dynamic user-selected alias | Allow only validated names from an allowlist | SQL value parameters cannot directly replace identifiers |

Additional guidelines:

- Overly cryptic aliases like **a**, **b**, **c** are hard to follow in multi-table queries; prefer role-descriptive names.
- Overly long aliases bloat every line of SQL. Balance brevity and clarity.
- Avoid names matching keywords (`SELECT`, `ORDER`, `GROUP`, etc.), matching base column names with different meanings, or differing only in case.
- Do not rely on special casing or dialect-specific quotes without confirming the target DBMS.
- **Aliases do not persist data**, so never treat aliases as substitutes for intentionally computed and stored schema columns.

## 17. Comprehensive Example: Reporting Query with Proper Alias Scope

Requirement: "List every customer in the system, their total count of paid orders, and total paid amount, including customers with no orders. Only show customers with a total paid amount of at least 200,000, sorted by total amount descending."

A scope-clear solution:

~~~sql
WITH tong_hop AS (
    SELECT
        k.ma_khach_hang,
        k.ten_khach_hang,
        COUNT(d.ma_don_hang) AS so_don_da_thanh_toan,
        COALESCE(SUM(d.tong_tien), 0) AS tong_chi
    FROM khach_hang k
    LEFT JOIN don_hang d
        ON d.ma_khach_hang = k.ma_khach_hang
       AND d.trang_thai = 'PAID'
    GROUP BY
        k.ma_khach_hang,
        k.ten_khach_hang
)
SELECT
    t.ma_khach_hang,
    t.ten_khach_hang,
    t.so_don_da_thanh_toan,
    t.tong_chi AS doanh_thu
FROM tong_hop t
WHERE t.tong_chi >= 200000
ORDER BY doanh_thu DESC, t.ma_khach_hang ASC;
~~~

Result with the sample data:

| ma_khach_hang | ten_khach_hang | so_don_da_thanh_toan | doanh_thu |
|---:|---|---:|---:|
| 2 | Bình | 2 | 400000 |
| 1 | An | 1 | 200000 |

Name-by-name breakdown:

1. **k** and **d** are table aliases, valid inside the `SELECT` of CTE **tong_hop**.
2. **so_don_da_thanh_toan** and **tong_chi** are created in the CTE's `SELECT`, becoming columns of source **tong_hop**.
3. **t** is the table alias for source **tong_hop** in the outer query block.
4. **t.tong_chi** works in the outer `WHERE` because it is already an input column of source `t`.
5. **doanh_thu** is defined in the outer `SELECT` and referenced in the outer `ORDER BY`.
6. **d.trang_thai = 'PAID'** inside the `LEFT JOIN`'s `ON` preserves customers without paid orders prior to filtering total amount in the outer query.
7. Customer Chi does not appear because 0 is below 200,000; if the outer `WHERE` is removed, Chi appears with **so_don_da_thanh_toan = 0** and **tong_chi = 0**.

This report could also be written using `HAVING` with `SUM`/`COALESCE` if an intermediate query block is unnecessary. Here, the CTE highlights **when a computed output name becomes an input column for an outer query**.

## 18. Self-Practice Exercises

### Exercise 1: Identify Alias Types

Given the query:

~~~sql
SELECT
    k.ten_khach_hang AS nguoi_mua,
    d.tong_tien AS gia_tri_don
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang;
~~~

Identify the table aliases, column aliases, and actual table names.

<details>
<summary>Suggested Answer</summary>

- Table aliases: **k**, **d**.
- Column aliases: **nguoi_mua**, **gia_tri_don**.
- Actual tables: **khach_hang**, **don_hang**.
- No physical table or column is renamed.

</details>

### Exercise 2: Fix an Alias in WHERE

Fix the query below so it filters orders whose post-fee total exceeds 500,000:

~~~sql
SELECT
    ma_don_hang,
    tong_tien * 1.05 AS tong_sau_phi
FROM don_hang
WHERE tong_sau_phi > 500000;
~~~

<details>
<summary>Suggested Answer</summary>

Shortest way:

~~~sql
SELECT
    ma_don_hang,
    tong_tien * 1.05 AS tong_sau_phi
FROM don_hang
WHERE tong_tien * 1.05 > 500000;
~~~

Or use a CTE to produce column **tong_sau_phi** first, then filter in the outer `SELECT`.

</details>

### Exercise 3: GROUP BY and HAVING

Given the query:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang
HAVING so_don >= 2;
~~~

Is this statement guaranteed to run on SQL Server and PostgreSQL? Write a more portable version.

<details>
<summary>Suggested Answer</summary>

Do not assume **so_don** in `HAVING` is supported on SQL Server or PostgreSQL. Rewrite as:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang
HAVING COUNT(*) >= 2;
~~~

</details>

### Exercise 4: Subquery Scope

Which parts of the query below create aliases visible to the outer query?

~~~sql
SELECT x.ma_khach_hang, x.tong_chi
FROM (
    SELECT
        d.ma_khach_hang,
        SUM(d.tong_tien) AS tong_chi
    FROM don_hang d
    GROUP BY d.ma_khach_hang
) x
WHERE x.tong_chi > 100000;
~~~

Can the outer query reference **d.tong_tien** in `WHERE`?

<details>
<summary>Suggested Answer</summary>

**x** is the alias of the subquery result in `FROM`; **x.ma_khach_hang** and **x.tong_chi** are the two columns exposed by the subquery. **d** exists only inside the subquery, so the outer `WHERE` cannot use `d.tong_tien`.

</details>

### Exercise 5: Table Aliases in a Self-JOIN

Table **nhan_vien** stores employee IDs and manager IDs. Write a query showing each employee's name and their manager's name.

<details>
<summary>Suggested Answer</summary>

~~~sql
SELECT
    nv.ho_ten AS ten_nhan_vien,
    ql.ho_ten AS ten_quan_ly
FROM nhan_vien nv
LEFT JOIN nhan_vien ql
    ON ql.ma_nhan_vien = nv.ma_quan_ly;
~~~

The two aliases **nv** and **ql** represent two roles of the same table.

</details>

### Exercise 6: Distinguish Final ORDER BY from ORDER BY Inside OVER

Why should **tong_sau_phi** not be used inside `OVER` in this snippet?

~~~sql
SELECT
    tong_tien * 1.10 AS tong_sau_phi,
    ROW_NUMBER() OVER (ORDER BY tong_sau_phi DESC) AS stt
FROM don_hang;
~~~

<details>
<summary>Suggested Answer</summary>

`ORDER BY` inside `OVER` belongs to a window function expression evaluated in `SELECT`; it does not follow the output-alias reference rules of the final `ORDER BY`. Repeat the expression inside `OVER`, or compute **tong_sau_phi** in a CTE/subquery and reference that input column name in the outer query block.

</details>

## 19. Core Takeaways

- **Table aliases** name a **data source** in `FROM`; **column aliases** name an **output value** in `SELECT`.
- Aliases **do not rename physical data** and exist only within the **scope of the relevant query / query block**.
- Table aliases are generally usable in `ON`, `WHERE`, `GROUP BY`, `HAVING`, `SELECT`, and `ORDER BY` once their source is declared and in scope.
- Column aliases from **the same `SELECT`** are usually usable in the final `ORDER BY`, whereas use in `WHERE`, `GROUP BY`, `HAVING`, `JOIN ... ON`, and sibling `SELECT` expressions depends on dialect rules. In particular, **`WHERE` should not reference a newly created `SELECT` alias** when portability matters.
- When you need to reuse a column alias for further calculation or filtering, **move the expression into a subquery or CTE** so the alias becomes an input column of the outer query block.
- The **logical processing order** explains alias visibility, not the physical execution order guaranteed by the DBMS.
- For cross-DBMS SQL, avoid **duplicate names**, **ambiguous references**, **dialect-specific quoting**, and relying on dialect-specific alias exceptions.

**References for practical lookup:** sections on `SELECT`, output names, `GROUP BY`, `HAVING`, `ORDER BY`, subqueries, and table references in the official SQL documentation for PostgreSQL, MySQL, Microsoft SQL Server (Transact-SQL), Oracle Database, and SQLite. Always check your exact **version** and **configuration**, as alias support is not identical across all DBMSs.
