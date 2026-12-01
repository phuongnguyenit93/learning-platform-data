# Traversal Order and Sorting Recursive Query Results

When using recursive queries to traverse an org chart, multi-level category tree, or folder hierarchy, the question is often not just **"which nodes are returned?"** Readers also want to know **"which node comes first?"**:

- View **level by level from top to bottom**: root, all direct children, then grandchildren. That is **breadth-first** (*breadth-first search*, BFS) presentation.
- View **one entire branch before moving to the next**: root, first child, that child's descendants, then the next child. That is **depth-first** (*depth-first search*, DFS) presentation.
- Within each level or branch, follow a **business ordering** such as `sibling_order`, rather than relying on IDs or arbitrary row emission order.

SQL can generate tree rows with `WITH RECURSIVE`, but **generating those rows does not guarantee display order**. You must encode the ordering criteria in the query and apply `ORDER BY` on the final result. PostgreSQL also offers `SEARCH BREADTH FIRST` and `SEARCH DEPTH FIRST` to generate an ordering column directly.

This lesson belongs to **Database SQL → Recursive Queries**, using PostgreSQL for hands-on examples. The focus is distinguishing **recursive evaluation order** from **result order**, building sort keys, and understanding key pitfalls with deep branches, duplicate keys, and cycles.

## 1. From One Tree to Two Different Traversal Orders

Suppose we have the following unit tree. Labels `(1)`, `(2)`, `(3)` at the same level denote **sibling order**, not node IDs:

~~~text
Company
|-- (1) Sales
|   |-- (1) Domestic
|   |   |-- (1) HCM
|   |   +-- (2) Hanoi
|   +-- (2) International
|-- (2) Engineering
|   |-- (1) Backend
|   |   |-- (1) API
|   |   +-- (2) Data
|   +-- (2) Frontend
+-- (3) Operations
    +-- (1) Support
~~~

The same 13 nodes in the tree can be listed in two orders:

| Traversal order | Nodes in order |
| --- | --- |
| **Breadth-first (BFS)** | Company → Sales → Engineering → Operations → Domestic → International → Backend → Frontend → Support → HCM → Hanoi → API → Data |
| **Depth-first (DFS, preorder)** | Company → Sales → Domestic → HCM → Hanoi → International → Engineering → Backend → API → Data → Frontend → Operations → Support |

In **BFS**, every level-1 node appears before any level-2 node. In **DFS**, HCM appears before Engineering even though HCM is at level 3 and Engineering is at level 1, because DFS descends into the Sales branch first.

These are **two different sorting requirements**, not two different datasets. In both cases, the final set contains the exact same 13 tree nodes.

## 2. Creating the Hierarchical Table and Sample Data

In your **dedicated practice PostgreSQL** database, create the following table once if `lab_rec230_units` does not exist yet. All subsequent `SELECT` queries are read-only.

~~~sql
CREATE TABLE lab_rec230_units (
    node_id INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES lab_rec230_units(node_id),
    node_name VARCHAR(80) NOT NULL,
    sibling_order INTEGER NOT NULL CHECK (sibling_order > 0),
    UNIQUE (parent_id, sibling_order)
);
~~~

Column meanings:

| Column | Role |
| --- | --- |
| `node_id` | **Unique** identifier key of the unit |
| `parent_id` | Foreign key referencing **parent node**; `NULL` means root node |
| `node_name` | Display name of the unit |
| `sibling_order` | Position of the node **among children of the same parent** |

The `UNIQUE (parent_id, sibling_order)` constraint in PostgreSQL prevents two child nodes of the **same non-NULL parent** from sharing the same order. For roots where `parent_id IS NULL`, uniqueness is not similarly enforced by a default `UNIQUE` constraint because PostgreSQL treats `NULL`s as distinct for uniqueness; this lesson uses only **one root**.

Note: **`node_id` is intentionally not aligned with display order**. For example, Sales has ID 20 yet comes before Engineering with ID 10. This makes it clear that `ORDER BY node_id` is no substitute for `ORDER BY sibling_order`.

~~~sql
INSERT INTO lab_rec230_units
    (node_id, parent_id, node_name, sibling_order)
VALUES
    (  1, NULL, 'Company',       1),
    ( 20,    1, 'Sales',         1),
    ( 10,    1, 'Engineering',   2),
    ( 30,    1, 'Operations',    3),
    ( 60,   20, 'Domestic',      1),
    ( 40,   20, 'International', 2),
    ( 70,   10, 'Backend',       1),
    ( 50,   10, 'Frontend',      2),
    ( 80,   30, 'Support',       1),
    (110,   60, 'HCM',           1),
    ( 90,   60, 'Hanoi',         2),
    (120,   70, 'API',           1),
    (100,   70, 'Data',          2);
~~~

Rows are inserted in foreign-key-compatible order so each parent exists before children reference it. The `INSERT` order **is not a guaranteed read order** later on.

Inspect the list ordered by ID:

~~~sql
SELECT node_id, parent_id, node_name, sibling_order
FROM lab_rec230_units
ORDER BY node_id;
~~~

| node_id | parent_id | node_name | sibling_order |
| ---: | ---: | --- | ---: |
| 1 | `NULL` | Company | 1 |
| 10 | 1 | Engineering | 2 |
| 20 | 1 | Sales | 1 |
| 30 | 1 | Operations | 3 |
| 40 | 20 | International | 2 |
| 50 | 10 | Frontend | 2 |
| 60 | 20 | Domestic | 1 |
| 70 | 10 | Backend | 1 |
| 80 | 30 | Support | 1 |
| 90 | 60 | Hanoi | 2 |
| 100 | 70 | Data | 2 |
| 110 | 60 | HCM | 1 |
| 120 | 70 | API | 1 |

This is **ID order**, not BFS or DFS by `sibling_order`.

## 3. WITH RECURSIVE: Generating the Tree Row Set

A recursive query typically has two parts:

1. **Anchor term:** identifies starting nodes, e.g., root `node_id = 1`.
2. **Recursive term:** from already-found nodes, fetches children whose `parent_id` equals the current node's `node_id`.

~~~sql
WITH RECURSIVE unit_walk (
    node_id, parent_id, node_name, sibling_order, depth
) AS (
    SELECT
        u.node_id,
        u.parent_id,
        u.node_name,
        u.sibling_order,
        0 AS depth
    FROM lab_rec230_units AS u
    WHERE u.node_id = 1

    UNION ALL

    SELECT
        child.node_id,
        child.parent_id,
        child.node_name,
        child.sibling_order,
        walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT node_id, node_name, parent_id, sibling_order, depth
FROM unit_walk;
~~~

In this query:

- `unit_walk` is the recursive CTE name, not a new persisted table.
- The anchor emits root row `Company` with `depth = 0`.
- Each join `child.parent_id = walk.node_id` expands to children.
- `depth + 1` records **level from root**, not visitation sequence.
- `UNION ALL` preserves generated rows without deduplication.

On this acyclic sample dataset where each node has at most one parent, the query finds **13 nodes**.

**However, the query lacks an outer `ORDER BY`. Never inspect whatever order your SQL editor happens to display and conclude the nodes are sorted in BFS or DFS order.**

### 3.1. Internal Execution Order Differs from Result Order

PostgreSQL evaluates recursive CTEs via iterative working tables; PostgreSQL documentation notes that its current evaluation algorithm typically emits output in **breadth-first order**. Nevertheless, **that is an implementation detail, not a reliable way to request result ordering**. Order among rows at the same level is also not guaranteed by the CTE alone.

Adding `ORDER BY` to the final `SELECT` is the explicit way to specify **the order consumers should receive**. Even if a CTE appears ordered in one run, changes in execution plan, joins, or outer queries can break that incidental order.

## 4. BFS: Ordering by Depth Then Within Each Level

For BFS, we want:

~~~text
depth = 0: Company
depth = 1: Sales, Engineering, Operations
depth = 2: Domestic, International, Backend, Frontend, Support
depth = 3: HCM, Hanoi, API, Data
~~~

The primary key is **`depth ASC`**. However, `depth` alone only groups by level; it does not decide order **among nodes at the same level**.

### 4.1. Simple BFS: Depth Then ID

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT
        node_id, parent_id, node_name,
        sibling_order, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id, child.node_name,
        child.sibling_order, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT node_id, node_name, depth
FROM unit_walk
ORDER BY depth ASC, node_id ASC;
~~~

The query above is **ordered by level**, breaking ties within each level by ID. However, at `depth = 1` the order is **Engineering (10), Sales (20), Operations (30)**, violating the business requirement **Sales before Engineering**.

This is an easy mistake: **BFS only dictates shallower levels before deeper levels; it does not automatically define sibling order**. Sibling ordering rules must be specified explicitly.

### 4.2. Why Is `ORDER BY depth, sibling_order` Insufficient for Branch Order?

Consider writing:

~~~sql
ORDER BY depth ASC, sibling_order ASC, node_id ASC
~~~

At `depth = 2`, Domestic, Backend, and Support all have `sibling_order = 1` because they belong to **different parents**. This query groups every branch's first child ahead of every branch's second child, **interleaving children of different parents** instead of keeping each parent's children grouped in parent order.

If you want BFS where **children of earlier parents also stay grouped together**, you must encode not only the node's own order, but the **entire ancestor sequence of orders**. We build a **sort path** in the next section.

## 5. Building a Sort Path from Root to Each Node

In PostgreSQL, an `INTEGER[]` array can store the `sibling_order` sequence from the root down to the current node.

Example:

| Node | `sort_path` | Meaning |
| --- | --- | --- |
| Company | `{1}` | Root |
| Sales | `{1,1}` | 1st child of root |
| Engineering | `{1,2}` | 2nd child of root |
| Domestic | `{1,1,1}` | 1st child of Sales |
| International | `{1,1,2}` | 2nd child of Sales |
| HCM | `{1,1,1,1}` | 1st child of Domestic |
| Hanoi | `{1,1,1,2}` | 2nd child of Domestic |
| Backend | `{1,2,1}` | 1st child of Engineering |

We add `sort_path` to the recursive CTE:

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT
        u.node_id,
        u.parent_id,
        u.node_name,
        u.sibling_order,
        0 AS depth,
        ARRAY[u.sibling_order]::integer[] AS sort_path
    FROM lab_rec230_units AS u
    WHERE u.node_id = 1

    UNION ALL

    SELECT
        child.node_id,
        child.parent_id,
        child.node_name,
        child.sibling_order,
        walk.depth + 1,
        walk.sort_path || child.sibling_order
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT
    node_id,
    node_name,
    depth,
    sort_path
FROM unit_walk
ORDER BY sort_path;
~~~

Key points:

- `ARRAY[u.sibling_order]::integer[]` initializes the path array for the root.
- `walk.sort_path || child.sibling_order` appends the child's order onto the parent's path array.
- Arrays are **compared element by element from left to right** in PostgreSQL array ordering; when one array is a prefix of another, the shorter array comes first.
- Because each sibling group in the sample data has **unique** `sibling_order` values, the path uniquely determines each node's position in the tree rooted at 1.

For example, `{1,1}` (Sales) precedes `{1,1,1}` (Domestic), and **all** paths starting with `{1,1,...}` precede `{1,2}` (Engineering). That produces **branch-by-branch depth-first order**.

Note for real data: if multiple siblings share the same `sibling_order`, two paths can tie or interleave unexpectedly. Either enforce unique sibling ordering or include a stable tie-breaker key inside **each path segment**. Adding `ORDER BY node_id` only at the end does not preserve proper branch grouping if paths already collided.

## 6. DFS: Using `ORDER BY sort_path`

The query in section 5 with:

~~~sql
ORDER BY sort_path ASC
~~~

returns **depth-first preorder**: visit parent first, then traverse the entire first child branch before moving to the next sibling branch.

Sample result by `node_id`:

| Position | node_id | node_name | depth | sort_path |
| ---: | ---: | --- | ---: | --- |
| 1 | 1 | Company | 0 | `{1}` |
| 2 | 20 | Sales | 1 | `{1,1}` |
| 3 | 60 | Domestic | 2 | `{1,1,1}` |
| 4 | 110 | HCM | 3 | `{1,1,1,1}` |
| 5 | 90 | Hanoi | 3 | `{1,1,1,2}` |
| 6 | 40 | International | 2 | `{1,1,2}` |
| 7 | 10 | Engineering | 1 | `{1,2}` |
| 8 | 70 | Backend | 2 | `{1,2,1}` |
| 9 | 120 | API | 3 | `{1,2,1,1}` |
| 10 | 100 | Data | 3 | `{1,2,1,2}` |
| 11 | 50 | Frontend | 2 | `{1,2,2}` |
| 12 | 30 | Operations | 1 | `{1,3}` |
| 13 | 80 | Support | 2 | `{1,3,1}` |

This works well when you need to:

- Render an indented tree.
- Export hierarchical structure branch by branch.
- Display a menu where sub-items sit immediately below their parent item.
- Order organizational units by sibling rules at every level.

### 6.1. What If You Sort by an ID Path Instead?

A common variant uses `ARRAY[node_id]` and appends `child.node_id`. The result is still a **recursive path**, except branches sort by **ID value** rather than `sibling_order`.

In our sample data, Engineering has ID 10 and Sales has ID 20. An ID-based path puts Engineering ahead of Sales, opposite to what `sibling_order` specifies.

Paths must reflect the **intended business ordering**, not an arbitrary key sequence. IDs work well as a final tie-breaker when business sort keys are equal.

## 7. BFS Preserving Branch Order: `ORDER BY depth, sort_path`

We already have two pieces of information:

- `depth`: **which level** the node sits at.
- `sort_path`: the node's position in the **ordered hierarchy from the root**.

For level-by-level BFS that still respects branch order, use:

~~~sql
ORDER BY depth ASC, sort_path ASC
~~~

Complete query:

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT
        u.node_id,
        u.parent_id,
        u.node_name,
        u.sibling_order,
        0 AS depth,
        ARRAY[u.sibling_order]::integer[] AS sort_path
    FROM lab_rec230_units AS u
    WHERE u.node_id = 1

    UNION ALL

    SELECT
        child.node_id,
        child.parent_id,
        child.node_name,
        child.sibling_order,
        walk.depth + 1,
        walk.sort_path || child.sibling_order
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT node_id, node_name, depth, sort_path
FROM unit_walk
ORDER BY depth ASC, sort_path ASC;
~~~

Result by node ID:

~~~text
1,
20, 10, 30,
60, 40, 70, 50, 80,
110, 90, 120, 100
~~~

Explanation:

1. All level-0 nodes come before level 1; all level 1 before level 2; likewise for level 3.
2. At level 1, Sales (`{1,1}`) precedes Engineering (`{1,2}`) and Operations (`{1,3}`).
3. At level 2, Domestic and International (under Sales) precede Backend and Frontend (under Engineering), followed by Support (under Operations).
4. At level 3, HCM and Hanoi appear before API and Data because the Sales branch precedes Engineering.

| Final clause | Resulting order |
| --- | --- |
| `ORDER BY depth` | Shallowest levels first; **intra-level order not guaranteed** |
| `ORDER BY depth, node_id` | Shallowest first; sorted by **ID** within each level |
| `ORDER BY depth, sibling_order, node_id` | Shallowest first; sorted by **node's own order**, interleaving parents |
| `ORDER BY depth, sort_path` | Shallowest first; preserves **branch order from root** within each level |
| `ORDER BY sort_path` | Preorder DFS (parent before children), **branch by branch** |

The only difference between BFS and DFS in the last two queries **is the `ORDER BY` key**. The row set generated by the recursive CTE is identical.

## 8. PostgreSQL `SEARCH BREADTH FIRST` and `SEARCH DEPTH FIRST`

Since **PostgreSQL 14**, SQL `SEARCH` syntax is supported on recursive CTEs. It generates a **traversal-order column** without manually appending arrays inside the recursive part.

Syntax skeleton:

~~~sql
WITH RECURSIVE ten_cte(...) AS (
    -- Anchor
    ...
    UNION ALL
    -- Recursive
    ...
)
SEARCH DEPTH FIRST BY cot_thu_tu SET sort_column
SELECT ...
FROM ten_cte
ORDER BY sort_column;
~~~

**Important:** `SEARCH` builds a **sort key** for a traversal order; it does not replace the outer `ORDER BY` requirement. To get ordered output, you must **`ORDER BY` the column generated by `SEARCH`**.

### 8.1. `SEARCH DEPTH FIRST`

~~~sql
WITH RECURSIVE unit_walk (
    node_id, parent_id, node_name, sibling_order, depth
) AS (
    SELECT
        node_id, parent_id, node_name,
        sibling_order, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id, child.node_name,
        child.sibling_order, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SEARCH DEPTH FIRST BY sibling_order, node_id SET dfs_order
SELECT node_id, node_name, depth
FROM unit_walk
ORDER BY dfs_order;
~~~

Result by ID:

~~~text
1, 20, 60, 110, 90, 40, 10, 70, 120, 100, 50, 30, 80
~~~

`SEARCH DEPTH FIRST BY sibling_order, node_id SET dfs_order` creates a path-encoded sort key. Sorting by that key traverses each branch top-to-bottom before moving to the next branch. `node_id` acts as a **tie-breaker** alongside sibling order, helpful when a data model does not enforce unique sibling orders.

You do not need to expose `dfs_order` to end users: using it in `ORDER BY` is enough. To inspect the key structure in PostgreSQL, you can add `dfs_order` to the `SELECT` list, though you should not rely on its text formatting as a portable UI contract across DBMSs.

### 8.2. `SEARCH BREADTH FIRST`

Swap one keyword:

~~~sql
WITH RECURSIVE unit_walk (
    node_id, parent_id, node_name, sibling_order, depth
) AS (
    SELECT
        node_id, parent_id, node_name,
        sibling_order, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id, child.node_name,
        child.sibling_order, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SEARCH BREADTH FIRST BY sibling_order, node_id SET bfs_order
SELECT node_id, node_name, depth
FROM unit_walk
ORDER BY bfs_order;
~~~

By **depth**, the result is proper BFS: root first, then level 1, level 2, level 3. However, in PostgreSQL, the BFS key generated by `SEARCH` sorts by **level** and then the `BY` columns of **each node itself**. When multiple parents at the same level have children with the same `sibling_order`, ties among those children are broken by `node_id`, **interleaving parent branches**.

On our sample data, **level-2** nodes under `SEARCH BREADTH FIRST BY sibling_order, node_id` sort as:

~~~text
Domestic (order 1, ID 60)
Backend (order 1, ID 70)
Support (order 1, ID 80)
International (order 2, ID 40)
Frontend (order 2, ID 50)
~~~

This is still **valid BFS**, because every level-2 node sits after level 1 and before level 3. If the UI requires **each parent's children grouped together in parent order**, prefer manually building `sort_path` and `ORDER BY depth, sort_path` from section 7.

### 8.3. Choosing `SEARCH` vs. Manual Path Construction

| Approach | Advantages | Trade-offs |
| --- | --- | --- |
| `SEARCH DEPTH FIRST BY ... SET ...` | Concise syntax, clearly expresses DFS | Requires supporting DBMS/version; must sort by generated column |
| `SEARCH BREADTH FIRST BY ... SET ...` | Concise syntax, level-ordered | Intra-level order uses `BY` columns directly, not parent-branch grouping |
| `sort_path` array + `ORDER BY sort_path` | Customizable path, ideal for tree rendering | Extra path column overhead; must guard order ties and cycles |
| `depth` + `sort_path` + `ORDER BY depth, sort_path` | Clean BFS preserving both level and branch order | Requires generating both depth and path |

`SEARCH` is a standard-aligned way to **generate ordering keys** supported in PostgreSQL, though not all SQL dialects share the same syntax. Using `INTEGER[]` arrays is likewise PostgreSQL-specific; the same concept can be implemented with delimited strings or engine-appropriate constructs elsewhere.

## 9. Displaying an Indented Tree

Once you have DFS order, combine it with `depth` to visually indent each node. In PostgreSQL, `REPEAT('  ', depth)` adds two spaces per level.

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT
        node_id, parent_id, node_name, sibling_order,
        0 AS depth,
        ARRAY[sibling_order]::integer[] AS sort_path
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id, child.node_name,
        child.sibling_order,
        walk.depth + 1,
        walk.sort_path || child.sibling_order
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT
    node_id,
    REPEAT('  ', depth) || node_name AS display_name,
    depth
FROM unit_walk
ORDER BY sort_path;
~~~

Result `display_name` (leading spaces reflect hierarchy level):

~~~text
Company
  Sales
    Domestic
      HCM
      Hanoi
    International
  Engineering
    Backend
      API
      Data
    Frontend
  Operations
    Support
~~~

**Indentation is purely visual.** It does not create parent–child relationships in the data; `parent_id` defines those. Using `ORDER BY depth, sort_path` in this query would group nodes by level rather than placing children directly underneath their parent in tree form.

### 9.1. Numbering Results in DFS Order

To assign sequential positions 1, 2, 3, ..., use a window function:

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT
        node_id, parent_id, node_name, sibling_order,
        0 AS depth, ARRAY[sibling_order]::integer[] AS sort_path
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id, child.node_name, child.sibling_order,
        walk.depth + 1, walk.sort_path || child.sibling_order
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT
    ROW_NUMBER() OVER (ORDER BY sort_path) AS display_position,
    node_id,
    node_name,
    depth
FROM unit_walk
ORDER BY display_position;
~~~

`ROW_NUMBER() OVER (ORDER BY sort_path)` numbers rows according to the defined DFS order. Never confuse this number with `node_id`: display positions shift whenever tree structure or `sibling_order` changes, whereas IDs should remain stable identifiers.

## 10. Where You Filter Changes Traversal Scope

In recursive CTEs, distinguish **filtering inside the recursive part** from **filtering in the final `SELECT`**.

### 10.1. Filtering at the End: Tree Is Traversed First, Then Output Rows Selected

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT node_id, parent_id, node_name, sibling_order, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT child.node_id, child.parent_id, child.node_name,
           child.sibling_order, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT node_id, node_name, depth
FROM unit_walk
WHERE depth = 2
ORDER BY sibling_order, node_id;
~~~

This query **traverses the tree per recursive rules**, then displays only level-2 nodes. Result has **5 nodes**: Domestic, International, Backend, Frontend, Support, sorted by `sibling_order, node_id` as requested at the end—not by branch order.

### 10.2. Limiting Depth Inside the Recursive Part

To **stop expanding past level 2**, add a condition on the parent row being expanded:

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT node_id, parent_id, node_name, sibling_order, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT child.node_id, child.parent_id, child.node_name,
           child.sibling_order, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
    WHERE walk.depth < 2
)
SELECT node_id, node_name, depth
FROM unit_walk
ORDER BY depth, node_id;
~~~

Level-0 anchor is fetched; level 0 produces level 1; level 1 produces level 2; **level 2 does not expand to level 3**. Result includes **9 nodes** across levels 0–2.

`WHERE walk.depth < 2` sits inside the **recursive term**: it controls **expansion depth**, not just final display rows. By contrast, `WHERE depth <= 2` in the outer query typically filters **already-generated rows**.

### 10.3. Filtering by Name in the Recursive Term Prunes an Entire Branch

If the recursive part adds:

~~~sql
WHERE child.node_name <> 'Sales'
~~~

then Sales never enters `unit_walk`, and its children/grandchildren **have no path from the root either**. Conversely, putting `WHERE node_name <> 'Sales'` in the **outer** query only hides the Sales row from display; Sales's descendants were already generated and still appear.

This distinction is critical for access control: hiding a node from the UI **differs** from blocking traversal through that node's branch. Business rules must specify whether descendants of a restricted node remain visible or not.

## 11. Cycles and Termination: Sorting Does Not Fix Loops

A tree-based recursive query assumes there are no cycles. However, relational data is not always a clean tree: graphs can have `A → B → C → A`, corrupted links from updates, or multi-parent schemas.

With `UNION ALL` and no cycle check, recursion can **keep generating rows** indefinitely. An outer `ORDER BY` **does not break cycles**; it merely orders output once generation finishes.

### 11.1. Small Cyclic Graph Example

Create edges in a temporary CTE without altering `lab_rec230_units`:

~~~text
1 --> 2 --> 3
^           |
|-----------|

2 --> 4
~~~

Edges are `1 → 2`, `2 → 3`, `3 → 1`, and `2 → 4`. From node 1, one branch closes a loop.

PostgreSQL 14+ supports `CYCLE` to flag and stop expanding paths that revisit an already-traversed node:

~~~sql
WITH RECURSIVE
edges(from_id, to_id) AS (
    VALUES (1, 2), (2, 3), (3, 1), (2, 4)
),
graph_walk(node_id, depth) AS (
    SELECT 1 AS node_id, 0 AS depth

    UNION ALL

    SELECT e.to_id, w.depth + 1
    FROM graph_walk AS w
    JOIN edges AS e
        ON e.from_id = w.node_id
)
CYCLE node_id SET is_cycle USING cycle_path
SELECT node_id, depth, is_cycle
FROM graph_walk
ORDER BY depth, node_id;
~~~

Here node 1 is revisited along `1 → 2 → 3 → 1` and flagged with `is_cycle = TRUE`. The `CYCLE` clause adds path-tracking columns to the CTE and stops further expansion from any cycle-flagged row.

`CYCLE` handles **termination and loop detection**, whereas `SEARCH` or `ORDER BY` handles **presentation order**. These are two separate tasks; never substitute one for the other.

### 11.2. Manual Path Checking with an Array

When you want explicit logic preventing revisiting a node **along the same path**, carry a `visited_ids` array:

~~~sql
WITH RECURSIVE
edges(from_id, to_id) AS (
    VALUES (1, 2), (2, 3), (3, 1), (2, 4)
),
graph_walk(node_id, depth, visited_ids) AS (
    SELECT 1, 0, ARRAY[1]::integer[]

    UNION ALL

    SELECT
        e.to_id,
        w.depth + 1,
        w.visited_ids || e.to_id
    FROM graph_walk AS w
    JOIN edges AS e
        ON e.from_id = w.node_id
    WHERE NOT (e.to_id = ANY(w.visited_ids))
)
SELECT node_id, depth, visited_ids
FROM graph_walk
ORDER BY depth, visited_ids;
~~~

Traversal visits 1, 2, 3, and 4, without **re-expanding back to 1** from node 3. `ANY(w.visited_ids)` checks whether the target node is already in the active path.

In **graphs with multiple paths to the same node**, a node can still be reached multiple times via **distinct** paths even when every path is acyclic. Thus "no repeated nodes within one path" and "each node appears once overall" are **two different requirements**. If you need one row per node, define how to pick a preferred path or aggregate/deduplicate properly.

### 11.3. `UNION` Does Not Cure Every Cycle

Changing `UNION ALL` to `UNION` can stop some loops if the CTE only generates **truly identical** rows with no new values. However, when a CTE carries an incrementing `depth` or growing `sort_path`, each loop creates **a new distinct row**, so `UNION` still fails to terminate.

Never use an outer `LIMIT` as the primary safeguard for broken recursion. With `ORDER BY` or other outer operations, the DBMS may still have to generate huge sets or the entire result before returning the first rows. Enforce cycle checks and expansion limits **inside the recursive logic**.

## 12. Multi-Root Results and Choosing Starting Nodes

This practice dataset has one root `node_id = 1`, whereas real data often contains multiple independent trees. If the anchor uses:

~~~sql
WHERE parent_id IS NULL
~~~

instead of `WHERE node_id = 1`, the query starts from **all roots**. To sort DFS or BFS per tree, you need **an order among roots** and a way to distinguish paths from different roots.

Thought experiment:

~~~text
Root A                     Root B
|-- A1                     |-- B1
+-- A2                     +-- B2
~~~

If both roots share `sibling_order = 1`, their `{1}` path arrays collide. When multiple roots exist, you can:

- Assign a **unique** business root order and use it as the first element of the path.
- Or carry `root_id` alongside a root sort key and include it in `ORDER BY`.
- Or use `SEARCH ... BY` with sufficient tie-breaking columns while clarifying level-first vs. branch-first rules.

For instance, to display **all of tree A, then all of tree B**, sort with `ORDER BY root_sort, sort_path`. For **forest-wide BFS** (all roots, then all children of all roots), use `ORDER BY depth, root_sort, sort_path`. These two choices mean different things.

Never construct a path array containing only `sibling_order` and assume it uniquely orders all rows when there are multiple roots or duplicate sibling orders.

## 13. Sorting and Paginating Recursive Results

Suppose a UI shows only the first five units in DFS order:

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT
        node_id, parent_id, node_name, sibling_order,
        0 AS depth,
        ARRAY[sibling_order]::integer[] AS sort_path
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id, child.node_name,
        child.sibling_order, walk.depth + 1,
        walk.sort_path || child.sibling_order
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT node_id, node_name, depth
FROM unit_walk
ORDER BY sort_path
LIMIT 5 OFFSET 0;
~~~

Result: **Company, Sales, Domestic, HCM, Hanoi**.

The next page with `LIMIT 5 OFFSET 5` returns: **International, Engineering, Backend, API, Data**. Pages follow the **DFS order defined by the path**.

Points to watch:

- `LIMIT 5` **without `ORDER BY`** does not define "first five nodes" in either BFS or DFS.
- `ORDER BY sort_path` is deterministic only if path values **uniquely distinguish different rows**.
- If nodes are inserted, deleted, or moved while a user pages through results, positions shift; `OFFSET` can duplicate or skip rows across pages. Depending on requirements, use consistent snapshots, keyset pagination, or materialized sort order.
- Sorting the entire result before `LIMIT` can be expensive on large trees. Never treat `LIMIT` as a substitute for depth limits or cycle detection.

For interactive tree UIs, it is often better to **fetch only direct children on demand when the user expands a node**, rather than traversing the whole tree just to render the top rows. That still requires `ORDER BY sibling_order, node_id` for direct children.

## 14. Ordering Inside Aggregates Cannot Be Inferred from CTE Order

Not only `SELECT` output: when aggregating node names into strings or arrays, also specify ordering inside `STRING_AGG`/`ARRAY_AGG`.

Example listing **each parent's direct children** in `sibling_order`:

~~~sql
SELECT
    parent_id,
    STRING_AGG(
        node_name,
        ', ' ORDER BY sibling_order, node_id
    ) AS child_names
FROM lab_rec230_units
WHERE parent_id IS NOT NULL
GROUP BY parent_id
ORDER BY parent_id;
~~~

Sample output:

| parent_id | child_names |
| ---: | --- |
| 1 | Sales, Engineering, Operations |
| 10 | Backend, Frontend |
| 20 | Domestic, International |
| 60 | HCM, Hanoi |
| 70 | API, Data |

`ORDER BY sibling_order, node_id` **inside `STRING_AGG`** controls the order of names within each group's string. `ORDER BY parent_id` **at the end** controls the order of **group rows**. The two clauses have different scopes.

Never rely on the base table or input CTE happening to be ordered and hope `STRING_AGG` or `ARRAY_AGG` preserves it. Whenever element order inside an aggregate matters, write **`ORDER BY` inside the aggregate function itself** where supported.

## 15. Performance and Limits in Large Hierarchical Queries

A recursive query can generate large numbers of rows; sorting also requires comparing keys, paths, or `SEARCH`-generated columns.

### 15.1. Index on the Child-Lookup Key

In our example, `node_id` is the primary key, so PostgreSQL indexes lookups by ID. The recursive part, however, repeatedly looks up children via:

~~~sql
child.parent_id = walk.node_id
~~~

Foreign keys **do not automatically get an index in PostgreSQL** on `parent_id`. On sufficiently large tables, an index like this **can** help:

~~~sql
-- Illustrative DDL: run only when needed in a practice database.
CREATE INDEX lab_rec230_parent_sort_idx
ON lab_rec230_units (parent_id, sibling_order, node_id);
~~~

This index can accelerate finding a parent's children and certain sibling-ordered operations. However, it is a **physical schema change** with storage and write-maintenance costs; the optimizer will likely ignore it on a 13-row table.

### 15.2. Depth and Path Size

When building `sort_path` arrays, every level appends an element. Deeper trees mean longer paths. Copying and sorting many long arrays consumes memory and CPU.

Tailor the solution to the problem:

- If you only need **levels 0, 1, 2**, cap recursion at that depth.
- If you only need direct children of one node, a simple `WHERE parent_id = ... ORDER BY sibling_order` is simpler than a recursive CTE.
- If the tree is queried very frequently at high volume, consider materialized paths, closure tables, engine-specific extensions, or materialized views—accounting for update and consistency costs.
- For batch reporting, compute against a consistent snapshot rather than re-traversing while data changes continuously.

### 15.3. Inspecting PostgreSQL Plans

~~~sql
EXPLAIN
WITH RECURSIVE unit_walk AS (
    SELECT node_id, parent_id, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT child.node_id, child.parent_id, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT node_id, depth
FROM unit_walk
ORDER BY depth, node_id;
~~~

`EXPLAIN` shows the estimated plan; in PostgreSQL this typically includes `Recursive Union` and a work-table scan depending on plan output. It does not alter the rule that **output order is governed by `ORDER BY`**. Actual plans also depend on table size and statistics.

## 16. Differences Across SQL Database Management Systems

Not every SQL dialect supports `SEARCH`, `CYCLE`, or `INTEGER[]` arrays like PostgreSQL. Separate the **traversal concept** from **engine-specific syntax**:

| DBMS | Recursive query | BFS/DFS ordering | Notes |
| --- | --- | --- | --- |
| **PostgreSQL 14+** | `WITH RECURSIVE` | `SEARCH BREADTH FIRST`, `SEARCH DEPTH FIRST`; or manual path | Supports `CYCLE` and arrays; requires outer `ORDER BY` |
| **Older PostgreSQL** | `WITH RECURSIVE` | Build `depth` and `path` manually, sort with `ORDER BY` | `SEARCH`/`CYCLE` absent before v14 |
| **MySQL 8.0+** | `WITH RECURSIVE` | Build level/path using MySQL types and string functions | No PostgreSQL arrays or `SEARCH`; recursion capped by config |
| **SQL Server** | Recursive CTE via `WITH ... AS (...)` | Use level and path-key columns, outer `ORDER BY` | No PostgreSQL `SEARCH`; default limit 100, `OPTION (MAXRECURSION n)` |
| **SQLite** | `WITH RECURSIVE` | Can influence expansion order via `ORDER BY` in recursive-select; still sort final output | No PostgreSQL arrays; use text paths or another structure |
| **Oracle Database** | Hierarchical syntax and recursive subquery factoring | Supports `SEARCH` in supported contexts; also traditional `CONNECT BY` | Differs in CTE declaration, cycle handling, and hierarchical syntax |

In SQL Server, a depth-limited example looks like:

~~~sql
-- Illustrating T-SQL; assumes table dbo.units exists.
WITH unit_walk AS (
    SELECT node_id, parent_id, 0 AS depth
    FROM dbo.units
    WHERE node_id = 1

    UNION ALL

    SELECT child.node_id, child.parent_id, walk.depth + 1
    FROM dbo.units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
    WHERE walk.depth < 10
)
SELECT node_id, depth
FROM unit_walk
ORDER BY depth, node_id
OPTION (MAXRECURSION 100);
~~~

This is **illustrative T-SQL syntax**; it does not run directly on the PostgreSQL lesson table, nor does it address branch-ordered BFS/DFS. Depth limits are only an additional guardrail; if the real tree has more than 10 levels, `walk.depth < 10` **intentionally omits deeper levels**.

## 17. Common Mistakes When Ordering Recursive Results

| Symptom or mistake | Why it is a problem | How to fix |
| --- | --- | --- |
| Recursive CTE without `ORDER BY` assumed to return BFS | Physical execution order is not an output guarantee | Add explicit outer `ORDER BY` with meaningful keys |
| `ORDER BY node_id` to display a tree | IDs rarely match sibling order; loses branch structure | Combine `sibling_order` with a path |
| `ORDER BY depth` assuming stable intra-level order | Rows at the same depth tie | Add deterministic tie-breaker keys |
| `ORDER BY depth, sibling_order` to group children by parent | Nodes under different parents share the same order and interleave | Use `ORDER BY depth, sort_path` |
| `ORDER BY sort_path` expecting all level-1 nodes before level 2 | `sort_path` produces DFS, so deep branches precede later level-1 nodes | For BFS use `ORDER BY depth, sort_path` |
| Using `SEARCH DEPTH FIRST` without `ORDER BY dfs_order` | `SEARCH` only generates the key; it does not sort output | Add `ORDER BY dfs_order` |
| Assuming `SEARCH BREADTH FIRST BY sibling_order` groups by ancestor path | `SEARCH` BFS sorts by node/level `BY` columns directly | Use `depth, sort_path` to preserve parent grouping |
| Using `sort_path` array when siblings share `sibling_order` | Paths can tie, leaving branch order ambiguous | Enforce unique sibling order or include tie-breaker ID in each segment |
| Cyclic data with `UNION ALL` alone | Generates infinite looping paths | Use `CYCLE`, visited array, or proper bounds |
| Relying on `UNION` to stop cycles when `depth` is present | Incrementing depth makes every revisit a distinct row | Track visited nodes, not full-row deduplication alone |
| Using `LIMIT` instead of cycle detection | `ORDER BY` and other operators may still process huge sets | Control termination inside the recursive term |
| Filtering in the recursive part without considering descendants | Excluding a node also cuts off its entire subtree | Distinguish **expansion-time pruning** from **output filtering** |
| Paginating with `OFFSET` without a unique sort key | Pages can repeat or skip rows | Use deterministic sort keys; consider snapshots and concurrent writes |
| Expecting outer `ORDER BY` to order items inside an aggregate | Aggregate element order is not guaranteed without its own clause | Use `STRING_AGG(x, ... ORDER BY ...)` / `ARRAY_AGG(x ORDER BY ...)` |

## 18. Practice Exercises with Answers

Exercises use the 13-node `lab_rec230_units` table from section 2. Predict the **exact sequence of IDs**, not just row counts, before checking the answers.

### Exercise 1 — Count Nodes at Each Level

**Task:** traverse from root ID 1 and count nodes at each `depth`.

**Answer:**

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT node_id, parent_id, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT child.node_id, child.parent_id, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT depth, COUNT(*) AS node_count
FROM unit_walk
GROUP BY depth
ORDER BY depth;
~~~

Result: **level 0 has 1 node, level 1 has 3 nodes, level 2 has 5 nodes, level 3 has 4 nodes**. Total 13 nodes.

### Exercise 2 — BFS by Level Then ID

**Task:** sort shallower nodes first, breaking ties at the same level by smaller ID. Does this match the sibling order "Sales before Engineering"?

**Answer:** use `ORDER BY depth, node_id` on the recursive CTE from section 3. At level 1, the order is **10 (Engineering), 20 (Sales), 30 (Operations)**. Thus it does **not** follow the defined `sibling_order`, even though it is still a valid breadth-first order.

### Exercise 3 — DFS by Sibling Order

**Task:** retrieve the entire tree in preorder DFS (parent before children), ensuring Sales precedes Engineering.

**Answer:**

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT
        node_id, parent_id, node_name,
        0 AS depth,
        ARRAY[sibling_order]::integer[] AS sort_path
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id, child.node_name,
        walk.depth + 1,
        walk.sort_path || child.sibling_order
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SELECT node_id, node_name, depth
FROM unit_walk
ORDER BY sort_path;
~~~

ID order: **1, 20, 60, 110, 90, 40, 10, 70, 120, 100, 50, 30, 80**.

### Exercise 4 — BFS While Keeping Children Grouped by Parent Order

**Task:** shallower levels first; within the same level, children of Sales precede children of Engineering, followed by Operations.

**Answer:** use the **same CTE with `depth` and `sort_path` from Exercise 3**, changing the final clause to:

~~~sql
ORDER BY depth ASC, sort_path ASC;
~~~

ID order: **1, 20, 10, 30, 60, 40, 70, 50, 80, 110, 90, 120, 100**. Leading with `depth` enforces breadth-first levels; `sort_path` preserves branch order.

### Exercise 5 — PostgreSQL `SEARCH DEPTH FIRST`

**Task:** use `SEARCH` instead of manually building `sort_path` to return DFS order by sibling order.

**Answer:**

~~~sql
WITH RECURSIVE unit_walk (
    node_id, parent_id, node_name, sibling_order
) AS (
    SELECT node_id, parent_id, node_name, sibling_order
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT
        child.node_id, child.parent_id,
        child.node_name, child.sibling_order
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
)
SEARCH DEPTH FIRST BY sibling_order, node_id SET dfs_order
SELECT node_id, node_name
FROM unit_walk
ORDER BY dfs_order;
~~~

The ID sequence matches Exercise 3. `SEARCH` builds `dfs_order`, and we **sort by that column** in the outer query. This syntax requires PostgreSQL 14 or newer.

### Exercise 6 — Why Can BFS with `SEARCH` Interleave Branches?

**Question:** with `SEARCH BREADTH FIRST BY sibling_order, node_id SET bfs_order`, at level 2 will Domestic and International necessarily appear next to each other?

**Answer:** **no**. Within level 2, the BFS key prioritizes each node's own `sibling_order`: Domestic (1), Backend (1), Support (1), then International (2), Frontend (2), tie-broken by ID within each order group. Thus Sales's children interleave with children of other parents. To keep parent groups together, use `ORDER BY depth, sort_path`.

### Exercise 7 — Limiting the Tree at Level 2

**Task:** generate only nodes with `depth <= 2`, without expanding to level 3.

**Answer:**

~~~sql
WITH RECURSIVE unit_walk AS (
    SELECT node_id, parent_id, 0 AS depth
    FROM lab_rec230_units
    WHERE node_id = 1

    UNION ALL

    SELECT child.node_id, child.parent_id, walk.depth + 1
    FROM lab_rec230_units AS child
    JOIN unit_walk AS walk
        ON child.parent_id = walk.node_id
    WHERE walk.depth < 2
)
SELECT node_id, depth
FROM unit_walk
ORDER BY depth, node_id;
~~~

There are **9 nodes**: 1 root + 3 level-1 nodes + 5 level-2 nodes. `walk.depth < 2` is evaluated when deciding whether to expand children from the current node.

### Exercise 8 — Numbering Rows in DFS Order

**Task:** add a 1-based `position` column in DFS order for all nodes in the tree.

**Answer:** use the `unit_walk` CTE with `sort_path` from Exercise 3 and:

~~~sql
SELECT
    ROW_NUMBER() OVER (ORDER BY sort_path) AS position,
    node_id,
    node_name
FROM unit_walk
ORDER BY position;
~~~

First rows: position 1 is Company, 2 is Sales, 3 is Domestic, 4 is HCM. `position` is **presentation order** and must never replace `node_id` as a key.

### Exercise 9 — Fetching the Second Page of the DFS List

**Task:** with 5 nodes per page, retrieve page 2 in DFS order on the fixed dataset.

**Answer:** use the `unit_walk` CTE with `sort_path` from Exercise 3, plus:

~~~sql
SELECT node_id, node_name
FROM unit_walk
ORDER BY sort_path
LIMIT 5 OFFSET 5;
~~~

Resulting IDs: **40, 10, 70, 120, 100** (International, Engineering, Backend, API, Data). Never omit `ORDER BY sort_path` if pages must follow "next in DFS order."

### Exercise 10 — Detecting and Preventing Cycles in a Graph

**Task:** a graph has edges `1→2`, `2→3`, `3→1`, and `2→4`. Why can plain `UNION ALL` fail to terminate? Write a way to avoid revisiting nodes along the same path.

**Answer:** without remembering visited nodes, `1 → 2 → 3 → 1 → 2 → ...` keeps generating rows. You can use PostgreSQL 14+'s `CYCLE node_id SET is_cycle USING cycle_path` as in section 11, or a `visited_ids` array with:

~~~sql
WHERE NOT (e.to_id = ANY(w.visited_ids))
~~~

in the recursive term. `ORDER BY` cannot stop loops because it does not change edge expansion rules.

### Exercise 11 — Changing Sibling Order While Keeping IDs Intact

**Task:** if the business swaps Engineering to position 1 and Sales to position 2, which orderings change? Do `node_id`s need to change?

**Answer:** both DFS and `sort_path`-based BFS orders **update to match the new sibling positions**; Engineering and its entire branch precede Sales in DFS. In BFS, both remain at level 1 while their branch order swaps. **You do not need—and should not—change `node_id` just for sorting.** Update `sibling_order` cleanly while respecting the unique constraint, such as inside a transaction using a temporary non-colliding value strategy if updating live rows.

## 19. Summary Reference

| Goal | PostgreSQL approach |
| --- | --- |
| Retrieve tree nodes | `WITH RECURSIVE` with anchor and recursive terms |
| Track node level | Compute `depth`, root = 0, child = `depth + 1` |
| Level-order BFS without parent grouping | `ORDER BY depth, ...` with appropriate tie-breaker |
| Level-order BFS **preserving** parent branch order | Build `sort_path` then `ORDER BY depth, sort_path` |
| Preorder DFS by sibling order | Build `sort_path` then `ORDER BY sort_path` |
| DFS using built-in syntax | `SEARCH DEPTH FIRST BY ... SET dfs_order`, then `ORDER BY dfs_order` |
| BFS using built-in syntax | `SEARCH BREADTH FIRST BY ... SET bfs_order`, then `ORDER BY bfs_order` |
| Render indented tree | `REPEAT('  ', depth) || node_name` combined with DFS order |
| Prevent overly deep expansion | Depth-limiting predicate inside the **recursive term** |
| Detect / block cycles | `CYCLE` or per-path visited-node tracking |
| Ordered pagination | Deterministic `ORDER BY` before `LIMIT/OFFSET`; watch concurrent data edits |

The most important principle is separating two concepts: **the recursive query determines which nodes are found**, while **the sort key determines the order in which they appear**. For BFS, lead with `depth`; for DFS, lead with **the path from the root**. When sibling order or parent-branch grouping also matters, encode that rule directly into the path or `SEARCH` columns. Doing so gives you clean, reproducible hierarchical output on a fixed data state without depending on accidental SQL execution order.
