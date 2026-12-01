# Cycle Detection and Avoiding Infinite Loops

Recursive queries in SQL are extremely useful when data has a **hierarchical** or **graph** structure: finding all employees under a manager, listing subcategories, traversing software package dependencies, following referral chains, or finding all nodes reachable from a starting node.

However, data is not always a perfect tree. A category might accidentally point back to a child category; an employee might be assigned a manager in a loop; or a completely valid business graph might contain paths returning to an earlier node. If each recursive step keeps generating rows without cycle detection, the query can **run forever, exhaust resources, or be aborted by the DBMS for exceeding limits**.

This lesson belongs to **Database SQL → Recursive Queries → Cycle Detection and Avoiding Infinite Loops**. It explains how to detect cycles along **the active path**, how to track visited nodes using arrays, how to use PostgreSQL's `CYCLE` clause, the role and limitations of `UNION`, how to apply depth limits as a safeguard, and key differences across SQL DBMSs.

Practical examples primarily use **PostgreSQL**. Snippets intentionally illustrating dangerous queries are clearly marked and should not be executed.

## 1. From Recursive Queries to Infinite Loop Risks

A recursive CTE uses `WITH RECURSIVE` syntax in PostgreSQL:

```sql
WITH RECURSIVE cte_name AS (
    -- Anchor part
    SELECT ...

    UNION ALL

    -- Recursive part: references cte_name
    SELECT ...
    FROM some_table AS t
    JOIN cte_name AS r
      ON ...
    WHERE ...
)
SELECT ...
FROM cte_name;
```

Think of it in three parts:

1. **Anchor:** produces the starting rows, such as root node `1`.
2. **Recursive term:** from rows produced in the previous round, finds the next rows.
3. **Termination condition:** no new rows remain to continue, or an intentional rule stops further expansion.

Omitting `WHERE` in the recursive part does not automatically cause an infinite loop; if the source relationship ends, eventually no new rows match. However, if a repeatable loop exists, `UNION ALL` continuously creates new visits.

### What Is a Cycle?

Treat each relationship record as a directed edge `from_node → to_node`:

```text
1 → 2 → 4 → 5
    ↑       │
    └───────┘
```

From node 2 you can walk:

```text
2 → 4 → 5 → 2 → 4 → 5 → 2 → ...
```

The path returns to node `2`. That is a **cycle**.

A special case is a **self-loop**:

```text
6 → 6 → 6 → ...
```

Cycles can also involve more nodes. If the recursive term keeps following edges that form a cycle, the steps have no natural stopping point.

### Cycles Differ from Reaching the Same Node via Two Different Paths

Consider this structure:

```text
    1
   / \
  2   3
   \ /
    4
```

Both paths `1→2→4` and `1→3→4` meet at node `4`. This is **convergence**, not a cycle along either path, because neither path returned to a node already visited earlier along **that same path**.

This distinction is vital:

- **Per-path cycle detection:** is the next node already in the node sequence of the current path?
- **Global deduplication:** has a node appeared anywhere in any path so far?

These two questions serve different problems. If you need to list all **simple paths** (without repeating nodes), you must not discard a valid path merely because another path also visited that node.

## 2. Creating a Practice Graph with Cycles and Converging Paths

In PostgreSQL, create the following **temporary table** in a practice session. Temporary tables live for the duration of the session; if a table with this name already exists, start a new session or choose another name before re-running.

```sql
CREATE TEMP TABLE graph_edges_228 (
    edge_id   INTEGER PRIMARY KEY,
    from_node INTEGER NOT NULL,
    to_node   INTEGER NOT NULL
);

INSERT INTO graph_edges_228 (edge_id, from_node, to_node)
VALUES
    (1,  1, 2),
    (2,  1, 3),
    (3,  2, 4),
    (4,  3, 4),
    (5,  4, 5),
    (6,  5, 2),
    (7,  3, 6),
    (8,  6, 6),
    (9,  5, 7),
    (10, 8, 9),
    (11, 9, 8);

SELECT edge_id, from_node, to_node
FROM graph_edges_228
ORDER BY edge_id;
```

Visualizing the graph:

```text
         ┌───────────────┐
         │               ▼
         │       1 ──→ 2 ──→ 4 ──→ 5 ──→ 7
         │       │          ▲      │
         │       └──→ 3 ───┘      │
         │            │           │
         └────────────┼───────────┘
                      ▼
                      6 ↺

         8 ──→ 9
         ↑     │
         └─────┘
```

Intentional features:

| Edge or path | Role |
| --- | --- |
| `1→2→4→5→2` | Three-node cycle `2,4,5` |
| `6→6` | Self-loop back to node `6` |
| `1→2→4` and `1→3→4` | Two distinct paths reaching `4`, not a cycle |
| `5→7` | Branch terminating normally |
| `8→9→8` | Cycle in a component **unreachable from root node 1** |

Starting traversal from node 1 reaches nodes `1,2,3,4,5,6,7`. Nodes `8,9` have no path from node 1 and do not appear in traversals starting at 1.

This also serves as a reminder that **finding no cycles from one root does not prove the entire graph is cycle-free**.

## 3. What Does an Unsafe Recursive Query Look Like?

Consider the following illustrative structure:

```sql
-- DANGER: DO NOT RUN ON A CYCLIC GRAPH.
-- No visited-node check and no depth limit.
--
-- WITH RECURSIVE walk(node_id) AS (
--     SELECT 1
--     UNION ALL
--     SELECT e.to_node
--     FROM walk AS w
--     JOIN graph_edges_228 AS e
--       ON e.from_node = w.node_id
-- )
-- SELECT * FROM walk;
```

From 1, the query generates `2` and `3`; from 2 it generates 4; from 4 it generates 5; from 5 it generates 2 again. Recursive iterations repeat endlessly.

In PostgreSQL, this recursion does not automatically recognize "node 2 was already seen" when using `UNION ALL`. Never treat an outer `LIMIT` as a complete safeguard: whether early termination occurs depends on the plan, outer `ORDER BY`, `JOIN`, aggregation, and client fetch behavior. On many DBMSs, such a query may eventually hit a system recursion cap; that is an emergency circuit breaker, **not a proper cycle-handling algorithm**.

**Goal of the solution:** right when generating the next node, determine whether that node creates a cycle on the current path and decide whether to **flag it** or **stop expanding it**.

## 4. Proactive Approach: Storing the Traversed Path in a PostgreSQL Array

An intuitive strategy is carrying a `path` column containing nodes visited along **the current path**.

Rules:

1. Anchor from node 1 starts with `path = [1]`.
2. When stepping from current node `u` to node `v`, check whether **`v` is already in `path`**.
3. If not: append `v` to `path` and continue recursing.
4. If yes: this edge **closes a cycle**; flag that row and stop expanding that path.

In PostgreSQL, you can use:

- `ARRAY[1]::INTEGER[]` to initialize the array.
- `path || next_node` to append an element.
- `next_node = ANY(path)` to check if the element is already in the array.
- `depth + 1` to track depth.

### 4.1. Detecting and Flagging Cycles Simultaneously

```sql
WITH RECURSIVE walk(node_id, depth, path, is_cycle) AS (
    SELECT
        1::INTEGER             AS node_id,
        0::INTEGER             AS depth,
        ARRAY[1]::INTEGER[]    AS path,
        FALSE                  AS is_cycle

    UNION ALL

    SELECT
        e.to_node,
        w.depth + 1,
        w.path || e.to_node,
        e.to_node = ANY(w.path) AS is_cycle
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE NOT w.is_cycle
)
SELECT node_id, depth, path, is_cycle
FROM walk
ORDER BY path;
```

**The key lies in two places:**

```sql
e.to_node = ANY(w.path)
```

detects that the next node has already appeared earlier in the path, while:

```sql
WHERE NOT w.is_cycle
```

prevents **expanding from a row already flagged as a cycle**. The cycle-closing row is still emitted for diagnostics, without generating further descendants.

Notable paths:

| `path` | `is_cycle` | Interpretation |
| --- | --- | --- |
| `{1}` | false | Start at root |
| `{1,2,4,5,2}` | true | Returns to node 2 |
| `{1,3,6,6}` | true | Self-loop at node 6 |
| `{1,3,4,5,2}` | false | No repeated node on this path, even though node 2 appeared on another path |
| `{1,3,4,5,2,4}` | true | Returns to node 4 within the current path |
| `{1,2,4,5,7}` | false | Path terminates normally |

Note: the result can contain **multiple rows with the same `node_id`** if different paths reach that node. For example, node 4 has paths `1→2→4` and `1→3→4`; both are retained because they are distinct paths.

### 4.2. Why Check Each Row's Path Instead of a Global List?

Suppose one path has reached node 4 via `1→2→4`. Then another path `1→3→4` reaches 4. If the goal is listing **all paths**, the second path is still valid and must not be marked a cycle simply because node 4 appeared on another branch.

The condition:

```sql
e.to_node = ANY(w.path)
```

evaluates against `w.path` of **the row currently being expanded**, accurately answering "has this path already visited that node?"

### 4.3. Using the Status Column to Report Data Errors

If a category-management domain requires the structure to be a strict tree, any row with `is_cycle = TRUE` indicates corrupted data needing investigation.

```sql
WITH RECURSIVE walk(node_id, depth, path, is_cycle) AS (
    SELECT 1, 0, ARRAY[1]::INTEGER[], FALSE
    UNION ALL
    SELECT
        e.to_node,
        w.depth + 1,
        w.path || e.to_node,
        e.to_node = ANY(w.path)
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE NOT w.is_cycle
)
SELECT node_id, depth, path
FROM walk
WHERE is_cycle
ORDER BY path;
```

This query surfaces cycle-closing paths from node 1, such as `{1,2,4,5,2}` and `{1,3,6,6}`.

Do not confuse "stopping on cycle detection" with "fixing the cycle." The CTE merely prevents infinite looping and supplies evidence so data owners can repair invalid relationships if cycles are disallowed by business rules.

## 5. Variant: Filtering Out Cycle-Causing Edges Before Generating Rows

If you only want to traverse non-repeating paths and **do not need to display the cycle-closing edge**, filter right in the recursive term:

```sql
WITH RECURSIVE simple_paths(node_id, depth, path) AS (
    SELECT
        1::INTEGER,
        0::INTEGER,
        ARRAY[1]::INTEGER[]

    UNION ALL

    SELECT
        e.to_node,
        s.depth + 1,
        s.path || e.to_node
    FROM simple_paths AS s
    JOIN graph_edges_228 AS e
      ON e.from_node = s.node_id
    WHERE NOT (e.to_node = ANY(s.path))
)
SELECT node_id, depth, path
FROM simple_paths
ORDER BY path;
```

Main differences:

| Strategy | Cycle-closing row | Continues expanding cycle? | When to use |
| --- | --- | --- | --- |
| Compute `is_cycle` then `WHERE NOT w.is_cycle` next step | Present, with `is_cycle = TRUE` | No | Want to **detect and report** cycle-forming paths |
| `WHERE NOT (e.to_node = ANY(s.path))` during expansion | Absent | No | Want **only simple paths** without repeated nodes |

Both prevent infinite loops when `node_id` is a deterministic identifier and path checking is written properly.

### 5.1. When `node_id` Can Be NULL

In our sample table, `from_node` and `to_node` have `NOT NULL` constraints. This lets the expression:

```sql
e.to_node = ANY(s.path)
```

evaluate cleanly to TRUE or FALSE for nodes. If node identifiers can be `NULL`, three-valued logic can yield `UNKNOWN`; `NOT UNKNOWN` remains `UNKNOWN`, and `WHERE` drops edges in ways that may not match business intent.

For tree/graph structures, use **non-NULL node identifiers** whenever possible. If missing values must be supported, explicitly define whether two `NULL`s count as the same node and write comparisons accordingly.

### 5.2. Path Arrays Are Not Cost-Free

Tracking `path` increases row width at each step. On very deep or densely branching graphs, the number of simple paths can be enormous even without cycles. Weigh this cost carefully; cycle detection solves **infinite looping from revisiting nodes**, not query size or speed in general.

## 6. Cleaner Approach in PostgreSQL: The CYCLE Clause

Since **PostgreSQL 14**, recursive CTEs support the `CYCLE` clause, letting the DBMS automatically track paths and flag revisits to a cycle key.

Example on the same graph:

```sql
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1::INTEGER, 0::INTEGER

    UNION ALL

    SELECT e.to_node, w.depth + 1
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
)
CYCLE node_id SET is_cycle USING path_nodes
SELECT node_id, depth, is_cycle, path_nodes
FROM walk
ORDER BY path_nodes;
```

Core syntax:

```sql
CYCLE node_id SET is_cycle USING path_nodes
```

Meaning:

- `node_id`: column acting as the **cycle-detection key**.
- `is_cycle`: flag column indicating whether **a key value already on the current path was revisited**.
- `path_nodes`: path column added by the DBMS to track the sequence of key values.

PostgreSQL automatically injects path tracking and prevents infinite expansion from rows marked as cycles. Like the manual array approach, **cycle-closing rows can still appear** with `is_cycle = TRUE` for inspection, without expanding further.

### 6.1. Returning Only Non-Cycle Rows

```sql
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1::INTEGER, 0::INTEGER
    UNION ALL
    SELECT e.to_node, w.depth + 1
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
)
CYCLE node_id SET is_cycle USING path_nodes
SELECT node_id, depth
FROM walk
WHERE NOT is_cycle
ORDER BY depth, node_id;
```

`WHERE NOT is_cycle` in the final query **excludes cycle-closing rows from display**. It is not the sole safeguard stopping recursion: the `CYCLE` mechanism already prevents further expansion inside the CTE.

### 6.2. Choosing a Cycle Key That Matches State Identity

Suppose multi-tenant data uses `(tenant_id, node_id)`. Two rows with the same `node_id` in different tenants are not the same node. In PostgreSQL, you can specify multiple columns:

```sql
-- Illustrating PostgreSQL syntax for a composite cycle-detection key
CYCLE tenant_id, node_id SET is_cycle USING path_nodes
```

Fundamental rule: **the cycle-detection key must uniquely identify a state whose revisit constitutes a loop**.

If a record can legitimately be visited in multiple distinct **valid states** (for instance, same location under a different travel mode), using `node_id` alone may stop too early. Conversely, including `depth` in the cycle key defeats node-level cycle detection, because every revisit at a new depth has a different `depth` and is never recognized as the same key.

### 6.3. Choosing Between `CYCLE` and Manual Arrays

| Criterion | PostgreSQL `CYCLE` | Manual path array and `ANY` |
| --- | --- | --- |
| Conciseness | Concise, directly states intent | Must manually declare `path` and `is_cycle` |
| Cycle flagging | Automatically generates flag column | Write comparison logic manually |
| Customizing path representation | Follows DBMS-defined format rules | Full control over type and storage |
| Portability | Exact syntax not present on all DBMSs | PostgreSQL arrays aren't universal either; idea ports to other types |
| Multi-column cycle detection | List multiple key columns | Store composite keys in an equivalent structure |
| Query complexity | Still depends on paths/rows generated | Also depends on depth and path count |

`CYCLE` makes queries cleaner to read, yet **does not replace choosing the right root, identity key, business rules, and result-volume bounds**.

## 7. CYCLE vs. UNION and UNION ALL

Another common misconception is: "Switching `UNION ALL` to `UNION` automatically eliminates all cycles."

That is **true only in special forms of queries**.

### 7.1. When You Only Need Reachable Nodes: `UNION` Can Terminate

`UNION` (without `ALL`) removes duplicate rows in recursive results. If the CTE keeps **only a single `node_id` column**, the node count is finite, and each node only needs to appear once, you can write:

```sql
WITH RECURSIVE reachable(node_id) AS (
    SELECT 1::INTEGER

    UNION

    SELECT e.to_node
    FROM reachable AS r
    JOIN graph_edges_228 AS e
      ON e.from_node = r.node_id
)
SELECT node_id
FROM reachable
ORDER BY node_id;
```

Result: nodes **1, 2, 3, 4, 5, 6, 7** — each once.

Why does it terminate despite `2→4→5→2` and `6→6`?

- When recursion regenerates `(node_id=2)`, which already exists, `UNION` drops the duplicate.
- Once no **new nodes** are added, nothing remains to expand and the query stops.
- The number of distinct `node_id` values in the graph is finite.

This works well when the goal is **reachability**: finding which nodes are reachable from the root, without needing individual paths or explicit cycle diagnostics.

### 7.2. `UNION` Does Not Protect If Rows Also Carry Changing `depth` or `path`

Consider an example with a depth limit so it runs safely:

```sql
WITH RECURSIVE visit(node_id, depth) AS (
    SELECT 1::INTEGER, 0::INTEGER

    UNION

    SELECT e.to_node, v.depth + 1
    FROM visit AS v
    JOIN graph_edges_228 AS e
      ON e.from_node = v.node_id
    WHERE v.depth < 5
)
SELECT node_id, depth
FROM visit
ORDER BY depth, node_id;
```

Despite `UNION`, the same `node_id` at **different depths** forms distinct rows:

```text
(2, 1)  differs from  (2, 4)
(4, 2)  differs from  (4, 5)
```

If you remove `WHERE v.depth < 5` here, the cycle keeps generating rows with ever-larger `depth`, so `UNION` cannot eliminate them via full-row comparison.

With a `path` column it is even clearer: each loop produces a longer array, making every row distinct. Whenever you carry path or depth, use **real cycle-detection logic**.

### 7.3. `UNION` Can Collapse Valid Distinct Paths

For paths `1→2→4` and `1→3→4`, a query keeping only `node_id` with `UNION` returns node `4` once. That is right for "is 4 reachable?", but wrong for "what paths lead from 1 to 4?"

**Pick the strategy to fit the problem:**

| Goal | Usually appropriate approach |
| --- | --- |
| Set of reachable nodes, paths not needed | `UNION` CTE holding only node identifiers |
| Enumerate all non-repeating paths | `UNION ALL` + `path` column + check node not yet on path |
| Diagnose cycle-forming edges | `CYCLE` or explicit `is_cycle` column |
| Simply check whether any cycle exists in traversal scope | Use cycle flag and summarize with aggregate/`EXISTS` |
| Very large graph traversal | Needs dedicated strategy for result volume, indexes, limits, and data model |

## 8. Depth Limits Are a Safety Layer, Not Proof of No Cycles

Even with cycle detection, a query might traverse too deeply or generate too many valid paths. A practical guardrail is a **depth limit**.

```sql
WITH RECURSIVE limited_walk(node_id, depth, path) AS (
    SELECT 1::INTEGER, 0::INTEGER, ARRAY[1]::INTEGER[]

    UNION ALL

    SELECT e.to_node,
           w.depth + 1,
           w.path || e.to_node
    FROM limited_walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE w.depth < 4
      AND NOT (e.to_node = ANY(w.path))
)
SELECT node_id, depth, path
FROM limited_walk
ORDER BY depth, path;
```

How `WHERE w.depth < 4` works:

- Anchor is at depth `0`.
- Rows at depths 0, 1, 2, 3 can generate next rows.
- Rows generated at depth **4** are not expanded further.
- Output spans depths 0 through **4 edges** from the root.

This limit is a **result contract**: the query traverses at most four hops. It may omit valid nodes at greater depths.

### Why Not Rely on Depth Limits Alone?

A 3-node cycle gets "cut off" at depth 4, yet the query cannot tell why a path stopped: whether it reached a leaf, hit a cycle, or hit the cap. With only a depth limit, node-repeating paths still appear in the output.

Therefore, when you need both correctness and stability:

- Use **cycle detection** to prevent revisiting nodes per your rules.
- Optionally add a **depth limit** to bound business scope.
- When hitting the limit, surface that fact explicitly rather than silently assuming results are complete.

### Tracking When the Depth Limit Is Reached

Example adding a status label to rows at the maximum depth:

```sql
WITH RECURSIVE limited_walk(node_id, depth, path) AS (
    SELECT 1, 0, ARRAY[1]::INTEGER[]
    UNION ALL
    SELECT e.to_node, w.depth + 1, w.path || e.to_node
    FROM limited_walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE w.depth < 4
      AND NOT (e.to_node = ANY(w.path))
)
SELECT
    node_id,
    depth,
    path,
    CASE WHEN depth = 4 THEN 'at_depth_limit'
         ELSE 'within_limit'
    END AS depth_status
FROM limited_walk
ORDER BY depth, path;
```

The `depth_status` column only reports that a row **is at the depth cap**, not whether valid outgoing paths still exist. To know if valid unvisited edges remain beyond the cutoff, check outgoing edges separately against the row's `path`.

## 9. DBMS Resource Safeguards

DBMSs generally provide runtime, recursion-step, or resource caps to protect systems from runaway queries. They **do not replace proper termination algorithms**.

### PostgreSQL: `statement_timeout`

In a practice session, you can set a transaction-local timeout:

```sql
BEGIN;

SET LOCAL statement_timeout = '3s';

-- Place an appropriately guarded recursive query here.
WITH RECURSIVE reachable(node_id) AS (
    SELECT 1::INTEGER
    UNION
    SELECT e.to_node
    FROM reachable AS r
    JOIN graph_edges_228 AS e
      ON e.from_node = r.node_id
)
SELECT node_id
FROM reachable
ORDER BY node_id;

ROLLBACK;
```

`statement_timeout` aborts a query exceeding the configured duration; it **never proves results are complete or cycles are handled**. The `3s` value is illustrative for learning; in production, timeout policies depend on query class and operational SLAs.

Never deliberately run an infinite query just to "test the timeout." Verify cycle detection using sample data and properly guarded queries.

### SQL Server and Other DBMSs

SQL Server supports `MAXRECURSION` to limit recursion levels in queries, for example:

```sql
-- SQL Server syntax example, do not run on PostgreSQL:
-- SELECT ...
-- FROM recursive_cte
-- OPTION (MAXRECURSION 100);
```

Exceeding the cap aborts the query with an error. This is a **resource breaker**, not a verification that "no cycles exist." Do not disable the limit without good reason and other safeguards.

MySQL and other engines have similar iteration limits or recursion settings; parameter names, defaults, and syntax vary by version. Consult the documentation for your running environment.

### `LIMIT` in the Outer `SELECT` Is Not a Reliable Safeguard

Some simple PostgreSQL queries may pull only as many rows as needed from a recursive CTE when the outer `SELECT` has `LIMIT`. However, there is **no guarantee** that every query shape avoids infinite recursion: outer `ORDER BY`, `JOIN`, `GROUP BY`, or operators consuming the full input can force generating many more rows.

Never treat:

```sql
SELECT ...
FROM recursive_cte
LIMIT 100;
```

as a cycle-detection mechanism. Detect loops directly inside the recursion or via `CYCLE`, and apply outer limits afterward as needed.

## 10. Detecting Cycles Across Multiple Graph Components

A query starting at `node_id = 1` only checks paths **reachable from node 1**. It never reaches the component containing 8 and 9:

```text
8 → 9 → 8
```

Thus, if the question is **"does the entire graph contain any cycles?"**, starting from node 1 alone is insufficient.

### Traversing from Multiple Chosen Roots

Example traversing from roots 1 and 8 while recording which root each path belongs to:

```sql
WITH RECURSIVE walk(root_id, node_id, depth, path, is_cycle) AS (
    SELECT
        r.root_id,
        r.root_id AS node_id,
        0,
        ARRAY[r.root_id]::INTEGER[],
        FALSE
    FROM (VALUES (1), (8)) AS r(root_id)

    UNION ALL

    SELECT
        w.root_id,
        e.to_node,
        w.depth + 1,
        w.path || e.to_node,
        e.to_node = ANY(w.path)
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE NOT w.is_cycle
)
SELECT root_id, node_id, path
FROM walk
WHERE is_cycle
ORDER BY root_id, path;
```

The output includes cycle-closing paths from root 1 as well as `{8,9,8}` from root 8.

`root_id` serves as a **path provenance label**; loop detection must still inspect `path` of **the active path**, not nodes visited from a different root.

### Traversing from Every Node Present

To inspect an entire directed graph, you can gather all nodes from both edge columns:

```sql
WITH all_nodes AS (
    SELECT from_node AS node_id FROM graph_edges_228
    UNION
    SELECT to_node AS node_id FROM graph_edges_228
)
SELECT node_id
FROM all_nodes
ORDER BY node_id;
```

That node set can seed cycle-detection queries from every node. However, simple paths in large graphs can grow explosively; enumerating all paths from all nodes is often **very expensive**. Large systems may require dedicated graph algorithms or data models better suited to finding strongly connected components and cycles.

A rule worth remembering: **"no cycles found along traversed paths" differs from "no cycles exist anywhere in the data."**

## 11. Cycles in Organizational Trees and Category Hierarchies

Not every system uses a separate edge table. A common hierarchical schema is a self-referencing table:

```text
employees
├── employee_id   (employee key)
└── manager_id    (manager key)
```

The recursive query to find subordinates of root employee `employee_id = 10` looks like:

```sql
-- Illustrating the pattern with an employees(employee_id, manager_id) table.
WITH RECURSIVE subordinates(employee_id, depth) AS (
    SELECT employee_id, 0
    FROM employees
    WHERE employee_id = 10

    UNION ALL

    SELECT e.employee_id, s.depth + 1
    FROM employees AS e
    JOIN subordinates AS s
      ON e.manager_id = s.employee_id
)
CYCLE employee_id SET is_cycle USING path
SELECT employee_id, depth, is_cycle
FROM subordinates;
```

If bad data makes A manage B, B manage C, and C manage A, the `CYCLE` clause flags the path returning to an already-seen `employee_id`.

### When Data Must Strictly Be a Tree

In an org tree, cycles are usually **business-rule violations**:

- A person should not directly manage themselves.
- No management chain should loop back to the starting employee.
- Having at most one direct manager per employee does not automatically prevent cycles longer than one edge.
- Foreign keys only ensure referenced managers exist (when non-NULL), not that the overall chain is acyclic.

You can add a constraint against direct self-references:

```sql
-- Idea for an additional schema constraint:
-- CHECK (manager_id IS NULL OR manager_id <> employee_id)
```

However, this only catches **self-loops**. It does not catch `A→B→C→A`. Preventing longer cycles requires write-time validation, proper transaction logic, or another model that enforces acyclicity.

A cycle-detecting CTE is great for **auditing existing data**, not a substitute for enforcing integrity during updates.

## 12. Distinguishing Paths, Unique Nodes, and Cycles

A recursive CTE can serve different result grains; picking the wrong grain breaks reports.

### 12.1. One Row per Path

When carrying `path`, node 4 is returned along two paths:

```text
{1,2,4}
{1,3,4}
```

Those are **two valid paths**. If the user wants every way to reach 4 from 1, keep both.

### 12.2. One Row per Unique Node

If you only need to know whether node 4 is reachable, `UNION` on `node_id` suffices, merging both paths into a single row for node 4.

### 12.3. One Row per Cycle-Closing Edge

With `is_cycle` or `CYCLE`, rows are returned wherever the next node already appears earlier in the path. A single cycle in the graph may be hit via **multiple entry paths** and reported multiple times.

For example, paths:

```text
{1,2,4,5,2}
{1,3,4,5,2,4}
```

both represent revisiting a node during traversal, not two independent "business bugs." If the goal is **listing unique cycles**, you must define cycle equivalence (shifting starting points, reversing direction on undirected graphs, same edge set vs. same edge sequence) and normalize results. `SELECT DISTINCT node_id` does not solve that problem.

## 13. Composite Keys and Legitimately Repeatable States

A "node" in an application may be identified by multiple columns. For example, a multi-tenant model:

```text
tenant_id | node_id
----------+--------
T1        | 5
T2        | 5
```

These two rows are different nodes. Recording only `node_id` in `path` could trigger **false cycle detections** when crossing tenants, or vice versa if edge joins are wrong.

In PostgreSQL, `CYCLE` accepts multiple columns:

```sql
-- Illustrating syntax when the CTE includes both columns:
CYCLE tenant_id, node_id SET is_cycle USING path_nodes
```

In a manual approach, you can store **composite keys** in order, such as an array of PostgreSQL `ROW(tenant_id,node_id)` composite values. However, composite types, casts, and array comparisons add complexity; when deep customization is unneeded, `CYCLE` is usually easier to read.

### State Is Not Always Just `node_id`

In a workflow with states like "reviewing", "verified", "refunding", returning to the same step ID is not necessarily an infinite loop if the phase updates and total states are finite.

Define **what constitutes a repeated state** per business semantics. In a pure relationship graph, node ID suffices. In a state machine, you may need `(node_id, phase)`. Never include an always-changing field like `depth` just to make keys unique—doing so breaks cycle detection.

## 14. Other Risks Even With Cycle Detection

### 14.1. Combinatorial Explosion of Valid Paths

A densely connected graph can have an enormous number of **simple paths**. Cycle detection prevents looping infinitely around the same node on one path, but does not keep total path count small.

For example, a layered graph with multiple choices per layer generates huge numbers of distinct combinations without repeating any node.

When the application only needs reachable nodes, return **a unique node set** instead of enumerating every path. When only one suitable path is needed, pick an algorithm or search bound tailored to that goal.

### 14.2. Traversing Data That Changes Concurrently

In a multi-user system, graph edges may be modified while a report runs. DBMS snapshot semantics and transaction isolation levels govern which changes a query observes.

Running a cycle-check query now does not guarantee the structure stays cycle-free after the query finishes. If you must **block cycle-creating updates**, enforce checks on the write path with appropriate concurrency control.

### 14.3. Unordered Traversal Results Are Not Guaranteed

PostgreSQL may emit recursive results in a seemingly structured order under certain plans, but **never rely on row order without `ORDER BY`** to infer which path was traversed first.

Example:

```sql
WITH RECURSIVE reachable(node_id) AS (
    SELECT 1::INTEGER
    UNION
    SELECT e.to_node
    FROM reachable AS r
    JOIN graph_edges_228 AS e
      ON e.from_node = r.node_id
)
SELECT node_id
FROM reachable
ORDER BY node_id;
```

`ORDER BY node_id` only specifies **final display order**, not that the internal engine executed in ascending node order.

### 14.4. `COUNT` and `SUM` Can Inflate Across Multiple Paths

When a node is reached via multiple paths, `COUNT(*)` over a path-level result counts **visits**, not **unique nodes**. Likewise, joining revenue amounts onto path rows and running `SUM` duplicates revenue.

Always clarify the grain of each row: **one node**, **one path**, **one edge**, or **one visit**. You may need `COUNT(DISTINCT node_id)` to count nodes, though `DISTINCT` cannot fix flawed path-selection logic.

## 15. Diagnosing Cycles with Explicit Status Columns

When a report needs to distinguish "no more edges", "cycle hit", and "truncated by depth limit", keep separate status columns.

Example classifying rows in a query with both cycle detection and a depth limit:

```sql
WITH RECURSIVE walk(node_id, depth, path, is_cycle) AS (
    SELECT 1, 0, ARRAY[1]::INTEGER[], FALSE

    UNION ALL

    SELECT
        e.to_node,
        w.depth + 1,
        w.path || e.to_node,
        e.to_node = ANY(w.path)
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE NOT w.is_cycle
      AND w.depth < 6
)
SELECT
    w.node_id,
    w.depth,
    w.path,
    CASE
        WHEN w.is_cycle THEN 'cycle_detected'
        WHEN w.depth = 6 THEN 'depth_limit_reached'
        WHEN NOT EXISTS (
            SELECT 1
            FROM graph_edges_228 AS e
            WHERE e.from_node = w.node_id
        ) THEN 'leaf'
        ELSE 'expandable_or_exhausted'
    END AS visit_status
FROM walk AS w
ORDER BY w.path;
```

The `visit_status` column provides **row-level diagnostics**:

- `cycle_detected`: this row closes a cycle and is not expanded further.
- `depth_limit_reached`: row reached the depth cap; does not confirm whether valid outgoing edges remain.
- `leaf`: node has no outgoing edges in the sample edge table.
- `expandable_or_exhausted`: node falls into none of the three groups above; its outgoing edges may lead to already-visited states or already-processed paths.

This is not a universal state machine for every graph system. If you need "no remaining **valid unvisited** edges," check outgoing edges specifically against the current row's `path`.

## 16. Practice Testing Incrementally Instead of Running Unbounded Queries

A safe practice workflow:

1. **Inspect source edges** to confirm relationship direction and identity keys:
   `SELECT from_node, to_node FROM graph_edges_228`.
2. **Start from a small root**, such as node 1, with a `path` array or `CYCLE` from the outset.
3. **Carry `depth`** to observe step counts.
4. **Record `is_cycle` or cycle-closing paths** for diagnostics.
5. **Add a depth cap** when business scope limits step count.
6. **Separate results containing repeated paths** from simple-path results.
7. **Test against both self-loops and multi-node cycles**.
8. **Test against acyclic converging paths** to confirm no false cycle positives.
9. **Monitor query plans and resources on large data**, never extrapolating from tiny sample tables.
10. **Choose the right output grain**: unique nodes, all valid paths, or broken edges.

Never run an unguarded query without a stopping condition to "check if cycles exist." That exact action triggers the failure you are trying to avoid.

## 17. Performance and Indexing

An edge-traversing recursive CTE repeatedly runs:

```sql
JOIN graph_edges_228 AS e
  ON e.from_node = w.node_id
```

On large datasets, an index on the **edge-origin column** helps look up outgoing edges:

```sql
-- Example indexing approach for PostgreSQL.
-- Not required when practicing with a tiny sample table.
CREATE INDEX ON graph_edges_228 (from_node);
```

When filtering on multiple columns, such as `tenant_id` and `from_node`, consider a composite index matching your real query predicates.

Performance depends on multiple factors:

- Average out-degree per node.
- Path depth.
- Presence of cycles and multi-path convergence.
- Whether `path`/`depth` are needed or just unique nodes.
- Filters on roots, relationship types, or effective dates.
- Cost of `ANY(path)` comparisons growing with path length.
- DBMS CTE optimization and index types.

In PostgreSQL, `EXPLAIN` shows the estimated plan:

```sql
EXPLAIN
WITH RECURSIVE reachable(node_id) AS (
    SELECT 1::INTEGER
    UNION
    SELECT e.to_node
    FROM reachable AS r
    JOIN graph_edges_228 AS e
      ON e.from_node = r.node_id
)
SELECT *
FROM reachable;
```

On tiny datasets, a sequential scan can be the optimal choice; do not treat it as a sign that another index is needed.

**Important:** although indexes speed up edge lookups, they cannot fix a query missing cycle checks. Optimization comes after semantic correctness.

## 18. Differences Across PostgreSQL, SQL Server, MySQL, SQLite, and Oracle

| DBMS | Recursive query mechanism | Cycle prevention / flagging |
| --- | --- | --- |
| **PostgreSQL** | `WITH RECURSIVE` | Maintain `path` via arrays manually; PostgreSQL 14+ supports `CYCLE ... SET ... USING ...` |
| **SQL Server** | Recursive CTE with `WITH` and T-SQL rules, usually `UNION ALL` | No PostgreSQL-style `CYCLE` clause in standard CTEs; track paths manually and use `OPTION (MAXRECURSION n)` as a guard |
| **MySQL 8+** | `WITH RECURSIVE` in supported versions | Typically track paths via JSON or carefully delimited strings; recursion capped by server config/version |
| **SQLite** | `WITH RECURSIVE` | `UNION` can deduplicate nodes when keeping IDs only; track paths via string expressions or auxiliary logic; no PostgreSQL arrays |
| **Oracle Database** | Recursive subquery factoring or `CONNECT BY` depending on query form | Supports `CYCLE` in Oracle's recursive syntax, and `NOCYCLE`/`CONNECT_BY_ISCYCLE` in hierarchical queries |

Never **copy verbatim**:

```sql
CYCLE node_id SET is_cycle USING path_nodes
```

across every DBMS and expect it to work. Flagging syntax, path types, and recursion limits vary by product.

### Be Careful When Using Strings Instead of Arrays

Some engines lack PostgreSQL-style arrays in CTEs, so developers encode paths as strings such as:

```text
|1|2|4|5|
```

When checking whether node 2 already appeared, search for the **delimiter-wrapped token** (e.g. `|2|`), not bare `2`, because ID 12 also contains the digit 2. Also watch out for:

- IDs containing the delimiter itself, requiring escaping or unambiguous encoding.
- String lengths exceeding column types or CTE width limits.
- Differing string concatenation and search functions across DBMSs.
- Composite keys requiring per-field encoding to prevent collisions.
- Case-insensitive or locale-specific collations comparing strings unexpectedly.

Prefer structured types when supported by the DBMS, or define normalized delimiter rules carefully instead of ad-hoc concatenation.

## 19. Common Mistakes

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Recursive query runs too long or aborts | `UNION ALL` loops around a cycle endlessly | Use `path`/`ANY`, `CYCLE`, or an appropriate unique-node strategy |
| Switched to `UNION` yet rows keep generating | Changing `depth` or `path` keeps full rows distinct | Detect repeated nodes by key, not full-row deduplication |
| Node 4 appears twice | Two valid paths `1→2→4` and `1→3→4` exist | Decide whether you need all paths or only unique nodes |
| Only one node 4 appears when all paths were wanted | `UNION` collapsed rows by node ID | Keep `path` and check cycles per path |
| Cycle `8→9→8` missed | Started only from node 1, never reaching component 8–9 | Traverse more roots or design a whole-graph check |
| Self-loop missed | Checked only cycles of length 2+ | Check whether next node is already in `path`, including current node |
| False cycle across two tenants | Used only `node_id` as the key | Use the full composite key `(tenant_id,node_id)` |
| `CYCLE` CTE returns looping rows too | Cycle-closing row is flagged for reporting | Filter `WHERE NOT is_cycle` in outer `SELECT` if unwanted |
| Depth cap drops valid results | Valid paths exist longer than cap | Flag truncation explicitly and pick a business-appropriate cap |
| `LIMIT 100` fails to stop heavy query | Outer operators may process many rows before limiting | Put stopping conditions inside the recursion |
| Query remains huge despite no cycles | Number of simple paths explodes combinatorially | Query unique nodes if paths aren't needed, or use another algorithm |
| `COUNT(*)` over multi-path results exceeds node count | A node is visited along multiple paths | Clarify row grain and count the right unit |
| String path matches wrong ID | Substring search confuses ID 2 with 12 | Use arrays/JSON or safe delimiter encoding |
| CTE has `CYCLE` yet writes still create loops | Read queries only detect existing loops | Add constraints and validation on write paths |

## 20. Self-Practice Exercises

The following exercises use the temporary table `graph_edges_228` from section 2, running on PostgreSQL. Predict the meaning and output before reading the solutions.

### Exercise 1. Identifying Cycles

From the edge data, identify:

- A cycle of at least two nodes reachable from root 1.
- A self-loop.
- A cycle unreachable from root 1.

### Exercise 2. Reachable Node Set Query

Write a `WITH RECURSIVE` query with a single `node_id` column using `UNION` to find every node reachable from root 1, each once.

Predict the node list.

### Exercise 3. Manual Path Management

Write a CTE carrying `node_id`, `depth`, and `path`. Step to the next node only if it is **not already in `path`**. Does the query return `{1,2,4,5,2}`? Why or why not?

### Exercise 4. Flagging Cycle-Closing Rows

Add `is_cycle` to Exercise 3, allowing one flagged row to be emitted when the next node is already on the path, while **not expanding** that row further.

Find the cycle-closing path at node 6.

### Exercise 5. Using PostgreSQL `CYCLE`

Rewrite Exercise 4 using `CYCLE node_id SET is_cycle USING path_nodes`. Select only rows with `is_cycle = TRUE` in the final `SELECT`.

### Exercise 6. `UNION` Cannot Rescue a Query with Changing `depth`

Write a CTE with columns `(node_id, depth)`, using `UNION` and a **depth limit of 5**. Find a `node_id` appearing at multiple different `depth`s and explain why `UNION` fails to merge them.

### Exercise 7. Distinguishing Convergence from Cycles

Explain why `{1,2,4}` and `{1,3,4}` are both valid, whereas `{1,2,4,5,2}` is a cycle-closing path.

### Exercise 8. Depth Limit

Write a query traversing at most **three edges** from root 1 while never repeating a node on the same path. How are depths assigned to the anchor and final nodes?

### Exercise 9. Checking Disconnected Components

Traverse from root 8 to detect its cycle-closing path. Compare with the result starting from root 1.

### Exercise 10. Distinguishing Nodes from Visits

Write two queries:

1. Count unique nodes reachable from 1.
2. Count rows in the traversal result carrying `path` and cycle flags.

Explain why the two counts can differ.

### Exercise 11. Composite Keys

A multi-tenant system has two nodes `(T1,5)` and `(T2,5)`. Which key should you pass to `CYCLE`? Why should you neither use `node_id` alone nor include `depth` in the key?

### Exercise 12. Protecting Production Environments

Propose a policy to prevent cycle-related failures in a category system: write-time checks, read-time detection, resource limits, and error reporting. Explain why a timeout alone is insufficient.

## 21. Suggested Solutions

### Exercise 1

- Cycle from root 1: `2→4→5→2`.
- Self-loop: `6→6`.
- Cycle unreachable from root 1: `8→9→8`.

### Exercise 2

```sql
WITH RECURSIVE reachable(node_id) AS (
    SELECT 1::INTEGER
    UNION
    SELECT e.to_node
    FROM reachable AS r
    JOIN graph_edges_228 AS e
      ON e.from_node = r.node_id
)
SELECT node_id
FROM reachable
ORDER BY node_id;
```

Result: `1,2,3,4,5,6,7`.

### Exercise 3

```sql
WITH RECURSIVE simple_paths(node_id, depth, path) AS (
    SELECT 1, 0, ARRAY[1]::INTEGER[]
    UNION ALL
    SELECT e.to_node, s.depth + 1, s.path || e.to_node
    FROM simple_paths AS s
    JOIN graph_edges_228 AS e
      ON e.from_node = s.node_id
    WHERE NOT (e.to_node = ANY(s.path))
)
SELECT node_id, depth, path
FROM simple_paths
ORDER BY path;
```

Path `{1,2,4,5,2}` is blocked when attempting to add node 2 a second time, because `2 = ANY({1,2,4,5})` is TRUE.

### Exercise 4

```sql
WITH RECURSIVE walk(node_id, depth, path, is_cycle) AS (
    SELECT 1, 0, ARRAY[1]::INTEGER[], FALSE
    UNION ALL
    SELECT
        e.to_node,
        w.depth + 1,
        w.path || e.to_node,
        e.to_node = ANY(w.path)
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE NOT w.is_cycle
)
SELECT node_id, path, is_cycle
FROM walk
WHERE is_cycle
ORDER BY path;
```

One row reporting the self-loop has `path = {1,3,6,6}`.

### Exercise 5

```sql
WITH RECURSIVE walk(node_id, depth) AS (
    SELECT 1, 0
    UNION ALL
    SELECT e.to_node, w.depth + 1
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
)
CYCLE node_id SET is_cycle USING path_nodes
SELECT node_id, depth, path_nodes
FROM walk
WHERE is_cycle
ORDER BY path_nodes;
```

The `CYCLE` clause automatically tracks path state and stops further expansion after a cycle-closing row.

### Exercise 6

```sql
WITH RECURSIVE visit(node_id, depth) AS (
    SELECT 1, 0
    UNION
    SELECT e.to_node, v.depth + 1
    FROM visit AS v
    JOIN graph_edges_228 AS e
      ON e.from_node = v.node_id
    WHERE v.depth < 5
)
SELECT node_id, depth
FROM visit
ORDER BY depth, node_id;
```

Node `2` appears at depth `1` via `1→2` and at depth `4` via `1→2→4→5→2`. Rows `(2,1)` and `(2,4)` differ, so `UNION` does not deduplicate them.

### Exercise 7

`{1,2,4}` and `{1,3,4}` are two node-disjoint paths that happen to end at 4. `{1,2,4,5,2}` returns to 2, which already appeared on the same path, thereby closing a cycle.

### Exercise 8

```sql
WITH RECURSIVE walk(node_id, depth, path) AS (
    SELECT 1, 0, ARRAY[1]::INTEGER[]
    UNION ALL
    SELECT e.to_node, w.depth + 1, w.path || e.to_node
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE w.depth < 3
      AND NOT (e.to_node = ANY(w.path))
)
SELECT node_id, depth, path
FROM walk
ORDER BY depth, path;
```

The anchor has depth 0; each edge increments depth by 1; rows at depth 3 are not expanded further.

### Exercise 9

```sql
WITH RECURSIVE walk(node_id, path, is_cycle) AS (
    SELECT 8, ARRAY[8]::INTEGER[], FALSE
    UNION ALL
    SELECT e.to_node, w.path || e.to_node,
           e.to_node = ANY(w.path)
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE NOT w.is_cycle
)
SELECT path
FROM walk
WHERE is_cycle;
```

The result includes `{8,9,8}`. A query starting from root 1 misses this cycle because it never reaches 8 or 9.

### Exercise 10

Counting unique nodes:

```sql
WITH RECURSIVE reachable(node_id) AS (
    SELECT 1
    UNION
    SELECT e.to_node
    FROM reachable AS r
    JOIN graph_edges_228 AS e
      ON e.from_node = r.node_id
)
SELECT COUNT(*) AS reachable_nodes
FROM reachable;
```

Result: `7`.

Counting rows including cycle-closing paths:

```sql
WITH RECURSIVE walk(node_id, depth, path, is_cycle) AS (
    SELECT 1, 0, ARRAY[1]::INTEGER[], FALSE
    UNION ALL
    SELECT e.to_node, w.depth + 1,
           w.path || e.to_node,
           e.to_node = ANY(w.path)
    FROM walk AS w
    JOIN graph_edges_228 AS e
      ON e.from_node = w.node_id
    WHERE NOT w.is_cycle
)
SELECT COUNT(*) AS visit_rows,
       COUNT(*) FILTER (WHERE is_cycle) AS cycle_closing_rows
FROM walk;
```

The row count can exceed 7 because the same node is reached by different paths and cycle-closing rows are retained as well. The two counts measure **different units**: unique nodes vs. path visits.

### Exercise 11

Use `CYCLE tenant_id, node_id SET is_cycle USING path_nodes` when node identity is the `(tenant, node)` pair. Do not use `node_id` alone when multiple tenants share ID numbers. Do not include `depth` because depth changes on every revisit and prevents recognizing repeated states.

### Exercise 12

A layered policy can include:

- Designing keys/constraints to block simple invalid links (such as self-references).
- Checking for cycles when adding or updating edges inside transactions with proper concurrency control.
- On reads, using `CYCLE` or `path` to surface cycle-closing paths instead of running unboundedly.
- Enforcing sensible depth/resource caps, timeouts, and query cancellation.
- Logging enough diagnostic detail to pinpoint the offending edge or path; never auto-deleting data without confirming business intent.
- Monitoring generated path/row counts to catch combinatorial blowups even without cycles.

A timeout only stops damage after elapsed time—it **neither produces complete results nor fixes corrupted structures**.

## 22. Summary and Choosing a Strategy

Safe recursive queries require more than `WITH RECURSIVE` syntax; they require a rule defining **when a state is allowed to continue**. Choose based on your goal:

| What do you want to know? | Approach |
| --- | --- |
| Which nodes are reachable from a root? | Keep `node_id` only and use `UNION` to deduplicate visited nodes when state space is finite |
| What non-repeating paths exist? | Carry a `path` array and block next nodes already present on the path |
| Which paths form cycles? | Carry `is_cycle` or use PostgreSQL's `CYCLE` clause |
| Need to check disconnected components too? | Seed enough roots or design a whole-graph verification algorithm |
| Does business logic need infinitely deep paths? | Almost never; define max depth/resource bounds and surface truncation status |
| Working with a tree where cycles are forbidden? | Combine write-time prevention, read-time detection, and invalid-data alerting |

**Key takeaway:** `UNION ALL` does not remember visited nodes; `UNION` only eliminates **completely identical rows**; true cycle detection relies on **state identifiers already seen along the active path**. PostgreSQL lets you express this explicitly using arrays and `ANY`, or with the `CYCLE` clause. Pairing proper cycle detection with resource limits keeps recursive queries reliable, prevents infinite loops, and avoids confusing valid path convergence with true cycles.
