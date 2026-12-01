# Traversing Parent-Child Trees and Computing Depth with SQL Recursive Queries

> **Module:** Database SQL  
> **Chapter:** Recursive Queries  
> **Lesson:** Traversing Parent-Child Trees and Computing Depth

A relational database often stores a hierarchy within a single table: each employee can have a manager; each category has a parent category; each department sits under a parent unit; each comment can reply to another comment. When you need **all subordinate levels**, the **ancestor chain**, **a node's depth**, or **the maximum depth of a tree**, a single ordinary `JOIN` query is usually insufficient because the number of levels is not fixed.

**Recursive queries**, typically written using a **recursive common table expression (CTE)**, let you start from a set of root nodes and repeatedly follow parent–child relationships until no new nodes remain. This lesson covers how to construct the query, interpret results, handle cycles, and account for differences across database management systems.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Recognize the **adjacency list** model using **id** and **parent_id** (or **quan_ly_id**) columns to represent a tree.
- Distinguish **root node**, **parent node**, **direct child node**, **descendant**, **ancestor**, **leaf**, **level**, and **depth**.
- Write **WITH RECURSIVE** with **anchor** and **recursive member** parts connected by **UNION ALL**.
- Traverse **from root to leaves**, traverse **a subtree**, and walk backward **from a node up to its ancestors**.
- Compute **per-node depth**, **maximum depth**, **node count per level**, and **descendant count** for a node.
- Build a path from the root to a node; understand that **presentation order** differs from the CTE's **internal processing order**.
- Identify **multiple roots**, **orphans**, **cycles**, **duplicate keys**, and structures that are no longer true trees.
- Bound recursion using level limits and cycle-detection mechanisms; understand why **UNION** does not completely replace cycle prevention.
- Compare syntax across **PostgreSQL**, **MySQL 8+**, **SQL Server**, **SQLite**, and **Oracle Database**.
- Apply these queries in production systems and read expected outputs from sample data.

## 2. How Is a Parent-Child Tree Stored in a Relational Table?

A tree consists of **nodes** and **edges**. Every node except the root has exactly **one direct parent**. A parent can have zero, one, or many children.

Example table **nhan_vien**:

| id | ho_ten | quan_ly_id |
|---:|---|---:|
| 1 | Lan | NULL |
| 2 | Minh | 1 |
| 3 | Hoa | 1 |
| 4 | Bình | 2 |
| 5 | An | 2 |
| 6 | Dũng | 3 |
| 7 | Hà | 3 |
| 8 | Trang | 6 |
| 9 | Mai | 6 |
| 10 | Linh | NULL |
| 11 | Tâm | 10 |
| 12 | Quỳnh | 8 |

Where:

- **id**: unique identifier for each employee.
- **ho_ten**: display name.
- **quan_ly_id**: direct manager's employee ID, referencing **nhan_vien.id**.
- **quan_ly_id IS NULL**: employee without a direct manager within this structure, treated as a **root**.

A visual diagram:

~~~text
Lan (1)
├── Minh (2)
│   ├── Bình (4)
│   └── An (5)
└── Hoa (3)
    ├── Dũng (6)
    │   ├── Trang (8)
    │   │   └── Quỳnh (12)
    │   └── Mai (9)
    └── Hà (7)

Linh (10)
└── Tâm (11)
~~~

The table contains **two independent trees**, so the entire dataset forms a **forest**. Having multiple roots is valid when the model supports multiple organizations or multiple category trees.

### 2.1. Relationships to Distinguish

Consider employee **Trang (8)**:

| Concept | Value |
|---|---|
| Direct parent | Dũng (6) |
| Tree root | Lan (1) |
| Ancestors | Dũng (6), Hoa (3), Lan (1) |
| Direct child | Quỳnh (12) |
| Descendants | Quỳnh (12) |
| Path from root | Lan → Hoa → Dũng → Trang |
| Depth when root is 0 | 3 |
| Distance to root | 3 edges |

**Direct children** differ from **all descendants**. A single JOIN can retrieve direct children, whereas retrieving all descendants across an arbitrary number of levels requires iterating the relationship.

### 2.2. Defining Depth Before Querying

In this lesson, by default:

\[
\operatorname{depth}(\text{root})=0
\]

For each child node:

\[
\operatorname{depth}(\text{child})=\operatorname{depth}(\text{parent})+1
\]

Thus, depth equals the **number of edges from the root to the node**, not the number of nodes along the path.

| Node | Path | Depth from root |
|---|---|---:|
| Lan (1) | Lan | 0 |
| Hoa (3) | Lan → Hoa | 1 |
| Dũng (6) | Lan → Hoa → Dũng | 2 |
| Trang (8) | Lan → Hoa → Dũng → Trang | 3 |
| Quỳnh (12) | Lan → Hoa → Dũng → Trang → Quỳnh | 4 |

Some applications call **level** 1 for the root; under that convention, **level = depth + 1**. Both conventions can be valid, but you **must pick and document one convention** to avoid off-by-one bugs.

## 3. Preparing Data for Hands-On Practice

Example DDL for several common DBMSs:

~~~sql
CREATE TABLE nhan_vien (
    id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    quan_ly_id INTEGER,
    CONSTRAINT fk_nhan_vien_quan_ly
        FOREIGN KEY (quan_ly_id)
        REFERENCES nhan_vien(id)
);
~~~

In this structure, the **self-referencing FOREIGN KEY** ensures that any non-NULL manager ID must exist in the table; roots with **quan_ly_id NULL** are still allowed.

Load sample data:

~~~sql
INSERT INTO nhan_vien (id, ho_ten, quan_ly_id) VALUES
    (1,  'Lan',   NULL),
    (2,  'Minh',  1),
    (3,  'Hoa',   1),
    (4,  'Bình',  2),
    (5,  'An',    2),
    (6,  'Dũng',  3),
    (7,  'Hà',    3),
    (8,  'Trang', 6),
    (9,  'Mai',   6),
    (10, 'Linh',  NULL),
    (11, 'Tâm',   10),
    (12, 'Quỳnh', 8);
~~~

The **multi-row VALUES INSERT** syntax is not verbatim compatible with every Oracle version; on Oracle 19c you typically need `INSERT ALL` or multiple `INSERT` statements. For this lesson, what matters is the **logical dataset** and recursive queries, not the multi-row insert syntax.

**Do not run sample data inserts on a production environment.** Use a practice database or a rollbackable transaction.

### 3.1. Why Can't We Just Join a Fixed 2–3 Times?

To get Lan's direct children:

~~~sql
SELECT id, ho_ten, quan_ly_id
FROM nhan_vien
WHERE quan_ly_id = 1;
~~~

Result: Minh (2), Hoa (3).

To get Lan's grandchildren, you can join two copies of the table:

~~~sql
SELECT
    c2.id,
    c2.ho_ten
FROM nhan_vien c1
JOIN nhan_vien c2
    ON c2.quan_ly_id = c1.id
WHERE c1.quan_ly_id = 1;
~~~

Result: Bình, An, Dũng, Hà (level 2). However, getting Trang, Mai, and Quỳnh requires another join, and then more joins after that. If an enterprise has 20 levels, writing a fixed number of JOINs becomes unmaintainable and inflexible.

A **recursive CTE** solves this by describing **one parent → child step** and letting the DBMS repeat that step until no new results remain.

## 4. What Components Make Up a Recursive CTE?

General pattern:

~~~sql
WITH RECURSIVE ten_cte AS (
    -- Part 1: anchor (starting point)
    SELECT ...

    UNION ALL

    -- Part 2: recursive member (one iterative step)
    SELECT ...
    FROM bang_con ...
    JOIN ten_cte ...
        ON ...
)
SELECT ...
FROM ten_cte;
~~~

There are three conceptual parts:

1. **Anchor member:** identifies the initial rows of the traversal, such as all nodes with `quan_ly_id NULL`.
2. **Recursive member:** from the rows just found, finds their direct children and computes additional attributes such as `depth + 1`.
3. **Final query:** reads the result set after the CTE completes; it can sort, filter, or aggregate.

**UNION ALL** combines the anchor rows and the rows produced by the recursive steps **without automatically deduplicating**. In a valid tree, each node has exactly one path from a root, so using `UNION ALL` is usually both simple and efficient.

### 4.1. Traversing from Roots Downward

~~~sql
WITH RECURSIVE cay AS (
    -- Anchor: all roots at depth 0
    SELECT
        id,
        ho_ten,
        quan_ly_id,
        0 AS do_sau,
        id AS ma_goc
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    -- Recursive member: find children of already-discovered nodes
    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        c.do_sau + 1 AS do_sau,
        c.ma_goc
    FROM nhan_vien n
    JOIN cay c
        ON n.quan_ly_id = c.id
)
SELECT
    id,
    ho_ten,
    quan_ly_id,
    ma_goc,
    do_sau
FROM cay
ORDER BY ma_goc, do_sau, id;
~~~

This query expresses the exact semantics for **PostgreSQL, MySQL 8+, SQLite**, and other DBMSs supporting **WITH RECURSIVE** with compatible syntax. SQL Server and Oracle do not write the **RECURSIVE** keyword here; the dialect section below shows how to adapt it.

**ma_goc** is the **id of the anchor node**, carried down to all children via **c.ma_goc**. It separates trees within the same forest.

### 4.2. Expected Result

On the sample dataset:

| id | ho_ten | ma_goc | do_sau |
|---:|---|---:|---:|
| 1 | Lan | 1 | 0 |
| 2 | Minh | 1 | 1 |
| 3 | Hoa | 1 | 1 |
| 4 | Bình | 1 | 2 |
| 5 | An | 1 | 2 |
| 6 | Dũng | 1 | 2 |
| 7 | Hà | 1 | 2 |
| 8 | Trang | 1 | 3 |
| 9 | Mai | 1 | 3 |
| 12 | Quỳnh | 1 | 4 |
| 10 | Linh | 10 | 0 |
| 11 | Tâm | 10 | 1 |

This is ordered by **ORDER BY ma_goc, do_sau, id**: sorted by root, depth, and then ID. The query does not guarantee presenting "all of Minh's branch before Hoa's branch"; **traversing relationships** and **sorting output** are two separate concepts.

### 4.3. Iteration-by-Iteration Walkthrough

For Lan's tree:

| Iteration | Newly discovered rows | Depth |
|---:|---|---:|
| Anchor | Lan (1) | 0 |
| 1 | Minh (2), Hoa (3) | 1 |
| 2 | Bình (4), An (5), Dũng (6), Hà (7) | 2 |
| 3 | Trang (8), Mai (9) | 3 |
| 4 | Quỳnh (12) | 4 |
| 5 | No new children | Terminate |

In a typical recursive CTE execution model, the DBMS maintains an intermediate working set for each iteration. Physical processing and row order within each iteration are not necessarily identical across engines.

### 4.4. Why Is the JOIN Condition Written This Way?

~~~sql
ON n.quan_ly_id = c.id
~~~

**n** is a candidate **child** in the base table. **c** is an **already-found parent** node in the CTE. The condition requires `n`'s manager ID to match `c`'s ID.

If written backward:

~~~sql
ON n.id = c.quan_ly_id
~~~

that walks **up to the parent**, not down to children. Choosing the right edge direction is the single most important detail when writing the recursive member.

## 5. Computing Per-Node Depth

The depth value is generated as follows:

~~~sql
-- Anchor:
0 AS do_sau

-- Recursive member:
c.do_sau + 1 AS do_sau
~~~

By definition:

\[
d(\text{child})=d(\text{parent})+1
\]

For Trang (8), the path is **1 → 3 → 6 → 8**, which has three edges, so the depth is **3**. Quỳnh (12) is one more edge away, so the depth is **4**.

### 5.1. If You Want the Root to Have level = 1

Change only the anchor:

~~~sql
SELECT id, ho_ten, quan_ly_id, 1 AS cap_do
FROM nhan_vien
WHERE quan_ly_id IS NULL
~~~

The recursive part still computes **c.cap_do + 1**. Then Lan/Linh are at level 1, Minh/Hoa/Tâm at level 2, and Quỳnh at level 5.

Never mix zero-based **do_sau** and one-based **cap_do** in the same report without explicitly stating the convention.

### 5.2. Depth Is Not Child Count

- **Depth**: number of edges from the root to the node.
- **Direct child count**: number of nodes whose `quan_ly_id` equals that node's `id`.
- **Descendant count**: number of nodes underneath a node across all levels.
- **Node height**: length of the longest path from that node down to a leaf, usually measured in edges.

For instance, Hoa (3) has **2 direct children** (Dũng (6) and Hà (7)), **5 total descendants** (6, 7, 8, 9, and Quỳnh (12)). Hoa's height is **3 edges** along `3 → 6 → 8 → 12`. Hoa's depth from root Lan is only **1**.

Distinguishing these quantities prevents mislabeling "depth" when you actually need "height" or "descendant levels".

## 6. Traversing a Subtree from a Given Node

To retrieve all employees under **Hoa (3)**, change the anchor to the node with `id = 3`.

~~~sql
WITH RECURSIVE cay_con AS (
    SELECT
        id,
        ho_ten,
        quan_ly_id,
        0 AS do_sau_tuong_doi
    FROM nhan_vien
    WHERE id = 3

    UNION ALL

    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        c.do_sau_tuong_doi + 1
    FROM nhan_vien n
    JOIN cay_con c
        ON n.quan_ly_id = c.id
)
SELECT
    id,
    ho_ten,
    do_sau_tuong_doi
FROM cay_con
ORDER BY do_sau_tuong_doi, id;
~~~

Result:

| id | ho_ten | do_sau_tuong_doi |
|---:|---|---:|
| 3 | Hoa | 0 |
| 6 | Dũng | 1 |
| 7 | Hà | 1 |
| 8 | Trang | 2 |
| 9 | Mai | 2 |
| 12 | Quỳnh | 3 |

**do_sau_tuong_doi** in this example measures **distance from Hoa**, not global depth from root Lan. Trang has a global depth of 3, whereas Trang's relative depth from Hoa is 2.

### 6.1. Does the Subtree Include the Selected Node?

The query above **includes** Hoa (the anchor). If the requirement is "only Hoa's subordinates, excluding Hoa herself", filter in the outer `SELECT`:

~~~sql
SELECT id, ho_ten, do_sau_tuong_doi
FROM cay_con
WHERE do_sau_tuong_doi > 0;
~~~

This keeps Hoa as the starting point for finding children, then excludes Hoa when returning results. **Never exclude the anchor before recursion**, because if the anchor is missing, traversal cannot descend.

### 6.2. Subtree of a Leaf Node

If you choose **Bình (4)**, the anchor returns one row for Bình at depth 0; the recursive step finds no children. The result has one row if the subtree root is included, or zero rows if filtered by `do_sau_tuong_doi > 0`.

### 6.3. Subtree of a Nonexistent ID

If the anchor uses **id = 999** and no such record exists, the anchor set is empty; the recursive member cannot generate any rows. The result is empty.

At the application layer, distinguish **"node 999 does not exist"** from **"node exists but has no subordinates"**. The second case produces one row when the anchor is included, whereas the first produces zero rows.

## 7. Walking Upward: Finding Ancestors and Distance to Root

To see who **Quỳnh (12)** reports up to, start at 12 and repeatedly look up the **parent**.

~~~sql
WITH RECURSIVE to_tien AS (
    SELECT
        id,
        ho_ten,
        quan_ly_id,
        0 AS khoang_cach
    FROM nhan_vien
    WHERE id = 12

    UNION ALL

    SELECT
        cha.id,
        cha.ho_ten,
        cha.quan_ly_id,
        t.khoang_cach + 1
    FROM nhan_vien cha
    JOIN to_tien t
        ON cha.id = t.quan_ly_id
)
SELECT
    id,
    ho_ten,
    khoang_cach
FROM to_tien
ORDER BY khoang_cach;
~~~

Result:

| id | ho_ten | khoang_cach |
|---:|---|---:|
| 12 | Quỳnh | 0 |
| 8 | Trang | 1 |
| 6 | Dũng | 2 |
| 3 | Hoa | 3 |
| 1 | Lan | 4 |

In this query, **khoang_cach** is the number of edges **walking upward from Quỳnh**, not each ancestor's depth in the overall tree. Lan has global depth 0, yet `khoang_cach = 4` relative to Quỳnh.

### 7.1. Returning Only Ancestors, Excluding the Node Itself

~~~sql
SELECT id, ho_ten, khoang_cach
FROM to_tien
WHERE khoang_cach > 0
ORDER BY khoang_cach;
~~~

Result: Trang, Dũng, Hoa, Lan.

### 7.2. Finding the Node's Root

When the parent chain is valid and cycle-free, the root is the row in `to_tien` where **quan_ly_id IS NULL**:

~~~sql
SELECT id AS ma_goc, ho_ten AS ten_goc
FROM to_tien
WHERE quan_ly_id IS NULL;
~~~

For Quỳnh, the result is **Lan (1)**.

If a parent reference is missing mid-chain or there is a cycle, the query may fail to find a root row or loop if unprotected. The data-anomaly section covers how to handle this.

## 8. Computing the Maximum Depth of Each Tree

From the **cay** CTE in section 4, we can aggregate:

~~~sql
WITH RECURSIVE cay AS (
    SELECT
        id,
        quan_ly_id,
        0 AS do_sau,
        id AS ma_goc
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT
        n.id,
        n.quan_ly_id,
        c.do_sau + 1,
        c.ma_goc
    FROM nhan_vien n
    JOIN cay c
        ON n.quan_ly_id = c.id
)
SELECT
    ma_goc,
    MAX(do_sau) AS do_sau_lon_nhat
FROM cay
GROUP BY ma_goc
ORDER BY ma_goc;
~~~

Result:

| ma_goc | do_sau_lon_nhat |
|---:|---:|
| 1 | 4 |
| 10 | 1 |

- Lan's tree has the longest path **1 → 3 → 6 → 8 → 12**, consisting of 4 edges.
- Linh's tree has the path **10 → 11**, consisting of 1 edge.

**MAX(do_sau)** is the maximum depth among the nodes **reached by the CTE**. If there are orphan records or a cycle disconnected from any root, those rows do not appear in a CTE anchored at `quan_ly_id IS NULL`, so this result will not reflect disconnected rows.

### 8.1. Maximum Depth of the Entire Forest

If you only need a single value:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT MAX(do_sau) AS do_sau_lon_nhat
FROM cay;
~~~

Result on the sample data: **4**.

If the table has no roots at all, the CTE is empty; **MAX(...) over an empty set returns NULL** under standard aggregate semantics, not 0. That can indicate an empty table, purely cyclic data, or the wrong root-identification rule.

### 8.2. Height of a Subtree

Using the CTE starting at **Hoa (3)** from section 6:

~~~sql
SELECT MAX(do_sau_tuong_doi) AS chieu_cao
FROM cay_con;
~~~

The result is **3 edges**. Because the anchor has `do_sau_tuong_doi = 0`, a single-node subtree yields a height of 0.

Do not confuse **height measured downward from Hoa** with **Hoa's global depth**.

## 9. Counting Nodes at Each Depth

This supports reports like "how many employee tiers does the organization have" or "how many categories exist at each level".

~~~sql
WITH RECURSIVE cay AS (
    SELECT
        id,
        quan_ly_id,
        id AS ma_goc,
        0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT
        n.id,
        n.quan_ly_id,
        c.ma_goc,
        c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT
    ma_goc,
    do_sau,
    COUNT(*) AS so_nut
FROM cay
GROUP BY ma_goc, do_sau
ORDER BY ma_goc, do_sau;
~~~

Result:

| ma_goc | do_sau | so_nut |
|---:|---:|---:|
| 1 | 0 | 1 |
| 1 | 1 | 2 |
| 1 | 2 | 4 |
| 1 | 3 | 2 |
| 1 | 4 | 1 |
| 10 | 0 | 1 |
| 10 | 1 | 1 |

The sum of `so_nut` is **12**, matching the number of sample employees. In a **valid tree** starting from all roots, each node appears exactly once. If the data has nodes unreachable from any root or duplicate paths in a graph model, this sum may no longer match the source table row count.

## 10. Finding Leaf Nodes and Parent Nodes

A **leaf node** is a node with no **direct children** in the structure under consideration.

You do not need recursion to check whether a node has children:

~~~sql
SELECT
    n.id,
    n.ho_ten
FROM nhan_vien n
WHERE NOT EXISTS (
    SELECT 1
    FROM nhan_vien c
    WHERE c.quan_ly_id = n.id
)
ORDER BY n.id;
~~~

On the sample data, the leaves are:

| id | ho_ten |
|---:|---|
| 4 | Bình |
| 5 | An |
| 7 | Hà |
| 9 | Mai |
| 11 | Tâm |
| 12 | Quỳnh |

**Trang (8)** is not a leaf because she has child Quỳnh (12), even though Trang has only one child.

### 10.1. Combining Depth and Leaf Condition

To find which levels the leaves reside on:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, ho_ten, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.ho_ten, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT
    c.id,
    c.ho_ten,
    c.do_sau
FROM cay c
WHERE NOT EXISTS (
    SELECT 1
    FROM nhan_vien n
    WHERE n.quan_ly_id = c.id
)
ORDER BY c.do_sau DESC, c.id;
~~~

This finds **leaves across the whole table** while displaying only leaves **reachable from the roots**. On clean data, both sets match. With orphans or cycles, re-evaluate which set needs checking.

### 10.2. "Leaves in a Subtree Cut Off at Depth 2" Differ from True Leaves

If the CTE caps `do_sau <= 2` and then checks for no children inside the **CTE result**, a depth-2 node can look like a leaf even if it has children at depth 3 beyond the cap.

Therefore, distinguish:

- **True leaves of the full table:** have no children in the source table.
- **Leaves of a capped result set:** have no children within the query's depth limit.

These are two different concepts and can yield different answers.

## 11. Filtering by a Specific Depth

From the `cay` CTE:

~~~sql
SELECT id, ho_ten, ma_goc, do_sau
FROM cay
WHERE do_sau = 2;
~~~

The result on Lan's tree is **Bình (4), An (5), Dũng (6), Hà (7)**.

To retrieve nodes from level 1 through level 3:

~~~sql
SELECT id, ho_ten, do_sau
FROM cay
WHERE do_sau BETWEEN 1 AND 3;
~~~

**BETWEEN** is inclusive on both ends, keeping levels 1, 2, and 3 while excluding levels 0 and 4.

### 11.1. Filtering in the Outer SELECT Does Not Always Save Recursive Work

~~~sql
SELECT id, ho_ten, do_sau
FROM cay
WHERE do_sau <= 2;
~~~

Semantically, this returns nodes up to level 2. However, if the limit is only in the outer `SELECT`, the CTE may still traverse deeper before discarding rows.

If the goal is **not to generate recursive rows deeper than level 2**, place the bound inside the recursive member:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, ho_ten, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.ho_ten, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
    WHERE c.do_sau < 2
)
SELECT id, ho_ten, do_sau
FROM cay
ORDER BY do_sau, id;
~~~

The result contains **depths 0, 1, and 2**. When an iteration processes `c.do_sau = 2`, the condition **c.do_sau < 2** is no longer TRUE, so no depth-3 children are generated.

### 11.2. A Level Limit Does Not Equal Cycle Detection

If the data contains a cycle, a condition like **c.do_sau < 100** prevents recursion from running past 100 levels, yet **does not prove the data is valid**. It merely truncates output; nodes can repeat many times before hitting the cap.

When you need to detect or tolerate cyclic data, you need a solution that checks already-visited nodes along **each path**.

## 12. Building a Path from Root to Node

Alongside depth, applications often need a display path:

~~~text
Lan > Hoa > Dũng > Trang > Quỳnh
~~~

or an ID path:

~~~text
/1/3/6/8/12
~~~

Paths are useful for breadcrumbs, rendering trees in applications, detecting repeated paths, and branch-by-branch sorting. However, **string concatenation syntax** and **string types inside recursive CTEs** vary across DBMSs.

### 12.1. PostgreSQL: Concatenating Strings with ||

Example:

~~~sql
WITH RECURSIVE cay AS (
    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        0 AS do_sau,
        n.ho_ten::text AS duong_dan_ten
    FROM nhan_vien n
    WHERE n.quan_ly_id IS NULL

    UNION ALL

    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        c.do_sau + 1,
        c.duong_dan_ten || ' > ' || n.ho_ten
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT id, ho_ten, do_sau, duong_dan_ten
FROM cay
ORDER BY id;
~~~

The **::text** cast and **||** concatenation fit PostgreSQL. For Quỳnh:

~~~text
Lan > Hoa > Dũng > Trang > Quỳnh
~~~

Some other DBMSs also use `||`, whereas **SQL Server** typically uses **+** for string concatenation and **MySQL** typically uses **CONCAT**. Do not copy a PostgreSQL query verbatim onto those engines.

### 12.2. MySQL: Watch Column Type Width in the Anchor

A MySQL 8+ pattern:

~~~sql
WITH RECURSIVE cay AS (
    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        0 AS do_sau,
        CAST(n.ho_ten AS CHAR(1000)) AS duong_dan_ten
    FROM nhan_vien n
    WHERE n.quan_ly_id IS NULL

    UNION ALL

    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        c.do_sau + 1,
        CONCAT(c.duong_dan_ten, ' > ', n.ho_ten)
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT id, do_sau, duong_dan_ten
FROM cay;
~~~

**Why CAST?** In MySQL, recursive CTE result column types are determined by the **anchor**. If the anchor has only a short name, appending multiple names in the recursive part can **exceed the inferred width**, causing a "Data too long" error or SQL-mode-dependent truncation. Casting the anchor string to a sufficient width prevents an overly narrow type.

Still, **CHAR(1000) is not a safe bound for every tree**. Estimate maximum depth, name lengths, encoding, and type limits. If paths can become very long, redesign the representation instead of arbitrarily inflating column width.

### 12.3. SQL Server: Casting in Both the Anchor and Recursive Member

In SQL Server, recursive CTEs do not use the `RECURSIVE` keyword:

~~~sql
WITH cay AS (
    SELECT
        id,
        ho_ten,
        quan_ly_id,
        0 AS do_sau,
        CAST(ho_ten AS NVARCHAR(MAX)) AS duong_dan_ten
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        c.do_sau + 1,
        CAST(c.duong_dan_ten + N' > ' + n.ho_ten
             AS NVARCHAR(MAX))
    FROM nhan_vien n
    JOIN cay c
        ON n.quan_ly_id = c.id
)
SELECT id, do_sau, duong_dan_ten
FROM cay
OPTION (MAXRECURSION 100);
~~~

In SQL Server, **the types of corresponding columns in the anchor and recursive member must match per recursive CTE rules**, so cast appropriately in both parts when needed. **NVARCHAR(MAX)** keeps the path from being capped by the anchor name's length, though it carries memory overhead.

**OPTION (MAXRECURSION 100)** is a query hint capping execution depth; it does not detect cycles or replace data validation. SQL Server's default recursion limit is typically 100; changing it requires an explicit query hint. **MAXRECURSION 0** removes that hint cap, which is dangerous on cyclic data.

### 12.4. Name Paths vs. ID Paths

**Name** paths are human-readable, but:

- Names can be duplicated or change over time.
- Names containing delimiters like **/** or **>** complicate string parsing.
- Strings can grow long and hurt performance.

**ID** paths are more stable when IDs are immutable and unique. For **cycle detection**, always track **IDs** or identifying keys, never names.

## 13. Display Order: Breadth-First vs. Depth-First

Two common traversal orders for trees:

- **Breadth-first (BFS):** displays nodes level by level, shallower levels first.
- **Depth-first (DFS):** displays branch by branch, descending completely down one branch before moving to the next.

Example on Lan's tree:

~~~text
BFS by id:
Lan
Minh, Hoa
Bình, An, Dũng, Hà
Trang, Mai
Quỳnh

A DFS by child id order:
Lan
  Minh
    Bình
    An
  Hoa
    Dũng
      Trang
        Quỳnh
      Mai
    Hà
~~~

**A recursive CTE determines which nodes are related, not a guaranteed output order.** Never assume that because a DBMS uses a level-based working table, a `SELECT` without `ORDER BY` is guaranteed to return BFS order.

### 13.1. Approximating BFS Order

If you have `do_sau`, sorting by:

~~~sql
ORDER BY ma_goc, do_sau, id;
~~~

produces a **level-by-level order** within each tree, tie-broken by ID. This is level-grouped BFS presentation; nodes at the same depth are ordered by ID rather than necessarily reflecting sibling order under each parent.

### 13.2. Sorting by Branch Using a Path Key

To achieve a stable **DFS order**, you can build a **duong_sap_xep** string from padded node IDs at each level and `ORDER BY` that string.

Example path:

~~~text
/000001/000003/000006/000008/000012
~~~

When each ID segment is zero-padded to a fixed width, lexicographical ordering of the path matches tree order for non-negative IDs within that width.

Without zero-padding, lexicographical sorting places **10 before 2**, differing from numeric order. Choose an explicit segment encoding or use a DBMS-native array/ordering column.

### 13.3. PostgreSQL SEARCH DEPTH FIRST / BREADTH FIRST

PostgreSQL 14+ supports the **SEARCH** clause in recursive CTEs:

~~~sql
WITH RECURSIVE cay(id, ho_ten, quan_ly_id, do_sau) AS (
    SELECT
        id, ho_ten, quan_ly_id, 0
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT
        n.id, n.ho_ten, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SEARCH DEPTH FIRST BY id SET thu_tu
SELECT id, ho_ten, quan_ly_id, do_sau
FROM cay
ORDER BY thu_tu;
~~~

**SEARCH DEPTH FIRST ... SET thu_tu** generates a sort column for DFS; **SEARCH BREADTH FIRST** generates a level-based sort column. You must still write **ORDER BY thu_tu** to present results in that order. `SEARCH` does not force the DBMS to change its physical recursive execution algorithm to DFS/BFS; it primarily produces the requested ordering key.

Not all DBMSs support the standard SQL `SEARCH` syntax; many require building a path key manually.

## 14. Cycle Detection: A Particularly Dangerous Edge Case

A **valid tree** has no cycles. However, bad data can create:

~~~text
A (20) -> B (21) -> A (20)
~~~

where arrows indicate parent-to-child links or circular references. Example:

| id | quan_ly_id |
|---:|---:|
| 20 | 21 |
| 21 | 20 |

Starting recursion at 20 and following children produces:

~~~text
20 -> 21 -> 20 -> 21 -> 20 -> ...
~~~

With **UNION ALL** and an incrementing depth column, every round creates new rows, so it never terminates on its own. The DBMS may eventually abort due to a recursion limit, resource error, or timeout; do not rely on operational limits as a business solution.

### 14.1. Cycles Might Not Be Reached from Roots

In a model where each node has **one parent_id**, a closed cycle typically **cannot be reached downward from any root with `parent_id NULL`**. Therefore, using:

~~~sql
WHERE quan_ly_id IS NULL
~~~

as the anchor can **completely miss cyclic components**. A query anchored at valid roots finishing cleanly does not prove the entire table is cycle-free.

To audit data quality, add queries to detect **nodes unreachable from any root** or trace ancestor chains from target nodes with cycle protection.

### 14.2. Level Limits Are an Additional Safety Net

In the recursive member:

~~~sql
WHERE c.do_sau < 100
~~~

stops generating rows past level 100, yet **cannot tell** whether the SQL stopped because it reached leaves or because it just truncated a cycle or a legitimately deep tree. A safe query should combine:

1. **A policy-based level limit** to protect resources.
2. **Visited-node detection along the path** to stop or flag cycles.
3. **An error-reporting mechanism** if cycles or disconnected components exist.

### 14.3. PostgreSQL: Tracking an Array of Visited IDs

Example traversing from an arbitrary node where bad data may exist:

~~~sql
WITH RECURSIVE duyet AS (
    SELECT
        n.id,
        n.quan_ly_id,
        0 AS do_sau,
        ARRAY[n.id] AS da_tham
    FROM nhan_vien n
    WHERE n.id = 20

    UNION ALL

    SELECT
        n.id,
        n.quan_ly_id,
        d.do_sau + 1,
        d.da_tham || n.id
    FROM nhan_vien n
    JOIN duyet d
        ON n.quan_ly_id = d.id
    WHERE NOT (n.id = ANY(d.da_tham))
      AND d.do_sau < 100
)
SELECT id, quan_ly_id, do_sau, da_tham
FROM duyet;
~~~

**ARRAY[n.id]** stores the IDs along the path. Before adding `n`, the condition:

~~~sql
NOT (n.id = ANY(d.da_tham))
~~~

checks that ID `n` **has not yet appeared on that exact path**.

In `20 → 21 → 20`, the query adds 20, then 21; when considering adding 20 a second time, the condition is no longer TRUE, so no looping row is created.

This uses PostgreSQL array syntax and is **not portable** to SQL Server, MySQL, or SQLite. The array **da_tham** tracks the ordered path, not a global visited set across all branches; in a general graph, a node can still appear on two separate paths depending on the data.

### 14.4. PostgreSQL CYCLE

PostgreSQL 14+ supports the standard-aligned **CYCLE** clause for recursive CTEs:

~~~sql
WITH RECURSIVE duyet(id, quan_ly_id, do_sau) AS (
    SELECT id, quan_ly_id, 0
    FROM nhan_vien
    WHERE id = 20

    UNION ALL

    SELECT
        n.id,
        n.quan_ly_id,
        d.do_sau + 1
    FROM nhan_vien n
    JOIN duyet d ON n.quan_ly_id = d.id
)
CYCLE id SET la_chu_trinh USING duong_id
SELECT id, quan_ly_id, do_sau, la_chu_trinh, duong_id
FROM duyet;
~~~

**CYCLE id** tracks repeated IDs along the path. The DBMS creates a cycle status column and a path column. Here, a looping row is flagged as a cycle and expansion stops on that branch. When you need to distinguish **detecting an error** from **silently ignoring it**, inspect `la_chu_trinh` rather than quietly filtering out flagged rows.

`CYCLE`/`SEARCH` may be unavailable in other DBMSs or older versions. Also, the query above assumes nodes 20 and 21 exist in the table; they **are not part of the clean dataset** from section 2.

### 14.5. Using Delimited Path Strings When Arrays Are Unavailable

In DBMSs without PostgreSQL-style arrays, you can build a delimiter-wrapped ID path:

~~~text
,1,3,6,8,
~~~

To check whether node 12 is already in the path, search for the substring:

~~~text
,12,
~~~

**Never** search for bare `'12'` in an un-delimited string, because ID 2 can accidentally match inside 12.

Conceptual example in MySQL:

~~~sql
WITH RECURSIVE duyet AS (
    SELECT
        n.id,
        n.quan_ly_id,
        0 AS do_sau,
        CAST(CONCAT(',', n.id, ',') AS CHAR(2000)) AS duong_id
    FROM nhan_vien n
    WHERE n.id = 20

    UNION ALL

    SELECT
        n.id,
        n.quan_ly_id,
        d.do_sau + 1,
        CONCAT(d.duong_id, n.id, ',')
    FROM nhan_vien n
    JOIN duyet d
        ON n.quan_ly_id = d.id
    WHERE LOCATE(CONCAT(',', n.id, ','), d.duong_id) = 0
      AND d.do_sau < 100
)
SELECT * FROM duyet;
~~~

The **LOCATE** check ensures the ID token is not already in the path. This pattern is intended for **integer IDs** that contain no commas; if keys are strings that might contain delimiters, escape or encode them properly. Path width and depth limits must be sized accordingly. For large datasets, dedicated cycle validation or application-level integrity enforcement may be more suitable.

### 14.6. Why Replacing UNION ALL with UNION Is Not Enough

One attempt is changing:

~~~sql
UNION ALL
~~~

to:

~~~sql
UNION
~~~

**UNION** removes duplicate rows **across all columns of the CTE**, which can stop repetition in queries where newly generated rows are identical to prior ones. However, if the CTE has:

~~~text
(id, do_sau)
(20, 0)
(21, 1)
(20, 2)
(21, 3)
...
~~~

every `(id, do_sau)` pair is unique. `UNION` fails to eliminate later appearances of the same ID because **do_sau changed**. Adding a path column makes every round even more distinct.

**Conclusion:** `UNION` is not a reliable cycle-detection mechanism for depth-computing queries. Track visited **IDs or keys** along the path instead.

## 15. Orphan Data: parent_id Pointing to a Nonexistent Parent

Consider a bad record in a staging table:

| id | ho_ten | quan_ly_id |
|---:|---|---:|
| 30 | Employee with unknown manager | 999 |

If ID 999 does not exist, node 30 is an **orphan**. It is not a root according to `quan_ly_id IS NULL`, yet no root can reach it.

### 15.1. Finding Rows Missing a Parent Record

~~~sql
SELECT
    n.id,
    n.ho_ten,
    n.quan_ly_id
FROM nhan_vien n
LEFT JOIN nhan_vien cha
    ON cha.id = n.quan_ly_id
WHERE n.quan_ly_id IS NOT NULL
  AND cha.id IS NULL;
~~~

On the clean dataset, this returns **zero rows**. If you insert row `id = 30, quan_ly_id = 999` into a table without an enforced FOREIGN KEY, this query returns ID 30.

**Distinguish:**

- **quan_ly_id IS NULL**: root node by convention.
- **quan_ly_id = 999** with no matching parent: orphan.
- **has a parent, but parent chain forms a loop**: cycle.

These three cases require different handling. Never automatically treat every orphan as a root unless business logic permits it.

### 15.2. Checking for Nodes Unreachable from Any Root

You can find IDs not reached by a recursive CTE starting from all roots:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, quan_ly_id
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT n.id, n.ho_ten, n.quan_ly_id
FROM nhan_vien n
WHERE NOT EXISTS (
    SELECT 1
    FROM cay c
    WHERE c.id = n.id
);
~~~

In an **adjacency list table with unique IDs**, rows unreachable from roots can include orphans, descendants of orphans, or cyclic components. **This query detects unreachability from roots; it does not diagnose the cause.** To find the exact reason, inspect ancestor chains or constraints.

If the data were a multi-path graph with cycles, an unprotected recursive query would be unsafe; in our single-parent-per-node adjacency list example, closed cycles have no downward path from roots and are not entered from root anchors, though that observation does not generalize to arbitrary graphs.

### 15.3. FOREIGN KEY Alone Does Not Guarantee Cycle Freedom

A self-referencing FOREIGN KEY verifies that the parent exists (for non-NULL keys when enforced), but **does not prevent all cycles**. Two employees can point to each other through permitted updates or pre-existing data from migrations or deferred checks.

**CHECK (id <> quan_ly_id)** prevents a node from being its own direct parent, but **does not prevent longer loops** such as `20 → 21 → 20`.

To guarantee the structure remains a true tree, the system may need cycle-checking logic inside parent-update transactions, organizational rules, and appropriate concurrency controls.

## 16. Multiple Roots, Zero Roots, and Representing a Forest

If multiple rows have **quan_ly_id IS NULL**, the recursive CTE anchors multiple rows. Each root starts its own tree, and **ma_goc** distinguishes them.

### 16.1. Traversing Only One Specific Root

~~~sql
WITH RECURSIVE cay AS (
    SELECT
        id,
        ho_ten,
        quan_ly_id,
        0 AS do_sau
    FROM nhan_vien
    WHERE id = 1

    UNION ALL

    SELECT
        n.id,
        n.ho_ten,
        n.quan_ly_id,
        c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT id, ho_ten, do_sau
FROM cay;
~~~

The result contains only Lan and nodes under **Lan (1)**, excluding Linh and Tâm.

### 16.2. Zero Roots

If every `quan_ly_id` is non-NULL, the anchor `WHERE quan_ly_id IS NULL` is empty. The CTE returns zero rows, even if the table holds many employees.

Possible causes:

- The data consists solely of cyclic components.
- Every node points to a nonexistent parent (without FOREIGN KEY enforcement).
- The model uses a non-NULL **sentinel value** to denote roots.
- The anchor filter does not match the data model.

Never interpret an empty result as proof that the table has no data.

### 16.3. Can You Use a Virtual Root Node?

Some systems add a virtual **ROOT** node to merge trees into one big tree; every former root's depth then increases by 1 if counted from the virtual ROOT. This representation can be convenient, but **it changes the depth convention**. If reports expect real roots to have depth 0, do not add a virtual root without adjusting depth.

## 17. Counting Descendants of a Node

Suppose you need to know how many total subordinates **Hoa (3)** has across all levels.

Use a subtree CTE starting from Hoa:

~~~sql
WITH RECURSIVE cay_con AS (
    SELECT id, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE id = 3

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay_con c ON n.quan_ly_id = c.id
)
SELECT
    COUNT(*) - 1 AS so_hau_due
FROM cay_con;
~~~

The result is **5**: Dũng (6), Hà (7), Trang (8), Mai (9), Quỳnh (12). We subtract 1 because the CTE includes Hoa (the anchor).

If the starting node does not exist, `COUNT(*) = 0` and **COUNT(*) − 1 = −1**, making "-1 descendants" nonsensical. Therefore, this formula is only valid when you are certain **the anchor produces exactly one row**. For arbitrary inputs, filter out the anchor:

~~~sql
SELECT COUNT(*) AS so_hau_due
FROM cay_con
WHERE do_sau > 0;
~~~

This returns 0 even when the starting node is missing; if you need to distinguish "does not exist" from "has no children", check anchor existence separately.

### 17.1. Counting Descendants for Every Node

One conceptual approach starts from **every employee** as a subtree root, carrying **ma_diem_bat_dau**:

~~~sql
WITH RECURSIVE quan_he AS (
    SELECT
        id AS ma_diem_bat_dau,
        id AS ma_hau_due,
        0 AS khoang_cach
    FROM nhan_vien

    UNION ALL

    SELECT
        q.ma_diem_bat_dau,
        n.id AS ma_hau_due,
        q.khoang_cach + 1
    FROM quan_he q
    JOIN nhan_vien n
        ON n.quan_ly_id = q.ma_hau_due
)
SELECT
    ma_diem_bat_dau AS id,
    COUNT(*) - 1 AS so_hau_due,
    MAX(khoang_cach) AS chieu_cao
FROM quan_he
GROUP BY ma_diem_bat_dau
ORDER BY id;
~~~

In a **valid forest**, each ancestor–descendant pair appears exactly once. This query computes:

- **so_hau_due**: total descendants of each node, excluding itself.
- **chieu_cao**: maximum distance from the node to its farthest descendant.

Example:

| id | so_hau_due | chieu_cao |
|---:|---:|---:|
| 1 | 9 | 4 |
| 2 | 2 | 1 |
| 3 | 5 | 3 |
| 6 | 3 | 2 |
| 8 | 1 | 1 |
| 12 | 0 | 0 |
| 10 | 1 | 1 |

**Cost:** starting from **every node** generates roughly the total number of ancestor–descendant pairs, far larger than the node count. For a deep chain of N nodes resembling a linked list, intermediate rows approach **N(N+1)/2**. Do not run this pattern on very large tables without evaluating performance and cycle safety.

## 18. SQL Dialects and How to Write Recursive CTEs

The conceptual structure is the same, but not every DBMS writes **WITH RECURSIVE**.

### 18.1. PostgreSQL

PostgreSQL supports **WITH RECURSIVE**:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT *
FROM cay;
~~~

For cycles and ordering, PostgreSQL 14+ supports **SEARCH**/**CYCLE**; earlier versions require managing ID arrays and paths manually.

### 18.2. MySQL 8+

MySQL 8.0 supports recursive CTEs with **WITH RECURSIVE**:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT *
FROM cay;
~~~

Notes:

- Recursive CTE column types are inferred from the **anchor**; for string paths, `CAST` wide enough in the anchor.
- MySQL provides server variables limiting recursive CTE iterations (such as **cte_max_recursion_depth**).
- Some constructs inside the recursive member are more restricted than in regular `SELECT`s; check version-specific documentation when combining aggregates, `DISTINCT`, or subqueries.

### 18.3. SQL Server

SQL Server writes **WITH cay AS** instead of `WITH RECURSIVE`:

~~~sql
WITH cay AS (
    SELECT id, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT id, quan_ly_id, do_sau
FROM cay
OPTION (MAXRECURSION 100);
~~~

If the statement follows another SQL statement in the same batch, use **;WITH** or terminate the preceding statement with a semicolon to avoid a syntax error.

SQL Server has a default recursion cap and provides the **MAXRECURSION** hint on the outer `SELECT`. This limit guards against excessively deep loops, not cycle detection.

### 18.4. SQLite

SQLite supports **WITH RECURSIVE**:

~~~sql
WITH RECURSIVE cay(id, quan_ly_id, do_sau) AS (
    SELECT id, quan_ly_id, 0
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT *
FROM cay;
~~~

SQLite has specific capabilities for controlling processing order using `ORDER BY` inside the recursive member, which should not be confused with **final output ORDER BY** across DBMSs. For portable queries, keep termination/cycle conditions clear and sort the final result explicitly.

### 18.5. Oracle Database: Recursive Subquery Factoring

Common Oracle Database versions like 19c use **WITH ten_cte (...) AS (...)**, **without the RECURSIVE keyword** used in PostgreSQL/MySQL.

~~~sql
WITH cay (id, quan_ly_id, do_sau, ma_goc) AS (
    SELECT
        id,
        quan_ly_id,
        0 AS do_sau,
        id AS ma_goc
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT
        n.id,
        n.quan_ly_id,
        c.do_sau + 1,
        c.ma_goc
    FROM nhan_vien n
    JOIN cay c
        ON n.quan_ly_id = c.id
)
SELECT id, quan_ly_id, do_sau, ma_goc
FROM cay
ORDER BY ma_goc, do_sau, id;
~~~

In Oracle, the column alias list after the CTE name plays an important role in recursive subquery factoring. Rules on `SELECT` ordering, data types, and recursive member restrictions must also be followed. Oracle also provides its own hierarchical feature, **CONNECT BY**, shown below.

### 18.6. Quick Comparison Table

| DBMS | CTE header | Points to watch |
|---|---|---|
| PostgreSQL | WITH RECURSIVE | ID arrays; SEARCH/CYCLE in supported versions |
| MySQL 8+ | WITH RECURSIVE | Types inferred from anchor; server recursion cap |
| SQL Server | WITH ten_cte AS | No RECURSIVE keyword; MAXRECURSION |
| SQLite | WITH RECURSIVE | Recursive CTE syntax; flexible typing |
| Oracle Database | WITH ten_cte(col,...) AS | Recursive subquery factoring; separate CONNECT BY |

Do not port syntax merely by changing the DBMS name in documentation. Data type constraints and expression restrictions inside the recursive member can require different SQL for the same idea.

## 19. Oracle CONNECT BY: An Alternative Way to Traverse Hierarchies

Oracle Database supports **hierarchical query** syntax with **START WITH ... CONNECT BY**:

~~~sql
SELECT
    id,
    ho_ten,
    quan_ly_id,
    LEVEL - 1 AS do_sau,
    CONNECT_BY_ROOT id AS ma_goc,
    SYS_CONNECT_BY_PATH(ho_ten, ' > ') AS duong_dan
FROM nhan_vien
START WITH quan_ly_id IS NULL
CONNECT BY NOCYCLE PRIOR id = quan_ly_id;
~~~

Explanation:

- **START WITH quan_ly_id IS NULL**: selects starting nodes.
- **CONNECT BY PRIOR id = quan_ly_id**: finds child nodes whose parent equals the current parent node's ID.
- **LEVEL**: in Oracle, the root has `LEVEL = 1`, so **LEVEL − 1** gives zero-based root depth.
- **CONNECT_BY_ROOT id**: retrieves the root ID of the path.
- **SYS_CONNECT_BY_PATH**: constructs a path string from the name column.
- **NOCYCLE**: lets the query process cyclic data without throwing a standard cycle error; you can also inspect **CONNECT_BY_ISCYCLE** depending on the query.

`CONNECT BY` syntax is **not universal standard SQL**; it fits systems running on Oracle that leverage its native hierarchical features.

### 19.1. Finding Hoa's Children with CONNECT BY

~~~sql
SELECT
    id,
    ho_ten,
    LEVEL - 1 AS do_sau_tuong_doi
FROM nhan_vien
START WITH id = 3
CONNECT BY NOCYCLE PRIOR id = quan_ly_id;
~~~

The result includes Hoa at depth 0 followed by descendants 6, 7, 8, 9, and 12 at their relative levels. When sibling order matters, Oracle supports **ORDER SIBLINGS BY** inside hierarchical queries.

### 19.2. Do Not Reverse the PRIOR Side

~~~sql
CONNECT BY PRIOR id = quan_ly_id
~~~

and:

~~~sql
CONNECT BY PRIOR quan_ly_id = id
~~~

traverse in opposite relationship directions. When walking from root to children, the `PRIOR` side must represent the **parent node's ID**, and the other side the **candidate child's manager ID**.

## 20. Consistency Rules for Anchor and Recursive Members

In a recursive CTE, the two `SELECT` statements joined by `UNION ALL` must return:

- **The same number of columns**.
- Columns in **the same order**.
- Compatible data types meeting DBMS requirements.
- Values with the same meaning at every position.

Correct example:

~~~sql
-- Anchor:
SELECT id, quan_ly_id, 0 AS do_sau

UNION ALL

-- Recursive member:
SELECT n.id, n.quan_ly_id, c.do_sau + 1
~~~

Semantically wrong example:

~~~sql
-- Anchor puts (id, quan_ly_id, do_sau).
SELECT id, quan_ly_id, 0

UNION ALL

-- Recursive member swaps column order.
SELECT n.quan_ly_id, n.id, c.do_sau + 1
~~~

If `id` and `quan_ly_id` are both `INTEGER`, the DBMS may not raise a type error, yet **id** in the CTE gets populated with `quan_ly_id`, breaking the recursion.

### 20.1. Do Not Overwrite Node Identity in the Recursive Member

In a tree traversal query, the CTE's **id** must represent the ID of the **node currently under consideration** at each step, so the next step finds children via:

~~~sql
n.quan_ly_id = c.id
~~~

If you accidentally keep the root ID in the `id` column, the recursive member will keep matching the root's children or stop wrongly. Keep columns separate:

- **id**: current node.
- **ma_goc**: root of the path.
- **do_sau**: edges from anchor.
- **duong_dan**: list/string of traversed nodes.

## 21. Why Use UNION ALL Instead of UNION?

In a properly formed tree, there is **a single unique path** from a root to each node. Thus, the recursive member does not need path deduplication; **UNION ALL** reflects the natural semantics.

**UNION** triggers duplicate elimination across CTE rows, increasing cost and potentially masking duplicate data issues. More importantly, as noted in the cycle section, `UNION` **is not guaranteed to stop loops** when `depth` or `path` changes.

Use `UNION` only when **full-row deduplication** is an intentional part of the algorithm and termination has been verified. Never use it as a substitute for **ID-based cycle checking**.

### 21.1. When Multiple Paths Lead to the Same Node

If the data is not a single-parent tree but a **directed graph** or DAG (where a node can have multiple parents), a node can appear multiple times when traversing from a root because multiple paths reach it.

Example:

~~~text
A -> B -> D
 \-> C -> D
~~~

D has two paths from A. With a recursive CTE carrying **do_sau** or a path, D appears twice, once per path. This is correct if the requirement is to **enumerate paths**.

If the requirement is a **unique list of reachable nodes**, deduplicate **by ID** after defining the depth policy (shortest, longest, or arbitrary path). You cannot simply run `SELECT DISTINCT id, do_sau` and expect one row for D if two paths have different depths.

## 22. Trees, DAGs, and Cyclic Graphs Are Not the Same Problem

| Model | Parent relationship | Has cycles? | Is depth unique? |
|---|---|---|---|
| **Tree** | Each non-root node has one parent | No | Yes, from a given root |
| **Forest** | Multiple separate trees | No | Yes, within each tree |
| **DAG** | A node can have multiple parents | No | Multiple path lengths possible |
| **General directed graph** | Multiple parents possible | Possible | Requires rules and cycle protection |

Example where D has two paths from A:

~~~text
A -> B -> D       length 2 edges
A -> C -> E -> D  length 3 edges
~~~

If asked for **"the depth of D"** in a DAG, at least two definitions exist:

- **Shortest distance** from A to D: 2.
- **Longest distance** from A to D: 3.

In a tree, both values coincide because there is only one path. When modeling nodes with multiple parents, define what depth means before applying `MAX`/`MIN`. Do not call an arbitrary path's length "the unique depth" if the data is actually a DAG.

## 23. Recursive Queries Can Multiply Rows Due to Duplicate Keys

In our standard example, **id** is a `PRIMARY KEY`, so each ID has only one row. However, an unvalidated staging table might contain:

~~~text
id | quan_ly_id
---+-----------
1  | NULL
2  | 1
2  | 1
3  | 2
~~~

When finding children of 1, the query finds **two rows for id=2**. At the next level, each row 2 finds `id=3`, causing **id=3 to appear twice** even though the table has only one row for `id=3`.

Across multiple levels, duplicate paths multiply exponentially, causing:

- **COUNT(*)** in the CTE to exceed the actual number of employees.
- Depth results containing multiple rows for the same ID.
- Unnecessary computational cost.
- Incorrect cycle detection if relying on non-unique attributes.

**Root fix:** enforce **unique IDs** on the source table via `PRIMARY KEY`/`UNIQUE`, and validate staging tables before traversing.

Query to check duplicate IDs:

~~~sql
SELECT id, COUNT(*) AS so_lan
FROM nhan_vien_nhap
GROUP BY id
HAVING COUNT(*) > 1;
~~~

**Note:** in the standard `nhan_vien` table with a `PRIMARY KEY`, duplicate IDs cannot be stored while the constraint is enforced. This example applies to unvalidated import tables.

## 24. Checking Structural Quality Before Computing Depth

To traverse a valid forest, you need:

1. **Unique IDs**.
2. **NULL Parent IDs** strictly for roots, or valid references to existing IDs.
3. No self-parenting nodes, unless allowed by the model.
4. No cycles longer than one edge.
5. Each child node having at most one parent per the schema.
6. Roots/trees conforming to business policies.
7. Appropriate depth bounds if the system enforces a maximum.

### 24.1. Self-Parenting Nodes

~~~sql
SELECT id, ho_ten
FROM nhan_vien
WHERE quan_ly_id = id;
~~~

If `id = 20` and `quan_ly_id = 20`, recursion from ID 20 immediately loops back to 20. A simple `CHECK` constraint prevents the one-edge self-loop:

~~~sql
CONSTRAINT ck_khong_tu_quan_ly
CHECK (quan_ly_id IS NULL OR quan_ly_id <> id)
~~~

However, this `CHECK` **does not prevent multi-node cycles**. `CHECK` support and enforcement behavior should also be verified for your DBMS version.

### 24.2. Nonexistent Parent IDs

~~~sql
SELECT n.id, n.quan_ly_id
FROM nhan_vien n
WHERE n.quan_ly_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM nhan_vien cha
      WHERE cha.id = n.quan_ly_id
  );
~~~

This query reveals orphans. When a `FOREIGN KEY` is enforced, this case normally cannot happen; it remains valuable when checking staging or migrated data.

### 24.3. Nodes Unreachable from Roots

Run the root-anchored CTE from section 15.2 and take **nhan_vien EXCEPT traversed IDs** (or `NOT EXISTS`). Unreachability from roots can stem from orphans, descendants of orphans, or cyclic components. Investigate further rather than blindly "fixing" them by setting all `parent_id`s to NULL.

### 24.4. Depth Exceeding Policy

Suppose a company permits at most 6 tiers:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, quan_ly_id, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
    WHERE c.do_sau < 100
)
SELECT id, do_sau
FROM cay
WHERE do_sau > 6;
~~~

The technical limit of 100 protects resources in this example, but this report **does not verify** whether nodes deeper than 100 exist. A complete integrity check must verify whether cycles exist and ensure the entire tree was covered, rather than capping at 100 and concluding "no excessively deep nodes exist."

## 25. Reparenting: Descendant Depths and Paths Change

Suppose **Dũng (6)** is moved from manager Hoa (3) to Minh (2):

~~~text
Before:
Lan -> Hoa -> Dũng -> Trang -> Quỳnh

After:
Lan -> Minh -> Dũng -> Trang -> Quỳnh
~~~

In this case, **depth from Lan is unchanged** because Minh and Hoa are both at depth 1. However, if Dũng moves directly under Lan:

~~~text
Lan -> Dũng -> Trang -> Quỳnh
~~~

then the depth of Dũng and all descendants decreases by 1, and their paths change.

### 25.1. Do Not Update Only One Row When Derived Data Exists

In a pure adjacency list, you typically update only **quan_ly_id** on the moved node. The recursive CTE recomputes depth and path from current data.

If the system also persists precomputed **depth/path/closure tables**, changing a parent may require updating **all descendants** or recomputing closure rows so derived data never goes stale.

### 25.2. Preventing Reparenting That Creates a Cycle

Invalid example: setting **Lan's (1) `quan_ly_id = 12`**, making Lan a child of Quỳnh when Quỳnh is already a descendant of Lan. That creates a cycle:

~~~text
Lan -> Hoa -> Dũng -> Trang -> Quỳnh -> Lan
~~~

A `FOREIGN KEY` will still accept ID 12 because employee 12 exists. Therefore, before moving node X under new parent Y, verify that **Y is not X and is not in X's subtree**.

One approach:

1. Traverse all descendants of X with cycle protection.
2. If Y is in that set or `Y = X`, reject the operation.
3. Perform the check and update under a transaction/locking strategy that remains safe under concurrent requests.

Doing a `SELECT` check followed by an `UPDATE` in two unsynchronized operations is vulnerable to race conditions. Locking, triggers, or transactional serialization must match your DBMS and consistency requirements.

## 26. Performance of Recursive Queries

Recursive CTEs are expressive, but performance depends on tree size, depth, and how children are located at each step.

### 26.1. Index on parent_id

To find children:

~~~sql
ON n.quan_ly_id = c.id
~~~

the DBMS must look up rows whose **quan_ly_id** matches the parent node's ID. An index is usually beneficial:

~~~sql
CREATE INDEX idx_nhan_vien_quan_ly_id
ON nhan_vien (quan_ly_id);
~~~

The primary key **id** is typically backed by an index automatically, whereas you should never assume a `FOREIGN KEY` automatically creates an index on **quan_ly_id** across all engines.

### 26.2. Distinguishing Tree Width from Tree Depth

- **Wide tree:** many direct children, potentially generating thousands or millions of rows within just a few levels.
- **Deep tree:** long parent–child chains, many recursive CTE iterations, and potentially very long paths.
- **Multi-root forest:** anchor returns many rows; each tree expands independently in semantics.

A query with a small max depth can still generate **huge numbers of rows** if the tree is wide. A depth cap does not cap total row count.

### 26.3. Avoid Carrying Oversized Columns Across Every Iteration

The recursive member repeats many times. If every CTE row carries long text, large JSON blobs, or all employee columns, memory and temp-space usage can spike.

A more efficient pattern often carries only:

~~~text
id, quan_ly_id, ma_goc, do_sau
~~~

and joins back to `nhan_vien` to fetch `ho_ten` and display columns in the final query.

Example:

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, quan_ly_id, id AS ma_goc, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.ma_goc, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT
    c.id,
    n.ho_ten,
    c.ma_goc,
    c.do_sau
FROM cay c
JOIN nhan_vien n ON n.id = c.id;
~~~

This helps particularly on large trees; however, it is not a mandatory rule, so benchmark on real data.

### 26.4. Counting All Ancestor–Descendant Pairs Can Be Expensive

Starting from **every node** (section 17.1) can produce **O(N²)** intermediate rows on a chain of N nodes. If ancestor/descendant lookups are extremely frequent in a massive system, consider dedicated structures like a **closure table**, **materialized path**, or graph engine instead of recomputing all paths repeatedly.

### 26.5. Execution Plans and Statistics

Use your DBMS's tools:

- PostgreSQL: `EXPLAIN`/`EXPLAIN ANALYZE`.
- MySQL: `EXPLAIN` and version-appropriate profiling tools.
- SQL Server: actual execution plan.
- Oracle: `DBMS_XPLAN` or equivalent plan tools.
- SQLite: `EXPLAIN QUERY PLAN`.

Never claim recursive CTEs are universally faster or slower than alternative tree representations. Evaluate based on **node count, depth, reparenting frequency, query workload, and indexes**.

## 27. Alternative Tree Storage Models

### 27.1. Adjacency List

Stores:

~~~text
id | parent_id
~~~

Pros:

- Simple and intuitive.
- Easy to update a single parent relationship.
- Fits naturally with a self-referencing `FOREIGN KEY`.

Cons:

- Fetching all ancestors/descendants requires a recursive query.
- Repeatedly recomputing paths/depths can be costly.
- Requires cycle checks on reparenting.

### 27.2. Materialized Path

Each node stores a path string, for example:

~~~text
/1/3/6/8/
~~~

Fetching descendants can use prefix matching, but requires careful encoding/escaping, indexing, and multi-row updates when moving a branch. Never use person names as path keys if names can change or collide.

### 27.3. Closure Table

Stores **(ancestor_id, descendant_id, distance)** pairs:

| ancestor_id | descendant_id | distance |
|---:|---:|---:|
| 1 | 1 | 0 |
| 1 | 3 | 1 |
| 1 | 6 | 2 |
| 1 | 8 | 3 |
| 1 | 12 | 4 |
| 3 | 12 | 3 |

Retrieving all descendants or relative depths uses simple `JOIN`s and filters on the closure table. Moving a node requires maintaining many pair rows, making writes more complex than an adjacency list.

### 27.4. Nested Sets

Stores **left/right bounds** for each node; fetching subtrees uses range queries, while structural updates can be expensive. Best suited to rarely changing, read-heavy trees.

### 27.5. Choosing a Model by Use Case

| Need | Recommendation |
|---|---|
| Moderate hierarchy size, frequent reparenting | Adjacency list + recursive CTE |
| Heavy ancestor/descendant reads | Consider closure table / materialized path |
| Only direct children needed | Adjacency list + simple JOIN/WHERE |
| Deep tree, frequent path reports | Consider caching or synchronized materialized path |
| Multi-parent / multi-edge-type graph | Explicit graph / edge-table model |

Do not switch storage models just because a recursive CTE looks verbose. Assess business requirements, query frequency, and update costs first.

## 28. Using Recursive CTEs in Java/JDBC

Suppose an application needs to display employees under **a selected manager**. Always **parameterize the ID** rather than concatenating it directly into SQL.

Example for DBMSs supporting **WITH RECURSIVE**:

~~~java
String sql = """
    WITH RECURSIVE cay_con AS (
        SELECT
            id,
            ho_ten,
            quan_ly_id,
            0 AS do_sau
        FROM nhan_vien
        WHERE id = ?

        UNION ALL

        SELECT
            n.id,
            n.ho_ten,
            n.quan_ly_id,
            c.do_sau + 1
        FROM nhan_vien n
        JOIN cay_con c ON n.quan_ly_id = c.id
        WHERE c.do_sau < ?
    )
    SELECT id, ho_ten, do_sau
    FROM cay_con
    WHERE do_sau > 0
    ORDER BY do_sau, id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, 3);    // manager Hoa
    ps.setInt(2, 20);   // technical level limit

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            int id = rs.getInt("id");
            String ten = rs.getString("ho_ten");
            int doSau = rs.getInt("do_sau");
            System.out.println(id + " | " + ten + " | " + doSau);
        }
    }
}
~~~

The result for Hoa is subordinates **6, 7, 8, 9, 12** with their corresponding relative depths.

**PreparedStatement** binds parameters with proper types and prevents SQL concatenation from user input. However:

- A **level-limit parameter** does not replace **cycle detection**.
- To include the selected manager as well, remove **WHERE do_sau > 0**.
- On SQL Server or Oracle, adjust the CTE syntax—do not use the `RECURSIVE` keyword verbatim.
- If the manager ID does not exist, the result will be empty; the application may need to report "not found" instead of "no subordinates".
- For very large trees, bound the row count or paginate/expand level by level instead of loading everything into the UI at once.

## 29. Common Mistakes

| Mistake | Why it happens | How to fix |
|---|---|---|
| Reversed JOIN direction | Walking up to parent instead of down to child | Walk down: `n.parent_id = c.id` |
| Wrong anchor | Selecting every node instead of roots or target node | Specify the exact starting point |
| Root depth = 1 while report assumes 0 | Off by one level | Standardize depth/level convention |
| Using only one or two JOINs | Misses deeper tree levels | Use a recursive CTE |
| Limiting depth in outer SELECT expecting recursion to stop | CTE may still expand deeply | Place limit inside recursive member |
| Assuming outer LIMIT or ORDER BY stops loops | May still loop or consume resources | Track visited IDs, add technical cap |
| Changing UNION ALL to UNION to stop cycles | Changing depth/path keeps rows distinct | Check cycles by key along each path |
| Using names to detect cycles | Names can collide or change | Track unique IDs or keys |
| Building MySQL string paths from a narrow type | Concatenated path exceeds anchor width | `CAST` wide enough, cap length |
| Assuming ORDER BY depth gives DFS order | Depth sorts by level | Build a path key or use `SEARCH` |
| Assuming recursive CTE returns execution order | SQL guarantees no order without `ORDER BY` | Add explicit final sorting |
| Ignoring multiple roots | Treating a forest as a single tree | Carry `ma_goc`, group by root |
| Starting only from roots and assuming clean data | Orphans/cycles may be skipped | Check unreachable nodes |
| Assuming FOREIGN KEY prevents all cycles | FK checks parent existence, not multi-node loops | Validate reparenting and prevent loops |
| Computing `COUNT(*) - 1` when anchor is empty | Can return `-1` | Filter `do_sau > 0`, check existence |
| Confusing global depth with distance from anchor | Same node has two different numbers | Name `do_sau_tuong_doi`/`khoang_cach` clearly |
| Confusing height with depth | Two distinct metrics | Clarify root-down vs. leaf-up |
| Grouping by name instead of ID | Distinct nodes with same name get merged | Group by unique identifier |
| Missing index on `parent_id` | Each iteration's child lookup can be costly | Consider indexing `parent_id` |
| Duplicate source rows / keys | Multiplies rows and inflates `COUNT` | Enforce uniqueness, verify grain |
| Carrying large columns through every iteration | Increases memory/I/O overhead | Carry only ID, parent, root, depth |
| Querying all ancestor–descendant pairs on large trees | Can generate `O(N²)` rows | Consider closure table/caching |
| Reparenting without checking descendants | Introduces a cycle | Verify Y is not in X's subtree |
| Using `WITH RECURSIVE` on SQL Server/Oracle | Syntax error | Use dialect-appropriate `WITH` CTE |
| SQL Server hitting `MAXRECURSION` | Deep tree or cyclic data | Validate data, set appropriate limit |
| Assuming depth-N cutoff proves no deeper nodes exist | Results were truncated | Track truncation status / verify fully |

## 30. Practice Exercises

Exercises use the **nhan_vien** dataset from section 2 unless stated otherwise. Sample answers primarily use **WITH RECURSIVE**; adapt syntax for SQL Server or Oracle per the dialect section.

### Exercise 1 — Identifying Roots

In the sample table, which employees are roots of the trees? Write SQL to find them.

<details>
<summary>Suggested answer</summary>

**Lan (1)** and **Linh (10)**.

~~~sql
SELECT id, ho_ten
FROM nhan_vien
WHERE quan_ly_id IS NULL;
~~~

</details>

### Exercise 2 — Direct Children vs. Descendants

Who are Hoa's (3) **direct children**, and who are **all of Hoa's descendants**?

<details>
<summary>Suggested answer</summary>

Direct children: **Dũng (6), Hà (7)**.

All descendants: **Dũng (6), Hà (7), Trang (8), Mai (9), Quỳnh (12)**.

Getting direct children only needs `WHERE quan_ly_id = 3`. Getting all descendants requires a recursive CTE or a precomputed ancestor–descendant model.

</details>

### Exercise 3 — Depth of a Node

Assuming the root has depth = 0, compute the depth from Lan for Minh, Dũng, Trang, and Quỳnh.

<details>
<summary>Suggested answer</summary>

- Minh (2): **1**.
- Dũng (6): **2**.
- Trang (8): **3**.
- Quỳnh (12): **4**.

Count the number of edges on the path from root Lan to each node.

</details>

### Exercise 4 — Writing a Recursive CTE from Roots

Write a query returning all employees in the forest, including `id`, `ma_goc`, and `do_sau`.

<details>
<summary>Suggested answer</summary>

~~~sql
WITH RECURSIVE cay AS (
    SELECT id, quan_ly_id, id AS ma_goc, 0 AS do_sau
    FROM nhan_vien
    WHERE quan_ly_id IS NULL

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.ma_goc, c.do_sau + 1
    FROM nhan_vien n
    JOIN cay c ON n.quan_ly_id = c.id
)
SELECT id, ma_goc, do_sau
FROM cay
ORDER BY ma_goc, do_sau, id;
~~~

</details>

### Exercise 5 — A Single Subtree

Write a query returning **all employees under Minh (2)**, excluding Minh, with relative distance.

<details>
<summary>Suggested answer</summary>

~~~sql
WITH RECURSIVE cay_con AS (
    SELECT id, quan_ly_id, 0 AS khoang_cach
    FROM nhan_vien
    WHERE id = 2

    UNION ALL

    SELECT n.id, n.quan_ly_id, c.khoang_cach + 1
    FROM nhan_vien n
    JOIN cay_con c ON n.quan_ly_id = c.id
)
SELECT id, khoang_cach
FROM cay_con
WHERE khoang_cach > 0;
~~~

Result: Bình (4) and An (5), each one edge away from Minh.

</details>

### Exercise 6 — Walking Upward

Starting from Quỳnh (12), who are the ancestors in ascending order of distance?

<details>
<summary>Suggested answer</summary>

**Trang (8)**, **Dũng (6)**, **Hoa (3)**, **Lan (1)** at distances 1, 2, 3, and 4.

Traverse upward from 12 using the parent-lookup condition **cha.id = c.quan_ly_id**.

</details>

### Exercise 7 — Maximum Depth

What are the maximum depths of Lan's tree and Linh's tree?

<details>
<summary>Suggested answer</summary>

- Lan's tree: **4**.
- Linh's tree: **1**.

Use `MAX(do_sau) GROUP BY ma_goc` over a recursive CTE for the whole forest.

</details>

### Exercise 8 — Counts per Level

How many employees does Lan's tree have at levels 0, 1, 2, 3, and 4?

<details>
<summary>Suggested answer</summary>

Respectively **1, 2, 4, 2, 1**. Use `COUNT(*) GROUP BY do_sau` with `ma_goc = 1` on the CTE.

</details>

### Exercise 9 — Leaf Nodes

Which employees are leaves in the sample dataset? Write the SQL condition.

<details>
<summary>Suggested answer</summary>

**Bình (4), An (5), Hà (7), Mai (9), Tâm (11), Quỳnh (12)**.

~~~sql
SELECT n.id, n.ho_ten
FROM nhan_vien n
WHERE NOT EXISTS (
    SELECT 1
    FROM nhan_vien c
    WHERE c.quan_ly_id = n.id
);
~~~

</details>

### Exercise 10 — Cutting Off at Level 2

In the recursive member, if you write **WHERE c.do_sau < 2** with anchor depth = 0, what is the maximum depth that can appear in the result?

<details>
<summary>Suggested answer</summary>

**2**. Nodes at depth 1 can generate depth-2 children, whereas depth-2 nodes cannot generate depth-3 children.

</details>

### Exercise 11 — Name Path

Generate a path string from Lan to Quỳnh. What is the expected output?

<details>
<summary>Suggested answer</summary>

~~~text
Lan > Hoa > Dũng > Trang > Quỳnh
~~~

In PostgreSQL you can concatenate **c.duong_dan || ' > ' || n.ho_ten**; in MySQL use `CONCAT`; in SQL Server use `+` and pay attention to string types and widths.

</details>

### Exercise 12 — Detecting a Two-Node Cycle

Suppose records `20 → 21` and `21 → 20` exist under the parent relationship. Why might replacing `UNION ALL` with `UNION` fail to stop the query from looping when the CTE includes `do_sau`?

<details>
<summary>Suggested answer</summary>

Because rows such as **(20,0), (21,1), (20,2), (21,3)** differ in `do_sau`. `UNION` only removes rows that match across **all columns**, so it fails to deduplicate repeated IDs when depth changes. Track visited IDs along the path or use `CYCLE` if supported by the DBMS.

</details>

### Exercise 13 — Orphan

An employee has `id = 30, quan_ly_id = 999`, and employee 999 does not exist. Will this row appear in a query anchored on roots with `parent NULL`?

<details>
<summary>Suggested answer</summary>

Normally **no**. Row 30 is not a root and cannot be reached as a child of node 999 in the table. This is an **orphan**, which should be detected with `NOT EXISTS` or a `LEFT JOIN` to the parent table.

</details>

### Exercise 14 — FOREIGN KEY and Loops

Does `FOREIGN KEY (quan_ly_id) REFERENCES nhan_vien(id)` guarantee that a cycle `20 ↔ 21` cannot exist?

<details>
<summary>Suggested answer</summary>

**No.** An FK checks that the referenced parent exists; it does not guarantee the structure has no multi-node loops. You must check for cycles on reparenting with appropriate transactional protection.

</details>

### Exercise 15 — Dialects

For the same recursive CTE concept, do SQL Server and Oracle use the **WITH RECURSIVE** keyword like PostgreSQL?

<details>
<summary>Suggested answer</summary>

**No.** SQL Server uses **WITH cte AS (...)**, optionally with `OPTION (MAXRECURSION ...)`. Oracle uses recursive subquery factoring with **WITH cte(col,...) AS (...)**, or the **START WITH ... CONNECT BY** feature.

</details>

### Exercise 16 — Counting Descendants

How many descendants does Hoa (3) have, and what is the subtree height if height is measured by edges from Hoa to the farthest leaf?

<details>
<summary>Suggested answer</summary>

Hoa has **5 descendants**: 6, 7, 8, 9, 12. The height is **3** edges along `Hoa → Dũng → Trang → Quỳnh`.

</details>

### Exercise 17 — Nonexistent Node

A subtree query starts from `id = 999` (not in the table). Why should `COUNT(*) - 1` not be used blindly to count descendants?

<details>
<summary>Suggested answer</summary>

An empty anchor yields `COUNT(*) = 0`, turning `COUNT(*) - 1` into **−1**, which is nonsensical. Use `COUNT(*) WHERE do_sau > 0` or check anchor existence separately.

</details>

### Exercise 18 — DFS or BFS?

Why is **ORDER BY ma_goc, do_sau, id** not equivalent to branch-by-branch DFS?

<details>
<summary>Suggested answer</summary>

Because it sorts all depth-1 nodes before depth-2 nodes, prioritizing by level. DFS walks deeply down one branch before switching to the next. For DFS order, build an appropriate path key or use `SEARCH DEPTH FIRST` on supporting DBMSs, then `ORDER BY` that key.

</details>

### Exercise 19 — Duplicate Names

Two different employees share the name **An**. Should you detect cycles by checking whether the name **An** has already appeared on the path?

<details>
<summary>Suggested answer</summary>

**No.** Names are not unique identifiers; two different people can share a name. Track **IDs or unique keys** along each path.

</details>

### Exercise 20 — Moving a Branch

If you update **Lan's (1) `quan_ly_id = 12`**, what happens to the data? What must be checked before updating a parent?

<details>
<summary>Suggested answer</summary>

Quỳnh (12) is already a descendant of Lan, so placing Lan under Quỳnh creates a cycle. Before assigning new parent Y to X, check that **Y does not equal X and is not in X's subtree**, and execute the check/update under transactional protection to avoid concurrency conflicts.

</details>

### Exercise 21 — Reading a Query

Assuming root depth 0, what IDs and depths does this SQL return on the sample data?

~~~sql
WITH RECURSIVE x AS (
    SELECT id, quan_ly_id, 0 AS depth
    FROM nhan_vien
    WHERE id = 6

    UNION ALL

    SELECT n.id, n.quan_ly_id, x.depth + 1
    FROM nhan_vien n
    JOIN x ON n.quan_ly_id = x.id
)
SELECT id, depth FROM x;
~~~

<details>
<summary>Suggested answer</summary>

- Dũng (6), depth 0.
- Trang (8), Mai (9), depth 1.
- Quỳnh (12), depth 2.

This is **relative depth from Dũng**, not global depth from Lan.

</details>

### Exercise 22 — Computing Ancestor Distance

In the chain `12 → 8 → 6 → 3 → 1`, if a CTE walks upward from 12 with `distance = 0`, what is Lan's `distance` value? Is it Lan's global depth?

<details>
<summary>Suggested answer</summary>

Lan's distance is **4** because there are four edges from Quỳnh up to Lan. It is **not** Lan's global depth; Lan is the root, so Lan's global depth is 0.

</details>

## 31. Comprehensive Scenario: Org Chart Admin Page

Suppose an admin portal needs four features:

1. Display an **employee tree** starting from a chosen manager, with relative depth and name for indentation.
2. Display the **management breadcrumb** to an employee.
3. Count **subordinates** per manager and find the **maximum depth** of the org chart.
4. When changing a manager, **disallow moving a node under its own descendant**.

An adjacency list design can implement these as follows:

### 31.1. Subtree View

From the input manager ID, run a downward CTE returning **id, ho_ten, quan_ly_id, do_sau_tuong_doi**, plus an ID path or sort key if the UI needs stable DFS ordering.

Do not assume **ORDER BY depth** creates proper nested display order. If the UI builds the tree from `id`/`parent_id`, sibling ordering should be explicitly defined (such as by name, code, or a `sort_order` field).

### 31.2. Management Breadcrumb

From the input employee, walk upward via **cha.id = c.quan_ly_id**. The result has distance 0 at the employee, increasing at each ancestor. To display from root down to employee, **reverse the presentation order** using distance, or build the path while walking down from the root.

### 31.3. Summary Reports

Starting from all roots, compute **ma_goc** and **do_sau** to:

- Count employees per level.
- Compute `MAX(do_sau)` per tree.
- Detect trees exceeding organizational tier limits.
- Inspect employee distribution across levels.

If subordinate counts for **every employee** are needed frequently, weigh the cost of starting from all anchors generating many ancestor–descendant pairs against maintaining cached/derived counters.

### 31.4. Validating Parent Changes

Before moving employee X under Y:

- Verify X and Y exist.
- Verify `Y ≠ X`.
- Verify Y **is not in X's subtree**.
- Verify organizational constraints (such as not exceeding maximum depth).
- Perform the update under a transaction/locking policy ensuring two concurrent operations cannot form a cycle.
- If precomputed path/closure data exists, update all related derived records.

Never rely solely on a `FOREIGN KEY` to conclude a reparenting operation is structurally valid.

### 31.5. Post-Migration Data Validation

After importing millions of employees or categories from a legacy system, check for:

- Duplicate **id**s.
- **parent_id** pointing to nonexistent IDs.
- Self-referencing nodes.
- Components **unreachable from any root**.
- Multi-node cycles.
- Unexpected root counts.
- Depths exceeding policy.
- Which nodes actually appear in the recursive result.
- Whether summary counts match source table row counts.

A recursive query completing without error does not prove the tree is clean; it may have simply traversed rooted components while skipping broken branches.

## 32. Key Takeaways

1. **Adjacency lists** store parent–child edges using **id** and **parent_id**; in a valid tree, every non-root node has exactly one parent and no cycles exist.
2. A **recursive CTE** has an **anchor** choosing starting rows and a **recursive member** repeating one relationship step, usually joined with **UNION ALL**.
3. Walk **down to children** with **n.parent_id = c.id**; walk **up to parents** with **cha.id = c.parent_id**.
4. When the root has **do_sau = 0**, each downward step adds 1; `do_sau` is the **number of edges from the anchor to the node**, not necessarily global depth when anchored mid-tree.
5. To traverse **one subtree**, anchor on that node. To exclude it from output, filter **do_sau > 0** in the final `SELECT`.
6. To traverse an entire forest, anchor on **parent_id IS NULL** and carry **ma_goc** to distinguish trees.
7. **MAX(do_sau)** gives the maximum depth of traversed nodes; **COUNT(*) GROUP BY do_sau** gives the node count per level.
8. **Leaf nodes** have no direct children; they can be found with `NOT EXISTS` without recursion.
9. **ORDER BY** in the outer `SELECT` determines display order. Sorting by depth groups by level; DFS order requires a path key or `SEARCH` where supported.
10. **Cycles can cause `UNION ALL` to loop infinitely**, and **`UNION` is not guaranteed to stop them** when depth/path changes. Track **visited IDs per path**, use `CYCLE` if supported, and enforce technical caps.
11. **Orphans and cyclic components may be missed** when anchoring solely on valid roots. Check for nodes unreachable from roots as well.
12. **FOREIGN KEYs** verify parent existence, but **do not guarantee cycle freedom**. Reparenting requires checking descendant relationships and concurrency.
13. **PostgreSQL/MySQL/SQLite** use **WITH RECURSIVE**; **SQL Server/Oracle** use different `WITH` syntax; Oracle also offers **START WITH ... CONNECT BY**.
14. Indexes on **parent_id**, path data types, recursion limits, and intermediate row counts govern performance.
15. Before writing a query, ask: **where am I measuring distance from, whom do I want to include, and is the structure guaranteed to be a valid tree?** This is the key to accurate traversal and depth calculation.

### DBMS References

When deploying to production systems, consult the official documentation for your **running product and version**, especially sections on recursive CTEs, hierarchical queries, cycle detection, query limits, and execution plans:

- **PostgreSQL Documentation:** *WITH Queries — Recursive Queries*, *SEARCH/CYCLE*, *Array Functions and Operators*.
- **MySQL Reference Manual:** *Recursive Common Table Expressions*, *Limiting Common Table Expression Recursion*, *WITH Syntax*.
- **Microsoft Learn — Transact-SQL:** *Recursive Queries Using Common Table Expressions*, *MAXRECURSION Query Hint*.
- **Oracle Database SQL Language Reference:** *Hierarchical Queries*, *Recursive Subquery Factoring*, *SEARCH and CYCLE Clauses*.
- **SQLite Documentation:** *The WITH Clause — Recursive Common Table Expressions*, *Controlling Depth-First Versus Breadth-First Search*.

**Final rule:** a correct recursive CTE does not merely "run until it stops." It must start at **the right nodes**, follow **the right direction**, compute depth under **a clear convention**, protect against **cyclic or parentless data**, and display or aggregate only the nodes the business logic actually requires.
