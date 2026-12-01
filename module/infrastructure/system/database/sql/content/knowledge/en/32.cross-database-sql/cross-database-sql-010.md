# Recursive CTEs, Window Functions, and Extended Clauses in Cross-Database SQL

SQL provides specialized constructs for problems going beyond simple row filtering and `GROUP BY`. **Recursive CTEs** traverse hierarchies and multi-level relationships; **window functions** compute rankings, preceding/following values, running totals, or moving averages while retaining individual rows; and **extended clauses** such as `SEARCH`/`CYCLE`, `FILTER`, `QUALIFY`, `GROUPING SETS`, `ROLLUP`, `CUBE`, `PIVOT`, `LATERAL`/`APPLY`, and `FETCH WITH TIES` express analytical queries concisely.

This lesson belongs to **Database SQL → Cross-Database SQL → Recursive CTEs, Window Functions, and Extended Clauses**. Examples focus on PostgreSQL, MySQL, SQL Server, Oracle, and SQLite. These engines share similar concepts yet differ in syntax, limitations, and logical processing order.

The goal is to understand each tool deeply, know when to use it, know how to translate across dialects, and avoid bugs such as infinite recursion, nondeterministic ranking, incorrect default frames, or relying on a single-DBMS extension.

## 1. Regular CTEs and Recursive CTEs

A CTE (*Common Table Expression*) is a named query result defined inside a `WITH` clause, scoped to the enclosing statement.

~~~sql
WITH don_hang_hop_le AS (
    SELECT id, khach_hang_id, tong_tien
    FROM don_hang
    WHERE trang_thai = 'DA_XAC_NHAN'
)
SELECT *
FROM don_hang_hop_le
WHERE tong_tien > 1000000;
~~~

A regular CTE does not reference itself. A recursive CTE includes a query branch that references the CTE by name to produce the next iteration.

~~~sql
WITH RECURSIVE day_so(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM day_so
    WHERE n < 5
)
SELECT n
FROM day_so
ORDER BY n;
~~~

Result: numbers 1 through 5.

| Type | Characteristics |
| --- | --- |
| Regular CTE | Names an intermediate query; non-self-referencing |
| Recursive CTE | Has anchor and recursive members; recursive member references CTE |
| Temporary table | Stored object with DBMS/session-specific lifecycle |
| View | Persistent schema object definition |

A CTE is not automatically a physical temp table. The optimizer may inline, merge, or materialize it depending on DBMS, version, query structure, and execution plan.

### 1.1. Syntax Differences

- PostgreSQL, MySQL, and SQLite use `WITH RECURSIVE`.
- SQL Server uses `WITH` without the `RECURSIVE` keyword.
- Oracle recursive subquery factoring uses `WITH` without `RECURSIVE`; Oracle also has its own legacy hierarchical syntax.

## 2. Execution Model of a Recursive CTE

A recursive CTE typically consists of:

1. **Anchor member:** produces the initial seed row set.
2. **Recursive member:** reads rows produced in the prior step and generates new rows.
3. **Termination condition:** execution ends once the recursive member produces zero new rows.

~~~sql
WITH RECURSIVE ten_cte(cot_1, cot_2) AS (
    SELECT gia_tri_ban_dau, ...

    UNION ALL

    SELECT gia_tri_tiep_theo, ...
    FROM bang_nguon AS b
    JOIN ten_cte AS c
      ON dieu_kien_lien_ket
)
SELECT *
FROM ten_cte;
~~~

Counting example:

~~~sql
WITH RECURSIVE dem(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM dem
    WHERE n < 5
)
SELECT n FROM dem ORDER BY n;
~~~

Execution trace: anchor emits 1; next step emits 2; then 3, 4, 5; at row 5, `n < 5` is false, so no new rows emit.

### 2.1. A Termination Condition Is a Design Requirement

~~~sql
-- DO NOT RUN: no termination condition.
WITH RECURSIVE dem(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM dem
)
SELECT n FROM dem;
~~~

The query runs until hitting recursion limits, timeouts, or resource exhaustion. Never rely on server default recursion limits in place of a proper business termination condition.

### 2.2. UNION ALL vs. UNION

`UNION ALL` keeps all generated rows, including duplicates. `UNION` removes duplicates across the full column list of the union.

`UNION` is not a reliable cycle detector if the CTE carries `depth` or `path`. The same node reached via a different path has a different row, so `UNION` will not deduplicate it. Track visited nodes explicitly or use a DBMS's `CYCLE` clause where supported.

## 3. Hierarchical Practice Dataset

Each employee has at most one direct manager. The top-level employee has `manager_id` as `NULL`.

~~~sql
CREATE TABLE nhan_vien (
    id INTEGER PRIMARY KEY,
    manager_id INTEGER NULL,
    ho_ten VARCHAR(100) NOT NULL,
    phong_ban VARCHAR(50) NOT NULL,
    luong DECIMAL(12,2) NOT NULL,
    FOREIGN KEY (manager_id) REFERENCES nhan_vien(id)
);

INSERT INTO nhan_vien
    (id, manager_id, ho_ten, phong_ban, luong)
VALUES
    (1, NULL, 'Lan',   'Dieu hanh', 50000000),
    (2, 1,    'Minh',  'Ky thuat',  35000000),
    (3, 1,    'Hoa',   'Kinh doanh',32000000),
    (4, 2,    'Nam',   'Ky thuat',  25000000),
    (5, 2,    'Linh',  'Ky thuat',  24000000),
    (6, 3,    'An',    'Kinh doanh',22000000),
    (7, 4,    'Binh',  'Ky thuat',  18000000);
~~~

Structure:

~~~text
Lan (1)
├── Minh (2)
│   ├── Nam (4)
│   │   └── Binh (7)
│   └── Linh (5)
└── Hoa (3)
    └── An (6)
~~~

The foreign key guarantees `manager_id` references an existing employee, yet **does not prevent cycles**. Data can still be modified so A manages B, B manages C, and C manages A unless extra constraints or checks prevent it.

## 4. Tree Traversal with Recursive CTEs

PostgreSQL example:

~~~sql
WITH RECURSIVE cay_nhan_vien AS (
    SELECT
        id,
        manager_id,
        ho_ten,
        phong_ban,
        0 AS cap,
        ARRAY[id] AS duong_di
    FROM nhan_vien
    WHERE manager_id IS NULL

    UNION ALL

    SELECT
        nv.id,
        nv.manager_id,
        nv.ho_ten,
        nv.phong_ban,
        c.cap + 1,
        c.duong_di || nv.id
    FROM nhan_vien AS nv
    JOIN cay_nhan_vien AS c
      ON nv.manager_id = c.id
)
SELECT id, manager_id, ho_ten, phong_ban, cap, duong_di
FROM cay_nhan_vien
ORDER BY duong_di;
~~~

The anchor selects the root. The recursive member selects employees whose `manager_id` matches the prior iteration's `id`. Column `cap` tracks depth; `duong_di` tracks the path as an integer array.

### 4.1. Starting From Any Node

~~~sql
WITH RECURSIVE cap_duoi AS (
    SELECT id, manager_id, ho_ten, 0 AS cap
    FROM nhan_vien
    WHERE id = 2

    UNION ALL

    SELECT nv.id, nv.manager_id, nv.ho_ten, c.cap + 1
    FROM nhan_vien AS nv
    JOIN cap_duoi AS c
      ON nv.manager_id = c.id
)
SELECT *
FROM cap_duoi
ORDER BY cap, id;
~~~

Returns Minh at depth 0, Nam and Linh at depth 1, and Binh at depth 2.

### 4.2. Filtering Results vs. Pruning Branches

Two predicate locations carry very different meanings:

- Filtering in the final `SELECT`: traverses the full tree, hiding non-matching rows only from the output.
- Filtering in the recursive member: stops expanding non-matching nodes; their descendants will never be visited.

For example, to list only Engineering employees even when traversing through managers from another department, walk the full tree and filter in the final `SELECT`. Filtering inside the recursive member prunes entire subtrees.

### 4.3. Multiple Roots and Orphan Nodes

An anchor can match multiple roots via `manager_id IS NULL`. If a node is unreachable from any root due to corrupt data or a detached cycle, a root-seeded traversal will miss it. To detect anomalous records, run a separate check for unvisited nodes.

## 5. Cycle Detection

Cycles can send a recursive CTE into infinite or limit-bound recursion. Mark nodes already visited along the current path.

### 5.1. PostgreSQL with Array Paths

~~~sql
WITH RECURSIVE cay AS (
    SELECT
        id,
        manager_id,
        ho_ten,
        ARRAY[id] AS path,
        false AS co_chu_trinh
    FROM nhan_vien
    WHERE id = 1

    UNION ALL

    SELECT
        nv.id,
        nv.manager_id,
        nv.ho_ten,
        c.path || nv.id,
        nv.id = ANY(c.path)
    FROM nhan_vien AS nv
    JOIN cay AS c ON nv.manager_id = c.id
    WHERE NOT c.co_chu_trinh
)
SELECT *
FROM cay;
~~~

This checks whether the child `id` already appears in `path`. Rows flagged as cycles stop expanding. If reporting errors is needed, keep flagged rows in the output and inspect them separately.

### 5.2. SQL Server Using String Paths

~~~sql
WITH cay AS (
    SELECT
        id,
        manager_id,
        ho_ten,
        0 AS cap,
        CAST('/' + CAST(id AS varchar(20)) + '/' AS varchar(max)) AS path
    FROM dbo.NhanVien
    WHERE id = 1

    UNION ALL

    SELECT
        nv.id,
        nv.manager_id,
        nv.ho_ten,
        c.cap + 1,
        CAST(c.path + CAST(nv.id AS varchar(20)) + '/' AS varchar(max))
    FROM dbo.NhanVien AS nv
    JOIN cay AS c ON nv.manager_id = c.id
    WHERE CHARINDEX(
        '/' + CAST(nv.id AS varchar(20)) + '/',
        c.path
    ) = 0
)
SELECT *
FROM cay
OPTION (MAXRECURSION 100);
~~~

Delimiters prevent confusing ID `1` with ID `11`. Use `varchar(max)` so the path is not truncated prematurely. `MAXRECURSION` is a safety cap, not a substitute for cycle detection.

### 5.3. MySQL Using LOCATE

~~~sql
WITH RECURSIVE cay(id, manager_id, ho_ten, cap, path) AS (
    SELECT
        id,
        manager_id,
        ho_ten,
        0,
        CAST(CONCAT('/', id, '/') AS CHAR(4000))
    FROM nhan_vien
    WHERE id = 1

    UNION ALL

    SELECT
        nv.id,
        nv.manager_id,
        nv.ho_ten,
        c.cap + 1,
        CONCAT(c.path, nv.id, '/')
    FROM nhan_vien AS nv
    JOIN cay AS c ON nv.manager_id = c.id
    WHERE LOCATE(CONCAT('/', nv.id, '/'), c.path) = 0
      AND c.cap < 100
)
SELECT *
FROM cay;
~~~

MySQL infers recursive CTE column types from the anchor member in key cases. `CAST` the anchor path wide enough to avoid truncation errors as IDs accumulate.

### 5.4. String IDs and Delimiter Characters

If IDs can contain the delimiter character, path strings must escape or encode them safely. Never use naive delimited paths on arbitrary string keys. For large graphs, visited tables, level-by-level staging, or dedicated graph algorithms work much better.

## 6. SEARCH and CYCLE

PostgreSQL and Oracle support standard extensions to specify traversal order and cycle marking.

### 6.1. PostgreSQL SEARCH

~~~sql
WITH RECURSIVE cay(id, manager_id, ho_ten) AS (
    SELECT id, manager_id, ho_ten
    FROM nhan_vien
    WHERE manager_id IS NULL

    UNION ALL

    SELECT nv.id, nv.manager_id, nv.ho_ten
    FROM nhan_vien AS nv
    JOIN cay AS c ON nv.manager_id = c.id
)
SEARCH DEPTH FIRST BY id SET thu_tu
SELECT id, manager_id, ho_ten
FROM cay
ORDER BY thu_tu;
~~~

`SEARCH DEPTH FIRST` or `SEARCH BREADTH FIRST` generates a sequence column for sorting. You still need `ORDER BY` in the outer `SELECT` to guarantee output order.

### 6.2. PostgreSQL CYCLE

~~~sql
WITH RECURSIVE cay(id, manager_id, ho_ten) AS (
    SELECT id, manager_id, ho_ten
    FROM nhan_vien
    WHERE id = 1

    UNION ALL

    SELECT nv.id, nv.manager_id, nv.ho_ten
    FROM nhan_vien AS nv
    JOIN cay AS c ON nv.manager_id = c.id
)
CYCLE id SET co_chu_trinh USING duong_di
SELECT id, manager_id, ho_ten, co_chu_trinh, duong_di
FROM cay;
~~~

`CYCLE` specifies the tracked key, cycle-flag column, and path column. This is available in modern PostgreSQL versions; verify your target version.

### 6.3. Oracle SEARCH and CYCLE

~~~sql
WITH cay(id, manager_id, ho_ten) AS (
    SELECT id, manager_id, ho_ten
    FROM nhan_vien
    WHERE manager_id IS NULL

    UNION ALL

    SELECT nv.id, nv.manager_id, nv.ho_ten
    FROM nhan_vien nv
    JOIN cay c ON nv.manager_id = c.id
)
SEARCH DEPTH FIRST BY id SET thu_tu
CYCLE id SET chu_trinh TO 'Y' DEFAULT 'N'
SELECT id, manager_id, ho_ten, chu_trinh
FROM cay
ORDER BY thu_tu;
~~~

Oracle omits `RECURSIVE` after `WITH`. Cycle marker columns must match the declared `Y`/`N` types.

SQL Server and MySQL lack the same `SEARCH`/`CYCLE` clauses in standard versions; you typically track paths manually and enforce recursion caps.

## 7. Oracle CONNECT BY

Oracle provides traditional hierarchical query syntax:

~~~sql
SELECT
    id,
    manager_id,
    ho_ten,
    LEVEL AS cap,
    SYS_CONNECT_BY_PATH(ho_ten, ' / ') AS duong_di
FROM nhan_vien
START WITH manager_id IS NULL
CONNECT BY PRIOR id = manager_id
ORDER SIBLINGS BY ho_ten;
~~~

- `START WITH` selects root rows.
- `CONNECT BY PRIOR id = manager_id` links parent to child.
- `LEVEL` reports depth, starting at 1 for roots.
- `SYS_CONNECT_BY_PATH` builds a path string.
- `ORDER SIBLINGS BY` sorts siblings sharing a parent while keeping hierarchy intact.

You can use `NOCYCLE` and `CONNECT_BY_ISCYCLE` to handle cyclic data in Oracle syntax. `CONNECT BY` is an Oracle-specific extension; recursive CTEs are far easier to port across multiple DBMSs.

## 8. Graph Traversal and Path Explosion

A tree has one parent per node; a general graph can have many paths to the same node.

~~~text
A ──→ C
│     ↑
└──→ B ──→ D
~~~

Clarify what the problem actually needs:

- Enumerate all paths;
- Find the set of reachable nodes;
- Find the shortest path;
- Detect cycles;
- Count paths.

A path-tracking recursive CTE can enumerate paths:

~~~sql
WITH RECURSIVE duong_di(node, path) AS (
    SELECT 1, ARRAY[1]

    UNION ALL

    SELECT c.den_node, d.path || c.den_node
    FROM canh AS c
    JOIN duong_di AS d ON c.tu_node = d.node
    WHERE NOT c.den_node = ANY(d.path)
)
SELECT node, path
FROM duong_di;
~~~

In dense graphs, path counts explode combinatorially. `UNION` does not automatically find shortest paths; rows with differing paths or depths remain distinct. For large graphs, use BFS, Dijkstra, or dedicated graph processing.

## 9. Recursive CTE Limits by DBMS

| DBMS | Syntax | Limits and Notes |
| --- | --- | --- |
| PostgreSQL | `WITH RECURSIVE` | Termination condition, timeouts, resources; `SEARCH`/`CYCLE` in modern releases |
| MySQL 8.0+ | `WITH RECURSIVE` | `cte_max_recursion_depth`; `CAST` path width in anchor |
| SQL Server | `WITH` (no `RECURSIVE`) | `OPTION (MAXRECURSION n)`; syntax limits inside recursive member |
| Oracle | `WITH` recursive factoring | No `RECURSIVE` keyword; `SEARCH`/`CYCLE`; also `CONNECT BY` |
| SQLite | `WITH RECURSIVE` | Restricted recursive `SELECT`; no aggregates/window functions in recursive member |

SQL Server example:

~~~sql
WITH cay AS (
    SELECT ...
    UNION ALL
    SELECT ...
)
SELECT *
FROM cay
OPTION (MAXRECURSION 1000);
~~~

`MAXRECURSION 0` disables SQL Server's default recursion limit; that does not make a query safe.

MySQL uses `cte_max_recursion_depth`. Increase limits only after confirming termination conditions and real data depth.

SQLite enforces specific rules in recursive `SELECT`s: aggregates and window functions are disallowed inside the recursive member. `ORDER BY` in the recursive member can affect internal queue order, yet an outer `ORDER BY` is still required to guarantee output ordering.

## 10. CTE Materialization and Optimizers

A CTE is not guaranteed to be stored as a physical temp table.

### 10.1. PostgreSQL

~~~sql
WITH tong AS MATERIALIZED (
    SELECT customer_id, SUM(amount) AS total
    FROM orders
    GROUP BY customer_id
)
SELECT *
FROM tong;
~~~

Modern PostgreSQL supports `MATERIALIZED` and `NOT MATERIALIZED` hints. Materialization avoids recomputing an expensive CTE referenced multiple times, yet can block predicate pushdown or create large intermediate buffers.

### 10.2. SQL Server

CTEs are not materialized tables. The optimizer usually expands the CTE inline into the query; referencing it multiple times can evaluate the underlying logic multiple times depending on the plan. To persist and reuse intermediate results, consider a temporary table.

### 10.3. MySQL, Oracle, and SQLite

MySQL can merge or materialize CTEs, tunable via optimizer hints in certain cases. Oracle inlines or materializes based on cost and hints. SQLite supports `MATERIALIZED`/`NOT MATERIALIZED` in modern releases. Always inspect `EXPLAIN`/execution plans to confirm actual behavior.

## 11. What Are Window Functions?

Window functions compute across a related set of rows **without collapsing rows into one summary row** like `GROUP BY`.

Create sample data:

~~~sql
CREATE TABLE doanh_thu (
    id INTEGER PRIMARY KEY,
    nhan_vien VARCHAR(50) NOT NULL,
    khu_vuc VARCHAR(30) NOT NULL,
    ngay_ban DATE NOT NULL,
    so_tien DECIMAL(12,2) NOT NULL
);

INSERT INTO doanh_thu
    (id, nhan_vien, khu_vuc, ngay_ban, so_tien)
VALUES
    (1, 'An',   'Bac', '2026-01-01', 100),
    (2, 'Binh', 'Bac', '2026-01-01', 200),
    (3, 'An',   'Bac', '2026-01-02', 150),
    (4, 'Chi',  'Nam', '2026-01-01', 300),
    (5, 'Dung', 'Nam', '2026-01-02', 120),
    (6, 'Binh', 'Bac', '2026-01-03', 250);
~~~

`GROUP BY`:

~~~sql
SELECT khu_vuc, SUM(so_tien) AS tong
FROM doanh_thu
GROUP BY khu_vuc;
~~~

Returns just one row per region.

Window function:

~~~sql
SELECT
    id,
    nhan_vien,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tong_khu_vuc
FROM doanh_thu
ORDER BY id;
~~~

Every order retains its own row while also displaying the regional total.

### 11.1. OVER Clause Structure

~~~sql
function_name(expression) OVER (
    [PARTITION BY expression, ...]
    [ORDER BY expression, ...]
    [frame_clause]
)
~~~

- `PARTITION BY` divides rows into independent groups.
- `ORDER BY` establishes ordering within each partition.
- Frame limits which rows around the current row are included in aggregate/value computations.

`ORDER BY` inside `OVER` does not replace the final `ORDER BY` of the `SELECT` statement.

## 12. Ranking Functions

| Function | Meaning |
| --- | --- |
| `ROW_NUMBER` | Unique sequential integer per row |
| `RANK` | Ties share the same rank; leaves gaps afterward |
| `DENSE_RANK` | Ties share the same rank; no gaps afterward |
| `NTILE(n)` | Distributes rows into `n` roughly equal buckets |
| `PERCENT_RANK` | Relative rank |
| `CUME_DIST` | Fraction of rows less than or equal to current row |

~~~sql
SELECT
    nhan_vien,
    khu_vuc,
    so_tien,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC, id
    ) AS row_num,
    RANK() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC
    ) AS rank_num,
    DENSE_RANK() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC
    ) AS dense_rank_num
FROM doanh_thu
ORDER BY khu_vuc, so_tien DESC, id;
~~~

If you want strictly N rows, use `ROW_NUMBER` with a unique tie-breaker. If tied rows must all be kept, use `RANK` or `DENSE_RANK` per business definition.

| Value | ROW_NUMBER | RANK | DENSE_RANK |
| ---: | ---: | ---: | ---: |
| 300 | 1 | 1 | 1 |
| 250 | 2 | 2 | 2 |
| 250 | 3 | 2 | 2 |
| 200 | 4 | 4 | 3 |

`ROW_NUMBER` without a tie-breaker produces nondeterministic numbering among tied values.

## 13. LAG, LEAD, and Value Functions

`LAG` reads from a preceding row; `LEAD` reads from a following row in window order.

~~~sql
SELECT
    nhan_vien,
    ngay_ban,
    so_tien,
    LAG(so_tien, 1, 0) OVER (
        PARTITION BY nhan_vien
        ORDER BY ngay_ban, id
    ) AS don_truoc,
    LEAD(so_tien) OVER (
        PARTITION BY nhan_vien
        ORDER BY ngay_ban, id
    ) AS don_sau
FROM doanh_thu;
~~~

Common signature:

~~~sql
LAG(expression [, offset [, default]]) OVER (...)
LEAD(expression [, offset [, default]]) OVER (...)
~~~

`default` is used only when no row exists at that offset; if the neighboring row exists and holds SQL `NULL`, `LAG`/`LEAD` still returns `NULL` rather than `default`.

`FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE` read values at positions within the window frame. `LAST_VALUE` frequently surprises developers because the default frame ends at the current row/peers. To read the last value across the entire partition:

~~~sql
LAST_VALUE(so_tien) OVER (
    PARTITION BY nhan_vien
    ORDER BY ngay_ban, id
    ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
)
~~~

## 14. Aggregate Functions as Window Functions

`SUM`, `AVG`, `COUNT`, `MIN`, and `MAX` all work with `OVER`:

~~~sql
SELECT
    id,
    nhan_vien,
    so_tien,
    COUNT(*) OVER (
        PARTITION BY nhan_vien
    ) AS so_don,
    SUM(so_tien) OVER (
        PARTITION BY nhan_vien
    ) AS tong,
    AVG(so_tien) OVER (
        PARTITION BY nhan_vien
    ) AS trung_binh
FROM doanh_thu;
~~~

Running total per employee:

~~~sql
SELECT
    nhan_vien,
    ngay_ban,
    id,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY nhan_vien
        ORDER BY ngay_ban, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM doanh_thu
ORDER BY nhan_vien, ngay_ban, id;
~~~

Include `id` in `ORDER BY` for deterministic ordering when dates tie.

## 15. Window Frames: ROWS, RANGE, and GROUPS

The frame defines which rows the window function evaluates for each current row.

### 15.1. ROWS

Counts by physical row position:

~~~sql
AVG(so_tien) OVER (
    PARTITION BY nhan_vien
    ORDER BY ngay_ban, id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
~~~

Each row averages itself and up to two preceding rows.

### 15.2. RANGE

Defined by `ORDER BY` key values and peers. Rows sharing identical `ORDER BY` values fall into the same frame.

~~~sql
SUM(so_tien) OVER (
    ORDER BY ngay_ban
    RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
~~~

Two orders on the same date receive the same running sum because they are peers on `ngay_ban`.

### 15.3. GROUPS

Counts by peer groups rather than individual rows or value intervals:

~~~sql
SUM(so_tien) OVER (
    ORDER BY ngay_ban
    GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
)
~~~

`GROUPS` is not supported by all DBMSs. PostgreSQL and SQLite support it in modern versions; do not assume MySQL or SQL Server supports it.

| Frame | Counts By | Example |
| --- | --- | --- |
| `ROWS` | Physical row position | Last 3 transactions |
| `RANGE` | `ORDER BY` value & peers | Sum up to current date value |
| `GROUPS` | Peer groups | Current date group and 1 prior group |

### 15.4. Default Frames

When `ORDER BY` is present in a window, most DBMSs default to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`. Peer rows receive identical aggregate outputs. For a strict row-by-row running total, specify `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` explicitly.

Never rely on the default frame when calculating cumulative balances, running totals, event sequences, or any query where sort keys can tie.

## 16. Frame Boundaries and EXCLUDE

Common bounds:

- `UNBOUNDED PRECEDING`: start of partition.
- `n PRECEDING`: `n` rows/groups before.
- `CURRENT ROW`: current row or peer group depending on frame mode.
- `n FOLLOWING`: `n` rows/groups after.
- `UNBOUNDED FOLLOWING`: end of partition.

Some DBMSs support `EXCLUDE`:

- `EXCLUDE CURRENT ROW`: omit the current row.
- `EXCLUDE GROUP`: omit the current row's entire peer group.
- `EXCLUDE TIES`: omit other peers while keeping the current row.
- `EXCLUDE NO OTHERS`: exclude nothing extra.

~~~sql
AVG(so_tien) OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_ban
    RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    EXCLUDE CURRENT ROW
)
~~~

`EXCLUDE` support varies by DBMS and version. When unsupported, use a self-join or correlated subquery; if subtracting the current row from a total, handle `NULL`s and row counts carefully.

## 17. Named WINDOW and FILTER

### 17.1. Named WINDOW

Some DBMSs allow naming a window definition for reuse:

~~~sql
SELECT
    id,
    nhan_vien,
    ngay_ban,
    so_tien,
    SUM(so_tien) OVER w AS tong_luy_ke,
    AVG(so_tien) OVER w AS tb_luy_ke
FROM doanh_thu
WINDOW w AS (
    PARTITION BY nhan_vien
    ORDER BY ngay_ban, id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
);
~~~

Named `WINDOW` works in PostgreSQL, MySQL, and SQLite; inheritance/overriding rules vary across engines. SQL Server does not support this `WINDOW` clause syntax; repeat `OVER` or factor into a CTE.

### 17.2. FILTER

Some DBMSs support `FILTER` on aggregates:

~~~sql
SELECT
    id,
    khu_vuc,
    SUM(so_tien) FILTER (
        WHERE so_tien >= 200
    ) OVER (
        PARTITION BY khu_vuc
    ) AS tong_don_lon
FROM doanh_thu;
~~~

Where unsupported, use `CASE`:

~~~sql
SELECT
    id,
    khu_vuc,
    SUM(
        CASE WHEN so_tien >= 200 THEN so_tien ELSE 0 END
    ) OVER (
        PARTITION BY khu_vuc
    ) AS tong_don_lon
FROM doanh_thu;
~~~

For `COUNT`, use `COUNT(CASE WHEN condition THEN 1 END)` to count matching rows. Avoid `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` because `0` is non-NULL and still gets counted.

## 18. QUALIFY and Filtering Window Results

Window functions are logically evaluated after `WHERE`, `GROUP BY`, and `HAVING`. Consequently, most DBMSs disallow referencing window aliases directly in the same-level `WHERE` clause.

Portable pattern:

~~~sql
WITH xep_hang AS (
    SELECT
        id,
        nhan_vien,
        khu_vuc,
        so_tien,
        ROW_NUMBER() OVER (
            PARTITION BY khu_vuc
            ORDER BY so_tien DESC, id
        ) AS rn
    FROM doanh_thu
)
SELECT *
FROM xep_hang
WHERE rn = 1;
~~~

Some engines provide `QUALIFY`:

~~~sql
SELECT
    id,
    nhan_vien,
    khu_vuc,
    so_tien,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC, id
    ) AS rn
FROM doanh_thu
QUALIFY rn = 1;
~~~

`QUALIFY` exists in Snowflake, BigQuery, Teradata, and select modern engines/versions. Traditional PostgreSQL, MySQL, and SQL Server do not have `QUALIFY`. A CTE or subquery is the portable alternative.

## 19. Top-N Per Group

Selecting at most three rows per region:

~~~sql
WITH x AS (
    SELECT
        id,
        nhan_vien,
        khu_vuc,
        so_tien,
        ROW_NUMBER() OVER (
            PARTITION BY khu_vuc
            ORDER BY so_tien DESC, id
        ) AS rn
    FROM doanh_thu
)
SELECT *
FROM x
WHERE rn <= 3
ORDER BY khu_vuc, rn;
~~~

- `ROW_NUMBER <= N`: at most N rows.
- `RANK <= N`: keeps ties; may return more than N rows.
- `DENSE_RANK <= N`: takes top N distinct rank levels; multiple rows may appear per level.

Clarify upfront whether "top 3" means three rows or three rank tiers.

## 20. GROUPING SETS, ROLLUP, and CUBE

These clauses compute multiple aggregation levels in a single query.

### 20.1. ROLLUP

`ROLLUP(a,b,c)` generates prefix grouping sets:

- `(a,b,c)`
- `(a,b)`
- `(a)`
- `()`

~~~sql
SELECT
    khu_vuc,
    nhan_vien,
    SUM(so_tien) AS tong,
    GROUPING(khu_vuc) AS g_khu_vuc,
    GROUPING(nhan_vien) AS g_nhan_vien
FROM doanh_thu
GROUP BY ROLLUP (khu_vuc, nhan_vien);
~~~

Produces totals per employee within each region, regional subtotals, and the grand total.

### 20.2. CUBE

`CUBE(a,b)` generates all combinations: `(a,b)`, `(a)`, `(b)`, `()`.

~~~sql
SELECT khu_vuc, nhan_vien, SUM(so_tien) AS tong
FROM doanh_thu
GROUP BY CUBE (khu_vuc, nhan_vien);
~~~

With `n` dimensions, `CUBE` generates up to $2^n$ grouping sets. Be cautious with high-dimensional `CUBE`s.

### 20.3. GROUPING SETS

Specify the exact grouping sets needed:

~~~sql
SELECT khu_vuc, nhan_vien, SUM(so_tien) AS tong
FROM doanh_thu
GROUP BY GROUPING SETS (
    (khu_vuc, nhan_vien),
    (khu_vuc),
    ()
);
~~~

### 20.4. Distinguishing Subtotal NULLs From Data NULLs

Subtotals use `NULL` to represent aggregated-away dimensions. If source columns themselves contain `NULL`s, use `GROUPING` or `GROUPING_ID` (per DBMS) to distinguish them.

### 20.5. DBMS Support

| DBMS | ROLLUP | CUBE | GROUPING SETS |
| --- | --- | --- | --- |
| PostgreSQL | Yes | Yes | Yes |
| SQL Server | Yes | Yes | Yes |
| Oracle | Yes | Yes | Yes |
| MySQL | Yes (`WITH ROLLUP` syntax) | No common native equivalent | No common native equivalent |
| SQLite | No native | No native | No native |

MySQL:

~~~sql
SELECT khu_vuc, nhan_vien, SUM(so_tien)
FROM doanh_thu
GROUP BY khu_vuc, nhan_vien WITH ROLLUP;
~~~

SQLite can emulate these using multiple `SELECT`s combined with `UNION ALL`, labeling subtotal rows manually and aligning column types.

## 21. PIVOT and UNPIVOT

`PIVOT` turns values of one column into output columns. `UNPIVOT` turns multiple columns into rows.

### 21.1. Portable Conditional Aggregation

~~~sql
SELECT
    khu_vuc,
    SUM(CASE WHEN quy = 'Q1' THEN doanh_thu ELSE 0 END) AS q1,
    SUM(CASE WHEN quy = 'Q2' THEN doanh_thu ELSE 0 END) AS q2
FROM doanh_thu_quy
GROUP BY khu_vuc;
~~~

This pattern is easy to port across every DBMS. Use `NULL` instead of `0` if you need to distinguish missing data from a zero sum.

### 21.2. SQL Server PIVOT

~~~sql
SELECT khu_vuc, [Q1], [Q2]
FROM (
    SELECT khu_vuc, quy, doanh_thu
    FROM dbo.DoanhThuQuy
) AS src
PIVOT (
    SUM(doanh_thu)
    FOR quy IN ([Q1], [Q2])
) AS p;
~~~

### 21.3. Oracle PIVOT

~~~sql
SELECT *
FROM doanh_thu_quy
PIVOT (
    SUM(doanh_thu)
    FOR quy IN (
        'Q1' AS Q1,
        'Q2' AS Q2
    )
);
~~~

Oracle and SQL Server `PIVOT` syntaxes differ. Pivot column lists are fixed at compile time; dynamic pivoting requires generating SQL dynamically with allowlisted identifiers.

### 21.4. SQL Server UNPIVOT

~~~sql
SELECT khu_vuc, quy, doanh_thu
FROM dbo.BangBaoCao
UNPIVOT (
    doanh_thu FOR quy IN ([Q1], [Q2], [Q3], [Q4])
) AS u;
~~~

`UNPIVOT` does not always preserve `NULL`s or metadata identically (often omitting `NULL` source cells). Verify data types and `NULL` behavior per DBMS.

## 22. LATERAL and APPLY

`LATERAL` allows a `FROM` item to reference columns from preceding `FROM` items. SQL Server provides `CROSS APPLY` and `OUTER APPLY`.

PostgreSQL:

~~~sql
SELECT
    kh.id,
    kh.ten,
    don.id AS don_moi_nhat,
    don.tao_luc
FROM khach_hang AS kh
LEFT JOIN LATERAL (
    SELECT d.id, d.tao_luc
    FROM don_hang AS d
    WHERE d.khach_hang_id = kh.id
    ORDER BY d.tao_luc DESC, d.id DESC
    LIMIT 1
) AS don ON true;
~~~

SQL Server:

~~~sql
SELECT
    kh.Id,
    kh.Ten,
    don.Id AS DonMoiNhat,
    don.TaoLuc
FROM dbo.KhachHang AS kh
OUTER APPLY (
    SELECT TOP (1) d.Id, d.TaoLuc
    FROM dbo.DonHang AS d
    WHERE d.KhachHangId = kh.Id
    ORDER BY d.TaoLuc DESC, d.Id DESC
) AS don;
~~~

- `CROSS APPLY` corresponds to an inner lateral join: keeps outer rows only when the subquery returns rows.
- `OUTER APPLY` corresponds to a left lateral join: keeps outer rows even when the subquery returns zero rows.

MySQL 8.0.14+ supports `LATERAL` derived tables in appropriate positions. Oracle supports `LATERAL`/`APPLY` depending on version. SQLite lacks general `LATERAL` syntax; use correlated subqueries or a window CTE instead.

Window alternative:

~~~sql
WITH x AS (
    SELECT
        d.*,
        ROW_NUMBER() OVER (
            PARTITION BY khach_hang_id
            ORDER BY tao_luc DESC, id DESC
        ) AS rn
    FROM don_hang AS d
)
SELECT kh.id, kh.ten, x.id AS don_moi_nhat
FROM khach_hang AS kh
LEFT JOIN x
  ON x.khach_hang_id = kh.id
 AND x.rn = 1;
~~~

## 23. FETCH FIRST, TOP, and WITH TIES

PostgreSQL/Oracle:

~~~sql
SELECT *
FROM doanh_thu
ORDER BY so_tien DESC
FETCH FIRST 3 ROWS ONLY;
~~~

Including rows tied with the last selected row:

~~~sql
SELECT *
FROM doanh_thu
ORDER BY so_tien DESC
FETCH FIRST 3 ROWS WITH TIES;
~~~

SQL Server:

~~~sql
SELECT TOP (3) WITH TIES *
FROM dbo.DoanhThu
ORDER BY SoTien DESC;
~~~

MySQL and SQLite typically use `LIMIT` and lack a standard `WITH TIES` equivalent:

~~~sql
SELECT *
FROM doanh_thu
ORDER BY so_tien DESC
LIMIT 3;
~~~

Emulating ties with `RANK`:

~~~sql
WITH x AS (
    SELECT d.*,
           RANK() OVER (ORDER BY so_tien DESC) AS r
    FROM doanh_thu AS d
)
SELECT *
FROM x
WHERE r <= 3
ORDER BY so_tien DESC;
~~~

If you want strictly three rows, add a unique key to `ROW_NUMBER`'s `ORDER BY`. If you want to keep revenue ties, omit `id` from `RANK`'s `ORDER BY` so tied values remain grouped.

## 24. PostgreSQL DISTINCT ON

PostgreSQL offers the `DISTINCT ON` extension to pick one representative row per group:

~~~sql
SELECT DISTINCT ON (nhan_vien)
    nhan_vien,
    ngay_ban,
    so_tien
FROM doanh_thu
ORDER BY nhan_vien, ngay_ban DESC, id DESC;
~~~

More portable alternative:

~~~sql
WITH x AS (
    SELECT
        d.*,
        ROW_NUMBER() OVER (
            PARTITION BY nhan_vien
            ORDER BY ngay_ban DESC, id DESC
        ) AS rn
    FROM doanh_thu AS d
)
SELECT nhan_vien, ngay_ban, so_tien
FROM x
WHERE rn = 1;
~~~

## 25. NULLS FIRST and NULLS LAST

Some DBMSs support explicit NULL placement:

~~~sql
SELECT *
FROM nhan_vien
ORDER BY manager_id NULLS FIRST, id;
~~~

PostgreSQL and Oracle support this syntax. Traditional SQL Server and MySQL do not. Emulate portably with `CASE`:

~~~sql
SELECT *
FROM nhan_vien
ORDER BY
    CASE WHEN manager_id IS NULL THEN 0 ELSE 1 END,
    manager_id,
    id;
~~~

Inside window functions, place the same expression inside `OVER (... ORDER BY ...)`.

## 26. Combining Recursive CTEs and Window Functions

A clean pattern lets a recursive CTE resolve nodes and depth, then applies window functions in a subsequent CTE:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, manager_id, ho_ten, 0 AS cap
    FROM nhan_vien
    WHERE manager_id IS NULL

    UNION ALL

    SELECT nv.id, nv.manager_id, nv.ho_ten, c.cap + 1
    FROM nhan_vien nv
    JOIN cay c ON nv.manager_id = c.id
),
xep_so AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY cap
            ORDER BY id
        ) AS stt_trong_cap
    FROM cay
)
SELECT *
FROM xep_so
ORDER BY cap, stt_trong_cap;
~~~

Many DBMSs forbid aggregates and window functions inside recursive members. Separating them into two layers keeps queries valid and portable: recursion finds nodes, windows rank the results.

## 27. Combining Aggregation and Window Functions

Compute revenue per employee, regional rank, and regional total:

~~~sql
WITH tong_nhan_vien AS (
    SELECT khu_vuc, nhan_vien, SUM(so_tien) AS tong
    FROM doanh_thu
    GROUP BY khu_vuc, nhan_vien
),
xep_hang AS (
    SELECT
        khu_vuc,
        nhan_vien,
        tong,
        RANK() OVER (
            PARTITION BY khu_vuc
            ORDER BY tong DESC
        ) AS hang
    FROM tong_nhan_vien
)
SELECT
    khu_vuc,
    nhan_vien,
    tong,
    hang,
    SUM(tong) OVER (
        PARTITION BY khu_vuc
    ) AS tong_khu_vuc
FROM xep_hang
ORDER BY khu_vuc, hang, nhan_vien;
~~~

The first CTE aggregates; the second ranks; the final `SELECT` attaches regional totals without collapsing individual employee rows.

## 28. Cross-DBMS Comparison Table

| Feature | PostgreSQL | MySQL 8 | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Regular CTE | Yes | Yes | Yes | Yes | Yes |
| Recursive CTE | `WITH RECURSIVE` | `WITH RECURSIVE` | `WITH` | `WITH` factoring | `WITH RECURSIVE` |
| `SEARCH`/`CYCLE` | Yes (modern releases) | Not same syntax | No | Yes | No |
| Dedicated hierarchy | CTE | CTE | CTE | `CONNECT BY` | CTE |
| Window functions | Yes | Yes | Yes | Yes | Yes since 3.25 |
| `ROWS`/`RANGE` | Yes | Yes | Yes | Yes | Yes |
| `GROUPS`/`EXCLUDE` | Yes by version | Not same support | Not same support | By version | Yes by version |
| `FILTER` aggregate | Yes | Not same syntax | No | By version | Yes |
| Named `WINDOW` | Yes | Yes | Not standard syntax | Specific syntax | Yes |
| `QUALIFY` | No | No | No | Recent versions where applicable | No |
| `ROLLUP` | Yes | Yes | Yes | Yes | No native |
| `CUBE`/`GROUPING SETS` | Yes | Not common native | Yes | Yes | No native |
| `PIVOT`/`UNPIVOT` | No identical native | No native | Yes | Yes | No native |
| `LATERAL`/`APPLY` | `LATERAL` | `LATERAL` by version | `APPLY` | `LATERAL`/`APPLY` | Not general |
| `FETCH`/`TOP WITH TIES` | `FETCH` | No equivalent | `TOP` | `FETCH` | No (emulate) |
| `DISTINCT ON` | Yes | No | No | No | No |

This is a high-level map; always verify the exact version and syntax limits of your target environment.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Recursive CTE without termination condition | Infinite or limit-aborted recursion | Add termination predicate and cycle guard |
| Assuming `UNION` always blocks cycles | Differing paths/depths still keep rows | Track visited nodes explicitly |
| Not casting `path` in MySQL anchor | Length errors or truncation | Cast anchor path wide enough |
| Disabling SQL Server `MAXRECURSION` | Runaway query | Keep safe limits and check cycles |
| Relying on CTE generation order | Unstable output | Add outer `ORDER BY` |
| Filtering inside recursive member when filtering output | Prunes child subtrees | Filter after recursive CTE |
| Enumerating all paths in large graphs | Combinatorial row explosion | Track visited sets, cap depth, or use graph algorithms |
| Confusing `GROUP BY` with window functions | Loses row-level detail | Use `OVER` when rows must stay intact |
| `ROW_NUMBER` without a tie-breaker | Nondeterministic selection | Add unique tie-breaker key |
| Using `RANK` when strictly N rows are wanted | Can return > N rows | Use `ROW_NUMBER` |
| Using `ROW_NUMBER` when ties must be kept | Drops tied rows | Use `RANK`/`DENSE_RANK` |
| `LAST_VALUE` with default frame | Misses partition end | Use `UNBOUNDED FOLLOWING` |
| Omitting `ROWS`/`RANGE` explicitly | Peers cause unexpected running totals | Declare frame explicitly |
| Assuming `ORDER BY` in `OVER` sorts output | Output order not guaranteed | Add outermost `ORDER BY` |
| Using window alias in `WHERE` | Error: alias does not exist yet | Wrap in CTE/subquery or use `QUALIFY` |
| Using `FILTER` on unsupported DBMS | Query fails | Use `CASE WHEN` |
| High-dimensional `CUBE` | Too many grouping sets | Specify exact `GROUPING SETS` |
| Confusing subtotal `NULL` with source `NULL` | Misread reports | Use `GROUPING` |
| Dynamic `PIVOT` without allowlisting | Identifier SQL injection | Allowlist column names |
| Using `FETCH WITH TIES` on unsupported DBMS | Syntax error | Use `TOP`/`RANK` |
| Using `DISTINCT ON` outside PostgreSQL | Non-portable | Use `ROW_NUMBER` |
| Using unsupported `LATERAL` | Query fails | Use `APPLY`, correlated subquery, or window CTE |
| Assuming CTEs always materialize | Wrong performance estimate | Inspect execution plan |
| Placing window functions in recursive member | Disallowed on most DBMSs | Separate into two CTE layers |
| Testing only single-root trees | Misses multi-root, orphan, or cyclic data | Test edge cases |

## 30. Choosing the Right Tool

| Problem | Tool |
| --- | --- |
| Traversing org charts / category trees | Recursive CTE or Oracle `CONNECT BY` |
| Graph traversal | Path/visited recursive CTE; dedicated graph algorithms at scale |
| Ranking within groups | `ROW_NUMBER`/`RANK`/`DENSE_RANK` |
| Top-N per group | `ROW_NUMBER` + CTE |
| Comparing previous/next rows | `LAG`/`LEAD` |
| Running totals | `SUM OVER` with explicit frame |
| Moving averages | `AVG OVER ROWS` |
| First/last value per partition | `FIRST_VALUE`/`LAST_VALUE` with explicit frame |
| Multi-level subtotals | `ROLLUP`/`GROUPING SETS` |
| All dimension combinations | `CUBE` when dimension count is small |
| Rows to columns | `PIVOT` or conditional aggregation |
| Latest row per parent | `LATERAL`/`APPLY` or `ROW_NUMBER` |
| Filtering window outputs | `QUALIFY` or CTE/subquery |
| Top-N preserving ties | `FETCH`/`TOP WITH TIES` or `RANK` |
| Representative row per group in PostgreSQL | `DISTINCT ON` or `ROW_NUMBER` |

## 31. Practice Exercises with Solutions

Exercises 1–10 use `nhan_vien`; the rest use `doanh_thu` from Section 11. Run in a test database.

### Exercise 1. Count From 1 to 10

~~~sql
WITH RECURSIVE day_so(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM day_so WHERE n < 10
)
SELECT n FROM day_so ORDER BY n;
~~~

**Answer:** 10 rows from 1 to 10. The termination condition is `n < 10`.

### Exercise 2. Retrieve All Subordinates of Minh

~~~sql
WITH RECURSIVE cap_duoi AS (
    SELECT id, manager_id, ho_ten, 0 AS cap
    FROM nhan_vien WHERE id = 2
    UNION ALL
    SELECT nv.id, nv.manager_id, nv.ho_ten, c.cap + 1
    FROM nhan_vien nv
    JOIN cap_duoi c ON nv.manager_id = c.id
)
SELECT * FROM cap_duoi ORDER BY cap, id;
~~~

**Answer:** Minh, Nam, Linh, Binh.

### Exercise 3. Why Doesn't UNION Always Stop Cycles?

**Answer:** `UNION` compares the entire column list. The same node with a different `path` or `depth` produces a distinct row. Track visited nodes/paths or use `CYCLE`.

### Exercise 4. Depth-First Ordering

**Answer:** Build an array/string `path` and `ORDER BY path` in the outer `SELECT`; PostgreSQL and Oracle also provide `SEARCH DEPTH FIRST` in supported versions.

### Exercise 5. SQL Server Recursion Limit

**Answer:** Use `OPTION (MAXRECURSION n)`. This is a safety guard, not a replacement for a termination condition.

### Exercise 6. MySQL Path String

**Answer:** `CAST` the path in the anchor to a sufficiently wide `CHAR`, append IDs in the recursive member, and use `LOCATE` with delimiters to detect visited nodes.

### Exercise 7. Oracle Hierarchy

**Answer:** `START WITH` selects roots, `CONNECT BY PRIOR` joins parent to child, and `LEVEL` tracks depth. Use `NOCYCLE` to guard against cycles.

### Exercise 8. Are CTEs Temporary Tables?

**Answer:** No. CTEs are statement-scoped; optimizers may inline or materialize them depending on the DBMS and plan.

### Exercise 9. Filtering Output vs. Pruning

**Answer:** Filtering in the outer `SELECT` preserves full tree traversal; filtering inside the recursive member prunes subtrees below non-matching nodes.

### Exercise 10. Multi-Path Graphs

**Answer:** Track `path` in the recursive CTE and block nodes already on the current path. For large graphs, enforce bounds or use specialized algorithms.

### Exercise 11. Regional Totals While Keeping Every Order

~~~sql
SELECT id, khu_vuc, so_tien,
       SUM(so_tien) OVER (PARTITION BY khu_vuc) AS tong_vung
FROM doanh_thu;
~~~

**Answer:** Every order row stays intact, with the regional total repeated on each row.

### Exercise 12. Running Total per Employee

~~~sql
SELECT
    nhan_vien, ngay_ban, id, so_tien,
    SUM(so_tien) OVER (
        PARTITION BY nhan_vien
        ORDER BY ngay_ban, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM doanh_thu;
~~~

**Answer:** Sums from the employee's first row through the current row.

### Exercise 13. Revenue Rank Within Each Region

~~~sql
SELECT nhan_vien, khu_vuc, so_tien,
       DENSE_RANK() OVER (
           PARTITION BY khu_vuc ORDER BY so_tien DESC
       ) AS hang
FROM doanh_thu;
~~~

**Answer:** Each region ranks independently; identical revenues share the same rank with no gaps.

### Exercise 14. Reading Previous Row's Revenue

~~~sql
SELECT nhan_vien, ngay_ban, so_tien,
       LAG(so_tien) OVER (
           PARTITION BY nhan_vien ORDER BY ngay_ban, id
       ) AS don_truoc
FROM doanh_thu;
~~~

**Answer:** Each employee's first row receives SQL `NULL` because no prior row exists.

### Exercise 15. LAST_VALUE for Partition End

**Answer:** Use `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`; the default frame often stops at the current row or peer group.

### Exercise 16. ROWS vs. RANGE

**Answer:** `ROWS` counts physical row offsets; `RANGE` groups by `ORDER BY` values and peers. Same-date orders receive identical cumulative totals under `RANGE`.

### Exercise 17. Top 2 per Region

~~~sql
WITH x AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY khu_vuc
               ORDER BY so_tien DESC, id
           ) AS rn
    FROM doanh_thu
)
SELECT * FROM x WHERE rn <= 2;
~~~

**Answer:** At most two rows per region; switch to `RANK` if ties should be preserved.

### Exercise 18. Sum of Orders >= 200

~~~sql
SELECT id,
       SUM(CASE WHEN so_tien >= 200 THEN so_tien ELSE 0 END)
           OVER (PARTITION BY khu_vuc) AS tong_don_lon
FROM doanh_thu;
~~~

**Answer:** `CASE` is the broadly portable alternative to `FILTER`.

### Exercise 19. Subtotals by Region/Employee

~~~sql
SELECT khu_vuc, nhan_vien, SUM(so_tien)
FROM doanh_thu
GROUP BY ROLLUP (khu_vuc, nhan_vien);
~~~

**Answer:** Produces `(khu_vuc, nhan_vien)` totals, regional subtotals, and grand total.

### Exercise 20. Explicit Aggregation Sets

~~~sql
SELECT khu_vuc, nhan_vien, SUM(so_tien)
FROM doanh_thu
GROUP BY GROUPING SETS (
    (khu_vuc, nhan_vien), (khu_vuc), ()
);
~~~

**Answer:** Generates only the three listed grouping levels.

### Exercise 21. Pivot Without Extensions

~~~sql
SELECT khu_vuc,
       SUM(CASE WHEN quy = 'Q1' THEN doanh_thu ELSE 0 END) AS q1,
       SUM(CASE WHEN quy = 'Q2' THEN doanh_thu ELSE 0 END) AS q2
FROM doanh_thu_quy
GROUP BY khu_vuc;
~~~

**Answer:** Conditional aggregation turns quarter values into output columns.

### Exercise 22. Latest Order per Customer

**Answer:** PostgreSQL uses `LEFT JOIN LATERAL`; SQL Server uses `OUTER APPLY`; the portable alternative uses `ROW_NUMBER() OVER (PARTITION BY customer_id ...)` with `LEFT JOIN`.

### Exercise 23. Top 3 Preserving Ties

**Answer:** PostgreSQL/Oracle use `FETCH FIRST 3 ROWS WITH TIES`; SQL Server uses `TOP (3) WITH TIES`; other DBMSs can use `RANK() <= 3`.

### Exercise 24. DISTINCT ON

**Question:** Can PostgreSQL's `DISTINCT ON` be used in SQL Server?

**Answer:** No. Use `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` and filter `rn = 1`.

### Exercise 25. NULLS LAST

**Answer:** If a DBMS lacks `NULLS LAST` syntax, write `ORDER BY CASE WHEN col IS NULL THEN 1 ELSE 0 END, col`.

## 32. Advanced SQL Implementation Checklist

1. Which DBMS and exact version are running?
2. Does recursive CTE syntax require `WITH RECURSIVE` or `WITH`?
3. Do anchor and recursive members match in column count and compatible types?
4. Are both a termination condition and cycle guard present?
5. Can data contain multiple roots, orphans, cycles, or multi-path graphs?
6. Do you need reachable nodes, all paths, or shortest paths?
7. Are recursion limits and timeouts configured?
8. Does the final output have an outer `ORDER BY`?
9. Does the plan inline or materialize the CTE?
10. Does `PARTITION BY` match business grouping?
11. Does `ORDER BY` include a tie-breaker where needed?
12. Did you pick `ROWS`, `RANGE`, or `GROUPS` deliberately?
13. Are you relying accidentally on a default frame?
14. Do `LAST_VALUE`/`FIRST_VALUE` use the intended frame?
15. How are `NULL`s and peer rows handled?
16. Do you want strictly N rows or N rank levels?
17. Are window results filtered via `QUALIFY` or a CTE/subquery?
18. Is `FILTER` supported or is `CASE` needed?
19. Are `ROLLUP`/`CUBE`/`GROUPING SETS` available?
20. Are subtotal `NULL`s distinguished from source `NULL`s?
21. Are dynamic `PIVOT` identifiers allowlisted?
22. Is `LATERAL`/`APPLY` supported?
23. Do `FETCH WITH TIES`/`TOP`/`LIMIT` match desired semantics?
24. Does the execution plan show expensive sorts, spools, or large temp spills?
25. Do indexes support recursive joins, partitions, and sorting?
26. Have ties, `NULL`s, empty partitions, cycles, and multiple roots been tested?
27. Is there a separate test per target dialect?
28. Are dynamic `ORDER BY`/`PIVOT` queries protected against SQL injection?
29. Are portable fallbacks in place when an extension is unavailable?
30. Was performance measured on production-like data volumes?

## 33. Official References

Consult documentation for your exact DBMS version:

- **PostgreSQL:** [WITH Queries](https://www.postgresql.org/docs/current/queries-with.html), [Window Functions](https://www.postgresql.org/docs/current/functions-window.html), [SELECT](https://www.postgresql.org/docs/current/sql-select.html), [Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html).
- **MySQL:** [WITH / CTE](https://dev.mysql.com/doc/refman/8.4/en/with.html), [Window Function Descriptions](https://dev.mysql.com/doc/refman/8.4/en/window-function-descriptions.html), [Window Function Usage](https://dev.mysql.com/doc/refman/8.4/en/window-functions-usage.html), [GROUP BY Modifiers](https://dev.mysql.com/doc/refman/8.4/en/group-by-modifiers.html).
- **SQL Server:** [CTE](https://learn.microsoft.com/en-us/sql/t-sql/queries/with-common-table-expression-transact-sql), [OVER Clause](https://learn.microsoft.com/en-us/sql/t-sql/queries/select-over-clause-transact-sql), [PIVOT and UNPIVOT](https://learn.microsoft.com/en-us/sql/t-sql/queries/from-using-pivot-and-unpivot).
- **Oracle:** [SELECT](https://docs.oracle.com/en/database/oracle/oracle-database/23/sqlrf/SELECT.html), [Hierarchical Queries](https://docs.oracle.com/en/database/oracle/oracle-database/23/sqlrf/Hierarchical-Queries.html), [Analytic Functions](https://docs.oracle.com/en/database/oracle/oracle-database/23/sqlrf/Analytic-Functions.html).
- **SQLite:** [WITH Clause](https://www.sqlite.org/lang_with.html), [Window Functions](https://www.sqlite.org/windowfunctions.html), [SELECT](https://www.sqlite.org/lang_select.html).

## 34. Summary

- **Recursive CTEs** expand row sets iteratively, making them ideal for trees, multi-level hierarchies, and bounded graph traversal. They require clear termination conditions, cycle guards, and resource limits.
- **Window functions** calculate ranks, lead/lag values, running totals, moving averages, and partition aggregates without collapsing individual rows. Understand peers and window frames—especially `ROWS`/`RANGE`/`GROUPS`.
- **Extended clauses** such as `SEARCH`/`CYCLE`, `FILTER`, `QUALIFY`, `GROUPING SETS`, `ROLLUP`/`CUBE`, `PIVOT`, `LATERAL`/`APPLY`, `FETCH WITH TIES`, and `DISTINCT ON` make analytical SQL concise, yet not all of them are portable.
- **Cross-database SQL** demands distinguishing syntax, data types, recursion caps, frame support, and optimizer execution strategies.

Before shipping advanced SQL into production, verify **which rows are generated, which partition each row belongs to, which rows belong to its frame, and whether your target DBMS supports that exact syntax**. That foundation keeps analytical queries both accurate and stable.
