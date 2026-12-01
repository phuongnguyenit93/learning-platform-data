# Cumulative Rollups Across Recursive Relationships and Component Hierarchies

In **Database SQL**, hierarchical data is not just for rendering folder trees or org charts. Many problems require **computing values across multiple relationship levels**: how many components a finished product requires, what the total cost of all subcomponents under an assembly is, or how many resources lie underneath a given node in a system.

A classic example is a **Bill of Materials (BOM)**. One bicycle requires 2 wheels; each wheel requires 20 spokes. Therefore, 1 bicycle requires **2 × 20 = 40 spokes**. If the same bolt type is also used in the frame and at final assembly, you must **sum the quantities reaching that component across every branch** rather than counting the component name once and discarding the other paths.

Recursive queries in SQL, typically written with **`WITH RECURSIVE`**, allow you to:

1. Identify the finished product or root node to compute.
2. Walk step by step from parent to child across all levels.
3. **Carry an accumulated value** from the previous level, such as the product of quantities along the path.
4. Aggregate results by component ID or finished product ID.
5. Control cycles, depth, and invalid data to prevent wrong calculations or non-terminating queries.

This lesson focuses on **path-wise accumulation and aggregation over component graphs**, contrasting it with row-order running totals via window functions. Examples run on **PostgreSQL**, while also detailing how to adapt them to MySQL/MariaDB, SQL Server, SQLite, and Oracle.

## 1. Parent–Child Relationships and Component Hierarchies

A BOM can be stored in two tables:

- `parts`: catalog of components, subassemblies, and finished products.
- `bom_edges`: each row represents a relationship specifying **how many units of a child part a parent part requires**.

Example:

```text
Bicycle (100)
├── Wheel (200) × 2
│   ├── Tire (210) × 1
│   ├── Rim (220) × 1
│   ├── Spoke (230) × 20
│   └── Bolt (500) × 4
├── Frame (300) × 1
│   └── Bolt (500) × 2
├── Pedal (400) × 2
├── Handlebar (600) × 1
└── Bolt (500) × 4
```

The `× n` annotation next to each branch is the **quantity of the child per one unit of its direct parent**, not the quantity per whole bicycle.

For **1 bicycle**:

| Path | Calculation | Quantity needed |
| --- | --- | ---: |
| Bicycle → Wheel | `2` | 2 wheels |
| Bicycle → Wheel → Tire | `2 × 1` | 2 tires |
| Bicycle → Wheel → Rim | `2 × 1` | 2 rims |
| Bicycle → Wheel → Spoke | `2 × 20` | 40 spokes |
| Bicycle → Wheel → Bolt | `2 × 4` | 8 bolts |
| Bicycle → Frame → Bolt | `1 × 2` | 2 bolts |
| Bicycle → Bolt directly | `4` | 4 bolts |

Total bolts:

\[
8 + 2 + 4 = 14.
\]

There are **three paths** leading to the bolt component, yet **14 units** of bolts are required. This is the difference between **counting nodes**, **counting paths**, and **computing required material quantities**.

### Trees, DAGs, and Cyclic Graphs

A component hierarchy is not necessarily a pure tree:

| Structure | Characteristic | Implication for SQL |
| --- | --- | --- |
| Tree | Each child node has at most one parent in the structure | Each node normally has only one path from the root |
| Directed acyclic graph (DAG) | A component can be used by multiple parent assemblies | The same part ID appears across multiple paths and must be summed |
| Cyclic graph | Contains a path returning to an already-visited node, e.g. A → B → A | Recursive query may loop indefinitely or hit engine limits |

For instance, bolt `500` is used at multiple levels, so the BOM structure is a **DAG** by part ID, not a tree where each ID can appear only once.

**Design principle:** store each parent–child link with its **quantity multiplier**; let SQL traverse the paths and compute totals. Do not try to pre-store a single "total quantity for all products" on the component row itself if multiple finished goods use that component with different multipliers.

## 2. Data Model and Meaning of Quantities

A BOM relationship table may include these columns:

| Column | Meaning |
| --- | --- |
| `parent_part_id` | ID of the assembly being built |
| `child_part_id` | ID of the material or subassembly used |
| `qty_per_parent` | Units of child required per **one unit of parent** |
| `effective_from`, `effective_to` (if present) | Validity interval of a structure version |
| `revision` (if present) | BOM revision |
| `scrap_rate` (if present) | Scrap rate, requiring separate calculation rules |

In this practice lesson, we use a composite primary key `(parent_part_id, child_part_id)` so each parent–child pair appears at most once. This fits a simplified model without multiple mounting positions, variants, or separate BOM lines referencing the same child ID.

If a real system allows **the same component to appear on two separate lines under one parent** (e.g., two mounting positions), you need a dedicated BOM line key or `line_no` column in the key; do not deduplicate rows solely because `parent_part_id` and `child_part_id` match.

### Do Not Confuse Direct Quantities with Cumulative Quantities

Suppose:

```text
A --(3)--> B --(4)--> C
```

- `3` is the number of B needed for one A.
- `4` is the number of C needed for one B.
- The number of C needed for one A is `3 × 4 = 12`.

If we continue `C --(5)--> D`, the number of D needed for one A is:

\[
3 \times 4 \times 5 = 60.
\]

We do not take `3 + 4 + 5 = 12` to compute D. **Multiplication** is used when descending along a path; **addition** is used to combine quantities from different paths leading to the same component.

## 3. Cumulative Formula by Path and by Component

Let:

- `r` be the root finished-product ID.
- `p = (r \rightarrow v_1 \rightarrow \cdots \rightarrow v_k)` be a path from the root to component `v_k`.
- `q(u,v)` be the quantity of `v` needed per one unit of `u` along the parent–child edge.
- `Q(p)` be the cumulative quantity of the component at the end of path `p` when producing **one** root product.

Then:

\[
Q(p) = \prod_{(u,v)\in p} q(u,v).
\]

By convention at the root node, the empty path (zero edges) has product `1`.

If component `x` has multiple distinct paths from `r`, the quantity required for **one finished product** is:

\[
Q_r(x) =
\sum_{\substack{p:\,r\leadsto x}} Q(p).
\]

Here the sum runs over **all valid paths from the root to component x**. For bolts in our example:

\[
Q_{100}(500) = (2\times4) + (1\times2) + 4 = 14.
\]

For spokes:

\[
Q_{100}(230) = 2\times20 = 40.
\]

If a production order needs `N` bicycles, the corresponding material requirement is typically:

\[
Q_{r,N}(x) = N \times Q_r(x).
\]

For example, 10 bicycles require 140 bolts and 400 spokes, assuming unchanged structure, quantities, and scrap rules.

**Never use `SUM(qty_per_parent)` directly on the BOM table** as a substitute for the formula above: that sum adds **multipliers from different levels**, whereas multipliers must be multiplied along each path before summing across branches.

## 4. Recursive Syntax: Anchor, Recursive Member, and Termination Condition

In PostgreSQL, the general pattern is:

```sql
WITH RECURSIVE expansion AS (
    -- 1. Anchor: start at the root node.
    SELECT
        root.part_id,
        1::numeric AS required_qty,
        0::integer AS depth
    FROM parts AS root
    WHERE root.part_id = 100

    UNION ALL

    -- 2. Recursive member: step from current parent to child.
    SELECT
        link.child_part_id,
        e.required_qty * link.qty_per_parent,
        e.depth + 1
    FROM expansion AS e
    JOIN bom_edges AS link
      ON link.parent_part_id = e.part_id

    -- 3. Example safety depth cap:
    WHERE e.depth < 20
)
SELECT part_id, required_qty, depth
FROM expansion;
```

Above, `parts` and `bom_edges` are conceptual names. The hands-on section creates the actual tables `sql226_parts` and `sql226_bom`.

**Three core components:**

1. **Anchor (seed query):** selects finished product `100`; `required_qty = 1` because we compute for one finished unit; `depth = 0`.
2. **Recursive member (recursive step):** takes each row being traversed, finds its direct children, **multiplies** the current accumulated quantity by the edge multiplier, and increments depth by 1.
3. **Termination condition:** when no valid parent–child relationships remain to expand, no new recursive rows are generated. Depth limits and cycle checks can be included alongside it.

### Why Use UNION ALL?

Because **each path produces a quantity contribution**. If the same component is used across two branches, both rows must be kept so they sum correctly at the end.

`UNION ALL` retains duplicate rows; `UNION` looks for and removes duplicate rows across the result columns, which can drop valid contributions and is not a reliable cycle-resolution mechanism.

In particular, if you select only `part_id` while omitting quantity, depth, and path columns, `UNION` would collapse multiple occurrences of the same part into a single row—**wrong for Bill of Materials explosion**.

### Data Types of Recursive Columns

Columns returned by the anchor and recursive member must have compatible types according to DBMS rules. In PostgreSQL, `1::numeric` gives `required_qty` the `numeric` type rather than integer multiplication that could overflow on deep trees.

If quantities are small integers, `INTEGER` may suffice; however, when handling large quantities, scrap rates, or fractional BOMs, choose `NUMERIC`/`DECIMAL` with suitable precision. In many dialects, **the anchor's types determine or constrain the CTE's output column types**, so casting explicitly in the anchor is crucial.

## 5. Creating the Complete BOM Dataset in PostgreSQL

We use two practice tables prefixed with `sql226_`. All examples in subsequent sections can run on PostgreSQL after creating the tables and inserting the data below.

### 5.1. Parts Table

```sql
CREATE TABLE sql226_parts (
    part_id          INTEGER PRIMARY KEY,
    part_name        VARCHAR(100) NOT NULL,
    direct_unit_cost NUMERIC(12,2) NOT NULL DEFAULT 0
        CHECK (direct_unit_cost >= 0)
);
```

`direct_unit_cost` is defined as the **direct cost of one unit of that node alone, excluding child component costs**. We will sum the costs of all nodes across all paths to obtain the total cost of a finished product.

This is **direct cost**, not selling price or pre-rolled-up cost already including all lower levels. Keeping this distinction prevents double-counting subcomponents.

### 5.2. BOM Edges Table

```sql
CREATE TABLE sql226_bom (
    parent_part_id INTEGER NOT NULL
        REFERENCES sql226_parts(part_id),
    child_part_id  INTEGER NOT NULL
        REFERENCES sql226_parts(part_id),
    qty_per_parent INTEGER NOT NULL
        CHECK (qty_per_parent > 0),

    PRIMARY KEY (parent_part_id, child_part_id),
    CHECK (parent_part_id <> child_part_id)
);
```

The constraint `CHECK (parent_part_id <> child_part_id)` prevents a **direct self-loop** `A → A`, but **does not prevent longer loops** such as `A → B → C → A`. Full cycle validation requires additional logic.

`qty_per_parent > 0` is also a modeling choice for a simple assembly BOM. If a domain allows zero quantities, negative quantities for returns/by-products, or fractional quantities, design dedicated semantics and constraints instead of applying the same formula blindly.

### 5.3. Product and Cost Catalog

```sql
INSERT INTO sql226_parts
    (part_id, part_name, direct_unit_cost)
VALUES
    (100, 'Bicycle',       0.00),
    (200, 'Wheel',         0.00),
    (210, 'Tire',         40.00),
    (220, 'Rim',          60.00),
    (230, 'Spoke',         3.00),
    (300, 'Frame',       150.00),
    (400, 'Pedal',        20.00),
    (500, 'Bolt',          2.00),
    (600, 'Handlebar',    35.00),
    (900, 'Mini Bicycle',  0.00);
```

In this example:

- `Bicycle` and `Wheel` have **direct cost = 0**, because all of their cost comes from child components.
- `Frame` has a direct cost of `150` **and still has Bolt as a child**. Thus, "having a direct cost" is **not synonymous** with "being a leaf node."
- `Mini Bicycle` shares several components with the standard bicycle, illustrating multi-root queries.

Monetary values in this lesson are **hypothetical cost units**, not tied to any specific real-world currency.

### 5.4. Defining Parent–Child Relationships

```sql
INSERT INTO sql226_bom
    (parent_part_id, child_part_id, qty_per_parent)
VALUES
    -- Standard bicycle:
    (100, 200,  2),  -- 2 wheels
    (100, 300,  1),  -- 1 frame
    (100, 400,  2),  -- 2 pedals
    (100, 600,  1),  -- 1 handlebar
    (100, 500,  4),  -- 4 bolts at final assembly level

    -- One wheel:
    (200, 210,  1),  -- 1 tire
    (200, 220,  1),  -- 1 rim
    (200, 230, 20),  -- 20 spokes
    (200, 500,  4),  -- 4 bolts

    -- One frame:
    (300, 500,  2),  -- 2 bolts

    -- Mini bicycle: shares wheel, frame, pedals;
    -- no separate handlebar in this simplified example.
    (900, 200,  2),
    (900, 300,  1),
    (900, 400,  2),
    (900, 500,  2);
```

Expected row counts:

```sql
SELECT COUNT(*) AS part_count FROM sql226_parts;
SELECT COUNT(*) AS bom_edge_count FROM sql226_bom;
```

The results are **10 component/product nodes** and **14 parent–child relationships**, respectively.

## 6. Traversing the BOM and Multiplying Quantities Level by Level

First, inspect each **path** starting from bicycle `100`. The query below adds `visited_ids` to track nodes already traversed **along the current path**, plus a depth limit to guard against broken structures.

```sql
-- PostgreSQL:
WITH RECURSIVE explosion AS (
    SELECT
        p.part_id,
        p.part_name,
        0::integer AS depth,
        1::numeric AS required_qty,
        ARRAY[p.part_id] AS visited_ids
    FROM sql226_parts AS p
    WHERE p.part_id = 100

    UNION ALL

    SELECT
        child.part_id,
        child.part_name,
        e.depth + 1,
        e.required_qty * b.qty_per_parent,
        e.visited_ids || child.part_id
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    JOIN sql226_parts AS child
      ON child.part_id = b.child_part_id
    WHERE e.depth < 20
      AND NOT (child.part_id = ANY(e.visited_ids))
)
SELECT
    depth,
    array_to_string(visited_ids, ' > ') AS path,
    part_id,
    part_name,
    required_qty
FROM explosion
ORDER BY visited_ids;
```

Key rows to notice:

| Path | depth | part_id | required_qty |
| --- | ---: | ---: | ---: |
| `100` | 0 | 100 | 1 |
| `100 > 200` | 1 | 200 | 2 |
| `100 > 200 > 210` | 2 | 210 | 2 |
| `100 > 200 > 220` | 2 | 220 | 2 |
| `100 > 200 > 230` | 2 | 230 | 40 |
| `100 > 200 > 500` | 2 | 500 | 8 |
| `100 > 300` | 1 | 300 | 1 |
| `100 > 300 > 500` | 2 | 500 | 2 |
| `100 > 400` | 1 | 400 | 2 |
| `100 > 500` | 1 | 500 | 4 |
| `100 > 600` | 1 | 600 | 1 |

On the sample data, the CTE produces **11 path rows**, including the root. Part `500` appears **3 times** because there are three paths to it. That is **correct**; we will sum them in the next step.

### How the Accumulator Updates at Each Step

Suppose we are at the row:

```text
part_id = 200 (Wheel)
required_qty = 2
depth = 1
visited_ids = [100, 200]
```

Following edge `200 → 230` with `qty_per_parent = 20`, the recursive member produces:

```text
part_id = 230 (Spoke)
required_qty = 2 * 20 = 40
depth = 2
visited_ids = [100, 200, 230]
```

Following edge `200 → 500` with quantity 4, it produces:

```text
part_id = 500 (Bolt)
required_qty = 2 * 4 = 8
depth = 2
visited_ids = [100, 200, 500]
```

The same bolt part also gets rows via the frame and directly from the bicycle. **Do not merge them while recursion is traversing individual paths.**

### What Is the Path Used For?

`visited_ids` serves two purposes:

1. **Displaying the path** helps explain where a cumulative quantity came from.
2. **Detecting node repetition along a path** prevents infinite loops.

The condition:

```sql
AND NOT (child.part_id = ANY(e.visited_ids))
```

blocks a node only if it is **already on the current path**. It does **not** prevent component `500` from appearing along another path. That is essential when the structure is a DAG.

**Important note:** the condition above **silently skips cycle-forming edges**, so the BOM explosion query may terminate without explicitly warning that the data contains a cycle. In production systems, you need a dedicated **structural validation and alerting query** (section 15); never treat "the query finished" as proof that the BOM is valid.

## 7. Summing Cumulative Quantities When the Same Component Appears in Multiple Branches

After multiplying coefficients along each path, the next step is **`GROUP BY part_id` and `SUM(required_qty)`**.

```sql
-- PostgreSQL: total quantity of each component for 1 bicycle.
WITH RECURSIVE explosion AS (
    SELECT
        part_id,
        1::numeric AS required_qty,
        0 AS depth,
        ARRAY[part_id] AS visited_ids
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.depth + 1,
        e.visited_ids || b.child_part_id
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    e.part_id,
    p.part_name,
    SUM(e.required_qty) AS total_required_qty
FROM explosion AS e
JOIN sql226_parts AS p
  ON p.part_id = e.part_id
WHERE e.depth > 0  -- exclude root node from child component list
GROUP BY e.part_id, p.part_name
ORDER BY e.part_id;
```

Result:

| part_id | part_name | total_required_qty |
| ---: | --- | ---: |
| 200 | Wheel | 2 |
| 210 | Tire | 2 |
| 220 | Rim | 2 |
| 230 | Spoke | 40 |
| 300 | Frame | 1 |
| 400 | Pedal | 2 |
| 500 | Bolt | 14 |
| 600 | Handlebar | 1 |

There are **8 distinct child part IDs**, whereas the base CTE has **10 rows after excluding the root**, because bolts appear across multiple branches. After `GROUP BY`, the bolt contributions are summed:

\[
14 = 8 + 2 + 4.
\]

### Why Not Use `COUNT(*)`?

`COUNT(*)` for the bolt group would return **3** because there are three path rows reaching bolts. It does not return **14 bolts**. To calculate material demand, use `SUM(required_qty)`.

### Why Not Use `DISTINCT`?

`SELECT DISTINCT part_id` only tells you that **bolt 500** is used, not how many are needed. Even `SUM(DISTINCT required_qty)` is fundamentally wrong: if two separate paths each require `4` bolts, `SUM(DISTINCT ...)` adds `4` **only once**, undercounting demand.

Remember:

- **`COUNT(*)`:** number of path rows in the group.
- **`COUNT(DISTINCT part_id)`:** number of distinct component IDs.
- **`SUM(required_qty)`:** total material quantity across all paths.

These are three different metrics.

## 8. Computing Finished Product Total Cost from Direct Costs

Suppose the direct cost of component `p` is `cost(p)`. If each path carries quantity `Q(path)`, the cost contribution at the end of the path is:

\[
\text{pathCost} = Q(\text{path}) \times \text{directUnitCost}(p).
\]

The total cost for **one root finished product** is:

\[
\text{Cost(root)}
=
\sum_{\text{all path rows, including root}}
Q(\text{path})\times\text{directUnitCost}(\text{node}).
\]

This formula is valid when **directUnitCost holds only the direct cost added at that node, excluding subcomponent values**. In our sample table, root and wheel have direct cost 0; frame has direct cost 150 even though bolts sit beneath it.

### Querying Cost Contributions by Component

```sql
-- PostgreSQL:
WITH RECURSIVE explosion AS (
    SELECT
        part_id,
        1::numeric AS required_qty,
        ARRAY[part_id] AS visited_ids,
        0 AS depth
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.visited_ids || b.child_part_id,
        e.depth + 1
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    p.part_id,
    p.part_name,
    SUM(e.required_qty) AS total_required_qty,
    p.direct_unit_cost,
    SUM(e.required_qty * p.direct_unit_cost) AS contributed_cost
FROM explosion AS e
JOIN sql226_parts AS p
  ON p.part_id = e.part_id
GROUP BY p.part_id, p.part_name, p.direct_unit_cost
ORDER BY p.part_id;
```

Here **we do not exclude the root node**: if the finished product later acquires a **direct assembly cost** at the root node itself, it must also be included. In the current dataset, the root's direct cost happens to be 0.

Key cost results:

| ID | Part | Cumulative qty | Direct unit cost | Contribution |
| ---: | --- | ---: | ---: | ---: |
| 100 | Bicycle | 1 | 0 | 0 |
| 200 | Wheel | 2 | 0 | 0 |
| 210 | Tire | 2 | 40 | 80 |
| 220 | Rim | 2 | 60 | 120 |
| 230 | Spoke | 40 | 3 | 120 |
| 300 | Frame | 1 | 150 | 150 |
| 400 | Pedal | 2 | 20 | 40 |
| 500 | Bolt | 14 | 2 | 28 |
| 600 | Handlebar | 1 | 35 | 35 |
| **Total** | | | | **573** |

### Query Returning a Single Total Cost

```sql
WITH RECURSIVE explosion AS (
    SELECT
        part_id,
        1::numeric AS required_qty,
        ARRAY[part_id] AS visited_ids,
        0 AS depth
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.visited_ids || b.child_part_id,
        e.depth + 1
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    SUM(e.required_qty * p.direct_unit_cost) AS cost_per_bicycle
FROM explosion AS e
JOIN sql226_parts AS p
  ON p.part_id = e.part_id;
```

On the sample data, `cost_per_bicycle = 573.00`.

### Verification by Hand Calculation

```text
2 tires      × 40  =  80
2 rims       × 60  = 120
40 spokes    ×  3  = 120
1 frame      ×150  = 150
2 pedals     × 20  =  40
14 bolts     ×  2  =  28
1 handlebar  × 35  =  35
-------------------------
Total                573
```

For one bicycle, the cost of the two wheels can also be calculated **per wheel**:

```text
1 wheel: 1 tire 40 + 1 rim 60 + 20 spokes 60 + 4 bolts 8 = 168
2 wheels: 2 × 168 = 336

Remainder:
Frame direct 150 + 2 frame bolts 4
+ 2 pedals 40 + 1 handlebar 35 + 4 root bolts 8
= 237

Total: 336 + 237 = 573
```

Both checks match because multipliers are multiplied properly along each path and all direct costs are summed.

## 9. Direct Cost vs. Cost Including Child Components

This is a data error that can cause far larger discrepancies than SQL syntax bugs.

Suppose a wheel **has a complete unit cost of 168**, already including tire, rim, spokes, and bolts. If you record `direct_unit_cost = 168` on the wheel while still traversing and summing the costs of all its children, SQL will **double-count all components of the wheel**.

Two distinct cost models:

| Model | Value stored on Wheel node | Also sum child costs? |
| --- | --- | --- |
| **Per-node direct cost** | Only the incremental cost at the wheel stage, e.g. 0 or wheel assembly labor | Yes, sum all nodes and children |
| **Rolled-up / complete subassembly cost** | 168 already including tire/rim/spokes/bolts | Do not re-add that subassembly's child components when using its complete cost |

If you buy complete wheels from a supplier for 168 and **do not issue individual wheel subcomponents from inventory**, the wheel can be treated as a **leaf for that costing/manufacturing configuration**. If you assemble wheels in-house from components, compute from component costs plus stage labor.

**You cannot infer this policy from parent–child edges alone.** You must know whether the cost column means `direct_unit_cost` or `rolled_up_unit_cost`, and whether the BOM is "exploded" at that node.

### What If You Sum Costs Only at Leaf Nodes?

Some systems store costs only on **nodes with no children**. You could then filter leaves with `NOT EXISTS`. However, **this practice table does not strictly follow that rule**: frame `300` has a direct cost of 150 and has bolts as children.

If you summed only leaf nodes, you would drop **150 for the frame**. That is why the query in section 8 intentionally sums **direct costs across all nodes**, not just leaves.

## 10. Demand Across Multiple Finished Products: Adding root_id

Real-world problems often have multiple products sharing the same subassembly. We can include the **root ID** in the CTE so each accumulated row knows which finished product it belongs to.

In the sample data:

- `100` is **Bicycle**.
- `900` is **Mini Bicycle**.

Both share wheels, frame, pedals, and bolts; the mini model has no handlebar and uses only two bolts directly at the root level.

```sql
-- PostgreSQL: compute unit cost for both products.
WITH RECURSIVE explosion AS (
    SELECT
        p.part_id AS root_part_id,
        p.part_id AS current_part_id,
        1::numeric AS required_qty,
        0 AS depth,
        ARRAY[p.part_id] AS visited_ids
    FROM sql226_parts AS p
    WHERE p.part_id IN (100, 900)

    UNION ALL

    SELECT
        e.root_part_id,
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.depth + 1,
        e.visited_ids || b.child_part_id
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.current_part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    e.root_part_id,
    root.part_name AS product_name,
    SUM(e.required_qty * component.direct_unit_cost)
        AS cost_per_finished_unit
FROM explosion AS e
JOIN sql226_parts AS root
  ON root.part_id = e.root_part_id
JOIN sql226_parts AS component
  ON component.part_id = e.current_part_id
GROUP BY e.root_part_id, root.part_name
ORDER BY e.root_part_id;
```

Result:

| root_part_id | product_name | cost_per_finished_unit |
| ---: | --- | ---: |
| 100 | Bicycle | **573.00** |
| 900 | Mini Bicycle | **534.00** |

### Mini Bicycle Cost Breakdown

```text
2 complete wheels via direct costs: 2 × 168 = 336
1 frame: 150 + 2 bolts × 2 = 154
2 pedals × 20 = 40
2 root bolts × 2 = 4
Total: 336 + 154 + 40 + 4 = 534
```

Multi-product reports must group **by `root_part_id`**. Omitting the root column from `GROUP BY` mixes demand from standard bicycles and mini bicycles together, no longer showing "how much one product requires".

### Total Quantity of a Component per Product

```sql
WITH RECURSIVE explosion AS (
    SELECT
        part_id AS root_part_id,
        part_id AS current_part_id,
        1::numeric AS required_qty,
        0 AS depth,
        ARRAY[part_id] AS visited_ids
    FROM sql226_parts
    WHERE part_id IN (100, 900)

    UNION ALL

    SELECT
        e.root_part_id,
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.depth + 1,
        e.visited_ids || b.child_part_id
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.current_part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    root_part_id,
    current_part_id AS component_id,
    SUM(required_qty) AS qty_per_finished_unit
FROM explosion
WHERE depth > 0
GROUP BY root_part_id, current_part_id
ORDER BY root_part_id, current_part_id;
```

For bolt `500`:

| root_part_id | component_id | qty_per_finished_unit |
| ---: | ---: | ---: |
| 100 | 500 | 14 |
| 900 | 500 | 12 |

Both use the same bolt ID, yet **require different quantities**.

## 11. From Per-Unit BOM to Demand for a Production Order

Suppose the factory receives:

| Finished product | Order quantity |
| --- | ---: |
| Standard Bicycle (100) | 10 |
| Mini Bicycle (900) | 5 |

Bolt demand:

\[
10 \times 14 + 5 \times 12 = 200.
\]

Spoke demand:

\[
10 \times 40 + 5 \times 40 = 600.
\]

In SQL, you can supply the production plan list and **seed those quantities into the anchor**. Then `required_qty` at the root node is no longer 1, but the number of finished units ordered.

```sql
-- PostgreSQL: illustrative production plan using VALUES.
WITH RECURSIVE
production_plan(root_part_id, finished_qty) AS (
    VALUES
        (100, 10::numeric),
        (900,  5::numeric)
),
explosion AS (
    SELECT
        plan.root_part_id,
        plan.root_part_id AS current_part_id,
        plan.finished_qty AS required_qty,
        0 AS depth,
        ARRAY[plan.root_part_id] AS visited_ids
    FROM production_plan AS plan

    UNION ALL

    SELECT
        e.root_part_id,
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.depth + 1,
        e.visited_ids || b.child_part_id
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.current_part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    e.current_part_id AS component_id,
    p.part_name,
    SUM(e.required_qty) AS total_for_production_plan
FROM explosion AS e
JOIN sql226_parts AS p
  ON p.part_id = e.current_part_id
WHERE e.depth > 0
GROUP BY e.current_part_id, p.part_name
ORDER BY e.current_part_id;
```

In the result:

- `Spoke (230) = 600`.
- `Bolt (500) = 200`.
- `Wheel (200) = 30`.
- `Tire (210) = 30`.
- `Rim (220) = 30`.
- `Pedal (400) = 30`.
- `Handlebar (600) = 10`.

When a production plan has **multiple separate lines for the same root** (for example, two work orders for standard bicycles), decide whether to **pre-aggregate `finished_qty` by root** or retain the work-order ID to trace demand provenance. If reporting per order, carry `production_order_id` inside the CTE and group by order ID as needed.

### Total Cost of the Production Plan

Total cost at current sample prices:

\[
10\times573 + 5\times534 = 8400.
\]

You can replace the final `SELECT` with:

```sql
SELECT
    SUM(e.required_qty * p.direct_unit_cost)
        AS total_production_plan_cost
FROM explosion AS e
JOIN sql226_parts AS p
  ON p.part_id = e.current_part_id;
```

This snippet is a **replacement `SELECT`** within the same `WITH RECURSIVE ...` block above, not a standalone SQL statement. Expected result: **8400.00**.

## 12. Computing Unit Cost for Every Subassembly

So far we computed costs for roots `100` and `900`. If you need a report showing the **complete rolled-up cost of any assembly**—for instance, one wheel—you can start a path at **each part** and sum all costs beneath it.

Here is a readable way to express **cost roll-up**:

```sql
-- PostgreSQL: rolled-up cost of every assembly from all direct costs.
WITH RECURSIVE expansion AS (
    SELECT
        p.part_id AS assembly_id,
        p.part_id AS current_part_id,
        1::numeric AS multiplier,
        0 AS depth,
        ARRAY[p.part_id] AS visited_ids
    FROM sql226_parts AS p

    UNION ALL

    SELECT
        e.assembly_id,
        b.child_part_id,
        e.multiplier * b.qty_per_parent,
        e.depth + 1,
        e.visited_ids || b.child_part_id
    FROM expansion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.current_part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    assembly.part_id,
    assembly.part_name,
    SUM(e.multiplier * component.direct_unit_cost)
        AS rolled_up_unit_cost
FROM expansion AS e
JOIN sql226_parts AS assembly
  ON assembly.part_id = e.assembly_id
JOIN sql226_parts AS component
  ON component.part_id = e.current_part_id
GROUP BY assembly.part_id, assembly.part_name
ORDER BY assembly.part_id;
```

Sample results:

| assembly_id | Name | rolled_up_unit_cost |
| ---: | --- | ---: |
| 100 | Bicycle | **573.00** |
| 200 | Wheel | **168.00** |
| 300 | Frame | **154.00** |
| 500 | Bolt | **2.00** |
| 900 | Mini Bicycle | **534.00** |

### "Per-Assembly Cost" Differs from "Summing All Assembly Costs"

`rolled_up_unit_cost` for Wheel already includes tires, rims, spokes, and bolts. `rolled_up_unit_cost` for Bicycle already includes **two wheels**. Therefore, **do not take Bicycle's 573 and add Wheel's 168**: that double-counts costs already included in the bicycle.

The `rolled_up_unit_cost` table is great for looking up an assembly's cost under the current BOM, but costs of assemblies in an **ancestor–descendant relationship** are not independent cost elements you can sum together.

### Cost of Computing Across All Roots Can Be High

On a large BOM with heavily reused subassemblies, starting from **every node** recalculates many shared paths repeatedly. The query above works well for learning the technique or bounded batch jobs; large-scale production systems may persist roll-up results per BOM revision, update incrementally on structural edits, or use an optimized DAG evaluation strategy.

## 13. Another Perspective: Propagating Component Costs Up to Ancestors

Earlier examples **walked down from root to child**, carrying the quantity product. Alternatively, you can start from the **direct cost of each node** and walk **upward from child to parent** to allocate its contribution to every ancestor assembly.

This clarifies the concept of "upward cost roll-up":

```sql
-- PostgreSQL: start only from nodes with direct_unit_cost > 0.
WITH RECURSIVE contributions AS (
    SELECT
        p.part_id AS cost_source_id,
        p.part_id AS assembly_id,
        1::numeric AS multiplier,
        ARRAY[p.part_id] AS visited_ids,
        0 AS depth
    FROM sql226_parts AS p
    WHERE p.direct_unit_cost > 0

    UNION ALL

    SELECT
        e.cost_source_id,
        b.parent_part_id AS assembly_id,
        e.multiplier * b.qty_per_parent,
        e.visited_ids || b.parent_part_id,
        e.depth + 1
    FROM contributions AS e
    JOIN sql226_bom AS b
      ON b.child_part_id = e.assembly_id
    WHERE e.depth < 20
      AND NOT (b.parent_part_id = ANY(e.visited_ids))
)
SELECT
    a.part_id AS assembly_id,
    a.part_name,
    COALESCE(
        SUM(e.multiplier * source.direct_unit_cost),
        0
    ) AS rolled_up_unit_cost
FROM sql226_parts AS a
LEFT JOIN contributions AS e
  ON e.assembly_id = a.part_id
LEFT JOIN sql226_parts AS source
  ON source.part_id = e.cost_source_id
GROUP BY a.part_id, a.part_name
ORDER BY a.part_id;
```

Tracing a single source row, **spoke `230`, direct cost 3**:

1. At the spoke itself, multiplier = 1 ⇒ contributes `1 × 3 = 3` per spoke.
2. Walking from spoke up to wheel along edge `200 → 230` (qty 20) ⇒ one wheel receives `20 × 3 = 60` in spoke cost.
3. Walking from wheel up to standard bicycle along edge `100 → 200` (qty 2) ⇒ one bicycle receives `2 × 20 × 3 = 120` in spoke cost.
4. Walking from wheel up to mini bicycle along `900 → 200` (also qty 2) ⇒ one mini bicycle receives `120` in spoke cost.

Both directions use the **product of edge multipliers along the path**; the traversal direction determines **which ID column stays fixed**:

- Top-down: keep `root_part_id`, advance `current_part_id`.
- Bottom-up: keep `cost_source_id`, advance through ancestor `assembly_id`s.

On valid data, the roll-up results match the top-down calculation. These are two ways of modeling the same formula, not two different cost formulas.

**Note:** `contributions` may have no rows for an assembly that has zero positive cost sources beneath it; `LEFT JOIN` and `COALESCE(...,0)` ensure the report still displays that assembly with 0 under current cost conventions.

## 14. How BOM "Accumulation" Differs from Window-Function Running Totals

In SQL, "cumulative" can also mean a **row-order running total**, such as cumulative revenue across day 1, day 2, day 3. The typical tool is:

```sql
SUM(amount) OVER (
    ORDER BY event_date
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

That is an **order-based running total**; it does not follow parent–child relationships.

| Requirement | Primary mechanism | Example |
| --- | --- | --- |
| Multiply quantities across parent–child levels | Recursive CTE carrying an accumulator | 2 wheels × 20 spokes = 40 spokes/bike |
| Sum contributions from multiple paths to the same part | `GROUP BY` + `SUM(required_qty)` after recursive CTE | 8 + 2 + 4 = 14 bolts |
| Sum direct costs of all nodes in an assembly | Recursive expansion + `SUM(qty × direct_cost)` | 573/bike |
| Running sum across ordered rows | Window `SUM(...) OVER (ORDER BY ...)` | Cumulative daily revenue |

Both techniques can be combined. For instance, after exploding a BOM into path-level cost rows, you can compute the **cumulative cost added up to each row in path order**:

```sql
-- PostgreSQL: running total over BOM explosion results.
WITH RECURSIVE expansion AS (
    SELECT
        part_id,
        1::numeric AS required_qty,
        ARRAY[part_id] AS path_ids,
        0 AS depth
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.path_ids || b.child_part_id,
        e.depth + 1
    FROM expansion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
),
cost_rows AS (
    SELECT
        e.path_ids,
        e.part_id,
        e.required_qty * p.direct_unit_cost AS contributed_cost
    FROM expansion AS e
    JOIN sql226_parts AS p
      ON p.part_id = e.part_id
)
SELECT
    array_to_string(path_ids, ' > ') AS path,
    part_id,
    contributed_cost,
    SUM(contributed_cost) OVER (
        ORDER BY path_ids
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_cost
FROM cost_rows
ORDER BY path_ids;
```

`running_cost` finishes at 573 once all contributions are included, but **intermediate values depend on the `path_ids` presentation sort order**. It does not mean "total cost of the subtree at the current node."

If your goal is the cost of **each subassembly**, use the roll-up methods in sections 12/13, not a row-ordered `SUM(...) OVER (...)`.

## 15. Cycles: Validate Structure Before Trusting Results

A valid BOM must normally **have no cycles**. Example:

```text
Bicycle (100)
    ↓
Wheel (200)
    ↓
Spoke (230)
    ↓
Bicycle (100)   ← invalid cycle
```

Finite material demand cannot be defined under normal manufacturing rules if a bicycle needs wheels, wheels need spokes, and spokes need bicycles. A recursive CTE without cycle protection can loop for a very long time, hit the DBMS recursion limit, or explode quantities exponentially.

### 15.1. Detecting Cycles Instead of Silently Skipping Them

The PostgreSQL example below **intentionally emits a cycle-flagged row**, then stops expanding that branch once a cycle is hit. Unlike section 6, it tells you **which paths are broken**.

```sql
-- PostgreSQL: detect cycles in the structure starting from a root.
WITH RECURSIVE walk AS (
    SELECT
        p.part_id,
        ARRAY[p.part_id] AS visited_ids,
        0 AS depth,
        false AS is_cycle
    FROM sql226_parts AS p
    WHERE p.part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        w.visited_ids || b.child_part_id,
        w.depth + 1,
        b.child_part_id = ANY(w.visited_ids) AS is_cycle
    FROM walk AS w
    JOIN sql226_bom AS b
      ON b.parent_part_id = w.part_id
    WHERE NOT w.is_cycle
      AND w.depth < 20
)
SELECT
    array_to_string(visited_ids, ' > ') AS cycle_path,
    depth
FROM walk
WHERE is_cycle
ORDER BY visited_ids;
```

On the sample data, this query returns **0 rows** because the inserted edges form no cycles.

### 15.2. Testing Cycle Insertion with ROLLBACK

Test only in a **practice database you control**:

```sql
BEGIN;

-- Business error: Spoke contains Bicycle.
INSERT INTO sql226_bom
    (parent_part_id, child_part_id, qty_per_parent)
VALUES (230, 100, 1);

-- Re-run the cycle-check query from section 15.1.
-- It will detect path 100 > 200 > 230 > 100.

ROLLBACK;
```

After `ROLLBACK`, edge `230 → 100` is undone and the structure returns to a valid state.

**The depth limit `depth < 20` is only a safety guard**, not a full validation of the entire BOM. If a valid hierarchy is deeper than 20 levels, calculations get truncated and undercount materials. If a cycle only manifests deeper than the limit, the check query might **miss it**. Systems need data constraints, well-founded depth policies, and thorough cycle validation.

### 15.3. Checking All Roots or All Nodes

Starting only from `100` detects cycles **reachable from 100**. A cycle inside another finished product or an unattached subassembly will go unseen.

To validate the entire model, run a check starting from **every node** or validate DAG acyclicity with dedicated service-layer logic when adding/editing links. Checking from every node can generate many paths and consume heavy resources on large BOMs; choose an appropriate validation workflow rather than running an unbounded query on production data.

Some DBMSs provide a `CYCLE` clause or built-in loop detection in recursive queries; support varies by version.

## 16. Never Use a "Global Visited Set" to Exclude Shared Components

There is a critical difference between **avoiding cycles** and **avoiding visiting a node multiple times**.

In typical path-finding or graph traversal algorithms, developers often mark "already saw node 500, don't visit node 500 again." That works for **counting distinct reachable nodes**, but is **wrong** for a BOM needing total component quantities.

Example:

```text
100 → 200 → 500 : 8 bolts
100 → 300 → 500 : 2 bolts
100 → 500       : 4 bolts
```

If you keep a single `visited_part_ids` set **shared across all branches**, after visiting Bolt once, you would block the other two paths and underreport bolts.

In this lesson's `WITH RECURSIVE`, `visited_ids` is **carried independently on each path row**, so:

- Bolt is accepted along all three distinct paths.
- Only a path **returning to an ID already present on that same path** is treated as a cycle.
- `UNION ALL` preserves every contribution, and the outer `GROUP BY` sums them.

**If a node appears multiple times in the result because it has multiple parents/paths**, that is not necessarily a data error. Inspect path semantics and multiplied quantities instead of blindly deduplicating.

## 17. Leaf Nodes, Intermediate Assemblies, and Purchased Items

In a BOM, we often distinguish:

- **Intermediate nodes / subassemblies**: have at least one outgoing child edge.
- **Leaf nodes**: have no child edges in the BOM under consideration.
- **Purchased items**: materials or assemblies bought externally; may be treated as a leaf under one manufacturing plan yet as a parent assembly under another.

To list leaf nodes under bicycle `100`:

```sql
WITH RECURSIVE expansion AS (
    SELECT
        part_id,
        1::numeric AS required_qty,
        ARRAY[part_id] AS visited_ids,
        0 AS depth
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.visited_ids || b.child_part_id,
        e.depth + 1
    FROM expansion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    e.part_id,
    p.part_name,
    SUM(e.required_qty) AS total_leaf_qty
FROM expansion AS e
JOIN sql226_parts AS p
  ON p.part_id = e.part_id
WHERE NOT EXISTS (
    SELECT 1
    FROM sql226_bom AS b
    WHERE b.parent_part_id = e.part_id
)
GROUP BY e.part_id, p.part_name
ORDER BY e.part_id;
```

The result includes `Tire`, `Rim`, `Spoke`, `Pedal`, `Bolt`, and `Handlebar`. **Frame is not a leaf node** because it has an edge to Bolt, even though Frame has a direct cost of 150.

### Leaf Quantities Alone Cannot Compute All Cost Types

If a catalog stores direct costs only on purchased leaf items, summing leaves can represent material cost. However, if intermediate nodes carry **direct assembly labor** or separate machining costs, a leaf-only report misses them.

In our sample table, summing **only leaf nodes** would miss 150 for the frame. Therefore, clarify whether a report asks:

- "How many leaf components must be purchased?"
- "How many subassemblies at every level are needed for assembly?"
- "What is the purchased raw material cost?"
- "What is the total direct cost of the entire process?"

These four questions refer to the same BOM yet **do not necessarily filter the same set of nodes before `SUM`**.

## 18. Versioned BOMs and Effective Dates

In practice, a finished product ID can have **multiple structural revisions**:

- Before June 1, an assembly uses 4 bolts.
- Starting June 1, engineering updates the design to use 6 bolts.
- Some already-approved production orders must still use the old BOM.
- The same product has variants per factory, market, or customer.

If the BOM table stores historical relationships, the recursive CTE must know **which revision applies to each edge**. A query reading all historical rows without filtering will **multiply wrong quantities**.

### Example Effective-Dated Schema

An extensible design:

```sql
-- Conceptual schema example; do not run on the existing sql226_bom table.
CREATE TABLE bom_versioned (
    bom_line_id    BIGINT PRIMARY KEY,
    parent_part_id INTEGER NOT NULL,
    child_part_id  INTEGER NOT NULL,
    qty_per_parent NUMERIC(18,6) NOT NULL,
    valid_from     DATE NOT NULL,
    valid_to       DATE,
    revision_code  VARCHAR(30) NOT NULL
);
```

When exploding the BOM as of `:as_of_date`, filter effective relationships, for example:

```sql
-- Predicate pattern; :as_of_date is bound by the application.
WHERE b.valid_from <= :as_of_date
  AND (b.valid_to IS NULL OR :as_of_date < b.valid_to)
```

This follows the half-open interval convention **`[valid_from, valid_to)`**: start date inclusive, end date exclusive. The application must standardize effective-date semantics and prevent overlapping revision rows.

**Important:** if you filter only in the anchor while the recursive member still reads all edge revisions, deeper levels will mix quantities from different revisions. Apply the effective-date rule **to every traversed edge**, or pre-filter the active BOM edge set in a non-recursive CTE and recurse over that filtered set.

### Units of Measure and Scrap Rates

Our sample table uses integer quantities and uniform units. Real data may use `kg`, `m`, `pcs`, `liters`, plus unit-conversion factors between parent and child.

If an edge has scrap rate `s`, the required quantity is not necessarily `q`—it depends on business rules. A simple rule might scale by `q/(1-s)` for `0 <= s < 1`, whereas real manufacturing may round per batch or issue lot. **Never fold scrap into `qty_per_parent` without an agreed definition.**

## 19. Quantity Limits, Overflow, and Rounding

In recursive queries, multipliers are **multiplied at each level**, so numbers can grow very fast.

For example, a 10-level structure with a multiplier of 100 per edge:

\[
100^{10} = 10^{20}.
\]

This exceeds the range of many 32-bit and 64-bit integer types. Using too narrow a numeric type can cause overflow errors or wrong results depending on the DBMS.

### Choosing an Appropriate NUMERIC/DECIMAL Type

In PostgreSQL, `1::numeric` lets accumulated quantities use arbitrary-precision `numeric`. Still, that does **not** eliminate practical limits on execution time, memory, and digit count.

In SQL Server, MySQL/MariaDB, and Oracle, `DECIMAL(p,s)` or `NUMBER` have specific precision/scale rules; multiplication results may need an explicit `CAST` back to the shared CTE column type on every recursive step.

When material quantities are fractional, such as `0.25 kg` per assembly, multiply using exact decimal types rather than floating-point numbers when strict precision is required.

### Do Not Round Too Early

Suppose one level requires `0.333 kg` across 3 levels or assemblies. Rounding to integers at each step before multiplying and summing can introduce significant error.

Distinguish:

1. **Theoretical quantity:** product of BOM multipliers kept at high precision.
2. **Warehouse issue quantity:** applying packaging, cutting, and rounding rules at the **material or production-order level**.
3. **Purchasing quantity:** factoring in inventory on hand, scrap, minimum order quantities, and purchasing units.

`ROUND` may belong at the final step or according to defined business rules—never blindly wrap `ROUND(required_qty)` inside the recursive member.

## 20. NULLs and Missing Data in Cumulative Calculations

In our sample tables, `qty_per_parent` is `NOT NULL` and strictly positive; `direct_unit_cost` is also `NOT NULL`. Those constraints keep formulas clean and prevent ambiguous results.

If real data permits `NULL`:

```sql
e.required_qty * b.qty_per_parent
```

evaluates to `NULL` whenever `b.qty_per_parent IS NULL`. Deeper levels continue propagating `NULL`. During `SUM`, SQL **ignores NULL values**, so total costs or quantities can be **silently underreported without warning**.

### `COALESCE` Is Not Always the Right Fix

For example:

```sql
COALESCE(b.qty_per_parent, 1)
```

assumes **a missing BOM quantity means exactly one unit**. That can be a seriously wrong assumption.

Similarly:

```sql
COALESCE(p.direct_unit_cost, 0)
```

treats **a missing cost** as zero cost. If a report explicitly follows a policy of "treat unpriced items as 0 provisionally," state it clearly; if the report is used for cost approval, this rule silently understates product cost.

### Separate Data-Quality Reporting

If a schema allows `NULL` costs or multipliers, validate before rolling up:

```sql
-- Validation query pattern on a schema permitting NULLs:
SELECT parent_part_id, child_part_id
FROM bom_edges
WHERE qty_per_parent IS NULL
   OR qty_per_parent <= 0;

SELECT part_id, part_name
FROM parts
WHERE direct_unit_cost IS NULL;
```

The `bom_edges`/`parts` names here are conceptual; the practice `sql226_...` tables already have constraints disallowing these errors. In production, decide whether to **block calculation**, **surface a missing-data status**, or **apply a rule-based fallback**, rather than silently ignoring `NULL`.

## 21. Cumulative Calculations in Org Charts and Ownership Structures

Carrying an accumulator through recursion is not limited to BOMs.

### Example 1 — Total Employees Across All Subordinate Levels

An employee table with `employee_id` and `manager_id`:

```sql
-- PostgreSQL: subordinate-counting query skeleton.
WITH RECURSIVE team_tree AS (
    SELECT
        employee_id,
        manager_id,
        0 AS depth,
        ARRAY[employee_id] AS visited_ids
    FROM employees
    WHERE employee_id = 10

    UNION ALL

    SELECT
        e.employee_id,
        e.manager_id,
        t.depth + 1,
        t.visited_ids || e.employee_id
    FROM team_tree AS t
    JOIN employees AS e
      ON e.manager_id = t.employee_id
    WHERE t.depth < 30
      AND NOT (e.employee_id = ANY(t.visited_ids))
)
SELECT COUNT(*) - 1 AS subordinate_count
FROM team_tree;
```

This example **counts employee rows below a manager**, without multiplying quantities. It assumes the management structure is a true tree (each employee has at most one manager), no multiple paths reach the same person, and the query is not truncated by depth.

If a person has matrix reporting lines or multiple roles, `COUNT(*)` may count them multiple times; when distinct people are required, define the grain and use `COUNT(DISTINCT employee_id)` appropriately.

### Example 2 — Multiplying Ownership Percentages Across Levels

In an ownership graph, Company A owns 60% of B, and B owns 50% of C. The indirect ownership along that path is:

\[
0.60 \times 0.50 = 0.30 = 30\%.
\]

When **multiple ownership paths** exist, analysts may need to sum path contributions after validating the model and removing invalid links. However, cross-holdings, differing voting shares, and cycles can require **mathematical models more complex than simply summing all paths**. Do not copy the BOM formula directly to corporate ownership without checking domain rules.

### Example 3 — Nested Resources or Directories

A directory contains nested subdirectories; to compute the total size of files across **all descendant levels**, recurse to find all files and `SUM(file_size)`. In a strict directory tree, each file has one path from the root; with symlinks/hard links or multi-parent relations, decide whether to count a file once per link or once per file ID.

**General takeaway:** recursion finds **the relevant contributions across levels**, while the accumulator formula and final aggregation depend on the business question.

## 22. Differences Across PostgreSQL, MySQL/MariaDB, SQL Server, SQLite, and Oracle

The anchor + recursive member + `UNION ALL` pattern appears across many DBMSs, while syntax, recursion limits, type casting, and cycle detection differ.

| DBMS | Common recursive form | Key points for cumulative calculations |
| --- | --- | --- |
| **PostgreSQL** | `WITH RECURSIVE ...` | Supports arrays for paths, `numeric`, `CYCLE` in supported versions; `EXPLAIN` available |
| **MySQL 8.0+** | `WITH RECURSIVE ...` | CTE column types driven by anchor; recursion limited by `cte_max_recursion_depth`; no PostgreSQL arrays |
| **MariaDB** | `WITH RECURSIVE ...` in supported versions | Uses `max_recursive_iterations`; anchor often needs wide `CAST`, especially for path columns |
| **SQL Server** | `WITH cte AS (...)` without `RECURSIVE` keyword | Recursive CTE requires matching column types; `OPTION (MAXRECURSION n)` sets limit; `varchar(max)` for paths |
| **SQLite** | `WITH RECURSIVE ...` | Can use string paths + `instr`/`printf`; recursive member restricts aggregates/window functions |
| **Oracle Database** | Recursive subquery factoring in `WITH`; also `CONNECT BY` | Column alias list, `CYCLE`/cycle rules, and types follow Oracle syntax; do not assume PostgreSQL's `RECURSIVE` keyword |

### 22.1. MySQL 8.0+/MariaDB: Using String Paths Instead of Arrays

Skeleton query for MySQL/MariaDB using `sql226_parts`/`sql226_bom` with the same columns:

```sql
-- MySQL 8.0+ / MariaDB versions supporting recursive CTEs.
WITH RECURSIVE expansion AS (
    SELECT
        part_id,
        CAST(1 AS DECIMAL(30,0)) AS required_qty,
        0 AS depth,
        CAST(part_id AS CHAR(2000)) AS visited_csv
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        CAST(e.required_qty * b.qty_per_parent AS DECIMAL(30,0)),
        e.depth + 1,
        CONCAT(e.visited_csv, ',', b.child_part_id)
    FROM expansion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND FIND_IN_SET(b.child_part_id, e.visited_csv) = 0
)
SELECT
    part_id,
    SUM(required_qty) AS total_required_qty
FROM expansion
GROUP BY part_id
ORDER BY part_id;
```

`FIND_IN_SET` searches for the child ID in a comma-separated ID list. Since `part_id` is an integer, IDs cannot contain commas internally. For string IDs or values containing delimiters, choose a collision-free path encoding.

**Limitations:** `CHAR(2000)` only illustrates a path length and can be exceeded on deep or wide structures; how overly long strings are handled depends on version and SQL mode. `DECIMAL(30,0)` also caps integer digits at 30; if multiplier products grow larger, widen the numeric type. Queries can also hit server recursion limits even when the logical condition allows deeper traversal.

In MySQL/MariaDB, do not put `SUM(...)` directly as an aggregate inside the recursive member; recurse to generate path contributions, then `GROUP BY`/`SUM` **in the outer `SELECT`**.

### 22.2. SQL Server: WITH and MAXRECURSION

On SQL Server, syntax uses `WITH` rather than `WITH RECURSIVE`:

```sql
-- SQL Server: assumes dbo.sql226_parts and dbo.sql226_bom exist.
WITH expansion AS (
    SELECT
        p.part_id,
        CAST(1 AS decimal(28,0)) AS required_qty,
        CAST(0 AS int) AS depth,
        CAST('/' + CONVERT(varchar(20), p.part_id) + '/'
            AS varchar(max)) AS visited_path
    FROM dbo.sql226_parts AS p
    WHERE p.part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        CAST(e.required_qty * b.qty_per_parent
            AS decimal(28,0)),
        e.depth + 1,
        CAST(e.visited_path
             + CONVERT(varchar(20), b.child_part_id) + '/'
             AS varchar(max))
    FROM expansion AS e
    JOIN dbo.sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND CHARINDEX(
          '/' + CONVERT(varchar(20), b.child_part_id) + '/',
          e.visited_path
      ) = 0
)
SELECT
    part_id,
    SUM(required_qty) AS total_required_qty
FROM expansion
GROUP BY part_id
ORDER BY part_id
OPTION (MAXRECURSION 100);
```

`MAXRECURSION 100` caps maximum recursion steps in SQL Server; exceeding it raises an error. Setting `0` disables this default option cap in SQL Server, yet **should never be used to bypass safety** on a BOM that might contain cycles.

The string `'/100/200/500/'` wraps every ID with delimiters on both sides, preventing `10` from matching `100` when checking visited nodes. This illustrates the technique for integer IDs; in production, review string length, collation, and appropriate cycle-detection methods.

### 22.3. SQLite: WITH RECURSIVE and instr

SQLite lacks PostgreSQL-style array types, so it can use a path string:

```sql
-- SQLite:
WITH RECURSIVE expansion(part_id, required_qty, depth, path_text) AS (
    SELECT
        part_id,
        CAST(1 AS INTEGER),
        0,
        printf('/%d/', part_id)
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.depth + 1,
        e.path_text || printf('%d/', b.child_part_id)
    FROM expansion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND instr(e.path_text, printf('/%d/', b.child_part_id)) = 0
)
SELECT part_id, SUM(required_qty) AS total_required_qty
FROM expansion
GROUP BY part_id
ORDER BY part_id;
```

This assumes `part_id` is a valid integer without delimiter characters. On large structures, SQLite's 64-bit integer type may overflow when multiplying quantities across many levels; do not rely on implicit numeric type conversion to preserve exact precision.

### 22.4. Oracle: Recursive Subquery Factoring

Oracle can express recursive structures using `WITH` and a column alias list:

```sql
-- Oracle Database (skeleton):
WITH expansion (
    part_id,
    required_qty,
    depth
) AS (
    SELECT
        p.part_id,
        CAST(1 AS NUMBER(28,0)),
        0
    FROM sql226_parts p
    WHERE p.part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        CAST(e.required_qty * b.qty_per_parent AS NUMBER(28,0)),
        e.depth + 1
    FROM expansion e
    JOIN sql226_bom b
      ON b.parent_part_id = e.part_id
)
SELECT
    part_id,
    SUM(required_qty) AS total_required_qty
FROM expansion
GROUP BY part_id;
```

This short skeleton highlights **Oracle's column list, multiplication, and `WITH` syntax**; it **lacks cycle protection**, so only run it on data verified to be a DAG. Oracle provides a `CYCLE` clause in recursive subquery factoring as well as `CONNECT BY` capabilities for hierarchies; when running on potentially cyclic data, add appropriate loop detection and limits.

**Do not copy PostgreSQL's `ARRAY[...]`/`ANY` or `::numeric` syntax verbatim to Oracle**, as they are not portable.

### 22.5. PostgreSQL and the CYCLE Clause

Modern PostgreSQL supports the `CYCLE` clause to flag paths revisiting a node. PostgreSQL also supports array columns as used in our examples.

When using `CYCLE`, specify **all columns forming the node identity** (for example, `(tenant_id, part_id)`), rather than a non-unique column alone. `CYCLE` helps express loop detection, but does not replace **data governance**: a cyclic BOM must trigger warnings, be excluded from costing runs, or be handled per explicit business rules.

## 23. Performance and Indexing of BOM Explosion

Every step in the recursive member performs:

```sql
JOIN sql226_bom AS b
  ON b.parent_part_id = e.part_id
```

Thus, when walking from parent to child, an index on `parent_part_id` helps. In our practice table, the primary key is `(parent_part_id, child_part_id)`, which typically creates a B-tree index leading with `parent_part_id`—well suited for looking up a parent's children.

When walking **upward from child to parent** as in section 13, the query needs:

```sql
JOIN sql226_bom AS b
  ON b.child_part_id = e.assembly_id
```

An index leading with `parent_part_id` is generally ineffective for lookups by `child_part_id`. In PostgreSQL, you can add a secondary index:

```sql
CREATE INDEX ix_sql226_bom_child_parent
ON sql226_bom (child_part_id, parent_part_id);
```

This helps when frequently querying **which assemblies use a given component** or running bottom-up cost roll-ups. Do not add indexes blindly if tables are tiny or queried rarely; indexes incur storage and write overhead.

### Result Size Depends on Path Count, Not Just Node Count

A BOM may have only a few thousand part IDs yet generate huge numbers of combined paths if subassemblies are reused across many levels. `WITH RECURSIVE` expands every path and can produce **far more rows than nodes or edges**.

For instance, with two branches per level, path count grows rapidly with depth. Even with optimal indexes, the query still has to process every semantic contribution.

Ways to reduce cost where appropriate:

- Start only from **the roots that actually need computing**.
- Filter **BOM revisions** and product configurations before recursing.
- Enforce sensible depth limits and cycle alerts instead of unbounded expansion.
- Index according to traversal direction: `parent_part_id` for top-down, `child_part_id` for bottom-up.
- For multiple production orders of the same finished product, consider **aggregating order quantities at the root before exploding the BOM**.
- Cache or materialize roll-up results per **revision/configuration** when recomputation is expensive and invalidation rules are well defined.
- Inspect `EXPLAIN` and actual row counts on representative data; never extrapolate from a 14-edge toy table.

### PostgreSQL EXPLAIN

```sql
EXPLAIN
WITH RECURSIVE explosion AS (
    SELECT part_id, 1::numeric AS qty, 0 AS depth
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT b.child_part_id,
           e.qty * b.qty_per_parent,
           e.depth + 1
    FROM explosion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
)
SELECT part_id, SUM(qty)
FROM explosion
GROUP BY part_id;
```

This `EXPLAIN` example **only illustrates a recursive CTE plan on data assumed to be acyclic**; it does not replace the cycle-check query in section 15. PostgreSQL may display `Recursive Union`, `WorkTable Scan`, joins, and aggregates; actual plans vary with statistics and version.

`EXPLAIN` does not execute the query; `EXPLAIN ANALYZE` **does execute it**, so run it only in approved environments with proper safety bounds.

## 24. Correctness Under Concurrent Updates and Snapshots

In a manufacturing system, BOMs and component costs may be modified while a costing report is running.

If a cost calculation spans **multiple separate SQL statements**—for example, fetching the BOM at time A and fetching costs at time B—the data can reflect **two inconsistent versions**. A component's BOM quantity and price might change between reads.

Putting the recursive CTE and cost join **inside a single SQL query** generally lets the statement read a consistent view according to the DBMS's transaction semantics. Exact consistency guarantees still depend on the engine and isolation level.

### Reports Must Tie to BOM Revision and Price Snapshot

If a product's cost is finalized under `revision R12`, record or specify:

- `product_id`, `revision`, and product configuration.
- Effective date/timestamp used to select edges.
- Approved unit price/cost set at that point.
- Currency and units of measure.
- Scrap and rounding policies.
- Cycle-check and missing-data status.
- Calculation timestamp and report batch ID.

Never treat today's query returning `573` as proof that the cost of **all historical orders** was 573 if BOM quantities or material prices changed over time.

### One SQL Query Does Not Replace Version Management

When BOMs are dynamically configured or span multiple external systems, both structure and costs may need to be frozen into a **committed data snapshot**. `WITH RECURSIVE` only computes over whatever data the query sees; it does not invent historical versioning or synchronize external systems.

## 25. Common Mistakes in Recursive Rollups

| Symptom | Cause | How to fix |
| --- | --- | --- |
| 1 bike has 2 wheels yet counts only 20 spokes | Took child qty per wheel, forgot to multiply by parent wheel qty | Use `required_qty * qty_per_parent` at every step |
| Bolt count is 3 instead of 14 | Used `COUNT(*)` over the three paths | Use `SUM(required_qty)` grouped by `part_id` |
| Bolt count is 8 or 10 instead of 14 | Deduplicated paths with same `part_id` too early | Keep `UNION ALL` and sum after traversing all branches |
| One part appears 3 times so assumed it's a bug | BOM is a DAG with multiple paths | Retain path info, verify each contribution, then group |
| Wheel cost double-counted | Subassembly price already includes children yet child costs were also added | Distinguish direct cost from rolled-up cost |
| Frame cost missing | Summed only leaf nodes even though frame has direct cost and children | Sum direct costs of all nodes per model |
| Recursive SQL runs forever or hits recursion limit | Cycle exists in BOM | Detect cycles, block on insert, add safety limits |
| Query finishes yet deep materials are missing | `depth < n` truncated a valid deep BOM | Establish real max depth and alert when threshold exceeded |
| Reused part ID blocked by "visited" check | Used global visited set instead of per-path | Keep an independent path per recursive row |
| Multi-product part counts mixed together | Forgot to carry `root_part_id` when grouping per product | Carry root ID and group by root + component |
| Production total lower than demand | Forgot to multiply by ordered product quantities | Seed `finished_qty` in anchor or multiply unit BOM afterward |
| Rollup wrong across revision changes | Multiple revisions' edges read together | Filter active BOM revision before or at every step |
| Quantity becomes `NULL` or sum undercounts | Missing multiplier/cost and `SUM` ignores NULLs | Validate data quality; avoid blind `COALESCE` |
| Quantity product overflows | Numeric type too small or too many levels | Choose sufficiently wide `NUMERIC`/`DECIMAL` and sensible bounds |
| Cost off due to early rounding | Rounded at each level before multiplying/summing | Round at the stage defined by business rules |
| Assumed CTE output is ordered as a tree | Recursive queries do not guarantee display order | Add `ORDER BY` on final `SELECT` with sort key/path |
| Bottom-up query runs slowly | Missing index on `child_part_id` | Evaluate reverse index and execution plan |
| Computing costs for all assemblies too heavy | Exploded every path from every root | Scope targets, batch compute, and cache per revision if needed |

## 26. Practice Exercises

These exercises use `sql226_parts` and `sql226_bom` created in section 5. Recreate them only if working in a fresh practice database.

### Exercise 1 — Multiplying Quantities Along One Path

A BOM has `A → B` with quantity 3, `B → C` with quantity 4, and `C → D` with quantity 5. How many D does one A need? How many D are needed to produce 7 A?

### Exercise 2 — Aggregating Across Multiple Paths

A finished product requires:

- 5 bolts directly.
- Two subassemblies X, each requiring 3 bolts.
- One subassembly Y, requiring 4 bolts.

Compute total bolts for one finished product and explain why `COUNT(DISTINCT part_id)` does not compute the quantity.

### Exercise 3 — `COUNT` vs. `SUM`

On bicycle `100`, how many rows with `part_id = 500` does the BOM explosion query produce? What do `COUNT(*)`, `SUM(required_qty)`, and `COUNT(DISTINCT part_id)` return for the bolt group?

### Exercise 4 — Writing a Recursive CTE for One Root

Write a PostgreSQL `WITH RECURSIVE` query retrieving all paths from `part_id = 100`, carrying `required_qty` and `depth`. You may use an array `visited_ids` to prevent loops along each path.

### Exercise 5 — Summing Spoke and Bolt Demand

Using the CTE from Exercise 4, return `part_id` and total required quantity for one bicycle. State the results for spoke `230` and bolt `500`.

### Exercise 6 — Cost of the Bicycle

Reconcile the costs:

- Tires at 40/unit, need 2.
- Rims at 60/unit, need 2.
- Spokes at 3/unit, need 40.
- Frame at 150/unit, need 1.
- Pedals at 20/unit, need 2.
- Bolts at 2/unit, need 14.
- Handlebar at 35/unit, need 1.

Compute the total and explain why `direct_unit_cost` on Wheel must be 0 in our dataset when there is no separate wheel-assembly labor charge.

### Exercise 7 — Multiple Finished Products

Use roots `100` and `900`. Write a recursive CTE carrying `root_part_id`. Return demand for `part_id = 500` per root and total unit cost for each bicycle. State the expected numbers.

### Exercise 8 — Production Order

Suppose a production order requests 10 standard bicycles and 5 mini bicycles. Compute spoke demand, bolt demand, and total cost from the sample data. Describe two ways to incorporate order quantities: multiplying after computing unit BOMs vs. initializing `required_qty` to the finished quantity in the anchor.

### Exercise 9 — Computing Rolled-Up Cost for Every Assembly

Write a top-down query starting from **every node** and using `GROUP BY assembly_id` to compute `rolled_up_unit_cost`. What is the cost of one wheel and one frame?

### Exercise 10 — Walking Upward from Cost to Assemblies

In the bottom-up direction, starting from spoke `230`:

1. How much cost does one spoke contribute to itself?
2. What is the spoke cost inside one wheel?
3. What is the spoke cost inside one standard bicycle?

Write out the multiplication along each upward edge.

### Exercise 11 — Distinguishing Cycles from Shared Components

Why do `100 → 200 → 500` and `100 → 300 → 500` **not form a cycle**, even though node 500 appears twice in the result? Why is `100 → 200 → 230 → 100` a cycle? In a cycle-guarding query, should the visited set belong to **each path** or the entire tree?

### Exercise 12 — Incomplete Cost Data

If Frame's `direct_unit_cost` were replaced with `NULL` in a schema allowing NULLs, what problem could `SUM(required_qty * direct_unit_cost)` cause? Is `COALESCE(NULL,0)` always right? How would you design a data-quality alert?

### Exercise 13 — Revisions and Depth Limits

A BOM has revisions R1 and R2, both declaring `200 → 230` but requiring 20 and 22 spokes respectively. If the recursive CTE does not filter revisions, how could one two-wheeled bicycle be miscalculated? Does `depth < 20` guarantee every valid structure is fully calculated?

### Exercise 14 — Choosing the Right Technique

For each requirement below, pick the primary technique:

1. Total spokes needed for 10 bicycles.
2. Complete rolled-up cost of every assembly.
3. Cumulative daily revenue over a month.
4. List of all leaf part IDs belonging to a bicycle.
5. Which finished products use bolts.
6. Detecting `A → B → C → A`.

## 27. Suggested Solutions

**Exercise 1:** One A needs `3 × 4 × 5 = 60` D. Seven A need `7 × 60 = 420` D.

**Exercise 2:** Total bolts = `5 + (2 × 3) + 4 = 15`. `COUNT(DISTINCT part_id)` sees only one bolt ID and ignores the quantities contributed by the three branches.

**Exercise 3:** There are **3 path rows** reaching `500`; `COUNT(*) = 3`, `SUM(required_qty) = 14`, and `COUNT(DISTINCT part_id) = 1`.

**Exercise 4:** A PostgreSQL solution:

```sql
WITH RECURSIVE expansion AS (
    SELECT
        part_id,
        1::numeric AS required_qty,
        0 AS depth,
        ARRAY[part_id] AS visited_ids
    FROM sql226_parts
    WHERE part_id = 100

    UNION ALL

    SELECT
        b.child_part_id,
        e.required_qty * b.qty_per_parent,
        e.depth + 1,
        e.visited_ids || b.child_part_id
    FROM expansion AS e
    JOIN sql226_bom AS b
      ON b.parent_part_id = e.part_id
    WHERE e.depth < 20
      AND NOT (b.child_part_id = ANY(e.visited_ids))
)
SELECT
    part_id,
    required_qty,
    depth,
    array_to_string(visited_ids, ' > ') AS path
FROM expansion
ORDER BY visited_ids;
```

**Exercise 5:** Replace the final `SELECT` of the CTE in Exercise 4 with:

```sql
SELECT part_id, SUM(required_qty) AS qty
FROM expansion
WHERE depth > 0
GROUP BY part_id
ORDER BY part_id;
```

Result: `230 = 40`, `500 = 14`. This `SELECT` must immediately follow the CTE definition, not run separately once the CTE is out of scope.

**Exercise 6:** `2×40 + 2×60 + 40×3 + 1×150 + 2×20 + 14×2 + 1×35 = 573`. Under the **direct-cost excluding children** model, Wheel has a direct cost of 0 because tire/rim/spoke/bolt costs are already summed on the child nodes. If there is separate wheel-assembly labor, put **only that labor cost** into Wheel's direct cost.

**Exercise 7:** Standard bicycle `100` needs **14 bolts** and costs **573**; mini bicycle `900` needs **12 bolts** and costs **534**. The query must carry `root_part_id` in both anchor and recursive member and group by root.

**Exercise 8:** Spokes `10×40 + 5×40 = 600`; bolts `10×14 + 5×12 = 200`; cost `10×573 + 5×534 = 8400`. Multiplying in the anchor or multiplying per-unit BOM outputs afterward are both valid as long as data and units are consistent.

**Exercise 9:** One wheel costs `40 + 60 + 20×3 + 4×2 = 168`. One frame costs `150 + 2×2 = 154`. To compute for all nodes, anchor from `sql226_parts` with no root-limiting `WHERE`, carry `assembly_id` through recursion, and group by assembly ID.

**Exercise 10:** Direct cost of one spoke = **3**. For a wheel: `20×3 = 60`. For a standard bicycle: `2×20×3 = 120`. Bottom-up walks from `230` up to `200`, then up to `100`, multiplying by the parent→child edge multiplier when stepping to each parent.

**Exercise 11:** Both paths to `500` end at a shared component without **revisiting a node already on the same path**. Path `100→200→230→100` returns to the starting node, forming a cycle. `visited_ids` must be maintained **per path**, not as a shared set blocking every subsequent visit to a component.

**Exercise 12:** `NULL` prevents the frame's cost contribution from being added; `SUM` skips `NULL` values and underreports the total. `COALESCE(...,0)` is valid only if an approved policy treats unknown costs as 0; otherwise, detect missing costs and block or flag incomplete results.

**Exercise 13:** If both the 20-spoke and 22-spoke links are traversed, two wheels get summed as `2×20 + 2×22 = 84` spokes instead of 40 or 44 for a single revision. `depth < 20` merely caps traversal; valid structures deeper than 20 levels would still get truncated and undercounted.

**Exercise 14:** (1) Recursive CTE multiplying factors + `SUM` per part, then multiply by bike count. (2) Roll-up across all assemblies or bottom-up from cost sources. (3) Window `SUM(...) OVER (ORDER BY ...)`. (4) Recursive CTE + `NOT EXISTS` checking child edges. (5) Upward query from component to ancestors via `child_part_id`. (6) Path-based cycle detection or DBMS-native `CYCLE`.

## 28. Cleaning Up Practice Data

After finishing the lesson and confirming the two tables below were **created by you** in a practice database:

```sql
DROP TABLE sql226_bom;
DROP TABLE sql226_parts;
```

Drop `sql226_bom` before `sql226_parts` because it has foreign keys referencing `sql226_parts`. Never run `DROP TABLE` on a production database or tables containing shared data.

## 29. Conclusion

**Cumulative calculations in component hierarchies with SQL follow the rule: "multiply along each path, sum across paths."** At each recursive step, carry `required_qty` and update it via `required_qty × qty_per_parent`; once all branches are traversed, use `GROUP BY` and `SUM(required_qty)` to find total demand per component. For costing, multiply quantities by **direct cost excluding children** and sum; for per-assembly costing, either retain the assembly's root ID or propagate contributions upward from components to ancestors.

A correct recursive query requires more than `WITH RECURSIVE` syntax: you must verify **quantity units, cost semantics, multiple paths to shared parts, cycles, depth limits, numeric types, BOM revisions, and data point-in-time consistency**. Avoid using `DISTINCT` to drop valid path contributions and avoid treating an already rolled-up assembly cost as a direct cost to be summed again with its subcomponents. Once these assumptions are clear, SQL can express and verify multi-level cumulative calculations transparently and reproducibly for manufacturing, structural management, or hierarchical analytics.
