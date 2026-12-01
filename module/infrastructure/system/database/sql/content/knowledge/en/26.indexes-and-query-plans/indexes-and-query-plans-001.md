# How Indexes Support Queries at the SQL Level

A SQL table can contain millions of orders. A user opens the list of "orders for organization 10, paid, newest first" and expects the first page to appear quickly. If the database had to read every row, filter, and then sort the entire result set, the cost could be huge. An **index** is an auxiliary data structure that helps the DBMS find the needed rows, or read them in a useful order, **without necessarily scanning the entire table**.

However, merely adding a `CREATE INDEX` statement does not guarantee a fast query. An index is just **one of many access paths** that the query optimizer/planner can choose. Depending on data volume, condition selectivity, column order, the number of rows to read, join strategy, sorting operations, and page read cost, a full table scan is sometimes better.

This lesson belongs to **Database SQL → Indexes and Query Plans**. We focus on **how indexes serve SQL statements**: `WHERE`, `JOIN`, `ORDER BY`, `LIMIT`, `GROUP BY`, `DISTINCT`, composite indexes, covering indexes, partial/expression indexes, how to read `EXPLAIN`, and write trade-offs. The main examples use **PostgreSQL**; the end of the lesson compares MySQL/InnoDB, SQL Server, Oracle, and SQLite.

## 1. Visualizing Tables and Indexes as Two Ways to Find Data

Suppose the `don_hang` table has one million rows. Each row stores `id`, `to_chuc_id`, `khach_hang_id`, `trang_thai`, `tao_luc`, and `tong_tien`.

Query:

~~~sql
SELECT id, tao_luc, tong_tien
FROM don_hang
WHERE to_chuc_id = 10
  AND trang_thai = 'DA_THANH_TOAN'
ORDER BY tao_luc DESC, id DESC
LIMIT 20;
~~~

There are two basic mental models:

**Without using a suitable index:** the database reads a large amount of data from the table, checks the conditions for each row, identifies the matching set, and then may have to sort to retrieve the top 20 rows.

**Using a suitable index:** the database can navigate to the key group for organization 10 and status `DA_THANH_TOAN` in the index, continue reading in `tao_luc DESC, id DESC` order, and stop once it has the 20 required rows, provided other conditions allow it.

~~~mermaid
flowchart TB
    Q["SQL: filter + ORDER BY + LIMIT"] --> P{"Planner chooses access path"}
    P --> S["Sequential scan\nRead rows from table"]
    P --> I["Index scan\nLocate keys in index"]
    S --> F["Check conditions\nMay sort"]
    I --> H["Read matching rows\nMay already be in order"]
    F --> R["Return results"]
    H --> R
~~~

This is a conceptual model, **not a guaranteed prediction of a specific execution plan**. Indexes also incur lookup and base-table fetch costs; if the condition returns most of the table, sequential reading may be cheaper.

### 1.1. What Does an Index Store?

In PostgreSQL, a B-tree index typically stores **sorted key values** and pointers to row versions in the table. The physical table and the B-tree are **two separate structures**. An index is not a complete copy of the entire table.

Illustration:

~~~text
Table (heap)
┌───────────┬────────────┬──────────────┬─────────┐
│ id        │ to_chuc_id │ trang_thai   │ ...     │
├───────────┼────────────┼──────────────┼─────────┤
│ 101       │ 10         │ DA_THANH_TOAN│ ...     │
│ 102       │ 20         │ MOI          │ ...     │
│ 103       │ 10         │ DA_THANH_TOAN│ ...     │
└───────────┴────────────┴──────────────┴─────────┘

B-tree Index (to_chuc_id, trang_thai, tao_luc)
   key 10, DA_THANH_TOAN, 2026-10-01 → row 101 location
   key 10, DA_THANH_TOAN, 2026-10-02 → row 103 location
   key 20, MOI, ...                  → row 102 location
~~~

When `tong_tien` is needed and the index does not contain that column, the engine usually has to fetch it from the table. Therefore, **finding a few rows via an index** is often beneficial, whereas **reading nearly all rows via an index and jumping to the table** can be more expensive than scanning the table sequentially.

### 1.2. Indexes Do Not Change the Logical Meaning of SELECT

An index usually improves **how a query is executed**, not the valid SQL result set. A SQL query without `ORDER BY` still **has no guaranteed output order**, even if the planner happens to use a B-tree in key order.

Therefore, do not write applications based on the assumption:

> "There is an index on the date column, so SELECT will always return rows in ascending date order."

To require an ordering, you must use an explicit **`ORDER BY`**.

## 2. PostgreSQL Practice Dataset

The sample table stores orders across multiple organizations, with some repeated customers and duplicate creation timestamps to illustrate tie-breaker keys when sorting.

~~~sql
CREATE TEMP TABLE don_hang_idx (
    id BIGINT PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    khach_hang_id INTEGER NOT NULL,
    trang_thai TEXT NOT NULL
        CHECK (trang_thai IN (
            'MOI', 'DANG_XU_LY', 'DA_THANH_TOAN', 'DA_HUY'
        )),
    tao_luc TIMESTAMPTZ NOT NULL,
    tong_tien NUMERIC(12, 2) NOT NULL CHECK (tong_tien >= 0),
    kenh TEXT NOT NULL,
    ghi_chu TEXT
);

INSERT INTO don_hang_idx
    (id, to_chuc_id, khach_hang_id,
     trang_thai, tao_luc, tong_tien, kenh, ghi_chu)
VALUES
    (101, 10, 501, 'MOI',           '2026-10-01 08:00+07', 150000, 'WEB', NULL),
    (102, 10, 502, 'DA_THANH_TOAN', '2026-10-01 09:00+07', 250000, 'APP', NULL),
    (103, 10, 501, 'DA_THANH_TOAN', '2026-10-02 09:00+07', 330000, 'WEB', NULL),
    (104, 20, 701, 'DA_THANH_TOAN', '2026-10-02 10:00+07', 420000, 'APP', NULL),
    (105, 10, 503, 'DANG_XU_LY',    '2026-10-03 08:00+07', 180000, 'WEB', 'Urgent'),
    (106, 10, 502, 'DA_THANH_TOAN', '2026-10-03 08:00+07', 510000, 'APP', NULL),
    (107, 20, 702, 'MOI',           '2026-10-03 09:00+07',  90000, 'WEB', NULL),
    (108, 10, 501, 'DA_HUY',        '2026-10-04 08:00+07', 120000, 'APP', NULL),
    (109, 10, 504, 'DA_THANH_TOAN', '2026-10-04 08:00+07', 700000, 'WEB', NULL),
    (110, 10, 503, 'DA_THANH_TOAN', '2026-10-05 09:00+07', 215000, 'APP', NULL),
    (111, 20, 701, 'DANG_XU_LY',    '2026-10-05 09:00+07', 340000, 'APP', NULL),
    (112, 10, 502, 'MOI',           '2026-10-05 09:00+07',  80000, 'WEB', NULL),
    (113, 10, 501, 'DA_THANH_TOAN', '2026-10-06 10:00+07', 460000, 'APP', NULL),
    (114, 20, 703, 'DA_THANH_TOAN', '2026-10-06 10:00+07', 610000, 'WEB', NULL),
    (115, 10, 503, 'DA_THANH_TOAN', '2026-10-07 09:00+07', 520000, 'WEB', NULL),
    (116, 10, 504, 'MOI',           '2026-10-07 09:00+07', 110000, 'APP', NULL),
    (117, 10, 502, 'DA_THANH_TOAN', '2026-10-08 11:00+07', 750000, 'WEB', NULL),
    (118, 20, 701, 'DA_HUY',        '2026-10-08 11:00+07',  50000, 'APP', NULL),
    (119, 10, 505, 'DANG_XU_LY',    '2026-10-09 12:00+07', 160000, 'WEB', NULL),
    (120, 10, 501, 'DA_THANH_TOAN', '2026-10-10 12:00+07', 810000, 'APP', NULL);

ANALYZE don_hang_idx;
~~~

There are **20 rows**, of which organization 10 has **15 rows** and organization 20 has **5 rows**. The table has primary key `id`, so PostgreSQL has already created a unique index on `id`.

Verification:

~~~sql
SELECT to_chuc_id, trang_thai, COUNT(*) AS so_don
FROM don_hang_idx
GROUP BY to_chuc_id, trang_thai
ORDER BY to_chuc_id, trang_thai;

SELECT id, to_chuc_id, tao_luc, tong_tien
FROM don_hang_idx
ORDER BY tao_luc DESC, id DESC;
~~~

**Note on scale:** 20 rows is far too small to expect the planner to always choose an index. PostgreSQL may decide that `Seq Scan` is cheaper than `Index Scan`. The examples here aim to explain **mechanics and design**, not to use metrics from a 20-row table to draw conclusions about performance at millions of rows.

## 3. B-tree: The Most Common Index Type

**B-tree** is suitable for many filtering and ordered sorting conditions:

- Equality comparisons: `=`;
- Range comparisons: `<`, `<=`, `>`, `>=`;
- Many cases of `BETWEEN`, `IN`, `IS NULL`;
- Ascending/descending `ORDER BY` on suitably ordered columns;
- Certain character prefix conditions depending on collation/operator class.

Example:

~~~sql
CREATE INDEX idx_don_hang_org
ON don_hang_idx (to_chuc_id);
~~~

Query:

~~~sql
SELECT id, trang_thai, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10;
~~~

The optimizer **may** use the index to find rows with key `to_chuc_id = 10`. However, the sample data has **15/20 = 75%** of rows belonging to organization 10; reading most of the table via an index may not beat a sequential scan.

### 3.1. An Index Is a Physical Structure, Not a Business Rule

The statement:

~~~sql
CREATE INDEX idx_don_hang_org
ON don_hang_idx (to_chuc_id);
~~~

**does not mean** only existing organizations can be inserted, nor does it prevent two rows from having the same organization. It is a **non-unique index** that supports access.

To enforce a uniqueness constraint:

~~~sql
-- Example on another table:
CREATE UNIQUE INDEX uq_ma_don_tren_to_chuc
ON don_hang (to_chuc_id, ma_don);
~~~

`UNIQUE` serves both as an index structure and to enforce a **data rule**. However, even unique indexes have nuances regarding `NULL` and collation that differ across DBMSs.

### 3.2. One Index Is Not Multiple Independently Sorted Copies

An index on `(to_chuc_id, tao_luc)` helps queries sorted by **to_chuc_id then tao_luc**, rather than automatically acting like two independent indexes on `to_chuc_id` and `tao_luc`. A multi-column structure has a key ordering **from left to right**.

## 4. Selectivity and Why the Planner Might Skip an Index

Two conditions:

~~~sql
WHERE id = 117
~~~

and:

~~~sql
WHERE to_chuc_id = 10
~~~

can have very different selectivity. On the sample table:

- `id = 117` matches **1/20 rows**.
- `to_chuc_id = 10` matches **15/20 rows**.

**Selectivity** is the fraction of rows matching a condition (smaller means more selective). **Cardinality** in the planner context typically refers to the expected number of rows in a result set or the number of distinct values in a column, depending on the documentation in use.

A query with `WHERE id = 117` usually has a clear reason to use the primary key index when the table is large enough. With `WHERE to_chuc_id = 10` returning most of the table, reading all data sequentially can be better.

### 4.1. Do Not Invent Hard Percentage Threshold Rules

There is no universal rule like "an index is always faster if under 10% of rows". Cost depends on:

- Row size and index size;
- Whether data is in cache or must be read from disk;
- Correlation between index order and how rows are physically stored;
- Number of columns to return (whether base-table fetches are needed);
- Number of random table accesses;
- I/O, CPU, and memory speeds;
- Downstream `JOIN`, `ORDER BY`, `GROUP BY`, and `LIMIT` operations.

A low-selectivity condition can still benefit from an index if only **the first few rows in order** are needed; conversely, a seemingly selective condition with expensive computations/lookups does not guarantee a good plan.

### 4.2. Statistics Help the Planner Estimate

PostgreSQL stores statistics on value distributions, number of distinct values, and related characteristics. The command:

~~~sql
ANALYZE don_hang_idx;
~~~

updates statistical information for the sample table. On large tables that change frequently, stale statistics can cause the planner to **misestimate row counts**, leading to suboptimal access paths or join strategies.

Do not simply add an index and ignore **ANALYZE**, skewed data distributions, or multi-column conditions that are statistically correlated.

## 5. How Indexes Serve WHERE

Statement:

~~~sql
SELECT id, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND khach_hang_id = 501;
~~~

If you create an index:

~~~sql
CREATE INDEX idx_don_hang_org_khach
ON don_hang_idx (to_chuc_id, khach_hang_id);
~~~

the database can narrow the index range using both equality conditions.

In PostgreSQL, `EXPLAIN` might show:

~~~text
Index Scan using idx_don_hang_org_khach on don_hang_idx
  Index Cond: ((to_chuc_id = 10) AND (khach_hang_id = 501))
~~~

This is an **illustrative example of what may appear**, not stdout measured from the sample table. On 20 rows, the actual plan may be a Seq Scan.

### 5.1. Index Cond and Filter Are Not the Same Thing

In a PostgreSQL plan:

- **Index Cond**: the portion of the condition that can be used to bound or check via the plan's index access mechanism.
- **Filter**: remaining conditions that must be applied to rows already retrieved by the node.
- **Rows Removed by Filter**: the number of rows discarded at the Filter step when execution metrics are present.

Example:

~~~sql
SELECT id, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND tong_tien >= 500000;
~~~

If there is only an index on `to_chuc_id`, the condition `tong_tien >= 500000` may have to be applied as a **Filter** after fetching rows for the organization. A composite index or another index could help depending on the conditions and plan, but putting both columns into an index does not automatically make it the fastest choice.

### 5.2. Not Every WHERE Condition Accesses an Index Well

Example:

~~~sql
WHERE lower(ten_khach) = 'an'
~~~

A regular B-tree index on `ten_khach` may not be able to serve the expression `lower(ten_khach)` directly. To index an expression, you can use an **expression index** in PostgreSQL; see Section 12.

An index does not work merely because "a column name appears in the WHERE clause", but rather based on **whether the condition matches the keys/expressions/operators supported by the index**.

## 6. Multi-Column Indexes: Column Order Matters Greatly

Example for an orders screen:

~~~sql
SELECT id, tao_luc, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND trang_thai = 'DA_THANH_TOAN'
  AND tao_luc >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
ORDER BY tao_luc DESC, id DESC
LIMIT 5;
~~~

A correspondingly oriented index:

~~~sql
CREATE INDEX idx_don_hang_loc_sap_xep
ON don_hang_idx (
    to_chuc_id,
    trang_thai,
    tao_luc DESC,
    id DESC
);
~~~

Idea:

1. `to_chuc_id = 10` narrows by the first key prefix.
2. `trang_thai = 'DA_THANH_TOAN'` narrows further by the second key.
3. The range condition on `tao_luc` supports searching within the time window.
4. `ORDER BY tao_luc DESC, id DESC` can be compatible with the index's read order.
5. `LIMIT 5` can allow stopping once enough results are found, instead of processing all matching rows.

### 6.1. The "equality → range/order" Rule of Thumb

A useful heuristic when designing multi-column B-trees is:

- Put frequently used **equality filter** columns in the prefix;
- Then consider **range filter or sort** columns;
- Add a unique tie-breaker key if a deterministic order is needed;
- Do not blindly add every WHERE column.

For example:

~~~sql
CREATE INDEX idx_tra_cuu
ON don_hang_idx (to_chuc_id, trang_thai, tao_luc);
~~~

does not mean a query with only `WHERE tao_luc >= ...` will always use this index as effectively as an index starting with `tao_luc`.

### 6.2. Leftmost Prefix: Understand It Correctly and Do Not Absolutize It

With an index `(A, B, C)`, queries:

| Condition | Ability to exploit composite index |
| --- | --- |
| `A = ?` | Usually exploits prefix well |
| `A = ? AND B = ?` | Usually exploits even better |
| `A = ? AND B = ? AND C >= ?` | Usually can narrow by prefix then range |
| Only `B = ?` | Missing prefix A; effectiveness depends on DBMS, statistics, and technique |
| Only `C = ?` | Missing prefix A/B; usually not ideal |
| `A >= ? AND B = ?` | Range on A may limit further narrowing by B |

The leftmost prefix rule is very useful, but it is **not a law forbidding the planner from using an index** when the leading column is missing. PostgreSQL in supporting versions can use techniques such as **skip scan** under favorable conditions; DBMSs can also scan the index then filter, use a bitmap scan, or pick other options. What must be distinguished is **whether the index is used** versus **how much work the index eliminates**.

### 6.3. Changing WHERE Order Does Not Mean Changing the Index

Two clauses:

~~~sql
WHERE to_chuc_id = 10 AND trang_thai = 'DA_THANH_TOAN'
~~~

and:

~~~sql
WHERE trang_thai = 'DA_THANH_TOAN' AND to_chuc_id = 10
~~~

are logically equivalent for the non-NULL columns in the example data. The order in which you write the two predicates in `WHERE` **does not force the planner to look them up in that order**. What matters is the **column order in the index definition** and the query pattern.

### 6.4. Do Not Design Two Equality Columns by a Single Slogan

For two conditions `A = ? AND B = ?`, whether column A or B comes first in the index also depends on:

- Are there queries filtering only by A or only by B?
- Is ORDER BY needed after filtering by one of the two?
- Is the data distribution skewed?
- Do other queries use the same index?
- Does the index also serve JOIN and LIMIT?

The **workload** determines the optimal column order, not just a single slogan like "the column with the highest selectivity always comes first".

## 7. Indexes Can Serve ORDER BY and LIMIT

Even when WHERE is not very selective, an index can be helpful if the query needs to **fetch the first few rows in order**.

~~~sql
CREATE INDEX idx_don_hang_moi_nhat
ON don_hang_idx (to_chuc_id, tao_luc DESC, id DESC);

SELECT id, tao_luc, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
ORDER BY tao_luc DESC, id DESC
LIMIT 3;
~~~

For the sample data, the three newest orders for organization 10 are **120, 119, 117**. The index can help return those rows without sorting a large set, provided the plan is suitable.

### 7.1. Deterministic Tie-Breaker Key

If you only use:

~~~sql
ORDER BY tao_luc DESC
~~~

two orders with the same `tao_luc` can **tie**. SQL does not specify the relative order between rows with identical values. Use:

~~~sql
ORDER BY tao_luc DESC, id DESC
~~~

to obtain a **total order** when `id` is unique.

### 7.2. Indexes Reduce Sorting but Do Not Always Eliminate All Sorts

If the index is:

~~~sql
ON don_hang_idx (to_chuc_id, tao_luc DESC)
~~~

and the query sorts by `tao_luc DESC, id DESC`, the index already provides partial order. The planner may need an additional sort on `id`, or use **incremental sort** depending on the version and plan.

If the query changes to:

~~~sql
ORDER BY tong_tien DESC
~~~

an index on `tao_luc` does not naturally provide order by total amount. To optimize, consider another index or accept a Sort step.

### 7.3. Keyset Pagination and Indexes

The next page of the newest orders screen can often use keyset pagination:

~~~sql
SELECT id, tao_luc, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND (tao_luc, id) <
      (TIMESTAMPTZ '2026-10-08 11:00:00+07', 117)
ORDER BY tao_luc DESC, id DESC
LIMIT 3;
~~~

The pair comparison `<` corresponds to moving **after** the `(tao_luc, id)` cursor in descending order. An index `(to_chuc_id, tao_luc DESC, id DESC)` can help.

Do not use `OFFSET 100000` as the default solution for deep pages: even when using an index, the engine may still need to walk through a large number of skipped rows. Keyset pagination can be more efficient, but requires a deterministic sort key and an appropriate pagination contract.

## 8. Indexes Serving JOIN

A common JOIN:

~~~sql
SELECT
    k.id,
    k.ten,
    d.id AS don_hang_id,
    d.tong_tien
FROM khach_hang AS k
JOIN don_hang AS d
  ON d.khach_hang_id = k.id
WHERE k.id = 501;
~~~

If `khach_hang.id` is the primary key, the customer table has a corresponding index. With many orders per customer, an index:

~~~sql
CREATE INDEX idx_don_hang_khach
ON don_hang (khach_hang_id);
~~~

can help find orders matching `k.id`. This pattern is especially useful when the planner picks **Nested Loop Join**: each customer from the outer side leads to a lookup of orders on the inner side.

### 8.1. Foreign Keys Do Not Always Automatically Create Indexes

Some DBMSs do not automatically create an index on **the referencing foreign key column in the child table** just because a FOREIGN KEY exists. In PostgreSQL, declaring:

~~~sql
FOREIGN KEY (khach_hang_id) REFERENCES khach_hang(id)
~~~

does not automatically create an index on `don_hang.khach_hang_id`. The referenced key on the parent side usually has a PK/UNIQUE constraint with an index, whereas the child side may need its own index to optimize JOINs and parent row checks/deletes/updates.

**This does not mean every FK needs its own index:** consider size, JOIN frequency, DML, and existing composite indexes.

### 8.2. Indexes Do Not Force the Planner to Use Nested Loop

A JOIN on large tables may suit:

- **Nested Loop**: often favorable when the outer side has few rows and the inner side has a good index.
- **Hash Join**: can be efficient when reading many rows and matching keys via a hash table.
- **Merge Join**: leverages sorted inputs or inputs that can be sorted efficiently, fitting corresponding join conditions.

A new index may change the plan choice, but a **Hash Join with sequential scans** is sometimes faster than millions of random index lookups.

### 8.3. Multi-Tenant JOINs Need Proper Keys

If a system can have the same `khach_hang_id` across multiple organizations, a JOIN condition only on `khach_hang_id` can mismatch data. The right pattern when the business key is composite:

~~~sql
ON d.to_chuc_id = k.to_chuc_id
AND d.khach_hang_id = k.id
~~~

In that case, consider an index `(to_chuc_id, khach_hang_id)` on the appropriate side. **An index cannot fix a logically wrong JOIN**.

## 9. Indexes in GROUP BY and DISTINCT

Aggregation query:

~~~sql
SELECT khach_hang_id, COUNT(*) AS so_don
FROM don_hang_idx
WHERE to_chuc_id = 10
GROUP BY khach_hang_id;
~~~

Index:

~~~sql
CREATE INDEX idx_don_hang_org_nhom_khach
ON don_hang_idx (to_chuc_id, khach_hang_id);
~~~

can help read organization 10's rows in `khach_hang_id` order, which is favorable for some group-based aggregation plans.

However, PostgreSQL may choose **HashAggregate**, **GroupAggregate**, or another strategy. An index **does not automatically turn COUNT(*) into O(1)**: the database still has to determine which rows actually count under the MVCC snapshot and query conditions.

### 9.1. DISTINCT Can Benefit from Index Order

~~~sql
SELECT DISTINCT khach_hang_id
FROM don_hang_idx
WHERE to_chuc_id = 10
ORDER BY khach_hang_id;
~~~

An index `(to_chuc_id, khach_hang_id)` can place identical values adjacent to each other, convenient for unique/streaming processing. However, the plan may differ if the dataset is small or the planner estimates hash/sort is better.

### 9.2. Indexes Do Not Change the Definition of Grain

If a JOIN causes an order to appear in multiple rows, adding an index will not make `COUNT(*)` revert to counting unique orders. You must handle the **result grain** via a proper JOIN or `COUNT(DISTINCT d.id)` when business logic requires it.

## 10. Covering Indexes and Index Only Scan

A query needs to return:

~~~sql
SELECT tao_luc, id, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
ORDER BY tao_luc DESC, id DESC
LIMIT 20;
~~~

If the index only contains `to_chuc_id, tao_luc, id`, the `tong_tien` column must be fetched from the base table. PostgreSQL supports **INCLUDE** to carry payload columns into the B-tree without making them sort key columns:

~~~sql
CREATE INDEX idx_don_hang_cover
ON don_hang_idx (to_chuc_id, tao_luc DESC, id DESC)
INCLUDE (tong_tien);
~~~

| Component | Role |
| --- | --- |
| `to_chuc_id` | Filter key |
| `tao_luc DESC` | Sort/time key |
| `id DESC` | Tie-breaker sort key |
| `INCLUDE (tong_tien)` | Payload column so it can be read from the index |

### 10.1. Index Only Scan Does Not Guarantee "Zero Heap Access"

PostgreSQL uses **MVCC**. An index entry does not by itself hold all information needed to determine whether a row version is visible to the current transaction. An **Index Only Scan** effectively avoids reading the heap only if the **visibility map** indicates the corresponding data pages are all-visible; otherwise, the engine may still have to check the heap.

Therefore, `EXPLAIN (ANALYZE, BUFFERS)` may display:

~~~text
Index Only Scan using idx_don_hang_cover ...
  Heap Fetches: ...
~~~

High `Heap Fetches` is not proof that the index is broken; it can be due to visibility map state, a frequently updated table, or current conditions. An index covering the required columns **is a necessary condition for many index-only scans**, though not necessarily sufficient.

### 10.2. INCLUDE Is Not Free

INCLUDE columns make the index larger, increasing write, storage, and cache costs. Do not put every SELECT column into INCLUDE out of habit, especially large or frequently updated TEXT/JSON columns. An overly wide index can be slower than reading the base table for a small number of rows.

### 10.3. Covering Depends on the DBMS

MySQL/InnoDB, SQL Server, and PostgreSQL have different concepts/implementations for satisfying a query from an index. For example, SQL Server has nonclustered indexes with INCLUDE and can incur a **Key Lookup** if columns are missing; MySQL InnoDB secondary indexes contain the primary key, but do not use PostgreSQL-style INCLUDE syntax.

## 11. Partial Indexes: Indexing Only the Rows That Matter

A queue may have huge numbers of completed orders but very few `MOI` or `DANG_XU_LY` orders. If the application primarily fetches pending orders, you can create a **partial index** on the subset:

~~~sql
CREATE INDEX idx_don_hang_cho_xu_ly
ON don_hang_idx (to_chuc_id, tao_luc, id)
WHERE trang_thai = 'MOI';
~~~

Matching query:

~~~sql
SELECT id, tao_luc
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND trang_thai = 'MOI'
ORDER BY tao_luc, id
LIMIT 10;
~~~

This index **does not contain** rows with other statuses. It can be small and efficient if `MOI` makes up a tiny fraction of a large table.

### 11.1. The Query Condition Must Imply the Index Predicate

A partial index:

~~~sql
WHERE trang_thai = 'MOI'
~~~

can only be used when the planner **can prove** the query only needs rows belonging to that set. If the SQL query has:

~~~sql
WHERE trang_thai IN ('MOI', 'DA_THANH_TOAN')
~~~

then a partial index containing only `MOI` **does not cover the entire result set**, so it cannot serve all needed access paths by itself.

Additionally, with a parameterized prepared statement:

~~~sql
WHERE trang_thai = $1
~~~

a planner using a **generic plan** may not know `$1` is always `'MOI'`, so it will not necessarily pick the partial index even if most executions pass that value. Index effectiveness depends on **how plans are prepared and the ability to prove predicates at planning time**.

### 11.2. When to Avoid Partial Indexes?

Do not automatically create a partial index if statuses change constantly, queries span many different statuses, or predicates are hard to match against how the application writes SQL. Weigh read gains against index maintenance costs on each status transition.

## 12. Expression Indexes: Indexing Expressions

A case-insensitive email lookup query:

~~~sql
SELECT id
FROM khach_hang
WHERE lower(email) = 'an@example.test';
~~~

A regular index on `email` may not be used optimally for the expression `lower(email)`. PostgreSQL allows creating indexes on **expressions**:

~~~sql
CREATE INDEX idx_khach_email_lower
ON khach_hang (lower(email));
~~~

When the WHERE clause uses the matching expression, the planner can use this index.

### 12.1. The Data Normalization Problem

Case-insensitive email matching is not just a performance concern. You must define the semantics:

- Which collation is used for comparison?
- Should leading/trailing whitespace be trimmed?
- Do Unicode, special characters, or address normalization need handling?
- Should uniqueness be enforced on the normalized email or the original email?
- Should there be a separate normalized column or a suitable data type/collation?

An expression index **does not by itself define correct business logic**. If you want a uniqueness constraint on an expression, PostgreSQL also supports unique expression indexes where appropriate.

### 12.2. Avoid Wrapping Date Columns in Functions When a Range Works

A common query:

~~~sql
SELECT id
FROM don_hang_idx
WHERE (tao_luc AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
      = DATE '2026-10-05';
~~~

This condition is accurate for the local date, but can struggle to use a regular B-tree index on `tao_luc` alone because the column is wrapped in an expression. When you know the date boundaries and timezone, you can write a **half-open interval** directly on the timestamp:

~~~sql
SELECT id
FROM don_hang_idx
WHERE tao_luc >= TIMESTAMPTZ '2026-10-05 00:00:00+07'
  AND tao_luc <  TIMESTAMPTZ '2026-10-06 00:00:00+07';
~~~

This range accurately describes October 5 in the fixed UTC+07 timezone used in the example and can leverage an index on `tao_luc`. For regions with DST, you must compute **the two midnight boundaries in the business timezone** rather than blindly adding an absolute 24 hours to every day.

### 12.3. Unnecessary CASTs Can Affect Access

For example:

~~~sql
WHERE id::text = '117'
~~~

differs in access behavior from:

~~~sql
WHERE id = 117
~~~

A B-tree index on `id BIGINT` naturally suits properly typed numeric comparisons. Casting the column to TEXT can prevent the planner from using that index under the active operators/expressions. Always **bind parameters with the right type** rather than arbitrarily casting columns just to avoid type handling in application code.

## 13. LIKE, Prefixes, and String Search

A query:

~~~sql
WHERE ma_don LIKE 'WEB-%'
~~~

has a **fixed prefix**. In PostgreSQL, a B-tree index can assist certain prefix LIKE queries depending on collation and **operator class**, for example using `text_pattern_ops`:

~~~sql
CREATE INDEX idx_ma_don_pattern
ON don_hang (ma_don text_pattern_ops);
~~~

However, a query:

~~~sql
WHERE ma_don LIKE '%2026%'
~~~

has a **leading wildcard**. A regular B-tree cannot jump straight to a contiguous key range for all strings containing `'2026'` at any position.

In PostgreSQL, depending on the problem, you may consider the **pg_trgm** extension and GIN/GiST indexes for similarity search or suitable LIKE/ILIKE queries. Do not change `LIKE '%...%'` into `LIKE '...%'` just to make an index fast if doing so **changes result semantics**.

### 13.1. Indexes Do Not Replace Full-Text Search Engines

Multi-word search, stemming, ranking, language rules, and text analysis typically require proper **full-text search** mechanisms (such as `tsvector`/GIN in PostgreSQL) or a dedicated search engine. A B-tree index on a TEXT column does not solve every content search query.

## 14. OR, IN, and Combining Multiple Indexes

Example:

~~~sql
SELECT id
FROM don_hang_idx
WHERE khach_hang_id = 501
   OR khach_hang_id = 502;
~~~

The planner can use an index on `khach_hang_id`, handle `OR`, or apply an equivalent transformation depending on the DBMS. Writing:

~~~sql
WHERE khach_hang_id IN (501, 502)
~~~

is usually clearer for a list of values on the same column, though actual performance still requires inspecting the plan.

### 14.1. PostgreSQL BitmapOr and BitmapAnd

When multiple single-column indexes exist, PostgreSQL can use:

- `Bitmap Index Scan` from one or more indexes;
- `BitmapOr` to union candidate sets;
- `BitmapAnd` to intersect candidate sets;
- `Bitmap Heap Scan` to read the corresponding table pages/rows.

Example:

~~~sql
CREATE INDEX idx_don_hang_khach
ON don_hang_idx (khach_hang_id);

CREATE INDEX idx_don_hang_trang_thai
ON don_hang_idx (trang_thai);

SELECT id, tong_tien
FROM don_hang_idx
WHERE khach_hang_id = 501
  AND trang_thai = 'DA_THANH_TOAN';
~~~

On a large table, the planner **can** combine two indexes. However, it will not necessarily always do so: a composite index, single index, seq scan, or another option may have lower cost.

**Note on order:** a bitmap heap scan usually does not preserve B-tree key order. If there is an `ORDER BY`, a Sort step may be needed. This is why an **Index Scan on a composite index** is sometimes better than combining multiple separate indexes for queries with LIMIT and ORDER BY.

## 15. Unique Indexes, PRIMARY KEY, and NULL

Primary key:

~~~sql
CREATE TEMP TABLE san_pham_idx (
    id BIGINT PRIMARY KEY,
    ma_sku TEXT NOT NULL UNIQUE,
    ten TEXT NOT NULL
);
~~~

PostgreSQL automatically creates unique indexes to enforce PRIMARY KEY and UNIQUE constraints where appropriate. Therefore, you should not routinely create an extra index `ON san_pham_idx(id)` just to serve `WHERE id = ...`: it would likely be an unnecessary duplicate index.

### 15.1. UNIQUE Means Different Things with NULL

In many DBMSs, UNIQUE allows multiple NULL values depending on constraint type, version, and settings. PostgreSQL by default treats NULLs as **distinct** for unique constraints/indexes, though PostgreSQL 15+ provides the `NULLS NOT DISTINCT` option:

~~~sql
-- PostgreSQL 15+; standalone example only:
CREATE UNIQUE INDEX uq_ma_phu_mot_null
ON bang_co_ma_phu (ma_phu) NULLS NOT DISTINCT;
~~~

The table `bang_co_ma_phu` here is a **hypothetical** table, not part of the practice dataset. Avoid assuming UNIQUE-NULL rules are identical across SQL Server, Oracle, MySQL, SQLite, and PostgreSQL.

### 15.2. Indexes Can Support IS NULL

Some people think B-trees do not store NULL information. In PostgreSQL, B-trees can be used for `IS NULL` or `IS NOT NULL` conditions depending on the index and plan. However, if most rows are NULL, low selectivity may make a seq scan more sensible.

## 16. Index Types Beyond Just B-tree

PostgreSQL provides multiple **index access methods** suited to different operator and data types.

| Type | Common Purpose | Condition Example |
| --- | --- | --- |
| **B-tree** | Equality, range comparisons, sorting | `id = ?`, `tao_luc >= ?`, ORDER BY |
| **Hash** | Equality comparisons | `cot = ?` |
| **GIN** | Multi-element/token data: arrays, JSONB, full-text, trigrams depending on operator class | `tags @> ARRAY[...]`, JSONB containment |
| **GiST** | Ranges, geometry, nearest-neighbor search, and specialized operators | Range/spatial operators |
| **BRIN** | Very large tables whose data strongly correlates with page location, e.g., append-only timestamps | Time-range filtering on large logs |
| **SP-GiST** | Certain spatial partitioning/data structures | Geometric/specialized queries |

### 16.1. GIN for JSONB

Hypothetical table example:

~~~sql
CREATE TABLE su_kien_json (
    id BIGINT PRIMARY KEY,
    payload JSONB NOT NULL
);

CREATE INDEX idx_su_kien_payload_gin
ON su_kien_json USING GIN (payload);

SELECT id
FROM su_kien_json
WHERE payload @> '{"loai":"LOGIN"}'::jsonb;
~~~

GIN is often useful for containment queries with the appropriate operator class. However, if the application mainly filters by **one fixed JSON field**, an expression index on an expression such as `payload->>'loai'` may be more suitable. There is no single "best" JSON index for every predicate.

### 16.2. BRIN for Very Large Time-Series Logs

If log rows are appended closely in time and physical storage location correlates with `xay_ra_luc`:

~~~sql
CREATE INDEX idx_log_time_brin
ON nhat_ky_lon USING BRIN (xay_ra_luc);
~~~

BRIN stores summary metadata per page range and usually has a very small index size. It can help **skip many page ranges** that do not contain the target time window, though it is a **lossy** method in many cases: the engine must read/recheck rows within potentially matching ranges.

BRIN does not replace a B-tree when you need to find **a single unique ID** in a table and require highly selective lookups. The table `nhat_ky_lon` is only an illustrative model, not created in Section 2.

## 17. When Do Indexes Help Very Little?

Some situations:

1. **Table is too small:** reading the whole table is faster than traversing a tree and fetching heap pages.
2. **Low-selectivity condition:** the query reads most of the rows.
3. **Returning many large columns:** the index only finds keys; the base table still has to be fetched.
4. **Predicate does not match the index:** CAST, function, operator, or different collation.
5. **Wrong column order in a composite index:** missing the leading prefix used by key workloads.
6. **ORDER BY differs from index order:** requires an additional sort.
7. **Stale/inaccurate statistics:** the planner estimates inaccurately.
8. **Overly wide or many redundant indexes:** write and cache costs increase.
9. **Reads are dominated by JOIN/aggregation:** time is not spent where an index can shorten it.
10. **Write/transaction workload contention:** locks, WAL, I/O, or replication are the real bottleneck.

Do not conclude "the index does not work" just because `EXPLAIN` on a 20-row table still shows `Seq Scan`.

## 18. Reading EXPLAIN at the SQL Level

PostgreSQL:

~~~sql
EXPLAIN
SELECT id, tao_luc, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND trang_thai = 'DA_THANH_TOAN'
ORDER BY tao_luc DESC, id DESC
LIMIT 5;
~~~

`EXPLAIN` returns the **estimated plan** without executing the SELECT to fetch results for the client. You may see nodes such as:

| Node | Interpretation |
| --- | --- |
| `Seq Scan` | Reads the table via sequential scan |
| `Index Scan` | Traverses the index and may read the heap |
| `Index Only Scan` | Uses index data, may require heap fetches to check visibility |
| `Bitmap Index Scan` | Builds a set of candidate locations from an index |
| `Bitmap Heap Scan` | Reads pages/rows according to the bitmap |
| `Sort` | Sorts data |
| `Incremental Sort` | Leverages a partially existing sort order |
| `Limit` | Returns at most the requested number of rows |
| `Nested Loop` | Nested join, can probe an index on the inner side |
| `Hash Join` | Uses a hash table to join |
| `Merge Join` | Joins sorted inputs |
| `HashAggregate` / `GroupAggregate` | Computes aggregated results |

### 18.1. EXPLAIN ANALYZE

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tao_luc, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND trang_thai = 'DA_THANH_TOAN'
ORDER BY tao_luc DESC, id DESC
LIMIT 5;
~~~

Unlike plain EXPLAIN, **ANALYZE actually executes the query** to measure actual rows, actual time, and loops. `BUFFERS` reports buffer activity, helping distinguish which parts of the query read data.

In the output, distinguish:

- **cost**: the planner's internal estimated cost units, not milliseconds;
- **rows** in the estimated plan: expected row count;
- **actual rows**: actual rows per loop of the node, read together with `loops`;
- **actual time**: measured execution time, affected by cache, system load, and environment;
- **Rows Removed by Filter**: rows discarded at the filter step when actual metrics are measured;
- **Buffers**: buffer access counts by type such as hit/read (understand what each metric means).

### 18.2. Hypothetical Plan Reading Example

~~~text
Limit
  -> Index Scan using idx_don_hang_loc_sap_xep on don_hang_idx
       Index Cond: ((to_chuc_id = 10)
                    AND (trang_thai = 'DA_THANH_TOAN'))
~~~

Interpretation: the planner can follow the index to locate rows for the organization and status, in an order useful for LIMIT. This is **not confirmed output from the 20-row dataset**, just an illustration of how to read plans.

Another plan can be completely reasonable:

~~~text
Limit
  -> Sort
       Sort Key: tao_luc DESC, id DESC
       -> Seq Scan on don_hang_idx
            Filter: ((to_chuc_id = 10) AND ...)
~~~

On a small table, a quick scan and in-memory sort can be cheaper than opening an index scan.

### 18.3. Do Not Judge from a Single Measurement

To compare before/after creating an index on a real system:

1. Use sufficiently representative data with a realistic distribution;
2. Keep the SQL statement and parameters identical;
3. Update statistics appropriately;
4. Observe multiple runs under documented cache/load states;
5. Compare **actual time**, I/O, and rows read;
6. Check the index's impact on INSERT/UPDATE/DELETE;
7. Inspect plans across both rare and common parameter values.

Avoid taking a single timing snapshot and declaring index A always faster than index B across every workload.

### 18.4. Caution with EXPLAIN ANALYZE for DML

If you run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
UPDATE don_hang_idx
SET trang_thai = 'DA_HUY'
WHERE id = 101;
~~~

the command **actually updates the data**. In a test environment, you can wrap it in a transaction and ROLLBACK, though do not assume rollback undoes every side effect (such as sequences or external systems). Do not routinely run DML EXPLAIN ANALYZE on production.

## 19. Indexes and Write Cost

Indexes are not free resources. Every time a row is INSERTed, the database may have to update related indexes. When an UPDATE changes an indexed key column, index entries may need updating; DELETE also generates cleanup work depending on the storage engine.

| Operation | Potential Impact from Indexes |
| --- | --- |
| Selective SELECT | Can reduce the amount of data read |
| SELECT ORDER BY LIMIT | Can avoid sorting and stop early |
| INSERT | Writes additional index entries, increasing log/I/O |
| UPDATE on index key | Adds work to update index structures |
| DELETE | Creates cleanup/versioning work depending on DBMS |
| VACUUM/maintenance | Requires managing dead tuples/index bloat per DBMS mechanisms |
| Backup/storage | Increases space and operational time |

### 19.1. Do Not Index Every Column

A 30-column table does not need 30 single-column indexes by default. Doing so can:

- Cause heavy write load and storage overhead;
- Increase vacuum/reindex/backup costs;
- Give the optimizer more options without a proportional gain in plan quality;
- Duplicate existing composite indexes and primary keys.

Indexes should come from **real queries and required constraints**, not column counts.

### 19.2. Duplicate or Overlapping Indexes

If you already have:

~~~sql
CREATE INDEX idx_org_created
ON don_hang_idx (to_chuc_id, tao_luc);
~~~

adding:

~~~sql
CREATE INDEX idx_org
ON don_hang_idx (to_chuc_id);
~~~

may **overlap in functionality for many queries filtering only by `to_chuc_id`**. However, a single-column index is usually smaller than a composite one and can offer its own benefits; do not drop an index solely by looking at its definition without checking workload, size, usage frequency, and DML impact.

### 19.3. Creating Indexes on Large Tables Requires Operational Planning

PostgreSQL supports `CREATE INDEX CONCURRENTLY` in appropriate contexts to reduce certain write locks, though it has limitations (for example, **cannot run inside a transaction block**) and its own build costs. Do not use it blindly on temporary tables or in production without reading its usage conditions.

Also consider index bloat, VACUUM, REINDEX, replication lag, free disk space, and maintenance windows.

## 20. Partitioning and Indexes

If the orders table is partitioned by month or organization, the database can **prune** irrelevant partitions when WHERE has matching conditions. That can eliminate huge amounts of data before even choosing an index inside a partition.

Conceptual example:

~~~sql
WHERE tao_luc >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND tao_luc <  TIMESTAMPTZ '2026-11-01 00:00:00+07'
~~~

If partitioned appropriately by `tao_luc` ranges, the planner can restrict which partitions are scanned. However, indexes and partitioning serve **complementary** purposes; partitioning does not mean every query automatically becomes fast or that every partition needs the exact same set of indexes.

With PostgreSQL partitioned tables, creating/attaching indexes on partitions, supporting unique constraints, and choosing partition keys must follow specific rules. Design must be grounded in query patterns and long-term data lifecycle management.

## 21. Differences Across DBMSs

Concepts like `WHERE`, `ORDER BY`, selectivity, and the query optimizer exist across many DBMSs, but **how indexes are stored and syntax** differ.

| Topic | PostgreSQL | MySQL/InnoDB | SQL Server | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Common default index | B-tree | B-tree in InnoDB | Clustered/nonclustered B-tree | B-tree | B-tree and others |
| Table and index | Heap separate from B-tree | Clustered PK organizes rows; secondary stores PK | Clustered index organizes data when chosen; nonclustered has locator | Rowid table and separate indexes, or WITHOUT ROWID | Heap table, index-organized table depending on design |
| Multi-column index | Yes | Yes | Yes | Yes | Yes |
| Covering | `INCLUDE` and Index Only Scan with MVCC/visibility | Secondary index covering columns can use "Using index" | Nonclustered `INCLUDE`, Key Lookup | Covering index per query plan | Index-only feasible where appropriate |
| Partial/filtered | Partial index | No direct PostgreSQL-equivalent partial index syntax | Filtered index | Partial index | Different mechanisms/strategies |
| Expression/function | Expression index | Functional index and generated column by version | Computed column/conditional index | Expression index | Function-based index |
| Inspecting plan | `EXPLAIN (ANALYZE, BUFFERS)` | `EXPLAIN`, `EXPLAIN ANALYZE` by version | Actual/estimated execution plan | `EXPLAIN QUERY PLAN` | `EXPLAIN PLAN`, DBMS_XPLAN |

### 21.1. MySQL/InnoDB

In InnoDB, the **PRIMARY KEY** is typically the clustered index; data records are organized by the primary key. **Secondary indexes** typically store the primary key to locate rows. This affects primary key choice and secondary index cost.

Example:

~~~sql
CREATE INDEX idx_order_org_status_time
ON don_hang (to_chuc_id, trang_thai, tao_luc);

EXPLAIN
SELECT id, tao_luc
FROM don_hang
WHERE to_chuc_id = 10
  AND trang_thai = 'DA_THANH_TOAN'
ORDER BY tao_luc DESC
LIMIT 20;
~~~

MySQL can show columns like `type`, `key`, `rows`, and `Extra` in traditional EXPLAIN. "Using index" relates to the query being covered by an index; "Using filesort" indicates a sorting mechanism, **not necessarily writing a file to disk** as the misleading name might suggest.

### 21.2. SQL Server

SQL Server has clustered and nonclustered indexes; a table typically has at most one clustered index, while nonclustered indexes optimize other read paths. Payload columns can be added via `INCLUDE`:

~~~sql
CREATE INDEX IX_DonHang_Org_Status_Time
ON dbo.DonHang (ToChucId, TrangThai, TaoLuc DESC)
INCLUDE (TongTien);
~~~

Plans may show `Index Seek`, `Index Scan`, `Key Lookup`, `Clustered Index Scan`, `Sort`, etc. Repeated `Key Lookup` operations can add significant cost, though seeing Key Lookup does not mean you must immediately add INCLUDE.

SQL Server supports **filtered indexes**:

~~~sql
CREATE INDEX IX_DonHang_Moi
ON dbo.DonHang (ToChucId, TaoLuc)
WHERE TrangThai = N'MOI';
~~~

Details on supported predicates, parameterization, and query optimizer behavior differ from PostgreSQL.

### 21.3. SQLite

SQLite supports multi-column indexes, partial indexes, and expression indexes:

~~~sql
CREATE INDEX idx_order_org_time
ON don_hang (to_chuc_id, tao_luc);

EXPLAIN QUERY PLAN
SELECT id
FROM don_hang
WHERE to_chuc_id = 10
ORDER BY tao_luc DESC
LIMIT 10;
~~~

`EXPLAIN QUERY PLAN` may report `SCAN` or `SEARCH ... USING INDEX` / `USING COVERING INDEX`. SQLite can automatically create temporary indexes in some plans; that does not mean production should rely completely on automatic indexes for all queries.

### 21.4. Oracle Database

Oracle supports B-tree, bitmap, function-based indexes, and many other physical options. **Bitmap indexes** can fit certain low-write analytical workloads on low-cardinality columns, but are usually not the default choice for frequently concurrently updated OLTP tables.

Function-based index example:

~~~sql
CREATE INDEX idx_khach_lower_email
ON khach_hang (LOWER(email));
~~~

The Oracle planner may choose full table scan, index range scan, index unique scan, index fast full scan, etc., depending on statistics, predicates, and cost model. Inspect plans using tools like `DBMS_XPLAN` appropriate for the environment.

## 22. Workflow for Designing an Index from a SQL Query

Instead of starting with "what columns does the table have?", start from the **workload**.

### Step 1 — Write the SQL Query and Verify Correctness

~~~sql
SELECT id, tao_luc, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND trang_thai = 'DA_THANH_TOAN'
  AND tao_luc >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND tao_luc <  TIMESTAMPTZ '2026-11-01 00:00:00+07'
ORDER BY tao_luc DESC, id DESC
LIMIT 20;
~~~

Check organization scope, status, time range, and tie-breaker. **An index cannot fix a query with wrong business logic**.

### Step 2 — Identify Filter Columns and Condition Types

| Column | Condition | Nature |
| --- | --- | --- |
| `to_chuc_id` | `= 10` | Equality |
| `trang_thai` | `= 'DA_THANH_TOAN'` | Equality |
| `tao_luc` | `>= ... AND < ...` | Range |
| `tao_luc, id` | `ORDER BY DESC` | Order |
| `tong_tien` | SELECT only | Payload |

### Step 3 — Propose a Candidate Index

~~~sql
CREATE INDEX idx_orders_query
ON don_hang_idx (
    to_chuc_id,
    trang_thai,
    tao_luc DESC,
    id DESC
)
INCLUDE (tong_tien);
~~~

This is **one candidate** based on the query. If the table also supports an "all statuses" screen ordered by time, you might need another index `(to_chuc_id, tao_luc DESC, id DESC)` or balance with fewer indexes.

### Step 4 — Inspect the Plan and Check Row Counts

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, tao_luc, tong_tien
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND trang_thai = 'DA_THANH_TOAN'
  AND tao_luc >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND tao_luc <  TIMESTAMPTZ '2026-11-01 00:00:00+07'
ORDER BY tao_luc DESC, id DESC
LIMIT 20;
~~~

Inspect scan nodes, sorts, estimated vs. actual rows, and buffer activity. On the small sample table, it may still be a Seq Scan; that is not proof that the new index is useless on a real workload.

### Step 5 — Evaluate Overall Impact

Check other queries, INSERT/UPDATE/DELETE speed, index size, statistics, maintainability, production index creation rules, and existing indexes.

A good index must deliver **sufficiently large workload benefits** relative to long-term costs.

## 23. Common Misconceptions

| Misconception | More Accurate Reality |
| --- | --- |
| "Having an index always makes SQL fast." | The planner chooses access paths by cost; an index is sometimes not beneficial. |
| "If WHERE has an indexed column, it will definitely use the index." | Must consider operators, expressions, selectivity, index order, and plan. |
| "Predicate order in WHERE determines index order." | Column order in the index and the optimizer are what matter. |
| "A multi-column index (A,B,C) equals three indexes (A),(B),(C)." | A composite index has its own key order and does not replace all single indexes. |
| "Without the leftmost column, the index cannot be used." | It may still be scanned/skip-scanned depending on the DBMS, though usually less efficiently than matching the prefix. |
| "Indexes only help WHERE." | They can also help JOIN, ORDER BY, LIMIT, DISTINCT, and GROUP BY. |
| "An index always preserves SELECT order without ORDER BY." | SQL does not guarantee ordering unless ORDER BY is specified. |
| "Index Only Scan never reads the heap." | PostgreSQL MVCC visibility can still require heap fetches. |
| "Putting more columns in INCLUDE is always better." | Indexes bloat, cost more to write/cache, and have limits. |
| "Every index helps INSERT/UPDATE." | Indexes increase maintenance overhead during writes. |
| "UNIQUE handles NULL identically across all DBMSs." | NULL semantics differ by DBMS/version. |
| "LIKE '%abc%' uses B-tree as well as 'abc%'." | Leading wildcards lack a fixed prefix for standard B-tree lookup. |
| "COUNT(*) is always fast if there is an index." | Must check visible rows and MVCC conditions; it is not automatically O(1). |
| "Having a parent PK/index means the child FK column automatically gets one." | PostgreSQL does not automatically create indexes on child FK columns. |
| "Seeing Seq Scan means the index is poorly designed." | Seq Scan can be the optimal plan for small tables or large result sets. |
| "cost=1000 means 1000ms." | Cost is an internal planner estimate unit, not milliseconds. |
| "EXPLAIN ANALYZE does nothing to UPDATE." | It **executes the DML** and can modify data. |
| "One index is good for all parameters." | Skewed data and generic plans can lead to different plans. |
| "Index optimization lets you skip checking query results." | Indexes are only an access mechanism; they do not fix logic, JOINs, or data permissions. |

## 24. Practice Exercises with Solutions

Exercises 1–13 are based on the PostgreSQL `don_hang_idx` table created above. Remaining exercises explicitly state when using hypothetical tables or other dialects.

### Exercise 1. Primary Key Index

**Task:** Find order 117 and state whether an extra index on `id` is needed.

~~~sql
SELECT id, to_chuc_id, tong_tien
FROM don_hang_idx
WHERE id = 117;
~~~

**Solution:** `id` is already the `PRIMARY KEY`, so PostgreSQL creates the corresponding unique index. Do not create an extra `ON don_hang_idx(id)` index by default, as it would duplicate functionality.

### Exercise 2. Calculating Selectivity

**Task:** On the 20-row sample table, what percentage does `to_chuc_id=10` match?

**Solution:** **15/20 = 75%**. This is quite unselective on the dataset. The planner may choose Seq Scan over a single-column index. Do not extrapolate from 20 rows to large production table speed.

### Exercise 3. Two Equality Conditions

**Task:** Optimize the query finding orders by organization and customer.

~~~sql
SELECT id, tao_luc
FROM don_hang_idx
WHERE to_chuc_id = 10
  AND khach_hang_id = 501;
~~~

**Solution:**

~~~sql
CREATE INDEX idx_bt_org_khach
ON don_hang_idx (to_chuc_id, khach_hang_id);
~~~

The query can exploit the two-column equality prefix. On a 20-row table, it may still scan sequentially.

### Exercise 4. Newest Orders Screen

**Task:** Create an index supporting `WHERE to_chuc_id=? ORDER BY tao_luc DESC,id DESC LIMIT 10`.

**Solution:**

~~~sql
CREATE INDEX idx_bt_org_latest
ON don_hang_idx (to_chuc_id, tao_luc DESC, id DESC);
~~~

The index allows accessing the organization group in compatible order. If `tong_tien` is needed on screen, consider INCLUDE depending on cost.

### Exercise 5. Explaining the Tie-Breaker

**Question:** Why is `id DESC` needed after `tao_luc DESC`?

**Solution:** Multiple rows can share the same timestamp; adding a unique ID gives a deterministic order. An index does not guarantee the desired order if the query lacks an explicit ORDER BY.

### Exercise 6. Composite Index and Middle/Trailing Column

There is an index `(to_chuc_id, trang_thai, tao_luc)`. A query only has `WHERE tao_luc>=...`. Is the index guaranteed to be very effective?

**Solution:** No. Missing conditions on leading columns means the B-tree may not narrow the scan range effectively. Some plans or skip-scan techniques may still use the index, but it should not be treated the same as an index starting with `tao_luc`.

### Exercise 7. Date-Style WHERE

**Task:** Rewrite the query fetching orders on October 5 in UTC+07 so a standard index on `tao_luc` can serve it.

**Solution:**

~~~sql
SELECT id
FROM don_hang_idx
WHERE tao_luc >= TIMESTAMPTZ '2026-10-05 00:00+07'
  AND tao_luc <  TIMESTAMPTZ '2026-10-06 00:00+07';
~~~

A half-open interval avoids wrapping the timestamp column in a DATE cast. For timezones with DST, compute both boundaries in the business timezone.

### Exercise 8. Index Only Scan

**Question:** Does `INCLUDE (tong_tien)` guarantee PostgreSQL will not read the heap when selecting `tong_tien`?

**Solution:** No. It provides the index with all required columns, but MVCC row visibility may still require heap fetches; check the `Index Only Scan` node and `Heap Fetches` metric in EXPLAIN ANALYZE.

### Exercise 9. Partial Index

**Task:** Create an index only for `MOI` orders, prioritizing oldest first.

**Solution:**

~~~sql
CREATE INDEX idx_bt_moi
ON don_hang_idx (to_chuc_id, tao_luc, id)
WHERE trang_thai = 'MOI';
~~~

The index is smaller if `MOI` is a small group of rows. Queries must include predicates that the planner knows match the partial index condition; generic parameter plans can limit this.

### Exercise 10. Leading Wildcard LIKE

**Question:** Why is `LIKE '%ABC%'` not served like `LIKE 'ABC%'` by a regular B-tree?

**Solution:** With a fixed prefix, keys can sit in a contiguous ordered range (depending on collation/operator class). With a leading wildcard, matching values can be scattered across the entire index. Consider trigram/full-text indexes if that fits the requirement.

### Exercise 11. JOIN with Foreign Key

**Question:** Does PostgreSQL automatically create an index on every FK column of a child table?

**Solution:** No. PostgreSQL enforces the referenced side via a suitable PK/UNIQUE index, while indexes on the referencing child side generally need to be evaluated and created separately based on JOIN/DELETE/UPDATE workloads.

### Exercise 12. Index and COUNT

**Question:** If there is an index `(to_chuc_id, trang_thai)`, is `SELECT COUNT(*) ...` always O(1)?

**Solution:** No. The database still must determine valid rows according to predicates and MVCC, potentially using index-only/bitmap/seq scans, and does not maintain an instant exact counter for every snapshot by default.

### Exercise 13. EXPLAIN

**Task:** Run a statement to view the plan without executing SELECT and a statement for actual measurement.

**Solution:**

~~~sql
EXPLAIN
SELECT id FROM don_hang_idx WHERE id = 117;

EXPLAIN (ANALYZE, BUFFERS)
SELECT id FROM don_hang_idx WHERE id = 117;
~~~

The first only shows the plan; the second executes the SELECT and returns actual statistics. On a 20-row table, Seq Scan may still be the planner's choice.

### Exercise 14. Composite Index for Filter and Order

**Task:** The app frequently looks up paid orders per organization, newest first. Choose a baseline index.

**Solution:**

~~~sql
CREATE INDEX idx_bt_paid
ON don_hang_idx (
    to_chuc_id,
    trang_thai,
    tao_luc DESC,
    id DESC
);
~~~

Check the plan with actual queries; optionally consider INCLUDE for small frequently returned columns, though not mandatory.

### Exercise 15. OR Combining Indexes

**Question:** When separate indexes exist on `khach_hang_id` and `trang_thai`, is the planner forced to use only one index?

**Solution:** No. PostgreSQL can combine them via BitmapAnd/BitmapOr under suitable conditions, or choose a composite index/Seq Scan. Bitmap scans can lose key order, so queries with ORDER BY may still need a Sort.

### Exercise 16. How Do PostgreSQL and MySQL Differ Structurally?

**Question:** Why should an InnoDB secondary index not be described as identical to a PostgreSQL B-tree pointing directly to a heap tuple?

**Solution:** InnoDB has a clustered primary key; secondary indexes typically store the primary key as the row locator. PostgreSQL defaults to storing the heap table separately with indexes pointing to row locations, and has its own MVCC/visibility mechanisms. Lookup and covering costs therefore differ.

### Exercise 17. SQL Server Key Lookup

**Question:** Does seeing a Key Lookup in a SQL Server plan mean you must create INCLUDE for every SELECT column?

**Solution:** No. When few rows are looked up, Key Lookup can be very cheap. If many repeated lookups incur significant cost, selectively consider INCLUDE/composite indexes while measuring write and storage impact.

### Exercise 18. Analyzing an Over-Indexed Table

A table has 10 single-column indexes and three overlapping composite indexes. INSERTs are slow. Should some be dropped immediately?

**Solution:** Not arbitrarily. Check which queries use which indexes, degree of overlap, size/DML cost, uniqueness constraints, actual plans, and a representative observation period. UNIQUE/PK indexes may protect data correctness and cannot be dropped merely for having few reads.

### Exercise 19. When BRIN Fits

A multi-billion-row log table is mostly appended chronologically, queries often filter by month ranges, and a B-tree index is too large. What option exists?

**Solution:** Consider BRIN on the timestamp if data order strongly correlates with page location; it stores per-range summaries and can prune irrelevant blocks. Accept lossy rechecks; compare against partitioning and B-tree via EXPLAIN/benchmarks.

### Exercise 20. Optimizing Without Breaking Semantics

A query filtering by organization 10 and status `DA_THANH_TOAN` is slow. Should the organization condition be removed so the planner uses the status index?

**Solution:** **No.** Speed never justifies reading another organization's data or producing wrong result sets. Choose an index that serves the **correct business query**, such as a composite index including the organization column.

## 25. Checklist When Proposing an Index

1. **What must the query return?** Correct columns, JOIN, WHERE, GROUP BY, ORDER BY, and LIMIT.
2. **Is the result grain already right?** Indexes do not eliminate duplicates caused by wrong JOINs.
3. **Is the predicate selective?** Is there wide skew across parameter values?
4. **Does the leading column of a composite index match core queries?**
5. **Does the index support ORDER BY/LIMIT?** Is a tie-breaker needed?
6. **Are there expressions/casts/collations/LIKE patterns that hinder regular index usage?**
7. **Is a partial index, expression index, or non-B-tree access method needed?**
8. **Does the query fetch payload columns?** Would INCLUDE genuinely help?
9. **Do statistics reflect recent data?** Is ANALYZE or extended statistics needed?
10. **Are EXPLAIN estimates close to actuals?** Is the bottleneck in Scan, JOIN, Sort, or Aggregate?
11. **Can an existing PK/UNIQUE or composite index serve it?**
12. **Are INSERT/UPDATE/DELETE overhead and maintenance costs acceptable?**
13. **Does production index creation minimize locking and have a rollback plan?**
14. **Have you benchmarked multiple times with representative data and parameters?**
15. **Are all authorization filters and organization scopes completely intact?**

## 26. Conclusion

**An index is a data structure that helps the planner choose an efficient way to read**, not a promise that every SELECT will be faster. At the SQL level, indexes can:

- Help locate a small subset of rows via `WHERE`;
- Help look up related rows in `JOIN`;
- Provide useful ordering for `ORDER BY` and `LIMIT`;
- Support `GROUP BY` and `DISTINCT` processing in some plans;
- Reduce base-table reads when a **covering index** and suitable index-only conditions exist;
- Enforce `PRIMARY KEY` and `UNIQUE` rules in appropriate configurations.

Conversely, indexes do **not** guarantee ordered results without ORDER BY, do not fix wrong JOIN conditions, do not make COUNT always O(1), do not guarantee index-only scans avoid all heap fetches, and are not free for writes.

**Sustainable mindset:** start with **correct queries and real workloads**, identify equality/range filter columns, sort keys, expected row counts, and business scope. From there, propose suitable indexes, read **EXPLAIN/EXPLAIN ANALYZE** to understand the access path, and weigh read gains against write/storage costs. A good index is **one that solves the exact bottleneck of an important query set**, not the one with the most columns.
