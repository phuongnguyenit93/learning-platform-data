# Checking Parent-Child Relationships, Cycles, and Hierarchy Depth

## 1. Why Foreign Key Checks Alone Are Not Enough

Suppose an e-commerce platform organizes product categories in a parent–child hierarchy. Category `Electronics` is the root; `Phones` sits under `Electronics`; `Accessories` sits under `Phones`. The data table can contain defects that are hard to see if you only inspect columns individually:

- A category declares a nonexistent `parent_id`: an **orphan node**.
- A category in **tenant B** references a category belonging to **tenant A**.
- A category lists itself as its own parent.
- Three categories `F → G → H → F` form a **cycle**, even though every `parent_id` finds a matching row.
- One branch is **four edges** long while the contract allows at most **three levels below the root**.

In the **DATA_QUALITY** module, these are **referential integrity** and hierarchy structure checks. They help ensure **consistency** and **validity** across records rather than merely validating formats. A syntactically valid parent key pointing to the wrong entity is still a data quality defect.

A `FOREIGN KEY` constraint prevents certain defects when tables are managed with DB constraints, yet it **does not automatically forbid cycles**, **does not enforce maximum depth**, and **does not prove the tree fits business rules**. In data lakes, staging areas, CDC streams, or multi-source batch loads, foreign keys may not even be declared or enforceable before data is complete.

**Direction of this lesson:** use a clear parent–child model, verify each relationship, walk ancestor chains to detect cycles, measure depth under a fixed convention, and integrate checks into monitorable, replayable SQL/Java pipelines.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **parent key existence**, **in-scope links**, **absence of cycles**, and **valid depth**.
2. Properly specify structural contracts as **tree**, **forest**, or **DAG** before checking.
3. Detect **orphans**, **cross-tenant parents**, **self-loops**, **multi-node cycles**, and **hierarchy depth violations**.
4. Use a **PostgreSQL recursive CTE** walking upward from every node to its ancestors, with cycle prevention and scan caps to prevent infinite queries.
5. Use **Java 17** to reproduce check outcomes under matching keys, depth policies, and datasets.
6. Measure violation rates, coverage, and subtree blast radius; design quality gates, quarantine, alerting, and replay.

## 2. Lock Down the Model: Tree, Forest, or Directed Graph?

A common representation is an **adjacency list**: each row holds its own key and its parent's key.

```text
category(
  tenant_id,
  category_id,
  parent_category_id,  -- NULL if root
  ...
)
```

With unique key `(tenant_id, category_id)`, each row has **at most one parent** because there is only one `parent_category_id` column. Yet "at most one parent" is not enough to form a tree: orphans, cycles, or policy-violating multiple roots can still occur.

| Model | Relationship Rules | Necessary Conditions |
|---|---|---|
| **Tree** | One root, other nodes have exactly one parent; all reach the root. | No orphans, no cycles, one root per scope. |
| **Forest** | Multiple roots allowed; each component is a tree. | No orphans, no cycles; root count follows policy. |
| **DAG** | A node may have multiple parents, yet no cycles exist. | Requires a separate **edge table** and different algorithm; one parent column cannot represent multiple parents. |
| **General graph** | Cycles may be allowed. | Flag cycle errors only if the **business actually forbids them**. |

This lesson uses a **per-tenant forest**, where each tenant may have one or more roots if stated in the contract; the hands-on example requires **strictly one root per tenant**. Policies like "single root," "multiple roots," or "suspended items have no parent" must be confirmed by the data owner rather than applying one global rule arbitrarily.

### 2.1. Keys and Scope Must Be Consistent

With multiple tenants, a valid relationship is typically:

\[
(\mathrm{child.tenant\_id},\mathrm{child.parent\_id})
\longrightarrow
(\mathrm{parent.tenant\_id},\mathrm{parent.category\_id})
\]

If you only join `child.parent_id = parent.category_id`, a tenant B category could accidentally adopt a tenant A category as its parent. Conversely, if `category_id` values are numbered **repeatedly across tenants**, finding the same code in another tenant does not prove that was the parent the source actually intended. To conclude **cross-tenant** with high confidence, there should be a global ID or the parent's tenant identifier in the payload.

In the sample dataset below, category codes are chosen **globally unique across both tenants**, allowing cross-tenant references to be identified by global lookup. In production, follow the source system's exact key contract.

### 2.2. Depth Convention

Pick a fixed convention:

- A root node has **depth 0**.
- A direct child of the root has **depth 1**.
- A grandchild of the root has **depth 2**.
- Each step following an edge from child to parent increases the **traversed edge count** by 1.

If the threshold `max_depth = 3`, a node at depth 3 **passes**, while a node at depth 4 **exceeds**. Do not confuse **depth** with **tree height** or UI "level" starting at 1. If a screen calls the root *level 1*, that corresponds to depth 0 in this lesson.

Depth is meaningful only once a **path to a root** is established. For cycles, orphans, or cross-tenant links, never arbitrarily assign a final depth and mark them passing.

## 3. Five Invariants of Parent–Child Integrity

Illustrative contract:

| Rule ID | Invariant to Maintain | Example Defect |
|---|---|---|
| `DQ-REF-KEY` | Key `(tenant_id,category_id)` is present and unique in snapshot. | Two records sharing the same category code in one tenant. |
| `DQ-REF-PARENT` | Every non-null `parent_category_id` must find **one parent in the same tenant**. | `E → X` yet `X` does not exist. |
| `DQ-REF-SELF` | `category_id != parent_category_id` when parent is present. | `I → I`. |
| `DQ-REF-CYCLE` | Walking parent chains from **any node**, never revisit a visited node. | `F → G → H → F`. |
| `DQ-REF-DEPTH` | For nodes reaching a root, edges to root must not exceed `max_depth`. | `C2` at depth 4. |

Additional rules may include:

- `DQ-REF-ROOT`: root count per tenant complies with policy.
- `DQ-REF-ACTIVE`: parent is active at time of use; do not link active nodes to expired parents if forbidden by policy.
- `DQ-REF-TYPE`: a category type may only sit under permitted parent types.
- `DQ-REF-ORGANIZATION`: parent relationship must fall within the same business unit, region, or security scope per contract.

**Distinguishing quality dimensions:** `parent_id = 'X'` can be **complete** in presence and **valid** as a text type, yet **inconsistent / lacking referential integrity** if `X` does not exist. A structurally valid tree can still be **inaccurate** if the parent category was assigned wrong in business terms; reconciliation against an authoritative catalog is required.

### 3.1. Check Statuses Should Be Kept Distinct

| Outcome | Meaning | Typical Action |
|---|---|---|
| `PASS` | Has a valid path to root within depth limit; prerequisites confirmed. | Pass structural checks. |
| `FAIL` | Evidence of violation, such as orphan/cycle/depth exceeded. | Record reason, quarantine, or block publish depending on impact. |
| `NOT_APPLICABLE` | Rule does not apply per contract, e.g., mandatory parent check on roots. | Exclude from that rule's denominator; check roots via other rules. |
| `NOT_EVALUATED` | Insufficient reliable evidence to conclude, e.g., missing parent snapshot, key conflict, or scan cap hit. | Resolve prerequisites/infrastructure; lowers coverage. |

A row can have **one final structural classification** and multiple atomic rule failures. Do not count five reason codes as five defective records if the same single category is affected.

## 4. Example: 15 Categories Across Two Tenants

Assume snapshot `S-2026-12-10` has strictly **15 nodes**, policy `max_depth = 3`, and each tenant must have **one root**.

| Tenant | category_id | parent_category_id | Expected Parent Chain or Incident |
|---|---|---|---|
| T1 | `R1` | `NULL` | Root, depth 0. |
| T1 | `A` | `R1` | `A → R1`, depth 1. |
| T1 | `B` | `A` | `B → A → R1`, depth 2. |
| T1 | `C` | `B` | `C → B → A → R1`, depth 3. |
| T1 | `C2` | `C` | `C2 → C → B → A → R1`, **depth 4**. |
| T1 | `D` | `R1` | `D → R1`, depth 1. |
| T1 | `E` | `X` | **Orphan**: `X` does not exist. |
| T1 | `F` | `G` | Cycle `F → G → H → F`. |
| T1 | `G` | `H` | Same three-node cycle. |
| T1 | `H` | `F` | Same three-node cycle. |
| T1 | `I` | `I` | Self-reference: self-loop. |
| T2 | `R2` | `NULL` | Root, depth 0. |
| T2 | `K` | `R2` | `K → R2`, depth 1. |
| T2 | `L` | `K` | `L → K → R2`, depth 2. |
| T2 | `J` | `R1` | **Cross-tenant**: parent `R1` belongs to T1. |

Graph components illustrated:

```mermaid
flowchart LR
    R1["T1 / R1: root"] --> A["A: depth 1"]
    A --> B["B: depth 2"]
    B --> C["C: depth 3"]
    C --> C2["C2: depth 4, FAIL"]
    R1 --> D["D: depth 1"]
    X["X: nonexistent"] -.-> E["E: orphan"]
    F["F"] --> G["G"]
    G --> H["H"]
    H --> F
    I["I: self-loop"] --> I
    R2["T2 / R2: root"] --> K["K"]
    K --> L["L"]
    R1 -.-> J["T2 / J: wrong tenant"]
```

**Diagram convention:** arrows show **parent → child** on valid branches, while dashed lines or loops denote defective references. In the data table, `parent_category_id` always points **from child to parent**. For cycles, reversing edges around a loop remains a cycle.

### 4.1. Expected Outcomes

| Status Group | Nodes | Count |
|---|---|---:|
| `PASS` | `T1/R1, A, B, C, D`; `T2/R2, K, L` | **8** |
| `DEPTH_EXCEEDED` | `T1/C2` | **1** |
| `ORPHAN` | `T1/E` | **1** |
| `CROSS_TENANT_PARENT` | `T2/J` | **1** |
| `CYCLE` | `T1/F, G, H` | **3** |
| `SELF_LOOP` | `T1/I` | **1** |
| **Total** | | **15** |

The **valid-node rate** across all structural classifications is `8/15 ≈ 53.33%`, and the **evidenced-defect node rate** is `7/15 ≈ 46.67%`. Specifically, the four cycle-related nodes, including self-loop, account for `4/15 ≈ 26.67%`.

In this example, every node was evaluated to a structural conclusion; if references are missing due to an unloaded partition or recursion hits a safety limit, we get `NOT_EVALUATED` and must report **evaluation coverage** separately.

## 5. Detecting Invalid Parent Links with SQL

Suppose the real staging table has fields:

```text
staging_categories(
    snapshot_id         text,
    tenant_id           text,
    category_id         text,
    parent_category_id  text,
    source_system       text,
    ingested_at         timestamptz
)
```

The desired snapshot key is `(snapshot_id, tenant_id, category_id)`. In the raw layer, multiple rows with the same key may arrive from CDC/retries; before analyzing the tree, select **a single verified snapshot version** rather than using `DISTINCT` to hide conflicts.

### 5.1. Preflight: Missing or Duplicate Keys

```sql
-- Missing keys or parent set to empty string instead of NULL.
SELECT
    snapshot_id,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
           OR category_id IS NULL OR BTRIM(category_id) = ''
    ) AS invalid_node_keys,
    COUNT(*) FILTER (
        WHERE parent_category_id = ''
    ) AS empty_parent_id
FROM staging_categories
WHERE snapshot_id = :snapshot_id
GROUP BY snapshot_id;

-- Duplicate node keys within the same snapshot.
SELECT tenant_id, category_id, COUNT(*) AS receipts
FROM staging_categories
WHERE snapshot_id = :snapshot_id
GROUP BY tenant_id, category_id
HAVING COUNT(*) > 1;
```

If missing keys, duplicates, or unresolved versions remain, **do not certify** traversal results over the rest of the data. With `NULL` keys, `GROUP BY` lumps multiple rows into one group and `=` JOINs fail to match null; never treat a null group as a valid category. Distinguish `NULL` parent (root per contract) from `''` (invalid/unnormalized input per contract).

### 5.2. Orphans and Cross-Tenant References

Once data has unique keys within the snapshot:

```sql
WITH nodes AS (
    SELECT tenant_id, category_id, parent_category_id
    FROM staging_categories
    WHERE snapshot_id = :snapshot_id
)
SELECT
    child.tenant_id,
    child.category_id,
    child.parent_category_id,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM nodes AS other
            WHERE other.category_id = child.parent_category_id
              AND other.tenant_id <> child.tenant_id
        ) THEN 'CROSS_TENANT_PARENT_CANDIDATE'
        ELSE 'ORPHAN'
    END AS reason_code
FROM nodes AS child
LEFT JOIN nodes AS parent
  ON parent.tenant_id = child.tenant_id
 AND parent.category_id = child.parent_category_id
WHERE child.parent_category_id IS NOT NULL
  AND parent.category_id IS NULL;
```

For `T1/E`, the statement returns `ORPHAN`. For `T2/J`, it returns `CROSS_TENANT_PARENT_CANDIDATE` because code `R1` exists only in T1. This is a **reconciliation signal** if codes are not globally unique; to conclude "wrong-tenant reference" with certainty, you need a global parent identifier or `parent_tenant_id` emitted by the source.

**Self-loops do not appear in this query's output:** for `I → I`, the JOIN finds `I` itself as the parent, so `parent.category_id IS NULL` is false. Self-loops must be checked separately via `category_id = parent_category_id` (or via the recursive traversal below); never confuse "parent exists" with "valid parent relationship."

**Limitation:** this query only examines **one direct parent step**. It does not detect the `F–G–H–F` cycle, does not determine `C2`'s depth, and does not reveal whether a node's grandparent is an orphan. You must walk the entire ancestor chain.

## 6. PostgreSQL: Detecting Cycles and Depth from **Every Node**

If you only walk **top-down from roots to children**, `R1` and `R2` yield valid branches; however, `F/G/H` form a disconnected cycle, **not attached to any root**, and would be missed entirely. The safe way to check all nodes is:

1. Start traversal **once per node**.
2. Follow `parent_category_id` **upward toward parents**, always preserving `tenant_id`.
3. Track visited nodes in `visited`; encountering an already-seen node signals a **cycle**.
4. Stop at `parent IS NULL` (root reached), missing parent, cycle, or safety limit.
5. Record an official **depth** only when a valid root is reached.

### 6.1. Self-Contained PostgreSQL Example

The query below contains **all 15 nodes** from Section 4. It uses `MAX_SCAN_HOPS = 100` as an illustrative safety limit and `MAX_DEPTH = 3` as the business rule. `100` is a **scan** cap to protect the job, **not** the valid depth threshold.

```sql
WITH RECURSIVE
nodes(tenant_id, category_id, parent_category_id) AS (
    VALUES
        ('T1','R1',NULL::text),
        ('T1','A','R1'),
        ('T1','B','A'),
        ('T1','C','B'),
        ('T1','C2','C'),
        ('T1','D','R1'),
        ('T1','E','X'),
        ('T1','F','G'),
        ('T1','G','H'),
        ('T1','H','F'),
        ('T1','I','I'),
        ('T2','R2',NULL::text),
        ('T2','K','R2'),
        ('T2','L','K'),
        ('T2','J','R1')
),
walk(
    tenant_id, start_id, current_id, next_parent_id,
    hops, visited, cycle_found
) AS (
    SELECT
        n.tenant_id, n.category_id,
        n.category_id, n.parent_category_id,
        0,
        ARRAY[n.category_id]::text[],
        FALSE
    FROM nodes AS n

    UNION ALL

    SELECT
        w.tenant_id, w.start_id,
        p.category_id, p.parent_category_id,
        w.hops + 1,
        w.visited || p.category_id,
        p.category_id = ANY(w.visited)
    FROM walk AS w
    JOIN nodes AS p
      ON p.tenant_id = w.tenant_id
     AND p.category_id = w.next_parent_id
    WHERE NOT w.cycle_found
      AND w.hops < 100
),
terminal AS (
    SELECT DISTINCT ON (tenant_id, start_id)
        tenant_id, start_id, current_id,
        next_parent_id, hops, visited, cycle_found
    FROM walk
    ORDER BY tenant_id, start_id, hops DESC
),
assessed AS (
    SELECT
        t.*,
        CASE
            WHEN t.cycle_found
             AND t.current_id = t.next_parent_id
                THEN 'SELF_LOOP'
            WHEN t.cycle_found
                THEN 'CYCLE'
            WHEN t.next_parent_id IS NOT NULL
             AND parent_same.category_id IS NOT NULL
             AND t.hops >= 100
                THEN 'NOT_EVALUATED_SCAN_LIMIT'
            WHEN t.next_parent_id IS NOT NULL
             AND parent_same.category_id IS NULL
             AND EXISTS (
                 SELECT 1
                 FROM nodes AS other
                 WHERE other.category_id = t.next_parent_id
                   AND other.tenant_id <> t.tenant_id
             )  THEN 'CROSS_TENANT_PARENT'
            WHEN t.next_parent_id IS NOT NULL
             AND parent_same.category_id IS NULL
                THEN 'ORPHAN'
            WHEN t.next_parent_id IS NULL
             AND t.hops > 3
                THEN 'DEPTH_EXCEEDED'
            WHEN t.next_parent_id IS NULL
                THEN 'PASS'
            ELSE 'NOT_EVALUATED'
        END AS reason_code
    FROM terminal AS t
    LEFT JOIN nodes AS parent_same
      ON parent_same.tenant_id = t.tenant_id
     AND parent_same.category_id = t.next_parent_id
)
SELECT
    tenant_id,
    start_id AS category_id,
    CASE
        WHEN reason_code = 'PASS' THEN 'PASS'
        WHEN reason_code LIKE 'NOT_EVALUATED%'
            THEN 'NOT_EVALUATED'
        ELSE 'FAIL'
    END AS outcome,
    reason_code,
    CASE
        WHEN next_parent_id IS NULL
        THEN hops
        ELSE NULL
    END AS depth_if_root_reached,
    ARRAY_TO_STRING(visited, ' -> ') AS ancestor_path
FROM assessed
ORDER BY tenant_id, category_id;
```

**Expected result** is eight `PASS`, one `DEPTH_EXCEEDED`, one `ORPHAN`, one `CROSS_TENANT_PARENT`, three `CYCLE`, and one `SELF_LOOP` matching the table in Section 4.

### 6.2. Why Does the Query Terminate and Avoid False PASS Results?

- Each recursive step moves to at most one parent **in the same tenant** and increments `hops` by 1.
- `visited` holds the path from the start node; `p.category_id = ANY(w.visited)` detects an already-seen node before proceeding. The first repeated row is recorded with `cycle_found = TRUE`, and the loop stops expanding it.
- If `next_parent_id IS NULL`, traversal reached a root. `hops` is then the **exact number of traversed edges**.
- If `next_parent_id` is non-null yet no same-tenant parent exists, traversal stops: the query distinguishes `ORPHAN` from a potential cross-tenant parent.
- If a same-tenant parent still exists yet `hops` reaches **100**, traversal stops at `NOT_EVALUATED_SCAN_LIMIT`. **Never mark PASS** merely because no cycle was found within 100 steps.
- Starting from **every node** catches the `F–G–H–F` cycle even though it is detached from any root. Starting from a **descendant of a cyclic node**, the path enters the cycle too and should be flagged as having a cyclic ancestor.

**Scale warning:** this query performs work roughly proportional to the sum of ancestor path lengths across all nodes; the `visited` array also consumes memory proportional to chain length. For millions of nodes or very deep trees, partition by tenant/snapshot, index properly, and consider DFS/stateful graph algorithms, strongly connected components, or pipeline-managed closure tables. Still, **a scan limit never replaces a conclusion**: any node hitting the cap must transition to `NOT_EVALUATED` and trigger a coverage alert.

### 6.3. Descendants Affected by Ancestor Defects

If we add `M → F`, the edge `M → F` itself exists validly, yet the ancestor chain `M → F → G → H → F` **never reaches a root**, so `M` **cannot PASS structural checks** either. Likewise, adding `N → E` leaves `N` without a valid root because `E → X` is an orphan.

To make dashboards actionable, record the **root-cause node** (e.g., `F` as the cycle re-entry point, `E` where the missing parent is referenced) and the **number of affected descendants**. You do not necessarily need a separate ticket per descendant when many nodes share one root defect, yet keeping the affected list is essential to scope quarantine.

### 6.4. PostgreSQL 14+: Optional `CYCLE` Clause Syntax

In PostgreSQL 14 and later, recursive CTEs support a `CYCLE` clause. Conceptual example:

```sql
WITH RECURSIVE climb AS (
    SELECT tenant_id, category_id AS start_id,
           category_id, parent_category_id, 0 AS hops
    FROM staging_categories
    WHERE snapshot_id = :snapshot_id

    UNION ALL

    SELECT c.tenant_id, c.start_id,
           parent.category_id, parent.parent_category_id,
           c.hops + 1
    FROM climb AS c
    JOIN staging_categories AS parent
      ON parent.snapshot_id = :snapshot_id
     AND parent.tenant_id = c.tenant_id
     AND parent.category_id = c.parent_category_id
)
CYCLE category_id SET is_cycle USING cycle_path
SELECT tenant_id, start_id, category_id,
       hops, is_cycle, cycle_path
FROM climb;
```

This syntax detects cycles without manually maintaining a `visited` array; however, it **does not automatically solve orphans, cross-tenant checks, key uniqueness, or depth thresholds**. The illustrative example lacks a scan cap; for real sources, verify uniqueness, protect resource limits, and only consume results after properly aggregating each `start_id`'s terminal state.

## 7. Preventing Errors on Write: Database Constraints and Their Limits

In an OLTP system where you control table schemas, leverage constraints:

```sql
CREATE TABLE curated_categories (
    tenant_id          text NOT NULL,
    category_id        text NOT NULL,
    parent_category_id text,
    category_name      text NOT NULL,

    PRIMARY KEY (tenant_id, category_id),
    CONSTRAINT no_direct_self_parent
        CHECK (
            parent_category_id IS NULL
            OR parent_category_id <> category_id
        ),
    CONSTRAINT parent_same_tenant
        FOREIGN KEY (tenant_id, parent_category_id)
        REFERENCES curated_categories(tenant_id, category_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

In PostgreSQL, composite foreign keys use `MATCH SIMPLE` behavior by default: when `parent_category_id IS NULL`, the FK check is skipped, fitting root nodes. `tenant_id` is non-null, so whenever a parent is provided, the key pair is checked within the same tenant. `DEFERRABLE INITIALLY DEFERRED` only defers checking until transaction end, useful when loading parents/children out of order within the **same transaction**; it **does not** permit leaving parents absent after commit.

What these constraints **prevent**:

- Duplicate `(tenant_id,category_id)` keys.
- Links to nonexistent parents in the same tenant (upon transaction completion).
- Direct self-loops.

What they **do not prevent**:

- Multi-node cycles such as `F → G → H → F`.
- Trees exceeding maximum depth.
- Multiple roots when business policy allows only one.
- Parents that expired in a **temporal** model yet still have historical rows.
- Late-arriving parent events in raw staging and defects from incomplete snapshots.

To block cycles/excess depth when changing parents, you can use transactions/triggers/service validation, yet **concurrency** must be controlled: two transactions could each see a cycle-free state and simultaneously update two edges to form a cycle on commit without proper locking or serializable transactions. Therefore, **post-update full-tree checks** and pipeline monitoring are essential rather than relying solely on pre-write application checks.

## 8. Java 17: Checking Ancestor Paths with Cycle Detection

Java works well for pre-publish quality gates or tree management services. The example accepts a **full per-tenant snapshot**, checks duplicate keys first, then walks parent chains from every node. Never use unbounded Java recursion since defective data can cause stack overflow; this code uses an **iterative loop** and a visited set.

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class HierarchyQualityValidator {
    public enum Status {
        PASS, DEPTH_EXCEEDED, ORPHAN,
        CROSS_TENANT_PARENT, SELF_LOOP, CYCLE,
        NOT_EVALUATED
    }

    public record Key(String tenantId, String nodeId) {}

    public record Node(
        String tenantId, String nodeId, String parentNodeId
    ) {
        public Key key() {
            return new Key(tenantId, nodeId);
        }
    }

    public record Result(
        Key key, Status status, Integer depthToRoot,
        String reasonCode, List<String> ancestorPath
    ) {}

    private static boolean present(String text) {
        return text != null && !text.isBlank();
    }

    private static List<String> pathWith(
        LinkedHashSet<String> visited, String next
    ) {
        List<String> path = new ArrayList<>(visited);
        path.add(next);
        return List.copyOf(path);
    }

    private static Result evaluateOne(
        Node start,
        Map<Key, Node> byKey,
        Map<String, Set<String>> tenantsByNodeId,
        int maxDepth,
        int maxScanHops
    ) {
        LinkedHashSet<String> visited = new LinkedHashSet<>();
        visited.add(start.nodeId());
        Node current = start;
        int hops = 0;

        while (true) {
            String parentId = current.parentNodeId();
            if (parentId == null) {
                if (hops > maxDepth) {
                    return new Result(
                        start.key(), Status.DEPTH_EXCEEDED,
                        hops, "DEPTH_EXCEEDED", List.copyOf(visited));
                }
                return new Result(
                    start.key(), Status.PASS,
                    hops, "OK", List.copyOf(visited));
            }
            if (parentId.equals(current.nodeId())) {
                return new Result(
                    start.key(), Status.SELF_LOOP, null,
                    "SELF_LOOP", pathWith(visited, parentId));
            }
            if (visited.contains(parentId)) {
                return new Result(
                    start.key(), Status.CYCLE, null,
                    "CYCLE", pathWith(visited, parentId));
            }

            Key parentKey = new Key(start.tenantId(), parentId);
            Node parent = byKey.get(parentKey);
            if (parent == null) {
                boolean foundElsewhere = tenantsByNodeId
                    .getOrDefault(parentId, Set.of())
                    .stream()
                    .anyMatch(t -> !t.equals(start.tenantId()));
                Status status = foundElsewhere
                    ? Status.CROSS_TENANT_PARENT : Status.ORPHAN;
                return new Result(
                    start.key(), status, null, status.name(),
                    pathWith(visited, parentId));
            }

            if (hops >= maxScanHops) {
                return new Result(
                    start.key(), Status.NOT_EVALUATED,
                    null, "SCAN_LIMIT", List.copyOf(visited));
            }
            visited.add(parentId);
            hops++;
            current = parent;
        }
    }

    public static List<Result> validate(
        List<Node> snapshot, int maxDepth, int maxScanHops
    ) {
        Objects.requireNonNull(snapshot);
        if (maxDepth < 0 || maxScanHops < 1) {
            throw new IllegalArgumentException(
                "maxDepth >= 0 and maxScanHops >= 1 required");
        }

        Map<Key, Node> byKey = new HashMap<>();
        Map<String, Set<String>> tenantsByNodeId = new HashMap<>();

        for (Node node : snapshot) {
            Objects.requireNonNull(node);
            if (!present(node.tenantId())
                    || !present(node.nodeId())
                    || (node.parentNodeId() != null
                        && !present(node.parentNodeId()))) {
                throw new IllegalArgumentException(
                    "Invalid hierarchy key: inspect input before checking");
            }
            if (byKey.putIfAbsent(node.key(), node) != null) {
                throw new IllegalArgumentException(
                    "Duplicate node key in snapshot: " + node.key());
            }
            tenantsByNodeId
                .computeIfAbsent(node.nodeId(), k -> new HashSet<>())
                .add(node.tenantId());
        }

        List<Result> results = new ArrayList<>();
        for (Node node : snapshot) {
            results.add(evaluateOne(
                node, byKey, tenantsByNodeId, maxDepth, maxScanHops));
        }
        results.sort(
            Comparator.comparing((Result r) -> r.key().tenantId())
                .thenComparing(r -> r.key().nodeId()));
        return List.copyOf(results);
    }
}
```

### 8.1. Usage

```java
import java.util.List;

class Demo {
    public static void main(String[] args) {
        var nodes = List.of(
            new HierarchyQualityValidator.Node("T1", "R1", null),
            new HierarchyQualityValidator.Node("T1", "A", "R1"),
            new HierarchyQualityValidator.Node("T1", "B", "A"),
            new HierarchyQualityValidator.Node("T1", "C", "B"),
            new HierarchyQualityValidator.Node("T1", "C2", "C"),
            new HierarchyQualityValidator.Node("T1", "D", "R1"),
            new HierarchyQualityValidator.Node("T1", "E", "X"),
            new HierarchyQualityValidator.Node("T1", "F", "G"),
            new HierarchyQualityValidator.Node("T1", "G", "H"),
            new HierarchyQualityValidator.Node("T1", "H", "F"),
            new HierarchyQualityValidator.Node("T1", "I", "I"),
            new HierarchyQualityValidator.Node("T2", "R2", null),
            new HierarchyQualityValidator.Node("T2", "K", "R2"),
            new HierarchyQualityValidator.Node("T2", "L", "K"),
            new HierarchyQualityValidator.Node("T2", "J", "R1")
        );

        var results = HierarchyQualityValidator.validate(
            nodes, 3, 100);
        results.forEach(System.out::println);
        // 8 PASS; 1 DEPTH_EXCEEDED; 1 ORPHAN;
        // 1 CROSS_TENANT_PARENT; 3 CYCLE; 1 SELF_LOOP.
    }
}
```

### 8.2. Design Semantics and Implementation Limits

1. `Map<Key,Node>` guarantees parent lookups use **both tenant and node ID**. A `Map<String,Node>` keyed by category ID alone can cross-match two tenants.
2. When encountering a node already in `visited`, the loop stops; `ancestorPath` retains the trace for investigation.
3. `hops` counts edges from the start node to the root; `depthToRoot` is assigned only when **a root is reached**. Orphan and cyclic nodes have null depth, not depth 0.
4. Upon hitting `maxScanHops`, it returns `NOT_EVALUATED`; **never mark PASS** just because no cycle was hit within the scanned segment.
5. **Duplicate keys or missing metadata** are preflight failures so the function throws an exception rather than arbitrarily picking one node and continuing. In production pipelines, catch this in orchestration, record `FAIL` on the corresponding input rule, and mark the dependent hierarchy rule `NOT_EVALUATED`.
6. If the same `nodeId` can exist in multiple tenants, the cross-tenant label is only a **candidate** unless the source includes a global parent identifier. The example assumes globally unique codes to illustrate outcomes.
7. Scan complexity is the sum of root-path lengths across all nodes, which can be large for deep trees. For large data, use DFS memoization/states, cache verified roots/depths, or process by partition; never use a scan cap to artificially inflate pass rates.

**SQL/Java parity testing:** run both against the same *golden dataset*, apply identical key normalization, use the same snapshot/as-of, root depth 0, max depth 3, and scan cap. A stray trailing space, case-folding difference, or Unicode normalization mismatch can let one implementation find a parent while the other reports an orphan; lock down the key contract before comparing outputs.

## 9. Temporal Parent–Child Relationships

In real systems, a parent can change over time. For example, category `A` moves from `R1` to `R2` on Jan 01, while December reports must reflect the old structure.

In that case, `updated_at` alone is insufficient:

```text
category_hierarchy_history(
    tenant_id,
    category_id,
    parent_category_id,
    valid_from,
    valid_to,
    recorded_at,
    hierarchy_version
)
```

At time `:as_of`, select the record satisfying:

\[
\mathrm{valid\_from}\leq \mathrm{as\_of}
<\mathrm{valid\_to}
\]

where `valid_to IS NULL` means open-ended. If you must reproduce **what was known at an audit cutoff**, also fix `recorded_at`/knowledge cutoff or release version.

### 9.1. Common Temporal Errors

- Parent and child both exist in history, yet **were not effective at the same time**.
- Two relationship versions of the same node have **overlapping effective intervals**, giving a node two parents at the same instant.
- A new relationship forms a cycle only during one time period; another snapshot is completely valid.
- A parent was soft-deleted or marked inactive yet is still joined by an active child.
- Late-arriving CDC causes a snapshot to miss a parent that arrives later.

To avoid false conclusions:

1. Fix `snapshot_id` or `as_of + knowledge_cutoff`.
2. Verify **one effective relationship record per (tenant,node)** at evaluation time.
3. Build a **finalized** adjacency list before running traversal.
4. If the snapshot is incomplete per watermark/manifest, return `NOT_EVALUATED / SNAPSHOT_INCOMPLETE` rather than falsely flagging orphans.
5. When re-evaluating after late events arrive, create a new run/version; never overwrite previously published run outcomes.

### 9.2. SQL to Check Overlapping Effective Versions

For a governed history table, check for two versions of the same node with intersecting (half-open) intervals:

```sql
SELECT
    a.tenant_id,
    a.category_id,
    a.valid_from AS a_from, a.valid_to AS a_to,
    b.valid_from AS b_from, b.valid_to AS b_to
FROM category_hierarchy_history AS a
JOIN category_hierarchy_history AS b
  ON a.tenant_id = b.tenant_id
 AND a.category_id = b.category_id
 AND a.hierarchy_version = b.hierarchy_version
 AND a.valid_from < b.valid_from
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz)
WHERE a.hierarchy_version = :hierarchy_version;
```

So that the pair query above does not miss **two rows with identical `valid_from`**, add a uniqueness constraint `(hierarchy_version,tenant_id,category_id,valid_from)` or check duplicates separately. Check `valid_to > valid_from` whenever `valid_to` is present rather than treating empty intervals as normal.

**Never blindly run current-snapshot reconciliation SQL on un-version-resolved historical data**, as it can turn valid historical transitions into duplicates and false cycles.

## 10. Proper Metrics: Defective Nodes Differ from Defective Edges

One link defect can cascade down an entire branch. If parent `E → X` does not exist and there are 100 children/grandchildren under `E`, we have **one defective root edge** yet **101 nodes unable to reach a root**.

| Metric | Numerator | Denominator | Question Answered |
|---|---|---|---|
| **Parent-link violation rate** | Direct parent edges failing rule | Nodes with mandatory parents | How many direct links are invalid? |
| **Orphan node rate** | Nodes whose direct parent is missing | Evaluated nodes with non-null parents | Severity of direct reference breaks? |
| **Cycle-affected node rate** | Nodes whose ancestor chain contains a cycle | Expected nodes whose ancestor chain was evaluated | How many nodes cannot reach a root due to cycles? |
| **Depth-exceeded rate** | Nodes reaching root with depth over threshold | Nodes reaching root with reliable depth | How many nodes are too deep? |
| **Hierarchy valid-node rate** | Nodes passing all mandatory hierarchy checks | Eligible expected nodes | How many nodes are structurally valid? |
| **Evaluation coverage** | Nodes with `PASS` or `FAIL` conclusion | All expected nodes from manifest | Was the entire set evaluated? |
| **Root-policy compliance** | Tenants whose root count meets policy | Expected tenants | Is root structure valid per scope? |
| **Batch/snapshot presence** | Snapshots/partitions received completely | Scheduled snapshots/partitions | Is a whole portion of the tree missing? |

In the 15-node dataset, if all nodes are evaluated:

\[
\mathrm{ValidNodeRate} = 8/15 \approx 53.33\%
\]

\[
\mathrm{InvalidNodeRate} = 7/15 \approx 46.67\%
\]

Yet **do not infer** that defective edges also equal 7: three nodes in a cycle are three edges forming one cycle, and a descendant with a valid direct edge is still broken by its defective ancestor. Agree on the **counting unit** before summing KPIs.

### 10.1. SQL Aggregation from Persisted Results

Assume `dq_hierarchy_expected_nodes` has a unique row per `(run_id,tenant_id,category_id)`. `dq_hierarchy_results` has at most one final outcome per node, `rule_version`, and run:

```sql
WITH expected AS (
    SELECT tenant_id, category_id
    FROM dq_hierarchy_expected_nodes
    WHERE run_id = :run_id
),
results AS (
    SELECT tenant_id, category_id, outcome, reason_code
    FROM dq_hierarchy_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.tenant_id, e.category_id,
        r.outcome, r.reason_code
    FROM expected AS e
    LEFT JOIN results AS r
      ON r.tenant_id = e.tenant_id
     AND r.category_id = e.category_id
)
SELECT
    tenant_id,
    COUNT(*) AS expected_nodes,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
           OR outcome IS NULL
    ) AS not_evaluated_or_missing,
    COUNT(*) FILTER (
        WHERE reason_code IN ('CYCLE', 'SELF_LOOP')
    ) AS cycle_affected_nodes,
    COUNT(*) FILTER (
        WHERE reason_code = 'DEPTH_EXCEEDED'
    ) AS over_depth_nodes,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'FAIL')
        / NULLIF(
            COUNT(*) FILTER (
                WHERE outcome IN ('PASS','FAIL')
            ), 0
        ), 2
    ) AS failure_rate_evaluated_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS coverage_pct
FROM joined
GROUP BY tenant_id
ORDER BY tenant_id;
```

**Check both directions:** results missing relative to expected count as `NOT_EVALUATED` for coverage; results **not in** expected also need an anti-join to catch out-of-manifest keys. If `expected_nodes = 0`, return `NULL/N/A` instead of defaulting to 100%. The results table must enforce true uniqueness so retries do not multiply rows after JOINs.

## 11. Pipeline Monitoring, Root Causes, and Quality Gates

```mermaid
flowchart LR
    A["Raw hierarchy + manifest"] --> B["Verify keys, snapshot, version"]
    B --> C["Build per-tenant adjacency list"]
    C --> D["Check parent, cycle, root, depth"]
    D --> E{"Outcome?"}
    E -->|PASS| F["Curated hierarchy + downstream use"]
    E -->|FAIL| G["Quarantine/alert + affected subtree"]
    E -->|NOT_EVALUATED| H["Investigate source/manifest/scan limit"]
    G --> I["Fix at authoritative owner"]
    H --> I
    I --> J["Idempotent replay and compare versions"]
    J --> C
    F --> K["Metrics, coverage, and SLA"]
    G --> K
    H --> K
```

### 11.1. Triage by Error Code

| Reason Code | Investigation | Suggested Action |
|---|---|---|
| `ORPHAN` | Parent mis-entered, deleted, or partition not yet loaded? | Verify snapshot/manifest; fix key at authoritative source. |
| `CROSS_TENANT_PARENT` | Wrong tenant, identity mapping, or colliding code? | Block cross-tenant links if forbidden; verify global identifiers. |
| `SELF_LOOP` | Mapping `parent_id = category_id` or form bug. | Quarantine node, request relationship fix. |
| `CYCLE` | Multi-node cycle, possibly from concurrent edge updates. | Identify cycle-forming edge, block publish of affected part. |
| `DEPTH_EXCEEDED` | Hierarchy exceeds UI/reporting/ACL supported depth. | Propose restructuring with owner; do not arbitrarily truncate parents. |
| `DUPLICATE_NODE_KEY` | CDC/retry or two snapshots coexisting. | Resolve version per contract; never pick randomly. |
| `SNAPSHOT_INCOMPLETE` | Parent not arrived, watermark missing, manifest mismatch. | Mark `NOT_EVALUATED` temporarily, track SLA, and replay. |
| `NOT_EVALUATED_SCAN_LIMIT` | Tree too deep, cycle longer than limit, or anomalous data. | Run deeper algorithm / specialized solution; do not mark pass. |

### 11.2. Minimum Evidence

A hierarchy rule outcome should contain:

```text
run_id / snapshot_id / as_of / knowledge_cutoff
tenant_id / category_id / parent_category_id
rule_id / rule_version / max_depth / max_scan_hops
outcome / reason_code
ancestor_path / root_id (if determined)
depth_to_root (if valid path to root exists)
root_cause_node / affected_subtree_count
source_system / raw_payload_reference / checked_at / owner
```

`ancestor_path` is great for investigation, yet for large trees or sensitive data, store references, truncated paths, or fingerprints rather than pushing full ancestor lists onto public dashboards. Retain version and scan parameters to reproduce outcomes.

### 11.3. Anomaly Signals to Monitor

1. **Orphan spike after catalog update:** parent may arrive late, be soft-deleted, or be re-keyed at source.
2. **Cycles appearing after bulk updates:** inspect upserts/concurrency and parent-change approval workflows.
3. **Depth distribution shifts:** a team added new levels exceeding UI or ACL policies.
4. **Cross-tenant parent increase:** possible tenant mapping bug or source partition mixing.
5. **Coverage drops while FAIL rate drops:** many nodes went unevaluated—not an actual quality improvement.
6. **Empty snapshot or large missing branch:** checking only received nodes will miss this; manifest/expected keys are required.

A quality gate may specify **no publishing** of categories with cycles or cross-tenant links to ACL flows due to high severity; for depth violations on a low-impact taxonomy, you can quarantine the subtree and publish remaining branches with clear labels. Decisions must reflect **intended use** and blast radius rather than forcing a single universal threshold across the entire system.

## 12. Hands-On Exercises

### Exercise 1 — Classifying 15 Nodes

Using the dataset in Section 4 with root depth 0 and `max_depth = 3`:

1. Identify nodes with a valid path to root; state their depths.
2. Identify the orphan node, cross-tenant node, self-loop, three-node cycle, and over-depth branch.
3. If a `WITH RECURSIVE` query walks top-down only from roots `R1` and `R2`, which nodes cannot be verified? Why is this not proof that they do not exist?
4. Compute valid-node rate, invalid-node rate, and the share of nodes affected by cycles/self-loops.
5. Explain the difference between a **direct edge defect** and an **unreachable-from-root node** when adding `M → F`.

### Exercise 2 — SQL for Hard Cases

1. Write PostgreSQL `LEFT JOIN` to detect `E → X` and `J → R1`, always including `tenant_id` in the join key.
2. Use `WITH RECURSIVE` walking **from each node to its parent**, keeping `visited`, to detect the `F → G → H → F` cycle.
3. Lower the scan cap from 100 to 2. Some branches may not reach a root yet; explain why they must be marked `NOT_EVALUATED_SCAN_LIMIT` instead of PASS.
4. Insert two rows with the same `(tenant_id, category_id)` yet different parents. Why must preflight block before recursion?
5. Test parents set to `NULL`, `''`, and `'   '`; propose a policy separating true roots from malformed input.

### Exercise 3 — Changing Parents Over Time

Suppose in the old snapshot `T1/B → A`. On Dec 11, a new update changes `B → C2` while `C2 → C → B`.

1. Why does this change create a cycle even though parent `C2` exists?
2. Distinguish checking the Dec 10 snapshot vs. the post-Dec 11 snapshot: can the same node have different statuses?
3. If the parent is loaded 30 minutes late by CDC, what completeness/timeliness checks are needed before flagging an orphan?
4. Propose how to store `valid_from`, `valid_to`, `recorded_at`, and `hierarchy_version` to reproduce and re-evaluate without overwriting history.

### Exercise 4 — Java, Metrics, and Quality Gates

1. Run `HierarchyQualityValidator.validate(nodes, 3, 100)` with the fifteen nodes. Verify outcomes and counts per status.
2. Shuffle the order of `List<Node>`. Do the key-sorted outcomes change? Why is an algorithm depending on physical input order dangerous?
3. Add `T1/M → F` and `T1/N → E`. What are the outcomes for `M` and `N`? Do both errors share the same root cause as their ancestor nodes?
4. Simulate a missing tenant partition so the input contains only T1. Why can `8/11` or `5/11` calculated over received rows not serve as a complete metric for both tenants?
5. Design a results table storing `rule_id, rule_version, snapshot_id, category_id, outcome, reason, ancestor_path` and a **coverage over expected nodes** metric.

### Answers and Explanations

**Exercise 1:**

| Status | Nodes |
|---|---|
| `PASS` | `T1/R1` (0), `A` (1), `B` (2), `C` (3), `D` (1); `T2/R2` (0), `K` (1), `L` (2). |
| `DEPTH_EXCEEDED` | `T1/C2` (depth 4). |
| `ORPHAN` | `T1/E`. |
| `CROSS_TENANT_PARENT` | `T2/J`. |
| `CYCLE` | `T1/F,G,H`. |
| `SELF_LOOP` | `T1/I`. |

`PASS = 8/15 ≈ 53.33%`; `FAIL = 7/15 ≈ 46.67%`; nodes affected by cycle/self-loop are `4/15 ≈ 26.67%`. Starting only from roots leaves `F/G/H/I` and disconnected nodes unvisited; not reaching them from roots **does not** prove they are absent from the snapshot.

**Exercise 2:** `E` lacks `X`; `J` points to a code existing only in tenant T1. `DENSE_RANK`/`DISTINCT` do not solve cycles without key checks; you must walk edge-by-edge keeping `visited`. A small scan limit only yields **inconclusive evidence**, never making a node valid.

**Exercise 3:** changing `B → C2` creates the new cycle `B → C2 → C → B`; checking the old snapshot still passes `B`. The new snapshot needs a finalized `hierarchy_version` and effective dates; do not falsely flag late parents as orphans while manifests/watermarks are incomplete.

**Exercise 4:** Java outputs 8 `PASS`, 1 `DEPTH_EXCEEDED`, 1 `ORPHAN`, 1 `CROSS_TENANT_PARENT`, 3 `CYCLE`, 1 `SELF_LOOP`; shuffling input order does not alter key-sorted results. `M → F` gets `CYCLE` because an ancestor participates in a cycle, while `N → E` gets `ORPHAN` because the path leads to nonexistent parent `X`. When expected population remains 15 yet only 11 T1 nodes arrived, **full-set coverage is at most 11/15** before even considering evaluation success; never use a rate over received nodes alone to certify the entire dataset.

## 13. Checklist for Deploying Parent–Child Checks in DATA_QUALITY

1. **Define the structure:** tree, forest, or DAG; allowed root count, max parents, and depth starting at 0 or 1.
2. **Lock down grain:** tenant, node ID, snapshot/as-of, hierarchy version, and expected node population.
3. **Pre-verify keys:** non-null/non-empty, no duplicates, never arbitrarily pick between two versions sharing a key.
4. **Check parents in proper scope:** composite key by tenant plus published source/organization constraints.
5. **Detect cycles from every node:** walk ancestor paths rather than top-down from roots; handle both self-loops and multi-node cycles.
6. **Measure depth only upon reaching a root:** distinguish `DEPTH_EXCEEDED` from `NOT_EVALUATED_SCAN_LIMIT`, orphans, or cycles.
7. **Plan for temporality:** parent/child effectiveness, soft deletes, snapshot cutoffs, watermarks, and late-arriving updates.
8. **Preserve reasons and lineage:** node, parent, root-cause path, depth, scope, rule version, run, and raw references.
9. **Measure proper denominators:** defective edge rate, affected nodes, valid-node rate, coverage over expected nodes, root policy, and missing partitions.
10. **Operational readiness:** quality gates, subtree quarantine, remediation owners, anomaly alerts, idempotent replay, and before–after version comparison.

**Key takeaway:** To reliably verify parent–child relationships, you must prove **parents exist in the proper scope**, **every ancestor path reaches a root without cycles**, and **depth stays within business limits**. Foreign key checks alone miss cycles and over-depth branches; top-down traversal from roots alone misses disconnected defective components. By combining recursive SQL, Java, complete snapshots, defect classification, and quality gates, DATA_QUALITY systems can measure and remediate referential integrity without losing historical audit evidence.
