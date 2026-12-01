# WITH RECURSIVE or DBMS-Equivalent Syntax

## 1. Why Does SQL Need Recursive Queries?

Most SQL queries operate on a fixed, predetermined set of tables. For example, to find the **direct subordinate units** of the Engineering department, you can use:

~~~sql
SELECT unit_id, unit_name
FROM org_units
WHERE parent_unit_id = 2;
~~~

This query only finds the **direct children** of the unit with ID `2`. But what if the problem asks:

> What are **all the subordinate units** under Engineering, including children, grandchildren, and deeper levels whose depth we do not know in advance?

We need to start from the root node, move to its child nodes, then fetch the children of those newly found nodes, and continue until no new nodes remain. This is a **recursive query**.

An important SQL technique is the **recursive common table expression** (*recursive CTE*). On PostgreSQL, SQLite, MySQL 8+, MariaDB, and several other systems, we typically use `WITH RECURSIVE`. SQL Server uses `WITH` for a recursive CTE **without adding the `RECURSIVE` keyword**. Oracle provides **recursive subquery factoring** with `WITH` as well as the hierarchical `CONNECT BY` syntax.

PostgreSQL-style example:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    -- Anchor: starting point.
    SELECT
        unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    -- Recursive member: expand from the rows already found.
    SELECT
        child.unit_id,
        child.parent_unit_id,
        child.unit_name,
        parent.depth + 1
    FROM org_units AS child
    JOIN unit_tree AS parent
        ON child.parent_unit_id = parent.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

The query above traverses down the organizational unit tree starting from `unit_id = 2`. The number of levels can vary across branches; we do not need to write a separate `JOIN` in advance for each level.

**Lesson objectives:**

1. Understand why a recursive query requires an **anchor member**, a **recursive member**, and a termination condition.
2. Write queries that traverse down or up a hierarchical tree.
3. Understand `UNION ALL`, `UNION`, depth, paths, cycles, and result ordering.
4. Adapt the syntax across **PostgreSQL, MySQL/MariaDB, SQLite, SQL Server, and Oracle**.
5. Recognize operational limits, performance considerations, and situations where another approach is preferable.

## 2. Sample Data: Organizational Unit Hierarchy

We use a self-referencing table: each unit can have one parent unit.

~~~sql
CREATE TABLE org_units (
    unit_id        INTEGER PRIMARY KEY,
    parent_unit_id INTEGER,
    unit_name      VARCHAR(80) NOT NULL,
    CONSTRAINT fk_org_units_parent
        FOREIGN KEY (parent_unit_id)
        REFERENCES org_units(unit_id)
);
~~~

Two roles to distinguish:

- `unit_id` is the primary key, uniquely identifying each unit.
- `parent_unit_id` is a foreign key **referencing the `org_units` table itself**. A `NULL` value represents a root node that has no parent in this model.

Insert sample data:

~~~sql
INSERT INTO org_units (
    unit_id, parent_unit_id, unit_name
) VALUES
    (1,  NULL, 'Company'),
    (2,  1,    'Engineering'),
    (3,  1,    'Sales'),
    (4,  2,    'Platform'),
    (5,  2,    'Data'),
    (6,  3,    'Regional'),
    (7,  4,    'Infrastructure'),
    (8,  5,    'BI'),
    (9,  6,    'Retail'),
    (10, 3,    'Customer Success'),
    (11, NULL, 'Partners'),
    (12, 11,   'Alliances');
~~~

Tree diagram:

~~~text
Company (1)
├── Engineering (2)
│   ├── Platform (4)
│   │   └── Infrastructure (7)
│   └── Data (5)
│       └── BI (8)
└── Sales (3)
    ├── Regional (6)
    │   └── Retail (9)
    └── Customer Success (10)

Partners (11)
└── Alliances (12)
~~~

The table has **12 units** and **two root nodes**, `1` and `11`. The `Company` branch has 10 units, and the `Partners` branch has 2 units.

A non-recursive query only retrieves the direct children of Engineering:

~~~sql
SELECT unit_id, unit_name
FROM org_units
WHERE parent_unit_id = 2
ORDER BY unit_id;
~~~

| unit_id | unit_name |
| ---: | --- |
| 4 | Platform |
| 5 | Data |

The two units `Infrastructure (7)` and `BI (8)` are **grandchildren** of Engineering and do not appear yet. We need a recursive query to retrieve all levels.

## 3. Structure of a Recursive CTE

General pattern:

~~~sql
WITH RECURSIVE ten_cte (cot_1, cot_2, ...) AS (
    -- Part 1: anchor member
    SELECT ...

    UNION ALL

    -- Part 2: recursive member
    SELECT ...
    FROM bang_nguon AS x
    JOIN ten_cte AS r
      ON ...
    WHERE <dieu_kien_tiep_tuc_tuy_chon>
)
SELECT ...
FROM ten_cte;
~~~

In this example:

- `WITH RECURSIVE` declares a CTE that can **reference itself** in the recursive part.
- `ten_cte` is a temporary relation name **scoped to the query**, not a permanently stored table.
- The list `(cot_1, cot_2, ...)` specifies the output column names of the CTE.
- The **anchor member** produces the initial rows; it does not need to reference the CTE itself.
- `UNION ALL` combines the output of the anchor member and the expansion iterations.
- The **recursive member** uses rows produced in the previous iteration to generate new rows; it typically contains a `JOIN` against the CTE name.
- The termination condition is achieved through the data structure itself (no more matching child rows), a depth constraint, or appropriate loop/cycle-prevention logic.

It is important to distinguish a **termination condition** from placing `LIMIT` on the final result. An outer `LIMIT` is not a general safety mechanism against infinite loops; some execution plans must perform substantial work before they can return limited rows, especially when sorting or aggregation is involved.

### 3.1. Minimal Recursive Example: Generating Numbers from 1 to 5

Before working with trees, consider a single-column example:

~~~sql
WITH RECURSIVE numbers (n) AS (
    SELECT 1               -- Anchor.

    UNION ALL

    SELECT n + 1           -- Recursive member.
    FROM numbers
    WHERE n < 5            -- Condition to generate only the next value.
)
SELECT n
FROM numbers
ORDER BY n;
~~~

Result:

| n |
| ---: |
| 1 |
| 2 |
| 3 |
| 4 |
| 5 |

Interpretation in terms of **logical** iterations:

| Iteration | Input rows for iteration | Generated rows |
| ---: | --- | --- |
| 0 | None | Anchor produces `1` |
| 1 | `1` | `2`, because `1 < 5` |
| 2 | `2` | `3` |
| 3 | `3` | `4` |
| 4 | `4` | `5` |
| 5 | `5` | No new rows, because `5 < 5` is FALSE |

When an iteration produces no new rows, the process stops.

Two common mistakes:

~~~sql
-- No effective stopping point: can run for a very long time
-- until hitting a recursion limit or resource exhaustion error.
WITH RECURSIVE numbers (n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM numbers
)
SELECT n FROM numbers;
~~~

~~~sql
-- Loops forever on the same value 1 with UNION ALL.
WITH RECURSIVE numbers (n) AS (
    SELECT 1
    UNION ALL
    SELECT n FROM numbers WHERE n = 1
)
SELECT n FROM numbers;
~~~

**Do not run unbounded examples in shared environments.** DBMSs have different recursion limits and timeouts, but a correct query must always have clear termination logic.

### 3.2. A Recursive CTE Is Not a Procedural Self-Calling Function

The word "recursive" does not mean the DBMS necessarily executes a self-calling SQL function on a call stack for each row. Engines typically use an iterative algorithm with a **working table**, processing rows round by round and appending the resulting rows.

The optimizer is free to choose an appropriate execution strategy. **Do not infer from the level-by-level expansion that the final row order is guaranteed to be breadth-first or depth-first.** Use `ORDER BY` and an appropriate ordering key when you need deterministic result ordering.

## 4. Querying Descendants of a Node: Parent to Child

Starting from the Engineering unit, ID `2`:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT
        unit_id,
        parent_unit_id,
        unit_name,
        0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        child.unit_id,
        child.parent_unit_id,
        child.unit_name,
        parent.depth + 1
    FROM org_units AS child
    JOIN unit_tree AS parent
        ON child.parent_unit_id = parent.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

Result:

| unit_id | unit_name | depth |
| ---: | --- | ---: |
| 2 | Engineering | 0 |
| 4 | Platform | 1 |
| 5 | Data | 1 |
| 7 | Infrastructure | 2 |
| 8 | BI | 2 |

**`depth = 0`** is assigned to the starting node Engineering. The two direct child units have `depth = 1`, and the two grandchild units have `depth = 2`. Computing the level is a convention of the query, not a pre-existing column in the table.

Breakdown of each part:

~~~sql
-- Anchor:
SELECT unit_id, parent_unit_id, unit_name, 0
FROM org_units
WHERE unit_id = 2;
~~~

Returns a single row for Engineering.

~~~sql
-- Recursive member:
SELECT
    child.unit_id,
    child.parent_unit_id,
    child.unit_name,
    parent.depth + 1
FROM org_units AS child
JOIN unit_tree AS parent
    ON child.parent_unit_id = parent.unit_id;
~~~

Each iteration finds `child` rows whose parent ID equals the `unit_id` of a row from the previous iteration. The child's `depth` column is incremented by one.

### 4.1. Excluding the Starting Node from the Result

If the question asks for **"the subordinate units of Engineering"**, you may want to exclude Engineering itself from the output:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        child.unit_id,
        child.parent_unit_id,
        child.unit_name,
        parent.depth + 1
    FROM org_units AS child
    JOIN unit_tree AS parent
        ON child.parent_unit_id = parent.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
WHERE depth > 0
ORDER BY depth, unit_id;
~~~

The result retains the four units `4, 5, 7, 8`. The `WHERE depth > 0` filter in the **outer query** only hides the anchor from the output; it does not prevent the anchor from participating in tree expansion.

### 4.2. Counting Subordinate Units

A simple approach:

~~~sql
WITH RECURSIVE unit_tree (unit_id, parent_unit_id) AS (
    SELECT unit_id, parent_unit_id
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT child.unit_id, child.parent_unit_id
    FROM org_units AS child
    JOIN unit_tree AS parent
        ON child.parent_unit_id = parent.unit_id
)
SELECT COUNT(*) - 1 AS descendant_count
FROM unit_tree;
-- 4
~~~

We subtract `1` because the CTE includes the Engineering node itself. This formula assumes that **the starting node exists**, the data forms an acyclic tree, and each unit is visited exactly once. If the anchor matches no rows, `COUNT(*) - 1` becomes `-1`, which makes no sense. A clearer alternative is to carry the `depth` column and use `COUNT(*) FILTER (WHERE depth > 0)` in PostgreSQL, or `SUM(CASE WHEN depth > 0 THEN 1 ELSE 0 END)` depending on the DBMS.

## 5. Walking Up the Tree: Finding the Ancestor Chain

Not all recursive queries walk from parent to child. Knowing the BI node (`8`), we can find **the management levels above it**:

~~~text
BI (8)
  → Data (5)
    → Engineering (2)
      → Company (1)
        → no further parent
~~~

Query:

~~~sql
WITH RECURSIVE ancestors (
    unit_id, parent_unit_id, unit_name, distance
) AS (
    SELECT
        unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 8

    UNION ALL

    SELECT
        parent.unit_id,
        parent.parent_unit_id,
        parent.unit_name,
        child.distance + 1
    FROM org_units AS parent
    JOIN ancestors AS child
        ON parent.unit_id = child.parent_unit_id
)
SELECT unit_id, unit_name, distance
FROM ancestors
ORDER BY distance;
~~~

Result:

| unit_id | unit_name | distance |
| ---: | --- | ---: |
| 8 | BI | 0 |
| 5 | Data | 1 |
| 2 | Engineering | 2 |
| 1 | Company | 3 |

The difference lies in the `JOIN` condition:

- **Walking down:** `child.parent_unit_id = tree.unit_id`, finding the children of a node.
- **Walking up:** `parent.unit_id = tree.parent_unit_id`, finding the parent of a node.

In the sample data, once it reaches Company, `parent_unit_id IS NULL`, so no further parent row matches; the query stops naturally.

If you only want the ancestors **excluding BI**, you can filter `distance > 0` in the outer query.

### Note on Trees vs. Graphs

A table with a **single `parent_unit_id` column** models a structure where each node has **at most one parent**. In a DAG or multi-parent graph model, a separate **edge table** such as `edges(parent_id, child_id)` is required; a node may be reached via multiple paths. In that case, the recursive query needs an explicit strategy for handling paths, cycles, and duplicate rows rather than assuming each node has a single ancestor chain.

## 6. Fetching All Trees from Multiple Root Nodes

You can use **multiple anchor rows**. In the `org_units` table, root nodes are units where `parent_unit_id IS NULL`, which includes Company (`1`) and Partners (`11`).

~~~sql
WITH RECURSIVE forest (
    root_id, unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT
        unit_id AS root_id,
        unit_id,
        parent_unit_id,
        unit_name,
        0
    FROM org_units
    WHERE parent_unit_id IS NULL

    UNION ALL

    SELECT
        parent.root_id,
        child.unit_id,
        child.parent_unit_id,
        child.unit_name,
        parent.depth + 1
    FROM org_units AS child
    JOIN forest AS parent
        ON child.parent_unit_id = parent.unit_id
)
SELECT
    root_id,
    unit_id,
    unit_name,
    depth
FROM forest
ORDER BY root_id, depth, unit_id;
~~~

The `root_id` column is **carried forward** across the recursive iterations. As a result, every unit knows which tree it belongs to.

An example computing the unit count and maximum depth for each tree:

~~~sql
WITH RECURSIVE forest (
    root_id, unit_id, parent_unit_id, depth
) AS (
    SELECT unit_id, unit_id, parent_unit_id, 0
    FROM org_units
    WHERE parent_unit_id IS NULL

    UNION ALL

    SELECT
        parent.root_id,
        child.unit_id,
        child.parent_unit_id,
        parent.depth + 1
    FROM org_units AS child
    JOIN forest AS parent
        ON child.parent_unit_id = parent.unit_id
)
SELECT
    root_id,
    COUNT(*) AS number_of_units,
    MAX(depth) AS max_depth
FROM forest
GROUP BY root_id
ORDER BY root_id;
~~~

Result:

| root_id | number_of_units | max_depth |
| ---: | ---: | ---: |
| 1 | 10 | 3 |
| 11 | 2 | 1 |

If the table contains **cycles** or rows that do not belong to any root, anchoring solely on rows with `parent_unit_id IS NULL` will not necessarily reach every row. This is why you must monitor data quality and apply cycle-prevention techniques when querying untrusted data.

## 7. UNION ALL and UNION in the Recursive Part

Two common forms:

~~~sql
WITH RECURSIVE t AS (
    <anchor>
    UNION ALL
    <recursive_member>
)
SELECT * FROM t;
~~~

and:

~~~sql
WITH RECURSIVE t AS (
    <anchor>
    UNION
    <recursive_member>
)
SELECT * FROM t;
~~~

### 7.1. UNION ALL: Retaining Every Generated Row

`UNION ALL` preserves identical rows without automatic deduplication. This is the usual choice for acyclic trees with clear identifying keys because:

- You avoid the default deduplication overhead across all columns.
- It allows representing **different paths** in a graph that reach the same node.
- It makes the actual number of generated rows explicit.

However, if the data contains a loop, `UNION ALL` can repeatedly generate the same nodes (or rows with ever-increasing `depth`), leading to recursion limit errors, timeouts, or resource exhaustion.

### 7.2. UNION: Deduplicating Rows Across All CTE Columns

`UNION` removes duplicate rows based on **all columns of the CTE result**, not just `unit_id`. In some graph queries that project only the node ID column, deduplication can cause the query to terminate once already-seen nodes stop producing new ones.

However, `UNION` is **not a general-purpose cycle-prevention mechanism** if the row includes additional data that changes on each iteration:

~~~sql
-- Suppose the table contains a cycle.
WITH RECURSIVE walk (unit_id, depth) AS (
    SELECT 1, 0
    UNION
    SELECT child.unit_id, walk.depth + 1
    FROM org_units AS child
    JOIN walk
      ON child.parent_unit_id = walk.unit_id
)
SELECT * FROM walk;
~~~

If node `1` is revisited at `depth = 4`, the row `(1, 4)` is **different** from `(1, 0)`; `UNION` will not treat them as duplicates. As traversal continues around the cycle, `depth` keeps increasing, so the query still may never terminate.

**Conclusion:** to prevent cycles, apply a mechanism that detects already-visited nodes **along each path**, an appropriate visited set, or the DBMS's native `CYCLE` feature. Do not treat `UNION` as a silver bullet.

## 8. Cycles in Hierarchical Data

### 8.1. Foreign Keys Do Not Automatically Prevent Loops

A self-referencing FK verifies that the parent ID **exists**. It **does not guarantee** that the graph is an acyclic tree.

A loop can take the form:

~~~text
A → B → C → A
~~~

When starting from a node and repeatedly looking up children, the query can return to an already-seen node and loop indefinitely.

With the sample data, you can simulate a cycle **strictly inside a test transaction**, then roll it back:

~~~sql
BEGIN;

-- Create a cycle in the test table:
-- Company (1) has parent BI (8)
-- while BI is under Data (5), Engineering (2), Company (1).
UPDATE org_units
SET parent_unit_id = 8
WHERE unit_id = 1;

-- Do not run an unbounded UNION ALL recursive query here.

ROLLBACK;
~~~

After `ROLLBACK`, the data returns to its initial state if the DBMS supports normal transactional DML. **Never modify a live business hierarchy just to test a cycle bug.** Some systems already have triggers or custom constraints prohibiting cycle-creating operations; that is a good safeguard if the business logic requires it.

### 8.2. Preventing Cycles with a Path Array in PostgreSQL

PostgreSQL supports array types, allowing you to carry the list of visited node IDs:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth, visited_ids
) AS (
    SELECT
        unit_id,
        parent_unit_id,
        unit_name,
        0,
        ARRAY[unit_id]
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        child.unit_id,
        child.parent_unit_id,
        child.unit_name,
        parent.depth + 1,
        parent.visited_ids || child.unit_id
    FROM org_units AS child
    JOIN unit_tree AS parent
        ON child.parent_unit_id = parent.unit_id
    WHERE NOT (
        child.unit_id = ANY(parent.visited_ids)
    )
)
SELECT
    unit_id,
    unit_name,
    depth,
    visited_ids
FROM unit_tree
ORDER BY depth, unit_id;
~~~

On each iteration:

1. The anchor initializes `visited_ids = [1]`.
2. When stepping from a parent node to a child node, check whether `child.unit_id` already exists in `visited_ids` for the **current path**.
3. If not present, append the ID to the array using `||`.
4. If already present, do not generate a row for that node, thereby preventing a loop from closing along the same path.

This pattern is **PostgreSQL-specific**; you cannot copy `ARRAY[...]` and `ANY(array)` directly to SQL Server, MySQL, or SQLite. Moreover, in a graph with multiple distinct paths leading to the same node, a node can still appear via **different paths**; this mechanism prevents cycles *within a single path*, rather than collapsing all paths into a single occurrence per node.

### 8.3. PostgreSQL CYCLE Clause Support

PostgreSQL versions that support `CYCLE` for recursive CTEs allow declaring the tracking key:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name
) AS (
    SELECT unit_id, parent_unit_id, unit_name
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        child.unit_id,
        child.parent_unit_id,
        child.unit_name
    FROM org_units AS child
    JOIN unit_tree AS parent
        ON child.parent_unit_id = parent.unit_id
)
CYCLE unit_id SET is_cycle USING path
SELECT
    unit_id,
    parent_unit_id,
    unit_name,
    is_cycle
FROM unit_tree
ORDER BY unit_id;
~~~

`CYCLE unit_id` tracks repeated node IDs along the path; the DBMS adds columns marking the cycle and the path. A row that closes a cycle can be flagged, and **expansion does not continue down that branch**. If you only want nodes not marked as cycles, filter in the outer query with `WHERE NOT is_cycle`.

The `CYCLE` syntax, supported versions, and auxiliary column types depend on the DBMS. PostgreSQL introduced this feature in **version 14**. Oracle also provides a `CYCLE` clause in recursive subquery factoring, though the declaration details differ. Do not assume SQL Server, MySQL, and SQLite share this syntax.

### 8.4. Depth Limit as a Defensive Guard

If the business rules guarantee the tree has at most three levels below the starting node, add a condition **inside the recursive member**:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, depth
) AS (
    SELECT unit_id, parent_unit_id, 0
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT child.unit_id, child.parent_unit_id, parent.depth + 1
    FROM org_units AS child
    JOIN unit_tree AS parent
      ON child.parent_unit_id = parent.unit_id
    WHERE parent.depth < 3
)
SELECT unit_id, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

The anchor node has `depth = 0`; levels `1, 2, 3` are allowed to be generated, while level `4` is not expanded. This ensures the query does not run forever as long as each iteration increments `depth` as shown, but it can **truncate valid data** if the organization has deeper levels than three. A depth limit is a **defensive guard and business rule**, not a full substitute for ensuring the data is cycle-free.

## 9. Traversal Order: Recursion Does Not Guarantee DFS or BFS

The same set of nodes can be presented in:

- **Breadth-first (BFS):** the root node, all level-1 nodes, then level 2, then level 3.
- **Depth-first (DFS):** traverse one branch all the way down, then backtrack to the next branch.

Even though a DBMS may use an iterative algorithm that resembles BFS, **never treat unordered output without `ORDER BY` as a BFS guarantee**.

### 9.1. Level-Ordered Presentation (BFS-Like)

If you simply need all rows grouped by level:

~~~sql
WITH RECURSIVE tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    JOIN tree AS t
        ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM tree
ORDER BY depth, unit_id;
~~~

This ordering places level 0 before level 1, level 2, and level 3; within the same level, rows are sorted by `unit_id`. This is **level-based presentation order**, which does not necessarily reflect a queue-driven per-branch BFS visitation sequence.

### 9.2. PostgreSQL SEARCH DEPTH FIRST / BREADTH FIRST

PostgreSQL versions supporting `SEARCH` can generate a traversal-order column:

~~~sql
WITH RECURSIVE tree (
    unit_id, parent_unit_id, unit_name
) AS (
    SELECT unit_id, parent_unit_id, unit_name
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT c.unit_id, c.parent_unit_id, c.unit_name
    FROM org_units AS c
    JOIN tree AS t
        ON c.parent_unit_id = t.unit_id
)
SEARCH DEPTH FIRST BY unit_id SET visit_order
SELECT
    unit_id,
    unit_name
FROM tree
ORDER BY visit_order;
~~~

Replace `DEPTH FIRST` with `BREADTH FIRST` if you need the corresponding ordering key. The `visit_order` column is generated by the DBMS; you **must use `ORDER BY visit_order`** in the final query if you want to sort the output by it.

The `SEARCH` feature is not universal across all SQL engines. In some cases, if you are already using `CYCLE` to construct a path, you can use that path to sort depth-first without declaring `SEARCH` separately.

## 10. Syntax Across Database Management Systems

**The anchor + recursive member + result set model stays fundamentally the same**, while declaration syntax and recursion-limiting mechanisms differ.

### 10.1. PostgreSQL: WITH RECURSIVE

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    JOIN unit_tree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

PostgreSQL offers several strong capabilities for recursive queries:

- Arrays and `ANY` comparisons make it easy to carry paths and check visited nodes.
- `SEARCH`/`CYCLE` in supported versions help manage traversal order and cycle handling.
- `EXPLAIN (ANALYZE, BUFFERS)` lets you inspect actual execution.
- Either `UNION ALL` or `UNION` can be used depending on semantics; a proper termination condition is still required.

Note that `WITH RECURSIVE` declares the ability to self-reference; the keyword alone does not turn an ordinary `SELECT` into a recursive query. The recursive member must actually reference the CTE to generate subsequent steps.

### 10.2. SQLite: Also Uses WITH RECURSIVE

SQLite supports recursive CTEs with a similar syntax:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    JOIN unit_tree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

Points to keep in mind for SQLite:

- The syntax and rules for placing `ORDER BY`/`LIMIT` inside the recursive member have their own constraints; do not port them mechanically from other systems.
- PostgreSQL-specific queries using `ARRAY[...]` or `CYCLE` do not run as-is on SQLite.
- SQLite has a more flexible type system than some other DBMSs; pay attention to data types and consistency across the columns produced by both branches.
- When working with trees, enable **foreign key enforcement** if you expect FK constraints to apply in the connection, for example `PRAGMA foreign_keys = ON` in the session where appropriate.

SQLite can also use recursive CTEs for arithmetic problems, sequence generation, and hierarchical traversal, though it is not the right fit for massive graphs.

### 10.3. MySQL 8+: WITH RECURSIVE

On MySQL versions supporting recursive CTEs (MySQL **8.0+**):

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    JOIN unit_tree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

MySQL provides the **`cte_max_recursion_depth`** system variable to limit recursion iterations; the default value in many MySQL 8.0 configurations is `1000`. You can inspect the setting:

~~~sql
SHOW VARIABLES LIKE 'cte_max_recursion_depth';
~~~

This limit helps catch queries that might fail to terminate, but it does not replace a proper stopping condition. Do not raise the limit to a huge value to "fix" a loop caused by bad data.

**Note on data types in MySQL:** the types and widths of recursive CTE columns are inferred primarily from the **anchor member**. When constructing a growing **string path**, the anchor should `CAST` to a sufficiently large width; otherwise, the recursive part may fail or truncate depending on SQL mode. Illustrative example:

~~~sql
WITH RECURSIVE paths (
    unit_id, parent_unit_id, path_text
) AS (
    SELECT
        unit_id,
        parent_unit_id,
        CAST(unit_id AS CHAR(2000))
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        c.unit_id,
        c.parent_unit_id,
        CONCAT(p.path_text, '/', c.unit_id)
    FROM org_units AS c
    JOIN paths AS p
      ON c.parent_unit_id = p.unit_id
)
SELECT unit_id, path_text
FROM paths;
~~~

`CHAR(2000)` is an illustrative length and is not guaranteed to fit every tree or every string-size configuration. When the data may contain cycles, add cycle protection so the path does not grow indefinitely.

### 10.4. MariaDB: WITH RECURSIVE, but Different Operational Variable

MariaDB also supports `WITH RECURSIVE` in compatible versions:

~~~sql
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    JOIN unit_tree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

MariaDB uses the **`max_recursive_iterations`** setting to cap recursion iterations; this name **differs** from MySQL's `cte_max_recursion_depth`. Although the two engines share common roots, you should not assume their configurations and full feature sets are identical.

As in MySQL, pay attention to type/width inference from the anchor, cycles, and version-specific feature support.

### 10.5. SQL Server: WITH, Without RECURSIVE

This is a very important syntax difference:

~~~sql
;WITH unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    -- Anchor member
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    -- Recursive member
    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    INNER JOIN unit_tree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id
OPTION (MAXRECURSION 100);
~~~

In T-SQL:

- Write **`WITH`**, not `WITH RECURSIVE`.
- The recursive member must reference the CTE name and connect to the anchor using a set operator according to T-SQL rules; `UNION ALL` is the standard form and is required when joining an anchor to a recursive member in a SQL Server recursive CTE.
- The **`;` before `WITH`** terminates the preceding statement in the same batch; it is not a special recursive syntax keyword.
- `OPTION (MAXRECURSION 100)` sets the recursion limit on the **outer statement**. In SQL Server, the default is typically **100** if the hint is omitted, while `MAXRECURSION 0` removes the limit enforced by this hint.
- SQL Server restricts certain operations from being placed directly inside the recursive member, such as certain outer joins, aggregates, and subqueries. Check the documentation when writing complex expressions.

Do not use `MAXRECURSION 0` as a way to "fix" a query with a cycle. If the recursive member lacks a termination condition, removing the limit can cause the query to run indefinitely or consume massive resources.

In SQL Server, if you need to traverse deeper than the default limit, evaluate the data, cost, and safety constraints before adjusting the hint accordingly.

### 10.6. Oracle: Recursive Subquery Factoring with WITH

Oracle supports recursive queries using **`WITH`** without the `RECURSIVE` keyword familiar from PostgreSQL:

~~~sql
WITH unit_tree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units c
    JOIN unit_tree t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM unit_tree
ORDER BY depth, unit_id;
~~~

With **recursive subquery factoring**, Oracle requires declaring a **column alias list** for the CTE in the cases specified by its documentation. `UNION ALL` connects the anchor and recursive members according to Oracle's syntax; restrictions on expressions and referenced keys must be respected.

Oracle provides `SEARCH` and `CYCLE` clauses for recursive subquery factoring to control ordering and detect cycles, though the syntax and marker column definitions do not necessarily match PostgreSQL identically.

### 10.7. Oracle: CONNECT BY as an Alternative Hierarchical Syntax

An **Oracle-specific** approach is `START WITH ... CONNECT BY`, without writing a recursive CTE:

~~~sql
SELECT
    unit_id,
    parent_unit_id,
    unit_name,
    LEVEL - 1 AS depth
FROM org_units
START WITH unit_id = 2
CONNECT BY NOCYCLE PRIOR unit_id = parent_unit_id
ORDER SIBLINGS BY unit_id;
~~~

Meaning:

- `START WITH unit_id = 2`: selects Engineering as the starting node.
- `CONNECT BY PRIOR unit_id = parent_unit_id`: finds rows whose `parent_unit_id` equals the `unit_id` of the preceding parent row.
- `LEVEL` is Oracle's level pseudocolumn, **starting at 1** at the query's root node. Thus `LEVEL - 1` matches the `depth = 0` convention used in earlier examples.
- `NOCYCLE` allows the query to continue when a loop is detected rather than failing with a cycle error in the standard way.
- `ORDER SIBLINGS BY unit_id` sorts sibling nodes sharing the same parent by `unit_id`, which is well suited for displaying trees.

**Do not port `CONNECT BY` directly to PostgreSQL, MySQL, or SQL Server**; it is a hierarchical SQL feature of Oracle and a few engines with specific support.

One thing easily written backward in Oracle is `PRIOR`. For the **parent → child** direction:

~~~sql
CONNECT BY PRIOR unit_id = parent_unit_id
~~~

The keyword `PRIOR` indicates the parent-row side when walking downward. If you reverse direction to walk from child to parent, re-derive the condition according to the desired relationship rather than arbitrarily swapping column names.

### Quick Comparison Table

| DBMS | Recursive CTE declaration | Notable limit/cycle mechanisms |
| --- | --- | --- |
| PostgreSQL | `WITH RECURSIVE` | Array paths; `SEARCH`/`CYCLE` on supported versions |
| SQLite | `WITH RECURSIVE` | Termination condition in recursive member; specific rules for recursive SELECT |
| MySQL 8+ | `WITH RECURSIVE` | `cte_max_recursion_depth`; watch type inference from anchor |
| MariaDB | `WITH RECURSIVE` | `max_recursive_iterations`; watch column widths |
| SQL Server | `WITH` | `OPTION (MAXRECURSION n)`; recursive member has restrictions |
| Oracle | `WITH` (recursive subquery factoring) | `SEARCH`/`CYCLE` using Oracle syntax |
| Oracle hierarchical syntax | `START WITH ... CONNECT BY` | `LEVEL`, `NOCYCLE`, `ORDER SIBLINGS BY` |

## 11. Recursive Queries for Generating Date Series

Not every recursive CTE processes a tree. You can also use one to generate points in a time range, such as dates from 2026-11-14 to 2026-11-18.

### 11.1. PostgreSQL: Adding One Day to a DATE

~~~sql
WITH RECURSIVE calendar_days (day_value) AS (
    SELECT DATE '2026-11-14'

    UNION ALL

    SELECT day_value + 1
    FROM calendar_days
    WHERE day_value < DATE '2026-11-18'
)
SELECT day_value
FROM calendar_days
ORDER BY day_value;
~~~

Result:

| day_value |
| --- |
| 2026-11-14 |
| 2026-11-15 |
| 2026-11-16 |
| 2026-11-17 |
| 2026-11-18 |

In PostgreSQL, `DATE + INTEGER` returns `DATE`, so the data types of the anchor and recursive member match. Do not blindly replace it with `day_value + INTERVAL '1 day'` without checking types: adding an interval can produce a different type from the anchor in a recursive CTE that requires compatible branch types.

### 11.2. Date-Addition Syntax Differences Across DBMSs

| DBMS | Adding one day |
| --- | --- |
| PostgreSQL | `date_value + 1` with `DATE` type |
| MySQL/MariaDB | `DATE_ADD(date_value, INTERVAL 1 DAY)` |
| SQL Server | `DATEADD(DAY, 1, date_value)` |
| Oracle | `date_value + 1` with DATE type |
| SQLite | `date(date_value, '+1 day')`, returning a date string per SQLite date/time rules |

If an engine provides a dedicated sequence/series generator, such as PostgreSQL's `generate_series`, it may be clearer or more efficient than a recursive CTE for generating numbers or dates. **A recursive query is a tool**, not something you are forced to use for every sequence.

### 11.3. Why Date Queries Need Clear Boundaries

With the condition `day_value < DATE '2026-11-18'`, the recursive part still generates **the 18th** while processing the 17th, and then stops on the iteration that processes the 18th. This is a classic example of evaluating the condition on the **current row before generating the next row**.

If you want the result to stop at the 17th, adjust the condition or specify the boundary explicitly. Always clarify "is the end date inclusive?" in the business specification to avoid off-by-one bugs.

## 12. Path Columns and Tree Representation

### 12.1. Paths Help Display Branches Properly

If you only use `ORDER BY depth, unit_id`, nodes are grouped by level but may not appear directly underneath their parent when displayed. To display a tree in DFS-style order, you can carry a **path**:

~~~text
1                 Company
1 / 2             Engineering
1 / 2 / 4         Platform
1 / 2 / 4 / 7     Infrastructure
1 / 2 / 5         Data
1 / 2 / 5 / 8     BI
1 / 3             Sales
1 / 3 / 6         Regional
1 / 3 / 6 / 9     Retail
1 / 3 / 10        Customer Success
~~~

In PostgreSQL, an array of node IDs can serve both as a **path** and for cycle detection:

~~~sql
WITH RECURSIVE tree (
    unit_id, parent_unit_id, unit_name, depth, path_ids
) AS (
    SELECT
        unit_id,
        parent_unit_id,
        unit_name,
        0,
        ARRAY[unit_id]
    FROM org_units
    WHERE unit_id = 1

    UNION ALL

    SELECT
        child.unit_id,
        child.parent_unit_id,
        child.unit_name,
        parent.depth + 1,
        parent.path_ids || child.unit_id
    FROM org_units AS child
    JOIN tree AS parent
      ON child.parent_unit_id = parent.unit_id
    WHERE NOT (child.unit_id = ANY(parent.path_ids))
)
SELECT
    unit_id,
    unit_name,
    depth,
    path_ids
FROM tree
ORDER BY path_ids;
~~~

Sorting by the path-key array produces a branch-by-branch order based on node IDs. If you need to sort by **unit name**, **manual sort order**, or another priority column, you must design the path key accordingly rather than relying solely on `unit_id`.

### 12.2. String Paths Need Unambiguous Delimiters

Another approach is building a string like `'1/2/4/7'`. However, checking `LIKE '%2%'` to detect ID `2` in the path can falsely match ID `12` or `20`.

If you must use text, include delimiters and match the **entire token** such as `'/2/'`, while properly handling types, escaping, maximum length, and collation. Arrays or native DBMS path constructs are generally safer than ad-hoc string concatenation.

In MySQL, a growing string path also requires casting the anchor to a sufficient width; in SQL Server, `VARCHAR(MAX)`/`NVARCHAR(MAX)` or a specific size must be designed to match across both branches as supported.

## 13. Counting and Aggregating in Recursive Queries

Hierarchical problems frequently require:

- Counting the total number of people or departments under a node.
- Finding the maximum depth of a branch.
- Summing budgets or quantities across an entire subtree.
- Finding units in the same tree as another unit.

It is important to **separate the recursive row-generation phase from the aggregation phase**. Many DBMSs restrict using aggregate or window functions directly inside the recursive member. A straightforward approach is to **generate the node list first, then aggregate in the outer query**.

Example counting the depth and number of subordinates under Engineering:

~~~sql
WITH RECURSIVE subtree (
    unit_id, parent_unit_id, depth
) AS (
    SELECT unit_id, parent_unit_id, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT child.unit_id, child.parent_unit_id, parent.depth + 1
    FROM org_units AS child
    JOIN subtree AS parent
      ON child.parent_unit_id = parent.unit_id
)
SELECT
    COUNT(*) AS units_including_root,
    MAX(depth) AS max_depth
FROM subtree;
-- units_including_root = 5; max_depth = 2
~~~

In this example, the Engineering unit itself is counted as well. If the requirement is "number of subordinate units", that is `5 - 1 = 4` because the anchor returns exactly one row and the tree is acyclic.

### 13.1. Counting Multiple Trees at Once

When carrying `root_id` inside the CTE as in section 6, you can `GROUP BY root_id` to count each tree without writing a separate query per root.

### 13.2. Aggregating in Multi-Path Graphs

If a node can be reached via **multiple distinct paths**, a recursive CTE result with `UNION ALL` may contain the same node multiple times. In that case, `SUM(budget)` can **double-count budgets** even without an infinite cycle.

Before aggregating, determine whether the business requirement expects:

- **Each unique node** counted once, or
- **Each path** counted once, or
- **Each edge relationship** counted once?

If each unique node should be counted once, deduplicate by the **node key** at the appropriate stage before `SUM`, rather than assuming `SELECT DISTINCT` across all columns `(node_id, depth, path)` will eliminate repeated visits to the same node.

## 14. Performance: JOIN Conditions and Indexes Matter More Than Concise Syntax

A hierarchical query can generate a large number of rows, especially if the tree is wide or the graph has many paths.

### 14.1. Indexing the Parent Column

In the parent-to-child traversal example:

~~~sql
JOIN org_units AS child
  ON child.parent_unit_id = parent.unit_id
~~~

The DBMS frequently needs to look up **the children of a parent ID** repeatedly. An index on `parent_unit_id` can be helpful:

~~~sql
CREATE INDEX idx_org_units_parent
    ON org_units (parent_unit_id);
~~~

The primary key on `unit_id` typically already has its own index depending on DBMS behavior, which helps when walking upward from child to parent.

**Not every DBMS automatically creates an index on an FK column.** In PostgreSQL, the self-referencing FK `parent_unit_id` does not mean an index is created on that column by default. Before adding an index, weigh row count, child fan-out distribution, write overhead, and actual query patterns.

### 14.2. Considering Row Growth by Level

If each node has an average of `b` children, the theoretical number of rows at depth `d` of a balanced tree can approach `b^d`. This grows very rapidly as `b` and `d` increase. In a DAG with multiple paths to the same node, the number of **paths** can grow even faster than the number of distinct nodes.

Therefore, you should:

- Keep the anchor narrow enough.
- Filter data conditions as semantically accurately as possible.
- Include termination logic and cycle detection.
- Avoid carrying large text columns unnecessarily through every iteration.
- Consider a business-level depth limit.
- Use appropriate indexes and measure on representative data.

### 14.3. Using EXPLAIN

In PostgreSQL:

~~~sql
EXPLAIN
WITH RECURSIVE unit_tree (
    unit_id, parent_unit_id, depth
) AS (
    SELECT unit_id, parent_unit_id, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT c.unit_id, c.parent_unit_id, t.depth + 1
    FROM org_units AS c
    JOIN unit_tree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT *
FROM unit_tree;
~~~

The execution plan may show a **Recursive Union** and **WorkTable Scan** step, depending on version and plan. You can use `EXPLAIN (ANALYZE, BUFFERS)` to measure actual execution, but only run it on queries that **already have a reliable termination condition**. `ANALYZE` actually executes the statement; never run it on a recursive query that might loop infinitely.

On the 12-row sample dataset, a sequential scan can be faster than using an index. Do not conclude an index is "ineffective" simply because the DBMS chooses a sequential scan on a very small table.

## 15. Correctness When Data Changes

### 15.1. Reading Data Within a Single Query

A recursive CTE is a single SQL statement. How a SQL statement observes concurrent changes depends on the DBMS's **isolation model and MVCC/locking** behavior.

Do not assume that every DBMS and every isolation level provides the exact same immutable snapshot across all recursive steps. If the business requires an exact point-in-time report, determine the appropriate transaction isolation level and snapshot semantics for your DBMS.

### 15.2. Inserts, Deletes, or Reparenting Can Move an Entire Subtree

If a unit is moved from Engineering to Sales via `UPDATE parent_unit_id`, it and all its descendants will appear under the Sales branch on the next query.

When updating parent–child relationships, verify:

- Does the new parent exist?
- Is the new parent **a descendant of the node being moved**? If so, the update will introduce a cycle.
- Are there level limits or organizational tier rules?
- Does any application store precomputed paths or child counts that must be updated as well?
- Could concurrent updates create an invalid state if the check and write are not properly synchronized?

An FK only ensures the parent exists; it does not prevent **choosing a descendant as the new parent**. If the data must always remain a tree, enforce cycle checks in application logic or supplementary constraint mechanisms capable of protecting concurrent transactions.

### 15.3. Recursion Does Not Guarantee the Underlying Data Is a Tree

A self-referencing table only establishes **parent–child links**; it does not prove that:

- There is only one root.
- Every node is reachable from the desired root.
- There are no cycles.
- There are no implicit business relationships to consider.

In our sample data there are two roots; therefore, anchoring with `WHERE unit_id = 1` excludes Partners (`11`) and Alliances (`12`). That is **correct for the chosen starting point**, not a bug in the recursive CTE.

## 16. When Should You Avoid Recursive Queries?

Recursive CTEs are especially well suited when:

- You have a tree or graph with an **unfixed** number of levels.
- You need the list of **all descendants or ancestors**.
- You need to traverse a dependency structure from a starting point.
- You want to process entire paths or aggregate branch data directly in SQL.

However, it is not the only solution:

| Problem | Approach to consider |
| --- | --- |
| Only direct children needed | `SELECT ... WHERE parent_id = ?`, no recursion needed |
| Very large tree, extremely frequent descendant queries | Closure table or materialized path, at the cost of maintenance |
| Only need a number/date sequence in PostgreSQL | `generate_series` |
| Complex graph with shortest/weighted paths | Graph engine or specialized algorithm may fit better |
| Rarely changing tree, heavy read display | Caching or derived structures as needed |
| Very small, fixed number of levels | Explicit `JOIN`s may suffice, though less flexible if depth grows |

### Adjacency List, Materialized Path, and Closure Table

The table `org_units(unit_id, parent_unit_id)` is an **adjacency list** model: each node stores a reference to its parent.

- **Adjacency list:** updating relationships is relatively natural; finding all descendants typically uses a recursive CTE.
- **Materialized path:** each node stores its full path from the root; allows prefix filtering, but must be maintained on reparenting and requires careful delimiter/type handling.
- **Closure table:** stores `(ancestor_id, descendant_id, distance)` pairs; querying ancestors/descendants is fast by key, but pairs must be updated when the tree changes.

Choose a model based on read/write ratio, depth, breadth, and consistency requirements. **Do not rush to precompute and store every recursive result** if the current model and indexes already perform well.

## 17. Common Mistakes

| Mistake or misconception | Impact | How to address |
| --- | --- | --- |
| Missing anchor | No clear starting set | Write the anchor part independently first |
| Forgetting `UNION ALL`/branch connector | Invalid recursive CTE syntax | Follow the DBMS syntax |
| Not referencing the CTE in the recursive member | No actual recursive expansion | `JOIN ten_cte` to generate subsequent rows |
| No stopping condition or cyclic data | Can loop infinitely / hit resource limits | Termination condition, cycle detection, depth limit |
| Assuming `UNION` stops all loops | Rows with new `depth`/`path` remain distinct | Track visited nodes along the path |
| Forgetting the anchor is also in the result | Includes starting node when only descendants are wanted | Filter `depth > 0` or adjust the formula |
| Reversing the parent–child condition | Walks up instead of down, or mismatched results | Clearly distinguish parent and child columns |
| Assuming recursive CTE returns tree order | Order is not guaranteed | `ORDER BY`/`SEARCH`/path key |
| Relying on outer `LIMIT 100` to stop infinite loops | May still execute excessive work before limiting | Stop expansion inside the recursive member |
| Using `WITH RECURSIVE` on SQL Server | Syntax error | Use `WITH` and `OPTION (MAXRECURSION n)` |
| Using PostgreSQL-style `WITH RECURSIVE` on Oracle | Dialect incompatibility | Use Oracle recursive `WITH` or `CONNECT BY` |
| Forgetting Oracle `LEVEL` starts at 1 | Depth off by 1 | Use `LEVEL - 1` when root should have depth 0 |
| Forgetting anchor type in MySQL for long paths | Width error or string truncation | `CAST` anchor to sufficient width and verify |
| Combining `MAXRECURSION 0` with an untested query | Removes defensive limit | Keep a safe limit and check for cycles |
| Aggregating directly inside recursive member where disallowed | Dialect syntax/semantic error | Generate rows first, aggregate in outer query |
| Counting each path as a distinct node | Inflated counts or budgets | Define the grain and deduplicate on the proper key |
| Starting from one root and assuming the whole table was traversed | Omits other trees | If the full forest is needed, anchor all root nodes |
| Missing index on `parent_unit_id` on large tables | Each step may incur costly scans | Consider an index aligned with traversal direction |

## 18. Practice Exercises

Use the initial `org_units` table from section 2. Exercises asking for expected output assume the data **has no cycles**. Questions referencing a specific dialect should be answered for that DBMS.

### Exercise 1 — Generate Numbers from 1 to 10

Write a recursive CTE in PostgreSQL to generate a single column `n` with values from `1` to `10`, inclusive.

**Answer:**

~~~sql
WITH RECURSIVE numbers (n) AS (
    SELECT 1

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 10
)
SELECT n
FROM numbers
ORDER BY n;
~~~

The result has **10 rows**. When reaching `n = 10`, the recursive member does not generate `11` because `n < 10` is false.

### Exercise 2 — Find All Descendants of Engineering

The Engineering unit has `unit_id = 2`. Write a SQL query retrieving **only its descendants**, excluding Engineering itself, along with their depth.

**Answer:**

~~~sql
WITH RECURSIVE subtree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    JOIN subtree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM subtree
WHERE depth > 0
ORDER BY depth, unit_id;
~~~

Result: `4 Platform (1)`, `5 Data (1)`, `7 Infrastructure (2)`, `8 BI (2)`. There are **4 descendants**.

### Exercise 3 — Find Ancestors of Retail

Retail has `unit_id = 9`. Find the path from Retail up to Company.

**Answer:**

~~~sql
WITH RECURSIVE ancestors (
    unit_id, parent_unit_id, unit_name, distance
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 9

    UNION ALL

    SELECT
        p.unit_id, p.parent_unit_id, p.unit_name, a.distance + 1
    FROM org_units AS p
    JOIN ancestors AS a
      ON p.unit_id = a.parent_unit_id
)
SELECT unit_id, unit_name, distance
FROM ancestors
ORDER BY distance;
~~~

Result in order: Retail (`9`), Regional (`6`), Sales (`3`), Company (`1`), with `distance` from `0` to `3`.

### Exercise 4 — Two Roots

Why does a query anchored with `WHERE unit_id = 1` omit `Partners` and `Alliances`? Write the anchor condition to retrieve **both trees**.

**Answer:** because `Partners` has `unit_id = 11` and is **another root node**, not a descendant of Company. Use the anchor:

~~~sql
SELECT unit_id, parent_unit_id, unit_name, 0
FROM org_units
WHERE parent_unit_id IS NULL
~~~

Then the recursive member finds their respective children. With the sample data, there are **12 units** in total across the two trees.

### Exercise 5 — Level Limit

Starting from Company (`1`), if the recursive part has the condition `WHERE parent.depth < 2`, what is the deepest level returned?

**Answer:** the anchor is at `depth = 0`; levels `1` and `2` are generated, while level `3` is not. Units `Infrastructure (7)`, `BI (8)`, and `Retail (9)` at level 3 will not appear. `Customer Success (10)` is at level 2 and will still appear.

### Exercise 6 — Distinguishing UNION and UNION ALL with Depth

Someone claims: "If a tree has a cycle, just changing `UNION ALL` to `UNION` always makes the query stop." True or false?

**Answer:** **false**. If the CTE includes `(unit_id, depth)`, the same `unit_id` traversing a cycle can reappear with a new `depth`; the rows differ, so `UNION` cannot deduplicate them. You need cycle detection by node key along the path, a supported `CYCLE` clause, or an appropriate visited strategy.

### Exercise 7 — Rewrite for SQL Server

Convert the query retrieving the Engineering tree to T-SQL.

**Answer:**

~~~sql
;WITH subtree (
    unit_id, parent_unit_id, unit_name, depth
) AS (
    SELECT unit_id, parent_unit_id, unit_name, 0
    FROM org_units
    WHERE unit_id = 2

    UNION ALL

    SELECT
        c.unit_id, c.parent_unit_id, c.unit_name, t.depth + 1
    FROM org_units AS c
    JOIN subtree AS t
      ON c.parent_unit_id = t.unit_id
)
SELECT unit_id, unit_name, depth
FROM subtree
ORDER BY depth, unit_id
OPTION (MAXRECURSION 100);
~~~

There is no `RECURSIVE` keyword. The `OPTION (MAXRECURSION 100)` hint is a T-SQL limit, not part of PostgreSQL.

### Exercise 8 — Rewrite for Oracle CONNECT BY

Use `START WITH` and `CONNECT BY` to retrieve the units belonging to the Engineering branch.

**Answer:**

~~~sql
SELECT
    unit_id,
    unit_name,
    LEVEL - 1 AS depth
FROM org_units
START WITH unit_id = 2
CONNECT BY NOCYCLE PRIOR unit_id = parent_unit_id
ORDER SIBLINGS BY unit_id;
~~~

`LEVEL - 1` gives Engineering depth `0`. `NOCYCLE` helps prevent cycle errors in Oracle's hierarchical model.

### Exercise 9 — Suggest an Index

Given an `org_units` table with several million rows where queries predominantly traverse **from parent to child**, which index should be considered?

**Suggested answer:**

~~~sql
CREATE INDEX idx_org_units_parent
    ON org_units (parent_unit_id);
~~~

The join condition searches for `child.parent_unit_id = parent.unit_id`, so an index on `parent_unit_id` can help locate children. Always inspect the actual execution plan and write overhead rather than treating an index as a guarantee of performance in every scenario.

### Exercise 10 — Why Adding a Final LIMIT Is Not Enough to Prevent Cycles

A recursive query on a tree fails with a loop error. Someone suggests simply adding:

~~~sql
SELECT *
FROM recursive_result
ORDER BY unit_id
LIMIT 20;
~~~

**Answer:** `ORDER BY` may need to read, sort, or process many rows before `LIMIT` can be applied. The termination condition of the recursive member remains unfixed, and the query can exhaust resources or hit the recursion limit. You must prevent revisiting nodes along a path, enforce a meaningful depth cap, and fix the underlying cause of the cycle.

### Exercise 11 — Choosing JOIN Direction

In which scenario is each of the following two conditions used?

~~~sql
-- A
child.parent_unit_id = parent.unit_id

-- B
parent.unit_id = current.parent_unit_id
~~~

**Answer:** A is appropriate when **walking down** the tree, finding child units from a unit. B is appropriate when **walking up** the tree, finding the parent of the current node. Alias names can change, but the join direction must match the entity relationship.

### Exercise 12 — Query Returning Zero Rows

If the anchor is:

~~~sql
SELECT unit_id, parent_unit_id, unit_name, 0
FROM org_units
WHERE unit_id = 999;
~~~

and there is no unit 999, how many rows does the recursive CTE return?

**Answer:** **0 rows**. The anchor produces no rows, so the recursive member has no input rows to expand. This is a valid query with an empty result, not an error from a missing termination condition.

## 19. Mental Checklist Before Writing a Recursive CTE

When facing a recursive problem, ask yourself these questions:

1. **What are the starting nodes?** A specific ID, all root nodes, or multiple nodes matching a condition?
2. **What is the traversal step?** Moving to children, moving to parents, or traversing an edge table?
3. **What information must each CTE row carry?** ID, parent ID, depth, root ID, path, accumulated values?
4. **What is the termination condition?** No more adjacent nodes, reaching a max depth, reaching a target, or node already visited?
5. **Can the data contain cycles or multiple paths to the same node?**
6. **Does one result row represent a node or a path?** This affects `UNION ALL`, `DISTINCT`, and aggregation.
7. **Should output order be by level or by branch?** Do you need `SEARCH`, `path`, or a specific `ORDER BY`?
8. **Which dialect is running?** PostgreSQL/SQLite/MySQL/MariaDB use `WITH RECURSIVE`; SQL Server/Oracle use `WITH`; Oracle also offers `CONNECT BY`.
9. **What are the technical limits and appropriate indexes?** Depth, timeout, index aligned with traversal direction, statistics, and execution plan.
10. **Will the results be used downstream for sums or permissions?** If so, avoid double-counting nodes and clearly define access rules across levels.

## 20. Summary

**Recursive CTEs** enable SQL to handle relationships of **unknown depth**, especially organizational trees, product hierarchies, task dependencies, and graph paths. A reliable recursive query has:

- **An anchor** to produce the starting rows.
- **A recursive member** to generate subsequent rows from previously discovered ones.
- **A termination condition and cycle protection** suited to data quality and business requirements.
- **Auxiliary columns** such as `depth`, `root_id`, and `path` when counting, displaying, or tracking paths.
- **Explicit output ordering** when results must be deterministic.

Syntax **varies by DBMS**: `WITH RECURSIVE` in PostgreSQL, SQLite, MySQL 8+, and MariaDB; `WITH ... OPTION (MAXRECURSION n)` in SQL Server; recursive `WITH` or `START WITH ... CONNECT BY` in Oracle. Therefore, always verify the **dialect, version, and execution limits** before porting queries across systems.

The most important principle is understanding **"where to start, which edge to expand along, and when to stop."** Once those three points are clear, recursive queries become a natural and powerful way to query hierarchical data directly in SQL.
