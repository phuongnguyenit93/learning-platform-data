# Querying Category Trees and Preventing Cycles

Category trees appear in many systems: product catalogs, folders, organizational units, permission groups, lesson topics, and location hierarchies. Data is commonly stored with each node holding an ID and a parent ID. From those simple rows, queries need to reconstruct the full tree, find the path from the root to a node, fetch an entire subtree, or identify leaf nodes.

A harder problem is a **cycle**. If category A has parent B, B has parent C, and C has parent A, the data is no longer a valid tree. Recursive queries can loop indefinitely or hit resource limits; breadcrumbs break; and moving a category can corrupt a live hierarchy.

This **Database SQL → Hands-on Project** lesson shows how to:

1. Choose a data model for category trees and understand parent–child relationships.
2. Query trees using recursive CTEs: top-down, bottom-up, subtrees, paths, and leaves.
3. Track visited paths to detect and stop cycles during queries.
4. Check for orphaned rows, self-parenting nodes, and multi-node cycles.
5. Guard node insertions and reparenting operations against creating cycles.
6. Understand the limits of constraints, triggers, transactions, and concurrent writes.

The main examples use **PostgreSQL**. The final sections compare syntax and caveats across SQL Server, MySQL, Oracle, and SQLite. Run scripts in a sandbox database; never test hierarchy updates on production categories without proper controls.

## 1. What Is a Category Tree?

A tree is a hierarchical structure with a root node, where every non-root node has exactly one parent and no path loops back to a previously visited node. A collection of multiple independent trees is called a **forest**.

Example:

~~~text
Store
├── Electronics
│   ├── Computers
│   │   ├── Laptops
│   │   └── Desktops
│   ├── Phones
│   └── Audio
│       └── Headphones
└── Accessories
    ├── Chargers
    └── Gadgets

Clearance
~~~

In this diagram:

- Store and Clearance are root nodes.
- Electronics and Accessories are direct children of Store.
- Laptops is a child of Computers, as well as a descendant of Electronics and Store.
- Laptops, Desktops, Phones, Headphones, Chargers, and Gadgets (plus Clearance) are leaf nodes in the example.

### 1.1. Terms to Distinguish

| Term | Meaning |
| --- | --- |
| Node | An item in the hierarchy |
| Root | A node with no parent |
| Parent | The node directly above another node |
| Child | A node whose direct parent is another node |
| Siblings | Nodes sharing the same parent |
| Ancestor | Parent, grandparent, great-grandparent, etc., of a node |
| Descendant | Child, grandchild, etc., of a node |
| Leaf | A node with no children |
| Depth | Number of edges from root to node; root has depth 0 here |
| Height | Longest edge path from a node down to a leaf |
| Path | Sequence of nodes from the root or start node to the current node |
| Subtree | A node together with all of its descendants |
| Cycle | A path following edges back to an already-visited node |

Depth and height measure different things. A root node has depth 0; deeper nodes have greater depth. A leaf has height 0; a node with many levels underneath has greater height.

### 1.2. Tree, Forest, and DAG

Not every parent–child structure is a tree:

- **Tree:** one root, every non-root node has exactly one parent, no cycles.
- **Forest:** multiple independent trees; each node has at most one parent, no cycles.
- **DAG (directed acyclic graph):** a directed graph with no cycles; a node can have multiple parents.

Product categories are usually a forest because each category has a single direct parent. By contrast, an article might belong to multiple topics; in that case a multi-parent model (DAG) fits better. Never force a DAG into a single `parent_id` column.

## 2. The Adjacency List Model

The most common model stores the direct parent directly inside the node table. Each row has a `parent_id` referencing the `category_id` of its parent row.

~~~text
categories
--------------------------------------------------
category_id | name         | parent_id
--------------------------------------------------
1           | Store        | NULL
2           | Electronics  | 1
3           | Computers    | 2
4           | Laptops      | 3
5           | Desktops     | 3
6           | Phones       | 2
7           | Accessories  | 1
--------------------------------------------------
~~~

Advantages:

- Inserting a new node is simple.
- Moving a node to another parent usually updates a single row.
- Each direct parent relationship is explicit.
- Foreign keys prevent referencing nonexistent parents.

Limitations:

- Fetching all descendants or ancestors requires recursive queries.
- Multi-node cycles cannot be prevented by foreign keys alone.
- Moving a large branch requires attention to consistency and concurrent writes.

### 2.1. Creating the PostgreSQL Table

The statements below create a dedicated schema and category table. Run them in a fresh sandbox database; if objects with the same names exist, use a separate test database or schema.

~~~sql
CREATE SCHEMA lab_r434;

CREATE TABLE lab_r434.categories (
    category_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    category_code TEXT NOT NULL UNIQUE,
    category_name TEXT NOT NULL,
    parent_id BIGINT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT categories_parent_fk
        FOREIGN KEY (parent_id)
        REFERENCES lab_r434.categories(category_id)
        DEFERRABLE INITIALLY IMMEDIATE,
    CONSTRAINT categories_no_self_parent
        CHECK (parent_id IS NULL OR parent_id <> category_id)
);

CREATE INDEX categories_parent_sort_idx
    ON lab_r434.categories(parent_id, sort_order, category_id);
~~~

Explanation:

- `category_id` is the node's primary key.
- `category_code` is the unique business code.
- `parent_id` is the self-referencing foreign key; NULL denotes a root node.
- `sort_order` controls sibling display ordering.
- `is_active` indicates whether the node is currently active in the UI.
- `CHECK` prevents a node from directly parenting itself.
- The index on `parent_id` speeds up finding child nodes and traversing the tree.

**Foreign keys do not prevent multi-node cycles.** They only ensure the referenced parent exists (and may defer checks per configuration). The `CHECK` above only blocks `parent_id = category_id`.

### 2.2. Loading Sample Data

~~~sql
INSERT INTO lab_r434.categories (
    category_id, category_code, category_name,
    parent_id, sort_order, is_active
)
VALUES
    (1,  'STORE',       'Store',       NULL, 10, TRUE),
    (2,  'ELECTRONICS', 'Electronics', 1,    10, TRUE),
    (3,  'COMPUTERS',   'Computers',   2,    10, TRUE),
    (4,  'LAPTOPS',     'Laptops',     3,    10, TRUE),
    (5,  'DESKTOPS',    'Desktops',    3,    20, TRUE),
    (6,  'PHONES',      'Phones',      2,    20, TRUE),
    (7,  'ACCESSORIES', 'Accessories', 1,    20, TRUE),
    (8,  'CHARGERS',    'Chargers',    7,    10, TRUE),
    (9,  'AUDIO',       'Audio',       2,    30, TRUE),
    (10, 'HEADPHONES',  'Headphones',  9,    10, TRUE),
    (11, 'CLEARANCE',   'Clearance',   NULL, 20, TRUE),
    (12, 'GADGETS',     'Gadgets',     7,    20, TRUE);
~~~

The result is a forest with two roots: Store and Clearance. IDs are specified explicitly so expected results are easy to verify.

### 2.3. Viewing Direct Parent Relationships

~~~sql
SELECT
    c.category_id,
    c.category_code,
    c.category_name,
    c.parent_id,
    p.category_name AS parent_name,
    c.sort_order,
    c.is_active
FROM lab_r434.categories AS c
LEFT JOIN lab_r434.categories AS p
    ON p.category_id = c.parent_id
ORDER BY c.parent_id NULLS FIRST, c.sort_order, c.category_id;
~~~

This is a single-level self-join: each category row is matched with at most one parent row. It does not yet fetch grandparents or multi-level descendants.

## 3. How Do Recursive CTEs Work?

A recursive CTE is a query containing a branch that references the CTE itself. It is ideal for traversing structures of unknown depth.

A recursive CTE typically has two parts:

1. **Anchor member:** selects the starting rows, such as root nodes or a chosen node.
2. **Recursive member:** finds subsequent rows from rows already produced, such as finding all children whose `parent_id` equals the current ID.

~~~text
Anchor: select starting nodes
          |
          v
Add direct child nodes
          |
          v
Use new nodes to find next children
          |
          v
No more new rows -> stop
~~~

In PostgreSQL:

~~~sql
WITH RECURSIVE cte_name AS (
    -- Anchor member
    SELECT ...

    UNION ALL

    -- Recursive member: reference cte_name
    SELECT ...
    FROM some_table AS t
    JOIN cte_name AS c
      ON ...
)
SELECT *
FROM cte_name;
~~~

`UNION ALL` is usually appropriate because it retains all rows and avoids costly deduplication. If data contains cycles, `UNION ALL` will not stop on its own; you must add loop-prevention predicates or a `CYCLE` mechanism.

### 3.1. Depth-First vs. Breadth-First

When traversing a tree, there are two ways to think about order:

- **Depth-first:** explore all the way down one branch before moving to the next sibling branch.
- **Breadth-first:** visit all nodes at the same level before descending to the next level.

A recursive CTE emits rows iteration by iteration, but never rely on physical output order for display order. Build a `depth`, `path`, or `order` column and use `ORDER BY` in the outermost `SELECT`.

## 4. Querying the Full Tree from Root Nodes

Start from rows with `parent_id IS NULL` and iteratively find children.

### 4.1. Simple Tree with Depth

~~~sql
WITH RECURSIVE category_tree AS (
    SELECT
        c.category_id,
        c.category_code,
        c.category_name,
        c.parent_id,
        c.sort_order,
        0 AS depth
    FROM lab_r434.categories AS c
    WHERE c.parent_id IS NULL

    UNION ALL

    SELECT
        child.category_id,
        child.category_code,
        child.category_name,
        child.parent_id,
        child.sort_order,
        parent.depth + 1 AS depth
    FROM lab_r434.categories AS child
    JOIN category_tree AS parent
        ON child.parent_id = parent.category_id
)
SELECT
    category_id,
    category_code,
    category_name,
    parent_id,
    depth
FROM category_tree
ORDER BY depth, parent_id NULLS FIRST, sort_order, category_id;
~~~

The anchor returns roots at depth 0. The recursive member fetches direct children and increments depth by 1. Ordering by `depth` displays rows level-by-level (breadth-first-like), while sibling order is determined by `sort_order` and the key.

Expected depth:

| category_id | category_name | parent_id | depth |
| ---: | --- | ---: | ---: |
| 1 | Store | NULL | 0 |
| 11 | Clearance | NULL | 0 |
| 2 | Electronics | 1 | 1 |
| 7 | Accessories | 1 | 1 |
| 3 | Computers | 2 | 2 |
| 6 | Phones | 2 | 2 |
| 9 | Audio | 2 | 2 |
| 8 | Chargers | 7 | 2 |
| 12 | Gadgets | 7 | 2 |
| 4 | Laptops | 3 | 3 |
| 5 | Desktops | 3 | 3 |
| 10 | Headphones | 9 | 3 |

### 4.2. Traversing in Tree Order and Building Breadcrumb Paths

To display nodes grouped branch-by-branch, track both the ID path and the `sort_order` path.

~~~sql
WITH RECURSIVE category_tree AS (
    SELECT
        c.category_id,
        c.category_code,
        c.category_name,
        c.parent_id,
        c.sort_order,
        0 AS depth,
        ARRAY[c.category_id]::BIGINT[] AS id_path,
        ARRAY[c.sort_order]::INTEGER[] AS sort_path,
        ARRAY[c.category_name]::TEXT[] AS name_path
    FROM lab_r434.categories AS c
    WHERE c.parent_id IS NULL

    UNION ALL

    SELECT
        child.category_id,
        child.category_code,
        child.category_name,
        child.parent_id,
        child.sort_order,
        parent.depth + 1,
        parent.id_path || child.category_id,
        parent.sort_path || child.sort_order,
        parent.name_path || child.category_name
    FROM lab_r434.categories AS child
    JOIN category_tree AS parent
        ON child.parent_id = parent.category_id
)
SELECT
    category_id,
    repeat('  ', depth) || category_name AS indented_name,
    array_to_string(name_path, ' / ') AS breadcrumb,
    depth,
    id_path
FROM category_tree
ORDER BY sort_path, id_path;
~~~

Breadcrumb examples:

| category_id | breadcrumb |
| ---: | --- |
| 1 | Store |
| 2 | Store / Electronics |
| 3 | Store / Electronics / Computers |
| 4 | Store / Electronics / Computers / Laptops |
| 5 | Store / Electronics / Computers / Desktops |
| 6 | Store / Electronics / Phones |
| 9 | Store / Electronics / Audio |
| 10 | Store / Electronics / Audio / Headphones |

`id_path` traces exact nodes along the path. `name_path` is convenient for UI display, though if a category name contains the separator character the breadcrumb string becomes ambiguous; rely on the ID path as the authoritative technical key path.

### 4.3. Filtering Only Active Categories

There are two distinct ways to filter:

~~~sql
-- Option A: display active rows only, while still traversing inactive nodes
WITH RECURSIVE tree AS (
    SELECT category_id, parent_id, category_name, 0 AS depth
    FROM lab_r434.categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT c.category_id, c.parent_id, c.category_name, t.depth + 1
    FROM lab_r434.categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id
)
SELECT *
FROM tree AS t
JOIN lab_r434.categories AS c USING (category_id)
WHERE c.is_active
ORDER BY depth, category_id;
~~~

~~~sql
-- Option B: inactive nodes prune their entire subtree from traversal
WITH RECURSIVE tree AS (
    SELECT category_id, parent_id, category_name, 0 AS depth
    FROM lab_r434.categories
    WHERE parent_id IS NULL
      AND is_active

    UNION ALL

    SELECT c.category_id, c.parent_id, c.category_name, t.depth + 1
    FROM lab_r434.categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id
    WHERE c.is_active
)
SELECT *
FROM tree
ORDER BY depth, category_id;
~~~

Option A can expose an active child even if its parent is inactive. Option B treats an inactive node as a wall, hiding the entire branch underneath. Pick according to business rules; never put `is_active` inside the recursive member thoughtlessly.

## 5. Fetching a Subtree — All Descendants of a Category

Many screens display a single branch rather than the whole forest—for instance, opening Electronics and fetching all subcategories.

### 5.1. Subtree Starting from an ID

~~~sql
WITH RECURSIVE subtree AS (
    SELECT
        c.category_id,
        c.category_code,
        c.category_name,
        c.parent_id,
        0 AS relative_depth
    FROM lab_r434.categories AS c
    WHERE c.category_id = 2

    UNION ALL

    SELECT
        child.category_id,
        child.category_code,
        child.category_name,
        child.parent_id,
        parent.relative_depth + 1
    FROM lab_r434.categories AS child
    JOIN subtree AS parent
        ON child.parent_id = parent.category_id
)
SELECT *
FROM subtree
ORDER BY relative_depth, category_id;
~~~

The result puts Electronics at `relative_depth` 0, direct children at 1, and deeper levels increasing from there. If ID 2 does not exist, the anchor returns no rows and the entire result is empty.

### 5.2. Descendants Only, Excluding the Starting Node

If the query above is a CTE `subtree`:

~~~sql
SELECT *
FROM subtree
WHERE relative_depth > 0;
~~~

No change to the anchor is needed; filtering `relative_depth` outside preserves the clear meaning of relative depth.

### 5.3. Counting Descendants

~~~sql
WITH RECURSIVE descendants AS (
    SELECT category_id
    FROM lab_r434.categories
    WHERE category_id = 2

    UNION ALL

    SELECT child.category_id
    FROM lab_r434.categories AS child
    JOIN descendants AS d
        ON child.parent_id = d.category_id
)
SELECT COUNT(*) - 1 AS descendant_count
FROM descendants;
~~~

The CTE includes the starting node, so subtract 1 to count descendants only. For valid ID 2, there are 6 descendants in the sample data.

## 6. Fetching Ancestors — Walking Bottom-Up to the Root

To build a breadcrumb for Laptops, start at Laptops and follow `parent_id` upward until reaching a root.

~~~sql
WITH RECURSIVE ancestors AS (
    SELECT
        c.category_id,
        c.category_name,
        c.parent_id,
        0 AS distance_from_start
    FROM lab_r434.categories AS c
    WHERE c.category_id = 4

    UNION ALL

    SELECT
        p.category_id,
        p.category_name,
        p.parent_id,
        a.distance_from_start + 1
    FROM lab_r434.categories AS p
    JOIN ancestors AS a
        ON p.category_id = a.parent_id
)
SELECT
    category_id,
    category_name,
    distance_from_start
FROM ancestors
ORDER BY distance_from_start DESC;
~~~

Expected:

| category_id | category_name | distance_from_start |
| ---: | --- | ---: |
| 1 | Store | 3 |
| 2 | Electronics | 2 |
| 3 | Computers | 1 |
| 4 | Laptops | 0 |

Ordering `DESC` puts the root first and the current node at the end of the breadcrumb.

## 7. Finding Leaf Nodes and Parent Nodes

A leaf node is a node referenced by no other row's `parent_id`.

~~~sql
SELECT
    c.category_id,
    c.category_name
FROM lab_r434.categories AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lab_r434.categories AS child
    WHERE child.parent_id = c.category_id
)
ORDER BY c.category_id;
~~~

In the sample dataset, Laptops, Desktops, Phones, Chargers, Headphones, Clearance, and Gadgets are leaf nodes.

Conversely, nodes with at least one child:

~~~sql
SELECT
    c.category_id,
    c.category_name
FROM lab_r434.categories AS c
WHERE EXISTS (
    SELECT 1
    FROM lab_r434.categories AS child
    WHERE child.parent_id = c.category_id
)
ORDER BY c.category_id;
~~~

`EXISTS`/`NOT EXISTS` fits when you only need to check whether children exist; a direct JOIN would multiply a parent row by its number of children.

## 8. Paths, Depth, and Height

### 8.1. Building an ID Path

In a top-down recursive CTE, initialize the path array with the root ID and append each child ID at every step. This path supports:

- Displaying traversal order.
- Building breadcrumbs.
- Checking whether an ID has already appeared along the current branch.
- Diagnosing cyclic data.

String-based paths are readable yet harder to compare and ambiguous if IDs or names contain delimiters. In PostgreSQL, `BIGINT[]` or `TEXT[]` arrays are clean and convenient.

### 8.2. Computing Depth

Depth typically starts at 0 at the root:

~~~sql
0 AS depth
~~~

Each step downward:

~~~sql
parent.depth + 1
~~~

If the UI labels the root level as Level 1, simply display `depth + 1`. Document the convention clearly because both 0-based and 1-based numbering are common.

### 8.3. Computing the Height of Each Node

Height is the longest distance from a node down to a leaf. Walk downward from every node and take `MAX(depth)`:

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        c.category_id AS start_id,
        c.category_id AS current_id,
        c.parent_id,
        0 AS depth
    FROM lab_r434.categories AS c

    UNION ALL

    SELECT
        w.start_id,
        child.category_id,
        child.parent_id,
        w.depth + 1
    FROM walk AS w
    JOIN lab_r434.categories AS child
        ON child.parent_id = w.current_id
)
SELECT
    start_id AS category_id,
    MAX(depth) AS height
FROM walk
GROUP BY start_id
ORDER BY start_id;
~~~

This query assumes acyclic data. If a cycle exists, the recursive CTE has no termination condition and can run indefinitely. Add a path guard or `CYCLE` clause before running on untrusted data.

## 9. What Is a Cycle and Why Is It Dangerous?

In an adjacency list, each edge points from child to parent (or vice versa conceptually). A cycle occurs when following parent–child links leads back to an already-visited node.

Example:

~~~text
A.parent_id = B
B.parent_id = C
C.parent_id = A

A -> B -> C -> A
~~~

Cases:

1. **Self-cycle:** `A.parent_id = A`.
2. **Two-node cycle:** A parents B, and B parents A.
3. **Multi-node cycle:** A → B → C → D → A.
4. **Disconnected cycle:** an isolated cycle with no root; queries starting from roots never see it.

Consequences:

- Recursive CTEs keep generating rows until hitting resource limits.
- Breadcrumbs or paths loop infinitely.
- Depth and height calculations lose tree meaning.
- Branch deletions can wipe out unintended scopes.
- Inherited permission filters can grant erroneous access.
- UIs can render infinite loops or fail to load the tree.

## 10. Preventing Loops in Recursive CTEs with a Visited Path

While traversing downward, maintain the list of IDs seen along the **current path**. Before appending a child, check whether the child's ID is already in the path.

### 10.1. Root Traversal with a Path Guard

~~~sql
WITH RECURSIVE category_tree AS (
    SELECT
        c.category_id,
        c.category_name,
        c.parent_id,
        0 AS depth,
        ARRAY[c.category_id]::BIGINT[] AS id_path,
        FALSE AS is_cycle
    FROM lab_r434.categories AS c
    WHERE c.parent_id IS NULL

    UNION ALL

    SELECT
        child.category_id,
        child.category_name,
        child.parent_id,
        parent.depth + 1,
        parent.id_path || child.category_id,
        child.category_id = ANY(parent.id_path) AS is_cycle
    FROM lab_r434.categories AS child
    JOIN category_tree AS parent
        ON child.parent_id = parent.category_id
    WHERE NOT parent.is_cycle
      AND NOT child.category_id = ANY(parent.id_path)
)
SELECT
    category_id,
    category_name,
    parent_id,
    depth,
    id_path
FROM category_tree
ORDER BY depth, category_id;
~~~

The predicate `NOT child.category_id = ANY(parent.id_path)` prevents adding any node already present on the current branch, stopping recursion at the cycle-closing edge.

Note: because the predicate blocks the repeated node right before adding it, the query above silently **skips the cycle edge**; `is_cycle` in returned rows is always `FALSE`. To emit the cycle-causing row/edge for error reporting, use the diagnostic query in the next section or the `CYCLE` clause.

### 10.2. A Path Guard Protects Only the Active Path

Do not share a single global visited ID set across all branches if the model is a DAG, because the same node can legitimately be reached via multiple parents without forming a cycle. In a tree/forest where each node has one parent, a single unique path from root is standard. In a DAG, distinguish between:

- A node visited earlier via a different branch.
- A node reappearing on the current path itself.

Only the second case is a cycle.

### 10.3. PostgreSQL CYCLE Clause

PostgreSQL supports the `CYCLE` clause on recursive CTEs in versions that implement it (PostgreSQL 14+). It automatically tracks seen keys and generates a cycle-flag column and path array:

~~~sql
WITH RECURSIVE walk AS (
    SELECT
        c.category_id,
        c.category_name,
        c.parent_id,
        0 AS depth
    FROM lab_r434.categories AS c
    WHERE c.category_id = 2

    UNION ALL

    SELECT
        child.category_id,
        child.category_name,
        child.parent_id,
        parent.depth + 1
    FROM lab_r434.categories AS child
    JOIN walk AS parent
        ON child.parent_id = parent.category_id
)
CYCLE category_id SET is_cycle USING id_path
SELECT
    category_id,
    category_name,
    parent_id,
    depth,
    is_cycle,
    id_path
FROM walk
ORDER BY depth, id_path;
~~~

`CYCLE` creates `is_cycle` and `id_path`. When a cycle is detected on a branch, the flagged row is emitted so the outer query can observe it, and that recursive branch stops looping.

On older PostgreSQL versions or other dialects, maintain a manual visited path using a supported data type.

## 11. Detecting Cycles Even When Disconnected from Roots

Queries starting from `parent_id IS NULL` only reach nodes connected to a root. If a group of nodes forms a cycle with no root, it is completely invisible to root traversals. To audit the entire adjacency list, start once from **every node** and walk upward via `parent_id`.

### 11.1. Walking Parent Chains from Every Node

~~~sql
WITH RECURSIVE parent_walk AS (
    SELECT
        c.category_id AS start_id,
        c.category_id AS current_id,
        c.parent_id,
        ARRAY[c.category_id]::BIGINT[] AS id_path,
        FALSE AS is_cycle
    FROM lab_r434.categories AS c

    UNION ALL

    SELECT
        w.start_id,
        p.category_id,
        p.parent_id,
        w.id_path || p.category_id,
        p.category_id = ANY(w.id_path) AS is_cycle
    FROM parent_walk AS w
    JOIN lab_r434.categories AS p
        ON p.category_id = w.parent_id
    WHERE NOT w.is_cycle
      AND NOT p.category_id = ANY(w.id_path)
)
SELECT
    start_id,
    current_id,
    id_path
FROM parent_walk
WHERE is_cycle;
~~~

Here the recursive branch walks only **upward to parents**. When the next parent is already in the path, a cycle row is detected. To keep that detected row rather than filtering it out upfront, omit the trailing `NOT p.category_id = ANY(w.id_path)`; `is_cycle` will flag it. Full query to report cycle-forming paths:

~~~sql
WITH RECURSIVE parent_walk AS (
    SELECT
        c.category_id AS start_id,
        c.category_id AS current_id,
        c.parent_id,
        ARRAY[c.category_id]::BIGINT[] AS id_path,
        FALSE AS is_cycle
    FROM lab_r434.categories AS c

    UNION ALL

    SELECT
        w.start_id,
        p.category_id,
        p.parent_id,
        w.id_path || p.category_id,
        p.category_id = ANY(w.id_path)
    FROM parent_walk AS w
    JOIN lab_r434.categories AS p
        ON p.category_id = w.parent_id
    WHERE NOT w.is_cycle
)
SELECT
    start_id,
    id_path AS cycle_path
FROM parent_walk
WHERE is_cycle
ORDER BY start_id;
~~~

The output may list multiple paths for the same cycle because every node in that component acts as a `start_id`. This reports cycles per starting node, not a canonical deduplicated cycle list.

### 11.2. Why Must You Start from Every Node?

Suppose:

~~~text
Root A -> Child B -> Child C

X -> Y -> Z -> X
~~~

Traversing from root A reaches only A, B, and C. Cycle `X-Y-Z-X` has no root, so any query starting exclusively from roots misses it. Starting `parent_walk` from every row catches disconnected cyclic components too.

### 11.3. Supporting Indexes

In an adjacency list, an index on `parent_id` speeds up child lookups. Ancestor walks moving from `parent_id` to the primary key typically leverage the `category_id` index. On large tables, inspect query plans and recursive expansion counts. Never raise recursion limits just to mask dirty cyclic data.

## 12. Checking for Orphans and Self-Parents

When a foreign key is created and `VALID`, orphans cannot arise through normal operations. However, bulk imports, unvalidated constraints, or migrations can leave orphaned rows behind.

### 12.1. Finding Nonexistent parent_id Values

~~~sql
SELECT
    c.category_id,
    c.category_code,
    c.parent_id
FROM lab_r434.categories AS c
LEFT JOIN lab_r434.categories AS p
    ON p.category_id = c.parent_id
WHERE c.parent_id IS NOT NULL
  AND p.category_id IS NULL;
~~~

Expected result is 0 rows. This is a referential integrity check, not a cycle check.

### 12.2. Finding Self-Parenting Nodes

~~~sql
SELECT
    category_id,
    category_code,
    parent_id
FROM lab_r434.categories
WHERE category_id = parent_id;
~~~

The table's `CHECK` constraint already blocks this case. The query remains useful when auditing legacy data or inspecting a table prior to adding constraints.

### 12.3. Three Distinct Checks

| Check | Detects |
| --- | --- |
| Foreign key / orphan query | Does the referenced parent exist? |
| Self-parent CHECK / query | Does a node directly reference itself as parent? |
| Recursive cycle detection | Does a multi-hop path loop back to an earlier node? |

Never substitute one check for another.

## 13. Testing a Cycle in the Sandbox

The initial sample dataset is a valid forest. Let's intentionally introduce a cycle to verify our diagnostic query, then roll back.

### 13.1. Creating a Three-Node Cycle in a Transaction

In the original data:

- Electronics (2) has parent Store (1).
- Computers (3) has parent Electronics (2).
- Laptops (4) has parent Computers (3).

Change Electronics' parent to Laptops:

~~~sql
BEGIN;

UPDATE lab_r434.categories
SET parent_id = 4
WHERE category_id = 2;

-- Run the cycle detection query from Section 11.2 here.

ROLLBACK;
~~~

The relationships become:

~~~text
Electronics (2)
    parent = Laptops (4)
Laptops (4)
    parent = Computers (3)
Computers (3)
    parent = Electronics (2)

2 -> 4 -> 3 -> 2
~~~

The foreign key remains satisfied because all three rows exist. The self-parent `CHECK` is not violated either because no row points directly to itself. Only cycle detection catches the bug.

### 13.2. Why Do Root Traversals Miss This Cycle?

After the `UPDATE`, Store (1) no longer has any path to Electronics (2), because Electronics now points to Laptops. Component `2-3-4` becomes a cycle detached from all roots. A CTE starting from `parent_id IS NULL` never finds it.

This is why full-table audits must initiate `parent_walk` from every node.

### 13.3. Always Roll Back Test Data

After running diagnostics, execute `ROLLBACK` as shown. If your SQL client uses autocommit or runs each statement in its own transaction, verify that the transaction is truly open before testing. Never leave cyclic data in a shared database.

## 14. Preventing Cycles When Moving a Node to a New Parent

Suppose an administrator wants to move node M under parent P. This move is valid only if **P is neither M itself nor anywhere inside M's subtree**.

If P is a descendant of M, setting `parent_id = P` turns M into a descendant of itself along the new edge.

### 14.1. Validation Rule

~~~text
Moving M under P

1. Find M's subtree, including M itself.
2. Check whether P is inside the subtree.
3. If yes: reject, because it would create a cycle.
4. If no: proceed, provided other conditions are valid.
~~~

### 14.2. Pre-UPDATE Validation Query

PostgreSQL example with two bind parameters:

- `$1`: `category_id` of the moving node.
- `$2`: `category_id` of the new parent; NULL means promoting to a root.

~~~sql
WITH RECURSIVE moving_subtree AS (
    SELECT c.category_id
    FROM lab_r434.categories AS c
    WHERE c.category_id = $1

    UNION ALL

    SELECT child.category_id
    FROM lab_r434.categories AS child
    JOIN moving_subtree AS parent
        ON child.parent_id = parent.category_id
)
SELECT
    EXISTS (
        SELECT 1
        FROM lab_r434.categories
        WHERE category_id = $1
    ) AS moving_node_exists,
    (
        $2 IS NULL
        OR NOT EXISTS (
            SELECT 1
            FROM moving_subtree
            WHERE category_id = $2
        )
    ) AS parent_is_outside_subtree;
~~~

If `moving_node_exists = FALSE`, the node being moved does not exist. If `parent_is_outside_subtree = FALSE`, the target parent lies inside the moving node's own branch and the move would form a cycle. The foreign key also checks that the new parent exists upon `UPDATE`, though the application should still return a clear business error.

### 14.3. Valid Move Example

Move Desktops (5) to become a direct child of Phones (6):

~~~sql
UPDATE lab_r434.categories
SET parent_id = 6
WHERE category_id = 5;
~~~

Phones is not in Desktops' subtree, so the new link creates no cycle. Production moves must still run inside a transaction with concurrency control as explained next.

### 14.4. Invalid Move Example

Moving Electronics (2) under Laptops (4) would create a cycle because Laptops is a descendant of Electronics. The validation query returns `parent_is_outside_subtree = FALSE`.

## 15. Why Pre-UPDATE Checks Alone Are Not Enough Under Concurrency

Suppose two transactions run simultaneously:

1. Transaction A checks moving node X under Y; currently Y is outside X's subtree, so it looks valid.
2. Transaction B checks moving Y under X; currently X is outside Y's subtree, so it also looks valid.
3. A updates `X.parent_id = Y`.
4. B updates `Y.parent_id = X`.

If both checks read the old state and both commit, the result creates the cycle `X-Y-X`. This is the classic **race condition** of check-then-write.

A check that holds true in one snapshot does not stay safe when another transaction concurrently mutates the tree.

### 15.1. Serializing Tree Mutations

A straightforward approach is using a shared transaction-scoped advisory lock across all operations that modify `parent_id` in the tree:

~~~sql
BEGIN;

-- All hierarchy-modifying flows must acquire the same lock.
SELECT pg_advisory_xact_lock(434, 1);

-- Run moving_subtree query to validate.
-- Only UPDATE if moving node exists and new parent is outside its subtree.

UPDATE lab_r434.categories
SET parent_id = 6
WHERE category_id = 5;

COMMIT;
~~~

Advisory locks are application-level conventions, not automatically attached to tables. Every write path capable of altering the hierarchy must honor the same lock. Use transaction-level locks so they release automatically upon `COMMIT` or `ROLLBACK`.

The key pair `(434, 1)` is just an illustrative namespace; pick your own application keys. If there are independent per-tenant trees, scope locks per tenant to avoid unnecessary global serialization.

### 15.2. SERIALIZABLE and Retries

`SERIALIZABLE` transaction isolation detects non-serializable concurrent schedules and aborts one transaction. The application must recognize serialization failures and retry the entire transaction according to policy.

`SERIALIZABLE` does not mean every operation succeeds automatically, nor does it replace cycle validation logic. Test behavior per DBMS, isolation level, and retry logic.

### 15.3. Choosing the Right Protection

| Approach | Key Consideration |
| --- | --- |
| Check then UPDATE only | Race condition when multiple writers alter the tree |
| Row-level locks on related rows | Must identify and lock the right scope; locking one node may not suffice |
| Tree/tenant advisory lock | Simple serialization if every writer honors the convention |
| SERIALIZABLE | Can abort transactions; requires controlled retries |
| Locking trigger | Enforces rules close to the table, covering standard UPDATEs |

## 16. Encapsulating Node Moves in PostgreSQL

When multiple applications or SQL paths can update `parent_id`, a shared database function/procedure centralizes validation. The critical concurrency rule is **acquiring the shared lock before running validation checks**, and then updating within the same transaction.

The example below creates a move function using `SECURITY DEFINER` so application roles only need permission to execute the function; the function owner must be a trusted non-superuser role. `search_path` is pinned and all objects are schema-qualified.

~~~sql
CREATE OR REPLACE FUNCTION lab_r434.move_category(
    p_category_id BIGINT,
    p_new_parent_id BIGINT
)
RETURNS VOID
LANGUAGE plpgsql
VOLATILE
SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
DECLARE
    v_node_exists BOOLEAN;
    v_parent_exists BOOLEAN;
    v_subtree_has_cycle BOOLEAN;
    v_parent_chain_has_cycle BOOLEAN;
    v_would_create_cycle BOOLEAN;
BEGIN
    IF p_category_id IS NULL THEN
        RAISE EXCEPTION USING
            ERRCODE = '22023',
            MESSAGE = 'A category identifier is required';
    END IF;

    -- Shared lock must be acquired before validation queries.
    PERFORM pg_catalog.pg_advisory_xact_lock(434, 1);

    SELECT EXISTS (
        SELECT 1
        FROM lab_r434.categories
        WHERE category_id = p_category_id
    )
    INTO v_node_exists;

    IF NOT v_node_exists THEN
        RAISE EXCEPTION USING
            ERRCODE = 'P0002',
            MESSAGE = 'Category was not found';
    END IF;

    IF p_new_parent_id IS NOT NULL THEN
        SELECT EXISTS (
            SELECT 1
            FROM lab_r434.categories
            WHERE category_id = p_new_parent_id
        )
        INTO v_parent_exists;

        IF NOT v_parent_exists THEN
            RAISE EXCEPTION USING
                ERRCODE = 'P0002',
                MESSAGE = 'Parent category was not found';
        END IF;
    END IF;

    -- Inspect current subtree, including any legacy cycle if present.
    WITH RECURSIVE descendants(category_id, id_path, is_cycle) AS (
        SELECT
            p_category_id,
            ARRAY[p_category_id]::BIGINT[],
            FALSE

        UNION ALL

        SELECT
            child.category_id,
            d.id_path || child.category_id,
            child.category_id = ANY(d.id_path)
        FROM lab_r434.categories AS child
        JOIN descendants AS d
            ON child.parent_id = d.category_id
        WHERE NOT d.is_cycle
    )
    SELECT
        COALESCE(BOOL_OR(is_cycle), FALSE),
        COALESCE(BOOL_OR(category_id = p_new_parent_id), FALSE)
    INTO v_subtree_has_cycle, v_would_create_cycle
    FROM descendants;

    IF v_subtree_has_cycle THEN
        RAISE EXCEPTION USING
            ERRCODE = '23514',
            MESSAGE = 'The category subtree already contains a cycle';
    END IF;

    IF v_would_create_cycle THEN
        RAISE EXCEPTION USING
            ERRCODE = '23514',
            MESSAGE = 'Moving the category would create a cycle';
    END IF;

    -- Do not attach a node to a branch whose ancestor chain already contains a cycle.
    IF p_new_parent_id IS NOT NULL THEN
        WITH RECURSIVE parent_walk(
            category_id, parent_id, id_path, is_cycle
        ) AS (
            SELECT
                c.category_id,
                c.parent_id,
                ARRAY[c.category_id]::BIGINT[],
                FALSE
            FROM lab_r434.categories AS c
            WHERE c.category_id = p_new_parent_id

            UNION ALL

            SELECT
                p.category_id,
                p.parent_id,
                w.id_path || p.category_id,
                p.category_id = ANY(w.id_path)
            FROM parent_walk AS w
            JOIN lab_r434.categories AS p
                ON p.category_id = w.parent_id
            WHERE NOT w.is_cycle
        )
        SELECT COALESCE(BOOL_OR(is_cycle), FALSE)
        INTO v_parent_chain_has_cycle
        FROM parent_walk;

        IF v_parent_chain_has_cycle THEN
            RAISE EXCEPTION USING
                ERRCODE = '23514',
                MESSAGE = 'The proposed parent belongs to a cyclic hierarchy';
        END IF;
    END IF;

    UPDATE lab_r434.categories
    SET parent_id = p_new_parent_id
    WHERE category_id = p_category_id;
END;
$function$;
~~~

Execution sequence:

1. Acquire the shared advisory transaction lock.
2. Confirm both the moving node and target parent exist.
3. Traverse the moving node's subtree; reject if it already contains a legacy cycle.
4. Reject if the target parent lies inside the moving node's subtree.
5. Verify the target parent's ancestor chain does not enter a legacy cycle.
6. Update `parent_id`; the foreign key still guards referential integrity.

If `p_new_parent_id` is NULL, the function promotes the node to a root. If it equals `p_category_id`, the subtree contains the node itself, so validation rejects it.

### 16.1. Restricting Privileges to Enforce Function Usage

A `SECURITY DEFINER` function runs with its owner's privileges. Pick a dedicated, trusted owner and grant only the required table permissions. After creating the function, revoke default `EXECUTE` from `PUBLIC` and grant it only to the authorized application role:

~~~sql
-- Replace app_category_editor with the role created in your environment.
REVOKE ALL
ON FUNCTION lab_r434.move_category(BIGINT, BIGINT)
FROM PUBLIC;

GRANT USAGE ON SCHEMA lab_r434
TO app_category_editor;

GRANT EXECUTE
ON FUNCTION lab_r434.move_category(BIGINT, BIGINT)
TO app_category_editor;

-- Prevent the calling role from directly updating parent_id.
REVOKE UPDATE (parent_id)
ON lab_r434.categories
FROM app_category_editor;
~~~

If the role inherits table-level `UPDATE` from `PUBLIC` or another role membership, revoke those broader grants too; a column-level `REVOKE` does not override a table-level `UPDATE` privilege granted via another path. If the role needs to edit other columns, grant column-level privileges appropriately. Ensure the function owner has `SELECT` and `UPDATE` on the table.

### 16.2. Calling the Function

~~~sql
SELECT lab_r434.move_category(5, 6);
~~~

This moves Desktops (5) under Phones (6). It can be called inside an explicit transaction if combined with other business updates:

~~~sql
BEGIN;

SELECT lab_r434.move_category(5, 6);

-- Perform other dependent changes if needed.

COMMIT;
~~~

If any step fails, `ROLLBACK` undoes changes within the transaction.

### 16.3. Why Must the Lock Be Acquired Before Validation Queries?

If two transactions read the old state before either updates, each move looks valid on its own yet together they create a cycle. By acquiring the advisory lock before the validation `SELECT`s, under `READ COMMITTED` calls sharing the lock are serialized and the second caller sees the committed state from the first caller.

If the application uses `REPEATABLE READ` or `SERIALIZABLE`, the transaction snapshot may already be established before waiting on the lock. In that case, acquire the lock before reading any data, handle serialization errors, and retry the entire transaction. Never assume an advisory lock refreshes a transaction's snapshot.

### 16.4. Scope of Protection

- Every path that modifies `parent_id` must be constrained to go through this function or the exact same locking/validation protocol.
- Prevent application roles from altering functions, triggers, or disabling checks.
- Bulk imports, replication, restores, and privileged operations require dedicated audit steps.
- When moving multiple nodes together, validate the entire target state before applying.
- Test with concurrent writers, rollbacks, and real isolation levels.

Advisory locks are cooperative application conventions, not table-bound enforcement. They protect only writers honoring the same lock key. If any write path bypasses the function, invariants can break; combine privilege restrictions with periodic data audits.

## 17. Checking Depth and Resource Limits

Even a valid acyclic tree can become too deep for certain UIs or applications. Depth limiting is a separate requirement from cycle detection.

### 17.1. Limiting Display Depth

~~~sql
WITH RECURSIVE subtree AS (
    SELECT
        category_id,
        category_name,
        parent_id,
        0 AS depth
    FROM lab_r434.categories
    WHERE category_id = 1

    UNION ALL

    SELECT
        child.category_id,
        child.category_name,
        child.parent_id,
        parent.depth + 1
    FROM lab_r434.categories AS child
    JOIN subtree AS parent
        ON child.parent_id = parent.category_id
    WHERE parent.depth < 3
)
SELECT *
FROM subtree
ORDER BY depth, category_id;
~~~

`parent.depth < 3` allows adding nodes at depths 1, 2, and 3, stopping expansion from depth-3 nodes. This is a display cap, not proof that deeper nodes do not exist.

### 17.2. Distinguishing Truncation from Complete Results

If an API fetches only the top three levels, the response should indicate whether results were truncated or more levels can be loaded. Never label a depth-truncated result as the “complete tree”.

### 17.3. Do Not Rely on Recursion Limits to Fix Cycles

Some DBMSs enforce recursion caps or options like `MAXRECURSION`. Those limits let broken queries fail safely instead of burning resources endlessly, but they do not make cyclic data a valid tree. Detect cycles and fix the source data.

## 18. Deleting Branches, Moving Branches, and Integrity

Operations on a tree node often affect an entire subtree.

### 18.1. Previewing a Subtree Before Deletion

~~~sql
WITH RECURSIVE subtree AS (
    SELECT category_id, category_name, parent_id, 0 AS depth
    FROM lab_r434.categories
    WHERE category_id = 7

    UNION ALL

    SELECT child.category_id, child.category_name,
           child.parent_id, parent.depth + 1
    FROM lab_r434.categories AS child
    JOIN subtree AS parent
        ON child.parent_id = parent.category_id
)
SELECT *
FROM subtree
ORDER BY depth, category_id;
~~~

Previewing reveals the exact blast radius. For large hierarchies, check permissions, row counts, product references, and dependent tables before deleting.

### 18.2. ON DELETE RESTRICT, CASCADE, or SET NULL?

The self-referencing `parent_id` foreign key can use:

- `RESTRICT`/`NO ACTION`: blocks deleting a parent while children reference it.
- `CASCADE`: deletes direct and indirect descendants down the FK chain.
- `SET NULL`: turns direct children into roots; their own descendants remain underneath them.

No single option fits every domain. Product catalogs often block deletion while products or subcategories exist; folder systems may move branches; temporary hierarchies might allow deleting an entire subtree after confirmation.

### 18.3. Moving a Branch Is More Than Changing One Row's Parent

When moving a node, all its descendants move with it because their `parent_id` values still point to the branch root. However, if your model maintains auxiliary relationship tables, inherited permissions, cached paths, or a closure table, update those structures atomically inside the same transaction or consistent pipeline.

## 19. Alternative Models for Category Trees

Adjacency lists are not the only option.

### 19.1. Adjacency List

Each row stores `parent_id`.

**Pros:** easy `INSERT`, `UPDATE`, direct parent representation, straightforward FK enforcement.

**Cons:** subtree/ancestor queries require recursion; cycle prevention requires extra logic.

### 19.2. Materialized Path

Each row stores the full path from the root, e.g.:

~~~text
1
1/2
1/2/3
1/2/3/4
~~~

Prefix queries can fetch subtrees easily depending on types and indexes. However, moving a branch requires updating the path of every descendant. String paths also need escaping/encoding rules if codes can contain delimiters.

### 19.3. Nested Sets

Each node stores `left` and `right` numbers bounding its descendants. Subtree queries use range predicates, while `INSERT`, `DELETE`, and node moves often require updating many rows.

### 19.4. Closure Table

Stores every ancestor–descendant pair:

~~~text
ancestor_id | descendant_id | depth
-----------------------------------
1           | 1             | 0
1           | 2             | 1
1           | 3             | 2
1           | 4             | 3
2           | 2             | 0
2           | 3             | 1
2           | 4             | 2
3           | 3             | 0
3           | 4             | 1
4           | 4             | 0
~~~

Ancestor and subtree queries become simple JOINs, at the cost of storing more rows and accurately maintaining closure rows when moving branches.

### 19.5. Choosing a Model by Workload

| Need | Model Worth Considering |
| --- | --- |
| Frequent node inserts/moves, moderate tree reads | Adjacency list |
| Frequent prefix-based subtree reads | Materialized path |
| Heavy subtree range reads, rare structural changes | Nested sets |
| Very frequent ancestor/descendant queries | Closure table |
| Multi-parent nodes | Edge-table DAG, not single `parent_id` |

Never pick a model based on a single query. Weigh read/write ratios, tree size, depth, concurrency, permission inheritance, and derived-data maintenance costs.

## 20. When a Category Has Multiple Parents: The DAG Model

If an article can appear under multiple topics, separate node and edge tables:

~~~sql
CREATE TABLE lab_r434.topic_nodes (
    node_id BIGINT PRIMARY KEY,
    node_name TEXT NOT NULL
);

CREATE TABLE lab_r434.topic_edges (
    parent_id BIGINT NOT NULL
        REFERENCES lab_r434.topic_nodes(node_id),
    child_id BIGINT NOT NULL
        REFERENCES lab_r434.topic_nodes(node_id),
    PRIMARY KEY (parent_id, child_id),
    CHECK (parent_id <> child_id)
);

CREATE INDEX topic_edges_child_idx
    ON lab_r434.topic_edges(child_id);
~~~

One node can appear in multiple rows of `topic_edges` as `child_id`. When traversing a DAG, the same node can be reached via multiple valid paths without any cycle. Therefore:

- Do not use a global visited set to drop all revisits if enumerating all paths.
- Still guard against a node repeating along the **current path**.
- Distinguish path counts from distinct node counts.
- Cycle detection must follow edges and inspect the path.

### 20.1. Traversing a DAG with a Path Guard

~~~sql
WITH RECURSIVE paths AS (
    SELECT
        n.node_id,
        n.node_name,
        ARRAY[n.node_id]::BIGINT[] AS id_path,
        0 AS depth
    FROM lab_r434.topic_nodes AS n
    WHERE n.node_id = 1

    UNION ALL

    SELECT
        child.node_id,
        child.node_name,
        p.id_path || child.node_id,
        p.depth + 1
    FROM paths AS p
    JOIN lab_r434.topic_edges AS e
        ON e.parent_id = p.node_id
    JOIN lab_r434.topic_nodes AS child
        ON child.node_id = e.child_id
    WHERE NOT child.node_id = ANY(p.id_path)
)
SELECT *
FROM paths
ORDER BY depth, id_path;
~~~

In a DAG, a node can appear multiple times in the result because multiple valid paths reach it. If only distinct nodes are needed, define how to pick a canonical path or deduplicate after traversal. To detect cycles, retain the repeating edge rather than filtering it out silently.

## 21. Integrity Audits Before Putting a Tree into Production

An audit procedure may include:

1. Checking that every `parent_id` references an existing row.
2. Checking for self-parents.
3. Searching for cycles starting from every node, not only roots.
4. Counting roots and confirming the forest matches the expected business tree count.
5. Checking for abnormally deep paths.
6. Checking for duplicate category codes or duplicate sibling names if disallowed.
7. Checking inactive nodes that have active children against display rules.
8. Checking dependent tables and inherited permissions.

### 21.1. Counting Roots

~~~sql
SELECT COUNT(*) AS root_count
FROM lab_r434.categories
WHERE parent_id IS NULL;
~~~

With the sample fixture, expected count is 2.

### 21.2. Checking Maximum Depth

~~~sql
WITH RECURSIVE tree AS (
    SELECT category_id, parent_id, 0 AS depth
    FROM lab_r434.categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT c.category_id, c.parent_id, t.depth + 1
    FROM lab_r434.categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id
)
SELECT MAX(depth) AS max_depth
FROM tree;
~~~

This query assumes no root-connected cycles exist. Run a cycle audit first or add a path guard on untrusted data.

### 21.3. Verifying Every Node Can Reach a Root

In a valid forest, every node must have a finite parent chain terminating at a root. If a node cannot reach a root, it likely sits inside a cycle or has broken references.

The all-nodes `parent_walk` from Section 11 determines parent paths; combine it with root-reachability checks to classify anomalous nodes.

## 22. Syntax Differences Across DBMSs

Recursive traversal and path-guard principles are shared, while syntax and limits differ.

### 22.1. PostgreSQL

PostgreSQL uses `WITH RECURSIVE`. Paths can be tracked via arrays and `ANY`, or using `CYCLE`/`SEARCH` in supported versions. There is no SQL Server-style `MAXRECURSION` query hint; design explicit stop conditions and validate data.

### 22.2. SQL Server

SQL Server uses recursive CTEs with anchor and recursive members, without placing the `RECURSIVE` keyword after `WITH`. Track paths using strings or structured encodings with careful delimiter and length handling. `OPTION (MAXRECURSION n)` caps iterations, though it does not fix cycles.

~~~sql
-- SQL Server illustration:
WITH CategoryTree AS (
    SELECT
        category_id,
        parent_id,
        category_name,
        0 AS depth
    FROM dbo.Categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        t.depth + 1
    FROM dbo.Categories AS c
    JOIN CategoryTree AS t
        ON c.parent_id = t.category_id
)
SELECT *
FROM CategoryTree
ORDER BY depth, category_id
OPTION (MAXRECURSION 100);
~~~

`MAXRECURSION` is a safety cap. For legitimately deep trees, set an appropriate limit; setting `0` removes the default cap and should be used carefully.

### 22.3. MySQL

MySQL 8.0 supports recursive CTEs via `WITH RECURSIVE`. Anchor column types determine the CTE result types; if a string path can grow longer than the anchor value, `CAST` the anchor to sufficient length. JSON arrays or delimited string paths can be used with matching membership checks.

MySQL also provides a configurable recursion limit such as `cte_max_recursion_depth`; this limit does not replace cycle detection.

### 22.4. Oracle Database

Oracle supports hierarchical queries via `CONNECT BY PRIOR` as well as recursive subquery factoring. `CONNECT BY NOCYCLE` avoids following cycle-creating paths; `CONNECT_BY_ISCYCLE` flags cycle positions in appropriate contexts.

~~~sql
-- Oracle illustration:
SELECT
    category_id,
    parent_id,
    category_name,
    LEVEL AS depth
FROM categories
START WITH parent_id IS NULL
CONNECT BY NOCYCLE PRIOR category_id = parent_id
ORDER SIBLINGS BY sort_order, category_id;
~~~

`PRIOR category_id = parent_id` walks parent to child. `ORDER SIBLINGS BY` orders siblings while preserving hierarchical structure.

### 22.5. SQLite

SQLite supports recursive CTEs via `WITH RECURSIVE`. It lacks PostgreSQL array types; use delimited string paths with safely chosen delimiters or JSON functions if supported by the build. Cap depth and track paths to prevent cycles.

~~~sql
-- SQLite illustration, integer IDs and an explicitly chosen delimiter:
WITH RECURSIVE tree(category_id, parent_id, depth, path) AS (
    SELECT
        category_id,
        parent_id,
        0,
        '/' || category_id || '/'
    FROM categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        t.depth + 1,
        t.path || c.category_id || '/'
    FROM categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id
    WHERE instr(t.path, '/' || c.category_id || '/') = 0
)
SELECT *
FROM tree
ORDER BY depth, category_id;
~~~

With integer IDs and surrounding slashes, substring checks avoid confusing ID `1` with ID `11`. If paths use arbitrary text codes, encode/escape delimiters or use a proper JSON structure.

### 22.6. Comparison Table

| DBMS | Hierarchical Query Form | Common Cycle Guard / Limit |
| --- | --- | --- |
| PostgreSQL | `WITH RECURSIVE` | Array paths, `CYCLE`/`SEARCH` in supported versions |
| SQL Server | Recursive CTE | Manual path guard, `OPTION (MAXRECURSION)` |
| MySQL 8+ | `WITH RECURSIVE` | Path guard, `cte_max_recursion_depth` |
| Oracle | `CONNECT BY` or recursive subquery factoring | `NOCYCLE`, `CONNECT_BY_ISCYCLE`, paths |
| SQLite | `WITH RECURSIVE` | Path guard, engine recursion limits |

Check DBMS versions before using advanced syntax. Recursion limits protect against runaway resource consumption; they never guarantee the underlying data is a valid tree.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing `parent_id` with no cycle checks | Parent chains can loop back to older nodes | Recursive validation and write guards |
| Assuming FKs prevent cycles | FKs only verify the parent exists | Validate full paths |
| Relying solely on `CHECK (parent_id <> id)` | Blocks only self-cycles | Check multi-node cycles |
| Auditing only from roots | Misses disconnected cycles | Start `parent_walk` from every node |
| Recursive CTE with `UNION ALL` and no path guard | Can loop indefinitely | Visited path or `CYCLE` |
| Using global visited set on a DAG | Wrongly drops valid alternate paths | Check repeats only on current path |
| No outer `ORDER BY` | Display order is not guaranteed | Sort by path/`sort_order`/ID |
| Filtering `is_active` in the wrong place | Unintentionally hides branches or exposes children | Define inactive-node semantics |
| Using `DISTINCT` to hide repeated nodes | Masks symptoms, loses path info | Fix grain and cycles |
| Confusing depth and height | Wrong level/height calculations | Define origin and measurement direction |
| Unescaped string paths | Misidentifies IDs or corrupts breadcrumbs | Use arrays or explicit encoding |
| Check-then-UPDATE without locking | Race between concurrent transactions | Advisory lock / serialization + retry |
| Trigger without shared lock | Still races with concurrent writers | All writers follow the same locking protocol |
| Trigger blocking only new cycles | Legacy cycles remain in table | Audit and repair legacy data |
| Bulk updating multiple nodes with naive per-row checks | Intermediate states complicate validation | Procedure validating entire target state |
| Raising recursion limits to mask cycles | Wastes resources and delays errors | Fix data and add path guards |
| Deleting a parent without inspecting subtree | Unintended branch loss or FK errors | Preview subtree and choose delete policy |
| Using adjacency list for multi-parent nodes | Cannot represent multiple parents cleanly | Edge table / DAG |

## 24. Practice Exercises with Answers

Exercises use schema `lab_r434` and the sample data. Any exercise introducing a cycle must run inside a transaction and roll back after observing results.

### Exercise 1 — Identifying Roots

**Task:** find all categories with no parent.

**Answer:**

~~~sql
SELECT category_id, category_name
FROM lab_r434.categories
WHERE parent_id IS NULL
ORDER BY category_id;
~~~

Expected: Store (1) and Clearance (11).

### Exercise 2 — Finding Direct Children

**Task:** fetch direct child categories of Electronics (2).

**Answer:**

~~~sql
SELECT category_id, category_name
FROM lab_r434.categories
WHERE parent_id = 2
ORDER BY sort_order, category_id;
~~~

Expected: Computers, Phones, and Audio.

### Exercise 3 — Fetching the Whole Tree

**Task:** traverse from all roots and return depth.

**Answer:** use a recursive CTE with anchor `parent_id IS NULL`; the recursive member joins `child.parent_id` to `category_tree.category_id`, incrementing depth by 1 per step.

### Exercise 4 — Breadcrumb for Laptops

**Task:** return the path from the root to `category_id = 4`.

**Answer:** start at node 4, recursive member joins parent by `parent_id`, then `ORDER BY distance_from_start DESC`. Expected: `Store / Electronics / Computers / Laptops`.

### Exercise 5 — Fetching Accessories' Subtree

**Task:** fetch Accessories and all its descendants.

**Answer:** anchor `category_id = 7`, recursive member fetches rows whose `parent_id` equals the current ID. Expected: Accessories, Chargers, and Gadgets.

### Exercise 6 — Descendants Only

**Task:** exclude the starting node from the subtree output.

**Answer:** set `relative_depth = 0` in the anchor, increment by 1 each step, and filter `relative_depth > 0` in the outer `SELECT`.

### Exercise 7 — Finding Leaf Nodes

**Task:** find categories that have no children.

**Answer:** use `NOT EXISTS` on `categories` matching `child.parent_id = c.category_id`.

### Exercise 8 — Checking Self-Parents

**Task:** find rows where `category_id = parent_id`.

**Answer:**

~~~sql
SELECT *
FROM lab_r434.categories
WHERE category_id = parent_id;
~~~

Expected: 0 rows in the valid fixture.

### Exercise 9 — Finding Orphans

**Task:** find non-NULL `parent_id` values lacking a matching parent row.

**Answer:** `LEFT JOIN categories p ON p.category_id = c.parent_id`, filter `c.parent_id IS NOT NULL AND p.category_id IS NULL`.

### Exercise 10 — Why Do FKs Not Prevent Cycles?

**Question:** can `A.parent_id = B` and `B.parent_id = A` satisfy a foreign key?

**Answer:** yes, provided both A and B exist. An FK checks that the referenced row exists, not whether paths loop back to the starting node.

### Exercise 11 — Creating a Two-Node Cycle

**Task:** describe the shortest cycle between two nodes.

**Answer:** `A.parent_id = B` and `B.parent_id = A`. Self-parent `CHECK` does not block it because each node references the other.

### Exercise 12 — Three-Node Cycle in Fixture

**Task:** set Electronics' (2) `parent_id` to Laptops (4).

**Answer:** this forms the chain `2 → 4 → 3 → 2`. Run inside `BEGIN`, detect the cycle, then `ROLLBACK`.

### Exercise 13 — Why Do Root Traversals Miss This Cycle?

**Answer:** after changing the parent, cycle `2-3-4` has no path from root 1. Since the anchor selects only `parent_id IS NULL`, it never seeds traversal from nodes inside the cycle.

### Exercise 14 — Table-Wide Cycle Detection

**Task:** detect cycles even when disconnected from roots.

**Answer:** seed `parent_walk` from every category, step upward along `parent_id` while accumulating an ID array path, and flag `is_cycle` whenever the next parent already appears in the path.

### Exercise 15 — Preventing Cycles When Moving Nodes

**Task:** before moving M under P, verify P is not inside M's subtree.

**Answer:** recursive CTE retrieves M's subtree including M itself. If `EXISTS category_id = P`, reject the move.

### Exercise 16 — Promoting a Node to Root

**Question:** can setting `parent_id = NULL` create a new cycle?

**Answer:** no; it removes an upward edge. Still check business rules, root counts, and structure-dependent permissions.

### Exercise 17 — Why Is an Advisory Lock Needed?

**Scenario:** two concurrent transactions move A under B and B under A.

**Answer:** both can validate against stale snapshots and believe their moves are safe. A shared lock serializes hierarchy modifications so the second transaction validates against the first transaction's committed state.

### Exercise 18 — Does MAXRECURSION Fix Cycles?

**Answer:** no. It merely caps iterations or fails the query with an error per DBMS behavior. The underlying data remains cyclic and must be repaired.

### Exercise 19 — Depth vs. Height

**Question:** root depth is 0; what is the height of a leaf?

**Answer:** a leaf's height is 0 because it has no downward edges. Depth and height measure in opposite directions.

### Exercise 20 — DAG and Global Visited Sets

**Scenario:** a topic has two valid parents that both lead to the same child node.

**Answer:** the child node legitimately appears along two valid paths. A global visited set would wrongly drop the second path. Only treat revisiting a node along the current active path as a cycle.

### Exercise 21 — Computing Height

**Task:** compute the height of each node in a valid tree.

**Answer:** start a downward traversal from each node, increment depth per hop, then `GROUP BY start_id` and take `MAX(depth)`. Ensure data is acyclic or add a path guard.

### Exercise 22 — Ordering Siblings

**Task:** display children ordered by `sort_order`, then `category_id`.

**Answer:** accumulate `sort_path` in the recursive CTE and `ORDER BY sort_path, id_path` in the outer query, or use the DBMS's native hierarchical ordering clause.

### Exercise 23 — Deleting a Branch

**Task:** before deleting Accessories, inspect every affected row.

**Answer:** run the subtree CTE anchored at `category_id = 7` and review all descendants before picking an `ON DELETE` policy or executing the delete.

### Exercise 24 — Choosing a Multi-Parent Model

**Scenario:** an article appears under multiple topics.

**Answer:** use a node table and a `parent_id`/`child_id` edge table. Model it as a DAG if cycles must be prevented; a single `parent_id` column in an adjacency list cannot represent multiple parents.

## 25. Category Tree Operational Checklist

Before putting a tree into production or modifying its structure:

- [ ] Identify whether the model is a tree, forest, or DAG.
- [ ] Define the grain and unique keys of every node/edge.
- [ ] Enforce a foreign key to block orphaned `parent_id` references.
- [ ] Enforce self-parent validation.
- [ ] Have a cycle-audit query starting from every node.
- [ ] Equip recursive CTEs with a path guard or `CYCLE` clause.
- [ ] Give display queries a deterministic `ORDER BY`.
- [ ] Document rules for depth, height, inactive nodes, and roots.
- [ ] Validate reparenting so the new parent lies outside the moving subtree.
- [ ] Serialize concurrent writes or handle serialization retries.
- [ ] Test triggers/procedures under bulk updates and transaction rollbacks.
- [ ] Preview subtrees before deleting or moving branches.
- [ ] Enforce depth and result-size bounds appropriate for the application.
- [ ] Audit imported/migrated data before opening access to users.

## 26. Key Takeaways

| Question | Principle |
| --- | --- |
| What does `parent_id` represent? | A node's direct parent relationship |
| How are roots identified? | `parent_id IS NULL` |
| What is a row with no children? | A leaf node |
| What are the two parts of a recursive CTE? | Anchor member and recursive member |
| Why track paths? | Trace traversal routes and detect repeated nodes |
| Do FKs prevent cycles? | No; they only check that referenced rows exist |
| What does `CHECK (parent_id <> id)` do? | Blocks self-cycles only, not multi-node cycles |
| Why are root-only audits insufficient? | Cycles can be disconnected from every root |
| How do you find all cycles table-wide? | Start `parent_walk` from every node |
| When is moving M under P safe? | When P is outside M's subtree |
| Are pre-UPDATE checks enough under concurrency? | No; require locking/serialization and retries |
| Do advisory locks protect all writers automatically? | Only when every write path honors the same convention |
| Does `MAXRECURSION` fix dirty data? | No; it only caps query execution |
| How does a DAG differ from a tree? | A DAG allows multiple parents and multiple valid paths |
| What is needed before deleting a parent node? | Preview the subtree and choose a deletion policy |

**Core takeaway:** querying category trees requires knowing the traversal direction, starting point, and meaning of each row. Recursive CTEs traverse arbitrary depths; path arrays or `CYCLE` clauses catch paths that loop back to visited nodes. Yet tree integrity must begin at write time: foreign keys prevent nonexistent parents, `CHECK` constraints stop self-parents, and multi-node cycles require full-path validation inside concurrency-controlled transactions. For DAGs, model edges in a dedicated table and distinguish revisiting a node via another valid branch from a true cycle along the active path.
