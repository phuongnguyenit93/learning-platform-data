# Validating Identities and Relationships Across Nested Elements

## Lesson Objectives

In a **DATA_QUALITY** system, a structurally valid JSON document can still contain **duplicate identifiers, elements attached to the wrong parent, cross-tenant references, non-existent parents, or cycles**. Conversely, two elements sharing the same code in **two different namespaces** are not necessarily duplicate data. To validate properly, you must distinguish **physical position in the tree**, **logical entity identity**, and **declared business relationships**.

This lesson belongs to the **Hierarchical Data** chapter, topic **"Validating Identities and Relationships Across Nested Elements"**. Learners will practice **data profiling**, defining rules and metrics, validating with **PostgreSQL JSONB/recursive SQL and Java 17**, classifying faulty records, monitoring, and quality gates for catalogs, org structures, and parent–child relationships.

After completing this lesson, you can:

1. Accurately define the **grain** of nodes, parent links, and business identities at each level of a hierarchy.
2. Distinguish **physical JSON path**, **tenant-scoped ID**, **sibling-unique ID**, **external reference**, and **hierarchy version**.
3. Check for **null/blank IDs, duplicate sibling IDs, duplicate tenant-scoped IDs, missing parent, wrong parent, cross-tenant parent, invalid parent type, self-loops, and multi-node cycles**.
4. Explain why **a JSON tree always has finite containment paths** whereas **a business-declared `parent_id` graph can contain cycles**.
5. Reproduce a fixture of **20 physical nodes across two tenants**, containing **19 tenant-scoped logical keys**, one sibling-duplicate ID group, five parent-reference violations, and three cycle-member nodes.
6. Write queries for **JSON flattening, mismatch detection, cardinality checks, deduplication analysis, reference validation, and cycle detection** without losing evidence.
7. Implement a hierarchy validator in **Java 17+** decoupled from JSON parsing.
8. Design **quarantine, correction, quality gates, monitoring, and exercises** for versioned hierarchical structures.

---

## 1. Why Must Nested Data Be Validated Differently from Flat Tables?

Common hierarchical structures:

- Product catalogs: **category → group → product → variant**.
- Organizations: **company → department → team → work unit**.
- Administrative geography: **country → province/city → district → ward/commune**, with time-bounded validity.
- System configuration: **tenant → application → workspace → resource**.
- Order data: **order → order lines → discounts/taxes**.
- BOM structures: **finished good → components**, where a single component may appear under multiple parents.
- Taxonomies: **topic → subtopic → item**, with aliases and multilingual mappings.

Flat records can rely on a `PRIMARY KEY` on one table. Hierarchies add more questions:

- Is `node_id` unique **system-wide**, **per tenant**, or only **within the same parent**?
- Is the position inside the `children` array a stable ID?
- Does a node have exactly **one parent**, or does the domain allow **multiple parents**?
- Is `parent_id` an independently declared field, or always derived from nested placement?
- Must the parent belong to the **same tenant**, same taxonomy/version, and have an **allowed node kind**?
- Can a node move from one parent to another? How do moves affect history?
- Looking only at `children`, how can you find a **wrong `parent_id` reference** embedded inside a node?
- If a hierarchy validly has multiple roots, is a single-root check still correct?

**Core point:** there is no universal "IDs must be globally unique" rule for every structure. Quality rules must derive from the **identity and relationship contract**.

### 1.1. Three Distinct Layers of the Same Element

Suppose the following node appears inside a document:

~~~json
{
  "id": "T11",
  "kind": "TEAM",
  "parent_id": "D10",
  "children": [
    {
      "id": "U101",
      "kind": "UNIT",
      "parent_id": "T11"
    }
  ]
}
~~~

There are three representations to distinguish (along with entity attributes):

| Concept | Example | Meaning |
| --- | --- | --- |
| **Physical path** | `$/children/0/children/0` | Node position inside the document at the **current snapshot**. |
| **Logical ID** | `(tenant=A, node_id=T11)` | Business identifier used for joins/references. |
| **Structural parent** | `D10`, inferred from the node containing `T11` | Actual parent per JSON `children` containment. |
| **Declared parent** | `parent_id="D10"` on node `T11` | Separately supplied business parent relationship. |
| **Node kind** | `TEAM` | Entity type governing allowed relationships. |
| **Hierarchy version** | `snapshot-001` | Version against which relationship correctness is evaluated. |

Inserting a node at the start of `children` changes `T11`'s physical path, yet logical ID **T11** remains the same entity if allowed by the contract with evidence. **Never use array index/path as a stable business key** unless explicitly specified by the domain.

### 1.2. A JSON Tree Does Not Guarantee a Valid Declared Graph

A nested document always has a physical tree containment structure: each child JSON element sits at one position under its containing parent. However, `parent_id` fields are **value references**, which can form a different graph:

- A node sits under `D20` yet declares `parent_id=D10`.
- Team `T21` declares parent `T22` and `T22` declares parent `T21`.
- Team `T25` declares `parent_id=T25`.
- A node in tenant A points to `parent_tenant=B`.
- A node declares `parent_id=D99` even though `D99` does not appear in the snapshot.

A JSON parser will still read every case above cleanly. **Parse success ≠ reference integrity ≠ business correctness**.

## 2. The Identity Contract Must Be Declared Upfront

Before counting duplicates, agree on:

| Item | Decision Question | Contract Used in This Lesson |
| --- | --- | --- |
| **Dataset grain** | What is one validation unit? | One **node occurrence** at `(tenant_id, snapshot_id, json_path)`. |
| **Logical node key** | Which occurrences represent the same entity? | `(tenant_id, node_id)`, unique within a snapshot. |
| **Sibling uniqueness** | Can two children share an ID? | No; unique by `(tenant_id, structural_parent_path, node_id)`. |
| **Root identity** | Can roots share IDs across tenants? | Yes, namespaced by tenant. |
| **Parent ownership** | Can parent relationships cross tenants? | No. |
| **Parent linkage** | Inferred from JSON or taken from `parent_id`? | Both, and **they must match**. |
| **Allowed kinds** | Which level contains which? | `ROOT → DEPARTMENT → TEAM → UNIT`. |
| **Tree/DAG** | Can a node have multiple parents? | No; one structural parent, one declared parent. |
| **Cycle policy** | Are reference loops allowed? | No, including self-loops. |
| **Max depth** | Maximum accepted depth? | Demo depth ≤ 32; exceeding must BLOCK. |
| **Temporal scope** | At what point in time are relations checked? | Within the same source/hierarchy snapshot. |
| **Null semantics** | Should missing ID/parent use synthetic defaults? | No; root is exempt from parent, children are not. |
| **Correction** | Can parent/ID be auto-fixed? | Only with source authority, version, and audit. |

Other contracts can also be valid: for instance, a **UI menu** may allow IDs unique per parent with identical labels in different folders; or a **DAG BOM** allows one component to appear under multiple parents. In such cases, change the rule instead of flagging errors simply because the structure differs from the example tree.

### 2.1. ID Scope Matters More Than ID Length

`U101` appears in both tenant A and tenant B:

- `(A,U101)` and `(B,U101)` are **two distinct logical keys**; valid.
- Two `U103`s in tenant A are a **duplicate logical key**, even at two separate JSON paths.
- Two `U103`s under the same structural parent `T12` also violate **sibling uniqueness**.

Do not run `GROUP BY node_id HAVING COUNT(*)>1` over multi-tenant data and call every hit an error. Conversely, do not make every key `(tenant,path,id)` so every occurrence is trivially unique: that **masks business duplicates**.

### 2.2. Physical Path Is Only Positional Evidence

An address like `$/children/0/children/1/children/0` can be used to:

- Pinpoint the **node occurrence** needing remediation.
- Attach diagnostics to the source location.
- Check whether two siblings share a logical ID.
- Audit diffs between two snapshots.

It is **not** a stable key across reorders, inserts/deletes, or source mappings. If paths are used to reference across systems, define a **versioned path** or an independent durable identifier.

### 2.3. Conditional Identifier Normalization

Common pitfalls:

- `"T11"` and `" T11 "`: trimming may be permitted.
- `"abc"` and `"ABC"`: equality depends on domain/collation.
- Visually similar Unicode characters with different code points.
- `NULL`, empty string, `"null"`, `"N/A"` carry different meanings.
- `0012` vs `12`: leading zeros may be part of the business key.
- IDs reused across two time periods; never compare outside effective intervals.
- IDs unique per source system that collide when merging multiple sources without `source_system`.

In production, version the **normalization policy** and store **raw ID + normalized ID + provenance**. Never merge two IDs via lowercasing if the domain is case-sensitive. The fixture uses clean IDs; `BTRIM` is only used to detect missing or whitespace-only values.

## 3. Multi-Layer Parent–Child Validation

### 3.1. Fundamental Invariants

Let `N` be the set of physical occurrences, `R` the set of roots, and `E_struct` the **contains** edges:

\[
|E_{\mathrm{struct}}|=|N|-|R|
\]

when every non-root occurrence has exactly **one physical parent**. This equation holds on a flattened JSON tree, yet **does not** prove declared parent references are right.

For each child node \(n\):

\[
\operatorname{declaredTenant}(n)=\operatorname{tenant}(n),
\]

\[
\operatorname{declaredParentId}(n)
=\operatorname{structuralParentId}(n),
\]

\[
\operatorname{kindPair}(parent,n)\in
\{(\text{ROOT},\text{DEPARTMENT}),
(\text{DEPARTMENT},\text{TEAM}),
(\text{TEAM},\text{UNIT})\}.
\]

Additionally:

1. A child must have a non-blank ID and parent reference.
2. Parent must resolve to **exactly one** logical node in namespace/time.
3. Root must have no declared parent.
4. IDs must be unique within the contracted scope.
5. No cycles may exist in the declared-parent graph.
6. No out-of-scope nodes in the document/snapshot may be dropped during flattening.
7. Node and edge counts must match the manifest/source.
8. Invalid `children` shapes must never be silently skipped.

### 3.2. Distinguishing Violation Types

| Finding | Example | Why Separate |
| --- | --- | --- |
| `MISSING_NODE_ID` | Node lacks `id` | Cannot serve as reliable identity/reconciliation key. |
| `DUPLICATE_TENANT_ID` | Two `(A,U103)` | One logical ID has multiple occurrences. |
| `DUPLICATE_SIBLING_ID` | Two `U103` children of `T12` | Violates uniqueness within one parent. |
| `ROOT_HAS_PARENT` | Root declares `parent_id` | Root contract broken. |
| `MISSING_DECLARED_PARENT` | Child missing `parent_id` | Cannot reconcile declared graph. |
| `PARENT_NOT_FOUND` | `T24→D99` | Parent absent from source snapshot. |
| `AMBIGUOUS_PARENT` | Parent ID resolves to multiple occurrences | Join reference risks fanout. |
| `PARENT_MISMATCH` | Node sits under `D20`, declares `D10` | Declared and structural disagree. |
| `CROSS_TENANT_PARENT` | `A/T23` points to `B/ROOT` | Violates namespace and ownership. |
| `SELF_PARENT` | `T25→T25` | Cycle of length one. |
| `DECLARED_PARENT_CYCLE` | `T21→T22→T21` | No longer a hierarchy under business references. |
| `DISALLOWED_PARENT_KIND` | `TEAM` declares `TEAM` parent | Violates type pairing constraint. |
| `INVALID_CHILDREN_SHAPE` | `children: "hello"` | Valid JSON yet `children` is not an array. |
| `MAX_DEPTH_EXCEEDED` | Exceeds limit | Data may be truncated unless blocked. |

**One node can generate multiple findings.** For instance, `T21` both declares the wrong structural parent, chooses a `TEAM` parent kind, and participates in a cycle. Systems must store **multiple reason codes** rather than collapsing into a single `"INVALID"` status and losing evidence.

### 3.3. Order of Precedence When Resolving References

Validation sequence:

1. Validate node identity and tenant/source/time scope.
2. Check that `parent_id` is supplied for non-roots.
3. Block cross-tenant references before joining.
4. Resolve parent by composite key; distinguish 0, 1, or >1 matches.
5. Block self-references.
6. Compare declared parent against structural parent.
7. Check allowed node-kind pairs.
8. Run cycle detection on the uniquely identified declared graph.
9. Reconcile node sets and audit findings.

**Never use `LIMIT 1` to pick one parent when `COUNT(matches)>1`.** That randomly discards conflicting data and makes results depend on physical order.

## 4. Validation Model and Illustration

~~~mermaid
flowchart TD
    A["JSON documents + tenant/snapshot manifest"] --> B["Validate JSON shape + node identity"]
    B --> C["Flatten into physical occurrences"]
    C --> D["Tenant-scoped ID and sibling uniqueness"]
    C --> E["Build structural parent edges"]
    C --> F["Resolve declared parent refs"]
    F --> G["0 / 1 / >1 resolution and ownership"]
    G --> H["Compare parent_id and structural parent"]
    H --> I["Allowed kind and cycle checks"]
    D --> J["Multi-rule findings by physical path"]
    E --> J
    I --> J
    J --> K["Count/key/edge/source reconciliation"]
    K --> L{"Critical quality gate"}
    L -->|PASS| M["Publish versioned hierarchy"]
    L -->|BLOCK/HOLD| N["Quarantine snapshot + owner review"]
    N --> O["Correct authoritative source + replay"]
    O --> B
~~~

### 4.1. Why Keep Two Representations of Parent?

A nested dataset containing only `children` can infer parent from **physical placement**. When the dataset also contains `parent_id`, that field serves as **independent evidence**. A contradiction between the two signals an upstream mapping bug, stale reference, or serialization fault.

Never auto-overwrite `parent_id` with the physical parent everywhere just to pass the gate. The containment tree itself might be misassembled while `parent_id` is right. **Source authority and version** determine how to fix it.

### 4.2. A Hierarchy Can Be a Tree, DAG, or Graph

| Model | Characteristic | Control Difference |
| --- | --- | --- |
| **Tree** | One parent per non-root, acyclic. | Parent uniqueness, reachability, root, depth. |
| **Forest** | Multiple roots, each component is a tree. | Expected root count per scope. |
| **DAG** | A node may have multiple parents, acyclic. | Distinct edge keys, cycle detection, valid fanout. |
| **General graph** | May contain cycles or varied edge types. | Do not apply tree invariants to every edge. |
| **Versioned hierarchy** | Relationships change by effective time. | Resolve parents as-of, not arbitrarily using current state. |

The lesson fixture uses **two separate physical trees**, one root per tenant; the **declared graph must also be a tree**. The "one parent per node" rule must not be applied blindly to DAG BOMs or legitimate cross-listings.

## 5. PostgreSQL Fixture: Two Tenants, Two JSON Trees

This is **hypothetical learning data**, not real organizational information. Run SQL on **PostgreSQL 14+** in order, within **one session**, since it uses temporary tables and views.

### 5.1. Scope and Expectations

- `snapshot_id='snapshot-001'` for both tenants.
- Tenant **A: 14 physical nodes**, **13 distinct logical IDs**; one `U103` group is duplicated.
- Tenant **B: 6 physical nodes**, **6 distinct logical IDs**.
- Total **20 physical nodes**, **19 unique `(tenant,node_id)`**, **2 roots**, **18 structural edges**.
- IDs `ROOT` and `U101` appear in **both A and B**: **not** cross-tenant duplicates.
- **5 parent-reference violations**: `T21, T22, T23, T24, T25` (all in A).
- **3 cycle-member node IDs**: `T21, T22, T25`, forming **two cycles** `T21↔T22` and `T25↔T25`.
- **2 occurrences of `U103`** under parent `T12`, forming one duplicate logical-key group and one duplicate sibling group.
- Total **7 affected physical occurrences** taking the union of duplicates and parent errors; **finding count exceeds 7** due to overlapping rules.

### 5.2. Loading the Two Documents into the Source Table

~~~sql
CREATE TEMP TABLE hierarchy_documents (
    tenant_id text NOT NULL,
    snapshot_id text NOT NULL,
    document jsonb NOT NULL,
    PRIMARY KEY (tenant_id, snapshot_id),
    CHECK (jsonb_typeof(document) = 'object')
);

INSERT INTO hierarchy_documents
    (tenant_id, snapshot_id, document)
VALUES
('A', 'snapshot-001', $json$
{
  "id": "ROOT",
  "kind": "ROOT",
  "children": [
    {
      "id": "D10",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {
          "id": "T11",
          "kind": "TEAM",
          "parent_id": "D10",
          "children": [
            {"id": "U101", "kind": "UNIT", "parent_id": "T11"},
            {"id": "U102", "kind": "UNIT", "parent_id": "T11"}
          ]
        },
        {
          "id": "T12",
          "kind": "TEAM",
          "parent_id": "D10",
          "children": [
            {"id": "U103", "kind": "UNIT", "parent_id": "T12"},
            {"id": "U103", "kind": "UNIT", "parent_id": "T12"}
          ]
        }
      ]
    },
    {
      "id": "D20",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {"id": "T21", "kind": "TEAM", "parent_id": "T22"},
        {"id": "T22", "kind": "TEAM", "parent_id": "T21"},
        {
          "id": "T23",
          "kind": "TEAM",
          "parent_id": "ROOT",
          "parent_tenant": "B"
        },
        {"id": "T24", "kind": "TEAM", "parent_id": "D99"},
        {"id": "T25", "kind": "TEAM", "parent_id": "T25"}
      ]
    }
  ]
}
$json$::jsonb),
('B', 'snapshot-001', $json$
{
  "id": "ROOT",
  "kind": "ROOT",
  "children": [
    {
      "id": "D30",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {
          "id": "T31",
          "kind": "TEAM",
          "parent_id": "D30",
          "children": [
            {"id": "U101", "kind": "UNIT", "parent_id": "T31"}
          ]
        }
      ]
    },
    {
      "id": "D40",
      "kind": "DEPARTMENT",
      "parent_id": "ROOT",
      "children": [
        {"id": "T41", "kind": "TEAM", "parent_id": "D40"}
      ]
    }
  ]
}
$json$::jsonb);
~~~

**Absent `parent_tenant`** means same-tenant relationship under the fixture contract. **Value `"B"`** on `A/T23` must be preserved to detect cross-tenant references; do not "fix" it by stripping the field or forcing it to `A`.

In production, if `parent_tenant` is supplied as `NULL`/blank, decide whether that is `MISSING_PARENT_NAMESPACE` or permitted default; avoid overusing `COALESCE` when invalid values might be masked. The fixture uses only **absent** or **valid tenant strings**.

### 5.3. Flattening All Node Occurrences

The recursive query traverses **`children` structure**, retaining:

- JSON position and depth.
- Structural parent ID/path from containment.
- Declared parent ID/tenant from the payload.
- Raw JSON node for schema investigation.
- `invalid_children_shape` flag if `children` is present but not an array.

~~~sql
CREATE TEMP VIEW hierarchy_nodes AS
WITH RECURSIVE walk AS (
    SELECT
        d.tenant_id,
        d.snapshot_id,
        d.document AS node,
        '$'::text AS json_path,
        0 AS depth,
        NULL::text AS structural_parent_id,
        NULL::text AS structural_parent_path
    FROM hierarchy_documents d
    WHERE d.snapshot_id = 'snapshot-001'

    UNION ALL

    SELECT
        w.tenant_id,
        w.snapshot_id,
        c.child AS node,
        w.json_path || '/children/' || (c.pos - 1)::text,
        w.depth + 1,
        NULLIF(BTRIM(w.node->>'id'), ''),
        w.json_path
    FROM walk w
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(w.node->'children') = 'array'
                THEN w.node->'children'
            ELSE '[]'::jsonb
        END
    ) WITH ORDINALITY AS c(child, pos)
    WHERE w.depth < 32
)
SELECT
    w.tenant_id,
    w.snapshot_id,
    w.json_path,
    w.depth,
    NULLIF(BTRIM(w.node->>'id'), '') AS node_id,
    w.node->>'kind' AS node_kind,
    NULLIF(BTRIM(w.node->>'parent_id'), '')
        AS declared_parent_id,
    COALESCE(
        NULLIF(BTRIM(w.node->>'parent_tenant'), ''),
        w.tenant_id
    ) AS declared_parent_tenant,
    w.structural_parent_id,
    w.structural_parent_path,
    w.node,
    (
        w.node ? 'children'
        AND jsonb_typeof(w.node->'children') <> 'array'
    ) AS invalid_children_shape
FROM walk w;
~~~

**Path consistency:** PostgreSQL `WITH ORDINALITY` numbers elements from 1, whereas JSON array indices start at 0; hence the query uses `c.pos - 1` for clear paths.

**Safety limit:** `WHERE depth<32` is only a demo limit; it **can truncate descendants** if data is deeper. Never silently accept flattened node counts if any node at depth 32 still has children. The preflight check below must BLOCK in that situation.

### 5.4. Preflight Shape, Depth, and Identity

~~~sql
SELECT
    tenant_id,
    COUNT(*) AS physical_nodes,
    COUNT(*) FILTER (WHERE depth = 0) AS roots,
    COUNT(*) FILTER (WHERE depth > 0)
        AS structural_edges,
    COUNT(DISTINCT node_id) AS distinct_node_ids,
    MAX(depth) AS maximum_depth,
    COUNT(*) FILTER (
        WHERE jsonb_typeof(node) <> 'object'
           OR node_id IS NULL
           OR node_kind IS NULL
           OR node_kind NOT IN ('ROOT','DEPARTMENT','TEAM','UNIT')
           OR invalid_children_shape
    ) AS invalid_node_shape
FROM hierarchy_nodes
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Expected result:

| Tenant | Physical nodes | Roots | Structural edges | Distinct IDs | Max depth | Invalid shape |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | **14** | 1 | 13 | **13** | 3 | 0 |
| **B** | **6** | 1 | 5 | **6** | 3 | 0 |
| **Total** | **20** | **2** | **18** | **19 per tenant** | 3 | 0 |

**Do not sum per-tenant `COUNT(DISTINCT node_id)` and call it globally distinct IDs**. The value **19** in the table is total **distinct tenant-scoped keys**, while strings `ROOT` and `U101` are allowed to repeat across tenants.

Check depth truncation and invalid shapes with another query:

~~~sql
SELECT
    tenant_id, json_path, node_id, depth,
    CASE
        WHEN invalid_children_shape
            THEN 'INVALID_CHILDREN_SHAPE'
        WHEN jsonb_typeof(node) <> 'object'
            THEN 'NODE_NOT_OBJECT'
        WHEN depth = 32
          AND CASE
              WHEN jsonb_typeof(node->'children') = 'array'
                  THEN jsonb_array_length(node->'children')
              ELSE 0
          END > 0
            THEN 'MAX_DEPTH_EXCEEDED'
        ELSE 'SHAPE_OK'
    END AS shape_gate
FROM hierarchy_nodes
WHERE invalid_children_shape
   OR jsonb_typeof(node) <> 'object'
   OR (
       depth = 32
       AND CASE
           WHEN jsonb_typeof(node->'children') = 'array'
               THEN jsonb_array_length(node->'children')
           ELSE 0
       END > 0
   )
ORDER BY tenant_id, json_path;
~~~

The fixture returns **0 rows**. In production, any row here must **BLOCK**, preventing descendants from vanishing downstream without a finding.

**A `COUNT(root)=1` check applies only within a given tenant.** Having two roots across the whole dataset is valid. If a system genuinely supports multi-root forests per tenant, replace the rule with expected root counts/IDs per manifest.

## 6. Detecting Duplicates at the Right Scope

### 6.1. Duplicate Logical ID Within the Same Tenant

~~~sql
CREATE TEMP VIEW duplicate_tenant_ids AS
SELECT
    tenant_id, node_id,
    COUNT(*) AS physical_occurrences,
    STRING_AGG(json_path, ', ' ORDER BY json_path)
        AS physical_paths
FROM hierarchy_nodes
GROUP BY tenant_id, node_id
HAVING COUNT(*) > 1;

SELECT *
FROM duplicate_tenant_ids
ORDER BY tenant_id, node_id;
~~~

Result: **one duplicate group**:

- Tenant **A**, logical ID **U103**.
- **2 physical occurrences** at two different positions under `T12`.

No error for `ROOT` appearing in both A and B because the key is `(tenant,node_id)`. If a business ID is only unique per `(tenant,parent,id)` rather than tenant-wide, change the tenant-wide check instead of using the wrong rule to block valid structures.

### 6.2. Duplicate Sibling IDs Under the Same Physical Parent

~~~sql
CREATE TEMP VIEW duplicate_sibling_ids AS
SELECT
    tenant_id,
    structural_parent_path,
    node_id,
    COUNT(*) AS physical_occurrences,
    STRING_AGG(json_path, ', ' ORDER BY json_path)
        AS physical_paths
FROM hierarchy_nodes
WHERE depth > 0
GROUP BY
    tenant_id, structural_parent_path, node_id
HAVING COUNT(*) > 1;

SELECT *
FROM duplicate_sibling_ids
ORDER BY tenant_id, structural_parent_path, node_id;
~~~

Result: also **one duplicate group `U103`** under `T12`'s path, with **2 occurrences**. These are **two rule findings on the same two physical nodes**, not "4 duplicated nodes."

### 6.3. Why Not Deduplicate Immediately?

If you keep only the first occurrence of `U103` via `ROW_NUMBER()=1` and drop the second:

- Uniqueness metrics look better, yet **the source still contains 2 records**.
- One record might actually be a valid child whose ID was mis-serialized.
- Physical path/ordinal can shift across versions, making "the first" unstable.
- If the parent relies on the list of two occurrences, dropping one breaks **completeness**.

**Quarantine both sides of the conflict with provenance**, requiring the source owner to determine whether this is an exact retry, a true duplicate, or two entities needing distinct IDs. Never make `SELECT DISTINCT` a default "fix."

## 7. Reconciling Declared Parent with Structural Parent

### 7.1. Parent Resolution Has Three Outcomes: 0, 1, or >1 Matches

Never `JOIN` directly to the parent table assuming each declared parent has exactly one row. A duplicated parent ID causes **fanout** across children and inflates metrics. Compute `match_count` first.

~~~sql
CREATE TEMP VIEW declared_parent_checks AS
SELECT
    n.tenant_id,
    n.json_path,
    n.node_id,
    n.node_kind,
    n.depth,
    n.structural_parent_id,
    n.structural_parent_path,
    n.declared_parent_id,
    n.declared_parent_tenant,
    resolution.parent_matches,
    resolution.parent_kind,
    CASE
        WHEN n.depth = 0
         AND n.declared_parent_id IS NULL
            THEN 'ROOT_OK'
        WHEN n.depth = 0
            THEN 'ROOT_HAS_PARENT'
        WHEN n.node_id IS NULL
            THEN 'MISSING_NODE_ID'
        WHEN n.declared_parent_id IS NULL
            THEN 'MISSING_DECLARED_PARENT'
        WHEN n.declared_parent_tenant <> n.tenant_id
            THEN 'CROSS_TENANT_PARENT'
        WHEN n.declared_parent_id = n.node_id
            THEN 'SELF_PARENT'
        WHEN resolution.parent_matches = 0
            THEN 'PARENT_NOT_FOUND'
        WHEN resolution.parent_matches > 1
            THEN 'AMBIGUOUS_PARENT'
        WHEN n.declared_parent_id
             IS DISTINCT FROM n.structural_parent_id
            THEN 'PARENT_MISMATCH'
        WHEN (
              n.node_kind = 'DEPARTMENT'
              AND resolution.parent_kind = 'ROOT'
             )
          OR (
              n.node_kind = 'TEAM'
              AND resolution.parent_kind = 'DEPARTMENT'
             )
          OR (
              n.node_kind = 'UNIT'
              AND resolution.parent_kind = 'TEAM'
             )
            THEN 'PARENT_OK'
        ELSE 'DISALLOWED_PARENT_KIND'
    END AS parent_status
FROM hierarchy_nodes n
CROSS JOIN LATERAL (
    SELECT
        COUNT(*) AS parent_matches,
        MAX(p.node_kind) AS parent_kind
    FROM hierarchy_nodes p
    WHERE p.tenant_id = n.tenant_id
      AND p.node_id = n.declared_parent_id
) resolution;
~~~

`parent_status` assigns **one primary status** per physical node. Concurrent errors for **parent kind**, **duplicates**, and **cycles** are reported in the next queries.

### 7.2. Parent-Status Summary

~~~sql
SELECT
    parent_status,
    COUNT(*) AS physical_nodes
FROM declared_parent_checks
GROUP BY parent_status
ORDER BY parent_status;

SELECT
    tenant_id, json_path, node_id, node_kind,
    structural_parent_id, declared_parent_tenant,
    declared_parent_id, parent_matches, parent_kind,
    parent_status
FROM declared_parent_checks
WHERE parent_status NOT IN ('ROOT_OK','PARENT_OK')
ORDER BY tenant_id, json_path;
~~~

Result:

| Parent status | Occurrences | Example |
| --- | ---: | --- |
| **ROOT_OK** | **2** | Root A, root B. |
| **PARENT_OK** | **13** | Declared parent matches placement and kind. |
| **PARENT_MISMATCH** | **2** | `A/T21` and `A/T22`. |
| **CROSS_TENANT_PARENT** | **1** | `A/T23` points to `B/ROOT`. |
| **PARENT_NOT_FOUND** | **1** | `A/T24` points to `D99`. |
| **SELF_PARENT** | **1** | `A/T25` points to itself `T25`. |
| **Total** | **20** | Every occurrence receives one primary status. |

Subtle points:

- Both occurrences of **U103** still classify as `PARENT_OK` because they declare the right parent `T12`, **yet they collide on logical ID**. Hence **parent-status PASS does not replace duplicate-status PASS**.
- `T21/T22` declare each other as parent, and both parent IDs **exist in the same tenant**. Thus a simple `FOREIGN KEY` or `EXISTS` check is insufficient.
- `T23` points to `B/ROOT`. The ID `ROOT` also exists in tenant A, yet you must not ignore `parent_tenant=B` and treat the reference as valid.
- Roots may share the same raw string ID across tenants without violating the lesson's identity rule.

### 7.3. Checking Parent–Child Kind Pairs Separately Without Masking Secondary Errors

~~~sql
SELECT
    n.tenant_id,
    n.node_id AS child_id,
    n.node_kind AS child_kind,
    n.declared_parent_id AS parent_id,
    p.node_kind AS parent_kind,
    'DISALLOWED_PARENT_KIND' AS finding
FROM hierarchy_nodes n
JOIN hierarchy_nodes p
  ON p.tenant_id = n.tenant_id
 AND p.node_id = n.declared_parent_id
WHERE n.depth > 0
  AND n.declared_parent_tenant = n.tenant_id
  AND NOT (
      (n.node_kind = 'DEPARTMENT' AND p.node_kind = 'ROOT')
   OR (n.node_kind = 'TEAM' AND p.node_kind = 'DEPARTMENT')
   OR (n.node_kind = 'UNIT' AND p.node_kind = 'TEAM')
  )
ORDER BY n.tenant_id, n.node_id;
~~~

Result: **3 rows**: `T21`, `T22`, and `T25` all have parent kind **TEAM** despite themselves being `TEAM`; under the contract, their parent must be **DEPARTMENT**.

**Note:** this query uses an inner join, so it **does not report missing parents** or cross-tenant references; those two cases are checked separately. In production, if a parent ID resolves to multiple occurrences, **BLOCK `AMBIGUOUS_PARENT`** before reading `parent_kind` to avoid join fanout and non-deterministic finding counts.

## 8. Detecting Cycles in the Parent-Reference Graph

### 8.1. Cycles Differ from Duplicates

`T21→T22→T21` has no duplicate IDs: both `T21` and `T22` are unique. Checks:

- `COUNT(DISTINCT node_id)`: does not detect cycles.
- `EXISTS(parent)`: both parents exist.
- `parent_id <> node_id`: both `T21` and `T22` pass.
- **Graph cycle detection** catches it.

`T25→T25` is an easier-to-spot **self-loop**, yet should also sit inside the cycle gate to guard against missed rules.

### 8.2. Filtering Out Ambiguous IDs Before Traversing Edges

To avoid walking edges through parent IDs with multiple occurrences, build the graph only from **unique tenant-scoped IDs**. When duplicates exist, **do not guess which edge is right**; report the duplicate and block publication.

~~~sql
CREATE TEMP VIEW declared_parent_cycle_starts AS
WITH RECURSIVE
unique_nodes AS (
    SELECT tenant_id, node_id
    FROM hierarchy_nodes
    WHERE node_id IS NOT NULL
    GROUP BY tenant_id, node_id
    HAVING COUNT(*) = 1
),
edges AS (
    SELECT
        n.tenant_id,
        n.node_id AS child_id,
        n.declared_parent_id AS parent_id
    FROM hierarchy_nodes n
    JOIN unique_nodes child_key
      ON child_key.tenant_id = n.tenant_id
     AND child_key.node_id = n.node_id
    JOIN unique_nodes parent_key
      ON parent_key.tenant_id = n.tenant_id
     AND parent_key.node_id = n.declared_parent_id
    WHERE n.depth > 0
      AND n.declared_parent_tenant = n.tenant_id
),
walk AS (
    SELECT
        e.tenant_id,
        e.child_id AS start_id,
        e.child_id AS current_id,
        e.parent_id AS next_id,
        ARRAY[e.child_id]::text[] AS visited,
        0 AS hops,
        FALSE AS cycle_found
    FROM edges e

    UNION ALL

    SELECT
        w.tenant_id,
        w.start_id,
        e.child_id,
        e.parent_id,
        w.visited || e.child_id,
        w.hops + 1,
        e.child_id = ANY(w.visited)
    FROM walk w
    JOIN edges e
      ON e.tenant_id = w.tenant_id
     AND e.child_id = w.next_id
    WHERE NOT w.cycle_found
      AND w.hops < 32
)
SELECT DISTINCT tenant_id, start_id
FROM walk
WHERE cycle_found;

SELECT *
FROM declared_parent_cycle_starts
ORDER BY tenant_id, start_id;
~~~

Fixture yields:

| Tenant | Start ID inside a cycle |
| --- | --- |
| A | **T21** |
| A | **T22** |
| A | **T25** |

The declared graph contains **two cycles**: `T21↔T22` and `T25↔T25`, with **3 participating node IDs**. `start_id` reflects **the traversal starting point that detected a cycle**. In general data, an upstream node can walk **into** a cycle without being a **member** of the cycle; to list cycle members accurately, use **DFS coloring/states, strongly connected components**, or slice the path between the two encounters of the repeated ID. The fixture has no chains feeding into cycles, so these three start IDs are exactly the three cycle members.

**Limit warning:** `hops < 32` keeps the demo finite, yet does not prove a large graph is acyclic if a reference chain exceeds the bound. Production must **BLOCK/HOLD when traversal budget is exceeded** or use standard cycle detection (such as `CYCLE` in PostgreSQL 14+) and inspect every component. Never mark PASS simply because the detector truncated the walk.

### 8.3. Why Does Cycle Prevention Need Versioning?

A relationship valid last month may have been reparented in the new snapshot. Checking parents from today alongside children from an earlier version can produce false cycles or miss real ones. For reproducibility:

- Read the **same `hierarchy_snapshot_id`** for both child and parent.
- Or resolve by **`effective_at`** with non-overlapping intervals.
- Guard updates/reparents with expected revision.
- Never join historical events to a mutable current-parent table when history is contracted.
- Store findings with **`rule/reference version`**.

## 9. Aggregating Findings Without Counting One Faulty Node Multiple Times

### 9.1. One Node Can Violate Multiple Rules

`T21` violates:

- `PARENT_MISMATCH`: sits under `D20` yet declares `T22`.
- `DISALLOWED_PARENT_KIND`: `TEAM` declares `TEAM` parent.
- `DECLARED_PARENT_CYCLE`: `T21↔T22`.

`T25` violates:

- `SELF_PARENT`.
- `DISALLOWED_PARENT_KIND`.
- `DECLARED_PARENT_CYCLE`.

Each occurrence of `U103` violates:

- `DUPLICATE_TENANT_ID`.
- `DUPLICATE_SIBLING_ID`.

Findings must be persisted as multiple rows `(snapshot_id, tenant_id, json_path, rule_id, severity, evidence, rule_version)`. **Finding count is not faulty-node count**.

### 9.2. Building the Consolidated Findings View in the Fixture

~~~sql
CREATE TEMP VIEW hierarchy_findings AS

-- Logical IDs duplicated within a tenant.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DUPLICATE_TENANT_ID'::text AS rule_id
FROM hierarchy_nodes n
JOIN duplicate_tenant_ids d
  ON d.tenant_id = n.tenant_id
 AND d.node_id = n.node_id

UNION ALL

-- Same ID appears twice under one physical parent.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DUPLICATE_SIBLING_ID'::text AS rule_id
FROM hierarchy_nodes n
JOIN duplicate_sibling_ids d
  ON d.tenant_id = n.tenant_id
 AND d.structural_parent_path = n.structural_parent_path
 AND d.node_id = n.node_id

UNION ALL

-- Primary declared-parent findings.
SELECT
    tenant_id, json_path, node_id, parent_status AS rule_id
FROM declared_parent_checks
WHERE parent_status NOT IN ('ROOT_OK','PARENT_OK')

UNION ALL

-- Cycle findings from uniquely resolved parent references.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DECLARED_PARENT_CYCLE'::text AS rule_id
FROM hierarchy_nodes n
JOIN declared_parent_cycle_starts c
  ON c.tenant_id = n.tenant_id
 AND c.start_id = n.node_id

UNION ALL

-- Type violations, including those masked by primary parent status.
SELECT
    n.tenant_id, n.json_path, n.node_id,
    'DISALLOWED_PARENT_KIND'::text AS rule_id
FROM hierarchy_nodes n
JOIN hierarchy_nodes p
  ON p.tenant_id = n.tenant_id
 AND p.node_id = n.declared_parent_id
WHERE n.depth > 0
  AND n.declared_parent_tenant = n.tenant_id
  AND NOT (
      (n.node_kind = 'DEPARTMENT' AND p.node_kind = 'ROOT')
   OR (n.node_kind = 'TEAM' AND p.node_kind = 'DEPARTMENT')
   OR (n.node_kind = 'UNIT' AND p.node_kind = 'TEAM')
  );
~~~

This illustrative view focuses on the **five rule groups** that fail in the fixture. Production must unify **schema/ID/shape/depth/time/reference ambiguity findings** and standardize reason codes/owners.

~~~sql
SELECT
    rule_id,
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT (tenant_id,json_path))
        AS impacted_physical_nodes
FROM hierarchy_findings
GROUP BY rule_id
ORDER BY rule_id;

SELECT
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT (tenant_id,json_path))
        AS distinct_impacted_nodes
FROM hierarchy_findings;
~~~

Main results:

| Rule | Finding occurrences |
| --- | ---: |
| `DUPLICATE_TENANT_ID` | **2** |
| `DUPLICATE_SIBLING_ID` | **2** |
| `PARENT_MISMATCH` | **2** |
| `CROSS_TENANT_PARENT` | **1** |
| `PARENT_NOT_FOUND` | **1** |
| `SELF_PARENT` | **1** |
| `DECLARED_PARENT_CYCLE` | **3** |
| `DISALLOWED_PARENT_KIND` | **3** |
| **Total findings** | **15** |
| **Distinct impacted physical nodes** | **7** |

**Affected-node rate** on the fixture: \(7/20=35\%\). **Duplicate rate** must not be computed as `4/20` by summing the two duplicate rules, because the exact same two `U103` nodes are flagged by both rules. For tenant-scoped duplicate-occurrence rate, use `2/20=10\%`; for duplicate **excess count**, one `U103` group has **1 excess occurrence beyond the expected logical key**. Metric names and denominators must be explicit.

**All 20 physical nodes must retain lineage**. The seven nodes with findings must not be excluded from audit to make clean rates hit 100%. Under a whole-hierarchy publication model, **all of snapshot A is BLOCKED** until fixed or an approved partial-subtree policy applies.

## 10. Reconciling Node and Edge Completeness Against Independent Source

### 10.1. Separating Source Evidence from Target Profile

Suppose the source has a versioned manifest:

| Tenant | Source expected physical nodes | Source expected roots |
| --- | ---: | ---: |
| A | **14** | 1 |
| B | **6** | 1 |

The manifest comes from a **finalized source**, never computed from the flattened output itself. After flattening:

\[
N_\mathrm{physical}=20,\qquad
N_\mathrm{roots}=2,\qquad
N_\mathrm{structEdges}=18.
\]

Equation \(N_\mathrm{edges}=N_\mathrm{nodes}-N_\mathrm{roots}\) holds because each non-root occurrence has one physical parent in the JSON tree; it is **insufficient to confirm all declared parent references are right**.

### 10.2. Fixture Hypothetical Manifest View

~~~sql
CREATE TEMP TABLE hierarchy_manifests (
    tenant_id text NOT NULL,
    snapshot_id text NOT NULL,
    expected_physical_nodes bigint NOT NULL
        CHECK (expected_physical_nodes >= 0),
    expected_roots bigint NOT NULL
        CHECK (expected_roots >= 0),
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,snapshot_id)
);

INSERT INTO hierarchy_manifests VALUES
    ('A','snapshot-001',14,1,
     TIMESTAMPTZ '2026-12-10 08:00+07'),
    ('B','snapshot-001',6,1,
     TIMESTAMPTZ '2026-12-10 08:00+07');

WITH actual AS (
    SELECT
        tenant_id, snapshot_id,
        COUNT(*) AS actual_nodes,
        COUNT(*) FILTER (WHERE depth = 0) AS actual_roots
    FROM hierarchy_nodes
    GROUP BY tenant_id,snapshot_id
)
SELECT
    m.tenant_id,
    m.expected_physical_nodes,
    COALESCE(a.actual_nodes,0) AS actual_nodes,
    m.expected_roots,
    COALESCE(a.actual_roots,0) AS actual_roots,
    CASE
        WHEN m.finalized_at >
             TIMESTAMPTZ '2026-12-10 09:00+07'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN m.expected_physical_nodes
                <> COALESCE(a.actual_nodes,0)
          OR m.expected_roots
                <> COALESCE(a.actual_roots,0)
            THEN 'SOURCE_COUNT_GAP'
        ELSE 'SOURCE_COUNTS_RECONCILED'
    END AS manifest_gate
FROM hierarchy_manifests m
LEFT JOIN actual a
  ON a.tenant_id = m.tenant_id
 AND a.snapshot_id = m.snapshot_id
WHERE m.snapshot_id = 'snapshot-001'
ORDER BY m.tenant_id;
~~~

Both tenants reach **SOURCE_COUNTS_RECONCILED**, yet snapshot A still has 15 findings across 7 nodes. **Completeness/count reconciliation PASS does not prove uniqueness or reference integrity PASS.**

**Manifest example limitation:** you must verify outside the query above that every **required tenant/partition** has a manifest, and no documents exist outside the manifest. Production also requires **source IDs/edge sets, checksums, source order/version, as-of, and ACLs**; counts and roots alone can hide one missing node offset by one extra node.

### 10.3. Checking Subtrees and Descendant Impact

When a parent has a wrong identity or changes parent:

- Descendants beneath it **may be impacted through the hierarchy path**, even when the descendants' own ID/parent fields look valid.
- Rollups by ancestor (department revenue, quotas, permissions) can misallocate the entire subtree.
- If consumers use paths as security scopes, cross-tenant/missing-parent issues must prioritize **BLOCK**.
- Do not count only node `T21` as the entire blast radius if `T21` has thousands of descendants in production.

Use **recursive descendant traversal** from faulty parent keys and track `impacted_subtree_key_count` separately. Never sum descendant counts across multiple faulty parents directly, as subtrees can overlap.

## 11. Java 17+: Validating Nested Trees and Declared Graphs

The Java example below uses only the **standard library**. To decouple JSON reading from the algorithm, data is already mapped to `Node`s; production can use its chosen JSON parser, then run validation **without dropping faulty nodes**.

Java goals:

- Flatten into 20 **occurrences**, each with its own physical path.
- Index by **(tenant, logical ID)**.
- Detect **both `U103` occurrences** in tenant A.
- Check declared parent against structural parent and tenant scope.
- Detect **3 cycle members** across the graph of unique references.
- Report findings independently without mutating IDs/parents.
- Never report PASS merely because JSON parsed or node counts matched the manifest.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class HierarchicalIdentityAndRelationGate {

    record Node(
        String id,
        String kind,
        String parentId,
        String parentTenant,
        List<Node> children
    ) {}

    record Document(String tenant, Node root) {}

    record Key(String tenant, String id) {}

    record SiblingKey(
        String tenant, String parentPath, String id
    ) {}

    record Occurrence(
        String tenant,
        String path,
        String id,
        String kind,
        String structuralParentId,
        String structuralParentPath,
        String declaredParentId,
        String declaredParentTenant,
        int depth
    ) {
        Key key() { return new Key(tenant,id); }
        SiblingKey siblingKey() {
            return new SiblingKey(tenant,structuralParentPath,id);
        }
    }

    record Finding(
        String rule, String tenant, String path, String id
    ) {}

    record Report(
        int physicalNodes,
        int tenantScopedDistinctIds,
        int structuralEdges,
        int duplicateIdOccurrences,
        int duplicateSiblingOccurrences,
        int parentIssues,
        int cycleMembers,
        int distinctAffectedNodes,
        List<Finding> findings
    ) {
        boolean strictPublishAllowed() {
            return findings.isEmpty();
        }
    }

    static Node n(
        String id, String kind,
        String parentId, String parentTenant,
        Node... children
    ) {
        return new Node(
            id,kind,parentId,parentTenant,List.of(children)
        );
    }

    static void flatten(
        String tenant, Node node, String path,
        String structuralParentId, String structuralParentPath,
        int depth, List<Occurrence> output
    ) {
        if (node == null || depth > 32) {
            throw new IllegalArgumentException(
                "INVALID_NODE_OR_DEPTH_EXCEEDED"
            );
        }
        String declaredTenant =
            node.parentTenant() == null ? tenant : node.parentTenant();

        output.add(new Occurrence(
            tenant,path,node.id(),node.kind(),
            structuralParentId,structuralParentPath,
            node.parentId(),declaredTenant,depth
        ));

        if (node.children() == null) {
            throw new IllegalArgumentException(
                "CHILDREN_LIST_MISSING_FROM_PARSED_MODEL"
            );
        }
        for (int i = 0; i < node.children().size(); i++) {
            flatten(
                tenant,node.children().get(i),
                path + "/children/" + i,
                node.id(),path,depth + 1,output
            );
        }
    }

    static boolean allowedKinds(String child, String parent) {
        return ("DEPARTMENT".equals(child)
                    && "ROOT".equals(parent))
            || ("TEAM".equals(child)
                    && "DEPARTMENT".equals(parent))
            || ("UNIT".equals(child)
                    && "TEAM".equals(parent));
    }

    static String parentStatus(
        Occurrence n,
        Map<Key,List<Occurrence>> byId
    ) {
        if (n.depth() == 0) {
            return n.declaredParentId() == null
                ? "ROOT_OK" : "ROOT_HAS_PARENT";
        }
        if (n.id() == null || n.id().isBlank()) {
            return "MISSING_NODE_ID";
        }
        if (n.declaredParentId() == null
                || n.declaredParentId().isBlank()) {
            return "MISSING_DECLARED_PARENT";
        }
        if (!n.tenant().equals(n.declaredParentTenant())) {
            return "CROSS_TENANT_PARENT";
        }
        if (n.id().equals(n.declaredParentId())) {
            return "SELF_PARENT";
        }
        List<Occurrence> parents = byId.getOrDefault(
            new Key(n.tenant(),n.declaredParentId()),List.of()
        );
        if (parents.isEmpty()) return "PARENT_NOT_FOUND";
        if (parents.size() > 1) return "AMBIGUOUS_PARENT";
        if (!Objects.equals(
                n.declaredParentId(),n.structuralParentId()
            )) {
            return "PARENT_MISMATCH";
        }
        return allowedKinds(n.kind(),parents.get(0).kind())
            ? "PARENT_OK" : "DISALLOWED_PARENT_KIND";
    }

    static Set<Key> detectCycleMembers(
        Map<Key,Key> nextParent,
        List<Finding> findings
    ) {
        Set<Key> members = new LinkedHashSet<>();

        for (Key start : nextParent.keySet()) {
            Map<Key,Integer> seenAt = new LinkedHashMap<>();
            Key current = start;

            while (current != null
                    && nextParent.containsKey(current)
                    && !seenAt.containsKey(current)
                    && seenAt.size() < 64) {
                seenAt.put(current,seenAt.size());
                current = nextParent.get(current);
            }

            if (current != null && seenAt.containsKey(current)) {
                int cycleBeginsAt = seenAt.get(current);
                for (Map.Entry<Key,Integer> step : seenAt.entrySet()) {
                    if (step.getValue() >= cycleBeginsAt) {
                        members.add(step.getKey());
                    }
                }
            } else if (current != null
                    && nextParent.containsKey(current)
                    && seenAt.size() >= 64) {
                findings.add(new Finding(
                    "GRAPH_TRAVERSAL_LIMIT",
                    start.tenant(),"GRAPH",start.id()
                ));
            }
        }
        return members;
    }

    static Report validate(List<Document> documents) {
        List<Occurrence> occurrences = new ArrayList<>();
        for (Document doc : documents) {
            flatten(
                doc.tenant(),doc.root(),"$",
                null,null,0,occurrences
            );
        }

        Map<Key,List<Occurrence>> byId = new HashMap<>();
        Map<SiblingKey,List<Occurrence>> siblings =
            new HashMap<>();

        for (Occurrence n : occurrences) {
            byId.computeIfAbsent(
                n.key(),k -> new ArrayList<>()
            ).add(n);
            if (n.depth() > 0) {
                siblings.computeIfAbsent(
                    n.siblingKey(),k -> new ArrayList<>()
                ).add(n);
            }
        }

        List<Finding> findings = new ArrayList<>();
        int dupIds = 0;
        int dupSiblings = 0;
        int parentIssues = 0;

        for (Occurrence n : occurrences) {
            if (n.id() == null || n.id().isBlank()
                    || n.kind() == null || n.kind().isBlank()) {
                findings.add(new Finding(
                    "INVALID_NODE_ID_OR_KIND",
                    n.tenant(),n.path(),n.id()
                ));
            }
            if (byId.get(n.key()).size() > 1) {
                dupIds++;
                findings.add(new Finding(
                    "DUPLICATE_TENANT_ID",
                    n.tenant(),n.path(),n.id()
                ));
            }
            if (n.depth() > 0
                    && siblings.get(n.siblingKey()).size() > 1) {
                dupSiblings++;
                findings.add(new Finding(
                    "DUPLICATE_SIBLING_ID",
                    n.tenant(),n.path(),n.id()
                ));
            }

            String status = parentStatus(n,byId);
            if (!status.equals("PARENT_OK")
                    && !status.equals("ROOT_OK")) {
                parentIssues++;
                findings.add(new Finding(
                    status,n.tenant(),n.path(),n.id()
                ));
            }
        }

        // Separate type finding even when a parent mismatch already exists.
        for (Occurrence n : occurrences) {
            if (n.depth() == 0
                    || !n.tenant().equals(
                        n.declaredParentTenant())) {
                continue;
            }
            List<Occurrence> parents = byId.getOrDefault(
                new Key(n.tenant(),n.declaredParentId()),
                List.of()
            );
            if (parents.size() == 1
                    && !allowedKinds(
                        n.kind(),parents.get(0).kind())) {
                findings.add(new Finding(
                    "DISALLOWED_PARENT_KIND",
                    n.tenant(),n.path(),n.id()
                ));
            }
        }

        Map<Key,Key> nextParent = new HashMap<>();
        for (Occurrence n : occurrences) {
            if (n.depth() == 0
                    || !n.tenant().equals(
                        n.declaredParentTenant())
                    || byId.get(n.key()).size() != 1) {
                continue;
            }
            Key parent = new Key(
                n.tenant(),n.declaredParentId()
            );
            if (byId.getOrDefault(parent,List.of()).size() == 1) {
                nextParent.put(n.key(),parent);
            }
        }

        Set<Key> cycleMembers =
            detectCycleMembers(nextParent,findings);
        for (Key key : cycleMembers) {
            Occurrence member = byId.get(key).get(0);
            findings.add(new Finding(
                "DECLARED_PARENT_CYCLE",
                key.tenant(),member.path(),key.id()
            ));
        }

        Set<String> affectedPhysicalPaths = new HashSet<>();
        for (Finding finding : findings) {
            if (!"GRAPH".equals(finding.path())) {
                affectedPhysicalPaths.add(
                    finding.tenant() + "|" + finding.path()
                );
            }
        }

        return new Report(
            occurrences.size(),
            byId.size(),
            occurrences.size() - documents.size(),
            dupIds,
            dupSiblings,
            parentIssues,
            cycleMembers.size(),
            affectedPhysicalPaths.size(),
            List.copyOf(findings)
        );
    }

    public static void main(String[] args) {
        Document tenantA = new Document(
            "A",
            n("ROOT","ROOT",null,null,
                n("D10","DEPARTMENT","ROOT",null,
                    n("T11","TEAM","D10",null,
                        n("U101","UNIT","T11",null),
                        n("U102","UNIT","T11",null)),
                    n("T12","TEAM","D10",null,
                        n("U103","UNIT","T12",null),
                        n("U103","UNIT","T12",null))),
                n("D20","DEPARTMENT","ROOT",null,
                    n("T21","TEAM","T22",null),
                    n("T22","TEAM","T21",null),
                    n("T23","TEAM","ROOT","B"),
                    n("T24","TEAM","D99",null),
                    n("T25","TEAM","T25",null)))
        );

        Document tenantB = new Document(
            "B",
            n("ROOT","ROOT",null,null,
                n("D30","DEPARTMENT","ROOT",null,
                    n("T31","TEAM","D30",null,
                        n("U101","UNIT","T31",null))),
                n("D40","DEPARTMENT","ROOT",null,
                    n("T41","TEAM","D40",null)))
        );

        Report report = validate(List.of(tenantA,tenantB));

        System.out.println("physicalNodes=" + report.physicalNodes());
        System.out.println("tenantScopedDistinct="
            + report.tenantScopedDistinctIds());
        System.out.println("structuralEdges="
            + report.structuralEdges());
        System.out.println("dupIdOccurrences="
            + report.duplicateIdOccurrences());
        System.out.println("dupSiblingOccurrences="
            + report.duplicateSiblingOccurrences());
        System.out.println("parentIssues="
            + report.parentIssues());
        System.out.println("cycleMembers="
            + report.cycleMembers());
        System.out.println("affectedNodes="
            + report.distinctAffectedNodes());
        System.out.println("strictPublishAllowed="
            + report.strictPublishAllowed());

        // Expected:
        // physicalNodes=20
        // tenantScopedDistinct=19
        // structuralEdges=18
        // dupIdOccurrences=2
        // dupSiblingOccurrences=2
        // parentIssues=5
        // cycleMembers=3
        // affectedNodes=7
        // strictPublishAllowed=false
    }
}
~~~

### 11.1. Limitations of the Java Sample

- `Document`/`Node` objects are constructed directly in code; there is no JSON parser, source manifest, schema registry, or access control.
- `children=List.of()` for leaf nodes is a post-parse representation; production must check if input contains invalid `children` type, null, number, or object.
- The unique `tenant+id` rule is the **fixture's contract**. Other namespaces may require `source_system`, effective date, or hierarchy ID.
- `detectCycleMembers` returns exact cycle members in a graph with **at most one declared parent per key**; hitting the traversal cap of 64 emits a finding rather than silently PASSing.
- Java does not itself prove source **completeness** or whether out-of-scope IDs exist; source manifest/offset/identity checks are required.
- The sample does not support valid DAGs, SCD2, node aliases, parent moves over time, or approved cross-tenant links.
- Every `Finding` must be persisted to an audit store by run/policy version; `System.out` is only for observing test output.
- `strictPublishAllowed=false` means the fixture fails policy. It does not say the remaining 13 nodes can automatically be published as a safe hierarchy.
- If node IDs are sensitive, logs must mask/encrypt or store access-controlled references rather than broadcasting raw payloads.

## 12. Quality Gates: Handling Errors at the Right Level

### 12.1. Pre-Flatten Gates

| Condition | Action |
| --- | --- |
| Document outside authorized tenant/snapshot | **BLOCK** or `OUT_OF_SCOPE`. |
| Unparseable JSON or non-object root | **BLOCK**. |
| Wrong-typed `children` | **BLOCK**; do not treat as empty. |
| Missing schema/source snapshot/manifest | **HOLD**; never infer from target. |
| Depth exceeds limit, traversal truncated | **BLOCK**. |
| Null/blank ID or unverified namespace | **HOLD/BLOCK** by risk. |
| Source manifest not finalized | **HOLD**; completeness unconfirmed. |

### 12.2. Identity/Relationship Gates

| Condition | Gate |
| --- | --- |
| Two occurrences share logical ID in unique scope | **BLOCK**. |
| Duplicate ID under same sibling parent | **BLOCK**. |
| Declared parent missing or resolves 0/>1 | **BLOCK/HOLD**. |
| Unauthorized cross-tenant parent ref | **BLOCK**. |
| Declared parent disagrees with structural parent | **BLOCK** for tree policy. |
| Wrong parent kind or illegal depth | **BLOCK**. |
| Self-loop or multi-node cycle | **BLOCK**. |
| Parent history lacks as-of evidence | **HOLD**; never arbitrarily use current parent. |
| Multiple parents allowed by DAG domain | PASS only if **DAG edge contract**, unique edges, and cycle rules pass. |

### 12.3. Post-Remediation Gates

A correction run can PASS only when:

1. The new source has an approved **snapshot/version**.
2. Node/root/structural-edge counts match the manifest with no data loss.
3. Logical IDs have no remaining duplicates in scope.
4. No broken, cross-tenant, or cyclic references remain.
5. Kind pairs and temporal intervals are valid.
6. Key sets and parent-edge sets reconcile between authoritative source and target.
7. Impacted descendants are rebuilt/revalidated.
8. Audits exist for ID remapping/reparenting and downstream references.
9. Dependent reports/permissions are verified before publication.
10. Consumers receive the corrected hierarchy version rather than being silently mutated.

In the current fixture, **`SOURCE_COUNTS_RECONCILED` yet `PUBLISH_BLOCK`** because there are **15 findings across 7 physical nodes**. "Fixing one field" does not mean "the whole hierarchy is safe."

## 13. Remediation: Never Auto-Pick One Correct Node

### 13.1. Duplicate ID

If two `U103`s are truly the same node sent twice, deduplicate by **source event/version** after verifying payload equality. If they are two independent units, assign **distinct authoritative IDs**. Simply **deleting one occurrence** without reconciling expected unit counts risks data loss.

Retain:

- Node occurrence paths before/after.
- Source event IDs and payload hashes.
- Business owner/approval.
- ID mapping and version.
- Descendant/reference impact.
- Quality results before and after remediation.

### 13.2. Declared Parent Mismatch

`T21` sits inside JSON under `D20` yet declares `parent_id=T22`. Never automatically pick `D20` as right:

- If source containment is right, fix `parent_id`.
- If `parent_id` is right (and domain-allowed), the node may need to be **moved** in the hierarchy.
- In the fixture, however, `T21/T22` also form a cycle and `TEAM→TEAM` kind pair, so **simply moving** is still insufficient.

Establish the canonical relationship from the business source and approve the correction.

### 13.3. Missing Parent

`T24→D99` could stem from:

- Parent `D99` not yet arrived or omitted in the source snapshot.
- `T24` mapped with the wrong parent ID.
- Parent `D99` deleted without a tombstone/reparent.
- Namespace/version mismatch.
- `D99` living in another hierarchy when cross-tree links are disallowed.

Never attach `T24` to `ROOT` or `D20` just to eliminate the orphan. If the parent lacks evidence, **HOLD**; if the reference is genuinely wrong, **BLOCK**.

### 13.4. Cross-Tenant Parents Are a Security Risk

`T23` in A points to `B/ROOT`. Even though `B/ROOT` exists, allowing a node to take a parent from tenant B can:

- Leak access permissions.
- Merge another enterprise's data.
- Corrupt per-tenant node counts.
- Break ownership and retention boundaries.
- Corrupt descendant traversal paths.

**Block cross-tenant references by scope** unless the domain has an explicitly defined and authorized cross-tenant linking mechanism. Never strip `parent_tenant` during normalization just to manufacture a PASS.

### 13.5. Cycles Must Be Fixed at the Edge Set Level

For `T21↔T22`, editing one edge breaks the cycle yet may still be wrong in business terms. Obtain the authoritative true parent for **both**, validate kind and containment, and reconcile descendants. For self-parent `T25`, never default the parent to `ROOT`: since its kind is `TEAM`, its parent must be an approved `DEPARTMENT`.

## 14. Continuous and Versioned Hierarchy Monitoring

### 14.1. Recommended Metrics

| Metric | Grain / Definition |
| --- | --- |
| `physical_node_count` | Occurrences per snapshot/tenant. |
| `tenant_scoped_distinct_id_count` | Unique `(tenant,id)` count. |
| `duplicate_logical_id_group_count` | ID groups repeated within namespace. |
| `duplicate_occurrence_count` | Physical occurrences participating in duplicate groups. |
| `duplicate_excess_occurrence_count` | Sum of `count(group)-1`. |
| `duplicate_sibling_group_count` | `(tenant,parentPath,id)` groups with `count>1`. |
| `missing_node_id_count` | Nodes with NULL/blank ID. |
| `root_count` | Root count vs. source expected per tenant. |
| `structural_edge_count` | Physical edges, with explicit grain. |
| `declared_parent_reference_count` | Non-empty child parent references. |
| `parent_not_found_count` | Parent IDs resolving to 0 matches in scope. |
| `ambiguous_parent_count` | Parent IDs resolving to >1 matches. |
| `cross_tenant_parent_count` | References outside permitted tenant. |
| `parent_mismatch_count` | Structural vs. declared disagreements. |
| `disallowed_parent_kind_count` | Kind pairs violating contract. |
| `declared_cycle_member_count` | Unique node IDs participating in cycles. |
| `cyclic_component_count` | Number of SCCs/cycles per graph policy. |
| `max_hierarchy_depth` | Max depth on source snapshot. |
| `invalid_children_shape_count` | Wrong-type `children`. |
| `unresolved_reference_age` | Age of HELD references awaiting source. |
| `affected_subtree_count` | Impacted nodes/descendants, deduplicated per scope. |
| `finding_occurrences` | Rule violation count (may exceed node count). |
| `distinct_affected_nodes` | Union of violating physical paths. |
| `manifest_coverage` | Actual/expected once manifest is finalized. |
| `correction_version_count` | Number of hierarchy fixes/re-releases. |
| `publish_gate` | PASS/HOLD/BLOCK per policy version. |

**Never count the same element multiple times when reporting "number of faulty elements."** For instance, the fixture has **15 findings** yet only **7 affected nodes**. Affected-node rate is **7/20=35%**, not 15/20=75%.

### 14.2. Sample Quality Report

~~~text
DATA_QUALITY / HIERARCHY_RELATIONS
dataset=organization_tree_demo
snapshot_id=snapshot-001
tenants=A,B
source_manifest_finalized=true
physical_nodes=20
expected_nodes=20
root_count=2
expected_roots=2
structural_edges=18
tenant_scoped_distinct_ids=19
duplicate_tenant_id_groups=1
duplicate_sibling_id_groups=1
duplicate_id_occurrences=2
parent_reference_issues=5
declared_cycle_members=3
distinct_affected_physical_nodes=7
finding_occurrences=15
source_count_reconciliation=PASS
identity_and_relation_gate=BLOCK
publish_gate=BLOCK
next_action=quarantine_snapshot_A_and_request_authoritative_fix
~~~

Numbers are **hypothetical lesson figures**. Do not expose sensitive node IDs in broadly accessible metrics. Detailed audits must trace via source references under access control.

### 14.3. Alerts by Risk Type

- **CROSS_TENANT_PARENT**: critical security/ownership.
- **CYCLE_DETECTED**: critical traversal, aggregation, and UI trees.
- **DUPLICATE_LOGICAL_ID**: critical join fanout/deduplication.
- **AMBIGUOUS_PARENT**: critical inability to resolve a unique parent.
- **PARENT_NOT_FOUND**: HOLD with grace period if parent arrives late, escalate to BLOCK past SLA.
- **PARENT_MISMATCH**: structural/declared sources conflict.
- **DEPTH_LIMIT**: risk of silently skipped data.
- **SOURCE_MANIFEST_GAP**: missing source or partition skew.
- **UNEXPECTED_REPARENT_RATE**: many nodes changing parents post-deploy.
- **HIERARCHY_CHANGE_FANOUT**: abnormal surge/drop in descendant aggregates.
- **CORRECTION_REPLAY_FAILURE**: non-idempotent backfill or out-of-scope history mutation.

## 15. Special Production Scenarios

### 15.1. Valid Multiple Parents (DAG / BOM)

If one component is used in two finished products, there can be:

- One unique logical node.
- Two **edge occurrences** pointing to two parents.
- Both edges valid, not a duplicate business node.

Separate `nodes` and `edges` tables:

| Table | Grain | Constraint |
| --- | --- | --- |
| `nodes` | `(tenant,node_id,version)` | Node ID unique per namespace/time. |
| `edges` | `(tenant,parent_id,child_id,relation_type,valid_from)` | Edge uniqueness and acyclicity per relation type. |

Do not treat physical JSON occurrences as logical nodes, and do not forbid multi-parent if allowed by the domain. Cycles in BOM "contains" are usually invalid, whereas "related-to" links may allow cycles.

### 15.2. Time-Effective Hierarchies

Department `D10` merges into `D20` on 15/12:

- Data before 15/12 must resolve using the historical parent.
- Never use today's state to evaluate every historical snapshot.
- Parent intervals for the same child must not overlap if only one parent is allowed at a time.
- Policies must define whether old IDs may be reused.
- Published aggregations may require restatement or correction.

Typically needed fields: `valid_from,valid_to,recorded_at,source_version,change_reason`. Use **bitemporal** checks when distinguishing business effective time from system knowledge time.

### 15.3. Late-Arriving Parents in Streaming

A child arriving before its parent is not necessarily a final error. You can:

1. Hold the child in `PENDING_PARENT` with a timeout.
2. Wait for source/reference watermark or parent manifest.
3. Once the parent arrives, re-verify same tenant, version, kind, and acyclicity.
4. PASS only when exactly 1 valid parent resolves.
5. If grace period expires or manifest finalizes without the parent, transition to `PARENT_NOT_FOUND` and escalate.

**`UNKNOWN` is not `PASS`**; equally, do not fail prematurely when a source has an asynchronous reference contract.

### 15.4. Deep Hierarchies and Recursive Computation

A recursive query without cycle guards can run indefinitely or blow up path counts. Enforce:

- Max nodes, depth, edges, and traversal budget per SLO.
- Cycle checks before constructing transitive closure.
- Traversals only over verified valid/unique edges.
- Record paths exceeding budget and return HOLD/BLOCK.
- Use `CYCLE`/SCC or dedicated graph validation for large datasets.
- Partition by tenant/snapshot and avoid ambiguous joins that trigger fanout.

**Never equate "the query returned no cycles" with "no cycles exist"** when traversal was capped or inputs were incomplete.

## 16. Practice Exercises

Using `hierarchy_documents`, `hierarchy_nodes`, `duplicate_tenant_ids`, `duplicate_sibling_ids`, `declared_parent_checks`, `declared_parent_cycle_starts`, and `hierarchy_findings`:

1. **Concepts:** distinguish physical JSON path, logical ID, and declared parent reference.
2. **Grain:** why is `(tenant_id,node_id)` the logical key, whereas `(tenant,json_path)` is the occurrence identifier?
3. **Source scope:** compute nodes/roots/edges for A and B, confirming totals 20/2/18.
4. **Tenant uniqueness:** why are identical strings `ROOT` and `U101` across A/B still valid?
5. **Duplicate logical:** locate `A/U103` with two physical occurrences and list full paths.
6. **Duplicate sibling:** identify the structural parent of both `U103`s; why does one duplicate trigger two rule findings?
7. **Masking:** why should `SELECT DISTINCT` or `LIMIT 1` never be used to auto-fix duplicates?
8. **Shape:** replace one node's `children` with an object and prove why preflight must BLOCK.
9. **Depth:** if a tree is deeper than 32, why can't `WHERE depth < 32` be treated as PASS?
10. **Parent comparison:** analyze structural parent vs. declared parent of `T21/T22`.
11. **Cross-tenant:** `T23` declares parent `B/ROOT`; why must you not substitute `A/ROOT`?
12. **Missing parent:** `T24→D99` could be a source gap, mapping bug, or stale reference; what evidence distinguishes them?
13. **Self-loop:** why must `T25→T25` BLOCK even though the parent ID "exists"?
14. **Two-node cycle:** prove `T21↔T22` is not caught by `parent_id <> node_id`.
15. **Type rule:** confirm `TEAM` cannot take `TEAM` as parent; identify the three violating nodes.
16. **Multi-rule findings:** why do 15 findings not mean 15 faulty physical nodes?
17. **Union:** derive 7 affected nodes from the union of duplicates and parent issues without double-counting cycles.
18. **Distinct rates:** compute affected-node rate 7/20 and duplicate-excess occurrence rate 1/20; explain the difference.
19. **Manifest:** source expected 20 nodes, actual 20, yet publish is still BLOCKED; why?
20. **Source incompleteness:** delete one valid node and update the target manifest from the target itself; why does that hide the error?
21. **ID normalization:** when `"U101"` and `"u101"` are treated as equal, what evidence/contracts are needed?
22. **Reparent:** if an owner approves moving `T21` to `D20`, how must declared graph, cycle checks, and descendant impact be updated?
23. **Graph constraint:** why can't a DAG BOM with two valid parents reuse tree rules unchanged?
24. **Temporal:** a node changes parent on 15/12; why must checking the 09/12 snapshot not use the new parent?
25. **Streaming late parent:** how should `PENDING_PARENT` and SLA be handled to avoid false orphans?
26. **SQL fanout:** if a parent ID is duplicated, how can joining children directly to parents inflate `COUNT`?
27. **Java:** run `HierarchicalIdentityAndRelationGate`; verify 20,19,18,2,2,5,3,7.
28. **Java fail test:** change `T24`'s parent from `D99` to `D20`; which findings still BLOCK?
29. **Java fail test:** rename one occurrence of `U103` to `U104`; measure changes in duplicate metrics and total nodes.
30. **Cycle algorithm:** add nodes `X→Y`, `Y→Z`, `Z→X`; explain how to detect without infinite looping.
31. **Paths:** insert a node at the start of `D10`'s `children` array; why can JSON paths of subsequent nodes change while logical IDs remain unchanged?
32. **Privacy:** a hierarchy contains departments and user permissions; how should audit/quarantine be protected?
33. **Monitoring:** design a dashboard by snapshot/tenant tracking duplicates, orphans, cycles, depth, and manifest coverage.
34. **Six quality dimensions:** explain how fixing uniqueness by deleting the wrong node can break completeness.
35. **Quality gate:** design a policy for partial subtree publishing and the evidence consumers must accept.
36. **Incident review:** a deployment caused 10,000 child references to point to the wrong parent; propose rollback scope, key/edge reconciliation, audit, and downstream notification.

### Answers and Quick Checks

- **Tenant A:** 14 physical nodes, 13 unique logical IDs, 1 root, 13 edges.
- **Tenant B:** 6 physical nodes, 6 unique logical IDs, 1 root, 5 edges.
- **Total:** 20 physical nodes, **19 tenant-scoped IDs**, 2 roots, 18 structural edges.
- **Duplicate:** one `A/U103` group with **2 occurrences** under `T12`, violating both tenant-wide uniqueness and sibling uniqueness.
- **Cross-tenant ID reuse:** `ROOT` and `U101` appearing in both A and B are valid under composite namespacing.
- **Parent issues:** **`T21, T22`** disagree with structural parent; **`T23`** cross-tenant; **`T24`** `D99` not found; **`T25`** self-parent.
- **Declared cycles:** `T21↔T22` and `T25↔T25`, **3 member node IDs**.
- **Wrong parent kind:** **`T21, T22, T25`** are all `TEAM→TEAM`, whereas a `TEAM`'s valid parent must be `DEPARTMENT`.
- **Finding counts:** 2 duplicate tenant, 2 duplicate sibling, 2 parent mismatch, 1 cross-tenant, 1 missing parent, 1 self-parent, 3 cycle, 3 invalid parent kind ⇒ **15 findings**.
- **Affected nodes:** 2 `U103` occurrences + 5 parent-error nodes ⇒ **7 unique physical occurrences**, rate **35%**.
- **Manifest count reconciliation:** `20=20` can PASS while the **relation/identity quality gate still BLOCKS**, preventing publishing snapshot A intact.
- **Fix:** requires source authority, stable mapping, parent/time validity, cycle prevention, key/edge audit, and a corrected version; never delete arbitrarily or guess parents.

## Key Takeaways

**Hierarchical validation is not merely confirming that JSON parses or that a node has an `id`.** Define **namespace and grain**, distinguish **physical occurrence from logical identity**, reconcile **structural parent and declared parent**, and check **sibling/tenant uniqueness, 0/1/>1 parent resolution, cross-tenant links, allowed kinds, self-loops, and cycles**. Always preserve **manifests, snapshots, provenance, effective times, multi-finding per node, and remediation evidence**. Only when identity–relationship rules and source reconciliation both pass is hierarchical data trustworthy for SQL/Java pipelines, access control, reporting, and downstream publication.
