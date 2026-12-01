# Testing Empty Trees, Multiple Roots, Orphan Nodes, and Cyclic Data in Recursive SQL

Recursive queries are frequently used to traverse category trees, department hierarchies, folders, nested comments, product structures, or other hierarchical data. When tested against a "clean" tree with one root and a few levels of children, a `WITH RECURSIVE` query may look completely right. Real-world data, however, does not always form a tidy tree: a table can be **empty**, have **multiple roots**, contain **orphan nodes**, or harbor **reference cycles** that cause traversal to loop forever.

This lesson shows how to design test fixtures, determine expected outputs, and write SQL queries to detect each of those edge cases. The focus is not merely making the SQL **run without errors**, but verifying that it **never drops data**, **never miscounts nodes**, **never confuses orphan nodes with cycle members**, and **never relies on recursion limits to mask invalid data**.

The examples run in **PostgreSQL** syntax, using `INTEGER[]` arrays to track paths. The final sections explain how to adapt them to PostgreSQL `CYCLE`, SQL Server, MySQL/MariaDB, SQLite, and Oracle. If you manage many-to-many parent/child links with an edge table, you will need to adjust several core assumptions of the single-parent tree model.

## 1. Before Testing: Define the Tree Structure

The **adjacency list** model stores one node per row and uses `parent_id` to point to its parent node:

```sql
-- Simple shape of a row
node_id    INTEGER
parent_id  INTEGER   -- NULL if root
node_name  TEXT
```

Example of a valid tree:

```text
1  Root
├── 2  Section A
│   └── 4  Item
└── 3  Section B
```

Data:

| node_id | parent_id | node_name |
|---:|---:|---|
| 1 | `NULL` | Root |
| 2 | 1 | Section A |
| 3 | 1 | Section B |
| 4 | 2 | Item |

In this model, each row has only **one `parent_id`**, so each node has at most **one direct parent**. When a system defines a **single, non-empty tree**, a valid structure generally requires:

- **Exactly one root**, meaning one row with `parent_id IS NULL`.
- Every other node has a parent existing within the same tree scope.
- No cycles along parent–child links.
- Every node is reachable from the root when traversing parent → child.

If the domain permits a **forest**, there can be **multiple roots**, each heading a valid component. If the domain permits empty trees, **zero rows** is a valid state; then "must have one root" applies only to **non-empty** trees.

### 1.1. Four Edge Cases to Distinguish

| Case | Data shape | Query risk |
|---|---|---|
| **Empty tree** | No node rows | Confusing zero nodes with an error; `COUNT(*)` over `LEFT JOIN` returns wrong count |
| **Multiple roots** | Multiple rows with `parent_id IS NULL` | Traversing only one root and silently omitting remaining branches |
| **Orphan node** | Non-`NULL` `parent_id` with no matching parent row | Root traversal misses that node and potentially its descendants |
| **Cyclic data** | Following `parent_id` eventually returns to an already-seen node | Recursion fails to stop, hits depth caps, or emits duplicate loops |

In a single-parent tree, a cyclic component normally **cannot connect back to any valid root**. Consequently, a `WITH RECURSIVE` query starting only from roots may **never encounter the cycle**, yet **never see any of the nodes inside that component**. That is why you need both **reachability-from-root** checks and **whole-table cycle** checks.

### 1.2. "Direct Orphan" and "Unreachable" Are Not the Same

Suppose:

```text
20 (parent_id = 99)   -- node 99 does not exist
└── 21 (parent_id = 20)
```

- Node **20** is a **direct orphan**: its parent points to 99, which does not exist.
- Node **21** is not a direct orphan because its parent 20 exists. Still, 21 is **unreachable from the root** because the root cannot reach 20.

Similarly, a node inside a cycle can have a valid existing parent, zero direct orphans, and still be unreachable from the root. A test suite that checks only for missing foreign-key parents will never catch cycles.

## 2. Building an Independent Test Fixture for Each Case

To run multiple test cases without dropping the table between runs, add a `scenario` column naming each case. **The node key is `(scenario, node_id)`**, not `node_id` alone.

The test table intentionally **omits a foreign key from `parent_id` to parent**, allowing broken data cases to be inserted. This is a **test fixture**, not a recommendation to drop parent–child constraints in production tables.

```sql
-- PostgreSQL: create a temporary table for the examples.
CREATE TEMP TABLE demo_tree_nodes (
    scenario TEXT NOT NULL,
    node_id INTEGER NOT NULL,
    parent_id INTEGER,
    node_name TEXT NOT NULL,
    PRIMARY KEY (scenario, node_id)
);

INSERT INTO demo_tree_nodes
    (scenario, node_id, parent_id, node_name)
VALUES
    -- Valid tree: one root, three nodes below the root.
    ('normal', 1, NULL, 'Root'),
    ('normal', 2, 1,    'Section A'),
    ('normal', 3, 1,    'Section B'),
    ('normal', 4, 2,    'Item'),

    -- Forest: two independent roots.
    ('multiple_roots', 1,  NULL, 'Root A'),
    ('multiple_roots', 2,  1,    'Child A'),
    ('multiple_roots', 10, NULL, 'Root B'),
    ('multiple_roots', 11, 10,   'Child B'),

    -- Two nonexistent parents, one descendant of an orphan.
    ('orphan', 1,  NULL, 'Root'),
    ('orphan', 2,  1,    'Valid child'),
    ('orphan', 20, 99,   'Orphan A'),
    ('orphan', 21, 20,   'Child of orphan A'),
    ('orphan', 30, 100,  'Orphan B'),

    -- A three-node cycle; one branch leading into the cycle;
    -- one self-referencing cycle; plus an independent valid tree.
    ('cycle', 1,  NULL, 'Root'),
    ('cycle', 2,  1,    'Reachable child'),
    ('cycle', 10, 11,   'Cycle A'),
    ('cycle', 11, 12,   'Cycle B'),
    ('cycle', 12, 10,   'Cycle C'),
    ('cycle', 13, 10,   'Leads to cycle'),
    ('cycle', 20, 20,   'Self cycle');
```

**The `empty` scenario inserts zero nodes.** It is represented by its scenario name in the summary diagnostic queries below, without adding a dummy row to the tree table.

### 2.1. Expected Results Table

| scenario | Node count | Root count | Direct orphans | Unreachable from root |
|---|---:|---:|---:|---:|
| `empty` | 0 | 0 | 0 | 0 |
| `normal` | 4 | 1 | 0 | 0 |
| `multiple_roots` | 4 | 2 | 0 | 0 |
| `orphan` | 5 | 1 | 2 | 3 |
| `cycle` | 7 | 1 | 0 | 5 |

The "unreachable" rows for `orphan` are **20, 21, 30**. For `cycle`, they are **10, 11, 12, 13, 20**. Node 13 is not part of the three-node cycle itself, yet following its parent chain walks straight into the cycle.

**Table interpretation warning:** `empty` has 0 roots because it has no nodes at all. If the application permits empty trees, this is valid; if the contract requires at least one node, it is a business failure. Tests must distinguish the two policies.

## 3. Basic Recursive Query: Traversing All Roots

To traverse **parent → child**, use two parts:

- **Anchor**: selects all rows with `parent_id IS NULL`.
- **Recursive member**: selects child nodes whose `parent_id` equals `node_id` of an already-traversed row.

PostgreSQL query:

```sql
WITH RECURSIVE walk AS (
    SELECT
        n.scenario,
        n.node_id,
        n.parent_id,
        n.node_name,
        0 AS depth,
        ARRAY[n.node_id]::INTEGER[] AS path
    FROM demo_tree_nodes AS n
    WHERE n.scenario = 'normal'
      AND n.parent_id IS NULL

    UNION ALL

    SELECT
        child.scenario,
        child.node_id,
        child.parent_id,
        child.node_name,
        parent.depth + 1,
        parent.path || child.node_id
    FROM walk AS parent
    JOIN demo_tree_nodes AS child
      ON child.scenario = parent.scenario
     AND child.parent_id = parent.node_id
    WHERE NOT (child.node_id = ANY(parent.path))
)
SELECT node_id, parent_id, node_name, depth, path
FROM walk
ORDER BY path;
```

Result on `normal`:

| node_id | parent_id | depth | path |
|---:|---:|---:|---|
| 1 | `NULL` | 0 | `{1}` |
| 2 | 1 | 1 | `{1,2}` |
| 4 | 2 | 2 | `{1,2,4}` |
| 3 | 1 | 1 | `{1,3}` |

`path` records visited IDs along the active branch. `NOT (child.node_id = ANY(parent.path))` blocks adding a node if it is **already on that path**, preventing infinite loops when data/links contain cycles.

### 3.1. Why Include `scenario` in the `JOIN`?

Because IDs 1 and 2 appear in multiple scenarios. If you wrote only:

```sql
-- WRONG in a fixture table with multiple scopes sharing node_ids:
JOIN demo_tree_nodes AS child
  ON child.parent_id = parent.node_id
```

then starting from node 1 of `normal` could accidentally pull in node 2 from `orphan` or `cycle`. Writing:

```sql
child.scenario = parent.scenario
AND child.parent_id = parent.node_id
```

ensures the query never "crosses over" between trees. In multi-tenant systems, the same rule applies to `tenant_id`, `organization_id`, or `tree_id`: **the scope key must be part of the `JOIN`**.

### 3.2. Why Use `UNION ALL`?

`UNION ALL` retains rows produced on each recursive iteration and avoids `UNION`'s deduplication pass. In a single-parent tree with a clean anchor, each node has one path from the root, making `UNION ALL` the standard choice.

**`UNION` is not a universal cycle cure.** If the CTE includes `depth` or `path`, revisiting a node produces a row **differing in `depth`/`path`**, so `UNION` sees distinct rows and keeps looping. Use visited checks, `CYCLE`, or proper loop controls instead.

### 3.3. Sorting Does Not Mean Recursive Evaluation Order

`ORDER BY path` at the outer query formats branches readably; it does not guarantee the engine processed physical rows in depth-first order. PostgreSQL offers `SEARCH DEPTH FIRST` in supported versions to generate a sort column, yet **final presentation order still requires `ORDER BY`** on the desired sort key.

## 4. Testing Empty Trees: "No Data" Must Have an Expected Outcome

In the fixture, there are zero rows with `scenario = 'empty'`. Test the traversal query:

```sql
WITH RECURSIVE walk AS (
    SELECT scenario, node_id, parent_id
    FROM demo_tree_nodes
    WHERE scenario = 'empty'
      AND parent_id IS NULL

    UNION ALL

    SELECT c.scenario, c.node_id, c.parent_id
    FROM walk AS p
    JOIN demo_tree_nodes AS c
      ON c.scenario = p.scenario
     AND c.parent_id = p.node_id
)
SELECT node_id
FROM walk;
```

**The expected result is 0 rows**, with no error and zero recursive expansions. With an empty anchor, the recursive member has no starting point.

### 4.1. `COUNT(*)` vs. `COUNT(column)` on Empty Sets

```sql
SELECT COUNT(*) AS node_count
FROM demo_tree_nodes
WHERE scenario = 'empty';
-- 0
```

When you need a single summary row even for zero nodes, this aggregate works. However, be careful when querying through a scenario list with `LEFT JOIN`:

```sql
-- PostgreSQL: one scenario row, no matching nodes.
SELECT
    s.scenario,
    COUNT(*) AS joined_rows,
    COUNT(n.node_id) AS real_nodes
FROM (VALUES ('empty')) AS s(scenario)
LEFT JOIN demo_tree_nodes AS n
  ON n.scenario = s.scenario
GROUP BY s.scenario;
```

Result:

| scenario | joined_rows | real_nodes |
|---|---:|---:|
| empty | 1 | 0 |

Because `LEFT JOIN` preserves the left-side row with `NULL` values for all `n` columns, `COUNT(*)` returns **1**. To count real nodes, use `COUNT(n.node_id)` on a non-nullable right-side primary key column.

Never report an empty tree as having one node just because `LEFT JOIN` produced one row.

### 4.2. Does an Empty Tree Require a Root?

Assertions must follow the contract:

- **Empty trees allowed:** 0 nodes and 0 roots are accepted.
- **Non-empty tree required:** 0 nodes are rejected or handled during initialization.
- **Exactly one root when non-empty:** whenever `node_count > 0`, `root_count = 1`.

Never hardcode `root_count = 1` across every case if the application genuinely allows empty trees; doing so creates false test failures for a normal state.

### 4.3. Should an API Return `[]` or `null`?

If an API returns a list of root nodes, an empty tree is commonly represented as:

```json
{"roots": []}
```

If you need to convey "tree does not exist yet," use a dedicated status field or business error code. SQL returning 0 rows does not dictate whether JSON uses `[]` or `null`—that belongs to the application API contract. Never insert dummy root rows just to avoid empty sets in the database.

## 5. Testing Multiple Roots: Queries Must Not Drop Whole Branches

Fixture `multiple_roots`:

```text
1  Root A           10 Root B
└── 2 Child A       └── 11 Child B
```

Query selecting all roots:

```sql
SELECT node_id, node_name
FROM demo_tree_nodes
WHERE scenario = 'multiple_roots'
  AND parent_id IS NULL
ORDER BY node_id;
-- 1 Root A; 10 Root B.
```

Changing `scenario = 'normal'` in section 3's recursive query to `scenario = 'multiple_roots'` anchors **both roots**, returning **four nodes**.

### 5.1. Common Mistake: Taking Only the First Root

```sql
-- WRONG example if business rules permit multiple roots.
SELECT node_id
FROM demo_tree_nodes
WHERE scenario = 'multiple_roots'
  AND parent_id IS NULL
ORDER BY node_id
LIMIT 1;
```

This picks only node 1. Using it as the sole anchor silently omits the entire `10 → 11` branch without raising any error.

**Never "fix" multi-root data by arbitrarily picking one root.** If the system allows forests, the anchor must select all roots. If the system mandates a single tree, multiple roots constitute **contract-violating data** and must be flagged.

### 5.2. Counting Roots Properly

```sql
SELECT
    COUNT(*) AS root_count
FROM demo_tree_nodes
WHERE scenario = 'multiple_roots'
  AND parent_id IS NULL;
-- 2
```

Do not use `COUNT(parent_id)` to count roots: `COUNT(column)` ignores `NULL`, returning **0** when every matched row has `parent_id IS NULL`.

On a multi-root table, taking `MIN(node_id)` likewise picks just one root ID; it **does not turn the structure into a valid single tree**.

### 5.3. Distinguishing a Valid Forest from Corrupted Data

| Business rule | Two roots 1 and 10 | Appropriate action |
|---|---|---|
| Catalog allows multiple top-level categories | Valid | Traverse both roots |
| Each organization must have one org chart | Potentially invalid | Report data error or require selecting a specific tree |
| Each tenant has one root | Depends on grouping | Check root count **per tenant** |
| Multiple independent trees stored in one table | Valid if tree/forest ID exists | Include `tree_id`/`scenario` in `JOIN` |

A SQL query returning all nodes does not prove the data satisfies a single-root rule. **Query-output testing** and **data-model validation** need separate assertions.

## 6. Testing Direct Orphan Nodes

A direct orphan has `parent_id IS NOT NULL` yet **no parent node exists** within the same scope. A self-check query detects them:

```sql
SELECT
    child.node_id,
    child.node_name,
    child.parent_id AS missing_parent_id
FROM demo_tree_nodes AS child
WHERE child.scenario = 'orphan'
  AND child.parent_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM demo_tree_nodes AS parent
      WHERE parent.scenario = child.scenario
        AND parent.node_id = child.parent_id
  )
ORDER BY child.node_id;
```

Result:

| node_id | node_name | missing_parent_id |
|---:|---|---:|
| 20 | Orphan A | 99 |
| 30 | Orphan B | 100 |

Node 21 **does not appear** because its direct parent is 20, and row 20 exists. Nonetheless, 21 still sits in a component with no path to the root.

### 6.1. Why Must Parent Checks Stay Within the Same Scope?

If a table holds multiple tenants or trees, a node with `parent_id = 99` is valid only when **node 99 exists in that exact tenant/tree**. A node 99 in a different tenant is not a valid parent.

`NOT EXISTS` is ideal for existence checks because it never multiplies rows and avoids the `NOT IN` `NULL` trap. An equivalent `LEFT JOIN ... WHERE parent.node_id IS NULL` works too, provided you join on full keys and check a non-nullable key column.

### 6.2. Do Not Use `NOT IN` Carelessly

A risky pattern in other schemas:

```sql
-- Avoid blindly replacing with NOT IN if the right-hand set
-- may contain NULL or uncontrolled scope.
WHERE child.parent_id NOT IN (
    SELECT parent.node_id
    FROM demo_tree_nodes AS parent
);
```

When a `NOT IN` subquery returns any `NULL`, three-valued logic yields empty or unexpected results. Our sample uses a `NOT NULL` primary key `node_id`, avoiding `NULL` in that column, yet `NOT EXISTS` remains clearer about **matching both scope and ID**.

### 6.3. Foreign Keys in Production Tables Usually Prevent Direct Orphans

If `(scenario, parent_id)` has a foreign key referencing `(scenario, node_id)`, the DBMS rejects inserting `parent_id = 99` when node 99 does not exist (while the constraint is enforced).

That is precisely why **our fixture table intentionally omits the FK**: with an FK in place, we could not reproduce direct orphans to test our detector.

Still, an FK **is not enough to guarantee cycle freedom**, because a cycle can consist entirely of existing nodes. Next we distinguish those checks.

## 7. Do Not Look Only for Direct Orphans: Find Unreachable Nodes

To verify whether every node belongs to a tree rooted at a valid root:

1. Traverse from **all roots**.
2. Collect the set of traversed IDs.
3. Compare against **all nodes** in the scenario.
4. Remaining IDs are **unreachable from roots**.

PostgreSQL example on `orphan`:

```sql
WITH RECURSIVE reachable AS (
    SELECT
        n.scenario,
        n.node_id,
        ARRAY[n.node_id]::INTEGER[] AS path
    FROM demo_tree_nodes AS n
    WHERE n.scenario = 'orphan'
      AND n.parent_id IS NULL

    UNION ALL

    SELECT
        c.scenario,
        c.node_id,
        r.path || c.node_id
    FROM reachable AS r
    JOIN demo_tree_nodes AS c
      ON c.scenario = r.scenario
     AND c.parent_id = r.node_id
    WHERE NOT (c.node_id = ANY(r.path))
)
SELECT
    n.node_id,
    n.parent_id,
    n.node_name
FROM demo_tree_nodes AS n
WHERE n.scenario = 'orphan'
  AND NOT EXISTS (
      SELECT 1
      FROM reachable AS r
      WHERE r.scenario = n.scenario
        AND r.node_id = n.node_id
  )
ORDER BY n.node_id;
```

**Result:** nodes **20, 21, 30**. This is the "unreachable" set, **not merely direct orphans**.

### 7.1. Orphan Checks and Unreachable Checks Answer Different Questions

- `orphan_count = 2`: two rows **point directly to a nonexistent parent**.
- `unreachable_count = 3`: three rows **cannot be reached from any valid root**.

If an application renders a tree starting from root 1, the UI might "look fine" showing nodes 1 and 2 while silently **losing the remaining three nodes**. Tests must compare total source nodes against reachable nodes, rather than merely checking that the query returns a few rows.

### 7.2. An Unreachable Node Is Not Necessarily a Direct Orphan

In `cycle`, every link inside the cycle points to an **existing** node. Direct orphan count is **0**. Yet **5 nodes are unreachable** from the root. Never infer from `unreachable_count > 0` that remaining rows are direct orphans.

To diagnose accurately, combine **orphan detection**, **root counting**, **reachability traversal**, and **cycle detection**.

## 8. Cyclic Data: Differences Between Trees and Graphs

`cycle` has this structure:

```text
Valid tree part:         Three-node cycle:

1 Root                   10 → parent 11
└── 2 Child              11 → parent 12
                         12 → parent 10

Node leading to cycle:   Self-loop:
13 → parent 10           20 → parent 20
```

Following **node → parent**:

```text
10 → 11 → 12 → 10 → 11 → 12 → ...
13 → 10 → 11 → 12 → 10 → ...
20 → 20 → 20 → ...
```

These chains never terminate on their own if you keep joining upward to parents.

### 8.1. Easy-to-Miss Trap: Root Traversal May Never See Cycles

Anchoring on `WHERE parent_id IS NULL` and walking **parent → child** on `cycle` returns only **1 and 2**. It never visits cycle `10–11–12` or node `20`.

In a model where each node **has only one `parent_id`**, nodes in a cycle spend their single parent link pointing within the cycle. They cannot simultaneously point outside to connect up to a root. Thus a cyclic component **has no parent chain ending at a root**, so root-down traversal skips it completely.

**Testing implication:** cycle guards inside root-down traversal are useful, yet **insufficient to prove the whole table is cycle-free**. You need traversal starting from **every node** or a global cycle-detection algorithm.

In general multi-parent graphs using an **edge table**, a branch from a root can indeed enter a cycle. In that model, you must track paths and revisits along every branch to halt recursion.

## 9. Global Cycle Detection by Walking Upward to Parents

An intuitive method for the `parent_id` model is **starting from every node**, repeatedly looking up its direct parent, and recording the path. When the next parent already appears in `path`, flag the cycle and **stop expanding that branch**.

```sql
-- PostgreSQL: detect every starting point whose parent chain enters a cycle.
WITH RECURSIVE parent_walk AS (
    SELECT
        n.scenario,
        n.node_id AS start_id,
        n.node_id AS current_id,
        n.parent_id AS next_parent_id,
        ARRAY[n.node_id]::INTEGER[] AS path,
        FALSE AS cycle_found
    FROM demo_tree_nodes AS n
    WHERE n.scenario = 'cycle'

    UNION ALL

    SELECT
        w.scenario,
        w.start_id,
        p.node_id AS current_id,
        p.parent_id AS next_parent_id,
        w.path || p.node_id AS path,
        p.node_id = ANY(w.path) AS cycle_found
    FROM parent_walk AS w
    JOIN demo_tree_nodes AS p
      ON p.scenario = w.scenario
     AND p.node_id = w.next_parent_id
    WHERE NOT w.cycle_found
)
SELECT start_id, path AS repeated_path
FROM parent_walk
WHERE cycle_found
ORDER BY start_id;
```

**Result contains `start_id`s: 10, 11, 12, 13, 20.**

Sample paths:

| start_id | repeated_path | Meaning |
|---:|---|---|
| 10 | `{10,11,12,10}` | Traversed cycle and revisited 10 |
| 11 | `{11,12,10,11}` | Traversed cycle and revisited 11 |
| 12 | `{12,10,11,12}` | Traversed cycle and revisited 12 |
| 13 | `{13,10,11,12,10}` | Walked from 13 **into** cycle 10–11–12 |
| 20 | `{20,20}` | Single-node self-loop |

### 9.1. Why Does This Query Terminate?

`WHERE NOT w.cycle_found` expands only rows **where no cycle has been found yet**. When stepping to a node already in `path`, the new row is emitted with `cycle_found = TRUE` to report the path, and **on the next turn it is not expanded further**.

Paths also end when:

- `next_parent_id IS NULL`: reached a root.
- Parent does not exist: the `JOIN` emits no row (orphan termination).
- Already-seen node revisited: `cycle_found` turns `TRUE`, halting recursion.

Because the fixture has finite nodes and one parent per node, the query terminates cleanly on all test cases when tracking paths properly.

### 9.2. "Leading Into a Cycle" Differs from "Being in the Cycle"

The result includes `start_id = 13`, yet 13 is **not a member** of the three-node cycle. It merely has a link into 10, which then loops.

Therefore:

- The query above lists **every node whose parent chain hits a cycle**.
- It is **not directly the set of nodes strictly inside the cycle**.
- To isolate **actual cycle members**, extract the sub-path starting at the first occurrence of the repeated node and trim the lead-in prefix, or use a strongly connected component algorithm.

In this fixture, the nodes **actually in cycles** are **10, 11, 12, and 20**, whereas **13** merely leads into a cycle. Making this distinction helps diagnose and repair data properly: breaking an edge inside the cycle fixes the component, while changing 13's parent leaves cycle 10–11–12 intact.

### 9.3. Catching Self-Loops First with a Simple Check

```sql
SELECT scenario, node_id, parent_id
FROM demo_tree_nodes
WHERE parent_id = node_id
ORDER BY scenario, node_id;
```

Result includes `cycle / 20 / 20`. This is a fast check for **length-1 cycles**. It **does not detect multi-node cycles** like 10–11–12; recursive checks or dedicated constraints/algorithms are still needed.

## 10. PostgreSQL 14+: Using `CYCLE` Syntax Instead of Manual Paths

PostgreSQL **14+** supports the `CYCLE` clause on recursive queries. The DBMS automatically maintains loop-detection state and a path column over your chosen identity columns.

Example walking upward from all nodes in `cycle`:

```sql
-- PostgreSQL 14+.
WITH RECURSIVE ascend(start_id, node_id, parent_id) AS (
    SELECT
        node_id AS start_id,
        node_id,
        parent_id
    FROM demo_tree_nodes
    WHERE scenario = 'cycle'

    UNION ALL

    SELECT
        w.start_id,
        p.node_id,
        p.parent_id
    FROM ascend AS w
    JOIN demo_tree_nodes AS p
      ON p.scenario = 'cycle'
     AND p.node_id = w.parent_id
)
CYCLE node_id SET is_cycle USING cycle_path
SELECT DISTINCT start_id
FROM ascend
WHERE is_cycle
ORDER BY start_id;
```

Result: `start_id`s **10, 11, 12, 13, 20**. `CYCLE node_id` instructs the DBMS to watch for **repeated `node_id` values along the recursive path**. `is_cycle` flags cycles and `cycle_path` holds the path maintained by `CYCLE`.

### 10.1. Does `CYCLE` Solve Every Data Problem?

No. This clause **detects and halts loop expansion along traversed branches**, yet does not automatically:

- Enforce whether empty trees or multiple roots are allowed.
- Detect missing parents without a separate query.
- Turn a multi-parent graph into a tree.
- Guarantee all nodes are visited if the anchor selects only a single root.
- Repair broken data or add write-time anti-cycle constraints.

Using `CYCLE` on a root-only traversal in a single-parent model still **misses** disconnected cyclic components. For global detection, seed anchors/traversal directions that cover all relevant components, such as walking upward from **every node**.

### 10.2. Choosing the Right Identity in Multi-Scope Tables

In multi-tenant tables, cycles must be checked over the **full node key**. If IDs are unique only within each `tenant_id`, both the `JOIN` and `CYCLE` criteria must match that scope. In the `CYCLE` example above, the query filtered `scenario = 'cycle'`; when checking multiple scenarios at once, carry `scenario` in the CTE and include the proper key set so identical IDs across scopes are never confused.

## 11. Consolidated Diagnostic Report for the Entire Fixture

We want one query displaying the **empty scenario** alongside populated scenarios. Because `empty` has zero rows in `demo_tree_nodes`, generate a list of scenario names and compute metrics for each.

First traverse from **all roots of all scenarios** with `WITH RECURSIVE`; then count:

```sql
WITH RECURSIVE reachable AS (
    SELECT
        n.scenario,
        n.node_id,
        ARRAY[n.node_id]::INTEGER[] AS path
    FROM demo_tree_nodes AS n
    WHERE n.parent_id IS NULL

    UNION ALL

    SELECT
        c.scenario,
        c.node_id,
        r.path || c.node_id
    FROM reachable AS r
    JOIN demo_tree_nodes AS c
      ON c.scenario = r.scenario
     AND c.parent_id = r.node_id
    WHERE NOT (c.node_id = ANY(r.path))
),
scenarios(scenario) AS (
    VALUES
        ('empty'),
        ('normal'),
        ('multiple_roots'),
        ('orphan'),
        ('cycle')
)
SELECT
    s.scenario,

    (SELECT COUNT(*)
     FROM demo_tree_nodes AS n
     WHERE n.scenario = s.scenario) AS node_count,

    (SELECT COUNT(*)
     FROM demo_tree_nodes AS n
     WHERE n.scenario = s.scenario
       AND n.parent_id IS NULL) AS root_count,

    (SELECT COUNT(*)
     FROM demo_tree_nodes AS n
     WHERE n.scenario = s.scenario
       AND n.parent_id IS NOT NULL
       AND NOT EXISTS (
           SELECT 1
           FROM demo_tree_nodes AS p
           WHERE p.scenario = n.scenario
             AND p.node_id = n.parent_id
       )) AS direct_orphan_count,

    (SELECT COUNT(*)
     FROM demo_tree_nodes AS n
     WHERE n.scenario = s.scenario
       AND NOT EXISTS (
           SELECT 1
           FROM reachable AS r
           WHERE r.scenario = n.scenario
             AND r.node_id = n.node_id
       )) AS unreachable_count
FROM scenarios AS s
ORDER BY s.scenario;
```

Expected output:

| scenario | node_count | root_count | direct_orphan_count | unreachable_count |
|---|---:|---:|---:|---:|
| cycle | 7 | 1 | 0 | 5 |
| empty | 0 | 0 | 0 | 0 |
| multiple_roots | 4 | 2 | 0 | 0 |
| normal | 4 | 1 | 0 | 0 |
| orphan | 5 | 1 | 2 | 3 |

This report **classifies shapes** and exposes omitted nodes. It **does not yet prove every unreachable node lies in a cycle**; pair it with the cycle-detection queries from section 9 or 10.

### 11.1. Turning Metrics into Test Outcomes

A policy allowing **empty forests** would classify:

- `empty`: 0 nodes, 0 roots.
- `normal`: 4 nodes, 1 root, all reachable.
- `multiple_roots`: 4 nodes, 2 roots, all reachable.
- `orphan`: **invalid** due to missing parents and unreachable nodes.
- `cycle`: **invalid** due to cycles and unreachable nodes.

A policy requiring a **non-empty single-root tree** would also reject `empty` and `multiple_roots`. Never hardcode PASS/FAIL thresholds on a single metric without stating the business contract.

### 11.2. Checking Full Reachability

In a single-parent model, if every node is reachable when anchoring on all roots:

```text
node_count = reachable_unique_node_count
```

With orphans or disconnected cycles, reachable count drops below total node count. In a multi-path graph model, count **DISTINCT node identity**, not total path rows, because a node can legitimately appear along multiple valid paths.

A single total-count comparison cannot distinguish orphans from cycles: both shrink the reachable count.

## 12. Testing Goes Beyond "Did the Query Succeed?"

A thorough test suite makes explicit **assertions**:

| Test case | What to assert |
|---|---|
| Empty tree | Recursive query returns 0 nodes; counters return 0; API represents empty per contract |
| Valid single tree | All nodes reachable, one root, zero orphans, zero cycles; depths accurate |
| Multiple roots | Anchor does not drop roots; all branches included; contract permits or forbids forests |
| Direct orphan | Flags exact row with missing parent and missing parent ID; does not misclassify descendants as direct orphans |
| Orphan descendant | Detected as unreachable even though its direct parent exists |
| Three-node cycle | Diagnostic query halts and reports the looping path |
| Self-loop | Length-1 loop detected even with a single row involved |
| Node leading to cycle | Reported as "parent chain enters a cycle," not blindly treated as a cycle member |
| Shared table across trees/tenants | `JOIN` never links nodes with matching IDs across distinct scopes |
| Deep hierarchy | Does not blow resource recursion caps; handles abnormal depth cleanly |

### 12.1. Returned Results Need Deterministic Order for Assertions

When asserting traversed IDs:

```sql
WITH RECURSIVE walk AS (
    SELECT scenario, node_id, parent_id
    FROM demo_tree_nodes
    WHERE scenario = 'multiple_roots'
      AND parent_id IS NULL

    UNION ALL

    SELECT c.scenario, c.node_id, c.parent_id
    FROM walk AS w
    JOIN demo_tree_nodes AS c
      ON c.scenario = w.scenario
     AND c.parent_id = w.node_id
)
SELECT node_id
FROM walk
ORDER BY node_id;
-- 1, 2, 10, 11
```

**`ORDER BY` in the outermost `SELECT`** guarantees deterministic ID ordering for comparisons. Never rely on whatever order a recursive loop happens to emit. Also, when data might contain cycles, production versions of the query should include path checks or `CYCLE`; this short snippet runs only on the acyclic `multiple_roots` fixture.

### 12.2. A Test Query Identifies Bad Data—It Does Not Auto-Repair It

Example SQL finding orphans:

```sql
SELECT child.node_id
FROM demo_tree_nodes AS child
WHERE child.scenario = 'orphan'
  AND child.parent_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM demo_tree_nodes AS parent
      WHERE parent.scenario = child.scenario
        AND parent.node_id = child.parent_id
  );
```

It only lists broken rows. Never automatically:

- Set `parent_id = NULL` on all orphans.
- Delete all orphan nodes and descendants.
- Attach orphans to an arbitrary root.
- Cut an arbitrary edge in a cycle.

Every repair changes **business hierarchy and data**. Remediation workflows need approved rules, audit/backup trails where appropriate, and post-repair integrity verification.

## 13. Recursion Limits Are Safety Brakes, Not Cycle Detectors

Without a proper termination condition, a recursive query can logically produce infinite output. DBMSs typically enforce iteration/resource limits or require explicit stopping conditions.

### 13.1. Manual Depth Caps

You can enforce a cap in the recursive member:

```sql
-- PostgreSQL: limit 20 upward edges per starting point.
WITH RECURSIVE up_walk AS (
    SELECT
        node_id AS start_id,
        node_id AS current_id,
        parent_id,
        0 AS depth
    FROM demo_tree_nodes
    WHERE scenario = 'cycle'

    UNION ALL

    SELECT
        w.start_id,
        p.node_id,
        p.parent_id,
        w.depth + 1
    FROM up_walk AS w
    JOIN demo_tree_nodes AS p
      ON p.scenario = 'cycle'
     AND p.node_id = w.parent_id
    WHERE w.depth < 20
)
SELECT start_id, MAX(depth) AS greatest_depth_seen
FROM up_walk
GROUP BY start_id
ORDER BY start_id;
```

`depth < 20` stops the query by step count, **yet cannot tell whether a branch stopped at a root, hit a missing parent, or was cut off by the cap**. In cycle 10–11–12, steps keep repeating until hitting the limit.

**Never treat "the query didn't hang" as proof the data is cycle-free.** Simply capping depth can silently return a truncated tree without reporting truncation.

### 13.2. Tracking Termination Status

Good diagnostics distinguish termination states:

- **`REACHED_ROOT`**: encountered `parent_id IS NULL`.
- **`MISSING_PARENT`**: non-`NULL` `parent_id` with no matching parent row.
- **`CYCLE`**: about to step onto a node already present in the path.
- **`DEPTH_LIMIT`**: hit safety cap before confirming natural termination.
- **`ERROR`**: SQL/DBMS runtime error or resource abort.

A branch hitting `DEPTH_LIMIT` must not automatically be labeled `CYCLE`. A valid, very deep tree can also hit the cap. Separating statuses tells operations whether to raise the cap, investigate data, or fix structure.

### 13.3. `UNION` Cannot Replace Path Checking

If a recursive CTE has only `node_id` and uses `UNION` deduplication, simple cyclic reachability queries stop once no new IDs are produced. Once you add `depth` or `path`, however, revisiting a node produces distinct values and `UNION` keeps generating rows.

Therefore, use solutions that detect **nodes already on the path** or DBMS-native **`CYCLE`**; `UNION` is merely a set operator, not a universal loop solver.

## 14. Data Constraints: Prevention vs. Detection

Our fixture omitted FKs to reproduce broken data. In real tables, use database constraints to reduce error risk.

### 14.1. Composite FK Preventing Nonexistent Parents

A multi-tree PostgreSQL example:

```sql
CREATE TABLE tree_nodes (
    tree_id BIGINT NOT NULL,
    node_id BIGINT NOT NULL,
    parent_id BIGINT,
    title TEXT NOT NULL,

    PRIMARY KEY (tree_id, node_id),

    CONSTRAINT fk_parent_same_tree
        FOREIGN KEY (tree_id, parent_id)
        REFERENCES tree_nodes(tree_id, node_id),

    CONSTRAINT ck_not_own_parent
        CHECK (parent_id IS NULL OR parent_id <> node_id)
);
```

Here:

- PK `(tree_id, node_id)` guarantees ID uniqueness **within each tree**.
- FK `(tree_id, parent_id)` requires any non-`NULL` parent to exist **in the same `tree_id`**.
- Roots with `parent_id NULL` are permitted because default `MATCH SIMPLE` FKs do not require a parent match when any key column is `NULL`.
- `CHECK` blocks **self-loops** like `parent_id = node_id`.

This preventive design is far better than relying solely on periodic table scans for orphans.

### 14.2. FK and CHECK Do Not Prevent Multi-Node Cycles

A multi-node cycle such as:

```text
10 → 11 → 12 → 10
```

has valid existing parents everywhere. The FK is satisfied; every row also satisfies `parent_id <> node_id`, so `CHECK` misses it.

Even with an FK constraint, a cycle can arise via valid `UPDATE`s on existing nodes. For example, given node 10 (root) and node 11 (child of 10), updating 10's parent to 11 creates a `10–11` cycle while both FKs remain valid.

Preventing multi-node cycles requires **ancestor checks during parent changes**, via procedures, triggers, or structural design. Under concurrent updates, also handle **locking, isolation levels, and transaction safety**: checking in app code and updating asynchronously can let two concurrent transactions form a cycle together.

### 14.3. Enforcing At Most One Root

If business rules require **at most one root per `tree_id`**, PostgreSQL supports a partial unique index:

```sql
CREATE UNIQUE INDEX uq_one_root_per_tree
ON tree_nodes (tree_id)
WHERE parent_id IS NULL;
```

This prevents **two rows in the same `tree_id` from both having `parent_id NULL`**. Still, it guarantees **at most one root**, **not at least one root**. A tree made entirely of a cycle with zero roots still passes this index.

To guarantee **exactly one root** per non-empty tree, add existence and connectivity checks (e.g., via a parent trees table, transactional triggers, or component checks). If forests are allowed, do not apply a single-root unique index per `tree_id`.

### 14.4. Not Every Constraint Belongs in `CHECK`

A standard `CHECK` inspects **the single row being modified**; it is not meant for running multi-row recursive queries to assert "no repeated ancestor." Multi-row invariants require dedicated mechanisms, triggers, or alternative schemas. Also define `ON DELETE` semantics explicitly when deleting parents: `RESTRICT`/`NO ACTION`, `CASCADE`, or `SET NULL` each have distinct consequences for roots and orphans.

## 15. Multi-Parent Graphs: Adjusting Testing Assumptions

Not every hierarchy uses a single `parent_id` column. Consider an edge table:

```sql
-- Illustrating a multi-edge relationship model.
CREATE TABLE graph_edges (
    parent_id INTEGER NOT NULL,
    child_id INTEGER NOT NULL,
    PRIMARY KEY (parent_id, child_id)
);
```

A node can have multiple parents or multiple paths from different roots. Then:

- A node may be reached via **multiple paths** and appear multiple times in the CTE.
- A cycle may lie **inside a branch reachable from a root**, not necessarily disconnected as in single-parent models.
- `COUNT(*)` over all path rows does not equal unique node count.
- You need a **per-path** guard to enumerate paths without expanding cycles.
- To get only reachable nodes, use `DISTINCT` on node identity or a visited-set algorithm.

For instance, edges `1→2`, `1→3`, `2→4`, `3→4` create two distinct paths to node 4 with no cycle. Counting path rows for a "node count" report double-counts node 4. That is a **difference between trees and multi-path graphs**, not a bug in `WITH RECURSIVE`.

In our primary fixture's single-parent adjacency list, each valid node belongs to one unique parent path, so this never occurs when traversing from all roots.

## 16. Differences Across Database Management Systems

While general recursive CTE syntax is familiar, **cycle detection, path array types, and depth limits are not fully portable**.

| DBMS | Syntax / mechanism | Notes for cycle testing |
|---|---|---|
| **PostgreSQL** | `WITH RECURSIVE`; `ARRAY[...]` arrays; `CYCLE` from v14 | Use paths or `CYCLE`; never rely on root-only traversal to validate the whole table |
| **SQL Server** | Recursive CTE via `WITH name AS (...)`, no `RECURSIVE` keyword | `OPTION (MAXRECURSION n)` is a safety breaker, not cycle detection |
| **MySQL 8.0+** | `WITH RECURSIVE`; capped by `cte_max_recursion_depth` | Need stopping/path checks; hitting limit raises error rather than diagnosing cycles |
| **MariaDB** | `WITH RECURSIVE`; limits like `max_recursive_iterations` per version | Do not assume identical behavior to MySQL; check version |
| **SQLite** | `WITH RECURSIVE`; use strings/JSON for paths | No PostgreSQL `INTEGER[]` arrays; `UNION` alone does not solve all cycles |
| **Oracle** | Recursive subquery factoring, `CYCLE` in supported versions | Syntax differs from PostgreSQL; own cycle clauses—check exact version docs |

### 16.1. SQL Server: `MAXRECURSION` Is a "Circuit Breaker"

T-SQL example:

```sql
-- SQL Server; assumes dbo.nodes(node_id, parent_id) exists.
;WITH tree_walk AS (
    SELECT node_id, parent_id, 0 AS depth
    FROM dbo.nodes
    WHERE parent_id IS NULL

    UNION ALL

    SELECT c.node_id, c.parent_id, w.depth + 1
    FROM dbo.nodes AS c
    JOIN tree_walk AS w ON c.parent_id = w.node_id
)
SELECT node_id, depth
FROM tree_walk
OPTION (MAXRECURSION 100);
```

The cap prevents runaway infinite recursion. However, **valid trees deeper than 100 levels hit the cap**, and **cycles in components not reached by the anchor go undetected**. For real cycle detection, add path/visited checks or cycle-finding logic in T-SQL.

### 16.2. MySQL: Iteration Limits Do Not Equal Structural Validation

MySQL 8.0+ provides configuration limits on recursion depth, typically `cte_max_recursion_depth`. It supports `WITH RECURSIVE`, yet PostgreSQL's `ARRAY[n.node_id]::INTEGER[]` is not valid MySQL array syntax.

To port the idea, encode paths using strictly delimited strings or JSON structures to check whether an ID already appeared. With strings, avoid confusing ID **1** with **11**, and watch string length limits and truncation errors. With JSON, check exact function and type behavior in your deployed version.

### 16.3. SQLite: Recursive CTEs Without PostgreSQL Arrays

SQLite supports `WITH RECURSIVE` without PostgreSQL's `INTEGER[]` type. For small trees, track paths via delimited strings like `'|1|2|4|'` (checking full delimited tokens) or built-in JSON functions. Evaluate type conversions, size limits, and performance for both.

Never use substring checks like `path LIKE '%1%'`, which matches node 11 as well; on large datasets, path strings also grow long, requiring bounds and suitable design.

### 16.4. PostgreSQL and Oracle Both Have `CYCLE`, Scope Still Matters

`CYCLE` handles loops within the branches actually traversed by the recursion; it never scans components omitted by the anchor. In a single-parent table, global cycle detection must start from **every node** walking upward, or use an algorithm covering the whole dataset.

Oracle uses its own recursive factoring and `CYCLE` syntax; do not copy PostgreSQL's `CYCLE node_id SET is_cycle USING cycle_path` verbatim to Oracle without checking Oracle documentation.

## 17. Performance and Safety When Testing Large Datasets

Checking cycles from **every node** can be expensive on huge tables, especially when nodes sit on long ancestor chains. Our learning dataset has a few dozen rows; production systems can have millions of nodes.

### 17.1. Useful Indexes

In a single-parent model, consider these indexes:

```sql
-- In production table tree_nodes, PK(tree_id, node_id) already exists.
CREATE INDEX idx_tree_nodes_parent
ON tree_nodes (tree_id, parent_id);
```

- `(tree_id, node_id)` accelerates looking up a parent by identity.
- `(tree_id, parent_id)` accelerates finding direct children of a node.
- Orphan checks look up parents via the unique key.
- Top-down recursive queries benefit heavily from fast child lookups.

Indexes do not prove data is valid; they simply reduce lookup cost in appropriate execution plans.

### 17.2. Path Length and Memory Cost

Each branch's `path` array grows with depth. Starting an upward parent walk **from every node** processes far more total path elements than there are nodes. On deep linear chains, duplicating paths per starting node consumes substantial memory and CPU.

Strategies for large datasets:

- Run FK and simple self-loop checks first.
- Partition checks by `tree_id`/tenant or process in batches.
- For scheduled audits, use visited-state strategies that mark already-classified nodes to avoid redundant re-traversal where appropriate.
- Enforce DBMS-appropriate `CYCLE`/recursion limits to prevent runaway queries.
- Set resource caps, timeouts, and budget-exceeded alerts.
- Never run uncosted whole-table recursive scans on production without evaluating impact.

### 17.3. Data Changing Between Check and Repair

A "zero cycles" result reflects only **the data snapshot observed by the query**. If concurrent transactions modify `parent_id` afterward, the tree can change before your next write.

When reparenting, the check "new parent is not a descendant of the moved node" must execute under a proper transactional strategy with locking or isolation preventing concurrent race conditions. Never rely on an earlier audit report to assume data stayed unchanged.

## 18. Choosing PASS/FAIL Criteria per System Contract

Validation rules can be organized into a matrix:

| Condition | Single-root tree required | Empty-allowed forest |
|---|---|---|
| Zero nodes | FAIL if a tree must always exist | PASS |
| Exactly one root when non-empty | Required | Not required |
| Multiple roots | FAIL | PASS if every component is valid |
| Direct orphan present | FAIL | FAIL |
| Node unreachable from any root | FAIL | FAIL |
| Cycle present | FAIL | FAIL |
| Very deep yet valid nodes | Per business limits | Per business limits |
| Multiple tenants sharing IDs | PASS if scoped properly by tenant | PASS if scoped properly by tenant |

A test suite can check in order:

1. Count nodes and roots.
2. Check against empty / single-root / multi-root policy.
3. Check for direct orphans.
4. Traverse reachable nodes from all roots and inspect remaining nodes.
5. Run global cycle detection.
6. Categorize errors by ID and reference path.
7. Check maximum depth and business bounds.
8. Report PASS only when every invariant **applicable to the model** holds.

Crucially, **never rely on a single check** like "at least one root exists" to declare the structure valid. The `cycle` fixture has one root and zero direct orphans yet is still broken.

## 19. Common Mistakes

| Mistake | Why it is dangerous | How to avoid |
|---|---|---|
| Testing only one clean valid tree | Misses empty, orphan, forest, and cyclic cases | Maintain dedicated fixtures for every data class |
| Using `COUNT(*)` after `LEFT JOIN` to count real nodes | Unmatched left rows still get counted | Use `COUNT(child.node_id)` or count directly on the node table |
| Using `COUNT(parent_id)` to count roots | `COUNT` skips `NULL`, reporting 0 roots | Use `COUNT(*) WHERE parent_id IS NULL` |
| Anchor taking `LIMIT 1` root | Drops all other trees in a forest | Anchor all roots or fail single-root contract violation |
| Checking only for direct orphans | Misses orphan descendants and cyclic components | Compare reachable set against full node table |
| Traversing only from roots to "find all cycles" | Cycles in single-parent trees may be disconnected from roots | Walk upward from all nodes or use global detection |
| Counting lead-in `start_id`s as cycle members | Confuses lead-in nodes with nodes inside the cycle | Trim the path before the repeated node to isolate members |
| Using `UNION` instead of a path guard | With `depth`/`path`, loops still generate new rows | Track visited nodes or use `CYCLE` |
| Using a depth cap and labeling truncation as a cycle | Deep valid trees hit caps too | Separate `DEPTH_LIMIT` from `CYCLE` |
| Joining only on `node_id` in a multi-tenant table | Links across trees/tenants with matching IDs | Always include full scope keys |
| Assuming an FK prevents all cycles | FKs do not catch multi-node loops | Check ancestors on reparenting; use proper constraints |
| Assuming `CHECK(parent_id <> node_id)` is enough | Only blocks 1-node self-loops | Validate multi-node loops |
| Relying on internal order instead of outer `ORDER BY` | SQL guarantees no order without final sort | Put `ORDER BY` on the outer `SELECT` |
| Auto-fixing orphans by setting `parent_id` to NULL | Turns orphans into new roots, altering business meaning | Follow approved data-recovery procedures |
| Skipping tests for lead-in nodes | Mislabels all flagged sources as cycle members | Report both path and case classification |
| Skipping concurrency checks on reparenting | Two individually valid updates can combine into a cycle | Use transactions with proper locking/isolation |

## 20. Self-Practice Exercises with Answers

### Exercise 1. Empty Tree

**Question:** In `demo_tree_nodes`, there are no rows with `scenario = 'empty'`. How many rows does a `WITH RECURSIVE` query starting at `parent_id IS NULL` return on that scenario? What does `SELECT COUNT(*) FROM demo_tree_nodes WHERE scenario = 'empty'` return?

**Answer:** The recursive query returns **0 rows**; the `COUNT(*)` query returns **one row with value 0**. Those are two different result shapes. If empty trees are allowed, both are valid.

### Exercise 2. Detecting Multiple Roots

**Task:** list the roots of `multiple_roots`.

**Answer:**

```sql
SELECT node_id
FROM demo_tree_nodes
WHERE scenario = 'multiple_roots'
  AND parent_id IS NULL
ORDER BY node_id;
-- 1, 10
```

Selecting only root 1 omits branch `10–11`. If policy allows only one root, report the two-root violation rather than picking one silently.

### Exercise 3. Direct Orphans

**Task:** write a query finding nodes referencing nonexistent parents in `orphan`.

**Answer:**

```sql
SELECT n.node_id, n.parent_id
FROM demo_tree_nodes AS n
WHERE n.scenario = 'orphan'
  AND n.parent_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM demo_tree_nodes AS p
      WHERE p.scenario = n.scenario
        AND p.node_id = n.parent_id
  )
ORDER BY n.node_id;
-- 20 → 99; 30 → 100.
```

Node 21 is not listed because its direct parent 20 exists.

### Exercise 4. Why Are There More Unreachable Nodes Than Direct Orphans?

**Question:** Why does `orphan` have 2 direct orphans yet 3 nodes unreachable from the root?

**Answer:** Node 20 points to a nonexistent parent; node 21 points to 20 (which exists), yet component `20→21` has no link to the root; node 30 points to nonexistent parent 100. Thus 20, 21, and 30 are all unreachable, while only 20 and 30 are direct orphans.

### Exercise 5. Self-Loops vs. Multi-Node Cycles

**Question:** Which cycles in `cycle` does `WHERE node_id = parent_id` detect?

**Answer:** It detects only **node 20** (self-loop). It misses cycle **`10→11→12→10`**. Ancestor tracing or `CYCLE` is required for loops longer than one edge.

### Exercise 6. Root-Only Queries Miss Cycles

**Question:** Why does traversing from all `parent_id IS NULL` rows in `cycle` find only IDs 1 and 2 despite the cycles?

**Answer:** In a single-parent model, nodes in a cycle use their parent links within the cycle and form no link back to a root. Only root 1 and child 2 belong to the rooted component; nodes 10, 11, 12, 13, and 20 sit in disconnected components. To detect cycles, walk upward **from every node**.

### Exercise 7. Starting Points vs. Cycle Members

**Question:** The `parent_walk` query returns `start_id = 13` with path `{13,10,11,12,10}`. Is 13 a node inside the cycle?

**Answer:** No. The repeating segment is **`10→11→12→10`**; node 13 merely leads into the cycle. Error reporting should distinguish `LEADS_TO_CYCLE` from `MEMBER_OF_CYCLE` if the system handles them differently.

### Exercise 8. FK Constraints and Cycles

**Question:** A table has a valid self-referencing FK and `CHECK (parent_id <> node_id)`. Can it still contain a three-node cycle?

**Answer:** Yes. The FK only ensures parents exist; a single-row `CHECK` only blocks self-loops. Nodes 10, 11, and 12 all have existing parents and are not self-referencing, yet still form a cycle. Ancestor/cycle validation is required when editing structure.

### Exercise 9. Recursion Caps

**Question:** An upward parent-walk query gets cut off at depth 100. Can you conclude the data contains a cycle?

**Answer:** No. A valid chain deeper than 100 levels also gets cut off. A `DEPTH_LIMIT` outcome means **true termination was not confirmed**; use proper visited/`CYCLE` detection alongside resource caps.

### Exercise 10. Fixture Summary

**Task:** state node count, root count, direct orphans, and unreachable nodes for `normal`, `multiple_roots`, `orphan`, `cycle`, and `empty`.

**Answer:**

| scenario | nodes | roots | direct orphans | unreachable |
|---|---:|---:|---:|---:|
| normal | 4 | 1 | 0 | 0 |
| multiple_roots | 4 | 2 | 0 | 0 |
| orphan | 5 | 1 | 2 | 3 |
| cycle | 7 | 1 | 0 | 5 |
| empty | 0 | 0 | 0 | 0 |

If the contract permits empty forests, `empty` and `multiple_roots` can PASS; if the contract requires a single non-empty tree, only `normal` PASSes among these scenarios.

## Conclusion

Testing recursive queries requires inspecting **both query outputs and source data structure**. Empty trees must return empty sets per contract; multiple roots must all be traversed or flagged per policy; direct orphans must be caught via parent-existence checks; unreachable nodes must be identified by comparing the whole table against root-reachable nodes. Reference cycles require **path/visited-set tracking or `CYCLE`**, never depth caps alone.

In particular, in a **single-parent** adjacency list, cyclic components are usually **unreachable from any root**. A root traversal completing normally **does not prove the data is cycle-free**. Combine root counting, orphan checks, reachability checks, and **whole-table** cycle scans when full data integrity must be verified.

PK/FK and `CHECK` constraints prevent many bugs, yet FKs cannot substitute for multi-node cycle checks. In production systems, combine scope/permission filters, appropriate execution plans, and transactional safety during reparenting. A test suite built around well-defined boundary fixtures ensures recursive queries are not just working on neat sample trees, but reliable when data is imperfect.
