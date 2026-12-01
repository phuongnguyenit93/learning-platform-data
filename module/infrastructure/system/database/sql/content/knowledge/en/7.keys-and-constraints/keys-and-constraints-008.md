# Self-Referencing Foreign Keys and Hierarchical Relationships

In many applications, records of the **same entity type** have a parent–child relationship: employees report to managers, product categories have subcategories, comments have replies, and departments belong to parent departments. These relationships differ from typical foreign keys between two different tables: **the foreign key column points to the key of the very table that contains it**.

This is a **self-referencing foreign key**, a common way to store a **hierarchical structure** using the *adjacency list* model. A foreign key prevents references to nonexistent records; to guarantee that data genuinely forms a valid tree, you also need to understand how to represent root nodes, query multiple levels, handle branch deletions or moves, and prevent cycles.

This lesson uses **PostgreSQL** to illustrate executable SQL. Core concepts of primary keys, foreign keys, and hierarchies apply across relational DBMSs; recursive CTE syntax and certain constraint-handling mechanisms can vary across products.

## 1. What Is a Self-Referencing Foreign Key?

A **foreign key** is a constraint requiring values in one or more referencing columns to match an eligible referenced key in the target table, except when `NULL` is permitted by foreign key rules. When the target table **is the same table that holds the foreign key**, we call it a **self-referencing foreign key**.

Organizational hierarchy example:

```text
employees
┌─────────────┬───────────────┬────────────┐
│ employee_id │ employee_name │ manager_id │
├─────────────┼───────────────┼────────────┤
│           1 │ Lan           │ NULL       │
│           2 │ Minh          │ 1          │
│           3 │ Hoa           │ 1          │
│           4 │ An            │ 2          │
└─────────────┴───────────────┴────────────┘

employees.manager_id ──FK──► employees.employee_id
```

Here:

- `employee_id` is the **primary key (`PRIMARY KEY`)**: uniquely identifies each employee.
- `manager_id` is the **foreign key**: if non-`NULL`, it must point to an `employee_id` of a row in the same `employees` table.
- `manager_id IS NULL` represents an employee **with no higher-level manager** in the current model, typically a root node.
- Multiple employees can share the same `manager_id`, forming a **one-manager-to-many-subordinates** relationship.

The relationship is modeled such that **each child row holds its parent row's ID**, rather than the parent row storing a list of all its children's IDs.

| Concept | In the `employees` Table |
|---|---|
| Node | An employee |
| Parent | Direct manager |
| Child | Direct report |
| Root | Employee with `manager_id IS NULL` |
| Leaf | Employee who manages no one |
| Ancestor | Direct or indirect manager at higher levels |
| Descendant | Direct or indirect subordinate at lower levels |
| Depth | Number of edges from the root node to the node in question |

A foreign key **does not automatically specify that the table has only one root, has no cycles, or has a maximum depth**. Those properties are additional rules of the hierarchical model.

## 2. Sample Organization Tree Data

Suppose a company has the following structure:

```text
Lan (1) — CEO
├── Minh (2) — Engineering Director
│   ├── An (4) — Backend Lead
│   │   ├── Chi (6) — Developer
│   │   └── Dung (7) — Developer
│   └── Binh (5) — QA Lead
└── Hoa (3) — Sales Director
    └── Giang (8) — Account Executive
```

All eight people reside in one table. The parent–child relationship needs only a single `manager_id` column:

| employee_id | employee_name | manager_id | Role |
|---:|---|---:|---|
| 1 | Lan | `NULL` | CEO |
| 2 | Minh | 1 | Engineering Director |
| 3 | Hoa | 1 | Sales Director |
| 4 | An | 2 | Backend Lead |
| 5 | Binh | 2 | QA Lead |
| 6 | Chi | 4 | Developer |
| 7 | Dung | 4 | Developer |
| 8 | Giang | 3 | Account Executive |

Notice: Chi (6) only stores `manager_id = 4`; the fact that "Chi is under Minh's branch and indirectly reports to Lan" is derived by traversing multiple links, without needing to store all ancestor IDs in every row.

## 3. Creating a Table with a Self-Referencing Foreign Key

Run this demonstration in a **practice database**, not a real HR table. In PostgreSQL:

```sql
CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name VARCHAR(100) NOT NULL,
    job_title VARCHAR(100) NOT NULL,
    manager_id INTEGER,

    CONSTRAINT fk_employees_manager
        FOREIGN KEY (manager_id)
        REFERENCES employees(employee_id)
        ON DELETE RESTRICT,

    CONSTRAINT chk_employee_not_own_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);

CREATE INDEX idx_employees_manager_id
    ON employees(manager_id);
```

Each part of the definition serves a specific purpose:

1. **`PRIMARY KEY (employee_id)`** ensures each employee has a distinct ID; PostgreSQL automatically creates a supporting index for the primary key.
2. **`FOREIGN KEY (manager_id) REFERENCES employees(employee_id)`** ensures every non-`NULL` manager ID points to an existing employee **in the same table**.
3. **`manager_id INTEGER` without `NOT NULL`** allows root nodes, such as a CEO with no superior in the system.
4. **`ON DELETE RESTRICT`** blocks deleting an employee while other employees still reference them as manager, preventing accidental loss of subordinate links.
5. **`CHECK (manager_id IS NULL OR manager_id <> employee_id)`** blocks someone from **directly** managing themselves. It **does not** prevent cycles of length two or more nodes.
6. **An index on `manager_id`** speeds up querying direct reports and multi-hop parent-to-child joins. In PostgreSQL, a foreign key **does not automatically create an index on the referencing column**; index creation depends on query and update frequency.

You can use shorthand syntax:

```sql
-- Equivalent in basic meaning to the explicit FK above:
manager_id INTEGER REFERENCES employees(employee_id)
```

This snippet only illustrates inline foreign key declaration; do not paste it verbatim into an already-created table. In the full definition, we name the constraint for readable error messages and explicitly choose the delete behavior.

### 3.1. Adding the FK After the Table Already Exists

If a table already has a `manager_id` column without the constraint, you can add the foreign key:

```sql
-- Standalone example; use only when the constraint does not yet exist:
ALTER TABLE employees
ADD CONSTRAINT fk_employees_manager
FOREIGN KEY (manager_id)
REFERENCES employees(employee_id);
```

For a table with existing data, the DBMS must check that all non-`NULL` manager IDs actually exist. If orphaned rows already exist, adding the constraint will fail. Do not run this illustrative command a second time on the table just created at the start of Section 3, because a constraint with that name already exists.

## 4. Inserting Data Parent-Before-Child

In a straightforward load, insert the root node first and then subsequent child levels so every `INSERT` satisfies the foreign key:

```sql
INSERT INTO employees
    (employee_id, employee_name, job_title, manager_id)
VALUES
    (1, 'Lan', 'CEO', NULL);

INSERT INTO employees
    (employee_id, employee_name, job_title, manager_id)
VALUES
    (2, 'Minh', 'Engineering Director', 1),
    (3, 'Hoa', 'Sales Director', 1);

INSERT INTO employees
    (employee_id, employee_name, job_title, manager_id)
VALUES
    (4, 'An', 'Backend Lead', 2),
    (5, 'Binh', 'QA Lead', 2),
    (8, 'Giang', 'Account Executive', 3);

INSERT INTO employees
    (employee_id, employee_name, job_title, manager_id)
VALUES
    (6, 'Chi', 'Developer', 4),
    (7, 'Dung', 'Developer', 4);
```

Because the foreign key is checked immediately on write under this configuration, inserting a manager must happen before inserting their subordinates. Level-by-level insertion is not strictly mandatory if using deferred constraints or specialized bulk-loading workflows, yet **parent before child** is the clearest approach for learning.

### 4.1. Which Values Are Valid?

Reason about the following operations **given the loaded data**:

```sql
-- Valid: new employee reports to Minh (2).
INSERT INTO employees
    (employee_id, employee_name, job_title, manager_id)
VALUES (9, 'Hanh', 'Engineer', 2);

-- Invalid: no employee has ID 999.
-- INSERT INTO employees
--     (employee_id, employee_name, job_title, manager_id)
-- VALUES (10, 'Khoa', 'Engineer', 999);

-- Invalid: someone claiming to be their own direct manager.
-- INSERT INTO employees
--     (employee_id, employee_name, job_title, manager_id)
-- VALUES (11, 'Linh', 'Engineer', 11);
```

The first statement succeeds because manager 2 exists. The second violates the foreign key, and the third violates the `CHECK` constraint. **To keep the exact eight-employee dataset for subsequent sections**, skip inserting ID 9 or delete that test row before continuing.

## 5. Querying One Level Using a Self JOIN

To display each employee's name alongside their manager's name, join the table to itself using two **aliases** to distinguish the roles:

```sql
SELECT
    e.employee_id,
    e.employee_name AS employee,
    m.employee_name AS manager
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

Main result:

| employee_id | employee | manager |
|---:|---|---|
| 1 | Lan | `NULL` |
| 2 | Minh | Lan |
| 3 | Hoa | Lan |
| 4 | An | Minh |
| 5 | Binh | Minh |
| 6 | Chi | An |
| 7 | Dung | An |
| 8 | Giang | Hoa |

- `e` represents the employee record; `m` represents the manager record—both come from `employees` while playing different roles in the query.
- `LEFT JOIN` retains Lan, whose `manager_id` is `NULL`. With `INNER JOIN`, Lan would be dropped because there is no matching manager row.
- This is a **single-hop join**: the SQL query only finds the **direct** manager, not the manager's manager.

To find employees **reporting directly to Minh**:

```sql
SELECT employee_id, employee_name
FROM employees
WHERE manager_id = 2
ORDER BY employee_id;
-- An (4), Binh (5)
```

To count each manager's **direct** reports, including those with zero direct reports:

```sql
SELECT
    m.employee_id,
    m.employee_name,
    COUNT(e.employee_id) AS direct_report_count
FROM employees AS m
LEFT JOIN employees AS e
    ON e.manager_id = m.employee_id
GROUP BY m.employee_id, m.employee_name
ORDER BY m.employee_id;
```

Here we use `COUNT(e.employee_id)` instead of `COUNT(*)` because with `LEFT JOIN`, someone without direct reports still produces one joined row with `NULL`s on the right; `COUNT(*)` would count that row as 1, whereas `COUNT(e.employee_id)` returns 0.

| Employee | Direct Reports |
|---|---:|
| Lan | 2 |
| Minh | 2 |
| Hoa | 1 |
| An | 2 |
| Binh | 0 |
| Chi | 0 |
| Dung | 0 |
| Giang | 0 |

One level can be queried with a regular self JOIN. To find **all subordinates across multiple levels**, hierarchical traversal is required.

## 6. Querying Multiple Levels with WITH RECURSIVE

Trees can be 2, 5, or dozens of levels deep; you cannot know in advance how many `JOIN`s to write. PostgreSQL supports **recursive common table expressions** (*recursive CTEs*) via `WITH RECURSIVE`: start from an initial *anchor* set of nodes, then repeatedly find the children of the nodes found so far.

### 6.1. Displaying the Entire Tree from Root Nodes

```sql
WITH RECURSIVE org_chart AS (
    -- Anchor: all root nodes.
    SELECT
        employee_id,
        employee_name,
        manager_id,
        0 AS depth,
        ARRAY[employee_id] AS path
    FROM employees
    WHERE manager_id IS NULL

    UNION ALL

    -- Recursive step: find direct reports of each node.
    SELECT
        child.employee_id,
        child.employee_name,
        child.manager_id,
        parent.depth + 1,
        parent.path || child.employee_id
    FROM employees AS child
    JOIN org_chart AS parent
        ON child.manager_id = parent.employee_id
    WHERE NOT (child.employee_id = ANY(parent.path))
)
SELECT
    employee_id,
    manager_id,
    depth,
    REPEAT('  ', depth) || employee_name AS employee_hierarchy
FROM org_chart
ORDER BY path;
```

In PostgreSQL, `ARRAY[employee_id]` creates an array of IDs along the path; the `||` operator appends a child ID to the array. `ORDER BY path` sorts by the path ID sequence so child rows appear grouped beneath their parent branch. `REPEAT('  ', depth)` indents names for readability.

The path-ordered result looks like:

```text
employee_id | manager_id | depth | employee_hierarchy
------------+------------+-------+-------------------------
1           | NULL       | 0     | Lan
2           | 1          | 1     |   Minh
4           | 2          | 2     |     An
6           | 4          | 3     |       Chi
7           | 4          | 3     |       Dung
5           | 2          | 2     |     Binh
3           | 1          | 1     |   Hoa
8           | 3          | 2     |     Giang
```

Explanation of the three key parts:

1. **Anchor:** `WHERE manager_id IS NULL` locates roots (in this dataset, Lan) with `depth = 0`.
2. **Recursive step:** matches `child.manager_id = parent.employee_id`, increments depth by 1, and extends `path`.
3. **Cycle guard:** `WHERE NOT (child.employee_id = ANY(parent.path))` prevents an ID already in the path from reappearing in the same branch, avoiding infinite loops if data contains cycles. It does not replace write-time integrity constraints against cycles.

**Note:** if a group of records forms a cycle that has **no path from a root node**, a traversal starting at `manager_id IS NULL` will **not see that group**. A clean-looking tree output does not prove the entire table is cycle-free.

### 6.2. Getting All Descendants of One Person

Suppose you need everyone in the organization managed by **Minh (2)**, including both direct and indirect reports:

```sql
WITH RECURSIVE subtree AS (
    SELECT
        employee_id,
        employee_name,
        manager_id,
        0 AS depth,
        ARRAY[employee_id] AS path
    FROM employees
    WHERE employee_id = 2

    UNION ALL

    SELECT
        e.employee_id,
        e.employee_name,
        e.manager_id,
        s.depth + 1,
        s.path || e.employee_id
    FROM employees AS e
    JOIN subtree AS s
        ON e.manager_id = s.employee_id
    WHERE NOT (e.employee_id = ANY(s.path))
)
SELECT employee_id, employee_name, depth
FROM subtree
WHERE depth > 0
ORDER BY path;
```

The result is **An (4), Chi (6), Dung (7), Binh (5)** in path order; `depth = 1` are Minh's direct reports, and `depth = 2` are deeper subordinates. `WHERE depth > 0` in the outer query excludes Minh himself, since the anchor is also a row in the CTE.

Unlike filtering `WHERE manager_id = 2` which returns only the two direct reports (An, Binh), the recursive CTE returns the **entire subtree** without needing to know its depth in advance.

### 6.3. Finding the Management Chain Up to the Root

To find **Chi's (6)** chain of managers, reverse the join direction: starting from the current row, follow `manager_id` upward to each manager row.

```sql
WITH RECURSIVE management_chain AS (
    SELECT
        employee_id,
        employee_name,
        manager_id,
        0 AS steps_up,
        ARRAY[employee_id] AS path
    FROM employees
    WHERE employee_id = 6

    UNION ALL

    SELECT
        manager.employee_id,
        manager.employee_name,
        manager.manager_id,
        c.steps_up + 1,
        c.path || manager.employee_id
    FROM management_chain AS c
    JOIN employees AS manager
        ON manager.employee_id = c.manager_id
    WHERE NOT (manager.employee_id = ANY(c.path))
)
SELECT employee_id, employee_name, steps_up
FROM management_chain
WHERE steps_up > 0
ORDER BY steps_up;
```

Result: **An (4) → Minh (2) → Lan (1)**. `steps_up = 1` means direct manager, `steps_up = 2` means second-level manager, and so on. In a valid tree, upon reaching a node with `manager_id IS NULL`, the recursive step finds no further manager row and terminates.

### 6.4. Counting Total Descendants vs. Direct Reports

If you need to count **all subordinates under every person**, you can start a traversal from each employee:

```sql
WITH RECURSIVE reporting AS (
    SELECT
        employee_id AS root_id,
        employee_id,
        ARRAY[employee_id] AS path
    FROM employees

    UNION ALL

    SELECT
        r.root_id,
        e.employee_id,
        r.path || e.employee_id
    FROM reporting AS r
    JOIN employees AS e
        ON e.manager_id = r.employee_id
    WHERE NOT (e.employee_id = ANY(r.path))
)
SELECT
    root_id AS manager_employee_id,
    COUNT(*) - 1 AS total_descendants
FROM reporting
GROUP BY root_id
ORDER BY root_id;
```

For the eight-employee dataset, Lan has **7** descendants; Minh has **4**; Hoa and An have **1** and **2** respectively; leaf nodes have **0**. `COUNT(*) - 1` excludes the anchor row representing the employee themselves. This multi-root traversal can be resource-intensive on large trees; use it for specific reporting needs and benchmark it on realistic data.

## 7. What Self-Referencing Foreign Keys Guarantee—and What They Do Not

This is the most critical point when designing hierarchical data.

| Scenario | Does `FOREIGN KEY` Alone Prevent It? | What Else Is Needed? |
|---|---|---|
| `manager_id` points to a nonexistent ID | **Yes** | Valid foreign key |
| `manager_id` is `NULL` when column is nullable | **Does not block**; this is valid | Business policy defining root nodes |
| An employee points to themselves | **No**; that row's ID exists | `CHECK (manager_id IS NULL OR manager_id <> employee_id)` |
| Cycle A → B → C → A | **No** | Tree/cycle check in a transaction or additional constraint mechanism |
| More than one root node | **No** | Dedicated rule if the system requires strictly one root |
| Depth exceeds a threshold | **No** | Business rule, potentially requiring recursive validation |
| One manager has too many direct reports | **No** | Separate business rule/constraint |

### 7.1. Multi-Node Cycles Can Still Satisfy an FK

Consider the existing data:

```text
Lan (1) → Minh (2) → An (4) → Chi (6)
```

This is the path **from manager down to subordinate**. Now suppose we assign **Chi as Minh's manager**, creating a cycle:

```text
Minh (2) → An (4) → Chi (6) → Minh (2)
```

In the table, links are stored as `child.manager_id = parent.id`:

```text
2.manager_id = 6
4.manager_id = 2
6.manager_id = 4
```

Every manager ID exists; nobody points directly to themselves, so neither **`FOREIGN KEY`** nor `CHECK (manager_id <> employee_id)` catches the three-node cycle. You can demonstrate this inside a transaction and immediately roll it back:

```sql
BEGIN;

-- Only to observe the invalid situation; will NOT COMMIT.
UPDATE employees
SET manager_id = 6
WHERE employee_id = 2;

-- Inspect data/paths if desired.

ROLLBACK;
```

In valid data, each node has at most one parent, and if every parent chain terminates at a root, you have a **forest** (or a single tree if there is only one root). With a cycle, the structure is no longer a valid tree even though it still satisfies the foreign key.

### 7.2. Checking Before Moving a Subtree

Suppose you need to move **Minh (2)** to report to **Chi (6)**. Before updating `manager_id`, check **whether Chi is currently a descendant of Minh**. If so, the update would create a cycle.

```sql
WITH RECURSIVE descendants AS (
    SELECT
        employee_id,
        ARRAY[employee_id] AS path
    FROM employees
    WHERE employee_id = 2

    UNION ALL

    SELECT
        e.employee_id,
        d.path || e.employee_id
    FROM employees AS e
    JOIN descendants AS d
        ON e.manager_id = d.employee_id
    WHERE NOT (e.employee_id = ANY(d.path))
)
SELECT employee_id
FROM descendants
WHERE employee_id = 6;
```

The query returns **6**, proving Chi lies inside Minh's subtree; you must not execute `UPDATE employees SET manager_id = 6 WHERE employee_id = 2`. This is the universal rule when changing a node's parent: **the new parent must not be the node itself or any of its descendants**.

A pre-update check query in application code **is not enough** to guarantee integrity under concurrent access: two transactions could both observe valid states and concurrently write links that together form a cycle. If *acyclicity* is a strict invariant, enforce it at write time—for example, inside a transaction with an appropriate locking/serialization strategy, or via a concurrency-safe trigger/specialized constraint. Do not treat a simple `CHECK` or a read-then-update check as an absolute guarantee.

### 7.3. Checking Whether Existing Data Contains Cycles

When importing data from another system, you can walk **upward through parents from every employee** and flag if any ID reappears on the same path:

```sql
WITH RECURSIVE walk AS (
    SELECT
        employee_id AS start_id,
        employee_id AS current_id,
        manager_id,
        ARRAY[employee_id] AS path,
        FALSE AS has_cycle
    FROM employees

    UNION ALL

    SELECT
        w.start_id,
        parent.employee_id,
        parent.manager_id,
        w.path || parent.employee_id,
        parent.employee_id = ANY(w.path)
    FROM walk AS w
    JOIN employees AS parent
        ON parent.employee_id = w.manager_id
    WHERE NOT w.has_cycle
)
SELECT DISTINCT start_id
FROM walk
WHERE has_cycle
ORDER BY start_id;
```

With the valid dataset from Section 4, this returns **zero rows**. If a cycle exists, the query returns all **starting nodes whose upward path hits a cycle**; a reported `start_id` is not necessarily itself inside the cycle. The condition `WHERE NOT w.has_cycle` halts a branch once a repeated ID is detected, preventing infinite recursion.

This query uses PostgreSQL array types and operators. In other RDBMSs, use that engine's cycle-detection clause or an equivalent method. Cycle-detection queries are **diagnostic** checks; they do not stop another write statement from introducing a cycle after the query finishes.

## 8. Deleting, Updating, and Moving a Hierarchical Branch

A self-referencing foreign key raises a natural question: what happens to subordinates if a manager is deleted? This behavior is governed partly by the foreign key's **referential actions** and partly by business rules.

### 8.1. ON DELETE RESTRICT

In the sample table, the foreign key is defined as:

```sql
FOREIGN KEY (manager_id)
REFERENCES employees(employee_id)
ON DELETE RESTRICT
```

Because An (4) and Binh (5) report to Minh (2), the following command is **invalid**:

```sql
-- Expected foreign key error; do not run unless you want to observe the error.
-- DELETE FROM employees WHERE employee_id = 2;
```

`RESTRICT` prevents deleting a parent row that is still referenced, ensuring child rows cannot accidentally "lose their manager." If the business genuinely needs to remove a manager, you must **handle their subordinates first**.

### 8.2. ON DELETE SET NULL

If the model allows direct reports to automatically become root nodes when their parent is deleted, you can use:

```sql
-- Example alternative schema choice; do not run on a table that already has a different FK.
CONSTRAINT fk_employees_manager
    FOREIGN KEY (manager_id)
    REFERENCES employees(employee_id)
    ON DELETE SET NULL
```

When Minh is deleted, `manager_id` for **An and Binh** becomes `NULL`; however, **Chi and Dung still report to An**. This breaks only one parent–child link; it does not set all descendants' `manager_id` to `NULL`. For `SET NULL` to work, the foreign key column must allow `NULL`.

### 8.3. ON DELETE CASCADE

`ON DELETE CASCADE` automatically deletes referencing child rows when the parent is deleted. In a hierarchy, deletion can **cascade down the entire subtree** across multiple levels. Deleting Minh could wipe out An, Binh, Chi, and Dung. That may make sense for ephemeral data or structures strictly owned by the parent, but it is **very dangerous** for employees, order history, valuable comments, or audit-retained data.

| Policy | Outcome When Deleting a Node with Children | When to Consider |
|---|---|---|
| `RESTRICT` | Rejects deletion while child rows remain | Must explicitly reassign or resolve links before deleting |
| `NO ACTION` | Constraint must be valid at check time; some DBMSs allow deferred checks | Multi-step transaction workflows per DBMS semantics |
| `SET NULL` | Severs link: direct children become roots/parentless | Business allows child rows to exist independently |
| `CASCADE` | Recursively deletes dependent rows | Only when deleting an entire subtree matches business rules and impact is assessed |
| `SET DEFAULT` | Resets foreign key to default | Default must be compatible and valid; does not solve hierarchy reassignment by itself |

In PostgreSQL, `RESTRICT` and `NO ACTION` have similar everyday outcomes, except `NO ACTION` can be deferred when the constraint is declared deferrable, whereas `RESTRICT` cannot be deferred in the same way. Do not swap them carelessly if a workflow updates multiple nodes within one transaction.

### 8.4. Moving a Branch Without Deleting Data

Suppose you move **An (4)** from Minh's team to report to **Hoa (3)**:

```sql
UPDATE employees
SET manager_id = 3
WHERE employee_id = 4;
```

Because Chi (6) and Dung (7) still have `manager_id = 4`, both **move along with An's branch** without having to update every descendant row. After the change:

```text
Lan
├── Minh
│   └── Binh
└── Hoa
    ├── Giang
    └── An
        ├── Chi
        └── Dung
```

Updating a single column highlights a major strength of the adjacency list model: **reparenting a node is simple**. Before executing it, verify that the new parent exists, is not the node being moved, and is not inside that node's descendant subtree.

> To preserve the original data for other queries in this lesson, run the branch-move example inside a transaction and `ROLLBACK`, or reload the sample dataset before proceeding.

```sql
BEGIN;
UPDATE employees SET manager_id = 3 WHERE employee_id = 4;
-- Inspect the tree after reparenting here.
ROLLBACK;
```

## 9. Common Tree Storage Models

A self-referencing foreign key implements an **adjacency list**, which is not the only way to store hierarchical data.

| Model | Storage Approach | Main Advantages | Common Trade-Offs |
|---|---|---|---|
| **Adjacency list** | Each row has `parent_id` referencing the same table's key | Easy to understand, easy to insert and reparent, uses standard FK | Multi-level queries usually require a recursive CTE |
| **Materialized path** | Stores path like `/1/2/4/6/` or a specialized type | Can filter an entire subtree by path prefix | Reparenting requires updating paths of many descendants; format must be maintained |
| **Closure table** | Separate table stores every ancestor–descendant pair and depth | Fast, direct ancestor/descendant queries | Relationship row count grows; inserts/deletes/moves update multiple rows |
| **Nested sets** | Each node stores left/right bounds in the tree traversal | Efficient range queries for whole subtrees | Complex inserts and moves, often updating many nodes |

PostgreSQL also offers extensions such as `ltree` for storing and querying hierarchical paths. These options do not eliminate the need for valid data invariants; they change storage layout, query style, and update cost.

**Start with an adjacency list when** records have a clear direct parent, nodes are added or moved frequently, and multi-level queries can be served by a recursive CTE with an appropriate index. When a system continuously queries huge subtrees, benchmark real workloads before moving to a closure table or materialized path.

### 9.1. When Is the Structure No Longer a Tree?

A simple tree allows each node **at most one parent**. If an entity is allowed to have **multiple parents** (e.g., a topic belonging to multiple categories), a single `parent_id` column cannot capture the relationship. In that case, you typically need an **edge junction table**:

```sql
CREATE TABLE topics (
    topic_id INTEGER PRIMARY KEY,
    topic_name VARCHAR(100) NOT NULL
);

CREATE TABLE topic_relations (
    parent_topic_id INTEGER NOT NULL REFERENCES topics(topic_id),
    child_topic_id INTEGER NOT NULL REFERENCES topics(topic_id),
    PRIMARY KEY (parent_topic_id, child_topic_id),
    CHECK (parent_topic_id <> child_topic_id)
);
```

This is a directed graph model supporting multiple parents. The `CHECK` above only blocks direct self-loops; multi-edge cycles still must be prevented if the graph must be acyclic (*directed acyclic graph*, DAG). Never try to cram a multi-parent model into a single `parent_id` column and lose business relationships.

## 10. Performance and Integrity on Large Trees

### 10.1. Indexing the Parent–Child Edge

Querying direct reports:

```sql
SELECT employee_id
FROM employees
WHERE manager_id = 2;
```

And the recursive step:

```sql
JOIN employees AS child
    ON child.manager_id = parent.employee_id
```

can both benefit from an index on `manager_id`. In PostgreSQL, creating a `FOREIGN KEY` does not automatically index the child-side column, so evaluate it explicitly. An index does not guarantee every query will use it; the optimizer may choose a sequential scan on small tables. On large trees, inspect plans using `EXPLAIN`/`EXPLAIN ANALYZE` in an appropriate environment.

### 10.2. Avoiding Unbounded Traversal from Bad Data

A recursive CTE iterates until the recursive step returns zero rows. If relationships contain a cycle without detection logic, results can grow endlessly or hit resource limits. The examples in this lesson maintain `path` and check `ANY(path)` to stop loops within the same path.

For very large or deep trees, carrying path arrays at every step has memory overhead. You can add an **explicit depth limit** if business rules have a bound, or use the `CYCLE` clause on DBMS versions that support it. Still, a depth limit only protects a single query; **it does not replace validating tree integrity on write**.

### 10.3. Distinguishing Referential Integrity from Tree Integrity

A foreign key guarantees **the parent ID exists**, which is not enough to guarantee **the hierarchy is a valid tree**. If the system enforces rules like "no cycles," "exactly one root per company," or "at most seven levels," model and enforce them separately.

When multiple transactions can reparent nodes concurrently, the write mechanism must prevent two operations from jointly creating a cycle; application-level checks without locking or synchronization are vulnerable to *race conditions*. Some systems use transactional recursive triggers with suitable locking; others funnel hierarchy writes through a serialized service or maintain a consistent closure table. The exact guarantee depends on your DBMS and concurrency architecture.

### 10.4. Business-Driven Deletion and Historical Data

For category trees, deleting an entire branch is sometimes acceptable. For HR or organizational history, deleting an employee can break the ability to audit old reports. You may need:

- `active`/`inactive` status instead of physical deletion.
- A time-ranged management history table to answer "who managed whom" on a past date.
- A workflow to reassign subordinates before retiring a parent record.

These are business decisions; `ON DELETE` is only the mechanism implementing part of that policy.

## 11. Common Mistakes

**"FOREIGN KEY can only point to another table."** False. `employees.manager_id` can reference `employees.employee_id` in the same table.

**"Creating an FK automatically prevents all cycles."** False. An FK only verifies that the referenced ID exists; a three-node cycle still satisfies the FK. `CHECK (manager_id <> employee_id)` only stops direct self-references.

**"Root nodes should have `parent_id = 0`."** Unnecessary and usually wrong: if ID 0 does not exist, the FK rejects it. `NULL` is the standard way to express "no parent" when the column allows missing values.

**"INNER JOIN automatically keeps every node in the tree."** No: a root node with `manager_id IS NULL` has no manager row to match. Use `LEFT JOIN` when roots must be included.

**"COUNT(*) after LEFT JOIN gives 0 when there are no children."** No. The left row is still kept with `NULL` right-side columns; `COUNT(*)` counts it. Use `COUNT(child.employee_id)` or conditional counting.

**"Finding direct reports finds all subordinates."** No: `WHERE manager_id = 2` finds only An and Binh, missing Chi and Dung at deeper levels.

**"ON DELETE CASCADE only deletes direct children."** On a multi-level self-referencing relationship, deletion can propagate down the chain and wipe out an entire subtree. Verify the consequences before choosing that policy.

**"Running a CTE from the root without finding a cycle means the data has no cycles."** False: a disconnected group of nodes locked in a cycle unreachable from any root will be missed. Tree integrity checks should inspect all nodes when needed.

**"Using `NULL` in `manager_id` removes that person from the system."** No. The employee still exists; they simply have no parent manager link in the current model.

## 12. Practice Exercises

### Exercise 1 — Finding Direct Managers

Using the data from Section 4, write a query displaying `employee_name` and `manager_name` for **every employee**. Explain why `LEFT JOIN` is required for Lan to appear.

Hint: join `employees AS e` with `employees AS m` on `e.manager_id = m.employee_id`.

### Exercise 2 — Comparing One Level vs. Multiple Levels

Write two queries:

1. Return Minh's **direct** reports (`employee_id = 2`).
2. Return **all descendants** of Minh, excluding Minh himself, using `WITH RECURSIVE`.

Expected output: query (1) returns **An, Binh**; query (2) returns **An, Binh, Chi, Dung**. Explain why they differ.

### Exercise 3 — Designing a Product Category Tree

Create a `categories` table with `category_id` as primary key, `category_name` as name, and `parent_category_id` as a nullable self-referencing foreign key.

```sql
CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL,
    parent_category_id INTEGER,
    FOREIGN KEY (parent_category_id)
        REFERENCES categories(category_id)
        ON DELETE RESTRICT,
    CHECK (
        parent_category_id IS NULL
        OR parent_category_id <> category_id
    )
);
```

Insert categories `Electronics` (root), `Computers` (child), `Laptops` (grandchild), and `Phones` (child). Write a `WITH RECURSIVE` query displaying the hierarchy path. If you change `Computers`'s parent to `Laptops`, predict what happens and explain why this operation must be blocked even though all IDs exist.

### Exercise 4 — Handling Deletion of an Intermediate Node

Suppose you must retire **An (4)** from the employees table while keeping Chi (6) and Dung (7). Compare three options:

- Reassign Chi and Dung to another valid manager, then delete An once no references remain.
- Use an `ON DELETE SET NULL` design so both become parentless root nodes.
- Use `ON DELETE CASCADE` and analyze why it is dangerous for employee data.

In the sample schema using `RESTRICT`, the first option fits when the organization needs to retain all employees and simply update reporting lines.

### Exercise 5 — Validating Tree Acyclicity

Explain why updating Minh's (2) `manager_id` to Chi (6) creates a loop. Write a recursive query starting from Minh to prove Chi is a descendant of Minh before updating. Then answer: why does a pre-update check in the application require synchronization when multiple transactions can change parents concurrently?

### Exercise 6 — Choosing the Data Model

A learning system has study topics; each topic can belong to **two parent subjects**. Is a single `parent_id` column in the same table sufficient? If not, sketch the `topic_relations(parent_topic_id, child_topic_id)` table with two foreign keys referencing `topics`. State the constraint preventing direct self-links and explain why cycle checks are still needed if the data must form a DAG.

## Conclusion

A **self-referencing foreign key** allows a row to reference another row **in the same table**, modeling parent–child relationships via columns such as `manager_id` or `parent_category_id`. Combining `PRIMARY KEY`, `FOREIGN KEY`, `NULL` for roots, self `JOIN`s, and `WITH RECURSIVE`, you can cleanly store and query single- or multi-level hierarchies.

The key takeaway is that **referential integrity is not the same as tree integrity**. An FK prevents nonexistent parent IDs, whereas acyclicity, branch deletion policies, root-count rules, and hierarchy constraints must be explicitly designed for the business domain. With the right model, consistent update controls, and indexes on foreign key columns, a relational database can reliably manage many common software hierarchies.
