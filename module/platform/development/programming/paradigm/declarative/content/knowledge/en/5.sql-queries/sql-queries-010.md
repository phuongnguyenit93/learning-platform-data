# Recursive Queries and Conditions Controlling Result Expansion

Many SQL queries simply read and filter an existing set of rows. Yet there are questions where the desired data is formed across multiple consecutive steps: finding all employees under a manager, determining dependencies of a software package, finding reachable nodes in a graph, or exploding a bill of materials into subcomponents.

When relationship depth is not fixed, writing multiple nested `JOIN`s for each level becomes hard to maintain and fails to accommodate varying depths. **Recursive queries** allow a query to use its own output to expand results in the next round. In modern SQL, the common way to write this is a *recursive common table expression* (recursive CTE).

Recursion lets queries explore multi-level relationships, yet it also raises questions about stopping points, cycles, result volume, and cost. A sound recursive query clearly defines the starting data, expansion rule, stopping condition, and allowed exploration scope.

## 1. Why Do We Need Recursive Queries?

Suppose an `employees` table stores management relationships:

| employee_id | employee_name | manager_id |
|---|---|---|
| 10 | Lan | NULL |
| 11 | Minh | 10 |
| 12 | Hoa | 10 |
| 13 | Nam | 11 |
| 14 | An | 13 |

To find employees reporting directly to Lan, a simple join suffices. However, to find all levels beneath Lan, we must follow the `manager_id` relationship repeatedly:

- Minh and Hoa report directly to Lan.
- Nam reports to Minh.
- An reports to Nam.

Depth might be two levels, ten levels, or vary with the data. A recursive query describes the general rule: start from the employee under consideration, then repeatedly find people reporting to each newly discovered employee.

This is declarative specification: the query states the root set and the expansion relationship; the DBMS repeats applying that relationship until no new rows appear or a limit condition is reached.

## 2. Structure of a Recursive CTE

A recursive CTE usually has three parts:

1. **Anchor member:** produces the initial set of rows.
2. **Recursive member:** references the CTE to expand from existing results.
3. **Termination condition:** when the recursive member produces no additional rows, or when control conditions disallow further expansion.

General syntax:

```sql
WITH RECURSIVE cte_name (column1, column2, ...) AS (
    -- Anchor member
    SELECT ...

    UNION ALL

    -- Recursive member: references cte_name
    SELECT ...
    FROM source_table s
    JOIN cte_name c ON ...
    WHERE ...
)
SELECT ...
FROM cte_name;
```

In many DBMSs, `WITH RECURSIVE` is standard syntax. SQL Server uses `WITH` without the `RECURSIVE` keyword; recursion-control syntax also varies. Check the dialect and version of the database being deployed.

Placeholders like `:root_id`, `:start_node`, and `:max_depth` in examples represent named parameters common in frameworks or query builders. Plain JDBC typically uses `?`; PostgreSQL protocol uses `$1`, `$2`; SQL Server typically uses `@name` variables or parameters. When running in production, use your driver's bind-parameter syntax rather than interpolating values into SQL strings.

### 2.1. Example: Finding All Subordinates of an Employee

```sql
WITH RECURSIVE org AS (
    -- Anchor: root employee
    SELECT
        employee_id,
        employee_name,
        manager_id,
        0 AS depth
    FROM employees
    WHERE employee_id = :root_id

    UNION ALL

    -- Recursive member: find direct reports for existing rows
    SELECT
        e.employee_id,
        e.employee_name,
        e.manager_id,
        org.depth + 1
    FROM employees e
    JOIN org ON e.manager_id = org.employee_id
)
SELECT employee_id, employee_name, manager_id, depth
FROM org
WHERE depth > 0
ORDER BY depth, employee_id;
```

With `root_id = 10`, the anchor puts Lan into the result at depth 0. The next round finds Minh and Hoa at depth 1. The round after finds Nam at depth 2; then An at depth 3. When no employees report to the new rows, the query stops.

The `depth > 0` condition in the outer query merely hides the root employee from the returned result. It does not stop the root employee from serving as the starting point for expansion. This is the difference between filtering the final result and controlling expansion inside the recursive part.

## 3. How Recursion Expands Results

A recursive CTE can be pictured in rounds. Internal naming and storage details depend on the engine, yet the following mental model helps understand semantics:

1. The anchor produces the initial result set, often called round 0.
2. The recursive member reads the newly discovered rows and applies the join relation to generate new rows.
3. New rows become input to the next round.
4. The process continues until a round produces no new rows or reaches a limit.

```mermaid
flowchart TD
    A[Anchor: produce root set] --> B[Recursive member: expand from current set]
    B --> C{Any new rows?}
    C -->|Yes| D[Add new rows to result]
    D --> B
    C -->|No| E[Terminate and return result]
```

In set-oriented evaluation, each round adds new relationships. With `UNION`, duplicate rows can be removed across the entire CTE column list. With `UNION ALL`, duplicates are retained. This choice directly impacts termination and result meaning.

Do not infer returned row order from round order. SQL does not guarantee output ordering if the outermost query lacks `ORDER BY`. If results must be shown by level, path, or traversal order, include an ordering column and sort explicitly.

## 4. Transitive Relationships in Graphs

A classic use of recursive CTEs is finding nodes reachable from a starting node. Suppose an `edges(from_node, to_node)` table stores directed edges.

```sql
WITH RECURSIVE reachable(start_node, current_node) AS (
    -- Direct outgoing edges from the start node
    SELECT from_node, to_node
    FROM edges
    WHERE from_node = :start_node

    UNION

    -- Expand one more edge from the current node
    SELECT r.start_node, e.to_node
    FROM reachable r
    JOIN edges e ON e.from_node = r.current_node
)
SELECT start_node, current_node
FROM reachable
ORDER BY current_node;
```

The anchor takes nodes directly adjacent to the starting point. The recursive member joins `current_node` with `from_node` of the next edge to find farther nodes. `UNION` removes `(start_node, current_node)` pairs that have already appeared.

For a finite graph, this set of pairs is finite. When the CTE stores only two stable columns like above, `UNION` avoids repeating previously seen pairs, even if the graph has cycles. This computes reachability, not enumerating individual paths.

### 4.1. Reachability Differs from Path Enumeration

Two distinct paths can lead from the same start node to the same destination node. A reachability query only asks whether a start-end pair is connected; two ways of reaching the same destination collapse into one relationship.

If individual paths must be enumerated, the result must preserve additional state such as the list of visited nodes or edges. Two paths to the same destination are then two distinct results. In cyclic graphs, the number of paths can be infinite if arbitrary node repetition is allowed. You must define whether revisiting a node is permitted or only simple paths are enumerated.

## 5. UNION vs. UNION ALL: Differences in Duplicates and Stopping

The two combination choices in a CTE have distinct semantics:

| Feature | `UNION` | `UNION ALL` |
|---|---|---|
| Duplicates | Removes duplicate rows across all result columns | Keeps every generated row |
| Cost | May require structures for duplicate detection | Typically lower deduplication overhead |
| Cycles | Can help terminate if repeated state produces identical values in all columns | Can keep generating infinitely without another condition |
| Best suited for | Unique relation sets, transitive closure | Preserving occurrence counts or individual expansion branches |

For example, in a graph `A -> B`, `B -> A`, if the CTE stores only `(start_node, current_node)` and uses `UNION`, previously seen pairs are not re-added. Yet if the CTE also stores `depth`, the cycle can produce `(A, A, 2)`, `(A, A, 4)`, `(A, A, 6)`... These rows differ because `depth` differs, so `UNION` does not eliminate them as duplicates.

Therefore, **UNION is not a universal cycle-detection mechanism**. It only deduplicates across all selected columns. To control cycles while retaining `depth`, `path`, or other state data, you need explicit cycle detection or expansion limits.

## 6. Depth Limits and Stopping Conditions

A simple control is tracking current depth and limiting how many levels expand:

```sql
WITH RECURSIVE org AS (
    SELECT employee_id, manager_id, 0 AS depth
    FROM employees
    WHERE employee_id = :root_id

    UNION ALL

    SELECT e.employee_id, e.manager_id, org.depth + 1
    FROM employees e
    JOIN org ON e.manager_id = org.employee_id
    WHERE org.depth < :max_depth
)
SELECT employee_id, manager_id, depth
FROM org
ORDER BY depth, employee_id;
```

If `max_depth = 3`, the query does not expand from rows already at depth 3. Rows at depths 0 through 3 can appear, with no level 4.

### 6.1. Business-Meaningful Depth Limits

A depth limit fits when the problem genuinely cares about only a certain number of levels, such as displaying at most five category levels or exploring dependencies within three hops. In that case, the limit is part of the result specification.

### 6.2. Depth Limits as Safety Guardrails

Sometimes a limit only protects the system against corrupt data or unexpected cycles. Distinguish this case from complete results. If a query stops because it hits a guardrail limit, the returned data may be only a subset of the true relationship.

Applications should know whether the limit was reached, such as returning a `truncated` flag or checking whether any outgoing edges remain from the final level. Do not silently treat truncated results as complete results.

### 6.3. Natural Stopping Conditions

A natural stopping condition occurs when the recursive member produces no more new rows. This happens when:

- No source rows join with the current rows.
- Business conditions in `WHERE` no longer hold.
- Every reachable state has already been explored and deduplicated by `UNION`.

A well-designed recursive query should have a clear reason to terminate based on data structure and expansion conditions, rather than relying solely on DBMS default limits.

## 7. Detecting and Preventing Cycles Using Visited Paths

For cyclic graphs, you can store the current path and refuse to expand into nodes already present in that path. The following example illustrates this using PostgreSQL arrays:

```sql
WITH RECURSIVE walk(node, depth, path) AS (
    SELECT
        :start_node::text,
        0,
        ARRAY[:start_node::text]

    UNION ALL

    SELECT
        e.to_node,
        w.depth + 1,
        w.path || e.to_node
    FROM walk w
    JOIN edges e ON e.from_node = w.node
    WHERE NOT (e.to_node = ANY(w.path))
      AND w.depth < :max_depth
)
SELECT node, depth, path
FROM walk
ORDER BY depth, node;
```

`path` stores visited nodes. The condition `NOT e.to_node = ANY(w.path)` prevents a walk from returning to a node already in that same path. `max_depth` adds a defensive cap.

This uses PostgreSQL-specific syntax (`ARRAY`, `ANY`, array concatenation, and `::text` casting). On other DBMSs, you may need delimited strings, native array types, or built-in cycle detection. If using strings, encode delimiters safely so node names cannot cause false matches.

### 7.1. Simple Paths Do Not Mean Visiting Each Node Once Globally

The condition above only forbids repeating a node within the same path. Two distinct branches can still reach the same node via two different paths. This is right if the goal is enumerating simple paths, yet it can generate many rows when a graph branches heavily.

If the goal is only the set of reachable nodes, use a reachability CTE retaining only node keys with `UNION` to deduplicate repeated visits. If the goal is all simple paths, accept that path counts can grow rapidly and enforce clear bounding policies.

### 7.2. CYCLE Syntax in Supporting DBMSs

Some DBMSs support a `CYCLE` clause to track cycles on key columns in a recursive CTE. Example in modern PostgreSQL syntax:

```sql
WITH RECURSIVE walk(node, depth) AS (
    SELECT :start_node::text, 0
    UNION ALL
    SELECT e.to_node, w.depth + 1
    FROM walk w
    JOIN edges e ON e.from_node = w.node
)
CYCLE node SET is_cycle USING path
SELECT node, depth, is_cycle, path
FROM walk;
```

`CYCLE` marks rows creating a cycle and provides the path per DBMS syntax. Whether cyclic rows are retained or prevented from expanding depends on the feature's semantics. Read the documentation for your DBMS version before relying on it in business logic.

## 8. Conditions in the Anchor, Recursive Member, and Outer Query

Where a condition is placed determines whether it affects the starting set, expansion process, or only displayed output.

| Placement | Role | Example |
|---|---|---|
| Anchor `WHERE` | Selects starting points or root set | `WHERE employee_id = :root_id` |
| Recursive member `WHERE` | Decides whether a row can be expanded further | `WHERE child.is_active = TRUE` |
| Recursive member `JOIN` | Determines relationships allowed to traverse | `JOIN edges e ON e.from_node = walk.node` |
| Outer query `WHERE` | Filters rows returned after recursion | `WHERE depth > 0` |
| Outer query `ORDER BY` | Sorts final results | `ORDER BY depth, node` |

For example, to traverse only through active employees, the condition must be inside the recursive part:

```sql
...
SELECT e.employee_id, e.manager_id, org.depth + 1
FROM employees e
JOIN org ON e.manager_id = org.employee_id
WHERE e.is_active = TRUE
```

If `WHERE is_active = TRUE` is placed only in the outer query, inactive employees can still serve as intermediate links to reach lower levels, and merely get hidden from the final output. The two placements carry different meanings:

- **Do not traverse through inactive nodes:** filter inside the recursive member.
- **Allow traversing through them, just hide them from output:** filter in the outer query.

Choose according to business rules. Placing a condition at the wrong layer can drop valid results or leak traversal through disallowed data.

## 9. Controlling Data Scope and Access Permissions

In multi-tenant or multi-domain systems, a recursive query must maintain scope across every iteration. For example, if `edges` has `tenant_id`, both the anchor and recursive member must constrain to the same tenant:

```sql
WITH RECURSIVE reachable(start_node, current_node) AS (
    SELECT from_node, to_node
    FROM edges
    WHERE tenant_id = :tenant_id
      AND from_node = :start_node

    UNION

    SELECT r.start_node, e.to_node
    FROM reachable r
    JOIN edges e ON e.from_node = r.current_node
    WHERE e.tenant_id = :tenant_id
)
SELECT start_node, current_node
FROM reachable;
```

The anchor condition bounds starting edges; the recursive member condition ensures subsequent steps never cross into another tenant's data. Filtering only in the outer query allows out-of-scope data to act as intermediate hops producing results.

Conditions for permissions, record status, effective dates, relationship types, or organizational domains must also be placed at the proper level. If permissions vary per edge or node, clarify whether authorization is checked at every step or only at start/end points.

## 10. Controlling Result Explosion

Recursive queries can generate massive row counts even though each round adds just one step. If each node averages $b$ children and expands to depth $d$, row counts across levels can grow roughly exponentially:

\[
1 + b + b^2 + \cdots + b^d
\]

For instance, if each node averages 5 children and expands 6 levels, potential expansion paths can already become huge. In graphs with multiple paths to the same destination, path counts can grow much faster than unique node counts.

Ways to keep expansion under control include:

- Limiting depth according to business requirements or safety thresholds.
- Expanding only across edges meeting necessary conditions.
- Choosing a narrow anchor, avoiding starting from an entire table when only one root is needed.
- Retaining only needed columns in the CTE to keep intermediate rows small.
- Deduplicating by an appropriate state key when only unique relationships are needed.
- Applying query timeouts, memory limits, or resource limits per DBMS policy.
- Monitoring rows per level, execution time, and resource usage.

Do not simply add `LIMIT` to the outer query and assume recursion is bounded. Depending on the plan and DBMS, the engine may have to generate or sort most intermediate results before applying the final limit. Control expansion directly in the recursive part and use DBMS resource limits.

## 11. DBMS Recursion Limits

Besides query-declared conditions, many DBMSs provide protective limits to stop recursion from running too deep or failing to terminate.

| DBMS | Common Mechanism | Notes |
|---|---|---|
| SQL Server | `OPTION (MAXRECURSION n)` | Has a default and configurable limit; `0` means unlimited for this option |
| PostgreSQL | No direct `MAXRECURSION` query clause; use depth conditions, `CYCLE`, `statement_timeout` | Stopping conditions must be designed in the query |
| Oracle | Supports recursive subquery factoring and `CYCLE`; also has hierarchical `CONNECT BY` syntax | Syntax and behavior depend on version |
| MySQL | Configurable recursion depth limit, commonly via `cte_max_recursion_depth` | Check server settings and version |

SQL Server example:

```sql
WITH org AS (
    SELECT employee_id, manager_id, 0 AS depth
    FROM employees
    WHERE employee_id = @root_id

    UNION ALL

    SELECT e.employee_id, e.manager_id, org.depth + 1
    FROM employees e
    JOIN org ON e.manager_id = org.employee_id
)
SELECT employee_id, manager_id, depth
FROM org
OPTION (MAXRECURSION 100);
```

`MAXRECURSION` is an engine safety guardrail, not a replacement for modeling cycles and stopping conditions. When the limit is reached, the query may error out instead of returning a complete result. Applications must handle that explicitly.

## 12. Extended Example: Bill of Materials

A product can consist of multiple components; each component can itself be an assembly of other components. A `bom(parent_item, component_item, quantity)` table stores how many units of a component are needed for one unit of parent.

```sql
WITH RECURSIVE components(item, quantity_per_root, depth) AS (
    -- Direct components of the root product
    SELECT
        component_item,
        quantity,
        1
    FROM bom
    WHERE parent_item = :root_item

    UNION ALL

    -- Expand subcomponents; multiply quantities across levels
    SELECT
        b.component_item,
        c.quantity_per_root * b.quantity,
        c.depth + 1
    FROM components c
    JOIN bom b ON b.parent_item = c.item
    WHERE c.depth < :max_depth
)
SELECT item, SUM(quantity_per_root) AS required_quantity
FROM components
GROUP BY item
ORDER BY item;
```

If the root product needs 2 of assembly A and each assembly A needs 3 of part X, the query derives that 6 of part X are needed per root product. `SUM` in the outer query totals different constituent paths leading to the same part.

In a BOM model, one component can appear in multiple branches. This is not necessarily a cycle; it can be multiple valid paths whose quantities must be summed. Conversely, if A contains B and B contains A, the data has a cycle and multiplying quantities has no finite meaning. Check cycles separately and define data policies before calculating requirements.

## 13. Performance and Indexing for Expansion

Recursive CTEs repeatedly join current results with a source table. Join columns in the recursive member are prime index candidates.

For example:

- Employee hierarchy: index on `employees.manager_id`.
- Graph: index on `edges.from_node`; if reverse traversal is needed, consider `edges.to_node`.
- BOM: index on `bom.parent_item`.
- Package dependencies: index on the source package key or relationship key used for expansion.

Points to examine when reviewing plans:

1. Does the anchor filter narrowly to the required root set?
2. Does the recursive member use an index on the join key?
3. How does row count grow per iteration?
4. Are many duplicate rows generated and then discarded?
5. Does the CTE carry large columns like JSON or long text unnecessarily?
6. Are there memory-heavy sorts, hashes, or materializations?
7. Does data skew make one branch unusually deep or wide?

A recursive query that works on small data is not guaranteed to run well on production data. Measure on deep trees, wide branching graphs, duplicate edges, isolated nodes, and cycles.

## 14. Testing Recursive Queries

A test suite should include:

| Case | Data | What to Verify |
|---|---|---|
| Root only | No children or outgoing edges | Returns root or empty set per contract |
| Single level | One direct relationship | Anchor and first expansion step are accurate |
| Multi-level | Long chain of relationships | Finds all levels within bounds |
| Multi-branch | One node with multiple children | No branch is missed |
| Multiple paths to same destination | Converging graph | Distinguishes reachability from path enumeration |
| Cycle | A to B, B to A | Terminates or flags cycle status as designed |
| Self-loop | A to A | Handles self-referential edge per definition |
| Out-of-scope data | Cross-tenant edges or inactive records | Never expands through forbidden data |
| Exceeding depth | Tree deeper than threshold | Returns truncated result or error per contract |
| Empty/NULL data | Missing root or missing keys | Produces no wrong results or unintended expansion |

For every query, verify both result correctness and behavior when limits are hit. If the query serves authorization or multi-tenant data, test out-of-scope data to verify there is no unauthorized traversal path.

## 15. Recursive Query Design Checklist

1. How is the root set defined by the anchor member?
2. Which key joins current results with the source table in the recursive member?
3. What condition permits expanding to the next row?
4. When does the process terminate naturally?
5. Are cycles or self-loops possible; how are `UNION`, path tracking, or `CYCLE` used?
6. Do you need reachability, path enumeration, or quantity aggregation along paths?
7. Is the depth limit a business requirement or a safety guardrail?
8. Should filter conditions sit in the anchor, recursive member, or outer query?
9. Are tenant scope, permissions, status, and effective dates enforced on every round?
10. Could intermediate row counts explode across branching factor and depth?
11. Are join columns indexed and does the CTE retain only necessary columns?
12. Are DBMS recursion limits, timeouts, and resource caps configured properly?
13. Have deep trees, branching graphs, cycles, multiple paths, and limit-exceeding cases been tested?

A recursive query describes how to expand a result set from known relationships. The anchor defines where to start; the recursive member defines the next step; conditions inside the recursive part control exploration scope; cycle prevention and resource limits protect against infinite loops or result explosion. Separating expansion conditions from output filters allows writing multi-level queries that both satisfy business logic and remain operationally controllable.
