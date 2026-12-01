# Anchor Member, Recursive Member, and Termination Condition

A standard SQL query reads data from existing tables and filters, joins, or aggregates it. However, some problems require **repeating the same rule over the results just found**:

- Starting from a department manager, find direct reports, then find their direct reports, continuing down the entire org chart.
- From a parent category, traverse down through all nested subcategories.
- From a network node, find all nodes reachable across multiple edges.
- Generate a sequence of numbers, consecutive dates, or steps in an iterative calculation.

SQL expresses this with a **recursive query**, typically written as `WITH RECURSIVE`. What matters most is not just the syntax, but the three components that govern the query's meaning and safety:

1. **Anchor member** (*non-recursive term*): produces the initial set of rows.
2. **Recursive member** (*recursive term*): uses the rows just produced to generate new rows.
3. **Termination condition**: ensures an iteration is reached where the recursive member **produces no more rows**.

This lesson belongs to the **Recursive Queries** chapter of Database SQL. The main practical examples use **PostgreSQL**; the final section explains implementation differences on SQL Server, MySQL, SQLite, and Oracle.

## 1. When Should You Use a Recursive Query?

Distinguish between two data shapes:

**Fixed-depth relationships:**

```text
customers → orders → order_items
```

When you know for sure there are only three tables and two join steps, ordinary `JOIN`s are enough.

**Variable-depth relationships:**

```text
Lan
├── Minh
│   ├── Binh
│   │   └── Em
│   └── Chi
└── An
    └── Dung
```

To find all employees reporting under Lan, you cannot know ahead of time whether the hierarchy has 2, 5, or 20 levels. Hardcoding 20 `JOIN`s is both unwieldy and fails to express the true nature of the problem.

A recursive query describes a general rule:

> Start from the root set. From each discovered row, find related rows at the next level. Repeat until no new matching rows are produced.

### 1.1. How Does a Recursive Query Differ from an Application Loop?

In Java, you might use a queue and a `while` loop to traverse a tree. In SQL, you express that as **a single declarative query**. The database chooses the execution plan and manages intermediate result sets.

For the application, the advantage is avoiding a separate `SELECT` round-trip for every level of the tree. However, this **does not automatically guarantee good performance**: a recursive query without a termination condition, encountering a cycle, or generating too many paths can still run for a very long time.

## 2. WITH RECURSIVE Syntax Skeleton

Basic form in PostgreSQL:

```sql
WITH RECURSIVE recursive_cte (column_1, column_2, ...) AS (
    -- Anchor member: does not reference recursive_cte.
    SELECT ...

    UNION ALL

    -- Recursive member: references recursive_cte.
    SELECT ...
    FROM recursive_cte AS previous
    ...
    WHERE ...
)
SELECT ...
FROM recursive_cte;
```

Reading the skeleton above:

- `WITH RECURSIVE` declares a CTE (*common table expression*) capable of referencing its own name.
- `recursive_cte` is the name of the recursive result set.
- The list `(column_1, column_2, ...)` names the columns of the result set; it can be omitted if the DBMS can infer suitable names from the anchor member.
- The **anchor member** runs logically to create the first rows, also called *seed rows*.
- `UNION ALL` combines rows generated across iterations **without automatically deduplicating rows**.
- The **recursive member** must reference the CTE in a valid way. In PostgreSQL, this reference represents the **working set currently being processed in the current iteration**.
- `WHERE` or join conditions in the recursive member typically govern whether traversal continues.
- The outer `SELECT` projects, filters, and orders the result after the CTE has been evaluated.

Visualized as a diagram:

```mermaid
flowchart TD
    A["Anchor member: produces root rows"] --> B["Current working set"]
    B --> C["Recursive member: generates next rows"]
    C --> D{"Are new rows generated?"}
    D -- Yes --> E["Add rows to result and next iteration"]
    E --> B
    D -- No --> F["Stop recursion"]
    F --> G["Outer SELECT: returns result"]
```

**A termination condition in SQL is not necessarily a dedicated keyword.** Repetition stops when the recursive member returns an **empty set**. A `WHERE` predicate, a join key with no remaining matches, a depth limit, or a cycle-detection mechanism can all bring about that state.

## 3. First Example: Generating Numbers from 1 to 5

```sql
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
```

Result:

| `n` |
| ---: |
| 1 |
| 2 |
| 3 |
| 4 |
| 5 |

### 3.1. Identifying the Three Components

**Anchor member:**

```sql
SELECT 1
```

This branch does not reference `numbers`. It generates row `n = 1` to start.

**Recursive member:**

```sql
SELECT n + 1
FROM numbers
WHERE n < 5
```

This branch takes each number from the current set, adds 1, and produces the value for the next iteration.

**Termination condition:**

```sql
WHERE n < 5
```

When an iteration receives `n = 5`, the condition evaluates to false so it does not generate 6. The recursive member returns **0 rows**, and the query stops.

### 3.2. Iteration Trace Table

| Stage | Input row to recursive member | Condition `n < 5` | New row |
| --- | --- | --- | --- |
| Anchor | None | Not applicable | 1 |
| Iteration 1 | 1 | True | 2 |
| Iteration 2 | 2 | True | 3 |
| Iteration 3 | 3 | True | 4 |
| Iteration 4 | 4 | True | 5 |
| Iteration 5 | 5 | False | None → stop |

After each iteration, the accumulated result retains earlier rows, while the **working set** is replaced by the newly generated rows.

### 3.3. An Off-by-One Comparison Operator Shifts the Result by One Row

If you change the condition to:

```sql
WHERE n <= 5
```

then when `n = 5`, the condition is still true and the query generates `6`. Only on the following iteration with `n = 6` does it produce no rows.

The result would then be `1, 2, 3, 4, 5, 6`.

The termination condition must be written based on whether you are checking **the value currently being tested** or **the value about to be generated**. Here, checking `n < 5` before generating `n + 1` ensures the maximum value is exactly 5.

### 3.4. What If the Starting Number Already Exceeds the Limit?

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 10

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 5
)
SELECT n FROM numbers;
```

The result still contains **one row, 10**, because the anchor member generated that row. The condition `n < 5` only prevents **subsequent rows**; it does not remove rows already produced by the anchor member.

If the requirement is "only generate the sequence when the start does not exceed the limit", filter the anchor member as well:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 10
    WHERE 10 <= 5

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 5
)
SELECT n FROM numbers;
```

Now the anchor member is empty, so no recursive iteration produces any rows.

## 4. PostgreSQL Executes Recursion as an Iterative Process

Despite the keyword `RECURSIVE`, PostgreSQL evaluates a recursive CTE via an **iterative algorithm with intermediate working sets** (*working table*), rather than a Java-style recursive function call stack.

Logical model:

1. Evaluate the anchor member; place its rows into both the final result and the **working table**.
2. While the working table is non-empty, evaluate the recursive member with the CTE reference representing the current working table.
3. If `UNION` is used instead of `UNION ALL`, apply the appropriate deduplication rules.
4. Append the new rows to the accumulated result set and populate the **new working table**.
5. Repeat until the new working table is empty.

Illustration for the number sequence:

```text
Accumulated result     Working table
------------------     -------------
[1]                    [1]        ← anchor
[1,2]                  [2]
[1,2,3]                [3]
[1,2,3,4]              [4]
[1,2,3,4,5]            [5]
[1,2,3,4,5]            []         ← stop
```

This diagram explains **result semantics**. Never rely on row output order without `ORDER BY`. Even though some PostgreSQL plans commonly emit rows level by level (resembling breadth-first), SQL makes no guarantee about final presentation order from recursive evaluation.

### 4.1. What Happens If the Anchor Is Empty?

Suppose the query starts from a nonexistent employee ID:

```sql
WITH RECURSIVE roots(n) AS (
    SELECT 1 WHERE FALSE
    UNION ALL
    SELECT n + 1 FROM roots WHERE n < 10
)
SELECT n FROM roots;
```

The anchor member has no rows; the recursive member has no input to generate rows from; the final result is empty.

This is a key rule: **the recursive member does not invent a new starting point** if the anchor produces no seeds.

### 4.2. Multiple Rows in the Anchor

A recursive query is not restricted to a single seed. If the anchor member returns two rows, both become initial inputs.

Example generating separate sequences for two groups:

```sql
WITH RECURSIVE sequences(group_id, n) AS (
    SELECT group_id, 1
    FROM (VALUES (10), (20)) AS g(group_id)

    UNION ALL

    SELECT group_id, n + 1
    FROM sequences
    WHERE n < 3
)
SELECT group_id, n
FROM sequences
ORDER BY group_id, n;
```

Result:

| `group_id` | `n` |
| ---: | ---: |
| 10 | 1 |
| 10 | 2 |
| 10 | 3 |
| 20 | 1 |
| 20 | 2 |
| 20 | 3 |

Both sequences follow the same recursive rule, while carrying `group_id` so their meanings stay separate.

## 5. The Anchor Member Must Identify the Right Starting Point

In practice, the result of a recursive query depends heavily on the **anchor**.

Consider an organizational tree:

```text
Lan (ID 1)
├── Minh (ID 2)
│   ├── Binh (ID 4)
│   │   └── Em (ID 7)
│   └── Chi (ID 5)
└── An (ID 3)
    └── Dung (ID 6)

Giang (ID 8)
└── Hanh (ID 9)
```

Employees Lan and Giang are two separate roots. If the requirement is "all employees under Lan", the anchor must select **Lan**, not all employees or all managers.

### 5.1. Creating the Practice Employee Table

```sql
CREATE TEMP TABLE demo_employees_recursive (
    employee_id INTEGER PRIMARY KEY,
    full_name   TEXT NOT NULL,
    manager_id  INTEGER
        REFERENCES demo_employees_recursive(employee_id)
);

INSERT INTO demo_employees_recursive
    (employee_id, full_name, manager_id)
VALUES
    (1, 'Lan',   NULL),
    (2, 'Minh',  1),
    (3, 'An',    1),
    (4, 'Binh',  2),
    (5, 'Chi',   2),
    (6, 'Dung',  3),
    (7, 'Em',    4),
    (8, 'Giang', NULL),
    (9, 'Hanh',  8);
```

Meaning:

- `employee_id` identifies an employee.
- `manager_id` references the employee's direct manager.
- `manager_id IS NULL` represents an employee with **no manager** in the sample data.
- There are two trees: root `1` and root `8`.

The self-referencing foreign key enforces that `manager_id` must point to an existing employee (or `NULL`), but **it does not automatically prevent management cycles**. A dataset where A manages B and B manages A can still satisfy the foreign key if inserted in an appropriate order or constraint configuration.

### 5.2. Anchoring on a Selected Employee

```sql
WITH RECURSIVE subtree (
    employee_id,
    full_name,
    manager_id,
    depth
) AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.manager_id,
        0 AS depth
    FROM demo_employees_recursive AS e
    WHERE e.employee_id = 1

    UNION ALL

    SELECT
        child.employee_id,
        child.full_name,
        child.manager_id,
        parent.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
)
SELECT employee_id, full_name, depth
FROM subtree
ORDER BY depth, employee_id;
```

Result:

| `employee_id` | Name | `depth` |
| ---: | --- | ---: |
| 1 | Lan | 0 |
| 2 | Minh | 1 |
| 3 | An | 1 |
| 4 | Binh | 2 |
| 5 | Chi | 2 |
| 6 | Dung | 2 |
| 7 | Em | 3 |

Giang and Hanh are absent because they are not in the tree rooted at Lan.

### 5.3. Explaining Each Column of the CTE

The `subtree` CTE returns four columns:

- `employee_id`: current employee ID.
- `full_name`: current employee name.
- `manager_id`: direct manager of the current employee.
- `depth`: edge distance from the starting point; Lan has `depth = 0`.

The anchor member produces `Lan` at depth 0. The recursive member:

```sql
FROM demo_employees_recursive AS child
JOIN subtree AS parent
  ON child.manager_id = parent.employee_id
```

finds people whose `manager_id` equals the `employee_id` of a row **currently being processed**. Those people are added with `depth = parent.depth + 1`.

### 5.4. Iteration Trace Table for the Organizational Tree

| Stage | Employees being processed | New rows |
| --- | --- | --- |
| Anchor | — | Lan (depth 0) |
| Iteration 1 | Lan | Minh, An (depth 1) |
| Iteration 2 | Minh, An | Binh, Chi, Dung (depth 2) |
| Iteration 3 | Binh, Chi, Dung | Em (depth 3) |
| Iteration 4 | Em | None → stop |

On **finite, acyclic tree** data, running out of matching children acts as a **data-driven termination condition**. The example query does not need `WHERE depth < ...` to terminate.

However, that relies on the assumption that the data truly forms an acyclic tree. If the table is modified into a structure with loops, joining alone without a safeguard can lead to a non-terminating query.

## 6. First Type of Termination Condition: No Related Rows Remain

This is the natural stopping mechanism in trees and hierarchical categories:

```sql
SELECT child.employee_id, ...
FROM demo_employees_recursive AS child
JOIN subtree AS parent
  ON child.manager_id = parent.employee_id
```

When an employee has no subordinates, the `JOIN` finds no new `child` rows and stops generating rows for that branch.

A recursive query can expand **multiple branches simultaneously**:

- Minh's branch still has children → continues.
- An's branch still has children → continues.
- Chi's branch has no children → that branch stops on its own.
- The entire query stops only when **none of the active branches produce any new rows**.

### 6.1. Finding the Management Chain in Reverse

For employee Em (ID 7), find Em and then Em's managers up to the root:

```sql
WITH RECURSIVE manager_chain (
    employee_id,
    full_name,
    manager_id,
    distance
) AS (
    SELECT
        e.employee_id,
        e.full_name,
        e.manager_id,
        0
    FROM demo_employees_recursive AS e
    WHERE e.employee_id = 7

    UNION ALL

    SELECT
        manager.employee_id,
        manager.full_name,
        manager.manager_id,
        child.distance + 1
    FROM demo_employees_recursive AS manager
    JOIN manager_chain AS child
      ON manager.employee_id = child.manager_id
)
SELECT employee_id, full_name, distance
FROM manager_chain
ORDER BY distance;
```

Result:

| `distance` | `employee_id` | Name |
| ---: | ---: | --- |
| 0 | 7 | Em |
| 1 | 4 | Binh |
| 2 | 2 | Minh |
| 3 | 1 | Lan |

Upon reaching Lan, `manager_id IS NULL`. The join condition `manager.employee_id = child.manager_id` finds no further manager row, so the query terminates.

**The JOIN direction determines the traversal direction:**

- `child.manager_id = parent.employee_id` → walks **down** to subordinate employees.
- `manager.employee_id = child.manager_id` → walks **up** the management chain.

The anchor member still defines the starting point in both directions.

## 7. Second Type of Termination Condition: Depth Limit

You do not always need to traverse the entire hierarchy. Sometimes you only want two levels below Lan.

```sql
WITH RECURSIVE subtree(employee_id, full_name, depth) AS (
    SELECT employee_id, full_name, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id,
           child.full_name,
           parent.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
    WHERE parent.depth < 2
)
SELECT employee_id, full_name, depth
FROM subtree
ORDER BY depth, employee_id;
```

Result:

| Level | Employees |
| ---: | --- |
| 0 | Lan |
| 1 | Minh, An |
| 2 | Binh, Chi, Dung |

Employee Em (level 3) is not generated.

### 7.1. Why Use `parent.depth < 2`?

The recursive member generates new rows with:

```sql
parent.depth + 1
```

To cap the deepest row at `depth = 2`, allow children to be generated only from rows whose depth is **less than 2**. When rows at depth 2 are processed, the condition is false and no depth-3 rows are produced.

In general, if the anchor has `depth = 0` and you want depths from 0 through `max_depth`:

```sql
WHERE previous.depth < max_depth
```

Of course, `max_depth` must be validated at the application layer. Since the anchor is always produced first, a depth limit of 0 still includes the **anchor row**.

### 7.2. Is Filtering Depth Outside the Same as Stopping Child Generation?

These two forms:

```sql
-- A: stop expansion in the recursive member.
WHERE parent.depth < 2
```

and:

```sql
-- B: let the recursive member go deep, then only display depth <= 2.
SELECT ...
FROM subtree
WHERE depth <= 2;
```

may return the same final rows when the data is a **finite, acyclic tree**, but they differ in amount of work and safety. Form B can still generate all deeper rows before the outer filter discards them; if there is a cycle or combinatorial row explosion, it is not a reliable recursion guard.

**To stop further traversal, place the bounding condition inside the recursive member.**

### 7.3. A Depth Limit Is a Safeguard, Not Proof of Clean Data

A graph with cycles can still generate repeated paths up to `max_depth` before stopping. Thus:

- `depth < N` guarantees a **cap on iterations** when each recursive step increments depth properly.
- It **does not exclude already-visited rows** and does not prove the data is cycle-free.
- With high branching factors, row count can still grow rapidly before reaching N.

In graph problems, you typically combine a **depth limit** with **cycle detection** or appropriate deduplication.

## 8. Third Type of Termination Condition: Data and State Rules

In practice, a query may stop expanding a branch not for lack of child rows, but because of a business rule: "do not traverse through a locked department", "follow only active edges", "stop upon reaching a target node".

### 8.1. Filtering in the Recursive Member Can Prune an Entire Subtree

For example, suppose you want to **avoid traversing through employee Minh (ID 2)**:

```sql
WITH RECURSIVE subtree(employee_id, full_name, depth) AS (
    SELECT employee_id, full_name, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id,
           child.full_name,
           parent.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
    WHERE child.employee_id <> 2
)
SELECT employee_id, full_name, depth
FROM subtree
ORDER BY depth, employee_id;
```

Result: **Lan, An, Dung**.

Because Minh is never added to the working table, the query **cannot pass through Minh** to reach Binh, Chi, and Em. That entire branch is pruned.

### 8.2. Filtering Only in the Outer Query Does Not Prune the Subtree

If the goal is "traverse the whole tree but **hide Minh from display**", filter after traversal:

```sql
WITH RECURSIVE subtree(employee_id, full_name, depth) AS (
    SELECT employee_id, full_name, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id,
           child.full_name,
           parent.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
)
SELECT employee_id, full_name, depth
FROM subtree
WHERE employee_id <> 2
ORDER BY depth, employee_id;
```

Result: **Lan, An, Binh, Chi, Dung, Em**.

Difference:

- Filtering in the recursive member: **does not generate Minh**, so it also never descends into Minh's subtree.
- Filtering in the outer `SELECT`: **still traverses through Minh**, only omitting Minh from the final output.

Choosing where to place the filter is part of **query semantics**, not merely performance tuning.

### 8.3. Stopping When Reaching a Target

Suppose a graph has a target node `'F'` and the rule is "do not expand further from F". You can add a condition in the recursive member:

```sql
WHERE previous.node <> 'F'
```

This allows **node F to still appear in the result** once reached, without generating outgoing steps from it.

If instead you wrote `WHERE edge.to_node <> 'F'`, you would **never add F** to the result. The two conditions mean different things:

- Checking the **current node**: should we continue expanding from this node?
- Checking the **next node**: are we allowed to enter that node?

## 9. UNION ALL and UNION in Recursive Queries

Both keywords can connect the anchor member and the recursive member in PostgreSQL:

```sql
anchor
UNION ALL
recursive_term
```

or:

```sql
anchor
UNION
recursive_term
```

However, they have **different duplicate-handling semantics**.

### 9.1. UNION ALL Keeps All Generated Rows

With `UNION ALL`, every row from the recursive member is added to the result, even if **the exact same tuple of values has already appeared**. This fits when you need to preserve **all paths**, all occurrences, or rows differing by `depth` or `path`.

In a standard organizational tree where every employee has at most one manager, there is normally only one path from a root to each employee. In a multi-path graph, however, the same node can be generated multiple times.

### 9.2. UNION Deduplicates Across All CTE Columns

`UNION` in a recursive CTE removes duplicate rows **within the same iteration and against the accumulated result set** according to set-operator duplicate semantics.

If the CTE stores only `node`:

```sql
WITH RECURSIVE reachable(node) AS (
    SELECT 'A'::text
    UNION
    SELECT e.to_node
    FROM demo_graph_edges AS e
    JOIN reachable AS r
      ON e.from_node = r.node
)
SELECT node FROM reachable;
```

then each node appears at most once in the result, allowing a **reachability query** to terminate on a finite graph even when cycles exist.

However, that only works because the CTE row is identified **solely by node**. If you add `depth` or `path`, the same node at a different depth or along a different path becomes a **distinct row**, so `UNION` can no longer eliminate every revisit to that node.

We will test this with an edge table in the next section.

## 10. Graph Data: Why Are Cycles a Problem?

A management tree has one parent per node, whereas a general graph can have multiple paths to the same node and can contain loops.

Create an edge table:

```sql
CREATE TEMP TABLE demo_graph_edges (
    from_node TEXT NOT NULL,
    to_node   TEXT NOT NULL,
    PRIMARY KEY (from_node, to_node)
);

INSERT INTO demo_graph_edges (from_node, to_node) VALUES
    ('A', 'B'),
    ('A', 'C'),
    ('B', 'D'),
    ('C', 'D'),
    ('C', 'F'),
    ('D', 'E'),
    ('E', 'B');
```

Diagram:

```mermaid
flowchart LR
    A --> B
    A --> C
    B --> D
    C --> D
    C --> F
    D --> E
    E --> B
```

Two points stand out:

1. **Two paths to D**: `A → B → D` and `A → C → D`.
2. **One cycle**: `B → D → E → B`.

If you simply follow edges from A without remembering visited nodes, the branch `B → D → E → B → ...` can loop forever.

### 10.1. Dangerous Query: UNION ALL Without a Termination Condition

The snippet below is **for illustrating the bug only; do not run as-is**:

```sql
-- DO NOT EXECUTE: contains cycle B -> D -> E -> B.
WITH RECURSIVE walk(node) AS (
    SELECT 'A'::text
    UNION ALL
    SELECT e.to_node
    FROM demo_graph_edges AS e
    JOIN walk AS w
      ON e.from_node = w.node
)
SELECT COUNT(*)
FROM walk;
```

From A you can reach B, D, E, and return to B forever. `UNION ALL` preserves every occurrence; the outer `COUNT(*)` must consume the entire result set to count rows, leaving the query with no logical reason to terminate.

Never run an unbounded recursive query on unverified data; it can exhaust CPU, memory, disk, or be killed by resource limits.

### 10.2. Solution A: When You Only Need the Node Set, Use UNION

```sql
WITH RECURSIVE reachable(node) AS (
    SELECT 'A'::text

    UNION

    SELECT e.to_node
    FROM demo_graph_edges AS e
    JOIN reachable AS r
      ON e.from_node = r.node
)
SELECT node
FROM reachable
ORDER BY node;
```

Result:

| `node` |
| --- |
| A |
| B |
| C |
| D |
| E |
| F |

Because the CTE has only a single column `node`, when B is rediscovered via the cycle, the row `('B')` already exists, so `UNION` does not add a duplicate. Eventually no new nodes are generated and the query stops.

**The termination condition here is exhaustion of new nodes under deduplication**, not a `WHERE depth < ...` clause.

This solution answers **"which nodes are reachable from A?"**. It does not answer **"how many distinct paths lead to D?"** because it intentionally collapses multiple occurrences of the same node.

### 10.3. Why Adding Depth to UNION Can Cause Non-Termination

The snippet below should also **not be executed as-is** on a cyclic graph:

```sql
-- DO NOT EXECUTE: UNION does not deduplicate rows while depth keeps increasing.
WITH RECURSIVE reachable(node, depth) AS (
    SELECT 'A'::text, 0

    UNION

    SELECT e.to_node, r.depth + 1
    FROM demo_graph_edges AS e
    JOIN reachable AS r
      ON e.from_node = r.node
)
SELECT node, depth
FROM reachable;
```

Across the cycle:

```text
(B, 1)
(D, 2)
(E, 3)
(B, 4)
(D, 5)
(E, 6)
(B, 7)
...
```

Each row has a **different depth**, so it is not a duplicate across the two columns `(node, depth)`. `UNION` cannot treat `(B,1)` and `(B,4)` as the same row.

**Rule:** Full-row deduplication is not equivalent to **marking a node as visited** if the row includes attributes that change on every iteration.

## 11. Solution B: Tracking the Path to Prevent Cycles

If you need to preserve **distinct paths**, you cannot use `UNION` on the node column alone. Instead, add a `path` column containing the history of nodes visited along **each path**.

```sql
WITH RECURSIVE walk(node, depth, path) AS (
    SELECT
        'A'::text AS node,
        0 AS depth,
        ARRAY['A'::text] AS path

    UNION ALL

    SELECT
        e.to_node,
        w.depth + 1,
        w.path || e.to_node
    FROM demo_graph_edges AS e
    JOIN walk AS w
      ON e.from_node = w.node
    WHERE NOT (e.to_node = ANY(w.path))
      AND w.depth < 5
)
SELECT
    node,
    depth,
    array_to_string(path, ' -> ') AS route
FROM walk
ORDER BY path;
```

Two safeguards work together:

- `NOT (e.to_node = ANY(w.path))`: do not enter a node **already in the current path**, preventing loops along that path.
- `w.depth < 5`: do not generate rows deeper than depth 5, providing a defensive cap.

### 11.1. How Does the Path Column Work?

Suppose one branch currently has:

```text
node = E
depth = 3
path = [A, B, D, E]
```

The edge table has `E → B`. The condition:

```sql
e.to_node = ANY(w.path)
```

checks whether B is already in `[A,B,D,E]`. That evaluates to `TRUE`, so `NOT (...)` becomes `FALSE` and the query **does not regenerate B** on this branch.

Another branch:

```text
path = [A, C, D, E]
```

also has edge `E → B`, but B is **not yet** in this path, so it is allowed to produce:

```text
[A, C, D, E, B]
```

Afterward, edge `B → D` is blocked because D is already in that path.

### 11.2. Sample Generated Paths

| Final `node` | `depth` | `route` |
| --- | ---: | --- |
| A | 0 | A |
| B | 1 | A → B |
| C | 1 | A → C |
| D | 2 | A → B → D |
| D | 2 | A → C → D |
| F | 2 | A → C → F |
| E | 3 | A → B → D → E |
| E | 3 | A → C → D → E |
| B | 4 | A → C → D → E → B |

**Multiple rows share the same node** because distinct paths are preserved. This is the intended behavior of a path-enumeration query, not a duplicate bug to remove.

### 11.3. Cycle Prevention Within a Path vs. "Globally Visited"

The `ANY(path)` condition forbids revisiting a node **within the same path**, but does not forbid two independent paths from reaching the same node. Therefore:

- **Reachable node set** problems: typically use `UNION` on the node or an appropriate visited structure.
- **All simple paths** problems: can use `UNION ALL` + `path` + a check preventing revisiting nodes in the path.
- **Shortest path** problems: require target goals, weights, and different optimal selection strategies; do not assume every `WITH RECURSIVE` path enumeration is an optimal shortest-path algorithm.

The number of **simple paths** in a finite graph can still be enormous (even exponential). Blocking cycles guarantees each path contains no repeated nodes, but does not guarantee low query cost.

### 11.4. NULL in Nodes and ANY Conditions

In the sample graph table, both `from_node` and `to_node` are `NOT NULL`. If a graph allows `NULL` nodes, the expression:

```sql
NOT (e.to_node = ANY(w.path))
```

can evaluate to `UNKNOWN` due to `NULL` comparisons. In that case, you need node identification and duplicate-check rules that handle `NULL` per business semantics rather than applying the condition blindly. In practice, node IDs should normally be `NOT NULL` keys so traversal remains unambiguous.

## 12. The CYCLE Mechanism When Supported by PostgreSQL

Starting in PostgreSQL 14, the `CYCLE` clause for recursive CTEs lets you declare cycle marking without manually writing all the path-array boilerplate.

Example on the sample graph:

```sql
WITH RECURSIVE walk(node, depth) AS (
    SELECT 'A'::text, 0

    UNION ALL

    SELECT e.to_node, w.depth + 1
    FROM demo_graph_edges AS e
    JOIN walk AS w
      ON e.from_node = w.node
)
CYCLE node SET is_cycle USING cycle_path
SELECT
    node,
    depth,
    is_cycle,
    cycle_path
FROM walk
ORDER BY cycle_path;
```

In PostgreSQL, `CYCLE node SET is_cycle USING cycle_path` instructs the engine to track the `node` key along the path and automatically add the flag column `is_cycle` and the tracking column `cycle_path`.

When a path attempts to enter a node already present on that path, the cycle-closing row can be **flagged**, and expansion does not continue from the flagged row. If the interface only wants acyclic paths, filter them out:

```sql
WITH RECURSIVE walk(node, depth) AS (
    SELECT 'A'::text, 0
    UNION ALL
    SELECT e.to_node, w.depth + 1
    FROM demo_graph_edges AS e
    JOIN walk AS w
      ON e.from_node = w.node
)
CYCLE node SET is_cycle USING cycle_path
SELECT node, depth
FROM walk
WHERE NOT is_cycle
ORDER BY depth, node;
```

### 12.1. CYCLE Does Not Mean Automatic Shortest Path

`CYCLE` prevents expanding loops that repeat a key along a path. By default, it does **not**:

- Pick a single path to each node.
- Guarantee the path with the fewest steps.
- Bound the number of simple paths that can be generated.
- Guarantee presentation order without an `ORDER BY`.

Depending on requirements, you may still need a depth limit, state filtering, or a post-traversal aggregation/ranking step.

### 12.2. CYCLE and SEARCH Solve Different Problems

In PostgreSQL 14+, the `SEARCH` clause generates an ordering column for depth-first or breadth-first result presentation. `CYCLE` handles **loop detection**.

A query using `SEARCH` is not automatically protected against cycles. And even when using `CYCLE`, you still need an appropriate `ORDER BY` if you want a specific output order.

When learning, prioritize **defining the anchor, expansion rule, and termination condition correctly**; depth-first/breadth-first presentation comes next.

## 13. An Outer Row Limit Does Not Replace a Termination Condition

A learner might try:

```sql
-- Risky example; do not use as the primary recursion guard.
WITH RECURSIVE numbers(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM numbers
)
SELECT n
FROM numbers
LIMIT 10;
```

In some simple PostgreSQL queries, an outer `LIMIT` can cause the engine to pull only a subset of rows from the CTE, making the statement appear to stop. However, this is **not a reliable termination mechanism**, because:

- An outer `ORDER BY` may force the engine to materialize the entire result before sorting.
- An outer `JOIN` or aggregate may need to consume many or all rows.
- The query may be ported to another DBMS with a different execution strategy.
- The recursive member logic itself still lacks a bound or cycle guard.

Correct approach:

```sql
WITH RECURSIVE numbers(n) AS (
    SELECT 1

    UNION ALL

    SELECT n + 1
    FROM numbers
    WHERE n < 10
)
SELECT n
FROM numbers
ORDER BY n;
```

The limit is placed **inside the recursive member**, so the highest value logically generated is 10.

### 13.1. A Final ORDER BY Does Not Control Traversal Order

```sql
SELECT employee_id, full_name, depth
FROM subtree
ORDER BY depth, employee_id;
```

is a presentation request to sort output rows by depth, then by ID. It **does not control the physical order** in which PostgreSQL expands branches.

Similarly, creating a `path` column and using `ORDER BY path` can make the output look depth-first, but that is **post-generation presentation sorting**. Never draw conclusions about the execution algorithm from unsorted row order.

## 14. Generating Date Sequences with Anchor and Recursive Members

A straightforward application of `WITH RECURSIVE` is generating consecutive dates in a range:

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2025-06-01'

    UNION ALL

    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2025-06-07'
)
SELECT day_value
FROM calendar
ORDER BY day_value;
```

The result contains seven days:

```text
2025-06-01
2025-06-02
2025-06-03
2025-06-04
2025-06-05
2025-06-06
2025-06-07
```

Mechanism:

- The anchor selects `2025-06-01`.
- The recursive term adds one day per iteration via `day_value + 1` (`DATE` + integer in PostgreSQL).
- The condition `day_value < DATE '2025-06-07'` prevents generating June 8.

### 14.1. Parameterizing Start and End Dates

To avoid hardcoded bounds, you can pass the range as parameters with `PREPARE`:

```sql
PREPARE make_calendar(date, date) AS
WITH RECURSIVE calendar(day_value) AS (
    SELECT $1
    WHERE $1 <= $2

    UNION ALL

    SELECT day_value + 1
    FROM calendar
    WHERE day_value < $2
)
SELECT day_value
FROM calendar
ORDER BY day_value;

EXECUTE make_calendar(
    DATE '2025-06-01',
    DATE '2025-06-05'
);

DEALLOCATE make_calendar;
```

Here, the condition in the **anchor** handles the case where the start date is after the end date: zero dates are produced. The condition in the **recursive term** ensures it never exceeds the end date.

In PostgreSQL, `generate_series` is usually shorter and more convenient for simple number or date sequences. `WITH RECURSIVE` remains useful for understanding the mechanics or when generating the next element requires logic more complex than adding one unit.

### 14.2. Do Not Confuse DATE with Timestamp/Timezone

The query uses `DATE` to generate **calendar dates**. If you need to generate `TIMESTAMPTZ` instants across a daylight saving time transition, adding one calendar day and adding exactly 24 elapsed hours can differ. Clarify whether the requirement is based on **local calendar days** or **exact elapsed duration** before choosing the data type and recursive step.

## 15. Recursion Carrying Multiple State Columns: Fibonacci Example

A recursive CTE is not limited to a single `n` column. It can carry **multiple state variables** needed for the next step.

Example generating eight Fibonacci values, from step 0 to step 7:

```sql
WITH RECURSIVE fibonacci (
    step_no,
    current_value,
    next_value
) AS (
    SELECT
        0,
        0::bigint,
        1::bigint

    UNION ALL

    SELECT
        step_no + 1,
        next_value,
        current_value + next_value
    FROM fibonacci
    WHERE step_no < 7
)
SELECT step_no, current_value AS fibonacci_number
FROM fibonacci
ORDER BY step_no;
```

Result:

| `step_no` | `fibonacci_number` |
| ---: | ---: |
| 0 | 0 |
| 1 | 1 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 5 |
| 6 | 8 |
| 7 | 13 |

Explanation:

- The anchor stores three state columns: step 0, current value 0, next value 1.
- The recursive term shifts state from `(current, next)` to `(next, current+next)`.
- `WHERE step_no < 7` limits the number of transitions.
- Each iteration produces a new row whose current value is a Fibonacci number.

### 15.1. Which Variable Should the Termination Condition Check?

In this example, if you stop with:

```sql
WHERE current_value < 10
```

the meaning changes to "continue while the current number is less than 10", rather than "generate exactly eight numbers". It may even generate one extra value above the threshold because it tests the **old state** before producing the **new state**.

Before writing the termination condition, determine whether the problem asks for:

- **Exactly N steps** → use a step counter `step_no`.
- **Until a value reaches a threshold** → use a condition on the value, watching the boundary carefully.
- **Until no related rows remain** → rely on the JOIN result.
- **Until revisiting a previously seen state** → use cycle detection or appropriate deduplication.

### 15.2. Arithmetic Overflow

The `BIGINT` type has a finite range. For a sufficiently long Fibonacci sequence, `current_value + next_value` can overflow and raise an error. Limiting the step count here also keeps the example safe.

A query needing a longer sequence requires a suitable type such as `NUMERIC`, while still accounting for large-number arithmetic costs. **A logical termination condition does not replace data type and resource planning.**

## 16. Multi-Branch Expansion: From Trees to Graphs

In an organizational tree, each parent row can generate **0, 1, or many child rows**. In a graph, a node can also have many outgoing edges.

This makes row growth behave differently from a linear sequence. In `1 → 2 → 3`, each iteration normally produces **one** row. In a multi-branch tree:

```text
Depth 0:              1 node
Depth 1:              3 nodes
Depth 2:              9 nodes
Depth 3:             27 nodes
...
```

If each node averages three children without duplicates, the row count per level can grow as `3^depth` until branches terminate.

### 16.1. Depth Limits Alone Are Not Enough to Bound Row Count

With a max depth of 8 and a high branching factor, a query can still generate an enormous number of rows before stopping. Therefore, consider:

- Is the anchor scope too broad?
- Does the edge table have an index on the join column?
- Do you need **all paths** or **each node once**?
- Can you filter additional relationships or states at each step?
- Should results be aggregated by level instead of outputting every path?

**A depth limit caps the number of iterations, not the number of rows generated per iteration.**

### 16.2. Multi-Path Data Can Legitimately Produce Duplicate Nodes

In a graph:

```text
A → B → D
 \→ C → D
```

`D` is reached via two distinct paths. If the query is meant to **enumerate paths**, two rows for D with different `path` values are valid output. If the query is meant to **count reachable nodes**, D should only be counted once by node ID.

A common mistake is adding `DISTINCT` to the outer `SELECT` and thinking the loop is fixed. An outer `DISTINCT` only deduplicates **after the input set has already been generated**; it does not stop recursion from continuing.

## 17. Parameterizing Depth Limits and Protecting Queries

Suppose a Java application displays an org chart, letting users choose a root employee and how many levels to expand.

You can prepare a PostgreSQL query with two parameters:

```sql
PREPARE employee_subtree(integer, integer) AS
WITH RECURSIVE subtree(
    employee_id,
    full_name,
    depth,
    path
) AS (
    SELECT
        e.employee_id,
        e.full_name,
        0,
        ARRAY[e.employee_id]::integer[]
    FROM demo_employees_recursive AS e
    WHERE e.employee_id = $1

    UNION ALL

    SELECT
        child.employee_id,
        child.full_name,
        parent.depth + 1,
        parent.path || child.employee_id
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
    WHERE parent.depth < $2
      AND NOT (child.employee_id = ANY(parent.path))
)
SELECT
    employee_id,
    full_name,
    depth,
    array_to_string(path, ' -> ') AS id_path
FROM subtree
ORDER BY path;

EXECUTE employee_subtree(1, 2);

DEALLOCATE employee_subtree;
```

With arguments `(1, 2)`, the result includes Lan at level 0, Minh/An at level 1, and Binh/Chi/Dung at level 2.

### 17.1. Input Validation Rules

At the application layer, validate:

- Is `root_id` within the scope of data the user is authorized to view?
- Is `max_depth` a non-negative integer within a reasonable upper bound?
- If the anchor does not exist, does the application handle **0 result rows** cleanly?
- Should there be a limit on node/path count or execution time?
- Are relationships in the table guaranteed cycle-free, or are `path`/`CYCLE` needed for self-protection?

Using a prepared statement binds parameters instead of concatenating raw input strings into SQL. However, **parameterization does not replace access control** or resource limits.

### 17.2. Resource Limits on the PostgreSQL Side

In production environments, alongside termination conditions, you can enforce execution time policies such as an appropriate `statement_timeout` for the session or query.

Example inside a test transaction:

```sql
BEGIN;

SET LOCAL statement_timeout = '2s';

WITH RECURSIVE numbers(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM numbers WHERE n < 1000
)
SELECT COUNT(*) FROM numbers;

COMMIT;
```

Here, `statement_timeout` acts as an **execution-time safety net**, not a substitute for a termination condition. In real systems, the timeout threshold should reflect operational policy rather than blindly copying a test value for every report.

## 18. Separating Termination Conditions from Display Filters

Sometimes a query has multiple predicates that should be clearly separated for easier review.

For example: "Find employees in Lan's tree, up to 3 levels deep, but only display subordinates (exclude Lan)."

```sql
WITH RECURSIVE subtree(employee_id, full_name, depth) AS (
    SELECT employee_id, full_name, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id,
           child.full_name,
           parent.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
    WHERE parent.depth < 3
)
SELECT employee_id, full_name, depth
FROM subtree
WHERE depth > 0
ORDER BY depth, employee_id;
```

The two conditions have distinct roles:

- `parent.depth < 3` in the recursive member **controls when expansion stops**.
- `depth > 0` in the outer query **removes the root row from displayed output**.

Lan must still be generated by the anchor as the starting point, even though the UI only displays subordinates.

### 18.1. Stopping at a Limit Does Not Mean the Data Ends There

If the result stops at depth 2 because of `depth < 2`, readers **must not infer** that level-2 employees are true leaf nodes. They may still have levels 3, 4, ... underneath, simply cut off by the cap.

If an API needs a `has_more_children` flag, check it separately:

```sql
WITH RECURSIVE subtree(employee_id, full_name, depth) AS (
    SELECT employee_id, full_name, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id,
           child.full_name,
           parent.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
    WHERE parent.depth < 2
)
SELECT
    s.employee_id,
    s.full_name,
    s.depth,
    EXISTS (
        SELECT 1
        FROM demo_employees_recursive AS child
        WHERE child.manager_id = s.employee_id
    ) AS has_direct_reports
FROM subtree AS s
ORDER BY s.depth, s.employee_id;
```

With max depth 2, Binh has `has_direct_reports = TRUE` because Em exists at level 3, even though Em is not in the returned subtree. That allows the UI to render an "expand" button rather than treating Binh as a leaf.

## 19. Column Structure, Data Types, and Syntax Restrictions

In PostgreSQL, the two branches connected by `UNION ALL` or `UNION` must return the same **number of columns**, and their data types must be compatible.

### 19.1. The Anchor Determines Column Types, So CAST Explicitly

Example with a string path:

```sql
WITH RECURSIVE labels(label, depth) AS (
    SELECT 'root'::text, 0

    UNION ALL

    SELECT label || ' -> child', depth + 1
    FROM labels
    WHERE depth < 2
)
SELECT label, depth FROM labels;
```

`'root'::text` gives the `label` column an explicit `TEXT` type, compatible with string concatenation in the recursive member.

For an array `path`:

```sql
ARRAY[e.employee_id]::integer[]
```

makes the element type explicit. In other DBMSs, fixed-length string types in the anchor may require a `CAST` wide enough to hold the longer concatenated strings built in the recursive member.

### 19.2. Both Branches Must Preserve the Same Column Meaning

If the anchor member returns:

```text
(employee_id, manager_id, depth)
```

then the recursive member must return **the exact same columns in the same positions with the same meanings**. Accidentally swapping `manager_id` and `employee_id` in the recursive member may still pass type checking because both are integers, yet produce wrong results and wrong joins.

Naming CTE columns explicitly and placing each expression on its own line helps avoid this mistake.

### 19.3. Restrictions on Referencing the CTE in the Recursive Term

PostgreSQL does not allow arbitrary multiple recursive references or placing a recursive reference in every kind of query clause. Some operations, such as direct aggregates inside the recursive term, are also restricted.

If you need to count nodes per level, a simple approach is to **traverse first, then aggregate in the outer query**:

```sql
WITH RECURSIVE subtree(employee_id, depth) AS (
    SELECT employee_id, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id, parent.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS parent
      ON child.manager_id = parent.employee_id
)
SELECT depth, COUNT(*) AS people_at_depth
FROM subtree
GROUP BY depth
ORDER BY depth;
```

Result:

| `depth` | `people_at_depth` |
| ---: | ---: |
| 0 | 1 |
| 1 | 2 |
| 2 | 3 |
| 3 | 1 |

The recursive part is solely responsible for **generating the rows at each level**; the outer aggregation receives the generated set and counts people per level.

## 20. Common Mistakes That Make Queries Wrong or Non-Terminating

| Scenario | Symptom | How to fix |
| --- | --- | --- |
| Anchor selects wrong root | Extra unrelated trees or missing target tree | Verify seed key and scope |
| Anchor returns no rows | Empty result | Check seed filter and access permissions |
| Recursive member references CTE incorrectly | Query fails to expand levels or errors out | Check alias and join keys |
| Join direction reversed | Walks up to ancestors instead of down to children, or vice versa | Verify parent/child key direction |
| Forgetting `WHERE n < max` in number sequence | Runs endlessly until hitting error/resource limit | Place bounding condition in recursive term |
| Using `n <= max` before `n + 1` | Generates one extra value past the limit | Check boundary off-by-one case |
| Putting `WHERE depth <= N` only in outer query | May still expand too deeply before filtering | Stop with `parent.depth < N` inside |
| `UNION ALL` on a cyclic graph | Infinite loop or row explosion | Add cycle guard, depth limit, or consider `UNION` on node |
| Using `UNION` when CTE has changing `depth` | Rows for same node still differ in depth | Use visited path/`CYCLE` or keep node only if allowed |
| Adding `DISTINCT` in outer query | Does not stop recursive member from generating duplicates | Prevent duplicates inside expansion logic |
| Filtering an intermediate node inside recursion | Loses the entire subtree under that node | Distinguish pruning from display filtering |
| Using outer `LIMIT` to "fix" a loop | Only stops in specific plans | Termination condition must live in recursive term or `CYCLE` |
| Confusing node count with path count | One node appears multiple times in a graph | Define the grain: node vs. path |
| Confusing final `ORDER BY` with execution order | Relies on unguaranteed evaluation order | Use `ORDER BY` only for deterministic presentation |
| Anchor column type too narrow | Cast error or truncation on string concatenation | `CAST` to suitable type and width |
| Depth limit too high on high-fanout graph | Heavy resource usage despite terminating | Combine early filtering, path control, timeout, and plan analysis |

## 21. Performance: Semantically Correct Recursion Can Still Be Slow

The two main factors are **the cost of finding the next rows** and **the number of rows generated across iterations**.

### 21.1. Index on the Join Key

In the organizational tree query:

```sql
FROM demo_employees_recursive AS child
JOIN subtree AS parent
  ON child.manager_id = parent.employee_id
```

we look up `child` rows by `manager_id`. An index on this column helps when the employee table is large:

```sql
CREATE INDEX idx_demo_employees_manager
ON demo_employees_recursive (manager_id);
```

The primary key `employee_id` is indexed, but it does not automatically create an index on `manager_id` in every DBMS. Therefore, choose indexes based on the traversal direction.

For the graph:

```sql
JOIN walk AS w ON e.from_node = w.node
```

an index on `demo_graph_edges(from_node)` is generally helpful for finding outgoing edges. In our sample table, the composite primary key `(from_node, to_node)` already provides an index that can support lookups on the leading column `from_node`.

### 21.2. Do Not Use EXPLAIN as a Substitute for Verifying Termination

In PostgreSQL:

```sql
EXPLAIN
WITH RECURSIVE subtree(employee_id, depth) AS (
    SELECT employee_id, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id, p.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS p
      ON child.manager_id = p.employee_id
    WHERE p.depth < 3
)
SELECT * FROM subtree;
```

`EXPLAIN` shows the estimated plan, which may display nodes such as `Recursive Union` and `WorkTable Scan`. It does not prove the data is cycle-free or that your termination logic is correct.

`EXPLAIN ANALYZE` actually executes the query; use it only once termination conditions and scale are properly controlled. Never run `EXPLAIN ANALYZE` on an intentionally unbounded recursive example.

### 21.3. When Should You Use Another Approach?

- **Simple date/number sequences in PostgreSQL**: `generate_series` is usually easier to read.
- **Very large trees queried frequently**: consider a closure table, materialized path, `ltree` (PostgreSQL extension), or a data model optimized for hierarchical reads.
- **Shortest paths on large graphs**: you may need specialized algorithms or a DBMS/extension with dedicated graph features.
- **Multi-level permission checks**: bound the scope, guard against cycles, and ensure inheritance from parent to child matches business rules.

`WITH RECURSIVE` is a powerful tool for expressing iterative relationships, though it is not automatically optimal for every graph problem.

## 22. Differences Across SQL Database Management Systems

The concepts of anchor, recursive member, and stopping when no new rows appear exist across many DBMSs, though syntax and limits differ.

### 22.1. PostgreSQL

PostgreSQL uses `WITH RECURSIVE` and supports both `UNION` and `UNION ALL` in valid recursive structures.

```sql
WITH RECURSIVE nums(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM nums WHERE n < 5
)
SELECT n FROM nums ORDER BY n;
```

PostgreSQL has supported `SEARCH`/`CYCLE` in recursive CTEs since version 14. There is no `OPTION (MAXRECURSION N)` syntax like SQL Server; depth conditions, path/`CYCLE`, and resource limits must be designed explicitly.

### 22.2. SQL Server

SQL Server writes recursive CTEs using `WITH` (without the `RECURSIVE` keyword), typically combining the anchor and recursive branches with `UNION ALL`.

```sql
-- SQL Server:
WITH nums(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM nums
    WHERE n < 5
)
SELECT n
FROM nums
ORDER BY n
OPTION (MAXRECURSION 100);
```

`MAXRECURSION` is a statement-level cap on recursion depth, **not a substitute for a logical termination condition**. In SQL Server, the default recursion limit is 100 unless changed via the hint; `MAXRECURSION 0` removes that specific cap, so never use it blindly on data that may contain cycles.

SQL Server imposes specific restrictions on operations allowed inside the recursive member; do not assume every PostgreSQL snippet ports verbatim.

### 22.3. MySQL

MySQL 8.0+ supports `WITH RECURSIVE`:

```sql
-- MySQL 8.0+:
WITH RECURSIVE nums(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1
    FROM nums
    WHERE n < 5
)
SELECT n
FROM nums
ORDER BY n;
```

MySQL enforces a depth cap via configuration such as `cte_max_recursion_depth`; the exact threshold depends on version and system configuration. For string path columns, MySQL infers types and lengths from the anchor, so an explicit `CAST` with sufficient width is often needed.

Do not treat a configuration limit as a business termination condition. Raising the cap to run a cyclic query without cycle protection is still logically broken.

### 22.4. SQLite

SQLite supports `WITH RECURSIVE` in modern versions:

```sql
-- SQLite:
WITH RECURSIVE nums(n) AS (
    VALUES (1)
    UNION ALL
    SELECT n + 1
    FROM nums
    WHERE n < 5
)
SELECT n FROM nums ORDER BY n;
```

SQLite has its own rules for the recursive term, statement restrictions, and how `ORDER BY`/`LIMIT` may appear inside the recursive branch. Do not copy PostgreSQL `ARRAY[...]` or `CYCLE` techniques directly to SQLite, as SQLite lacks that exact syntax.

### 22.5. Oracle Database

Oracle supports traditional hierarchical queries via `START WITH ... CONNECT BY` as well as recursive subquery factoring via `WITH`, whose syntax differs from PostgreSQL's `WITH RECURSIVE`.

Conceptual example using Oracle hierarchical syntax:

```sql
-- Oracle, assuming table employees has employee_id/manager_id.
SELECT employee_id, manager_id, LEVEL
FROM employees
START WITH employee_id = 1
CONNECT BY NOCYCLE PRIOR employee_id = manager_id;
```

In this construct:

- `START WITH` selects the **starting point**.
- `CONNECT BY` describes the relationship from the current level to the next level.
- `NOCYCLE` helps avoid errors from cyclic relationships in the hierarchical structure.

This is **not** a keyword-by-keyword translation of `WITH RECURSIVE`; understand Oracle's syntax and behavior for your specific version.

### 22.6. Quick Comparison Table

| DBMS | Common syntax | Limits/cycle guards to remember |
| --- | --- | --- |
| PostgreSQL | `WITH RECURSIVE` | Termination condition in recursive term; `CYCLE` from v14; timeout |
| SQL Server | `WITH cte AS (...)` | `OPTION (MAXRECURSION N)`, recursive member restrictions |
| MySQL 8.0+ | `WITH RECURSIVE` | `cte_max_recursion_depth`, anchor column type inference |
| SQLite | `WITH RECURSIVE` | Specific rules on recursive term and expressions |
| Oracle | Recursive `WITH` or `CONNECT BY` | `CYCLE`/`NOCYCLE` depending on construct and version |

When migrating between systems, verify **syntax**, **data types**, **depth limits**, **cycle detection**, and **supported features** for the target version.

## 23. Practice Exercises with Suggested Answers

Exercises use `demo_employees_recursive` and `demo_graph_edges` created in sections 5 and 10, unless other data is specified.

### Exercise 1 — Generate the Sequence 2, 3, 4, 5, 6

Write an anchor and recursive member with a clear termination condition.

**Answer:**

```sql
WITH RECURSIVE seq(n) AS (
    SELECT 2
    UNION ALL
    SELECT n + 1 FROM seq WHERE n < 6
)
SELECT n FROM seq ORDER BY n;
```

Result: `2, 3, 4, 5, 6`.

### Exercise 2 — Off-by-One Condition

```sql
WITH RECURSIVE seq(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM seq WHERE n <= 4
)
SELECT n FROM seq ORDER BY n;
```

**Answer:** `1,2,3,4,5`. When `n = 4`, the recursive member still generates 5.

### Exercise 3 — Anchor Finds No Rows

```sql
WITH RECURSIVE subtree(employee_id) AS (
    SELECT employee_id
    FROM demo_employees_recursive
    WHERE employee_id = 999

    UNION ALL

    SELECT child.employee_id
    FROM demo_employees_recursive AS child
    JOIN subtree AS p
      ON child.manager_id = p.employee_id
)
SELECT employee_id FROM subtree;
```

**Answer:** 0 rows. With no seed row, no recursive iteration generates new rows.

### Exercise 4 — All Subordinates Under Lan

```sql
WITH RECURSIVE subtree(employee_id) AS (
    SELECT employee_id
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id
    FROM demo_employees_recursive AS child
    JOIN subtree AS p
      ON child.manager_id = p.employee_id
)
SELECT employee_id FROM subtree ORDER BY employee_id;
```

**Answer:** `1,2,3,4,5,6,7`. The result includes Lan as well because the root row is generated by the anchor.

### Exercise 5 — Display Only Subordinates, Not the Root

How can you keep descending through all levels while excluding Lan from the output?

**Answer:** Keep Lan as the anchor, traverse the entire tree, then filter `WHERE employee_id <> 1` or `WHERE depth > 0` in the outer query. Do not remove Lan from the anchor.

### Exercise 6 — Count Employees Per Level

```sql
WITH RECURSIVE subtree(employee_id, depth) AS (
    SELECT employee_id, 0
    FROM demo_employees_recursive
    WHERE employee_id = 1

    UNION ALL

    SELECT child.employee_id, p.depth + 1
    FROM demo_employees_recursive AS child
    JOIN subtree AS p
      ON child.manager_id = p.employee_id
)
SELECT depth, COUNT(*) AS person_count
FROM subtree
GROUP BY depth
ORDER BY depth;
```

**Answer:** Depth 0: 1 person; depth 1: 2; depth 2: 3; depth 3: 1.

### Exercise 7 — Limit to Exactly Two Levels Under Lan

Which condition should be added to the recursive member to include only depths 0, 1, and 2?

**Answer:**

```sql
WHERE p.depth < 2
```

Place it on the currently processed row `p`, not in the outer `SELECT`. The result excludes Em at depth 3.

### Exercise 8 — Find Em's Ancestors

Predict the management chain starting from Em and walking upward.

**Answer:** Em (7, distance 0), Binh (4, 1), Minh (2, 2), Lan (1, 3). The recursive member must join `manager.employee_id = current.manager_id`.

### Exercise 9 — Two Roots

```sql
WITH RECURSIVE forest(employee_id, depth) AS (
    SELECT employee_id, 0
    FROM demo_employees_recursive
    WHERE manager_id IS NULL

    UNION ALL

    SELECT child.employee_id, p.depth + 1
    FROM demo_employees_recursive AS child
    JOIN forest AS p
      ON child.manager_id = p.employee_id
)
SELECT employee_id, depth FROM forest
ORDER BY employee_id;
```

**Answer:** All **9 employees** across both trees. Lan and Giang are the two seeds at depth 0.

### Exercise 10 — Preventing Cycles with UNION on Node

Given graph `demo_graph_edges` with cycle B–D–E–B:

```sql
WITH RECURSIVE reachable(node) AS (
    SELECT 'A'::text
    UNION
    SELECT e.to_node
    FROM demo_graph_edges AS e
    JOIN reachable AS r
      ON e.from_node = r.node
)
SELECT node FROM reachable ORDER BY node;
```

**Answer:** `A,B,C,D,E,F`, each node once. `UNION` prevents regenerating duplicate rows **on node**.

### Exercise 11 — Why Is UNION Insufficient When Depth Is Included?

```sql
WITH RECURSIVE walk(node, depth) AS (
    SELECT 'A'::text, 0
    UNION
    SELECT e.to_node, w.depth + 1
    FROM demo_graph_edges AS e
    JOIN walk AS w
      ON e.from_node = w.node
)
SELECT * FROM walk;
```

**Answer:** Risk of non-termination on a cyclic graph because `(B,1)` and `(B,4)` are distinct rows. **Do not run as-is.** Use visited path/`CYCLE`, a depth limit, or change the result model to a node set if semantically valid.

### Exercise 12 — How Many Times Does Node D Appear in Graph Paths?

Using the `walk` query with `path` and loop prevention from section 11.

**Answer:** `D` appears on **two paths**: `A → B → D` and `A → C → D`. They are two rows with distinct `path` values, not a duplication error.

### Exercise 13 — Pruning Minh's Branch

If the recursive term includes:

```sql
WHERE child.employee_id <> 2
```

when traversing from Lan, who disappears?

**Answer:** Minh (2) along with descendants Binh (4), Chi (5), and Em (7). The result keeps Lan (1), An (3), and Dung (6). The filter **pruned** Minh's subtree.

### Exercise 14 — Outer Filter vs. Pruning

If the whole tree is traversed and the outer `SELECT` writes:

```sql
WHERE employee_id <> 2
```

who remains in the result?

**Answer:** Lan, An, Binh, Chi, Dung, Em. Minh is hidden, but Minh's descendants remain because recursion still passed through Minh.

### Exercise 15 — Generate Seven Consecutive Days

Write a query generating dates from June 1 to June 7, 2025, inclusive.

**Answer:**

```sql
WITH RECURSIVE calendar(day_value) AS (
    SELECT DATE '2025-06-01'
    UNION ALL
    SELECT day_value + 1
    FROM calendar
    WHERE day_value < DATE '2025-06-07'
)
SELECT day_value FROM calendar ORDER BY day_value;
```

The result has 7 rows, from 2025-06-01 to 2025-06-07.

### Exercise 16 — Fibonacci with State

In the Fibonacci example, why must the recursive term carry both `current_value` and `next_value`?

**Answer:** The next value equals the sum of **two consecutive values**. Keeping state `(current, next)` lets each iteration produce `(next, current+next)` without scanning back through earlier results.

### Exercise 17 — Can an Outer LIMIT Rescue an Infinite Query?

A looping query has no termination condition, but the outer query has `LIMIT 10`. Is it considered safe?

**Answer:** No. Some simple PostgreSQL plans may only fetch 10 rows, but an outer `ORDER BY`, `JOIN`, or aggregate can force evaluating the whole result and cause the query to run indefinitely. You need a termination condition inside the recursive term or real cycle protection.

### Exercise 18 — Checking Whether a Node Still Has Children After Depth Pruning

Binh chooses `max_depth = 2` and sees Binh at depth 2. Can you conclude Binh is a leaf node?

**Answer:** No. Binh still has employee Em at depth 3. The query simply **stopped expanding deeper**, rather than proving Binh has no further descendants. Use an `EXISTS` check for direct reports if the UI needs an expand indicator.

## 24. Design Process for Recursive Queries

When tackling a multi-level relationship problem, follow this sequence:

1. **Define what one result row represents.** A unique node, a tree occurrence, a path, or an arithmetic state?
2. **Choose the exact anchor member.** One root or multiple roots? Is an empty anchor allowed? Should access control filter the seed?
3. **Define the transition rule to the next step.** Walking down via `child.parent_id = current.id`, walking up via `parent.id = current.parent_id`, or following graph edges?
4. **Align the CTE state columns.** ID, depth, path, accumulated values, or variables needed for the next step; both branches must return compatible types.
5. **Write the problem-specific termination condition.** No matching rows left, max value reached, depth limit hit, target node reached, or avoiding visited nodes?
6. **Check whether cycles can occur.** General graphs, corrupted manager links, or many-to-many relationships all need appropriate safeguards.
7. **Choose `UNION ALL` or `UNION` intentionally.** Preserve all paths or only distinct nodes? Remember that changing `depth`/`path` makes every step a distinct row.
8. **Separate stopping conditions from display filters.** Filtering in the recursive term prunes entire branches; outer filtering only hides already-found rows.
9. **Validate with small test cases.** Test zero children, one child, multiple children, multiple roots, and a cycle; trace iterations in a table to predict output.
10. **Add explicit display ordering.** `ORDER BY depth, id` or `ORDER BY path` as needed; never rely on unguaranteed emission order.
11. **Protect resources.** Validate depth bounds, control path explosion, set timeouts, and index join keys.
12. **Measure performance once semantics are right.** Inspect execution plans and consider alternative models if hierarchical queries are huge or called very frequently.

In summary, **the anchor member determines where traversal starts**, **the recursive member determines how traversal advances**, and **the termination condition determines when no new rows are produced**. Mastering these three components—along with the differences between `UNION ALL`, `UNION`, and cycle detection—lets you write semantically accurate `WITH RECURSIVE` queries, bound search scope, and avoid infinite loops on real-world data.
