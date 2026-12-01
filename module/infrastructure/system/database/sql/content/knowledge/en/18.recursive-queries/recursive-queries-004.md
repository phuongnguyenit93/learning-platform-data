# Building Hierarchical Paths and Querying Ancestors and Descendants

Many systems store data in a **hierarchical structure**: product categories have parent and child categories, departments sit within an organizational structure, folders live inside other folders, or a task is broken down into subtasks. When a user selects a category, the application often needs to display **all subcategories at every level**, determine the **ancestor chain** to build a breadcrumb, or construct a **full path** from the root to the current node.

If the data only has two levels, a single `JOIN` might suffice. When the number of levels is **not fixed**, however, hand-written chains of `JOIN`s do not scale. SQL provides **recursive queries**, usually written using `WITH RECURSIVE` or a dialect-equivalent mechanism, to follow parent–child links step by step until no nodes remain to traverse.

This lesson shows how to:

- Represent a hierarchical tree in a relational table using the **adjacency list** model.
- Write recursive CTEs to retrieve an **entire tree**, a **subtree**, **descendants**, and **ancestors**.
- Build **name paths** and **ID paths** from the root to a node.
- Distinguish depth, hops to ancestors, leaf nodes, and roots.
- Order tree traversal; handle cycles, anomalous data, and depth limits.
- Aggregate metrics across a branch, find the lowest common ancestor, and compare syntax across PostgreSQL, MySQL, SQL Server, SQLite, and Oracle.

The main complete examples use **PostgreSQL**. Array syntax, `ARRAY_APPEND`, `STRING_AGG`, `SEARCH`/`CYCLE`, and path functions are specific to PostgreSQL or vary across DBMSs; the final section provides adapted rewrites.

## 1. Concepts: Root, Parent, Child, Ancestor, Descendant, and Path

Consider a category tree:

```text
Store [1]
├── Electronics [2]
│   ├── Computers [4]
│   │   ├── Laptops [6]
│   │   │   └── Gaming Laptops [12]
│   │   └── Components [7]
│   ├── Phones [5]
│   │   ├── Android [10]
│   │   └── iOS [11]
│   └── Accessories [13]
│       └── Chargers [14]
└── Books [3]
    ├── Fiction [8]
    ├── Skills [9]
    └── Programming Books [15]
        ├── SQL [16]
        └── Java [17]
```

Terminology:

| Term | Meaning | Example in the tree |
|---|---|---|
| **Node** | An element of the tree | Category `Computers [4]` |
| **Root node** | A node with no parent | `Store [1]` |
| **Direct parent** | The node immediately above a node | The parent of `Laptops [6]` is `Computers [4]` |
| **Direct child** | A node immediately below a node | The children of `Electronics [2]` are `4, 5, 13` |
| **Ancestor** | Parent, grandparent, ..., up to the root | Ancestors of `Gaming Laptops [12]`: `6, 4, 2, 1` |
| **Descendant** | Children, grandchildren, and deeper levels | Descendants of `Electronics [2]`: `4, 5, 6, 7, 10, 11, 12, 13, 14` |
| **Leaf node** | A node with no children | `Components [7]`, `SQL [16]` |
| **Depth** | Number of edges from the root or subtree root to the node | `Gaming Laptops [12]` has depth `4` relative to root 1 |
| **Path** | Sequence of nodes from the root to the target node | `1 → 2 → 4 → 6 → 12` |

By common convention, **ancestors/descendants exclude the reference node itself**. However, many recursive CTE queries start from **that node** for convenience; the result is then the *subtree including the subtree root*, and if you want only descendants, you add a filter to exclude the anchor row. This lesson explicitly distinguishes both cases.

### 1.1. ID Paths and Name Paths Serve Different Purposes

For `Gaming Laptops [12]`:

```text
ID path:
1 / 2 / 4 / 6 / 12

Name path:
Store / Electronics / Computers / Laptops / Gaming Laptops
```

**ID paths** rely on stable keys and are useful for relationship checks, cycle detection, and structural sorting. **Name paths** work well for displaying breadcrumbs to users, though they change whenever a category is renamed. Two categories in different branches can also **share the same name**; never use name strings as unique identities.

## 2. The Adjacency List Model: Each Row Stores Its Parent's ID

The simplest way to store a tree in a relational table is placing a `parent_id` column pointing to `category_id` of another row in the **same table**:

```sql
-- PostgreSQL
CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY CHECK (category_id > 0),
    parent_id INTEGER REFERENCES categories(category_id),
    category_name TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0 CHECK (sort_order >= 0),
    CHECK (parent_id IS NULL OR parent_id <> category_id)
);
```

Meaning:

- `category_id` is the unique identifying key of the category.
- `parent_id` holds the key of the **direct parent**; `NULL` indicates a node with no parent.
- `category_name` holds the display label.
- `sort_order` holds the desired order among sibling nodes under the same parent, not a relational key.
- The foreign key constraint prevents `parent_id` from pointing to a **nonexistent** ID in valid data states.
- `CHECK (parent_id <> category_id)` prevents a node from picking itself as its own direct parent, but **is not enough to prevent multi-node cycles** such as `A → B → C → A`.

This model is called an **adjacency list**. It is very convenient for fetching a direct parent or direct children, whereas traversing an unknown number of levels requires a **recursive query** or an auxiliary structure.

### 2.1. Loading a Fixed Example Tree

```sql
INSERT INTO categories
    (category_id, parent_id, category_name, sort_order)
VALUES
    (1,  NULL, 'Store',             10),
    (2,  1,    'Electronics',       10),
    (3,  1,    'Books',             20),
    (4,  2,    'Computers',         10),
    (5,  2,    'Phones',            20),
    (6,  4,    'Laptops',           10),
    (7,  4,    'Components',        20),
    (8,  3,    'Fiction',           10),
    (9,  3,    'Skills',            20),
    (10, 5,    'Android',           10),
    (11, 5,    'iOS',               20),
    (12, 6,    'Gaming Laptops',    10),
    (13, 2,    'Accessories',       30),
    (14, 13,   'Chargers',          10),
    (15, 3,    'Programming Books', 30),
    (16, 15,   'SQL',               10),
    (17, 15,   'Java',              20);
```

Inspect the source data:

```sql
SELECT category_id, parent_id, category_name, sort_order
FROM categories
ORDER BY category_id;
```

| ID | parent_id | Category name | sort_order |
|---:|---:|---|---:|
| 1 | `NULL` | Store | 10 |
| 2 | 1 | Electronics | 10 |
| 3 | 1 | Books | 20 |
| 4 | 2 | Computers | 10 |
| 5 | 2 | Phones | 20 |
| 6 | 4 | Laptops | 10 |
| 7 | 4 | Components | 20 |
| 8 | 3 | Fiction | 10 |
| 9 | 3 | Skills | 20 |
| 10 | 5 | Android | 10 |
| 11 | 5 | iOS | 20 |
| 12 | 6 | Gaming Laptops | 10 |
| 13 | 2 | Accessories | 30 |
| 14 | 13 | Chargers | 10 |
| 15 | 3 | Programming Books | 30 |
| 16 | 15 | SQL | 10 |
| 17 | 15 | Java | 20 |

All query examples that follow are based on **these 17 nodes**. There is a single root (`1`), and the structure forms a valid, acyclic tree.

### 2.2. Single-Level Queries Without Recursion

Direct parent of node 12:

```sql
SELECT parent.category_id, parent.category_name
FROM categories AS child
JOIN categories AS parent
    ON parent.category_id = child.parent_id
WHERE child.category_id = 12;
-- 6 | Laptops
```

Direct children of Electronics:

```sql
SELECT category_id, category_name
FROM categories
WHERE parent_id = 2
ORDER BY sort_order, category_id;
```

Result: **4 Computers, 5 Phones, 13 Accessories**. That is only **one level**; Gaming Laptops, Android, and Chargers are missing. When you want all levels, switch to a recursive CTE.

## 3. WITH RECURSIVE Structure: Anchor and Recursive Step

Basic PostgreSQL pattern:

```sql
WITH RECURSIVE ten_cte AS (
    -- Anchor member: starting rows.
    SELECT ...
    FROM ...
    WHERE ...

    UNION ALL

    -- Recursive member: find the next step.
    SELECT ...
    FROM bang_con AS c
    JOIN ten_cte AS t
        ON c.parent_id = t.category_id
)
SELECT ...
FROM ten_cte;
```

Two components:

1. The **anchor member** returns the starting nodes, such as root node `category_id = 1` or any arbitrary node `category_id = 2`.
2. The **recursive member** retrieves nodes related to the just-discovered results, such as rows whose `parent_id` equals the `category_id` of a node currently being processed.

`UNION ALL` combines step outputs without deduplication. Recursive CTE evaluation is executed by the DBMS via an iterative/working-table algorithm; you neither need nor should assume SQL executes in the exact physical order of a Java recursive function.

### 3.1. A Small Example: Fetching Only Descendant IDs of Node 2

```sql
WITH RECURSIVE subtree AS (
    SELECT category_id, parent_id, 0 AS depth
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT c.category_id, c.parent_id, s.depth + 1
    FROM categories AS c
    JOIN subtree AS s
        ON c.parent_id = s.category_id
)
SELECT category_id, parent_id, depth
FROM subtree
ORDER BY depth, category_id;
```

Level-by-level result:

| depth | category_id | parent_id |
|---:|---:|---:|
| 0 | 2 | 1 |
| 1 | 4 | 2 |
| 1 | 5 | 2 |
| 1 | 13 | 2 |
| 2 | 6 | 4 |
| 2 | 7 | 4 |
| 2 | 10 | 5 |
| 2 | 11 | 5 |
| 2 | 14 | 13 |
| 3 | 12 | 6 |

Total **10 rows**: starting node 2 and **9 descendants**. `depth = 0` is the anchor node itself; `depth = 1` are direct children; `depth = 2` are grandchildren; and so on.

When walking from parent to child, the relationship condition is:

```sql
ON c.parent_id = s.category_id
```

If written backward, the query walks up to ancestors or fails to find matching rows. For a tree, the **join direction** is the traversal direction.

**This simple version assumes acyclic data.** Later sections add a list of visited IDs to prevent infinite loops on corrupted data.

## 4. Traversing the Entire Tree and Building Paths from the Root

A typical requirement is retrieving **all categories with their depth and full path**, such as for building breadcrumbs, navigation menus, or exporting the tree structure.

### 4.1. Storing Paths as ID Arrays and Name Arrays

In PostgreSQL, arrays provide a convenient way to accumulate paths step by step:

```sql
WITH RECURSIVE tree AS (
    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        0 AS depth,
        ARRAY[c.category_id] AS path_ids,
        ARRAY[c.category_name]::TEXT[] AS path_names
    FROM categories AS c
    WHERE c.parent_id IS NULL

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        t.depth + 1,
        ARRAY_APPEND(t.path_ids, c.category_id),
        ARRAY_APPEND(t.path_names, c.category_name)
    FROM categories AS c
    JOIN tree AS t
        ON c.parent_id = t.category_id
    WHERE NOT c.category_id = ANY(t.path_ids)
)
SELECT
    category_id,
    parent_id,
    depth,
    REPEAT('  ', depth) || category_name AS indented_name,
    path_ids,
    ARRAY_TO_STRING(path_names, ' / ') AS full_path
FROM tree
ORDER BY path_ids;
```

Column breakdown:

- `depth`: number of edges from the root to the node; the root has depth 0.
- `path_ids`: array of IDs along the path from the root to the current node.
- `path_names`: corresponding array of names for display.
- `ARRAY_APPEND(t.path_ids, c.category_id)`: appends the child node ID to the parent's path.
- `ARRAY_TO_STRING(path_names, ' / ')`: formats a human-readable path string.
- `REPEAT('  ', depth)`: indents names to visualize levels in the result table.
- `WHERE NOT c.category_id = ANY(t.path_ids)`: stops advancing to any ID already present in the current path, blocking cycles **along the active path**.

Notable rows:

| category_id | depth | path_ids | full_path |
|---:|---:|---|---|
| 1 | 0 | `{1}` | Store |
| 2 | 1 | `{1,2}` | Store / Electronics |
| 4 | 2 | `{1,2,4}` | Store / Electronics / Computers |
| 6 | 3 | `{1,2,4,6}` | Store / Electronics / Computers / Laptops |
| 12 | 4 | `{1,2,4,6,12}` | Store / Electronics / Computers / Laptops / Gaming Laptops |
| 14 | 3 | `{1,2,13,14}` | Store / Electronics / Accessories / Chargers |
| 16 | 3 | `{1,3,15,16}` | Store / Books / Programming Books / SQL |

Because the sample data has one root and no cycles, the query returns **17 rows**. Each row represents a node along with its path from the root.

### 4.2. Why Use an ID Array Instead of Concatenating Names Alone?

Simply concatenating text:

```sql
t.full_path || ' / ' || c.category_name
```

also produces a display path, but has several drawbacks:

- Two branches can contain **nodes with identical names**, such as two "Documents" folders.
- Names may contain the delimiter `/` itself, making reverse parsing ambiguous without escaping.
- Renaming a category alters the name path even though the identifying key is unchanged.
- Checking for loops via name strings can fail; cycle checks must test **IDs**.

The ID array represents the identity of each step; the name array is for UI presentation. If you need to store a path key as a string, use explicit delimiters, escaping, and clear ID boundary rules.

### 4.3. Why Does `ORDER BY path_ids` Produce Branch-by-Branch Order?

In PostgreSQL, integer arrays compare lexicographically element by element. Because a parent's path is a **prefix** of its child's path, `ORDER BY path_ids` groups nodes in the same branch together in a **depth-first** order by ID:

```text
1
1 / 2
1 / 2 / 4
1 / 2 / 4 / 6
1 / 2 / 4 / 6 / 12
1 / 2 / 4 / 7
1 / 2 / 5
...
1 / 3
1 / 3 / 8
...
```

That is **output ordering enforced by `ORDER BY`**, not an assertion that PostgreSQL executed the recursive steps in depth-first order. Without `ORDER BY`, row ordering in a recursive CTE result is **not guaranteed**.

## 5. Retrieving a Single Subtree and Descendants of Any Node

Common use case: when a user opens "Electronics", fetch **all categories under Electronics**, not just its three direct children.

### 5.1. Subtree Including the Starting Node

```sql
WITH RECURSIVE subtree AS (
    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        0 AS relative_depth,
        ARRAY[c.category_id] AS path_ids
    FROM categories AS c
    WHERE c.category_id = 2

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        s.relative_depth + 1,
        ARRAY_APPEND(s.path_ids, c.category_id)
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
    WHERE NOT c.category_id = ANY(s.path_ids)
)
SELECT
    category_id,
    category_name,
    relative_depth,
    path_ids
FROM subtree
ORDER BY path_ids;
```

Result ordered by branch ID: **2, 4, 6, 12, 7, 5, 10, 11, 13, 14**. Node `2` has `relative_depth = 0` and is the **subtree root**; all other nodes have depth greater than 0.

### 5.2. Retrieving Only Descendants, Excluding the Starting Node

Keep the same CTE and change the final query:

```sql
SELECT category_id, category_name, relative_depth
FROM subtree
WHERE relative_depth > 0
ORDER BY path_ids;
```

The result contains the **9 descendants**: **4, 6, 12, 7, 5, 10, 11, 13, 14** in path order. `relative_depth` is now the **number of edges from node 2** to each descendant.

Sometimes business logic wants to include the starting node ("descendants or self"). Explicitly name **"subtree including root node"** vs. **"descendants excluding the node itself"** to avoid off-by-one counts or filtering mistakes.

### 5.3. Limiting Traversal Depth

Suppose the UI expands at most **two child levels** below Electronics. Add the condition inside the **recursive part**:

```sql
WITH RECURSIVE subtree AS (
    SELECT category_id, parent_id, category_name, 0 AS relative_depth
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT c.category_id, c.parent_id, c.category_name,
           s.relative_depth + 1
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
    WHERE s.relative_depth < 2
)
SELECT category_id, category_name, relative_depth
FROM subtree
ORDER BY relative_depth, category_id;
```

The result has **9 rows**:

- Depth 0: `2`.
- Depth 1: `4, 5, 13`.
- Depth 2: `6, 7, 10, 11, 14`.

Node `12` (Gaming Laptops) at depth 3 relative to Electronics is excluded. Placing the bound inside the recursive part avoids generating deeper levels, whereas filtering `WHERE relative_depth <= 2` only in the outer query may still force the DBMS to traverse deeper before discarding rows.

**This is a business-level traversal limit, not a full replacement for cycle checking.** A cycle in deep nodes is still corrupted data; the application should prevent it and use appropriate detection mechanisms.

### 5.4. Finding Leaf Nodes Within a Subtree

A node is a leaf if it has **no direct children**:

```sql
WITH RECURSIVE subtree AS (
    SELECT category_id, parent_id, category_name,
           ARRAY[category_id] AS path_ids
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT c.category_id, c.parent_id, c.category_name,
           ARRAY_APPEND(s.path_ids, c.category_id)
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
    WHERE NOT c.category_id = ANY(s.path_ids)
)
SELECT s.category_id, s.category_name
FROM subtree AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM categories AS child
    WHERE child.parent_id = s.category_id
)
ORDER BY s.path_ids;
```

Result: **12 Gaming Laptops, 7 Components, 10 Android, 11 iOS, 14 Chargers** in path order. Any node with **multi-level descendants** necessarily has at least one direct child, so checking `NOT EXISTS (direct child)` suffices to identify leaves.

When using a **depth-capped** query, distinguish "true leaves of the tree" from "nodes sitting on the display cutoff boundary": a depth-2 node might still have children at depth 3. The query above checks the source `categories` table, so it never mistakes a boundary node for a true leaf.

## 6. Querying Ancestors: Walking Up from Child to Parent

To build a breadcrumb for `Gaming Laptops [12]`, we must walk **from the current node up to its parent, then grandparent**, all the way to the root.

The join condition when **walking upward** differs from walking downward:

```sql
ON parent.category_id = current.parent_id
```

### 6.1. Retrieving the Full Ancestor Chain

```sql
WITH RECURSIVE ancestors AS (
    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        0 AS hops,
        ARRAY[c.category_id] AS visited_ids
    FROM categories AS c
    WHERE c.category_id = 12

    UNION ALL

    SELECT
        parent.category_id,
        parent.parent_id,
        parent.category_name,
        a.hops + 1,
        ARRAY_APPEND(a.visited_ids, parent.category_id)
    FROM ancestors AS a
    JOIN categories AS parent
        ON parent.category_id = a.parent_id
    WHERE NOT parent.category_id = ANY(a.visited_ids)
)
SELECT
    category_id,
    category_name,
    hops
FROM ancestors
WHERE hops > 0
ORDER BY hops DESC;
```

Result:

| category_id | category_name | hops |
|---:|---|---:|
| 1 | Store | 4 |
| 2 | Electronics | 3 |
| 4 | Computers | 2 |
| 6 | Laptops | 1 |

`hops` is the number of edges **walking up from node 12**. The direct parent has `hops = 1`; the farthest root has `hops = 4`. The anchor query has `hops = 0` for node 12 itself; `WHERE hops > 0` excludes it so the result contains only **ancestors**.

`ORDER BY hops DESC` puts the root first, matching breadcrumb display order. If you want the closest parent first, use `ORDER BY hops ASC`.

### 6.2. Building a Breadcrumb with STRING_AGG

Keep the `ancestors` CTE above, but **do not exclude the `hops = 0` row**, because a breadcrumb usually includes the current node as well:

```sql
WITH RECURSIVE ancestors AS (
    SELECT
        category_id, parent_id, category_name,
        0 AS hops,
        ARRAY[category_id] AS visited_ids
    FROM categories
    WHERE category_id = 12

    UNION ALL

    SELECT
        p.category_id, p.parent_id, p.category_name,
        a.hops + 1,
        ARRAY_APPEND(a.visited_ids, p.category_id)
    FROM ancestors AS a
    JOIN categories AS p ON p.category_id = a.parent_id
    WHERE NOT p.category_id = ANY(a.visited_ids)
)
SELECT
    STRING_AGG(category_name, ' / ' ORDER BY hops DESC) AS breadcrumb
FROM ancestors;
```

Result:

```text
Store / Electronics / Computers / Laptops / Gaming Laptops
```

**Why must we sort right inside `STRING_AGG`?** The recursive query starts at node 12 and walks up to the root; if you concatenate strings in arbitrary row order, you could end up with a **child → parent** string, opposite to standard breadcrumbs. `STRING_AGG(... ORDER BY hops DESC)` enforces explicit ordering when assembling the string.

### 6.3. Direct Parent vs. All Ancestors

If you only need the direct parent, **no recursive CTE is needed**:

```sql
SELECT p.category_id, p.category_name
FROM categories AS child
JOIN categories AS p
    ON p.category_id = child.parent_id
WHERE child.category_id = 12;
-- 6 | Laptops
```

A recursive CTE is truly useful when you need "fetch **all** ancestors" or "build the full path" because the number of levels is unknown beforehand.

## 7. Root Paths vs. Relative Paths

For the same node, you can construct different forms of paths:

| Node | Absolute path from root | Relative path starting at Electronics |
|---|---|---|
| `Computers [4]` | `1 / 2 / 4` | `2 / 4` |
| `Laptops [6]` | `1 / 2 / 4 / 6` | `2 / 4 / 6` |
| `Gaming Laptops [12]` | `1 / 2 / 4 / 6 / 12` | `2 / 4 / 6 / 12` |

If the CTE starts from `category_id = 1`, `path_ids` is the **full-tree root path**. If it starts from `category_id = 2`, `path_ids` only describes the path **within the subtree**, unless you separately fetch the path from the root to 2 and prepend it.

**Example:** the CTE in section 5 anchors at 2, so node 12's path is `{2,4,6,12}`, not `{1,2,4,6,12}`. This is **not wrong**; it represents a different scope. When persisting paths or returning them from an API, document clearly whether paths are **absolute** or **relative**.

### 7.1. Getting the Root-Based Path for a Single Node

One approach is traversing the whole tree and filtering the target node outside:

```sql
WITH RECURSIVE tree AS (
    SELECT
        category_id, parent_id, category_name,
        ARRAY[category_id] AS path_ids,
        ARRAY[category_name]::TEXT[] AS path_names
    FROM categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT
        c.category_id, c.parent_id, c.category_name,
        ARRAY_APPEND(t.path_ids, c.category_id),
        ARRAY_APPEND(t.path_names, c.category_name)
    FROM categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id
    WHERE NOT c.category_id = ANY(t.path_ids)
)
SELECT
    path_ids,
    ARRAY_TO_STRING(path_names, ' / ') AS full_path
FROM tree
WHERE category_id = 12;
```

Result: `{1,2,4,6,12}` and the corresponding name path.

However, if the tree is very large and you only need one breadcrumb, **walking upward from the target node as in section 6** avoids scanning unrelated branches. The better choice depends on indexes, data size, and access patterns.

## 8. Sorting a Tree by Sibling Order

Smaller IDs should not always appear first. For example, administrators might set `sort_order` to customize category menu ordering.

In the sample dataset, the children of `Electronics [2]` are:

| category_id | category_name | sort_order |
|---:|---|---:|
| 4 | Computers | 10 |
| 5 | Phones | 20 |
| 13 | Accessories | 30 |

To order **across the entire path of sort keys**, accumulate a *sort path* at each level. PostgreSQL can use an array of normalized key strings:

```sql
WITH RECURSIVE sorted_tree AS (
    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        ARRAY[
            LPAD(c.sort_order::TEXT, 6, '0')
            || ':'
            || LPAD(c.category_id::TEXT, 8, '0')
        ] AS sort_path
    FROM categories AS c
    WHERE c.parent_id IS NULL

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        ARRAY_APPEND(
            t.sort_path,
            LPAD(c.sort_order::TEXT, 6, '0')
            || ':'
            || LPAD(c.category_id::TEXT, 8, '0')
        )
    FROM categories AS c
    JOIN sorted_tree AS t ON c.parent_id = t.category_id
)
SELECT category_id, category_name, sort_path
FROM sorted_tree
ORDER BY sort_path;
```

Explanation:

- `LPAD(sort_order::TEXT, 6, '0')` creates a fixed-width ordering segment, such as `000010`, `000020`.
- Appending `category_id` provides a **tie-breaker key** if two siblings share the same `sort_order`.
- Each level appends one element to the `sort_path` array.
- `ORDER BY sort_path` sorts by the positions of **all ancestors**, keeping each branch together.

In the example, `sort_order` is constrained to be non-negative. Fixed-width `LPAD` assumes values do not exceed the chosen digit count; in production, enforce bounds or use a large enough sort-key representation to avoid truncation. This is **an illustrative technique**, not a mandate that every system store string sort paths.

### 8.1. SEARCH DEPTH FIRST and BREADTH FIRST in PostgreSQL

PostgreSQL 14 and above support the `SEARCH` clause in recursive queries to generate a traversal-order column:

```sql
WITH RECURSIVE tree(category_id, parent_id, category_name, depth) AS (
    SELECT category_id, parent_id, category_name, 0
    FROM categories
    WHERE parent_id IS NULL

    UNION ALL

    SELECT c.category_id, c.parent_id, c.category_name, t.depth + 1
    FROM categories AS c
    JOIN tree AS t ON c.parent_id = t.category_id
)
SEARCH DEPTH FIRST BY category_id SET traversal_order
SELECT category_id, category_name, depth
FROM tree
ORDER BY traversal_order;
```

`SEARCH DEPTH FIRST` creates a **branch-by-branch depth-first** ordering key; swap in `SEARCH BREADTH FIRST` if you want nodes presented **level by level**. `SEARCH` provides the `traversal_order` column for **sorting results**; do not infer that the database necessarily executes internally using that exact traversal strategy.

If your DBMS does not support `SEARCH`, build `path_ids` for branch sorting or sort with `ORDER BY depth, ...` for level-by-level display. Either way, deterministic output requires a final **`ORDER BY`** with appropriate tie-breaking keys.

## 9. Finding the Lowest Common Ancestor of Two Nodes

Applications sometimes need the **lowest common ancestor** (LCA), such as finding the nearest shared category group for two items.

For `Gaming Laptops [12]` and `Chargers [14]`:

```text
12 → 6 → 4 → 2 → 1
14 → 13 → 2 → 1
```

Their common ancestors are **2 and 1**; the **lowest** common ancestor is **2 — Electronics**.

You can generate both upward chains and find the shared node:

```sql
WITH RECURSIVE
up_a AS (
    SELECT category_id, parent_id, 0 AS hops
    FROM categories
    WHERE category_id = 12

    UNION ALL

    SELECT p.category_id, p.parent_id, a.hops + 1
    FROM up_a AS a
    JOIN categories AS p ON p.category_id = a.parent_id
),
up_b AS (
    SELECT category_id, parent_id, 0 AS hops
    FROM categories
    WHERE category_id = 14

    UNION ALL

    SELECT p.category_id, p.parent_id, b.hops + 1
    FROM up_b AS b
    JOIN categories AS p ON p.category_id = b.parent_id
)
SELECT c.category_id, c.category_name
FROM up_a AS a
JOIN up_b AS b USING (category_id)
JOIN categories AS c USING (category_id)
ORDER BY a.hops ASC
LIMIT 1;
```

Result: **2 — Electronics**. Because the tree has **one parent per node** and no cycles, the ancestors of node 12 form a single linear chain. Among common ancestors, the node with the **smallest** `a.hops` from 12 is the deepest common ancestor.

**Note:** this example assumes a valid tree. In a multi-parent graph, multiple paths and multiple LCA candidates can exist, requiring a different definition of "lowest". If you must support general graphs, use an appropriate model and algorithm.

## 10. Aggregating Metrics Across an Entire Subtree

A common management question: **"What is the total revenue of the Electronics group, including all subcategories?"** When figures are attached to leaf nodes or individual categories, we need to fetch **the whole subtree** and aggregate.

### 10.1. Creating Direct Revenue Data per Category

In the practice database, create an illustrative table:

```sql
CREATE TABLE category_sales (
    category_id INTEGER PRIMARY KEY REFERENCES categories(category_id),
    direct_revenue NUMERIC(12, 2) NOT NULL CHECK (direct_revenue >= 0)
);

INSERT INTO category_sales (category_id, direct_revenue)
VALUES
    (7,   50000.00),
    (8,  120000.00),
    (9,   60000.00),
    (10,  80000.00),
    (11, 100000.00),
    (12, 200000.00),
    (14,  30000.00),
    (16,  70000.00),
    (17,  90000.00);
```

`direct_revenue` is revenue **recorded directly on that category**. This table has **at most one row per `category_id`**, preventing revenue multiplication when joined with categories. Categories without a `category_sales` row are treated as having 0 direct revenue **by convention in this exercise**.

### 10.2. Total Revenue in the Electronics Branch

```sql
WITH RECURSIVE subtree AS (
    SELECT
        category_id,
        parent_id,
        ARRAY[category_id] AS visited_ids
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        ARRAY_APPEND(s.visited_ids, c.category_id)
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
    WHERE NOT c.category_id = ANY(s.visited_ids)
)
SELECT
    COALESCE(SUM(cs.direct_revenue), 0) AS electronics_revenue
FROM subtree AS s
LEFT JOIN category_sales AS cs
    ON cs.category_id = s.category_id;
```

Result: **460,000**.

Categories contributing directly to the Electronics branch:

| Category | ID | Revenue |
|---|---:|---:|
| Gaming Laptops | 12 | 200,000 |
| Components | 7 | 50,000 |
| Android | 10 | 80,000 |
| iOS | 11 | 100,000 |
| Chargers | 14 | 30,000 |
| **Total** | | **460,000** |

The key is that `subtree` returns **each category in the branch exactly once** on valid tree data. `category_sales` also has `category_id` as its primary key, so the join never duplicates revenue.

**Do not re-sum totals that already include children** if the source data stores pre-aggregated rollups on parent nodes. Here `direct_revenue` is a direct figure, not a pre-summed "whole-branch revenue". When computing hierarchical metrics, distinguish **node-direct figures** from **subtree rollup figures** to avoid double counting.

### 10.3. Total Descendants and Leaf Count

On the Electronics branch, count both descendants and leaves in one set:

```sql
WITH RECURSIVE subtree AS (
    SELECT category_id, parent_id, 0 AS depth
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT c.category_id, c.parent_id, s.depth + 1
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
)
SELECT
    COUNT(*) FILTER (WHERE depth > 0) AS descendants_count,
    COUNT(*) FILTER (
        WHERE NOT EXISTS (
            SELECT 1
            FROM categories AS child
            WHERE child.parent_id = subtree.category_id
        )
    ) AS leaf_count
FROM subtree;
```

Expected result: **9 descendants and 5 leaf nodes**. However, some DBMSs restrict `FILTER` or subqueries inside aggregate expressions. For easier cross-dialect porting and clearer logic, you can isolate the leaf flag in a second CTE:

```sql
WITH RECURSIVE subtree AS (
    SELECT category_id, parent_id, 0 AS depth
    FROM categories WHERE category_id = 2
    UNION ALL
    SELECT c.category_id, c.parent_id, s.depth + 1
    FROM categories c
    JOIN subtree s ON c.parent_id = s.category_id
),
marked AS (
    SELECT
        s.category_id,
        s.depth,
        CASE WHEN EXISTS (
            SELECT 1 FROM categories AS child
            WHERE child.parent_id = s.category_id
        ) THEN 0 ELSE 1 END AS is_leaf
    FROM subtree AS s
)
SELECT
    SUM(CASE WHEN depth > 0 THEN 1 ELSE 0 END) AS descendants_count,
    SUM(is_leaf) AS leaf_count
FROM marked;
```

Result: **descendants_count = 9**, **leaf_count = 5**. For any recursive query on data that might contain cycles, add revisit-prevention conditions as shown earlier.

## 11. Detecting and Preventing Cycles

A recursive CTE assumes data links form a terminating structure. In practice, however, a buggy parent update can create a **loop**:

```text
A.parent = B
B.parent = C
C.parent = A
```

If you keep following parent–child links without detecting loops, a recursive step will regenerate already-seen nodes. For queries accumulating `depth` or `path`, even changing `UNION ALL` to `UNION` is **insufficient** to break the cycle, because each revisit to the same ID carries a new `depth` or `path`.

### 11.1. Blocking Loops with a List of Visited IDs

In earlier PostgreSQL examples, we used:

```sql
WHERE NOT c.category_id = ANY(t.path_ids)
```

Meaning: only step to category `c` if its ID is **not yet** in the current path. This prevents a branch from repeating an earlier node, keeping the query from looping infinitely around that cycle.

This is a **per-path** check, not a path-independent "globally visited" set. In a **multi-parent graph**, the same node can appear via multiple distinct paths, and you must decide whether to deduplicate by node or keep distinct paths. Our lesson's model has **a single `parent_id` per category**, so in a valid tree each node has only one path from the root.

### 11.2. PostgreSQL 14+ CYCLE Clause

PostgreSQL 14 and later provide the `CYCLE` clause to ask the DBMS to generate a cycle-detection flag and path column:

```sql
WITH RECURSIVE walk(category_id, parent_id, category_name, depth) AS (
    SELECT category_id, parent_id, category_name, 0
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT c.category_id, c.parent_id, c.category_name, w.depth + 1
    FROM categories AS c
    JOIN walk AS w ON c.parent_id = w.category_id
)
CYCLE category_id SET is_cycle USING cycle_path
SELECT category_id, category_name, depth, is_cycle
FROM walk
ORDER BY depth, category_id;
```

`CYCLE` flags rows that create a cycle and stops expanding the looping path according to PostgreSQL's rules. On valid sample data, `is_cycle` is `FALSE` everywhere.

If you need full control over ordering and path storage on older PostgreSQL versions, carry `path_ids` inside the CTE as shown earlier. Do not copy PostgreSQL's `CYCLE` syntax verbatim to other engines without checking version and feature support.

### 11.3. Not Reaching a Node from the Root Does Not Mean It Does Not Exist

A query like:

```sql
WITH RECURSIVE tree AS (
    SELECT category_id, parent_id
    FROM categories
    WHERE parent_id IS NULL
    UNION ALL
    SELECT c.category_id, c.parent_id
    FROM categories c
    JOIN tree t ON c.parent_id = t.category_id
)
SELECT * FROM tree;
```

only traverses nodes **reachable from roots**. If the data contains a **disconnected cycle with no root node**, none of the nodes in that cycle will be found by the query above. If the system allows multiple independent trees, explicitly define the root list and business rules rather than assuming a single tree.

A foreign key constraint prevents `parent_id` from pointing to nonexistent rows when enabled and enforced, yet does not guarantee **freedom from multi-node cycles**. If the data must always remain a valid tree or forest, the application or database must validate **parent changes**.

### 11.4. Checking Whether a Reparenting Operation Creates a Cycle

Suppose you plan to move `Electronics [2]` under `Gaming Laptops [12]`. This is **invalid** because node 12 already sits inside node 2's subtree: the move would create the loop `2 → ... → 12 → 2`.

Before updating the data, you can query:

```sql
WITH RECURSIVE subtree AS (
    SELECT category_id, parent_id
    FROM categories
    WHERE category_id = 2
    UNION ALL
    SELECT c.category_id, c.parent_id
    FROM categories c
    JOIN subtree s ON c.parent_id = s.category_id
)
SELECT NOT EXISTS (
    SELECT 1
    FROM subtree
    WHERE category_id = 12
) AS safe_to_move;
```

Result: **`FALSE`**, because 12 is in 2's subtree.

This is only a **logical check step**. When concurrent transactions modify parent–child links, checking first and running `UPDATE` afterward can hit race conditions if data changes in between. Reliably preventing cycles in production requires transactions, locking, or constraint mechanisms ensuring check and write occur atomically/consistently.

## 12. Performance of Hierarchical Queries

For small trees of a few dozen nodes, recursive CTEs usually run effortlessly. For trees with millions of nodes or UIs that frequently expand branches, inspect indexes, traversal scope, and metric organization.

### 12.1. Index on parent_id

The downward traversal condition is usually:

```sql
ON c.parent_id = t.category_id
```

An index on `parent_id` helps the DBMS locate each node's children:

```sql
CREATE INDEX idx_categories_parent
ON categories (parent_id);
```

For menus sorting children in a custom order, consider a composite index:

```sql
CREATE INDEX idx_categories_parent_sort
ON categories (parent_id, sort_order, category_id);
```

Both indexes above are options; you do not necessarily need both in every system because a composite index can also serve some queries filtering only on `parent_id`. Indexes carry write and storage costs; decide using real execution plans and data.

When walking **upward to ancestors**, `parent.category_id = current.parent_id` can typically use the primary key or unique index on `category_id`.

### 12.2. Traverse Only the Needed Branch

If you only want descendants of category 2, place:

```sql
WHERE category_id = 2
```

in the **anchor member**, rather than traversing from all roots and filtering `WHERE category_id = 2` at the end. In a root-anchored query, filtering at the end keeps only node 2 itself, **not its descendants**, if your goal was the subtree.

If the UI only needs two levels, bound `relative_depth` inside the recursive member. If you only need a breadcrumb, walking upward from the target node avoids scanning unrelated branches.

### 12.3. Avoid Heavy Path Concatenation When Unnecessary

Not every descendant query needs `path_names`, `path_ids`, and display strings. If you only need a list of IDs to filter products, a CTE with `category_id`, `parent_id`, and an appropriate cycle guard suffices. When breadcrumbs are needed, construct display paths at the layer that needs them rather than duplicating long strings permanently on every record.

On very deep trees, accumulating path arrays or strings at each step adds overhead. When cycle detection is needed, balance safety and performance based on data guarantees and DBMS features.

### 12.4. Checking the Execution Plan

On PostgreSQL:

```sql
EXPLAIN
WITH RECURSIVE subtree AS (
    SELECT category_id, parent_id
    FROM categories
    WHERE category_id = 2
    UNION ALL
    SELECT c.category_id, c.parent_id
    FROM categories AS c
    JOIN subtree AS s
        ON c.parent_id = s.category_id
)
SELECT COUNT(*)
FROM subtree;
```

`EXPLAIN` shows how the DBMS plans to execute the query. `EXPLAIN ANALYZE` actually executes and measures it; use with caution on data-modifying statements. For recursive queries, cost depends on branch node count, depth, fan-out (children per node), indexes, and stopping conditions.

### 12.5. Depth Limits Do Not Replace Data Integrity

Some DBMSs enforce default recursion iteration limits. For example, SQL Server defaults to 100 levels under `MAXRECURSION` unless specified, while MySQL caps iterations via `cte_max_recursion_depth`. Exceeding the limit raises an error.

Raising the cap may be appropriate for legitimately deep trees, but **never raise it indefinitely to mask a cycle**. Find the root cause of bad data and apply proper path/cycle controls.

## 13. Alternative Models: Materialized Path and Closure Table

The adjacency list is not the only way to model hierarchical data.

| Model | Idea | Advantages | Things to watch |
|---|---|---|---|
| **Adjacency list** | Each node stores `parent_id` | Simple; direct reparenting is straightforward | Requires recursion for all ancestors/descendants |
| **Materialized path** | Stores path from root to node, e.g. `/1/2/4/6/12/` | Branch lookups by path can be convenient | Reparenting may require updating paths of all descendants |
| **Closure table** | Stores `(ancestor_id, descendant_id, distance)` pairs | Ancestor/descendant queries are simple JOINs | Many auxiliary rows; inserts/moves must update closure rows |
| **Nested sets** | Stores `left_bound/right_bound` intervals in traversal order | Some subtree queries become range predicates | Structural edits may require renumbering many rows |

For small to medium applications, starting with an adjacency list is usually easiest to maintain. If full-tree queries run constantly and the structure changes rarely, storing paths or a closure table as derived data can be worth considering.

### 13.1. Be Careful with Path Prefix Matching

If storing an ID string like `/1/2/`, a descendant query using:

```sql
WHERE path_text LIKE '/1/2/%'
```

is only reliable when each ID is **cleanly separated by delimiters**. Storing `1/2` without full boundary delimiters can confuse `2` with `20`. Also account for escaping, special characters, and length limits.

PostgreSQL offers the `ltree` extension specialized for hierarchical paths, but it is an **add-on feature** with its own syntax, operators, and indexes; do not assume it is available in every database or DBMS. This lesson focuses on standard parent–child tables and recursive CTEs to teach general principles.

### 13.2. Closure Table: Ancestor–Descendant Pairs with Distance

A closure table can have the schema:

```sql
CREATE TABLE category_closure (
    ancestor_id INTEGER NOT NULL REFERENCES categories(category_id),
    descendant_id INTEGER NOT NULL REFERENCES categories(category_id),
    distance INTEGER NOT NULL CHECK (distance >= 0),
    PRIMARY KEY (ancestor_id, descendant_id)
);
```

By common convention, every node has a self-row with `distance = 0`. Example:

| ancestor_id | descendant_id | distance |
|---:|---:|---:|
| 2 | 2 | 0 |
| 2 | 4 | 1 |
| 2 | 6 | 2 |
| 2 | 12 | 3 |
| 1 | 12 | 4 |

When the closure table is properly maintained, querying all descendants of 2 is concise:

```sql
SELECT c.category_id, c.category_name, cc.distance
FROM category_closure AS cc
JOIN categories AS c ON c.category_id = cc.descendant_id
WHERE cc.ancestor_id = 2
  AND cc.distance > 0
ORDER BY cc.distance, c.category_id;
```

The downside is maintaining the closure table whenever a node is inserted, deleted, or moved. Building and maintaining closure tables is beyond our main scope; it is introduced here to show that **paths and ancestor–descendant links can either be computed at query time or stored as derived data**.

## 14. SQL Dialect Differences

Not every DBMS uses the exact same `WITH RECURSIVE` syntax, arrays, or path functions.

| DBMS | Common recursive declaration | Path construction | Notes |
|---|---|---|---|
| **PostgreSQL** | `WITH RECURSIVE` | `ARRAY`, `ARRAY_APPEND`, `ARRAY_TO_STRING`, string concatenation | Offers `SEARCH`/`CYCLE` in supported versions |
| **MySQL 8.0+** | `WITH RECURSIVE` | `CONCAT`, `CAST` to wide string type; JSON also usable | Has default iteration cap; CTE column types inferred from anchor |
| **SQL Server** | `WITH` (auto-detected recursive CTE) | `CAST`/`CONVERT` to `VARCHAR(MAX)` or `NVARCHAR(MAX)`, string concatenation | `MAXRECURSION`; anchor and recursive column types must match |
| **SQLite** | `WITH RECURSIVE` | `||` concatenation, `printf` formatting, usually string paths | No PostgreSQL-style SQL arrays; guard loops manually |
| **Oracle Database** | Recursive subquery factoring via `WITH`; or `CONNECT BY` | `SYS_CONNECT_BY_PATH`, `LISTAGG`, string concatenation | Has `START WITH ... CONNECT BY PRIOR` and Oracle-specific `CYCLE` rules |

### 14.1. MySQL 8.0+: Recursive CTE Concatenating Name Paths

Example fetching the subtree from node 2:

```sql
-- MySQL 8.0+
WITH RECURSIVE subtree AS (
    SELECT
        category_id,
        parent_id,
        category_name,
        0 AS depth,
        CAST(category_name AS CHAR(1000)) AS path_text
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        s.depth + 1,
        CONCAT(s.path_text, ' / ', c.category_name)
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
)
SELECT category_id, depth, path_text
FROM subtree
ORDER BY depth, category_id;
```

**Why `CAST(... AS CHAR(1000))` in the anchor?** In MySQL, recursive CTE output column types and lengths are inferred from the **anchor**. If the anchor only contains the short string "Electronics", concatenating additional names can exceed the inferred length and cause errors or truncation depending on SQL mode. Casting to a sufficiently large width gives the CTE an adequate path column.

This example assumes acyclic data. When handling untrusted data, add visited-ID tracking—such as JSON or a clearly delimited ID string—and enforce recursion limits. Never rely solely on an outer `LIMIT` as a substitute for cycle checking.

### 14.2. SQL Server: Recursive CTE Without the RECURSIVE Keyword

Example returning ID and depth:

```sql
-- SQL Server
;WITH subtree AS (
    SELECT category_id, parent_id, 0 AS depth
    FROM dbo.categories
    WHERE category_id = 2

    UNION ALL

    SELECT c.category_id, c.parent_id, s.depth + 1
    FROM dbo.categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
)
SELECT category_id, depth
FROM subtree
ORDER BY depth, category_id
OPTION (MAXRECURSION 1000);
```

Differences:

- SQL Server uses `WITH` for recursive CTEs; do not add the `RECURSIVE` keyword in standard T-SQL syntax.
- The `;` before `WITH` terminates any preceding statement in the same batch if needed.
- `OPTION (MAXRECURSION 1000)` sets the query's recursion limit; the default is commonly 100 if unspecified. `MAXRECURSION 0` disables this cap, which is **unsafe on cyclic data**.
- Corresponding columns in the anchor and recursive member require strict type compatibility. When accumulating string paths, you usually must cast the anchor to `NVARCHAR(MAX)`/`VARCHAR(MAX)`; otherwise, longer concatenated values can fail type matching.

To query **ancestors**, simply change the join condition from `c.parent_id = s.category_id` to `parent.category_id = s.parent_id` and start from the target node ID.

### 14.3. SQLite: WITH RECURSIVE and String Concatenation

SQLite has no SQL array type like PostgreSQL's `INTEGER[]`, so it can use a path string:

```sql
-- SQLite
WITH RECURSIVE subtree AS (
    SELECT
        category_id,
        parent_id,
        category_name,
        0 AS depth,
        '/' || category_id || '/' AS path_ids
    FROM categories
    WHERE category_id = 2

    UNION ALL

    SELECT
        c.category_id,
        c.parent_id,
        c.category_name,
        s.depth + 1,
        s.path_ids || c.category_id || '/'
    FROM categories AS c
    JOIN subtree AS s ON c.parent_id = s.category_id
    WHERE instr(s.path_ids, '/' || c.category_id || '/') = 0
)
SELECT category_id, depth, path_ids
FROM subtree
ORDER BY depth, category_id;
```

The string `/2/4/6/12/` places delimiters on both sides of every ID. The check `instr(s.path_ids, '/' || c.category_id || '/') = 0` verifies the child ID **has not appeared as a whole token** in the path; searching for bare `'2'` could confuse ID 2 with ID 12 or 20.

This is illustrated on positive integer IDs like our sample table. For complex identifiers or very deep trees, evaluate appropriate path mechanisms and performance. `ORDER BY depth, category_id` here sorts by **level**, not depth-first branch order.

### 14.4. Oracle: START WITH ... CONNECT BY PRIOR

Oracle Database provides traditional hierarchical syntax:

```sql
-- Oracle Database
SELECT
    category_id,
    parent_id,
    category_name,
    LEVEL - 1 AS depth,
    SYS_CONNECT_BY_PATH(category_name, ' / ') AS path_text
FROM categories
START WITH category_id = 2
CONNECT BY PRIOR category_id = parent_id
ORDER SIBLINGS BY category_id;
```

Meaning:

- `START WITH category_id = 2`: starting node (analogous to the anchor).
- `CONNECT BY PRIOR category_id = parent_id`: steps from the current parent to its child nodes.
- `LEVEL`: Oracle hierarchical level; the starting node has `LEVEL = 1`, so `LEVEL - 1` matches zero-based depth.
- `SYS_CONNECT_BY_PATH` builds the path string from the starting node to the current node; note the leading ` / ` delimiter in this example.
- `ORDER SIBLINGS BY` orders nodes under the same parent while preserving branch structure.

To walk upward to ancestors, flip `CONNECT BY PRIOR` accordingly: from the current node, use `parent_id` to find the node whose `category_id` matches that parent. Oracle also supports recursive subquery factoring with `WITH` and its own `SEARCH`/`CYCLE` clauses. Do not apply PostgreSQL array syntax directly in Oracle.

### 14.5. Same Idea, Different Syntax and Limits

When porting a recursive query to another DBMS, check:

1. **How recursive CTEs are declared**: `WITH RECURSIVE` vs. `WITH`.
2. **Path column data type**: array, string, JSON, or dedicated path type.
3. **String concatenation**: `||`, `CONCAT`, `+` operator, or specific functions.
4. **Maximum length** of strings/paths and type-inference rules from the anchor.
5. **Recursion depth limits**, `SEARCH`/`CYCLE` syntax, or loop-prevention workarounds.
6. **`ORDER BY` support and traversal ordering**: recursive execution order is not display order.

Never assume changing `WITH RECURSIVE` to `WITH` is enough to port a complex query to another DBMS.

## 15. Common Mistakes

### Mistake 1 — Using a Single-Level JOIN and Thinking You Got All Descendants

`WHERE parent_id = 2` only fetches **direct children** `4, 5, 13`; it misses Gaming Laptops or Chargers at deeper levels. To fetch all levels, use a recursive CTE or an appropriate path-storing model.

### Mistake 2 — Joining in the Wrong Direction When Going Up or Down

Downward: `child.parent_id = current.category_id`. Upward: `parent.category_id = current.parent_id`. Swapping directions produces the wrong ancestor/descendant set.

### Mistake 3 — Not Clarifying Whether the Starting Node Is Included

A CTE anchored at `category_id = 2` normally returns node 2 itself with `depth = 0`. If the requirement is **descendants only**, exclude `depth = 0`. If the requirement is **the subtree**, keep the subtree root.

### Mistake 4 — Using Names Instead of IDs to Identify Nodes

Names can collide or change. Use `category_id` as the key and for cycle checks, reserving names for path display.

### Mistake 5 — Thinking UNION Always Stops Loops

If each recursive step increments `depth` or appends to `path`, revisiting the same ID produces **distinct rows across the full column list**, so `UNION` is not guaranteed to stop. Check visited nodes explicitly or use `CYCLE`/data constraints.

### Mistake 6 — Relying on Arbitrary Output Order of a Recursive CTE

Without a final `ORDER BY`, output order is not guaranteed. `ORDER BY depth` gives level order; `ORDER BY path_ids` gives branch order in PostgreSQL when using ID path arrays.

### Mistake 7 — Confusing Depth from Root with Steps from an Arbitrary Node

Node 12 has depth **4** from root 1, yet is **3** edges below node 2. `depth` depends on the query's **anchor**; when returning via an API, document the reference node clearly.

### Mistake 8 — Concatenating IDs Without Delimiters

Searching for ID 2 inside `'1/12/...'` by matching `'2'` causes false positives. Use integer arrays or delimiter-bounded strings such as `/1/2/4/` so `2` is never confused with `12` or `20`.

### Mistake 9 — Checking Only `parent_id <> category_id` and Assuming No Cycles Can Exist

That condition prevents **self-loops**, not longer loops. Validate moves on reparenting, especially under concurrent transactions.

### Mistake 10 — Assuming a Root-Anchored Query Checks All Bad Rows

Disconnected cycles or broken branches unreachable from any root **will not appear** in a root-anchored query. Data-quality audits must cover the entire table, not just reachable nodes.

### Mistake 11 — Double-Counting Pre-Aggregated Parent Metrics

If a parent's `total_revenue` column already includes its children's revenue, running `SUM` over all nodes in the subtree **double-counts**. Know which columns hold **direct** values and which hold **rolled-up** values.

### Mistake 12 — Overlooking the Impact of Reparenting

Moving a node to a different parent changes the paths, depths, and ancestors of **all its descendants**. If the system persists a materialized path or closure table, update all derived data consistently.

### Mistake 13 — Using LIMIT to "Fix" an Infinite Recursive Query

An outer `LIMIT` is not a full safety guard; the DBMS may still process many rows for sorting or aggregation. Never treat a query returning a few rows as proof that the data is cycle-free.

### Mistake 14 — Copying PostgreSQL ARRAY Paths Directly to SQL Server or SQLite

PostgreSQL's `INTEGER[]` and `ARRAY_APPEND` have no verbatim syntax equivalent in every DBMS. Use strings, JSON, or another representation, paying attention to size, escaping, and performance.

## 16. Practice Exercises

Use the 17-node `categories` table from section 2. Predict the results before running the queries.

### Exercise 1 — Direct Children and Descendants

Write two queries:

1. Direct children of `Electronics [2]`.
2. All descendants of `Electronics [2]`, excluding 2.

**Answer:** direct children are **4, 5, 13**; descendants are **4, 5, 6, 7, 10, 11, 12, 13, 14** (9 nodes; display order depends on `ORDER BY`).

### Exercise 2 — Building the Path for Gaming Laptops

Use a CTE starting at root 1 and accumulate `path_ids` and `path_names` to retrieve node 12.

**Answer:** `path_ids = {1,2,4,6,12}`, name path **Store / Electronics / Computers / Laptops / Gaming Laptops**, depth from root is **4**.

### Exercise 3 — Querying Ancestors

Write a CTE walking upward from node 12, returning ancestors **root-first** along with `hops`.

**Answer:** `1` (hops 4), `2` (3), `4` (2), `6` (1). Including node 12 itself gives it `hops = 0`.

### Exercise 4 — Finding the Path from Chargers to Root

Use a CTE walking upward from `Chargers [14]`, then `STRING_AGG(category_name, ' / ' ORDER BY hops DESC)` to build the breadcrumb.

**Answer:** **Store / Electronics / Accessories / Chargers**. The ID path from root is **`1 / 2 / 13 / 14`**.

### Exercise 5 — Limiting to Two Levels

From node 2, retrieve only the subtree with `relative_depth <= 2` using a condition inside the recursive part.

**Answer:** 9 nodes: `2` (0), `4, 5, 13` (1), and `6, 7, 10, 11, 14` (2). `Gaming Laptops [12]` at level 3 relative to node 2 is excluded.

### Exercise 6 — Leaf Nodes of the Whole Tree

Write:

```sql
SELECT c.category_id, c.category_name
FROM categories AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM categories AS child
    WHERE child.parent_id = c.category_id
)
ORDER BY c.category_id;
```

**Answer:** leaves are **7, 8, 9, 10, 11, 12, 14, 16, 17**. Why isn't a node named "Laptops" a leaf? Because it still has child node 12.

### Exercise 7 — Counting Descendants of a Branch

Write a CTE traversing from `category_id = 3` (Books) and count rows with `depth > 0`.

**Answer:** the Books branch has descendants **8, 9, 15, 16, 17**, totaling **5** descendants, or **6** nodes if node 3 is included.

### Exercise 8 — Lowest Common Ancestor

Find the lowest common ancestor of:

1. `Gaming Laptops [12]` and `Chargers [14]`.
2. `Gaming Laptops [12]` and `SQL [16]`.

**Answer:** pair 1 has lowest common ancestor **2 — Electronics**; pair 2 has lowest common ancestor **1 — Store**.

### Exercise 9 — Subtree Total Revenue

Using `category_sales` from section 10, compute the total revenue of the **Books [3]** branch.

**Answer:** **340,000**, consisting of Fiction 120,000, Skills 60,000, SQL 70,000, and Java 90,000. Distinguish direct category revenue from pre-rolled-up branch revenue.

### Exercise 10 — Is Moving This Branch Valid?

Someone plans to run:

```sql
-- Do not run the following statement without checking first:
-- UPDATE categories SET parent_id = 12 WHERE category_id = 2;
```

Explain why this change creates a cycle. **Answer:** 12 is already a descendant of 2 along `2 → 4 → 6 → 12`; setting 2's parent to 12 forms the loop `2 → 4 → 6 → 12 → 2`. Before reparenting, verify the new parent **is neither the node itself nor any descendant** of the node being moved.

### Exercise 11 — Porting Syntax to SQL Server

Convert the descendant CTE for node 2 from PostgreSQL to SQL Server using `;WITH subtree AS (...)` and `OPTION (MAXRECURSION 1000)`.

**Guided answer:** keep the anchor `WHERE category_id = 2` and join step `c.parent_id = s.category_id`, but remove the `RECURSIVE` keyword; apply `MAXRECURSION` as appropriate. If a path is needed, pick a sufficiently large string type and cast compatibly in the anchor.

### Exercise 12 — Distinguishing Breadcrumbs from Subtrees

An application has two screens:

- Screen A: the user opens the detail page for **SQL [16]** and only needs the path from the root.
- Screen B: the user opens **Books [3]** and needs all categories beneath it to build a menu.

Where should each CTE anchor, and which direction should it traverse?

**Answer:** Screen A should anchor at **16** and walk **upward to parents** to build the breadcrumb, avoiding unrelated branches. Screen B should anchor at **3** and walk **downward to children** to retrieve the subtree, filtering out `depth = 0` if the menu only displays descendants.

## 17. Quick Reference Table

| Requirement | Anchor | Recursive condition | Output tip |
|---|---|---|---|
| Full tree | `parent_id IS NULL` nodes | `child.parent_id = current.category_id` | ID, depth, full_path |
| Single subtree | Selected node | Walk down to children | Includes anchor node, depth 0 |
| Descendants only | Selected node | Walk down to children | Filter `depth > 0` |
| Direct children only | No recursion needed | `WHERE parent_id = target_id` | Single level |
| Ancestors | Selected node | `parent.category_id = current.parent_id` | Filter `hops > 0` |
| Breadcrumb | Target node | Walk up to parents | Aggregate names by descending hops |
| Leaf nodes | Nodes under consideration | `NOT EXISTS` direct child | Nodes without children |
| Lowest common ancestor | Two target nodes | Walk up from both | Pick closest shared node |
| Subtree metric rollup | Branch root | Walk down + JOIN direct metrics | `SUM` across traversed nodes |
| Cycle-safe traversal | Starting node | Check ID not already in path | `path_ids` or `CYCLE` |
| Ordered branch display | Root / subtree | Accumulate sort path | Final `ORDER BY` |

## Conclusion

**Recursive queries** let you process hierarchical data of unfixed depth in a single SQL statement instead of manually joining tables for every level. In an **adjacency list** model, each node stores `parent_id`; a recursive CTE starts from an **anchor**, then continues **walking down to child nodes** or **walking up to parent nodes** depending on the question:

- Walk **down** to find subtrees and descendants, count nodes, identify leaves, or aggregate branch-wide metrics.
- Walk **up** to find ancestors and assemble breadcrumbs from the root to the current node.
- Accumulate **`path_ids`** to track visited steps, support branch-by-branch ordering, and guard against cycles; use **`path_names`** for user-friendly path display.
- Distinguish **depth from the global root** from **relative depth within a subtree**, and always clarify whether the starting node is included in the result.
- Use **`ORDER BY`** for deterministic output ordering, an **index on `parent_id`** to accelerate child lookups, and cycle-detection mechanisms to protect against corrupted data.

When porting to another DBMS, preserve the **anchor logic, join direction, termination condition, and path semantics**, while adapting `WITH RECURSIVE` syntax, path types, and recursion-limit controls to the target dialect. As long as you keep two questions clear—**"am I walking up or down?"** and **"which IDs have been visited at each step?"**—you can write accurate, readable, and scalable queries for ancestors, descendants, and hierarchical paths.
