# View Updatability Conditions Across DBMSs in SQL

> **Module:** Database SQL  
> **Chapter:** Views and Intermediate Tables  
> **Lesson:** View Updatability Conditions Across DBMSs

A **view** is a SQL object that presents data through a named `SELECT` query. Views simplify queries, hide parts of table structure, provide a data interface for applications, and control how users access data. Yet when you write an `UPDATE`, `INSERT`, or `DELETE` directly **on a view**, a fundamental question arises:

**Can modifying a row in a view's `SELECT` result be translated by the DBMS into an unambiguous, valid modification on the underlying base table?**

Not every view is updatable. A view that merely filters columns from one table is often automatically updatable; a view that aggregates by department, joins multiple tables, computes new columns, or combines sets via `UNION` often cannot be updated directly. More importantly, **PostgreSQL, MySQL, SQL Server, Oracle, and SQLite do not share a single rule set or syntax**.

This lesson explains **updatable view** conditions, the role of **WITH CHECK OPTION**, **INSTEAD OF triggers**, updating through `JOIN` views, handling privileges and constraints, along with DBMS-specific examples and practice exercises.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **base tables**, **ordinary views**, **materialized/indexed views**, and **intermediate tables**.
- Explain that an "**updatable view**" means the ability to translate DML on the view into DML on real tables, not an automatic property of every `SELECT`.
- Predict when a simple view over **one table with direct columns** is typically automatically updatable.
- Recognize constructs that restrict updatability: **`GROUP BY`, aggregates, `DISTINCT`, `UNION`, `JOIN`, computed columns, window functions, `LIMIT`/`TOP`**, and other transformations.
- Distinguish **`UPDATE`**, **`INSERT`**, and **`DELETE`** capabilities, since a view may allow one operation while rejecting another.
- Use **WITH CHECK OPTION** to prevent updates/inserts from moving a row outside the view's filter.
- Distinguish **LOCAL** and **CASCADED CHECK OPTION** in systems that support them.
- Describe how to implement DML through **INSTEAD OF triggers** when a view is not automatically updatable.
- Compare the rules of **PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite**.
- Analyze the impact of **primary keys, foreign keys, `NOT NULL`, `CHECK`, permissions, triggers, and transactions**.
- Write safe queries from Java/JDBC, check affected row counts, and handle concurrency.
- Design a test suite to verify which columns a view can modify, under what conditions, and whether data integrity is preserved.

## 2. What Is a View? It Does Not Necessarily Store a Copy of Data

Suppose the **`nhan_vien`** table stores all employees. We create a view showing only active employees:

~~~sql
CREATE VIEW v_nhan_vien_active AS
SELECT
    ma_nv,
    ten_nv,
    ma_phong,
    luong,
    trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

Querying:

~~~sql
SELECT ma_nv, ten_nv, luong
FROM v_nhan_vien_active
ORDER BY ma_nv;
~~~

logically displays rows matching the filter from the base table. For an **ordinary view**, results are evaluated from underlying data at execution time (within the DBMS's transaction/snapshot context), rather than being stored as an independent physical copy inside the view.

When writing:

~~~sql
UPDATE v_nhan_vien_active
SET luong = luong + 1000000
WHERE ma_nv = 101;
~~~

the DBMS must identify **which row in `nhan_vien`** corresponds to the selected row in the view. If that mapping is unambiguous, the engine can apply the `UPDATE` to the base table.

### 2.1. What UPDATE through a view does NOT do

- Does not create a "copy" of employees solely inside the view.
- Does not alter the view's `SELECT` definition.
- Does not automatically guarantee the modified row still satisfies the view's `WHERE` clause, unless **CHECK OPTION** or an equivalent constraint is present.
- Does not bypass `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, or triggers on the base table.
- Does not grant write access if security policies forbid it.

**DML through a view is DML on real data**, when permitted by the DBMS and view definition.

## 3. Preparing Example Tables

The conceptual examples use two tables:

~~~sql
CREATE TABLE phong_ban (
    ma_phong VARCHAR(20) PRIMARY KEY,
    ten_phong VARCHAR(100) NOT NULL
);

CREATE TABLE nhan_vien (
    ma_nv INTEGER PRIMARY KEY,
    ten_nv VARCHAR(100) NOT NULL,
    ma_phong VARCHAR(20),
    luong DECIMAL(14, 2) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    ngay_vao DATE,
    CONSTRAINT fk_nv_phong
        FOREIGN KEY (ma_phong) REFERENCES phong_ban(ma_phong),
    CONSTRAINT ck_luong
        CHECK (luong >= 0)
);
~~~

Sample dataset:

| ma_nv | ten_nv | ma_phong | luong | trang_thai |
|---:|---|---|---:|---|
| 101 | An | IT | 12000000 | ACTIVE |
| 102 | Bình | IT | 15000000 | ACTIVE |
| 103 | Chi | HR | 11000000 | INACTIVE |
| 104 | Dũng | HR | 13000000 | ACTIVE |
| 105 | Hà | NULL | 10000000 | ACTIVE |

And departments:

| ma_phong | ten_phong |
|---|---|
| IT | Engineering |
| HR | Human Resources |

Different DBMSs vary in type names, identity syntax, keys, DDL, and transactions. These tables are meant to clarify data relationships. When practicing, use a **test** database and verify the exact version you are running.

**Lesson convention:** `UPDATE` examples are interpreted independently against the initial dataset unless sequential changes are noted.

## 4. Three Questions to Distinguish When Running DML Through a View

When saying "a view is updatable," separate three distinct capabilities:

1. **`UPDATE`** — modifying values of a base row exposed by the view.
2. **`INSERT`** — inserting a row through the view so the DBMS knows every required column of the base table.
3. **`DELETE`** — deleting the base row corresponding to a row in the view.

A view might allow **`UPDATE` on some columns** while **forbidding `INSERT`** because it omits a required column that has no `DEFAULT` on the base table.

For example, suppose a view exposes only **`ma_nv, ten_nv`** from `nhan_vien`, while the base table requires **`luong NOT NULL`** and **`trang_thai NOT NULL`**. If neither required column has a `DEFAULT`, an `INSERT` through the view supplying only `ma_nv, ten_nv` fails even though `UPDATE ten_nv` succeeds.

Similarly, a computed column in a view can be **readable** yet **cannot be targeted by `SET`**.

### 4.1. "Updatable view" does not mean every DML operation is valid

Evaluate separately:

- Does the view support `UPDATE`?
- Can column **`luong`** be modified?
- Does the view support `INSERT`?
- Can rows be inserted using only the exposed columns?
- Is `DELETE` permitted?
- Do constraints, triggers, or privileges impose further restrictions?

Never treat "this view is updatable" as a blanket guarantee that every DML statement will succeed.

## 5. Core Condition: Mapping One View Row to One Base Row

In the simplest case, a DBMS can auto-update a view if:

- The view references **one table** or an underlying view that the DBMS knows how to update.
- One row in the view corresponds to **one definite row** in the base table.
- Columns being modified in `SET` are **direct references** to updatable base-table columns.
- The view definition contains no transformations that prevent an unambiguous reverse mapping.
- The base table and transaction permit the operation.

Simple example:

~~~sql
CREATE VIEW v_luong_active AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

If the DBMS supports **simple auto-updatable views**, you can run:

~~~sql
UPDATE v_luong_active
SET luong = 14000000
WHERE ma_nv = 101;
~~~

Row 101 in `nhan_vien` gets the updated salary, and subsequent queries on the view reflect the new value.

### 5.1. Mapping capability is not merely "having a primary key in SELECT"

Some systems can update direct columns of a simple view even when the primary key is omitted from the `SELECT` list, because the DBMS still tracks underlying row identities in the execution plan. However, in application design, including a **stable identifier** in the view is good practice for writing safe `WHERE` clauses and verifying affected rows.

In `JOIN` views, things are trickier: one employee can appear multiple times if the joined table is not one-to-one; in that case mapping and updatability face DBMS-specific limits.

## 6. Updating Through a View with a WHERE Clause

Consider:

~~~sql
CREATE VIEW v_nhan_vien_active AS
SELECT ma_nv, ten_nv, ma_phong, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

The statement:

~~~sql
UPDATE v_nhan_vien_active
SET luong = luong + 1000000
WHERE ma_phong = 'IT';
~~~

logically updates rows matching:

~~~text
trang_thai = 'ACTIVE'
AND ma_phong = 'IT'
~~~

in the base table, assuming the DBMS permits view updates.

In the initial data: An and Bình qualify; Chi does not (`INACTIVE`), and Dũng does not (`HR`).

### 6.1. Two layers of conditions

Think of it as:

~~~text
View condition:   trang_thai = 'ACTIVE'
UPDATE condition: ma_phong = 'IT'
Both conditions jointly select the target rows
~~~

How the DBMS rewrites the statement, checks privileges, and fires triggers is product-specific. This is the **logical semantics**, not an execution-plan promise.

### 6.2. Updating a row not visible in the view

~~~sql
UPDATE v_nhan_vien_active
SET luong = 17000000
WHERE ma_nv = 103;
~~~

Employee 103 is `INACTIVE`, so that row is not in the view. Under simple view semantics, this statement does not select row 103 for update. It **does not bypass the view's filter** just because you know the base row's key.

### 6.3. An UPDATE without WHERE is still dangerous

~~~sql
UPDATE v_nhan_vien_active
SET luong = luong * 1.10;
~~~

updates **every `ACTIVE` employee** exposed by the view, not just one person. A `WHERE` clause inside the view definition does not replace scoping the **business target** of your `UPDATE` statement.

## 7. A Row Can "Disappear" from a View After an UPDATE

Suppose a view displays `ACTIVE` employees:

~~~sql
CREATE VIEW v_active AS
SELECT ma_nv, ten_nv, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

On systems allowing simple view updates:

~~~sql
UPDATE v_active
SET trang_thai = 'INACTIVE'
WHERE ma_nv = 101;
~~~

If the view **lacks `WITH CHECK OPTION`**, many DBMSs permit this update. Base row 101 becomes `INACTIVE` and **no longer appears** in the next `SELECT` from `v_active`.

This is not inherently a bug; some systems deliberately use a view to perform state transitions. However, when a view is meant as an **interface restricted to rows that remain within the `ACTIVE` set**, this behavior violates the rule.

The standard SQL solution is **`WITH CHECK OPTION`**.

## 8. WITH CHECK OPTION: Keeping Modified Rows Within View Scope

General pattern:

~~~sql
CREATE VIEW v_active_checked AS
SELECT ma_nv, ten_nv, trang_thai, luong
FROM nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CHECK OPTION;
~~~

In DBMSs supporting this syntax where the view is updatable, `CHECK OPTION` requires the row **after `INSERT`/`UPDATE` through the view** to continue satisfying the view's filter.

Valid example:

~~~sql
UPDATE v_active_checked
SET luong = luong + 1000000
WHERE ma_nv = 101;
~~~

The row stays `ACTIVE`, so it is permitted if other constraints pass.

Invalid example:

~~~sql
UPDATE v_active_checked
SET trang_thai = 'INACTIVE'
WHERE ma_nv = 101;
~~~

Because the resulting row no longer satisfies **`trang_thai = 'ACTIVE'`**, a DBMS enforcing `CHECK OPTION` **rejects** the operation.

### 8.1. CHECK OPTION evaluates the new row, not just the old row

When updating a view, the DBMS already knows the old row belonged to the view. `CHECK OPTION` verifies whether **the post-change row** still belongs to the view.

If the view condition is:

~~~sql
WHERE trang_thai = 'ACTIVE'
  AND luong >= 10000000
~~~

then lowering an employee's salary to 9000000 is also rejected by `CHECK OPTION`, because that row would leave the view even though `trang_thai` remains `ACTIVE`.

### 8.2. CHECK OPTION and NULL

In SQL, the predicate:

~~~sql
WHERE trang_thai = 'ACTIVE'
~~~

matches only `TRUE`. Setting `trang_thai = NULL` evaluates to `UNKNOWN`, so the row cannot remain in the view. `CHECK OPTION` does not treat `UNKNOWN` as `TRUE` (in addition, the base column's `NOT NULL` constraint would reject `NULL` before or during the operation).

### 8.3. CHECK OPTION does not make complex views updatable

Adding `CHECK OPTION` **cannot** turn a `GROUP BY`, `UNION`, or arbitrary expression view into an auto-updatable view. It is an **extra validation rule** on permitted DML, not a translator that maps aggregate queries into updates.

### 8.4. CHECK OPTION does not block DELETE

`DELETE` removes a row rather than producing a new row state that must stay in the view. Thus, `CHECK OPTION` primarily governs **`INSERT`/`UPDATE`**, and does not block `DELETE` through the view. To forbid `DELETE`, use privileges, triggers, or appropriate rules.

## 9. LOCAL and CASCADED CHECK OPTION in Supporting Systems

Some DBMSs—notably **PostgreSQL** and **MySQL**—support two scopes:

- **`LOCAL CHECK OPTION`**: checks the condition at the current view level, according to the DBMS's rules and any `CHECK OPTION` already defined on underlying views.
- **`CASCADED CHECK OPTION`**: checks conditions of both the current view **and underlying updatable views**, according to the DBMS's specific rules.

Multi-layer example:

~~~sql
CREATE VIEW v_luong_cao AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE luong >= 15000000;

CREATE VIEW v_luong_cao_active AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM v_luong_cao
WHERE trang_thai = 'ACTIVE'
WITH CASCADED CHECK OPTION;
~~~

Suppose Bình is `ACTIVE` with salary 15000000. If an `UPDATE` through `v_luong_cao_active` reduces salary to 12000000, the row would leave **`v_luong_cao`**. With `CASCADED CHECK OPTION` supported and enforced, the update is blocked.

### 9.1. LOCAL can behave differently

If the upper view instead specifies:

~~~sql
WITH LOCAL CHECK OPTION
~~~

and the base view `v_luong_cao` **has no `CHECK OPTION` of its own**, validation may focus on the direct predicate **`trang_thai = 'ACTIVE'`**, rather than enforcing the lower view's salary condition. In that case, changing salary could move the row out of the underlying view if other conditions and updatability rules allow it.

**Note:** `LOCAL`/`CASCADED` syntax and how checks propagate across trigger-updatable views, non-auto-updatable views, or layers with their own `CHECK OPTION` vary by DBMS. Do not copy PostgreSQL `LOCAL` examples verbatim to Oracle/SQL Server/SQLite.

### 9.2. Do not guess defaults

PostgreSQL and MySQL typically default to **`CASCADED`** semantics when `WITH CHECK OPTION` is specified without `LOCAL`/`CASCADED`; verify in your version's documentation. A view **without `CHECK OPTION`** does not enforce keeping rows inside its filter by default.

## 10. Views with Computed Columns: Readable, Not Settable

Example:

~~~sql
CREATE VIEW v_bang_luong AS
SELECT
    ma_nv,
    ten_nv,
    luong,
    luong * 12 AS luong_nam
FROM nhan_vien;
~~~

Column **`luong`** references the base column directly. Column **`luong_nam`** is an expression.

~~~sql
SELECT ma_nv, luong, luong_nam
FROM v_bang_luong;
~~~

works for reading data.

In many DBMSs:

~~~sql
UPDATE v_bang_luong
SET luong = 16000000
WHERE ma_nv = 101;
~~~

is valid if the view meets auto-updatability rules.

However:

~~~sql
UPDATE v_bang_luong
SET luong_nam = 192000000
WHERE ma_nv = 101;
~~~

has no direct mapping from "assign `luong_nam`" back to the base table. The DBMS cannot infer whether you want `luong = 16000000`, a different formula, or a new stored column. Even when direct columns of a view are updatable, computed columns remain **read-only**.

### 10.1. Aliases do not make a column non-updatable

~~~sql
CREATE VIEW v_luong_alias AS
SELECT ma_nv AS id, luong AS muc_luong
FROM nhan_vien;
~~~

Column **`muc_luong`** is merely another name for `luong` and still maps directly. Systems supporting simple updatable views allow:

~~~sql
UPDATE v_luong_alias
SET muc_luong = 14000000
WHERE id = 101;
~~~

Unlike **`luong * 12`**, which is a derived expression.

### 10.2. Function-derived columns are also usually read-only

Columns such as:

~~~sql
UPPER(ten_nv) AS ten_in_hoa
ROUND(luong / 1000000, 2) AS luong_trieu
CASE WHEN luong > 15000000 THEN 'HIGH' ELSE 'OTHER' END AS nhom
~~~

are expressions. To update the underlying record, update the direct base column or use a trigger/procedure defining the reverse-mapping logic.

## 11. DISTINCT Breaks One-to-One Row Mapping

Suppose:

~~~sql
CREATE VIEW v_phong_co_nhan_vien AS
SELECT DISTINCT ma_phong
FROM nhan_vien;
~~~

Each `ma_phong` can represent dozens of employees.

The statement:

~~~sql
UPDATE v_phong_co_nhan_vien
SET ma_phong = 'SALES'
WHERE ma_phong = 'IT';
~~~

cannot infer whether to update **one**, **ten**, or **all** IT employees. `DISTINCT` discards row identity. Mainstream DBMSs **do not automatically update views with `DISTINCT`**.

Even if the current data happens to have one row per value, `DISTINCT` still prevents the view definition from being a safe general mapping.

## 12. GROUP BY, Aggregates, and HAVING Cannot Usually Auto-Update

~~~sql
CREATE VIEW v_tong_luong_phong AS
SELECT
    ma_phong,
    COUNT(*) AS so_nhan_vien,
    SUM(luong) AS tong_luong,
    AVG(luong) AS luong_binh_quan
FROM nhan_vien
GROUP BY ma_phong;
~~~

The view returns one row per department. If you try:

~~~sql
UPDATE v_tong_luong_phong
SET tong_luong = 50000000
WHERE ma_phong = 'IT';
~~~

the DBMS has no way to know whether to:

- Raise everyone's salary equally?
- Edit one person's salary?
- Distribute proportionally by weight?
- Add a new employee?
- Change status or aggregation scope?

There is no general inverse mapping from **`SUM`** back to source rows. Views with `GROUP BY`, aggregates, `HAVING`, window functions, or summary constructs are normally **not automatically updatable**.

### 12.1. HAVING is another indicator

~~~sql
SELECT ma_phong, AVG(luong) AS avg_luong
FROM nhan_vien
GROUP BY ma_phong
HAVING AVG(luong) > 12000000;
~~~

Result rows represent groups, no longer corresponding simply to individual base rows.

### 12.2. When you need to update based on aggregates

You can use aggregates inside the **condition or source subquery** of an `UPDATE` against the base table per DBMS syntax, which is completely different from updating an aggregate column on a view directly.

For example, to raise salaries of employees in departments with low average pay, write an `UPDATE` on the base table joined to or filtered by a `GROUP BY` subquery under an explicit policy—never assign `avg_luong` on a view expecting SQL to distribute it.

## 13. UNION, INTERSECT, EXCEPT, and Set Operations

Suppose:

~~~sql
CREATE VIEW v_nhan_su_ghep AS
SELECT ma_nv, ten_nv FROM nhan_vien_chinh
UNION ALL
SELECT ma_nv, ten_nv FROM nhan_vien_thoi_vu;
~~~

A result row could originate from either table. If `ma_nv` overlaps, the view cannot reliably determine which table to update. `UNION`/`UNION ALL` typically makes a view non-auto-updatable in mainstream DBMSs.

Similarly, `INTERSECT` and `EXCEPT` produce sets from set operations with no general reverse mapping.

### 13.1. UNION ALL does not enable automatic mapping

Even though `UNION ALL` preserves duplicate rows instead of deduplicating like `UNION`, the DBMS still needs to know **which target table** owns each row. Adding a `"source"` tag column to `SELECT` can help an **`INSTEAD OF` trigger** route writes explicitly, but does not make the engine auto-update the view.

## 14. JOIN: An Important Case That Varies by DBMS

Consider:

~~~sql
CREATE VIEW v_nhan_vien_phong AS
SELECT
    n.ma_nv,
    n.ten_nv,
    n.luong,
    n.trang_thai,
    p.ma_phong,
    p.ten_phong
FROM nhan_vien n
JOIN phong_ban p
  ON p.ma_phong = n.ma_phong;
~~~

The statement:

~~~sql
UPDATE v_nhan_vien_phong
SET luong = 16000000
WHERE ma_nv = 101;
~~~

**may** be supported directly on certain systems if rules such as **modifying only one base table** and key/join constraints hold. Never assume every `JOIN` view is updatable.

### 14.1. Updating one table vs. updating two tables

Modifying `luong` in **`nhan_vien`** has a clear single-table target.

However:

~~~sql
UPDATE v_nhan_vien_phong
SET luong = 16000000,
    ten_phong = 'Engineering'
WHERE ma_nv = 101;
~~~

attempts to update both **`nhan_vien`** and **`phong_ban`**. Most DBMSs disallow a single `UPDATE` through a view from modifying **two base tables** simultaneously. Use separate statements in a transaction or an explicit trigger/procedure.

### 14.2. Key preservation

In Oracle, **key-preserved table** is central to join views: a table's keys must continue uniquely identifying rows in the join result under Oracle's rules. In other systems, one-to-one mapping and single-table modification still matter, even if terminology and checks differ.

For example, `phong_ban.ma_phong` is a `PRIMARY KEY`, so each employee matches at most one department. If instead you join to a detail table with multiple rows per employee, the same employee appears multiple times in the view:

~~~text
Employee 101 -- Detail A
Employee 101 -- Detail B
~~~

Updating based on a view row then becomes ambiguous or rejected.

### 14.3. INNER JOIN vs. OUTER JOIN

Some DBMSs permit `UPDATE` through `JOIN` views within strict limits, yet **`OUTER JOIN`** introduces `NULL`-padded rows on one side and has different updatability rules from `INNER JOIN`. Do not assume two tables having a foreign key makes every `JOIN` view updatable.

## 15. Subqueries, LIMIT, TOP, ORDER BY, and Window Functions

Other constructs also require caution:

- **Subqueries in the `SELECT` list**: returned columns are expressions, not directly updatable base columns.
- **`LIMIT`/`OFFSET` or `TOP`**: makes the view's row set depend on ordering/limits and generally disables automatic updatability depending on DBMS.
- **Window functions** like `ROW_NUMBER`, `RANK`, `SUM OVER`: outputs depend on multiple rows; views with window functions are typically restricted.
- **`ORDER BY` in a view definition**: many DBMSs forbid it or do not guarantee output ordering on `SELECT`; some allow it in narrow contexts, and `ORDER BY` alone does not grant updatability.
- **`LATERAL`/`APPLY` and table functions**: DML mapping faces separate restrictions.

### 15.1. Do not select by rank and expect to update rank

~~~sql
CREATE VIEW v_xep_hang_luong AS
SELECT
    ma_nv,
    ten_nv,
    luong,
    ROW_NUMBER() OVER (ORDER BY luong DESC, ma_nv) AS hang_luong
FROM nhan_vien;
~~~

Column `hang_luong` depends on the entire table. You cannot `UPDATE ... SET hang_luong = 1` to make an employee the top earner. You must update the base table using explicit business rules.

## 16. Updatability in PostgreSQL

PostgreSQL supports **automatically updatable views** for sufficiently simple definitions, and alternative DML mechanisms for complex views.

In principle, an automatically updatable view generally requires:

- A single updatable `FROM` entry, typically **one table or an automatically updatable view**.
- No `DISTINCT`, `GROUP BY`, `HAVING`, `LIMIT`, `OFFSET`, or set operations (`UNION`/`INTERSECT`/`EXCEPT`).
- No aggregates, window functions, or set-returning functions in the `SELECT` list per PostgreSQL rules.
- Updated columns must be **simple references to base columns**; expression columns are readable but cannot be `SET` directly.

Exact rules have version-specific details. For `JOIN` views, PostgreSQL does not auto-update them like simple views; use an **`INSTEAD OF` trigger** or suitable rule mechanism.

### 16.1. Example of an automatically updatable view

~~~sql
CREATE VIEW v_pg_active AS
SELECT
    ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CASCADED CHECK OPTION;
~~~

Then:

~~~sql
UPDATE v_pg_active
SET luong = luong + 500000
WHERE ma_nv = 101;
~~~

is forwarded to `nhan_vien` if conditions, privileges, and constraints pass.

~~~sql
UPDATE v_pg_active
SET trang_thai = 'INACTIVE'
WHERE ma_nv = 101;
~~~

is rejected by `CHECK OPTION` because the resulting row is no longer `ACTIVE`.

### 16.2. LOCAL and CASCADED

PostgreSQL supports:

~~~sql
WITH LOCAL CHECK OPTION
~~~

and:

~~~sql
WITH CASCADED CHECK OPTION
~~~

on appropriate view definitions. `CASCADED` checks conditions across underlying automatically updatable views, while `LOCAL` focuses on the current view and explicitly configured checks. Exceptions exist when underlying layers use **`INSTEAD OF` triggers/rules**; do not assume `CHECK OPTION` cascades through every rewrite mechanism.

### 16.3. Computed columns are read-only

~~~sql
CREATE VIEW v_pg_luong AS
SELECT
    ma_nv,
    luong,
    luong * 12 AS luong_nam
FROM nhan_vien;
~~~

Updating `luong` is supported; updating `luong_nam` is not, because it is an expression.

### 16.4. Inspecting metadata

PostgreSQL exposes metadata through **`information_schema.views`**, such as **`is_updatable`**, alongside column and view-definition catalogs. These help explore auto-updatability, but **do not replace checking privileges, constraints, and triggers**.

## 17. PostgreSQL INSTEAD OF Trigger for a JOIN View

Suppose `v_nhan_vien_phong` contains a `JOIN`, and business rules allow updating only an employee's **`luong`** through that interface.

Illustrative approach:

~~~sql
CREATE VIEW v_pg_nv_phong AS
SELECT
    n.ma_nv,
    n.ten_nv,
    n.luong,
    p.ten_phong
FROM nhan_vien n
JOIN phong_ban p
  ON p.ma_phong = n.ma_phong;
~~~

Create the trigger function:

~~~sql
CREATE OR REPLACE FUNCTION fn_pg_doi_luong_qua_view()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.ma_nv IS DISTINCT FROM OLD.ma_nv
       OR NEW.ten_nv IS DISTINCT FROM OLD.ten_nv
       OR NEW.ten_phong IS DISTINCT FROM OLD.ten_phong
    THEN
        RAISE EXCEPTION
            'This view only allows modifying luong';
    END IF;

    UPDATE nhan_vien
       SET luong = NEW.luong
     WHERE ma_nv = OLD.ma_nv;

    RETURN NEW;
END;
$$;
~~~

Attach to the view:

~~~sql
CREATE TRIGGER trg_pg_doi_luong_qua_view
INSTEAD OF UPDATE ON v_pg_nv_phong
FOR EACH ROW
EXECUTE FUNCTION fn_pg_doi_luong_qua_view();
~~~

Then:

~~~sql
UPDATE v_pg_nv_phong
SET luong = 16000000
WHERE ma_nv = 101;
~~~

invokes the trigger instead of expecting PostgreSQL to auto-update a `JOIN` view.

**Important note:** This is a conceptual example. In production, verify function execution privileges, secure schema/`search_path`, handle row counts if the base row was deleted, and control trigger side effects and concurrency. The trigger must explicitly validate which columns are allowed, never silently ignoring disallowed edits.

### 17.1. RETURN NEW and operation results

In PostgreSQL, a row-level `INSTEAD OF` trigger returning `NEW` vs. `NULL` affects whether the DBMS considers the row processed and what `RETURNING` outputs. Never replace `RETURN NEW` with `RETURN NULL` arbitrarily if the application needs accurate row counts or `RETURNING` results.

### 17.2. CHECK OPTION and trigger-handled views

Automatic `CHECK OPTION` does not cover every view updated via triggers. If a trigger permits changes violating the view's filter, you must **enforce that rule inside the trigger or base table** or structure the view with proper check support. PostgreSQL documentation notes exceptions when cascading across trigger/rule-handled views.

## 18. MySQL: Updatable Views and MERGE/TEMPTABLE Algorithms

MySQL supports updating certain views when they can be processed appropriately, typically via the **`MERGE`** algorithm for eligible views. Views using **`TEMPTABLE`** (materializing temporary results for the query) are usually **not updatable**.

Example:

~~~sql
CREATE VIEW v_mysql_active AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CASCADED CHECK OPTION;
~~~

In a supported version, you can run:

~~~sql
UPDATE v_mysql_active
SET luong = luong + 500000
WHERE ma_nv = 101;
~~~

### 18.1. ALGORITHM=MERGE is NOT the SQL MERGE DML statement

In MySQL:

~~~sql
CREATE ALGORITHM=MERGE VIEW v_mysql_luong AS
SELECT ma_nv, luong
FROM nhan_vien;
~~~

**`ALGORITHM=MERGE`** specifies how MySQL processes queries against the view—it is **not** the SQL `MERGE` statement used for UPSERT. These are two unrelated concepts that happen to share the word `MERGE`.

MySQL also provides **`ALGORITHM=UNDEFINED`** and **`ALGORITHM=TEMPTABLE`**. Algorithm choice and updatability depend on the view's structure.

### 18.2. JOIN views can have limited updatability

MySQL can support `UPDATE` through some **multi-table views** when processed via `MERGE`, typically with `INNER JOIN` and valid mapping conditions. However, a single `UPDATE` through the view may only modify columns belonging to **one base table** where permitted; never assume you can edit two base tables at once.

For instance, updating `luong` through a `JOIN` view may succeed when MySQL's rules are met, whereas updating both `luong` and `ten_phong` from two tables in one `UPDATE` is normally disallowed.

### 18.3. Common blocking constructs

`DISTINCT`, `GROUP BY`, `HAVING`, aggregates, window functions, `UNION`, subqueries in the `SELECT` list, `TEMPTABLE`, and certain joins/expressions make a view non-updatable. MySQL has its own rule set; do not treat PostgreSQL's list as an exact specification for MySQL.

### 18.4. CHECK OPTION and metadata

MySQL supports **`WITH LOCAL CHECK OPTION`** and **`WITH CASCADED CHECK OPTION`** on eligible views. You can inspect:

~~~sql
SELECT
    TABLE_NAME,
    IS_UPDATABLE,
    CHECK_OPTION
FROM INFORMATION_SCHEMA.VIEWS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME = 'v_mysql_active';
~~~

This metadata reports structural updatability and check options determined by MySQL; an `UPDATE` can still fail due to permissions, constraints, or actual row data.

### 18.5. SQL SECURITY

MySQL supports **`SQL SECURITY DEFINER`** and **`SQL SECURITY INVOKER`** on views under MySQL's privilege model. A structurally updatable view **does not automatically grant the caller permission to update**. Execution privileges and security context must be designed separately.

## 19. SQL Server: Direct View Updates Within Limits

SQL Server permits `UPDATE` through a view when modifications map cleanly to a base table under documented restrictions, including:

- Modified columns must directly reference base columns, not derived expressions.
- A modification through a view must normally affect **only one base table** per statement.
- Aggregates, `GROUP BY`, `DISTINCT`, set operators, and certain other constructs disable standard updatability.
- Complex views can be handled with **`INSTEAD OF` triggers** per rules.

### 19.1. Simple view and CHECK OPTION

~~~sql
CREATE VIEW dbo.v_sqlserver_active
AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM dbo.nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CHECK OPTION;
~~~

Example:

~~~sql
UPDATE dbo.v_sqlserver_active
SET luong = luong + 500000
WHERE ma_nv = 101;
~~~

updates salary if conditions hold.

~~~sql
UPDATE dbo.v_sqlserver_active
SET trang_thai = 'INACTIVE'
WHERE ma_nv = 101;
~~~

is blocked by `CHECK OPTION` because the employee would leave the view.

SQL Server uses **`WITH CHECK OPTION`** per T-SQL syntax; it does not use `LOCAL`/`CASCADED` keywords like PostgreSQL/MySQL.

### 19.2. JOIN views and a single base table

A `JOIN` view in SQL Server can update columns of **one underlying table** when rules are satisfied, whereas an `UPDATE` attempting to modify both `nhan_vien.luong` **and** `phong_ban.ten_phong` together is normally disallowed via direct view updates.

Verify which base table owns each column; view column names do not reveal physical table provenance by themselves.

### 19.3. INSTEAD OF trigger on a view

To control DML on a `JOIN` view, SQL Server supports **`INSTEAD OF UPDATE` triggers**. Given:

~~~sql
CREATE VIEW dbo.v_nv_phong AS
SELECT
    n.ma_nv,
    n.ten_nv,
    n.luong,
    p.ten_phong
FROM dbo.nhan_vien AS n
JOIN dbo.phong_ban AS p
  ON p.ma_phong = n.ma_phong;
~~~

an illustrative trigger allowing only `luong` changes:

~~~sql
CREATE TRIGGER dbo.trg_v_nv_phong_luong
ON dbo.v_nv_phong
INSTEAD OF UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF UPDATE(ma_nv) OR UPDATE(ten_nv) OR UPDATE(ten_phong)
    BEGIN
        THROW 50001, 'Only luong may be updated through this view', 1;
    END;

    UPDATE n
       SET n.luong = i.luong
      FROM dbo.nhan_vien AS n
      JOIN inserted AS i
        ON i.ma_nv = n.ma_nv;
END;
~~~

SQL Server provides the **`inserted`** (new values) and **`deleted`** (old values) pseudo-tables inside triggers; they can hold **multiple rows**. Triggers must therefore be written **set-based**, never assuming a single employee per invocation.

**Note:** This example uses `THROW` and `UPDATE(column)` to illustrate column control; production triggers must handle key updates, deleted rows, privileges, transactions, nested triggers, and complex `UPDATE` expressions. Also check restrictions on combining **`WITH CHECK OPTION`** with `INSTEAD OF` triggers for your SQL Server version.

### 19.4. Schemabinding and indexed views

**`WITH SCHEMABINDING`** binds underlying object schemas per SQL Server rules; it does not make complex views auto-updatable. An **indexed view** is a materialized/indexed construct with its own maintenance rules, distinct from an ordinary simple view.

## 20. Oracle Database: Inherently Updatable Views and Key-Preserved Tables

Oracle distinguishes **inherently updatable** views (auto-updatable per rules) from views requiring **`INSTEAD OF` triggers**. Key conditions:

- Simple single-table views selecting direct columns without aggregation/grouping are candidates for updatability.
- For **join views**, the **key-preserved table** concept determines whether columns from a base table can be updated.
- Views with complex transformations such as aggregates, `GROUP BY`, `DISTINCT`, or set operators lack automatic DML mapping.
- `INSERT` and `DELETE` have distinct rules from `UPDATE`.
- Certain columns participating in join structures cannot be modified directly under Oracle restrictions.

### 20.1. Simple view with CHECK OPTION

~~~sql
CREATE VIEW v_oracle_active AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CHECK OPTION;
~~~

Updating salary:

~~~sql
UPDATE v_oracle_active
SET luong = luong + 500000
WHERE ma_nv = 101;
~~~

succeeds if the view, privileges, and constraints permit it.

Changing status so the row leaves the view is rejected by `CHECK OPTION`.

### 20.2. WITH READ ONLY

Oracle supports **`WITH READ ONLY`** to declare a read-only policy on a view:

~~~sql
CREATE VIEW v_oracle_bao_cao AS
SELECT
    ma_phong,
    COUNT(*) AS so_nv,
    AVG(luong) AS luong_tb
FROM nhan_vien
GROUP BY ma_phong
WITH READ ONLY;
~~~

Here an aggregate view is already not auto-updatable; `READ ONLY` makes the read-only intent explicit. Do not assume other DBMSs support **`WITH READ ONLY`** at the end of `CREATE VIEW`.

### 20.3. USER_UPDATABLE_COLUMNS

Oracle exposes updatable/insertable/deletable column info in the data dictionary, e.g., **`USER_UPDATABLE_COLUMNS`**:

~~~sql
SELECT
    table_name,
    column_name,
    updatable,
    insertable,
    deletable
FROM user_updatable_columns
WHERE table_name = 'V_ORACLE_ACTIVE';
~~~

Unquoted identifiers in Oracle's data dictionary are stored in uppercase. Treat this metadata as an indicator of **structural capability**, not a substitute for verifying privileges, constraints, and trigger logic.

## 21. Oracle INSTEAD OF Trigger for Complex Views

Given a `JOIN` view:

~~~sql
CREATE VIEW v_oracle_nv_phong AS
SELECT
    n.ma_nv,
    n.ten_nv,
    n.luong,
    p.ten_phong
FROM nhan_vien n
JOIN phong_ban p
  ON p.ma_phong = n.ma_phong;
~~~

you can define a trigger:

~~~sql
CREATE OR REPLACE TRIGGER trg_oracle_nv_phong_update
INSTEAD OF UPDATE ON v_oracle_nv_phong
FOR EACH ROW
BEGIN
    UPDATE nhan_vien
       SET luong = :NEW.luong
     WHERE ma_nv = :OLD.ma_nv;
END;
/
~~~

This is a **minimal example** illustrating `INSTEAD OF` syntax on a view. It only handles `luong`. In a real application, **explicitly reject** changes to other columns rather than silently ignoring edits to `ten_phong`/`ma_nv`/`ten_nv`; also handle row counts, constraints, multi-row updates, permissions, and concurrency by design.

### 21.1. :OLD and :NEW

Oracle row-level triggers use **`:OLD`** and **`:NEW`** to access before/after row values through the view. This differs in mechanism and syntax from SQL Server's **`inserted`/`deleted`** pseudo-tables.

### 21.2. Key-preserved join views do not always require triggers

A join view can automatically update columns of a key-preserved table under Oracle rules. Triggers are for when DML is not automatically supported or requires custom transformation logic. Do not add an `INSTEAD OF` trigger if it only duplicates a simple update while adding unnecessary complexity and risk.

## 22. SQLite: Ordinary Views Are Read-Only

This is a crucial difference: in **SQLite, views are read-only by default**. Even a very simple view:

~~~sql
CREATE VIEW v_sqlite_active AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

does NOT accept:

~~~sql
UPDATE v_sqlite_active
SET luong = 14000000
WHERE ma_nv = 101;
~~~

just because the `SELECT` reads from one table.

SQLite supports DML through views via **`INSTEAD OF` triggers**.

### 22.1. Creating an INSTEAD OF UPDATE trigger

~~~sql
CREATE TRIGGER trg_sqlite_update_active
INSTEAD OF UPDATE ON v_sqlite_active
BEGIN
    UPDATE nhan_vien
       SET luong = NEW.luong
     WHERE ma_nv = OLD.ma_nv
       AND trang_thai = 'ACTIVE';
END;
~~~

When the application runs:

~~~sql
UPDATE v_sqlite_active
SET luong = 14000000
WHERE ma_nv = 101;
~~~

SQLite executes the trigger, which updates `nhan_vien`.

**Note:** This example only implements changing `luong`. If the view allows `UPDATE` on `trang_thai` or `ten_nv` without the trigger handling them, callers might think the operation succeeded while changes were ignored. In production, reject disallowed columns and implement complete business rules.

### 22.2. Simulating CHECK OPTION in a SQLite trigger

SQLite does not provide **`WITH CHECK OPTION`** view syntax like other DBMSs. To forbid changing `trang_thai` away from `ACTIVE`, enforce it inside the trigger:

~~~sql
CREATE TRIGGER trg_sqlite_update_active_checked
INSTEAD OF UPDATE ON v_sqlite_active
BEGIN
    SELECT CASE
        WHEN NEW.trang_thai IS NULL
          OR NEW.trang_thai <> 'ACTIVE'
        THEN RAISE(ABORT, 'View only accepts ACTIVE')
    END;

    UPDATE nhan_vien
       SET ten_nv = NEW.ten_nv,
           luong = NEW.luong,
           trang_thai = NEW.trang_thai
     WHERE ma_nv = OLD.ma_nv;
END;
~~~

**Never define two overlapping `UPDATE` triggers at the same time expecting only one to run.** The second snippet is an **alternative** to the first trigger, not an instruction to create both. In practice, drop the old trigger or choose appropriate names/designs, then test behavior.

### 22.3. Affected row counts through triggers

SQLite reports changed row counts differently when DML runs on a view via an `INSTEAD OF` trigger. APIs such as `sqlite3_changes()` do not necessarily reflect inner trigger changes the same way as a direct base-table `UPDATE`. For critical operations, verify base data or design explicit feedback/audit checks.

### 22.4. SQLite has no server-style GRANT

SQLite is typically an embedded database where file permissions and the application layer govern security; there is no `GRANT UPDATE ON VIEW` model like PostgreSQL/Oracle/SQL Server. Triggers define how DML is translated, not application access control.

## 23. Comparison Table Across DBMSs

| Aspect | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| Simple single-table view auto-UPDATABLE | Yes, conditionally | Yes, conditionally | Yes, conditionally | Yes, conditionally | No, views are read-only by default |
| Direct UPDATE on expression columns | Usually no | Usually no | Usually no | Usually no | Only via custom trigger design |
| Views with GROUP BY/aggregates auto-updatable | No under standard rules | No under standard rules | No under standard rules | No under standard rules | No |
| Some JOIN views auto-updatable | No under simple auto-update | Conditionally, usually one table | Conditionally, one table | Conditionally / key preservation | No |
| WITH CHECK OPTION | Yes | Yes | Yes | Yes | No equivalent syntax |
| LOCAL/CASCADED CHECK OPTION | Yes | Yes | Not the same syntax | Not the same syntax | No |
| INSTEAD OF trigger on views | Yes | No equivalent view INSTEAD OF trigger model | Yes | Yes | Yes |
| Materialized/indexed view | Separate materialized view | No common native materialized view | Indexed view under strict rules | Materialized view | No equivalent native feature |

This table is a **high-level guide**, not a substitute for the specific DBMS version's documentation. Every "Conditionally" entry has exceptions regarding `SELECT` structure, DML type, keys, direct columns, privileges, and constraints.

### 23.1. MySQL note on triggers

MySQL supports triggers on **tables** but lacks **`INSTEAD OF` triggers on views** like PostgreSQL, SQL Server, Oracle, and SQLite. When a MySQL view is not updatable, you must update the **base tables**, use a stored procedure/API, or redesign the view and write interface.

### 23.2. Do not infer from product names

PostgreSQL and SQL Server both have views and triggers, yet function syntax, `inserted`/`deleted`, `RETURNING`/`OUTPUT`, `LOCAL`/`CASCADED`, and security models differ. Even when SQL looks similar, **a view-updating migration file cannot be assumed portable verbatim across all five DBMSs**.

## 24. INSERT Through a View: Stricter Conditions Than UPDATE

Suppose a view exposes only:

~~~sql
CREATE VIEW v_nv_ten AS
SELECT ma_nv, ten_nv
FROM nhan_vien;
~~~

Table `nhan_vien` also has required columns **`luong NOT NULL`** and **`trang_thai NOT NULL`**. Without `DEFAULT` values:

~~~sql
INSERT INTO v_nv_ten (ma_nv, ten_nv)
VALUES (106, 'Lan');
~~~

will fail because `luong` and `trang_thai` are missing for the new base-table row, even though the DBMS classifies the view as simple updatable.

### 24.1. An insertable view must satisfy multiple requirements

- Inserted columns map to writable base columns.
- Required `NOT NULL` columns without `DEFAULT` are provided per rules.
- Primary/unique keys are valid.
- Base-table `FOREIGN KEY`, `CHECK`, and triggers are satisfied.
- New rows pass `CHECK OPTION` if enabled on the view.
- Caller holds `INSERT` privileges on the view per DBMS model.

### 24.2. Filtered views and INSERT

~~~sql
CREATE VIEW v_insert_active AS
SELECT ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CHECK OPTION;
~~~

If an `INSERT` passes `trang_thai = 'INACTIVE'`, the new row falls outside the view and `CHECK OPTION` rejects it where supported. Without `CHECK OPTION`, some engines insert the row even though it is invisible in the view, misleading users into thinking the `INSERT` "lost data."

### 24.3. Generated columns, DEFAULT, and IDENTITY

A base table with identity/sequence/defaults can satisfy omitted auto-generated columns. Whether a view column itself is insertable still depends on column type and DBMS rules.

## 25. DELETE Through a View: Real Impact on Base Tables

Given a simple view:

~~~sql
CREATE VIEW v_active_for_delete AS
SELECT ma_nv, ten_nv, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

on a system supporting `DELETE` via views:

~~~sql
DELETE FROM v_active_for_delete
WHERE ma_nv = 101;
~~~

actually **deletes row 101 from `nhan_vien`**, rather than merely "hiding" the row from the view. This is a dangerous distinction.

### 25.1. Deleting via a view differs from updating status

If the goal is merely removing an employee from the active list, run:

~~~sql
UPDATE nhan_vien
SET trang_thai = 'INACTIVE'
WHERE ma_nv = 101;
~~~

on the base table or an appropriate API, not `DELETE`. On a view with `CHECK OPTION`, an `UPDATE` moving a row out of the view is rejected, whereas `DELETE` still permanently deletes the row.

### 25.2. Deleting through a JOIN view

`DELETE` through a `JOIN` view has restrictions distinct from `UPDATE` and varies by DBMS; multiple tables or multiple matching rows may be involved. Never assume that because a view `SELECT` shows one employee, `DELETE` cleanly picks one base row in every `JOIN`.

## 26. VIEWs and Intermediate Tables Are Not the Same Kind of Object

In the "Views and Intermediate Tables" chapter, keep four models distinct:

1. **Ordinary view:** stores a `SELECT` definition; reads data from sources.
2. **Temporary table:** physical temporary table holding its own data; can be updated directly like a table subject to privileges and constraints.
3. **Staging/intermediate table:** stores intermediate ETL/sync data; can be updated without changing source tables automatically.
4. **Materialized view / indexed view:** stores precomputed results/indexed structures maintained by engine rules; direct DML differs from ordinary views.

### 26.1. Updating a temp table does not alter base tables

Suppose:

~~~sql
CREATE TEMPORARY TABLE staging_luong AS
SELECT ma_nv, luong
FROM nhan_vien;
~~~

`CREATE TEMPORARY TABLE AS SELECT` syntax varies by DBMS; this is illustrative.

If you update `staging_luong`:

~~~sql
UPDATE staging_luong
SET luong = luong + 1000000;
~~~

only the **intermediate table** changes. `nhan_vien` **does not update automatically**. To apply changes to the base table, run an explicit `UPDATE`/`JOIN`/`MERGE` with key, privilege, and transaction checks.

### 26.2. Views do not behave like updatable temp tables

Never convert a complex view into a temp table assuming DML on the temp table auto-syncs back to base tables. A temp table holds independent data, whereas a view is a query interface to other tables.

## 27. Materialized Views and Indexed Views

**PostgreSQL materialized views** store query results and refresh via `REFRESH MATERIALIZED VIEW`; do not treat row-by-row `UPDATE` on a materialized view as a base-table editing mechanism like a simple view.

**Oracle materialized views** offer refresh modes and, in specialized configurations, specific update/replication capabilities; do not assume every materialized view handles DML like a base table.

**SQL Server indexed views** are physically indexed views with strict maintenance rules. Do not infer that an indexed view's columns/results are freely updatable; examine indexed-view restrictions and how base-table DML impacts them.

**MySQL** lacks a general native materialized view equivalent to PostgreSQL; teams typically use cache tables with custom refresh jobs.

**SQLite** lacks a native materialized view equivalent; applications maintain cache tables explicitly.

The problem of "changing one cell in an aggregate result" has no automatic solution merely because results are materialized. You still need business rules to update base tables.

## 28. CTEs and Views Do Not Always Share the Same DML Capabilities

A **CTE** defines a result set within a single statement:

~~~sql
WITH active AS (
    SELECT ma_nv, luong
    FROM nhan_vien
    WHERE trang_thai = 'ACTIVE'
)
SELECT *
FROM active;
~~~

Whether an `UPDATE` can target a CTE/derived table depends on DBMS, syntax, and query structure. Some systems allow updating through an updatable CTE; others require updating the base table using the CTE as a filter or computation source.

Never assume that naming a `SELECT` with **`WITH`** gives it identical DML semantics to a schema-stored **`CREATE VIEW`**.

### 28.1. Using a CTE as the source for updating a real table

When computing salary raises from another table, a CTE can prepare a unique-keyed source. Still, write the `UPDATE` directly against the `nhan_vien` table with strict join/key predicates rather than trying to update an aggregate view just to reuse a `SELECT`.

## 29. WITH CHECK OPTION vs. CHECK Constraints

Two mechanisms often confused:

**`CHECK` constraint on a base table:**

~~~sql
CONSTRAINT ck_luong CHECK (luong >= 0)
~~~

applies to base-table data per constraint rules, regardless of where DML originates.

**`WITH CHECK OPTION` on a view:**

~~~sql
WHERE trang_thai = 'ACTIVE'
WITH CHECK OPTION
~~~

governs **DML through the view** so resulting rows stay within the view's visible set. Anyone with direct `UPDATE` privileges on `nhan_vien` can set `trang_thai = 'INACTIVE'` bypassing the view; the view's `CHECK OPTION` **does not block** direct base-table writes.

### 29.1. Choosing the right mechanism for each invariant

| Rule | Appropriate mechanism |
|---|---|
| Non-negative salary system-wide | `CHECK` constraint on base table |
| Unique employee ID | `PRIMARY KEY`/`UNIQUE` |
| Department code references valid department | `FOREIGN KEY` |
| Writes via `ACTIVE` view must stay `ACTIVE` | `WITH CHECK OPTION` where supported |
| Regular employees cannot edit salaries | `GRANT`/RLS/API authorization |
| `JOIN` view must route `UPDATE` to base table | `INSTEAD OF` trigger/procedure |
| Prevent status edits after period close | Transactional business validation/constraint/trigger |

**`CHECK OPTION` cannot replace constraints or authorization.**

## 30. Permissions: Structurally Updatable Does Not Mean Permitted

Even the simplest view may reject an `UPDATE` from the current account due to missing privileges.

Common SQL pattern:

~~~sql
GRANT SELECT, UPDATE ON v_nhan_vien_active TO role_ung_dung;
~~~

However, `GRANT` syntax and underlying-table permission checks vary by DBMS.

### 30.1. PostgreSQL

Views normally check underlying table access using the **view owner's** privileges, except when configured with options such as **`security_invoker`** on supported versions. Design privileges on both the view and base tables, plus Row-Level Security (RLS) if enabled.

### 30.2. MySQL

`SQL SECURITY DEFINER`/`INVOKER` and actual account privileges govern how a view accesses base data. Structural updatability and DML authorization are two separate checks.

### 30.3. SQL Server

Ownership chaining and `GRANT` on the view affect base-table access. A user granted `UPDATE` on a view may still hit trigger, schema, or database-level security restrictions.

### 30.4. Oracle

View grants, required direct privileges on underlying objects, ownership, and trigger/procedure privileges must all fit Oracle's security model.

### 30.5. SQLite

There is no per-view `GRANT` model like server DBMSs. File permissions, connection handling, and the application tier serve as the security boundary.

### 30.6. Views are not complete security boundaries by themselves

If an application holds direct update privileges on base tables, creating an `ACTIVE`-only view cannot stop the application from bypassing the view. Restrict base-table privileges, validate tenants, apply RLS when appropriate, and enforce policies where they take real effect.

## 31. Updating in Multi-Tenant Systems

Suppose `nhan_vien` also has **`tenant_id`** and multiple tenants can share `ma_nv = 101`.

The view:

~~~sql
CREATE VIEW v_active_tenant AS
SELECT tenant_id, ma_nv, ten_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

does not filter by tenant. The statement:

~~~sql
UPDATE v_active_tenant
SET luong = luong + 1000000
WHERE ma_nv = 101;
~~~

could update `ma_nv = 101` across **multiple tenants** if the key/`WHERE` predicate is incomplete. Always use the full business key:

~~~sql
WHERE tenant_id = :tenant_id
  AND ma_nv = :ma_nv
~~~

Ensure `tenant_id` comes from a trusted authentication context rather than raw client-supplied values. In some architectures, row-level security or per-tenant views add protection, though you still must understand privileges and `CHECK OPTION` on your DBMS.

### 31.1. CHECK OPTION does not auto-enforce tenant policy

A view filtering:

~~~sql
WHERE tenant_id = 'T1'
~~~

with `CHECK OPTION` prevents a user from updating a `T1` row into tenant `T2` **through the view**. It does not block direct base-table DML and does not replace authorization constraints. Dynamically generating per-tenant views also creates schema/privilege management overhead.

## 32. Updating Columns Not Exposed by the View

If a view selects only:

~~~sql
SELECT ma_nv, ten_nv, luong
FROM nhan_vien
~~~

then:

~~~sql
UPDATE v_luong
SET trang_thai = 'INACTIVE'
WHERE ma_nv = 101;
~~~

is invalid because **`trang_thai` is not a column of the view** (even though it exists in the base table). View DML can only reference columns exposed by the view, or must go through a dedicated procedure/trigger API.

Distinguish three cases:

- Columns **omitted from `SELECT`** in the view: have no name to `SET` on the view.
- Columns **selected as expressions**: have a name but usually no automatic reverse-update mapping.
- Columns **selected directly from the base table**: updatable if the view and DBMS support it.

## 33. Columns That Are Readable but Should Not Be Editable

A view might allow employees to update their **contact email**, while forbidding updates to **`luong`, `tenant_id`, or verification status**.

Implementation options:

- Expose only editable columns in a dedicated write view.
- Use column-level `UPDATE` grants where the DBMS supports them.
- Reject out-of-policy changes in triggers/procedures/APIs.
- Enforce `CHECK`, `FOREIGN KEY`, and `UNIQUE` constraints on base tables.
- Record an audit trail for sensitive modifications.

**Hiding columns in a view narrows the interface surface**, but preventing unauthorized updates requires aligning privileges with how the application connects to the database.

## 34. UPDATE Operations Returning 0 Affected Rows

The statement:

~~~sql
UPDATE v_nhan_vien_active
SET luong = 14000000
WHERE ma_nv = 103;
~~~

returns 0 rows because `ma_nv = 103` is `INACTIVE`. Other causes include:

- The ID does not exist in the base table.
- The caller cannot see the row due to RLS/security.
- Additional `WHERE` predicates on the `UPDATE` did not match.
- Another transaction already changed the status.
- A trigger skipped the operation per policy.
- Driver/DBMS differences in reporting matched vs. changed row counts.

An application must never assume "the update succeeded" merely because SQL threw no error.

### 34.1. Views with triggers and row counts

On systems with `INSTEAD OF` triggers, the row count returned to the client can follow DML/trigger rules that differ from the actual base-table rows modified. In SQLite especially, row-count APIs do not automatically reflect inner trigger updates on a view. For critical operations, run a verification query or return explicit procedure/audit signals.

## 35. Triggers Must Handle Multiple Rows, Not Just One

A single `UPDATE` can affect many rows:

~~~sql
UPDATE v_nhan_vien_active
SET luong = luong * 1.05
WHERE luong < 15000000;
~~~

View triggers must handle the entire affected set properly. Common pitfalls:

- SQL Server's **`inserted`/`deleted`** tables hold multiple rows; never read a scalar value from them and ignore remaining rows.
- PostgreSQL and Oracle `INSTEAD OF` triggers normally fire per row—consider batch performance on bulk updates.
- SQLite `INSTEAD OF` triggers expose `NEW`/`OLD` per row—ensure logic stays consistent.
- If a `JOIN` emits two view rows for one base row, a trigger may fire twice and update the base row repeatedly; design clean keys and joins.
- Triggers must guard against `NULL`, key mutations, invalid states, constraint violations, and transaction errors.

### 35.1. Never silently swallow unsupported modifications

Suppose a trigger only updates `luong`, yet a caller runs:

~~~sql
UPDATE v_nv_phong
SET ten_phong = 'New HR'
WHERE ma_nv = 101;
~~~

If the trigger raises no error and simply ignores `ten_phong`, the client assumes the rename succeeded when nothing changed. A safe write interface must **explicitly reject** disallowed columns or implement full support.

## 36. Concurrency When Updating Through a View

Updating through a view ultimately modifies underlying base data, so it faces standard transactional concurrency issues:

- Two users simultaneously edit the same employee's salary.
- One user changes status, removing the row from the view just before another user's `UPDATE`.
- One user deletes a row while another writes through a trigger.
- A trigger re-joins base tables while related data is changing.
- Multi-table updates require transactional atomicity.

### 36.1. Optimistic locking

Table `nhan_vien` can include **`phien_ban INTEGER`**. The view exposes it:

~~~sql
CREATE VIEW v_nv_version AS
SELECT ma_nv, luong, trang_thai, phien_ban
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';
~~~

The application reads version 5, then executes:

~~~sql
UPDATE v_nv_version
SET luong = 15000000,
    phien_ban = phien_ban + 1
WHERE ma_nv = 101
  AND phien_ban = 5;
~~~

If the row is still `ACTIVE` and its version is unchanged, the update succeeds on DBMSs supporting view DML. If someone else updated it first and bumped the version, `WHERE` matches zero rows. Check affected row counts and handle conflicts rather than blindly overwriting.

### 36.2. Triggers change concurrency semantics

If a view requires an `INSTEAD OF` trigger, that optimistic-lock check must be enforced **inside the base-table `UPDATE` within the trigger**, using the version predicate. Filtering the view by version only to issue an unguarded base `UPDATE` still leaves a race condition.

### 36.3. Transactions

If an operation through a view updates two tables (via trigger or procedure), all steps must maintain business consistency. Use appropriate transactions and error/rollback handling; never assume a trigger can call external systems and roll back external side effects.

## 37. Performance: Views Do Not Automatically Speed Up Execution

Views promote query reuse, not automatic speedup over direct `SELECT`s.

- Simple views can be optimized and have `WHERE` predicates merged with base tables.
- Complex views with `JOIN`, `GROUP BY`, and deep layers can produce expensive plans.
- DML through trigger-backed views can issue extra `UPDATE`/`SELECT` statements.
- `CHECK OPTION` adds post-update condition checks.
- Triggers or rules can increase query count and lock contention.
- Indexed/materialized views have maintenance overhead that can slow base-table writes.

### 37.1. Avoid wrapping filter columns in functions carelessly

A view predicate like:

~~~sql
WHERE UPPER(trang_thai) = 'ACTIVE'
~~~

works for reading, yet undermines standard B-tree index usage and depends on collation rules. If the base table stores normalized statuses, use direct equality predicates backed by constraints.

### 37.2. Measure execution plans

Depending on the DBMS, use `EXPLAIN`/`EXPLAIN ANALYZE`, execution plans, `DBMS_XPLAN`, or `EXPLAIN QUERY PLAN`. For live DML, test in a staging environment and understand transaction behavior before running tools with side effects.

## 38. Inspect Metadata Before Writing Application Code

For any view targeted for updates, determine:

- What is the current view definition?
- Is the view automatically updatable in this DBMS?
- Which columns are updatable?
- Does the view have `CHECK OPTION`?
- Does the view have `INSTEAD OF` triggers/rules?
- What privileges are granted to the application user?
- What constraints/triggers exist on base tables?
- Will an `UPDATE` touch one base table or multiple?
- Are row-level security, audit triggers, computed columns, or tenant policies present?

### 38.1. PostgreSQL

View metadata in **`information_schema.views`** (including `is_updatable`) and system catalogs help investigate. Column metadata helps too, though you should still test DML on a test DB to confirm exact behavior.

### 38.2. MySQL

**`INFORMATION_SCHEMA.VIEWS`** exposes `IS_UPDATABLE` and `CHECK_OPTION`, making it easy to inspect server classification.

### 38.3. SQL Server

Inspect **`sys.views`**, view definitions in **`sys.sql_modules`**, dependencies, and attached triggers; no single boolean flag captures every updatability rule. Review `CREATE VIEW`/`UPDATE` rules and run controlled tests.

### 38.4. Oracle

**`USER_UPDATABLE_COLUMNS`** shows per-column `INSERT`/`UPDATE`/`DELETE` eligibility; also inspect triggers and view definitions.

### 38.5. SQLite

**`sqlite_schema`** stores view and trigger definitions; inspect concrete `INSTEAD OF` triggers. There is no auto-updatable flag because views are read-only by default.

## 39. Workflow for Designing Safe Updatable Views

**Step 1 — Clarify read vs. write intent.** Is the view purely for reporting, or is it an editing interface?

**Step 2 — Map source tables/columns.** Where does each view column originate? Are there expressions or multiple tables?

**Step 3 — Define permitted DML.** Which columns allow `UPDATE`? Is `INSERT` valid? Is `DELETE` forbidden?

**Step 4 — Check DBMS-specific updatability.** Never apply PostgreSQL rules to SQLite.

**Step 5 — Define invariants.** `CHECK OPTION`, base-table constraints, security, statuses, and tenants.

**Step 6 — Choose the write mechanism.** Auto-updatable simple view, `INSTEAD OF` trigger, stored procedure, or controlled base-table `UPDATE`.

**Step 7 — Test thoroughly.** Normal rows, out-of-view rows, values moving rows out of the view, `NULL`s, constraint violations, multi-row updates, concurrency, and rollbacks.

**Step 8 — Monitor.** Row counts, audit logs, trigger failures, performance, and schema changes.

**Step 9 — Document.** Explicitly state which views are **read-only**, which are **updatable**, and which columns and rules apply.

## 40. Common Mistakes

| Mistake | Why it is wrong or dangerous | How to fix |
|---|---|---|
| Assuming every view is updatable | Views may have aggregates, `JOIN`, set operators | Check view structure and DBMS |
| Seeing a single-table `SELECT` and assuming SQLite allows `UPDATE` | SQLite views are read-only by default | Use `INSTEAD OF` trigger or update base table |
| Confusing view `UPDATE` with editing a copy | DML modifies underlying base data | Identify the affected base table |
| Trying to `SET SUM` on a `GROUP BY` view | No unambiguous way to distribute across base rows | Update base table via business rules |
| Using `DISTINCT` and expecting base-row identity | `DISTINCT` merges multiple rows | Do not use direct `UPDATE` |
| Joining two tables and `SET`ting columns from both | Most DBMSs forbid editing two base tables in one view `UPDATE` | Use transaction/procedure/trigger |
| Ignoring key-preserved tables in Oracle | `JOIN` may make base rows ambiguous | Check data dictionary and rules |
| `SET`ting a computed column | Column has no direct mapping | Update base column or write explicit trigger logic |
| Omitting `CHECK OPTION` when rows must stay in view | Rows can disappear after `UPDATE` | Add `WITH CHECK OPTION` |
| Thinking `CHECK OPTION` is always enabled | Ordinary views do not check by default | Declare it explicitly |
| Thinking `CHECK OPTION` guards direct base-table DML | Check applies only to writes through the view | Use constraints/RLS/base-table grants |
| Confusing `LOCAL` with `CASCADED` | Lower view filters might be bypassed | Pick check level per DBMS |
| Thinking `CHECK OPTION` forbids `DELETE` | `DELETE` does not create a new row in the view | Control `DELETE` via privileges |
| Forgetting hidden `NOT NULL` columns on `INSERT` | `INSERT` through view fails | Use `DEFAULT` or another API |
| Omitting key/`tenant_id` on `UPDATE` | Modifies rows in wrong tenants | Filter by full key and enforce privileges |
| Misreading MySQL `ALGORITHM=MERGE` as UPSERT `MERGE` | Two unrelated concepts | Read view algorithm semantics |
| Trying to `UPDATE` a MySQL `TEMPTABLE` view | `TEMPTABLE` is normally non-updatable | Change view or write base table |
| Writing an `INSTEAD OF` trigger without column checks | Unsupported edits are silently dropped | Explicitly reject or implement fully |
| Assuming single-row `inserted`/`deleted` in SQL Server triggers | `inserted`/`deleted` can contain multiple rows | Write set-based trigger logic |
| Dropping version predicates inside triggers | Race conditions / lost updates | Enforce optimistic locking on base table |
| Ignoring affected row counts | `UPDATE` may hit 0 or unexpected rows | Check and verify row counts |
| Assuming a security-filtered view blocks all writes | Callers might write base tables directly | Enforce least privilege, RLS/API |
| Confusing ordinary views with materialized views | DML/refresh semantics differ | Treat object types separately |
| Updating a staging table thinking base data updates | Staging tables store separate copies | Run explicit `UPDATE`/`MERGE` to target |
| Skipping tests when changing DBMS | Updatability rules differ sharply | Test on the exact target version |
| Ignoring transaction/autocommit behavior | Cannot roll back after `COMMIT` | Design transaction boundaries and audits |

## 41. Recommended Test Matrix

| Scenario | What to verify |
|---|---|
| Simple single-table view | Direct-column `UPDATE` allowed on supporting DBMSs |
| View with column aliases | Aliased base columns still map properly |
| View with computed columns | Expression columns cannot be arbitrarily `SET` |
| View with `WHERE ACTIVE` | `INACTIVE` rows are not updated via view |
| Without `CHECK OPTION` | Rows can leave the view per DBMS semantics |
| With `CHECK OPTION` | `UPDATE` moving row out of view is rejected |
| Multi-layer views | `LOCAL`/`CASCADED` matches expectations |
| New row via `INSERT` | `NOT NULL`/`DEFAULT`/`UNIQUE` behave properly |
| `INSERT` outside filter | `CHECK OPTION` blocks when applicable |
| `DELETE` through view | Base-table impact is understood |
| 1-to-1 `JOIN` view | Whether DBMS allows updating one table |
| 1-to-many `JOIN` view | No ambiguous or repeated updates |
| `SET`ting columns from both `JOIN` tables | Blocked or handled cleanly via API |
| `GROUP BY`/`SUM` | Totals are not auto-updatable |
| `UNION`/`DISTINCT` | Not assumed updatable |
| SQLite without trigger | View `UPDATE` is rejected |
| SQLite with `INSTEAD OF` trigger | Base table updates properly |
| Trigger supporting one column only | Other columns rejected transparently |
| Multi-row trigger execution | No rows skipped |
| Constraint `luong >= 0` | Negative values rejected |
| Invalid FK `ma_phong` | Constraint enforced |
| Account without `UPDATE` privilege | Command denied by permissions |
| Different tenant sharing `ma_nv` | Not updated accidentally |
| Two sessions editing same row | Optimistic lock/conflict handled |
| Transaction rollback | Base data reverts when rolled back |
| Base-table schema change | Views, triggers, and migrations tested |
| Materialized/indexed view | DML not confused with refresh |

## 42. Practice Exercises with Answers

These exercises use the tables and data from Section 3. Assume the initial data is restored before each exercise unless noted. Only run data-modifying statements in a test environment.

### Exercise 1 — What is a view?

Does an ordinary view always store its own copy of the `SELECT`ed data?

<details>
<summary>Answer</summary>

**No.** An ordinary view stores a `SELECT` definition and queries underlying data in the execution context; it is not an independent physical cache table.

</details>

### Exercise 2 — Updating salary through a simple view

Create a view selecting only `ACTIVE` employees and update employee 101's salary to 14000000. Assume the DBMS supports simple updatable views.

<details>
<summary>Answer</summary>

~~~sql
CREATE VIEW v_active_luong AS
SELECT ma_nv, luong, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE';

UPDATE v_active_luong
SET luong = 14000000
WHERE ma_nv = 101;
~~~

Base row 101 changes salary. `INACTIVE` row 103 is not in the view.

</details>

### Exercise 3 — Forgetting WHERE

What happens if you run `UPDATE v_active_luong SET luong = luong + 1000000` without a `WHERE` clause?

<details>
<summary>Answer</summary>

It raises the salary of **all employees visible in the view**, not just one person. The view's filter restricts to `ACTIVE` employees, which can still be many rows.

</details>

### Exercise 4 — Rows outside the view

Does running `UPDATE` on the `ACTIVE` view with `WHERE ma_nv = 103` update employee 103 when they are `INACTIVE`?

<details>
<summary>Answer</summary>

Under simple view semantics, **no**, because employee 103 is not part of the view's result set prior to the operation, so they are not targeted by that `UPDATE`.

</details>

### Exercise 5 — Disappearing rows

Why can `UPDATE v_active SET trang_thai = 'INACTIVE'` succeed and then cause the row to vanish from the view?

<details>
<summary>Answer</summary>

Without **`CHECK OPTION`**, the DBMS permits modifying the base row. The updated row no longer satisfies `WHERE trang_thai = 'ACTIVE'`, so it is hidden from subsequent reads of the view.

</details>

### Exercise 6 — CHECK OPTION

Write an `ACTIVE` view with `CHECK OPTION` and predict what happens on an `UPDATE` changing `ACTIVE` to `INACTIVE`.

<details>
<summary>Answer</summary>

~~~sql
CREATE VIEW v_active_checked AS
SELECT ma_nv, ten_nv, trang_thai
FROM nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CHECK OPTION;
~~~

In supporting DBMSs, an `UPDATE` making a row no longer `ACTIVE` will be **rejected**.

</details>

### Exercise 7 — CHECK OPTION and salary

A view has `WHERE luong >= 10000000`. Can you lower an employee's salary to 9000000 through this view with `CHECK OPTION`?

<details>
<summary>Answer</summary>

**No**, when `CHECK OPTION` is enforced: the post-update row no longer satisfies the view's salary filter.

</details>

### Exercise 8 — CHECK OPTION and DELETE

Does `CHECK OPTION` prevent anyone from running `DELETE` on rows through the view?

<details>
<summary>Answer</summary>

**No.** `CHECK OPTION` checks row state after `INSERT`/`UPDATE`; restricting `DELETE` requires permissions or custom logic.

</details>

### Exercise 9 — LOCAL vs. CASCADED

View `v2` is built on `v1`. To enforce filters of both `v2` and `v1` in PostgreSQL/MySQL where supported, choose `LOCAL` or `CASCADED`?

<details>
<summary>Answer</summary>

**`CASCADED`** under those systems' rules, keeping in mind exceptions for trigger-updatable or non-auto-updatable layers.

</details>

### Exercise 10 — Computed columns

A view exposes `luong_nam = luong * 12`. Can you run `SET luong_nam = 240000000` like an ordinary base column?

<details>
<summary>Answer</summary>

Normally **no**. `luong_nam` is an expression with no unique reverse mapping. Update `luong` directly or implement an explicit API/trigger.

</details>

### Exercise 11 — Aliases

A view has `luong AS muc_luong`. How does `muc_luong` differ from `luong_nam` in `UPDATE` capability?

<details>
<summary>Answer</summary>

`muc_luong` is a **direct alias** of a base column and can be updated in a simple updatable view. `luong_nam` is a computed expression and is typically read-only.

</details>

### Exercise 12 — DISTINCT

Why is `SELECT DISTINCT ma_phong FROM nhan_vien` not automatically updatable?

<details>
<summary>Answer</summary>

One `ma_phong` row can aggregate many employees; the DBMS cannot know which base row to modify when updating that value.

</details>

### Exercise 13 — SUM by department

What problem arises when trying to `UPDATE tong_luong` on a `GROUP BY` view?

<details>
<summary>Answer</summary>

`SUM` collapses multiple employee rows into one number. Without a rule to distribute a new total back to individual employee changes, aggregate views are not auto-updatable.

</details>

### Exercise 14 — Updating one table in a JOIN

A view joins employees and departments, and an `UPDATE` modifies only `luong`. Is this guaranteed to work across every DBMS?

<details>
<summary>Answer</summary>

**No.** MySQL, SQL Server, and Oracle support it conditionally depending on joins, keys, and single-table target rules; PostgreSQL does not auto-update simple join views; SQLite requires an `INSTEAD OF` trigger.

</details>

### Exercise 15 — Updating two tables in a JOIN

Why is `SET luong = ..., ten_phong = ...` inside a single `UPDATE` on a `JOIN` view usually invalid?

<details>
<summary>Answer</summary>

The two columns belong to **two different base tables**. Most DBMSs forbid modifying two base tables in a single automatic view `UPDATE`. Use explicit transactions, procedures, or triggers.

</details>

### Exercise 16 — Key preservation

In which DBMS is the term **key-preserved table** especially important when evaluating `UPDATE` through a join view?

<details>
<summary>Answer</summary>

**Oracle Database.** Key preservation determines whether columns of a source table in a join result can be updated under Oracle's rules.

</details>

### Exercise 17 — PostgreSQL

List several signs that disqualify a PostgreSQL simple view from being automatically updatable.

<details>
<summary>Answer</summary>

Multiple `FROM` sources/`JOIN`, `GROUP BY`, `HAVING`, `DISTINCT`, `UNION`/`INTERSECT`/`EXCEPT`, `LIMIT`/`OFFSET`, aggregates, and window/set-returning functions per PostgreSQL rules. Expression columns are also not directly updatable.

</details>

### Exercise 18 — MySQL MERGE

Is MySQL's `ALGORITHM=MERGE` in `CREATE VIEW` an UPSERT `MERGE` statement?

<details>
<summary>Answer</summary>

**No.** `ALGORITHM=MERGE` describes how MySQL evaluates the view. It is not the DML `MERGE` statement for inserting/updating.

</details>

### Exercise 19 — TEMPTABLE

Why are MySQL views using `ALGORITHM=TEMPTABLE` usually non-updatable?

<details>
<summary>Answer</summary>

Because view results are processed using a temporary table during query execution, losing the direct one-to-one base-row mapping required for MySQL updatable views.

</details>

### Exercise 20 — Multi-row SQL Server triggers

In a SQL Server `INSTEAD OF UPDATE` trigger, why must you never assume `inserted` holds only one row?

<details>
<summary>Answer</summary>

A single `UPDATE` statement can affect many rows. `inserted`/`deleted` are **row sets**, so the trigger must be written **set-based** to handle all rows.

</details>

### Exercise 21 — Oracle dictionary

Which Oracle data dictionary view inspects `UPDATABLE`/`INSERTABLE`/`DELETABLE` columns?

<details>
<summary>Answer</summary>

**`USER_UPDATABLE_COLUMNS`** (or the corresponding dictionary views per privileges/schema).

</details>

### Exercise 22 — SQLite

If you create a simple view in SQLite without any trigger, is an `UPDATE` on the view automatically forwarded to the base table?

<details>
<summary>Answer</summary>

**No.** SQLite views are read-only by default; DML through a view requires an appropriate `INSTEAD OF` trigger.

</details>

### Exercise 23 — SQLite CHECK OPTION

Does SQLite support PostgreSQL-style `WITH CHECK OPTION` to automatically block rows from leaving a view?

<details>
<summary>Answer</summary>

**It lacks the `WITH CHECK OPTION` view syntax.** You can implement equivalent checks inside an `INSTEAD OF` trigger using `RAISE(ABORT, ...)` and validation logic.

</details>

### Exercise 24 — INSERT through a view

A view selects only `ma_nv, ten_nv`, while the base table has `luong NOT NULL` with no `DEFAULT`. Can an `INSERT` specifying only those two columns fail?

<details>
<summary>Answer</summary>

**Yes.** The base table still requires a value for `luong`. An updatable view does not bypass hidden `NOT NULL` columns.

</details>

### Exercise 25 — Staging tables

If you create a temporary table from `SELECT ... FROM nhan_vien` and then `UPDATE` that temporary table, does `nhan_vien` change automatically?

<details>
<summary>Answer</summary>

**No.** A temporary/staging table holds its own data. Updating the base table requires a separate `UPDATE`/`MERGE`.

</details>

### Exercise 26 — Materialized views

Should a PostgreSQL materialized view be updated row-by-row to edit `nhan_vien` like a simple view?

<details>
<summary>Answer</summary>

**No.** PostgreSQL materialized views store results and use `REFRESH`; do not treat row-by-row `UPDATE` on them as a way to modify base tables.

</details>

### Exercise 27 — Privileges

If a view is structurally updatable, is the current user guaranteed to be allowed to `UPDATE` it?

<details>
<summary>Answer</summary>

**No.** DML privileges, ownership/security context, RLS, constraints, and triggers still apply. Structural capability does not equal authorization.

</details>

### Exercise 28 — Multi-tenant

Why can `UPDATE v_active_tenant ... WHERE ma_nv = 101` be wrong when multiple tenants share `ma_nv`?

<details>
<summary>Answer</summary>

It can modify rows belonging to other tenants. Always filter by **`tenant_id` + `ma_nv`** from an authenticated context alongside proper security controls.

</details>

### Exercise 29 — Optimistic versioning

What condition should be added to update employee 101 only if the version is still 5?

<details>
<summary>Answer</summary>

~~~sql
UPDATE v_nv_version
SET luong = 15000000,
    phien_ban = phien_ban + 1
WHERE ma_nv = 101
  AND phien_ban = 5;
~~~

If routed through an `INSTEAD OF` trigger, the version check must be inside the base-table `UPDATE` to prevent race conditions.

</details>

### Exercise 30 — True or False

"Adding `WITH CHECK OPTION` makes a `GROUP BY` view able to `UPDATE` total salary." True or false?

<details>
<summary>Answer</summary>

**False.** `CHECK OPTION` only validates post-change rows on a view that already supports DML; it never invents a way to distribute aggregate totals back to source rows.

</details>

### Exercise 31 — Single-column trigger

An `INSTEAD OF UPDATE` trigger writes only `luong`, yet a client passes `SET ten_nv = ...`. What is the risk?

<details>
<summary>Answer</summary>

The change to `ten_nv` could be **silently ignored**, tricking the client into believing it succeeded. The trigger/API should explicitly reject unsupported columns or support all intended columns.

</details>

### Exercise 32 — Designing a portable approach

You need salary updates through a view across PostgreSQL, SQL Server, and SQLite. Can you rely on one identical `CREATE VIEW` and `UPDATE` statement everywhere?

<details>
<summary>Answer</summary>

**No.** PostgreSQL and SQL Server support simple updatable views conditionally; SQLite requires an `INSTEAD OF` trigger. Design DBMS-specific write layers or use a unified application API/procedure and test each engine.

</details>

### Exercise 33 — CHECK OPTION and direct base-table edits

If an `ACTIVE` view has `CHECK OPTION`, can someone with direct `UPDATE` privilege on `nhan_vien` set `trang_thai = 'INACTIVE'` on the base table?

<details>
<summary>Answer</summary>

**Yes**, unless other constraints or permissions forbid it. A view's `CHECK OPTION` does not block direct base-table operations.

</details>

### Exercise 34 — Synthesis question

A view joins employees and departments showing `ma_nv, ten_nv, luong, ten_phong`. Business rules permit updating only `luong`, require non-negative salaries, prevent lost updates if version changed, and require auditing. Which protection layers will you combine?

<details>
<summary>Answer</summary>

- Verify `JOIN` view `UPDATE` support per DBMS; use an `INSTEAD OF` trigger/procedure if needed.
- Allow modifying only `luong`; reject changes to any other column.
- `CHECK (luong >= 0)` on `nhan_vien`.
- Identify rows by `ma_nv` and `tenant_id` (if multi-tenant).
- Check `phien_ban` in the base-table `UPDATE`, then increment the version.
- Write audit records for effective changes inside the transaction.
- Test single-row, multi-row, constraint failures, stale versions, permissions, and rollbacks.

</details>

## 43. Comprehensive Scenario: Using a View as a Safe Write Interface

An HR app is allowed only to **edit contact info of `ACTIVE` employees**, never salary or department. Requirements:

- Each employee has unique key `ma_nv` (and `tenant_id` if multi-tenant).
- Editable fields are `email` and `so_dien_thoai`.
- `INACTIVE` employees cannot be edited through this interface.
- Clients cannot change `trang_thai` to move rows into/out of the view.
- Every edit must record `updated_at`/audit and handle concurrency.

### 43.1. Approach on DBMSs supporting simple updatable views

Create a view exposing only needed columns:

~~~sql
CREATE VIEW v_lien_he_active AS
SELECT
    ma_nv,
    email,
    so_dien_thoai,
    trang_thai,
    phien_ban
FROM nhan_vien
WHERE trang_thai = 'ACTIVE'
WITH CHECK OPTION;
~~~

This assumes the table also has `email`, `so_dien_thoai`, `phien_ban` and the DBMS supports the syntax. In practice, you may not want `trang_thai` exposed as an editable column; use column-level privileges or another security design if so.

DML:

~~~sql
UPDATE v_lien_he_active
SET email = :email_moi,
    phien_ban = phien_ban + 1
WHERE ma_nv = :id
  AND phien_ban = :expected_version;
~~~

You **must** test whether this `UPDATE` is allowed per column, behaves as intended, and enforces permissions before production rollout. `CHECK OPTION` prevents rows from leaving the view, but **does not block privileged callers** from setting other exposed columns like `luong` if present; restrict columns via grants/APIs.

### 43.2. Approach on SQLite or complex views

Create an `INSTEAD OF` trigger that checks:

1. `OLD` row is `ACTIVE`.
2. Caller modified only allowed contact fields.
3. `NEW` values pass validation.
4. `UPDATE` base table using **`ma_nv` + old version**.
5. If zero base rows match, signal a conflict.
6. Ensure auditing and transactional integrity.

View triggers decouple the write contract from base-table structure, but the implementation must guard **the entire `UPDATE` operation**, not merely run an unguarded `UPDATE` skipping validations.

### 43.3. Test checklist

- `ACTIVE` employee updates email successfully.
- `INACTIVE` employee is rejected / 0 rows affected.
- Client cannot modify `luong`.
- Client cannot change `trang_thai` if forbidden.
- Duplicate `UNIQUE` email (if applicable) is handled cleanly.
- Stale version does not overwrite newer changes.
- Trigger logs audit records accurately for multi-row updates.
- Transaction rollback leaves no partial side effects.
- Callers cannot bypass the view via base-table permissions.

## 44. Summary to Remember

1. An **ordinary view** is a `SELECT` interface to underlying data; `UPDATE` through a view, when allowed, modifies the **base table**.
2. "Updatable view" is a **conditional capability**, not a default property of every view.
3. A simple view over **one table with direct column references** is the classic auto-updatable case in PostgreSQL, MySQL, SQL Server, and Oracle; **SQLite does not auto-update views**.
4. **Computed columns**, aggregates, `GROUP BY`, `DISTINCT`, `UNION`, and window functions normally lack direct `UPDATE` mappings.
5. **`JOIN` views** have DBMS-specific limits: Oracle relies on **key-preserved tables**, MySQL/SQL Server allow single-table updates conditionally, and PostgreSQL usually requires triggers/rules for `JOIN` views.
6. **`WITH CHECK OPTION`** verifies that rows after `INSERT`/`UPDATE` through the view still match its filter; it does not block `DELETE` or direct base-table writes.
7. **`LOCAL`/`CASCADED`** in PostgreSQL/MySQL control condition scope across stacked views; do not port blindly to other engines.
8. **`INSTEAD OF` triggers** allow implementing writes through complex views in PostgreSQL, SQL Server, Oracle, and SQLite; MySQL has no equivalent view `INSTEAD OF` trigger.
9. Triggers must validate **columns, multi-row sets, and keys**, reject unsupported edits, and handle concurrency.
10. **`INSERT`** through a view also depends on `NOT NULL`, `DEFAULT`, generated columns, `UNIQUE`, `FK`, and `CHECK` constraints on base tables.
11. **`DELETE`** through a view can actually delete base rows; do not confuse it with hiding rows or soft deletes.
12. **Materialized/indexed views** and **staging/temp tables** have different storage and write semantics from ordinary views.
13. Privileges, RLS, security context, tenant isolation, and transactions still determine whether writes succeed safely.
14. Inspect metadata, DBMS version, constraints, triggers, and actual changed row counts; **a SQL statement that runs without error does not prove business correctness**.
15. Good design answers: **Which table does the view map to, which DML operations are allowed, which invariants must hold post-update, and how are concurrent edits controlled?**

### DBMS Reference Documentation

When implementing in production, read the official documentation for your **exact version**:

- **PostgreSQL Documentation:** CREATE VIEW, Automatically Updatable Views, WITH CHECK OPTION, CREATE TRIGGER, INSTEAD OF Triggers, information_schema.views, Row Security Policies.
- **MySQL Reference Manual:** Updatable and Insertable Views, View Processing Algorithms, WITH CHECK OPTION, INFORMATION_SCHEMA.VIEWS, SQL SECURITY.
- **Microsoft Learn — SQL Server:** CREATE VIEW (Transact-SQL), Modify Data Through a View, WITH CHECK OPTION, CREATE TRIGGER, INSTEAD OF Triggers, inserted/deleted Tables, SCHEMABINDING.
- **Oracle Database SQL Language Reference:** CREATE VIEW, UPDATE Statement, DML on Join Views, Key-Preserved Tables, WITH CHECK OPTION, WITH READ ONLY, INSTEAD OF Triggers, USER_UPDATABLE_COLUMNS.
- **SQLite Documentation:** CREATE VIEW, CREATE TRIGGER, INSTEAD OF Triggers, RAISE(), sqlite_schema, changes()/sqlite3_changes().
- **Java JDBC Documentation:** PreparedStatement, executeUpdate, transaction management and driver-specific row-count semantics.

**Final self-check question:** **"When updating a row through a view, can the DBMS unambiguously identify which base-table row and columns to modify, will the resulting row still satisfy the view's conditions, and is the caller genuinely authorized to perform that operation?"** Answering these three parts avoids most view-updating pitfalls across SQL engines.
