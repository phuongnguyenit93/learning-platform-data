# Depth Limits, Column Types, and Result Size

**Recursive queries** in SQL are commonly used to traverse hierarchical structures such as departments, product categories, management chains, dependency graphs, or graph edges. **`WITH RECURSIVE`** allows rows from a previous step to be used to find rows in the next step until no rows remain to expand.

That exact ability to keep expanding is what separates recursive queries from ordinary queries in terms of **resources and safety**. A SQL query can be syntactically valid yet generate millions of rows due to branching; loop forever on a cycle; or fail because a derived column's data type cannot hold an ever-growing path.

This lesson focuses on three questions:

1. **Depth limits:** how do you stop after a fixed number of levels, avoid off-by-one errors, and detect truncated results?
2. **Column types:** how must data types in the anchor and recursive parts align, and how do you handle path strings, depth counters, and visited-node arrays?
3. **Result size:** why is a depth cap alone insufficient to control row count, and which strategies prevent result explosion?

This lesson belongs to the **Recursive Queries** chapter of the **Database SQL** module. The main hands-on examples use **PostgreSQL 15+**, with two independent temporary datasets. Comparison sections cover **SQL Server**, **MySQL 8.0**, **SQLite**, and **Oracle Database**; each engine differs in syntax and limit mechanisms.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how the **anchor member** and **recursive member** work together in a recursive CTE.
2. Place **WHERE w.depth < max_depth** in the right position to cap depth.
3. Distinguish **expansion steps** from **displayed levels**, avoiding off-by-one overshoots.
4. Detect and avoid **cycles** using path arrays or PostgreSQL's **CYCLE** feature.
5. Choose appropriate data types for **depth**, **path_text**, **path_ids**, identifiers, and derived sums.
6. Understand the difference between **LIMIT in the outer SELECT** and **stopping conditions in the recursive member**.
7. Estimate row-count explosion when each node branches into multiple children.
8. Control cost using filtering, indexes, timeouts, result caps, and query design.
9. Translate recursion-limit syntax between PostgreSQL, SQL Server, MySQL, and SQLite without mixing up engine-specific settings.

## 2. Reviewing the WITH RECURSIVE Mechanism

A typical recursive CTE has two parts:

~~~sql
WITH RECURSIVE walk AS (
    -- Anchor part: starting rows.
    SELECT ...

    UNION ALL

    -- Recursive part: find new rows from existing rows.
    SELECT ...
    FROM some_table AS next_node
    JOIN walk AS previous_step
        ON ...
    WHERE ...
)
SELECT ...
FROM walk;
~~~

The **anchor** selects starting rows; the **recursive member** uses intermediate results to produce new rows. In PostgreSQL, the iterative execution model works as follows:

~~~text
Anchor: produces initial row set
       │
       ▼
Working set: rows produced in the current iteration
       │
       ▼
Recursive member: expands to next rows
       │
       ├── New rows found? ──► feed them into next iteration
       │
       └── No new rows ──► terminate
                              │
                              ▼
                     Combined iteration output
~~~

With **UNION ALL**, generated rows are not automatically deduplicated. A query can regenerate the same node multiple times either because multiple paths reach it or because a cycle loops back to a previously visited node.

**Termination conditions are part of query design**, not just performance tuning. On cyclic data, an unconstrained recursive member can keep producing rows without ever reaching "no new rows."

### Minimal Example: Counting from 1 to 5

~~~sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 5
)
SELECT n
FROM numbers
ORDER BY n;
~~~

Result: **1, 2, 3, 4, 5**. When `n = 5`, `n < 5` evaluates to FALSE, so `n = 6` is not generated. The `WHERE` in the recursive member **prevents generating the next row**; it does not merely hide row 6 from the output.

## 3. Practice Data: Organizational Unit Tree

Create a temporary table **demo_org_units**. Each unit has **unit_id**, parent unit ID **parent_id**, and **unit_name**. A root unit has `parent_id = NULL`.

~~~sql
CREATE TEMP TABLE demo_org_units (
    unit_id   INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES demo_org_units(unit_id),
    unit_name TEXT NOT NULL,
    CHECK (unit_id IS DISTINCT FROM parent_id)
);

INSERT INTO demo_org_units (unit_id, parent_id, unit_name)
VALUES
    ( 1, NULL, 'Company'),
    ( 2,    1, 'Sales'),
    ( 3,    1, 'Engineering'),
    ( 4,    2, 'Online Channel'),
    ( 5,    2, 'Offline Channel'),
    ( 6,    3, 'Platform'),
    ( 7,    4, 'Data Team'),
    ( 8,    7, 'Pipeline'),
    ( 9, NULL, 'Representative Office'),
    (10,    9, 'Administration');
~~~

Tree diagram:

~~~text
1 Company                         9 Representative Office
├── 2 Sales                       └── 10 Administration
│   ├── 4 Online Channel
│   │   └── 7 Data Team
│   │       └── 8 Pipeline
│   └── 5 Offline Channel
└── 3 Engineering
    └── 6 Platform
~~~

In this diagram, **1 and 9** are two independent roots. Each row has at most **one parent**, while a parent row can have **multiple children**.

Inspect the data:

~~~sql
SELECT unit_id, parent_id, unit_name
FROM demo_org_units
ORDER BY unit_id;
~~~

> Temporary tables exist only for the current database connection session. To re-run `CREATE TEMP TABLE` in the same session, start a new session or drop this temporary table first. Do not alter live business tables.

## 4. Computing Depth: Root = 0, Direct Child = 1

Our convention:

- The starting unit (traversal root) has **depth = 0**.
- Direct children of the root have **depth = 1**.
- Grandchildren have **depth = 2**, and so on.

Query:

~~~sql
WITH RECURSIVE org_walk (
    unit_id, parent_id, unit_name, depth
) AS (
    SELECT
        u.unit_id,
        u.parent_id,
        u.unit_name,
        0 AS depth
    FROM demo_org_units AS u
    WHERE u.unit_id = 1

    UNION ALL

    SELECT
        c.unit_id,
        c.parent_id,
        c.unit_name,
        w.depth + 1
    FROM demo_org_units AS c
    JOIN org_walk AS w
        ON c.parent_id = w.unit_id
)
SELECT unit_id, parent_id, unit_name, depth
FROM org_walk
ORDER BY depth, unit_id;
~~~

On this **acyclic tree**, the query returns **8 rows** under root unit 1:

| unit_id | unit_name | depth |
| ---: | --- | ---: |
| 1 | Company | 0 |
| 2 | Sales | 1 |
| 3 | Engineering | 1 |
| 4 | Online Channel | 2 |
| 5 | Offline Channel | 2 |
| 6 | Platform | 2 |
| 7 | Data Team | 3 |
| 8 | Pipeline | 4 |

Units 9 and 10 do not appear because they belong to another tree and traversal starts at **unit_id = 1**.

**Note on depth:** depth is a **query-computed value**, not a required column stored in the table. Some projects set root = 1 instead of 0. Both conventions work, provided you stay consistent when writing depth limits and interpreting reports.

## 5. Limiting Depth Directly Inside the Recursive Member

To display only **the root and descendants up to 2 edges deep**, write:

~~~sql
WITH RECURSIVE org_walk(unit_id, parent_id, unit_name, depth) AS (
    SELECT
        unit_id, parent_id, unit_name, 0 AS depth
    FROM demo_org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        c.unit_id,
        c.parent_id,
        c.unit_name,
        w.depth + 1
    FROM demo_org_units AS c
    JOIN org_walk AS w
        ON c.parent_id = w.unit_id
    WHERE w.depth < 2
)
SELECT unit_id, unit_name, depth
FROM org_walk
ORDER BY depth, unit_id;
~~~

Result consists of **6 rows** across levels 0, 1, and 2:

~~~text
depth 0: 1
depth 1: 2, 3
depth 2: 4, 5, 6
~~~

There are no depth-3 rows because the recursive member **cannot expand from any row already at depth = 2**.

### 5.1. Why Does `WHERE w.depth < 2` Still Generate `depth = 2`?

In the recursive member, the predicate is checked on **parent row `w`** before `w.depth + 1` generates the child row.

| Parent row depth | `w.depth < 2` | Generates child? | Child depth if generated |
| ---: | --- | --- | ---: |
| 0 | TRUE | Yes | 1 |
| 1 | TRUE | Yes | 2 |
| 2 | FALSE | No | — |

Therefore, under the zero-based root convention, the standard formula is:

~~~sql
WHERE w.depth < max_depth
~~~

so the result reaches **at most depth = max_depth**.

### 5.2. The Off-by-One Trap

If you write:

~~~sql
WHERE w.depth <= 2
~~~

even rows at `depth = 2` get expanded, generating **`depth = 3`**. On the sample data, unit 7 appears. This is a very common **off-by-one** mistake when depth increments inside the recursive member.

If you prefer **root = level 1**, start with `depth = 1` and adjust the limit consistently. For instance, max level 3 with root = 1 also uses `WHERE w.depth < 3`, though it traverses only 2 edges.

### 5.3. Limiting Inside the Recursive Member Differs from Filtering After Recursion

These two approaches do not have the same resource behavior:

~~~sql
-- Approach A: limit during row generation, suitable for capping depth.
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0
    UNION ALL
    SELECT c.unit_id, w.depth + 1
    FROM demo_org_units AS c
    JOIN walk AS w ON c.parent_id = w.node_id
    WHERE w.depth < 2
)
SELECT * FROM walk;
~~~

~~~sql
-- Approach B: filter results only after recursion is defined.
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0
    UNION ALL
    SELECT c.unit_id, w.depth + 1
    FROM demo_org_units AS c
    JOIN walk AS w ON c.parent_id = w.node_id
)
SELECT *
FROM walk
WHERE depth <= 2;
~~~

Approach B **places no stopping condition inside the recursive part**. While an optimizer might push down certain predicates in specific plans, **never treat a `WHERE` in the outer `SELECT` as a safety cap on recursion iterations**. On cyclic graphs in particular, a filter that only hides outer rows will not guarantee termination.

**Practical rule:** depth-limiting conditions must live **inside the branch that generates subsequent rows**.

## 6. Checking Whether Results Were Truncated

Depth limits are not purely technical; they also change **report semantics**. Capping at `depth = 2` might lead readers to think the tree under root 1 has only 6 units, when in fact units 7 and 8 exist below it.

You can flag rows sitting on the **depth boundary** that still have children:

~~~sql
WITH RECURSIVE org_walk(unit_id, parent_id, depth) AS (
    SELECT unit_id, parent_id, 0 AS depth
    FROM demo_org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT c.unit_id, c.parent_id, w.depth + 1
    FROM demo_org_units AS c
    JOIN org_walk AS w ON c.parent_id = w.unit_id
    WHERE w.depth < 2
)
SELECT
    w.unit_id,
    w.depth,
    EXISTS (
        SELECT 1
        FROM demo_org_units AS c
        WHERE c.parent_id = w.unit_id
    ) AS has_children,
    CASE
        WHEN w.depth = 2
         AND EXISTS (
             SELECT 1
             FROM demo_org_units AS c
             WHERE c.parent_id = w.unit_id
         )
        THEN 'Unexpanded child branch remains'
        ELSE NULL
    END AS depth_warning
FROM org_walk AS w
ORDER BY w.depth, w.unit_id;
~~~

At `depth = 2`, **unit 4** has child unit 7, so it receives the unexpanded-branch warning. Units 5 and 6 have no children, so they receive no warning.

When displaying results to users, distinguish:

- **No descendants:** the tree genuinely ends here.
- **Descendants exist beyond the depth limit:** the output is only a **partial slice** of the tree.
- **Aborted by timeout or error:** never silently present truncated output as a complete tree.

In a parent–child tree, `EXISTS` checking for direct children in the table suffices for this warning. In a multi-edge graph with complex edge filters, "expandable nodes remain" must check **edges satisfying those exact filters**, not just any edge.

## 7. Multi-Root Trees: Depth Limits Apply per Path

To traverse **all root units**:

~~~sql
WITH RECURSIVE org_walk (
    root_id, unit_id, parent_id, unit_name, depth
) AS (
    SELECT
        u.unit_id AS root_id,
        u.unit_id,
        u.parent_id,
        u.unit_name,
        0 AS depth
    FROM demo_org_units AS u
    WHERE u.parent_id IS NULL

    UNION ALL

    SELECT
        w.root_id,
        c.unit_id,
        c.parent_id,
        c.unit_name,
        w.depth + 1
    FROM org_walk AS w
    JOIN demo_org_units AS c
        ON c.parent_id = w.unit_id
    WHERE w.depth < 2
)
SELECT root_id, unit_id, unit_name, depth
FROM org_walk
ORDER BY root_id, depth, unit_id;
~~~

Output includes:

- Root 1: units **1, 2, 3, 4, 5, 6** (depths 0–2).
- Root 9: units **9, 10** (depths 0–1).

`root_id` preserves "which tree does this unit belong to?" When multiple roots exist, `w.depth < 2` applies independently along each path starting from each root—it is not a single global iteration counter across the whole statement.

In a **general graph**, the same node can be reached from multiple roots or branches. The result may contain multiple rows with the same `node_id` and different `root_id`/`path`, which may be intentional or a source of large output size.

## 8. Cycles: Why a Depth Limit Is Not a Complete Solution

A **cycle** occurs when a path returns to a node already on that same path:

~~~text
2 ──► 4 ──► 2 ──► 4 ──► ...
~~~

If the recursive member keeps following outgoing edges with `UNION ALL`, those two nodes keep generating rows at every level. A depth cap stops it after a fixed number of steps, yet still produces **repeated copies of the loop** and misrepresents the traversable node set.

### 8.1. Creating a Sample Graph with Cycles and Multiple Paths

Use a separate edge table **demo_graph_edges** without modifying the org tree:

~~~sql
CREATE TEMP TABLE demo_graph_edges (
    from_id INTEGER NOT NULL,
    to_id   INTEGER NOT NULL,
    PRIMARY KEY (from_id, to_id)
);

INSERT INTO demo_graph_edges(from_id, to_id)
VALUES
    (1, 2),
    (1, 3),
    (2, 4),
    (3, 4),
    (3, 6),
    (4, 2),
    (4, 5);
~~~

Diagram:

~~~text
    1
   / \
  2   3 ───► 6
  │   │
  ▼   ▼
  4 ◄─┘
  │ \
  │  └──► 5
  └──► 2  (returns to node 2, forming cycle 2 → 4 → 2)
~~~

Both paths **1 → 2 → 4** and **1 → 3 → 4** reach node 4. Meanwhile, edge `4 → 2` forms a cycle with `2 → 4`.

### 8.2. Capped by Depth Yet Still Looping

~~~sql
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0

    UNION ALL

    SELECT e.to_id, w.depth + 1
    FROM walk AS w
    JOIN demo_graph_edges AS e
        ON e.from_id = w.node_id
    WHERE w.depth < 5
)
SELECT node_id, depth
FROM walk
ORDER BY depth, node_id;
~~~

This stops thanks to **depth < 5**, yet generates looping paths like **1 → 2 → 4 → 2 → 4**. "Stopping" does not mean the rows represent valid simple paths without repeated nodes.

Without a depth cap or cycle protection, `2 ↔ 4` causes unbounded row generation. **Never test an unbounded recursive query on data known to contain cycles**, especially in shared environments.

## 9. Preventing Cycles with a Per-Path Visited Node List

In PostgreSQL, you can store an **`INTEGER[]` array** recording `node_id`s along the path. Before adding the next node, verify it **has not yet appeared in the array**.

~~~sql
WITH RECURSIVE paths(node_id, depth, path_ids) AS (
    SELECT
        1 AS node_id,
        0 AS depth,
        ARRAY[1]::INTEGER[] AS path_ids

    UNION ALL

    SELECT
        e.to_id,
        p.depth + 1,
        p.path_ids || e.to_id
    FROM paths AS p
    JOIN demo_graph_edges AS e
        ON e.from_id = p.node_id
    WHERE p.depth < 5
      AND NOT (e.to_id = ANY(p.path_ids))
)
SELECT node_id, depth, path_ids
FROM paths
ORDER BY depth, path_ids;
~~~

Explanation:

1. Anchor starts at `node_id = 1`, `depth = 0`, `path_ids = {1}`.
2. On each expansion, append `to_id` to `path_ids`.
3. `e.to_id = ANY(p.path_ids)` checks whether the next node is already on the path.
4. `NOT (...)` permits expansion only if the next node **has not appeared yet**.
5. `p.depth < 5` remains as a **separate depth budget**.

Thus `1 → 2 → 4 → 2` is blocked when attempting to revisit 2. However, node 4 still appears along **two valid distinct paths**:

~~~text
1 → 2 → 4
1 → 3 → 4
~~~

**Preventing cycles within each path does not mean returning each `node_id` only once overall.** If the business wants only the reachable node set rather than all paths, choose a different representation and deduplication strategy.

### 9.1. Why Not Use `NOT EXISTS` on the CTE Result to Track "Visited"?

In PostgreSQL, the recursive member has specific rules restricting how the recursive CTE can be referenced; you cannot treat a global "all nodes visited across all iterations" set as a mutable global variable. The `path_ids` array holds **per-path** state for local cycle checking.

If you need global deduplication by **`node_id` across the whole graph**, a simple way to answer **reachability only** is `UNION` on a single `node_id` column, as in section 11. For very large graphs, application-level traversal or dedicated state tables may fit better.

### 9.2. Path Arrays Have a Cost Too

Every result row carries an array proportional to path length. At large depths, arrays consume significant memory and copying overhead. Therefore:

- Store only the **identifiers needed** for cycle detection.
- Keep a **sensible depth limit** even with cycle blocking.
- Omit `path_ids` from output rows if the application only needs `node_id`.
- Account for branching factor and total valid path count, not just single-path length.

## 10. PostgreSQL CYCLE: Built-In Cycle Detection Syntax

PostgreSQL **14+** supports the **CYCLE** clause for recursive CTEs. It automatically builds path tracking and a flag marking cycle-closing rows.

~~~sql
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0

    UNION ALL

    SELECT e.to_id, w.depth + 1
    FROM walk AS w
    JOIN demo_graph_edges AS e
        ON e.from_id = w.node_id
    WHERE w.depth < 5
)
CYCLE node_id SET is_cycle USING cycle_path
SELECT
    node_id,
    depth,
    is_cycle
FROM walk
ORDER BY depth, node_id, is_cycle;
~~~

`CYCLE node_id SET is_cycle USING cycle_path` tells PostgreSQL to track cycles by `node_id`. A row closing a loop is flagged in `is_cycle`, and PostgreSQL stops expanding from flagged rows.

If you only want rows **that do not close a cycle**, filter in the outer `SELECT`:

~~~sql
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0
    UNION ALL
    SELECT e.to_id, w.depth + 1
    FROM walk AS w
    JOIN demo_graph_edges AS e
        ON e.from_id = w.node_id
    WHERE w.depth < 5
)
CYCLE node_id SET is_cycle USING cycle_path
SELECT node_id, depth
FROM walk
WHERE NOT is_cycle
ORDER BY depth, node_id;
~~~

**Both guards still serve distinct purposes:**

- **CYCLE** prevents a path from looping back over a node already on that path.
- **depth < 5** caps **path length**, even when the graph has no cycles.

In multi-branch graphs, `CYCLE` does not guarantee one row per node in the output: node 4 can still be reached via two valid paths. Do not treat `CYCLE` as a global `DISTINCT` filter.

### 10.1. Multi-Column Cycle Keys

If a node is identified by **`(tenant_id, node_id)`** rather than `node_id` alone, include **all identity components** in cycle checking. Tracking only `node_id` can falsely treat identical IDs in two different tenants as the same node. Conversely, adding a step-varying field like `depth` to the cycle key prevents revisited nodes at new depths from being recognized as duplicates.

Choose `CYCLE` columns to match **the true node identity in your graph**.

## 11. UNION vs. UNION ALL in Recursive Queries

**UNION ALL** keeps all generated rows. **UNION** removes rows that match identically across **all CTE columns** when combining iterations.

When you only need a **list of reachable `node_id`s**, a CTE projecting **only `node_id`** can use `UNION`:

~~~sql
WITH RECURSIVE reachable(node_id) AS (
    SELECT 1

    UNION

    SELECT e.to_id
    FROM reachable AS r
    JOIN demo_graph_edges AS e
        ON e.from_id = r.node_id
)
SELECT node_id
FROM reachable
ORDER BY node_id;
~~~

Result: nodes **1, 2, 3, 4, 5, 6**, each once. With only `node_id` and a finite graph, `UNION` deduplication terminates once no new `node_id`s are found.

However, if you add `depth` to the output:

~~~sql
-- Risk illustration; do not run unboundedly on a cyclic graph.
WITH RECURSIVE reachable(node_id, depth) AS (
    SELECT 1, 0

    UNION

    SELECT e.to_id, r.depth + 1
    FROM reachable AS r
    JOIN demo_graph_edges AS e
        ON e.from_id = r.node_id
)
SELECT * FROM reachable;
~~~

rows **(2,1)**, **(2,3)**, and **(2,5)** differ because `depth` differs. `UNION` **no longer reliably eliminates cycles**; rows can keep generating with ever-increasing depth.

**Takeaway:** `UNION` is not a universal "enable loop protection" switch for recursive CTEs. It only removes **exact duplicates across all columns**. When carrying `path`, `depth`, or per-step attributes, use another stopping mechanism.

## 12. How Are Column Types Determined in a Recursive CTE?

In a recursive CTE, both sides of `UNION ALL` must have the **same number of columns**, and data types at each position must be compatible per DBMS rules.

Example:

~~~sql
WITH RECURSIVE numbers(n, depth) AS (
    SELECT
        1::INTEGER,
        0::INTEGER

    UNION ALL

    SELECT
        n + 1,
        depth + 1
    FROM numbers
    WHERE depth < 5
)
SELECT n, depth
FROM numbers
ORDER BY depth;
~~~

Here:

- Anchor returns **two integer columns**.
- Recursive member also returns **two integer columns**.
- Names `n` and `depth` can be declared in the column list after the CTE name.

It is structurally invalid if the anchor returns two columns and the recursive member returns three. Incompatible types across the two branches also fail at parse/analysis time.

### 12.1. Choosing a Bounded `depth` Type with Clear Intent

For typical trees, **`INTEGER`** suffices since valid depths are tiny compared to the integer range. Use **`BIGINT`** if large counters are required:

~~~sql
WITH RECURSIVE numbers(n, depth) AS (
    SELECT
        1::BIGINT,
        0::BIGINT

    UNION ALL

    SELECT n + 1, depth + 1
    FROM numbers
    WHERE depth < 10
)
SELECT * FROM numbers
ORDER BY depth;
~~~

**`BIGINT` does not solve infinite recursion.** It merely expands the representable range before overflow. Without a stopping condition, a CTE can exhaust system resources long before reaching `BIGINT` limits.

### 12.2. Aggregated Numeric Columns May Need Different Precision Than Keys

A CTE summing weights along a path may carry **`running_total`**. Do not use too small an integer type when accumulated weights can grow large, and do not switch to `FLOAT` for exact monetary calculations:

~~~sql
WITH RECURSIVE steps(depth, running_amount) AS (
    SELECT
        0::INTEGER,
        0::NUMERIC(18, 2)

    UNION ALL

    SELECT
        depth + 1,
        running_amount + 250000::NUMERIC(18, 2)
    FROM steps
    WHERE depth < 5
)
SELECT depth, running_amount
FROM steps
ORDER BY depth;
~~~

Result grows from 0 to **1,250,000** after 5 steps, preserving exact `NUMERIC` currency precision. In production, choose **precision and scale** for your domain and calculations rather than copying sample values.

### 12.3. NULL in the Anchor Should Have an Explicit Type When Possible

Suppose you add a note or initially unknown path column:

~~~sql
SELECT
    unit_id,
    NULL::TEXT AS note_text
FROM demo_org_units
WHERE unit_id = 1;
~~~

**`NULL::TEXT`** explicitly states the result is `NULL` **of type `TEXT`**. In `UNION` queries and recursive CTEs, explicit casting avoids unexpected type inference; exact strictness varies by SQL dialect.

## 13. String Path Types: Avoiding Length Overflow and Mis-Concatenation

A common requirement is displaying **the path from root to node**:

~~~text
Company / Sales / Online Channel / Data Team / Pipeline
~~~

In PostgreSQL, you can use **`TEXT`** right in the anchor:

~~~sql
WITH RECURSIVE org_paths (
    unit_id, parent_id, depth, path_text
) AS (
    SELECT
        unit_id,
        parent_id,
        0 AS depth,
        unit_name::TEXT AS path_text
    FROM demo_org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        c.unit_id,
        c.parent_id,
        p.depth + 1,
        p.path_text || ' / ' || c.unit_name
    FROM demo_org_units AS c
    JOIN org_paths AS p ON c.parent_id = p.unit_id
    WHERE p.depth < 4
)
SELECT unit_id, depth, path_text
FROM org_paths
ORDER BY depth, unit_id;
~~~

For `unit_id = 8`, the final path is:

~~~text
Company / Sales / Online Channel / Data Team / Pipeline
~~~

In PostgreSQL, **`TEXT`** has no small fixed cap like `VARCHAR(20)`; nevertheless, very long strings still consume memory, temp storage, network bandwidth, and CPU. Never assume "unbounded `TEXT`" means **result size is unlimited and free**.

### 13.1. Too-Short `VARCHAR(n)` Can Break Recursion

If the anchor produces a `VARCHAR` value with too short a length limit, appending names in the recursive member can exceed that limit. The DBMS may raise a length/type error, or silently truncate strings under certain modes/versions.

PostgreSQL example explicitly casting to a bounded type:

~~~sql
-- Illustrating the idea only; capping paths at 20 characters is not recommended.
SELECT CAST('Company / Sales / Online Channel' AS VARCHAR(20));
~~~

In PostgreSQL, an **explicit `CAST` to `VARCHAR(20)`** truncates excess characters per explicit-cast rules, whereas assigning into a `VARCHAR(20)` column can raise an error. Never rely on truncation casts to "solve" long paths.

**Choose types based on expected maximum string size** and overflow handling policy. Display paths may warrant a different application-level cap than internal path keys.

### 13.2. PostgreSQL `TEXT` vs. String Types in Other Engines

- **PostgreSQL:** `TEXT` or unbounded `VARCHAR` is usually convenient for `path_text`.
- **MySQL:** recursive CTE column types are **inferred from the anchor**; you normally need to `CAST` the anchor to a wide enough length before using `CONCAT` in the recursive member.
- **SQL Server:** anchor and recursive member must return **strictly matching** column types, including string lengths and Unicode attributes where relevant. Cast both sides explicitly to the same type.
- **SQLite:** typing is more flexible, though string data remains subject to practical size and resource limits.

### 13.3. Arrays Work Best for Cycle Checks; Strings Work Best for Display

`path_text` provides a readable display path, yet is unreliable for checking whether a `node_id` has been visited:

~~~text
1 / 12
11 / 2
~~~

With naive substring searches, one node ID can match inside another, or delimiter characters may appear in the data.

In PostgreSQL, **`ARRAY[unit_id]::INTEGER[]`** and **`= ANY(path_ids)`** provide a clean check for whether a node ID is already on the current path. For UI output, you can carry both `path_ids` and `path_text`, keeping in mind that carrying both increases row width.

## 14. Dialect Column-Type Constraints: MySQL and SQL Server Examples

This detail is critical when porting the same recursive query across DBMSs.

### 14.1. MySQL 8.0: The Anchor Determines Output Column Types

In MySQL, **recursive CTE column types are inferred from the non-recursive part (anchor)**. If the anchor produces a short string while the recursive member appends more names, later values can exceed the inferred length.

Example for **MySQL 8.0**, assuming `org_units` has `unit_id`, `parent_id`, `unit_name`:

~~~sql
WITH RECURSIVE org_paths AS (
    SELECT
        unit_id,
        parent_id,
        0 AS depth,
        CAST(unit_name AS CHAR(500)) AS path_text
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        c.unit_id,
        c.parent_id,
        p.depth + 1,
        CONCAT(p.path_text, ' / ', c.unit_name)
    FROM org_units AS c
    JOIN org_paths AS p ON c.parent_id = p.unit_id
    WHERE p.depth < 10
)
SELECT unit_id, depth, path_text
FROM org_paths;
~~~

**`CAST(unit_name AS CHAR(500))`** in the anchor declares a wider buffer for the path string. 500 is only illustrative; size it based on name lengths and expected depth. If a path exceeds the chosen length, the query can raise a truncation error or behave per SQL mode, so **`CAST` does not replace depth limits and string-length control**.

Do not use PostgreSQL's `unit_name::TEXT` syntax verbatim in MySQL; cast syntax differs.

### 14.2. SQL Server: Anchor and Recursive Member Types Must Match

In SQL Server, recursive CTEs do not use the **`RECURSIVE`** keyword like PostgreSQL:

~~~sql
;WITH org_paths(unit_id, parent_id, depth, path_text) AS (
    SELECT
        unit_id,
        parent_id,
        CAST(0 AS INT),
        CAST(unit_name AS NVARCHAR(500))
    FROM dbo.org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        c.unit_id,
        c.parent_id,
        p.depth + 1,
        CAST(
            p.path_text + N' / ' + c.unit_name
            AS NVARCHAR(500)
        )
    FROM dbo.org_units AS c
    JOIN org_paths AS p ON c.parent_id = p.unit_id
    WHERE p.depth < 10
)
SELECT unit_id, depth, path_text
FROM org_paths
OPTION (MAXRECURSION 100);
~~~

Points to remember:

- **`NVARCHAR(500)`** is declared consistently on both branches, suitable for Unicode text.
- SQL Server uses **`+`** for string concatenation here, not PostgreSQL's **`||`** operator.
- **`OPTION (MAXRECURSION 100)`** is a SQL Server execution limit placed on the **outermost `SELECT`**, never inside the CTE definition.
- `dbo.org_units` is a hypothetical SQL Server table; do not run this snippet directly against PostgreSQL's temporary table from section 3.

SQL Server raises an error if corresponding column types in the anchor and recursive member do not match; consistent `CAST`ing prevents length and Unicode mismatches.

## 15. DBMS Recursion Limits Do Not Replace Business Conditions

Distinguish two kinds of limits:

1. **Semantic/depth limits chosen by the SQL author:** e.g., traversing at most depth 4 from the root via **`WHERE w.depth < 4`**.
2. **Engine safety caps:** e.g., SQL Server aborting when exceeding **`MAXRECURSION`**, or MySQL's recursion-depth system variable.

A query can be aborted at a technical limit even when valid data still has more levels. Never mistake that for a complete report. Engine caps reduce operational risk; business limits define **intended data scope**.

### 15.1. PostgreSQL

PostgreSQL has no SQL Server-style **`OPTION (MAXRECURSION n)`** syntax. Instead, authors typically use:

~~~sql
WHERE w.depth < 10
~~~

in the recursive member, paired with **`CYCLE`/path checks**, plus session/transaction execution limits like **`statement_timeout`** to protect resources.

Example running safely inside a practice transaction:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '5s';

WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0
    UNION ALL
    SELECT e.to_id, w.depth + 1
    FROM walk AS w
    JOIN demo_graph_edges AS e ON e.from_id = w.node_id
    WHERE w.depth < 5
)
SELECT COUNT(*) AS result_rows
FROM walk;

COMMIT;
~~~

**`SET LOCAL`** applies only within the current transaction. If a statement times out, the transaction enters an aborted state and requires **`ROLLBACK`** instead of `COMMIT` to finish cleanly. Five seconds is an example, not a universal default for every system.

**`statement_timeout` stops queries from running past a time budget**, but never replaces a provably correct business termination condition.

### 15.2. SQL Server: MAXRECURSION

SQL Server defaults to **100 recursion levels** for recursive queries. You can specify the query hint:

~~~sql
OPTION (MAXRECURSION 200)
~~~

capping recursion at **200** levels under SQL Server rules. Valid values range from **0 to 32767**; **`0`** means **no `MAXRECURSION` cap**, not "disallow recursion."

Example:

~~~sql
;WITH n(x) AS (
    SELECT 1
    UNION ALL
    SELECT x + 1 FROM n WHERE x < 150
)
SELECT MAX(x) AS max_x
FROM n
OPTION (MAXRECURSION 200);
~~~

Result is **150** because the query hits its business stopping condition before 200. Setting `MAXRECURSION` too low aborts valid deep queries. **Never set `MAXRECURSION 0` just to silence an error** before understanding why the query needs so many levels or whether a cycle exists.

### 15.3. MySQL 8.0: `cte_max_recursion_depth`

MySQL 8.0 uses **`cte_max_recursion_depth`** (typically **1000** by default) to cap recursive iterations. In a session permitted to adjust configuration:

~~~sql
-- MySQL 8.0, do not run in PostgreSQL:
SET SESSION cte_max_recursion_depth = 2000;
~~~

This cap is a **safety breaker**, not a rule demanding reports return 2000 levels. If a valid hierarchy only needs 8 levels, still write **`WHERE depth < 8`** per your root/level convention.

Raising `cte_max_recursion_depth` very high allows a buggy query to generate far more rows or consume more memory. Pair it with execution-time and result-size controls.

### 15.4. SQLite

SQLite supports `WITH RECURSIVE` without SQL Server's **`OPTION (MAXRECURSION ...)`** syntax. Use conditions inside the recursive member:

~~~sql
WITH RECURSIVE numbers(n, depth) AS (
    SELECT 1, 0
    UNION ALL
    SELECT n + 1, depth + 1
    FROM numbers
    WHERE depth < 10
)
SELECT *
FROM numbers
ORDER BY depth;
~~~

SQLite also supports **`LIMIT` inside the recursive `SELECT`** to cap rows added to the recursive table per SQLite documentation; this is an **engine-specific feature** and should not be ported verbatim across all RDBMSs.

When deploying on SQLite, explicitly manage cycles, depth, and data scale rather than assuming a MySQL-style default recursion limit.

## 16. Result Size Can Grow Exponentially

Depth limits **cap path length**, yet **do not guarantee a small row count**. Suppose each node has an average of **b** children and we traverse down to depth **d** from one root.

In a uniformly branching tree without filtering, the maximum node count in an ideal model is:

\[
N(d)=1+b+b^2+\cdots+b^d.
\]

For **b > 1**, the geometric series sum is:

\[
N(d)=\frac{b^{d+1}-1}{b-1}.
\]

For example, if every node has **3 children**:

| Max depth `d` (root = 0) | Rows from one root with 3 children per node |
| ---: | ---: |
| 0 | 1 |
| 1 | 4 |
| 2 | 13 |
| 3 | 40 |
| 5 | 364 |
| 8 | 9,841 |
| 10 | 88,573 |
| 12 | 797,161 |
| 15 | 21,523,360 |

**Increasing `d` from just 10 to 15** in a 3-way branching tree blows up output from nearly 89 thousand to **over 21 million rows**. `depth < 15` is bounded yet still resource-heavy.

This is an **estimate for a uniform tree**. In graphs with multiple paths to the same node, `UNION ALL` generates even more path rows; with filters or dead-end branches, actual row counts can be lower.

### 16.1. Safe Branching Experiment at `depth = 5`

This snippet branches into A, B, C at each level. Capping at 5 finishes quickly:

~~~sql
WITH RECURSIVE branching(depth, route) AS (
    SELECT
        0 AS depth,
        ''::TEXT AS route

    UNION ALL

    SELECT
        b.depth + 1,
        b.route || x.symbol
    FROM branching AS b
    CROSS JOIN (
        VALUES ('A'::TEXT), ('B'::TEXT), ('C'::TEXT)
    ) AS x(symbol)
    WHERE b.depth < 5
)
SELECT depth, COUNT(*) AS rows_at_depth
FROM branching
GROUP BY depth
ORDER BY depth;
~~~

Result:

| depth | rows_at_depth |
| ---: | ---: |
| 0 | 1 |
| 1 | 3 |
| 2 | 9 |
| 3 | 27 |
| 4 | 81 |
| 5 | 243 |

Total **364 rows**, even though traversal stepped only **5 edges from the root**.

### 16.2. Why Wrong `JOIN`s Cause Row Explosion

A recursive member missing a proper join condition creates an unintended **`CROSS JOIN`**. Joining every active row against **every row of another table** multiplies rows rapidly.

~~~sql
-- Intentional branching example; do not use as a tree-join pattern.
FROM branching AS b
CROSS JOIN some_options AS o
~~~

For a parent–child tree, the proper join condition is:

~~~sql
JOIN demo_org_units AS c
    ON c.parent_id = w.unit_id
~~~

Accidentally changing it to an always-true condition or omitting `ON` turns a tiny tree into meaningless combinatorial explosions.

### 16.3. Row Width Matters Too

Row count is one half of total size; the other half is **bytes per row**. A row with only `node_id` and `depth` is tiny compared to a row carrying:

- Long descriptive columns.
- A **`path_text`** concatenating names from root to node.
- A **`path_ids`** array storing the entire path.
- Large JSON or text columns.

In branching models, carrying ever-longer paths on every row makes total memory and output size **dramatically larger** than row count alone suggests.

## 17. Outer `LIMIT` Is Not a Safe Recursion Guard

This query looks like it only needs 20 rows:

~~~sql
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0
    UNION ALL
    SELECT e.to_id, w.depth + 1
    FROM walk AS w
    JOIN demo_graph_edges AS e
        ON e.from_id = w.node_id
)
SELECT node_id, depth
FROM walk
LIMIT 20;
~~~

In PostgreSQL, a **simple** outer query might stop pulling rows once 20 are returned. However, this is **never a reliable guard** against an unbounded recursive CTE.

For instance, if you need:

~~~sql
SELECT node_id, depth
FROM walk
ORDER BY depth DESC
LIMIT 20;
~~~

to find the 20 deepest rows, the DBMS must **materialize or scan the entire result** before sorting and picking. Without a stopping condition inside the recursion, the query may never finish. Likewise, outer `JOIN`s or aggregates can make early stopping impossible.

**Distinguish three mechanisms:**

| Mechanism | What does it limit? | Replaces termination condition? |
| --- | --- | --- |
| **`WHERE w.depth < n`** in recursive member | Prevents generating paths deeper than `n` (root = 0) | Yes, depth-based termination |
| **Cycle detection** | Prevents paths from revisiting visited nodes | Solves loops, does not cap branching |
| **`LIMIT n`** in outer `SELECT` | Limits rows **returned to caller** | **Does not guarantee** stopping full recursive generation |

Even when asked to "show only the first 20 results," you still need **explicit ordering criteria**, **traversal depth bounds**, and **cycle protection**. `LIMIT` is an output cap, not a fix for broken recursion.

## 18. Limiting Generated Rows vs. Limiting Depth

A practical result budget may specify:

- **`max_depth`:** maximum edges along a path.
- **`max_rows`:** maximum result rows or nodes returned to the application.
- **`max_time`:** maximum execution time.
- **`max_path_length`:** allowed string/array path length.
- **`max_roots`:** maximum starting nodes analyzed in one call.

In pure SQL, **`max_depth`** fits easily inside the recursive member. Conversely, an **exact global `max_rows`** across all branches and iterations cannot be replaced by `WHERE depth < n`, because fan-out varies per level.

### 18.1. Counting Before Returning a Large Report

Once a recursive query has a **safe termination condition**, you can inspect row counts per level:

~~~sql
WITH RECURSIVE org_walk(unit_id, depth) AS (
    SELECT unit_id, 0
    FROM demo_org_units
    WHERE unit_id = 1
    UNION ALL
    SELECT c.unit_id, w.depth + 1
    FROM demo_org_units AS c
    JOIN org_walk AS w ON c.parent_id = w.unit_id
    WHERE w.depth < 4
)
SELECT depth, COUNT(*) AS rows_at_depth
FROM org_walk
GROUP BY depth
ORDER BY depth;
~~~

Result:

| depth | rows_at_depth |
| ---: | ---: |
| 0 | 1 |
| 1 | 2 |
| 2 | 3 |
| 3 | 1 |
| 4 | 1 |

Total **8 rows**, matching the tree under root 1. This reveals the data's **branching shape**.

**However, counting still generates and processes the counted set.** An outer `COUNT(*)` does not stop the CTE itself from generating too many rows. When sets risk growing huge, bound inputs upfront or use batched traversal and application quotas.

### 18.2. Filtering at the Anchor to Reduce Roots

Instead of starting from **all root nodes** and filtering down to one city/region at the end, select **the exact target root** in the anchor whenever business logic allows:

~~~sql
SELECT unit_id, parent_id, 0 AS depth
FROM demo_org_units
WHERE unit_id = 1
~~~

Limiting roots shrinks the initial seed set. Still, if one root has millions of descendants, that alone is not enough; also control **depth, fan-out, and per-row cost**.

### 18.3. Filtering Valid Edges Inside the Recursive Member

If the graph has `is_active`, `edge_type`, or `tenant_id`, place those predicates directly at expansion time:

~~~sql
-- Illustrative pattern; assumes the edge table includes the corresponding columns.
JOIN graph_edges AS e
    ON e.from_id = w.node_id
   AND e.is_active IS TRUE
   AND e.edge_type = 'hierarchy'
~~~

This does more than reduce row count: it defines **which paths are semantically valid**. You cannot traverse invalid edges first and filter rows in the outer `SELECT` and expect the same set of valid paths.

### 18.4. Pagination and Batched Traversal

When results could be huge, applications generally **do not load a multi-million-row tree into the UI at once**. Instead:

- Load direct children lazily as the user expands a node.
- Fetch down to a modest depth with a **"Load more levels"** button.
- Process per root or root batch.
- Use cursor/keyset pagination when appropriate, with **deterministic ordering** and internal query bounds for recursion safety.
- For massive whole-graph traversals, consider batch workers with managed visited sets and resource budgets.

**SQL result pagination** does not stop the query from processing huge intermediate sets before returning a page, especially with complex `ORDER BY`, `GROUP BY`, or `DISTINCT` over the entire recursive output.

## 19. Cost of Paths and Traversal Ordering

Adding `path_text` or `path_ids` builds extra data on every recursive step:

~~~sql
p.path_text || ' / ' || c.unit_name
p.path_ids || c.unit_id
~~~

Path length grows with depth. With hundreds of thousands of rows, repeating root prefixes across rows consumes substantial memory and CPU.

### 19.1. Carry Only Necessary Columns Through Recursion

If you only need `node_id` and `depth`:

~~~sql
WITH RECURSIVE org_walk(unit_id, depth) AS (
    SELECT unit_id, 0
    FROM demo_org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT c.unit_id, w.depth + 1
    FROM demo_org_units AS c
    JOIN org_walk AS w ON c.parent_id = w.unit_id
    WHERE w.depth < 4
)
SELECT w.unit_id, u.unit_name, w.depth
FROM org_walk AS w
JOIN demo_org_units AS u ON u.unit_id = w.unit_id
ORDER BY w.depth, w.unit_id;
~~~

`unit_name` is fetched in the final `SELECT` via `JOIN` instead of carrying long names through every step. This is a design trade-off: if you need the name itself to build `path_text`, carry or reference it during recursion.

### 19.2. Row Order Is Not Guaranteed Without `ORDER BY`

Although the DBMS evaluates a recursive CTE iteratively, **never treat implicit row order as a SQL contract**. To display by depth, write:

~~~sql
ORDER BY depth, unit_id
~~~

To display by branch, sort by a designed path key. Recent PostgreSQL versions also support **`SEARCH DEPTH FIRST / BREADTH FIRST`** to generate a sort column for `ORDER BY`. Still, **`SEARCH` defines output sorting**, not a replacement for termination conditions, memory limits, or cycle detection.

### 19.3. Sorting the Full Set Costs Resources Too

With very large results, **`ORDER BY path_text`** must sort massive amounts of string data. If the UI only displays one branch at a time, querying per branch can be far cheaper than building and sorting paths for the whole tree.

Choose traversal and sorting based on the exact requirement: **a flat list of all nodes**, **a shortest path**, **all valid paths**, or **just a few levels**? These problems produce vastly different result sizes.

## 20. Indexes and Execution Plans

In a parent–child tree, the recursive member typically joins on:

~~~sql
JOIN demo_org_units AS c
    ON c.parent_id = w.unit_id
~~~

Thus, an index on **`parent_id`** helps:

~~~sql
CREATE INDEX idx_demo_org_units_parent
ON demo_org_units(parent_id);
~~~

On a tiny 10-row table, PostgreSQL will likely choose a sequential scan because it is cheaper than an index lookup. On large tables, indexing `parent_id` is usually worthwhile for "find all children of a parent."

For the edge table:

~~~sql
CREATE INDEX idx_demo_graph_edges_from
ON demo_graph_edges(from_id);
~~~

In our dataset, **`PRIMARY KEY(from_id, to_id)`** already creates a B-tree index leading with `from_id`, so a separate index on `from_id` alone would be **redundant**. In real systems, inspect existing indexes before adding new ones; redundant indexes increase storage and write overhead.

### 20.1. EXPLAIN

~~~sql
EXPLAIN
WITH RECURSIVE org_walk(unit_id, depth) AS (
    SELECT unit_id, 0
    FROM demo_org_units
    WHERE unit_id = 1
    UNION ALL
    SELECT c.unit_id, w.depth + 1
    FROM demo_org_units AS c
    JOIN org_walk AS w ON c.parent_id = w.unit_id
    WHERE w.depth < 4
)
SELECT COUNT(*)
FROM org_walk;
~~~

In PostgreSQL, plans typically show **Recursive Union** and **WorkTable Scan** alongside table or index scans. **`EXPLAIN`** shows the estimated plan; **`EXPLAIN (ANALYZE, BUFFERS)`** actually executes the query to measure real numbers, so run it cautiously when a query could generate huge row counts.

Inspect more than just runtime:

- Total rows and iterations processed.
- Rows generated per iteration vs. expectations.
- Which `JOIN` causes heavy branching.
- Whether sorts or hash tables spill to temp disk.
- Whether the query carries unnecessarily wide paths.
- Whether depth and cycle guards live inside the recursive member.

A recursive query that **returns 10 rows yet generates millions of intermediate rows** is still unsuitable for production.

## 21. Common Mistakes and How to Fix Them

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| Result overshoots by one level | Used `w.depth <= max_depth` then produced `w.depth+1` | With root = 0, use `w.depth < max_depth` |
| Query only prints a few rows yet hangs | Outer `LIMIT` does not stop full expansion | Place termination conditions inside recursive member |
| Query never finishes on cyclic data | `UNION ALL` keeps revisiting nodes around cycle | Track `path` or use **`CYCLE`** |
| Used `UNION` yet cycles still loop | Rows carry new `depth`/`path` so full rows differ | Block by visited node key, not `UNION` alone |
| Millions of rows despite depth cap | High fan-out per node explodes branches | Bound roots/edges/depth and enforce row budgets |
| Path column fails with length error | Anchor inferred too narrow a string or `VARCHAR` limit | `CAST` appropriately; consider `TEXT` or wider `NVARCHAR` |
| CTE fails with column type mismatch | Column count or types incompatible across branches | Match column count and `CAST` explicitly |
| `NULL` in anchor infers unexpected type | Untyped `NULL` in sensitive position | Use `NULL::TEXT` / `CAST(NULL AS ...)` per dialect |
| Distinct node count is smaller than row count | A node is reached via multiple paths or loops | Distinguish "all paths" from "node set" |
| `CYCLE` output still has duplicate nodes | `CYCLE` stops per-path loops, not multiple valid paths | Deduplicate according to business rules |
| Output is short yet missing descendants | Depth limit cut off a valid deep tree | Add boundary `has_children` flag |
| Unstable row order | Missing `ORDER BY` in outer `SELECT` | Add explicit `ORDER BY` |
| Output size huge due to `path_text` | Every row carries long concatenated paths | Carry paths only when needed; cap depth |
| Raising `MAXRECURSION`/`cte_max_recursion_depth` sky-high | Masking errors instead of understanding true depth | Audit data and termination conditions first |
| Using SQL Server syntax on PostgreSQL | `OPTION (MAXRECURSION)` is invalid in PostgreSQL | Use depth predicates and PostgreSQL mechanisms |
| Checking only depth without checking runtime | Wide fan-out explodes within the first few levels | Combine time, size, and input scope bounds |

## 22. Quick Dialect Comparison

| Topic | PostgreSQL 15+ | SQL Server | MySQL 8.0 | SQLite |
| --- | --- | --- | --- | --- |
| Recursive declaration | **`WITH RECURSIVE`** | **`WITH`**; no `RECURSIVE` | **`WITH RECURSIVE`** | **`WITH RECURSIVE`** |
| In-query depth limit | `WHERE depth < n` | `WHERE depth < n` | `WHERE depth < n` | `WHERE depth < n` |
| Engine-specific loop cap | No `OPTION(MAXRECURSION)` | **`OPTION (MAXRECURSION n)`**; default 100 | **`cte_max_recursion_depth`**; typically default 1000 | No `MAXRECURSION` syntax |
| Path column type | `TEXT`, `VARCHAR`; PostgreSQL `CAST` | `NVARCHAR`/`VARCHAR`; anchor/recursive must match | Anchor dictates type; `CAST` wide enough | Dynamic typing, still bounded by resources |
| Built-in cycle detection | **`CYCLE`** in PostgreSQL 14+ | No verbatim PostgreSQL `CYCLE` clause | Use custom path/condition tracking | Use custom path/condition tracking |
| Outer `LIMIT` | Supported; does not guarantee recursion cap | `TOP`/`FETCH`; does not replace stopping condition | `LIMIT`; does not replace stopping condition | `LIMIT`; does not replace stopping condition |

**Oracle Database** also supports hierarchical queries and recursive subquery factoring, with features such as **`CONNECT BY`**, **`NOCYCLE`**, and **`CYCLE`** depending on query style. Never swap keywords mechanically across engines; verify the exact version, recursive syntax, and limit rules of your running DBMS.

### Do Not Equate Max Depth with Max Rows

Server settings like **`MAXRECURSION 100`** or **`cte_max_recursion_depth 1000`** **do not mean a query returns at most 100 or 1,000 rows**. A single recursive iteration can generate **many rows** from multiple parent rows of the prior step. That is the single biggest distinction when estimating result size.

## 23. Consolidated Template Queries: Depth Cap, Cycle Guard, Output Control

A PostgreSQL template for **`demo_graph_edges`**:

~~~sql
WITH RECURSIVE paths(node_id, depth, path_ids) AS (
    -- Start from an explicit node.
    SELECT
        1 AS node_id,
        0 AS depth,
        ARRAY[1]::INTEGER[] AS path_ids

    UNION ALL

    SELECT
        e.to_id,
        p.depth + 1,
        p.path_ids || e.to_id
    FROM paths AS p
    JOIN demo_graph_edges AS e
        ON e.from_id = p.node_id
    WHERE p.depth < 4
      AND NOT (e.to_id = ANY(p.path_ids))
)
SELECT
    node_id,
    depth
FROM paths
ORDER BY depth, node_id
LIMIT 100;
~~~

These three controls perform three **distinct** jobs:

1. **`p.depth < 4`** prevents generating paths deeper than depth 4.
2. **`NOT (e.to_id = ANY(p.path_ids))`** blocks returning to a node already on the current path.
3. **`LIMIT 100`** caps **returned rows** after the first two guards protect the traversal; it does not prevent generating all paths in a wide graph.

If the business only needs a **unique node list** rather than all paths, switch to the `UNION` node-reachability strategy from section 11. If you need the **shortest path**, that is a different problem requiring appropriate search logic, handling multiple paths to the same node, and selecting minimum cost/length rather than grabbing an arbitrary row.

### Template for an Organizational Tree with Display Paths

~~~sql
WITH RECURSIVE org_tree(
    unit_id, depth, path_ids, path_text
) AS (
    SELECT
        u.unit_id,
        0,
        ARRAY[u.unit_id]::INTEGER[],
        u.unit_name::TEXT
    FROM demo_org_units AS u
    WHERE u.unit_id = 1

    UNION ALL

    SELECT
        c.unit_id,
        t.depth + 1,
        t.path_ids || c.unit_id,
        t.path_text || ' / ' || c.unit_name
    FROM org_tree AS t
    JOIN demo_org_units AS c
        ON c.parent_id = t.unit_id
    WHERE t.depth < 4
      AND NOT (c.unit_id = ANY(t.path_ids))
)
SELECT
    unit_id,
    depth,
    path_text
FROM org_tree
ORDER BY depth, unit_id;
~~~

This template combines depth bounds, paths, per-path cycle protection, and display ordering. On a **true tree** with one valid parent per node, cycle checking adds a defensive layer; it is essential for general graphs or unvalidated parent–child imports.

## 24. Practice Exercises

Use the two temporary tables **`demo_org_units`** and **`demo_graph_edges`** created in this lesson.

1. Write `WITH RECURSIVE` starting at `unit_id = 1` with root depth 0 and no depth limit. Count total units in this tree.
2. Add **`WHERE w.depth < 2`** to the recursive member. List the returned `unit_id`s and explain why `unit_id = 7` does not appear.
3. Change it to **`WHERE w.depth <= 2`**. Compare with Exercise 2 and pinpoint the off-by-one overshoot.
4. Traverse all roots (`parent_id IS NULL`) while carrying `root_id`. With `max_depth = 2`, how many rows do root 1 and root 9 produce?
5. With depth cap 2, add `has_children` and a warning for boundary nodes that still have children. Which node gets the warning?
6. Run the query building `path_text` from `unit_name`. Print the path to `unit_id = 8` and explain why `TEXT` is needed instead of capping at `VARCHAR(20)`.
7. Write a CTE using **`ARRAY[unit_id]`** to store `path_ids`. Check that the next node is not already in the array before expanding.
8. Using `demo_graph_edges`, run a query with **`depth < 4`** and no cycle check. Find a path that loops through 2 and 4.
9. Add **`NOT (e.to_id = ANY(path_ids))`**. Explain why `node_id = 4` can still appear along two distinct paths.
10. Rewrite Exercise 9 using PostgreSQL 15's **`CYCLE node_id SET is_cycle USING cycle_path`**. Filter to keep only rows not closing a cycle.
11. Use **`UNION`** in a CTE with only one column `node_id` to find nodes reachable from 1. Predict the unique node count.
12. Add `depth` to the CTE in Exercise 11. Explain why `UNION` is no longer a reliable cycle guard.
13. Use a 3-way branching CTE (**A/B/C**) up to `depth = 5`. Count rows per depth and verify the sum is 364.
14. Compute the ideal row count for a tree with `b = 2` and `d = 8`; explain why depth 8 can still generate many rows.
15. Write a query with `LIMIT 10` in the outer `SELECT` alongside a stopping condition in the recursive member. Explain the distinct role of each limit.
16. Inspect the recursive member's `depth` column and verify `INTEGER` typing. Try declaring `BIGINT` in both anchor and recursive member.
17. Write `path_text` with proper casting in PostgreSQL. Convert the anchor's `CAST` to **MySQL `CHAR(500)`** syntax.
18. Write a SQL Server example using `WITH`, returning **`NVARCHAR(500)`** on both branches, `depth < 10`, and **`OPTION (MAXRECURSION 100)`**.
19. Explain why **`MAXRECURSION 100`** does not guarantee at most 100 rows when each node has multiple children.
20. Run `EXPLAIN` on the CTE traversing `demo_org_units` and locate **Recursive Union** and **WorkTable Scan** if present in the plan.
21. Design a query returning nodes with `depth` and an **unexpanded children remain** flag so a UI can show "Load more."
22. Compare the cost of returning only **`(node_id, depth)`** vs. **`(node_id, depth, path_text, path_ids)`** on a graph with many paths.

### Self-Check Questions

**Question 1.** Root has depth 0. To return up to depth 3, should the recursive member use `w.depth < 3` or `w.depth <= 3`?

**Answer:** **`w.depth < 3`**, because generated children receive `depth = w.depth + 1`.

**Question 2.** Does `depth cap = 3` guarantee at most four rows?

**Answer:** **No.** It caps the number of levels along a path; each level can contain huge numbers of nodes.

**Question 3.** Does `LIMIT 20` on the final `SELECT` guarantee a recursive CTE with a cycle bug won't loop forever?

**Answer:** **Unreliable.** The optimizer may have to materialize the entire recursive set due to `ORDER BY`, `JOIN`, or other operations. Stopping conditions and cycle checks must live inside the recursion.

**Question 4.** Does switching `UNION ALL` to `UNION` always prevent loops?

**Answer:** **No.** `UNION` deduplicates across **the entire row**. If `depth` or `path` changes each time a node is revisited, the rows are not duplicates.

**Question 5.** Does PostgreSQL's `CYCLE` automatically eliminate duplicate `node_id`s across distinct valid paths?

**Answer:** **No.** `CYCLE` detects repeated nodes **along a single path**; the same node can still be reached via different branches.

**Question 6.** Why can MySQL fail with a `path_text` length error even though PostgreSQL works with `TEXT`?

**Answer:** MySQL recursive CTEs infer column types from the anchor. If the anchor's string length is too short for subsequent concatenations, recursive values exceed the inferred width. Cast appropriately and bound realistic lengths.

**Question 7.** Does `MAXRECURSION 0` in SQL Server stop immediately at level 0?

**Answer:** **No.** It **disables the `MAXRECURSION` cap**, making reliable termination conditions even more critical.

**Question 8.** If a query capped at `depth = 2` omits `unit_id = 7`, can you conclude unit 4 has no children?

**Answer:** **No.** Unit 4 sits on the depth-2 boundary and has child 7 at depth 3. Check for remaining children or report that results were depth-truncated.

## 25. Core Takeaways

A reliable recursive query must control **three dimensions simultaneously**:

- **Depth:** place termination conditions inside the recursive member. With root depth 0 and step +1, **`WHERE depth < max_depth`** prevents generating rows deeper than intended.
- **Data types:** anchor and recursive member must return compatible columns. Declare explicit types for depth, accumulators, and paths; pay special attention to **string widths** in MySQL and **strict type matching** in SQL Server.
- **Result size:** even at shallow depths, row counts can grow exponentially when nodes branch into multiple children. **Outer `LIMIT` does not replace recursion bounds**, and **cycle prevention does not limit valid branching paths**.

**`CYCLE` or visited-path checks** prevent paths from looping back over earlier nodes. **`UNION`** deduplicates full rows, but only stops cycles when every column truly repeats. When a report is depth-capped, flag **branches with unexpanded children** so truncated slices are never mistaken for complete data.

Finally, each RDBMS provides different operational guards: **`MAXRECURSION`** in SQL Server, **`cte_max_recursion_depth`** in MySQL, and query/resource limits in PostgreSQL or SQLite. Those settings are **operational safety nets**; a sound query still depends on **business-aligned stopping rules, proper column typing, and controlled result scope**.
